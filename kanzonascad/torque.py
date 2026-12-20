"""Torque specs (0.40; the owner, Dec 18 2026, from Benji's request: the tightening torque of a
part's terminals, kept with the part in the library as the master and overridable on each
device, shown in N·m and lb-in at once, whichever was typed, and listed on a report sheet).

- A part keeps its torque specs as a list of rows: the terminals they are for (all of them
  when blank, or "L1-L3, T1-T3", "Ground"), the torque as one value or a range, the unit it
  was typed in, and a note (a wire size or a ferrule the value is for: a spec that changes
  with the wire is a row for each). Placing or assigning the part copies them onto the device
  (TORQUE, JSON, as its extra parts are copied: Part.attrs); changing them on the device
  changes that device only (an override), and "Use the part's" in its attributes window puts
  the part's back.
- A value is kept in the unit it was typed in and shown in both: typed in lb-in, 7 lb-in stays
  7 lb-in however often it is shown and saved (converted back and forth it would drift).
- The torque report (report_sheets "torque", Reports > Torque specifications...): a line per
  spec row of each part, its devices' tags together (TB1-1 to TB1-12), from the devices as they
  are.

No Qt here (the model's side)."""

import json
import re

KEY = "TORQUE"          # on a device or a footprint: its torque specs (JSON)
NM_PER_LBIN = 0.112984829       # 1 lbf·in in N·m (NIST SP 811, Appendix B)
UNITS = ("Nm", "lbin")
NM, LBIN = "N\u00b7m", "lb-in"  # (as the columns and the report show the units)
FIELDS = ("pins", "min", "max", "unit", "note")


def _num(x):
    """A positive number from a value or its text ("0,5" too), or None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    else:
        t = str(x).strip().replace(",", ".")
        if not t:
            return None
        try:
            v = float(t)
        except ValueError:
            return None
    return v if v > 0 and v < 1e6 else None     # (nan fails both: not a torque)


def parse(text):
    """(min, max) from what is typed in a torque cell: "0.5", "0.5-0.6", "0.5 to 0.6",
    "4.4–5.3"; max None for one value; None when it isn't a torque. A range typed backwards
    is put in order."""
    t = (text or "").strip()
    if not t or t[0] in "-\u2013\u2014":
        return None                     # (nothing, or a negative: not a torque)
    bits = [b for b in re.split(r"\s*(?:-|\u2013|\u2014|\bto\b|\.\.)\s*", t, flags=re.I)
            if b != ""]
    if len(bits) == 1:
        v = _num(bits[0])
        return (v, None) if v is not None else None
    if len(bits) == 2:
        a, b = _num(bits[0]), _num(bits[1])
        if a is None or b is None:
            return None
        a, b = min(a, b), max(a, b)
        return (a, None) if a == b else (a, b)
    return None


def convert(v, unit, to):
    """v (in unit) in the unit to."""
    if v is None or unit == to:
        return v
    return v * NM_PER_LBIN if unit == "lbin" else v / NM_PER_LBIN


def _fmt(v, places):
    """v to that many decimal places, without trailing zeros (0.50 is 0.5, 7.0 is 7)."""
    out = ("%.*f" % (places, v)).rstrip("0").rstrip(".")
    return out if out not in ("", "-0") else "0"


PLACES = {"Nm": 2, "lbin": 1}       # (as torque specs print them: 0.56 N·m, 5 lb-in)


def shown(row, unit):
    """A row's torque as text in a unit: "0.5", "0.5-0.6", "" with none. In its own unit, to
    the places it was typed with (up to 3), else rounded to the unit's usual places."""
    lo, hi = row.get("min"), row.get("max")
    if lo is None:
        return ""
    own = row.get("unit") == unit
    places = 3 if own else PLACES[unit]

    def f(v):
        return _fmt(convert(v, row.get("unit"), unit), places)
    return f(lo) if hi is None else "%s-%s" % (f(lo), f(hi))


def clean(row):
    """A torque row as kept: {"pins", "min", "max" (or None), "unit" ("Nm" or "lbin"),
    "note"}, or None when it has no torque."""
    if not isinstance(row, dict):
        return None
    lo, hi = _num(row.get("min")), _num(row.get("max"))
    if lo is None:
        return None
    if hi is not None:
        lo, hi = min(lo, hi), max(lo, hi)
        if lo == hi:
            hi = None
    unit = row.get("unit") if row.get("unit") in UNITS else "Nm"
    return {"pins": str(row.get("pins") or "").strip(), "min": lo, "max": hi, "unit": unit,
            "note": str(row.get("note") or "").strip()}


def row_from(pins, nm_text, lbin_text, note, prefer="Nm"):
    """A row from a table's cells: the torque from the cell typed in (prefer: the one edited
    last, when both are filled in), or None when neither is a torque."""
    order = ("Nm", "lbin") if prefer == "Nm" else ("lbin", "Nm")
    cells = {"Nm": nm_text, "lbin": lbin_text}
    for unit in order:
        got = parse(cells[unit])
        if got is not None:
            return clean({"pins": pins, "min": got[0], "max": got[1], "unit": unit,
                          "note": note})
    return None


