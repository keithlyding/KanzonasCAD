"""The command line's list of commands (Kanzonas-Site help/SPEC.md; the owner, Dec 10 2026:
from two letters, as KanzonasPDF's CAD command line): it shows from 2 letters, matches the
start of a name or of a word in it (or a CAD command's short name), the CAD commands first;
Enter runs the row highlighted (the owner, Dec 11 2026: "whichever option in the drop down that
is highlighted needs to be able to press enter to select it"), a name typed exactly being the
first; with no list, only a sure match; commands that close a window
or take something out only when typed in full; Esc clears what was typed first."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtCore import QEvent

from tests.util import APP, window

from kanzonascad import commandline as CL
from kanzonascad import commands as C


class CommandListTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.show()
        self.cl = self.win.cmdline
        self.edit = self.cl.edit

    def tearDown(self):
        if self.v.cmd is not None:
            self.v.cancel()
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def type(self, text):
        self.edit.setFocus()
        self.edit.clear()
        for ch in text:
            self.edit.insert(ch)
            self.edit.textEdited.emit(self.edit.text())

    def key(self, k):
        self.cl.eventFilter(self.edit, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier))

    def rows(self):
        return [en.name for en in self.cl._shown]

    def test_from_two_letters(self):
        self.type("r")
        self.assertFalse(self.cl.list_shown())
        self.type("ro")
        self.assertTrue(self.cl.list_shown())
        self.assertEqual(self.rows()[0], "Rotate")          # (a CAD command first)
        self.assertLessEqual(self.cl._list.height(), 11 * self.cl._list.sizeHintForRow(0) + 8)
        self.assertGreaterEqual(self.cl._list.width(), 360)

    def test_word_starts_only(self):
        self.type("lay")
        names = self.rows()
        self.assertIn("Layers", names)
        self.assertIn("Hide layer", names)                  # (a later word)
        self.assertNotIn("Ladder", names)
        self.assertEqual(CL.word_match("Wire number label", "num lab"), 1)
        self.assertIsNone(CL.word_match("Explode", "plo"))
        self.assertEqual(CL.word_match("Résumé", "resu"), 0)

    def test_short_names_and_rows(self):
        self.type("co")
        cad = [en for en in self.cl._shown if en.cad]
        self.assertEqual(cad[0].cad, "COPY")
        self.assertTrue(cad[0].row().endswith("(CAD)"))
        other = [en for en in self.cl._shown if not en.cad]
        self.assertTrue(other)
        self.assertIn("(", other[0].row())

    def test_enter_runs_a_row_only_after_up_or_down(self):
        self.type("mo")                                     # Move, Move sheet up...
        self.key(Qt.Key_Down)
        picked = self.cl._shown[self.cl._list.currentRow()]
        self.key(Qt.Key_Return)
        self.assertFalse(self.cl.list_shown())
        if picked.cad:
            self.assertIsInstance(self.v.cmd, C.COMMANDS[picked.cad][0])

    def test_enter_runs_the_highlighted_row(self):
        self.type("mirr")
        self.key(Qt.Key_Return)
        self.assertIsInstance(self.v.cmd, C.MirrorCmd)
        self.v.cancel()
        self.type("sh")                                     # two letters, several commands
        self.assertEqual(self.cl._list.currentRow(), 0)
        top = self.cl._shown[0]
        self.key(Qt.Key_Return)                             # (no Up or Down: the first row)
        self.assertFalse(self.cl.list_shown())
        self.assertEqual(self.cl.recent[:1], [top.name])    # (run from the list)
        if self.v.cmd is not None:
            self.v.cancel()
        self.type("zoom")                                   # a CAD name and menu commands
        self.key(Qt.Key_Return)
        self.assertIsInstance(self.v.cmd, C.ZoomCmd)

    def test_a_name_typed_exactly_is_the_first_row(self):
        # (AR is Array's short name, DU Dimension units': their rows first, before Arc and
        # Duct, which come first among the CAD commands)
        for typed, cad in (("ar", "ARRAY"), ("du", "DIMUNITS"), ("co", "COPY"),
                           ("mirror", "MIRROR")):
            self.type(typed)
            self.assertEqual(self.cl._shown[0].cad, cad, (typed, self.rows()))
        self.type("ar")
        self.key(Qt.Key_Return)
        self.assertIsInstance(self.v.cmd, C.COMMANDS["ARRAY"][0])

    def test_several_commands_say_so(self):
        # (with no list: a name typed into the line in one go, Enter on a word of several)
        msgs = []
        self.cl.add_history = msgs.append
        self.edit.setText("sheet")
        self.cl.hide_list()
        self.key(Qt.Key_Return)
        self.assertTrue(any("could be several commands" in m for m in msgs), msgs)

    def test_closing_and_removing_only_typed_in_full(self):
        self.type("exi")
        self.assertNotIn("Exit", self.rows())
        self.type("delete sh")
        self.assertNotIn("Delete sheet", self.rows())
        self.win.acts["sheet_add"].trigger()
        n = len(self.v.project.sheets)
        self.assertGreater(n, 1)
        self.type("delete sheet")
        self.assertIn("Delete sheet", self.rows())
        self.assertEqual(len(self.v.project.sheets), n)

    def test_esc_clears_first(self):
        from PySide6.QtTest import QTest
        self.v.run(C.LineCmd)
        self.edit.setFocus()
        self.edit.setText("12")
        QTest.keyClick(self.edit, Qt.Key_Escape)           # (a real key: the window's Esc too)
        self.assertEqual(self.edit.text(), "")
        self.assertIsInstance(self.v.cmd, C.LineCmd)        # (still running)
        QTest.keyClick(self.edit, Qt.Key_Escape)
        self.assertIsNone(self.v.cmd)
        self.type("ro")
        self.assertTrue(self.cl.list_shown())
        QTest.keyClick(self.edit, Qt.Key_Escape)
        self.assertFalse(self.cl.list_shown())

    def test_not_while_a_command_asks(self):
        self.v.run(C.LineCmd)
        self.type("ro")
        self.assertFalse(self.cl.list_shown())

    def test_recent_first(self):
        on = self.win.acts["grid"].isChecked()
        self.type("grid display")
        self.key(Qt.Key_Return)
        self.assertNotEqual(self.win.acts["grid"].isChecked(), on)
        self.assertEqual(self.cl.recent[:1], ["Grid display"])
        self.type("gr")
        # (the command line's own commands come first, Group among them since 0.37; of the
        # rest, the one used last)
        cad = {en.name for en in self.cl.matches("gr") if en.cad}
        self.assertEqual([r for r in self.rows() if r not in cad][0], "Grid display")

    def test_a_click_runs_a_row(self):
        self.type("mirr")
        it = self.cl._list.item(0)
        self.cl._list.itemClicked.emit(it)
        self.assertIsInstance(self.v.cmd, C.MirrorCmd)


if __name__ == "__main__":
    unittest.main()
