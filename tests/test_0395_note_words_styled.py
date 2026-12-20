"""Bold and italic words inside a note (the owner's list, #77: "then part of a note"): chosen
in its edit box on the drawing (Ctrl+B, Ctrl+I, or B and I over it), kept as the note's marks,
carried with their words when the text changes, drawn side by side on a line, ticked in
Properties for the whole note, and written to and read from DXF in AutoCAD's font codes."""
import os
import shutil
import tempfile
import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPlainTextEdit, QToolButton

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad.sheetframe import filled


def words(e):
    return [(e.text[a:b], st) for a, b, st in e.marks]


class Marks(unittest.TestCase):
    def note(self, **kw):
        return M.MText((0.0, 0.0), "Motor MTR1 runs at FULL speed", 0.1,
                       marks=[[6, 10, "b"], [19, 23, "i"]], **kw)

    def test_kept_in_order_joined_and_without_the_notes_own_style(self):
        e = M.MText((0, 0), "abcdef", style="b",
                    marks=[[4, 6, "i"], [0, 2, "b"], [2, 4, "i"], [5, 99, "i"], [3, 3, "i"]])
        self.assertEqual(e.marks, [[2, 6, "i"]])

    def test_they_follow_their_words_when_the_text_changes(self):
        e = self.note().copy(text="Pump Motor MTR12 runs at FULL speed now")
        self.assertEqual(words(e), [("MTR12", "b"), ("FULL", "i")])
        e = self.note().copy(text="Motor MTR1 runs at HALF speed")
        self.assertEqual(words(e), [("MTR1", "b"), ("HALF", "i")],
                         "a word typed over one takes its style")

    def test_saved_and_opened(self):
        e = self.note()
        self.assertEqual(M.Entity.from_dict(e.to_dict()).marks, e.marks)
        self.assertNotIn("marks", M.MText((0, 0), "plain").to_dict())

    def test_drawn_side_by_side_on_their_line(self):
        for attach in ("TL", "TC", "TR"):
            e = self.note(attach=attach)
            parts = e.parts()
            self.assertEqual([(p.text, p.style) for p in parts],
                             [("Motor ", ""), ("MTR1", "b"), (" runs at ", ""), ("FULL", "i"),
                              (" speed", "")])
            for a, b in zip(parts, parts[1:]):
                end = a.pos[0] + M.text_width(a.text, a.height, a.style)
                self.assertAlmostEqual(end, b.pos[0], places=9)
            whole = sum(M.text_width(p.text, p.height, p.style) for p in parts)
            left = {"TL": 0.0, "TC": -whole / 2, "TR": -whole}[attach]
            self.assertAlmostEqual(parts[0].pos[0], left, places=9)

    def test_wrapped_by_the_widths_of_their_styles(self):
        e = M.MText((0, 0), "aaaa bbbb", 0.1, marks=[[5, 9, "b"]],
                    width=M.text_width("aaaa bbbb", 0.1) + 1e-9)
        self.assertEqual(e.lines(), ["aaaa", "bbbb"], "a bold word is wider")
        self.assertEqual(M.MText((0, 0), "aaaa bbbb", 0.1, width=e.width).lines(),
                         ["aaaa bbbb"])

    def test_a_field_keeps_its_style_filled_in(self):
        e = M.MText((0, 0), "Job {Project number} ok", 0.1, marks=[[4, 20, "b"]])
        got = filled(e, {"Project number": "J-1234"})
        self.assertEqual(words(got), [("J-1234", "b")])


