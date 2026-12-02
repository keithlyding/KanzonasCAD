"""A strip's terminal number used twice is a duplicate, marked red and said, as a duplicate tag
is (the owner, Dec 2 2026: "I can duplicate terminal numbers on a TB in a schematic and I don't
get any kind of warning or alert")."""
import unittest

from tests.util import APP, window

from kanzonascad import dupes
from kanzonascad import model as M


class DuplicateTerminalsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.term = self.win.library.get("symbol", "Terminal")
        self.fp = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        self.panel = self.p.make_sheet("Panel", "panel")
        with self.p.edit("setup") as ed:
            ed.add_sheet(self.panel)
            ed.block(self.term)
            ed.block(self.fp)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, sheet, defn, at, tag, term):
        with self.p.edit("add") as ed:
            return ed.add(sheet, M.Insert(defn.name, at, 0.0, 1.0, False,
                                          {"TAG": tag, "TERM": term},
                                          self.p.blocks[defn.name], 0.1))

    def test_a_number_twice_on_a_strip(self):
        a = self.add(self.s, self.term, (2.0, 8.0), "TB901", "3")
        self.add(self.s, self.term, (2.0, 7.0), "TB901", "4")
        self.add(self.s, self.term, (2.0, 6.0), "TB902", "3")      # another strip: fine
        self.add(self.panel, self.fp, (2.0, 5.0), "TB901", "3")    # its footprint: fine
        self.assertEqual(dupes.terminals(self.p), {})
        b = self.add(self.s, self.term, (2.0, 5.0), "TB901", "3")
        got = dupes.terminals(self.p)
        self.assertEqual(list(got), ["TB901-3"])
        self.assertEqual({e.id for _s, e in got["TB901-3"]}, {a.id, b.id})
        self.assertIn("Duplicate terminal TB901-3", dupes.describe(
            self.p, {}, {}, terms=got))
        boxes = dupes.marks(self.p, self.s)
        self.assertIn(self.s.entities[a.id].bbox(), boxes)
        self.p.undo()
        self.assertEqual(dupes.terminals(self.p), {})

    def test_two_footprints_of_one_number(self):
        self.add(self.panel, self.fp, (2.0, 5.0), "TB901", "3")
        self.add(self.panel, self.fp, (3.0, 5.0), "TB901", "3")
        self.assertEqual(list(dupes.terminals(self.p)), ["TB901-3 (panel)"])

    def test_said_on_the_command_line(self):
        said = []
        self.win._say = lambda text, *_a: said.append(text)
        self.add(self.s, self.term, (2.0, 8.0), "TB901", "3")
        self.add(self.s, self.term, (2.0, 7.0), "TB901", "3")
        self.win._say_duplicates(self.v)
        self.assertTrue(any("Duplicate terminal TB901-3" in t for t in said), said)


if __name__ == "__main__":
    unittest.main()
