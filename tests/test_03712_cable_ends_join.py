"""A cable's two ends that don't match are put right by typing the other end's conductors
(the owner's project, Dec 13 2026: CABLE1 lettered 1A, 2A, 1B, 2B at one end and numbered
1, 2, 3, 4 at the other by Fan in/out before 0.37.11; Check project listed each marker as a
connector with no other end, and typing 1A on the marker numbered 1 kept its name CABLE1-1,
so the two still didn't pair)."""
import json
import os
import tempfile
import unittest

from tests import test_0377_cable_arrows as base
from tests import test_0379_conductor_sync as cs
from tests.test_0377_cable_arrows import type_in

from kanzonascad import checks, fans, wirenums
from kanzonascad import model as M


class CableEndsJoinTest(unittest.TestCase):
    setUp, tearDown = base.CableArrowsTest.setUp, base.CableArrowsTest.tearDown
    lights, fan = base.CableArrowsTest.lights, base.CableArrowsTest.fan
    marks, renumber = cs.ConductorSyncTest.marks, cs.ConductorSyncTest.renumber
    carry = base.CableArrowsTest.carry
    YS = (8.0, 7.5, 7.0, 6.5)
    LETTERS = ["1A", "2A", "1B", "2B"]

    def of(self, s, cable):
        return sorted((e for e in self.marks(s) if e.attrs.get("CABLE") == cable),
                      key=lambda e: -e.pos[1])

    def mismatched(self):
        """CABLE1 lettered on sheet 1 and numbered 1, 2, 3, 4 on sheet 2, as 0.37.10 left it."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "CABLE1")
        for e, name in zip(self.of(self.s1, "CABLE1"), self.LETTERS):
            self.renumber(self.s1, e, name)
        # (fanned as another cable, then given this one's name without its numbers changing:
        # the numbered end that Fan in/out made before 0.37.11)
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "OTHER")
        # (its jacket named too: since 0.39.1 markers in a jacket carry its cable)
        with self.p.edit("named") as ed:
            for e in self.of(self.s2, "OTHER"):
                ed.change(self.s2, e.copy(attrs=dict(
                    e.attrs, CABLE="CABLE1", TAG=fans.name_of("CABLE1", e.attrs["COND"]))))
            for j in [e for e in self.s2.inserts() if fans.is_jacket(e) and
                      e.attrs.get("CABLE") == "OTHER"]:
                ed.change(self.s2, j.copy(attrs=dict(j.attrs, CABLE="CABLE1")))
        self.assertEqual([e.attrs["COND"] for e in self.of(self.s2, "CABLE1")],
                         ["1", "2", "3", "4"])
        self.assertEqual(len(self.lost()), 8)

    def lost(self):
        return [x.text for x in checks.run(self.p) if x.check == "lost_source"]

    def test_the_numbered_end_typed_as_letters_joins_the_lettered_end(self):
        self.mismatched()
        for e, name in zip(self.of(self.s2, "CABLE1"), self.LETTERS):
            self.renumber(self.s2, e, name)
        self.assertEqual([e.attrs["TAG"] for e in self.of(self.s2, "CABLE1")],
                         ["CABLE1-" + n for n in self.LETTERS])
        self.assertEqual(self.lost(), [])
        self.assertEqual(fans.unmatched(self.p, "CABLE1"), ([], []))
        # (and a change at either end follows at the other from then on)
        self.renumber(self.s1, self.of(self.s1, "CABLE1")[0], "3A")
        self.assertEqual(self.of(self.s2, "CABLE1")[0].attrs["COND"], "3A")

    def test_a_number_another_wire_of_the_cable_has_keeps_its_name(self):
        """Typed on a marker that has its other end, a number another conductor of the cable
        has keeps the marker's name (still one wire with its other end), as before."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "W7")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "W7")
        top = self.of(self.s1, "W7")[0]
        self.renumber(self.s1, top, "2")
        self.assertEqual(self.of(self.s1, "W7")[0].attrs["TAG"], "W7-1")
        self.assertEqual(self.of(self.s2, "W7")[0].attrs["TAG"], "W7-1")

    def test_an_end_erased_leaves_the_other_two_joined(self):
        """A conductor on three markers (one end doubled: a marker typed to it after the end
        was taken keeps its own name) and the doubled end erased: the two left are its two
        ends and take one name (the battery, seed 10711: W-E and W-H on conductor H)."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "W7")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "W7")
        third = self.of(self.s1, "W7")[2]
        with self.p.edit("typed") as ed:
            ed.change(self.s1, third.copy(attrs=dict(third.attrs, COND="2", TAG="W7-X")))
        left = [e for e in self.of(self.s1, "W7") if e.attrs["COND"] == "2"]
        self.assertEqual(sorted(e.attrs["TAG"] for e in left), ["W7-2", "W7-X"])
        # (its old conductor's other end followed it: that one erased, conductor 2 is on three)
        far = [e for e in self.of(self.s2, "W7") if e.attrs["COND"] == "2"]
        self.assertEqual([e.attrs["TAG"] for e in far], ["W7-2", "W7-3"])
        with self.p.edit("Erase") as ed:
            ed.remove(self.s2, far[1].id)
        self.assertEqual(sorted(e.attrs["TAG"] for e in self.of(self.s1, "W7")
                                if e.attrs["COND"] == "2"), ["W7-2", "W7-X"])
        doubled = next(e for e in left if e.attrs["TAG"] == "W7-2")
        with self.p.edit("Erase") as ed:
            ed.remove(self.s1, doubled.id)
        got = [e.attrs["TAG"] for sh in (self.s1, self.s2) for e in self.of(sh, "W7")
               if e.attrs["COND"] == "2"]
        self.assertEqual(got, ["W7-2", "W7-2"])
        self.win.undo()
        self.assertEqual(sorted(e.attrs["TAG"] for e in self.of(self.s1, "W7")
                                if e.attrs["COND"] == "2"), ["W7-2", "W7-X"])

    def test_cut_and_paste_keeps_the_cable_ends_joined(self):
        """The owner, Dec 13 2026: "I cut and pasted the 3 cables so I could move them to the
        other side, and now my cross references don't realign": a cut pasted is moved, its
        markers keep their names; pasted again it is a copy, its markers' names cleared and
        joining nothing (no waiting end: both ends there already)."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "CABLE1")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "CABLE1")
        self.assertEqual(self.lost(), [])
        ids = {e.id for e in self.of(self.s2, "CABLE1")}
        self.v.set_selection(ids)
        self.win.cut()
        self.assertEqual(self.of(self.s2, "CABLE1"), [])
        self.win.paste()
        type_in(self.v, "")                 # (Enter: where they were cut from)
        self.assertEqual(sorted(e.attrs.get("TAG") for e in self.of(self.s2, "CABLE1")),
                         ["CABLE1-%d" % i for i in range(1, 5)])
        self.assertEqual(self.lost(), [])
        self.win.paste()
        type_in(self.v, "20,20")
        got = self.of(self.s2, "CABLE1")
        self.assertEqual(len(got), 8)
        self.assertEqual(sum(1 for e in got if not e.attrs.get("TAG")), 4)
        # (Check project lists each copy as joining nothing)
        self.assertEqual(sum(1 for x in self.lost() if "has no name" in x), 4)

    def reopened(self, saved_by):
        """The project saved and opened again, as if saved_by had saved it."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p.kzcad")
            data = self.p.to_dict()
            data["saved_by"] = saved_by
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            return M.Project.load(path)

    def test_a_project_saved_before_opens_with_its_ends_paired(self):
        """The owner's project as 0.37.10 saved it: the numbered end typed as letters, its
        markers still named CABLE1-1 to CABLE1-4; opened, they take the letters' names."""
        self.mismatched()
        with self.p.edit("as 0.37.10 left it") as ed:
            for e, name in zip(self.of(self.s2, "CABLE1"), self.LETTERS):
                ed.change(self.s2, e.copy(attrs=dict(e.attrs, COND=name)))
        for e in self.of(self.s2, "CABLE1"):           # (typing now joins them at once)
            with self.p.edit("named back") as ed:
                ed.change(self.s2, e.copy(attrs=dict(e.attrs, TAG="CABLE1-%d" % (
                    self.of(self.s2, "CABLE1").index(e) + 1))))
        self.assertEqual(len(self.lost()), 8)
        old = self.reopened("0.37.10")
        self.assertEqual([x.text for x in checks.run(old) if x.check == "lost_source"], [])
        s2 = old.sheets[[s.id for s in self.p.sheets].index(self.s2.id)]
        self.assertEqual(sorted(e.attrs["TAG"] for e in s2.inserts() if fans.is_marker(e)),
                         sorted("CABLE1-" + n for n in self.LETTERS))
        # (saved by this version, it opens as it was saved)
        new = self.reopened("0.37.12")
        self.assertEqual(len([x for x in checks.run(new) if x.check == "lost_source"]), 8)


    def numbers(self, project, sheet_id, cable):
        """{conductor: the number of its wire} at cable's markers on that sheet."""
        s = next(s for s in project.sheets if s.id == sheet_id)
        out = {}
        for e in s.inserts():
            if fans.is_marker(e) and e.attrs.get("CABLE") == cable:
                ws = wirenums.wires_on(s, e.pos)
                out[e.attrs["COND"]] = ws[0].num if ws else None
        return out

    def test_a_cut_pasted_before_opens_joined_and_numbered_from_its_start(self):
        """The owner's project as 0.37.11 saved it, Dec 13 2026: three cables cut and pasted,
        their markers left with no name, the wires past them numbered 19002... on their own
        page; opened, the markers join their other ends and the wires take the numbers where
        the cable starts ("The wire numbers should start at 18011 instead of 19002"), and
        Undo gives back the project as it was saved."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "CABLE1")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "CABLE1")
        start = self.numbers(self.p, self.s1.id, "CABLE1")
        self.assertEqual(self.numbers(self.p, self.s2.id, "CABLE1"), start)
        with self.p.edit("names cleared, as 0.37.11's paste left them") as ed:
            for e in self.of(self.s2, "CABLE1"):
                ed.change(self.s2, e.copy(attrs=dict(e.attrs, TAG="")))
        apart = self.numbers(self.p, self.s2.id, "CABLE1")
        self.assertFalse(set(apart.values()) & set(start.values()))
        old = self.reopened("0.37.11")
        self.assertEqual(self.numbers(old, self.s2.id, "CABLE1"), start)
        self.assertEqual([x.text for x in checks.run(old) if x.check == "lost_source"], [])
        self.assertTrue(old.is_modified())
        old.undo()
        self.assertEqual(self.numbers(old, self.s2.id, "CABLE1"), apart)
        self.assertFalse(old.is_modified())

    def test_a_cable_arrow_cut_and_pasted_keeps_its_name(self):
        """A destination arrow cut and pasted (moved) keeps its name and its source; pasted
        again, a copy, its name cleared as before (a second destination of nothing)."""
        self.carry()
        dest = [e for e in self.s2.inserts() if e.block == wirenums.ARROWS[1]]
        self.assertEqual(len(dest), 1)
        name = dest[0].attrs.get("TAG")
        self.assertTrue(name)
        self.v.set_selection({dest[0].id})
        self.win.cut()
        self.win.paste()
        type_in(self.v, "")
        got = [e for e in self.s2.inserts() if e.block == wirenums.ARROWS[1]]
        self.assertEqual([e.attrs.get("TAG") for e in got], [name])
        self.win.paste()
        type_in(self.v, "20,20")
        got = [e for e in self.s2.inserts() if e.block == wirenums.ARROWS[1]]
        self.assertEqual(sorted(e.attrs.get("TAG") or "" for e in got), ["", name])

    def two_ends(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "CABLE1")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "CABLE1")

    def test_cut_undone_then_pasted_is_a_copy(self):
        """Cut, Undo (the originals back), Paste: a copy, its names cleared, not a second set
        of the same names."""
        self.two_ends()
        self.v.set_selection({e.id for e in self.of(self.s2, "CABLE1")})
        self.win.cut()
        self.win.undo()
        self.assertEqual(len(self.of(self.s2, "CABLE1")), 4)
        self.win.paste()
        type_in(self.v, "20,20")
        got = self.of(self.s2, "CABLE1")
        self.assertEqual(len(got), 8)
        self.assertEqual(sum(1 for e in got if not e.attrs.get("TAG")), 4)

    def test_a_device_cut_and_pasted_keeps_its_tag_and_identity(self):
        """A device with a typed tag, cut and pasted: the same tag and the same device (its
        contacts and footprint still its), and a terminal its number."""
        self.v.show_sheet(self.s1.id)
        self.lights(self.s1, "LTA", ys=(8.0,))
        dev = next(e for e in self.s1.inserts() if e.attrs.get("TAG") == "LTA0")
        with self.p.edit("typed") as ed:
            ed.change(self.s1, dev.copy(attrs=dict(dev.attrs, TAG="PL77", TAG_LOCK="1")))
        dev = self.s1.entities[dev.id]
        self.v.set_selection({dev.id})
        self.win.cut()
        self.win.paste()
        type_in(self.v, "3,3")
        got = [e for e in self.s1.inserts() if e.attrs.get("TAG") == "PL77"]
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].attrs.get("DEV"), dev.attrs.get("DEV"))
        self.assertNotEqual(got[0].pos, dev.pos)

    def test_a_jackets_locations_are_shown_not_typed(self):
        """A jacket's Locations come from its sheets' locations (fans.sync_jackets): shown in
        Properties, not typed (typed, the next step put them back; the battery, seed 37134)."""
        from kanzonascad import props_panel
        self.two_ends()
        sh, j = next((s, e) for s in self.p.sheets for e in s.inserts() if fans.is_jacket(e))
        fields = {fl.key: fl for _t, fs in props_panel.fields_for(self.win, self.p, sh, [j])
                  for fl, _v, _vr in fs}
        self.assertEqual(fields["attr_CLOCS"].kind, "info")
        self.assertEqual(fields["attr_CTYPE"].kind, "text")

if __name__ == "__main__":
    unittest.main()
