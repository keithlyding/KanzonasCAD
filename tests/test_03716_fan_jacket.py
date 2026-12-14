"""Fan in/out as a harness is drawn (the owner, Dec 12 2026, from a harness drawing: "the
wires are kind of wavy going in, and then there's a rectangle with a hatch inside that looks
like cable insulation, and then it would go to just one wire"; asked, the circle marker gone
for the number alone, the jacket showing the cable's name and type). The battery's check of
the lines (tests/battery.fan_lines) passes them and fails what they mustn't be."""
import unittest

from tests import battery
from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import model as M


def drawn(ms, q, u, cable="W1", jacket=True, tail=True):
    """What fans.place draws for markers ms at q, as plain entities (no project)."""
    paths = fans.routes(list(ms.values()), q, 1.0, u)
    out = [M.Polyline(p) if len(p) > 2 else M.Line(p[0], p[1]) for p in paths]
    at, ang = fans.jacket_spot(q, u)
    if jacket:
        out.append(M.Insert(fans.JACKET, at, ang, 1.0, False, {"CABLE": cable}, None))
    if tail:
        a = (q[0] + u[0] * fans.JACKET_L, q[1] + u[1] * fans.JACKET_L)
        out.append(M.Line(a, (a[0] + u[0] * fans.TAIL, a[1] + u[1] * fans.TAIL)))
    return out


class FanLinesCheckTest(unittest.TestCase):
    ms = {"1": (6.0, 8.0), "2": (6.0, 7.5), "3": (6.0, 7.0), "4": (6.0, 6.5)}
    q, u = (9.0, 7.25), (1.0, 0.0)

    def test_the_curves_pass(self):
        self.assertEqual(battery.fan_lines(drawn(self.ms, self.q, self.u), self.ms, self.q,
                                           self.u, 1.0, "W1"), "curved")
        # (far off to one side, down: a steep S, still flattening into the point)
        q, u = (6.3, 1.0), (0.0, -1.0)
        ms = {"1": (6.0, 8.0), "2": (9.0, 8.0)}
        self.assertEqual(battery.fan_lines(drawn(ms, q, u), ms, q, u, 1.0), "curved")

    def test_behind_the_markers_straight_lines(self):
        q = (5.0, 4.0)
        self.assertIsNone(fans.routes(list(self.ms.values()), q, 1.0, self.u))

    def check_fails(self, new):
        with self.assertRaises(AssertionError):
            battery.fan_lines(new, self.ms, self.q, self.u, 1.0, "W1")

    def test_a_wiggle_fails(self):
        new = drawn(self.ms, self.q, self.u)
        one = new[0]
        pts = list(one.points)
        mid = len(pts) // 2
        pts[mid] = (pts[mid][0], pts[mid][1] + 0.05)
        self.check_fails([M.Polyline(pts)] + new[1:])

    def test_the_old_45_degree_lines_fail(self):
        # (straight, in at 45 degrees, straight: corners of 45 degrees, not a curve)
        new = [M.Polyline([m, (6.5, m[1]), (6.5 + abs(m[1] - 7.25), 7.25), self.q])
               if abs(m[1] - 7.25) > 1e-9 else M.Line(m, self.q) for m in self.ms.values()]
        self.check_fails(new + drawn(self.ms, self.q, self.u)[4:])

    def test_curves_not_starting_level_fail(self):
        new = drawn(self.ms, self.q, self.u)
        m = self.ms["1"]
        other = fans.routes([m, (7.0, 6.0)], self.q, 1.0, self.u)[0]
        self.check_fails([M.Polyline(other)] + new[1:])

    def test_no_jacket_or_no_cable_line_fails(self):
        self.check_fails(drawn(self.ms, self.q, self.u, jacket=False))
        self.check_fails(drawn(self.ms, self.q, self.u, tail=False))
        self.check_fails(drawn(self.ms, self.q, self.u, cable="W2"))


class FanJacketTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wires(self, x0=2.0, x1=6.0):
        with self.p.edit("wires") as ed:
            return [ed.add(self.s, M.Wire([(x0, y), (x1, y)])) for y in (8.0, 7.5, 7.0)]

    def fan(self, ws, at, cable):
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.FanCmd)
        type_in(self.v, "%g,%g" % at)
        type_in(self.v, cable)
        self.assertIsNone(self.v.cmd)

    def test_the_jacket_shows_the_cable_and_its_line_goes_on(self):
        self.fan(self.wires(), (9.0, 7.5), "W9")
        js = [e for e in self.s.inserts() if fans.is_jacket(e)]
        self.assertEqual(len(js), 1)
        j = js[0]
        self.assertEqual((j.pos, j.angle), ((9.0, 7.5), 0.0))
        self.assertEqual(j.attrs["CABLE"], "W9")
        shown = [n for n, *_r in j.attr_spots()]
        self.assertIn("CABLE", shown)
        # (a hatched box)
        kinds = {type(w).__name__ for w in j.defn.entities}
        self.assertEqual(kinds, {"Polyline", "Hatch"})
        lines = [e for e in self.s.entities.values() if isinstance(e, M.Line) and
                 e.p1 == (9.0 + fans.JACKET_L, 7.5)]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].p2, (9.0 + fans.JACKET_L + fans.TAIL, 7.5))
        # (not a part on the bill of materials)
        from kanzonascad import bom
        self.assertFalse(any("jacket" in r["desc"].lower() for r in bom.rows(self.p)))

    def test_the_other_end_takes_its_type(self):
        self.fan(self.wires(), (9.0, 7.5), "W9")
        j = next(e for e in self.s.inserts() if fans.is_jacket(e))
        with self.p.edit("type") as ed:
            ed.change(self.s, j.copy(attrs=dict(j.attrs, CTYPE="4C #16 TC")))
        s2 = self.p.make_sheet("Field")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s2, len(self.p.sheets))
        self.v.show_sheet(s2.id)
        self.s = s2
        self.fan(self.wires(), (9.0, 7.5), "W9")
        j2 = next(e for e in s2.inserts() if fans.is_jacket(e))
        self.assertEqual(j2.attrs["CTYPE"], "4C #16 TC")
        self.assertIn("CTYPE", [n for n, *_r in j2.attr_spots()])
        # (typed in Properties as Cable type)
        from kanzonascad import props_panel
        got = {f.key: f.label for _t, fs in props_panel.fields_for(self.win, self.p, s2, [j2])
               for f, _v, _x in fs}
        self.assertEqual(got.get("attr_CTYPE"), "Cable type")
        self.assertEqual(got.get("attr_CABLE"), "Cable")

    def test_turned_round_the_jacket_still_reads_upright(self):
        # (wires running left: the jacket from the point leftward, its name over it)
        self.fan(self.wires(9.0, 13.0), (6.0, 7.5), "W9")
        j = next(e for e in self.s.inserts() if fans.is_jacket(e))
        self.assertEqual((j.pos, j.angle), ((6.0 - fans.JACKET_L, 7.5), 0.0))
        spots = {n: at for n, at, *_r in j.attr_spots()}
        self.assertGreater(spots["CABLE"][1], 7.5)
        line = [e for e in self.s.entities.values() if isinstance(e, M.Line) and
                e.p1 == (6.0 - fans.JACKET_L, 7.5)]
        self.assertEqual(len(line), 1)
        self.assertEqual(line[0].p2, (6.0 - fans.JACKET_L - fans.TAIL, 7.5))
        self.assertEqual(fans.jacket_spot((0.0, 0.0), (0.0, -1.0)), ((0.0, -fans.JACKET_L), 90.0))
        self.assertEqual(fans.jacket_spot((0.0, 0.0), (0.0, 1.0)), ((0.0, 0.0), 90.0))

    def test_markers_show_only_their_number(self):
        self.fan(self.wires(), (9.0, 7.5), "W9")
        m = next(e for e in self.s.inserts() if fans.is_marker(e))
        self.assertEqual(m.defn.entities, [])
        self.assertEqual([n for n, *_r in m.attr_spots()], ["COND"])

    def test_an_old_circle_marker_is_brought_up_to_date(self):
        # (a project from before: its marker block a circle, as the library's was)
        lib = self.win.library.get("symbol", fans.MARKER)
        old = M.BlockDef.from_dict(dict(lib.to_dict(),
                                        entities=[M.Circle((0, 0), 0.0625).to_dict()]))
        with self.p.edit("old marker") as ed:
            ed.block(old)
        self.assertTrue(fans.old_marker(M.project_block(self.p, fans.MARKER, "symbol")))
        self.fan(self.wires(), (9.0, 7.5), "W9")
        d = M.project_block(self.p, fans.MARKER, "symbol")
        self.assertFalse(fans.old_marker(d))
        self.assertEqual(d.entities, [])
        self.v.undo()
        self.assertTrue(fans.old_marker(M.project_block(self.p, fans.MARKER, "symbol")))


if __name__ == "__main__":
    unittest.main()
