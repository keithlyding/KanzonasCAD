"""Fan in/out from a connector's pins (0.32.1; the owner, Dec 3 2026: an IO-Link master's M12
ports, their pins drawn in a square, "can you not make the m12 connection work? It would be a
prime candidate for fan in/fan out"): a click on a pin while Fan in/out selects picks its
port's pins; each gets a short wire out from the port and a marker numbered by the pin. Since
the owner's Dec 4 2026 drawing ("go at 45s and straights", out on the cable's side, "towards
the center not outside"): the markers in a column on the cable's side, each pin's wire at 45
degrees then straight to its marker, none crossing, the lines on to the point together."""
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


def _crosses(a, b, c, d):
    """Whether segments ab and cd meet (touching counts)."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = side(c, d, a), side(c, d, b), side(a, b, c), side(a, b, d)
    if ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and \
            ((d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12)):
        return True
    near = lambda p, q, r: abs(side(p, q, r)) <= 1e-12 and \
        min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9 and \
        min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9
    return near(c, d, a) or near(c, d, b) or near(a, b, c) or near(a, b, d)


def check_port(test, pins, new, q, u, k):
    """What Fan in/out must have drawn for a port's pins [(name, point)] toward q (u: the way
    toward it, along x or y), worked out from the pins and not from fans.py: a marker per pin
    in one column on the cable's side, at least STUB past the pins and no farther than the
    45-degree runs need, APART apart; from each pin a wire to its marker at 45 degrees and
    straight only, never back; no two of those wires meeting; from each marker a line to q.
    Returns {pin name: marker point}."""
    A = lambda p: p[0] * u[0] + p[1] * u[1]
    B = lambda p: -p[0] * u[1] + p[1] * u[0]
    ms = {m.attrs["COND"]: m.pin_points()[0][1] for m in new if fans.is_marker(m)}
    test.assertEqual(sorted(ms), sorted(n for n, _p in pins))
    cols = {round(A(m), 9) for m in ms.values()}
    test.assertEqual(len(cols), 1, "markers not in one column")
    col = cols.pop()
    front = max(A(p) for _n, p in pins)
    need = max([front + fans.STUB * k] +
               [A(p) + abs(B(ms[n]) - B(p)) for n, p in pins])
    test.assertAlmostEqual(col, need, places=9)
    bs = sorted(B(m) for m in ms.values())
    for x, y in zip(bs, bs[1:]):
        test.assertGreaterEqual(y - x, fans.APART * k - 1e-9)
    wires = [w for w in new if isinstance(w, M.Wire)]
    segs = {}
    for n, p in pins:
        got = [w for w in wires if G.dist(w.points[0], p) < 1e-9 and
               G.dist(w.points[-1], ms[n]) < 1e-9]
        test.assertEqual(len(got), 1, "pin %s's wire" % n)
        pts = got[0].points
        for a, b in zip(pts, pts[1:]):
            da, db = A(b) - A(a), B(b) - B(a)
            test.assertGreater(da, 1e-9, "pin %s's wire goes back" % n)
            test.assertTrue(abs(db) < 1e-9 or abs(abs(db) - da) < 1e-9,
                            "pin %s's wire neither straight nor at 45 degrees" % n)
        segs[n] = list(zip(pts, pts[1:]))
    names = sorted(segs)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            test.assertFalse(any(_crosses(a, b, c, d) for a, b in segs[x] for c, d in segs[y]),
                             "the wires of pins %s and %s meet" % (x, y))
    lines = [e for e in new if isinstance(e, (M.Line, M.Polyline)) and not isinstance(e, M.Wire)]
    for n, m in ms.items():
        ends = [(e.p1, e.p2) if isinstance(e, M.Line) else (e.points[0], e.points[-1])
                for e in lines]
        test.assertTrue(any(G.dist(a, m) < 1e-9 and G.dist(b, q) < 1e-6 for a, b in ends),
                        "no line from marker %s to the cable's point" % n)
    return ms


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
        q = (pins[0][1][0] - 3.0, pins[0][1][1] + 2.0)          # (off to the left)
        self.fan([pins[0][1]], q, "W501")
        new = [x for i, x in self.s.entities.items() if i not in before]
        ms = sorted((x for x in new if fans.is_marker(x)), key=lambda m: m.attrs["COND"])
        # (the first port only, numbered by its pins)
        self.assertEqual([m.attrs["COND"] for m in ms], ["1", "2", "3", "4"])
        self.assertEqual([m.attrs["TAG"] for m in ms], ["W501-1", "W501-2", "W501-3", "W501-4"])
        at = check_port(self, pins[:4], new, q, (-1.0, 0.0), self.s.k())
        # (top to bottom: the far pin's outside the near one's, so they don't cross: pin 2,
        # top right, outermost; pin 1, top left, next; then 4, then 3)
        self.assertEqual(sorted(at, key=lambda n: -at[n][1]), ["2", "1", "4", "3"])
        self.assertEqual(len(new), 12)
        self.v.undo()
        self.assertEqual(set(self.s.entities), before)

    def test_the_lines_come_together_at_45_degrees(self):
        # (the owner's picture, Dec 4 2026: the port's markers in a column, the lines straight
        # on toward the point, in at 45 degrees onto the middle one's, and on as one)
        e = self.master(center_pin=True)
        pins = e.pin_points()
        before = set(self.s.entities)
        q = (16.0, 11.0)                                         # (level with the port)
        self.fan([pins[0][1]], q, "W505")
        new = [x for i, x in self.s.entities.items() if i not in before]
        at = check_port(self, pins[:5], new, q, (1.0, 0.0), self.s.k())
        paths = {}
        for x in new:
            if isinstance(x, M.Polyline) and not isinstance(x, M.Wire):
                n = next(n for n, m in at.items() if G.dist(m, x.points[0]) < 1e-9)
                paths[n] = [tuple(round(c, 9) for c in p) for p in x.points]
        five = at["5"]
        self.assertAlmostEqual(five[1], 11.0, places=9)          # (the middle pin's: level)
        merge = None
        for n, ps in paths.items():
            m = at[n]
            d = abs(m[1] - 11.0)
            self.assertEqual(ps[-1], (16.0, 11.0))
            if d < 1e-9:
                continue
            # (straight on, in at 45 degrees, then along the middle line)
            self.assertEqual(len(ps), 4, (n, ps))
            self.assertAlmostEqual(ps[1][1], m[1], places=9)
            self.assertAlmostEqual(ps[2][0] - ps[1][0], d, places=9)
            self.assertAlmostEqual(ps[2][1], 11.0, places=9)
            merge = ps[2] if merge is None else merge
            self.assertEqual(ps[2], merge, "they come together at one place")
        self.assertNotIn("5", paths)                             # (pin 5's: a straight line)
        self.assertAlmostEqual(merge[0] - max(m[0] for m in at.values()),
                               2 * fans.APART * self.s.k() + fans.RUN * self.s.k(), places=9)

    def test_the_wire_numbers_stand_by_their_markers(self):
        # (the owner, Dec 4 2026: a port's wire numbers printed over each other on its short
        # wires, 21003 over 21004; asked whether to put each beside its marker: "Yes")
        e = self.master(center_pin=True)
        pins = e.pin_points()
        self.fan([pins[0][1]], (16.0, 11.0), "W506")
        with self.p.edit("numbers") as ed:
            wirenums.sync(ed, self.p)
        k = self.s.k()
        h = float(self.p.settings.get("wire_number_height", 0.08)) * k
        ms = {n: got[0][1].pin_points()[0][1]
              for n, got in fans.markers(self.p)["W506"].items()}
        texts = wirenums.labels(self.p, self.s)
        mine = {}
        for n, m in ms.items():
            w = next(w for w in self.s.wires() if G.dist(w.points[-1], m) < 1e-9)
            got = [t for t in texts if t.text == w.num]
            self.assertEqual(len(got), 1, "conductor %s's number" % n)
            t = got[0]
            # (just past the marker toward the cable, over its line, reading away from it)
            self.assertEqual((t.angle, t.align), (0.0, "left"))
            self.assertAlmostEqual(t.pos[0], m[0] + 1.2 * h, places=9)
            self.assertAlmostEqual(t.pos[1], m[1] + 0.4 * h, places=9)
            mine[n] = t.bbox()
        boxes = list(mine.values())
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                self.assertFalse(a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1],
                                 "two numbers on each other")
            # (clear of the fan lines' turns: on the straight run from the marker)
            self.assertLess(a[2], max(m[0] for m in ms.values()) + fans.RUN * k)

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
        # (straight down from the middle, the others round it on the cable's side)
        k = self.s.k()
        p5 = ms["5"][0][1].pin_points()[0][1]
        self.assertAlmostEqual(p5[0], 11.0, places=9)
        self.assertAlmostEqual(p5[1], 11.0 - SIDE / 2 - fans.STUB * k, places=9)
        # (toward the upper left: out to the left, level)
        self.v.undo()
        self.fan([pins[4][1]], (5.0, 13.0), "W503")
        p5 = fans.markers(self.p)["W503"]["5"][0][1].pin_points()[0][1]
        self.assertAlmostEqual(p5[0], 11.0 - SIDE / 2 - fans.STUB * k, places=9)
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

    def test_the_markers_keep_apart_on_a_scaled_sheet(self):
        # (the long battery, 0.32.1, seed 7203, step 427: at 1:9 the master drawn full size is
        # small beside the markers; they stay 1/4" apart on paper, the wires not crossing)
        with self.p.edit("1:9") as ed:
            ed.sheet_meta(self.s, scale=1.0 / 9.0)
        k = self.s.k()
        self.assertAlmostEqual(k, 9.0)
        e = self.master(center_pin=True)
        pins = e.pin_points()
        before = set(self.s.entities)
        q = (10.0 - 30.0, 10.0 - 8.0)
        self.fan([pins[4][1]], q, "W504")
        new = [x for i, x in self.s.entities.items() if i not in before]
        check_port(self, pins[:5], new, q, (-1.0, 0.0), k)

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
