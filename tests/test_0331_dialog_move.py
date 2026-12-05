"""A symbol's attributes window and Block properties move on their own on Linux: shown
without the main window as their parent, so GNOME doesn't attach them to it and drag it
along (a user, Dec 4 2026)."""
import sys
import unittest

from PySide6.QtWidgets import QDialog, QMainWindow

from tests.util import APP

from kanzonascad import dialog_move


class DialogMoveTest(unittest.TestCase):
    def test_no_transient_parent_on_linux(self):
        main = QMainWindow()
        main.show()
        d = QDialog(main)
        dialog_move.free_to_move(d)
        d.show()
        APP.processEvents()
        got = d.windowHandle().transientParent()
        d.close()
        main.close()
        if sys.platform.startswith("linux"):
            self.assertIsNone(got)
        else:
            self.assertIs(got, main.windowHandle())


if __name__ == "__main__":
    unittest.main()
