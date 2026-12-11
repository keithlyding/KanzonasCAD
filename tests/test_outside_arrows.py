"""Arrows to or from outside the project (the owner, Dec 8 2026: "a way to also display
source/destination info if something comes or goes outside of these drawings ... Ethernet from
a different cabinet or power coming in from plant power"; asked: the arrow with a typed
reference, shown in the Wire list and the Device wiring list): an arrow's "Comes from / Goes
to" shows on it in place of its other half's place, Check project doesn't ask for its other
half, and the lists name it as where the wire goes."""
import unittest

from tests.test_0308_arrow_numbers import Base, DST, shown

from kanzonascad import checks
from kanzonascad import model as M
from kanzonascad import outside
from kanzonascad import panelwiring
from kanzonascad import props_panel
from kanzonascad import reports

OUT = "CABINET B SW1 PORT 4"


class OutsideArrows(Base):
    def set_ext(self, e, text):
        with self.p.edit("Outside") as ed:
            ed.change(self.s, self.now(e).copy(attrs=dict(self.now(e).attrs,
                                                          **{outside.KEY: text})))

    def lost(self):
        return [x for x in checks.run(self.p) if x.check == "lost_source"]

    def test_a_source_arrow_going_outside(self):
        num = self.now(self.w).num
        self.assertTrue(any(x.ids == (self.src.id,) for x in self.lost()))
        self.assertEqual(shown(self.p, self.s, self.now(self.src))[0], "%s / ?" % num)
        self.set_ext(self.src, OUT)
        # shown on the arrow where its other half's place would be
        self.assertEqual(shown(self.p, self.s, self.now(self.src))[0], "%s / %s" % (num, OUT))
        # Check project: no other half asked for
        self.assertFalse(any(x.ids == (self.src.id,) for x in self.lost()))
        # the Wire list and the Device wiring list: where it goes
        row = [r for r in reports.wire_rows(self.p) if r[0] == num][0]
        self.assertIn("to " + OUT, row[2])
        goes = [r[6] for r in panelwiring.rows(self.p) if r[0] == "CB903" and r[2] == num]
        self.assertTrue(goes and "to " + OUT in goes[0], goes)
        # undone: as before
        self.p.undo()
        self.assertEqual(shown(self.p, self.s, self.now(self.src))[0], "%s / ?" % num)

    def test_a_destination_coming_in_unnamed(self):
        dst = self.place(DST, (12.0, 3.0))
        with self.p.edit("w") as ed:
            ed.add(self.s, M.Wire([(12.0, 3.0), (14.0, 3.0)]))
        self.set_ext(dst, "PLANT POWER MDP-1 CKT 12")
        self.assertIn("PLANT POWER MDP-1 CKT 12", " ".join(shown(self.p, self.s, self.now(dst))))
        self.assertFalse(any(x.ids == (dst.id,) for x in self.lost()))
        self.assertEqual(outside.landing(self.now(dst)), "from PLANT POWER MDP-1 CKT 12")

    def test_shown_under_a_paired_arrows_place(self):
        # (an arrow with its other half: its Comes from / Goes to on a line of its own, the
        # owner, Dec 11 2026: "I need to be able to show this location description")
        num = self.now(self.w).num
        self.place(DST, (12.0, 3.0), self.now(self.src).attrs["TAG"])
        before = shown(self.p, self.s, self.now(self.src))
        self.assertTrue(before[0].startswith("%s / " % num) and "?" not in before[0], before)
        self.set_ext(self.src, "To IO Link JB")
        got = shown(self.p, self.s, self.now(self.src))
        self.assertEqual(got[0], before[0])
        self.assertIn("To IO Link JB", got[1:])
        self.p.undo()
        self.assertEqual(shown(self.p, self.s, self.now(self.src)), before)

    def test_the_properties_field(self):
        fields = props_panel.fields_for(self.win, self.p, self.s, [self.now(self.src)])
        keys = {f.key for _t, fs in fields for f, _v, _x in fs}
        self.assertIn(outside.KEY, keys)
        # (not on other symbols)
        fields = props_panel.fields_for(self.win, self.p, self.s, [self.now(self.cb)])
        self.assertNotIn(outside.KEY, {f.key for _t, fs in fields for f, _v, _x in fs})


if __name__ == "__main__":
    unittest.main()
