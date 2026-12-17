import json
import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import auto_skill as app
from tests.tk_helpers import destroy_tk_root


class SkillLabelTests(unittest.TestCase):
    def setUp(self):
        app_data = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {"APPDATA": app_data}))
        self.enterContext(
            patch.multiple(
                app.SkillController,
                _hotkey_worker=lambda *_args: None,
                _poll_hotkeys=lambda *_args: None,
                _auto_update_check=lambda *_args: None,
                _poll_update=lambda *_args: None,
            )
        )
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk is unavailable: {error}")
        self.addCleanup(destroy_tk_root, self.root)
        original_scaling = self.root.tk.call("tk", "scaling")
        self.addCleanup(self.root.tk.call, "tk", "scaling", original_scaling)
        self.root.tk.call("tk", "scaling", 96 / 72)
        self.controller = app.SkillController(self.root)
        self.root.update()

    def test_long_labels_fit_in_both_languages_at_default_width(self):
        controller = self.controller
        representative_keys = ("F12", "Mũi tên xuống", "Windows phải", "Chuột giữa")
        controller._apply_profile_data(
            controller.active_profile_name,
            {"skills": [{"key": key} for key in representative_keys]},
        )
        for language in ("vi", "en"):
            with self.subTest(language=language):
                if controller.language != language:
                    controller.toggle_language()
                self.root.update()
                self.assertEqual(self.root.winfo_width(), 480)
                self.assertFalse(controller.skill_compact_layout)
                for row, key in enumerate(representative_keys):
                    controls = [
                        control
                        for control, _state in controller.skill_row_controls[6 * row : 6 * row + 6]
                    ]
                    self.assertEqual(
                        {int(control.grid_info()["row"]) for control in controls}, {row}
                    )
                    right = controls[-1].winfo_x() + controls[-1].winfo_width()
                    self.assertLessEqual(right, controller.skill_canvas.winfo_width())
                    for combo, label in (
                        (controller.skill_group_combos[row], controller._tr(app.KEY_TO_GROUP[key])),
                        (controller.skill_key_combos[row], controller._tr(key)),
                    ):
                        with self.subTest(label=label):
                            self.assertEqual(combo.get(), label)
                            self.assertIn(label, combo.cget("values"))
                            self.assertEqual(combo.grid_info()["row"], row)
                            self.assertEqual(combo.xview(), (0.0, 1.0))

    def test_skill_inputs_share_row_edges_and_workspace_alignment(self):
        c = self.controller
        for language in ("vi", "en"):
            with self.subTest(language=language):
                if c.language != language:
                    c.toggle_language()
                self.root.update()
                self.assertFalse(c.skill_compact_layout)
                self.assertEqual(c.skill_canvas.winfo_rootx(), c.game_button.winfo_rootx())
                self.assertEqual(c.skill_canvas.winfo_rootx(), c.toggle_button.winfo_rootx())
                first_control_edges = None
                for row in range(len(c.skill_key_combos)):
                    controls = [
                        control for control, _ in c.skill_row_controls[6 * row : 6 * row + 6]
                    ]
                    inputs = controls[1:]
                    # Clam can round a readonly combobox one pixel shorter on
                    # a high-DPI display, even after pinning Tk text scaling.
                    centers = [w.winfo_rooty() + w.winfo_height() / 2 for w in inputs]
                    self.assertLessEqual(max(centers) - min(centers), 1)
                    for widget in inputs:
                        self.assertAlmostEqual(
                            widget.winfo_height(), app.Rhea.control_height(self.root), delta=1
                        )
                    edges = [(w.winfo_rootx(), w.winfo_width()) for w in inputs]
                    if first_control_edges is None:
                        first_control_edges = edges
                    self.assertEqual(edges, first_control_edges)
                    for heading, control in zip(c.skill_header_labels, controls):
                        self.assertEqual(heading.winfo_rootx(), control.winfo_rootx())

    def test_tabs_and_footer_utility_controls_stay_in_place(self):
        c = self.controller
        self.assertLessEqual(c.workspace.winfo_y(), 4)
        action_edges = None
        for tab in c.workspace.tabs():
            with self.subTest(tab=tab):
                c.workspace.select(tab)
                previous_language = c.language
                c.language_button.event_generate("<ButtonPress-1>", x=5, y=5)
                c.language_button.event_generate("<ButtonRelease-1>", x=5, y=5)
                self.assertNotEqual(c.language, previous_language)
                c.status.set("Long status text. " * 20)
                self.root.update()
                self.assertEqual(
                    c.language_button.button_text, "EN" if c.language == "vi" else "VI"
                )
                version = c.version_label
                self.assertEqual(version.cget("text"), f"v{app.APP_VERSION}")
                self.assertTrue(version.winfo_ismapped())
                self.assertTrue(c.language_button.winfo_ismapped())
                self.assertLess(version.winfo_rootx(), c.language_button.winfo_rootx())
                right = c.language_button.winfo_rootx() + c.language_button.winfo_width()
                self.assertEqual(right, self.root.winfo_rootx() + 480 - app.Rhea.WINDOW_SIDE_INSET)
                edges = []
                for button in (c.toggle_button, c.stop_button):
                    y = button.winfo_rooty()
                    self.assertAlmostEqual(
                        y + button.winfo_height() / 2,
                        c.language_button.winfo_rooty() + c.language_button.winfo_height() / 2,
                        delta=1,
                    )
                    self.assertLess(
                        button.winfo_rootx() + button.winfo_width(), version.winfo_rootx()
                    )
                    edges.append(y)
                if action_edges is None:
                    action_edges = edges
                self.assertEqual(edges, action_edges)
                self.assertLess(c.runtime_state_label.winfo_rooty(), edges[0])

    def test_cooldown_header_keeps_its_unit_on_one_line_at_default_width(self):
        c = self.controller
        for language in ("vi", "en"):
            with self.subTest(language=language):
                if c.language != language:
                    c.toggle_language()
                self.root.update()
                header = c.skill_header_labels[-1]
                self.assertFalse(c.skill_compact_layout)
                self.assertTrue(header.winfo_ismapped())
                self.assertTrue(header.cget("text").endswith("(s)"))
                self.assertGreaterEqual(
                    int(header.cget("wraplength")), c.skill_header_font.measure(header.cget("text"))
                )
                self.assertLessEqual(
                    header.winfo_x() + header.winfo_width(), c.skill_header_frame.winfo_width()
                )

    def test_long_list_preserves_one_line_rows_with_scrollbar_and_three_digit_numbers(self):
        controller = self.controller
        controller._apply_profile_data(
            controller.active_profile_name,
            {"skills": [{"key": key} for key in list(app.KEY_BINDINGS)[:105]]},
        )
        self.root.update()
        self.assertEqual(self.root.winfo_width(), 480)
        self.assertTrue(controller.skill_scrollbar.winfo_ismapped())
        self.assertFalse(controller.skill_compact_layout)
        for combo in controller.skill_group_combos + controller.skill_key_combos:
            self.assertEqual(combo.xview(), (0.0, 1.0))

    def test_selecting_long_localized_labels_preserves_canonical_profile_values(self):
        controller = self.controller
        controller.toggle_language()
        group_combo = controller.skill_group_combos[0]
        key_combo = controller.skill_key_combos[0]
        group_combo.current(group_combo.cget("values").index("Navigation"))
        group_combo.event_generate("<<ComboboxSelected>>")
        key_combo.current(key_combo.cget("values").index("Right Windows"))
        self.assertTrue(controller.save_selected_profile())
        values = json.loads(controller.settings_path.read_text(encoding="utf-8"))
        profiles = json.loads(controller.profiles_path.read_text(encoding="utf-8"))
        for skills in (
            values["skills"],
            profiles["profiles"][controller.active_profile_name]["skills"],
        ):
            self.assertEqual(skills[0]["group"], "Điều hướng")
            self.assertEqual(skills[0]["key"], "Windows phải")
        controller.toggle_language()
        self.assertEqual(group_combo.get(), "Điều hướng")
        self.assertEqual(key_combo.get(), "Windows phải")
