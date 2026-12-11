"""A device whose block has no tag prefix asks for one as it is placed, once (the owner, Dec 10
2026: an IO Link Master was placed with no tag; "Ask once, remember it"): the prefix typed is
kept in the project's copy of the block, so the device and the next ones are tagged with it
(IOL101, IOL102), in the step that places it; Enter places it with no tag, as before; Ground,
arrows and the like are not asked."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class TagPrefixAskedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        coil = self.win.library.get("symbol", "Relay coil")
        self.gadget = M.BlockDef.from_dict(dict(coil.to_dict(), name="IO Link Master",
                                                prefix="", role="device"))
        self.prompts = []
        self.v.promptChanged.connect(lambda text, *a: self.prompts.append(text))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, defn, at, *keys):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, defn, {})
        type_in(self.v, at, *keys)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.s.entities.items() if i not in before
                and isinstance(e, M.Insert)][0]

    def asked(self):
        return [t for t in self.prompts if "has no tag prefix" in t]

    def test_asked_once_and_kept(self):
        n = len(self.p.undo_stack)
        a = self.place(self.gadget, "3,5", "iol")
        self.assertEqual(len(self.asked()), 1)
        self.assertEqual(a.attrs.get("TAG"), "IOL101")
        self.assertEqual(self.p.blocks["IO Link Master"].prefix, "IOL")
        self.assertEqual(len(self.p.undo_stack), n + 1)           # (one step)
        b = self.place(self.gadget, "8,5")
        self.assertEqual(len(self.asked()), 1)                    # (not asked again)
        self.assertEqual(b.attrs.get("TAG"), "IOL102")
        self.p.undo()
        self.p.undo()
        self.assertFalse(self.p.blocks.get("IO Link Master") and
                         self.p.blocks["IO Link Master"].prefix)

    def test_enter_places_it_with_no_tag(self):
        a = self.place(self.gadget, "3,5")
        self.assertEqual(len(self.asked()), 1)
        self.assertFalse((a.attrs.get("TAG") or "").strip())
        self.assertFalse(self.p.blocks["IO Link Master"].prefix)

    def test_a_bad_prefix_asked_again(self):
        self.v.run(C.InsertCmd, self.gadget, {})
        type_in(self.v, "3,5", "1x")
        self.assertIsNotNone(self.v.cmd)
        type_in(self.v, "PNL")
        tags = [e.attrs.get("TAG") for e in self.s.inserts()]
        self.assertEqual(tags, ["PNL101"])

    def test_not_asked_for_ground_or_a_device_with_a_prefix(self):
        lib = self.win.library
        self.place(lib.get("symbol", "Relay coil"), "3,5")
        for name in ("Ground", "Source arrow"):
            if lib.get("symbol", name) is not None:
                self.v.run(C.InsertCmd, lib.get("symbol", name), {})
                type_in(self.v, "6,5")
                self.v.cancel()
        self.assertEqual(self.asked(), [])


if __name__ == "__main__":
    unittest.main()
