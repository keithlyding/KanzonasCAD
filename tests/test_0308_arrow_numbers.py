"""Copies of what was typed don't repeat it (the owner, 0.30.8: "When copying wires and
components and sources, the new components and wires etc need to not take on the same tag
numbers and wire numbers", then "Blank, type them"): a device's typed tag is left blank to
type; a wire's typed number is left off and numbering gives the copy the next (the owner, Dec
8 2026: copied wires stayed blank, and Renumber left them so); a source arrow that isn't typed follows
its wire's number ("The source arrow, when not locked ... needs to take on the wire number of
what it's attached to"); two sources of one name on two wires are a duplicate (the owner's
photo: a rung copied with its source arrow 9003, the copy's wire numbered 9003, no warning)."""
import json
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window, type_in
from tests.test_app import drag

from kanzonascad import commands as C
from kanzonascad import dupes
from kanzonascad import model as M
from kanzonascad import tags
from kanzonascad import wirenums
from kanzonascad.wirenums import ARROWS

SRC, DST = ARROWS


def shown(p, s, arrow):
    """The cross-reference texts drawn beside an arrow (its box widened by an inch)."""
    from kanzonascad import xrefs
    bb = arrow.bbox()
    return [t[2] for t in xrefs.shown(p, s) if bb[0] - 1 <= t[0] <= bb[2] + 1 and
            bb[1] - 1 <= t[1] <= bb[3] + 1]


class Base(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        self.s = self.v.sheet()
        cb = self.lib.get("symbol", "Circuit breaker 1-pole")
        with self.p.edit("rung") as ed:
            ed.block(cb)
            self.cb = ed.add(self.s, M.Insert(cb.name, (2.0, 5.0), defn=self.p.blocks[cb.name],
                                              attrs={"TAG": "CB903", "DEV": "cb903"},
                                              tag_h=0.1))
            left = dict(self.cb.pin_points())
            q = max(left.values())
            self.w = ed.add(self.s, M.Wire([q, (6.0, q[1])]))
        self.src = self.place(SRC, (6.0, self.s.entities[self.w.id].points[-1][1]))

    def tearDown(self):
        for i in range(self.win.tabs.count()):
            d = self.win.tabs.widget(i)
            d.project.saved_at = len(d.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at, *answers):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.lib.get("symbol", name), {})
        type_in(self.v, "%g,%g" % at, *answers)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.s.entities.items() if i not in before and
                isinstance(e, M.Insert)][0]

    def now(self, e):
        return self.s.entities[e.id]

    def rung(self):
        return [self.cb, self.w, self.src]

    def copy(self, how, dy=-2.0):
        """The rung copied dy down by Copy, Ctrl+drag or Paste: the new objects."""
        before = set(self.s.entities)
        ids = {e.id for e in self.rung()}
        self.v.set_selection(ids)
        if how == "copy":
            self.v.run(C.CopyCmd)
            type_in(self.v, "0,0", "0,%g" % dy)
            while self.v.cmd is not None:
                self.v.cmd.enter()
        elif how == "drag":
            q = self.now(self.w).points[0]
            a = (q[0] + 1.0, q[1])
            drag(self.v, [a, (a[0], a[1] + dy / 2), (a[0], a[1] + dy)], mods=Qt.ControlModifier)
        else:
            self.assertTrue(self.win.copy_clip())
            self.win.paste()
            type_in(self.v, "0,%g" % dy)
            while self.v.cmd is not None:
                self.v.cmd.enter()
        new = [e for i, e in self.s.entities.items() if i not in before]
        self.assertEqual(len(new), 3, (how, new))
        return {type(e).__name__ + (e.block if isinstance(e, M.Insert) else ""): e
                for e in new}

    def no_duplicates(self):
        dt, dn = dupes.find(self.p)
        self.assertEqual((dt, dn, dupes.sources(self.p)), ({}, {}, {}))


