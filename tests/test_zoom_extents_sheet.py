"""Zoom extents shows the sheet's border and title block with everything drawn (the owner, Dec 3
2026: on a panel sheet whose parts sat on the left, the title block ran off past the
Properties panel; "Extents needs to show everything in the current displayable area")."""
import unittest

from PySide6.QtWidgets import QDockWidget

from tests.util import APP, window

from kanzonascad import model as M


class ZoomExtentsSheetTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        self.win.resize(1400, 900)
        self.win.show()
        APP.processEvents()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def shows(self, box):
        v = self.v
        a, b = v.to_world(v.rect().topLeft()), v.to_world(v.rect().bottomRight())
        return a[0] <= box[0] and b[0] >= box[2] and b[1] <= box[1] and a[1] >= box[3]

    def test_parts_on_the_left_and_the_title_block(self):
        w, h = self.s.paper()
        with self.p.edit("box") as ed:
            ed.add(self.s, M.Line((1, 1), (w * 0.4, h * 0.8)))
        self.v.zoom("extents")
        self.assertTrue(self.shows((0, 0, w, h)))

    def test_parts_off_the_sheet_too(self):
        w, h = self.s.paper()
        with self.p.edit("on and off") as ed:
            ed.add(self.s, M.Line((1, 1), (2, 2)))
            ed.add(self.s, M.Line((w + 20, h + 5), (w + 30, h + 9)))
        self.v.zoom("extents")
        self.assertTrue(self.shows((0, 0, w + 30, h + 9)))

    def test_a_drawing_away_from_the_sheet_by_itself(self):
        # (a drawing opened in its own coordinates, far from the sheet, fits by itself, not
        # as a speck beside the empty sheet)
        with self.p.edit("far") as ed:
            ed.add(self.s, M.Line((5000, -3000), (5008, -2995)))
        self.v.zoom("extents")
        self.assertTrue(self.shows((5000, -3000, 5008, -2995)))
        self.assertGreater(self.v.scale, 50)

    def test_not_under_the_docked_panels(self):
        # (the view is the space between the panels: a dock shown beside it narrows it, and
        # extents fits that)
        self.v.zoom("extents")
        view = self.v.rect().translated(self.v.mapTo(self.win, self.v.rect().topLeft()))
        for dock in self.win.findChildren(QDockWidget):
            if dock.isVisible() and not dock.isFloating():
                self.assertFalse(view.intersects(dock.geometry()), dock.windowTitle())
        w, h = self.s.paper()
        self.assertTrue(self.shows((0, 0, w, h)))


if __name__ == "__main__":
    unittest.main()
