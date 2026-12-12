"""Junction dots are filled one by one, not as one path: Qt's fill of one path of many small
circles slows steeply with how many it holds, spread over a sheet and smoothed as on the screen
(6,000 dots: 1.2 s as one path, 0.034 s one by one). Each repaint of a zoomed view draws them
all again."""
import time
import unittest

from PySide6.QtGui import QImage, QPainter

from tests.util import APP

from kanzonascad import model as M
from kanzonascad import render


class DotsSpeedTest(unittest.TestCase):
    def test_six_thousand_dots_drawn_quickly(self):
        self.assertTrue(APP)
        p = M.Project.new()
        s = p.sheets[0]
        with p.edit("tees") as ed:
            for row in range(60):
                y = 1 + row * 0.3
                ed.add(s, M.Wire([(1.0, y), (33.0, y)]))
                for i in range(100):
                    x = 1.15 + i * 0.3
                    ed.add(s, M.Wire([(x, y), (x, y + 0.1)]))
        r = render.SheetRenderer(p, s)
        img = QImage(1600, 1000, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        times = []
        for _ in range(3):
            painter = QPainter(img)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.scale(40, 40)
            t = time.perf_counter()
            r._paint_dots(painter)
            times.append(time.perf_counter() - t)
            painter.end()
        best = min(times[1:])      # (the first works out where the dots go, once per change)
        self.assertLess(best, 0.3, "6,000 junction dots took %.3f s to draw" % best)
        # (and they are drawn: the pixel at a tee is filled)
        self.assertGreater(img.pixelColor(int(1.15 * 40), int(1.0 * 40)).alpha(), 0)
        self.assertEqual(img.pixelColor(int(1.3 * 40), int(1.15 * 40)).alpha(), 0)

if __name__ == "__main__":
    unittest.main()
