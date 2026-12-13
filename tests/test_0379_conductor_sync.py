"""A cable's conductor renumbered at one end follows at the other (the owner, Dec 13 2026: "I
changed the conductor numbers (to letters) on the source of a cable but they didn't change on
the destination on another sheet. I had to manually change them on the other sheet")."""
import unittest

from tests import test_0377_cable_arrows as base

from kanzonascad import fans
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import wirenums


class ConductorSyncTest(unittest.TestCase):
    # (the 0.37.7 tests' sheets, lights, Fan in/out and a cable carried by arrows; not its
    # tests, which run there)
    setUp, tearDown = base.CableArrowsTest.setUp, base.CableArrowsTest.tearDown
    lights, fan, carry = (base.CableArrowsTest.lights, base.CableArrowsTest.fan,
                          base.CableArrowsTest.carry)

    def marks(self, s):
        return sorted((e for e in s.inserts() if fans.is_marker(e)),
                      key=lambda e: e.attrs.get("COND"))

    def renumber(self, s, e, value):
        self.v.show_sheet(s.id)
        self.v.set_selection({e.id})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, s, [s.entities[e.id]])
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_COND"], value)

    def test_letters_typed_at_the_source_reach_the_destination(self):
        self.carry()
        a, b = self.marks(self.s1), self.marks(self.s2)
        self.assertEqual([e.attrs["COND"] for e in a], ["1", "2", "3"])
        self.assertEqual([e.attrs["COND"] for e in b], ["1", "2", "3"])
        n_undo = len(self.p.undo_stack)
        for e, letter in zip(a, "ABC"):
            self.renumber(self.s1, e, letter)
        self.assertEqual(len(self.p.undo_stack), n_undo + 3)
        for s in (self.s1, self.s2):
            got = self.marks(s)
            self.assertEqual([e.attrs["COND"] for e in got], ["A", "B", "C"])
            self.assertEqual([e.attrs["TAG"] for e in got], ["W101-A", "W101-B", "W101-C"])
        # (still one wire each: no conductor left with a marker at one end only)
        self.assertEqual(fans.unmatched(self.p, "W101"), ([], []))
        # (one number through each conductor: its wire on both sheets numbered alike)
        for e in self.marks(self.s1):
            q = e.pin_points()[0][1]
            w1 = next(w for w in self.s1.wires() if q in (w.points[0], w.points[-1]))
            far = next(x for x in self.marks(self.s2) if x.attrs["TAG"] == e.attrs["TAG"])
            q2 = far.pin_points()[0][1]
            w2 = next(w for w in self.s2.wires() if q2 in (w.points[0], w.points[-1]))
            if wirenums.enabled(self.p):
                self.assertEqual(w1.num, w2.num)

    def test_a_marker_named_by_hand_follows_and_keeps_its_name(self):
        # (battery seed 11, step 53: the far marker of conductor 2 named "A" by hand; it is
        # still conductor 2 of the cable, so it takes the new number, and keeps its name)
        self.carry()
        far = self.marks(self.s2)[1]
        with self.p.edit("name") as ed:
            ed.change(self.s2, far.copy(attrs=dict(far.attrs, TAG="A")))
        self.renumber(self.s1, self.marks(self.s1)[1], "G")
        here = next(e for e in self.marks(self.s1) if e.attrs["COND"] == "G")
        there = self.s2.entities[far.id]
        self.assertEqual(there.attrs["COND"], "G")
        self.assertEqual(here.attrs["TAG"], "W101-G")
        self.assertEqual(there.attrs["TAG"], "A")

    def test_fanned_out_on_the_right_numbered_from_the_top(self):
        # (the owner, Dec 13 2026, "the cable inverted my wire numbers on the destination
        # side", with pictures: 18015 to 18018 top to bottom at the source, bottom to top where
        # the cable arrived and fanned out to the right)
        self.carry()
        for s in (self.s1, self.s2):
            got = sorted(self.marks(s), key=lambda e: -e.pos[1])
            self.assertEqual([e.attrs["COND"] for e in got], ["1", "2", "3"])
        if not wirenums.enabled(self.p):
            return

        def nums(s):
            out = []
            for e in sorted(self.marks(s), key=lambda e: -e.pos[1]):
                q = e.pin_points()[0][1]
                out.append(next(w.num for w in s.wires() if q in (w.points[0], w.points[-1])))
            return out
        self.assertEqual(nums(self.s1), nums(self.s2))
        self.assertEqual(len(set(nums(self.s1))), 3)

    def test_running_up_or_down_numbered_from_the_left(self):
        s = self.s1
        with self.p.edit("down") as ed:
            ws = [ed.add(s, M.Wire([(x, 9.0), (x, 7.0)])) for x in (3.0, 2.0, 4.0)]
        self.fan(ws, (3.0, 4.0), "W300")
        got = sorted(self.marks(s), key=lambda e: e.pos[0])
        self.assertEqual([e.attrs["COND"] for e in got], ["1", "2", "3"])
        with self.p.edit("up") as ed:
            ws = [ed.add(s, M.Wire([(x, -3.0), (x, -1.0)])) for x in (13.0, 12.0, 14.0)]
        self.fan(ws, (13.0, 2.0), "W301")
        got = sorted((e for e in s.inserts() if fans.is_marker(e) and
                      e.attrs["CABLE"] == "W301"), key=lambda e: e.pos[0])
        self.assertEqual([e.attrs["COND"] for e in got], ["1", "2", "3"])

    def test_a_click_anywhere_on_the_cable_takes_it(self):
        # (the owner, Dec 13 2026: "Can the source and destination detect that it's a
        # cable?": the line past the jacket, or the jacket, not only the line's very end)
        from kanzonascad import commands as C
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        end = (8.0 + fans.JACKET_L + fans.TAIL, 7.5)
        for at in ((8.0 + fans.JACKET_L + fans.TAIL / 2.0, 7.5), (8.0 + fans.JACKET_L / 2.0, 7.5)):
            self.v.run(C.SignalArrowsCmd)
            self.v.cmd.pick(at)
            got = self.v.cmd.src_cable
            self.assertIsNotNone(got, at)
            self.assertEqual(got[0], "W101")
            self.assertEqual(got[1][1], end)
            self.v.cmd.cancel() if hasattr(self.v.cmd, "cancel") else self.v.cmd.finish()
        # (a conductor's curve from its marker is that conductor, not the cable)
        m = max(self.marks(self.s1), key=lambda e: e.pos[1])
        line = next(e for e in self.s1.entities.values() if isinstance(e, M.Polyline)
                    and tuple(e.points[0]) == tuple(m.pin_points()[0][1]))
        mid = line.points[len(line.points) // 2]
        self.assertIsNone(fans.cable_end(self.s1, mid, 0.05))

    def test_a_wire_end_beside_the_cable_is_that_wire(self):
        # (a click anywhere on a cable takes the cable, but a wire's open end there is the
        # wire's: a source arrow for that wire, not for the cable)
        from kanzonascad import commands as C
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        x = 8.0 + fans.JACKET_L + fans.TAIL / 2.0
        w = M.Wire([(x, 6.0), (x, 7.47)])
        with self.p.edit("wire") as ed:
            ed.add(self.s1, w)
        self.v.run(C.SignalArrowsCmd)
        self.v.cmd.pick((x, 7.47))
        self.assertIsNone(self.v.cmd.src_cable)
        self.assertIsNotNone(self.v.cmd.src)
        self.assertEqual(self.v.cmd.src[1].id, w.id)
        self.v.cmd.finish()

    def test_undo_puts_both_ends_back(self):
        self.carry()
        e = self.marks(self.s1)[0]
        self.renumber(self.s1, e, "A")
        self.assertIn("A", [x.attrs["COND"] for x in self.marks(self.s2)])
        self.p.undo()
        for s in (self.s1, self.s2):
            self.assertEqual([x.attrs["COND"] for x in self.marks(s)], ["1", "2", "3"])
            self.assertEqual([x.attrs["TAG"] for x in self.marks(s)],
                             ["W101-1", "W101-2", "W101-3"])

    def test_from_the_destination_too(self):
        self.carry()
        e = self.marks(self.s2)[1]
        self.renumber(self.s2, e, "X")
        for s in (self.s1, self.s2):
            self.assertEqual(sorted(x.attrs["COND"] for x in self.marks(s)), ["1", "3", "X"])

    def test_a_number_the_cable_has_already_keeps_the_name(self):
        # (renumbered 1 to 2 while 2 is there: both ends show 2, and keep their name W101-1,
        # so they stay one wire, not three markers of W101-2)
        self.carry()
        e = self.marks(self.s1)[0]
        self.renumber(self.s1, e, "2")
        for s in (self.s1, self.s2):
            got = sorted((x.attrs["COND"], x.attrs["TAG"]) for x in self.marks(s))
            self.assertEqual(got, [("2", "W101-1"), ("2", "W101-2"), ("3", "W101-3")])


if __name__ == "__main__":
    unittest.main()