class SourceFollowsItsWireTest(Base):
    def test_the_photo_a_rung_copied(self):
        # (an unlocked source arrow copied: it follows its copy's wire, a number of its own)
        for how in ("copy", "drag", "paste"):
            got = self.copy(how, dy=-2.0 * (1 + ("copy", "drag", "paste").index(how)))
            w, a = got["Wire"], got["Insert" + SRC]
            orig = self.now(self.w).num
            self.assertTrue(w.num and w.num != orig, (how, w.num, orig))
            self.assertEqual(a.attrs.get("TAG"), w.num, how)
            # (each source shows its own wire's number, whichever numbering gave which)
            self.assertEqual(self.now(self.src).attrs["TAG"], orig)
            self.no_duplicates()

    def stale(self):
        """The owner's project as 0.31 left it: a rung copied with its source arrow's name, the
        copy's wire carrying the original's number, nothing locked."""
        d = self.p.to_dict()
        sheet = d["sheets"][0]
        ents = sheet["entities"]
        orig_w = next(e for e in ents if e["id"] == self.w.id)
        orig_a = next(e for e in ents if e["id"] == self.src.id)
        top = max(e["id"] for e in ents)
        w = json.loads(json.dumps(orig_w))
        a = json.loads(json.dumps(orig_a))
        w["id"], a["id"] = top + 1, top + 2
        w["points"] = [[x, y - 2.0] for x, y in w["points"]]
        a["pos"] = [a["pos"][0], a["pos"][1] - 2.0]
        ents += [w, a]
        q = M.Project.from_dict(d)
        s = q.sheets[0]
        self.assertEqual(s.entities[top + 1].num, s.entities[self.w.id].num)
        self.assertEqual(s.entities[top + 2].attrs["TAG"], s.entities[self.src.id].attrs["TAG"])
        doc = self.win.add_document(q)
        return doc, q, s, top + 1, top + 2

    def test_a_project_left_so_repaired_by_update_numbers_and_renumber(self):
        for how in ("update", "renumber", "edit"):
            doc, q, s, wid, aid = self.stale()
            orig = s.entities[self.w.id].num
            if how == "update":
                self.win.ask_update_numbers = lambda p, sh: {
                    "sheets": [sh], "tags": True, "wires": True, "xrefs": True,
                    "renumber": False}
                try:
                    self.win.update_numbers()
                finally:
                    self.win.__dict__.pop("ask_update_numbers", None)
            elif how == "renumber":
                self.win.renumber_sheet()
            else:
                # (any edit that numbers the wires puts it right: a line drawn elsewhere)
                with q.edit("a wire elsewhere") as ed:
                    ed.add(s, M.Wire([(10.0, 1.0), (11.0, 1.0)]))
            w, a = s.entities[wid], s.entities[aid]
            self.assertTrue(w.num and w.num != s.entities[self.w.id].num, how)
            self.assertEqual(a.attrs["TAG"], w.num, how)
            self.assertEqual(s.entities[self.src.id].attrs["TAG"],
                             s.entities[self.w.id].num, how)
            if how != "renumber":
                self.assertEqual(s.entities[self.w.id].num, orig, how)
            q.saved_at = len(q.undo_stack)
            self.win.close_tab(self.win.tabs.indexOf(doc))

    def test_two_sources_typed_alike_are_a_duplicate(self):
        # (a name typed twice, each on a wire of its own: flagged red and said, "two sources
        # named ...")
        got = self.copy("copy")
        w, a = got["Wire"], got["Insert" + SRC]
        name = self.now(self.src).attrs["TAG"]
        with self.p.edit("typed alike") as ed:
            ed.change(self.s, self.now(w).copy(num=name, num_lock=True))
            ed.change(self.s, self.now(self.w).copy(num_lock=True))
            ed.change(self.s, self.now(a).copy(attrs=dict(self.now(a).attrs, TAG=name)))
        self.assertEqual(sorted(e.id for _s, e in dupes.sources(self.p)[name]),
                         sorted([self.src.id, a.id]))
        text = dupes.describe(self.p, {}, {}, srcs=dupes.sources(self.p))
        self.assertIn("two sources named %s" % name, text.lower())
        boxes = dupes.marks(self.p, self.s)
        self.assertIn(self.now(a).bbox(), boxes)
        # (one source and its destination: not a duplicate)
        with self.p.edit("back") as ed:
            ed.remove(self.s, a.id)
        dst = self.place(DST, (12.0, 3.0), name)
        self.assertEqual(self.now(dst).attrs.get("TAG"), name)
        self.assertEqual(dupes.sources(self.p), {})

    def test_a_typed_name_still_renumbers_its_wire(self):
        self.v.show_sheet(self.s.id)
        if self.win.props_dock.isHidden():
            self.win.properties()
        self.v.set_selection({self.src.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.widgets["TAG"]
        w.setText("9003")
        w.setModified(True)
        w.editingFinished.emit()
        self.assertEqual((self.now(self.w).num, self.now(self.w).num_lock), ("9003", True))
        self.assertEqual(self.now(self.src).attrs["TAG"], "9003")


class TypedCopiesBlankTest(Base):
    def lock_all(self):
        with self.p.edit("typed") as ed:
            ed.change(self.s, self.now(self.cb).copy(
                attrs=dict(self.now(self.cb).attrs, TAG="CB77", TAG_LOCK="1")))
            ed.change(self.s, self.now(self.w).copy(num="9003", num_lock=True))
        self.assertEqual(self.now(self.src).attrs["TAG"], "9003")

    def test_copy_drag_and_paste(self):
        self.lock_all()
        for i, how in enumerate(("copy", "drag", "paste")):
            got = self.copy(how, dy=-2.0 * (i + 1))
            cb, w, a = got["Insert" + self.cb.block], got["Wire"], got["Insert" + SRC]
            # the device: no tag, locked, for you to type (shows CB?)
            self.assertNotIn("TAG", cb.attrs, how)
            self.assertEqual(cb.attrs.get("TAG_LOCK"), "1", how)
            self.assertTrue(cb.attrs.get("DEV") and cb.attrs["DEV"] != "cb903", how)
            self.assertEqual(cb.tag_text().text, "CB?", how)
            # the wire: not the typed number, nor locked: numbering's next
            self.assertTrue(w.num and w.num != "9003", (how, w.num))
            self.assertFalse(w.num_lock, how)
            # its source arrow: its new wire's number, not the typed one's
            self.assertEqual(self.now(a).attrs.get("TAG"), self.now(w).num, how)
            self.no_duplicates()
        # Renumber sheet numbers them too
        self.win.renumber_sheet()
        copies = [e for e in self.s.wires() if e.id != self.w.id]
        self.assertTrue(copies and all(e.num for e in copies))
        # typed: taken
        with self.p.edit("type it") as ed:
            wirenums.set_number(ed, self.p, self.s, copies[0], "9010")
        self.assertEqual(self.s.entities[copies[0].id].num, "9010")

    def test_a_blank_wire_of_an_older_version_opened_is_numbered(self):
        # (0.30.8 to 0.34 left such a copy locked with no number, which numbering skipped:
        # opened now, it isn't locked, and the next change numbers it)
        self.lock_all()
        got = self.copy("copy")
        d = json.loads(json.dumps(self.p.to_dict()))
        for x in d["sheets"][0]["entities"]:
            if x.get("id") == got["Wire"].id:
                x["num"], x["num_lock"] = None, True
        q = M.Project.from_dict(d)
        s = q.sheets[0]
        self.assertEqual((s.entities[got["Wire"].id].num_lock), False)
        with q.edit("w") as ed:
            ed.add(s, M.Wire([(30.0, 1.0), (31.0, 1.0)]))
        self.assertTrue(s.entities[got["Wire"].id].num)

    def test_a_wire_drawn_onto_a_copy_takes_its_number(self):
        self.lock_all()
        got = self.copy("copy")
        end = got["Wire"].points[0]
        with self.p.edit("tap") as ed:
            n = ed.add(self.s, M.Wire([end, (end[0], end[1] - 1.0)]))
        self.assertEqual(self.s.entities[n.id].num, self.s.entities[got["Wire"].id].num)

    def test_destination_copied_is_unlinked(self):
        self.lock_all()
        dst = self.place(DST, (12.0, 3.0), "9003")
        with self.p.edit("w") as ed:
            ed.add(self.s, M.Wire([(12.0, 3.0), (14.0, 3.0)]))
        self.v.set_selection({dst.id})
        self.v.run(C.CopyCmd)
        before = set(self.s.entities)
        type_in(self.v, "0,0", "0,-3")
        new = [e for i, e in self.s.entities.items() if i not in before]
        self.assertEqual(len(new), 1)
        self.assertFalse(new[0].attrs.get("TAG"))
        self.assertNotIn("FROM", new[0].attrs)
        self.assertEqual(self.now(dst).attrs["TAG"], "9003")

    def test_unlocked_device_still_gets_the_next_tag(self):
        got = self.copy("copy")
        cb = got["Insert" + self.cb.block]
        self.assertTrue(cb.attrs.get("TAG") and cb.attrs["TAG"] != "CB903")
        self.assertNotEqual(cb.attrs.get("TAG_LOCK"), "1")

    def test_the_battery_check_a_typed_wire_cut_by_a_copy_is_no_copy(self):
        # (the long battery, 0.30.8, seed 202611302, step 1272: a copied symbol landed on a
        # wire whose number was typed and cut it, wires.break_under; its pieces, new objects
        # of the step, are the original's wire and keep its number: BC.copies_blank took them
        # for copies. A copied wire that keeps a typed number is still caught.)
        from tests import battery_checks as BC
        self.lock_all()
        pins = [q for _n, q in self.now(self.cb).pin_points()]
        lo, hi = min(pins), max(pins)
        ux, uy = (hi[0] - lo[0]) / abs(hi[0] - lo[0] + hi[1] - lo[1]), \
            (hi[1] - lo[1]) / abs(hi[0] - lo[0] + hi[1] - lo[1])
        with self.p.edit("w") as ed:
            # (along the line of its pins, an inch past each, 3" below)
            w2 = ed.add(self.s, M.Wire([(lo[0] - ux, lo[1] - 3.0 - uy),
                                        (hi[0] + ux, hi[1] - 3.0 + uy)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s, self.s.entities[w2.id], "9050")
        before = set(self.s.entities)
        self.v.set_selection({self.cb.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "0,0", "0,-3")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        self.assertNotIn(w2.id, self.s.entities)
        pieces = [e for i, e in self.s.entities.items() if i not in before and
                  isinstance(e, M.Wire)]
        self.assertEqual([(e.num, e.num_lock) for e in pieces], [("9050", True)] * 2)
        BC.copies_blank(self.p, self.p.undo_stack[-1])
        with self.p.edit("Copy") as ed:
            ed.add(self.s, M.Wire([(20.0, 1.0), (21.0, 1.0)], num="9003", num_lock=True))
        with self.assertRaises(AssertionError):
            BC.copies_blank(self.p, self.p.undo_stack[-1])

    def test_the_battery_check_a_copy_dropped_across_a_destination(self):
        # (the long battery, 0.31.3, seed 202611302, step 1387: a wire with a typed number
        # copied across a destination arrow's pin joins its source's wire and takes its number,
        # the same conductor: BC.copies_blank took it for a copy keeping a typed number. Since
        # 0.35.7 a copy across a pin is refused, as a wire drawn across one is: the copy here
        # ends on the arrow's pin, joining it the same way)
        from tests import battery_checks as BC
        self.lock_all()
        name = self.now(self.src).attrs["TAG"]
        self.place(DST, (12.0, 3.0), name)
        with self.p.edit("w") as ed:
            w3 = ed.add(self.s, M.Wire([(12.0, 5.0), (13.0, 5.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s, self.s.entities[w3.id], "9077")
        before = set(self.s.entities)
        self.v.set_selection({w3.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "0,0", "0,-2")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        new = [e for i, e in self.s.entities.items() if i not in before and
               isinstance(e, M.Wire)]
        self.assertEqual([e.num for e in new], [name])
        BC.copies_blank(self.p, self.p.undo_stack[-1])

    def test_retag_copies(self):
        self.lock_all()
        made = tags.retag_copies(self.p, self.s, [self.now(self.cb).copy(),
                                                  self.now(self.w).copy(),
                                                  self.now(self.src).copy()])
        self.assertNotIn("TAG", made[0].attrs)
        self.assertEqual((made[1].num, made[1].num_lock), (None, False))
        self.assertNotIn("TAG", made[2].attrs)



class DestinationsFollowTest(unittest.TestCase):
    """A destination arrow and its wire carry their source's number on every sheet, and follow
    it in the same edit (the owner: "Destination arrows and wire numbers need to always get
    their numbers from their sources")."""

    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        with self.p.edit("sheets") as ed:
            ed.add_sheet(self.p.make_sheet("Two"))
            ed.add_sheet(self.p.make_sheet("Three"))
        self.s1, self.s2, self.s3 = self.p.sheets
        with self.p.edit("w") as ed:
            self.w1 = ed.add(self.s1, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
            self.w2 = ed.add(self.s2, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
            self.w3 = ed.add(self.s3, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        self.src = self.place(self.s1, SRC, (6.0, 5.0))
        name = self.src.attrs["TAG"]
        self.d2 = self.place(self.s2, DST, (2.0, 5.0), name)
        self.d3 = self.place(self.s3, DST, (2.0, 5.0), name)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, sheet, name, at, *answers):
        before = set(sheet.entities)
        self.v.show_sheet(sheet.id)
        self.v.run(C.InsertCmd, self.lib.get("symbol", name), {})
        type_in(self.v, "%g,%g" % at)
        for a in answers:
            if self.v.cmd is not None and self.v.cmd.pending is not None:
                type_in(self.v, a)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in sheet.entities.items() if i not in before and
                isinstance(e, M.Insert)][0]

    def all_follow(self):
        num = self.s1.entities[self.w1.id].num
        self.assertTrue(num)
        self.assertEqual(self.s1.entities[self.src.id].attrs["TAG"], num)
        for s, d, w in ((self.s2, self.d2, self.w2), (self.s3, self.d3, self.w3)):
            self.assertEqual(s.entities[d.id].attrs["TAG"], num)
            self.assertEqual(s.entities[w.id].num, num)
        return num

    def test_renumbered_at_the_source_every_sheet_follows(self):
        first = self.all_follow()
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[self.w1.id], "5000")
        self.assertEqual(self.all_follow(), "5000")
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[self.w1.id], "")
        self.assertEqual(self.all_follow(), first)
        # (Renumber sheet on the source's page, and on a destination's: from the source)
        self.v.show_sheet(self.s1.id)
        self.win.renumber_sheet()
        self.all_follow()
        self.v.show_sheet(self.s3.id)
        self.win.renumber_sheet()
        self.assertTrue(self.all_follow().startswith("1"))

    def test_a_destinations_own_typed_number_gives_way(self):
        # (a number locked on a destination's wire before it was paired: the source's wins,
        # that lock dropped)
        with self.p.edit("w") as ed:
            w4 = ed.add(self.s3, M.Wire([(2.0, 8.0), (6.0, 8.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s3, self.s3.entities[w4.id], "7777")
        d4 = self.place(self.s3, DST, (2.0, 8.0), self.src.attrs["TAG"])
        num = self.all_follow()
        self.assertEqual(self.s3.entities[d4.id].attrs["TAG"], num)
        self.assertEqual((self.s3.entities[w4.id].num, self.s3.entities[w4.id].num_lock),
                         (num, False))

    def test_linked_destinations_follow_their_source_away_from_a_second_one(self):
        # (the long battery, 0.30.8, seed 202611304: two sources typed alike, each on a wire
        # of its own; the one its destinations are linked to renumbered: it takes its wire's
        # new number, and so do its destinations and their wires, not the other source's)
        for s, d in ((self.s2, self.d2), (self.s3, self.d3)):
            with self.p.edit("link") as ed:
                ed.change(s, s.entities[d.id].copy(attrs=dict(
                    s.entities[d.id].attrs, FROM="%d:%d" % (self.s1.id, self.src.id))))
        first = self.all_follow()
        src = self.s1.entities[self.src.id]
        with self.p.edit("w") as ed:
            w = ed.add(self.s1, M.Wire([(2.0, 8.0), (6.0, 8.0)]))
            ed.change(self.s1, self.s1.entities[self.w1.id].copy(num_lock=True))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[w.id], first)
        with self.p.edit("a") as ed:
            ed.add(self.s1, M.Insert(src.block, (6.0, 8.0), defn=src.defn,
                                     attrs={"TAG": first}))
        self.assertEqual(self.all_follow(), first)
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[self.w1.id], "5000")
        self.assertEqual(self.all_follow(), "5000")
        self.assertEqual(self.s1.entities[w.id].num, first)

    def test_a_typed_number_on_a_destinations_wire_on_the_sources_sheet_gives_way(self):
        # (as on another sheet: the source's wire's number holds, though numbering meets the
        # destination's wire first, drawn first; 7777 took the source's wire over)
        s = self.s1
        with self.p.edit("w") as ed:
            for e in (self.src, self.d2, self.d3):
                sh = next(x for x in self.p.sheets if e.id in x.entities and
                          x.entities[e.id].block == e.block)
                ed.remove(sh, e.id)
            for x in list(s.wires()):
                ed.remove(s, x.id)
        for typed in ("", "1050"):
            with self.p.edit("w") as ed:
                wd = ed.add(s, M.Wire([(2.0, 1.0), (6.0, 1.0)]))
                ws = ed.add(s, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
            with self.p.edit("n") as ed:
                wirenums.set_number(ed, self.p, s, s.entities[wd.id], "7777")
            if typed:
                with self.p.edit("n") as ed:
                    wirenums.set_number(ed, self.p, s, s.entities[ws.id], typed)
            src = self.place(s, SRC, (6.0, 5.0))
            num = s.entities[ws.id].num
            self.assertNotEqual(num, "7777")
            d = self.place(s, DST, (2.0, 1.0), num)
            for e in (src, d):
                self.assertEqual(s.entities[e.id].attrs["TAG"], num, typed)
            self.assertEqual((s.entities[ws.id].num, s.entities[wd.id].num), (num, num), typed)
            with self.p.edit("w") as ed:
                for e in (src, d, wd, ws):
                    ed.remove(s, e.id)


if __name__ == "__main__":
    unittest.main()
