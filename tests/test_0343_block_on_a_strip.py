"""A terminal block of several poles on a Terminal strip holds a number for each pole there
(0.34.3, found by the battery with the terminal plan's fix): a terminal placed after it takes
the next number free past its poles, not one of them; a block placed with no number takes the
lowest free run of numbers for its poles; an old project's TB301-3 tag on a terminal is read as
terminal 3 only when no pole holds 3; and a footprint numbered as one of the block's poles is
that pole's footprint."""
import unittest

from tests.util import APP, window

from kanzonascad import fpnumber, holes, strips, tags
from kanzonascad import model as M
from kanzonascad import panelwiring as PW


class BlockOnAStripTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        pins = [("1", (-0.5, 0.0)), ("2", (0.5, 0.0)), ("3", (-0.5, -0.5)), ("4", (0.5, -0.5)),
                ("5", (-0.5, -1.0)), ("6", (0.5, -1.0)), ("PE1", (-0.5, -1.5)),
                ("PE2", (0.5, -1.5))]
        # (a terminal block of several poles that belongs to a Terminal strip, as a
        # Terminal does)
        self.d = M.BlockDef("Terminal 3 phase w PE on a strip", "symbol",
                            [M.Polyline([(-0.3, 0.2), (0.3, 0.2), (0.3, -1.7), (-0.3, -1.7)],
                                        True)],
                            pins=[{"name": n, "pos": q} for n, q in pins], role="child",
                            prefix="TB",
                            attr_texts=[{"attr": "TERM", "pos": (0.0, 0.4), "height": 0.07}])
        self.strip_def = lib.get("symbol", "Terminal strip")
        self.term = lib.get("symbol", "Terminal")
        with self.p.edit("setup") as ed:
            for b in (self.d, self.strip_def, self.term):
                ed.block(b)
            self.strip = ed.add(self.s, M.Insert(self.strip_def.name, (2.0, 8.0), 0.0, 1.0,
                                                 False, dict(tags.new_attrs(
                                                     self.p, self.s, self.strip_def, {}),
                                                     TAG="TB301"),
                                                 self.p.blocks[self.strip_def.name], 0.1))
        self.strip = self.s.entities[self.strip.id]
        self.assertTrue(self.strip.attrs.get("DEV"))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, defn, at, **attrs):
        """defn placed at at, belonging to strip TB301."""
        with self.p.edit("place") as ed:
            got = ed.add(self.s, M.Insert(defn.name, at, 0.0, 1.0, False,
                                          tags.link_attrs(attrs, self.strip),
                                          self.p.blocks[defn.name], 0.1))
        return self.s.entities[got.id]

    def numbers(self):
        st = [x for x in strips.find(self.p, wires=False, jumpers=False) if x.tag == "TB301"]
        return [r.num for r in st[0].rows] if st else []

    def test_a_terminal_after_the_block_takes_a_number_past_its_poles(self):
        self.place(self.term, (5.0, 5.0), TERM="1")
        self.place(self.d, (10.0, 5.0), TERM="2")               # (poles 2, 3, 4, 5)
        t = self.place(self.term, (14.0, 5.0))
        self.assertEqual(t.attrs.get("TERM"), "6")
        self.assertEqual(self.numbers(), ["1", "2", "3", "4", "5", "6"])

    def test_a_block_with_no_number_takes_a_free_run(self):
        for n, x in (("1", 5.0), ("2", 6.0), ("4", 7.0)):
            self.place(self.term, (x, 5.0), TERM=n)
        b = self.place(self.d, (10.0, 5.0))
        # (3 alone is free, not four in a row from it: 5 to 8)
        self.assertEqual(b.attrs.get("TERM"), "5")
        self.assertEqual(self.numbers(), ["1", "2", "4", "5", "6", "7", "8"])

    def test_an_old_dashed_tag_on_a_pole_number_is_left(self):
        self.place(self.d, (10.0, 5.0), TERM="2")               # (poles 2, 3, 4, 5)
        with self.p.edit("old tags") as ed:
            a = ed.add(self.s, M.Insert(self.term.name, (14.0, 5.0), 0.0, 1.0, False,
                                        {"TAG": "TB301-3"}, self.p.blocks[self.term.name],
                                        0.1))
            b = ed.add(self.s, M.Insert(self.term.name, (15.0, 5.0), 0.0, 1.0, False,
                                        {"TAG": "TB301-6"}, self.p.blocks[self.term.name],
                                        0.1))
        found = fpnumber.dashed(self.p)
        self.assertEqual(sorted(e.id for _s, e, _h, _n in found), sorted([a.id, b.id]))
        with self.p.edit("convert") as ed:
            done, clashes = fpnumber.convert_dashed(ed, self.p, found)
        self.assertEqual([e.id for e in done], [b.id])
        self.assertEqual([(e.id, n) for _s, e, _h, n in clashes], [(a.id, "3")])
        self.assertEqual(self.s.entities[a.id].attrs["TAG"], "TB301-3")
        self.assertEqual(self.s.entities[b.id].attrs.get("TERM"), "6")

    def _old_tags(self, *tagged):
        with self.p.edit("old tags") as ed:
            got = [ed.add(self.s, M.Insert(d.name, (14.0 + i, 5.0), 0.0, 1.0, False,
                                           {"TAG": tag}, self.p.blocks[d.name], 0.1))
                   for i, (d, tag) in enumerate(tagged)]
        found = fpnumber.dashed(self.p)
        with self.p.edit("convert") as ed:
            done, clashes = fpnumber.convert_dashed(ed, self.p, found)
        return got, done, clashes

    def test_a_dashed_block_never_takes_numbers_just_given(self):
        # (the sweep, 0.36, seed 9106: terminals TB301-1 and TB301-2 given 1 and 2, then a
        # block typed TB301-1 given poles 1 to 4 over them: two terminals TB301-1)
        (a, b, blk), done, clashes = self._old_tags(
            (self.term, "TB301-1"), (self.term, "TB301-2"), (self.d, "TB301-1"))
        self.assertEqual(sorted(e.id for e in done), sorted([a.id, b.id]))
        self.assertEqual([e.id for _s, e, _h, _n in clashes], [blk.id])
        self.assertEqual(self.s.entities[blk.id].attrs["TAG"], "TB301-1")
        self.assertEqual(self.numbers(), ["1", "2"])

    def test_a_dashed_terminal_never_takes_a_pole_just_given(self):
        (blk, a), done, clashes = self._old_tags((self.d, "TB301-1"), (self.term, "TB301-3"))
        self.assertEqual([e.id for e in done], [blk.id])
        self.assertEqual([e.id for _s, e, _h, _n in clashes], [a.id])
        self.assertEqual(self.s.entities[a.id].attrs["TAG"], "TB301-3")

    def test_one_terminal_drawn_twice_still_converts(self):
        (a, b), done, clashes = self._old_tags((self.term, "TB301-1"), (self.term, "TB301-1"))
        self.assertEqual(sorted(e.id for e in done), sorted([a.id, b.id]))
        self.assertEqual(clashes, [])

    def test_a_footprint_numbered_as_a_pole_is_that_poles(self):
        fp = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        panel = self.p.make_sheet("Panel", "panel")
        self.place(self.d, (10.0, 5.0), TERM="2")               # (poles 2, 3, 4, 5)
        with self.p.edit("footprints") as ed:
            ed.add_sheet(panel)
            ed.block(fp)
            fps = [ed.add(panel, M.Insert(fp.name, (2.0 + i, 5.0), 0.0, 1.0, False,
                                          tags.link_footprint({"TERM": str(i + 2)},
                                                              self.strip, fp),
                                          self.p.blocks[fp.name], 0.1))
                   for i in range(4)]
        w = PW.wiring(self.p)
        tag = self.s.entities[self.strip.id].attrs["TAG"]
        for i, f in enumerate(fps):
            u = w.fp_unit.get((panel.id, f.id))
            self.assertIsNotNone(u, "footprint %d linked to no unit" % (i + 2))
            self.assertEqual(u.name, "%s-%d" % (tag, i + 2))
            self.assertIsNotNone(u.pole)

    def test_a_poles_labels_with_another_pole_jumpered(self):
        # (the sweep, 0.36, seed 8808: the block is one symbol, each pole a terminal; with pole
        # 2 jumpered, the footprints of pole 3 were given pole 2's holes and lost their wire
        # labels)
        fp = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        self.place(self.term, (5.0, 5.0), TERM="1")
        b = self.place(self.d, (10.0, 5.0), TERM="2")           # (poles 2, 3, 4, 5)
        q = dict(b.pin_points())["3"]
        panel = self.p.make_sheet("Panel", "panel")
        panel.terminal_labels = True
        with self.p.edit("footprints and a wire") as ed:
            ed.add(self.s, M.Wire([q, (q[0] - 3.0, q[1])], num="7001", num_lock=True))
            ed.add_sheet(panel)
            ed.block(fp)
            fps = {str(i + 2): ed.add(panel, M.Insert(fp.name, (2.0 + i, 5.0), 0.0, 1.0, False,
                                                      tags.link_footprint({"TERM": str(i + 2)},
                                                                          self.strip, fp),
                                                      self.p.blocks[fp.name], 0.1))
                   for i in range(4)}
        panel = next(x for x in self.p.sheets if x.kind == "panel")

        def labeled(f):
            pts = [q for _n, q in f.pin_points()]
            return [t.text for t in PW.labels(self.p, panel)
                    if min(abs(t.pos[0] - x) + abs(t.pos[1] - y) for x, y in pts) < 1.0]
        self.assertIn("7001", " ".join(labeled(fps["3"])))
        dev = self.s.entities[self.strip.id].attrs["DEV"]
        with self.p.edit("jumper") as ed:
            ed.project_settings({strips.SETTING: {dev: {"jumpers": [["1", "2"]]}}})
        self.assertTrue(any(r.num == "2" for g in holes.cached(self.p) for r in g.rows))
        self.assertIn("7001", " ".join(labeled(fps["3"])))


if __name__ == "__main__":
    unittest.main()
