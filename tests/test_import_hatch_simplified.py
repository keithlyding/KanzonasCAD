"""A DXF hatch whose pattern KanzonasCAD can't draw as it is (more than one family of lines,
dashes, or no definition) comes in as one family of solid lines, and the import report says so,
by pattern name (a code review, Dec 2026: "the import report does not clearly identify this
simplification"). A pattern drawn exactly (ANSI31, ANSI37, a single family of solid lines, as
KanzonasCAD writes its own) isn't named."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QMessageBox

from tests.util import window

from kanzonascad import fileio
from kanzonascad import model as M

SQUARE = [(0, 0), (2, 0), (2, 2), (0, 2)]


def _new():
    import ezdxf
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 1
    return doc


def _hatch(layout, pattern=None, definition=None, at=(0, 0)):
    h = layout.add_hatch()
    h.paths.add_polyline_path([(x + at[0], y + at[1]) for x, y in SQUARE], is_closed=True)
    if pattern:
        h.set_pattern_fill(pattern)
    if definition is not None:
        h.dxf.solid_fill = 0
        h.dxf.pattern_name = "_USER"
        h.set_pattern_definition(definition)
    return h


def _read(doc):
    path = os.path.join(tempfile.mkdtemp(), "d.dxf")
    doc.saveas(path)
    return fileio.read_dxf(path)


class ReportTest(unittest.TestCase):
    def test_a_pattern_of_several_families_is_named(self):
        doc = _new()
        msp = doc.modelspace()
        _hatch(msp, "BRICK")
        _hatch(msp, "BRICK", at=(5, 0))
        _hatch(msp, "AR-CONC", at=(10, 0))
        ents, rep = _read(doc)
        self.assertEqual(rep["simplified"], {"BRICK": 2, "AR-CONC": 1})
        self.assertEqual(rep["skipped"], {})
        self.assertEqual(sum(isinstance(e, M.Hatch) for e in ents), 3)

    def test_a_dashed_family_is_named(self):
        doc = _new()
        _hatch(doc.modelspace(), definition=[[45, (0, 0), (0, 0.25), [0.1, -0.05]]])
        _ents, rep = _read(doc)
        self.assertEqual(rep["simplified"], {"_USER": 1})

    def test_patterns_drawn_exactly_are_not_named(self):
        doc = _new()
        msp = doc.modelspace()
        _hatch(msp, "ANSI31")
        _hatch(msp, "ANSI37", at=(5, 0))
        _hatch(msp, definition=[[30, (0, 0), (0, 0.2), []]], at=(10, 0))
        h = msp.add_hatch(color=1)
        h.paths.add_polyline_path([(20, 0), (22, 0), (22, 2)], is_closed=True)    # solid
        _ents, rep = _read(doc)
        self.assertEqual(rep["simplified"], {})

    def test_its_own_line_hatch_comes_back_unnamed(self):
        p = M.Project()
        sh = p.make_sheet("One")
        with p.edit("hatch") as ed:
            ed.add_sheet(sh)
            ed.add(sh, M.Hatch([SQUARE], "LINES", 30.0, 0.2))
        path = os.path.join(tempfile.mkdtemp(), "own.dxf")
        fileio.export_dxf(p, sh, path, include_frame=False)
        ents, rep = fileio.read_dxf(path)
        self.assertEqual(rep["simplified"], {})
        self.assertEqual([e.pattern for e in ents if isinstance(e, M.Hatch)], ["LINES"])

    def test_in_a_block_kept_counted_for_each_copy(self):
        doc = _new()
        blk = doc.blocks.new("PANEL")
        _hatch(blk, "BRICK")
        blk.add_line((0, 0), (2, 2))
        msp = doc.modelspace()
        for x in (0, 5, 10):
            msp.add_blockref("PANEL", (x, 0))
        _ents, rep = _read(doc)
        self.assertEqual(rep["simplified"], {"BRICK": 3})

    def test_in_a_block_of_only_a_hatch_counted_once_a_copy(self):
        # (a block that isn't kept, its hatch read as a piece of each copy: not counted twice)
        doc = _new()
        blk = doc.blocks.new("FILL")
        _hatch(blk, "AR-CONC")
        msp = doc.modelspace()
        for x in (0, 5):
            msp.add_blockref("FILL", (x, 0))
        _ents, rep = _read(doc)
        self.assertEqual(rep["simplified"], {"AR-CONC": 2})

    def test_left_out_inside_a_kept_block_is_counted(self):
        doc = _new()
        blk = doc.blocks.new("WITH_RAY")
        blk.add_line((0, 0), (1, 1))
        blk.add_ray((0, 0), (1, 0))
        msp = doc.modelspace()
        for x in (0, 5):
            msp.add_blockref("WITH_RAY", (x, 0))
        _ents, rep = _read(doc)
        self.assertEqual(rep["skipped"].get("RAY"), 2)


class MessageTest(unittest.TestCase):
    def setUp(self):
        self.win, _v = window()

    def tearDown(self):
        self.win.close()

    def test_said_on_the_command_line_and_in_a_box(self):
        with mock.patch.object(QMessageBox, "information") as box:
            self.win._dxf_report({"count": 5, "units": "inches", "skipped": {},
                                  "simplified": {"BRICK": 2, "AR-CONC": 1}})
        text = box.call_args[0][2]
        self.assertIn("3 hatches came in with plain lines in place of their pattern", text)
        self.assertIn("AR-CONC (1), BRICK (2)", text)
        self.assertIn("3 hatches", self.win.statusBar().currentMessage())

    def test_with_what_was_left_out_in_one_box(self):
        with mock.patch.object(QMessageBox, "information") as box:
            self.win._dxf_report({"count": 5, "units": "inches", "skipped": {"RAY": 1},
                                  "simplified": {"BRICK": 1}})
        self.assertEqual(box.call_count, 1)
        text = box.call_args[0][2]
        self.assertIn("rays (1)", text)
        self.assertIn("1 hatch came in with plain lines in place of its pattern: BRICK (1)", text)

    def test_nothing_said_when_none(self):
        with mock.patch.object(QMessageBox, "information") as box:
            self.win._dxf_report({"count": 5, "units": "inches", "skipped": {},
                                  "simplified": {}})
        box.assert_not_called()
        self.assertNotIn("hatch", self.win.statusBar().currentMessage())


if __name__ == "__main__":
    unittest.main()
