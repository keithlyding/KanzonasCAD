"""Number terminal footprints (the owner, Nov 30 2026: a strip's terminal blocks placed on a
DIN rail, each tagged only with the strip, TB901, numbered TB901-1, -2, -3... in one go). No Qt.

The footprints are numbered in order along their rail: left to right on a rail that runs
across, top to bottom on one that runs up and down (however the rail was drawn, from either
end; however each footprint is turned: by its rail point, the middle of its clip). Several
rails: the rails in reading order of their first end (top to bottom, then left to right).
Footprints on no rail come after those on rails, by position: left to right when they spread
wider than tall, else top to bottom.

Numbers go up by one from the start (the lowest number no other footprint of the strip has,
or one typed), passing over numbers another footprint of the strip already has, so no two
footprints end up with one number. A footprint numbered so is that terminal of its strip
(TERM; linked to the strip's Terminal strip symbol when there is one, else by the strip's
tag, as a footprint typed TB1-4 when placed): panelwiring finds the schematic terminal of
that number, when there is one, and its wires."""

from . import model as M
from . import panelwiring, railsnap, strips, tags

SAME_SPOT = 1e-4        # rail points this close: two footprints on top of each other


def is_terminal_footprint(e):
    """A placed terminal block footprint (its block's name or category says Terminal)."""
    return isinstance(e, M.Insert) and e.defn is not None and \
        panelwiring.terminal_block(e.defn)


def strip_tag(e, devs):
    """The strip tag a terminal footprint shows: its Terminal strip symbol's, else its own
    (upper case; "" for none); one tagged as a terminal, TB901-24, with no number of its own
    is strip TB901's (as typing TB901-24 makes it now: strips.typed_terminal)."""
    par = (e.attrs.get("PARENT") or "").strip()
    got = devs.get(par) if par else None
    if got is not None and strips.is_strip_device(got[1]):
        return (got[1].attrs.get("TAG") or "").strip().upper()
    tag = (e.attrs.get("TAG") or "").strip().upper()
    head, dash, num = tag.rpartition("-")
    if dash and head.strip() and num.strip().isdigit() and \
            not (e.attrs.get("TERM") or "").strip() and \
            not any((x.attrs.get("TAG") or "").strip().upper() == tag for _s, x in devs.values()):
        return head.strip()
    return tag


def strip_device(project, tag, devs=None):
    """The Terminal strip symbol tagged tag (the insert), or None."""
    tag = (tag or "").strip().upper()
    for _s, e in (devs if devs is not None else tags.devices(project)).values():
        if strips.is_strip_device(e) and (e.attrs.get("TAG") or "").strip().upper() == tag:
            return e
    return None


def _of_strip(e, tag, dev_id, devs):
    """Whether a terminal footprint stands for a terminal of the strip (tag, its device)."""
    par = (e.attrs.get("PARENT") or "").strip()
    if par and dev_id and par == dev_id:
        return True
    if par and par in devs:
        return False
    return (e.attrs.get("TAG") or "").strip().upper() == tag


def taken(project, tag, skip=(), devs=None):
    """{number} the strip's footprints other than those in skip (ids) already have."""
    devs = devs if devs is not None else tags.devices(project)
    dev = strip_device(project, tag, devs)
    dev_id = dev.attrs.get("DEV") if dev is not None else None
    out = set()
    for s in project.sheets:
        if s.kind != "panel":
            continue
        for e in s.inserts():
            if e.id in skip or not is_terminal_footprint(e):
                continue
            num = (e.attrs.get("TERM") or "").strip()
            if num and _of_strip(e, tag, dev_id, devs):
                out.add(num)
    return out


def schematic_numbers(project, tag, devs=None):
    """{number} of the strip's terminals drawn on the schematic (each pole's of a terminal
    block of several, 0.34.3)."""
    devs = devs if devs is not None else tags.devices(project)
    dev = strip_device(project, tag, devs)
    keys = {strips.TAG_KEY + tag}
    if dev is not None and dev.attrs.get("DEV"):
        keys.add(dev.attrs["DEV"])
    out = set()
    for s in project.sheets:
        for e in s.inserts():
            if not strips.is_terminal(e):
                continue
            if strips.key_of(e, devs) in keys:
                out.update(tags.numbers_of(e, "TERM") or ())
    return out


def lowest_free(nums):
    """The lowest number from 1 not in nums (strings)."""
    n = 1
    while str(n) in nums:
        n += 1
    return n


