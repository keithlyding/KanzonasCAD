"""Duplicate device tags and wire numbers (the owner, 0.18.1: "The sheet needs to warn me if I
duplicate a tag or wire number"; asked: a red mark on the drawing until it is fixed and a
message on the command line when one appears, over the whole project).

- A device tag is a duplicate when two devices anywhere in the project have it (a contact or
  a footprint shows its device's tag: those don't count).
- A wire number is a duplicate when two wire groups have it that aren't one wire (wires
  joined by off-sheet connectors or source and destination arrows are one group, wirenums),
  unless it was kept on purpose ("No: just the same number" when typing it: the project's
  "same_numbers" setting).

- Two source arrows of one name on two wires (sources): a wire has one source and many
  destinations (the owner's photo, 0.30.8: a rung copied with its source arrow, the copy's
  wire numbered as the original's, no warning).

- Two footprints of one device (or of one tag), not a terminal's (footprints).

- A footprint tagged with what no schematic device or strip has (lost_footprints): not a
  duplicate, so framed orange with the devices without a footprint (missing_fp.marks).

- A power distribution block with more outlets drawn than it has (its OUTLETS, as on its part:
  "1:18" or 18 per phase): the outlets past that number (the owner's count warning).

- A wire end or pin that almost touches a wire, a wire end or a pin without being joined to it
  (nearmiss.py: the owner, Nov 26 2026, "Warn on the drawing"): a red frame round the spot.

Worked out once per change of the project (kept until then), never on a paint or a mouse
move."""

import re

from . import nearmiss
from . import tags
from . import wirenums

NEAR_MARK = 0.03            # paper inches: half the frame round a near miss (and its margin)

_cache = {"sig": None, "got": None, "over_sig": None, "over": None, "src_sig": None,
          "src": None}


def outlets_allowed(value):
    """A power distribution block's outlets per phase from its OUTLETS ("1:18", "18", "18 per
    phase": 18), or None when it says none."""
    got = re.findall(r"\d+", str(value or ""))
    return int(got[-1]) if got else None


def over_outlets(project):
    """{block's tag: (outlets it has, [(sheet, outlet) numbered past them])} for every power
    distribution block with more outlets drawn than its OUTLETS says."""
    sig = tuple((s.uid, s.version) for s in project.sheets)
    if _cache["over_sig"] == sig:
        return _cache["over"]
    blocks, outs = {}, {}
    for s in project.sheets:
        for e in s.inserts():
            d = e.defn
            if d is None or d.wiring != "pdb":
                continue
            if d.role == "child":
                if e.attrs.get("PARENT"):
                    outs.setdefault(e.attrs["PARENT"], []).append((s, e))
            elif e.attrs.get("DEV"):
                blocks[e.attrs["DEV"]] = e
    got = {}
    for dev, b in blocks.items():
        n = outlets_allowed(b.attrs.get("OUTLETS"))
        if n is None:
            continue
        past = [(s, e) for s, e in outs.get(dev, ())
                if (e.attrs.get("OUTLET") or "").isdigit() and int(e.attrs["OUTLET"]) > n]
        if past:
            got[b.attrs.get("TAG") or "PDB?"] = (n, past)
    _cache["over_sig"], _cache["over"] = sig, got
    return got


def _signature(project):
    return (tuple((s.uid, s.net_version, project.sheet_number(s)) for s in project.sheets),
            tuple(project.settings.get("same_numbers") or ()),
            bool(project.settings.get("wire_numbers", True)))


def find(project):
    """({TAG: [(sheet, device)]}, {number: [[(sheet, wire)] for each group]}): the tags and
    wire numbers used more than once."""
    sig = _signature(project)
    if _cache["sig"] == sig:
        return _cache["got"]
    by_tag = {}
    for s in project.sheets:
        for e in s.inserts():
            t = e.attrs.get("TAG", "").strip().upper()
            if t and "?" not in t and tags.is_device(e):
                by_tag.setdefault(t, []).append((s, e))
    dup_tags = {t: got for t, got in by_tag.items() if len(got) > 1}
    dup_nums = {}
    if wirenums.enabled(project):
        allowed = {str(n) for n in (project.settings.get("same_numbers") or ())}
        by_num = {}
        gs, _dist = wirenums.groups(project)
        for nodes in gs.values():
            nums = {w.num for _s, w in nodes if w.num}
            for n in nums:
                if n not in allowed:
                    by_num.setdefault(n, []).append([(s, w) for s, w in nodes if w.num == n])
        dup_nums = {n: g for n, g in by_num.items() if len(g) > 1}
    _cache["sig"], _cache["got"] = sig, (dup_tags, dup_nums)
    return dup_tags, dup_nums


