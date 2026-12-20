"""A terminal tagged with a strip's tag alone gets the strip's next number (the owner, Dec 2
2026: "I inserted a terminal manually and labeled it TB901. But even though 1-10 was already
used, it didn't automatically give it 11, nor even ask"): its lowest free one since 0.34.6."""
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

    def test_a_new_strips_tag_takes_1(self):
        """(0.34.6, the owner, Dec 7 2026: "I would like terminal numbers to automatically
        choose the next one available": a strip's tag with no terminals yet, TB977, is terminal
        1 of it; until then it stayed a tag with no number) A dash or a word stays as typed."""
        self.assertEqual(self.typed("TB977")["TERM"], "1")
        self.assertNotIn("TERM", self.typed("TB977-A"))
        self.assertNotIn("TERM", self.typed("SPARE"))

    def test_the_lowest_free_number(self):
        """(0.34.6, the owner: 1, 2 and 7 used, the next is 3: gaps filled first)"""
        with self.p.edit("gap") as ed:
            for e in list(self.s.inserts()):
                if e.attrs.get("TERM") == "4":
                    ed.remove(self.s, e.id)
        self.assertEqual(self.typed("TB901")["TERM"], "4")

    def test_through_the_attributes_window(self):
        cur = self.s.entities[self.new.id]
        changes = self.win.attribute_changes(self.p, self.s, cur, dict(cur.attrs, TAG="TB901"),
                                             {})
        with self.p.edit("Attributes") as ed:
            for sh, e in changes:
                ed.change(sh, e)
        self.assertEqual(self.s.entities[self.new.id].attrs.get("TERM"), "11")

    def test_a_tag_not_typed_again_keeps_its_number(self):
        """(the sweep, 0.40, seed 13906, step 809: a terminal tagged 484.75,-242, number 2,
        given torque specs in its attributes window, became 484.75, number 242; one tagged
        TB901-3 with no number of its own asked about TB901's 3) Its tag as it was: its
        number and tag kept, nothing asked; typed anew, read as strip and number still."""
        from kanzonascad import torque
        with self.p.edit("tags") as ed:
            a = ed.add(self.s, M.Insert(self.term.name, (8.0, 5.0), 0.0, 1.0, False,
                                        {"TAG": "484.75,-242", "TERM": "2"},
                                        self.p.blocks[self.term.name], 0.1))
            b = ed.add(self.s, M.Insert(self.term.name, (8.0, 4.0), 0.0, 1.0, False,
                                        {"TAG": "TB901-3"}, self.p.blocks[self.term.name], 0.1))
        rows = [{"pins": "", "min": 0.5, "max": None, "unit": "Nm", "note": ""}]
        for e in (a, b):
            cur = self.s.entities[e.id]
            got = self.win.attribute_changes(self.p, self.s, cur, torque.written(cur.attrs, rows),
                                             {})
            self.assertEqual(len(got), 1)
            self.assertEqual({k: v for k, v in got[0][1].attrs.items() if k != torque.KEY},
                             cur.attrs)
        self.assertEqual(self.typed("TB901-15")["TERM"], "15")


if __name__ == "__main__":
    unittest.main()
