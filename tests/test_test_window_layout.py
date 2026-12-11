"""Each test's window (tests.util.window) starts with the panels where a new install has them,
whatever layout an earlier test's window saved when it closed: the Trace panel docked on the
right by test_023_trace made the next windows' drawing narrower, and
test_032_gauge_label_scoot's click a few pixels from a label landed on it."""
import unittest

from PySide6.QtCore import Qt

from tests.util import APP, window


class TestWindowLayoutTest(unittest.TestCase):
    def test_a_layout_left_by_an_earlier_window_is_not_kept(self):
        win, v = window()
        start = (win.dockWidgetArea(win.trace_dock), v.width())
        win.addDockWidget(Qt.RightDockWidgetArea, win.trace_dock)
        win.trace_dock.show()
        APP.processEvents()
        v.project.saved_at = len(v.project.undo_stack)
        win.close()
        win, v = window()
        try:
            self.assertEqual((win.dockWidgetArea(win.trace_dock), v.width()), start)
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
