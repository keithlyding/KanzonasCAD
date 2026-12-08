"""0.34.12 (the owner, Dec 8 2026, a maker's drawing of 4,509 pieces): a window or lasso lights
what it would select however much it reaches, up to view.PREVIEW_LIMIT objects; past 3,000 it
lit nothing (the glow stopped partway across the drawing), though the click selected right."""

import random
import unittest

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QMouseEvent

from tests.util import APP, window

from kanzonascad import model as M


def send(view, t, world, b, bs):
    pos = view.to_screen(world)
    APP.sendEvent(view, QMouseEvent(t, pos, view.mapToGlobal(pos), b, bs, Qt.NoModifier))


class PreviewMany(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        r = random.Random(4509)
        with self.v.project.edit("draw") as ed:
            self.ids = set()
            for _i in range(4509):
                x, y = r.uniform(2, 8), r.uniform(2, 6)
                self.ids.add(ed.add(self.v.sheet(), M.Line((x, y), (x + 0.05, y + 0.03))).id)

    def tearDown(self):
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def lit_now(self):
        if self.v._window is not None and self.v._window.get("pending"):
            self.v._preview_due()
        return set(self.v._preview)

    def test_window_lights_all(self):
        v = self.v
        send(v, QEvent.MouseMove, (1, 1), Qt.NoButton, Qt.NoButton)
        send(v, QEvent.MouseButtonPress, (1, 1), Qt.LeftButton, Qt.LeftButton)
        send(v, QEvent.MouseButtonRelease, (1, 1), Qt.LeftButton, Qt.NoButton)
        send(v, QEvent.MouseMove, (9, 7), Qt.NoButton, Qt.NoButton)
        self.assertEqual(self.lit_now(), self.ids)
        v.repaint()
        send(v, QEvent.MouseButtonPress, (9, 7), Qt.LeftButton, Qt.LeftButton)
        send(v, QEvent.MouseButtonRelease, (9, 7), Qt.LeftButton, Qt.NoButton)
        self.assertEqual(v.sel, self.ids)

    def test_lasso_lights_all(self):
        v = self.v
        loop = [(1, 1), (5, 0.5), (9, 1), (9.5, 4), (9, 7), (5, 7.5), (1, 7), (0.5, 4), (1, 1.2)]
        send(v, QEvent.MouseMove, loop[0], Qt.NoButton, Qt.NoButton)
        send(v, QEvent.MouseButtonPress, loop[0], Qt.LeftButton, Qt.LeftButton)
        for q in loop[1:]:
            send(v, QEvent.MouseMove, q, Qt.NoButton, Qt.LeftButton)
        self.assertEqual(self.lit_now(), self.ids)
        send(v, QEvent.MouseButtonRelease, loop[-1], Qt.LeftButton, Qt.NoButton)
        self.assertEqual(v.sel, self.ids)


if __name__ == "__main__":
    unittest.main()
