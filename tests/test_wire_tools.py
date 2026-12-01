import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wires


class WireToolsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = False
        self.v.polar_on = self.v.ortho_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def add(self, *paths):
        with self.p.edit("wires") as ed:
            return [ed.add(self.s, M.Wire(list(pts))) for pts in paths]

    def paths(self):
        return sorted([tuple(map(tuple, w.points)) for w in self.s.wires()])

    def test_trim_wire_stops_at_the_nearest_wire_or_pin(self):
        # a rung from 1 to 11, crossed at 4 and 8 by wires up and down
        self.add([(1, 5), (11, 5)], [(4, 3), (4, 7)], [(8, 3), (8, 7)])
        self.v.run(C.TrimWireCmd)
        self.v.cmd.pick((6, 5))                         # the piece between the two crossings
        # (it only crossed them: its ends stop half a jump short, unjoined, the owner, 1 Dec
        # 2026: "A trimmed wire must not join a wire it only crossed")
        self.assertIn(((1.0, 5.0), (3.9375, 5.0)), self.paths())
        self.assertIn(((8.0625, 5.0), (11.0, 5.0)), self.paths())
        self.assertFalse(wires.junctions(self.s))
        self.v.cmd.pick((10, 5))                        # nothing beyond 8: to the end
        self.assertNotIn(((8.0625, 5.0), (11.0, 5.0)), self.paths())
        type_in(self.v, "U")                            # takes back the last one
        self.assertIn(((8.0625, 5.0), (11.0, 5.0)), self.paths())
        self.v.cmd.enter()
        self.p.undo()
        self.assertIn(((1.0, 5.0), (11.0, 5.0)), self.paths())

    def test_trim_wire_at_a_tee_stays_joined(self):
        # a wire ending on the rung at 4 (a tee): the rung's piece cut there still meets it
        self.add([(1, 5), (11, 5)], [(4, 5), (4, 8)], [(8, 3), (8, 7)])
        self.v.run(C.TrimWireCmd)
        self.v.cmd.pick((6, 5))
        # (still joined: the two wires meeting end to end there are made one)
        self.assertIn(((4.0, 8.0), (4.0, 5.0), (1.0, 5.0)), self.paths())
        self.assertIn(((8.0625, 5.0), (11.0, 5.0)), self.paths())

    def test_trim_stops_short_of_a_wire_it_only_crossed(self):
        # Trim (not Trim wire) the same way, and what it lights is what goes
        self.add([(1, 5), (11, 5)], [(4, 3), (4, 7)], [(8, 3), (8, 7)])
        rung = next(w for w in self.s.wires() if w.points[0] == (1.0, 5.0))
        self.v.run(C.TrimCmd)
        lit = self.v.cmd.hover_parts(rung, (6, 5))
        self.assertEqual([tuple(map(tuple, e.points)) for e in lit],
                         [((3.9375, 5.0), (8.0625, 5.0))])
        self.v.cmd.pick((6, 5))
        self.assertIn(((1.0, 5.0), (3.9375, 5.0)), self.paths())
        self.assertIn(((8.0625, 5.0), (11.0, 5.0)), self.paths())
        self.assertFalse(wires.junctions(self.s))

    def test_trim_wire_at_a_bend_touching_another_bend(self):
        # (battery seed 91201: two wires bent at the same point, touching there unjoined; the
        # piece cut at that bend ended on the other wire's bend and joined it)
        self.add([(1, 6), (3, 6), (3, 5), (0, 5)], [(4, 5), (3, 5), (3, 3), (0, 3)])
        self.v.run(C.TrimWireCmd)
        self.v.cmd.pick((3.5, 5))
        self.assertIn(((3.0, 4.9375), (3.0, 3.0), (0.0, 3.0)), self.paths())
        self.assertFalse(wires.junctions(self.s))

    def test_trim_wire_stop_short_scales_with_the_sheet(self):
        # on a 1:4 sheet half a jump is 1/16" on paper: 0.25 in drawing units
        self.s.scale = 0.25
        self.add([(0, 20), (40, 20)], [(16, 10), (16, 30)])
        self.v.run(C.TrimWireCmd)
        self.v.cmd.pick((30, 20))
        self.assertIn(((0.0, 20.0), (15.75, 20.0)), self.paths())

    def test_trim_wire_stops_at_a_pin_and_joins_what_is_left(self):
        coil = self.win.library.get("symbol", "Relay coil")
        self.add([(1, 5), (11, 5)])
        self.v.run(C.InsertCmd, coil, {"TAG": "CR1"})
        type_in(self.v, "6,5")                          # cuts the rung at its pins
        ins = max(self.s.inserts(), key=lambda e: e.id)
        pins = sorted(q for _n, q in ins.pin_points())
        # trimming right of the coil takes the piece from its pin to the wire's end
        self.v.run(C.TrimWireCmd)
        self.v.cmd.pick((10, 5))
        right = [w for w in self.s.wires() if w.points[0][0] > 6 or w.points[-1][0] > 6]
        self.assertEqual(right, [])                     # the whole right piece went (pin to end)
        self.v.cmd.enter()
        self.assertTrue(any(abs(w.points[-1][0] - pins[0][0]) < 1e-9 or
                            abs(w.points[0][0] - pins[0][0]) < 1e-9 for w in self.s.wires()))

    def test_delete_wire_takes_only_wires_and_joins(self):
        a, b, c = self.add([(1, 5), (5, 5)], [(5, 5), (9, 5)], [(5, 5), (5, 8)])
        with self.p.edit("line") as ed:
            ln = ed.add(self.s, M.Line((0, 0), (1, 1)))
        self.v.set_selection({c.id, ln.id})
        self.v.run(C.DeleteWireCmd)
        self.assertIn(ln.id, self.s.entities)           # the line stays
        self.assertNotIn(c.id, self.s.entities)
        # the two left meeting end to end at (5, 5) are one wire now
        self.assertEqual(self.paths(), [((1.0, 5.0), (9.0, 5.0))])
        self.p.undo()
        self.assertEqual(len(self.s.wires()), 3)

    def test_drawing_joins_and_skips_duplicates(self):
        self.add([(1, 5), (5, 5)])
        self.v.run(C.WireCmd)
        type_in(self.v, "5,5", "5,9")
        self.v.cmd.enter()
        self.assertEqual(self.paths(), [((1.0, 5.0), (5.0, 5.0), (5.0, 9.0))])
        self.v.run(C.WireCmd)
        type_in(self.v, "2,5", "4,5")                   # ends on the wire: drawn over it
        self.assertEqual(len(self.s.wires()), 1)
        # turned off: drawn as asked
        self.p.settings["wire_cleanup"] = False
        self.v.run(C.WireCmd)
        type_in(self.v, "5,9", "9,9")
        self.v.cmd.enter()
        self.assertEqual(len(self.s.wires()), 2)

    def test_clean_up_wires(self):
        self.add([(1, 1), (3, 1)], [(3, 1), (6, 1)],        # end to end: joined
                 [(1, 2), (2, 2), (4, 2)],                   # an in-line point: tidied
                 [(1, 3), (4, 3)], [(2, 3), (3, 3)],         # drawn over: removed
                 [(1, 4), (1, 4)],                           # no length: removed
                 [(1, 5), (2, 5)], [(2, 5), (3, 5)], [(2, 5), (2, 6)])   # 3 ends: kept
        self.v.run(C.CleanWiresCmd)
        got = self.paths()
        self.assertIn(((1.0, 1.0), (6.0, 1.0)), got)
        self.assertIn(((1.0, 2.0), (4.0, 2.0)), got)
        self.assertIn(((1.0, 3.0), (4.0, 3.0)), got)
        self.assertNotIn(((2.0, 3.0), (3.0, 3.0)), got)
        self.assertEqual(sum(1 for p in got if p[0][1] == 5 or p[-1][1] == 5), 3)
        self.assertFalse(any(p[0] == p[-1] for p in got))
        self.p.undo()
        self.assertEqual(len(self.s.wires()), 9)

    def test_cleanup_reports_loose_ends(self):
        self.add([(1, 1), (3, 1)])
        with self.p.edit("clean") as ed:
            got = wires.cleanup(ed, self.s)
        self.assertEqual(got["loose"], 2)

    def test_wire_moved_to_another_layer_stays_a_wire(self):
        (w,) = self.add([(1, 1), (3, 1)])
        self.p.ensure_layer("WIRES_BLUE")
        self.v.set_selection({w.id})
        self.win._fill_layers()
        i = self.win.layer_box.findText("WIRES_BLUE")
        self.assertGreaterEqual(i, 0)
        self.win._layer_picked(i)
        now = self.s.entities[w.id]
        self.assertIsInstance(now, M.Wire)
        self.assertEqual(now.layer, "WIRES_BLUE")



