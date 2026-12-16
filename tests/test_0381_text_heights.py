"""Text heights on paper and on the drawing, both shown and both editable in the Properties
panel (the owner, Dec 15 2026: "I want to be able to see and also edit both, and then when I
edit one, the other one automatically converts"): on a 1:2 sheet 0.08 on paper is 0.16 on the
drawing; typing either sets the other, one step. For texts, a symbol's tag and attributes, a
footprint's label lines and a dashed box's note. A text brought in with a DXF (drawing-sized)
shows its real size on paper too. And whether text keeps its size on paper when a sheet's
scale changes is a project setting a sheet can override ("I want it to be a project setting and
overridable on a sheet"); unticked in the Sheet scale window, it stays so for that sheet."""
from tests.test_025_properties_panel import Base

from kanzonascad import model as M


class TextHeightsTest(Base):
    def setUp(self):
        super().setUp()
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5, "1:2")
        self.k = self.s.k()

    def test_a_text_both_ways(self):
        t, = self.put(M.Text((5, 5), "PUMP", 0.08 * self.k))
        self.win.properties()
        self.select(t)
        self.assertAlmostEqual(self.w("height").value(), 0.08)
        self.assertAlmostEqual(self.w("dwg_height").value(), 0.08 * self.k)
        n = len(self.p.undo_stack)
        self.number("dwg_height", 0.08)
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertAlmostEqual(self.s.entities[t.id].height, 0.08)
        self.assertAlmostEqual(self.w("height").value(), 0.08 / self.k)
        self.number("height", 0.1)
        self.assertAlmostEqual(self.s.entities[t.id].height, 0.1 * self.k)
        self.assertAlmostEqual(self.w("dwg_height").value(), 0.1 * self.k)

    def test_a_drawing_sized_text_shows_what_it_prints(self):
        t = M.Text((5, 5), "FROM DXF", 0.5)
        t.fixed = True
        t, = self.put(t)
        self.win.properties()
        self.select(t)
        self.assertAlmostEqual(self.w("height").value(), round(0.5 / self.k, 4))
        self.assertAlmostEqual(self.w("dwg_height").value(), 0.5)

    def test_a_symbol_tag(self):
        c = self.add(self.coil, (5, 5), attrs={"TAG": "CR1"}, tag_h=0.1 * self.k)
        self.win.properties()
        self.select(c)
        self.assertEqual(self.w("dwg_size_TAG").placeholderText(),
                         "%g, the project's" % (0.1 * self.k))
        self.type("dwg_size_TAG", "0.3")
        got = self.s.entities[c.id]
        self.assertAlmostEqual(got.label_sizes["TAG"] * (got.label_k or self.k), 0.3)
        self.assertAlmostEqual(got.tag_text().height, 0.3)
        self.assertAlmostEqual(float(self.w("size_TAG").text()), 0.3 / self.k)
        self.type("size_TAG", "0.2")
        self.assertAlmostEqual(self.s.entities[c.id].tag_text().height, 0.2 * self.k)
        self.assertAlmostEqual(float(self.w("dwg_size_TAG").text()), 0.2 * self.k)
        self.type("dwg_size_TAG", "")
        self.assertEqual(self.s.entities[c.id].label_sizes, {})

    def test_a_symbol_tag_where_text_keeps_its_drawing_size(self):
        # (the sweep, 0.39, seed 12704, step 541: on a sheet whose text keeps its drawing size,
        # drawn for another scale, a copy with no sizes of its own yet took 0.06 typed on the
        # drawing as 0.02: the panel went by the sheet's scale, the edit by the text's)
        with self.p.edit("rule") as ed:
            ed.sheet_meta(self.s, paper_text=False, text_scale_k=6.0)
        c = self.add(self.coil, (5, 5), attrs={"TAG": "CR1"})     # (no tag_h: no label_k)
        self.assertIsNone(self.s.entities[c.id].label_k)
        self.assertNotAlmostEqual(self.p.text_factor(self.s, c), self.k)
        self.win.properties()
        self.select(c)
        self.type("dwg_size_TAG", "0.06")
        got = self.s.entities[c.id]
        self.assertAlmostEqual(got.label_sizes["TAG"] * got.label_k, 0.06)
        self.assertAlmostEqual(float(self.w("dwg_size_TAG").text()), 0.06)

    def test_a_footprint_label(self):
        f = self.add(self.fpdef, (5, 5), attrs={"TAG": "CB1"}, tag_h=0.08 * self.k)
        self.win.properties()
        self.select(f)
        self.type("dwg_label_size_TAG", "0.24")
        got = self.s.entities[f.id]
        self.assertAlmostEqual(got.label_height("tag"), 0.24)
        self.assertAlmostEqual(float(self.w("label_size_TAG").text()), 0.24 / self.k)

    def test_a_dashed_box_note(self):
        b, = self.put(M.DashBox([(0, 0), (6, 0), (6, 4), (0, 4)], "CONTROL PANEL", text_h=0.1 * self.k))
        self.win.properties()
        self.select(b)
        self.assertAlmostEqual(self.w("dwg_dash_text_h").value(), 0.1 * self.k)
        self.number("dwg_dash_text_h", 0.1)
        self.assertAlmostEqual(self.s.entities[b.id].note_height(), 0.1)
        self.assertAlmostEqual(self.w("dash_text_h").value(), 0.1 / self.k)

    def test_a_project_setting_a_sheet_overrides(self):
        a = self.s
        with self.p.edit("sheet") as ed:
            b = ed.add_sheet(M.Sheet())
        ta, tb = self.put(M.Text((5, 5), "A", 0.1 * a.k()))[0], None
        with self.p.edit("text") as ed:
            tb = ed.add(b, M.Text((5, 5), "B", 0.1 * b.k()))
        self.assertTrue(self.p.paper_text(a))
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"paper_text": False})
            ed.sheet_meta(b, paper_text=True)
        self.assertFalse(self.p.paper_text(a))
        self.assertTrue(self.p.paper_text(b))
        ha, hb = a.entities[ta.id].height, b.entities[tb.id].height
        with self.p.edit("scales") as ed:
            ed.sheet_scale(a, a.scale / 2)
            ed.sheet_scale(b, b.scale / 2)
        self.assertAlmostEqual(a.entities[ta.id].height, ha)        # (with the drawing)
        self.assertAlmostEqual(b.entities[tb.id].height, hb * 2)    # (the same on paper)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertIs(q.sheets[1].paper_text, True)
        self.assertIsNone(q.sheets[0].paper_text)
        self.assertIs(q.settings.get("paper_text"), False)

    def test_sheet_scale_keeps_the_choice_on_the_sheet(self):
        from PySide6.QtWidgets import QCheckBox
        from kanzonascad import scale_dialog as SD
        dlg = SD.SheetScaleDialog(None, self.p, self.s, None)
        box = dlg.findChild(QCheckBox, "paper_text")
        self.assertTrue(box.isChecked())            # (the project's, ticked)
        box.setChecked(False)
        dlg._ok()
        dlg.deleteLater()
        self.assertIs(self.s.paper_text, False)     # (the sheet's own now)
        again = SD.SheetScaleDialog(None, self.p, self.s, None)
        self.assertFalse(again.findChild(QCheckBox, "paper_text").isChecked())
        again.deleteLater()
        self.win.undo()
        self.assertIsNone(self.s.paper_text)


