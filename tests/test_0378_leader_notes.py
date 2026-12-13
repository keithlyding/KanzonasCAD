"""Leaders with more arrows, notes wrapped and justified, and the dashed polygon's middle grips
(the owner, Dec 13 2026: "I need to be able to add additional leaders, and I need to be able to
wrap and justify the text. I would also like a middle grabber on the dashed polygon, instead of
just corners"; asked: Add leader as a command and on the right-click menu, a width the words
wrap to plus Left / Center / Right, and the middle grip moving its side)."""
import unittest

from tests.util import APP, window, type_in  # noqa: F401

from kanzonascad import commands as C
from kanzonascad import model as M


def texts(e):
    return [t for t in e.parts() if isinstance(t, M.Text)]


class LeaderArmsTest(unittest.TestCase):
    def test_an_added_arrow_runs_to_the_note(self):
        ld = M.Leader([(0, 0), (1, 1), (2, 1)], "NOTE", height=0.1)
        two = ld.with_arm((0, 2))
        self.assertEqual(two.extra, [[(0.0, 2.0)]])
        polys = [e for e in two.parts() if isinstance(e, M.Polyline)]
        self.assertEqual([tuple(q) for q in polys[1].points], [(0.0, 2.0), (2.0, 1.0)])
        heads = [e for e in two.parts() if isinstance(e, M.Hatch)]
        self.assertEqual(len(heads), 2)
        self.assertEqual(tuple(heads[1].loops[0][0]), (0.0, 2.0))     # (its tip where clicked)
        self.assertIn(("end", (0.0, 2.0)), two.snap_points())
        # (its note where it was: one note, two arrows)
        self.assertEqual([(t.text, t.pos) for t in texts(two)],
                         [(t.text, t.pos) for t in texts(ld)])

    def test_kept_moved_gripped_and_taken_off(self):
        ld = M.Leader([(0, 0), (1, 1), (2, 1)], "NOTE", height=0.1).with_arm((0, 2))
        ld = ld.with_arm((0, -2))
        again = M.Entity.from_dict(ld.to_dict())
        self.assertEqual(again.to_dict(), ld.to_dict())
        moved = ld.moved(1, 1)
        self.assertEqual(moved.extra, [[(1.0, 3.0)], [(1.0, -1.0)]])
        g = ld.grips()
        self.assertEqual(g[3:5], [(0.0, 2.0), (0.0, -2.0)])
        self.assertEqual(ld.with_grip(4, (0.5, -3)).extra, [[(0.0, 2.0)], [(0.5, -3.0)]])
        self.assertEqual(ld.without_arm(0).extra, [[(0.0, -2.0)]])
        self.assertEqual(ld.arm_near((0.1, -1.9))[0], 1)
        mirrored = ld.mirrored((5, 0), (5, 1))
        self.assertEqual(mirrored.extra, [[(10.0, 2.0)], [(10.0, -2.0)]])


class LeaderWrapTest(unittest.TestCase):
    def test_words_wrap_at_its_width(self):
        ld = M.Leader([(0, 0), (1, 1)], "TERMINALS JUMPERED TOGETHER", height=0.1)
        self.assertEqual(len(texts(ld)), 1)
        w = M.text_width("TERMINALS JUMPERED", 0.1) + 0.01
        wrapped = ld.copy(width=w)
        self.assertEqual([t.text for t in texts(wrapped)], ["TERMINALS JUMPERED", "TOGETHER"])
        self.assertTrue(all(M.text_width(t.text, 0.1) <= w for t in texts(wrapped)))
        # (Enter still breaks a line where typed)
        self.assertEqual([t.text for t in texts(ld.copy(text="A\nB C", width=5))], ["A", "B C"])

    def test_justified_in_its_width(self):
        ld = M.Leader([(0, 0), (1, 1)], "AB\nABCDEF", height=0.1, width=2.0)
        near, far = ld.note_span()
        self.assertAlmostEqual(far - near, 2.0)
        self.assertEqual({(t.align, t.pos[0]) for t in texts(ld)}, {("left", near)})
        right = ld.copy(just="right")
        self.assertEqual({(t.align, t.pos[0]) for t in texts(right)}, {("right", far)})
        mid = ld.copy(just="center")
        self.assertEqual({(t.align, t.pos[0]) for t in texts(mid)},
                         {("center", (near + far) / 2)})
        # (no width: justified across its longest line)
        nw = ld.copy(width=0.0, just="right")
        self.assertAlmostEqual(nw.note_span()[1] - near, M.text_width("ABCDEF", 0.1))

    def test_a_note_to_the_left_and_one_as_before(self):
        left = M.Leader([(0, 0), (-1, 1)], "AB\nABCDEF", height=0.1)
        near, far = left.note_span()
        self.assertLess(far, near)
        self.assertEqual({(t.align, t.pos[0]) for t in texts(left)}, {("right", near)})
        self.assertEqual({t.align for t in texts(left.copy(just="left"))}, {"left"})
        self.assertEqual({t.pos[0] for t in texts(left.copy(just="left"))}, {far})
        # (an older leader, no width or justify, is drawn where it was: 0.3 of its height past
        # its landing, toward it)
        old = M.Leader([(0, 0), (1, 1)], "X", height=0.1)
        self.assertAlmostEqual(texts(old)[0].pos[0], 1.0 + 0.1 + 0.03)
        self.assertNotIn("width", old.to_dict())
        self.assertNotIn("just", old.to_dict())

    def test_the_width_grip_and_the_sheet_scale(self):
        ld = M.Leader([(0, 0), (1, 1)], "NOTE", height=0.1, width=1.0)
        g = ld.grips()
        near, far = ld.note_span()
        self.assertEqual(g[-1], (far, 1.0))
        self.assertAlmostEqual(ld.with_grip(len(g) - 1, (near + 2.5, 7)).width, 2.5)
        # (never inside out: a letter's height at least)
        self.assertAlmostEqual(ld.with_grip(len(g) - 1, (near - 5, 1)).width, 0.1)
        # (a balloon has no width grip)
        self.assertEqual(len(M.Leader([(0, 0), (1, 1)], "3", True, 0.1).grips()), 2)
        # (the sheet's scale doubled: its height and width with it, so it wraps where it did)
        big = M.paper_scaled(ld, 2.0)
        self.assertEqual((big.height, big.width), (0.2, 2.0))


