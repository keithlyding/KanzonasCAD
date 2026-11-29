"""0.30.1: a terminal on no strip yet is called by the project's letter in the reports too: X?
in a project of IEC 60617 symbols (as the drawing shows it), TB? in a JIC one. Until then the
wiring list, the pull list, the terminal list and plan, the device wiring list and the report
sheets and files made from them still said TB? in an IEC project."""
import os
import tempfile
import unittest

from tests.test_pull import Builder

from kanzonascad import panelwiring, pull, report_sheets, reports, strips


class PlaceholderTest(unittest.TestCase):
    def setUp(self):
        self.b = Builder()

    def tearDown(self):
        self.b.close()

    def drawn(self, standard):
        """A pushbutton in the field wired to a terminal on no strip yet in the panel."""
        b = self.b
        if standard == "iec":
            with b.p.edit("IEC") as ed:
                ed.project_settings(dict(b.p.settings, symbol_standard="iec"))
        b.located(b.v.sheet(), "MCP")
        t = b.place("Terminal (IEC)" if standard == "iec" else "Terminal", (4, 7))
        pb = b.place("Pushbutton NO (IEC)" if standard == "iec" else "Pushbutton NO", (1, 7),
                     {"LOC": "FIELD"})
        b.wire(b.pins(pb)[1], b.pins(t)[0])
        term = b.v.sheet().entities[t]
        self.assertEqual(term.attrs.get("TAG", ""), "")
        return term

    def cells(self, rows):
        return [c for r in rows for c in r if isinstance(c, str)]

    def test_battery_check(self):
        """The battery's check (worked out from the standard and the letters table) holds."""
        from tests import battery_checks as BC
        self.drawn("iec")
        n = BC.CHECKED["placeholders follow the standard"]
        BC.placeholders_follow(self.b.p)
        self.assertEqual(BC.CHECKED["placeholders follow the standard"], n + 1)

    def test_iec_project_says_x(self):
        term = self.drawn("iec")
        self.assertEqual(term.tag_text().text, "X?")
        self.assertEqual(pull.landing_name(term, "1"), "X?")
        _h, rows = pull.table(self.b.p)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][6], "X?")                 # (lands at, in the panel)
        wires = reports.wire_rows(self.b.p)
        self.assertEqual(len(wires), 1)
        self.assertIn("X? (", wires[0][2])
        self.assertEqual([r[0] for r in reports.terminal_rows(self.b.p)], ["X?"])
        self.assertEqual([st.tag for st in strips.find(self.b.p)], ["X?"])
        self.assertTrue(strips.unassigned(strips.find(self.b.p)[0]))
        self.assertEqual({r[0] for r in strips.plan_rows(self.b.p)}, {"X?"})
        dev = self.cells(panelwiring.rows(self.b.p))
        self.assertIn("X?", dev)
        for key in report_sheets.kinds():
            _h, rows = report_sheets.table(self.b.p, key)
            self.assertFalse([c for c in self.cells(rows) if "TB?" in c], key)
        self.assertIn("X?", pull.html(self.b.p))
        self.assertNotIn("TB?", pull.html(self.b.p))
        path = os.path.join(tempfile.mkdtemp(), "wires.xlsx")
        reports.write_xlsx(path, reports.WIRE_HEAD, wires, "Wire list")
        import openpyxl
        got = [c.value for r in openpyxl.load_workbook(path).active.iter_rows() for c in r]
        self.assertTrue(any(isinstance(c, str) and "X? (" in c for c in got), got)

    def test_jic_project_still_says_tb(self):
        term = self.drawn("jic")
        self.assertEqual(term.tag_text().text, "TB?")
        self.assertEqual(pull.table(self.b.p)[1][0][6], "TB?")
        self.assertIn("TB? (", reports.wire_rows(self.b.p)[0][2])
        self.assertEqual([r[0] for r in reports.terminal_rows(self.b.p)], ["TB?"])
        self.assertEqual([st.tag for st in strips.find(self.b.p)], ["TB?"])
        self.assertIn("TB?", self.cells(panelwiring.rows(self.b.p)))

    def test_back_to_jic_says_tb_again(self):
        """Once the standard goes back to JIC, the reports say TB? again."""
        self.drawn("iec")
        with self.b.p.edit("JIC") as ed:
            ed.project_settings(dict(self.b.p.settings, symbol_standard="jic"))
        self.assertEqual(pull.table(self.b.p)[1][0][6], "TB?")
        self.assertEqual([st.tag for st in strips.find(self.b.p)], ["TB?"])


if __name__ == "__main__":
    unittest.main()
