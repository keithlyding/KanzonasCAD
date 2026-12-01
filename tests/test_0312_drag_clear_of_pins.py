"""A wire dragged by its own grips never passes through another symbol's pin on the way: that
wires it to the pin, two circuits made one (the owner, Dec 2026; the battery, 0.31.1, seed
603: wire 27's run dragged sideways far to the left ran its top leg through breaker Q121's
pin L1). As for a symbol's stretched wires (0.31.1): the plain drag when it runs clear, else
another square way, else round the symbols, else a straight slanted piece.

- A run dragged sideways goes where it was put; its legs take a way clear of the pins. A run
  whose new place itself lies across a pin is refused, saying which pin.
- An end dragged lands where it was dropped (on a pin: on that pin); the way to it keeps clear
  of the pins it passed. Several ends picked with Shift and dragged together (a bus's), each
  finds its own way, none along another."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wires as W


class DragClearOfPinsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.said = []
        self.v.message = lambda text, *a: self.said.append(text)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, angle, tag):
        d = self.win.library.get("symbol", name)
        with self.p.edit("part") as ed:
            e = ed.add(self.s, M.Insert(name, at, angle, 1.0, False, {"TAG": tag}, d, 0.1))
        return dict(self.s.entities[e.id].pin_points())

    def wire(self, pts):
        with self.p.edit("wire") as ed:
            return ed.add(self.s, M.Wire([list(q) for q in pts])).id

    def through(self):
        """(wire id, tag, pin) of every wire passing through a pin anywhere but its ends."""
        out = []
        for e in self.s.inserts():
            for n, q in e.pin_points():
                for w in self.s.wires():
                    if w.touches(q) and not any(G.dist(q, x) < 1e-6
                                                for x in (w.points[0], w.points[-1])):
                        out.append((w.id, e.attrs.get("TAG"), n))
        return out

    def drag(self, wid, grip, to, others=()):
        w = self.s.entities[wid]
        self.v.run(C.GripCmd, w, grip, [(self.s.entities[o], i) for o, i in others])
        type_in(self.v, "%r,%r" % to)
        while self.v.cmd is not None:
            self.v.cmd.enter()

    def square(self, wid):
        w = self.s.entities[wid]
        self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                            for a, b in zip(w.points, w.points[1:])), w.points)

    # ---- a run dragged sideways ------------------------------------------------------------
    def run_setup(self):
        # (fuses turned to run down, their L pins in a row along y = 10.25; a coil above;
        # a wire up from the fuses' middle pole L2 to the coil's A1)
        fu = self.place("Fuses 3-pole", (10.0, 10.0), 270.0, "FU1")
        cr = self.place("Relay coil", (10.25, 12.0), 0.0, "CR1")
        wid = self.wire([fu["L2"], cr["A1"]])
        self.assertEqual(self.through(), [])
        return fu, cr, wid

    def test_run_dragged_past_a_pin_legs_go_clear(self):
        fu, cr, wid = self.run_setup()
        # dragged left past L3: the plain drag's bottom leg runs along y = 10.25 through L3
        plain = W.segment_drag(self.s, self.s.entities[wid], 0, (8.0, 11.0))[wid]
        self.assertTrue(any(G.dist_to_segment(fu["L3"], a, b) < 1e-9
                            for a, b in zip(plain, plain[1:])))
        self.drag(wid, 2, (8.0, 11.0))
        w = self.s.entities[wid]
        self.assertNotEqual([tuple(q) for q in w.points], plain)
        self.assertEqual(self.through(), [])
        self.square(wid)
        self.assertEqual(tuple(w.points[0]), fu["L2"])
        self.assertEqual(tuple(w.points[-1]), cr["A1"])
        # (the run is where it was put)
        self.assertTrue(any(abs(a[0] - 8.0) < 1e-9 and abs(b[0] - 8.0) < 1e-9 and
                            G.dist(a, b) > 1e-6 for a, b in zip(w.points, w.points[1:])),
                        w.points)
        # (one Undo puts it back)
        self.p.undo()
        self.assertEqual([tuple(q) for q in self.s.entities[wid].points], [fu["L2"], cr["A1"]])

    def test_run_dragged_clear_keeps_the_plain_drag(self):
        fu, cr, wid = self.run_setup()
        # dragged a little right, short of L1 and A2: the plain drag
        plain = W.segment_drag(self.s, self.s.entities[wid], 0, (10.25, 11.0))[wid]
        self.drag(wid, 2, (10.25, 11.0))
        self.assertEqual([tuple(q) for q in self.s.entities[wid].points], plain)

    def test_run_dropped_across_a_pin_is_refused(self):
        fu, cr, wid = self.run_setup()
        # a second coil whose A1 the run's new place would lie across
        self.place("Relay coil", (7.25, 11.0), 0.0, "CR2")
        self.drag(wid, 2, (7.0, 11.5))
        self.assertEqual([tuple(q) for q in self.s.entities[wid].points], [fu["L2"], cr["A1"]])
        self.assertTrue(any("pin A1 of CR2" in m for m in self.said), self.said)
        self.assertEqual(self.through(), [])

    def test_run_carried_on_beside_a_terminal(self):
        # (the battery, seed 610, step 993: overload heaters wired to a row of terminals 1/16"
        # tall, each pole's wire in two pieces; the middle pole's upper piece dragged far
        # right. The lower piece carries the run on, its end holding the run below; the top
        # leg reaches terminal pin 1 only from its outer side, a grid step out: with the ways
        # tried no nearer than 1/4", none was clear, and the leg stayed through the next
        # terminal's pin 1)
        ol = self.place("Overload heaters 3-pole", (10.25, 10.0), 90.0, "OL1")
        tb = [self.place("Terminal", (x, 11.0), 90.0, "TB1") for x in (9.75, 10.25, 10.75)]
        for t, (n, q) in zip(tb, sorted((n, q) for n, q in ol.items() if n.startswith("T"))):
            self.wire([q, (q[0], 10.75)])
            wid = self.wire([(q[0], 10.75), t["1"]])
            if n == "T2":
                top = wid
        self.assertEqual(self.through(), [])
        self.drag(top, 2, (14.0, 10.8))
        self.assertEqual(self.through(), [])
        w = self.s.entities[top]
        self.assertEqual(tuple(w.points[-1]), tb[1]["1"])
        self.assertTrue(any(abs(a[0] - 14.0) < 1e-9 and abs(b[0] - 14.0) < 1e-9
                            for a, b in zip(w.points, w.points[1:])), w.points)
        self.square(top)

    def test_run_dragged_past_a_second_pin_of_one_name(self):
        # (the battery, seed 612, step 513: a wire from one drive's GND to another's, under
        # them; both drives have a second GND, the two at one point between the wire's ends.
        # Dragged right, the run's jog back to its end ran along their line through that
        # point: taken for the GND pins the wire was already on, as pins were known by their
        # symbol and name, it was left through both)
        d = M.BlockDef("Drive two grounds", "symbol",
                       [M.Polyline([(0.0, -0.75), (1.0, -0.75), (1.0, 0.75), (0.0, 0.75)],
                                   True)],
                       pins=[{"name": "L1", "pos": (0.0, 0.5)},
                             {"name": "GND", "pos": (0.0, -0.5)},
                             {"name": "T1", "pos": (1.0, 0.5)},
                             {"name": "GND", "pos": (1.0, -0.5)}],
                       prefix="VFD", tag_pos=(0.5, 0.9), role="device")
        with self.p.edit("drives") as ed:
            ed.block(d)
            for x, tag in ((54.0, "VFD1"), (53.0, "VFD2")):
                ed.add(self.s, M.Insert(d.name, (x, 77.0), defn=self.p.blocks[d.name],
                                        attrs={"TAG": tag}))
        wid = self.wire([(55.0, 76.5), (55.0, 76.25), (53.0, 76.25), (53.0, 76.5)])
        self.assertEqual(len([n for e in self.s.inserts() for n, q in e.pin_points()
                              if G.dist(q, (54.0, 76.5)) < 1e-9]), 2)
        self.assertEqual(self.through(), [])
        self.drag(wid, 4 + 2, (60.0, 76.4))
        self.assertEqual(self.through(), [])
        w = self.s.entities[wid]
        self.assertEqual((tuple(w.points[0]), tuple(w.points[-1])),
                         ((55.0, 76.5), (53.0, 76.5)))
        self.assertTrue(any(abs(a[0] - 60.0) < 1e-9 and abs(b[0] - 60.0) < 1e-9
                            for a, b in zip(w.points, w.points[1:])), w.points)
        self.square(wid)

    # ---- an end dragged ----------------------------------------------------------------------
    def end_setup(self):
        # (the fuses' T pins in a row along y = 9.75; a wire coming in from the right)
        fu = self.place("Fuses 3-pole", (10.0, 10.0), 270.0, "FU1")
        wid = self.wire([(12.0, 9.75), (11.0, 9.75)])
        return fu, wid

    def test_end_dragged_past_pins_goes_clear(self):
        fu, wid = self.end_setup()
        self.drag(wid, 1, (9.0, 9.75))
        w = self.s.entities[wid]
        self.assertEqual(self.through(), [])
        self.square(wid)
        self.assertEqual(tuple(w.points[-1]), (9.0, 9.75))      # (where it was dropped)
        self.assertEqual(tuple(w.points[0]), (12.0, 9.75))

    def test_end_dropped_on_a_pin_lands_on_it(self):
        fu, wid = self.end_setup()
        # on T1, nothing on the way: as dropped
        self.drag(wid, 1, fu["T1"])
        self.assertEqual([tuple(q) for q in self.s.entities[wid].points],
                         [(12.0, 9.75), fu["T1"]])
        self.p.undo()
        # on T3, past T1 and T2: it lands on T3, the way to it clear of the others
        self.drag(wid, 1, fu["T3"])
        w = self.s.entities[wid]
        self.assertEqual(tuple(w.points[-1]), fu["T3"])
        self.assertEqual(self.through(), [])
        self.square(wid)

    def test_several_ends_each_their_own_way(self):
        # (three wires coming in from the right, as a bus's, their ends picked with Shift and
        # dragged together to the far side of the fuses, turned to run across: through their
        # T and L pins, each)
        fu = self.place("Fuses 3-pole", (10.0, 10.0), 0.0, "FU1")
        ids = [self.wire([(13.0, y), (11.0, y)]) for y in (10.5, 10.0, 9.5)]
        self.drag(ids[0], 1, (7.0, 10.5), [(i, 1) for i in ids[1:]])
        self.assertEqual(self.through(), [])
        for wid, y in zip(ids, (10.5, 10.0, 9.5)):
            w = self.s.entities[wid]
            self.assertEqual(tuple(w.points[-1]), (7.0, y))
            self.assertEqual(tuple(w.points[0]), (13.0, y))
            self.square(wid)
            self.assertEqual(W._overlaps(self.s, w.points, wid), 0, w.points)


if __name__ == "__main__":
    unittest.main()
