"""Terminal strips (the roadmap's item 4: "strips, jumpers, a strip editor, a terminal plan
report"). No Qt.

A terminal is a placed schematic symbol with a terminal number (its TERM attribute: the
Terminal symbol, or a block of your own with one). Terminals sharing a strip make a terminal
strip: those linked to a Terminal strip device (PARENT, its hidden id: they show its tag, TB1)
are its terminals, and a terminal on no strip device yet goes by its own tag. The same number
shown twice (on two sheets, say) is one terminal: its wires from every place it is drawn.

What the drawing can't say is kept per strip in the project's settings ("strips", by the strip
device's hidden id, or "tag:TB1" for a strip with no device): the order of its terminals when
it isn't their number order, its spare terminals (numbers on the strip with nothing drawn) and
its jumpers (each a list of the terminal numbers it bridges). Everything else is worked out from
the drawing each time, never kept: each terminal's wires and what they land on.

Each terminal has two sides, its two pins (as the block is drawn: the left one, then the right
one). The internal side is the one wired inside the strip's location (the panel), the external
side the one going out of it (to a device of another location: the field, a junction box): the
left side is internal unless the locations say it goes out and the right side doesn't. With no
locations given, left is internal and right external, as drawn. A terminal block of several
poles ("Terminal 3 phase w PE") is a terminal per pole, each with its own number
(reports.pole_numbers) and its pole's two pins as its sides (reports.terminal_poles).

The Terminal strips window (strip_window.StripEditorDialog) edits a Layout of each strip and writes
them back with apply, as one step to undo; the terminal plan is plan_rows."""

import re

from . import pull
from . import reports
from . import tags
from . import wirenums
from .wires import on_junction

SETTING = "strips"
PLAN_HEAD = ["Strip", "Terminal", "Internal wire", "Internal to", "External wire",
             "External to", "Jumper", "Where", "Holes"]
TAG_KEY = "tag:"                # (a strip with no strip device: kept by its tag)


_DIGITS = re.compile(r"(\d+)")


def natural(t):
    """A number's sort key, its digits by value (TB2 before TB10), as pull._natural; two that
    read alike by value (a contact's pins 3 and 03) then by their text, so their order never
    depends on the order they came in (the build's battery, seed 599: the wiring list and its
    check put K1301:3 and K1301:03 each its own way)."""
    return ([int(x) if x.isdigit() else x for x in _DIGITS.split(t or "")], t or "")


def natural_order(t):
    """natural(t), two that read alike (PLC201:04 and PLC201:4) then by their text: one order
    whatever order they came in (sorted from a set, it changed from one run to the next; the
    long battery, seed 202611308, step 449: the wiring list's "goes to")."""
    return (natural(t), t or "")


def is_terminal(e):
    """A placed schematic symbol numbered on a strip (its TERM attribute)."""
    d = getattr(e, "defn", None)
    return d is not None and d.kind == "symbol" and getattr(e, "kind", "") == "insert" and \
        pull.is_terminal(e)


def is_strip_device(e):
    """A Terminal strip symbol (a parent device with the prefix TB), placed."""
    d = getattr(e, "defn", None)
    return tags.is_device(e) and d.role == "parent" and d.prefix == "TB"


def split_typed(project, typed):
    """(strip tag, terminal number) of a tag typed as a strip's terminal, TB901-1 (the part
    after the last dash a number), or None: not so, or a device of the project has that very
    tag (a strip tagged TB-1 is TB-1)."""
    t = (typed or "").strip().upper()
    head, dash, num = t.rpartition("-")
    head, num = head.strip(), num.strip()
    if not dash or not head or not num.isdigit() or tags.find_tag(project, t) is not None:
        return None
    return head, num


def strip_named(project, tag):
    """The Terminal strip symbol tagged tag (the insert), or None: the strip even when another
    device has the same tag (a Disconnector and a strip both CR985: the strip's terminal typed
    as CR985-3 was placed linked to none, "No Terminal strip is tagged CR985"; the long
    battery, 0.38, seed 10804)."""
    tag = (tag or "").strip().upper()
    if not tag:
        return None
    for s in project.sheets:
        for e in s.inserts():
            if is_strip_device(e) and (e.attrs.get("TAG") or "").strip().upper() == tag:
                return e
    return None


def _skipped(project, skip):
    """The (sheet id, entity id) pairs skip names: a terminal (the one its sheet holds), a
    (sheet, id) pair, or an id (on any sheet). Ids are a sheet's own: a terminal on another
    sheet with the same id is another terminal (the long battery, 0.38, seed 11112, step 789:
    terminal 104 moved to TB1 took number 4, held by sheet Slot 5's terminal 104)."""
    if skip is None:
        return set()
    if isinstance(skip, tuple):
        return {(skip[0].id, skip[1])}
    if hasattr(skip, "id"):
        mine = {(s.id, skip.id) for s in project.sheets if s.entities.get(skip.id) is skip}
        if mine:
            return mine
        skip = skip.id              # (a copy no sheet holds: its id, as before)
    return {(s.id, skip) for s in project.sheets if skip in s.entities}


def held(project, fp, tag, skip=None):
    """{number: [(sheet, terminal)]} of strip tag's terminals of one kind (footprints when
    fp, else schematic terminals; a terminal block of several poles holds each pole's number),
    the terminal skip left out (_skipped: a terminal, a (sheet, id) pair or an id)."""
    from .panelwiring import block_poles, terminal_block
    tag = tag.strip().upper()
    out = {}
    left_out = _skipped(project, skip)
    for s in project.sheets:
        for e in s.inserts():
            if (s.id, e.id) in left_out or (e.attrs.get("TAG") or "").strip().upper() != tag:
                continue
            if fp != (e.defn is not None and e.defn.kind == "footprint"):
                continue
            if fp and not terminal_block(e.defn) or not fp and not is_terminal(e):
                continue
            nums = [n for n, _p in block_poles(e)] if not fp else []
            for n in nums or [(e.attrs.get("TERM") or "").strip()]:
                if n:
                    out.setdefault(n.upper(), []).append((s, e))
    return out


