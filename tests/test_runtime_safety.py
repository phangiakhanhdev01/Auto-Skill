import os
import sys
import tempfile
import threading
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

    def test_native_stop_alias_survives_a_short_tap_after_modifier_has_released(self):
        c = self.controller
        intended = app.MOD_CONTROL | app.MOD_ALT | app.MOD_SHIFT
        c._stop_alias_masks = {intended}
        c._stop_alias_epochs = [(10, app.MOD_SHIFT), (90, 0)]
        c.running = True
        c._modal_depth = 1
        # WM_HOTKEY preserves the time when Windows saw the chord, even though Tk
        # processes it later. No key (including F7) remains physically down.
        c.hotkey_events.put(("stop_alias", c._stop_alias_generation, intended, 20))
        c.hotkey_events.put(("hotkey", app.HOTKEY_TOGGLE))
        with (
            patch.object(c, "toggle") as toggle,
            patch.object(self.root, "after"),
        ):
            c._poll_hotkeys()
        self.assertFalse(c.running)
        toggle.assert_not_called()

    def test_alias_accepts_a_release_boundary_but_not_a_later_tick_even_across_wrap(self):
        c = self.controller
        mask = app.MOD_CONTROL | app.MOD_ALT | app.MOD_SHIFT
        c._stop_alias_masks = {mask}
        c._stop_alias_epochs = [
            (0xFFFFFFFC, 0),
            (0xFFFFFFFE, app.MOD_SHIFT),
            (2, 0),
        ]
        c.running = True
        self.assertFalse(c._stop_alias_matches(mask, 0xFFFFFFFD))
        self.assertTrue(c._stop_alias_matches(mask, 0xFFFFFFFE))
        self.assertTrue(c._stop_alias_matches(mask, 0))
        self.assertTrue(c._stop_alias_matches(mask, 2))
        self.assertFalse(c._stop_alias_matches(mask, 3))

    def test_alias_ownership_is_recorded_before_native_modifier_press(self):
        c = self.controller
        mask = app.MOD_CONTROL | app.MOD_ALT | app.MOD_SHIFT
        c._stop_alias_masks = {mask}
        c.running = True
        c.pending_skill_slots = [0]
        c.dispatch_batch_slots = {0}
        c.dispatch_batch_total = 1
        c.skill_keys[0].set("Shift trái")
        c.skill_modes[0].set("Giữ")

        def check_press(_key):
            self.assertTrue(c._stop_alias_matches(mask, 20))

        with (
            patch.object(app.kernel32, "GetTickCount", return_value=20),
            patch.object(app, "foreground_process_path", return_value=c.game_path),
            patch.object(app, "press_key", side_effect=check_press) as press,
        ):
            c._dispatch_next_skill()
        press.assert_called_once_with("Shift trái")

    def test_alias_only_accepts_run_events_with_engine_owned_extra_modifiers(self):
        c = self.controller
        intended = app.MOD_CONTROL | app.MOD_ALT | app.MOD_SHIFT
        also_win = intended | app.MOD_WIN
        c._stop_alias_masks = {intended, also_win}
        c._stop_alias_epochs = [(10, 0), (20, app.MOD_SHIFT), (90, 0)]
        cases = (
            (1, intended, 9),
            (1, intended, 15),
            (1, also_win, 22),
            (1, intended, 91),
            (0, intended, 21),  # A previous run's queued native event must not affect the next.
        )
        c._stop_alias_generation = 1
        with patch.object(self.root, "after"):
            for generation, mask, timestamp in cases:
                with self.subTest(generation=generation, mask=mask, timestamp=timestamp):
                    c.running = True
                    c.hotkey_events.put(("stop_alias", generation, mask, timestamp))
                    c._poll_hotkeys()
                    self.assertTrue(c.running)

    def test_native_worker_routes_timestamped_stop_alias_and_unregisters_it(self):
        c = self.controller
        mask = app.MOD_CONTROL | app.MOD_ALT | app.MOD_SHIFT
        alias = app.HOTKEY_STOP_ALIAS + mask
        stop_vk = app.HOTKEY_KEYS["F7"]
        ready = threading.Event()
        result = []
        c.hotkey_commands.put(("stop_aliases", (1, {mask}, stop_vk, result, ready)))
        emitted = False

        def next_message(message, *_args):
            nonlocal emitted
            if emitted:
                c.hotkey_stop_event.set()
                return False
            if not ready.is_set():
                return False
            message._obj.message = app.WM_HOTKEY
            message._obj.wParam = alias
            message._obj.time = 23
            emitted = True
            return True

        with (
            patch.object(c, "_register_hotkey_specs", return_value=(list(c.hotkey_specs), None)),
            patch.object(app.user32, "RegisterHotKey", return_value=True) as register,
            patch.object(app.user32, "UnregisterHotKey") as unregister,
            patch.object(app.user32, "PeekMessageW", side_effect=next_message),
        ):
            self.real_hotkey_worker(c, c.hotkey_specs)
        self.assertEqual(result, [True])
        self.assertEqual(c.hotkey_events.get_nowait()[0], "registered")
        self.assertEqual(c.hotkey_events.get_nowait(), ("stop_alias", 1, mask, 23))
        register.assert_called_once_with(None, alias, mask | app.MOD_NOREPEAT, stop_vk)
        unregister.assert_any_call(None, alias)

    def test_partial_alias_reservation_failure_rolls_back_every_alias(self):
        c = self.controller
        base = app.MOD_CONTROL | app.MOD_ALT
        first = base | app.MOD_SHIFT
        second = base | app.MOD_WIN
        ready = threading.Event()
        result = []
        c.hotkey_commands.put(
            ("stop_aliases", (1, {first, second}, app.HOTKEY_KEYS["F7"], result, ready))
        )

        def finish(*_args):
            if ready.is_set():
                c.hotkey_stop_event.set()
            return False

        with (
            patch.object(c, "_register_hotkey_specs", return_value=(list(c.hotkey_specs), None)),
            patch.object(app.user32, "RegisterHotKey", side_effect=[True, False]),
            patch.object(app.user32, "UnregisterHotKey") as unregister,
            patch.object(app.user32, "PeekMessageW", side_effect=finish),
        ):
            self.real_hotkey_worker(c, c.hotkey_specs)

        self.assertTrue(ready.is_set())
        self.assertEqual(result, [])
        unregister.assert_any_call(None, app.HOTKEY_STOP_ALIAS + first)

    def test_aliases_cover_each_combination_of_enabled_tapped_or_held_modifiers(self):
        c = self.controller
        c.hotkey_specs[app.HOTKEY_STOP] = ("Ctrl", "F8")
        for index, (key, mode) in enumerate(
            (("Alt trái", "Bấm"), ("Shift phải", "Giữ"), ("Windows trái", "Giữ"))
        ):
            c.skill_keys[index].set(key)
            c.skill_modes[index].set(mode)
        # Ctrl is already required and never needs an alias of its own.
        c.skill_keys[3].set("Ctrl phải")
        self.assertEqual(c._stop_aliases_for([0, 1, 2, 3]), {3, 6, 7, 10, 11, 14, 15})
        self.assertEqual(c._stop_aliases_for([1]), {6})

    def test_start_refuses_alias_conflict_before_dispatch(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        c.skill_keys[0].set("Shift trái")
        c.skill_modes[0].set("Giữ")
        with (
            patch.object(c, "_reserve_stop_aliases", return_value=False, create=True) as reserve,
            patch.object(c, "_tick") as tick,
        ):
            c.start()
        reserve.assert_called_once()
        tick.assert_not_called()
        self.assertFalse(c.running)

    def test_engine_may_not_tap_or_hold_the_emergency_stop_function_key(self):
        c = self.controller
        c.registered_hotkeys = list(c.hotkey_specs)
        c.skill_keys[0].set("F7")
        for mode in ("Bấm", "Giữ"):
            with (
                self.subTest(mode=mode),
                patch.object(c, "_tick") as tick,
                patch.object(c, "_show_field_error") as error,
            ):
                c.skill_modes[0].set(mode)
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
