"""A device cut and pasted onto another page takes that page in its tag at once, unless its
tag was typed (as a page renumbered does, tags.sync_pages). The sweep, 0.38, seed 11103, step
2939: an M12 connector cut on page 43 and pasted on page 12 kept X4303 there, and the next
change to any sheet's settings (its numbering order) renamed it X1203."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import tags


class CutPastePageTagTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.a = self.v.sheet()
        with self.p.edit("page 2") as ed:
            self.b = ed.add_sheet(M.Sheet())
        coil = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("coils") as ed:
            ed.block(coil)
            self.coils = [ed.add(self.a, M.Insert(
                coil.name, (4.0, 6.0 - i), defn=self.p.blocks[coil.name],
                attrs=tags.new_attrs(self.p, self.a, coil, {}))) for i in range(2)]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def move_to_page_2(self, coil):
        self.v.set_selection({coil.id})
        self.assertTrue(self.win.copy_clip(cut=True))
        self.v.run(C.EraseCmd)
        self.v.show_sheet(self.b.id)
        self.win.paste()
        QTest.keyClick(self.v, Qt.Key_Return)
        return [e for e in self.b.inserts() if e.block == coil.block]

    def test_automatic_tag_follows_the_page(self):
        tag = self.a.entities[self.coils[1].id].attrs["TAG"]
        self.assertTrue(tag.startswith("CR1"), tag)
        got = self.move_to_page_2(self.a.entities[self.coils[1].id])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].attrs["TAG"], "CR2" + tag[3:])
        self.assertEqual(got[0].attrs.get("DEV"), self.coils[1].attrs.get("DEV"))

    def test_typed_tag_is_kept(self):
        c = self.a.entities[self.coils[0].id]
        with self.p.edit("typed") as ed:
            ed.change(self.a, c.copy(attrs=dict(c.attrs, TAG="CR150", TAG_LOCK="1")))
        got = self.move_to_page_2(self.a.entities[c.id])
        self.assertEqual([e.attrs["TAG"] for e in got], ["CR150"])


if __name__ == "__main__":
    unittest.main()
