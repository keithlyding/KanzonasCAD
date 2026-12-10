"""KanzonasCAD's side of the help window (Help > User manual, F1).

help_window.py is the Kanzonas help window, copied in unchanged from Kanzonas-Site (help/) by
tools/update_help.py; never edit it here. What is KanzonasCAD's own comes from here: the
manual (manual.py), the All commands chapter made from the menus and the command line
(command_help.py), the icons, dark mode and the setting the text size is kept in.
"""
from . import help_window

ICONS = {"back": "arrow-left", "forward": "arrow-right", "contents": "format-list-numbered"}


def manual_dialog(win=None, parent=None):
    """The help window with KanzonasCAD's manual. win: the main window (its menus make the
    All commands chapter), or None; parent: the window it belongs to (None: a window of its
    own, kept open beside the drawing)."""
    from . import manual, paths, theme
    extra = []
    if win is not None:
        from . import command_help
        extra.append(("commands", "All commands", command_help.chapter(win)))
    return help_window.ManualDialog(
        manual.html(), parent, title="KanzonasCAD user manual", extra=extra,
        icons=lambda name: theme.icon_named(ICONS[name]), dark=theme.is_dark,
        settings=paths.settings())


def open_at(dlg, anchor):
    """Show the chapter or topic whose id is anchor (a "?" button's), else the topic named
    it; False when there is none."""
    for i, ch in enumerate(dlg.chapters):
        if ch.id == anchor or any(t == anchor for t, _n in ch.topics):
            dlg.go(i, None if ch.id == anchor else anchor)
            return True
    return dlg.show_topic(anchor)
