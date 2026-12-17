"""Check project (0.34; the owner's order after 0.33, Dec 5 2026: "make design mistakes hard to
miss"): every problem found in the project in one list, each an error, a warning or
information, with its sheet, grid zone and what it is about; a click on one goes to it (the
Check project panel, checks_panel.py). Each check can be turned off, kept in the project
(settings "checks_off"). A problem meant as drawn (PLC modules interlocking, so their
footprints overlap) can be marked OK (settings "checks_ok", ok_key): it is no longer listed
unless the panel shows those too.

Most of what it lists is already worked out once per change for the red marks on the drawing
(dupes.py, nearmiss.py, holes.py) or the status bar (missing_fp.py); this module only reads
those and adds the checks nothing else makes. No Qt."""

from . import geometry as G

ERROR, WARNING, INFO = "error", "warning", "info"
LEVELS = (ERROR, WARNING, INFO)
LEVEL_NAMES = {ERROR: "Error", WARNING: "Warning", INFO: "Information"}

# (the owner, Dec 6 2026: a panel sheet's enclosure is the largest closed outline drawn on a
# layer of one of these names, as their backpanels are drawn on PANEL)
ENCLOSURE_LAYERS = ("PANEL", "ENCLOSURE", "BACKPANEL")
MIN_TEXT = 0.08             # paper inches: text printed smaller is hard to read (settable)
TOL = 1e-6                  # (wires.TOL: ends this close are joined)

# (key, what it checks, level), in the order they are listed
CHECKS = [
    ("dup_tags", "Duplicate device tags", ERROR),
    ("dup_wires", "Duplicate wire numbers", ERROR),
    ("dup_sources", "Two source arrows of one name", ERROR),
    ("dup_terminals", "Duplicate terminal numbers", ERROR),
    ("dup_footprints", "Two footprints of one device", ERROR),
    ("dup_cables", "Cable names used by more than one cable", ERROR),
    ("cable_jacket", "Cable markers named for another cable than their jacket's", ERROR),
    ("outlets", "More outlets or wires than a block or terminal has", ERROR),
    ("lost_parent", "Contacts whose device isn't in the project", ERROR),
    ("lost_source", "Arrows and connectors with no other end", ERROR),
    ("near_miss", "Wire ends and pins almost touching without joining", WARNING),
    ("open_ends", "Wire ends joined to nothing", WARNING),
    ("bare_taps", "Wires tapped off another with no terminal or device there", WARNING),
    ("cable_marks", "Cable marks crossing no wire, or with no name", WARNING),
    ("no_footprint", "Devices without a footprint", WARNING),
    ("no_tag", "Devices without a tag", WARNING),
    ("lost_device", "Footprints with no schematic device", WARNING),
    ("overlap", "Footprints overlapping each other", WARNING),
    ("outside", "Footprints not wholly inside the enclosure", WARNING),
    ("small_text", "Text printing smaller than the minimum", WARNING),
    ("no_catalog", "Devices and contact blocks without a catalog number", INFO),
]
TITLES = {k: t for k, t, _l in CHECKS}


class Problem:
    """One line of the list: its level, the check that found it, what it says, the sheet
    (None for the whole project), a box on that sheet to show and the ids to select."""

    __slots__ = ("level", "check", "text", "sheet", "box", "ids", "ok")

    def __init__(self, level, check, text, sheet=None, box=None, ids=()):
        self.ok = False
        self.level, self.check, self.text = level, check, text
        self.sheet, self.box, self.ids = sheet, box, tuple(ids)

    def key(self):
        return (self.check, self.text, self.sheet.id if self.sheet is not None else "")

    def ok_key(self):
        """What a mark as OK keeps: the check, the sheet and the ids it is about (so it stays
        when they are moved or retagged), or its text when it is about no object."""
        sheet = self.sheet.id if self.sheet is not None else ""
        what = sorted(self.ids) if self.ids else self.text
        return [self.check, sheet, what]


