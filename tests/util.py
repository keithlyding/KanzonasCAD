"""Shared test helpers: one QApplication, a window with a fresh project."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

APP = QApplication.instance() or QApplication([])


def system_fonts():
    """Windows' own Arial loaded where Qt's offscreen platform loads no system font (the
    unit tests on Windows: their text came out in the icon font, every letter its glyph 0);
    the program's text font measured again with it. On Linux the offscreen platform has the
    system's fonts, as the program does."""
    import sys
    if sys.platform != "win32":
        return
    from PySide6.QtGui import QFontDatabase
    if "Arial" in QFontDatabase.families():
        return
    path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf")
    if QFontDatabase.addApplicationFont(path) < 0:
        raise AssertionError("Arial couldn't be loaded from %s" % path)
    from kanzonascad import render
    render._font_cache.clear()
    render._advance.clear()


system_fonts()


def _no_answer(ask):
    """MainWindow's question whether to switch the tag or wire digits (past 99 or 999 on a
    page), failing at once when nobody can answer it: a real modal question waits for ever
    in a test (0.30.5). A test answering it patches QMessageBox.question (or the method)."""
    real_question = QMessageBox.__dict__["question"]

    def guarded(self, project, full, width):
        if QMessageBox.__dict__["question"] is real_question:
            raise AssertionError("%s asked about %s with nobody to answer: set the project's "
                                 "digits, or answer it" % (ask.__name__, sorted(full)))
        return ask(self, project, full, width)
    guarded.__name__ = ask.__name__
    return guarded


def _terminal_unanswered(self, name, where, free):
    """MainWindow.ask_terminal_taken with nobody to answer (a modal box would wait for ever):
    a test typing a number its strip holds answers it (win.ask_terminal_taken = ...)."""
    raise AssertionError("asked whether to keep terminal %s (used at %s; %s free) with nobody "
                         "to answer" % (name, where, free))


def _simplify_unanswered(self, count, show):
    """MainWindow.ask_simplify with nobody to answer (the window offered after every Import
    DXF or PDF would wait for ever): Cancel, nothing changed. A test of Simplify answers it
    (win.ask_simplify = ...)."""
    return None


def window():
    from kanzonascad.main_window import MainWindow
    if not getattr(MainWindow, "_asks_guarded", False):
        MainWindow._asks_guarded = True
        MainWindow.ask_terminal_taken = _terminal_unanswered
        MainWindow.ask_simplify = _simplify_unanswered
        MainWindow.ask_tag_digits = _no_answer(MainWindow.ask_tag_digits)
        MainWindow.ask_wire_digits = _no_answer(MainWindow.ask_wire_digits)
    # (each test's window starts with the panels where a new install has them: a window closed
    # by an earlier test saves its layout (MainWindow.closeEvent), and the Trace panel docked
    # on the right by test_023_trace left the next tests' drawing narrower, at another scale,
    # so a click a few pixels from a label in test_032_gauge_label_scoot landed on it)
    from kanzonascad import paths
    st = paths.settings()
    for key in ("geometry", "window_state"):
        st.remove(key)
    w = MainWindow()
    w.resize(1200, 800)
    d = w.new_project()
    # (the tests from before 0.36.10 number tags as a project from before does, a device
    # keeping the count it was given; Number tags automatically, on for File > New, is tested
    # on its own, tests/test_03610_tags_auto.py, and in the battery)
    d.project.settings["tags_auto"] = False
    w.show()
    APP.processEvents()
    return w, d.view


# typed for Insert's "Belongs to": the device it offers as the nearest (its button), as a
# user picks it (since 0.17 Enter places a contact on its own)
NEAREST = "<nearest>"


def type_in(view, *items):
    """Feed typed input to the running command, as the command line does (NEAREST: the
    device Insert offers as the nearest for a contact)."""
    for t in items:
        assert view.cmd is not None, "no command running for %r" % (t,)
        if t == NEAREST:
            cands = getattr(view.cmd, "cands", None)
            assert cands, "nothing offered as the nearest device"
            t = cands[0][1].attrs["TAG"]
        ok = view.input_text(t)
        assert ok, "input %r was not used" % (t,)


def by_base_point(view):
    """Hold the symbol being inserted by its base point (B until past its pins), as tests
    written before 0.16 placed symbols: since then Insert holds a symbol by its first pin
    (tests/test_insert_hold.py checks that)."""
    cmd = view.cmd
    for _i in range(len(cmd.holds) - 1):
        assert view.input_text("B")


def in_a_free_box(box, scale, area, tb):
    """True when a drawing box (real inches) at `scale` lies inside one of the free boxes
    beside, above or below the title block (up to the frame and the title block): where Fit
    centers a drawing that has to move."""
    from kanzonascad import scalefit as F
    b = tuple(c * scale for c in box)
    return any(b[0] >= f[0] - 1e-6 and b[1] >= f[1] - 1e-6 and b[2] <= f[2] + 1e-6 and
               b[3] <= f[3] + 1e-6 for f in F.free_boxes(*F.limits(area, tb)))