def through_terminals(sheet, roots):
    """roots ({wire id: group root}, wirenums._sheet_groups) with the groups on the two sides
    of each terminal's pole joined: one conductor through the terminal."""
    from .strips import is_terminal
    terms = [e for e in sheet.inserts() if is_terminal(e)]
    if not terms:
        return roots
    up = {}

    def find(r):
        while up.get(r, r) != r:
            r = up[r]
        return r
    for ins in terms:
        for rs, _num in wirenums._terminal_poles(sheet, ins, roots):
            a = find(rs[0])
            for r in rs[1:]:
                b = find(r)
                if a != b:
                    a, b = min(a, b), max(a, b)
                    up[b] = a
    if not up:
        return roots
    return {w: find(r) for w, r in roots.items()}


def sources(project):
    """{name: [(sheet, source arrow)]}: source arrows of one name on wires of their own (the
    owner's photo, 0.30.8: a wire has one source and many destinations, so two sources named
    9003 on two wires are always a duplicate; one source and its destinations, on any sheets,
    are one wire, and so is a chain: a source beside a destination of its name carries the
    wire on). A wire through a terminal is one wire here (the owner, Dec 11 2026: wire 2011 fed
    to TB902-6 by a destination arrow and carried on from its other side by a source arrow of
    the same name, "I can't get the error to clear"). A stale name of an unlocked arrow is put
    right by numbering (wirenums._name_unnamed); what is left is a name typed twice."""
    sig = tuple((s.uid, s.version) for s in project.sheets)
    if _cache["src_sig"] == sig:
        return _cache["src"]
    from .wires import TOL
    by_name, chain = {}, set()
    for s in project.sheets:
        roots = None
        for e in s.inserts():
            if e.block not in wirenums.ARROWS:
                continue
            name = (e.attrs.get("TAG") or "").strip().upper()
            if not name:
                continue
            if roots is None:
                roots = through_terminals(s, wirenums._sheet_groups(s))
            on = {roots.get(w.id) for _n, q in e.pin_points() for w in s.query_point(q, TOL)
                  if getattr(w, "kind", "") == "wire" and w.touches(q, TOL)}
            on.discard(None)
            if not on:
                continue
            node = (s.id, min(on))
            if e.block == wirenums.ARROWS[1]:
                chain.add((name, node))     # (a source beside it carries the wire on)
            else:
                by_name.setdefault(name, {}).setdefault(node, (s, e))
    got = {}
    for n, g in by_name.items():
        firsts = [v for node, v in g.items() if (n, node) not in chain]
        if len(firsts) > 1:
            got[n] = firsts
    _cache["src_sig"], _cache["src"] = sig, got
    return got


def terminals(project):
    """{"TB901-3": [(sheet, terminal)]}: a strip's terminal number used twice (the owner, Dec 2
    2026: "I can duplicate terminal numbers on a TB in a schematic and I don't get any kind of
    warning"): among the schematic terminals of a strip (each pole of a terminal block of
    several counted), and apart from them among its footprints ("TB901-3 (panel)"), a strip
    being its tag."""
    sig = tuple((s.uid, s.version) for s in project.sheets)
    if _cache.get("term_sig") == sig:
        return _cache["term"]
    from . import strips
    from .panelwiring import block_poles, terminal_block
    by = {}
    for s in project.sheets:
        for e in s.inserts():
            d = e.defn
            if d is None:
                continue
            fp = d.kind == "footprint"
            if fp and not terminal_block(d) or not fp and not strips.is_terminal(e):
                continue
            tag = (e.attrs.get("TAG") or "").strip().upper()
            if not tag or "?" in tag:
                continue
            nums = [] if fp else [n for n, _p in block_poles(e)]
            for n in {x.strip().upper() for x in nums or [e.attrs.get("TERM") or ""]
                      if x.strip() and "?" not in x}:
                by.setdefault((tag, n, fp), []).append((s, e))
    got = {"%s-%s%s" % (t, n, " (panel)" if fp else ""): v
           for (t, n, fp), v in by.items() if len(v) > 1 and (fp or not _holes_of_one(v))}
    _cache["term_sig"], _cache["term"] = sig, got
    return got


