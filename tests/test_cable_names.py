"""A cable renamed by its jacket, a cable name two cables share, and the Cross-reference box
for a wire going into a cable (the owner, Dec 13 2026: CABLE4 named two cables; wire numbers
typed on a cable's far end were refused with "This wire has no open end for the
connector")."""
import unittest

from tests import test_0377_cable_arrows as base
from tests import test_0379_conductor_sync as cs

from kanzonascad import checks, fans, props_panel, wirenums
from kanzonascad import model as M


class CableNamesTest(unittest.TestCase):
    setUp, tearDown = base.CableArrowsTest.setUp, base.CableArrowsTest.tearDown
    lights, fan = base.CableArrowsTest.lights, base.CableArrowsTest.fan
    carry = base.CableArrowsTest.carry
    marks = cs.ConductorSyncTest.marks

    def jacket(self, s):
        return next(e for e in s.inserts() if fans.is_jacket(e))

    def rename(self, s, e, value):
        """The jacket's Cable typed in the Properties panel."""
        self.v.show_sheet(s.id)
        self.v.set_selection({e.id})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, s, [s.entities[e.id]])
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_CABLE"], value)

    def names(self):
        """Every marker's, jacket's and arrow's cable name in the project."""
        out = []
        for s in self.p.sheets:
            for e in s.inserts():
                if fans.is_marker(e):
                    out.append((e.attrs["CABLE"], e.attrs["TAG"]))
                elif fans.is_jacket(e):
                    out.append((e.attrs["CABLE"], None))
                elif e.block in wirenums.ARROWS:
                    out.append((e.attrs["TAG"], e.block))
        return sorted(out, key=str)

    def test_renaming_a_jacket_renames_its_cable_everywhere(self):
        self.carry()
        before = self.names()
        self.assertTrue(all(n == "W101" for n, _x in before))
        self.rename(self.s1, self.jacket(self.s1), "W200")
        after = self.names()
        self.assertEqual(len(after), len(before))
        self.assertTrue(all(n == "W200" for n, _x in after), after)
        self.assertEqual(sorted(e.attrs["TAG"] for e in self.marks(self.s2)),
                         ["W200-1", "W200-2", "W200-3"])
        self.assertEqual(fans.unmatched(self.p, "W200"), ([], []))
        self.assertEqual([x for x in checks.run(self.p) if x.check == "lost_source"], [])
        self.p.undo()
        self.assertEqual(self.names(), before)

    def test_a_name_two_cables_share_is_listed_and_renamed_on_its_sheet_only(self):
        s3 = self.p.make_sheet("Box")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s3, 2)
        for s, tag in ((self.s1, "LTA"), (self.s2, "LTB"), (s3, "LTC")):
            self.v.show_sheet(s.id)
            self.fan(self.lights(s, tag), (8.0, 7.5), "CABLE4")
        got = [x for x in checks.run(self.p) if x.check == "dup_cables"]
        self.assertEqual(sorted(x.sheet.id for x in got), sorted(s.id for s in
                                                                (self.s1, self.s2, s3)))
        self.assertIn("Cable CABLE4 has 3 ends", got[0].text)
        self.rename(s3, self.jacket(s3), "CABLE5")
        self.assertEqual({e.attrs["CABLE"] for e in self.marks(s3)}, {"CABLE5"})
        for s in (self.s1, self.s2):
            self.assertEqual({e.attrs["CABLE"] for e in self.marks(s)}, {"CABLE4"})
            self.assertEqual(self.jacket(s).attrs["CABLE"], "CABLE4")
        self.assertEqual([x for x in checks.run(self.p) if x.check == "dup_cables"], [])

    def test_markers_named_for_another_cable_than_their_jacket(self):
        # (the owner's project, Dec 14 2026: markers copied from CABLE4, named CABLE4-1...,
        # their conductors typed BLACK, RED..., under a CABLE5 jacket on two sheets: they
        # joined CABLE4's ends on two other sheets, and terminals there had two
        # cross-references each; neither check listed it)
        self.carry()                                       # (W101: sheet 1 to sheet 2)
        s3 = self.p.make_sheet("Box")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s3, 2)
        self.v.show_sheet(s3.id)
        self.fan(self.lights(s3, "LTC"), (8.0, 7.5), "W102")
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        with self.p.edit("copied names") as ed:
            for m in self.marks(s3):
                n = m.attrs["COND"]
                ed.change(s3, m.copy(attrs=dict(m.attrs, CABLE="W101", TAG="W101-" + n,
                                                 COND="C" + n)))
        got = [x for x in checks.run(self.p) if x.check == "cable_jacket"]
        self.assertEqual([x.sheet.id for x in got], [s3.id])
        self.assertIn("of cable W101 go into the jacket of cable W102", got[0].text)
        self.assertEqual(sorted(got[0].ids), sorted(e.id for e in self.marks(s3)))
        dup = [x for x in checks.run(self.p) if x.check == "dup_cables"]
        self.assertEqual(sorted(x.sheet.id for x in dup),
                         sorted((self.s1.id, self.s2.id, s3.id)))
        self.assertIn("Cable W101 has 3 ends", dup[0].text)
        self.p.undo()
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])

    def test_a_markers_cable_is_typed_in_properties(self):
        # (the owner, Dec 15 2026: "I still wasn't able to change the cable number": a
        # marker's Cable was only shown or hidden, never typed, so markers copied from CABLE4
        # under a CABLE5 jacket could only be deleted and drawn again)
        self.carry()                                       # (W101: sheet 1 to sheet 2)
        s3 = self.p.make_sheet("Box")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s3, 2)
        self.v.show_sheet(s3.id)
        self.fan(self.lights(s3, "LTC"), (8.0, 7.5), "W102")
        with self.p.edit("copied names") as ed:
            for m in self.marks(s3):
                ed.change(s3, m.copy(attrs=dict(m.attrs, CABLE="W101",
                                                 TAG="W101-" + m.attrs["COND"])))
        ms = self.marks(s3)
        ms[0] = s3.entities[ms[0].id]
        with self.p.edit("one typed") as ed:
            ed.change(s3, ms[0].copy(attrs=dict(ms[0].attrs, TAG="MINE")))
        self.assertTrue([x for x in checks.run(self.p) if x.check == "cable_jacket"])
        self.v.set_selection({e.id for e in ms})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, s3, [s3.entities[e.id] for e in ms])
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.assertIn("attr_CABLE", by_key)
        self.win.props_apply(by_key["attr_CABLE"], "w102")
        got = {e.attrs["COND"]: (e.attrs["CABLE"], e.attrs["TAG"]) for e in self.marks(s3)}
        conds = sorted(got)
        self.assertEqual(got[conds[0]], ("W102", "MINE"))      # (a name typed stays)
        for n in conds[1:]:
            self.assertEqual(got[n], ("W102", "W102-" + n))
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        self.p.undo()
        self.assertEqual({e.attrs["CABLE"] for e in self.marks(s3)}, {"W101"})

    def test_a_markers_window_types_its_cable(self):
        from PySide6.QtWidgets import QDialog, QLineEdit
        from unittest import mock
        from kanzonascad import library_panel
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        m = self.marks(self.s1)[0]

        def answer(dlg):
            box = dlg.findChild(QLineEdit, "attr_CABLE")
            self.assertIsNotNone(box)
            self.assertEqual(box.text(), "W7")
            box.setText("W8")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            got = library_panel.attributes_dialog(self.win, self.win.library, m, self.p,
                                                  self.s1, {})
        self.assertEqual(got["CABLE"], "W8")
        new = fans.cable_typed(m, got)
        self.assertEqual((new["CABLE"], new["TAG"]), ("W8", "W8-" + m.attrs["COND"]))

    def test_the_cross_reference_box_says_a_wire_goes_into_a_cable(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        m = self.marks(self.s1)[0]
        q = m.pin_points()[0][1]
        w = next(w for w in self.s1.wires() if w.touches(q, 1e-6))
        said = self.win._no_open_end(self.p, [(self.s1, w)], [], None, "18011", "2-A1")
        self.assertIn("goes into cable W7 at its marker %s" % m.attrs["TAG"], said)
        self.assertIn("the marker on wire 18011", said)
        with self.p.edit("wire") as ed:
            lone = ed.add(self.s1, M.Wire([(2.0, 2.0), (4.0, 2.0)]))
        self.assertIsNone(fans.marker_at([(self.s1, lone)]))
        said = self.win._no_open_end(self.p, [(self.s1, lone)], [], None, "18011", "2-A1")
        self.assertIn("has no open end for the connector", said)


if __name__ == "__main__":
    unittest.main()
