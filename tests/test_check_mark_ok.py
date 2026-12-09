"""Check project: a problem marked OK (the owner's PLC modules interlock on the panel, so their
footprints overlap as meant) is no longer listed, kept in the project, one Undo step; and a
device with no tag (a block of one's own made without a tag prefix, the owner's IO-Link
master, Dec 2026) is a warning."""
import unittest

from tests.util import APP, window

from kanzonascad import checks
from kanzonascad import model as M
from tests import test_034_check_project as base


class MarkOkTest(unittest.TestCase):
    T = base.CheckProjectTest
    setUp, tearDown, place, found, panel_sheet = (T.setUp, T.tearDown, T.place, T.found,
                                                  T.panel_sheet)

    def overlapping(self):
        panel = self.panel_sheet()
        name = sorted(self.lib.blocks("footprint")[0])[0]
        a = self.place(name, (10, 10), kind="footprint", sheet=panel)
        w = checks.fp_box(a)
        b = self.place(name, (10 + (w[2] - w[0]) / 2, 10), kind="footprint", sheet=panel)
        got = self.found("overlap")
        self.assertEqual(len(got), 1)
        return panel, a, b, got[0]

    def test_marked_ok_isnt_listed_and_comes_back(self):
        panel, a, b, x = self.overlapping()
        self.win.check_project()
        rows = self.win.checks_panel.table
        n_rows = rows.topLevelItemCount()
        n = len(self.p.undo_stack)
        self.assertTrue(self.win.mark_ok([x], True))
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(self.found("overlap"), [])
        self.assertEqual(rows.topLevelItemCount(), n_rows - 1)
        self.assertIn("1 marked OK", self.win.checks_panel.head.text())
        # (still found when moved: the mark is by what it is about)
        with self.p.edit("move") as ed:
            e = panel.entities[b.id]
            ed.change(panel, e.copy(pos=(e.pos[0] + 0.01, e.pos[1])))
        self.assertEqual(self.found("overlap"), [])
        # (shown again, grayed, and marked not OK through its row's menu)
        self.win.show_marked_ok(True)
        self.assertEqual(rows.topLevelItemCount(), n_rows)
        it = next(rows.topLevelItem(i) for i in range(rows.topLevelItemCount())
                  if rows.topLevelItem(i).data(0, 0x0100).ok)
        self.assertIn("(OK)", it.text(0))
        m = rows.context_menu(it)
        act = next(a for a in m.actions() if a.objectName() == "check_not_ok")
        act.trigger()
        self.assertEqual(len(self.found("overlap")), 1)
        self.win.show_marked_ok(False)
        # (Undo puts the mark back; kept in the project, saved and opened)
        self.p.undo()
        self.assertEqual(self.found("overlap"), [])
        q = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(checks.run(q, only={"overlap"}), [])
        self.assertEqual(len(checks.run(q, only={"overlap"}, marked=True)), 1)

    def test_a_row_menu_marks_it_ok(self):
        _panel, _a, _b, _x = self.overlapping()
        self.win.check_project()
        rows = self.win.checks_panel.table
        it = next(rows.topLevelItem(i) for i in range(rows.topLevelItemCount())
                  if rows.topLevelItem(i).data(0, 0x0100).check == "overlap")
        m = rows.context_menu(it)
        next(a for a in m.actions() if a.objectName() == "check_mark_ok").trigger()
        self.assertEqual(self.found("overlap"), [])

    def test_a_mark_of_something_erased_is_dropped(self):
        panel, a, b, x = self.overlapping()
        self.win.mark_ok([x], True)
        with self.p.edit("erase") as ed:
            ed.remove(panel, a.id)
            ed.remove(panel, b.id)
        self.win.mark_ok([], True)          # (nothing to mark: nothing changes)
        # (the next mark made drops the one of objects gone)
        c = self.place(sorted(self.lib.blocks("footprint")[0])[0], (40, 10), kind="footprint",
                       sheet=panel)
        w = checks.fp_box(c)
        self.place(sorted(self.lib.blocks("footprint")[0])[0], (40 + (w[2] - w[0]) / 2, 10),
                   kind="footprint", sheet=panel)
        y, = self.found("overlap")
        self.win.mark_ok([y], True)
        self.assertEqual(checks.marked_ok(self.p), [y.ok_key()])

    def test_a_device_with_no_tag(self):
        d = M.BlockDef("My IO master", "symbol", pins=[{"name": "1", "pos": (0.0, 0.0)},
                                                       {"name": "2", "pos": (1.0, 0.0)}])
        g = M.BlockDef("My ground", "symbol", pins=[{"name": "1", "pos": (0.0, 0.0)}])
        with self.p.edit("blocks") as ed:
            ed.block(d)
            ed.block(g)
            e = ed.add(self.s, M.Insert(d.name, (5.0, 5.0), 0.0, 1.0, False, {}, d))
            ed.add(self.s, M.Insert(g.name, (8.0, 5.0), 0.0, 1.0, False, {}, g))
        got = self.found("no_tag")
        self.assertEqual([(x.ids, x.text, x.level) for x in got],
                         [((e.id,), "Device My IO master has no tag", checks.WARNING)])
        # (tagged: not listed; a relay coil placed gets its tag)
        with self.p.edit("tag") as ed:
            ed.change(self.s, self.s.entities[e.id].copy(attrs={"TAG": "IOL1"}))
        self.place("Relay coil", (3, 9))
        self.assertEqual(self.found("no_tag"), [])

    def test_no_tag_on_panels_arrows_and_terminals(self):
        self.place("Terminal", (3, 3))
        self.place("Source arrow", (6, 3))
        self.place("Ground", (9, 3))
        self.assertEqual(self.found("no_tag"), [])
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
