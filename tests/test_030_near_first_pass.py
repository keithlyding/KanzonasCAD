"""The first near-miss pass over a sheet (nearmiss.found_keyed with nothing worked out yet: the
first edit after a project is opened works it out for every sheet) works out only the wire
ends and pins whose x or y has another close by (nearmiss._could_miss), and finds exactly what
working out every one of them finds. Up to 0.30 it looked every end and pin up in the sheet's
index: 0.1 s for the 38,000 of a project of 24 sheets, 0.25 s and more on the build's Linux
computer, most of a device retagged on it (selftest "speed budget (panel wiring)")."""
import random
import shutil
import tempfile
import unittest

from kanzonascad import model as M
from kanzonascad import nearmiss
from kanzonascad.library import Library


def every_one(sheet):
    """found_keyed worked out for every wire end and pin of sheet, as up to 0.30."""
    out = {}
    for w in sheet.wires():
        for i in (0, -1):
            m = nearmiss._work_out(sheet, ("end", w.id, i), w, i)
            if m is not None:
                out[("end", w.id, i)] = m
    for e in sheet.inserts():
        if nearmiss._has_pins(e):
            for n, q in e.pin_points():
                m = nearmiss._work_out(sheet, ("pin", e.id, n), e, q)
                if m is not None:
                    out[("pin", e.id, n)] = m
    return out


def first_pass(sheet):
    for k in ("_near", "_near_state", "_near_list"):
        if hasattr(sheet, k):
            delattr(sheet, k)
    return nearmiss.found_keyed(sheet)


# how far a point is put off another: joined, rounding, round TOL, near misses, round NEAR,
# farther
OFFS = (0.0, 1e-12, 1e-9, 3e-7, 9e-7, 1.1e-6, 2e-6, 0.001, 0.005, 0.0099, 0.00999, 0.0101,
        0.02, 0.25)


class FirstPassTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        lib = Library(cls.tmp)
        cls.coil = lib.get("symbol", "Relay coil")
        cls.cb = lib.get("symbol", "Circuit breaker 1-pole")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def sheet(self, rnd, n):
        """A sheet of n wires and n / 4 symbols, the corners of wires and the pins on a 1/4"
        grid, each put off it by one of OFFS across or up (or both), runs across, up and down,
        slanted, a hair off straight (1e-10), and a hair long; symbols at any of 0, 45, 90
        and 30 degrees."""
        s = M.Project.new().sheets[0]

        def at():
            x, y = rnd.randrange(40) * 0.25, rnd.randrange(40) * 0.25
            k = rnd.random()
            if k < 0.5:
                x += rnd.choice(OFFS) * rnd.choice((-1, 1))
            if k > 0.3:
                y += rnd.choice(OFFS) * rnd.choice((-1, 1))
            return (x, y)
        ends = []
        for _i in range(n):
            a = at() if not ends or rnd.random() < 0.5 else rnd.choice(ends)
            k = rnd.random()
            if k < 0.35:
                b = (a[0] + rnd.choice((-1, 1)) * rnd.randrange(1, 12) * 0.25, a[1])
            elif k < 0.7:
                b = (a[0], a[1] + rnd.choice((-1, 1)) * rnd.randrange(1, 12) * 0.25)
            elif k < 0.8:
                b = (a[0] + rnd.choice((0.25, 0.5, 1.0)), a[1] + rnd.choice((1e-10, 0.25)))
            elif k < 0.9:
                b = (a[0] + rnd.choice((1e-7, 1e-5, 4e-5, 0.003)), a[1])
            else:
                b = at()
            pts = [a, b]
            if rnd.random() < 0.3:
                pts.append((b[0], b[1] + rnd.choice((0.25, -0.5, 0.0101, 0.005))))
            if pts[0] == pts[1]:
                continue
            w = M.Wire(pts)
            s._put(w)
            ends += [w.points[0], w.points[-1]]
        for _i in range(n // 4):
            d = rnd.choice((self.coil, self.cb))
            p = rnd.choice(ends) if rnd.random() < 0.4 else at()
            e = M.Insert(d.name, p, angle=rnd.choice((0.0, 45.0, 90.0, 30.0)), defn=d,
                         attrs={"TAG": "CR%d" % _i})
            s._put(e)
            if rnd.random() < 0.4:
                q = e.pin_points()[-1][1]
                s._put(M.Wire([q, (q[0] + 0.5, q[1])]))
        return s

    def test_same_as_every_one_worked_out(self):
        rnd = random.Random(30)
        found = 0
        for _k in range(60):
            s = self.sheet(rnd, rnd.choice((20, 80, 300)))
            want = every_one(s)
            self.assertEqual(first_pass(s), want)
            found += len(want)
        self.assertGreater(found, 200)      # (near misses of every kind among them)

    def test_a_sheet_on_the_grid_works_out_none(self):
        # (the panel wiring self-test's sheets: 50 devices, 500 wires, nothing close)
        s = M.Project.new().sheets[0]
        for i in range(50):
            x, y = 1.0 + (i % 5) * 3.0, 1.0 + (i // 5) * 0.9
            c = M.Insert(self.coil.name, (x + 1.8, y), defn=self.coil, attrs={"TAG": "M%d" % i})
            s._put(c)
            q = c.pin_points()[0][1]
            for j in range(4):
                s._put(M.Wire([(q[0] - 0.25 * (j + 1), q[1]), (q[0] - 0.25 * j, q[1])]))
        calls = []
        was = nearmiss._work_out
        nearmiss._work_out = lambda *a: calls.append(a) or was(*a)
        try:
            self.assertEqual(first_pass(s), {})
        finally:
            nearmiss._work_out = was
        self.assertEqual(calls, [])
        # (one wire put 0.005" up: off a pin and the next wire; only the ends and pins of its
        # row worked out, 50 of the 500)
        w = s.wires()[0]
        s._put(w.copy(points=[(x, y + 0.005) for x, y in w.points]))
        nearmiss._work_out = lambda *a: calls.append(a) or was(*a)
        try:
            got = first_pass(s)
        finally:
            nearmiss._work_out = was
        self.assertEqual(got, every_one(s))
        self.assertTrue(got)
        self.assertEqual(len(calls), 50)


if __name__ == "__main__":
    unittest.main()
