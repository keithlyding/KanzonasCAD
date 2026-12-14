"""Scoot slides a wire number along its own wire, as it does a gauge label (Benji, Dec 14
2026: "move the wire numbers along the wire"; the owner: "just make it so the current scoot
can also do the wire label"), and Wire number label clicked where the number already shows
moves it there rather than laying a second copy over it (Benji: numbers stacked on top of each
other)."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums


def middle(t):
    b = t.bbox()
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


class WireNumberScootTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("off") as ed:          # (one number a wire: not near both ends)
            ed.project_settings({"wire_label_ends": 0.0})
        self.said = []
        self.v.messaged.connect(self.said.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wire(self, *pts):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire(list(pts)))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s, self.s.entities[w.id], "5001")
        return self.s.entities[w.id]

    def numbers(self):
        return [t for t in wirenums.labels(self.p, self.s) if t.text == "5001"]

    def scoot(self, at, to):
        self.v.run(C.ScootCmd)
        self.assertTrue(self.v.cmd.selecting())
        self.assertTrue(self.v.cmd.select_click(at))        # (the click on the number)
        type_in(self.v, "%g,%g" % to)
        self.assertIsNone(self.v.cmd)

    def test_the_programs_number_slides_along_its_wire_and_back(self):
        w = self.wire((1.0, 5.0), (9.0, 5.0))
        [t0] = self.numbers()
        n = len(self.s.entities)
        self.scoot(middle(t0), (7.5, 5.2))
        [t1] = self.numbers()
        # (still over the wire, now where it was put along it)
        self.assertAlmostEqual(middle(t1)[0], 7.5, places=6)
        self.assertAlmostEqual(t1.pos[1], t0.pos[1], places=6)
        self.assertEqual(self.s.entities[w.id].num_at, [6.5])
        self.assertEqual(len(self.s.entities), n)           # (nothing added: the wire keeps it)
        # (kept in the file, and through a new number)
        path = os.path.join(tempfile.mkdtemp(), "n.kzcad")
        self.p.save(path)
        self.assertEqual([x.num_at for x in M.Project.load(path).sheets[0].wires()], [[6.5]])
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s, self.s.entities[w.id], "5002")
        self.assertEqual([middle(t)[0] for t in wirenums.labels(self.p, self.s)
                          if t.text == "5002"], [7.5])
        self.v.undo()
        self.v.undo()
        self.assertEqual(self.numbers()[0].pos, t0.pos)
        self.p.redo()
        # (R: back where the program puts it)
        self.v.run(C.ScootCmd)
        type_in(self.v, "R")
        self.assertIsNone(self.v.cmd)
        self.assertEqual(self.numbers()[0].pos, t0.pos)
        self.assertEqual(self.s.entities[w.id].num_at, [])

    def test_a_number_placed_by_hand_slides_where_it_is(self):
        w = self.wire((1.0, 5.0), (9.0, 5.0))
        with self.p.edit("l") as ed:
            ed.change(self.s, self.s.entities[w.id].copy(labels=[1.0]))
        placed = min(self.numbers(), key=lambda t: middle(t)[0])
        self.assertAlmostEqual(middle(placed)[0], 2.0, places=6)
        self.scoot(middle(placed), (3.0, 5.0))
        got = self.s.entities[w.id]
        self.assertEqual(got.labels, [2.0])
        self.assertEqual(got.num_at, [])                    # (the program's own left alone)
        self.assertEqual(len(self.numbers()), 2)

    def test_both_numbers_of_a_long_wire_kept_one_moved(self):
        with self.p.edit("on") as ed:
            ed.project_settings({"wire_label_ends": 2.0})
        w = self.wire((1.0, 5.0), (9.0, 5.0))
        ts = sorted(self.numbers(), key=lambda t: middle(t)[0])
        self.assertEqual(len(ts), 2)
        self.scoot(middle(ts[1]), (6.0, 5.0))
        after = sorted(middle(t)[0] for t in self.numbers())
        self.assertAlmostEqual(after[0], middle(ts[0])[0], places=6)
        self.assertAlmostEqual(after[1], 6.0, places=6)
        self.assertEqual(len(self.s.entities[w.id].num_at), 2)

    def test_a_click_away_from_a_number_still_scoots_a_run(self):
        w = self.wire((1.0, 5.0), (9.0, 5.0))
        self.v.run(C.ScootCmd)
        self.assertFalse(self.v.cmd.select_click((1.5, 3.0)))
        self.v.set_selection({w.id})
        self.v.cmd.enter()
        self.v.cmd.pick((1.5, 5.0))
        self.assertIsNone(getattr(self.v.cmd, "num_pick", None))
        self.assertEqual(self.v.cmd.run[0].id, w.id)
        self.v.cancel()

    def test_kept_through_cuts_joins_and_scaling(self):
        from kanzonascad import wires as W
        w = M.Wire([(1.0, 5.0), (9.0, 5.0)], num_at=[6.0])
        self.assertEqual(W._cut_keeps(w, 4.0, 8.0)["num_at"], [2.0])
        self.assertEqual(W._cut_keeps(w, 0.0, 4.0)["num_at"], [])
        b = M.Wire([(9.0, 5.0), (12.0, 5.0)], num_at=[1.0])
        self.assertEqual(W._joined_labels(w, False, b, False, attr="num_at"), [6.0, 9.0])
        self.assertEqual(w.moved(1.0, 2.0).num_at, [6.0])


class WireLabelNoStackTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("off") as ed:
            ed.project_settings({"wire_label_ends": 0.0})
        self.v.center, self.v.scale = (5.0, 5.0), 100.0
        self.said = []
        self.v.messaged.connect(self.said.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_clicking_the_same_spot_again_lays_no_second_copy(self):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(1.0, 5.0), (9.0, 5.0)], num="5001"))
        self.v.run(C.WireLabelCmd)
        for x in (2.0, 2.0, 2.02, 2.05):
            self.v.cmd.pick((x, 5.0))
        self.v.enter()
        self.assertEqual(self.s.entities[w.id].labels, [1.05])     # (one, moved)
        num = self.s.entities[w.id].num
        shown = [t for t in wirenums.labels(self.p, self.s) if t.text == num]
        self.assertEqual(len(shown), 2)                 # (the program's, and the one placed)

    def test_clicking_on_the_programs_number_adds_nothing(self):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(1.0, 5.0), (9.0, 5.0)], num="5001"))
        [t] = wirenums.labels(self.p, self.s)
        self.v.run(C.WireLabelCmd)
        self.v.cmd.pick((middle(t)[0], 5.0))
        self.v.enter()
        self.assertEqual(self.s.entities[w.id].labels, [])
        self.assertTrue(any("already shows there" in m for m in self.said), self.said)

    def test_away_from_it_a_label_is_still_added(self):
        with self.p.edit("w") as ed:
            w = ed.add(self.s, M.Wire([(1.0, 5.0), (9.0, 5.0)], num="5001"))
        self.v.run(C.WireLabelCmd)
        self.v.cmd.pick((2.0, 5.0))
        self.v.cmd.pick((8.0, 5.0))
        self.v.enter()
        self.assertEqual(self.s.entities[w.id].labels, [1.0, 7.0])


if __name__ == "__main__":
    unittest.main()
