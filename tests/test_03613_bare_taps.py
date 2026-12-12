"""A wire tapped off another with nothing to land on there (the owner, Dec 11 2026: "For wires
tapped off a bus, that should really only be for distribution blocks. Otherwise, it should
always be a terminal block or some sort of device. No one strips wires in the middle and twists
an end on wires anymore"); asked: both a terminal offered as the tap is drawn (Enter: yes) and
Check project listing the ones left."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import checks
from kanzonascad import commands as C
from kanzonascad import model as M


class BareTapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("bus") as ed:
            ed.add(self.s, M.Wire([(2, 8), (12, 8)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def listed(self):
        return [p.box for p in checks.run(self.p, only={"bare_taps"})]

    def terminals(self):
        return sorted((e.attrs.get("TAG"), e.attrs.get("TERM"), tuple(e.pos))
                      for e in self.s.inserts())

    def tap(self, x):
        """A wire drawn down from the bus at x; the command left asking (or done)."""
        self.v.run(C.WireCmd)
        type_in(self.v, "%g,8" % x, "%g,4" % x)
        if self.v.cmd is not None and self.v.cmd.tee is None and self.v.cmd.tapped is None:
            self.v.cmd.enter()

    def test_enter_puts_a_terminal_on_the_tap(self):
        self.tap(5)
        self.assertIn("a terminal on it?", self.v._prompt[0])
        self.assertEqual(len(self.listed()), 1)         # (listed while it is asked)
        self.assertEqual(checks.TITLES["bare_taps"],
                         "Wires tapped off another with no terminal or device there")
        self.v.enter()
        self.assertIsNone(self.v.cmd)
        got = self.terminals()
        self.assertEqual([(t, n) for t, n, _q in got], [("TB1", "1")])
        self.assertEqual(self.listed(), [])
        # (the next tap: the strip used last, its next number)
        self.tap(9)
        self.v.enter()
        self.assertEqual([(t, n) for t, n, _q in self.terminals()],
                         [("TB1", "1"), ("TB1", "2")])
        self.p.undo()                                   # (one step: the terminal)
        self.assertEqual([(t, n) for t, n, _q in self.terminals()], [("TB1", "1")])
        self.assertEqual(len(self.listed()), 1)

    def test_a_strip_typed(self):
        self.tap(5)
        type_in(self.v, "tb7")
        self.assertEqual([(t, n) for t, n, _q in self.terminals()], [("TB7", "1")])

    def test_n_leaves_it_listed_and_asks_its_number(self):
        self.tap(5)
        type_in(self.v, "N")
        self.assertEqual(self.terminals(), [])
        self.assertIn("Tapped off wire", self.v._prompt[0])
        self.v.enter()
        self.assertIsNone(self.v.cmd)
        boxes = self.listed()
        self.assertEqual(len(boxes), 1)
        x0, y0, x1, y1 = boxes[0]
        self.assertAlmostEqual((x0 + x1) / 2.0, 5.0)
        self.assertAlmostEqual((y0 + y1) / 2.0, 8.0)

    def test_not_asked_with_the_check_off(self):
        self.p.settings["checks_off"] = ["bare_taps"]
        self.tap(5)
        self.assertIn("Tapped off wire", self.v._prompt[0])
        self.v.enter()
        self.assertEqual(self.terminals(), [])
        self.assertEqual(self.listed(), [])


if __name__ == "__main__":
    unittest.main()
