import os
import sys
import tempfile
import tkinter as tk
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import auto_skill as app


class RuntimeSafetyTests(unittest.TestCase):
    real_hotkey_worker = staticmethod(app.SkillController._hotkey_worker)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        app_data = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, {"APPDATA": app_data}))
        stack.enter_context(patch.object(app.SkillController, "_hotkey_worker"))
        for method in ("SendInput", "RegisterHotKey", "UnregisterHotKey"):
            stack.enter_context(
                patch.object(app.user32, method, side_effect=AssertionError("Native input blocked"))
            )
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk is unavailable: {error}")
        self.addCleanup(self._destroy_root)
        with patch.object(app.SkillController, "_poll_hotkeys"):
            self.controller = app.SkillController(self.root)
        self.root.geometry("480x660-5000+0")
        self.root.update()
        self.controller.game_path = app.normalize_game_path(sys.executable)

    def _destroy_root(self):
        for callback in self.root.tk.splitlist(self.root.tk.call("after", "info")):
            self.root.after_cancel(callback)
        self.root.destroy()

    def test_stop_shortcut_must_be_confirmed_and_recovers_after_conflict(self):
        c = self.controller
        with patch.object(c, "_tick") as tick, patch.object(self.root, "after"):
            c.start()
            tick.assert_not_called()
            self.assertFalse(c.running)
            self.assertEqual(c.toggle_button.button_state, tk.DISABLED)
            c.hotkey_events.put(("registration_error", (app.HOTKEY_STOP, 1409), c.hotkey_specs))
            c._poll_hotkeys()
            c.toggle_language()
            self.assertIn("already in use", c.status.get())
            c._set_status("Ready")
            self.assertIn("Emergency Stop", c.status.get())
            c.start()
            tick.assert_not_called()
            c.hotkey_events.put(("applied", c.hotkey_specs, list(c.hotkey_specs)))
            c._poll_hotkeys()
            self.assertEqual(c.toggle_button.button_state, tk.NORMAL)
            c.start()
            tick.assert_called_once()

    def test_rebind_rejects_running_and_blocks_start_until_apply_ack(self):
        c = self.controller
        with patch.object(c, "_tick") as tick, patch.object(self.root, "after"):
            c.hotkey_events.put(("registered", list(c.hotkey_specs)))
            c._poll_hotkeys()
            c.start()
            self.assertFalse(c.apply_hotkeys())
            self.assertTrue(c.hotkey_commands.empty())
            c.stop()
            self.assertTrue(c.apply_hotkeys())
            c.hotkey_events.put(("hotkey", app.HOTKEY_TOGGLE))
            c._poll_hotkeys()
            self.assertFalse(c.running)
            self.assertEqual(tick.call_count, 1)
            self.assertFalse(c.apply_hotkeys())
            c.hotkey_events.put(("applied", c.hotkey_specs, list(c.hotkey_specs)))
            c._poll_hotkeys()
            c.start()
            self.assertEqual(tick.call_count, 2)

    def test_worker_exit_stops_pending_dispatch_and_releases_held_key(self):
        c = self.controller
        with (
            patch.object(c, "_register_hotkey_specs", return_value=(list(c.hotkey_specs), None)),
            patch.object(app.user32, "PeekMessageW", side_effect=OSError("worker unavailable")),
            patch.object(app.user32, "UnregisterHotKey"),
        ):
            self.real_hotkey_worker(c, c.hotkey_specs)
        c.running = True
        c.held_skill_keys[0] = "A"
        c.pending_skill_slots = [1]
        with (
            patch.object(app, "press_key") as press,
            patch.object(app, "release_key") as release,
            patch.object(self.root, "after"),
        ):
            c._dispatch_next_skill()
            self.assertFalse(c.running)
            press.assert_not_called()
            release.assert_called_once_with("A")
            c._poll_hotkeys()
            c.language = "en"
            c._set_status("Ready")
            self.assertIn("Restart", c.status.get())
            self.assertEqual(c.toggle_button.button_state, tk.DISABLED)
            self.assertFalse(c.apply_hotkeys())

    def test_apply_feedback_does_not_block_the_next_emergency_stop(self):
        c = self.controller
        specs = {app.HOTKEY_TOGGLE: ("Ctrl", "F6"), app.HOTKEY_STOP: ("Ctrl", "F7")}
        c.running = True
        c.hotkey_events.put(("applied", specs, list(specs)))
        c.hotkey_events.put(("hotkey", app.HOTKEY_STOP))
        with (
            patch.object(self.root, "after") as poll,
            patch.object(c, "_showinfo", side_effect=AssertionError("Feedback must not block")),
        ):
            c._poll_hotkeys()
        self.assertFalse(c.running, "Emergency Stop must not wait for dismissal")
        poll.assert_called_once_with(40, c._poll_hotkeys)

    def test_confirmation_modal_blocks_start_but_allows_stop(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)

        def modal(dialog):
            c.toggle()
            self.assertFalse(c.running, "Do not start a run while a profile dialog is open")
            c.running = True
            c.hotkey_events.put(("hotkey", app.HOTKEY_STOP))
            with patch.object(self.root, "after"):
                c._poll_hotkeys()
            self.assertFalse(c.running, "Emergency Stop must still work in a modal")
            dialog.destroy()

        with patch.object(self.root, "wait_window", modal), patch.object(c, "_tick") as tick:
            c._askyesnocancel("Hồ sơ chưa lưu", "Lưu hồ sơ?", parent=self.root)
            tick.assert_not_called()
            c.toggle()
            tick.assert_called_once()
            self.assertTrue(c.running)

    def test_configured_stop_releases_a_held_engine_modifier_even_in_a_modal(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        fixtures = (
            ("Ctrl+Alt", "Shift trái", (0xA2, 0xA4, 0xA0)),
            ("Ctrl+Alt", "Windows phải", (0xA3, 0xA5, 0x5C)),
            ("Alt+Shift", "Ctrl phải", (0xA4, 0xA0, 0xA3)),
            ("Ctrl+Shift", "Alt trái", (0xA2, 0xA1, 0xA4)),
        )
        for modifier, held, down_keys in fixtures:
            with self.subTest(held=held):
                c.hotkey_specs[app.HOTKEY_STOP] = (modifier, "F7")
                c.running = True
                # Shift/Win first case was observed natively: Windows sends no WM_HOTKEY.
                c.held_skill_keys[0] = held
                c._modal_depth = 1
                key_states = {vk: -32768 for vk in (*down_keys, 0x76)}
                with (
                    patch.object(
                        app.user32, "GetAsyncKeyState", side_effect=lambda vk: key_states.get(vk, 0)
                    ),
                    patch.object(app, "release_key") as release,
                    patch.object(self.root, "after"),
                ):
                    c._poll_hotkeys()
                self.assertFalse(c.running)
                release.assert_called_once_with(held)
                self.assertFalse(c.held_skill_keys)

    def test_stop_fallback_is_scoped_to_engine_modifier_and_current_real_chord(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        c.running = True
        cases = (
            ("no owned modifier", {}, {0xA2, 0xA4, 0xA0, 0x76}),
            ("wrong F key", {0: "Shift trái"}, {0xA2, 0xA4, 0xA0, 0x75}),
            ("required Alt missing", {0: "Shift trái"}, {0xA2, 0xA0, 0x76}),
            (
                "other Shift side is physically down",
                {0: "Shift trái"},
                {0xA2, 0xA4, 0xA0, 0xA1, 0x76},
            ),
            ("unrelated Win is physically down", {0: "Shift trái"}, {0xA2, 0xA4, 0xA0, 0x5B, 0x76}),
            ("low-bit F7 only", {0: "Shift trái"}, {0xA2, 0xA4, 0xA0}),
        )
        for case, held, down_keys in cases:
            with self.subTest(case=case):
                c.held_skill_keys = held
                key_states = {vk: -32768 for vk in down_keys}
                key_states.setdefault(0x76, 1)
                with (
                    patch.object(
                        app.user32, "GetAsyncKeyState", side_effect=lambda vk: key_states.get(vk, 0)
                    ) as get_state,
                    patch.object(app, "release_key") as release,
                    patch.object(self.root, "after"),
                ):
                    c._poll_hotkeys()
                self.assertTrue(c.running)
                release.assert_not_called()
                if not held:
                    get_state.assert_not_called()

    def test_stop_fallback_releases_pending_modifier_and_does_not_replay_toggle(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        c.running = True
        c.pending_release_keys[0] = "Shift trái"
        c.hotkey_events.put(("hotkey", app.HOTKEY_TOGGLE))
        with (
            patch.object(
                app.user32,
                "GetAsyncKeyState",
                side_effect=lambda vk: -32768 if vk in {0xA2, 0xA4, 0xA0, 0x76} else 0,
            ),
            patch.object(app, "release_key") as release,
            patch.object(c, "toggle") as toggle,
            patch.object(self.root, "after"),
        ):
            c._poll_hotkeys()
        toggle.assert_not_called()
        release.assert_called_once_with("Shift trái")
        self.assertFalse(c.running)
        self.assertFalse(c.pending_release_keys)

    def test_hold_may_not_own_the_configured_emergency_stop_function_key(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        c.skill_keys[0].set("F7")
        c.skill_modes[0].set("Giữ")
        with patch.object(c, "_tick") as tick, patch.object(c, "_show_field_error") as error:
            c.start()
        error.assert_called_once()
        tick.assert_not_called()
        self.assertFalse(c.running)

    def test_queued_dispatch_waits_while_previous_key_release_is_unresolved(self):
        c = self.controller
        c.running = True
        for index in range(len(c.enabled)):
            c.enabled[index].set(index in (0, 1))
        c.skill_keys[0].set("Ctrl trái")
        c.skill_modes[0].set("Giữ")
        c.skill_keys[1].set("B")
        c.key_gap_ms = 200
        with (
            patch.object(app, "foreground_process_path", return_value=c.game_path) as foreground,
            patch.object(app, "press_key") as press,
            patch.object(app, "release_key", side_effect=OSError("blocked")),
            patch.object(app.time, "sleep"),
            patch.object(self.root, "after", side_effect=lambda ms, callback: (ms, callback)),
            patch.object(self.root, "after_cancel"),
            patch.object(c, "_showerror"),
        ):
            c._tick()
            _delay, queued_dispatch = c.dispatch_after_id
            press.assert_called_once_with("Ctrl trái")
            foreground.return_value = r"D:\OtherApp.exe"
            c._tick()
            self.assertEqual(c.pending_release_keys, {0: "Ctrl trái"})
            foreground.return_value = c.game_path
            queued_dispatch()
            press.assert_called_once_with("Ctrl trái")

    def test_mouse_down_waits_when_cursor_is_over_another_window(self):
        c = self.controller
        c.running = True
        c.pending_skill_slots = [0]
        c.dispatch_batch_slots = {0}
        c.dispatch_batch_total = 1
        c.skill_keys[0].set("Chuột trái")
        c.skill_modes[0].set("Giữ")
        with (
            patch.object(app, "foreground_process_path", return_value=c.game_path),
            patch.object(app, "process_executable", return_value=c.game_path),
            patch.object(app, "window_process_id", return_value=100),
            patch.object(app.user32, "GetForegroundWindow", return_value=1),
            patch.object(app.user32, "GetCursorPos", return_value=1),
            patch.object(app.user32, "WindowFromPoint", return_value=10),
            patch.object(app.user32, "GetAncestor", return_value=2) as cursor_root,
            patch.object(app, "press_key") as press,
        ):
            c._dispatch_next_skill()
            press.assert_not_called()
            self.assertFalse(c.held_skill_keys)
            cursor_root.return_value = 1
            c.pending_skill_slots = [0]
            c.dispatch_batch_slots = {0}
            c.dispatch_batch_total = 1
            c._dispatch_next_skill()
            press.assert_called_once_with("Chuột trái")
            cursor_root.return_value = 2
            with patch.object(app, "release_key") as release:
                c.stop()
                release.assert_called_once_with("Chuột trái")

    def test_mouse_target_check_fails_closed_when_foreground_changes_or_cursor_is_unknown(self):
        target = self.controller.game_path
        with (
            patch.object(app, "window_process_id", return_value=100),
            patch.object(app, "process_executable", return_value=target),
            patch.object(app.user32, "GetForegroundWindow", side_effect=[1, 2, 1]),
            patch.object(app.user32, "GetCursorPos", side_effect=[1, 0]),
            patch.object(app.user32, "WindowFromPoint", return_value=10) as hit,
            patch.object(app.user32, "GetAncestor", return_value=1),
        ):
            self.assertFalse(app.cursor_is_over_target_foreground(target))
            self.assertFalse(app.cursor_is_over_target_foreground(target))
            hit.assert_called_once()
