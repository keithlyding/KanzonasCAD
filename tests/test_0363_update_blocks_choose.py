"""Update blocks from library lists the blocks that differ, each ticked, with how many copies
the project has and what differs; only the ticked ones take the library's (the owner's
roadmap, Dec 2026: "list the project's blocks that differ from the library's and update only
the ones you choose")."""
import unittest
from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox, QPushButton, QTableWidget

from tests.util import APP, window

from kanzonascad import model as M

NAMES = ("Disconnect 3-pole", "Fuses 3-pole")


class UpdateBlocksChooseTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.lib = self.win.library
        self.p = self.v.project
        self.said = []
        self._info = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *a, **k: self.said.append(a[2]))
        s = self.v.sheet()
        with self.p.edit("place") as ed:
            for k, name in enumerate(NAMES):
                ed.block(self.lib.get("symbol", name))
                for j in range(1 + k):
                    ed.add(s, M.Insert(name, (2.0 + 3 * j, 8.0 - 3 * k),
                                       defn=self.p.blocks[name], attrs={"TAG": "X%d%d" % (k, j)}))
        # the project's copies as an older KanzonasCAD drew them: the tag lower, and the
        # fuses' description changed too
        with self.p.edit("old copies") as ed:
            for name in NAMES:
                d = self.p.blocks[name].to_dict()
                d["tag_pos"] = [0.0, d["tag_pos"][1] - 0.08]
                if name == "Fuses 3-pole":
                    d["description"] = "an old description"
                ed.block(M.BlockDef.from_dict(d))
        self.old = {n: self.p.blocks[n].to_dict() for n in NAMES}

    def tearDown(self):
        QMessageBox.information = self._info
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def run_with(self, answer):
        seen = []

        def exec_(dlg):
            t = dlg.findChild(QTableWidget, "blocks")
            seen.extend(tuple(t.item(i, c).text() for c in range(4)) for i in range(t.rowCount()))
            seen.extend(t.item(i, 0).checkState() for i in range(t.rowCount()))
            return answer(dlg, t)
        with mock.patch.object(QDialog, "exec", exec_):
            got = self.win.update_blocks_from_library()
        return got, seen

    def same_as_library(self, name):
        return self.p.blocks[name].same_as(self.lib.get("symbol", name))

    def test_the_list(self):
        _got, seen = self.run_with(lambda dlg, t: QDialog.Rejected)
        self.assertEqual(seen, [("Disconnect 3-pole", "symbol", "1", "tag"),
                                ("Fuses 3-pole", "symbol", "2", "tag, description"),
                                Qt.Checked, Qt.Checked])

    def test_only_the_ticked_ones(self):
        def untick_fuses(dlg, t):
            t.item(1, 0).setCheckState(Qt.Unchecked)
            return QDialog.Accepted
        steps = len(self.p.undo_stack)
        got, _seen = self.run_with(untick_fuses)
        self.assertEqual(got, 1)
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.assertTrue(self.same_as_library("Disconnect 3-pole"))
        self.assertEqual(self.p.blocks["Fuses 3-pole"].to_dict(), self.old["Fuses 3-pole"])
        self.assertIn("1 left as the project has them", self.win.statusBar().currentMessage())
        self.p.undo()
        self.assertEqual({n: self.p.blocks[n].to_dict() for n in NAMES}, self.old)
        # the fuses are still listed next time, alone
        self.p.redo()
        _got, seen = self.run_with(lambda dlg, t: QDialog.Rejected)
        self.assertEqual(seen, [("Fuses 3-pole", "symbol", "2", "tag, description"), Qt.Checked])

    def test_select_none_and_cancel_change_nothing(self):
        def none(dlg, t):
            [b for b in dlg.findChildren(QPushButton) if b.objectName() == "none"][0].click()
            self.assertEqual({t.item(i, 0).checkState() for i in range(t.rowCount())},
                             {Qt.Unchecked})
            [b for b in dlg.findChildren(QPushButton) if b.objectName() == "all"][0].click()
            self.assertEqual({t.item(i, 0).checkState() for i in range(t.rowCount())},
                             {Qt.Checked})
            [b for b in dlg.findChildren(QPushButton) if b.objectName() == "none"][0].click()
            return QDialog.Accepted
        steps = len(self.p.undo_stack)
        for answer in (none, lambda dlg, t: QDialog.Rejected):
            self.assertEqual(self.run_with(answer)[0], 0)
            self.assertEqual(len(self.p.undo_stack), steps)
            self.assertEqual({n: self.p.blocks[n].to_dict() for n in NAMES}, self.old)

    def test_what_differs_in_words(self):
        a = self.lib.get("symbol", "Disconnect 3-pole")
        self.assertEqual(M.block_changes(a, a), [])
        d = a.to_dict()
        d.update(catalog="140M", rail_pos=[0.0, 0.0], no_fp=True,
                 entities=d["entities"][1:], pins=d["pins"][1:])
        self.assertEqual(M.block_changes(a, M.BlockDef.from_dict(d)),
                         ["drawing", "pins", "part", "DIN rail point", "settings"])
        # (a renamed copy is the same block)
        self.assertEqual(M.block_changes(a, M.renamed_block(a, "Other")), [])


if __name__ == "__main__":
    unittest.main()
