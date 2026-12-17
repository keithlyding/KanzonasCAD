"""An attribute line dropped by its grip stays exactly where it was dropped, however much its
text has grown for the sheet's scale (the ultra battery, seed 39206 step 513: AMPS of a
starter dropped beside it on a 1:100 sheet was drawn 270" away, 0.39.1's spreading of grown
lines taking it as placed at its drawn size). It spreads only by what its text grows after it
was put there, as lines put at their drawn size do (the owner's MTR201, its lines dragged
before the sheet went to 1:2: tests/test_0391_grown_lines_spread.py)."""
import unittest

from kanzonascad import model as M
from kanzonascad import geometry as G

from tests.test_0391_grown_lines_spread import STACK, VALUES, block


class DroppedLineStaysTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("blocks") as ed:
            ed.block(block("MOTORX", STACK, 0.08))

    def scale(self, k):
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 1.0 / k)

    def put(self):
        h = self.p.settings.get("tag_height") * self.s.k()
        with self.p.edit("put") as ed:
            return ed.add(self.s, M.Insert("MOTORX", (5.0, 5.0), defn=self.p.blocks["MOTORX"],
                                           tag_h=h, attrs=dict(VALUES)))

    def drop(self, ins, name, to):
        i = [n for n, _q in ins.text_grips()].index(name) + 1
        with self.p.edit("grip") as ed:
            return ed.change(self.s, ins.with_grip(i, to))

    def spot(self, ins, name):
        return dict((n, q) for n, q, _a, _s in self.s.entities[ins.id].attr_spots())[name]

    def test_dropped_on_a_big_scale_stays(self):
        self.scale(100)
        ins = self.put()
        first = ins.to_world(STACK[0][1])
        # (beside the others, across them by less than their grown height: in their run)
        to = (first[0] + 0.5, first[1] - 3.0)
        ins = self.drop(ins, "AMPS", to)
        self.assertLess(G.dist(self.spot(ins, "AMPS"), to), 1e-9)
        self.assertEqual(dict(ins.text_grips())["AMPS"], to)

    def test_dropped_then_grown_spreads(self):
        ins = self.put()
        for n, p in STACK:
            ins = self.drop(ins, n, ins.to_world(p))
        self.scale(2)
        ins = self.s.entities[ins.id]
        first = ins.to_world(STACK[0][1])
        self.assertLess(G.dist(self.spot(ins, "RATING"), first), 1e-9)
        for n, p in STACK[1:]:
            self.assertAlmostEqual(G.dist(self.spot(ins, n), first),
                                   2 * G.dist(ins.to_world(p), first), places=6)

    def test_kept_through_save_and_open(self):
        self.scale(100)
        ins = self.put()
        to = (ins.pos[0] + 0.5, ins.pos[1] - 3.0)
        ins = self.drop(ins, "AMPS", to)
        again = M.Project.from_dict(self.p.to_dict())
        e = again.sheets[0].entities[ins.id]
        q = dict((n, q) for n, q, _a, _s in e.attr_spots())["AMPS"]
        self.assertLess(G.dist(q, to), 1e-9)


if __name__ == "__main__":
    unittest.main()
