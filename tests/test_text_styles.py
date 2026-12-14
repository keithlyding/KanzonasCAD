"""Bold and italic texts (the owner, Dec 14 2026: "Bold and italic for whole texts and notes"):
a text, a multi-line text and a leader's note each have a style ("", "b", "i", "bi"), kept in
the project file, measured wider when bold (its wrapping and its box follow), drawn in the
style's font, and set in the Properties panel's Bold and Italic ticks, several at once."""
import unittest

from PySide6.QtCore import Qt

from tests.test_025_properties_panel import Base

from kanzonascad import model as M
from kanzonascad import render


class ModelTest(unittest.TestCase):
    def test_kept_in_the_file(self):
        p = M.Project()
        s = M.Sheet("1")
        with p.edit("sheet") as ed:
            ed.add_sheet(s)
        with p.edit("add") as ed:
            t = ed.add(s, M.Text((1, 1), "Hi", 0.125, style="b"))
            m = ed.add(s, M.MText((1, 3), "one two", 0.125, style="i"))
            le = ed.add(s, M.Leader([(1, 5), (2, 6)], "note", style="bi"))
            pl = ed.add(s, M.Text((1, 7), "plain", 0.125))
        q = M.Project.from_dict(p.to_dict())
        got = {e.id: e for e in q.sheets[0].entities.values()}
        self.assertEqual([got[e.id].style for e in (t, m, le, pl)], ["b", "i", "bi", ""])
        self.assertNotIn("style", pl._data())
        self.assertEqual(M.Text((0, 0), "x", style="z").style, "")

    def test_dxf_text_styles(self):
        """Written with Arial's bold and italic fonts as DXF text styles, read back from them,
        and from a multi-line text's font code (AutoCAD's {\\fArial|b1|i1;...})."""
        import os
        import tempfile
        import ezdxf
        from kanzonascad import fileio
        p = M.Project()
        s = M.Sheet("1")
        with p.edit("sheet") as ed:
            ed.add_sheet(s)
        with p.edit("add") as ed:
            for i, st in enumerate(M.STYLES):
                ed.add(s, M.Text((1, 1 + i), "T" + st, 0.125, style=st))
                ed.add(s, M.MText((5, 1 + i), "M" + st, 0.125, style=st))
            ed.add(s, M.Leader([(9, 1), (10, 2)], "note", style="bi"))
        path = os.path.join(tempfile.mkdtemp(), "x.dxf")
        fileio.export_dxf(p, s, path, include_frame=False)
        self.assertEqual(ezdxf.readfile(path).styles.get("KZ_BOLD").dxf.font, "arialbd.ttf")
        ents, _report = fileio.read_dxf(path)
        got = {(type(e).__name__, e.text): e.style for e in ents if hasattr(e, "style")}
        for st in M.STYLES:
            self.assertEqual(got[("Text", "T" + st)], st)
            self.assertEqual(got[("MText", "M" + st)], st)
        self.assertEqual(got[("Text", "note")], "bi")
        doc = ezdxf.new()
        msp = doc.modelspace()
        msp.add_mtext(r"{\fArial|b1|i1|c0|p34;Hello}")
        msp.add_mtext(r"{\fArial|b0|i1|c0|p34;Hello}")
        doc.styles.add("Heading", font="Arial Bold.ttf")
        msp.add_text("x", dxfattribs={"style": "Heading"})
        msp.add_text("y")
        self.assertEqual([fileio._style_of(de) for de in msp], ["bi", "i", "b", ""])

    def test_bold_is_wider(self):
        self.assertGreater(M.text_width("Motor starter", 0.125, "b"),
                           M.text_width("Motor starter", 0.125))
        self.assertEqual(M.text_style(True, True), "bi")
        self.assertEqual(M.text_style(False, True), "i")
        self.assertEqual(M.text_style(False, False), "")

    def test_drawn_in_its_font(self):
        self.assertTrue(render.text_font("b").bold())
        self.assertTrue(render.text_font("i").italic())
        self.assertFalse(render.text_font("").bold() or render.text_font("").italic())
        t = M.Text((0, 0), "Motor starter", 0.125, style="b")
        self.assertGreater(render.measure(t.text, 0.125, "b"), render.measure(t.text, 0.125))


class PanelTest(Base):
    def tick(self, key):
        self.w(key).click()
        self.settle()

    def test_bold_and_italic_ticks(self):
        t, m = self.put(M.Text((2, 3), "Hi", 0.125), M.MText((2, 6), "Note", 0.125))
        le, = self.put(M.Leader([(5, 5), (6, 6)], "See note"))
        self.win.properties()
        self.select(t)
        self.tick("bold")
        self.assertEqual(self.s.entities[t.id].style, "b")
        self.tick("italic")
        self.assertEqual(self.s.entities[t.id].style, "bi")
        self.tick("bold")
        self.assertEqual(self.s.entities[t.id].style, "i")
        # (a text, a multi-line text and a leader: *varies*, then one step sets all three)
        self.select(t, m, le)
        self.assertEqual(self.w("italic").checkState(), Qt.PartiallyChecked)
        n = len(self.p.undo_stack)
        self.tick("italic")
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual({self.s.entities[e.id].style for e in (t, m, le)}, {"i"})
        self.tick("bold")
        self.assertEqual({self.s.entities[e.id].style for e in (t, m, le)}, {"bi"})
        self.win.undo()
        self.assertEqual({self.s.entities[e.id].style for e in (t, m, le)}, {"i"})
        self.select(le)
        self.assertIn("Leader", self.groups())


if __name__ == "__main__":
    unittest.main()
