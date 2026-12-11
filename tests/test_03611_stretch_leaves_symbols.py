"""Stretch moves a symbol only when its crossing window takes all of it (the owner, Dec 11
2026, a photo of 2011's end stretched down past a column of contacts, CR1601 coming along: "I'm
trying to stretch these two wires and it's moving cr1601 with it". The window over the wires'
ends reached the contact's middle, its insertion point, and AutoCAD's rule moved a symbol so)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class StretchLeavesSymbolsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Contact NO"), {})
        type_in(self.v, "10,10")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        self.ins = next(iter(self.s.inserts()))
        # (a wire coming down beside the contact, ending level with it, clear of its pins)
        bb = self.ins.bbox()
        self.x = bb[2] + 1.0
        with self.p.edit("wire") as ed:
            self.w = ed.add(self.s, M.Wire([(self.x, 20.0), (self.x, 10.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def stretch(self, box):
        self.v.run(C.StretchCmd)
        type_in(self.v, "%r,%r" % box[:2], "%r,%r" % box[2:], "0,0", "0,-5")
        self.assertIsNone(self.v.cmd)

    def test_its_middle_in_the_window_leaves_it(self):
        pos = self.ins.pos
        bb = self.ins.bbox()
        # (from the contact's middle to past the wire's end: part of the contact, not all)
        self.assertLess(bb[0], pos[0])
        self.stretch((pos[0], 9.0, self.x + 0.5, 11.0))
        self.assertEqual(tuple(self.s.entities[self.ins.id].pos), tuple(pos))
        self.assertEqual(tuple(self.s.entities[self.w.id].points[-1]), (self.x, 5.0))

    def test_all_of_it_in_the_window_moves_it(self):
        pos = self.ins.pos
        bb = self.ins.bbox()
        self.stretch((bb[0] - 0.5, bb[1] - 0.5, self.x + 0.5, max(bb[3], 11.0) + 0.1))
        self.assertEqual(tuple(self.s.entities[self.ins.id].pos), (pos[0], pos[1] - 5.0))


if __name__ == "__main__":
    unittest.main()
