"""Length fields in inches take a length typed in millimeters or centimeters too, as the
command line does (a PLCtalk reader, Dec 2026: "cannot see in options for grid spacing in
metric"): 5mm in the grid spacing is 5 mm, kept to 8 decimals of an inch."""
import unittest

from PySide6.QtGui import QValidator

from tests.util import APP, window       # noqa: F401  (APP: the application the boxes need)

from kanzonascad import dialogs
from kanzonascad.inchbox import InchBox, inches


def typed(box, text):
    box.lineEdit().setText(text)
    box.interpretText()
    return box.value()


class Inches(unittest.TestCase):
    def test_units_read(self):
        self.assertAlmostEqual(inches("5mm"), 5 / 25.4, places=12)
        self.assertAlmostEqual(inches("5 MM"), 5 / 25.4, places=12)
        self.assertAlmostEqual(inches("0.5cm"), 0.5 / 2.54, places=12)
        self.assertEqual(inches('0.25"'), 0.25)
        self.assertEqual(inches("0.25in"), 0.25)
        self.assertEqual(inches(".5"), 0.5)
        self.assertIsNone(inches("abc"))
        self.assertIsNone(inches("5 m"))


class Box(unittest.TestCase):
    def box(self, suffix=" in", decimals=4):
        b = InchBox()
        b.setDecimals(decimals)
        b.setRange(0.001, 10)
        b.setSuffix(suffix)
        return b

    def test_millimeters_typed(self):
        b = self.box()
        self.assertAlmostEqual(typed(b, "5mm"), 5 / 25.4, places=6)
        self.assertEqual(b.text(), "0.19685039 in")
        self.assertAlmostEqual(typed(b, "1cm"), 1 / 2.54, places=6)
        self.assertEqual(typed(b, "0.25"), 0.25)
        self.assertEqual(b.text(), "0.2500 in")

    def test_a_grid_of_millimeters_stays_on_them(self):
        # (100 steps of 5 mm off by under 0.0001 mm: 4 decimals of an inch were 0.13 mm off)
        b = self.box()
        self.assertLess(abs(100 * typed(b, "5mm") * 25.4 - 500), 0.0001)

    def test_half_typed_and_wrong(self):
        b = self.box()
        for t in ("5m", "5 c", "", "."):
            self.assertEqual(b.validate(t, len(t))[0], QValidator.Intermediate, t)
        self.assertEqual(b.validate("abc", 3)[0], QValidator.Invalid)
        self.assertEqual(b.validate("300mm", 5)[0], QValidator.Intermediate)   # (past 10 in)

    def test_other_numbers_as_before(self):
        b = self.box(suffix=" %", decimals=2)
        b.setRange(0, 1000)
        b.setValue(33.33333)
        self.assertEqual(b.value(), 33.33)
        self.assertEqual(b.text(), "33.33 %")
        self.assertEqual(b.validate("5mm", 3)[0], QValidator.Invalid)


class Drafting(unittest.TestCase):
    def test_snap_and_grid_in_millimeters(self):
        win, v = window()
        try:
            page, apply = dialogs.drafting_page(v)
            snap, grid = page.findChildren(InchBox)[:2]
            typed(snap, "2.5mm")
            typed(grid, "5mm")
            self.assertTrue(apply(win))
            self.assertAlmostEqual(v.snap_spacing * 25.4, 2.5, places=4)
            self.assertAlmostEqual(v.grid_spacing * 25.4, 5.0, places=4)
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()


if __name__ == "__main__":
    unittest.main()
