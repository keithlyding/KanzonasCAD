"""Tags are always in capitals (the owner, Dec 10 2026: "Tag names need to always be in caps"):
a tag typed in lowercase in the attributes window or the Properties panel, given by Number tags,
put on in any edit or read from a file is kept in capitals, and numbering on a page numbered in
roman numerals writes them in capitals too (CRII01). An off-sheet arrow's name is its wire's
number and stays as typed (a tap's letter lowercase: 2007a)."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QDialog, QLineEdit

from tests.util import window

from kanzonascad import library_panel
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import tags
from kanzonascad import wirenums


class TagsInCapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        self.coil = lib.get("symbol", "Relay coil")
        self.arrow = lib.get("symbol", wirenums.ARROWS[0])
        with self.p.edit("blocks") as ed:
            for b in (self.coil, self.arrow):
                ed.block(self.p.blocks.get(b.name) or b)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)

    def place(self, block, at, tag):
        with self.p.edit("place") as ed:
            e = ed.add(self.s, M.Insert(block.name, at, defn=self.p.blocks[block.name],
                                        attrs={"TAG": tag}))
        return self.s.entities[e.id]

    def test_any_edit_keeps_a_tag_in_capitals(self):
        e = self.place(self.coil, (5.0, 5.0), "cr601")
        self.assertEqual(e.attrs["TAG"], "CR601")
        with self.p.edit("renamed") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="mtr7a")))
        self.assertEqual(self.s.entities[e.id].attrs["TAG"], "MTR7A")
        self.p.undo()
        self.assertEqual(self.s.entities[e.id].attrs["TAG"], "CR601")

    def test_an_arrows_name_stays_as_typed(self):
        a = self.place(self.arrow, (8.0, 5.0), "2007a")
        self.assertEqual(a.attrs["TAG"], "2007a")
        self.assertFalse(M.caps_tagged(a))
        self.assertTrue(M.caps_tagged(self.place(self.coil, (5.0, 7.0), "CR602")))

    def test_typed_in_the_attributes_window(self):
        e = self.place(self.coil, (5.0, 5.0), "CR601")

        def type_tag(dlg):
            box = [x for x in dlg.findChildren(QLineEdit) if x.text() == "CR601"][0]
            box.setText("")
            box.textEdited.emit("")
            box.insert("cr9")
            box.textEdited.emit(box.text())
            self.assertEqual(box.text(), "CR9")             # (in capitals as typed)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", type_tag):
            got = library_panel.attributes_dialog(None, self.win.library, e, self.p, self.s)
        self.assertEqual(got["TAG"], "CR9")

    def test_typed_in_the_properties_panel(self):
        e = self.place(self.coil, (5.0, 5.0), "CR601")
        f = [x for x in props_panel.block_fields(self.win, self.p, self.s, [e])
             if x.key == "TAG"][0]
        with self.p.edit("typed") as ed:
            f.put(ed, self.s, e, "cr605")
        self.assertEqual(self.s.entities[e.id].attrs["TAG"], "CR605")

    def test_read_from_a_file_in_capitals(self):
        e = self.place(self.coil, (5.0, 5.0), "CR601")
        a = self.place(self.arrow, (8.0, 5.0), "2007a")
        d = self.p.to_dict()
        for sd in d["sheets"]:
            for ed in sd["entities"]:
                if ed.get("id") == e.id and ed.get("kind") == "insert":
                    ed["attrs"]["TAG"] = "cr601"
        sheet = M.Sheet.from_dict([sd for sd in d["sheets"] if sd["id"] == self.s.id][0],
                                  self.p.blocks)
        self.assertEqual(sheet.entities[e.id].attrs["TAG"], "CR601")
        self.assertEqual(sheet.entities[a.id].attrs["TAG"], "2007a")

    def test_roman_pages_number_in_capitals(self):
        self.assertEqual(tags.make("CR", "ii", 1), "CRII01")
        self.assertEqual(tags.split("CRII01", "CR", 2), ("ii", 1))


if __name__ == "__main__":
    unittest.main()
