"""Device tags by page number, worked out by the program (no Qt).

A device is a placed schematic symbol whose role is "device" or "parent" (a coil, a pushbutton,
a fuse...) and whose symbol has a tag prefix (CR, M, PB...). Its tag is the prefix, the page
number of its sheet and a two-digit count on that page: CR601, CR602, M601; on page 12, CR1201.
A project switched to three-digit counts (digits(), past 99 devices of a letter on a page)
makes them CR6001, CR6002; on page 12, CR12001; to four (past 999), CR60001 (set_digits).

- A device placed without a tag gets the lowest free count for its prefix on its page.
- A tag typed by hand is locked (attribute TAG_LOCK): numbering never changes it.
- Renumber sheet gives the unlocked devices of a sheet the counts 01, 02... in the sheet's
  numbering order (Project.number_order: its own or the project's; across then down, down
  then across, or along the wires).
- When a sheet's page number changes (typed, or by moving sheets), its unlocked tags follow:
  CR601 becomes CR701 (sync_pages, run at the end of every edit that touched sheets).
- Every device also carries a hidden id (attribute DEV) that survives renaming: contacts,
  cross-references and panel footprints link through it.
- A contact (role "child") belongs to a device through that id and shows its tag (below).
- A footprint on a panel sheet belongs to a device the same way (asked as it is placed:
  footprint_candidates) and shows its tag, following it when it is renumbered.
- In a project of IEC 60617 symbols (Project properties, Schematic) a device's tag is made of
  its IEC 81346-2 class letter instead of its symbol's US prefix (prefix_for(): K601 for a
  relay, Q601 for a contactor or a breaker, X601 for a terminal strip; IEC_LETTERS). The symbol's
  prefix still says what kind of device it is to the program (PLC, TB...). A tag made of the
  other letters (one from before the project's standard was changed, No said to retagging)
  is kept as it is and still follows its page (tag_prefix); Renumber sheet and a copy give the
  project's letters, and so does Yes when the standard is changed (retag_letters). A device or
  contact with no tag yet shows the project's letter and "?" (K?: BlockDef.tag_letter).
- Two digits end at 99: the 100th device of a letter on a page would be CR1100, read back as
  page 11's count 00, and every one after it too (CR1110 is page 11's tenth). Numbering never
  gives such a tag: the device is left with none (CR?, give()) and the project is told
  (Project.tags_full); the program asks to switch the project to three-digit counts (the
  owner, Nov 2026), and past 999 with three to four-digit counts (the owner, Nov 30 2026:
  "If it has more than 1000 more, it needs to ask for quadruple digits").
"""

import re
import uuid

from .model import PAGE_RE, page_of, DashBox, Insert, RATING_FIELDS, Wire
from .symbols_iec import standard_of

ORDERS = {"across": "Across, then down", "down": "Down, then across",
          "wires": "Along the wires, from a source (Numbering source)"}


def is_device(e):
    """A placed symbol that gets its own tag."""
    d = getattr(e, "defn", None)
    return (isinstance(e, Insert) and d is not None and d.kind == "symbol"
            and d.role in ("device", "parent") and bool(d.prefix))


# {US prefix (a symbol's): its IEC 81346-2:2019 class letter} (an IEC project's tags). The
# classes, by what an object does (IEC 81346-2:2019, Table 1), as public summaries give them
# (found by web search, Nov 2026: https://en.wikipedia.org/wiki/IEC_81346,
# https://tagsight.io/learn/what-is-iec-81346, https://fasecad.com/iec-81346-reference-designation;
# the standard's own text, sold by the IEC, not read: the subclasses in brackets are the
# likeliest, not checked):
#   K processing signals or information: control relays, timing relays, PLCs (KF);
#   Q controlled switching of a flow of energy: contactors (their coil and main contacts, one
#     device), circuit breakers, motor protection breakers, disconnectors (QA, QB);
#   S turning a manual action into a signal: pushbuttons, selector switches, E-stops (SF);
#   B turning a physical property into a signal: limit (position), pressure, temperature and
#     float switches, sensors (BG, BP, BT, BL);
#   F protecting against dangerous conditions: fuses, overload relays (FA, FC);
#   P presenting information: pilot lights (PF);
#   M providing mechanical energy: motors, actuating solenoids (MA, MB);
#   T converting energy, keeping its kind: transformers, power supplies (AC/DC), drives
#     (frequency converters) (TA, TB);
#   R restricting or stabilizing a flow of energy: line and load reactors (RA; 0.30, the
#     motor-circuit UDTs' Reactor 3-pole, tagged LR in a JIC project);
#   X connecting: terminal strips, distribution blocks (XD).
# A prefix not here (one of your own) is kept as it is in an IEC project too.
IEC_LETTERS = {"CR": "K", "TR": "K", "PLC": "K",
               "M": "Q", "CB": "Q", "DS": "Q",
               "PB": "S", "SS": "S",
               "LS": "B", "FS": "B", "TS": "B",
               "FU": "F", "OL": "F",
               "LT": "P",
               "MTR": "M", "SOL": "M",
               "T": "T", "PS": "T", "VFD": "T", "LR": "R",
               "TB": "X", "DB": "X", "PDB": "X"}
# (PS is both a power supply and a pressure switch's prefix: the switch, the one with contacts
# of its own, a parent, is a sensor)
IEC_ROLE_LETTERS = {("PS", "parent"): "B"}


def prefix_for(project, defn, standard=None):
    """What a device of defn's tag is made of in project: its symbol's prefix (CR, M, PB...), or
    its IEC 81346-2 letter (IEC_LETTERS) in a project of IEC 60617 symbols. standard: as if the
    project's symbol standard were that one ("jic" or "iec")."""
    if standard is None:
        standard = standard_of(project) if project is not None else "jic"
    if not defn.prefix or standard != "iec":
        return defn.prefix
    return _letter(defn)


def _letter(defn):
    return IEC_ROLE_LETTERS.get((defn.prefix, defn.role)) or IEC_LETTERS.get(defn.prefix,
                                                                             defn.prefix)


def tag_prefix(project, e, standard=None):
    """The prefix device e's tag is made of: the project's (prefix_for()), or, for a tag made
    of the other standard's letters (from before the project's standard was changed), those.
    standard: as prefix_for's."""
    pre = prefix_for(project, e.defn, standard)
    tag = e.attrs.get("TAG", "")
    w = digits(project)
    for other in (pre, e.defn.prefix, _letter(e.defn)):
        if other and split(tag, other, w) is not None:
            return other
    return pre


def other_letters(project, e, standard=None):
    """Device e is unlocked and its tag is made of the other standard's letters (CR601 in a
    project of IEC 60617 symbols, K601 in a JIC one): Yes to "Retag the unlocked devices"
    gives it the project's (retag_letters). standard: as prefix_for's."""
    if not is_device(e) or locked(e):
        return False
    pre = tag_prefix(project, e, standard)
    return pre != prefix_for(project, e.defn, standard) and \
        split(e.attrs.get("TAG", ""), pre, digits(project)) is not None


def to_retag(project, standard=None):
    """[(sheet, device)]: the devices other_letters() finds in project."""
    return [(s, e) for s in project.sheets for e in s.inserts()
            if other_letters(project, e, standard)]


def retag_letters(ed, project):
    """The project's symbol standard was changed (Project properties) and Yes said to "Retag
    the unlocked devices with the <new> letters?": every unlocked device whose tag is made of
    the other standard's letters takes the project's, its page and count kept when free
    (CR601 becomes K601; TR601 beside it K602), as Update numbers fixes a sheet (fix_sheet).
    Contacts, terminals (X601-1) and the arrows' devices follow it as for any new tag; locked
    tags stay. Returns how many changed."""
    return sum(fix_sheet(ed, project, s, letters=True) for s in project.sheets)


