"""Two battery checks. A source arrow's wire on a distribution outlet (BC.own_wire_number_wrong):
when arrows join that wire to another outlet's terminal of the same phase, the two are one
conductor with one number, either outlet's letter (the long battery, 0.31.3, seed 202611305,
step 2198: a source on outlet 2's T2 wire, its destination on outlet 1's, both 1097A; the
check wanted outlet 2's 1097B). Without the arrows, outlet 2's wire must still be its own."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums
from kanzonascad.wirenums import ARROWS


class OutletArrowsCheckTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library

        def ins(ed, name, at, attrs):
            return ed.add(self.s, M.Insert(name, at, 0.0, 1.0, False, attrs,
                                           lib.get("symbol", name), 0.1))
        with self.p.edit("parts") as ed:
            blk = ins(ed, "Distribution block 3-pole", (5.0, 10.0),
                      {"TAG": "PDB101", "DEV": "blk1"})
            self.o1 = ins(ed, "Distribution block outlet 3-pole", (5.0, 6.0),
                          {"TAG": "PDB101", "PARENT": "blk1", "OUTLET": "1"})
            self.o2 = ins(ed, "Distribution block outlet 3-pole", (9.0, 6.0),
                          {"TAG": "PDB101", "PARENT": "blk1", "OUTLET": "2"})
        page = self.p.sheet_number(self.s)
        self.base = wirenums.make(page, 7, "", wirenums.digits(self.p))
        l2 = dict(self.s.entities[blk.id].pin_points())["L2"]
        t1 = dict(self.s.entities[self.o1.id].pin_points())["T2"]
        t2 = dict(self.s.entities[self.o2.id].pin_points())["T2"]
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([l2, (l2[0] - 2.0, l2[1])], num=self.base))
            self.w1 = ed.add(self.s, M.Wire([t1, (t1[0] - 1.5, t1[1])],
                                             num=self.base + "A")).id
            self.w2 = ed.add(self.s, M.Wire([t2, (t2[0] - 1.5, t2[1])],
                                             num=self.base + "A")).id
        self.ends = (t1[0] - 1.5, t1[1]), (t2[0] - 1.5, t2[1])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wrong(self):
        from tests import battery_checks as BC
        return BC.own_wire_number_wrong(self.p, self.s, self.s.entities[self.w2], wirenums.split)

    def test_joined_by_arrows_either_letter(self):
        self.assertEqual(self.s.entities[self.w2].num, self.base + "B")
        self.assertIsNone(self.wrong())
        lib = self.win.library
        with self.p.edit("arrows") as ed:
            for name, at in zip(ARROWS, (self.ends[1], self.ends[0])):
                ed.add(self.s, M.Insert(name, at, 0.0, 1.0, False, {"TAG": self.base + "A"},
                                        lib.get("symbol", name), 0.1))
        # (numbering gives the one conductor one number, outlet 1's)
        nums = {self.s.entities[w].num for w in (self.w1, self.w2)}
        self.assertEqual(nums, {self.base + "A"})
        self.assertIsNone(self.wrong())



class MovedWholePulledEndTest(unittest.TestCase):
    """BC.stretched_clear_of_pins: a wire moved whole (every corner alike) with one end then
    pulled less than 0.01" onto a pin, as any moved end is, is not a stretched wire: it goes
    where it was put, across a pin too (the long battery, 0.31.6, seed 202611267, step 2200:
    a wire moved whole, one end pulled 0.008", taken for one stretched through two pins)."""

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_moved_whole(self):
        from types import SimpleNamespace
        from tests import battery_checks as BC
        name = "Circuit breaker 1-pole"
        d = self.win.library.get("symbol", name)
        with self.p.edit("part") as ed:
            cb = ed.add(self.s, M.Insert(name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": "CB1"}, d,
                                         0.1))
        o = self.s.entities[cb.id].pin_points()[0][1]
        with self.p.edit("parts") as ed:
            ed.change(self.s, self.s.entities[cb.id].moved(6.0 - o[0], 5.0 - o[1]))
            w = ed.add(self.s, M.Wire([(2.0, 5.0), (5.0, 5.0), (5.0, 3.0)]))
        self.assertEqual(self.s.entities[cb.id].pin_points()[0][1], (6.0, 5.0))
        before = self.s.entities[w.id].to_dict()
        # (moved 1, 1 whole: its middle run on the pin; its first end then pulled 0.008")
        with self.p.edit("Move") as ed:
            ed.change(self.s, self.s.entities[w.id].copy(points=[(3.0, 6.008), (6.0, 6.0),
                                                                 (6.0, 4.0)]))
        after = self.s.entities[w.id].to_dict()
        ed = SimpleNamespace(name="Move", ops=[("ent", self.s.id, w.id, before, after)],
                             pin_moves=[(self.s, {"x": (0.0, 0.0)}, {"x": (1.0, 0.0)})])
        self.assertEqual(BC.stretched_clear_of_pins(self.p, ed), 0)
        # (stretched for real, its middle corner moved alone: still caught)
        after2 = dict(after, points=[[2.0, 5.0], [6.0, 6.0], [6.0, 4.0]])
        ed.ops = [("ent", self.s.id, w.id, before, after2)]
        with self.p.edit("stretch") as e2:
            e2.change(self.s, self.s.entities[w.id].copy(points=[(2.0, 5.0), (6.0, 6.0),
                                                                 (6.0, 4.0)]))
        self.assertRaises(AssertionError, BC.stretched_clear_of_pins, self.p, ed)


class UdtOthersCircuitTest(unittest.TestCase):
    """BC.udt_others_alone: another UDT's wire whose number alone changed, to the number the
    rebuild gave the wires it changed on the same circuit, is left as numbering leaves any
    circuit (the battery, seed 603, step 249: 139 to 136-2 with the rebuilt UDT's wire it is
    joined to); to another number it is still caught."""

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_numbered_with_its_circuit(self):
        from types import SimpleNamespace
        from tests import battery_checks as BC
        with self.p.edit("wires") as ed:
            mine = ed.add(self.s, M.Wire([(1.0, 1.0), (3.0, 1.0)], num="136-2"))
            other = ed.add(self.s, M.Wire([(3.0, 1.0), (3.0, 4.0)], num="136-2"))
            ed.add(self.s, M.Wire([(6.0, 1.0), (8.0, 1.0)], num="150"))
        was = {other.id: dict(self.s.entities[other.id].to_dict(), num="139")}
        now = {other.id: self.s.entities[other.id].to_dict()}
        ed = SimpleNamespace(ops=[("ent", self.s.id, mine.id,
                                   dict(self.s.entities[mine.id].to_dict(), num="139"),
                                   self.s.entities[mine.id].to_dict())])
        self.assertEqual(BC.udt_others_alone(self.s, ed, was, now), 0)
        now[other.id] = dict(now[other.id], num="150")
        self.assertRaises(AssertionError, BC.udt_others_alone, self.s, ed, was, now)


if __name__ == "__main__":
    unittest.main()
