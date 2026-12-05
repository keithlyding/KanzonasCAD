"""A wire following a moved symbol's pin takes a square way that steps out beside both of its
ends when no one-corner way and no way round the symbols is clear, rather than the plain
stretch through other pins (the long battery, 0.33, seed 6743, step 373: an overload turned
half round far off, its T2 right over the L2 its wire came back to; every one-corner way
into L2 ran through T2, and the plain stretch ran through ten pins)."""
import unittest

from tests.util import APP, window

from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wires as W


class StretchOutBesideBothTest(unittest.TestCase):
    def test_clear_way_out_beside_both_ends(self):
        win, v = window()
        try:
            p, s = v.project, v.sheet()
            d = win.library.get("symbol", "Overload heaters 3-pole")
            with p.edit("parts") as ed:
                ol = ed.add(s, M.Insert("Overload heaters 3-pole", (60.0, 5.0), 90.0, 1.0,
                                        False, {"TAG": "OL1"}, d, 0.1)).id
            pins = dict(s.entities[ol].pin_points())
            l2, t2 = pins["L2"], pins["T2"]
            # (turned: T2 right over L2)
            self.assertAlmostEqual(l2[0], t2[0])
            self.assertGreater(t2[1], l2[1])
            a = (5.0, 45.25)
            with p.edit("wires") as ed:
                w = ed.add(s, M.Wire([a, (5.0, 44.75)])).id
                # (wire ends either side of the far end, on its line: no way in along it from
                # beside; and one on the line straight down from it)
                ed.add(s, M.Wire([(5.5, 45.25), (5.5, 46.0)]))
                ed.add(s, M.Wire([(4.5, 45.25), (4.5, 46.0)]))
                ed.add(s, M.Wire([(5.0, 30.0), (6.0, 30.0)]))
            old = s.entities[w]
            got = W.stretch_ends(s, p.settings, old, {-1: l2})
            pts = [tuple(q) for q in got.points]
            self.assertEqual((pts[0], pts[-1]), (a, tuple(l2)))
            self.assertEqual(W._met(s, pts, w) - W._met(s, old.points, w, inner=False),
                             set(), pts)
            self.assertTrue(all(abs(u[0] - q[0]) < 1e-9 or abs(u[1] - q[1]) < 1e-9
                                for u, q in zip(pts, pts[1:])), pts)
            for _n, q in pins.items():
                if G.dist(q, l2) > 1e-6:
                    self.assertFalse(any(G.dist_to_segment(q, u, r) <= 1e-6
                                         for u, r in zip(pts, pts[1:])), (_n, pts))
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