def marked_ok(project):
    """The ok_key()s of the problems marked OK in this project."""
    out = []
    for k in project.settings.get("checks_ok") or ():
        if isinstance(k, (list, tuple)) and len(k) == 3:
            out.append([k[0], k[1], list(k[2]) if isinstance(k[2], (list, tuple)) else k[2]])
    return out


def is_ok(project, problem, marks=None):
    return problem.ok_key() in (marked_ok(project) if marks is None else marks)


def with_marks(project, problems, ok):
    """The project's "checks_ok" with problems marked OK (ok) or not; marks of objects gone
    from the project dropped."""
    keep = []
    for k in marked_ok(project):
        sheet = project.sheet_by_id(k[1]) if k[1] != "" else None
        if isinstance(k[2], list) and (sheet is None or
                                       not any(i in sheet.entities for i in k[2])):
            continue
        keep.append(k)
    for p in problems:
        k = p.ok_key()
        if ok and k not in keep:
            keep.append(k)
        elif not ok and k in keep:
            keep.remove(k)
    return keep


def checks_off(project):
    """The keys of the checks turned off in this project."""
    return set(project.settings.get("checks_off") or ())


def min_text(project):
    """The smallest text height on paper (inches) not warned about."""
    try:
        v = float(project.settings.get("min_text_height", MIN_TEXT))
    except (TypeError, ValueError):
        return MIN_TEXT         # (a value typed in a file by hand: the default)
    return v if v > 0 else MIN_TEXT


def where(project, sheet, box):
    """"sheet 6, zone C3" for a box on a sheet ("sheet 6" when it has no zones there)."""
    if sheet is None:
        return "project"
    page = project.sheet_number(sheet)
    if box is None:
        return "sheet %s" % page
    x, y = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    z = sheet.zone_at(x, y)
    if z is None:
        return "sheet %s" % page
    return "sheet %s, zone %s%s" % (page, z[0], z[1])


def _tag_box(e):
    t = e.tag_text()
    return t.bbox() if t is not None else e.bbox()


def _name(e):
    return (e.attrs.get("TAG") or "").strip().upper() or e.block


def run(project, only=None, marked=False):
    """[Problem] for every check on (or the checks in only), errors first, then by check and
    sheet order; those marked OK left out (marked: listed too, their ok set)."""
    off = checks_off(project)
    marks = marked_ok(project)
    out = []
    for key, _title, level in CHECKS:
        if key in off or (only is not None and key not in only):
            continue
        for p in _FIND[key](project, level):
            p.ok = bool(marks) and is_ok(project, p, marks)
            if marked or not p.ok:
                out.append(p)
    order = {s.id: i for i, s in enumerate(project.sheets)}
    rank = {k: i for i, (k, _t, _l) in enumerate(CHECKS)}
    out.sort(key=lambda p: (LEVELS.index(p.level), rank[p.check],
                            order.get(p.sheet.id, -1) if p.sheet is not None else -1,
                            p.box[1] if p.box else 0.0, p.box[0] if p.box else 0.0))
    return out


# ---- the checks ------------------------------------------------------------------------------
def _dup_tags(project, level):
    from . import dupes
    tags_, _nums = dupes.find(project)
    for t, got in sorted(tags_.items()):
        for s, e in got:
            yield Problem(level, "dup_tags", "Tag %s is used by %d devices" % (t, len(got)),
                          s, _tag_box(e), (e.id,))


def _dup_wires(project, level):
    from . import dupes
    _tags, nums = dupes.find(project)
    for n, groups in sorted(nums.items()):
        for g in groups:
            s, w = g[0]
            yield Problem(level, "dup_wires",
                          "Wire number %s is on %d wires that aren't joined" % (n, len(groups)),
                          s, w.bbox(), [x.id for t, x in g if t is s])


def _dup_sources(project, level):
    from . import dupes
    for n, got in sorted(dupes.sources(project).items()):
        for s, e in got:
            yield Problem(level, "dup_sources",
                          "Source arrow %s is on %d wires" % (n, len(got)), s, _tag_box(e),
                          (e.id,))


