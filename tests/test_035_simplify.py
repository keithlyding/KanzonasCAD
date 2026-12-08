"""Simplify (0.35; the owner, Dec 8 2026: drawings from manufacturers' websites "have so much
unneeded detail. I have to manually go in and delete lines and stuff"; asked: duplicates and
overlaps, small details, outline only; a command, offered after Import DXF or PDF)."""
import itertools
import math
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import simplify as S

_ids = itertools.count(1)


def made(*ents):
    for e in ents:
        e.id = "t%d" % next(_ids)
    return list(ents)


def L(a, b, **kw):
    return M.Line(a, b, **kw)


def part():
    """A manufacturer's drawing: a 6 x 4 outline (its bottom drawn twice, its top in three
    overlapping pieces), a box inside, a line from the edge in, a screw thread, four mounting
    holes, a screw with a slot in the middle, a logo text."""
    out = made(L((0, 0), (6, 0)), L((6, 0), (0, 0)), L((6, 0), (6, 4)), L((0, 4), (0, 0)),
               L((0, 4), (2.5, 4)), L((2, 4), (4, 4)), L((4, 4), (6, 4)),
               M.Polyline([(1, 1), (5, 1), (5, 3), (1, 3)], True), L((3, 0), (3, 1)))
    out += made(*[L((2 + i * 0.02, 2), (2.01 + i * 0.02, 2.05)) for i in range(10)])
    out += made(*[M.Circle(c, 0.1) for c in ((0.4, 0.4), (5.6, 0.4), (0.4, 3.6), (5.6, 3.6))])
    out += made(M.Circle((3, 2), 0.3), L((2.8, 2), (3.2, 2)), M.Text((2, 2.5), "LOGO", 0.1))
    return out


def by_id(ents):
    return {e.id: e for e in ents}


class DuplicatesTest(unittest.TestCase):
    def test_drawn_twice_and_overlapping(self):
        ents = part()
        got = S.plan(ents)
        e = by_id(ents)
        gone = sorted((e[i].kind, getattr(e[i], "p1", None)) for i in got.remove)
        # (the bottom's second copy, and the top's three pieces made one line)
        self.assertEqual(gone, [("line", (0.0, 4.0)), ("line", (2.0, 4.0)),
                                ("line", (4.0, 4.0)), ("line", (6.0, 0.0))])
        self.assertEqual([(x.p1, x.p2) for x in got.add], [((0.0, 4.0), (6.0, 4.0))])
        self.assertEqual(got.counts["duplicates"], 1)
        self.assertEqual(got.counts["merged"], 2)

    def test_either_way_round_and_closed_from_any_corner(self):
        a = made(M.Polyline([(0, 0), (1, 0), (1, 1)]), M.Polyline([(1, 1), (1, 0), (0, 0)]),
                 M.Polyline([(0, 0), (2, 0), (2, 2), (0, 2)], True),
                 M.Polyline([(2, 2), (2, 0), (0, 0), (0, 2)], True),
                 M.Arc((5, 5), 1, 0, 90), M.Circle((5, 5), 1), M.Circle((5, 5), 1),
                 L((9, 9), (9, 9)))
        got = S.plan(a)
        self.assertEqual(got.remove, {a[1].id, a[3].id, a[4].id, a[6].id, a[7].id})

    def test_a_line_along_a_polyline_goes_and_layers_stay_apart(self):
        a = made(M.Polyline([(0, 0), (4, 0), (4, 4)]), L((1, 0), (3, 0)),
                 L((0, 9), (2, 9), layer="A"), L((1, 9), (3, 9), layer="B"))
        got = S.plan(a)
        self.assertEqual(got.remove, {a[1].id})
        self.assertEqual(got.add, [])

    def test_lines_touching_end_to_end_in_one_line_and_slanted(self):
        k = 1 / math.sqrt(2)
        a = made(L((0, 0), (k, k)), L((k, k), (2 * k, 2 * k)), L((0, 1), (1, 1)),
                 L((1.5, 1), (2, 1)))
        got = S.plan(a)
        self.assertEqual(got.remove, {a[0].id, a[1].id})
        self.assertEqual(len(got.add), 1)
        self.assertAlmostEqual(got.add[0].length(), 2.0)


