"""A symbol's tag and attributes at sizes of their own (the owner, Dec 10 2026: "I can't edit
the height of the labels for schematic symbols??"; the answers: the tag and attributes, per
symbol in the Properties panel, as footprints have it). Text lines' Text size on a symbol is
its own size on paper on that copy (Insert.label_sizes, label_k), blank for the project's Tag
height or its block's; one undoable step for every symbol selected; kept through a change of
the project's Tag height, a sheet's scale, save and open, a copy and DXF; the pin names keep
following the tag height."""
import os
import tempfile

from tests.test_025_properties_panel import Base

from kanzonascad import fileio
from kanzonascad import model as M


class SymbolTextSizeTest(Base):
    def setUp(self):
        super().setUp()
        self.motor = self.win.library.get("symbol", "Motor 3-phase")
        with self.p.edit("blocks") as ed:
            ed.block(self.motor)

    def desc_height(self, e):
        got = [a["height"] * e.scale for n, _q, _ang, a in e.attr_spots() if n == "HP"]
        self.assertEqual(len(got), 1)
        return got[0]

    def test_tag_and_description_sized_in_properties(self):
        k = self.s.k()
        c = self.add(self.motor, (5, 5), attrs={"TAG": "M101", "HP": "5"}, tag_h=0.1 * k)
        plain_desc = self.desc_height(c)
        pins = [t.height for t in c.pin_texts()]
        self.win.properties()
        self.select(c)
        self.assertEqual(self.w("size_TAG").placeholderText(), "0.1, the project's")    # (0.37.4: whose it is)
        n = len(self.p.undo_stack)
        self.type("size_TAG", "0.25")
        self.type("size_HP", "0.18")
        self.assertEqual(len(self.p.undo_stack), n + 2)
        got = self.s.entities[c.id]
        self.assertEqual(got.label_sizes, {"TAG": 0.25, "HP": 0.18})
        self.assertAlmostEqual(got.tag_text().height, 0.25 * k)
        self.assertAlmostEqual(self.desc_height(got), 0.18 * k)
        self.assertEqual([t.height for t in got.pin_texts()], pins)
        # (drawn at that size: the texts the sheet draws for it)
        drawn = {t.text: t.height for t in got.world_entities() if isinstance(t, M.Text)}
        self.assertAlmostEqual(drawn["M101"], 0.25 * k)
        self.assertAlmostEqual(drawn[M.attr_display("HP", "5")], 0.18 * k)
        # (blank: back to the project's and the block's)
        self.type("size_TAG", "")
        got = self.s.entities[c.id]
        self.assertEqual(got.label_sizes, {"HP": 0.18})
        self.assertAlmostEqual(got.tag_text().height, 0.1 * k)
        for _i in range(3):                 # (the three changes: one step each)
            self.win.undo()
        got = self.s.entities[c.id]
        self.assertEqual(got.label_sizes, {})
        self.assertAlmostEqual(self.desc_height(got), plain_desc)

    def test_several_at_once_and_the_project_tag_height(self):
        k = self.s.k()
        a = self.add(self.coil, (5, 5), attrs={"TAG": "CR1"}, tag_h=0.1 * k)
        b = self.add(self.coil, (9, 5), attrs={"TAG": "CR2"}, tag_h=0.1 * k)
        c = self.add(self.coil, (13, 5), attrs={"TAG": "CR3"}, tag_h=0.1 * k)
        self.win.properties()
        self.select(a, b)
        n = len(self.p.undo_stack)
        self.type("size_TAG", "0.2")
        self.assertEqual(len(self.p.undo_stack), n + 1)
        for e in (a, b):
            self.assertAlmostEqual(self.s.entities[e.id].tag_text().height, 0.2 * k)
        # (the project's Tag height moves the others, not a size of its own)
        with self.p.edit("tag height") as ed:
            ed.project_settings({"tag_height": 0.15})
        self.assertAlmostEqual(self.s.entities[a.id].tag_text().height, 0.2 * k)
        self.assertAlmostEqual(self.s.entities[c.id].tag_text().height, 0.15 * k)

    def test_kept_by_scale_save_copy_and_dxf(self):
        k = self.s.k()
        c = self.add(self.motor, (5, 5), attrs={"TAG": "M101", "HP": "5"},
                     tag_h=0.1 * k, label_sizes={"TAG": 0.3, "HP": 0.2})
        self.assertEqual(self.s.entities[c.id].label_k, k)
        # (its sheet at twice the scale: the same size on paper)
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, self.s.scale / 2)
        k2 = self.s.k()
        self.assertAlmostEqual(k2, 2 * k)
        got = self.s.entities[c.id]
        self.assertAlmostEqual(got.tag_text().height, 0.3 * k2)
        self.assertAlmostEqual(self.desc_height(got), 0.2 * k2)
        path = os.path.join(tempfile.mkdtemp(), "sizes.kzcad")
        self.p.save(path, backups=0)
        q = M.Project.load(path)
        back = q.sheets[0].entities[c.id]
        self.assertEqual(back.label_sizes, {"TAG": 0.3, "HP": 0.2})
        self.assertAlmostEqual(back.tag_text().height, 0.3 * k2)
        self.assertAlmostEqual(got.copy().tag_text().height, 0.3 * k2)
        dxf = os.path.join(tempfile.mkdtemp(), "sizes.dxf")
        fileio.export_dxf(self.p, self.s, dxf)
        import ezdxf
        hs = {t.dxf.text: t.dxf.height for ref in ezdxf.readfile(dxf).modelspace().query(
            "INSERT") for t in ref.attribs}
        self.assertAlmostEqual(hs["M101"], 0.3 * k2, places=6)
        self.assertAlmostEqual(hs[M.attr_display("HP", "5")], 0.2 * k2, places=6)
