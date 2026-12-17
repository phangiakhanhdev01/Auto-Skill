import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "phangiakhanhdev01/Auto-Skill"
ASSET = "AutoSkill.exe"
PRODUCT_NAME = "Auto Skill"
PREVIEW_TAG = None
API = f"https://api.github.com/repos/{REPO}/releases/latest"
MAX_PACKAGE = 128 * 1024 * 1024
MAX_METADATA = 1024 * 1024
PACKAGE = "package.exe"
WORKER = "worker.exe"
PREFIX = ".auto-skill-update-"


@dataclass(frozen=True)
class Offer:
    version: str
    size: int
    digest: str
    release_tag: str | None = None

    @property
    def url(self):
        tag = self.release_tag or f"v{self.version}"
        return f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"


def version_tuple(value):
    if isinstance(value, str) and re.fullmatch(
        r"(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}", value
    ):
        return tuple(map(int, value.split(".")))
    return None


def select_offer(data, current, *, preview_tag=None):
    if not isinstance(data, dict):
        raise ValueError("Invalid update listing")
    tag = data.get("tag_name", "")
    if preview_tag is not None:
        if tag != preview_tag or not re.fullmatch(r"v[0-9.]+-preview\.[1-9][0-9]*", preview_tag):
            return None
        version = tag.split("-", 1)[0][1:]
    else:
        version = tag[1:] if isinstance(tag, str) and tag.startswith("v") else ""
    latest, running = version_tuple(version), version_tuple(current)
    if (
        not latest
        or not running
        or latest <= running
        or data.get("draft") is not False
        or data.get("prerelease") is not (preview_tag is not None)
    ):
        return None
    assets = data.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Missing assets")
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == ASSET]
    if len(matches) != 1:
        raise ValueError("Update package is missing or ambiguous")
    asset = matches[0]
    size, digest = asset.get("size"), asset.get("digest")
    if (
        asset.get("state") != "uploaded"
        or type(size) is not int
        or not 2 <= size <= MAX_PACKAGE
        or not isinstance(digest, str)
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest)
    ):
        raise ValueError("Invalid update metadata")
    return Offer(version, size, digest[7:], preview_tag)


