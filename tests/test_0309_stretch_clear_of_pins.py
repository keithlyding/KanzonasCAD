"""A wire stretched by Move (a symbol moved, the wires on its pins following it) never runs
through another symbol's pin on the way: that would wire it to the pin (the long battery,
0.30.8, seed 202611303: a disconnect moved down and across left its three wires jogged
through the pins of the fuses and contactor below it, three circuits made one, and a bus
landed on the contactor later lost its wire as drawn twice). The usual stretch is kept when
it runs clear; else another square way, else round the symbols, else a straight piece (the
owner, Nov 2026: schematics stay square)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wirenums


class StretchClearOfPinsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        # (as the battery's sheet: a disconnect, fuses and a contactor, turned to run down,
        # one under the other, wired pole to pole)
        with self.p.edit("parts") as ed:
            self.ds = ed.add(self.s, M.Insert("Disconnect 3-pole", (13.25, 12.0), 270.0, 1.0,
                                              False, {"TAG": "DS1"},
                                              lib.get("symbol", "Disconnect 3-pole"), 0.1))
            self.fu = ed.add(self.s, M.Insert("Fuses 3-pole", (13.25, 11.0), 270.0, 1.0,
                                              False, {"TAG": "FU1"},
                                              lib.get("symbol", "Fuses 3-pole"), 0.1))
            name = "Contactor power contacts 3-pole"
            self.m = ed.add(self.s, M.Insert(name, (13.25, 10.0), 270.0, 1.0, False,
                                             {"TAG": "M1"}, lib.get("symbol", name), 0.1))
        ds, fu, m = (dict(self.s.entities[e.id].pin_points()) for e in (self.ds, self.fu,
                                                                          self.m))
        with self.p.edit("wires") as ed:
            self.ws = [ed.add(self.s, M.Wire([ds["T%d" % i], fu["L%d" % i]])).id
                       for i in (1, 2, 3)]
            ed.add(self.s, M.Wire([fu["T1"], m["L1"]]))
        self.assertEqual(self.through(), [])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def through(self):
        """(wire id, tag, pin) of every wire running through a pin anywhere but its ends."""
        out = []
        for e in self.s.inserts():
            for n, q in e.pin_points():
                for w in self.s.wires():
                    if w.touches(q) and not any(G.dist(q, x) < 1e-6
                                                for x in (w.points[0], w.points[-1])):
                        out.append((w.id, e.attrs.get("TAG"), n))
        return out

    def move(self, ids, d):
        self.v.set_selection(set(ids))
        self.v.run(C.MoveCmd)
        self.v.input_text("0,0")
        self.v.input_text("@%r,%r" % d)
        self.assertIsNone(self.v.cmd)

    def square_apart(self):
        """Every wire square (no slanted piece), and none lying along another."""
        from kanzonascad import wires as W
        for wid in self.ws:
            w = self.s.entities[wid]
            self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                                for a, b in zip(w.points, w.points[1:])), w.points)
            self.assertEqual(W._overlaps(self.s, w.points, wid), 0, w.points)

    def only_way_is_round(self):
        # (straight down past the fuses and contactor: the middle pole has no square way in
        # from beside it (its neighbors' pins either side): it goes round the symbols, square;
        # the outer two come in from their sides)
        self.move([self.ds.id], (0.0, -3.0))
        self.square_apart()
        return self.through(), self.s.entities[self.ws[1]].points

    def test_only_way_is_round(self):
        through, mid = self.only_way_is_round()
        self.assertEqual(through, [])
        self.assertGreaterEqual(len(mid), 5, mid)                  # (round: four corners)

    def test_only_way_is_round_wire_around_off(self):
        # (whatever the wire-around setting: a wire through a pin is never wanted)
        self.p.settings["wire_around"] = False
        through, mid = self.only_way_is_round()
        self.assertEqual(through, [])
        self.assertGreaterEqual(len(mid), 5, mid)

    def test_moved_down_and_across_runs_clear(self):
        groups = len(set(wirenums._sheet_groups(self.s).values()))
        self.move([self.ds.id], (-3.0, -3.0))
        self.assertEqual(self.through(), [])
        # (each wire still from its disconnect pin to its fuse pin, none joined to another)
        ds = dict(self.s.entities[self.ds.id].pin_points())
        fu = dict(self.s.entities[self.fu.id].pin_points())
        for i, wid in enumerate(self.ws, 1):
            w = self.s.entities[wid]
            self.assertEqual({tuple(w.points[0]), tuple(w.points[-1])},
                             {tuple(ds["T%d" % i]), tuple(fu["L%d" % i])})
        self.assertEqual(len(set(wirenums._sheet_groups(self.s).values())), groups)
        self.square_apart()
        # (and one step: undone, all as it was)
        self.p.undo()
        self.assertEqual(self.through(), [])

    def test_clear_stretch_kept_as_before(self):
        # (moved straight up, out of the way: stretched as always, a straight longer wire)
        before = [list(map(tuple, self.s.entities[w].points)) for w in self.ws]
        self.move([self.ds.id], (0.0, 2.0))
        for wid, old in zip(self.ws, before):
            w = self.s.entities[wid]
            self.assertEqual(len(w.points), 2)
            self.assertEqual(tuple(w.points[-1]), old[-1])
            self.assertAlmostEqual(w.points[0][1], old[0][1] + 2.0)
        self.assertEqual(self.through(), [])

    def test_sideways_stretch_jogs_as_before(self):
        # (moved across and up, clear of the fuses: end_moved's jog, as before)
        self.move([self.ds.id], (2.0, 1.0))
        for wid in self.ws:
            w = self.s.entities[wid]
            self.assertEqual(len(w.points), 4)
            self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                                for a, b in zip(w.points, w.points[1:])))
        self.assertEqual(self.through(), [])

    def test_stretch_window_runs_clear(self):
        # (Stretch, its window over the disconnect and its wires' ends: the same)
        groups = len(set(wirenums._sheet_groups(self.s).values()))
        bb = self.s.entities[self.ds.id].bbox()
        self.v.run(C.StretchCmd)
        for t in ("%r,%r" % (bb[0] - 0.1, bb[1] - 0.1), "%r,%r" % (bb[2] + 0.1, bb[3] + 0.1),
                  "0,0", "@-3,-3"):
            self.v.input_text(t)
        self.assertIsNone(self.v.cmd)
        self.assertEqual(self.through(), [])
        self.assertEqual(len(set(wirenums._sheet_groups(self.s).values())), groups)


class WiresFollowingTogetherTest(unittest.TestCase):
    """The wires on a moved symbol's pins all follow it in one step: one stretched first isn't
    sent round where another's end still is (that end moves too)."""

    def test_straight_stretch_kept(self):
        win, v = window()
        try:
            v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
            p, s = v.project, v.sheet()
            d = win.library.get("symbol", "Contact NO")
            with p.edit("parts") as ed:
                c = ed.add(s, M.Insert("Contact NO", (10.0, 10.0), 0.0, 1.0, False,
                                       {"TAG": "CR1"}, d, 0.1))
            left, right = sorted((q for _n, q in s.entities[c.id].pin_points()),
                                 key=lambda q: q[0])
            step = 2 * (right[0] - left[0])
            with p.edit("wires") as ed:
                a = ed.add(s, M.Wire([left, (left[0] - 2.0, left[1])])).id
                ed.add(s, M.Wire([(right[0] + 2.0, right[1]), right]))
            v.set_selection({c.id})
            v.run(C.MoveCmd)
            v.input_text("0,0")
            v.input_text("@%r,0" % step)
            # (the left one stretched straight, as before, back over where the right pin
            # was: the right wire's end was there until it followed)
            self.assertEqual([tuple(q) for q in s.entities[a].points],
                             [(left[0] + step, left[1]), (left[0] - 2.0, left[1])])
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()
        self.assertTrue(APP)


