"""Jumpered terminal groups with holes (0.32; the owner, Dec 2 2026: "In the real world, the
source wire would come in the top hole, then all tbs would be jumpered together. However many
holes are available is how many connections can be made total"; "We can default to the first
hole"). No Qt.

A strip's terminals bridged by one jumper (strips.find: those on junctions of one wire, or a
jumper kept in the Terminal strips window) are one point. Each terminal has the holes its
block says (Block properties, Holes per terminal; 2 when not set). The wires on the group
fill them in order: the source first, in the first hole of its first terminal (the run the
terminals sit on, once: between the terminals the jumper carries it), then each terminal's
other wires (on a junction, its branch), terminal by terminal in the strip's order. A terminal
number may be drawn on several junctions of its wire: each one is another wire in its holes.
More wires than the group's holes: those past the last hole have none, and the group is said
on the command line and marked red (over), as a distribution block with too many outlets.

With the project's hole_order "drawn" (Project settings, Wires on jumpered terminals go; new
projects), each wire takes the first free hole of the terminal it is drawn on, so the plan
and the wire numbers agree (2011-19 in a hole of TB902-19); a terminal drawn with more wires
than holes sends the rest, in order, to the group's free holes. "order" (projects from
before 0.35.7) fills the group's holes in order, terminal by terminal.

A terminal on no jumper is left as before (one wire on each side)."""

from . import strips

DEFAULT = 2


def per_terminal(defn):
    """The holes of a terminal of block defn (DEFAULT when its block doesn't say)."""
    return (getattr(defn, "holes", 0) or DEFAULT) if defn is not None else DEFAULT


def of_row(row):
    """The holes of a strip's terminal (Row): its block's, where it is drawn."""
    for _s, e in row.places:
        return per_terminal(e.defn)
    return DEFAULT


class Entry:
    """A wire in a group's holes: its numbers, what it lands on [(sheet, symbol, pin)], the
    terminal drawn where it is (sheet, insert, pin name), whether it is the source, and its
    hole: (row number, hole 1...) or None past the last."""

    def __init__(self, side, place, source=False, row=None):
        self.row = row
        self.numbers = list(side.wires)
        self.to = list(side.to)
        self.place = place
        self.source = source
        self.hole = None

    def text(self, loc):
        nums = ", ".join(self.numbers)
        to = strips.landings_text(self.to, loc, 3)
        return " → ".join(t for t in (nums, to) if t) or "?"


class Group:
    """A strip's jumpered terminals (rows in the strip's order), their wires (entries, in hole
    order), how many holes they have, and per terminal number {hole: Entry}."""

    def __init__(self, strip, rows):
        self.strip = strip
        self.rows = rows
        self.entries = []
        self.capacity = sum(of_row(r) for r in rows)
        self.at = {r.num: {} for r in rows}
        self.jumpered = set()           # ((sheet id, insert id, pin)): the run, carried

    def over(self):
        return [x for x in self.entries if x.hole is None]


def _entries(ctx, strip, g):
    seen_runs = set()
    for r in g.rows:
        for s, e in r.places:
            pts = dict(e.pin_points())
            on = strips.junction_sides(s, e)
            if on is not None:
                (rp, run), (bp, branch) = on
                nets = strips.with_nets(ctx, s, run)
                key = nets[0][1] if nets else ("run", s.id, e.id)
                if key not in seen_runs:
                    seen_runs.add(key)
                    side = strips._side(ctx, s, e, rp, pts.get(rp), nets)
                    g.entries.append(Entry(side, (s, e, rp), source=not g.entries, row=r.num))
                else:
                    g.jumpered.add((s.id, e.id, rp))
                # (a wire in a hole whether or not it is numbered or lands anywhere)
                on_branch = strips.with_nets(ctx, s, branch)
                if on_branch:
                    side = strips._side(ctx, s, e, bp, pts.get(bp), on_branch)
                    side.to = strips.branch_to(s, e, branch, ctx)
                    g.entries.append(Entry(side, (s, e, bp), row=r.num))
                continue
            for name in strips.place_pins(r, e):
                if name is None or name not in pts or not strips.pin_wires(ctx, s, pts[name]):
                    continue
                side = strips._side(ctx, s, e, name, pts[name])
                g.entries.append(Entry(side, (s, e, name), source=not g.entries, row=r.num))


