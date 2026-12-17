import ctypes
import json
import math
import msvcrt
import os
import queue
import re
import sys
import tempfile
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from collections import deque
from ctypes import wintypes
from pathlib import Path
from tkinter import filedialog, ttk
from typing import NamedTuple

import portable_update

if sys.platform != "win32":
    raise SystemExit("Ứng dụng này chỉ hỗ trợ Windows.")


WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001
MOD_NOREPEAT = 0x4000
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
HOTKEY_POLL_MS = 40
HOTKEY_STOP_ALIAS = 0x100
HOTKEY_TOGGLE = 1
HOTKEY_STOP = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
GA_ROOT = 2
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
EXTENDED_VIRTUAL_KEYS = frozenset(
    {
        0x21,
        0x22,
        0x23,
        0x24,
        0x25,
        0x26,
        0x27,
        0x28,  # PgUp/PgDn/End/Home/arrows
        0x2C,
        0x2D,
        0x2E,  # Print Screen, Insert, Delete
        0x5B,
        0x5C,
        0x5D,  # Win trái/phải, Menu
        0x6F,
        0x90,  # Num /, Num Lock
        0xA3,
        0xA5,  # Ctrl phải, Alt phải
    }
)
INPUT_KEYBOARD = 1
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_XDOWN = 0x0080
MOUSEEVENTF_XUP = 0x0100
XBUTTON1 = 0x0001
XBUTTON2 = 0x0002
KEY_PRESS_HOLD_SECONDS = 0.035
MOUSE_TARGET_RETRY_MS = 250
MOUSE_TARGET_STATUS = "Đã tạm bỏ qua nút chuột · Hãy đưa con trỏ vào cửa sổ game"
AUTO_SAFETY_FACTOR = 1.2
AUTO_INTERVAL_ROUNDING_MS = 50
DEFAULT_SKILL_COUNT = 5
LANGUAGE_OPTIONS = ("vi", "en")


class Rhea:
    """Dark Rhea-inspired tokens; Tk keeps native widget and focus behavior."""

    BACKGROUND = "#252527"
    CARD = "#2e2e31"
    FIELD = "#363639"
    SECONDARY = "#3d3d41"
    SECONDARY_HOVER = "#49494e"
    FOREGROUND = "#fafafa"
    BRIGHT = "#ffffff"
    MUTED_FOREGROUND = "#a1a1aa"
    SUBTLE_FOREGROUND = "#a1a1a1"
    SECONDARY_FOREGROUND = "#d4d4d8"
    FIELD_BORDER = "#626267"
    BORDER = "#48484c"
    PRIMARY = "#d9a441"
    FOCUS = "#adb0b8"
    DISABLED = "#343437"
    DISABLED_FILL = "#39393c"
    RAISED = "#39393d"
    SUCCESS = "#86d8ab"
    SUCCESS_BRIGHT = "#a2e9bf"
    STOP = "#743a40"
    STOP_HOVER = "#8b434b"
    PRIMARY_FOREGROUND = "#201604"
    PRIMARY_HOVER = "#efbd61"
    SELECTED_TAB = "#424347"
    SELECTED_ROW = "#4f5157"
    FONT_FAMILY = "Segoe UI"
    CAPTION_FONT = (FONT_FAMILY, 8)
    CAPTION_STRONG_FONT = (FONT_FAMILY, 8, "bold")
    CONTROL_FONT = (FONT_FAMILY, 9)
    CONTROL_STRONG_FONT = (FONT_FAMILY, 9, "bold")
    BODY_FONT = (FONT_FAMILY, 10)
    SECTION_FONT = (FONT_FAMILY, 10, "bold")
    TAB_FONT = SECTION_FONT
    DIALOG_TITLE_FONT = (FONT_FAMILY, 11, "bold")
    ABOUT_TITLE_FONT = (FONT_FAMILY, 14, "bold")

    CONTROL_HEIGHT = 24
    MAIN_ACTION_HEIGHT = 30
    TAB_HEIGHT = 26
    TAB_HORIZONTAL_PADDING = 14
    WINDOW_SIDE_INSET = 15
    WORKSPACE_PAGE_PADDING = 5

    @classmethod
    def tab_padding(cls, master):
        font = tkfont.Font(master=master, font=cls.TAB_FONT)
        scale = float(master.tk.call("tk", "scaling")) / (96 / 72)
        # The Clam tab layout adds 4 px outside the font and custom padding.
        extra = max(0, round(cls.TAB_HEIGHT * scale) - font.metrics("linespace") - 4)
        return (
            cls.TAB_HORIZONTAL_PADDING,
            extra // 2,
            cls.TAB_HORIZONTAL_PADDING,
            extra - extra // 2,
        )

    @classmethod
    def control_height(cls, master):
        font = tkfont.Font(master=master, font=cls.CONTROL_FONT)
        scale = float(master.tk.call("tk", "scaling")) / (96 / 72)
        return max(round(cls.CONTROL_HEIGHT * scale), font.metrics("linespace") + 8)


RUNTIME_STATE_DISPLAY = {
    "stopped": ("Đã dừng", "Stopped", Rhea.SECONDARY_FOREGROUND),
    "waiting": ("Chờ game đã chọn", "Waiting for selected game", Rhea.SECONDARY_FOREGROUND),
    "running": ("Đang chạy", "Running", Rhea.FOREGROUND),
    "releasing": ("Đang nhả phím/nút", "Releasing keys", Rhea.SECONDARY_FOREGROUND),
}

DIALOG_BUTTON_LABELS = {
    "retry": {"vi": "Thử lại", "en": "Retry"},
    "stay": {"vi": "Ở lại", "en": "Stay"},
    "quit_without_saving": {"vi": "Thoát không lưu", "en": "Quit without saving"},
    "close": {"vi": "Đóng", "en": "Close"},
    "yes": {"vi": "Có", "en": "Yes"},
    "delete": {"vi": "Xóa", "en": "Delete"},
    "no": {"vi": "Không", "en": "No"},
    "cancel": {"vi": "Hủy", "en": "Cancel"},
    "accept": {"vi": "Đồng ý", "en": "OK"},
}
RELEASES_URL = "https://github.com/phangiakhanhdev01/Auto-Skill/releases"

ENGLISH_TEXT = {
    MOUSE_TARGET_STATUS: "Mouse action skipped · Move the pointer over the game window",
    "Kênh thử nghiệm": "Preview channel",
    "Kiểm tra cập nhật": "Check for updates",
    "Đang kiểm tra": "Checking for updates",
    "Đang tải bản {version}": "Downloading {version}",
    "Sẵn sàng cài bản {version}": "Version {version} is ready",
    "Bạn đang dùng bản mới nhất của kênh này.": "You have the latest version on this channel.",
    "Chưa có bản phát hành.": "No release is available yet.",
    "Không tìm thấy bản thử trên GitHub.": "The preview release could not be found on GitHub.",
    "Đang xác minh bản {version}": "Verifying {version}",
    "Đã cập nhật lên {version}": "Updated to {version}",
    "Thử lại cập nhật": "Retry update",
    "Dừng kỹ năng trước khi cập nhật.": "Stop skills before installing the update.",
    "Không kiểm tra được. Thử lại sau.": "Could not check for updates. Try again.",
    "Không tải được. Thử lại sau.": "Could not download the update. Try again.",
    "Không cài được bản mới": "Could not install the update",
    "Bản hiện tại vẫn được giữ nguyên.": "Your current version was kept.",
    "Cài và khởi động lại": "Install and restart",
    "Có bản cập nhật": "Update ready",
    "Kỹ năng": "Skills",
    "Cài đặt": "Settings",
    "Giới thiệu": "About",
    "Thời gian": "Timing",
    "Phiên bản {version}": "Version {version}",
    "Gửi phím theo hồ sơ cho cửa sổ bạn chọn.": "Send keystrokes from a profile to your selected window.",
    "Bản mới trên GitHub": "Updates on GitHub",
    "Mở GitHub Releases": "Open GitHub Releases",
    "Không mở được trình duyệt": "Could not open a browser",
    "Không tìm thấy game": "Game not found",
    "Tệp game không còn ở vị trí đã chọn. Hãy chọn lại game.": (
        "The game file is no longer in the selected location. Choose the game again."
    ),
    "Không lưu được game": "Could not save game",
    "Game đã chọn không đổi. Hãy thử lại.": "The selected game has not changed. Try again.",
    "Hồ sơ '{name}' đã tồn tại.": "Profile '{name}' already exists.",
    "Xóa hồ sơ ‘{name}’?": "Delete profile ‘{name}’?",
    "Xóa hồ sơ ‘{name}’ và bỏ thay đổi chưa lưu?": "Delete profile ‘{name}’ and discard unsaved changes?",
    "Không lưu được cài đặt": "Could not save settings",
    "Nếu thoát ngay, các thay đổi cài đặt chưa lưu sẽ bị mất.": (
        "If you quit now, unsaved settings changes will be lost."
    ),
    "Cài đặt đã thay đổi. Mở lại ứng dụng để dùng bản mới nhất.": (
        "Settings have changed. Reopen the app to load the latest version."
    ),
    "Không đọc được cài đặt gốc. Tệp vẫn được giữ nguyên. Mở lại ứng dụng sau khi kiểm tra tệp.": (
        "The original settings couldn't be read and were kept. Check the file, then reopen the app."
    ),
    "Cửa sổ khác đang lưu cài đặt. Bạn có thể thử lại.": (
        "Another window is saving settings. You can try again."
    ),
    "CẤU HÌNH": "PROFILE",
    "Hiện tại": "Current",
    "THÊM": "ADD",
    "SỬA": "EDIT",
    "XÓA": "DELETE",
    "LƯU": "SAVE",
    "LƯU THÀNH": "SAVE AS",
    "Tùy chọn": "Options",
    "Tạo hồ sơ": "New profile",
    "Đổi tên": "Rename",
    "Lưu thành": "Save as",
    "Xóa hồ sơ": "Delete profile",
    "Chưa lưu": "Unsaved",
    "KỸ NĂNG": "SKILLS",
    "DÙNG": "ON",
    "NHÓM PHÍM": "KEY GROUP",
    "PHÍM": "KEY",
    "Phím": "Key",
    "CHẾ ĐỘ": "MODE",
    "Hồi chiêu (s)": "Cooldown (s)",
    "Nhịp lặp khi hồi chiêu = 0": "Repeat when cooldown = 0",
    "Khoảng cách giữa phím": "Gap between key presses",
    "TỰ TÍNH": "AUTO",
    "PHÍM TẮT TOÀN CỤC": "GLOBAL HOTKEYS",
    "Hành động": "Action",
    "Tổ hợp": "Modifier",
    "Bắt đầu / dừng": "Start / stop",
    "Dừng ngay": "Stop now",
    "BẮT ĐẦU": "START",
    "DỪNG": "STOP",
    "DỪNG NGAY": "STOP NOW",
    "ĐẶT LẠI": "RESET",
    "ÁP DỤNG PHÍM TẮT": "APPLY HOTKEYS",
    "Chọn game": "Choose game",
    "Thêm ô": "Add slot",
    "Ô {slot}: nhập hồi chiêu từ 0 đến 3600 giây.": "Slot {slot}: enter a cooldown from 0 to 3600 seconds.",
    "Cửa sổ đang mở": "Open window",
    "Tìm": "Search",
    "Không tìm thấy cửa sổ phù hợp.": "No matching windows.",
    "Chọn": "Select",
    "Hủy": "Cancel",
    "Làm mới": "Refresh",
    "Chọn tệp EXE": "Browse EXE",
    "Không có cửa sổ phù hợp.": "No eligible windows.",
    "Cửa sổ đã thay đổi. Hãy chọn lại.": "The window changed. Select it again.",
    "Hãy chọn cửa sổ hoặc tệp EXE của game.": "Choose a window or the game's EXE.",
    "Chưa chọn game": "No game selected",
    "Chọn tệp EXE của game": "Choose the game's EXE",
    "Tệp thực thi": "Executable files",
    "Game không hợp lệ": "Invalid game",
    "Hãy chọn tệp EXE của game.": "Select the game's EXE.",
    "Chỉ gửi phím khi game đã chọn đang ở trước.": "Input is sent only while the selected game is in the foreground.",
    "Chữ cái": "Letters",
    "Số hàng trên": "Number row",
    "Phím chức năng": "Function keys",
    "Điều hướng": "Navigation",
    "Bàn phím số": "Numpad",
    "Dấu câu": "Punctuation",
    "Chuột": "Mouse",
    "Bấm": "Press",
    "Giữ": "Hold",
    "Không": "None",
    "Shift trái": "Left Shift",
    "Shift phải": "Right Shift",
    "Ctrl trái": "Left Ctrl",
    "Ctrl phải": "Right Ctrl",
    "Alt trái": "Left Alt",
    "Alt phải": "Right Alt",
    "Mũi tên lên": "Up Arrow",
    "Mũi tên xuống": "Down Arrow",
    "Mũi tên trái": "Left Arrow",
    "Mũi tên phải": "Right Arrow",
    "Windows trái": "Left Windows",
    "Windows phải": "Right Windows",
    "Chuột trái": "Left Mouse",
    "Chuột phải": "Right Mouse",
    "Chuột giữa": "Middle Mouse",
    "Chuột X1": "Mouse X1",
    "Chuột X2": "Mouse X2",
    "Đã dừng · Chờ bạn bắt đầu": "Stopped · Ready",
    "Đã lưu profile: {name}": "Saved profile: {name}",
    "Không lưu được profile: {error}": "Could not save profile: {error}",
    "Không lưu được cài đặt: {error}": "Could not save settings: {error}",
    "Đã đạt giới hạn": "Limit reached",
    "Tất cả phím hiện có đã được gán.": "All available keys are already assigned.",
    "Tên chưa hợp lệ": "Invalid name",
    "Nhập tên cho cấu hình.": "Enter a profile name.",
    "Tên quá dài": "Name too long",
    "Tên cấu hình tối đa 40 ký tự.": "Profile names can contain up to 40 characters.",
    "Lưu profile thành": "Save profile as",
    "Tên cấu hình:": "Profile name:",
    "Ghi đè profile": "Overwrite profile",
    "Hồ sơ '{name}' đã tồn tại. Ghi đè?": "Profile '{name}' already exists. Overwrite it?",
    "Profile mới": "New profile",
    "Profile mới {suffix}": "New profile {suffix}",
    "Hồ sơ chưa lưu": "Unsaved profile",
    "Lưu thay đổi của profile '{name}' trước khi tạo profile mới?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.": "Save changes to '{name}' before creating a new profile?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    "Đã tạo profile mặc định: {name}": "Created default profile: {name}",
    "Đổi tên hồ sơ": "Rename profile",
    "Tên mới:": "New name:",
    "Tên đã tồn tại": "Name already exists",
    "Tên mới '{name}' đã tồn tại.": "A profile named '{name}' already exists.",
    "Lưu thay đổi của profile '{name}' trước khi đổi tên?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ nguyên tên.": "Save changes to '{name}' before renaming it?\n\nChoose No to discard changes or Cancel to keep the current name.",
    "Đã đổi tên hồ sơ thành: {name}": "Renamed profile to: {name}",
    "Không tìm thấy profile": "Profile not found",
    "Chọn một cấu hình đã lưu để nạp.": "Select a saved profile to load.",
    "Lưu thay đổi của profile '{name}' trước khi chuyển?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.": "Save changes to '{name}' before switching?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    "Đã nạp profile: {name}": "Loaded profile: {name}",
    "Không thể xóa": "Cannot delete",
    "Cần giữ lại ít nhất một hồ sơ.": "At least one profile must remain.",
    "Xóa profile": "Delete profile",
    "Xóa profile '{name}'?": "Delete profile '{name}'?",
    "Lưu thay đổi của profile '{name}' trước khi xóa?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ profile.": "Save changes to '{name}' before deleting it?\n\nChoose No to discard changes or Cancel to keep the profile.",
    "Đã xóa hồ sơ {name}; đã nạp {replacement}": "Deleted profile {name}; loaded {replacement}",
    "Không thể hoàn tất xóa hồ sơ hoặc khôi phục cài đặt. Hãy mở lại ứng dụng để nạp dữ liệu mới nhất.": (
        "Could not restore settings after the profile deletion failed. Reopen the app to load the latest data."
    ),
    "Không đăng ký được {hotkey}: tổ hợp này đang được ứng dụng khác sử dụng.": (
        "Could not register {hotkey}: this shortcut is already in use by another application."
    ),
    "Không đăng ký được {hotkey}: Windows báo lỗi {code}.": "Could not register {hotkey}: Windows error {code}.",
    "Chưa thể bắt đầu: hãy chọn và áp dụng phím Dừng ngay trong Cài đặt.": (
        "Start is locked: choose and apply an Emergency Stop shortcut in Settings."
    ),
    "Đang chờ Windows xác nhận phím Dừng ngay.": "Waiting for Windows to confirm the Emergency Stop shortcut.",
    "Bộ xử lý phím tắt đã dừng. Hãy mở lại ứng dụng.": "The hotkey service stopped. Restart the app.",
    "Hãy dừng trước khi đổi phím tắt.": "Stop before changing hotkeys.",
    "Hãy chờ áp dụng phím tắt xong rồi thử đặt lại.": "Wait for the hotkeys to finish applying, then try resetting again.",
    "Hãy mở lại ứng dụng trước khi đặt lại mặc định.": "Restart the app before resetting defaults.",
    "tổ hợp này đang được ứng dụng khác sử dụng": "this shortcut is already in use by another application",
    "Windows báo lỗi {code}: {error}": "Windows error {code}: {error}",
    "Phím tắt bị trùng": "Duplicate hotkeys",
    "Phím này dành cho Dừng ngay": "This key is reserved for Emergency Stop",
    "Chọn phím kỹ năng khác hoặc đổi phím Dừng ngay trong Cài đặt.": (
        "Choose another skill key or change the Emergency Stop shortcut in Settings."
    ),
    "Chưa thể bắt đầu: không đăng ký được phím Dừng ngay khi giữ phím bổ trợ. Hãy đổi phím Dừng ngay hoặc bỏ phím bổ trợ khỏi ô kỹ năng.": (
        "Start is locked: Emergency Stop could not be registered with a skill modifier. "
        "Change the Emergency Stop shortcut or remove the modifier skill."
    ),
    "Hai hành động cần dùng các tổ hợp phím khác nhau.": "The two actions must use different shortcuts.",
    "Đang áp dụng phím tắt...": "Applying hotkeys...",
    "Đã đăng ký phím tắt: {labels}": "Registered hotkeys: {labels}",
    "Đã áp dụng phím tắt mới": "New hotkeys applied",
    "Đã cập nhật": "Updated",
    "Phím tắt mới đã được áp dụng và lưu.": "The new hotkeys are active and saved.",
    "Không lưu được phím tắt": "Could not save hotkeys",
    "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau.": "The new hotkeys are active but weren't saved for the next launch.",
    "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau.\n{detail}": "The new hotkeys are active but weren't saved for the next launch.\n{detail}",
    "Không áp dụng được phím tắt": "Could not apply hotkeys",
    "Chưa chọn kỹ năng": "No skills selected",
    "Hãy bật ít nhất một ô kỹ năng.": "Enable at least one skill slot.",
    "Phím bị trùng": "Duplicate keys",
    "Mỗi ô kỹ năng cần dùng một phím khác nhau.": "Each skill slot must use a different key.",
    "Thông số chưa hợp lệ": "Invalid settings",
    "Kiểm tra khoảng nghỉ giữa phím và các hồi chiêu đã nhập.": "Check the key delay and entered cooldowns.",
    "Khoảng nghỉ chưa hợp lệ": "Invalid key delay",
    "Khoảng nghỉ giữa các phím phải nằm trong khoảng 20 đến 1000 ms.": "Key delay must be between 20 and 1000 ms.",
    "Hồi chiêu chưa hợp lệ": "Invalid cooldown",
    "Nhập thời gian hồi chiêu từ 0 đến 3600 giây.": "Enter a cooldown between 0 and 3600 seconds.",
    "Lịch vượt tốc độ gửi": "Input schedule exceeds capacity",
    "Cooldown đã nhập cần {load:.2f} phím/giây, trong khi tốc độ gửi ước tính là {capacity:.2f} phím/giây. Hãy tăng cooldown, giảm số ô bật hoặc giảm khoảng nghỉ.": "The entered cooldowns require {load:.2f} inputs/second, while estimated capacity is {capacity:.2f}. Increase cooldowns, enable fewer slots, or reduce the key delay.",
    "Không thể tự tính nhịp": "Cannot calculate interval",
    "Nhịp phù hợp vượt giới hạn 10000 ms. Hãy giảm số kỹ năng bật hoặc thay đổi cooldown.": "The suggested interval exceeds 10000 ms. Enable fewer skills or adjust cooldowns.",
    "Đã đặt nhịp mặc định {interval} ms cho {count} kỹ năng không đặt cooldown. Khoảng nghỉ giữa phím giữ ở {gap} ms.": "Set default interval to {interval} ms for {count} skills without cooldowns. Key delay remains {gap} ms.",
    "Các kỹ năng đều có cooldown riêng; nhịp mặc định không ảnh hưởng. Tải ước tính {load:.2f}/{capacity:.2f} phím/giây.": "All skills have individual cooldowns; the default interval does not apply. Estimated load: {load:.2f}/{capacity:.2f} inputs/second.",
    "Cấu hình tự động": "Automatic configuration",
    "Đặt lại mặc định": "Reset to defaults",
    "Đưa profile hiện tại và phím tắt toàn cục về mặc định?\n\nThao tác này sẽ thay thế các thiết lập hiện tại.": "Reset the current profile and global hotkeys to their defaults?\n\nThis will replace the current settings.",
    "Giá trị chưa hợp lệ": "Invalid value",
    "Khoảng cách phải là số nguyên từ 100 đến 10000 ms.": "Interval must be a whole number between 100 and 10000 ms.",
    "Khoảng cách phải nằm trong khoảng 100 đến 10000 ms.": "Interval must be between 100 and 10000 ms.",
    "Khoảng cách giữa các phím phải là số nguyên từ 20 đến 1000 ms.": "Key delay must be a whole number between 20 and 1000 ms.",
    "Đang chờ cửa sổ game đã chọn": "Waiting for selected game",
    "Một hoặc nhiều phím/nút chuột không được xác nhận đã nhả. Hãy kiểm tra đầu vào game.\n": "Windows did not confirm that one or more keys or mouse buttons were released. Check the game input.\n",
    "Không nhả được phím giữ": "Could not release held input",
    "Đang thử nhả phím/nút chưa xác nhận": "Retrying unconfirmed key/button releases",
    "Đang chạy · Tất cả kỹ năng đang hồi ({remaining:.1f}s)": "Running · All skills on cooldown ({remaining:.1f}s)",
    "Đang chờ game · Cửa sổ hiện tại: {window}": "Waiting for game · Current window: {window}",
    "Đang chờ game · Không đọc được cửa sổ hiện tại": "Waiting for game · Could not identify the current window",
    "Đang chờ game · Hãy đưa game đã chọn lên trước": "Waiting for game · Bring the selected game to the foreground",
    "Đợt gửi: {action} {key} · {sent}/{total} · còn {pending} chưa gửi": "Batch: {action} {key} · {sent}/{total} · {pending} remaining",
    "Đợt gửi hoàn tất: {sent}/{total} · {action} {key}": "Batch complete: {sent}/{total} · {action} {key}",
    "đang giữ": "holding",
    "đã gửi": "sent",
    "Không gửi được phím": "Could not send input",
    "Không nhận diện được phím {key!r}.": "Unrecognized key {key!r}.",
    "Windows không xác nhận phím đã gửi. Hãy chạy ứng dụng cùng quyền với game và đảm bảo game đã chọn đang ở phía trước.": "Windows did not confirm the input. Run the app with the same privileges as the game and ensure the selected game is in the foreground.",
    "Windows không xác nhận thao tác nhả phím/nút chuột.": "Windows did not confirm the key or mouse button release.",
    "Lưu thay đổi của hồ sơ '{name}' trước khi thoát?\n\nChọn Không để bỏ thay đổi hoặc Hủy để tiếp tục sử dụng ứng dụng.": "Save changes to '{name}' before exiting?\n\nChoose No to discard changes or Cancel to keep using the app.",
    "Vẫn chưa nhả được một số phím/nút chuột. Hãy kiểm tra đầu vào game.\n\nVẫn thoát ứng dụng?": "Some keys or mouse buttons are still not released. Check the game input.\n\nExit anyway?",
    "H\u1ed3 s\u01a1 \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.": "Profiles changed outside this window. Reopen the app to load the latest version.",
    "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u h\u1ed3 s\u01a1. H\u00e3y th\u1eed l\u1ea1i.": "Another window is saving profiles. Try again.",
    "C\u00e0i \u0111\u1eb7t \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.": "Settings changed outside this window. Reopen the app to load the latest version.",
    "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u c\u00e0i \u0111\u1eb7t. H\u00e3y th\u1eed l\u1ea1i.": "Another window is saving settings. Try again.",
}
ENGLISH_TEXT_REVERSE = {english: vietnamese for vietnamese, english in ENGLISH_TEXT.items()}
ENGLISH_DYNAMIC_TEXT = (
    (r"Không nhận diện được phím (.+)\.", "Unrecognized key {0}."),
    (
        r"Một hoặc nhiều phím/nút chuột không được xác nhận đã nhả\. Hãy kiểm tra đầu vào game\.\n(.*)",
        "Windows did not confirm that one or more keys or mouse buttons were released. Check the game input.\n{0}",
    ),
    (r"Hồ sơ '(.+)' đã tồn tại\. Ghi đè\?", "Profile '{0}' already exists. Overwrite it?"),
    (r"Hồ sơ '(.+)' đã tồn tại\.", "Profile '{0}' already exists."),
    (r"Xóa profile '(.+)'\?", "Delete profile '{0}'?"),
    (
        r"Lưu thay đổi của profile '(.+)' trước khi tạo profile mới\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại\.",
        "Save changes to '{0}' before creating a new profile?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    ),
    (
        r"Lưu thay đổi của profile '(.+)' trước khi đổi tên\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ nguyên tên\.",
        "Save changes to '{0}' before renaming it?\n\nChoose No to discard changes or Cancel to keep the current name.",
    ),
    (
        r"Lưu thay đổi của profile '(.+)' trước khi chuyển\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại\.",
        "Save changes to '{0}' before switching?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    ),
    (
        r"Lưu thay đổi của profile '(.+)' trước khi xóa\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ profile\.",
        "Save changes to '{0}' before deleting it?\n\nChoose No to discard changes or Cancel to keep the profile.",
    ),
    (
        r"Lưu thay đổi của hồ sơ '(.+)' trước khi thoát\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để tiếp tục sử dụng ứng dụng\.",
        "Save changes to '{0}' before exiting?\n\nChoose No to discard changes or Cancel to keep using the app.",
    ),
    (r"Đã lưu profile: (.+)", "Saved profile: {0}"),
    (r"Không lưu được profile: (.*)", "Could not save profile: {0}"),
    (r"Không lưu được cài đặt: (.*)", "Could not save settings: {0}"),
    (r"Đã tạo profile mặc định: (.+)", "Created default profile: {0}"),
    (r"Đã đổi tên hồ sơ thành: (.+)", "Renamed profile to: {0}"),
    (r"Đã nạp profile: (.+)", "Loaded profile: {0}"),
    (r"Đã xóa hồ sơ (.+); đã nạp (.+)", "Deleted profile {0}; loaded {1}"),
    (r"Đã đăng ký phím tắt: (.+)", "Registered hotkeys: {0}"),
    (r"Đang chờ game · Cửa sổ hiện tại: (.+)", "Waiting for game · Current window: {0}"),
)
HOTKEY_MODIFIERS = {
    "Không": 0,
    "Ctrl": MOD_CONTROL,
    "Alt": MOD_ALT,
    "Shift": MOD_SHIFT,
    "Ctrl+Alt": MOD_CONTROL | MOD_ALT,
    "Ctrl+Shift": MOD_CONTROL | MOD_SHIFT,
    "Alt+Shift": MOD_ALT | MOD_SHIFT,
}
# Side-specific VKs distinguish a modifier held by AutoSkill from its other, user-held side.
HOTKEY_MODIFIER_VKS = {
    MOD_CONTROL: (0xA2, 0xA3),
    MOD_ALT: (0xA4, 0xA5),
    MOD_SHIFT: (0xA0, 0xA1),
    MOD_WIN: (0x5B, 0x5C),
}
MODIFIER_BY_VK = {vk: mask for mask, sides in HOTKEY_MODIFIER_VKS.items() for vk in sides}
HOTKEY_KEYS = {f"F{number}": 0x6F + number for number in range(1, 13)}
KEY_OPTIONS = tuple(HOTKEY_KEYS)
MODIFIER_OPTIONS = tuple(HOTKEY_MODIFIERS)
KEY_GROUPS = {
    "Chữ cái": {chr(code): code for code in range(ord("A"), ord("Z") + 1)},
    "Số hàng trên": {str(number): 0x30 + number for number in range(10)},
    "Phím chức năng": {f"F{number}": 0x6F + number for number in range(1, 25)},
    "Điều hướng": {
        "Escape": 0x1B,
        "Tab": 0x09,
        "Caps Lock": 0x14,
        "Shift trái": 0xA0,
        "Shift phải": 0xA1,
        "Ctrl trái": 0xA2,
        "Ctrl phải": 0xA3,
        "Alt trái": 0xA4,
        "Alt phải": 0xA5,
        "Space": 0x20,
        "Enter": 0x0D,
        "Backspace": 0x08,
        "Insert": 0x2D,
        "Delete": 0x2E,
        "Home": 0x24,
        "End": 0x23,
        "Page Up": 0x21,
        "Page Down": 0x22,
        "Mũi tên lên": 0x26,
        "Mũi tên xuống": 0x28,
        "Mũi tên trái": 0x25,
        "Mũi tên phải": 0x27,
        "Print Screen": 0x2C,
        "Scroll Lock": 0x91,
        "Pause": 0x13,
        "Num Lock": 0x90,
        "Menu": 0x5D,
        "Windows trái": 0x5B,
        "Windows phải": 0x5C,
    },
    "Bàn phím số": {
        **{f"Num {number}": 0x60 + number for number in range(10)},
        "Num *": 0x6A,
        "Num +": 0x6B,
        "Num -": 0x6D,
        "Num .": 0x6E,
        "Num /": 0x6F,
    },
    "Dấu câu": {
        ";": 0xBA,
        "=": 0xBB,
        ",": 0xBC,
        "-": 0xBD,
        ".": 0xBE,
        "/": 0xBF,
        "`": 0xC0,
        "[": 0xDB,
        "\\": 0xDC,
        "]": 0xDD,
        "'": 0xDE,
        "Intl Backslash": 0xE2,
    },
    "Chuột": {
        "Chuột trái": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, 0),
        "Chuột phải": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, 0),
        "Chuột giữa": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, 0),
        "Chuột X1": (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, XBUTTON1),
        "Chuột X2": (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, XBUTTON2),
    },
}
KEY_GROUP_OPTIONS = tuple(KEY_GROUPS)
SKILL_PRESS_MODES = ("Bấm", "Giữ")
KEY_BINDINGS = {
    key: ("mouse", binding) if group_name == "Chuột" else ("keyboard", binding)
    for group_name, group in KEY_GROUPS.items()
    for key, binding in group.items()
}
KEY_TO_GROUP = {key: group_name for group_name, group in KEY_GROUPS.items() for key in group}

