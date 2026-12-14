"""Lock numbers on a device with no tag yet leaves it unlocked, as a wire with no number, so
numbering still gives it one (the battery, 0.37.13, seed 945, step 326: a pilot light left
without a tag, locked blank by Lock numbers, then never tagged)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags as tags_mod


class LockUntaggedTest(unittest.TestCase):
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
            self.tagged = ed.add(self.s, M.Insert(
                "Relay", (3, 3), defn=defn,
                attrs=tags_mod.new_attrs(self.p, self.s, defn, {})))
            self.blank = ed.add(self.s, M.Insert("Relay", (5, 3), defn=defn, attrs={}))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_a_device_with_no_tag_isnt_locked(self):
        self.assertTrue(self.s.entities[self.tagged.id].attrs.get("TAG"))
        self.assertFalse(self.s.entities[self.blank.id].attrs.get("TAG"))
        self.win.ask_lock_numbers = lambda project, sheet, n: {
            "wires": False, "tags": True, "lock": True, "sheets": [self.s]}
        self.win.lock_numbers()
        self.assertTrue(tags_mod.locked(self.s.entities[self.tagged.id]))
        self.assertFalse(tags_mod.locked(self.s.entities[self.blank.id]))
        with self.p.edit("Renumber") as ed:
            tags_mod.renumber_sheet(ed, self.p, self.s)
        self.assertTrue(self.s.entities[self.blank.id].attrs.get("TAG"))


if __name__ == "__main__":
    unittest.main()