def footprints(project):
    """{"CR201": [(sheet, footprint)]}: two footprints of one device, or of one tag (the owner,
    Dec 8 2026: a footprint copied kept its device's tag, "and there's no indication that it's
    duplicated"). A terminal's footprints share their strip's tag (terminals() checks their
    numbers); a footprint with no tag, or "?", is no device's yet."""
    sig = tuple((s.uid, s.version) for s in project.sheets)
    if _cache.get("fp_sig") == sig:
        return _cache["fp"]
    from .panelwiring import end_piece, terminal_block
    by = {}
    for s in project.sheets:
        for e in s.inserts():
            # (a strip's end plates and end stops are no device's: one placed before 0.39.3
            # kept its strip's tag)
            if not tags.is_footprint(e) or terminal_block(e.defn) or end_piece(e.defn):
                continue
            tag = (e.attrs.get("TAG") or "").strip().upper()
            if tag and "?" not in tag:
                # (a device's extra part's footprint, its 4th pole: one of its own beside the
                # device's, "CR201 (194R-30-NJ)"; addparts.py)
                addon = (e.attrs.get("ADDON") or "").strip().upper()
                by.setdefault("%s (%s)" % (tag, addon) if addon else tag, []).append((s, e))
    got = {t: v for t, v in by.items() if len(v) > 1}
    _cache["fp_sig"], _cache["fp"] = sig, got
    return got


def lost_footprints(project):
    """[(sheet, footprint, its tag, "device" or "strip")]: footprints on panel sheets tagged
    with what no schematic device (a terminal's: no strip) has, not linked to a device in the
    project (the owner, Dec 8 2026: "some sort of notification if I have tagged a footprint
    that doesn't belong to a schematic symbol"; Check project listed them, now framed orange,
    "Red is for duplicates. Orange is for non existent", and said too)."""
    sig = tuple((s.uid, s.version, s.kind) for s in project.sheets)
    if _cache.get("lost_sig") == sig:
        return _cache["lost"]
    from . import strips
    from .panelwiring import end_piece, terminal_block

    def name(e):
        return (e.attrs.get("TAG") or "").strip().upper() or e.block
    devs = tags.devices(project)
    by_tag = {name(e) for _s, e in devs.values()}
    # (a terminal footprint belongs to a strip: its tag is one of the schematics' strips)
    by_tag |= {name(e) for s in project.sheets if s.kind != "panel" for e in s.inserts()
               if strips.is_terminal(e)}
    got = []
    for s in project.sheets:
        if s.kind != "panel":
            continue
        for e in s.inserts():
            if not tags.is_footprint(e) or end_piece(e.defn):
                continue
            t = (e.attrs.get("TAG") or "").strip().upper()
            par = e.attrs.get("PARENT")
            if par and par in devs or not t or "?" in t or t in by_tag:
                continue
            got.append((s, e, t, "strip" if terminal_block(e.defn) else "device"))
    _cache["lost_sig"], _cache["lost"] = sig, got
    return got


def describe_lost(project, lost):
    """A line for the command line naming footprints of no device (lost_footprints)."""
    out = ["Footprint %s: no %s %s on the schematics (sheet %s)"
           % (t, what, t, project.sheet_number(s)) for s, _e, t, what in lost]
    return "; ".join(out[:4]) + (" and %d more" % (len(out) - 4) if len(out) > 4 else "")


