"""Wire list and terminal strip list (no Qt): the project's wires by number with what each
lands on, and its terminal strips terminal by terminal with the wires on each side. Worked
out from the drawing each time (wire numbers, pins, terminals), never kept as text.

A landing is a pin a wire ends on: a terminal by its strip and number (TB1-12), anything else
by its tag and pin (CR1:A1); off-sheet connectors carry a wire on and are not landings
(pull.landing_name, pull._sheet_landings)."""

import csv

from . import pull
from . import wirenums

WIRE_HEAD = ["Wire", "Size and color", "Lands on", "Sheets"]
TERM_HEAD = ["Strip", "Terminal", "Wires (left)", "Wires (right)", "Where"]
COUNT_HEAD = ["Wire", "Taps", "Terminals", "Jumpers", "Sheets", "Holes", "Wires on it"]


def _where(project, sheet, ins):
    """Page and zone of a placed symbol (6-B3), or the page alone."""
    return project.zone_text(sheet, ins.pos[0], ins.pos[1]) or project.sheet_number(sheet)


def wire_rows(project):
    """[[wire number, size and color, landings, sheets]] for every numbered wire, in number
    order; landings each with where it is: "CR1:A1 (6-B3)"."""
    if not wirenums.enabled(project):
        return []
    gs, info, _dist, _taps, _conns = wirenums._assemble(project)
    out = []
    for g, nodes in gs.items():
        nums = info[g][2]
        num = nums[0] if nums else ""
        if not num:
            continue
        lands, sheets, sizes = [], [], []
        for s, ws in nodes:
            page = project.sheet_number(s)
            if page not in sheets:
                sheets.append(page)
            table = pull._sheet_landings(s)
            roots = wirenums._sheet_groups(s)
            for r in sorted({roots[w.id] for w in ws}):
                for ins, pin in list(table.get(r, ())) + _outside_on(s, roots).get(r, []):
                    name = "%s (%s)" % (pull.landing_name(ins, pin), _where(project, s, ins))
                    if name not in lands:
                        lands.append(name)
            for w in ws:
                lay = project.layers.get(w.layer)
                label = (str(w.awg) + " AWG").strip() if w.awg else (
                    lay.wire_label() if lay is not None else "")
                if label and label not in sizes:
                    sizes.append(label)
        out.append([num, ", ".join(sizes), ", ".join(sorted(lands, key=pull._natural)),
                    ", ".join(sheets)])
    out.sort(key=lambda r: pull._natural(r[0]))
    return out


