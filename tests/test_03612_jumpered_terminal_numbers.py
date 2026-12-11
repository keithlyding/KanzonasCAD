"""Wires leaving terminals jumpered together into a bus are numbered off the wire feeding them,
-1, -2... in order; wires leaving any other terminal (single level, even two to four of them
side by side for a motor) take numbers of their own (the owner, Dec 11 2026: "the single level
that are combined into 2 or three or four, like for a motor, are still just single level
terminal blocks. The ones that need to have the -1, -2, etc are the ones that are jumpered
together to make a bus"). Project properties' "Off the feeding wire where terminals are
jumpered", the default for new projects; a terminal can say otherwise in the Properties panel
(Wires leaving it)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import strips
from kanzonascad import wirenums


class JumperedTerminalNumbersTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, y, num):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, "6,%g" % y)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        t = list(self.s.inserts())[-1]
        with self.p.edit("number") as ed:
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB5", TERM=num)))
        return self.s.entities[t.id]

    def three(self, feed=True):
        """Terminals TB5-1, 2 and 3 one above the other, a wire into TB5-1, one out of each:
        (the feeding wire's id, [the wires out])."""
        ts = [self.terminal(y, n) for y, n in ((8, "1"), (7, "2"), (6, "3"))]
        outs = []
        with self.p.edit("wires") as ed:
            q = sorted(q for _n, q in ts[0].pin_points())
            f = ed.add(self.s, M.Wire([(2, q[0][1]), q[0]])) if feed else None
            for t in ts:
                q = sorted(q for _n, q in t.pin_points())
                outs.append(ed.add(self.s, M.Wire([q[-1], (12, q[-1][1])])).id)
        return (f.id if f else None), outs, ts

    def jumper(self, picked):
        tb = next(x for x in strips.find(self.p) if x.tag == "TB5")
        lay = strips.Layout(tb)
        lay.add_jumper(picked)
        with self.p.edit("Terminal strips") as ed:
            strips.apply(ed, self.p, [lay])

    def nums(self, ids):
        return [self.s.entities[i].num for i in ids]

    def test_new_projects_number_jumpered_terminals(self):
        self.assertEqual(wirenums.terminal_mode(self.p), "jumpered")
        d = self.p.to_dict()
        del d["settings"]["terminal_numbers"]
        self.assertEqual(M.Project.from_dict(d).settings["terminal_numbers"], "own")

    def test_terminals_on_no_jumper_give_numbers_of_their_own(self):
        f, outs, _ts = self.three()
        feed = self.s.entities[f].num
        got = self.nums(outs)
        self.assertEqual(len(set(got + [feed])), 4)
        self.assertFalse(any(n.startswith(feed + "-") for n in got))

    def test_jumpered_terminals_are_one_bus_counted_off_the_feeder(self):
        f, outs, _ts = self.three()
        self.jumper([0, 1, 2])
        feed = self.s.entities[f].num
        self.assertEqual(self.nums(outs), [feed + "-1", feed + "-2", feed + "-3"])
        # (the jumper taken off: numbers of their own again)
        self.p.undo()
        self.assertFalse(any(n.startswith(feed + "-") for n in self.nums(outs)))

    def test_only_the_terminals_on_the_jumper(self):
        f, outs, _ts = self.three()
        self.jumper([0, 1])
        feed = self.s.entities[f].num
        got = self.nums(outs)
        self.assertEqual(got[:2], [feed + "-1", feed + "-2"])
        self.assertFalse(got[2].startswith(feed + "-"))

    def test_a_terminal_set_on_its_own(self):
        # (TB5-2 fed by its own wire, a wire leaving it: the count and the terminal's number
        # differ there)
        _f, outs, ts = self.three(feed=False)
        t = ts[1]
        q = sorted(q for _n, q in t.pin_points())
        with self.p.edit("feed") as ed:
            f = ed.add(self.s, M.Wire([(2, q[0][1]), q[0]])).id
        feed = self.s.entities[f].num
        # (Properties panel, Wires leaving it, on TB5-2 alone)
        fields = dict((fl.key, fl) for _t, fs in props_panel.fields_for(
            self.win, self.p, self.s, [t]) for fl, _v, _vr in fs)
        self.assertIn("wire_nums", fields)
        for how, want in (("count", feed + "-1"), ("suffix", feed + "-2"), ("own", None)):
            with self.p.edit("Properties") as ed:
                fields["wire_nums"].put(ed, self.s, self.s.entities[t.id], how)
            self.assertEqual(self.s.entities[t.id].wire_nums, how)
            got = self.nums(outs)[1]
            if want is None:
                self.assertFalse(got.startswith(feed + "-"))
            else:
                self.assertEqual(got, want)
        # (kept through saving and opening)
        back = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(back.sheets[0].entities[t.id].wire_nums, "own")

    def test_a_terminal_set_to_numbers_of_their_own_on_a_jumper(self):
        # (its own choice first: the project's jumpered numbering leaves its wires alone)
        f, outs, ts = self.three()
        with self.p.edit("own") as ed:
            ed.change(self.s, self.s.entities[ts[2].id].copy(wire_nums="own"))
        self.jumper([0, 1, 2])
        feed = self.s.entities[f].num
        got = self.nums(outs)
        self.assertEqual(got[:2], [feed + "-1", feed + "-2"])
        self.assertFalse(got[2].startswith(feed + "-"))

    def test_a_wire_from_the_terminal_on_a_jumper(self):
        # (its Wire number window's From the terminal: the feeder's and its terminal's)
        f, outs, ts = self.three()
        with self.p.edit("from the terminal") as ed:
            ed.change(self.s, self.s.entities[outs[1]].copy(from_term=True))
            t = self.s.entities[ts[1].id]
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TERM="7")))
        self.jumper([0, 1, 2])
        feed = self.s.entities[f].num
        self.assertEqual(self.nums(outs), [feed + "-1", feed + "-7", feed + "-3"])

    def test_the_field_is_for_terminals_only(self):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "3,3")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        coil = [e for e in self.s.inserts() if e.block == "Relay coil"][0]
        keys = [fl.key for _t, fs in props_panel.fields_for(self.win, self.p, self.s, [coil])
                for fl, _v, _vr in fs]
        self.assertNotIn("wire_nums", keys)


if __name__ == "__main__":
    unittest.main()
