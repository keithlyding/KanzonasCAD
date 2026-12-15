"""A sheet's revision highlighted on its first paper print at a new revision, in the next of
five colors in turn, and not on later prints of it (the owner, Dec 15 2026: "when I bring a
new revision out to the floor, the electricians will more easily notice that they are using
the correct revision"). A project setting, on for every project; PDF files never highlighted
(the owner's choice)."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QDialog

from tests.util import APP, window

from kanzonascad import print_dialog, print_out, sheetframe
from kanzonascad import model as M


def set_rev(p, rev):
    with p.edit("Revision") as ed:
        ed.project_fields(dict(p.fields, Revision=rev))


class RevHighlightModelTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        with self.p.edit("sheets") as ed:
            ed.add_sheet(self.p.make_sheet("Two"))
        self.a, self.b = self.p.sheets
        set_rev(self.p, "1")

    def test_first_print_highlights_then_not_until_the_next_revision(self):
        both = [self.a, self.b]
        self.assertEqual(self.p.rev_highlights(both),
                         {self.a.id: M.REV_HIGHLIGHTS[0], self.b.id: M.REV_HIGHLIGHTS[0]})
        self.p.note_rev_highlighted(both)
        self.assertEqual(self.p.rev_highlights(both), {})
        set_rev(self.p, "2")
        self.assertEqual(self.p.rev_highlights(both),
                         {self.a.id: M.REV_HIGHLIGHTS[1], self.b.id: M.REV_HIGHLIGHTS[1]})

    def test_five_colors_in_turn_then_round_again(self):
        got = []
        for i in range(7):
            set_rev(self.p, str(i + 1))
            got.append(self.p.rev_highlights([self.a])[self.a.id])
            self.p.note_rev_highlighted([self.a])
        self.assertEqual(got, M.REV_HIGHLIGHTS + M.REV_HIGHLIGHTS[:2])
        self.assertEqual(len(set(M.REV_HIGHLIGHTS)), 5)

    def test_each_sheet_on_its_own_and_one_revision_one_color(self):
        self.p.note_rev_highlighted([self.a])
        # (the other sheet's first print of revision 1: highlighted, in revision 1's color)
        self.assertEqual(self.p.rev_highlights([self.a, self.b]),
                         {self.b.id: M.REV_HIGHLIGHTS[0]})
        self.p.note_rev_highlighted([self.b])
        # (a sheet of its own revision: only it)
        with self.p.edit("own") as ed:
            ed.sheet_meta(self.b, fields={"Revision": "1A"})
        self.assertEqual(self.p.rev_highlights([self.a, self.b]),
                         {self.b.id: M.REV_HIGHLIGHTS[1]})

    def test_off_highlights_nothing(self):
        self.p.settings["rev_highlight"] = False
        self.assertEqual(self.p.rev_highlights([self.a, self.b]), {})

    def test_on_for_every_project_those_from_before_too(self):
        d = self.p.to_dict()
        d["settings"].pop("rev_highlight", None)
        old = M.Project.from_dict(d)
        self.assertTrue(old.settings.get("rev_highlight", True))
        self.assertTrue(old.rev_highlights(old.sheets))

    def test_a_project_printed_before_counts_as_printed_at_that_revision(self):
        self.p.note_printed()
        d = self.p.to_dict()
        d.pop("rev_marks", None)                        # (as a file from before 0.38.2)
        old = M.Project.from_dict(d)
        self.assertEqual(old.rev_highlights(old.sheets), {})
        set_rev(old, "2")
        self.assertEqual(set(old.rev_highlights(old.sheets)), {s.id for s in old.sheets})
        # (printed into a PDF since: its sheets still wait for their first paper print)
        new = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(set(new.rev_highlights(new.sheets)), {s.id for s in new.sheets})

    def test_kept_in_the_file_and_not_a_change_to_print(self):
        digest = self.p.print_digest()
        self.p.note_rev_highlighted([self.a])
        self.p.settings["rev_highlight"] = False
        self.assertEqual(self.p.print_digest(), digest)
        self.p.settings["rev_highlight"] = True
        q = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(q.rev_marks, self.p.rev_marks)
        self.assertEqual(q.rev_highlights(q.sheets), {q.sheets[1].id: M.REV_HIGHLIGHTS[0]})


class RevHighlightPaintTest(unittest.TestCase):
    def picture(self, p, s, color, mono):
        w, h = s.paper_inches()
        dpi = 200
        img = QImage(int(w * dpi), int(h * dpi), QImage.Format_ARGB32)
        img.fill(Qt.white)
        qp = QPainter(img)
        print_out.paint_sheet(qp, p, s, w, h, dpi, mono=mono, highlight=color)
        qp.end()
        return img, dpi

    def test_the_revision_box_is_filled_in_the_color_black_on_white_too(self):
        p = M.Project.new()
        set_rev(p, "7")
        s = p.sheets[0]
        boxes = sheetframe.revision_boxes(p, s)
        self.assertEqual(len(boxes), 1)
        for mono in (True, False):
            img, dpi = self.picture(p, s, M.REV_HIGHLIGHTS[2], mono)
            plain, _dpi = self.picture(p, s, None, mono)
            b = boxes[0]
            k = s.k()
            w, h = s.paper_inches()
            # (most of the box, round its text, in the color; none of it in the plain print)
            x0, x1 = int(b[0] / k * dpi), int(b[2] / k * dpi)
            y0, y1 = int((h - b[3] / k) * dpi), int((h - b[1] / k) * dpi)
            spots = [(x, y) for x in range(x0 + 1, x1 - 1) for y in range(y0 + 1, y1 - 1)]
            lit = sum(QColor(img.pixel(x, y)).name() == M.REV_HIGHLIGHTS[2] for x, y in spots)
            self.assertGreater(lit, len(spots) // 3, (lit, len(spots)))
            self.assertEqual(sum(QColor(plain.pixel(x, y)).name() == M.REV_HIGHLIGHTS[2]
                                 for x, y in spots), 0)
            # (nothing else changed: the rest of the page is the same picture)
            far = (int(w * dpi / 2), int(h * dpi / 2))
            self.assertEqual(img.pixel(*far), plain.pixel(*far))


class RevisionBoxTest(unittest.TestCase):
    def test_the_cell_round_the_revision_or_the_text_with_a_margin(self):
        p = M.Project.new()
        set_rev(p, "3")
        s = p.sheets[0]
        # (the default title block's REV cell: its lines worked out here from the cell's text)
        tb = list(p.title_block.entities.values())
        rev = next(e for e in tb if isinstance(e, M.Text) and e.text == "{Revision}")
        cx, cy = rev.pos
        vert = sorted(x for e in tb if isinstance(e, M.Line) and e.p1[0] == e.p2[0]
                      for x in (e.p1[0],) if min(e.p1[1], e.p2[1]) <= cy <= max(e.p1[1], e.p2[1]))
        left = max(x for x in vert if x < cx)
        right = min(x for x in vert if x > cx)
        (b,) = sheetframe.revision_boxes(p, s)
        self.assertAlmostEqual(b[0], left + 0.015)
        self.assertAlmostEqual(b[2], right - 0.015)
        self.assertLess(b[1], cy)
        # (a title block of texts only: the text, a quarter of its height round it)
        with p.edit("lines out") as ed:
            for e in tb:
                if isinstance(e, M.Line):
                    ed.remove(p.title_block, e.id)
        (b,) = sheetframe.revision_boxes(p, s)
        placed = next(c for e, c in zip(p.title_block.entities.values(),
                                        sheetframe.title_block_entities(p, s))
                      if getattr(e, "text", "") == "{Revision}")
        t = placed.bbox()
        m = 0.25 * placed.height
        self.assertEqual(b, (t[0] - m, t[1] - m, t[2] + m, t[3] + m))


class RevHighlightPrintTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        set_rev(self.p, "2")
        self.win.ask_print_revision = lambda p, record, what: ("keep",)
        self.printed = []
        self._exec = print_dialog.PrintDialog.exec
        self._run = print_dialog.PrintDialog.run
        self._pdf = print_dialog.PrintDialog.to_pdf
        self.pdf = False

        def run(dlg, folder):
            self.printed.append(dlg.highlights())
            return len(dlg.sheets())
        print_dialog.PrintDialog.exec = lambda dlg: QDialog.Accepted
        print_dialog.PrintDialog.run = run
        print_dialog.PrintDialog.to_pdf = lambda dlg: self.pdf

    def tearDown(self):
        print_dialog.PrintDialog.exec = self._exec
        print_dialog.PrintDialog.run = self._run
        print_dialog.PrintDialog.to_pdf = self._pdf
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_paper_once_then_not_and_pdf_never(self):
        sid = self.v.sheet().id
        self.pdf = True
        self.win.print_sheets()
        self.assertEqual(self.printed, [{}])             # (a PDF file: never)
        self.pdf = False
        self.win.print_sheets()
        self.win.print_sheets()
        self.assertEqual(self.printed[1:], [{sid: M.REV_HIGHLIGHTS[0]}, {}])
        set_rev(self.p, "3")
        self.win.print_sheets()
        self.assertEqual(self.printed[3], {sid: M.REV_HIGHLIGHTS[1]})
        self.assertTrue(self.p.is_modified())            # (kept in the file)

    def test_export_to_pdf_never_highlights_nor_uses_up_the_first_print(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.pdf")
            with mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName",
                            return_value=(path, self.win.PDF_BW)):
                self.win.export_pdf()
        self.assertEqual(self.p.rev_highlights(self.p.sheets),
                         {self.v.sheet().id: M.REV_HIGHLIGHTS[0]})

    def test_the_project_properties_box(self):
        from PySide6.QtWidgets import QCheckBox
        from kanzonascad import dialogs

        def answer(dlg):
            box = dlg.findChild(QCheckBox, "rev_highlight")
            self.assertTrue(box.isChecked())
            box.setChecked(False)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            dialogs.project_properties(self.win, self.p)
        self.assertFalse(self.p.settings["rev_highlight"])
        self.assertEqual(self.p.rev_highlights(self.p.sheets), {})


if __name__ == "__main__":
    unittest.main()
