import tkinter as tk
import unittest
from tkinter import ttk
from unittest.mock import patch

import auto_skill as app
from tests.tk_helpers import destroy_tk_root


class PickerPresentationTests(unittest.TestCase):
    def test_picker_uses_primary_action_and_disambiguates_long_or_matching_names(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(destroy_tk_root, root)
        view = app.SkillController.__new__(app.SkillController)
        view.root = root
        view.language = "en"
        view._configure_style()
        title = "A very long application window title " * 8
        candidates = [
            app.GameWindow(10, 20, title, r"c:\apps\example.exe"),
            app.GameWindow(11, 21, title, r"c:\other\example.exe"),
        ]
        observed = {}

        def walk(parent):
            for widget in parent.winfo_children():
                yield widget
                yield from walk(widget)

        def inspect():
            dialog = root.winfo_children()[0]
            widgets = list(walk(dialog))
            table = next(w for w in widgets if isinstance(w, ttk.Treeview))
            observed["styles"] = [
                str(w.cget("style")) for w in widgets if isinstance(w, ttk.Button)
            ]
            observed["disabled"] = any(
                w.instate(["disabled"]) for w in widgets if isinstance(w, ttk.Button)
            )
            table.selection_set(table.get_children()[1])
            table.event_generate("<<TreeviewSelect>>")
            dialog.update_idletasks()
            observed["details"] = [
                str(w.get()) if isinstance(w, ttk.Entry) else str(w.cget("text"))
                for w in widgets
                if isinstance(w, (ttk.Entry, ttk.Label))
            ]
            dialog.destroy()

        def safe_inspect():
            try:
                inspect()
            finally:
                for dialog in root.winfo_children():
                    if isinstance(dialog, tk.Toplevel):
                        dialog.destroy()

        with patch.object(app, "list_game_windows", return_value=candidates):
            root.after(80, safe_inspect)
            self.assertEqual(view._pick_game_path(), "")
        self.assertIn("Picker.Primary.TButton", observed["styles"])
        self.assertTrue(observed["disabled"])
        self.assertIn(candidates[1].path, observed["details"])
        self.assertIn(title, observed["details"])

    def test_empty_search_message_is_inside_list(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(destroy_tk_root, root)
        view = app.SkillController.__new__(app.SkillController)
        view.root = root
        view.language = "en"
        view._configure_style()
        observed = {}

        def inspect():
            dialog = root.winfo_children()[0]
            try:
                frames = dialog.winfo_children()
                search = next(w for w in frames[0].winfo_children() if isinstance(w, ttk.Entry))
                label = next(w for w in frames[1].winfo_children() if isinstance(w, ttk.Label))
                observed["initial"] = label.winfo_manager()
                search.insert(0, "not-a-match")
                observed["empty"] = (label.winfo_manager(), str(label.cget("text")))
                search.delete(0, tk.END)
                observed["restored"] = label.winfo_manager()
            finally:
                dialog.destroy()

        candidate = app.GameWindow(10, 20, "Example", r"c:\apps\example.exe")
        with patch.object(app, "list_game_windows", return_value=[candidate]):
            root.after(80, inspect)
            self.assertEqual(view._pick_game_path(), "")
        self.assertEqual(
            observed, {"initial": "", "empty": ("place", "No matching windows."), "restored": ""}
        )

    def test_picker_actions_fit_a_460_pixel_window_at_large_text_scale(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(destroy_tk_root, root)
        original_scaling = root.tk.call("tk", "scaling")
        self.addCleanup(root.tk.call, "tk", "scaling", original_scaling)
        root.tk.call("tk", "scaling", 2.6667)
        view = app.SkillController.__new__(app.SkillController)
        view.root = root
        view.language = "vi"
        view._configure_style()
        observed = {}

        def buttons_in(parent):
            for widget in parent.winfo_children():
                if isinstance(widget, ttk.Button):
                    yield widget
                yield from buttons_in(widget)

        def inspect():
            dialog = root.winfo_children()[0]
            try:
                observed["minimum"] = dialog.minsize()[0]
                dialog.geometry("460x310")
                dialog.update()
                buttons = list(buttons_in(dialog))
                observed["button_count"] = len(buttons)
                observed["inside"] = all(
                    0
                    <= button.winfo_rootx() - dialog.winfo_rootx()
                    < button.winfo_rootx() - dialog.winfo_rootx() + button.winfo_width()
                    <= 460
                    and 0
                    <= button.winfo_rooty() - dialog.winfo_rooty()
                    < button.winfo_rooty() - dialog.winfo_rooty() + button.winfo_height()
                    <= 310
                    for button in buttons
                )
            finally:
                dialog.destroy()

        with patch.object(app, "list_game_windows", return_value=[]):
            root.after(80, inspect)
            self.assertEqual(view._pick_game_path(), "")
        self.assertLessEqual(observed["minimum"], 460)
        self.assertEqual(observed["button_count"], 4)
        self.assertTrue(observed["inside"])
