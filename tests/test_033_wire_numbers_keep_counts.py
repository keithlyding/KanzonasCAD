"""Wire numbers following their pages keep their counts when every page after a new one
moves up by one, as device tags do (the sweep, 0.33, seed 7208: a bill of materials grown by a
page moved every page after it up one, and page 15's 1510 became 1611, not 1610)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class KeepCountsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.pages = [self.p.sheets[0]] + [self.p.make_sheet("P%d" % i, "schematic")
                                          for i in (2, 3)]
        self.wires = {}
        with self.p.edit("x") as ed:
            for s in self.pages[1:]:
                ed.add_sheet(s)
            for s in self.pages:
                for y in (8.0, 6.0, 4.0):
                    w = ed.add(s, M.Wire([(1.0, y), (5.0, y)]))
                    self.wires.setdefault(s.id, []).append(w.id)
        # (the first two of each page's wires erased: each page's third keeps its 03, the
        # lowest free being 01)
        with self.p.edit("erase") as ed:
            for s in self.pages:
                for i in self.wires[s.id][:2]:
                    ed.remove(s, i)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def nums(self):
        return [s.entities[self.wires[s.id][2]].num for s in self.pages]

    def test_every_page_moved_up_keeps_its_counts(self):
        self.assertEqual(self.nums(), ["103", "203", "303"])
        with self.p.edit("Add sheet") as ed:
            ed.add_sheet(self.p.make_sheet("Before", "schematic"), 0)
        self.assertEqual(self.nums(), ["203", "303", "403"])
        self.p.undo()
        self.assertEqual(self.nums(), ["103", "203", "303"])

    def test_unlocked_number_of_count_00_not_kept(self):
        # (a typed 9000, read with two digits page 90's count 00, unlocked on page 2: never
        # 200, a count of 00, but the lowest free count; the sweep, 0.33, seed 7707: an
        # unlocked 9000 became 2100 on page 21)
        from kanzonascad import wirenums
        s = self.pages[1]
        wid = self.wires[s.id][2]
        with self.p.edit("Wire number") as ed:
            ed.change(s, s.entities[wid].copy(num="9000", num_lock=True))
        self.assertEqual(s.entities[wid].num, "9000")
        with self.p.edit("Unlock numbers") as ed:
            wirenums.set_locks(ed, s, [s.entities[wid]], False)
        self.assertEqual(s.entities[wid].num, "201")


if __name__ == "__main__":
    unittest.main()
