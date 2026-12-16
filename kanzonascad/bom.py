"""The bill of materials (no Qt): every part the project uses, once, grouped by manufacturer
and catalog number, with how many, their description, tags and sheets.

A part is a device placed on a schematic (a symbol that gets a tag: a coil, a pushbutton) or
a footprint on a panel; a device and its footprint share a tag, so they are one part, their
manufacturer, catalog number and description taken from whichever has them. A contact belongs
to its device; one with a catalog number of its own (a pushbutton's contact block, a
contactor's auxiliary block) is a part too, bought with its device: contact_parts. Only tagged
parts are listed (the owner, Dec 3 2026:
"only shows tagged devices, as opposed to every block"): a block without a tag (an off-sheet
connector, a ground, a footprint placed with none) is not a part; a device still waiting for
its number (CR?) is. DIN rail and wire duct come in as the stock lengths to buy (Panel
materials); jumpers (0.37) by their manufacturer and catalog number, else by their poles and
pitch.
"""

from . import materials, tags
from .model import RATING_FIELDS, attr_display, page_key


def parts(project, unnumbered=True):
    """The parts placed: [{"tag", "mfr", "cat", "desc", "block", "sheets"}], a tagged part once
    (its device and footprint together). unnumbered False: parts without a catalog number
    left out."""
    from . import addparts
    by_tag, loose = {}, []
    extra = addparts.addons(project)
    for s in project.sheets:
        num = project.sheet_number(s)
        # (in the order they were made, by id, not the sheet's: a part erased and put back by
        # Undo comes last there, and the first of a tag gives its description, so the list
        # read otherwise after an Undo than before; the sweep, 0.33, seed 7409)
        for e in sorted(s.inserts(), key=lambda x: x.id):
            if e.defn is None:
                continue
            d = e.defn
            if d.kind == "symbol" and not tags.is_device(e) and not (
                    d.category == "Imported" and e.attrs.get("TAG", "").strip()):
                continue                # (a contact, a connector, a ground: not a part; a
                                        # symbol brought in with a tag, AutoCAD Electrical's
                                        # TAG1, is its parent device: child contacts carry
                                        # TAG2)
            a = e.attrs
            desc = a.get("DESC", "").strip() or d.description
            rating = a.get("RATING", "").strip()
            if rating and rating.upper() not in desc.upper():
                # (a 30A fuse and a 10A one are different parts: without a catalog number they
                # are told apart by it)
                desc = "%s, %s" % (desc, rating) if desc else rating
            for k in RATING_FIELDS:
                # (its horsepower, volts, amps... too: a 5HP motor isn't a 10HP one)
                got = attr_display(k, a.get(k, "").strip())
                if got and got.upper() not in desc.upper():
                    desc = "%s, %s" % (desc, got) if desc else got
            rec = {"tag": a.get("TAG", "").strip(), "mfr": a.get("MFR", "").strip() or
                   d.manufacturer, "cat": a.get("CAT", "").strip() or d.catalog,
                   "desc": desc, "block": d.shown_name, "sheets": {num}}
            if not rec["tag"]:
                continue                # (no tag: not a part, the owner, Dec 3 2026)
            addon = addparts.addon_of(e) if d.kind == "footprint" else ""
            if addon:
                # (an extra part's footprint: the part is on its device's line, extra_parts or
                # contact_parts; one its device doesn't have, a part of its own, Check
                # project naming it)
                if addon not in extra.get(a.get("PARENT") or "", {}):
                    loose.append(rec)
                continue
            term = (a.get("TERM") or "").strip()
            if term and not rec["tag"].endswith("?"):
                # (a strip's terminals share its tag, TB1: each is a part, TB1-1, TB1-2...)
                rec["tag"] = "%s-%s" % (rec["tag"], term)
            if not rec["tag"].endswith("?"):
                got = by_tag.get(rec["tag"])
                if got is None:
                    by_tag[rec["tag"]] = rec
                else:
                    for k in ("mfr", "cat", "desc"):
                        if not got[k] and rec[k]:
                            got[k] = rec[k]
                    if d.kind == "footprint":
                        got["block"] = rec["block"]     # (the panel part's name over the symbol's)
                    got["sheets"] |= rec["sheets"]
            else:
                loose.append(rec)
    out = list(by_tag.values()) + loose
    if not unnumbered:
        out = [r for r in out if r["cat"]]
    return out


def per_part(attrs, cat):
    """How many contacts one part gives, from the part placed (its CONTACTS, "2|100-FA11"),
    while the copy still has that catalog number; else 1."""
    n, _sep, was = (attrs.get("CONTACTS") or "").partition("|")
    if was.strip().upper() != cat.strip().upper() or not n.strip().isdigit():
        return 1
    return max(1, int(n))


