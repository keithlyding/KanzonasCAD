"""A block's role or tag prefix changed (Properties...) links its copies at once (the owner,
Dec 12 2026: "Why aren't my IOL devices linking?"): IO Link Master Power was set as a contact
of another device and IO Link Master as having contacts elsewhere, with no tag prefix, so no
device had the masters' tags. Set the right way round, nothing linked until some other change
to the drawing."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags as T


class BlockRoleLinksTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        coil = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("blocks") as ed:
            d = M.ensure_block(ed, self.p, coil)
        base = d.to_dict()
        # (as the owner's project had them: the power symbol a contact with the prefix, the
        # master having contacts elsewhere with none)
        self.power = M.BlockDef.from_dict(dict(base, name="Master Power", role="child",
                                               prefix="IOL"))
        self.master = M.BlockDef.from_dict(dict(base, name="Master", role="parent", prefix=""))
        self.other = self.p.make_sheet("Ports")
        with self.p.edit("placed") as ed:
            ed.block(self.power)
            ed.block(self.master)
            ed.add_sheet(self.other)
            self.pw = ed.add(self.s, M.Insert("Master Power", (3.0, 5.0),
                                              defn=self.p.blocks["Master Power"],
                                              attrs={"TAG": "IOL101", "DEV": "a1b2c3d4e5f6"}))
            self.ms = ed.add(self.other, M.Insert("Master", (3.0, 5.0),
                                                  defn=self.p.blocks["Master"],
                                                  attrs={"TAG": "IOL101"}))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_roles_set_right_link_the_contact_at_once(self):
        self.assertIsNone(self.other.entities[self.ms.id].attrs.get("PARENT"))
        power = M.BlockDef.from_dict(dict(self.p.blocks["Master Power"].to_dict(),
                                          role="parent"))
        master = M.BlockDef.from_dict(dict(self.p.blocks["Master"].to_dict(), role="child",
                                           prefix="IOL"))
        with self.p.edit("Properties") as ed:
            ed.block(power)
            ed.block(master)
        got = self.other.entities[self.ms.id]
        self.assertTrue(T.is_device(self.s.entities[self.pw.id]))
        self.assertEqual(got.attrs.get("PARENT"), "a1b2c3d4e5f6")
        self.p.undo()
        self.assertIsNone(self.other.entities[self.ms.id].attrs.get("PARENT"))


if __name__ == "__main__":
    unittest.main()