def locked(e):
    return e.attrs.get("TAG_LOCK") == "1"


# the project setting: how many digits a tag's count on its page has (2, or 3 or 4 once
# switched)
DIGITS = "tag_digits"
WIDTHS = (2, 3, 4)


def digits(project):
    """The digits of a tag's count in project: 2 (CR101), 3 (CR1001) or 4 (CR10001) once it
    was switched (set_digits; Project properties, Schematic, Tag count digits)."""
    w = project.settings.get(DIGITS) if project is not None else 2
    return w if w in WIDTHS else 2


def split(tag, prefix, width=2):
    """(page, count) of a tag made as prefix + page + width digits, else None; ("", count) of
    one made on a page numbered in Roman numerals, prefix + a count of at most width digits
    (CR7: make)."""
    m = re.fullmatch(re.escape(prefix) + r"(%s)(\d{%d})" % (PAGE_RE, width), tag or "")
    if m:
        return page_of(m.group(1)), int(m.group(2))
    m = re.fullmatch(re.escape(prefix) + r"([1-9]\d{0,%d})" % (width - 1), tag or "")
    return ("", int(m.group(1))) if m else None


def make(prefix, page, count, width=2):
    """A tag, in capitals: prefix, page and count in width digits (CR101); with no page (one
    numbered in Roman numerals: tag_page) prefix and the count alone, CR1, CR2..., shorter
    than any page's tag, so the two never meet."""
    if not page:
        return ("%s%d" % (prefix, count)).upper()
    return ("%s%s%0*d" % (prefix, page, width, count)).upper()


def tag_page(project, sheet):
    """The page a device's tag on sheet carries: the sheet's page number, or "" on a page
    numbered in Roman numerals (i, ii, iii...), whose tags are counted across the project
    without a page, CR1, CR2... (the owner, Dec 10 2026: "No tag should ever be tagged with
    Roman numerals")."""
    n = project.sheet_number(sheet)
    return "" if is_roman(n) else n


def typed_short(got, page):
    """Is got (split's) a tag of no page, CB1, on a numbered page: typed so (numbering gives
    one only on a Roman page), kept as it is when pages change."""
    return got is not None and got[0] == "" and page != ""


def is_roman(n):
    """Is the page number n a Roman numeral (i, ii, IV...)?"""
    from .model import page_key
    n = (n or "").strip().lower()
    return bool(n) and page_key(n)[0] == 0


def give(project, prefix, page, count):
    """The tag numbering gives a device: prefix, page and count in the project's digits; or ""
    when the count doesn't fit them (the 100th CR of page 1 with two digits: CR1100 reads as
    page 11's), the device left with no tag (CR?), never one that reads as another page's, and
    (prefix, page) kept in project.tags_full, asked about when the edit ends (the owner, Nov
    2026: switch the project to three-digit counts?)."""
    w = digits(project)
    if count < 10 ** w:
        return make(prefix, page, count, w)
    project.tags_full.add((prefix, page))
    return ""


def _put_tag(attrs, tag):
    """attrs with tag as its TAG, or none ("": no tag could be given)."""
    if tag:
        attrs["TAG"] = tag
    else:
        attrs.pop("TAG", None)
    return attrs


def used_counts(project, prefix, page, skip=(), on=None, moving=()):
    """Counts already taken for prefix on page, over the whole project (a tag typed by hand on
    another sheet still takes its number), by devices and by leftovers: contacts (and
    terminals) with a tag and no device, theirs erased by hand or none yet, and footprints
    whose device was erased (_leftover_kind). So automatic numbering (a new device, Renumber
    sheet, Update numbers, a page renumbered, copies, UDT parts) never gives a device a
    leftover's tag, which would link the leftover to it (sync_children; the long battery,
    0.30, seed 5252: an overload contact F2502, its relay erased, taken by the next fuses; the
    owner, Nov 2026: new devices never take them). A tag typed on a device (locked) still
    links them: that is how one is put back on a device. A contact or footprint linked to a
    device doesn't count: its tag is its device's (counted, a drive's footprint and its power
    section on another sheet, still tagged VFD201, made Renumber sheet skip 201: VFD204 one
    time, back to VFD201 the next once they had followed; the owner, Nov 2026, "I never know
    what they're going to do"). skip: ids of devices on sheet on (or on every sheet when on is
    None) not to count: ids are a sheet's own, so another sheet's device with the same id
    still counts (the long battery, 0.18, seed 3152: two DS404 after Update numbers).
    moving: (sheet id, id) of devices about to leave the tags they have (sync_pages), not
    counted either."""
    out = set()
    w = digits(project)
    devs, held = set(), []
    for s in project.sheets:
        for e in s.inserts():
            if not is_device(e):
                if _leftover_kind(e):
                    held.append(e)
                continue
            if e.attrs.get("DEV"):
                devs.add(e.attrs["DEV"])
            if e.id in skip and (on is None or s is on) or (s.id, e.id) in moving:
                continue
            got = split(e.attrs.get("TAG", ""), prefix, w)
            if got and got[0] == page:
                out.add(got[1])
    pre = (prefix or "").upper()
    for e in held:
        if e.attrs.get("PARENT") not in devs:
            got = split(e.attrs["TAG"].strip().upper(), pre, w)
            if got and got[0] == page:
                out.add(got[1])
    return out


def _leftover_kind(e):
    """A contact (or terminal) with a tag, or a footprint with a tag placed as some device's:
    one that links itself to a device of its tag when it has none (sync_children)."""
    return bool(e.attrs.get("TAG")) and (is_child(e) or (is_footprint(e) and
                                                          bool(e.attrs.get("PARENT"))))


def lowest_free(taken):
    n = 1
    while n in taken:
        n += 1
    return n


def new_attrs(project, sheet, defn, attrs):
    """The attributes of a device about to be placed on sheet: its tag (if it has none) and
    its hidden id."""
    out = dict(attrs or {})
    if defn is None or defn.kind != "symbol" or defn.role not in ("device", "parent") \
            or not defn.prefix:
        return out
    out.setdefault("DEV", uuid.uuid4().hex[:12])
    if not out.get("TAG"):
        page = tag_page(project, sheet)
        pre = prefix_for(project, defn)
        tag = give(project, pre, page, lowest_free(used_counts(project, pre, page)))
        if tag:
            out["TAG"] = tag
    return out


def _rk(p):
    return (round(p[0], 6), round(p[1], 6))


