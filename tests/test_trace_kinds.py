"""Trace's rows colored by kind (the owner, Dec 9 2026: "for trace it's kind of hard to
determine which cross reference is what. For example, trying to determine between a
footprint, a wire, and a schematic. Can you color code those?")."""

import unittest

from PySide6.QtCore import Qt

from tests import test_023_trace as T23
from tests.util import APP
from kanzonascad import model as M
from kanzonascad import theme
from kanzonascad import trace_panel as TP
from kanzonascad import where_used as WU


class KindOf(unittest.TestCase):
    def test_each_role_its_kind(self):
        for role, kind in (("Coil", "Schematic"), ("NO contact 13-14", "Schematic"),
                           ("Lamp", "Schematic"), ("Device", "Schematic"),
                           ("Footprint", "Footprint"), ("Wire", "Wire"),
                           ("Source arrow", "Wire"), ("Destination arrow", "Wire"),
                           ("Off-sheet connector", "Wire"), ("PLC input", "PLC"),
                           ("PLC module", "PLC"), ("Terminal", "Terminal"),
                           ("Terminal strip", "Terminal"), ("Dashed box", "Other")):
            self.assertEqual(WU.kind_of(role), kind, role)

    def test_the_colors_differ_and_suit_the_theme(self):
        for dark in (False, True):
            got = [TP.kind_color(k, dark).name() for k in WU.KINDS]
            self.assertEqual(len(set(got)), len(got))
            # (readable: dark enough on white, light enough on the dark theme)
            for k in WU.KINDS:
                light = TP.kind_color(k, dark).lightnessF()
                self.assertTrue(light > 0.55 if dark else light < 0.5, (k, dark, light))
        self.assertTrue(APP)


class Rows(unittest.TestCase):
    setUp, tearDown = T23.TraceTest.setUp, T23.TraceTest.tearDown
    place, relay, settle = T23.TraceTest.place, T23.TraceTest.relay, T23.TraceTest.settle
    trace, select = T23.TraceTest.trace, T23.TraceTest.select

    def test_rows_colored_by_kind(self):
        self.relay()
        a = self.coil.pin_points()[0][1]
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([a, (a[0] - 2.0, a[1])]))
        self.select(self.s1, self.coil)
        self.assertTrue(self.trace())
        t = self.win.trace_panel.table
        kinds = {}
        for i in range(t.topLevelItemCount()):
            it = t.topLevelItem(i)
            r = it.data(0, Qt.UserRole)
            kinds[r.role] = it.foreground(2).color().name()
            self.assertFalse(it.icon(0).isNull())
            self.assertEqual(it.toolTip(2), WU.kind_of(r.role))
        self.assertEqual(kinds["Coil"], TP.kind_color("Schematic").name())
        self.assertEqual(kinds["Footprint"], TP.kind_color("Footprint").name())
        self.assertNotEqual(kinds["Coil"], kinds["Footprint"])
        # (a wire's rows: the wire in its color, the coil it lands on in the schematic's)
        self.select(self.s1, self.s1.wires()[0])
        self.assertTrue(self.trace())
        got = {t.topLevelItem(i).data(0, Qt.UserRole).role:
               t.topLevelItem(i).foreground(2).color().name()
               for i in range(t.topLevelItemCount())}
        self.assertEqual(got["Wire"], TP.kind_color("Wire").name())
        self.assertEqual(got["Coil"], TP.kind_color("Schematic").name())
        # the key names each kind in its color
        key = self.win.trace_panel.key.text()
        for k in ("Schematic", "Footprint", "Wire", "PLC", "Terminal"):
            self.assertIn('%s">&#9632; %s' % (TP.kind_color(k).name(), k), key)
        self.assertIn(theme.is_dark(), (True, False))


if __name__ == "__main__":
    unittest.main()
