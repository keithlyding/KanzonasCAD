"""Terminals on junctions (TERMJ; the owner, Dec 1 2026: "a new command that puts jumpered
terminals on many junctions at once, numbered in order along the strip"; his page 11, a 10004
bus feeding S1 of several drives through one jumpered strip and S2 through another). No Qt.

Which junctions: on the sheet shown, those the selected wires branch off from (a selected
wire's end on a junction, where it is the branch, not the run); on sheets picked from a list,
every junction on the wire numbers typed (a number, or a tap of it: 10004, 10004-1...). A
junction that has a strip's terminal on it already is left as it is. Never every junction of
the project: not every tap is a terminal.

Each goes as Insert puts a terminal on a junction (wires.on_junction): its middle on the
junction, turned along the run, no wire cut. Numbered on the strip in order along each bus from
its start (the end on a symbol's pin, the source; else its first end in reading order),
sheets in order, from the lowest free number (or one typed), passing over numbers the strip
has. Terminals of one strip on one wire are jumpered by the strip (strips.find)."""

import heapq
import math
import re

from . import geometry as G
from . import model as M
from . import wires as W


def _key(p):
    return (round(p[0], 9), round(p[1], 9))


def _has_terminal(sheet, q):
    return bool(W.terminals_at(sheet, q))


def branch_junctions(sheet, ws):
    """[point] of the junctions the wires ws (of sheet) branch off from: an end of one of them
    on a junction where it is a branch (wires.run_and_branch), with no terminal there yet;
    each once, in no particular order."""
    out, seen = [], set()
    ids = {w.id for w in ws}
    for w in ws:
        for q in (w.points[0], w.points[-1]):
            k = _key(q)
            if k in seen or W.junction_ways(sheet, q) is None or _has_terminal(sheet, q):
                continue
            _run, branch = W.run_and_branch(sheet, q)
            if any(b.id in ids for b in branch):
                seen.add(k)
                out.append(tuple(q))
    return out


def _of_number(num, wanted):
    """Is wire number num one of wanted, or a tap of one (10004-1, 10004a, 10004-1a)?"""
    t = (num or "").strip().upper()
    for n in wanted:
        if t == n or (t.startswith(n) and not t[len(n)].isdigit()):
            return True
    return False


def numbered_junctions(sheet, numbers):
    """[point] of every junction of sheet with a wire numbered one of numbers (or a tap of
    one) at it, with no terminal there yet."""
    wanted = [n.strip().upper() for n in numbers if n.strip()]
    out, seen = [], set()
    for w in sheet.wires():
        if not _of_number(w.num, wanted):
            continue
        # (a wire's ends, and other wires' ends on its middle: where it can meet a junction)
        cands = [w.points[0], w.points[-1]]
        x0, y0, x1, y1 = w.bbox()
        for o in sheet.query((x0 - W.TOL, y0 - W.TOL, x1 + W.TOL, y1 + W.TOL)):
            if isinstance(o, M.Wire) and o.id != w.id:
                cands += [q for q in (o.points[0], o.points[-1]) if w.touches(q, W.TOL)]
        for q in cands:
            k = _key(q)
            if k in seen:
                continue
            seen.add(k)
            if W.junction_ways(sheet, q) is not None and not _has_terminal(sheet, q):
                out.append(tuple(q))
    return out


def _natural(t):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", t or "")
            if x]