def _dup_terminals(project, level):
    from . import dupes
    for n, got in sorted(dupes.terminals(project).items()):
        for s, e in got:
            yield Problem(level, "dup_terminals", "Terminal %s is used %d times" % (n, len(got)),
                          s, e.bbox(), (e.id,))


def _dup_footprints(project, level):
    from . import dupes
    for n, got in sorted(dupes.footprints(project).items()):
        for s, e in got:
            yield Problem(level, "dup_footprints", "%d footprints are %s" % (len(got), n), s,
                          e.bbox(), (e.id,))


def _dup_cables(project, level):
    """A cable name with a conductor that has more than two markers: two cables of one name
    (a cable has two ends; the owner's project, Dec 13 2026: CABLE4 used for two cables).
    Counted by the markers' names too, which are what joins a conductor's ends (the owner's
    project, Dec 14 2026: CABLE4-1 named markers on four sheets, two of them typed as BLACK,
    RED..., not listed, and two terminals had two cross-references each)."""
    from . import fans
    groups = []                     # (the markers joined as one conductor's ends, both ways)
    by_name = {}
    for conds in fans.markers(project).values():
        for got in conds.values():
            groups.append(got)
            for s, e in got:
                by_name.setdefault((e.attrs.get("TAG") or "").strip().upper(), []).append((s, e))
    groups.extend(by_name.values())
    ends, where = {}, {}
    for got in groups:
        if len(got) <= 2:
            continue
        cable = (got[0][1].attrs.get("CABLE") or "").strip().upper()
        ends[cable] = max(ends.get(cable, 0), len(got))
        for s, e in got:
            where.setdefault(cable, {}).setdefault(s.id, (s, {}))[1][e.id] = e
    for cable in sorted(ends):
        for s, es in where[cable].values():
            es = list(es.values())
            yield Problem(level, "dup_cables",
                          "Cable %s has %d ends: more than one cable has this name (rename "
                          "one: its jacket's Cable in Properties)" % (cable, ends[cable]),
                          s, _tag_box(es[0]), [e.id for e in es])


def _cable_jacket(project, level):
    """Markers fanned into a jacket of another cable (their Cable not the jacket's): their
    conductors join that other cable's (the owner's project, Dec 14 2026: CABLE4 markers under
    the CABLE5 jacket on two sheets joined CABLE4's ends on two others). Since 0.39.1 an edit
    of their sheet, or opening a project saved before, gives them the jacket's
    (fans.sync_marker_cables, fans.follow_jackets)."""
    from . import fans
    for s in project.sheets:
        wrong = {}
        for e in s.inserts():
            if not fans.is_marker(e):
                continue
            j = fans.jacket_of(s, e)
            if j is None:
                continue
            mine = (e.attrs.get("CABLE") or "").strip().upper()
            theirs = (j.attrs.get("CABLE") or "").strip().upper()
            if mine and theirs and mine != theirs:
                wrong.setdefault((mine, theirs), []).append(e)
        for (mine, theirs), es in sorted(wrong.items()):
            yield Problem(level, "cable_jacket",
                          "%d marker(s) of cable %s go into the jacket of cable %s: their "
                          "conductors join cable %s's ends elsewhere (a change to a line or "
                          "marker on this sheet gives them the jacket's cable)" % (
                              len(es), mine, theirs, mine), s, _tag_box(es[0]),
                          [e.id for e in es])


def _cable_marks(project, level):
    """Cable marks (CABLEMARK) that name no cable, or cross no wire (the wires moved off them,
    or were erased): they name no conductor in the pull list."""
    from . import cablemarks
    for s, e in cablemarks.marks(project):
        if not e.cable:
            yield Problem(level, "cable_marks", "A cable mark with no cable name (select it, "
                          "then Cable in Properties)", s, e.bbox(), (e.id,))
        elif not cablemarks.crossed(s, e):
            yield Problem(level, "cable_marks", "Cable mark %s crosses no wire: it names no "
                          "conductor (draw it across the cable's wires)" % e.cable, s,
                          e.bbox(), (e.id,))


