"""The user manual's last chapter, All commands (Kanzonas-Site help/SPEC.md: made from the
menus and the command line when the manual opens, so it never falls behind them): a table for
the command line (Command | Short names | What it does), then one per menu (Command |
Shortcut | What it does). What it does is the command's own tooltip, else its line here;
tests/test_help_window.py fails if a command has neither.

No Qt imports at module level: the window is passed in."""

import html
import re

from . import commands as C

# the command line's commands: what each does (by its name in commands.COMMANDS / OTHER)
CAD = {
    "LINE": "Lines point to point.",
    "PLINE": "A polyline: one object of straight pieces and arcs.",
    "RECTANG": "A rectangle from two corners.",
    "CIRCLE": "A circle by its center and radius (or diameter, 2 or 3 points, or tangents).",
    "ARC": "An arc through three points.",
    "TEXT": "A line of text where you click.",
    "MOVE": "Moves the selected objects from a base point to another.",
    "COPY": "Copies the selected objects from a base point, as many times as you click.",
    "ROTATE": "Turns the selected objects around a point.",
    "SCALE": "Makes the selected objects bigger or smaller around a point.",
    "MIRROR": "Mirrors the selected objects across a line, keeping or erasing the originals.",
    "ERASE": "Erases the selected objects.",
    "TRIM": "Cuts lines and wires back to the edges they cross.",
    "ZOOM": "Zooms to a window, the extents or the sheet.",
    "BLOCK": "Makes a symbol or footprint of the selected objects, with its pins.",
    "WIRE": "Draws a wire, joined to the pins and wires it starts and ends on.",
    "BUS": "Draws several wires side by side (three phases, say) along one path.",
    "EXPLODE": "Turns placed blocks back into plain lines and texts.",
    "JOIN": "Joins lines and polylines that meet end to end into one polyline.",
    "JUMPER": "A jumper across terminal blocks: a hatched bar from the first pole to the last.",
    "GROUP": "Makes the objects selected one group: a click or window on one picks them all.",
    "UNGROUP": "Breaks up the groups of the objects selected.",
    "SIMPLIFY": "Removes detail you don't need from the selected objects: duplicates, small "
                "details, or everything but the outline.",
    "DIMLINEAR": "A horizontal or vertical dimension between two points.",
    "HATCH": "Fills a closed area with a color or a pattern.",
    "MTEXT": "A note of several lines in a box.",
    "USETITLEBLOCK": "Makes the selected drawing the project's title block.",
    "LEADER": "An arrow with a note at its end (a balloon too).",
    "LEADERADD": "Adds another arrow to a leader's note, from each point you click.",
    "LEADERREMOVE": "Takes an added arrow off a leader (its first arrow stays).",
    "DASHBOX": "A dashed outline around devices that go together, with an optional name.",
    "DETAIL": "A detail view: part of a sheet shown larger, here or on another sheet, with "
              "its callout.",
    "DASHPOLY": "A dashed outline of any shape, point by point.",
    "LADDER": "A ladder: two rails and numbered rungs.",
    "ARRAY": "Copies the selected objects in rows and columns, or around a center.",
    "ARRAYEDIT": "Changes an array's rows, columns and spacing later.",
    "OFFSET": "A copy of a line, circle or polyline at a distance beside it.",
    "NUMBER": "Numbers texts or a block attribute in order, from a first number.",
    "DIMALIGNED": "A dimension along a slanted line between two points.",
    "DINRAIL": "A DIN rail on a panel sheet, at its real size.",
    "DUCT": "A wire duct on a panel sheet, at its real size.",
    "SCOOT": "Moves devices with everything attached to them, their wires following.",
    "ADDPIN": "Adds a pin to a block while you edit it.",
    "ADDATTR": "Adds an attribute (a text the copies fill in) to a block while you edit it.",
    "AEALIGN": "Lines the selected devices up with one you pick, their wires following.",
    "DISTRIBUTE": "Spaces the selected objects evenly across or up and down.",
    "DELDOT": "Removes a junction dot, breaking the wires apart there.",
    "ALIGNOBJ": "Lines the selected objects up by their left, right, top, bottom or middle.",
    "TERMNUM": "Numbers terminal footprints on a panel sheet in the order you pick them.",
    "TAGSIDE": "Puts the tags of the selected symbols left, right, above or below them.",
    "TERMJ": "Puts terminals on the junctions of a bus, numbered along it and jumpered.",
    "FAN": "Fans wires in or out of a cable or connector, at 45 degrees or straight.",
    "CABLEMARK": "Marks a cable across the wires it carries: its name and type for the pull list.",
    "LAYOFF": "Hides the layer of the object you click.",
    "LAYISO": "Shows only the layers of the selected objects.",
    "LAYON": "Shows every layer again.",
    "LAYLCK": "Locks the layer of the object you click, so nothing on it can be picked.",
    "LAYULK": "Unlocks every layer.",
    "WIRECROSS": "Places a wire crossing by hand: a gap, a loop or none.",
    "TRIMWIRE": "Trims a piece of wire back to the next junction, pin or crossing.",
    "WIRELABEL": "Places a wire's number label where you click on it.",
    "WIRESIZE": "Shows a wire's gauge as a label where you click on it.",
    "DIMUNITS": "Changes the units the selected dimensions show.",
    "WIRECOLOR": "Shows a wire's color as a label where you click on it.",
    "STRETCH": "Stretches the objects crossing a window, moving the ends inside it.",
    "NUMSOURCE": "Numbers a sheet's wires along the wires from the symbol you click.",
    "SIGARROW": "Source and destination arrows: a wire continued on another sheet or place.",
    "DELWIRE": "Deletes a whole wire, from pin to pin.",
    "WIRECLEAN": "Cleans up wires: joins pieces, removes overlaps and stray short pieces.",
    "DELCOMP": "Deletes a device and joins the wires that were on its pins.",
    "SAVECIRCUIT": "Saves the selected objects as a circuit to insert again.",
    "MAKEUDT": "Makes a UDT (a device group with ratings) of the selected objects.",
    "U": "Undoes the last step.",
    "UNDO": "Undoes the last step.",
    "REDO": "Does again what Undo took back.",
    "QSAVE": "Saves the project.",
    "SAVE": "Saves the project.",
    "OPEN": "Opens a project.",
    "NEW": "Starts a new project.",
    "QUIT": "Closes the program (asks to save first).",
    "EXIT": "Closes the program (asks to save first).",
    "INSERTCIRCUIT": "Inserts a saved circuit.",
    "CIRCUIT": "Inserts a saved circuit.",
    "AECIRCUIT": "Inserts a saved circuit.",
    "INSERTUDT": "Inserts a UDT.",
    "UDT": "Inserts a UDT.",
    "UDTPROPS": "Shows and changes the ratings and choices of a placed UDT.",
    "UPDATEUDT": "Updates placed UDTs to their UDT as it is now.",
    "DETACHUDT": "Makes a placed UDT's members plain devices again.",
}

