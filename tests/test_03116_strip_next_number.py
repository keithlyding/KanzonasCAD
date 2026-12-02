"""A terminal tagged with a strip's tag alone gets the strip's next number (the owner, Dec 2
2026: "I inserted a terminal manually and labeled it TB901. But even though 1-10 was already
used, it didn't automatically give it 11, nor even ask")."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import strips


class StripNextNumberTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.term = self.win.library.get("symbol", "Terminal")
        with self.p.edit("terminals") as ed:
            ed.block(self.term)
            for i in range(10):
                ed.add(self.s, M.Insert(self.term.name, (2.0, 9.0 - 0.5 * i), 0.0, 1.0, False,
                                        {"TAG": "TB901", "TERM": str(i + 1)},
                                        self.p.blocks[self.term.name], 0.1))
            self.new = ed.add(self.s, M.Insert(self.term.name, (6.0, 5.0), 0.0, 1.0, False,
                                               {}, self.p.blocks[self.term.name], 0.1))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def typed(self, tag, **more):
        cur = self.s.entities[self.new.id]
        return strips.typed_terminal(self.p, cur, dict(cur.attrs, TAG=tag, **more))

    def test_the_strips_next_number(self):
        got = self.typed("TB901")
        self.assertEqual((got["TAG"], got["TERM"]), ("TB901", "11"))
        self.assertEqual(self.typed("tb901")["TERM"], "11")

    def test_a_number_typed_is_kept(self):
        self.assertEqual(self.typed("TB901", TERM="4")["TERM"], "4")
        got = self.typed("TB901-15")
        self.assertEqual((got["TAG"], got["TERM"]), ("TB901", "15"))

    def test_no_such_strip_left_as_typed(self):
        self.assertNotIn("TERM", self.typed("TB977"))

    def test_through_the_attributes_window(self):
        cur = self.s.entities[self.new.id]
        changes = self.win.attribute_changes(self.p, self.s, cur, dict(cur.attrs, TAG="TB901"),
                                             {})
        with self.p.edit("Attributes") as ed:
            for sh, e in changes:
                ed.change(sh, e)
        self.assertEqual(self.s.entities[self.new.id].attrs.get("TERM"), "11")


if __name__ == "__main__":
    unittest.main()
