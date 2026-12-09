"""A wire copied or pasted across a symbol's pin is refused, as the Wire command refuses to
draw one there: it would wire the pin to it on the way (the battery, seed 8421: a motor lead
copied half an inch over, across a terminal's pin, lay along the wire on the terminal's
other side and was numbered a tap of it)."""
import unittest

from PySide6.QtCore import Qt

from tests.test_app import drag
from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class CopyAcrossPinTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        td = self.win.library.get("symbol", "Terminal")
        with self.p.edit("parts") as ed:
            self.tb = ed.add(self.s, M.Insert("Terminal", (5.0, 8.0), 0.0, 1.0, False,
                                              {"TAG": "TB1"}, td, 0.1))
            self.w = ed.add(self.s, M.Wire([(1.0, 5.0), (3.0, 5.0)]))
        self.pins = [q for _n, q in self.tb.pin_points()]
        self.said = []
        self.v.message = lambda text: self.said.append(text)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def through(self):
        """The wires that run through one of the terminal's pins (not ending there)."""
        return [w for w in self.s.wires() for q in self.pins
                if w.distance(q) < 1e-6 and all(abs(q[0] - e[0]) + abs(q[1] - e[1]) > 1e-6
                                                for e in (w.points[0], w.points[-1]))]

    def test_copied_across_a_pin(self):
        y = self.pins[0][1]
        self.v.set_selection({self.w.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "1,5", "4,%g" % y)             # (from 4 to 6, across both pins)
        self.assertEqual(self.through(), [])
        self.assertEqual(len(self.s.wires()), 1)
        self.assertTrue(any("would pass through pin" in t and "TB1" in t for t in self.said),
                        self.said)
        self.assertIsNotNone(self.v.cmd)                # (still copying: another point)
        type_in(self.v, "4,2", "")                      # (well clear of it: copied)
        self.assertEqual(len(self.s.wires()), 2)
        self.p.undo()
        self.assertEqual(len(self.s.wires()), 1)

    def test_copied_onto_a_pin(self):
        # (an end on the pin lands there: copied)
        q = self.pins[0]
        self.v.set_selection({self.w.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "3,5", "%r,%r" % (q[0], q[1]), "")
        self.assertEqual(len(self.s.wires()), 2)
        self.assertEqual(self.through(), [])

    def test_pasted_across_a_pin(self):
        y = self.pins[0][1]
        self.v.set_selection({self.w.id})
        self.win.copy_clip()
        self.win.paste()
        base = self.v.cmd.base_pt
        # (the wire's own start at x=4: from 4 to 6, across both pins)
        type_in(self.v, "%r,%r" % (base[0] + 3.0, base[1] + y - 5.0))
        self.assertEqual(self.through(), [])
        self.assertEqual(len(self.s.wires()), 1)
        self.assertTrue(any("would pass through pin" in t for t in self.said), self.said)
        self.assertIsNotNone(self.v.cmd)                # (still pasting: another point)

    def test_ctrl_dragged_across_a_pin(self):
        y = self.pins[0][1]
        self.v.set_selection({self.w.id})
        # (pressed a third of the way along: its middle is a grip)
        drag(self.v, [(1.5, 5.0), (3.0, 6.5), (4.5, y)], mods=Qt.ControlModifier)
        self.assertEqual(self.through(), [])
        self.assertEqual(len(self.s.wires()), 1)
        self.assertTrue(any("would pass through pin" in t for t in self.said), self.said)
        drag(self.v, [(1.5, 5.0), (3.0, 4.0), (4.5, 2.0)], mods=Qt.ControlModifier)
        self.assertEqual(len(self.s.wires()), 2)          # (clear of it: copied)

    def test_dragged_across_a_pin(self):
        # (a plain drag, no Ctrl, refuses it as Move does: the owner, Dec 9 2026)
        y = self.pins[0][1]
        self.v.set_selection({self.w.id})
        steps = len(self.p.undo_stack)
        drag(self.v, [(1.5, 5.0), (3.0, 6.5), (4.5, y)])
        self.assertEqual(self.through(), [])
        self.assertEqual(self.s.entities[self.w.id].points, self.w.points)
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertTrue(any("Moved there" in t and "would pass through pin" in t
                            for t in self.said), self.said)
        drag(self.v, [(1.5, 5.0), (3.0, 4.0), (4.5, 2.0)])
        start = self.s.entities[self.w.id].points[0]                      # (clear: moved)
        self.assertAlmostEqual(start[0], 4.0)
        self.assertAlmostEqual(start[1], 2.0)
        self.assertEqual(len(self.s.wires()), 1)


if __name__ == "__main__":
    unittest.main()
