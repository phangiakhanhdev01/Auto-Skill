import copy
import io
import json
import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from contextlib import closing
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import Mock, patch

import auto_skill as app
from tests.tk_helpers import destroy_tk_root


class PureLogicTests(unittest.TestCase):
    def test_skill_configs_validate_saved_values(self):
        configs = app.SkillController._load_skill_configs(
            {
                "skills": [
                    {"key": "F1", "enabled": False, "cooldown": "1,5", "mode": "Giữ"},
                    {"key": "invalid", "enabled": "no", "cooldown": "nan", "mode": "unknown"},
                    None,
                ]
            }
        )

        self.assertEqual(len(configs), 2)
        self.assertEqual(
            configs[0],
            {
                "enabled": False,
                "group": app.KEY_TO_GROUP["F1"],
                "key": "F1",
                "cooldown": "1.5",
                "mode": "Giữ",
            },
        )
        self.assertEqual(configs[1]["key"], "1")
        self.assertEqual(configs[1]["cooldown"], "0")
        self.assertEqual(configs[1]["mode"], "Bấm")

    def test_legacy_settings_are_migrated_and_bounded(self):
        configs = app.SkillController._load_skill_configs(
            {
                "enabled": [False, True],
                "skill_keys": ["invalid", "F2"],
                "cooldowns": ["-1", "3601"],
            }
        )

        self.assertEqual(len(configs), app.DEFAULT_SKILL_COUNT)
        self.assertEqual(configs[0]["key"], "0")
        self.assertFalse(configs[0]["enabled"])
        self.assertEqual(configs[0]["cooldown"], "0")
        self.assertEqual(configs[1]["key"], "F2")
        self.assertEqual(configs[1]["cooldown"], "0")

    def test_skill_config_count_is_limited_to_available_bindings(self):
        configs = app.SkillController._load_skill_configs(
            {"skills": [{"key": "1"}] * (len(app.KEY_BINDINGS) + 20)}
        )

        self.assertEqual(len(configs), len(app.KEY_BINDINGS))

    def test_profile_signature_normalizes_numbers_and_defaults(self):
        first = {"skills": [{"key": "1", "cooldown": "1.0"}], "interval": "1000"}
        second = {"skills": [{"key": "1", "cooldown": "1"}], "interval": 1000, "key_gap": "80"}

        self.assertEqual(
            app.SkillController._profile_signature(first),
            app.SkillController._profile_signature(second),
        )

    def test_settings_loader_handles_missing_invalid_and_non_object_json(self):
        controller = object.__new__(app.SkillController)
        with tempfile.TemporaryDirectory() as directory:
            controller.settings_path = Path(directory) / "settings.json"
            self.assertEqual(controller._load_settings(), {})
            controller.settings_path.write_text("not json", encoding="utf-8")
            self.assertEqual(controller._load_settings(), {})
            controller.settings_path.write_text("[]", encoding="utf-8")
            self.assertEqual(controller._load_settings(), {})
            controller.settings_path.write_text('{"language": "en"}', encoding="utf-8")
            self.assertEqual(controller._load_settings(), {"language": "en"})

    def test_profile_loader_filters_invalid_records(self):
        controller = object.__new__(app.SkillController)
        with tempfile.TemporaryDirectory() as directory:
            controller.profiles_path = Path(directory) / "profiles.json"
            self.assertEqual(controller._load_profiles(), {})
            controller.profiles_path.write_text("{bad", encoding="utf-8")
            self.assertEqual(controller._load_profiles(), {})
            controller.profiles_path.write_text(
                json.dumps({"profiles": {"  Good  ": {"skills": []}, "": {}, "Bad": "profile"}}),
                encoding="utf-8",
            )
            self.assertEqual(controller._load_profiles(), {"Good": {"skills": []}})

    def test_legacy_non_list_values_fall_back_to_defaults(self):
        self.assertEqual(
            app.SkillController._load_skill_configs(
                {"enabled": None, "skill_keys": {"0": "2"}, "cooldowns": 3}
            ),
            app.SkillController._load_skill_configs({}),
        )

    def test_profile_save_preserves_unreadable_or_corrupt_source(self):
        controller = object.__new__(app.SkillController)
        controller.active_profile_name = "Default"
        controller.profiles = {"Default": {}}
        controller._set_status = lambda *args, **kwargs: None
        with tempfile.TemporaryDirectory() as directory:
            controller.profiles_path = Path(directory) / "profiles.json"
            for payload in (b"{", bytes([255]), b"[]", b'{"profiles": []}'):
                with self.subTest(payload=payload):
                    controller.profiles_path.write_bytes(payload)
                    self.assertEqual(controller._load_profiles(), {})
                    self.assertFalse(controller._save_profiles())
                    self.assertEqual(controller.profiles_path.read_bytes(), payload)
            payload = b'{"profiles": {"Good": {}}}'
            controller.profiles_path.write_bytes(payload)
            with patch.object(Path, "read_bytes", side_effect=PermissionError("locked")):
                self.assertEqual(controller._load_profiles(), {})
            self.assertFalse(controller._save_profiles())
            self.assertEqual(controller.profiles_path.read_bytes(), payload)
            controller.profiles_path.unlink()
            self.assertEqual(controller._load_profiles(), {})
            self.assertTrue(controller._save_profiles())

    def test_profile_save_refuses_stale_snapshot_after_another_instance_saves(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text('{"profiles": {"Old": {}}}', encoding="utf-8")
            first, second = (object.__new__(app.SkillController) for _ in range(2))
            for controller in (first, second):
                controller.profiles_path = path
                controller.active_profile_name = "Old"
                controller._set_status = Mock()
                controller.profiles = controller._load_profiles()
            second.profiles["New"] = {}
            self.assertTrue(second._save_profiles())
            updated = path.read_bytes()
            first.profiles["Old"]["key_gap"] = "100"
            self.assertFalse(first._save_profiles())
            self.assertEqual(path.read_bytes(), updated)
            first._set_status.assert_called_once()

    def test_profile_save_serializes_two_instances_during_atomic_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            first, second = (object.__new__(app.SkillController) for _ in range(2))
            for controller in (first, second):
                controller.profiles_path = path
                controller.active_profile_name = "New"
                controller._set_status = Mock()
                controller.profiles = controller._load_profiles()
            first.profiles["New"] = {}
            second.profiles["Other"] = {}
            write = app._write_json_atomically

            def interleave(path, data):
                with patch.object(app, "_write_json_atomically", write):
                    self.assertFalse(second._save_profiles())
                    return write(path, data)

            with patch.object(app, "_write_json_atomically", side_effect=interleave):
                self.assertTrue(first._save_profiles())
            self.assertEqual(first._load_profiles(), {"New": {}})

    def test_profile_signature_handles_overflowed_json_exponents(self):
        profile = json.loads('{"interval": 1e999, "key_gap": -1e999}')
        signature = app.SkillController._profile_signature(profile)
        self.assertEqual(
            signature,
            app.SkillController._profile_signature({"interval": "inf", "key_gap": "-inf"}),
        )

    def test_saved_choice_rejects_unknown_values(self):
        self.assertEqual(
            app.SkillController._saved_choice({"language": "xx"}, "language", "vi", ("vi", "en")),
            "vi",
        )

    def test_translation_round_trips_and_formats_templates(self):
        controller = object.__new__(app.SkillController)
        controller.language = "en"

        self.assertEqual(controller._tr("CẤU HÌNH"), "PROFILE")
        self.assertEqual(
            controller._tr("Đã lưu profile: {name}", name="Raid"), "Saved profile: Raid"
        )
        self.assertEqual(
            controller._tr("Hồ sơ 'Raid' đã tồn tại."), "Profile 'Raid' already exists."
        )

        controller.language = "vi"
        self.assertEqual(controller._tr("PROFILE"), "CẤU HÌNH")
        self.assertEqual(
            controller._tr("Saved profile: {name}", name="Raid"), "Đã lưu profile: Raid"
        )

    def test_hotkey_formatting_uses_canonical_modifiers(self):
        self.assertEqual(app.SkillController._format_hotkey(("Ctrl+Alt", "F6")), "Ctrl+Alt+F6")
        self.assertEqual(app.SkillController._format_hotkey(("Không", "F7")), "F7")


class AtomicJsonTests(unittest.TestCase):
    def test_atomic_write_replaces_existing_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text('{"old": true}', encoding="utf-8")

            app._write_json_atomically(path, {"new": True})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"new": True})
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])

    def test_atomic_write_failure_preserves_existing_file_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            original = '{"profiles": {"kept": true}}'
            path.write_text(original, encoding="utf-8")

            with patch.object(app.os, "fsync", side_effect=OSError("disk full")):  # noqa: SIM117
                with self.assertRaises(OSError):
                    app._write_json_atomically(path, {"profiles": {"lost": True}})

            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])


class Win32BoundaryTests(unittest.TestCase):
    def test_key_input_builds_keyboard_and_mouse_events(self):
        keyboard = app._key_input("A")
        mouse = app._key_input("Chuột X1")

        self.assertEqual(keyboard.type, app.INPUT_KEYBOARD)
        self.assertEqual(keyboard.union.ki.wVk, app.KEY_BINDINGS["A"][1])
        self.assertEqual(mouse.type, app.INPUT_MOUSE)
        self.assertEqual(mouse.union.mi.dwFlags, app.MOUSEEVENTF_XDOWN)
        self.assertEqual(mouse.union.mi.mouseData, app.XBUTTON1)
        self.assertEqual(app._key_input("A", key_up=True).union.ki.dwFlags, app.KEYEVENTF_KEYUP)

    def test_key_input_rejects_unknown_key(self):
        with self.assertRaisesRegex(ValueError, "Không nhận diện được phím"):
            app._key_input("not a key")

    def test_send_input_success_and_blocked_input(self):
        event = app._key_input("A")
        with patch.object(app.user32, "SendInput", return_value=1) as send_input:
            app._send_input_event(event, "failure")
        send_input.assert_called_once()

        with (
            patch.object(app.user32, "SendInput", return_value=0),
            patch.object(app.ctypes, "get_last_error", return_value=0),
        ):  # noqa: SIM117
            with self.assertRaisesRegex(OSError, "blocked"):
                app._send_input_event(event, "blocked")

    def test_send_input_uses_windows_error_code(self):
        event = app._key_input("A")
        with (
            patch.object(app.user32, "SendInput", return_value=0),
            patch.object(app.ctypes, "get_last_error", return_value=5),
            patch.object(app.ctypes, "WinError", side_effect=OSError("access denied")),
        ):  # noqa: SIM117
            with self.assertRaisesRegex(OSError, "access denied"):
                app._send_input_event(event, "fallback")

    def test_foreground_process_lookup_handles_success_and_failure(self):
        def set_process_id(_window, pointer):
            pointer._obj.value = 123
            return 1

        def set_image_path(_process, _flags, buffer, _length):
            buffer.value = r"C:\Games\Example.exe"
            return 1

        with (
            patch.object(app.user32, "GetForegroundWindow", return_value=1),
            patch.object(app.user32, "GetWindowThreadProcessId", side_effect=set_process_id),
            patch.object(app.kernel32, "OpenProcess", return_value=42),
            patch.object(app.kernel32, "QueryFullProcessImageNameW", side_effect=set_image_path),
            patch.object(app.kernel32, "CloseHandle") as close_handle,
        ):
            self.assertEqual(app.foreground_process_path(), r"c:\games\example.exe")
        close_handle.assert_called_once_with(42)

        with patch.object(app.user32, "GetForegroundWindow", return_value=0):
            self.assertEqual(app.foreground_process_path(), "")


