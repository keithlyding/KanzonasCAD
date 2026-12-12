"""Typing goes to the command line from anywhere in the main window where no text box has the
focus (the owner, Dec 11 2026: "whenever I type, as long as a different text box is not
focused on, I want typing to go to the command line. So even if I switch to a new page in the
project and I'm still focused on the pages pane"): letters, digits and symbols start typing
there; Enter and Space finish or repeat a command, Esc cancels, as over the drawing. Arrow keys,
Delete, F-keys and Ctrl or Alt shortcuts stay with the panel that has the focus (arrows still
step through the Sheets panel). Other windows (dialogs, Terminal strips, the manual) keep their
keys."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSpinBox,
                               QApplication, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit)

ENTER_KEYS = (Qt.Key_Return, Qt.Key_Enter)


KEEPS_ENTER = "keepsEnter"


def keeps_enter(w):
    """Does w (or what holds it) use Enter itself when nothing is typed on the command line:
    a list whose Enter goes to its row (Trace, Check project; the Linux build of 0.36.13 found
    Trace's Enter taken by the command line). Such a widget sets the property KEEPS_ENTER."""
    while w is not None:
        if w.property(KEEPS_ENTER):
            return True
        w = w.parentWidget() if not w.isWindow() else None
    return False


def takes_text(w):
    """Does the widget w take typed text itself: a text box, a number box, a combo box one can
    type in, or a list or table with a cell being edited."""
    while w is not None:
        if isinstance(w, (QLineEdit, QAbstractSpinBox)):
            return True
        if isinstance(w, (QTextEdit, QPlainTextEdit)):
            return not w.isReadOnly()
        if isinstance(w, QComboBox):
            return w.isEditable()
        if isinstance(w, QAbstractItemView):
            return w.state() == QAbstractItemView.EditingState
        w = w.parentWidget() if not w.isWindow() else None
    return False


class TypingToCommandLine(QObject):
    """An application event filter for one main window (win): see the module's note."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def eventFilter(self, obj, e):
        if e.type() != QEvent.KeyPress:
            return False
        focus = QApplication.focusWidget()
        if focus is None or obj is not focus:
            return False            # (once, for the widget with the focus, not its parents)
        win = self.win
        if focus.window() is not win or takes_text(focus):
            return False
        v = win.view()
        if v is None or focus is v or win.cmdline.isAncestorOf(focus):
            return False            # (the drawing and the command line handle their own keys)
        mods = e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)
        if mods:
            return False
        k, text = e.key(), e.text()
        typing = v._prompt[2]
        if text and text.isprintable() and (text != " " or typing):
            win.cmdline.take_key(e)
            return True
        if isinstance(focus, QAbstractButton) and k in ENTER_KEYS + (Qt.Key_Space,):
            return False            # (a button with the focus is still pressed with them)
        if k in ENTER_KEYS + (Qt.Key_Space,):
            if win.cmdline.enter_typed():
                return True
            if k in ENTER_KEYS and keeps_enter(focus):
                return False        # (Trace's and Check project's Enter: go to the row)
            v.enter()
            return True
        if k == Qt.Key_Escape:
            v.escape()
            return True
        return False


def install(win):
    """Send typing in win to its command line (until remove(), or the window is deleted: Qt
    drops a deleted filter)."""
    f = TypingToCommandLine(win)
    QApplication.instance().installEventFilter(f)
    return f


def remove(f):
    QApplication.instance().removeEventFilter(f)
