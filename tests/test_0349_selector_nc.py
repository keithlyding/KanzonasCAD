"""Selector switch 2-position NC (the owner, Dec 2026: a selector switch's NC contact block,
placed on its own, showed SS? and couldn't be tagged; asked for a switch of its own drawn
normally closed): a device of the library, tagged by itself as the NO one is."""
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import symbols_iec as IEC
from kanzonascad.library import Library


class SelectorNCLibraryTest(unittest.TestCase):
    def setUp(self):
        self.syms = Library(tempfile.mkdtemp()).builtins("symbol")

    def test_a_device_of_its_own_drawn_closed(self):
        nc = self.syms["Selector switch 2-position NC"]
        no = self.syms["Selector switch 2-position"]
        self.assertEqual(nc.category, "JIC/Pushbuttons and switches")
        self.assertEqual((nc.role, nc.contact, nc.prefix), ("parent", "NC", "SS"))
        self.assertEqual((no.role, no.contact, no.prefix), ("parent", "NO", "SS"))
        self.assertEqual([p["name"] for p in nc.pins], [p["name"] for p in no.pins])
        self.assertEqual([p["pos"] for p in nc.pins], [p["pos"] for p in no.pins])
        self.assertNotEqual([e.to_dict() for e in nc.entities],
                            [e.to_dict() for e in no.entities])

    def test_its_iec_counterpart(self):
        self.assertEqual(IEC.IEC_FOR.get("Selector switch 2-position NC (IEC)"),
                         "Selector switch 2-position NC")
        b = self.syms["Selector switch 2-position NC (IEC)"]
        self.assertEqual((b.role, b.contact, b.prefix), ("parent", "NC", "SS"))


class SelectorNCPlacedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, *more):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", name), {})
        type_in(self.v, at, *more)
        self.assertIsNone(self.v.cmd)
        return [e for e in self.s.inserts() if e.defn is not None and e.defn.name == name][-1]

    def test_tagged_by_itself_and_a_block_belongs_to_it(self):
        a = self.place("Selector switch 2-position NC", "4,8")
        b = self.place("Selector switch 2-position NC", "8,8")
        ta, tb = a.attrs.get("TAG", ""), b.attrs.get("TAG", "")
        self.assertRegex(ta, r"^SS\d+$")
        self.assertRegex(tb, r"^SS\d+$")
        self.assertNotEqual(ta, tb)
        # (a contact block placed by it is offered it, and takes its tag)
        blk = self.place("Selector switch contact NO", "8,6", tb)
        self.assertEqual(blk.attrs.get("TAG"), tb)


if __name__ == "__main__":
    unittest.main()