class TurnedWholeTest(unittest.TestCase):
    """A wire rotated whole with the selection lands where the user turned it, as one moved
    whole with it does: the battery's check of stretched wires leaves it alone, and still
    sees a wire the program reshaped (the long battery, 0.31.2 candidate, seed 6015, step 1137:
    a wire rotated half a turn with a symbol, across a pin of a symbol left where it was)."""

    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        d = self.win.library.get("symbol", "Contact NO")
        with self.p.edit("parts") as ed:
            self.a = ed.add(self.s, M.Insert("Contact NO", (10.0, 10.0), 0.0, 1.0, False,
                                             {"TAG": "CR1"}, d, 0.1)).id
        self.left, self.right = sorted((q for _n, q in self.s.entities[self.a].pin_points()),
                                       key=lambda q: q[0])
        # (a second contact to the left, its right pin 2" left of CR1's left pin, and a wire
        # from CR1's right pin 3" to the right: turned half a turn about CR1's left pin, it
        # lies across CR2's right pin)
        with self.p.edit("parts") as ed:
            self.b = ed.add(self.s, M.Insert("Contact NO", (10.0, 10.0), 0.0, 1.0, False,
                                             {"TAG": "CR2"}, d, 0.1)).id
        sh = self.left[0] - 2.0 - self.right[0]
        b = self.s.entities[self.b]
        with self.p.edit("parts") as ed:
            ed.change(self.s, b.copy(pos=[b.pos[0] + sh, b.pos[1]]))
        with self.p.edit("wires") as ed:
            self.w = ed.add(self.s, M.Wire([self.right, (self.right[0] + 3.0,
                                                         self.right[1])])).id

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_rotated_whole_with_its_symbol(self):
        from tests import battery_checks as BC
        self.v.set_selection({self.a, self.w})
        self.v.run(C.RotateCmd)
        self.v.input_text("%r,%r" % self.left)
        self.v.input_text("180")
        self.assertIsNone(self.v.cmd)
        w = self.s.entities[self.w]
        pin = dict(self.s.entities[self.b].pin_points())
        cr2_right = max(pin.values(), key=lambda q: q[0])
        # (turned whole, as the user turned it: across CR2's right pin)
        self.assertTrue(w.touches(cr2_right), w.points)
        self.assertEqual(BC.stretched_clear_of_pins(self.p, self.p.undo_stack[-1]), 0)

    def test_reshaped_wire_still_seen(self):
        # (the same wire turned half a turn about another point than CR1 was, so that it
        # lies across CR2's right pin: no turn carries both, so the check looks at it and
        # sees it through that pin)
        import types
        from tests import battery_checks as BC
        w = self.s.entities[self.w]
        old = w.to_dict()
        new = w.rotated(((self.left[0] + self.right[0] - 1.0) / 2, self.left[1]), 180.0)
        a = self.s.entities[self.a]
        a2 = a.rotated(self.left, 180.0)
        self.s._put(new)
        ed = types.SimpleNamespace(
            name="Rotate", ops=[["ent", self.s.id, self.w, old, new.to_dict()],
                                ["ent", self.s.id, self.a, a.to_dict(), a2.to_dict()]],
            pin_moves=[(self.s, M.pin_keys(a.pin_points()), M.pin_keys(a2.pin_points()))])
        try:
            self.assertRaises(AssertionError, BC.stretched_clear_of_pins, self.p, ed)
        finally:
            self.s._put(w)


if __name__ == "__main__":
    unittest.main()
