"""A copy whose symbol cuts one of the copy's own wires (a symbol copied onto a wire is cut
into it) keeps the pieces as the copy's: a piece is never taken for a wire that was there,
so the copy isn't refused as lying along one (the sweep, 0.36.10, seed 9810, step 2415: a
UDT pasted in place, its terminal X1 cut its own run, and the paste was refused, "wire ii04a
would lie on top of wire ii04", on a sheet with no wires)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class CopyCutsOwnWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        with self.p.edit("drawn") as ed:
            d = M.ensure_block(ed, self.p, lib.get("symbol", "Terminal"))
            t = ed.add(self.s, M.Insert(d.name, (3.0, 5.0), defn=d, attrs={"TAG": "X1"}))
            pins = sorted(q for _n, q in t.pin_points())
            # (as the UDT was drawn: a run under the terminal from its right through both its
            # pins, and the terminal's own wire from its left pin, along the run's end)
            self.run = ed.add(self.s, M.Wire([(pins[-1][0] + 1.0, 5.0), (pins[0][0] - 0.1, 5.0)]))
            self.lead = ed.add(self.s, M.Wire([pins[0], (pins[0][0] - 2.0, 5.0)]))
            self.t = t
        self.said = []
        self.v.message = lambda text: self.said.append(text)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_copied_with_its_own_wire_cut(self):
        self.v.set_selection({self.t.id, self.run.id, self.lead.id})
        self.v.run(C.CopyCmd)
        wires = len(self.s.wires())
        type_in(self.v, "3,5", "3,1")                  # (well clear of everything)
        self.assertFalse(any("would lie on top of" in t for t in self.said), self.said)
        self.assertGreater(len(self.s.wires()), wires)
        self.assertTrue(any("Wire cut to fit" in t for t in self.said), self.said)

    def test_pasted_with_its_own_wire_cut(self):
        self.v.set_selection({self.t.id, self.run.id, self.lead.id})
        self.win.copy_clip()
        self.win.paste()
        base = self.v.cmd.base_pt
        wires = len(self.s.wires())
        type_in(self.v, "%r,%r" % (base[0], base[1] - 4.0))
        self.assertFalse(any("would lie on top of" in t for t in self.said), self.said)
        self.assertGreater(len(self.s.wires()), wires)


if __name__ == "__main__":
    unittest.main()
