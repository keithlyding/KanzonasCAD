"""The owner's 24 VDC distribution (Nov 30 2026): a strip's terminals at the tees of a rail
with drops, and the strip's terminal block footprints on a DIN rail, each tagged only TB901.
A. a terminal inserted on or near a junction goes with its middle on it, in the dot's place,
   nothing cut (InsertCmd._tee_fit; the owner, Dec 1 2026, replacing 0.31.1's pin on the tee);
B. Number terminal footprints numbers footprints along their rail (fpnumber.py, TERMNUM);
C. a terminal footprint whose block has no pins is said once per block (pinless_note);
D. a terminal's Tag typed as TB901-1 is strip TB901, terminal 1 (strips.typed_terminal)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import fpnumber
from kanzonascad import model as M
from kanzonascad import panelwiring as PW
from kanzonascad import railsnap
from kanzonascad import reports
from kanzonascad import strips
from kanzonascad import tags
from kanzonascad import wires

TB = "Terminal block 2.5 mm2 (#12 AWG)"


class Base(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)
        PW._PINLESS_SAID.clear()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)


class TeeTest(Base):
    """A: a terminal dropped on or near a junction (a tee, or a + joined with a dot) goes with
    its middle exactly on it, in place of the dot, turned along the run, no wire cut (the
    owner, Dec 1 2026; it replaced 0.31.1's pin on the tee, the drop cut beside it)."""

    def setUp(self):
        super().setUp()
        self.s = self.v.sheet()
        self.term = self.win.library.get("symbol", "Terminal")

    def wires(self, *runs):
        with self.p.edit("wires") as ed:
            for r in runs:
                ed.add(self.s, M.Wire(r))

    def insert(self, at=(5.0, 5.0), keys=(), attrs=None):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.term, dict(attrs or {"TAG": "TB901"}))
        for k in keys:
            type_in(self.v, k)
        type_in(self.v, "%r,%r" % at)
        self.assertIsNone(self.v.cmd)
        got = [e for i, e in self.s.entities.items() if i not in before
               and isinstance(e, M.Insert)]
        self.assertEqual(len(got), 1)
        return got[0]

    def ends(self):
        return sorted(tuple(sorted((tuple(w.points[0]), tuple(w.points[-1]))))
                      for w in self.s.wires())

    def middle(self, t):
        (_a, p), (_b, q) = t.pin_points()
        return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)

    def test_tee_through_run_nothing_cut_dot_replaced(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)])
        self.assertEqual(wires.junctions(self.s), [(5.0, 5.0)])
        before = self.ends()
        t = self.insert()
        self.assertEqual(self.middle(t), (5.0, 5.0))
        self.assertAlmostEqual(t.angle % 180.0, 0.0)            # (along the run)
        self.assertEqual(self.ends(), before)                   # (no wire cut)
        self.assertEqual(wires.junctions(self.s), [])           # (the circle, not the dot)
        self.assertEqual(wires.on_junction(self.s, t), (5.0, 5.0))
        self.assertTrue(any("in place of its dot" in m for m in self.msgs))
        self.p.undo()
        self.assertEqual(wires.junctions(self.s), [(5.0, 5.0)])

    def test_tee_of_three_wire_ends(self):
        self.wires([(2.0, 5.0), (5.0, 5.0)], [(5.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 8.0)])
        before = self.ends()
        t = self.insert()
        self.assertEqual(self.middle(t), (5.0, 5.0))
        self.assertEqual(self.ends(), before)
        run, branch = wires.run_and_branch(self.s, (5.0, 5.0))
        self.assertEqual(sorted(tuple(w.points[-1]) for w in branch), [(5.0, 8.0)])
        self.assertEqual(len(run), 2)

    def test_branch_keeps_its_tap_number(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)])
        nums = sorted(w.num for w in self.s.wires())
        self.assertTrue(any("-" in n for n in nums), nums)      # (a tap: 101-1)
        self.insert()
        self.assertEqual(sorted(w.num for w in self.s.wires()), nums)

    def test_preview_shows_it_on_the_junction(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)])
        self.v.run(C.InsertCmd, self.term, {"TAG": "TB901"})
        ghost = self.v.cmd.preview((5.02, 5.01))[0]
        self.assertEqual(self.middle(ghost), (5.0, 5.0))
        self.v.cancel()

    def test_plus_junction_run_is_the_lower_number(self):
        self.wires([(2.0, 5.0), (5.0, 5.0)], [(5.0, 5.0), (8.0, 5.0)],
                   [(5.0, 5.0), (5.0, 8.0)], [(5.0, 2.0), (5.0, 5.0)])
        before = self.ends()
        t = self.insert()
        self.assertEqual(self.middle(t), (5.0, 5.0))
        self.assertEqual(self.ends(), before)
        run, branch = wires.run_and_branch(self.s, (5.0, 5.0))
        self.assertEqual((len(run), len(branch)), (2, 2))
        # (the wire numbered first is on the run: the tapped wire, not a tap off it)
        first = min(self.s.wires(), key=lambda w: (len(w.num or ""), w.num or ""))
        self.assertIn(first, run)
        # (the terminal along the run)
        (_a, p), (_b, q) = t.pin_points()
        self.assertTrue(all(any(w.touches(x, 1e-6) for w in run) for x in (p, q)))

    def test_along_a_plain_wire_and_a_bare_crossing_stay_as_dropped(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)])
        self.assertAlmostEqual(self.insert().angle, 0.0)
        self.assertEqual(len(self.ends()), 2)                   # (cut in line, as before)
        with self.p.edit("clear") as ed:
            for e in list(self.s.entities.values()):
                ed.remove(self.s, e.id)
        # (two wires crossing with no end there aren't joined: no junction)
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 2.0), (5.0, 8.0)])
        t = self.insert()
        self.assertAlmostEqual(t.angle, 0.0)
        self.assertIsNone(wires.on_junction(self.s, t))

    def test_typed_turn_kept_on_the_junction(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)])
        t = self.insert(keys=("R",))
        self.assertAlmostEqual(t.angle, 90.0)
        self.assertEqual(self.middle(t), (5.0, 5.0))
        self.assertEqual(len(self.ends()), 2)

    def test_owner_page_9_vertical_rail(self):
        # (the owner's page 9: a vertical 24 VDC rail at x=3.21374, drops going right)
        x = 3.21374
        self.wires([(x, 9.0), (x, 3.0)], [(x, 6.0), (x + 2.0, 6.0)])
        before = self.ends()
        t = self.insert(at=(x, 6.0))
        m = self.middle(t)
        self.assertAlmostEqual(m[0], x, 9)
        self.assertAlmostEqual(m[1], 6.0, 9)
        self.assertAlmostEqual(t.angle % 180.0, 90.0)
        self.assertEqual(self.ends(), before)
        self.assertEqual(wires.junctions(self.s), [])

    def test_picked_near_the_tee(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)])
        t = self.insert(at=(5.03, 5.01))
        self.assertEqual(self.middle(t), (5.0, 5.0))

    def test_copied_onto_another_junction_cuts_nothing(self):
        self.wires([(2.0, 5.0), (8.0, 5.0)], [(5.0, 5.0), (5.0, 2.0)],
                   [(7.0, 5.0), (7.0, 2.0)])
        t = self.insert()
        before = self.ends()
        self.v.set_selection({t.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "5,5", "7,5")
        self.v.cancel()
        self.assertEqual(self.ends(), before)
        self.assertEqual(wires.junctions(self.s), [])

    def test_sides_jumper_and_count(self):
        # (the owner's page 11: a bus feeding S1 of drives through a jumpered strip)
        self.wires([(1.0, 5.0), (9.0, 5.0)], [(3.0, 5.0), (3.0, 2.0)], [(5.0, 5.0), (5.0, 2.0)],
                   [(7.0, 5.0), (7.0, 2.0)])
        lt = self.win.library.get("symbol", "Pilot light")
        self.v.run(C.InsertCmd, lt, {"TAG": "LT1"})
        type_in(self.v, "3,2")
        self.insert((3.0, 5.0), attrs={"TAG": "TB901", "TERM": "1"})
        self.insert((5.0, 5.0), attrs={"TAG": "TB901", "TERM": "2"})
        rows = {r[1]: r for r in strips.plan_rows(self.p)}
        run = sorted({w.num for w in self.s.wires() if w.points[0] == (1.0, 5.0)})
        self.assertEqual(rows["1"][2], run[0])                  # (run in)
        self.assertNotIn("-", rows["1"][2])
        self.assertIn("-", rows["1"][4])                        # (branch out: a tap number)
        self.assertEqual(rows["1"][5], "LT1:1")                 # (where the branch goes only)
        self.assertEqual(rows["2"][5], "")
        self.assertEqual(rows["1"][6], "J1: 1, 2")
        self.assertEqual(rows["2"][6], "J1: 1, 2")
        got, totals = reports.terminal_count_rows(self.p)
        self.assertEqual([r[2:4] for r in got], [["2", "1"]])   # (placed: 2, one jumper)
        self.assertEqual(totals, (2, 1))


class NumberBase(Base):
    def setUp(self):
        super().setUp()
        lib = self.win.library
        self.tb = lib.get("footprint", TB)
        with self.p.edit("panel") as ed:
            self.s = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
            ed.block(self.tb)
        self.v.show_sheet(self.s.id)

    def rail(self, a, b):
        with self.p.edit("rail") as ed:
            return ed.add(self.s, M.Rail(a, b, "35", 35 * M.MM_IN))

    def fp(self, at, angle=0.0, tag="TB901", defn=None, **attrs):
        """A footprint whose rail point is at `at`."""
        d = self.p.blocks[(defn or self.tb).name]
        e = M.Insert(d.name, (0.0, 0.0), angle, 1.0, False, dict(attrs, TAG=tag), d)
        q = railsnap.rail_point(e)
        e = e.copy(pos=(at[0] - q[0], at[1] - q[1]))
        with self.p.edit("fp") as ed:
            return ed.add(self.s, e)

    def number(self, ents, *answers):
        self.v.set_selection({e.id for e in ents})
        self.v.run(C.NumberFootprintsCmd)
        for a in answers:
            type_in(self.v, a)
        self.assertIsNone(self.v.cmd)

    def nums(self, ents):
        return [self.s.entities[e.id].attrs.get("TERM") for e in ents]


class NumberTest(NumberBase):
    def test_left_to_right_on_a_rail_drawn_right_to_left(self):
        self.rail((20.0, 5.0), (2.0, 5.0))
        xs = [9.0, 3.0, 7.0, 5.0, 11.0]
        fps = [self.fp((x, 5.0)) for x in xs]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["4", "1", "3", "2", "5"])
        self.assertTrue(any("5 footprints numbered TB901-1 to TB901-5 along the rail" in m
                            for m in self.msgs), self.msgs)

    def test_top_to_bottom_on_a_vertical_rail(self):
        self.rail((5.0, 2.0), (5.0, 20.0))
        ys = [4.0, 12.0, 8.0]
        fps = [self.fp((5.0, y), angle=90.0) for y in ys]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["3", "1", "2"])

    def test_rotated_footprints_by_their_rail_points(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0), angle=a) for x, a in ((8.0, 180.0), (4.0, 90.0),
                                                      (6.0, 270.0))]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["3", "1", "2"])

    def test_two_rails_top_one_first_then_off_rail(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        self.rail((2.0, 9.0), (20.0, 9.0))
        low = [self.fp((x, 5.0)) for x in (6.0, 4.0)]
        high = [self.fp((x, 9.0)) for x in (6.0, 4.0)]
        off = self.fp((3.0, 15.0))
        self.number(low + high + [off], "")
        self.assertEqual(self.nums(high), ["2", "1"])
        self.assertEqual(self.nums(low), ["4", "3"])
        self.assertEqual(self.nums([off]), ["5"])

    def test_lowest_free_and_taken_numbers_passed_over(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        others = [self.fp((x, 12.0), TERM=n) for x, n in ((3.0, "1"), (5.0, "3"))]
        fps = [self.fp((x, 5.0)) for x in (3.0, 4.0, 5.0)]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["2", "4", "5"])
        self.assertEqual(self.nums(others), ["1", "3"])

    def test_typed_start(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0)) for x in (3.0, 4.0)]
        self.number(fps, "10")
        self.assertEqual(self.nums(fps), ["10", "11"])

    def test_already_numbered_renumber(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((3.0, 5.0), TERM="7"), self.fp((4.0, 5.0)), self.fp((5.0, 5.0))]
        self.number(fps, "R", "")
        self.assertEqual(self.nums(fps), ["1", "2", "3"])

    def test_already_numbered_skip(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((3.0, 5.0), TERM="1"), self.fp((4.0, 5.0)), self.fp((5.0, 5.0))]
        self.number(fps, "S", "")
        self.assertEqual(self.nums(fps), ["1", "2", "3"])
        fps2 = [self.fp((6.0, 5.0), TERM="9"), self.fp((7.0, 5.0))]
        self.number(fps2, "", "")                  # (Enter: Skip)
        self.assertEqual(self.nums(fps2), ["9", "4"])

    def test_one_undo_step(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0)) for x in (3.0, 4.0, 5.0)]
        n = len(self.p.undo_stack)
        self.number(fps, "")
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual(self.nums(fps), [None, None, None])

    def test_strip_tag_asked_with_none(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0), tag="") for x in (4.0, 3.0)]
        self.number(fps, "tb7", "")
        self.assertEqual(self.nums(fps), ["2", "1"])
        self.assertEqual({self.s.entities[e.id].attrs["TAG"] for e in fps}, {"TB7"})

    def test_two_strips_refused(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((3.0, 5.0)), self.fp((4.0, 5.0), tag="TB902")]
        self.number(fps)
        self.assertEqual(self.nums(fps), [None, None])
        self.assertTrue(any("2 strips (TB901, TB902)" in m for m in self.msgs))

    def test_linked_to_schematic_terminals(self):
        lib = self.win.library
        strip, term = lib.get("symbol", "Terminal strip"), lib.get("symbol", "Terminal")
        sch = self.p.sheets[0]
        with self.p.edit("schematic") as ed:
            ed.block(strip)
            ed.block(term)
            dev = ed.add(sch, M.Insert(strip.name, (2.0, 8.0), defn=self.p.blocks[strip.name],
                                       attrs=tags.new_attrs(self.p, sch, strip,
                                                            {"TAG": "TB901"})))
            for i in (1, 2):
                ed.add(sch, M.Insert(term.name, (2.0 + i, 5.0), defn=self.p.blocks[term.name],
                                     attrs={"TAG": "TB901", "PARENT": dev.attrs["DEV"],
                                            "TERM": str(i)}))
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0)) for x in (5.0, 3.0, 4.0)]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["3", "1", "2"])
        for e in fps:
            self.assertEqual(self.s.entities[e.id].attrs["PARENT"], dev.attrs["DEV"])
        w = PW.wiring(self.p)
        for e in fps[1:]:
            u = w.fp_unit.get((self.s.id, e.id))
            self.assertIsNotNone(u)
            self.assertTrue(u.symbols)
        self.assertTrue(any("2 linked to schematic terminals, 1 without one yet (TB901 3)"
                            in m for m in self.msgs), self.msgs)

    def test_footprints_tagged_as_terminals_are_the_strips(self):
        # (the owner typed TB901-24... as footprints' tags before 0.31.1: one strip, TB901)
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0), tag="TB901-%d" % n) for x, n in ((4.0, 9), (3.0, 2))]
        self.number(fps, "")
        self.assertEqual(self.nums(fps), ["2", "1"])
        self.assertEqual({self.s.entities[e.id].attrs["TAG"] for e in fps}, {"TB901"})

    def test_stacked_footprints_said(self):
        self.rail((2.0, 5.0), (20.0, 5.0))
        fps = [self.fp((x, 5.0)) for x in (3.0, 4.0, 4.0)]
        self.number(fps, "")
        self.assertEqual(sorted(self.nums(fps)), ["1", "2", "3"])
        self.assertTrue(any("on top of each other" in m for m in self.msgs))


