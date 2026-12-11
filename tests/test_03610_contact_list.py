"""Belongs to's List shows each device's contacts (the owner, Dec 10 2026: "how bout giving
me a list of contacts to choose from"): beside a coil, its NO and NC contacts with their pin
numbers and where they are, or "none", so one with a spare can be picked; picking it links
the contact to it."""
import unittest

from tests.test_0369_terminal_paste_contacts import Base

from kanzonascad import commands as C
from kanzonascad import tags
from tests.util import type_in


class ContactListTest(Base):
    def test_the_list_shows_each_devices_contacts(self):
        coils = [self.insert("Relay coil", (3.0, 9.0 - i))[0] for i in range(2)]
        t0, t1 = coils[0].attrs["TAG"], coils[1].attrs["TAG"]
        (no,) = self.insert("Contact NO", (12.0, 9.0), t0)
        s = self.v.sheet()
        no = s.entities[no.id]
        pins = "-".join(no.pin_number(pp["name"]) for pp in no.defn.pins)
        where = self.p.zone_text(s, no.pos[0], no.pos[1])
        shown = {}

        def pick(title, text, rows):
            shown["rows"] = rows
            return next(i for i, r in enumerate(rows) if r.startswith(t0 + " "))
        self.win._pick_row = pick
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Contact NO"), {})
        type_in(self.v, "12,7")
        type_in(self.v, "L")
        row0 = next(r for r in shown["rows"] if r.startswith(t0 + " "))
        row1 = next(r for r in shown["rows"] if r.startswith(t1 + " "))
        self.assertIn("NO: %s at %s" % (pins, where), row0)
        self.assertIn("NC: none", row0)
        self.assertIn("NO: none   NC: none", row1)
        # (picked from the list: the coil that already has an NO, a second NO on it)
        got = [e for e in s.inserts() if e.attrs.get("PARENT") == coils[0].attrs["DEV"]]
        self.assertEqual(len(got), 2)

    def test_contacts_text(self):
        self.assertEqual(tags.contacts_text([]), "NO: none   NC: none")
        self.assertEqual(tags.contacts_text([("NO", "13-14", "6-F3"), ("NC", "21-22", "7-A1"),
                                             ("NO", "23-24", "6-G3")]),
                         "NO: 13-14 at 6-F3, 23-24 at 6-G3   NC: 21-22 at 7-A1")


if __name__ == "__main__":
    unittest.main()