def free_number(project, fp, tag, skip=None, poles=1):
    """The lowest number strip tag has free among its terminals of one kind (fp: footprints),
    a run of poles of them for a terminal block of several ("1" on an empty strip; the owner,
    Dec 7 2026: the next available, gaps filled first, 1, 2 and 7 used: 3, as a terminal
    linked to a Terminal strip is numbered, tags.number_terminals)."""
    used = {int(n) for n in held(project, fp, tag, skip) if n.isdigit()}
    n = 1
    while any(n + i in used for i in range(poles)):
        n += 1
    return str(n)


def next_number(project, ins, tag):
    """The number a terminal ins takes on strip tag when it has none: free_number among
    the strip's terminals of its kind (schematic ones for a symbol, footprints for a
    footprint; the owner, Dec 2 2026: "I inserted a terminal manually and labeled it TB901.
    But even though 1-10 was already used, it didn't automatically give it 11")."""
    fp = ins.defn is not None and ins.defn.kind == "footprint"
    return free_number(project, fp, tag, ins)


def looks_like_strip(typed, defn):
    """Whether a tag typed alone for a terminal (of block defn) names a strip that has no
    terminal yet: its prefix (TB) and no dash, TB902 (the
    owner, Dec 7 2026: a terminal tagged TB902 took no number); TB901-A or a word stays a tag
    as typed."""
    t = (typed or "").strip().upper()
    pre = ((getattr(defn, "prefix", "") or "TB").strip().upper())
    return len(t) > len(pre) and t.startswith(pre) and "-" not in t


def number_taken(project, fp, tag, num, skip=None):
    """[(sheet, terminal)] of strip tag's other terminals of one kind holding number num
    (fp: footprints), [] when it is free."""
    return held(project, fp, tag, skip).get((num or "").strip().upper(), [])


def typed_terminal(project, ins, attrs, again=False):
    """attrs of a terminal (a schematic one, or a terminal block's footprint) whose Tag was
    typed as its strip's tag and number, TB901-1: its tag TB901 and its Terminal number 1 (the
    strip's tag alone, TB901, with no number: the strip's next, next_number),
    linked to the Terminal strip TB901 when there is one (the owner, Nov 30 2026: "TB901-1"
    typed as a terminal's tag made a strip of its own); any other attrs as they are. A tag
    not typed anew (the terminal's own) is left as it is, unless again (fpnumber's dashed
    tags read as strip and number)."""
    from .panelwiring import terminal_block
    typed = (attrs.get("TAG") or "").strip()
    d = getattr(ins, "defn", None)
    fp = d is not None and d.kind == "footprint" and terminal_block(d)
    if not fp and not (d is not None and d.kind == "symbol" and pull.is_terminal(ins)):
        return attrs
    if not again and typed.upper() == (getattr(ins, "attrs", {}).get("TAG") or "").strip().upper():
        # (its attributes window or Properties panel answered with the tag it had: its number
        # kept, not read again from the tag, 484.75,-242's 2 made 242 when only its torque
        # specs were changed; the sweep, 0.40, seed 13906, step 809)
        return attrs
    got = split_typed(project, typed)
    if got is None:
        # (a strip's tag typed alone, TB901, on a terminal with no number of its own: the
        # strip's next number; a terminal block of several poles numbers its poles itself)
        from .panelwiring import block_poles
        if not typed or (attrs.get("TERM") or "").strip() or \
                typed.upper() == (ins.attrs.get("TAG") or "").strip().upper() or \
                (not fp and block_poles(ins)):
            return attrs
        dev = tags.find_tag(project, typed)
        if dev is not None and not is_strip_device(dev[1]):
            return attrs                # (another device's tag: not a strip's)
        if dev is None and not held(project, fp, typed, ins) and \
                not looks_like_strip(typed, d):
            return attrs                # (no such strip yet: a tag as typed, TB901-A)
        got = (typed.upper(), next_number(project, ins, typed))
    out = dict(attrs, TAG=got[0], TERM=got[1])
    dev = strip_named(project, got[0])
    if fp:
        return tags.link_footprint(out, dev, d) if dev is not None else \
            {k: x for k, x in out.items() if k != "PARENT"}
    return tags.link_attrs(out, dev)


def key_of(e, devs=None):
    """The key a terminal's strip is kept by: its strip device's hidden id, else "tag:" and its
    tag."""
    par = (e.attrs.get("PARENT") or "").strip()
    if par and (devs is None or par in devs):
        return par
    return TAG_KEY + (e.attrs.get("TAG") or "").strip().upper()


def jumper_name(i):
    return "J%d" % (i + 1)


class Side:
    """One side of a terminal: its pin, the wire numbers on it, and what those wires land on
    [(sheet, symbol, pin)] (the terminal itself left out)."""

    def __init__(self, pin):
        self.pin = pin
        self.wires = []
        self.to = []

    def add(self, other):
        for n in other.wires:
            if n not in self.wires:
                self.wires.append(n)
        for t in other.to:
            if not any(t[0] is x[0] and t[1] is x[1] and t[2] == x[2] for x in self.to):
                self.to.append(t)


class Row:
    """A terminal of a strip: its number ("" while it has none), spare (on the strip, not
    drawn), where it is drawn [(sheet, terminal)], its internal and external sides (Side, or
    None), its jumper's index (or None) and whether the drawing jumpers it (on a junction of a
    wire another terminal of the strip is on too: no Remove jumper takes it off)."""

    def __init__(self, num, spare=False):
        self.num = num
        self.spare = spare
        self.places = []
        self.inside = None
        self.outside = None
        self.jumper = None
        self.drawn_jumper = False
        self.drawn_group = None         # the drawing's jumper it is on (numbered or not yet)
        self.poles = {}                 # {terminal id: its pole} for a block of several poles