def wire_walk(sheet):
    """{point: order} of the points the wires reach from the sheet's numbering source
    (Sheet.number_from: a symbol, a disconnect say), walked as one traces a drawing by eye
    (the owner, 0.18: "Can it track my bus?"): from the source's pins along its wires; at a tap
    or a tee every turn first, then straight on; into a symbol at a pin and out of its other
    pins (in its pins' order). So each branch off a bus is walked through (its devices and
    their wires) before the bus goes on to the next one, however the bus winds round the
    sheet. None when there is no source. Kept until the sheet changes."""
    src = sheet.entities.get(sheet.number_from) if sheet.number_from is not None else None
    if src is None or getattr(src, "kind", "") != "insert" or not src.pin_points():
        return None
    got = getattr(sheet, "_wire_walk", None)
    if got is not None and got[0] == (sheet.version, sheet.number_from):
        return got[1]
    from .wires import TOL
    adj = {}                                     # node -> [(node, direction or None, rank)]

    def link(a, b, d, rank):
        adj.setdefault(a, []).append((b, d, rank))
    wires = sheet.wires()
    stops = {}                                   # wire id -> [length along it]
    for w in wires:
        for q in (w.points[0], w.points[-1]):
            for x in sheet.query_point(q, TOL):
                if getattr(x, "kind", "") == "wire" and x.id != w.id and x.touches(q, TOL):
                    stops.setdefault(x.id, []).append(x.length_at(q))
    pins = {}
    for e in sheet.inserts():
        pp = [q for _n, q in e.pin_points()]
        for q in pp:
            pins[_rk(q)] = e
            for x in sheet.query_point(q, TOL):
                if getattr(x, "kind", "") == "wire" and x.touches(q, TOL):
                    stops.setdefault(x.id, []).append(x.length_at(q))
        for a in pp:
            for b in pp:
                if a != b:
                    link(_rk(a), _rk(b), None, 0)      # (through the symbol: first)
    for w in wires:
        corners, run = [0.0], 0.0
        for a, b in zip(w.points, w.points[1:]):
            run += ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
            corners.append(run)
        cut = sorted(set(round(t, 9) for t in corners + stops.get(w.id, [])))
        pts = [w.at_length(t)[0] for t in cut]
        for a, b in zip(pts, pts[1:]):
            L = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
            if L <= TOL:
                continue
            d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            link(_rk(a), _rk(b), d, 1)
            link(_rk(b), _rk(a), (-d[0], -d[1]), 1)
    order = {}
    stack = [(_rk(q), None) for _n, q in reversed(src.pin_points())]
    while stack:
        node, din = stack.pop()
        if node in order:
            continue
        order[node] = len(order)
        nxt = []
        for b, d, rank in adj.get(node, ()):
            if b in order:
                continue
            straight = d is not None and din is not None and \
                abs(d[0] - din[0]) < 1e-6 and abs(d[1] - din[1]) < 1e-6
            # (through a symbol first, then the turns, then straight on)
            turn = 0 if d is None else (2 if straight else 1)
            ang = 0.0 if d is None else (d[0] * 2 + d[1])
            nxt.append(((turn, -ang), b, d))
        nxt.sort(key=lambda t: t[0])
        for _k, b, d in reversed(nxt):
            stack.append((b, d))
    sheet._wire_walk = ((sheet.version, sheet.number_from), order)
    return order


def order_key(sheet, how):
    """Sorting key of a point for a sheet's numbering order, as AutoCAD Electrical numbers (the
    owner, Dec 12 2026: "Just change it ... Make sure you give a big warning that it may change
    tag numbers"; asked how down then across should go: "However Autocad electrical does it"):
    across then down: line by line, from the top (on the sheet as laid out), then from the
    left, zones not counted (up to 0.37.4 by zone, so a wire in the next zone over came after
    one lower down in the first). Down then across: down each ladder, rung by rung, from the
    left along each, then the next ladder; points on no ladder down each zone column, then
    from the left. Along the wires: by wire_walk, the points it doesn't reach after, across
    then down. key(p, pins): a symbol's key is its first pin's in the walk."""
    walk = wire_walk(sheet) if how == "wires" else None
    if how == "down":
        cols = {n: i for i, n in enumerate(sheet.col_labels())}
        ladders = sheet.ladders()

        def place(p):
            x, y = sheet.unturn(p[0], p[1])
            for i, lad in enumerate(ladders):
                r = lad.rung_at(p)
                if r is not None:
                    z = sheet.zone_at(lad.a[0], lad.a[1])
                    (ux, uy), (dx, dy) = lad._axes()
                    along = (p[0] - lad.a[0]) * ux + (p[1] - lad.a[1]) * uy
                    # (two at one place along a rung, one over the other: the higher first,
                    # not as they happened to be drawn; the sweep, 0.39, seed 12810, step 767,
                    # an undo gave nine pilot lights stacked on one rung back in another order)
                    down = (p[0] - lad.a[0]) * dx + (p[1] - lad.a[1]) * dy
                    return (cols.get(z[1], 0) if z else 0, 0, i, r, round(along, 6),
                            round(down, 6))
            z = sheet.zone_at(p[0], p[1])
            return (cols.get(z[1], 0) if z else 0, 1, 0, round(-y, 6), round(x, 6))
    else:
        def place(p):
            x, y = sheet.unturn(p[0], p[1])
            return (round(-y, 6), round(x, 6))

    def key(p, pins=()):
        if walk is not None:
            got = [walk[_rk(q)] for q in list(pins) + [p] if _rk(q) in walk]
            if got:
                return (0, min(got))
            return (1,) + place(p)
        return place(p)
    return key


def renumber_sheet(ed, project, sheet, others=()):
    """Give the sheet's unlocked devices the counts 01, 02... per prefix (the project's: an IEC
    project's letters, prefix_for()), in the sheet's order. Locked tags keep theirs (and their
    numbers are skipped). others: the sheets Update numbers renumbers after this one in the
    same step; their unlocked devices are about to leave the tags they have, which hold no
    count here either (a page numbered in Roman numerals, tagged X1, X2..., skipped X4 and X5
    still on page 17 from before it was numbered 17, renumbered X1701... later in the same
    step: X8 where X4 was free; the battery, 0.36.3, seed 36303). A sheet renumbered before
    this one keeps its new tags: they count (all the sheets passed, a page's new Q7 was given
    again: the same seed). Returns how many
    changed."""
    page = tag_page(project, sheet)
    key = order_key(sheet, project.number_order(sheet))
    devices = [e for e in sheet.inserts() if is_device(e)]
    pos = {e.id: key(e.pos, [q for _n, q in e.pin_points()]) for e in devices}
    changed = 0
    pre = {e.id: prefix_for(project, e.defn) for e in devices}
    # (every unlocked device here is given a tag: the one it has holds no count, of any
    # prefix; the battery, seed 2903: a contactor's JIC M101 in an IEC project, about to be
    # Q101, held 01 for the motors numbered before it, M sorting before Q)
    mine = {e.id for e in devices if not locked(e)}
    moving = {(o.id, e.id) for o in others if o is not sheet
              for e in o.inserts() if is_device(e) and not locked(e)}
    for p in sorted(set(pre.values())):
        group = [e for e in devices if pre[e.id] == p and not locked(e)]
        group.sort(key=lambda e: pos[e.id])
        taken = used_counts(project, p, page, skip=mine, on=sheet, moving=moving)
        n = 0
        for e in group:
            n = lowest_free(taken | set(range(1, n + 1)))
            attrs = dict(e.attrs)
            attrs.setdefault("DEV", uuid.uuid4().hex[:12])
            _put_tag(attrs, give(project, p, page, n))
            if attrs != e.attrs:
                ed.change(sheet, e.copy(attrs=attrs))
                changed += 1
    return changed


