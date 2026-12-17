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
from ctypes import wintypes
from pathlib import Path
from tkinter import filedialog, ttk
from typing import NamedTuple

if sys.platform != "win32":
    raise SystemExit("Ứng dụng này chỉ hỗ trợ Windows.")


WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001
MOD_NOREPEAT = 0x4000
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
HOTKEY_TOGGLE = 1
HOTKEY_STOP = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
EXTENDED_VIRTUAL_KEYS = frozenset({
    0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28,  # PgUp/PgDn/End/Home/arrows
    0x2C, 0x2D, 0x2E,  # Print Screen, Insert, Delete
    0x5B, 0x5C, 0x5D,  # Win trái/phải, Menu
    0x6F, 0x90,        # Num /, Num Lock
    0xA3, 0xA5,        # Ctrl phải, Alt phải
})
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
AUTO_SAFETY_FACTOR = 1.2
AUTO_INTERVAL_ROUNDING_MS = 50
DEFAULT_SKILL_COUNT = 5
LANGUAGE_OPTIONS = ("vi", "en")
RUNTIME_STATE_DISPLAY = {
    "stopped": ("Đã dừng", "Stopped", "#c6cfca"),
    "waiting": ("Chờ game đã chọn", "Waiting for selected game", "#edbd59"),
    "running": ("Đang chạy", "Running", "#77b79a"),
    "releasing": ("Đang nhả phím/nút", "Releasing keys", "#edbd59"),
}