class ControllerTestCase(unittest.TestCase):
    def setUp(self):
        self.app_data = tempfile.TemporaryDirectory()
        self.addCleanup(self.app_data.cleanup)
        self.environment_patch = patch.dict(os.environ, {"APPDATA": self.app_data.name})
        self.environment_patch.start()
        self.addCleanup(self.environment_patch.stop)
        self.worker_patch = patch.object(
            app.SkillController, "_hotkey_worker", lambda _self, _specs: None
        )
        self.worker_patch.start()
        self.addCleanup(self.worker_patch.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk is unavailable: {error}")
        self.addCleanup(destroy_tk_root, self.root)
        self.controller = app.SkillController(self.root)
        # This fixture replaces the worker, so explicitly simulate successful registration.
        self.controller.registered_hotkeys = list(self.controller.hotkey_specs)
        self.controller._update_hotkey_labels()
        game = Path(self.app_data.name) / "Fixture.exe"
        game.touch()
        self.controller.game_path = app.normalize_game_path(str(game))
        self.root.update()

    def test_workspace_tabs_keep_controls_in_reach(self):
        c = self.controller
        pages = c.workspace.tabs()
        self.assertEqual(len(pages), 3)
        self.assertEqual(c.workspace.select(), pages[0])
        self.assertTrue(c.game_button.winfo_ismapped())
        self.assertTrue(c.skill_canvas.winfo_ismapped())
        self.assertFalse(c.interval_entry.winfo_viewable())
        for page in pages:
            c.workspace.select(page)
            self.root.update()
            self.assertTrue(c.toggle_button.winfo_ismapped())
            self.assertTrue(c.stop_button.winfo_ismapped())
        self.assertTrue(c.releases_button.winfo_ismapped())
        c.toggle_language()
        self.assertEqual(
            [c.workspace.tab(p, "text") for p in pages], ["Skills", "Settings", "About"]
        )
        with patch.object(app.webbrowser, "open", return_value=True) as launch:
            c._open_releases()
            launch.assert_called_once_with(
                "https://github.com/phangiakhanhdev01/Auto-Skill/releases"
            )

    def test_workspace_has_no_visible_client_border(self):
        style = app.ttk.Style(self.root)
        for option in ("bordercolor", "lightcolor", "darkcolor"):
            self.assertEqual(style.lookup("Workspace.TNotebook", option), app.Rhea.BACKGROUND)
        selected = ("selected",)
        self.assertNotEqual(
            style.lookup("Workspace.TNotebook.Tab", "background", selected),
            app.Rhea.BACKGROUND,
        )
        self.assertEqual(
            style.lookup("Workspace.TNotebook.Tab", "bordercolor", ("focus", "selected")),
            app.Rhea.FOCUS,
        )

    def test_interrupted_metadata_or_asset_enables_retry_and_removes_partial_download(self):
        c = self.controller
        release = {
            "tag_name": "v1.0.1",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "name": "AutoSkill.exe",
                    "state": "uploaded",
                    "size": 10,
                    "digest": "sha256:" + "0" * 64,
                }
            ],
        }

        def immediate_thread(*, target, daemon):
            return Mock(start=target)

        with (
            patch.object(app.sys, "frozen", True, create=True),
            patch.object(app, "APP_VERSION", "1.0.0"),
            patch.object(app.threading, "Thread", side_effect=immediate_thread),
            patch.object(tempfile, "tempdir", self.app_data.name),
            patch.object(self.root, "after") as schedule,
        ):
            for phase, expected_state in (("metadata", "error"), ("asset", "download_error")):
                with self.subTest(phase=phase):
                    c._set_update_state("idle")
                    if phase == "metadata":
                        responses = [closing(Mock(read=Mock(side_effect=IncompleteRead(b""))))]
                    else:
                        responses = [
                            io.BytesIO(json.dumps(release).encode()),
                            closing(Mock(read=Mock(side_effect=[b"MZ", IncompleteRead(b"")]))),
                        ]
                    with patch.object(app.portable_update, "build_opener") as opener:
                        opener.return_value.open.side_effect = responses
                        c._check_update()
                        schedule.reset_mock()
                        c._poll_update()
                    self.assertEqual(c.update_state[0], expected_state)
                    self.assertEqual(str(c.check_update_button.cget("state")), "normal")
                    self.assertIsNone(c.update_package)
                    self.assertEqual(
                        list(Path(self.app_data.name).glob("AutoSkill-download-*")), []
                    )
                    schedule.assert_not_called()

            with patch.object(app.portable_update, "check_latest", return_value=None):
                c._check_update()
                c._poll_update()
            self.assertEqual(c.update_state[0], "latest")

    def test_ready_update_requires_click_and_cancel_keeps_running(self):
        c = self.controller
        c.update_offer = app.portable_update.Offer("1.1.5", 5, "0" * 64)
        c.update_package = Path(self.app_data.name) / "test-package.exe"
        c._set_update_state("ready", c.update_offer.version)
        self.root.update()
        self.assertTrue(c.update_notice.winfo_viewable())
        c._show_update_page()
        self.root.update()
        self.assertTrue(c.install_update_button.winfo_viewable())
        self.assertEqual(c.workspace.select(), str(c.about_page))
        c.key_gap.set("90")
        with (
            patch.object(app.portable_update, "prepare_install") as install,
            patch.object(c, "_askyesnocancel", return_value=None),
        ):
            install.assert_not_called()
            c._request_install()
            install.assert_not_called()
        self.assertTrue(self.root.winfo_exists())
        self.assertFalse(c.update_intent)

    def test_stable_build_uses_existing_profile_directory_and_release_channel(self):
        directory = Path(self.app_data.name) / "DiabloSkillController"
        self.assertEqual(self.controller.settings_path, directory / "settings.json")
        self.assertEqual(self.controller.profiles_path, directory / "profiles.json")
        self.assertIsNone(app.portable_update.PREVIEW_TAG)

    def test_confirm_install_calls_helper_after_saving(self):
        c = self.controller
        c.update_offer = app.portable_update.Offer("1.1.5", 5, "0" * 64)
        c.update_package = Path(self.app_data.name) / "test-package.exe"
        with (
            patch.object(c, "_save_settings", return_value=True) as save,
            patch.object(self.root, "destroy") as destroy,
            patch.object(app.portable_update, "clean_download"),
            patch.object(app.portable_update, "prepare_install") as install,
        ):

            def verify(*args, **kwargs):
                save.assert_called_once()
                destroy.assert_not_called()

            install.side_effect = verify
            c._request_install()
            install.assert_called_once_with(
                Path(sys.executable), c.update_package, c.update_offer, language=c.language
            )
            destroy.assert_called_once()

    def test_invalid_timing_selects_settings_tab(self):
        c = self.controller
        with patch.object(c, "_showerror"):
            c._show_field_error(c.interval_entry, "Invalid", "Invalid")
        self.root.update()
        self.assertEqual(c.workspace.select(), c.workspace.tabs()[1])
        self.assertTrue(c.interval_entry.winfo_ismapped())

    def test_skill_checkbox_has_keyboard_focus_ring(self):
        checkbox = self.controller.skill_row_controls[0][0]
        self.assertGreaterEqual(int(checkbox.cget("highlightthickness")), 2)
        self.assertNotEqual(checkbox.cget("highlightcolor"), checkbox.cget("highlightbackground"))

    def test_adding_skill_reveals_and_focuses_last_skill(self):
        controller = self.controller
        with (
            patch.object(controller, "_reveal_skill_row") as reveal,
            patch.object(app.ttk.Combobox, "focus_set") as focus,
        ):
            self.assertTrue(controller.add_skill())
            self.root.update_idletasks()
        reveal.assert_any_call(len(controller.enabled) - 1)
        focus.assert_called_once()

    def test_add_skill_button_is_labeled_in_both_languages(self):
        self.controller.language = "vi"
        self.controller._apply_language()
        self.assertEqual(self.controller.add_skill_button.button_text, "Thêm ô")
        self.controller.toggle_language()
        self.assertEqual(self.controller.add_skill_button.button_text, "Add slot")

    def test_long_dialog_message_scrolls_on_short_work_area(self):
        controller = self.controller
        observed = {}

        def inspect(dialog):
            widgets = list(self._dialog_descendants(dialog))
            scrollbars = [w for w in widgets if isinstance(w, app.ttk.Scrollbar)]
            observed["scrollbar"] = bool(scrollbars)
            dialog.destroy()

        with patch.object(app, "_dialog_work_area", return_value=(0, 0, 400, 310)):
            self._when_dialog_ready(inspect)
            controller._showinfo("Message", "Long message " * 100)
        self.assertTrue(observed["scrollbar"])

    def test_start_focuses_bad_interval_after_error(self):
        controller = self.controller
        controller.interval.set("bad")
        with (
            patch.object(controller, "_showerror"),
            patch.object(app.tk.Entry, "focus_set") as focus,
        ):
            controller.start()
        focus.assert_called_once()

    def test_auto_calculate_names_and_reveals_first_invalid_cooldown(self):
        controller = self.controller
        controller.cooldowns[1].set("bad")
        controller.cooldowns[2].set("nan")
        with (
            patch.object(controller, "_showerror") as error,
            patch.object(controller, "_reveal_skill_row") as reveal,
            patch.object(app.tk.Entry, "focus_set") as focus,
        ):
            self.assertFalse(controller.auto_configure())
        self.assertIn("2", error.call_args.args[1])
        reveal.assert_called_once_with(1)
        focus.assert_called_once()

    def test_auto_calculate_focuses_later_duplicate_key(self):
        controller = self.controller
        controller.skill_keys[3].set(controller.skill_keys[0].get())
        with (
            patch.object(controller, "_showerror") as error,
            patch.object(controller, "_reveal_skill_row") as reveal,
            patch.object(controller.skill_key_combos[3], "focus_set") as focus,
        ):
            self.assertFalse(controller.auto_configure())
        error.assert_called_once()
        reveal.assert_called_once_with(3)
        focus.assert_called_once()

    def test_rounded_button_resizes_after_text_changes(self):
        button = self.controller.language_button
        width = button.winfo_reqwidth()
        button.configure(text="A much longer label")
        self.root.update_idletasks()
        self.assertGreater(button.winfo_reqwidth(), width)

    def test_modal_geometry_respects_negative_monitor_work_area(self):
        width, height, x, y = app._fit_dialog_geometry(
            (-300, 250, 480, 660), (-500, 100, 0, 600), (520, 180)
        )
        self.assertLessEqual(x + width, 0)
        self.assertLessEqual(y + height, 600)
        self.assertGreaterEqual(x, -500)
        self.assertGreaterEqual(y, 100)

    def test_start_without_explicit_game_selection_is_blocked(self):
        controller = self.controller
        controller.game_path = ""
        with (
            patch.object(controller, "_showerror") as error,
            patch.object(controller, "_tick") as tick,
        ):
            controller.start()
        self.assertFalse(controller.running)
        self.assertEqual(error.call_count, 1)
        tick.assert_not_called()

    def test_start_rejects_missing_selected_exe(self):
        controller = self.controller
        Path(controller.game_path).unlink()
        with (
            patch.object(controller, "_showerror") as error,
            patch.object(controller, "_tick") as tick,
        ):
            controller.start()
        self.assertFalse(controller.running)
        error.assert_called_once()
        tick.assert_not_called()

    def test_game_picker_save_failure_keeps_previous_target(self):
        controller = self.controller
        before = controller.game_path
        chosen = Path(self.app_data.name) / "Other.exe"
        chosen.touch()
        with (
            patch.object(controller, "_pick_game_path", return_value=str(chosen)),
            patch.object(controller, "_save_settings", return_value=False),
            patch.object(controller, "_showerror") as error,
        ):
            controller._choose_game()
        self.assertEqual(controller.game_path, before)
        error.assert_called_once()

    def test_game_picker_saves_path_and_cancel_preserves_selection(self):
        controller = self.controller
        game = Path(self.app_data.name) / "Sample.exe"
        game.touch()
        with patch.object(controller, "_pick_game_path", return_value=str(game)):
            controller._choose_game()
        expected = app.normalize_game_path(str(game))
        self.assertEqual(controller.game_path, expected)
        self.assertEqual(controller._load_settings()["game_path"], expected)
        with patch.object(controller, "_pick_game_path", return_value=""):
            controller._choose_game()
        self.assertEqual(controller.game_path, expected)
        controller.running = True
        with patch.object(controller, "_pick_game_path") as picker:
            controller._choose_game()
        picker.assert_not_called()

    def test_open_window_picker_refreshes_selects_and_saves(self):
        controller = self.controller
        game = Path(self.app_data.name) / "Sample.exe"
        game.touch()
        path = app.normalize_game_path(str(game))
        choice = app.GameWindow(42, 123, "Sample Window", path)
        other = app.GameWindow(43, 124, "Other Window", r"c:\games\other.exe")
        failures = []

        def interact():
            dialog = next(
                widget for widget in self.root.winfo_children() if isinstance(widget, tk.Toplevel)
            )
            try:
                widgets = list(controller._walk_widgets(dialog))
                table = next(widget for widget in widgets if isinstance(widget, app.ttk.Treeview))
                buttons = {
                    widget.cget("text"): widget
                    for widget in widgets
                    if isinstance(widget, app.ttk.Button)
                }
                self.assertFalse(table.get_children())
                self.assertTrue(buttons[controller._tr("Chọn")].instate(["disabled"]))
                buttons[controller._tr("Làm mới")].invoke()
                self.assertEqual(len(table.get_children()), 2)
                search = next(widget for widget in widgets if isinstance(widget, app.ttk.Entry))
                search.insert(0, "no matching game")
                self.assertFalse(table.get_children())
                search.delete(0, tk.END)
                search.insert(0, "SAMPLE.EXE")
                (row,) = table.get_children()
                self.assertEqual(table.item(row)["values"][0], "Sample Window")
                table.selection_set(row)
                table.event_generate("<<TreeviewSelect>>")
                self.assertTrue(buttons[controller._tr("Chọn")].instate(["!disabled"]))
                buttons[controller._tr("Chọn")].invoke()
            # Forward callback failures to the test instead of leaving the modal open.
            except BaseException as error:  # noqa: BLE001
                failures.append(error)
                dialog.destroy()

        with (
            patch.object(app, "list_game_windows", side_effect=[[], [choice, other]]),
            patch.object(app, "resolve_game_window", return_value=path) as resolve,
        ):
            self.root.after(50, interact)
            controller._choose_game()

        if failures:
            raise failures[0]
        resolve.assert_called_once_with(choice)
        self.assertEqual(controller._load_settings()["game_path"], path)

    def test_window_picker_browse_cancel_leaves_dialog_open(self):
        controller = self.controller
        previous = controller.game_path
        seen = []

        def interact():
            dialog = next(
                widget for widget in self.root.winfo_children() if isinstance(widget, tk.Toplevel)
            )
            try:
                button = next(
                    widget
                    for widget in controller._walk_widgets(dialog)
                    if isinstance(widget, app.ttk.Button)
                    and widget.cget("text") == controller._tr("Chọn tệp EXE")
                )
                button.invoke()
                seen.append(dialog.winfo_exists())
            finally:
                if dialog.winfo_exists():
                    dialog.destroy()

        with (
            patch.object(app, "list_game_windows", return_value=[]),
            patch.object(app.filedialog, "askopenfilename", return_value="") as browse,
        ):
            self.root.after(50, interact)
            controller._choose_game()

        browse.assert_called_once()
        self.assertEqual(seen, [1])
        self.assertEqual(controller.game_path, previous)

    def test_profile_toolbar_keeps_save_and_localizes_secondary_actions(self):
        controller = self.controller
        self.assertTrue(controller.profile_combo.winfo_ismapped())
        self.assertTrue(controller.save_profile_button.winfo_ismapped())
        self.assertEqual(controller.profile_menu_button.cget("text"), "Tùy chọn")
        self.assertEqual(str(controller.profile_menu_button.cget("takefocus")), "1")

        menu = controller.profile_menu

        def labels():
            return [
                menu.entrycget(index, "label")
                for index in range(menu.index("end") + 1)
                if menu.type(index) == "command"
            ]

        self.assertEqual(labels(), ["Tạo hồ sơ", "Đổi tên", "Lưu thành", "Xóa hồ sơ"])
        controller.toggle_language()
        self.assertEqual(controller.profile_menu_button.cget("text"), "Options")
        self.assertEqual(labels(), ["New profile", "Rename", "Save as", "Delete profile"])
        controller._set_run_configuration_locked(True)
        self.assertTrue(controller.profile_menu_button.instate(("disabled",)))
        controller._set_run_configuration_locked(False)
        self.assertFalse(controller.profile_menu_button.instate(("disabled",)))

    def test_profile_draft_marker_follows_changes_persistence_and_language(self):
        controller = self.controller

        def marker():
            self.root.update_idletasks()
            label = getattr(controller, "profile_draft_label", None)
            return label.cget("text") if label and label.winfo_ismapped() else ""

        self.assertEqual(marker(), "")
        controller.interval.set("01000")
        controller.cooldowns[0].set("0,0")
        self.assertEqual(marker(), "")
        controller.key_gap.set("90")
        self.assertEqual(marker(), "Chưa lưu")
        controller.toggle_language()
        self.assertEqual(marker(), "Unsaved")
        controller.key_gap.set("80")
        self.assertEqual(marker(), "")
        controller.cooldowns[0].set("")
        self.assertEqual(marker(), "Unsaved")
        controller.cooldowns[0].set("0")
        self.assertEqual(marker(), "")
        controller.enabled[0].set(not controller.enabled[0].get())
        self.assertEqual(marker(), "Unsaved")
        with patch.object(controller, "_save_profiles", return_value=False):
            self.assertFalse(controller.save_selected_profile())
        self.assertEqual(marker(), "Unsaved")
        self.assertTrue(controller.save_selected_profile())
        self.assertEqual(marker(), "")

    def test_profile_draft_marker_follows_rebuilt_skill_rows(self):
        controller = self.controller
        self.assertTrue(controller.add_skill())
        self.root.update_idletasks()
        label = getattr(controller, "profile_draft_label", None)
        self.assertTrue(label and label.winfo_ismapped())
        self.assertTrue(controller.save_selected_profile())
        self.root.update_idletasks()
        self.assertFalse(label.winfo_ismapped())
        controller.cooldowns[-1].set("1.25")
        self.root.update_idletasks()
        self.assertTrue(label.winfo_ismapped())
        name = controller.active_profile_name
        controller._apply_profile_data(name, controller.profiles[name])
        self.root.update_idletasks()
        self.assertFalse(label.winfo_ismapped())

    def test_timing_labels_show_default_rule_and_each_unit_at_minimum_width(self):
        controller = self.controller
        self.root.geometry("480x660")
        self.root.update_idletasks()

        controller.workspace.select(controller.workspace.tabs()[1])
        self.root.update()

        def verify(repeat_text, gap_text, cooldown_text):
            labels = [
                widget
                for widget in controller._walk_widgets(self.root)
                if isinstance(widget, tk.Label)
            ]
            repeat = next((label for label in labels if label.cget("text") == repeat_text), None)
            gap = next((label for label in labels if label.cget("text") == gap_text), None)
            self.assertIsNotNone(repeat, repeat_text)
            self.assertIsNotNone(gap, gap_text)
            self.assertEqual(controller.skill_header_labels[-1].cget("text"), cooldown_text)
            self.assertEqual(
                [
                    label.grid_info()["row"]
                    for label in labels
                    if label.master is repeat.master and label.cget("text") == "ms"
                ],
                [0, 1],
            )
            right_edge = self.root.winfo_rootx() + self.root.winfo_width()
            for label in (repeat, gap):
                self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth())
                self.assertLessEqual(label.winfo_rootx() + label.winfo_width(), right_edge)

        verify("Nhịp lặp khi hồi chiêu = 0", "Khoảng cách giữa phím", "Hồi chiêu (s)")
        controller.toggle_language()
        self.root.update_idletasks()
        verify("Repeat when cooldown = 0", "Gap between key presses", "Cooldown (s)")

    def test_running_clears_stale_waiting_feedback_but_preserves_other_messages(self):
        c = self.controller
        c._set_runtime_state("waiting")
        wait_message = next(
            source
            for source, english in app.ENGLISH_TEXT.items()
            if english == "Waiting for game · Bring the selected game to the foreground"
        )
        c._set_status(wait_message)
        c._set_runtime_state("running")
        self.assertEqual(c.status.get(), "")

        c._set_runtime_state("waiting")
        c._set_status("Settings saved")
        c._set_runtime_state("running")
        self.assertEqual(c.status.get(), "Settings saved")

    def test_language_save_ignores_hotkey_drafts_until_applied_event(self):
        controller = self.controller
        controller.toggle_key.set("F8")
        controller.toggle_language()
        settings = json.loads(controller.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(settings["toggle_key"], "F6")
        specs = controller._current_hotkey_specs()
        controller.hotkey_events.put(("applied", specs, list(specs)))
        with patch.object(controller, "_showinfo"):
            controller._poll_hotkeys()
        settings = json.loads(controller.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(settings["toggle_key"], "F8")

    def test_settings_save_preserves_invalid_utf8(self):
        controller = self.controller
        controller.settings_path.parent.mkdir(parents=True, exist_ok=True)
        controller.settings_path.write_bytes(bytes([255]))
        self.assertEqual(controller._load_settings(), {})
        self.assertFalse(controller._save_settings())
        self.assertEqual(controller.settings_path.read_bytes(), bytes([255]))

    def test_startup_falls_back_for_unhashable_active_profile(self):
        controller = self.controller
        controller.settings_path.parent.mkdir(parents=True, exist_ok=True)
        controller.settings_path.write_text('{"active_profile": []}', encoding="utf-8")
        controller.profiles_path.write_text('{"profiles": {"Arena": {}}}', encoding="utf-8")
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        loaded = app.SkillController(window)
        self.assertEqual(loaded.active_profile_name, "Arena")

    def test_startup_surfaces_profiles_read_warning_in_english(self):
        controller = self.controller
        controller.settings_path.parent.mkdir(parents=True, exist_ok=True)
        controller.settings_path.write_text('{"language": "en"}', encoding="utf-8")
        controller.profiles_path.write_bytes(bytes([255]))
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        loaded = app.SkillController(window)
        self.assertIn("Could not read", loaded.status.get())

    def test_rollback_preserves_external_profile_change_and_reports_conflict(self):
        controller = self.controller
        controller.language = "en"
        original_name = controller.active_profile_name
        controller.interval.set("500")
        external = b'{"profiles": {"New": {}}}'

        def fail_settings():
            controller.profiles_path.write_bytes(external)
            controller._set_status("Settings error")
            return False

        with patch.object(controller, "_save_settings", side_effect=fail_settings) as save_settings:
            self.assertFalse(controller._persist_profile(original_name))
        save_settings.assert_called_once()
        self.assertEqual(controller.profiles_path.read_bytes(), external)
        self.assertIn("Profiles changed outside", controller.status.get())

    def test_switch_refuses_stale_profile_file_without_overwriting_settings(self):
        controller = self.controller
        controller.language = "en"
        active = controller.active_profile_name
        controller.profiles["Other"] = controller._profile_from_settings({})
        self.assertTrue(controller._save_profiles())
        self.assertTrue(controller._save_settings())
        settings = controller.settings_path.read_bytes()
        external = b'{"profiles": {"New": {}}}'
        controller.profiles_path.write_bytes(external)
        controller.profile_name.set("Other")
        self.assertFalse(controller.load_selected_profile())
        self.assertEqual(controller.profiles_path.read_bytes(), external)
        self.assertEqual(controller.settings_path.read_bytes(), settings)
        self.assertEqual(controller.active_profile_name, active)
        self.assertIn("Profiles changed outside", controller.status.get())

    def test_settings_save_refuses_external_revision_and_localizes_conflict(self):
        controller = self.controller
        self.assertTrue(controller._save_settings())
        external = b'{"language": "vi", "toggle_key": "F8"}'
        controller.settings_path.write_bytes(external)
        controller.toggle_language()
        self.assertEqual(controller.settings_path.read_bytes(), external)
        self.assertIn("Settings changed outside", controller.status.get())

    def test_settings_save_noops_when_exact_bytes_are_already_written(self):
        controller = self.controller
        for cooldown in controller.cooldowns:
            cooldown.set("0.0")
        self.assertTrue(controller._save_settings())
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        second = app.SkillController(window)
        controller.language = second.language = "en"
        self.assertTrue(controller._save_settings())
        with patch.object(app, "_write_json_atomically") as write:
            self.assertTrue(second._save_settings())
            write.assert_not_called()
        second.language = "vi"
        self.assertTrue(second._save_settings())
        self.assertEqual(json.loads(second.settings_path.read_bytes())["language"], "vi")

    def test_settings_save_locks_across_instances_during_atomic_write(self):
        first = self.controller
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        second = app.SkillController(window)
        second.language = "en"
        write = app._write_json_atomically

        def interleave(path, data):
            with patch.object(app, "_write_json_atomically", write):
                self.assertFalse(second._save_settings())
                return write(path, data)

        with patch.object(app, "_write_json_atomically", side_effect=interleave):
            self.assertTrue(first._save_settings())
        self.assertEqual(json.loads(first.settings_path.read_bytes())["language"], "vi")

    def test_profile_save_rolls_back_when_settings_snapshot_is_stale(self):
        controller = self.controller
        self.assertTrue(controller._save_settings())
        name = controller.active_profile_name
        original = copy.deepcopy(controller.profiles[name])
        external = b'{"language": "en", "toggle_key": "F8"}'
        controller.settings_path.write_bytes(external)
        controller.interval.set("500")
        self.assertFalse(controller._persist_profile(name))
        self.assertEqual(controller.settings_path.read_bytes(), external)
        self.assertEqual(controller.profiles[name], original)
        self.assertEqual(
            json.loads(controller.profiles_path.read_bytes())["profiles"][name], original
        )

    def _dialog_descendants(self, parent):
        for child in parent.winfo_children():
            yield child
            yield from self._dialog_descendants(child)

    def _respond_to_dialog(self, action, text=None):
        def respond():
            dialog = next(
                widget for widget in self.root.winfo_children() if isinstance(widget, tk.Toplevel)
            )
            if text is not None:
                entry = next(
                    widget
                    for widget in self._dialog_descendants(dialog)
                    if isinstance(widget, tk.Entry)
                )
                entry.delete(0, tk.END)
                entry.insert(0, text)
            button_text = app.DIALOG_BUTTON_LABELS[action][self.controller.language]
            button = next(
                widget
                for widget in self._dialog_descendants(dialog)
                if isinstance(widget, app.RoundedButton) and widget.button_text == button_text
            )
            button.command()

        self.root.after(50, respond)

    def test_language_switch_updates_choices_and_persists_without_translating_data(self):
        self.controller.toggle_language()
        self.root.update()

        self.assertEqual(self.controller.language, "en")
        self.assertEqual(self.controller.skill_group_combos[0]["values"][0], "Letters")
        self.assertEqual(self.controller.skill_mode_combos[0]["values"], ("Press", "Hold"))
        self.assertEqual(self.controller.hotkey_combos[0]["values"][0], "None")

        settings = json.loads(self.controller.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(settings["language"], "en")
        self.assertEqual(settings["skills"][0]["key"], "1")

        self.controller.toggle_language()
        self.root.update()
        self.assertEqual(self.controller.language, "vi")
        key = self.controller._canonical_text(self.controller.skill_keys[0].get())
        self.assertEqual(
            self.controller._canonical_text(self.controller.skill_groups[0].get()),
            app.KEY_TO_GROUP[key],
        )

    def test_language_button_is_after_version_label(self):
        version_label = next(
            widget
            for widget in self.controller._walk_widgets(self.root)
            if isinstance(widget, tk.Label) and widget.cget("text").startswith("v")
        )

        self.assertGreaterEqual(
            self.controller.language_button.winfo_rootx(),
            version_label.winfo_rootx() + version_label.winfo_width(),
        )

    def test_profile_creation_refreshes_combo_and_persists(self):
        self.assertTrue(self.controller.create_default_profile())
        profile_name = self.controller.active_profile_name

        self.assertIn(profile_name, self.controller.profile_combo["values"])
        saved = json.loads(self.controller.profiles_path.read_text(encoding="utf-8"))
        self.assertIn(profile_name, saved["profiles"])
        self.assertEqual(saved["active"], profile_name)

    def test_create_profile_can_cancel_or_discard_unsaved_changes(self):
        active_name = self.controller.active_profile_name
        saved_interval = self.controller.profiles[active_name]["interval"]
        self.controller.interval.set("500")
        self._respond_to_dialog("cancel")
        self.assertFalse(self.controller.create_default_profile())
        self.assertEqual(self.controller.active_profile_name, active_name)
        self.assertEqual(self.controller.interval.get(), "500")

        self._respond_to_dialog("no")
        self.assertTrue(self.controller.create_default_profile())
        self.assertEqual(self.controller.profiles[active_name]["interval"], saved_interval)
        self.assertEqual(self.controller.interval.get(), "1000")

    def test_create_profile_saves_unsaved_changes_when_confirmed(self):
        active_name = self.controller.active_profile_name
        self.controller.interval.set("500")
        self._respond_to_dialog("yes")

        self.assertTrue(self.controller.create_default_profile())
        self.assertEqual(self.controller.profiles[active_name]["interval"], "500")
        self.assertEqual(self.controller.interval.get(), "1000")

    def test_profile_switch_cancel_and_discard_unsaved_changes(self):
        active_name = self.controller.active_profile_name
        target = copy.deepcopy(self.controller._profile_from_current())
        target["interval"] = "2000"
        self.controller.profiles["Other"] = target
        self.controller.interval.set("500")
        self.controller.profile_name.set("Other")

        self._respond_to_dialog("cancel")
        self.assertFalse(self.controller.load_selected_profile())
        self.assertEqual(self.controller.active_profile_name, active_name)
        self.assertEqual(self.controller.profile_name.get(), active_name)
        self.assertEqual(self.controller.interval.get(), "500")

        self.controller.profile_name.set("Other")
        self._respond_to_dialog("no")
        self.assertTrue(self.controller.load_selected_profile())
        self.assertEqual(self.controller.active_profile_name, "Other")
        self.assertEqual(self.controller.interval.get(), "2000")

    def test_profile_switch_saves_current_changes_when_confirmed(self):
        active_name = self.controller.active_profile_name
        target = copy.deepcopy(self.controller._profile_from_current())
        target["interval"] = "2000"
        self.controller.profiles["Other"] = target
        self.controller.interval.set("500")
        self.controller.profile_name.set("Other")

        with patch.object(self.controller, "_askyesnocancel", return_value=True):
            self.assertTrue(self.controller.load_selected_profile())

        self.assertEqual(self.controller.profiles[active_name]["interval"], "500")
        self.assertEqual(self.controller.interval.get(), "2000")

    def test_rename_keeps_unsaved_changes_without_confirmation(self):
        old_name = self.controller.active_profile_name
        self.controller.interval.set("500")
        with (
            patch.object(self.controller, "_askstring", return_value="Renamed"),
            patch.object(self.controller, "_askyesnocancel", return_value=False) as ask,
        ):
            self.assertTrue(self.controller.rename_active_profile())

        ask.assert_not_called()
        self.assertNotIn(old_name, self.controller.profiles)
        self.assertEqual(self.controller.profiles["Renamed"]["interval"], "1000")
        self.assertEqual(self.controller.interval.get(), "500")

    def test_save_as_overwrite_can_be_declined(self):
        self.controller.profiles["Existing"] = copy.deepcopy(
            self.controller._profile_from_current()
        )
        original = copy.deepcopy(self.controller.profiles["Existing"])
        with (
            patch.object(self.controller, "_askstring", return_value="Existing"),
            patch.object(self.controller, "_askyesno", return_value=False),
        ):
            self.assertFalse(self.controller.save_profile_as())
        self.assertEqual(self.controller.profiles["Existing"], original)

    def test_save_as_cancel_invalid_name_and_confirmed_overwrite(self):
        with patch.object(self.controller, "_askstring", return_value=None):
            self.assertFalse(self.controller.save_profile_as())
        with (
            patch.object(self.controller, "_askstring", return_value=""),
            patch.object(self.controller, "_showerror") as showerror,
        ):
            self.assertFalse(self.controller.save_profile_as())
        showerror.assert_called_once()

        self.controller.profiles["Existing"] = copy.deepcopy(
            self.controller._profile_from_current()
        )
        with (
            patch.object(self.controller, "_askstring", return_value="Existing"),
            patch.object(self.controller, "_askyesno", return_value=True),
        ):
            self.assertTrue(self.controller.save_profile_as())
        self.assertEqual(self.controller.active_profile_name, "Existing")

    def test_profile_save_failure_rolls_back_memory(self):
        name = self.controller.active_profile_name
        original = copy.deepcopy(self.controller.profiles[name])
        self.controller.interval.set("500")

        with patch.object(app, "_write_json_atomically", side_effect=OSError("disk full")):
            self.assertFalse(self.controller._persist_profile(name))

        self.assertEqual(self.controller.profiles[name], original)
        self.assertEqual(self.controller.active_profile_name, name)
        self.assertTrue(self.controller._profile_has_unsaved_changes())

    def test_add_remove_skill_persists_and_respects_running_state(self):
        self.assertEqual(len(self.controller.enabled), app.DEFAULT_SKILL_COUNT)
        self.assertTrue(self.controller.add_skill())
        self.assertEqual(len(self.controller.enabled), app.DEFAULT_SKILL_COUNT + 1)
        saved = json.loads(self.controller.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["skills"]), app.DEFAULT_SKILL_COUNT + 1)
        self.assertTrue(self.controller.remove_skill(len(self.controller.enabled) - 1))
        self.assertEqual(len(self.controller.enabled), app.DEFAULT_SKILL_COUNT)
        self.controller.running = True
        self.assertFalse(self.controller.add_skill())
        self.assertFalse(self.controller.remove_skill(len(self.controller.enabled) - 1))

    def test_row_remove_targets_middle_skill_and_preserves_aligned_data(self):
        controller = self.controller
        controller.language = "en"
        controller._apply_language()
        arrays = (
            controller.enabled,
            controller.skill_groups,
            controller.skill_keys,
            controller.cooldowns,
            controller.skill_modes,
            controller.skill_next_press_at,
            controller.cooldown_values,
        )
        controller.cooldowns[1].set("20")
        controller.skill_next_press_at[:] = range(len(controller.enabled))
        controller.cooldown_values[:] = [10 + index for index in range(len(controller.enabled))]
        expected = [values[:1] + values[2:] for values in arrays]
        button = controller.remove_skill_buttons[1]
        self.assertEqual(button.cget("text"), "Remove 2")
        button.invoke()
        for values, remaining in zip(arrays, expected):
            self.assertEqual(values, remaining)
        persisted = json.loads(controller.settings_path.read_bytes())
        self.assertEqual(persisted["skill_keys"], [value.get() for value in expected[2]])
        controller._set_run_configuration_locked(True)
        self.assertTrue(
            all(button.instate(["disabled"]) for button in controller.remove_skill_buttons)
        )
        controller._set_run_configuration_locked(False)
        while len(controller.enabled) > 1:
            controller.remove_skill_buttons[0].invoke()
        self.assertTrue(controller.remove_skill_buttons[0].instate(["disabled"]))

    def test_keyboard_removal_focuses_surviving_key_control(self):
        controller = self.controller
        old_keys = [key.get() for key in controller.skill_keys]
        remove_button = controller.remove_skill_buttons[1]
        remove_button.focus_force()
        self.root.update()
        self.assertIs(self.root.focus_get(), remove_button)

        remove_button.event_generate("<Return>")
        self.root.update()

        expected_keys = old_keys[:1] + old_keys[2:]
        self.assertEqual([key.get() for key in controller.skill_keys], expected_keys)
        focused = self.root.focus_get()
        self.assertIs(focused, controller.skill_key_combos[1])

        focused.event_generate("<Return>")
        self.root.update()
        self.assertEqual([key.get() for key in controller.skill_keys], expected_keys)

    def test_keyboard_removal_from_end_focuses_previous_row_or_add(self):
        controller = self.controller
        for remaining in range(len(controller.enabled) - 1, 0, -1):
            with self.subTest(remaining=remaining):
                remove_button = controller.remove_skill_buttons[-1]
                remove_button.focus_force()
                self.root.update()
                self.assertIs(self.root.focus_get(), remove_button)

                remove_button.event_generate("<Return>")
                self.root.update()

                self.assertEqual(len(controller.enabled), remaining)
                expected_focus = (
                    controller.skill_key_combos[-1]
                    if remaining > 1
                    else controller.add_skill_button
                )
                self.assertIs(self.root.focus_get(), expected_focus)

    def test_skill_wheel_stays_local_and_offscreen_focus_is_revealed(self):
        controller = self.controller
        with patch.object(controller, "_save_settings", return_value=True):
            for _ in range(14):
                self.assertTrue(controller.add_skill())
        self.root.update()
        canvas = controller.skill_canvas
        canvas.yview_moveto(0)
        self.assertLess(canvas.yview()[1], 1)
        canvas.event_generate("<MouseWheel>", delta=-120)
        self.root.update()
        self.assertGreater(canvas.yview()[0], 0)
        canvas.yview_moveto(0)
        key = controller.skill_key_combos[0]
        original = key.get()
        key.event_generate("<MouseWheel>", delta=-120)
        self.root.update()
        self.assertEqual(key.get(), original)
        self.assertGreater(canvas.yview()[0], 0)
        last = len(controller.enabled) - 1
        # Both compact and wide layouts must reveal the control receiving focus.
        focused = controller.skill_key_combos[last]
        focused.event_generate("<FocusIn>")
        self.root.update()
        self.assertGreater(canvas.yview()[0], 0)
        top = focused.winfo_y()
        self.assertLessEqual(canvas.canvasy(0), top)
        self.assertGreaterEqual(canvas.canvasy(canvas.winfo_height()), top + focused.winfo_height())

    def test_group_change_preserves_canonical_binding_across_locales(self):
        self.controller.toggle_language()
        self.controller.skill_groups[0].set(self.controller._tr("Chuột"))
        self.controller._skill_group_changed(0)
        key = self.controller._canonical_text(self.controller.skill_keys[0].get())
        self.assertEqual(key, "Chuột trái")
        self.assertEqual(
            self.controller._profile_from_current()["skills"][0]["group"], app.KEY_TO_GROUP[key]
        )
        self.controller.toggle_language()
        self.assertEqual(self.controller._canonical_text(self.controller.skill_keys[0].get()), key)

    def test_profile_selection_is_blocked_while_running(self):
        self.controller.profiles["Other"] = self.controller._profile_from_current()
        self.controller.running = True
        self.controller.profile_name.set("Other")
        self.assertEqual(self.controller._profile_selection_changed(), "break")
        self.assertEqual(self.controller.profile_name.get(), self.controller.active_profile_name)

    def test_rename_rejects_duplicate_profile_name(self):
        self.controller.profiles["Existing"] = copy.deepcopy(
            self.controller._profile_from_current()
        )
        with (
            patch.object(self.controller, "_askstring", return_value="Existing"),
            patch.object(self.controller, "_showerror") as showerror,
        ):
            self.assertFalse(self.controller.rename_active_profile())
        showerror.assert_called_once()
        self.assertIn(self.controller.active_profile_name, self.controller.profiles)

    def test_rename_cancel_and_persistence_failure_restore_old_name(self):
        old_name = self.controller.active_profile_name
        with patch.object(self.controller, "_askstring", return_value=None):
            self.assertFalse(self.controller.rename_active_profile())

        with (
            patch.object(self.controller, "_askstring", return_value="Renamed"),
            patch.object(self.controller, "_save_profiles", side_effect=[False, True]),
            patch.object(self.controller, "_save_settings", return_value=True),
        ):
            self.assertFalse(self.controller.rename_active_profile())
        self.assertEqual(self.controller.active_profile_name, old_name)
        self.assertIn(old_name, self.controller.profiles)
        self.assertNotIn("Renamed", self.controller.profiles)

    def test_load_missing_profile_and_save_current_before_switch(self):
        with patch.object(self.controller, "_showerror") as showerror:
            self.controller.profile_name.set("Missing")
            self.assertFalse(self.controller.load_selected_profile())
        showerror.assert_called_once()

        active_name = self.controller.active_profile_name
        target = copy.deepcopy(self.controller._profile_from_current())
        target["interval"] = "2000"
        self.controller.profiles["Other"] = target
        self.controller.interval.set("500")
        self.controller.profile_name.set("Other")
        with patch.object(self.controller, "_askyesnocancel", return_value=True):
            self.assertTrue(self.controller.load_selected_profile())
        self.assertEqual(self.controller.profiles[active_name]["interval"], "500")
        self.assertEqual(self.controller.interval.get(), "2000")

    def test_delete_last_profile_is_rejected(self):
        self.controller.profile_name.set(self.controller.active_profile_name)
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.delete_selected_profile())
        showerror.assert_called_once()

    def test_delete_write_failure_restores_profile(self):
        self.controller.profiles["Other"] = copy.deepcopy(self.controller._profile_from_current())
        self.controller.profile_name.set("Other")
        before = copy.deepcopy(self.controller.profiles)
        with (
            patch.object(self.controller, "_askyesno", return_value=True),
            patch.object(self.controller, "_save_profiles", return_value=False),
        ):
            self.assertFalse(self.controller.delete_selected_profile())
        self.assertEqual(self.controller.profiles, before)
        self.assertEqual(self.controller.profile_name.get(), self.controller.active_profile_name)

    def test_delete_active_discards_unsaved_changes_and_loads_replacement(self):
        active_name = self.controller.active_profile_name
        replacement = copy.deepcopy(self.controller._profile_from_current())
        replacement["interval"] = "2000"
        self.controller.profiles["Replacement"] = replacement
        self.controller.interval.set("500")
        with (
            patch.object(self.controller, "_askyesno", return_value=True),
            patch.object(self.controller, "_askyesnocancel", return_value=False) as ask,
        ):
            self.assertTrue(self.controller.delete_selected_profile())
        ask.assert_not_called()
        self.assertNotIn(active_name, self.controller.profiles)
        self.assertEqual(self.controller.active_profile_name, "Replacement")
        self.assertEqual(self.controller.interval.get(), "2000")

    def test_auto_configure_keeps_save_error_and_in_memory_interval(self):
        c = self.controller
        c.interval.set("9999")
        self.assertTrue(c._save_settings())
        saved = c.settings_path.read_bytes()
        with (
            patch.object(app, "_write_json_atomically", side_effect=OSError("disk full")),
            patch.object(c, "_showinfo") as success,
        ):
            self.assertFalse(c.auto_configure())
        success.assert_not_called()
        self.assertIn("disk full", c.status.get())
        self.assertNotEqual(c.interval.get(), "9999")
        self.assertEqual(c.settings_path.read_bytes(), saved)

    def test_auto_configure_success_and_capacity_failure(self):
        with patch.object(self.controller, "_showinfo") as showinfo:
            self.assertTrue(self.controller.auto_configure())
        showinfo.assert_called_once()
        self.assertGreaterEqual(int(self.controller.interval.get()), 100)

        for cooldown in self.controller.cooldowns:
            cooldown.set("0.1")
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
        showerror.assert_called_once()

    def test_auto_configure_rejects_no_skills_duplicates_and_bad_delay(self):
        with patch.object(self.controller, "_showerror") as showerror:
            for slot in self.controller.enabled:
                slot.set(False)
            self.assertFalse(self.controller.auto_configure())
            showerror.assert_called_once()

        for slot in self.controller.enabled:
            slot.set(True)
        self.controller.skill_keys[1].set(self.controller.skill_keys[0].get())
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
            showerror.assert_called_once()

        self.controller.skill_keys[1].set("2")
        self.controller.key_gap.set("bad")
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
            showerror.assert_called_once()

    def test_auto_configure_all_individual_cooldowns(self):
        for cooldown in self.controller.cooldowns:
            cooldown.set("10")
        with patch.object(self.controller, "_showinfo") as showinfo:
            self.assertTrue(self.controller.auto_configure())
        showinfo.assert_called_once()
        self.assertIn("Tải ước tính", self.controller.status.get())

    def test_auto_configure_rejects_unfeasible_default_interval(self):
        self.controller.key_gap.set("1000")
        for cooldown in self.controller.cooldowns[:-1]:
            cooldown.set("4.5")
        self.controller.cooldowns[-1].set("0")
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
        showerror.assert_called_once()

    def test_auto_configure_rejects_invalid_cooldown_and_key_delay(self):
        self.controller.key_gap.set("bad")
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
        showerror.assert_called_once()

        self.controller.key_gap.set("80")
        self.controller.cooldowns[0].set("nan")
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.auto_configure())
        showerror.assert_called_once()

    def test_start_validates_then_locks_and_stop_unlocks_controls(self):
        self.controller.interval.set("invalid")
        with patch.object(self.controller, "_showerror") as showerror:
            self.controller.start()
        showerror.assert_called_once()
        self.assertFalse(self.controller.running)

        self.controller.interval.set("1000")
        with patch.object(self.controller, "_tick"):
            self.controller.start()
        self.assertTrue(self.controller.running)
        self.controller.stop()
        self.assertFalse(self.controller.running)

    def test_start_rejects_disabled_skills_duplicate_keys_and_bad_cooldown(self):
        self.controller.interval.set("1000")
        with patch.object(self.controller, "_showerror") as showerror:
            for slot in self.controller.enabled:
                slot.set(False)
            self.controller.start()
            showerror.assert_called_once()

        for slot in self.controller.enabled:
            slot.set(True)
        self.controller.skill_keys[1].set(self.controller.skill_keys[0].get())
        with patch.object(self.controller, "_showerror") as showerror:
            self.controller.start()
            showerror.assert_called_once()

        self.controller.skill_keys[1].set("2")
        self.controller.cooldowns[0].set("nan")
        with patch.object(self.controller, "_showerror") as showerror:
            self.controller.start()
            showerror.assert_called_once()
        self.assertFalse(self.controller.running)

    def test_start_rejects_interval_and_key_delay_bounds(self):
        for interval in ("99", "10001"):
            self.controller.interval.set(interval)
            with patch.object(self.controller, "_showerror") as showerror:
                self.controller.start()
            showerror.assert_called_once()

        self.controller.interval.set("1000")
        for delay in ("19", "1001"):
            self.controller.key_gap.set(delay)
            with patch.object(self.controller, "_showerror") as showerror:
                self.controller.start()
            showerror.assert_called_once()

    def test_close_stops_and_releases_before_prompt_can_discard_draft(self):
        controller = self.controller
        controller.interval.set("500")
        controller.running = True
        controller.held_skill_keys[0] = "1"

        def discard(*args, **kwargs):
            self.assertFalse(controller.running)
            self.assertEqual(controller.held_skill_keys, {})
            controller.start()
            self.assertFalse(controller.running)
            return False

        with (
            patch.object(app, "release_key") as release,
            patch.object(controller, "_askyesnocancel", side_effect=discard),
        ):
            controller.close()

        release.assert_called_once_with("1")

    def test_toggle_labels_use_start_and_stop(self):
        controller = self.controller
        self.assertIn("BẮT ĐẦU", controller.toggle_button.button_text)
        with patch.object(controller, "_tick"):
            controller.start()
        self.assertIn("DỪNG", controller.toggle_button.button_text)
        self.assertNotIn("TẠM", controller.toggle_button.button_text)
        controller.stop()
        self.assertIn("BẮT ĐẦU", controller.toggle_button.button_text)
        controller.toggle_language()
        self.assertIn("START", controller.toggle_button.button_text)
        with patch.object(controller, "_tick"):
            controller.start()
        self.assertEqual(controller.toggle_button.button_text, "STOP")
        controller.stop()
        self.assertEqual(controller.toggle_button.button_text, "START")

    def test_close_saves_unsaved_profile_before_destroying(self):
        self.controller.interval.set("500")
        active_name = self.controller.active_profile_name
        with (
            patch.object(self.controller, "_askyesnocancel", return_value=True),
            patch.object(self.root, "destroy", wraps=self.root.destroy) as destroy,
        ):
            self.controller.close()
        destroy.assert_called_once()
        self.assertEqual(self.controller.profiles[active_name]["interval"], "500")

    def test_hotkey_duplicate_is_rejected_before_queueing(self):
        self.controller.stop_key.set(self.controller.toggle_key.get())
        with patch.object(self.controller, "_showerror") as showerror:
            self.assertFalse(self.controller.apply_hotkeys())
        showerror.assert_called_once()
        self.assertTrue(self.controller.hotkey_commands.empty())

    def test_hotkey_poll_applies_and_rolls_back_specs(self):
        original = self.controller.hotkey_specs.copy()
        requested = {
            app.HOTKEY_TOGGLE: ("Ctrl+Shift", "F11"),
            app.HOTKEY_STOP: ("Ctrl+Shift", "F12"),
        }
        self.controller._showinfo = Mock()
        self.controller._showerror = Mock()
        self.controller.hotkey_events.put(
            ("applied", requested, [app.HOTKEY_TOGGLE, app.HOTKEY_STOP])
        )
        self.controller._poll_hotkeys()
        self.assertEqual(self.controller.hotkey_specs, requested)
        self.assertEqual(self.controller.registered_hotkeys, [app.HOTKEY_TOGGLE, app.HOTKEY_STOP])
        self.assertIn("đã được áp dụng và lưu", self.controller.status.get())
        self.controller._showinfo.assert_not_called()

        self.controller.hotkey_events.put(
            ("apply_failed", (app.HOTKEY_TOGGLE, 1409), requested, original, None, [])
        )
        self.controller._poll_hotkeys()
        self.assertEqual(self.controller.hotkey_specs, original)
        self.assertEqual(self.controller._current_hotkey_specs(), original)
        self.assertIn("Không đăng ký được Ctrl+Shift+F11", self.controller.status.get())
        self.controller._showerror.assert_not_called()

    def test_applied_hotkeys_are_not_reported_as_saved_on_write_failure(self):
        controller = self.controller
        self.assertTrue(controller._save_settings())
        previous_contents = controller.settings_path.read_bytes()
        controller.language = "en"
        specs = {
            app.HOTKEY_TOGGLE: ("Ctrl+Shift", "F11"),
            app.HOTKEY_STOP: ("Ctrl+Shift", "F12"),
        }
        controller.hotkey_events.put(("applied", specs, list(specs)))
        with (
            patch.object(app, "_write_json_atomically", side_effect=OSError("disk full")),
            patch.object(controller, "_showinfo") as info,
            patch.object(controller, "_showerror") as error,
        ):
            controller._poll_hotkeys()

        self.assertEqual(controller.hotkey_specs, specs)
        self.assertEqual(controller.registered_hotkeys, list(specs))
        self.assertEqual(controller.settings_path.read_bytes(), previous_contents)
        self.assertIn("disk full", controller.status.get())
        info.assert_not_called()
        error.assert_not_called()
        self.assertIn(
            "The new hotkeys are active but weren't saved for the next launch.",
            controller.status.get(),
        )

    def test_applied_hotkeys_report_success_after_saving(self):
        controller = self.controller
        controller.language = "en"
        specs = {
            app.HOTKEY_TOGGLE: ("Ctrl+Shift", "F11"),
            app.HOTKEY_STOP: ("Ctrl+Shift", "F12"),
        }
        controller.hotkey_events.put(("applied", specs, list(specs)))
        with (
            patch.object(controller, "_showinfo") as info,
            patch.object(controller, "_showerror") as error,
        ):
            controller._poll_hotkeys()

        saved = json.loads(controller.settings_path.read_text(encoding="utf-8"))
        self.assertEqual((saved["toggle_modifier"], saved["toggle_key"]), specs[app.HOTKEY_TOGGLE])
        self.assertEqual((saved["stop_modifier"], saved["stop_key"]), specs[app.HOTKEY_STOP])
        error.assert_not_called()
        info.assert_not_called()
        self.assertEqual(controller.status.get(), "The new hotkeys are active and saved.")

    def test_hotkey_poll_reports_initial_registration_result(self):
        self.controller.hotkey_events.put(("registered", [app.HOTKEY_TOGGLE, app.HOTKEY_STOP]))
        self.controller._poll_hotkeys()
        self.assertEqual(self.controller.registered_hotkeys, [app.HOTKEY_TOGGLE, app.HOTKEY_STOP])
        self.assertIn("đăng ký phím tắt", self.controller.status.get())

        specs = self.controller.hotkey_specs.copy()
        self.controller.hotkey_events.put(("registration_error", (app.HOTKEY_TOGGLE, 1409), specs))
        self.controller._poll_hotkeys()
        self.assertEqual(self.controller.registered_hotkeys, [])
        self.assertIn("Không đăng ký được", self.controller.status.get())

    def test_reset_is_unavailable_before_confirmation_when_hotkey_worker_is_lost(self):
        controller = self.controller
        controller.language = "en"
        controller.hotkey_worker_failed.set()
        controller.hotkey_events.put(("worker_lost",))
        controller._poll_hotkeys()

        with (
            patch.object(controller, "_askyesno", return_value=True) as confirm,
            patch.object(controller, "_save_profiles") as save_profiles,
            patch.object(controller, "_save_settings") as save_settings,
        ):
            self.assertFalse(controller.reset_defaults())

        self.assertEqual(controller.reset_button.button_state, tk.DISABLED)
        self.assertIn("Restart the app", controller.status.get())
        confirm.assert_not_called()
        save_profiles.assert_not_called()
        save_settings.assert_not_called()

    def test_reset_keeps_profiles_unchanged_when_hotkeys_become_unavailable_in_dialog(self):
        controller = self.controller
        controller.language = "en"
        controller.interval.set("500")
        profiles = copy.deepcopy(controller.profiles)
        for state in ("apply_pending", "worker_lost"):
            with self.subTest(state=state):

                def confirm(*_args, **_kwargs):
                    if state == "worker_lost":
                        controller.hotkey_worker_failed.set()
                    else:
                        self.assertTrue(controller.apply_hotkeys())
                    return True

                with (
                    patch.object(controller, "_askyesno", side_effect=confirm),
                    patch.object(controller, "_save_profiles") as save_profiles,
                    patch.object(controller, "_save_settings") as save_settings,
                ):
                    self.assertFalse(controller.reset_defaults())

                save_profiles.assert_not_called()
                save_settings.assert_not_called()
                self.assertEqual(controller.profiles, profiles)
                self.assertEqual(controller.interval.get(), "500")
                self.assertIn(
                    "Restart the app" if state == "worker_lost" else "Wait",
                    controller.status.get(),
                )
                if state == "apply_pending":
                    self.assertEqual(controller.reset_button.button_state, tk.DISABLED)
                    controller.hotkey_commands.get_nowait()
                    controller.hotkey_events.put(
                        ("applied", controller.hotkey_specs, list(controller.hotkey_specs))
                    )
                    controller._poll_hotkeys()
                    self.assertEqual(controller.reset_button.button_state, tk.NORMAL)

    def test_reset_save_failure_restores_profile_and_hotkeys(self):
        original = copy.deepcopy(self.controller.profiles[self.controller.active_profile_name])
        self.controller.interval.set("500")
        previous_hotkeys = self.controller.hotkey_specs.copy()
        self._respond_to_dialog("yes")
        with patch.object(self.controller, "_save_settings", side_effect=[False, True]):
            self.assertFalse(self.controller.reset_defaults())
        self.assertEqual(self.controller.profiles[self.controller.active_profile_name], original)
        self.assertEqual(self.controller.interval.get(), "500")
        self.assertEqual(self.controller._current_hotkey_specs(), previous_hotkeys)

    def test_close_keeps_settings_draft_when_real_dialog_stays_open(self):
        controller = self.controller
        self.assertTrue(controller._save_settings())
        original = controller.settings_path.read_bytes()
        controller.language = "en"
        self._respond_to_dialog("stay")
        with patch.object(
            app, "_write_json_atomically", side_effect=PermissionError("write blocked")
        ):
            controller.close()
        self.assertTrue(self.root.winfo_exists())
        self.assertFalse(controller.hotkey_stop_event.is_set())
        self.assertEqual(controller.language, "en")
        self.assertEqual(controller.settings_path.read_bytes(), original)
        controller.close()
        self.assertTrue(controller.hotkey_stop_event.is_set())
        self.assertEqual(json.loads(controller.settings_path.read_bytes())["language"], "en")

    def test_close_cancel_keeps_window_open(self):
        self.controller.interval.set("500")
        with patch.object(self.controller, "_askyesnocancel", return_value=None):
            self.controller.close()
        self.assertTrue(self.root.winfo_exists())

    def test_close_does_not_destroy_window_if_release_is_unresolved(self):
        with patch.object(
            self.controller,
            "stop",
            side_effect=lambda: setattr(self.controller, "pending_release_keys", {0: "1"}),
        ):
            self.controller.close()
        self.assertTrue(self.root.winfo_exists())

    def test_settings_failure_rolls_back_profile_file_and_memory(self):
        name = self.controller.active_profile_name
        original = copy.deepcopy(self.controller.profiles[name])
        self.controller.interval.set("500")

        with patch.object(app.SkillController, "_save_settings", side_effect=[False, True]):
            self.assertFalse(self.controller._persist_profile(name))

        self.assertEqual(self.controller.profiles[name], original)
        stored = json.loads(self.controller.profiles_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["profiles"][name], original)

    def test_profile_crud_uses_themed_text_dialogs(self):
        self.assertTrue(self.controller.create_default_profile())
        self._respond_to_dialog("accept", "Arena")
        self.assertTrue(self.controller.rename_active_profile())
        self.assertEqual(self.controller.active_profile_name, "Arena")

        self._respond_to_dialog("accept", "Arena copy")
        self.assertTrue(self.controller.save_profile_as())
        self.assertIn("Arena copy", self.controller.profiles)

        self._respond_to_dialog("delete")
        self.assertTrue(self.controller.delete_selected_profile())
        self.assertNotIn("Arena copy", self.controller.profiles)

    def test_dialog_result_contracts_and_locale_buttons(self):
        self._respond_to_dialog("yes")
        self.assertTrue(self.controller._askyesno("Confirm", "Message", parent=self.root))
        self._respond_to_dialog("no")
        self.assertFalse(self.controller._askyesno("Confirm", "Message", parent=self.root))
        self._respond_to_dialog("cancel")
        self.assertIsNone(self.controller._askyesnocancel("Confirm", "Message", parent=self.root))

        self._respond_to_dialog("accept", "typed name")
        self.assertEqual(
            self.controller._askstring("Rename", "New name", initialvalue="old", parent=self.root),
            "typed name",
        )

        self.controller.toggle_language()
        self._respond_to_dialog("yes")
        self.assertTrue(self.controller._askyesno("Confirm", "Message", parent=self.root))

    def _when_dialog_ready(self, callback):
        deadline = time.monotonic() + 3

        def find_dialog():
            dialog = next(
                (w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)), None
            )
            if (
                dialog is not None
                and dialog.grab_current() is dialog
                and dialog.focus_lastfor() is not dialog
            ):
                callback(dialog)
            elif time.monotonic() < deadline:
                self.root.after(20, find_dialog)
            elif dialog is not None:
                dialog.destroy()

        self.root.after(20, find_dialog)

    @staticmethod
    def _invoke_key_binding(widget, key):
        script = widget.bind(key)
        for token in widget._subst_format:
            script = script.replace(token, str(widget) if token == "%W" else "0")
        return widget.tk.call("catch", script)

    def test_rounded_button_has_visible_focus_and_disabled_buttons_are_skipped(self):
        button = self.controller.toggle_button
        normal_outline = button.itemcget(button.find_all()[0], "outline")
        button.event_generate("<FocusIn>")
        self.assertNotEqual(button.itemcget(button.find_all()[0], "outline"), normal_outline)
        button.event_generate("<FocusOut>")
        self.assertEqual(button.itemcget(button.find_all()[0], "outline"), normal_outline)

        with patch.object(button, "command") as activate:
            button.configure(state=tk.DISABLED)
            self.assertEqual(int(button.cget("takefocus")), 0)
            self.assertEqual(button._on_key_activate(None), "break")
            activate.assert_not_called()
        button.configure(state=tk.NORMAL)
        self.assertEqual(int(button.cget("takefocus")), 1)

    def test_failed_save_dialog_focus_follows_visual_order_and_return_activates_focused_action(
        self,
    ):
        controller = self.controller
        observed = {}

        def operate_dialog(dialog):
            buttons = [
                w for w in self._dialog_descendants(dialog) if isinstance(w, app.RoundedButton)
            ]
            observed["visual"] = [
                w.button_text for w in sorted(buttons, key=lambda w: w.winfo_rootx())
            ]
            focus = dialog.focus_lastfor()
            observed["initial"] = getattr(focus, "button_text", None)
            next_focus = focus.tk_focusNext()
            observed["after_tab"] = getattr(next_focus, "button_text", None)
            # Run the Tk binding locally so another foreground window cannot absorb it.
            observed["return_binding"] = self._invoke_key_binding(next_focus, "<Return>")
            if dialog.winfo_exists():
                dialog.destroy()

        controller.language = "en"
        self._when_dialog_ready(operate_dialog)
        result = controller._run_dialog(
            "Could not save settings",
            "Save failed.",
            (("stay", "stay"), ("retry", "retry"), ("quit_without_saving", "quit_without_saving")),
            default_result="stay",
            parent=self.root,
        )
        self.assertEqual(observed["visual"], ["Stay", "Retry", "Quit without saving"])
        self.assertEqual(observed["initial"], "Stay")
        self.assertEqual(observed["after_tab"], "Retry")
        self.assertEqual(observed["return_binding"], 3)  # Tcl break: no other binding runs.
        self.assertEqual(result, "retry")

    def test_failed_save_dismissal_keeps_window_open(self):
        controller = self.controller
        for dismissal in ("escape", "window_close"):
            with self.subTest(dismissal=dismissal):
                controller.language = "en"
                observed = {}

                def operate_dialog(dialog, observed=observed, dismissal=dismissal):
                    focus = dialog.focus_lastfor()
                    observed["initial"] = getattr(focus, "button_text", None)
                    if dismissal == "escape":
                        observed["escape_binding"] = self._invoke_key_binding(dialog, "<Escape>")
                    elif dismissal == "window_close":
                        dialog.tk.call(dialog.protocol("WM_DELETE_WINDOW"))
                    if dialog.winfo_exists():
                        dialog.destroy()

                self._when_dialog_ready(operate_dialog)
                with patch.object(
                    app, "_write_json_atomically", side_effect=PermissionError("write blocked")
                ):
                    controller.close()
                self.assertTrue(self.root.winfo_exists())
                self.assertFalse(controller.hotkey_stop_event.is_set())
                self.assertEqual(observed["initial"], "Stay")
                if dismissal == "escape":
                    self.assertEqual(observed["escape_binding"], 3)

    def test_close_stale_settings_explains_reopen_and_omits_retry(self):
        controller = self.controller
        self.assertTrue(controller._save_settings())
        changed = b'{"language":"vi","interval":"400"}'
        controller.settings_path.write_bytes(changed)
        controller.language = "en"
        with patch.object(controller, "_run_dialog", return_value="stay") as modal:
            controller.close()
        modal.assert_called_once()
        _title, message, actions = modal.call_args.args
        self.assertIn("Reopen the app", controller._tr(message))
        self.assertEqual(
            actions, (("stay", "stay"), ("quit_without_saving", "quit_without_saving"))
        )
        self.assertEqual(controller.settings_path.read_bytes(), changed)
        self.assertFalse(controller.hotkey_stop_event.is_set())

    def test_close_busy_settings_explains_lock_and_offers_retry(self):
        controller = self.controller
        controller.language = "en"
        with (
            patch.object(app.msvcrt, "locking", side_effect=PermissionError("busy")),
            patch.object(controller, "_run_dialog", return_value="stay") as modal,
        ):
            controller.close()
        modal.assert_called_once()
        _title, message, actions = modal.call_args.args
        self.assertIn("Another window is saving settings", controller._tr(message))
        self.assertIn(("retry", "retry"), actions)
        self.assertFalse(controller.hotkey_stop_event.is_set())

    def test_reset_defaults_restores_profile_and_hotkeys(self):
        self.controller.interval.set("500")
        self._respond_to_dialog("yes")
        with patch.object(self.controller, "apply_hotkeys", return_value=True):
            self.assertTrue(self.controller.reset_defaults())

        self.assertEqual(len(self.controller.enabled), app.DEFAULT_SKILL_COUNT)
        self.assertEqual(self.controller.interval.get(), "1000")
        self.assertEqual(self.controller.key_gap.get(), "80")
        self.assertEqual(
            self.controller._current_hotkey_specs()[app.HOTKEY_TOGGLE], ("Ctrl+Alt", "F6")
        )


