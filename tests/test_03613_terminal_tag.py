"""A terminal's Tag in the Properties panel (the owner, Dec 11 2026, several terminals of
TB1902 selected: "Why isn't tag name on here? I need to mass change the TB, and I can only
double click on each one"): a schematic terminal shows its strip's tag as Tag (no longer only
Belongs to), and a strip's tag typed there moves every terminal selected to that strip in one
step, linked to its Terminal strip symbol, each keeping its number unless that strip has it
already (then the strip's lowest free number)."""
import unittest

from kanzonascad import model as M
from kanzonascad import tags
from tests.test_025_properties_panel import Base


class TerminalTagTest(Base):
    def setUp(self):
        super().setUp()
        self.strip = self.win.library.get("symbol", "Terminal strip")
        with self.p.edit("strip block") as ed:
            ed.block(self.strip)
        self.tb1 = self.strip_of("TB1901", (1, 9))
        self.tb2 = self.strip_of("TB1902", (3, 9))

    def strip_of(self, tag, at):
        with self.p.edit("strip") as ed:
            return ed.add(self.s, M.Insert(
                self.strip.name, at, defn=self.p.blocks[self.strip.name],
                attrs=tags.new_attrs(self.p, self.s, self.strip, {"TAG": tag})))

    def terminal(self, strip, num, y):
        return self.add(self.term, (6, y), attrs={"TAG": strip.attrs["TAG"], "TERM": num,
                                                  "PARENT": strip.attrs["DEV"]})

    def test_terminals_moved_to_another_strip_at_once(self):
        a, b, c = (self.terminal(self.tb2, n, y) for n, y in (("1", 1), ("3", 2), ("4", 3)))
        self.terminal(self.tb1, "3", 5)                 # (TB1901 has a 3 already)
        self.win.properties()
        self.select(a, b, c)
        self.assertEqual(self.w("TAG").text(), "TB1902")
        self.assertNotIn("parent", self.win.props_panel.widgets)
        n = len(self.p.undo_stack)
        self.type("TAG", "tb1901")
        got = [self.s.entities[e.id].attrs for e in (a, b, c)]
        self.assertEqual([g["TAG"] for g in got], ["TB1901"] * 3)
        self.assertEqual([g["PARENT"] for g in got], [self.tb1.attrs["DEV"]] * 3)
        self.assertEqual([g["TERM"] for g in got], ["1", "2", "4"])
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual([self.s.entities[e.id].attrs["TAG"] for e in (a, b, c)],
                         ["TB1902"] * 3)

    def test_one_keeping_its_free_number_keeps_it_whatever_the_order(self):
        # (TB1901 has 1, 2 and 3: moved with a 3, first, a 4 keeps its 4 and the 3 takes the
        # next free number after it, 5; it took 4 first, and the 4 was given 6. The sweep,
        # 0.37, seed 10212, step 364)
        for n, y in (("1", 5), ("2", 6), ("3", 7)):
            self.terminal(self.tb1, n, y)
        a = self.terminal(self.tb2, "3", 1)
        b = self.terminal(self.tb2, "4", 2)
        self.win.properties()
        self.select(a, b)
        self.type("TAG", "TB1901")
        self.assertEqual([self.s.entities[e.id].attrs["TERM"] for e in (a, b)], ["5", "4"])

    def test_several_needing_new_numbers_are_all_moved(self):
        # (two whose numbers the strip holds, and one keeping its own: all three moved, the
        # two given the free numbers after it. Sorting them by the terminals holding their
        # numbers compared terminals and stopped the step, and none moved; the sweep, 0.37,
        # seed 10212, step 364)
        for n, y in (("1", 5), ("2", 6), ("3", 7)):
            self.terminal(self.tb1, n, y)
        a = self.terminal(self.tb2, "4", 1)
        b = self.terminal(self.tb2, "2", 2)
        c = self.terminal(self.tb2, "3", 3)
        self.win.properties()
        self.select(a, b, c)
        self.type("TAG", "tb1901")
        got = [self.s.entities[e.id].attrs for e in (a, b, c)]
        self.assertEqual([g["TAG"] for g in got], ["TB1901"] * 3)
        self.assertEqual([g["TERM"] for g in got], ["4", "5", "6"])

    def test_two_moved_with_one_number_leave_a_third_its_own(self):
        # (1, 2, 3 and a second 2 moved to an empty strip: the second 2 takes the next free
        # number after them, 4, and the 3 keeps its 3; it took 3 first, and the 3 was given
        # 4. The sweep, 0.37, seed 10312, step 2162)
        a = self.terminal(self.tb2, "1", 1)
        b = self.terminal(self.tb2, "2", 2)
        c = self.terminal(self.tb2, "2", 3)
        d = self.terminal(self.tb2, "3", 4)
        self.win.properties()
        self.select(a, b, c, d)
        self.type("TAG", "TB1950")
        self.assertEqual([self.s.entities[e.id].attrs["TERM"] for e in (a, b, c, d)],
                         ["1", "2", "4", "3"])

    def test_a_strip_with_no_strip_symbol(self):
        a = self.terminal(self.tb2, "1", 1)
        self.win.properties()
        self.select(a)
        self.type("TAG", "TB1950")
        got = self.s.entities[a.id].attrs
        self.assertEqual((got["TAG"], got["TERM"]), ("TB1950", "1"))
        self.assertNotIn("PARENT", got)

    def test_a_contact_still_belongs_to_its_device(self):
        coil = self.add(self.coil, (2, 2), attrs=tags.new_attrs(self.p, self.s, self.coil,
                                                                {"TAG": "CR1"}))
        no = self.win.library.get("symbol", "Contact NO")
        with self.p.edit("block") as ed:
            ed.block(no)
        k = self.add(no, (4, 2), attrs={"TAG": "CR1", "PARENT": coil.attrs["DEV"]})
        self.win.properties()
        self.select(k)
        self.assertIn("parent", self.win.props_panel.widgets)
        self.assertNotIn("TAG", self.win.props_panel.widgets)


if __name__ == "__main__":
    unittest.main()
