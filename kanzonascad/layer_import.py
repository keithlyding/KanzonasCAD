"""Import layers: layers (wire layers with their gauge and wire color, say) taken from another
project or a template (Layers: Import...; the owner, Dec 15 2026: the wire layers added in
one project wanted in the next ones, as AutoCAD Electrical's wire type Import).

A layer the project hasn't got is added as the file has it. One it has already takes the
file's color, line type, Print, gauge, wire color, Gauge shown and Named by device when it is
ticked; its On and Locked stay as they are here (they are how this project is being worked
on, not what the layer is). Layer 0 is never imported.

No Qt here (the model's side)."""

import json

from .model import Layer
from . import wirelayers

# what an existing layer keeps of its own when it takes another file's settings
KEPT = ("visible", "locked")


def read(path):
    """{name: layer dict} of a project or template file (.kzcad), in its order, without
    layer 0. Raises OSError or ValueError when it can't be read."""
    with open(path, encoding="utf-8") as f:
        try:
            d = json.load(f)
        except json.JSONDecodeError as ex:
            raise ValueError("not a KanzonasCAD project (%s)" % ex) from ex
    if not isinstance(d, dict) or not isinstance(d.get("layers", []), list):
        raise ValueError("not a KanzonasCAD project")
    out = {}
    for ld in d.get("layers") or []:
        if not isinstance(ld, dict) or not str(ld.get("name") or "").strip():
            continue
        lay = Layer.from_dict(dict(ld, name=str(ld["name"]).strip()))
        if lay.name != "0":
            out[lay.name] = lay.to_dict()
    return out


def is_wire(d):
    """Is this layer (a dict read from a file) one wires go on? (as wirelayers.is_wire_layer)"""
    lay = Layer.from_dict(d)
    return lay.name.upper().startswith("WIRE") or bool(lay.awg or lay.wire_color or lay.wire) \
        or wirelayers.is_preset(lay.name)


def merged(project, name, d):
    """The layer as it is after importing d: the file's, keeping this project's On and Locked
    when it has the layer already."""
    have = project.layers.get(name)
    out = dict(d)
    if have is not None:
        mine = have.to_dict()
        for k in KEPT:
            out[k] = mine[k]
    return Layer.from_dict(out).to_dict()


def status(project, name, d):
    """"new" (not in this project), "same" (nothing would change) or "different"."""
    have = project.layers.get(name)
    if have is None:
        return "new"
    return "same" if merged(project, name, d) == have.to_dict() else "different"


def apply(ed, project, layers, names):
    """The layers named (from read()) put into the project in the edit ed; those the same
    already are left alone. Returns (added, changed): the names of each."""
    added, changed = [], []
    for name in names:
        d = layers.get(name)
        if d is None or name == "0":
            continue
        have = project.layers.get(name)
        after = merged(project, name, d)
        if have is None:
            ed.layer(name, None, after)
            added.append(name)
        elif after != have.to_dict():
            ed.layer(name, have.to_dict(), after)
            changed.append(name)
    return added, changed
