"""Tags clear of the wires, and many moved at once (the owner, Dec 2026: terminals on the right
of the ladder "wrote tb902 over top of the wires instead of putting it on the right side where
there was free space. And there's no way to bulk change the justification either"; asked,
both a side and a justification):
A. a terminal on a junction is turned along the run the way that puts its tag and number on
   fewer wires (Insert and Terminals on junctions);
B. Tag side (TAGSIDE): the selected symbols' tags (and a terminal's number) on one side of
   each, justified away from it, or back as their block has them; or J, their justification
   alone."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import tagside as TS
from kanzonascad import model as M
from kanzonascad import wires


class TagSideTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.term = self.win.library.get("symbol", "Terminal")
        # (the right side of a ladder: its rail at x=10, rungs coming in from the left)
        with self.p.edit("ladder") as ed:
            ed.add(self.s, M.Wire([(10.0, 9.0), (10.0, 3.0)]))
            self.rungs = [ed.add(self.s, M.Wire([(4.0, y), (10.0, y)])) for y in (8.0, 6.0, 4.0)]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def insert(self, at, attrs):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.term, dict(attrs))
        type_in(self.v, "%r,%r" % at)
        self.assertIsNone(self.v.cmd)
        return next(e for i, e in self.s.entities.items() if i not in before)

    def test_a_terminal_on_the_right_rail_has_its_tag_on_the_right(self):
        t = self.insert((10.0, 6.0), {"TAG": "TB902", "TERM": "3"})
        self.assertIsNotNone(wires.on_junction(self.s, t))
        tag = t.tag_text()
        self.assertGreater(tag.pos[0], 10.0)
        (_n, q, _a, _d), = [x for x in t.attr_spots() if x[0] == "TERM"]
        self.assertGreater(q[0], 10.0)                          # (its number there too)
        self.assertEqual(TS.wires_under(self.s, t), 0)

    def test_terminals_on_junctions_too(self):
        self.v.set_selection({w.id for w in self.rungs})
        self.v.run(C.TerminalsOnJunctionsCmd)
        type_in(self.v, "TB902")
        self.v.cmd.enter()
        ts = [e for e in self.s.inserts() if wires.terminal_middle(e) is not None]
        self.assertEqual(len(ts), 3)
        for t in ts:
            self.assertGreater(t.tag_text().pos[0], 10.0)
            self.assertEqual(TS.wires_under(self.s, t), 0)

    def side(self, ents, key):
        self.v.set_selection({e.id for e in ents})
        self.v.run(C.TagSideCmd)
        for k in key:
            type_in(self.v, k)
        self.assertIsNone(self.v.cmd)
        return [self.s.entities[e.id] for e in ents]

    def test_tag_side_right_then_default(self):
        ts = [self.insert((6.0, y), {"TAG": "TB902", "TERM": str(i + 1)})
              for i, y in enumerate((8.0, 6.0, 4.0))]
        n = len(self.p.undo_stack)
        got = self.side(ts, "R")
        self.assertEqual(len(self.p.undo_stack), n + 1)          # (one step)
        for e in got:
            box = wires.body_box(e)
            tag = e.tag_text()
            self.assertGreater(tag.pos[0], box[2])
            self.assertEqual((tag.align, tag.valign, tag.angle), ("left", "middle", 0.0))
            (_n, q, ang, a), = [x for x in e.attr_spots() if x[0] == "TERM"]
            self.assertGreater(q[0], box[2])
            self.assertLess(q[1], tag.pos[1])                     # (the number under the tag)
            self.assertEqual((a["align"], ang % 360.0), ("left", 0.0))
        back = self.side(got, "D")
        self.assertEqual([e.tag_text().pos for e in back], [e.tag_text().pos for e in ts])
        self.assertFalse(any(e.attr_align or e.attr_at for e in back))

    def test_tag_side_on_turned_symbols_reads_across(self):
        t = self.insert((10.0, 6.0), {"TAG": "TB902", "TERM": "3"})       # (turned 90 or 270)
        got, = self.side([t], "L")
        box = wires.body_box(got)
        self.assertLess(got.tag_text().pos[0], box[0])
        self.assertEqual(got.tag_text().align, "right")
        (_n, q, ang, a), = [x for x in got.attr_spots() if x[0] == "TERM"]
        self.assertEqual(ang % 360.0, 0.0)

    def test_justify_where_they_are(self):
        t = self.insert((6.0, 6.0), {"TAG": "TB902", "TERM": "1"})
        before = t.tag_text().bbox()
        got, = self.side([t], "JR")
        tag = got.tag_text()
        self.assertEqual(tag.align, "right")
        self.assertAlmostEqual(tag.bbox()[0], before[0], 6)      # (the text stays put)
        self.assertAlmostEqual(tag.bbox()[2], before[2], 6)

    def test_an_upright_tag_justified_stays_put(self):
        # (battery seed 6311: an upright tag was slid across by its height and along by half
        # its length, the justification worked out as if it read across)
        t = self.insert((6.0, 6.0), {"TAG": "TB902", "TERM": "1"})
        with self.p.edit("upright") as ed:
            t = ed.change(self.s, t.copy(attr_rot=dict(t.attr_rot, TAG=90.0)))
        self.assertEqual(t.tag_text().angle % 360.0, 90.0)
        for how in ("JL", "JR", "JC"):
            before = t.tag_text().bbox()
            t, = self.side([t], how)
            for got, want in zip(t.tag_text().bbox(), before):
                self.assertAlmostEqual(got, want, 6)

    def test_saved_and_opened(self):
        t = self.insert((6.0, 6.0), {"TAG": "TB902", "TERM": "1"})
        self.side([t], "R")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "tags.kzcad")
            self.p.save(path, backups=0)
            q = M.Project.load(path)
        e = q.sheets[0].entities[t.id]
        self.assertEqual(e.attr_align["TAG"], ("left", "middle"))


if __name__ == "__main__":
    unittest.main()
