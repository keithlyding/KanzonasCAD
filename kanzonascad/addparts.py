"""Add part: parts bought with a device that its symbol doesn't draw (the owner, Dec 15 2026,
from Benji's 4-pole fused disconnect: its 4th pole, handle, shaft, terminal shields, monitor
contact and fuses, "one footprint" with "separate BOM lines"; "It must be intuitive").

- A device keeps its extra parts in ADDPARTS (a list in JSON: quantity, manufacturer, catalog
  number, description, and whether it has a footprint of its own). Each is a line of the bill
  of materials under the device's tag, "for" the device's catalog number, as a contact block
  is (bom.extra_parts).
- An extra part with a footprint of its own (the 4th pole beside the disconnect, a terminal
  shield) is drawn by a footprint showing the device's tag, linked to the device (PARENT) as
  its own footprint is, and marked with the part's catalog number (ADDON). A contact with a
  catalog number of its own (the 4th pole drawn as the disconnect's contact) can have one too.
  So a device has one footprint of its own and one for each such part: none of them is a
  second footprint of the device, and none is counted twice on the bill of materials.

No Qt here (the model's side)."""

import json

from . import tags

KEY = "ADDPARTS"        # on a device: its extra parts
ADDON = "ADDON"         # on a footprint: the extra part (catalog number) it draws
FIELDS = ("qty", "mfr", "cat", "desc", "fp")


def clean(part):
    """An extra part as kept: {"qty": 1 or more, "mfr", "cat", "desc", "fp": bool}, or None
    when it has no catalog number and no description (nothing to buy)."""
    if not isinstance(part, dict):
        return None
    out = {k: str(part.get(k) or "").strip() for k in ("mfr", "cat", "desc")}
    if not out["cat"] and not out["desc"]:
        return None
    try:
        qty = int(str(part.get("qty") or 1).strip())
    except ValueError:
        qty = 1
    out["qty"] = max(1, qty)
    out["fp"] = bool(part.get("fp")) and bool(out["cat"])     # (a footprint goes by its part)
    return {k: out[k] for k in FIELDS}


def read(attrs):
    """A device's extra parts: [part] (clean), in order; [] when it has none or they can't be
    read (written by hand in a DXF, say)."""
    raw = (attrs or {}).get(KEY) or ""
    if not raw.strip():
        return []
    try:
        got = json.loads(raw)
    except ValueError:
        return []
    out = []
    for p in got if isinstance(got, list) else []:
        p = clean(p)
        if p is not None:
            out.append(p)
    return out


def written(attrs, parts):
    """attrs with these extra parts (none: no ADDPARTS)."""
    out = dict(attrs or {})
    parts = [p for p in (clean(x) for x in parts or []) if p is not None]
    if parts:
        out[KEY] = json.dumps(parts, separators=(",", ":"))
    else:
        out.pop(KEY, None)
    return out


def addon_of(e):
    """The extra part (catalog number, upper case) a footprint draws, or ""."""
    return (e.attrs.get(ADDON) or "").strip().upper()


def device_part(dev):
    """A device's own catalog number (upper case): its copy's, else its block's."""
    return ((dev.attrs.get("CAT") or "").strip() or
            (dev.defn.catalog if dev.defn is not None else "")).upper()


def addons(project, index=None):
    """{device id: {catalog number (upper): {"mfr", "cat", "desc", "fp", "from"}}}: what a
    footprint of each device can draw besides the device: its extra parts ("from": "part")
    and its contacts with a catalog number of their own ("contact", not a strip's terminal;
    "fp" False: their footprints are optional)."""
    from . import strips
    devs = index if index is not None else tags.devices(project)
    out = {}
    for dev_id, (_s, dev) in devs.items():
        for p in read(dev.attrs):
            if p["cat"]:
                out.setdefault(dev_id, {}).setdefault(p["cat"].upper(), dict(p, **{"from":
                                                                                    "part"}))
    for s in project.sheets:
        for e in s.inserts():
            if not tags.is_child(e) or strips.is_terminal(e):
                continue
            par = e.attrs.get("PARENT") or ""
            if par not in devs:
                continue
            cat = (e.attrs.get("CAT") or "").strip() or e.defn.catalog
            if not cat or cat.upper() == device_part(devs[par][1]):
                continue
            out.setdefault(par, {}).setdefault(cat.upper(), {
                "mfr": (e.attrs.get("MFR") or "").strip() or e.defn.manufacturer, "cat": cat,
                "desc": (e.attrs.get("DESC") or "").strip() or e.defn.description,
                "qty": 1, "fp": False, "from": "contact"})
    return out


