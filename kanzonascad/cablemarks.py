"""Cables marked across their conductors' wires (model.CableMark, the CABLEMARK command; the
owner, Dec 15 2026: a 480V circuit drawn as wires from a terminal block in the panel to a
disconnect and a motor in the field, a four-conductor cable in fact, marked without Fan
in/out). A mark's conductors are the wires its line crosses, worked out when asked, so a mark
follows the wires as they are edited; marks of one name are one cable (one end marked on a
page, or both ends of a long run). No Qt here."""
from . import geometry as G
from . import model as M


def is_mark(e):
    return isinstance(e, M.CableMark)


def marks(project):
    """[(sheet, mark)] of every cable mark in the project, sheet by sheet."""
    return [(s, e) for s in project.sheets for e in s.entities.values() if is_mark(e)]


def crossed(sheet, mark):
    """The wires of sheet that mark's line crosses (a wire it only touches at an end counts:
    the line drawn up to the last wire), in the order they come from p1 to p2."""
    a, b = mark.p1, mark.p2
    box = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    hits = []
    for w in sheet.query(box):
        if not isinstance(w, M.Wire):
            continue
        pts = w.points
        best = None
        for i in range(len(pts) - 1):
            for q in G.segment_intersections(a, b, pts[i], pts[i + 1]):
                d = G.dist(a, q)
                if best is None or d < best:
                    best = d
        if best is not None:
            hits.append((best, w))
    hits.sort(key=lambda t: (t[0], t[1].id))
    return [w for _d, w in hits]


def cables(project):
    """{name: {"type": its type (the first mark's that has one), "marks": [(sheet, mark)]}} of
    the named cable marks, by name."""
    out = {}
    for s, e in marks(project):
        if not e.cable:
            continue
        got = out.setdefault(e.cable, {"type": "", "marks": []})
        got["marks"].append((s, e))
        if e.ctype and not got["type"]:
            got["type"] = e.ctype
    return out


def by_group(project, gs):
    """{wire group key: [cable name]} of wirenums._assemble's groups gs ({group key: [(sheet,
    [wires])]}) that a named cable mark crosses: the pull list names their conductors by it."""
    where = {}
    for g, nodes in gs.items():
        for s, ws in nodes:
            for w in ws:
                where[(s.id, w.id)] = g
    out = {}
    for s, e in marks(project):
        if not e.cable:
            continue
        for w in crossed(s, e):
            g = where.get((s.id, w.id))
            if g is None:
                continue
            got = out.setdefault(g, [])
            if e.cable not in got:
                got.append(e.cable)
    return out


def types(project):
    """{cable name: type} of the named cable marks that have a type."""
    return {name: c["type"] for name, c in cables(project).items() if c["type"]}


def used_names(project):
    """The cable names the project has: its cable marks' (for the next one offered)."""
    return set(cables(project))