def _outlets(project, level):
    from . import dupes, holes
    for t, (n, past) in sorted(dupes.over_outlets(project).items()):
        for s, e in past:
            yield Problem(level, "outlets", "%s has %d outlet(s) a phase, but outlet %s is drawn"
                          % (t, n, e.attrs.get("OUTLET", "")), s, _tag_box(e), (e.id,))
    full = holes.over(project)
    places = holes.over_places(project)
    for name, (h, w) in sorted(full.items()):
        got = [(s, e) for s, e in places if name.startswith(_name(e) + " ")] or places[:1]
        for s, e in got[:1]:
            yield Problem(level, "outlets", "Jumpered terminals %s have %d hole(s) for %d wires"
                          % (name, h, w), s, e.bbox(), (e.id,))


def _lost_parent(project, level):
    from . import strips, tags
    devs = tags.devices(project)
    by_tag = {}
    for _dev, (s, e) in devs.items():
        by_tag.setdefault(_name(e), (s, e))
    for s in project.sheets:
        for e in s.inserts():
            if not tags.is_child(e) or strips.is_terminal(e):
                continue                # (a strip's terminal carries its strip's tag)
            t = (e.attrs.get("TAG") or "").strip().upper()
            if not t or "?" in t:
                continue
            par = e.attrs.get("PARENT")
            if par and par in devs or not par and t in by_tag:
                continue
            yield Problem(level, "lost_parent",
                          "Contact %s: no device %s in the project" % (t, t), s, _tag_box(e),
                          (e.id,))


def _lost_source(project, level):
    from . import outside, wirenums
    src, dst = wirenums.ARROWS
    # (one with no name pairs with nothing: a copy pasted, whose name is cleared; the owner's
    # project, Dec 13 2026: a JB's cable ends pasted, their markers still showing CABLE1 1A...)
    for s in project.sheets:
        for e in s.inserts():
            if e.defn is not None and e.defn.wiring == "link" and \
                    not (e.attrs.get("TAG") or "").strip() and not outside.ext(e):
                what = e.block
                if (e.attrs.get("CABLE") or "").strip():
                    what = "%s (%s, conductor %s)" % (e.block, e.attrs["CABLE"].strip(),
                                                      (e.attrs.get("COND") or "?").strip())
                yield Problem(level, "lost_source",
                              "%s has no name: it joins nothing (double-click it to name it)"
                              % what, s, _tag_box(e), (e.id,))
    for name, got in sorted(wirenums.connectors(project).items()):
        kinds = [e.block for _s, e in got]
        # (an arrow to or from outside the project has its other half there: outside.py; it
        # still pairs with the arrows of its name here)
        got = [(s, e) for s, e in got if not outside.ext(e)]
        if not got:
            continue
        if src in kinds or dst in kinds:
            if src not in kinds:
                for s, e in got:
                    yield Problem(level, "lost_source",
                                  "Destination arrow %s: no source arrow of that name" % name,
                                  s, _tag_box(e), (e.id,))
            elif dst not in kinds and len(got) == 1:
                s, e = got[0]
                yield Problem(WARNING, "lost_source",
                              "Source arrow %s: no destination arrow of that name" % name,
                              s, _tag_box(e), (e.id,))
        elif len(got) == 1:
            s, e = got[0]
            yield Problem(level, "lost_source",
                          "Connector %s: no other end of that name" % name, s, _tag_box(e),
                          (e.id,))


def _near_miss(project, level):
    from . import nearmiss
    for s, got in nearmiss.in_project(project).items():
        r = 0.03 * s.k()
        for p, what, d, who in got:
            yield Problem(level, "near_miss", "%s is %s from %s without joining it"
                          % (who[0].upper() + who[1:], ('%.4f' % d).rstrip("0").rstrip(".")
                             + '"', what), s, (p[0] - r, p[1] - r, p[0] + r, p[1] + r))


