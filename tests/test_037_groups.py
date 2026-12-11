"""Groups (0.37; the owner, Dec 11 2026: "add the ability to group objects"; asked: as
AutoCAD's GROUP): GROUP makes the selected objects one group, a click or window on one picks
them all (Ctrl+Shift+A: one at a time), a copy is a group of its own, UNGROUP takes it apart,
and Undo and Save keep it."""
import os
import tempfile
import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad.view import CadView


class GroupsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        with self.p.edit("Setup") as ed:
            self.box = ed.add(self.s, M.Polyline([(2, 2), (4, 2), (4, 2.5), (2, 2.5)], True)).id
            self.bar = ed.add(self.s, M.Line((2, 2.25), (4, 2.25))).id
            self.other = ed.add(self.s, M.Line((6, 6), (7, 6))).id

    def tearDown(self):
        CadView.group_pick = True
        if self.v.cmd is not None:
            self.v.cmd.finish()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def group(self, ids=None):
        self.v.set_selection(set(ids or (self.box, self.bar)))
        self.v.run(C.GroupCmd)
        return self.s.entities[self.box].group

    def click(self, q, shift=False):
        v = self.v
        pos = v.to_screen(q)
        mod = Qt.ShiftModifier if shift else Qt.NoModifier
        for t in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            APP.sendEvent(v, QMouseEvent(t, QPointF(pos), v.mapToGlobal(pos),
                                         Qt.LeftButton, Qt.LeftButton, mod))

    def groups_of(self, ents):
        return {e.group for e in ents}

    def test_group_puts_the_objects_in_one_group(self):
        g = self.group()
        self.assertTrue(g)
        self.assertEqual(self.s.entities[self.bar].group, g)
        self.assertIsNone(self.s.entities[self.other].group)
        self.assertEqual(self.v.sel, {self.box, self.bar})

    def test_symbols_group_too(self):
        """(the battery, seed 37001: Insert.copy left the group out)"""
        lib = self.win.library
        self.v.run(C.InsertCmd, lib.get("symbol", "Relay coil"), {"TAG": "CR1"})
        type_in(self.v, "6,4")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        coil = [e for e in self.s.inserts()][-1]
        g = self.group({self.box, coil.id})
        self.assertTrue(g)
        self.assertEqual(self.s.entities[coil.id].group, g)

    def test_group_needs_two_objects(self):
        said = []
        self.v.messaged.connect(said.append)
        self.group({self.box})
        self.assertIsNone(self.s.entities[self.box].group)
        self.assertIn("two objects", said[-1])

    def test_a_click_picks_the_whole_group(self):
        self.group()
        self.v.set_selection(set())
        self.click((2.6, 2.25))                        # (on the bar)
        self.assertEqual(self.v.sel, {self.box, self.bar})
        self.click((2.6, 2.25), shift=True)            # (Shift: the whole group goes)
        self.assertEqual(self.v.sel, set())

    def test_pick_groups_whole_off_picks_one(self):
        self.group()
        self.v.set_selection(set())
        self.win.acts["group_pick"].setChecked(False)
        self.assertFalse(CadView.group_pick)
        self.click((2.6, 2.25))
        self.assertEqual(self.v.sel, {self.bar})
        self.win.acts["group_pick"].setChecked(True)
        self.assertTrue(CadView.group_pick)

    def test_the_action_starts_checked(self):
        self.assertTrue(self.win.acts["group_pick"].isChecked())

    def test_a_window_on_part_of_a_group_takes_it_all(self):
        self.group()
        self.v.set_selection(set())
        # (a crossing window, right to left, over the bar's end only)
        self.v._window = {"start": (4.1, 2.3), "pressed": False, "lasso": None,
                          "crossing": None, "remove": False, "picked": False,
                          "before": set()}
        self.v._finish_window((3.9, 2.2))
        self.assertEqual(self.v.sel, {self.box, self.bar})

    def test_a_copy_is_a_group_of_its_own(self):
        g = self.group()
        self.v.set_selection({self.box, self.bar})
        self.v.run(C.CopyCmd)
        type_in(self.v, "0,0", "0,3")
        self.v.cmd.finish()
        new = [e for e in self.s.entities.values()
               if e.id not in (self.box, self.bar, self.other)]
        self.assertEqual(len(new), 2)
        got = self.groups_of(new)
        self.assertEqual(len(got), 1)
        self.assertNotIn(g, got)
        self.assertNotIn(None, got)

    def test_array_copies_are_groups_of_their_own(self):
        g = self.group()
        self.v.set_selection({self.box, self.bar})
        self.v.run(C.ArrayCmd)
        type_in(self.v, "R", "1", "3", "0", "3")
        by = {}
        for e in self.s.entities.values():
            if e.id != self.other:
                by.setdefault(e.group, set()).add(e.id)
        self.assertEqual(len(by), 3, by)
        self.assertTrue(all(len(ids) == 2 for ids in by.values()), by)
        self.assertIn(g, by)
        self.assertNotIn(None, by)

    def test_offset_is_in_no_group(self):
        self.group()
        self.v.run(C.OffsetCmd)
        type_in(self.v, "0.25")
        self.v.cmd.pick((3.0, 2.0))
        self.v.cmd.point((3.0, 1.0))
        self.v.cmd.enter()
        new = [e for e in self.s.entities.values()
               if e.id not in (self.box, self.bar, self.other)]
        self.assertEqual(len(new), 1)
        self.assertIsNone(new[0].group)

    def test_a_changed_object_stays_in_its_group(self):
        g = self.group()
        with self.p.edit("Move") as ed:
            e = self.s.entities[self.bar]
            ed.change(self.s, e.moved(0.0, 0.05))
        self.assertEqual(self.s.entities[self.bar].group, g)

    def test_trimmed_pieces_stay_in_the_group(self):
        g = self.group()
        with self.p.edit("Cutter") as ed:
            ed.add(self.s, M.Line((3.0, 1.0), (3.0, 3.0)))
        self.v.run(C.TrimCmd)
        self.v.cmd.pick((3.5, 2.25))                    # (the bar's right part cut away)
        self.v.cmd.finish()
        bars = [e for e in self.s.entities.values()
                if isinstance(e, M.Line) and e.p1[1] == 2.25]
        self.assertEqual(len(bars), 1)
        self.assertEqual(max(bars[0].p1[0], bars[0].p2[0]), 3.0)
        self.assertEqual(bars[0].group, g)

    def test_ungroup_takes_the_whole_group_apart(self):
        self.group()
        self.v.set_selection({self.bar})
        self.v.run(C.UngroupCmd)
        self.assertIsNone(self.s.entities[self.box].group)
        self.assertIsNone(self.s.entities[self.bar].group)
        self.v.set_selection(set())
        self.click((2.6, 2.25))
        self.assertEqual(self.v.sel, {self.bar})

    def test_undo_and_redo(self):
        g = self.group()
        self.p.undo()
        self.assertIsNone(self.s.entities[self.box].group)
        self.p.redo()
        self.assertEqual(self.s.entities[self.box].group, g)
        self.v.set_selection({self.box})
        self.v.run(C.UngroupCmd)
        self.p.undo()
        self.assertEqual(self.s.entities[self.bar].group, g)

    def test_erase_takes_the_group(self):
        self.group()
        self.v.set_selection(set())
        self.click((2.6, 2.25))
        self.v.run(C.EraseCmd)
        self.assertEqual(set(self.s.entities), {self.other})

    def test_save_and_open_keep_groups(self):
        g = self.group()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g" + M.FILE_SUFFIX)
            self.p.save(path)
            q = M.Project.load(path)
        s = q.sheets[0]
        self.assertEqual(s.entities[self.box].group, g)
        self.assertEqual(s.entities[self.bar].group, g)
        self.assertIsNone(s.entities[self.other].group)

    def test_dxf_keeps_groups(self):
        """A group goes out as an AutoCAD GROUP and comes back in as a group of its own."""
        import ezdxf
        from kanzonascad import fileio
        self.group()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g.dxf")
            fileio.export_dxf(self.p, self.s, path, include_frame=False)
            doc = ezdxf.readfile(path)
            got = [(name, len(g)) for name, g in doc.groups]
            self.assertEqual(len(got), 1, got)
            self.assertEqual(got[0][1], 2)
            q = M.Project.new()
            t = q.sheets[0]
            ents, rep = fileio.read_drawing(path)
            fileio.add_drawing(q, t, ents, rep, path)
        by = {}
        for e in t.entities.values():
            by.setdefault(e.group, []).append(e)
        named = [g for g in by if g]
        self.assertEqual(len(named), 1, by)
        self.assertEqual(len(by[named[0]]), 2)
        self.assertEqual(len(by.get(None, [])), 1)


if __name__ == "__main__":
    unittest.main()
