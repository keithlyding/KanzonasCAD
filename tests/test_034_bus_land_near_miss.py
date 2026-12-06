"""A bus whose landing would pass a wire's end just short of joining it says it doesn't land
there, and why, as the click then refuses it (the sweep, 0.34, seed 8303: it said it landed,
then the click was refused for the near miss, and the bus went on)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class BusLandNearMissTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        with self.p.edit("parts") as ed:
            for pos in ((1.5, 2.75), (1.5, 8.75)):         # (the bus from one's top row of
                d = lib.get("symbol", "Starter 3-pole")     # pins up to the other's)
                ed.add(self.s, M.Insert("Starter 3-pole", pos, 270.0, 1.0, True, {}, d, 0.1))
            # (a wire's end 0.02" beside where the middle wire of the bus runs)
            ed.add(self.s, M.Wire([(1.52, 5.0), (1.75, 5.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_says_it_doesnt_land_when_the_click_is_refused(self):
        start, click = (1.0, 3.0), (1.0, 8.0)
        self.assertIsNotNone(C.pin_side(self.s, start))
        self.assertIsNotNone(C.pin_side(self.s, click))
        cmd = self.v.run(C.BusCmd)
        self.v.input_text("%r,%r" % start)
        self.assertIsNotNone(self.v.cmd)
        landing = cmd._landing(self.s, click)
        why = cmd._why_not_landed(self.s, click)
        self.v.input_text("%r,%r" % click)
        landed = self.v.cmd is None
        self.assertEqual(landing is not None, landed,
                         "it said it %s land, and it %s" % ("would" if landing else "wouldn't",
                                                           "did" if landed else "didn't"))
        if not landed:
            self.assertIn("without joining it", why or "")
            self.v.cancel()


if __name__ == "__main__":
    unittest.main()