def _part_catalogs(project):
    """{TAG: catalog number} of the devices' part lines (parts: a device and its footprint
    together), what their contact blocks and extra parts go on: a device whose catalog number
    is on its panel footprint only goes by it too, as its own line does (the owner's E-stop,
    Dec 16 2026: its contact blocks were "for E-Stop" beside its line 800T)."""
    return {r["tag"].upper(): r["cat"] for r in parts(project, False)
            if r["cat"] and not r["tag"].endswith("?")}


def contact_parts(project):
    """The contacts bought as parts of their own (the owner, Dec 15 2026: "If I have an e-stop
    with multiple contact blocks attached to it, I need to know which ones I need to buy"): a
    contact (not a strip's terminal) with a catalog number, counted by its device and catalog
    number, one part per so many contacts (per_part: an auxiliary block with 1 N.O. and 1
    N.C. is one part for two contacts). [{"tag", "mfr", "cat", "desc", "qty", "for",
    "sheets"}]; "for": the device's catalog number (else its description or block), what the
    part goes on. A contact with no catalog number belongs to its device and isn't listed."""
    from . import strips
    devs = tags.devices(project)
    groups = {}
    cats = None
    for s in project.sheets:
        num = project.sheet_number(s)
        for e in sorted(s.inserts(), key=lambda x: x.id):
            if not tags.is_child(e) or e.defn is None or strips.is_terminal(e):
                continue
            a, d = e.attrs, e.defn
            cat = a.get("CAT", "").strip() or d.catalog
            if not cat:
                continue
            tag = a.get("TAG", "").strip()
            par = devs.get(a.get("PARENT") or "")
            owner = ("dev", a["PARENT"]) if par is not None else ("tag", tag.upper())
            key = (owner, (a.get("MFR", "").strip() or d.manufacturer).upper(), cat.upper())
            g = groups.get(key)
            if g is None:
                on = ""
                if par is not None:
                    pa = par[1].attrs
                    if cats is None:
                        cats = _part_catalogs(project)
                    on = cats.get(pa.get("TAG", "").strip().upper()) or \
                        pa.get("CAT", "").strip() or par[1].defn.catalog or \
                        pa.get("DESC", "").strip() or par[1].defn.description or \
                        par[1].defn.shown_name
                    tag = pa.get("TAG", "").strip() or tag
                g = groups[key] = {"tag": tag, "mfr": a.get("MFR", "").strip() or
                                   d.manufacturer, "cat": cat, "desc": a.get("DESC", "").strip()
                                   or d.description, "n": 0, "per": 1, "for": on,
                                   "sheets": set()}
            g["n"] += 1
            g["per"] = max(g["per"], per_part(a, cat))
            g["sheets"].add(num)
    out = []
    for g in groups.values():
        g["qty"] = -(-g.pop("n") // g.pop("per"))
        out.append(g)
    return out


def extra_parts(project):
    """The parts added to devices (Add part: addparts.py, the owner, Dec 15 2026: a
    disconnect's 4th pole, handle, shaft, shields and fuses, "separate BOM lines"), as
    contact_parts gives them: [{"tag", "mfr", "cat", "desc", "qty", "for", "sheets"}], "for"
    the device's catalog number (else its description or block)."""
    from . import addparts
    out = []
    cats = None
    for s in project.sheets:
        num = project.sheet_number(s)
        for e in sorted(s.inserts(), key=lambda x: x.id):
            if e.defn is None or not tags.is_device(e):
                continue
            parts = addparts.read(e.attrs)
            if not parts:
                continue
            a, d = e.attrs, e.defn
            if cats is None:
                cats = _part_catalogs(project)
            on = cats.get(a.get("TAG", "").strip().upper()) or \
                a.get("CAT", "").strip() or d.catalog or a.get("DESC", "").strip() or \
                d.description or d.shown_name
            for p in parts:
                out.append({"tag": a.get("TAG", "").strip(), "mfr": p["mfr"], "cat": p["cat"],
                            "desc": p["desc"], "qty": p["qty"], "for": on, "sheets": {num}})
    return out


def rows(project, unnumbered=True):
    """The lines of the bill of materials: [{"item", "qty", "mfr", "cat", "desc", "tags",
    "sheets", "kind"}], parts grouped by manufacturer and catalog number (those without one by
    their block and description), then jumpers, cables marked on the wires (CABLEMARK), DIN
    rail and wire duct; numbered from 1."""
    groups = {}
    for r in parts(project, unnumbered):
        key = (r["mfr"].upper(), r["cat"].upper()) if r["cat"] else \
            (r["mfr"].upper(), "", r["block"], r["desc"])
        g = groups.setdefault(key, {"qty": 0, "mfr": r["mfr"], "cat": r["cat"],
                                    "desc": r["desc"] or ("" if r["cat"] else r["block"]),
                                    "tags": [], "sheets": set(), "kind": "part"})
        g["qty"] += 1
        if r["tag"]:
            g["tags"].append(r["tag"])
        if not g["desc"] and r["desc"]:
            g["desc"] = r["desc"]
        g["sheets"] |= r["sheets"]
    for r in contact_parts(project) + extra_parts(project):
        # (with the parts of the same catalog number: its devices' tags, once per part, and
        # what it goes on, "for 800FM-MT44"; the owner, Dec 15 2026: grouped, and "you would
        # buy them both together")
        key = (r["mfr"].upper(), r["cat"].upper())
        g = groups.setdefault(key, {"qty": 0, "mfr": r["mfr"], "cat": r["cat"],
                                    "desc": r["desc"], "tags": [], "sheets": set(),
                                    "kind": "part"})
        g["qty"] += r["qty"]
        if r["tag"] and not r["tag"].endswith("?"):
            g["tags"] += [r["tag"]] * r["qty"]
        if not g["desc"] and r["desc"]:
            g["desc"] = r["desc"]
        if r["for"]:
            g.setdefault("for", [])
            if r["for"] not in g["for"]:
                g["for"].append(r["for"])
        g["sheets"] |= r["sheets"]
    for g in groups.values():
        if g.get("for"):
            g["desc"] = "%s (for %s)" % (g["desc"], ", ".join(sorted(g["for"], key=_natural))) \
                if g["desc"] else "For %s" % ", ".join(sorted(g["for"], key=_natural))
    lines = sorted(groups.values(), key=lambda g: (not g["cat"], g["mfr"].upper(),
                                                   g["cat"].upper(), g["desc"].upper()))
    lines += jumper_rows(project)
    lines += cable_rows(project)
    for m in materials.rows(project):
        lines.append({"qty": m["sticks"], "mfr": m["mfr"], "cat": m["cat"],
                      "desc": "%s, %s (%s stock lengths of %s)" % (
                          m["item"], m["size"], m["sticks"], materials.fmt_inches(m["stock"])),
                      "tags": [], "sheets": set(m["sheets"]), "kind": "stock"})
    for i, g in enumerate(lines, 1):
        g["item"] = i
        g["tags"] = sorted(g["tags"], key=_natural)
        g["sheets"] = sorted(g["sheets"], key=page_key)     # (Roman pages first)
    return lines


def jumper_rows(project):
    """The jumpers placed, a line per part: by manufacturer and catalog number, those without
    one by their poles and pitch (a 3-pole one isn't a 4-pole one)."""
    from .model import Jumper, fmt_inches
    groups = {}
    for s in project.sheets:
        num = project.sheet_number(s)
        for e in sorted(s.entities.values(), key=lambda x: x.id):
            if not isinstance(e, Jumper):
                continue
            mfr, cat = e.attrs.get("MFR", "").strip(), e.attrs.get("CAT", "").strip()
            plain = "Jumper, %d poles, %s pitch" % (e.poles(), fmt_inches(e.pitch))
            key = (mfr.upper(), cat.upper()) if cat else (mfr.upper(), "", plain)
            g = groups.setdefault(key, {"qty": 0, "mfr": mfr, "cat": cat,
                                        "desc": e.attrs.get("DESC", "").strip() or plain,
                                        "tags": [], "sheets": set(), "kind": "jumper"})
            g["qty"] += 1
            g["sheets"].add(num)
    return [groups[k] for k in sorted(groups, key=lambda k: (not k[1], k))]


def cable_rows(project):
    """The cables marked on the wires (CABLEMARK), a line per cable type: how many cables, their
    names as its tags (their lengths aren't drawn: the pull list is where they're cut)."""
    from . import cablemarks
    groups = {}
    for name, c in cablemarks.cables(project).items():
        kind = c["type"] or "(no type)"
        g = groups.setdefault(kind.upper(), {"qty": 0, "mfr": "", "cat": "",
                                             "desc": "Cable, " + kind, "tags": [],
                                             "sheets": set(), "kind": "cable"})
        g["qty"] += 1
        g["tags"].append(name)
        g["sheets"] |= {project.sheet_number(s) for s, _m in c["marks"]}
    return [groups[k] for k in sorted(groups)]


def _natural(t):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", t)]


HEAD = ["Item", "Qty", "Manufacturer", "Catalog number", "Description", "Tags", "Sheets"]


def table(project, unnumbered=True):
    """(headers, rows of text cells), for the dialog and CSV."""
    body = []
    for g in rows(project, unnumbered):
        body.append([str(g["item"]), str(g["qty"]), g["mfr"], g["cat"] or "(none)"
                     if g["kind"] in ("part", "jumper") else g["cat"], g["desc"], ", ".join(g["tags"]),
                     ", ".join(g["sheets"])])
    return HEAD, body


def write_csv(project, path, unnumbered=True):
    """The bill of materials as CSV, or Excel when the name ends .xlsx."""
    from . import reports
    head, body = table(project, unnumbered)
    return reports.write_csv(path, head, body, "Bill of materials")