class SmallTest(unittest.TestCase):
    def test_parts_smaller_than_the_size(self):
        ents = part()
        got = S.plan(ents, dupes=False, small=0.2)
        e = by_id(ents)
        self.assertEqual(sorted(e[i].kind for i in got.remove), ["line"] * 10)
        self.assertEqual(got.counts["small"], 10)
        # (a hole the size itself stays, at every corner)
        self.assertFalse(any(e[i].kind == "circle" for i in got.remove))

    def test_a_curve_of_short_lines_is_one_part(self):
        pts = [(math.cos(t / 50.0 * math.pi), math.sin(t / 50.0 * math.pi)) for t in range(51)]
        arc = made(*[L(a, b) for a, b in zip(pts, pts[1:])])
        self.assertEqual(S.plan(arc, dupes=False, small=0.5).remove, set())
        self.assertEqual(len(S.plan(arc, dupes=False, small=3.0).remove), 50)


class OutlineTest(unittest.TestCase):
    def test_the_outline_and_its_holes(self):
        ents = part()
        got = S.plan(ents, outline=True)
        left = [e for e in ents if e.id not in got.remove]
        self.assertEqual(sorted(e.kind for e in left), ["circle"] * 4 + ["line"] * 3)
        self.assertEqual({e.center for e in left if e.kind == "circle"},
                         {(0.4, 0.4), (5.6, 0.4), (0.4, 3.6), (5.6, 3.6)})
        self.assertEqual(len(got.add), 1)            # (its top, the three pieces made one)

    def test_an_l_shape_keeps_its_inside_corner(self):
        a = made(M.Polyline([(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)], True),
                 L((0.5, 0.2), (0.5, 3.8)), M.Circle((3, 0.5), 0.2))
        got = S.plan(a, dupes=False, outline=True)
        # (the slot's line is inside; the circle has nothing in it but sits in the middle of
        # the L's foot, near its edge: a mounting hole)
        self.assertEqual(got.remove, {a[1].id})

    def test_a_slot_open_at_the_edge_keeps_its_sides(self):
        # (a mounting foot's slot: its sides seen only looking along them, from below)
        pts = [(0, 0), (2, 0), (2, 1), (3, 1), (3, 0), (6, 0), (6, 4), (0, 4)]
        a = made(*[L(p, q) for p, q in zip(pts, pts[1:] + pts[:1])])
        a += made(L((1, 2), (5, 2)), L((2.5, 1), (2.5, 3)))
        got = S.plan(a, dupes=False, outline=True)
        self.assertEqual(got.remove, {a[-2].id, a[-1].id})

    def test_a_circle_with_something_in_it_or_far_from_the_edge_goes(self):
        a = made(M.Polyline([(0, 0), (10, 0), (10, 10), (0, 10)], True),
                 M.Circle((1, 1), 0.2), L((0.9, 1), (1.1, 1)), M.Circle((5, 5), 0.2))
        got = S.plan(a, dupes=False, outline=True)
        self.assertEqual(got.remove, {a[1].id, a[2].id, a[3].id})

    def test_views_side_by_side_each_keep_their_outline(self):
        # (a 3 x 3 grid of the same part: the middle one's outline is hidden from outside by
        # the others, yet it is a view of its own)
        a = []
        for i in range(3):
            for j in range(3):
                for e in part():
                    a.append(e.moved(i * 8.0, j * 6.0) if hasattr(e, "moved") else e)
        made(*a)
        got = S.plan(a, outline=True)
        left = [e for e in a if e.id not in got.remove]
        self.assertEqual(sorted(e.kind for e in left), ["circle"] * 36 + ["line"] * 27)
        self.assertEqual(len(got.add), 9)

    def test_blocks_wires_and_text_outside_stay(self):
        a = made(M.Polyline([(0, 0), (2, 0), (2, 2), (0, 2)], True),
                 M.Wire([(0.5, 0.5), (1.5, 0.5)]), M.Text((5, 5), "NOTE", 0.1))
        self.assertEqual(S.plan(a, outline=True).remove, set())


class SimplifyCommandTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)
        self.shown = []

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def put(self):
        ents = part()
        with self.p.edit("drawing") as ed:
            for e in ents:
                e.id = None
                ed.add(self.s, e)
        return ents

    def answer(self, opts):
        def ask(count, show):
            got = show(opts)
            self.shown.append((count, set(self.v.selection()), set(got.remove)))
            return opts
        self.win.ask_simplify = ask

    def test_one_undo_step(self):
        ents = self.put()
        before = sorted(e.to_dict()["id"] for e in self.s.entities.values())
        self.v.set_selection({e.id for e in ents})
        self.answer({"dupes": True, "small": 0.2, "outline": True})
        self.v.run(C.SimplifyCmd)
        self.assertIsNone(self.v.cmd)
        # (what would go was selected while the window was open)
        count, sel, gone = self.shown[0]
        self.assertEqual((count, sel), (len(ents), gone))
        kinds = sorted(e.kind for e in self.s.entities.values())
        self.assertEqual(kinds, ["circle"] * 4 + ["line"] * 4)
        self.assertTrue(any(m.startswith("Simplified: ") for m in self.msgs), self.msgs)
        self.p.undo()
        self.assertEqual(sorted(e.to_dict()["id"] for e in self.s.entities.values()), before)

    def test_cancel_changes_nothing(self):
        ents = self.put()
        self.v.set_selection({e.id for e in ents})
        self.win.ask_simplify = lambda count, show: (show({"outline": True}), None)[1]
        n = len(self.p.undo_stack)
        self.v.run(C.SimplifyCmd)
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertEqual(self.v.selection(), {e.id for e in ents})

    def test_nothing_selected_asks_for_objects(self):
        ents = self.put()
        self.answer({"dupes": True, "small": None, "outline": False})
        self.v.set_selection(set())
        self.v.run(C.SimplifyCmd)
        self.assertIsNotNone(self.v.cmd)            # (Select objects, as Erase asks)
        self.v.set_selection({e.id for e in ents})
        self.v.cmd.enter()
        self.assertIsNone(self.v.cmd)
        self.assertEqual(self.shown[0][0], len(ents))

    def test_offered_after_import_unless_turned_off(self):
        ents = self.put()
        self.answer({"dupes": True, "small": None, "outline": False})
        self.win.settings.setValue("simplify_after_import", True)
        self.win.offer_simplify(self.v, [e.id for e in ents])
        self.assertEqual(len(self.shown), 1)
        self.win.settings.setValue("simplify_after_import", False)
        self.win.offer_simplify(self.v, [e.id for e in self.s.entities.values()])
        self.assertEqual(len(self.shown), 1)
        self.win.settings.setValue("simplify_after_import", True)

    def test_the_window(self):
        # (the real window: its choices, what it says, and the options it gives)
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QLabel
        from kanzonascad import dialogs
        ents = self.put()
        seen = []

        def press():
            dlg = next(w for w in QApplication.topLevelWidgets()
                       if isinstance(w, QDialog) and w.isVisible())
            boxes = {b.text(): b for b in dlg.findChildren(QCheckBox)}
            boxes["Outline only (keeps the outside shape and its mounting holes)"].setChecked(
                True)
            seen.append([lb.text() for lb in dlg.findChildren(QLabel)
                         if lb.text().startswith("Removes ") and " of " in lb.text()[:20]])
            dlg.accept()
        QTimer.singleShot(0, press)

        class Store(dict):
            def value(self, k, d=None):
                return self.get(k, d)

            def setValue(self, k, v):
                self[k] = v
        st = Store()
        got = dialogs.simplify_dialog(self.win, len(ents),
                                      lambda o: __import__("kanzonascad.simplify").simplify.plan(
                                          ents, **o), st)
        self.assertEqual(got, {"dupes": True, "small": None, "outline": True})
        self.assertTrue(seen[0][0].startswith("Removes 18 of 26"), seen)
        self.assertEqual(st["simplify_outline"], True)


if __name__ == "__main__":
    unittest.main()