class SchedulerTests(unittest.TestCase):
    def _controller(self):
        controller = object.__new__(app.SkillController)
        controller.game_path = r"c:\games\example.exe"
        controller.choosing_game = False
        controller.stopping = False
        controller.closing = False
        controller._modal_depth = 0
        controller.update_intent = False
        controller.update_package = None
        controller.runtime_state = "stopped"
        controller.runtime_state_label = Mock()
        controller.language = "en"
        controller.registered_hotkeys = [app.HOTKEY_STOP]
        controller.hotkey_apply_pending = False
        controller.hotkey_worker_failed = threading.Event()
        controller._stop_alias_masks = frozenset()
        controller._stop_alias_epochs = []
        controller.hotkey_notice = None
        controller.running = True
        controller._status_source = ("", {})
        controller.pending_release_keys = {}
        controller.held_skill_keys = {0: "1"}
        controller.pending_skill_slots = []
        controller.dispatch_batch_slots = set()
        controller.dispatch_batch_total = 0
        controller.dispatch_batch_sent = 0
        controller.enabled = [Mock(get=Mock(return_value=True))]
        controller.skill_next_press_at = [float("inf")]
        controller.cooldown_values = [0.0]
        controller.cooldown_configs = [None]
        controller.last_dispatch_at = float("-inf")
        controller.skill_modes = [Mock(get=Mock(return_value="Press"))]
        controller.interval_ms = 10000
        controller.key_gap_ms = 80
        controller.dispatch_after_id = None
        controller.after_id = None
        controller.release_after_id = None
        controller.root = Mock()
        controller._set_status = Mock()
        controller._release_held_skills = app.SkillController._release_held_skills.__get__(
            controller
        )
        controller._retry_pending_releases = app.SkillController._retry_pending_releases.__get__(
            controller
        )
        return controller

    def test_runtime_state_is_independent_of_feedback_and_tracks_focus(self):
        controller = self._controller()
        controller.language = "en"
        controller.update_intent = False
        controller.update_package = None
        controller.runtime_state = "stopped"
        controller.runtime_state_label = Mock()
        controller._render_runtime_state()
        self.assertEqual(
            controller.runtime_state_label.configure.call_args.kwargs["text"], "Stopped"
        )

        with (
            patch.object(
                app, "foreground_process_path", return_value=r"c:\games\example.exe"
            ) as foreground,
            patch.object(app, "release_key"),
        ):
            controller._tick()
            self.assertEqual(
                controller.runtime_state_label.configure.call_args.kwargs["text"], "Running"
            )
            controller._set_status("Settings saved")
            self.assertEqual(
                controller.runtime_state_label.configure.call_args.kwargs["text"], "Running"
            )
            foreground.return_value = r"c:\other\example.exe"
            controller._tick()
            self.assertEqual(
                controller.runtime_state_label.configure.call_args.kwargs["text"],
                "Waiting for selected game",
            )

        controller.language = "vi"
        controller._render_runtime_state()
        self.assertEqual(
            controller.runtime_state_label.configure.call_args.kwargs["text"], "Chờ game đã chọn"
        )

    def test_runtime_state_shows_release_until_stop_cleanup_succeeds(self):
        controller = self._controller_for_stop_dialog()
        controller.language = "en"
        controller.runtime_state = "running"
        controller.runtime_state_label = Mock()
        controller._showerror = Mock()
        with patch.object(app, "release_key", side_effect=[OSError("blocked"), None]):
            controller.stop()
            self.assertEqual(
                controller.runtime_state_label.configure.call_args.kwargs["text"], "Releasing keys"
            )
            controller.root.after.call_args.args[1]()
            self.assertEqual(
                controller.runtime_state_label.configure.call_args.kwargs["text"], "Stopped"
            )

    def test_held_input_bounds_focus_poll_interval(self):
        controller = self._controller()
        with patch.object(app, "foreground_process_path", return_value=r"c:\games\example.exe"):
            controller._tick()

        self.assertEqual(controller.root.after.call_args.args[0], 100)

    def test_held_input_releases_when_focus_is_lost(self):
        controller = self._controller()
        controller.skill_next_press_at = [float("inf")]
        with (
            patch.object(app, "foreground_process_path", return_value=r"c:\other\example.exe"),
            patch.object(app, "release_key") as release,
        ):
            controller._tick()

        release.assert_called_once_with("1")
        self.assertEqual(controller.held_skill_keys, {})
        self.assertEqual(controller.root.after.call_args.args[0], 250)

    def test_tap_dispatch_releases_key_and_updates_cooldown(self):
        controller = self._controller()
        controller.dispatch_after_id = None
        controller.pending_skill_slots = [0]
        controller.dispatch_batch_slots = {0}
        controller.dispatch_batch_total = 1
        controller.dispatch_batch_sent = 0
        controller.held_skill_keys = {}
        controller.skill_keys = [Mock(get=Mock(return_value="A"))]
        controller.skill_modes = [Mock(get=Mock(return_value="Press"))]
        controller.interval_ms = 1000

        with (
            patch.object(app, "foreground_process_path", return_value=r"c:\games\example.exe"),
            patch.object(app, "press_key") as press,
            patch.object(app, "release_key") as release,
            patch.object(app.time, "sleep"),
        ):
            app.SkillController._dispatch_next_skill(controller)

        press.assert_called_once_with("A")
        release.assert_called_once_with("A")
        self.assertEqual(controller.held_skill_keys, {})
        self.assertGreater(controller.skill_next_press_at[0], 0)

    def test_hold_dispatch_keeps_key_registered_as_held(self):
        controller = self._controller()
        controller.dispatch_after_id = None
        controller.pending_skill_slots = [0]
        controller.dispatch_batch_slots = {0}
        controller.dispatch_batch_total = 1
        controller.dispatch_batch_sent = 0
        controller.held_skill_keys = {}
        controller.skill_keys = [Mock(get=Mock(return_value="1"))]
        controller.skill_modes = [Mock(get=Mock(return_value="Hold"))]

        with (
            patch.object(app, "foreground_process_path", return_value=r"c:\games\example.exe"),
            patch.object(app, "press_key") as press,
            patch.object(app, "release_key") as release,
        ):
            app.SkillController._dispatch_next_skill(controller)

        press.assert_called_once_with("1")
        release.assert_not_called()
        self.assertEqual(controller.held_skill_keys, {0: "1"})
        self.assertEqual(controller.skill_next_press_at[0], float("inf"))

    def _controller_for_stop_dialog(self):
        controller = self._controller()
        controller.game_path = app.normalize_game_path(sys.executable)
        controller.interval = Mock(get=Mock(return_value="1000"))
        controller.key_gap = Mock(get=Mock(return_value="80"))
        controller.skill_keys = [Mock(get=Mock(return_value="1"))]
        controller.cooldowns = [Mock(get=Mock(return_value="0"))]
        controller.hotkey_specs = {
            app.HOTKEY_TOGGLE: ("Ctrl+Alt", "F6"),
            app.HOTKEY_STOP: ("Ctrl+Alt", "F7"),
        }
        controller.toggle_button = Mock()
        controller._set_run_configuration_locked = Mock()
        controller._settings_save_failure = None
        controller._save_settings = Mock()
        controller._tick = Mock()
        controller._profile_has_unsaved_changes = Mock(return_value=False)
        controller.hotkey_stop_event = Mock()
        controller.hotkey_thread = Mock()
        return controller

    def test_close_save_failure_defaults_to_staying_open_and_blocks_reentry(self):
        controller = self._controller_for_stop_dialog()
        controller.stop = Mock()
        controller._save_settings.return_value = False

        def dismiss_dialog(*args, **kwargs):
            controller.close()
            controller.toggle()
            return kwargs["default_result"]

        controller.running = False
        controller.held_skill_keys.clear()
        controller._run_dialog = Mock(side_effect=dismiss_dialog)
        controller.close()

        controller._run_dialog.assert_called_once()
        self.assertEqual(controller._run_dialog.call_args.kwargs["default_result"], "stay")
        controller._save_settings.assert_called_once()
        controller.stop.assert_called_once()
        controller.root.destroy.assert_not_called()
        controller.hotkey_stop_event.set.assert_not_called()
        controller._tick.assert_not_called()

        controller.start()
        self.assertTrue(controller.running)

    def test_close_can_retry_setting_save_before_exiting(self):
        controller = self._controller_for_stop_dialog()
        controller.stop = Mock()
        controller._save_settings.side_effect = [False, True]
        controller._run_dialog = Mock(return_value="retry")

        controller.close()

        self.assertEqual(controller._save_settings.call_count, 2)
        controller._run_dialog.assert_called_once()
        controller.root.destroy.assert_called_once()
        controller.hotkey_stop_event.set.assert_called_once()

    def test_close_can_explicitly_quit_without_saving_after_failure(self):
        controller = self._controller_for_stop_dialog()
        controller.stop = Mock()
        controller._save_settings.return_value = False
        controller._run_dialog = Mock(return_value="quit_without_saving")

        controller.close()

        self.assertIn(
            ("quit_without_saving", "quit_without_saving"), controller._run_dialog.call_args.args[2]
        )
        controller._save_settings.assert_called_once()
        controller.root.destroy.assert_called_once()

    def test_stop_warning_blocks_nested_restart_even_after_release_succeeds(self):
        controller = self._controller_for_stop_dialog()

        def run_modal_events(*args, **kwargs):
            controller.root.after.call_args.args[1]()
            controller.toggle()

        controller._showerror = Mock(side_effect=run_modal_events)
        with (
            patch.object(app, "release_key", side_effect=[OSError("blocked"), None]),
            patch.object(app, "press_key") as press,
        ):
            controller.stop()

        self.assertFalse(controller.running)
        self.assertEqual(controller.pending_release_keys, {})
        controller._tick.assert_not_called()
        controller._set_run_configuration_locked.assert_called_once_with(False)
        press.assert_not_called()

        controller.start()
        self.assertTrue(controller.running)
        controller._tick.assert_called_once()
        self.assertEqual(controller._set_run_configuration_locked.call_args.args, (True,))

    def test_stop_warning_blocks_nested_stop_and_close(self):
        controller = self._controller_for_stop_dialog()

        def run_modal_events(*args, **kwargs):
            controller.root.after.call_args.args[1]()
            controller.stop()
            controller.close()

        controller._showerror = Mock(side_effect=run_modal_events)
        with patch.object(app, "release_key", side_effect=[OSError("blocked"), None]):
            controller.stop()

        controller._set_run_configuration_locked.assert_called_once_with(False)
        controller.root.destroy.assert_not_called()
        controller._showerror.assert_called_once()
        controller.close()
        controller.root.destroy.assert_called_once()

    def test_stop_retries_key_release_without_dispatching(self):
        controller = self._controller()
        controller.after_id = "tick"
        controller.dispatch_after_id = "dispatch"
        controller.release_after_id = None
        controller._set_run_configuration_locked = Mock()
        controller.hotkey_specs = {
            app.HOTKEY_TOGGLE: ("Ctrl+Alt", "F6"),
            app.HOTKEY_STOP: ("Ctrl+Alt", "F7"),
        }
        controller.toggle_button = Mock()
        controller._showerror = Mock()

        with (
            patch.object(
                app, "release_key", side_effect=[OSError("blocked"), OSError("blocked"), None]
            ) as release,
            patch.object(app, "press_key") as press,
        ):
            controller.stop()
            self.assertFalse(controller.running)
            self.assertEqual(controller.pending_release_keys, {0: "1"})
            controller._set_status.assert_called_once_with("Đang thử nhả phím/nút chưa xác nhận")
            self.assertEqual(controller.root.after.call_args.args[0], 250)
            controller.root.after.call_args.args[1]()
            self.assertEqual(controller.pending_release_keys, {0: "1"})
            controller.skill_next_press_at.clear()  # The old slot was removed while stopped.
            controller.root.after.call_args.args[1]()

        self.assertEqual(release.call_count, 3)
        self.assertEqual(controller.pending_release_keys, {})
        self.assertEqual(controller.root.after.call_count, 2)
        controller._set_status.assert_called_with("Đã dừng · Chờ bạn bắt đầu")
        self.assertEqual(controller._set_status.call_count, 2)
        controller._showerror.assert_called_once()
        press.assert_not_called()

    def test_key_gap_survives_batch_boundary_and_early_callback(self):
        controller = self._controller()
        controller.held_skill_keys = {}
        controller.after_id = None
        controller.enabled *= 2
        controller.skill_keys = [Mock(get=Mock(return_value="A")), Mock(get=Mock(return_value="B"))]
        controller.skill_modes = [Mock(get=Mock(return_value="Press"))] * 2
        controller.skill_next_press_at = [0.0, 0.0]
        controller.cooldown_values = [0.125, 0.0]
        controller.key_gap_ms = 125
        controller.root.after.side_effect = lambda ms, callback: (ms, callback)

        with (
            patch.object(app, "foreground_process_path", return_value=r"c:\games\example.exe"),
            patch.object(app, "press_key") as press,
            patch.object(app, "release_key"),
            patch.object(app.time, "sleep"),
            patch.object(app.time, "monotonic", return_value=10.0) as clock,
        ):
            controller._tick()
            gap_callback = controller.root.after.call_args_list[0].args[1]
            clock.return_value = 10.125
            gap_callback()
            self.assertEqual(controller.skill_next_press_at, [10.125, 20.125])
            self.assertEqual(controller.root.after.call_args.args[0], 125)
            clock.return_value = 10.126
            controller.root.after.call_args.args[1]()  # An already queued/early tick.
            self.assertEqual([item.args[0] for item in press.call_args_list], ["A", "B"])
            clock.return_value = 10.250
            controller.dispatch_after_id[1]()

        self.assertEqual([item.args[0] for item in press.call_args_list], ["A", "B", "A"])

    def test_restart_preserves_only_the_same_skill_deadline(self):
        for edit in ("none", "key", "mode", "cooldown", "default interval"):
            with self.subTest(edit=edit):
                c = self._controller_for_stop_dialog()
                c.running = False
                c.held_skill_keys.clear()
                c.skill_next_press_at[0] = 0.0
                c.cooldowns[0].get.return_value = "0" if edit == "default interval" else "3600"
                c.start()
                self.assertTrue(c.running)
                c.skill_next_press_at[0] = 3610.0
                c.stop()
                if edit == "key":
                    c.skill_keys[0].get.return_value = "B"
                elif edit == "mode":
                    c.skill_modes[0].get.return_value = "Hold"
                elif edit == "cooldown":
                    c.cooldowns[0].get.return_value = "0"
                elif edit == "default interval":
                    c.interval.get.return_value = "200"
                c.start()
                self.assertEqual(c.skill_next_press_at[0], 3610.0 if edit == "none" else 0.0)

    def test_failed_key_release_remains_tracked(self):
        controller = self._controller()
        controller.held_skill_keys = {0: "1"}
        with patch.object(app, "release_key", side_effect=OSError("blocked")):
            self.assertFalse(controller._release_held_skills(show_errors=False))

        self.assertEqual(controller.pending_release_keys, {0: "1"})
        self.assertTrue(controller.held_skill_keys == {})