# the menus' commands whose tooltip only repeats their name: what each does (by action key)
MENU = {
    "new": "Starts a new, empty project.",
    "new_template": "Starts a new project from a template you saved.",
    "open": "Opens a project (or a DXF or DWG drawing).",
    "save": "Saves the project.",
    "save_as": "Saves the project under another name or in another folder.",
    "save_template": "Saves this project's settings, layers and title block as a template.",
    "import_dxf": "Brings a DXF or DWG drawing into the sheet shown.",
    "export_dxf": "Writes the sheet shown to a DXF file.",
    "export_dxf_all": "Writes every sheet to DXF files, one a sheet.",
    "export_dwg": "Writes the sheet shown to a DWG file (AutoCAD 2000 format).",
    "export_dwg_all": "Writes every sheet to DWG files, one a sheet.",
    "export_pdf": "Writes the sheets to a PDF, with links between cross-references.",
    "print": "Prints the sheets.",
    "backups": "Opens the folder where the backups of this project are kept.",
    "close": "Closes this project (asks to save first).",
    "quit": "Closes the program (asks to save first).",
    "undo": "Undoes the last step.",
    "redo": "Does again what Undo took back.",
    "cut": "Puts the selected objects on the clipboard and removes them.",
    "copy_clip": "Puts the selected objects on the clipboard.",
    "paste": "Puts the clipboard's objects where you click.",
    "delete": "Erases the selected objects.",
    "select_all": "Selects everything on the sheet.",
    "options": "The program's settings: files, autosave, backups, the look.",
    "zoom_ext": "Zooms to show everything drawn.",
    "zoom_sheet": "Zooms to show the whole sheet.",
    "zoom_in": "Zooms in.",
    "zoom_out": "Zooms out.",
    "grid": "Shows or hides the grid.",
    "snap": "Turns snapping to the grid on or off.",
    "ortho": "Keeps lines and wires straight across or up and down.",
    "osnap": "Turns object snaps (ends, middles, pins...) on or off.",
    "drafting": "Grid spacing, snaps and polar angles.",
    "command_line": "Shows or hides the command line.",
    "sheets": "Shows or hides the Sheets panel.",
    "collapse": "Folds the ribbon to its tab names, or opens it again.",
    "group_names": "Shows or hides the names under the ribbon's groups.",
    "theme_light": "Light colors.",
    "theme_dark": "Dark colors.",
    "theme_system": "Light or dark as the computer is set.",
    "sheet_add": "Adds a sheet after the one shown.",
    "sheet_dup": "Adds a copy of the sheet shown, its devices tagged anew.",
    "sheet_del": "Deletes the sheet shown.",
    "sheet_up": "Moves the sheet shown one place up in the list.",
    "sheet_down": "Moves the sheet shown one place down in the list.",
    "sheet_props": "The sheet's number, kind, size, title and wire layer.",
    "project_props": "The project's title block fields, numbering, tags and wire layers.",
    "schematic_settings": "The sheet size and zones every schematic sheet starts with, and "
                          "the symbols' colors.",
    "panel_settings": "The footprint and dimension colors, and panel sheets' units.",
    "layers": "Layers: their colors, line types, wire gauges and colors, on and off.",
    "wire_layers": "Adds a set of wire layers by voltage and color (480V BLK, 24VDC BLU...).",
    "insert_symbol": "Places a schematic symbol from the library.",
    "insert_footprint": "Places a panel footprint from the library.",
    "library_panel": "Shows or hides the Library panel.",
    "update_blocks": "Updates the blocks placed in the project to the library's versions.",
    "new_part": "Adds a part (a manufacturer and catalog number) to the library.",
    "library_folder": "Where your library is kept, and a second one shared with others.",
    "library_save2": "New blocks and parts go to the second library, not the first.",
    "new_window": "Shows the sheet in a window of its own (on another screen, say).",
    "move_window": "Moves this project into a window of its own.",
    "close_window": "Closes this window.",
    "manual": "This manual.",
    "check_updates": "Looks for a newer version now.",
    "auto_updates": "Looks for a newer version once a day.",
    "about": "The version, the license and where the source is.",
    "term_fp_num": CAD["TERMNUM"],
    "term_junctions": CAD["TERMJ"],
    "num_source": CAD["NUMSOURCE"],
    "use_tb": CAD["USETITLEBLOCK"],
    "make_block": CAD["BLOCK"],
    "explode": CAD["EXPLODE"],
    "tag_side": CAD["TAGSIDE"],
    "circle": "A circle by its center and radius.",
    "circle_d": "A circle by its center and diameter.",
    "circle_2p": "A circle through two points across from each other.",
    "circle_3p": "A circle through three points.",
    "circle_ttr": "A circle touching two objects, of the radius you type.",
    "copy": CAD["COPY"],
    "rail": CAD["DINRAIL"],
    "jumper": CAD["JUMPER"],
    "cable_mark": CAD["CABLEMARK"],
    "duct": CAD["DUCT"],
    "align_dev": CAD["AEALIGN"],
    "align_obj": CAD["ALIGNOBJ"],
    "trim_wire": CAD["TRIMWIRE"],
    "wire_label": CAD["WIRELABEL"],
    "wire_size": CAD["WIRESIZE"],
    "wire_color": CAD["WIRECOLOR"],
    "del_wire": CAD["DELWIRE"],
    "del_dot": CAD["DELDOT"],
    "clean_wires": CAD["WIRECLEAN"],
    "del_comp": CAD["DELCOMP"],
    "dim_units": CAD["DIMUNITS"],
    "lay_off": CAD["LAYOFF"],
    "lay_iso": CAD["LAYISO"],
    "lay_on": CAD["LAYON"],
    "lay_lock": CAD["LAYLCK"],
    "lay_unlock": CAD["LAYULK"],
    "sig_arrows": CAD["SIGARROW"],
    "wire_cross": CAD["WIRECROSS"],
    "array_edit": CAD["ARRAYEDIT"],
    "dim_linear": CAD["DIMLINEAR"],
    "dim_aligned": CAD["DIMALIGNED"],
    "dash_box": CAD["DASHBOX"],
    "dash_poly": CAD["DASHPOLY"],
    "rect": CAD["RECTANG"],
    "polyline": CAD["PLINE"],
    "mtext": CAD["MTEXT"],
}