def _holes_of_one(places):
    """Is a terminal number drawn on several junctions of one wire on one sheet, no more times
    than its holes? Then it is one terminal taking a drop in each of its holes (holes.py, 0.32:
    a 3-hole terminal with two drops), not a number used twice."""
    from . import holes, wires
    s0 = places[0][0]
    if any(s is not s0 for s, _e in places) or \
            len(places) > holes.per_terminal(places[0][1].defn):
        return False
    roots = wirenums._sheet_groups(s0)
    runs = set()
    for s, e in places:
        j = wires.on_junction(s, e)
        if j is None:
            return False
        run, _branch = wires.run_and_branch(s, j)
        runs.add(next((roots[w.id] for w in run if w.id in roots), None))
    return len(runs) == 1 and None not in runs


def _inches(d):
    return ("%.4f" % d).rstrip("0").rstrip(".") + '"'


def describe(project, dup_tags, dup_nums, over=None, near=None, srcs=None, terms=None,
             holes_over=None, fps=None):
    """A line for the command line naming them: "Duplicate tag CR201 (sheets 2, 5); duplicate
    wire number 2004 (sheet 2)"; near: {sheet: [(point, what, how far, what does)]}
    (nearmiss.found)."""
    def where(sheets):
        nums = sorted({project.sheet_number(s) for s in sheets}, key=str)
        return ("sheet " if len(nums) == 1 else "sheets ") + ", ".join(str(n) for n in nums)
    out = ["duplicate tag %s (%s)" % (t, where(s for s, _e in got))
           for t, got in sorted(dup_tags.items())]
    out += ["duplicate wire number %s (%s)" % (n, where(s for g in gs for s, _w in g))
            for n, gs in sorted(dup_nums.items())]
    out += ["two sources named %s (%s)" % (n, where(s for s, _e in got))
            for n, got in sorted((srcs or {}).items())]
    out += ["duplicate terminal %s (%s)" % (n, where(s for s, _e in got))
            for n, got in sorted((terms or {}).items())]
    out += ["%d footprints of %s (%s)" % (len(got), n, where(s for s, _e in got))
            for n, got in sorted((fps or {}).items())]
    out += ["%s has %d outlet(s) a phase, but outlet %s is drawn (%s)"
            % (t, n, ", ".join(sorted({e.attrs["OUTLET"] for _s, e in past}, key=int)),
               where(s for s, _e in past))
            for t, (n, past) in sorted((over or {}).items())]
    out += ["jumpered terminals %s have %d hole(s) for %d wires" % (n, h, w)
            for n, (h, w) in sorted((holes_over or {}).items())]
    for s, got in (near or {}).items():
        out += ["%s at %s is %s from %s without joining it"
                % (who, project.zone_text(s, p[0], p[1]) or "sheet %s" % project.sheet_number(s),
                   _inches(d), what)
                for p, what, d, who in got]
    if not out:
        return ""
    text = "; ".join(out[:4]) + (" and %d more" % (len(out) - 4) if len(out) > 4 else "")
    return text[0].upper() + text[1:]


def marks(project, sheet):
    """[(x0, y0, x1, y1)]: boxes on sheet around each duplicate tag (its tag text, or the
    device when its tag isn't shown) and each label of a duplicate wire number."""
    dup_tags, dup_nums = find(project)
    out = []
    for got in dup_tags.values():
        for s, e in got:
            if s is sheet:
                t = e.tag_text()
                out.append(t.bbox() if t is not None else e.bbox())
    if dup_nums:
        for t in wirenums.labels(project, sheet):
            if t.text in dup_nums:
                out.append(t.bbox())
    for got in sources(project).values():
        for s, e in got:
            if s is sheet:
                t = e.tag_text()
                out.append(t.bbox() if t is not None else e.bbox())
    for got in terminals(project).values():
        out += [e.bbox() for s, e in got if s is sheet]
    for got in footprints(project).values():
        out += [e.bbox() for s, e in got if s is sheet]
    for _n, past in over_outlets(project).values():
        for s, e in past:
            if s is sheet:
                t = e.tag_text()
                out.append(t.bbox() if t is not None else e.bbox())
    # (a wire past the last hole of a jumpered group: the terminal it is drawn on, 0.32)
    from . import holes
    out += [e.bbox() for s, e in holes.over_places(project) if s is sheet]
    r = NEAR_MARK * sheet.k()
    out += [(p[0] - r, p[1] - r, p[0] + r, p[1] + r) for p, _w, _d, _who in nearmiss.found(sheet)]
    return out
