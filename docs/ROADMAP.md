# KanzonasCAD roadmap and decisions

Decisions the owner has made, so every agent and person builds the same thing. Change this
file when a decision changes. Goal: do what AutoCAD Electrical does without its complexity
(its known pain points: editing the title block, moving blocks between drawings, and scaling
nobody understands).

## Done
- 0.1: sheets with zones and title block, AutoCAD-style drawing, layers, DXF/PDF.
- 0.2: symbol, footprint and parts library; Make block, Insert, Explode; Scale Reference and mm
  input; text justification; editable zones; Project vs Sheet properties; Schematic and Panel
  ribbon tabs; ByLayer colors; sheet types; backups, autosave and recovery.
- 0.3: wires that stay attached to pins, cut under placed symbols, junction dots.
- 0.3.1: Library popup, Circle options, Bus. 0.3.2: in-app updates, GitHub releases.
  0.3.3: icons in Windows dark mode.
- 0.4: device tags by page number (CR601), locked tags, Renumber sheet. 0.4.1: Windows
  installer (this user or all users), updates through the next setup.
- 0.5: contacts linked to their coil, cross-references (auto, freeze, update). 0.6: wire
  numbers, distribution blocks, off-sheet connectors. 0.7: three-phase symbols, terminal
  strips, PLC I/O. 0.8: DWG import (ezdwg; ODA File Converter as fallback). 0.9: panel
  sheets with one scale, paper-sized text, {Scale}, dimensions (linear, aligned).
- 0.10: DIN rail and wire duct, panel materials. 0.10.1-0.10.12: icon, wire crossings,
  AutoCAD's object snaps, quick layer tools, one-click Text, Scoot and Align, title block
  position, Trim wire / Delete wire / Clean up wires, double landing, Delete component.
