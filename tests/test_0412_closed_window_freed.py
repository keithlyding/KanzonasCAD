"""A window closed is deleted, with its menus, project and caches (Perplexity's test report,
Dec 23 2026: test processes grew to 3.8 GB; every window opened with Open this sheet in a new
window and closed stayed in memory for as long as KanzonasCAD ran, and test processes kept
hundreds, which also slowed every look over the windows)."""
import gc
import unittest

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from tests.util import APP, window

from kanzonascad.main_window import MainWindow


def main_windows():
    for _i in range(3):
        APP.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    gc.collect()
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow)]


class ClosedWindowFreedTest(unittest.TestCase):
    def test_windows_closed_are_gone(self):
        win, _v = window()
        before = len(main_windows())
        for _i in range(5):
            other = win.new_window()
            self.assertIsNotNone(other)
            self.assertTrue(other.close())
        del other
        self.assertEqual(len(main_windows()), before)
        d = win.doc()
        d.project.saved_at = len(d.project.undo_stack)
        win.close()
        self.assertNotIn(win, main_windows())


if __name__ == "__main__":
    unittest.main()
