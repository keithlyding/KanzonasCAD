"""A dashed polygon (and a polyline) snaps to what it has drawn so far, before it is on the
sheet (the owner, 0.36.13: "When I'm making a dashed polygon, it doesn't snap to itself or do
apparent intersections"): its corners (Endpoint), the middles of its sides (Midpoint), where a
side crosses the drawing (Intersection) and where two sides would meet (Apparent
intersection). And Ctrl+Enter presses OK in a dialog (the owner: "the same way it is done
with KanzonasPDF"), even from a box of several lines."""
import unittest

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class OwnSnapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = True
        v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        with self.p.edit("Setup") as ed:
            ed.add(self.s, M.Line((3.0, 0.0), (3.0, 1.5)))    # crosses nothing yet

    def tearDown(self):
        self.win.__dict__.pop("ask_dash_box", None)
        if self.v.cmd is not None:
            self.v.cmd.finish()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def hover(self, x, y):
        v = self.v
        v.cursor = (x, y)
        v.resolve(v.cursor)
        v._acquire()

    def start(self, cls):
        self.v.run(cls)
        type_in(self.v, "#1.0,2.0", "#5.0,2.0", "#5.0,4.0")

    def check_own(self, cls):
        v = self.v
        self.start(cls)
        v.osnap_modes = {"end"}
        self.assertEqual(v.object_snap((1.02, 2.01)), ("end", (1.0, 2.0)))
        v.osnap_modes = {"mid"}
        self.assertEqual(v.object_snap((3.01, 2.02)), ("mid", (3.0, 2.0)))
        v.osnap_modes = {"int"}
        with self.p.edit("Crossing") as ed:
            ed.add(self.s, M.Line((4.0, 1.0), (4.0, 2.5)))
        self.assertEqual(v.object_snap((4.01, 2.02)), ("int", (4.0, 2.0)))

    def test_dashed_polygon_snaps_to_its_own_corners_and_sides(self):
        self.win.ask_dash_box = lambda box: None
        self.check_own(C.DashPolygonCmd)

    def test_polyline_snaps_to_its_own_corners_and_sides(self):
        self.check_own(C.PolylineCmd)

    def test_apparent_intersection_of_its_own_sides(self):
        v = self.v
        self.win.ask_dash_box = lambda box: None
        v.osnap_modes = {"app"}
        self.start(C.DashPolygonCmd)
        self.hover(2.0, 2.01)                   # its first side, then the line below it
        self.hover(3.01, 1.0)
        self.assertEqual(len(v.app_segs), 2)
        k, q = v.object_snap((3.02, 2.015))     # (the line would reach its side up here)
        self.assertEqual(k, "app")
        self.assertAlmostEqual(q[0], 3.0)
        self.assertAlmostEqual(q[1], 2.0)

    def test_not_after_it_is_done(self):
        v = self.v
        self.start(C.PolylineCmd)
        type_in(v, "U")                         # the third corner taken back
        v.osnap_modes = {"end"}
        self.assertIsNone(v.object_snap((5.02, 4.01)))
        v.cmd.cancel()                          # (kept, as AutoCAD's PLINE: on the sheet now)
        self.assertIsNone(v.cmd)
        self.assertEqual(v.object_snap((5.02, 2.01)), ("end", (5.0, 2.0)))


def ctrl_enter(widget):
    for t in (QEvent.ShortcutOverride, QEvent.KeyPress):
        QApplication.sendEvent(widget, QKeyEvent(t, Qt.Key_Return, Qt.ControlModifier))


class CtrlEnterTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()

    def tearDown(self):
        self.win.close()
        self.assertTrue(APP)

    def dialog(self, box_kind, default=False):
        d = QDialog(self.win)
        lay = QVBoxLayout(d)
        d.edit = box_kind()
        lay.addWidget(d.edit)
        d.pressed = []
        if default:
            b = QPushButton("Make")
            b.setDefault(True)
            b.clicked.connect(lambda: (d.pressed.append("Make"), d.accept()))
            lay.addWidget(b)
        else:
            bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            bb.accepted.connect(lambda: (d.pressed.append("OK"), d.accept()))
            bb.rejected.connect(d.reject)
            lay.addWidget(bb)
        return d

    def run_dialog(self, d):
        def press():
            d.edit.setFocus()
            QApplication.processEvents()
            ctrl_enter(d.edit)
            if d.isVisible():
                d.reject()              # (not closed by it: the test fails below)
        QTimer.singleShot(0, press)
        return d.exec()

    def test_ok_from_a_box_of_several_lines(self):
        d = self.dialog(QPlainTextEdit)
        d.edit.setPlainText("two\nlines")
        self.assertEqual(self.run_dialog(d), QDialog.Accepted)
        self.assertEqual(d.pressed, ["OK"])
        self.assertEqual(d.edit.toPlainText(), "two\nlines")     # (no new line put in)

    def test_its_default_button_from_a_line_box(self):
        d = self.dialog(QLineEdit, default=True)
        self.assertEqual(self.run_dialog(d), QDialog.Accepted)
        self.assertEqual(d.pressed, ["Make"])

    def test_not_in_the_main_window(self):
        v = self.v
        v.setFocus()
        QApplication.processEvents()
        ctrl_enter(v)
        self.assertTrue(self.win.isVisible())


if __name__ == "__main__":
    unittest.main()