def _rail_axis(rail):
    """The rail's direction to number along: rightward on a rail running across, downward on
    one running up and down; and its first end that way."""
    (ux, uy), _n = rail.axes()
    if abs(ux) >= abs(uy):
        flip = ux < 0
    else:
        flip = uy > 0
    if flip:
        return (-ux, -uy), rail.p2
    return (ux, uy), rail.p1


def _rail_of(sheet, q):
    eps = 1e-6
    best = None
    for e in sheet.query((q[0] - eps, q[1] - eps, q[0] + eps, q[1] + eps)):
        if isinstance(e, M.Rail) and railsnap._sits_on(e, q, eps):
            _s, t = railsnap._across(e, q)
            if best is None or abs(t) < best[0]:
                best = (abs(t), e)
    return best[1] if best is not None else None


def order(sheet, ents):
    """ents (terminal footprints of one sheet) in the order they are numbered (see the
    module's notes)."""
    on, off = {}, []
    for e in ents:
        q = railsnap.rail_point(e)
        r = _rail_of(sheet, q)
        if r is None:
            off.append((q, e))
        else:
            on.setdefault(r.id, (r, []))[1].append((q, e))
    out = []
    rails = []
    for r, got in on.values():
        (ux, uy), start = _rail_axis(r)
        got.sort(key=lambda t: (round(t[0][0] * ux + t[0][1] * uy, 6), t[1].id))
        rails.append(((-round(start[1], 3), round(start[0], 3), r.id), got))
    rails.sort(key=lambda t: t[0])
    for _k, got in rails:
        out += [e for _q, e in got]
    if off:
        xs = [q[0] for q, _e in off]
        ys = [q[1] for q, _e in off]
        if max(xs) - min(xs) >= max(ys) - min(ys):
            off.sort(key=lambda t: (round(t[0][0], 6), -round(t[0][1], 6), t[1].id))
        else:
            off.sort(key=lambda t: (-round(t[0][1], 6), round(t[0][0], 6), t[1].id))
        out += [e for _q, e in off]
    return out


def stacked(ordered):
    """[(a, b)] of footprints next in the order whose rail points are on one spot (two
    footprints on top of each other: numbered one after the other, in the order drawn)."""
    out = []
    for a, b in zip(ordered, ordered[1:]):
        p, q = railsnap.rail_point(a), railsnap.rail_point(b)
        if abs(p[0] - q[0]) <= SAME_SPOT and abs(p[1] - q[1]) <= SAME_SPOT:
            out.append((a, b))
    return out


class Result:
    """What numbering did: numbered [(footprint, number)] in order, how many of them a
    schematic terminal stands behind (linked) and those without one yet (unlinked numbers),
    footprints on top of each other (stacked), and the blocks without pins (pinless)."""

    def __init__(self):
        self.numbered = []
        self.linked = 0
        self.unlinked = []
        self.stacked = []
        self.pinless = []
        self.off_rail = 0


def number(ed, project, sheet, ents, tag, start=None, renumber=True):
    """Number terminal footprints ents (of sheet) on strip tag in the edit ed, from start (None:
    the lowest free); renumber False leaves those numbered already as they are. Result."""
    tag = (tag or "").strip().upper()
    devs = tags.devices(project)
    dev = strip_device(project, tag, devs)
    todo = [e for e in ents if renumber or not (e.attrs.get("TERM") or "").strip()]
    ids = {e.id for e in todo}
    have = taken(project, tag, ids, devs)
    n = lowest_free(have) if start is None else int(start)
    sch = schematic_numbers(project, tag, devs)
    res = Result()
    ordered = order(sheet, todo)
    res.off_rail = sum(1 for e in todo if _rail_of(sheet, railsnap.rail_point(e)) is None)
    res.stacked = stacked(ordered)
    seen = set()
    for e in ordered:
        while str(n) in have:
            n += 1
        num = str(n)
        n += 1
        if dev is not None:
            attrs = dict(tags.link_footprint(e.attrs, dev, e.defn), TERM=num)
        else:
            attrs = dict(e.attrs, TAG=tag, TERM=num)
            attrs.pop("PARENT", None)
        if attrs != e.attrs:
            ed.change(sheet, e.copy(attrs=attrs))
        res.numbered.append((e, num))
        if num in sch:
            res.linked += 1
        else:
            res.unlinked.append(num)
        if not e.defn.pins and e.defn.name not in seen:
            seen.add(e.defn.name)
            res.pinless.append(e.defn)
    return res


