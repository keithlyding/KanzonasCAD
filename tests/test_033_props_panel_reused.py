"""The Properties panel keeps its widgets when the next selection shows the same fields; a
value set in one is set by the field of what is shown now, never by the one it was made for
(the sweep, 0.33, seed 6808: a text's height set on a 1:1 sheet was made 16 times too big, as
for the text on a 1:16 sheet shown before it)."""
import unittest

from tests.test_025_properties_panel import Base

from kanzonascad import model as M


class ReusedWidgets(Base):
    def test_height_on_another_sheets_scale(self):
        big = self.p.make_sheet("1:16")
        big.scale = 1.0 / 16
        with self.p.edit("sheet") as ed:
            ed.add_sheet(big, len(self.p.sheets))
            t16 = ed.add(big, M.Text((2, 3), "Big", 0.1 * 16))
            t1 = ed.add(self.s, M.Text((2, 3), "Small", 0.1))
        self.win.properties()
        self.v.show_sheet(big.id)
        self.select(big.entities[t16.id])
        self.assertAlmostEqual(self.w("height").value(), 0.1)
        built = self.w("height")
        self.v.show_sheet(self.s.id)
        self.select(self.s.entities[t1.id])
        self.assertIs(self.w("height"), built, "the panel was made again: nothing to test")
        self.number("height", 0.08)
        self.assertAlmostEqual(self.s.entities[t1.id].height, 0.08)
        self.assertAlmostEqual(big.entities[t16.id].height, 1.6)
        self.v.show_sheet(big.id)
        self.select(big.entities[t16.id])
        self.number("height", 0.2)
        self.assertAlmostEqual(big.entities[t16.id].height, 0.2 * 16)


if __name__ == "__main__":
    unittest.main()
