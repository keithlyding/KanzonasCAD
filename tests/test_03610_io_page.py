"""Wires numbered by their PLC address (the owner, Dec 11 2026): the page of the module's point
in front, 6-O:7/4 ("some way of knowing what page it was on"; Project properties, "...with the
page in front", on to start), and an analog channel with both its voltage and current
terminals wired numbers them with V and I after the address (O:7/4V, O:7/4I: "Letters V and
I"); a return (RTN) keeps a page number."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums


class IoPageTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        self.lib = self.win.library

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, block, at, attrs):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.lib.get("symbol", block), attrs)
        type_in(self.v, at)
        self.v.cancel()
        return next(e for i, e in self.s.entities.items()
                    if i not in before and isinstance(e, M.Insert))

    def wire_to(self, mod, pin, run=-2.0):
        q = dict(mod.pin_points())[pin]
        with self.p.edit("wire") as ed:
            w = ed.add(self.s, M.Wire([q, (q[0] - run, q[1]), (q[0] - run, q[1] + 0.1)]))
        return w.id

    def num(self, wid):
        return self.s.entities[wid].num

    def io_on(self, **more):
        with self.p.edit("settings") as ed:
            ed.project_settings(dict({"wire_numbers_io": True}, **more))

    def test_the_page_in_front(self):
        of8 = self.place("1756-OF8 module", "20,9", {"SLOT": "7"})
        w = self.wire_to(of8, "2")                          # (VOUT-4 alone)
        self.io_on()
        pg = self.p.sheet_number(self.s)
        self.assertEqual(self.num(w), "%s-O:7/4" % pg)
        with self.p.edit("settings") as ed:
            ed.project_settings({"wire_numbers_io_page": False})
        self.assertEqual(self.num(w), "O:7/4")

    def test_a_channels_voltage_and_current_wires_take_v_and_i(self):
        of8 = self.place("1756-OF8 module", "20,9", {"SLOT": "7"})
        v4, i4 = self.wire_to(of8, "2"), self.wire_to(of8, "4")     # (VOUT-4, IOUT-4)
        i0 = self.wire_to(of8, "3")                                 # (IOUT-0 alone)
        rtn = self.wire_to(of8, "5")                                # (RTN)
        self.io_on(wire_numbers_io_page=False)
        self.assertEqual((self.num(v4), self.num(i4), self.num(i0)),
                         ("O:7/4V", "O:7/4I", "O:7/0"))
        self.assertTrue(wirenums.split(self.num(rtn), wirenums.digits(self.p)),
                        self.num(rtn))                              # (a page number)
        with self.p.edit("settings") as ed:
            ed.project_settings({"wire_numbers_io_page": True})
        pg = self.p.sheet_number(self.s)
        self.assertEqual((self.num(v4), self.num(i4)), ("%s-O:7/4V" % pg, "%s-O:7/4I" % pg))

    def test_the_setting_on_to_start_and_kept(self):
        self.assertTrue(wirenums.io_page(self.p))
        self.io_on(wire_numbers_io_page=False)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertFalse(wirenums.io_page(q))


if __name__ == "__main__":
    unittest.main()
