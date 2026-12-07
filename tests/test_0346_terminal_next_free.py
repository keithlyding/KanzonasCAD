"""A terminal takes its strip's lowest free number, and a number typed that the strip already
holds asks: the lowest free one instead, as typed, or cancel (the owner, Dec 7 2026: "I would
like terminal numbers to automatically choose the next one available. If I manually choose one
and it's duplicated, i need to be able to ask or it automatically tell me what the next
available terminal available is"; asked: the lowest free, 1, 2 and 7 used: 3; ask, offering
it)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class TerminalNextFreeTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.asked = []
        self.answer = "free"
        self.win.ask_terminal_taken = lambda name, where, free: \
            self.asked.append((name, where, free)) or self.answer
        # (a Terminal strip TB101, so Insert asks which strip a terminal belongs to)
        self.place("Terminal strip", "1,8")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, typed=None):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.win.library.get("symbol", name), {})
        type_in(self.v, at)
        if typed is not None and self.v.cmd is not None:
            type_in(self.v, typed)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        new = [e for i, e in self.s.entities.items() if i not in before]
        return new[0] if new else None

    def term(self, typed, at="5,5"):
        e = self.place("Terminal", at, typed)
        return None if e is None else (e.attrs.get("TAG"), e.attrs.get("TERM"))

    def test_a_strips_tag_alone_takes_its_lowest_free(self):
        self.assertEqual(self.term("TB902", "5,5"), ("TB902", "1"))
        self.assertEqual(self.term("TB902-7", "5,4"), ("TB902", "7"))
        self.assertEqual(self.term("TB902", "5,3"), ("TB902", "2"))
        self.assertEqual(self.term("tb902", "5,2"), ("TB902", "3"))
        self.assertEqual(self.asked, [])

    def test_a_terminal_of_a_strip_takes_its_lowest_free(self):
        self.assertEqual(self.term("TB101", "5,5"), ("TB101", "1"))
        self.assertEqual(self.term("TB101-7", "5,4"), ("TB101", "7"))
        self.assertEqual(self.term("TB101", "5,3"), ("TB101", "2"))

    def test_a_used_number_asks_and_takes_the_lowest_free(self):
        self.term("TB902-1", "5,5")
        self.term("TB902-2", "5,4")
        self.term("TB902-7", "5,3")
        self.assertEqual(self.term("TB902-7", "5,2"), ("TB902", "3"))
        self.assertEqual(len(self.asked), 1)
        name, where, free = self.asked[0]
        self.assertEqual((name, free), ("TB902-7", "3"))
        self.assertTrue(where.startswith("1-"), where)

    def test_a_used_number_kept_or_cancelled(self):
        self.term("TB101-4", "5,5")
        self.answer = "keep"
        self.assertEqual(self.term("TB101-4", "5,4"), ("TB101", "4"))
        # (cancelled: nothing placed, back at Belongs to, for another number)
        self.answer = None
        n = len(list(self.s.inserts()))
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, "5,3", "TB101-4")
        self.assertIsNotNone(self.v.cmd)
        self.assertEqual(len(list(self.s.inserts())), n)
        self.answer = "free"
        type_in(self.v, "TB101-4")
        self.assertEqual(len(list(self.s.inserts())), n + 1)
        self.assertEqual(list(self.s.inserts())[-1].attrs["TERM"], "1")

    def test_typed_in_the_attributes_window(self):
        self.term("TB902-1", "5,5")
        self.term("TB902-3", "5,4")
        t = [e for e in self.s.inserts() if e.attrs.get("TERM") == "3"][0]
        changes = self.win.attribute_changes(self.p, self.s, t, dict(t.attrs, TERM="1"), {})
        self.assertEqual([e.attrs["TERM"] for _s, e in changes], ["2"])
        self.answer = None
        self.assertEqual(self.win.attribute_changes(self.p, self.s, t, dict(t.attrs, TERM="1"),
                                                    {}), [])
        # (its own number again, or another field: nothing asked)
        n = len(self.asked)
        self.win.attribute_changes(self.p, self.s, t, dict(t.attrs, DESC1="spare"), {})
        self.assertEqual(len(self.asked), n)

    def test_a_footprint_number_is_not_a_schematic_ones(self):
        """A strip's footprints are numbered apart from its schematic terminals (a terminal
        and its footprint share a number: how they are matched)."""
        self.term("TB902-1", "5,5")
        fp = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        with self.p.edit("fp") as ed:
            ed.block(fp)
            f = ed.add(self.s, M.Insert(fp.name, (9.0, 5.0), 0.0, 1.0, False, {},
                                        self.p.blocks[fp.name], 0.1))
        f = self.s.entities[f.id]
        changes = self.win.attribute_changes(self.p, self.s, f, dict(f.attrs, TAG="TB902-1"), {})
        self.assertEqual([e.attrs["TERM"] for _s, e in changes], ["1"])
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