def open_ends(sheet):
    """[(point, wire)]: wire ends on sheet touching no other wire and no pin, kept per sheet
    version."""
    got = getattr(sheet, "_open_ends", None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    out = []
    ws = sheet.wires()
    # (most ends meet another wire's end or a pin exactly: found by where they are; the rest,
    # and any this misses, through the sheet's index)
    at = {}
    for w in ws:
        for q in (w.points[0], w.points[-1]):
            at.setdefault(_cell(q), []).append((w.id, q))
    for e in sheet.inserts():
        for _n, r in e.pin_points():
            at.setdefault(_cell(r), []).append((None, r))
    for w in ws:
        for q in (w.points[0], w.points[-1]):
            if any(i != w.id and G.dist(q, r) <= TOL for i, r in at.get(_cell(q), ())):
                continue
            joined = False
            for o in sheet.query_point(q, TOL):
                if o.id == w.id:
                    continue
                if getattr(o, "kind", "") == "wire":
                    if o.touches(q, TOL):
                        joined = True
                        break
                elif hasattr(o, "pin_points") and any(G.dist(q, r) <= TOL
                                                      for _n, r in o.pin_points()):
                    joined = True
                    break
            if not joined and G.dist(w.points[0], w.points[-1]) > TOL:
                out.append((q, w))
    sheet._open_ends = (sheet.version, out)
    return out


def _cell(q):
    return (round(q[0] / TOL), round(q[1] / TOL))


def _open_ends(project, level):
    for s in project.sheets:
        r = 0.03 * s.k()
        for q, w in open_ends(s):
            # (where by its zone, 2-A1: the owner, Dec 14 2026, "I don't know what 3.21",
            # 18.5", etc is. Just give me zone location")
            yield Problem(level, "open_ends", "Wire%s end at %s is joined to nothing"
                          % (" " + w.num if getattr(w, "num", "") else "",
                             project.zone_text(s, q[0], q[1]) or _at_xy(q)), s,
                          (q[0] - r, q[1] - r, q[0] + r, q[1] + r), (w.id,))


def _at_xy(q):
    """A point as x, y (a sheet with no zones)."""
    return "%.4g, %.4g" % (q[0], q[1])


def _bare_taps(project, level):
    # (0.36.13, the owner: taps only on a distribution block, else a terminal or a device)
    from .wires import bare_taps
    for s in project.sheets:
        r = 0.03 * s.k()
        for q, ids in bare_taps(s):
            nums = sorted({w.num for w in (s.entities.get(i) for i in ids)
                           if w is not None and w.num})
            yield Problem(level, "bare_taps", "Wire%s tapped at %s with no terminal or "
                          "device there" % (" " + ", ".join(nums) if nums else "",
                                            project.zone_text(s, q[0], q[1]) or _at_xy(q)),
                          s, (q[0] - r, q[1] - r, q[0] + r, q[1] + r), ids)


def _no_footprint(project, level):
    from . import addparts, missing_fp
    for s, e in missing_fp.find(project).missing:
        yield Problem(level, "no_footprint", "Device %s has no footprint on a panel sheet"
                      % _name(e), s, _tag_box(e), (e.id,))
    for s, e, part in addparts.open_slots(project):
        # (an extra part ticked to have a footprint: Add part, addparts.py)
        yield Problem(level, "no_footprint", "%s's %s has no footprint on a panel sheet"
                      % (_name(e), part["cat"]), s, _tag_box(e), (e.id,))


def no_tag(e):
    """A device on a schematic sheet with no tag where it should have one: a symbol of a
    device (two pins or more; not a terminal, an arrow or a fan in/out marker), its TAG blank.
    A block of one's own made without a tag prefix is one (the owner's IO-Link master, Dec
    2026); a ground, one pin, is not."""
    from . import fans, strips
    d = e.defn
    return (d is not None and d.kind == "symbol" and d.role in ("device", "parent") and
            len(d.pins) >= 2 and d.wiring != "link" and not fans.is_marker(e) and
            not strips.is_terminal(e) and not (e.attrs.get("TAG") or "").strip())


def _no_tag(project, level):
    for s in project.sheets:
        if s.kind == "panel":
            continue
        for e in s.inserts():
            if no_tag(e):
                yield Problem(level, "no_tag", "Device %s has no tag" % e.block, s, e.bbox(),
                              (e.id,))


def _lost_device(project, level):
    from . import dupes
    for s, e, t, what in dupes.lost_footprints(project):
        yield Problem(level, "lost_device", "Footprint %s: no %s %s on the schematics"
                      % (t, what, t), s, _tag_box(e), (e.id,))
    from . import addparts
    for s, e, t, cat in addparts.lost(project):
        # (marked as an extra part its device no longer has: taken off it in Add part)
        yield Problem(level, "lost_device", "Footprint %s (%s): %s has no part %s"
                      % (t, cat, t, cat), s, _tag_box(e), (e.id,))


def _local_box(d):
    """A block's drawing's box in its own coordinates, kept on the block (texts left out, as
    wires.body_box)."""
    got = getattr(d, "_kz_local_box", None)
    if got is None or got[0] is not d.entities:
        bb = None
        # (not its pieces on a layer of its own that doesn't print: an Airgaps layer's
        # clearances are round the part, not the part)
        for x in d.body_entities():
            bb = G.bbox_union(bb, x.bbox())
        got = d._kz_local_box = (d.entities, bb)
    return got[1]


def fp_box(e):
    """A placed footprint's drawing's box on its sheet: its block's box placed as it is (the
    box round the four corners, exact at quarter turns)."""
    bb = _local_box(e.defn) if e.defn is not None else None
    if bb is None:
        return None
    pts = [e.to_world(q) for q in ((bb[0], bb[1]), (bb[2], bb[1]), (bb[2], bb[3]),
                                   (bb[0], bb[3]))]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _overlap(project, level):
    from . import tags
    for s in project.sheets:
        if s.kind != "panel":
            continue
        eps = 0.01 * s.k()      # (side by side, as terminals on a rail, is not overlapping)
        got = []
        for e in s.inserts():
            if tags.is_footprint(e):
                bb = fp_box(e)
                if bb is not None:
                    got.append((bb, e))
        got.sort(key=lambda x: x[0][0])
        live = []
        for bb, e in got:
            live = [(b, o) for b, o in live if b[2] - eps > bb[0]]
            for b, o in live:
                if min(b[3], bb[3]) - max(b[1], bb[1]) > eps and \
                        min(b[2], bb[2]) - max(b[0], bb[0]) > eps:
                    box = (max(b[0], bb[0]), max(b[1], bb[1]), min(b[2], bb[2]), min(b[3], bb[3]))
                    yield Problem(level, "overlap", "Footprints %s and %s overlap"
                                  % (_name(o), _name(e)), s, box, (o.id, e.id))
            live.append((bb, e))


def enclosure(sheet):
    """The enclosure of a panel sheet: the corners of the largest closed polyline (by the area
    it holds) on a layer named PANEL, ENCLOSURE or BACKPANEL, any case, or None."""
    from .model import Polyline, Wire
    best, most = None, 0.0
    for e in sheet.entities.values():
        if not isinstance(e, Polyline) or isinstance(e, Wire) or \
                (e.layer or "").strip().upper() not in ENCLOSURE_LAYERS:
            continue
        pts = [tuple(q) for q in e.points]
        if len(pts) > 1 and G.dist(pts[0], pts[-1]) <= TOL:
            pts = pts[:-1]
        elif not e.closed:
            continue
        if len(pts) < 3:
            continue
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2
        if area > most:
            best, most = pts, area
    return best


def inside(box, poly, eps):
    """Is the box (x0, y0, x1, y1), shrunk by eps all round (touching the edge is in), wholly
    inside the polygon poly: its corners inside and no corner of poly within it."""
    x0, y0, x1, y1 = box[0] + eps, box[1] + eps, box[2] - eps, box[3] - eps
    if x0 > x1:
        x0 = x1 = (box[0] + box[2]) / 2
    if y0 > y1:
        y0 = y1 = (box[1] + box[3]) / 2
    if not all(G.point_in_polygon(q, poly) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))):
        return False
    return not any(x0 < q[0] < x1 and y0 < q[1] < y1 for q in poly)