def _along(sheet, group, points):
    """{point key: distance along the wires of group (a list of wires joined into one) from
    its start}: the start an end on a pin of a symbol that isn't a strip's terminal (the
    source), else the bus's own first end in reading order (top to bottom, left to right; the
    run at the points asked), else any end so."""
    ends = {}
    for w in group:
        for q in (w.points[0], w.points[-1]):
            ends.setdefault(_key(q), (tuple(q), 0))
            ends[_key(q)] = (tuple(q), ends[_key(q)][1] + 1)
    # (a free end: one wire's only, not on another wire's middle)
    free = [q for k, (q, n) in ends.items()
            if n == 1 and not any(o.touches(q, W.TOL) for o in group
                                  if not (_key(o.points[0]) == k or _key(o.points[-1]) == k))]
    if not free:
        free = [q for q, _n in ends.values()]

    def on_source(q):
        return any(W.terminal_middle(e) is None for e, _n in W.pins_on(sheet, q))
    # (with no source, the bus's own ends before the drops': the run at the junctions asked)
    runs = {w.id for q in points for w in W.run_and_branch(sheet, q)[0]}
    own = [q for q in free if any(w.id in runs and _key(q) in (_key(w.points[0]),
                                                                 _key(w.points[-1]))
                                  for w in group)]
    src = [q for q in free if on_source(q)] or own or free
    start = min(src, key=lambda q: (-round(q[1], 6), round(q[0], 6)))
    # the wires as a graph: their points, and other wires' ends and the asked points on them
    marks = [q for q, _n in ends.values()] + list(points)
    adj = {}
    for w in group:
        for a, b in zip(w.points, w.points[1:]):
            L = G.dist(a, b)
            if L <= W.TOL:
                continue
            on = {(0.0, _key(a)), (L, _key(b))}
            for q in marks:
                if G.dist_to_segment(q, a, b) <= W.TOL:
                    on.add((G.dist(a, q), _key(q)))
            on = sorted(on)
            for (da, ka), (db, kb) in zip(on, on[1:]):
                if ka != kb:
                    adj.setdefault(ka, []).append((db - da, kb))
                    adj.setdefault(kb, []).append((db - da, ka))
    dist = {_key(start): 0.0}
    todo = [(0.0, _key(start))]
    while todo:
        d, k = heapq.heappop(todo)
        if d > dist.get(k, float("inf")):
            continue
        for step, n in adj.get(k, ()):
            if d + step < dist.get(n, float("inf")):
                dist[n] = d + step
                heapq.heappush(todo, (d + step, n))
    return dist


def ordered(project, items):
    """items [(sheet, junction point)] in the order they are numbered: sheets in order; on a
    sheet, bus by bus (the wires joined at them; the bus whose lowest wire number comes first,
    first), along each bus from its start (_along)."""
    from . import wirenums
    order = {s.id: i for i, s in enumerate(project.sheets)}
    by_bus = {}
    for s, q in items:
        roots = wirenums._sheet_groups(s)
        run, branch = W.run_and_branch(s, q)
        r = next((roots[w.id] for w in run + branch if w.id in roots), None)
        by_bus.setdefault((s.id, r), (s, []))[1].append(q)
    out = []
    for (sid, r), (s, qs) in by_bus.items():
        roots = wirenums._sheet_groups(s)
        group = [w for w in s.wires() if roots.get(w.id) == r]
        low = min((_natural(w.num or "~") for w in group), default=[])
        dist = _along(s, group, qs)
        for q in qs:
            out.append(((order.get(sid, 0), low, dist.get(_key(q), float("inf")),
                         -round(q[1], 6), round(q[0], 6)), s, q))
    out.sort(key=lambda t: t[0])
    return [(s, q) for _k, s, q in out]


def terminal_block(project, library):
    """The Terminal symbol of the project's symbol standard (its IEC 60617 one in a project
    of IEC symbols), from the project's own copy when it has one, else the library."""
    name = "Terminal"
    if project.settings.get("symbol_standard") == "iec":
        from .symbols_iec import IEC_FOR, iec_symbols
        if not IEC_FOR:
            iec_symbols()
        name = {j: i for i, j in IEC_FOR.items()}.get(name, name)
    got = M.project_block(project, name, "symbol")
    return got if got is not None else library.get("symbol", name)


def free_numbers(project, tag):
    """The numbers strip tag has (drawn or spare), as text, and those its kept layout still
    names (its order and jumpers: a terminal erased keeps its place there, and a new one
    numbered as it was took its jumper, bridged to terminals of another bus; the long
    battery, 0.34, seed 8206)."""
    from . import strips
    key = tag.strip().upper()
    out = set()
    for st in strips.find(project, wires=False, jumpers=False):
        if st.tag.upper() == key:
            out.update(r.num for r in st.rows if r.num)
            kept = strips.layout(project, st)
            out.update(str(n) for n in kept.get("order") or () if str(n))
            out.update(str(n) for g in kept.get("jumpers") or () for n in g or () if str(n))
    return out


