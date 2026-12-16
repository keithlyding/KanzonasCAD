"""Numbering goes line by line, as AutoCAD Electrical (the owner, Dec 12 2026: "Just change it
... Make sure you give a big warning that it may change tag numbers"): across then down is from
the top, then from the left, zones not counted (up to 0.37.4 zone by zone, so a wire starting
in the next zone over, higher up, came after one lower down in the first zone). Down then
across goes down each ladder rung by rung, then the next ladder (asked: "However Autocad
electrical does it")."""
import unittest

from tests.util import window

from kanzonascad import model as M
from kanzonascad import tags
from kanzonascad import wirenums


class LineByLineTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.coil = self.win.library.get("symbol", "Relay coil")
        self.s = self.v.sheet()
        with self.p.edit("block") as ed:
            ed.block(self.coil)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def coils(self, spots):
        out = {}
        with self.p.edit("coils") as ed:
            for name, q in spots.items():
                out[name] = ed.add(self.s, M.Insert(
                    self.coil.name, q, defn=self.p.blocks[self.coil.name],
                    attrs={"TAG": "CR?", "DEV": "d" + name})).id
        return out

    def by_count(self, devs):
        with self.p.edit("Renumber sheet") as ed:
            tags.renumber_sheet(ed, self.p, self.s)
        count = {n: tags.split(self.s.entities[i].attrs["TAG"], "CR", tags.digits(self.p))[1]
                 for n, i in devs.items()}
        return sorted(count, key=count.get)

    def test_across_goes_by_height_not_by_zone(self):
        # (the same zone row of an ANSI B sheet: "low" in its first column, "high" a little
        # higher in the second)
        x0, y0, x1, y1 = self.s.layout_zone_frame()
        col = (x1 - x0) / self.s.cols
        low = (x0 + col * 0.8, 6.0)
        high = (x0 + col * 1.2, 6.3)
        self.assertEqual(self.s.zone_at(*low)[0], self.s.zone_at(*high)[0])
        self.assertNotEqual(self.s.zone_at(*low)[1], self.s.zone_at(*high)[1])
        devs = self.coils({"low": low, "high": high})
        self.assertEqual(self.by_count(devs), ["high", "low"])
        # (and wires: the one starting higher, in the next zone, numbered first)
        with self.p.edit("wires") as ed:
            wl = ed.add(self.s, M.Wire([(low[0] - 0.5, 4.0), (low[0], 4.0)]))
            wh = ed.add(self.s, M.Wire([(high[0] - 0.1, 4.25), (high[0] + 0.5, 4.25)]))
        with self.p.edit("Renumber sheet") as ed:
            wirenums.sync(ed, self.p, renumber=self.s)
        n = {w.id: wirenums.split(w.num, wirenums.digits(self.p))[1] for w in self.s.wires()}
        self.assertLess(n[wh.id], n[wl.id])

    def test_one_line_reads_left_to_right(self):
        devs = self.coils({"c": (9.0, 6.0), "a": (2.0, 6.0), "b": (5.0, 6.0)})
        self.assertEqual(self.by_count(devs), ["a", "b", "c"])

    def test_down_goes_rung_by_rung_down_each_ladder(self):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "down"})
        # (one ladder across two zone columns: rung by rung, left to right on each; a second
        # ladder to its right after it)
        with self.p.edit("ladders") as ed:
            ed.add(self.s, M.Ladder((1.5, 9.0), (6.5, 9.0), rungs=8, spacing=0.5))
            ed.add(self.s, M.Ladder((8.5, 9.0), (13.5, 9.0), rungs=8, spacing=0.5))
        devs = self.coils({"r1_right": (5.5, 9.0), "r1_left": (2.5, 9.0),
                           "r2_left": (2.5, 8.5), "r2_right": (5.5, 8.5),
                           "next_r1": (10.0, 9.0)})
        self.assertEqual(self.by_count(devs),
                         ["r1_left", "r1_right", "r2_left", "r2_right", "next_r1"])

    def test_one_over_the_other_on_a_rung_the_higher_first(self):
        # (the sweep, 0.39, seed 12810, step 767: devices stacked at one place along a rung
        # were numbered in the order they happened to be in, bottom first after an undo; the
        # higher first, whichever was drawn first)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "down"})
        with self.p.edit("ladders") as ed:
            ed.add(self.s, M.Ladder((1.5, 9.0), (6.5, 9.0), rungs=8, spacing=0.5))
        for spots in ({"low": (2.5, 8.9), "high": (2.5, 9.2)},
                      {"high": (4.5, 9.2), "low": (4.5, 8.9)}):
            for e in list(self.s.inserts()):
                with self.p.edit("clear") as ed:
                    ed.remove(self.s, e.id)
            devs = self.coils(spots)
            self.assertEqual(self.by_count(devs), ["high", "low"], spots)

    def test_down_without_a_ladder_goes_down_each_column(self):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "down"})
        devs = self.coils({"tr": (13.0, 9.0), "bl": (3.0, 2.0), "tl": (3.0, 9.0)})
        self.assertEqual(self.by_count(devs), ["tl", "bl", "tr"])


if __name__ == "__main__":
    unittest.main()
