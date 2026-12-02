"""A PLC module whose I/O wires can't take its addresses, said on the command line (the owner,
Dec 2 2026: PLC1503 and PLC1504 had no SLOT, and a new wire on one "took on the page number
instead of the plc point"; "We'll add the slot warning to the next fix")."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums


class PlcSlotWarningTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        self.lib = self.win.library

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, block, at, attrs):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.lib.get("symbol", block), attrs)
        type_in(self.v, at)
        self.v.cancel()
        return next(e for i, e in self.s.entities.items()
                    if i not in before and isinstance(e, M.Insert))

    def wire_to(self, mod, pin):
        q = dict(mod.pin_points())[pin]
        with self.p.edit("wire") as ed:
            ed.add(self.s, M.Wire([q, (q[0] - 2.0, q[1])]))

    def set_attrs(self, e, **kw):
        with self.p.edit("attributes") as ed:
            ed.change(self.s, e.copy(attrs=dict(self.s.entities[e.id].attrs, **kw)))

    def test_a_module_with_no_slot_is_found(self):
        mod = self.place("1734-IB8 module", "8,9", {})
        self.wire_to(mod, "2")
        # (off: page numbers are what's asked for, nothing to say)
        self.assertEqual(wirenums.slotless(self.p), [])
        with self.p.edit("settings") as ed:
            ed.project_settings({"wire_numbers_io": True})
        self.assertEqual([e.id for _s, e in wirenums.slotless(self.p)], [mod.id])
        # a slot typed: its wires take addresses, nothing to say
        self.set_attrs(mod, SLOT="4")
        self.assertEqual(wirenums.slotless(self.p), [])
        # the point's own address, with no slot, does as well
        self.set_attrs(mod, SLOT="", ADDR2="Local:4:I.Data.2")
        self.assertEqual(wirenums.slotless(self.p), [])

    def test_a_module_with_no_wires_on_its_points_is_left_alone(self):
        self.place("1734-IB8 module", "8,9", {})
        with self.p.edit("settings") as ed:
            ed.project_settings({"wire_numbers_io": True})
        self.assertEqual(wirenums.slotless(self.p), [])

    def test_said_on_the_command_line_once(self):
        with self.p.edit("settings") as ed:
            ed.project_settings({"wire_numbers_io": True})
        mod = self.place("1734-IB8 module", "8,9", {})
        self.wire_to(mod, "2")
        msg = self.win.statusBar().currentMessage()
        self.assertIn("no SLOT", msg)
        self.assertIn("page numbers", msg)
        # (said when it starts, not again at every edit while it stays so)
        self.win.statusBar().clearMessage()
        self.wire_to(mod, "3")
        self.assertNotIn("no SLOT", self.win.statusBar().currentMessage())


if __name__ == "__main__":
    unittest.main()
