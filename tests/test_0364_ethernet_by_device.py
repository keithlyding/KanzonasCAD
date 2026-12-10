"""A wire layer's Named by device (the owner, Dec 10 2026: the team marked each drive's
Ethernet cable with the drive's tag at both ends, "I actually like that idea... is there a way
I could make this more automated"): its wires are numbered by the tags of the devices they
connect. A cable from a drive to a hub (a device with three or more such cables: the switch)
is the drive's tag; between two drives (a daisy chain) both, each end shown with its own
device first ("the side it starts on would be vfd201, vfd202. Then the finishing side of
vfd202 would say vfd202, vfd201")."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirelayers
from kanzonascad import wirenums


def block(name, prefix, pins):
    return M.BlockDef.from_dict({
        "name": name, "kind": "symbol", "prefix": prefix, "tag_pos": [0.0, 0.5],
        "entities": [M.Line((0.0, 0.0), (0.5 * len(pins), 0.0)).to_dict()],
        "pins": [{"name": n, "pos": [0.5 * i, 0.0]} for i, n in enumerate(pins)]})


class EthernetByDeviceTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p, ["Ethernet"])
            ed.block(block("Switch", "SW", ["P1", "P2", "P3", "P4", "P5"]))
            ed.block(block("Drive", "VFD", ["E1", "E2"]))
        self.assertTrue(self.p.layers["ETHERNET"].tag_numbers)
        self.ids = {}
        with self.p.edit("devices") as ed:
            self.place(ed, "Switch", "SW1", (2.0, 2.0))
            for i, tag in enumerate(("VFD201", "VFD202", "VFD203", "VFD204")):
                self.place(ed, "Drive", tag, (2.0 + 3.0 * i, 8.0))
        self.sw = self.pins("SW1")
        # three drives to the switch; VFD203 on to VFD204 (a daisy chain)
        with self.p.edit("cables") as ed:
            self.cable(ed, self.pins("VFD201")["E1"], self.sw["P1"])
            self.cable(ed, self.pins("VFD202")["E1"], self.sw["P2"])
            self.cable(ed, self.pins("VFD203")["E1"], self.sw["P3"])
            self.chain = self.cable(ed, self.pins("VFD203")["E2"], self.pins("VFD204")["E1"])
            # (a control wire on another layer: numbered by page as ever)
            self.other = ed.add(self.s, M.Wire([(20.0, 2.0), (24.0, 2.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, ed, name, tag, at):
        e = ed.add(self.s, M.Insert(name, at, defn=self.p.blocks[name], attrs={"TAG": tag,
                                                                              "TAG_LOCK": "1"}))
        self.ids[tag] = e.id

    def pins(self, tag):
        return dict(self.s.entities[self.ids[tag]].pin_points())

    def cable(self, ed, a, b):
        mid = (a[0], b[1] + 1.0)
        return ed.add(self.s, M.Wire([a, mid, (b[0], mid[1]), b], layer="ETHERNET"))

    def nums(self):
        return sorted(w.num for w in self.s.wires() if w.layer == "ETHERNET")

    def test_to_the_switch_the_drive_between_drives_both(self):
        self.assertEqual(self.nums(), ["VFD201", "VFD202", "VFD203", "VFD203 / VFD204"])
        self.assertTrue(wirenums.split(self.s.entities[self.other.id].num, wirenums.digits(self.p)))

    def test_each_end_shows_its_own_device_first(self):
        texts = [t.text for t in wirenums.labels(self.p, self.s)]
        self.assertIn("VFD203 / VFD204", texts)
        self.assertIn("VFD204 / VFD203", texts)
        self.assertEqual(texts.count("VFD201"), 1)
        self.assertEqual(wirenums.end_label("VFD203 / VFD204-2", "VFD204"), "VFD204 / VFD203-2")
        self.assertEqual(wirenums.end_label("VFD201", "SW1"), "VFD201")

    def test_a_label_put_by_hand_shows_too(self):
        # (Wire number label on the cable between two drives: its number there as well; the
        # battery, seed 36401)
        w = self.s.entities[self.chain.id]
        with self.p.edit("Wire number label") as ed:
            ed.change(self.s, w.copy(labels=[w.length() / 2.0]))
        texts = [t.text for t in wirenums.labels(self.p, self.s)]
        # (at VFD203's end, and where it was put)
        self.assertEqual(texts.count("VFD203 / VFD204"), 2)
        self.assertEqual(texts.count("VFD204 / VFD203"), 1)

    def test_follows_a_renamed_drive(self):
        e = self.s.entities[self.ids["VFD201"]]
        with self.p.edit("rename") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="VFD205")))
        self.assertIn("VFD205", self.nums())
        self.assertNotIn("VFD201", self.nums())

    def test_a_typed_number_stays(self):
        w = [w for w in self.s.wires() if w.num == "VFD202"][0]
        with self.p.edit("typed") as ed:
            wirenums.set_number(ed, self.p, self.s, w, "NET7", True)
        self.assertIn("NET7", self.nums())

    def test_two_cables_of_one_drive_to_the_switch(self):
        with self.p.edit("second") as ed:
            self.cable(ed, self.pins("VFD201")["E2"], self.sw["P4"])
        self.assertEqual(self.nums(), ["VFD201-1", "VFD201-2", "VFD202", "VFD203",
                                       "VFD203 / VFD204"])

    def test_switched_off_numbered_by_page(self):
        lay = self.p.layers["ETHERNET"]
        with self.p.edit("Layer") as ed:
            ed.layer("ETHERNET", lay.to_dict(), dict(lay.to_dict(), tag_numbers=False))
        self.assertTrue(all(wirenums.split(n, wirenums.digits(self.p)) for n in self.nums()), self.nums())
        self.p.undo()
        self.assertEqual(self.nums(), ["VFD201", "VFD202", "VFD203", "VFD203 / VFD204"])

    def test_through_arrows_to_the_switch_on_another_sheet(self):
        # (a drive on a network page: VFD204's second port out through a source arrow, in
        # on page 2 by its destination to VFD205's port there; 0.36.4 had a switch there
        # with one cable, named as a drive, until 0.36.5 knew a switch by its name)
        net = self.p.make_sheet("Network")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(net)
            ed.add(net, M.Insert("Drive", (2.0, 2.0), defn=self.p.blocks["Drive"],
                                 attrs={"TAG": "VFD205", "TAG_LOCK": "1"}))
        sw2 = [e for e in net.inserts()][0]
        port = dict(sw2.pin_points())["E1"]
        e2 = self.pins("VFD204")["E2"]
        with self.p.edit("cable out") as ed:
            out = ed.add(self.s, M.Wire([e2, (e2[0] + 1.0, e2[1])], layer="ETHERNET"))
            inn = ed.add(net, M.Wire([(port[0], port[1] + 2.0), port], layer="ETHERNET"))
        lib = self.win.library
        with self.p.edit("Cross-reference") as ed:
            wirenums.cross_reference(
                ed, self.p, (self.s, tuple(out.points[-1]), (1.0, 0.0)),
                (net, tuple(inn.points[0]), (0.0, 1.0)), lib.get("symbol", "Source arrow"),
                lib.get("symbol", "Destination arrow"), True)
        a = self.s.entities[out.id].num
        b = net.entities[inn.id].num
        self.assertEqual(a, b)
        self.assertEqual(a, "VFD204 / VFD205")
        self.assertIn("VFD204 / VFD205", [t.text for t in wirenums.labels(self.p, self.s)])
        self.assertIn("VFD205 / VFD204", [t.text for t in wirenums.labels(self.p, net)])

    def test_saved_and_opened(self):
        q = M.Project.from_dict(self.p.to_dict())
        self.assertTrue(q.layers["ETHERNET"].tag_numbers)
        self.assertFalse(M.Layer.from_dict(M.Layer("X").to_dict()).tag_numbers)


if __name__ == "__main__":
    unittest.main()
