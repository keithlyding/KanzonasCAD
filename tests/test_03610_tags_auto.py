"""Number tags automatically (Project properties; the owner, Dec 10 2026: "tag names need to
auto create just like wire numbers", "Setting: on for new projects"): after every change each
page's unlocked device tags are in its numbering order, as Renumber sheet gives them; a device
placed, moved or erased renumbers the others; a locked tag stays; a project from before keeps
its tags until the setting is turned on, which renumbers every page in one step."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class TagsAutoTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.coil = self.win.library.get("symbol", "Relay coil")
        self.p.settings["tags_auto"] = True        # (as File > New gives it)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, at):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.coil, {})
        type_in(self.v, at)
        return [e for i, e in self.s.entities.items() if i not in before][0].id

    def tag(self, i):
        return self.s.entities[i].attrs.get("TAG")

    def test_on_for_a_new_project_off_for_one_made_otherwise(self):
        d = self.win.new_project()
        self.assertTrue(d.project.settings.get("tags_auto"))
        d.project.saved_at = len(d.project.undo_stack)
        self.assertFalse(M.Project.new().settings.get("tags_auto"))

    def test_placed_in_order_and_moved(self):
        low = self.place("3,2")
        high = self.place("3,9")            # (placed second, above: first in the order)
        self.assertEqual([self.tag(high), self.tag(low)], ["CR101", "CR102"])
        e = self.s.entities[high]
        with self.p.edit("Move") as ed:
            ed.change(self.s, e.copy(pos=(3.0, 0.5)))     # (moved below the other)
        self.assertEqual([self.tag(low), self.tag(high)], ["CR101", "CR102"])
        self.p.undo()
        self.assertEqual([self.tag(high), self.tag(low)], ["CR101", "CR102"])

    def test_erased_closes_the_gap_and_locked_stays(self):
        a, b, c = self.place("3,9"), self.place("3,6"), self.place("3,3")
        e = self.s.entities[c]
        with self.p.edit("Lock") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR150", TAG_LOCK="1")))
        with self.p.edit("Erase") as ed:
            ed.remove(self.s, a)
        self.assertEqual(self.tag(b), "CR101")
        self.assertEqual(self.tag(c), "CR150")

    def test_a_project_from_before_keeps_its_tags_until_turned_on(self):
        self.p.settings["tags_auto"] = False
        low = self.place("3,2")
        high = self.place("3,9")
        self.assertEqual([self.tag(low), self.tag(high)], ["CR101", "CR102"])
        n = len(self.p.undo_stack)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"tags_auto": True})
        self.assertEqual([self.tag(high), self.tag(low)], ["CR101", "CR102"])
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual([self.tag(low), self.tag(high)], ["CR101", "CR102"])

    def test_a_terminal_placed_with_its_strips_tag_leaves_the_strip_its_tag(self):
        # (a UDT's terminals put on strip TB101 aren't linked to it until the step ends: they
        # held count 01 as leftovers and the strip was renumbered TB102 off its own terminals;
        # the exhaustive battery, 0.36.10, seed 36997, step 106)
        lib = self.win.library
        self.v.run(C.InsertCmd, lib.get("symbol", "Terminal strip"), {})
        type_in(self.v, "3,9")
        strip = [e for e in self.s.inserts() if e.block_name == "Terminal strip"][0]
        self.assertEqual(strip.attrs.get("TAG"), "TB101")
        term = lib.get("symbol", "Terminal")
        with self.p.edit("Insert UDT") as ed:
            d = M.ensure_block(ed, self.p, term)
            t = ed.add(self.s, M.Insert(d.name, (6.0, 5.0), defn=d,
                                        attrs={"TAG": "TB101", "TERM": "1"}))
        self.assertEqual(self.s.entities[strip.id].attrs.get("TAG"), "TB101")
        self.assertEqual(self.s.entities[t.id].attrs.get("PARENT"), strip.attrs.get("DEV"))

    def test_a_prefix_given_tags_the_blocks_copies_on_other_pages(self):
        # (a block with no tag prefix, its copies placed with no tag; the prefix typed when
        # one more is placed on another page: those copies are devices now, numbered too; the
        # sweep, 0.36.10, seed 9407, step 1516)
        d = M.BlockDef.from_dict(dict(self.coil.to_dict(), name="Gadget", prefix=""))
        with self.p.edit("Gadget") as ed:
            ed.block(d)
            old = ed.add(self.s, M.Insert("Gadget", (3.0, 5.0), defn=self.p.blocks["Gadget"]))
        self.win.add_sheet()
        s2 = self.v.sheet()
        self.assertIsNot(s2, self.s)
        with self.p.edit("Insert") as ed:
            ed.block(M.BlockDef.from_dict(dict(d.to_dict(), prefix="G")))
            ed.add(s2, M.Insert("Gadget", (3.0, 5.0), defn=self.p.blocks["Gadget"]))
        self.assertEqual(self.tag(old.id), "G101")

    def test_turned_on_roman_pages_share_one_count(self):
        # (pages numbered in Roman numerals count CR1, CR2... across the project: turned on,
        # every page renumbered in one step, a page after another took the CR1 it had just
        # been given; the sweep, 0.36.10, seed 202612103, step 972: DS3 on pages ii and vi)
        self.p.settings["tags_auto"] = False
        self.p.settings["report_roman"] = True
        pages = []
        for title in ("Notes A", "Notes B"):
            s = self.p.make_sheet(title)
            s.kind = "report"
            with self.p.edit("add sheet") as ed:
                ed.add_sheet(s)
            pages.append(s)
        self.assertEqual([self.p.sheet_number(s) for s in pages], ["i", "ii"])
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            for s, tags in ((pages[0], ("CR3",)), (pages[1], ("CR11", "CR12"))):
                for i, tag in enumerate(tags):
                    ed.add(s, M.Insert(d.name, (3.0, 8.0 - 2 * i), defn=d, attrs={"TAG": tag}))
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"tags_auto": True})
        got = [e.attrs.get("TAG") for s in pages for e in s.inserts()]
        self.assertEqual(sorted(got), ["CR1", "CR2", "CR3"])

    def test_a_count_freed_on_one_roman_page_taken_on_the_next(self):
        # (a device erased on page i leaves its count to page ii's devices, as on its own
        # page: page iii kept F3 and F4, F2 free; the sweep, 0.36.10, seed 9603, step 1049)
        self.p.settings["report_roman"] = True
        pages = []
        for title in ("Notes A", "Notes B"):
            s = self.p.make_sheet(title)
            s.kind = "report"
            with self.p.edit("add sheet") as ed:
                ed.add_sheet(s)
            pages.append(s)
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            for s, n in ((pages[0], 1), (pages[1], 2)):
                for i in range(n):
                    ed.add(s, M.Insert(d.name, (3.0, 8.0 - 2 * i), defn=d))
        got = [[e.attrs.get("TAG") for e in s.inserts()] for s in pages]
        self.assertEqual(got, [["CR1"], ["CR2", "CR3"]])
        with self.p.edit("Erase") as ed:
            ed.remove(pages[0], pages[0].inserts()[0].id)
        self.assertEqual(sorted(e.attrs.get("TAG") for e in pages[1].inserts()),
                         ["CR1", "CR2"])

    def test_a_tag_typed_for_another_page_freed_there_is_taken_here(self):
        # (a device on page 2 tagged CR101 by hand holds page 1's count 1; retagged, page 1's
        # device takes it though nothing on page 1 changed; the sweep, 0.37, seed 10106,
        # step 1304)
        here = self.place("3,5")
        other = self.p.make_sheet("Two")
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(other)
        with self.p.edit("coil") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            ed.add(other, M.Insert(d.name, (3.0, 5.0), defn=d,
                                   attrs={"TAG": "CR101", "TAG_LOCK": "1"}))
        self.assertEqual(self.tag(here), "CR102")
        e = other.inserts()[0]
        with self.p.edit("Retag") as ed:
            ed.change(other, e.copy(attrs=dict(e.attrs, TAG="CR201")))
        self.assertEqual(self.tag(here), "CR101")

    def test_a_roman_pages_count_freed_on_a_numbered_page_is_taken(self):
        # (a device on page 1 tagged CR1 by hand holds the count of the pages numbered in
        # Roman numerals; retagged, page i's device takes it though nothing there changed;
        # the long battery, 0.37, seed 8693, step 2761)
        self.p.settings["report_roman"] = True
        notes = self.p.make_sheet("Notes")
        notes.kind = "report"
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(notes)
        self.assertEqual(self.p.sheet_number(notes), "i")
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            typed = ed.add(self.s, M.Insert(d.name, (3.0, 5.0), defn=d,
                                            attrs={"TAG": "CR1", "TAG_LOCK": "1"}))
            there = ed.add(notes, M.Insert(d.name, (3.0, 5.0), defn=d))
        self.assertEqual(notes.entities[there.id].attrs.get("TAG"), "CR2")
        e = self.s.entities[typed.id]
        with self.p.edit("Retag") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR150")))
        self.assertEqual(notes.entities[there.id].attrs.get("TAG"), "CR1")

    def test_opened_from_before_off(self):
        d = self.p.to_dict()
        d["settings"].pop("tags_auto", None)
        self.assertFalse(M.Project.from_dict(d).settings.get("tags_auto"))


    def test_standard_changed_retags_unasked(self):
        # (changing the symbol standard gives the unlocked tags the new letters in the same
        # step, without asking whether to retag: the next edit to a page would give them
        # anyway; a locked tag keeps its letters)
        from unittest import mock
        from PySide6.QtWidgets import QComboBox, QDialog, QMessageBox
        from kanzonascad import dialogs
        a, b = self.place("3,9"), self.place("3,6")
        e = self.s.entities[b]
        with self.p.edit("Lock") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR150", TAG_LOCK="1")))
        n = len(self.p.undo_stack)

        def exec_(dlg):
            box = dlg.findChild(QComboBox, "symbol_standard")
            box.setCurrentIndex(box.findData("iec"))
            return QDialog.Accepted
        with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                mock.patch.object(QMessageBox, "question") as asked:
            self.win.project_properties(1)
        self.assertFalse(asked.called)
        self.assertEqual(self.p.settings["symbol_standard"], "iec")
        self.assertEqual((self.tag(a), self.tag(b)), ("K101", "CR150"))
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual((self.tag(a), self.tag(b)), ("CR101", "CR150"))


    def test_numbering_order_changed_renumbers(self):
        # (the project's numbering order changed, Project properties: the tags follow the new
        # order in the same step)
        left_low = self.place("3,2")
        right_high = self.place("12,9")
        order = [self.tag(right_high), self.tag(left_low)]
        with self.p.edit("Project properties") as ed:
            ed.project_settings(dict(self.p.settings, number_order="down"))
        self.assertEqual([self.tag(left_low), self.tag(right_high)], sorted(order))
        self.p.undo()
        self.assertEqual([self.tag(right_high), self.tag(left_low)], ["CR101", "CR102"])


    def test_a_ladder_drawn_or_moved_renumbers_a_page_numbered_down(self):
        # (numbered down then across, a device on a ladder goes by the ladder's column and its
        # rung: a ladder drawn, moved or erased changes the order with no device changed, and
        # the tags stayed as they were; the battery, seed 950, step 183)
        with self.p.edit("Down") as ed:
            ed.project_settings(dict(self.p.settings, number_order="down"))
        left_low = self.place("3,2")
        right_high = self.place("12,9")
        self.assertEqual([self.tag(left_low), self.tag(right_high)], ["CR101", "CR102"])
        lad = M.Ladder((1.0, 9.5), (13.0, 9.5), rungs=2, spacing=0.5)
        with self.p.edit("Ladder") as ed:
            ed.add(self.s, lad)
        self.assertEqual([self.tag(right_high), self.tag(left_low)], ["CR101", "CR102"])
        with self.p.edit("Move") as ed:
            ed.change(self.s, self.s.entities[lad.id].copy(a=(1.0, 5.0), b=(13.0, 5.0)))
        self.assertEqual([self.tag(left_low), self.tag(right_high)], ["CR101", "CR102"])
        self.p.undo()
        self.assertEqual([self.tag(right_high), self.tag(left_low)], ["CR101", "CR102"])
        with self.p.edit("Erase") as ed:
            ed.remove(self.s, lad.id)
        self.assertEqual([self.tag(left_low), self.tag(right_high)], ["CR101", "CR102"])


    def test_title_block_strip_leaves_line_by_line_tags_alone(self):
        # (a bottom strip title block put in leaves a device low on the page outside every
        # zone; seed 36996, step 301, numbered it first while the order went by zone. Line by
        # line, zones don't count: the higher device stays first)
        high = self.place("3,9")
        low = self.place("12,1")
        self.assertEqual([self.tag(high), self.tag(low)], ["CR101", "CR102"])
        with self.p.edit("Title blocks") as ed:
            ed.project_settings({"tb_position": "bottom"})
        self.assertIsNone(self.s.zone_at(12.0, 1.0))
        self.assertEqual([self.tag(high), self.tag(low)], ["CR101", "CR102"])

if __name__ == "__main__":
    unittest.main()
