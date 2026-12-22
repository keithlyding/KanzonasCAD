"""Export to DWG (0.41, the owner: "We need legitimate dwg Autocad electrical style full round
trip functionality"). A sheet goes out as the drawing Export to DXF writes, in a DWG
(dwgwrite), and comes back through the DWG reader as the DXF does through the DXF reader:
the same objects, symbols with their attributes and roles, texts with their styles, dashes,
hatches, pictures. What a DWG can't hold (groups; colors outside AutoCAD 2000's 255) is said.

The DWG reader learned what it needed for that (block descriptions, pictures, text styles,
line types, angles, a solid hatch's color), for every DWG."""
import collections
import os
import tempfile
import unittest
from unittest import mock

from tests.util import window

from kanzonascad import dwgwrite
from kanzonascad import fileio
from kanzonascad import model as M


def _key(e):
    d = e.to_dict()
    d.pop("id", None)
    return repr(sorted(d.items()))


def _without_groups(ents):
    """The objects as the readers give them, their DXF group left out (a DWG has none)."""
    out = []
    for e in ents:
        d = e.to_dict()
        d.pop("id", None)
        d.pop("group", None)
        out.append(repr(sorted(d.items())))
    return collections.Counter(out)


class RoundTrip(unittest.TestCase):
    """Every sheet of the battery's project with every kind of object, out to DXF and to
    DWG: what each reader gives back is the same."""

    @classmethod
    def setUpClass(cls):
        from tests.battery import mixed_project, sample_dxf
        cls.folder = tempfile.mkdtemp()
        cls.win, _v = window()
        cls.p = mixed_project(cls.win)
        fileio.import_dxf(cls.p, cls.p.sheets[0], sample_dxf(cls.folder), at=(20, 6))
        cls.out = []
        for i, s in enumerate(cls.p.sheets):
            dxf = os.path.join(cls.folder, "s%d.dxf" % i)
            dwg = os.path.join(cls.folder, "s%d.dwg" % i)
            fileio.export_dxf(cls.p, s, dxf)
            notes = dwgwrite.export_dwg(cls.p, s, dwg)
            cls.out.append((fileio.read_dxf(dxf), fileio.read_dwg(dwg), notes, dwg))

    def test_every_sheet_comes_back_as_from_dxf(self):
        self.assertGreater(len(self.out), 1)
        for i, ((a, _ra), (b, rb), _n, _p) in enumerate(self.out):
            self.assertEqual(rb["reader"], "KanzonasCAD")
            self.assertEqual(rb["skipped"], {}, i)
            self.assertEqual(_without_groups(a), _without_groups(b), "sheet %d" % i)

    def test_every_kind_went_through(self):
        (a, _ra), (b, _rb), _n, _p = self.out[0]
        kinds = collections.Counter(e.kind for e in b)
        for k in ("line", "polyline", "circle", "arc", "text", "mtext", "hatch", "insert",
                  "picture"):
            self.assertIn(k, kinds)
        self.assertEqual(kinds, collections.Counter(e.kind for e in a))

    def test_symbols_keep_their_attributes_and_role(self):
        (a, _ra), (b, _rb), _n, _p = self.out[0]
        ia = sorted(_key(e) for e in a if e.kind == "insert")
        ib = sorted(_key(e) for e in b if e.kind == "insert")
        self.assertEqual(ia, ib)
        motor = [e for e in b if e.kind == "insert" and e.attrs.get("TAG") == "MTR1"]
        self.assertEqual(len(motor), 1)
        self.assertEqual(motor[0].attrs.get("HP"), "5HP")
        self.assertEqual(motor[0].attr_at["HP"][2], 90.0)

    def test_bold_dashed_and_colored(self):
        (_a, _ra), (b, _rb), _n, _p = self.out[0]
        self.assertTrue(any(e.kind == "text" and e.text == "CAUTION" and e.style == "b"
                            for e in b))
        self.assertTrue(any(e.kind == "arc" and getattr(e, "dash", None) for e in b))
        self.assertTrue(any(e.kind == "hatch" and e.pattern == "SOLID" and e.color == "#ff0000"
                            for e in b))

    def test_picture_written_beside_the_dwg(self):
        (_a, _ra), (b, _rb), _n, path = self.out[0]
        pics = [e for e in b if e.kind == "picture"]
        self.assertEqual(len(pics), 1)
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(path),
                                                    "s0-picture-1.png")))

    def test_what_a_dwg_cant_keep_is_said(self):
        lost, colors = self.out[0][2]
        self.assertEqual(len(lost), 1, lost)
        self.assertIn("1 group(s) came out as their objects, ungrouped", lost[0])
        self.assertIn("#FF3030 became #FF3F00", colors)         # (the WIRES layer's red)
        self.assertFalse(any(c.startswith("#FF0000") for c in colors))  # (one of the 255)
        self.assertEqual(self.out[1][2][0], [])                 # (no group on sheet 2)


