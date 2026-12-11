"""Line type: a wire, line, polyline, arc or circle drawn dashed (found by Benji, Dec 9 2026,
adding a 4th pole to a fused disconnect: "I don't see any way to make a line dashed"), by its
layer or its own, as its color (the owner, Dec 9 2026: "like auto cad where I set the layer
but can override the color and line type if desired").

A layer's Line type (Layers: Continuous or Dashed) is its objects' unless theirs is set: the
Properties panel's Line type, ByLayer, Continuous or Dashed, in a drawing or in Edit block.
Dashes and gaps are 1/16" long on paper, as the built-in symbols' links between poles (a 1:4
sheet's four times longer), kept when the sheet's scale changes, drawn on the screen, on paper
and in a PDF; a symbol placed bigger has them bigger; Join, Trim, cuts and copies keep it; a
DXF gets them as line type KZDASHED (a dashed layer's too), and a DXF's dashed lines come in
dashed."""
import math
import os
import tempfile
import unittest

from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import join
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import render


class Model(unittest.TestCase):
    def test_a_lines_dashes(self):
        ln = M.Line((0.0, 0.0), (1.1, 0.0), dash=0.0625)
        runs = M.dash_runs(ln)
        # (k dashes and k - 1 gaps fill it exactly, starting and ending on a dash; dashes and
        # gaps alike, as the built-in symbols' links)
        self.assertEqual(len(runs), 9)
        self.assertEqual(runs[0][1], (0.0, 0.0))
        self.assertAlmostEqual(runs[-1][2][0], 1.1)
        dash = runs[0][2][0] - runs[0][1][0]
        gap = runs[1][1][0] - runs[0][2][0]
        self.assertAlmostEqual(dash, gap)
        self.assertAlmostEqual(9 * dash + 8 * gap, 1.1)
        self.assertEqual((M.DASH_PAPER, M.GAP_PAPER), (0.0625, 0.0625))
        # (shorter than a dash: drawn whole)
        self.assertEqual(len(M.dash_runs(M.Line((0, 0), (0.05, 0), dash=0.125))), 1)

    def test_curves_and_corners(self):
        arc = M.Arc((0, 0), 1.0, 0.0, 90.0, dash=0.125)
        runs = M.dash_runs(arc)
        self.assertGreater(len(runs), 3)
        self.assertAlmostEqual(runs[0][3], 0.0)
        self.assertAlmostEqual(runs[-1][4], 90.0)
        circle = M.dash_runs(M.Circle((0, 0), 1.0, dash=0.125))
        self.assertEqual(len(circle), round(2 * math.pi / 0.25))
        # (a polyline: each side starts and ends with a dash, so its corners are drawn)
        pl = M.Polyline([(0, 0), (1, 0), (1, 1)], dash=0.125)
        ends = [r[1] for r in M.dash_runs(pl)] + [r[2] for r in M.dash_runs(pl)]
        for q in pl.points:
            self.assertTrue(any(math.dist(q, e) < 1e-9 for e in ends), q)

    def test_kept_moved_scaled_and_the_sheets_scale(self):
        ln = M.Line((0, 0), (2, 0), dash=0.5)
        self.assertEqual(M.Entity.from_dict(ln.to_dict()).dash, 0.5)
        self.assertNotIn("dash", M.Line((0, 0), (1, 0)).to_dict())        # (ByLayer)
        self.assertIsNone(M.Line((0, 0), (1, 0)).dash)
        whole = M.Line((0, 0), (1, 0), dash=0)                              # (Continuous)
        self.assertEqual(M.Entity.from_dict(whole.to_dict()).dash, 0.0)
        self.assertEqual(whole.scaled((0, 0), 2).dash, 0.0)
        self.assertIsNone(M.Line((0, 0), (1, 0)).scaled((0, 0), 2).dash)
        self.assertEqual(ln.moved(3, 4).dash, 0.5)
        self.assertEqual(ln.rotated((0, 0), 30).dash, 0.5)
        self.assertEqual(ln.scaled((0, 0), 2).dash, 1.0)
        for e in (M.Polyline([(0, 0), (1, 1)], dash=0.5), M.Arc((0, 0), 1, 0, 90, dash=0.5),
                  M.Circle((0, 0), 1, dash=0.5)):
            self.assertEqual(M.Entity.from_dict(e.to_dict()).dash, 0.5)
            self.assertEqual(e.scaled((0, 0), 3).dash, 1.5)
            self.assertEqual(M.paper_scaled(e, 4.0).dash, 2.0)
        # (whole lines don't change with the sheet's scale; nor do a DXF's own dashes)
        self.assertIsNone(M.paper_scaled(M.Line((0, 0), (1, 0)), 4.0))
        fixed = M.Line((0, 0), (1, 0), dash=0.5)
        fixed.fixed = True
        self.assertIsNone(M.paper_scaled(fixed, 4.0))

    def test_by_layer_or_its_own(self):
        layers = {"WIRES": M.Layer("WIRES"), "FIELD": M.Layer("FIELD", linetype="dashed")}
        w = M.Wire([(0, 0), (1, 0)])
        self.assertTrue(M.can_dash(w))
        self.assertEqual(M.dash_length(w, layers, 4.0), 0.0)
        self.assertAlmostEqual(M.dash_length(w.copy(layer="FIELD"), layers, 4.0), 0.25)
        self.assertEqual(M.dash_length(w.copy(layer="FIELD", dash=0.0), layers, 4.0), 0.0)
        self.assertEqual(M.dash_length(w.copy(dash=0.5), layers, 4.0), 0.5)
        self.assertEqual(M.Entity.from_dict(w.copy(dash=0.5).to_dict()).dash, 0.5)
        self.assertEqual(M.dash_length(M.Text((0, 0), "x", 0.1), layers, 4.0), 0.0)
        # (the layer's own, saved with it; Continuous not written)
        self.assertEqual(M.Layer.from_dict(layers["FIELD"].to_dict()).linetype, "dashed")
        self.assertNotIn("linetype", layers["WIRES"].to_dict())
        self.assertEqual(M.Layer.from_dict({"name": "X", "linetype": "odd"}).linetype,
                         "continuous")

    def test_trim_keeps_it(self):
        from kanzonascad import trim
        ln = M.Line((0, 0), (4, 0), dash=0.125, id=1)
        cut = M.Line((2, -1), (2, 1), id=2)
        got = trim.trim(ln, (3.0, 0), [cut])
        self.assertEqual([(e.kind, e.dash) for e in got], [("line", 0.125)])
        self.assertEqual([(e.kind, e.dash) for e in trim.trim(M.Line((0, 0), (4, 0), id=1),
                                                              (3.0, 0), [cut])],
                         [("line", None)])

    def test_drawn_dashed(self):
        path = render.PathList()
        ln = M.Line((0, 0), (1, 0), dash=0.125)
        render.add_entity(path, ln)
        qp = QPainterPath()
        for p in path:
            qp.addPath(p)
        starts = sum(1 for i in range(qp.elementCount()) if qp.elementAt(i).isMoveTo())
        self.assertEqual(starts, len(M.dash_runs(ln)))
        self.assertGreater(starts, 1)

    def test_a_symbol_placed_bigger(self):
        d = M.BlockDef("Dash test", "symbol", [M.Line((0, 0), (1, 0), dash=0.125)])
        ins = M.Insert(d.name, (5, 5), 0.0, 2.0, False, {}, d)
        got = [w for w in ins.world_entities() if isinstance(w, M.Line)]
        self.assertEqual([w.dash for w in got], [0.25])
        self.assertEqual([w.dash for w in ins.exploded() if isinstance(w, M.Line)], [0.25])

    def test_join_keeps_it(self):
        a = M.Line((0, 0), (1, 0), dash=0.125, id=1)
        b = M.Line((1, 0), (1, 1), dash=0.125, id=2)
        made, _notes = join.plan([a, b], 1.0)
        self.assertEqual([e.dash for e, _old in made], [0.125])


