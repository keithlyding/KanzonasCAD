"""The Properties panel shows a number outside its field's range as it is, not clamped to the
range (the sweep, 0.33, seed 7404: a text scaled down to 0.0003" showed a height of 0.001); a
step from there commits a value within the range."""
import unittest

from tests.test_025_properties_panel import Base

from kanzonascad import model as M


class SmallValueTest(Base):
    def test_a_height_below_the_range_shown_as_it_is(self):
        t, = self.put(M.Text((2, 3), "Tiny", 0.0003))
        self.win.properties()
        self.select(self.s.entities[t.id])
        self.assertAlmostEqual(self.w("height").value(), 0.0003)
        self.assertAlmostEqual(self.s.entities[t.id].height, 0.0003)      # (nothing written)
        self.w("height").stepUp()
        self.settle()
        h = self.s.entities[t.id].height
        self.assertTrue(0.001 <= h <= 0.03, h)


if __name__ == "__main__":
    unittest.main()
