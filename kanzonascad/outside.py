"""Source and destination arrows to or from outside the project (the owner, Dec 8 2026: "a
way to also display source/destination info if something comes or goes outside of these
drawings ... Ethernet from a different cabinet or power coming in from plant power").

An arrow's "Comes from / Goes to" (its attribute EXT, set in the Properties panel) names where
the wire goes beyond these drawings: "PLANT POWER MDP-1 CKT 12". The arrow shows it where its
other half's place would be (xrefs), Check project doesn't ask for its other half (checks),
and the wire lists name it as a landing: "to CABINET B" for a source arrow (the wire leaves
through it), "from PLANT POWER" for a destination (strips, reports, pull.landing_name)."""

from . import wirenums

KEY = "EXT"


def ext(ins):
    """What a source or destination arrow says is outside ("" for none, or not an arrow)."""
    if getattr(ins, "block", None) not in wirenums.ARROWS:
        return ""
    return (ins.attrs.get(KEY) or "").strip()


def landing(ins):
    """The arrow as a landing: "to CABINET B" (a source), "from PLANT POWER" (a
    destination)."""
    return ("to %s" if ins.block == wirenums.ARROWS[0] else "from %s") % ext(ins)
