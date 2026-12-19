"""Reports drawn on sheets of the project (the roadmap's item 8: "report sheets drawn in the
project"; the owner wants it): a bill of materials, wire list, terminal strip list, terminal plan,
device wiring list, pull list, panel materials, the devices without a footprint or the torque
specs as a table of lines and texts on sheets of
kind Report, as many as it takes, in the room the border and title block leave, so it prints
and goes to PDF with the drawings.

A report sheet remembers which report it shows (Sheet.report); Update report sheets draws them
all again from the drawing as it is now (they aren't kept up to date as you draw: a table
redrawn at every change would make every edit slow on a big project).

No Qt."""

from . import model as M

LAYER = "REPORT"
ROW_H = 0.25                # (paper inches: a row, its text 0.1" high)
TEXT_H = 0.1
ELLIPSIS = chr(0x2026)      # (a cell cut short ends in it)
PAD = 0.05
# (the owner, Dec 13 2026, of a table of contents drawn in the top left corner at the usual
# size: "It is hard to see if I have the entire set of drawings bound on the left. There is
# also a lot of wasted space"; answer: centered and enlarged, every report)
GROW = 1.6                  # (a table on one page drawn up to this much bigger, to fill it)
BIND = 1.0                  # (paper inches kept clear on the left of the drawing area: binding)
AIR = 0.5                   # (paper inches of the free box left around the table)
EPS = 1e-9                  # (paper inches: a table enlarged to fill its width exactly fits)
TEXT_FILL = 0.6             # (of a row's height, the most an enlarged table's text takes)
GAP = 0.5                   # (paper inches between the columns of a table of contents)


def kinds():
    """{key: title} of the reports a sheet can show, in menu order. The titles are their
    sheets' titles, so they are in title case (the owner, Dec 3 2026: "title pages need to
    follow normal capitalization rules. It should be 'Bill of Materials'"): every word
    capitalized but articles, short conjunctions and prepositions (of, a, without)."""
    return {"bom": "Bill of Materials", "wires": "Wire List", "terminals": "Terminal Strip List",
            "terminal_plan": "Terminal Plan", "wiring": "Device Wiring List",
            "pull": "Pull List", "materials": "Panel Materials",
            "missing_fp": "Devices without a Footprint", "torque": "Torque Specifications",
            "contents": "Table of Contents"}


CONTENTS_HEAD = ["Page", "Title", "Revision"]


def contents_rows(project):
    """[[page, title, revision]] of every sheet, in the Sheets panel's order (a table of
    contents page too): the page and revision as its title block shows them."""
    from .sheetframe import field_values
    out = []
    for s in project.sheets:
        v = field_values(project, s)
        out.append([project.sheet_number(s), s.title, v.get("Revision", "")])
    return out


def table(project, key):
    """(header, rows) of a report, from the drawing as it is."""
    from . import bom, materials, missing_fp, panelwiring, pull, reports, strips, torque
    if key == "bom":
        return bom.table(project)
    if key == "wires":
        return reports.WIRE_HEAD, reports.wire_rows(project)
    if key == "terminals":
        return reports.TERM_HEAD, reports.terminal_rows(project)
    if key == "terminal_plan":
        return strips.table(project)
    if key == "wiring":
        return panelwiring.table(project)
    if key == "pull":
        return pull.table(project)
    if key == "materials":
        return materials.table(project)
    if key == "missing_fp":
        return missing_fp.table(project)
    if key == "torque":
        return torque.table(project)
    if key == "contents":
        return CONTENTS_HEAD, contents_rows(project)
    raise KeyError(key)


def _fit(text, width, f=1.0):
    """text cut to width (paper inches, as the program measures text: model.text_width)
    with an ellipsis when it doesn't fit; f: the table's size against the usual (_shrink)."""
    room = width - 2 * PAD * f
    if M.text_width(text, TEXT_H * f) <= room + EPS:
        return text
    lo, hi = 0, len(text)
    while lo < hi:                      # (the longest start that fits with the ellipsis)
        mid = (lo + hi + 1) // 2
        if M.text_width(text[:mid] + ELLIPSIS, TEXT_H * f) <= room:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ELLIPSIS if lo else ""


