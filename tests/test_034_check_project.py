"""Check project (0.34; the owner's order after 0.33, Dec 5 2026: "make design mistakes hard to
miss"): every problem in one list, each an error, a warning or information, with its sheet and
zone; a click on a row goes to it; each check can be turned off, kept in the project. With it,
the cross-reference layer's dark teal for new projects, and Save a copy as."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in, NEAREST

from kanzonascad import checks
from kanzonascad import commands as C
from kanzonascad import model as M


class CheckProjectTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.lib = self.win.library
        self.win.checks_dock.hide()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, *more, kind="symbol", sheet=None):
        sheet = sheet or self.s
        self.v.show_sheet(sheet.id)
        before = set(sheet.entities)
        self.v.run(C.InsertCmd, self.lib.get(kind, name), {})
        type_in(self.v, "%g,%g" % at, *more)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in sheet.entities.items()
                if i not in before and isinstance(e, M.Insert)][0]

    def attr(self, e, k, v):
        e = self.s.entities[e.id]
        return e.copy(attrs=dict(e.attrs, **{k: v}))

    def found(self, key):
        return [x for x in checks.run(self.p) if x.check == key]

    def panel_sheet(self):
        panel = self.p.make_sheet("Panel")
        panel.kind = "panel"
        with self.p.edit("panel") as ed:
            ed.add_sheet(panel)
        return panel

    def test_an_empty_project_has_none(self):
        self.assertEqual(checks.run(self.p), [])
        self.assertEqual(self.win.check_project(), [])
        self.assertEqual(self.win.checks_panel.head.text(), "No problems found")

    def test_open_ends(self):
        with self.p.edit("wires") as ed:
            a = ed.add(self.s, M.Wire([(2.0, 2.0), (6.0, 2.0)]))
            ed.add(self.s, M.Wire([(6.0, 2.0), (6.0, 5.0)]))         # (end to end: joined)
            ed.add(self.s, M.Wire([(4.0, 2.0), (4.0, 0.5)]))         # (a tee onto a: joined)
        got = sorted((round(x.box[0] + x.box[2], 6) / 2, round(x.box[1] + x.box[3], 6) / 2)
                     for x in self.found("open_ends"))
        self.assertEqual(got, [(2.0, 2.0), (4.0, 0.5), (6.0, 5.0)])
        self.assertTrue(all(x.level == checks.WARNING for x in self.found("open_ends")))
        self.assertIn(a.id, {i for x in self.found("open_ends") for i in x.ids})
        # (where by sheet and zone, not drawing inches: the owner, Dec 14 2026, "I don't know
        # what 3.21", 18.5", etc is. Just give me zone location")
        texts = {x.text for x in self.found("open_ends")}
        zone = self.p.zone_text(self.s, 2.0, 2.0)
        self.assertTrue(any(t.endswith(" end at %s is joined to nothing" % zone) for t in texts),
                        texts)
        self.assertFalse(any("2, 2" in t for t in texts))

    def test_a_wire_on_a_pin_isnt_open(self):
        coil = self.place("Relay coil", (6, 6))
        pins = [q for _n, q in coil.pin_points()]
        with self.p.edit("wire") as ed:
            ed.add(self.s, M.Wire([pins[0], (pins[0][0] - 3, pins[0][1])]))
        got = self.found("open_ends")
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual((got[0].box[0] + got[0].box[2]) / 2, pins[0][0] - 3)

    def test_duplicate_tags_and_turning_a_check_off(self):
        a = self.place("Relay coil", (3, 9))
        b = self.place("Relay coil", (9, 9))
        with self.p.edit("tag") as ed:
            ed.change(self.s, self.attr(b, "TAG", a.attrs["TAG"]))
        got = self.found("dup_tags")
        self.assertEqual({i for x in got for i in x.ids}, {a.id, b.id})
        self.assertTrue(all(x.level == checks.ERROR for x in got))
        self.win.check_project()
        self.assertIn("2 errors", self.win.checks_panel.head.text())
        n = len(self.p.undo_stack)
        self.assertTrue(self.win.set_check("dup_tags", False))
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(self.found("dup_tags"), [])
        self.assertNotIn("2 errors", self.win.checks_panel.head.text())
        self.p.undo()                       # (turned on again: one step)
        self.assertEqual(len(self.found("dup_tags")), 2)
        # (kept in the project: saved and opened)
        self.win.set_check("dup_tags", False)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertIn("dup_tags", checks.checks_off(q))

    def test_a_click_on_a_row_goes_there(self):
        sheet2 = self.p.make_sheet("Two")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(sheet2)
            w = ed.add(sheet2, M.Wire([(2.0, 2.0), (6.0, 2.0)]))
        self.v.show_sheet(self.s.id)
        got = self.win.check_project()
        t = self.win.checks_panel.table
        self.assertEqual(t.topLevelItemCount(), len(got))
        row = t.topLevelItem(0)
        self.assertIn("sheet 2", row.text(1))
        t.itemClicked.emit(row, 0)
        self.assertEqual(self.v.sheet_id, sheet2.id)
        self.assertEqual(self.v.sel, {w.id})

    def test_the_list_follows_the_project(self):
        self.win.check_project()
        self.assertEqual(self.win.checks_panel.table.topLevelItemCount(), 0)
        with self.p.edit("wire") as ed:
            ed.add(self.s, M.Wire([(2.0, 2.0), (6.0, 2.0)]))
        self.assertTrue(self.win._checks_timer.isActive())
        self.win._checks_timer.timeout.emit()
        self.assertEqual(self.win.checks_panel.table.topLevelItemCount(), 2)

    def test_a_contact_whose_device_is_gone(self):
        coil = self.place("Relay coil", (3, 9))
        no = self.place("Contact NO", (8, 6), NEAREST)
        self.assertEqual(no.attrs.get("PARENT"), coil.attrs.get("DEV"))
        self.assertEqual(self.found("lost_parent"), [])
        with self.p.edit("erase") as ed:
            ed.remove(self.s, coil.id)
        got = self.found("lost_parent")
        self.assertEqual([x.ids for x in got], [(no.id,)])
        self.assertEqual(got[0].level, checks.ERROR)

    def test_a_destination_with_no_source(self):
        dst = self.place("Destination arrow", (2.0, 5.0), "WX1")
        got = self.found("lost_source")
        self.assertEqual([x.ids for x in got], [(dst.id,)])
        self.assertEqual(got[0].level, checks.ERROR)
        self.place("Source arrow", (6.0, 5.0), "WX1")
        self.assertEqual(self.found("lost_source"), [])

    def test_footprints_overlapping(self):
        panel = self.panel_sheet()
        name = sorted(self.lib.blocks("footprint")[0])[0]
        a = self.place(name, (10, 10), kind="footprint", sheet=panel)
        w = checks.fp_box(a)
        side = self.place(name, (10 + (w[2] - w[0]), 10), kind="footprint", sheet=panel)
        self.assertEqual(self.found("overlap"), [])         # (side by side)
        over = self.place(name, (10 + (w[2] - w[0]) / 2, 10), kind="footprint", sheet=panel)
        got = {frozenset(x.ids) for x in self.found("overlap")}
        self.assertEqual(got, {frozenset((a.id, over.id)), frozenset((side.id, over.id))})

    def test_footprints_outside_the_enclosure(self):
        # (the owner, Dec 6 2026: the enclosure is the largest closed outline on a layer named
        # PANEL, ENCLOSURE or BACKPANEL, as their backpanels are drawn on PANEL)
        panel = self.panel_sheet()
        name = sorted(self.lib.blocks("footprint")[0])[0]
        a = self.place(name, (10, 10), kind="footprint", sheet=panel)
        b = self.place(name, (30, 10), kind="footprint", sheet=panel)
        w = checks.fp_box(a)
        self.assertEqual(self.found("outside"), [])         # (no enclosure drawn: none)
        with self.p.edit("outlines") as ed:
            for n in ("PANEL", "Wires", "panel", "BACKPANEL", "ENCLOSURE"):
                if n not in self.p.layers:
                    ed.layer(n, None, M.Layer(n).to_dict())
            # (a small one on PANEL round b alone, and a big one on another layer: not it)
            ed.add(panel, M.Polyline([(w[0] - 40, w[1] - 40), (w[2] + 40, w[1] - 40),
                                      (w[2] + 40, w[3] + 40), (w[0] - 40, w[3] + 40)], True,
                                     layer="Wires"))
            ed.add(panel, M.Polyline([(25, 0), (40, 0), (40, 20), (25, 20)], True, layer="PANEL"))
        got = self.found("outside")
        self.assertEqual([x.ids for x in got], [(a.id,)])
        self.assertEqual(got[0].level, checks.WARNING)
        with self.p.edit("big") as ed:      # (the largest on PANEL, ENCLOSURE or BACKPANEL)
            ed.add(panel, M.Polyline([(w[0], w[1] - 12), (45, w[1] - 12), (45, w[3]),
                                      (w[0], w[3])], True, layer="panel"))
        self.assertEqual(self.found("outside"), [])         # (edges touching are in)
        with self.p.edit("L") as ed:        # (an L-shaped one: a corner cut out over b)
            ed.add(panel, M.Polyline([(w[0] - 1, w[1] - 1), (60, w[1] - 1), (60, 9.0),
                                      (29, 9.0), (29, 40), (w[0] - 1, 40)], True,
                                     layer="BACKPANEL"))
        self.assertEqual([x.ids for x in self.found("outside")], [(b.id,)])

    def test_enclosure_closed_by_its_points(self):
        # (an outline whose last point is its first counts as closed; an open one doesn't)
        s = self.panel_sheet()
        with self.p.edit("outlines") as ed:
            ed.add(s, M.Polyline([(0, 0), (50, 0), (50, 50), (0, 50)], False, layer="PANEL"))
        self.assertIsNone(checks.enclosure(s))
        with self.p.edit("outlines") as ed:
            ed.add(s, M.Polyline([(0, 0), (9, 0), (9, 9), (0, 9), (0, 0)], False,
                                 layer="ENCLOSURE"))
        self.assertEqual(checks.enclosure(s), [(0, 0), (9, 0), (9, 9), (0, 9)])

    def test_small_text_measured_on_paper(self):
        with self.p.edit("texts") as ed:
            small = ed.add(self.s, M.Text((2, 2), "SMALL", 0.05))
            ed.add(self.s, M.Text((2, 4), "FINE", 0.08))
        self.assertEqual([x.ids for x in self.found("small_text")], [(small.id,)])
        sheet2 = self.p.make_sheet("Big")
        sheet2.scale = 0.25                     # (1:4: 0.4" drawn prints 0.1")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(sheet2)
            ed.add(sheet2, M.Text((2, 2), "QUARTER", 0.4))
            tiny = ed.add(sheet2, M.Text((2, 4), "TINY", 0.2))
        self.assertEqual({x.ids for x in self.found("small_text")}, {(small.id,), (tiny.id,)})
        self.assertTrue(self.win.set_min_text(0.04))
        self.assertEqual([x.ids for x in self.found("small_text")], [])

    def test_small_text_shown_larger_in_a_detail_view(self):
        # (the owner, Dec 8 2026: the panel's small labels "are readable in the detailed view
        # on pp vi and vii": a text a detail view prints at the minimum or more isn't listed)
        sheet2 = self.p.make_sheet("Panel")
        sheet2.scale = 0.125                    # (1:8: 0.24" drawn prints 0.03")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(sheet2)
            label = ed.add(sheet2, M.Text((20, 7), "TB201", 0.24))
            far = ed.add(sheet2, M.Text((60, 60), "TB999", 0.24))
        self.assertEqual({x.ids for x in self.found("small_text")}, {(label.id,), (far.id,)})
        # (a detail of the labels at 2.7 times on a 1:1 sheet: 0.24 x 2.7 = 0.65" printed)
        with self.p.edit("detail") as ed:
            ed.add(sheet2, M.Callout("rect", (15, 5, 25, 10), "A", 1, height=0.8))
            det = ed.add(self.s, M.Detail("rect", (15, 5, 25, 10), (8, 8), 2.7, "A", 1,
                                          src=sheet2.id))
        self.assertEqual([x.ids for x in self.found("small_text")], [(far.id,)])
        # (a detail that still prints it too small: listed, as in a circle that misses it)
        with self.p.edit("smaller") as ed:
            ed.change(self.s, self.s.entities[det.id].copy(factor=0.3))
        self.assertEqual({x.ids for x in self.found("small_text")}, {(label.id,), (far.id,)})
        with self.p.edit("circle") as ed:
            call = [e for e in sheet2.entities.values() if isinstance(e, M.Callout)][0]
            ed.change(sheet2, call.copy(shape="circle", box=(40, 40, 50, 50)))
            ed.change(self.s, self.s.entities[det.id].copy(factor=2.7))
        self.assertEqual({x.ids for x in self.found("small_text")}, {(label.id,), (far.id,)})

    def test_no_catalog_number_is_information(self):
        coil = self.place("Relay coil", (3, 9))
        if (coil.attrs.get("CAT") or "").strip() or (coil.defn.catalog or "").strip():
            with self.p.edit("cat") as ed:
                ed.change(self.s, self.attr(coil, "CAT", ""))
            if (coil.defn.catalog or "").strip():
                self.skipTest("the library's relay has a catalog number of its own")
        got = self.found("no_catalog")
        self.assertEqual([x.ids for x in got], [(coil.id,)])
        self.assertEqual(got[0].level, checks.INFO)
        with self.p.edit("cat") as ed:
            ed.change(self.s, self.attr(coil, "CAT", "700-HC14Z24"))
        self.assertEqual(self.found("no_catalog"), [])


class SaveCopyTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_a_copy_leaves_the_project_on_its_own_file(self):
        own = os.path.join(self.dir, "own.kzcad")
        self.assertTrue(self.win._save_to(self.win.doc(), own))
        with self.p.edit("line") as ed:
            ed.add(self.v.sheet(), M.Line((0, 0), (5, 5)))
        self.assertTrue(self.p.is_modified())
        copy = os.path.join(self.dir, "copy.kzcad")
        self.assertTrue(self.win._save_copy_to(self.win.doc(), copy))
        self.assertEqual(self.p.path, own)
        self.assertTrue(self.p.is_modified())           # (still to save on its own file)
        got = M.Project.load(copy)
        self.assertEqual(len(got.sheets[0].entities), len(self.v.sheet().entities))
        self.assertEqual(len(M.Project.load(own).sheets[0].entities),
                         len(self.v.sheet().entities) - 1)
        self.assertFalse(self.win._save_copy_to(self.win.doc(), own))     # (its own file)


class XrefLayerColorTest(unittest.TestCase):
    def test_new_projects_dark_teal(self):
        p = M.Project()
        self.assertEqual(p.layers["XREFS"].color, "#00838f")
        old = p.to_dict()
        for x in old["layers"]:
            if x["name"] == "XREFS":
                x["color"] = "#00e5ff"
        self.assertEqual(M.Project.from_dict(old).layers["XREFS"].color, "#00e5ff")


if __name__ == "__main__":
    unittest.main()
