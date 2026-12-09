"""A bus whose wires would lie along another circuit's wire is refused, saying which, as one
that would run through a pin is (the battery, seed 8362: a drive's T1-T3 bused out the way
their motor leads already left, one bus wire over another pole's lead; Clean up then made the
circuits one). A wire of its own circuit (its lead from the same pin) or a stub joined to
nothing is left to Clean up, as before."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad.wires import along


class BusAlongWiresTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        dd = self.win.library.get("symbol", "Disconnect 3-pole")
        with self.p.edit("parts") as ed:
            self.ds = ed.add(self.s, M.Insert("Disconnect 3-pole", (8.0, 5.0), 0.0, 1.0, False,
                                              {"TAG": "DS1"}, dd, 0.1))
        self.t = sorted(q for n, q in self.ds.pin_points() if n.startswith("T"))
        self.said = []
        self.v.message = lambda text: self.said.append(text)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def leads(self):
        """A lead from each T pin, 1.5" out the way the bus would leave them."""
        x = self.t[0][0]
        out = -1.5 if x < self.ds.pos[0] else 1.5
        with self.p.edit("leads") as ed:
            for q in self.t:
                ed.add(self.s, M.Wire([q, (q[0] + out, q[1])]))
        return out

    def bus(self, to):
        before = set(self.s.entities)
        self.v.run(C.BusCmd)
        type_in(self.v, "%r,%r" % self.t[0], "%r,%r" % to)
        if self.v.cmd is not None:
            self.v.escape()
        return [e for i, e in self.s.entities.items() if i not in before]

    def other_circuit(self, out):
        """A wire to a pilot light lying along the T1 bus wire's first run (from 1" to 2" out),
        then turning off it to the light."""
        q = self.t[0]
        a, b = (q[0] + out / 1.5, q[1]), (q[0] + 2 * out / 1.5, q[1])
        c = (b[0], b[1] + 2.0)
        lt = self.win.library.get("symbol", "Pilot light")
        with self.p.edit("other") as ed:
            d = M.ensure_block(ed, self.p, lt)
            ins = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": "LT1"}, d)
            pin = min(pp for _n, pp in ins.pin_points())
            ed.add(self.s, ins.copy(pos=(c[0] - pin[0], c[1] - pin[1])))
            return ed.add(self.s, M.Wire([a, b, c]))

    def test_refused_along_another_circuits_wire(self):
        out = 1.5 if self.t[0][0] > self.ds.pos[0] else -1.5
        self.other_circuit(out)
        n = len(self.p.undo_stack)
        new = self.bus((self.t[0][0] + 3 * out, self.t[0][1] - 4.0))
        self.assertEqual(new, [])
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertTrue(any("would lie along wire" in t for t in self.said), self.said)

    def test_its_own_leads_are_left_to_clean_up(self):
        out = self.leads()
        new = self.bus((self.t[0][0] + 3 * out, self.t[0][1] - 4.0))
        self.assertTrue(new, self.said)
        self.assertFalse(any("would lie along" in t for t in self.said), self.said)

    def test_drawn_with_no_leads(self):
        x = self.t[0][0] + (-4.5 if self.t[0][0] < self.ds.pos[0] else 4.5)
        new = self.bus((x, self.t[0][1] - 4.0))
        self.assertEqual(len(new), 3, self.said)
        self.assertFalse(any("would lie along" in t for t in self.said), self.said)


if __name__ == "__main__":
    unittest.main()
