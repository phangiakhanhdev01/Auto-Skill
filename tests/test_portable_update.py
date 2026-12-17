import ctypes
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import portable_update as update


class UpdateTests(unittest.TestCase):
    payload = b"MZfake-content"

    def release(self):
        return {
            "tag_name": "v1.1.5",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "name": update.ASSET,
                    "state": "uploaded",
                    "size": len(self.payload),
                    "digest": "sha256:" + hashlib.sha256(self.payload).hexdigest(),
                }
            ],
        }

    def test_only_newer_stable_exact_asset_with_digest_can_be_installed(self):
        data = self.release()
        offer = update.select_offer(data, "1.1.4")
        self.assertEqual(offer.version, "1.1.5")
        self.assertIsNone(update.select_offer(data, "1.1.5"))
        for tag in ("v1.1.5-beta.1", "v1.1.3", "v1.1.5/path"):
            with self.subTest(tag=tag):
                self.assertIsNone(update.select_offer({**data, "tag_name": tag}, "1.1.4"))
        for flag in ("draft", "prerelease"):
            self.assertIsNone(update.select_offer({**data, flag: True}, "1.1.4"))
        data["assets"][0]["digest"] = None
        with self.assertRaises(ValueError):
            update.select_offer(data, "1.1.4")

    def test_preview_channel_accepts_only_its_exact_prerelease(self):
        tag = "v1.1.5-preview.1"
        stable = self.release()
        preview = {**stable, "tag_name": tag, "prerelease": True}
        self.assertIsNone(update.select_offer(preview, "1.1.4"))
        self.assertIsNone(update.select_offer(stable, "1.1.4", preview_tag=tag))
        self.assertIsNone(update.select_offer(preview, "1.1.5", preview_tag=tag))
        self.assertIsNone(
            update.select_offer(
                {**preview, "tag_name": "v1.1.6-preview.1"}, "1.1.4", preview_tag=tag
            )
        )
        offer = update.select_offer(preview, "1.1.4", preview_tag=tag)
        self.assertEqual(offer.version, "1.1.5")
        self.assertTrue(offer.url.endswith(f"/{tag}/{update.ASSET}"))

    def test_accepts_exact_download_and_refuses_corrupted_or_extra_bytes(self):
        offer = update.select_offer(self.release(), "1.1.4")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "package")
            with io.BytesIO(self.payload) as stream:
                update.write_verified(stream, target, offer)
            self.assertEqual(target.read_bytes(), self.payload)
            for wrong in (b"MZ" + b"x" * (len(self.payload) - 2), self.payload + b"x", b"MZ"):
                target.unlink(missing_ok=True)
                with self.assertRaises(ValueError), io.BytesIO(wrong) as stream:
                    update.write_verified(stream, target, offer)
                self.assertFalse(target.exists())


