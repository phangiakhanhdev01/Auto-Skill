import ctypes
import os
import unittest
from unittest.mock import patch

import auto_skill as app


class WindowEnumerationTests(unittest.TestCase):
    def test_refresh_lists_visible_named_accessible_external_windows(self):
        def enumerate_windows(callback, data):
            for handle in range(10, 16):
                callback(handle, data)
            return True

        def window_pid(handle, output):
            ctypes.cast(output, ctypes.POINTER(app.wintypes.DWORD))[0] = (
                os.getpid() if handle == 13 else handle
            )
            return 1

        def window_title(handle, output, capacity):
            output.value = {
                10: "Zeta",
                11: "Hidden",
                12: "",
                13: "Auto Skill",
                14: "Denied",
                15: "Alpha",
            }[handle]
            return len(output.value)

        with (
            patch.object(app.user32, "EnumWindows", enumerate_windows),
            patch.object(app.user32, "IsWindowVisible", lambda handle: handle != 11),
            patch.object(app.user32, "GetWindowThreadProcessId", window_pid),
            patch.object(app.user32, "GetWindowTextW", window_title),
            patch.object(
                app, "process_executable", lambda pid: "" if pid == 14 else r"c:\games\sample.exe"
            ),
        ):
            items = app.list_game_windows()
        self.assertEqual([(row.title, row.pid) for row in items], [("Alpha", 15), ("Zeta", 10)])

    def test_stale_window_cannot_change_target(self):
        listed = app.GameWindow(42, 123, "Example", r"c:\games\sample.exe")
        with patch.object(app, "read_game_window", return_value=listed):
            self.assertEqual(app.resolve_game_window(listed), listed.path)
        replaced = listed._replace(pid=456)
        with patch.object(app, "read_game_window", return_value=replaced):
            self.assertEqual(app.resolve_game_window(listed), "")
        with patch.object(app, "read_game_window", return_value=None):
            self.assertEqual(app.resolve_game_window(listed), "")
