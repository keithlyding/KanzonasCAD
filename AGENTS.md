# KanzonasCAD: rules for every change (all AI agents and people)

This file is read by every coding agent working on this repo (Claude, ChatGPT/Codex, Grok...)
and by people. `CLAUDE.md` just points here. Read all of it before editing.

A free electrical CAD program in Python (PySide6 + ezdxf) for Windows and Linux, with an
AutoCAD-like way of working (command line, object snaps, grips, window selection) and a short
list of commands. US practice: JIC/NFPA symbols (or IEC 60617 ones, a project's choice: its
Symbol standard), US device tags (CR1, M1), grid-style
cross-references (6-D1), wire numbers that start with the page number (6001). Drawings are in
inches on ANSI sheets. It shares its look (menus, ribbon, theme, icons) with KanzonasPDF.

`.github/workflows/build.yml` builds, as KanzonasPDF's does: on Windows (job `build`, the
check the rule protecting `main` requires) the app folder, its zip, the setup, the portable zip
and the PortableApps.com layout; on Linux (job `linux`, packaging/linux/) the app folder as a
tar.gz and an AppImage made from it; each runs the unit tests and its own `--selftest` (the
Windows build also inside the installed, portable and PortableApps.com copies, the Linux build
inside the AppImage). On `main`, job `publish` then makes a GitHub release `v<version>` with
the downloads, their `SHA256SUMS.txt` and that version's RELEASE_NOTES.md section, once per version and only when both
builds are green (full releases, not pre-releases: the owner's choice). A merge that doesn't
change `__version__` publishes nothing. The app's update box (`updates.py`) shows those notes
and installs the release.

**The owner's standard (Nov 2026):** "in order for this app to be truly useful, it must be
capable, fast, and bug-free". A feature isn't done until it is all three: it does the whole
job, stays within the speed budgets below, and the battery and tests find nothing wrong with
it. When they pull against each other, say so and ask; don't trade one away quietly.

## Branches and merging (several agents work here at once)
- Start every task from the latest `main`, on a new branch of your own named
  `<agent>/<task>` (for example `chatgpt/wire-numbers`, `grok/symbol-library`).
  One branch per task.
- Never push to `main`, and never to another agent's branch.
- Merge only through a pull request to `main`, and only once both builds on your branch are
  green. Never skip, disable or weaken a test to get green.
- **Take the version number at merge time, not at the start.** Just before merging, merge
  the latest `main` into your branch, then set `__version__` to the next number after the one
  on `main` and add your CHANGELOG row above the newest one.
- **Version numbers:** 0.x until the owner calls it ready for real work. Bump the middle
  number (0.2, 0.3) for a significant new capability (a new kind of work: wires, symbols,
  wire numbers, cross-references, reports...); everything else bumps the last number
  (0.2 -> 0.2.1). Plain numbers only (0.2, not 0.20).
- Every push to any branch (but a `sweep/` one) runs both builds, as in KanzonasPDF (no separate pull-request
  run). Push when a piece of work is done, not after every small edit; then open its pull
  request and merge once the branch's builds are green: build and publish in one go (the
  owner's choice). Never hold builds back with GitHub's skip-ci marker: a branch whose newest
  commit carries it has no run, and its pull request can't merge.

## Every user-facing change must update, in the same commit:
1. **The user manual** `kanzonascad/manual.py` (Help > User manual, F1). Describe new or
   changed commands, menu items, shortcuts and behavior, and correct anything the change made
   untrue (including the keyboard shortcut table). Name menu commands exactly as the menu
   shows them: the self-test check "user manual covers every command" fails the build when a
   menu command is missing, but it cannot catch wording that has become wrong.
   **Help changes are checked first** (the owner, Dec 10 2026): every change to the help (the
   manual's text, the help window, its All commands chapter, and the command line's list of
   commands) is sent to the Kanzonas-Site session before it merges, with a picture when it
   shows, and merges only once that session says it follows the Kanzonas-Site repository's
   `help/` folder, the single source of truth for help as `brand/` is for logos (its
   `help/SPEC.md`, and its shared help window, copied into every app unchanged). Where that
   would change, the session asks the owner and passes the answer back. The contents stay
   this repository's; the check is that they follow it. When the template changes (a new
   shared help window), nothing is done here right away (the owner, Dec 10 2026): the newest
   one is copied in the next time this repository changes its own help, or when the owner
   asks; the version notes Kanzonas-Site sends are for the record only.
