"""A terminal block's footprint typed as a strip's terminal (CR985-3) is that strip's, even
when another device has the strip's tag too (the long battery, 0.38, seed 10804: a
Disconnector and a Terminal strip both tagged CR985; the footprint was placed linked to none,
with "No Terminal strip is tagged CR985")."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import panelwiring, strips


class StripSharedTagTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        strip = lib.get("symbol", "Terminal strip")
        other = lib.get("symbol", "Disconnector 3-pole (IEC)")
        with self.p.edit("devices") as ed:
            ed.block(other)
            ed.block(strip)
            # (the other device first: found first by its tag)
            self.dis = ed.add(self.s, M.Insert(other.name, (2.0, 8.0), 0.0, 1.0, False,
                                               {"TAG": "CR985", "DEV": "dis1"},
                                               self.p.blocks[other.name],
                                               0.1))
            self.strip = ed.add(self.s, M.Insert(strip.name, (6.0, 8.0), 0.0, 1.0, False,
                                                 {"TAG": "CR985", "DEV": "tb1"},
                                                 self.p.blocks[strip.name],
                                                 0.1))
        self.fp = next(d for _n, d in sorted(lib.blocks("footprint")[0].items())
                       if panelwiring.terminal_block(d))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_the_strip_is_found_by_its_tag(self):
        self.assertIs(strips.strip_named(self.p, "cr985 ").id, self.strip.id)

    def test_a_footprint_typed_as_its_terminal(self):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.fp, {})
        self.v.input_text("10,3")
        self.assertIsNotNone(self.v.cmd and self.v.cmd.pending)
        self.v.input_text("CR985-3")
        new = [e for i, e in self.s.entities.items() if i not in before]
        self.assertEqual(len(new), 1)
        dev = self.s.entities[self.strip.id].attrs["DEV"]
        self.assertEqual((new[0].attrs.get("PARENT"), new[0].attrs.get("TERM")), (dev, "3"))


if __name__ == "__main__":
    unittest.main()
