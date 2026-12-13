"""Check project: a plain click on a row goes to it, a Shift or Ctrl click only picks rows
(0.37.9), told by the click itself and not by the keys Qt last saw held: a key Qt saw pressed
and never released (a test before it in the same run, or a window that lost the release) made
every later click a Ctrl click, and rows clicked went nowhere (the build's quick battery,
seed 24, Dec 13 2026)."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP
from tests import test_check_mark_ok as base


class ClickKeysTest(unittest.TestCase):
    T = base.MarkOkTest
    setUp, tearDown, place, found, panel_sheet, overlapping = (
        T.setUp, T.tearDown, T.place, T.found, T.panel_sheet, T.overlapping)

    def rows(self):
        self.overlapping()
        self.win.check_project()
        rows = self.win.checks_panel.table
        went = []
        rows.goRequested.connect(went.append)
        return rows, went

    def click(self, rows, mods=Qt.NoModifier):
        it = rows.topLevelItem(0)
        r = rows.visualItemRect(it)
        QTest.mouseClick(rows.viewport(), Qt.LeftButton, mods, r.center())
        APP.processEvents()

    def test_a_key_left_held_doesnt_stop_a_plain_click(self):
        rows, went = self.rows()
        QTest.keyPress(rows, Qt.Key_Control, Qt.ControlModifier)   # (never released)
        try:
            rows.itemClicked.emit(rows.topLevelItem(0), 0)
            self.assertEqual(len(went), 1)
        finally:
            QTest.keyRelease(rows, Qt.Key_Control)

    def test_a_ctrl_or_shift_click_only_picks(self):
        rows, went = self.rows()
        self.click(rows, Qt.ControlModifier)
        self.click(rows, Qt.ShiftModifier)
        self.assertEqual(went, [])
        self.click(rows)
        self.assertEqual(len(went), 1)


if __name__ == "__main__":
    unittest.main()
