"""The command line along the bottom of the window, as in AutoCAD: a few lines of history,
the current prompt with its options as buttons, and the input box. Type a command name or
alias (L, PL, C, M, CO, RO, TR...) and press Enter or Space; Enter on an empty line repeats
the last command. While a command runs it takes points (3,4  @1,0  @2<45), numbers and the
option letters shown in brackets."""

import re
import unicodedata

from PySide6.QtCore import Qt, Signal, QEvent, QPoint
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QListWidget, QListWidgetItem)

from . import commands as C

HISTORY_LINES = 3
LIST_ROWS = 10                  # rows the list of commands shows at once (more: it scrolls)
LIST_FROM = 2                   # letters or digits typed before it shows


def fold(text):
    """text for matching: lower case, accents and "..." left out."""
    text = unicodedata.normalize("NFD", str(text).replace("\u00a0", " "))
    return "".join(c for c in text if not unicodedata.combining(c)).lower().replace("...", "")


def _words(text):
    return [w for w in re.split(r"[^0-9a-z]+", fold(text)) if w]


def word_match(name, typed):
    """0 when the name starts with typed, 1 when a later word does (each word typed starting
    a word of the name, in order: "drawing rect"), None when neither."""
    t = fold(typed).strip()
    if not t:
        return None
    if fold(name).startswith(t):
        return 0
    want, have = _words(t), _words(name)
    i = 0
    for w in want:
        while i < len(have) and not have[i].startswith(w):
            i += 1
        if i == len(have):
            return None
        i += 1
    return 1


