"""A cable carried to another sheet by source and destination arrows (the owner, Dec 13 2026:
"I want to be able to do source and destinations, but I also want the cable with Hatch in all
the information on it"; asked: one jacket on each page the cable is on, showing its name, its
type and the locations it runs between; on the page it arrives, the arrow first, then the
jacket, then Fan in/out from there)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import model as M
from kanzonascad import pull
from kanzonascad import wirenums
from kanzonascad import xrefs


class CableArrowsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s1 = self.v.sheet()
        self.s1.location = "MCP"
        self.s2 = self.p.make_sheet("Field")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(self.s2, 1)
        self.s2.location = "FIELD"
        self.lt = self.win.library.get("symbol", "Pilot light")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def lights(self, s, tag, x0=2.0, x1=6.0, ys=(8.0, 7.5, 7.0)):
        out = []
        with self.p.edit("lights") as ed:
            d = M.ensure_block(ed, self.p, M.project_block(self.p, self.lt.name, "symbol")
                               or self.lt)
            for i, y in enumerate(ys):
                ins = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": "%s%d" % (tag, i)},
                               d)
                q = max((pp for _n, pp in ins.pin_points()), key=lambda pp: pp[0])
                ed.add(s, ins.copy(pos=(x0 - q[0], y - q[1])))
                out.append(ed.add(s, M.Wire([(x0, y), (x1, y)])))
        return out

    def fan(self, ws, at, cable):
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.FanCmd)
        type_in(self.v, "%r,%r" % at)
        type_in(self.v, cable)
        self.assertIsNone(self.v.cmd)

    def carry(self):
        """W101 fanned in on the MCP's sheet, carried by arrows to the field's sheet, fanned
        out there from the jacket its destination brought."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        end = (8.0 + fans.JACKET_L + fans.TAIL, 7.5)
        self.v.run(C.SignalArrowsCmd)
        self.v.cmd.pick(end)
        self.assertEqual(self.v.cmd.src_cable[0], "W101")
        self.v.show_sheet(self.s2.id)
        self.v.cmd.pick((10.0, 5.0))
        self.v.cmd.enter()
        js = [e for e in self.s2.inserts() if fans.is_jacket(e)]
        self.assertEqual(len(js), 1)
        q = max(fans.jacket_ends(js[0]), key=lambda x: x[0])
        # (the conductors on this sheet coming in from the right)
        ws = self.lights(self.s2, "LTB", 16.0, 13.0)
        self.fan(ws, q, "W101")
        return q

    def test_the_arrows_take_the_cable_and_show_each_other(self):
        self.carry()
        arrows = {e.block: (s, e) for s in self.p.sheets for e in s.inserts()
                  if e.block in wirenums.ARROWS}
        self.assertEqual(sorted(arrows), sorted(wirenums.ARROWS))
        for s, e in arrows.values():
            self.assertEqual(e.attrs["TAG"], "W101")
        texts = {s.id: [t for _x, _y, t, *_r in xrefs.live(self.p, s)] for s in self.p.sheets}
        src_s, src = arrows["Source arrow"]
        dst_s, dst = arrows["Destination arrow"]
        self.assertIn("W101 / %s" % self.p.zone_text(dst_s, *dst.pos), texts[src_s.id])
        self.assertIn("W101 / %s" % self.p.zone_text(src_s, *src.pos), texts[dst_s.id])
        # (where the source goes: the open end of the line past the jacket, pointing on)
        self.assertEqual(src.pos, (8.0 + fans.JACKET_L + fans.TAIL, 7.5))
        self.assertEqual(src.angle, 0.0)
        self.assertEqual(dst.pos, (10.0, 5.0))
        self.assertEqual(dst.angle, 180.0)

    def test_no_wire_number_for_the_cable_and_the_conductors_match(self):
        self.carry()
        with self.p.edit("numbers") as ed:
            wirenums.sync(ed, self.p)
        nums = sorted(w.num for s in self.p.sheets for w in s.wires())
        # (three conductors, each one wire through the two ends: no fourth number)
        self.assertEqual(len(set(nums)), 3)
        self.assertEqual(fans.unmatched(self.p, "W101"), ([], []))
        runs, _u = pull.runs(self.p)
        self.assertEqual([len(r["conductors"]) for r in runs], [3])
        self.assertTrue(all(c["cables"] == ["W101"] for c in runs[0]["conductors"]))

    def test_one_jacket_on_each_page(self):
        self.carry()
        for s in self.p.sheets:
            self.assertEqual(len([e for e in s.inserts() if fans.is_jacket(e)]), 1)
        # (Fan in/out there drew no second cable line either: the destination's line only)
        lines = [e for e in self.s2.entities.values() if isinstance(e, M.Line)]
        self.assertEqual(len(lines), 1)

    def test_the_type_and_locations_on_every_jacket(self):
        self.carry()
        j1 = next(e for e in self.s1.inserts() if fans.is_jacket(e))
        with self.p.edit("type") as ed:
            ed.change(self.s1, j1.copy(attrs=dict(j1.attrs, CTYPE="3C #16 TC")))
        for s in self.p.sheets:
            j = next(e for e in s.inserts() if fans.is_jacket(e))
            self.assertEqual(j.attrs["CTYPE"], "3C #16 TC")
            self.assertEqual(j.attrs["CLOCS"], "MCP - FIELD")
            shown = [n for n, *_r in j.attr_spots()]
            self.assertEqual(shown, ["CABLE", "CTYPE", "CLOCS"])
        # (typed on the other one: both follow)
        j2 = next(e for e in self.s2.inserts() if fans.is_jacket(e))
        with self.p.edit("type") as ed:
            ed.change(self.s2, j2.copy(attrs=dict(j2.attrs, CTYPE="3C #14 TC")))
        self.assertEqual({e.attrs["CTYPE"] for s in self.p.sheets for e in s.inserts()
                          if fans.is_jacket(e)}, {"3C #14 TC"})
        # (a sheet's location changed: the jackets follow)
        with self.p.edit("loc") as ed:
            ed.sheet_meta(self.s2, location="JB-1")
        self.assertEqual({e.attrs["CLOCS"] for s in self.p.sheets for e in s.inserts()
                          if fans.is_jacket(e)}, {"MCP - JB-1"})

    def test_a_wire_end_or_another_cable_is_refused_for_the_destination(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        ws = self.lights(self.s2, "LTC")
        self.v.run(C.SignalArrowsCmd)
        self.v.cmd.pick((8.0 + fans.JACKET_L + fans.TAIL, 7.5))
        self.v.show_sheet(self.s2.id)
        self.v.cmd.pick((6.0, 7.5))             # (a wire's end)
        self.assertIsNotNone(self.v.cmd.src_cable)
        self.assertFalse([e for e in self.s2.inserts() if e.block in wirenums.ARROWS])
        self.v.cmd.finish()
        self.assertTrue(ws)

    def test_back_on_its_own_sheet_the_line_alone(self):
        # (one jacket of a cable on a sheet: carried to another spot of the same sheet, the
        # arrow brings its line, not a second jacket)
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        self.v.run(C.SignalArrowsCmd)
        self.v.cmd.pick((8.0 + fans.JACKET_L + fans.TAIL, 7.5))
        self.v.cmd.pick((4.0, 3.0))
        self.v.cmd.enter()
        self.assertEqual(len([e for e in self.s1.inserts() if fans.is_jacket(e)]), 1)
        self.assertTrue(any(isinstance(e, M.Line) and e.p1 == (4.0, 3.0) and
                            e.p2 == (4.0 + fans.TAIL, 3.0) for e in self.s1.entities.values()))

    def test_undo_takes_back_the_arrows_line_and_jacket(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        before = {s.id: set(s.entities) for s in self.p.sheets}
        self.v.run(C.SignalArrowsCmd)
        self.v.cmd.pick((8.0 + fans.JACKET_L + fans.TAIL, 7.5))
        self.v.show_sheet(self.s2.id)
        self.v.cmd.pick((10.0, 5.0))
        self.v.cmd.enter()
        self.v.undo()
        self.assertEqual({s.id: set(s.entities) for s in self.p.sheets}, before)


if __name__ == "__main__":
    unittest.main()