_SHORT = re.compile(r"\(([A-Z][A-Z0-9]*)(?:, [A-Z0-9, ]*)?\)$")


def _name(action):
    return action.text().replace("&&", "\0").replace("&", "").replace("\0", "&")


def cad_command(action):
    """The command-line command a menu command runs (its tooltip ends "(LINE, L)"), or None."""
    m = _SHORT.search(action.toolTip())
    return m.group(1) if m and m.group(1) in C.COMMANDS else None


def describe(key, action):
    """What a menu command does: its tooltip when it says more than its name, else its line
    here; "" when neither."""
    tip = re.sub(r"\s*\([^()]*\)$", "", action.toolTip().replace("&", "")).strip()
    name = _name(action).rstrip(".").strip()
    if tip and tip.rstrip(".").lower() != name.lower():
        return tip if tip.endswith((".", "!", "?")) else tip + "."
    if key in MENU:
        return MENU[key]
    cmd = cad_command(action)
    return CAD.get(cmd, "") if cmd else ""


def menu_rows(win):
    """[(menu name, [(command, submenu or "", shortcut, what it does, key)])] in menu order."""
    from PySide6.QtGui import QKeySequence
    keys = {id(a): k for k, a in win.acts.items()}
    out = []

    def walk(menu, sub, rows):
        for a in menu.actions():
            if a.isSeparator():
                continue
            if a.menu() is not None:
                walk(a.menu(), (sub + " > " if sub else "") + _name(a), rows)
                continue
            key = keys.get(id(a), "")
            short = a.shortcut().toString(QKeySequence.NativeText)
            rows.append((_name(a), sub, short, describe(key, a), key))
    for top in win.menuBar().actions():
        if top.menu() is None:
            continue
        rows = []
        walk(top.menu(), "", rows)
        if rows:
            out.append((_name(top), rows))
    return out


