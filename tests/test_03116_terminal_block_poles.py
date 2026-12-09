"""A terminal block of several poles and its footprints (the owner, Dec 2 2026: TB201, one
"Terminal 3 phase w PE" symbol, and four footprints numbered 1 to 4 on the panel; they were
"no footprint" in the wiring list and carried no wire labels). Each pole has a terminal number
of its own (1, 2, 3, 4 in the block's pin order to start; typed in the Properties panel,
"5, 6, 7, 8") and is matched to the footprint of the same number linked to the block or
carrying its tag: "will it pigeon hole anyone that uses four TBs in a row?" No: numbers, not
places, and two-pin terminals as before."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import panelwiring as PW
from kanzonascad import reports


class TerminalBlockPolesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        pins = [("1", (-0.5, 0.0)), ("2", (0.5, 0.0)), ("3", (-0.5, -0.5)), ("4", (0.5, -0.5)),
                ("5", (-0.5, -1.0)), ("6", (0.5, -1.0)), ("PE1", (-0.5, -1.5)),
                ("PE2", (0.5, -1.5))]
        self.d = M.BlockDef("Terminal 3 phase w PE", "symbol",
                            [M.Polyline([(-0.3, 0.2), (0.3, 0.2), (0.3, -1.7), (-0.3, -1.7)],
                                        True)],
                            pins=[{"name": n, "pos": q} for n, q in pins],
                            attr_texts=[{"attr": "TERM", "pos": (0.0, 0.4), "height": 0.07}])
        self.fp = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        self.panel = self.p.make_sheet("Panel", "panel")
        with self.p.edit("setup") as ed:
            ed.add_sheet(self.panel)
            ed.block(self.d)
            ed.block(self.fp)
            self.tb = ed.add(self.s, M.Insert(self.d.name, (10.0, 5.0), 0.0, 1.0, False,
                                              {"TAG": "TB201"}, self.p.blocks[self.d.name],
                                              0.1))
            # a wire on each pin, out to the left and right
            for name, q in self.tb.pin_points():
                dx = -1.0 if q[0] < 10.0 else 1.0
                ed.add(self.s, M.Wire([q, (q[0] + dx, q[1])]))
            self.fps = [ed.add(self.panel, M.Insert(self.fp.name, (2.0 + i, 5.0), 0.0, 1.0,
                                                    False, {"TAG": "TB201", "TERM": str(i + 1)},
                                                    self.p.blocks[self.fp.name], 0.1))
                        for i in range(4)]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wiring(self):
        return [r for r in PW.rows(self.p) if r[0].startswith("TB201")]

    def test_each_pole_its_number_and_footprint(self):
        self.assertEqual([r[1] for r in reports.terminal_rows(self.p)],
                         ["1 (1-2)", "2 (3-4)", "3 (5-6)", "4 (PE1-PE2)"])
        rows = self.wiring()
        self.assertEqual([r[0] for r in rows],
                         ["TB201-1", "TB201-1", "TB201-2", "TB201-2", "TB201-3", "TB201-3",
                          "TB201-4", "TB201-4"])
        self.assertNotIn(PW.NO_FOOTPRINT, [r[-1] for r in rows])
        w = PW.wiring(self.p)
        for f in self.fps:
            u = w.fp_unit[(self.panel.id, f.id)]
            self.assertEqual(u.name, "TB201-%s" % f.attrs["TERM"])

    def test_a_second_block_of_the_tag_on_an_earlier_sheet(self):
        # (the sweep, 0.36, seed 8812: footprints carrying only the tag and a number found the
        # pole on the first block of that tag in sheet order; a second block, poles 9 to 12,
        # on an earlier sheet took their labels away)
        first = self.p.make_sheet("Before")
        with self.p.edit("another") as ed:
            ed.add_sheet(first, 0)
            tb2 = ed.add(first, M.Insert(self.d.name, (10.0, 5.0), 0.0, 1.0, False,
                                         {"TAG": "TB201"}, self.p.blocks[self.d.name], 0.1))
            ed.change(first, tb2.copy(attrs=dict(
                tb2.attrs, TERMS=reports.parse_pole_numbers(tb2, "9, 10, 11, 12"))))
        self.assertIs(self.p.sheets[0], first)
        w = PW.wiring(self.p)
        for f in self.fps:
            u = w.fp_unit[(self.panel.id, f.id)]
            self.assertEqual(u.name, "TB201-%s" % f.attrs["TERM"])
        self.assertNotIn(PW.NO_FOOTPRINT, [r[-1] for r in self.wiring()
                                           if r[0] in ("TB201-1", "TB201-2", "TB201-3",
                                                       "TB201-4")])

    def test_numbers_typed_for_the_poles(self):
        with self.assertRaises(ValueError):
            reports.parse_pole_numbers(self.tb, "5, 6, 7")
        with self.assertRaises(ValueError):
            reports.parse_pole_numbers(self.tb, "5, 5, 7, 8")
        with self.p.edit("numbers") as ed:
            cur = self.s.entities[self.tb.id]
            ed.change(self.s, cur.copy(attrs=dict(
                cur.attrs, TERMS=reports.parse_pole_numbers(cur, "5, 6, 7, 8"))))
        self.assertEqual([r[1] for r in reports.terminal_rows(self.p)],
                         ["5 (1-2)", "6 (3-4)", "7 (5-6)", "8 (PE1-PE2)"])
        # footprints 1 to 4 now match nothing; numbered 5 to 8, they do
        self.assertEqual({r[-1] for r in self.wiring()}, {PW.NO_FOOTPRINT})
        with self.p.edit("renumber footprints") as ed:
            for i, f in enumerate(self.fps):
                cur = self.panel.entities[f.id]
                ed.change(self.panel, cur.copy(attrs=dict(cur.attrs, TERM=str(i + 5))))
        self.assertNotIn(PW.NO_FOOTPRINT, [r[-1] for r in self.wiring()])

    def test_four_terminals_in_a_row_as_before(self):
        # (four two-pin Terminal symbols on a strip: each its own number, its own unit)
        term = self.win.library.get("symbol", "Terminal")
        with self.p.edit("terminals") as ed:
            ed.block(term)
            for i in range(4):
                ed.add(self.s, M.Insert(term.name, (20.0, 5.0 - i), 0.0, 1.0, False,
                                        {"TAG": "TB9", "TERM": str(i + 1)},
                                        self.p.blocks[term.name], 0.1))
        self.assertEqual([r[1] for r in reports.terminal_rows(self.p) if r[0] == "TB9"],
                         ["1", "2", "3", "4"])
        self.assertEqual(PW.block_poles(next(e for e in self.s.inserts()
                                             if e.attrs.get("TAG") == "TB9")), [])


if __name__ == "__main__":
    unittest.main()
