"""A bus whose wire would pass a hair beside a pin, or another wire's end, without joining it
(the long battery, 0.32, seed 6372, step 1606: a bus carried up from a tap on a wire off the
grid ran 1/128" beside a terminal's pin, which looks joined and isn't). Such a click isn't
taken: nothing is drawn and the command line says why; the same bus clear of the pin is
drawn."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class BusNearMissTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        d = M.BlockDef("Term", "symbol", [M.Circle((0, 0), 0.05)],
                       pins=[{"name": "1", "pos": (0.0, 0.0)}])
        with self.p.edit("x") as ed:
            ed.block(d)
            # (a terminal's pin 1/128" right of x = 5, where the bus will run up)
            ed.add(self.s, M.Insert("Term", (5.0078125, 6.0), defn=self.p.blocks["Term"]))
            # (three wires to tap, the bus going up off them as in the battery's)
            for y in (1.0, 1.5, 2.0):
                ed.add(self.s, M.Wire([(3.0, y), (9.0, y)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bus(self, x):
        said = []
        self.v.messaged.connect(said.append)
        self.v.run(C.BusCmd)
        self.v.input_text("%g,2" % x)
        self.v.input_text("%g,8" % x)
        for _ in range(5):
            if self.v.cmd is None:
                break
            self.v.cmd.enter()
        for _ in range(5):
            if self.v.cmd is None:
                break
            self.v.cmd.cancel()
        return said

    def test_beside_a_pin_is_refused(self):
        said = self.bus(5.0)
        self.assertTrue(any(m.startswith("There a bus wire would pass pin 1") for m in said),
                        said)
        self.assertEqual(len(self.s.wires()), 3)          # (only the three tapped)

    def test_clear_of_the_pin_is_drawn(self):
        said = self.bus(6.0)
        self.assertFalse(any("would pass" in m for m in said), said)
        self.assertEqual(len(self.s.wires()), 6)

    def test_helper_names_the_nearest(self):
        got = C._bus_near_miss(self.s, [[(5.0, 4.0), (5.0, 8.0)]])
        self.assertEqual(got[0], "pin 1 of Term")
        self.assertAlmostEqual(got[1], 0.0078125)
        self.assertIsNone(C._bus_near_miss(self.s, [[(4.0, 4.0), (4.0, 8.0)]]))


class BusFromPickedPinsAtScaleTest(unittest.TestCase):
    """A symbol placed full size on a sheet of 1:20 has its pins 1/2" apart, nearer than 1/32"
    on paper there: a bus from two pins picked with one between them isn't a near miss of
    that one (the long battery, 0.32, seed 6372, Bus from picked pins)."""

    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        d = M.BlockDef("Column", "symbol", [M.Circle((0, 0), 0.05)],
                       pins=[{"name": n, "pos": (0.0, -0.5 * i)}
                             for i, n in enumerate(["S11", "S52", "S12"])])
        with self.p.edit("x") as ed:
            ed.sheet_meta(self.s, scale=1 / 20.0, scale_name="1:20")
            ed.block(d)
            ed.add(self.s, M.Insert("Column", (200.0, 200.0), defn=self.p.blocks["Column"]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_the_pin_between_isnt_a_near_miss(self):
        self.assertEqual(self.s.k(), 20.0)
        paths = [[(200.0, 200.0), (160.0, 200.0)], [(200.0, 199.0), (160.0, 199.0)]]
        self.assertIsNone(C._bus_near_miss(self.s, paths))

    def test_a_pin_off_by_a_hair_still_is(self):
        got = C._bus_near_miss(self.s, [[(200.01, 199.6), (200.01, 199.4)]])
        self.assertEqual(got[0], "pin S52 of Column")


class BusNearMissBySpacingTest(unittest.TestCase):
    """A drawing at full size on a sheet of 1:16: its bus wires 1/4" apart, under 1/32" on
    paper there. A wire's end 1/4" beside a bus wire isn't a near miss at that drawing's size
    (the long battery, 0.32, seed 6409: a bus landing on a symbol's pins refused); one a hair
    off still is."""

    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("x") as ed:
            ed.sheet_meta(self.s, scale=1 / 16.0, scale_name="1:16")
            ed.add(self.s, M.Wire([(100.0, 99.75), (100.0, 90.0)]))
            ed.add(self.s, M.Wire([(110.0, 99.99), (110.0, 90.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_a_quarter_inch_off_isnt_one_at_that_spacing(self):
        paths = [[(95.0, 100.0), (105.0, 100.0)], [(95.0, 100.25), (105.0, 100.25)]]
        self.assertEqual(self.s.k(), 16.0)
        self.assertIsNone(C._bus_near_miss(self.s, paths, 0.25))
        self.assertEqual(C._bus_near_miss(self.s, paths)[0], "a wire's end")

    def test_a_hair_off_still_is(self):
        paths = [[(105.0, 100.0), (115.0, 100.0)], [(105.0, 100.25), (115.0, 100.25)]]
        got = C._bus_near_miss(self.s, paths, 0.25)
        self.assertEqual(got[0], "a wire's end")
        self.assertAlmostEqual(got[1], 0.01)


if __name__ == "__main__":
    unittest.main()
