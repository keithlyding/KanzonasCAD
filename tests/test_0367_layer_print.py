"""A layer shown but not printed (the owner, Dec 10 2026: "Am I able to make a layer visible
but not printable?", then yes to a Print switch per layer, left out of PDFs too): Layers'
Print, as AutoCAD's Plot. Off, the layer's objects are drawn on the screen, picked and edited
as ever, and left out of a print (print_out.paint_sheet) and a PDF (fileio.export_pdf); its
wire numbers with them; kept in the project, undone in one step, and carried to a DXF as the
layer's plot flag. A layer turned off isn't drawn anywhere, as before."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPainter

from tests.test_0311_marks_never_print import count
from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import dialogs, fileio, print_out, wirenums
from kanzonascad import model as M

DPI = 40
GREEN = "#00c000"
STAMP = "kanzonascad.sheetframe.stamp_now"


class LayerPrintTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("setup") as ed:
            ed.layer("GUIDES", None, M.Layer("GUIDES", GREEN).to_dict())
            ed.add(self.s, M.Hatch([[(3.0, 3.0), (9.0, 3.0), (9.0, 7.0), (3.0, 7.0)]],
                                   "SOLID", layer="GUIDES"))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def set(self, name, **change):
        return C.set_layers(self.v, "Layer", {name: change})

    def screen(self):
        w, h = self.s.paper()
        img = QImage(int(w * DPI), int(h * DPI), QImage.Format_ARGB32)
        img.fill(Qt.white)
        qp = QPainter(img)
        qp.scale(DPI, -DPI)
        qp.translate(0, -h)
        self.v.renderer().paint(qp)
        qp.end()
        return img

    def printed(self):
        w, h = self.s.paper()
        img = QImage(int(w * DPI), int(h * DPI), QImage.Format_ARGB32)
        img.fill(Qt.white)
        qp = QPainter(img)
        with mock.patch(STAMP, lambda: "12/10/2026 3:14 PM"):
            print_out.paint_sheet(qp, self.p, self.s, w, h, DPI, mono=False)
        qp.end()
        return img

    def pdf(self):
        from PySide6.QtPdf import QPdfDocument
        path = os.path.join(tempfile.mkdtemp(), "print.pdf")
        fileio.export_pdf(self.p, path, [self.s], mono=False, links=False)
        doc = QPdfDocument()
        doc.load(path)
        size = doc.pagePointSize(0)
        f = DPI / 72.0
        img = doc.render(0, QSize(int(size.width() * f), int(size.height() * f)))
        doc.close()
        return img.convertToFormat(QImage.Format_ARGB32)

    def test_shown_on_the_screen_left_off_a_print_and_a_pdf(self):
        for out in (self.screen(), self.printed(), self.pdf()):
            self.assertGreater(count(out, GREEN), 100)
        self.assertEqual(self.set("GUIDES", plot=False), 1)
        self.assertGreater(count(self.screen(), GREEN), 100)
        self.assertEqual(count(self.printed(), GREEN), 0)
        self.assertEqual(count(self.pdf(), GREEN), 0)
        # (still picked and edited on the screen: not hidden, not locked)
        self.assertTrue(self.v.layer_visible("GUIDES"))
        self.assertFalse(self.p.layers["GUIDES"].locked)
        # (one Undo prints it again)
        self.p.undo()
        self.assertTrue(self.p.layers["GUIDES"].plot)
        self.assertGreater(count(self.printed(), GREEN), 100)

    def test_a_layer_off_is_drawn_nowhere_as_before(self):
        self.set("GUIDES", visible=False)
        self.assertEqual(count(self.screen(), GREEN), 0)
        self.assertEqual(count(self.printed(), GREEN), 0)

    def test_kept_in_the_project_and_a_dxf(self):
        self.set("GUIDES", plot=False)
        d = self.p.layers["GUIDES"].to_dict()
        self.assertIs(d["plot"], False)
        self.assertNotIn("plot", self.p.layers["0"].to_dict())     # (printed: as before)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertFalse(q.layers["GUIDES"].plot)
        self.assertTrue(q.layers["0"].plot)
        import ezdxf
        path = os.path.join(tempfile.mkdtemp(), "plot.dxf")
        fileio.export_dxf(self.p, self.s, path)
        doc = ezdxf.readfile(path)
        self.assertEqual(doc.layers.get("GUIDES").dxf.plot, 0)
        self.assertEqual(doc.layers.get("SYMBOLS").dxf.plot, 1)

    def drawn_texts(self, out):
        """The texts each renderer of out() drew among the wire numbers and cross-references,
        [(printing, {texts})]."""
        from kanzonascad import render
        got = []
        real, orig = render.SheetRenderer._paint_xrefs, render.draw_texts

        def spy(renderer, painter, outlines, view=None):
            texts = set()

            def draw(pt, items, *a, **k):
                texts.update(it[1] for it in items)
                return orig(pt, items, *a, **k)
            with mock.patch.object(render, "draw_texts", draw):
                real(renderer, painter, outlines, view)
            got.append((renderer.printing, texts))
        with mock.patch.object(render.SheetRenderer, "_paint_xrefs", spy):
            out()
        return got

    def test_wire_numbers_go_with_their_wires_layer(self):
        with self.p.edit("wire") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 9.0), (10.0, 9.0)], layer="WIRES"))
        num = self.s.entities[w.id].num
        self.assertTrue(num)
        # (near both ends of a long wire: each on its layer)
        self.assertEqual({t.layer for t in wirenums.labels(self.p, self.s) if t.text == num},
                         {"WIRES"})
        (pr, texts), = self.drawn_texts(self.printed)
        self.assertTrue(pr)
        self.assertIn(num, texts)
        self.set("WIRES", plot=False)
        (pr, texts), = self.drawn_texts(self.printed)
        self.assertNotIn(num, texts)
        (pr, texts), = self.drawn_texts(self.screen)
        self.assertFalse(pr)
        self.assertIn(num, texts)
        # (a layer off: its wires' numbers hidden on the screen too, as the manual says of a
        # hidden layer)
        self.set("WIRES", visible=False)
        (pr, texts), = self.drawn_texts(self.screen)
        self.assertNotIn(num, texts)

    def test_the_layers_window_and_list(self):
        dlg = dialogs.LayersDialog(self.win, self.p, "0")
        row = [dlg.table.item(r, 0).data(Qt.UserRole)
               for r in range(dlg.table.rowCount())].index("GUIDES")
        col = dlg.COLS.index("Print")
        self.assertEqual(dlg.table.item(row, col).text(), "Yes")
        dlg._clicked(row, col)
        self.assertFalse(self.p.layers["GUIDES"].plot)
        self.assertEqual(dlg.table.item(row, col).text(), "No")
        self.assertEqual(self.p.undo_stack[-1].name, "Layer")
        dlg.close()
        # (the layer list beside the layer box: a printer per layer)
        self.win._set_layer_state("GUIDES", plot=True)
        self.assertTrue(self.p.layers["GUIDES"].plot)
        self.assertEqual(self.p.undo_stack[-1].name, "Layer GUIDES printed")


if __name__ == "__main__":
    unittest.main()