class Strip:
    """A terminal strip: key (as kept in the settings), tag, its strip device (sheet, insert)
    or None, its location, its terminals in order (rows) and its jumpers [[numbers]]."""

    def __init__(self, key, tag):
        self.key = key
        self.tag = tag
        self.dev = None
        self.loc = ""
        self.rows = []
        self.jumpers = []


def unassigned(strip):
    """Is strip the terminals on no strip yet (TB?, X? in an IEC project: pull.no_strip)?"""
    return strip.tag.endswith("?")


def layout(project, strip):
    """What the settings keep of a strip: {"order", "spares", "jumpers"} (each may be left
    out); a strip that has since got a strip device still finds what was kept by its tag."""
    kept = project.settings.get(SETTING) or {}
    got = kept.get(strip.key)
    if got is None:
        got = kept.get(TAG_KEY + strip.tag.upper())
    return got if isinstance(got, dict) else {}


def ordered(nums, stored):
    """nums in the stored order; those it doesn't have yet at their place by number (after the
    last one numbered below them)."""
    have = set(nums)
    out, seen = [], set()
    for n in stored or ():
        n = str(n)
        if n in have and n not in seen:
            out.append(n)
            seen.add(n)
    new = sorted((n for n in nums if n not in seen), key=natural_order)
    if not out:
        return new
    keys = [natural(m) for m in out]
    for n in new:
        k = natural(n)
        at = 0
        for i, m in enumerate(keys):
            if m < k:
                at = i + 1
        out.insert(at, n)
        keys.insert(at, k)
    return out


def clean_jumpers(groups, have):
    """Jumpers as kept, each the numbers it bridges that the strip has (one left alone bridges
    nothing: dropped), a terminal in two of them making them one."""
    out = []
    for g in groups or ():
        nums = []
        for n in g or ():
            n = str(n)
            if n in have and n not in nums:
                nums.append(n)
        mine = [o for o in out if set(o) & set(nums)]
        for o in mine:
            out.remove(o)
            nums = o + [n for n in nums if n not in o]
        if nums:
            out.append(nums)
    return [g for g in out if len(g) >= 2]


def _nets(project):
    """{(sheet id, wire group root): net} of the wire groups (wirenums._sheet_groups) that go on
    to other groups through off-sheet connectors and source and destination arrows (those of
    one name are one wire, as wire numbering joins them), and {net: [(sheet id, root)]}. A
    group in neither is a net of its own."""
    up = {}

    def find(k):
        while up.get(k, k) != k:
            up[k] = up.get(up[k], up[k])
            k = up[k]
        return k
    first = {}
    for s in project.sheets:
        roots = None
        for ins in s.inserts():
            d = ins.defn
            if d is None or d.wiring != "link":
                continue
            name = (ins.attrs.get("TAG") or "").strip().upper()
            if not name:
                continue
            if roots is None:
                roots = wirenums._sheet_groups(s)
            for rs in wirenums._pin_groups(s, ins, roots).values():
                for r in rs:
                    k = (s.id, r)
                    up.setdefault(k, k)
                    if name not in first:
                        first[name] = k
                    else:
                        a, b = find(first[name]), find(k)
                        if a != b:
                            up[b] = a
    net_of, members = {}, {}
    for k in up:
        n = find(k)
        net_of[k] = n
        members.setdefault(n, []).append(k)
    return net_of, members