- 0.11: project templates; Edit > Options.... 0.11.6: the Sheet scale window (preview, plain
  words, Fit, cabinet size, a warning when the drawing doesn't fit). 0.11.7: rotating sheets
  both ways (Ctrl+Shift+Plus / Minus): border, zones and title block turn with the sheet, the
  drawing stays upright (owner's choice).
- 0.12: blocks' Manufacturer, Family and Series (owner, Nov 2026: "Family is good. Add series
  as well. I also need some sort of help with nomenclature": placeholders, tooltips and a "?"
  opening the manual's section; suggestions grow from what is typed, no built-in list); the
  Library's Manufacturer and Family filters; a library block's Properties...; Edit block...
  (owner's decision: it edits the library's copy, in a tab of its own, as AutoCAD's Block
  Editor) and Save block; then "Update the N copies of ... in ...?" each time (default Yes),
  wires kept on the pins. Other projects keep their own copies.
- Multi-sheet projects with a sheet list and sheet types (schematic, panel, report, other):
  done since 0.1/0.2.

- 0.18: cross-references and numbering (owner, Nov 2026): Source/destination arrows as
  AutoCAD Electrical's (click the source end, then the destination end on any sheet; one wire,
  the source's number; each arrow shows the number and the other's place); Update numbers and
  cross-references (tags, wires, cross-references; renumber or keep, asked each time; this
  sheet, picked sheets or the whole project); the Library's phase filter (worked out from pins
  and name, Properties... overrides).
  Also in 0.18: cross-reference text on layer XREFS, cyan, 0.065" (owner's choice); Lock
  numbers (lock what's there, for a selection, sheets or the project: owner's choice over a
  sheet setting); Stretch, as AutoCAD's, and Shift-picked grips moving together (owner: both).
  The ribbon (owner, Nov 2026: "the schematic ribbon goes off the screen... make it its own
  tab that only shows up when needed (or manually selected)"): a block's tools on a Block tab
  shown in a block's tab (or always, View > Block tab); a tab too wide for the window shows
  its groups smaller from the right, as Office does, rather than scrolling.
- 0.18.1 (owner, Nov 2026): footprint labels: several lines at once, a grip for each, their
  own height (0.08" to start: owner's choice), a linked device's ratings on its footprint,
  edited from either one (owner's choice); duplicate tags and wire numbers marked red on the
  drawing and said on the command line, over the whole project (owner's choices); wire numbers
  out of the way, with a short line back to the wire when there's no room.
- 0.18.2 (owner, Nov 2026: "I'll need a lot of different ones...480, 120, 24vdc, Ethernet and
  others"): Add wire layers, a preset with the owner's colors and sizes (480 V BLK, RED, ORG,
  BRN, YEL, WHT neutral, GRN ground, 12 AWG; 120 V RED, BLK, WHT neutral, 14 AWG; 24 VDC BLU
  and a BLU/WHT striped common, 16 AWG; Ethernet green, no size); a size per wire with the
  layer's as default (Wire size); two-color wire layers drawn striped.
- 0.21.2 (owner, Nov 2026: "every time I reopen the project, the layer I had selected reverts
  to the default wires layer"; "project and per sheet (so both)"): each sheet has a default
  wire layer, its own (Sheet properties: Wire layer, saved) or the project's (Project
  properties, new Wire layers tab, with the wire layers' list); the Schematic tab's layer box
  lists the wire layers only and picks one on top of the default, per sheet, not saved;
  picking a layer that isn't a wire layer (0) goes back to the sheet's default (owner:
  "Picking layer 0 should revert the wires default back to whatever the sheet default is"). Next (owner: "let's get the other 3 in first"): a wire starting
  on a PLC I/O pin or a motor/drive terminal picks its voltage's layer.
- 0.21.2 (owner, Nov 2026: "wire numbers for wires connecting to a PLC input or output (not
  power) should have the option of being numbered according to its I/O point"; asked: its
  address, O:3/0): Project properties, Schematic, Number wires on PLC I/O points by their
  address (off to start); Import I/O list's address wins over the one made from the SLOT.
  Also in 0.21.2: Ctrl+Tab sheet cycling (as Studio 5000), output modules sourcing on the left,
  -2/-3 duplicate sheet titles, Align/Distribute on the Schematic tab, fast window selection.
  Changed in 0.22.2 (owner, Nov 23 2026): Ctrl+Tab / Ctrl+Shift+Tab go next / previous in
  page order, round from the last sheet to the first; the most-recent cycle moved to Ctrl+`.
- 0.18.3 (owner, Nov 2026: "all three wires tapping off the bus are still the same wire number
  ... Those need to change where they tap off"): taps numbered from the wire they tap, -1, -2,
  -3 in the numbering order, a tap off a tap a, b, c (2007-1a); a project setting (that, the
  same number, or a number of its own), on for new projects, projects from before keep "same";
  per tap, S keeps the wire's number, N its own. Tracking picks up midpoints and centers.
  Also: border and title block switches (project and sheet), layers carried by Paste,
  fractional dimensions (Dimension units), gauge labels once per group, gauge only, in line
  with the number (Wire color label per wire), arrows named by their wire and the source's
  layer on the destination, Duplicate sheet.
  Still to come: power distribution block outputs with -1, -2 per phase (they keep letters
  today), AutomationDirect T1/T1E duct sizes (actual sizes from AD's spec sheets, waiting on
  the owner's look at the table).

- 0.22 (owner, Nov 2026: "the ability to not just do grid style cross references but also the
  line by line ones"; "Let's do ladder references as an option"): ladders (Draw > Ladder) and
  References Grid or Ladder for the project and per sheet; rungs numbered from the page (600,
  601... by default; 6-01 as the other style), a second ladder carrying on from the first.
  Not yet (offer): device tags and wire numbers from the rung (CR603, 603-1), as AutoCAD
  Electrical can. X Zones (columns only, IEC) not planned (owner: "Who uses just the x grid?").

- 0.22.1 (owner, Nov 2026: "Yes, on the auto wire layer"): a wire takes its layer from the pin
  it starts on (PLC points 24VDC BLU, commons BLU-WHT, motor/drive power 480V BLK, ground 480V
  GRN, transformer X1/X2 120V RED/WHT, power supply L/N/+/-), and a pin's own wire layer in
  Pins.... Owner's answers the same day: panel wiring as a per-device wiring list ("yes, a per
  device wiring list"); a drawn point-to-point diagram "seems extremely busy" (offered instead:
  each footprint terminal labeled with its wire number and where it goes); symbols "lean heavy
  on the Allen Bradley stuff" and "also put in IEC symbols" (IEC 60617 as a per-project symbol
  set: changes AGENTS.md's US-only line when it lands).
- 0.23.2 (owner, Nov 2026: "Don't toggle with ctrl e. That always opens or brings it to
  forefront. Only clicking the button should toggle it"): the Trace button (Schematic tab, View
  tab's Panels, View, Trace panel) opens and closes the panel and shows checked while it is
  open; clicked while the panel is open but out of sight (a tab behind another panel) it raises
  it. Ctrl+E (a separate, non-checkable action) only opens or raises. Several selected: the
  owner chose "Last one picked" (the view keeps the order picks were made in, view.pick_batches;
  a window or lasso: the device, else wire, nearest the top left of what it added), devices and
  wires before anything else, the header adding "(and N others selected)".
- 0.23.1 (owner, Nov 2026: "Like for pdf, if I click on a cross reference, will it navigate me
  to that location?"; yes, including the source/destination arrows, which he may drop):
  Export to PDF makes each cross-reference a link to the page and spot it names (/FitR, zoomed
  round the object), with pypdf (BSD-3-Clause) added as a dependency; none to a sheet left out.
- 0.22.4 (owner, Nov 23 2026: "I think it should actually have its own tab, kind of like editing
  a block"): the title block edited in a tab of its own, Save title block and Close title
  block on its own ribbon tab.
- 0.22.4 (owner, Nov 23 2026: "In addition to -1, can we add a, b, c, etc for wire taps? Also
  -a, -b, -c, etc. This would be a project wide setting, able to be overridden by sheet and by
  wire"; asked: a tap off a tap alternates, letters lowercase): Tap numbers end in -1, a or -a,
  project, sheet and wire.
- 0.22.2 (owner, Nov 23 2026: "the poor efficiency of releases and builds and merges is getting
  really tedious"; chose one release for the six queued changes and parallel unit tests, not
  batch releases from now on): print fit check, ezdwg 0.21.3 (security, #139), smaller title
  block with SCALE, Terminal count..., justify in-place text, Measure on the Block tab, block
  properties in a block's tab, pin name justification kept, pin names near corners, Ctrl+Tab
  in page order (the last-shown cycle on Ctrl+`). Unit tests in parallel (tools/run_tests.py), and main's build
  skips the tests already passed on the same files (the owner: "Don't re-run the tests on main
  for code the PR build already passed"; tools/already_tested.py), and nightly tests on main at
  midnight EST to make up for it (.github/workflows/nightly.yml; failures in a `nightly` issue).

- 0.23 (owner, Nov 23 2026: "One thing we still need, and it's very important ... is Cross
  reference navigation. AutoCAD Electrical has a surfer version ... Not sure it's super
  intuitive ... I like Allen Bradley's Cross referencing in their Studio 5000 software. I click
  on a tag and then use control E to go to a cross-references tab which shows all the places
  that tag is used and shows whether it's an output or input, and some other metadata"):
  **Trace** (Ctrl+E), a panel docked at the bottom that stays open while you work (the owner's
  choice over a popup); double-click or Enter on a row goes there. Then (owner): it follows
  the selection while open (no Ctrl+E needed); docks left, right or bottom and is put back
  where it was left, open or closed; speed is a hard requirement: one index of the project,
  rebuilt only when the project changed and the panel is open, a click one lookup, nothing
  done while the panel is closed. The name is **Trace** (the owner's final choice, Nov 2026;
  set in one place, where_used.NAME). A hard requirement (the owner: "make sure that the
  loading of the cross-references doesn't prevent any interaction with the sheet itself.
  That's a big pain point on AutoCAD Electrical. If the properties panel is open, I can't do
  anything until all of the properties load"): a click only starts a short timer; the
  look-up runs in slices of a few milliseconds on the event loop (no threads), a newer pick
  dropping an older one; each sheet's index is kept until that sheet changes; rows go in a
  batch at a time. Not in this version (asked to
  leave room for them): back/forward through places gone to, Ctrl+click on a drawing's
  cross-reference text to go there, a search box (a tag or wire number typed).

- 0.24 (owner, Nov 24 2026: "If someone is an AutoCAD user and wants to switch over but
  doesn't want to lose AutoCAD's native blocks and any they've created, can they copy their
  blocks into the KanzonasCAD folder and they'll work?"; asked whether to build a batch import:
  "Yes. Start it please. People can bring in Autocad's blocks on their own if they wanted to,
  but we would advertise that it's for blocks people have created on their own"): **Import
  blocks from folder...** (Library menu; Output tab's Import group; Block tab). A folder of
  DWG/DXF files (subfolders optional) or one drawing; a WBLOCK'd file is one block named after
  the file, a drawing of named blocks gives each (anonymous, xref, layout, "_" arrowhead and
  nested-only blocks left out). A window lists them (picture, kind guessed, pins, file,
  status: new / name already in the library: skip, replace or keep both as "name (2)", skip to
  start / can't be read, with why), category (Imported) and library (first or second,
  writable). Read and written a file or block at a time on the event loop under a progress
  window; Cancel puts the library back as it was. AutoCAD Electrical's wire connection
  attributes X?TERMnn become pins (named by TERMnn's value, else nn), TAG1 the tag spot, an
  H/V + family name (HCR1) the tag prefix (CR). Decided: presented everywhere as importing
  **your own** blocks (the owner's words); nothing refuses Autodesk's. Not done: the cross-
  reference role from AutoCAD Electrical's name convention (its fourth character, parent or
  child, could not be confirmed from Autodesk's own documentation: every import is a device,
  fixed in Properties...); dynamic block parameters; AutoCAD Electrical's wire numbering and
  cross-reference behavior. Terminal strips and what followed moved down one number.
- 0.24.1, released in 0.25 (owner, Nov 24 2026: "I need to be able to edit footprint rating
  font sizes. Both in the footprint block itself and the ability to override individually its
  instances"): a text
  size per footprint label line in the block (Block properties, Label text sizes) and on a copy
  (its attributes window), paper inches; the copy's, then the block's, then the project's
  Footprint label height. Also fixed: a label line's Angle wasn't kept ("I also reoriented the
  label 90 degrees and it reverted back"). Decided ("Option 2, but overridable"): a turned line
  is kept readable (180 drawn as 0, 270 as 90, on its spot), with Keep readable per line on
  the copy to draw it exactly as set; no block-level default for it.
- 0.25 (owner, Nov 24 2026: "Make all this one release please"; the 0.24.1 work above, never
  published on its own, went out in it):
  - **File locking** (the owner: "I was able to open two instances of the same file in two
    different instances of KanzonasCAD. I think we need something to say locked for editing,
    open as read only?"; the design agreed with the owner): a hidden lock note beside a
    project open for editing (`.~lock.<file>#`, one name on both platforms), made atomically;
    a second copy asks: Open read-only (default), Open anyway (warned), Cancel. Decided here:
    a read-only project can be edited in memory, as AutoCAD allows, and only saving over the
    file is refused (Save As makes your own, editable, locked copy); stale notes from this
    computer taken over silently, other computers' asked about; File > Reopen for editing
    reloads the file once the other copy has closed it (cheap: close and open again).
  - **A symbol and a footprint with the same name** (the owner: "both having the same name
    should be ok. Right now, one will supersede the other"): kept apart as since 0.18 under
    one name key ("name (footprint)"), shown everywhere by their own name; decided here over
    keying the project's blocks by (kind, name): no format change, nothing to migrate. Make
    block, Import I/O list and Save to library as part were still going by the plain name.
  - **A block piece's own color** (the owner: "I want to key it at the same layer but just
    change the color of ... a little rectangle in the block. Can you also add color to the
    block editing tab?"): Save block and Make block keep a piece's color and mark the block as
    keeping its pieces' colors; a block with none draws as before. Color on the Block tab.
  - **Properties panel** (the owner: "Can text properties be in the block panel, so I don't have
    to right click it each time?"; asked what it shows, "Everything of the selection"): a
    docked panel as AutoCAD's Properties palette, Ctrl+1 (opens or raises; the View menu's and
    View tab's button toggles, as Trace's), right to start, left, bottom or floating, kept in
    the window state. It follows the selection as Trace does (a timer, never in the click,
    nothing while closed; the owner's rule from Trace: "make sure that the loading ... doesn't
    prevent any interaction with the sheet itself"). General for anything; a kind's own fields
    when everything selected is of that kind; *varies* where several differ, set on all in one
    step. Decided here: edits apply on Enter or when a field loses focus (ticks and lists at
    once), each one undoable step, through the attributes window's and the Wire number
    window's own code (both windows stay). A symbol's text size is shown, not edited (its tag
    is the project's Tag height, set again on every symbol when that changes; its attributes
    are their block's); a wire's number is edited one wire at a time; a multi-line note's
    lines, and the other kinds past General, are left to their own windows for now.
  - **Devices without a footprint** (the owner: "make a check, so any schematic block in the
    drawing that's not assigned to a panel footprint will give me some sort of alert"): an
    orange frame on each (on to start; Project properties, Panel, turns them off), a status
    bar count opening a list (double-click goes there), and a report (sheet, CSV, Excel).
    Decided here: a device counts when it gets a tag of its own (devices and parents; not
    contacts, terminals, outlets or arrows); it is in the field, and left out, when its
    location (its own LOC, else its sheet's, as Cables between locations reads it) is called
    FIELD... or, once a panel sheet names a location, is one no panel sheet names (the
    program had no other way to tell a panel from the field); it has a footprint when one on
    a panel sheet is linked to it (PARENT, as placed for it) or, linked to none, has its tag;
    "No footprint needed" per device for the rest.
  - **Ribbon**: Explode on Home's Modify and on the Block tab (a new Modify group); Block
    properties... beside Edit block on the Schematic and Panel tabs. The owner reversed the 0.18
    decision ("Block properties should generally only be visible when editing/creating a
    block"): the ribbon now shrinks a crowded tab's groups (Ribbon.fit), so the room it took
    is no longer the worry.

- 0.26 (the owner's handwritten list, Nov 25 2026, from AutoCAD Electrical habits):
  - **Footprint tag sizing when showing/hiding**: a footprint with every label line hidden
    kept its label's sizing (tag_h, label_k) up to date no more: Footprint label height
    changed meanwhile left it at the old height, and label_k was dropped and taken afresh
    from the sheet when a line was shown again. Now label_k is kept with the lines hidden and
    the height change reaches every footprint.
  - **Coordinate display for devices** (the owner's choice: X,Y of the insertion point):
    the status bar shows the symbol or footprint under the mouse, "CR101  X 6.250  Y 4.500",
    from the hover the view already finds; the Properties panel's Position X/Y (there since
    0.25) moves it.
  - **Dashed polygon** (DASHPOLY): a dashed box of any shape; decided here: the same object
    as a dashed box (a subclass, kind "dashpoly"), its window, layer and settings, a corner
    grip moving that corner alone.
  - **Dashed box notes justified, a less crowded ribbon** (0.36.6; the owner, Dec 10 2026):
    the note justified top/middle/bottom and left/center/right; Trim wire with Delete wire,
    Wire size with Wire color label, Linear with Aligned dimension on one button each (on the
    Home tab too, decided here, so the three Dimensions groups look alike); Dashed box and
    Dashed polygon on the Panel tab; every shared button shows the last used, kept between
    runs. The owner's answers on pop-outs: a **More** button with its name (AutoCAD's "too
    small and they have no text"), the less used commands in it; the Panel's Dimensions
    group renamed Annotate, Dashed box and Dashed polygon under its More with Units;
    Stretch stays visible ("I use stretch quite often for wire manipulation"); the Panel's
    Arrange group folded into its Modify group (Align and Distribute shown there: "pretty
    helpful in a panel drawing too"; under More on the Schematic tab).
  - **A symbol's tag and attributes at sizes of their own** (0.36.8; the owner, Dec 10
    2026: "I can't edit the height of the labels for schematic symbols??"): the owner's
    answers: the tag and attributes (not the pin names), per symbol in the Properties panel,
    as footprints have it.
  - **A layer shown but not printed** (0.36.7; the owner, Dec 10 2026: "Am I able to make a
    layer visible but not printable?", then yes to a Print switch per layer, left out of PDFs
    too): Layers' Print, as AutoCAD's Plot, in Layers... and the layer list; written to DXF
    as the layer's plot flag (a DXF's own plot flags aren't read in yet). Not added: a
    ready-made non-printing layer in new projects (recommended against, as a layer most
    projects would never use; the owner can ask for one). Wire numbers and gauge labels follow their
    wire's layer, hidden or not printed with it.
  - **Ethernet cables named by device** (0.36.4; the owner, Dec 10 2026: his team marked
    each drive's Ethernet cable with the drive's tag at both ends, and he asked for it
    automated): a wire layer's Named by device (on for the preset's ETHERNET). The owner's
    answers: a cable to the switch takes the other end's tag (the switch found by itself: a
    device with 3 or more such cables); between two drives from and to, each end its own
    device first (VFD201 / VFD202, VFD202 / VFD201); the tag, not a DEVNAME.
    0.36.5 (the owner the same day: "I don't want eth102/plc1401", and "needs to be able to
    be individually overwrittable"): a switch is a device called one (block name,
    description or DESC; counting cables only in a project with none, the owner's choice
    over a setting on the block); a cable's own Named by device (As its layer, Yes, No) and
    each end's own text, in Properties.
  - **Line type: Dashed** (0.36; found by Benji drawing a 4th pole's link, Dec 9 2026; the
    owner the same day: "Both wires and lines need to be able to be dashed. I'd like it to be
    like auto cad where I set the layer but can override the color and line type"): decided
    here: a layer's line type (Continuous or Dashed, clicked in Layers), and on wires, lines,
    polylines, arcs and circles their own as their color: ByLayer (none), Continuous (0) or
    Dashed (a dash length), set in the Properties panel; 1/16" dashes and gaps on paper (as the
    built-in symbols' links), paper-sized as texts are; drawn as dashes worked out in drawing
    units (model.dash_runs, model.dash_length), so screen, print and PDF agree; a dashed wire is
    a wire in every other way; a block's ByLayer pieces drawn whole; DXF out as line type
    KZDASHED (on a dashed layer, and an object's own), DXF in from any dashed line type.
    Not yet: other patterns (center, phantom), ByBlock.
  - **Bus: swap phases 1 and 3** (W, and a right-click menu in Bus: decided here, Enter first
    so a right-click and a click still ends it): the wires cross over just before the pins
    in square steps, through a lane of their own beside the first, so no crossing is a
    joint. Only where the bus lands on pins.
  - **Join** (J, AutoCAD's JOIN): decided here: wires left out (they join by themselves as
    drawn, Clean up wires for the rest; joining wires changes connections); nothing joins at
    a branch (three ends) or an overlap; an arc only with arcs of its circle (polylines are
    straight); gaps up to 0.03" on paper said.

- 0.27, terminal strips (the owner's list, item 4). Decided while building it (Claude, Nov 26
  2026; to confirm with the owner):
  - **A strip** is the terminals linked to a Terminal strip symbol (by its hidden id, so a strip
    renumbered with its page, TB601 to TB701, keeps what is kept of it), or, with no strip
    symbol, sharing a tag (kept as "tag:TB1"; a strip symbol given that tag later takes it
    over). The same number drawn twice (two sheets) is one terminal, its wires from both.
  - **Internal and external sides**: a terminal's two pins as its block is drawn. The internal
    side is the one wired inside the strip's location (its sheet's, or its own Location), the
    external one goes to another location (shown with it: LT1:1 (FIELD)); with no locations
    the left pin is internal, the right external. Worked out from the schematic every time,
    across sheets through off-sheet connectors and arrows; never kept.
  - **Kept with the project** (its settings, "strips", per strip; one Undo with the numbers):
    the order when it isn't number order, the spares (a number on the strip, nothing drawn) and
    the jumpers (each the terminal numbers it bridges; a terminal on two is one jumper). A
    terminal placed later goes after the one numbered just below it; one placed with a spare's
    number (the lowest free one) is that terminal from then on. A number typed on the drawing
    that leaves the kept order or jumpers behind drops out of them (they follow numbers, as
    the editor's Renumber rewrites them).
  - **The editor** (Terminal strips..., Panel tab as AutoCAD Electrical's terminal strip
    editor, and the Sheets menu) is a window like Cables between locations: OK writes every
    strip changed in one step, Cancel keeps nothing. Renumber numbers the whole strip, spares
    too, in the order shown from a number given (1 to start), the terminals with none too. A
    spare is numbered one past the highest. It works out the wires of a strip when it first
    shows it, not of every strip, so it opens at once (budget: 50 strips of 100 terminals
    opened < 0.5 s); no work on the event loop was needed.
  - **Terminal plan...** is a report of its own beside Terminal strip list... (kept as it
    was): the strips in their order, each terminal's internal and external wire and what it goes
    to, its jumper (J1: 1, 2, 3) and where it is drawn; CSV, Excel and a report sheet.
  - Not done (later, if wanted): multi-level terminals (each level a terminal of its own number
    for now), jumpers drawn on the schematic (a jumper wire is drawn as a wire), a strip drawn
    on a panel sheet as a footprint per terminal (place the Terminal block footprints on the
    rail; it fits with 0.28's panel wiring).
  - **Near misses: "Warn on the drawing"** (the owner's decision, Nov 26 2026). A symbol turned
    to an odd angle (45 degrees) has its pins off the grid, so a pin, or a wire run from one,
    can stop a few thousandths from an unrelated wire (long battery, seed 5052). Joining them
    automatically would wire two circuits together, and the battery's check may not simply
    leave them out: the program finds every wire end and pin within 0.01" of a wire, wire end
    or pin without being joined to it (nearmiss.py, the battery's definition) and marks it red
    on the drawing with a command-line message, as duplicate tags are, until the user moves it
    away or joins it. The battery accepts a near miss only when the program marks it and a
    turned symbol explains it (a pin of a symbol turned off the right angles, or a wire from
    such a pin, or that wire's off-grid coordinates carried off the pin); any other near miss
    is the program's own slop and still fails, marked or not, as does a mark where nothing
    almost meets; and Move and Copy must leave no wire end of theirs a hair short.

- 0.28, panel wiring (the owner's list, item 5; his answers of 0.22.1: "yes, a per device wiring
  list", and point-to-point as labels on the footprints' terminals rather than a drawn
  diagram, which "seems extremely busy"). Decided while building it (Claude, Nov 26 2026; to
  confirm with the owner):
  - **Device wiring list...** (Sheets menu; Panel tab, Reports; Output tab, on the Wire list
    button's menu; a report sheet; CSV and Excel): a unit per device, its own symbol and those
    linked to it (contacts, PLC points: its children), and one per strip terminal (TB1-4, every
    place it is drawn). A row per pin and wire group on it (two wires landed on a pin: two rows;
    an unwired pin one empty row, decided here: a spare terminal is worth seeing): wire number,
    size (the wire's own, else its layer's), its layer's color, layer, the other pins the group
    lands on (through connectors and arrows, as the terminal plan: strips.py's nets, reused),
    each with its location when it isn't the device's, the device's location, where the pin's
    symbol is, and Footprint: where the pin is on its footprint or why not (no footprint, no
    terminal positions, no terminal of that name). Worked out every time, never kept.
  - **A footprint's terminal positions are its block's pins**, named as the device's pins (Edit
    block, Add pin / Pins...); one footprint stands for the whole device (a contactor's A1/A2
    are its coil's, L1-T3 its power contacts'). A footprint with none: said in the report's
    Footprint column and on the command line, never guessed. The program's own terminal blocks,
    1- and 3-pole breakers and fuse holders, motor protector, rotary disconnect, contactors
    and overload relay got pins (decided here: typical screw places, so the labels work out of
    the box; the relays got theirs too, below; power supplies and PLCs have none yet).
  - **A terminal's footprint** is a footprint with the terminal's number (TERM) linked to its
    strip: placing a footprint, the device typed as TB1-4 (decided here, the strip's tag, a
    dash, the number); a terminal block's footprint is asked even when every device already
    has one; or Terminal number in its attributes window. It shows TB1-4 as its tag line; its
    DXF tag attribute stays TB1.
  - **Terminal wire labels** (Panel tab, Terminals): **decided here: per panel sheet** (Sheet's
    terminal_labels, one Undo step, kept in the file), not per project, so a door layout or an
    issued sheet stays clear. Each footprint terminal labeled "6001 → CR101:A1" (another
    location shown, "(FIELD)"; a line per wire group; a number alone when it lands nowhere
    else; decided here: a wire landing on more than three pins, a common or a neutral, names
    the first two and how many more, "CR201:A2, CR202:A2 +4", the wiring list naming them all),
    starting just off the pin and running out of the footprint on the side the pin is
    nearest (measured against the box's half width and height), read across or upward
    however the footprint is turned or flipped. Height: a project setting of its own, Panel
    settings' Terminal wire label height, 0.05" on paper to start (decided here: the footprint
    label height, 0.08", is too tall for terminal blocks 0.2" apart at 1:4). Derived, never
    stored: worked out once per change of the project (any sheet's version, numbering, the
    height, the wire layers) and kept with it until the next; the view's picture key already
    changes with the project's revision. In the footprint label color when the project has
    one. Printed, in PDF, and in DXF (layer PANEL).
  - **Confirmed by the owner (Nov 27 2026):** Terminal wire label height 0.05" to start, a
    terminal's footprint typed as TB1-4 as it is now, and terminal wire labels per sheet, off
    to start.
  - **Contact pin numbers: 13/14 and 21/22** (the owner, Nov 27 2026; pinnumbers.py). A
    contact placed is numbered on its device the makers' way (Schneider TeSys, Sprecher +
    Schuh CA7): first digit its sequence on the device, second 1-2 NC, 3-4 NO; decided here:
    5-6 timed NC and 7-8 timed NO (EN 50005's special-function digits), the device's first NO
    13-14 and first NC 21-22 whichever is drawn first (sequences 1 and 2, as a contactor's own
    auxiliaries), any other contact the lowest sequence free on its device across the whole
    project; an overload contact 95-96 (NC), 97-98 (NO) while free. A contact on no device is
    numbered as the first of its kind; a pushbutton, switch or sensor is numbered on itself
    with its contact blocks. Decided here: a contact added with numbers (Copy, Paste) or
    linked to another device keeps them unless that device has them, then the next free pair;
    typed numbers (Pin numbers, attributes window and Properties panel) are kept; drawings of
    before 0.28 keep 1-2 (nothing renumbered on open, move or edit). Kept per copy as
    attributes TERM01/TERM02 (AutoCAD Electrical's pin number attributes: they go out to DXF
    and come back); shown beside the pins, under the coil ("NO 13-14 6-D3"), in Trace, the
    wiring list and the terminal labels; wires and snaps keep the block's pin names.
  - **Control relays got pins** (the owner, Nov 27 2026), and the contactors' auxiliaries
    (13-14, 21-22) and the overload relay's 95-98. Decided here: the ice cube relays (8-pin: 2
    poles; 14-pin: 4) and the slim relay (1) are changeover poles, pole n's common named both n1
    and n3, its NC screw n2, its NO n4, so a NO contact 13-14 and an NC 21-22 land on real
    screws whatever the order; the timer relay's two poles 15/17, 16, 18 and 25/27, 26, 28;
    A1 and A2 at the bottom.
  - Not done: labels that move out of each other's way where terminals are closer than the
    text, a drawn point-to-point diagram (the owner's no), footprints placed for every
    terminal of a strip at once.
- 0.30.8 (owner, Nov 30 2026; shipped ahead of 0.31): source and destination arrows, and copies.
  - **The photo** (a rung copied with its source arrow 9003: the copy's wire numbered 9003, no
    warning; Update numbers kept it). Cause: arrows of one name join their wires into one, so a
    copied source's old name joined its wire to the original's. Decided here: a wire has one
    source; a second source of a name on a wire of its own (no destination of that name beside
    it: a chain's source carries the wire on) isn't joined, and numbering names it by its own
    wire's number, as one with no name (wirenums._name_unnamed). The one that keeps the name:
    on a wire whose number was typed as it, else the first in numbering order. A project saved
    so is put right by the first edit that numbers wires (Renumber sheet, Update numbers, any
    wire or symbol change), not by opening it.
  - **A source arrow is "locked" when its wire's number was typed** (typing its name types the
    wire's number, 0.27.2): no attribute of its own; Lock or untick the wire's number to change
    it. Two sources of one name both held so are a duplicate (dupes.sources, "two sources named
    9003", red at each).
  - **Destinations follow their source**: checked as it stands (one group, numbered at the
    source's page; a number typed on any piece numbers the whole wire; a lock on a destination's
    wire from before it was paired gives way, dropped). Not changed: a destination given a name
    no source has keeps its wire's last number until numbering gives it one.
  - **Copies, "Blank, type them"**: a copy of a locked tag gets none, locked (CR?); of a locked
    wire number none, locked ("blank": wirenums.sync leaves its group, its taps and a wire drawn
    on to it without; Wire.num_lock with no number); copied arrows and connectors lose their name
    and link (a source then takes its wire's number; the others show ?). In tags.retag_copies,
    which Copy, Ctrl+drag, Paste, Mirror, Array, Edit array, Duplicate sheet and the I/O list use.
    Saved circuits keep what was typed in them (keep_typed). Edit array keeps each copy's own
    wire number when it moves it, and array membership ignores wire numbers. Supersedes 0.25's
    "a lock on no tag gets one" (seed 4913): Make block tags what it places since then.
- 0.31.1 (owner, Nov 30 2026):
  - **Footprint label angles in the block** ("like a breaker. Breakers are mounted close to
    each other, so I want all of them to be vertical"): Block properties, Label lines, an
    Angle and Keep readable per line beside its size, kept with the block (BlockDef.label_rot,
    label_as_set). Decided here: the angle is turned from the footprint's own direction, as a
    copy's own Angle is (attr_rot "@KEY"), so a breaker placed at 90 keeps its tag along the
    part; 0 is "automatic" (read across, or upward on a part turned sideways, as before). A
    copy with a line turned on its own keeps it; typing the block's angle there follows the
    block again. Keep readable goes with the angle used (the copy's for its own, the block's
    for the block's); changing it on a copy that follows the block makes that line the copy's
    own at the block's angle. No speed line: one dict lookup per label line.
  - **No footprint needed on a symbol** (the owner): Block properties' tick box, kept with the
    block (BlockDef.no_fp). Decided here: a default the devices read, not a flag copied onto
    each at placing (every way a device is placed, pasted or made by a UDT gets it, with
    nothing written on them): a device without its own choice follows its symbol, ticked
    "1" or unticked "0" on its own (NO_FP) it keeps that; ticked again as its symbol says,
    its own is dropped. Devices placed before follow once the project's copy of the block
    changes (Yes to Block properties' update, or Update blocks from library), as any other
    change of a block. Shipped ticked: Motor, Motor 3-phase (JIC and IEC), and a new Local
    disconnect 3-pole (JIC; Local disconnector 3-pole, IEC) for the disconnect at the motor;
    the plain disconnects stay unticked (a main's or a UDT's disconnect is in the panel).
  - **Arrow name clash message** says what works: Source or Destination only when the
    connectors of that name are on the wire numbered so; with them on a third wire, or no
    wire numbered so, another name or those connectors renamed first. Found while doing it
    and fixed: answered Source or Destination with them on a third wire, the wire took the
    number and its source arrow kept its old name (the cross-reference path didn't run
    name_refused). Now refused with the message, nothing changed, as 0.31's long-battery
    sweep (seed 5482) decided for the same case on its branch.
  - **A strip's tag once over a group of its terminals** ("I'd like the group of four to only
    be labeled once on the footprint"; asked, "Tag once, numbers each"): stripgroups.py.
    Decided here: a group is two or more terminal footprints of one strip on one sheet,
    turned, flipped and scaled alike, their bodies' middles on one line (0.05") and butted
    (gap 0.1" at most: an end plate fits, an end stop ends it); only those showing the tag
    line count, and one turned off by hand doesn't split the row. Each shows its number; the
    first of the row also the strip's tag, centered over the row past the bodies' top edge, at
    the tag line's size and angle (block-level angle included). Kept on the terminals as
    attribute STRIPGRP ("1", the first "x,y" in its own coordinates), as xrefs' TAGLINK, worked
    out in the edit that changes their sheet (only the sheets it touched), so drawing, hit
    tests, print, PDF and DXF need nothing more. A project setting (Panel settings), on for new
    projects, off for those of before (opened as drawn). Speed: "speed budget (terminal strip
    groups)", 2,000 terminals placed, drawn, one moved out, all moved, undone.
  - **M12 connectors, A-coded 5-pin and D-coded 4-pin** (the owner, Nov 30 2026: a schematic
    symbol and face-view footprints, male and female, linked; first asked as an A-coded 4-pin,
    then 5-pin, as the owner's own drawing; then a D-coded 4-pin for Ethernet): connectors.py.
    Decided here: a symbol a coding (M12 connector 5-pin A-coded, M12 connector 4-pin D-coded;
    JIC/Wiring, offered in both standards as the drive terminals are; contacts a column 1/4"
    apart, wires on the left; the D-coded one shows each contact's signal), tag prefix X (the
    owner tags them X01; IEC 81346-2's class too), a footprint a coding and gender (M12
    A-coded 5-pin male / female, M12 D-coded 4-pin male / female; Generic/Connectors) and a
    generic part each (no maker or catalog number) tying the symbol to it; the coding in every
    name. Faces viewed from the mating side, key up, both codings: male 1 upper right, 2 upper
    left, 3 lower left, 4 lower right (counterclockwise), female the mirror image (clockwise,
    the owner's drawing); A-coded 5 in the middle, a round notch between 1 and 2; D-coded no
    middle contact, a wide key between 1 and 2 and a small one 106.5 degrees round, between 2
    and 3. Sources: Phoenix Contact 1422985, binder 763 and 876, Murrelektronik 7000-12041,
    7000-44511 and 7000-44851, Conec 43-03920 data sheets (IEC 61076-2-101 itself not read).
    Contacts on a 5 mm circle; nuts 14.8 mm (A) and 15.5 mm (D); the carrier (9 mm) and the
    keys' sizes drawn by eye. In the descriptions: A 1 BN, 2 WH, 3 BU, 4 BK, 5 GY (IEC
    60947-5-2; Amphenol LTW's cordsets), noting GN/YE on 5 on some (Phoenix, Murrelektronik);
    D 1 TD+, 2 RD+, 3 TD-, 4 RD- (a device's port; Murrelektronik's M12-to-RJ45 cable takes
    1, 2, 3, 4 to RJ45 1, 3, 2, 6) and PROFINET's 1 YE, 2 WH, 3 OG, 4 BU, other cordsets
    possibly otherwise. Not done: an A-coded 4-pin, M8, other codings (B, X, power codings).
  - **Terminals at a tee, footprints numbered along the rail** (the owner's 24 VDC
    distribution, a rail with drops, TB901/TB902; his three choices, Nov 30 2026):
    - *Auto-turn at a tee* (replaced in 0.31.7: the terminal goes centered on the junction,
      below). Decided here: a strip's terminal is a
      2-pin symbol with a TERM attribute (the JIC and IEC Terminal, or a block of your own so
      made); picked on or within its own length (1/16") of a point where wires leave three
      or more ways with at least one wire end there (a tee; a + of ends, as a dot marks it;
      two wires only crossing are no junction), it goes with a pin exactly on that junction
      (the pin it is held by; held by its middle, pin 1: the owner centered his on the tees
      of page 9 and they cut nothing) and points along the branch: the way out with no way straight
      across from it (the drop), or at a + the way nearest the cursor (a typed point: nearest
      the way it points now). A branch shorter than the terminal is left alone. Typed R, F or
      V before the click places it as turned (the override: in line in the rail at a tee).
      Only Insert: Move, Copy and Paste keep a terminal's angle. The preview shows it; the
      command line says it was turned.
    - *Number terminal footprints* (TERMNUM, NTF; Panel tab, Terminals; Sheets menu;
      fpnumber.py). Decided here: one strip per run (two tags selected: refused, said); its
      tag asked when none has one; numbered already: Renumber or Skip asked, Enter Skip (no
      work lost); the first number: Enter the lowest no other footprint of the strip has, or
      typed; numbers another footprint of the strip has passed over (never two alike). Order:
      along each rail by the rail point (rightward on a rail more across than up and down,
      downward otherwise, whichever end it was drawn from); rails in reading order of their
      first end (top to bottom, then left to right); footprints on no rail after, left to
      right if they spread wider than tall, else top to bottom. Linking as typing TB1-4 at
      Insert does (the strip symbol's id and tag when there is one, else the tag alone);
      footprints on top of each other said (the owner's page 1 has two such pairs in TB901).
      Speed: "speed budget (numbering terminal footprints)", 1,000 on 20 rails < 1 s.
    - *A pinless terminal footprint said* (panelwiring.pinless_note): when one becomes a
      strip's terminal (Terminal number typed in its attributes window or the Properties
      panel, placed as TB1-4, or numbered), once per block per session (kept in memory, not
      the project), naming the block and the fix (Edit block..., Add pin 1 and 2, Save block).
    - *A strip's tag and number typed as a terminal's Tag* (D, the owner typed TB901-1 as
      each terminal's tag on page 9 and TB901-24 as footprints' and got a strip per
      terminal): in the attributes window, the Properties panel and Insert's "which strip /
      which terminal" prompt, a Tag typed as TB901-1 on a terminal (a symbol with TERM) or a
      terminal block footprint is strip TB901, terminal 1 (linked to the Terminal strip TB901
      when there is one); only when the part after the last dash is digits and no device has
      the whole tag; also one tagged so before, when its attributes are applied again
      (OK in its window: decided here, so the owner's page 9 converts by double-click). A number already on the strip is
      taken as the Terminal number field takes it (the same number drawn twice is one
      terminal: strips.py; nothing refused).
    - *Update numbers converts them* (the owner: "YES, Update numbers should offer to
      convert"): with Device tags ticked, terminals and terminal block footprints tagged
      TB901-1 with no TERM, in the whole project whatever sheets are picked (decided here:
      they are mis-typed tags, not numbering), asked once (Yes to start); Yes converts them
      in the update's own Undo step, a number already on its strip for another terminal of
      the same kind (schematic, or footprint on a panel sheet; of two footprints tagged
      alike, the second) left as it is and named on the command line; No leaves them.
      Renumber sheet doesn't ask (decided here: one click, no window; it doesn't share Update
      numbers' path). fpnumber.dashed / convert_dashed.
- 0.31.7 (owner, Dec 1 2026: "terminals at junctions, plus two fixes (one release)"; his
  answers the same day):
  - **A terminal on a junction** (replaces 0.31.1's *Auto-turn at a tee* above): a strip's
    terminal picked on or within its length of a junction (a tee, a + joined with a dot) goes
    with its middle (halfway between its two pins: the circle) exactly on it, turned along the
    run (R, F, V first: as turned, still centered), cutting nothing (wires.break_under skips
    it, so Move, Copy and Paste onto a junction cut nothing either). Worked out from the
    drawing, never stored (wires.on_junction): its dot isn't drawn (wires.junctions), every
    wire there lands on it. The wires still meet, so numbering is as before: the branch keeps
    10004-1. A terminal dropped on a plain wire cuts it, in line, as before.
  - *Sides* (answered "Run in, branch out"): the run (the way straight through) is the
    internal side, on the first pin as drawn; the branch the external side, whatever the
    locations. At a + the straight pair whose lowest wire number comes first is the run.
    Decided here: the branch side goes to what the branch itself reaches (its group with taps
    kept apart), the run side to the whole wire as any terminal on a tapped wire; the
    terminal itself is never its own landing. The device wiring list follows the same rule.
  - *Jumpered* (answered "Strip and plan"): terminals of one strip on junctions of one wire
    net are bridged by a jumper worked out from the drawing (strips.find), merged with the
    jumpers kept; Remove jumper can't take it away while they sit there. Terminal count: a
    tapped wire with terminals on its junctions counts those, one jumper fewer, instead of
    one per tap (reports._placed_on_junctions).
  - **Terminals on junctions** (TERMJ, TJ; Sheets menu, Schematic tab: On the wire;
    junction_terms.py). Scope (the owner: no whole-project option, "not every tap is a
    terminal"): on the sheet shown, the junctions the selected wires branch off from
    (selecting the run gives none); with L, sheets ticked in a list and wire numbers typed
    (answered "Wire numbers I type"): every junction on those numbers and their taps. Order
    (answered "Along each bus"): sheets in order, buses by their lowest wire number, along
    each from its start (its end on a pin of a symbol that isn't a terminal; else the bus's
    own first end top to bottom, left to right), by distance along the wires. Strip tag typed
    (the project's strips as buttons), first number Enter for the lowest free or typed,
    passing over numbers the strip has; one Undo step.
  - **Trim stops short of a wire it only crossed**: Trim and Trim wire cut where a wire only
    crossed another (no wire end, no pin there) end the piece half a jump (crossings.SIZE,
    1/16" on paper) short of it, farther at a slant or a touching bend, never past the next
    pin or junction (wires.stop_short); a junction or pin keeps the end on it. Battery check
    "a trimmed wire doesn't join a wire it only crossed".
  - **A placed footprint's catalog number** (the owner: "find out why ... and fix it"): the
    cause was the project's copy of the block holding the catalog number (Block properties)
    while Insert read the library's. Decided by the owner: linked to a device with another
    catalog number, the device's is kept and the command line warns; MFR and DESC carried
    from the block too. Decided here: the device's manufacturer goes with its number (or
    none), never the footprint's beside it; only Insert does this (the attributes window,
    where a number may be typed in the same edit, and a strip's terminal block, whose
    strip's number isn't the block's, keep linking as before).
  - **Belongs to** shows its default as AutoCAD does, `Belongs to <on its own>`, with an On
    its own button first (the nearest device first in the brackets read as the default).
    Since 0.36.9 it offers the nearest device with no contact of that kind yet (the owner,
    Dec 10 2026: "It needs to ask me the nearest untaken option"); when every one has one,
    the nearest. Decided here: "taken" means a contact of the same kind (NO, NC), as a relay
    with an NO contact still has room for its NC.
  - **Copied terminals numbered** (0.36.9; the owner, Dec 10 2026: "When I copy and paste a
    tb, it doesn't automatically give me a terminal number"): a terminal known only by its
    strip's tag takes that strip's lowest free numbers when copied or pasted, as one linked
    to a strip already did. Not found: the crash the owner saw assigning a duplicate terminal
    number in the Properties panel and taking the next free one (tried there, in the
    double-click window and on the command line, on the owner's project: no crash here). The
    panel now asks before the step starts, and a crash log (`crashlog.py`) names what a crash
    was doing at the next start; if it happens again, ask for crash-last.log.
  - **Footprints placed before their device** (0.36.9; the owner, Dec 10 2026, FU908 to
    FU911 losing their rating): a footprint of its own becomes the device's once one has its
    tag (only when exactly one footprint and one device share it, the device with no
    footprint), also on opening a project (said, one Undo). Approved by the owner: "Yes
    absolutely".
  - **A PLC module's footprint asks for its slot** (0.36.9; the owner, Dec 10 2026): the
    module's SLOT, the next free one offered. Decided here: it is the schematic module's SLOT
    (one value, what the addresses use), not a separate slot on the footprint.
  - **Number tags automatically** (0.36.10; the owner, Dec 10 2026: "tag names need to auto
    create just like wire numbers"; answers: both a new device tagged in order and the tags
    following moves; a Project properties setting, on for new projects): after every change
    each page's unlocked tags are in its numbering order, as Renumber sheet gives them. Off for
    a project from before and for templates (their own setting; tick it in the template).
    Decided here: with it on, changing the symbol standard gives the new letters without
    asking (the next edit to a page would give them anyway); the numbering order, a project
    setting or the title block changed renumber every page.
  - **A symbol with no tag prefix asks once** (0.36.10; the owner: "Ask once, remember it"):
    the prefix kept in the project's copy of the block.
  - **Belongs to lists each device's contacts** (0.36.10; the owner: "how bout giving me a
    list of contacts to choose from"): NO and NC with their pins and places.
  - **A copy lying along a wire is refused** (0.36.10; the owner: "Refuse and say why"):
    Copy, Paste and Ctrl+drag refuse a copy whose wire would lie on another wire for part of
    its length (two wires drawn as one), and say where. Paste in place onto its own sheet is
    refused for that reason too.
  - **PLC address wire numbers show their page** (0.36.10; the owner, Dec 11 2026: "some way
    of knowing what page it was on"): 6-O:7/4, the page of the module's point in front, as
    part of the number (the owner first liked it but worried it read as slot 6, then chose
    it: "6- in front of the wire number"); a setting, on to start. **An analog channel's V
    and I** (the owner: "Letters V and I"): with both its voltage and current terminals
    wired, O:7/4V and O:7/4I; a return (RTN) keeps a page number ("just give it a normal
    wire number").
  - Not done (the owner: "No, schematic only"): a PLC module's slot on its footprint's label.
  - **Updates standard 2.0** (0.36.10; the owner, Dec 10 2026, Kanzonas-Site's
    updates/SPEC.md): checks only at the first start of the day and at 8 AM; a failed
    automatic check says so in the status bar with Try again. update_schedule.py is the
    site's, copied unchanged (UPDATES_SOURCE.txt); change it there.
  - **Gauge in its label, per wire** (0.36.11; the owner, Dec 11 2026: "I can turn off color
    in a wire's label individually but not gauge size"): Properties panel, As its layer /
    Shown / Off, beside Color in its label. Off shows the color alone if that's shown. No
    command of its own (Wire color label has one); add one if asked.
  - **A bus stretched on through a terminal's pin** (0.36.11, the owner: "so I can continue my
    bus to be able to tap wires off of it"): strip terminals only, the end dragged straight on
    past the pin it lands on; the run feeds the terminal as on a junction. The Wire command
    still refuses drawing through a pin (start the bus at the pin and stretch it instead).
  - **Gauge labels on the page** (0.36.11, the owner: "It should treat inside the title block
    as page bounds"): a label's spot must lie inside the zone frame (inside the border and its
    zone letters) and off the corner title block; where no spot there is free, the first one
    on the page is used, and only with none on the page one off it.
  - **Bus: Vertical (V) / Horizontal (H)** (0.36.11, the owner: "For bus wiring starting from
    nowhere, I want to be able to specify whether it runs vertically or horizontally"): for the
    next leg only (typed before the start: the first), up or down or across toward the pointer's
    side; ignored for a first leg off pins or wires, which leaves them square.
  - **Command line: Enter runs the row highlighted** (0.36.11, the owner: "whichever option in
    the drop down that is highlighted needs to be able to press enter to select it"): a change
    to Kanzonas-Site's help/SPEC.md rule (Enter ran a row only after Up or Down), passed to
    that session; a short or whole name typed exactly is the first row; Space still only after
    Up or Down; with no list, the sure-match rule as before. KanzonasPDF's CAD command line
    follows the same spec: its own session decides.
  - **Stretch leaves a symbol the window only partly takes** (0.36.11, the owner: "it's moving
    cr1601 with it"): a departure from AutoCAD's STRETCH, which moves a block whose insertion
    point is in the window (a symbol's is its middle). Texts and circles still go by theirs.
  - **A wire leaving a terminal chooses its numbering** (0.36.12, the owner, Dec 11 2026, a
    photo of 9016-1 off TB903-1: "Shouldn't I be able to select if I want this as a new wire
    number or to be -1?"; asked, yes to a choice per wire): the Wire number window's Leaving
    (as the project, from the terminal, a new number of its own), kept on the wire
    (`Wire.from_term`, `own_num`). A wire given its own number neither feeds the terminal nor
    takes from it (my call: chosen on the feeding wire, the other side isn't numbered from it).
  - **Jumpered terminals count off their feeder** (0.36.12, the owner, Dec 11 2026: "The ones
    that need to have the -1, -2, etc are the ones that are jumpered together to make a bus";
    single terminals, even two to four side by side for a motor, give numbers of their own;
    asked: automatic plus a setting per terminal, counted 2011-1, -2, -3). The default for new
    projects; existing projects keep their setting. A terminal's own setting: the Properties
    panel's Wires leaving it. My calls: a terminal on a junction in this mode still numbers
    its branch as a tap (6017-1 off the run), and a wire asking From the terminal on a jumper
    gets the feeder's and its terminal's number.
  - **Typing goes to the command line** (0.36.13, the owner, Dec 11 2026: "whenever I type, as
    long as a different text box is not focused on, I want typing to go to the command line";
    asked: Enter, Space and Esc too; arrows and Delete stay with the panel):
    `typing_focus.TypingToCommandLine`, an application event filter.
  - **A symbol moved onto another wire detaches** (0.36.13, the owner: "if I try to move
    schematic symbols to a different wire, it doesn't detach from the wire. I have to cut and
    paste"; asked: only when it lands on a wire, in empty space its wires follow as before):
    the old wire healed (`wires.detach`), the new one cut, by Move and by a drag.
  - **Bare taps** (0.36.13, the owner: taps "should really only be for distribution blocks.
    Otherwise, it should always be a terminal block or some sort of device"; asked: both, an
    offer while drawing and a Check project warning): a tee with no pin there
    (`wires.bare_taps`); a wire on a distribution block's pin is no tap. Enter puts a terminal
    of the strip used last (else the first, else TB1); turning the check off turns the offer
    off (my call: one switch for both).
  - **A paired arrow's Comes from / Goes to shown** (0.36.13, the owner: "I need to be able to
    show this location description"): on a line of its own under the arrow's place.
  - **Snaps reach what is being drawn** (0.36.13, the owner: "When I'm making a dashed polygon,
    it doesn't snap to itself or do apparent intersections"): `Command.drawn()`, the corners
    and sides clicked so far, for Dashed polygon and Polyline (Line commits each side already).
  - **A terminal's Tag in the Properties panel** (0.36.13, the owner: "I need to mass change
    the TB, and I can only double click on each one"; asked, yes): a strip's tag typed moves
    every selected terminal to it. My call: each keeps its number unless that strip has it,
    then the strip's lowest free one (renumbering them all would undo numbers chosen).
  - **Ctrl+Enter presses OK** in any dialog (0.36.13, the owner: "the same way it is done with
    KanzonasPDF"): its default button, else its button box's OK (`dialog_keys`). KanzonasPDF
    has it in its text windows only; here it is every dialog (my call: what was asked for).
  - **Groups** (0.37, the owner, Dec 11 2026: "add the ability to group objects"; asked: as
    AutoCAD's GROUP): GROUP and UNGROUP (`groups.py`, `Entity.group`), a click or window
    taking the whole group, **Pick groups whole** (Ctrl+Shift+A, as AutoCAD's group selection
    toggle) to pick one. My calls: a copy is a group of its own (each Array copy its own),
    Offset's copy none; Trim's pieces stay in the group; an object on a layer off or locked
    isn't picked with its group; groups go out to DXF as AutoCAD groups and come back in.
  - **Jumpers** (0.37, the owner: "a jumper maker (panel drawing), similar to the way din rail
    and wire duct works... all I'm using for the jumper is a rectangle and a hatch"; asked: a
    bar with a hatch, on the bill of materials with its pole count): `model.Jumper`, JUMPER.
    My calls: picked from the first pole's center to the last's (the count rounded), 5.2 mm
    pitch to start (a common terminal block width); listed by catalog number, without one by
    poles and pitch; not on Panel materials (bought whole, not cut from stock). Unsourced, as
    I told the owner: jumpers are catalog parts in fixed pole counts in other ECAD programs.
  - **Layers listed alphabetically** (0.37, the owner, Dec 12 2026: "make layers sort
    alphabetically"; they were in the order made): every list (`wirelayers.names`,
    `layer_key`). My call: numbers by value (WIRE 2 before WIRE 10), letters ignoring case.
  - **A terminal's number off its tag line** (0.37, the owner: "I just don't need a single
    level to have a -1 on the label"; asked: a tick of its own, off): a terminal block
    footprint placed has "TERM" in its hidden attributes; the tick is in its window and the
    Properties panel. My call: footprints placed before 0.37 keep TB1-4 (nothing changes on
    an open drawing by itself); a strip group shows numbers alone as before.
  - **Any attribute of a symbol shown under its tag** (0.37, the owner: "allow me to display
    the other attributes as needed"; asked: lines under the tag) and **Joined lines on
    symbols** (asked: as footprints, IP = {IPNET}.{IPHOST}): `Insert.extra_keys`, kept in
    `Insert.label`, unticked to start; each line has a grip.
  - **Numbering line by line** (0.37.5, the owner, Dec 12 2026: "Just change it ... give a big
    warning that it may change tag numbers"): Across, then down goes by height, then from the
    left, zones not counted, as AutoCAD Electrical's "Left to right, moving down"; Down, then
    across down each ladder rung by rung, then the next (asked: "However Autocad electrical
    does it"). For every project; the release notes warn at the top and bottom.
  - **Symbol attributes paper-sized** (0.37.4, the owner, Dec 12 2026, asked about the block
    editor's 0.06 shown as "0.03 block" on a page at 1:2: "Both (C)"): a symbol's attributes
    print at their block's size on any sheet scale, as its tag does (one from a DXF keeps its
    drawn size), and the Properties panel's blank sizes say whose they are ("0.06, the
    block's").
  - **Manual by rule 7** (0.37.15, Kanzonas-Site's help template, the owner, Dec 12 2026: one
    thought per paragraph, skimmable): every block `help/try_window.py` listed with a bold
    lead-in in its middle is split; the window is template 3.0.4.
  - **Edit commands let go** (0.37.2, the owner, Dec 12 2026: Copy first, "after copying, the
    object being copied needs to get unselected automatically"; asked whether the others should
    too: "Yes, all of them"): Move, Copy, Rotate, Scale, Mirror and Array end with nothing
    selected, as AutoCAD does (by Enter or Esc); Stretch and Offset already started with
    nothing selected.
  - **Wire numbers in line** (0.37.14, the owner, Dec 12 2026: as AutoCAD Electrical's
    in-line wire numbers): Project properties, Schematic, Wire numbers placed (Above the wire
    to start, or In line); a sheet's own and a wire's own; in line, a gap round the number,
    drawn, printed and cut in a DXF.
  - **Scoot moves wire numbers** (0.37.18; Benji, Dec 14 2026; the owner: "just make it so
    the current scoot can also do the wire label"): a number slides along its own wire, as a
    gauge label does; R puts the program's back. Wire number label clicked where the number
    already shows moves a hand-placed one there or adds nothing (Benji's stacked copies).
  - **Cable marks** (0.38; the owner, Dec 15 2026: "How can I mark a cable if I don't use a
    fan in?", a 480V circuit from a terminal block in the MCP to a disconnect and motor in the
    field, run as one 4-conductor cable; then "if the cable is on the same page, I only need
    it to be marked on one end, unless it's a really long cable on the page"): CABLEMARK draws
    a line across the wires with the cable's name and type; one mark names every wire it
    crosses, marks of one name are one cable. The pull list names those conductors by it, the
    bill of materials lists the cables by type (a count: lengths aren't drawn), Check project
    lists a mark crossing no wire. Not yet: the fan cables on the bill of materials too.
  - **Joined lines fixed and placed** (0.37.19; the owner's PLC, Dec 15 2026: "I put the IP1
    and IP2 in the joined lines section exactly and it didn't take", and its two addresses not
    centered on each other): a symbol's Joined lines kept by Block properties; a joined line
    can have a spot of its own in its block (Add attribute with its name), drawn whole and
    centered there; shown on a symbol, its parts aren't drawn too; a network typed with its
    dot gives one dot; Add attribute refuses a pattern as a name; the manual in steps.
  - **A cable marker's Cable typed** (0.37.19; the owner: "I still wasn't able to change the
    cable number"): in the Properties panel and the marker's window; its name follows.
  - **Text heights** (0.38.1; the owner, Dec 15 2026: "I want to be able to see and also edit
    both, and then when I edit one, the other one automatically converts"; "Properties, sheet
    overidable, and block overridable"): Height (printed) and Height (in the drawing), linked;
    Text when the scale changes for the project, a sheet, a block and an object, the most
    particular winning; wire label heights per sheet; a copy placed after a scale change sized
    as the copies already there; older projects' tags sized in the drawing asked about once.
  - **Layers' Where used and a new revision highlighted** (0.38.2; the owner, Dec 15 2026:
    "I have a layer that's used somewhere but I can't find it"; "the first time a document
    prints after updating the revision, can you highlight the revision in a new rotating
    color"; "Push the security update to 38.2 but don't do it by itself"): Layers..., Where
    used... (each sheet holding a layer's objects, with a count; Go selects them there); the
    revision cell highlighted on a sheet's first paper print at a new revision, five colors in
    turn, a project setting on for every project (the owner's choice), PDF files never (the
    owner's choice); ezdwg 0.24.0 (#282).
  - **Contact blocks on the bill of materials** (0.38.3; the owner, Dec 15 2026, after Benji's
    email about a 4-pole disconnect: "If I have an e-stop with multiple contact blocks attached
    to it, I need to know which ones I need to buy"): a contact with a catalog number is a part,
    grouped by catalog number with what it goes on (the owner's choice: both); Contacts in one
    part for blocks of two contacts; a contact block takes the last one's part; Check project
    lists blocks with none.
  - **Next, from Benji's email** (the owner, Dec 15 2026: "go ahead with the list... let's just
    get it done"), in this order:
    1. **Add part** (0.39, done: the Extra parts table in the attributes window and the Part
       window, ADDPARTS/ADDON, Insert offering the device, the bill of materials and Check
       project): extra parts on a device, a row each (catalog number, quantity), in
       the window where its part is picked, kept simple ("AutoCAD Electrical ... has a really
       big learning curve ... How do we make this intuitive?"); an extra part may have a
       footprint, placed on the panel under the device's tag (Benji's 194R-30-NJ 4th pole);
       the rest not drawn (handle, shaft, terminal shields). Both ways the owner named: a
       4-pole symbol with two footprints, or the add-on drawn as a contact of DS1.
    2. **Layers kept inside blocks** (0.38.4; Benji's non-printing Airgaps layer, the
       manufacturer's clearances): a block's pieces on a named layer keep it, in every copy,
       the block editor and DXF; the layer comes into the project with the block, and the
       per-layer Print switch then hides it from prints. Layer 0 pieces still take the copy's.
    3. **Import layers from another project or template** (0.38.4; the owner: wire layers made
       in one project wanted in every new one; AutoCAD Electrical's wire type Import): Layers...
       (and Wire layers) Import..., a list of the file's layers ticked to bring in, new or
       different here, a layer's On and Locked kept as this project has them, one Undo step.
  - **Attribute lines spread as they grow** (0.39.1; the owner's MTR201 at 1:2, Dec 2026:
    0.75HP, 460VAC and 1.6FLA printed over each other): lines one under another, closer than
    1.2 times their height, are spaced apart by as much as their text grew for the sheet's
    scale or a copy's own size, the line nearest the symbol kept; lines spaced apart at their
    drawn size are left. Decided here, not asked: the spacing follows the growth (as text
    placed at the bigger scale would be), rather than a fixed gap.
  - **End plates and end stops aren't terminals** (0.39.3; the owner, Dec 17 2026: "End stops
    and end plates should definitely not count as terminals"): an end piece, by its name or
    description, takes no terminal number and is no device's, unless its block has a Terminal
    number attribute of its own. One placed before loses the strip's tag and number when its
    project is opened (0.39.4; the owner, Dec 17 2026: "end plates should lose their old strip
    tag"), its own part kept.
  - **The battery deletes each section's leftover windows** (0.39.4; the owner, Dec 17 2026),
    so its speed checks measure the app, not 150 windows left by earlier sections; the 8 s
    budget is unchanged. Its check that a closed window is let go found the light/dark signal
    holding every window closed (fixed).
  - **DIN rail hidden behind parts** (0.39.8; Benji, Dec 18 2026, his wipeouts under devices;
    the owner: "I love the idea of hiding the din rail"): a rail is drawn only outside each
    footprint's outline (its lines on layers that print, so a non-printing Airgaps layer
    doesn't hide it). Decided here, not asked: a switch per rail (Hidden behind parts), on for
    new rails, off for rails drawn before; the outline is the hull of the part's lines.
  - **Edit part...** (0.39.7; Benji, Dec 18 2026: "after I make a part, I don't see any way to
    edit it"): a button on the library's Parts tab and a right-click menu on a part (Insert,
    Edit part..., New part..., Delete). Next from the same email, after the DIN rail hidden
    behind parts (0.39.8, above): torque specs (0.40, below).
  - **Torque specs** (0.40; Benji, Dec 18 2026; the owner: kept with the part as the master,
    overridable on a device, every unit shown and worked out from whichever was typed; Dec 19:
    "just do the whole thing as best we can", the report like the table of contents and bill
    of materials). Rows per part (terminals, value or range, note for a wire size or ferrule),
    N·m and lb-in, copied to devices, Use the part's to undo an override, a Torque
    specifications report and report sheet. Not asked yet, open to change once Benji answers:
    whether a spec should follow wire size by itself (now a row per size, by hand), other
    units (lb-ft, kgf·cm), and whether the report sheet should keep itself up to date as the
    bill of materials does (now: Update report sheets).
  - **A dragged line stays where it is dropped** (0.39.2, found by the ultra battery): a
    place keeps how much its text had grown when it was dropped, and spreads only with growth
    after that. An unnamed marker stays unnamed when it follows its jacket.
  - **Markers follow their jacket's cable** (0.39.1; the owner's CABLE4 markers under a CABLE5
    jacket): a marker whose line goes into a jacket always carries its cable, put right in the
    step that changes it and on opening an older project. Decided here, not asked: a marker's
    Cable typed while it is in a jacket renames the jacket's (the whole cable), rather than
    being refused or put back, keeping the owner's Dec 15 ask that it can be typed.

- Roman pages by kind (owner, Dec 2 2026): Project properties, General, **Page numbers i, ii,
  iii...**: a tick each for Panel, Report and Other sheets (the panel tick moved here from the
  Panel tab), all one Roman sequence with the table of contents; each sheet can override in Sheet
  properties (As the project / i, ii, iii / 1, 2, 3). The owner chose ticks per kind, then asked
  for the per-sheet override.
- 0.31.10 (owner, Dec 1 2026): **Panel pages numbered apart** (Project properties, Panel:
  `panel_roman`, off by default). Decided here: the panel sheets count among themselves in
  lowercase Roman numerals, every other kind (schematic, report, other) among themselves in
  digits; a typed page number wins; the title block's {Sheets} counts every sheet (0.31.8's
  {Last sheet} gives "12 OF 40"); wire numbers and tags on a panel page carry its Roman page (ii01,
  CRii01), read back in either case. The owner asked to be asked where the panel pages go in
  the printed set if it mattered: it doesn't for the numbers (each kind counts only itself),
  so printing and the PDF keep the Sheets panel's order, wherever he puts them.
- 0.37.18 (owner, Dec 14 2026: "should I do a rom num of last sheet rom num AND a sheet of
  last sheet?"; recommended one count a numbering, "Yes, add the Last page field"): the title
  block's {Last page}, the last page numbered as the sheet it is on (Roman among the Roman
  pages, digits among the others): "SHEET ii OF iii" on the front pages, "SHEET 12 OF 40" on
  the drawings, one title block for both.

- 0.31.11 (owner, Dec 1 2026): **Table of contents** (Report sheet...). His answers: a lowercase
  Roman page number, first or second in the set; page, title, revision; kept up to date by
  itself. Decided here: contents pages and Roman panel pages are one Roman sequence (two
  pages can't both be i); made at the front, staying where it is moved; drawn again in every
  edit that changes sheets, fields, revisions or settings (a row a sheet: cheap), taking only
  its own table away.
  0.37.10 (the owner, Dec 13 2026: "It is hard to see if I have the entire set of drawings
  bound on the left. There is also a lot of wasted space"): every report sheet's table
  centered, 1" clear of the left side for binding, and a one-page table drawn bigger to fill
  its page (the owner chose that over centering only or a margin only).

- 0.31.16 (owner, Dec 2 2026): **The light of an illuminated pushbutton** ("how do I link LT1001
  to the E-Stop PB?", then "add the illuminated pushbutton lamp as its own release"). A child
  kind of its own, contact type Lamp (`LAMP`), so it is listed under its pushbutton as LAMP
  10-D3 rather than as a contact; built in as Pushbutton lamp (JIC and IEC) and Pushbutton lamp
  with color letter, terminals X1 and X2. Decided here: no command to turn a placed pilot light
  into one (erase it and place the lamp at the same point: the pins line up); the bill of
  materials leaves it out, as it leaves out contact blocks (the pushbutton's part covers it).

- 0.31.16, with the lamp (owner, Dec 2 2026): **A PLC module with no SLOT is said on the command line** when
  I/O wire numbering is on and a wire lands on one of its points with no address
  (`wirenums.slotless`, `MainWindow._say_slotless`): his PLC1503 and PLC1504 had none, and a
  new wire there took a page number. Said once when it starts, as duplicates are; not marked
  on the drawing. Next, his order (Dec 2 2026): **Fan in/out** (0.31.18, below), then
  **jumpered terminal groups with holes** (0.32: a jumpered group is one point, holes
  per terminal set on the block, the source in the first hole: "We can default to the first
  hole").

- 0.31.18 (owner, Dec 2 2026): **Fan in/out** (FAN, fans.py): a cable's conductors fanned in at
  each end, one wire number through, as AutoCAD Electrical's fan-in/out markers. Decided here
  (defaults he was told, not asked one by one): a numbered marker on each wire's end (a
  connector named cable-number, so the two ends join as off-sheet connectors do), lines
  converging on the cable's point, the cable's name typed (a cable waiting for its other end
  offered, else the next free W<page>01), conductors matched by number across the two ends, no
  cross-reference text on the markers, and the cable's name as the pull list's cable for its
  conductors (over the run's typed one).

- 0.32 (owner, Dec 2 2026: "Do them all together, including jumpered terminal groups with
  holes... Just go with whatever you think is best"). **Jumpered terminal groups with holes**
  (holes.py): Holes per terminal on the block (2 when unset); a jumper's terminals one point,
  the source in the first hole of the first, once, the drops after it in strip order. Decided
  here: Terminals on junctions numbers drops by holes (one number drawn on up to its holes'
  junctions, not a duplicate); a wire that has the strip's terminals already starts its new
  drops on new terminals (their free holes not filled); Terminal count counts wires in holes
  (a change from one terminal a wire up to 0.31); holes shown only for jumpered terminals (a
  lone terminal as before); the footprint's pins are its holes in the block's order for the
  labels. With it: the Sheets panel's drag with a lock and several sheets at once, Scoot for
  gauge labels (the owner's yes), Project properties' size and column widths, the wire layer a
  sheet starts on (most wires by count: the owner's choice), and the Sheets menu split into
  Sheets, Project, Terminals and Reports (decided here).
- Asked after 0.32 (owner, Dec 3 2026): Bus off an IO-Link master's M12 pins (drawn in a
  square: Bus takes a row of pins evenly spaced); suggested drawing each port's pins in a row,
  or Bus and Fan in/out from pins in any arrangement as a release of its own. The owner: "can
  you not make the m12 connection work? It would be a prime candidate for fan in/fan out".
  Done in 0.32.1: Fan in/out takes a click on a pin as its port's pins, each a short wire out
  from the port to its marker, numbered by the pin (fans.connector, fans.stubs). The master
  gets a tag prefix of its own (the owner: "Not pinned. Yes it needs a prefix", then "IOL is
  good"): IOL, the symbol's tag prefix in Block properties, set there by the owner (nothing
  in the program presets it). The taskbar
  icon missing when Update now starts the app again (only then): a fix of its own after
  0.32.1.
- 0.32.3 (owner, Dec 3 2026): fields in braces in any sheet's texts and multi-line notes ("Can
  fields be used outside of the title block?"; texts and notes only, the owner's choice), with
  the bill of materials kept up to date by itself ("can the bom
  update automatically, like the toc?"), tagged parts only, its Sheets column Roman pages
  first, report titles in title case, Zoom extents within the panels, grips on a multi-line
  text's box. Where a bill of materials goes: "Bom is Roman numerals so it doesn't matter.
  Let the user decide in project properties" (Report sheets, ticked under Page numbers i, ii, iii... in
  Project properties: Roman pages are counted apart, so a list growing a page renumbers none
  of the schematics; unticked by default). Fit on its pages (and the table of contents')
  measures only what else is drawn there (the owner chose to fix it with the bill of materials). The taskbar
  icon fix: KanzonasCAD only (the owner).
- 0.33 detail views (owner, Dec 4 2026: "Is there a way to be able to show a blowup "window"
  of a portion of a panel that will literally follow whatever its parent does?", then "Do all
  of your recommendations"). Decided: a detail on another sheet (the usual use) or the same
  one; a rectangle or a circle; a callout on the parent (its bubble: the letter over the
  detail's page, a dash on the same sheet) and the detail's title (DETAIL A, SCALE 2:1, FROM
  SHEET 4), both kept true by themselves, double-click one to go to the other; view-only (what
  it shows is drawn from the parent as it is now, never selected or counted in the bill of
  materials, tags or wire numbers); printed and in PDFs as drawn, in a DXF as plain lines.
  Decided here: the scale written is to real size; letters skip I, O and Q (read as 1, 0, O);
  erasing one half erases the other; copies of both are a new pair, one copied alone isn't
  made; turned or mirrored, a detail stays upright. After it, as one release: what is left
  unbuilt, with the taskbar icon fix.
- Fan in/out's lines (owner, Dec 4 2026, from a photo of an M12 port fanned out: "This looks
  cool but I don't get it", then "go at 45s and straights ... Once the wires come together,
  then it looks like one wire after that", "towards the center not outside", and of the
  options asked, B): the port's markers in a column on the cable's side, each pin's wire at
  45 degrees then straight to its marker, the far pins outside the near ones (none crossing
  the port or each other); the lines straight on, in at 45 degrees onto the line they come
  together on, then one line to the point (square into it when it is off to one side;
  straight lines only when there isn't room). fans.stubs, fans.routes. In the bundle after
  0.33. Asked too, the wire numbers on a port's short wires printed over each other (21003
  over 21004 in the photo), each put beside its marker instead: "Yes" (wirenums.labels: a wire
  ending on a fan marker shows its number just past the marker, over its line; fans.RUN made
  half an inch so the number fits before the lines turn). Same day, for 0.32.3: Move refuses
  leaving a wire's run through a pin ("B").
- Fan in/out's middle snap (0.37.6; owner, Dec 12 2026: "can the fan in/fan out be able to
  snap to the center point of the wires? Right now, I can't get it to snap in the very middle
  of the wires"): while it asks for the cable's point, the middle of the conductors' ends
  nearer the cursor is a Midpoint snap (fans.Middle through `FanCmd.drawn`), picked up for
  Extension like any midpoint. A cable as a part on the bill of materials was proposed the
  same day, waiting for the owner's choice.
- Fan in/out as a harness (0.37.6; owner, Dec 12 2026, the circle marker taken for a
  terminal, then a harness drawing: "the wires are kind of wavy going in, and then there's a
  rectangle with a hatch inside that looks like cable insulation, and then it would go to
  just one wire. Then I could either continue it on that sheet with the one wire to the fan
  out, or I could do a source arrow and go to another sheet"). Asked: curves, not the 45s of
  Dec 4 (A); the marker its number alone (A); cable arrows for the other sheet (A, next, as a
  release of its own: a cable isn't a wire, so the wire arrows don't fit); the jacket showing
  the cable's name and type (A). fans.routes, fans._curve, the Cable jacket symbol.
- Leaders and the dashed polygon (0.37.8; owner, Dec 13 2026: "I need to be able to add
  additional leaders, and I need to be able to wrap and justify the text. I would also like a
  middle grabber on the dashed polygon, instead of just corners"). Asked: Add leader as a
  command plus the right-click menu (A); "Width plus justify, plus wrapping of the words to
  the next line"; the middle grip moves the side, staying parallel (A).
- Schematic jumpers (next; owner, Dec 13 2026: "I need it to not have a wire number and
  signify that it's a jumper", then "Can you make me one like the din rail and panduit but
  this would be a schematic symbol"). Asked: a bar laid across a row of pins, drawn by two
  clicks and stretched by its grips like DIN rail, every pin it lands on one point with no
  wire number, "JMP" by it; and a jumper wire too (a Jumpers wire layer and a Jumper tick on a
  wire) for pins not in a row, labeled JMP, no number; both in the wiring list as JMP and on
  the bill of materials.
- Cable arrows and a jacket on each page (0.37.7; owner, Dec 13 2026, after carrying a
  cable to another sheet with plain arrows: "I want to be able to do source and destinations,
  but I also want the cable with Hatch in all the information on it ... I would like each
  page where the cable is on half one marker that tells me what type of cable it is").
  Asked: the jacket shows name, type and from/to locations ("The actual sheet location will
  be covered by the source of destination arrows"); one jacket per page; where it arrives,
  arrow, then jacket, then fan out. The plain wire arrows on a cable line still work, as the
  owner found; the cable arrows are named by the cable, not a wire number.
- A cable's two ends match (0.37.9; owner, Dec 13 2026, using 0.37.7: conductor numbers
  changed to letters at the source didn't follow at the destination, and "the cable inverted
  my wire numbers on the destination side. That is definitely not good"). Conductors are
  numbered as they read (top to bottom, or left to right for wires running up or down) at
  both ends, and a Conductor typed on one marker goes to its marker at the other end. A fan
  made before 0.37.9 keeps its markers' numbers: erase the far end's markers and lines and
  run Fan in/out there again. 0.37.11 (the owner, Dec 13 2026: "if I change conductors on the
  source cable, I still have to change them on the destination cable"): the second end fanned
  takes the first end's numbers (fans.other_end), so an end lettered before it is matched; it
  numbered 1, 2, 3 again, and a number changed at one end then had no partner to follow.
  0.37.12 (the owner's project): an end typed to match the other joins it (markers pair by
  name, and the typed ones kept theirs), and a project saved before is joined when opened,
  its joined wires numbered again from where the cable starts. Cut then Paste moves (names
  and typed tags kept; the owner cut and pasted three cables and they lost their names).
  0.37.16 (the owner, Dec 14 2026: "do the three smaller fixes"): a jacket's Cable renamed
  renames the cable (markers, jackets, arrows; on its sheet only when two cables share the
  name), Check project lists a name two cables share, and the Cross-reference box says when a
  wire goes into a cable.
- The cable as one object (next after 0.37.9; owner, Dec 13 2026: "can you make it so I can
  move the cable after it's created? ... Once it's created, it's just like a bunch of shapes.
  Shouldn't it be more like a block or grouped"). Asked: one live object (the curves, jacket
  and cable line; a click picks it all; grips on the jacket and the cable point redraw the
  curves, the line's end stretches it; moving the wires' ends re-routes the curves), not an
  automatic group. The markers stay on the wires (they aren't part of it; the curves are drawn
  from them). A new kind of object: battery step, mixed_project and a speed budget with it.
- Simplify (0.35; owner, Dec 8 2026: "when I pull drawings from manufacturers websites, some
  of their drawings have so much unneeded detail. I have to manually go in and delete lines and
  stuff"). Asked what goes: duplicates and overlaps, small details, inside detail (outline
  only); not text, dimensions and hatching on their own. Asked how it starts: a command, and
  offered after Import DXF or PDF ("Command + after import"). Decided here: a mounting hole is a
  circle near the outline's edge (its center within a quarter of the outline's short side),
  at most a quarter of that side across, with nothing drawn inside it; slots aren't found as
  holes yet. Several views in one selection each keep their own outline. Blocks and wires are
  never removed. simplify.py, commands.SimplifyCmd, dialogs.simplify_dialog.

## Owner's list after 0.21.4 (Nov 2026), in order
1. Ladder references (0.22, above).
2. Auto wire layer (0.22.1, above).
3. Cross-reference navigation, Trace (0.23, above; put ahead of terminal strips by the
   owner, Nov 23 2026: "very important").
4. Terminal strips (done in 0.27, below; was 0.24 until Import blocks from folder... took
   0.24, 0.25 until the Properties panel and Devices without a footprint took 0.25, then 0.26
   until the owner's handwritten list and the collector fix took 0.26, one release): strips,
   jumpers, a strip editor, a terminal plan report.
5. Panel wiring: done in 0.28 (below): a per-device wiring list (owner: yes); point-to-point
   as wire labels on the footprints' terminals, not a drawn diagram (see 0.22.1).
6. Saved circuits dropped in whole ("not a bad idea"), and more symbols and footprints (0.29):
   "lean heavy on the Allen Bradley stuff", and IEC symbols too (see 0.22.1). Templates
   library: not now.
   Done in 0.29 (decisions marked "decided here" are open to the owner's change):
   - **Saved circuits** (Library > Save circuit..., Insert circuit...): one file a circuit in
     the library's circuits folder, in either library as blocks and parts are, holding its
     objects around its base point and its own copies of their blocks and layers. Decided
     here: its picture is drawn from the circuit itself when the browser lists it, not kept as
     a picture file beside it (nothing to fall out of step when it is renamed, or synced
     half-way); its base point is clicked as Make block's is (Enter: the lower left corner);
     R and S (a typed scale) as it is placed, no flip (a flipped rung reads backwards). Placed,
     its devices take the sheet's lowest free tags (a locked tag kept), contacts whose device
     came with it link to the new copy, one whose device was left out is placed unlinked with
     its tag cleared (decided here: its old tag would link it to an unrelated device of the
     project), unlocked wire numbers go (the sheet numbers them), connectors and arrows get
     new names, the same within the circuit (decided here: a pair stays a pair; a lone one
     waits for its other end), one undo step. The owner confirmed (Nov 27 2026): a lone contact
     stays unlinked with its tag cleared.
   - **More symbols and footprints, leaning on Allen-Bradley**: symbols drawn here in the
     JIC style (motor protection circuit breaker, electronic overload and its NO contact,
     3-position selector and its contacts, pilot light with its color letter, PLC modules of
     ControlLogix, CompactLogix, Compact 5000 and POINT I/O drawn whole); built-in parts by
     catalog number (100-C, 140M, E300, 700-HA, 800F contact blocks, 1492-J, 1606-XLP,
     PowerFlex 525, the PLC modules, controllers and chassis), read-only as the built-in
     blocks are (a part of yours with the same id takes its place). Catalog numbers only
     where their numbering is sure (E300's depends on three modules: left blank);
     footprints only where none generic is near: PowerFlex 525 frames at Rockwell's
     published nominal sizes, the PLC modules and chassis as "(approximate)"; parts use the
     generic footprints otherwise (the owner confirmed all three, Nov 27 2026: as built).
     PLC modules' pins (the owner, Nov 27 2026: "Both"): named by Rockwell's terminal (screw)
     number as its wiring diagram prints it, the point beside it ("2  IN 0"), commons and
     supplies too, only from Rockwell's own document, its publication named
     (allen_bradley.TERMINALS); a module not confirmed stays by point. Wire numbers by
     address and Import I/O list read the point from the text beside the pin. Done (Nov 27
     2026): all 13 modules by their terminals, from Rockwell's installation instructions and
     user manuals read through mirror sites (each publication, edition, page and URL in
     allen_bradley.py). The owner's rules: pin name = the terminal number, the point beside
     it as Rockwell prints it; 1756, 1734 and 5069 by their printed numbers (5069 0-17; the
     5069-OB16's counted from the top); 1769, which prints none, by position 1-18 from the
     top, said so in the manual; a pin for every screw, NC / No Connect / Not used ones
     named so, none for the 1769-OF2's blacked-out positions; commons and supplies pins too.
     An analog channel's V and I terminals are both its point; the wiring list and terminal
     labels name the screw (PLC1:11). Footprints stay "(approximate)", no screw positions.
   - **IEC 60617 symbols as a project's symbol standard** (Project properties, Schematic:
     JIC/NFPA (US) or IEC 60617; every project from before and a new one JIC): a core set
     of 30 drawn here (coils, contacts and timed ones, pushbuttons, E-stop, selector, fuse,
     breaker, disconnector, thermal overload and its contact, lamp, motors 1~ and 3~,
     solenoid, transformer, 3-pole power devices, terminal, PE). Insert symbol offers the
     project's set in place of the other one's equivalents; the rest (PLC, drives,
     connectors) in both. Decided here: laid out for horizontal rungs as the JIC set; the
     symbols keep the JIC prefixes (CR, M, PB...), which say what kind of device each is to
     the program.
   - **IEC 81346-2 letter codes in an IEC project** (the owner, Nov 27 2026, into 0.29):
     tags made of the device's class letter instead of the US prefix (tags.prefix_for), by
     what it does (IEC 81346-2:2019 Table 1, from public summaries; the standard itself not
     read): K control and timing relays and PLC modules; Q contactors (coil and main
     contacts one device, one tag: 81346-2 puts power switching under Q, signal relays
     under K), breakers, motor protection breakers, disconnects; S pushbuttons, selectors,
     E-stops; F fuses and overload relays; P pilot lights; M motors and solenoids; T
     transformers, power supplies and drives; X terminal strips (X601) and distribution
     blocks. Decided here, open to the owner's change: limit, pressure, temperature and
     float switches B (81346-2: sensing a condition), not S as the owner's list had them;
     power supplies T (converting AC to DC), not G; PLC K, not A; drives T; solenoids M.
     Devices of one letter share its counts on a page; your own prefixes are kept. A tag of
     the other letters (the project's standard changed, No to retagging) is kept and follows
     its page until Renumber sheet; copies take the project's letters. No project from before had IEC
     symbols, so nothing is renumbered on open. The owner confirmed (Nov 27 2026): the
     letters as built (B for sensing switches, T for power supplies and drives, K for PLCs);
     terminal strips by page (X601, its terminals X601-1); switching the standard asks
     "Retag the unlocked devices with the <new> letters?" (Yes retags them all in the same
     Undo step, each keeping its page and count when free, contacts, terminals,
     cross-references and arrows following, locked tags never changed; No keeps them;
     Cancel cancels the whole Project properties change; not asked when there are none:
     tags.retag_letters, through Update numbers' fix_sheet); a device or contact with no tag
     yet shows the project's letter, K?, X?, Q? (BlockDef.tag_letter, set by the project).
     PLC modules' screw numbers: entered (allen_bradley.TERMINALS, above). Still to come: vertical (IEC-style,
     top-to-bottom) layouts, and IEC versions of the limit, pressure, temperature and float
     switches, the fused disconnect and starter combinations, drive terminals and the
     distribution blocks.
7. **UDTs** (0.30, the owner, Nov 26 2026; named "UDT" as in PLCs and Ignition, the owner's
   choice): a circuit type built on saved circuits, for example a whole motor circuit
   (disconnect, manual starter, VFD, terminal blocks, motor).
   - **Choices** (the manual starter swappable with fuses), **optional parts** that can be
     added or left out (line and load reactors), and **ratings** for every device.
   - Placed in any direction; its devices, wires and labels become ordinary objects with
     their own tags, wire numbers, cross-references and parts, "as if it was a bunch of
     individual parts like normal" (so reports, terminal strips and the battery see them as
     any other), tied together by a hidden group id.
   - Proposed (to confirm with the owner when it is started):
     - A placed UDT keeps its type and choices: select it, change a choice (fuses for the
       starter, add a load reactor) and it is rebuilt in place, devices that stay keeping
       their tags and wire numbers.
     - A device edited by hand inside one keeps the edit and the rebuild warns; Detach makes
       it plain parts.
     - A change to the type reaches placed ones only through a command (Update from type)
       that shows what will change first, not silently.
   - **Built-in UDTs and your own** (the owner, Nov 26 2026: "If I have two different
     style motor circuits, I would use two different UDTs"): a few UDTs come with the
     program, read-only as the built-in blocks and parts are (editing one saves your own
     copy); you make your own from a saved circuit and keep them in either library folder.
   - **Ratings are worked out automatically and can be overridden** (the owner: "I'm good
     with overridable auto calculations"): from the motor's HP and voltage, the full-load
     current from the NEC motor tables (430.247-430.250), then each device's rating from it
     by a rule the UDT holds (for example a dual-element fuse at a percent of the table
     current, per Table 430.52; the percent is the UDT's, editable, so a shop's own rule or
     a drive maker's fuse table can be used). Any device's rating can be typed over; an
     overridden one is kept through a rebuild and shown as overridden. Built-in tables are
     marked to check against the code edition in force.
   - Two phases: choices, optional parts and rebuild in place first; values and ratings
     second.
   - **Ratings per placed UDT, all of them only when asked** (the owner, Nov 26 2026:
     "ratings of the motor ckts should have the option of being applied to all instances but
     not by default, as most will have at minimum, subtle differences"): a placed UDT's
     values, rating rules and ratings are its own; UDT properties' "Apply these values and
     ratings to all ... other placed ..." (off to start) gives the others the same, showing
     what will change first, in one step, leaving their overridden ratings alone unless
     "Also replace the ratings overridden on those" is ticked too; a change to the UDT's
     rules or defaults reaches placed ones only through Update from UDT's "Also give them
     the UDT's values and rating rules" (off to start).
   Done in 0.30, both phases (the proposed points above taken as the design; decisions marked
   "decided here" are open to the owner's change):
   - A placed UDT is kept on its sheet with the sheet (Sheet.udts, as arrays are): its UDT
     (the sheet keeps its own copy, so the project opens the same anywhere), where it was
     put, its choices, values, rating rules, overridden ratings and which object plays each
     role. Decided here: kept on the sheet rather than a group id on each object, and a wire
     of it cut in two by a symbol dropped on it leaves the UDT (its pieces are plain wires).
   - Rebuilt in place (UDT properties...) in one step: what stays isn't touched (tags, wire
     numbers kept); what goes is erased; what comes is placed as a saved circuit is, linked
     to the devices that stayed. Decided here: the alternatives of a choice line up with the
     circuit's wires by their pins (the editor's Add alternative adds a short wire from each
     pin to where the first one's pin of that name was), and an optional part left out is
     bridged by straight wires from each pin to the pin across (L1 to T1). Moved or turned
     whole, it is rebuilt where most of its symbols say it now is.
   - Edited by hand (moved on its own, an attribute typed): decided here, where a rebuild
     would erase or replace it, it is left as it is and stops being the UDT's (never erased),
     and the window lists it before anything changes; erased by hand, not put back. A
     rating typed on the drawing is an override, not a hand edit.
   - Update from UDT... lists what will change first; each placed one keeps its own values
     and rules unless asked (above). Detach UDT makes plain parts.
   - Built-in UDTs: Motor circuit, VFD (disconnect, manual motor starter or fuses, line
     reactor optional, VFD, load reactor optional, terminals, motor) and Motor circuit,
     full-voltage starter (disconnect, fuses or breaker, contactor, overload, terminals,
     motor, and the coil and overload contact on a control rung); a Reactor 3-pole symbol
     drawn for them. Their reactors start left out, and the ribbon's labels are short
     (Insert UDT, Make UDT, UDT props, Update UDTs, Detach UDT): both kept as built (the
     owner, Nov 27 2026).
   - **The owner's answers (Nov 27 2026):**
     - "Copy/paste of a placed UDT makes a new instance": the same UDT type and the same
       ratings as the one copied, with its own new tags and wire numbers; Update UDTs and
       Apply to all treat it as any other. Done for Copy, Ctrl+C/Ctrl+V, paste in place
       (Enter), Ctrl+drag, Duplicate sheet and pasting into another sheet or project (the
       clipboard carries the placed UDT and its UDT: udts.copied, udts.adopt_copies): its
       choices, values, rating rules and overrides too; its contacts follow the copies of
       its devices (a plain copy's stay on the originals); its terminals take the next free
       numbers of their strip. Decided here: a copy is a new placed UDT when it holds all of
       the UDT's symbols (its wires left behind count as erased by hand, not put back); a
       copy of only some of them, Mirror and Array copies stay plain parts.
     - Insert UDT asks for the terminal strip of its terminals (the built-in motor circuits'
       field terminals): one of the project's strips, a new one, or none (TB?, X? in IEC,
       for later); on a strip they take its lowest free numbers (spares' too) in the UDT's
       order, linked to its Terminal strip symbol when it has one. The last choice is kept
       in the project's settings (udt_strip) and offered first. Decided here: a new strip's
       tag is made as a device's is (TB101 on page 1: the strip prefix, the page, the lowest
       free count), with no Terminal strip symbol placed.
     - In an IEC project each UDT device takes its IEC 60617 symbol where the project's set
       has one, else the JIC symbol (the drive, the manual motor starter, the reactors);
       tags take the project's letters (tags.prefix_for; a reactor R, added to
       IEC_LETTERS). Checked: every IEC stand-in of a built-in UDT's symbols (disconnector,
       fuses, breaker, contactor main contacts, thermal overload, motor, terminal, contactor
       coil, overload contact) has the same pin names in the same places as the JIC symbol,
       so nothing needed mapping; udts.swaps swaps only a symbol whose pins line up (one of
       your own that doesn't stays JIC). Decided here: done when it is placed (and by
       Update from UDT..., which brings one placed before the standard changed to the new
       symbols, keeping its tags), and the other way round in a JIC project.
   - Ratings (nec_tables.py): Tables 430.248 and 430.250 (the 2300 V and synchronous columns
     left out), 430.6(A)(1)'s voltage columns, Table 430.52's percents as where the built-in
     rules start (fuses 175 %, inverse-time breakers 250 %), 240.6(A)'s standard sizes, a
     disconnect at 115 % (430.110(A)) rounded up to a switch size (decided here: 30, 60,
     100, 200... A, the common safety switch sizes, not a table of the code); a manual
     starter, overload and reactors at the motor's FLA (typed, else the table's). Marked
     "check against the code edition in force". Not done: conductor sizes (Table 310.16 and
     its corrections need more than the motor's current to be right).

## The owner's order after 0.33 (Dec 5 2026)
Agreed by the owner after a review of their Full Pallet Conveyance project: "make design
mistakes hard to miss" before more drawing commands. Generic CAD commands only when a real
project needs one.
1. 0.33 detail views (released: 0.33, 0.33.1, 0.33.2).
2. Fan in/out redesign (branch claude/fan-right-angles): 45-degree and straight leads, outside
   the port's pins, toward the center, merging into one.
3. **Check project** (0.34, done: checks.py, checks_panel.py; the enclosure is the largest
   closed outline on a layer named PANEL, ENCLOSURE or BACKPANEL, the owner, Dec 6 2026): one command and a panel listing every problem found in the
   project, each an error, a warning or information, with its sheet, grid zone and the device,
   wire or net; a click on a line goes to it; each check can be turned off (kept in the
   project). First checks:
   - open wire ends, and wire ends stopping just short of a pin or wire without joining it;
   - duplicate tags, wire numbers, source arrows and terminal numbers (the red frames there
     today, listed);
   - cross-references to a coil, contact, source or destination that isn't in the project;
   - a device on the schematic with no footprint on a panel sheet, a footprint with no
     schematic device, a part on the bill of materials no device uses;
   - a device with no catalog number;
   - text that prints smaller than a minimum (0.08" to start, set per project), measured on
     paper at the sheet's scale;
   - panel sheets: footprints overlapping each other, and footprints outside the enclosure.
   With it: the XREFS layer's default color a dark teal instead of #00e5ff (too light on
   white paper; new projects only, Layers... changes an existing one's), and **Save a copy
   as...**.
   Problems can be marked OK in bulk (0.37.9, the owner, Dec 13 2026): Shift and Ctrl select
   rows, and the right-click menu marks them all in one step; the list keeps its place when
   it is made again (the owner: marking one down the list jumped back to the top).
4. Later, only as a check needs them: more of what a device is (pin roles such as supply,
   PE, safety channel), then checks built on them (safety channels, STO, missing PE).
   Not planned: heat load, duct fill and a catalog of part dimensions (a large database to
   keep up), automatic sheet layout (sheets are laid out on purpose).
5. Print Window cutting off what the preview shows: waiting for the owner's photos (printer,
   paper, Fit or not, PDF or paper only).
6. **Smaller PDFs: each footprint written once** (the owner, Dec 14 2026: "Put it on the
   roadmap"; done in 0.39.6, `pdf_forms`: a stand-in for the panel below, 649 KB to 123 KB.
   Decided here, not asked: symbols as well as footprints; only where it makes the file
   smaller; blocks with dashed pieces, or pieces in colors or on layers of their own, drawn
   copy by copy as before; a block's lines drawn after the other lines of their part of the
   sheet, which only changes which of two crossing lines is on top). The owner's 32-sheet project exports to 5.2 MB in 0.37.13, 4.4 MB
   of it pages 6 to 8 (the panel and its two detail views): every copy of a footprint is
   written out piece by piece (115 terminal blocks of 369 pieces, 22 drives of 636, two
   5069-IO of 3,806; about 260,000 segments on page 6). Measured: without its 356 large
   footprint copies the project is 0.43 MB, one copy of each of its 26 footprints 0.67 MB.
   The plan: draw each block once as a PDF form XObject and place it with a transform per
   copy, as the PDF already does with a picture (Qt can't: the PDF Qt writes is rewritten
   after, with pypdf, as pdf_links does). Expected 1 to 2.5 MB (an estimate). To work out:
   the drawing order (a footprint placed after the rest could cover something drawn over it),
   line widths at a detail view's scale (a copy per scale, or widths set per scale), colors
   and ByBlock pieces, line types, layers not printed, and a detail view's clip. Checked
   page by page against today's export (pixels, texts, links) and in the battery.
7. **Bold and italic texts and notes, the whole text** (the owner, Dec 14 2026: "Put both on
   the roadmap, whole text first"; done in 0.37.18). Before it a text kept its position, words,
   height, angle and alignment and a note also its width and attachment, with no font or
   style, and a DXF's notes came in as plain words (`fileio.py`, ezdxf's plain_text). The
   plan: Bold and Italic switches for a text or note in the Properties panel (a selection of
   several set at once), drawn on screen, printed, in the PDF and written to DXF (a text
   style per combination); a battery step that sets them through Properties, the kind in
   `mixed_project`, and a line in a speed budget (thousands drawn, zoomed, moved, undone).
8. **Bold and italic for part of a note** (done in 0.39.5). Words chosen in a note's edit box
   on the drawing made bold or italic (Ctrl+B, Ctrl+I, or B and I over the box). Decided here,
   not asked: kept beside the note's plain text as marks (start, end, style), not as AutoCAD's
   codes inside it, so fields, the checks and everything else reading a note's words read
   them as before; AutoCAD's codes are what DXF writes and reads. A change of the text carries
   the marks word by word (a word typed over a bold one is bold). Bold or Italic ticked in the
   Properties panel sets every word of the note. There's no Find and replace for drawing texts
   to carry them across.
9. **A long table of contents in columns** (the owner, Dec 14 2026: "If the TOC gets too long,
   instead of adding a new page, insert another column to the right", or turn the page to
   portrait; columns chosen: they hold more rows on the same sheet and keep the set's pages
   alike; done in 0.37.18): `report_sheets.pages(..., columns=True)`, for the table of
   contents only.
10. **Report windows wide enough for their columns, location names alike in any case** (the
   owner, Dec 14 2026; done in 0.37.18).

9. **Revision before printing** (the owner, Dec 14 2026; done in 0.37.17): Print and Export
   to PDF ask to update the revision and date when the drawing changed since the last print.
   With it, Project properties' Date became Revision date, and the title block fit check
   measures a detail view by its frame and title, not their one box.

## Next, in build order (each its own pull request with tests)
Owner, Nov 2026: "do it all", schematic work first (contacts linked to their coil,
cross-references, wire numbers, off-sheet connectors, more symbols), then the panel.
1. **Contacts linked to their coil, and cross-references** (0.5):
   - A contact (child symbol) belongs to a parent device through the parent's hidden id
     (attribute PARENT = the parent's DEV) and shows the parent's tag, following it when the
     parent is renumbered or retagged. Placing a contact asks for its parent: a list of the
     project's devices with the same prefix (nearest first), or a tag typed; a tag with no
     parent yet leaves the contact unlinked (flagged) until that parent exists.
   - **Schematic <-> panel links go through the device (tag + hidden id), not the part**: three
     contactors may share one catalog number. Links ignore scale and screen position.
   - Under a coil / operator: one line per contact with an NO or NC mark and its location
     (`6-D3`); next to each contact: its coil's location (`6-D1`). Each device's listing can be
     switched off, and each contact line on or off; spare contacts as hollow marks (a setting,
     off by default). Panel sheets too: footprint <-> device locations.
   - **Updated automatically** after every change (computed, never stored as text). Project
     setting "Update cross-references automatically" (on by default); per-sheet **Freeze
     cross-references** for issued sheets; a status bar warning "Cross-references out of date"
     and an **Update cross-references** command whenever anything is off or frozen.
   - Format follows the project's grid reference format and each sheet's zones.
2. **Wire numbers and off-sheet connectors** (0.6):
   - Source/destination arrows for a wire continuing on another sheet, linked in pairs, each
     showing the other's location (`7-A2`); the wire keeps its start sheet's number.
   - Wire numbers: page number + 3 digits (`6001`; 2 digits, `601`, in new projects since
     0.31, 3 or 4 when asked: Standing decisions); one number per connected group of
     wires, changing only through a device or terminal; after a distribution block the
     branches get A-Z suffixes (`6001A`...`AA`); a wire continuing to another sheet keeps the
     number of the sheet it starts on; sequence across-then-down or down-then-across per
     sheet; numbers stay stable once given; deleted numbers are reused; locking and Renumber
     sheet.
3. **More symbols**: 3-phase (3-pole breaker and disconnect, contactor power contacts, 3-pole
   overload, motor starter), VFD, power supply, PLC I/O (input/output points linked to a card
   like contacts to a coil), terminal strips (terminals sharing a strip tag), relay base.
4. **DWG import** built in, with **ezdwg** (MIT, reads R13-2018, i.e. every current AutoCAD
   file): opening or importing a `.dwg` works like DXF, nothing to install. The ODA File
   Converter, when installed, is only a fallback for a file ezdwg can't read. Fixes go in our
   import code first, upstream to ezdwg second; fork only if urgent (its core is Rust).
   **DWG round trip, AutoCAD Electrical style** (the owner, Dec 22 2026: "We need legitimate
   dwg Autocad electrical style full round trip functionality"), in three releases:
   - 0.41 (done): **Export to DWG**, a sheet or all of them, the drawing Export to DXF writes
     copied into a DWG by ezdwg's writer. AutoCAD 2000 format (AC1015): ezdwg 0.24 writes
     hatches, solids, pictures and dimensions only in it; colors not among AutoCAD's 255 go
     out as the nearest (the status bar counts them), and groups go out ungrouped (a box says
     so). The DWG reader learned what the writer keeps (block descriptions, pictures, text
     styles, line types and their scales, solid hatches' colors, angles without rounding
     noise), so a sheet out to DWG comes back as its DXF does (the battery's
     `op_export_dwg` and `files`). Not checked in AutoCAD itself yet: the owner's copy is
     needed for that.
   - 0.42: an **AutoCAD Electrical project** export: a folder with one DWG a sheet and a
     `.wdp` project file, each drawing carrying ACE's WD_M block (sheet values, wire number
     settings), symbols with ACE's attribute names (TAG1, DESC1-3, MFG, CAT, LOC, INST,
     XREF, TERM01...), wires on wire layers and wire numbers as ACE's wire number blocks, so
     ACE's project manager, reports and Surfer work on it.
   - 0.43: open an **AutoCAD Electrical project** (`.wdp`): every drawing as a sheet in
     order, ACE's symbols with their attributes as KanzonasCAD devices, contacts linked to
     their coils by tag, wire numbers kept.
   Needs from the owner: a small real ACE project (kept out of the repository) and someone
   to open the results in AutoCAD Electrical.
5. **Panel sheets and dimensions** (done by 0.12.6):
   - Panel geometry is always real-world inches, 1:1: a 3" contactor footprint is 3" in the
     data on every sheet, forever.
   - Each panel sheet has ONE visible scale (e.g. 1:4), a lens on the real-size layout. Named
     presets (architectural, engineering, metric: 1/4" = 1'-0", 1:10...), as in KanzonasPDF's
     sheet scales. Shown in the status bar; written into the title block as a field
     (`{Scale}`).
   - Text, tags, dimension numbers and cross-reference text keep a fixed paper height (1/8"
     to start) at any scale; a per-text height override as today.
   - Footprints are never scaled by hand on a panel sheet: Scale refuses them (with a
     message). Scale -> Reference stays the tool for bringing a vendor drawing to real size
     before it becomes a footprint.
   - Never show the word "annotative" or any per-object scale list.
   - Dimensions (linear, aligned, radius...) read the true geometry, so they're right at any
     scale.
   - **DIN rail and wire duct** (owner, Nov 2026), real size on panel sheets, drawn by two
     clicks and stretched by their end grips or a typed length (no fixed blocks):
     - DIN rail profiles: 35 x 7.5 mm (TS35/7.5) and 35 x 15 mm (TS35/15), plus 15 mm mini
       (TS15) and a custom width. Drawn as the rail outline with its slot line.
     - Wire duct (Panduit-style): width and depth from presets (1 x 2, 1 x 3, 1.5 x 3, 2 x 2,
       2 x 3, 2 x 4, 3 x 3, 3 x 4, 4 x 4 in, metric too) or typed. The depth isn't drawn in
       2D but is kept for the bill of materials. Drawn as the duct outline with its fingers
       side shown.
     - Each piece can carry a part (manufacturer, catalog number, stock length: rail 1 m or
       2 m, duct 6 ft to start). The bill of materials lists total length per size and part,
       the number of stock pieces it takes (rounded up) and each cut length.
     - Footprints onto rail (owner, Nov 2026; 0.12.6): placed, moved, copied or dragged, a
       footprint locks onto a rail's centerline by its rail point and slides along; near a
       neighbor on the rail it butts against it. Each footprint block may set its rail point
       (the middle of its clip) in Edit block; else the middle of its drawing. Saving a
       changed rail point (owner's choice, 30 Nov 2026) asks "N copies of ... sit on a DIN
       rail. Keep them on it?" after Yes to updating the copies: Yes moves each copy on a rail
       (any sheet) so its new rail point lands where its old one was, in the same step; No
       leaves them. Update blocks from library doesn't ask (it moves nothing).
6. **Part assignment** (wanted: the owner, Nov 2026): projects keep their own copies of the parts they use (as they do of
   blocks), so a part leaving the library never breaks a drawing.
   - Symbol, footprint and part stay three separate things; the symbol never knows the brand.
   - Draw with the generic symbol; assign a part now or later. The part picker is filtered to
     parts using the clicked symbol; a project default brand (e.g. Allen-Bradley) sorts first.
   - Bulk assign: select every contactor on the sheet, pick a part once.
   - Placing a device on a panel sheet pulls the footprint from its part. Panel insert can pick
     from the schematic's devices, so tag and cross-reference come along; the schematic side
     flags devices not yet placed on a panel (done in 0.25: Devices without a footprint).
7. **Library management**:
   - (wanted: the owner, Nov 2026) Right-click a placed symbol with a part -> "Save to library as part" (name defaults to
     the catalog number): writes symbol + footprint + part into the library.
   - Library browser: right-click Edit or Delete. Single delete asks once. Bulk delete asks
     once with the count ("Delete 14 parts?"); if some are used in the open project, ask
     separately ("2 of these are in your project. Delete those too?": No deletes only the
     unused ones). Deleting from the library never breaks placed symbols.
   - **Two library folders** (owner's choice, Nov 2026), each chosen freely: the setup
     suggests the first as a shared one in a cloud-synced folder (OneDrive / SharePoint /
     Teams, Google Drive, Dropbox: synced by their own apps, no sign-in inside KanzonasCAD)
     and the second as a personal one, but either can be anything (two local folders to keep
     two libraries apart is fine). Both are searched together; each item shows which library
     it's from; a name in both shows both; saving asks which one (remembering the last).
   - **One file per part** (not one parts.json), so two people adding parts at once don't
     make a sync conflict copy.
   - A folder KanzonasCAD can't write to (read-only share) is used read-only, and says so.
   - Changes made by others show up without reopening (the folders are watched; done in
     0.40.2, for Benji's team on SharePoint: the Library panel fills again, a changed block a
     project open uses is named on the command line, and opening a project names its blocks
     that differ from the library's); conflict copies left by a sync app ("parts (Keith's
     PC).json"...) are pointed out, not listed as parts.
   - Done in 0.36.3: "Update blocks from library" lists a project's blocks that differ from
     the library's (kind, copies, what differs) and updates only the ones ticked (0.12
     updates the open project's copies right after a block is changed; other projects keep
     theirs until then).
8. **Reports**: cables between locations (done in 0.15: the owner's "what cables need to be
   pulled between panels and where all the wires need to be landed on both sides"; locations
   per sheet or device, runs with landings, cable tag/type/marking and colors editable, CSV and
   PDF; lengths left to the job), bill of materials (done in 0.14: parts by manufacturer and catalog number, a
   device and its footprint once, rail and duct as stock lengths, CSV), wire list and terminal
   strip list (done in 0.19.1, CSV). Excel export (openpyxl, MIT, imported only when
   exporting) and report sheets drawn in the project: done in 0.21.
9. ~~PDF export opening in KanzonasPDF~~: dropped (the owner, Nov 2026: low value; opening a
   .kzcad in KanzonasPDF would be KanzonasPDF's feature, not this one's).
10. **Check out / check in** sheets (can wait: the owner, Nov 2026): export chosen sheets (with their blocks, parts and
   settings) for someone else, lock them while out, check them back in matched by sheet id
   with a summary of changes; references and numbers recalculate.
11. **AutoCAD export with real blocks** (phase 1 done in 0.20: blocks, attributes, read back
    as the same symbols; next, the AutoCAD Electrical attribute names option, then the owner
    trying it in AutoCAD Electrical) (the owner, Nov 2026: "blocks stay as blocks and
    doesn't come in as lines and text"; DXF export today explodes every block reference into
    lines and texts, fileio.export_dxf). The middle ground, the owner's choice:
    - Each symbol and footprint written as a BLOCK definition and placed as an INSERT (its
      position, turn, scale, mirror), its attributes as real ATTDEF/ATTRIB (tag, description,
      part number, maker, ratings; hidden ones hidden), so AutoCAD's attribute editor and data
      extraction work on them. Layers with their names and colors; wires as polylines on
      their layers; dimensions, hatches and multi-line text as their own kinds. DXF (AutoCAD
      opens it and saves it as DWG); writing DWG would need the ODA File Converter.
    - An option, **AutoCAD Electrical attribute names**: TAG1, MFG, CAT, DESC1-3, LOC, INST and
      the terminal attributes, as KanzonasCAD's DWG/DXF import already reads them, so AutoCAD
      Electrical can find tags and parts. Not promised: full AutoCAD Electrical intelligence
      (its WD_M block, wire-number blocks, xdata, the .wdp project) - to be checked against
      the owner's AutoCAD Electrical before going further.
    - Tested by reading the export back (ezdxf: blocks, inserts, attributes match the
      drawing) and by the owner opening it in AutoCAD.
12. PLC I/O (0.19 started it: whole-module boxes, Rockwell POINT I/O 1734-IB8/OB8/OB8E/IE8C/
    OE4C/VTM/CTM and generic 4/8/16-point modules; the owner asked for one box per module, as
    a 1756-IF16 "SLOT 7" with its terminals down one side, one a rung). Still to come: a
    0.19.1 added modules continued on the next sheet (a 16-point module as "points 0-7" and a
    linked "points 8-15 continued" piece) and IN/RTN analog input modules. Still to come: more
    catalogs as the owner sends their wiring diagrams (a 1756-IF16 by its own terminal map once
    its wiring mode is confirmed). Known: a wide bus
    (11 wires off a 16-point module) turned closer than it is wide runs its inner wires back
    over the ones drawn (the battery, seed 2203); a first try at refusing such turns also
    refused Bus's own routes around symbols, so it was taken back out of 0.19.
13. **Platforms** (the owner, Nov 2026: "one thing that this program really has going for it is
    that I don't think there are a lot of cad programs, especially electrical in the Linux
    space. Same with Mac. I think we need to add Mac to the roadmap"):
    - **macOS**: the same program as a `.app` in a `.dmg`, built by a macOS job in the same
      workflow (PySide6 and ezdxf run on macOS; the work is packaging, menus where macOS puts
      them, Cmd for Ctrl, its own settings and data folders through `paths.py`, and the
      self-test run in the build). Update now on macOS: replace the app in place as the
      AppImage does. The owner's decisions (Nov 2026):
      - **Apple Silicon and Intel both** ("3 year old Mac actively in use is probably very
        common. We probably need both"): two downloads, one per kind of Mac, each built and
        self-tested on its own kind of runner, unless every library (PySide6, ezdxf, ezdwg,
        pdfminer.six) has universal2 builds, then one universal app. Check that GitHub still
        offers Intel macOS runners when this starts; if not, the Intel app is built on an
        Apple Silicon runner under Rosetta and tested there.
      - **Unsigned first**: no Apple developer program yet; the download page says how to
        allow it (System Settings, Privacy & Security, Open Anyway). Signing and notarizing
        later, once Mac users show up.
    - **Linux, more at home**: the app offers to add itself to the applications menu and to
      open `.kzcad` files on a double-click (as KanzonasPDF's linux_desktop.py does); listed on
      Flathub and AppImageHub (the AppStream metadata exists already: packaging/linux).
14. Later (all wanted: the owner, Nov 2026): terminal strips (done in 0.27), DWG export (written by our own
    code: the owner, "You write it. Don't rely on some third party tool"), Sheets panel as a
    popup. Done in 0.21: PLC I/O from a spreadsheet, the color PDF option, in-place text
    editing.
15. **Editing an array** (done in 0.21; the owner, Nov 2026): the copies stay linked as one
    array until exploded; Edit array changes its spacing, rows and columns, or a polar array's
    count and angle. Copies added take tags of their own, copies kept keep theirs; wires on
    copies taken away stay where they are, unconnected (flagged by the near-miss marker).
    Still to come: a properties box and array grips.

## Decided while the owner was away (Nov 2026; released in 0.21, to confirm)
- **Power distribution block** (0.21): two symbols, the block (L1-L3 in, tag PDB) and its
  outlet (T1-T3 out, PDB101-1...), not one box with outlets drawn on it: an outlet can sit on
  any sheet beside what it feeds, as a contact beside its load. The block is where the feeder
  ends (a bus going on past it isn't cut); outlets letter their wires by their own number
  (outlet 3: C, even when 2 isn't drawn); OUTLETS is typed as on the part (1:18 or 18).

- **Pictures and SVG** (0.21): a picture comes in 2" wide on paper (resized with its corner
  grips, keeping its shape); it is drawn under everything and never flipped by Mirror; kept as
  PNG or JPEG as it came (other kinds turned into PNG), up to 15 MB. An SVG too complex to edit:
  over 20,000 straight pieces, 5,000 elements or 5 MB, refused whole (nothing half brought in);
  its colors, fills and fonts are left out, its lines go on the sheet's current layer 0.

- **Editing an array** (0.21): editing one copy on its own takes it out of the array (rather
  than changing every copy); Edit array asks the numbers again on the command line, as Array
  does (no dialog, no array grips yet); an array whose original objects are erased or moved on
  their own is no longer one. Arrays made before 0.21 can't be edited (they weren't kept).

- **Parts** (0.21): Assign part works on the selection (not "every contactor on the sheet" by
  itself: select them first); the brand is typed in the Assign part window and kept per project;
  a device whose symbol isn't the part's is left alone and counted in the message; Save to
  library as part needs a catalog number, and the same maker and catalog number updates that
  part. Not yet: the footprint from the part on panel insert (devices not yet on a panel are
  flagged since 0.25: Devices without a footprint).

- **Library parts** (0.21): one file a part done first, on its own (the two folders' shared
  library needs it); parts.json moves to the files at the first save or delete, not at start-up
  (opening a library never changes it).
- **Second library folder** (0.21): a name in both libraries shows the first's only (not both,
  as the roadmap said: one name, one block when placing); saving doesn't ask each time which
  library: a checkable "Save new blocks and parts to the second library" (Library menu) says, and
  anything already in a library is saved back there. Not yet: watching the folders for others'
  changes (the Library panel refreshes when it opens).

- **Report sheets** (0.21): drawn as plain lines and texts (not a live table), drawn again by
  Update report sheets rather than at every change (keeps edits fast), placed after the sheet
  shown; a cell too long for its column is cut with an ellipsis.

- **In-place text editing** (0.21): clicking elsewhere keeps what was typed (as AutoCAD);
  an emptied text is left as it was (not erased); the text's window moved to right-click Text
  properties...; leaders and dashed boxes still open their windows.

- **I/O list import** (0.21): one module a sheet (as the owner's one box per module); the
  columns read by name (Slot, Catalog, Point, Address, Tag, Description); a point's text is
  "address  tag  description" beside its terminal (no wire drawn to it, no PLC input symbol);
  a module or point the library hasn't got is left out and named, never guessed.

## Standing decisions
- **1.0: not yet** (the owner, Dec 10 2026: "let's wait a little longer. I don't want any
  bugs [in] people's drawings"). Suggested to him as what would show it ready: two weeks of
  clean nightly runs with no bug reports from his team; his real projects opened, saved and
  reopened (and through DXF and PDF) unchanged; a 12-seed sweep finding nothing. Numbered
  1.0, not 1.00.00 (plain numbers, as KanzonasPDF).
- Bringing in drawings from PDFs and pictures (owner, Nov 2026: "a feature ... that literally
  only does lines and text. That way, I can pull in a picture, PDF, screenshot, whatever of a
  drawing or schematic"; both kinds wanted, no preference which first). Lines and text only:
  no symbols or wires recognized. Step 1, done in 0.17: PDFs that hold lines and text (made or
  printed by a CAD program), with pdfminer.six (MIT; PyMuPDF stays ruled out, AGPL). Step 2,
  next: pictures, screenshots, scans and photos: lines found in the pixels (OpenCV,
  Apache-2.0) and text read (OCR: Tesseract or an ONNX model, Apache-2.0), the scale set by
  two points and their real distance, a photo straightened by its four corners first; its
  results reviewed by the user, as they won't be exact. Heavy libraries imported only when
  used.
- Printing and windows (owner, Nov 2026; 0.16): "I need to be able to print selected or all
  sheets": File > Print... prints this sheet, all sheets or those picked (several selected in
  the Sheets panel start ticked), on a printer or into a PDF file; Fit to paper by default
  (owner's choice), turned to match the paper; Actual size as the option. "I would like to be
  able to pull out a drawing tab to another screen": asked whether a whole project or any sheet,
  the owner chose any sheet in its own window. Windows on one project share it (one Undo, one
  Save); a project tab can also be moved or dragged out to a window of its own.
- Testing (owner, Nov 2026): "Let's do the extended battery on every big update 0.xx.0. And the
  smaller battery can be done on minor updates." Every build runs the short battery (1,000
  steps); a middle-number release (0.16...) also runs the long one (3,000 steps x 3 seeds, job
  battery-long) before it is published. The battery checks what commands must do, not only
  that the model holds together (owner: "I want all of those added to the battery checks":
  varied and far drawings, correctness checks, the mouse and the view, real-style files,
  Windows paths, speed on imported drawings).
- Imports (owner, Nov 2026; 0.12.11-0.13.5): DWG read object by object (dwgread); imported
  blocks stay blocks with their colors and attributes (AutoCAD Electrical's mapped); linear and
  aligned dimensions, leaders, multileaders, hatches and multiline text come in as
  KanzonasCAD's own; Use as title block takes an imported title block. Leaders and
  multileaders are one tool (Leader, with numbered balloons).
- Revisions (owner, Nov 2026; 0.12.8): a revision history per project, numbered 0, 1, 2...,
  each covering all sheets or the ones named; the title block's {Revision} and {Date} follow
  the latest revision of each sheet. Footprints show a label of the user's choice per copy
  (tag, part number, description, block name), set for a selection (0.12.7).
- One `.kzcad` file per project (all sheets inside). It is plain JSON, readable by anyone: the
  working file, shared with other KanzonasCAD users as it is. DXF and PDF are for people
  without KanzonasCAD.
- Exported DXFs carry KanzonasCAD's data too (owner's choice, Nov 2026): devices, tags and
  hidden ids, block roles, the sheet's page number and zones, stored as XDATA/dictionaries
  under KanzonasCAD's own application name. Other programs ignore it; importing such a DXF
  back restores devices instead of plain lines, and data a program left stale (a symbol moved
  or erased in AutoCAD) is checked against the geometry and dropped, never trusted blindly.
  Documented openly (docs/DXF_DATA.md) so any program can read it.
- No AutoCAD Electrical project export for now (owner, Nov 2026: "let's leave acade project
  export off the table for awhile"). It would mean blocks with TAG1/MFG/CAT/DESC1-3 and
  X?TERMnn wire-connection attributes, a .wdp listing the sheets, and DWG files (ezdxf writes
  only DXF). The owner has AutoCAD Electrical to test it with if it comes back.
- US practice: JIC/NFPA symbols, horizontal rungs, grid-style references (`6-D1`), zones A-H
  down the left and 1-10 along the top to start (both editable). IEC 60617 symbols as a
  project's choice since 0.29 (Symbol standard; the owner, 0.22.1: "also put in IEC
  symbols"), JIC to start.
- **Metric** (the owner, Dec 22 2026: "Do both", after a PLCtalk reader found no metric grid
  spacing: "this would make it more usable in a modern world"):
  - 0.41.1: every length field in inches (Drafting settings' snap and grid spacing, the
    windows' heights and sizes, Properties) takes a length typed in mm or cm, as the command
    line has (`5mm`), kept to 8 decimals of an inch (`inchbox.py`): a 5 mm grid stays on
    millimeters across a sheet.
  - 0.42, **metric projects** (a middle-number release, the owner's OK; before the AutoCAD
    Electrical project work, which waits on the owner's ACE version and a sample project):
    - A project's **Units**, Inches or Millimeters (New project and Project properties);
      every project from before is Inches.
    - The model keeps inches (my call: one unit inside, converted where people see and type
      lengths, so nothing in the model, its files, its checks or the battery changes, and
      a double holds 1/25.4 to 15 digits). What shows and takes the project's unit: the
      status bar's X and Y, Properties, every length field (InchBox becoming a length box
      in the project's unit), the command line (a bare number in the project's unit, `in`
      or `mm` typed still read), dimensions' values, reports' lengths.
    - **ISO A sheets** (A4 to A0, ISO 5457 sizes and borders) beside ANSI A-D, and metric
      defaults for a millimeter project: snap 2.5 mm, grid 5 mm, text 2.5 and 3.5 mm, scales
      1:1, 1:2, 1:5, 1:10, 1:20.
    - DXF and DWG out of a millimeter project in millimeters ($INSUNITS 4, coordinates
      times 25.4), so AutoCAD opens them at their real size; drawings in mm come in as today.
    - Battery: random editing in both units (by the seed), a check that what a field shows
      and takes in mm is the model's inches exactly enough (a value typed comes back as
      typed), DXF/DWG round trips of a mm project; a speed budget line for a mm project.
    - AGENTS.md ("Drawings are in inches on ANSI sheets") updated with it.
- Drawing area black by default; PDF black on white to start. Export to PDF asks color or
  black and white in its window (Save as type) and keeps the last pick (the owner, 0.26: "the
  Export PDF window gets a Color / Black and white choice that remembers the last pick"; the
  same setting as Options' Export to PDF in the layers' colors).
- Paste (the owner, 0.26): a click places the objects by their lower left corner; Enter
  instead puts them at the exact coordinates they were copied from, on whatever sheet is
  shown (copy from sheet 1, paste on sheet 2 in the same spot; AutoCAD's PASTEORIG).
- A file that can't be written (a PDF open in Adobe, a workbook open in Excel) is always said
  in a message box, never passed over (the owner, 0.26); PDFs are written beside the file and
  put in its place, so an old PDF never passes for the new one.
- A PDF's texts are text (the owner, 0.37.13: "Yes absolutely. That would be huge" to a
  smaller, searchable PDF): Export to PDF and Print into a PDF file write them in an embedded
  font (the owner's 32 sheets: 15.1 MB as letter outlines, 5.2 MB as text); a printout keeps
  the outlines.
- Tags past 99 devices of a letter on a page (the owner, Nov 2026): two digits stay the
  rule (CR101); numbering that would give a page its 100th (CR1100 read as page 11's 00)
  leaves the device CR? and asks once per change whether to switch the project to three-digit
  counts (CR1001, page 10 CR10001): a project setting (tag_digits; Project properties,
  Schematic, Three-digit tag counts), one Undo step, every tag numbering gave keeping its page
  and count (tags.set_digits). Decided here: "a tag typed by hand", kept, is a locked one or an
  unlocked one not made as numbering makes them (imported CR1, MAIN); one that reads as a
  three-digit count holds it. No isn't asked again while the project is open; back to two
  digits only while every count fits. Past 999 with three digits it asks the same for four
  (CR10001; the owner, Nov 30 2026, "1000 wires or components"); Project properties' Tag count
  digits is 2, 3 or 4.
- Wire numbers past 99 and 999 on a page (the owner, Nov 30 2026: "If any Page has more than
  100 wires, it needs to prompt to ask for triple digits. If it has more than 1000 more, it
  needs to ask for quadruple digits"; chosen: "Start at 2, ask for 3, then 4"): a new project
  numbers wires with a two-digit count (601 on page 6); numbering that would give a page its
  100th (6100, page 61's) leaves the wire unnumbered and asks once per change whether to
  switch to three digits (6001), and at the 1,000th to four (60001): a project setting
  (wire_digits; Project properties, Schematic, Wire number digits 2/3/4), one Undo step, every
  number numbering gave keeping its page and count, taps and outlets following
  (wirenums.set_digits); locked numbers stay, their counts skipped. No isn't asked again while
  the project is open. Decided here: a project saved before 0.31 (no wire_digits saved) opens
  with three, so nothing in it changes; a template is a project, so an old template keeps three
  too and a new one keeps what it was saved with; fewer digits are refused while a page has
  more groups numbered by page (not taps, outlets, PLC addresses or locked numbers, plus the
  counts locked numbers hold there) than they count; the question is asked only when the
  change is news (a group drawn or changed in the edit, or one losing its number), not on
  every edit while a page stays full.
- The numbering order (the owner, Nov 30 2026): a project setting (Project properties,
  Schematic: Numbering order, Across, then down / Down, then across / Along the wires; across
  for a new project) that a sheet can override (Sheet properties: Numbering order, As the
  project for a new sheet), stored as "Wire numbers follow the tags' numbering order" is
  (settings number_order; a sheet's number_order None for as the project). Everything that
  numbers in order (tags, wires, taps, terminals, tag and wire digits) reads the one in effect,
  Project.number_order. Changing it renumbers nothing; Renumber sheet and Update numbers use it.
  Along the wires stays per sheet from its own Numbering source; a sheet with none is numbered
  across, then down, as before (and Renumber sheet says so). Numbering source on a sheet of a
  project numbered along the wires leaves it as the project. Decided here: a project saved
  before the setting opens numbering exactly as it did: the project takes the order most of
  its sheets had, across or down (across on a tie; never along the wires, which needs a
  source on each sheet), those sheets become as the project and the others keep theirs as
  their own, so changing the project's order later moves the sheets that were alike.
- Leftover contacts (the owner, Nov 2026): a contact (or a panel footprint) whose device was
  erased by hand keeps its tag, and automatic numbering skips that tag (a new device, Renumber
  sheet, Update numbers, a page renumbered, copies, UDT parts: tags.used_counts), so a new
  device never takes it and the leftover never links itself to a device it wasn't drawn for
  (the long battery, 0.30, seed 5252: an overload contact F2502 on the next fuses). A tag
  typed on a device still links it: that is how one is put back. Decided here: the same for a
  contact placed with a tag no device has yet, and for terminals of a strip with no Terminal
  strip symbol (a strip symbol placed later takes the next free tag; typed, it takes them).
- Revisions: one project revision, each sheet may override it.
- The library lives outside the program (Documents\KanzonasCAD Library); projects keep their
  own copies of the blocks (and, from part assignment on, parts) they use.
- The title block is the project's own drawing with fields (Project properties is its form;
  Sheets > Edit title block redraws it); new fields like `{Scale}` are added as features need.
- Templates (owner, Nov 2026): a template is an ordinary project, sheets and field values
  included (no "include sheets" switch, no fields cleared): what's in it is what a new project
  gets. Kept in the library's Templates folder; the default is chosen in Edit > Options....
- Options (Edit menu) holds what belongs to the user and computer; Project properties what
  belongs to one project.
- Delete component (not the Delete key) joins the wire back up through a deleted symbol;
  Erase leaves the gap, as in AutoCAD Electrical.
- Logos (owner, Nov 2026): every Kanzonas logo comes from the Kanzonas-Site repository's
  `brand/` folder (its make_logos.py, artwork, fonts and SPEC.md), the single source of truth.
  A logo is changed there, never here, and its files copied in (brand/README.md says where).
- Full GitHub releases for each new version on main; the app updates itself.
- Builds as in KanzonasPDF (owner, Nov 2026): every push builds; a finished piece of work is
  pushed, its pull request opened and merged once the `build` and `linux` checks are green
  (a rule on `main` enforces it), which publishes the release: build and publish in one go.