class WireTextHeightsTest(Base):
    """Wire numbers' and gauge labels' heights: the project's, else a sheet's own (Sheet
    properties); and on a sheet whose text keeps its size on the drawing, they shrink with the
    drawing too, as new text does (the owner, Dec 15 2026)."""

    def setUp(self):
        super().setUp()
        self.w1, = self.put(M.Wire([(2, 5), (8, 5)]))

    def number_heights(self):
        from kanzonascad import wirenums
        got = {t.height for t in wirenums.labels(self.p, self.s)}
        self.assertTrue(got, "no wire number shown")
        return got

    def test_a_sheet_of_its_own(self):
        k = self.s.k()
        self.assertEqual(self.number_heights(), {0.08 * k})
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, wire_number_height=0.12, wire_gauge_height=0.09)
        self.assertEqual(self.p.wire_text_height(self.s, "wire_number_height"), 0.12)
        self.assertEqual(self.p.wire_text_height(self.s, "wire_gauge_height"), 0.09)
        self.assertAlmostEqual(next(iter(self.number_heights())), 0.12 * k)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(q.sheets[0].wire_number_height, 0.12)
        self.win.undo()
        self.assertIsNone(self.s.wire_number_height)
        self.assertAlmostEqual(next(iter(self.number_heights())), 0.08 * k)

    def test_the_sheet_properties_window(self):
        from unittest import mock
        from PySide6.QtWidgets import QDialog, QLineEdit
        from kanzonascad import dialogs

        def answer(dlg):
            box = dlg.findChild(QLineEdit, "sheet_wire_number_height")
            self.assertEqual(box.placeholderText(), "As the project (0.08)")
            box.setText("0.15")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            self.assertTrue(dialogs.sheet_properties(self.win, self.p, self.s))
        self.assertEqual(self.s.wire_number_height, 0.15)

    def test_shrinking_with_the_drawing(self):
        k = self.s.k()
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, paper_text=False)
        with self.p.edit("Sheet scale") as ed:
            ed.sheet_scale(self.s, self.s.scale / 2)
        self.assertAlmostEqual(self.s.text_scale_k, k)
        self.assertAlmostEqual(next(iter(self.number_heights())), 0.08 * k)    # (not 2k)
        c = self.add(self.coil, (5, 8), attrs={"TAG": "CR1"},
                     tag_h=self.p.settings["tag_height"] * self.s.text_k())
        self.assertAlmostEqual(self.s.entities[c.id].label_k, k)      # (its text's units, not 2k)
        # (kept on paper from here: it grows with the next scale, as the text there)
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, paper_text=True)
        with self.p.edit("Sheet scale") as ed:
            ed.sheet_scale(self.s, self.s.scale / 2)
        self.assertAlmostEqual(self.s.text_scale_k, 2 * k)
        self.assertAlmostEqual(next(iter(self.number_heights())), 0.16 * k)
        # (back to where its text is paper-sized again: nothing of its own kept)
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, paper_text=False)
        with self.p.edit("Sheet scale") as ed:
            ed.sheet_scale(self.s, 0.5 / k)
        self.assertIsNone(self.s.text_scale_k)