class Window(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("lines") as ed:
            ed.sheet_scale(self.s, 0.25)                  # (1:4: four drawing inches a paper's)
            self.ln = ed.add(self.s, M.Line((0.5, 2.0), (3.5, 2.0)))
            self.arc = ed.add(self.s, M.Arc((6, 2), 1.0, 0, 180))
            self.w = ed.add(self.s, M.Wire([(0.5, 0.5), (3.5, 0.5)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self, e):
        return self.s.entities[e.id]

    def field(self, ents):
        groups = dict(props_panel.fields_for(self.win, self.p, self.s, ents))
        return {f.key: (f, v) for f, v, _x in groups["General"]}.get("linetype")

    def test_the_properties_panel(self):
        ents = [self.now(self.ln), self.now(self.arc)]
        f, v = self.field(ents)
        self.assertEqual(v, "bylayer")
        self.v.set_selection({self.ln.id, self.arc.id})
        self.win.props_fill()
        steps = len(self.p.undo_stack)
        self.win.props_apply(f, "dashed")
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        for e in (self.ln, self.arc):
            self.assertAlmostEqual(self.now(e).dash, 0.25)      # (1/16" on paper at 1:4)
        self.assertEqual(self.field([self.now(self.ln)])[1], "dashed")
        # (the sheet's scale changed: its dashes keep their length on paper)
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5)
        self.assertAlmostEqual(self.now(self.ln).dash, 0.125)
        self.p.undo()
        self.win.props_apply(f, "continuous")
        self.assertEqual(self.now(self.ln).dash, 0.0)
        self.p.undo()
        self.assertAlmostEqual(self.now(self.ln).dash, 0.25)
        self.p.undo()
        self.assertIsNone(self.now(self.ln).dash)
        # (a wire too, with a line in the selection; and back to ByLayer)
        self.v.set_selection({self.w.id, self.ln.id})
        self.win.props_fill()
        f, v = self.field([self.now(self.w), self.now(self.ln)])
        self.assertEqual(v, "bylayer")
        num = self.now(self.w).num
        self.win.props_apply(f, "dashed")
        self.assertAlmostEqual(self.now(self.w).dash, 0.25)
        self.assertEqual(self.now(self.w).num, num)         # (its number as it was)
        self.win.props_apply(f, "bylayer")
        self.assertIsNone(self.now(self.w).dash)

    def ink(self):
        img = QImage(400, 400, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        pt = QPainter(img)
        pt.translate(0, 400)
        pt.scale(100, -100)
        # (one renderer kept, as the view keeps its own: a change shows through its caches)
        if getattr(self, "renderer", None) is None:
            self.renderer = render.SheetRenderer(self.p, self.s, mono=True)
        self.renderer.paint(pt, pen_width=0.0, paper=False)
        pt.end()
        row = [QColor(img.pixel(x, 200)).lightness() < 128 for x in range(60, 340)]
        return sum(row), sum(1 for a, b in zip(row, row[1:]) if a and not b)

    def test_drawn_with_gaps(self):
        inked, runs = self.ink()
        self.assertGreater(inked, 250)
        self.assertEqual(runs, 0)                           # (whole: one run, no gap)
        with self.p.edit("dash") as ed:
            ed.change(self.s, self.now(self.ln).copy(dash=0.5))
        inked, runs = self.ink()
        self.assertLess(inked, 230)
        self.assertGreaterEqual(runs, 3)

    def test_a_layers_line_type(self):
        from kanzonascad import dialogs
        with self.p.edit("dash") as ed:
            ed.layer("FIELD", None, M.Layer("FIELD", wire=True).to_dict())
            ed.change(self.s, self.now(self.ln).copy(layer="FIELD"))
        self.assertEqual(self.ink()[1], 0)
        dlg = dialogs.LayersDialog(self.win, self.p, "0")
        row = next(r for r in range(dlg.table.rowCount())
                   if dlg.table.item(r, 0).data(0x0100) == "FIELD")
        col = dlg.COLS.index("Line type")
        self.assertEqual(dlg.table.item(row, col).text(), "Continuous")
        steps = len(self.p.undo_stack)
        dlg._clicked(row, col)
        self.assertEqual(self.p.layers["FIELD"].linetype, "dashed")
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.assertEqual(dlg.table.item(row, col).text(), "Dashed")
        inked, runs = self.ink()                            # (drawn again: its layer's)
        self.assertLess(inked, 230)
        self.assertGreaterEqual(runs, 3)
        # (its own Continuous over the layer's)
        with self.p.edit("whole") as ed:
            ed.change(self.s, self.now(self.ln).copy(dash=0.0))
        self.assertEqual(self.ink()[1], 0)
        self.p.undo()
        self.p.undo()
        self.assertEqual(self.p.layers["FIELD"].linetype, "continuous")
        self.assertEqual(self.ink()[1], 0)
        dlg.close()

    def test_a_layers_dashes_after_a_footprints_label(self):
        # (a block with a text drawn before it, a footprint's tag label: the renderer took
        # the text's color number for the sheet's scale, and every dashed object after it was
        # drawn with dashes millions of inches long, one piece or nothing; the exhaustive
        # battery, 0.36.10, seed 9409, step 1248)
        fp = self.win.library.get("footprint", "Fuse holder 1-pole (DIN)")
        with self.p.edit("dash") as ed:
            ed.layer("FIELD", None, dict(M.Layer("FIELD").to_dict(), linetype="dashed"))
            d = M.ensure_block(ed, self.p, fp)
            ed.add(self.s, M.Insert(d.name, (1.0, 3.5), defn=d,
                                    attrs={"TAG": "FU1"}).copy(label="tag"))
            ed.remove(self.s, self.ln.id)
            self.ln = ed.add(self.s, M.Line((0.5, 2.0), (3.5, 2.0), layer="FIELD"))
        self.assertTrue(any(isinstance(w, M.Text) for w in self.s.inserts()[0].world_entities()))
        inked, runs = self.ink()
        self.assertLess(inked, 230)
        self.assertGreaterEqual(runs, 3)

    def test_a_dashed_wire_cut_by_a_symbol_keeps_it(self):
        from kanzonascad import wires
        with self.p.edit("dash") as ed:
            ed.change(self.s, self.now(self.w).copy(dash=0.25))
        d = M.BlockDef("Cut test", "symbol", [M.Line((0, 0), (0.5, 0))],
                       pins=[{"name": "1", "pos": (0.0, 0.0)}, {"name": "2", "pos": (0.5, 0.0)}],
                       prefix="X")
        with self.p.edit("place") as ed:
            ed.block(d)
            ins = ed.add(self.s, M.Insert(d.name, (1.5, 0.5), 0.0, 1.0, False, {}, d))
            wires.break_under(ed, self.s, ins)
        got = [w for w in self.s.wires()]
        self.assertEqual(len(got), 2)
        self.assertTrue(all(w.dash == 0.25 for w in got), [w.dash for w in got])

    def test_dxf_both_ways(self):
        import ezdxf
        with self.p.edit("dash") as ed:
            ed.change(self.s, self.now(self.ln).copy(dash=0.5))
        path = os.path.join(tempfile.mkdtemp(), "lines.dxf")
        fileio.export_dxf(self.p, self.s, path, include_frame=False)
        doc = ezdxf.readfile(path)
        self.assertTrue(doc.linetypes.has_entry(fileio.DXF_DASHED))
        dashed = [e for e in doc.modelspace() if e.dxf.get("linetype", "") ==
                  fileio.DXF_DASHED]
        self.assertEqual(len(dashed), 1)
        self.assertAlmostEqual(dashed[0].dxf.ltscale, 8.0)
        # (a dashed layer: KZDASHED on the layer, its objects ByLayer scaled to the sheet)
        with self.p.edit("layer") as ed:
            ed.layer("WIRES", self.p.layers["WIRES"].to_dict(),
                     dict(self.p.layers["WIRES"].to_dict(), linetype="dashed"))
        path3 = os.path.join(tempfile.mkdtemp(), "layer.dxf")
        fileio.export_dxf(self.p, self.s, path3, include_frame=False)
        doc3 = ezdxf.readfile(path3)
        self.assertEqual(doc3.layers.get("WIRES").dxf.linetype, fileio.DXF_DASHED)
        on = [e for e in doc3.modelspace() if e.dxf.layer == "WIRES" and
              e.dxftype() == "LWPOLYLINE"]
        self.assertTrue(on)
        self.assertTrue(all(e.dxf.get("linetype", "BYLAYER").upper() == "BYLAYER" and
                            abs(e.dxf.ltscale - 4.0) < 1e-9 for e in on))
        ents, _rep = fileio.read_dxf(path)
        got = [(e.kind, round(e.dash, 6), e.fixed) for e in ents if M.can_dash(e) and e.dash]
        self.assertEqual(got, [("line", 0.5, True)])
        # (a DXF's own dashed line type, on the layer: its first dash times the scales)
        doc = ezdxf.new("R2013", setup=True)
        doc.header["$LTSCALE"] = 2.0
        doc.header["$INSUNITS"] = 1                     # (inches)
        doc.layers.add("HID", linetype="DASHED")
        doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "HID"})
        doc.modelspace().add_circle((0, 0), 1, dxfattribs={"linetype": "DASHED",
                                                            "ltscale": 0.5})
        doc.modelspace().add_line((0, 5), (10, 5))
        path2 = os.path.join(tempfile.mkdtemp(), "theirs.dxf")
        doc.saveas(path2)
        first = next(t.value for t in doc.linetypes.get("DASHED").pattern_tags.tags
                     if t.code == 49 and t.value > 0)
        ents, _rep = fileio.read_dxf(path2)
        got = sorted(((e.kind, None if e.dash is None else round(e.dash, 6))
                      for e in ents if M.can_dash(e)),
                     key=lambda g: (g[0], g[1] is not None, g[1] or 0))
        # (a whole line comes in ByLayer)
        self.assertEqual(got, [("circle", round(first, 6)), ("line", None),
                               ("line", round(2 * first, 6))])


class InEditBlock(unittest.TestCase):
    """The 4th pole's link: a line of a symbol made dashed in Edit block, every copy too."""
    def setUp(self):
        from PySide6.QtWidgets import QMessageBox
        self.win, self.v = window()
        self.win.library.folder = tempfile.mkdtemp()
        self.d = M.BlockDef("Dash link test", "symbol",
                            [M.Line((0.0, 0.0), (0.0, 1.0)), M.Line((0.5, 0.0), (0.5, 1.0))],
                            pins=[{"name": "1", "pos": (0.0, 0.0)}], prefix="DS")
        self.win.library.save_block(self.d)
        self.p = self.v.project
        with self.p.edit("block") as ed:
            ed.block(M.BlockDef.from_dict(self.d.to_dict()))
            self.ins = ed.add(self.v.sheet(), M.Insert(self.d.name, (5, 5), 0.0, 1.0, False,
                                                       {"TAG": "DS1"}, self.p.blocks[self.d.name]))
        self._q = QMessageBox.question
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

    def tearDown(self):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.question = self._q
        for i in range(self.win.tabs.count()):
            p = self.win.tabs.widget(i).project
            p.saved_at = len(p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_made_dashed_and_saved(self):
        doc = self.win.edit_block("symbol", self.d.name)
        s = doc.view.sheet()
        link = min((e for e in s.entities.values() if isinstance(e, M.Line)),
                   key=lambda e: -e.p1[0])
        doc.view.set_selection({link.id})
        self.win.props_fill()
        groups = dict(props_panel.fields_for(self.win, doc.project, s, [link]))
        f = {g.key: g for g, _v, _x in groups["General"]}["linetype"]
        self.win.props_apply(f, "dashed")
        self.assertTrue(s.entities[link.id].dash)
        self.assertTrue(self.win.save_block())
        saved = self.win.library.get("symbol", self.d.name)
        self.assertEqual(sorted(bool(e.dash) for e in saved.entities
                                if isinstance(e, M.Line)), [False, True])
        placed = self.v.sheet().entities[self.ins.id]
        self.assertEqual(sorted(bool(w.dash) for w in placed.world_entities()
                                if isinstance(w, M.Line)), [False, True])


if __name__ == "__main__":
    unittest.main()
