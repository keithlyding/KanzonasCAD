"""The light of an illuminated pushbutton or emergency stop, belonging to it (the owner, Dec 2
2026: "how do I link LT1001 to the E-Stop PB?"; a pilot light was always a device of its own,
needing a footprint of its own; then "add the illuminated pushbutton lamp as its own
release")."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import library_panel
from kanzonascad import missing_fp
from kanzonascad import panelwiring
from kanzonascad import model as M
from kanzonascad import symbols_iec
from kanzonascad import tags
from kanzonascad import where_used
from kanzonascad import xrefs

LAMPS = ("Pushbutton lamp", "Pushbutton lamp with color letter")


class PushbuttonLampTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.lib = self.win.library

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, attrs=None):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.lib.get("symbol", name), dict(attrs or {}))
        type_in(self.v, "%g,%g" % at)
        while self.v.cmd is not None:
            type_in(self.v, "")
        return [e for i, e in self.s.entities.items() if i not in before and
                isinstance(e, M.Insert)][0]

    def link(self, block, parent):
        with self.p.edit("belongs") as ed:
            ed.change(self.s, block.copy(attrs=tags.link_attrs(dict(block.attrs), parent)))
        return self.s.entities[block.id]

    def test_the_lamps_are_in_the_library(self):
        for name in LAMPS + ("Pushbutton lamp" + symbols_iec.SUFFIX,):
            d = self.lib.get("symbol", name)
            self.assertIsNotNone(d, name)
            self.assertEqual((d.role, d.contact, d.prefix), ("child", "LAMP", "PB"), name)
            self.assertEqual([p["name"] for p in d.pins], ["X1", "X2"], name)
        self.assertIn("COLOR", [a["attr"] for a in
                                self.lib.get("symbol", LAMPS[1]).attr_texts])
        # (an IEC project gets the IEC one in its place)
        self.assertEqual(symbols_iec.IEC_FOR.get("Pushbutton lamp" + symbols_iec.SUFFIX),
                         "Pushbutton lamp")

    def test_a_lamp_belongs_to_its_pushbutton(self):
        es = self.place("Emergency stop NC", (5.0, 8.0))
        lamp = self.link(self.place(LAMPS[1], (9.0, 6.0), {"COLOR": "R"}), es)
        es = self.s.entities[es.id]
        # its tag is the E-stop's, and it follows a new one
        self.assertEqual(lamp.attrs.get("TAG"), es.attrs.get("TAG"))
        self.assertEqual(lamp.attrs.get("PARENT"), es.attrs.get("DEV"))
        # listed under the E-stop as a lamp, not as a contact
        texts = [t for _x, _y, t, *_r in xrefs.live(self.p, self.s)]
        self.assertTrue(any(t.startswith("LAMP ") for t in texts), texts)
        self.assertFalse(any(t.startswith(("NO ", "NC ")) for t in texts), texts)
        self.assertEqual(where_used.role(lamp), "Lamp")
        # the pushbutton's footprint is its footprint: it isn't a device needing its own
        self.assertNotIn(lamp.id, [e.id for _s, e in missing_fp.find(self.p).missing])
        # panel wiring: its X1 and X2 are the pushbutton's, beside its own contact's pins
        w = panelwiring.wiring(self.p)
        u = w.by_key[("dev", es.attrs["DEV"])]
        self.assertIn(lamp.id, [e.id for _s, e in u.symbols])
        names = [pin.name for pin in w.pins(u)]
        self.assertIn("X1", names)
        self.assertIn("X2", names)

    def test_a_block_of_your_own_can_be_a_lamp(self):
        self.assertIn("LAMP", [k for k, _label in library_panel.CONTACT_LABELS])
        d = M.BlockDef("My lamp", "symbol", [M.Circle((0, 0), 0.1)],
                       [{"name": "X1", "pos": (-0.25, 0)}, {"name": "X2", "pos": (0.25, 0)}],
                       role="child", contact="LAMP", prefix="PB")
        self.assertEqual(M.BlockDef.from_dict(d.to_dict()).contact, "LAMP")


if __name__ == "__main__":
    unittest.main()
