"""Cables named by device, after 0.36.4 (the owner, Dec 10 2026):
- "It needs to be the same thing for plcs. I don't want eth102/plc1401... Eth shouldn't be on
  there": a PLC with three Ethernet cables counted as a switch, so its cable to the switch took
  both tags. A switch is now a device called one (its block, description or DESC says
  "switch"); only a project with none falls back to counting cables.
- "automatic wire labels between device and number needs to be able to be individually
  overwrittable": a cable's own Named by device (As its layer, Yes, No) and, at each end on a
  device, its own text (Properties)."""
import json
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirelayers
from kanzonascad import wirenums
from kanzonascad import wires as W


def block(name, prefix, pins, description=""):
    return M.BlockDef.from_dict({
        "name": name, "kind": "symbol", "prefix": prefix, "tag_pos": [0.0, 0.5],
        "description": description,
        "entities": [M.Line((0.0, 0.0), (0.5 * len(pins), 0.0)).to_dict()],
        "pins": [{"name": n, "pos": [0.5 * i, 0.0]} for i, n in enumerate(pins)]})


class Base(unittest.TestCase):
    SWITCH = "16-Port Ethernet Switch"

    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p, ["Ethernet"])
            ed.block(block(self.SWITCH, "ETH", ["P1", "P2", "P3", "P4"]))
            ed.block(block("CPU", "PLC", ["A1", "A2", "A3"]))
            ed.block(block("Panel view", "HMI", ["E1"]))
            ed.block(block("Drive", "VFD", ["E1", "E2"]))
        self.ids = {}
        with self.p.edit("devices") as ed:
            self.place(ed, self.SWITCH, "ETH102", (2.0, 2.0))
            self.place(ed, "CPU", "PLC1401", (10.0, 2.0))
            self.place(ed, "Panel view", "HMI101", (16.0, 2.0))
            self.place(ed, "Drive", "VFD201", (20.0, 8.0))
        # the PLC has three cables (the switch, the HMI, a drive); the switch two
        with self.p.edit("cables") as ed:
            self.to_sw = self.cable(ed, self.pins("PLC1401")["A1"], self.pins("ETH102")["P1"])
            self.to_hmi = self.cable(ed, self.pins("PLC1401")["A2"], self.pins("HMI101")["E1"])
            self.cable(ed, self.pins("PLC1401")["A3"], self.pins("VFD201")["E2"])
            self.drive = self.cable(ed, self.pins("VFD201")["E1"], self.pins("ETH102")["P2"])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, ed, name, tag, at):
        e = ed.add(self.s, M.Insert(name, at, defn=self.p.blocks[name],
                                    attrs={"TAG": tag, "TAG_LOCK": "1"}))
        self.ids[tag] = e.id

    def pins(self, tag):
        return dict(self.s.entities[self.ids[tag]].pin_points())

    def cable(self, ed, a, b):
        # (each at its own height: cables laid over each other would join)
        self.up = getattr(self, "up", 0.0) + 1.0
        mid = (a[0], a[1] + 1.0 + self.up)
        return ed.add(self.s, M.Wire([a, mid, (b[0], mid[1]), b], layer="ETHERNET"))

    def num(self, w):
        return self.s.entities[w.id].num

    def texts(self):
        return [t.text for t in wirenums.labels(self.p, self.s)]


class SwitchByNameTest(Base):
    def test_a_plc_to_the_switch_is_the_plc(self):
        self.assertEqual(self.num(self.to_sw), "PLC1401")
        self.assertEqual(self.num(self.drive), "VFD201")
        # (two devices, neither a switch: from and to, as drives in a chain)
        self.assertEqual(self.num(self.to_hmi), "HMI101 / PLC1401")

    def test_called_a_switch_by_its_description_or_desc(self):
        d = self.p.blocks[self.SWITCH]
        with self.p.edit("rename block") as ed:
            ed.block(M.BlockDef.from_dict(dict(d.to_dict(), name=self.SWITCH,
                                               description="Managed Ethernet switch")))
        self.assertTrue(wirenums.is_switch(self.s.entities[self.ids["ETH102"]]))
        ins = M.Insert("Drive", (0, 0), defn=self.p.blocks["Drive"],
                       attrs={"DESC": "network switch"})
        self.assertTrue(wirenums.is_switch(ins))
        self.assertFalse(wirenums.is_switch(self.s.entities[self.ids["PLC1401"]]))
        # (the owner's footprint: "Switch 16-port")
        self.assertTrue(wirenums.is_switch(
            M.Insert("Drive", (0, 0), defn=self.p.blocks["Drive"], attrs={"DESC": "Switch 16-port"})))
        # (a limit, selector or disconnect switch isn't one: the Kanzonas-Site review)
        for desc in ("Limit switch", "Selector switch, 3 position", "Disconnect switch",
                     "Switchgear"):
            self.assertFalse(wirenums.is_switch(
                M.Insert("Drive", (0, 0), defn=self.p.blocks["Drive"], attrs={"DESC": desc})),
                desc)


class CountedWhenNoneIsCalledASwitchTest(Base):
    SWITCH = "Network box"

    def test_three_cables_make_a_hub(self):
        # (no device called a switch: the PLC, with three cables, is taken for one, as in
        # 0.36.4)
        self.assertEqual(self.num(self.to_sw), "ETH102")
        self.assertEqual(self.num(self.to_hmi), "HMI101")