def ranges(nums):
    """"5-7, 9" of numbers (strings, in order)."""
    out = []
    run = []
    for t in nums:
        if t.isdigit() and run and int(t) == int(run[-1]) + 1:
            run.append(t)
            continue
        if run:
            out.append(run[0] if len(run) == 1 else "%s-%s" % (run[0], run[-1]))
        run = [t]
    if run:
        out.append(run[0] if len(run) == 1 else "%s-%s" % (run[0], run[-1]))
    return ", ".join(out)


def report(res, tag):
    """The command line's summary of a Result."""
    n = len(res.numbered)
    if not n:
        return "No footprint numbered"
    nums = [num for _e, num in res.numbered]
    if not res.off_rail:
        how = "along the rail"
    elif res.off_rail == n:
        how = "by position (on no rail)"
    else:
        how = "along the rail, the %d on no rail after them by position" % res.off_rail
    msg = "%d footprint%s numbered %s-%s to %s-%s %s: %d linked to schematic terminals" % (
        n, "" if n == 1 else "s", tag, nums[0], tag, nums[-1], how, res.linked)
    if res.unlinked:
        msg += ", %d without one yet (%s %s)" % (len(res.unlinked), tag, ranges(res.unlinked))
    if res.stacked:
        num_of = {id(e): x for e, x in res.numbered}
        pairs = ["%s-%s and %s-%s" % (tag, num_of[id(a)], tag, num_of[id(b)])
                 for a, b in res.stacked]
        msg += "; on top of each other (two footprints in one place): " + ", ".join(pairs)
    return msg


def dashed(project):
    """[(sheet, terminal or terminal footprint, strip tag, number)] of those tagged as a
    strip's terminal, TB901-1, with no Terminal number (typed so before 0.31.1, when that
    made a strip of its own), in page order: what Update numbers offers to convert."""
    from . import pull
    whole = {(e.attrs.get("TAG") or "").strip().upper() for _s, e in
             tags.devices(project).values()}
    out = []
    for s in project.sheets:
        for e in s.inserts():
            d = e.defn
            if d is None or (e.attrs.get("TERM") or "").strip():
                continue
            if not (d.kind == "footprint" and panelwiring.terminal_block(d)) and \
                    not (d.kind == "symbol" and pull.is_terminal(e)):
                continue
            tag = (e.attrs.get("TAG") or "").strip().upper()
            head, dash, num = tag.rpartition("-")
            if dash and head.strip() and num.strip().isdigit() and tag not in whole:
                out.append((s, e, head.strip(), num.strip()))
    return out


def convert_dashed(ed, project, found):
    """Each of found (dashed) read as its strip and number in the edit ed (TAG TB901, TERM 1,
    linked to the Terminal strip TB901 when there is one: strips.typed_terminal), unless
    that number is on that strip already for another terminal (a schematic one for a
    terminal, another footprint for a footprint; two footprints tagged alike: the first):
    ([converted], [(sheet, left as it was, strip tag, number)])."""
    devs = tags.devices(project)
    have = {}
    # (numbers given in this run to schematic terminals: a block's poles, and single
    # terminals, which may share one: a terminal drawn twice; the sweep, 0.36, seed 9106: a
    # block typed TB908-1 took 1 to 4 that TB908-1 and TB908-2 had just been given)
    given_poles, given_one = {}, {}
    done, clashes = [], []
    for s, e, head, num in found:
        fp = e.defn.kind == "footprint"
        key = (fp, head)
        if key not in have:
            have[key] = taken(project, head, (), devs) if fp else \
                schematic_numbers(project, head, devs)
        # (a terminal block of several poles: a number for each pole from num on, every one
        # of them free, 0.34.3)
        k = 1 if fp else tags.pole_count(e, "TERM")
        nums = [str(int(num) + i) for i in range(k)]
        busy = set(have[key]) | given_poles.get(key, set())
        if k > 1:
            busy |= given_one.get(key, set())
        if any(n in busy for n in nums):
            clashes.append((s, e, head, num))
            continue
        if fp:
            have[key].add(num)
        else:
            (given_poles if k > 1 else given_one).setdefault(key, set()).update(nums)
        attrs = dict(e.attrs)
        if k > 1:
            attrs.pop("TERMS", None)        # (its poles counting on from num)
        ed.change(s, e.copy(attrs=strips.typed_terminal(project, e, attrs, again=True)))
        done.append(e)
    return done, clashes