def _landings(sheet, split=False):
    """{sheet-local wire group root: [(symbol, pin)]} of every pin wires end on (as
    pull._sheet_landings, but every group on a pin: two wires landed on one pin are two groups,
    and each lands there), kept until the sheet changes. split: of the groups with taps kept
    apart (wirenums._sheet_groups' split_taps: a branch's own, for a terminal on a junction)."""
    attr = "_strip_landings_split" if split else "_strip_landings"
    got = getattr(sheet, attr, None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    from . import outside
    roots = wirenums._sheet_groups(sheet, split)
    out = {}
    for ins in sheet.inserts():
        d = ins.defn
        # (an arrow to or from outside the project lands its wire there: outside.py)
        if d is None or not d.pins or d.kind != "symbol" or \
                d.wiring == "link" and not outside.ext(ins):
            continue
        got = junction_sides(sheet, ins)
        if got is not None:
            # (a strip's terminal on a junction: the run lands on its first side, the branch
            # on the other)
            for pin, ws in got:
                rs = []
                for w in ws:
                    if w.id in roots and roots[w.id] not in rs:
                        rs.append(roots[w.id])
                for r in rs:
                    out.setdefault(r, []).append((ins, pin))
            continue
        for pin, rs in wirenums._pin_groups(sheet, ins, roots).items():
            for r in rs:
                out.setdefault(r, []).append((ins, pin))
    setattr(sheet, attr, (sheet.version, out))
    return out


def poles_of(ins):
    """[(left pin, right pin)] of a terminal block of several poles (reports.terminal_poles,
    a pin missing None), or [] for a terminal of one (the owner, Dec 6 2026: the terminal plan
    showed TB201, a "Terminal 3 phase w PE", as one terminal of its two outer pins)."""
    d = ins.defn
    if d is None or len(d.pins or ()) <= 2:
        return []
    got = reports.terminal_poles(ins)
    return got if len(got) > 1 else []


def place_pins(row, ins):
    """The pins of terminal ins (one of row's places) that row stands for, as [left, right]
    names: a pole's pins (None where it has no pin on that side) for a pole of a terminal block
    of several, else the terminal's own (_pins)."""
    i = row.poles.get(ins.id)
    if i is not None:
        poles = poles_of(ins)
        if i < len(poles):
            return list(poles[i])
    return _pins(ins)


def _pins(ins):
    """The terminal's pins as its block is drawn: [left pin name, right pin name] (one pin:
    [it]; none: [])."""
    d = ins.defn
    names = [p["name"] for p in sorted(d.pins or (), key=lambda p: (p["pos"][0], -p["pos"][1]))]
    if len(names) > 1:
        return [names[0], names[-1]]
    return names


def junction_sides(sheet, ins):
    """For a strip's terminal on a junction (wires.on_junction): [(its first pin as drawn,
    the run's wires), (its other pin, the branch's wires)], the run the internal side and the
    branch the external one (the owner, Dec 1 2026: "Run in, branch out"); else None (a
    terminal block of several poles too: each pole has its own wires)."""
    from . import wires
    if poles_of(ins):
        return None
    j = wires.on_junction(sheet, ins)
    if j is None:
        return None
    names = _pins(ins)
    if len(names) != 2:
        return None
    run, branch = wires.run_and_branch(sheet, j)
    return [(names[0], run), (names[1], branch)]


def with_nets(ctx, s, ws):
    """[(wire, net)] of the wires ws of sheet s (pin_wires' form)."""
    roots = ctx["roots"](s)
    out = []
    for o in ws:
        if o.id in roots:
            k = (s.id, roots[o.id])
            out.append((o, ctx["net_of"].get(k, k)))
    return out


def junction_net(ctx, s, ins):
    """The net of the run a strip's terminal on a junction sits on, or None."""
    got = junction_sides(s, ins)
    if got is None:
        return None
    nets = with_nets(ctx, s, got[0][1])
    return nets[0][1] if nets else None


def pin_wires(ctx, s, q):
    """[(wire, net)] of the wires on a pin at q of sheet s, each with its net (a wire group
    joined across sheets: _nets), in the order the sheet's index gives them."""
    roots = ctx["roots"](s)
    out = []
    for o in s.query_point(q, wirenums.TOL):
        if getattr(o, "kind", "") != "wire" or o.id not in roots or not o.touches(q, wirenums.TOL):
            continue
        k = (s.id, roots[o.id])
        out.append((o, ctx["net_of"].get(k, k)))
    return out


def net_landings(ctx, net):
    """[(sheet, symbol, pin)] of every pin a net lands on, on every sheet it is on."""
    out = []
    for sid, r in ctx["members"].get(net, [net]):
        sh = ctx["sheets"].get(sid)
        if sh is None:
            continue
        for x, xp in _landings(sh).get(r, ()):
            out.append((sh, x, xp))
    return out


def _side(ctx, s, ins, pin, q, wire_nets=None):
    """A side of terminal ins: the wires on its pin at q (or wire_nets, [(wire, net)], for a
    terminal on a junction) and what they land on."""
    side = Side(pin)
    nets = []
    for o, n in (pin_wires(ctx, s, q) if wire_nets is None else wire_nets):
        if ctx["numbered"]:
            num = o.num or "?"
            if num not in side.wires:
                side.wires.append(num)
        if n not in nets:
            nets.append(n)
    for n in nets:
        for sh, x, xp in net_landings(ctx, n):
            if x is ins and sh is s and (xp == pin or wire_nets is not None):
                continue            # (itself: on a junction, either of its sides)
            if not any(x is t[1] and xp == t[2] for t in side.to):
                side.to.append((sh, x, xp))
    return side


def _arrows_on(sheet):
    """{group root, taps kept apart: [named off-sheet connector or arrow on it]}, kept until
    the sheet changes."""
    got = getattr(sheet, "_strip_arrows", None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    roots = wirenums._sheet_groups(sheet, True)
    out = {}
    for ins in sheet.inserts():
        d = ins.defn
        if d is None or d.wiring != "link" or not (ins.attrs.get("TAG") or "").strip():
            continue
        for rs in wirenums._pin_groups(sheet, ins, roots).values():
            for r in rs:
                out.setdefault(r, []).append(ins)
    sheet._strip_arrows = (sheet.version, out)
    return out


def _named(ctx, name):
    """[(sheet, connector or arrow)] of a name (off-sheet connectors and source and
    destination arrows), worked out once for a context."""
    got = ctx.get("named")
    if got is None:
        got = ctx["named"] = {}
        for sh in ctx["sheets"].values():
            for b in sh.inserts():
                if b.defn is not None and b.defn.wiring == "link":
                    n = (b.attrs.get("TAG") or "").strip().upper()
                    if n:
                        got.setdefault(n, []).append((sh, b))
    return got.get((name or "").strip().upper(), [])


def branch_to(s, ins, ws, ctx=None):
    """[(sheet, symbol, pin)] the branch wires ws of a terminal on a junction land on, on
    sheet s, with taps kept apart (the branch's own group: its device, not every tap of the
    wire it taps); the terminal itself left out. A branch ending on a destination or source
    arrow (or an off-sheet connector) goes on through it: with ctx (context), what the wire
    lands on past its other half, on any sheet (the owner, Dec 8 2026: TB902-2's branch to a
    destination arrow from ETH101's page was listed as landing nowhere)."""
    roots = wirenums._sheet_groups(s, True)
    land = _landings(s, True)
    out, seen = [], set()
    arrows = _arrows_on(s) if ctx is not None else {}

    def add(sh, x, xp):
        if not (x is ins and sh is s) and \
                not any(x is t[1] and xp == t[2] and sh is t[0] for t in out):
            out.append((sh, x, xp))
    for w in ws:
        r = roots.get(w.id)
        if r is None or r in seen:
            continue
        seen.add(r)
        for x, xp in land.get(r, ()):
            add(s, x, xp)
        for a in arrows.get(r, ()):
            # (past the arrow: what the wire lands on at each other arrow or connector of its
            # name, on its own wire there; not the wire the terminal is on, which the name
            # joins too)
            for sh, b in _named(ctx, a.attrs["TAG"]):
                if b is a:
                    continue
                broots = wirenums._sheet_groups(sh)
                for rs in wirenums._pin_groups(sh, b, broots).values():
                    for r2 in rs:
                        for x, xp in _landings(sh).get(r2, ()):
                            add(sh, x, xp)
    return out


def _goes_out(side, loc):
    """Whether a side's wires land in another location than loc (the strip's)."""
    if side is None or not loc:
        return False
    here = pull.place_key(loc)
    return any(pull.location_of(sh, x) and pull.place_key(pull.location_of(sh, x)) != here
               for sh, x, _p in side.to)


def context(project):
    """What working out terminals' sides needs of the project (its wire nets across sheets),
    once for many terminals (sides)."""
    net_of, members = _nets(project)
    return {"net_of": net_of, "members": members, "roots": wirenums._sheet_groups,
            "sheets": {s.id: s for s in project.sheets},
            "numbered": wirenums.enabled(project)}


def find(project, wires=True, jumpers=True):
    """[Strip] of the project, by tag (TB?, X? in an IEC project, last: terminals on no strip
    yet), each with its terminals in order; wires: each terminal's sides worked out too (the
    Terminal strips window lists the strips without, and works out a strip's when it shows
    it: sides); jumpers: the jumpers of terminals on junctions of one net worked out from the
    drawing too (else only those kept: for the strips' tags and numbers alone, as a UDT put
    on a strip takes its next numbers, the self-test's "speed budget (UDTs)", 0.31.7: the
    junctions looked for every terminal, a hundred UDTs put on a strip of 300 terminals one
    after another took three times as long)."""
    found = {}
    devs = tags.devices(project)
    for s in project.sheets:
        for e in s.inserts():
            if is_terminal(e):
                key = key_of(e, devs)
                tag = (devs[key][1] if key in devs else e).attrs.get("TAG") or ""
                tag = tag.strip()
                st = found.get(key)
                if st is None:
                    st = found[key] = (Strip(key, tag or pull.no_strip(e)), {}, [], {})
                num = (e.attrs.get("TERM") or "").strip()
                poles = poles_of(e)
                if poles:
                    # (a terminal per pole, each its own number and pins)
                    for i, n in enumerate(reports.pole_numbers(e)):
                        st[1].setdefault(n, []).append((s, e))
                        st[3][(n, e.id)] = i
                elif num:
                    st[1].setdefault(num, []).append((s, e))
                else:
                    st[2].append((s, e))
            elif is_strip_device(e) and e.attrs.get("DEV"):
                key = e.attrs["DEV"]
                if key not in found:
                    found[key] = (Strip(key, (e.attrs.get("TAG") or "").strip()
                                                  or pull.no_strip(e)),
                                  {}, [], {})
    ctx = context(project) if wires else None
    out = []
    for key, (st, nums, loose, pole_at) in found.items():
        if key in devs:
            st.dev = devs[key]
            st.loc = pull.location_of(*devs[key])
        kept = layout(project, st)
        spares = [str(n) for n in kept.get("spares") or () if str(n) and str(n) not in nums]
        spares = list(dict.fromkeys(spares))
        order = ordered(list(nums) + spares, kept.get("order"))
        spare_set = set(spares)
        for n in order:
            r = Row(n, n in spare_set)
            r.places = list(nums.get(n, ()))
            r.poles = {e.id: pole_at[(n, e.id)] for _s, e in r.places if (n, e.id) in pole_at}
            st.rows.append(r)
        for s, e in loose:
            r = Row("")
            r.places = [(s, e)]
            st.rows.append(r)
        if not st.loc:
            for r in st.rows:
                if r.places:
                    st.loc = pull.location_of(*r.places[0])
                    break
        # (terminals of the strip on junctions of one net are bridged: a jumper worked out
        # from the drawing, with those kept; the owner, Dec 1 2026)
        # (a terminal with no number yet is on its net's jumper too: numbered in the Terminal
        # strips window, it shows the jumper saving gives it; the long battery, 0.32, seed
        # 6391: 10 and an unnumbered terminal on one net, renumbered 4 and 5, kept a jumper
        # [4, 5] the window never showed)
        bus, rows_on = {}, {}
        for r in (st.rows if jumpers else ()):
            for s, e in r.places:
                # (only a terminal on a junction: the nets, a walk of the whole project, are
                # worked out once one is; Insert UDT finds the strips again and again: its
                # speed budget, 0.31.7's build)
                if on_junction(s, e) is None:
                    continue
                if ctx is None:
                    ctx = context(project)      # (for the nets only: no sides unless asked)
                n = junction_net(ctx, s, e)
                if n is None:
                    continue
                if r not in rows_on.setdefault(n, []):
                    rows_on[n].append(r)
                if r.num and r.num not in bus.setdefault(n, []):
                    bus[n].append(r.num)
        by_drawing = {n for g in bus.values() if len(g) > 1 for n in g}
        st.jumpers = clean_jumpers(list(kept.get("jumpers") or ()) +
                                   [g for g in bus.values() if len(g) > 1], set(order))
        at = {n: i for i, g in enumerate(st.jumpers) for n in g}
        group = {}
        for k, (_n, rs) in enumerate(sorted(rows_on.items(), key=lambda t: str(t[0]))):
            if len(rs) > 1:
                for r in rs:
                    group.setdefault(id(r), k)
        for r in st.rows:
            r.jumper = at.get(r.num) if r.num else None
            r.drawn_jumper = bool(r.num) and r.num in by_drawing or id(r) in group
            r.drawn_group = group.get(id(r))
            if ctx is not None and wires:
                sides(ctx, st, r)
        out.append(st)
    out.sort(key=lambda st: (unassigned(st), natural(st.tag.upper()), st.key))
    return out


def sides(ctx, strip, row):
    """A terminal's internal and external sides, from every place it is drawn (once: a row
    that has them keeps them)."""
    if row.inside is not None or row.outside is not None:
        return
    for s, e in row.places:
        names = place_pins(row, e)
        pts = dict(e.pin_points())
        on = junction_sides(s, e)
        if e.id in row.poles:
            # (a pole of a terminal block of several: its left pin internal, its right one
            # external, either missing on a pole of one pin)
            got = [_side(ctx, s, e, n, pts[n]) if n in pts else None for n in names]
            if not any(got):
                continue
        elif on is not None:
            # (on a junction: run in, branch out, whatever the locations; the branch's side
            # goes to what the branch reaches, not the whole wire it taps)
            got = [_side(ctx, s, e, n, pts[n], with_nets(ctx, s, ws)) for n, ws in on]
            got[1].to = branch_to(s, e, on[1][1], ctx)
        else:
            got = [_side(ctx, s, e, n, pts[n]) for n in names if n in pts]
        if not got:
            continue
        loc = strip.loc
        if on is None and len(got) == 2 and _goes_out(got[0], loc) and \
                not _goes_out(got[1], loc):
            got.reverse()
        if len(got) == 1 and _goes_out(got[0], loc):
            got.insert(0, None)
        for i, side in enumerate(got):
            if side is None:
                continue
            mine = row.inside if i == 0 else row.outside
            if mine is None:
                if i == 0:
                    row.inside = side
                else:
                    row.outside = side
            else:
                mine.add(side)


def to_text(project, strip, side):
    """What a side lands on: "CR1:A1, M1:T1 (FIELD)": each landing (TB1-4 for another
    terminal), with its location when it isn't the strip's."""
    if side is None:
        return ""
    return landings_text(side.to, strip.loc)


def landings_text(landings, loc, most=None):
    """Landings [(sheet, symbol, pin)] as written: "CR1:A1, M1:T1 (FIELD)", each once, in
    natural order, with its location when it isn't loc; with most given and more of them than
    that, the first most - 1 and how many more ("CR1:A2, CR2:A2 +4")."""
    names = []
    for sh, x, pin in landings:
        n = pull.landing_name(x, pin)
        there = pull.location_of(sh, x)
        if there and there != loc:
            n += " (%s)" % there
        if n not in names:
            names.append(n)
    names = sorted(names, key=natural_order) if len(names) > 1 else names
    if most is not None and len(names) > most:
        return "%s +%d" % (", ".join(names[:most - 1]), len(names) - most + 1)
    return ", ".join(names)


def wires_text(side):
    return ", ".join(side.wires) if side is not None else ""


def jumper_text(strip, row):
    """A terminal's jumper: "J1: 1, 2, 3" (its name and the terminals it bridges)."""
    if row.jumper is None:
        return ""
    return "%s: %s" % (jumper_name(row.jumper), ", ".join(strip.jumpers[row.jumper]))


def where_text(project, row):
    """Where a terminal is drawn (6-B3, 7-A1), or "spare"."""
    if row.spare:
        return "spare"
    out = []
    for s, e in row.places:
        t = project.zone_text(s, e.pos[0], e.pos[1]) or project.sheet_number(s)
        if t not in out:
            out.append(t)
    return ", ".join(out)


def terminal_text(row):
    """A terminal as the plan names it: its number ("?" with none yet), a pole of a terminal
    block of several with its pins, as the terminal strip list does: 2 (3-4)."""
    num = row.num or "?"
    for _s, e in row.places:
        if e.id in row.poles:
            left, right = place_pins(row, e)
            return "%s (%s-%s)" % (num, left or "", right or "")
    return num


def plan_rows(project, strips=None):
    """The terminal plan: a row per terminal of every strip, in each strip's order: strip,
    terminal, internal side (wires, what they land on), external side, jumper, where, and
    for a jumpered terminal its holes (holes.row_text: which wire is in each)."""
    from . import holes
    found = strips if strips is not None else find(project)
    of = {}
    for g in holes.groups(project, found):
        for r in g.rows:
            of[(g.strip.key, r.num)] = holes.row_text(g, r)
    rows = []
    for st in found:
        for r in st.rows:
            rows.append([st.tag, terminal_text(r), wires_text(r.inside),
                         to_text(project, st, r.inside), wires_text(r.outside),
                         to_text(project, st, r.outside), jumper_text(st, r),
                         where_text(project, r), of.get((st.key, r.num), "")])
    return rows


def table(project):
    """(header, rows) of the terminal plan (report sheets, Save as CSV or Excel)."""
    return PLAN_HEAD, plan_rows(project)


# ---- editing a strip (the Terminal strips window) ----------------------------------------------
class Layout:
    """A strip as it is being edited: its rows in order, each {"num", "orig" (its number in the
    drawing: None for a spare added here), "spare", "places" [(sheet id, terminal id)], "poles"
    {terminal id: its pole} (a pole of a terminal block of several), "jumper" (a jumper's id, or
    None), "row" (the Row it came from, or None)}."""

    def __init__(self, strip):
        self.key = strip.key
        self.tag = strip.tag
        self.rows = []
        self._next_jumper = len(strip.jumpers)
        for r in strip.rows:
            self.rows.append({"num": r.num, "orig": r.num if not r.spare else None,
                              "spare": r.spare, "places": [(s.id, e.id) for s, e in r.places],
                              "poles": dict(r.poles), "jumper": r.jumper, "row": r,
                              "drawn": getattr(r, "drawn_jumper", False)})
        # (the terminals one jumper of the drawing bridges, numbered or not yet: one jumper
        # here, the one a numbered one is on, else a new one)
        groups = {}
        for row in self.rows:
            g = getattr(row["row"], "drawn_group", None)
            if g is not None:
                groups.setdefault(g, []).append(row)
        for rows in groups.values():
            j = next((row["jumper"] for row in rows if row["jumper"] is not None), None)
            if j is None:
                j = self._next_jumper
                self._next_jumper += 1
            for row in rows:
                if row["jumper"] is None:
                    row["jumper"] = j
        self.start = self.state()

    def state(self):
        # (which terminal has which number, not the numbers alone: a strip turned round and
        # renumbered reads 1, 2, 3... as before. The terminals with no number yet, kept after
        # the numbered ones, in no order the strip keeps (kept(): the drawing orders them):
        # moved among themselves, nothing changes, so OK makes no step and says nothing; the
        # long battery, 0.31, seed 5495, step 56: "changed", and no step to undo)
        def row(r):
            return (tuple(r["places"]), r["orig"], r["num"], r["spare"])
        fixed = [row(r) for r in self.rows if r["num"] or r["spare"]]
        loose = sorted(row(r) for r in self.rows if not (r["num"] or r["spare"]))
        return (fixed, loose, self.jumpers())

    def changed(self):
        return self.state() != self.start

    def numbers(self):
        return {r["num"] for r in self.rows if r["num"]}

    def move(self, picked, delta):
        """The picked rows (indexes) one place up (delta -1) or down (+1), as a block where
        they meet the end. Returns their indexes after."""
        picked = sorted(set(i for i in picked if 0 <= i < len(self.rows)))
        if not picked or delta not in (-1, 1):
            return picked
        if (delta < 0 and picked[0] == 0) or (delta > 0 and picked[-1] == len(self.rows) - 1):
            return picked
        for i in (picked if delta < 0 else reversed(picked)):
            self.rows[i + delta], self.rows[i] = self.rows[i], self.rows[i + delta]
        return self._loose_last([i + delta for i in picked])

    def _loose_last(self, keep=()):
        """The terminals with no number yet kept after the numbered ones, as the drawing puts
        them (find: a strip's order is kept by number, so one with none can't be placed among
        them; 0.30: a UDT's terminals placed on no strip are three such, and one numbered in
        the middle of them read back at the top). Returns where the rows at keep are now."""
        rows = [self.rows[i] for i in keep]
        self.rows = [r for r in self.rows if r["num"] or r["spare"]] + \
            [r for r in self.rows if not (r["num"] or r["spare"])]
        return [next(j for j, x in enumerate(self.rows) if x is r) for r in rows]

    def renumber(self, start=1):
        """Every terminal (spares too) numbered start, start + 1... in the order shown."""
        for i, r in enumerate(self.rows):
            r["num"] = str(start + i)

    def free_number(self):
        """The number after the highest whole number on the strip (1 on an empty one)."""
        top = 0
        for n in self.numbers():
            if n.isdigit():
                top = max(top, int(n))
        return str(top + 1)

    def add_spare(self, after=None):
        """A spare terminal (free_number) after row after (at the end when None). Returns its
        index."""
        at = len(self.rows) if after is None or not 0 <= after < len(self.rows) else after + 1
        self.rows.insert(at, {"num": self.free_number(), "orig": None, "spare": True,
                              "places": [], "poles": {}, "jumper": None, "row": None})
        return self._loose_last([at])[0]

    def remove_spares(self, picked):
        """The picked spare terminals taken off the strip (a drawn one stays: erase it on the
        drawing). Returns how many."""
        gone = [i for i in set(picked) if 0 <= i < len(self.rows) and self.rows[i]["spare"]]
        for i in sorted(gone, reverse=True):
            del self.rows[i]
        self._tidy()
        return len(gone)

    def set_number(self, i, num):
        """Row i's number typed. Returns why it can't be (empty, or another terminal's), else
        None."""
        num = (num or "").strip()
        if not num:
            return "A terminal needs a number."
        if any(j != i and r["num"] == num for j, r in enumerate(self.rows)):
            return "%s-%s is already on the strip." % (self.tag, num)
        self.rows[i]["num"] = num
        self._loose_last()
        return None

    def add_jumper(self, picked):
        """One jumper bridging the picked terminals (and those already jumpered to them).
        Returns whether there is one (it takes two terminals)."""
        picked = [i for i in set(picked) if 0 <= i < len(self.rows)]
        if len(picked) < 2:
            return False
        old = {self.rows[i]["jumper"] for i in picked} - {None}
        jid = self._next_jumper
        self._next_jumper += 1
        for r in self.rows:
            if r["jumper"] in old:
                r["jumper"] = jid
        for i in picked:
            self.rows[i]["jumper"] = jid
        return True

    def wired(self, picked):
        """The numbers of the picked terminals on a jumper the drawing makes (Row.drawn_jumper:
        on junctions of one wire), which remove_jumper leaves."""
        return [self.rows[i]["num"] for i in sorted(set(picked))
                if 0 <= i < len(self.rows) and self.rows[i].get("drawn")]

    def remove_jumper(self, picked):
        """The picked terminals taken off their jumpers (one left alone bridges nothing), but
        those the drawing jumpers (terminals on junctions of one wire: Row.drawn_jumper),
        which it would only jumper again. Returns how many."""
        n = 0
        for i in set(picked):
            if 0 <= i < len(self.rows) and self.rows[i]["jumper"] is not None and \
                    not self.rows[i].get("drawn"):
                self.rows[i]["jumper"] = None
                n += 1
        self._tidy()
        return n

    def _tidy(self):
        count = {}
        for r in self.rows:
            if r["jumper"] is not None:
                count[r["jumper"]] = count.get(r["jumper"], 0) + 1
        for r in self.rows:
            if r["jumper"] is not None and count[r["jumper"]] < 2:
                r["jumper"] = None

    def jumpers(self):
        """[[numbers]] of the jumpers, in the order of their first terminal."""
        out, at = [], {}
        for r in self.rows:
            j = r["jumper"]
            if j is None or not r["num"]:
                continue
            if j not in at:
                at[j] = len(out)
                out.append([])
            out[at[j]].append(r["num"])
        return [g for g in out if len(g) >= 2]

    def jumper_names(self):
        """{row index: "J1"...} as jumpers() names them: only a jumper on two or more numbered
        terminals, the ones kept (0.30: a jumper from a numbered terminal to a TB? one showed
        J1 on the numbered one, and Save kept no jumper)."""
        count = {}
        for r in self.rows:
            if r["jumper"] is not None and r["num"]:
                count[r["jumper"]] = count.get(r["jumper"], 0) + 1
        names, out = {}, {}
        for i, r in enumerate(self.rows):
            j = r["jumper"]
            if j is None or not r["num"] or count[j] < 2:
                continue
            if j not in names:
                names[j] = jumper_name(len(names))
            out[i] = names[j]
        return out

    def problem(self):
        """Why the strip can't be written back (two terminals with one number), or None."""
        seen = set()
        for r in self.rows:
            if r["num"] in seen:
                return "%s-%s is on the strip twice." % (self.tag, r["num"])
            if r["num"]:
                seen.add(r["num"])
        return None

    def kept(self):
        """What the settings keep of the strip ({} when it is all as the drawing says)."""
        nums = [r["num"] for r in self.rows if r["num"]]
        out = {}
        if nums != sorted(nums, key=natural_order):
            out["order"] = nums
        spares = [r["num"] for r in self.rows if r["spare"] and r["num"]]
        if spares:
            out["spares"] = spares
        js = self.jumpers()
        if js:
            out["jumpers"] = js
        return out


def _as_read(was, lay):
    """A strip's kept settings as reading them gives them: a spare whose number a terminal now
    has is no spare (find leaves it out). OK in the Terminal strips window changing nothing
    else wrote the setting without it, an Undo step that changed nothing to see (the sweep,
    0.41, seed 14409, step 918: TB1's spares 7 and 8, new terminals given 7 and 8)."""
    real = {r["num"] for r in lay.rows if r["num"] and not r["spare"]}
    out = dict(was)
    spares = [n for n in was.get("spares") or () if str(n) not in real]
    if spares:
        out["spares"] = spares
    else:
        out.pop("spares", None)
    return out


def _keep_erased_on_jumpers(lay, kept, mine):
    """mine (lay.kept()) with the numbers a jumper kept in the settings for terminals since
    erased put back on it: the strip's rows don't show them, and written back they were
    dropped, though a terminal given such a number again is meant to be on the jumper (the
    sweep, 0.38, seed 11206, step 1455: TB3's jumper 1-2-3, its 3 erased, became 1-2 on OK
    with nothing changed). Only while the jumper's other terminals are still on one jumper,
    and the number isn't a row's now."""
    stored = kept.get(lay.key)
    if not isinstance(stored, dict):
        stored = kept.get(TAG_KEY + lay.tag.upper())
    if not isinstance(stored, dict) or not stored.get("jumpers"):
        return mine
    now = {r["num"] for r in lay.rows if r["num"]}
    was = {r["orig"]: r["num"] for r in lay.rows if r.get("orig")}
    js = [list(g) for g in mine.get("jumpers") or ()]
    for g in stored["jumpers"]:
        g = [str(n) for n in g]
        gone = [n for n in g if n not in was and n not in now]
        here = [was[n] for n in g if n in was and was[n]]
        if not gone or not here:
            continue
        on = next((j for j in js if set(here) <= set(j)), None)
        if on is not None:
            on.extend(n for n in gone if n not in on)
    if js:
        return dict(mine, jumpers=js)
    return mine


def apply(ed, project, layouts):
    """The strips edited written back in one edit: the terminals' new numbers on the drawing
    (every place each is drawn) and each strip's order, spares and jumpers in the settings.
    Returns how many terminals were renumbered."""
    sheets = {s.id: s for s in project.sheets}
    n = 0
    kept = dict(project.settings.get(SETTING) or {})
    blocks = {}             # {(sheet id, terminal id): its poles' numbers}: a block of several
    for lay in layouts:
        for r in lay.rows:
            if r["spare"] or r["num"] == r["orig"] or not r["num"]:
                continue
            for sid, eid in r["places"]:
                s = sheets.get(sid)
                e = s.entities.get(eid) if s is not None else None
                if e is None or not is_terminal(e):
                    continue
                pole = r.get("poles", {}).get(eid)
                if pole is not None:
                    nums = blocks.setdefault((sid, eid), reports.pole_numbers(e))
                    if pole < len(nums):
                        nums[pole] = r["num"]
                        n += 1
                    continue
                ed.change(s, e.copy(attrs=dict(e.attrs, TERM=r["num"])))
                n += 1
        mine = _keep_erased_on_jumpers(lay, kept, lay.kept())
        was = kept.get(lay.key)
        if was and mine == _as_read(was, lay):
            mine = was          # (nothing to see changed: no step, see _as_read)
        if lay.key.startswith(TAG_KEY) or TAG_KEY + lay.tag.upper() in kept:
            kept.pop(TAG_KEY + lay.tag.upper(), None)
        if mine:
            kept[lay.key] = mine
        else:
            kept.pop(lay.key, None)
    # (a terminal block of several poles: every pole's number in TERMS, the first its TERM, as
    # the Properties panel's Terminal numbers writes them: reports.parse_pole_numbers)
    for (sid, eid), nums in blocks.items():
        s = sheets[sid]
        e = s.entities[eid]
        ed.change(s, e.copy(attrs=dict(e.attrs, TERM=nums[0], TERMS=",".join(nums))))
    if kept != (project.settings.get(SETTING) or {}):
        ed.project_settings({SETTING: kept})
    return n
