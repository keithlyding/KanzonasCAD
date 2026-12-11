"""A wire copied or pasted on top of another wire, along it for some length, is refused and
said, as one across a pin is (the owner, Dec 10 2026: "Refuse and say why"; the battery, seed
36901: a copied wire lay 15.5" along another, two wires drawn as one)."""
import unittest

from PySide6.QtCore import Qt

from tests.test_app import drag
from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class CopyAlongWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("wires") as ed:
            self.w = ed.add(self.s, M.Wire([(1.0, 5.0), (4.0, 5.0)]))
            self.other = ed.add(self.s, M.Wire([(5.0, 8.0), (12.0, 8.0)]))
        self.said = []
        self.v.message = lambda text: self.said.append(text)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_copied_along_a_wire(self):
        self.v.set_selection({self.w.id})
        self.v.run(C.CopyCmd)
        steps = len(self.p.undo_stack)
        type_in(self.v, "1,5", "6,8")                  # (from 6 to 9 on the wire at y=8)
        self.assertEqual(len(self.s.wires()), 2)
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertTrue(any("would lie on top of" in t for t in self.said), self.said)
        self.assertIsNotNone(self.v.cmd)               # (still copying: another point)
        type_in(self.v, "1,2", "")                     # (clear of it: copied)
        self.assertEqual(len(self.s.wires()), 3)

    def test_end_to_end_and_beside_are_copied(self):
        self.v.set_selection({self.w.id})
        self.v.run(C.CopyCmd)
        # (its start on the other wire's end, going on in line: joined end to end, not along)
        type_in(self.v, "1,5", "12,8")
        self.assertEqual(len(self.s.wires()), 3)
        # (parallel, a little above it: not along)
        type_in(self.v, "6,8.5")
        self.assertEqual(len(self.s.wires()), 4)
        self.assertFalse(any("would lie on top of" in t for t in self.said), self.said)

    def test_pasted_along_a_wire(self):
        self.v.set_selection({self.w.id})
        self.win.copy_clip()
        self.win.paste()
        base = self.v.cmd.base_pt
        type_in(self.v, "%r,%r" % (base[0] + 6.0 - 1.0, base[1] + 3.0))
        self.assertEqual(len(self.s.wires()), 2)
        self.assertTrue(any("Pasted there" in t and "would lie on top of" in t
                            for t in self.said), self.said)
        self.assertIsNotNone(self.v.cmd)

    def test_ctrl_dragged_along_a_wire(self):
        self.v.set_selection({self.w.id})
        drag(self.v, [(2.0, 5.0), (4.0, 6.5), (7.0, 8.0)], mods=Qt.ControlModifier)
        self.assertEqual(len(self.s.wires()), 2)
        self.assertTrue(any("would lie on top of" in t for t in self.said), self.said)


if __name__ == "__main__":
    unittest.main()
