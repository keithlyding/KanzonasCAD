"""Device tags following their pages keep their counts when every page after a new one moves
up by one: a tag about to move doesn't take its count from the one coming onto its page (the
sweep, 0.33, seed 7208: page 27's K2702 found page 28's K2802 not yet moved and became
K2801)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags as tags_mod


class KeepCountsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        d = M.BlockDef("Relay", "symbol", [M.Circle((0, 0), 0.2)],
                       pins=[{"name": "A1", "pos": (0.0, 0.2)}], prefix="CR",
                       tag_pos=(0.0, 0.5), role="device")
        self.pages = [self.p.sheets[0]] + [self.p.make_sheet("P%d" % i, "schematic")
                                          for i in (2, 3)]
        self.relays = {}
        with self.p.edit("x") as ed:
            for s in self.pages[1:]:
                ed.add_sheet(s)
            ed.block(d)
            defn = self.p.blocks["Relay"]
            for s in self.pages:
                for x in (2.0, 4.0):
                    e = ed.add(s, M.Insert("Relay", (x, 3.0), defn=defn,
                                           attrs=tags_mod.new_attrs(self.p, s, defn, {})))
                    self.relays.setdefault(s.id, []).append(e.id)
        # (the first of each page's relays erased: each page's second keeps its 02)
        with self.p.edit("erase") as ed:
            for s in self.pages:
                ed.remove(s, self.relays[s.id][0])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def tags(self):
        return [s.entities[self.relays[s.id][1]].attrs.get("TAG") for s in self.pages]

    def test_every_page_moved_up_keeps_its_counts(self):
        self.assertEqual(self.tags(), ["CR102", "CR202", "CR302"])
        with self.p.edit("Add sheet") as ed:
            ed.add_sheet(self.p.make_sheet("Before", "schematic"), 0)
        self.assertEqual(self.tags(), ["CR202", "CR302", "CR402"])
        self.p.undo()
        self.assertEqual(self.tags(), ["CR102", "CR202", "CR302"])


if __name__ == "__main__":
    unittest.main()
