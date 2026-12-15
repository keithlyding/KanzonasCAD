"""Scoot with everything attached keeps every pin that had a wire on one (the long battery,
0.38, seed 10809: a motor's branch carried an overload sitting on the middle of one of its
wires; its other pin sat on the middle of a wire leaving the branch, which then took a way
round where that pin had gone, and the pin was left with no wire). A pin on a stretched wire's
middle that moves with the branch is still on it; where no way keeps every pin, nothing
moves."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M

# (the branch as the battery left it: Sheet 646, at 1:4; x less 1440)
SYMBOLS = [
    ("Terminal (IEC)", (7.75, 4.5), "X903", None),
    ("Terminal (IEC)", (8.25, 4.5), "X903", None),
    ("Motor 3-phase (IEC)", (8.25, 5.75), "M1", "m1"),
    ("Contactor coil (IEC)", (10.5, 2.0), "Q1", "q1"),
    ("Overload contact NC (IEC)", (10.5, 3.0), "F7", None),
    ("Disconnector 3-pole (IEC)", (8.25, 0.5), "Q2", "q2"),
    ("Fuses 3-pole (IEC)", (8.25, 1.5), "F9", "f9"),
    ("Contactor main contacts 3-pole (IEC)", (8.25, 2.5), "Q1", None),
    ("Thermal overload 3-pole (IEC)", (8.25, 3.5), "F7", "f7"),
    ("Thermal overload 3-pole (IEC)", (8.5, 3.5), "F8", "f8"),
    ("Thermal overload 3-pole (IEC)", (8.25, 4.25), "F5", "f5"),
    ("Thermal overload 3-pole (IEC)", (8.5, 4.25), "F6", "f6"),
]
WIRES = [
    [(8.25, 3.75), (7.75, 4.25)], [(8.25, 3.75), (8.25, 4.46875)],
    [(7.75, 4.25), (7.75, 4.46875)], [(7.75, 4.53125), (7.75, 5.5)],
    [(8.25, 4.53125), (8.25, 5.5)], [(10.5, 0.5), (10.5, 1.75)], [(10.5, 2.25), (10.5, 2.75)],
    [(11.0, 3.25), (11.0, 4.0)], [(7.75, 0.75), (7.75, 1.25)], [(8.75, 0.75), (8.75, 1.25)],
    [(7.75, 1.75), (7.75, 2.25)], [(8.25, 1.25), (8.25, 1.75)], [(8.75, 1.75), (8.75, 2.25)],
    [(8.75, 2.75), (8.75, 3.25)], [(7.75, 3.75), (7.75, 4.25)],
    [(8.75, 4.0), (8.75, 4.125), (9.25, 4.125), (9.25, 4.5)],
]


class ScootStackedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def build(self, leave_out=()):
        lib = self.win.library
        with self.p.edit("branch") as ed:
            for name in {n for n, _q, _t, _d in SYMBOLS}:
                ed.block(lib.get("symbol", name))
            for name, q, tag, dev in SYMBOLS:
                if tag in leave_out:
                    continue
                attrs = {"TAG": tag}
                if dev:
                    attrs["DEV"] = dev
                ed.add(self.s, M.Insert(name, q, 90.0, 1.0, False, attrs, self.p.blocks[name],
                                        0.1))
            for pts in WIRES:
                ed.add(self.s, M.Wire(pts))

    def wired(self):
        return {q for e in self.s.inserts() for _n, q in e.pin_points()
                if any(w.touches(q) for w in self.s.wires())}

    def scoot(self, d):
        motor = next(e for e in self.s.inserts() if e.attrs.get("TAG") == "M1")
        before = self.wired()
        self.v.set_selection({motor.id})
        self.v.run(C.ScootCmd)
        self.v.input_text("%.12g,%.12g" % motor.pos)
        self.v.input_text("%.12g,%.12g" % (motor.pos[0] + d[0], motor.pos[1] + d[1]))
        after = self.wired()
        gone = [q for q in before if q not in after and
                (round(q[0] + d[0], 9), round(q[1] + d[1], 9)) not in
                {(round(r[0], 9), round(r[1], 9)) for r in after}]
        moved = self.s.entities[motor.id].pos != motor.pos
        return gone, moved

    def test_a_pin_carried_along_a_stretched_wire_stays_on_it(self):
        """(F5 moves with the wire its L2 sits on; its L1 on the middle of a wire leaving the
        branch stays on that wire, the way it takes keeping it)"""
        self.build(leave_out=("F6", "F8"))
        gone, moved = self.scoot((0.5, 0.0))
        self.assertTrue(moved)
        self.assertEqual(gone, [])

    def test_where_no_way_keeps_every_pin_nothing_moves(self):
        self.build()
        n = len(self.p.undo_stack)
        gone, moved = self.scoot((0.5, 0.0))
        self.assertEqual(gone, [])
        self.assertFalse(moved)
        self.assertEqual(len(self.p.undo_stack), n)


if __name__ == "__main__":
    unittest.main()
