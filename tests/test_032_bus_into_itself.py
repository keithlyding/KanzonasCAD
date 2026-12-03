"""A bus carried on from its open ends and turned back into its own width (the battery, 0.32,
seed 6204, step 313): four wires ending side by side a unit apart, the bus started on the top
end and its corner clicked two wires down. The bottom wire turned up onto the next one's end,
joining two circuits with a dot. Such a click isn't taken: nothing is drawn and the command
line says why."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wires as W


class BusIntoItselfTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        with self.p.edit("x") as ed:
            for y in (4.0, 5.0, 6.0, 7.0):
                ed.add(self.s, M.Wire([(4.0, y), (3.0, y)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_turned_into_its_own_width_is_refused(self):
        said = []
        self.v.messaged.connect(said.append)
        before = {i: list(w.points) for i, w in self.s.entities.items()}
        self.v.run(C.BusCmd)
        self.v.input_text("3,7")
        self.v.input_text("0,5")
        self.v.cmd.enter()                          # (ended there: refused)
        self.assertIn(C.BUS_INTO_ITSELF, said)
        self.assertEqual(W.junctions(self.s), [])
        self.assertEqual({i: list(w.points) for i, w in self.s.entities.items()}, before)
        for _ in range(5):
            if self.v.cmd is None:
                break
            self.v.cmd.cancel()
        self.assertEqual({i: list(w.points) for i, w in self.s.entities.items()}, before)

    def test_clear_of_its_width_is_drawn(self):
        self.v.run(C.BusCmd)
        self.v.input_text("3,7")
        self.v.input_text("0,1")
        for _ in range(5):
            if self.v.cmd is None:
                break
            self.v.cmd.enter()
        self.assertIsNone(self.v.cmd)
        self.assertEqual(W.junctions(self.s), [])
        self.assertFalse(C._paths_cross([w.points for w in self.s.wires()]))
        self.assertTrue(any(w.touches((0.0, 1.0)) for w in self.s.wires()))


if __name__ == "__main__":
    unittest.main()
