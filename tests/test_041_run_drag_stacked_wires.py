"""A run dragged sideways among wires lying on top of each other gets one answer, whatever
order the sheet's index gives the wires in (the sweep, 0.41, seed 14801: a run carried
straight on by two overlapping wires, one leading on to a pin in the middle of a run; asked
first, the other took it along with a jog and the drag went through, so the same drawing was
moved or refused by the order)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wires


class StackedWiresTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        with self.p.edit("parts") as ed:
            # a terminal, its pin 1 at (10, 4)
            t = ed.add(self.s, M.Insert("Terminal (IEC)", (10.03125, 4.0), 0.0, 1.0, False, {},
                                        lib.get("symbol", "Terminal (IEC)"), 0.1))
        self.pin = dict(t.pin_points())["1"]
        self.assertEqual(self.pin, (10.0, 4.0))
        with self.p.edit("wires") as ed:
            self.w = ed.add(self.s, M.Wire([(10.0, 6.0), (10.0, 5.0)]))       # dragged
            ed.add(self.s, M.Wire([(10.0, 5.0), (10.0, 4.5)]))     # carries it on...
            ed.add(self.s, M.Wire([(10.0, 4.5), (10.0, 3.5)]))     # ...to the pin's run
            ed.add(self.s, M.Wire([(10.0, 5.0), (10.0, 4.0)]))     # over both, to the pin

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def drag(self, order):
        real = self.s.query

        def query(box):
            got = list(real(box))
            return got[::-1] if order else got
        self.s.query = query
        try:
            return wires.segment_drag(self.s, self.w, 0, (6.0, 5.5))
        finally:
            del self.s.query

    def test_the_same_answer_in_either_order(self):
        self.assertIsNone(self.drag(False))
        self.assertIsNone(self.drag(True))


if __name__ == "__main__":
    unittest.main()
