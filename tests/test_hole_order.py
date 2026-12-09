"""The terminal plan's holes follow the terminal numbers drawn (the owner, Dec 2026: "For
future drawings, I want the hole plan and the wire numbers to agree, but since wires are
already run and labeled in the field, I have to live with it": a project setting, on for new
projects; a project from before keeps the holes in order)."""
import unittest

from tests import test_032_terminal_holes as base

from kanzonascad import holes
from kanzonascad import model as M


class HoleOrderTest(unittest.TestCase):
    # (the terminal holes tests' set-up and drawing, not their tests)
    T = base.TerminalHolesTest
    setUp, tearDown, bus, termj, terms = T.setUp, T.tearDown, T.bus, T.termj, T.terms

    def spread(self):
        """Four drops on TB5 numbered 1 to 4 (each drawn on a terminal of its own; the first
        with the source too)."""
        self.termj(self.bus())
        with self.p.edit("renumber") as ed:
            for n, e in enumerate(self.terms()):
                ed.change(self.s, e.copy(attrs=dict(e.attrs, TERM=str(n + 1))))
        g, = holes.groups(self.p)
        return g

    def drawn_on(self, g):
        return [(x.place[1].attrs["TERM"], x.hole[0]) for x in g.entries]

    def test_a_new_project_puts_each_wire_on_its_own_terminal(self):
        self.assertEqual(self.p.settings["hole_order"], "drawn")
        g = self.spread()
        self.assertEqual(self.drawn_on(g), [("1", "1"), ("1", "1"), ("2", "2"), ("3", "3"),
                                            ("4", "4")])
        self.assertEqual([x.hole[1] for x in g.entries], [1, 2, 1, 1, 1])
        self.assertTrue(g.entries[0].source)

    def test_in_order_the_holes_fill_terminal_by_terminal(self):
        with self.p.edit("order") as ed:
            ed.project_settings({"hole_order": "order"})
        g = self.spread()
        self.assertEqual([x.hole for x in g.entries],
                         [("1", 1), ("1", 2), ("2", 1), ("2", 2), ("3", 1)])

    def test_a_full_terminal_sends_the_rest_to_free_holes(self):
        self.termj(self.bus((3.0, 5.0, 7.0)))
        # (the source and two drops drawn on TB5-1's two holes: the second drop goes in
        # TB5-2's free hole, after the drop drawn there)
        with self.p.edit("renumber") as ed:
            for n, e in enumerate(self.terms()):
                ed.change(self.s, e.copy(attrs=dict(e.attrs, TERM="1" if n < 2 else "2")))
        g, = holes.groups(self.p)
        self.assertEqual([x.place[1].attrs["TERM"] for x in g.entries], ["1", "1", "1", "2"])
        self.assertEqual([x.hole for x in g.entries],
                         [("1", 1), ("1", 2), ("2", 2), ("2", 1)])
        self.assertEqual(g.over(), [])

    def test_a_project_from_before_keeps_the_holes_in_order(self):
        d = self.p.to_dict()
        d["settings"] = {k: v for k, v in d["settings"].items() if k != "hole_order"}
        self.assertEqual(M.Project.from_dict(d).settings["hole_order"], "order")
        self.assertEqual(M.Project.from_dict(self.p.to_dict()).settings["hole_order"], "drawn")


if __name__ == "__main__":
    unittest.main()
