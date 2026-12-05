"""Modal windows that move on their own on Linux.

GNOME attaches a modal window to the window it belongs to (its "attach modal dialogs"
setting, on by default): dragging the window then drags the whole program with it, and it
can't be moved off what it covers (a user, Dec 4 2026: a symbol's attributes window and
Block properties "drags the entire KanzonasCAD program around and I can't see the symbol
under the pop-up"; the owner: "just make it draggable"). GNOME attaches only a modal window
that names the window it belongs to (its transient parent), so each modal window is shown
naming none: Qt then names the program as a whole, which keeps it above the program's
windows, and the window manager leaves it free to move.

Only on X11 (Qt's "xcb"), where this was tried under GNOME's window manager: on Wayland Qt
tells GNOME a window is modal another way, and a modal window not kept above the program
there would leave it looking frozen. Windows and macOS are left as they are.
"""

import sys

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QDialog


class FreeModalWindows(QObject):
    """Shows each modal window (a QDialog run with exec() or open()) without a transient
    parent."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show and isinstance(obj, QDialog) and obj.isModal():
            handle = obj.windowHandle()
            if handle is not None and handle.transientParent() is not None:
                handle.setTransientParent(None)
        return False


def install(app):
    """Has every modal window of app move on its own, on Linux under X11. Returns the filter
    installed, or None where nothing is changed."""
    if not sys.platform.startswith("linux") or app.platformName() != "xcb":
        return None
    f = FreeModalWindows(app)
    app.installEventFilter(f)
    return f
