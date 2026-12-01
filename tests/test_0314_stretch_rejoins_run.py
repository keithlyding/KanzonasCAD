"""A wire stretched by Move that must keep a pin on its middle (it ran through it before) can
come back onto its old run at that pin, not only at its next corner (the long battery, 0.31.3,
seed 202611305, step 11: breakers piled on one another, a wire running through one's L1 and
ending on another's T1; that breaker moved down and across, every way to the wire's far end
either left the L1 it ran through or crossed a pin, and the plain jog was kept, through the
L2 and T2 of a breaker the move left where it was)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class StretchRejoinsRunTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        name = "Circuit breaker 3-pole"

        def cb(tag, pos):
            return M.Insert(name, pos, 270.0, 1.0, False, {"TAG": tag},
                            lib.get("symbol", name), 0.1)
        with self.p.edit("parts") as ed:
            self.cb102 = ed.add(self.s, cb("CB102", (13.75, 4.25))).id
            self.cb113 = ed.add(self.s, cb("CB113", (12.75, 4.75))).id
            self.cb119 = ed.add(self.s, cb("CB119", (12.75, 5.25))).id
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(18.75, 6.5), (9.75, 6.5)]))
            ed.add(self.s, M.Wire([(13.75, 7.0), (13.75, 4.5)]))
            self.w = ed.add(self.s, M.Wire([(13.25, 6.5), (13.25, 4.5)])).id

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def pins(self, eid):
        return dict(self.s.entities[eid].pin_points())

    def test_comes_back_at_the_pin_it_keeps(self):
        from tests import battery_checks as BC
        self.assertEqual(self.pins(self.cb119)["L1"], (13.25, 5.5))
        self.v.set_selection({self.cb113})
        self.v.run(C.MoveCmd)
        self.v.input_text("0,0")
        self.v.input_text("@0.5,-0.75")
        self.assertIsNone(self.v.cmd)
        w = self.s.entities[self.w]
        self.assertEqual(BC.stretched_clear_of_pins(self.p, self.p.undo_stack[-1]), 1)
        pts = w.points
        self.assertTrue(any(G.dist(pts[i], self.pins(self.cb113)["T1"]) < 1e-6 for i in (0, -1)),
                        pts)
        self.assertTrue(w.touches(self.pins(self.cb119)["L1"]), pts)  # (kept, as before)
        for n, q in self.pins(self.cb102).items():
            self.assertFalse(w.touches(q), (n, pts))
        self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                            for a, b in zip(pts, pts[1:])), pts)



class DragLeavesNoNearMissTest(unittest.TestCase):
    """An end dragged onto a wire end off the grid takes a way that stops just short of no
    pin or wire end (the long battery, 0.31.3, seed 202611303, step 1016: its way turned
    halfway along, 0.0024" short of the next wire's end, a wire that looks joined and
    isn't)."""

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_no_turn_just_short(self):
        from kanzonascad import wires as W
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(10.5, 6.25), (10.9952, 6.25)]))
            ed.add(self.s, M.Wire([(11.5, 6.25), (12.0, 6.25)]))
            w = ed.add(self.s, M.Wire([(11.5, 5.75), (12.0, 5.75)]))
        old = self.s.entities[w.id]
        got = W.end_drag_clear(self.s, self.p.settings, old, old.end_moved(0, (10.9952, 6.25)))
        self.assertEqual(tuple(got.points[0]), (10.9952, 6.25))
        self.assertEqual(tuple(got.points[-1]), (12.0, 5.75))
        self.assertEqual(W._met(self.s, got.points, w.id), set(), got.points)
        self.assertEqual(W._near_misses(self.s, got.points, w.id), 0, got.points)


    def test_stretch_with_its_middle_left_behind(self):
        """A wire whose two ends Stretch moved alike, its corners outside the window: not
        moved whole, its corner slid along keeps clear of the pins too (the long battery,
        0.31.3, seed 202611312, step 1439: its top run slid through a PLC module's pin)."""
        from tests import battery_checks as BC
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        name = "Circuit breaker 3-pole"
        with self.p.edit("part") as ed:
            cb = ed.add(self.s, M.Insert(name, (10.0, 7.25), 270.0, 1.0, False, {"TAG": "CB1"},
                                         self.win.library.get("symbol", name), 0.1)).id
            w = ed.add(self.s, M.Wire([(14.25, 4.5), (14.25, 3.75), (4.25, 3.75), (4.25, 7.5),
                                       (9.0, 7.5), (9.0, 5.75)])).id
        self.assertEqual(dict(self.s.entities[cb].pin_points())["L1"], (10.5, 7.5))
        self.v.run(C.StretchCmd)
        for t in ("8.75,4.25", "14.5,6", "0,0", "@3,1.5"):
            self.v.input_text(t)
        self.assertIsNone(self.v.cmd)
        pts = self.s.entities[w].points
        self.assertEqual((tuple(pts[0]), tuple(pts[-1])), ((17.25, 6.0), (12.0, 7.25)))
        for n, q in self.s.entities[cb].pin_points():
            self.assertFalse(self.s.entities[w].touches(q), (n, pts))
        self.assertEqual(BC.stretched_clear_of_pins(self.p, self.p.undo_stack[-1], drag=True),
                         1)


    def test_a_way_through_the_one_gap(self):
        """When no plain square way and no way round the symbols is clear, the shortest square
        way on the grid that meets nothing new is taken, before a slanted piece (the owner,
        Dec 2026: round the pins first, then slanted; the long battery, 0.31.3, seed
        202611305, step 2247: a contact moved into a tangle of wires and pins). Here a wall
        of wire ends with one gap, far from where the usual ways try."""
        from kanzonascad import wires as W
        with self.p.edit("digits") as ed:
            ed.project_settings({"wire_digits": 3})     # (160 wires on the page)
        with self.p.edit("wall") as ed:
            for i in range(161):
                y = 0.125 * i
                if abs(y - 8.125) > 1e-9:
                    ed.add(self.s, M.Wire([(12.0, y), (11.9, y)]))
            w = ed.add(self.s, M.Wire([(14.0, 10.0), (14.0, 13.0)]))
        old = self.s.entities[w.id]
        got = W.end_drag_clear(self.s, self.p.settings, old, old.end_moved(0, (10.0, 10.0)))
        pts = [tuple(q) for q in got.points]
        self.assertEqual((pts[0], pts[-1]), ((10.0, 10.0), (14.0, 13.0)))
        self.assertEqual(W._met(self.s, pts, w.id), set(), pts)
        self.assertEqual(W._near_misses(self.s, pts, w.id), 0, pts)
        self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                            for a, b in zip(pts, pts[1:])), pts)
        self.assertTrue(any(abs(a[1] - 8.125) < 1e-9 for a in pts), pts)


if __name__ == "__main__":
    unittest.main()
