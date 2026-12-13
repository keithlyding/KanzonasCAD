"""Fan in/out (FAN; the owner, Dec 2 2026: "I was going to do the fan in/out for the wires, but
I don't see where that feature is"): a cable's conductors fanned in at each end, numbered
markers of one cable matched by number across the two ends as one wire."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import model as M
from kanzonascad import pull
from kanzonascad import wirenums
from kanzonascad import xrefs


class FanInOutTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lt = self.win.library.get("symbol", "Pilot light")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def drops(self, s, x0, x1, ys, tag):
        """Wires from x0 to x1 at each y, a pilot light's pin on the x0 end."""
        out = []
        with self.p.edit("drops") as ed:
            d = M.project_block(self.p, self.lt.name, "symbol") or self.lt
            d = M.ensure_block(ed, self.p, d)
            for i, y in enumerate(ys):
                ins = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": "%s%d" % (tag, i)}, d)
                # (its right pin on the wire's end, the light away from the wire)
                q = max((pp for _n, pp in ins.pin_points()), key=lambda pp: pp[0])
                ins = ins.copy(pos=(x0 - q[0], y - q[1]))
                ed.add(s, ins)
                out.append(ed.add(s, M.Wire([(x0, y), (x1, y)])))
        return out

    def fan(self, ws, at, cable=None):
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.FanCmd)
        type_in(self.v, "%g,%g" % at)
        if cable is None:
            self.v.cmd.enter()
        else:
            type_in(self.v, cable)
        self.assertIsNone(self.v.cmd)

    def two_ends(self):
        s1 = self.v.sheet()
        s1.location = "MCP"
        a = self.drops(s1, 2.0, 6.0, (8.0, 7.5, 7.0), "LTA")
        self.fan(a, (8.0, 5.0))
        s2 = self.p.make_sheet("Field")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s2, len(self.p.sheets))
        s2.location = "FIELD"
        self.v.show_sheet(s2.id)
        b = self.drops(s2, 2.0, 6.0, (8.0, 7.5, 7.0), "LTB")
        self.fan(b, (8.0, 5.0))
        return s1, s2

    def test_the_markers_are_numbered_and_drawn_to_the_cable_point(self):
        s = self.v.sheet()
        ws = self.drops(s, 2.0, 6.0, (8.0, 7.5, 7.0), "LT")
        n = len(s.entities)
        before = set(s.entities)
        named = fans.next_cable(self.p, s)
        self.fan(ws, (8.0, 5.0))
        ms = sorted((e for e in s.inserts() if fans.is_marker(e)), key=lambda e: -e.pos[1])
        self.assertEqual([m.attrs["COND"] for m in ms], ["1", "2", "3"])
        self.assertEqual([m.pos for m in ms], [(6.0, 8.0), (6.0, 7.5), (6.0, 7.0)])
        cable = fans.next_cable(self.p, s)
        self.assertEqual({m.attrs["CABLE"] for m in ms}, {"W%s01" % self.p.sheet_number(s)})
        self.assertNotEqual(cable, ms[0].attrs["CABLE"])        # (the next one offered moves on)
        paths = sorted([[tuple(x) for x in e.points] for e in s.entities.values()
                        if isinstance(e, M.Polyline) and not isinstance(e, M.Wire)],
                       key=lambda ps: -ps[0][1])
        # (the owner, Dec 12 2026, from a harness drawing: "the wires are kind of wavy going
        # in": straight on half an inch past the markers, then curving into the point)
        self.assertEqual(len(paths), 3)
        for ps, m in zip(paths, ms):
            self.assertEqual(ps[0], m.pos)
            self.assertEqual(ps[1], (6.5, m.pos[1]))
            self.assertEqual(ps[-1], (8.0, 5.0))
        from tests import battery
        new = [e for e in s.entities.values() if e.id not in before]
        self.assertEqual(battery.fan_lines(new, {m.attrs["COND"]: m.pos for m in ms},
                                           (8.0, 5.0), (1.0, 0.0), 1.0, named), "curved")
        # (3 markers, 3 lines, the jacket and the cable's line past it)
        self.assertEqual(len(s.entities), n + 8)
        # (no cross-reference text on them: their number shows)
        texts = [t for _x, _y, t, *_r in xrefs.live(self.p, s)]
        self.assertEqual(texts, [])
        self.v.undo()
        self.assertEqual(len(s.entities), n)

    def test_the_two_ends_are_one_wire_per_conductor_and_the_pull_list_names_the_cable(self):
        s1, s2 = self.two_ends()
        got = fans.markers(self.p)
        self.assertEqual(list(got), ["W%s01" % self.p.sheet_number(s1)])
        cable = list(got)[0]
        self.assertEqual(fans.unmatched(self.p, cable), ([], []))
        runs, _u = pull.runs(self.p)
        self.assertEqual(len(runs), 1)
        conds = runs[0]["conductors"]
        self.assertEqual(len(conds), 3)
        # (conductor 1 is LTA0 to LTB0: top to bottom at both ends)
        lands = sorted(tuple(sorted(c["lands"]["MCP"] + c["lands"]["FIELD"])) for c in conds)
        self.assertEqual([[x.split(":")[0] for x in t] for t in lands],
                         [["LTA0", "LTB0"], ["LTA1", "LTB1"], ["LTA2", "LTB2"]])
        self.assertTrue(all(c["cables"] == [cable] for c in conds))
        _head, rows = pull.table(self.p)
        self.assertEqual({r[2] for r in rows}, {cable})
        # (one wire number through each pair)
        nums = {}
        for s in (s1, s2):
            for m in s.inserts():
                if fans.is_marker(m):
                    nums.setdefault(m.attrs["COND"], set()).add(wirenums.number_at(s, m))
        self.assertEqual(len(nums), 3)
        self.assertTrue(all(len(v) == 1 for v in nums.values()), nums)

    def test_a_cable_waiting_for_its_other_end_is_offered_and_counted(self):
        s1 = self.v.sheet()
        a = self.drops(s1, 2.0, 6.0, (8.0, 7.5), "LTA")
        self.fan(a, (8.0, 5.0), "W900")
        self.assertEqual(fans.unmatched(self.p, "W900"), (["1", "2"], []))
        s2 = self.p.make_sheet("Field")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s2, len(self.p.sheets))
        self.v.show_sheet(s2.id)
        b = self.drops(s2, 2.0, 6.0, (8.0,), "LTB")
        self.v.set_selection({w.id for w in b})
        self.v.run(C.FanCmd)
        type_in(self.v, "8,5")
        self.assertEqual(self.v.cmd.offer, "W900")
        self.v.cmd.enter()
        self.assertEqual(fans.unmatched(self.p, "W900"), (["2"], []))
        # (a wire with a marker on that end already isn't fanned again)
        self.v.set_selection({b[0].id})
        self.v.run(C.FanCmd)
        type_in(self.v, "8,5")
        self.assertIsNone(self.v.cmd)
        self.assertEqual(sum(fans.is_marker(e) for e in s2.inserts()), 1)


if __name__ == "__main__":
    unittest.main()
