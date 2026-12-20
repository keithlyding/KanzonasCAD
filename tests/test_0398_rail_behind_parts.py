"""DIN rail hidden behind the parts on it (Benji, Dec 18 2026: "I used a wipeout to hide the din
rail behind devices ... You can see I forgot to extend the wipeout on slot 6 when I added it.
If there was a per sheet or per dinrail setting to hide din rail if it's behind a printing
layer, basically don't hide if it's behind the non-printing airgaps layer"): a rail with Hidden
behind parts on is drawn without what lies inside each footprint's outline (the hull of its
pieces on layers that print), on the screen, in prints and in PDFs; a part moved onto or off
it draws the rail again; rails drawn before keep being drawn whole; DINRAIL draws new ones
hidden behind parts; the rail's Properties... switches it."""
import math
import unittest

from tests.util import APP

from kanzonascad import model as M
from kanzonascad import railhide as RH
from kanzonascad import render as R

TS35 = M.RAIL_PROFILES["TS35x7.5"]


def rail(a=(0, 0), b=(10, 0), hide=True):
    _n, w, d = TS35
    return M.Rail(a, b, "TS35x7.5", w, d, attrs={"HIDE": "1"} if hide else {})


def body(w=1.0, h=3.0, airgap=0.0):
    """A footprint w wide and h tall centered on its origin, with an AIRGAPS rectangle airgap
    bigger all round (the layer's Print off)."""
    ents = [M.Polyline([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)],
                       True)]
    layers = {}
    if airgap:
        g = airgap
        ents.append(M.Polyline([(-w / 2 - g, -h / 2 - g), (w / 2 + g, -h / 2 - g),
                                (w / 2 + g, h / 2 + g), (-w / 2 - g, h / 2 + g)], True,
                               layer="AIRGAPS"))
        layers = {"AIRGAPS": {"color": "#ff0000", "plot": False}}
    d = M.BlockDef("Relay %g" % w, "footprint", ents)
    d.layers = layers
    return d


def segments(parts):
    out = []
    for e in parts:
        if isinstance(e, M.Line):
            out.append((e.p1, e.p2))
        else:
            pts = e.points + ([e.points[0]] if e.closed else [])
            out += list(zip(pts, pts[1:]))
    return out


def length(parts):
    return sum(math.dist(a, b) for a, b in segments(parts))


def project_with(*ents, filler=0):
    p = M.Project.new()
    s = p.sheets[0]
    with p.edit("draw") as ed:
        for e in ents:
            if isinstance(e, M.Insert):
                M.ensure_block(ed, p, e.defn)
            ed.add(s, e)
            for i in range(filler):     # (the next one in another of the renderer's chunks)
                ed.add(s, M.Line((50, i * 0.1), (51, i * 0.1)))
    return p, s