def command_line_rows():
    """[(command, short names, what it does)] for the command line, in its own order."""
    rows = [(name.title() if name.isalpha() else name, ", ".join([name] + list(aliases)),
             CAD.get(name, "")) for name, (_cls, aliases) in C.COMMANDS.items()]
    seen = {}
    for name, what in C.OTHER.items():
        seen.setdefault(what, []).append(name)
    for _what, names in seen.items():
        rows.append((names[0].title(), ", ".join(names), CAD.get(names[0], "")))
    return rows


def _table(head, rows):
    cells = "".join("<th align=\"left\">%s</th>" % h for h in head)
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in rows)
    return ('<table width="100%%" border="1" cellspacing="0" cellpadding="4"><tr>%s</tr>%s'
            '</table>' % (cells, body))


def chapter(win):
    """The All commands chapter's HTML (its topics: the command line, then each menu)."""
    e = html.escape
    parts = ['<p>Every command, made from the menus and the command line as they are now. '
             'Type a command\'s name or short name in the command line, or pick it in its '
             'menu.</p>',
             '<h3 id="commands-command-line">Command line</h3>',
             _table(("Command", "Short names", "What it does"),
                    [("<b>%s</b>" % e(n), e(s), e(w)) for n, s, w in command_line_rows()])]
    for menu, rows in menu_rows(win):
        parts.append('<h3 id="commands-%s">%s menu</h3>'
                     % (re.sub(r"[^a-z0-9]+", "-", menu.lower()).strip("-"), e(menu)))
        parts.append(_table(("Command", "Shortcut", "What it does"),
                            [("<b>%s</b>%s" % (e(n), "<br><small>%s</small>" % e(s) if s
                                                else ""), e(k), e(w))
                             for n, s, k, w, _key in rows]))
    return "".join(parts)


# commands that close a window or take something out of the project: run from the command
# line only when typed in full (help/SPEC.md, Safety), and listed only then
DANGEROUS = {"quit", "close", "close_window", "sheet_del", "delete", "cut"}


class Entry:
    """A command the command line's list offers: a CAD command (cad: its name in
    commands.COMMANDS) or a menu command (action)."""

    def __init__(self, name, path="", shortcut="", cad=None, shorts=(), action=None, key=""):
        self.name, self.path, self.shortcut = name, path, shortcut
        self.cad, self.shorts, self.action, self.key = cad, tuple(shorts), action, key

    @property
    def dangerous(self):
        return self.key in DANGEROUS

    def enabled(self):
        return self.action is None or self.action.isEnabled()

    def row(self):
        """What its row in the list shows."""
        if self.cad:
            return "%s   %s   (CAD)" % (self.name, self.shorts[0] if self.shorts else self.cad)
        return "%s   (%s)%s" % (self.name, self.path,
                                "   " + self.shortcut if self.shortcut else "")


def entries(win):
    """[Entry]: the CAD commands first, in their own order, named as their menus name them,
    then every other menu command."""
    from PySide6.QtGui import QKeySequence
    keys = {id(a): k for k, a in win.acts.items()}
    cad_action, menu = {}, []

    def walk(m, path):
        for a in m.actions():
            if a.isSeparator():
                continue
            if a.menu() is not None:
                walk(a.menu(), path + [_name(a)])
                continue
            cmd = cad_command(a)
            if cmd is not None and cmd not in cad_action:
                cad_action[cmd] = a
                continue
            menu.append(Entry(_name(a).rstrip(".").strip(), " > ".join(path),
                              a.shortcut().toString(QKeySequence.NativeText), action=a,
                              key=keys.get(id(a), "")))
    for top in win.menuBar().actions():
        if top.menu() is not None:
            walk(top.menu(), [_name(top)])
    out = []
    for name, (_cls, aliases) in C.COMMANDS.items():
        a = cad_action.get(name)
        out.append(Entry(_name(a).rstrip(".").strip() if a is not None else name.title(),
                         cad=name, shorts=sorted(aliases, key=len) + [name], action=a))
    return out + menu
