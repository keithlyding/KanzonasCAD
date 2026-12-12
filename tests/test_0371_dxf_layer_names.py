"""A layer whose name AutoCAD refuses (the owner, Dec 12 2026: Export this sheet to DXF...
stopped with 'Invalid value 480V BLK-3/0 for attribute "name" in entity LAYER'): DXF layer
names can't hold < > / \\ " : ; ? * = `, so such a layer goes out renamed (480V BLK-3_0), its
objects with it, and the rest of the export as before."""
import os
import tempfile
import unittest

import ezdxf

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import model as M

BAD = "480V BLK-3/0"


class DxfLayerNamesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        with self.p.edit("layers") as ed:
            ed.layer(BAD, None, M.Layer(BAD, "#ff0000", awg="3/0", wire_color="BLK",
                                        wire=True).to_dict())
            ed.layer("A/B", None, M.Layer("A/B", "#00ff00").to_dict())
            ed.layer("A_B", None, M.Layer("A_B", "#0000ff").to_dict())
        with self.p.edit("draw") as ed:
            ed.add(self.s, M.Wire([[1.0, 1.0], [5.0, 1.0]], layer=BAD))
            ed.add(self.s, M.Line((1.0, 3.0), (5.0, 3.0), layer="A/B"))
            ed.add(self.s, M.Line((1.0, 4.0), (5.0, 4.0), layer="A_B"))
            ed.add(self.s, M.Insert("Relay coil", (8.0, 5.0), 0.0, 1.0, False,
                                    {"TAG": "CR1"}, lib.get("symbol", "Relay coil"), 0.1,
                                    layer=BAD))
        self.path = os.path.join(tempfile.mkdtemp(), "x.dxf")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def export(self, **kw):
        fileio.export_dxf(self.p, self.s, self.path, **kw)
        return ezdxf.readfile(self.path)

    def on(self, doc, layer, kind):
        return [e for e in doc.modelspace().query(kind) if e.dxf.layer == layer]

    def test_renamed_with_its_objects(self):
        doc = self.export()
        self.assertFalse(doc.layers.has_entry(BAD))
        lay = doc.layers.get("480V BLK-3_0")
        self.assertEqual(lay.rgb, (255, 0, 0))
        self.assertTrue(self.on(doc, "480V BLK-3_0", "LINE LWPOLYLINE POLYLINE"))
        self.assertEqual(len(self.on(doc, "480V BLK-3_0", "INSERT")), 1)
        # (the wire's number goes out on WIRES as always; the project itself is unchanged)
        self.assertIn(BAD, self.p.layers)
        self.assertEqual(self.s.wires()[0].layer, BAD)

    def test_blocks_broken_up_too(self):
        doc = self.export(blocks=False)
        self.assertFalse(self.on(doc, "480V BLK-3_0", "INSERT"))
        self.assertGreater(len(self.on(doc, "480V BLK-3_0", "LINE LWPOLYLINE POLYLINE ARC "
                                                            "CIRCLE")), 1)

    def test_a_name_taken_gets_a_number(self):
        doc = self.export()
        self.assertEqual(doc.layers.get("A_B").rgb, (0, 0, 255))
        self.assertEqual(doc.layers.get("A_B_2").rgb, (0, 255, 0))
        self.assertEqual(len(self.on(doc, "A_B_2", "LINE")), 1)
        self.assertEqual(len(self.on(doc, "A_B", "LINE")), 1)

    def test_names(self):
        self.assertEqual(fileio.dxf_layer_names({"WIRES": 1, "a<b>": 1, "x:y": 1}),
                         {"a<b>": "a_b_", "x:y": "x_y"})
        self.assertEqual(fileio.dxf_layer_names({"///": 1}), {"///": "___"})


if __name__ == "__main__":
    unittest.main()