def _shrink(head, room):
    """The table's size against the usual (1.0, or less): small enough that each column has
    the room four characters need. A title block strip leaving the drawing 2.7" of a 17"
    sheet cut every cell of a ten-column report to an ellipsis (the sweep, 0.33, seed 7407):
    smaller text, every cell read."""
    need = len(head) * (M.text_width("8888", TEXT_H) + 2 * PAD)
    return min(1.0, room / need) if need > 0 and room > 0 else 1.0


def _widths(head, rows, room, f=1.0):
    """Column widths (paper inches) in proportion to what they hold, fitting room; f: the
    table's size against the usual (_shrink)."""
    want = []
    for i, h in enumerate(head):
        cells = [str(h)] + [str(r[i]) for r in rows if i < len(r)]
        want.append(max(M.text_width(c[:60], TEXT_H * f) for c in cells) + 2 * PAD * f)
    total = sum(want) or 1.0
    if total <= room + EPS:
        return want
    # (short of room, the wide columns give it up: each column keeps what four characters need,
    # or less when it wants less; the rest shared out in proportion to what more each wants.
    # Shrunk all alike, the BOM's Item column came out too narrow for "3", left empty, the
    # long battery's seed 4792)
    floor = [min(w, M.text_width("8888", TEXT_H * f) + 2 * PAD * f) for w in want]
    spare = room - sum(floor)
    if spare <= 0:
        f = room / (sum(floor) or 1.0)
        return [w * f for w in floor]
    more = sum(w - lo for w, lo in zip(want, floor)) or 1.0
    return [lo + (w - lo) * spare / more for w, lo in zip(want, floor)]


def free_box(area, tb):
    """The biggest box of the drawing area clear of the title block (paper inches): above or
    below it, or beside it, wherever it is (the battery's seed 453: a title block moved to the
    top left left a box 0.57" wide beside it, where 0.21 looked only above a bottom one or
    beside a right-hand one, and every cell of the report came out empty). The whole area when
    the title block is outside it."""
    x0, y0, x1, y1 = area
    if tb is None or tb[0] >= x1 or tb[2] <= x0 or tb[1] >= y1 or tb[3] <= y0:
        return area
    boxes = [(x0, y0, x1, min(y1, tb[1])), (x0, max(y0, tb[3]), x1, y1),
             (x0, y0, min(x1, tb[0]), y1), (max(x0, tb[2]), y0, x1, y1)]
    # (room for the header and a few rows first, then the most room)
    return max(boxes, key=lambda b: ((b[3] - b[1]) >= 4 * ROW_H and b[2] > b[0],
                                     max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])))


def _table_box(area, box, need=(0.0, 0.0)):
    """The box a table is centered in (paper inches). need: the table's width and height at
    the usual size. The free box less AIR all round and BIND clear of the drawing area's
    left side (binding) when the table fits in it; else the free box with only BIND kept, when
    its width fits there (a table of several pages keeps every row the free box has room
    for); else the free box itself (a narrow strip beside a title block)."""
    x0, y0, x1, y1 = box
    inner = (max(x0 + AIR, area[0] + BIND), y0 + AIR, x1 - AIR, y1 - AIR)
    if inner[2] - inner[0] >= need[0] and inner[3] - inner[1] >= max(need[1], 4 * ROW_H):
        return inner
    bound = (max(x0, area[0] + BIND), y0, x1, y1)
    if bound[2] - bound[0] >= need[0]:
        return bound
    return box


