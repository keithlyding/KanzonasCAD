"""Lock numbers..., Unlock on device tags locked on another page's number (their sheet moved
since): they take their sheet's page in that step, not at the next change of the sheets (the
long battery, 0.32, seed 6411: S701 unlocked on page 5 became S501 later, when a sheet's
numbering order was set)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags as tags_mod


class UnlockFollowsPageTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        d = M.BlockDef("Relay", "symbol", [M.Circle((0, 0), 0.2)],
                       pins=[{"name": "A1", "pos": (0.0, 0.2)}], prefix="CR",
                       tag_pos=(0.0, 0.5), role="device")
        self.second = self.p.make_sheet("Second", "schematic")
        with self.p.edit("x") as ed:
            ed.add_sheet(self.second)
            ed.block(d)
            defn = self.p.blocks["Relay"]
            self.relay = ed.add(self.second, M.Insert(
                "Relay", (3, 3), defn=defn,
                attrs=tags_mod.new_attrs(self.p, self.second, defn, {})))
        self.assertEqual(self.tag(), "CR201")
        with self.p.edit("Lock numbers") as ed:
            tags_mod.set_locks(ed, self.second, [self.relay], True)
        with self.p.edit("Add sheet") as ed:
            ed.add_sheet(self.p.make_sheet("Before", "schematic"), 0)
        self.assertEqual(self.p.sheet_number(self.second), "3")
        self.assertEqual(self.tag(), "CR201")             # (locked: as it was)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def tag(self):
        return self.second.entities[self.relay.id].attrs.get("TAG")

    def test_unlocked_it_takes_its_page(self):
        self.v.show_sheet(self.second.id)
        self.win.ask_lock_numbers = lambda project, sheet, n: {
            "lock": False, "wires": False, "tags": True, "sheets": [self.second]}
        self.win.lock_numbers()
        self.assertEqual(self.tag(), "CR301")
        self.p.undo()
        self.assertEqual(self.tag(), "CR201")
        self.assertTrue(tags_mod.locked(self.second.entities[self.relay.id]))


if __name__ == "__main__":
    unittest.main()
