"""Library folders watched for changes made elsewhere (the owner, Dec 21 2026, for a team
sharing a library through OneDrive or SharePoint: someone else's block or part synced in
while KanzonasCAD is open).

The folders are watched with QFileSystemWatcher, and checked again when KanzonasCAD comes back
to the front (a network share doesn't always report its changes). A change is worked out by
comparing each library file's time and size with the last look, leaving out what this program
wrote itself (library.own_writes), so its own saves aren't reported back to it.

Every window's watcher shares one QFileSystemWatcher (`shared`): each holds one of the
system's inotify instances on Linux, 128 a user to start, and past them Qt watches nothing and
says nothing (nightly #311: a test process that had opened many windows, beside three others,
saw no change).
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


_shared = None
_wanted = {}                            # {folder: how many watchers want it}


def shared():
    """The one QFileSystemWatcher of the program, made at first use."""
    global _shared
    if _shared is None:
        _shared = QFileSystemWatcher()
    return _shared


def _want(dirs, more):
    """Count dirs wanted (more True) or let go (False) by a watcher; the shared watcher
    watches a folder while any watcher wants it."""
    w = shared()
    add, drop = [], []
    for d in dirs:
        n = _wanted.get(d, 0) + (1 if more else -1)
        if n > 0:
            _wanted[d] = n
            if n == 1 and more:
                add.append(d)
        else:
            _wanted.pop(d, None)
            drop.append(d)
    if add:
        w.addPaths(add)
    if drop:
        w.removePaths([d for d in drop if d in w.directories()])


class LibraryWatcher(QObject):
    """Watches a Library's folders; changed(files) is emitted, a moment after the last change
    (a sync app writes many files one after another), with the set of files changed
    elsewhere. Changing which folders the library uses gives a fresh look, not a change."""

    changed = Signal(object)

    def __init__(self, library, parent=None):
        super().__init__(parent)
        self.library = library
        self.watcher = shared()
        self.watcher.directoryChanged.connect(self._folder_changed)
        self._mine = []
        self.stopped = False
        # (a watcher deleted with its window lets its folders go; a function, not a method:
        # the watcher is gone by then)
        mine = self._mine
        self.destroyed.connect(lambda *_a: _want(list(mine), False))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(800)
        self.timer.timeout.connect(self.check)
        self.dirs = library_dirs(library)
        self.files = snapshot(self.dirs)
        self._watch()

    def stop(self):
        """Its window closed: look no more and let its folders go (a closed window stays in
        memory until Python collects it, and every one still looking took its turn at each
        change: nightly #311's test process had 121, and the open window's look came after
        5 s)."""
        self.stopped = True
        self.timer.stop()
        _want(list(self._mine), False)
        self._mine[:] = []

    def _watch(self):
        if self.stopped:
            return
        want = [d for d in self.dirs if os.path.isdir(d)]
        gone = [d for d in self._mine if d not in want]
        new = [d for d in want if d not in self._mine]
        if gone:
            _want(gone, False)
        if new:
            _want(new, True)
        self._mine[:] = want

    def _folder_changed(self, path):
        # (the shared watcher tells every window: this one looks only for its own folders)
        if path in self._mine:
            self._soon()

    def app_state(self, state):
        """KanzonasCAD came back to the front: look again (a network share doesn't always say
        what changed)."""
        if state == Qt.ApplicationActive:
            self._soon()

    def _soon(self, _path=None):
        if not self.stopped:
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