class Writing(unittest.TestCase):

    def project(self):
        p = M.Project.new()
        with p.edit("draw") as ed:
            ed.add(p.sheets[0], M.Line((1, 1), (5, 1)))
        return p

    def test_a_failed_write_leaves_the_old_file(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "s.dwg")
        with open(path, "wb") as f:
            f.write(b"old")
        p = self.project()
        import ezdwg

        def full(self, *a, **k):
            with open(a[0], "wb") as f:
                f.write(b"part")
            raise OSError(28, "No space left on device")
        with mock.patch.object(type(ezdwg.new()), "save", full):
            with self.assertRaises(OSError):
                dwgwrite.export_dwg(p, p.sheets[0], path)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"old")
        self.assertEqual(os.listdir(folder), ["s.dwg"])

    def test_inches_and_autocad_2000(self):
        import ezdwg
        p = self.project()
        path = os.path.join(tempfile.mkdtemp(), "s.dwg")
        lost, colors = dwgwrite.export_dwg(p, p.sheets[0], path)
        self.assertEqual(lost, [])
        self.assertIn("#FF3030 became #FF3F00", colors)
        doc = ezdwg.read(path)
        self.assertEqual(doc.version, "AC1015")
        self.assertEqual(doc.header_variables().get("insunits"), 1)

    def test_only_the_styles_and_line_types_used(self):
        import ezdxf
        doc = ezdxf.new("R2013", setup=True)
        doc.linetypes.add("KZDASHED", [0.125, 0.0625, -0.0625])
        doc.modelspace().add_line((0, 0), (1, 0), dxfattribs={"linetype": "KZDASHED"})
        d, notes = dwgwrite.to_drawing(doc)
        self.assertEqual(sorted(d.linetypes), ["KZDASHED"])
        self.assertEqual(d.linetypes["KZDASHED"]["dashes"], [0.0625, -0.0625])
        self.assertEqual(sorted(d.text_styles), ["Standard"])
        self.assertEqual(notes, [])

    def test_a_turned_hatch_keeps_its_spacing(self):
        # (the sweep, seeds 14404 and 14412: ezdwg's writer turns a pattern line's offset by
        # its angle, so the DXF's, already turned, came out turned twice: a 45-degree LINES
        # hatch 0.125" apart was 0.088" apart in the DWG, in AutoCAD too)
        import ezdwg
        import ezdxf
        p = M.Project.new()
        with p.edit("hatch") as ed:
            for k, a in enumerate((0.0, 30.0, 45.0, 135.0)):
                ed.add(p.sheets[0], M.Hatch([[(k, 0), (k + 0.5, 0), (k + 0.5, 1), (k, 1)]],
                                            pattern="LINES", angle=a, spacing=0.125))
        folder = tempfile.mkdtemp()
        dxf, dwg = os.path.join(folder, "h.dxf"), os.path.join(folder, "h.dwg")
        fileio.export_dxf(p, p.sheets[0], dxf)
        dwgwrite.export_dwg(p, p.sheets[0], dwg)
        want = [[tuple(ln.offset) for ln in h.pattern.lines]
                for h in ezdxf.readfile(dxf).modelspace().query("HATCH")]
        got = [[ln["offset"] for ln in h.dxf["pattern_lines"]]
               for h in ezdwg.read(dwg).modelspace().query("HATCH")]
        self.assertEqual(len(got), 4)
        for w, g in zip(want, got):
            for a, b in zip(w, g):
                self.assertAlmostEqual(a[0], b[0], places=12)
                self.assertAlmostEqual(a[1], b[1], places=12)
        back, _rep = fileio.read_dwg(dwg)
        self.assertEqual(sorted(round(h.spacing, 9) for h in back if isinstance(h, M.Hatch)),
                         [0.125] * 4)

    def test_a_pattern_hatch_keeps_its_color(self):
        # (the sweep, seed 14605: a yellow ANSI31 hatch came back with no color, ezdxf's
        # add_hatch making it 7 and only a solid one's color put back)
        p = M.Project.new()
        with p.edit("hatch") as ed:
            for k, pat in enumerate(("ANSI31", "LINES", "SOLID")):
                ed.add(p.sheets[0], M.Hatch([[(k, 0), (k + 0.5, 0), (k + 0.5, 1), (k, 1)]],
                                            pattern=pat, angle=30.0, spacing=0.125,
                                            color="#ffff00"))
        dwg = os.path.join(tempfile.mkdtemp(), "h.dwg")
        dwgwrite.export_dwg(p, p.sheets[0], dwg)
        back, _rep = fileio.read_dwg(dwg)
        self.assertEqual(sorted((h.pattern, h.color) for h in back if isinstance(h, M.Hatch)),
                         [("ANSI31", "#ffff00"), ("LINES", "#ffff00"), ("SOLID", "#ffff00")])