class PinlessTest(NumberBase):
    """C: a terminal footprint whose block has no pins, made a strip's terminal: said once per
    block this session, with how to fix it."""

    def setUp(self):
        super().setUp()
        d = M.BlockDef.from_dict(dict(self.tb.to_dict(), name="Terminal block bare", pins=[]))
        self.assertFalse(d.pins)
        with self.p.edit("bare") as ed:
            ed.block(d)
        self.bare = self.p.blocks[d.name]
        self.rail((2.0, 5.0), (20.0, 5.0))

    def said(self):
        return [m for m in self.msgs if "has no pins" in m]

    def test_numbering_says_it_once_per_block(self):
        fps = [self.fp((x, 5.0), defn=self.bare) for x in (3.0, 4.0)]
        self.number(fps, "")
        self.assertEqual(len(self.said()), 1)
        self.assertIn("Terminal block bare", self.said()[0])
        self.assertIn("Edit block...", self.said()[0])
        self.assertIn("named 1 and 2", self.said()[0])
        more = [self.fp((x, 5.0), defn=self.bare) for x in (5.0, 6.0)]
        self.number(more, "")
        self.assertEqual(len(self.said()), 1)
        # (a block with pins: nothing said)
        ok = [self.fp((7.0, 5.0))]
        self.number(ok, "")
        self.assertEqual(len(self.said()), 1)

    def test_insert_and_attributes_window_say_it(self):
        self.v.run(C.InsertCmd, self.bare, {"TAG": "TB901", "TERM": "4"})
        type_in(self.v, "8,5")
        self.assertEqual(len(self.said()), 1)
        said = []
        self.win._say = lambda m, ms=0: said.append(m)
        PW._PINLESS_SAID.clear()
        e = self.fp((9.0, 5.0), defn=self.bare)
        self.win.say_pinless_terminal(e, dict(e.attrs, TERM="5"))
        self.assertEqual(len([m for m in said if "has no pins" in m]), 1)
        self.win.say_pinless_terminal(e, dict(e.attrs, TERM="6"))
        self.assertEqual(len([m for m in said if "has no pins" in m]), 1)


