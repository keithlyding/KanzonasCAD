"""Layers kept inside blocks (Benji, Dec 15 2026: their AutoCAD LT blocks had "an Airgaps layer
which was a non-printing layer that we made based on the manufacturer documentation of air
gaps needed. I don't see any way to add or edit layers in a block"): a piece drawn in a block's
tab on a layer of its own keeps that layer, and the block keeps the layer (its color, Print,
line type); a copy placed draws it on that layer, so a layer that doesn't print shows the air
gaps on the screen and leaves them off a print; pieces on layer 0 are drawn on the copy's
layer as before; the project gets the layer when the block comes in; Check project boxes a
footprint without its non-printing clearances."""
import os
import tempfile
import unittest

from tests.test_0311_marks_never_print import count
from tests import test_0367_layer_print as LP
from tests.util import APP, window

from kanzonascad import block_editor as BE
from kanzonascad import checks, fileio
from kanzonascad import model as M

RED = "#ff0000"


def relay_fp():
    return M.BlockDef("Relay base", "footprint",
                      [M.Polyline([(0, 0), (1, 0), (1, 2), (0, 2)], True)])


def with_airgaps(defn, plot=False):
    """defn as its tab saves it with a rectangle drawn round it on a new layer AIRGAPS (red,
    Print off) and a line drawn on layer 0."""
    p, sess = BE.open_block(defn)
    s = p.sheets[0]
    p.layers["AIRGAPS"] = M.Layer("AIRGAPS", RED, plot=plot)
    ox, oy = sess.offset
    s._put(M.Polyline([(ox - 1, oy - 1), (ox + 2, oy - 1), (ox + 2, oy + 3), (ox - 1, oy + 3)],
                      True, layer="AIRGAPS"))
    s._put(M.Line((ox, oy + 1), (ox + 1, oy + 1), layer="0"))
    return BE.to_block(p, sess).defn


class BlockLayersTest(unittest.TestCase):
    def test_the_tab_keeps_a_layer_of_its_own(self):
        d = with_airgaps(relay_fp())
        self.assertEqual(sorted(d.layers), ["AIRGAPS"])
        self.assertEqual((d.layers["AIRGAPS"]["color"], d.layers["AIRGAPS"]["plot"]),
                         (RED, False))
        self.assertEqual(sorted({e.layer for e in d.entities}), ["0", "AIRGAPS"])
        # (opened again: the layer as it was, the pieces on it)
        p, sess = BE.open_block(d)
        self.assertFalse(p.layers["AIRGAPS"].plot)
        self.assertEqual(p.layers["AIRGAPS"].color, RED)
        again = BE.to_block(p, sess).defn
        self.assertEqual(again.layers, d.layers)
        self.assertEqual(sorted(e.layer for e in again.entities),
                         sorted(e.layer for e in d.entities))

    def test_a_block_with_none_is_as_before(self):
        p, sess = BE.open_block(relay_fp())
        d = BE.to_block(p, sess).defn
        self.assertEqual(d.layers, {})
        self.assertNotIn("layers", d.to_dict())
        self.assertEqual({e.layer for e in d.entities}, {"0"})

    def test_a_copy_draws_its_pieces_on_their_layers(self):
        d = with_airgaps(relay_fp())
        ins = M.Insert(d.name, (5, 5), layer="PANEL", color="#00ff00", defn=d)
        got = {(w.layer, w.color) for w in ins.world_entities() if not isinstance(w, M.Text)}
        self.assertEqual(got, {("AIRGAPS", None), ("PANEL", "#00ff00")})

    def test_the_project_gets_the_layer(self):
        p = M.Project.new()
        d = with_airgaps(relay_fp())
        with p.edit("Insert") as ed:
            M.ensure_block(ed, p, d)
        self.assertFalse(p.layers["AIRGAPS"].plot)
        p.undo()
        self.assertNotIn("AIRGAPS", p.layers)
        # (a project with a layer of that name keeps its own)
        with p.edit("mine") as ed:
            ed.layer("AIRGAPS", None, M.Layer("AIRGAPS", "#0000ff").to_dict())
        with p.edit("Insert") as ed:
            M.ensure_block(ed, p, d)
        self.assertEqual((p.layers["AIRGAPS"].color, p.layers["AIRGAPS"].plot),
                         ("#0000ff", True))

    def test_kept_in_the_file_and_put_back_if_deleted(self):
        p = M.Project.new()
        d = with_airgaps(relay_fp())
        with p.edit("Insert") as ed:
            M.ensure_block(ed, p, d)
        data = p.to_dict()
        data["layers"] = [x for x in data["layers"] if x["name"] != "AIRGAPS"] \
            if isinstance(data["layers"], list) else \
            {k: v for k, v in data["layers"].items() if k != "AIRGAPS"}
        q = M.Project.from_dict(data)
        self.assertEqual(q.blocks[d.name].layers, d.layers)
        self.assertFalse(q.layers["AIRGAPS"].plot)

    def test_check_project_boxes_the_part_not_its_air_gaps(self):
        d = with_airgaps(relay_fp())
        a = M.Insert(d.name, (0, 0), defn=d)
        self.assertEqual(checks.fp_box(a), (0, 0, 1, 2))
        # (a clearance that prints is part of the drawing, as any piece)
        printed = with_airgaps(relay_fp(), plot=True)
        self.assertEqual(checks.fp_box(M.Insert(printed.name, (0, 0), defn=printed)),
                         (-1, -1, 2, 3))

    def test_written_to_dxf_on_its_layer(self):
        import ezdxf
        p = M.Project.new()
        s = p.sheets[0]
        d = with_airgaps(relay_fp())
        with p.edit("Insert") as ed:
            M.ensure_block(ed, p, d)
            ed.add(s, M.Insert(d.name, (5, 5), defn=p.blocks[d.name]))
        path = os.path.join(tempfile.mkdtemp(), "gaps.dxf")
        fileio.export_dxf(p, s, path)
        doc = ezdxf.readfile(path)
        layers = {e.dxf.layer for b in doc.blocks if b.name.upper().startswith("RELAY")
                  for e in b}
        self.assertIn("AIRGAPS", layers)
        self.assertEqual(doc.layers.get("AIRGAPS").dxf.plot, 0)


class AirGapsPrintTest(unittest.TestCase):
    """On the screen, off a print and a PDF (LayerPrintTest's pictures)."""
    screen, printed, pdf = LP.LayerPrintTest.screen, LP.LayerPrintTest.printed, LP.LayerPrintTest.pdf

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        d = with_airgaps(M.BlockDef("Big base", "footprint",
                                    [M.Polyline([(0, 0), (2, 0), (2, 2), (0, 2)], True)]))
        d.layers["AIRGAPS"]["color"] = "#00c000"
        with self.p.edit("Insert") as ed:
            M.ensure_block(ed, self.p, d)
            ed.add(self.s, M.Insert(d.name, (4, 3), defn=self.p.blocks[d.name]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_shown_on_the_screen_not_printed(self):
        self.assertGreater(count(self.screen(), "#00c000"), 20)
        self.assertEqual(count(self.printed(), "#00c000"), 0)
        self.assertEqual(count(self.pdf(), "#00c000"), 0)


if __name__ == "__main__":
    unittest.main()