def renumber_auto(ed, project, sheets):
    """Number tags automatically (Project properties; the owner, Dec 10 2026: "tag names need
    to auto create just like wire numbers"): each of sheets that is a schematic page has its
    unlocked devices renumbered in its order, as Renumber sheet does, the sheets after it
    among sheets passed as moving: those before it keep the tags just given, which count
    (pages numbered in Roman numerals share one count, DS1, DS2...: page vi took DS3 that page
    ii had just been given, both moving; the sweep, 0.36.10, seed 202612103, step 972).
    Returns how many changed."""
    def page(s):
        return s.kind not in ("panel",) and not getattr(s, "report", None) and \
            s is not project.title_block and any(is_device(e) for e in s.inserts())
    pages = [s for s in sheets if page(s)]
    if any(tag_page(project, s) == "" for s in sheets if s is not project.title_block):
        # (a count freed on one Roman page is taken by the next Roman page's devices too, as
        # it is on its own page: F2 renamed on page i, page iii kept F3 and F4; the sweep,
        # 0.36.10, seed 9603, step 1049. All of them, in the project's order)
        roman = [s for s in project.sheets if tag_page(project, s) == "" and page(s)]
        ids = {r.id for r in roman}
        pages = roman + [s for s in pages if s.id not in ids]
    return sum(renumber_sheet(ed, project, s, others=pages[i + 1:])
               for i, s in enumerate(pages))


def set_locks(ed, sheet, ents, lock):
    """Lock (or unlock) the tags of the devices among ents (contacts take their device's):
    TAG_LOCK, as a device's "Lock this tag". Returns how many changed. A device with no tag
    yet isn't locked, as a wire with no number isn't (wirenums.set_locks): locked blank, numbering
    would never give it one (the battery, 0.37.13, seed 945, step 326: a pilot light left
    without a tag by No to three digits, locked, then left out after Yes)."""
    n = 0
    for e in ents:
        if not is_device(e) or locked(e) == lock:
            continue
        if lock and not (e.attrs.get("TAG") or "").strip():
            continue
        attrs = dict(e.attrs)
        if lock:
            attrs["TAG_LOCK"] = "1"
        else:
            attrs.pop("TAG_LOCK", None)
        ed.change(sheet, e.copy(attrs=attrs))
        n += 1
    return n


def fix_sheet(ed, project, sheet, letters=False):
    """Update numbers and cross-references' "keep, only fix" (0.18): the sheet's unlocked
    devices keep their tags; one with no tag (or only its prefix and ?) or a tag not of this
    sheet's page takes one (its count kept when free here, else the lowest free one). letters:
    only the devices whose tags are made of the other standard's letters (other_letters) are
    fixed, given the project's (retag_letters). Returns how many changed."""
    page = tag_page(project, sheet)
    w = digits(project)
    changed = 0
    key = order_key(sheet, project.number_order(sheet))
    # (a tag two devices have is fixed too: the later in order takes a free one; the tags of
    # other sheets' devices and of this sheet's locked ones are kept)
    seen = {e.attrs.get("TAG", "") for s in project.sheets for e in s.inserts()
            if is_device(e) and (s is not sheet or locked(e))}
    for e in sorted((e for e in sheet.entities.values() if is_device(e) and not locked(e)),
                    key=lambda e: key(e.pos, [q for _n, q in e.pin_points()])):
        # (a tag of the other standard's letters is kept, and fixed in them; with letters,
        # given the project's)
        if letters:
            if not other_letters(project, e):
                continue
            pre = prefix_for(project, e.defn)
            got = split(e.attrs.get("TAG", ""), tag_prefix(project, e), w)
        else:
            pre = tag_prefix(project, e)
            got = split(e.attrs.get("TAG", ""), pre, w)
            if got is not None and got[0] == page and e.attrs.get("TAG") not in seen:
                seen.add(e.attrs["TAG"])
                continue
        taken = used_counts(project, pre, page, skip={e.id}, on=sheet)
        if got is not None and got[0] == page and not letters:
            taken.add(got[1])                   # (a duplicate: not its own count again)
        n = got[1] if got is not None and got[1] not in taken else lowest_free(taken)
        attrs = _put_tag(dict(e.attrs), give(project, pre, page, n))
        attrs.setdefault("DEV", uuid.uuid4().hex[:12])
        if attrs == e.attrs:
            continue                    # (still no tag: the page has no count left)
        seen.add(attrs.get("TAG"))
        ed.change(sheet, e.copy(attrs=attrs))
        changed += 1
    return changed


def fix_sheets(ed, project, sheets):
    """fix_sheet on each of sheets, in order; and, when that left a device with no tag for want
    of a free count (project.tags_full), once more: a device on a later sheet that held a
    count of another page (LT93 on page 34, its tag of a page in Roman numerals) gave it up
    when its own sheet's turn came, after the earlier sheets' devices found none free (the
    sweep, 0.39, seed 13006, step 1432). Returns how many changed."""
    full = set(project.tags_full)
    n = sum(fix_sheet(ed, project, s) for s in sheets)
    if n and project.tags_full - full:
        project.tags_full = full        # (asked about only if the second pass finds none)
        n += sum(fix_sheet(ed, project, s) for s in sheets)
    return n


def _program_tag(project, e, width, page):
    """(prefix, page, count) of device e's tag when numbering gave it (unlocked, made as the
    project's tags are: prefix, page, its sheet's, and width digits), (prefix, None, None) when
    it has no tag yet (none, or only its prefix and ?), else None: a tag typed by hand (or
    imported, or another page's), kept as it is."""
    pre = tag_prefix(project, e)
    tag = (e.attrs.get("TAG") or "").strip()
    if locked(e):
        return None
    if not tag or tag in (pre + "?", (e.defn.tag_letter or "") + "?"):
        return pre, None, None
    got = split(tag, pre, width)
    return (pre,) + got if got is not None and got[0] == page else None


def digits_fit(project, width):
    """[(prefix, page)] whose counts don't fit width digits (a page past 99 of a letter, for
    two): those set_digits(width) would leave with no tag."""
    w = digits(project)
    out = set()
    for s in project.sheets:
        for e in s.inserts():
            if is_device(e):
                got = _program_tag(project, e, w, tag_page(project, s))
                if got is not None and got[2] is not None and got[2] >= 10 ** width:
                    out.add((got[0], tag_page(project, s)))
    return sorted(out)


def set_digits(ed, project, width):
    """Switch the project to tags of width digits (3: CR1001 on page 1, CR10001 on page 10; 4:
    CR10001 on page 1; 2: back to CR101), in edit ed (one step of Undo). Every device whose tag numbering gave
    (_program_tag: unlocked and made as the project's tags are, of its sheet's page) keeps its
    page and count in the new digits (CR105 becomes CR1005); one with no tag yet takes the
    lowest free count of its page, in the sheet's numbering order. A locked tag, and an
    unlocked one not made as numbering makes them (imported: CR1, MAIN; another page's), is a
    tag typed by hand: kept as it is, its
    count skipped when it reads as one in the new digits (CR1005 typed on page 10 holds page
    1's 005); so does a leftover contact's tag (used_counts). A count that doesn't fit (past 99, back to two) leaves the device with no tag
    (give). Contacts, footprints and cross-references follow as for any new tag. Returns how
    many changed."""
    old = digits(project)
    if width == old:
        return 0
    plan = []                                   # (sheet, device, prefix, page, count or None)
    held = set()                                # the tags kept as typed, upper case
    for s in project.sheets:
        page = tag_page(project, s)
        key = order_key(s, project.number_order(s))
        devs = sorted((e for e in s.inserts() if is_device(e)),
                      key=lambda e: key(e.pos, [q for _n, q in e.pin_points()]))
        for e in devs:
            got = _program_tag(project, e, old, page)
            if got is None:
                if e.attrs.get("TAG"):
                    held.add(e.attrs["TAG"].strip().upper())
                continue
            plan.append((s, e, got[0], page, got[2]))
    # (a leftover, a contact or footprint whose device is gone, keeps its tag as it is: it
    # holds whatever count it reads as in the new digits, so no device takes its tag then)
    alive = set(devices(project))
    for s in project.sheets:
        for e in s.inserts():
            if not is_device(e) and _leftover_kind(e) and e.attrs.get("PARENT") not in alive:
                held.add(e.attrs["TAG"].strip().upper())
    taken = {}                                  # (prefix, page) -> counts
    for tag in held:
        for (pre, page) in {(p[2], p[3]) for p in plan}:
            got = split(tag, pre.upper(), width)
            if got and got[0] == page:
                taken.setdefault((pre, page), set()).add(got[1])
    # (read in the old digits above; given in the new ones from here)
    ed.project_settings({DIGITS: width})
    later, give_now = [], []
    for item in plan:
        s, e, pre, page, n = item
        mine = taken.setdefault((pre, page), set())
        if n is not None and n < 10 ** width and n not in mine:
            mine.add(n)
            give_now.append((s, e, make(pre, page, n, width)))
        else:
            later.append(item)
    for s, e, pre, page, _n in later:
        mine = taken[(pre, page)]
        n = lowest_free(mine)
        mine.add(n)
        give_now.append((s, e, give(project, pre, page, n)))
    changed = 0
    for s, e, tag in give_now:
        attrs = _put_tag(dict(e.attrs), tag)
        attrs.setdefault("DEV", uuid.uuid4().hex[:12])
        if attrs != e.attrs:
            ed.change(s, e.copy(attrs=attrs))
            changed += 1
    return changed