class HotkeyWorkerTests(unittest.TestCase):
    def test_initial_and_apply_registration_failure_keeps_previous_specs(self):
        controller = object.__new__(app.SkillController)
        controller.hotkey_events = queue.Queue()
        controller.hotkey_commands = queue.Queue()
        controller.hotkey_stop_event = threading.Event()
        initial = {
            app.HOTKEY_TOGGLE: ("Ctrl+Alt", "F6"),
            app.HOTKEY_STOP: ("Ctrl+Alt", "F7"),
        }
        requested = {
            app.HOTKEY_TOGGLE: ("Ctrl+Shift", "F11"),
            app.HOTKEY_STOP: ("Ctrl+Shift", "F12"),
        }
        failure = (app.HOTKEY_TOGGLE, 1409)
        controller.hotkey_commands.put(("apply", requested))

        with patch.object(
            app.SkillController,
            "_register_hotkey_specs",
            side_effect=[([], failure), ([], failure), ([], failure)],
        ):
            worker = threading.Thread(target=controller._hotkey_worker, args=(initial,))
            worker.start()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and controller.hotkey_events.qsize() < 2:
                time.sleep(0.01)
            controller.hotkey_stop_event.set()
            worker.join(timeout=1)

        events = [controller.hotkey_events.get_nowait(), controller.hotkey_events.get_nowait()]
        self.assertEqual(events[0][0], "registration_error")
        self.assertEqual(events[1][0], "apply_failed")
        self.assertEqual(events[1][3], initial)
        self.assertEqual(events[1][5], [])


