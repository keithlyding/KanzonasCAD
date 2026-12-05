"""The bill of materials reads the same after an Undo as before the edit undone: a part erased
and put back by Undo comes last in its sheet, and the first part of a tag gives its
description, so the list must not depend on that order (the sweep, 0.33, seed 7409: its
sheets out of date after an Undo)."""
import unittest

from tests.util import APP, window

from kanzonascad import bom
from kanzonascad import model as M


class AfterUndoTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        d = M.BlockDef("Relay", "symbol", [M.Circle((0, 0), 0.2)],
                       pins=[{"name": "A1", "pos": (0.0, 0.2)}], prefix="CR",
                       tag_pos=(0.0, 0.5), role="device")
        with self.p.edit("x") as ed:
            ed.block(d)
            defn = self.p.blocks["Relay"]
            self.first = ed.add(self.s, M.Insert("Relay", (2.0, 3.0), defn=defn, attrs={
                "TAG": "CR101", "DESC": "First relay", "TAGLOCK": "1"}))
            self.second = ed.add(self.s, M.Insert("Relay", (4.0, 3.0), defn=defn, attrs={
                "TAG": "CR101", "DESC": "Second relay", "TAGLOCK": "1"}))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def descs(self):
        return [(r["tags"], r["desc"]) for r in bom.rows(self.p) if r["tags"]]

    def test_the_same_after_undo(self):
        before = self.descs()
        self.assertEqual(before, [(["CR101"], "First relay")])
        with self.p.edit("Erase") as ed:
            ed.remove(self.s, self.first.id)
        self.assertEqual(self.descs(), [(["CR101"], "Second relay")])
        self.p.undo()
        self.assertEqual(list(self.s.entities)[-1], self.first.id, "put back where it was: "
                         "nothing to test")
        self.assertEqual(self.descs(), before)


if __name__ == "__main__":
    unittest.main()