def roman_before(ed, project):
    """Ids of project's sheets that were numbered in Roman numerals before ed's changes (its
    settings and the sheets' own choices as they were; a sheet ed added counts as it is now):
    their tags with no page (CR7) were numbering's, not typed, and follow a numbered page."""
    from .model import ROMAN_SETTING
    settings, meta = project.settings, {}
    for op in reversed(ed.ops):
        if op[0] == "settings":
            settings = op[1]
        elif op[0] == "meta":
            meta[op[1]] = op[2]
    out = set()
    for s in project.sheets:
        m = meta.get(s.id) or {}
        own = m.get("roman", s.roman) if s.id in meta else s.roman
        kind = m.get("kind", s.kind)
        if own if own is not None else (
                s.report == "contents" or bool(settings.get(ROMAN_SETTING.get(kind, "")))):
            out.add(s.id)
    return out


def sync_pages(ed, project):
    """Unlocked device tags whose page part isn't their sheet's page number any more (the sheet
    was renumbered or moved) take the right page, keeping their count when it's free. A
    footprint that names a device by its tag alone (typed, not linked) follows it: TB2402
    becomes TB2502 with its strip, TB2402-4 TB2502-4 (the long battery, 0.32.3, seed 32301:
    footprints tagged X2402 in the edit that grew the bill of materials by a page were left
    naming a strip that was X2502 by the end of it; contacts link themselves first,
    sync_children, so only footprints were left behind)."""
    w = digits(project)
    # (a tag with no page on a page that was Roman before this edit is numbering's: it follows
    # its page now numbered, Q43 on page 4 became Q443 (the battery, 0.36.6, seed 36604);
    # one on a page numbered all along was typed so, and stays)
    was_roman = roman_before(ed, project)

    def typed(got, page, s):
        return typed_short(got, page) and s.id not in was_roman
    owners = {}                         # old tag (upper case) -> how many devices had it
    renamed = {}                        # old tag (upper case) -> new tag
    # (the devices that will follow their pages, first: a tag about to move doesn't take its
    # count from one coming onto its page; pages after a bill of materials grown by a page
    # each move up one, page 27's K2702 found page 28's K2802 still there and became K2801;
    # the sweep, 0.33, seed 7208)
    moving = set()
    for s in project.sheets:
        page = tag_page(project, s)
        for e in s.inserts():
            if is_device(e) and not locked(e):
                got = split(e.attrs.get("TAG", ""), tag_prefix(project, e), w)
                if got is not None and got[0] != page and not typed(got, page, s):
                    moving.add((s.id, e.id))
    for s in project.sheets:
        page = tag_page(project, s)
        for e in list(s.entities.values()):
            if not is_device(e):
                continue
            old = (e.attrs.get("TAG") or "").strip().upper()
            if old:
                owners[old] = owners.get(old, 0) + 1
            if locked(e):
                continue
            pre = tag_prefix(project, e)
            got = split(e.attrs.get("TAG", ""), pre, w)
            if got is None or got[0] == page or typed(got, page, s):
                continue
            moving.discard((s.id, e.id))
            taken = used_counts(project, pre, page, skip={e.id}, on=s, moving=moving)
            n = got[1] if got[1] not in taken else lowest_free(taken)
            new = give(project, pre, page, n)
            ed.change(s, e.copy(attrs=_put_tag(dict(e.attrs), new)))
            if old and new:
                renamed[old] = new
    # (a tag two devices had names neither for sure: such footprints are left as typed)
    renamed = {k: v for k, v in renamed.items() if owners.get(k) == 1}
    if renamed:
        _follow_typed_footprints(ed, project, renamed)


def _follow_typed_footprints(ed, project, renamed):
    """Footprints with no device linked whose typed tag names a device renamed (renamed: old
    tag in upper case -> new tag) take its new tag, or its new tag and the same terminal
    number after a dash."""
    for s in project.sheets:
        for e in list(s.inserts()):
            if not is_footprint(e) or (e.attrs.get("PARENT") or "").strip():
                continue
            tag = (e.attrs.get("TAG") or "").strip()
            if not tag:
                continue
            up = tag.upper()
            new = renamed.get(up)
            if new is None:
                head, dash, num = up.rpartition("-")
                if dash and num.isdigit() and head.strip() in renamed:
                    new = "%s-%s" % (renamed[head.strip()], tag.rpartition("-")[2])
            if new is not None and new != tag:
                ed.change(s, e.copy(attrs=dict(e.attrs, TAG=new)))


def moved_back(sheet, ents):
    """Objects Cut took, about to be pasted the first time (a move, MainWindow.paste_moves):
    everything kept as it was, tags typed or not, devices (their contacts and footprints still
    theirs), terminal numbers, connectors' names, typed wire numbers; each a new hidden id, and
    a group cut whole a group again."""
    from .groups import regroup
    regroup(sheet, ents)
    for e in ents:
        e.id = None
    return ents