class CompactLayoutTests(unittest.TestCase):
    def test_closed_selectors_scroll_their_owner_without_changing_values_at_large_scale(self):
        with (
            tempfile.TemporaryDirectory() as app_data,
            patch.dict(os.environ, {"APPDATA": app_data}),
            patch.object(app.SkillController, "_hotkey_worker", lambda *_args: None),
            patch.object(app.SkillController, "_poll_hotkeys", lambda *_args: None),
        ):
            try:
                root = tk.Tk()
            except tk.TclError as error:
                self.skipTest(f"Tk is unavailable: {error}")
            self.addCleanup(destroy_tk_root, root)
            self.addCleanup(root.tk.call, "tk", "scaling", root.tk.call("tk", "scaling"))
            root.tk.call("tk", "scaling", 192 / 72)
            c = app.SkillController(root)
            root.geometry("480x660-5000+0")
            root.update()

            combo = c.skill_key_combos[0]
            before = combo.get()
            c.main_canvas.yview_moveto(0)
            c.skill_canvas.yview_moveto(0)
            main_top = c.main_canvas.yview()[0]
            self.assertLess(c.skill_canvas.yview()[1], 1)
            combo.event_generate("<MouseWheel>", delta=-120)
            root.update()
            self.assertEqual(combo.get(), before)
            self.assertGreater(c.skill_canvas.yview()[0], 0)
            self.assertEqual(c.main_canvas.yview()[0], main_top)

            # At the top of both viewports, the event still must not cycle a key.
            combo.current(1)
            before = combo.get()
            c.skill_canvas.yview_moveto(0)
            combo.event_generate("<MouseWheel>", delta=120)
            root.update()
            self.assertEqual(combo.get(), before)
            self.assertEqual(c.skill_canvas.yview()[0], 0)

            c.workspace.select(c.settings_page)
            root.update()
            c.main_canvas.yview_moveto(0)
            self.assertLess(c.main_canvas.yview()[1], 1)
            combo = c.hotkey_combos[0]
            before = combo.get()
            combo.event_generate("<MouseWheel>", delta=-120)
            root.update()
            self.assertEqual(combo.get(), before)
            self.assertGreater(c.main_canvas.yview()[0], 0)

    def test_skill_rows_reflow_and_bottom_actions_fit_at_large_text_scale(self):
        with (
            tempfile.TemporaryDirectory() as app_data,
            patch.dict(os.environ, {"APPDATA": app_data}),
            patch.object(app.SkillController, "_hotkey_worker", lambda *_args: None),
            patch.object(app.SkillController, "_poll_hotkeys", lambda *_args: None),
        ):
            try:
                root = tk.Tk()
            except tk.TclError as error:
                self.skipTest(f"Tk is unavailable: {error}")
            self.addCleanup(destroy_tk_root, root)
            self.addCleanup(root.tk.call, "tk", "scaling", root.tk.call("tk", "scaling"))
            root.tk.call("tk", "scaling", 192 / 72)
            controller = app.SkillController(root)
            root.geometry("440x660-5000+0")
            controller._set_status("Waiting for selected game. " * 8)
            for language in ("vi", "en"):
                with self.subTest(language=language):
                    controller.language = language
                    controller._apply_language()
                    root.update()
                    self.assertTrue(controller.skill_compact_layout)
                    self.assertFalse(controller.skill_header_frame.winfo_viewable())
                    group, key = controller.skill_group_combos[0], controller.skill_key_combos[0]
                    self.assertLess(group.winfo_rooty(), key.winfo_rooty())
                    self.assertEqual(group.xview(), (0.0, 1.0))
                    self.assertEqual(key.xview(), (0.0, 1.0))
                    for button in (
                        controller.toggle_button,
                        controller.stop_button,
                        controller.language_button,
                    ):
                        self.assertTrue(button.winfo_viewable())
                        self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                        self.assertLessEqual(
                            button.winfo_rootx() + button.winfo_width(),
                            root.winfo_rootx() + root.winfo_width(),
                        )
                        self.assertLessEqual(
                            button.winfo_rooty() + button.winfo_height(),
                            root.winfo_rooty() + root.winfo_height(),
                        )

    def test_primary_controls_remain_reachable_at_large_text_scale(self):
        with (
            tempfile.TemporaryDirectory() as app_data,
            patch.dict(os.environ, {"APPDATA": app_data}),
            patch.object(app.SkillController, "_hotkey_worker", lambda *_args: None),
            patch.object(app.SkillController, "_poll_hotkeys", lambda *_args: None),
        ):
            try:
                root = tk.Tk()
            except tk.TclError as error:
                self.skipTest(f"Tk is unavailable: {error}")
            self.addCleanup(destroy_tk_root, root)
            original_scaling = root.tk.call("tk", "scaling")
            self.addCleanup(root.tk.call, "tk", "scaling", original_scaling)
            root.tk.call("tk", "scaling", 192 / 72)
            controller = app.SkillController(root)
            root.geometry("480x660-5000+0")
            for language in ("vi", "en"):
                with self.subTest(language=language):
                    controller.language = language
                    controller._apply_language()
                    root.update()
                    controller.workspace.select(controller.workspace.tabs()[1])
                    root.update()
                    root.minsize(480, 360)
                    root.geometry("480x360-5000+0")
                    root.update()
                    self.assertTrue(controller.main_scrollbar.winfo_ismapped())
                    controller.main_canvas.yview_moveto(0)
                    root.update()
                    controller.apply_hotkeys_button.event_generate("<FocusIn>")
                    root.update()
                    self.assertGreater(controller.main_canvas.yview()[0], 0.0)
                    button = controller.apply_hotkeys_button
                    bottom = button.winfo_height()
                    while button.master is not controller.main_canvas:
                        bottom += button.winfo_y()
                        button = button.master
                    self.assertLessEqual(
                        bottom,
                        controller.main_canvas.canvasy(controller.main_canvas.winfo_height()),
                    )
                    timing_panel = controller.interval_entry.master
                    for label in timing_panel.grid_slaves(column=0):
                        self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth())
                    for button in (controller.toggle_button, controller.stop_button):
                        self.assertTrue(button.winfo_ismapped())
                        self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                        self.assertGreaterEqual(button.winfo_height(), button.winfo_reqheight())
                        self.assertLessEqual(
                            button.winfo_rootx() + button.winfo_width(),
                            root.winfo_rootx() + root.winfo_width(),
                        )
                        self.assertLessEqual(
                            button.winfo_rooty() + button.winfo_height(),
                            root.winfo_rooty() + root.winfo_height(),
                        )


if __name__ == "__main__":
    unittest.main()
