"""Check project: the list keeps its place when it is made again (the owner, Dec 13 2026: "if
I mark something as ok down lower, after I mark it as ok, it goes back up to the top...it's
annoying")."""
import unittest

from PySide6.QtCore import QItemSelectionModel

from tests.util import APP

from kanzonascad import checks
from kanzonascad.checks_panel import ChecksPanel


class KeepPlaceTest(unittest.TestCase):
    def setUp(self):
        self.panel = ChecksPanel()
        self.panel.resize(500, 250)
        self.panel.show()
        self.problems = [checks.Problem(checks.WARNING, "overlap", "problem %03d" % i)
                         for i in range(200)]

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        APP.processEvents()

    def test_a_row_marked_down_the_list_leaves_it_where_it_was(self):
        panel, t = self.panel, self.panel.table
        panel.show_problems(None, self.problems)
        APP.processEvents()
        bar = t.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        t.setCurrentItem(t.topLevelItem(150))
        t.scrollToItem(t.topLevelItem(150))
        APP.processEvents()
        was = bar.value()
        self.assertGreater(was, 0)
        # (row 150 marked OK: the list made again without it)
        panel.show_problems(None, self.problems[:150] + self.problems[151:])
        APP.processEvents()
        self.assertEqual(bar.value(), was)
        # (the next row down is now current and selected)
        self.assertEqual(t.currentItem().text(2), "problem 151")
        self.assertEqual([x.text(2) for x in t.selectedItems()], ["problem 151"])

    def test_rows_still_there_stay_selected_and_current(self):
        panel, t = self.panel, self.panel.table
        panel.show_problems(None, self.problems)
        APP.processEvents()
        for i in (120, 121, 122):
            t.topLevelItem(i).setSelected(True)
        t.setCurrentItem(t.topLevelItem(122), 0, QItemSelectionModel.NoUpdate)
        t.scrollToItem(t.topLevelItem(122))
        APP.processEvents()
        was = t.verticalScrollBar().value()
        # (a refresh after an edit, with a row above gone)
        panel.show_problems(None, self.problems[:10] + self.problems[11:])
        APP.processEvents()
        self.assertEqual(t.currentItem().text(2), "problem 122")
        self.assertEqual(sorted(x.text(2) for x in t.selectedItems()),
                         ["problem 120", "problem 121", "problem 122"])
        self.assertEqual(t.verticalScrollBar().value(), was)

    def test_a_list_made_the_first_time_starts_at_the_top(self):
        panel, t = self.panel, self.panel.table
        panel.show_problems(None, self.problems)
        APP.processEvents()
        self.assertEqual(t.verticalScrollBar().value(), 0)
        self.assertEqual(t.selectedItems(), [])


if __name__ == "__main__":
    unittest.main()
