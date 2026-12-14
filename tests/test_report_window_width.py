"""Report windows open wide enough to show every column, as far as the screen allows (the
owner, Dec 14 2026: "the sheets need to open wider to either show all of the columns (if room
on monitor view) or the most amount of columns available based on the user's screen
resolution")."""
import unittest
from unittest import mock

from PySide6.QtCore import QRect
from PySide6.QtGui import QScreen
from PySide6.QtWidgets import QDialog, QTableWidget

from tests.util import APP

from kanzonascad import dialogs


def opened(head, rows, screen_w):
    """The report window's width and its table's columns' widths as it opens, on a screen
    screen_w pixels wide."""
    got = {"room": screen_w}

    def run(dlg):
        t = dlg.findChild(QTableWidget, "report_table")
        h = t.horizontalHeader()
        got["width"] = dlg.width()
        got["columns"] = sum(h.sectionSize(i) for i in range(h.count()))
        return 0
    with mock.patch.object(QDialog, "exec", run), \
            mock.patch.object(QScreen, "availableGeometry",
                              lambda _s: QRect(0, 0, screen_w, 1000)):
        dialogs.report_dialog(None, "Report", head, rows, "", "r.csv", "none", "a note")
    return got


class WidthTest(unittest.TestCase):
    def test_every_column_shown_when_the_screen_has_room(self):
        head = ["Strip", "Terminal", "Wires (left)", "Wires (right)", "Where"]
        # (a strip list's Where and wires, as the owner's project gives them)
        rows = [["TB101", str(i), "6001, 6002, 6003 (CR101:A1, M101:T1, FIELD, MTR401:U1)",
                 "6001-1, 6001-2, 6001-3 (OL101:95, PB101:13, LT101:X1, SS101:3)",
                 ", ".join("%d-%s%d" % (n, "ABCDEFGH"[n % 8], i) for n in range(2, 14))]
                for i in range(20)]
        got = opened(head, rows, 3000)
        self.assertTrue(APP)
        self.assertGreater(got["columns"], 980)
        self.assertGreaterEqual(got["width"], got["columns"])
        self.assertLess(got["width"], 3000 * 0.95)

    def test_too_wide_for_the_screen_takes_most_of_it(self):
        head = ["Column %d" % i for i in range(30)]
        rows = [["a long cell of text number %d" % j for j in range(30)]]
        got = opened(head, rows, 1600)
        self.assertGreater(got["columns"], 1600)
        self.assertEqual(got["width"], int(1600 * 0.95))

    def test_a_narrow_report_keeps_its_usual_size(self):
        got = opened(["Wire"], [["6001"]], 1920)
        self.assertEqual(got["width"], 980)

    def test_a_screen_narrower_than_the_usual_size(self):
        got = opened(["Wire"], [["6001"]], 800)
        self.assertEqual(got["width"], int(800 * 0.95))


if __name__ == "__main__":
    unittest.main()
