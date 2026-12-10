"""The user manual in the Kanzonas help window (help_window.py, from Kanzonas-Site; the owner,
Dec 10 2026): every chapter and topic has an id, the window opens at a "?" button's topic, and
its last chapter, All commands, lists every menu command and every command-line command, each
with what it does (help/SPEC.md: "a test in the app fails if a command has neither")."""
import re
import unittest

from tests.util import APP, window

from kanzonascad import command_help as CH
from kanzonascad import commands as C
from kanzonascad import manual


class HelpWindowTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()

    def tearDown(self):
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_every_heading_has_an_id(self):
        text = manual.html()
        self.assertEqual(re.findall(r"<h[23]>", text), [])
        self.assertNotRegex(text, r"<h4")
        ids = re.findall(r'<h[23] id="([^"]+)">', text)
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:
            self.assertRegex(i, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_every_menu_command_is_described(self):
        rows = [r for _m, rs in CH.menu_rows(self.win) for r in rs]
        self.assertGreater(len(rows), 150)
        missing = [(n, k) for n, _s, _k, what, k in rows if not what]
        self.assertEqual(missing, [])

    def test_every_command_line_command_is_described(self):
        rows = CH.command_line_rows()
        names = {s.split(", ")[0] for _n, s, _w in rows}
        self.assertTrue(set(C.COMMANDS) <= names)
        self.assertEqual([n for n, _s, w in rows if not w], [])
        self.assertTrue(set(C.OTHER) <= {x for _n, s, _w in rows for x in s.split(", ")})

    def test_all_commands_is_the_last_chapter(self):
        dlg = self.win.manual_dialog()
        last = dlg.chapters[-1]
        self.assertEqual((last.id, last.title), ("commands", "All commands"))
        self.assertEqual(last.topics[0], ("commands-command-line", "Command line"))
        self.assertIn(("commands-file", "File menu"), last.topics)
        self.assertIn("<b>Save the user manual as PDF...</b>", last.body)
        self.assertIn("Ctrl+S", last.body)
        dlg.close()

    def test_opens_at_a_topic(self):
        dlg = self.win.manual_dialog("import-blocks")
        self.assertEqual(dlg.chapters[dlg.current].id, "library")
        dlg.close()
        dlg = self.win.manual_dialog("wire-numbers")
        self.assertEqual(dlg.chapters[dlg.current].id, "wire-numbers")
        dlg.close()

    def test_manual_as_pdf_on_the_help_menu(self):
        help_menu = [a.menu() for a in self.win.menuBar().actions()
                     if a.text().replace("&", "") == "Help"][0]
        self.assertIn(self.win.acts["manual_pdf"], help_menu.actions())


if __name__ == "__main__":
    unittest.main()
