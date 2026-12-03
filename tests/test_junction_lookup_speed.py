"""A strip's terminal on no wire junction is passed over without asking the sheet's index
(wires.on_junction): the Terminal strips window looks up every terminal of the project as it
opens, and 0.31.17's AppImage self-test opened it in 0.58 s against its 0.5 s budget."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wires


class JunctionLookupTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        self.term = self.win.library.get("symbol", "Terminal")
        self.p.blocks[self.term.name] = self.term

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal_at(self, x, y):
        """A Terminal whose middle is at (x, y)."""
        t = M.Insert(self.term.name, (0.0, 0.0), defn=self.term,
                     attrs={"TAG": "TB1", "TERM": "1"})
        m = wires.terminal_middle(t)
        return t.copy(pos=(x - m[0], y - m[1]))

    def tee(self, x, y):
        with self.p.edit("tee") as ed:
            ed.add(self.s, M.Wire([(x - 2.0, y), (x + 2.0, y)]))
            ed.add(self.s, M.Wire([(x, y), (x, y - 3.0)]))

    def test_a_terminal_off_every_wire_end_asks_nothing(self):
        self.tee(5.0, 8.0)
        with self.p.edit("a wire through it") as ed:
            ed.add(self.s, M.Wire([(0.0, 3.0), (10.0, 3.0)]))
        asked = []
        real = self.s.query_point
        self.s.query_point = lambda *a, **k: asked.append(a) or real(*a, **k)
        try:
            self.assertIsNone(wires.on_junction(self.s, self.terminal_at(4.0, 3.0)))
            self.assertEqual(asked, [])
            # (one on the tee is still found, through the index)
            got = wires.on_junction(self.s, self.terminal_at(5.0, 8.0))
            self.assertIsNotNone(got)
            self.assertNotEqual(asked, [])
        finally:
            del self.s.query_point

    def test_junctions_beside_a_cell_edge_and_after_an_edit(self):
        # (points a hair either side of the wire-end cells' edges, within the tolerance)
        for x, y in ((3.0001, 6.0001), (2.99999999, 5.00000001), (7.0 + 9.999e-5, 4.0)):
            self.tee(x, y)
            near = (x + 0.9 * wires.TOL, y - 0.9 * wires.TOL)
            self.assertIsNotNone(wires.on_junction(self.s, self.terminal_at(*near)), (x, y))
            self.assertIsNone(wires.on_junction(self.s, self.terminal_at(x + 0.01, y)), (x, y))
        # (a tee drawn later is found: the wire ends are kept per sheet version)
        t = self.terminal_at(9.0, 9.0)
        self.assertIsNone(wires.on_junction(self.s, t))
        self.tee(9.0, 9.0)
        self.assertIsNotNone(wires.on_junction(self.s, t))


if __name__ == "__main__":
    unittest.main()
