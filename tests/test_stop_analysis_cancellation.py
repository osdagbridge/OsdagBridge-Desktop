"""Regression coverage for Desktop Stop Analysis cancellation and stale-completion guards."""

import os
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from osdagbridge_core.core.utils.logger import AnalysisCancelledError, bridge_logger
from osdagbridge_desktop.ui.dialogs import loading_popup as popup_mod
from osdagbridge_desktop.ui.dialogs.custom_messagebox import MessageBoxType
from osdagbridge_desktop.ui.docks.log_dock import LogDock
from osdagbridge_desktop.ui import template_page as tpl_mod


def _get_app():
    return QApplication.instance() or QApplication(["-platform", "offscreen"])


def _pump_until(predicate, timeout_s=5.0):
    deadline = time.monotonic() + timeout_s
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError("Timed out waiting for Qt event loop condition.")
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()


class _FakeInputDock(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_locked = False
        self.is_require_field_changed = False
        self.design_btn = QPushButton("Design", self)

    def _prime_material_inputs(self):
        pass

    def toggle_lock(self, confirm=True):
        self.is_locked = not self.is_locked
        self.design_btn.setDisabled(self.is_locked)


def _make_test_window(backend):
    win = tpl_mod.CustomWindow.__new__(tpl_mod.CustomWindow)
    QWidget.__init__(win)
    win.backend = backend
    win.input_dict = {}
    win._additional_inputs_dialog = None
    win._ai_initial_defaults = None
    win._design_running = False
    win._design_run_seq = 0
    win._active_design_run_id = None
    win._cancel_watch_timer = None
    win.input_dock = _FakeInputDock(win)
    win.logs_dock = LogDock(parent=win)
    win.output_dock = MagicMock()
    win.plots_widget = MagicMock()
    win.cad_3d_widget = MagicMock()
    win.validate_required_inputs = MagicMock(return_value=True)
    win.cad_3d_view_toggle = MagicMock()
    return win


class _FakeBackend:
    def __init__(self, behavior):
        self._behavior = behavior
        self.design_completed = False
        self.input_dict = {}
        self.result_data = {"ok": True}
        self.reset_calls = 0
        self.runs = 0

    def set_input(self, d):
        self.input_dict = dict(d)

    def design(self):
        self.runs += 1
        self._behavior(self.runs)

    def reset(self):
        self.reset_calls += 1

    def get_results_dataset(self):
        return {"dataset": self.runs}

    def get_available_loadcases(self):
        return ["LC1"]

    def get_nodes_members(self):
        return ({}, {})

    def get_edge_dist(self):
        return 0.5

    def get_3d_cad_parameters(self):
        return {"span": 20.0}


class StopAnalysisCancellationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        bridge_logger.reset_cancel()
        bridge_logger._cancel_pollers.clear()

    def tearDown(self):
        bridge_logger.reset_cancel()
        bridge_logger._cancel_pollers.clear()

    def test_progress_dialog_stop_double_confirmation_continue_and_confirm(self):
        import multiprocessing as mp

        dlg = popup_mod.AnalysisProgressDialog(mp.Event())
        try:
            # 1. Selecting "Continue" keeps the run active without cancelling.
            with patch.object(popup_mod, "CustomMessageBox") as msg_box:
                msg_box.return_value.exec.return_value = "Continue"
                dlg._on_stop()

            self.assertEqual(msg_box.call_args.kwargs["buttons"], ["Stop Analysis", "Continue"])
            self.assertFalse(dlg._cancel_event.is_set())
            self.assertTrue(dlg._stop_btn.isEnabled())
            self.assertEqual(dlg._stop_btn.text(), "Stop Analysis")

            # 2. Selecting "Stop Analysis" cancels and preserves Stopping status.
            with patch.object(popup_mod, "CustomMessageBox") as msg_box:
                msg_box.return_value.exec.return_value = "Stop Analysis"
                dlg._on_stop()

            self.assertTrue(dlg._cancel_event.is_set())
            self.assertEqual(dlg._stage_lbl.text(), "Stopping analysis…")
            self.assertEqual(dlg._stop_btn.text(), "Stopping…")
            self.assertFalse(dlg._stop_btn.isEnabled())
            self.assertIn("Cancellation requested", dlg._log.toPlainText())

            # Late progress, analyzer, and stage updates must not erase Stopping status.
            dlg.handle_message("__progress__85", "progress")
            dlg.handle_message('{"stages": [], "elapsed_s": 5.0}', "analyzer")
            dlg.handle_message("[2026-01-01 00:00:00] STAGE 6 : DECK SLAB DESIGN", "info")
            dlg.handle_message("[2026-01-01 00:00:00] OpenSees Analyzer: solving", "info")

            self.assertEqual(dlg._stage_lbl.text(), "Stopping analysis…")
            self.assertEqual(dlg._progress.value(), 0)
        finally:
            dlg.close()

    def test_progress_dialog_real_confirm_modal_continue_and_close_confirmation(self):
        import multiprocessing as mp

        dlg = popup_mod.AnalysisProgressDialog(mp.Event())
        try:
            def click_continue():
                modal = QApplication.activeModalWidget()
                if modal is not None and hasattr(modal, "buttonMap"):
                    modal.buttonMap["Continue"].click()

            QTimer.singleShot(30, click_continue)
            dlg._on_stop()
            self.assertFalse(dlg._cancel_event.is_set())
            self.assertTrue(dlg._stop_btn.isEnabled())

            QTimer.singleShot(30, dlg.close_confirmation)
            dlg._on_stop()
            self.assertFalse(dlg._cancel_event.is_set())
            self.assertIsNone(dlg._confirm_dialog)
        finally:
            dlg.close()

    def test_log_dock_preserves_cancelling_status_until_final_state(self):
        dock = LogDock()
        try:
            dock.set_cancelling_status()
            dock.append_log("__progress__55", "progress")
            self.assertEqual(dock.log_window_title.text(), "Log Window  –  Cancelling analysis…")

            dock.set_cancelled_status()
            self.assertEqual(dock.log_window_title.text(), "Log Window  –  Cancelled")

            dock.reset_status_title()
            self.assertEqual(dock.log_window_title.text(), "Log Window")
        finally:
            dock.close()

    def test_stop_cancels_active_design_shows_message_and_restores_controls(self):
        started = threading.Event()
        stop_seen = threading.Event()

        def run_design(_run_num):
            started.set()
            while not stop_seen.is_set():
                bridge_logger.check_cancel()
                time.sleep(0.01)

        backend = _FakeBackend(run_design)
        win = _make_test_window(backend)
        try:
            with patch("platform.system", return_value="Linux"), \
                    patch.object(tpl_mod, "CustomMessageBox") as msg_box:
                win.common_design_func("Design")
                self.assertTrue(started.wait(timeout=2.0))
                self.assertTrue(win._design_running)

                win.loading.cancel()
                stop_seen.set()
                _pump_until(lambda: not win._design_running, timeout_s=5.0)
                if getattr(win, "_design_thread", None) is not None:
                    win._design_thread.wait(2000)

            self.assertFalse(win.backend.design_completed)
            self.assertGreaterEqual(win.backend.reset_calls, 1)
            self.assertTrue(win.input_dock.isEnabled())
            self.assertFalse(win.input_dock.is_locked)
            self.assertTrue(win.input_dock.design_btn.isEnabled())
            self.assertEqual(win.logs_dock.log_window_title.text(), "Log Window  –  Cancelled")
            self.assertFalse(bridge_logger._cancelled)

            win.output_dock.refresh_loadcase_dropdowns.assert_not_called()
            win.plots_widget.setup.assert_not_called()
            win.cad_3d_widget.render_3d_cad.assert_not_called()
            win.cad_3d_view_toggle.assert_not_called()

            msg_box.assert_called_once()
            self.assertEqual(msg_box.call_args.kwargs["title"], "Analysis Cancelled")
            self.assertEqual(msg_box.call_args.kwargs["dialogType"], MessageBoxType.Warning)
        finally:
            win.close()

    def test_late_queued_completion_after_stop_does_not_publish_results(self):
        allow_finish = threading.Event()
        win_ref = {}

        def run_design(_run_num):
            allow_finish.wait(timeout=2.0)
            # Worker finishes normally right before queued completion runs after Stop.

        backend = _FakeBackend(run_design)
        win = _make_test_window(backend)
        win_ref["win"] = win
        try:
            with patch("platform.system", return_value="Linux"), \
                    patch.object(tpl_mod, "CustomMessageBox") as msg_box:
                win.common_design_func("Design")
                first_run_id = win._active_design_run_id
                # User clicks Stop just before the queued completion event runs on the main thread.
                win.loading.cancel()
                allow_finish.set()
                _pump_until(lambda: not win._design_running, timeout_s=5.0)

                # Even if a late completion notification for that run arrives later, ignore it.
                win._on_design_done(first_run_id, None, "", False)
                if getattr(win, "_design_thread", None) is not None:
                    win._design_thread.wait(2000)

            self.assertFalse(win.backend.design_completed)
            self.assertGreaterEqual(win.backend.reset_calls, 1)
            win.output_dock.refresh_loadcase_dropdowns.assert_not_called()
            win.plots_widget.setup.assert_not_called()
            win.cad_3d_widget.render_3d_cad.assert_not_called()
            win.cad_3d_view_toggle.assert_not_called()

            # Cancelled confirmation should appear only once (the late event is ignored).
            msg_box.assert_called_once()
            self.assertEqual(msg_box.call_args.kwargs["title"], "Analysis Cancelled")
            self.assertIn("results from the cancelled run were discarded", win.logs_dock.log_display.toPlainText())
        finally:
            win.close()

    def test_fresh_design_run_succeeds_after_cancellation(self):
        first_started = threading.Event()

        def run_design(run_num):
            if run_num == 1:
                first_started.set()
                while True:
                    bridge_logger.check_cancel()
                    time.sleep(0.01)

        backend = _FakeBackend(run_design)
        win = _make_test_window(backend)
        try:
            with patch("platform.system", return_value="Linux"), \
                    patch.object(tpl_mod, "CustomMessageBox") as msg_box:
                # 1. Start and cancel the first run.
                win.common_design_func("Design")
                first_run_id = win._active_design_run_id
                self.assertTrue(first_started.wait(timeout=2.0))
                win.loading.cancel()
                _pump_until(lambda: not win._design_running, timeout_s=5.0)
                self.assertEqual(msg_box.call_count, 1)
                msg_box.reset_mock()

                # 2. Start a fresh second run; verify stale first-run completion cannot hijack it.
                win.common_design_func("Design")
                win._on_design_done(first_run_id, None, "", False)
                _pump_until(lambda: not win._design_running, timeout_s=5.0)
                if getattr(win, "_design_thread", None) is not None:
                    win._design_thread.wait(2000)

            self.assertEqual(win.backend.runs, 2)
            self.assertTrue(win.backend.design_completed)
            self.assertTrue(win.input_dock.is_locked)
            self.assertFalse(win.input_dock.design_btn.isEnabled())
            win.output_dock.refresh_loadcase_dropdowns.assert_called_once()
            win.plots_widget.setup.assert_called_once()
            win.cad_3d_widget.render_3d_cad.assert_called_once()
            win.cad_3d_view_toggle.assert_called_once_with(force_show=True)
            msg_box.assert_not_called()
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