DIALOG_BUTTON_LABELS = {
    "retry": {"vi": "Thử lại", "en": "Retry"},
    "stay": {"vi": "Ở lại", "en": "Stay"},
    "quit_without_saving": {"vi": "Thoát không lưu", "en": "Quit without saving"},
    "close": {"vi": "Đóng", "en": "Close"},
    "yes": {"vi": "Có", "en": "Yes"},
    "no": {"vi": "Không", "en": "No"},
    "cancel": {"vi": "Hủy", "en": "Cancel"},
    "accept": {"vi": "Đồng ý", "en": "OK"},
}
ENGLISH_TEXT = {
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
    "HỒI CHIÊU (s)": "COOLDOWN (s)",
    "Nhịp lặp khi hồi chiêu = 0": "Repeat when cooldown = 0",
    "Khoảng cách giữa phím": "Gap between key presses",
    "TỰ TÍNH": "AUTO",
    "PHÍM TẮT TOÀN CỤC": "GLOBAL HOTKEYS",
    "Hành động": "Action",
    "Tổ hợp": "Modifier",
    "Bật / tạm dừng": "Start / pause",
    "Dừng ngay": "Stop now",
    "BẬT / TẠM DỪNG": "START / PAUSE",
    "TẠM DỪNG": "PAUSE",
    "DỪNG NGAY": "STOP NOW",
    "ĐẶT LẠI": "RESET",
    "ÁP DỤNG PHÍM TẮT": "APPLY HOTKEYS",
    "Chọn game": "Choose game",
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
    "Profile '{name}' đã tồn tại. Ghi đè?": "Profile '{name}' already exists. Overwrite it?",
    "Profile mới": "New profile",
    "Profile mới {suffix}": "New profile {suffix}",
    "Profile chưa lưu": "Unsaved profile",
    "Lưu thay đổi của profile '{name}' trước khi tạo profile mới?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.": "Save changes to '{name}' before creating a new profile?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    "Đã tạo profile mặc định: {name}": "Created default profile: {name}",
    "Đổi tên profile": "Rename profile",
    "Tên mới:": "New name:",
    "Tên đã tồn tại": "Name already exists",
    "Tên mới '{name}' đã tồn tại.": "A profile named '{name}' already exists.",
    "Lưu thay đổi của profile '{name}' trước khi đổi tên?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ nguyên tên.": "Save changes to '{name}' before renaming it?\n\nChoose No to discard changes or Cancel to keep the current name.",
    "Đã đổi tên profile thành: {name}": "Renamed profile to: {name}",
    "Không tìm thấy profile": "Profile not found",
    "Chọn một cấu hình đã lưu để nạp.": "Select a saved profile to load.",
    "Lưu thay đổi của profile '{name}' trước khi chuyển?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại.": "Save changes to '{name}' before switching?\n\nChoose No to discard changes or Cancel to stay on the current profile.",
    "Đã nạp profile: {name}": "Loaded profile: {name}",
    "Không thể xóa": "Cannot delete",
    "Cần giữ lại ít nhất một profile.": "At least one profile must remain.",
    "Xóa profile": "Delete profile",
    "Xóa profile '{name}'?": "Delete profile '{name}'?",
    "Lưu thay đổi của profile '{name}' trước khi xóa?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ profile.": "Save changes to '{name}' before deleting it?\n\nChoose No to discard changes or Cancel to keep the profile.",
    "Đã xóa profile {name}; đã nạp {replacement}": "Deleted profile {name}; loaded {replacement}",
    "Không đăng ký được {hotkey}: {reason} · Dùng nút trong cửa sổ": "Could not register {hotkey}: {reason} · Use the buttons in the window",
    "tổ hợp này đang được ứng dụng khác sử dụng": "this shortcut is already in use by another application",
    "Windows báo lỗi {code}: {error}": "Windows error {code}: {error}",
    "Phím tắt bị trùng": "Duplicate hotkeys",
    "Hai hành động cần dùng các tổ hợp phím khác nhau.": "The two actions must use different shortcuts.",
    "Đang áp dụng phím tắt...": "Applying hotkeys...",
    "Đã đăng ký phím tắt: {labels}": "Registered hotkeys: {labels}",
    "Đã áp dụng phím tắt mới": "New hotkeys applied",
    "Đã cập nhật": "Updated",
    "Phím tắt mới đã được áp dụng và lưu.": "The new hotkeys are active and saved.",
    "Không lưu được phím tắt": "Could not save hotkeys",
    "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau.": "The new hotkeys are active but weren't saved for the next launch.",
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
    "Lưu thay đổi của profile '{name}' trước khi thoát?\n\nChọn Không để bỏ thay đổi hoặc Hủy để tiếp tục sử dụng ứng dụng.": "Save changes to '{name}' before exiting?\n\nChoose No to discard changes or Cancel to keep using the app.",
    "Vẫn chưa nhả được một số phím/nút chuột. Hãy kiểm tra đầu vào game.\n\nVẫn thoát ứng dụng?": "Some keys or mouse buttons are still not released. Check the game input.\n\nExit anyway?",
    "H\u1ed3 s\u01a1 \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.": "Profiles changed outside this window. Reopen the app to load the latest version.",
    "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u h\u1ed3 s\u01a1. H\u00e3y th\u1eed l\u1ea1i.": "Another window is saving profiles. Try again.",
    "C\u00e0i \u0111\u1eb7t \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.": "Settings changed outside this window. Reopen the app to load the latest version.",
    "C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u c\u00e0i \u0111\u1eb7t. H\u00e3y th\u1eed l\u1ea1i.": "Another window is saving settings. Try again.",
}
ENGLISH_TEXT_REVERSE = {english: vietnamese for vietnamese, english in ENGLISH_TEXT.items()}
ENGLISH_DYNAMIC_TEXT = (
    (r"Không nhận diện được phím (.+)\.", "Unrecognized key {0}."),
    (r"Không đăng ký được (.+): (.+) · Dùng nút trong cửa sổ", "Could not register {0}: {1} · Use the buttons in the window"),
    (r"Một hoặc nhiều phím/nút chuột không được xác nhận đã nhả\. Hãy kiểm tra đầu vào game\.\n(.*)", "Windows did not confirm that one or more keys or mouse buttons were released. Check the game input.\n{0}"),
    (r"Profile '(.+)' đã tồn tại\. Ghi đè\?", "Profile '{0}' already exists. Overwrite it?"),
    (r"Profile '(.+)' đã tồn tại\.", "Profile '{0}' already exists."),
    (r"Xóa profile '(.+)'\?", "Delete profile '{0}'?"),
    (r"Lưu thay đổi của profile '(.+)' trước khi tạo profile mới\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại\.", "Save changes to '{0}' before creating a new profile?\n\nChoose No to discard changes or Cancel to stay on the current profile."),
    (r"Lưu thay đổi của profile '(.+)' trước khi đổi tên\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ nguyên tên\.", "Save changes to '{0}' before renaming it?\n\nChoose No to discard changes or Cancel to keep the current name."),
    (r"Lưu thay đổi của profile '(.+)' trước khi chuyển\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để ở lại profile hiện tại\.", "Save changes to '{0}' before switching?\n\nChoose No to discard changes or Cancel to stay on the current profile."),
    (r"Lưu thay đổi của profile '(.+)' trước khi xóa\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để giữ profile\.", "Save changes to '{0}' before deleting it?\n\nChoose No to discard changes or Cancel to keep the profile."),
    (r"Lưu thay đổi của profile '(.+)' trước khi thoát\?\n\nChọn Không để bỏ thay đổi hoặc Hủy để tiếp tục sử dụng ứng dụng\.", "Save changes to '{0}' before exiting?\n\nChoose No to discard changes or Cancel to keep using the app."),
    (r"Đã lưu profile: (.+)", "Saved profile: {0}"),
    (r"Không lưu được profile: (.*)", "Could not save profile: {0}"),
    (r"Không lưu được cài đặt: (.*)", "Could not save settings: {0}"),
    (r"Đã tạo profile mặc định: (.+)", "Created default profile: {0}"),
    (r"Đã đổi tên profile thành: (.+)", "Renamed profile to: {0}"),
    (r"Đã nạp profile: (.+)", "Loaded profile: {0}"),
    (r"Đã xóa profile (.+); đã nạp (.+)", "Deleted profile {0}; loaded {1}"),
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
KEY_TO_GROUP = {
    key: group_name
    for group_name, group in KEY_GROUPS.items()
    for key in group
}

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


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.PeekMessageW.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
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
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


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
        if not kernel32.QueryFullProcessImageNameW(process, 0, image_path, ctypes.byref(path_length)):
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
    _send_input_event(_key_input(key, key_up=True), "Windows không xác nhận thao tác nhả phím/nút chuột.")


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
        radius=9,
        state=tk.NORMAL,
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
        self.radius = radius
        self.button_font = tkfont.Font(master=master, font=font)
        self._hovered = False
        self._pressed = False
        self._focused = False
        width = self.button_font.measure(text) + padx * 2
        height = self.button_font.metrics("linespace") + pady * 2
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
        radius = min(self.radius, max(2, height // 2), max(2, width // 2))
        x0, y0, x1, y1 = 1, 1, width - 1, height - 1
        points = (
            x0 + radius, y0,
            x1 - radius, y0,
            x1, y0,
            x1, y0 + radius,
            x1, y1 - radius,
            x1, y1,
            x1 - radius, y1,
            x0 + radius, y1,
            x0, y1,
            x0, y1 - radius,
            x0, y0 + radius,
            x0, y0,
        )
        if self.button_state == tk.DISABLED:
            fill = "#303738"
            text_color = "#81908e"
        elif self._pressed or self._hovered:
            fill = self.active_bg
            text_color = self.active_fg
        else:
            fill = self.button_bg
            text_color = self.button_fg
        self.delete("all")
        focused = self._focused and self.button_state != tk.DISABLED
        self.create_polygon(
            points, smooth=True, splinesteps=12, fill=fill,
            outline="#f2f0e8" if focused else fill, width=2 if focused else 1,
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
        if self.button_state != tk.DISABLED and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.command()

    def _on_key_activate(self, _event):
        if self.button_state != tk.DISABLED:
            self.command()
        return "break"


class SkillController:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Auto Skill v{APP_VERSION}")
        self.root.geometry("520x660")
        self.root.minsize(480, 660)
        self.root.configure(bg="#171b1d")
        try:
            self.icon_image = tk.PhotoImage(file=str(resource_path("assets/auto_skill.png")))
            self.root.iconphoto(True, self.icon_image)
        except tk.TclError:
            self.icon_image = None

        app_data = Path(os.environ.get("APPDATA", str(Path.home())))
        self.settings_path = app_data / "DiabloSkillController" / "settings.json"
        self.profiles_path = app_data / "DiabloSkillController" / "profiles.json"
        self._settings_save_failure = None
        saved_settings = self._load_settings()
        self.game_path = normalize_game_path(saved_settings.get("game_path"))
        self.game_choice = tk.StringVar()
        self.choosing_game = False
        self.language = saved_settings.get("language", "vi")
        if self.language not in LANGUAGE_OPTIONS:
            self.language = "vi"
        saved_skills = self._load_skill_configs(saved_settings)
        self.profiles = self._load_profiles()
        if not self.profiles:
            default_profile_name = self._tr("Hiện tại")
            self.profiles = {default_profile_name: self._profile_from_settings(saved_settings)}
            active_profile = default_profile_name
        else:
            active_profile = saved_settings.get("active_profile", next(iter(self.profiles)))
            if not isinstance(active_profile, str) or active_profile not in self.profiles:
                active_profile = next(iter(self.profiles))
        self.active_profile_name = active_profile
        self.profile_name = tk.StringVar(value=active_profile)
        self.stopping = False
        self.runtime_state = "stopped"
        self.closing = False
        self.running = False
        self.skill_next_press_at = [0.0 for _ in saved_skills]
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
        self.hotkey_events = queue.Queue()
        self.hotkey_commands = queue.Queue()
        self.hotkey_stop_event = threading.Event()
        self.hotkey_specs = {}
        self.enabled = [tk.BooleanVar(value=skill["enabled"]) for skill in saved_skills]
        self.skill_groups = [tk.StringVar(value=self._tr(skill["group"])) for skill in saved_skills]
        self.skill_keys = [tk.StringVar(value=self._tr(skill["key"])) for skill in saved_skills]
        self.cooldowns = [tk.StringVar(value=skill["cooldown"]) for skill in saved_skills]
        self.skill_modes = [tk.StringVar(value=self._tr(skill["mode"])) for skill in saved_skills]
        self.interval = tk.StringVar(value=str(saved_settings.get("interval", "1000")))
        self.key_gap = tk.StringVar(value=str(saved_settings.get("key_gap", "80")))
        self.toggle_modifier = tk.StringVar(
            value=self._tr(self._saved_choice(saved_settings, "toggle_modifier", "Ctrl+Alt", MODIFIER_OPTIONS))
        )
        self.toggle_key = tk.StringVar(
            value=self._saved_choice(saved_settings, "toggle_key", "F6", KEY_OPTIONS)
        )
        self.stop_modifier = tk.StringVar(
            value=self._tr(self._saved_choice(saved_settings, "stop_modifier", "Ctrl+Alt", MODIFIER_OPTIONS))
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
        return self._run_dialog(
            title,
            message,
            (("no", False), ("yes", True)),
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

    def _run_dialog(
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
        dialog = tk.Toplevel(parent)
        dialog.title(self._tr(title))
        dialog.configure(bg="#202729")
        dialog.transient(parent)
        dialog.resizable(False, False)
        dialog.result = default_result

        def finish(result):
            dialog.result = result
            dialog.destroy()

        body = tk.Frame(dialog, bg="#202729", padx=18, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text=self._tr(title),
            bg="#202729",
            fg="#f2f0e8",
            font=("Segoe UI", 11, "bold"),
            anchor="w",
            justify="left",
        ).pack(fill="x", anchor="w")
        tk.Label(
            body,
            text=self._tr(message),
            bg="#202729",
            fg="#c6cfca",
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=460,
        ).pack(fill="x", anchor="w", pady=(10, 0))

        entry = None
        if initial_value is not None:
            entry = tk.Entry(
                body,
                bg="#242a2c",
                fg="#f2f0e8",
                insertbackground="#f2f0e8",
                relief="flat",
                font=("Segoe UI", 10),
                highlightthickness=1,
                highlightbackground="#3b4445",
                highlightcolor="#81908e",
            )
            entry.pack(fill="x", pady=(12, 0), ipady=6)
            if initial_value:
                entry.insert(0, initial_value)
            if input_show is not None:
                entry.configure(show=input_show)

        footer = tk.Frame(body, bg="#202729")
        footer.pack(fill="x", pady=(16, 0))
        buttons = []
        default_button = None
        for label_key, result in actions:
            label = DIALOG_BUTTON_LABELS[label_key][self.language]
            destructive = label_key == "quit_without_saving"
            button = RoundedButton(
                footer,
                text=label,
                command=lambda value=result: finish(
                    entry.get() if value == "entry" and entry is not None else value
                ),
                bg="#8a3d31" if destructive else "#313a3b",
                fg="#f2f0e8",
                activebackground="#a7483a" if destructive else "#414c4c",
                activeforeground="#ffffff",
                font=("Segoe UI", 9, "bold"),
                padx=12,
                pady=4,
            )
            buttons.append(button)
            if result == default_result:
                default_button = button

        # Tk traverses widgets in creation order; pack rightmost first to match it.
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
        width = max(360, min(520, dialog.winfo_reqwidth()))
        height = dialog.winfo_reqheight()
        parent.update_idletasks()
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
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
        settings, self._settings_read_error, self._settings_snapshot = self._read_json_object(self.settings_path)
        return settings or {}

    def _load_profiles(self):
        saved, self._profiles_read_error, self._profiles_snapshot = self._read_json_object(self.profiles_path)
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
        return usable

    @classmethod
    def _profile_from_settings(cls, settings):
        return {
            "skills": cls._load_skill_configs(settings),
            "interval": str(settings.get("interval", "1000")),
            "key_gap": str(settings.get("key_gap", "80")),
        }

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
        skills = cls._load_skill_configs({"skills": profile.get("skills")})
        normalized_skills = tuple(
            (
                skill["enabled"],
                skill["key"],
                float(skill["cooldown"]),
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
        return (
            saved_profile is not None
            and self._profile_signature(self._profile_from_current())
            != self._profile_signature(saved_profile)
        )

    def _profile_draft_differs(self):
        saved = self.profiles.get(self.active_profile_name)
        if saved is None:
            return False
        draft = self._profile_from_current()
        if self._profile_signature(draft) != self._profile_signature(saved):
            return True

        # Loading settings falls back to zero for an invalid cooldown. A blank
        # or invalid edit still differs from the saved value while being typed.
        # Keep this check local to the indicator; existing save prompts are unchanged.
        saved_skills = saved.get("skills")
        for index, skill in enumerate(draft["skills"]):
            raw = skill["cooldown"]
            try:
                value = float(raw.replace(",", "."))
            except ValueError:
                value = math.nan
            if math.isfinite(value) and 0 <= value <= 3600:
                continue
            previous = (
                saved_skills[index]
                if isinstance(saved_skills, list) and index < len(saved_skills)
                else None
            )
            if not isinstance(previous, dict) or raw != str(previous.get("cooldown", "0")):
                return True
        return False

    def _watch_profile_draft(self):
        # A rebuilt row can introduce or replace variables. Release the old
        # traces rather than monitoring removed rows or registering twice.
        for variable, trace in self._profile_draft_traces:
            variable.trace_remove("write", trace)
        self._profile_draft_traces = [
            (variable, variable.trace_add("write", self._queue_profile_draft_indicator))
            for variable in (
                self.interval, self.key_gap, *self.enabled, *self.skill_keys,
                *self.cooldowns, *self.skill_modes,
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
        if not self._profile_draft_differs():
            self.profile_draft_label.pack_forget()
            return
        self.profile_draft_label.configure(text=self._tr("Chưa lưu"))
        if not self.profile_draft_label.winfo_manager():
            self.profile_draft_label.pack(
                side="left", padx=(7, 2), before=self.save_profile_button
            )

    def _persist_profile(self, name, profile=None):
        previous_profiles = self.profiles.copy()
        previous_active_name = self.active_profile_name
        previous_selection = self.profile_name.get()
        self.profiles[name] = profile if profile is not None else self._profile_from_current()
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
                    self._set_status("C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u h\u1ed3 s\u01a1. H\u00e3y th\u1eed l\u1ea1i.")
                    return False
                if _read_optional_bytes(path) != self._profiles_snapshot:
                    self._set_status("H\u1ed3 s\u01a1 \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.")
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
    def _load_skill_configs(settings):
        saved_skills = settings.get("skills")
        if isinstance(saved_skills, list) and saved_skills:
            configs = []
            for skill in saved_skills[:len(KEY_BINDINGS)]:
                if not isinstance(skill, dict):
                    continue
                key = skill.get("key", "1")
                if not isinstance(key, str) or key not in KEY_BINDINGS:
                    key = "1"
                enabled = skill.get("enabled", True)
                try:
                    cooldown = float(str(skill.get("cooldown", "0")).replace(",", "."))
                except (TypeError, ValueError):
                    cooldown = 0.0
                configs.append({
                    "enabled": enabled if isinstance(enabled, bool) else True,
                    "group": KEY_TO_GROUP[key],
                    "key": key,
                    "cooldown": str(cooldown) if math.isfinite(cooldown) and 0 <= cooldown <= 3600 else "0",
                    "mode": skill.get("mode") if skill.get("mode") in SKILL_PRESS_MODES else "Bấm",
                })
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
            try:
                cooldown = float(str(cooldown_values[index]).replace(",", ".")) if index < len(cooldown_values) else 0.0
            except (TypeError, ValueError):
                cooldown = 0.0
            configs.append({
                "enabled": enabled if isinstance(enabled, bool) else True,
                "group": KEY_TO_GROUP[key],
                "key": key,
                "cooldown": str(cooldown) if math.isfinite(cooldown) and 0 <= cooldown <= 3600 else "0",
                "mode": "Bấm",
            })
        return configs

    def _save_settings(self):
        self._settings_save_failure = None
        skills = [
            {
                "enabled": self.enabled[index].get(),
                "group": self._canonical_text(self.skill_groups[index].get()),
                "key": self._canonical_text(self.skill_keys[index].get()),
                "cooldown": self.cooldowns[index].get(),
                "mode": self._canonical_text(self.skill_modes[index].get()),
            }
            for index in range(len(self.enabled))
        ]
        settings = {
            "skills": skills,
            "enabled": [value.get() for value in self.enabled],
            "skill_keys": [self._canonical_text(value.get()) for value in self.skill_keys],
            "cooldowns": [value.get() for value in self.cooldowns],
            "interval": self.interval.get(),
            "key_gap": self.key_gap.get(),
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
                    self._set_status("C\u1eeda s\u1ed5 kh\u00e1c \u0111ang l\u01b0u c\u00e0i \u0111\u1eb7t. H\u00e3y th\u1eed l\u1ea1i.")
                    return False
                current = _read_optional_bytes(path)
                if current == _json_bytes(settings):
                    self._settings_snapshot = current
                    return True
                if current != self._settings_snapshot:
                    self._settings_save_failure = "stale"
                    self._set_status("C\u00e0i \u0111\u1eb7t \u0111\u00e3 thay \u0111\u1ed5i b\u00ean ngo\u00e0i. M\u1edf l\u1ea1i \u1ee9ng d\u1ee5ng \u0111\u1ec3 t\u1ea3i b\u1ea3n m\u1edbi.")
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
            "Skill.TCombobox",
            fieldbackground="#242a2c",
            background="#242a2c",
            foreground="#f2f0e8",
            arrowcolor="#d9a441",
            bordercolor="#3b4445",
            font=("Segoe UI", 9),
            padding=2,
        )
        style.map(
            "Skill.TCombobox",
            fieldbackground=[("readonly", "#242a2c")],
            foreground=[("readonly", "#f2f0e8")],
        )
        style.configure(
            "Profile.TMenubutton",
            background="#313a3b",
            foreground="#f2f0e8",
            arrowcolor="#f2f0e8",
            bordercolor="#55605e",
            focuscolor="#d9a441",
            font=("Segoe UI", 9),
            padding=(7, 3),
        )
        style.map(
            "Profile.TMenubutton",
            background=[("disabled", "#273032"), ("active", "#414c4c")],
            foreground=[("disabled", "#9da7a5")],
            bordercolor=[("focus", "#d9a441")],
        )

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#202729", padx=18, pady=6)
        header.pack(fill="x")
        title_row = tk.Frame(header, bg="#202729")
        title_row.pack(fill="x", pady=(1, 0))
        tk.Label(
            title_row,
            text="Auto Skill",
            bg="#202729",
            fg="#f2f0e8",
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left", anchor="w")
        self.language_button = RoundedButton(
            title_row,
            text="EN" if self.language == "vi" else "VI",
            command=self.toggle_language,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
            padx=7,
            pady=3,
        )
        self.language_button.pack(side="right", padx=(0, 8))
        tk.Label(
            title_row,
            text=f"v{APP_VERSION}",
            bg="#202729",
            fg="#81908e",
            font=("Segoe UI", 8),
        ).pack(side="right", anchor="e", pady=(5, 0))

        game_row = tk.Frame(header, bg="#202729")
        game_row.pack(fill="x", pady=(3, 0))
        self.game_button = RoundedButton(
            game_row, text="Chọn game", command=self._choose_game,
            bg="#313a3b", fg="#f2f0e8", activebackground="#414c4c", activeforeground="#ffffff",
            font=("Segoe UI", 9), padx=8, pady=3,
        )
        self.game_button.pack(side="left")
        self.fixed_run_configuration_controls.append((self.game_button, tk.NORMAL))
        tk.Label(
            game_row, textvariable=self.game_choice, bg="#202729", fg="#f2f0e8",
            font=("Segoe UI", 9), anchor="w", width=18,
        ).pack(side="left", fill="x", expand=True, padx=(8, 0))

        content = tk.Frame(self.root, bg="#171b1d", padx=18, pady=4)
        content.pack(fill="both", expand=True)

        profile_bar = tk.Frame(content, bg="#171b1d")
        profile_bar.pack(fill="x", pady=(0, 6))
        tk.Label(
            profile_bar,
            text="PROFILE",
            bg="#171b1d",
            fg="#9da7a5",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 7))
        self.profile_combo = ttk.Combobox(
            profile_bar,
            textvariable=self.profile_name,
            values=tuple(self.profiles),
            state="readonly",
            width=10,
            style="Skill.TCombobox",
        )
        self.profile_combo.pack(side="left", fill="x", expand=True)
        self.profile_combo.bind("<<ComboboxSelected>>", self._profile_selection_changed)
        self.profile_draft_label = tk.Label(
            profile_bar,
            bg="#171b1d",
            fg="#d9a441",
            font=("Segoe UI", 8),
        )
        self.save_profile_button = RoundedButton(
            profile_bar,
            text="LƯU",
            command=self.save_selected_profile,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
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

        skill_heading = tk.Frame(content, bg="#171b1d")
        skill_heading.pack(fill="x", pady=(0, 4))
        tk.Label(
            skill_heading,
            text="KỸ NĂNG",
            bg="#171b1d",
            fg="#9da7a5",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self.skill_count_label = tk.Label(
            skill_heading,
            text="",
            bg="#171b1d",
            fg="#81908e",
            font=("Segoe UI", 9),
        )
        self.skill_count_label.pack(side="left", padx=(7, 0))
        self.add_skill_button = RoundedButton(
            skill_heading,
            text="+",
            command=self.add_skill,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padx=7,
            pady=5,
            radius=14,
        )
        self.add_skill_button.pack(side="right")

        skill_panel = tk.Frame(content, bg="#202729", padx=10, pady=4)
        skill_panel.pack(fill="both", expand=True)
        self.skill_header_frame = tk.Frame(skill_panel, bg="#202729")
        self.skill_header_frame.configure(height=23)
        self.skill_header_frame.grid_propagate(False)
        self.skill_header_frame.grid(row=0, column=0, sticky="ew")
        headers = ("DÙNG", "NHÓM PHÍM", "PHÍM", "CHẾ ĐỘ", "HỒI CHIÊU (s)")
        self.skill_header_labels = []
        for label in headers:
            header_label = tk.Label(
                self.skill_header_frame,
                text=label,
                bg="#202729",
                fg="#81908e",
                font=("Segoe UI", 8, "bold"),
                anchor="w",
                justify="left",
            )
            self.skill_header_labels.append(header_label)

        self.skill_canvas = tk.Canvas(
            skill_panel,
            height=148,
            yscrollincrement=1,
            bg="#202729",
            highlightthickness=0,
            bd=0,
        )
        self.skill_canvas.grid(row=1, column=0, sticky="nsew")
        self.skill_scrollbar = ttk.Scrollbar(skill_panel, orient="vertical", command=self.skill_canvas.yview)
        self.skill_scrollbar.grid(row=1, column=1, sticky="ns")
        self.skill_canvas.configure(yscrollcommand=self.skill_scrollbar.set)
        self.skill_rows_frame = tk.Frame(self.skill_canvas, bg="#202729")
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

        settings = tk.Frame(content, bg="#171b1d")
        settings.pack(fill="x", pady=(8, 0))
        tk.Label(
            settings,
            text="Nhịp lặp khi hồi chiêu = 0",
            bg="#171b1d",
            fg="#c6cfca",
            font=("Segoe UI", 10),
        ).grid(row=0, column=0, sticky="w")
        interval_entry = tk.Entry(
            settings,
            textvariable=self.interval,
            width=9,
            bg="#242a2c",
            fg="#f2f0e8",
            insertbackground="#f2f0e8",
            relief="flat",
            font=("Segoe UI", 11),
            justify="center",
        )
        interval_entry.grid(row=0, column=1, padx=(12, 8), ipady=7)
        self.fixed_run_configuration_controls.append((interval_entry, tk.NORMAL))
        tk.Label(settings, text="ms", bg="#171b1d", fg="#9da7a5", font=("Segoe UI", 10)).grid(row=0, column=2, sticky="w")
        tk.Label(
            settings,
            text="Khoảng cách giữa phím",
            bg="#171b1d",
            fg="#c6cfca",
            font=("Segoe UI", 10),
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))
        key_gap_entry = tk.Entry(
            settings,
            textvariable=self.key_gap,
            width=9,
            bg="#242a2c",
            fg="#f2f0e8",
            insertbackground="#f2f0e8",
            relief="flat",
            font=("Segoe UI", 11),
            justify="center",
        )
        key_gap_entry.grid(row=1, column=1, padx=(12, 8), ipady=4, pady=(4, 0))
        self.fixed_run_configuration_controls.append((key_gap_entry, tk.NORMAL))
        tk.Label(settings, text="ms", bg="#171b1d", fg="#9da7a5", font=("Segoe UI", 10)).grid(row=1, column=2, sticky="w", pady=(4, 0))
        auto_button = RoundedButton(
            settings,
            text="TỰ TÍNH",
            command=self.auto_configure,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        auto_button.grid(row=0, column=3, padx=(12, 0), sticky="ns")
        self.fixed_run_configuration_controls.append((auto_button, tk.NORMAL))
        settings.grid_columnconfigure(0, weight=1)

        hotkey_panel = tk.Frame(content, bg="#202729", padx=12, pady=4)
        hotkey_panel.pack(fill="x", pady=(6, 0))
        tk.Label(
            hotkey_panel,
            text="PHÍM TẮT TOÀN CỤC",
            bg="#202729",
            fg="#d9a441",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 2))
        tk.Label(hotkey_panel, text="Hành động", bg="#202729", fg="#81908e", anchor="w").grid(row=1, column=0, sticky="w")
        tk.Label(hotkey_panel, text="Tổ hợp", bg="#202729", fg="#81908e", anchor="w").grid(row=1, column=1, sticky="w")
        tk.Label(hotkey_panel, text="Phím", bg="#202729", fg="#81908e", anchor="w").grid(row=1, column=2, sticky="w")
        tk.Label(hotkey_panel, text="Bật / tạm dừng", bg="#202729", fg="#f2f0e8", font=("Segoe UI", 9)).grid(row=2, column=0, sticky="w", pady=1)
        tk.Label(hotkey_panel, text="Dừng ngay", bg="#202729", fg="#f2f0e8", font=("Segoe UI", 9)).grid(row=3, column=0, sticky="w", pady=1)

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
            self.hotkey_combos.extend((modifier_combo, key_combo))

        hotkey_panel.grid_columnconfigure(0, weight=1)
        self.reset_button = RoundedButton(
            hotkey_panel,
            text="ĐẶT LẠI",
            command=self.reset_defaults,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        self.reset_button.grid(row=4, column=0, sticky="w", pady=(4, 0))
        self.fixed_run_configuration_controls.append((self.reset_button, tk.NORMAL))
        self.apply_hotkeys_button = RoundedButton(
            hotkey_panel,
            text="ÁP DỤNG PHÍM TẮT",
            command=self.apply_hotkeys,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        self.apply_hotkeys_button.grid(row=4, column=1, columnspan=2, sticky="e", pady=(4, 0))

        button_row = tk.Frame(content, bg="#171b1d")
        button_row.pack(fill="x", pady=(8, 0))
        self.toggle_button = RoundedButton(
            button_row,
            text="BẬT / TẠM DỪNG · Ctrl+Alt+F6",
            command=self.toggle,
            bg="#d9a441",
            fg="#171b1d",
            activebackground="#edbd59",
            activeforeground="#171b1d",
            font=("Segoe UI", 10, "bold"),
            pady=6,
        )
        self.toggle_button.pack(side="left", fill="x", expand=True, padx=(0, 7))
        self.stop_button = RoundedButton(
            button_row,
            text="DỪNG NGAY · Ctrl+Alt+F7",
            command=self.stop,
            bg="#313a3b",
            fg="#f2f0e8",
            activebackground="#414c4c",
            activeforeground="#ffffff",
            font=("Segoe UI", 10, "bold"),
            pady=6,
        )
        self.stop_button.pack(side="left", fill="x", expand=True, padx=(7, 0))

        status_bar = tk.Frame(content, bg="#202729", padx=10, pady=6)
        status_bar.pack(fill="x", pady=(6, 0))
        self.runtime_state_label = tk.Label(
            status_bar, bg="#202729", font=("Segoe UI", 10, "bold"), anchor="w"
        )
        self.runtime_state_label.pack(fill="x")
        tk.Label(
            status_bar,
            textvariable=self.status,
            bg="#202729",
            fg="#c6cfca",
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=420,
        ).pack(fill="x", pady=(2, 0))

        tk.Label(
            content,
            text="Chỉ gửi phím khi game đã chọn đang ở trước.",
            bg="#171b1d",
            fg="#81908e",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

    def _refresh_skill_rows(self):
        for child in self.skill_rows_frame.winfo_children():
            child.destroy()

        self.skill_row_controls = []
        self.remove_skill_buttons = []
        self.skill_key_combos = []
        self.skill_group_combos = []
        self.skill_mode_combos = []
        for index in range(len(self.enabled)):
            row = index
            first_control = len(self.skill_row_controls)
            enabled_checkbox = tk.Checkbutton(
                self.skill_rows_frame,
                variable=self.enabled[index],
                text=str(index + 1),
                width=3,
                bg="#202729",
                activebackground="#202729",
                selectcolor="#30393a",
                highlightthickness=0,
                fg="#f2f0e8",
                activeforeground="#f2f0e8",
                font=("Segoe UI", 9),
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
                width=9,
                style="Skill.TCombobox",
            )
            self.skill_group_combos.append(group_combo)
            group_combo.grid(row=row, column=1, sticky="ew", padx=(0, 5), pady=1)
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
                width=9,
                style="Skill.TCombobox",
            )
            key_combo.grid(row=row, column=2, sticky="ew", padx=(0, 5), pady=1)
            self.skill_key_combos.append(key_combo)
            self.skill_row_controls.append((key_combo, "readonly"))

            mode_combo = ttk.Combobox(
                self.skill_rows_frame,
                textvariable=self.skill_modes[index],
                values=tuple(self._tr(mode) for mode in SKILL_PRESS_MODES),
                state="readonly",
                width=6,
                style="Skill.TCombobox",
            )
            self.skill_mode_combos.append(mode_combo)
            mode_combo.grid(row=row, column=3, sticky="ew", padx=(0, 5), pady=1)
            self.skill_row_controls.append((mode_combo, "readonly"))

            cooldown_entry = tk.Entry(
                self.skill_rows_frame,
                textvariable=self.cooldowns[index],
                width=7,
                bg="#242a2c",
                fg="#f2f0e8",
                insertbackground="#f2f0e8",
                relief="flat",
                font=("Segoe UI", 9),
                justify="center",
            )
            cooldown_entry.grid(row=row, column=4, sticky="ew", padx=(0, 5), pady=1)
            self.skill_row_controls.append((cooldown_entry, tk.NORMAL))

            remove_state = tk.NORMAL if len(self.enabled) > 1 else tk.DISABLED
            remove_button = tk.Button(
                self.skill_rows_frame,
                command=lambda slot=index: self.remove_skill(slot),
                width=10,
                state=remove_state,
                bg="#313a3b",
                fg="#f2f0e8",
                activebackground="#414c4c",
                activeforeground="#ffffff",
                disabledforeground="#81908e",
                highlightbackground="#202729",
                highlightcolor="#d9a441",
                highlightthickness=2,
                borderwidth=0,
                relief="flat",
                font=("Segoe UI", 8),
            )
            remove_button.grid(row=row, column=5, sticky="ew", pady=1)
            remove_button.bind("<Return>", lambda event: event.widget.invoke())
            self.remove_skill_buttons.append(remove_button)
            self.skill_row_controls.append((remove_button, remove_state))

            for control, _state in self.skill_row_controls[first_control:]:
                control.bind("<FocusIn>", lambda _event, slot=index: self._reveal_skill_row(slot), add="+")
                if not isinstance(control, ttk.Combobox):
                    control.bind("<MouseWheel>", self._scroll_skill_rows)

        column_widths = tuple(
            self.skill_row_controls[column][0].winfo_reqwidth() + padding
            for column, padding in enumerate((4, 5, 5, 5, 5, 0))
        )
        column_weights = (0, 1, 1, 0, 1, 0)
        for column, (width, weight) in enumerate(zip(column_widths, column_weights)):
            minimum_width = width if column in (0, 3, 5) else 1
            self.skill_rows_frame.grid_columnconfigure(column, minsize=minimum_width, weight=weight)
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
        if event.delta and (first > 0 or last < 1):
            step = max(1, round(abs(event.delta) * 36 / 120))
            self.skill_canvas.yview_scroll(-step if event.delta > 0 else step, "units")
            return "break"
        return None

    def _reveal_skill_row(self, index):
        canvas = self.skill_canvas
        bounds = canvas.bbox(self.skill_canvas_window)
        if bounds is None or index >= len(self.enabled):
            return
        _left, top, _width, height = self.skill_rows_frame.grid_bbox(0, index, 5, index)
        y0, y1 = bounds[1], bounds[3]
        view_top = canvas.canvasy(0)
        view_bottom = canvas.canvasy(canvas.winfo_height())
        if y1 - y0 <= canvas.winfo_height():
            return
        if top < view_top:
            canvas.yview_moveto((top - y0) / (y1 - y0))
        elif top + height > view_bottom:
            canvas.yview_moveto((top + height - canvas.winfo_height() - y0) / (y1 - y0))

    def _skill_canvas_configured(self, event):
        self.skill_canvas.itemconfigure(self.skill_canvas_window, width=event.width)
        self.root.after_idle(self._update_skill_scrollbar)
        self.root.after_idle(self._sync_skill_header_positions)

    def _skill_rows_configured(self, _event):
        self.skill_canvas.configure(scrollregion=self.skill_canvas.bbox("all"))
        self.root.after_idle(self._sync_skill_header_positions)

    def _sync_skill_header_positions(self):
        if not self.skill_header_frame.winfo_exists() or not self.skill_row_controls:
            return
        header_x = self.skill_header_frame.winfo_rootx()
        positions = []
        header_height = 23
        for index, label in enumerate(self.skill_header_labels):
            control = self.skill_row_controls[index][0]
            x = control.winfo_rootx() - header_x
            width = max(1, control.winfo_width())
            label.configure(
                wraplength=0 if index == len(self.skill_header_labels) - 1 else width,
                anchor="center" if index == len(self.skill_header_labels) - 1 else "w",
            )
            header_height = max(header_height, label.winfo_reqheight())
            positions.append((label, x, width))
        self.skill_header_frame.configure(height=header_height)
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
        self.cooldown_values.append(0.0)
        self._refresh_skill_rows()
        self._save_settings()
        return True

    def remove_skill(self, index):
        if self.running or self.stopping or self.held_skill_keys or self.pending_release_keys:
            return False
        if len(self.enabled) <= 1 or not 0 <= index < len(self.enabled):
            return False

        focus_was_in_list = self.root.focus_get() in self.skill_rows_frame.winfo_children()
        for values in (
            self.enabled, self.skill_groups, self.skill_keys, self.cooldowns, self.skill_modes,
            self.skill_next_press_at, self.cooldown_values,
        ):
            values.pop(index)
        self._refresh_skill_rows()
        if focus_was_in_list:
            if len(self.enabled) > 1:
                self.remove_skill_buttons[min(index, len(self.enabled) - 1)].focus_set()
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
            f"Profile '{name}' đã tồn tại. Ghi đè?",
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
                "Profile chưa lưu",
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
            "Đổi tên profile",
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
            self._showerror("Tên đã tồn tại", f"Profile '{name}' đã tồn tại.", parent=self.root)
            return False

        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Profile chưa lưu",
                f"Lưu thay đổi của profile '{old_name}' trước khi đổi tên?\n\n"
                "Chọn Không để bỏ thay đổi hoặc Hủy để giữ nguyên tên.",
                parent=self.root,
            )
            if save_changes is None:
                return False
            if save_changes and not self._persist_profile(old_name):
                return False
            if not save_changes:
                self._apply_profile_data(old_name, self.profiles[old_name])

        profile = self.profiles.pop(old_name)
        self.profiles[name] = profile
        self.active_profile_name = name
        self.profile_name.set(name)
        self._refresh_profile_choices()
        profiles_saved = self._save_profiles()
        if not profiles_saved or not self._save_settings():
            self.profiles.pop(name, None)
            self.profiles[old_name] = profile
            self._apply_profile_data(old_name, profile)
            self._refresh_profile_choices()
            if profiles_saved and self._save_profiles():
                self._save_settings()
            return False

        self._set_status("Đã đổi tên profile thành: {name}", name=name)
        return True

    def load_selected_profile(self):
        if self.running:
            return False
        name = self.profile_name.get()
        profile = self.profiles.get(name)
        if not isinstance(profile, dict):
            self._showerror("Không tìm thấy profile", "Chọn một cấu hình đã lưu để nạp.", parent=self.root)
            return False

        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Profile chưa lưu",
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
        skills = self._load_skill_configs({"skills": profile.get("skills")})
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
            self._showerror("Không thể xóa", "Cần giữ lại ít nhất một profile.", parent=self.root)
            return False
        if not self._askyesno("Xóa profile", f"Xóa profile '{name}'?", parent=self.root):
            return False

        if name == self.active_profile_name and self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Profile chưa lưu",
                f"Lưu thay đổi của profile '{name}' trước khi xóa?\n\n"
                "Chọn Không để bỏ thay đổi hoặc Hủy để giữ profile.",
                parent=self.root,
            )
            if save_changes is None:
                return False
            if save_changes and not self._persist_profile(name):
                return False
            if not save_changes:
                self._apply_profile_data(name, self.profiles[name])

        deleted_profile = self.profiles.pop(name)
        previous_active_name = self.active_profile_name
        replacement_name = next(iter(self.profiles))
        if name == self.active_profile_name:
            self.active_profile_name = replacement_name
            self.profile_name.set(replacement_name)
        self._refresh_profile_choices()
        if not self._save_profiles():
            self.profiles[name] = deleted_profile
            self.active_profile_name = previous_active_name
            self.profile_name.set(previous_active_name)
            self._refresh_profile_choices()
            return False
        if name == previous_active_name:
            self._apply_profile_data(replacement_name, self.profiles[replacement_name])
            self._save_settings()
            self._set_status("Đã xóa profile {name}; đã nạp {replacement}", name=name, replacement=replacement_name)
        return True

    def _current_hotkey_specs(self):
        return {
            HOTKEY_TOGGLE: (self._canonical_text(self.toggle_modifier.get()), self.toggle_key.get()),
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
                        self.hotkey_events.put(("hotkey", int(message.wParam)))

                try:
                    command, requested_specs = self.hotkey_commands.get_nowait()
                except queue.Empty:
                    self.hotkey_stop_event.wait(0.01)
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
                        ("apply_failed", failure, requested_specs, previous_specs, restore_failure, registered.copy())
                    )
                else:
                    current_specs = requested_specs.copy()
                    self.hotkey_events.put(("applied", current_specs, registered.copy()))
        finally:
            for hotkey_id in registered:
                user32.UnregisterHotKey(None, hotkey_id)

    def _registration_error_text(self, hotkey_id, error_code, specs=None):
        active_specs = specs if specs is not None else self.hotkey_specs
        label = self._format_hotkey(active_specs[hotkey_id])
        if error_code == 1409:
            reason = "tổ hợp này đang được ứng dụng khác sử dụng"
        else:
            reason = f"Windows báo lỗi {error_code}: {ctypes.FormatError(error_code).strip()}"
        return f"Không đăng ký được {label}: {reason} · Dùng nút trong cửa sổ"

    def _update_hotkey_labels(self):
        toggle_label = self._format_hotkey(self.hotkey_specs[HOTKEY_TOGGLE])
        stop_label = self._format_hotkey(self.hotkey_specs[HOTKEY_STOP])
        toggle_text = "TẠM DỪNG" if self.running else "BẬT / TẠM DỪNG"
        self.toggle_button.configure(text=f"{self._tr(toggle_text)} · {toggle_label}")
        self.stop_button.configure(text=f"{self._tr('DỪNG NGAY')} · {stop_label}")

    def apply_hotkeys(self):
        requested_specs = self._current_hotkey_specs()
        if len(set(requested_specs.values())) != len(requested_specs):
            self._showerror(
                "Phím tắt bị trùng",
                "Hai hành động cần dùng các tổ hợp phím khác nhau.",
                parent=self.root,
            )
            return False

        self._set_status("Đang áp dụng phím tắt...")
        self.hotkey_commands.put(("apply", requested_specs.copy()))
        return True

    def _poll_hotkeys(self):
        while True:
            try:
                event = self.hotkey_events.get_nowait()
            except queue.Empty:
                break

            event_type = event[0]
            if event_type == "hotkey" and event[1] == HOTKEY_TOGGLE:
                self.toggle()
            elif event_type == "hotkey" and event[1] == HOTKEY_STOP:
                self.stop()

            elif event_type == "registered":
                self.registered_hotkeys = event[1]
                labels = ", ".join(self._format_hotkey(self.hotkey_specs[hotkey_id]) for hotkey_id in self.registered_hotkeys)
                self._set_status("Đã đăng ký phím tắt: {labels}", labels=labels)

            elif event_type == "registration_error":
                self.registered_hotkeys = []
                failure, specs = event[1], event[2]
                self._set_status(self._registration_error_text(*failure, specs))

            elif event_type == "applied":
                self.hotkey_specs, self.registered_hotkeys = event[1], event[2]
                self._update_hotkey_labels()
                if self._save_settings():
                    self._set_status("Đã áp dụng phím tắt mới")
                    self._showinfo("Đã cập nhật", "Phím tắt mới đã được áp dụng và lưu.", parent=self.root)
                else:
                    self._showerror(
                        "Không lưu được phím tắt",
                        "Phím tắt mới đang hoạt động nhưng chưa được lưu cho lần mở sau.",
                        parent=self.root,
                    )

            elif event_type == "apply_failed":
                failure, requested_specs, previous_specs, restore_failure, registered = event[1:]
                self.hotkey_specs = previous_specs
                self.registered_hotkeys = registered
                self._set_hotkey_vars(previous_specs)
                self._update_hotkey_labels()
                self._save_settings()
                self._set_status(self._registration_error_text(*failure, requested_specs))
                self._showerror("Không áp dụng được phím tắt", self.status.get(), parent=self.root)
                if restore_failure:
                    self._set_status(self._registration_error_text(*restore_failure, previous_specs))

        self.root.after(40, self._poll_hotkeys)

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def _set_run_configuration_locked(self, locked):
        for control, enabled_state in self.run_configuration_controls:
            control.configure(state=tk.DISABLED if locked else enabled_state)

    def auto_configure(self):
        enabled_slots = [index for index in range(len(self.enabled)) if self.enabled[index].get()]
        if not enabled_slots:
            self._showerror("Chưa chọn kỹ năng", "Hãy bật ít nhất một ô kỹ năng.", parent=self.root)
            return False

        keys = [self._canonical_text(self.skill_keys[index].get()) for index in enabled_slots]
        if len(set(keys)) != len(keys):
            self._showerror("Phím bị trùng", "Mỗi ô kỹ năng cần dùng một phím khác nhau.", parent=self.root)
            return False

        try:
            key_gap_ms = int(self.key_gap.get())
            cooldowns = [
                float(self.cooldowns[index].get().replace(",", "."))
                for index in enabled_slots
            ]
        except ValueError:
            self._showerror(
                "Thông số chưa hợp lệ",
                "Kiểm tra khoảng nghỉ giữa phím và các hồi chiêu đã nhập.",
                parent=self.root,
            )
            return False

        if not 20 <= key_gap_ms <= 1000:
            self._showerror(
                "Khoảng nghỉ chưa hợp lệ",
                "Khoảng nghỉ giữa các phím phải nằm trong khoảng 20 đến 1000 ms.",
                parent=self.root,
            )
            return False
        if any(not math.isfinite(value) or not 0 <= value <= 3600 for value in cooldowns):
            self._showerror(
                "Hồi chiêu chưa hợp lệ",
                "Nhập thời gian hồi chiêu từ 0 đến 3600 giây.",
                parent=self.root,
            )
            return False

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
            suggested_interval = math.ceil(required_ms / AUTO_INTERVAL_ROUNDING_MS) * AUTO_INTERVAL_ROUNDING_MS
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

        self._save_settings()
        self._set_status(summary_template, **summary_values)
        self._showinfo("Cấu hình tự động", self.status.get(), parent=self.root)
        return True

    def reset_defaults(self):
        if self.running:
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
        self.game_choice.set(Path(self.game_path).name if self.game_path else self._tr("Chưa chọn game"))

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
        self.game_path = target
        self._render_game_choice()
        self._save_settings()

    def _pick_game_path(self):
        dialog = tk.Toplevel(self.root)
        dialog.title(self._tr("Chọn game"))
        dialog.transient(self.root)
        dialog.minsize(380, 275)
        dialog.geometry("460x310")
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)
        result = ""
        candidates = []
        rows = {}
        query = tk.StringVar(master=dialog)
        summary = tk.StringVar(master=dialog)
        search_frame = ttk.Frame(dialog, padding=(12, 12, 12, 0))
        search_frame.grid(row=0, column=0, sticky="ew")
        ttk.Label(search_frame, text=self._tr("Tìm")).pack(side="left", padx=(0, 8))
        search = ttk.Entry(search_frame, textvariable=query)
        search.pack(side="left", fill="x", expand=True)
        table_frame = ttk.Frame(dialog, padding=(12, 8, 12, 0))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        table = ttk.Treeview(table_frame, columns=("window", "exe"), show="headings", selectmode="browse")
        table.heading("window", text=self._tr("Cửa sổ đang mở"))
        table.heading("exe", text="EXE")
        table.column("window", width=250, minwidth=130)
        table.column("exe", width=145, minwidth=90)
        table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        table.configure(yscrollcommand=scroll.set)
        ttk.Label(dialog, textvariable=summary, wraplength=345).grid(
            row=2, column=0, sticky="ew", padx=12, pady=(6, 0)
        )
        actions = ttk.Frame(dialog, padding=(12, 8, 12, 12))
        actions.grid(row=3, column=0, sticky="ew")
        actions.columnconfigure(2, weight=1)

        def selection_changed(_event=None):
            selected = table.selection()
            row = rows.get(selected[0]) if selected else None
            accept.state(["!disabled"] if row else ["disabled"])
            if row:
                same_label = sum(
                    item.title == row.title and Path(item.path).name == Path(row.path).name
                    for item in rows.values()
                )
                summary.set(row.path if same_label > 1 else "")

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
                    previous.handle, previous.pid, previous.path
                ):
                    table.selection_set(key)
                    table.focus(key)
                    table.see(key)
            empty = "Không tìm thấy cửa sổ phù hợp." if candidates and terms else "Không có cửa sổ phù hợp."
            summary.set("" if rows else self._tr(empty))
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
                    summary.set(self._tr("Cửa sổ đã thay đổi. Hãy chọn lại."))
            return "break"

        def browse():
            path = filedialog.askopenfilename(
                title=self._tr("Chọn tệp EXE của game"),
                filetypes=[(self._tr("Tệp thực thi"), "*.exe")],
                parent=dialog,
            )
            if path:
                finish(path)

        def double_click(event):
            if table.identify_row(event.y) in table.selection():
                return choose()
            return None

        ttk.Button(actions, text=self._tr("Làm mới"), command=refresh).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(actions, text=self._tr("Chọn tệp EXE"), command=browse).grid(row=0, column=1)
        ttk.Button(actions, text=self._tr("Hủy"), command=dialog.destroy).grid(row=0, column=3, padx=(0, 6))
        accept = ttk.Button(actions, text=self._tr("Chọn"), command=choose)
        accept.grid(row=0, column=4)
        query.trace_add("write", render_rows)
        search.bind("<Down>", select_first)
        table.bind("<<TreeviewSelect>>", selection_changed)
        table.bind("<Return>", choose)
        table.bind("<Double-Button-1>", double_click)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        refresh()
        dialog.wait_visibility()
        dialog.grab_set()
        search.focus_set()
        self.root.wait_window(dialog)
        return result

    def _is_target_foreground(self, foreground_path):
        return bool(self.game_path and normalize_game_path(foreground_path) == self.game_path)

    def start(self):
        if self.stopping or self.closing or self.choosing_game:
            return
        if not self.game_path:
            self._showerror("Chưa chọn game", "Hãy chọn cửa sổ hoặc tệp EXE của game.", parent=self.root)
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
            self._showerror("Giá trị chưa hợp lệ", "Khoảng cách phải là số nguyên từ 100 đến 10000 ms.", parent=self.root)
            return
        if not 100 <= interval_ms <= 10000:
            self._showerror("Giá trị chưa hợp lệ", "Khoảng cách phải nằm trong khoảng 100 đến 10000 ms.", parent=self.root)
            return
        try:
            key_gap_ms = int(self.key_gap.get())
        except ValueError:
            self._showerror("Giá trị chưa hợp lệ", "Khoảng cách giữa các phím phải là số nguyên từ 20 đến 1000 ms.", parent=self.root)
            return
        if not 20 <= key_gap_ms <= 1000:
            self._showerror("Giá trị chưa hợp lệ", "Khoảng cách giữa các phím phải nằm trong khoảng 20 đến 1000 ms.", parent=self.root)
            return

        enabled_slots = [index for index in range(len(self.enabled)) if self.enabled[index].get()]
        if not enabled_slots:
            self._showerror("Chưa chọn kỹ năng", "Hãy bật ít nhất một ô kỹ năng.", parent=self.root)
            return
        skills = [self.skill_keys[index].get() for index in enabled_slots]
        if len(set(skills)) != len(skills):
            self._showerror("Phím bị trùng", "Mỗi ô kỹ năng cần dùng một phím khác nhau.", parent=self.root)
            return

        cooldown_values = [0.0 for _ in self.enabled]
        for index in enabled_slots:
            try:
                cooldown = float(self.cooldowns[index].get().replace(",", "."))
            except ValueError:
                self._showerror("Hồi chiêu chưa hợp lệ", "Nhập thời gian hồi chiêu từ 0 đến 3600 giây.", parent=self.root)
                return
            if not math.isfinite(cooldown) or not 0 <= cooldown <= 3600:
                self._showerror("Hồi chiêu chưa hợp lệ", "Nhập thời gian hồi chiêu từ 0 đến 3600 giây.", parent=self.root)
                return
            cooldown_values[index] = cooldown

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
            text=f"TẠM DỪNG · {self._format_hotkey(self.hotkey_specs[HOTKEY_TOGGLE])}",
            bg="#77b79a",
            activebackground="#8bcaac",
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
                text=f"BẬT / TẠM DỪNG · {self._format_hotkey(self.hotkey_specs[HOTKEY_TOGGLE])}",
                bg="#d9a441",
                activebackground="#edbd59",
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
            enabled_slots = [index for index in range(len(self.enabled)) if self.enabled[index].get()]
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

            now = time.monotonic()
            active_slots = [slot for slot in enabled_slots if slot not in self.held_skill_keys]
            waiting_slots = [slot for slot in active_slots if slot not in self.dispatch_batch_slots]
            if waiting_slots:
                remaining = min(self.skill_next_press_at[slot] - now for slot in waiting_slots)
                delay_ms = max(1, math.ceil(max(0, remaining) * 1000))
            else:
                delay_ms = self.interval_ms
            if active_slots and not self.pending_skill_slots and not any(
                self.skill_next_press_at[slot] <= now for slot in active_slots
            ):
                remaining = min(self.skill_next_press_at[slot] - now for slot in active_slots)
                self._set_status("Đang chạy · Tất cả kỹ năng đang hồi ({remaining:.1f}s)", remaining=remaining)
            if self.held_skill_keys:
                delay_ms = min(delay_ms, 100)
        else:
            self._set_runtime_state("waiting")
            if self.held_skill_keys:
                self._release_held_skills(show_errors=False)
            if foreground_path:
                foreground_name = Path(foreground_path).name
                self._set_status("Đang chờ game · Cửa sổ hiện tại: {window}", window=foreground_name)
            else:
                self._set_status("Đang chờ game · Không đọc được cửa sổ hiện tại")
            delay_ms = min(self.interval_ms, 250)

        self.after_id = self.root.after(delay_ms, self._tick)

    def _dispatch_next_skill(self):
        self.dispatch_after_id = None
        if not self.running:
            return

        if not self._is_target_foreground(foreground_process_path()):
            self._set_runtime_state("waiting")
            self._release_held_skills()
            self.pending_skill_slots.clear()
            self.dispatch_batch_slots.clear()
            self.dispatch_batch_total = 0
            self.dispatch_batch_sent = 0
            self._set_status("Đang chờ game · Hãy đưa game đã chọn lên trước")
            return

        self._set_runtime_state("running")
        while self.pending_skill_slots:
            slot = self.pending_skill_slots.pop(0)
            if not self.enabled[slot].get():
                self.dispatch_batch_slots.discard(slot)
                self.dispatch_batch_total -= 1
                continue
            key = self._canonical_text(self.skill_keys[slot].get())
            hold = self._canonical_text(self.skill_modes[slot].get()) == "Giữ"
            try:
                press_key(key)
                self.held_skill_keys[slot] = key
                if not hold:
                    time.sleep(KEY_PRESS_HOLD_SECONDS)
                    release_key(key)
                    self.held_skill_keys.pop(slot, None)
            except (OSError, ValueError) as error:
                self.stop()
                self._showerror("Không gửi được phím", str(error), parent=self.root)
                return

            now = time.monotonic()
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

    def _finish_dispatch_batch(self, now):
        self.dispatch_batch_slots.clear()
        self.dispatch_batch_total = 0
        self.dispatch_batch_sent = 0
        if self.after_id is None:
            # A synchronous dispatch inside _tick will be scheduled by _tick.
            return
        remaining = min(
            (self.skill_next_press_at[slot] - now for slot, enabled in enumerate(self.enabled)
             if enabled.get() and slot not in self.held_skill_keys),
            default=self.interval_ms / 1000,
        )
        delay_ms = max(1, math.ceil(max(0, remaining) * 1000))
        if self.held_skill_keys:
            delay_ms = min(delay_ms, 100)
        self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(delay_ms, self._tick)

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
        if self._profile_has_unsaved_changes():
            save_changes = self._askyesnocancel(
                "Profile chưa lưu",
                f"Lưu thay đổi của profile '{self.active_profile_name}' trước khi thoát?\n\n"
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
                    self._apply_profile_data(self.active_profile_name, saved_profile)

        self.stop()
        if self.pending_release_keys:
            return
        while not self._save_settings():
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
        self.hotkey_stop_event.set()
        self.hotkey_thread.join(timeout=1)
        self.root.destroy()


def main():
    root = tk.Tk()
    SkillController(root)
    root.mainloop()


if __name__ == "__main__":
    main()