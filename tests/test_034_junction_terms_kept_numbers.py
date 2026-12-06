"""Terminals on junctions doesn't take a number its strip's kept layout still names (the long
battery, 0.34, seed 8206): terminal 1 of a jumper [1, 2, 3] erased, its place kept in the
strip's order and jumper; the command numbered a new bus's first terminal 1, and that bus was
bridged to the first one through the kept jumper."""
import unittest

from tests.test_junction_terminals import TerminalsOnJunctionsTest

from kanzonascad import strips


class KeptNumbersTest(TerminalsOnJunctionsTest):
    def test_a_number_kept_in_the_layout_isnt_taken(self):
        d = self.bus()
        self.run_on(d["S1"], "TB6")
        one = [e for e in self.terminals("TB6") if e.attrs["TERM"] == "1"][0]
        with self.p.edit("erase TB6:1, its place kept") as ed:
            ed.remove(self.s, one.id)
            ed.project_settings({strips.SETTING: {"tag:TB6": {
                "order": ["1", "2", "3"], "jumpers": [["1", "2", "3"]]}}})
        two = self.p.make_sheet("Two")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(two)
        self.v.show_sheet(two.id)
        d2 = self.bus(s=two)
        self.run_on(d2["S2"], "TB6")
        new = sorted(e.attrs["TERM"] for e in two.inserts() if e.attrs.get("TAG") == "TB6")
        self.assertTrue(new)
        self.assertNotIn("1", new)
        st = next(x for x in strips.find(self.p) if x.tag.upper() == "TB6")
        for g in st.jumpers:
            self.assertFalse(set(g) & set(new) and set(g) & {"2", "3"},
                             "the new bus bridged to the first: %r" % (st.jumpers,))


def load_tests(_loader, _tests, _pattern):
    # (only this test: the others KeptNumbersTest has are TerminalsOnJunctionsTest's own, run
    # in their own file)
    return unittest.TestSuite([KeptNumbersTest("test_a_number_kept_in_the_layout_isnt_taken")])


if __name__ == "__main__":
    unittest.main()
