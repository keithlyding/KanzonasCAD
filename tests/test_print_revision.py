"""Before printing a drawing that changed since it was last printed, the question whether to
update the revision number and date (the owner, Dec 2026: "Before I print, if there were
changes, can we have a pop up that says there were changes since I last printed, do I want to
update the revision number and date?"), and Project properties naming the date field
Revision date."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QDialog, QFormLayout, QLabel

from tests.util import APP, window

from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import print_dialog


class BumpRevisionTest(unittest.TestCase):
    def test_numbers_and_letters_count_up(self):
        for text, nxt in (("2", "3"), ("9", "10"), ("R09", "R10"), ("A1", "A2"), ("B", "C"),
                          ("Z", "AA"), ("AZ", "BA"), ("c", "d"), ("", "0"), (" 4 ", "5")):
            self.assertEqual(M.bump_revision(text), nxt, text)

    def test_nothing_to_count_up_is_left_to_type(self):
        self.assertEqual(M.bump_revision("Rev-"), "")


class PrintedRecordTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("fields") as ed:
            ed.project_fields(dict(self.p.fields, Revision="2", Date="12/01/2026"))
        self.p.saved_at = len(self.p.undo_stack)

    def test_never_printed_asks_nothing(self):
        self.assertIsNone(self.p.unprinted_changes())

    def test_changed_after_printing_until_undone(self):
        self.p.note_printed()
        self.assertIsNone(self.p.unprinted_changes())
        self.assertEqual(self.p.printed["rev"], "2")
        self.assertTrue(self.p.is_modified())             # (kept in the file: save it)
        steps = len(self.p.undo_stack)                     # (not a step of its own)
        with self.p.edit("line") as ed:
            ed.add(self.s, M.Line((1, 1), (4, 1)))
        self.assertEqual(self.p.unprinted_changes()["rev"], "2")
        self.p.undo()
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertIsNone(self.p.unprinted_changes())

    def test_an_object_erased_and_brought_back_is_no_change(self):
        # (Undo puts it back at the end of its sheet's list: the same drawing; the battery,
        # seed 371701, step 1345)
        with self.p.edit("lines") as ed:
            first = ed.add(self.s, M.Line((1, 1), (4, 1)))
            ed.add(self.s, M.Line((1, 2), (4, 2)))
        self.p.note_printed()
        with self.p.edit("erase") as ed:
            ed.remove(self.s, first.id)
        self.assertIsNotNone(self.p.unprinted_changes())
        self.p.undo()
        self.assertNotEqual(next(iter(self.s.entities)), first.id)    # (now at the end)
        self.assertIsNone(self.p.unprinted_changes())

    def test_problems_marked_ok_are_no_change(self):
        self.p.note_printed()
        with self.p.edit("ok") as ed:
            ed.project_settings({"checks_ok": ["open_ends|1|x"]})
        self.assertIsNone(self.p.unprinted_changes())

    def test_a_new_revision_typed_already_isnt_asked_again(self):
        self.p.note_printed()
        with self.p.edit("line") as ed:
            ed.add(self.s, M.Line((1, 1), (4, 1)))
        with self.p.edit("rev") as ed:
            ed.project_fields(dict(self.p.fields, Revision="3"))
        self.assertIsNone(self.p.unprinted_changes())

    def test_kept_in_the_file(self):
        self.p.note_printed()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.kzcad")
            self.p.save(path)
            q = M.Project.load(path)
        self.assertEqual(q.printed, self.p.printed)
        self.assertIsNone(q.unprinted_changes())
        with q.edit("line") as ed:
            ed.add(q.sheets[0], M.Line((1, 1), (4, 1)))
        self.assertIsNotNone(q.unprinted_changes())


class PrintAsksTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("fields") as ed:
            ed.project_fields(dict(self.p.fields, Revision="2", Date="12/01/2026",
                                   **{"Drawn by": "KL"}))
        self.asked = []
        self.answers = []
        self.win.ask_print_revision = lambda p, record, what: (
            self.asked.append((record, what)) or self.answers.pop(0))
        self.ran = 0
        self._exec = print_dialog.PrintDialog.exec
        self._run = print_dialog.PrintDialog.run

        def run(dlg, folder):
            self.ran += 1
            return len(dlg.sheets())
        print_dialog.PrintDialog.exec = lambda dlg: QDialog.Accepted
        print_dialog.PrintDialog.run = run

    def tearDown(self):
        print_dialog.PrintDialog.exec = self._exec
        print_dialog.PrintDialog.run = self._run
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def change(self):
        with self.p.edit("line") as ed:
            ed.add(self.v.sheet(), M.Line((1, 1), (4, 1)))

    def test_first_print_asks_nothing_then_a_change_asks(self):
        self.assertEqual(self.win.print_sheets(), 1)
        self.assertEqual(self.asked, [])
        self.assertTrue(self.p.printed)
        self.assertEqual(self.win.print_sheets(), 1)       # (nothing changed: not asked)
        self.assertEqual(self.asked, [])
        self.change()
        self.answers.append(("update", "3", "12/14/2026", ""))
        steps = len(self.p.undo_stack)
        self.assertEqual(self.win.print_sheets(), 1)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.asked[0][1], "Print")
        self.assertEqual((self.p.fields["Revision"], self.p.fields["Date"]),
                         ("3", "12/14/2026"))
        self.assertEqual(len(self.p.undo_stack), steps + 1)   # (one step, undone at once)
        self.assertEqual(self.p.printed["rev"], "3")
        self.p.undo()
        self.assertEqual(self.p.fields["Revision"], "2")

    def test_print_as_it_is_and_cancel(self):
        self.win.print_sheets()
        self.change()
        self.answers.append(None)                          # (Cancel: nothing printed)
        self.assertIsNone(self.win.print_sheets())
        self.assertEqual(self.ran, 1)
        self.answers.append(("keep",))
        self.assertEqual(self.win.print_sheets(), 1)
        self.assertEqual(self.p.fields["Revision"], "2")
        self.assertIsNone(self.p.unprinted_changes())     # (printed as it is: no more asks)

    def test_with_a_history_a_new_row(self):
        with self.p.edit("history") as ed:
            ed.project_revisions([{"rev": "0", "date": "11/01/2026", "desc": "First issue",
                                   "by": "KL", "sheets": None}])
        self.win.print_sheets()
        self.change()
        self.answers.append(("update", "1", "12/14/2026", "Fuses resized"))
        self.win.print_sheets()
        self.assertEqual(self.p.revisions[-1], {"rev": "1", "date": "12/14/2026",
                                                "desc": "Fuses resized", "by": "KL",
                                                "sheets": None})
        self.assertEqual(self.p.current_revision(), ("1", "12/14/2026"))

    def test_export_to_pdf_asks_too_and_counts_as_printed(self):
        self.win.print_sheets()
        self.change()
        self.answers.append(None)
        with mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName") as save:
            self.win.export_pdf()
            save.assert_not_called()                       # (Cancel: no file asked for)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.pdf")
            self.answers.append(("keep",))
            with mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName",
                            return_value=(path, self.win.PDF_BW)):
                self.win.export_pdf()
            self.assertTrue(os.path.exists(path))
        self.assertEqual([w for _r, w in self.asked], ["Export", "Export"])
        self.assertIsNone(self.p.unprinted_changes())

    def test_the_question_window(self):
        self.win.print_sheets()
        self.change()
        dlg = dialogs.PrintRevisionDialog(self.win, self.p, self.p.unprinted_changes())
        self.assertEqual(dlg.rev.text(), "3")
        self.assertEqual(dlg.date.text(), M.today_text())
        self.assertIsNone(dlg.desc)
        self.assertEqual(dlg.answer(dlg.UPDATE), ("update", "3", M.today_text(), ""))
        self.assertEqual(dlg.answer(dlg.KEEP), ("keep",))
        self.assertIsNone(dlg.answer(QDialog.Rejected))
        dlg.close()


class RevisionDateLabelTest(unittest.TestCase):
    def test_project_properties_says_revision_date(self):
        win, v = window()
        try:
            seen = []

            def look(dlg):
                for form in dlg.findChildren(QFormLayout):
                    for i in range(form.rowCount()):
                        item = form.itemAt(i, QFormLayout.LabelRole)
                        if item is not None and isinstance(item.widget(), QLabel):
                            seen.append(item.widget().text())
                return QDialog.Rejected
            with mock.patch.object(QDialog, "exec", look):
                dialogs.project_properties(win, v.project)
            self.assertIn("Revision date", seen)
            self.assertNotIn("Date", seen)
        finally:
            win.close()
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
