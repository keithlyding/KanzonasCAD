"""Contact blocks on the bill of materials (the owner, Dec 15 2026: "If I have an e-stop with
multiple contact blocks attached to it, I need to know which ones I need to buy"; asked:
grouped by catalog number, and saying what they go on): a contact with a catalog number is a
part, counted by its device, one part per so many contacts (an auxiliary block with 1 N.O. and
1 N.C. is one part); a contact block placed takes the last one's part; Check project lists
contact blocks with no catalog number."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import bom, checks, fileio
from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import tags
from kanzonascad.allen_bradley import ab_parts
from kanzonascad.library import Part


def pb():
    return M.BlockDef("PB", "symbol", [M.Circle((0, 0), 0.1)],
                      [{"name": "1", "pos": (-0.1, 0)}, {"name": "2", "pos": (0.1, 0)}],
                      prefix="PB", role="parent")


def block(contact):
    return M.BlockDef("PB " + contact, "symbol", [M.Line((0, 0), (0.2, 0))], prefix="PB",
                      role="child", contact=contact)


def coil():
    return M.BlockDef("Coil", "symbol", [M.Circle((0, 0), 0.1)], prefix="M", role="parent")


def relay_contact(contact):
    return M.BlockDef("M " + contact, "symbol", [M.Line((0, 0), (0.2, 0))], prefix="M",
                      role="child", contact=contact)


AB = "Allen-Bradley"


class ContactPartsTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("blocks") as ed:
            for d in (pb(), block("NO"), block("NC"), coil(), relay_contact("NO"),
                      relay_contact("NC")):
                ed.block(d)
        self.n = 0

    def dev(self, block_name, tag, cat=""):
        self.n += 1
        a = {"TAG": tag, "DEV": "d%d" % self.n}
        if cat:
            a.update(MFR=AB, CAT=cat)
        with self.p.edit("dev") as ed:
            ed.add(self.s, M.Insert(block_name, (self.n, 1), attrs=a,
                                    defn=self.p.blocks[block_name]))
        return a["DEV"]

    def contact(self, block_name, tag, parent=None, cat="", **more):
        a = {"TAG": tag}
        if parent:
            a["PARENT"] = parent
        if cat:
            a.update(MFR=AB, CAT=cat)
        a.update(more)
        with self.p.edit("contact") as ed:
            ed.add(self.s, M.Insert(block_name, (1, 2), attrs=a, defn=self.p.blocks[block_name]))

    def line(self, cat):
        got = [g for g in bom.rows(self.p) if g["cat"] == cat]
        self.assertEqual(len(got), 1, [g["cat"] for g in bom.rows(self.p)])
        return got[0]

    def test_an_estop_with_three_blocks(self):
        d = self.dev("PB", "PB1", "800FM-MT44")
        self.contact("PB NC", "PB1", d, "800F-X01")
        self.contact("PB NO", "PB1", d, "800F-X10")
        self.contact("PB NO", "PB1", d, "800F-X10")
        self.assertEqual(self.line("800FM-MT44")["qty"], 1)
        nc, no = self.line("800F-X01"), self.line("800F-X10")
        self.assertEqual((nc["qty"], nc["tags"]), (1, ["PB1"]))
        self.assertEqual((no["qty"], no["tags"]), (2, ["PB1", "PB1"]))
        # (what they go on, the operator's catalog number)
        self.assertIn("for 800fm-mt44", no["desc"].lower())
        self.assertEqual(sum(g["qty"] for g in bom.rows(self.p)), 4)

    def test_one_line_per_catalog_number_across_operators(self):
        a = self.dev("PB", "PB1", "800FM-MT44")
        b = self.dev("PB", "PB2", "800FM-F3")
        self.contact("PB NO", "PB1", a, "800F-X10")
        self.contact("PB NO", "PB2", b, "800F-X10")
        self.contact("PB NO", "PB2", b, "800F-X10")
        no = self.line("800F-X10")
        self.assertEqual((no["qty"], no["tags"]), (3, ["PB1", "PB2", "PB2"]))
        self.assertIn("for 800fm-f3, 800fm-mt44", no["desc"].lower())

    def test_a_block_of_two_contacts_is_one_part(self):
        # (100-FA11: 1 N.O. and 1 N.C. in one block; placed from the part, it says so)
        fa11 = Part(manufacturer=AB, catalog="100-FA11", contacts="2").attrs()
        self.assertEqual(fa11["CONTACTS"], "2|100-FA11")
        m1 = self.dev("Coil", "M1", "100-C09D10")
        self.contact("M NO", "M1", m1, "100-FA11", CONTACTS=fa11["CONTACTS"])
        self.contact("M NC", "M1", m1, "100-FA11", CONTACTS=fa11["CONTACTS"])
        self.assertEqual(self.line("100-FA11")["qty"], 1)
        # (a third: a second block)
        self.contact("M NO", "M1", m1, "100-FA11", CONTACTS=fa11["CONTACTS"])
        self.assertEqual(self.line("100-FA11")["qty"], 2)
        # (each device its own blocks: M2's one contact is a block of its own)
        m2 = self.dev("Coil", "M2", "100-C09D10")
        self.contact("M NO", "M2", m2, "100-FA11", CONTACTS=fa11["CONTACTS"])
        self.assertEqual(self.line("100-FA11")["qty"], 3)

    def test_contacts_per_part_only_for_its_own_catalog_number(self):
        # (its catalog number typed over since: each contact a part, not the old part's count)
        m1 = self.dev("Coil", "M1", "100-C09D10")
        self.contact("M NO", "M1", m1, "100-FA20", CONTACTS="2|100-FA11")
        self.contact("M NO", "M1", m1, "100-FA20", CONTACTS="2|100-FA11")
        self.assertEqual(self.line("100-FA20")["qty"], 2)
        self.assertEqual(bom.per_part({"CONTACTS": "2|100-fa11"}, "100-FA11"), 2)
        self.assertEqual(bom.per_part({"CONTACTS": "x|100-FA11"}, "100-FA11"), 1)
        self.assertEqual(bom.per_part({}, "100-FA11"), 1)

    def test_contacts_with_no_catalog_number_are_their_devices(self):
        cr = self.dev("Coil", "CR1", "700-HA32A1")
        self.contact("M NO", "CR1", cr)
        self.contact("M NC", "CR1", cr)
        self.assertEqual([(g["qty"], g["cat"]) for g in bom.rows(self.p)],
                         [(1, "700-HA32A1")])

    def test_a_block_not_yet_linked_is_listed_by_its_tag(self):
        self.contact("PB NO", "PB7", cat="800F-X10")
        no = self.line("800F-X10")
        self.assertEqual((no["qty"], no["tags"]), (1, ["PB7"]))
        self.assertNotIn("for ", no["desc"])
        # (one still waiting for its number: counted, no tag)
        self.contact("PB NO", "PB?", cat="800F-X10")
        self.assertEqual((self.line("800F-X10")["qty"], self.line("800F-X10")["tags"]),
                         (2, ["PB7"]))

    def test_the_operator_with_no_catalog_number_is_named_by_its_description(self):
        d = self.dev("PB", "PB1")
        with self.p.edit("desc") as ed:
            e = next(x for x in self.s.inserts() if x.attrs.get("DEV") == d)
            ed.change(self.s, e.copy(attrs=dict(e.attrs, DESC="Emergency stop")))
        self.contact("PB NO", "PB1", d, "800F-X10")
        self.assertIn("for emergency stop", self.line("800F-X10")["desc"].lower())

    def test_the_operators_catalog_number_on_its_footprint_only(self):
        # (the owner's E-stop, Dec 16 2026: 800T on its panel footprint, none on the schematic;
        # its contact blocks were "for E-Stop" beside its own line, 800T)
        d = self.dev("PB", "PB1")
        with self.p.edit("desc and footprint") as ed:
            e = next(x for x in self.s.inserts() if x.attrs.get("DEV") == d)
            ed.change(self.s, e.copy(attrs=dict(e.attrs, DESC="E-Stop")))
            ed.block(M.BlockDef("PB footprint", "footprint", [M.Circle((0, 0), 0.5)]))
            ed.add(self.s, M.Insert("PB footprint", (8, 8), attrs={
                "TAG": "PB1", "PARENT": d, "MFR": AB, "CAT": "800T-FXT6A5"},
                defn=self.p.blocks["PB footprint"]))
        self.contact("PB NC", "PB1", d, "800T-XD2")
        self.contact("PB NC", "PB1", d, "800T-XD2")
        self.assertEqual(self.line("800T-FXT6A5")["tags"], ["PB1"])
        got = self.line("800T-XD2")
        self.assertEqual(got["qty"], 2)
        self.assertIn("for 800t-fxt6a5", got["desc"].lower())
        self.assertNotIn("e-stop", got["desc"].lower())

    def test_check_project_lists_blocks_without_a_catalog_number(self):
        d = self.dev("PB", "PB1", "800FM-MT44")
        self.contact("PB NO", "PB1", d)
        self.contact("PB NC", "PB1", d, "800F-X01")
        cr = self.dev("Coil", "CR1", "700-HA32A1")
        self.contact("M NO", "CR1", cr)                    # (a relay's: the relay's)
        got = [x.text for x in checks.run(self.p) if x.check == "no_catalog"]
        self.assertEqual(got, ["Contact block (NO) of PB1 has no catalog number"])

    def test_kept_in_the_file_and_not_written_to_dxf(self):
        m1 = self.dev("Coil", "M1", "100-C09D10")
        self.contact("M NO", "M1", m1, "100-FA11", CONTACTS="2|100-FA11")
        self.contact("M NC", "M1", m1, "100-FA11", CONTACTS="2|100-FA11")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.kcad")
            self.p.save(path)
            back = M.Project.load(path)
        self.assertEqual([(g["qty"], g["cat"]) for g in bom.rows(back)],
                         [(1, "100-C09D10"), (1, "100-FA11")])
        self.assertIn("CONTACTS", fileio._INTERNAL)
        self.assertIn("CONTACTS", M._NOT_SHOWN)

    def test_parts_say_how_many_contacts(self):
        got = {p.catalog: p.per_part() for p in ab_parts()}
        self.assertEqual((got["100-FA11"], got["100-FA20"], got["140M-C-AFA11"],
                          got["800F-X10"]), (2, 2, 2, 1))
        p = Part.from_dict(Part(catalog="X", contacts="3").to_dict())
        self.assertEqual((p.per_part(), p.attrs()["CONTACTS"]), (3, "3|X"))
        self.assertNotIn("CONTACTS", Part(catalog="Y").attrs())


class PlacedBlockTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.lib = self.win.library
        self.said = []
        self.v.messaged.connect(self.said.append)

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

    def test_a_block_takes_the_last_ones_part(self):
        first = self.place("Pushbutton contact NO", (5.0, 7.0))
        self.assertFalse(first.attrs.get("CAT"))
        self.assertIn("no catalog number", " ".join(self.said))
        part = Part(manufacturer=AB, catalog="800F-X10", description="Contact block, 1 N.O.")
        second = self.place("Pushbutton contact NO", (5.0, 6.0), part.attrs())
        self.assertEqual(second.attrs["CAT"], "800F-X10")
        third = self.place("Pushbutton contact NO", (5.0, 5.0))
        self.assertEqual((third.attrs.get("MFR"), third.attrs.get("CAT"),
                          third.attrs.get("DESC")), (AB, "800F-X10", "Contact block, 1 N.O."))
        self.assertIn("800F-X10, as the last one", " ".join(self.said))
        # (an NC block: its own kind's, none yet)
        nc = self.place("Pushbutton contact NC", (5.0, 4.0))
        self.assertFalse(nc.attrs.get("CAT"))
        self.assertEqual(tags.last_contact_part(self.p, "Pushbutton contact NC"), None)


if __name__ == "__main__":
    unittest.main()