class PerCableTest(Base):
    def set_by_device(self, w, value):
        with self.p.edit("Named by device") as ed:
            ed.change(self.s, self.s.entities[w.id].copy(by_device=value))

    def test_no_numbers_it_by_page_and_undo_brings_the_tag_back(self):
        self.set_by_device(self.drive, False)
        self.assertTrue(wirenums.split(self.num(self.drive), wirenums.digits(self.p)))
        self.assertEqual(self.num(self.to_sw), "PLC1401")
        self.p.undo()
        self.assertEqual(self.num(self.drive), "VFD201")

    def test_yes_on_a_layer_that_isnt(self):
        lay = self.p.layers["ETHERNET"]
        with self.p.edit("off") as ed:
            ed.layer("ETHERNET", lay.to_dict(), dict(lay.to_dict(), tag_numbers=False))
        self.assertTrue(wirenums.split(self.num(self.to_sw), wirenums.digits(self.p)))
        self.set_by_device(self.to_sw, True)
        self.assertEqual(self.num(self.to_sw), "PLC1401")
        self.assertTrue(wirenums.split(self.num(self.drive), wirenums.digits(self.p)))

    def test_kept_through_save_cut_and_join(self):
        w = self.s.entities[self.to_hmi.id].copy(by_device=False,
                                                 end_texts={str(self.ids["HMI101"]): "PV"})
        back = M.Entity.from_dict(json.loads(json.dumps(w.to_dict())))
        self.assertIs(back.by_device, False)
        self.assertEqual(back.end_texts, {str(self.ids["HMI101"]): "PV"})
        keeps = W._cut_keeps(w, 0.0, 1.0)
        self.assertEqual((keeps["by_device"], keeps["end_texts"]), (False, w.end_texts))
        joined = W._joined_named(M.Wire([(0, 0), (1, 0)]), w)
        self.assertEqual((joined["by_device"], joined["end_texts"]), (False, w.end_texts))
        self.assertNotIn("by_device", M.Wire([(0, 0), (1, 0)]).to_dict())


class EndTextTest(Base):
    def test_one_end_its_own_the_other_automatic(self):
        self.assertIn("PLC1401 / HMI101", self.texts())
        w = self.s.entities[self.to_hmi.id]
        with self.p.edit("end text") as ed:
            ed.change(self.s, w.copy(end_texts={str(self.ids["PLC1401"]): "PLC1401 ENET2"}))
        texts = self.texts()
        self.assertIn("PLC1401 ENET2", texts)
        self.assertNotIn("PLC1401 / HMI101", texts)
        self.assertIn("HMI101 / PLC1401", texts)
        # (the cable's own name, in the wire list, is unchanged)
        self.assertEqual(self.num(self.to_hmi), "HMI101 / PLC1401")

    def test_on_a_cable_with_one_tag(self):
        w = self.s.entities[self.drive.id]
        with self.p.edit("end text") as ed:
            ed.change(self.s, w.copy(end_texts={str(self.ids["ETH102"]): "VFD201 P2"}))
        texts = self.texts()
        self.assertIn("VFD201 P2", texts)
        self.assertIn("VFD201", texts)


class PropertiesTest(Base):
    def settle(self):
        for _i in range(500):
            if not self.win.props_busy():
                return
            QTest.qWait(5)
        self.fail("the panel never filled")

    def select(self, w):
        self.win.properties()
        self.v.set_selection({w.id})
        self.settle()

    def w(self, key):
        got = self.win.props_panel.widgets.get(key)
        self.assertIsNotNone(got, "no field %s: %s" % (key, sorted(self.win.props_panel.widgets)))
        return got

    def test_named_by_device_and_end_labels(self):
        self.select(self.to_hmi)
        c = self.w("by_device")
        i = c.findText("No")
        c.setCurrentIndex(i)
        c.activated.emit(i)
        self.settle()
        self.assertIs(self.s.entities[self.to_hmi.id].by_device, False)
        self.assertTrue(wirenums.split(self.num(self.to_hmi), wirenums.digits(self.p)))
        i = c.findText("As its layer")
        c.setCurrentIndex(i)
        c.activated.emit(i)
        self.settle()
        self.assertEqual(self.num(self.to_hmi), "HMI101 / PLC1401")
        # (one field per end on a device, named by its tag)
        labels = {self.win.props_panel.widgets[k].property("label") or k
                  for k in self.win.props_panel.widgets if k.startswith("end_text_")}
        self.assertEqual(len(labels), 2)
        e = self.w("end_text_1")
        e.setFocus()
        e.selectAll()
        QTest.keyClicks(e, "PV ENET")
        QTest.keyClick(e, Qt.Key_Return)
        self.settle()
        got = self.s.entities[self.to_hmi.id].end_texts
        self.assertEqual(got, {str(self.ids["HMI101"]): "PV ENET"})
        self.assertIn("PV ENET", self.texts())
        e = self.w("end_text_1")
        e.setFocus()
        e.selectAll()
        QTest.keyClick(e, Qt.Key_Delete)
        QTest.keyClick(e, Qt.Key_Return)
        self.settle()
        self.assertEqual(self.s.entities[self.to_hmi.id].end_texts, {})

    def test_saved_and_opened(self):
        w = self.s.entities[self.to_hmi.id]
        with self.p.edit("end text") as ed:
            ed.change(self.s, w.copy(by_device=True,
                                     end_texts={str(self.ids["HMI101"]): "PV"}))
        q = M.Project.from_dict(json.loads(json.dumps(self.p.to_dict())))
        got = [x for s in q.sheets for x in s.wires() if x.id == w.id][0]
        self.assertEqual((got.by_device, got.end_texts), (True, {str(self.ids["HMI101"]): "PV"}))


if __name__ == "__main__":
    unittest.main()
