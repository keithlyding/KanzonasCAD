"""The owner, Nov 30 2026: the numbering order (across then down, down then across, along the
wires) a project setting (Project properties, Schematic: "Numbering order") that a sheet can
override (Sheet properties: "Numbering order", as the project to start), the way "Wire numbers
follow the tags' numbering order" is. A project from before opens numbering exactly as it did."""
import unittest

from PySide6.QtWidgets import QComboBox, QDialog

from tests.util import window

from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import tags
from kanzonascad import wirenums

# four relay coils, one in each corner zone of an ANSI B sheet: across, then down gives them
# TL, TR, BL, BR; down, then across TL, BL, TR, BR
CORNERS = {"TL": (3.0, 9.0), "TR": (13.0, 9.0), "BL": (3.0, 2.0), "BR": (13.0, 2.0)}
ACROSS = ["TL", "TR", "BL", "BR"]
DOWN = ["TL", "BL", "TR", "BR"]


class NumberingOrderTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.coil = self.win.library.get("symbol", "Relay coil")
        self.s = self.v.sheet()
        self.devs = self.place(self.s)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def place(self, s):
        p = self.p
        out = {}
        with p.edit("coils") as ed:
            if self.coil.name not in p.blocks:
                ed.block(self.coil)
            for name, q in CORNERS.items():
                e = ed.add(s, M.Insert(self.coil.name, q, defn=p.blocks[self.coil.name],
                                       attrs={"TAG": "CR?", "DEV": "d" + name}))
                out[name] = e.id
        # (and a wire beside each coil: wire numbers in the order too)
        with p.edit("wires") as ed:
            for name, (x, y) in CORNERS.items():
                ed.add(s, M.Wire([(x - 2.0, y + 0.6), (x - 1.0, y + 0.6)]))
        return out

    def order_of(self, s, devs):
        """The corners by their tags' counts after Renumber sheet."""
        with self.p.edit("Renumber sheet") as ed:
            tags.renumber_sheet(ed, self.p, s)
        count = {n: tags.split(s.entities[i].attrs["TAG"], "CR", tags.digits(self.p))[1]
                 for n, i in devs.items()}
        return sorted(count, key=count.get)

    def wire_corners(self, s):
        """The corners by their wires' numbers, renumbered."""
        with self.p.edit("Renumber sheet") as ed:
            wirenums.sync(ed, self.p, renumber=s)
        got = {}
        for w in s.wires():
            x, y = w.points[0]
            name = min(CORNERS, key=lambda n: abs(CORNERS[n][0] - 2.0 - x) +
                       abs(CORNERS[n][1] + 0.6 - y))
            got[name] = wirenums.split(w.num, wirenums.digits(self.p))[1]
        return sorted(got, key=got.get)

    def test_new_sheet_follows_the_project(self):
        self.assertIsNone(self.s.number_order)                  # as the project
        self.assertEqual(self.p.settings["number_order"], "across")
        self.assertEqual(self.order_of(self.s, self.devs), ACROSS)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "down"})
        self.assertEqual(self.p.number_order(self.s), "down")
        self.assertEqual(wirenums.wire_order(self.p, self.s), "down")
        self.assertEqual(self.order_of(self.s, self.devs), DOWN)
        self.assertEqual(self.wire_corners(self.s), DOWN)
        # a new sheet follows the project too
        s2 = self.p.make_sheet("Two")
        self.assertIsNone(s2.number_order)
        self.assertEqual(self.p.number_order(s2), "down")

    def test_sheet_override_wins(self):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "down"})
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, number_order="across")
        self.assertEqual(self.p.number_order(self.s), "across")
        self.assertEqual(self.order_of(self.s, self.devs), ACROSS)
        self.assertEqual(self.wire_corners(self.s), ACROSS)
        # along the wires with no Numbering source: across, then down, as before
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, number_order="wires", number_from=None)
        self.assertEqual(self.p.number_order(self.s), "wires")
        self.assertEqual(self.order_of(self.s, self.devs), ACROSS)

    def test_project_wires_and_wire_numbers_across(self):
        # the project along the wires, wire numbers not following the tags: across, then down
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"number_order": "wires", "wire_order_tags": False})
        self.assertEqual(self.p.number_order(self.s), "wires")
        self.assertEqual(wirenums.wire_order(self.p, self.s), "across")

    def test_numbering_source(self):
        # Numbering source: along the wires on the sheet's own, or, the project along the
        # wires, as the project
        from kanzonascad import commands as C
        for proj, want in (("across", "wires"), ("wires", None)):
            with self.p.edit("Project properties") as ed:
                ed.project_settings({"number_order": proj})
            bb = self.s.entities[self.devs["TL"]].bbox()
            q = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
            self.v.center, self.v.scale = q, 100.0
            self.v.run(C.NumberSourceCmd)
            self.v.cmd.pick(q)
            self.assertIsNone(self.v.cmd)
            self.assertEqual((self.s.number_order, self.s.number_from),
                             (want, self.devs["TL"]))
            self.assertEqual(self.p.number_order(self.s), "wires")
            self.p.undo()

    def test_saved_and_opened(self):
        s2 = self.p.make_sheet("Two")
        with self.p.edit("sheets") as ed:
            ed.add_sheet(s2)
            ed.project_settings({"number_order": "down"})
            ed.sheet_meta(s2, number_order="wires")
        q = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(q.settings["number_order"], "down")
        self.assertIsNone(q.sheets[0].number_order)
        self.assertEqual(q.sheets[1].number_order, "wires")
        self.assertEqual([q.number_order(s) for s in q.sheets], ["down", "wires"])

    def test_old_project_numbers_as_before(self):
        # a project saved before the setting: every sheet had its own order stored (one with
        # none stored was across, then down)
        sheets = [self.s]
        for t in ("Two", "Three", "Four"):
            s = self.p.make_sheet(t)
            with self.p.edit("sheet") as ed:
                ed.add_sheet(s)
            sheets.append(s)
        olds = ["down", "down", None, "wires"]
        d = self.p.to_dict()
        d["settings"].pop("number_order")
        for sd, o in zip(d["sheets"], olds):
            if o is None:
                sd.pop("number_order")
            else:
                sd["number_order"] = o
        q = M.Project.from_dict(d)
        # (down is the most common: the project's; the sheets of it follow it, the others
        # keep their own)
        self.assertEqual(q.settings["number_order"], "down")
        self.assertEqual([s.number_order for s in q.sheets], [None, None, "across", "wires"])
        self.assertEqual([q.number_order(s) for s in q.sheets],
                         ["down", "down", "across", "wires"])
        # numbered as before: each sheet as its own order said
        self.assertEqual([wirenums.wire_order(q, s) for s in q.sheets],
                         ["down", "down", "across", "wires"])
        # more across (none stored is across): across; a tie: across
        for sd, o in zip(d["sheets"], ["across", "down", None, "wires"]):
            sd.pop("number_order", None)
            if o is not None:
                sd["number_order"] = o
        q = M.Project.from_dict(d)
        self.assertEqual(q.settings["number_order"], "across")
        self.assertEqual([s.number_order for s in q.sheets], [None, "down", None, "wires"])
        for sd, o in zip(d["sheets"], ["down", "across", "wires", "wires"]):
            sd["number_order"] = o
        q = M.Project.from_dict(d)
        self.assertEqual(q.settings["number_order"], "across")
        self.assertEqual([s.number_order for s in q.sheets], ["down", None, "wires", "wires"])

    def test_old_project_renumbers_the_same(self):
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s, number_order="down")
        d = self.p.to_dict()
        d["settings"].pop("number_order")
        q = M.Project.from_dict(d)
        self.assertEqual(q.number_order(q.sheets[0]), "down")
        with q.edit("Renumber sheet") as ed:
            tags.renumber_sheet(ed, q, q.sheets[0])
        got = {e.attrs["DEV"]: e.attrs["TAG"] for e in q.sheets[0].inserts()}
        self.assertEqual(sorted(got, key=got.get), ["d" + n for n in DOWN])

    def answer(self, name, value):
        def exec_(dlg):
            box = dlg.findChild(QComboBox, name)
            assert box is not None, name
            box.setCurrentIndex(box.findData(value))
            return QDialog.Accepted
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = exec_
        return real

    def test_through_the_windows_and_undo(self):
        self.order_of(self.s, self.devs)
        before = {e.id: e.attrs["TAG"] for e in self.s.inserts()}
        real = self.answer("number_order", "down")
        try:
            self.win.project_properties(1)
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual(self.p.settings["number_order"], "down")
        self.assertEqual(self.p.undo_stack[-1].name, "Project properties")
        # (changing the order renumbers nothing by itself)
        self.assertEqual({e.id: e.attrs["TAG"] for e in self.s.inserts()}, before)
        self.p.undo()
        self.assertEqual(self.p.settings["number_order"], "across")
        self.p.redo()
        self.assertEqual(self.p.number_order(self.s), "down")
        # Sheet properties: its own order, then as the project again
        real = self.answer("number_order", "across")
        try:
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual(self.s.number_order, "across")
        self.assertEqual(self.p.number_order(self.s), "across")
        real = self.answer("number_order", None)
        try:
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertIsNone(self.s.number_order)
        self.assertEqual(self.p.number_order(self.s), "down")
        self.p.undo()
        self.assertEqual(self.s.number_order, "across")


if __name__ == "__main__":
    unittest.main()