class ReleaseRedirects(HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if (
            url.scheme != "https"
            or url.hostname not in self.hosts
            or url.port not in (None, 443)
            or url.username is not None
            or url.password is not None
        ):
            raise ValueError("Untrusted download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@contextmanager
def open_release(url, *, asset=False):
    hosts = (
        {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
        if asset
        else {"api.github.com"}
    )
    opener = build_opener(ReleaseRedirects(hosts))
    try:
        with opener.open(
            Request(url, headers={"User-Agent": "Auto-Skill-Portable"}), timeout=12
        ) as response:
            yield response
    except HTTPException as error:
        # urllib may surface protocol errors while reading, after opening succeeds.
        raise OSError("Update transfer interrupted") from error


class ReleaseUnavailable(OSError):
    def __init__(self, *, preview):
        super().__init__("Preview release unavailable" if preview else "Release unavailable")
        self.preview = preview


def check_latest(current):
    from urllib.error import HTTPError

    try:
        endpoint = (
            f"https://api.github.com/repos/{REPO}/releases/tags/{PREVIEW_TAG}"
            if PREVIEW_TAG
            else API
        )
        with open_release(endpoint) as response:
            payload = response.read(MAX_METADATA + 1)
    except HTTPError as error:
        if error.code == 404:
            raise ReleaseUnavailable(preview=bool(PREVIEW_TAG)) from error
        raise
    if len(payload) > MAX_METADATA:
        raise ValueError("Release metadata too large")
    return select_offer(json.loads(payload), current, preview_tag=PREVIEW_TAG)


def copy_verified(stream, output, offer, *, progress=None):
    sha = hashlib.sha256()
    length = 0
    deadline = time.monotonic() + 120
    while data := stream.read(256 * 1024):
        length += len(data)
        if length > offer.size or time.monotonic() > deadline:
            raise ValueError("Update size or time limit exceeded")
        sha.update(data)
        output.write(data)
        if progress is not None:
            progress(length)
    if length != offer.size or sha.hexdigest() != offer.digest:
        raise ValueError("Update integrity check failed")


def write_verified(stream, destination, offer, *, progress=None):
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0))
    try:
        with os.fdopen(fd, "wb") as output:
            copy_verified(stream, output, offer, progress=progress)
            output.flush()
            os.fsync(output.fileno())
    except (OSError, ValueError, HTTPException):
        destination.unlink(missing_ok=True)
        raise


def get_package(offer, *, progress=None):
    directory = Path(tempfile.mkdtemp(prefix="AutoSkill-download-"))
    package = directory / PACKAGE
    try:
        with open_release(offer.url, asset=True) as response:
            write_verified(response, package, offer, progress=progress)
        verify_package(package, offer)
    except (OSError, ValueError):
        package.unlink(missing_ok=True)
        directory.rmdir()
        raise
    return package


def clean_download(path):
    if path:
        path.unlink(missing_ok=True)
        path.parent.rmdir()


def spawn_exe(args):
    return subprocess.Popen(
        args,
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        cwd=Path(args[0]).parent,
        close_fds=True,
    )


def prepare_install(target, package, offer, *, language="en"):
    target = target.resolve(strict=True)
    stage = Path(tempfile.mkdtemp(prefix=PREFIX, dir=target.parent))
    staged_package = stage / PACKAGE
    helper = stage / WORKER
    try:
        with package.open("rb") as stream:
            write_verified(stream, staged_package, offer)
        verify_product(staged_package, offer.version)
        shutil.copyfile(target, helper)
        # Never use a shell for paths or pass arguments that alter user settings.
        spawn_exe(
            [
                str(helper),
                "--apply-portable-update",
                target.name,
                offer.version,
                str(offer.size),
                offer.digest,
                "vi" if language == "vi" else "en",
            ]
        )
    except (OSError, ValueError):
        staged_package.unlink(missing_ok=True)
        helper.unlink(missing_ok=True)
        stage.rmdir()
        raise


def await_replace(package, target, timeout=20):
    deadline = time.monotonic() + timeout
    while True:
        try:
            os.replace(package, target)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.2)


def sha256_stream(stream):
    digest = hashlib.sha256()
    while data := stream.read(256 * 1024):
        digest.update(data)
    return digest.digest()


def read_windows_product(path):
    import ctypes
    from ctypes import wintypes

    if sys.platform != "win32":
        raise OSError("Windows executable metadata requires Windows")

    # Read version resources without loading or running the candidate executable.
    version_dll = ctypes.WinDLL("version.dll", winmode=0x00000800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    size_of = version_dll.GetFileVersionInfoSizeW
    size_of.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    size_of.restype = wintypes.DWORD
    load_info = version_dll.GetFileVersionInfoW
    load_info.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
    load_info.restype = wintypes.BOOL
    query_info = version_dll.VerQueryValueW
    query_info.argtypes = [
        wintypes.LPCVOID,
        wintypes.LPCWSTR,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.UINT),
    ]
    query_info.restype = wintypes.BOOL

    filename = str(path.resolve(strict=True))
    size = size_of(filename, None)
    if not 0 < size <= MAX_METADATA:
        raise ValueError("Missing or oversized Windows version resource")
    buffer = ctypes.create_string_buffer(size)
    if not load_info(filename, 0, size, buffer):
        raise ValueError("Could not read Windows version resource")
    start = ctypes.addressof(buffer)
    end = start + size
    wchar_size = ctypes.sizeof(ctypes.c_wchar)

    def read_string(key):
        value = ctypes.c_void_p()
        chars = wintypes.UINT()
        # build.ps1 embeds en-US Unicode version strings in this table.
        name = f"\\StringFileInfo\\040904B0\\{key}"
        if not query_info(buffer, name, ctypes.byref(value), ctypes.byref(chars)):
            raise ValueError(f"Missing Windows {key}")
        address = value.value or 0
        if chars.value <= 1 or not start <= address <= end - chars.value * wchar_size:
            raise ValueError(f"Invalid Windows {key} range")
        return ctypes.wstring_at(address, chars.value - 1)

    return read_string("ProductName"), read_string("ProductVersion")


