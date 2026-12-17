import json
import os
import tempfile
import tkinter as tk
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import auto_skill as app


class ProfileSafetyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, {"APPDATA": directory.name}))
        stack.enter_context(patch.object(app.portable_update, "PREVIEW_TAG", None))
        stack.enter_context(patch.object(app.SkillController, "_hotkey_worker", lambda *_: None))
        stack.enter_context(patch.object(app.SkillController, "_poll_hotkeys", lambda *_: None))
        stack.enter_context(
            patch.object(
                app.user32, "SendInput", side_effect=AssertionError("Native input blocked")
            )
        )
        stack.enter_context(
            patch.object(
                app.user32, "RegisterHotKey", side_effect=AssertionError("Native hotkeys blocked")
            )
        )
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk is unavailable: {error}")
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.root.update_idletasks)
        folder = Path(directory.name) / "DiabloSkillController"
        folder.mkdir()
        self.settings_path = folder / "settings.json"
        self.profiles_path = folder / "profiles.json"

    @staticmethod
    def profile(key, interval):
        return {
            "skills": [{"key": key, "enabled": True, "mode": "Bấm", "cooldown": "0"}],
            "interval": str(interval),
            "key_gap": "80",
        }

    def write_profiles(self, *, active=None):
        data = {"profiles": {"Arcade": self.profile("1", 1234), "Boss": self.profile("2", 2345)}}
        if active is not None:
            data["active"] = active
        self.profiles_path.write_text(json.dumps(data), encoding="utf-8")
        return data

    def write_settings(self, name, *, interval=1500):
        data = {**self.profile("3", interval), "active_profile": name, "language": "en"}
        self.settings_path.write_text(json.dumps(data), encoding="utf-8")

    def open_controller(self, *, another=False):
        window = tk.Toplevel(self.root) if another else self.root
        controller = app.SkillController(window)
        controller.registered_hotkeys = list(controller.hotkey_specs)
        self.root.update_idletasks()
        return controller

    def assert_profile(self, controller, name, key, interval):
        self.assertEqual(controller.active_profile_name, name)
        self.assertEqual(controller.profile_name.get(), name)
        self.assertEqual(controller.skill_keys[0].get(), key)
        self.assertEqual(controller.interval.get(), str(interval))

    def test_profiles_only_restore_uses_saved_active_and_preserves_presets(self):
        data = self.write_profiles(active="Boss")
        controller = self.open_controller()

        self.assert_profile(controller, "Boss", "2", 2345)
        self.assertFalse(controller._profile_has_unsaved_changes())
        self.assertTrue(controller.save_selected_profile())
        saved = json.loads(self.profiles_path.read_bytes())
        self.assertEqual(saved["profiles"]["Arcade"], data["profiles"]["Arcade"])
        self.assertEqual(saved["profiles"]["Boss"]["interval"], "2345")

    def test_mismatched_settings_draft_does_not_replace_saved_active_profile(self):
        self.write_profiles(active="Boss")
        self.write_settings("Arcade")
        controller = self.open_controller()

        self.assert_profile(controller, "Boss", "2", 2345)
        self.assertEqual(controller.language, "en")
        self.assertFalse(controller._profile_has_unsaved_changes())

    def test_valid_matching_settings_keep_the_current_draft(self):
        self.write_profiles(active="Arcade")
        self.write_settings("Arcade")
        controller = self.open_controller()

        self.assert_profile(controller, "Arcade", "3", 1500)
        self.assertTrue(controller._profile_has_unsaved_changes())

    def test_metadata_only_settings_do_not_hide_matching_preset(self):
        self.write_profiles(active="Boss")
        metadata = {"active_profile": "Boss", "language": "en", "skills": [None, 17]}
        self.settings_path.write_text(json.dumps(metadata), encoding="utf-8")
        controller = self.open_controller()

        self.assert_profile(controller, "Boss", "2", 2345)
        self.assertEqual(controller.language, "en")
        self.assertFalse(controller._profile_has_unsaved_changes())

    def test_partial_legacy_timing_keeps_saved_skills(self):
        self.write_profiles(active="Boss")
        metadata = {"active_profile": "Boss", "interval": "700"}
        self.settings_path.write_text(json.dumps(metadata), encoding="utf-8")
        controller = self.open_controller()

        self.assert_profile(controller, "Boss", "2", 700)

    def test_named_legacy_arrays_override_unusable_modern_skills(self):
        self.write_profiles(active="Boss")
        for rows in ([], [{"key": "5"}, {}]):
            with self.subTest(rows=rows):
                settings = {"active_profile": "Boss", "skills": rows, "skill_keys": ["4"]}
                self.settings_path.write_text(json.dumps(settings), encoding="utf-8")
                controller = self.open_controller(another=True)
                self.assert_profile(controller, "Boss", "4", 2345)
                self.assertEqual(len(controller.skill_keys), app.DEFAULT_SKILL_COUNT)

    def test_unusable_skill_drafts_do_not_displace_a_named_preset(self):
        self.write_profiles(active="Boss")
        for rows in (
            {"skills": []},
            {"cooldowns": []},
            {"skills": [{}]},
            {"skills": [{"key": "4"}, {}]},
            {"enabled": [True]},
            {"cooldowns": [1]},
            {"skill_keys": ["4", None]},
        ):
            with self.subTest(rows=rows):
                settings = {"active_profile": "Boss", **rows}
                self.settings_path.write_text(json.dumps(settings), encoding="utf-8")
                controller = self.open_controller(another=True)
                self.assert_profile(controller, "Boss", "2", 2345)
                self.assertEqual(len(controller.skill_keys), 1)
                self.assertFalse(controller._profile_has_unsaved_changes())

    def test_first_run_without_preset_still_loads_partial_legacy_settings(self):
        settings = {"enabled": [False], "cooldowns": [1]}
        self.settings_path.write_text(json.dumps(settings), encoding="utf-8")
        controller = self.open_controller()

        self.assertEqual(len(controller.skill_keys), app.DEFAULT_SKILL_COUNT)
        self.assertEqual(controller.skill_keys[0].get(), "1")
        self.assertFalse(controller.enabled[0].get())
        self.assertEqual(float(controller.cooldowns[0].get()), 1)

    def test_valid_disabled_skill_draft_is_not_replaced_by_saved_preset(self):
        self.write_profiles(active="Boss")
        settings = {"active_profile": "Boss", **self.profile("4", 700)}
        settings["skills"][0]["enabled"] = False
        self.settings_path.write_text(json.dumps(settings), encoding="utf-8")
        controller = self.open_controller()
        self.assert_profile(controller, "Boss", "4", 700)
        self.assertFalse(controller.enabled[0].get())

    def test_legacy_profiles_without_active_marker_keep_matching_settings_draft(self):
        self.write_profiles()
        self.write_settings("Boss")
        controller = self.open_controller()

        self.assert_profile(controller, "Boss", "3", 1500)
        self.assertTrue(controller._profile_has_unsaved_changes())

    def test_deleted_active_name_in_old_settings_uses_surviving_preset(self):
        self.write_profiles()
        self.write_settings("Deleted")
        controller = self.open_controller()

        self.assert_profile(controller, "Arcade", "1", 1234)
        self.assertFalse(controller._profile_has_unsaved_changes())

    def test_active_delete_when_settings_are_stale_keeps_profiles_and_entire_draft(self):
        before_profiles = self.write_profiles(active="Arcade")
        self.write_settings("Arcade")
        controller = self.open_controller()
        self.write_settings("Arcade", interval=1550)
        external_settings = self.settings_path.read_bytes()

        with (
            patch.object(controller, "_askyesno", return_value=True),
            patch.object(
                controller, "_save_profiles", wraps=controller._save_profiles
            ) as save_profiles,
        ):
            self.assertFalse(controller.delete_selected_profile())
        save_profiles.assert_not_called()
        self.assert_profile(controller, "Arcade", "3", 1500)
        self.assertTrue(controller._profile_has_unsaved_changes())
        self.assertEqual(controller._settings_save_failure, "stale")
        self.assertIn("Settings changed outside", controller.status.get())
        self.assertEqual(json.loads(self.profiles_path.read_bytes()), before_profiles)
        self.assertEqual(self.settings_path.read_bytes(), external_settings)

        reopened = self.open_controller(another=True)
        self.assert_profile(reopened, "Arcade", "3", 1550)

    def test_active_delete_restores_settings_if_profiles_cannot_be_written(self):
        self.write_profiles(active="Arcade")
        self.write_settings("Arcade")
        controller = self.open_controller()
        self.assertTrue(controller._save_settings())
        before = self.settings_path.read_bytes()
        profiles_before = self.profiles_path.read_bytes()
        write_json = app._write_json_atomically

        def fail_profiles(path, data):
            if path == self.profiles_path:
                raise PermissionError("test profile lock")
            return write_json(path, data)

        with (
            patch.object(controller, "_askyesno", return_value=True),
            patch.object(app, "_write_json_atomically", side_effect=fail_profiles),
        ):
            self.assertFalse(controller.delete_selected_profile())
        self.assert_profile(controller, "Arcade", "3", 1500)
        self.assertEqual(self.settings_path.read_bytes(), before)
        self.assertEqual(self.profiles_path.read_bytes(), profiles_before)
        self.assertIn("Could not save profile", controller.status.get())

    def test_active_delete_reports_failed_compensation_and_preserves_external_settings(self):
        self.write_profiles(active="Arcade")
        self.write_settings("Arcade")
        controller = self.open_controller()
        profiles_before = self.profiles_path.read_bytes()

        def fail_profiles_with_concurrent_save():
            self.write_settings("Boss", interval=2020)
            return False

        with (
            patch.object(controller, "_askyesno", return_value=True),
            patch.object(
                controller, "_save_profiles", side_effect=fail_profiles_with_concurrent_save
            ),
        ):
            self.assertFalse(controller.delete_selected_profile())
        self.assert_profile(controller, "Arcade", "3", 1500)
        self.assertEqual(self.profiles_path.read_bytes(), profiles_before)
        self.assertEqual(json.loads(self.settings_path.read_bytes())["interval"], "2020")
        self.assertIn("Could not restore settings", controller.status.get())
        self.assertIn("Reopen", controller.status.get())

        reopened = self.open_controller(another=True)
        self.assert_profile(reopened, "Arcade", "1", 1234)

    def test_invalid_cooldown_prevents_save_and_save_as(self):
        self.write_profiles(active="Arcade")
        controller = self.open_controller()
        before = self.profiles_path.read_bytes()
        controller.cooldowns[0].set("30s")

        self.assertTrue(controller._profile_has_unsaved_changes())
        with (
            patch.object(controller, "_show_field_error") as error,
            patch.object(controller, "_askstring", return_value="Draft"),
        ):
            self.assertFalse(controller.save_selected_profile())
            self.assertFalse(controller.save_profile_as())
        self.assertEqual(error.call_count, 2)
        self.assertEqual(controller.cooldowns[0].get(), "30s")
        self.assertEqual(self.profiles_path.read_bytes(), before)
        self.assertFalse(self.settings_path.exists())

    def test_reopened_invalid_draft_cannot_run_at_default_cooldown(self):
        self.write_profiles(active="Arcade")
        controller = self.open_controller()
        controller.cooldowns[0].set("30s")
        self.assertTrue(controller._save_settings())
        reopened = self.open_controller(another=True)

        self.assertEqual(reopened.cooldowns[0].get(), "30s")
        self.assertTrue(reopened._profile_has_unsaved_changes())
        fixture = self.settings_path.parent / "fixture.exe"
        fixture.touch()
        reopened.game_path = app.normalize_game_path(str(fixture))
        with (
            patch.object(reopened, "_show_field_error") as error,
            patch.object(reopened, "_tick") as tick,
        ):
            reopened.start()
        error.assert_called_once()
        tick.assert_not_called()
        self.assertFalse(reopened.running)

    def test_repairing_bad_saved_cooldown_to_zero_counts_as_a_change(self):
        data = self.write_profiles(active="Arcade")
        data["profiles"]["Arcade"]["skills"][0]["cooldown"] = "bad"
        self.profiles_path.write_text(json.dumps(data), encoding="utf-8")
        controller = self.open_controller()

        self.assertEqual(controller.cooldowns[0].get(), "bad")
        self.assertFalse(controller._profile_has_unsaved_changes())
        controller.cooldowns[0].set("0")
        self.assertTrue(controller._profile_has_unsaved_changes())

    def test_out_of_range_numeric_cooldown_is_preserved_and_cannot_start(self):
        self.write_profiles(active="Boss")
        settings = {"active_profile": "Boss", **self.profile("2", 2345)}
        settings["skills"][0]["cooldown"] = 3601
        self.settings_path.write_text(json.dumps(settings), encoding="utf-8")
        controller = self.open_controller()
        self.assertEqual(controller.cooldowns[0].get(), "3601")
        self.assertTrue(controller._profile_has_unsaved_changes())
        fixture = self.settings_path.parent / "fixture.exe"
        fixture.touch()
        controller.game_path = app.normalize_game_path(str(fixture))
        with (
            patch.object(controller, "_show_field_error") as error,
            patch.object(controller, "_tick") as tick,
        ):
            controller.start()
        error.assert_called_once()
        tick.assert_not_called()
        self.assertFalse(controller.running)
