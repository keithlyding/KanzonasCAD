"""Typing goes to the command line wherever in the main window no text box has the focus (the
owner, Dec 11 2026: "even if I switch to a new page in the project and I'm still focused on the
pages pane, I want the typing to go to the command line"); asked: Enter, Space and Esc too,
arrow keys and Delete left with the panel."""
import unittest

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QLineEdit

from tests.util import APP, window

from kanzonascad import commands as C


def key(w, k, text="", mods=Qt.NoModifier):
    QApplication.sendEvent(w, QKeyEvent(QEvent.KeyPress, k, mods, text))
    QApplication.sendEvent(w, QKeyEvent(QEvent.KeyRelease, k, mods, text))


def typed(w, text):
    """Typed as a keyboard does: each key to the widget with the focus then (w first)."""
    for ch in text:
        k = Qt.Key(ord(ch.upper())) if ch.isalnum() else Qt.Key_unknown
        key(QApplication.focusWidget() or w, k, ch)


class TypingToCommandLineTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.show()
        self.win.activateWindow()
        APP.processEvents()

    def tearDown(self):
        self.win.close()
        self.assertTrue(APP)

    def focus(self, w):
        w.setFocus()
        APP.processEvents()
        self.assertIs(QApplication.focusWidget(), w)
        return w

    def test_letters_from_the_sheets_panel(self):
        w = self.focus(self.win.sheet_list)
        typed(w, "li")
        self.assertEqual(self.win.cmdline.edit.text(), "li")
        self.assertIs(QApplication.focusWidget(), self.win.cmdline.edit)

    def test_enter_runs_what_is_typed(self):
        w = self.focus(self.win.sheet_list)
        typed(w, "line")
        w = self.focus(self.win.sheet_list)     # (the focus back on the panel, line typed)
        key(w, Qt.Key_Return)
        self.assertIsInstance(self.v.cmd, C.LineCmd)

    def test_esc_cancels(self):
        self.v.run(C.LineCmd)
        w = self.focus(self.win.sheet_list)
        key(w, Qt.Key_Escape)
        self.assertIsNone(self.v.cmd)

    def test_enter_and_space_repeat_the_last_command(self):
        for k in (Qt.Key_Return, Qt.Key_Space):
            self.v.run(C.LineCmd)
            self.v.enter()                      # (finished with nothing drawn)
            self.assertIsNone(self.v.cmd)
            w = self.focus(self.win.sheet_list)
            key(w, k, " " if k == Qt.Key_Space else "")
            self.assertIsInstance(self.v.cmd, C.LineCmd)
            self.v.cancel()

    def test_arrows_and_shortcuts_stay_with_the_panel(self):
        w = self.focus(self.win.sheet_list)
        key(w, Qt.Key_Down)
        key(w, Qt.Key_A, "a", Qt.ControlModifier)
        self.assertEqual(self.win.cmdline.edit.text(), "")
        self.assertIs(QApplication.focusWidget(), w)

    def test_a_text_box_keeps_its_typing(self):
        box = QLineEdit(self.win)
        box.show()
        w = self.focus(box)
        typed(w, "x1")
        self.assertEqual(box.text(), "x1")
        self.assertEqual(self.win.cmdline.edit.text(), "")


if __name__ == "__main__":
    unittest.main()
