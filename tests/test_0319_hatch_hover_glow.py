"""The hover glow over a pattern hatch (the owner, Dec 2026, one or two hatches on a sheet:
"When I browse the mouse over, it's really laggy"): its outline glows, its pattern lines are lit
with a thin plain line (view.glow_paths: the smoothed halo and bright line over every pattern
line took 0.2 s a mouse move). A block's pattern hatch the same; a solid fill and anything else
as before. The time is the self-test's "speed budget (hatch hover)"."""
import unittest

from tests.util import APP

from kanzonascad import model as M
from kanzonascad.render import entities_path
from kanzonascad.view import glow_paths

LOOP = [(2, 2), (10, 2), (10, 6), (2, 6)]


class HatchHoverGlowTest(unittest.TestCase):
    def test_pattern_lines_thin(self):
        h = M.Hatch([LOOP], "ANSI31")
        strokes, fills, thin = glow_paths(h)
        self.assertEqual(thin.elementCount(), 2 * len(h.pattern_lines()))
        self.assertGreater(len(h.pattern_lines()), 10)
        # (the outline alone glows: its four corners and the close)
        self.assertLessEqual(strokes.elementCount(), 5)
        self.assertTrue(fills.isEmpty())
        self.assertTrue(APP)

    def test_in_a_block(self):
        d = M.BlockDef("Hatched", "footprint", [M.Hatch([LOOP], "ANSI31"),
                                                 M.Line((0, 0), (1, 0))])
        ins = M.Insert("Hatched", (5.0, 5.0), defn=d)
        strokes, _fills, thin = glow_paths(ins)
        self.assertFalse(thin.isEmpty())
        self.assertLess(strokes.elementCount(), 10)

    def test_solid_and_others_as_before(self):
        for e in (M.Hatch([LOOP], "SOLID"), M.Line((0, 0), (3, 4))):
            strokes, fills, thin = glow_paths(e)
            s0, f0 = entities_path([e])
            self.assertTrue(thin.isEmpty())
            self.assertEqual((strokes.elementCount(), fills.elementCount()),
                             (s0.elementCount(), f0.elementCount()))


if __name__ == "__main__":
    unittest.main()
