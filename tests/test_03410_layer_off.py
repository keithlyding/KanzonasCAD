"""A dimension or leader drawn on a layer that is off turns it on (the owner, Dec 8 2026:
"Dimensions still aren't working. They disappear when I click on where to put the
measurement": the drawing's DIMENSIONS layer was off, so each dimension was added and hidden
at once). One Undo step takes the object away and turns the layer off again."""
import unittest

from tests.util import APP, window, type_in
from tests.test_app import click

from kanzonascad import commands as C
from kanzonascad import model as M


class LayerOffTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.snap_on = self.v.osnap_on = self.v.polar_on = self.v.ortho_on = False
        self.p = self.v.project
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def turn_off(self, name, color="#00c8c8"):
        with self.p.edit("layer") as ed:
            ed.layer(name, None, M.Layer(name, color, visible=False).to_dict())
        self.assertFalse(self.p.layers[name].visible)

    def of_kind(self, kind):
        return [e for e in self.v.sheet().entities.values() if e.kind == kind]

    def test_a_dimension_clicked_in_place_shows(self):
        self.turn_off("DIMENSIONS")
        self.v.run(C.DimLinearCmd)
        click(self.v, (5, 5))
        click(self.v, (7, 5))
        click(self.v, (6, 4))
        self.assertIsNone(self.v.cmd)
        self.assertEqual(len(self.of_kind("dimension")), 1)
        self.assertTrue(self.p.layers["DIMENSIONS"].visible)
        self.assertTrue(any("Layer DIMENSIONS was off" in m for m in self.msgs), self.msgs)
        # (one step: the dimension gone and the layer off again)
        self.p.undo()
        self.assertEqual(self.of_kind("dimension"), [])
        self.assertFalse(self.p.layers["DIMENSIONS"].visible)
        self.p.redo()
        self.assertEqual(len(self.of_kind("dimension")), 1)
        self.assertTrue(self.p.layers["DIMENSIONS"].visible)

    def test_a_layer_on_says_nothing(self):
        self.v.run(C.DimLinearCmd)
        type_in(self.v, "1,1", "3,1", "2,0")
        self.assertEqual(len(self.of_kind("dimension")), 1)
        self.assertFalse(any("was off" in m for m in self.msgs), self.msgs)
        # (a locked layer is left locked: only a layer off is turned on)
        with self.p.edit("lock") as ed:
            before = self.p.layers["DIMENSIONS"].to_dict()
            ed.layer("DIMENSIONS", before, dict(before, locked=True))
        self.v.run(C.DimLinearCmd)
        type_in(self.v, "1,2", "3,2", "2,3")
        self.assertEqual(len(self.of_kind("dimension")), 2)
        self.assertTrue(self.p.layers["DIMENSIONS"].locked)

    def test_a_leader_shows(self):
        ld = M.Leader([(0, 0), (1, 1)], "", False, 0.1)
        self.turn_off(ld.layer)
        self.v.run(C.LeaderCmd)
        type_in(self.v, "1,1", "2,2", "3,2")
        self.v.enter()
        type_in(self.v, "SEE NOTE 3")
        self.assertEqual(len(self.of_kind(ld.kind)), 1)
        self.assertTrue(self.p.layers[ld.layer].visible)


if __name__ == "__main__":
    unittest.main()
