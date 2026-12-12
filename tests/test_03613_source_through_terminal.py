"""A source arrow carrying a wire on past a terminal is no duplicate (the owner, Dec 11 2026,
their project: wire 2011 comes onto a sheet by a destination arrow, runs into TB902-6, and
leaves its other side by a source arrow named 2011; Check project said "Source arrow 2011 is
on 2 wires", and "even when I manually set the cross references for wire 2011, I can't get
the error to clear"). A terminal's two sides are one conductor; two sources typed alike on
wires of their own are still a duplicate."""
import unittest

from tests.util import APP, window

from kanzonascad import dupes
from kanzonascad import model as M
from kanzonascad.wirenums import ARROWS

SRC, DST = ARROWS


class SourceThroughTerminalTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library

        def block(name):
            d = lib.get("symbol", name)
            ed.block(d)
            return self.p.blocks[d.name]
        with self.p.edit("setup") as ed:
            src, dst, term = block(SRC), block(DST), block("Terminal")
            s = self.s
            # wire 2011 starts here: its source arrow
            w0 = ed.add(s, M.Wire([(2.0, 8.0), (2.0, 5.0)], num="2011", num_lock=True))
            ed.add(s, M.Insert(src.name, (0, 0), defn=src, attrs={"TAG": "2011"}))
            # elsewhere its destination, down into a terminal, out of it to a source arrow
            t = ed.add(s, M.Insert(term.name, (8.0, 5.0), defn=term,
                                   attrs={"TAG": "TB902", "TERM": "6"}))
        pins = sorted((q for _n, q in self.s.entities[t.id].pin_points()),
                      key=lambda q: (-q[1], q[0]))
        top, bottom = pins[0], pins[-1]
        with self.p.edit("wires") as ed:
            a = (top[0], top[1] + 3.0) if top[0] == bottom[0] else (top[0] - 3.0, top[1])
            b = (bottom[0], bottom[1] - 3.0) if top[0] == bottom[0] else \
                (bottom[0] + 3.0, bottom[1])
            ed.add(s, M.Wire([a, top], num="2011", num_lock=True))
            ed.add(s, M.Wire([bottom, b], num="2011", num_lock=True))
            # (the arrows moved onto the wires' free ends)
            first = [e for e in s.inserts() if e.block == SRC][0]
            ed.change(s, first.copy(pos=list(w0.points[-1])))
            ed.add(s, M.Insert(dst.name, a, defn=dst, attrs={"TAG": "2011"}))
            self.past = ed.add(s, M.Insert(src.name, b, defn=src, attrs={"TAG": "2011"}))
        self.term = t

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def on_wire(self, e):
        q = e.pin_points()[0][1]
        return [w for w in self.s.wires() if w.touches(q, 1e-6)]

    def test_past_a_terminal_it_carries_the_wire_on(self):
        for e in self.s.inserts():
            if e.block in ARROWS:
                self.assertTrue(self.on_wire(e), "arrow %s not on a wire" % e.block)
        self.assertEqual(dupes.sources(self.p), {})

    def test_without_the_terminal_it_is_a_duplicate(self):
        with self.p.edit("no terminal") as ed:
            ed.remove(self.s, self.term.id)
        self.assertEqual(sorted(dupes.sources(self.p)), ["2011"])


if __name__ == "__main__":
    unittest.main()
