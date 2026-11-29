import os
import tempfile
import unittest

from tests.util import APP, window, type_in, NEAREST

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import tags


def devices(view):
    return sorted((e for e in view.sheet().entities.values() if tags.is_device(e)),
                  key=lambda e: e.attrs["TAG"])


class TagTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = False
        lib = self.win.library
        self.coil = lib.get("symbol", "Relay coil")
        self.motor_coil = lib.get("symbol", "Contactor coil")
        self.contact = lib.get("symbol", "Contact NO")
        self.ground = lib.get("symbol", "Ground")
        with self.v.project.edit("page 6") as ed:
            ed.sheet_meta(self.v.sheet(), number="6")

    def tearDown(self):
        for i in range(self.win.tabs.count()):
            p = self.win.tabs.widget(i).project
            p.saved_at = len(p.undo_stack)
        self.win.close()

    def place(self, defn, at, attrs=None):
        self.v.run(C.InsertCmd, defn, attrs or {})
        type_in(self.v, "%g,%g" % at)
        return [e for e in self.v.sheet().entities.values() if isinstance(e, M.Insert)][-1]

    def tag_of(self, ins):
        return self.v.sheet().entities[ins.id].attrs.get("TAG")

    def test_new_devices_number_themselves_by_page(self):
        a = self.place(self.coil, (2, 8))
        b = self.place(self.coil, (2, 7))
        m = self.place(self.motor_coil, (2, 6))
        self.assertEqual([self.tag_of(x) for x in (a, b, m)], ["CR601", "CR602", "M601"])
        self.assertTrue(a.attrs.get("DEV"))
        self.assertNotEqual(a.attrs["DEV"], b.attrs["DEV"])
        # a contact takes its device's tag (asked for: the nearest CR coil offered); a
        # symbol without a prefix gets no tag
        self.v.run(C.InsertCmd, self.contact, {})
        type_in(self.v, "5,8", NEAREST)
        got = [e for e in self.v.sheet().entities.values() if tags.is_child(e)][-1]
        self.assertEqual((got.attrs.get("TAG"), got.attrs.get("PARENT")),
                         ("CR601", a.attrs["DEV"]))
        self.assertEqual(self.place(self.ground, (5, 5)).attrs.get("TAG", ""), "")
        # deleting CR601 and its contact frees 01 for the next one (its contact left: below)
        with self.v.project.edit("del") as ed:
            ed.remove(self.v.sheet(), a.id)
            ed.remove(self.v.sheet(), got.id)
        self.assertEqual(self.tag_of(self.place(self.coil, (2, 5))), "CR601")

    def leftover(self):
        """CR601 placed with a contact, then erased by hand: the contact left, tagged CR601,
        with no device. Returns the contact."""
        a = self.place(self.coil, (2, 8))
        self.v.run(C.InsertCmd, self.contact, {})
        type_in(self.v, "5,8", NEAREST)
        c = [e for e in self.v.sheet().entities.values() if tags.is_child(e)][-1]
        self.assertEqual(c.attrs.get("PARENT"), a.attrs["DEV"])
        with self.v.project.edit("erased by hand") as ed:
            ed.remove(self.v.sheet(), a.id)
        return c

    def assert_left_alone(self, c):
        got = self.v.sheet().entities[c.id]
        self.assertEqual(got.attrs.get("TAG"), "CR601")
        self.assertNotIn(got.attrs.get("PARENT"), tags.devices(self.v.project))

    def test_a_new_device_skips_a_leftover_contacts_tag(self):
        # (the long battery, 0.30, seed 5252: an overload's contact F2502 left without it, the
        # next fuses given F2502 and the contact linked to them; the owner, Nov 2026: new
        # devices never take a leftover contact's tag)
        c = self.leftover()
        self.assertEqual(self.tag_of(self.place(self.coil, (2, 5))), "CR602")
        self.assert_left_alone(c)

    def test_typing_a_leftover_contacts_tag_links_it(self):
        c = self.leftover()
        b = self.place(self.coil, (2, 5))
        self.assertEqual(self.tag_of(b), "CR602")
        with self.v.project.edit("typed") as ed:
            ed.change(self.v.sheet(), self.v.sheet().entities[b.id].copy(
                attrs=dict(b.attrs, TAG="CR601", TAG_LOCK="1")))
        self.assertEqual(self.v.sheet().entities[c.id].attrs.get("PARENT"), b.attrs["DEV"])
        # and placed with that tag typed
        with self.v.project.edit("erased again") as ed:
            ed.remove(self.v.sheet(), b.id)
        self.assert_left_alone(c)
        d = self.place(self.coil, (2, 3), {"TAG": "CR601", "TAG_LOCK": "1"})
        self.assertEqual(self.v.sheet().entities[c.id].attrs.get("PARENT"), d.attrs["DEV"])

    def test_the_batterys_check(self):
        # (BC.leftovers_not_taken: a device given a leftover's tag, unlocked, as numbering did
        # before the fix, is caught; typed, locked, it isn't)
        from tests import battery_checks as BC
        c = self.leftover()
        b = self.place(self.coil, (2, 5))
        p, s = self.v.project, self.v.sheet()
        self.assertEqual(BC.leftovers_not_taken(p, p.undo_stack[-1]), 0)
        with p.edit("as numbering did") as ed:
            ed.change(s, s.entities[b.id].copy(attrs=dict(b.attrs, TAG="CR601")))
        self.assertEqual(s.entities[c.id].attrs.get("PARENT"), b.attrs["DEV"])
        with self.assertRaises(AssertionError):
            BC.leftovers_not_taken(p, p.undo_stack[-1])
        p.undo()
        with p.edit("typed") as ed:
            ed.change(s, s.entities[b.id].copy(attrs=dict(b.attrs, TAG="CR601", TAG_LOCK="1")))
        self.assertEqual(BC.leftovers_not_taken(p, p.undo_stack[-1]), 1)

    def test_numbering_skips_a_leftover_contacts_tag(self):
        c = self.leftover()
        b = self.place(self.coil, (2, 5))
        # Renumber sheet, Update numbers (only fix), a copy
        self.win.renumber_sheet()
        self.assertEqual(self.tag_of(b), "CR602")
        with self.v.project.edit("untagged") as ed:
            ed.change(self.v.sheet(), self.v.sheet().entities[b.id].copy(
                attrs={"DEV": b.attrs["DEV"]}))
        with self.v.project.edit("fix") as ed:
            tags.fix_sheet(ed, self.v.project, self.v.sheet())
        self.assertEqual(self.tag_of(b), "CR602")
        self.v.set_selection({b.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "0,0", "@2,0", "")
        self.assertEqual([d.attrs["TAG"] for d in devices(self.v)], ["CR602", "CR603"])
        self.assert_left_alone(c)

    def test_a_page_renumbered_skips_a_leftover_contacts_tag(self):
        # CR701 left on page 7 (its contact there); page 6's CR601 becomes CR702 with page 7
        c = self.leftover()
        with self.v.project.edit("page 7") as ed:
            ed.sheet_meta(self.v.sheet(), number="7")
        self.assertEqual(self.v.sheet().entities[c.id].attrs.get("TAG"), "CR601")
        p = self.v.project
        s2 = p.make_sheet("Two")
        with p.edit("second") as ed:
            ed.add_sheet(s2, 1)
            ed.sheet_meta(s2, number="6")
            ed.change(self.v.sheet(), self.v.sheet().entities[c.id].copy(
                attrs=dict(c.attrs, TAG="CR701")))
        self.v.show_sheet(s2.id)
        b = self.place(self.coil, (2, 5))
        self.assertEqual(self.tag_of(b), "CR601")
        with p.edit("page 7") as ed:
            ed.sheet_meta(s2, number="7")
            ed.sheet_meta(p.sheets[0], number="8")
        self.assertEqual(self.tag_of(b), "CR702")
        got = p.sheets[0].entities[c.id]
        self.assertEqual(got.attrs.get("TAG"), "CR701")
        self.assertNotIn(got.attrs.get("PARENT"), tags.devices(p))

    def test_a_linked_contact_still_doesnt_count(self):
        # (its tag is its device's: CR601 renumbered on its own is CR601 again, not CR602)
        a = self.place(self.coil, (2, 8))
        self.v.run(C.InsertCmd, self.contact, {})
        type_in(self.v, "5,8", NEAREST)
        self.win.renumber_sheet()
        self.win.renumber_sheet()
        self.assertEqual(self.tag_of(a), "CR601")
        self.assertEqual(tags.used_counts(self.v.project, "CR", "6", skip={a.id},
                                          on=self.v.sheet()), set())

    def test_a_leftover_footprints_tag_is_skipped(self):
        p = self.v.project
        a = self.place(self.coil, (2, 8))
        fp = self.win.library.get("footprint",
                                  sorted(self.win.library.blocks("footprint")[0])[0])
        panel = p.make_sheet("Panel")
        panel.kind = "panel"
        with p.edit("footprint") as ed:
            ed.add_sheet(panel, 1)
            ed.block(fp)
            ed.add(panel, M.Insert(fp.name, (3, 3), defn=p.blocks[fp.name],
                                   attrs=tags.link_footprint({}, a)))
            ed.remove(self.v.sheet(), a.id)
        self.assertEqual(tags.used_counts(p, "CR", "6"), {1})
        self.assertEqual(self.tag_of(self.place(self.coil, (2, 5))), "CR602")

    def test_copies_get_their_own_tag_and_id(self):
        a = self.place(self.coil, (2, 8))
        self.v.set_selection({a.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "0,0", "@2,0", "")
        ds = devices(self.v)
        self.assertEqual([d.attrs["TAG"] for d in ds], ["CR601", "CR602"])
        self.assertNotEqual(ds[0].attrs["DEV"], ds[1].attrs["DEV"])
        # pasted onto page 7: CR701
        self.v.set_selection({a.id})
        self.assertTrue(self.win.copy_clip())
        self.win.add_sheet()
        self.assertEqual(self.v.project.sheet_number(self.v.sheet()), "2")
        with self.v.project.edit("page 7") as ed:
            ed.sheet_meta(self.v.sheet(), number="7")
        self.win.paste()
        type_in(self.v, "3,3")
        self.assertEqual([d.attrs["TAG"] for d in devices(self.v)], ["CR701"])

    def test_tags_follow_their_page_number(self):
        a = self.place(self.coil, (2, 8))
        locked = self.place(self.coil, (2, 7), {"TAG": "CR699", "TAG_LOCK": "1"})
        with self.v.project.edit("page 9") as ed:
            ed.sheet_meta(self.v.sheet(), number="9")
        self.assertEqual(self.tag_of(a), "CR901")
        self.assertEqual(self.tag_of(locked), "CR699")         # locked: as typed
        self.v.project.undo()
        self.assertEqual(self.tag_of(a), "CR601")
        # moving sheets changes automatic page numbers: tags follow
        p = self.v.project
        with p.edit("number by position") as ed:
            ed.sheet_meta(p.sheets[0], number=None)
        with p.edit("new first sheet") as ed:
            ed.add_sheet(p.make_sheet("Front"), 0)
        self.assertEqual(p.sheet_number(self.v.sheet()), "2")
        self.assertEqual(self.tag_of(a), "CR201")

    def test_renumber_sheet_in_order_skipping_locked(self):
        v = self.v
        right = self.place(self.coil, (10, 9))       # zone row A, far right
        left = self.place(self.coil, (2, 9))         # row A, left
        low = self.place(self.coil, (2, 3))          # lower row, left
        keep = self.place(self.coil, (6, 6), {"TAG": "CR601", "TAG_LOCK": "1"})
        self.win.renumber_sheet()
        # across then down: left, right (row A), then low; 01 is locked, so 02, 03, 04
        self.assertEqual([self.tag_of(x) for x in (left, right, low, keep)],
                         ["CR602", "CR603", "CR604", "CR601"])
        with v.project.edit("order") as ed:
            ed.sheet_meta(v.sheet(), number_order="down")
        self.win.renumber_sheet()
        # down then across: left column first (left, low), then right
        self.assertEqual([self.tag_of(x) for x in (left, low, right)],
                         ["CR602", "CR603", "CR604"])
        v.project.undo()
        self.assertEqual(self.tag_of(low), "CR604")

    def test_untagged_devices_from_before_get_numbers(self):
        old = self.place(self.coil, (2, 8))
        with self.v.project.edit("as in 0.3") as ed:     # a device placed before tags existed
            ed.change(self.v.sheet(), old.copy(attrs={}))
        self.assertEqual(self.v.sheet().entities[old.id].tag_text().text, "CR?")
        self.win.renumber_sheet()
        self.assertEqual(self.tag_of(old), "CR601")
        self.assertTrue(self.v.sheet().entities[old.id].attrs.get("DEV"))


class LibraryDeleteTest(unittest.TestCase):
    def test_placed_blocks_survive_deleting_their_library_source(self):
        from kanzonascad.library import Library
        lib = Library(tempfile.mkdtemp())
        mine = M.BlockDef("My relay", "symbol", [M.Circle((0, 0), 0.2)],
                          [{"name": "A1", "pos": (-0.25, 0)}], (0, 0.3), prefix="CR",
                          role="parent")
        lib.save_block(mine)
        p = M.Project.new()
        with p.edit("insert") as ed:
            ed.block(lib.get("symbol", "My relay"))
            ed.add(p.sheets[0], M.Insert("My relay", (3, 3), defn=p.blocks["My relay"]))
        path = os.path.join(tempfile.mkdtemp(), "p.kzcad")
        p.save(path)
        self.assertTrue(lib.delete_block("symbol", "My relay"))
        self.assertIsNone(lib.get("symbol", "My relay"))
        q = M.Project.load(path)
        ins = list(q.sheets[0].entities.values())[0]
        self.assertIsNotNone(ins.defn)
        self.assertEqual(ins.defn.entities[0].radius, 0.2)
        self.assertEqual(ins.pin_points()[0][1], (2.75, 3.0))
