"""A sheet's screen drawing follows its changes when a print or a PDF drew the sheet in
between (the sweep, 0.40, seed 13902, step 1073: one set of changed ids for every renderer,
emptied by the print's, left the screen's drawing of a sheet not shown as it was before its
changes)."""
import unittest

from tests.util import APP

from kanzonascad import model as M
from kanzonascad import render as R


def strokes(r):
    return sorted((k, sum(p.elementCount() for pl in ch.strokes.values() for p in pl.paths))
                  for k, ch in r.chunks.items())


class ScreenAfterPrintTest(unittest.TestCase):
    def test_the_screen_follows_changes_a_print_saw_first(self):
        p = M.Project.new()
        s = p.sheets[0]
        with p.edit("draw") as ed:
            line = ed.add(s, M.Line((1, 1), (2, 1)))
        screen = R.SheetRenderer(p, s)
        screen._refresh()
        with p.edit("change") as ed:
            ed.change(s, M.Polyline([(1, 1), (2, 1), (2, 2), (3, 3)], False, id=line.id))
            ed.add(s, M.Line((4, 4), (5, 5)))
        printed = R.SheetRenderer(p, s, printing=True)
        printed._refresh()
        printed._refresh()
        screen._refresh()
        fresh = R.SheetRenderer(p, s)
        fresh._refresh()
        self.assertEqual(strokes(screen), strokes(fresh))
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