def _outside(project, level):
    from . import tags
    for s in project.sheets:
        if s.kind != "panel":
            continue
        poly = enclosure(s)
        if poly is None:
            continue                # (no enclosure drawn: nothing to check against)
        eps = 0.01 * s.k()
        for e in s.inserts():
            if not tags.is_footprint(e):
                continue
            bb = fp_box(e)
            if bb is not None and not inside(bb, poly, eps):
                yield Problem(level, "outside", "Footprint %s isn't wholly inside the "
                              "enclosure" % _name(e), s, bb, (e.id,))


def _magnified(project):
    """{sheet id: [(shape, window, paper inches per drawing unit)]}: where each sheet is shown
    larger in a detail view (on this sheet or another), and how large it prints there."""
    from .model import Detail
    out = {}
    for s in project.sheets:
        k = s.k()
        for e in s.entities.values():
            if isinstance(e, Detail) and e.src is not None:
                out.setdefault(e.src, []).append((e.shape, e.box, e.factor / k))
    return out


def _in_window(shape, box, q):
    x0, y0, x1, y1 = box
    if shape == "circle":
        r = (x1 - x0) / 2
        return (q[0] - (x0 + x1) / 2) ** 2 + (q[1] - (y0 + y1) / 2) ** 2 <= r * r
    return x0 <= q[0] <= x1 and y0 <= q[1] <= y1


