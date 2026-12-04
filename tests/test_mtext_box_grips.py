"""Multi-line text has handles on its box's sides (the owner, Dec 3 2026: "I need handles on
multi line text, so I can reshape and resize its box"): dragging one sets the width its lines
wrap to, the other side staying where it was, whatever its attach and turn."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M

TEXT = "THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG AND KEEPS RUNNING"


class MTextBoxGripsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def note(self, **kw):
        with self.p.edit("note") as ed:
            e = ed.add(self.s, M.MText((4, 8), TEXT, 0.125, **kw))
        return self.s.entities[e.id]

    def drag(self, e, i, to):
        self.v.set_selection({e.id})
        self.v.run(C.GripCmd, e, i)
        self.v.input_text("%.12g,%.12g" % to)
        return self.s.entities[e.id]

    def test_three_grips_where_placed_and_its_sides(self):
        e = self.note(width=3.0)
        g = e.grips()
        self.assertEqual(len(g), 3)
        self.assertEqual(g[0], e.pos)
        self.assertAlmostEqual(g[1][0], 4.0)
        self.assertAlmostEqual(g[2][0], 7.0)
        # (at the middle of its height, below the top left corner it is placed by)
        self.assertLess(g[1][1], 8.0)
        self.assertAlmostEqual(g[1][1], g[2][1])

    def test_right_side_narrows_it_and_it_wraps_more(self):
        e = self.note(width=4.0)
        lines = len(e.lines())
        got = self.drag(e, 2, (6.0, 3.0))
        self.assertAlmostEqual(got.width, 2.0)
        self.assertEqual(got.pos, e.pos)                    # (its left stays)
        self.assertGreater(len(got.lines()), lines)
        self.assertEqual(got.text, TEXT)
        self.p.undo()
        self.assertAlmostEqual(self.s.entities[e.id].width, 4.0)

    def test_left_side_of_a_right_attached_note(self):
        e = self.note(width=3.0, attach="TR")             # (pos is its top right corner)
        got = self.drag(e, 1, (-1.0, 8.0))
        self.assertAlmostEqual(got.width, 5.0)
        self.assertEqual(got.pos, e.pos)                    # (its right stays)
        self.assertAlmostEqual(got.grips()[1][0], -1.0)

    def test_centered_note_keeps_the_other_side(self):
        e = self.note(width=2.0, attach="MC")
        right = e.grips()[2]
        got = self.drag(e, 1, (1.0, 0.0))
        self.assertAlmostEqual(got.grips()[1][0], 1.0)
        self.assertAlmostEqual(got.grips()[2][0], right[0])
        self.assertAlmostEqual(got.pos[0], (1.0 + right[0]) / 2)

    def test_a_note_that_doesnt_wrap_takes_a_width(self):
        e = self.note()
        self.assertEqual(e.width, 0.0)
        self.assertAlmostEqual(e.grips()[2][0] - 4.0, M.text_width(TEXT, 0.125))
        got = self.drag(e, 2, (6.0, 8.0))
        self.assertAlmostEqual(got.width, 2.0)

    def test_turned_note_along_its_baseline(self):
        e = self.note(width=3.0, angle=90.0)
        got = self.drag(e, 2, (2.0, 10.0))                  # (5" past where it's placed)
        self.assertAlmostEqual(got.width, 2.0)
        self.assertLess(G.dist(got.pos, e.pos), 1e-9)

    def test_never_inside_out(self):
        e = self.note(width=3.0)
        got = self.drag(e, 2, (0.0, 8.0))                   # (past its left side)
        self.assertAlmostEqual(got.width, 0.125)            # (its height)
        self.assertEqual(got.pos, e.pos)


if __name__ == "__main__":
    unittest.main()
