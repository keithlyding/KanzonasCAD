"""Lists of pages in order from smallest to largest, Roman pages first (the owner, Dec 3 2026:
the bill of materials' Sheets column listed i, ii after 1, 2, 10; "Roman numerals ... should be
listed first"): model.page_key, used by the bill of materials and Panel materials."""
import unittest

from kanzonascad import model as M


class PageOrderTest(unittest.TestCase):
    def test_roman_then_numbers_then_others(self):
        pages = ["10", "E6", "2", "ii", "iv", "1", "ix", "i", "v", "A2", "E10", "iii", "x"]
        self.assertEqual(sorted(pages, key=M.page_key),
                         ["i", "ii", "iii", "iv", "v", "ix", "x", "1", "2", "10",
                          "A2", "E6", "E10"])

    def test_every_roman_page_by_value(self):
        romans = [M.roman(n) for n in range(1, 120)]
        self.assertEqual(sorted(reversed(romans), key=M.page_key), romans)
        for n in range(1, 120):
            self.assertEqual(M._roman_value(M.roman(n)), n)

    def test_not_quite_roman_is_text(self):
        # (letters of Roman numerals that aren't one, iiii, ic, or uppercase typed: as text)
        for n in ("iiii", "ic", "II", "mix1"):
            self.assertEqual(M.page_key(n)[0], 2, n)


if __name__ == "__main__":
    unittest.main()
