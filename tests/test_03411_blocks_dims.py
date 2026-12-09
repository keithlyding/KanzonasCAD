"""0.34.11 (the owner): a dimension snaps at its dimension line's ends and middle, its
extension lines' ends and its text (text couldn't be put at a dimension: only its two
definition points snapped); Make block asks where a footprint's label goes (Enter: above it;
it was in the middle, moved in Edit block every time); a footprint made on a DIN rail takes
its rail point where the rail crosses it (it took the middle of the drawing); and a footprint
with no tag shows its tag ("?") to start, not its block's name."""

import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M

NAME = "Test 03411 footprint"


def details(name=NAME):
    return {"kind": "footprint", "name": name, "category": "", "description": "",
            "role": "device", "contact": "", "prefix": "", "pin_names": [], "replace": True}


class DimensionSnaps(unittest.TestCase):
    def test_snap_points(self):
        d = M.Dimension((0, 0), (4, 0), (2, 1), height=0.125)
        got = d.snap_points()
        self.assertIn(("node", (0.0, 0.0)), got)
        self.assertIn(("end", (0.0, 1.0)), got)                 # (the dimension line's ends)
        self.assertIn(("end", (4.0, 1.0)), got)
        self.assertIn(("mid", (2.0, 1.0)), got)
        text = [e for e in d.parts() if isinstance(e, M.Text)][0]
        self.assertIn(("insert", text.pos), got)
        ext = [q for k, q in got if k == "end" and abs(q[1] - (1.0 + 0.75 * 0.125)) < 1e-9]
        self.assertEqual(sorted(ext), [(0.0, 1.09375), (4.0, 1.09375)])   # (extension lines)

    def test_a_gaps_length_off_keeps_its_points_moved_away_and_back(self):
        # (the sweep, 0.36, seed 8807: the dimension line a gap's length (half its height)
        # from its points; moved (0.3, 0.7) and back, 8.0 came back 7.999999999999999 and the
        # extension lines' outer ends showed up as two more snap points)
        d = M.Dimension((14.75, 8.5), (16.75, 8.5), (15.75, 8.0), height=1.0)
        back = d.moved(0.3, 0.7).moved(-0.3, -0.7)
        self.assertNotEqual(back.loc, d.loc)              # (the rounding is there)
        self.assertEqual([k for k, _q in back.snap_points()], [k for k, _q in d.snap_points()])
        for (_k, q), (_k2, r) in zip(d.snap_points(), back.snap_points()):
            self.assertAlmostEqual(q[0], r[0], places=9)
            self.assertAlmostEqual(q[1], r[1], places=9)
        # (its extension lines' outer ends are snaps, as at any other distance)
        self.assertIn(("end", (14.75, 7.25)), d.snap_points())

    def test_view_snaps_to_its_text(self):
        win, v = window()
        try:
            with v.project.edit("draw") as ed:
                ed.add(v.sheet(), M.Dimension((0, 0), (4, 0), (2, 1), height=0.125))
            dim = [e for e in v.sheet().entities.values() if isinstance(e, M.Dimension)][0]
            at = [e for e in dim.parts() if isinstance(e, M.Text)][0].pos
            got = v.object_snap((at[0] + 0.001, at[1] + 0.001), {"insert", "end", "mid"})
            self.assertEqual(got[0], "insert")
            self.assertEqual(tuple(got[1]), tuple(at))
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()


class MakeFootprint(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        self.win.ask_block_details = lambda ents: details()

    def tearDown(self):
        if self.lib.get("footprint", NAME) is not None:
            self.lib.delete_block("footprint", NAME)
        for _w, d in self.win.documents():
            d.project.saved_at = len(d.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def make(self, *typed, rail=None, box=((1, 1), (3, 1), (3, 4), (1, 4))):
        with self.p.edit("draw") as ed:
            if rail is not None:
                ed.add(self.v.sheet(), M.Rail(rail[0], rail[1], "TS35x7.5", 1.38, 0.3))
            r = ed.add(self.v.sheet(), M.Polyline(list(box), True))
        self.v.set_selection({r.id})
        self.v.run(C.MakeBlockCmd)
        type_in(self.v, "1,1")
        self.assertIsNotNone(self.v.cmd, "Make block didn't ask where the label goes")
        type_in(self.v, *typed)
        self.assertIsNone(self.v.cmd)
        return self.lib.get("footprint", NAME)

    def test_label_above_on_enter(self):
        fp = self.make("")
        h = 0.08 * self.v.sheet().k()
        self.assertEqual(fp.label_point(), (1.0, 3.0 + 0.75 * h))     # (base 1,1: block coords)

    def test_label_where_picked(self):
        fp = self.make("2,2")
        self.assertEqual(fp.label_point(), (1.0, 1.0))

    def test_copy_put_back_shows_its_tag(self):
        self.make("")
        ins = [e for e in self.v.sheet().inserts() if e.defn.kind == "footprint"][0]
        self.assertEqual(ins.label, "tag")
        self.assertEqual(ins.label_text().text, "?")

    def test_rail_point_on_the_rail_under_it(self):
        # (the drawing's middle is 2, 2.5; the rail runs across it at y = 3)
        fp = self.make("", rail=((0, 3), (10, 3)))
        self.assertEqual(fp.rail_pos, (1.0, 2.0))
        ins = [e for e in self.v.sheet().inserts() if e.defn.kind == "footprint"][0]
        from kanzonascad.railsnap import on_rail
        self.assertTrue(on_rail(self.v.sheet(), ins))

    def test_no_rail_keeps_the_middle(self):
        fp = self.make("", rail=((0, 8), (10, 8)))
        self.assertIsNone(fp.rail_pos)
        self.assertEqual(fp.rail_point(), (1.0, 1.5))


if __name__ == "__main__":
    unittest.main()
