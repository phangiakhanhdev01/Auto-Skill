import os
import tempfile
import tkinter as tk
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import auto_skill as app
from tests.tk_helpers import destroy_tk_root


class FooterLayoutTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        app_data = contexts.enter_context(tempfile.TemporaryDirectory())
        contexts.enter_context(patch.dict(os.environ, {"APPDATA": app_data}))
        contexts.enter_context(patch.object(app.SkillController, "_hotkey_worker"))
        contexts.enter_context(patch.object(app.SkillController, "_poll_hotkeys"))
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk is unavailable: {error}")
        self.addCleanup(destroy_tk_root, self.root)
        original_scaling = self.root.tk.call("tk", "scaling")
        self.addCleanup(self.root.tk.call, "tk", "scaling", original_scaling)
        self.root.tk.call("tk", "scaling", 96 / 72)
        self.controller = app.SkillController(self.root)
        self.root.geometry("480x660-5000+0")
        self.root.update()

    def action_positions(self):
        c = self.controller
        return tuple(
            (button.winfo_rootx(), button.winfo_rooty())
            for button in (c.toggle_button, c.stop_button)
        )

    def test_footer_actions_stay_fixed_when_status_wraps_on_each_tab(self):
        c = self.controller
        status = next(
            widget
            for widget in c.runtime_state_label.master.winfo_children()
            if str(widget.cget("textvariable")) == str(c.status)
        )
        long_status = "The selected game is ready and waiting for the next skill cooldown. " * 2
        for language in ("vi", "en"):
            c.language = language
            c._apply_language()
            for page in c.workspace.tabs():
                with self.subTest(language=language, page=c.workspace.tab(page, "text")):
                    c.workspace.select(page)
                    c._set_status("Ready")
                    self.root.update()
                    initial = self.action_positions()
                    self.assertLess(initial[0][0], initial[1][0])
                    self.assertEqual(initial[0][1], initial[1][1])
                    self.assertEqual(c.toggle_button.tk_focusNext(), c.stop_button)
                    single_line_height = status.winfo_height()

                    c._set_status(long_status)
                    self.root.update()
                    self.assertTrue(status.winfo_viewable())
                    self.assertGreater(status.winfo_height(), single_line_height)
                    self.assertEqual(self.action_positions(), initial)

    def test_footer_actions_stay_fixed_when_update_notice_appears(self):
        c = self.controller
        initial = self.action_positions()
        c._set_update_state("ready")
        self.root.update()
        self.assertTrue(c.update_notice.winfo_viewable())
        self.assertEqual(self.action_positions(), initial)
