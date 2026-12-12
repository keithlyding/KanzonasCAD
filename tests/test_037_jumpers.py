"""Jumpers (0.37; the owner, Dec 11 2026: "a jumper maker (panel drawing), similar to the way din
rail and wire duct works... all I'm using for the jumper is a rectangle and a hatch, but
they're separate"; asked: a bar with a hatch, its poles and pitch set by the user, on the bill
of materials by catalog number): JUMPER draws one from the first pole's center to the last's,
a hatched bar whole poles long; Properties changes it; the bill of materials lists it."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import bom
from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M

MM = 1 / 25.4


class JumpersTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()

    def tearDown(self):
        if self.v.cmd is not None:
            self.v.cmd.finish()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def jumpers(self):
        return [e for e in self.s.entities.values() if isinstance(e, M.Jumper)]

    def draw(self, *typed):
        self.v.run(C.JumperCmd)
        type_in(self.v, *typed)
        got = self.jumpers()
        self.assertEqual(len(got), 1)
        return got[0]

    def test_first_pole_to_last(self):
        p = 5.2 * MM
        j = self.draw("P5.2mm", "2,3", "%.12g,3" % (2 + 3 * p))
        self.assertEqual(j.poles(), 4)
        self.assertAlmostEqual(j.pitch, p)
        self.assertAlmostEqual(j.length(), 4 * p)
        # (the bar reaches half a pitch past the first and last poles' centers)
        self.assertAlmostEqual(j.p1[0], 2 - p / 2)
        self.assertAlmostEqual(j.p2[0], 2 + 3.5 * p)
        centers = [q for k, q in j.snap_points() if k == "center"]
        self.assertEqual(len(centers), 4)
        self.assertAlmostEqual(centers[0][0], 2.0)
        self.assertAlmostEqual(centers[-1][0], 2 + 3 * p)

    def test_the_end_rounds_to_a_whole_pole(self):
        p = 5.2 * MM
        j = self.draw("P5.2mm", "2,3", "%.12g,3.01" % (2 + 2.7 * p))   # (straight across)
        self.assertEqual(j.poles(), 4)                  # (2.7 pitches: the 4th pole)
        self.assertAlmostEqual(j.p1[1], 3.0)
        self.assertAlmostEqual(j.p2[1], 3.0)

    def test_poles_typed_toward_the_cursor(self):
        self.v.run(C.JumperCmd)
        type_in(self.v, "P0.25", "2,3")
        self.v.cursor = (2.0, 1.0)                      # (down)
        type_in(self.v, "6")
        j = self.jumpers()[0]
        self.assertEqual(j.poles(), 6)
        self.assertAlmostEqual(j.p1[0], 2.0)
        self.assertAlmostEqual(j.p1[1], 3.125)
        self.assertAlmostEqual(j.p2[1], 3.125 - 1.5)

    def test_drawn_as_a_hatched_bar(self):
        j = self.draw("P0.2", "W0.25", "1,1", "1.8,1")
        parts = j.parts()
        outline = parts[0]
        self.assertIsInstance(outline, M.Polyline)
        self.assertTrue(outline.closed)
        bb = outline.bbox()
        self.assertAlmostEqual(bb[3] - bb[1], 0.25)
        self.assertAlmostEqual(bb[2] - bb[0], 1.0)
        hatch = [x for x in parts[1:] if isinstance(x, M.Line)]
        self.assertGreater(len(hatch), 5)
        for x in hatch:                                 # (inside the bar, at 45 degrees)
            for q in (x.p1, x.p2):
                self.assertTrue(bb[0] - 1e-9 <= q[0] <= bb[2] + 1e-9 and
                                bb[1] - 1e-9 <= q[1] <= bb[3] + 1e-9, q)
            self.assertAlmostEqual(abs(x.p2[0] - x.p1[0]), abs(x.p2[1] - x.p1[1]))

    def test_grip_stretches_by_whole_poles(self):
        j = self.draw("P0.2", "1,1", "1.6,1")
        self.assertEqual(j.poles(), 4)
        k = j.with_grip(2, (2.13, 1.4))
        self.assertEqual(k.poles(), 6)
        self.assertAlmostEqual(k.length(), 1.2)
        self.assertEqual(k.p1, j.p1)

    def test_moved_and_back_is_exact(self):
        j = self.draw("P5.2mm", "1.1,1.3", "2.3,1.3")
        k = j.moved(3.7, -1.9).moved(-3.7, 1.9)
        self.assertEqual(k.poles(), j.poles())
        r = j
        for _i in range(4):
            r = r.rotated(j.p1, 90.0)
        self.assertLess(G.dist(r.p2, j.p2), 1e-9)
        self.assertEqual(r.poles(), j.poles())

    def test_on_the_bill_of_materials(self):
        self.draw("P0.2", "1,1", "1.6,1")
        with self.p.edit("Part") as ed:
            for j in self.jumpers():
                ed.change(self.s, j.copy(attrs={"MFR": "PHOENIX", "CAT": "3030174",
                                                "DESC": "Plug-in bridge"}))
            ed.add(self.s, self.jumpers()[0].moved(0.0, 1.0).copy(id=None))
            ed.add(self.s, M.Jumper((1, 5), (2, 5), 0.2, 0.2))      # (no part: by poles)
        rows = [r for r in bom.rows(self.p) if r["kind"] == "jumper"]
        self.assertEqual(len(rows), 2, rows)
        cat = [r for r in rows if r["cat"] == "3030174"][0]
        self.assertEqual(cat["qty"], 2)
        self.assertEqual(cat["mfr"], "PHOENIX")
        loose = [r for r in rows if not r["cat"]][0]
        self.assertEqual(loose["qty"], 1)
        self.assertIn("5 poles", loose["desc"])

    def test_save_open_and_undo(self):
        j = self.draw("P0.2", "W0.3", "1,1", "1.6,1")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "j" + M.FILE_SUFFIX)
            self.p.save(path)
            q = M.Project.load(path)
        k = q.sheets[0].entities[j.id]
        self.assertEqual(k.to_dict(), j.to_dict())
        self.p.undo()
        self.assertEqual(self.jumpers(), [])

    def test_pitch_typed_undone_and_redone_with_the_jumper(self):
        # (battery seed 10107: P and W wrote the setting outside any edit, so after Undo all
        # and Redo all the project kept the pitch it had before)
        self.assertNotIn("jumper_pitch", self.p.settings)
        self.draw("P6.2mm", "W0.3", "1,1", "3")
        self.assertAlmostEqual(self.p.settings["jumper_pitch"], 6.2 / 25.4)
        self.assertAlmostEqual(self.p.settings["jumper_width"], 0.3)
        self.p.undo()
        self.assertEqual(self.jumpers(), [])
        self.assertNotIn("jumper_pitch", self.p.settings)
        self.assertNotIn("jumper_width", self.p.settings)
        self.p.redo()
        self.assertEqual(len(self.jumpers()), 1)
        self.assertAlmostEqual(self.p.settings["jumper_pitch"], 6.2 / 25.4)
        self.assertAlmostEqual(self.jumpers()[0].pitch, 6.2 / 25.4)

    def test_properties_change_poles_and_part(self):
        from kanzonascad import dialogs
        j = self.draw("P0.2", "1,1", "1.6,1")
        dlg = dialogs.JumperPropertiesDialog(self.win, self.p, j)
        dlg.poles.setValue(7)
        dlg.pitch.setText("5.2mm")
        dlg.edits["CAT"].setText("3030174")
        new = dlg.changed()
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0].poles(), 7)
        self.assertAlmostEqual(new[0].pitch, 5.2 * MM)
        self.assertEqual(new[0].p1, j.p1)
        self.assertEqual(new[0].attrs["CAT"], "3030174")


if __name__ == "__main__":
    unittest.main()