class ReaderForAnyDwg(unittest.TestCase):
    """What the DWG reader learned, on a DWG made by ezdwg alone (any program's would do)."""

    def read(self, build):
        import ezdwg
        d = ezdwg.new("AC1015")
        d.header["insunits"] = 1
        build(d)
        path = os.path.join(tempfile.mkdtemp(), "a.dwg")
        d.save(path, strict=False)
        ents, rep = fileio.read_dwg(path)
        self.assertEqual(rep["reader"], "KanzonasCAD")
        return ents

    def test_a_solid_hatch_keeps_its_color(self):
        ents = self.read(lambda d: d.modelspace().add_hatch([[(0, 0), (1, 0), (1, 1)]],
                                                            color_index=1))
        self.assertEqual([(e.kind, e.color) for e in ents], [("hatch", "#ff0000")])

    def test_a_dashed_layer_and_line_type_scale(self):
        def build(d):
            d.linetypes["DASH2"] = {"description": "", "dashes": [0.25, -0.125]}
            d.layers["HIDDEN"] = {"color_index": 2, "linetype": "DASH2"}
            d.modelspace().add_line((0, 0), (4, 0), layer="HIDDEN")
            d.modelspace().add_line((0, 1), (4, 1), linetype="DASH2", linetype_scale=2.0)
        ents = self.read(build)
        self.assertEqual(sorted(e.dash for e in ents), [0.25, 0.5])

    def test_text_style_font_makes_bold(self):
        def build(d):
            d.text_styles["HEAVY"] = {"font": "arialbd.ttf"}
            d.modelspace().add_text("BOLD", (0, 0, 0), 0.2, style="HEAVY")
            d.modelspace().add_text("PLAIN", (0, 1, 0), 0.2)
        ents = self.read(build)
        self.assertEqual(sorted((e.text, e.style) for e in ents),
                         [("BOLD", "b"), ("PLAIN", "")])

    def test_angles_as_drawn(self):
        def build(d):
            d.modelspace().add_arc((0, 0, 0), 1.0, 30.0, 200.0)
            d.modelspace().add_text("T", (0, 0, 0), 0.2, rotation=30.0)
        ents = self.read(build)
        arc = [e for e in ents if e.kind == "arc"][0]
        text = [e for e in ents if e.kind == "text"][0]
        self.assertEqual((arc.start, arc.end, text.angle), (30.0, 200.0, 30.0))

    def test_an_angle_keeps_its_digits(self):
        # (only the radians' noise is taken off: 348.6900675288111, an arrow turned along a
        # slanted wire, came back 348.690067529: the sweep, seed 14405)
        def build(d):
            d.modelspace().add_text("T", (0, 0, 0), 0.2, rotation=348.6900675288111)
            d.modelspace().add_arc((0, 0, 0), 1.0, 98.921687395748, 81.078312604252)
        ents = self.read(build)
        text = [e for e in ents if e.kind == "text"][0]
        arc = [e for e in ents if e.kind == "arc"][0]
        self.assertAlmostEqual(text.angle, 348.6900675288111, places=11)
        self.assertAlmostEqual(arc.start, 98.921687395748, places=11)
        self.assertAlmostEqual(arc.end, 81.078312604252, places=11)

    def test_a_picture_beside_it(self):
        from PySide6.QtGui import QColor, QImage

        def build(d):
            folder = tempfile.mkdtemp()
            img = QImage(40, 20, QImage.Format_RGB32)
            img.fill(QColor("#2060a0"))
            img.save(os.path.join(folder, "logo.png"), "PNG")
            d.image_defs["logo"] = {"file_path": os.path.join(folder, "logo.png"),
                                    "size": (40, 20)}
            d.modelspace().add_image("logo", (1, 1, 0), width=4.0)
        ents = self.read(build)
        self.assertEqual(len(ents), 1)
        pic = ents[0]
        self.assertEqual(pic.kind, "picture")
        self.assertAlmostEqual(pic.width, 4.0)
        self.assertAlmostEqual(pic.height, 2.0)
        self.assertEqual(tuple(pic.pos), (1.0, 1.0))