class TerminalsBase(NumberBase):
    def setUp(self):
        super().setUp()
        lib = self.win.library
        self.term = lib.get("symbol", "Terminal")
        self.sch = self.p.sheets[0]
        with self.p.edit("blocks") as ed:
            ed.block(self.term)

    def schematic_terminal(self, **attrs):
        with self.p.edit("t") as ed:
            return ed.add(self.sch, M.Insert(self.term.name, (3.0, 3.0),
                                             defn=self.p.blocks[self.term.name],
                                             attrs=dict({"TAG": "TB?"}, **attrs)))

    def typed(self, sheet, e, tag):
        changes = self.win.attribute_changes(self.p, sheet, e, dict(e.attrs, TAG=tag), {})
        with self.p.edit("Attributes") as ed:
            for sh, c in changes:
                ed.change(sh, c)
        return sheet.entities[e.id]


class TypedStripTagTest(TerminalsBase):
    """D: a terminal's (or terminal footprint's) Tag typed as its strip's tag and number,
    TB901-1, is strip TB901, terminal 1 (the owner typed TB901-1 as each terminal's tag and
    got eight strips of one terminal each)."""

    def test_attributes_window_schematic_terminal(self):
        from kanzonascad import strips
        t = self.typed(self.sch, self.schematic_terminal(), "TB901-1")
        self.assertEqual((t.attrs["TAG"], t.attrs["TERM"]), ("TB901", "1"))
        got = [st for st in strips.find(self.p) if st.tag == "TB901"]
        self.assertEqual(len(got), 1)
        self.assertEqual([r.num for r in got[0].rows], ["1"])
        self.assertFalse([st for st in strips.find(self.p) if st.tag.startswith("TB901-")])

    def test_linked_to_the_strip_symbol_when_there_is_one(self):
        strip = self.win.library.get("symbol", "Terminal strip")
        with self.p.edit("strip") as ed:
            ed.block(strip)
            dev = ed.add(self.sch, M.Insert(strip.name, (1.0, 8.0),
                                            defn=self.p.blocks[strip.name],
                                            attrs=tags.new_attrs(self.p, self.sch, strip,
                                                                 {"TAG": "TB901"})))
        t = self.typed(self.sch, self.schematic_terminal(), "tb901-3")
        self.assertEqual((t.attrs["TAG"], t.attrs["TERM"], t.attrs["PARENT"]),
                         ("TB901", "3", dev.attrs["DEV"]))
        f = self.typed(self.s, self.fp((3.0, 5.0), tag=""), "TB901-3")
        self.assertEqual((f.attrs["TAG"], f.attrs["TERM"], f.attrs["PARENT"]),
                         ("TB901", "3", dev.attrs["DEV"]))
        u = PW.wiring(self.p).fp_unit.get((self.s.id, f.id))
        self.assertTrue(u is not None and u.symbols)

    def test_footprint_and_properties_panel(self):
        from kanzonascad import props_panel
        f = self.typed(self.s, self.fp((3.0, 5.0), tag=""), "TB901-24")
        self.assertEqual((f.attrs["TAG"], f.attrs["TERM"]), ("TB901", "24"))
        g = self.fp((4.0, 5.0), tag="")
        put = props_panel._attr_put(self.win, self.p, "TAG")
        with self.p.edit("Properties") as ed:
            put(ed, self.s, g, "TB901-25")
        g = self.s.entities[g.id]
        self.assertEqual((g.attrs["TAG"], g.attrs["TERM"]), ("TB901", "25"))

    def test_not_a_number_or_not_a_terminal_kept_as_typed(self):
        t = self.typed(self.sch, self.schematic_terminal(), "TB901-A")
        self.assertEqual(t.attrs["TAG"], "TB901-A")
        self.assertNotIn("TERM", {k: x for k, x in t.attrs.items() if x})
        light = self.win.library.get("symbol", "Pilot light")
        with self.p.edit("light") as ed:
            ed.block(light)
            lt = ed.add(self.sch, M.Insert(light.name, (6.0, 3.0), defn=self.p.blocks[
                light.name], attrs=tags.new_attrs(self.p, self.sch, light, {})))
        lt = self.typed(self.sch, lt, "LT9-1")
        self.assertEqual(lt.attrs["TAG"], "LT9-1")

    def test_insert_tag_prompt(self):
        # (a terminal asks which strip when the drawing has a device; TB901-2 typed)
        strip = self.win.library.get("symbol", "Pilot light")
        with self.p.edit("dev") as ed:
            ed.block(strip)
            ed.add(self.sch, M.Insert(strip.name, (1.0, 8.0), defn=self.p.blocks[strip.name],
                                      attrs=tags.new_attrs(self.p, self.sch, strip, {})))
        self.v.show_sheet(self.sch.id)
        before = set(self.sch.entities)
        self.v.run(C.InsertCmd, self.term, {})
        type_in(self.v, "9,9")
        self.assertIsNotNone(self.v.cmd.pending)
        type_in(self.v, "TB901-2")
        new = [e for i, e in self.sch.entities.items() if i not in before]
        self.assertEqual(len(new), 1)
        self.assertEqual((new[0].attrs["TAG"], new[0].attrs["TERM"]), ("TB901", "2"))
        # (a terminal block's footprint with no strip symbol: TB901-5 is TB901, 5)
        self.v.show_sheet(self.s.id)
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.tb, {})
        type_in(self.v, "12,12")
        self.assertIsNotNone(self.v.cmd)
        type_in(self.v, "TB901-5")
        new = [e for i, e in self.s.entities.items() if i not in before]
        self.assertEqual((new[0].attrs["TAG"], new[0].attrs["TERM"]), ("TB901", "5"))