ULONG_PTR = ctypes.c_size_t


def resource_path(relative_path):
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return bundle_root / relative_path


def _read_optional_bytes(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _json_bytes(data):
    return json.dumps(data, ensure_ascii=False, indent=2).replace("\n", os.linesep).encode("utf-8")


def _write_json_atomically(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = _json_bytes(data)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
        return payload
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass


try:
    APP_VERSION = resource_path("VERSION").read_text(encoding="ascii").strip()
except (OSError, UnicodeDecodeError):
    APP_VERSION = "dev"


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", ULONG_PTR),
        ("lParam", ctypes.c_ssize_t),
        ("time", wintypes.DWORD),
        ("pt", POINT),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.PeekMessageW.argtypes = [
    ctypes.POINTER(MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
    wintypes.UINT,
]
user32.PeekMessageW.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wintypes.BOOL
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = ctypes.c_short
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
kernel32.GetTickCount.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def _dialog_work_area(parent):
    monitor = user32.MonitorFromWindow(parent.winfo_id(), 2)  # nearest monitor
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(info)
    if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        rect = info.rcWork
        return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, parent.winfo_screenwidth(), parent.winfo_screenheight()


def _fit_dialog_geometry(parent_bounds, work_area, requested):
    px, py, pw, ph = parent_bounds
    left, top, right, bottom = work_area
    width = min(requested[0], max(1, right - left))
    height = min(requested[1], max(1, bottom - top))
    x = max(left, min(px + (pw - width) // 2, right - width))
    y = max(top, min(py + (ph - height) // 2, bottom - height))
    return width, height, x, y


def normalize_game_path(value):
    if not isinstance(value, str) or not value or "\0" in value:
        return ""
    path = Path(value)
    if not path.is_absolute() or path.suffix.casefold() != ".exe":
        return ""
    return os.path.normcase(os.path.normpath(value))


def window_process_id(window):
    process_id = wintypes.DWORD()
    if not window or not user32.GetWindowThreadProcessId(window, ctypes.byref(process_id)):
        return 0
    return process_id.value


def process_executable(pid):
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return ""

    try:
        image_path = ctypes.create_unicode_buffer(32768)
        path_length = wintypes.DWORD(len(image_path))
        if not kernel32.QueryFullProcessImageNameW(
            process, 0, image_path, ctypes.byref(path_length)
        ):
            return ""
        return normalize_game_path(image_path.value)
    finally:
        kernel32.CloseHandle(process)


def foreground_process_path():
    window = user32.GetForegroundWindow()
    pid = window_process_id(window)
    if not pid:
        return ""
    path = process_executable(pid)
    if user32.GetForegroundWindow() != window:
        return ""
    return path


def cursor_is_over_target_foreground(target_path):
    window = user32.GetForegroundWindow()
    pid = window_process_id(window)
    if not target_path or not pid or process_executable(pid) != target_path:
        return False
    point = POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        return False
    hovered = user32.WindowFromPoint(point)
    # Same process is not enough: another window of that process can sit under the pointer.
    return bool(
        hovered
        and user32.GetAncestor(hovered, GA_ROOT) == window
        and user32.GetForegroundWindow() == window
    )


class GameWindow(NamedTuple):
    handle: int
    pid: int
    title: str
    path: str


def read_game_window(handle):
    if not user32.IsWindowVisible(handle):
        return None
    pid = window_process_id(handle)
    if not pid or pid == os.getpid():
        return None
    title = ctypes.create_unicode_buffer(1024)
    if not user32.GetWindowTextW(handle, title, len(title)) or not title.value.strip():
        return None
    path = process_executable(pid)
    if not path or window_process_id(handle) != pid:
        return None
    return GameWindow(handle, pid, title.value.strip(), path)


def list_game_windows():
    windows = []

    @WNDENUMPROC
    def collect(handle, _data):
        item = read_game_window(handle)
        if item is not None:
            windows.append(item)
        return True

    if not user32.EnumWindows(collect, 0):
        return []
    return sorted(windows, key=lambda item: (item.title.casefold(), item.path, item.handle))


def resolve_game_window(item):
    current = read_game_window(item.handle)
    if current is not None and (current.pid, current.path) == (item.pid, item.path):
        return current.path
    return ""


def _key_input(key, key_up=False):
    binding = KEY_BINDINGS.get(key)
    if binding is None and len(key) == 1:
        virtual_key = user32.VkKeyScanW(key.upper())
        if virtual_key != -1:
            binding = ("keyboard", virtual_key & 0xFF)
    if binding is None:
        raise ValueError(f"Không nhận diện được phím {key!r}.")

    device, code = binding
    if device == "keyboard":
        flags = KEYEVENTF_KEYUP if key_up else 0
        if code in EXTENDED_VIRTUAL_KEYS:
            flags |= KEYEVENTF_EXTENDEDKEY
        scan_code = user32.MapVirtualKeyW(code, 0) & 0xFF
        return INPUT(
            type=INPUT_KEYBOARD,
            union=INPUT_UNION(ki=KEYBDINPUT(wVk=code, wScan=scan_code, dwFlags=flags)),
        )

    down_flags, up_flags, mouse_data = code
    return INPUT(
        type=INPUT_MOUSE,
        union=INPUT_UNION(
            mi=MOUSEINPUT(
                mouseData=mouse_data,
                dwFlags=up_flags if key_up else down_flags,
            )
        ),
    )


def _send_input_event(event, error_message):
    ctypes.set_last_error(0)
    if user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
        error_code = ctypes.get_last_error()
        if error_code:
            raise ctypes.WinError(error_code)
        raise OSError(error_message)


def press_key(key):
    _send_input_event(
        _key_input(key),
        "Windows không xác nhận phím đã gửi. Hãy chạy ứng dụng cùng quyền với game "
        "và đảm bảo game đã chọn đang ở phía trước.",
    )


def release_key(key):
    _send_input_event(
        _key_input(key, key_up=True), "Windows không xác nhận thao tác nhả phím/nút chuột."
    )


class RoundedButton(tk.Canvas):
    def __init__(
        self,
        master,
        text,
        command,
        bg,
        fg,
        activebackground,
        activeforeground,
        font,
        padx=10,
        pady=5,
        state=tk.NORMAL,
        main_action=False,
    ):
        self.button_text = text
        self.command = command
        self.button_bg = bg
        self.button_fg = fg
        self.active_bg = activebackground
        self.active_fg = activeforeground
        self.button_state = state
        self.padx = padx
        self.pady = pady
        control_height = Rhea.control_height(master)
        self.button_font = tkfont.Font(master=master, font=font)
        self._hovered = False
        self._pressed = False
        self._focused = False
        width = self.button_font.measure(text) + padx * 2
        linespace = self.button_font.metrics("linespace")
        if main_action:
            scale = float(master.tk.call("tk", "scaling")) / (96 / 72)
            height = max(round(Rhea.MAIN_ACTION_HEIGHT * scale), linespace + 6)
        else:
            height = max(control_height, linespace + 6)
        super().__init__(
            master,
            width=width,
            height=height,
            bg=master.cget("bg"),
            highlightthickness=0,
            bd=0,
            cursor="hand2" if state != tk.DISABLED else "arrow",
            takefocus=state != tk.DISABLED,
        )
        self.bind("<Configure>", lambda _event: self._draw())
        self.bind("<FocusIn>", lambda _event: self._set_focus(True))
        self.bind("<FocusOut>", lambda _event: self._set_focus(False))
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Return>", self._on_key_activate)
        self.bind("<KP_Enter>", self._on_key_activate)
        self.bind("<space>", self._on_key_activate)
        self._draw()

    def configure(self, cnf=None, **kwargs):
        options = {}
        if cnf:
            options.update(cnf)
        options.update(kwargs)
        if not hasattr(self, "button_text"):
            return tk.Canvas.configure(self, cnf, **kwargs)

        for name, attribute in (
            ("text", "button_text"),
            ("bg", "button_bg"),
            ("fg", "button_fg"),
            ("activebackground", "active_bg"),
            ("activeforeground", "active_fg"),
            ("state", "button_state"),
        ):
            if name in options:
                setattr(self, attribute, options.pop(name))
                if name == "text":
                    options.setdefault(
                        "width", self.button_font.measure(self.button_text) + self.padx * 2
                    )
        if "state" in (cnf or {}):
            options.pop("state", None)

        result = tk.Canvas.configure(self, **options) if options else None
        if self.button_state == tk.DISABLED:
            self._hovered = False
            self._pressed = False
        self.configure_cursor()
        self._draw()
        return result

    config = configure

    def configure_cursor(self):
        enabled = self.button_state != tk.DISABLED
        tk.Canvas.configure(self, cursor="hand2" if enabled else "arrow", takefocus=enabled)

    def _set_focus(self, focused):
        self._focused = focused
        self._draw()

    def _draw(self):
        if not hasattr(self, "button_font") or not self.winfo_exists():
            return
        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        if width < 3 or height < 3:
            return
        if self.button_state == tk.DISABLED:
            fill = Rhea.DISABLED_FILL
            text_color = Rhea.SUBTLE_FOREGROUND
        elif self._pressed or self._hovered:
            fill = self.active_bg
            text_color = self.active_fg
        else:
            fill = self.button_bg
            text_color = self.button_fg
        self.delete("all")
        focused = self._focused and self.button_state != tk.DISABLED
        self.create_rectangle(
            1,
            1,
            width - 2,
            height - 2,
            fill=fill,
            outline=Rhea.FOCUS if focused else fill,
            width=2 if focused else 1,
        )
        self.create_text(
            width / 2,
            height / 2,
            text=self.button_text,
            fill=text_color,
            font=self.button_font,
        )

    def _on_enter(self, _event):
        if self.button_state != tk.DISABLED:
            self._hovered = True
            self._draw()

    def _on_leave(self, _event):
        self._hovered = False
        self._pressed = False
        self._draw()

    def _on_press(self, event):
        if (
            self.button_state != tk.DISABLED
            and 0 <= event.x < self.winfo_width()
            and 0 <= event.y < self.winfo_height()
        ):
            self.focus_set()
            self._pressed = True
            self._draw()

    def _on_click(self, event):
        self._pressed = False
        self._draw()
        if (
            self.button_state != tk.DISABLED
            and 0 <= event.x < self.winfo_width()
            and 0 <= event.y < self.winfo_height()
        ):
            self.command()

    def _on_key_activate(self, _event):
        if self.button_state != tk.DISABLED:
            self.command()
        return "break"


class SkillController:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Auto Skill v{APP_VERSION}")
        self.root.geometry("480x660")
        self.root.minsize(440, 660)
        self.root.configure(bg=Rhea.BACKGROUND)
        try:
            self.icon_image = tk.PhotoImage(file=str(resource_path("assets/auto_skill.png")))
            self.root.iconphoto(True, self.icon_image)
        except tk.TclError:
            self.icon_image = None

        app_data = Path(os.environ.get("APPDATA", str(Path.home())))
        app_folder = (
            "AutoSkill-UIReview30" if portable_update.PREVIEW_TAG else "DiabloSkillController"
        )
        self.settings_path = app_data / app_folder / "settings.json"
        self.profiles_path = app_data / app_folder / "profiles.json"
        self._settings_save_failure = None
        saved_settings = self._load_settings()
        self.game_path = normalize_game_path(saved_settings.get("game_path"))
        self.game_choice = tk.StringVar()
        self.choosing_game = False
        self.language = saved_settings.get("language", "vi")
        if self.language not in LANGUAGE_OPTIONS:
            self.language = "vi"
        self.profiles = self._load_profiles()
        startup_profile = saved_settings
        if not self.profiles:
            default_profile_name = self._tr("Hiện tại")
            self.profiles = {default_profile_name: self._profile_from_settings(saved_settings)}
            active_profile = default_profile_name
        else:
            draft_name = saved_settings.get("active_profile")
            active_profile = self._profiles_saved_active
            if active_profile is None:
                if isinstance(draft_name, str) and draft_name in self.profiles:
                    active_profile = draft_name
                else:
                    active_profile = next(iter(self.profiles))
            startup_profile = self.profiles[active_profile]
            # A settings draft only belongs to the profile recorded beside it.
            if draft_name == active_profile:
                startup_profile = self._profile_with_draft(startup_profile, saved_settings)
        saved_skills = self._load_skill_configs(startup_profile, preserve_invalid_cooldowns=True)
        self.active_profile_name = active_profile
        self.profile_name = tk.StringVar(value=active_profile)
        self.stopping = False
        self.runtime_state = "stopped"
        self.closing = False
        self._modal_depth = 0
        self.running = False
        self.skill_next_press_at = [0.0 for _ in saved_skills]
        self.cooldown_configs = [None for _ in saved_skills]
        self.last_dispatch_at = -math.inf
        self.cooldown_values = [0.0 for _ in saved_skills]
        self.pending_skill_slots = []
        self.held_skill_keys = {}
        self.pending_release_keys = {}
        self.dispatch_batch_slots = set()
        self.dispatch_batch_total = 0
        self.dispatch_batch_sent = 0
        self.dispatch_after_id = None
        self.after_id = None
        self.release_after_id = None
        self.interval_ms = 1000
        self.key_gap_ms = 80
        self.registered_hotkeys = []
        self.hotkey_apply_pending = False
        self.hotkey_worker_failed = threading.Event()
        self._stop_alias_masks = frozenset()
        self._stop_alias_generation = 0
        self._stop_alias_epochs = deque(maxlen=128)
        self.hotkey_notice = None
        self.hotkey_events = queue.Queue()
        self.hotkey_commands = queue.Queue()
        self.hotkey_stop_event = threading.Event()
        self.hotkey_specs = {}
        self.enabled = [tk.BooleanVar(value=skill["enabled"]) for skill in saved_skills]
        self.skill_groups = [tk.StringVar(value=self._tr(skill["group"])) for skill in saved_skills]
        self.skill_keys = [tk.StringVar(value=self._tr(skill["key"])) for skill in saved_skills]
        self.cooldowns = [tk.StringVar(value=skill["cooldown"]) for skill in saved_skills]
        self.skill_modes = [tk.StringVar(value=self._tr(skill["mode"])) for skill in saved_skills]
        self.interval = tk.StringVar(value=str(startup_profile.get("interval", "1000")))
        self.key_gap = tk.StringVar(value=str(startup_profile.get("key_gap", "80")))
        self.toggle_modifier = tk.StringVar(
            value=self._tr(
                self._saved_choice(saved_settings, "toggle_modifier", "Ctrl+Alt", MODIFIER_OPTIONS)
            )
        )
        self.toggle_key = tk.StringVar(
            value=self._saved_choice(saved_settings, "toggle_key", "F6", KEY_OPTIONS)
        )
        self.stop_modifier = tk.StringVar(
            value=self._tr(
                self._saved_choice(saved_settings, "stop_modifier", "Ctrl+Alt", MODIFIER_OPTIONS)
            )
        )
        self.stop_key = tk.StringVar(
            value=self._saved_choice(saved_settings, "stop_key", "F7", KEY_OPTIONS)
        )
        self._status_source = ("Đã dừng · Chờ bạn bắt đầu", {})
        self.status = tk.StringVar(value=self._tr(self._status_source[0]))
        self.run_configuration_controls = []
        self.fixed_run_configuration_controls = []
        self.skill_row_controls = []
        self._profile_draft_traces = []
        self._profile_draft_update_pending = False

        self._configure_style()
        self._build_ui()
        self.hotkey_specs = self._current_hotkey_specs()
        self._apply_language()
        self._update_hotkey_labels()
        self.hotkey_thread = threading.Thread(
            target=self._hotkey_worker,
            args=(self.hotkey_specs.copy(),),
            name="AutoSkillHotkeys",
            daemon=True,
        )
        self.hotkey_thread.start()
        self._poll_hotkeys()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if getattr(sys, "frozen", False):
            self.root.after(2000, self._auto_update_check)

    def _tr(self, text, **values):
        source = ENGLISH_TEXT_REVERSE.get(text, text)
        if self.language == "vi":
            translated = source
        else:
            translated = ENGLISH_TEXT.get(source)
            if translated is None:
                translated = source
                for pattern, template in ENGLISH_DYNAMIC_TEXT:
                    match = re.fullmatch(pattern, source, re.DOTALL)
                    if match:
                        translated = template.format(*match.groups())
                        break
        return translated.format(**values) if values else translated

    @staticmethod
    def _canonical_text(text):
        return ENGLISH_TEXT_REVERSE.get(text, text)

    def _apply_language(self):
        for widget in self._walk_widgets(self.root):
            if isinstance(widget, RoundedButton):
                if widget is not self.language_button:
                    widget.configure(text=self._tr(widget.button_text))
            elif isinstance(widget, tk.Label) and not widget.cget("textvariable"):
                widget.configure(text=self._tr(widget.cget("text")))

        for page, label in self.workspace_labels.items():
            self.workspace.tab(page, text=self._tr(label))
        self.about_version.configure(text=self._tr("Phiên bản {version}", version=APP_VERSION))
        self.language_button.configure(text="EN" if self.language == "vi" else "VI")
        self._render_game_choice()
        self.profile_menu_button.configure(text=self._tr("Tùy chọn"))
        for index, label in self.profile_menu_labels.items():
            self.profile_menu.entryconfigure(index, label=self._tr(label))
        self._queue_profile_draft_indicator()
        group_values = tuple(self._tr(group) for group in KEY_GROUP_OPTIONS)
        mode_values = tuple(self._tr(mode) for mode in SKILL_PRESS_MODES)
        modifier_values = tuple(self._tr(modifier) for modifier in MODIFIER_OPTIONS)
        for index, group_variable in enumerate(self.skill_groups):
            key = self._canonical_text(self.skill_keys[index].get())
            group = KEY_TO_GROUP[key]
            mode = self._canonical_text(self.skill_modes[index].get())
            group_variable.set(self._tr(group))
            self.skill_keys[index].set(self._tr(key))
            self.skill_group_combos[index].configure(values=group_values)
            self.skill_key_combos[index].configure(
                values=tuple(self._tr(key) for key in KEY_GROUPS[group])
            )
            self.skill_modes[index].set(self._tr(mode))
            self.skill_mode_combos[index].configure(values=mode_values)

        for modifier in (self.toggle_modifier, self.stop_modifier):
            canonical = ENGLISH_TEXT_REVERSE.get(modifier.get(), modifier.get())
            modifier.set(self._tr(canonical))
        for combo in self.hotkey_combos[::2]:
            combo.configure(values=modifier_values)

        self._update_skill_count()
        self._update_hotkey_labels()
        self._render_status()
        self._render_runtime_state()
        self._render_update()

    @staticmethod
    def _walk_widgets(parent):
        for child in parent.winfo_children():
            yield child
            yield from SkillController._walk_widgets(child)

    def toggle_language(self):
        self.language = "en" if self.language == "vi" else "vi"
        self._apply_language()
        self._save_settings()

    def _showerror(self, title, message, **kwargs):
        return self._run_dialog(
            title,
            message,
            (("close", "ok"),),
            default_result="ok",
            parent=kwargs.get("parent", self.root),
        )

    def _showinfo(self, title, message, **kwargs):
        return self._run_dialog(
            title,
            message,
            (("close", "ok"),),
            default_result="ok",
            parent=kwargs.get("parent", self.root),
        )

    def _askyesno(self, title, message, **kwargs):
        actions = (
            (("cancel", False), ("delete", True))
            if kwargs.get("delete")
            else (("no", False), ("yes", True))
        )
        return self._run_dialog(
            title,
            message,
            actions,
            default_result=False,
            parent=kwargs.get("parent", self.root),
        )

    def _askyesnocancel(self, title, message, **kwargs):
        return self._run_dialog(
            title,
            message,
            (("cancel", None), ("no", False), ("yes", True)),
            default_result=None,
            parent=kwargs.get("parent", self.root),
        )

    def _askstring(self, title, prompt, **kwargs):
        return self._run_dialog(
            title,
            prompt,
            (("cancel", None), ("accept", "entry")),
            default_result=None,
            parent=kwargs.get("parent", self.root),
            initial_value=kwargs.get("initialvalue", ""),
            input_show=kwargs.get("show"),
        )

    def _run_dialog(self, *args, **kwargs):
        # Tk continues processing global hotkey events inside a dialog's wait_window.
        self._modal_depth += 1
        try:
            return self._show_modal_dialog(*args, **kwargs)
        finally:
            self._modal_depth -= 1

    def _show_modal_dialog(
        self,
        title,
        message,
        actions,
        default_result,
        parent,
        initial_value=None,
        input_show=None,
        dismiss_result=None,
    ):
        previous_focus = parent.focus_get()
        left, top, right, bottom = _dialog_work_area(parent)
        # Leave space for the native window frame/title bar and avoid the taskbar.
        work_area = left + 8, top + 8, right - 8, bottom - 40
        max_width = max(1, min(520, work_area[2] - work_area[0]))
        dialog = tk.Toplevel(parent)
        dialog.title(self._tr(title))
        dialog.configure(bg=Rhea.CARD)
        dialog.transient(parent)
        dialog.resizable(False, False)
        dialog.result = default_result

        def finish(result):
            dialog.result = result
            dialog.destroy()

        body = tk.Frame(dialog, bg=Rhea.CARD, padx=18, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text=self._tr(title),
            bg=Rhea.CARD,
            fg=Rhea.FOREGROUND,
            font=Rhea.DIALOG_TITLE_FONT,
            anchor="w",
            justify="left",
        ).pack(fill="x", anchor="w")
        message_options = {
            "text": self._tr(message),
            "bg": Rhea.CARD,
            "fg": Rhea.SECONDARY_FOREGROUND,
            "font": Rhea.CONTROL_FONT,
            "anchor": "w",
            "justify": "left",
            "wraplength": max(1, max_width - 36),
        }
        message_label = tk.Label(body, **message_options)
        message_label.pack(fill="x", anchor="w", pady=(10, 0))

        entry = None
        if initial_value is not None:
            entry = ttk.Entry(
                body,
                style="Picker.TEntry",
            )
            entry.pack(fill="x", pady=(12, 0))
            if initial_value:
                entry.insert(0, initial_value)
            if input_show is not None:
                entry.configure(show=input_show)

        footer = tk.Frame(body, bg=Rhea.CARD)
        footer.pack(fill="x", pady=(16, 0))
        buttons = []
        default_button = None
        for label_key, result in actions:
            label = DIALOG_BUTTON_LABELS[label_key][self.language]
            button = RoundedButton(
                footer,
                text=label,
                command=lambda value=result: finish(
                    entry.get() if value == "entry" and entry is not None else value
                ),
                bg=Rhea.SECONDARY,
                fg=Rhea.FOREGROUND,
                activebackground=Rhea.SECONDARY_HOVER,
                activeforeground=Rhea.BRIGHT,
                font=Rhea.CONTROL_STRONG_FONT,
                padx=12,
                pady=4,
            )
            buttons.append(button)
            if result == default_result:
                default_button = button

        if sum(button.winfo_reqwidth() + 6 for button in buttons) > max_width - 36:
            for button in buttons:
                button.pack(fill="x", pady=(3, 0))
        else:
            # Reverse the pack order so the visual and Tab order match.
            for button in reversed(buttons):
                button.pack(side="right", padx=(6, 0))

        def on_return(_event=None):
            finish(entry.get() if entry is not None else default_result)
            return "break"

        def dismiss(_event=None):
            finish(dismiss_result)
            return "break"

        dialog.bind("<Return>", on_return)
        dialog.bind("<KP_Enter>", on_return)
        dialog.bind("<Escape>", dismiss)
        dialog.protocol("WM_DELETE_WINDOW", dismiss)
        dialog.update_idletasks()
        max_height = work_area[3] - work_area[1]
        if dialog.winfo_reqheight() > max_height:
            # Keep the entry and actions visible while the message can scroll.
            height = max(
                24, message_label.winfo_reqheight() + max_height - dialog.winfo_reqheight()
            )
            message_label.destroy()
            pane = tk.Frame(body, bg=Rhea.CARD)
            pane.pack(fill="x", before=entry if entry is not None else footer, pady=(10, 0))
            canvas = tk.Canvas(
                pane,
                height=height,
                width=max(1, max_width - 56),
                bg=Rhea.CARD,
                highlightthickness=0,
            )
            canvas.pack(side="left", fill="x", expand=True)
            scrollbar = ttk.Scrollbar(pane, orient="vertical", command=canvas.yview)
            scrollbar.pack(side="right", fill="y")
            canvas.configure(yscrollcommand=scrollbar.set)
            message_label = tk.Label(canvas, **message_options)
            content = canvas.create_window(0, 0, window=message_label, anchor="nw")

            def layout_message(event):
                canvas.itemconfigure(content, width=event.width)
                message_label.configure(wraplength=event.width)

            def scroll_message(units, mode):
                canvas.yview_scroll(units, mode)
                return "break"

            canvas.bind("<Configure>", layout_message)
            message_label.bind(
                "<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            for widget in (canvas, message_label):
                widget.bind(
                    "<MouseWheel>",
                    lambda event: scroll_message(-1 if event.delta > 0 else 1, "units"),
                )
            dialog.bind("<Prior>", lambda _event: scroll_message(-1, "pages"))
            dialog.bind("<Next>", lambda _event: scroll_message(1, "pages"))
            dialog.update_idletasks()

        parent.update_idletasks()
        width, height, x, y = _fit_dialog_geometry(
            (
                parent.winfo_rootx(),
                parent.winfo_rooty(),
                parent.winfo_width(),
                parent.winfo_height(),
            ),
            work_area,
            (min(max_width, max(360, dialog.winfo_reqwidth())), dialog.winfo_reqheight()),
        )
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        try:
            dialog.wait_visibility()
            dialog.grab_set()
        except tk.TclError:
            pass
        if entry is not None:
            entry.focus_set()
            entry.selection_range(0, tk.END)
        elif default_button is not None:
            default_button.focus_set()
        else:
            dialog.focus_set()
        parent.wait_window(dialog)
        if previous_focus is not None:
            try:
                if previous_focus.winfo_exists():
                    previous_focus.focus_set()
            except tk.TclError:  # The app itself can close while the dialog is open.
                pass
        return dialog.result

    def _set_runtime_state(self, state):
        if self.runtime_state != state:
            self.runtime_state = state
            self._render_runtime_state()
            # A previous focus hint is no longer true after the game gains focus.
            if state == "running" and self._status_source[0].startswith("Đang chờ"):
                self._set_status("")

    def _render_runtime_state(self):
        vi, en, color = RUNTIME_STATE_DISPLAY[self.runtime_state]
        self.runtime_state_label.configure(text=en if self.language == "en" else vi, fg=color)

    def _set_status(self, text, **values):
        self._status_source = (text, values)
        self._render_status()

    def _render_status(self):
        text, values = self._status_source
        display_values = dict(values)
        for name in ("action", "key"):
            if name in display_values:
                display_values[name] = self._tr(display_values[name])
        message = self._tr(text, **display_values)
        if self.hotkey_notice:
            warning = self._tr(self.hotkey_notice)
            message = warning if not message else f"{warning}\n{message}"
        if self._profiles_read_error is not None or self._settings_read_error is not None:
            if self.language == "vi":
                warning = "Kh\u00f4ng \u0111\u1ecdc \u0111\u01b0\u1ee3c d\u1eef li\u1ec7u. T\u1ec7p g\u1ed1c \u0111\u01b0\u1ee3c gi\u1eef nguy\u00ean."
            else:
                warning = "Could not read saved data. The original file will be kept."
            message = f"{warning}\n{message}"
        self.status.set(message)

    @staticmethod
    def _read_json_object(path):
        try:
            contents = _read_optional_bytes(path)
        except OSError as error:
            return None, error, None
        if contents is None:
            return None, None, None
        try:
            saved = json.loads(contents.decode("utf-8"))
        except (ValueError, RecursionError) as error:
            return None, error, contents
        if not isinstance(saved, dict):
            return None, ValueError("Expected a JSON object"), contents
        return saved, None, contents

    def _load_settings(self):
        settings, self._settings_read_error, self._settings_snapshot = self._read_json_object(
            self.settings_path
        )
        return settings or {}

    def _load_profiles(self):
        self._profiles_saved_active = None
        saved, self._profiles_read_error, self._profiles_snapshot = self._read_json_object(
            self.profiles_path
        )
        if saved is None:
            return {}
        profiles = saved.get("profiles")
        if not isinstance(profiles, dict):
            self._profiles_read_error = ValueError("Expected a profiles object")
            return {}
        usable = {
            name.strip()[:40]: profile
            for name, profile in profiles.items()
            if isinstance(name, str) and name.strip() and isinstance(profile, dict)
        }
        if len(usable) != len(profiles):
            self._profiles_read_error = ValueError("Invalid or conflicting profile records")
        active = saved.get("active")
        if isinstance(active, str) and active in usable:
            self._profiles_saved_active = active
        return usable

    @classmethod
    def _profile_from_settings(cls, settings):
        return {
            "skills": cls._load_skill_configs(settings),
            "interval": str(settings.get("interval", "1000")),
            "key_gap": str(settings.get("key_gap", "80")),
        }

    @classmethod
    def _profile_with_draft(cls, profile, draft):
        merged = profile.copy()
        slot_limit = len(KEY_BINDINGS)

        def known_key(value):
            return isinstance(value, str) and value in KEY_BINDINGS

        skills = draft.get("skills")
        modern_skills = skills[:slot_limit] if isinstance(skills, list) else []
        if modern_skills and all(
            isinstance(skill, dict) and known_key(skill.get("key")) for skill in modern_skills
        ):
            merged["skills"] = modern_skills
        else:
            legacy = {
                field: values[:slot_limit]
                for field in ("enabled", "skill_keys", "cooldowns")
                if isinstance(values := draft.get(field), list)
            }
            # Without a complete key list, the legacy loader would invent bindings.
            legacy_keys = legacy.get("skill_keys")
            if legacy_keys and all(known_key(key) for key in legacy_keys):
                merged["skills"] = cls._load_skill_configs(legacy, preserve_invalid_cooldowns=True)
        for field in ("interval", "key_gap"):
            value = draft.get(field)
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                merged[field] = value
        return merged

    def _profile_from_current(self):
        return {
            "skills": [
                {
                    "enabled": self.enabled[index].get(),
                    "group": self._canonical_text(self.skill_groups[index].get()),
                    "key": self._canonical_text(self.skill_keys[index].get()),
                    "cooldown": self.cooldowns[index].get(),
                    "mode": self._canonical_text(self.skill_modes[index].get()),
                }
                for index in range(len(self.enabled))
            ],
            "interval": self.interval.get(),
            "key_gap": self.key_gap.get(),
        }

    @classmethod
    def _profile_signature(cls, profile):
        skills = cls._load_skill_configs(
            {"skills": profile.get("skills")}, preserve_invalid_cooldowns=True
        )

        def cooldown_signature(raw):
            value = cls._parse_cooldown(raw)
            return raw if value is None else value

        normalized_skills = tuple(
            (
                skill["enabled"],
                skill["key"],
                cooldown_signature(skill["cooldown"]),
                skill["mode"],
            )
            for skill in skills
        )

        def normalize_interval(name, default):
            value = profile.get(name, default)
            try:
                return int(value)
            except (TypeError, ValueError, OverflowError):
                return str(value)

        return (
            normalized_skills,
            normalize_interval("interval", "1000"),
            normalize_interval("key_gap", "80"),
        )

    def _profile_has_unsaved_changes(self):
        saved_profile = self.profiles.get(self.active_profile_name)
        return saved_profile is not None and self._profile_signature(
            self._profile_from_current()
        ) != self._profile_signature(saved_profile)

    def _watch_profile_draft(self):
        # A rebuilt row can introduce or replace variables. Release the old
        # traces rather than monitoring removed rows or registering twice.
        for variable, trace in self._profile_draft_traces:
            variable.trace_remove("write", trace)
        self._profile_draft_traces = [
            (variable, variable.trace_add("write", self._queue_profile_draft_indicator))
            for variable in (
                self.interval,
                self.key_gap,
                *self.enabled,
                *self.skill_keys,
                *self.cooldowns,
                *self.skill_modes,
            )
        ]
        self._queue_profile_draft_indicator()

    def _queue_profile_draft_indicator(self, *_args):
        if self._profile_draft_update_pending:
            return
        self._profile_draft_update_pending = True
        self.root.after_idle(self._update_profile_draft_indicator)

    def _update_profile_draft_indicator(self):
        self._profile_draft_update_pending = False
        if not self._profile_has_unsaved_changes():
            self.profile_draft_label.pack_forget()
            return
        self.profile_draft_label.configure(text=self._tr("Chưa lưu"))
        if not self.profile_draft_label.winfo_manager():
            self.profile_draft_label.pack(side="left", padx=(7, 2), before=self.save_profile_button)

    def _persist_profile(self, name, profile=None):
        if profile is None:
            if any(self._read_cooldown(index) is None for index in range(len(self.cooldowns))):
                return False
            profile = self._profile_from_current()
        previous_profiles = self.profiles.copy()
        previous_active_name = self.active_profile_name
        previous_selection = self.profile_name.get()
        self.profiles[name] = profile
        self.profile_name.set(name)
        self.active_profile_name = name
        self._refresh_profile_choices()
        profiles_saved = self._save_profiles()
        settings_saved = profiles_saved and self._save_settings()
        if not profiles_saved or not settings_saved:
            failure_status = self._status_source
            self.profiles = previous_profiles
            self.active_profile_name = previous_active_name
            self.profile_name.set(previous_selection)
            self._refresh_profile_choices()
            if profiles_saved:
                if not self._save_profiles():
                    return False
                self._save_settings()
            self._status_source = failure_status
            self._render_status()
            return False
        self._set_status("Đã lưu profile: {name}", name=name)
        return True

    def _save_profiles(self):
        read_error = self._profiles_read_error
        try:
            if read_error is not None:
                raise read_error
            path = self.profiles_path
            path.parent.mkdir(parents=True, exist_ok=True)
            # Lock a stable sidecar, not the profiles file replaced below.
            # Keep it on disk so all windows lock the same file.
            with path.with_suffix(".lock").open("a+b") as lock:
                lock.seek(0)
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                except PermissionError:
                    self._set_status(
                        "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u h\u1ed3 s\u01a1. H\u00e3y th\u1eed l\u1ea1i."
                    )
                    return False
                if _read_optional_bytes(path) != self._profiles_snapshot:
                    self._set_status(
                        "H\u1ed3 s\u01a1 \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi."
                    )
                    return False
                self._profiles_snapshot = _write_json_atomically(
                    path,
                    {"active": self.active_profile_name, "profiles": self.profiles},
                )
        except (OSError, ValueError, RecursionError) as error:
            self._set_status("Không lưu được profile: {error}", error=error)
            return False
        return True

    @staticmethod
    def _saved_choice(settings, name, default, options):
        value = settings.get(name, default)
        return value if value in options else default

    @staticmethod
    def _parse_cooldown(raw):
        try:
            value = float(str(raw).replace(",", "."))
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) and 0 <= value <= 3600 else None

    @classmethod
    def _load_skill_configs(cls, settings, *, preserve_invalid_cooldowns=False):
        def load_cooldown(raw):
            value = cls._parse_cooldown(raw)
            if value is not None:
                return str(value)
            # Keep authored text visible so it can be corrected, not run as zero.
            if (
                preserve_invalid_cooldowns
                and isinstance(raw, (str, int, float))
                and not isinstance(raw, bool)
            ):
                return str(raw)
            return "0"

        saved_skills = settings.get("skills")
        if isinstance(saved_skills, list) and saved_skills:
            configs = []
            for skill in saved_skills[: len(KEY_BINDINGS)]:
                if not isinstance(skill, dict):
                    continue
                key = skill.get("key", "1")
                if not isinstance(key, str) or key not in KEY_BINDINGS:
                    key = "1"
                enabled = skill.get("enabled", True)
                configs.append(
                    {
                        "enabled": enabled if isinstance(enabled, bool) else True,
                        "group": KEY_TO_GROUP[key],
                        "key": key,
                        "cooldown": load_cooldown(skill.get("cooldown", "0")),
                        "mode": skill.get("mode")
                        if skill.get("mode") in SKILL_PRESS_MODES
                        else "Bấm",
                    }
                )
            if configs:
                return configs

        def legacy_list(name):
            value = settings.get(name)
            return value if isinstance(value, list) else []

        enabled_values = legacy_list("enabled")
        key_values = legacy_list("skill_keys")
        cooldown_values = legacy_list("cooldowns")
        count = max(DEFAULT_SKILL_COUNT, len(enabled_values), len(key_values), len(cooldown_values))
        configs = []
        for index in range(min(count, len(KEY_BINDINGS))):
            key = key_values[index] if index < len(key_values) else str(index + 1)
            if not isinstance(key, str) or key not in KEY_BINDINGS:
                key = str(index % 10)
            enabled = enabled_values[index] if index < len(enabled_values) else True
            cooldown = cooldown_values[index] if index < len(cooldown_values) else "0"
            configs.append(
                {
                    "enabled": enabled if isinstance(enabled, bool) else True,
                    "group": KEY_TO_GROUP[key],
                    "key": key,
                    "cooldown": load_cooldown(cooldown),
                    "mode": "Bấm",
                }
            )
        return configs

    def _save_settings(self, *, profile_override=None):
        self._settings_save_failure = None
        profile = self._profile_from_current() if profile_override is None else profile_override
        skills = (
            profile["skills"]
            if profile_override is None
            else self._load_skill_configs(
                {"skills": profile.get("skills")}, preserve_invalid_cooldowns=True
            )
        )
        settings = {
            "skills": skills,
            "enabled": [skill["enabled"] for skill in skills],
            "skill_keys": [skill["key"] for skill in skills],
            "cooldowns": [skill["cooldown"] for skill in skills],
            "interval": str(profile.get("interval", "1000")),
            "key_gap": str(profile.get("key_gap", "80")),
            "toggle_modifier": self.hotkey_specs[HOTKEY_TOGGLE][0],
            "toggle_key": self.hotkey_specs[HOTKEY_TOGGLE][1],
            "stop_modifier": self.hotkey_specs[HOTKEY_STOP][0],
            "stop_key": self.hotkey_specs[HOTKEY_STOP][1],
            "active_profile": self.active_profile_name,
            "language": self.language,
            "game_path": self.game_path,
        }
        read_error = self._settings_read_error
        try:
            if read_error is not None:
                self._settings_save_failure = "unreadable"
                raise read_error
            path = self.settings_path
            path.parent.mkdir(parents=True, exist_ok=True)
            # The sidecar stays in place when settings.json is atomically replaced.
            with path.with_suffix(".lock").open("a+b") as lock:
                lock.seek(0)
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                except PermissionError:
                    self._settings_save_failure = "busy"
                    self._set_status(
                        "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u c\u00e0i \u0111\u1eb7t. H\u00e3y th\u1eed l\u1ea1i."
                    )
                    return False
                current = _read_optional_bytes(path)
                if current == _json_bytes(settings):
                    self._settings_snapshot = current
                    return True
                if current != self._settings_snapshot:
                    self._settings_save_failure = "stale"
                    self._set_status(
                        "C\u00e0i \u0111\u1eb7t \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi."
                    )
                    return False
                self._settings_snapshot = _write_json_atomically(path, settings)
        except (OSError, ValueError, RecursionError) as error:
            self._set_status("Không lưu được cài đặt: {error}", error=error)
            return False
        return True

    def _configure_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Workspace.TNotebook",
            background=Rhea.BACKGROUND,
            borderwidth=0,
            # Clam still draws the client edge at borderwidth=0.
            bordercolor=Rhea.BACKGROUND,
            lightcolor=Rhea.BACKGROUND,
            darkcolor=Rhea.BACKGROUND,
            tabmargins=(0, 0, 0, 0),
        )
        tab_padding = Rhea.tab_padding(self.root)
        style.configure(
            "Workspace.TNotebook.Tab",
            background=Rhea.BACKGROUND,
            foreground=Rhea.SECONDARY_FOREGROUND,
            bordercolor=Rhea.BACKGROUND,
            lightcolor=Rhea.BACKGROUND,
            darkcolor=Rhea.BACKGROUND,
            focuscolor=Rhea.FOCUS,
            font=Rhea.TAB_FONT,
            padding=tab_padding,
        )
        tab_backgrounds = [("selected", Rhea.SELECTED_TAB), ("active", Rhea.SECONDARY_HOVER)]
        tab_edges = [("focus", Rhea.FOCUS), *tab_backgrounds]
        style.map(
            "Workspace.TNotebook.Tab",
            padding=[("selected", tab_padding), ("!selected", tab_padding)],
            background=tab_backgrounds,
            foreground=[("selected", Rhea.BRIGHT), ("active", Rhea.FOREGROUND)],
            bordercolor=tab_edges,
            lightcolor=tab_edges,
            darkcolor=tab_edges,
        )
        style.configure(
            "Skill.TCombobox",
            fieldbackground=Rhea.FIELD,
            background=Rhea.FIELD,
            foreground=Rhea.FOREGROUND,
            arrowcolor=Rhea.SECONDARY_FOREGROUND,
            bordercolor=Rhea.BORDER,
            lightcolor=Rhea.BORDER,
            darkcolor=Rhea.BORDER,
            font=Rhea.CONTROL_FONT,
            padding=2,
        )
        style.map(
            "Skill.TCombobox",
            fieldbackground=[("readonly", Rhea.FIELD)],
            foreground=[("disabled", Rhea.MUTED_FOREGROUND), ("readonly", Rhea.FOREGROUND)],
            bordercolor=[("focus", Rhea.FOCUS)],
            lightcolor=[("focus", Rhea.FOCUS)],
            darkcolor=[("focus", Rhea.FOCUS)],
        )
        style.configure("SkillRow.Skill.TCombobox", arrowsize=12)
        style.configure(
            "Profile.TMenubutton",
            background=Rhea.SECONDARY,
            foreground=Rhea.FOREGROUND,
            arrowcolor=Rhea.FOREGROUND,
            bordercolor=Rhea.FIELD_BORDER,
            lightcolor=Rhea.FIELD_BORDER,
            darkcolor=Rhea.FIELD_BORDER,
            focuscolor=Rhea.FOCUS,
            font=Rhea.CONTROL_FONT,
            padding=(7, 3),
        )
        style.map(
            "Profile.TMenubutton",
            background=[("disabled", Rhea.DISABLED), ("active", Rhea.SECONDARY_HOVER)],
            foreground=[("disabled", Rhea.MUTED_FOREGROUND)],
            bordercolor=[("focus", Rhea.FOCUS)],
            lightcolor=[("focus", Rhea.FOCUS)],
            darkcolor=[("focus", Rhea.FOCUS)],
        )

        style.configure(
            "Vertical.TScrollbar",
            background=Rhea.FIELD_BORDER,
            troughcolor=Rhea.CARD,
            arrowcolor=Rhea.SECONDARY_FOREGROUND,
            bordercolor=Rhea.CARD,
            lightcolor=Rhea.FIELD_BORDER,
            darkcolor=Rhea.FIELD_BORDER,
            width=12,
            arrowsize=11,
        )
        style.map("Vertical.TScrollbar", background=[("active", Rhea.MUTED_FOREGROUND)])
        style.configure(
            "Workspace.Vertical.TScrollbar",
            troughcolor=Rhea.BACKGROUND,
            bordercolor=Rhea.BACKGROUND,
        )

        style.configure("Picker.TFrame", background=Rhea.CARD)
        style.configure(
            "Picker.TLabel",
            background=Rhea.CARD,
            foreground=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.CONTROL_FONT,
        )
        style.configure(
            "Picker.TEntry",
            fieldbackground=Rhea.FIELD,
            foreground=Rhea.FOREGROUND,
            insertcolor=Rhea.FOREGROUND,
            bordercolor=Rhea.FIELD_BORDER,
            lightcolor=Rhea.FIELD_BORDER,
            darkcolor=Rhea.FIELD_BORDER,
            padding=(7, 4),
            font=Rhea.CONTROL_FONT,
        )
        style.map(
            "Picker.TEntry",
            fieldbackground=[("readonly", Rhea.FIELD)],
            bordercolor=[("focus", Rhea.FOCUS)],
            lightcolor=[("focus", Rhea.FOCUS)],
            darkcolor=[("focus", Rhea.FOCUS)],
        )
        style.configure(
            "Picker.Treeview",
            background=Rhea.FIELD,
            fieldbackground=Rhea.FIELD,
            foreground=Rhea.FOREGROUND,
            bordercolor=Rhea.FIELD_BORDER,
            borderwidth=1,
            font=Rhea.CONTROL_FONT,
            rowheight=tkfont.Font(root=self.root, font=Rhea.CONTROL_FONT).metrics("linespace") + 10,
        )
        style.map(
            "Picker.Treeview",
            background=[("selected", Rhea.SELECTED_ROW)],
            foreground=[("selected", Rhea.BRIGHT)],
        )
        style.configure(
            "Picker.Treeview.Heading",
            background=Rhea.SECONDARY,
            foreground=Rhea.FOREGROUND,
            relief="flat",
            padding=(6, 4),
            font=Rhea.CONTROL_STRONG_FONT,
        )
        style.map("Picker.Treeview.Heading", background=[("active", Rhea.SECONDARY)])
        style.configure(
            "Picker.TButton",
            background=Rhea.SECONDARY,
            foreground=Rhea.FOREGROUND,
            bordercolor=Rhea.FIELD_BORDER,
            lightcolor=Rhea.FIELD_BORDER,
            darkcolor=Rhea.FIELD_BORDER,
            focuscolor=Rhea.FOCUS,
            font=Rhea.CONTROL_FONT,
            padding=(8, 5),
        )
        style.map(
            "Picker.TButton",
            background=[("active", Rhea.SECONDARY_HOVER)],
            bordercolor=[("focus", Rhea.FOCUS)],
        )
        style.configure(
            "Picker.Primary.TButton",
            background=Rhea.SECONDARY,
            foreground=Rhea.FOREGROUND,
            bordercolor=Rhea.FIELD_BORDER,
            lightcolor=Rhea.FIELD_BORDER,
            darkcolor=Rhea.FIELD_BORDER,
            focuscolor=Rhea.FOCUS,
            font=Rhea.CONTROL_STRONG_FONT,
        )
        style.map(
            "Picker.Primary.TButton",
            background=[("disabled", Rhea.DISABLED), ("active", Rhea.SECONDARY_HOVER)],
            foreground=[("disabled", Rhea.MUTED_FOREGROUND)],
            bordercolor=[("disabled", Rhea.FIELD_BORDER), ("focus", Rhea.FOREGROUND)],
            lightcolor=[("disabled", Rhea.FIELD_BORDER), ("focus", Rhea.FOREGROUND)],
            darkcolor=[("disabled", Rhea.FIELD_BORDER), ("focus", Rhea.FOREGROUND)],
        )

        # Keep the native rectangular ttk widgets. Measure the theme's own
        # border and font so one DPI-aware token sets their outer height.
        height = Rhea.control_height(self.root)
        for widget_type, style_name, side_padding in (
            (ttk.Entry, "Picker.TEntry", 6),
            (ttk.Combobox, "Skill.TCombobox", 6),
            (ttk.Combobox, "SkillRow.Skill.TCombobox", 1),
            (ttk.Menubutton, "Profile.TMenubutton", 6),
            (ttk.Button, "Picker.TButton", 6),
            (ttk.Button, "Picker.Primary.TButton", 6),
        ):
            style.configure(style_name, font=Rhea.CONTROL_FONT, padding=(side_padding, 0))
            probe = widget_type(self.root, style=style_name)
            try:
                extra = max(0, height - probe.winfo_reqheight())
            finally:
                probe.destroy()
            style.configure(
                style_name, padding=(side_padding, extra // 2, side_padding, extra - extra // 2)
            )
        style.configure("Profile.TMenubutton", background=Rhea.FIELD)

    def _build_ui(self):
        # Reserve the actions first so a short window never hides Stop.
        footer = tk.Frame(self.root, bg=Rhea.BACKGROUND, padx=Rhea.WINDOW_SIDE_INSET, pady=4)
        footer.pack(side="bottom", fill="x")
        self.workspace = ttk.Notebook(self.root, style="Workspace.TNotebook", takefocus=True)
        self.workspace.pack(fill="both", expand=True, padx=8, pady=(2, 0))
        self.workspace.enable_traversal()
        self.workspace_labels = {}
        self.workspace_pages = {}
        self.skills_page, content = self._make_workspace_page("Kỹ năng")
        self.settings_page, settings_content = self._make_workspace_page("Cài đặt")
        self.about_page, about_content = self._make_workspace_page("Giới thiệu")
        self.main_canvas, self.main_scrollbar, self.main_content_window = self.workspace_pages[
            str(self.skills_page)
        ]
        self.workspace.bind("<<NotebookTabChanged>>", self._sync_workspace)
        self.root.bind("<FocusIn>", self._reveal_main_control, add="+")
        self.root.bind("<MouseWheel>", self._scroll_main, add="+")

        game_row = tk.Frame(content, bg=Rhea.BACKGROUND)
        game_row.pack(fill="x", pady=(0, 8))
        self.game_button = RoundedButton(
            game_row,
            text="Chọn game",
            command=self._choose_game,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_FONT,
            padx=8,
            pady=3,
        )
        self.game_button.pack(side="left")
        self.fixed_run_configuration_controls.append((self.game_button, tk.NORMAL))
        tk.Label(
            game_row,
            textvariable=self.game_choice,
            bg=Rhea.BACKGROUND,
            fg=Rhea.FOREGROUND,
            font=Rhea.CONTROL_FONT,
            anchor="w",
            width=18,
        ).pack(side="left", fill="x", expand=True, padx=(8, 0))

        profile_bar = tk.Frame(content, bg=Rhea.BACKGROUND)
        profile_bar.pack(fill="x", pady=(0, 6))
        tk.Label(
            profile_bar,
            text="PROFILE",
            bg=Rhea.BACKGROUND,
            fg=Rhea.MUTED_FOREGROUND,
            font=Rhea.CONTROL_STRONG_FONT,
        ).pack(side="left", padx=(0, 7))
        self.profile_combo = ttk.Combobox(
            profile_bar,
            textvariable=self.profile_name,
            values=tuple(self.profiles),
            state="readonly",
            width=10,
            style="Skill.TCombobox",
        )
        self.profile_combo.pack(side="left")
        self.profile_combo.bind("<MouseWheel>", self._scroll_selector)
        self.profile_combo.bind("<<ComboboxSelected>>", self._profile_selection_changed)
        self.profile_draft_label = tk.Label(
            profile_bar,
            bg=Rhea.BACKGROUND,
            fg=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.CAPTION_FONT,
        )
        self.save_profile_button = RoundedButton(
            profile_bar,
            text="LƯU",
            command=self.save_selected_profile,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CAPTION_STRONG_FONT,
            padx=7,
            pady=3,
        )
        self.save_profile_button.pack(side="left", padx=(5, 0))
        self.profile_menu_button = ttk.Menubutton(
            profile_bar,
            text=self._tr("Tùy chọn"),
            takefocus=True,
            style="Profile.TMenubutton",
        )
        self.profile_menu = tk.Menu(self.profile_menu_button, tearoff=False)
        self.profile_menu_labels = {}
        for item in (
            ("Tạo hồ sơ", self.create_default_profile),
            ("Đổi tên", self.rename_active_profile),
            ("Lưu thành", self.save_profile_as),
            None,
            ("Xóa hồ sơ", self.delete_selected_profile),
        ):
            if item is None:
                self.profile_menu.add_separator()
                continue
            label, command = item
            self.profile_menu.add_command(label=self._tr(label), command=command)
            self.profile_menu_labels[self.profile_menu.index("end")] = label
        self.profile_menu_button.configure(menu=self.profile_menu)
        self.profile_menu_button.bind(
            "<Return>", lambda event: event.widget.event_generate("<<Invoke>>")
        )
        self.profile_menu_button.pack(side="left", padx=(5, 0))
        self.profile_controls = [
            (self.profile_combo, "readonly"),
            (self.save_profile_button, tk.NORMAL),
            (self.profile_menu_button, tk.NORMAL),
        ]
        self.fixed_run_configuration_controls.extend(self.profile_controls)

        skill_heading = tk.Frame(content, bg=Rhea.BACKGROUND)
        skill_heading.pack(fill="x", pady=(0, 4))
        tk.Label(
            skill_heading,
            text="KỸ NĂNG",
            bg=Rhea.BACKGROUND,
            fg=Rhea.MUTED_FOREGROUND,
            font=Rhea.CONTROL_STRONG_FONT,
        ).pack(side="left")
        self.skill_count_label = tk.Label(
            skill_heading,
            text="",
            bg=Rhea.BACKGROUND,
            fg=Rhea.SUBTLE_FOREGROUND,
            font=Rhea.CONTROL_FONT,
        )
        self.skill_count_label.pack(side="left", padx=(7, 0))
        self.add_skill_button = RoundedButton(
            skill_heading,
            text="Thêm ô",
            command=self.add_skill,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=7,
            pady=5,
        )
        self.add_skill_button.pack(side="right")

        skill_panel = tk.Frame(content, bg=Rhea.BACKGROUND, pady=4)
        skill_panel.pack(fill="both", expand=True)
        self.skill_header_frame = tk.Frame(skill_panel, bg=Rhea.BACKGROUND)
        self.skill_header_frame.configure(height=23)
        self.skill_header_font = tkfont.Font(root=self.root, font=Rhea.CAPTION_STRONG_FONT)
        skill_font = tkfont.Font(root=self.root, font=Rhea.CONTROL_FONT)
        self.skill_combo_text_widths = tuple(
            max(
                skill_font.measure(label)
                for value in values
                for label in (value, ENGLISH_TEXT.get(value, value))
            )
            for values in (KEY_GROUP_OPTIONS, KEY_BINDINGS, SKILL_PRESS_MODES)
        )
        self.skill_combo_character_width = skill_font.measure("0")
        self.skill_compact_layout = None
        self.skill_header_frame.grid_propagate(False)
        self.skill_header_frame.grid(row=0, column=0, sticky="ew")
        self.skill_headings = ("DÙNG", "NHÓM PHÍM", "PHÍM", "CHẾ ĐỘ", "Hồi chiêu (s)")
        self.skill_header_labels = []
        for label in self.skill_headings:
            header_label = tk.Label(
                self.skill_header_frame,
                text=label,
                bg=Rhea.BACKGROUND,
                fg=Rhea.SUBTLE_FOREGROUND,
                font=self.skill_header_font,
                anchor="w",
                justify="left",
            )
            self.skill_header_labels.append(header_label)

        self.skill_canvas = tk.Canvas(
            skill_panel,
            height=148,
            yscrollincrement=1,
            bg=Rhea.BACKGROUND,
            highlightthickness=0,
            bd=0,
        )
        self.skill_canvas.grid(row=1, column=0, sticky="nsew")
        self.skill_scrollbar = ttk.Scrollbar(
            skill_panel,
            orient="vertical",
            command=self.skill_canvas.yview,
            style="Workspace.Vertical.TScrollbar",
        )
        self.skill_scrollbar.grid(row=1, column=1, sticky="ns")
        self.skill_canvas.configure(yscrollcommand=self.skill_scrollbar.set)
        self.skill_rows_frame = tk.Frame(self.skill_canvas, bg=Rhea.BACKGROUND)
        self.skill_canvas_window = self.skill_canvas.create_window(
            (0, 0), window=self.skill_rows_frame, anchor="nw"
        )
        self.skill_canvas.bind(
            "<Configure>",
            self._skill_canvas_configured,
        )
        self.skill_canvas.bind("<MouseWheel>", self._scroll_skill_rows)
        self.skill_rows_frame.bind("<MouseWheel>", self._scroll_skill_rows)
        self.skill_rows_frame.bind(
            "<Configure>",
            self._skill_rows_configured,
        )
        skill_panel.grid_columnconfigure(0, weight=1)
        skill_panel.grid_rowconfigure(1, weight=1)
        self.skill_key_combos = []
        self._refresh_skill_rows()

        timing_heading = tk.Label(
            settings_content,
            text="Thời gian",
            bg=Rhea.BACKGROUND,
            fg=Rhea.FOREGROUND,
            font=Rhea.SECTION_FONT,
        )
        timing_heading.pack(anchor="w", pady=(2, 6))
        settings = tk.Frame(settings_content, bg=Rhea.BACKGROUND, padx=12, pady=8)
        settings.pack(fill="x")
        tk.Label(
            settings,
            text="Nhịp lặp khi hồi chiêu = 0",
            bg=Rhea.BACKGROUND,
            fg=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.BODY_FONT,
        ).grid(row=0, column=0, sticky="w")
        interval_entry = self.interval_entry = ttk.Entry(
            settings,
            textvariable=self.interval,
            style="Picker.TEntry",
            width=9,
            justify="center",
        )
        interval_entry.grid(row=0, column=1, padx=(12, 8))
        self.fixed_run_configuration_controls.append((interval_entry, tk.NORMAL))
        tk.Label(
            settings, text="ms", bg=Rhea.BACKGROUND, fg=Rhea.MUTED_FOREGROUND, font=Rhea.BODY_FONT
        ).grid(row=0, column=2, sticky="w")
        tk.Label(
            settings,
            text="Khoảng cách giữa phím",
            bg=Rhea.BACKGROUND,
            fg=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.BODY_FONT,
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))
        key_gap_entry = self.key_gap_entry = ttk.Entry(
            settings,
            textvariable=self.key_gap,
            style="Picker.TEntry",
            width=9,
            justify="center",
        )
        key_gap_entry.grid(row=1, column=1, padx=(12, 8), pady=(4, 0))
        self.fixed_run_configuration_controls.append((key_gap_entry, tk.NORMAL))
        tk.Label(
            settings, text="ms", bg=Rhea.BACKGROUND, fg=Rhea.MUTED_FOREGROUND, font=Rhea.BODY_FONT
        ).grid(row=1, column=2, sticky="w", pady=(4, 0))
        auto_button = RoundedButton(
            settings,
            text="TỰ TÍNH",
            command=self.auto_configure,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )
        auto_button.grid(row=0, column=3, padx=(12, 0), sticky="ns")
        self.fixed_run_configuration_controls.append((auto_button, tk.NORMAL))
        settings.grid_columnconfigure(0, weight=1)

        def layout_timing(_event=None):
            width = settings.winfo_width() - 2 * int(settings.cget("padx"))
            entries = (
                max(self.interval_entry.winfo_reqwidth(), self.key_gap_entry.winfo_reqwidth()) + 20
            )
            units = max(
                widget.winfo_reqwidth()
                for widget in settings.grid_slaves(column=2)
                if isinstance(widget, tk.Label)
            )
            auto_width = auto_button.winfo_reqwidth() + 12
            inline = width - entries - units - auto_width >= 145
            if int(auto_button.grid_info()["row"]) != (0 if inline else 2):
                if inline:
                    auto_button.grid_configure(
                        row=0, column=3, columnspan=1, padx=(12, 0), pady=0, sticky="ns"
                    )
                else:
                    auto_button.grid_configure(
                        row=2, column=0, columnspan=3, padx=0, pady=(4, 0), sticky="e"
                    )
            wrap = max(20, width - entries - units - (auto_width if inline else 0) - 4)
            for label in settings.grid_slaves(column=0):
                if isinstance(label, tk.Label) and int(label.cget("wraplength")) != wrap:
                    label.configure(wraplength=wrap)
            self.root.after_idle(self._resize_main_viewport)

        settings.bind("<Configure>", layout_timing)

        hotkey_panel = tk.Frame(settings_content, bg=Rhea.BACKGROUND, padx=12, pady=8)
        hotkey_panel.pack(fill="x", pady=(12, 0))
        hotkey_heading = tk.Label(
            hotkey_panel,
            text="PHÍM TẮT TOÀN CỤC",
            bg=Rhea.BACKGROUND,
            fg=Rhea.MUTED_FOREGROUND,
            font=Rhea.SECTION_FONT,
        )
        hotkey_headings = [
            tk.Label(
                hotkey_panel,
                text=text,
                bg=Rhea.BACKGROUND,
                fg=Rhea.MUTED_FOREGROUND,
                font=Rhea.CONTROL_FONT,
                anchor="w",
            )
            for text in ("Hành động", "Tổ hợp", "Phím")
        ]
        hotkey_actions = [
            tk.Label(
                hotkey_panel,
                text=text,
                bg=Rhea.BACKGROUND,
                fg=Rhea.FOREGROUND,
                font=Rhea.CONTROL_FONT,
                anchor="w",
            )
            for text in ("Bắt đầu / dừng", "Dừng ngay")
        ]

        self.hotkey_combos = []
        for row, modifier_var, key_var in (
            (2, self.toggle_modifier, self.toggle_key),
            (3, self.stop_modifier, self.stop_key),
        ):
            modifier_combo = ttk.Combobox(
                hotkey_panel,
                textvariable=modifier_var,
                values=MODIFIER_OPTIONS,
                state="readonly",
                width=13,
                style="Skill.TCombobox",
            )
            modifier_combo.grid(row=row, column=1, sticky="w", padx=(0, 8))
            key_combo = ttk.Combobox(
                hotkey_panel,
                textvariable=key_var,
                values=KEY_OPTIONS,
                state="readonly",
                width=6,
                style="Skill.TCombobox",
            )
            key_combo.grid(row=row, column=2, sticky="w")
            for combo in (modifier_combo, key_combo):
                combo.bind("<MouseWheel>", self._scroll_selector)
            self.hotkey_combos.extend((modifier_combo, key_combo))

        hotkey_panel.grid_columnconfigure(0, weight=1)
        self.apply_hotkeys_button = RoundedButton(
            hotkey_panel,
            text="ÁP DỤNG PHÍM TẮT",
            command=self.apply_hotkeys,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )

        def layout_hotkeys(_event=None):
            action_width = max(
                label.winfo_reqwidth() for label in hotkey_actions + hotkey_headings[:1]
            )
            modifier_width = max(widget.winfo_reqwidth() for widget in self.hotkey_combos[::2])
            key_width = max(widget.winfo_reqwidth() for widget in self.hotkey_combos[1::2])
            compact = action_width + modifier_width + key_width + 40 > hotkey_panel.winfo_width()
            if getattr(hotkey_panel, "_compact_layout", None) == compact:
                return
            hotkey_panel._compact_layout = compact
            if compact:
                hotkey_heading.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
                for heading in hotkey_headings:
                    heading.grid_remove()
                for index, action in enumerate(hotkey_actions):
                    action.grid(row=2 * index + 1, column=0, columnspan=2, sticky="w", pady=(6, 2))
                    modifier, key = self.hotkey_combos[2 * index : 2 * index + 2]
                    modifier.grid(row=2 * index + 2, column=0, sticky="w", padx=(0, 8))
                    key.grid(row=2 * index + 2, column=1, sticky="w")
                self.apply_hotkeys_button.grid(
                    row=5, column=0, columnspan=2, sticky="e", pady=(8, 0)
                )
            else:
                hotkey_heading.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
                for column, heading in enumerate(hotkey_headings):
                    heading.grid(row=1, column=column, sticky="w")
                for index, action in enumerate(hotkey_actions):
                    action.grid(row=index + 2, column=0, columnspan=1, sticky="w", pady=1)
                    modifier, key = self.hotkey_combos[2 * index : 2 * index + 2]
                    modifier.grid(row=index + 2, column=1, sticky="w", padx=(0, 8))
                    key.grid(row=index + 2, column=2, sticky="w")
                self.apply_hotkeys_button.grid(
                    row=4, column=1, columnspan=2, sticky="e", pady=(4, 0)
                )

        hotkey_panel.bind("<Configure>", layout_hotkeys)
        for action in hotkey_actions:
            action.bind("<Configure>", layout_hotkeys)
        layout_hotkeys()

        self.reset_button = RoundedButton(
            settings_content,
            text="Đặt lại mặc định",
            command=self.reset_defaults,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )
        self.reset_button.pack(anchor="e", pady=(12, 0))
        self.update_events = queue.Queue()
        self.update_offer = None
        self.update_package = None
        self.update_intent = False
        self.update_state = None
        self.update_progress_value = 0
        self._build_about(about_content)
        self.update_notice = RoundedButton(
            footer,
            text="Có bản cập nhật",
            command=self._show_update_page,
            bg=Rhea.SECONDARY,
            fg=Rhea.SECONDARY_FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )

        button_row = tk.Frame(footer, bg=Rhea.BACKGROUND)
        # Let status text grow above the actions without moving the buttons.
        button_row.pack(side="bottom", fill="x", pady=(8, 0))
        self.toggle_button = RoundedButton(
            button_row,
            text="BẮT ĐẦU",
            command=self.toggle,
            bg=Rhea.PRIMARY,
            fg=Rhea.PRIMARY_FOREGROUND,
            activebackground=Rhea.PRIMARY_HOVER,
            activeforeground=Rhea.PRIMARY_FOREGROUND,
            font=Rhea.SECTION_FONT,
            pady=6,
            main_action=True,
        )
        self.stop_button = RoundedButton(
            button_row,
            text="DỪNG NGAY",
            command=self.stop,
            bg=Rhea.STOP,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.STOP_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.SECTION_FONT,
            pady=6,
            main_action=True,
        )

        utility_row = tk.Frame(button_row, bg=Rhea.BACKGROUND)
        button_row.columnconfigure(2, weight=1)
        self.language_button = RoundedButton(
            utility_row,
            text="EN" if self.language == "vi" else "VI",
            command=self.toggle_language,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CAPTION_STRONG_FONT,
            padx=7,
            pady=3,
        )
        self.language_button.pack(side="right")
        self.version_label = tk.Label(
            utility_row,
            text=f"v{APP_VERSION}",
            bg=Rhea.BACKGROUND,
            fg=Rhea.SUBTLE_FOREGROUND,
            font=Rhea.CAPTION_FONT,
        )
        self.version_label.pack(side="right", padx=(0, 8))

        def layout_actions(_event=None):
            width = max(self.toggle_button.winfo_reqwidth(), self.stop_button.winfo_reqwidth())
            utility_width = utility_row.winfo_reqwidth()
            side_by_side = button_row.winfo_width() >= 2 * width + 14 + 8 + utility_width
            layout = (side_by_side, width)
            if getattr(button_row, "_action_layout", None) == layout:
                return
            button_row._action_layout = layout
            button_row.columnconfigure(0, minsize=width + (14 if side_by_side else 0))
            button_row.columnconfigure(1, minsize=width if side_by_side else 0)
            self.toggle_button.grid(
                row=0, column=0, sticky="ew", padx=(0, 14 if side_by_side else 0)
            )
            self.stop_button.grid(
                row=0 if side_by_side else 1,
                column=1 if side_by_side else 0,
                sticky="ew",
                pady=(0 if side_by_side else 4, 0),
            )

            utility_row.grid(
                row=0 if side_by_side else 1,
                column=2,
                sticky="e",
                padx=(8, 0),
                pady=(0 if side_by_side else 4, 0),
            )

        button_row.bind("<Configure>", layout_actions)
        utility_row.bind("<Configure>", layout_actions, add="+")
        self.toggle_button.bind("<Configure>", layout_actions, add="+")
        self.stop_button.bind("<Configure>", layout_actions, add="+")
        self._layout_main_actions = layout_actions
        layout_actions()

        status_bar = tk.Frame(footer, bg=Rhea.BACKGROUND, pady=6)
        status_bar.pack(fill="x", pady=(6, 0))
        self.runtime_state_label = tk.Label(
            status_bar, bg=Rhea.BACKGROUND, font=Rhea.SECTION_FONT, anchor="w"
        )
        self.runtime_state_label.pack(fill="x")
        status_label = tk.Label(
            status_bar,
            textvariable=self.status,
            bg=Rhea.BACKGROUND,
            fg=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.CONTROL_FONT,
            anchor="w",
            justify="left",
        )
        status_label.pack(fill="x", pady=(2, 0))
        status_label.bind(
            "<Configure>", lambda event: status_label.configure(wraplength=max(1, event.width - 4))
        )

    def _make_workspace_page(self, label):
        viewport = tk.Frame(self.workspace, bg=Rhea.BACKGROUND)
        self.workspace.add(viewport, text=self._tr(label))
        self.workspace_labels[str(viewport)] = label
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        canvas = tk.Canvas(
            viewport,
            bg=Rhea.BACKGROUND,
            bd=0,
            highlightthickness=0,
            width=1,
            height=1,
            yscrollincrement=1,
            takefocus=False,
        )
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            viewport,
            orient="vertical",
            command=canvas.yview,
            takefocus=False,
            style="Workspace.Vertical.TScrollbar",
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        scrollbar.grid_remove()
        canvas.configure(yscrollcommand=scrollbar.set)
        content = tk.Frame(canvas, bg=Rhea.BACKGROUND, padx=Rhea.WORKSPACE_PAGE_PADDING, pady=12)
        item = canvas.create_window(0, 0, window=content, anchor="nw")
        self.workspace_pages[str(viewport)] = (canvas, scrollbar, item)
        canvas.bind("<Configure>", lambda _event: self._resize_main_viewport())
        content.bind("<Configure>", lambda _event: self._resize_main_viewport())
        return viewport, content

    def _sync_workspace(self, _event=None):
        page = self.workspace.select()
        if page:
            self.main_canvas, self.main_scrollbar, self.main_content_window = self.workspace_pages[
                page
            ]
            self._resize_main_viewport()

    def _build_about(self, parent):
        summary = tk.Frame(parent, bg=Rhea.BACKGROUND, padx=14, pady=12)
        summary.pack(fill="x")
        tk.Label(
            summary,
            text="Auto Skill",
            bg=Rhea.BACKGROUND,
            fg=Rhea.FOREGROUND,
            font=Rhea.ABOUT_TITLE_FONT,
        ).pack(anchor="w")
        self.about_version = tk.Label(
            summary, bg=Rhea.BACKGROUND, fg=Rhea.SECONDARY_FOREGROUND, font=Rhea.BODY_FONT
        )
        self.about_version.pack(anchor="w", pady=(2, 8))
        if portable_update.PREVIEW_TAG:
            tk.Label(
                summary,
                text="Kênh thử nghiệm",
                bg=Rhea.BACKGROUND,
                fg=Rhea.SECONDARY_FOREGROUND,
                font=Rhea.CONTROL_STRONG_FONT,
            ).pack(anchor="w", pady=(0, 6))
        description = tk.Label(
            summary,
            text="Gửi phím theo hồ sơ cho cửa sổ bạn chọn.",
            bg=Rhea.BACKGROUND,
            fg=Rhea.FOREGROUND,
            font=Rhea.BODY_FONT,
            anchor="w",
            justify="left",
        )
        description.pack(fill="x")
        description.bind(
            "<Configure>",
            lambda event: description.configure(wraplength=max(1, event.width - 2)),
        )
        tk.Label(
            parent,
            text="Bản mới trên GitHub",
            bg=Rhea.BACKGROUND,
            fg=Rhea.FOREGROUND,
            font=Rhea.SECTION_FONT,
        ).pack(anchor="w", pady=(16, 6))
        self.releases_button = RoundedButton(
            parent,
            text="Mở GitHub Releases",
            command=self._open_releases,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )
        self.update_text = tk.StringVar()
        self.update_label = tk.Label(
            parent,
            bg=Rhea.BACKGROUND,
            fg=Rhea.SECONDARY_FOREGROUND,
            font=Rhea.BODY_FONT,
            anchor="w",
            justify="left",
            textvariable=self.update_text,
        )
        self.update_label.bind(
            "<Configure>",
            lambda event: self.update_label.configure(wraplength=max(1, event.width - 2)),
        )
        self.update_progress = ttk.Progressbar(parent, maximum=100)
        self.update_progress_running = False
        self.update_actions = tk.Frame(parent, bg=Rhea.BACKGROUND)
        self.update_actions.pack(fill="x")
        self.check_update_button = RoundedButton(
            self.update_actions,
            text="Kiểm tra cập nhật",
            command=self._check_update,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )
        self.install_update_button = RoundedButton(
            self.update_actions,
            text="Cài và khởi động lại",
            command=self._request_install,
            bg=Rhea.SECONDARY,
            fg=Rhea.FOREGROUND,
            activebackground=Rhea.SECONDARY_HOVER,
            activeforeground=Rhea.BRIGHT,
            font=Rhea.CONTROL_STRONG_FONT,
            padx=12,
            pady=4,
        )
        self.releases_button.pack(anchor="w", pady=(6, 0))

    def _show_update_page(self):
        self.workspace.select(self.about_page)
        self._sync_workspace()
        self.install_update_button.focus_set()

    def _set_update_state(self, state, version=None):
        self.update_state = state, version
        self._render_update()

    def _render_update(self):
        state, version = self.update_state or ("idle", None)
        text = {
            "checking": "Đang kiểm tra",
            "downloading": "Đang tải bản {version}",
            "verifying": "Đang xác minh bản {version}",
            "ready": "Sẵn sàng cài bản {version}",
            "installed": "Đã cập nhật lên {version}",
            "latest": "Bạn đang dùng bản mới nhất của kênh này.",
            "release_missing": "Chưa có bản phát hành.",
            "preview_missing": "Không tìm thấy bản thử trên GitHub.",
            "error": "Không kiểm tra được. Thử lại sau.",
            "download_error": "Không tải được. Thử lại sau.",
        }.get(state)
        self.update_text.set(self._tr(text, version=version) if text else "")
        if text:
            if not self.update_label.winfo_manager():
                self.update_label.pack(fill="x", before=self.update_actions, pady=(0, 6))
        else:
            self.update_label.pack_forget()
        if state in {"checking", "downloading", "verifying"}:
            if not self.update_progress.winfo_manager():
                self.update_progress.pack(fill="x", before=self.update_actions, pady=(0, 8))
            if state == "checking":
                self.update_progress.configure(mode="indeterminate")
                if not self.update_progress_running:
                    self.update_progress.start(12)
                    self.update_progress_running = True
            else:
                self.update_progress.stop()
                self.update_progress_running = False
                self.update_progress.configure(mode="determinate", value=self.update_progress_value)
        else:
            self.update_progress.stop()
            self.update_progress_running = False
            self.update_progress.pack_forget()
        if state == "ready":
            self.check_update_button.pack_forget()
            self.install_update_button.pack(anchor="w")
            self.update_notice.pack(fill="x", pady=(6, 0))
        else:
            self.install_update_button.pack_forget()
            self.update_notice.pack_forget()
            if getattr(sys, "frozen", False):
                self.check_update_button.configure(
                    text=self._tr("Thử lại cập nhật")
                    if state in {"error", "download_error", "release_missing", "preview_missing"}
                    else self._tr("Kiểm tra cập nhật"),
                    state=tk.DISABLED
                    if state in {"checking", "downloading", "verifying"}
                    else tk.NORMAL,
                )
                self.check_update_button.pack(anchor="w")

    def _auto_update_check(self):
        if (
            self.update_state
            and self.update_state[0] == "installed"
            and not getattr(self, "_update_success_reported", False)
        ):
            self._update_success_reported = True
        else:
            self._check_update()
        self.root.after(6 * 60 * 60 * 1000, self._auto_update_check)

    def _check_update(self):
        if self.closing or not getattr(sys, "frozen", False):
            return
        if self.update_state and self.update_state[0] in {
            "checking",
            "downloading",
            "verifying",
            "ready",
        }:
            return
        self.update_progress_value = 0
        self._set_update_state("checking")

        def worker():
            offer = None
            try:
                offer = portable_update.check_latest(APP_VERSION)
                if not offer:
                    self.update_events.put(("latest", None, None))
                    return
                self.update_events.put(("downloading", offer, None))
                last_percent = 0

                def report_progress(received):
                    nonlocal last_percent
                    percent = min(100, received * 100 // offer.size)
                    if percent > last_percent:
                        last_percent = percent
                        self.update_events.put(("progress", offer, percent))

                package = portable_update.get_package(offer, progress=report_progress)
            except portable_update.ReleaseUnavailable as missing:
                self.update_events.put(
                    ("preview_missing" if missing.preview else "release_missing", None, None)
                )
            except (OSError, ValueError):
                self.update_events.put(("download_error" if offer else "error", None, None))
            else:
                self.update_events.put(("ready", offer, package))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self._poll_update)

    def _poll_update(self):
        try:
            while True:
                state, offer, package = self.update_events.get_nowait()
                if state == "progress":
                    self.update_progress_value = package
                    state = "verifying" if package == 100 else "downloading"
                elif state == "ready":
                    self.update_offer, self.update_package = offer, package
                self._set_update_state(state, offer.version if offer else None)
        except queue.Empty:
            pass
        if self.update_state[0] in {"checking", "downloading", "verifying"}:
            self.root.after(100, self._poll_update)

    def _request_install(self):
        if self.closing or self.stopping or not self.update_package or not self.update_offer:
            return
        if self.running or self.pending_release_keys or self.held_skill_keys:
            self._set_status("Dừng kỹ năng trước khi cập nhật.")
            return
        self.update_intent = True
        try:
            self.close()
        finally:
            self.update_intent = False

    def _open_releases(self):
        if not webbrowser.open(RELEASES_URL):
            self._showerror("Không mở được trình duyệt", RELEASES_URL, parent=self.root)

    def _resize_main_viewport(self, _event=None):
        canvas = self.main_canvas
        if not canvas.winfo_exists():
            return
        content = canvas.nametowidget(canvas.itemcget(self.main_content_window, "window"))
        available = canvas.winfo_height()
        required = content.winfo_reqheight()
        if self.workspace.select() == str(self.skills_page):
            fixed = required - self.skill_canvas.winfo_reqheight()
            skill_height = max(72, available - fixed)
            if int(self.skill_canvas.cget("height")) != skill_height:
                self.skill_canvas.configure(height=skill_height)
            required = fixed + skill_height
        height = max(available, required)
        canvas.itemconfigure(self.main_content_window, width=canvas.winfo_width(), height=height)
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), height))
        if height > available:
            self.main_scrollbar.grid()
        else:
            self.main_scrollbar.grid_remove()
            canvas.yview_moveto(0)

    def _in_main_content(self, widget):
        target = self.main_canvas.itemcget(self.main_content_window, "window")
        while widget is not None:
            if str(widget) == target:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _reveal_main_control(self, event):
        if self._in_main_content(event.widget):
            self._resize_main_viewport()
            self.root.after_idle(self._reveal_main_widget, event.widget)

    def _reveal_main_widget(self, widget):
        canvas = self.main_canvas
        if (
            not widget.winfo_exists()
            or not self._in_main_content(widget)
            or canvas.yview() == (0.0, 1.0)
        ):
            return
        # The skill list has its own scrolling, so reveal its viewport first.
        ancestor = widget
        while ancestor is not None and ancestor is not self.skill_canvas:
            ancestor = getattr(ancestor, "master", None)
        if ancestor is not None:
            widget = self.skill_canvas
        # Tk can report stale screen coordinates for a canvas child clipped by the viewport.
        top = 0
        part = widget
        while part.master is not canvas:
            top += part.winfo_y()
            part = part.master
        bottom = top + widget.winfo_height()
        limit = canvas.bbox(self.main_content_window)
        if limit:
            if top < canvas.canvasy(0):
                canvas.yview_moveto(top / limit[3])
            elif bottom > canvas.canvasy(canvas.winfo_height()):
                canvas.yview_moveto((bottom - canvas.winfo_height()) / limit[3])

    def _scroll_main(self, event):
        if (
            event.delta
            and self._in_main_content(event.widget)
            and self.main_canvas.yview() != (0.0, 1.0)
        ):
            step = max(1, round(abs(event.delta) * 36 / 120))
            self.main_canvas.yview_scroll(-step if event.delta > 0 else step, "units")
            return "break"
        return None

    def _scroll_selector(self, event):
        # Handle the wheel before TCombobox can select a different value.
        # A posted dropdown is a separate listbox with its own native bindings.
        if event.widget.master is self.skill_rows_frame and self._scroll_skill_rows(event):
            return "break"
        self._scroll_main(event)
        return "break"

    def _refresh_skill_rows(self):
        for child in self.skill_rows_frame.winfo_children():
            child.destroy()

        self.skill_row_controls = []
        self.remove_skill_buttons = []
        self.skill_key_combos = []
        self.skill_group_combos = []
        self.skill_mode_combos = []
        self.cooldown_entries = []
        self.skill_compact_labels = []
        self.skill_compact_layout = None
        for index in range(len(self.enabled)):
            row = index
            first_control = len(self.skill_row_controls)
            enabled_checkbox = tk.Checkbutton(
                self.skill_rows_frame,
                variable=self.enabled[index],
                text=str(index + 1),
                width=0,
                pady=0,
                bg=Rhea.BACKGROUND,
                activebackground=Rhea.BACKGROUND,
                selectcolor=Rhea.RAISED,
                highlightthickness=2,
                highlightbackground=Rhea.BACKGROUND,
                highlightcolor=Rhea.FOCUS,
                fg=Rhea.FOREGROUND,
                activeforeground=Rhea.FOREGROUND,
                font=Rhea.CONTROL_FONT,
                anchor="w",
                command=self._update_skill_count,
            )
            enabled_checkbox.grid(row=row, column=0, sticky="w", padx=(0, 4), pady=1)
            self.skill_row_controls.append((enabled_checkbox, tk.NORMAL))

            group_combo = ttk.Combobox(
                self.skill_rows_frame,
                textvariable=self.skill_groups[index],
                values=tuple(self._tr(group) for group in KEY_GROUP_OPTIONS),
                state="readonly",
                width=1,
                style="SkillRow.Skill.TCombobox",
            )
            self.skill_group_combos.append(group_combo)
            group_combo.grid(row=row, column=1, sticky="w", padx=(0, 5), pady=1)
            group_combo.bind(
                "<<ComboboxSelected>>",
                lambda _event, slot=index: self._skill_group_changed(slot),
            )
            self.skill_row_controls.append((group_combo, "readonly"))

            key_combo = ttk.Combobox(
                self.skill_rows_frame,
                textvariable=self.skill_keys[index],
                values=tuple(
                    self._tr(key)
                    for key in KEY_GROUPS[
                        ENGLISH_TEXT_REVERSE.get(
                            self.skill_groups[index].get(), self.skill_groups[index].get()
                        )
                    ]
                ),
                state="readonly",
                width=1,
                style="SkillRow.Skill.TCombobox",
            )
            key_combo.grid(row=row, column=2, sticky="w", padx=(0, 5), pady=1)
            self.skill_key_combos.append(key_combo)
            self.skill_row_controls.append((key_combo, "readonly"))

            mode_combo = ttk.Combobox(
                self.skill_rows_frame,
                textvariable=self.skill_modes[index],
                values=tuple(self._tr(mode) for mode in SKILL_PRESS_MODES),
                state="readonly",
                width=1,
                style="SkillRow.Skill.TCombobox",
            )
            self.skill_mode_combos.append(mode_combo)
            mode_combo.grid(row=row, column=3, sticky="w", padx=(0, 5), pady=1)
            self.skill_row_controls.append((mode_combo, "readonly"))

            cooldown_entry = ttk.Entry(
                self.skill_rows_frame,
                textvariable=self.cooldowns[index],
                style="Picker.TEntry",
                width=5,
                justify="center",
            )
            cooldown_entry.grid(row=row, column=4, sticky="w", padx=(0, 5), pady=1)
            self.skill_row_controls.append((cooldown_entry, tk.NORMAL))
            self.cooldown_entries.append(cooldown_entry)

            remove_state = tk.NORMAL if len(self.enabled) > 1 else tk.DISABLED
            remove_button = ttk.Button(
                self.skill_rows_frame,
                command=lambda slot=index: self.remove_skill(slot),
                width=8,
                state=remove_state,
                style="Picker.TButton",
            )
            remove_button.grid(row=row, column=5, sticky="ew", pady=1)
            remove_button.bind("<Return>", lambda event: event.widget.invoke())
            self.remove_skill_buttons.append(remove_button)
            self.skill_row_controls.append((remove_button, remove_state))

            self.skill_compact_labels.append(
                [
                    tk.Label(
                        self.skill_rows_frame,
                        text=self._tr(heading),
                        bg=Rhea.BACKGROUND,
                        fg=Rhea.MUTED_FOREGROUND,
                        font=Rhea.CONTROL_FONT,
                        anchor="w",
                    )
                    for heading in self.skill_headings[1:]
                ]
            )
            for control, _state in self.skill_row_controls[first_control:]:
                control.bind(
                    "<FocusIn>",
                    lambda event, slot=index: self._reveal_skill_row(slot, event.widget),
                    add="+",
                )
                wheel = (
                    self._scroll_selector
                    if isinstance(control, ttk.Combobox)
                    else self._scroll_skill_rows
                )
                control.bind("<MouseWheel>", wheel)

        self._layout_skill_controls(self.skill_canvas.winfo_width())
        self._update_skill_count()
        self.add_skill_button.configure(
            state=tk.NORMAL if len(self.enabled) < len(KEY_BINDINGS) else tk.DISABLED
        )
        self.run_configuration_controls = (
            self.fixed_run_configuration_controls
            + self.skill_row_controls
            + [(self.add_skill_button, self.add_skill_button.cget("state"))]
        )
        self._update_run_configuration_controls()
        self.root.after_idle(self._update_skill_scrollbar)
        self.root.after_idle(self._sync_skill_header_positions)
        self._watch_profile_draft()

    def _update_skill_count(self):
        enabled_count = sum(value.get() for value in self.enabled)
        if self.language == "en":
            text = f"{len(self.enabled)} slots · {enabled_count} active"
        else:
            text = f"{len(self.enabled)} ô · {enabled_count} bật"
        self.skill_count_label.configure(text=text)
        for index, button in enumerate(self.remove_skill_buttons, start=1):
            verb = "Remove" if self.language == "en" else "X\u00f3a"
            button.configure(text=f"{verb} {index}")

    def _scroll_skill_rows(self, event):
        first, last = self.skill_canvas.yview()
        can_scroll = (event.delta > 0 and first > 0) or (event.delta < 0 and last < 1)
        if not can_scroll:
            return None
        step = max(1, round(abs(event.delta) * 36 / 120))
        self.skill_canvas.yview_scroll(-step if event.delta > 0 else step, "units")
        return "break"

    def _reveal_skill_row(self, index, widget=None):
        canvas = self.skill_canvas
        bounds = canvas.bbox(self.skill_canvas_window)
        if bounds is None or index >= len(self.enabled):
            return
        if self.skill_compact_layout and widget is not None:
            top, height = widget.winfo_y(), widget.winfo_height()
        else:
            stride = 5 if self.skill_compact_layout else 1
            row = index * stride
            _left, top, _width, height = self.skill_rows_frame.grid_bbox(
                0, row, 5, row + stride - 1
            )
        y0, y1 = bounds[1], bounds[3]
        view_top = canvas.canvasy(0)
        view_bottom = canvas.canvasy(canvas.winfo_height())
        if y1 - y0 <= canvas.winfo_height():
            return
        if top < view_top:
            canvas.yview_moveto((top - y0) / (y1 - y0))
        elif top + height > view_bottom:
            canvas.yview_moveto((top + height - canvas.winfo_height() - y0) / (y1 - y0))

    def _layout_skill_controls(self, width):
        if not self.skill_row_controls:
            return
        rows = [
            self.skill_row_controls[offset : offset + 6]
            for offset in range(0, len(self.skill_row_controls), 6)
        ]
        column_widths = [
            max(control.winfo_reqwidth() for control, _state in column) for column in zip(*rows)
        ]
        for index, text_width in enumerate(self.skill_combo_text_widths, start=1):
            # The width=1 request is one zero glyph plus the Clam field and arrow.
            column_widths[index] += text_width - self.skill_combo_character_width + 2
        for index, label in enumerate(self.skill_headings):
            # Reserve space for either language, without a measurement loop when translated.
            headings = (label, ENGLISH_TEXT.get(label, label))
            if index == 4:
                # The heading can extend over the unlabelled remove column.
                headings = tuple(word for heading in headings for word in heading.split())
            column_widths[index] = max(
                column_widths[index],
                max(self.skill_header_font.measure(text) for text in headings) + 4,
            )
        gaps = (2, 2, 2, 2, 2, 0)
        minimums = [value + gap for value, gap in zip(column_widths, gaps)]
        compact = width < sum(minimums)
        if self.skill_compact_layout == compact:
            return
        self.skill_compact_layout = compact
        for column in range(6):
            self.skill_rows_frame.grid_columnconfigure(
                column,
                minsize=0 if compact else minimums[column],
                weight=int(compact and column == 1),
            )
        if compact:
            self.skill_header_frame.grid_remove()
        else:
            self.skill_header_frame.grid()
        for index, row in enumerate(rows):
            labels = self.skill_compact_labels[index]
            if compact:
                base = index * 5
                row[0][0].grid(row=base, column=0, sticky="w", padx=(0, 8), pady=(8, 2))
                row[-1][0].grid(row=base, column=1, sticky="e", padx=0, pady=(8, 2))
                for field, (label, (control, _state)) in enumerate(zip(labels, row[1:-1]), start=1):
                    label.grid(row=base + field, column=0, sticky="w", padx=(0, 8), pady=2)
                    control.grid(row=base + field, column=1, sticky="ew", padx=0, pady=2)
            else:
                for label in labels:
                    label.grid_remove()
                for column, ((control, _state), gap) in enumerate(zip(row, gaps)):
                    control.grid(
                        row=index,
                        column=column,
                        sticky="ew" if column else "w",
                        padx=(0, gap),
                        pady=2,
                    )
        self.root.after_idle(self._sync_skill_header_positions)

    def _skill_canvas_configured(self, event):
        self._layout_skill_controls(event.width)
        self.skill_canvas.itemconfigure(self.skill_canvas_window, width=event.width)
        self.root.after_idle(self._update_skill_scrollbar)
        self.root.after_idle(self._sync_skill_header_positions)

    def _skill_rows_configured(self, _event):
        self.skill_canvas.configure(scrollregion=self.skill_canvas.bbox("all"))
        self.root.after_idle(self._sync_skill_header_positions)

    def _sync_skill_header_positions(self):
        if (
            self.skill_compact_layout
            or not self.skill_header_frame.winfo_exists()
            or not self.skill_row_controls
        ):
            return
        header_x = self.skill_header_frame.winfo_rootx()
        positions = []
        header_height = 23
        for index, label in enumerate(self.skill_header_labels):
            control = self.skill_row_controls[index][0]
            x = control.winfo_rootx() - header_x
            # The last heading can share space with the unlabelled remove column.
            last_column = index + int(index == len(self.skill_header_labels) - 1)
            column_width = self.skill_rows_frame.grid_bbox(index, 0, last_column, 0)[2]
            width = max(1, control.winfo_width(), column_width - 2)
            label.configure(wraplength=width, anchor="w")
            header_height = max(header_height, label.winfo_reqheight())
            positions.append((label, x, width))
        if int(self.skill_header_frame.cget("height")) != header_height:
            self.skill_header_frame.configure(height=header_height)
            self.root.after_idle(self._resize_main_viewport)
        for label, x, width in positions:
            label.place(x=x, y=0, width=width, height=header_height)

    def _update_run_configuration_controls(self):
        if not self.running:
            return
        for control, _enabled_state in self.run_configuration_controls:
            control.configure(state=tk.DISABLED)

    def _update_skill_scrollbar(self):
        if not self.skill_canvas.winfo_exists():
            return
        if self.skill_rows_frame.winfo_reqheight() > self.skill_canvas.winfo_height():
            self.skill_scrollbar.grid()
        else:
            self.skill_scrollbar.grid_remove()

    def _skill_group_changed(self, index):
        group = self._canonical_text(self.skill_groups[index].get())
        keys = tuple(KEY_GROUPS[group])
        self.skill_key_combos[index].configure(values=tuple(self._tr(key) for key in keys))
        if self._canonical_text(self.skill_keys[index].get()) not in keys:
            self.skill_keys[index].set(self._tr(keys[0]))

    def add_skill(self):
        if self.running:
            return False
        assigned_keys = {self._canonical_text(value.get()) for value in self.skill_keys}
        new_key = next(
            (key for group in KEY_GROUPS.values() for key in group if key not in assigned_keys),
            None,
        )
        if new_key is None:
            self._showerror("Đã đạt giới hạn", "Tất cả phím hiện có đã được gán.", parent=self.root)
            return False

        self.enabled.append(tk.BooleanVar(value=True))
        self.skill_groups.append(tk.StringVar(value=self._tr(KEY_TO_GROUP[new_key])))
        self.skill_keys.append(tk.StringVar(value=self._tr(new_key)))
        self.cooldowns.append(tk.StringVar(value="0"))
        self.skill_modes.append(tk.StringVar(value=self._tr("Bấm")))
        self.skill_next_press_at.append(0.0)
        self.cooldown_configs.append(None)
        self.cooldown_values.append(0.0)
        self._refresh_skill_rows()
        index = len(self.enabled) - 1
        control = self.skill_group_combos[index]

        def focus_new_row():
            if control.winfo_exists() and not self.running:
                self._reveal_skill_row(index)
                control.focus_set()

        self.root.after_idle(focus_new_row)
        self._save_settings()
        return True

    def remove_skill(self, index):
        if self.running or self.stopping or self.held_skill_keys or self.pending_release_keys:
            return False
        if len(self.enabled) <= 1 or not 0 <= index < len(self.enabled):
            return False

        focus_was_in_list = self.root.focus_get() in self.skill_rows_frame.winfo_children()
        for values in (
            self.enabled,
            self.skill_groups,
            self.skill_keys,
            self.cooldowns,
            self.skill_modes,
            self.skill_next_press_at,
            self.cooldown_configs,
            self.cooldown_values,
        ):
            values.pop(index)
        self._refresh_skill_rows()
        if focus_was_in_list:
            if len(self.enabled) > 1:
                self.skill_key_combos[min(index, len(self.enabled) - 1)].focus_set()
            else:
                self.add_skill_button.focus_set()
        self._save_settings()
        return True

    def _refresh_profile_choices(self):
        names = tuple(self.profiles)
        self.profile_combo.configure(values=names)
        if self.profile_name.get() not in self.profiles and names:
            self.profile_name.set(names[0])
        self._queue_profile_draft_indicator()

    def _profile_selection_changed(self, _event=None):
        if self.running:
            self.profile_name.set(self.active_profile_name)
            return "break"
        if not self.load_selected_profile():
            self.profile_name.set(self.active_profile_name)
            return "break"

    def _validate_profile_name(self, name):
        name = name.strip()
        if not name:
            self._showerror("Tên chưa hợp lệ", "Nhập tên cho cấu hình.", parent=self.root)
            return ""
        if len(name) > 40:
            self._showerror("Tên quá dài", "Tên cấu hình tối đa 40 ký tự.", parent=self.root)
            return ""
        return name

    def save_selected_profile(self):
        if self.running:
            return False
        name = self._validate_profile_name(self.profile_name.get())
        if not name:
            return False
        return self._persist_profile(name)

    def save_profile_as(self):
        if self.running:
            return False
        name = self._askstring(
            "Lưu profile thành",
            "Tên cấu hình:",
            parent=self.root,
        )
        if name is None:
            return False
        name = self._validate_profile_name(name)
        if not name:
            return False
        if name in self.profiles and not self._askyesno(
            "Ghi đè profile",
            f"Hồ sơ '{name}' đã tồn tại. Ghi đè?",
            parent=self.root,
        ):
            return False

        return self._persist_profile(name)

    def create_default_profile(self):
        if self.running:
            return False

        name = self._tr("Profile mới")
        suffix = 2
        while name in self.profiles:
            name = self._tr("Profile mới {suffix}", suffix=suffix)
            suffix += 1

        previous_active_name = self.active_profile_name
        previous_profile = self._profile_from_current()
        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Hồ sơ chưa lưu",
                f"Lưu thay đổi của profile '{previous_active_name}' trước khi tạo profile mới?\n\n"
                "Chọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.",
                parent=self.root,
            )
            if save_changes is None:
                return False
            if save_changes and not self._persist_profile(previous_active_name):
                return False
            previous_profile = self._profile_from_current()

        default_profile = self._profile_from_settings({})
        self.profiles[name] = default_profile
        self._refresh_profile_choices()
        self._apply_profile_data(name, default_profile)
        profiles_saved = self._save_profiles()
        if not profiles_saved or not self._save_settings():
            self.profiles.pop(name, None)
            self._apply_profile_data(previous_active_name, previous_profile)
            self._refresh_profile_choices()
            if profiles_saved:
                self._save_profiles()
            return False

        self._set_status("Đã tạo profile mặc định: {name}", name=name)
        return True

    def rename_active_profile(self):
        if self.running:
            return False

        old_name = self.active_profile_name
        name = self._askstring(
            "Đổi tên hồ sơ",
            "Tên mới:",
            initialvalue=old_name,
            parent=self.root,
        )
        if name is None:
            return False
        name = self._validate_profile_name(name)
        if not name or name == old_name:
            return False
        if name in self.profiles:
            self._showerror("Tên đã tồn tại", f"Hồ sơ '{name}' đã tồn tại.", parent=self.root)
            return False

        profile = self.profiles.pop(old_name)
        self.profiles[name] = profile
        self.active_profile_name = name
        self.profile_name.set(name)
        self._refresh_profile_choices()
        profiles_saved = self._save_profiles()
        if not profiles_saved or not self._save_settings():
            self.profiles.pop(name, None)
            self.profiles[old_name] = profile
            self.active_profile_name = old_name
            self.profile_name.set(old_name)
            self._refresh_profile_choices()
            if profiles_saved and self._save_profiles():
                self._save_settings()
            return False

        self._set_status("Đã đổi tên hồ sơ thành: {name}", name=name)
        return True

    def load_selected_profile(self):
        if self.running:
            return False
        name = self.profile_name.get()
        profile = self.profiles.get(name)
        if not isinstance(profile, dict):
            self._showerror(
                "Không tìm thấy profile", "Chọn một cấu hình đã lưu để nạp.", parent=self.root
            )
            return False

        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Hồ sơ chưa lưu",
                f"Lưu thay đổi của profile '{self.active_profile_name}' trước khi chuyển?\n\n"
                "Chọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.",
                parent=self.root,
            )
            if save_changes is None:
                self.profile_name.set(self.active_profile_name)
                return False
            if save_changes and not self._persist_profile(self.active_profile_name):
                self.profile_name.set(self.active_profile_name)
                return False
            profile = self.profiles.get(name, profile)

        previous_name = self.active_profile_name
        previous_profile = self._profile_from_current()
        self._apply_profile_data(name, profile)
        profiles_saved = self._save_profiles()
        if not profiles_saved or not self._save_settings():
            self._apply_profile_data(previous_name, previous_profile)
            if profiles_saved:
                self._save_profiles()
            return False
        self._set_status("Đã nạp profile: {name}", name=name)
        return True

    def _apply_profile_data(self, name, profile):
        skills = self._load_skill_configs(
            {"skills": profile.get("skills")}, preserve_invalid_cooldowns=True
        )
        while len(self.enabled) > len(skills):
            self.enabled.pop()
            self.skill_groups.pop()
            self.skill_keys.pop()
            self.cooldowns.pop()
            self.skill_modes.pop()
        while len(self.enabled) < len(skills):
            self.enabled.append(tk.BooleanVar(value=True))
            self.skill_groups.append(tk.StringVar(value=self._tr("Chữ cái")))
            self.skill_keys.append(tk.StringVar(value="A"))
            self.cooldowns.append(tk.StringVar(value="0"))
            self.skill_modes.append(tk.StringVar(value=self._tr("Bấm")))

        for index, skill in enumerate(skills):
            self.enabled[index].set(skill["enabled"])
            self.skill_groups[index].set(self._tr(skill["group"]))
            self.skill_keys[index].set(self._tr(skill["key"]))
            self.cooldowns[index].set(skill["cooldown"])
            self.skill_modes[index].set(self._tr(skill["mode"]))

        self.skill_next_press_at = [0.0 for _ in skills]
        self.cooldown_configs = [None for _ in skills]
        self.cooldown_values = [0.0 for _ in skills]
        self.pending_skill_slots.clear()
        self.held_skill_keys.clear()
        self.interval.set(str(profile.get("interval", "1000")))
        self.key_gap.set(str(profile.get("key_gap", "80")))
        self.active_profile_name = name
        self.profile_name.set(name)
        self._refresh_skill_rows()

    def delete_selected_profile(self):
        if self.running:
            return False
        name = self.profile_name.get()
        if name not in self.profiles:
            return False
        if len(self.profiles) <= 1:
            self._showerror("Không thể xóa", "Cần giữ lại ít nhất một hồ sơ.", parent=self.root)
            return False
        dirty = name == self.active_profile_name and self._profile_has_unsaved_changes()
        prompt = "Xóa hồ sơ ‘{name}’ và bỏ thay đổi chưa lưu?" if dirty else "Xóa hồ sơ ‘{name}’?"
        if not self._askyesno(
            "Xóa hồ sơ", self._tr(prompt, name=name), parent=self.root, delete=True
        ):
            return False

        previous_active_name = self.active_profile_name
        deleting_active = name == previous_active_name
        if deleting_active:
            replacement_name = next(candidate for candidate in self.profiles if candidate != name)
            replacement = self.profiles[replacement_name]
            self.active_profile_name = replacement_name
            # Save settings before removing the preset. On interruption the old preset still exists.
            if not self._save_settings(profile_override=replacement):
                self.active_profile_name = previous_active_name
                return False
        previous_profiles = self.profiles.copy()
        self.profiles.pop(name)
        if not self._save_profiles():
            self.active_profile_name = previous_active_name
            self.profiles = previous_profiles
            self.profile_name.set(previous_active_name)
            self._refresh_profile_choices()
            if deleting_active and not self._save_settings():
                # The snapshot check protects edits made by other windows during this operation.
                self._set_status(
                    "Không thể hoàn tất xóa hồ sơ hoặc khôi phục cài đặt. Hãy mở lại ứng dụng để nạp dữ liệu mới nhất."
                )
            return False
        if deleting_active:
            self._apply_profile_data(replacement_name, replacement)
            self._set_status(
                "Đã xóa hồ sơ {name}; đã nạp {replacement}", name=name, replacement=replacement_name
            )
        self._refresh_profile_choices()
        return True

    def _current_hotkey_specs(self):
        return {
            HOTKEY_TOGGLE: (
                self._canonical_text(self.toggle_modifier.get()),
                self.toggle_key.get(),
            ),
            HOTKEY_STOP: (self._canonical_text(self.stop_modifier.get()), self.stop_key.get()),
        }

    def _set_hotkey_vars(self, specs):
        self.toggle_modifier.set(self._tr(specs[HOTKEY_TOGGLE][0]))
        self.toggle_key.set(specs[HOTKEY_TOGGLE][1])
        self.stop_modifier.set(self._tr(specs[HOTKEY_STOP][0]))
        self.stop_key.set(specs[HOTKEY_STOP][1])

    @staticmethod
    def _format_hotkey(spec):
        modifier, key = spec
        return f"{modifier}+{key}" if modifier != "Không" else key

    def _register_hotkey_specs(self, specs):
        registered = []
        for hotkey_id, (modifier, key) in specs.items():
            modifiers = HOTKEY_MODIFIERS[modifier] | MOD_NOREPEAT
            if user32.RegisterHotKey(None, hotkey_id, modifiers, HOTKEY_KEYS[key]):
                registered.append(hotkey_id)
                continue

            error_code = ctypes.get_last_error()
            for registered_id in registered:
                user32.UnregisterHotKey(None, registered_id)
            return [], (hotkey_id, error_code)
        return registered, None

    def _hotkey_worker(self, initial_specs):
        registered = []
        aliases = set()
        alias_generation = 0
        current_specs = initial_specs.copy()
        try:
            registered, failure = self._register_hotkey_specs(initial_specs)
            if failure:
                self.hotkey_events.put(("registration_error", failure, initial_specs))
            else:
                current_specs = initial_specs.copy()
                self.hotkey_events.put(("registered", registered.copy()))

            message = MSG()
            while not self.hotkey_stop_event.is_set():
                while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
                    if message.message == WM_HOTKEY:
                        hotkey_id = int(message.wParam)
                        if hotkey_id in aliases:
                            self.hotkey_events.put(
                                (
                                    "stop_alias",
                                    alias_generation,
                                    hotkey_id - HOTKEY_STOP_ALIAS,
                                    int(message.time),
                                )
                            )
                        elif hotkey_id in (HOTKEY_TOGGLE, HOTKEY_STOP):
                            self.hotkey_events.put(("hotkey", hotkey_id))

                try:
                    command, requested_specs = self.hotkey_commands.get_nowait()
                except queue.Empty:
                    self.hotkey_stop_event.wait(0.01)
                    continue

                if command == "stop_aliases":
                    alias_generation, masks, stop_vk, result, ready = requested_specs
                    for hotkey_id in aliases:
                        user32.UnregisterHotKey(None, hotkey_id)
                    aliases.clear()
                    try:
                        for mask in sorted(masks):
                            hotkey_id = HOTKEY_STOP_ALIAS + mask
                            if not user32.RegisterHotKey(
                                None, hotkey_id, mask | MOD_NOREPEAT, stop_vk
                            ):
                                break
                            aliases.add(hotkey_id)
                        if len(aliases) == len(masks):
                            result.append(True)
                        else:
                            for hotkey_id in aliases:
                                user32.UnregisterHotKey(None, hotkey_id)
                            aliases.clear()
                    finally:
                        if ready is not None:
                            ready.set()
                    continue
                if command != "apply":
                    continue

                previous_specs = current_specs.copy()
                for hotkey_id in registered:
                    user32.UnregisterHotKey(None, hotkey_id)
                registered = []

                registered, failure = self._register_hotkey_specs(requested_specs)
                if failure:
                    if previous_specs:
                        registered, restore_failure = self._register_hotkey_specs(previous_specs)
                    else:
                        restore_failure = None
                    current_specs = previous_specs
                    self.hotkey_events.put(
                        (
                            "apply_failed",
                            failure,
                            requested_specs,
                            previous_specs,
                            restore_failure,
                            registered.copy(),
                        )
                    )
                else:
                    current_specs = requested_specs.copy()
                    self.hotkey_events.put(("applied", current_specs, registered.copy()))
        except OSError:
            # Windows input services can become unavailable. The UI must fail closed.
            pass
        finally:
            if not self.hotkey_stop_event.is_set():
                self.hotkey_worker_failed.set()
                self.hotkey_events.put(("worker_lost",))
            for hotkey_id in (*registered, *aliases):
                user32.UnregisterHotKey(None, hotkey_id)

    def _set_registration_error(self, hotkey_id, error_code, specs=None):
        active_specs = specs if specs is not None else self.hotkey_specs
        label = self._format_hotkey(active_specs[hotkey_id])
        if error_code == 1409:
            self._set_status(
                "Không đăng ký được {hotkey}: tổ hợp này đang được ứng dụng khác sử dụng.",
                hotkey=label,
            )
        else:
            self._set_status(
                "Không đăng ký được {hotkey}: Windows báo lỗi {code}.",
                hotkey=label,
                code=error_code,
            )

    def _stop_hotkey_ready(self):
        return (
            HOTKEY_STOP in self.registered_hotkeys
            and not self.hotkey_apply_pending
            and not self.hotkey_worker_failed.is_set()
        )

    def _sync_hotkey_controls(self):
        self.toggle_button.configure(
            state=tk.NORMAL if self.running or self._stop_hotkey_ready() else tk.DISABLED
        )
        change_state = tk.NORMAL if self._can_change_hotkeys() else tk.DISABLED
        self.apply_hotkeys_button.configure(state=change_state)
        self.reset_button.configure(state=change_state)

    def _can_change_hotkeys(self):
        return not (self.running or self.hotkey_apply_pending or self.hotkey_worker_failed.is_set())

    def _sync_hotkey_registration(self, registered):
        self.registered_hotkeys = registered
        if self.hotkey_worker_failed.is_set():
            self.hotkey_notice = "Bộ xử lý phím tắt đã dừng. Hãy mở lại ứng dụng."
        elif HOTKEY_STOP not in registered:
            self.hotkey_notice = (
                "Chưa thể bắt đầu: hãy chọn và áp dụng phím Dừng ngay trong Cài đặt."
            )
        else:
            self.hotkey_notice = None
        if self.running and not self._stop_hotkey_ready():
            self.stop()
        self._sync_hotkey_controls()

    def _update_hotkey_labels(self):
        toggle_text = "DỪNG" if self.running else "BẮT ĐẦU"
        self.toggle_button.configure(text=self._tr(toggle_text))
        self.stop_button.configure(text=self._tr("DỪNG NGAY"))
        self._sync_hotkey_controls()
        self._layout_main_actions()

    def apply_hotkeys(self):
        if self.running:
            self._set_status("Hãy dừng trước khi đổi phím tắt.")
            return False
        if not self._can_change_hotkeys():
            return False
        requested_specs = self._current_hotkey_specs()
        if len(set(requested_specs.values())) != len(requested_specs):
            self._showerror(
                "Phím tắt bị trùng",
                "Hai hành động cần dùng các tổ hợp phím khác nhau.",
                parent=self.root,
            )
            return False

        self.hotkey_apply_pending = True
        self._sync_hotkey_controls()
        self._set_status("Đang áp dụng phím tắt...")
        self.hotkey_commands.put(("apply", requested_specs.copy()))
        return True

    def _stop_aliases_for(self, enabled_slots):
        base = HOTKEY_MODIFIERS[self.hotkey_specs[HOTKEY_STOP][0]]
        masks = {base}
        for slot in enabled_slots:
            key = self._canonical_text(self.skill_keys[slot].get())
            modifier = MODIFIER_BY_VK.get(KEY_BINDINGS.get(key, (None, None))[1], 0)
            if modifier:
                masks |= {mask | modifier for mask in masks}
        return masks - {base}

    def _reserve_stop_aliases(self, masks):
        if not masks:
            return True
        stop_key = self.hotkey_specs[HOTKEY_STOP][1]
        toggle_modifier, toggle_key = self.hotkey_specs[HOTKEY_TOGGLE]
        if stop_key == toggle_key and HOTKEY_MODIFIERS[toggle_modifier] in masks:
            return False
        stop_vk = HOTKEY_KEYS[stop_key]
        ready = threading.Event()
        result = []
        self._stop_alias_generation += 1
        self.hotkey_commands.put(
            ("stop_aliases", (self._stop_alias_generation, masks, stop_vk, result, ready))
        )
        # The native worker owns RegisterHotKey and pumps messages every 10 ms.
        # Bound preflight and refuse to emit any input unless all variants succeed.
        if not ready.wait(0.2) or not result:
            self.hotkey_commands.put(("stop_aliases", (0, (), 0, [], None)))
            return False
        self._stop_alias_masks = frozenset(masks)
        self._stop_alias_epochs.clear()
        self._note_stop_alias_ownership()
        return True

    def _clear_stop_aliases(self):
        if self._stop_alias_masks:
            self._stop_alias_masks = frozenset()
            self._stop_alias_epochs.clear()
            self.hotkey_commands.put(("stop_aliases", (0, (), 0, [], None)))

    def _note_stop_alias_ownership(self, imminent_key=None):
        if not self._stop_alias_masks:
            return
        owned = 0
        for key in set(self.held_skill_keys.values()) | set(self.pending_release_keys.values()):
            owned |= MODIFIER_BY_VK.get(KEY_BINDINGS[key][1], 0)
        if imminent_key is not None:
            owned |= MODIFIER_BY_VK.get(KEY_BINDINGS.get(imminent_key, (None, None))[1], 0)
        if not self._stop_alias_epochs or self._stop_alias_epochs[-1][1] != owned:
            self._stop_alias_epochs.append((int(kernel32.GetTickCount()), owned))

    def _stop_alias_matches(self, mask, time_ms):
        if not self.running or mask not in self._stop_alias_masks:
            return False
        required = HOTKEY_MODIFIERS[self.hotkey_specs[HOTKEY_STOP][0]]
        extra = mask & ~required
        # MSG.time and GetTickCount use the same 32-bit millisecond clock.
        # A queued edge can be valid even if Tk wakes after a Tap released its key.
        # Win32 reports modifier groups, not which physical side generated them.
        if not extra:
            return False
        for started, owned in reversed(self._stop_alias_epochs):
            age = (time_ms - started) & 0xFFFFFFFF
            if age >= 0x80000000:
                continue
            if extra & owned == extra:
                return True
            if age:
                return False
            # A key-up and WM_HOTKEY can share one coarse clock tick. Check the
            # ownership state just before all transitions on that tick as well.
        return False

    def _poll_hotkeys(self):
        events = []
        while True:
            try:
                events.append(self.hotkey_events.get_nowait())
            except queue.Empty:
                break

        emergency = any(
            (event[0] == "hotkey" and event[1] == HOTKEY_STOP)
            or (
                event[0] == "stop_alias"
                and event[1] == self._stop_alias_generation
                and self._stop_alias_matches(*event[2:])
            )
            for event in events
        )
        if emergency:
            self.stop()

        for event in events:
            event_type = event[0]
            if event_type == "hotkey" and event[1] == HOTKEY_TOGGLE:
                if not emergency:
                    self.toggle()

            elif event_type == "registered":
                self._sync_hotkey_registration(event[1])
                labels = ", ".join(
                    self._format_hotkey(self.hotkey_specs[hotkey_id])
                    for hotkey_id in self.registered_hotkeys
                )
                self._set_status("Đã đăng ký phím tắt: {labels}", labels=labels)

            elif event_type == "registration_error":
                self._sync_hotkey_registration([])
                failure, specs = event[1], event[2]
                self._set_registration_error(*failure, specs)

            elif event_type == "worker_lost":
                self.hotkey_apply_pending = False
                self._sync_hotkey_registration([])
                self._set_status("")

            elif event_type == "applied":
                self.hotkey_specs = event[1]
                self.hotkey_apply_pending = False
                self._sync_hotkey_registration(event[2])
                self._update_hotkey_labels()
                previous_status = self._status_source
                # Modal feedback here would block the poll that handles Emergency Stop.
                if self._save_settings():
                    self._set_status("Phím tắt mới đã được áp dụng và lưu.")
                elif self._status_source != previous_status:
                    text, values = self._status_source
                    self._set_status(
                        "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau.\n{detail}",
                        detail=self._tr(text, **values),
                    )
                else:
                    self._set_status(
                        "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau."
                    )

            elif event_type == "apply_failed":
                failure, requested_specs, previous_specs, restore_failure, registered = event[1:]
                self.hotkey_specs = previous_specs
                self.hotkey_apply_pending = False
                self._sync_hotkey_registration(registered)
                self._set_hotkey_vars(previous_specs)
                self._update_hotkey_labels()
                self._save_settings()
                if restore_failure:
                    self._set_registration_error(*restore_failure, previous_specs)
                else:
                    self._set_registration_error(*failure, requested_specs)

        self.root.after(HOTKEY_POLL_MS, self._poll_hotkeys)

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def _set_run_configuration_locked(self, locked):
        self._sync_hotkey_controls()
        for control, enabled_state in self.run_configuration_controls:
            control.configure(state=tk.DISABLED if locked else enabled_state)

    def _show_field_error(self, control, title, message, slot=None):
        self._showerror(title, message, parent=self.root)
        if self.closing or self.running or not control.winfo_exists():
            return
        page = control
        while page is not None and str(page) not in self.workspace_pages:
            page = getattr(page, "master", None)
        if page is not None:
            self.workspace.select(page)
            self._sync_workspace()
            self.root.update_idletasks()
        if slot is not None:
            self._reveal_skill_row(slot)
        control.focus_set()
        if isinstance(control, ttk.Entry) and not isinstance(control, ttk.Combobox):
            control.selection_range(0, tk.END)

    def _validate_skill_selection(self, enabled_slots):
        if not enabled_slots:
            self._show_field_error(
                self.skill_row_controls[0][0],
                "Chưa chọn kỹ năng",
                "Hãy bật ít nhất một ô kỹ năng.",
                slot=0,
            )
            return False
        seen = set()
        for index in enabled_slots:
            key = self._canonical_text(self.skill_keys[index].get())
            if key in seen:
                self._show_field_error(
                    self.skill_key_combos[index],
                    "Phím bị trùng",
                    "Mỗi ô kỹ năng cần dùng một phím khác nhau.",
                    slot=index,
                )
                return False
            seen.add(key)
        return True

    def _read_cooldown(self, index):
        value = self._parse_cooldown(self.cooldowns[index].get())
        if value is not None:
            return value
        self._show_field_error(
            self.cooldown_entries[index],
            "Hồi chiêu chưa hợp lệ",
            self._tr("Ô {slot}: nhập hồi chiêu từ 0 đến 3600 giây.", slot=index + 1),
            slot=index,
        )
        return None

    def auto_configure(self):
        enabled_slots = [index for index in range(len(self.enabled)) if self.enabled[index].get()]
        if not self._validate_skill_selection(enabled_slots):
            return False

        try:
            key_gap_ms = int(self.key_gap.get())
        except ValueError:
            key_gap_ms = 0
        if not 20 <= key_gap_ms <= 1000:
            self._show_field_error(
                self.key_gap_entry,
                "Khoảng nghỉ chưa hợp lệ",
                "Khoảng cách giữa các phím phải là số nguyên từ 20 đến 1000 ms.",
            )
            return False
        cooldowns = []
        for index in enabled_slots:
            value = self._read_cooldown(index)
            if value is None:
                return False
            cooldowns.append(value)

        service_ms = KEY_PRESS_HOLD_SECONDS * 1000 + key_gap_ms
        capacity_per_second = 1000 / service_ms
        fixed_load = sum(1 / cooldown for cooldown in cooldowns if cooldown > 0)
        default_slots = sum(cooldown == 0 for cooldown in cooldowns)
        remaining_capacity = capacity_per_second - fixed_load
        if remaining_capacity <= 0:
            self._showerror(
                "Lịch vượt tốc độ gửi",
                self._tr(
                    "Cooldown đã nhập cần {load:.2f} phím/giây, trong khi tốc độ gửi ước tính là {capacity:.2f} phím/giây. Hãy tăng cooldown, giảm số ô bật hoặc giảm khoảng nghỉ.",
                    load=fixed_load,
                    capacity=capacity_per_second,
                ),
                parent=self.root,
            )
            return False

        if default_slots:
            required_ms = (default_slots / remaining_capacity) * 1000 * AUTO_SAFETY_FACTOR
            suggested_interval = (
                math.ceil(required_ms / AUTO_INTERVAL_ROUNDING_MS) * AUTO_INTERVAL_ROUNDING_MS
            )
            if suggested_interval > 10000:
                self._showerror(
                    "Không thể tự tính nhịp",
                    "Nhịp phù hợp vượt giới hạn 10000 ms. Hãy giảm số kỹ năng bật hoặc thay đổi cooldown.",
                    parent=self.root,
                )
                return False
            self.interval.set(str(max(100, suggested_interval)))
            summary_template = "Đã đặt nhịp mặc định {interval} ms cho {count} kỹ năng không đặt cooldown. Khoảng nghỉ giữa phím giữ ở {gap} ms."
            summary_values = {
                "interval": self.interval.get(),
                "count": default_slots,
                "gap": key_gap_ms,
            }
        else:
            try:
                current_interval = int(self.interval.get())
            except ValueError:
                current_interval = 500
            self.interval.set(str(min(10000, max(100, current_interval))))
            summary_template = "Các kỹ năng đều có cooldown riêng; nhịp mặc định không ảnh hưởng. Tải ước tính {load:.2f}/{capacity:.2f} phím/giây."
            summary_values = {"load": fixed_load, "capacity": capacity_per_second}

        if not self._save_settings():
            return False
        self._set_status(summary_template, **summary_values)
        self._showinfo("Cấu hình tự động", self.status.get(), parent=self.root)
        return True

    def _can_reset_defaults(self):
        if self.hotkey_worker_failed.is_set():
            self._set_status("Hãy mở lại ứng dụng trước khi đặt lại mặc định.")
            return False
        if self.hotkey_apply_pending:
            self._set_status("Hãy chờ áp dụng phím tắt xong rồi thử đặt lại.")
            return False
        return not self.running

    def reset_defaults(self):
        if not self._can_reset_defaults():
            return False
        if not self._askyesno(
            "Đặt lại mặc định",
            "Đưa profile hiện tại và phím tắt toàn cục về mặc định?\n\n"
            "Thao tác này sẽ thay thế các thiết lập hiện tại.",
            parent=self.root,
        ):
            return False

        profile_name = self.active_profile_name
        current_profile = self._profile_from_current()
        saved_profile = self.profiles.get(profile_name)
        default_profile = self._profile_from_settings({})
        previous_hotkeys = self.hotkey_specs.copy()
        default_hotkeys = {
            HOTKEY_TOGGLE: ("Ctrl+Alt", "F6"),
            HOTKEY_STOP: ("Ctrl+Alt", "F7"),
        }

        # The dialog runs Tk events; the worker may no longer accept the change.
        if not self._can_reset_defaults():
            return False
        self.profiles[profile_name] = default_profile
        self._apply_profile_data(profile_name, default_profile)
        self._set_hotkey_vars(default_hotkeys)
        profiles_saved = self._save_profiles()
        if not profiles_saved or not self._save_settings():
            if saved_profile is None:
                self.profiles.pop(profile_name, None)
            else:
                self.profiles[profile_name] = saved_profile
            self._apply_profile_data(profile_name, current_profile)
            self._set_hotkey_vars(previous_hotkeys)
            self._refresh_profile_choices()
            if profiles_saved and self._save_profiles():
                self._save_settings()
            return False

        return self.apply_hotkeys()

    def _render_game_choice(self):
        self.game_choice.set(
            Path(self.game_path).name if self.game_path else self._tr("Chưa chọn game")
        )

    def _choose_game(self):
        if self.running or self.stopping or self.closing or self.choosing_game:
            return
        self.choosing_game = True
        try:
            chosen = self._pick_game_path()
        finally:
            self.choosing_game = False
        if not chosen or self.closing:
            return
        target = normalize_game_path(chosen)
        if not target or not Path(target).is_file():
            self._showerror("Game không hợp lệ", "Hãy chọn tệp EXE của game.", parent=self.root)
            return
        previous = self.game_path
        self.game_path = target
        if not self._save_settings():
            self.game_path = previous
            self._showerror(
                "Không lưu được game", "Game đã chọn không đổi. Hãy thử lại.", parent=self.root
            )
            return
        self._render_game_choice()

    def _pick_game_path(self):
        opener = self.root.focus_get()
        dialog = tk.Toplevel(self.root)
        dialog.configure(bg=Rhea.CARD)
        dialog.title(self._tr("Chọn game"))
        dialog.transient(self.root)
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)
        result = ""
        candidates = []
        rows = {}
        query = tk.StringVar(master=dialog)
        title_detail = tk.StringVar(master=dialog)
        path_detail = tk.StringVar(master=dialog)
        search_frame = ttk.Frame(dialog, style="Picker.TFrame", padding=(12, 12, 12, 0))
        search_frame.grid(row=0, column=0, sticky="ew")
        ttk.Label(search_frame, text=self._tr("Tìm"), style="Picker.TLabel").pack(
            side="left", padx=(0, 8)
        )
        search = ttk.Entry(search_frame, textvariable=query, style="Picker.TEntry")
        search.pack(side="left", fill="x", expand=True)
        table_frame = ttk.Frame(dialog, style="Picker.TFrame", padding=(12, 8, 12, 0))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        table = ttk.Treeview(
            table_frame,
            columns=("window", "exe"),
            show="headings",
            selectmode="browse",
            style="Picker.Treeview",
        )
        table.heading("window", text=self._tr("Cửa sổ đang mở"))
        table.heading("exe", text="EXE")
        table.column("window", width=250, minwidth=130)
        table.column("exe", width=145, minwidth=90)
        table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        table.configure(yscrollcommand=scroll.set)
        empty_text = ttk.Label(table_frame, style="Picker.TLabel", anchor="center")
        notice = ttk.Label(dialog, style="Picker.TLabel", wraplength=400)
        notice.grid(row=2, column=0, sticky="ew", padx=12, pady=(6, 0))
        notice.grid_remove()
        details = ttk.Frame(dialog, style="Picker.TFrame", padding=(12, 6, 12, 0))
        details.grid(row=3, column=0, sticky="ew")
        details.grid_remove()
        for variable in (title_detail, path_detail):
            ttk.Entry(
                details,
                textvariable=variable,
                state="readonly",
                style="Picker.TEntry",
            ).pack(fill="x", pady=(0, 3))
        row_font = tkfont.Font(root=dialog, font=Rhea.CONTROL_FONT)
        actions = ttk.Frame(dialog, style="Picker.TFrame", padding=(12, 8, 12, 12))
        actions.grid(row=4, column=0, sticky="ew")

        def selection_changed(_event=None):
            selected = table.selection()
            row = rows.get(selected[0]) if selected else None
            accept.state(["!disabled"] if row else ["disabled"])
            if row:
                basename = Path(row.path).name
                matching_paths = {
                    item.path
                    for item in candidates
                    if Path(item.path).name.casefold() == basename.casefold()
                }
                clipped = any(
                    row_font.measure(text) + 12 > table.column(column, "width")
                    for column, text in (("window", row.title), ("exe", basename))
                )
                if clipped or len(matching_paths) > 1:
                    title_detail.set(row.title)
                    path_detail.set(row.path)
                    details.grid()
                    return
            details.grid_remove()

        def render_rows(*_args):
            previous = rows.get(table.selection()[0]) if table.selection() else None
            terms = query.get().casefold().split()
            for key in table.get_children():
                table.delete(key)
            rows.clear()
            for candidate in candidates:
                name = Path(candidate.path).name
                searchable = f"{candidate.title} {name}".casefold()
                if not all(term in searchable for term in terms):
                    continue
                key = table.insert("", "end", values=(candidate.title, name))
                rows[key] = candidate
                if previous and (candidate.handle, candidate.pid, candidate.path) == (
                    previous.handle,
                    previous.pid,
                    previous.path,
                ):
                    table.selection_set(key)
                    table.focus(key)
                    table.see(key)
            empty = (
                "Không tìm thấy cửa sổ phù hợp."
                if candidates and terms
                else "Không có cửa sổ phù hợp."
            )
            notice.grid_remove()
            if rows:
                empty_text.place_forget()
            else:
                empty_text.configure(text=self._tr(empty))
                empty_text.place(relx=0.5, rely=0.5, anchor="center")
            selection_changed()

        def refresh():
            candidates[:] = list_game_windows()
            render_rows()

        def select_first(_event):
            keys = table.get_children()
            if keys:
                key = keys[0]
                table.selection_set(key)
                table.focus(key)
                table.see(key)
                table.focus_set()
            return "break"

        def finish(path):
            nonlocal result
            result = path
            dialog.destroy()

        def choose(_event=None):
            selected = table.selection()
            row = rows.get(selected[0]) if selected else None
            if row is not None:
                path = resolve_game_window(row)
                if path:
                    finish(path)
                else:
                    refresh()
                    notice.configure(text=self._tr("Cửa sổ đã thay đổi. Hãy chọn lại."))
                    notice.grid()
            return "break"

        def browse():
            path = filedialog.askopenfilename(
                title=self._tr("Chọn tệp EXE của game"),
                filetypes=[(self._tr("Tệp thực thi"), "*.exe")],
                parent=dialog,
            )
            if path:
                finish(path)
            else:
                dialog.grab_set()
                browse_button.focus_set()

        def choose_unique(_event):
            keys = table.get_children()
            if len(keys) == 1:
                table.selection_set(keys[0])
                return choose()
            return "break"

        def double_click(event):
            if table.identify_row(event.y) in table.selection():
                return choose()
            return None

        secondary = ttk.Frame(actions, style="Picker.TFrame")
        primary = ttk.Frame(actions, style="Picker.TFrame")
        ttk.Button(
            secondary, text=self._tr("Làm mới"), command=refresh, style="Picker.TButton"
        ).pack(side="left", fill="y", padx=(0, 6))
        browse_button = ttk.Button(
            secondary, text=self._tr("Chọn tệp EXE"), command=browse, style="Picker.TButton"
        )
        browse_button.pack(side="left", fill="y")
        ttk.Button(
            primary, text=self._tr("Hủy"), command=dialog.destroy, style="Picker.TButton"
        ).pack(side="left", fill="y", padx=(0, 6))
        accept = ttk.Button(
            primary, text=self._tr("Chọn"), command=choose, style="Picker.Primary.TButton"
        )
        accept.pack(side="left", fill="y")

        def invoke_button(event):
            event.widget.invoke()
            return "break"

        for group in (secondary, primary):
            for button in group.winfo_children():
                for key in ("<Return>", "<KP_Enter>"):
                    button.bind(key, invoke_button)

        stacked = None

        def layout_actions(width):
            nonlocal stacked
            next_stacked = width < secondary.winfo_reqwidth() + primary.winfo_reqwidth() + 32
            if next_stacked == stacked:
                return
            stacked = next_stacked
            if stacked:
                secondary.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
                primary.grid(row=1, column=0, columnspan=2, sticky="e")
            else:
                secondary.grid(row=0, column=0, columnspan=1, sticky="nw", pady=0)
                primary.grid(row=0, column=1, columnspan=1, sticky="ne")

        actions.columnconfigure(1, weight=1)
        actions.bind("<Configure>", lambda event: layout_actions(event.width))
        query.trace_add("write", render_rows)
        search.bind("<Down>", select_first)
        search.bind("<Return>", choose_unique)
        search.bind("<KP_Enter>", choose_unique)
        table.bind("<<TreeviewSelect>>", selection_changed)
        table.bind("<Return>", choose)
        table.bind("<KP_Enter>", choose)
        table.bind("<Configure>", selection_changed)
        table.bind(
            "<ButtonRelease-1>", lambda _event: dialog.after_idle(selection_changed), add="+"
        )
        table.bind("<Double-Button-1>", double_click)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        refresh()
        saved_path = getattr(self, "game_path", "")
        for key, candidate in rows.items():
            if candidate.path == saved_path:
                table.selection_set(key)
                table.focus(key)
                table.see(key)
                selection_changed()
                break
        dialog.update_idletasks()
        parent = self.root
        left, top, right, bottom = _dialog_work_area(parent)
        # Keep the title bar and borders inside the monitor's usable bounds.
        edge = max(8, parent.winfo_rootx() - parent.winfo_x())
        title = max(32, parent.winfo_rooty() - parent.winfo_y())
        usable = (left, top, max(left + 1, right - 2 * edge), max(top + 1, bottom - title - edge))
        min_width = max(460, max(secondary.winfo_reqwidth(), primary.winfo_reqwidth()) + 24)
        width, height, x, y = _fit_dialog_geometry(
            (parent.winfo_x(), parent.winfo_y(), parent.winfo_width(), parent.winfo_height()),
            usable,
            (max(520, min_width), 360),
        )
        layout_actions(width - 24)
        dialog.minsize(min(min_width, width), min(310, height))
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.wait_visibility()
        dialog.grab_set()
        search.focus_set()
        self.root.wait_window(dialog)
        if opener is not None and opener.winfo_exists():
            opener.focus_set()
        return result

    def _is_target_foreground(self, foreground_path):
        return bool(self.game_path and normalize_game_path(foreground_path) == self.game_path)

    def start(self):
        if self.stopping or self.closing or self.choosing_game or self._modal_depth:
            return
        if not self._stop_hotkey_ready():
            if self.hotkey_notice is None:
                self._set_status("Đang chờ Windows xác nhận phím Dừng ngay.")
            return
        if not self.game_path:
            self._showerror(
                "Chưa chọn game", "Hãy chọn cửa sổ hoặc tệp EXE của game.", parent=self.root
            )
            return
        if not Path(self.game_path).is_file():
            self._showerror(
                "Không tìm thấy game",
                "Tệp game không còn ở vị trí đã chọn. Hãy chọn lại game.",
                parent=self.root,
            )
            return
        if (self.held_skill_keys or self.pending_release_keys) and not self._release_held_skills():
            return
        if self.release_after_id is not None:
            self.root.after_cancel(self.release_after_id)
            self.release_after_id = None
            self._set_status("Đã dừng · Chờ bạn bắt đầu")

        try:
            interval_ms = int(self.interval.get())
        except ValueError:
            interval_ms = 0
        if not 100 <= interval_ms <= 10000:
            self._show_field_error(
                self.interval_entry,
                "Giá trị chưa hợp lệ",
                "Khoảng cách phải là số nguyên từ 100 đến 10000 ms.",
            )
            return
        try:
            key_gap_ms = int(self.key_gap.get())
        except ValueError:
            key_gap_ms = 0
        if not 20 <= key_gap_ms <= 1000:
            self._show_field_error(
                self.key_gap_entry,
                "Giá trị chưa hợp lệ",
                "Khoảng cách giữa các phím phải là số nguyên từ 20 đến 1000 ms.",
            )
            return

        enabled_slots = [index for index in range(len(self.enabled)) if self.enabled[index].get()]
        if not self._validate_skill_selection(enabled_slots):
            return

        stop_key = self.hotkey_specs[HOTKEY_STOP][1]
        cooldown_values = [0.0 for _ in self.enabled]
        for index in enabled_slots:
            if self._canonical_text(self.skill_keys[index].get()) == stop_key:
                self._show_field_error(
                    self.skill_key_combos[index],
                    "Phím này dành cho Dừng ngay",
                    "Chọn phím kỹ năng khác hoặc đổi phím Dừng ngay trong Cài đặt.",
                    slot=index,
                )
                return
            cooldown = self._read_cooldown(index)
            if cooldown is None:
                return
            cooldown_values[index] = cooldown

        if not self._reserve_stop_aliases(self._stop_aliases_for(enabled_slots)):
            self._set_status(
                "Chưa thể bắt đầu: không đăng ký được phím Dừng ngay khi giữ phím bổ trợ. "
                "Hãy đổi phím Dừng ngay hoặc bỏ phím bổ trợ khỏi ô kỹ năng."
            )
            return

        # Pause/resume keeps deadlines, but a replacement skill must not inherit one.
        for index in enabled_slots:
            config = (
                self._canonical_text(self.skill_keys[index].get()),
                self._canonical_text(self.skill_modes[index].get()),
                cooldown_values[index] or interval_ms / 1000,
            )
            if config != self.cooldown_configs[index]:
                self.skill_next_press_at[index] = 0.0
            self.cooldown_configs[index] = config

        self.running = True
        self._set_run_configuration_locked(True)
        self.interval_ms = interval_ms
        self.key_gap_ms = key_gap_ms
        self.cooldown_values = cooldown_values
        self.pending_skill_slots.clear()
        self.dispatch_batch_slots.clear()
        self.dispatch_batch_total = 0
        self.dispatch_batch_sent = 0
        self.toggle_button.configure(
            text=self._tr("DỪNG"),
            bg=Rhea.SUCCESS,
            activebackground=Rhea.SUCCESS_BRIGHT,
        )
        self._set_runtime_state("waiting")
        self._set_status("Đang chờ cửa sổ game đã chọn")
        self._save_settings()
        self._tick()

    def stop(self):
        if self.stopping:
            return
        # The warning dialog can process hotkeys and window events before returning.
        self.stopping = True
        try:
            self.running = False
            self._clear_stop_aliases()
            if self.release_after_id is not None:
                self.root.after_cancel(self.release_after_id)
                self.release_after_id = None
            if self.after_id is not None:
                self.root.after_cancel(self.after_id)
                self.after_id = None
            if self.dispatch_after_id is not None:
                self.root.after_cancel(self.dispatch_after_id)
                self.dispatch_after_id = None
            self._set_run_configuration_locked(False)
            self.pending_skill_slots.clear()
            self.dispatch_batch_slots.clear()
            self.dispatch_batch_total = 0
            self.dispatch_batch_sent = 0
            self.toggle_button.configure(
                text=self._tr("BẮT ĐẦU"),
                bg=Rhea.PRIMARY,
                activebackground=Rhea.PRIMARY_HOVER,
            )
            self._release_held_skills(retry_while_stopped=True)
        finally:
            self.stopping = False

    def _release_held_skills(self, show_errors=True, retry_while_stopped=False):
        release_errors = []
        unreleased_skills = {}
        skills_to_release = self.pending_release_keys | self.held_skill_keys
        for slot, key in tuple(skills_to_release.items()):
            try:
                release_key(key)
            except (OSError, ValueError) as error:
                release_errors.append(str(error))
                unreleased_skills[slot] = key
            else:
                if slot < len(self.skill_next_press_at):
                    self.skill_next_press_at[slot] = 0.0
        self.held_skill_keys.clear()
        self.pending_release_keys = unreleased_skills
        self._note_stop_alias_ownership()
        if unreleased_skills:
            self._set_runtime_state("releasing")
        elif not self.running:
            self._set_runtime_state("stopped")
        if retry_while_stopped:
            if unreleased_skills:
                self._set_status("Đang thử nhả phím/nút chưa xác nhận")
                self.release_after_id = self.root.after(250, self._retry_stopped_releases)
            else:
                self._set_status("Đã dừng · Chờ bạn bắt đầu")
        if release_errors and show_errors:
            self._showerror(
                "Không nhả được phím giữ",
                "Một hoặc nhiều phím/nút chuột không được xác nhận đã nhả. Hãy kiểm tra đầu vào game.\n"
                + "\n".join(release_errors),
                parent=self.root,
            )
        return not self.pending_release_keys

    def _retry_pending_releases(self):
        for slot, key in tuple(self.pending_release_keys.items()):
            try:
                release_key(key)
            except (OSError, ValueError):
                continue
            self.pending_release_keys.pop(slot, None)
            self._note_stop_alias_ownership()
            if slot < len(self.skill_next_press_at):
                self.skill_next_press_at[slot] = 0.0
        return not self.pending_release_keys

    def _retry_stopped_releases(self):
        self.release_after_id = None
        if self.running:
            return
        if self._retry_pending_releases():
            self._set_runtime_state("stopped")
            self._set_status("Đã dừng · Chờ bạn bắt đầu")
        else:
            self.release_after_id = self.root.after(250, self._retry_stopped_releases)

    def _tick(self):
        self.after_id = None
        if not self.running:
            return
        if self.pending_release_keys and not self._retry_pending_releases():
            self._set_runtime_state("releasing")
            self._set_status("Đang thử nhả phím/nút chưa xác nhận")
            self.after_id = self.root.after(250, self._tick)
            return

        foreground_path = foreground_process_path()
        if self._is_target_foreground(foreground_path):
            enabled_slots = [
                index for index in range(len(self.enabled)) if self.enabled[index].get()
            ]
            if not enabled_slots:
                self.stop()
                return
            self._set_runtime_state("running")
            now = time.monotonic()
            if not self.dispatch_batch_slots:
                self.dispatch_batch_total = 0
                self.dispatch_batch_sent = 0
            for slot in enabled_slots:
                if (
                    slot in self.held_skill_keys
                    or slot in self.dispatch_batch_slots
                    or self.skill_next_press_at[slot] > now
                ):
                    continue
                self.pending_skill_slots.append(slot)
                self.dispatch_batch_slots.add(slot)
                self.dispatch_batch_total += 1

            if self.pending_skill_slots and self.dispatch_after_id is None:
                self._dispatch_next_skill()
                if not self.running:
                    return
                if self.pending_release_keys:
                    self.after_id = self.root.after(250, self._tick)
                    return

            now = time.monotonic()
            active_slots = [slot for slot in enabled_slots if slot not in self.held_skill_keys]
            waiting_slots = [slot for slot in active_slots if slot not in self.dispatch_batch_slots]
            if waiting_slots:
                remaining = min(self.skill_next_press_at[slot] - now for slot in waiting_slots)
                delay_ms = max(1, math.ceil(max(self._key_gap_remaining(now), remaining) * 1000))
            else:
                delay_ms = self.interval_ms
            if (
                active_slots
                and not self.pending_skill_slots
                and self._status_source[0] != MOUSE_TARGET_STATUS
                and not any(self.skill_next_press_at[slot] <= now for slot in active_slots)
            ):
                remaining = min(self.skill_next_press_at[slot] - now for slot in active_slots)
                self._set_status(
                    "Đang chạy · Tất cả kỹ năng đang hồi ({remaining:.1f}s)", remaining=remaining
                )
            if self.held_skill_keys:
                delay_ms = min(delay_ms, 100)
        else:
            if self.dispatch_after_id is not None:
                self.root.after_cancel(self.dispatch_after_id)
                self.dispatch_after_id = None
            self._reset_dispatch_batch()
            self._set_runtime_state("waiting")
            released = not self.held_skill_keys or self._release_held_skills(show_errors=False)
            if not released:
                self._set_status("Đang thử nhả phím/nút chưa xác nhận")
            elif foreground_path:
                foreground_name = Path(foreground_path).name
                self._set_status(
                    "Đang chờ game · Cửa sổ hiện tại: {window}", window=foreground_name
                )
            else:
                self._set_status("Đang chờ game · Không đọc được cửa sổ hiện tại")
            delay_ms = min(self.interval_ms, 250)

        self.after_id = self.root.after(delay_ms, self._tick)

    def _dispatch_next_skill(self):
        self.dispatch_after_id = None
        if not self.running:
            return
        if self.hotkey_worker_failed.is_set():
            self.stop()
            return

        if self.pending_release_keys:
            self._reset_dispatch_batch()
            return

        while self.pending_skill_slots:
            if not self._is_target_foreground(foreground_process_path()):
                self._set_runtime_state("waiting")
                self._reset_dispatch_batch()
                if self._release_held_skills(show_errors=False):
                    self._set_status("Đang chờ game · Hãy đưa game đã chọn lên trước")
                else:
                    self._set_status("Đang thử nhả phím/nút chưa xác nhận")
                    if self.after_id is not None:
                        self.root.after_cancel(self.after_id)
                        self.after_id = self.root.after(250, self._tick)
                return
            # An early callback or a fresh batch must obey the same global gap.
            gap = self._key_gap_remaining(time.monotonic())
            if gap > 0:
                self.dispatch_after_id = self.root.after(
                    math.ceil(gap * 1000), self._dispatch_next_skill
                )
                return
            self._set_runtime_state("running")
            slot = self.pending_skill_slots.pop(0)
            if not self.enabled[slot].get():
                self.dispatch_batch_slots.discard(slot)
                self.dispatch_batch_total -= 1
                continue
            key = self._canonical_text(self.skill_keys[slot].get())
            hold = self._canonical_text(self.skill_modes[slot].get()) == "Giữ"
            is_mouse = key in KEY_GROUPS["Chuột"]
            if is_mouse and not cursor_is_over_target_foreground(self.game_path):
                self.dispatch_batch_slots.discard(slot)
                self.dispatch_batch_total -= 1
                self.skill_next_press_at[slot] = time.monotonic() + MOUSE_TARGET_RETRY_MS / 1000
                self._set_status(MOUSE_TARGET_STATUS)
                continue
            try:
                self._note_stop_alias_ownership(imminent_key=key)
                press_key(key)
                self.held_skill_keys[slot] = key
                if not hold:
                    time.sleep(KEY_PRESS_HOLD_SECONDS)
                    release_key(key)
                    self.held_skill_keys.pop(slot, None)
                    self._note_stop_alias_ownership()
            except (OSError, ValueError) as error:
                self._note_stop_alias_ownership()
                if slot in self.held_skill_keys:
                    self.last_dispatch_at = time.monotonic()
                self.stop()
                self._showerror("Không gửi được phím", str(error), parent=self.root)
                return

            now = self.last_dispatch_at = time.monotonic()
            if hold:
                self.held_skill_keys[slot] = key
                self.skill_next_press_at[slot] = math.inf
            else:
                press_interval = self.cooldown_values[slot] or self.interval_ms / 1000
                self.skill_next_press_at[slot] = now + press_interval
            self.dispatch_batch_sent += 1
            if self.pending_skill_slots:
                self._set_status(
                    "Đợt gửi: {action} {key} · {sent}/{total} · còn {pending} chưa gửi",
                    action="đang giữ" if hold else "đã gửi",
                    key=key,
                    sent=self.dispatch_batch_sent,
                    total=self.dispatch_batch_total,
                    pending=len(self.pending_skill_slots),
                )
                self.dispatch_after_id = self.root.after(self.key_gap_ms, self._dispatch_next_skill)
            else:
                self._set_status(
                    "Đợt gửi hoàn tất: {sent}/{total} · {action} {key}",
                    sent=self.dispatch_batch_sent,
                    total=self.dispatch_batch_total,
                    action="đang giữ" if hold else "đã gửi",
                    key=key,
                )
                self._finish_dispatch_batch(now)
            return

        self._finish_dispatch_batch(time.monotonic())

    def _key_gap_remaining(self, now):
        return max(0.0, self.last_dispatch_at + self.key_gap_ms / 1000 - now)

    def _finish_dispatch_batch(self, now):
        self._reset_dispatch_batch()
        if self.after_id is None:
            # A synchronous dispatch inside _tick will be scheduled by _tick.
            return
        remaining = min(
            (
                self.skill_next_press_at[slot] - now
                for slot, enabled in enumerate(self.enabled)
                if enabled.get() and slot not in self.held_skill_keys
            ),
            default=self.interval_ms / 1000,
        )
        delay_ms = max(1, math.ceil(max(self._key_gap_remaining(now), remaining) * 1000))
        if self.held_skill_keys:
            delay_ms = min(delay_ms, 100)
        self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(delay_ms, self._tick)

    def _reset_dispatch_batch(self):
        self.pending_skill_slots.clear()
        self.dispatch_batch_slots.clear()
        self.dispatch_batch_total = 0
        self.dispatch_batch_sent = 0

    def close(self):
        if self.stopping or self.closing:
            return
        # Both the profile and settings dialogs can process nested hotkeys and close requests.
        self.closing = True
        try:
            self._close()
        finally:
            self.closing = False

    def _close(self):
        # Finish releasing held inputs before a modal can run or a draft can be replaced.
        self.stop()
        if self.pending_release_keys:
            return
        profile_override = None
        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Hồ sơ chưa lưu",
                f"Lưu thay đổi của hồ sơ '{self.active_profile_name}' trước khi thoát?\n\n"
                "Chọn Không để bỏ thay đổi hoặc Hủy để tiếp tục sử dụng ứng dụng.",
                parent=self.root,
            )
            if save_changes is None:
                return
            if save_changes:
                if not self._persist_profile(self.active_profile_name):
                    return
            else:
                saved_profile = self.profiles.get(self.active_profile_name)
                if saved_profile is not None:
                    if self.update_intent:
                        # Save the discarded profile snapshot on disk, not into the live form.
                        # A later error must not erase the draft in a window that stays open.
                        profile_override = saved_profile
                    else:
                        self._apply_profile_data(self.active_profile_name, saved_profile)

        def save_settings():
            if profile_override is not None:
                return self._save_settings(profile_override=profile_override)
            return self._save_settings()

        while not save_settings():
            reason = self._settings_save_failure
            retryable = reason not in {"stale", "unreadable"}
            message = self._tr("Nếu thoát ngay, các thay đổi cài đặt chưa lưu sẽ bị mất.")
            detail = {
                "stale": "Cài đặt đã thay đổi. Mở lại ứng dụng để dùng bản mới nhất.",
                "unreadable": "Không đọc được cài đặt gốc. Tệp vẫn được giữ nguyên. Mở lại ứng dụng sau khi kiểm tra tệp.",
                "busy": "Cửa sổ khác đang lưu cài đặt. Bạn có thể thử lại.",
            }.get(reason)
            if detail:
                message = f"{self._tr(detail)}\n\n{message}"
            actions = [("stay", "stay")]
            if retryable:
                actions.append(("retry", "retry"))
            actions.append(("quit_without_saving", "quit_without_saving"))
            action = self._run_dialog(
                "Không lưu được cài đặt",
                message,
                tuple(actions),
                default_result="stay",
                parent=self.root,
                dismiss_result="stay",
            )
            if action == "quit_without_saving":
                break
            if not retryable or action != "retry":
                return
        if self.update_intent:
            try:
                portable_update.prepare_install(
                    Path(sys.executable),
                    self.update_package,
                    self.update_offer,
                    language=self.language,
                )
            except (OSError, ValueError):
                self._showerror(
                    "Không cài được bản mới",
                    "Bản hiện tại vẫn được giữ nguyên.",
                    parent=self.root,
                )
                return
        if self.update_package:
            try:
                portable_update.clean_download(self.update_package)
            except OSError:
                pass
        self.hotkey_stop_event.set()
        self.hotkey_thread.join(timeout=1)
        self.root.destroy()


def main():
    flag, *args = sys.argv[1:] or ("",)
    if flag == "--apply-portable-update":
        portable_update.apply_install(args, APP_VERSION)
        return
    root = tk.Tk()
    controller = SkillController(root)
    if flag == "--portable-update-ready" and getattr(sys, "frozen", False):

        def ready():
            try:
                stage = portable_update.acknowledge_startup(args, APP_VERSION)
            except OSError:
                return
            if not stage:
                return
            controller._set_update_state("installed", APP_VERSION)
            controller.workspace.select(controller.about_page)
            controller._sync_workspace()

            def cleanup(tries=5):
                if tries and not portable_update.finish_cleanup(stage):
                    root.after(1000, cleanup, tries - 1)

            root.after(1000, cleanup)

        root.after_idle(ready)
    root.mainloop()


if __name__ == "__main__":
    main()
