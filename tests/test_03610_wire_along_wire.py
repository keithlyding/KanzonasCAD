"""The Wire command refuses a click that would lay the wire along one already there, and says
why (the battery, seed 9503, step 66: a wire started on another's last leg and clicked on
straight down it, past its end, the two drawn as one; Copy and Bus refused that already)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C


class WireAlongWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.s, self.p = v.sheet(), v.project
        self.msgs = []
        v.messaged.connect(self.msgs.append)
        v.run(C.WireCmd)
        type_in(v, "2,10")
        type_in(v, "9,10")
        type_in(v, "9,5.5")
        while v.cmd is not None:
            v.cmd.enter()
        self.first = self.s.wires()[0]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def test_a_click_along_another_wire_is_refused(self):
        v = self.v
        v.run(C.WireCmd)
        type_in(v, "9,6.75")                        # (on the first wire's last leg)
        type_in(v, "9,3")                           # (down along it, past its end)
        self.assertTrue(any("would lie on top of" in m for m in self.msgs), self.msgs)
        self.assertIsNotNone(v.cmd)                 # (still drawing, from its first point)
        type_in(v, "12.25,6.75")                    # (off to the side: taken)
        while v.cmd is not None:
            v.cmd.enter()
        ws = self.s.wires()
        self.assertEqual(len(ws), 2)
        new = [w for w in ws if w.id != self.first.id][0]
        self.assertEqual([tuple(q) for q in new.points], [(9.0, 6.75), (12.25, 6.75)])

    def test_the_other_corner_taken_when_it_keeps_off(self):
        v = self.v
        v.run(C.WireCmd)
        type_in(v, "9,6.75")
        type_in(v, "12,3")                          # (down first would run along it)
        while v.cmd is not None:
            v.cmd.enter()
        new = [w for w in self.s.wires() if w.id != self.first.id]
        self.assertEqual(len(new), 1)
        self.assertEqual([tuple(q) for q in new[0].points], [(9.0, 6.75), (12.0, 6.75),
                                                             (12.0, 3.0)])


if __name__ == "__main__":
    unittest.main()