class KeepRuleTest(Base):
    """What text does when a sheet's scale changes, set on the object itself (Properties), on
    its block (Block properties), on its sheet or on the project, the most particular winning
    (the owner, Dec 15 2026: "Properties, sheet overridable, and block overridable"); and a
    copy placed after a scale change is the size of the copies already there ("when I place a
    schematic symbol on a drawing and then scale the sheet and then place the same schematic
    symbol ... The text sizes are not the same")."""

    def place(self, defn):
        """A copy of defn placed as Insert places it: its tag the project's Tag height at its
        text's units on the sheet."""
        h = self.p.settings["tag_height"] * self.p.text_factor(self.s, defn=self.p.blocks[defn.name])
        return self.add(defn, (5, 5), attrs={"TAG": "CR1"}, tag_h=h)

    def rescale(self, f, paper_text=None):
        with self.p.edit("Sheet scale") as ed:
            ed.sheet_scale(self.s, self.s.scale / f, paper_text=paper_text)

    def block_keeps(self, value):
        with self.p.edit("Block properties") as ed:
            d = M.BlockDef.from_dict(dict(self.p.blocks[self.coil.name].to_dict(),
                                          keep_text=value))
            ed.block(d)
        return self.p.blocks[self.coil.name]

    def tag(self, e):
        return self.s.entities[e.id].tag_text().height

    def test_place_scale_place_on_every_rule(self):
        for sheet_rule in (True, False):
            for block_rule in (None, True, False):
                with self.subTest(sheet=sheet_rule, block=block_rule):
                    with self.p.edit("rules") as ed:
                        ed.sheet_meta(self.s, paper_text=sheet_rule, scale=1.0,
                                      text_scale_k=None, drawing_text_k=None)
                    for e in list(self.s.inserts()):
                        with self.p.edit("clear") as ed:
                            ed.remove(self.s, e.id)
                    self.block_keeps(block_rule)
                    a = self.place(self.coil)
                    self.rescale(2)
                    b = self.place(self.coil)
                    self.assertAlmostEqual(self.tag(a), self.tag(b))
                    rule = sheet_rule if block_rule is None else block_rule
                    # (printed 0.1 either way when it keeps its printed size, else half)
                    self.assertAlmostEqual(self.tag(a) / self.s.k(), 0.1 if rule else 0.05)

    def test_a_block_overrides_its_sheet(self):
        self.block_keeps(False)
        a = self.place(self.coil)
        t, = self.put(M.Text((1, 1), "NOTE", 0.1))
        self.rescale(2)
        self.assertAlmostEqual(self.tag(a), 0.1)                      # (in the drawing)
        self.assertAlmostEqual(self.s.entities[t.id].height, 0.2)     # (the sheet's: printed)
        self.assertAlmostEqual(self.s.drawing_text_k, 1.0)
        self.assertIsNone(self.s.text_scale_k)
        # its copies gone, a later scale doesn't keep the old units for them
        with self.p.edit("erase") as ed:
            ed.remove(self.s, a.id)
        self.rescale(2)
        self.assertIsNone(self.s.drawing_text_k)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertIs(q.blocks[self.coil.name].keep_text, False)

    def test_an_object_overrides_its_block_and_sheet(self):
        self.block_keeps(False)
        a = self.place(self.coil)
        with self.p.edit("Properties") as ed:
            ed.change(self.s, self.s.entities[a.id].copy(keep=True))
        self.rescale(2, paper_text=False)
        self.assertAlmostEqual(self.tag(a) / self.s.k(), 0.1)        # (grew: its own rule)
        got = self.s.entities[a.id]
        self.assertIs(got.keep, True)
        self.assertIs(got.moved(1, 0).keep, True)                     # (kept by its copies)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertIs(q.sheets[0].entities[a.id].keep, True)

    def test_imported_text_keeps_its_drawing_size_unless_told(self):
        t1, t2 = M.Text((1, 1), "DXF", 0.5), M.Text((1, 3), "DXF", 0.5)
        t1.fixed = t2.fixed = True
        t1, t2 = self.put(t1, t2)
        with self.p.edit("Properties") as ed:
            ed.change(self.s, self.s.entities[t2.id].copy(keep=True))
        self.rescale(2)
        self.assertAlmostEqual(self.s.entities[t1.id].height, 0.5)
        self.assertAlmostEqual(self.s.entities[t2.id].height, 1.0)
        self.assertIsNone(self.s.drawing_text_k)     # (imported text holds no units)

    def test_an_imported_copy_stays_imported_when_moved(self):
        c = M.Insert(self.coil.name, (5, 5), defn=self.p.blocks[self.coil.name], tag_h=0.3)
        c.fixed = True
        self.assertTrue(c.copy().fixed)
        self.assertTrue(c.moved(1, 1).fixed)

    def test_the_properties_choice(self):
        t, = self.put(M.Text((5, 5), "PUMP", 0.1))
        self.win.properties()
        self.select(t)
        self.assertEqual(self.w("keep").currentText(), "Automatic")
        self.pick("keep", "Keeps its size in the drawing")
        self.assertIs(self.s.entities[t.id].keep, False)
        self.rescale(2)
        self.assertAlmostEqual(self.s.entities[t.id].height, 0.1)
        self.pick("keep", "Automatic")
        self.assertIsNone(self.s.entities[t.id].keep)

    def test_the_block_properties_choice(self):
        from kanzonascad import library_panel as LP
        d = LP.block_with_details(self.coil, {"keep_text": False})[0]
        self.assertIs(d.keep_text, False)
        self.assertEqual(M.block_changes(self.coil, d), ["settings"])


