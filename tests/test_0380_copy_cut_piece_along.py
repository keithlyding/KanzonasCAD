"""A copy refused when a piece of a copied wire lies along a wire already there, also when a
copied symbol cut that copied wire in two (the long battery, 0.38, seed 9933: a wire copied
with a terminal that landed on it; the piece the terminal cut off was a new wire, never
checked, and it lay 0.25" along wire 1007-1)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class CopyCutPieceAlongTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        term = self.win.library.get("symbol", "Terminal")
        with self.p.edit("drawing") as ed:
            ed.block(term)
            self.loop = ed.add(self.s, M.Wire([(232.25, 34.0), (232.5, 34.0), (232.5, 35.5),
                                               (230.25, 35.5), (230.25, 34.0)]))
            self.run = ed.add(self.s, M.Wire([(232.25, 34.5), (235.25, 34.5)]))
            self.term = ed.add(self.s, M.Insert(term.name, (230.25, 34.5), 90.0, 1.0, False,
                                                {"TAG": "TB1", "TERM": "1"},
                                                self.p.blocks[term.name], 0.1))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_refused_and_said_why(self):
        had = set(self.s.entities)
        n = len(self.p.undo_stack)
        msgs = []
        self.v.messaged.connect(msgs.append)
        self.v.set_selection({self.loop.id, self.term.id})
        self.v.run(C.CopyCmd)
        self.v.input_text("232,34")
        self.v.input_text("232.5,34.5")
        self.assertEqual([i for i in self.s.entities if i not in had], [])
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertTrue(any("would lie on top of" in m for m in msgs), msgs)


if __name__ == "__main__":
    unittest.main()
