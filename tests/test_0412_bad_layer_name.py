"""A project file whose objects have no layer name or a number for one (damaged or edited by
hand) opens with each such object on its kind's own layer, as when it has none, and draws,
lists its layers and exports (Perplexity's test report, Dec 23 2026: such a file opened, then
the layer list, drawing, DXF and PDF export failed)."""
import json
import os
import shutil
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import model as M


class BadLayerNameTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def damaged(self, bad):
        p = M.Project()
        sh = M.Sheet("One")
        with p.edit("Draw") as ed:
            ed.add_sheet(sh)
            ed.add(sh, M.Line((0, 0), (2, 0), layer="0"))
            ed.add(sh, M.Wire([(0, 1), (2, 1)]))
            ed.add(sh, M.Text((0, 2), "NOTE", 0.125, layer="0"))
        path = os.path.join(self.dir, "damaged.kzcad")
        p.save(path)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        found = 0
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if x.get("kind") in ("line", "wire", "text") and "layer" in x:
                    x["layer"] = bad
                    found += 1
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
        self.assertEqual(found, 3)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return path

    def test_no_name_or_a_number_opens_on_the_kinds_layer(self):
        for bad in (None, 5, "", 2.5, ["x"]):
            p = M.Project.load(self.damaged(bad))
            layers = sorted((e.kind, e.layer) for e in p.sheets[0].entities.values())
            self.assertEqual(layers, [("line", "0"), ("text", "0"), ("wire", "WIRES")], bad)

    def test_it_draws_lists_layers_and_exports(self):
        path = self.damaged(None)
        p = M.Project.load(path)
        fileio.export_dxf(p, p.sheets[0], os.path.join(self.dir, "out.dxf"))
        fileio.export_pdf(p, os.path.join(self.dir, "out.pdf"))
        self.assertGreater(os.path.getsize(os.path.join(self.dir, "out.pdf")), 0)
        win, v = window()
        try:
            win.open_path(path)
            d = win.doc()
            d.grab()
            self.assertIn("WIRES", d.project.layers)
            APP.processEvents()
        finally:
            for i in range(win.tabs.count()):
                dd = win.tabs.widget(i)
                dd.project.saved_at = len(dd.project.undo_stack)
            win.close()


if __name__ == "__main__":
    unittest.main()
