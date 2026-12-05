"""Detail views (0.33; the owner, Dec 4 2026: a blowup "window" of a part of a panel that
follows whatever its parent does). Detail view: the window (a rectangle or, C, a circle), the
scale, then where the detail goes, on another sheet or the same one. Its callout's bubble
names the detail's page and the detail's title its scale and the page it comes from, both
kept true when the sheets are renumbered or rescaled; erasing one half erases the other; a
copy of both is a new pair with the next letter, a copy of one alone isn't made; the detail
shows its callout's sheet as it is now, cut at the window, is never selected inside and
counts nothing on its own sheet; a DXF has what it shows as plain lines; double-clicking one
half goes to the other."""
import os
import tempfile
import unittest

from PySide6.QtGui import QColor, QImage, QPainter

from tests.util import window

from kanzonascad import commands as C
from kanzonascad import details as D
from kanzonascad import fileio
from kanzonascad import model as M
from kanzonascad import render as R


def pair(project):
    """(sheet, callout), (sheet, detail) of the project's only detail."""
    got = D.pairs(project)
    assert len(got) == 1, got
    (cs, ds) = list(got.values())[0]
    assert len(cs) == 1 and len(ds) == 1
    return cs[0], ds[0]


def ink(project, sheet, x, y):
    """Is anything drawn at (x, y) inches on the sheet's paper (a sheet at 1:1)?"""
    w, h = sheet.paper()
    img = QImage(int(w * 50), int(h * 50), QImage.Format_ARGB32)
    img.fill(QColor("white"))
    qp = QPainter(img)
    qp.translate(0, h * 50)
    qp.scale(50 * sheet.scale, -50 * sheet.scale)
    R.SheetRenderer(project, sheet).paint(qp, pen_width=0.02 * sheet.k())
    qp.end()
    c = img.pixelColor(int(x * 50), int(h * 50 - y * 50))
    return c.red() < 200 or c.green() < 200 or c.blue() < 200


class DetailViewTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("sheets") as ed:
            ed.add_sheet(M.Sheet())
        self.s1, self.s2 = self.p.sheets[0], self.p.sheets[1]
        with self.p.edit("lines") as ed:
            # (a line across the window and on past it, and one far away)
            ed.add(self.s1, M.Line((2.0, 4.0), (8.0, 4.0)))
            ed.add(self.s1, M.Line((9.0, 1.0), (9.0, 2.0)))

    def tearDown(self):
        for i in range(self.win.tabs.count()):
            p = self.win.tabs.widget(i).project
            p.saved_at = len(p.undo_stack)
        self.win.close()

    def make(self, shape="rect", scale=None, here=True):
        """Detail view of the window (3, 3)-(5, 5) (a circle of radius 1 round (4, 4)) on
        sheet 1, placed at (8, 4) on sheet 2 (on sheet 1 itself, here False)."""
        v = self.v
        v.show_sheet(self.s1.id)
        v.run(C.DetailCmd)
        if shape == "circle":
            self.assertTrue(v.input_text("C"))
            v.cmd.point((4.0, 4.0))
            self.assertTrue(v.input_text("1"))
        else:
            v.cmd.point((3.0, 3.0))
            v.cmd.point((5.0, 5.0))
        if scale is None:
            v.cmd.enter()
        else:
            self.assertTrue(v.input_text(scale))
        if here:
            v.show_sheet(self.s2.id)
            self.assertIsNotNone(v.cmd, "the command goes on on another sheet")
        v.cmd.point((8.0, 4.0) if here else (8.0, 7.0))
        self.assertIsNone(v.cmd)
        return pair(self.p)

    def test_a_detail_on_another_sheet(self):
        (cs, c), (ds, d) = self.make()
        self.assertIs(cs, self.s1)
        self.assertIs(ds, self.s2)
        self.assertEqual((c.letter, d.letter), ("A", "A"))
        self.assertEqual(c.page, "2")
        self.assertEqual(d.title, "DETAIL A")
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 1")
        self.assertEqual(tuple(d.box), (3.0, 3.0, 5.0, 5.0))
        self.assertEqual(d.frame(), (6.0, 2.0, 10.0, 6.0))
        self.assertEqual(d.src, self.s1.id)

    def test_typed_scale_and_a_circle(self):
        (cs, c), (ds, d) = self.make("circle", "3:1")
        self.assertEqual(c.shape, "circle")
        self.assertEqual(tuple(c.box), (3.0, 3.0, 5.0, 5.0))
        self.assertAlmostEqual(d.factor, 3.0)
        self.assertEqual(d.sub, "SCALE 3:1, FROM SHEET 1")

    def test_on_its_own_sheet(self):
        (cs, c), (ds, d) = self.make(here=False)
        self.assertIs(ds, self.s1)
        self.assertEqual(c.page, "-")
        self.assertEqual(d.sub, "SCALE 2:1")

    def test_pages_follow_the_sheets(self):
        self.make()
        with self.p.edit("move") as ed:
            ed.move_sheet(1, 0)
        (cs, c), (ds, d) = pair(self.p)
        self.assertEqual(c.page, "1")
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 2")
        self.p.undo()
        (cs, c), (ds, d) = pair(self.p)
        self.assertEqual(c.page, "2")
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 1")

    def test_a_new_sheet_scale_keeps_its_size_on_paper(self):
        (cs, c), (ds, d) = self.make()
        frame = d.frame()
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s2, 0.5)
        (cs, c), (ds, d2) = pair(self.p)
        self.assertAlmostEqual(d2.factor, 4.0)
        self.assertEqual(d2.sub, "SCALE 2:1, FROM SHEET 1")
        w0, w1 = frame[2] - frame[0], d2.frame()[2] - d2.frame()[0]
        self.assertAlmostEqual(w1 * self.s2.scale, w0 * 1.0)

    def test_erasing_one_half_erases_the_other(self):
        (cs, c), (ds, d) = self.make()
        with self.p.edit("Erase") as ed:
            ed.remove(cs, c.id)
        self.assertEqual(D.pairs(self.p), {})
        self.assertNotIn(d.id, ds.entities)
        self.p.undo()
        pair(self.p)
        with self.p.edit("Erase") as ed:
            ed.remove(ds, d.id)
        self.assertEqual(D.pairs(self.p), {})

    def test_deleting_the_callouts_sheet(self):
        self.make()
        with self.p.edit("Delete sheet") as ed:
            ed.remove_sheet(self.s1)
        self.assertEqual(D.pairs(self.p), {})
        self.assertFalse(self.s2.views)

    def test_copies(self):
        (cs, c), (ds, d) = self.make(here=False)
        with self.p.edit("Copy") as ed:
            ed.add(cs, c.moved(0, -2.5).copy(id=None))
            ed.add(ds, d.moved(0, -6).copy(id=None))
        got = D.pairs(self.p)
        self.assertEqual(len(got), 2)
        letters = sorted(cl[0][1].letter for cl, _dl in got.values())
        self.assertEqual(letters, ["A", "B"])
        for cl, dl in got.values():
            self.assertEqual(cl[0][1].letter, dl[0][1].letter)
        n = len(cs.entities)
        with self.p.edit("Copy") as ed:
            ed.add(cs, c.moved(1, 0).copy(id=None))
        self.assertEqual(len(cs.entities), n, "a callout copied alone isn't made")
        self.assertEqual(len(D.pairs(self.p)), 2)

    def test_letters_skip_i_o_q(self):
        self.assertEqual([D.letter(i) for i in range(10)],
                         list("ABCDEFGHJK"))
        self.assertEqual(D.letter(len(D.LETTERS)), "AA")
        self.assertNotIn("I", D.LETTERS + "".join(D.letter(i) for i in range(600)))

    def test_it_shows_the_sheet_as_it_is_now(self):
        (cs, c), (ds, d) = self.make()
        # (the line at y 4 of sheet 1 runs through the detail's middle, y 4 on sheet 2)
        self.assertTrue(ink(self.p, self.s2, 7.0, 4.0))
        self.assertFalse(ink(self.p, self.s2, 7.0, 5.0))
        self.assertFalse(ink(self.p, self.s2, 11.0, 4.0), "cut at the frame")
        with self.p.edit("line") as ed:
            ed.add(self.s1, M.Line((3.0, 4.5), (5.0, 4.5)))
        self.assertTrue(ink(self.p, self.s2, 7.0, 5.0), "it follows its parent")
        self.p.undo()
        self.assertFalse(ink(self.p, self.s2, 7.0, 5.0))

    def test_drawn_on_the_screen(self):
        # (on the screen, one-pixel lines, and the detail left out only when out of view:
        # the view's box is a QRectF, the battery, seed 3301)
        self.make()
        self.v.show_sheet(self.s2.id)
        from PySide6.QtCore import QPointF
        pix = QImage(self.v.width(), self.v.height(), QImage.Format_ARGB32)
        pix.fill(QColor("white"))
        qp = QPainter(pix)
        qp.setTransform(self.v.transform())
        self.v.renderer().paint(qp)
        qp.end()
        x, y = (self.v.transform().map(QPointF(7.0, 4.0)).x(),
                self.v.transform().map(QPointF(7.0, 4.0)).y())
        near = [pix.pixelColor(int(x), int(y) + d) for d in (-1, 0, 1)]
        self.assertTrue(any(c.red() < 200 for c in near), "the line it shows isn't drawn")

    def test_nothing_inside_is_picked_or_counted(self):
        (cs, c), (ds, d) = self.make()
        self.v.show_sheet(self.s2.id)
        n = len(self.s2.entities)
        self.assertEqual(n, 1, "the detail alone: what it shows isn't on its sheet")
        self.assertIsNone(self.v.pick_entity((7.0, 4.0)))
        self.assertIsNone(self.v.pick_entity((8.0, 3.0)))
        self.assertIs(type(self.v.pick_entity((6.0, 3.0))), M.Detail)

    def test_double_click_goes_to_the_other_half(self):
        (cs, c), (ds, d) = self.make()
        self.v.show_sheet(self.s1.id)
        self.win.go_to_partner(c)
        self.assertEqual(self.v.sheet_id, self.s2.id)
        self.assertEqual(self.v.selection(), {d.id})
        self.win.go_to_partner(d)
        self.assertEqual(self.v.sheet_id, self.s1.id)
        self.assertEqual(self.v.selection(), {c.id})

    def test_dxf_has_what_it_shows_as_plain_lines(self):
        (cs, c), (ds, d) = self.make()
        got = D.plain_entities(self.p, d)
        lines = [e for e in got if isinstance(e, M.Line)]
        # (the line across, cut at the window: (3, 4)-(5, 4), here (6, 4)-(10, 4); the far
        # one left out)
        self.assertEqual(len(lines), 1)
        a, b = sorted((lines[0].p1, lines[0].p2))
        self.assertAlmostEqual(a[0], 6.0)
        self.assertAlmostEqual(b[0], 10.0)
        self.assertAlmostEqual(a[1], 4.0)
        import ezdxf
        path = os.path.join(tempfile.mkdtemp(), "d.dxf")
        fileio.export_dxf(self.p, self.s2, path, include_frame=False)
        doc = ezdxf.readfile(path)
        across = sorted(tuple(sorted((round(e.dxf.start.x, 6), round(e.dxf.end.x, 6))))
                        for e in doc.modelspace().query("LINE")
                        if abs(e.dxf.start.y - 4.0) < 1e-9 and abs(e.dxf.end.y - 4.0) < 1e-9)
        self.assertEqual(across, [(6.0, 10.0)])

    def test_dxf_breaks_up_what_it_shows(self):
        # (a multi-line text, a dashed box and a block reference in the window: their lines
        # and texts; a multi-line text's exploded() is itself, the battery, seed 3301)
        with self.p.edit("notes") as ed:
            ed.add(self.s1, M.MText((3.2, 4.8), "ONE\nTWO", 0.1))
            ed.add(self.s1, M.DashBox.from_corners((3.1, 3.1), (3.9, 3.6), text="BOX",
                                                   height=0.1))
        (cs, c), (ds, d) = self.make()
        got = D.plain_entities(self.p, d)
        self.assertEqual(sorted(t.text for t in got if isinstance(t, M.Text)),
                         ["BOX", "ONE", "TWO"])
        self.assertTrue(all(isinstance(e, (M.Line, M.Text)) for e in got))

    def test_circle_clipping(self):
        (cs, c), (ds, d) = self.make("circle")
        got = [e for e in D.plain_entities(self.p, d) if isinstance(e, M.Line)]
        self.assertEqual(len(got), 1)
        a, b = sorted((got[0].p1, got[0].p2))
        self.assertAlmostEqual(a[0], 6.0)
        self.assertAlmostEqual(b[0], 10.0)

    def test_save_and_open(self):
        self.make()
        path = os.path.join(tempfile.mkdtemp(), "d.kzcad")
        self.p.save(path)
        q = M.Project.load(path)
        (cs, c), (ds, d) = pair(q)
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 1")
        self.assertEqual(c.page, "2")
        self.assertEqual(ds.views, {d.id})

    def test_ratio_text(self):
        self.assertEqual(D.ratio(2.0), "2:1")
        self.assertEqual(D.ratio(0.25), "1:4")
        self.assertEqual(D.ratio(1.5), "1.5:1")
        self.assertEqual(D.ratio(1.0 / 3), "1:3")
        self.assertEqual(D.parse_ratio("1:4"), 0.25)
        self.assertEqual(D.parse_ratio("3x", 0.25), 0.75)
        self.assertIsNone(D.parse_ratio("0"))
        self.assertIsNone(D.parse_ratio("x"))

    def test_a_circle_moved_stays_one_window_with_its_detail(self):
        # (a circle's window made square again from its middle and radius was one digit off
        # in the detail, after a move: the sweep, 0.33, seeds 7002, 7003 and 7010)
        box = (-9.796411440844592, -4.796411440844591, 11.796411440844592, 16.796411440844594)
        self.assertEqual(M.Callout("circle", box).box, box)
        self.assertEqual(M.Detail("circle", box, (0.0, 0.0), 2.0).box, box)
        self.make("circle", here=False)
        c = next(e for e in self.s1.entities.values() if isinstance(e, M.Callout))
        for d in ((-13.796411440844592, -8.796411440844591), (0.1, 0.2), (1e3 / 3, -7.7)):
            with self.p.edit("move") as ed:
                ed.change(self.s1, c.moved(*d))
            c = self.s1.entities[c.id]
            det = next(e for sh in self.p.sheets for e in sh.entities.values()
                       if isinstance(e, M.Detail))
            self.assertEqual(tuple(det.box), tuple(c.box))

    def test_on_a_list_page_rescaled_with_the_list(self):
        # (the sweep, 0.33, seed 6810: a detail on the second page of a bill of materials
        # whose scale was changed on its own; the list drawn again gave that page its first
        # page's scale as a bare setting, so the detail read SCALE 2:1 while drawn 32 times
        # too big. Now as Sheet scale gives it: the detail keeps its scale, its title true)
        from kanzonascad import report_sheets
        from kanzonascad import scalefit
        with self.p.edit("parts") as ed:
            for i in range(120):
                d = M.BlockDef("Part %d" % i, "footprint",
                               [M.Polyline([(0, 0), (1, 0), (1, 1)], True)],
                               manufacturer="Maker", catalog="CAT-%d" % i)
                ed.block(d)
                ed.add(self.s1, M.Insert(d.name, (20 + i, 20), defn=self.p.blocks[d.name],
                                         attrs={"TAG": "X%d" % (i + 1)}))
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")
        pages = [x for x in self.p.sheets if x.report == "bom"]
        self.assertGreater(len(pages), 1)
        self.s2 = pages[1]
        (cs, c), (ds, d) = self.make()
        self.assertIs(ds, pages[1])
        scalefit.apply(self.p, ds, "1:16", 1 / 16.0)
        d = ds.entities[d.id]
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 1")
        with self.p.edit("add") as ed:
            blk = self.p.blocks["Part 0"]
            ed.add(self.s1, M.Insert(blk.name, (20, 30), defn=blk, attrs={"TAG": "X200"}))
        self.assertEqual(ds.scale, pages[0].scale)
        d = ds.entities[d.id]
        self.assertAlmostEqual(d.factor * ds.scale, 2.0)
        self.assertEqual(d.sub, "SCALE 2:1, FROM SHEET 1")

if __name__ == "__main__":
    unittest.main()
