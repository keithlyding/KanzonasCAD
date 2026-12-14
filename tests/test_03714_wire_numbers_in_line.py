"""Wire numbers in line (the owner, Dec 12 2026, as AutoCAD Electrical's in-line wire numbers):
Project properties (Schematic: Wire numbers placed) puts a project's numbers above their wires
or in line, a sheet can choose its own (Sheet properties) and a wire its own (Properties, the
Wire number window). In line, the number is centered on its wire and a gap is wiped round it:
on the screen and printed, and cut out of the wire in a DXF."""
import os
import sys
import tempfile
import unittest

from PySide6.QtGui import QImage, QPainter

from tests.util import APP

from kanzonascad import fileio
from kanzonascad import model as M
from kanzonascad import render
from kanzonascad import wirenums


def project_with(*wires):
    p = M.Project.new()
    s = p.sheets[0]
    with p.edit("wires") as ed:
        for pts, num in wires:
            ed.add(s, M.Wire(pts, num=num, num_lock=True))
    return p, s


def center(box):
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


class InLineTest(unittest.TestCase):
    def test_above_to_start_with_no_gap(self):
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"))
        self.assertEqual(p.num_spot(s), "above")
        (t,) = wirenums.labels(p, s)
        self.assertGreater(t.bbox()[1], 5.0)            # (over the wire, clear of it)
        self.assertEqual(wirenums.label_gaps(p, s), [])

    def test_in_line_centered_on_the_wire_with_a_gap_round_it(self):
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"),
                            ([(10.0, 2.0), (10.0, 9.0)], "602"))
        p.settings["wire_num_spot"] = "inline"
        got = {t.text: t for t in wirenums.labels(p, s)}
        x, y = center(got["601"].bbox())
        self.assertAlmostEqual(y, 5.0, delta=0.01)
        self.assertTrue(2.0 < x < 8.0)
        x, y = center(got["602"].bbox())
        self.assertAlmostEqual(x, 10.0, delta=0.01)
        self.assertEqual(got["602"].angle, 90.0)
        gaps = {g[4].text: g for g in wirenums.label_gaps(p, s)}
        self.assertEqual(set(gaps), {"601", "602"})
        (cx, cy), u, half, layer, t = gaps["601"]
        self.assertEqual((u, layer), ((1.0, 0.0), "WIRES"))
        box = t.bbox()
        # (wider than the number, and inside the wire's piece)
        self.assertGreater(half, (box[2] - box[0]) / 2.0)
        self.assertTrue(2.0 < cx - half and cx + half < 8.0)
        (cx, cy), u, half, layer, t = gaps["602"]
        self.assertEqual(u, (0.0, 1.0))
        self.assertGreater(half, (t.bbox()[3] - t.bbox()[1]) / 2.0)

    def test_sheet_and_wire_choose_their_own(self):
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"),
                            ([(2.0, 3.0), (8.0, 3.0)], "602"))
        p.settings["wire_num_spot"] = "inline"
        s.num_spot = "above"
        s.version += 1
        self.assertEqual(wirenums.label_gaps(p, s), [])
        w = next(w for w in s.wires() if w.num == "602")
        with p.edit("its own") as ed:
            ed.change(s, w.copy(num_spot="inline"))
        self.assertEqual([g[4].text for g in wirenums.label_gaps(p, s)], ["602"])
        self.assertEqual(p.num_spot(s, s.entities[w.id]), "inline")
        self.assertEqual(p.num_spot(s, next(w for w in s.wires() if w.num == "601")), "above")

    def test_kept_through_save_and_open(self):
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"))
        p.settings["wire_num_spot"] = "inline"
        s.num_spot = "above"
        w = s.wires()[0]
        with p.edit("its own") as ed:
            ed.change(s, w.copy(num_spot="inline"))
        q = M.Project.from_dict(p.to_dict())
        self.assertEqual(q.settings["wire_num_spot"], "inline")
        self.assertEqual(q.sheets[0].num_spot, "above")
        self.assertEqual(q.sheets[0].wires()[0].num_spot, "inline")

    def test_a_wire_broken_by_a_symbol_keeps_its_choice(self):
        from tests.util import window, type_in
        from kanzonascad import commands as C
        win, v = window()
        try:
            v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
            s = v.sheet()
            with v.project.edit("wire") as ed:
                ed.add(s, M.Wire([(2.0, 5.0), (8.0, 5.0)], num_spot="inline"))
            v.run(C.InsertCmd, win.library.get("symbol", "Relay coil"), {})
            type_in(v, "5,5")
            self.assertEqual(len(s.wires()), 2)
            self.assertEqual({x.num_spot for x in s.wires()}, {"inline"})
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()

    def _shot(self):
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"))
        p.settings["wire_num_spot"] = "inline"
        (cx, cy), _u, half, _lay, t = wirenums.label_gaps(p, s)[0]
        k = 100.0
        r = render.SheetRenderer(p, s)
        img = QImage(1100, 1000, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        painter = QPainter(img)
        painter.translate(0, 1000)
        painter.scale(k, -k)
        r.paint(painter)
        painter.end()

        def at(x, y):
            return img.pixelColor(int(round(x * k)), int(round(1000 - y * k)))
        return at, (cx, cy), half, t.bbox()

    def test_gap_drawn_in_the_paper_color(self):
        self.assertTrue(APP)
        at, (cx, _cy), half, box = self._shot()
        ink = at(3.0, 5.0)                            # (the wire, away from its number)
        paper = at(3.0, 4.5)
        self.assertNotEqual(ink, paper)
        # (in the gap, just past the number's end: paper, not wire)
        gx = (box[2] + cx + half) / 2.0
        self.assertEqual(at(gx, 5.0), paper)

    @unittest.skipIf(sys.platform == "win32", "Windows' offscreen Qt draws no text")
    def test_number_drawn_in_its_gap(self):
        self.assertTrue(APP)
        at, (_cx, cy), _half, box = self._shot()
        paper = at(3.0, 4.5)
        # (some pixel across the number's box is inked)
        inked = any(at(box[0] + (box[2] - box[0]) * i / 40.0, cy) != paper
                    for i in range(41))
        self.assertTrue(inked)

    def test_cut_out_of_the_wire_in_a_dxf(self):
        import ezdxf
        p, s = project_with(([(2.0, 5.0), (8.0, 5.0)], "601"))
        p.settings["wire_num_spot"] = "inline"
        (cx, cy), _u, half, _lay, _t = wirenums.label_gaps(p, s)[0]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.dxf")
            fileio.export_dxf(p, s, path, include_frame=False)
            doc = ezdxf.readfile(path)
        xs = []
        for e in doc.modelspace():
            if e.dxftype() in ("LWPOLYLINE", "LINE") and e.dxf.layer == "WIRES":
                pts = [(q[0], q[1]) for q in e.get_points()] if e.dxftype() == "LWPOLYLINE" \
                    else [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
                if all(abs(q[1] - 5.0) < 1e-6 for q in pts):
                    xs.append(sorted(q[0] for q in pts))
        xs.sort()
        self.assertEqual(len(xs), 2, xs)
        self.assertAlmostEqual(xs[0][1], cx - half, places=4)
        self.assertAlmostEqual(xs[1][0], cx + half, places=4)


class InLineWindowsTest(unittest.TestCase):
    def setUp(self):
        from tests.util import window
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("wires") as ed:
            # (one number on two wires joined at a corner: the choice is the number's)
            self.a = ed.add(self.s, M.Wire([(1.0, 8.0), (5.0, 8.0)], num="601",
                                           num_lock=True))
            self.b = ed.add(self.s, M.Wire([(5.0, 8.0), (5.0, 4.0)], num="601",
                                           num_lock=True))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def spots(self):
        return [self.s.entities[w.id].num_spot for w in (self.a, self.b)]

    def settle(self):
        from PySide6.QtTest import QTest
        for _i in range(500):
            if not self.win.props_busy():
                return
            QTest.qWait(5)
        self.fail("the panel never filled")

    def test_properties_panel_sets_every_wire_of_the_number(self):
        from kanzonascad import props_panel as PP
        self.win.properties()
        self.v.set_selection({self.a.id})
        self.settle()
        w = self.win.props_panel.widgets["num_spot"]
        self.assertEqual(w.currentText(), "As the sheet")
        i = next(j for j, x in enumerate(w.datas) if PP._same(x, "inline"))
        n = len(self.p.undo_stack)
        w.setCurrentIndex(i)
        w.activated.emit(i)
        self.settle()
        self.assertEqual(self.spots(), ["inline", "inline"])
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(len(wirenums.label_gaps(self.p, self.s)), 1)
        self.p.undo()
        self.assertEqual(self.spots(), [None, None])

    def test_wire_number_window(self):
        asked = []

        def ask(num, tap_of=None, own="", locked=False):
            asked.append(self.win._asking_num_spot)
            return (num, own, locked, "", "inline")
        self.win.ask_wire_number = ask
        self.win.edit_wire_number(self.s.entities[self.a.id])
        self.assertEqual(asked, [(None, "above")])
        self.assertEqual(self.spots(), ["inline", "inline"])
        self.assertEqual(self.p.undo_stack[-1].name, "Wire number placed")
        # (a window answering as before, four items, leaves it as it is)
        self.win.ask_wire_number = lambda num, tap_of=None, own="", locked=False: (
            num, own, locked, "")
        n = len(self.p.undo_stack)
        self.win.edit_wire_number(self.s.entities[self.a.id])
        self.assertEqual(self.spots(), ["inline", "inline"])
        self.assertEqual(len(self.p.undo_stack), n)

    def test_the_window_itself(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication, QComboBox, QDialog
        from kanzonascad.dialogs import wire_number_dialog

        def answer():
            dlg = next(w for w in QApplication.topLevelWidgets()
                       if isinstance(w, QDialog) and w.isVisible())
            box = dlg.findChild(QComboBox, "num_spot")
            self.assertEqual(box.itemText(0), "As the sheet (in line)")
            box.setCurrentIndex(box.findData("above"))
            dlg.accept()
        QTimer.singleShot(0, answer)
        got = wire_number_dialog(self.win, "601", spot="inline", sheet_spot="inline")
        self.assertEqual(got[4], "above")

    def test_project_and_sheet_properties(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication, QComboBox, QDialog
        from kanzonascad import dialogs

        def pick(name, data):
            def go():
                dlg = next(w for w in QApplication.topLevelWidgets()
                           if isinstance(w, QDialog) and w.isVisible())
                box = dlg.findChild(QComboBox, name)
                box.setCurrentIndex(box.findData(data))
                dlg.accept()
            QTimer.singleShot(0, go)
        pick("wire_num_spot", "inline")
        dialogs.project_properties(self.win, self.p)
        self.assertEqual(self.p.settings["wire_num_spot"], "inline")
        self.assertEqual(len(wirenums.label_gaps(self.p, self.s)), 1)
        pick("sheet_num_spot", "above")
        dialogs.sheet_properties(self.win, self.p, self.s)
        self.assertEqual(self.s.num_spot, "above")
        self.assertEqual(wirenums.label_gaps(self.p, self.s), [])


if __name__ == "__main__":
    unittest.main()
