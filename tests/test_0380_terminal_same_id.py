"""A terminal moved to a strip in the Properties panel keeps clear of the strip's numbers
on every sheet, a terminal on another sheet with the same id included: ids are a sheet's
own. The long battery, 0.38, seed 11112, step 789: terminal 104 moved to TB1 took number 4,
held on TB1 by sheet Slot 5's terminal 104, and TB1 had two terminals 4."""
import unittest

from kanzonascad import model as M
from kanzonascad import strips, tags
from tests.test_025_properties_panel import Base


class SameIdOtherSheetTest(Base):
    def setUp(self):
        super().setUp()
        with self.p.edit("sheet") as ed:
            self.other = ed.add_sheet(M.Sheet())   # (first: a new page renames page tags)
        strip = self.win.library.get("symbol", "Terminal strip")
        with self.p.edit("strips") as ed:
            ed.block(strip)
            self.tb1, self.tb2 = (ed.add(self.s, M.Insert(
                strip.name, at, defn=self.p.blocks[strip.name],
                attrs=tags.new_attrs(self.p, self.s, strip, {"TAG": tag})))
                for tag, at in (("TB1901", (1, 9)), ("TB1902", (3, 9))))

    def terminal(self, strip, num, y):
        return self.add(self.term, (6, y), attrs={"TAG": strip.attrs["TAG"], "TERM": num,
                                                  "PARENT": strip.attrs["DEV"]})

    def other_terminal(self, eid, strip, num):
        """A terminal on the other sheet, of id eid."""
        with self.p.edit("other") as ed:
            ed.add(self.other, M.Insert(
                self.term.name, (6, 1), defn=self.p.blocks[self.term.name], id=eid,
                attrs={"TAG": strip.attrs["TAG"], "TERM": num, "PARENT": strip.attrs["DEV"]}))
        return self.other.entities[eid]

    def test_moved_terminal_skips_a_number_held_by_the_same_id_elsewhere(self):
        a = self.terminal(self.tb2, "4", 1)
        b = self.other_terminal(a.id, self.tb1, "4")
        self.assertEqual(strips.held(self.p, False, "TB1901"), {"4": [(self.other, b)]})
        self.win.properties()
        self.select(a)
        self.type("TAG", "TB1901")
        self.assertEqual(self.s.entities[a.id].attrs["TAG"], "TB1901")
        self.assertEqual(self.s.entities[a.id].attrs["TERM"], "1")
        self.assertEqual(self.other.entities[a.id].attrs["TERM"], "4")

    def test_held_leaves_out_only_the_terminal_itself(self):
        a = self.terminal(self.tb1, "2", 1)
        b = self.other_terminal(a.id, self.tb1, "4")
        mine = self.s.entities[a.id]
        self.assertEqual(strips.held(self.p, False, "TB1901", mine), {"4": [(self.other, b)]})
        self.assertEqual(sorted(strips.held(self.p, False, "TB1901", (self.s, a.id))), ["4"])
        self.assertEqual(sorted(strips.held(self.p, False, "TB1901", (self.other, a.id))),
                         ["2"])
        self.assertEqual(strips.free_number(self.p, False, "TB1901", mine), "1")
        self.assertEqual(strips.number_taken(self.p, False, "TB1901", "4", mine),
                         [(self.other, b)])


if __name__ == "__main__":
    unittest.main()