class Commands(unittest.TestCase):

    def test_export_this_sheet_and_all_sheets(self):
        win, v = window()
        p = v.project
        with p.edit("draw") as ed:
            ed.add(p.sheets[0], M.Line((1, 1), (5, 1), layer="WIRES"))
            ed.add_sheet(p.make_sheet())
        path = os.path.join(tempfile.mkdtemp(), "one.dwg")
        shown = []
        with mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName",
                        return_value=(path, "DWG (*.dwg)")), \
                mock.patch("kanzonascad.main_window.QMessageBox.information",
                           side_effect=lambda *a: shown.append(a[2])):
            win.acts["export_dwg"].trigger()
        ents, _rep = fileio.read_dwg(path)
        self.assertTrue(any(e.kind == "line" and e.layer == "WIRES" for e in ents))
        self.assertEqual(shown, [])                             # (colors alone: no box)
        self.assertIn("color(s) written as the nearest", win.statusBar().currentMessage())
        with p.edit("group") as ed:
            ed.add(p.sheets[0], M.Line((1, 2), (5, 2)).copy(group="G1"))
            ed.add(p.sheets[0], M.Line((1, 3), (5, 3)).copy(group="G1"))
        with mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName",
                        return_value=(path, "DWG (*.dwg)")), \
                mock.patch("kanzonascad.main_window.QMessageBox.information",
                           side_effect=lambda *a: shown.append(a[2])):
            win.acts["export_dwg"].trigger()
        self.assertEqual(len(shown), 1)                         # (a group: said)
        self.assertIn("ungrouped", shown[0])
        self.assertIn("#FF3030 became #FF3F00", shown[0])
        all_dir = tempfile.mkdtemp()
        shown.clear()
        with mock.patch("kanzonascad.main_window.QFileDialog.getExistingDirectory",
                        return_value=all_dir), \
                mock.patch("kanzonascad.main_window.QMessageBox.information",
                           side_effect=lambda *a: shown.append(a[2])):
            win.acts["export_dwg_all"].trigger()
        self.assertEqual(len([f for f in os.listdir(all_dir) if f.endswith(".dwg")]),
                         len(p.sheets))
        self.assertEqual(len(shown), 1)                         # (one box for all sheets)
        self.assertIn("Sheet 1: 1 group(s)", shown[0])
        self.assertEqual(shown[0].count("#FF3030 became"), 1)


if __name__ == "__main__":
    unittest.main()