def _small_text(project, level):
    from .model import MText, Text
    least = min_text(project)
    shown = _magnified(project)
    for s in project.sheets:
        k = s.k()
        for e in s.entities.values():
            if isinstance(e, (Text, MText)) and e.height / k < least - 1e-9:
                # (readable where a detail view shows it larger: the owner, Dec 8 2026, a
                # panel's 0.03" terminal labels "readable in the detailed view on pp vi and
                # vii")
                b = e.bbox()
                mid = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
                if any(e.height * f >= least - 1e-9 and _in_window(sh, w, mid)
                       for sh, w, f in shown.get(s.id, ())):
                    continue
                yield Problem(level, "small_text", "Text \"%s\" prints %s tall (minimum %s)"
                              % (_short(e.text), _inches(e.height / k), _inches(least)), s,
                              e.bbox(), (e.id,))


def _no_catalog(project, level):
    from . import tags
    for s in project.sheets:
        for e in s.inserts():
            block = tags.is_contact_block(e)
            if not tags.is_device(e) and not block:
                continue
            t = (e.attrs.get("TAG") or "").strip().upper()
            if not t or "?" in t:
                continue
            cat = (e.attrs.get("CAT") or "").strip() or (getattr(e.defn, "catalog", "") or "")
            if not cat.strip():
                # (a contact block is bought on its own: listed so it isn't left off the bill
                # of materials, the owner, Dec 15 2026)
                yield Problem(level, "no_catalog", "%s %s has no catalog number" % (
                    "Contact block (%s) of" % e.defn.contact if block else "Device", t), s,
                    e.bbox() if block else _tag_box(e), (e.id,))


def _short(text, n=24):
    t = " ".join(str(text).split())
    return t if len(t) <= n else t[:n - 3] + "..."


def _inches(v):
    return ("%.3f" % v).rstrip("0").rstrip(".") + '"'


_FIND = {"dup_tags": _dup_tags, "dup_wires": _dup_wires, "dup_sources": _dup_sources,
         "dup_terminals": _dup_terminals, "dup_footprints": _dup_footprints,
         "dup_cables": _dup_cables, "cable_jacket": _cable_jacket, "cable_marks": _cable_marks, "outlets": _outlets, "lost_parent": _lost_parent,
         "lost_source": _lost_source, "near_miss": _near_miss, "open_ends": _open_ends,
         "bare_taps": _bare_taps,
         "no_footprint": _no_footprint, "no_tag": _no_tag, "lost_device": _lost_device, "overlap": _overlap,
         "outside": _outside,
         "small_text": _small_text, "no_catalog": _no_catalog}


def counts(problems):
    """{level: how many} of the problems not marked OK."""
    out = {lv: 0 for lv in LEVELS}
    for p in problems:
        if not p.ok:
            out[p.level] += 1
    return out
