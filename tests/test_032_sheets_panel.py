"""The Sheets panel (the owner, Dec 3 2026): sheets dragged into order while unlocked, as
KanzonasPDF's pages ("I'd like to be able to click and drag it, like the way KanzonasPDF's
works, where it can be locked and unlocked"), and several sheets selected changed at once in
Sheet properties ("change them from manual sheet numbers to automatic")."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QLineEdit, QSpinBox

from tests.util import APP, window

from kanzonascad import dialogs
from kanzonascad import main_window as MW


class SheetsPanelTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        while len(self.p.sheets) < 5:
            self.win.add_sheet()
        for i, s in enumerate(self.p.sheets):
            with self.p.edit("title") as ed:
                ed.sheet_meta(s, title="S%d" % i)
        self.v.show_sheet(self.p.sheets[0].id)
        self.win._fill_sheets()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def titles(self):
        return [s.title for s in self.p.sheets]

    def select(self, rows):
        lst = self.win.sheet_list
        for i in range(lst.count()):
            lst.item(i).setSelected(i in rows)

    def test_locked_to_start_and_remembered(self):
        lock = self.win.sheet_lock
        self.assertTrue(lock.isChecked())
        self.assertEqual(self.win.sheet_list.dragDropMode(), QAbstractItemView.NoDragDrop)
        lock.setChecked(False)
        self.assertEqual(self.win.sheet_list.dragDropMode(), QAbstractItemView.InternalMove)
        self.assertEqual(self.win.settings.value("sheets_locked"), "false")
        lock.setChecked(True)

    def test_sheets_dragged_into_order_in_one_step(self):
        lst = self.win.sheet_list
        # (rows 3 and 4 dragged above row 1, as Qt's internal move does it: block by block)
        m = lst.model()
        m.moveRows(m.index(-1, -1).parent(), 3, 2, m.index(-1, -1).parent(), 1)
        self.win._apply_sheet_order()
        self.assertEqual(self.titles(), ["S0", "S3", "S4", "S1", "S2"])
        self.assertEqual([lst.item(i).text().split()[-1] for i in range(lst.count())],
                         self.titles())
        self.v.undo()
        self.assertEqual(self.titles(), ["S0", "S1", "S2", "S3", "S4"])

    def test_several_sheets_made_automatic(self):
        for i, s in enumerate(self.p.sheets[1:4]):
            with self.p.edit("number") as ed:
                ed.sheet_meta(s, number=str(20 + i), location="MCP" if i else "JB")
        self.win._fill_sheets()
        self.v.show_sheet(self.p.sheets[2].id)
        self.win._fill_sheets()
        self.select({1, 2, 3})
        seen = {}

        def answer(dlg):
            seen["title"] = dlg.windowTitle()
            loc = dlg.findChild(QLineEdit, "location")
            seen["loc"] = (loc.text(), loc.placeholderText())
            pages = dlg.findChild(QComboBox, "page_numbers")
            seen["first"] = pages.currentText()
            pages.setCurrentIndex(pages.findData("auto"))
            return dialogs.QDialog.Accepted
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = answer
        try:
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual(seen["title"], "Sheet properties (3 sheets)")
        self.assertEqual(seen["loc"], ("", dialogs.VARIES))
        self.assertEqual(seen["first"], "As each sheet has it")
        self.assertEqual([s.number for s in self.p.sheets[1:4]], [None, None, None])
        # (what varied is left as each had it; the titles too)
        self.assertEqual([s.location for s in self.p.sheets[1:4]], ["JB", "MCP", "MCP"])
        self.assertEqual(self.titles(), ["S0", "S1", "S2", "S3", "S4"])
        self.v.undo()                                   # (one step)
        self.assertEqual([s.number for s in self.p.sheets[1:4]], ["20", "21", "22"])

    def test_several_sheets_numbered_from_and_a_field_set_on_all(self):
        self.select({0, 1, 2})

        def answer(dlg):
            pages = dlg.findChild(QComboBox, "page_numbers")
            pages.setCurrentIndex(pages.findData("from"))
            dlg.findChild(QSpinBox, "page_from").setValue(7)
            loc = dlg.findChild(QLineEdit, "location")
            loc.setText("FIELD")
            kind = dlg.findChild(QComboBox, "kind")
            self.assertEqual(kind.currentData(), "schematic")
            return dialogs.QDialog.Accepted
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = answer
        try:
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual([s.number for s in self.p.sheets[:3]], ["7", "8", "9"])
        self.assertEqual([s.location for s in self.p.sheets], ["FIELD"] * 3 + ["", ""])
        self.assertEqual(self.p.sheets[3].number, None)

    def test_several_sheets_deleted_in_one_step(self):
        self.select({0, 1, 3})
        self.win.delete_sheet()                 # (empty sheets: not asked)
        self.assertEqual(self.titles(), ["S2", "S4"])
        self.v.undo()
        self.assertEqual(self.titles(), ["S0", "S1", "S2", "S3", "S4"])
        # (every sheet selected: refused, a project keeps one)
        lst = self.win.sheet_list
        for i in range(lst.count()):
            lst.item(i).setSelected(True)
        said = []
        real = MW.QMessageBox.information
        MW.QMessageBox.information = lambda *a: said.append(a[2])
        try:
            self.win.delete_sheet()
        finally:
            MW.QMessageBox.information = real
        self.assertEqual(said, ["A project keeps at least one sheet."])
        self.assertEqual(len(self.p.sheets), 5)

    def test_one_sheet_shown_alone_when_it_isnt_among_those_selected(self):
        self.select({2, 3})
        self.v.show_sheet(self.p.sheets[0].id)
        self.assertEqual(self.win.picked_sheets(self.v), [self.p.sheets[0]])
        self.assertTrue(Qt)

    def picked(self):
        lst = self.win.sheet_list
        return [i for i in range(lst.count()) if lst.item(i).isSelected()]

    def test_another_sheet_shown_is_highlighted_alone(self):
        """Ctrl+Tab, Ctrl+Shift+Tab or any other way to another sheet: it alone highlighted,
        the one before let go (the owner, Dec 9 2026: "the old sheet stays highlighted on the
        left in addition to the one I switch to"), Ctrl held as it is for Ctrl+Tab."""
        from PySide6.QtTest import QTest
        from kanzonascad import sheet_cycle
        self.assertEqual(self.picked(), [0])
        QTest.keyPress(self.win, Qt.Key_Control)
        try:
            sheet_cycle.next_sheet(self.win)
            APP.processEvents()
            self.assertEqual(self.picked(), [1])
            sheet_cycle.next_sheet(self.win)
            APP.processEvents()
            self.assertEqual(self.picked(), [2])
            sheet_cycle.next_sheet(self.win, back=True)
            APP.processEvents()
            self.assertEqual(self.picked(), [1])
        finally:
            QTest.keyRelease(self.win, Qt.Key_Control)
        self.v.show_sheet(self.p.sheets[4].id)
        APP.processEvents()
        self.assertEqual(self.picked(), [4])
        self.assertEqual(self.win.sheet_list.currentRow(), 4)

    def test_sheets_picked_with_ctrl_stay_until_another_is_shown(self):
        from kanzonascad import sheet_cycle
        self.v.show_sheet(self.p.sheets[1].id)
        APP.processEvents()
        self.select({1, 3, 4})                  # (Ctrl+clicked, for Print)
        self.win._fill_sheets()                 # (a refresh while the same sheet shows)
        self.assertEqual(self.picked(), [1, 3, 4])
        self.win.add_sheet()                    # (the list rebuilt, the new sheet shown)
        APP.processEvents()
        self.assertEqual(self.picked(), [self.win.sheet_list.currentRow()])
        self.select({0, 2})
        sheet_cycle.next_sheet(self.win)
        APP.processEvents()
        self.assertEqual(len(self.picked()), 1)


if __name__ == "__main__":
    unittest.main()
