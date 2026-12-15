"""Cut a source arrow, then Paste it back (a move): its name, and its wires' number, are what
they were (the long battery, 0.38, seed 10908: Source arrow 1126 cut, the wire on its
Destination arrow 1126 renumbered 1024 while it was gone; pasted back, the two wires were one
again, numbering kept 1024 and the source followed it, so the pair was 1024)."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class CutSourceArrowTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        src, dst = lib.get("symbol", "Source arrow"), lib.get("symbol", "Destination arrow")
        with self.p.edit("drawing") as ed:
            ed.block(src)
            ed.block(dst)
            # (wires before the pair in the numbering order, so a wire left alone takes a
            # count of its own)
            self.early = [ed.add(self.s, M.Wire([(1.0, 9.0 - i), (2.0, 9.0 - i)]))
                          for i in range(3)]
            # (the source first in the order, above; the destination below it, its wire of
            # two pieces drawn first: alone, it takes a count of its own, and its number is
            # the first the pair's wires show when they are one again)
            ed.add(self.s, M.Wire([(3.0, 2.0), (4.0, 2.0)]))
            ed.add(self.s, M.Wire([(4.0, 2.0), (5.0, 2.0)]))
            self.dst = ed.add(self.s, M.Insert(dst.name, (3.0, 2.0), 0.0, 1.0, False, {},
                                               self.p.blocks[dst.name], 0.1))
            self.wsrc = ed.add(self.s, M.Wire([(6.0, 6.0), (8.0, 6.0)]))
            self.src = ed.add(self.s, M.Insert(src.name, (8.0, 6.0), 0.0, 1.0, False, {},
                                               self.p.blocks[src.name], 0.1))
        name = self.s.entities[self.src.id].attrs.get("TAG")
        with self.p.edit("pair") as ed:
            d = self.s.entities[self.dst.id]
            ed.change(self.s, d.copy(attrs=dict(d.attrs, TAG=name)))
        # (a count free before the pair's: the destination's wire, alone, takes it)
        with self.p.edit("gap") as ed:
            ed.remove(self.s, self.early[1].id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def names(self):
        arrows = sorted((e.block, e.attrs.get("TAG")) for e in self.s.inserts()
                        if e.block in ("Source arrow", "Destination arrow"))
        return arrows, sorted(w.num for w in self.s.wires())

    def test_cut_and_pasted_back(self):
        before = self.names()
        self.assertTrue(before[0][0][1] and before[0][0][1] == before[0][1][1], before)
        self.v.set_selection({self.src.id})
        self.assertTrue(self.win.copy_clip(cut=True))
        self.v.run(C.EraseCmd)
        self.win.paste()
        QTest.keyClick(self.v, Qt.Key_Return)
        self.assertEqual(self.names(), before)


if __name__ == "__main__":
    unittest.main()
