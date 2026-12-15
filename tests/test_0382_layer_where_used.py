"""Layers...: Where used lists the sheets (and the title block) holding a layer's objects,
with how many; Go shows that sheet with them selected and in view (the owner, Dec 2026: "I
have a layer that's used somewhere but I can't find it"). A layer that is off is turned on
(one step); a locked one's objects are shown but not selected."""
import unittest

from PySide6.QtCore import QItemSelectionModel, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QListWidget, QPushButton

from tests.util import APP, window

from kanzonascad import dialogs
from kanzonascad import model as M


class LayerWhereUsedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.one = self.v.sheet()
        with self.p.edit("layers") as ed:
            for n in ("LOST", "EMPTY"):
                ed.layer(n, None, M.Layer(n).to_dict())
            self.two = self.p.make_sheet("Motors")
            ed.add_sheet(self.two)
            self.three = self.p.make_sheet("Panel")
            ed.add_sheet(self.three)
            ed.add(self.one, M.Line((1, 1), (2, 1)))
            for i in range(3):
                ed.add(self.three, M.Line((10 + i, 7), (10.5 + i, 7), layer="LOST"))
            ed.add(self.p.title_block, M.Line((0, 0), (1, 0), layer="LOST"))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def ids(self, sheet, name):
        return {e.id for e in sheet.entities.values() if e.layer == name}

    def test_it_lists_each_sheet_holding_the_layer_with_a_count(self):
        got = dialogs.layer_places(self.p, "LOST")
        self.assertEqual([s for s, _ids in got], [self.three, self.p.title_block])
        self.assertEqual(set(got[0][1]), self.ids(self.three, "LOST"))
        self.assertEqual(len(got[0][1]), 3)
        self.assertEqual(dialogs.layer_places(self.p, "EMPTY"), [])

    def run_dialog(self, name, row=0):
        """Layers... opened from the menu, the layer selected, Where used..., row picked, Go."""
        seen = []

        def pick_go():
            for w in QApplication.topLevelWidgets():
                lst = w.findChild(QListWidget, "where_used_list")
                if isinstance(w, QDialog) and w.isVisible() and lst is not None:
                    seen.extend(lst.item(i).text() for i in range(lst.count()))
                    lst.setCurrentRow(row)
                    w.findChild(QPushButton, "where_used_go").click()
                    return
            QTimer.singleShot(20, pick_go)

        def in_layers():
            for w in QApplication.topLevelWidgets():
                if isinstance(w, dialogs.LayersDialog) and w.isVisible():
                    t = w.table
                    for r in range(t.rowCount()):
                        if t.item(r, 0).data(0x0100) == name:
                            t.setCurrentCell(r, 0, QItemSelectionModel.ClearAndSelect)
                    QTimer.singleShot(0, pick_go)
                    w.findChild(QPushButton, "layers_where_used").click()
                    return
            QTimer.singleShot(20, in_layers)

        QTimer.singleShot(0, in_layers)
        self.win.layers_dialog()
        return seen

    def test_go_shows_the_sheet_with_the_objects_selected_and_in_view(self):
        self.v.show_sheet(self.one.id)
        seen = self.run_dialog("LOST")
        self.assertEqual(seen, ["Sheet %s  Panel: 3 objects" % self.p.sheet_number(self.three),
                                "Title block: 1 object"])
        self.assertIs(self.v.sheet(), self.three)
        self.assertEqual(self.v.sel, self.ids(self.three, "LOST"))
        cx, cy = self.v.center
        self.assertTrue(10 <= cx <= 13 and abs(cy - 7) < 1e-6, self.v.center)

    def test_the_title_block_row_opens_it_with_its_objects_selected(self):
        self.run_dialog("LOST", row=1)
        v = self.win.view()
        self.assertIsNot(v, self.v)
        self.assertIs(v.sheet(), v.project.title_block)
        self.assertEqual(len(v.sel), 1)
        self.assertEqual(v.sel, self.ids(v.project.title_block, "LOST"))
        self.win.close_title_block()

    def test_a_layer_that_is_off_is_turned_on_in_one_step(self):
        lay = self.p.layers["LOST"].to_dict()
        with self.p.edit("off") as ed:
            ed.layer("LOST", lay, dict(lay, visible=False))
        n = len(self.p.undo_stack)
        self.run_dialog("LOST")
        self.assertTrue(self.p.layers["LOST"].visible)
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(self.v.sel, self.ids(self.three, "LOST"))
        self.p.undo()
        self.assertFalse(self.p.layers["LOST"].visible)

    def test_a_locked_layer_is_shown_but_not_selected(self):
        lay = self.p.layers["LOST"].to_dict()
        with self.p.edit("lock") as ed:
            ed.layer("LOST", lay, dict(lay, locked=True))
        self.run_dialog("LOST")
        self.assertIs(self.v.sheet(), self.three)
        self.assertEqual(self.v.sel, set())
        self.assertTrue(self.p.layers["LOST"].locked)


if __name__ == "__main__":
    unittest.main()