class CommandLine(QWidget):
    otherCommand = Signal(str)          # undo, redo, save... (commands.OTHER)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = None
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 2)
        v.setSpacing(2)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setFocusPolicy(Qt.NoFocus)
        self.history.setMaximumBlockCount(500)
        mono = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        self.history.setFont(mono)
        line_h = self.history.fontMetrics().lineSpacing()
        self.history.setFixedHeight(line_h * HISTORY_LINES + 8)
        v.addWidget(self.history)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.label = QLabel()
        self.label.setTextFormat(Qt.RichText)
        row.addWidget(self.label)
        self.options = QHBoxLayout()
        self.options.setSpacing(2)
        row.addLayout(self.options)
        self.edit = QLineEdit()
        self.edit.setAcceptDrops(False)     # (a file dropped here goes to the window: opened)
        self.edit.setFont(mono)
        self.edit.setPlaceholderText("Type a command (L, PL, REC, C, A, T, M, CO, RO, SC, MI, "
                                     "E, TR, Z) and press Enter")
        self.edit.installEventFilter(self)
        row.addWidget(self.edit, 1)
        v.addLayout(row)
        self._buttons = []
        self._typing = False
        self.show_prompt("", [], False)
        # the list of commands shown while a name is typed (help/SPEC.md in Kanzonas-Site,
        # the owner, Dec 10 2026: from 2 letters, as KanzonasPDF's CAD command line does);
        # commands: () -> [command_help.Entry], set by the window
        self.commands = None
        self.recent = []                # names run from here, the newest first
        self._list = None
        self._shown = []                # the entries in the list, in its order
        self._arrowed = False           # Up or Down pressed since the text last changed
        self.edit.textEdited.connect(self._typed)

    def attach(self, view):
        """Follow a drawing view (the current tab's)."""
        if self.view is not None:
            self.view.enter_typed = None
            for sig, slot in ((self.view.promptChanged, self.show_prompt),
                              (self.view.messaged, self.add_history)):
                try:
                    sig.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
        self.view = view
        if view is not None:
            view.promptChanged.connect(self.show_prompt)
            view.messaged.connect(self.add_history)
            view.enter_typed = self.enter_typed
            self.show_prompt(*view._prompt)

    # ---- showing ---------------------------------------------------------------------------
    def add_history(self, text):
        self.history.appendPlainText(text)
        self.history.verticalScrollBar().setValue(self.history.verticalScrollBar().maximum())

    def show_prompt(self, text, options, typing):
        for b in self._buttons:
            b.hide()
            self.options.removeWidget(b)
            b.deleteLater()
        self._buttons = []
        self._typing = bool(typing)
        if not text:
            self.label.setText("<b>Command:</b>")
            return
        opts = "".join(" [%s]" % "/".join(lbl for lbl, _k in options)) if options else ""
        self.label.setText("<b>%s</b>%s:" % (text, opts))
        for label, key in options:
            b = QPushButton(label)
            b.setFocusPolicy(Qt.NoFocus)
            b.setFlat(True)
            b.setStyleSheet("QPushButton { color: #2f7bff; padding: 0 4px; }")
            b.clicked.connect(lambda _c=False, k=key: self._submit(k))
            self.options.addWidget(b)
            self._buttons.append(b)

    # ---- typing ----------------------------------------------------------------------------
    def take_key(self, event):
        """A key typed over the drawing: start typing here."""
        self.edit.setFocus()
        self.edit.insert(event.text())

    def enter_typed(self):
        """What is typed and not entered yet, entered (a click in the drawing, View's
        _click_enters_typed); False when nothing is typed."""
        text = self.edit.text()
        if not text.strip():
            return False
        self._submit(text)
        return True

    def eventFilter(self, obj, e):
        if obj is self.edit and e.type() == QEvent.FocusOut:
            self.hide_list()
        if obj is self.edit and e.type() == QEvent.KeyPress:
            k = e.key()
            if k in (Qt.Key_Up, Qt.Key_Down) and self.list_shown():
                n = self._list.count()
                row = self._list.currentRow() + (1 if k == Qt.Key_Down else -1)
                self._list.setCurrentRow(max(0, min(n - 1, row)))
                self._arrowed = True
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter) or (k == Qt.Key_Space and not self._typing):
                # (Enter runs the row highlighted, the first one too: the owner, Dec 11 2026,
                # "whichever option in the drop down that is highlighted needs to be able to
                # press enter to select it"; a name typed exactly is that first row. Space,
                # which can be typed in a name, only after Up or Down)
                enter = k in (Qt.Key_Return, Qt.Key_Enter)
                if (enter or self._arrowed) and self.list_shown() and \
                        self._list.currentRow() >= 0:
                    self.run_entry(self._shown[self._list.currentRow()])
                    return True
                self._submit(self.edit.text())
                return True
            if k == Qt.Key_Escape:
                # (what was typed first; with nothing typed, the command or the selection)
                if self.edit.text():
                    self.edit.clear()
                    self.hide_list()
                    return True
                if self.view is not None:
                    self.view.cancel()
                    self.view.setFocus()
                return True
        return super().eventFilter(obj, e)

    # ---- the list of commands --------------------------------------------------------------
    def list_shown(self):
        return self._list is not None and self._list.isVisible()

    def hide_list(self):
        if self._list is not None:
            self._list.hide()
        self._shown = []

    def matches(self, text):
        """[Entry] the list shows for text: one typed as its short name or whole name first,
        then the CAD commands (their name or a short name starting with it), then the others, a name starting with it before a later word,
        each the most recently used first, then A to Z; none that can't be used now. A
        command that closes a window or takes something out only when typed in full."""
        if self.commands is None or sum(c.isalnum() for c in text) < LIST_FROM:
            return []
        t = fold(text).strip()
        cad, first, later = [], [], []
        for en in self.commands():
            if not en.enabled():
                continue
            if en.dangerous and fold(en.name).strip() != t:
                continue
            if en.cad:
                if word_match(en.name, t) is not None or \
                        any(fold(s).startswith(t) for s in en.shorts):
                    cad.append(en)
                continue
            how = word_match(en.name, t)
            if how is not None:
                (first if how == 0 else later).append(en)

        def order(en):
            r = self.recent.index(en.name) if en.name in self.recent else len(self.recent)
            return (r, fold(en.name))

        def exact(en):
            # (typed as its short name or its whole name: first, the row Enter runs, so EX is
            # Extend and ZOOM is Zoom whatever comes before them)
            return fold(en.name).strip().rstrip(".").strip() == t or \
                any(fold(x).strip() == t for x in en.shorts)
        every = cad + sorted(first, key=order) + sorted(later, key=order)
        seen, out = set(), []
        for en in [en for en in every if exact(en)] + [en for en in every if not exact(en)]:
            if en.name.lower() not in seen:         # (the everyday one of two of a name)
                seen.add(en.name.lower())
                out.append(en)
        return out

    def _typed(self, text):
        self._arrowed = False
        v = self.view
        if v is None or v.cmd is not None:
            self.hide_list()
            return
        self._shown = self.matches(text)
        if not self._shown:
            self.hide_list()
            return
        top = self.window()
        if self._list is None or self._list.parent() is not top:
            self._list = QListWidget(top)
            self._list.setObjectName("command_list")
            self._list.setFocusPolicy(Qt.NoFocus)
            self._list.setFont(self.edit.font())
            self._list.itemClicked.connect(
                lambda it: self.run_entry(self._shown[self._list.row(it)]))
        lst = self._list
        lst.clear()
        for en in self._shown:
            QListWidgetItem(en.row(), lst)
        lst.setCurrentRow(0)
        rows = min(LIST_ROWS, len(self._shown))
        h = lst.sizeHintForRow(0) * rows + 2 * lst.frameWidth() + 2
        w = max(360, min(560, self.edit.width()))
        at = self.edit.mapTo(top, QPoint(0, 0)) if top is not self else QPoint(0, 0)
        lst.setGeometry(at.x(), max(0, at.y() - h), w, h)
        lst.show()
        lst.raise_()

    def run_entry(self, en):
        """Run a command picked in the list (a click, or Enter on the row highlighted)."""
        self.hide_list()
        self.edit.clear()
        v = self.view
        if v is None:
            return
        self._ran(en)
        self.add_history("Command: %s" % en.name)
        if en.cad:
            v.run_name(en.cad)
        elif en.action is not None:
            en.action.trigger()
        if self.view is not None:
            self.view.setFocus()

    def _ran(self, en):
        if en.name in self.recent:
            self.recent.remove(en.name)
        self.recent.insert(0, en.name)

    def _sure(self, text):
        """The one command Enter runs for text typed (help/SPEC.md): its whole name ("..."
        left out), or the start of one command's name or of a word in it with 3 letters or
        more typed; (entry, why not) otherwise."""
        if self.commands is None:
            return None, None
        t = fold(text).strip()
        every = self.commands()
        whole = [en for en in every if fold(en.name).strip() == t]
        if whole:
            en = whole[0]
            return (en, None) if en.enabled() else (None, "cant")
        if sum(c.isalpha() for c in t) < 3:
            return None, None
        hits = [en for en in every if not en.dangerous and word_match(en.name, t) is not None]
        names = {en.name.lower() for en in hits}
        if len(names) > 1:
            return None, "several"
        if hits:
            return (hits[0], None) if hits[0].enabled() else (None, "cant")
        return None, None

    def _submit(self, text):
        self.hide_list()
        self.edit.clear()
        v = self.view
        if v is None:
            return
        if v.cmd is not None:
            shown = text if text else "<Enter>"
            self.add_history("  " + shown)
            if not v.input_text(text):
                self.add_history("Invalid input: %s" % text)
            if v.cmd is not None and self._typing:
                self.edit.setFocus()        # (TEXT: the next line is typed here too)
            else:
                v.setFocus()
            return
        t = text.strip()
        if not t:
            v.enter()
            v.setFocus()
            return
        self.add_history("Command: %s" % t.upper())
        if v.run_name(t):
            v.setFocus()
            return
        other = C.OTHER.get(t.upper())
        if other:
            self.otherCommand.emit(other)
            v.setFocus()
            return
        en, why = self._sure(t)
        if en is not None:
            self._ran(en)
            if en.cad:
                v.run_name(en.cad)
            elif en.action is not None:
                en.action.trigger()
            if self.view is not None:
                self.view.setFocus()
            return
        # (nothing run: the text stays, selected, to type over)
        self.edit.setText(t)
        self.edit.selectAll()
        self.edit.setFocus()
        if why == "several":
            self.add_history("%s could be several commands: type more of the name, or pick "
                             "one in the list with Up and Down and press Enter." % t)
        elif why == "cant":
            self.add_history("%s can't be used now." % t)
        else:
            self.add_history('Unknown command "%s". Press F1 for the list of commands.'
                             % t.upper())
