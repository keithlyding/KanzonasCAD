"""A symbol moved onto another wire leaves its old wire joined back up behind it and cuts the
new one (the owner, Dec 11 2026: "if I try to move schematic symbols to a different wire, it
doesn't detach from the wire. I have to cut and paste"); asked: only when it lands on a wire,
its wires following it anywhere else as before. Move and a drag of the selection alike."""
import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class MoveSymbolOffWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(2, 8), (10, 8)]))
            ed.add(self.s, M.Wire([(2, 5), (10, 5)]))
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "6,8")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        self.coil = list(self.s.inserts())[-1].id

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def runs(self):
        return sorted(tuple(map(tuple, w.points)) for w in self.s.wires())

    def pins(self):
        return sorted(q for _n, q in self.s.entities[self.coil].pin_points())

    def move(self, to):
        self.v.set_selection({self.coil})
        self.v.run(C.MoveCmd)
        type_in(self.v, "6,8", to)

    def test_moved_onto_another_wire(self):
        before = self.runs()
        self.move("6,5")
        a, b = self.pins()
        self.assertEqual(self.runs(), sorted([((2.0, 8.0), (10.0, 8.0)),
                                              ((2.0, 5.0), a), (b, (10.0, 5.0))]))
        self.p.undo()
        self.assertEqual(self.runs(), before)

    def test_moved_into_empty_space_its_wires_follow(self):
        self.move("6,2")
        a, b = self.pins()
        ends = {tuple(w.points[i]) for w in self.s.wires() for i in (0, -1)}
        self.assertTrue({a, b} <= ends)
        self.assertNotIn(((2.0, 8.0), (10.0, 8.0)), self.runs())

    def test_moved_along_its_own_wire_stays_on_it(self):
        self.move("7,8")
        a, b = self.pins()
        self.assertEqual(self.runs(), sorted([((2.0, 8.0), a), (b, (10.0, 8.0)),
                                              ((2.0, 5.0), (10.0, 5.0))]))

    def test_dragged_onto_another_wire(self):
        self.v.set_selection({self.coil})
        self.v._drag = {"start": (6.0, 8.0), "moved": True,
                        "ents": [self.s.entities[self.coil]]}
        at = self.v.to_screen((6.0, 5.0))
        self.v.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(at),
                                             QPointF(at), Qt.LeftButton, Qt.NoButton,
                                             Qt.NoModifier))
        a, b = self.pins()
        self.assertEqual(a[1], 5.0)
        self.assertEqual(self.runs(), sorted([((2.0, 8.0), (10.0, 8.0)),
                                              ((2.0, 5.0), a), (b, (10.0, 5.0))]))


if __name__ == "__main__":
    unittest.main()
