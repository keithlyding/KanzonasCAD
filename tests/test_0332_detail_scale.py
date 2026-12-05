"""A detail view's scale changed after it was typed (the owner, Dec 5 2026: "it is too
difficult to edit the size/scale after I've already typed it in ... both before I actually
click on the drawing to set it in place and after I have set it in place"): typed again at the
prompt that waits for its place, as often as wanted, the preview following; and in the
Properties panel's Scale once it is placed, its title following."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import details as D
from kanzonascad import model as M


def pair(project):
    got = list(D.pairs(project).values())
    assert len(got) == 1, got
    cs, ds = got[0]
    return cs[0], ds[0]


class DetailScaleTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("sheets") as ed:
            ed.add_sheet(M.Sheet())
        self.s1, self.s2 = self.p.sheets[0], self.p.sheets[1]
        with self.p.edit("lines") as ed:
            ed.add(self.s1, M.Line((2.0, 4.0), (8.0, 4.0)))
        self.win.props_dock.hide()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def start(self, scale="2:1"):
        v = self.v
        v.show_sheet(self.s1.id)
        v.run(C.DetailCmd)
        v.cmd.point((3.0, 3.0))
        v.cmd.point((5.0, 5.0))
        self.assertTrue(v.input_text(scale))

    def test_a_new_scale_typed_before_the_click(self):
        self.start("2:1")
        v = self.v
        self.assertEqual(v.cmd.preview((8.0, 4.0))[0].frame(), (6.0, 2.0, 10.0, 6.0))
        self.assertTrue(v.input_text("3:1"))
        self.assertIsNotNone(v.cmd, "a scale typed again doesn't place it")
        self.assertEqual(v.cmd.preview((8.0, 4.0))[0].frame(), (5.0, 1.0, 11.0, 7.0))
        self.assertTrue(v.input_text("1:2"))            # (again, smaller)
        self.assertTrue(v.input_text("nonsense"))       # (said, the scale kept)
        self.assertIsNotNone(v.cmd)
        v.show_sheet(self.s2.id)
        v.cmd.point((8.0, 4.0))
        self.assertIsNone(v.cmd)
        _c, (ds, d) = pair(self.p)
        self.assertAlmostEqual(D.scale_of(ds, d), 0.5)
        self.assertEqual(d.sub, "SCALE 1:2, FROM SHEET 1")

    def test_a_typed_place_still_places_it(self):
        # (the battery, seeds 33201 and 33202: the place typed as x,y was read as a scale
        # that wasn't one, and the detail never placed)
        self.start("2:1")
        v = self.v
        self.assertTrue(v.input_text("3:1"))
        self.assertTrue(v.input_text("8,4"))
        self.assertIsNone(v.cmd, "a typed place didn't place it")
        _c, (ds, d) = pair(self.p)
        self.assertEqual(d.frame(), (5.0, 1.0, 11.0, 7.0))
        self.p.undo()
        self.start("2:1")
        self.assertTrue(v.input_text("END"))            # (a snap for the place, not a scale)
        self.assertEqual(v.osnap_once, "end")
        self.assertTrue(v.input_text("#8,4"))
        self.assertIsNone(v.cmd)

    def test_the_scale_in_the_properties_panel(self):
        self.start("2:1")
        v = self.v
        v.show_sheet(self.s2.id)
        v.cmd.point((8.0, 4.0))
        _c, (ds, d) = pair(self.p)
        self.win.props_dock.show()
        v.set_selection({d.id})
        self.settle()
        e = self.win.props_panel.widgets.get("detail_scale")
        self.assertIsNotNone(e, sorted(self.win.props_panel.widgets))
        self.assertEqual(e.text(), "2:1")
        e.setFocus()
        e.selectAll()
        QTest.keyClicks(e, "4:1")
        QTest.keyClick(e, Qt.Key_Return)
        self.settle()
        _c, (ds, d2) = pair(self.p)
        self.assertAlmostEqual(D.scale_of(ds, d2), 4.0)
        self.assertEqual(d2.sub, "SCALE 4:1, FROM SHEET 1")
        self.assertEqual(d2.at, d.at)                  # (about its middle)
        self.assertEqual(d2.frame(), (4.0, 0.0, 12.0, 8.0))
        self.p.undo()
        _c, (ds, d3) = pair(self.p)
        self.assertAlmostEqual(D.scale_of(ds, d3), 2.0)

    def settle(self):
        for _i in range(500):
            if not self.win.props_busy():
                return
            QTest.qWait(5)
        self.fail("the panel never filled")


if __name__ == "__main__":
    unittest.main()