def _outside_on(sheet, roots):
    """{sheet-local wire group root: [(arrow, pin)]} of the arrows to or from outside the
    project on a sheet (outside.py), kept until the sheet changes."""
    from . import outside
    got = getattr(sheet, "_outside_lands", None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    out = {}
    for ins in sheet.inserts():
        if outside.ext(ins):
            for pin, rs in wirenums._pin_groups(sheet, ins, roots).items():
                for r in rs:
                    out.setdefault(r, []).append((ins, pin))
    sheet._outside_lands = (sheet.version, out)
    return out


def _numbers_at(sheet, ins, roots, num_of):
    """{pin: [wire numbers]} of the wires ending on each pin of a placed symbol: each wire's
    own number (a tap's, 10004-1, not the first of the wires it is joined to: the owner, Dec 2
    2026, "Show the wire on each pin"), its group's for one with none."""
    out = {}
    for name, q in ins.pin_points():
        for o in sheet.query_point(q, wirenums.TOL):
            if getattr(o, "kind", "") == "wire" and o.id in roots and o.touches(q, wirenums.TOL):
                n = o.num or num_of.get(roots[o.id], "") or "?"
                got = out.setdefault(name, [])
                if n not in got:
                    got.append(n)
    return out


def terminal_poles(ins):
    """[(left pin name or None, right pin name or None)] of a terminal, a pole each, as its
    block is drawn: a two-pin terminal one pole; a terminal block of several poles ("Terminal
    3 phase w PE": the owner, Dec 2 2026, "List each pole as its own terminal row") its pins
    paired by how they line up: in two columns, the pins of a row, else in two rows, those of a
    column; the poles in the block's own pin order (1-2, 3-4, 5-6, PE: the owner's TB201, its
    1 at the bottom of the block, turned on the sheet). A pin alone on its row is on the side
    it is nearer."""
    d = ins.defn
    pins = [(p["name"], p["pos"]) for p in (d.pins or ())] if d is not None else []
    if not pins:
        return []
    if len(pins) <= 2:
        names = [n for n, _q in sorted(pins, key=lambda t: (t[1][0], -t[1][1]))]
        return [(names[0], names[-1] if len(names) > 1 else None)]
    xs = {round(q[0], 4) for _n, q in pins}
    ys = {round(q[1], 4) for _n, q in pins}
    across = len(xs) <= len(ys)          # (two columns: a pole is a row)
    a, b = (0, 1) if across else (1, 0)
    mid = (min(q[a] for _n, q in pins) + max(q[a] for _n, q in pins)) / 2.0
    rows = {}
    for i, (n, q) in enumerate(pins):
        rows.setdefault(round(q[b], 4), []).append((q[a], i, n))
    out = []
    for k in sorted(rows, key=lambda k: min(i for _x, i, _n in rows[k])):
        got = [(x, n) for x, _i, n in sorted(rows[k])]
        if len(got) == 1:
            out.append((got[0][1], None) if got[0][0] <= mid else (None, got[0][1]))
        else:
            out.append((got[0][1], got[-1][1]))
    return out


def pole_numbers(ins):
    """The terminal numbers of a terminal's poles, in terminal_poles' order (the owner, Dec 2
    2026: a terminal block of several poles, TB201, and its four footprints numbered 1 to 4):
    typed in its TERMS attribute ("5,6,7,8", one for each pole), else counting on from its
    Terminal number (TERM 5: 5, 6, 7, 8), else 1, 2, 3... A one-pole terminal: its TERM."""
    n = len(terminal_poles(ins))
    term = (ins.attrs.get("TERM") or "").strip()
    if n <= 1:
        return [term]
    typed = [t.strip() for t in (ins.attrs.get("TERMS") or "").split(",")]
    if len(typed) == n and all(typed):
        return typed
    first = int(term) if term.isdigit() else 1
    return [str(first + i) for i in range(n)]


def parse_pole_numbers(ins, text):
    """TERMS from what was typed ("5, 6, 7, 8"): one number for each pole, all different;
    ValueError, saying what's wrong, otherwise."""
    n = len(terminal_poles(ins))
    got = [t.strip() for t in str(text or "").replace(";", ",").split(",")]
    if len(got) != n or not all(got):
        raise ValueError("this terminal block has %d terminals: type %d numbers, e.g. %s"
                         % (n, n, ", ".join(str(i + 1) for i in range(n))))
    if len({g.upper() for g in got}) != n:
        raise ValueError("each terminal of the block needs a number of its own")
    return ",".join(got)


def terminal_rows(project):
    """[[strip, terminal, wires on its left pin, wires on its right pin, where]] for every
    terminal (a row per pole of a terminal block of several: the pole's number, pole_numbers,
    and its pins, 1 (L1-T1)), by strip then terminal number; a terminal with no number yet as
    "?". A
    terminal on a junction: the run's wires on its left pin, the branch's on its right (as
    strips.junction_sides)."""
    from . import strips
    out = []
    for s in project.sheets:
        roots = wirenums._sheet_groups(s)
        num_of = {}
        for w in s.wires():
            r = roots.get(w.id)
            if r is not None and w.num and r not in num_of:
                num_of[r] = w.num
        for ins in s.inserts():
            if not pull.is_terminal(ins):
                continue
            poles = terminal_poles(ins)
            if not poles:
                continue
            at = _numbers_at(s, ins, roots, num_of)
            on = strips.junction_sides(s, ins) if len(poles) == 1 else None
            if on is not None:
                at = {n: list(dict.fromkeys(w.num or num_of.get(roots.get(w.id), "") or "?"
                                            for w in ws)) for n, ws in on}
            tag = (ins.attrs.get("TAG", "") or "").strip() or pull.no_strip(ins)
            nums = pole_numbers(ins)
            for i, (left, right) in enumerate(poles):
                term = nums[i] or "?"
                what = term if len(poles) == 1 else "%s (%s-%s)" % (
                    term, left or "", right or "")
                out.append(((pull._natural(tag), pull._natural(term), i),
                            [tag, what, ", ".join(at.get(left, [])) if left else "",
                             ", ".join(at.get(right, [])) if right else "",
                             _where(project, s, ins)]))
    out.sort(key=lambda t: t[0])
    return [r for _k, r in out]


def terminal_count_rows(project):
    """[[wire number, its taps' numbers, terminals, jumpers, sheets]] for every wire number
    tapped (tap_numbers "suffix" or "own": a tap is a group of its own), and the totals
    (terminals, jumpers). The owner, 0.22.2: "When I'm tapping off a wire with -1, -2, -3,
    etc, is there anything that is totalizing so I know how many terminal blocks I need?",
    and the rule "one wire per terminal side": a wire number and each of its taps (a tap off a
    tap too) a terminal of its own, the terminals bridged by one jumper fewer than them (6001
    tapped three times: 4 terminals, 3 jumpers). An upper bound: multi-level terminals, or two
    wires on a side, need fewer."""
    if not wirenums.enabled(project) or wirenums.tap_mode(project) == "same":
        return [], (0, 0)
    gs, info, dist, taps, _conns = wirenums._assemble(project)
    # (each tap in the family of the wire the numbering numbers it from: wirenums.tap_outputs,
    # loops broken as it breaks them; a distribution block's outlet, 1006A, is never a tap, the
    # battery, seed 12; a tap with two wires to choose from was put in the other's row, the
    # long battery, seed 4773)
    # (wires leaving a terminal aren't taps; a tap with a terminal on its junction is)
    # (a tap the numbering numbers from elsewhere, as a wire leaving a terminal, is no tap of
    # this one: two terminals' outputs shorted at a junction, 304-1 out of one terminal drawn
    # onto 303-1 out of another, was listed as 303-1's tap; the battery, seed 36997. One that
    # is both and numbered as the tap, 112-1a, stays: seed 3610003)
    numbered = wirenums.tap_outputs(dist, list(taps), info)
    taps = [t[:3] for t in taps if len(t) == 3 or t[3] == "junction"]
    parent = {o: how[0] for o, how in wirenums.tap_outputs(dist, taps, info).items()
              if len(how) == 3 and numbered.get(o, how)[0] == how[0]}

    def base(g):
        seen = set()
        while g in parent and g not in seen:
            seen.add(g)
            g = parent[g]
        return g
    fam = {}
    for g in gs:
        b = base(g)
        if b != g:
            fam.setdefault(b, []).append(g)
    placed = _placed_on_junctions(project, gs, base)
    from . import holes
    from . import model as M
    tb = M.project_block(project, "Terminal", "symbol")
    default_holes = holes.per_terminal(tb)
    rows = []
    t_all = j_all = 0
    for b, tapped in fam.items():
        def num(g):
            nums = info[g][2] if g in info else []
            return nums[0] if nums else "?"
        names = sorted({num(g) for g in tapped}, key=pull._natural)
        sheets = []
        for g in [b] + tapped:
            for s, _ws in gs.get(g, ()):
                page = project.sheet_number(s)
                if page not in sheets:
                    sheets.append(page)
        # (the wires: the source and a drop for each of the strips' terminals drawn on its
        # junctions, when there are any (the owner, Dec 1 2026: not every tap is a terminal),
        # else for each tap; in terminals of so many holes, bridged by one jumper fewer: the
        # owner, 0.32, "However many holes are available is how many connections can be made
        # total", the source in the first)
        drops, h = placed.get(b, (0, None))
        h = h or default_holes
        wires = 1 + (drops or len(tapped))
        terms = max(1, -(-wires // h))
        rows.append([num(b), ", ".join(names), str(terms), str(terms - 1),
                     ", ".join(sorted(sheets, key=pull._natural)), str(h), str(wires)])
        t_all += terms
        j_all += terms - 1
    rows.sort(key=lambda r: pull._natural(r[0]))
    return rows, (t_all, j_all)


def _placed_on_junctions(project, gs, base):
    """{family's base group: (how many strips' terminals sit on junctions of its wires, the
    holes of the first's block)} (wires.on_junction, by the run they sit on)."""
    from . import wires, holes
    group_of = {}
    for g, places in gs.items():
        for s, ws in places:
            for w in ws:
                group_of[(s.id, w.id)] = g
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if wires.terminal_middle(e) is None:
                continue
            j = wires.on_junction(s, e)
            if j is None:
                continue
            run, _branch = wires.run_and_branch(s, j)
            g = next((group_of[(s.id, w.id)] for w in run if (s.id, w.id) in group_of), None)
            if g is not None:
                n, h = out.get(base(g), (0, None))
                out[base(g)] = (n + 1, h or holes.per_terminal(e.defn))
    return out


XLSX = "Excel workbook (*.xlsx)"
SAVE_TYPES = "CSV (*.csv);;" + XLSX         # (a report's Save box: CSV or Excel)


def write_csv(path, head, rows, title="Report"):
    """A report to a file: an Excel workbook when the name ends .xlsx (the roadmap's item 8:
    its header bold and kept in sight, columns wide enough, whole numbers as numbers), else CSV.
    The number of rows written."""
    if path.lower().endswith(".xlsx"):
        return write_xlsx(path, head, rows, title)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    return len(rows)


def _cell(v):
    t = str(v)
    if t.isdigit() and (len(t) == 1 or not t.startswith("0")) and len(t) < 15:
        return int(t)                   # (a count; a wire number "0012" stays as written)
    return t


def write_xlsx(path, head, rows, title="Report"):
    """A report as an Excel workbook of one sheet (openpyxl, imported only here)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "".join(ch for ch in title if ch not in '[]:*?/\\')[:31] or "Report"
    ws.append([str(h) for h in head])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append([_cell(v) for v in r])
    ws.freeze_panes = "A2"
    for i, h in enumerate(head):
        width = max([len(str(h))] + [len(str(r[i])) for r in rows if i < len(r)])
        ws.column_dimensions[ws.cell(row=1, column=i + 1).column_letter].width = \
            min(60, width + 2)
    wb.save(path)
    return len(rows)