def retag_copies(project, sheet, ents, links=True, keep_typed=False):
    """Objects about to be added to sheet as copies (Copy, Ctrl+drag, Paste, Mirror keeping the
    original, arrays, circuits, Duplicate sheet): each unlocked device gets a free tag of this
    page (its count kept when that's free here, so CR601 pasted on page 7 becomes CR701) and
    every copy a new hidden id. What was typed is not copied (the owner, 0.30.8: "they need to
    either be blank or ask what they should be", then "Blank, type them"): a device with a
    locked tag gets none (CR?), locked, for you to type; a wire with a typed number none, and
    numbering gives it the next (the owner, Dec 8 2026: copied wires left blank, Renumber
    leaving them so); with links, an
    off-sheet connector or arrow no name and no source it was linked to, so it joins nothing
    (circuits name theirs anew). A footprint (not a terminal's) becomes the next device of its
    catalog number with no footprint yet, else no device's ("?"). A blank copied stays blank. keep_typed: a saved circuit placed
    keeps what was typed in it, as a part of its design (L1, a power rail's name). Copies of a
    group are a group of their own (groups.regroup)."""
    from .groups import regroup
    regroup(sheet, ents)
    page = tag_page(project, sheet)
    planned = {}                                   # prefix -> counts given in this batch
    free = None                     # (devices with no footprint yet, worked out once a batch)
    by_tag = []                     # (terminals of a strip known by its tag alone)
    out = []
    for e in ents:
        if isinstance(e, Wire):
            if e.num_lock and not keep_typed:
                e = e.copy(num=None, num_lock=False)
        elif links and isinstance(e, Insert) and e.defn is not None and \
                e.defn.wiring == "link":
            attrs = {k: v for k, v in e.attrs.items() if k not in ("TAG", "FROM")}
            e = e.copy(attrs=attrs)
        elif is_footprint(e) and not keep_typed and not _terminal_block(e.defn) and \
                not _end_piece(e.defn) and (e.attrs.get("PARENT") or e.attrs.get("TAG")):
            # (the owner, Dec 8 2026: "When copying panel footprints, the new one takes the
            # same tag number": a copy is the next device of its catalog number with no
            # footprint yet, as Insert offers it, else no device: "?", double-click to link)
            if free is None:
                free = footprint_candidates(project)
            attrs = {k: v for k, v in e.attrs.items()
                     if k not in ("PARENT", "TAG", "ADDON") and k not in LINKED_ATTRS}
            cat = (e.attrs.get("CAT") or own_default(e.defn, "CAT")).strip().upper()
            got = next((x for x in free if cat and
                        (x[1].attrs.get("CAT") or "").strip().upper() == cat), None)
            if got is not None:
                free.remove(got)
                attrs = link_footprint(attrs, got[1], e.defn)
            e = e.copy(attrs=attrs)
        elif is_device(e):
            attrs = dict(e.attrs, DEV=uuid.uuid4().hex[:12])
            if locked(e) and keep_typed and (attrs.get("TAG") or "").strip():
                pass                    # (a circuit's tag typed in it: kept, as before)
            elif locked(e):
                # (typed: none, for you to type; up to 0.30.7 the typed tag was kept, a
                # duplicate, and a lock on no tag got one, the long battery, 0.25, seed 4913:
                # Make block now tags the device it places, so a locked device with no tag
                # is one left blank on purpose)
                attrs.pop("TAG", None)
            else:
                # (in the project's letters: a JIC device pasted into an IEC project, CR601,
                # becomes K701; its count kept when free)
                pre = prefix_for(project, e.defn)
                taken = used_counts(project, pre, page) | planned.setdefault(pre, set())
                got = split(attrs.get("TAG", ""), tag_prefix(project, e), digits(project))
                n = got[1] if got and got[1] not in taken else lowest_free(taken)
                planned[pre].add(n)
                _put_tag(attrs, give(project, pre, page, n))
            e = e.copy(attrs=attrs)
        elif numbered(e) and any(e.attrs.get(a) for a in NUMBER_ATTRS):
            # a copied terminal takes the next free number on its strip (an outlet, on its
            # distribution block): number_terminals numbers one linked to a Terminal strip;
            # one going by its strip's tag alone, below
            e = e.copy(attrs={k: v for k, v in e.attrs.items() if k not in NUMBER_ATTRS})
            if number_attr(e) == "TERM" and not e.attrs.get("PARENT") and \
                    (e.attrs.get("TAG") or "").strip():
                by_tag.append(e)
        e.id = None                     # (a copy: a new object, whatever kind it is)
        out.append(e)
    _number_by_tag(project, sheet, by_tag)
    return out


def _number_by_tag(project, sheet, ents):
    """Copied terminals of a strip known by its tag alone (TB902: no Terminal strip so tagged)
    take its lowest free numbers, in the sheet's numbering order, a run of them for a terminal
    block of several poles (the owner, Dec 10 2026: "When I copy and paste a tb, it doesn't
    automatically give me a terminal number"; before, they were left blank)."""
    from . import strips
    used = {}
    key = order_key(sheet, project.number_order(sheet))
    for e in sorted(ents, key=lambda x: key(x.pos)):
        fp = e.defn.kind == "footprint"
        tag = e.attrs["TAG"].strip().upper()
        got = used.get((fp, tag))
        if got is None:
            got = used[(fp, tag)] = {int(n) for n in strips.held(project, fp, tag)
                                     if n.isdigit()}
        k = pole_count(e, "TERM")
        n = 1
        while any(n + i in got for i in range(k)):
            n += 1
        got.update(n + i for i in range(k))
        e.attrs["TERM"] = str(n)


# ---- contacts and their parent ------------------------------------------------------------
# A contact (a symbol whose role is "child": a relay contact, an overload contact...) belongs
# to a parent device (a coil, a pushbutton operator...) through the parent's hidden id: its
# attribute PARENT holds the parent's DEV. It shows the parent's tag (kept in its TAG, which
# follows the parent: sync_children). A contact with a tag but no parent yet (its device erased,
# or none yet) links itself to a device given that tag later, typed on it: automatic numbering
# skips the tags such leftovers hold (used_counts).

def is_child(e):
    d = getattr(e, "defn", None)
    return isinstance(e, Insert) and d is not None and d.kind == "symbol" and d.role == "child"


def is_contact_block(e):
    """A pushbutton's or selector switch's contact block (a contact whose device is a PB or SS,
    normally open or closed): bought as a part of its own, unlike a relay's contacts, which
    are the relay's."""
    d = getattr(e, "defn", None)
    return is_child(e) and d.prefix in ("PB", "SS") and d.contact in ("NO", "NC")


def last_contact_part(project, block):
    """The manufacturer, catalog number, description and contacts per part
    ({"MFR", "CAT", "DESC", "CONTACTS"}) of the newest contact block of this block that has a
    catalog number, or None: what the next one placed starts with (the owner, Dec 15 2026,
    asking for a catalog number as a contact block is placed; filled in, not asked)."""
    best = None
    for s in project.sheets:
        for e in s.inserts():
            if e.block_name == block and is_child(e) and (e.attrs.get("CAT") or "").strip() \
                    and (best is None or e.id > best.id):
                best = e
    if best is None:
        return None
    return {k: best.attrs[k] for k in ("MFR", "CAT", "DESC", "CONTACTS") if best.attrs.get(k)}


def _end_piece(defn):
    from .panelwiring import end_piece
    return end_piece(defn)


def _terminal_block(defn):
    from .panelwiring import terminal_block
    return terminal_block(defn)


def is_footprint(e):
    d = getattr(e, "defn", None)
    return isinstance(e, Insert) and d is not None and d.kind == "footprint"


def footprint_candidates(project, cat="", addons=False):
    """[(sheet, device)] a footprint about to be placed can be (the owner, 0.16: "I need parts
    to auto label when inserting footprints"): the devices no footprint is yet (linked, or
    with its tag), one with the footprint's catalog number first, then in page order and,
    on a page, by tag. addons (Insert): devices with an extra part waiting for its footprint
    too (addparts.open_slots), never for a copy (Copy keeps to devices with none)."""
    linked, tagged = set(), set()
    for s in project.sheets:
        for e in s.inserts():
            if is_footprint(e):
                if e.attrs.get("PARENT"):
                    linked.add(e.attrs["PARENT"])
                if e.attrs.get("TAG"):
                    tagged.add(e.attrs["TAG"].strip().upper())
    cat = (cat or "").strip().upper()
    out = []
    for i, s in enumerate(project.sheets):
        for e in s.inserts():
            dev, tag = e.attrs.get("DEV"), e.attrs.get("TAG", "").strip()
            if not is_device(e) or not dev or dev in linked or tag.upper() in tagged:
                continue
            same = bool(cat) and e.attrs.get("CAT", "").strip().upper() == cat
            m = re.match(r"([A-Za-z]*)(\d*)", tag)
            out.append(((0 if same else 1, i, m.group(1), int(m.group(2) or 0), tag), s, e))
    if addons:
        # (Insert: a device's extra part waiting for its footprint, the 4th pole beside its
        # disconnect, addparts.py: first when it is of the footprint's catalog number, else
        # after the devices; one entry a device)
        from . import addparts
        seen = set()
        for s, e, part in addparts.open_slots(project, contacts=True):
            dev = e.attrs.get("DEV") or ""
            same = bool(cat) and part["cat"].upper() == cat
            if dev in linked and dev not in seen and (same or not cat):
                seen.add(dev)
                out.append(((-1 if same else 2, project.sheets.index(s), "", 0,
                             e.attrs.get("TAG", "")), s, e))
    out.sort(key=lambda t: t[0])
    return [(s, e) for _k, s, e in out]


