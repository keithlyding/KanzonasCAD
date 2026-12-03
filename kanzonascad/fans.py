"""Fan in/out (the owner, Dec 2 2026: "I was going to do the fan in/out for the wires"): a
cable's conductors fanned out at each end. At one end each wire ends on a numbered marker,
the markers drawn converging on the cable's point; at the other end the same cable's markers
of the same numbers. A marker is a connector (wiring "link") named by its cable and number
(W2101-3): the two markers of one name are one wire, with one wire number through. They show
their number, not a cross-reference. The pull list gives their conductors the cable's name.
No Qt."""

import math

from . import model as M

MARKER = "Fan in/out marker"


def is_marker(e):
    return isinstance(e, M.Insert) and e.block == MARKER


def name_of(cable, n):
    """A marker's name: its cable and conductor number (W2101-3)."""
    return "%s-%s" % (cable, n)


def markers(project):
    """{cable: {conductor number: [(sheet, marker)]}} of the project's fan in/out markers."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block != MARKER:
                continue
            cable = (e.attrs.get("CABLE") or "").strip().upper()
            n = (e.attrs.get("COND") or "").strip()
            # (a copy's name is left blank to type, as a connector's: tags.retag_copies)
            if cable and n and (e.attrs.get("TAG") or "").strip():
                out.setdefault(cable, {}).setdefault(n, []).append((s, e))
    return out


def next_cable(project, sheet):
    """The cable name offered: W, the sheet's page and the next two digits free (W2101 on page
    21), passing over the fan cables and pull-list cable tags the project has."""
    used = set(markers(project))
    for c in (project.settings.get("cables") or {}).values():
        if isinstance(c, dict) and c.get("tag"):
            used.add(str(c["tag"]).strip().upper())
    page = project.sheet_number(sheet) or "1"
    n = 1
    while ("W%s%02d" % (page, n)).upper() in used:
        n += 1
    return "W%s%02d" % (page, n)


def _near_end(w, q):
    """The end of wire w nearer q: (its point, the next point in from it)."""
    a, b = w.points[0], w.points[-1]
    if math.hypot(a[0] - q[0], a[1] - q[1]) <= math.hypot(b[0] - q[0], b[1] - q[1]):
        return a, w.points[1]
    return b, w.points[-2]


def ends(sheet, wires, q):
    """[(wire, its end nearer q)] of the wires to fan in toward the point q, in conductor order:
    from the left-hand side as seen going toward q (top to bottom for wires coming in from the
    left). A wire with a marker on that end already is left out."""
    got = []
    for w in wires:
        if not isinstance(w, M.Wire) or len(w.points) < 2:
            continue
        p, _in = _near_end(w, q)
        if any(is_marker(e) and any(math.hypot(pp[0] - p[0], pp[1] - p[1]) <= 1e-6
                                    for _n, pp in e.pin_points())
               for e in sheet.query_point(p, 1e-6)):
            continue
        got.append((w, p))
    if not got:
        return []
    cx = sum(p[0] for _w, p in got) / len(got)
    cy = sum(p[1] for _w, p in got) / len(got)
    dx, dy = q[0] - cx, q[1] - cy
    if math.hypot(dx, dy) < 1e-9:
        dx, dy = 1.0, 0.0
    side = (-dy, dx)                    # (the left-hand side going toward q)
    return sorted(got, key=lambda t: (-(t[1][0] * side[0] + t[1][1] * side[1]),
                                      t[1][0], t[1][1]))


def place(ed, project, sheet, defn, items, q, cable, layer=None):
    """In edit ed: a marker of cable on each (wire, end) of items, numbered 1, 2, 3... in that
    order, and a line from each to q (the cable's point), on layer (else the wire's). Returns
    [marker]."""
    defn = M.ensure_block(ed, project, defn)
    if "SYMBOLS" not in project.layers:
        ed.layer("SYMBOLS", None, M.Layer("SYMBOLS", M.ADAPTIVE).to_dict())
    cable = cable.strip().upper()
    tag_h = project.settings.get("tag_height") * sheet.k()
    out = []
    for i, (w, p) in enumerate(items, 1):
        attrs = {"TAG": name_of(cable, i), "CABLE": cable, "COND": str(i)}
        ins = M.Insert(defn.name, p, 0.0, 1.0, False, attrs, defn, tag_h,
                       layer="SYMBOLS")
        out.append(ed.add(sheet, ins))
        if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-9:
            ed.add(sheet, M.Line(p, q, layer=layer or w.layer))
    return out


def unmatched(project, cable):
    """The conductor numbers of cable with a marker at one end only, and those with more than
    two: ([number...], [number...]) in number order."""
    got = markers(project).get(cable.strip().upper(), {})
    key = lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0, n)
    return (sorted((n for n, ms in got.items() if len(ms) == 1), key=key),
            sorted((n for n, ms in got.items() if len(ms) > 2), key=key))


def by_group(conns):
    """{wire group key: [cable]} of the fan markers among wirenums._assemble's off-sheet
    connectors conns ({name: [group key, [(sheet, connector id, block name, on a wire)]]}):
    the pull list names a conductor's cable by them."""
    out = {}
    for g, ends in conns.values():
        if g is None:
            continue
        for s, cid, block, _on in ends:
            if block != MARKER:
                continue
            e = s.entities.get(cid)
            cable = (e.attrs.get("CABLE") or "").strip().upper() if e is not None else ""
            got = out.setdefault(g, [])
            if cable and cable not in got:
                got.append(cable)
    return out
