"""What a crash leaves behind (the owner, Dec 10 2026: the program closed on them twice with no
message, and nothing told us where). Each run keeps a log of its own in the program's data
folder, crash-<process id>.log: Python's record of a hard crash (faulthandler: every thread's
place when Qt or Python dies), and any error Python catches, which is also said in a message,
the program left running. A run that ends normally writes so and removes its log; a log
left without that line is a run that crashed, kept as crash-last.log for the next start to
point to (not while another copy runs: its own log is open)."""

import faulthandler
import glob
import os
import sys
import threading
import time
import traceback

PATTERN = "crash-*.log"
LAST = "crash-last.log"
ENDED = "ended normally"
QUIET_S = 10.0                  # (one message at most this often: an error repeated on every paint)

_state = {"file": None, "path": None, "said": 0.0}


def install(folder, version):
    """Starts this run's log in folder."""
    path = os.path.join(folder, "crash-%d.log" % os.getpid())
    f = open(path, "w", encoding="utf-8")
    f.write("KanzonasCAD %s, started %s, Python %s, %s\n" % (
        version, time.strftime("%Y-%m-%d %H:%M:%S"), sys.version.split()[0], sys.platform))
    f.flush()
    _state.update(file=f, path=path)
    faulthandler.enable(f, all_threads=True)
    sys.excepthook = _python_error
    threading.excepthook = lambda a: _python_error(a.exc_type, a.exc_value, a.exc_traceback)


def finish():
    """The run ends normally: its log said so and removed (kept when it holds an error)."""
    f, path = _state["file"], _state["path"]
    if f is None:
        return
    faulthandler.disable()
    f.write("%s %s\n" % (ENDED, time.strftime("%Y-%m-%d %H:%M:%S")))
    f.close()
    _state["file"] = None
    with open(path, encoding="utf-8", errors="replace") as g:
        errors = "Traceback (most recent call last)" in g.read()
    if not errors:
        os.remove(path)


def last_crash(folder, others_running):
    """The path of the log of an earlier run that didn't end normally (the newest, kept as
    crash-last.log; the others removed), or None. Nothing is looked at while another copy is
    running: its log is open and not ended yet."""
    if others_running:
        return None
    mine = _state["path"]
    left = [p for p in glob.glob(os.path.join(glob.escape(folder), PATTERN))
            if p != mine and os.path.basename(p) != LAST]
    crashed = []
    for p in left:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue                    # (still held: a copy starting as this one does)
        if ENDED in text:
            os.remove(p)                # (ended normally, with an error said at the time)
        else:
            crashed.append((os.path.getmtime(p), p))
    if not crashed:
        return None
    crashed.sort()
    last = os.path.join(folder, LAST)
    os.replace(crashed[-1][1], last)
    for _t, p in crashed[:-1]:
        os.remove(p)
    return last


def _python_error(kind, value, tb):
    f = _state["file"]
    text = "".join(traceback.format_exception(kind, value, tb))
    if f is not None:
        f.write("\n%s\n%s" % (time.strftime("%H:%M:%S"), text))
        f.flush()
    sys.__excepthook__(kind, value, tb)
    now = time.monotonic()
    if now - _state["said"] < QUIET_S or threading.current_thread() is not \
            threading.main_thread():
        return
    _state["said"] = now
    from PySide6.QtCore import QTimer
    # (after the step that failed has unwound, not from inside it)
    QTimer.singleShot(0, lambda: _say(value))


def _say(value):
    from PySide6.QtWidgets import QApplication, QMessageBox
    QMessageBox.warning(
        QApplication.activeWindow(), "Something went wrong",
        "KanzonasCAD met an error it didn't expect:\n\n%s\n\nYour project is still open. "
        "The details are in\n%s\nTo report it, open a new issue at "
        "github.com/keithlyding/KanzonasCAD/issues with that file and a note of what you were "
        "doing (look the file over first: it can name your files and folders, your user name among them)."
        % (value, _state["path"]))


def say_last(parent, last):
    """Tells that the last run closed unexpectedly, and where its log is, in a box that doesn't
    block: KanzonasCAD can still be closed with it open (a box waiting for OK kept Update
    now's setup from closing the copy running, code 5, after the run before it was ended from
    outside: the Windows build's installer test, 0.36.9). Returns the box."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Information, "KanzonasCAD closed unexpectedly",
                      "The last time, KanzonasCAD closed unexpectedly. What it was doing is "
                      "saved in\n%s\nTo report it, open a new issue at "
                      "github.com/keithlyding/KanzonasCAD/issues with that file and a note of "
                      "what you were doing (look the file over first: it can name your files "
                      "and folders, your user name among them)." % last,
                      QMessageBox.Ok, parent)
    box.setWindowModality(Qt.NonModal)
    box.setAttribute(Qt.WA_DeleteOnClose)
    box.show()
    return box