def verify_product(path, version):
    product_name, product_version = read_windows_product(path)
    expected = version_tuple(version)
    # The string ProductVersion is canonical X.Y.Z, not the four-part numeric PE version.
    if (
        product_name != PRODUCT_NAME
        or expected is None
        or version_tuple(product_version) != expected
    ):
        raise ValueError("Windows product name or version does not match the release")


def verify_package(path, offer):
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("Not a Windows executable")
        stream.seek(0)
        with open(os.devnull, "wb") as sink:
            copy_verified(stream, sink, offer)
    verify_product(path, offer.version)


def message(text):
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, text, "Auto Skill", 0x10)


def apply_install(args, current):
    worker = Path(sys.executable).resolve()
    stage = worker.parent
    if (
        not getattr(sys, "frozen", False)
        or worker.name != WORKER
        or not stage.name.startswith(PREFIX)
        or len(args) not in (4, 5)
    ):
        return
    filename, version, size_text, digest = args[:4]
    vi = len(args) == 5 and args[4] == "vi"
    if (
        not filename
        or Path(filename).name != filename
        or ":" in filename
        or Path(filename).suffix.lower() != ".exe"
        or not version_tuple(current)
        or not version_tuple(version)
        or version_tuple(version) <= version_tuple(current)
        or not re.fullmatch(r"[0-9]{1,9}", size_text)
        or int(size_text) > MAX_PACKAGE
        or not re.fullmatch(r"[a-f0-9]{64}", digest)
    ):
        return
    target = stage.parent / filename
    package, backup, ready = stage / PACKAGE, stage / "previous.exe", stage / "ready"
    swapped = False
    try:
        if target.resolve(strict=True) != target or target.is_symlink():
            raise ValueError("Unsafe update destination")
        with target.open("rb") as original, worker.open("rb") as helper:
            if sha256_stream(original) != sha256_stream(helper):
                raise ValueError("Installed executable changed")
        offer = Offer(version, int(size_text), digest)
        verify_package(package, offer)
        shutil.copyfile(target, backup)
        await_replace(package, target)
        swapped = True
        child = spawn_exe([str(target), "--portable-update-ready", str(stage), version])
        for _ in range(100):
            if ready.is_file():
                try:
                    backup.unlink(missing_ok=True)
                    ready.unlink(missing_ok=True)
                except OSError:
                    pass  # A cleanup failure must not undo an acknowledged update.
                return
            if child.poll() is not None:
                raise OSError("New version did not start")
            time.sleep(0.2)
        # Do not kill a live app based on a timeout; leave its rollback copy intact.
        message(
            f"Chưa xác nhận Auto Skill đã mở lại.\nBản sao: {backup}"
            if vi
            else f"Auto Skill could not confirm the restart.\nBackup: {backup}"
        )
    except (OSError, ValueError):
        if swapped:
            try:
                await_replace(backup, target, timeout=3)
                spawn_exe([str(target)])
            except OSError:
                message(
                    f"Không khôi phục được bản trước.\nBản sao: {backup}"
                    if vi
                    else f"Could not restore the previous version.\nBackup: {backup}"
                )
                return
        message(
            "Không cài được bản mới. Bản trước vẫn được giữ nguyên."
            if vi
            else "Could not install the update. The previous version was kept."
        )
    finally:
        package.unlink(missing_ok=True)
        if not swapped:
            backup.unlink(missing_ok=True)


def acknowledge_startup(args, version):
    if len(args) != 2 or args[1] != version:
        return
    target = Path(sys.executable).resolve()
    stage = Path(args[0])
    if (
        stage.is_absolute()
        and stage.parent == target.parent
        and stage.resolve() == stage
        and stage.name.startswith(PREFIX)
        and (stage / "previous.exe").is_file()
    ):
        (stage / "ready").touch(exist_ok=False)
        return stage
    return None


def finish_cleanup(stage):
    # A live helper or retained rollback file must not be removed.
    if (stage / "previous.exe").exists() or (stage / "ready").exists():
        return False
    try:
        (stage / WORKER).unlink(missing_ok=True)
        stage.rmdir()
    except OSError:
        return False
    return True
