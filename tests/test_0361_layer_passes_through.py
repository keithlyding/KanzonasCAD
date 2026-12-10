"""A wire's layer passes through a block (0.36.1; Benji, Dec 2026: brown, orange and yellow
wires into a contactor's L1-L3, and the wires drawn out of T1-T3 should come out brown, orange
and yellow): a wire drawn from a pin takes the layer of the wire on the pin across from it,
before the layer the pin's kind gives. Block properties, Wire layer passes through: on to
start for contacts, fuses, breakers, disconnects, overloads, terminals...; never for a
transformer, a power supply, a drive or a PLC module (the owner, Dec 10 2026)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import autolayer
from kanzonascad import commands as C
from kanzonascad import library_panel
from kanzonascad import model as M
from kanzonascad import wirelayers
from kanzonascad.symbols_iec import iec_symbols
from kanzonascad.symbols_jic import builtin_symbols


class PassesThroughTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        self.p.settings["wire_layer_start"] = "default"
        self.lib = self.win.library
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p)

    def tearDown(self):
        if self.v.cmd is not None:
            self.v.cancel()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, block, at):
        d = self.lib.get("symbol", block)
        with self.p.edit("Insert") as ed:
            ed.block(self.p.blocks.get(d.name) or d)
            e = ed.add(self.s, M.Insert(d.name, at, defn=self.p.blocks[d.name]))
        return self.s.entities[e.id]

    def feed(self, ins, layers, dx=-1.0):
        """Wires on these layers into the pins named (as drawn before, on any layer)."""
        q = dict(ins.pin_points())
        with self.p.edit("in") as ed:
            for pin, layer in layers.items():
                ed.add(self.s, M.Wire([(q[pin][0] + dx, q[pin][1]), q[pin]], layer=layer))

    def new_wires(self, before):
        return [e for i, e in self.s.entities.items() if i not in before and
                isinstance(e, M.Wire)]

    def wire_from(self, ins, pin, dx=1.0):
        q = dict(ins.pin_points())[pin]
        before = set(self.s.entities)
        self.v.run(C.WireCmd)
        type_in(self.v, "%r,%r" % q, "%r,%r" % (q[0] + dx, q[1]))
        if self.v.cmd is not None:
            self.v.cmd.enter()
        if self.v.cmd is not None:
            self.v.cancel()
        got = self.new_wires(before)
        self.assertEqual(len(got), 1)
        return got[0].layer

    def test_out_of_a_contactor_brown_orange_yellow(self):
        m = self.place("Contactor power contacts 3-pole", (5.0, 6.0))
        self.feed(m, {"L1": "480V BRN", "L2": "480V ORG", "L3": "480V YEL"})
        self.assertNotIn(C.wire_layer(self.v), ("480V BRN", "480V ORG", "480V YEL"))
        self.assertEqual([self.wire_from(m, t) for t in ("T1", "T2", "T3")],
                         ["480V BRN", "480V ORG", "480V YEL"])

    def test_a_bus_out_of_the_pins_keeps_each_phase(self):
        cb = self.place("Circuit breaker 3-pole", (5.0, 6.0))
        self.feed(cb, {"L1": "480V BRN", "L2": "480V ORG", "L3": "480V YEL"})
        q = dict(cb.pin_points())
        before = set(self.s.entities)
        self.v.run(C.BusCmd)
        for t in ("%r,%r" % q["T1"], "%r,%r" % (q["T1"][0] + 2.0, q["T1"][1])):
            self.assertTrue(self.v.input_text(t), t)
        if self.v.cmd is not None:
            self.v.cmd.enter()
        got = {tuple(w.points[0]): w.layer for w in self.new_wires(before)}
        self.assertEqual(got, {q["T1"]: "480V BRN", q["T2"]: "480V ORG",
                               q["T3"]: "480V YEL"})

    def test_either_way_and_on_a_contact(self):
        fu = self.place("Fuses 3-pole", (5.0, 6.0))
        self.feed(fu, {"T2": "480V ORG"}, dx=1.0)
        self.assertEqual(self.wire_from(fu, "L2", -1.0), "480V ORG")
        no = self.place("Contact NO", (5.0, 2.0))
        self.feed(no, {"1": "120V RED"})
        self.assertEqual(self.wire_from(no, "2"), "120V RED")

    def test_never_through_a_transformer_power_supply_or_drive(self):
        t = self.place("Control transformer", (5.0, 6.0))
        self.feed(t, {"H1": "480V BRN"})
        self.assertEqual(self.wire_from(t, "H2"), "480V BLK")       # (its own pin's layer)
        vfd = self.place("Variable frequency drive", (5.0, 2.0))
        self.feed(vfd, {"L1": "480V BRN"})
        self.assertEqual(self.wire_from(vfd, "T1"), "480V BLK")
        for name in ("Control transformer", "Power supply AC/DC", "Variable frequency drive",
                     "1734-IB8 module"):
            d = M.BlockDef.from_dict(dict(self.lib.get("symbol", name).to_dict(),
                                          pass_layer="on"))
            self.assertFalse(autolayer.passes(d), name)

    def test_turned_off_on_the_block_and_in_project_properties(self):
        m = self.place("Contactor power contacts 3-pole", (5.0, 6.0))
        self.feed(m, {"L1": "480V BRN"})
        cur = C.wire_layer(self.v)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"wire_layer_auto": False})
        self.assertEqual(self.wire_from(m, "T1"), cur)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"wire_layer_auto": True})
        new = library_panel.block_with_details(self.p.blocks[m.block], {"pass_layer": "off"})[0]
        with self.p.edit("Block properties") as ed:
            ed.block(new)
        self.assertEqual(self.p.blocks[m.block].pass_layer, "off")
        self.assertEqual(self.wire_from(m, "T1", 2.0), cur)

    def test_by_kind(self):
        on, off = set(), set()
        for d in list(builtin_symbols()) + list(iec_symbols()):
            if d.kind == "symbol":
                (on if autolayer.passes(d) else off).add(d.name)
        for name in ("Contact NO", "Contact NC timed open", "Pushbutton NO", "Fuse",
                     "Circuit breaker 3-pole", "Disconnect 1-pole", "Overload heaters 3-pole",
                     "Overload contact NC", "Starter 3-pole", "Terminal", "Reactor 3-pole",
                     "Distribution block 4-way", "Contactor main contacts 3-pole (IEC)",
                     "Terminal (IEC)"):
            self.assertIn(name, on)
        for name in ("Relay coil", "Contactor coil", "Pushbutton lamp", "Pilot light",
                     "Solenoid", "Motor", "Control transformer", "Power supply AC/DC",
                     "Variable frequency drive", "PLC input", "1734-OB8 module",
                     "Contactor coil (IEC)", "Control transformer (IEC)"):
            self.assertIn(name, off)

    def test_pins_across(self):
        db = self.lib.get("symbol", "Distribution block 4-way")
        self.assertEqual(autolayer.across(db, "IN"), ["OUT1", "OUT2", "OUT3", "OUT4"])
        self.assertEqual(autolayer.across(db, "OUT3"), ["IN"])
        st = self.lib.get("symbol", "Starter 3-pole")
        self.assertEqual(autolayer.across(st, "T2"), ["L2"])
        self.assertEqual(autolayer.across(self.lib.get("symbol", "Motor 3-phase"), "T1"), [])

    def test_kept_in_the_block(self):
        d = M.BlockDef.from_dict(dict(self.lib.get("symbol", "Fuse").to_dict(),
                                      pass_layer="off"))
        self.assertEqual(M.BlockDef.from_dict(d.to_dict()).pass_layer, "off")
        self.assertNotIn("pass_layer", self.lib.get("symbol", "Fuse").to_dict())


if __name__ == "__main__":
    unittest.main()
