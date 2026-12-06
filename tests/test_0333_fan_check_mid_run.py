"""The battery's Fan in/out check (tests/battery.fan_lines) finds where the outermost line
reaches the line they all come together on also in the middle of a run (the short battery,
seed 699, step 458): with the cable's point off to one side exactly on the 45-degree line from
there, in at 45 degrees onto that line and on at 45 degrees into the point are one straight
run (fans._tidy), with no corner where they meet."""
import unittest

from kanzonascad import fans
from kanzonascad import model as M
from tests import battery


class FanCheckMidRunTest(unittest.TestCase):
    def lines(self, ms, q, u):
        paths = fans.routes(list(ms.values()), q, 1.0, u)
        return [M.Polyline(p) for p in paths]

    def test_seed_699(self):
        y = -0.45
        ms = {"1": (250.6, y), "2": (251.35, y), "4": (250.85, y), "5": (251.1, y)}
        q, u = (253.32811642, -3.42197188696), (0.0, -1.0)
        new = self.lines(ms, q, u)
        # (the one farthest out has no corner on the line they meet on: x = 251.35)
        far = [e for e in new if abs(e.points[0][0] - 250.6) < 1e-9][0]
        self.assertFalse(any(abs(p[0] - 251.35) < 1e-9 for p in far.points))
        self.assertEqual(battery.fan_lines(new, ms, q, u, 1.0), "routed")

    def test_lines_that_dont_meet_still_fail(self):
        y = -0.45
        ms = {"1": (250.6, y), "2": (251.35, y)}
        q, u = (253.32811642, -3.42197188696), (0.0, -1.0)
        new = self.lines(ms, q, u)
        # (marker 2's line moved half an inch over: it no longer meets marker 1's)
        two = [e for e in new if abs(e.points[0][0] - 251.35) < 1e-9][0]
        moved = M.Polyline([two.points[0]] + [(x + 0.5, y2) for x, y2 in two.points[1:-1]] +
                           [two.points[-1]])
        new = [e for e in new if e is not two] + [moved]
        with self.assertRaises(AssertionError):
            battery.fan_lines(new, ms, q, u, 1.0)


if __name__ == "__main__":
    unittest.main()