2. **The version**: `__version__` in `kanzonascad/__init__.py` (see above).
3. **CHANGELOG.md**: a row for the new version.
4. **RELEASE_NOTES.md**: a few plain-language lines under `## <version>` (New / Fixed). The
   build fails without them.

## Before pushing
- `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -p "test_*.py" -t .` must pass
  (`-t .` loads `tests/__init__.py`, which tears Qt down in order at exit).
  `QT_QPA_PLATFORM=offscreen python tools/run_tests.py` runs the same tests in parallel
  processes, as both builds do (the owner, Nov 2026: one after another they took 55 of the
  Windows build's 62 minutes); it fails if fewer tests ran than discover finds, and stops a
  group of files still running after 40 minutes (`--limit`), naming the test it was in; the
  workflows give the test and battery steps a `timeout-minutes` too. Each process gets
  its own settings file (`KANZONASCAD_SETTINGS`, set in `tests/__init__.py`), library and
  recovery folder: a test must not rely on another file's tests having run first.
- `QT_QPA_PLATFORM=offscreen python -m kanzonascad --selftest selftest.log` must exit 0.
- New dependencies: add the minimum to `requirements.txt` and the exact version and license
  to `constraints.txt`. Keep the license of every dependency compatible with KanzonasCAD's
  (LICENSE): a permissive license such as MIT, BSD or Apache, or the LGPL for a library used
  as it is; no GPL or AGPL libraries (KanzonasCAD does not use PyMuPDF).

## The battery
`tests/battery.py` is the exhaustive battery (with `tests/battery_checks.py`):
- **Random editing:** thousands of steps with the model checked after each: the wire groups,
  dots and crossings kept up to date against a fresh count; the spatial index against every
  entity for boxes of any size; save/open round trips; undo all the way back and redo all the
  way forward. It draws on sheets of every size, turn and scale (up to 1:100), on several
  sheets, away from the origin (within about 10,000 inches) and big, and drives the mouse (windows, crossings, lassos, drags, panning, the
  wheel).
- **What each command must do,** worked out from every object and not from the code being
  tested: what a window or lasso selects, where a snap lands, that after Fit the drawing fits
  and the next bigger scale doesn't, that zooming out shows the whole sheet.
- **Other sections:** every menu command in three states; file round trips; Fit on 300 random
  drawings; a drawing as AutoCAD Electrical writes it (made by the battery: the owner's drawings
  never go in the repository); the recent files list under Windows' path rules; speed at
  scale; speed on an imported drawing; pictures.
- **Drawing slop** (almost right, not exactly): after every step, no wire end within 0.01" of
  another wire or a pin without joining it; objects moved away and back, or turned 90 degrees
  four times, end exactly where they were; a snap lands exactly on a real point.

The run reports how many times each check ran to the end: a check that always skips proves
nothing.

**How much runs (the owner's rule, Nov 2026):**
- Every build runs the short battery (the Linux job, 1,000 steps, the run number as its seed),
  except a build on main whose files are exactly a pull request's head that passed its build
  (the owner, Nov 2026: "Don't re-run the tests on main for code the PR build already
  passed"). There `tools/already_tested.py` skips the unit tests and both batteries; the apps
  are still built and self-tested (installed, portable, PortableApps.com, AppImage) and only
  then published. If main moved after the branch merged it in, the files differ and
  everything runs. So merge the latest main into a branch before merging it, as above.
  A short run is also part of the unit tests (`tests/test_battery_quick.py`).
- A release that bumps the middle number (0.16, 0.17: a version of two parts) also runs the
  long battery: job `battery-long`, 3,000 steps on each of three seeds. Publishing waits for it.
  Merge such a release only when `battery-long` is green too.
- By hand: `QT_QPA_PLATFORM=offscreen python tests/battery.py OUT_DIR --ops 3000 --seed N`.
- Before pushing a release that bumps the middle number (and each fix pushed to it), run 10 to
  12 seeds of the long battery in parallel, seeds not run before (the owner's rule,
  Nov 2026: the build picks new seeds each run, and four local seeds left one new edge case
  for nearly every run on GitHub to find, an hour a round). Fix what they find first. The
  quick way: the **Battery sweep** workflow (`.github/workflows/battery-sweep.yml`), twelve
  seeds side by side on GitHub's machines in about half an hour: push the branch's head to a
  branch named `sweep/<anything>` (or, once the workflow is on main, Actions > Battery sweep >
  Run workflow). A `sweep/` branch doesn't run the builds (the owner's choice:
  its commit is built on its own branch). Locally, a four-core machine takes two hours or more for ten.
- **The ultra battery** (the owner, Dec 17 2026: "Only runs manually when I request it"): the
  **Ultra battery** workflow (`.github/workflows/ultra-battery.yml`), twice the sweep: 24 seeds
  of 6,000 steps side by side, seeds no other run uses. Never start it unless the owner asks
  for it: Actions > Ultra battery > Run workflow, on the branch to test. Fix what it finds as
  any battery failure.
- Its drawings stay realistic (the owner's choice, Nov 2026): sheets up to 1:100, drawing
  within about 10,000 inches of the origin (`MAX_K`, `FAR` in tests/battery.py). Past that,
  Fit and the battery's own spots fed each other until sheets of 1:68,593 had wires 500,000
  inches out, and chance crossings of stretched wires there were all it found. Don't widen
  them without asking the owner; never loosen a check instead.
- `--drawing YOUR.dwg` starts from your own drawing, on your computer.
- `BATTERY_DUMP_AT=N` saves the project as it was before step N, to look into a failure.
- A seed gives the same run on every computer (Windows or Linux, the build's or yours, any
  fonts, Python, PyMuPDF or not): random editing measures texts by Arial's letter widths
  (no font), gives the view one size, takes ids from the seed and starts from an empty
  library and settings (`same_everywhere` in tests/battery.py). Its line in the log ends with
  "the final project <digest>": the same seed shows the same steps and digest anywhere.
  Keep the battery off what differs between computers (the slop check finds fonts,
  `sys.platform` and new uuids in it).

A failure the battery finds becomes a fix and a unit test of its own. When a bug is found that
the battery missed, add the check that would have caught it. Then confirm the check fails with
the bug put back: a check that agrees with the code it checks catches nothing.

**A new kind of object or a new command goes into the battery in the same pull request** (the
owner's rule, Nov 2026):
- a step in `random_editing` that makes it through the command, as a user would (so it is
  moved, copied, rotated, erased, undone, saved and opened with everything else);
- the object in `mixed_project` (files: save/open, DXF, PDF, template);
- where it can be, a check of what the command must do.

The run reports the kinds of objects it saw: check yours is there.

## Slop in the code (the owner's rule, Nov 2026: "please add a search for slop")
`tools/slop_check.py` runs on every build (`tests/test_slop.py`) and fails on what careless or
machine-written changes leave behind:
- an error swallowed by a broad `except` with no reason on its line;
- a placeholder (TODO, FIXME, XXX, HACK, TBD, lorem ipsum);
- `print()` in the program;
- an unused import;
- a function nothing calls;
- a comment or docstring naming something that doesn't exist (after a rename or move);
- filler words in the manual, release notes or README ("seamless", "robust", "leverage"...);
- a test that checks nothing, or asserts something that is always true (`assertEqual(x, x)`,
  `assertEqual(x, y or x)`, `x or True`);
- commented-out code;
- a block of 8 lines repeated.

Fix what it finds; a line may opt out only with a `slop-ok: <why>` comment on it.

## Nightly tests
- `.github/workflows/nightly.yml` runs every night on main at 05:00 UTC (midnight EST; the owner,
  Nov 2026: "a daily battery of tests to run every night at 12am eastern to overcome what we're
  giving up", main's build skipping tests already passed): the unit tests on Windows and Linux
  and the long battery on four seeds new each night on Linux (the date and the part, 202611241
  ...) and a fifth on Windows (202611245).
- A failure goes into one open issue labeled `nightly`. Act on it like a battery failure: rerun
  the seed it names, fix the cause on a branch with a unit test of its own, and close the issue
  once the fix is on main.

## Security updates
- `.github/workflows/security-check.yml` runs every Monday (and by hand): pip-audit on
  `constraints.txt`, and `tools/check_dependencies.py` for newer ezdxf, ezdwg and PySide6
  releases (they read untrusted DXF, DWG and picture files; their fixes don't always get a PyPI
  advisory). It reports in one open issue labeled `security`. Act on it promptly: bump the pin in
  `constraints.txt` on a branch, read the release notes, and release when both builds are green.

## Design rules
- **The model has no Qt** (`model.py`, `geometry.py`, `trim.py`, `sheetframe.py`): it can be
  loaded, edited, checked and exported without a window.
- **Entities are values.** A change replaces an entity with a changed copy (same id) through
  `Project.edit(...)`, which records before/after for Undo. Never change an entity in place:
  caches on entity objects (bounding box, snap points) rely on it.
- **Every change goes through one Edit** (`with project.edit("Name") as ed:`), so it can be
  undone, marks the project modified and refreshes the views. A failed step puts back what
  it had already done.
- **Never walk every entity on a mouse move or paint.** Hit tests, snaps and window selection
  go through the sheet's spatial index (`Sheet.query`); drawing goes through the renderer's
  per-chunk paths (`render.py`), which rebuild only the chunks a change touched.
- **Errors are not swallowed.** Don't wrap code in `except Exception: pass`. Catch the errors
  you expect and tell the user (a message box or the command line). Hidden failures are what
  makes some CAD programs untrustworthy.
- Windows and Linux: anything platform-specific goes behind `sys.platform` and keeps the other
  platform's behavior identical.
- **Where things are kept goes through `paths.py`.** Settings come from `paths.settings()`
  (never `QSettings(...)` directly), and a folder of the program's own from
  `paths.portable_data_dir()` / `paths.data_dir()`: a `portable.txt` beside KanzonasCAD.exe puts
  them all in a data folder beside it (the portable zip; `data=` and `updates=off` in it for
  the PortableApps.com package, tools/make_portableapps.py and docs/portableapps.md). The
  Windows build checks that the portable copies keep their settings there and leave the
  registry alone.
- American spelling in all user-visible text. Units are inches.
- Start-up must not import heavy libraries (ezdxf, openpyxl...): import them inside the
  function that needs them. The self-test fails if start-up imports ezdxf.

## Packaging (as KanzonasPDF's; keep the two alike)
- The Linux AppImage builds on Ubuntu 22.04 (glibc 2.35): `packaging/linux/make_appimage.py`
  fails the build if a bundled file needs a newer glibc, libstdc++ (C++ ABI) or libgcc_s, or
  if a library in `packaging/linux/excludelist` (the computer's own) is still bundled; it checks
  the desktop file and the AppStream metadata
  (`io.github.keithlyding.kanzonascad.metainfo.xml`). appimagetool is pinned by SHA-256 in the
  workflow, and the AppImage runtime is cut from it (pinned too): update both together, and
  with KanzonasPDF's.
- The AppImage's release name never changes (`KanzonasCAD-x86_64.AppImage`): Update now puts
  the new one at the old one's place (`updates.AppImageUpdater`, `replace_appimage`). The
  other downloads carry the version in their names.
- The icon: the owner's pictures `assets/kanzonascad-icon-source.png` (the app: a violet tile,
  "CAD" in violet, as in the logo) and `assets/kanzonascad-setup-source.png` (the installer: a
  blue tile). `tools/make_icons.py` makes the .png and .ico files from them, then
  `tools/make_paf_icon.py` the PortableApps.com icon `assets/portableapps-appicon.ico` from
  `assets/kanzonascad.png`: run both when the icon changes.

## Logos
Every Kanzonas logo comes from the Kanzonas-Site repository's `brand/` folder
(https://github.com/keithlyding/Kanzonas-Site), the single source of truth for logos (the owner's
decision): its `make_logos.py`, artwork, fonts and `SPEC.md`. Never make or edit a logo here.
To change one, change it there, then copy its files in as its `brand/README.md` says
(`assets/kanzonascad-logo.png`, `kanzonascad/resources/logo.png`), as a user-facing change.

## Performance budget (checked by the self-test "speed budget")
On a 60,000-line sheet: opened and drawn < 5 s, ten zoomed repaints < 2 s, 1,000 lines added
one edit each < 2 s, 1,000 lines moved in one edit < 2 s, a mouse move < 30 ms, a mouse move in
a command with the snaps on and the screen drawn < 30 ms (zoomed out and in), peak memory
< 800 MB. Typical today: 0.6 s, 0.2 s, 0.4 s, 0.06 s, 0.5 ms, a few ms, 180 MB.

On a sheet of notes ("speed budget (notes, hatches, leaders, imports)": 2,000 hatches with
their outlines, 2,000 texts, 1,000 leaders, 1,000 multi-line notes, 1,000 pictures): added and drawn < 2 s, ten
zoomed repaints < 2 s, 1,000 of them moved < 1 s, undone < 1 s; a DXF of 1,000 block
references with attributes, 200 dimensions and 500 hatches imported < 4 s (its blocks kept as
blocks); the bill of materials of its parts < 0.5 s; the torque report of 2,000 parts with
specs < 0.5 s. Typical today: 0.7, 0.6, 0.2, 0.2, 0.7 s, a few ms, 0.05 s. "Speed budget (dashed polygons, Join)": 2,000 dashed polygons added and drawn < 2 s,
ten zoomed repaints < 2 s, moved < 1 s, undone < 1 s; 5,000 lines and polylines joined into
1,000 polylines < 1 s, undone < 1 s. Typical today: 0.2, 0.1, 0.6, 0.2, 0.7, 0.1 s.
"Speed budget (dashed lines)": 4,000 dashed lines, arcs, circles and polylines and 2,000 wires
on a dashed layer (about 38,000 dashes) added and drawn < 2 s, ten zoomed repaints < 2 s, moved
< 1 s, undone < 1 s, the layer made Continuous < 1 s. Typical today: 0.27, 0.05, 0.46, 0.42,
0.07 s. "Speed budget (groups)": 20,000 lines grouped with GROUP < 1 s, ungrouped < 1 s; with
10,000 groups of two, a window's 10,000 objects with their groups < 0.1 s, a click's group
after an edit < 0.05 s. "Speed budget (jumpers)": 2,000 jumpers added and drawn < 2 s, ten
zoomed repaints < 2 s, moved < 1 s, undone < 1 s, their bill of materials < 0.5 s.
"Speed budget (cable marks)": 2,000 cable marks across 2,000 wires added and drawn < 2 s, ten
zoomed repaints < 2 s, moved < 1 s, undone < 1 s, the cables of their wires and the bill of
materials < 1 s. Typical today: 0.38, 0.10, 0.21, 0.20, 0.02 s. **A new kind of object gets a line in a speed budget in the same pull request**
(the owner's rule, Nov 2026): measure it at scale (thousands) drawn, zoomed, moved and undone
before calling it done. Text is drawn on screen with QPainter.drawText (render.draw_texts),
never as one filled outline path: that took 22 s for ten zoom steps on that sheet.

The view keeps a
picture of the drawing (`CadView._drawing_picture`), drawn again only when its key changes (the
view, the project's revision, the sheet, the title block, the layers): a mouse move only draws
the crosshair, snap marker and rubber band over it. Anything that changes how the drawing looks
must change that key (an edit does).

## Plans and decisions
The order of work and the owner's decisions are in docs/ROADMAP.md: read it before starting a
feature, and update it when a decision changes.

## Our own code
KanzonasCAD's code is written here (the owner's decision, Nov 2026). Other programs,
KatieCAD included, may inspire a feature, but no code is copied from them. The libraries it is built on
(constraints.txt) and their notices are listed in NOTICE.md.
