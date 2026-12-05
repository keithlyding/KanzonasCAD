"""The battery's drawing-slop check (battery_checks.same_place) matches each snap point with
one close to it: a corner 7e-16 off square, made square by four quarter turns, was paired with
another point by sorting and called drifted (the long battery, seed 6882, step 233). It still
catches a point that really moved."""
import unittest

from kanzonascad import model as M
from tests import battery_checks as BC

PTS = [(79.625, 14.675), (79.625, 14.175), (0.575, 14.175), (0.5749999999999993, 67.375),
       (1.0749999999999993, 67.375)]


class SamePlaceTest(unittest.TestCase):
    def test_float_rounding_is_the_same_place(self):
        squared = list(PTS)
        squared[2] = (0.5749999999999993, 14.175)
        try:
            BC.same_place(M.Polyline(PTS), M.Polyline(squared), "turned")
        except AssertionError as why:
            self.fail("called drifted: %s" % why)

    def test_a_point_moved_is_caught(self):
        moved = list(PTS)
        moved[2] = (0.575001, 14.175)
        with self.assertRaises(AssertionError):
            BC.same_place(M.Polyline(PTS), M.Polyline(moved), "turned")

    def test_a_point_moved_onto_another_is_caught(self):
        # (the same box, one point doubled where another was: matched once each)
        doubled = [PTS[0], PTS[1], PTS[1], PTS[3], PTS[4]]
        with self.assertRaises(AssertionError):
            BC.same_place(M.Polyline(PTS), M.Polyline(doubled), "turned")


if __name__ == "__main__":
    unittest.main()