def pages(project, sheet, head, rows, columns=False):
    """The table on as many pages as it takes: [[entities of a page]], drawn in sheet's units
    in the room its frame and title block leave (every page the same shape as sheet).
    columns: rows past what a page holds go into another column of the table to the right
    (its header drawn again over it) while the page has room across, before another page."""
    from .scalefit import room
    k = sheet.k()
    area, tb = room(project, sheet)
    want = sum(_widths(head, rows, float("inf"), 1.0))
    x0, y0, x1, y1 = _table_box(area, free_box(area, tb), (want, (len(rows) + 1) * ROW_H))
    f = ft = _shrink(head, x1 - x0)
    c = 1
    if columns and f >= 1.0 and rows:
        # (the owner, Dec 14 2026: "If the TOC gets too long, instead of adding a new page,
        # insert another column to the right")
        per1 = max(1, int((y1 - y0) / ROW_H + EPS) - 1)
        most = max(1, int((x1 - x0 + GAP) / (want + GAP) + EPS)) if want > 0 else 1
        c = max(1, min(most, -(-len(rows) // per1)))
    if c > 1:
        one = len(rows) <= c * per1
        rpc = -(-len(rows) // c) if one else per1
        if one:
            # (on one page: the rows shared out evenly, the columns drawn bigger as the
            # table of one column is, as far as the box lets them)
            wide = (x1 - x0) / (c * want + (c - 1) * GAP)
            f = max(1.0, min(GROW, (y1 - y0) / ((rpc + 1) * ROW_H), wide))
            ft = max(f, min(GROW, wide, TEXT_FILL * f * ROW_H / TEXT_H))
    else:
        one = f >= 1.0 and rows and (y1 - y0) >= (len(rows) + 1) * ROW_H
        if one:
            # (a table that fits on one page drawn bigger, up to GROW, as far as the box lets
            # it: its rows as tall as the box's height lets them, its text up to TEXT_FILL of
            # a row, as wide as the box lets it; the owner's 32-sheet contents page has its
            # rows a few percent taller and its text half as tall again)
            wide = (x1 - x0) / want if want > 0 else GROW
            f = max(1.0, min(GROW, (y1 - y0) / ((len(rows) + 1) * ROW_H), wide))
            ft = max(f, min(GROW, wide, TEXT_FILL * f * ROW_H / TEXT_H))
    th, rh, pad, gap = TEXT_H * ft, ROW_H * f, PAD * ft, GAP * ft
    widths = _widths(head, rows, ((x1 - x0) - (c - 1) * gap) / c, ft)
    # (a table enlarged to fill its page is on that one page: its rows made as tall as the
    # height lets them, the rows a page holds came out a hair short by rounding, and its
    # last row went onto a page of its own, the battery, seed 933)
    if c == 1:
        rpc = len(rows) if one else max(1, int((y1 - y0) / rh + EPS) - 1)
    out = []
    for start in range(0, max(1, len(rows)), rpc * c):
        part = rows[start:start + rpc * c]
        cols = [part[i:i + rpc] for i in range(0, len(part), rpc)] or [[]]
        ents = []
        n = max(len(col) for col in cols) + 1
        span = len(cols) * sum(widths) + (len(cols) - 1) * gap
        # (centered in the box: across on every page, up and down on a page not full)
        left = x0 + max(0.0, (x1 - x0) - span) / 2.0
        top = y1 - max(0.0, (y1 - y0) - n * rh) / 2.0
        for col in cols:
            _grid(ents, head, col, widths, left, top, rh, th, pad, ft, k)
            left += sum(widths) + gap
        out.append(ents)
    return out


def _grid(ents, head, part, widths, left, top, rh, th, pad, ft, k):
    """One column of a table, its header over part's rows, drawn into ents from its top
    left corner (paper inches; k: the sheet's units for one)."""
    n = len(part) + 1
    bottom = top - n * rh
    right = left + sum(widths)
    for i in range(n + 1):
        y = top - i * rh
        ents.append(M.Line((left * k, y * k), (right * k, y * k), layer=LAYER))
    x = left
    for w in widths + [0.0]:
        ents.append(M.Line((x * k, top * k), (x * k, bottom * k), layer=LAYER))
        x += w
    for j, line in enumerate([head] + part):
        y = top - (j + 1) * rh + (rh - th) / 2.0
        x = left
        for i, w in enumerate(widths):
            val = str(line[i]) if i < len(line) else ""
            if val:
                ents.append(M.Text(((x + pad) * k, y * k), _fit(val, w, ft), th * k, 0.0,
                                   layer=LAYER))
            x += w


# (own_layout too: a page given the first page's own size, but marked as following the
# project, went back to the project's size at its next change of the project's settings; the
# long battery, 0.32, seed 6411, and the battery, 0.32.3, seed 7101)
LAYOUT = ("size", "cols", "rows", "col_start", "row_start", "rotation", "scale", "scale_name",
          "show_border", "show_title_block", "own_layout")


def _layout(shape):
    d = shape.meta_dict()
    return {k: d[k] for k in LAYOUT if k in d}


def _sig(project, sheet, rows):
    """A short fingerprint of a table's rows and the room its page leaves it (Sheet.report_sig:
    a page made bigger or smaller, or its title block moved, draws it again too; the battery,
    seed 91218: a contents page's scale changed left its table past the border)."""
    import hashlib
    import json
    from .scalefit import room
    area, tb = room(project, sheet)
    box = [round(c, 6) for c in free_box(area, tb)] + [round(sheet.k(), 9)]
    return hashlib.sha1(json.dumps([box] + [[str(c) for c in r] for r in rows]).encode(
        "utf-8")).hexdigest()[:16]


def contents_stale(project):
    """Does the table of contents list other rows than the sheets now give it (its first
    page's report_sig against them; what else is drawn on its pages doesn't count: an array of
    its texts made there was taken for rows, the battery, seed 91218), or is one of its pages
    laid out apart (_apart)? False when there is none."""
    pages = [s for s in project.sheets if s.report == "contents"]
    return bool(pages) and (pages[0].report_sig != _sig(project, pages[0],
                                                        contents_rows(project)) or
                            _apart(pages))


def stale(project, key):
    """Does report key's sheets list other rows than the drawing gives it now (its first
    page's report_sig against them), or is one of its pages laid out apart (_apart)? False
    when it has none."""
    pages = [s for s in project.sheets if s.report == key]
    return bool(pages) and (pages[0].report_sig != _sig(project, pages[0],
                                                        table(project, key)[1]) or
                            _apart(pages))


def _apart(pages):
    """Is a page of a report laid out other than its first (its size, scale, zones or turn
    changed on it alone)? Its pages are all laid out alike when it is drawn: a list kept up to
    date by itself is drawn again in the edit that made them differ, every page taking the
    changed one's layout (changed_page), not at some later edit of anything it lists (the
    sweep, 0.33, seed 7501: a bill of materials' second page set to 1:60 on its own went back
    to 1:1 when Update numbers retagged parts, and the devices drawn on it fell in other
    zones, so Update numbers run again numbered them in another order)."""
    first = _layout(pages[0])
    return any(_layout(s) != first for s in pages[1:])


def update(ed, project, key, after=None, model=None):
    """A report's sheets drawn again from the drawing (made when it has none, after the sheet
    after or at the end; a table of contents at the front, the owner: "either first or
    second": moved, it stays where it was put): its old report sheets replaced by as many as
    it takes now, every one laid out as its first or, given, as page model of it
    (changed_page). Returns its sheets. A table of contents is drawn again once more when its
    own pages came or went (its rows hold their page numbers)."""
    made, rows = _update(ed, project, key, after, model)
    for _i in range(2):
        # (a table of contents lists its own pages' numbers and titles, and any report the
        # pages of the sheets after it, which its own pages coming in renumber: drawn again
        # when drawing it changed them; the battery, 0.32.3, seed 7101: a bill of materials
        # made before numbered pages listed their old numbers)
        if table(project, key)[1] == rows:
            break
        made, rows = _update(ed, project, key, after)
    return made


def changed_page(project, key, ops):
    """The page of report key, other than its first, whose layout (paper size, scale, zones,
    turn) the edit of ops changed, so that it is laid out apart: the layout to draw every page
    in (the user's change kept and given to the others, not undone, which, through Sheet scale,
    resized texts it had kept the size of; the sweep, 0.33, seed 7501). None when the first
    page's layout changed too, or none did."""
    pages = [s for s in project.sheets if s.report == key]
    if len(pages) < 2 or not _apart(pages):
        return None
    ids = {op[1] for op in ops if op[0] == "meta" and
           any(op[2].get(k) != op[3].get(k) for k in LAYOUT)}
    if pages[0].id in ids:
        return None
    first = _layout(pages[0])
    return next((s for s in pages[1:] if s.id in ids and _layout(s) != first), None)


def _update(ed, project, key, after, model=None):
    title = kinds()[key]
    ed.reports.add(key)
    old = [s for s in project.sheets if s.report == key]
    if old:
        at = project.sheets.index(old[0])
    elif key == "contents":
        at = 0
    elif after is not None and after in project.sheets:
        at = project.sheets.index(after) + 1
    else:
        at = len(project.sheets)
    shape = model if model is not None and model in old else \
        old[0] if old else project.make_sheet(title, "report")
    head, rows = table(project, key)
    # (a table of contents or bill of materials, drawn again by itself at every change, takes
    # away only its table: what was drawn on its page stays; the battery, 0.32.3, seed 8102: a
    # symbol placed on a bill of materials page was erased by the list drawn again for it),
    # the pieces it drew there by their ids (Sheet.report_ids): a copy of one of them pasted
    # on its page is on its layer too, and stays (the long battery, 0.32.3, seed 32305, step
    # 2614: the parts pasted with it drew the list again in the same step); a page drawn
    # before 0.32.3, by its layer
    def own(s):
        if key not in ("contents", "bom"):
            return lambda e: True
        ids = set(s.report_ids)
        return lambda e: e.layer == LAYER and (not ids or e.id in ids)
    got = pages(project, shape, head, rows, columns=key == "contents")
    if LAYER not in project.layers:
        ed.layer(LAYER, None, M.Layer(LAYER).to_dict())
    made = []
    for i, ents in enumerate(got):
        name = title if len(got) == 1 else "%s (%d of %d)" % (title, i + 1, len(got))
        # (every page laid out as the first, the table drawn for it: a page whose scale was
        # changed on its own drew the first page's table eight times too big, the battery's
        # seed 409)
        same = False
        if i < len(old):
            s = old[i]
            lay = _layout(shape)
            rescale = s is not shape and abs(s.scale - shape.scale) > 1e-12
            # (a page of the table of contents or bill of materials, drawn again at every
            # change, whose table comes out as it is already drawn is left as it is: one part
            # added to 2,000 took away and drew again all 63 pages, 13,000 pieces, 0.5 s on
            # main's Linux build of 0.33, where only the last page had changed; the other
            # reports clear their whole page, what else was put there too: the long battery,
            # seed 6881, a pull sheet's page kept something drawn past its border)
            same = key in ("contents", "bom") and not rescale and _drawn_as(s, ents)
            if not same:
                mine = own(s)
                for eid, e in list(s.entities.items()):
                    if mine(e):
                        ed.remove(s, eid)
            if rescale:
                # (the first page too, when another gives the layout: changed_page)
                # (a page whose scale was changed on its own takes the first page's as Sheet
                # scale gives it: what else is drawn there keeps its size on paper, a detail
                # view its scale; the sweep, 0.33, seed 6810: a detail on a bill of
                # materials page read 2:1 while it was drawn 32 times too big)
                ed.sheet_scale(s, shape.scale, shape.scale_name)
            ed.sheet_meta(s, title=name, **lay)
        else:
            s = project.make_sheet(name, "report")
            meta = s.meta_dict()
            meta.update(_layout(shape))
            s.set_meta(meta)
            s.report = key
            ed.add_sheet(s, at + i)
        if not same:
            ed.sheet_meta(s, report_ids=[ed.add(s, e).id for e in ents])
        made.append(s)
    for s in old[len(got):]:
        # (a page the list no longer needs, with something of yours drawn on it, keeps it: the
        # list's pieces are taken away and the page stays as a page of its own, no longer the
        # list's; the sweep, 0.36, seed 9107: devices retagged, the bill of materials a page
        # shorter, and the 51 devices placed on its last page went with it)
        mine = own(s)
        if any(not mine(e) for e in s.entities.values()):
            for eid, e in list(s.entities.items()):
                if mine(e):
                    ed.remove(s, eid)
            ed.sheet_meta(s, report="", report_ids=[], report_sig="")
        else:
            ed.remove_sheet(s)
    if made:
        ed.sheet_meta(made[0], report_sig=_sig(project, made[0], rows))
    return made, rows


def _drawn_as(s, ents):
    """Whether the pieces report page s drew last (Sheet.report_ids, in the order drawn) are
    ents, piece for piece, but for their ids."""
    ids = s.report_ids
    if not ids or len(ids) != len(ents):
        return False
    for i, e in zip(ids, ents):
        o = s.entities.get(i)
        if o is None or type(o) is not type(e):
            return False
        a, b = o.to_dict(), e.to_dict()
        a.pop("id", None)
        b.pop("id", None)
        if a != b:
            return False
    return True


def update_all(ed, project):
    """Every report the project has sheets for, drawn again. Returns how many reports."""
    keys = []
    for s in project.sheets:
        if s.report and s.report not in keys and s.report in kinds():
            keys.append(s.report)
    for key in keys:
        update(ed, project, key)
    return len(keys)
