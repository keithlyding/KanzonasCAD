"""Ctrl+Enter presses OK in any window that asks something (the owner, 0.36.13: "press
ctrl+enter to close dialog boxes with ok, the same way it is done with KanzonasPDF"), even
from a box that takes several lines, where Enter starts a new line."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QPushButton

ENTER_KEYS = (Qt.Key_Return, Qt.Key_Enter)
_OK_ROLES = (QDialogButtonBox.AcceptRole, QDialogButtonBox.YesRole)


def ok_button(dlg):
    """The button Ctrl+Enter presses in dlg: its default button, else the OK (Yes) of its
    button box; None when it has neither (it is then accepted)."""
    for b in dlg.findChildren(QPushButton):
        if b.isDefault() and b.isVisible() and b.isEnabled() and b.window() is dlg:
            return b
    for box in dlg.findChildren(QDialogButtonBox):
        if box.window() is not dlg:
            continue
        for b in box.buttons():
            if box.buttonRole(b) in _OK_ROLES and b.isVisible() and b.isEnabled():
                return b
    return None


class CtrlEnterPressesOk(QObject):
    """An application event filter: Ctrl+Enter in a dialog clicks its OK."""

    def eventFilter(self, obj, e):
        t = e.type()
        if t not in (QEvent.KeyPress, QEvent.ShortcutOverride):
            return False
        if e.key() not in ENTER_KEYS or not e.modifiers() & Qt.ControlModifier:
            return False
        focus = QApplication.focusWidget()
        if focus is None or obj is not focus:
            return False            # (once, for the widget with the focus, not its parents)
        dlg = focus.window()
        if not isinstance(dlg, QDialog) or not dlg.isVisible():
            return False
        if t == QEvent.ShortcutOverride:
            e.accept()              # (the key comes here, not to a menu shortcut)
            return False
        b = ok_button(dlg)
        if b is not None:
            b.click()
        else:
            dlg.accept()
        return True


_filter = None


def install():
    """Install the filter once for the application."""
    global _filter
    if _filter is None:
        _filter = CtrlEnterPressesOk(QApplication.instance())
        QApplication.instance().installEventFilter(_filter)
    return _filter
