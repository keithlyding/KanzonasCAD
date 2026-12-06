"""Bus wires leave a pin that already has a wire on a 45-degree lead, as a single wire does
(the owner, 0.18.5: drops tapped off a disconnect's line side with Bus came straight off the
pins though "A second wire on a pin leaves it on a 45-degree lead" was on)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class BusLeadTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        ds = self.win.library.get("symbol", "Disconnect 3-pole")
        with self.p.edit("x") as ed:
            ed.block(ds)
            ins = ed.add(self.s, M.Insert(ds.name, (10.0, 8.0), defn=self.p.blocks[ds.name]))
        self.line = [q for _n, q in self.s.entities[ins.id].pin_points()][:3]
        with self.p.edit("in") as ed:
            for q in self.line:
                ed.add(self.s, M.Wire([(2.0, q[1]), q]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bus(self):
        before = set(self.s.entities)
        a = self.line[0]
        self.v.run(C.BusCmd)
        type_in(self.v, "%r,%r" % a, "%r,%r" % (a[0] - 3, a[1]), "%r,%r" % (a[0] - 3, 3.0))
        if self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.s.entities.items() if i not in before]

    def test_leads_with_the_setting_on(self):
        with self.p.edit("on") as ed:
            ed.project_settings({"wire_lead": True})
        new = self.bus()
        self.assertEqual(len(new), 3)
        for w in new:
            a, b = w.points[0], w.points[1]
            self.assertIn(tuple(a), [tuple(q) for q in self.line])      # (on its pin)
            dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
            self.assertAlmostEqual(dx, dy, places=9)                    # (45 degrees)
            self.assertGreater(dx, 0.0)
        # (the leads side by side, not crossing: each runs beside its own incoming wire)
        ys = sorted(w.points[1][1] for w in new)
        self.assertEqual(len(set(round(y, 6) for y in ys)), 3)

    def test_straight_with_it_off(self):
        new = self.bus()
        for w in new:
            a, b = w.points[0], w.points[1]
            self.assertTrue(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9)


class OneLegTest(unittest.TestCase):
    """A bus of one leg, from a symbol's pins straight onto another's whose pins already have
    wires coming the same way: no lead (the corner it would move over is the bus's start, taken
    off its pin: the sweep, 0.33, seed 6909, two of its wires made one, so it said it would land
    there and then refused). It runs over those wires, so it doesn't land, and says why."""
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        ds = self.win.library.get("symbol", "Disconnect 3-pole")
        with self.p.edit("x") as ed:
            ed.block(ds)
            ed.project_settings({"wire_lead": True})
            a = ed.add(self.s, M.Insert(ds.name, (4.0, 8.0), defn=self.p.blocks[ds.name]))
            b = ed.add(self.s, M.Insert(ds.name, (10.0, 8.0), defn=self.p.blocks[ds.name]))
        pins = lambda e: dict(self.s.entities[e.id].pin_points())
        self.load = [pins(a)[n] for n in ("T1", "T2", "T3")]
        self.line = [pins(b)[n] for n in ("L1", "L2", "L3")]
        with self.p.edit("in") as ed:
            for q in self.line:
                ed.add(self.s, M.Wire([(q[0] - 0.5, q[1]), q]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_says_it_lands_only_where_it_does(self):
        before = set(self.s.entities)
        cmd = self.v.run(C.BusCmd)
        type_in(self.v, "%r,%r" % self.load[1])
        landing = cmd._landing(self.s, self.line[1])
        why = cmd._why_not_landed(self.s, self.line[1])
        type_in(self.v, "%r,%r" % self.line[1])
        new = [e for i, e in self.s.entities.items() if i not in before]
        if landing is not None:
            self.assertIsNone(self.v.cmd, "it said it would land there, and didn't")
            for w in new:
                self.assertIn(tuple(w.points[0]), [tuple(q) for q in self.load])
        else:
            self.assertTrue(why)
            self.assertEqual(new, [])
        # (its paths, as it would draw them, start on its pins, each wire apart)
        paths = cmd._paths([self.load[0], (self.line[0][0], self.load[0][1])])
        self.assertEqual(sorted(tuple(q[0]) for q in paths), sorted(map(tuple, self.load)))
        self.assertEqual(len({q[-1] for q in paths}), 3)

if __name__ == "__main__":
    unittest.main()
