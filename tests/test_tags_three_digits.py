"""Tags past 99 devices of a letter on a page (the owner, Nov 2026). Two digits end at 99: the
100th CR of page 1 was CR1100, read back as page 11's count 00, so every one after it was
CR1100 too, and Renumber sheet gave page 1 the tags of page 11's devices (CR1101...). Now
numbering never gives such a tag: the device is left CR? and the window asks, once for the
whole edit, whether to switch the project to three-digit counts (CR1001; page 10, CR10001).
Yes retags every device numbering gave, its page and count kept, in one Undo step of its own;
No leaves CR? and says so on the command line. Project properties, Schematic, Tag count digits
switches it too (and back, while every count fits two digits). Past 999 with three digits it
asks the same for four (CR10001; the owner, Nov 30 2026), and with four it only says so."""

import unittest
from collections import Counter
from unittest import mock

from PySide6.QtWidgets import QComboBox, QDialog, QMessageBox

from tests.util import window, type_in, NEAREST

from kanzonascad import commands as C
from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import tags


class SplitMakeTest(unittest.TestCase):
    def test_widths(self):
        self.assertEqual(tags.make("CR", "1", 5), "CR105")
        self.assertEqual(tags.make("CR", "1", 5, 3), "CR1005")
        self.assertEqual(tags.make("CR", "10", 1, 3), "CR10001")
        self.assertEqual(tags.split("CR1005", "CR", 3), ("1", 5))
        self.assertEqual(tags.split("CR10001", "CR", 3), ("10", 1))
        # (no page: a Roman page's count, 0.36.1; kept as typed on a numbered page)
        self.assertEqual(tags.split("CR105", "CR", 3), ("", 105))
        self.assertTrue(tags.typed_short(tags.split("CR105", "CR", 3), "1"))
        # (why two digits can't go past 99: CR1100 is page 11's)
        self.assertEqual(tags.split("CR1100", "CR"), ("11", 0))

    def test_give_never_past_the_digits(self):
        p = M.Project.new()
        self.assertEqual(tags.give(p, "CR", "1", 99), "CR199")
        self.assertEqual(p.tags_full, set())
        self.assertEqual(tags.give(p, "CR", "1", 100), "")
        self.assertEqual(p.tags_full, {("CR", "1")})
        p.settings["tag_digits"] = 3
        self.assertEqual(tags.give(p, "CR", "1", 100), "CR1100")


class ThreeDigitsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.polar_on = self.v.ortho_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.coil = self.win.library.get("symbol", "Relay coil")
        self.asked = []
        self.answer = QMessageBox.No

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def fill(self, n=99, sheet=None):
        """n relay coils on sheet (this one), numbered as placed."""
        sheet = sheet or self.s
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            for i in range(n):
                ed.add(sheet, M.Insert(d.name, (1.0 + (i % 15), 1.0 + (i // 15) * 0.9),
                                       defn=d, attrs=tags.new_attrs(self.p, sheet, d, {})))
        return sorted((e for e in sheet.inserts() if tags.is_device(e)),
                      key=lambda e: tags.split(e.attrs["TAG"], "CR")[1])

    def question(self, _parent, _title, text, *_a):
        self.asked.append(text)
        return self.answer

    def run_(self, fn, *a):
        with mock.patch.object(QMessageBox, "question", side_effect=self.question):
            return fn(*a)

    def place(self, at=(14.0, 10.0)):
        def go():
            self.v.run(C.InsertCmd, self.coil, {})
            type_in(self.v, "%g,%g" % at)
            return [e for e in self.s.inserts() if tags.is_device(e)][-1]
        return self.run_(go)

    def tag(self, e):
        return self.s.entities[e.id].attrs.get("TAG")

    def all_tags(self):
        return [e.attrs.get("TAG") for s in self.p.sheets for e in s.inserts()
                if tags.is_device(e)]

    def test_the_100th_new_device_no(self):
        first = self.fill()
        self.assertEqual(self.tag(first[-1]), "CR199")
        e = self.place()
        self.assertIsNone(self.tag(e))                      # (CR?, not CR1100)
        self.assertEqual(self.s.entities[e.id].tag_text().text, "CR?")
        self.assertEqual(len(self.asked), 1)
        self.assertIn("Switch the project to three-digit tag counts?", self.asked[0])
        self.assertIn("page 1 (CR)", self.asked[0])
        hist = self.win.cmdline.history.toPlainText()
        self.assertIn("No tag left for page 1 (CR)", hist)
        self.assertIn("Tag count digits", hist)
        # (not asked again while the project is open: said)
        e2 = self.place((14.0, 9.0))
        self.assertIsNone(self.tag(e2))
        self.assertEqual(len(self.asked), 1)
        self.assertNotIn("CR1100", self.all_tags())

    def test_the_100th_new_device_yes(self):
        first = self.fill()
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Contact NO"), {})
        type_in(self.v, "%g,%g" % (first[0].pos[0] + 0.5, first[0].pos[1]), NEAREST)
        contact = [e for e in self.s.inserts() if tags.is_child(e)][-1]
        owner = next(x for x in first if x.attrs["DEV"] == contact.attrs.get("PARENT"))
        was = owner.attrs["TAG"]
        self.assertEqual(contact.attrs.get("TAG"), was)
        with self.p.edit("typed") as ed:
            typed = ed.add(self.s, M.Insert(first[0].block, (16.0, 1.0), defn=first[0].defn,
                                            attrs={"TAG": "MAIN", "TAG_LOCK": "1",
                                                   "DEV": "typed1"}))
        steps = len(self.p.undo_stack)
        self.answer = QMessageBox.Yes
        e = self.place()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.p.settings["tag_digits"], 3)
        self.assertEqual(len(self.p.undo_stack), steps + 2)      # (placed; then switched)
        self.assertEqual(self.tag(e), "CR1100")
        self.assertEqual([self.tag(x) for x in first[:2]] + [self.tag(first[-1])],
                         ["CR1001", "CR1002", "CR1099"])
        self.assertEqual(self.s.entities[contact.id].attrs["TAG"],          # (follows)
                         tags.make("CR", "1", tags.split(was, "CR")[1], 3))
        self.assertEqual(self.tag(typed), "MAIN")                             # (as typed)
        self.assertEqual(Counter(self.all_tags()).most_common(1)[0][1], 1)
        # one Undo takes the switch back
        self.p.undo()
        self.assertEqual(self.p.settings["tag_digits"], 2)
        self.assertEqual(self.tag(first[0]), "CR101")
        self.assertIsNone(self.tag(e))
        self.assertEqual(self.s.entities[contact.id].attrs["TAG"], was)
        # the next new device in three digits: CR1101 (01-99 and 100 taken)
        self.p.redo()
        self.assertEqual(self.tag(self.place((14.0, 9.0))), "CR1101")

    def test_renumber_sheet_asks_once(self):
        self.fill(99)
        with self.p.edit("more") as ed:
            d = self.p.blocks[self.coil.name]
            extra = [ed.add(self.s, M.Insert(d.name, (14.0, 1.0 + i), defn=d,
                                             attrs={"DEV": "x%d" % i})) for i in range(6)]
        self.run_(self.win.renumber_sheet)
        self.assertEqual(len(self.asked), 1)
        got = self.all_tags()
        self.assertEqual(sum(1 for t in got if t), 99)
        self.assertEqual(len(set(t for t in got if t)), 99)
        self.assertFalse(any(t and len(t) > 5 for t in got))      # (no CR1100...)
        self.answer = QMessageBox.Yes
        self.asked.clear()
        self.run_(self.win.renumber_sheet)          # (No said: not asked again, CR? stays)
        self.assertEqual(self.asked, [])
        self.assertTrue(any(self.tag(x) is None for x in extra))

    def test_update_numbers_and_copies_ask_once_yes(self):
        first = self.fill(98)
        self.answer = QMessageBox.Yes
        # three copies on a page with one count left: one asked, the switch tags them all
        self.v.set_selection({first[0].id, first[1].id, first[2].id})
        self.run_(lambda: (self.v.run(C.CopyCmd), type_in(self.v, "0,0", "@0,-0.45", "")))
        self.assertEqual(len(self.asked), 1)
        got = self.all_tags()
        self.assertEqual(len(got), 101)
        self.assertTrue(all(t and tags.split(t, "CR", 3)[0] == "1" for t in got), got)
        self.assertEqual(len(set(got)), 101)

    def test_fix_sheet_and_retag_copies_leave_no_tag(self):
        self.fill(99)
        d = self.p.blocks[self.coil.name]
        with self.p.edit("untagged") as ed:
            u = ed.add(self.s, M.Insert(d.name, (14.0, 1.0), defn=d, attrs={"DEV": "u1"}))
        with mock.patch.object(QMessageBox, "question", side_effect=self.question):
            with self.p.edit("Update numbers") as ed:
                self.assertEqual(tags.fix_sheet(ed, self.p, self.s), 0)
            self.assertEqual(len(self.asked), 1)
            copies = tags.retag_copies(self.p, self.s, [self.s.entities[u.id]])
        self.assertNotIn("TAG", copies[0].attrs)
        self.assertIsNone(self.tag(u))

    def test_a_page_renumbered_leaves_no_tag(self):
        # page 2's CR201 moved onto page 1 (99 CRs already): no count left, CR?
        self.fill(99)
        with self.p.edit("two") as ed:
            s2 = self.p.make_sheet("Two")
            ed.add_sheet(s2)
        two = self.fill(1, s2)[0]
        self.assertEqual(two.attrs["TAG"], "CR201")
        self.run_(lambda: self._renumber(s2, "1"))
        self.assertEqual(len(self.asked), 1)
        self.assertNotIn("TAG", s2.entities[two.id].attrs)

    def _renumber(self, sheet, number):
        with self.p.edit("page") as ed:
            ed.sheet_meta(sheet, number=number)

    def fill_three(self):
        """Page 1 with CR1001 to CR1999 (three digits)."""
        self.p.settings["tag_digits"] = 3
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            got = [ed.add(self.s, M.Insert(d.name, (1.0 + (i % 30) * 0.5,
                                                    1.0 + (i // 30) * 0.3), defn=d,
                                           attrs={"TAG": tags.make("CR", "1", i, 3),
                                                  "DEV": "d%d" % i}))
                   for i in range(1, 1000)]
        return got

    def test_three_digit_full_asks_for_four_no(self):
        self.fill_three()
        e = self.place()
        self.assertIsNone(self.tag(e))                      # (CR?, not CR11000)
        self.assertEqual(len(self.asked), 1)
        self.assertIn("Switch the project to four-digit tag counts?", self.asked[0])
        self.assertIn("CR1999 are taken, and CR11000 would read as a tag of page 11",
                      self.asked[0])
        self.assertIn("No tag left for page 1 (CR): every 3-digit count is taken",
                      self.win.cmdline.history.toPlainText())
        self.place((14.0, 9.0))                             # (No said: not asked again)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(tags.digits(self.p), 3)

    def test_three_digit_full_asks_for_four_yes(self):
        first = self.fill_three()
        steps = len(self.p.undo_stack)
        self.answer = QMessageBox.Yes
        e = self.place()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(tags.digits(self.p), 4)
        self.assertEqual(len(self.p.undo_stack), steps + 2)
        self.assertEqual(self.tag(e), "CR11000")
        self.assertEqual([self.tag(first[0]), self.tag(first[-1])], ["CR10001", "CR10999"])
        self.p.undo()
        self.assertEqual(tags.digits(self.p), 3)
        self.assertEqual(self.tag(first[0]), "CR1001")
        self.assertIsNone(self.tag(e))

    def test_four_digit_full_says_only(self):
        self.p.settings["tag_digits"] = 4
        self.assertEqual(tags.give(self.p, "CR", "1", 9999), "CR19999")
        self.assertEqual(tags.give(self.p, "CR", "1", 10000), "")
        self.p.tags_full = set()
        self.run_(self.win.tags_full, self.p, {("CR", "1")})
        self.assertEqual(self.asked, [])
        self.assertIn("every 4-digit count is taken", self.win.cmdline.history.toPlainText())

    def props(self, on):
        def exec_(dlg):
            box = dlg.findChild(QComboBox, "tag_digits")
            box.setCurrentIndex(box.findData(3 if on else 2))
            return QDialog.Accepted
        warned = []
        with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                mock.patch.object(QMessageBox, "warning",
                                  side_effect=lambda *a: warned.append(a[2])):
            self.win.project_properties(1)
        return warned

    def test_project_properties_switches_both_ways(self):
        first = self.fill(3)
        steps = len(self.p.undo_stack)
        self.assertEqual(self.props(True), [])
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.assertEqual([self.tag(e) for e in first], ["CR1001", "CR1002", "CR1003"])
        self.assertEqual(self.props(False), [])
        self.assertEqual([self.tag(e) for e in first], ["CR101", "CR102", "CR103"])
        self.p.undo()
        self.assertEqual(self.tag(first[0]), "CR1001")
        # past 99 it can't go back: said, kept at three
        d = self.p.blocks[self.coil.name]
        with self.p.edit("100") as ed:
            ed.add(self.s, M.Insert(d.name, (14.0, 1.0), defn=d,
                                    attrs={"TAG": "CR1100", "DEV": "h1"}))
        warned = self.props(False)
        self.assertEqual(len(warned), 1)
        self.assertIn("page 1 (CR)", warned[0])
        self.assertEqual(self.p.settings["tag_digits"], 3)
        self.assertEqual(self.tag(first[0]), "CR1001")

    def test_a_typed_tag_that_reads_as_a_count_is_skipped(self):
        # (CR1005 typed on page 10, locked: with three digits it reads as page 1's 005, so
        # page 1's CR105 takes a free count instead of the same tag)
        first = self.fill(5)
        d = self.p.blocks[self.coil.name]
        with self.p.edit("typed") as ed:
            s10 = self.p.make_sheet("Ten")
            ed.add_sheet(s10)
            ed.sheet_meta(s10, number="10")
            t = ed.add(s10, M.Insert(d.name, (3.0, 3.0), defn=d,
                                     attrs={"TAG": "CR1005", "TAG_LOCK": "1", "DEV": "t1"}))
        with self.p.edit("imported") as ed:
            # (and an unlocked one of another page's, as imported: kept too)
            other = ed.add(s10, M.Insert(d.name, (5.0, 3.0), defn=d,
                                         attrs={"TAG": "CR301", "DEV": "o1"}))
        self.props(True)
        self.assertEqual(s10.entities[t.id].attrs["TAG"], "CR1005")
        self.assertEqual(s10.entities[other.id].attrs["TAG"], "CR301")
        self.assertEqual(self.tag(first[4]), "CR1006")
        self.assertEqual(Counter(self.all_tags()).most_common(1)[0][1], 1)


    def test_leftover_contacts_with_three_digits(self):
        # (0.30.1's rule, numbering skips a tag a leftover contact holds, in three digits too;
        # and switching keeps a leftover's tag, its count held in the new digits)
        first = self.fill(3)
        no = self.win.library.get("symbol", "Contact NO")
        with self.p.edit("contacts") as ed:
            k = M.ensure_block(ed, self.p, no)
            c2 = ed.add(self.s, M.Insert(k.name, (16.0, 2.0), defn=k,
                                         attrs={"TAG": "CR102", "PARENT": first[1].attrs["DEV"]}))
            # (a leftover of page 10's CR1005, which reads as page 1's 005 in three digits)
            ed.add(self.s, M.Insert(k.name, (16.0, 3.0), defn=k,
                                    attrs={"TAG": "CR1005", "PARENT": "gone"}))
        with self.p.edit("erased") as ed:
            ed.remove(self.s, first[1].id)
        self.props(True)
        self.assertEqual([self.tag(first[0]), self.tag(first[2])], ["CR1001", "CR1003"])
        self.assertEqual(self.s.entities[c2.id].attrs["TAG"], "CR102")      # (kept)
        self.assertEqual(tags.used_counts(self.p, "CR", "1"), {1, 3, 5})
        e = self.place()
        self.assertEqual(self.tag(e), "CR1002")
        # a leftover made in three digits holds its count
        with self.p.edit("erased") as ed:
            ed.remove(self.s, e.id)
        with self.p.edit("contact") as ed:
            ed.add(self.s, M.Insert(k.name, (16.0, 4.0), defn=k,
                                    attrs={"TAG": "CR1004", "PARENT": "gone2"}))
        self.assertEqual(self.tag(self.place((14.0, 8.0))), "CR1002")
        self.assertEqual(self.tag(self.place((14.0, 7.0))), "CR1006")

if __name__ == "__main__":
    unittest.main()