def read(attrs):
    """A device's (or a part's, {KEY: part.torque}) torque rows, in order; [] with none or
    when they can't be read (typed by hand in a DXF)."""
    raw = (attrs or {}).get(KEY) or ""
    if not raw.strip():
        return []
    try:
        got = json.loads(raw)
    except ValueError:
        return []
    out = []
    for r in got if isinstance(got, list) else []:
        r = clean(r)
        if r is not None:
            out.append(r)
    return out


def text(rows):
    """Rows as kept in an attribute (JSON), "" with none."""
    rows = [r for r in (clean(x) for x in rows or []) if r is not None]
    return json.dumps(rows, separators=(",", ":")) if rows else ""


def written(attrs, rows):
    """attrs with these torque rows (none: no TORQUE)."""
    out = dict(attrs or {})
    got = text(rows)
    if got:
        out[KEY] = got
    else:
        out.pop(KEY, None)
    return out


def same(a, b):
    """Do two lists of rows give the same specs (as kept)?"""
    return text(a) == text(b)


def _natural(t):
    return [int(x) if x.isdigit() else x.upper() for x in re.split(r"(\d+)", t)]


def tag_runs(tags):
    """Tags put together where they run on: TB1-1, TB1-2, TB1-3 as "TB1-1 to TB1-3"; the
    others as they are, in order, by commas."""
    out = []
    seq = sorted(set(t for t in tags if t), key=_natural)
    run = []

    def close():
        if len(run) > 2:
            out.append("%s to %s" % (run[0][2], run[-1][2]))
        else:
            out.extend(r[2] for r in run)
        run.clear()
    for t in seq:
        m = re.match(r"^(.*?)(\d+)$", t)
        if m is None or m.group(2) != str(int(m.group(2))):
            # (no number at its end, or one with a leading zero, M01: as it is)
            close()
            out.append(t)
            continue
        cur = (m.group(1), int(m.group(2)), t)
        if run and run[-1][0] == cur[0] and run[-1][1] + 1 == cur[1]:
            run.append(cur)
        else:
            close()
            run.append(cur)
    close()
    return ", ".join(out)


HEAD = ["Tags", "Manufacturer", "Catalog number", "Terminals", "Torque (%s)" % NM,
        "Torque (%s)" % LBIN, "Note"]


def specs(project):
    """[(tag, mfr, cat, rows)]: each tagged part placed with torque specs, once (its device
    and footprint together, as the bill of materials counts them; the device's specs over its
    footprint's when they differ), a strip's terminals each by its number (TB1-4)."""
    from . import strips, tags
    by_tag = {}
    for s in project.sheets:
        for e in sorted(s.inserts(), key=lambda x: x.id):
            d = e.defn
            if d is None:
                continue
            a = e.attrs
            rows = read(a)
            if not rows:
                continue
            if d.kind == "symbol" and not (tags.is_device(e) or strips.is_terminal(e)):
                continue                # (a contact, a connector: its device's specs)
            if d.kind == "footprint" and a.get("ADDON"):
                continue                # (an extra part's footprint: its device's specs)
            tag = (a.get("TAG") or "").strip()
            if not tag or tag.endswith("?"):
                continue
            term = (a.get("TERM") or "").strip()
            if term:
                tag = "%s-%s" % (tag, term)
            rec = (tag, (a.get("MFR") or "").strip() or d.manufacturer,
                   (a.get("CAT") or "").strip() or d.catalog, rows)
            got = by_tag.get(tag)
            if got is None or d.kind == "symbol" and got[1] == "footprint":
                by_tag[tag] = (rec, d.kind)
    return [by_tag[t][0] for t in sorted(by_tag, key=_natural)]


def rows(project):
    """The report's lines: each part with its specs, its devices with the same specs together
    (TB1-1 to TB1-12), a line per spec row, the part's tags, maker and catalog number on its
    first."""
    groups = {}
    for tag, mfr, cat, rs in specs(project):
        key = (mfr.upper(), cat.upper(), text(rs))
        g = groups.setdefault(key, {"tags": [], "mfr": mfr, "cat": cat, "rows": rs})
        g["tags"].append(tag)
    out = []
    for g in sorted(groups.values(), key=lambda g: _natural(min(g["tags"], key=_natural))):
        for i, r in enumerate(g["rows"]):
            first = i == 0
            out.append([tag_runs(g["tags"]) if first else "", g["mfr"] if first else "",
                        g["cat"] if first else "", r["pins"] or "All",
                        shown(r, "Nm"), shown(r, "lbin"), r["note"]])
    return out


def table(project):
    """(header, rows) for a report sheet, the window and CSV or Excel."""
    return HEAD, rows(project)
