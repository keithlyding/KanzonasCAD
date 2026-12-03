"""A destination arrow whose pin is on one wire's end and another wire's middle (the battery,
0.32, seed 6104): the wire numbers and the arrow's cross-reference take the same wire, the
one ending on the pin, whatever order the sheet's index lists the two in."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums


class ArrowPinTwoWiresTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        with self.p.edit("blocks") as ed:
            for n in ("Source arrow", "Destination arrow"):
                ed.block(lib.get("symbol", n))
        self.real = M.Sheet.query_point

    def tearDown(self):
        M.Sheet.query_point = self.real
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def draw(self):
        src, dst = self.p.blocks["Source arrow"], self.p.blocks["Destination arrow"]
        with self.p.edit("draw") as ed:
            s = ed.add(self.s, M.Wire([(2.0, 8.0), (6.0, 8.0)]))
            ed.add(self.s, M.Insert(src.name, (6.0, 8.0), defn=src, attrs={"TAG": "X1"}))
            a = ed.add(self.s, M.Wire([(4.0, 3.0), (8.0, 3.0)]))
            b = ed.add(self.s, M.Wire([(4.0, 2.0), (4.0, 5.0)]))
            d = ed.add(self.s, M.Insert(dst.name, (4.0, 3.0), defn=dst, angle=180.0,
                                        attrs={"TAG": "X1"}))
        ents = self.s.entities
        return ents[s.id], ents[a.id], ents[b.id], ents[d.id]

    def check(self, flip):
        real = self.real

        def query_point(sheet, p, tol=1e-6):
            got = real(sheet, p, tol)
            return sorted(got, key=lambda e: e.id, reverse=flip)
        M.Sheet.query_point = query_point
        s, a, b, d = self.draw()
        pin = d.pin_points()[0][1]
        self.assertTrue(b.touches(pin, 1e-6) and a.touches(pin, 1e-6))
        self.assertTrue(s.num)
        self.assertEqual(a.num, s.num)
        self.assertEqual(wirenums.number_at(self.s, d), s.num)

    def test_index_order_low_ids_first(self):
        self.check(False)

    def test_index_order_high_ids_first(self):
        self.check(True)


if __name__ == "__main__":
    unittest.main()