# a device's attributes its footprint has too, kept the same both ways (the owner, 0.18.1:
# "once linked, I should be able to see and show the attributes from the linked schematic
# device"; asked: edit from either): its ratings
LINKED_ATTRS = tuple(RATING_FIELDS) + ("RATING",)
# (a device's attributes that are its identity, place or wiring: never its footprint's)
_NOT_LINKED = ("TAG", "DEV", "PARENT", "MFR", "CAT", "DESC", "LOC", "TERM", "OUTLET", "ADDR",
               "PINS", "XREF", "FROM", "XDEV", "TAG_LOCK")
_ATTR_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")


def linked_keys(device):
    """The attributes a device's footprint has too: its ratings, then each attribute its block
    defines beyond them (the owner, Dec 8 2026: "I added IPA to the VFDs, but I can't make it
    displayable": Add attribute on its symbol), in the block's order."""
    keys = list(LINKED_ATTRS)
    d = device.defn
    for a in (d.attr_texts if d is not None else ()):
        k = a["attr"]
        if k not in keys and _ATTR_NAME.match(k) and k not in d.label_joins and \
                not any(k == n or k.startswith(n) and k[len(n):].isdigit() for n in _NOT_LINKED):
            keys.append(k)
    return keys


def linked_values(attrs, device):
    """attrs with the device's ratings and other attributes (linked_keys): its values, none
    where it has none."""
    out = dict(attrs or {})
    for k in linked_keys(device):
        v = device.attrs.get(k, "")
        if v:
            out[k] = v
        else:
            out.pop(k, None)
    return out


# a footprint block's own properties, the default for every copy of it
OWN_FIELDS = {"MFR": "manufacturer", "CAT": "catalog", "DESC": "description"}


def own_default(defn, key):
    """What a footprint block says for key (MFR, CAT, DESC) where a copy has none ("")."""
    return str(getattr(defn, OWN_FIELDS[key], "") or "") if defn is not None else ""


def link_footprint(attrs, device, defn=None):
    """A footprint's attributes as the footprint of device: its id and tag, its ratings, and
    the device's manufacturer, catalog number and description where neither the footprint
    copy nor its block (defn, Properties...) has one: the footprint's own come first (the
    owner, 0.18.6: "shouldn't it default to the footprint settings?")."""
    out = dict(attrs or {})
    out["PARENT"] = device.attrs["DEV"]
    out["TAG"] = device.attrs.get("TAG", "")
    for k in OWN_FIELDS:
        if not out.get(k) and not own_default(defn, k) and device.attrs.get(k):
            out[k] = device.attrs[k]
    return linked_values(out, device)


