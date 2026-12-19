"""Objects dashed by their layer are drawn again when the sheet's scale changes (their dashes
are 1/16" on paper, worked out by the scale): a scale changed with Fit or picked from the list
left the screen drawing them with the old scale's dashes until something else touched them
(found by 0.39.8's DIN rail check, seed 1055, step 735)."""
import unittest

from tests.util import APP

from kanzonascad import model as M
from kanzonascad import render as R


def drawn(r, eid):
    ch = r.chunks.get(eid // R.CHUNK)
    return 0 if ch is None else sum(path.elementCount() for pl in ch.strokes.values()
                                    for path in pl.paths)


class DashesFollowScaleTest(unittest.TestCase):
    def test_dashes_drawn_again_at_the_new_scale(self):
        p = M.Project.new()
        s = p.sheets[0]
        p.layers["HIDDEN"] = M.Layer("HIDDEN", "#00ff00", linetype="dashed")
        with p.edit("draw") as ed:
            ln = ed.add(s, M.Line((0, 0), (10, 0), layer="HIDDEN"))
        self.assertTrue(M.dash_length(ln, p.layers, s.k() or 1.0))
        ren = R.SheetRenderer(p, s)
        ren._refresh()
        before = drawn(ren, ln.id)
        with p.edit("Sheet scale") as ed:
            ed.sheet_scale(s, 0.25, "1:4")
        ren._refresh()
        fresh = R.SheetRenderer(p, s)
        fresh._refresh()
        self.assertNotEqual(drawn(fresh, ln.id), before)
        self.assertEqual(drawn(ren, ln.id), drawn(fresh, ln.id))
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
