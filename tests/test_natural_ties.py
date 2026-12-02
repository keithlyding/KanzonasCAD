"""Natural order with ties (the build's battery, seed 599, on 0.31.10's main): a contact's pins
3 and 03 read alike by value, and the wiring list and its check each put them their own way,
the order they came in. strips.natural breaks the tie by the text."""
import unittest

from kanzonascad import strips


class NaturalTiesTest(unittest.TestCase):
    def test_same_order_whatever_order_they_come_in(self):
        a = sorted(["K1:3", "K1:03", "K1:S2", "K1:1"], key=strips.natural)
        b = sorted(["K1:03", "K1:1", "K1:3", "K1:S2"], key=strips.natural)
        self.assertEqual(a, b)
        self.assertEqual(a, ["K1:1", "K1:03", "K1:3", "K1:S2"])

    def test_still_by_value(self):
        self.assertEqual(sorted(["TB10", "TB2", "TB1"], key=strips.natural),
                         ["TB1", "TB2", "TB10"])


if __name__ == "__main__":
    unittest.main()
