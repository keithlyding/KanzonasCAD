"""Library folders watched for changes made elsewhere (the owner, Dec 21 2026, for a team
sharing a library through OneDrive or SharePoint: someone else's block or part synced in
while KanzonasCAD is open).

The folders are watched with QFileSystemWatcher, and checked again when KanzonasCAD comes back
to the front (a network share doesn't always report its changes). A change is worked out by
comparing each library file's time and size with the last look, leaving out what this program
wrote itself (library.own_writes), so its own saves aren't reported back to it.
"""

import os

from PySide6.QtCore import QFileSystemWatcher, QObject, Qt, QTimer, Signal

from . import library as L
from .circuits import FOLDER as CIRCUITS, SUFFIX as CIRCUIT_SUFFIX
from .udts import FOLDER as UDTS, SUFFIX as UDT_SUFFIX

# the library files a change in counts: blocks, parts, circuits, UDTs
_SUFFIXES = (L.SUFFIX, ".json", CIRCUIT_SUFFIX, UDT_SUFFIX)


def file_key(path):
    """A file's path as the watcher compares it (whole, in one letter case on Windows)."""
    return os.path.normcase(os.path.abspath(path))


def library_dirs(lib):
    """The folders a library's files are kept in, of both libraries: each library's own
    folder (its legacy parts.json), its symbols, footprints, parts, circuits and UDTs."""
    out = []
    for one in (lib, lib.second):
        if one is None:
            continue
        out.append(one.folder)
        out += [one._dir(kind) for kind in L.FOLDERS]
        out += [one._parts_dir(), os.path.join(one.folder, CIRCUITS),
                os.path.join(one.folder, UDTS)]
    return out


def snapshot(dirs):
    """{file: (mtime_ns, size)} of every library file in dirs (a folder that isn't there has
    none)."""
    out = {}
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue                    # (not made yet, or the share is away: no files)
        for fn in names:
            if not fn.lower().endswith(_SUFFIXES):
                continue
            path = os.path.join(d, fn)
            stamp = L.file_stamp(path)
            if stamp is not None:
                out[file_key(path)] = stamp
    return out


def changed_files(before, after):
    """The files that differ between two snapshots (added, removed or rewritten), leaving out
    the ones this program left as they are now."""
    out = set()
    for path in set(before) | set(after):
        now = after.get(path)
        if before.get(path) == now:
            continue
        if path in L.own_writes and L.own_writes[path] == now:
            continue
        out.add(path)
    return out


class LibraryWatcher(QObject):
    """Watches a Library's folders; changed(files) is emitted, a moment after the last change
    (a sync app writes many files one after another), with the set of files changed
    elsewhere. Changing which folders the library uses gives a fresh look, not a change."""

    changed = Signal(object)

    def __init__(self, library, parent=None):
        super().__init__(parent)
        self.library = library
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._soon)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(800)
        self.timer.timeout.connect(self.check)
        self.dirs = library_dirs(library)
        self.files = snapshot(self.dirs)
        self._watch()

    def _watch(self):
        want = [d for d in self.dirs if os.path.isdir(d)]
        have = self.watcher.directories()
        gone = [d for d in have if d not in want]
        if gone:
            self.watcher.removePaths(gone)
        new = [d for d in want if d not in have]
        if new:
            self.watcher.addPaths(new)

    def app_state(self, state):
        """KanzonasCAD came back to the front: look again (a network share doesn't always say
        what changed)."""
        if state == Qt.ApplicationActive:
            self._soon()

    def _soon(self, _path=None):
        self.timer.start()

    def check(self):
        """Look again now: changed(files) when files changed elsewhere since the last look.
        Returns those files."""
        dirs = library_dirs(self.library)
        files = snapshot(dirs)
        if [file_key(d) for d in dirs] != [file_key(d) for d in self.dirs]:
            # (another library folder picked: nothing in it is news)
            self.dirs, self.files = dirs, files
            self._watch()
            return set()
        got = changed_files(self.files, files)
        self.files = files
        self._watch()                   # (a folder made since: watched from now on)
        if got:
            self.changed.emit(got)
        return got