class UpdateInstallTests(unittest.TestCase):
    old_exe = b"MZ-current-release"
    new_exe = b"MZ-next-release"
    metadata = "Auto Skill", "1.1.6"

    def setUp(self):
        directory = self.enter_directory()
        self.target = directory / "AutoSkill.exe"
        self.target.write_bytes(self.old_exe)
        self.stage = directory / ".auto-skill-update-fixture"
        self.stage.mkdir()
        self.worker = self.stage / "worker.exe"
        self.worker.write_bytes(self.old_exe)
        self.package = self.stage / "package.exe"
        self.package.write_bytes(self.new_exe)
        self.offer = update.Offer(
            "1.1.6", len(self.new_exe), hashlib.sha256(self.new_exe).hexdigest()
        )
        self.args = [self.target.name, self.offer.version, str(self.offer.size), self.offer.digest]

    def enter_directory(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # The worker resolves its executable path; Windows TEMP may use an 8.3 alias.
        return Path(temp.name).resolve()

    def apply(self):
        with patch.multiple(update.sys, executable=str(self.worker), frozen=True, create=True):
            update.apply_install(self.args, "1.1.5")

    def test_version_resource_string_must_fit_at_its_reported_offset(self):
        wchar_size = ctypes.sizeof(ctypes.c_wchar)

        for offset in (-wchar_size, 64 - wchar_size):

            def query(buffer, _key, value, chars):
                value._obj.value = ctypes.addressof(buffer) + offset
                chars._obj.value = 3
                return True

            version_api = Mock()
            version_api.GetFileVersionInfoSizeW.return_value = 64
            version_api.GetFileVersionInfoW.return_value = True
            version_api.VerQueryValueW.side_effect = query
            with (
                self.subTest(offset=offset),
                patch.object(update.sys, "platform", "win32"),
                patch.object(ctypes, "WinDLL", return_value=version_api, create=True),
                patch.object(ctypes, "wstring_at", return_value="Not a real read") as read_string,
            ):
                with self.assertRaises(ValueError):
                    update.read_windows_product(self.package)
                read_string.assert_not_called()

    def test_download_rejects_wrong_product_and_removes_temporary_file(self):
        download_dir = self.enter_directory()
        with (
            patch.object(update, "open_release", return_value=io.BytesIO(self.new_exe)),
            patch.object(update.tempfile, "mkdtemp", return_value=str(download_dir)),
            patch.object(update, "read_windows_product", return_value=("Other App", "1.1.6")),
            self.assertRaises(ValueError),
        ):
            update.get_package(self.offer)
        self.assertFalse(download_dir.exists())

    def test_worker_leaves_original_untouched_if_product_or_release_version_does_not_match(self):
        for metadata in (("Other App", "1.1.6"), ("Auto Skill", "1.1.5"), ("Auto Skill", "01.1.6")):
            with (
                self.subTest(metadata=metadata),
                patch.object(update, "read_windows_product", return_value=metadata),
                patch.object(
                    update, "spawn_exe", return_value=Mock(**{"poll.return_value": 1})
                ) as launch,
                patch.object(update, "message") as notify,
            ):
                self.package.write_bytes(self.new_exe)
                self.apply()
                self.assertEqual(self.target.read_bytes(), self.old_exe)
                self.assertFalse((self.stage / "previous.exe").exists())
                notify.assert_called_once()
                launch.assert_not_called()

    def test_worker_installs_release_using_python_310_hash_api(self):
        def acknowledge(args):
            self.assertEqual(Path(args[0]).read_bytes(), self.new_exe)
            (self.stage / "ready").touch()
            return Mock()

        with (
            patch.object(update, "hashlib", SimpleNamespace(sha256=hashlib.sha256)),
            patch.object(update, "read_windows_product", return_value=self.metadata),
            patch.object(update, "spawn_exe", side_effect=acknowledge),
            patch.object(update, "message") as notify,
        ):
            self.apply()
        self.assertEqual(self.target.read_bytes(), self.new_exe)
        self.assertFalse((self.stage / "previous.exe").exists())
        notify.assert_not_called()

    def test_prepare_install_rejects_mismatched_staged_version_before_launching_worker(self):
        with (
            patch.object(update, "read_windows_product", return_value=("Auto Skill", "1.1.5")),
            patch.object(update, "spawn_exe") as launch,
            self.assertRaises(ValueError),
        ):
            update.prepare_install(self.target, self.package, self.offer)
        launch.assert_not_called()
        self.assertEqual(self.target.read_bytes(), self.old_exe)
        self.assertEqual(list(self.target.parent.glob(".auto-skill-update-*")), [self.stage])

    def test_worker_restores_previous_executable_when_new_process_exits_before_acknowledgment(self):
        launched_versions = []

        def launch(args):
            launched_versions.append(Path(args[0]).read_bytes())
            return Mock(**{"poll.return_value": 1})

        with (
            patch.object(update, "read_windows_product", return_value=self.metadata),
            patch.object(update, "spawn_exe", side_effect=launch),
            patch.object(update, "message") as notify,
        ):
            self.apply()
        self.assertEqual(launched_versions, [self.new_exe, self.old_exe])
        self.assertEqual(self.target.read_bytes(), self.old_exe)
        self.assertFalse((self.stage / "previous.exe").exists())
        notify.assert_called_once()

    def test_acknowledged_update_is_not_rolled_back_when_backup_cannot_be_deleted(self):
        backup = self.stage / "previous.exe"
        launched_versions = []
        blocked_unlinks = []
        unlink = Path.unlink

        def unlink_path(path, *args, **kwargs):
            if path == backup:
                blocked_unlinks.append(path)
                raise PermissionError("Backup is temporarily locked")
            return unlink(path, *args, **kwargs)

        def launch(args):
            launched_versions.append(Path(args[0]).read_bytes())
            (self.stage / "ready").touch()
            return Mock()

        with (
            patch.object(update, "read_windows_product", return_value=self.metadata),
            patch.object(Path, "unlink", new=unlink_path),
            patch.object(update, "spawn_exe", side_effect=launch),
            patch.object(update, "message"),
        ):
            self.apply()
        self.assertEqual(launched_versions, [self.new_exe])
        self.assertEqual(self.target.read_bytes(), self.new_exe)
        self.assertIn(backup, blocked_unlinks)
        self.assertEqual(backup.read_bytes(), self.old_exe)
