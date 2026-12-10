"""A PLC I/O module's footprint asks for the module's slot as it is placed (the owner, Dec 10
2026: "When I place a plc io card footprint, it needs to prompt me for what slot number it
is"): Enter takes the one offered (the module's own, else the lowest free from 1), a number
typed sets it, N leaves the module as it is; the module's SLOT is set in the step that places
the footprint (one Undo), and a footprint of a device with no SLOT is not asked."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C


class PlcSlotTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        self.sch = self.v.sheet()
        for at in ("3,6", "9,6"):
            self.v.run(C.InsertCmd, self.lib.get("symbol", "1734-IB8 module"), {})
            type_in(self.v, at)
            while self.v.cmd is not None:
                self.v.cmd.enter()
        self.mods = sorted(self.sch.inserts(), key=lambda e: e.attrs["TAG"])
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Relay coil"), {})
        type_in(self.v, "3,1")
        self.coil = [e for e in self.sch.inserts() if e.block == "Relay coil"][0]
        self.panel = self.p.make_sheet("Panel")
        self.panel.kind = "panel"
        with self.p.edit("panel") as ed:
            ed.add_sheet(self.panel, 1)
        self.v.show_sheet(self.panel.id)
        self.fp = self.lib.get("footprint", "1734 POINT I/O module on its base (approximate)")
        self.prompts = []
        self.v.promptChanged.connect(lambda text, *a: self.prompts.append(text))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def place(self, at, *keys):
        before = set(self.panel.entities)
        self.v.run(C.InsertCmd, self.fp, {})
        type_in(self.v, at, *keys)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.panel.entities.items() if i not in before][0]

    def mod(self, i):
        return self.sch.entities[self.mods[i].id]

    def test_enter_takes_the_lowest_free_slot(self):
        n = len(self.p.undo_stack)
        a = self.place("5,5", self.mods[0].attrs["TAG"])
        self.assertEqual(a.attrs["PARENT"], self.mods[0].attrs["DEV"])
        self.assertTrue(any(t.startswith("Slot of %s: Enter for 1" % self.mods[0].attrs["TAG"])
                            for t in self.prompts), self.prompts)
        self.assertEqual(self.mod(0).attrs.get("SLOT"), "1")
        self.assertEqual(len(self.p.undo_stack), n + 1)        # (placed and set: one step)
        self.place("9,5", self.mods[1].attrs["TAG"])
        self.assertEqual(self.mod(1).attrs.get("SLOT"), "2")   # (1 is the first one's)
        self.p.undo()
        self.assertFalse((self.mod(1).attrs.get("SLOT") or "").strip())
        self.assertEqual(self.mod(0).attrs.get("SLOT"), "1")

    def test_typed_and_none(self):
        self.place("5,5", self.mods[0].attrs["TAG"], "4")
        self.assertEqual(self.mod(0).attrs.get("SLOT"), "4")
        self.place("9,5", self.mods[1].attrs["TAG"], "N")
        self.assertFalse((self.mod(1).attrs.get("SLOT") or "").strip())

    def test_its_own_slot_offered(self):
        cur = self.mod(1)
        with self.p.edit("slot") as ed:
            ed.change(self.sch, cur.copy(attrs=dict(cur.attrs, SLOT="7")))
        self.place("5,5", self.mods[1].attrs["TAG"])
        self.assertTrue(any("Enter for 7 (its slot now)" in t for t in self.prompts),
                        self.prompts)
        self.assertEqual(self.mod(1).attrs.get("SLOT"), "7")

    def test_not_a_number_asked_again(self):
        self.v.run(C.InsertCmd, self.fp, {})
        type_in(self.v, "5,5", self.mods[0].attrs["TAG"], "x")
        self.assertIsNotNone(self.v.cmd)                       # (still asking)
        type_in(self.v, "3")
        self.assertEqual(self.mod(0).attrs.get("SLOT"), "3")

    def test_not_asked_for_another_device(self):
        self.place("5,5", self.coil.attrs["TAG"])
        self.assertFalse(any(t.startswith("Slot of") for t in self.prompts), self.prompts)


if __name__ == "__main__":
    unittest.main()
