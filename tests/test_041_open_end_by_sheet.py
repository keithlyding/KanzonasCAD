"""The connector of a cross-reference goes on the open end of the wire whose number was typed,
found by its sheet as well as its id (the sweep, 0.41, seed 14911: a wire of the same id on
another sheet of the circuit, joined to it by arrows, came first and took both arrows)."""
import unittest

from kanzonascad import model as M
from kanzonascad import wirenums


class OpenEndBySheetTest(unittest.TestCase):
    def test_the_typed_wire_on_its_own_sheet_first(self):
        p = M.Project()
        one = p.make_sheet("One", "schematic")
        two = p.make_sheet("Two", "schematic")
        with p.edit("draw") as ed:
            ed.add_sheet(one)
            ed.add_sheet(two)
            a = ed.add(one, M.Wire([(1.0, 1.0), (3.0, 1.0)]))
            b = ed.add(two, M.Wire([(5.0, 5.0), (7.0, 5.0)]))
        self.assertEqual(a.id, b.id)            # (ids are a sheet's own)
        got = wirenums.open_end([(two, b), (one, a)], first=(one, a))
        self.assertIs(got[0], one)
        got = wirenums.open_end([(one, a), (two, b)], first=(two, b))
        self.assertIs(got[0], two)


if __name__ == "__main__":
    unittest.main()