class JoinFoldTest(unittest.TestCase):
    def test_end_to_end_joins_but_never_folds_back(self):
        # (the battery, seed 306: a wire laid back along another from its end was joined to
        # it, one wire doubling back over itself)
        for back, joined in ((False, 1), (True, 0)):
            p = M.Project.new()
            s = p.sheets[0]
            with p.edit("a") as ed:
                ed.add(s, M.Wire([(3.0, 0.0), (0.0, 0.0), (0.0, -1.0)]))
            with p.edit("b") as ed:
                ed.add(s, M.Wire([(3.0, 0.0), (2.0, 0.0) if back else (5.0, 0.0)]))
                self.assertEqual(wires.join_at(ed, s, [(3.0, 0.0)]), joined)
            got = sorted(w.points for w in s.wires())
            if back:
                self.assertEqual(got, [[(3.0, 0.0), (0.0, 0.0), (0.0, -1.0)],
                                       [(3.0, 0.0), (2.0, 0.0)]])
            else:
                self.assertEqual(got, [[(0.0, -1.0), (0.0, 0.0), (5.0, 0.0)]])
            for w in s.wires():                         # (no wire runs back over itself)
                for q0, q1, q2 in zip(w.points, w.points[1:], w.points[2:]):
                    d1 = (q1[0] - q0[0], q1[1] - q0[1])
                    d2 = (q2[0] - q1[0], q2[1] - q1[1])
                    self.assertFalse(d1[0] * d2[1] == d1[1] * d2[0] and
                                     d1[0] * d2[0] + d1[1] * d2[1] < 0, w.points)


if __name__ == "__main__":
    unittest.main()