class DashPolygonMiddleGripTest(unittest.TestCase):
    def poly(self):
        return M.DashPolygon([(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)], "NOTE",
                             attrs={"TAG": "CR1", "PARENT": "x"})

    def test_a_middle_grip_on_every_side(self):
        e = self.poly()
        g = e.grips()
        self.assertEqual(g[6:12], [(2.0, 0.0), (4.0, 1.0), (3.0, 2.0), (2.0, 3.0), (1.0, 4.0),
                                   (0.0, 2.0)])
        self.assertEqual(len(g), 6 + 6 + 2)                 # (then its note and its tag)

    def test_the_middle_grip_moves_its_side(self):
        e = self.poly()
        moved = e.with_grip(7, (5.5, 1.3))                  # (the right side, x = 4)
        self.assertEqual([tuple(q) for q in moved.points],
                         [(0.0, 0.0), (5.5, 0.0), (5.5, 2.0), (2.0, 2.0), (2.0, 4.0), (0.0, 4.0)])
        # (along the side: nothing moves)
        same = e.with_grip(6, (3.0, 0.0))
        self.assertEqual(same.points, e.points)
        # (its note and tag grips still drag its note and tag)
        n = len(e.points)
        self.assertEqual(tuple(e.with_grip(2 * n, (1, 1)).note_at), (1.0, 1.0))
        self.assertEqual(tuple(e.with_grip(2 * n + 1, (1, 5)).tag_at), (1.0, 5.0))
        self.assertEqual(tuple(e.with_grip(0, (-1, -1)).points[0]), (-1.0, -1.0))


class LeaderCommandsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.snap_on = self.v.polar_on = self.v.ortho_on = self.v.osnap_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("leader") as ed:
            self.ld = ed.add(self.s, M.Leader([(1, 1), (2, 2), (3, 2)], "NOTE", height=0.1))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def now(self):
        return self.s.entities[self.ld.id]

    def test_add_leader_picked_then_clicked(self):
        self.v.run(C.LeaderAddCmd)
        self.assertTrue(self.v.cmd.picking)
        self.v.cmd.pick((1.5, 1.5))
        type_in(self.v, "1,3", "0.5,2")
        self.assertEqual(self.now().extra, [[(1.0, 3.0)], [(0.5, 2.0)]])
        self.v.cmd.enter()
        self.p.undo()
        self.assertEqual(self.now().extra, [[(1.0, 3.0)]])          # (one step each)
        self.p.undo()
        self.assertEqual(self.now().extra, [])

    def test_add_leader_on_the_one_selected(self):
        self.v.set_selection({self.ld.id})
        self.v.run(C.LeaderAddCmd)
        self.assertFalse(self.v.cmd.picking)
        type_in(self.v, "1,3")
        self.assertEqual(self.now().extra, [[(1.0, 3.0)]])

    def test_width_grip_dragged(self):
        ld = self.now()
        g = ld.grips()
        near = ld.note_span()[0]
        self.v.set_selection({ld.id})
        self.v.run(C.GripCmd, ld, len(g) - 1)
        type_in(self.v, "%g,%g" % (near + 0.4, 2))
        got = self.now()
        self.assertAlmostEqual(got.width, 0.4)
        self.assertEqual((got.points, got.text), (ld.points, ld.text))
        self.p.undo()
        self.assertEqual(self.now().width, 0.0)

    def test_remove_leader(self):
        with self.p.edit("arm") as ed:
            ed.change(self.s, self.now().with_arm((1, 4)))
        self.v.run(C.LeaderRemoveCmd)
        self.v.cmd.pick((1.5, 1.5))                 # (its first arrow: it stays)
        self.assertEqual(self.now().extra, [[(1.0, 4.0)]])
        self.v.cmd.pick((2.0, 3.0))                 # (on the added arrow's line)
        self.assertEqual(self.now().extra, [])


if __name__ == "__main__":
    unittest.main()
