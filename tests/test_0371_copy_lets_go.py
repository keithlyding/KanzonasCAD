"""Copy lets go of what it copied (the owner, Dec 12 2026: "after copying, the object being
copied needs to get unselected automatically"): once Copy ends, with Enter or Esc, nothing is
selected, neither the objects copied nor their copies."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class CopyLetsGoTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("x") as ed:
            self.line = ed.add(self.s, M.Line((1.0, 1.0), (2.0, 1.0)))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def copy(self, end):
        """Two copies, then Copy ended with end: (the lines there, what is selected)."""
        self.v.set_selection({self.line.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "1,1", "1,3", "1,5")
        end()
        self.assertIsNone(self.v.cmd)
        return (len([e for e in self.s.entities.values() if e.kind == "line"]),
                set(self.v.selection()))

    def test_enter_ends_it_with_nothing_selected(self):
        self.assertEqual(self.copy(self.v.enter), (3, set()))

    def test_esc_ends_it_with_nothing_selected(self):
        self.assertEqual(self.copy(self.v.cancel), (3, set()))

    def test_picked_after_starting_it_let_go_too(self):
        self.v.set_selection(set())
        self.v.run(C.CopyCmd)
        self.v.set_selection({self.line.id})
        self.v.enter()                              # (done selecting)
        type_in(self.v, "1,1", "1,3")
        self.v.enter()
        self.assertEqual(set(self.v.selection()), set())


if __name__ == "__main__":
    unittest.main()
