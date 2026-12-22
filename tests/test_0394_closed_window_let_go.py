"""A main window closed and deleted is let go by Python: up to 0.39.3 a function given to the
application's light/dark signal ("Same as system") held it, so every window closed stayed alive
with its project, its Undo and its caches (the battery, Dec 17 2026: its own leftover windows
slowed its open-and-draw timing, 1.45 s alone, 2.40 s beside 150).

The test follows its own windows (weak references), not a count of every window: a window an
earlier test closed and left to be deleted later went in the same deletion, and the count fell
(0.41's Linux build: 152 after, 153 before, with the quick battery earlier in the process)."""
import gc
import unittest
import weakref

from PySide6.QtCore import QCoreApplication, QEvent

from tests.util import APP, window

from kanzonascad import gcpolicy
from kanzonascad.main_window import MainWindow


def alive(refs):
    """How many of the windows refs (weak references) are still alive."""
    was = gcpolicy.installed()
    gcpolicy.uninstall()        # (it sets aside what outlives a collection: not let go)
    try:
        gc.collect()
        return sum(1 for r in refs if isinstance(r(), MainWindow))
    finally:
        if was:
            gcpolicy.install()
            gc.freeze()


def open_and_close():
    """A weak reference to a window opened, closed and left to be deleted."""
    win, v = window()
    v.project.saved_at = len(v.project.undo_stack)
    win.close()
    win.deleteLater()
    return weakref.ref(win)


class ClosedWindowLetGo(unittest.TestCase):
    def test_a_closed_window_is_let_go(self):
        refs = [open_and_close() for _i in range(3)]
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()
        self.assertEqual(alive(refs), 0, "closed windows still alive")

    def test_it_still_follows_the_system_theme(self):
        win, v = window()
        try:
            win._apply_theme("system", save=False)
            win._theme_mode = "system"
            win.acts["theme_light"].setChecked(True)
            win._system_scheme_changed(None)
            self.assertTrue(win.acts["theme_system"].isChecked())
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()


if __name__ == "__main__":
    unittest.main()
