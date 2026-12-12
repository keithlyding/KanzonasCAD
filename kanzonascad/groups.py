"""Groups (GROUP and UNGROUP, 0.37; the owner, Dec 11 2026: "the ability to group objects";
asked: as AutoCAD's GROUP): objects of a sheet kept apart but picked together. Each object
holds the name of its group (Entity.group); a click, window or lasso that takes one takes its
whole group, so it moves, copies, turns and erases with the others; each can still be changed
(its properties, its grips). A copy of a group is a group of its own (regroup). No Qt."""


def members(sheet):
    """{group: set(ids)} of the sheet's groups, kept until the sheet changes."""
    got = getattr(sheet, "_groups", None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    out = {}
    for e in sheet.entities.values():
        if e.group:
            out.setdefault(e.group, set()).add(e.id)
    sheet._groups = (sheet.version, out)
    return out


def expand(sheet, ids):
    """ids with every other object of their groups."""
    ids = set(ids)
    groups = members(sheet)
    if not groups:
        return ids
    ents = sheet.entities
    for g in {ents[i].group for i in ids if i in ents and ents[i].group}:
        ids |= groups.get(g, set())
    return ids


def new_name(sheet):
    """A name for a new group on sheet, none of its groups' (from the sheet's own ids, so the
    same steps give the same names everywhere)."""
    have = members(sheet)
    while True:
        name = "G%d" % sheet.new_id()
        if name not in have:
            return name


def regroup(sheet, ents):
    """New copies ents (not on the sheet yet), made together, put in groups of their own: the
    copies of one group a new group, not the group they were copied from."""
    names = {}
    for e in ents:
        if e.group:
            if e.group not in names:
                names[e.group] = new_name(sheet)
            e.group = names[e.group]
    return ents


def group(ed, sheet, ids):
    """The objects ids put in one new group (out of any they were in), in the edit ed. The
    group's name."""
    name = new_name(sheet)
    for i in sorted(ids):
        e = sheet.entities.get(i)
        if e is not None:
            ed.group_set(sheet, e, name)
    return name


def ungroup(ed, sheet, ids):
    """The groups of the objects ids taken apart (every object of them in no group now), in
    the edit ed. How many groups."""
    names = {sheet.entities[i].group for i in ids if i in sheet.entities and
             sheet.entities[i].group}
    if not names:
        return 0
    for i in sorted(expand(sheet, ids)):
        e = sheet.entities[i]
        if e.group in names:
            ed.group_set(sheet, e, None)
    return len(names)