class UnsizedTagsTest(Base):
    """Symbol copies whose tag isn't sized on paper (the owner's project, Dec 15 2026: ETH101,
    AC801... printed smaller than copies placed later): found, and made to match when asked;
    and a circuit or user-defined type no longer places one."""

    def test_found_and_sized(self):
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5)
        bare = self.add(self.coil, (5, 5), attrs={"TAG": "CR1"})
        imported = M.Insert(self.coil.name, (9, 5), defn=self.p.blocks[self.coil.name])
        imported.fixed = True
        scaled = M.Insert(self.coil.name, (9, 9), 0.0, 2.0, defn=self.p.blocks[self.coil.name])
        self.put(imported, scaled)
        found = M.unsized_tags(self.p)
        self.assertEqual([e.id for _s, e in found], [bare.id])
        with self.p.edit("Size symbol tags on paper") as ed:
            M.size_tags(ed, self.p, found)
        got = self.s.entities[bare.id]
        self.assertAlmostEqual(got.tag_text().height / self.s.k(), 0.1)
        self.assertEqual(M.unsized_tags(self.p), [])
        self.win.undo()
        self.assertIsNone(self.s.entities[bare.id].tag_h)

    def test_asked_once_when_opened(self):
        import types
        from unittest import mock
        from PySide6.QtWidgets import QMessageBox
        from tests.util import _size_tags_unanswered
        self.win.ask_size_tags = types.MethodType(_size_tags_unanswered.real, self.win)
        self.add(self.coil, (5, 5), attrs={"TAG": "CR1"})
        d = self.win.doc()
        seen = []

        def leave(box):
            seen.append(box.text())
            box.clickedButton = lambda: None
            return 0
        with mock.patch.object(QMessageBox, "exec", leave):
            self.win._size_tags(d)
            self.win._size_tags(d)
        self.assertEqual(len(seen), 1)
        self.assertIn("CR1", seen[0])
        self.assertTrue(self.p.settings.get("tag_sizes_asked"))
        self.assertEqual(len(M.unsized_tags(self.p)), 1)

    def test_a_circuit_places_tags_sized(self):
        from kanzonascad import circuits as CI
        bare = M.Insert(self.coil.name, (0, 0), defn=self.p.blocks[self.coil.name])
        got = CI._sized(self.p, self.s, bare)
        self.assertAlmostEqual(got.tag_h, self.p.settings["tag_height"] * self.s.k())
