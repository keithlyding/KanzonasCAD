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

    def test_a_shared_name_typed_on_markers_renames_their_sheet_only(self):
        # (the sweep, 0.40, seeds 13705 and 13709: markers out of their jacket typed with the
        # jacket in one step took the new name first, so the name counted as it was after the
        # step looked like one cable's, and the other cables' markers on other sheets were
        # renamed too)
        s3 = self.p.make_sheet("Box")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s3, 2)
        for s, tag in ((self.s1, "LTA"), (self.s2, "LTB"), (s3, "LTC")):
            self.v.show_sheet(s.id)
            self.fan(self.lights(s, tag), (8.0, 7.5), "CABLE4")
        with self.p.edit("Properties") as ed:
            for e in self.marks(s3) + [self.jacket(s3)]:
                ed.change(s3, e.copy(attrs=dict(e.attrs, CABLE="CABLE5")))
        self.assertEqual({e.attrs["CABLE"] for e in self.marks(s3)}, {"CABLE5"})
        for s in (self.s1, self.s2):
            self.assertEqual({e.attrs["CABLE"] for e in self.marks(s)}, {"CABLE4"})
            self.assertEqual(self.jacket(s).attrs["CABLE"], "CABLE4")

    def box_sheet(self):
        """W101 from sheet 1 to sheet 2, and a third sheet with cable W102 fanned out."""
        self.carry()                                       # (W101: sheet 1 to sheet 2)
        s3 = self.p.make_sheet("Box")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(s3, 2)
        self.v.show_sheet(s3.id)
        self.fan(self.lights(s3, "LTC"), (8.0, 7.5), "W102")
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        return s3

    def saved_with_wrong_names(self, s3, saved_by=None):
        """The project as a file holding s3's markers named for W101 under the W102 jacket
        (the owner's project, Dec 14 2026: markers copied from CABLE4, named CABLE4-1...,
        under a CABLE5 jacket on two sheets), opened."""
        d = self.p.to_dict()
        if saved_by is not None:
            d["saved_by"] = saved_by
        for sd in d["sheets"]:
            if sd["id"] != s3.id:
                continue
            for e in sd["entities"]:
                if e.get("block") == fans.MARKER:
                    n = e["attrs"]["COND"]
                    e["attrs"].update(CABLE="W101", TAG="W101-" + n)
        return M.Project.from_dict(d)

    def test_markers_named_for_another_cable_than_their_jacket(self):
        # (they joined CABLE4's ends on two other sheets, and terminals there had two
        # cross-references each; neither check listed it. Since 0.39.1 an edit can't leave
        # them so, sync_marker_cables, but a file saved before can hold them)
        s3 = self.box_sheet()
        p = self.saved_with_wrong_names(s3)
        t3 = p.sheet_by_id(s3.id)
        got = [x for x in checks.run(p) if x.check == "cable_jacket"]
        self.assertEqual([x.sheet.id for x in got], [s3.id])
        self.assertIn("of cable W101 go into the jacket of cable W102", got[0].text)
        self.assertEqual(sorted(got[0].ids), sorted(e.id for e in self.marks(t3)))
        dup = [x for x in checks.run(p) if x.check == "dup_cables"]
        self.assertEqual(sorted(x.sheet.id for x in dup),
                         sorted((self.s1.id, self.s2.id, s3.id)))
        self.assertIn("Cable W101 has 3 ends", dup[0].text)

    def test_a_file_saved_before_has_its_markers_put_right_on_opening(self):
        s3 = self.box_sheet()
        p = self.saved_with_wrong_names(s3, saved_by="0.39")
        t3 = p.sheet_by_id(s3.id)
        self.assertEqual({(e.attrs["CABLE"], e.attrs["TAG"]) for e in self.marks(t3)},
                         {("W102", "W102-" + e.attrs["COND"]) for e in self.marks(t3)})
        self.assertEqual([x for x in checks.run(p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        p.undo()                    # (one step, as it was saved)
        self.assertEqual({e.attrs["CABLE"] for e in self.marks(t3)}, {"W101"})

    def test_markers_given_another_cable_take_their_jackets(self):
        # (#76: markers under a jacket of another cable are put right as they get there, not
        # left for Check project to find)
        s3 = self.box_sheet()
        ms = self.marks(s3)
        with self.p.edit("one typed") as ed:
            ed.change(s3, ms[0].copy(attrs=dict(ms[0].attrs, TAG="MINE")))
        with self.p.edit("copied names") as ed:
            for m in self.marks(s3):
                n = m.attrs["COND"]
                tag = "MINE" if m.id == ms[0].id else "W101-" + n
                ed.change(s3, m.copy(attrs=dict(m.attrs, CABLE="W101", TAG=tag)))
        got = {e.attrs["COND"]: (e.attrs["CABLE"], e.attrs["TAG"]) for e in self.marks(s3)}
        for n, (cable, tag) in got.items():
            self.assertEqual(cable, "W102")
            self.assertEqual(tag, "MINE" if n == ms[0].attrs["COND"] else "W102-" + n)
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        self.assertEqual(fans.unmatched(self.p, "W101"), ([], []))

    def test_a_markers_cable_is_typed_in_properties(self):
        # (the owner, Dec 15 2026: "I still wasn't able to change the cable number": a
        # marker's Cable was only shown or hidden, never typed. A marker in a jacket carries
        # the jacket's cable, so typed it renames the jacket's, and with it the cable's
        # markers, other jackets and arrows)
        s3 = self.box_sheet()
        ms = self.marks(s3)
        with self.p.edit("one typed") as ed:
            ed.change(s3, ms[0].copy(attrs=dict(ms[0].attrs, TAG="MINE")))
        self.v.set_selection({e.id for e in ms})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, s3, [s3.entities[e.id] for e in ms])
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.assertIn("attr_CABLE", by_key)
        self.win.props_apply(by_key["attr_CABLE"], "w103")
        self.assertEqual(self.jacket(s3).attrs["CABLE"], "W103")
        got = {e.attrs["COND"]: (e.attrs["CABLE"], e.attrs["TAG"]) for e in self.marks(s3)}
        conds = sorted(got)
        self.assertEqual(got[ms[0].attrs["COND"]], ("W103", "MINE"))   # (a name typed stays)
        for n in conds:
            if n != ms[0].attrs["COND"]:
                self.assertEqual(got[n], ("W103", "W103-" + n))
        self.assertEqual([x for x in checks.run(self.p)
                          if x.check in ("dup_cables", "cable_jacket")], [])
        self.p.undo()
        self.assertEqual({e.attrs["CABLE"] for e in self.marks(s3)}, {"W102"})
        self.assertEqual(self.jacket(s3).attrs["CABLE"], "W102")

    def test_a_marker_left_unnamed_stays_unnamed_when_its_cable_is_typed(self):
        # (the sweep, 0.40, seeds 10651 and 14007: conductor 1 on three markers, the jacket's,
        # a loose one of the same name and a loose one with none; the Cable typed on the first
        # two: the loose named one left conductor 1 of the old cable to the jacket's, not yet
        # renamed, and the unnamed one, which paired and then followed the jacket, three
        # markers of one name)
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        m = self.marks(self.s1)[0]
        with self.p.edit("loose") as ed:
            named = ed.add(self.s1, m.copy(id=None, pos=(2.0, 2.0)))
            bare = ed.add(self.s1, m.copy(id=None, pos=(2.0, 1.0),
                                          attrs=dict(m.attrs, TAG="")))
        self.assertEqual(named.attrs["TAG"], "W7-" + m.attrs["COND"])
        pick = [self.s1.entities[m.id], self.s1.entities[named.id]]
        self.v.set_selection({e.id for e in pick})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, self.s1, pick)
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_CABLE"], "w8")
        self.assertEqual(self.jacket(self.s1).attrs["CABLE"], "W8")
        self.assertFalse((self.s1.entities[bare.id].attrs.get("TAG") or "").strip())

    def test_a_jacket_renamed_names_no_unnamed_marker_of_its_cable(self):
        # (seed 10651, step 1475, with the fix above counting the markers the rename moved: a
        # loose marker of the cable with no name, on conductor 1 with the jacket's, paired
        # with it when the jacket was renamed)
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        m = self.marks(self.s1)[0]
        with self.p.edit("loose") as ed:
            bare = ed.add(self.s1, m.copy(id=None, pos=(2.0, 1.0),
                                          attrs=dict(m.attrs, TAG="")))
        self.rename(self.s1, self.jacket(self.s1), "W8")
        got = self.s1.entities[bare.id].attrs
        self.assertEqual(got["CABLE"], "W8")
        self.assertFalse((got.get("TAG") or "").strip())

    def test_an_unnamed_marker_renamed_with_its_cable_stays_unnamed(self):
        # (the sweep, 0.40, seed 14101, step 2669: the jacket's marker of conductor 3 with no
        # name, a loose one named for it; the Cable typed on the loose one and a marker in
        # the jacket: the jacket's, renamed with the jacket, paired with the one typed)
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        ms = self.marks(self.s1)
        with self.p.edit("loose") as ed:
            loose = ed.add(self.s1, ms[-1].copy(id=None, pos=(2.0, 1.0)))
            ed.change(self.s1, ms[-1].copy(attrs=dict(ms[-1].attrs, TAG="")))
        pick = [self.s1.entities[ms[0].id], self.s1.entities[loose.id]]
        self.v.set_selection({e.id for e in pick})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, self.s1, pick)
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_CABLE"], "w8")
        got = self.s1.entities[ms[-1].id].attrs
        self.assertEqual(got["CABLE"], "W8")
        self.assertFalse((got.get("TAG") or "").strip())
        self.assertEqual(self.s1.entities[loose.id].attrs["TAG"], "W8-" + ms[-1].attrs["COND"])

    def test_two_apart_typed_together_stay_apart(self):
        # (the nightly, 202612203, step 2491: conductor 3 on two loose markers, one named for
        # it and one with none, apart; the Cable typed on both: they paired, the one with no
        # name taking the other's)
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W7")
        m = self.marks(self.s1)[-1]
        with self.p.edit("loose") as ed:
            ed.remove(self.s1, m.id)
            named = ed.add(self.s1, m.copy(id=None, pos=(2.0, 1.0)))
            bare = ed.add(self.s1, m.copy(id=None, pos=(2.0, 0.0), attrs=dict(m.attrs, TAG="")))
        with self.p.edit("its name cleared") as ed:     # (the erase above paired the two)
            b = self.s1.entities[bare.id]
            ed.change(self.s1, b.copy(attrs=dict(b.attrs, TAG="")))
        self.assertFalse((self.s1.entities[bare.id].attrs.get("TAG") or "").strip())
        pick = [self.s1.entities[named.id], self.s1.entities[bare.id]]
        self.v.set_selection({e.id for e in pick})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, self.s1, pick)
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_CABLE"], "w8")
        got = {e.id: (self.s1.entities[e.id].attrs["CABLE"],
                      (self.s1.entities[e.id].attrs.get("TAG") or "").strip()) for e in pick}
        self.assertEqual(got, {named.id: ("W8", "W8-" + m.attrs["COND"]), bare.id: ("W8", "")})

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
