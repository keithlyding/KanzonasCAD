"""Fan in/out from a connector's pins (0.32.1; the owner, Dec 3 2026: an IO-Link master's M12
ports, their pins drawn in a square, "can you not make the m12 connection work? It would be a
prime candidate for fan in/fan out"): a click on a pin while Fan in/out selects picks its
port's pins; each gets a short wire out from the port and a marker numbered by the pin."""
import math
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wirenums

SIDE = 0.2      # (an M12 port's pins: the corners of a square this wide)


def m12_master(center_pin=False):
    """Two M12 ports an inch apart, each with pins 1-4 at the corners of a square (1 top left,
    then round), and 5 in the middle when center_pin: the same names on both ports."""
    pins = []
    for cx in (1.0, 2.0):
        h = SIDE / 2
        for n, (dx, dy) in zip("1234", [(-h, h), (h, h), (h, -h), (-h, -h)]):
            pins.append({"name": n, "pos": (cx + dx, 1.0 + dy)})
        if center_pin:
            pins.append({"name": "5", "pos": (cx, 1.0)})
    return M.BlockDef("Test IO-Link master", "symbol",
                      [M.Polyline([(0.5, 0.5), (2.5, 0.5), (2.5, 1.5), (0.5, 1.5)], True)],
                      pins=pins, prefix="IOL", tag_pos=(1.5, 1.7), role="device")


class FanFromPinsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def master(self, center_pin=False, at=(10.0, 10.0)):
        with self.p.edit("master") as ed:
            d = M.ensure_block(ed, self.p, m12_master(center_pin))
            return ed.add(self.s, M.Insert(d.name, at, 0.0, 1.0, False, {"TAG": "IOL1"}, d))

    def fan(self, clicks, q, cable):
        self.v.set_selection(set())
        self.v.run(C.FanCmd)
        self.assertTrue(self.v.cmd.selecting())
        for c in clicks:
            self.assertTrue(self.v.cmd.select_click(c))
        self.v.cmd.enter()
        type_in(self.v, "%g,%g" % q)
        type_in(self.v, cable)
        self.assertIsNone(self.v.cmd)

    def test_a_click_on_a_pin_fans_out_its_port(self):
        e = self.master()
        pins = e.pin_points()
        before = set(self.s.entities)
        q = (pins[0][1][0] - 3.0, pins[0][1][1] + 2.0)
        self.fan([pins[0][1]], q, "W501")
        new = [x for i, x in self.s.entities.items() if i not in before]
        ms = sorted((x for x in new if fans.is_marker(x)), key=lambda m: m.attrs["COND"])
        # (the first port only, numbered by its pins, each STUB out from the port's middle)
        self.assertEqual([m.attrs["COND"] for m in ms], ["1", "2", "3", "4"])
        self.assertEqual([m.attrs["TAG"] for m in ms], ["W501-1", "W501-2", "W501-3", "W501-4"])
        mid = (10.0 + 1.0, 10.0 + 1.0)
        k = self.s.k()
        for m, (_n, p) in zip(ms, pins[:4]):
            d = math.hypot(p[0] - mid[0], p[1] - mid[1])
            want = (p[0] + (p[0] - mid[0]) / d * fans.STUB * k,
                    p[1] + (p[1] - mid[1]) / d * fans.STUB * k)
            got = m.pin_points()[0][1]
            self.assertAlmostEqual(got[0], want[0], places=9)
            self.assertAlmostEqual(got[1], want[1], places=9)
            # (a wire from the pin to the marker, a line on from it to the cable's point)
            self.assertTrue(any(isinstance(w, M.Wire) and
                                [tuple(x) for x in w.points] == [tuple(p), tuple(want)]
                                for w in new))
            self.assertTrue(any(isinstance(ln, M.Line) and
                                math.hypot(ln.p1[0] - want[0], ln.p1[1] - want[1]) < 1e-9 and
                                math.hypot(ln.p2[0] - q[0], ln.p2[1] - q[1]) < 1e-9
                                for ln in new))
        self.assertEqual(len(new), 12)
        self.v.undo()
        self.assertEqual(set(self.s.entities), before)

    def test_a_click_on_a_picked_pin_drops_it(self):
        e = self.master()
        pins = e.pin_points()
        self.fan([pins[5][1], pins[6][1]], (25.0, 5.0), "W502")    # (port 2, its pin 3 off)
        ms = fans.markers(self.p)["W502"]
        self.assertEqual(sorted(ms), ["1", "2", "4"])
        for n, got in ms.items():
            p = got[0][1].pin_points()[0][1]
            self.assertLess(p[0] - 10.0, 2.5)
            self.assertGreater(p[0] - 10.0, 1.5)                  # (beside port 2)

    def test_the_middle_pin_goes_toward_the_cable_and_the_two_ends_are_one_wire(self):
        e = self.master(center_pin=True)
        pins = e.pin_points()
        q = (10.0 + 1.0, 10.0 - 4.0)
        self.fan([pins[4][1]], q, "W503")                          # (the middle pin)
        ms = fans.markers(self.p)["W503"]
        self.assertEqual(sorted(ms), ["1", "2", "3", "4", "5"])
        # (straight down, between pins 3 and 4: not onto another pin's wire)
        p5 = ms["5"][0][1].pin_points()[0][1]
        self.assertAlmostEqual(p5[0], 11.0, places=9)
        self.assertAlmostEqual(p5[1], 11.0 - fans.STUB * self.s.k(), places=9)
        # (toward the upper left: between pins 1 and 4, straight left)
        self.v.undo()
        self.fan([pins[4][1]], (5.0, 13.0), "W503")
        p5 = fans.markers(self.p)["W503"]["5"][0][1].pin_points()[0][1]
        self.assertAlmostEqual(p5[0], 11.0 - fans.STUB * self.s.k(), places=9)
        self.assertAlmostEqual(p5[1], 11.0, places=9)
        self.v.undo()
        self.fan([pins[4][1]], q, "W503")
        ms = fans.markers(self.p)["W503"]
        # (the other end: five wires, fanned in as 1 to 5)
        with self.p.edit("far") as ed:
            ws = [ed.add(self.s, M.Wire([(30.0, 3.0 + i * 0.5), (32.0, 3.0 + i * 0.5)]))
                  for i in range(5)]
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.FanCmd)
        type_in(self.v, "34,4")
        type_in(self.v, "W503")
        self.assertEqual(fans.unmatched(self.p, "W503"), ([], []))
        gs = wirenums._assemble(self.p)[0]
        group = {w.id: g for g, nodes in gs.items() for _sh, got in nodes for w in got}
        for n, got in fans.markers(self.p)["W503"].items():
            on = set()
            for sh, m in got:
                at = m.pin_points()[0][1]
                on |= {group.get(w.id) for w in sh.query_point(at, 1e-6)
                       if isinstance(w, M.Wire) and w.touches(at, 1e-6)}
            on.discard(None)
            self.assertEqual(len(on), 1, "conductor %s" % n)

    def test_the_middle_pin_clears_the_others_on_a_scaled_sheet(self):
        # (the long battery, 0.32.1, seed 7203, step 427: at 1:9 the master drawn full size is
        # small beside the stubs, and the middle pin's marker came 0.19" on paper from a corner
        # pin's; it now goes out as far as it needs to be 1/4" from them, no farther)
        with self.p.edit("1:9") as ed:
            ed.sheet_meta(self.s, scale=1.0 / 9.0)
        k = self.s.k()
        self.assertAlmostEqual(k, 9.0)
        e = self.master(center_pin=True)
        pins = e.pin_points()
        self.fan([pins[4][1]], (10.0 - 30.0, 10.0 - 8.0), "W504")
        ms = fans.markers(self.p)["W504"]
        at = {n: got[0][1].pin_points()[0][1] for n, got in ms.items()}
        names = sorted(at)
        self.assertEqual(names, ["1", "2", "3", "4", "5"])
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertGreaterEqual(G.dist(at[a], at[b]), fans.APART * k - 1e-9, (a, b))
        L = fans.STUB * k
        t = G.dist(pins[4][1], at["5"])
        self.assertGreater(t, L)
        self.assertAlmostEqual((t - L) / (L / 4), round((t - L) / (L / 4)), places=6)
        # (a quarter stub shorter would be too near a corner pin's marker)
        u = ((at["5"][0] - pins[4][1][0]) / t, (at["5"][1] - pins[4][1][1]) / t)
        b0 = (pins[4][1][0] + u[0] * (t - L / 4), pins[4][1][1] + u[1] * (t - L / 4))
        self.assertTrue(any(G.dist(b0, at[n]) < fans.APART * k for n in "1234"))
        for n in "1234":
            i = int(n) - 1
            self.assertAlmostEqual(G.dist(pins[i][1], at[n]), L, places=9)

    def test_a_pin_with_a_wire_already_is_left_to_its_wire(self):
        e = self.master()
        pins = e.pin_points()
        with self.p.edit("w") as ed:
            ed.add(self.s, M.Wire([pins[1][1], (pins[1][1][0], pins[1][1][1] + 2.0)]))
        self.fan([pins[0][1]], (5.0, 5.0), "W504")
        self.assertEqual(sorted(fans.markers(self.p)["W504"]), ["1", "3", "4"])

    def test_pins_are_ringed_while_picked(self):
        e = self.master()
        pins = e.pin_points()
        self.v.set_selection(set())
        self.v.run(C.FanCmd)
        self.assertEqual(self.v.cmd.select_marks(), [])
        self.v.cmd.select_click(pins[0][1])
        rings = self.v.cmd.select_marks()
        self.assertEqual(sorted(tuple(c.center) for c in rings),
                         sorted(tuple(p) for _n, p in pins[:4]))
        self.v.grab().size()                                     # (drawn while selecting)
        self.assertFalse(self.v.cmd.select_click((0.0, 0.0)))   # (not a pin: selects)
        self.v.cmd.finish()


if __name__ == "__main__":
    unittest.main()
