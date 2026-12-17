import unittest

import auto_skill as app


class TargetBoundaryTests(unittest.TestCase):
    def test_requires_explicit_absolute_executable(self):
        for value in (None, "example.exe", r"C:\Games\example.bat", ""):
            self.assertEqual(app.normalize_game_path(value), "")
        self.assertEqual(app.normalize_game_path(r"C:\Games\Example.EXE"), r"c:\games\example.exe")

    def test_matches_full_path_only(self):
        controller = object.__new__(app.SkillController)
        controller.game_path = r"c:\games\sample.exe"
        self.assertTrue(controller._is_target_foreground(r"C:\GAMES\SAMPLE.EXE"))
        self.assertFalse(controller._is_target_foreground(r"C:\Other\sample.exe"))
        self.assertFalse(controller._is_target_foreground(""))
        controller.game_path = ""
        self.assertFalse(controller._is_target_foreground(""))