class ConvertDashedTest(TerminalsBase):
    """Update numbers offers to read terminals and footprints tagged TB901-1 (typed so before
    0.31.1) as strip TB901, terminal 1 (the owner: "YES, Update numbers should offer to
    convert")."""

    def setUp(self):
        super().setUp()
        self.asked = []
        self.answer = True

        def ask(found):
            self.asked.append(len(found))
            return self.answer
        self.win.ask_convert_dashed = ask
        self.win.ask_update_numbers = lambda p, s: {
            "tags": True, "wires": False, "xrefs": False, "renumber": False,
            "sheets": list(p.sheets)}
        # (as the owner's page 9 and page 1: tags with the number in them, no TERM)
        self.terms = [self.schematic_terminal(TAG="TB901-%d" % n) for n in (1, 2)]
        self.rail((2.0, 5.0), (20.0, 5.0))
        self.fps = [self.fp((x, 5.0), tag="TB901-%d" % n) for x, n in ((3.0, 1), (4.0, 2),
                                                                     (5.0, 3))]

    def tearDown(self):
        for k in ("ask_convert_dashed", "ask_update_numbers"):
            self.win.__dict__.pop(k, None)
        super().tearDown()

    def now(self, sheet, e):
        x = sheet.entities[e.id]
        return x.attrs.get("TAG"), x.attrs.get("TERM")

    def test_yes_converts_and_links_in_one_step(self):
        from kanzonascad import strips
        n = len(self.p.undo_stack)
        self.win.update_numbers()
        self.assertEqual(self.asked, [5])
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual([self.now(self.sch, t) for t in self.terms],
                         [("TB901", "1"), ("TB901", "2")])
        self.assertEqual([self.now(self.s, f) for f in self.fps],
                         [("TB901", "1"), ("TB901", "2"), ("TB901", "3")])
        got = [st for st in strips.find(self.p) if st.tag.startswith("TB901")]
        self.assertEqual([(st.tag, [r.num for r in st.rows]) for st in got],
                         [("TB901", ["1", "2"])])
        w = PW.wiring(self.p)
        linked = [bool(w.fp_unit.get((self.s.id, f.id)) and
                       w.fp_unit[(self.s.id, f.id)].symbols) for f in self.fps]
        self.assertEqual(linked, [True, True, False])
        self.p.undo()
        self.assertEqual([self.now(self.s, f) for f in self.fps],
                         [("TB901-1", None), ("TB901-2", None), ("TB901-3", None)])
        self.assertEqual(self.now(self.sch, self.terms[0]), ("TB901-1", None))

    def test_no_leaves_them(self):
        self.answer = False
        self.win.update_numbers()
        self.assertEqual(self.asked, [5])
        self.assertEqual([self.now(self.s, f)[0] for f in self.fps],
                         ["TB901-1", "TB901-2", "TB901-3"])
        self.assertEqual(self.now(self.sch, self.terms[1]), ("TB901-2", None))

    def test_a_number_on_the_strip_already_is_left_and_said(self):
        said = []
        self.win._say = lambda m, ms=0: said.append(m)
        self.schematic_terminal(TAG="TB901", TERM="2")
        self.fp((9.0, 5.0), tag="TB901", TERM="3")
        self.win.update_numbers()
        self.assertEqual([self.now(self.sch, t) for t in self.terms],
                         [("TB901", "1"), ("TB901-2", None)])
        self.assertEqual([self.now(self.s, f) for f in self.fps],
                         [("TB901", "1"), ("TB901", "2"), ("TB901-3", None)])
        msg = [m for m in said if "Left as tagged" in m]
        self.assertEqual(len(msg), 1)
        self.assertIn("TB901-2 (sheet 1)", msg[0])
        self.assertIn("TB901-3 (sheet 2)", msg[0])

    def test_not_asked_when_there_are_none(self):
        with self.p.edit("tidy") as ed:
            for sh, e in [(self.sch, t) for t in self.terms] + [(self.s, f) for f in self.fps]:
                ed.remove(sh, e.id)
        self.win.update_numbers()
        self.assertEqual(self.asked, [])


class OrderTest(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(fpnumber.ranges(["1", "2", "3", "5", "7", "8"]), "1-3, 5, 7-8")


if __name__ == "__main__":
    unittest.main()
