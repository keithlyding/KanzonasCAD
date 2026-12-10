"""Layer properties shows each layer's On as a bulb, lit when the layer is on, and Locked as a
padlock, as AutoCAD's layer list does (the owner, Dec 2026: "on/off bulbs ... just the layer
properties"); a click still switches it."""
import unittest

from tests.util import APP, window

from kanzonascad import dialogs


class LayerBulbsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.dlg = dialogs.LayersDialog(self.win, self.p, "0")

    def tearDown(self):
        self.dlg.close()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def row(self, name):
        t = self.dlg.table
        return next(r for r in range(t.rowCount()) if t.item(r, 0).data(0x0100) == name)

    @property
    def on(self):
        return self.dlg.COLS.index("On")

    @property
    def lock(self):
        return self.dlg.COLS.index("Locked")

    def picture(self, r, c):
        return self.dlg.table.item(r, c).icon().pixmap(16, 16).toImage()

    def test_bulb_and_padlock(self):
        r = self.row("0")
        lit, open_lock = self.picture(r, self.on), self.picture(r, self.lock)
        self.assertFalse(lit.isNull())
        self.assertFalse(open_lock.isNull())
        self.dlg._clicked(r, self.on)                 # (off)
        self.assertFalse(self.p.layers["0"].visible)
        off = self.picture(self.row("0"), self.on)
        self.assertNotEqual(off, lit)
        self.dlg._clicked(self.row("0"), self.on)     # (on again: lit again)
        self.assertEqual(self.picture(self.row("0"), self.on), lit)
        self.dlg._clicked(self.row("0"), self.lock)   # (locked: the padlock shut)
        self.assertTrue(self.p.layers["0"].locked)
        self.assertNotEqual(self.picture(self.row("0"), self.lock), open_lock)

    def test_lit_bulb_is_yellow(self):
        img = self.picture(self.row("0"), self.on)
        yellow = [img.pixelColor(x, y) for x in range(16) for y in range(16)
                  if img.pixelColor(x, y).alpha() > 200]
        self.assertTrue(yellow)
        self.assertTrue(all(c.red() > 180 and c.green() > 120 and c.blue() < 90 for c in yellow),
                        [c.name() for c in yellow[:4]])


if __name__ == "__main__":
    unittest.main()
