"""The first wire-group build of a sheet (wirenums._adjacency, 0.30.1): every wire's
connections and the taps kept apart, for both ways of joining taps at once, as every pair of
wires says (by_definition) and as asking wire by wire (_adjacent, edit by edit) gives them;
and the second way comes with the first, so a terminal's wires after the wire numbers aren't
read afresh."""
import random
import unittest

from kanzonascad import model as M
from kanzonascad import wirenums


def by_definition(sheet, split):
    """Every pair of wires looked at (no index), by what joins two wires: where an end of one
    is on the other, they are joined unless one is a tap kept apart there (an end tapped
    off the other, tap_at, with a number of its own, or, split, not keeping the other's)."""
    tol = wirenums.TOL
    ws = sheet.wires()
    adj, pairs = {}, {}

    def ends(x):
        return (x.points[0], x.points[-1])

    def an_end(x, p):
        return any(abs(p[0] - e[0]) <= tol and abs(p[1] - e[1]) <= tol for e in ends(x))

    def kept_apart(a, p, b):
        return an_end(a, p) and (a.own_num or (split and not a.same_num)) and \
            wirenums.tap_at(sheet, a, p, b)
    for a in ws:
        adj[a.id] = set()
        for b in ws:
            if b is a:
                continue
            at = [p for p in ends(a) if b.touches(p, tol)]
            for q in ends(b):
                if a.touches(q, tol) and not any(abs(q[0] - r[0]) <= tol and
                                                 abs(q[1] - r[1]) <= tol for r in at):
                    at.append(q)
            for p in at:
                ta, tb = kept_apart(a, p, b), kept_apart(b, p, a)
                for tap, off, yes in ((a, b, ta), (b, a, tb)):
                    if yes:
                        # (the tap's end there, its first when both are; the lower of the
                        # places it taps there)
                        end = tuple(next(e for e in ends(tap) if abs(p[0] - e[0]) <= tol and
                                         abs(p[1] - e[1]) <= tol))
                        k = (tap.id, off.id)
                        pairs[k] = min(pairs.get(k, end), end)
                if not ta and not tb:
                    adj[a.id].add(b.id)
    return adj, pairs


def one_by_one(sheet, split):
    pairs = {}
    adj = {w.id: wirenums._adjacent(sheet, w, split, pairs) for w in sheet.wires()}
    return adj, pairs


def random_sheet(rnd, n):
    """Wires on a coarse grid (ends on ends, corners and middles: Ts, runs straight through,
    double landings), a few a hair off, some with numbers of their own or keeping the wire's
    they tap, some asking to be a tap of the wire on their pin."""
    p = M.Project.new()
    s = p.sheets[0]
    with p.edit("wires") as ed:
        for _i in range(n):
            a = (rnd.randint(0, 12) * 0.5, rnd.randint(0, 8) * 0.5)
            pts = [a]
            for _k in range(rnd.choice([1, 1, 1, 2, 3])):
                q = pts[-1]
                d = rnd.randint(1, 6) * 0.5 * rnd.choice([-1, 1])
                pts.append((q[0] + d, q[1]) if rnd.random() < 0.5 else (q[0], q[1] + d))
            if rnd.random() < 0.05:
                pts[0] = (pts[0][0] + rnd.choice([-1, 1]) * 4e-7, pts[0][1])
            if len({tuple(q) for q in pts}) < len(pts):
                continue
            ed.add(s, M.Wire(pts, own_num=rnd.random() < 0.1, same_num=rnd.random() < 0.15,
                             pin_tap=rnd.random() < 0.1))
    return s


class FirstBuildTest(unittest.TestCase):
    def test_same_as_wire_by_wire(self):
        rnd = random.Random(301)
        taps = 0
        for _case in range(40):
            s = random_sheet(rnd, rnd.randint(5, 120))
            cur = {w.id: w for w in s.wires()}
            got = wirenums._adjacency(s, cur, (False, True))
            for split, (adj, pairs) in zip((False, True), got):
                want = by_definition(s, split)
                self.assertEqual((adj, pairs), want, "split %s" % split)
                self.assertEqual(one_by_one(s, split), want, "split %s" % split)
                taps += len(pairs)
        self.assertGreater(taps, 100)       # (the cases had taps to keep apart)

    def test_the_other_way_comes_with_it(self):
        s = random_sheet(random.Random(5), 200)
        first = wirenums._sheet_groups(s, True)         # (the wire numbers' way, "suffix")
        self.assertIsNotNone(getattr(s, "_wire_adj", None))
        got = wirenums._sheet_groups(s)                 # (a terminal's wires: the plain way)
        st = s._wire_adj_split, s._wire_adj
        s._wire_adj = s._wire_groups = None
        self.assertEqual(wirenums._sheet_groups(s), got)
        s._wire_adj_split = s._wire_groups_split = None
        self.assertEqual(wirenums._sheet_groups(s, True), first)
        self.assertEqual(sorted(s._wire_adj_split[2].items()), sorted(st[0][2].items()))


if __name__ == "__main__":
    unittest.main()