def footprints(project):
    """{(device id, catalog number or ""): [(sheet, footprint)]}: the footprints linked to
    each device, by the extra part they draw ("" the device's own)."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if tags.is_footprint(e) and e.attrs.get("PARENT"):
                out.setdefault((e.attrs["PARENT"], addon_of(e)), []).append((s, e))
    return out


def open_slots(project, index=None, contacts=False):
    """[(sheet, device, part)]: extra parts ticked to have a footprint with none drawn yet,
    in page order. contacts (Insert): a device's contacts of a catalog number of their own
    with no footprint too (theirs is optional: Check project doesn't ask for one)."""
    devs = index if index is not None else tags.devices(project)
    have = footprints(project)
    out = []
    every = addons(project, devs) if contacts else {}
    for dev_id, (s, dev) in devs.items():
        for p in read(dev.attrs):
            if p["fp"] and (dev_id, p["cat"].upper()) not in have:
                out.append((project.sheets.index(s), s, dev, p))
        for c, p in every.get(dev_id, {}).items():
            if p["from"] == "contact" and (dev_id, c) not in have:
                out.append((project.sheets.index(s), s, dev, p))
    out.sort(key=lambda t: t[0])
    return [(s, dev, p) for _i, s, dev, p in out]


def lost(project, index=None):
    """[(sheet, footprint, tag, catalog number)]: footprints marked as an extra part their
    device doesn't have (taken off it, or its catalog number changed)."""
    devs = index if index is not None else tags.devices(project)
    have = addons(project, devs)
    out = []
    for s in project.sheets:
        for e in s.inserts():
            cat = addon_of(e) if tags.is_footprint(e) else ""
            par = e.attrs.get("PARENT") or ""
            if cat and par in devs and cat not in have.get(par, {}):
                out.append((s, e, (e.attrs.get("TAG") or "").strip(), cat))
    return out


def link(attrs, part):
    """A footprint's attributes as the footprint of a device's extra part (attrs already
    linked to the device): marked with it, its manufacturer, catalog number and description
    the part's."""
    out = dict(attrs)
    out[ADDON] = part["cat"].upper()
    for k, f in (("MFR", "mfr"), ("CAT", "cat"), ("DESC", "desc")):
        if part.get(f):
            out[k] = part[f]
        else:
            out.pop(k, None)
    return out


def unlinked(attrs):
    """attrs no longer marked as an extra part's footprint."""
    out = dict(attrs)
    out.pop(ADDON, None)
    return out


def slot_for(project, dev, cat, index=None):
    """The extra part of dev a footprint of catalog number cat is placed as: when the device
    has its own footprint already, one of its parts of that catalog number with none drawn
    (or, with no catalog number given, its only part waiting for one); else None (the
    device's own footprint). With no part ticked Footprint waiting, its only contact of a
    catalog number of its own with no footprint yet."""
    dev_id = dev.attrs.get("DEV") or ""
    have = footprints(project)
    if (dev_id, "") not in have:
        return None
    parts = addons(project, index).get(dev_id, {})
    cat = (cat or "").strip().upper()
    if cat:
        p = parts.get(cat)
        return p if p is not None and (dev_id, cat) not in have else None
    waiting = [p for c, p in parts.items() if p["fp"] and (dev_id, c) not in have]
    if not waiting:
        # (none ticked Footprint: a contact of its own catalog number with none yet, the 4th
        # pole drawn as the disconnect's contact)
        waiting = [p for c, p in parts.items() if p["from"] == "contact" and
                   (dev_id, c) not in have]
    return waiting[0] if len(waiting) == 1 else None