class InTheApp(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.s = self.v.sheet()
        with self.v.project.edit("note") as ed:
            self.n = ed.add(self.s, M.MText((5, 5), "Motor MTR1 runs\nat FULL speed", 0.2,
                                            marks=[[6, 10, "b"]]))
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self):
        return self.s.entities[self.n.id]

    def box(self):
        self.win.edit_text(self.now())
        return self.v.findChildren(QPlainTextEdit, "text_in_place")[-1]

    def choose(self, b, a, z):
        c = b.textCursor()
        c.setPosition(a)
        c.setPosition(z, QTextCursor.KeepAnchor)
        b.setTextCursor(c)

    def test_words_chosen_made_bold_and_italic_in_the_edit_box(self):
        b = self.box()
        self.choose(b, 19, 23)
        QTest.keyClick(b, Qt.Key_I, Qt.ControlModifier)
        self.choose(b, 6, 10)
        QTest.keyClick(b, Qt.Key_B, Qt.ControlModifier)       # (all bold: off)
        self.choose(b, 0, 5)
        bar = [w for w in self.v.findChildren(QToolButton) if w.text() == "B"
               and w.isVisible()]
        bar[0].click()
        n = len(self.v.project.undo_stack)
        self.v.in_place.finish(True)
        self.assertEqual(words(self.now()), [("Motor", "b"), ("FULL", "i")])
        self.assertEqual(len(self.v.project.undo_stack), n + 1, "one Undo")
        self.v.project.undo()
        self.assertEqual(words(self.now()), [("MTR1", "b")])

    def test_words_all_bold_across_a_line_end_made_plain(self):
        # (a line's end has no style of its own: words chosen across lines, all bold, are made
        # plain by Ctrl+B, not left bold; the sweep, 0.40, seed 13901, step 1022)
        b = self.box()
        self.choose(b, 11, 18)
        QTest.keyClick(b, Qt.Key_B, Qt.ControlModifier)
        self.v.in_place.finish(True)
        self.assertEqual(words(self.now()), [("MTR1", "b"), ("runs", "b"), ("at", "b")])
        b = self.box()
        self.choose(b, 11, 18)
        QTest.keyClick(b, Qt.Key_B, Qt.ControlModifier)
        self.v.in_place.finish(True)
        self.assertEqual(words(self.now()), [("MTR1", "b")])

    def test_shown_as_drawn_and_kept_as_it_was_by_esc(self):
        b = self.box()
        c = b.textCursor()
        c.setPosition(7)
        self.assertTrue(c.charFormat().fontWeight() >= 600, "MTR1 shown bold")
        c.setPosition(2)
        self.assertFalse(c.charFormat().fontWeight() >= 600)
        self.choose(b, 0, 5)
        QTest.keyClick(b, Qt.Key_I, Qt.ControlModifier)
        QTest.keyClick(b, Qt.Key_Escape)
        self.assertEqual(words(self.now()), [("MTR1", "b")])

    def test_typing_after_a_bold_word_is_bold(self):
        b = self.box()
        c = b.textCursor()
        c.setPosition(10)
        b.setTextCursor(c)
        QTest.keyClicks(b, "2")
        self.v.in_place.finish(True)
        self.assertEqual(words(self.now()), [("MTR12", "b")])

    def test_bold_ticked_in_properties_for_the_whole_note(self):
        with self.v.project.edit("it") as ed:
            ed.change(self.s, self.now().copy(marks=[[6, 10, "b"], [19, 23, "i"]]))
        bold = [f for f in props_panel.style_fields(self.win, self.v.project, self.s,
                                                    [self.now()]) if f.key == "bold"][0]
        self.assertFalse(bold.get(self.now()))
        with self.v.project.edit("bold") as ed:
            bold.put(ed, self.s, self.now(), True)
        e = self.now()
        self.assertTrue(bold.get(e))
        self.assertEqual((e.style, words(e)), ("b", [("FULL", "bi")]))
        with self.v.project.edit("plain") as ed:
            bold.put(ed, self.s, self.now(), False)
        self.assertEqual((self.now().style, words(self.now())), ("", [("FULL", "i")]))

    def test_dxf_out_and_in(self):
        with self.v.project.edit("more") as ed:
            ed.change(self.s, self.now().copy(text="Motor MTR1 {not a field} \\x runs\nat FULL",
                                              marks=[[6, 10, "b"], [33, 41, "bi"]]))
            ed.add(self.s, M.MText((5, 9), "all bold but ONE", 0.2, style="b",
                                   marks=[[13, 16, ""]]))
        path = os.path.join(self.dir, "notes.dxf")
        fileio.export_dxf(self.v.project, self.s, path)
        got = sorted(((e.text, e.style, words(e)) for e in fileio.read_dxf(path)[0]
                      if isinstance(e, M.MText)), key=lambda t: t[0])
        self.assertEqual(got, [
            ("Motor MTR1 {not a field} \\x runs\nat FULL", "",
             [("MTR1", "b"), ("at FULL", "bi")]),
            ("all bold but ONE", "b", [("ONE", "")])])

    def test_a_note_starting_with_a_bold_word_in_and_out(self):
        # (the battery, 0.39.5: a font code that starts a note was taken for all of it, the
        # words after its braces read bold too)
        with self.v.project.edit("more") as ed:
            ed.change(self.s, self.now().copy(text="PANEL MUST BE GROUNDED",
                                              marks=[[0, 5, "b"], [14, 22, "bi"]]))
        path = os.path.join(self.dir, "first.dxf")
        fileio.export_dxf(self.v.project, self.s, path)
        back = [e for e in fileio.read_dxf(path)[0] if isinstance(e, M.MText)][0]
        self.assertEqual(back.char_styles(), self.now().char_styles())


if __name__ == "__main__":
    unittest.main()
