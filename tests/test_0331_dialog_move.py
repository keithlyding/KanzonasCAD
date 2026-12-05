"""Modal windows move on their own on Linux under X11: shown without a transient parent, so
GNOME doesn't attach them to the main window and drag it along (a user, Dec 4 2026: a
symbol's attributes window "drags the entire KanzonasCAD program around"). Elsewhere nothing
changes."""
import unittest

from PySide6.QtWidgets import QDialog, QMainWindow

from tests.util import APP

from kanzonascad import dialog_move


class DialogMoveTest(unittest.TestCase):
    def setUp(self):
        self.main = QMainWindow()
        self.main.show()
        self.filter = dialog_move.FreeModalWindows()
        APP.installEventFilter(self.filter)

    def tearDown(self):
        APP.removeEventFilter(self.filter)
        self.main.close()
        self.main.deleteLater()

    def shown(self, modal):
        d = QDialog(self.main)
        d.setModal(modal)
        d.show()
        APP.processEvents()
        parent = d.windowHandle().transientParent()
        d.close()
        d.deleteLater()
        return parent

    def test_modal_window_has_no_transient_parent(self):
        self.assertIsNone(self.shown(True))

    def test_other_window_keeps_it(self):
        self.assertIs(self.shown(False), self.main.windowHandle())

    def test_not_installed_but_on_x11(self):
        # (the tests run offscreen: as on Windows, Wayland or macOS, nothing is installed)
        self.assertNotEqual(APP.platformName(), "xcb")
        self.assertIsNone(dialog_move.install(APP))


if __name__ == "__main__":
    unittest.main()
