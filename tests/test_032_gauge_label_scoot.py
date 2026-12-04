"""Scoot slides a wire's gauge and color label along its own wire (the owner, 0.32: "I'd like
to be able to reposition the loop thingy that says what gauge the wires are and color...
normally they're stationary and I can't select them, but if I click scoot, then I can")."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirelayers
from kanzonascad import wirenums


class GaugeLabelScootTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p, ["480 V"])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def middle(self, t):
        b = t.bbox()
        return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)

    def scoot(self, at, to):
        self.v.run(C.ScootCmd)
        self.assertTrue(self.v.cmd.selecting())
        self.assertTrue(self.v.cmd.select_click(at))        # (the click on the label)
        type_in(self.v, "%g,%g" % to)
        self.assertIsNone(self.v.cmd)

    def test_a_lone_wires_label_slides_along_it_and_back(self):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 1.0), (2.0, 9.0)], layer="480V BLK"))
        t0 = wirenums.gauge_labels(self.p, self.s)[0]
        n = len(self.s.entities)
        self.scoot(self.middle(t0), (2.3, 7.5))
        t1 = wirenums.gauge_labels(self.p, self.s)[0]
        self.assertEqual(t1.text, t0.text)
        # (upright: still beside the wire, now level with where it was put)
        self.assertAlmostEqual(self.middle(t1)[1], 7.5, places=6)
        self.assertAlmostEqual(t1.pos[0], t0.pos[0], places=6)
        self.assertEqual(self.s.entities[w.id].gauge_at, [6.5])
        self.assertEqual(len(self.s.entities), n)           # (nothing added: the wire keeps it)
        # (it stays put: kept in the file)
        path = os.path.join(tempfile.mkdtemp(), "g.kzcad")
        self.p.save(path)
        q = M.Project.load(path)
        self.assertEqual([x.gauge_at for x in q.sheets[0].wires()], [[6.5]])
        self.v.undo()
        self.assertEqual(wirenums.gauge_labels(self.p, self.s)[0].pos, t0.pos)
        self.p.redo()
        # (R: back where the program puts it)
        self.v.run(C.ScootCmd)
        type_in(self.v, "R")
        self.assertIsNone(self.v.cmd)
        self.assertEqual(wirenums.gauge_labels(self.p, self.s)[0].pos, t0.pos)

    def test_a_click_away_from_a_label_still_scoots_a_run(self):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 1.0), (2.0, 9.0)], layer="480V BLK"))
        self.v.run(C.ScootCmd)
        self.assertFalse(self.v.cmd.select_click((2.0, 2.0)))   # (selects, as before)
        self.v.set_selection({w.id})
        self.v.cmd.enter()
        self.v.cmd.pick((2.0, 2.0))
        self.assertIsNone(getattr(self.v.cmd, "gauge", None))
        self.assertEqual(self.v.cmd.run[0].id, w.id)
        self.v.cancel()

    def test_the_oval_of_a_group_slides_along_it(self):
        with self.p.edit("w") as ed:
            ws = [ed.add(self.s, M.Wire([(x, 1.0), (x, 9.0)], layer="480V BLK"))
                  for x in (2.0, 2.25, 2.5)]
        marks = wirenums.gauge_marks(self.p, self.s)
        self.assertEqual(len(marks), 1)
        (cx, cy), *_r = marks[0]
        self.scoot((cx, cy), (2.25, 3.0))
        (cx2, cy2), *_r = wirenums.gauge_marks(self.p, self.s)[0]
        self.assertAlmostEqual(cx2, cx, places=6)
        self.assertAlmostEqual(cy2, 3.0, places=6)
        # (each wire of the group holds it, at the same height)
        self.assertEqual({tuple(self.s.entities[w.id].gauge_at) for w in ws}, {(2.0,)})

    def test_an_oval_stays_where_its_wires_run_side_by_side(self):
        # (battery seed 631: a click past where one run turns away put that run's label on its
        # own, nearest spot, and the oval split in two)
        with self.p.edit("w") as ed:
            a = ed.add(self.s, M.Wire([(2.0, 1.0), (2.0, 9.0)], layer="480V BLK"))
            b = ed.add(self.s, M.Wire([(2.25, 1.0), (2.25, 6.0), (6.0, 6.0)], layer="480V BLK"))
        (cx, cy), *_r = wirenums.gauge_marks(self.p, self.s)[0]
        self.v.run(C.ScootCmd)
        self.assertTrue(self.v.cmd.select_click((cx, cy)))
        type_in(self.v, "2,8")                          # (only a goes up there)
        self.assertIsNotNone(self.v.cmd)                # (still asking for the spot)
        self.assertEqual([self.s.entities[w.id].gauge_at for w in (a, b)], [[], []])
        self.assertEqual(len(wirenums.gauge_marks(self.p, self.s)), 1)
        type_in(self.v, "2,3")
        self.assertIsNone(self.v.cmd)
        self.assertEqual([self.s.entities[w.id].gauge_at for w in (a, b)], [[2.0], [2.0]])
        marks = wirenums.gauge_marks(self.p, self.s)
        self.assertEqual(len(marks), 1)
        self.assertAlmostEqual(marks[0][0][1], 3.0, places=6)

    def test_a_cut_wire_keeps_its_label_on_its_piece(self):
        from kanzonascad import wires
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 1.0), (2.0, 9.0)], layer="480V BLK",
                                      gauge_at=[6.5]))
        keep = wires._cut_keeps(w, 4.0, 8.0)
        self.assertEqual(keep["gauge_at"], [2.5])
        self.assertEqual(wires._cut_keeps(w, 0.0, 4.0)["gauge_at"], [])

    def test_no_label_left_to_scoot_once_the_labels_are_gone(self):
        # (battery seed 32002: the labels turned off, or their wires erased, the ovals and the
        # runs Scoot picks by were still the old ones, so Scoot slid a label not drawn)
        with self.p.edit("w") as ed:
            ed.add(self.s, M.Wire([(2.0, 1.0), (2.0, 9.0)], layer="480V BLK"))
            ed.add(self.s, M.Wire([(3.0, 1.0), (3.0, 9.0)], layer="480V BLK"))
            ed.add(self.s, M.Wire([(3.1, 1.0), (3.1, 9.0)], layer="480V BLK"))
        self.assertTrue(wirenums.gauge_owners(self.p, self.s))
        self.assertTrue(wirenums.gauge_marks(self.p, self.s))
        with self.p.edit("off") as ed:
            ed.project_settings({"wire_gauge_shown": False})
        self.assertEqual(wirenums.gauge_labels(self.p, self.s), [])
        self.assertEqual(wirenums.gauge_owners(self.p, self.s), [])
        self.assertEqual(wirenums.gauge_marks(self.p, self.s), [])
        self.p.undo()
        self.assertTrue(wirenums.gauge_owners(self.p, self.s))
        with self.p.edit("erase") as ed:
            for x in list(self.s.wires()):
                ed.remove(self.s, x.id)
        self.assertEqual(wirenums.gauge_owners(self.p, self.s), [])
        self.assertEqual(wirenums.gauge_marks(self.p, self.s), [])

    def test_two_runs_lying_over_each_other_keep_one_label_each(self):
        # (the long battery, 0.32.3, seed 32306, step 2181: two runs of one gauge, other
        # colors, whose longest pieces lie exactly over each other share a label; the label named one of them twice and the
        # other not at all, so after Scoot the label was nowhere to be found by its runs)
        with self.p.edit("w") as ed:
            a = ed.add(self.s, M.Wire([(0.5, 5.0), (1.0, 5.0), (1.0, 2.0), (8.0, 2.0),
                                       (8.0, 5.0)], layer="480V BLK"))
            b = ed.add(self.s, M.Wire([(0.5, 7.0), (1.0, 7.0), (1.0, 2.0), (8.0, 2.0),
                                       (8.0, 7.0)], layer="480V RED"))
        owners = [sorted(map(sorted, runs)) for _t, _m, runs in
                  wirenums.gauge_owners(self.p, self.s)]
        self.assertIn(sorted([[a.id], [b.id]]), owners)
        t0 = next(t for t, _m, runs in wirenums.gauge_owners(self.p, self.s)
                  if sorted(map(sorted, runs)) == sorted([[a.id], [b.id]]))
        self.scoot(self.middle(t0), (6.0, 2.0))
        owners = [sorted(map(sorted, runs)) for _t, _m, runs in
                  wirenums.gauge_owners(self.p, self.s)]
        self.assertIn(sorted([[a.id], [b.id]]), owners)

if __name__ == "__main__":
    unittest.main()