def _fill(g, drawn=False):
    holes = [(r.num, k + 1) for r in g.rows for k in range(of_row(r))]
    if not drawn:
        for i, x in enumerate(g.entries):
            if i < len(holes):
                x.hole = holes[i]
                g.at[holes[i][0]][holes[i][1]] = x
        return
    free = {}
    for h in holes:
        free.setdefault(h[0], []).append(h)
    rest = []
    for x in g.entries:
        mine = free.get(x.row)
        if mine:
            x.hole = mine.pop(0)
            g.at[x.hole[0]][x.hole[1]] = x
        else:
            rest.append(x)
    spare = [h for h in holes if h in free.get(h[0], ())]
    for x, h in zip(rest, spare):
        x.hole = h
        g.at[h[0]][h[1]] = x


def groups(project, found=None):
    """[Group] of every jumper of every strip (found: strips.find's, when at hand)."""
    # (the strips without their sides: only a jumper's terminals are read, _entries)
    found = strips.find(project, wires=False) if found is None else found
    ctx = None
    out = []
    for st in found:
        for nums in st.jumpers:
            rows = [r for r in st.rows if r.num in nums]
            if len(rows) < 2:
                continue
            if ctx is None:
                ctx = strips.context(project)
            g = Group(st, rows)
            _entries(ctx, st, g)
            _fill(g, project.settings.get("hole_order", "order") == "drawn")
            out.append(g)
    return out


def _signature(project):
    return (tuple((s.uid, s.version) for s in project.sheets),
            repr(project.settings.get(strips.SETTING)),
            project.settings.get("hole_order"),
            tuple(sorted((b.name, b.holes) for b in project.blocks.values()
                         if getattr(b, "holes", 0))))


def cached(project):
    """groups(project), kept until the project changes."""
    sig = _signature(project)
    got = getattr(project, "_hole_groups", None)
    if got is not None and got[0] == sig:
        return got[1]
    out = groups(project)
    project._hole_groups = (sig, out)
    return out


def over(project):
    """{"TB1 (1, 2)": (holes, wires)} of the jumpered groups with more wires than holes."""
    out = {}
    for g in cached(project):
        if g.over():
            name = "%s (%s)" % (g.strip.tag, ", ".join(r.num for r in g.rows))
            out[name] = (g.capacity, len(g.entries))
    return out


def over_places(project):
    """[(sheet, terminal)] drawn where a wire past a group's last hole is."""
    return [(x.place[0], x.place[1]) for g in cached(project) for x in g.over()]


def row_text(g, row):
    """A terminal's holes in the terminal plan: "1: 6001 (source), 2: 6001-1 → LT1:1"."""
    got = g.at.get(row.num, {})
    out = []
    for k in range(1, of_row(row) + 1):
        x = got.get(k)
        if x is None:
            out.append("%d: spare" % k)
        else:
            out.append("%d: %s%s" % (k, x.text(g.strip.loc), " (source)" if x.source else ""))
    return ", ".join(out)


def by_place(project):
    """{(sheet id, terminal id, pin name): "hole 2" or "jumper"} of the terminals of jumpered
    groups (the wiring list's pin column)."""
    out = {}
    for g in cached(project):
        for x in g.entries:
            s, e, pin = x.place
            out[(s.id, e.id, pin)] = "hole %d" % x.hole[1] if x.hole else "no hole"
        for k in g.jumpered:
            out[k] = "jumper"
    return out


def by_terminal(project):
    """{(sheet id, terminal id): (Group, row)} of every terminal drawn in a jumpered group."""
    out = {}
    for g in cached(project):
        for r in g.rows:
            for s, e in r.places:
                out[(s.id, e.id)] = (g, r)
    return out
