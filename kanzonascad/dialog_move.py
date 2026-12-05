"""A window that waits for an answer, free to be dragged off what it covers on Linux.

GNOME attaches such a window to the one it belongs to (its "Attach modal dialogs"), so
dragging it drags the whole program (a user, Dec 4 2026: a symbol's attributes window and
Block properties). Shown without naming the main window as its parent, Qt ties it to the
program as a whole: it stays above it and moves on its own. Windows and macOS already let
it move on its own: nothing changes there.
"""

import sys


def free_to_move(dlg):
    """Lets dlg (a QDialog about to be run with exec()) be dragged on its own on Linux."""
    if not sys.platform.startswith("linux"):
        return
    dlg.winId()                         # (its window made now, so it can be told)
    handle = dlg.windowHandle()
    if handle is not None:
        handle.setTransientParent(None)
