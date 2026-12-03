"""The Sheets menu split (the owner, 0.32: "There are almost too many commands in the sheets
file menu... maybe add one or two more menus that are categorically accurate")."""
import unittest

from tests.util import APP, window


class MenusTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()

    def tearDown(self):
        self.win.close()
        self.assertTrue(APP)

    def menu(self, title):
        got = [a.menu() for a in self.win.menuBar().actions() if a.text() == title]
        self.assertEqual(len(got), 1, title)
        return [a for a in got[0].actions() if not a.isSeparator()]

    def test_four_menus_each_of_its_kind(self):
        a = self.win.acts
        titles = [x.text() for x in self.win.menuBar().actions()]
        self.assertEqual(titles[5:9], ["&Sheets", "&Project", "&Terminals", "&Reports"])
        sheets = self.menu("&Sheets")
        for k in ("sheet_add", "sheet_del", "sheet_props", "edit_tb", "revisions"):
            self.assertIn(a[k], sheets)
        for k in ("project_props", "bom", "terminal_strips", "renumber", "wire_list"):
            self.assertNotIn(a[k], sheets)
        self.assertIn(a["renumber"], self.menu("&Project"))
        self.assertIn(a["trace"], self.menu("&Project"))
        self.assertIn(a["terminal_plan"], self.menu("&Terminals"))
        self.assertIn(a["bom"], self.menu("&Reports"))
        # (none shorter than a few, none as long as the old one: 46)
        for t in ("&Sheets", "&Project", "&Terminals", "&Reports"):
            self.assertLessEqual(len(self.menu(t)), 16, t)


if __name__ == "__main__":
    unittest.main()