def lowest_free(used, start=1):
    n = max(1, int(start))
    while str(n) in used:
        n += 1
    return n


def _placed(project, sheet, defn, q, attrs):
    """A terminal of block defn with its middle on junction q, turned along the run."""
    a0, b0 = defn.pins[0]["pos"], defn.pins[1]["pos"]
    mid = ((a0[0] + b0[0]) / 2.0, (a0[1] + b0[1]) / 2.0)
    flat = M.Insert(defn.name, (0.0, 0.0), 0.0, 1.0, False, {}, defn)
    fa, fb = flat.to_world(a0), flat.to_world(b0)
    angle = 0.0
    k = W.run_way(sheet, q)
    if k is not None:
        base = math.degrees(math.atan2(fb[1] - fa[1], fb[0] - fa[0]))
        angle = round((math.degrees(math.atan2(k[1], k[0])) - base) % 180.0, 9) % 180.0
    tag_h = project.settings.get("tag_height") * project.text_factor(sheet, defn=defn)
    cands = []
    # (either way along the run: the one whose tag and number lie on fewer wires)
    for turn in (angle, (angle + 180.0) % 360.0):
        w = M.Insert(defn.name, (0.0, 0.0), turn, 1.0, False, {}, defn).to_world(mid)
        cands.append((M.Insert(defn.name, (q[0] - w[0], q[1] - w[1]), turn, 1.0, False, attrs,
                               defn, tag_h, layer="SYMBOLS"), turn))
    from .tagside import clearest, placed_clear
    return placed_clear(sheet, clearest(sheet, cands)[0], q)


def place(ed, project, defn, items, tag, start=None):
    """Put a terminal of strip tag on each junction of items [(sheet, point)], in the order
    given, numbered from start (None: the lowest free), passing over the strip's numbers, in
    the edit ed. [(sheet, terminal)] placed."""
    from . import strips, tags
    tag = tag.strip().upper()
    defn = M.ensure_block(ed, project, defn)
    if "SYMBOLS" not in project.layers:
        ed.layer("SYMBOLS", None, M.Layer("SYMBOLS", M.ADAPTIVE).to_dict())
    dev = strips.strip_named(project, tag)
    base = tags.link_attrs({}, dev) if dev is not None else {"TAG": tag}
    used = free_numbers(project, tag)
    n = lowest_free(used, start or 1)
    out = []
    # (each terminal takes as many wires as its block has holes, the source in the first hole
    # of a wire's first terminal: two drops to a 3-hole terminal, its number drawn on both
    # junctions; the owner, 0.32, "However many holes are available is how many connections
    # can be made total")
    from . import holes, wirenums
    h = holes.per_terminal(defn)
    bus, slot, num = None, 0, None
    for s, q in items:
        run, _branch = W.run_and_branch(s, q)
        roots = wirenums._sheet_groups(s)
        key = (s.id, next((roots[w.id] for w in run if w.id in roots), None))
        if key != bus:
            bus = key
            # (the source's hole, unless the wire has this strip's terminals already: the
            # new ones start on terminals of their own)
            slot = 0 if _strip_on(s, run, tag) else 1
            num = None
        if num is None or slot % h == 0:
            n = lowest_free(used, n)
            used.add(str(n))
            num = str(n)
        slot += 1
        ins = _placed(project, s, defn, q, dict(base, TERM=num))
        out.append((s, ed.add(s, ins)))
    return out


def _strip_on(sheet, run, tag):
    """Is a terminal of strip tag on a junction of the wires run already?"""
    ids = {w.id for w in run}
    for e in sheet.inserts():
        if (e.attrs.get("TAG") or "").strip().upper() != tag or W.terminal_middle(e) is None:
            continue
        j = W.on_junction(sheet, e)
        if j is not None and any(w.id in ids for w in W.run_and_branch(sheet, j)[0]):
            return True
    return False
