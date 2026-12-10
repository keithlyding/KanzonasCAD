"""Pin numbers when a contact's block has its pins renamed (0.36.1; the owner, Dec 10 2026:
"Any tag with overwritten numbers should keep their overwritten numbers. But yes, setting
should sit with each block"): copies numbered by the program (13-14, 21-22, 95-96...) show the
block's new pin names; numbers typed (marked when typed, or of a making the program never
gives) are kept. Undo puts the numbers back."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import pinnumbers as PN
from kanzonascad import tags


class PinsFollowBlockTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = p = self.v.project
        self.s = s = self.v.sheet()
        lib = self.win.library
        with p.edit("blocks") as ed:
            for n in ("Relay coil", "Contact NO"):
                ed.block(p.blocks.get(n) or lib.get("symbol", n))
            d = p.blocks["Relay coil"]
            self.cr = ed.add(s, M.Insert("Relay coil", (5, 5), defn=d,
                                         attrs=tags.new_attrs(p, s, d, {})))
        self.given = self.place((7, 8))
        self.typed = self.place((8, 8))
        self.odd = self.place((9, 8))
        with p.edit("Pin numbers") as ed:
            e = s.entities[self.typed.id]
            ed.change(s, e.copy(attrs=PN.typed(e.attrs, ["63", "64"])))
            e = s.entities[self.odd.id]
            ed.change(s, e.copy(attrs=PN.with_numbers(e.attrs, ["A1", "A2"])))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, at):
        d = self.p.blocks["Contact NO"]
        with self.p.edit("Insert") as ed:
            e = ed.add(self.s, M.Insert("Contact NO", at, defn=d,
                                        attrs=tags.link_attrs({}, self.cr)))
        return self.s.entities[e.id]

    def nums(self, e):
        return PN.numbers(self.s.entities[e.id])

    def rename_pins(self, names):
        d = self.p.blocks["Contact NO"]
        new = M.BlockDef.from_dict(d.to_dict())
        new.pins = [dict(q, name=n) for q, n in zip(new.pins, names)]
        with self.p.edit("Block properties") as ed:
            ed.block(new)

    def test_given_numbers_follow_the_block_typed_ones_stay(self):
        self.assertTrue(PN.given(self.s.entities[self.given.id]))
        self.assertFalse(PN.given(self.s.entities[self.typed.id]))
        self.assertFalse(PN.given(self.s.entities[self.odd.id]))
        before = [self.nums(e) for e in (self.given, self.typed, self.odd)]
        self.rename_pins(["X1", "X2"])
        self.assertEqual(self.nums(self.given), ["X1", "X2"])
        self.assertEqual(self.nums(self.typed), ["63", "64"])
        self.assertEqual(self.nums(self.odd), ["A1", "A2"])
        self.p.undo()
        self.assertEqual([self.nums(e) for e in (self.given, self.typed, self.odd)], before)

    def test_the_same_pin_names_leave_every_copy_alone(self):
        before = [self.nums(e) for e in (self.given, self.typed, self.odd)]
        self.rename_pins([q["name"] for q in self.p.blocks["Contact NO"].pins])
        self.assertEqual([self.nums(e) for e in (self.given, self.typed, self.odd)], before)

    def test_typing_marks_and_blanking_unmarks(self):
        a = PN.typed({}, ["13", "14"])
        self.assertEqual(a.get(PN.TYPED), "1")
        self.assertNotIn(PN.TYPED, PN.typed(a, []))
        self.assertEqual(PN.typed(a, ["13", "14"]).get(PN.TYPED), "1")


if __name__ == "__main__":
    unittest.main()