def drawn(r, eid):
    """How many path elements the renderer holds in eid's chunk."""
    ch = r.chunks.get(eid // R.CHUNK)
    return sum(path.elementCount() for pl in ch.strokes.values() for path in pl.paths)


class RailBehindPartsTest(unittest.TestCase):
    def test_hidden_inside_the_part_only(self):
        r = rail()
        ins = M.Insert(body().name, (5, 0), defn=body())
        shown = RH.visible_parts(r, [RH.outline(ins, lambda n: True)])
        # (its two long edges and two lips lose the part's width; the slots under it go)
        cut = length(r.parts()) - length(shown)
        under = [s for s in r._slots()[0] if s[1] > 4.5 and s[0] < 5.5]
        self.assertTrue(under)
        self.assertGreater(cut, 4 * 1.0 - 1e-6)
        for a, b in segments(shown):
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            self.assertFalse(4.5 + 1e-6 < m[0] < 5.5 - 1e-6, (a, b))
        # (beside it, all of it)
        self.assertEqual(RH.visible_parts(r, []), r.parts())

    def test_an_airgaps_layer_that_doesnt_print_hides_nothing(self):
        d = body(airgap=0.5)
        ins = M.Insert(d.name, (5, 0), defn=d, layer="PANEL")
        prints = {"AIRGAPS": False}
        o = RH.outline(ins, lambda n: prints.get(n, True))
        self.assertAlmostEqual(min(q[0] for q in o), 4.5)
        self.assertAlmostEqual(max(q[0] for q in o), 5.5)
        prints["AIRGAPS"] = True
        o = RH.outline(ins, lambda n: prints.get(n, True))
        self.assertAlmostEqual(min(q[0] for q in o), 4.0)

    def test_turned_rail_and_part(self):
        r = rail((1, 1), (8, 8))
        ins = M.Insert(body().name, (4.5, 4.5), angle=30, defn=body())
        o = RH.outline(ins, lambda n: True)
        shown = RH.visible_parts(r, [o])
        self.assertLess(length(shown), length(r.parts()) - 1.0)
        for a, b in segments(shown):
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            self.assertFalse(_strictly_in(m, o), (a, b))

    def test_the_screen_draws_it_again_when_a_part_moves_off(self):
        r = rail()
        d = body()
        ins = M.Insert(d.name, (5, 0), defn=d, layer="PANEL")
        p, s = project_with(r, ins, filler=300)
        self.assertNotEqual(r.id // R.CHUNK, ins.id // R.CHUNK)
        ren = R.SheetRenderer(p, s)
        ren._refresh()
        behind = drawn(ren, r.id)
        with p.edit("move") as ed:
            ed.change(s, ins.copy(pos=[5, 20]))
        ren._refresh()
        whole = drawn(ren, r.id)
        self.assertGreater(whole, 0)
        self.assertNotEqual(behind, whole)
        # (moved back: as before)
        with p.edit("back") as ed:
            ed.change(s, s.entities[ins.id].copy(pos=[5, 0]))
        ren._refresh()
        self.assertEqual(drawn(ren, r.id), behind)
        # (the same rail drawn whole, Hidden behind parts off)
        with p.edit("off") as ed:
            ed.change(s, RH.with_hide(s.entities[r.id], False))
        ren._refresh()
        self.assertEqual(drawn(ren, r.id), whole)

    def test_drawn_again_when_a_part_made_later_has_an_old_ones_id(self):
        """(the sweep, 0.40, seeds 13902 and 13903: the parts over a rail were known by their
        id(), which a part made later has once the one drawn with is gone: the rail left
        drawn as before the part moved) Every id() alike here, as after such a reuse: the
        rail is drawn as a fresh renderer draws it."""
        from unittest import mock
        r = rail()
        d = body()
        ins = M.Insert(d.name, (5, 0), defn=d, layer="PANEL")
        p, s = project_with(r, ins, filler=300)
        ren = R.SheetRenderer(p, s)
        with mock.patch.object(R, "id", lambda _o: 0, create=True):
            ren._refresh()
            with p.edit("move") as ed:
                ed.change(s, ins.copy(pos=[0, 0]))
            ren._refresh()
        fresh = R.SheetRenderer(p, s)
        fresh._refresh()
        self.assertEqual(drawn(ren, r.id), drawn(fresh, r.id))

    def test_older_rails_are_drawn_whole_new_ones_hide(self):
        self.assertFalse(RH.hides(rail(hide=False)))
        from kanzonascad import commands as C
        cmd = C.RailCmd.__new__(C.RailCmd)

        class Ctx:
            project = M.Project.new()
        cmd.ctx = Ctx()
        self.assertTrue(RH.hides(cmd.make((0, 0), (5, 0))))
        # (saved and opened: kept)
        again = M.Entity.from_dict(cmd.make((0, 0), (5, 0)).to_dict())
        self.assertTrue(RH.hides(again))

    def test_properties_switches_it(self):
        from kanzonascad.dialogs import RunPropertiesDialog
        p = M.Project.new()
        r = rail(hide=False)
        dlg = RunPropertiesDialog(None, p, r)
        self.assertFalse(dlg.behind.isChecked())
        dlg.behind.setChecked(True)
        (new,) = dlg.changed()
        self.assertTrue(RH.hides(new))
        dlg = RunPropertiesDialog(None, p, new)
        self.assertTrue(dlg.behind.isChecked())
        dlg.behind.setChecked(False)
        (back,) = dlg.changed()
        self.assertFalse(RH.hides(back))
        self.assertNotIn("HIDE", back.attrs)
        dlg.deleteLater()
        self.assertTrue(APP)


def _strictly_in(q, poly):
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) <= 1e-7:
            return False
    return True


if __name__ == "__main__":
    unittest.main()
