"""A terminal strip's tag once over a group of its terminals (the owner, 0.31.1: "What about for
terminal blocks? I'd like the group of four to only be labeled once on the footprint", then
"Tag once, numbers each"). No Qt.

A **group** is two or more terminal footprints (panelwiring.terminal_block: a footprint whose
name or category says Terminal) on one sheet, of one strip (the same tag, with a terminal
number TERM each), turned and flipped alike, at one scale, butted side by side in a row: their
bodies' middles on one line across the row (within ALIGN) and each next to the one before
along it (a gap of GAP at most: an end plate between two fits, an end stop doesn't). Any
number of terminals: two, four, forty. Only those showing their tag line (Footprint label:
Show tag) are in it; one with its tag line off by hand stays as it is and doesn't break the row.

Each terminal of a group shows only its number on its tag line ("4", not "TB101-4"), at its
own place, size and angle; the first of the row (along its own x) also shows the strip's tag
once, centered over the row, just past the bodies' top edge, at its tag line's size and angle
(its copy's, else its block's, Block properties). What a terminal shows is kept on it, as
xrefs.sync_block_tags keeps a contact block's hidden tag: attribute GROUP, "1" on each
terminal of a group, "x,y" on the first (the middle of the row's top edge, in its block's
own coordinates, so a group moved, turned or copied together keeps it). Worked out in the edit
that changes the sheet (sync, from Project.edit), only on the sheets it touched, never on a
paint or a mouse move.

A project setting (Panel settings, Terminal strip tag once over each group; SETTING), on to
start; projects from before 0.31.1 open with it off, drawn as they were."""

import math

SETTING = "fp_strip_tag_once"
GROUP = "STRIPGRP"          # a terminal's attribute: "1" in a group, "x,y" its first
ALIGN = 0.05                # drawing units: bodies' middles this far off one line still a row
GAP = 0.1                   # drawing units: the most between two bodies side by side


def on(project):
    """Whether the project shows a strip's tag once over each group (Panel settings)."""
    return bool(project.settings.get(SETTING, True))


def _body(defn, cache):
    """A footprint block's drawing box in its own coordinates (x0, y0, x1, y1), once per
    block per sync."""
    got = cache.get(id(defn))
    if got is None:
        from . import geometry as G
        bb = None
        for e in defn.entities:
            bb = G.bbox_union(bb, e.bbox())
        got = cache[id(defn)] = bb or (0.0, 0.0, 0.0, 0.0)
    return got


def _terminal(e):
    from .panelwiring import terminal_block
    from .model import Insert
    return isinstance(e, Insert) and e.defn is not None and terminal_block(e.defn) and \
        (e.attrs.get("TAG") or "").strip() and (e.attrs.get("TERM") or "").strip()


def groups(sheet):
    """[(first, [terminals in the row's order], (x, y) in first's coordinates)]: the sheet's
    groups and where each one's strip tag goes (the middle of its row's top edge)."""
    from .model import label_keys
    rows = {}
    cache = {}
    for e in sheet.inserts():
        if not _terminal(e):
            continue
        key = ((e.attrs["TAG"]).strip().upper(), round(e.angle % 360.0, 6), e.mirror,
               round(e.scale, 9))
        rows.setdefault(key, []).append(e)
    out = []
    for (_tag, ang, _mirror, _scale), ents in rows.items():
        if len(ents) < 2:
            continue
        a = math.radians(ang)
        ux, uy = math.cos(a), math.sin(a)           # (along the row: the block's own x)
        placed = []
        for e in ents:
            x0, y0, x1, y1 = _body(e.defn, cache)
            w = e.to_world(((x0 + x1) / 2.0, (y0 + y1) / 2.0))
            along = w[0] * ux + w[1] * uy
            across = -w[0] * uy + w[1] * ux
            placed.append((across, along, (x1 - x0) / 2.0 * e.scale, e))
        placed.sort(key=lambda t: (t[0], t[1]))
        lines, cur = [], [placed[0]]
        for t in placed[1:]:
            if t[0] - cur[-1][0] <= ALIGN:
                cur.append(t)
            else:
                lines.append(cur)
                cur = [t]
        lines.append(cur)
        for line in lines:
            line.sort(key=lambda t: t[1])
            run = [line[0]]
            for t in line[1:] + [None]:
                if t is not None and t[1] - run[-1][1] - (t[2] + run[-1][2]) <= GAP:
                    run.append(t)
                    continue
                shown = [r for r in run if "tag" in label_keys(r[3].label)]
                if len(shown) >= 2:
                    out.append(_group(shown, cache))
                if t is not None:
                    run = [t]
    return out


def _group(shown, cache):
    first, last = shown[0][3], shown[-1][3]
    x0, y0, x1, y1 = _body(first.defn, cache)
    a = first.to_world(((x0 + x1) / 2.0, (y0 + y1) / 2.0))
    lx0, ly0, lx1, ly1 = _body(last.defn, cache)
    b = last.to_world(((lx0 + lx1) / 2.0, (ly0 + ly1) / 2.0))
    mid = first.to_local(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
    top = y1
    for _c, _a, _w, e in shown[1:]:
        bx0, _by0, bx1, by1 = _body(e.defn, cache)
        top = max(top, first.to_local(e.to_world(((bx0 + bx1) / 2.0, by1)))[1])
    return first, [t[3] for t in shown], (round(mid[0], 6), round(top, 6))


def wanted(project, sheet):
    """{terminal id: its GROUP attribute} as the sheet's groups give it."""
    out = {}
    if not on(project) or sheet is project.title_block:
        return out
    for first, members, at in groups(sheet):
        for e in members:
            out[e.id] = "1"
        out[first.id] = "%.6f,%.6f" % at
    return out


def sync(ed, project, sheets):
    """Each terminal of sheets marked as its group gives it (GROUP), the others unmarked: in
    the edit ed, only those that change."""
    for s in sheets:
        want = wanted(project, s)
        for e in list(s.inserts()):
            have = e.attrs.get(GROUP)
            new = want.get(e.id)
            if have == new or (have is None and new is None):
                continue
            attrs = dict(e.attrs)
            if new is None:
                attrs.pop(GROUP, None)
            else:
                attrs[GROUP] = new
            ed.change(s, e.copy(attrs=attrs))


def anchor(ins):
    """Where a group's first terminal shows the strip's tag (its block's coordinates), or
    None: not the first of a group."""
    v = ins.attrs.get(GROUP) or ""
    if "," not in v:
        return None
    try:
        x, y = (float(t) for t in v.split(","))
    except ValueError:
        return None
    return (x, y) if math.isfinite(x) and math.isfinite(y) else None
