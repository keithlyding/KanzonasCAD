"""Edit part... (Benji, Dec 18 2026: "after I make a part, I don't see any way to edit it,
like adding extra parts or fixing a model number that was fat fingered"): the library's Parts
tab has an Edit part... button of its own and a right-click menu (Insert, Edit part...,
New part..., Delete); the block buttons (Properties..., Edit block..., Duplicate...) show on
the Symbols and Footprints tabs only. The part changed is saved in place, under its id."""
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QMessageBox

from tests.util import APP

from kanzonascad import library_panel as LP
from kanzonascad.library import Library, Part


class EditPartTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library(tempfile.mkdtemp())
        self.part = Part(manufacturer="Allen-Bradley", catalog="194R-J30-1735",
                         symbol="Disconnect 3-pole")
        self.lib.save_part(self.part)
        self.panel = LP.LibraryPanel(self.lib)
        self.panel.show()
        APP.processEvents()

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        self.assertTrue(APP)

    def select_part(self):
        self.panel.tabs.setCurrentIndex(2)
        tree = self.panel.parts
        for i in range(tree.topLevelItemCount()):
            it = tree.topLevelItem(i)
            if it.data(0, LP.Qt.UserRole) == self.part.id:
                tree.setCurrentItem(it)
                return it
        self.fail("the part isn't listed")

    def test_buttons_follow_the_tab(self):
        p = self.panel
        p.tabs.setCurrentIndex(0)
        self.assertTrue(p.b_edit.isVisible())
        self.assertFalse(p.b_edit_part.isVisible())
        p.tabs.setCurrentIndex(2)
        self.assertTrue(p.b_edit_part.isVisible())
        for b in (p.b_props, p.b_edit, p.b_dup):
            self.assertFalse(b.isVisible())
        p.tabs.setCurrentIndex(1)
        self.assertTrue(p.b_props.isVisible())
        self.assertFalse(p.b_edit_part.isVisible())

    def test_edit_part_fixes_the_catalog_number_in_place(self):
        self.select_part()

        def dialog(parent, library, part=None, **kw):
            self.assertIsNotNone(part)
            self.assertEqual(part.catalog, "194R-J30-1735")
            part.catalog = "194R-J30-1753"
            return part
        with mock.patch.object(LP, "part_dialog", dialog):
            self.panel.b_edit_part.click()
        got = self.lib.part(self.part.id)
        self.assertEqual(got.catalog, "194R-J30-1753")
        self.assertEqual(len(self.lib.parts(builtin=False)), 1)       # (the same part, not a new one)

    def test_nothing_selected_says_so(self):
        self.panel.tabs.setCurrentIndex(2)
        self.panel.parts.setCurrentItem(None)
        with mock.patch.object(QMessageBox, "information") as told, \
                mock.patch.object(LP, "part_dialog") as dlg:
            self.panel.b_edit_part.click()
        told.assert_called_once()
        dlg.assert_not_called()

    def menu_texts(self, pos):
        seen = []

        class Menu(LP.QMenu):
            def exec(self, *a):
                seen.extend(x.text() for x in self.actions() if x.text())
        with mock.patch.object(LP, "QMenu", Menu):
            self.panel._part_menu(pos)
        return seen

    def test_right_click_menu(self):
        it = self.select_part()
        rect = self.panel.parts.visualItemRect(it)
        self.assertEqual(self.menu_texts(rect.center()),
                         ["Insert", "Edit part...", "New part...", "Delete"])
        self.assertEqual(self.menu_texts(QPoint(5, 5000)), ["New part..."])   # (no part there)

if __name__ == "__main__":
    unittest.main()
