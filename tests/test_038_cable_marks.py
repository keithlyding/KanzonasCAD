"""Cable marks (0.38; the owner, Dec 15 2026: "How can I mark a cable if I don't use a fan in?
... I go from the terminal block to the disconnect to the motor ... it's a four conductor cable
running out of the terminal Block"; then "if the cable is on the same page, I only need it to
be marked on one end"): CABLEMARK draws a line across a cable's wires with its name and type;
the pull list names the conductors it crosses by it, the bill of materials lists the cable,
Check project lists a mark crossing no wire."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in
from tests.test_pull import Builder

from kanzonascad import bom
from kanzonascad import cablemarks
from kanzonascad import checks
from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import pull


class CableMarkTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        # (four wires across, at y 2, 2.5, 3, 3.5: an L1 L2 L3 PE circuit drawn as wires)
        with self.p.edit("Wires") as ed:
            for y in (2.0, 2.5, 3.0, 3.5):
                ed.add(self.s, M.Wire([(1.0, y), (9.0, y)]))

    def tearDown(self):
        if self.v.cmd is not None:
            self.v.cmd.finish()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def marks(self):
        return [e for e in self.s.entities.values() if isinstance(e, M.CableMark)]

    def mark(self, a="5,1.5", b="5,4", name="", ctype=""):
        before = {e.id for e in self.marks()}
        self.v.run(C.CableMarkCmd)
        type_in(self.v, a, b, name, ctype)
        got = [e for e in self.marks() if e.id not in before]
        self.assertEqual(len(got), 1)
        self.assertIsNone(self.v.cmd)
        return got[0]

    def test_across_the_wires_named_and_typed(self):
        m = self.mark(ctype="4C 12AWG")
        page = self.p.sheet_number(self.s)
        self.assertEqual(m.cable, "W%s01" % page)
        self.assertEqual(m.ctype, "4C 12AWG")
        self.assertEqual(m.p1, (5.0, 1.5))
        self.assertEqual(m.p2, (5.0, 4.0))
        crossed = cablemarks.crossed(self.s, m)
        self.assertEqual([w.points[0][1] for w in crossed], [2.0, 2.5, 3.0, 3.5])
        # (the name and type past its second point, a tick at each end)
        texts = [t.text for t in m.parts() if isinstance(t, M.Text)]
        self.assertEqual(sorted(texts), sorted([m.cable, "4C 12AWG"]))
        lines = [q for q in m.parts() if isinstance(q, M.Line)]
        self.assertEqual(len(lines), 3)
        for t in m.parts():
            if isinstance(t, M.Text):
                self.assertGreater(t.bbox()[1], 4.0 - 1e-9)

    def test_next_name_passes_over_marks(self):
        self.mark()
        page = self.p.sheet_number(self.s)
        self.assertEqual(fans.next_cable(self.p, self.s), "W%s02" % page)
        second = self.mark("7,1.5", "7,4")
        self.assertEqual(second.cable, "W%s02" % page)

    def test_a_typed_name_and_the_cable_type_offered_for_its_other_end(self):
        self.mark(name="w9", ctype="4C 10AWG")
        m = self.mark("7,1.5", "7,4", name="W9")
        self.assertEqual(m.cable, "W9")
        self.assertEqual(m.ctype, "4C 10AWG")
        self.assertEqual(sorted(cablemarks.cables(self.p)), ["W9"])

    def test_a_line_across_no_wire_is_refused(self):
        self.v.run(C.CableMarkCmd)
        type_in(self.v, "5,5", "5,7")
        self.assertEqual(self.v.cmd.step, "p2")
        type_in(self.v, "5,1.5")
        self.assertEqual(self.v.cmd.step, "name")
        self.assertEqual(self.v.cmd.n, 4)

    def test_moved_turned_and_back_is_exact_text_kept_paper_sized(self):
        m = self.mark(ctype="4C")
        k = m.moved(3.7, -1.9).moved(-3.7, 1.9)
        self.assertLess(G.dist(k.p1, m.p1) + G.dist(k.p2, m.p2), 1e-12)
        self.assertEqual(k.height, m.height)
        r = m
        for _i in range(4):
            r = r.rotated((2.0, 3.0), 90.0)
        self.assertLess(G.dist(r.p1, m.p1), 1e-9)
        self.assertLess(G.dist(r.p2, m.p2), 1e-9)
        self.assertEqual(m.rotated((0, 0), 90.0).height, m.height)
        g = m.with_grip(2, (5.0, 5.0))
        self.assertEqual((g.p1, g.p2), (m.p1, (5.0, 5.0)))

    def test_save_open_undo_redo(self):
        m = self.mark(name="W7", ctype="4C 12AWG")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.kzcad")
            self.p.save(path)
            q = M.Project.load(path)
            got = [e for s in q.sheets for e in s.entities.values()
                   if isinstance(e, M.CableMark)]
            self.assertEqual([(e.p1, e.p2, e.cable, e.ctype, e.height) for e in got],
                             [(m.p1, m.p2, m.cable, m.ctype, m.height)])
        self.p.undo()
        self.assertEqual(self.marks(), [])
        self.p.redo()
        self.assertEqual(len(self.marks()), 1)

    def test_bill_of_materials(self):
        self.mark(name="W1", ctype="4C 12AWG")
        self.mark("7,1.5", "7,4", name="W1")
        self.mark("8,1.5", "8,4", name="W2", ctype="4c 12awg")
        rows = [r for r in bom.rows(self.p) if r["kind"] == "cable"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["qty"], rows[0]["tags"], rows[0]["desc"]),
                         (2, ["W1", "W2"], "Cable, 4C 12AWG"))

    def test_bill_of_materials_sheets_follow(self):
        # (the quick battery, seed 11, step 103: a mark drawn and the BOM's sheets left as
        # they were; model._BOM_KINDS)
        from kanzonascad import report_sheets
        self.win.report_sheet("bom")
        self.v.show_sheet(self.s.id)
        m = self.mark(name="W1", ctype="4C 12AWG")
        self.assertFalse(report_sheets.stale(self.p, "bom"))
        with self.p.edit("Type") as ed:
            ed.change(self.s, self.s.entities[m.id].copy(ctype="4C 10AWG"))
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_check_project(self):
        m = self.mark(name="W1")
        self.assertEqual(list(checks._cable_marks(self.p, checks.WARNING)), [])
        with self.p.edit("Move") as ed:
            ed.change(self.s, m.moved(0.0, 10.0))
        got = list(checks._cable_marks(self.p, checks.WARNING))
        self.assertEqual(len(got), 1)
        self.assertIn("crosses no wire", got[0].text)
        with self.p.edit("Name") as ed:
            ed.change(self.s, self.s.entities[m.id].copy(cable=""))
        got = list(checks._cable_marks(self.p, checks.WARNING))
        self.assertIn("no cable name", got[0].text)

    def test_properties_type_goes_to_the_whole_cable(self):
        a = self.mark(name="W1", ctype="4C")
        b = self.mark("7,1.5", "7,4", name="W1")
        c = self.mark("8,1.5", "8,4", name="W2", ctype="3C")
        groups = props_panel.fields_for(self.win, self.p, self.s, [a])
        own = dict(groups)["Cable mark"]
        fields = {f.key: f for f, _v, _x in own}
        self.assertEqual(set(fields), {"cable", "cable_type", "height"})
        with self.p.edit("Properties") as ed:
            fields["cable_type"].put(ed, self.s, self.s.entities[a.id], "4C 14AWG")
        self.assertEqual([self.s.entities[e.id].ctype for e in (a, b, c)],
                         ["4C 14AWG", "4C 14AWG", "3C"])
        with self.p.edit("Properties") as ed:
            fields["cable"].put(ed, self.s, self.s.entities[a.id], "w5")
        self.assertEqual([self.s.entities[e.id].cable for e in (a, b)], ["W5", "W1"])


class CableMarkPullListTest(unittest.TestCase):
    def setUp(self):
        self.b = Builder()

    def tearDown(self):
        if self.b.v.cmd is not None:
            self.b.v.cmd.finish()
        self.b.close()
        self.assertTrue(APP)

    def test_conductors_named_by_the_mark(self):
        b = self.b
        s, _s2 = b.two_panels()
        p = b.p
        before = pull.table(p)[1]
        field = [r for r in before if "FIELD" in (r[0], r[1])]
        self.assertTrue(field)
        # (the field pushbutton's wire to terminal 1: a mark across it, where it runs)
        w = [e for e in s.entities.values() if isinstance(e, M.Wire)
             and any(abs(q[0] - 1.0) < 1.5 for q in e.points)][0]
        a, c = w.points[0], w.points[1]
        mid = ((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0)
        ux, uy = (c[0] - a[0]), (c[1] - a[1])
        n = (ux * ux + uy * uy) ** 0.5
        px, py = -uy / n * 0.3, ux / n * 0.3
        b.v.run(C.CableMarkCmd)
        type_in(b.v, "%r,%r" % (mid[0] - px, mid[1] - py), "%r,%r" % (mid[0] + px, mid[1] + py),
                "W100", "2C 14AWG")
        rows = [r for r in pull.table(p)[1] if "FIELD" in (r[0], r[1])]
        self.assertEqual({(r[2], r[3]) for r in rows}, {("W100", "2C 14AWG")})
        self.assertTrue(all(r[2] != "W100" for r in pull.table(p)[1]
                            if "FIELD" not in (r[0], r[1])))


if __name__ == "__main__":
    unittest.main()