def devices(project):
    """{hidden id: (sheet, device)} of every device in the project."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if is_device(e) and e.attrs.get("DEV"):
                out[e.attrs["DEV"]] = (s, e)
    return out


def parent_of(project, child, index=None):
    """(sheet, parent device) of a contact, or None (not linked, or its parent is gone)."""
    dev = child.attrs.get("PARENT")
    if not dev:
        return None
    return (index if index is not None else devices(project)).get(dev)


def candidates(project, sheet, prefix, pos, contact=None):
    """The devices a contact can belong to, as (sheet, device): parents (coils, operators)
    before plain devices, those with the contact's own prefix first (a CR contact: CR coils,
    then M, TR... coils, since a contactor's auxiliary contact is the same symbol), then, for a
    contact of a kind (contact: its block's, NO, NC...), the devices with no contact of that
    kind yet (the owner, Dec 10 2026: placing CR contacts one after another offered CR1601,
    "already taken", every time: "It needs to ask me the nearest untaken option"), then this
    sheet before the others, nearest first."""
    taken = set()
    if contact:
        for s in project.sheets:
            for e in s.inserts():
                if is_child(e) and e.defn.contact == contact and e.attrs.get("PARENT"):
                    taken.add(e.attrs["PARENT"])
    out = []
    for i, s in enumerate(project.sheets):
        for e in s.inserts():
            if is_device(e) and e.attrs.get("DEV"):
                here = s is sheet
                d = ((e.pos[0] - pos[0]) ** 2 + (e.pos[1] - pos[1]) ** 2) if here else 0.0
                out.append(((0 if e.defn.role == "parent" else 1,
                             0 if e.defn.prefix == prefix else 1,
                             1 if e.attrs["DEV"] in taken else 0, 0 if here else 1, i, d,
                             e.attrs.get("TAG", "")), s, e))
    out.sort(key=lambda t: t[0])
    return [(s, e) for _k, s, e in out]


def contacts_by_device(project):
    """{device id (DEV): [(kind, pin numbers, where)]}: the contacts linked to each device, as
    the Belongs to list shows them (the owner, Dec 10 2026: "how bout giving me a list of
    contacts to choose from"): their kind (NO, NC, or their block's name for another kind),
    their pin numbers ("13-14") and where they are (6-F3), in page order."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if not is_child(e) or not e.attrs.get("PARENT"):
                continue
            pins = "-".join(e.pin_number(pp["name"]) for pp in (e.defn.pins or ()))
            where = project.zone_text(s, e.pos[0], e.pos[1]) or \
                "sheet %s" % project.sheet_number(s)
            out.setdefault(e.attrs["PARENT"], []).append(
                (e.defn.contact or e.defn.name, pins, where))
    return out


def contacts_text(contacts):
    """A device's contacts for the Belongs to list: "NO: 13-14 at 6-F3, 23-24 at 6-G3   NC:
    none" (NO and NC always named; any other kind only when it has one)."""
    kinds = {}
    for kind, pins, where in contacts or ():
        kinds.setdefault(kind, []).append("%s at %s" % (pins, where) if pins else where)
    parts = ["%s: %s" % (k, ", ".join(kinds.get(k, ())) or "none") for k in ("NO", "NC")]
    parts += ["%s: %s" % (k, ", ".join(v)) for k, v in kinds.items() if k not in ("NO", "NC")]
    return "   ".join(parts)


def find_tag(project, tag, prefix=None):
    """(sheet, device) whose tag is tag (and prefix, when given), or None."""
    tag = (tag or "").strip().upper()
    if not tag:
        return None
    for s in project.sheets:
        for e in s.inserts():
            if is_device(e) and e.attrs.get("TAG", "").upper() == tag \
                    and (prefix is None or e.defn.prefix == prefix):
                return s, e
    return None


def link_attrs(attrs, parent):
    """attrs of a contact linked to parent (a device), or unlinked when parent is None (its
    tag kept as it is)."""
    out = dict(attrs or {})
    if parent is None:
        out.pop("PARENT", None)
    else:
        out["PARENT"] = parent.attrs["DEV"]
        out["TAG"] = parent.attrs.get("TAG", "")
    return out


def orphan_footprints(project, index=None):
    """[(sheet, footprint, device)]: footprints linked to no device whose tag is a device's
    that has no footprint yet, one footprint and one device of that tag (the owner, Dec 10
    2026: fuse blocks FU908 to FU911 placed before their fuses were drawn stayed footprints of
    their own, without the fuses' ratings; "Yes absolutely" to linking them). A strip's
    terminal footprints are left out (they carry the strip's tag, not a device's), and its end
    plates and end stops (no device's)."""
    from .panelwiring import end_piece, terminal_block
    index = devices(project) if index is None else index
    by_tag = {}
    for _dev, (_s, e) in index.items():
        by_tag.setdefault(e.attrs.get("TAG", "").strip().upper(), []).append(e)
    have = set()
    alone = {}
    for s in project.sheets:
        for e in s.inserts():
            if not is_footprint(e):
                continue
            if e.attrs.get("PARENT"):
                have.add(e.attrs["PARENT"])
            elif e.attrs.get("TAG", "").strip() and not terminal_block(e.defn) and \
                    not end_piece(e.defn):
                alone.setdefault(e.attrs["TAG"].strip().upper(), []).append((s, e))
    out = []
    for tag, fps in alone.items():
        devs = by_tag.get(tag, [])
        if len(fps) == 1 and len(devs) == 1 and devs[0].attrs["DEV"] not in have:
            out.append((fps[0][0], fps[0][1], devs[0]))
    return out


def link_orphans(ed, project, index=None):
    """Links the footprints orphan_footprints finds to their devices (ratings and all);
    returns them, [(sheet, footprint as it was, device)]."""
    got = orphan_footprints(project, index)
    for s, e, dev in got:
        ed.change(s, e.copy(attrs=link_footprint(e.attrs, dev, e.defn)))
    return got


def sync_children(ed, project):
    """Contacts show their parent's tag; a contact with a tag and no parent (never linked, or
    its device was deleted) links itself to a device that has that tag now; so does a
    footprint linked to no device (link_orphans)."""
    index = devices(project)
    link_orphans(ed, project, index)
    by_tag = {}
    for dev, (_s, e) in index.items():
        by_tag.setdefault(e.attrs.get("TAG", "").upper(), e)
    for s in project.sheets:
        for e in list(s.inserts()):
            if not is_child(e) and not (is_footprint(e) and e.attrs.get("PARENT")):
                continue                # (a footprint follows the device it was placed as)
            dev = e.attrs.get("PARENT")
            got = index.get(dev) if dev else None
            fp = is_footprint(e)
            if got is not None:
                want = link_attrs(e.attrs, got[1])
                if fp:
                    want = linked_values(want, got[1])      # (its device's ratings too)
                if want != e.attrs:
                    ed.change(s, e.copy(attrs=want))
            elif e.attrs.get("TAG"):
                p = by_tag.get(e.attrs["TAG"].upper())
                if p is not None:
                    want = link_attrs(e.attrs, p)
                    ed.change(s, e.copy(attrs=linked_values(want, p) if fp else want))
        # dashed boxes that belong to a device show its tag, as contacts do
        for e in list(s.entities.values()):
            if not is_linked_box(e):
                continue
            dev = e.attrs.get("PARENT")
            got = index.get(dev) if dev else None
            if got is not None:
                if got[1].attrs.get("TAG", "") != e.tag():
                    ed.change(s, e.copy(attrs=link_attrs(e.attrs, got[1])))
            elif e.tag() and not dev:
                p = by_tag.get(e.tag().upper())
                if p is not None:
                    ed.change(s, e.copy(attrs=link_attrs(e.attrs, p)))
    number_terminals(ed, project)
    # contacts placed or linked to another device: their pin numbers there (13-14, 21-22...)
    from .pinnumbers import number_contacts
    number_contacts(ed, project)


def is_linked_box(e):
    """A dashed box that belongs to a device (or names one by its tag)."""
    return isinstance(e, DashBox) and bool(e.attrs.get("PARENT") or e.attrs.get("TAG"))


def device_choices(project):
    """[(sheet, device)] a dashed box (or a contact) can belong to, in page order and by tag
    on a page: the Belongs to list."""
    out = []
    for i, s in enumerate(project.sheets):
        for e in s.inserts():
            if is_device(e) and e.attrs.get("DEV"):
                tag = e.attrs.get("TAG", "")
                m = re.match(r"([A-Za-z]*)(\d*)", tag)
                out.append(((i, m.group(1), int(m.group(2) or 0), tag), s, e))
    out.sort(key=lambda t: t[0])
    return [(s, e) for _k, s, e in out]


# (the attributes a child numbers itself by on its parent: a terminal's on its strip, an outlet's
# on its power distribution block, PDB1-1, PDB1-2...)
NUMBER_ATTRS = ("TERM", "OUTLET")


def number_attr(e):
    """The attribute a contact-like symbol is numbered by on its device (TERM, OUTLET), or
    None."""
    d = getattr(e, "defn", None)
    if d is None:
        return None
    if d.wiring == "pdb" and d.role == "child":
        return "OUTLET"                 # (shown in its tag: PDB1-1)
    return next((a["attr"] for a in d.attr_texts if a["attr"] in NUMBER_ATTRS), None)


def numbered(e):
    """A contact-like symbol numbered on its device (a terminal on its strip: TERM; an outlet
    on its distribution block: OUTLET)."""
    return number_attr(e) is not None


def pole_count(e, attr):
    """How many terminal numbers e takes on its strip: one for each pole of a terminal block
    of several (reports.terminal_poles), else one."""
    if attr != "TERM" or e.defn is None or len(e.defn.pins or ()) <= 2:
        return 1
    from . import reports
    return max(1, len(reports.terminal_poles(e)))


def numbers_of(e, attr):
    """The numbers e already holds on its strip (all its poles' for a terminal block of
    several: reports.pole_numbers), or None when it has none yet."""
    if pole_count(e, attr) > 1:
        from . import reports
        typed = [t.strip() for t in (e.attrs.get("TERMS") or "").split(",")]
        if not (e.attrs.get(attr) or "").strip() and not all(typed):
            return None
        return reports.pole_numbers(e)
    v = (e.attrs.get(attr) or "").strip()
    return [v] if v else None


def number_terminals(ed, project):
    """Terminals on a strip (outlets on a distribution block) without a number take the
    lowest free one there (1, 2, 3...); a number typed stays. A terminal block of several
    poles holds a number for each pole: its numbers are taken, and one with none yet takes the
    lowest free run of them (a terminal placed after TB201, numbered 2 with poles 2 to 5,
    takes 6, not 4)."""
    by_strip = {}
    for s in project.sheets:
        for e in s.inserts():
            if is_child(e) and numbered(e) and e.attrs.get("PARENT"):
                by_strip.setdefault((e.attrs["PARENT"], number_attr(e)), []).append((s, e))
    for (_parent, attr), items in by_strip.items():
        used = set()
        for _s, e in items:
            for v in numbers_of(e, attr) or ():
                if v.isdigit():
                    used.add(int(v))
        for s, e in sorted(items, key=lambda se: (project.sheets.index(se[0]),
                                                   order_key(se[0], project.number_order(se[0]))(
                                                       se[1].pos))):
            if numbers_of(e, attr) is not None:
                continue
            k = pole_count(e, attr)
            n = 1
            while any(n + i in used for i in range(k)):
                n += 1
            used.update(n + i for i in range(k))
            ed.change(s, e.copy(attrs=dict(e.attrs, **{attr: str(n)})))
