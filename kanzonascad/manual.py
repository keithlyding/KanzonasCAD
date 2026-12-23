"""The user manual (Help > User manual, F1). Name menu commands exactly as the menus show
them: the self-test check "user manual covers every command" fails the build when a menu
command is missing here."""

from . import __version__
from .where_used import NAME as TRACE

_HTML = """
<h1>KanzonasCAD user manual</h1>
<p>Version {version}. KanzonasCAD is a free electrical CAD program for Windows and Linux.
It works like AutoCAD (a command line, object snaps, grips, window selection) but keeps
the list of commands short. Drawings are in <b>inches</b> on ANSI sheets.</p>

<p><i>This is the first version: drawing, sheets with a grid of zones and a title block,
layers, and DXF/PDF in and out. Electrical symbols, wires, wire numbers, cross-references
and reports come next.</i></p>

<h2 id="the-window">The window</h2>
<h3 id="menus-and-ribbon">Menus and ribbon</h3>
<ul>
<li><b>Menus and ribbon</b> along the top, as in KanzonasPDF. The ribbon's tabs are
<b>Home</b>, <b>Schematic</b>, <b>Panel</b>, <b>Sheets</b>, <b>Output</b> and <b>View</b>, and
<b>Block</b> while you edit a block; each
group of buttons has its name under it (Rail and duct, Dimensions, Numbering...). Move, Copy,
Rotate, Mirror, Stretch and Erase are on the Schematic and Panel tabs too (Modify; Mirror under
its More), not only Home;
the Home tab's Modify group also has <b>Join</b>, <b>Group</b>, <b>Ungroup</b>,
<b>Simplify</b> and <b>Explode</b>.
The Schematic and Panel tabs are laid out alike: what you draw first (Wire and Bus; DIN rail and
Wire duct), then placing parts (Symbols; Footprints: the same buttons in the same order), Modify,
Dimensions (Annotate on the Panel tab), the tab's own groups, and Parts, Layers and Settings at the right end. Double-click a
tab name (or <b>Collapse ribbon</b>, Ctrl+F1) to fold it away; click a tab to open it again.
<b>Ribbon group names</b> (View) turns the names off, for a more compact ribbon, and on
again. When the window is too narrow for a tab, its groups shrink from the right: big
buttons become small ones with their names beside them, then icons alone (the name shows
when you hold the mouse over one); widen the window and they grow back. Only a tab that
still doesn't fit as icons scrolls sideways (the mouse wheel over it).</li>
<li>A button with an arrow beside it holds several commands; the arrow lists them all, and
the button shows the one you used last (however you started it), even after KanzonasCAD
restarts. Among them:
<ul>
<li><b>Linear dimension</b> and <b>Aligned dimension</b> (Dimensions on the Home and Schematic
tabs, Annotate on the Panel tab);</li>
<li><b>Trim wire</b> and <b>Delete wire</b>; <b>Wire size</b> and <b>Wire color label</b>
(Schematic tab, Edit wires);</li>
<li><b>Dashed box</b>, <b>Dashed polygon</b> and <b>Ladder</b> (Schematic tab, Draw, one
button);</li>
<li>Insert symbol with the circuits and UDTs, Circle's ways, and the lists on the Output
tab.</li>
</ul></li>
<li>A <b>More</b> button at the end of a group lists the commands used less often; click it
and pick one. They are on the menus too, with their shortcuts. Schematic tab: Symbols
(Explode, Tag side, New part...), Modify (Mirror, Align objects, Distribute objects),
Dimensions (Dimension units), Edit wires (Delete dot, Clean up wires), Numbering (Lock
numbers..., Numbering source) and Cross-references (Freeze cross-references, Update
cross-references automatically). Panel tab: Annotate (Dimension units, Dashed box, Dashed polygon) and Real size (Sheet
scale...). On the Panel tab, Modify's More has only Mirror; Align objects and Distribute
objects are on the group itself.</li>
<li><b>The menus</b>: File, Edit, View, Draw, Modify, then <b>Sheets</b> (adding, moving,
turning and deleting sheets, Sheet properties, title blocks, revisions), <b>Project</b>
(Project properties, the Schematic and Panel settings, layers and wire layers, numbering and
locking numbers, {trace} and cross-references, Import I/O list), <b>Terminals</b> (Terminal
strips, numbering terminal footprints, Terminals on junctions, the terminal plan, count, list
and wire labels), <b>Reports</b> (Bill of materials, materials, devices without a footprint,
torque specifications, cables, the wire and device wiring lists, report sheets), then Library, Window and Help. Up to
0.31 the Sheets menu held all four.</li>
</ul>
<h3 id="the-block-tab">The Block tab</h3>
<ul>
<li><b>The Block tab</b> holds a block's own tools: <b>Save block</b>, <b>Save block as...</b>,
<b>Block properties...</b> (in a block's tab, that block's: nothing to select), <b>Duplicate
block...</b>, <b>Add pin</b>, <b>Pins...</b>, <b>Add attribute</b>, <b>Linear dimension</b> and
<b>Aligned dimension</b> (Measure: to measure the block as you draw it; a dimension drawn in
a block's tab isn't saved into the block, so its copies don't carry it; one the block already
had stays), <b>Edit block...</b> and <b>Update blocks from library...</b>, and <b>Explode</b>
and <b>Color</b> (Modify: a block placed inside the block you are editing, taken apart there;
one piece of the block given a color of its own). It shows up and
opens by itself in a block's tab (Edit block..., on the Schematic tab's Symbols group and the
Panel tab's Footprints group, opens one), and goes away when you leave it. <b>Block
properties...</b> is also beside Edit block... on those two groups, for a block selected in the
drawing. To have it all the time, turn
on <b>Block tab</b> (View menu, and the View tab's Ribbon group). The same commands are always
in the Library menu.</li>
</ul>
<h3 id="project-tabs-and-sheets-panel">Project tabs and the Sheets panel</h3>
<ul>
<li><b>Project tabs</b>: each open project has its own tab. Drag a tab away from the tabs and
let go to give it a window of its own (see <b>Windows and two screens</b>).</li>
<li><b>Sheets panel</b> on the left: the project's sheets with their page numbers. Click one to
show it, double-click to open its properties, right-click for more (<b>Open in a new window</b>,
<b>Print...</b>). Ctrl+click and Shift+click select several sheets without changing the one
shown: to print them, to delete them (<b>Delete sheet</b>), or to change them together in
<b>Sheet properties...</b> (see below). Going to another sheet any other way (Ctrl+Tab, a
shortcut, a cross-reference) highlights that sheet alone. To put sheets in order, click the <b>lock</b> above the
list to unlock it (it says <b>Unlocked</b>) and drag a sheet, or several selected, to where
it goes: one step, so Undo puts the order back. The lock is on to start, so a sheet isn't
moved by a slip of the mouse, and it stays as you leave it. Move sheet up and Move sheet down
work either way.</li>
</ul>
<h3 id="command-line">Command line</h3>
<ul>
<li><b>Command line</b> along the bottom (Ctrl+9 shows or hides it). Type a command's name
or short name (L, CO, RO...) and press Enter or Space. From two letters typed, a <b>list of
commands</b> opens above it: the commands whose name, or a word in it, starts with what you
typed ("lay" finds Layers and Hide layer, never Ladder), capitals and accents ignored. The
command-line commands come first ("Rotate   RO   (CAD)"), then the menus' commands, with their
menu and shortcut ("Layers   (Project)"), those you used last first; a short name or whole
name typed exactly is the first row (AR: Array, before Arc). Commands you can't use now are left
out. The highlighted row, the first to start, is the one <b>Enter</b> runs; Up and Down move
the highlight, and a click runs a row. Space runs a row only after Up or Down (a name can have
a space in it). With no list (a name typed in one go, or pasted), Enter runs only a sure match:
a short name, a command's whole name, or with three letters or more the start of only one
command's name; otherwise nothing runs, the text stays selected and the command line says why
("could be several commands"). Commands that close a window or
take something out (Exit, Close project, Close this window, Delete sheet, Delete, Cut) run only
when you type their whole name, and are listed only then. <b>Esc</b> clears what you typed (and
the list); pressed again, it cancels the command running or what is selected. Enter on an
empty line repeats the last command. The list doesn't show while a command asks for a point
or a value.</li>
<li><b>Type anywhere.</b> Whatever you type goes to the command line unless a box that takes
text has the focus (a name in the Properties panel, a search box, a cell being edited): no need
to click the drawing first, even just after picking a sheet in the Sheets panel. Enter, Space
and Esc work there as on the drawing (Enter finishes a step or repeats the last command, Esc
cancels); the arrow keys and Delete stay with the panel that has the focus, a button with
the focus is still pressed with Enter or Space, and with nothing typed, Enter in the {trace} or
Check project list still goes to the row highlighted.</li>
</ul>
<h3 id="panels-and-status-bar">Panels and the status bar</h3>
<ul>
<li><b>{trace}</b> panel (Ctrl+E opens it; the {trace} button shows or hides it): every place
the device, wire or PLC point you select is in the project (see <b>{trace}: where a device or
wire is used</b>). It opens above the command line; drag its title to the left or right side of
the window if you like it there.</li>
<li><b>Properties</b> panel (Ctrl+1 opens it; View, <b>Properties panel</b>, shows or hides
it): everything about what is selected, changed right there (see <b>The Properties
panel</b>). It opens at the right; drag its title to the left side or the bottom, or off the
window to float it. Where it is and whether it is open are kept for next time.</li>
<li><b>Status bar</b>: the cursor's X and Y in inches and its <b>zone</b> (for example
6-D1: sheet 6, row D, column 1), and the GRID, SNAP, ORTHO and OSNAP switches; in orange, how
many devices have no footprint yet (<b>12 devices without a footprint</b>: click it for the
list; see <b>Devices without a footprint</b>).</li>
</ul>

<h2 id="installing">Installing</h2>
<p>On Windows, <b>KanzonasCAD-v&lt;version&gt;-setup.exe</b> from the Releases page installs
KanzonasCAD for you (no administrator rights needed) or, if you pick it on the first page,
for everyone on the PC (Windows asks for administrator rights), with a Start menu entry, an optional
desktop shortcut, and <b>.kzcad</b> projects opening in KanzonasCAD with a double-click (DXF
drawings get KanzonasCAD under <i>Open with</i>). It uninstalls from Windows Settings &gt;
Apps; your projects and library are kept. From 0.31.17 the setup and KanzonasCAD.exe are
code-signed (Properties, Digital Signatures on either shows it), so Windows names their
publisher; while the signature is new, SmartScreen may still warn: <b>More info</b>, <b>Run
anyway</b>.</p>
<ul>
<li><b>Without installing</b> (<b>KanzonasCAD-v&lt;version&gt;-windows.zip</b>): unzip it anywhere
and run KanzonasCAD\\KanzonasCAD.exe. It keeps its settings on the computer, like the installed
version.</li>
<li><b>Portable version</b> (<b>KanzonasCAD-v&lt;version&gt;-portable.zip</b>): unzip the
KanzonasCAD folder anywhere (a USB stick, a network drive) and run KanzonasCAD.exe. Because of
the <b>portable.txt</b> file inside, your settings (<code>settings.ini</code>), your library
(<code>Library</code>) and the autosave recovery copies (<code>recovery</code>) are kept in a
<b>data</b> folder next to the program instead of the computer's registry and user folders, so
they travel with the folder and nothing is left on the computer. The window title and Help
&gt; About say <b>(portable)</b>. Keep the whole folder together; delete portable.txt to make it
behave like the installed version. A library folder, template or recent project on the stick
is found again when the stick gets another drive letter on another PC (E: here, F: there).</li>
<li><b>PortableApps.com version</b> (KanzonasCAD Portable, for the PortableApps.com Platform):
the same, with your files in the package's <b>Data</b> folder. The PortableApps.com Platform
updates it, so KanzonasCAD doesn't check for updates by itself unless you tick Help &gt;
<b>Check for updates automatically</b>, and then its notice has no Update now: Download
opens the release page.</li>
<li><b>Linux</b>: <b>KanzonasCAD-x86_64.AppImage</b> (64-bit PC; Ubuntu 22.04, Debian 12, Fedora
36 or newer). Make it executable (right-click &gt; Properties &gt; Permissions &gt; Allow
executing file as program, or <code>chmod +x KanzonasCAD-x86_64.AppImage</code>) and
double-click it; no installation or administrator rights are needed. If it doesn't start and
mentions FUSE or libfuse.so.2, install FUSE 2 (Ubuntu 22.04 and Debian 12: <code>sudo apt
install libfuse2</code>; Ubuntu 24.04 and later: <code>sudo apt install libfuse2t64</code>;
Fedora: <code>sudo dnf install fuse-libs</code>) or start it with
<code>--appimage-extract-and-run</code>. Settings are kept in
~/.config/KanzonasCAD/KanzonasCAD.conf, recovery copies in
~/.local/share/KanzonasCAD/KanzonasCAD/recovery, the library in ~/Documents/KanzonasCAD
Library. The
same program is also a folder, <b>KanzonasCAD-v&lt;version&gt;-linux.tar.gz</b>: unpack it and
run KanzonasCAD/KanzonasCAD (it doesn't update itself). A symbol's attributes window and Block properties move on their own when you
drag them, off whatever they cover (on GNOME they used to drag the whole program along).</li>
</ul>

<h2 id="projects-and-sheets">Projects and sheets</h2>
<p>A project (a <code>.kzcad</code> file) holds all its sheets. Each sheet is drawn on an
ANSI sheet (A, B, C or D) with a border, a <b>grid of zones</b> (columns 1, 2, 3 ... along
the top, rows A, B, C ... down the left side; nothing on the right or bottom, so the drawing
gets that room) and a <b>title block</b> in the lower right corner. A place on a sheet (in
cross-references, reports and the status bar) is given by that grid, 6-D1, or, when the
project or the sheet goes by <b>Ladder</b> (References, in Project properties or Sheet
properties), by the number of the ladder rung it is on, 6-01: see Ladders.</p>
<h3 id="page-numbers">Page numbers</h3>
<p>The <b>page number</b> of a sheet is its position in the project unless you type one in
<b>Sheet properties...</b>. It is the first part of every grid reference (6-D1) and, later,
of every wire number (601, 602 ... on page 6; 6001 once the project has three-digit wire
numbers). A table of contents page is numbered i, ii... apart from them (Table of
contents, below).</p>
<p><b>Pages numbered i, ii, iii...</b> (Project properties, General tab: <b>Page numbers i,
ii, iii...</b>, a tick for <b>Panel sheets</b>, <b>Report sheets</b> (bill of materials,
wire list...) and <b>Other sheets</b> (cover, title page, notes...); all off to start, so a
project opens numbered as it was): the sheets of the kinds ticked take lowercase Roman page
numbers, i, ii, iii..., counted together in their order in the list (with the table of
contents, always Roman unless its own Page numbers say 1, 2, 3...), and every other sheet 1, 2, 3..., counting only those. A sheet can
choose for itself: <b>Page numbers</b> in its Sheet properties is <b>As the project</b> (what
its kind's tick says), <b>i, ii, iii...</b> or <b>1, 2, 3...</b>. A sheet's kind is set in
its Sheet properties too. So adding,
removing or moving a panel page never changes a schematic page's number, nor its wire numbers
and tags. The Roman page is everywhere a page number is: grid references and cross-references
(ii-D1), the title block, the Sheets panel, reports and the wire numbers given on a panel page
(ii01). Tags never carry a Roman page: a device on a page numbered i, ii, iii... is tagged CR1,
CR2... (the prefix and a count shared by all the project's Roman pages), so it never reads like
a numbered page's tag (CR101 is page 1, then two digits). Renumber sheet and Update numbers
change an older project's Roman-page tags (CRII01) to this form. The title block's {{Sheets}} still counts every sheet;
<code>{{Sheet}} OF {{Last page}}</code> counts each numbering on its own: "ii OF iii" on the
front pages, "12 OF 40" on the drawings. A page number typed in Sheet
properties stays as typed. Turning it on or off renumbers the pages it changes, and their
unlocked wire numbers and tags follow, in one step (Undo takes it back). The printed set and
the PDF keep the order of the Sheets panel: put the panel pages where you want them there.</p>
<h3 id="adding-and-moving-sheets">Adding, moving and deleting sheets</h3>
<ul>
<li><b>New sheet</b> adds a sheet after the one shown, the same size and zones.</li>
<li><b>Ctrl+Tab</b> shows the next sheet in page order and <b>Ctrl+Shift+Tab</b> the one
before; past the last sheet it goes round to the first (on sheet 13 of 15: 14, 15, then 1), and
back from the first to the last. Hold Ctrl and keep tapping Tab to go on.</li>
<li><b>Ctrl+`</b> (the key above Tab) goes back to the sheet you were last on, as Studio 5000
does: hold Ctrl and keep tapping ` to go on through the sheets you were on before it, most
recent first, then the ones you haven't opened yet in page order (Ctrl+Shift+` steps back). A
list of the sheets shows meanwhile, the one picked lit; let Ctrl go to open it, or press Esc
(Ctrl still held) to stay where you are.</li>
<li><b>Duplicate sheet</b> (Sheets menu and tab) adds a copy of the sheet shown just after it,
with everything on it, titled with the next number no sheet has ("Motors" becomes "Motors-2",
then "Motors-3"; "480 Distribution - 1" becomes "480 Distribution - 2"), on a page of its own (the next free number when the
original's was typed). Its devices get tags of its page (CR201 becomes CR301), its wires new
numbers, and its off-sheet connectors and arrows no name (so it isn't joined to the original's
wires): a source arrow then takes its new wire's number, the others show ? until you name
them. A tag you typed (locked) is left blank for you to type, and a wire number you typed gets
the next number instead, as any copy does (see Device tags). One step, so Undo takes it back.</li>
<li><b>Delete sheet</b> removes the sheet shown, or, with several selected in the Sheets panel
(the one shown among them), all of them in one step (Undo brings them back). A project keeps at
least one sheet.</li>
<li><b>Move sheet up</b> and <b>Move sheet down</b> change the order (and so the automatic
page numbers); dragging in the Sheets panel, unlocked, moves a sheet any distance at once.</li>
</ul>
<h3 id="sheet-properties">Sheet properties</h3>
<ul>
<li><b>Sheet properties...</b> (or double-click the sheet in the Sheets panel): what belongs to
one sheet: its title, its <b>type</b> (Schematic, Panel, Report or Other: every tool works on
every sheet; the type brings up the matching ribbon tab and shows in the Sheets panel), its
<b>location</b> (the panel or box what it shows is in: MCP, JB-1, FIELD; see Cables between
panels), page number and, if it differs from the project's, its own revision, and its
default <b>wire layer</b> (the layer new wires on it go on: as the project, or one of its own;
see Colors and layers), its <b>Numbering order</b> (as the project, or its own: see Device
tags), its <b>References</b> (as the project, Grid or Ladder: see Ladders),
how its <b>Tap numbers end in</b> (as the project, -1, a or -a: see Wire numbers), and
its <b>Wire numbers placed</b> (As the project, Above the wire or In line: see Wire
numbers), <b>Text, when the scale changes</b> (see Sheet scale), and its own <b>Wire number
height</b>, <b>Gauge label height</b> and <b>Terminal wire label height</b> (on paper).
Its size and zones are the project's unless you tick "This sheet has its own size and zones";
then set how many columns run along the top and the first one's number (11 makes a sheet
continue 11 to 20), and how many rows run down the left and the first one's letter. Grid
references follow the zones as they are set: change them and every reference updates.</li>
<li><b>A sheet's own wire label heights</b>: Wire number height, Gauge label height and
Terminal wire label height, in inches on paper, are the project's (Project properties) unless a
sheet has its own: type one in Sheet properties, or leave the box blank (it shows the
project's, grayed) to follow the project. Several sheets selected take it at once.</li>
<li><b>Several sheets at once</b>: select them in the Sheets panel (Ctrl+click, Shift+click; the
one shown among them) and open Sheet properties: its title says how many. A field the sheets
already share shows it; one they differ in shows <b>*varies*</b>, and each sheet keeps its own
unless you change it. <b>Page number</b> then offers <b>As each sheet has it</b> (when some are
typed), <b>Automatic</b> (each sheet's place: the way to undo typed numbers on many sheets) or
<b>Typed: numbered from</b> a number, going up in the sheets' order. The size and zones change
on all of them only when you change the check box or a field. OK changes them all in one
step.</li>
</ul>
<h3 id="project-properties">Project properties</h3>
<ul>
<li><b>Project properties...</b> (or double-click the title block): what belongs to the whole
project, in four tabs, in a window three quarters of the screen tall and wide enough for every
column of the wire layers (each tab scrolls when it is taller than that):
<ul>
<li><b>General</b>: the title block fields (customer, project, drawing number, drawn by, drawn
date (today's when the project is made), checked by, date, revision, and any field of your own
the title block uses), the <b>grid reference
format</b> (<code>{{sheet}}-{{row}}{{col}}</code> gives 6-D1), <b>References</b> (Grid, or
Ladder: places given by rung; see Ladders), <b>Rung numbers</b> and the <b>Rung spacing</b> of
new ladders, and the height of new text.</li>
<li><b>Schematic</b> (also <b>Schematic settings...</b>): the sheet size and zones every sheet
uses unless it has its own (8 rows, A to H, and 10 columns to start), the device tag height
(changing it resizes every tag without a size of its own: see The Properties panel), <b>Tag count digits</b> (2, 3 or 4: CR101, CR1001 or CR10001,
for pages with more than 99, or 999, devices of one letter; see Device tags), <b>Wire number
digits</b> (2, 3 or 4: 601, 6001 or 60001 on page 6; see Wire numbers), the <b>Numbering
order</b> of every sheet that doesn't choose its own (Across, then down, line by line, to
start; see Renumber sheet), <b>Number tags automatically</b> (see Device tags), <b>Wire numbers placed</b> (Above
the wire to start, or In line; see Wire numbers), the <b>Symbol standard</b> (JIC/NFPA or IEC 60617, and the
letters device tags are made of: changing it can ask to retag the unlocked devices, see IEC
60617 symbols), and the symbol color.</li>
<li><b>Panel</b> (also <b>Panel settings...</b>): the footprint and dimension colors,
<b>Mark devices without a footprint on the drawing</b> (on to start: see Devices without a
footprint), and <b>Terminal wire label height</b> (see Panel wiring).</li>
<li><b>Wire layers</b>: <b>New wires go on</b>, the wire layer new wires go on on every sheet
that hasn't one of its own (WIRES to start); <b>A sheet starts on</b>, the wire layer a sheet
starts on (see Colors and layers); and the project's wire layers in a list, as in
Layers...: <b>New</b> makes a wire layer of any name (CONTROL, say), <b>Add preset...</b> adds
the 480 V, 120 V, 24 VDC and Ethernet ones, <b>Import...</b> brings in the wire layers of
another project or a template (as Import... in Layers..., listing only its wire layers), and
Rename, Color..., Delete, the gauge (AWG), wire
color, Gauge shown and Named by device (Yes: its wires numbered by the devices they connect,
as Ethernet cables) work as in Layers.... Changes in the list are made at once (Undo takes
them back), even if you then click Cancel. Drag a divider between the column titles to widen
or narrow a column, or double-click it to fit the column to its longest text (as in Excel;
Layers... too).</li>
</ul></li>
<li><b>Edit title block</b>: see below.</li>
<li><b>Layers...</b>: add, rename, recolor, switch off, lock and delete layers, and choose the
current layer. To clean up (after importing a DXF, say), select several layers (Ctrl+click,
Shift+click) or click <b>Select unused</b> (the empty ones), then <b>Delete</b>: empty layers
go at once; if some hold objects (on any sheet or in the title block), it lists them and asks
whether to delete them too, with everything on them, or keep them. Layer 0 always stays, and
one Undo brings it all back. The Layer box on the Home and Panel tabs picks the current layer;
with objects selected, picking a layer moves them to it. The Schematic tab's box is the
<b>wire layer</b> box (below).</li>
<li><b>Where used...</b> (in Layers...): finds a layer's objects. Select the layer and click
it: it lists every sheet holding objects on that layer, and the title block, with how many on
each. Pick one and click <b>Go</b> (or double-click it): Layers closes and that sheet is
shown, zoomed to those objects, with them selected (the title block opens in its own tab, as
Edit title block does). A layer that is off is turned on first (Undo turns it off again); a
locked layer's objects are shown but not selected.</li>
<li><b>Import...</b> (in Layers...): brings in layers from another project or a template (the
wire layers you made in your last job, say). Pick the project file: it lists that file's
layers, each marked New, Different here or The same already. Tick the ones to bring in (the
new ones are ticked to start; Tick all and Untick all do them all), then click
<b>Import</b>.</li>
<li><b>A layer you have already</b>: ticked, it takes that file's color, line type, Print,
gauge, wire color, Gauge shown and Named by device; it stays on or off and locked or unlocked
as it is here. One that is the same already can't be ticked.</li>
<li><b>Layer 0</b>: never imported.</li>
<li><b>Undo</b> takes the whole import back in one step.</li>
<li><b>Objects on those layers</b>: never changed, but those on a layer that took new settings
show its new color and line type.</li>
</ul>

<h2 id="colors-and-layers">Colors and layers</h2>
<p>As in AutoCAD, every object takes its <b>layer's color</b> (ByLayer) unless you give it its
own: select it and use <b>Color...</b> (Modify menu, or the Layers group of the Home,
Schematic and Panel tabs) to pick a color, or to set it back to ByLayer. A symbol or footprint's lines follow the color of the
layer it sits on, or its own color if you gave it one. A layer's <b>line type</b> works the
same way (Continuous or Dashed, clicked in Layers; see Dashed lines and wires).</p>
<h3 id="wire-layers">Wire layers</h3>
<p><b>Wire layers</b> are WIRES, a layer named WIRE..., one with a gauge or wire color, one Add
wire layers made, and one made in Project properties, Wire layers. Each sheet has a <b>default
wire layer</b>, saved with the project: its own (Sheet properties: <b>Wire layer</b>) or, set
to <b>As the project</b>, the project's (Project properties, Wire layers: <b>New wires go
on</b>, WIRES to start). The Schematic tab's layer box is the <b>wire layer</b> box: it lists
the wire layers only and shows the one wires go on. Pick another and the wires you draw on that
sheet go on it, while lines and text stay on the current layer; picking a wire layer in the
Home tab's layer box, or making one current in Layers..., picks it too. Pick a layer that isn't
a wire layer (0, to draw lines) and wires go back on the sheet's default. Each sheet keeps its
own pick while the project is open (another sheet shows its own); a pick isn't saved. What a
sheet starts on, when you open the project or go to a sheet with no pick of its own, is
Project properties, Wire layers: <b>A sheet starts on</b>: <b>The layer most of the sheet's
wires are on</b> (to start; by count, not length: the one used most; a sheet with no wires on a
wire layer starts on its default); <b>The sheet's default wire layer</b>; or <b>The wire
layer last picked, on every sheet</b> (a pick on one sheet is every sheet's, until you pick
another or a layer that isn't a wire layer; each sheet's default until the first pick after
opening). A project saved before 0.34.7 on the sheet's default switches to the layer most
used the first time it is opened; pick the sheet's default again there and it stays. Changing
a default (Sheet properties, or Project properties) or this choice drops the picks it covers so
it is used at once. With wires selected,
picking in the wire layer box moves them to it (other objects stay where they are). A wire (or a bus wire, with the Bus layers left at Wires)
that starts or ends on another wire, a tap off it or carrying it on, takes that wire's layer
instead: it is the same conductor, so the same voltage, color and gauge (a size typed on the
new wire is still its own), and the rubber band shows it in that color as you draw. A wire
joining wires of two different layers stays on the wire layer picked (or the default), and the command line warns
that two conductors may be tied together. A wire on its own that starts on a symbol's pin (or, failing that, ends
on one) first takes <b>the layer of the wire across</b>, when the current passes straight
through the symbol. Draw 480V BRN, 480V ORG and 480V YEL wires into a contactor's L1, L2 and L3,
and the wires (or the bus) drawn out of T1, T2 and T3 come out brown, orange and yellow. The
same goes from T1 back to L1, from a fuse's 1 to its 2, and out of a distribution block's
outputs.
It is on for contacts, fuses, breakers, disconnects, overloads, reactors, distribution blocks,
terminals and starters, and set for each symbol in the Library's <b>Block properties...</b>:
<b>Wire layer passes through (a wire drawn from a pin takes the layer of the wire on the pin
across)</b>. It is never on for a transformer, a power supply, a drive or a PLC module (tag
prefix T, PS, VFD or PLC), where the conductor changes, and it is off by default for a coil,
a light, a solenoid or a motor. Otherwise the wire takes <b>the layer the pin gives</b>, whatever layer is picked: a PLC module's input or
output point (an analog channel's V or I terminal too), or its supply (V, +VDC, DC-0(+), +24V
dc, LA+), 24VDC BLU; its common (C, COM, DC COM 1, GND-0, RTN, RTN OUT-0, ANLG Com, dc NEUT,
LA-, an analog return), 24VDC BLU-WHT; its NC, Not used and No Connect ones nothing; a motor's or
drive's power terminal (L1-L3, T1-T3, U, V, W), 480V BLK, and its ground (PE), 480V GRN; a
control transformer's H terminals 480V BLK, X1 120V RED and X2 120V WHT; a power supply's L
120V RED, N 120V WHT, + 24VDC BLU and - 24VDC BLU-WHT. A pin given a wire layer of its own
(<b>Pins...</b>, in a block's tab) gives that one. Only a layer the project has is used (<b>Add
wire layers...</b> brings in all of these), and the command line says which layer and pin. Project
properties, Schematic: <b>A wire takes its layer from the pin it starts on</b> (on to start) turns
both off. Symbols go on
SYMBOLS, footprints on PANEL and dimensions on DIMENSIONS: the Schematic and Panel tabs of
Project properties set those colors, which recolors everything on them. On the black drawing,
black (or nearly black) objects are drawn white, and on a white one, white objects are drawn
black, so nothing disappears (as AutoCAD's color 7); their color stays as you set it, and they
print in it.</p>
<h3 id="wire-gauge-and-color">Wire gauge and color</h3>
<p><b>Wire gauge and color</b>: in <b>Layers...</b>, double-click a wire layer's <b>AWG</b> or
<b>Wire color</b> to give its wires a gauge (14, 10, 2/0...) and insulation color (BLK, BRN,
GRN/YEL...), picked from the usual ones or typed. Each run of joined wires on that layer then
shows its gauge, <b>10 AWG</b>: in line with its number, just after it (<b>2018&nbsp;&nbsp;12
AWG</b>), when the wire's straight piece has room and nothing is in the way (another wire,
a number, a symbol or its pin texts), else on the other side of the wire from its number
(under it, or right of it on an upright wire), slid along the wire off any other wire's number
or label and off symbols; on a symbol only when the wire has no clear spot (Scoot then moves
it along the wire); smaller (Project properties, Schematic: <b>Gauge label
height</b>, 0.06" to start); <b>Show a wire layer's gauge beside its wires</b> there turns it
off for the whole project, and a layer's <b>Gauge shown</b> in <b>Layers...</b> (click it: Yes
or No) for that layer's wires only: control power all of one gauge and color (24VDC BLU,
BLU-WHT), say, where the label would only crowd a breaker. A wire given a gauge of its own still
shows it. The label shows the wire's insulation color too (<b>10 AWG BRN</b>) on every wire
when <b>...and its color</b> under that setting is ticked (off to start). <b>Wire color
label</b> (WIRECOLOR, WCL; Modify menu, Schematic tab: Edit wires, on Wire size's button) turns the color the other way
on the wires you select or click: on where the project leaves it off, off where it shows it;
again, and it goes back. A wire keeps that choice whatever the project setting says. Its
gauge can be turned off or on for it alone too: select the wires and set <b>Gauge in its
label</b> in the Properties panel (<b>As its layer</b>, <b>Shown</b> or <b>Off</b>). Off, the
label shows only its color when that is shown (<b>BLU</b>), else no label at all; Shown, its
gauge shows even where its layer's <b>Gauge shown</b> is No. <b>Show a wire layer's gauge
beside its wires</b> off still turns every label off. Wires
side by side of one gauge (within 3/4" of each other on paper, running along each other: a
starter's conductors to its drive, a bus) show it <b>once</b>: a thin oval drawn across them
where they run side by side, with a leader out at 45 degrees to the label, level; where there
is no clear spot for that, beside the outside one (the rightmost of upright wires, the lowest
of those across). The colors shown of them are listed once each in order across them (<b>12
AWG BRN, ORG, YEL</b>). Labels stay on the page: inside the border and its row and column
letters, and off the title block, unless the wire has no spot there at all. The labels and
ovals can't be selected; to put one somewhere else,
run <b>Scoot</b> and click it (see Scoot): it slides along its own wire and stays there.
<b>Gauge and color shown</b>, On
every wire, puts it back on each. The layers a bus adds (WIRE BROWN,
WIRE ORANGE...) come with their color's name; give them a gauge once and every wire on them
shows it. A wire color of two names, <b>BLU/WHT</b> say, draws the layer's wires striped: the
layer's color with stripes of the second (a 24 VDC common), on the screen and printed (not when
printing in black only).</p>
<h3 id="add-wire-layers">Add wire layers</h3>
<p><b>Add wire layers...</b> (Format menu, Schematic tab: Layers; also the <b>Wire layers...</b>
button in Layers...) adds a layer for each wire of the systems you tick, with its color, gauge
and wire color, ready to draw on (pick one in the Schematic tab's wire layer box, then draw
wires):</p>
<ul>
<li><b>480 V</b>, 12 AWG: 480V BLK, 480V RED, 480V ORG, 480V BRN, 480V YEL, 480V WHT (neutral)
and 480V GRN (ground).</li>
<li><b>120 V</b>, 14 AWG: 120V RED, 120V BLK and 120V WHT (neutral).</li>
<li><b>24 VDC</b>, 16 AWG: 24VDC BLU, and 24VDC BLU-WHT for the common, blue with white
stripes.</li>
<li><b>Ethernet</b>: ETHERNET, green, a cable with no gauge.</li>
</ul>
<p>A layer the project has already keeps its own color, gauge and wire color. Change any of
them in Layers... as usual. ETHERNET's cables are named by the devices they connect (VFD201;
see <b>Ethernet cables named by device</b>).</p>
<h3 id="wire-size">Wire size</h3>
<p><b>Wire size</b> (WIRESIZE, WSZ; Modify menu, Schematic tab: Edit wires, with Wire color
label on its button): give the selected
wires, or wires you click one by one (Enter when done), a gauge of their own in place of their
layer's: type it (<b>10</b>, <b>1/0</b>, <b>250 kcmil</b>), or <b>L</b> to go back to the
layer's. The gauge label beside them shows it (<b>10 AWG BLK</b>). A wire keeps its size when
it is moved, copied, cut or saved; two wires meeting end to end are made one only when they
are on one layer with one size.</p>
<h3 id="layers">Layers</h3>
<p><b>Layers</b>, as in AutoCAD: pick one in the layer box with objects selected and they go on
it (the box shows their layer, empty when they are on several); with nothing selected it
becomes the current layer. A hidden layer isn't drawn, printed or picked; a locked one
is drawn but its objects can't be selected or changed; a layer not printed is drawn on the
screen and can be picked and changed as any other, but is left out of prints and PDF exports
(as AutoCAD's Plot): notes to yourself, construction lines, a layer of markups for checking.
<b>Layers...</b> lists them all (On, Locked, Print, color, current layer): On shows a light
bulb, yellow when the layer is on, Locked a padlock, shut when it is locked, and Print a
printer, crossed out (<b>No</b>) when the layer isn't printed; click any of them to switch it.</p>
<p><b>Layer order:</b> every list of layers (the layer box, the layer list, Layers..., the wire
layer box and the Properties panel's <b>Layer</b>) shows them alphabetically, numbers by value
(WIRE 2 before WIRE 10), whatever order they were made in.</p>
<p>A layer starts printed. A hidden layer isn't printed whatever Print says. Wire numbers and
gauge labels go with their wire's layer: hidden or not printed with it (an oval and label over
wires of several layers stay while any of them is shown). A DXF export marks a layer not
printed as not plotted, so AutoCAD doesn't plot it either. Quicker, on the Home tab's Layers group (the layer box, the
layer list, Layers..., Color and the buttons below; the Panel tab has the layer box, the layer
list, Layers..., Color, Hide layer and Show all too; the Schematic tab the same with the wire
layer box in place of the layer box) and the Modify menu:</p>
<ul>
<li>The <b>layer list</b> button next to the current layer: every layer with its light bulb
(click to hide or show it), lock (click to lock or unlock it) and printer (click to print it
or leave it out of prints and PDFs).</li>
<li><b>Hide layer</b> (LAYOFF): click an object, or select objects first: their layer hides.</li>
<li><b>Show only this layer</b> (LAYISO): every other layer hides.</li>
<li><b>Show all layers</b> (LAYON) and <b>Unlock all layers</b> (LAYULK).</li>
<li><b>Lock layer</b> (LAYLCK): click an object, or select objects first: their layer locks.</li>
</ul>
<p>Each of these is one step for Undo.</p>
<p>The ribbon's <b>Schematic</b> and <b>Panel</b> tabs gather the tools for each kind of work.
Both are always there: any sheet can hold a schematic, a panel layout, or both.</p>

<h2 id="the-title-block">The title block</h2>
<p>The title block is a small drawing of its own, the same on every sheet of the project.
<b>Edit title block</b> (Sheets menu and Sheets tab) opens it in a tab of its own, as Edit
block opens a block, with the <b>Title block</b> ribbon tab: draw, move, trim, erase and type
text there with the usual commands, or <b>Import DXF or DWG into this sheet...</b> to bring in
your company's title block and move it into the lower right corner. Your drawing stays as it
was in its own tab meanwhile. <b>Save title block</b> (the Title block tab and the Sheets menu,
or Ctrl+S) puts it in the project as one step (Undo in the drawing takes it back), closes the
tab and goes back to the drawing, on the Sheets tab. <b>Close title block</b> (or closing its
tab) leaves the project's title block as it was, asking first if you changed anything: Save,
Discard or Cancel. Edit title block again while its tab is open shows that tab.</p>
<h3 id="title-blocks-you-keep">Title blocks you keep</h3>
<p><b>Title blocks you keep.</b> In the title block's tab, <b>Save as title block...</b> keeps the
title block you drew in your library under a name of your own (your company's, a customer's),
with where it sits on the sheet, for any project; the tab stays open. <b>Title blocks...</b>
(Sheets menu and Sheets tab) puts one in the project: the ready-made ones (<b>Standard, lower
right corner</b>; <b>Standard, right-hand strip</b>; <b>Standard, bottom strip</b>), always there
whatever you save, or one of yours. It goes where it was made for, and Undo puts the old one
back. <b>Delete</b> there takes one of yours out of the library (projects using it keep their
copy). They are kept in the <code>Title blocks</code> folder of your library folder (both library
folders are read, so a shared folder can hold your company's).</p>
<h3 id="a-logo">A logo</h3>
<p><b>A logo</b>: in the title block's tab, <b>Picture or SVG</b> (Title block tab) brings in your
logo (PNG, JPEG...); place it and drag a corner to size it. It is kept in the project (and in a
title block you save), and shows on every sheet, printed and in PDFs.</p>
<h3 id="title-block-fields">Fields</h3>
<p>A text that contains a field name in braces shows that field's value on every sheet:</p>
<ul>
<li><code>{{Customer}}</code>, <code>{{Project}}</code>, <code>{{Drawing number}}</code>,
<code>{{Drawn by}}</code>, <code>{{Drawn date}}</code>, <code>{{Checked by}}</code>,
<code>{{Date}}</code>, <code>{{Revision}}</code> - from Project properties, where
<code>{{Date}}</code> is called <b>Revision date</b>.
<code>{{Drawn date}}</code> is set to the day the project is made (or made from a template);
in a project from before it existed, it shows the typed Revision date. <code>{{Date}}</code> and
<code>{{Revision}}</code> follow the revision history once there is one (see
<b>Revisions</b>): <code>{{Date}}</code> is the revision date.</li>
<li><code>{{Print date}}</code> - when the paper copy was made: the date and time a PDF or
DXF export was written (11/05/2026 3:14 PM); on screen, today's date. The built-in title
blocks show it small, as PRINTED ..., so anyone holding a print can tell how old it is.</li>
<li><code>{{Sheet}}</code> (the page number), <code>{{Sheets}}</code> (how many sheets) and
<code>{{Sheet title}}</code> and <code>{{Scale}}</code> (1:4, 3" = 1'-0"...) - from each
sheet. <code>{{Sheet}} OF {{Sheets}}</code> gives
"6 OF 12".</li>
<li><code>{{Next sheet}}</code> and <code>{{Prev sheet}}</code> (or <code>{{Previous sheet}}</code>)
- the page numbers of the sheets after and before this one, in the project's sheet order;
<code>{{First sheet}}</code> and <code>{{Last sheet}}</code> - the page numbers of its first and
last sheets. The number only, whatever it is (a panel sheet numbered ii in its Sheet properties
gives ii); empty where there is none (no sheet before the first, none after the last). With
panel sheets numbered i, ii, iii and schematic sheets 1 to 40, <code>{{Sheets}}</code> is 43 (it
counts every sheet), so <code>{{Sheet}} OF {{Last sheet}}</code> gives "12 OF 40" where you
want the last page's number. They follow the sheets when you add, delete, move or renumber
them.</li>
<li><code>{{Last page}}</code> - the page number of the last sheet numbered as this one is:
on a page numbered i, ii, iii, the last such page; on the others, the last of those. So
<code>SHEET {{Sheet}} OF {{Last page}}</code> in the title block reads "SHEET ii OF iii" on
the front pages and "SHEET 12 OF 40" on the drawings (<code>{{Last sheet}}</code> would give
"ii OF 40" on a front page). With no pages numbered i, ii, iii it is the same as
<code>{{Last sheet}}</code>.</li>
<li><code>{{Revision date}}</code>, <code>{{Revision description}}</code> and
<code>{{Revision by}}</code> - the latest revision's (see <b>Revisions</b> below); and for a
revision table, <code>{{Rev 1}}</code>, <code>{{Rev 1 date}}</code>,
<code>{{Rev 1 description}}</code> and <code>{{Rev 1 by}}</code> (the latest revision),
<code>{{Rev 2}}</code>... (the one before), empty past the oldest. Draw the table's rows with
those texts in Edit title block, newest on top.</li>
<li>Any other name, like <code>{{Job number}}</code>, becomes a field of your own: it appears
in Project properties to fill in.</li>
</ul>
<h3 id="revisions">Revisions</h3>
<p><b>New revision...</b> (Sheets menu and Sheets tab) adds the next revision to the drawing's
history: numbered 0 for the first, then 1, 2..., dated today (11/05/2026), by the project's
Drawn by, for all sheets; type its description and click OK. <b>Revisions...</b> shows the
whole history, oldest first, to change any cell (number, date, description, by), delete one,
or add one. In <b>Sheets</b>, "All" means the revision covers every sheet; type page numbers
(3, 5) for one that changed only those. Each change is one step that Undo takes back.</p>
<p>Once there is a history, each sheet's <code>{{Revision}}</code> and <code>{{Date}}</code>
show the latest revision that covers that sheet (Project properties shows them, grayed:
they come from the history), so sheet 5 can be at revision 2 while the others are at 1. A
revision typed in a sheet's own Sheet properties still wins on that sheet. With no history,
they show what Project properties says, as before. A new project made from a template starts
with no history.</p>
<p>Dates on the drawing: the <b>drawn date</b> (when it was started), the <b>revision date</b>
(the latest revision's, which an issue is: "Issued for construction" is a revision's
description) and the <b>print date</b>. The built-in title blocks show DRAWN BY, DRAWN (the
drawn date), CHECKED BY and REV DATE, and the print stamp; a project made before 0.12.9 keeps
its title block: tick <b>Replace the title block with one made for this position</b> in
Project properties to get the new one (Undo puts the old one back), or add the fields to it in
Edit title block.</p>
<p>A name in braces that isn't a field shows as typed, so a typo is easy to spot. Capitals
needn't match: <code>{{Project Number}}</code> shows the field Project number. Undo works on
title block changes like on any other.</p>
<h3 id="fields-on-any-sheet">Fields on any sheet</h3>
<p><b>Fields on any sheet</b>: a text or multi-line text on a sheet shows fields the same way:
type <code>{{Project}}</code> and <code>{{Drawing number}}</code> on a title page, or
<code>PAGE {{Sheet}} OF {{Sheets}}</code> in a note. It shows the value on screen, printed and
in PDFs and DXFs, and follows it when the value changes (a field typed in Project properties,
the sheets renumbered); the text keeps the braces, so editing it shows <code>{{Project}}</code>
again. It is picked and selected by what it shows. A name there that isn't a field stays as
typed and doesn't add a field (a DXF's notes use braces for their own formatting): a field
of your own comes from the title block (use its name in a text there, Edit title block; it
then appears in Project properties to fill in). Block attributes (a symbol's
tag, description...) show braces as typed.</p>
<h3 id="use-as-title-block">Use as title block</h3>
<p><b>Use as title block</b> (Sheets menu and tab): to use a title block that came with a
drawing from another program (open or import its DXF or DWG), select it on the sheet (the
block, or its lines and texts) and click Use as title block. It becomes the project's title
block, shown on every sheet in the same place, and leaves the sheet; the old title block goes
(Undo brings it back). It must be on the sheet's paper: objects reaching past its edge are
refused (move the title block onto the sheet, where it goes, first). A block's attributes become fields: AutoCAD Electrical's (through its
WD_TB attribute, or by name: DWGNO and DWGNAM the drawing number, SHEET and SHEETMAX the sheet
and how many, NEXTSHEET, PREVSHEET, FIRSTSHEET and LASTSHEET the next, previous, first and last
sheets' numbers, LASTPAGE the last page numbered as this one, DWGDESC and TITLE the sheet title, DATE, REV, SCALE, DRAWN, CHECKED, CUSTOMER,
PROJECT), revision rows (REV1, REV1DET, BY1, RD1: <code>{{Rev 1}}</code>, its description, by and
date; KanzonasCAD's Rev 1 is the latest revision), any other its own name, a field of the
project to fill in Project properties. Their values come along into Project properties when the
project's are empty. The sheet must be upright (not turned) to do it.</p>
<h3 id="show-on-sheets">Show on sheets</h3>
<p><b>Show on sheets</b> (Project properties, General): untick <b>Border and zones</b> or
<b>Title block</b> to leave them off every sheet: not drawn, printed or exported. A sheet can
say otherwise in its Sheet properties: <b>Border and zones</b> and <b>Title block</b> there are
<b>As the project</b> (to start), <b>Shown</b> or <b>Off</b>, for that sheet alone. Grid
references (6-D1) still follow the zones when the border is off.</p>
<h3 id="title-block-position">Title block position</h3>
<p><b>Title block position</b> (Project properties, General) says where the title block sits:</p>
<ul>
<li><b>Lower right corner</b> (to start): the zones run the full width and height of the
sheet, and the title block sits over the lower right corner. The ready-made one is 5" wide and
1-1/16" tall: SHEET TITLE; CUSTOMER and PROJECT; DRAWN BY, DRAWN, CHECKED BY and REV DATE;
DRAWING NO., REV, SCALE and SHEET. A project made before 0.22.2 keeps its bigger one (6-1/2"
by 1-3/8", no SCALE): choose Lower right corner and tick <b>Replace the title block with one
made for this position</b> to get the new one.</li>
<li><b>Right-hand strip</b>: the title block takes the whole right-hand column of the sheet.
The zones stop at it (a line divides them from the strip) and are spread over the room left,
so grid references (6-D1) never point into the title block.</li>
<li><b>Bottom strip</b>: the same along the bottom of the sheet.</li>
</ul>
<p>The strip's width (or height) is that of the title block you drew. Tick <b>Replace the
title block with one made for this position</b> to swap in a ready-made one, with the same
fields, that fills the strip (or the corner); Undo puts your old one back. The title block you
leave is kept with the project: choose its position again with the box ticked and you get it
back, edits and all, not a ready-made one (going to the strip and back to the corner gives you
your own corner title block). Ticking the box without changing the position gives a fresh
ready-made one. On a panel sheet with a scale the strip stays its size on paper.</p>

<h2 id="library">Symbols, footprints and parts (the library)</h2>
<p>Your <b>library</b> is a folder of its own (<code>Documents\\KanzonasCAD Library</code> to
start, or <code>data\\Library</code> beside the program in the portable version; <b>Library
folder...</b> picks another, a OneDrive folder say). <b>Second library folder...</b> (Library
menu) adds a second one, searched with the first: one shared with your team in a synced folder
(OneDrive, SharePoint, Google Drive, Dropbox: their own apps sync it) and one of your own, say,
or any two folders. Everything in the second shows "(second library)" in the Library panel; a
name in both is the first library's. A block or part is always saved back to the library it is
in; new ones go to the first, or to the second with <b>Save new blocks and parts to the second
library</b> ticked (Library menu). A folder you can't write to (a read-only share) is used
read-only: its blocks and parts are there to place, and saving one says why it can't. Cancel in
the second folder's window offers to take it away (its files stay). It is kept apart from
the program and from projects, so it lasts through updates and serves every project. Each
project also keeps its own copy of the blocks it uses, so it opens the same anywhere, whatever
happens to the library later. Each part is a file of its own in the library's <b>parts</b>
folder, so two people adding parts to a library in a synced folder at the same time don't
make the sync app keep a conflict copy; if it keeps one anyway ("... (Keith's PC).json"), the
Library panel names it instead of listing the part twice. A library from before 0.21 keeps
its parts in parts.json until a part is next saved or deleted, when they move to files of
their own.</p>
<p><b>A library shared with your team.</b> KanzonasCAD watches both library folders while it
is open, and looks again whenever you come back to its window.</p>
<ul>
<li><b>New and changed blocks:</b> a symbol, footprint or part that someone else saves, synced
in by OneDrive or SharePoint, shows in the Library panel a moment later. Nobody restarts, and
nothing interrupts what you are doing.</li>
<li><b>Your drawings:</b> they don't change by themselves. A project keeps its own copy of each
block it uses, and placing another copy of a block the project already has places the
project's.</li>
<li><b>Blocks your open project uses:</b> the command line says so ("The library changed:
<i>block</i> (used in <i>project</i>) is different there now"), and <b>Update blocks from
library...</b> brings it in when you are ready. Your own saves aren't announced back to
you.</li>
<li><b>Two people saving the same block:</b> the last one saved is kept (or the sync app keeps
a conflict copy), so agree on who keeps which blocks.</li>
</ul>
<h3 id="schematic-symbols">Schematic symbols</h3>
<ul>
<li><b>Schematic symbols</b>: blocks with <b>pins</b> (where wires attach) and a <b>tag</b>.
A starter set of JIC/NFPA symbols is built in (relay, contactor and timer coils, NO/NC and
timed contacts, pushbuttons, E-stop, selector, limit/pressure/temperature/float switches,
fuse, breaker, disconnect, overload heater and contact, pilot light, motor, solenoid, control
transformer, terminal strip and terminal, ground, distribution block, off-sheet connector;
three-phase: 3-pole breaker, disconnect and fuses, fused disconnect, contactor power contacts,
overload heaters, starter, motor, drive control terminals, variable frequency drive; power supply; PLC I/O card with input and output points).
Since 0.31.1 also two M12 connectors (IEC 61076-2-101; JIC/Wiring, offered in JIC and IEC
projects alike), their contacts in a column 1/4 inch apart with the wires landing on the left,
tagged <b>X</b> (X101: X is also IEC 81346-2's letter for connectors). <b>M12 connector 5-pin
A-coded</b>, for sensors and actuators: contacts 1 to 5; its description gives the sensor
cable colors of IEC 60947-5-2: 1 brown (BN), 2 white (WH), 3 blue (BU), 4 black (BK), 5 gray
(GY); some 5-wire cordsets have green-yellow on 5, so check the cordset's data sheet. <b>M12
connector 4-pin D-coded</b>, for Ethernet (100 Mbit/s: PROFINET, EtherNet/IP, EtherCAT):
contacts 1 to 4, each with its signal beside its number: 1 TD+, 2 RD+, 3 TD-, 4 RD- (as on
a device's port; a switch's port has TD and RD the other way round); its description gives
the PROFINET cable colors 1 yellow (YE), 2 white (WH), 3 orange (OG), 4 blue (BU), and other
Ethernet cordsets may differ. Each needs a footprint, as any device: <b>M12 A-coded 5-pin
male</b> or <b>female</b>, <b>M12 D-coded 4-pin male</b> or <b>female</b> (Panel footprints,
below).
Since 0.29 also: a <b>Motor protection circuit breaker 3-pole</b> (a manual motor starter
such as Allen-Bradley's 140M: breaker poles and their thermal trip, L1-L3 in, T1-T3 out 1 inch
away, its auxiliary contacts belonging to it), an <b>Overload relay, electronic 3-pole</b> (the
wires through its current sensors, as an E300 or 193; its <b>Overload contact NC</b> and the
new <b>Overload contact NO</b>, 97-98 alarm, belong to it), a <b>Selector switch
3-position</b> (Hand-Off-Auto: an X over the position each contact is closed in; its contact
blocks <b>Selector switch 3-position contact, closed left</b> and <b>closed right</b> belong to
it), a <b>Pilot light with color letter</b> (its COLOR attribute, R, G, A..., shown in the
lamp; since 0.31.16 also as <b>Pushbutton lamp with color letter</b>, the light of an
illuminated pushbutton: Contacts and cross-references, below), and PLC I/O modules drawn whole by catalog number (ControlLogix 1756-IB16, 1756-OB16E,
1756-IF8, 1756-OF8; CompactLogix 1769-IQ16, 1769-OB16, 1769-OW8, 1769-IF4, 1769-OF2; Compact
5000 5069-IB16, 5069-OB16; POINT I/O 1734-IB4, 1734-OB4E, beside the 1734 ones from before).
A module's pins are named by its terminal (screw) numbers as Rockwell's own wiring diagram for
it gives them, the point beside each as Rockwell prints it (<b>2  IN-1</b>, <b>11  IN 8</b>,
<b>3  IOUT-0</b>), every screw a pin: the points, the commons and supplies (GND-0, RTN OUT-0,
DC-0(+), DC COM 1, +VDC, ANLG Com, +24V dc, LA+, LA-, V, C) and the ones not to be wired, named as
Rockwell names them (Not used, No Connect, NC; (blank) where the 1769-OW8's diagram leaves a
position unlabeled). Where the numbers come from: the 1756 modules (1 to 20; 1 to 36 on the
1756-IF8) and the 1734 ones (0 to 7) as printed on their terminal blocks; the 5069 ones 0 to 17
(printed on the 5069-IB16's block; on the 5069-OB16's the same 18 positions counted from the
top, as its diagram prints no numbers).</li>
<li><b>The 1769 modules' numbers are positions, not printed
numbers</b>: Rockwell prints no screw numbers on a 1769 terminal block, so its 18 positions are
numbered 1 to 18 from the top, the right and left columns taken in turn, as the door label lays
them out; the 1769-OF2's blacked-out positions (1 to 4 and 15 to 18, no screw) have no pin.
Each module's description names the Rockwell publication and page its terminals are from
(installation instructions and user manuals of 2000 to 2022): check them against the module's
door label before wiring. An analog channel's voltage and current terminals (VOUT-0 and
IOUT-0, V in 0+ and I in 0+) are both that channel's point; its returns (i RTN-0, V/I in 0-)
are not points. The 1756-IF8 is drawn for single-ended wiring (channel x on IN-x). The 1734 POINT
I/O modules from before 0.29 keep their terminals 0 to 7. Edit block renames any terminal.
Numbering wires by their PLC address and <b>Import I/O
list...</b> go by the point written beside the pin, not by the pin's name (position 11 of a
1769-IQ16 in slot 4, IN 8, is I:4/8); the wiring list and the terminal wire labels name a
module's pin by its screw number (<b>K201:11</b>, <b>PLC201:11</b>). Every symbol is drawn by
KanzonasCAD from the standard conventions, none copied from a maker's or another program's
drawings.
A symbol of yours with the same name replaces a built-in one.</li>
</ul>
<h3 id="iec-60617-symbols">IEC 60617 symbols</h3>
<ul>
<li><b>IEC 60617 symbols</b>: a project can draw with IEC symbols instead of JIC ones:
<b>Symbol standard</b> in Project properties (Schematic tab, also Schematic settings...), JIC/NFPA
(US) or IEC 60617. Every project from before 0.29, and a new one, is JIC (a template saved
with IEC gives new projects IEC). The IEC set, in the IEC categories, each named "(IEC)":
relay, contactor and timer coils (a rectangle; the timer's with its delay box), make and break
contacts and on-delay timed ones, pushbuttons (make, break), emergency stop, two-position
selector switch, pushbutton contact blocks, fuse, circuit breaker and disconnector 1-pole,
thermal overload and its break contact, indicator lamp, motor (M 1~), solenoid valve coil,
control transformer, 3-pole circuit breaker, disconnector, fuses, contactor main contacts and
thermal overload, motor 3-phase (M 3~), terminal and protective earth. In an IEC project,
<b>Insert symbol...</b> offers these in place of the JIC symbols they stand for, and in a JIC
project the JIC ones; the program's other symbols (PLC modules, drives, power supply,
distribution blocks, connectors and arrows) and your own are offered in both. They are laid out
as the JIC ones are, for horizontal rungs (pins left and right, 1/2 inch apart; three-pole ones
with L1/T1 on top). In an IEC project, device tags are made of <b>IEC 81346-2 letters</b>
instead of the US prefixes (Device tags, below): K601 for a relay, Q601 for a contactor, S601
for a pushbutton, X601 for a terminal strip; the JIC and other symbols placed in it too.
Contacts, cross-references, terminals, wire numbers and reports work the same. Changing the
standard leaves the symbols already placed as they are. When unlocked devices have tags made of
the other standard's letters, OK asks <b>Retag the unlocked devices with the IEC 81346-2
letters?</b> (or the JIC letters, going back): <b>Yes</b> gives them all the new letters, each
keeping its page and count when that number is free (CR601 becomes K601; of a relay CR601 and
a timer TR601, the second in the sheet's order becomes K602), in the same single Undo step as the change of standard; their contacts, terminals
(TB601-1 becomes X601-1), cross-references and arrows follow, and locked tags are never
changed. <b>No</b> keeps their tags (Renumber sheet gives a sheet's the new letters later).
<b>Cancel</b> cancels the whole Project properties change. With no such tags it doesn't ask,
nor with Number tags automatically on: the unlocked devices then take the new letters in the
same step.
A device or contact with no tag yet shows the project's letter and a question mark: K?, X?,
Q? in an IEC project (CR?, TB? in a JIC one), and so does every report that names it (the
wire list, the terminal strip list and plan, the device wiring list, the pull list).</li>
</ul>
<h3 id="panel-footprints">Panel footprints</h3>
<ul>
<li><b>Panel footprints</b>: the outline of a real part, at real size, for panel layouts.
KanzonasCAD comes with generic ones at typical sizes, in the Generic categories: breakers 1, 2
and 3 pole, fuse holders, a motor protector, a surge protector and a rotary disconnect
(Protection); contactors, an overload relay, plug-in relays with their bases, a slim interface
relay and a timer relay (Control); 24 VDC power supplies of 2.5, 5 and 10 A; terminal blocks
(2.5, 4 and 10 mm2, ground and fuse terminals), an end plate and an end stop (Terminals); a PLC
processor and an I/O module (PLC); control transformers of 100, 250 and 500 VA (Transformers,
for the back panel); 22 mm pushbuttons, pilot lights and selector switches and a 40 mm
emergency stop (Door devices); M12 connectors, male and female (Connectors, 0.31.1: <b>M12
A-coded 5-pin male</b> and <b>female</b>, <b>M12 D-coded 4-pin male</b> and <b>female</b>),
each a face view drawn to scale as seen from the mating side with the coding key up: the
coupling nut (14.8 mm A-coded, 15.5 mm D-coded), the M12 thread, the contact carrier with its
keys, the contacts on a 5 mm circle, numbered. On both codings the male's pins run 1 upper
right, 2 upper left, 3 lower left, 4 lower right (counterclockwise) and the female's
sockets, its mirror image, 1 upper left, 2 upper right, 3 lower right, 4 lower left
(clockwise), the key between 1 and 2; the A-coded one has 5 in the middle, the D-coded one
no middle contact, a wider key and a second, small key between 2 and 3, as Phoenix Contact's,
binder's and Murrelektronik's drawings show them. Seen from the back (the wiring side) a face
turns the other way: the male from the back reads as the female's face. The tag goes under
it.
DIN-rail devices are 18 mm a pole and about 90 mm tall; each one's
description gives its size. They are typical, not any maker's: for a part you buy, draw its
own from its maker's drawing (Make block), or Edit block one of these and save it under your
own name. In the Allen-Bradley categories (0.29): PowerFlex 525 drives by frame, A to E, at
the widths and heights Rockwell publishes nominally (check its dimension drawing for the
mounting holes), and outlines of a 1769 I/O module and controller, a 1756 module and
chassis of 4, 7, 10, 13 and 17 slots, a 5069 module and a 1734 POINT I/O module on its base,
each named "(approximate)": their sizes are approximate, so draw them from Rockwell's dimension
drawings before laying out a real panel. A footprint of yours with the same name replaces a
built-in one.</li>
</ul>
<h3 id="parts">Parts</h3>
<ul>
<li><b>Parts</b>: a manufacturer and catalog number linked to a schematic symbol and a panel
footprint. Placing a part fills in its manufacturer, catalog number and description. Built in
(0.29), marked "(built in)" in the Parts tab: Allen-Bradley parts by catalog number, each with
its symbol and footprint: 100-C contactors (100-C09D10 to 100-C43D00, 120V AC coil) and
their 100-FA11 and 100-FA20 auxiliary contacts, 140M-C2E motor protection circuit breakers
(1.6 A to 16 A) and the 140M-C-AFA11 auxiliary contact, the E300 electronic overload relay
(its catalog number depends on the modules chosen: left blank), 700-HA plug-in relays (120V AC
and 24V DC coils), 800F-X10 and 800F-X01 contact blocks, 1492-J3, J4 and JG3 terminal blocks
with the 1492-EBJ3 end barrier and 1492-EAJ35 end anchor, 1606-XLP power supplies (30, 50,
100 W), PowerFlex 525 drives (480V, 0.5 to 15 HP), the PLC modules above, the 1756-L83E and
1769-L33ER controllers, the 1756-PA72 power supply, 1756 chassis and the 1734-AENT adapter.
Each Allen-Bradley part's notes say what to check in Rockwell's selection guide before ordering (coil
voltage, current range); where no footprint of its own is built in, it uses the generic one
nearest its size. Also four generic parts (0.31.1), with no maker or catalog number: <b>M12 5-pin A-coded
connector, male (pins)</b> and <b>female (sockets)</b>, <b>M12 4-pin D-coded connector, male
(pins)</b> and <b>female (sockets)</b>, each its coding's M12 connector symbol with the
footprint of its gender (<b>Assign part...</b> on a placed connector says which it is).
Assign part... offers them for the devices of their symbols. A built-in part
can't be deleted; changed (double-click it), your copy takes its place.</li>
<li><b>Contacts in one part</b> (a part's window): how many contacts one of the part gives, 1
unless set. An auxiliary block with 1 N.O. and 1 N.C. gives 2, and the bill of materials counts
a device's contacts of the part by it.</li>
<li><b>A symbol and a footprint with the same name</b> (a starter's schematic symbol and its
panel footprint, both "Starter") stay apart in a project: placed from the Library, made with
Make block, brought in by Import I/O list or pasted, the one that comes second is kept as
"name (footprint)" or "name (symbol)", so a footprint never takes a symbol's drawing, or the
other way round. Everywhere you read it, it goes by its own name: the Properties panel, the
bill of materials, Trace, Devices without a footprint, a footprint label showing its block's
name, the Library. Edit block..., Block properties..., Update blocks from library..., Save to
library as part and saving a changed block find each by its own name and kind. In a DXF
export a block name stands for one block only (AutoCAD's names don't say what kind a block
is), so there the second one keeps its "name (footprint)" (or "name (symbol)") block name;
opened again in KanzonasCAD it is the same footprint. A project saved by an earlier version
in which one had already taken the other's place (its symbol copies on schematic sheets
drawing the footprint, or its footprint copies on panel sheets drawing the symbol) is mended
when it opens: the lost one comes back from your library, its copies drawn with it again, and
the command line says so (one step: Undo takes it back). When your library hasn't got it, its
copies stay as they are and the command line says which.</li>
</ul>
<h3 id="extra-parts">Extra parts (Add part)</h3>
<p>A device is often bought with parts its symbol doesn't draw: a disconnect with its 4th pole,
handle, shaft, terminal shields, monitor contact and fuses. Each goes on the bill of materials
under the device's tag, and the ones you draw on the panel get footprints of their own.</p>
<ul>
<li><b>Extra parts</b> (a device's attributes window: double-click the device): a table of the
parts bought with it, one a row, with the quantity, manufacturer, catalog number and
description (4 fuses: Qty 4).</li>
<li><b>Add part</b>: adds a row to type into.</li>
<li><b>From library...</b>: adds one of your library's parts (type in the filter to find
it).</li>
<li><b>Remove</b>: takes off the selected rows.</li>
<li><b>Footprint</b>: tick it for a part drawn on the panel (the 4th pole beside the
disconnect).</li>
<li><b>Until it's placed</b>: Check project lists it under Devices without a footprint
("DS201's 194R-30-NJ has no footprint on a panel sheet").</li>
<li><b>Placing an extra part's footprint</b>: Insert offers the device first when the
footprint's catalog number is the part's ("Enter for DS201's 194R-30-NJ"). Or type the
device's tag: once the device has its own footprint, the next one is its part waiting for a
footprint.</li>
<li><b>What the footprint shows</b>: the device's tag and the part's catalog number.</li>
<li><b>Not a duplicate</b>: a device's own footprint and its parts' footprints are one each.
Check project calls it a duplicate only when two footprints draw the same thing (two of the
device, or two of one part).</li>
<li><b>A part taken off</b>: its footprint stays, framed orange as a footprint of no device
and listed by Check project under Footprints with no schematic device ("Footprint DS201 (194R-30-NJ): DS201 has no part 194R-30-NJ"), and
counted on its own on the bill of materials until you delete it or add the part back.</li>
<li><b>Drawn as a contact instead</b>: the 4th pole can also be the disconnect's contact on
the schematic, with a catalog number of its own. It is then on the bill of materials as a
contact block is, and its footprint is placed the same way (type the device's tag), as that
contact's part.</li>
<li><b>In a library part</b>: a part's window (Library panel, Parts) has the same table, so a
disconnect part brings its extra parts with it whenever you use it.</li>
<li><b>Save to library as part</b> on a device keeps its extra parts in the part.</li>
</ul>
<h3 id="torque-specs">Torque specs</h3>
<p>A part can carry the torque its terminals are tightened to. The part in your library is the
master: every device placed or assigned with it gets a copy, and you can change a device's
copy without changing the part.</p>
<ul>
<li><b>Torque specs</b> (a part's window: Library panel, Parts, Edit part... or New
part...): a table, one spec a row, with the terminals it is for, the torque in N&middot;m and
in lb-in, and a note.</li>
<li><b>Both units</b>: type the torque in either column and the other fills itself in
(0.5 N&middot;m shows 4.4 lb-in; 7 lb-in shows 0.79 N&middot;m). What you typed is kept as
you typed it, so 7 lb-in stays 7 lb-in.</li>
<li><b>A value or a range</b>: 0.5, or 0.5-0.6 (also 0.5 to 0.6).</li>
<li><b>Terminals</b>: the terminals the spec is for (L1-L3, T1-T3; A1, A2). Left blank, it
is for all of them; the report shows All.</li>
<li><b>Note</b>: what the spec depends on. A terminal whose torque changes with the wire
size or a ferrule gets a row for each, its size in Note (14-12 AWG; 10 AWG).</li>
<li><b>Add row</b> adds a row to type into; <b>Remove</b> takes off the selected rows.</li>
<li><b>On a device</b> (its attributes window: double-click it): the same table, filled in
from its part. Change it there to change that device only. Beside the buttons it says
<b>Same as its part</b> or <b>Changed on this device</b>.</li>
<li><b>Use the part's</b>: puts the part's specs back on the device.</li>
<li><b>Picking another part</b> in the attributes window (double-click it in the list)
brings that part's specs with it.</li>
<li><b>Footprints</b>: a footprint linked to a schematic device has its device's specs, so
its window has no table. A panel part with no schematic device (a power supply drawn only
on the panel) has its own.</li>
<li><b>Changing the part later</b> changes the devices placed from then on; devices already
placed keep the specs they have (as with the rest of a part: see Assign part to give them
the part again).</li>
<li><b>Save to library as part</b> on a device keeps its torque specs in the part.</li>
<li><b>The report</b>: <b>Torque specifications...</b> (Reports menu; Output and Panel tabs:
Reports) lists each part's specs, a line per spec, in N&middot;m and in lb-in, with its
devices' tags together (M1, M2; TB1-1 to TB1-12). Devices whose specs were changed get lines
of their own.</li>
<li><b>Saving it</b>: <b>Save as CSV or Excel...</b> in its window.</li>
<li><b>On sheets</b>: <b>Report sheet...</b> (Torque Specifications) draws it on sheets of the
project, and <b>Update report sheets</b> draws it again.</li>
</ul>
<h3 id="the-library-popup">The Library popup</h3>
<p>The <b>Library</b> opens as a popup window, as AutoCAD Electrical's icon menu does, so the
drawing keeps the whole width: <b>Insert symbol...</b> (Schematic tab) opens it on its Symbols,
<b>Insert footprint...</b> (Panel tab) on its Footprints, and <b>Library...</b> (Library menu)
as you left it; its Parts tab lists your parts. Type in its search box to find one.
Double-click a symbol or footprint (or select it and click <b>Insert</b>): the popup gets out
of the way and you click where it goes; type R to turn it 90 degrees, F to flip it
horizontally (left and right swap) or V to flip it vertically (upside down) first, as it is
on the drawing however it is turned.
Once it is placed, <b>Enter</b> (or Space) inserts the same symbol again, with a tag of its
own.
A symbol with pins is held by its <b>first pin</b> (L1 on a 3-pole device, 1 on a contact, A1 on
a coil): the point you click is where that pin goes, so click the pin or wire it is to join (a
3-pole fuse clicked on a disconnect's T1 meets T1, T2 and T3 with its L1, L2 and L3). The
command line says which pin it is held by; type B to hold it by the next pin, and after the
last, by its base point (the middle of the library's symbols). Footprints are placed by their
base point. Once placed, a symbol's grip (the one that moves it) is its first pin too, where
a wire joins it, not its middle. Turned (R) and flipped (F, V) as you like, a symbol with several pins clicked onto
wires or pins flips itself when that lands more of its pins: a 3-pole symbol turned either way
onto a bus running up and down lands every pole on its own wire (the preview shows it as it
will go). The popup opens again where you last put it. The JIC symbols' tags sit at one
height above the wire (all the three-pole devices at one, all the one-line symbols at
another), so the tags of symbols side by side line up; a project started before 0.16 takes
the new heights with <b>Update blocks from library...</b>. A symbol turned sideways shows its
tag beside it, read across, starting at its spot and running away from the symbol (clear of
its poles), and its ratings (Rating, Amps, Volts...) one under the other from their first
spot, read across too. Select a symbol to see a grip on its tag (and on a Rating or other attribute it
shows at one spot): drag it anywhere, and it stays there on that copy, following the symbol
when it is moved or turned (Undo puts it back). In the Parts tab, Insert asks whether to place
the part's symbol or its footprint.</p>
<p><b>Edit part...</b> (the Parts tab: select a part and click it, or right-click the part, or
double-click it) opens the part's window to change its manufacturer, catalog number,
description, symbol, footprint and extra parts: a catalog number typed wrong is put right
there, with no need to make the part again. Projects already using the part keep the copy
they have (see Assign part).</p>
<h3 id="saved-circuits">Saved circuits</h3>
<p>A circuit you draw again and again (a motor starter rung, a 3-wire control, an E-stop
string, a pilot light) can be kept in the library and placed whole, as AutoCAD Electrical's
circuit builder does:</p>
<ol>
<li>Select it (symbols, wires, text, lines, a ladder: anything on the sheet), then <b>Save
circuit...</b> (Library menu; also on the menu of the Schematic tab's Insert symbol button;
typed SAVECIRCUIT or CIRCSAVE). Click its base point, the point it is placed by (Enter: the
lower left corner of what is selected, moved onto the 1/8" grid its pins and wire ends are on,
so that placed by a grid point its pins land on the grid too), and give it a name, a
category (Motor control, Lighting...) and a description. It is a file of its own in the library's <b>circuits</b>
folder, in the first library or, with Save new blocks and parts to the second library ticked,
the second, with its own copies of the blocks it uses and its layers; a circuit of that name
already there is replaced once you say so.</li>
<li><b>Insert circuit...</b> (Library menu, and Insert symbol's button menu; typed
INSERTCIRCUIT or CIRCUIT) lists the circuits of both libraries by category, each with its
picture (drawn from the circuit itself), and a bigger picture of the one selected with what it
holds; type in its search box to find one. <b>Rename...</b> changes a circuit's name, category
or description; <b>Delete</b> takes it out of the library (drawings it was placed in keep what
it put there). Double-click one, or <b>Insert</b>: it follows the mouse; type R to turn it 90
degrees, S then a number to scale it, and click where its base point goes. Enter afterward
places the same circuit again.</li>
</ol>
<p>Placed, it is one step (Undo takes it all back): every device takes a new tag of the sheet's
page, the lowest free ones (CR101 saved on page 1 is CR701 on page 7, and never a tag already
taken; a tag you typed and locked stays as it is) and a new hidden id; each contact whose
coil came with it belongs to the new coil, so its cross-references work at once, while one
whose device was left out is placed on its own, its tag cleared (double-click it to link it);
its wires take the sheet's numbers, as if drawn there (numbers you typed and locked stay); its
off-sheet connectors and source and destination arrows take new names, the same within the
circuit, so a pair in it stays a pair and none joins a wire of the drawing by accident; its
terminals number themselves on their strips; its tags and footprint labels take this
project's heights; and the sheet's wires under its symbols are cut to them, as Paste does. A block the project already has keeps its own drawing.</p>
<h3 id="udts">UDTs</h3>
<p>A <b>UDT</b> (a user-defined type, as in PLCs and Ignition) is a circuit type: a whole motor
circuit, say, with <b>choices</b> (a manual motor starter or fuses), <b>optional parts</b> (a
line reactor, a load reactor), <b>values</b> (horsepower, volts, phase, the motor's FLA) and
<b>ratings</b> worked out for its devices. Placed, it is ordinary devices, wires and text, "as
if it was a bunch of individual parts like normal": each device has its own tag, its wires
their numbers, its contacts their cross-references, and reports, terminal strips and parts see
them as any others. What ties them together is kept with the sheet, so the UDT can be changed
and rebuilt in place. Two styles of motor circuit are two UDTs.</p>
<p>Two come with the program (read-only, as the built-in symbols are: editing one saves your
own copy, which takes its place): <b>Motor circuit, VFD</b> (disconnect; manual motor starter
or fuses; line reactor, optional; variable frequency drive; load reactor, optional; terminals;
three-phase motor) and <b>Motor circuit, full-voltage starter</b> (disconnect; fuses or a
circuit breaker; contactor; overload; terminals; motor; and the contactor's coil and the
overload's contact on a control rung, linked to them). Both are drawn for power running left
to right, L1, L2 and L3 1/2" apart, their base point at the incoming end of L1.</p>
<ul>
<li><b>Insert UDT...</b> (Library menu, and Insert symbol's button menu on the Schematic tab;
typed INSERTUDT or UDT) lists the UDTs by category with a picture. Pick its choices (a list
for each, a tick for an optional part) and values: the picture shows it as it will be.</li>
<li><b>Insert</b>: it follows the mouse; type R to turn it 90 degrees (any way round: its tags and
ratings stay readable), S then a number to scale it, and click where its base point goes. It
is placed as a saved circuit is (new tags of the sheet, contacts linked to their own coil, the
sheet's wire numbers, wires under its symbols cut), in one step. Its contacts are numbered on
their devices as any contact placed is (the overload's 95-96).</li>
<li><b>Terminal strip</b> (in Insert UDT, for a UDT with terminals, such as the motor
circuits' field terminals): one of the project's strips (TB101, X101... with how many
terminals each has), <b>New strip</b> (the next free strip tag of the sheet's page), or
<b>None yet</b> (the terminals show TB?, X? in an IEC project, for a strip given later). On a
strip, its terminals take that strip's lowest free numbers, in the UDT's order (L1, L2, L3), a
spare's number taken too, and are linked to its Terminal strip symbol when it has one. The
project remembers the choice: the next Insert UDT offers it first.</li>
<li>In a project of <b>IEC 60617</b> symbols (Project properties), each device of a UDT is
placed as the IEC symbol standing for its JIC one (disconnector, fuses, breaker, contactor,
thermal overload, motor, terminals, the coil and its contact), where that symbol has the same
pins in the same places, so every wire still lands on its pin (all of the built-in ones do);
a device with no IEC symbol here (the drive, the manual motor starter, the reactors) stays JIC.
Its tags take the project's IEC 81346-2 letters (Q101, F101, M101, T101 for the drive, R101 for
a reactor). Update from UDT... brings a UDT placed before the project's standard changed to
the new symbols, each keeping its tag.</li>
<li><b>UDT properties...</b> (Library menu; typed UDTPROPS): select any object of a placed
UDT, then change its choices, its values and its ratings. It is rebuilt in place, in one step
(Undo takes it back): devices that stay keep their tags and wires their numbers; those of a
choice no longer made are erased; those added take the sheet's next tags; an optional part
left out is bridged by straight wires, so the circuit stays connected. Moved or turned whole
(Move, Rotate), it is rebuilt where it now is.</li>
<li>A member <b>edited by hand</b> (moved on its own, an attribute typed, a part assigned) keeps
the edit: where the rebuild would take it away or replace it, it is left as it is, no longer
part of the UDT, and the window says so before anything changes (erase it if it isn't wanted).
A member erased by hand isn't put back.</li>
<li><b>Copies</b> of a placed UDT (Copy, Ctrl+C and Ctrl+V, Paste with Enter where it was
copied from, Ctrl+drag, Duplicate sheet, into another sheet or another project) make a new
placed UDT: the same UDT, the same choices, values and ratings (those overridden too) as the
one copied, with its own new tags, wire numbers and terminal numbers (on the same strip), its
contacts on its own devices. UDT properties..., Update from UDT... and applying to all treat
it as any other. A copy needs all of the UDT's symbols (its wires may be left behind: those
count as erased by hand); a copy of only some of them, Mirror and Array copies are plain
parts.</li>
<li><b>Detach UDT</b> (Library menu; typed DETACHUDT): the selected placed UDTs become plain
parts, nothing changed on the drawing.</li>
<li><b>Make UDT...</b> (Library menu; typed MAKEUDT): select a circuit you drew, click its base
point (Enter: the lower left corner of what is selected) and give it a name, a category and a
description; the <b>UDT editor</b> opens. Insert UDT's <b>New from saved circuit...</b> makes
one from a circuit saved with Save circuit..., and <b>Edit...</b> opens the editor on any UDT.
In the editor, select objects under Members and choices, then:
<b>Make optional...</b> (left out, straight wires bridge each pin to the pin across, L1 to T1);
<b>Make a choice...</b> (what is selected becomes its first alternative); with the choice
selected, <b>Add alternative...</b> (a symbol of the library put where the first one is, held
by its first pin, with a short wire from each of its pins to where the first one's pin of the
same name was); <b>Default</b> (the alternative chosen to start); <b>Remove</b>. The Values tab
lists its values and their defaults; the Rating rules tab, each device's rated attributes
(RATING, AMPS, HP, VOLTS, FLA) and how each is worked out. Save keeps it in the library's
<b>udts</b> folder (the second library, with Save new blocks and parts to the second library
ticked); Delete in Insert UDT takes one of yours out (drawings it was placed in keep what it
put there).</li>
<li><b>Update from UDT...</b> (Library menu; typed UPDATEUDT): a change to a UDT in the library
never reaches placed ones by itself. This brings the placed UDTs (those with an object
selected, else all of the project) to their UDT as it now is, listing what will change first:
members added, removed or replaced (a device replaced keeps its tag). Each keeps its own
values, rating rules and ratings unless <b>Also give them the UDT's values and rating
rules</b> is ticked; even then, their overridden ratings stay unless <b>...and replace their
overridden ratings</b> is ticked too.</li>
</ul>
<p><b>Ratings</b> are worked out automatically and can be overridden. From the horsepower,
volts and phase, the motor's full-load current is taken from the NEC's tables (Table 430.250
for three-phase motors at 200, 208, 230, 460 and 575 V; Table 430.248 for single-phase motors at
115, 200, 208 and 230 V; a nameplate voltage takes its table column, 480 V the 460 V one, as
430.6(A)(1) says). Each device's rating then follows its rule: a value copied (HP, VOLTS), the
motor's table current, its FLA (typed as a value, else the table's), or a percent of the table
current rounded up to the next standard size (240.6(A); fuses also 1, 3, 6 and 10 A). The
built-in UDTs start at Table 430.52's most: dual-element fuses 175% of the table current,
inverse-time breakers 250%; the disconnect at 115% (430.110(A)) rounded up to a switch size (30,
60, 100, 200 A); the manual motor starter, overload and reactors at the motor's FLA. The percent
is the UDT's own: type 150 for your shop's rule, or a drive maker's in its place. A motor size
or voltage the tables don't have gives no current: type the FLA, or the rating. <b>Check the
ratings against the code edition in force</b>; conductor sizes are not worked out.</p>
<p>In UDT properties, type over a rating's value to override it: it is kept through every
rebuild, shown as overridden, until <b>Back to automatic</b>. A rating typed on the drawing
(double-click the device) counts as overridden too. Values and ratings are each placed UDT's
own (the owner: "ratings of the motor ckts should have the option of being applied to all
instances but not by default, as most will have at minimum, subtle differences"): changing the
horsepower of one changes only that one. Tick <b>Apply these values and ratings to all ...
other placed ...</b> to give every other placed UDT of the same name this one's values, rules
and overridden ratings; what will change is listed first, and it is one step. Their own
overridden ratings stay unless <b>Also replace the ratings overridden on those</b> is ticked.</p>
<h3 id="making-your-own">Making your own</h3>
<ol>
<li>Draw it, or open the manufacturer's DXF and copy the view you want into your drawing
(Copy, then Paste).</li>
<li>A footprint must be real size: <b>Scale</b>, pick a base point, type R (Reference), pick
the two ends of a dimension you know (the part's width say) and type its real length
(<code>45mm</code> or <code>1.77</code>).</li>
<li>Select it and use <b>Make block</b> (B). Pick the <b>base point</b> (the point it is placed
by), then fill in the name, kind (schematic symbol or panel footprint: it starts on panel
footprint on a panel sheet, on schematic symbol otherwise), category and description, and,
if you like, its manufacturer, family, series and catalog number (see below). For a symbol also: its part in cross-references (a device on its own, a coil or
operator with contacts elsewhere, or a contact), the contact type (or <b>Lamp</b>, an
illuminated pushbutton's light: Contacts and cross-references), the tag prefix (CR, M, PB...),
what wire numbers do through it (nothing; a distribution block; an off-sheet connector: see
Wire numbers) and the pin names, and whether the <b>pin names show on the drawing</b>
(ticked to start for a symbol you make: its terminal numbers, 13, 14, A1, written just inside
each pin, above the wire or beside it, read across however the symbol is turned; untick it
when your drawing already has them as text). Block properties changes it later (Update
blocks from library brings it to a project), and on one copy it is <b>Pin names</b> in the
attributes window's Shown on the drawing (or Show or hide attributes).</li>
<li>For a symbol, click each <b>pin</b> in order and press Enter, then click where the
<b>tag</b> goes (Enter puts it above). For a footprint, click where its <b>label</b> goes
(Enter puts it just above the drawing, at the middle of its top edge). A footprint made from
a drawing that sits on a DIN rail takes its rail point where the rail's centerline crosses
the drawing, so it lands on a rail as it was drawn on one (with no rail under it, the middle
of the drawing).</li>
</ol>
<p>It is saved to your library and, unless you untick it, the selected objects become the
block (a device symbol's copy tagged as Insert tags one: CR601 on page 6). <b>New part...</b> then links a manufacturer and catalog number to the symbol and the
footprint.</p>
<h3 id="assign-part">Assign part</h3>
<p><b>Assign part...</b> (Library menu, the Panel tab's Parts): select the devices
(every contactor on the sheet, say), then pick one of your library's parts for them, from those
made for their symbols, filtered as you type; every selected device using the part's symbol takes
its manufacturer, catalog number and description, in one step, and keeps its tag. Type your
<b>brand</b> there (Allen-Bradley, Siemens...) and its parts are listed first in this project.
The project keeps its own copy of each part it uses, so changing or deleting a part in the
library never changes a drawing. <b>Save to library as part</b> (Library menu) does the other
way round: select one device with a catalog number and it is saved to your library as a part,
with its manufacturer, description, symbol and the footprint linked to it (saving it again
updates that part).</p>
<p>Double-click a placed symbol or footprint to change its tag, description, manufacturer and
catalog number, or pick one of the library's parts for it. Fuses, circuit breakers,
disconnects, overloads, motors, the control transformer, the VFD and the power supply also
have a <b>Rating</b> (30A, 5HP, 500VA...): typed there, it shows <b>in a fuse's box</b> (in
each of a three-pole fuse block's), and under the other symbols (at one height for every
one-line symbol and another for every three-pole one, so a row's ratings line up), and on the bill of materials it is added to the description (two fuses without a catalog
number but with different ratings are different lines). A project started before 0.16 gets the
Rating with <b>Update blocks from library...</b>. They also have a field for each of their
ratings, as applies: a motor <b>Horsepower</b>, <b>Volts</b> and <b>Full-load amps</b>; a drive
and a starter Horsepower, Volts and <b>Amps</b>; breakers and disconnects Amps and Volts; fuses
Volts (their amps are the Rating in the box); overload heaters Amps; the control transformer
<b>VA</b>, <b>Primary volts</b> and <b>Secondary volts</b>; the power supply Volts and Amps. A
plain number gets its unit on the drawing (5 shows as 5HP, 460 as 460V, 7.6 as 7.6A FLA);
anything else (1/2 HP, 480V 3PH) shows as typed. They show under the Rating, each on a line of
its own; an empty or hidden one leaves no gap. The bill of materials adds them to the
description (a 5HP motor and a 10HP one are different lines). A project started before 0.17.5
gets them with <b>Update blocks from library...</b>. Its <b>Shown on the drawing</b>
boxes choose which of its attributes (its tag, a terminal's number, an imported block's
location, rating...) show on this copy; a hidden one keeps its value, and reports still use
it. Beside each is its <b>Angle</b>, the angle its text is drawn at on the drawing (the arrows
turn it 90 degrees at a time): turned, it turns with the symbol when the symbol is turned
afterward, as in AutoCAD; set back to the symbol's own angle, it is drawn as the symbol draws
it again (the tag read across). <b>Show or hide attributes...</b> (Library menu; Schematic tab: Symbols, Panel tab:
Footprints) does the same for every selected symbol and block at once: each attribute any of
them shows (and their other attributes) is ticked when shown on all of them, unticked when
hidden on all, partly ticked when it differs (left so); one undoable step. <b>Tag side</b> (TAGSIDE, TSD; Library menu next to
it; Schematic tab: Symbols, under More) moves the tags of every selected symbol at once: <b>Left</b>,
<b>Right</b>, <b>Above</b> or <b>Below</b> puts each tag (and a strip terminal's number, under
its tag) just past that side of the symbol's drawing, read across and justified away from it
(on the right: left-justified); <b>Default</b> puts them back as the block has them; <b>J</b>
then <b>Left</b>, <b>Center</b> or <b>Right</b> changes only their justification, the text
staying where it is. One undoable step; each copy keeps its own, and it is saved with the
project. <b>Explode</b> (X) turns placed
blocks back into plain lines and texts. Delete in the Library panel removes your own symbols,
footprints and parts (the built-in symbols and footprints stay).</p>
<p><b>Other attributes on a symbol:</b> under its Shown on the drawing boxes, a symbol's window
lists its other attributes, none ticked to start, so only the tag shows: its description,
manufacturer and catalog number, its block's Joined lines (see Joined lines), and every
attribute it has a value for (IPA, a rating with no spot of its own). Ticked, each is written
under the tag, one a line, at the tag's size; drag one by its grip to put it elsewhere. Show or
hide attributes... ticks them on many symbols at once.</p>

<h3 id="manufacturer-family-series">Manufacturer, family and series</h3>
<p>Every symbol and footprint can say who makes it, in three optional fields (Make block asks
for them; <b>Block properties...</b> changes them). They are only for finding and grouping
blocks: nothing else depends on them, and you can leave any of them blank.</p>
<ul>
<li><b>Manufacturer</b>: the company whose name is on the part's label: Allen-Bradley
(Rockwell Automation), Siemens, Schneider Electric, Phoenix Contact...</li>
<li><b>Family</b>: the product line within that manufacturer: ControlLogix, CompactLogix or
PowerFlex 525 (Allen-Bradley); SIMATIC S7-1500 (Siemens)...</li>
<li><b>Series</b>: the line or generation within the family, when the maker uses one. For
Rockwell it is the hardware series letter on the label (Series A, B, C...); other makers use
"series" for a sub-line of a family. Leave it blank if you don't need it.</li>
<li><b>Catalog number</b>: the manufacturer's part number for this exact part, as on its label
and in its catalog (1756-A10, 1769-L33ER, 3RT2015-1BB41...). Placing the block fills it in as
the placed copy's catalog number (CAT), as a part does. Give one when the block is one part
(a footprint usually is); leave it empty for a generic symbol many parts use, and link those
parts to it with <b>New part...</b> instead. A footprint placed with Insert takes its block's
catalog number, manufacturer and description, the project's copy of the block first (as
Block properties set them there), and a device it is linked to with none doesn't blank them.
Linked to a device that has a different catalog number, the footprint takes the device's
(and the device's manufacturer, or none), and the command line says so: change one of them
so they agree. The built-in footprints have no catalog number of their own: place a part, or
give the block one with Block properties.</li>
</ul>
<p>Makers name things differently, and there is no one right way: pick a way of writing each
name and keep to it (Allen-Bradley or Rockwell Automation, not both), so your blocks group
together. Each field offers what your library already holds (the families of the
manufacturer typed, the series of that family); the list grows from what you type. The
<b>?</b> button beside Manufacturer opens this section.</p>
<p>In the Library popup, the search box also finds a manufacturer, family or series, and the
two lists above the symbols (<b>All manufacturers</b>, <b>All families</b>) show only one
manufacturer's blocks, or one family's; the manufacturer list also filters the Parts tab. The
third list, <b>All phases</b>, shows only the <b>Three-phase</b> blocks or only the
<b>Single-phase and control</b> ones. A block is three-phase when it has pins L1-L3, T1-T3 or
U, V, W, or says 3-pole, 3-phase or 3ph in its name or description (the breakers,
disconnects, fuses, contactor power contacts, overloads and starter of three poles, the
three-phase motor and the drive); <b>Phases</b> in its Properties... (Automatic, Three-phase,
Single-phase or control) sets it when that guess is wrong. A
block's tooltip shows all three. Placing a block whose manufacturer is set fills in the placed
copy's manufacturer (as a part does; a part's own manufacturer wins), and <b>New part...</b>
with a symbol or footprint selected in the Library starts the part with that block and its
manufacturer.</p>

<h3 id="changing-a-library-block">Changing a library block</h3>
<p>Select a symbol or footprint in the Library popup (or one placed in the drawing) and use:</p>
<ul>
<li><b>Properties...</b> (a button in the Library popup, its right-click menu, or
<b>Block properties...</b> in the Library menu): the details Make block asked for, filled in:
name, category, description, manufacturer, family, series, for a footprint its <b>Label text
sizes</b> (each label line's size; see Footprint label) and, for a symbol, its part in
cross-references, contact, tag prefix, wire numbers through it and its pin names in order
(renaming pins; Edit block adds or removes them). Those last are grayed out on a panel
footprint (Make block makes one when you are on a panel sheet): change its <b>Kind</b> to
<b>Schematic symbol</b> to give it a tag prefix and the rest (it gets a tag spot above its
drawing; Edit block... adds its pins); the kind can change either way. Renaming it saves it
under the new name, removes your file under the old one and points your parts at the new
name.</li>
<li><b>Edit block...</b> (a button in the Library popup, its right-click menu, or the Library
menu, the Schematic tab's Symbols group, the Panel tab's Footprints group and the Block tab,
for a block selected in the drawing): the library's
copy of the block opens in a tab of its own, <b>Block: name</b>, as AutoCAD's Block Editor
does. Change it with every normal command (Move, Copy, Trim, Text, grips, Undo...). The cross
is the <b>base point</b> (on the locked layer BLOCK BASE POINT); each green text on layer BLOCK
PINS is a <b>pin</b>: its insertion point, marked with a small ring, is where wires attach, and
its text is the pin's name (edit the text to rename it, move it with its grip, copy it to add
a pin, erase it to remove one). <b>Add pin</b> (ADDPIN, PIN, AP; Library menu and the Block
tab, in that tab) adds pins by clicking: click where the pin goes (the
snaps help: a line's end), then type its name or press Enter for the one offered (one more than
the highest number: 15 after 13 and 14, A3 after A1 and A2); it goes on with the next pin until
Enter or Esc. A name already there is asked again. <b>Pins...</b> (the same places) lists the
pins in their order, with each one's name and place (X and Y in inches from the base point):
double-click a name or a place to change it (a pin put in the wrong spot: type where it goes);
drag a row, or <b>Move up</b> and <b>Move down</b>, to change the order (the order a bus lands
on them wire for wire, and the order Properties... lists them); <b>Delete</b> takes a pin out;
<b>Find</b> selects it on the drawing and puts it in the middle of the view; <b>Wire layer</b>
(double-click it) gives a pin a wire layer of its own: a wire started on that pin goes on that
layer when the project has it (blank: worked out from the block, as Layers describes). OK makes
all of it one step (Undo takes it back); two pins with the same name are refused. A pin's name in a block's tab is a text you can justify like any other
(double-click it: Left, Center, Right, or More... for top, middle or bottom too); the block
keeps it, and a copy showing its pin names shows it so; left as it opened, it follows the
pin's side: the side its lead line comes in from (or the nearest edge of the block), so a pin
on the bottom edge near a corner (PE2 beside T3 on a drive) reads as a bottom pin. The blue text on BLOCK TAG is where the tag goes, and texts on
BLOCK ATTRIBUTES are where a terminal's number, a PLC address or a rating shows; their
alignment and angle (Edit text: middle center, say, so a rating sits in the middle of a fuse
whichever way it is turned) are kept with the block. <b>Add attribute</b> (ADDATTR, ATTDEF,
ATT, AA; Library menu and the Block tab, in that tab) gives the block one more: type its name
(HP, VOLTS, FLA, KW... one word of letters, digits and _; TAG has its own marker; a joined
line's name gives that line a spot, see Joined lines), then click where its
value shows, or type <b>S</b> to put it under the block's ratings (RATING, HP, VOLTS...), in
their stack, so it closes up with them when one above it is empty (a rating's text copied
straight down under the stack joins it too); it goes on with the next name until Enter or Esc.
Each copy of the block then has a box for it in <b>Properties...</b>: an empty one shows
nothing. HP, VOLTS, AMPS, FLA, VA, PRI and SEC typed as a plain number show their unit (5 shows
5HP); any other attribute shows as typed.</li>
<li><b>A layer of its own in a block</b>: in the block's tab, make a layer with
<b>Layers...</b> (AIRGAPS for the clearances a maker asks for round a part, say), set its color
and Print, and draw on it. Save block keeps those pieces on that layer and the layer with the
block.</li>
<li><b>In every copy</b>: those pieces are drawn on that layer, whatever layer the copy is on;
the rest of the block, drawn on layer 0 in the tab, is drawn on the copy's layer, as
before.</li>
<li><b>Air gaps that don't print</b>: turn the layer's <b>Print</b> off and every copy shows
the clearances on the screen and leaves them off prints and PDFs.</li>
<li><b>Check project</b>: the overlapping footprints and enclosure checks measure the part
without them.</li>
<li><b>The layer in a project</b>: placing the block adds its layer to a project that hasn't
it, as the block has it (one Undo takes both back).</li>
<li><b>A layer of that name already</b>: the project keeps its own color and Print.</li>
<li><b>In a DXF</b>: the pieces stay on that layer.</li>
<li><b>Color one piece</b>: select a piece in the
block's tab (a small rectangle, say) and give it a color with <b>Color</b> (the Block tab's
Modify group, or the Home tab) or the Properties panel's Color; it stays on its layer. Save
block keeps it: every copy draws that piece in its color and the rest of the block in the
copy's own color (its layer's, or one given to the copy), in print, PDF and DXF export too (the
piece's own color there; the rest by block). ByLayer gives the piece back the copy's color. A
block whose pieces have no color of their own draws all in the copy's color, as before. Make
block keeps a color given to a piece before it was made a block in the same way. Leaving the
block's tab, the ribbon goes back to the tab it was on. A footprint has a pink
<b>DIN RAIL</b> text on layer BLOCK DIN RAIL: its insertion point (a ring, with a dashed line
across the part where the rail's centerline runs) is the middle of the part's rail clip. Move
it to where the rail's center crosses the part (its height on the part is what counts on a
rail across; snap to the clip's drawing if it has one) and the part sits right on the rail
when placed; left where it opened, it stays as it was: where a DIN rail crossed the drawing
when Make block made it, else the middle of the drawing (which follows the drawing when it
changes); erased, it goes back to the middle. Saving a changed rail point offers to keep the
copies already on a DIN rail on it (below). The blue <b>LABEL</b> text on layer BLOCK TAG is
where its <b>Footprint label</b> goes: where Make block put it (one made before 0.34.11,
the middle of the drawing); moved, that spot. The purple texts on layer BLOCK LABEL LINES
are its label's lines, each named by its key: <b>TAG</b>, each attribute of the block's own
(Add attribute) and each joined line (<b>IP</b>...). Move one and that line goes there on
every copy of the footprint, turning and flipping with it, while the other lines close up at
the label spot; a line dragged to a place of its own on a copy keeps it. Left in their column
under LABEL, or erased, a line stays in the label's stack. To place another line (the part
number, a rating), copy a purple text and type its key: CAT, DESC, HP... <b>Save block</b>
(Library menu, the ribbon's Block tab, or Save, Ctrl+S, in that tab) puts it back in your library: the
pins keep their order (or the one set in Pins...), new ones come after, and the block's tab
closes, back to the drawing it was opened from. Closing the tab with changes not saved asks
first. <b>Save block as...</b> (Library menu and the Block tab, in that tab) saves it under a new
name instead, with its catalog number left blank: the block it was opened from stays as it
was in your library, and the tab closes too.</li>
<li><b>Duplicate...</b> (a button in the Library popup, its right-click menu, or
<b>Duplicate block...</b> in the Library menu and the Block tab, for a block selected in the
drawing): to make a block that is almost like one you have (a footprint of
the next size up, a contactor with another contact arrangement), it asks for a name (offering
"name copy"), saves a copy under it in your library with everything the same but the catalog
number, left blank, and opens the copy in Edit block right away to be changed. Set its
details (catalog number, series...) with Properties....</li>
</ul>
<p>Changing a built-in JIC symbol saves your own copy of the same name, which takes its place
(Delete in the Library brings the built-in one back). After saving, if the project in the
drawing tab (for Edit block, the one it was opened from) has copies of the block, KanzonasCAD
asks <b>Update the copies of ... in ...?</b> Yes changes them in one step (Undo takes it back):
they take the new drawing, a renamed block's copies take its new name, and their tags,
descriptions, manufacturers and catalog numbers stay. Wires stay on the pins (matched by
name; two pins of one name in their order) and stretch to where the pins moved; a wire on a pin that is gone stays where it was,
and the command line says how many. No keeps the old drawing. Other projects keep their own
copies of the block as they were. When a footprint's DIN rail point changed (its DIN RAIL text
moved or erased, or the drawing whose middle it was changed) and copies of it sit on a DIN
rail, it then asks <b>N copies of ... sit on a DIN rail. Keep them on it?</b> (on every sheet
of the project). Yes moves each of them so its new rail point lands where its old one was,
turned, flipped and sized as that copy is, in the same step as the update (one Undo takes back
both); their labels go with them and wires on their pins follow as on a Move. No leaves them
where they are, off the rail's centerline. Copies not on a rail are never moved. A block
edited from the Library with no drawing open has no copies to update or move.</p>
<h3 id="update-blocks-from-library">Update blocks from library</h3>
<p><b>Update blocks from library...</b> (Library menu) does the same for the blocks in the
project shown that the library has differently: one of yours changed since it
was placed, or a JIC symbol a newer KanzonasCAD draws differently. It lists them, one row
each: the block, its kind (symbol or footprint), how many copies the project has, and what
differs (drawing, pins, tag, attributes, part, description, DIN rail point, settings). Every
row starts ticked; untick the ones to keep as the project has them, or use <b>Select
all</b> and <b>Select none</b>. OK updates the ticked ones in one step (Undo takes it back),
each copy keeping its tag, attributes and place, its wires on its pins; the ones left
unticked are listed again next time. A project keeps its own copy of every block it uses, so
it opens the same anywhere: this is how it takes a newer one.</p>
<p><b>When to run it:</b> opening a project names the blocks in it that differ from the
library's on the command line ("2 blocks in <i>project</i> differ from the library's:
...").</p>


<h3 id="import-blocks">Bringing in your own blocks</h3>
<p>Coming from AutoCAD or AutoCAD Electrical, the blocks you made there (your own symbols and
footprints, each kept as a drawing of its own or many in one drawing) come into your library in
one go with <b>Import blocks from folder...</b> (Library menu; the Output tab's Import group and
the Block tab). Copying the files into the library folder isn't enough: the library holds
KanzonasCAD's own block files, and this makes them.</p>
<ol>
<li>Pick the folder that holds them. Every <b>DWG</b> (AutoCAD R13 to 2018 format, which covers
every AutoCAD version since 2018 too) and <b>DXF</b> file in it is read; tick <b>Include
subfolders</b> to read its subfolders too, or click <b>One drawing...</b> to read just one
file (<b>Folder...</b> picks another folder). A file that is one block (saved with WBLOCK, the
usual way to keep a block: its drawing and attribute definitions in model space) comes in as
one block named after the file. In a drawing of named blocks, each named block is one; a block
used only inside another is a part of it, and anonymous blocks, external references and
AutoCAD's dimension arrowheads (names starting with _) are left out. A drawing with named
blocks and a drawing of its own besides is listed as the blocks plus the whole drawing (as one
block, unticked to start).</li>
<li>The window lists every block found, with a picture of it, its kind, how many pins were
found, its file and its <b>status</b>: <b>New</b>, <b>Name already in the library</b> (a block
of that name and kind is in your libraries, or among KanzonasCAD's own, or earlier in the
list), or <b>Can't be read</b> with the reason (a damaged file is listed this way; the others
still come in). Untick the ones you don't want (<b>Tick all</b>, <b>Tick none</b>). The
<b>Kind</b> is a guess: a block with wire connection attributes (below) is a <b>Schematic
symbol</b>, any other a <b>Panel footprint</b>; change it on a row, or select rows and click
Schematic symbol or Panel footprint beside <b>Selected rows</b> (all rows when none is
selected). For a name already in the library choose, on its row or for the selected rows,
<b>Skip it</b> (to start), <b>Replace it</b> (the imported block takes its place) or <b>Keep
both</b> (the imported one is saved as "name (2)").</li>
<li>Choose the <b>Category</b> they go in (Imported to start) and, when you have a second
library folder, which library they go to (<b>Put them in</b>; a read-only one can't be picked),
then click <b>Import</b>. A progress window shows them going in; <b>Cancel</b> there leaves your
library exactly as it was. Afterward a message says how many were imported, skipped and failed,
and why, and the Library popup opens on them.</li>
</ol>
<p><b>Pins from AutoCAD Electrical's wire connection attributes.</b> AutoCAD Electrical marks
each point of a schematic symbol where a wire connects with an attribute definition named
X?TERMnn: the ? is the direction the wire leaves (1 right, 2 up, 4 left, 8 down), nn the
connection's number (X1TERM01, X4TERM02...). Each one becomes a <b>pin</b> of the block, at its
insertion point, in the order of their numbers, named by the pin number AutoCAD Electrical shows
there (the default value of the attribute TERMnn with the same number: A1, 13...), else by the
number itself (1, 2...); the pin names show on the drawing when those numbers were shown. The
<b>tag</b> goes where its TAG1 is, and a block named in AutoCAD Electrical's way (H or V, then
its family: HCR1, VPB11) gets that family as its <b>tag prefix</b> (CR, PB). Its description
lines, maker and catalog number fields (DESC1-3, MFG, CAT) come in as attributes as when a
drawing is opened; attributes that were hidden stay hidden. A drawing in millimeters (or any
other unit it names) is scaled to inches, as when one is opened.</p>
<p><b>What doesn't carry over</b>: AutoCAD Electrical's own cross-reference and wire-numbering
behavior (its parent and child symbols, contact counts, wire number attributes: every imported
symbol is a device on its own until you say otherwise), dynamic block parameters (a dynamic
block comes in as drawn) and anything 3D (seen from above).</p>
<p><b>Fixing a block afterward</b>: select it in the Library popup and use <b>Properties...</b>
(Block properties... in the Library menu) to change its kind, its part in cross-references (a
coil with contacts elsewhere, or a contact), contact type, tag prefix and pin names, or <b>Edit
block...</b> to change its drawing, move or add pins (Add pin) and move its tag spot. Then
<b>Save block</b>.</p>

<h2 id="device-tags">Device tags</h2>
<p>Every device you place gets its tag by itself: the symbol's prefix, the page number and a
two-digit count on that page (three digits once the project is switched: more than 99 on a
page, below; four past 999). On page 6 that's <b>CR601</b>, CR602, <b>M601</b>, PB601...; on
page 12, CR1201. The <code>CR?</code> you may have seen before means a device still waiting
for a number (Renumber sheet gives it one); in an IEC project it shows its letter, <code>K?</code>.
A contact not yet linked to a device shows the same.</p>
<p><b>Number tags automatically</b> (Project properties, Schematic; on for new projects, off
for a project made before 0.36.10): after every change, each page's unlocked tags are put in
its numbering order, as Renumber sheet does and as wire numbers are. Place a relay above CR601
and it becomes CR601, the other CR602; move CR601 below CR603 and they change places; erase
CR602 and the ones after it close the gap. Its contacts and footprint follow. A tag you typed,
or locked (Lock this tag), stays and keeps its count. Changing the numbering order, the symbol
standard (its letters given without asking) or the title block (where its zones end) renumbers
the pages in the same step. Pages numbered i, ii, iii... share one count, so a change on one
of them renumbers them all (CR2 erased on page i, page iii's CR3 becomes CR2). Turning it on
renumbers every page in one step (Undo takes it back). Off, a new device takes the lowest free count on its page and keeps
it until you use Renumber sheet or Update numbers.</p>
<p><b>A symbol with no tag prefix</b> (one you made, an IO Link Master say) asks for one the
first time you place it: <code>IO Link Master has no tag prefix: type one for its tag (IOL makes
IOL1601), or Enter to place it with no tag</code>. A letter, then letters or digits. The prefix
is kept in the project's copy of the block (Edit block shows it), so the next ones are tagged
with it without asking. Ground, arrows, connectors and UDTs are not asked.</p>
<p><b>Tags are always in capitals.</b> A tag typed in lowercase (in the attributes window or
the Properties panel) turns to capitals as you type, and one in a drawing opened or pasted is
put in capitals too: cr601 becomes CR601.</p>
<h3 id="iec-81346-letters">IEC 81346 letters</h3>
<p><b>IEC 81346 letters</b>: in a project whose <b>Symbol standard</b> is IEC 60617 (Project
properties, Schematic), the tag is made of the device's IEC 81346-2 class letter instead of its
symbol's prefix, by what the device does: <b>K</b> control relays, timing relays and PLC
modules (K601, K602); <b>Q</b> contactors (coil and main contacts, one device), circuit
breakers, motor protection circuit breakers and disconnects; <b>S</b> pushbuttons, selector
switches and emergency stops; <b>B</b> limit, pressure, temperature and float switches
(sensors); <b>F</b> fuses and overload relays; <b>P</b> pilot lights; <b>M</b> motors and
solenoids; <b>T</b> transformers, power supplies and drives; <b>X</b> terminal strips (X601,
its terminals X601-1, X601-2...) and distribution blocks. Devices of one letter share its
counts on a page (a contactor Q601, a breaker Q602). A symbol of yours with a prefix of its
own keeps it. The symbol's prefix (Block properties) still says what kind of device it is:
which contacts are offered for it, a PLC module, a terminal strip. A tag made of the other
letters, from before the project's standard was changed (No to "Retag the unlocked devices"),
is kept and still follows its page (Update numbers keeping the numbers keeps it too);
<b>Renumber sheet</b> (or Update numbers renumbering) gives it the project's letters, and copies
take them. A panel footprint that has a device's tag typed on it without being
linked to it (imported, or typed before the device had that tag) follows the device's tag too
when its page changes (TB2402 becomes TB2502 with its strip, TB2402-4 becomes TB2502-4).</p>
<ul>
<li>A new device takes the <b>lowest free</b> number for its prefix on its page, so deleting
CR602 frees 02 for the next relay, once nothing else holds CR602: a contact (or a panel
footprint) left behind when its device is erased keeps its tag and holds it, so numbering
skips it (Contacts and cross-references, below).</li>
<li><b>More than 99 on a page</b>: two digits end at CR199 on page 1 (CR1100 would read as a tag
of page 11). When numbering would give a page its 100th device of one letter (a new device,
Renumber sheet, Update numbers, a page renumbered, copies, a circuit or UDT placed, Import I/O
list), it asks once for the whole change: <b>Switch the project to three-digit tag
counts?</b> <b>Yes</b> retags the whole project in one step of its own (Undo takes it back):
every tag numbering gave keeps its page and count in three digits (CR101 becomes CR1001; on page
12, CR1201 becomes CR12001), the new devices get theirs (CR1100), and contacts, footprints and
cross-references follow. A tag typed by hand stays as it is: a locked one, and an unlocked one
not made as numbering makes them (an imported CR1 or MAIN, or another page's); when it reads as a three-digit tag
(CR1005 typed on page 10 is page 1's 005 in three digits) its count is skipped, and so is the
count of a tag a leftover contact holds. <b>No</b>
leaves the new devices without a tag (CR?) and says why on the command line; it isn't asked
again while the project is open. <b>Tag count digits</b> in Project properties
(Schematic) switches the project either way at any time, retagging it the same way; to fewer
digits only while no page has more of a letter than they count (it says so and keeps them).
With three digits a page holds 999 of a letter; the 1,000th asks the same way whether to switch
to <b>four-digit tag counts</b> (CR1001 becomes CR10001; the new one CR11000). With four, past
9,999 a new device is left CR? and it says so.</li>
</ul>
<h3 id="device-copies">Copies</h3>
<ul>
<li><b>Copies</b> (Copy, Paste, Mirror keeping the original, Ctrl+drag, Array, Duplicate
sheet) get their own tag; a device pasted onto another page takes that page's number (CR601
pasted on page 7 becomes CR701 when that's free). A tag you typed (locked) isn't copied: the
copy is left without one, shown CR?, still locked, for you to type (numbering leaves it so),
so a copy never repeats a typed tag. A wire number you typed isn't copied either: the copy's
wire is numbered as any new wire (the next number; before 0.34.13 it was left blank and
locked, and numbering skipped it: such wires in a project opened now are numbered). A copied source arrow takes its new wire's number; a copied
destination arrow or off-sheet connector has no name (it shows ?) and isn't joined to the
original's. A copied <b>footprint</b> is the next schematic device of its catalog number with
no footprint yet (as Insert offers it); with none left it is no device's (it shows ?:
double-click it to link it). A terminal's footprint keeps its strip. A schematic
<b>terminal</b> known only by its strip's tag (TB5, with no Terminal strip symbol) takes the
lowest numbers that strip doesn't hold yet, as one linked to a strip does (TB5-1 and TB5-2
copied while the strip holds 1, 2 and 4: the copies are TB5-3 and TB5-5). Saved circuits keep what was typed in them (a power rail's L1), as part of the
circuit.</li>
<li>When a sheet's <b>page number changes</b> (typed in Sheet properties, or by moving sheets
around, or a sheet added before it), its tags follow, keeping their numbers: CR601 becomes
CR701, even when every page after it moves up at once (a number another device already has
on the new page is the one change: that tag takes the lowest free).</li>
</ul>
<h3 id="typing-a-tag-yourself">Typing a tag yourself</h3>
<ul>
<li><b>Typing a tag yourself</b> (double-click the device) locks it: automatic numbering never
changes it. Untick "Lock this tag" there to give it back. The same window's <b>No footprint
needed</b> leaves a device out of Devices without a footprint (one that goes on no
panel).</li>
</ul>
<h3 id="renumber-sheet">Renumber sheet</h3>
<ul>
<li><b>Renumber sheet</b> (Schematic tab, Project menu) numbers the sheet's unlocked devices
01, 02... per prefix in the sheet's <b>numbering order</b>: across then down, or down then
across, or <b>along the wires</b>. The project sets it (Project properties, Schematic:
<b>Numbering order</b>, Across, then down to start) for every sheet that doesn't choose its own
(Sheet properties: <b>Numbering order</b>, As the project to start, or one of the three).
Changing either renumbers nothing by itself: Renumber sheet and Update numbers (renumbering)
then number in it.</li>
<li><b>Across, then down:</b> line by line, as AutoCAD Electrical numbers: from the top of the
sheet down, and from the left along each line; zones don't count.</li>
<li><b>Down, then across:</b> down each ladder rung by rung, left to right along each rung,
then the next ladder to the right; what is on no ladder goes down its zone column, from the top,
then the next column.</li>
<li><b>Locked tags:</b> they stay, and their numbers are skipped. Only devices hold numbers: a footprint, contact or power section carrying a device's
tag takes the device's new tag, and never makes it skip one.</li>
<li><b>Along the wires</b> follows a bus however it winds round the sheet (right along the top
row, down the side and back left along the next, say). <b>Numbering source</b> (NUMSOURCE;
Schematic tab: Numbering, under More; Project menu): click the symbol the wires start from (the disconnect)
and the sheet is numbered along the wires from it (its numbering order set to Along the wires,
or left as the project when the project's is), as you would trace them: each branch off the
bus in the order its drop leaves the bus, and everything down that branch (its contactor, drive
and motor) with the same count, M209, VFD209 and MTR209. Wire numbers follow too: a branch's
own wires get their numbers before the next branch's (a drop off the bus is the bus's wire and
has its number). Devices the wires don't reach from the source come after, across then down;
a sheet numbered along the wires with no source picked (the project's order along the wires,
say) is numbered across, then down, and Renumber sheet says so.
Renumber sheet or Update numbers then numbers it so. A bus wire that doubles back on itself
(Clean up wires straightens it) can upset the order. Whether wire numbers follow the tags'
order or go across and down is a project setting (Project properties, Schematic: <b>Wire
numbers follow the tags' numbering order</b>, on to start) that a sheet can override (Sheet
properties: <b>Wire numbers in</b>: as the project, the tags' order, or across, then
down).</li>
<li><b>A project from before 0.31:</b> one saved before there was a project setting opens
with the order most of its sheets had (across then down, or down then across); those sheets
follow it, and the others keep theirs as their own.</li>
</ul>
<h3 id="update-numbers-and-cross-references">Update numbers and cross-references</h3>
<ul>
<li><b>Update numbers and cross-references...</b> (Schematic tab: Numbering, Project menu) does
it for more at once. Tick what to update: <b>Device tags</b>, <b>Wire numbers</b>,
<b>Cross-references</b> (any of them, or all). Choose how: <b>Renumber in order</b> (01, 02...
for tags and 001, 002... for wires, in each sheet's order; locked ones stay) or <b>Keep the
numbers</b> (only what has no number gets one, and a number that isn't of its sheet's page is
fixed, its count kept when free). And where: <b>This sheet</b>, <b>The whole project</b>, or
<b>These sheets</b> (tick them in the list). One step: Undo takes it all back. Frozen sheets
keep their cross-references. With Device tags ticked, when any terminal or terminal block
footprint in the project is tagged like <b>TB901-1</b> with no Terminal number (typed so before
0.31.1, which made each a strip of its own), it asks once whether to read them as strip TB901,
terminal 1: <b>Yes</b> gives each its strip's tag and its Terminal number (linked to the
Terminal strip TB901 when there is one; footprints then link to the schematic terminals of the
same strip and number), in the same Undo step. A terminal whose number is already on its strip
for another terminal (another footprint, for a footprint), including one just given in the same
step, is left as it is, and the command line names it. A terminal block of several poles needs
every one of its poles' numbers free; two terminals tagged alike are one terminal drawn twice. <b>No</b> leaves them all. Renumber sheet doesn't ask.</li>
</ul>
<h3 id="lock-numbers">Lock numbers</h3>
<ul>
<li><b>Lock numbers...</b> (Schematic tab: Numbering, under More; Project menu) locks wire numbers and/or
device tags as they are, so numbering, Renumber sheet and Update numbers leave them alone:
<b>The selected objects</b> (select the wires and devices first), <b>This sheet</b>, <b>The
whole project</b> or <b>These sheets</b>. <b>Unlock</b> in the same window gives them back to
numbering: a tag locked on another page's number (its sheet moved since) takes its sheet's page
then, its count kept when free. It is the same lock as a device's <b>Lock this tag</b> and a wire's <b>Lock this
number</b> (double-click it), which lock one at a time; new wires and devices still get
numbers, and so do a wire with no number and a device with no tag: they aren't locked. (Freeze cross-references, below, is for a sheet's cross-reference text only.)</li>
<li>Contacts take their device's tag (next section); symbols without a tag prefix get no
tag.</li>
<li>Behind each tag, every device also has a hidden identity that survives renaming, so
contacts, cross-references and panel footprints stay linked whatever the tag becomes.</li>
</ul>

<h2 id="contacts-and-cross-references">Contacts and cross-references</h2>
<p>A contact (a relay contact, a timed contact, an overload contact...) belongs to a device:
a coil, a pushbutton or switch operator, a timer. It shows that device's tag and follows it:
renumber or retag the coil, or move its sheet, and its contacts change with it.</p>
<h3 id="placing-a-contact">Placing a contact</h3>
<ul>
<li><b>Placing a contact</b>: after the click, the command line asks which device it belongs
to, and offers the nearest device with the contact's prefix (CR for a relay contact; this
sheet first) that has no contact of that kind (NO or NC) yet, as a button:
<code>pick CR1602 (6-D1, the nearest with no NO contact yet)</code>. When every one already
has one, the nearest is offered. Type another tag (<code>M601</code>) to take that
device, or <b>L</b> for a list of them (each with the contacts it already has, their pin
numbers and where they are: <code>CR1602   6-D1   Relay coil   NO: 13-14 at 6-F3   NC:
none</code>, so a relay with a spare can be picked, though it has one of that kind already),
or <b>P</b> to <b>pick it on the drawing</b>: go to any sheet
(the Sheets panel) and click the device (the pick box lights a device as you go over it;
wires and other objects don't light up, as they can't be picked); you come back and the
contact is placed, linked to it (Esc stops). A tag no device has yet is kept, and the contact links itself
to the device you give that tag (typed on it: double-click it, or the Properties panel).
<b>Enter</b> (or the <b>On its own</b> button; the prompt shows it as the default,
<code>Belongs to &lt;on its own&gt;</code>) places it on its own, linked to no device
(its reference shows <b>?</b>; double-click it to link it later), and so does a contact with
no device in the project to offer. A Starter 3-pole is a device of its own with its own tag
(M), not a contact of a coil: its auxiliary and overload contacts belong to it.</li>
</ul>
<h3 id="contact-blocks">Contact blocks</h3>
<ul>
<li><b>Contact blocks</b> (Library, JIC/Pushbuttons and switches: <b>Pushbutton contact NO</b>,
<b>Pushbutton contact NC</b>, <b>Selector switch contact NO</b>, <b>Selector switch contact
NC</b>): more contacts of one pushbutton, emergency stop or selector switch, on other rungs (an
E-stop's second NC for another circuit, an NO to a PLC input). They belong to it as any contact
does (PB or SS: the nearest pushbutton or switch is offered). A block has no tag of its
own, so for a switch standing alone with a normally closed contact, place <b>Selector switch
2-position NC</b> (since 0.34.9; closed in OFF, open in ON): a device, tagged by itself as
<b>Selector switch 2-position</b> is (SS901 on page 9), and contact blocks can belong to it. Placed in its column on its sheet
(straight above or below it), they are joined to it by a <b>dashed line</b> drawn by itself, from
the operator through the farthest block, as one operator works them all; it follows them when
they move, and a block moved out of the column leaves it. Blocks joined by the line show no
tag and no reference of their own, and aren't listed under the operator (the line shows where
they belong; only the operator shows the tag); one on another sheet, or out of the column, shows
its tag and reference and is listed as usual. A block's tag you hide yourself (double-click it,
Shown on the drawing) stays hidden either way, and one you show yourself on the line (Shown on
the drawing, or Tag ticked in the Properties panel) stays shown. Relay
contacts are never joined this way.</li>
<li><b>The light of an illuminated pushbutton</b> (or emergency stop): <b>Pushbutton lamp</b>
(Library, JIC/Pushbuttons and switches; drawn as a pilot light, its terminals X1 and X2) or
<b>Pushbutton lamp with color letter</b> (its COLOR, R, G, A..., in the lamp), and <b>Pushbutton
lamp (IEC)</b> in a project of IEC symbols. It belongs to the pushbutton as a contact block
does: placed, it offers the nearest pushbutton (or type its tag, L, P), takes its tag, follows
it, and is joined by the dashed line when in its column. It is listed under the pushbutton as
<b>LAMP 10-D3</b>, not as a contact; Where used calls it a Lamp. It needs no footprint of its
own: the pushbutton's footprint is its footprint, so it isn't in the missing footprints check,
and panel wiring lists its X1 and X2 wires on the pushbutton. A pilot light placed before
(LT1001) can't be turned into one: erase it and place a Pushbutton lamp at the same point
(its pins are where the pilot light's were, so its wires land on them again), then give it the
pushbutton. A lamp block of your own is one when its Block properties say it is <b>A contact of
another device</b> with contact type <b>Lamp</b> and its prefix is the pushbutton's (PB).</li>
<li><b>Changing it later</b>: double-click the contact. "Belongs to" lists the project's
devices; pick one or type a tag. Deleting a coil leaves its contacts unlinked (showing
<b>?</b>), still tagged with its tag, until you type that tag on a device (the coil put back,
or another one); its panel footprint stays with its tag the same way. New devices never take
a tag such a contact or footprint holds: a new device, Renumber sheet, Update numbers, a page
renumbered, copies and the parts of a UDT skip it (CR601's contacts left, the next relay is
CR602), so a leftover contact never ends up on a device it wasn't drawn for. Erase the
contacts too, or link them elsewhere (Belongs to), and the tag is free again.</li>
<li><b>A contact block's part</b>: a pushbutton or selector switch contact block placed with no
part takes the part of the last one of its kind (a Pushbutton contact NO the last Pushbutton
contact NO's: 800F-X10), and the command line says so. Double-click it to change it.</li>
<li><b>The first of its kind</b>: with none placed yet, the command line says it has no catalog
number. It is on the bill of materials once it has one.</li>
</ul>
<h3 id="contact-pin-numbers">Pin numbers</h3>
<ul>
<li><b>Pin numbers</b>: a contact is numbered as it is placed, the way contactor and relay makers
mark theirs: the first digit is the contact's number on its device, the second what it is
(1-2 normally closed, 3-4 normally open, 5-6 a timed NC, 7-8 a timed NO). A device's first NO
contact is <b>13-14</b> and its first NC <b>21-22</b>, whichever you draw first, as a
contactor's own auxiliary contacts are marked; every other contact takes the lowest number no
contact of that device uses, on any sheet: a second NC is <b>31-32</b>, then an NO
<b>43-44</b>; a second NO before any NC is <b>23-24</b>; a timer's timed NO <b>17-18</b>. An
overload contact (Overload contact NC) is <b>95-96</b>, an overload's NO <b>97-98</b>, while
those are free on its device. A pushbutton, an emergency stop, a selector switch or a limit
switch is numbered on itself (13-14 for an NO, 21-22 for an NC) and its contact blocks with it;
a contact on its own (no device) is numbered as the first of its kind. The same in a project
of IEC 60617 symbols: the IEC contacts are numbered on their device whatever its letters (K101's
first NO is 13-14). The numbers show beside
its pins (Shown on the drawing, <b>Pin names</b>, hides them on a copy), in the list under its
device (<b>NO 13-14 6-D3</b>), in Trace (<b>NO contact 13-14</b>), in the wiring lists
(<b>CR101:13</b>) and on the terminal wire labels, and go to DXF as the attributes TERM01 and
TERM02 (AutoCAD Electrical's names for a symbol's pin numbers), which a DXF opened again
keeps. Copy and Paste: a copy keeps its numbers unless its device has them already, then it
takes the next free pair (a copy of 13-14 on the same coil is 23-24, or 33-34 when 21-22 is
taken too); the same when a contact is linked to another device (Belongs to) or links itself
to a device that took its tag. Type your own in its <b>Pin numbers</b> (double-click it, or the
Properties panel): two numbers, <code>13-14</code> or <code>13 14</code>; they are kept as
typed, and left blank it shows its block's (1-2). When you rename a contact block's pins
(Block properties), its copies that the program numbered show the new names. Numbers you typed
stay as they are, and so do numbers in a form the program never gives, such as A1-A2, in
drawings made before 0.36.1. Contactor power contacts (L1-T3), coils
(A1, A2) and terminals keep their own names. Drawings made before 0.28 keep their contacts'
1 and 2: nothing is renumbered when they are opened, moved or edited.</li>
</ul>
<h3 id="dashed-box-and-dashed-polygon">Dashed box and Dashed polygon</h3>
<ul>
<li><b>Dashed box</b> (DB; Draw menu, the Schematic tab's Draw group on the button it shares with Dashed
polygon and Ladder, and the Panel tab's Annotate group, under More): a dashed outline around anything, with a note in it, that can belong to
a device or to nothing. Pick two opposite corners; its window asks for the <b>Note</b> (several
lines; or none), its <b>Justification</b> (where the note sits in the box: <b>Top left</b>,
the default, inside its top left corner; or top, middle or bottom with left, center or right,
as for a text; <b>Middle center</b> centers it) and what it <b>Belongs
to</b>: <b>(nothing: a box with a note)</b>, a device
from the list (every device in the project, by page; type in the box to find one, or type a
tag such as <code>PDB1</code> or <code>M101</code>), or <b>Pick on drawing...</b>: go to any
sheet and click the device, and you come back with the box made. A box that belongs to a
device shows its tag above its top left corner, with where the device is beside it
(<code>M101 2-E3</code>), follows it when it is renumbered or retagged, and is listed under the
device like a contact (its zone). Its grips: the four corners (it stays a rectangle), the note
and the tag (drag them anywhere). Double-click it to change its note or what it belongs to.
Its text and dashes are paper-sized (the tag height in Project properties), it goes on layer
NOTES, and it moves, copies, turns, prints and exports to DXF (as dashes and texts) like any
object. Select one (or several, dashed polygons too) and the Properties panel's
<b>Justification</b> moves the note, <b>Text height (printed)</b> sets the height of its note and tag, its dashes keeping their length (or <b>Text height (in the drawing)</b>, the same height in the sheet's own inches), and
<b>Line thickness (on paper)</b> how thick its dashes are drawn and printed, in inches on paper
(0.02 is about half a millimeter; blank: the thin line everything else is drawn with). Both
keep their size on paper when the sheet's scale changes, and a DXF gets the thickness as its
dashes' lineweight.</li>
<li><b>Dashed polygon</b> (DASHPOLY, DPOLY, DP; Draw menu, beside Dashed box, and the
Schematic tab's Draw group on the button it shares with Dashed box and Ladder, and the Panel
tab's Annotate group, under More): a dashed box of any shape, for a field
device, an assembly or a part of a drawing that isn't a rectangle. Click its corners one by
one, as for a polyline (<b>U</b> takes the last one back; the rubber band shows it closed;
the object snaps reach the corners and sides already clicked, as a polyline's do: Endpoint,
Midpoint, Intersection, Nearest, Perpendicular and Apparent intersection),
then press Enter or type <b>C</b> to close it: three corners at least, not all in a line. Its
window is the Dashed box's (<b>Note</b>, <b>Justification</b>, <b>Belongs to</b>, <b>Pick
on drawing...</b>); the note starts inside its top left corner (justified otherwise, it sits
as it would in the box around the polygon) and the tag of the device it belongs to sits above that
corner. A corner's grip moves that corner alone; the grip in the middle of a side moves that
whole side, both its corners, straight out or in (it stays parallel); the note and tag drag
anywhere; double-click
it to change its note or what it belongs to. Everything else is a dashed box's: paper-sized,
layer NOTES, listed under its device, and it moves, copies, turns, mirrors, stretches, prints
and exports like any object.</li>
</ul>
<h3 id="cross-references">Cross-references</h3>
<ul>
<li><b>Cross-references</b> are worked out from the drawing, never typed: under a coil or
operator, one line per contact, <b>NO 13-14 6-D3</b> or <b>NC 21-22 7-B2</b>, with its pin
numbers (<b>NO 6-D3</b> for a contact of before 0.28 still showing 1-2; in sheet order, then zone
order; an illuminated pushbutton's lamp as <b>LAMP 6-D3</b>); under each contact, where its
device is (<b>6-D1</b>). They use the project's grid
reference format and each sheet's zones (or, by ladder, the rung: <b>NC 605</b>, <b>603</b>;
see Ladders), and go into PDF and DXF exports as text.</li>
</ul>
<h3 id="ladders">Ladders</h3>
<ul>
<li><b>Ladders</b> (LADDER, LAD; Draw menu, and the Schematic tab: Draw, the Dashed box button's menu, with Dashed polygon): a ladder's two rails,
its rungs numbered down the left of the left rail. Click the top of the left rail, then the top
of the right rail (or type the width; the rails stay level), then the bottom (or type how many
rungs, or Enter: down to the bottom of the sheet). Before the first click, <b>F</b> gives it a
first number of its own and <b>S</b> the rungs' spacing (1/2 inch to start: Project
properties, General, <b>Rung spacing</b>). Rungs are numbered from the page: page 6 gives 600,
601, 602... (or, with Project properties, General, <b>Rung numbers</b> set to the page, a dash,
the rung: 6-01, 6-02...), and a second ladder on the sheet carries on from the first (left to
right, then top down). On a page numbered in Roman numerals the rungs are the page, then the
rung from 00 (ii00, ii01...; a first rung typed keeps the page too: ii649), as its wire numbers are, so they never repeat page 2's. Renumbering pages renumbers them. Its rails' ends and every rung's ends
are snap points, for wires. Its grips: the left rail's top (moves it), the right rail's top
(its width) and the left rail's bottom (how many rungs). Double-click it for its first number
(blank: from the page), its rungs and their spacing. It goes on layer LADDER and moves, copies,
prints and exports to DXF (as lines and texts) like any object.
<br>With <b>References</b> set to <b>Ladder</b> (Project properties, General; or one sheet's,
Sheet properties), a device's place is the number of the rung it is on, not its grid zone:
cross-references (<b>NO 603</b> under a coil, <b>603</b> beside a contact), off-sheet arrows,
reports and the status bar read it. A device off every ladder still gives its grid zone.</li>
<li><b>Moving a contact's reference</b>: select the contact; the grip under it is its
reference's. Drag it anywhere, inside a big block (a drive's control terminals) say: it
stays there, moving and turning with the block.</li>
<li>They are on a layer of their own, <b>XREFS</b> (dark teal to start, cyan in projects made before 0.34; Layers... changes its color or
switches them off, on the screen, in prints and in exports), and a little smaller than wire
numbers: 0.065 inch (Project properties, Schematic). A project made before 0.18 gets the layer
when it is opened, and its cross-references the new size unless it was changed.</li>
<li>Double-click a coil and untick <b>List its contacts under it</b> to hide its list; untick
<b>List this contact under its device</b> on a contact to leave it out of the list.</li>
<li>They follow every change. <b>Update cross-references automatically</b> (Schematic tab:
Cross-references, under More; Project menu) turns that off for the project: every sheet then keeps what it shows until
<b>Update cross-references</b>.</li>
</ul>
<h3 id="freeze-cross-references">Freeze cross-references</h3>
<ul>
<li><b>Freeze cross-references</b> (Schematic tab: Cross-references, under More; Project menu) holds the current sheet's
references as they are, for a sheet that has been issued; Update cross-references leaves it
alone until you untick Freeze. It freezes only the cross-references: to keep a sheet's wire
numbers and device tags as they are, use <b>Lock numbers...</b>.</li>
<li>While any sheet shows references that aren't what the drawing says, the status bar says
<b>Cross-references out of date</b>, with the sheets in its tip; click it to update them.</li>
</ul>

<h3 id="trace">{trace}: where a device or wire is used</h3>
<p><b>{trace}</b> (Ctrl+E; Project menu) lists every place in the project, on every sheet, that
a thing appears, as Studio 5000's Cross Reference tab does. Select a device, a wire or a PLC
point (or just hold the mouse over one) and press <b>Ctrl+E</b>.</p>
<ul>
<li><b>Ctrl+E always opens it</b>, or brings it to the front if it is open (behind another
panel's tab, say), and lists what is selected. It never closes the panel.</li>
<li><b>The {trace} button</b> (the Schematic tab's Cross-references group, the View tab's
Panels group, and <b>{trace} panel</b> in the View menu) shows or hides the panel: clicked
while the panel is open and in sight, it closes it; clicked while it is closed, it opens it and
lists what is selected, as Ctrl+E does; clicked while it is open but out of sight (a tab behind
another panel), it brings it to the front instead of closing it. The button shows checked while
the panel is open, also after you close the panel with its <b>X</b>.</li>
<li><b>Several things selected:</b> it lists the one you picked last (the last one clicked).
A window or a lasso adds many at once: it lists the device nearest the top left of what the
window caught (or, with no device, the wire nearest the top left). Devices and wires come
before anything else picked with them (a dashed box, say). Taking the last one out of the
selection (Shift+click) lists the one picked before it. The line at the top then says how many
others are selected: <b>CR101 &mdash; 5 places (and 4 others selected)</b>.</li>
<li>It opens as a panel docked above the command line and stays open while you work. Drag its
title to dock it on the left or right side instead (or let go of it anywhere to float it); it
opens where you left it, and open again the next time if it was open when you closed
KanzonasCAD. Its <b>X</b> closes it.</li>
<li>While it is open it <b>follows what you select</b>: click a coil, a contact, a wire or a PLC
point and the list changes at once, no Ctrl+E needed (several selected: the one picked
last, as above). Clicking empty space, or something that
isn't one of these (a line, a text), leaves the list as it is.</li>
<li>Its line at the top says what is listed and how many places: <b>CR101 &mdash; 5 places</b>,
<b>Wire 6001 &mdash; 3 places</b>, <b>PLC input I:3/0 &mdash; 4 places</b>.</li>
<li>Each row gives <b>Where</b> (the zone, 6-D1, or the rung on a sheet by ladder),
<b>Sheet</b> (its number and title), <b>Role</b>, <b>Name</b> and <b>Description</b>.</li>
<li><b>Colored by kind:</b> each row's Role, and the square at the start of the row, is in the
color of what the row is: <b>Schematic</b> (blue: coils, contacts, pushbuttons, lamps, other
devices), <b>Footprint</b> (orange: on panel sheets), <b>Wire</b> (green: wires, and the arrows
and off-sheet connectors on them), <b>PLC</b> (purple: modules and their inputs and outputs),
<b>Terminal</b> (teal: terminals and terminal strips). Dashed boxes are gray. The key at the
top right names the colors (where the panel is wide enough); in dark mode the colors are
lighter.</li>
<li><b>A device</b> (a coil, a pushbutton, a terminal strip, a PLC module...): the device
itself, each of its contacts (Role: <b>NO contact 13-14</b>, <b>NC contact 21-22</b>, with its
pin numbers), its terminals and
outlets, its footprints on panel sheets, its dashed boxes, any other symbol showing its tag
(<i>not linked</i>), and, for a PLC module, each of its points that has a wire on it
(<b>PLC input</b> or <b>PLC output</b>, with its address, its I/O list text and the wire's
number). Selecting a contact or a footprint lists its device.</li>
<li><b>A wire</b> (or an off-sheet arrow on it): every wire of its number on every sheet (the
wires joined to it, carried on by source and destination arrows, and any other wire you gave
the same number), the arrows on it (with where their other end is), and what it lands on:
device pins (<b>CR101 pin A1</b>), terminals (<b>TB1-12</b>) and PLC points (input or output,
with the address).</li>
<li><b>A PLC point</b> (a PLC input or PLC output symbol, or one point of a module: hold the
mouse over its terminal and press Ctrl+E): the point, input or output, with its address and
its I/O list text, its module, and every place of its wire.</li>
<li><b>Double-click</b> a row, or press <b>Enter</b> on it, to go there (resting the
pointer on the list says so): its sheet is shown,
the object selected and centered, zoomed so you can read it. <b>Up</b> and <b>Down</b> move
through the rows; after Ctrl+E they are ready for the keys.</li>
<li>It never holds up the drawing: a click is handled at once, and the list is worked out
in short pieces while you go on panning, zooming, selecting and drawing (the line at the top
says <b>Tracing...</b> until it is complete; on a big project the rows come in as they are
found). Picking something else meanwhile drops the older look-up.</li>
<li>The list follows changes to the drawing. A row whose object was erased says so on the
command line when you go to it, and the list is made again.</li>
</ul>

<h2 id="line-types">Dashed lines and wires (Line type)</h2>
<p>As with colors, every wire, line, polyline, rectangle, arc and circle takes its
<b>layer's line type</b> (ByLayer), as in AutoCAD, unless you give it its own. In <b>Layers</b>
(and Project properties' <b>Wire layers</b> tab), click a layer's <b>Line type</b> to switch it
between <b>Continuous</b> and <b>Dashed</b>: everything on it that is ByLayer is drawn that way at
once (a "Field wiring" wire layer drawn dashed, say, so every wire drawn on it is dashed). One
step of Undo takes it back.</p>
<p>To override it, select the objects and set <b>Line type</b> in the Properties panel:
<b>ByLayer</b> (the layer's), <b>Continuous</b> (drawn whole whatever the layer) or
<b>Dashed</b>; one step of Undo for all selected. A dashed wire is a wire like any other: its
wire number, connection dots, taps, pins and reports are the same; only its drawing changes.</p>
<p>The dashes and gaps are 1/16 inch long on paper (the same as the dashed links between the poles
of the built-in disconnects and breakers, so a line you add to one matches them), at the sheet's scale (a 1:4
sheet's are four times longer in the drawing), and keep that size when the sheet's scale
changes. Each side of a polyline, and each line, wire and arc, starts and ends with a dash, so
corners and ends are drawn; a circle's dashes are spaced evenly all round. Dashed lines show the
same on the screen, in print and in a PDF, and Copy, Move, Offset, Join, Trim and a symbol
placed on a wire (cutting it) keep their own line type.</p>
<p>In <b>Edit block...</b> the same goes for a symbol's or footprint's own lines: for a dashed
link between poles (a 4th pole added to a disconnect, say), draw the link, select it and set
it to Dashed, then save the block; every copy placed shows it dashed, bigger with a symbol
placed bigger. A block's lines left ByLayer are drawn whole, whatever layer it is placed on.</p>
<p>DXF export gives a dashed layer the line type KZDASHED, its ByLayer objects scaled to the
sheet, and writes an object's own Dashed or Continuous with it, so they stay dashed and
editable in AutoCAD. When you open a DXF, lines drawn with a dashed line type (DASHED, HIDDEN,
CENTER or the drawing's own, set on the line or its layer) stay dashed, with the dash length
the drawing gave them (its line type scales included).</p>

<h2 id="the-properties-panel">The Properties panel</h2>
<p><b>Properties</b> (Ctrl+1; Modify menu) opens a panel, as AutoCAD's Properties palette,
showing everything about what is selected, so you don't have to double-click or right-click
each time. It stays open while you work and follows the selection: click something and it
shows it. The <b>Properties panel</b> button (View menu, View tab's Panels group) shows or
hides it, checked while it is open; Ctrl+1 only ever opens it or brings it to the front. It
docks at the right to start; drag its title to the left side or the bottom, or off the window
to float it; where it is and whether it is open are kept for next time.</p>
<p><b>Narrow panels</b>: Properties, Trace and Check project can be dragged narrow. A long name
that doesn't fit, such as a footprint's part number, is shortened in the middle with an
ellipsis (...); hold the mouse over it to read it all, and Ctrl+C or right-click, Copy,
copies all of it.</p>
<ul>
<li><b>General</b>, for anything: its kind, <b>Layer</b> (a list), <b>Color</b> (ByLayer, a
few colors, or Other... for any), for wires, lines, polylines, rectangles, arcs and circles
its <b>Line type</b> (ByLayer, Continuous or Dashed: see Dashed lines and wires), for text, a
tag or a label its <b>When the scale changes</b> (see Sheet scale), and where it makes sense its <b>Position X</b> and <b>Y</b>
(its insertion point, in drawing inches) and <b>Rotation</b> (turned about that point; a symbol
moved this way takes its wires with it). For a symbol or footprint, Position X and Y are where
it is placed: type a value and it moves there, its wires with it, in one step of Undo. They
show four decimals, and what is finer than that is kept: something off the grid by a hair (a
circuit copied from an odd point) moves by what you changed, so it stays in line with the
wires it is drawn with. The
status bar shows the same while the mouse is over a symbol or footprint, beside the cursor's
coordinates: its tag (or its block's name) and its insertion point, <code>CR101  X 6.250
Y 4.500</code>.</li>
<li><b>Symbol</b> or <b>Footprint</b>: its block, <b>Tag</b> (typed on a device, it is locked,
as in its attributes window; on a footprint, the device with that tag is the one it is; on a
source or destination arrow, its name, as in its attributes window (for a source arrow on a
numbered wire, the wire's new number, as typed on the wire); on a terminal, its strip's tag:
type another strip's tag (TB1901) with several terminals selected and every one moves to that
strip in one step, linked to its Terminal strip symbol if it has one, keeping its number unless
that strip has it already (then the strip's lowest free number); a contact shows the device
it <b>Belongs to</b>), Description, Manufacturer, Catalog number, each
attribute's value (a terminal's number, a PLC point's address, ratings; a linked footprint's
ratings are its device's, as in its attributes window), a contact's <b>Pin numbers</b> (13-14;
with one contact selected), a symbol's <b>Location</b>, a terminal's <b>Wires leaving it</b>
(how the wires leaving it are numbered: see Wires leaving a terminal), <b>Lock
this tag</b> and <b>No footprint needed</b>. Then <b>Text lines</b>: for a symbol, its tag and
each attribute it can show, with <b>Shown</b>, its <b>Text size</b> on paper, the same size
in the drawing beside it, and its <b>Angle</b>. Leave Text size blank and the text takes its usual size, shown grayed in the
box with whose it is: the project's Tag height (Project properties) for the tag, or its
block's (Edit block) for an attribute, such as <i>0.06, the block's</i>. A copy brought from a
sheet of another scale prints at another size, and the box says both: <i>0.03 (the block's
0.06)</i>. A size typed there belongs to that copy, and is set on every selected symbol
at once. It stays the same on paper when the project's Tag height or the sheet's scale
changes; clear it to go back. Pin names keep the tag height. For a footprint, each line it can show (Tag, Part number, Description,
Block name and its ratings) with <b>Shown</b>, its <b>Text size</b> on paper (blank: its
block's, else the project's Footprint label height), the same size in the drawing, its
<b>Angle</b> and <b>Readable</b> (Keep readable), as in its attributes window.</li>
<li><b>Wire</b>: its <b>Wire number</b> (one wire at a time: typed, it is locked, and a number
another wire has asks whether it is a cross-reference, as the Wire number window does),
<b>Lock number</b>, <b>Named by device</b> and the <b>Label at</b> each end on a device (see
Ethernet cables named by device), its <b>Gauge</b> (blank: its layer's), <b>Gauge in its
label</b> (as its layer, shown or off: see Wire gauge and color), <b>Color in its label</b> (as the
project, shown or off: Wire color label), <b>Number placed</b> (As the sheet, Above the wire or
In line: see Wire numbers) and its length.</li>
<li><b>Text</b>: its wording, <b>Height (printed)</b> and <b>Height (in the drawing)</b> (a
multi-line note's lines are shown; double-click it to edit them), and <b>Bold</b> and
<b>Italic</b>.</li>
<li><b>Height printed and in the drawing</b> are the same height two ways, for a text, a
dashed box's note and a symbol's or footprint's text lines. Printed is how tall it is on the
printout, measured with a ruler. In the drawing is how tall it is in the sheet's own inches,
where the drawing is real size: the printed height times the sheet's scale. On a 1:2 sheet
everything prints at half its size, so 0.08 printed is 0.16 in the drawing. Type either one and
the other follows, in one Undo step. A text that came with a DXF or DWG shows what it really
prints at too.</li>
<li><b>Bold and Italic</b> (a text, a multi-line text and a leader's note) make the whole text
bold, italic or both: on screen, printed, in a PDF, and in a DXF (as text styles using Arial
Bold and Arial Italic, which AutoCAD reads). A bold text is a little wider, so a note that
wraps may wrap again. On a note with some words bold or italic, ticked or unticked it sets
every word, each keeping its other style.</li>
<li><b>Line</b>: its <b>Length</b> (kept from its first point) and
<b>Angle</b>.</li>
<li><b>Circle</b>: its <b>Radius</b>.</li>
<li><b>Leader</b>: its note's Bold and Italic (double-click it for the rest).</li>
<li><b>Other kinds</b> (dimensions, hatches,
dashed boxes, ladders, rail, duct, pictures, polylines, arcs) show General; double-click them
for their own windows.</li>
<li><b>Several selected</b>: a field they all have shows their one value, or <b>*varies*</b>
when they differ (a tick half ticked, a list's first item); set it and it is set on all of
them. Objects of different kinds show General only, but for texts, multi-line texts and
leaders together, which show Bold and Italic too.</li>
<li>A change applies at once: a text or number typed when you press Enter or leave the field
(not at every key), a number stepped with its arrows, the Up and Down keys or the mouse wheel
at each step, a tick or a list when you click it. Each is one step: Undo takes it back, and
the panel shows the drawing as it is after Undo, Redo or a change made anywhere else. A value
that can't be taken (a gauge that isn't one, one name for several selected with a source arrow
on a numbered wire among them: select that arrow alone) is said on the command line and changes
nothing.
The panel changes things through the same steps as the attributes window and the Wire number
window, which stay (double-click, or right-click).</li>
<li>It never holds up the drawing: a click is handled at once and the panel fills a moment
after, from what is selected only; while it is closed it does nothing.</li>
</ul>

<h2 id="devices-without-a-footprint">Devices without a footprint</h2>
<p>Every schematic device that goes in a panel should have a footprint on a panel sheet. While
one doesn't, KanzonasCAD marks it on the drawing with an <b>orange frame</b> and a dot at its
corner (on the screen only: never printed), and the status bar says how many there are, in
orange: <b>12 devices without a footprint</b>. Click it (or <b>Devices without a
footprint...</b>, Reports menu, and the Output and Panel tabs' Reports) for the list: tag,
description, block, sheet, where and location, in page order. Double-click a row, or press
Enter on it, to go to the device: its sheet shown, it selected and centered. The list stays
open while you work and follows the drawing. <b>Save as CSV or Excel...</b> writes it; it is
also a report sheet (Report sheet..., <b>Devices without a footprint</b>).</p>
<ul>
<li><b>Which devices need one</b>: schematic symbols with a tag of their own, devices and
parents (a coil, an operator, a breaker, a PLC module, a terminal strip). Contacts and the other
parts of a device (terminals, outlets, a module's continued piece) take their device's
footprint; off-sheet connectors, source and destination arrows, ground and everything that
isn't a placed symbol (wire numbers, ladders, rails, title blocks, dashed boxes) need none.</li>
<li><b>Devices in the field</b> are left out by their location (a device's own Location, else
its sheet's, as Cables between panels reads it): a location called FIELD (FIELD, FIELD-2...),
and, once a panel sheet names its location (Sheet properties: MCP...), any location no panel
sheet has (JB-1 with no JB-1 panel sheet). With no panel sheet naming a location, only FIELD
tells.</li>
<li><b>No footprint needed</b> (a device's attributes window, or the Properties panel) leaves
out one device you know goes on no panel. A symbol can say it for all its devices: in the
Library, its <b>Block properties...</b> has <b>No footprint needed (its devices start out
ticked)</b>. Every device placed from it then starts out ticked, and devices already placed
follow once the drawing takes the change (Yes when Block properties offers to update the
drawing, or <b>Update blocks from library</b>). Untick it on one device to have that device
need a footprint after all: that device keeps its own choice whatever its symbol says
later; ticking it again puts it back with its symbol. The built-in motors (Motor, Motor
3-phase) and the local disconnect (Local disconnect 3-pole, in the field at the motor) ship
ticked; the plain disconnects don't, since a main or a starter's disconnect is in the
panel.</li>
<li><b>Has a footprint</b>: a footprint on a <b>panel sheet</b> (Sheet properties: Type Panel)
that was placed for the device (it asks which device it is, see Which device a footprint is),
or one placed for none that carries the device's tag.</li>
<li>Project properties, Panel, <b>Mark devices without a footprint on the drawing</b> turns the
orange marks off (the count stays). It is worked out once per change of the project, never
while you move the mouse.</li>
</ul>

<h2 id="check-project">Check project</h2>
<p><b>Check project</b> (View menu, and the Output tab's Reports) lists every problem
KanzonasCAD finds in the project, in a panel docked at the bottom of the window: an
<b>Error</b> (red: something wrong), a <b>Warning</b> (orange: very likely a mistake) or
<b>Information</b> (blue: worth knowing). Each row says where it is (the sheet and its grid
zone) and what is wrong. <b>Click a row</b> (or move to it with Up and Down, or press Enter)
to go there: its sheet shown, what it is about selected and centered. The head of the panel
counts them; while the panel is open the list follows your changes, and <b>Check again</b>
makes it again at once.</p>
<ul>
<li><b>Errors</b>: duplicate device tags; duplicate wire numbers (on wires that aren't one
wire); two source arrows of one name; duplicate terminal numbers on a strip; two footprints of
one device; a cable name given to two cables (a conductor, or a marker name, on more than two
markers); cable markers under the jacket of another cable (in a project saved before 0.39.1,
until it is opened: opening gives them the jacket's cable); more
outlets than
a power distribution block has, or more wires than jumpered terminals have holes; a contact
whose device isn't in the project; a destination arrow with no source arrow of its name, an
off-sheet connector with no other end, or an off-sheet connector or cable marker with no name
(it joins nothing: double-click it to name it). The duplicates are the ones also framed in red on the
drawing.</li>
<li><b>Warnings</b>: a wire end or pin almost touching a wire, wire end or pin without joining
it (also framed in red); a wire end joined to nothing (no wire, no pin: an incoming supply
drawn that way shows here too); a wire tapped off the middle of another with no terminal or
device there (see Wire numbers, A terminal on a tap); a cable mark that crosses no wire, or
has no cable name (see Cable marks); a device without a footprint (see Devices without a
footprint); a device with no tag (a symbol with two pins or more, its tag blank: often a block
of your own made without a tag prefix; give it one in its properties, or a tag prefix in Block
properties; terminals, arrows, fan in/out markers and grounds aren't listed); a footprint on a
panel sheet with no device or strip of its tag on the
schematics; footprints overlapping each other on a panel sheet (side by side, touching, is
fine); a footprint not wholly inside the enclosure (see below); text printing smaller than the
minimum; a source arrow with no destination.</li>
<li><b>The enclosure</b> of a panel sheet is the largest closed outline (a closed polyline or a
rectangle) drawn on a layer named PANEL, ENCLOSURE or BACKPANEL, in any case. A footprint
touching its edge from inside is fine. A panel sheet with no such outline isn't checked.</li>
<li><b>Information</b>: a device or a pushbutton's or selector switch's contact block with no
catalog number (its own CAT, or its symbol's), so a contact block isn't left off the bill of
materials.</li>
<li><b>Text too small</b> is measured as it prints: a text's height on paper at its sheet's
scale (0.4" drawn on a 1:4 sheet prints 0.1"). The minimum is 0.08" to start. A text inside
a detail view's window that the detail view prints at the minimum or more isn't listed: it can
be read there (a panel's terminal labels, shown larger in a detail).</li>
<li><b>Mark as OK</b> (right-click a row) is for a problem that is meant: PLC modules that
interlock, so their footprints overlap. It is no longer listed (the head of the panel counts
those marked OK), however the objects it is about are moved or retagged; a mark of objects
erased goes away. <b>Checks</b>, <b>Show problems marked OK</b> lists them again, grayed
with (OK) after their level; right-click one and <b>Not OK (list it again)</b> takes the mark
off. Each mark is kept in the project and is one step to undo.</li>
<li><b>Several rows at once</b>: Shift+click selects a run of rows, Ctrl+click adds or takes
off one row. Right-click one of the selected rows and <b>Mark 2 as OK</b> (with the number
selected) marks them all in one step to undo; with marked rows shown, <b>Not OK 2 (list them
again)</b> takes the mark off all those selected. A right-click on a row that isn't selected is for that row
alone, and a click with Shift or Ctrl only selects (a plain click still goes to the
problem).</li>
<li><b>The list keeps its place</b>: when it is made again (after a mark, or an edit), it
stays scrolled where it was, the rows still listed stay selected, and when the current row
was marked OK, the next one down takes its place.</li>
<li><b>Checks</b> (the button at the head of the panel) ticks each check on or off for this
project, and sets <b>Minimum text height</b>. Both are kept in the project, and each change
is one step to undo.</li>
</ul>

<h2 id="wires">Wires</h2>
<p><b>Wire</b> (W; Draw menu and the Schematic tab) draws a wire on layer WIRES (move wires
to another layer afterward like any object: select them and pick the layer in the Layer box;
they stay wires). Click where it
starts (a symbol's pin, another wire, or anywhere), then where it goes: it runs straight across
and up or down, with one corner per click; the corner follows the cursor, and F flips it the
other way. The wire <b>ends by itself</b> when you click a pin or another wire; Enter ends it
anywhere; so does Esc or starting another command (what is drawn is kept). U takes back
the last click. A wire never runs <b>through a symbol's pin</b> on the way (that would wire
the pin to it): a click whose leg would pass through one isn't taken, the command line says
which pin, and you click on the pin to end there, or elsewhere. Nor does a wire <b>lie on top
of another wire</b> for part of its length (the two would look like one): such a click isn't
taken either (the corner the other way is, when that one keeps clear), and the command line
names the wire; click a point off it. The wire already on the pin it starts or ends on is the
exception: that is one circuit, and Clean up makes the two one.</p>
<p>A wire <b>goes around the symbols in its way</b>: when the leg to your click would run
through a symbol's drawing, it goes round it instead (straight across and up or down, the
fewest corners, 1/8 inch clear of it on paper), keeping off the wires already there (never
along one, nor turning or ending on one: a second wire round the same symbol takes the next
channel out, 1/8 inch farther), and it leaves a pin, and arrives at one,
straight out of the side the pin is on: a wire from above to a drive's L3 on its bottom edge
goes down beside the drive and comes up into L3 from below. The preview shows the way it will
go. With nothing in the way a wire is as it always was. A <b>bus</b> goes round them too, all
its wires: as close as the clearance lets it when its other wires are on the outside of the
turns, with room for them when they are on the inside. When there is no way round for a bus
that wide from where you clicked (its other wires already past the symbol), the click isn't
taken and the command line says so: click farther from the symbol, or start again with fewer
wires (N) or closer ones (D). Project properties, Schematic,
<b>Wires go around the symbols in their way</b> turns it off, and <b>...keeping this far from
them</b> sets how far (on paper: 1/8 inch to start, 0.25 for 1/4 inch).</p>
<h3 id="dragging-a-run-of-wire">Dragging a run of wire</h3>
<p><b>Dragging a run of wire</b> (AutoCAD Electrical's Scoot on a wire): select a wire and
drag the grip in the middle of one of its straight runs (or Scoot, click the wire, Enter, then
click the run): a run up and down moves left or right, a run across moves up or down, and its
neighbours stretch, staying square. The wires on it follow: a wire teed onto the run moves its
end with it, a wire carrying the run straight on moves with it, and one joined at a corner
stretches. An end of the run on a pin or another wire stays connected through a short jog. A
run with a symbol's pin on its middle (or at a corner of it) isn't moved: the command line
says so (move the symbol, or Scoot it along the wire). A dragged wire never passes through a
symbol's pin it didn't touch before (that would wire the pin in, two circuits made one): the
run goes where you put it, but a run whose new place would lie across a pin isn't moved (the
command line names the pin: drop it to one side), and where a stretched neighbour or a jog
would pass through a pin or another wire's end, that leg takes another way, as a moved
symbol's wires do (see Moving a symbol drags its wires): another square way (the run then
perhaps shorter on its line, the leg coming in from the pin's outer side), else round the
symbols, else any square way through the gaps between the pins, else a straight slanted piece.
The way it takes still runs past every pin the wire
stays on (a pin on a neighbour the drag made longer keeps its wire: the leg comes back in at
the neighbour's old corner). If no way clear of a pin is found for a leg, the run isn't
moved and the command line names the pin (drag it less far, or to one side of the pin). The
preview shows the plain drag; the clear way is worked out when you click.</p>
<p>Drawing a wire or a bus, <b>pins and wire ends always pull the point onto them</b> (the
green snap marker shows it), even with Object snap (F3) off, so a wire lands exactly on the
pin you click near; a symbol's insertion point (its middle, which is not a pin) is never a
target then, nor the lines of a symbol's drawing. If a wire end still stops just short of a
pin or another wire without joining it (within 1/32 inch on paper: typed coordinates, or a
point picked with the snaps off), a <b>red ring</b> marks it and the command line says how far
and from what ("A wire end stops 0.01" short of pin 2 of CR101 without joining it"); the ring
goes with the next change. Move the end onto the pin (its grip, with the snap) to join it.</p>
<h3 id="bus">Bus</h3>
<p><b>Bus</b> (BU; Draw menu and the Schematic tab) draws several wires side by side, three
phases say. A bus never runs through a symbol's pin on the way (that would wire the pin to it):
a click that would take one of its wires through a pin (leaving its pins back through the same
symbol's other pins, or across another symbol) isn't taken, and the command line says which
pin is in the way; click somewhere else, or U takes the last point back. Nor are its wires
ever joined to each other: a click that would turn the bus back into its own width (one of its
wires ending on another) isn't taken either, nor one where a wire of it would pass a hair
(under 1/32" on paper, never more than a quarter of the bus's own spacing, and for a pin
under 1/32" at its symbol's own size) beside a pin or another wire's end without joining it:
it would look joined and isn't. Nor one where a wire of it would lie along another circuit's wire
already there (another pole's lead, where the drive's leads already leave the way the bus goes,
say): the two would look like one wire and join, and the command line names the wire; click a
point that keeps clear of it. Along a wire of its own circuit (its pin's own lead) or a loose
wire joined to nothing, it is drawn and Clean up makes them one. <b>Start it on a symbol's pin</b> (a disconnect's L1, L2 or L3, a breaker's T1...)
and it takes that side of the symbol: as many wires as it has pins there, as far apart as they
are, the first from its first pin and the others from the others, whichever way you head off
(the first leg leaves the pins square); whichever pin you start on, the next clicks are where
that pin's wire goes. To start from only some of a side's pins (a safety relay's S52, S12,
S21 and S22, not S11 above them), type <b>P</b> (<b>Pick pins</b>) first and click each pin, in
any order: each one picked shows a short stub, a pin clicked again is left out, and Enter goes
on, the bus with a wire from each of them, the first from the first in the symbol's order. They
must be one symbol's pins, in one line and evenly spaced (every other pin is fine; a bus keeps
its wires the same distance apart, so draw an odd one as a wire). Click a pin of a symbol with
as many pins as far apart (any of a fuse
block's L1, L2, L3) and the bus lands wire for wire (T1 on L1, T2 on L2...) and is done,
arriving square onto its pins: when it can't with the corners you have, it takes one more (a
Z: across, up or down, across again), each wire on its own pin and none crossing another.
<b>Click on or near a device</b> (on its drawing, near a pin, or a pin of a side the bus can't
land on as it is) and the bus lands on the device's <b>nearest pins</b>: as many as it has wires,
the ones nearest where you clicked, on a side that faces the bus (a fuse block turned with its L
side away: its T side). The bus comes square at the side, and when the pins are closer
together or farther apart than its wires (a drive's control terminals, 1/4" apart, from a bus
1/2" apart), each wire jogs over onto its own pin near the end, none crossing another, the
wires and the pins in the same order across (a symbol turned round: wire 1 lands on the pin
across from it, not L1). When no way there lands (a side with fewer pins than the bus has
wires, or no way round what's in between, or a bus started on a symbol's pins heading back
through that symbol), it goes on drawing and the command line says why.
<b>Start it on a bus's open end</b> (the free ends of wires side by side, as far apart) and it
carries that bus on: each wire joins its own, keeping its layer. <b>Start it on wires side by
side</b> (on the middle of one of three phases running across the sheet) and it drops one wire
off each, the first off the farthest back, each with a dot where it leaves its own (a click
that would take one of them along one of those wires is refused: two wires drawn as one; so is
a corner among them, the wires doubling back past each other: click farther off them); <b>end it
on them</b> (the last click on one of them, the bus arriving square, its last corner clear of
them) and each wire lands on its
own, the first on the first it meets, crossing the others, and the bus is done: a vertical
3-phase bus onto horizontal L1, L2, L3. Started anywhere else, it uses the last bus's count and spacing (the same on paper on a sheet of another scale; 3 wires,
1/2 inch to start): type <b>N</b> (or just the number) for how many, then how far apart (1/2
inch; 12mm works too), or <b>D</b> for the spacing alone. Then click the path as for a wire:
every click turns it 90 degrees, as many times as you need, and all the wires turn together,
keeping their spacing. <b>S</b> runs it <b>straight</b> instead: each click goes straight
across or straight up or down from the last point, with no corner (S again goes back to
corners; the next bus remembers). Started away from a symbol's pins (in open space, or off
another bus), wire 1 is on top when the bus runs across and on the left when it runs up or
down, so L1, L2, L3 read top to bottom or left to right. Your first click sets which way it
runs, or type <b>V</b> (<b>Vertical</b>) or <b>H</b> (<b>Horizontal</b>), before the start or
any click after, and the next leg leaves that way, up or down or across, toward whichever side
the pointer is (with S, straight that way); a bus started off another bus or a symbol's pins
leaves them square. After a corner the wires turn together,
so the order follows the turn. Press <b>F</b> at any time while drawing to put the other wires
on the other side. Started on a symbol's pins, the other wires go where its other pins are. <b>W</b> (<b>Swap 1 and 3</b>) swaps phases 1 and 3 where
the bus lands on a device's pins, to run a motor backward: L1 lands on its third pin and L3 on
its first, L2 in the middle as it is. The two wires cross over just before the pins (or before
the jogs onto pins spaced otherwise) in square steps an eighth of an inch apart on paper: L3
steps across onto the first pin's line, L1 steps out to a line of its own beside the first,
then across to the third pin's line, so every crossing is a plain cross, never a joint. The
rubber band shows it before you click; W again (<b>Phases in order</b>) lands them in order.
It needs half an inch on paper of straight run before the pins: with less, the click isn't
taken and the command line says so (click a point farther out first, or W to land in order).
Each phase is one wire from its pin to the pin it lands on, so its wire number and its layer
(brown on the third pin, yellow on the first) go with it. A bus that doesn't land on pins
draws its wires in order. A <b>right-click</b> while drawing a bus opens a menu: <b>Enter</b>
(ends the bus, as a right-click does elsewhere), then the options the command line offers
(Vertical, Horizontal, Straight, Layers, Other side, Swap 1 and 3, Undo...), then
<b>Cancel</b>. <b>L</b> picks each
wire's <b>layer</b>, and so its color:
<b>Brown, orange, yellow (480 V)</b>, <b>Black, red, blue (208/240 V)</b>, <b>All black</b>,
<b>Wires</b> (the WIRES layer), or a layer for each wire; the layers it needs are added to the
project (WIRE BROWN, WIRE ORANGE...; black prints black and shows white on the black drawing
area), and the next bus remembers the choice. Enter or Esc ends it; each wire of the bus is an
ordinary wire, connecting wherever its ends land, whatever its layer.</p>
<h3 id="connections-and-crossings">Connections and crossings</h3>
<ul>
<li><b>Connections</b> are worked out from where wire ends are, never stored: a wire end on a
pin, on another wire's end, or on the middle of another wire connects there; clicked on a
symbol's drawing (not on a pin), it goes to that symbol's nearest pin. A wire ending on
the middle of another (a T), or three or more wire ends at one point, get a <b>dot</b>.</li>
<li><b>Crossings</b>: wires that pass through each other don't connect. Project properties,
Schematic, <b>Wire crossings</b> says how that is drawn: <b>Loop</b> (one wire hops over the
other, to start in a new project), <b>Gap</b> (one wire is broken briefly) or <b>Plain</b>
(they just cross: no dot means not connected; projects started before 0.17.1 keep theirs, plain
unless changed).</li>
<li><b>Which wire jumps</b>: the up-and-down one (to start) or the
across one.</li>
<li><b>Found by themselves:</b> crossings are found by themselves and follow the wires as they move; they print
and export to DXF (the jumping wire cut, the loop as a half circle).</li>
<li><b>Wire crossing</b> (WX; Draw menu, Schematic tab) places one by hand: click a wire where
it should jump, on a crossing or anywhere else on it (over a symbol's line, say). Type
<b>G</b>, <b>L</b> or <b>N</b> first for a gap, a loop or <b>none</b> (none hides a crossing
found by itself). A mark placed by hand lights up as a small circle when the cursor is over
it; select and Erase it to take it away.</li>
<li><b>Two wires on one terminal</b> (double landing): start a wire on a pin that already has
one, or end it there, and the new wire runs straight onto the pin like the first. Schematic
settings, <b>A second wire on a pin leaves it on a 45-degree lead</b>, makes it leave the pin on
a short 45-degree lead (1/4 inch on paper) and then run beside the first, as drawn by hand (to
the side the cursor is on; a third wire takes the other side; the lead keeps its angle when the
symbol moves); it is off to start. A wire coming from farther out arrives along the lead's way;
one coming from beside the pin (a jumper from the pin just above it, S11 to S52) comes straight
out of its own pin, straight down onto the lead's corner and down the lead, never past the
corner and back; leaving such a pin to go back beside it does the same the other way. Drawing a second wire on a pin asks how it is numbered, as
a tap does: <b>Enter</b> as the project numbers taps (with -1, -2: the wire on the pin's
number -1), <b>S</b> the same number, <b>N</b> a number of its own; double-click it to change
it later (Wire number window, <b>Tapped off</b>). A <b>Bus</b> started or ended on pins that already have
wires does the same, each of its wires on its own lead, all bending the way the bus turns;
one drawn in a single straight run has no turn to bend toward, so it keeps straight, both
ends on their pins.
Several wires on a pin get no dot: the pin is the connection.</li>
<li><b>Junction dots</b>: a dot goes only where a wire taps off another: where <b>three or more
wire ends meet</b>, or where a wire <b>ends on another wire's middle or bend</b> (a T), so that
wires leave the point three or more ways. Two wires meeting end to end get no dot, straight or
turning a corner. A wire carried on from a free end of another
joins it into one wire, with no dot; carried on from a point that is already a bend, or where
two wires already meet end to end, it makes three: a dot (on the screen both look like the end
of one wire). <b>Delete dot</b> (DELDOT, DD; Modify menu, Schematic tab: Edit wires, under More): click a
dot and it goes from the drawing, the print and the PDF; the wires still join there. Click the
same spot again (or Undo) to bring it back; keep clicking, Enter ends. It is kept with the
sheet.</li>
</ul>
<h3 id="moving-a-symbol-drags-its-wires">Moving a symbol drags its wires</h3>
<ul>
<li><b>Moving a symbol drags its wires</b>: the wire ends on its pins come along (Move, Rotate,
Mirror, Scale, dragging it or its grip), staying straight across and up or down (a jog is added
where needed), on every pin, two pins with the same name too (a drive's two GND). A dragged
wire never runs through another symbol's pin or another wire's end on the way (that would wire
it there): where the jog would, it takes another square way, clear of the symbols' drawings
(in from the side of the pin, say), else a way round the symbols, square, as Wire draws it
(even with "Wires go around the symbols in their way" off), each wire of a bus its
own way, side by side, else a square way that steps out a little beside both of its ends,
else any square way through the gaps between the pins and wire ends
nearby (the shortest, with the fewest corners). A wire with another wire teed onto it, or a pin
on its middle, keeps them: its way may come back in at any of them on its first runs. The way it
takes stops just short of no pin or wire (one that would look joined and isn't). Only where no
square way is clear does it take a straight slanted
piece from the pin to the rest of the wire: tidy it afterward with grips or by drawing the
wire again. Stretch does the same, also for a wire whose two ends it moved alike while its
corners stayed outside the window. Select the wires too and they move with it instead.</li>
<li><b>Placing a symbol on a wire</b> cuts the wire between the symbol's pins, as AutoCAD
Electrical does: drop a contact onto a rung and it is wired in. The same goes for a symbol
copied (Copy), moved (Move) or pasted (Ctrl+V) onto a wire: the wire is cut between its pins and
lands on both of them, in the same step (Undo puts the wire back whole).</li>
</ul>
<h3 id="scoot-and-align-devices">Scoot and Align devices</h3>
<ul>
<li><b>Scoot</b> (SCOOT, AESCOOT; Modify menu, Schematic tab): select devices (a motor, a
drive, a contact...), a base point, then where to. They move <b>with everything attached to
them</b>: the symbols wired to them, and theirs (a motor brings its drive and its contactor;
the drive brings the motor), and the wires between, straight across or up and down, whichever
way the mouse goes more. Where the branch meets a bus (its drops tapping the bus's wires), the
drops slide along the bus when you scoot along it, and stretch or shorten when you scoot
toward or away from it; the bus and the other branches stay. Type <b>O</b> (Only these) to
slide just the selected devices along their own wire, as AutoCAD Electrical's Scoot does,
across a rung or up and down a vertical wire, however you move the mouse: the wires on their
pins stretch on one side and shorten on the other, staying straight, and they stop short of a
wire's far end or corner (<b>A</b> goes back to everything attached). A scoot that would
pull a wire off a pin is refused and says why: a wire running uncut through a pin of what
moves, across the way it goes, or a wire of the branch running on through a pin of a device
that stays (cut it at that pin first with Trim wire, or select that device too).
<b>A wire's gauge and color label</b> (or the oval of a group): with nothing selected, run
Scoot and click the label or its oval, then where it goes: it slides along its own wire to the
point nearest the click, the same distance from the wire, and stays there through moves, cuts,
joins, saving and opening (one step; Undo puts it back). A group's oval stays within the stretch
where its wires run side by side: a click where they don't is refused ("Those wires don't run
side by side there"), and Scoot waits for another point. Type <b>R</b> at Scoot's first prompt to put every label and wire
number on the sheet back where the program places them (wire numbers put with Wire number label
stay). The labels can't be selected otherwise.</li>
<li><b>A wire number</b>: with nothing selected, run Scoot and click the number, then where it
goes: it slides along its own wire to the point nearest the click, on the same side of the wire
(in it, for in-line numbers), and stays there through moves, cuts, joins, renumbering, saving
and opening (one step; Undo puts it back).</li>
<li><b>Placed by the program or by you</b>: a number the program placed keeps the spot you
give it, and the wire's other numbers stay where they are; a number you put with Wire number
label just moves. A click on the wire itself, beside its number, still picks the wire.</li>
<li><b>Align devices</b> (AEALIGN; Modify menu, Schematic tab), as AutoCAD Electrical's
Align: click the device to line up with, then the devices to line up, and press Enter. Each
slides along its own wire (as Scoot) into line: the same column on rungs across, the same row
on wires up and down. One that would leave its wire stops where its wire ends (the command
line says so).</li>
<li>Wires are ordinary objects otherwise: grips stretch their corners (an end dropped less than
0.01" from a pin or another wire is put on it; an end dragged lands where you drop it, on a
pin too, but the wire on its way there never passes through a pin or another wire's end it
didn't touch before: it takes another square way, else round the symbols, else any square way
through the gaps between the pins, else a straight slanted piece; the preview shows the plain
drag). An end on a terminal strip's terminal pin dragged straight on past it is the one
exception: the wire stays on that pin and carries on through it, so a bus coming down onto a
terminal goes on below it to be tapped (unless it would touch the terminal's other side). Trim
and Erase work on
them (trimmed pieces stay wires), and they print and export (DXF) as polylines.</li>
</ul>

<h3 id="editing-wires">Editing wires</h3>
<p>The Schematic tab's <b>Edit wires</b> group (also on the Modify menu):</p>
<ul>
<li><b>Trim wire</b> (TRIMWIRE, AETRIM, TW), as AutoCAD Electrical's: click a piece of wire
and it goes, up to the nearest wire, pin or bend on either side (to the wire's end when there
is none): on a wire that turns a corner, only the straight run you clicked goes, up to the
corner. No cutting edges to pick, and only wires are trimmed, even where a symbol's line is
nearer. Where the piece left only crossed another wire (no dot there), its end stops 1/16"
on paper short of that wire, so the two stay unconnected; where it met a wire at a junction or a
pin, its end stays on it, still connected. Keep clicking; U takes back the last one, Enter
ends.</li>
<li><b>Delete wire</b> (DELWIRE, DW; on Trim wire's button): with objects selected, only the wires among them go
(window-select a whole area and the symbols stay); with nothing selected, click wires one by
one.</li>
<li><b>Delete component</b> (DELCOMP, AEERASECOMP; Schematic tab, Symbols group, and the
Modify menu): the selected symbols go (anything else selected stays), or click them one by
one, and the wire each one sat on is <b>joined back up</b> through where it was: delete a
contact from a rung and the rung is whole again, with its wire number; a 3-pole breaker
leaves its three wires whole. Wires are joined only where two pins face each other in line,
each with one wire carrying straight on, and no other symbol's pin lies between them.
<b>Erase</b> (the Delete key) still just erases, leaving the gap.</li>
<li><b>Clean up wires</b> (WIRECLEAN; under the group's More): cleans the selected wires, or every wire on the sheet
when none is selected, in one step (Undo puts it back): wires of no length and extra points
(repeated, or in the middle of a straight run) go, a wire drawn over another goes, and two
wires meeting end to end with nothing else there (no pin, no third wire) become one. A wire
ending on another wire's corner and carrying straight on from it (a column of drives fed one
after another, each drop drawn on from the corner of the one before) cuts that wire at the
corner, so its leg turning off to the device is a tap of the run with a number of its own
(9005-1, 9005-2...); Wire does this as you draw, and Clean up wires does it for a drawing made
before version 0.19.11. The device where the run ends keeps the run's number. The
command line then says what it did and how many wire ends connect to nothing, which is
usually a wire stopping short of where it should go. A wire that runs straight back over
itself at an end (drawn out past where it was needed and clicked back) loses the doubled piece,
so it is one straight wire again. <b>Wire</b> and <b>Bus</b> don't take such a click: the command
line says so, and you click on past it or off to the side, U takes the last point back, or
Enter ends the wire there.</li>
<li><b>Cleanup as you draw</b>: a wire drawn exactly where one already runs isn't added twice,
and a wire drawn on from another wire's free end joins it, so it is one wire. Trim wire and
Delete wire join the wires they leave meeting end to end. Turn it off with <b>Clean up wires
as they're drawn</b> (Project properties, Schematic).</li>
</ul>

<h3 id="three-phase-terminals-plc">Three-phase power, terminals and PLC I/O</h3>
<ul>
<li><b>Three-pole symbols</b> (breaker, disconnect, fuses, contactor power contacts, overload
heaters) have their poles 1/2 inch apart, top to bottom L1/T1, L2/T2, L3/T3, the spacing
<b>Bus</b> starts with: draw a 3-wire bus, then drop the breaker on it, and each pole cuts
its wire. The motor and the drive (VFD: L1-L3 in, T1-T3 out) line up the same way; the drive has a
ground on each side, PE1 under L1-L3 and PE2 under T1-T3 (3/4 inch below L3 and T3, so a bus
still lands on the three phases).</li>
<li><b>Contactor power contacts</b> belong to the contactor's coil like any contact (M601)
and list under it.</li>
<li>Two devices in one symbol, as they're bought and wired: the <b>Fused disconnect 3-pole</b>
(the disconnect and its fuses: tag DS, the fuse rating in each fuse) and the <b>Starter
3-pole</b> (the contactor's power contacts and its overload heaters: a contact of its
<b>Contactor coil</b>, so it shows the coil's tag, M601, and lists under it; the heaters'
rating under them). Each is 1 inch long, L1-L3 in on the left and T1-T3 out on the right,
and lines up with the other three-pole symbols. The <b>Overload contact NC</b> in the coil's
rung belongs to the same coil.</li>
<li><b>Drive control terminals</b> (JIC/Power): a small AC drive's control terminals in one
column, 1/4 inch apart, wires landing on the left: S1, S2, S+ (safety), 01-08 (stop and
digital inputs), 11-19 (+24V, +10V, analog in and out, opto outputs), R1, R2, R5, R6 (relays)
and C1, C2 (comms), each number in its box and what it is beside it. It is a contact of its
<b>Variable frequency drive</b>: placed, it asks which drive (as a contact asks for its coil),
shows the drive's tag (VFD101) and is listed under it. A drive with other terminals: Edit block
and change the texts and pins, then save it under a name of your own.</li>
<li><b>Terminals</b> belong to a <b>Terminal strip</b> (place the strip first, anywhere: it
takes a tag, TB601). Placing a terminal asks which strip, as a contact asks for its coil; it
shows the strip's tag and numbers itself on the strip: 1, 2, 3... (the lowest free number;
a copy takes the next one). Double-click a terminal to type its number instead. The strip
lists where its terminals are. <b>Terminal strips...</b> puts a strip's terminals in order,
renumbers them and adds spares and jumpers (Terminal strips, below). <b>A terminal on a
junction</b> (a tee, a wire running on with a drop off it, as a 24 VDC distribution rail; or
a + joined with a dot): click the terminal on the junction, or near it (within the terminal's
length), and its circle goes exactly on the junction, in place of the dot, turned along the
run, the way that keeps its tag and number off the wires: on a ladder's right-hand rail, with
the rungs coming in from the left, they go on the right; when neither way is clear, they go
to whichever side of it is (as Tag side puts them). No wire is cut: every wire at the junction lands on the terminal, the run on its
internal side and the branch on its external side (in the terminal plan and Terminal strips),
and the branch keeps its tap number (10004-1). At a + the straight pair with the lower wire
number is the run. Terminals of one strip on junctions of one wire are jumpered (a jumper
worked out from the drawing, shown in Terminal strips and the terminal plan; one not numbered
yet is on it too, and shows it in Terminal strips once you number it there), and Terminal
count counts the terminals placed on a tapped wire's junctions (with one jumper fewer)
instead of one per tap. A wire only passing over the point, or crossing another with no dot,
is no junction: a terminal dropped on a plain wire goes in line as before, cutting it.
Typed R, F or V before you click turns it on the junction as you turned it. Move, Copy and
Paste onto a junction keep its angle, and cut no wire there either.
<b>Terminals on junctions</b> (TERMJ, TJ; Terminals menu, and the Schematic tab's On the wire
group) puts a strip's terminals on many junctions at once, each as above. On the sheet shown,
select the wires that branch off where terminals go (the drops to each drive's S1, say) and
run it, or run it and select them, Enter when done: a terminal goes on each junction they
branch off from (selecting the run itself gives none). For other sheets, type <b>L</b>
instead: tick the sheets in the list and type wire numbers (10004, 10005); every junction on
those wires and their taps on the ticked sheets gets one. Not every tap is a terminal, so
there is no whole-project choice, and a junction that has a terminal already is left alone.
Then type the strip's tag (TB5; its button when the project has strips) and the first number
(Enter: the lowest free on the strip). They are numbered in order along each bus from its
start (its end on a symbol's pin, the source; else its first end top to bottom, left to
right), sheets in order, passing over numbers the strip has, and those on one wire are
jumpered. Each terminal takes as many wires as its block has holes (<b>Holes per terminal</b>,
below; 2 on the Terminal symbol): the wire's source goes in the first hole of its first
terminal and the drops fill the rest, so with 2-hole terminals the first drop shares TB5-1 with
the source and the next two are both TB5-2 (one number drawn on two junctions); with 3-hole
ones TB5-1 takes the source and two drops. A wire that has terminals of the strip already starts
its new drops on terminals of their own. One Undo step.
<b>Typing a terminal's strip and number as its Tag</b>, <b>TB901-1</b> (in its attributes
window, the Properties panel or when Insert asks which strip), makes it terminal 1 of strip
TB901: its Tag TB901 and its Terminal number 1, linked to the Terminal strip TB901 when
there is one. The same goes for a terminal block's footprint (TB901-24). Only when what
follows the last dash is a number, and no device is tagged with the whole of it; anything
else stays the tag as typed. <b>The strip's tag alone</b>, TB901, on a terminal with no
Terminal number of its own (typed as its Tag, or when Insert asks which strip it belongs to),
gives it the strip's <b>lowest free</b> number (1, 2 and 7 used: 3; 1 to 10 used: 11),
counted among the schematic terminals for a symbol and among the footprints for a footprint,
whether or not a Terminal strip symbol has that tag; a new strip's tag (TB, then no dash:
TB902) starts at 1, and anything else (TB901-A, a word) stays a tag as typed.
<b>A number its strip already holds</b>, typed (TB901-3 when Insert asks, its Terminal number,
or its Tag, in its attributes window or the Properties panel), asks <b>Terminal number
already used</b>: where the other one is, and the strip's lowest free number. <b>Use</b> it
takes that number, <b>Keep</b> keeps yours (one terminal drawn in two places on purpose;
Check project marks a real duplicate), and Cancel changes nothing (Insert asks which strip
again). A field set in the Properties panel for several terminals at once doesn't stop to ask:
a used number is kept and the command line names the free one. Terminals
tagged so before 0.31.1: <b>Update numbers and
cross-references...</b> offers to convert them all (below); double-click one and OK converts
that one.</li>
<li><b>PLC input</b> and <b>PLC output</b> points belong to a <b>PLC I/O card</b> the same
way, and list under it; double-click a point to type its <b>address</b> (I:0/3, %I0.3...),
shown under it.</li>
<li><b>PLC I/O modules</b>, drawn whole (Library, JIC/PLC): a box with the module's catalog
number at the top and its terminals down one side, one a rung (1/2" apart), each a pin
with its terminal number and what it is (<b>0  IN 0</b>); each point keeps its own wire
number. An input module's terminals are on its left, where its field devices' wires come in;
an output module's (1734-OB8, OB8E, OE4C and the generic output modules: sourcing) on its
right, so it sits on the left of the sheet with its loads to its right. Its tag goes above (PLC prefix: PLC601), and its
<b>SLOT</b> (double-click it, type 3) over the catalog number. Rockwell POINT I/O, as their
wiring diagrams give: <b>1734-IB8</b> (inputs 0-7), <b>1734-OB8</b> and <b>1734-OB8E</b>
(outputs 0-7), <b>1734-IE8C</b> (current inputs 0-7), <b>1734-OE4C</b> (outputs 0-3, C on 4
and 5, V on 6 and 7), and the <b>1734-VTM</b> and <b>1734-CTM</b> that bring V and C to the
IB8 and OB8 (all eight terminals V, or C). For any other make, <b>PLC digital input</b>,
<b>digital output</b>, <b>analog input</b> and <b>analog output module</b> of 4, 8 or 16
points: <b>Edit block...</b> renames their terminals to match the module, and Save block as
keeps it in your library under its own name. Each carries its manufacturer and catalog
number, so the Bill of materials lists it; PLC input and output points can belong to it as to
a PLC I/O card. To put the terminals on the right, Mirror it.</li>
<li><b>Import I/O list...</b> (Project menu) brings in an I/O list as its modules: a CSV file or
an Excel workbook (its first sheet) whose first row names the columns, in any order:
<b>Slot</b> (or Rack), <b>Catalog</b> (or Catalog number, Module, Part), <b>Point</b> (or
Channel), <b>Address</b>, <b>Tag</b> and <b>Description</b>. The rows of one slot are one
module, the library's symbol of that catalog number (1734-IB8...) or a generic module by its
name; each goes on a sheet of its own ("Slot 2 - 1734-IB8") after the sheet shown, its slot
shown, its tag of that page, and each point's address, tag and description written beside its
terminal, where the field wire comes in (layer PLC I/O): an input module a third of the way
across with the texts to its left, an output module at the left of the sheet with the texts to
its right. When your title block leaves no room there, the module and its texts are moved
clear of it, or, when they fit nowhere at the sheet's scale, the sheet gets the biggest scale
they fit at (as Fit does). Each point's address is also kept on the module (attributes ADDR0, ADDR1..., not
shown), for <b>Number wires on PLC I/O points by their address</b>. A module the library
hasn't got, or a point a module hasn't got, is left out and named on the command line. One
Undo takes it all back.</li>
<li><b>Two terminals a channel</b>: <b>PLC analog input module, 4, 8 or 16 channels IN/RTN</b>,
each channel's input above its return, numbered as a 1756-IF16 is drawn (IN-0 on terminal 2,
RTN-0 on 1, IN-1 on 4...).</li>
<li><b>A module over two sheets</b> ("SLOT 7 CONTINUED"): place <b>PLC ... module, 16
points, points 0-7</b> (or <b>16 channels IN/RTN, channels 0-7</b>) on the first sheet, with
its tag and slot, and <b>PLC ... module, points 8-15 continued</b> (or <b>channels 8-15
IN/RTN continued</b>) on the next: it asks which module it belongs to (type its tag, L lists
them, P picks it on the drawing), shows that module's tag and CONTINUED at the top, and
follows it when the module is renumbered or retagged.</li>
</ul>

<h2 id="wire-numbers">Wire numbers</h2>
<p>Every wire gets its number by itself: the page number and a two-digit count, <b>601</b>,
602... on page 6 (on page 12, 1201). A project with more than 99 wires on a page counts with
three digits (<b>6001</b>, 6002...), past 999 with four (60001): see <b>More than 99 on a
page</b> below. A project saved before KanzonasCAD 0.31 keeps three digits, so its numbers
don't change; the examples below use three digits too (6001 reads 601 in a new project). The number shows above the wire (beside it when it runs up and down), on its
longest straight piece, in the middle of the longest stretch clear of crossings and
junctions, <b>where it is out of the way</b>: when another wire, a symbol or its texts, a
cross-reference, or another number is there, it moves along the wire, or to the other side of it, to the first
spot where it touches nothing. With no room beside the wire anywhere, it is set off to the
side with a <b>short line</b> back to the wire (drawn, printed and exported with it). A
number you put with Wire number label stays where you put it, and Scoot slides any number
along its wire (Scoot and Align devices). A wire longer than 6 inches on paper shows it near <b>both ends</b> instead (Project
properties, Schematic: <b>Number near both ends of wires longer than</b>; Off for one).</p>
<ul>
<li><b>One number per connected wire</b>: wires joined end to end share it. A symbol's pins
don't join wires, so the number changes through a device or a terminal.</li>
<li><b>In line:</b> Project properties, Schematic: <b>Wire numbers placed</b>, <b>Above the
wire</b> to start, or <b>In line</b>: each number sits in its wire, centered on it, with a gap
round it, as AutoCAD Electrical's in-line wire numbers. The gap is drawn and printed, and cut
out of the wire in a DXF.</li>
<li><b>Where an in-line number goes:</b> along its wire to the first spot nothing else
crosses, as a number above moves; with none, it stays at the first. It is never set off to
the side.</li>
<li><b>A sheet's or a wire's own:</b> Sheet properties: <b>Wire numbers placed</b> (As the
project to start); a wire's Properties or its Wire number window (double-click it):
<b>Number placed</b> (As the sheet to start), set for every wire of its number.</li>
</ul>
<h3 id="wires-leaving-a-terminal">Wires leaving a terminal</h3>
<ul>
<li><b>Wires leaving a terminal</b> are numbered as Project properties, Schematic, <b>Wires
leaving a terminal are numbered</b> says:
<ul>
<li><b>Off the feeding wire where terminals are jumpered</b> (2011-1, -2...), otherwise
numbers of their own (new projects from 0.36.12): terminals jumpered together in Terminal strips (Add jumper) are one
bus. The wire on them first in the numbering order feeds it and keeps its number; every other
wire on them takes that number with -1, -2... in the numbering order, ending as <b>Tap
numbers end in</b> says: 2011 into TB902-11, jumpered to TB902-12 and TB902-13, gives 2011-1,
2011-2 and 2011-3 out of them. A terminal on no jumper (a single-level terminal, or two to four
side by side for a motor) gives each wire leaving it the next free number of its page, as any
wire takes. A terminal on a junction (a run with a branch off it) leaves its branch numbered
as a tap, as Tap numbers says. Terminal count doesn't count the wires leaving jumpered
terminals as taps.</li>
<li><b>The feeding wire's number and the terminal's</b> (new projects from 0.34.4 to 0.36.11): the wire feeding a
terminal keeps its number, and each other wire on the terminal takes it with a dash and the
terminal's number: 2011 into TB902-11, 2011-11 out of it; 10004 into TB1001-22, 10004-22.
Through a second terminal the wire follows the last terminal: the first wire's number and
that terminal's, 2011-11 into TB903-4 gives 2011-4 (a number you typed on the wire between,
555, gives 555-4). A
terminal on a junction (placed on a tee of a run and a drop) feeds the branch from the run: the
run keeps its number, the branch takes it with the terminal's, 2011-31. So does a wire run on
through one of a terminal's pins (its end stretched straight on past it): it keeps its number
(10005), the wire on the terminal's other side takes 10005-22. Renumber the terminal
and its wire follows. A branch that goes on through a destination or source arrow (or an
off-sheet connector) lands where the wire past its other arrows of that name lands: the
terminal plan's External to, the hole plan and the Device wiring list name that device
(TB902-2 to ETH101's pin on another page), not the arrow. (Up to 0.35.3 such a branch showed
as landing nowhere.) The wire feeding a terminal is the one of its wires first in the
numbering order (across and down: the one to the left or above). On a terminal block of
several poles each pole is a terminal of its own, with its pole's number. Two wires off one
feeder through terminals of the same number (TB902-5 and TB903-5) take 2011-5 and 2011-5a. A
terminal with no number yet gives -1, -2 instead, ending as <b>Tap numbers end in</b> says; on
a junction it changes nothing: the branch is numbered as any tap is (Tap numbers). Terminal
count doesn't count them as taps.</li>
<li><b>A number of their own</b> (projects from before 0.34.4 keep this one): each takes the
next free number of its page.</li>
</ul>
A number you typed (or locked) stays, and a wire you gave a number of its own (<b>N</b>) keeps
it. Changing the setting renumbers those wires in one step (Undo puts them back).</li>
<li><b>One terminal at a time</b>: select terminals and set <b>Wires leaving it</b> in the
Properties panel: <b>As the project</b>; <b>Off the feeding wire (2011-1, -2...)</b>, jumpered
or not (counting on through the terminals jumpered to it); <b>The feeding wire's and the
terminal's (2011-11)</b>; or <b>Numbers of their own</b>, on a jumper or not. On a junction
only The feeding wire's and the terminal's changes its branch; the others leave it numbered as
a tap. A terminal keeps its setting when the project's changes. Undo puts it back.</li>
<li><b>One wire at a time</b>: double-click a wire on a terminal and its Wire number window has
<b>Leaving</b> (TB903-1, say) with three choices: <b>As the project numbers them</b> (<b>As
the terminal numbers them</b> where the terminal says); <b>From
the terminal</b>, the feeding wire's number and the terminal's (9016-1), whatever the project
says; or <b>A new number of its own</b>, the next free number of its page. A wire set to From
the terminal leaves the terminal even where it comes first in the numbering order, so the other
wire there feeds it. A wire given a number of its own neither feeds the terminal nor takes a
number from it: set on the wire feeding it, the wire on the other side gets a number of its own
too. The wire keeps its choice when the project's setting changes, unless <b>Apply to wires set
one by one too</b> is ticked under the settings (it ticks itself when you change either
setting; untick it to keep wires set one by one as they are).</li>
</ul>
<h3 id="taps">Taps</h3>
<ul>
<li><b>Taps</b> (a wire whose end is on the middle of another, with a dot: a drop off a bus) are
numbered as Project properties, Schematic, <b>Wires tapped off a wire are numbered</b> says:
<ul>
<li><b>The wire's number with -1, -2, -3</b> (new projects): the drops off bus wire 2007 are
2007-1, 2007-2, 2007-3 in the sheet's numbering order, those off 2008 are 2008-1, 2008-2...,
and a tap off a tap takes a letter, 2007-1a, 2007-1b. The wires past the device a drop lands
on are numbered as usual. Adding or removing a drop renumbers the others on that wire
(unless their numbers are locked). A new drop never takes a number a locked wire has: off a
wire whose drops were locked at 2007-1 to 2007-3, a new one is 2007-4 wherever it is. <b>Tap numbers end in</b>, just under it, picks how:
<b>-1, -2, -3</b> (2007-1), <b>a, b, c</b> (2007a) or <b>-a, -b, -c</b> (2007-a). A tap off a
tap takes the other kind, without a dash: 2007-1a, 2007a1, 2007-a1, and one off that the first
kind again (2007-1a1). Letters are lowercase, so a tap is never taken for a distribution
block outlet's 2007A; after z come aa, ab... A sheet can choose otherwise (Sheet properties,
<b>Tap numbers end in</b>), and so can a tap (double-click it: the Wire number window's <b>Tap
number ends in</b>; the choice goes with the whole wire, and copies, cuts and trims keep it).
The tap's own choice comes first, then its sheet's, then the project's. Changing any of them
renumbers the taps it touches (Undo puts them back).</li>
<li><b>The same number as the wire</b> (projects from before 0.18.3 keep this one): a tap is
one wire with the wire it taps.</li>
<li><b>A number of its own</b>: each tap takes the next free number of its page.</li>
</ul>
A drop is a tap too where a bus wire ends at it and another wire carries straight on from there
(the bus going on to another row). A wire that ends on another's bend and carries straight on
along it is the same wire, not a tap: to number a drop drawn as one wire with the run that goes
on, draw the drop as a wire of its own.
Changing it renumbers the taps in one step (Undo puts them back). A number you typed stays.
A tap you set by itself (<b>N</b>, <b>S</b>, or the Wire number window's <b>Tapped off</b>)
keeps its own choice whatever the project says; <b>Apply to wires set one by one too</b> under
the setting (it ticks itself when you change the setting) makes them follow the project
again, wires leaving a terminal set one by one too.</li>
<li><b>A terminal on a tap</b>: a wire drawn from (or to) the middle of another, where
there is no terminal or device, is a bare tap (wires twisted together), so the command line
first offers a terminal there: <b>Enter</b> puts one of the strip offered (the strip used last,
else the project's first, else TB1), on the tap, numbered as Insert numbers one; type a strip's
tag (TB901) for one of that strip, or <b>N</b> for none. Taps belong on a distribution block
(a symbol whose <b>Wire numbers through it</b> is Distribution block or Power distribution
block, wired to its pins), a terminal or a device; Check project lists bare taps. Turn off its
check (<b>Wires tapped off another with no terminal or device there</b>, in Check project's
<b>Checks</b>) and nothing is offered.</li>
<li><b>Tapping off a wire</b>: draw a wire from (or to) the middle of another and the command line
asks: <b>Enter</b> numbers the tap as the project says, <b>S</b> gives it the same number as that
wire whatever the project says (a branch of a ladder rung, say: a seal-in contact), <b>N</b>
gives it a number of its own (it stays connected, with its dot; only the numbers differ).
Double-click the tap to change it later: <b>Tapped off</b> has the same three choices.</li>
</ul>
<h3 id="wire-number-label">Wire number label</h3>
<ul>
<li><b>Wire number label</b> (WIRELABEL, WL; Modify menu, Schematic tab: Edit wires): click a
wire anywhere along it and its number shows there too, as many places as you like. It always
shows the wire's number as it is now, never a copy typed in, so renumbering changes every one.
It goes with the wire: moved, copied, joined, cut (each piece keeps the labels on it), undone
and saved with it. Type <b>R</b> then click near one to take it off; <b>U</b> undoes the
last.</li>
<li><b>A click where the number already shows</b> lays no second copy over it: one you put
there moves to the click, and on the number the program placed the command line says so and
adds nothing (Scoot slides that one along the wire).</li>
<li>Numbers are given in the sheet's <b>numbering order</b> (the project's, Project properties,
Schematic, unless Sheet properties gives the sheet its own: across then down, down then across,
or along the wires) and then <b>kept</b>: drawing more doesn't renumber what's there. A new
wire takes the lowest free number of its page, so a deleted number comes back. When a page's
number changes (a sheet added before it, or a bill of materials growing a page), its wires
keep their counts on the new page, as device tags do: 1510 becomes 1610.</li>
<li>When two wires are joined, the lower number stays; when one is cut in two (a symbol placed
on it, Trim), the part later in order takes a new number.</li>
<li><b>Double-click a wire</b> to type its number (for it and every wire joined to it).
<b>Lock this number</b> ticks itself when you type one: numbering leaves a locked number alone.
Untick it to keep the number for now but let numbering change it (Renumber sheet, a new page
number, or a number that isn't of its sheet's page). Clear the number to let numbering give one
back. For a tap, the same window has <b>Tapped off</b>: as the project numbers taps, the same
number as the wire it taps, or a number of its own. For a wire on a terminal, it has
<b>Leaving</b> instead: as the project numbers them, from the terminal (9016-1), or a new
number of its own (Wires leaving a terminal, above).</li>
<li>Typing a number another wire already has asks whether this is a <b>cross-reference</b>:
<b>Source</b> (this wire goes on to that one) or <b>Destination</b> (it comes from there) puts a
pair of arrows with a new name on the open end of each wire (the end on nothing): a <b>Source
arrow</b> pointing out where the wire leaves and a <b>Destination arrow</b> pointing in where it
arrives. They are then one wire with that number, and each shows
the other's place under it (7-A2). One step: Undo takes it all back. <b>No: just the same
number</b> gives this wire the number as typed, without connectors, and locks it (numbering
would give an unlocked one a free number again), and that number is then kept on purpose: it
isn't marked as a duplicate. A wire with no open end
(both ends on pins or wires) says so: draw it out to where it leaves the sheet first. A wire
going into a cable (its end on a Fan in/out marker) needs no arrows, and the box says so: it
takes its number through the cable, from the wire on the marker of the same cable and conductor
at the cable's other end.
A wire has one source arrow: when the other wire leaves through one already, Destination puts
just a Destination arrow of its name on this wire (it arrives from there), and Source is
refused with a message; when this wire has a source arrow already, both are refused (type its
number on the other wire instead, and answer Destination).</li>
<li><b>Wires to or from outside these drawings</b> (an Ethernet cable from another cabinet,
power coming in from the plant's panel): put a Source arrow where the wire leaves, or a
Destination arrow where it comes in, and type where it goes in its <b>Comes from / Goes to</b>
field in the Properties panel ("CABINET B SW1 PORT 4", "PLANT POWER MDP-1 CKT 12"). The arrow
shows that text under it in place of its other half's place (an arrow that has its other half
too shows it on a line of its own under that place: "To IO Link JB"), Check project doesn't ask
for its other half, and the Wire list and the Device wiring list name it as where the wire goes: "to
CABINET B SW1 PORT 4" for a source arrow, "from PLANT POWER MDP-1 CKT 12" for a destination.
Clear the field to make it an ordinary arrow again.</li>
</ul>
<h3 id="duplicates-and-near-misses">Duplicates and near misses</h3>
<ul>
<li><b>Duplicates are marked.</b> A device tag two devices have, or a wire number two wires
that aren't joined have, anywhere in the project, gets a <b>red frame</b> round it on the
drawing, on every sheet it is on, until you fix it (on the screen only: it doesn't print). When
one appears (a tag typed, something pasted, a number locked), the command line says which and
on what sheets. Two source arrows of one name on two wires are a duplicate too ("two sources
named 9003": a wire has one source and its destinations), marked red at each. So is a
strip's <b>terminal number used twice</b> ("duplicate terminal TB901-3"): among its schematic
terminals (each terminal of a terminal block of several counted), and apart from them among
its terminal footprints ("TB901-3 (panel)"); a schematic terminal and its footprint sharing a
number is how they are matched, not a duplicate. Two <b>footprints of one device</b> (or of
one tag) are a duplicate too ("2 footprints of CR201"), marked red at each (not a terminal's
footprints: they share their strip's tag). A <b>footprint tagged with what no schematic device
has</b> (a terminal's: no strip of that tag) gets an <b>orange</b> frame instead (red is for
duplicates, orange for what doesn't exist, as for a device without a footprint; Project
properties' orange marks setting turns both off), and the command line says so ("Footprint
CR9: no device CR9 on the schematics"), until a device takes that tag or the
footprint is linked to one (double-click it). Not
duplicates: a contact or a footprint showing its device's tag, wires joined by off-sheet
connectors or one source and its destination arrows (one wire, on any sheets; a source beside
a destination of its name carries the wire on), a number kept with "No: just the same number",
and the blanks a copy leaves for you to type.</li>
<li><b>Near misses are marked too.</b> A wire end or a symbol's pin that almost touches a wire,
a wire end or another symbol's pin without being joined to it (nearer than 0.01", drawing
units, but not on it) gets a red frame round the spot, on every sheet, until you fix it (on
the screen only: it doesn't print), and when one appears the command line says where, how far
and from what ("A wire end at 1-C4 is 0.0089" from a wire without joining it", by the
sheet and zone). It looks connected and isn't. This happens most with a symbol turned to an odd angle
(45 degrees): its pins aren't on the grid, so a pin, or a wire run from one, can stop a few
thousandths from a wire it has nothing to do with. The program doesn't join them for you (that
could wire two circuits together). To clear the mark, either move the two apart (Move the
wire or the symbol away), or join them on purpose: draw the wire onto the pin or wire with the
snaps, or drag its end with a grip (an end left less than 0.01" from a pin or wire is put on
it). Crossing wires that pass through each other with no end near aren't marked, nor are ends
and pins on slanted runs (where a slanted wire crosses is chance).</li>
<li>When a sheet's page number changes, its unlocked wire numbers follow (6001 becomes 7001),
as device tags do.</li>
<li><b>Renumber sheet</b> also numbers the sheet's unlocked wires again, 01, 02... (001,
002... with three digits) in order.</li>
<li><b>More than 99 on a page</b>: two digits end at 199 on page 1 (1100 would read as a number
of page 11). When numbering would give a page its 100th wire number (a wire drawn or cut, a
symbol placed on a wire, Renumber sheet, Update numbers, a page renumbered, copies, a circuit
or UDT placed), it asks once for the whole change: <b>Switch the project to three-digit wire
numbers?</b> <b>Yes</b> renumbers the whole project in one step of its own (Undo takes it
back): every number numbering gave keeps its page and count in three digits (601 becomes 6001;
on page 12, 1201 becomes 12001), taps and distribution outlets follow the number they come from
(601-1 becomes 6001-1), and the new wires get theirs (1100). A number typed and locked stays as
it is; when it reads as a count in three digits (1005 typed is page 1's 005) the wire that had
that count takes the lowest free one. <b>No</b> leaves the new wires without a number and says
why on the command line; it isn't asked again while the project is open. With three digits the
1,000th wire of a page asks the same way about <b>four-digit wire numbers</b> (6001 becomes
60001). <b>Wire number digits</b> in Project properties (Schematic) sets 2, 3 or 4 at any time,
renumbering the same way; fewer digits only while no page has more wires numbered by page than
they count (it says so and keeps them). With four, past 9,999 the new wires are left
unnumbered and it says so. Wires numbered by a PLC point's address aren't counted.</li>
</ul>
<h3 id="distribution-blocks">Distribution blocks</h3>
<ul>
<li><b>Distribution block</b> (Library, JIC/Wiring): the wires on its outputs take the number
of the wire on its input with A, B, C... added (6001A, 6001B; after Z come AA, AB...).</li>
<li><b>Power distribution block</b> (Library, JIC/Wiring: <b>Distribution block 3-pole</b> and
<b>Distribution block outlet 3-pole</b>): the block, tagged PDB101..., takes the three phases
on its L1, L2 and L3, where the feeder ends; type how many outlets it has a phase in its
<b>OUTLETS</b> attribute as on its part (1:18, or 18), shown under it. Each outlet belongs to a
block (placing one asks which, as a contact asks for its coil) and numbers itself on it:
<b>PDB101-1</b>, <b>PDB101-2</b>..., on any sheet, with a cross-reference to where its block
is. The wires on an outlet's T1, T2 and T3 take their phase's number with the outlet's letter:
outlet 1's are 6001A, 6002A, 6003A, outlet 2's 6001B... (each phase keeps its own number).
More outlets than OUTLETS says are marked red and named on the command line. Placed on a bus
whose phases are spaced other than 1/2" (its L1 clicked on the top wire), the block or outlet
is drawn to fit them, as "Distribution block 3-pole (0.75" poles)".</li>
</ul>
<h3 id="off-sheet-connectors">Off-sheet connectors</h3>
<ul>
<li><b>Off-sheet connector</b> (Library, JIC/Wiring): place one where a wire leaves the sheet
and one where it comes back on another sheet, with the same name. Placing one asks its name:
Enter takes the one offered (a connector still waiting for its other end, else the next free
letter). The wire keeps the number of the sheet it starts on, and beside each connector its
other end's place shows (<b>7-A2</b>), outside the connector on the side away from its wire,
whichever way the connector is turned. <b>Source arrow</b> and <b>Destination arrow</b>
(Library, JIC/Wiring) are the same, drawn as arrows on the wire's end: a source arrow points
away from the line where the wire leaves, a destination arrow's tip is on the line, pointing
into it, where the wire arrives. Past each arrow's far end (not over the wire), the wire's
number and the other arrow's place (<b>2046 / 7-A2</b>), turned the way the arrow is: on a wire
running up and down it reads up, in line with the wire (as that wire's number reads); across,
it is level. A source arrow placed on the end of a numbered wire is named by the wire's number (2046):
nothing to type (unless another source arrow has that name: then it asks). It keeps following
it: when the wire is renumbered (a number typed, Renumber sheet, Update numbers), the source
arrow takes the new number and its destination arrows follow their source. A source arrow
never numbers its wire by an old name: it always takes its own wire's number, unless that
number was typed through it (below). A wire has one source: a second source arrow of the same
name on another wire (a rung copied before 0.30.8, which kept its arrow's name) isn't joined
to the first; numbering gives its wire a number of its own and the arrow takes it, as
Renumber sheet, Update numbers or any edit on the project does for a project saved so. It
takes its wire's number also when another arrow pair already goes by that number on the same
wire (a number typed on a wire it is joined to), but not one a pair on another wire has. Two
sources of one name that each wire's typed number holds are marked as a duplicate ("two
sources named 9003"). A destination arrow and its wire always show their source's number, on
every sheet the wire reaches; a number typed on a destination's wire numbers the whole wire,
its source included. A wire carried on by
arrows is numbered where its source is (page 6: 6012), whatever sheets its destinations are
on. A number locked on a destination's wire before an arrow joined it to the source (typed
there earlier) doesn't take the source's wire over: the source keeps a number of its own page and
the destination follows; a number typed on either side once they are joined numbers the whole
wire. So a name typed for a source arrow on a numbered wire (its attributes window, or Tag in
the Properties panel) renumbers the wire, as that number typed on the wire does: the wire takes
it, locked, its destination arrows and their wires follow, and a number another wire already
has asks whether it is a cross-reference, as there (cancelled, the name stays as it was); one
step, with the rest of the window's answer, that Undo takes back. A name the arrows of another wire already go by (6010A, for a wire numbered 6010a or 6010A) would join the two wires: typed for a source arrow it is refused, with a message, and nothing changes, unless you answer Source or Destination to the cross-reference question (asked when a wire is numbered that, and only of use when those arrows are on it). When the arrows of that name are on a third wire, not the one with that number, it is refused whatever the answer (taking it would join that wire too): the message says so; rename or erase those arrows, or type another name. A name another pair already goes by is left alone, so two pairs never join. A destination arrow
offers the name of a source still waiting for it (or <b>List...</b> on the command line picks the one it continues from a list of them, wire number and place, waiting ones first; <b>Pick on drawing</b> lets you go to its sheet and click it, and comes back; a destination paired either way is <b>linked</b> to that source arrow: it shows that one whatever the order of the others, and follows it when its wire is renumbered, until that source arrow is deleted. Double-click a destination arrow to change it: <b>Comes from</b> lists every source arrow, or <b>Automatic</b> pairs it by order; a name typed for a linked destination, with Comes from left as it was, or its Tag in the Properties panel, pairs it by that name instead, no longer linked); placed, its wire takes the source's number
and its layer (480V BRN, with its color and gauge). Each arrow shows only its other half's
place: a destination its source, a source its destination. A wire carried on over several
sheets (page 4 to 5 to 6, a destination and a source on page 5) shows only the next or the
previous hop: page 4's source shows page 5, page 6's destination shows page 5's source. A
source carried to two sheets with no hop between them shows both. Hops on one sheet work the
same way: a ladder's rail with a destination at its head and a source at its foot is one run,
in the order the runs start across the sheet, so the left ladder's foot feeds the right ladder's
head and the right ladder's foot goes on to the next sheet. A source with nothing after it yet
shows <b>?</b>. On a second line under it,
the device the wire goes straight to at the other arrow (<b>VFD201</b>), so you see where the
wire goes and to what without turning to that page. Terminals on the way are passed through to
the device past them; a terminal with nothing past it, or a T past it, shows itself
(<b>TB1-12</b>). It
is set at three levels, each overriding the one before: <b>Source and destination arrows show
the device at the other end</b> (Project properties, Schematic; on to start), <b>Arrows show
the far device</b> in Sheet properties (<b>As the project</b>, <b>Shown</b> or <b>Off</b>, for
that sheet), and <b>Show the far device</b> in an arrow's attributes (double-click it:
<b>As the sheet</b>, <b>Shown</b> or <b>Off</b>, for that arrow alone). Nothing shows when that
wire lands on nothing there, tees off to more than one device, or carries on to another
arrow.</li>
</ul>
<h3 id="source-destination-arrows-and-fan-in-out">Source/destination arrows and Fan in/out</h3>
<ul>
<li><b>Source/destination arrows</b> (SIGARROW, SDA; Draw menu, Schematic tab:
Cross-references), as AutoCAD Electrical's signal arrows: click near the open end of the wire
where it leaves (an end on nothing: a Source arrow goes there), then near the open end where it
arrives, on this sheet or another (go to it in the Sheets panel: the command waits), and a
Destination arrow goes there. They get a new name, the two wires become one wire with the
source's number and the destination's wire takes the source wire's layer, and each arrow shows
that number and the other's place. It goes on with the
next pair; Enter or Esc ends it. An end connected to something, or the same wire twice, is
refused with a message.</li>
<li><b>Fan in/out</b> (FAN, FANINOUT, FIO; Draw menu, Schematic tab: On the wire): a cable's
conductors fanned in at each end, as AutoCAD Electrical's fan-in/out markers. Select the
wires of the conductors (or start it with them selected), then click the cable's point, where
they meet. Each wire's end nearer that point gets a <b>Fan in/out marker</b> showing its
conductor number, 1, 2, 3... as the wires read: top to bottom for wires running across, left
to right for wires running up or down, whichever side the point is on (so both ends of a cable
match, wire for wire). From each marker a line goes to the point, drawn as a
cable fans in: straight on the way the wires run for half an inch past the farthest marker,
then curving into the point (see The cable jacket below). When the point isn't ahead of the
markers, the lines go straight to it instead. Each conductor's wire number stands just past its
marker, over its line toward the point, so a port's numbers never print over each other.
Then type the cable's name, or press Enter for the one offered: a cable waiting for its other
end on another sheet, else the next free <b>W</b> with the page and two digits (W2101 on page
21). At the cable's other end, do the same with the same name: the two markers of one cable
and number are one wire, with one wire number through, as off-sheet connectors are. The
markers show their number, not a cross-reference. The command line says how many conductors
matched the other end, which are still waiting for it, and any number with more than two
ends. A wire whose end has a marker already is passed over. One step to undo.
<br>A connector's pins can be the conductors too, such as an IO-Link master's M12 port with
its pins drawn in a square: while Fan in/out asks you to select, click one of the port's pins.
It picks every pin of that port (the pins close together round it, not the next port's) and
rings them; click a picked pin to leave it out, or pins of another port to add them, then
press Enter and click the cable's point. The port's markers stand in a column on the cable's
side of it, a quarter inch apart on paper and at least a quarter inch past its pins, numbered
by the pin (pin 3 is conductor 3). Each pin gets a short wire to its marker, at 45 degrees and
then straight, the pins farther from the cable passing outside the nearer ones, so the wires
never cross the port or each other; from the column the lines go on to the point as above. A
pin that already has a wire is left out: select that wire instead. Pins and wires can be
mixed; then the conductors are numbered 1, 2, 3... in order (or take the first end's
numbers: see The second end below).</li>
<li><b>The cable jacket</b> (Fan in/out): where the conductors come together, a <b>Cable
jacket</b> is drawn on from the cable's point, a hatched box like a cable's outer sheath, with
the cable's name over it and its type and locations under it, and past it the cable's one
line, half an inch long. Draw that line on to the cable's other end, or stretch it with its
grip. The jacket
isn't a part on the bill of materials.</li>
<li><b>Cable type</b> (Fan in/out): select any of the cable's jackets and type its Cable type in
the Properties panel (12C #14 TC): every jacket of that cable, on every sheet, takes it, in
the same step.</li>
<li><b>Conductor numbers</b> (Fan in/out): select a marker and type its Conductor in the
Properties panel, or double-click the marker's number and type it there (letters too, such as
1A): the cable's marker of that conductor at the other
end, on any sheet, takes the same number in the same step. Typed to match the one marker
still waiting at the other end, the two join as one wire.</li>
<li><b>A marker's cable</b> (Fan in/out): select one or more markers and type their
<b>Cable</b> in the Properties panel, or double-click a marker and type it in its window. A
marker still named for its old cable (W101-3) is renamed with it (W200-3); a name you typed
stays. Its two ends pair by Cable and Conductor, so type the same Cable at both ends.</li>
<li><b>Markers in a jacket carry its cable</b> (Fan in/out): a marker whose line goes into a
jacket always has that jacket's cable. Markers copied or drawn into the jacket of another
cable take its name in the same step (W101-3 becomes W102-3).</li>
<li><b>Typing a marker's Cable in a jacket</b>: renames the jacket's cable, as Renaming a cable
does.</li>
<li><b>Projects saved before 0.39.1</b>: markers in the jacket of another cable are put right
when it opens, in one step Undo takes back.</li>
<li><b>The second end</b> (Fan in/out): at a cable's second end, with as many conductors as
its first, the markers take the first end's numbers in reading order, letters too: a cable
whose conductors were renamed A, B, C at its first end is lettered A, B, C at its second.</li>
<li><b>Cable arrows</b> (Source/destination arrows): to carry a cable to another sheet, click
the cable's line past its jacket (or the jacket itself), then the spot on the other sheet. The
source arrow goes on the open end of that line. The two arrows take the cable's name (W101),
not a wire number, and show each other's place.</li>
<li><b>Where the cable arrives</b> (cable arrows): the arrow brings a short line, a jacket of
that cable and the cable's point past it. Run Fan in/out there, click the point and give the
same name, and the conductors match the first end.</li>
<li><b>Onto a line already drawn</b> (cable arrows): click a line of that cable already drawn
on the other sheet, and the arrow goes on its open end.</li>
<li><b>What cable arrows refuse</b>: a second source arrow for a cable, and a wire's end or
another cable's line as its destination.</li>
<li><b>One jacket a page</b> (Fan in/out, cable arrows): a cable gets one jacket on each sheet
it is on. Fan in/out at the far end, on a sheet where the cable has a jacket already, draws
the lines to the point only, and an arrow arriving there brings only its line.</li>
<li><b>The jacket's locations</b> (Fan in/out): under the cable type, each jacket shows the locations of
the sheets the cable is on, in sheet order (MCP - JB-1), from each sheet's location in the
Sheets panel; it follows when one changes. The Properties panel shows the jacket's Locations
but doesn't take typing there: set each sheet's location instead.</li>
<li><b>Renaming a cable</b> (Fan in/out): type a new Cable on its jacket in the Properties
panel. Its markers (W101-3 becomes W200-3; a name typed on a marker stays), its jackets on
other sheets and its cable arrows take the new name in the same step.</li>
<li><b>A name two cables share</b> (Fan in/out): renaming changes it on that jacket's sheet
only, since which far end is this cable's can't be told. Check project lists such a name.</li>
<li><b>The marker shows only its number</b> (Fan in/out): no circle, so it doesn't look like a
terminal. A project made before 0.37.6 still has the circle on its markers until Fan in/out
next runs in it; then every marker in it shows only its number.</li>
<li><b>The middle of the wires</b> (Fan in/out): while Fan in/out asks for the cable's
point, the middle of the conductors' ends is a <b>Midpoint</b> snap: halfway between the first
and last end, at the end of the wires nearer the cursor. To put the point off to the side and
level with that middle, tick Midpoint and <b>Extension</b> in Object snap, hover over the
middle, then move along the way the wires run: the point stays in line with it.</li>
<li>Project properties, Schematic: <b>Number wires</b> (on to start) and the height of wire
numbers and cross-references.</li>
</ul>
<h3 id="cable-marks">Cable marks</h3>
<p class="where">Draw menu; Schematic tab: On the wire (the Fan in/out button's arrow)</p>
<ul>
<li><b>Cable mark</b> (CABLEMARK, CMARK): names a cable whose conductors are drawn as plain
wires, with no Fan in/out: a 480V circuit drawn from a terminal block in the panel to a
disconnect and a motor in the field, run as one four-conductor cable. It draws a short line
across the wires with a tick at each end, and past its second end the cable's name and
type.</li>
<li><b>Step 1</b>: click a point on one side of the cable's wires, then a point on the other
side. The wires the line crosses are the cable's conductors. A line that crosses no wire isn't
taken: click again, across the wires.</li>
<li><b>Step 2</b>: the cable's name. <b>Enter</b> takes the one offered: W, the page and the
next two digits no cable has (W1401, W1402 on page 14). Or type one (W100). The buttons also
offer the cables marked only on other pages, to mark the other end of one of them.</li>
<li><b>Step 3</b>: the cable's type, as 4C 12AWG; Enter leaves it empty. For a cable
already marked elsewhere, Enter takes that cable's type.</li>
<li><b>One mark is enough</b> on a page: it names every wire it crosses, along their whole
length. Mark a cable a second time only where the drawing makes it hard to follow: a long run
across the page, or its other end on another page.</li>
<li><b>Marks of one name are one cable</b>, on one page or several. The pull list (Cables
between locations...) lists every conductor its marks cross under that cable's name and type,
and the bill of materials lists the cable.</li>
<li><b>Properties</b>: select a mark for its <b>Cable</b>, <b>Cable type</b> and <b>Text
height (on paper)</b>. A new Cable goes on the marks selected only. A new Cable type goes on
every mark of that cable, on every page.</li>
<li><b>Moving it</b>: move, copy, rotate or mirror it as any object; its grips move either end
or the whole mark. A mark follows the wires it crosses now: move it off them and it names
none (Check project lists such a mark).</li>
</ul>
<h3 id="plc-wire-numbers">Wire numbers by PLC address</h3>
<ul>
<li><b>Number wires on PLC I/O points by their address</b> (Project properties, Schematic, or
Schematic settings...; off to start): a wire on a PLC module's input or output point (a
terminal marked <b>IN n</b>, <b>OUT n</b> or <b>IN-n</b>; not V, C, RTN or other power and
common terminals) is numbered by that point's address, as if typed: the whole wire, up to
the devices it lands on. The address is the one <b>Import I/O list...</b> brought in for the
point, as the list writes it (Local:3:O.Data.0); otherwise it is made from the module's
<b>SLOT</b> and the point: <b>O:3/0</b> for output 0 of slot 3, <b>I:2/7</b> for input 7 of
slot 2 (a continued piece uses its module's SLOT). A <b>PLC input</b> or <b>PLC output</b>
point's wire takes the point's <b>address</b> (ADDR). A module with no SLOT and no address
kept leaves its wires numbered as usual (by page), and the command line says so when it starts:
<b>PLC1503 (page 15) has no SLOT: the wires on its I/O points take page numbers, not their
addresses</b>; double-click the module and type its SLOT, and its wires take their
addresses. <b>...with the page in front</b> (on to start) puts the page of the module's point
before the address, so the number shows where the wire starts: <b>6-O:7/4</b> for output 4 of
slot 7 drawn on page 6; turn it off for the address alone. An analog channel with both its
voltage and its current terminal wired (a 1756-OF8's <b>VOUT-4</b> and <b>IOUT-4</b>, both
channel 4) numbers the two wires with <b>V</b> and <b>I</b> after the address,
<b>6-O:7/4V</b> and <b>6-O:7/4I</b>; with only one of them wired, its wire takes the address
alone. A channel's return (RTN) is not a point: its wire is numbered as usual. A locked number
(typed by hand) stays. A wire on
two points takes the first of their addresses in order that no other wire has: beside a wire
on I:2/7 alone, a wire on I:2/6 and I:2/7 is I:2/6, and a wire on I:2/7 and I:2/8 is I:2/8.
Two separate wires with no other address to take (two modules both slot 3, two wires on one
terminal) both take it and are marked as duplicates, never joined. Changing
the setting, a SLOT or an address renumbers them with that change; turned off, they take
page numbers again.</li>
<li>Wire numbers go into PDF and DXF exports as text.</li>
</ul>

<h3 id="ethernet-cables-by-device">Ethernet cables named by device</h3>
<p class="where">Layers...; Project properties, Wire layers tab; Properties (one cable)</p>
<p>A wire layer can number its wires by the tags of the devices they connect instead of by
page: <b>Named by device</b> in Layers... (or Project properties, Wire layers): click it to
switch between Yes and No. Set it to <b>No</b> and the layer's cables are numbered by page again,
as any other wire (Undo takes it back). The <b>ETHERNET</b> layer that <b>Add wire
layers...</b> (Format menu) or <b>Add preset...</b> (Project properties, Wire layers) adds
has it on; a layer a project had already keeps what it had. On such a layer:</p>
<ul>
<li>A cable from a device to a <b>switch</b> takes the device's tag: the cable from VFD201 to
the switch is <b>VFD201</b>, at both ends; a PLC's is the PLC's tag, <b>PLC1401</b>. A
switch is a device whose block name, block description or DESC attribute has the word
<b>switch</b> with Ethernet, network, managed, port, PoE or LAN (such as 16-Port Ethernet Switch);
a limit or selector switch is not one. A project with no such device takes a device
with three or more cables on such layers for its switch.</li>
<li>A cable between two devices that aren't switches (drives in a daisy chain or a ring)
takes both tags, from and to: <b>VFD201 / VFD202</b>. Each end shows its own device first:
<b>VFD201 / VFD202</b> at VFD201's end, <b>VFD202 / VFD201</b> at VFD202's, however short
the cable. The wire list and the reports list it as <b>VFD201 / VFD202</b>.</li>
<li>Two cables that would take the same name (a drive with two cables to the switch) take
<b>-1</b> and <b>-2</b> after it: VFD201-1, VFD201-2.</li>
<li>Rename a device and its cables follow. A number typed on a cable (locked) stays. A
cable on no device is numbered by page, as any other wire.</li>
<li>A cable on any port or contact of a device takes that device's tag. A cable that goes
on to another sheet through source and destination arrows is one cable, named by the devices
at its two ends.</li>
</ul>
<p>One cable can differ from its layer. Select it and, in <b>Properties</b> (Ctrl+1):</p>
<ul>
<li><b>Named by device</b>: <b>As its layer</b>, <b>Yes</b> (named by its devices on any
layer) or <b>No</b> (numbered by page on a layer named by device). It is set on every wire
of the cable.</li>
<li><b>Label at</b> (one field for each end of the selected wire on a device, named by the
device's tag, for example <b>Label at VFD201</b>): the text shown at that end instead of the automatic one, such as <b>PLC1401
ENET2</b>. The other end keeps its automatic label, and the wire list and reports keep the
cable's name. Clear the field to go back to the automatic label.</li>
</ul>

<h2 id="wire-list-and-terminal-strip-list">Wire list and terminal strip list</h2>
<p><b>Wire list...</b> (Reports menu, Output tab: Reports) lists every numbered wire in number
order: its size and color (its layer's, or its own), what it lands on, each with where
(<b>CR1:A1 (6-B3), TB1-4 (6-C1)</b>: terminals by strip and number, anything else by tag and
pin), and the sheets it is on. Off-sheet connectors and source and destination arrows carry a
wire on, so they are not landings. <b>Terminal strip list...</b> lists every terminal, strip
by strip in number order, with the wire numbers on its left and right pins (each wire's own:
a terminal on a junction shows the run's number on one pin and the branch's, 10004-1, on the
other) and where it is. A terminal block of several poles (a 3-phase terminal with PE) is a
row per pole, its number with the pole's pins: <b>1 (L1-T1)</b>, <b>2 (L2-T2)</b>...</p>
<h3 id="terminal-blocks-of-several-poles">Terminal blocks of several poles</h3>
<p><b>A terminal block of several poles</b> (one schematic symbol, "Terminal 3 phase w PE",
for terminals that are separate pieces on the panel): each pole has a terminal number of its
own, in the block's own pin order, counting on from its Terminal number (1, 2, 3, 4 when it has
none; 7, 8, 9, 10 from 7). To number them otherwise, select the block and type them in the
Properties panel's <b>Terminal numbers</b>, one for each pole: <b>5, 6, 7, 8</b>. A terminal
footprint linked to the block (or carrying its tag) with the same Terminal number is that
pole's footprint: the wiring list (TB201-2: its pins and wires, and where its footprint is)
and the terminal wire labels go by it, the footprint's left pin being the pole's left pin.
Four separate terminal symbols in a row are numbered and matched each on its own, as
before.
<b>Terminal count...</b> (the same places; on the ribbon, the Terminals button's menu) says
how many terminals and jumpers the tapped wires need: every wire number tapped off (6001 with
6001-1, 6001-2... and a tap off a tap, 6001-1a), its taps, the holes of its terminals, its wires
(<b>Wires on it</b>: the number and one for each tap) and the terminals they fill, a wire in
each hole, bridged by one jumper fewer than terminals (6001 tapped three times: 4 wires, in
2-hole terminals 2 terminals and 1 jumper; 30 drops and the source: 16), with the sheets they
are on and the totals at the bottom. A tapped wire with strips' terminals placed on its
junctions counts the source and a drop at each of them instead, in the holes of their block
(else of the project's Terminal symbol, 2 when it doesn't say). Up to 0.31 it counted a
terminal a wire. It counts taps numbered -1, -2..., a, b... or -a, -b... (or with numbers of
their own: Project properties, Schematic, <b>Wires tapped off a wire are numbered</b>); taps
that keep the wire's number aren't told apart, and it says so. All three are worked out from the drawing each time they open; <b>Save as CSV or Excel...</b>
writes them for a label printer (CSV) or as an Excel workbook (pick "Excel workbook" as the
file's type: its header bold and kept in sight, columns wide enough, counts as numbers).</p>
<p><b>Window width:</b> a report window (these, the bill of materials, panel materials,
devices without a footprint and cables between locations) opens wide enough to show all its
columns, or as many as the screen's width allows; drag its edge to change it.</p>
<h3 id="report-sheets">Report sheets</h3>
<p><b>Report sheet...</b> (Reports menu; Output tab: Reports, Update report sheets on its menu) draws a report on sheets of the project, so it prints
and goes into the PDF with the drawings: pick the bill of materials, wire list, terminal strip
list, terminal plan, device wiring list, pull list, panel materials, devices without a footprint, torque
specifications or the table of contents (below), and it comes in as a table (lines and texts on layer
REPORT) on report sheets just after the sheet shown, as many as it takes ("Bill of Materials (1
of 3)"), in the room the border and title block leave; a cell too long for its column ends in
"…". Where that room is too narrow for its columns (a wide title block strip, say), the table
is drawn smaller to fit. The bill of materials and the table of contents keep themselves up to date: an edit that
changes what they list (a part added, erased, retagged or given a catalog number, a sheet
added, moved or renumbered) draws them again in that same step, and one Undo puts both back;
moving a part or drawing wires leaves them as they are. Drawn again, they take away only the
table they drew: what you draw or paste on their pages stays, even copies of the table's own
lines and texts. When one of them needs fewer pages, a page it no longer needs is taken
away, but one you drew on stays as a sheet of its own, with only the table taken off it. A
report's pages are all laid out alike (paper size, scale, zones, turn):
change one page of the bill of materials or the table of contents and its other pages take
the change in that same step. The other reports' pages take their first page's layout when
they are drawn again.
The other reports aren't kept up to
date as you draw (that would slow every change on a big project): <b>Update report
sheets</b> (Reports menu) draws every report sheet again from the drawing as it is, and picking a
report that has sheets already draws it again there. One Undo each. Report sheets are titled in title case
(Bill of Materials, Table of Contents, Devices without a Footprint); report sheets made before
0.32.3 take their new titles the next time they are drawn (<b>Update report sheets</b> does it
for all of them).</p>
<p><b>Where the table goes</b>: centered in that room, at least 1" in from the left side of
the drawing area, clear of a binding edge.</p>
<p><b>Its size</b>: a table that fits on one page is drawn bigger to fill it (its text up to
0.16" high, its rows taller as the room allows); a table of several pages keeps the usual
size (0.1" text). Where there is no room for the margins, the table uses all of the room, as
before.</p>
<p><b>Older report sheets</b>: those drawn before 0.37.10 take the new layout the next time
they are drawn; <b>Update report sheets</b> does it for all of them.</p>
<h3 id="table-of-contents">Table of contents</h3>
<p><b>Table of contents</b> (Reports menu or the Output tab: Report sheet..., then Table of
Contents) lists every sheet in the
Sheets panel's order: its page, title and revision, as its title block shows them, the
contents page itself too. It comes in at the front of the set (move it to second in the
Sheets panel if a cover sheet goes first) and its pages are numbered in lowercase Roman
numerals, i, ii..., counted apart from the others, so no schematic page, wire number or tag
renumbers; with other kinds numbered i, ii, iii... too, they and the contents pages are one Roman
sequence (contents i, panel pages ii, iii...). It keeps itself up to date: a sheet added,
removed, moved, renamed or renumbered, or a revision changed, and it is drawn again in that
same step, taking as many pages as it needs. Only its table (layer REPORT) is redrawn:
anything else you draw on its page stays.</p>
<p><b>A long table of contents</b> runs in columns side by side before it takes another page:
once a column fills the page's height, the rows go on in another column to its right, under a
header of its own, and a new page starts only when no more columns fit across. When it all
fits on one page, the rows are shared evenly between the columns, drawn as big as the page
allows (70 sheets on ANSI B: two columns of 35). Read it down the first column, then the
next.</p>

<h2 id="terminal-strips">Terminal strips</h2>
<p>A terminal strip is the terminals that share its tag (TB1): the <b>Terminals</b> placed on a
<b>Terminal strip</b> symbol, or given its tag. Its terminals can be on any sheets; the same
number drawn twice (on two sheets, say) is one terminal, with the wires of both places.</p>
<h3 id="the-strip-editor">Terminal strips</h3>
<p><b>Terminal strips...</b> (Panel tab: Terminals; Terminals menu) opens the strip editor, on the
strip of the terminal or strip selected (else the first). The strips are listed on the left,
with how many terminals each has; on the right the one picked, terminal by terminal in its
order:</p>
<ul>
<li><b>Terminal</b>: its number (? while it has none). Double-click it to type another; a
number already on the strip is refused. Terminals without a number (a UDT's placed on no
strip yet) stay after the numbered ones: the order is kept by number, so one numbered moves up
to them, and one can't be moved down among them.</li>
<li><b>Internal wire</b> and <b>Internal to</b>, <b>External wire</b> and <b>External to</b>:
the wire numbers on each side and the devices' pins they go to (<b>CR1:A1</b>; another terminal
as <b>TB2-4</b>), worked out from the schematic each time, across sheets through off-sheet
connectors and source and destination arrows. A side is a pin of the terminal. The internal
side is the one wired inside the strip's location (its sheet's location, or the strip's own:
Sheet properties, a device's Location), the external side the one going to another location
(the field, a junction box), shown with that location: <b>LT1:1 (FIELD)</b>. With no
locations, the left pin (as the terminal is drawn) is internal and the right pin external.</li>
<li><b>Jumper</b>: the jumper it is on (J1, J2...).</li>
<li><b>Where</b>: the sheet and zone it is
drawn at, or <b>spare</b>.</li>
</ul>
<p>Pick one or more terminals (click, Shift+click, Ctrl+click), then:</p>
<ul>
<li><b>Move up</b> and <b>Move down</b>: the terminals picked one place along the strip. The
order is the strip's own: a strip in number order needs nothing kept, one put in another order
keeps it (a terminal placed later goes in after the one numbered just below it).</li>
<li><b>Renumber</b>: every terminal of the strip, spares too, numbered in the order shown from
the number beside it (1 to start). Terminals without a number get one too.</li>
<li><b>Add spare</b>: a spare terminal after the one picked (at the end with none picked),
numbered one more than the highest number on the strip: a terminal on the strip with nothing
drawn for it. <b>Remove spare</b> takes the spares picked off the strip; a drawn terminal is
erased on the drawing. A terminal placed later that takes a spare's number (it takes the lowest
free one) is that terminal from then on.</li>
<li><b>Add jumper</b>: one jumper bridging the terminals picked (two or more; those already on a
jumper with them join it). <b>Remove jumper</b> takes the terminals picked off their jumper (a
jumper left with one terminal is gone). Jumpers are listed in the editor and on the terminal
plan, not drawn on the schematic. Terminals of one strip sitting on junctions of one wire
are always jumpered: that jumper comes from the drawing, so Remove jumper leaves them on it
(its button stays grayed for them; picked with others, the window says which, under the list)
while they sit there: take a terminal off the wire to part them.</li>
</ul>
<p><b>OK</b> puts the new numbers on the terminals on the drawing (every place each is drawn) and
keeps each strip's order, spares and jumpers with the project, all the strips changed in one
step (Edit, Undo takes it back). <b>Cancel</b> keeps nothing.</p>
<h3 id="terminal-plan">Terminal plan</h3>
<p><b>Terminal plan...</b> (Terminals menu; Output tab, on the Terminals button's menu) lists every
strip, terminal by terminal in its order: its number, the wire and what it goes to on its
internal side and on its external side, its jumper (<b>J1: 1, 2, 3</b>: the terminals it
bridges), where it is drawn, spares included, and for a jumpered terminal its <b>Holes</b>:
the wire in each (<b>1: 6001 → LT0:1 (source), 2: 6001-1 → LT1:1, 3: spare</b>). A terminal
block of several poles (a 3-phase terminal with PE) is a terminal per pole, as in the terminal
strip list: its number with the pole's pins (<b>2 (3-4)</b>), the pole's left pin its
internal side and its right pin its external side. In <b>Terminal strips...</b> each pole is a
row of its own too; renumbering them puts the new numbers in the block's <b>Terminal
numbers</b>. <b>Save as CSV or Excel...</b> writes it, and
<b>Report sheet...</b> draws it on sheets of the project (Terminal plan).</p>
<h3 id="jumpered-terminals">Jumpered terminals</h3>
<p><b>Jumpered terminals and their holes</b> (0.32). Terminals of a strip bridged by one jumper
(on junctions of one wire, or jumpered in Terminal strips...) are one point: its wires go in
their holes, as many a terminal as its block has (<b>Holes per terminal</b> in the symbol's
<b>Block properties...</b> in the Library: 2 to 8; 2 on most terminals, a wire on each side;
3 or 4 on multi-hole blocks).
The source (the wire the terminals sit on) goes in the first hole of the first terminal, once:
between the terminals the jumper carries it, so it takes no other hole. Then each terminal's
other wires (on a junction, its drop) go in the holes of the terminal they are drawn on, so the
plan agrees with the schematic and the wire numbers (2011-19 in a hole of TB902-19); a terminal
drawn with more wires than holes sends the rest to the group's free holes, in the strip's order.
That is Project properties, Schematic, <b>Wires on jumpered terminals go</b>: <b>On the terminal each is
drawn on</b> for new projects; a project from before 0.35.7 keeps <b>In order, filling each
terminal before the next</b>, where the wires fill the holes in order, terminal by terminal in
the strip's order (as wires already run in the field are). One terminal number may be drawn on several junctions of its wire, up to its
holes: each place is a wire in its holes, not a duplicate terminal. More wires than the group's
holes is said on the command line and the terminal holding the extra wire is marked red
(<b>Jumpered terminals TB5 (1, 2) have 4 hole(s) for 5 wires</b>); renumber a drop onto
another terminal, or add one. The terminal plan, the device wiring list (its Pin column,
<b>1 (hole 2)</b>, or <b>1 (jumper)</b> where the jumper carries the run) and the terminal wire
labels on the panel (a footprint's terminals are its holes, in the block's order, each labeled
with its wire) show the holes. A terminal on no jumper is as before: a wire on each side.</p>
<p>Not yet: multi-level terminals (each level is a terminal of its own number for now) and
jumpers drawn on the schematic. A strip on a panel sheet is its terminals' footprints on the
rail, one Terminal block footprint for each terminal (Panel wiring, below).</p>

<h2 id="panel-wiring">Panel wiring</h2>
<p>What the panel builder needs to land every wire, worked out from the schematic each time
(never kept, so it is never out of date): the <b>device wiring list</b>, and the <b>terminal
wire labels</b> on the footprints of a panel sheet.</p>
<h3 id="device-wiring-list">Device wiring list</h3>
<p><b>Device wiring list...</b> (Reports menu; Panel tab: Reports; Output tab, on the Wire list
button's menu) lists every device and every terminal, pin by pin. A device is its own symbol
and the symbols that belong to it (a contactor's coil, its power contacts and auxiliary
contacts; a PLC card's points), its pins in that order; a terminal (<b>TB1-4</b>) is one unit
however many places it is drawn. Each row is a pin and a wire on it (two wires landed on one
pin: two rows; a pin with none: one row, its wire columns empty):</p>
<ul>
<li><b>Device</b>, <b>Pin</b>: the tag (or the terminal, TB1-4) and the pin's name; on a
jumpered terminal, the hole its wire is in (<b>2 (hole 1)</b>), or <b>jumper</b> where the
jumper carries the run between terminals.</li>
<li><b>Wire</b>, <b>Size</b>, <b>Color</b>, <b>Layer</b>: the wire's number, its size (its own,
Wire size, else its layer's), its layer's insulation color, and its layer.</li>
<li><b>Goes to</b>: the other pins the wire lands on (<b>CR101:A1</b>; a terminal as
<b>TB1-4</b>), through off-sheet connectors and source and destination arrows to other
sheets, each with its location when it isn't the device's (<b>LT1:1 (FIELD)</b>: a device's
own Location, else its sheet's).</li>
<li><b>Location</b>, <b>Where</b>: the device's location, and the sheet and zone of the
symbol the pin is on.</li>
<li><b>Footprint</b>: where the pin is on the device's footprint on a panel sheet (its sheet
and zone), or why it isn't: <b>no footprint</b>; <b>no terminal positions</b> (its footprint
block has no pins: nothing is guessed); or <b>no terminal A1 on</b> the footprint (it has
pins, but none of that name).</li>
</ul>
<p><b>Save as CSV or Excel...</b> writes it, and <b>Report sheet...</b> draws it on sheets of the
project (Device wiring list). The command line names the footprints with no terminal
positions.</p>
<h3 id="terminal-positions">Terminal positions</h3>
<p><b>Terminal positions.</b> A footprint's terminals are its block's pins, named as the
device's pins: Edit block on the footprint, then <b>Add pin</b> (or Pins...) on the Block tab,
a pin on each screw, named A1, A2, L1, T1, 13, 14... as the schematic symbols name them; Save
block. One footprint stands for the whole device: a contactor footprint's A1 and A2 are its
coil's, its L1-T3 its power contacts', its 13 and 14 its first NO contact's (the contacts' pin
numbers: Contacts and cross-references). Of the program's own footprints, these come with
them: the terminal blocks (1 on the top screw, 2 on the bottom one), the 1- and 3-pole breakers
and fuse holders, the motor protector, the rotary disconnect; the contactors (L1-L3 over
T1-T3, A1 and A2 on the left, the auxiliary contacts NO 13-14 and NC 21-22 on the right); the
overload relay (L1-L3, T1-T3, and 95-96 NC, 97-98 NO on the right); and the relays, each pole
a changeover contact with its common, NC and NO screws, the coil's A1 and A2 at the bottom:
the 8-pin ice cube relay has 2 poles, the 14-pin one 4, the slim interface relay 1, and pole
n's common is both <b>n1</b> and <b>n3</b>, its NC screw <b>n2</b> and its NO screw <b>n4</b>
(pole 1: 11/13, 12, 14; pole 2: 21/23, 22, 24...), so a relay's NO contact 13-14 lands on pole
1's common and NO screws and its NC 21-22 on pole 2's common and NC screws; the timer relay's 2
poles are numbered for timed contacts (n5/n7 the common, n6 NC, n8 NO: 15/17, 16, 18 and 25/27,
26, 28); the M12 connectors (each contact a pin, 1 to 5 or 1 to 4, where it is on the face). The power
supplies, the PLC and the others have none yet. A terminal's footprint is a
Terminal block footprint for that terminal: when you place one, type the terminal as
<b>TB1-4</b> when asked which device it is (its strip's tag, a dash and its number), or
double-click it and type its <b>Terminal number</b> (the Properties panel has it too). A footprint is a terminal's when its block's name or category says
Terminal, its tag prefix is <b>TB</b> (Block properties), or it has a <b>TERM</b> attribute: a
footprint named TB_Medium with the prefix TB is one.</p>
<p><b>Terminal number on the label:</b> a terminal block footprint placed shows its tag alone
(<b>TB1</b>). Its number is kept, for panel wiring and the reports, but isn't written on it.
To show <b>TB1-4</b>, tick <b>Terminal number on the tag line</b> in its window (Shown on it),
or <b>Terminal number</b> in the Properties panel, for one or many at once. In a strip group the
numbers show alone, as before. Footprints placed before 0.37 keep showing TB1-4 until you
untick it.</p>
<h3 id="number-terminal-footprints">Number terminal footprints</h3>
<p><b>Number terminal footprints</b> (TERMNUM, NTF; Panel tab: Terminals; Terminals menu) numbers a
strip's terminal block footprints in one go, in order along their DIN rail: select the
footprints (a window across the rail; anything else selected is left alone), then the
command. They must be one strip's: each tagged TB901, say, or linked to the Terminal strip
TB901; with no tag on any, it asks for the strip's tag. Some numbered already: it asks
<b>Renumber</b> them in the new order, or <b>Skip</b> them, their numbers kept (Enter: Skip).
Then the first number: Enter for the lowest no other footprint of the strip has, or type one.
They are numbered left to right on a rail that runs across, top to bottom on one that runs
up and down (whichever end the rail was drawn from, however each footprint is turned: by
where it clips onto the rail), the top rail first when there are several, and footprints on
no rail after them by position (left to right, or top to bottom when they spread taller
than wide). A number another footprint of the strip has is passed over, so no two have one
number. Each becomes that terminal of the strip, TB901-1, TB901-2..., as if typed when placed:
linked to the strip's Terminal strip symbol when there is one, and to the schematic terminal
of its number when that is drawn (its wires then label it: Terminal wire labels). One Undo
step. The command line says how many were numbered, how many a schematic terminal stands
behind and which numbers have none yet (place those terminals on the schematic and they link
by their number), and any two footprints on top of each other (numbered one after the
other: erase one).</p>
<p><b>End plates and end stops aren't terminals:</b> the <b>Terminal end plate</b>, the <b>End
stop</b> and a footprint of your own whose name or description says end plate, end stop, end
barrier, end anchor, end bracket, end clamp, end cover or end section take no terminal number
and no place on the strip, its terminal plan or Number terminal footprints. Placed, one is asked
for no terminal and no device, and Check project doesn't count it as a device. Give such a block a
Terminal number attribute (TERM) of its own and it is a terminal again. A project saved before
0.39.4 loses its end pieces' strip tags and numbers when it is opened, in one step Undo takes back.</p>
<p><b>A terminal footprint without pins:</b> when a footprint whose block has no pins becomes a
strip's terminal (its Terminal number typed, placed as TB1-4, or Number terminal footprints),
the command line says so once per block (not for every footprint, until you restart): its
terminal wire labels and its Device wiring list Footprint column can't show where the wires
land. To fix it, select one of them, <b>Edit block...</b>, <b>Add pin</b> at each screw named
<b>1</b> and <b>2</b> (the schematic Terminal's pins: 1 on the left, 2 on the right as drawn),
and <b>Save block</b> (Yes to update its copies).</p>
<p><b>A strip's tag once over its terminals:</b> terminals of one strip placed side by side in a
row (butted, or with an end plate between; turned alike, their middles on one line) show the
strip's tag once, centered over the row just past its top edge, and each terminal only its
number (1, 2, 3, 4), like a printed marker strip. Any number of terminals makes a group; one
on its own, another strip's, one past the gap (an end stop between) or in another row shows
TB1-4 as before. The tag and the numbers take the tag line's size and angle (the copy's,
else its block's: Block properties, Label lines). It follows every change: move a terminal
out of the row and it shows TB1-4 again, and the rest regroup; a terminal whose tag line you
turned off (Footprint label) stays off and doesn't split the row. It prints and goes into PDF
and DXF exports (the strip's tag as a text, each terminal's TAG attribute still its strip's
tag). Panel settings, <b>Terminal strips: tag once over each group, numbers on each</b>
turns it off for the project (each terminal shows TB1-4); it is on in new projects and off
in projects made before 0.31.1, which open as they were drawn.</p>
<h3 id="terminal-wire-labels">Terminal wire labels</h3>
<p><b>Terminal wire labels</b> (Panel tab: Terminals) turns the labels on or off for the panel
sheet shown (each panel sheet has its own; one step to Undo, kept with the project): each
terminal of each footprint is labeled with its wire number and where the wire goes, <b>6001 →
CR101:A1</b> (another location shown with it, <b>6001 → LT1:1 (FIELD)</b>; a wire landing
nowhere else shows its number alone; one landing on more than three pins, a common or a
neutral, names the first two and how many more, <b>6010 → CR201:A2, CR202:A2 +4</b>, the
wiring list naming them all), a line for each wire on it. The footprint of a jumpered
terminal (above: Jumpered terminals and their holes) is labeled hole by hole instead: its
terminals in the block's order are its holes, each with the wire in it. A label starts just off its
pin and runs out of the footprint on the side the pin is on, read across or upward however
the footprint is turned or flipped. They are <b>0.05"</b> tall on paper to start: Panel
settings, <b>Terminal wire label height</b>, sets it for the project (on a 1:8 panel sheet they
are drawn eight times larger and print the size set), in the Footprint label color when the
project gives one. They follow every change to the schematic, wire numbers, tags and
locations (and Undo), print, and go into PDF and DXF exports (DXF: layer PANEL). Turning them
on says on the command line how many terminals got a label and which footprints have no
terminal positions.</p>

<h2 id="cables-between-panels">Cables between panels</h2>
<p><b>Cables between locations...</b> (Reports menu, Output tab: Reports) lists what has to be
pulled between panels and boxes, and where every wire lands on both sides: the pull list.</p>
<ul>
<li>Give each sheet its <b>location</b> in Sheet properties: MCP, JB-1, FIELD (any name). A
device that isn't where its sheet is (a pushbutton in the field drawn on the panel's sheet)
gets its own: double-click it, <b>Location</b>. Its own wins; leave it empty for its sheet's.</li>
<li><b>Upper or lower case</b> doesn't matter: FIELD, Field and field are one location, and so
are MCP and mcp, shown as first spelled in the project; spaces around a name don't count
either. The same goes for a cable jacket's locations and for which side of a terminal goes
to another location (Terminal strips).</li>
<li>A wire number that lands on devices in two or more locations is a conductor to pull.
Wires joined by off-sheet connectors are one wire (one number), so a wire that goes from the
MCP's sheet to the junction box's sheet is listed once. A terminal's two sides are two wires:
the field wire lands on one side, the panel wiring on the other.</li>
<li>A conductor that goes through <b>Fan in/out</b> markers is listed with their cable's name
(W2101) as its cable, whatever is typed for its run; the others take the run's cable.</li>
<li><b>Cable marks</b>: a conductor whose wire a <b>Cable mark</b> crosses is listed with that
mark's cable (W1401) and its type (4C 12AWG), whatever is typed for its run.</li>
<li>The conductors are grouped by the locations they run between (<b>MCP &#8596; JB-1</b>), in
wire number order. For each location: the terminal it lands on (<b>TB1-12</b>: the strip's tag
and the terminal's number); where it lands on no terminal there, the devices' pins
(<b>CR1:A1</b>). A terminal not on a strip yet shows TB? (X? in an IEC project).</li>
<li>For each run you can type the <b>cable</b> (W101) and its <b>type</b> (12C #14 TC, or loose
#14 THHN in 1" conduit), and choose how its conductors are marked: <b>Numbered</b> (black,
with the wire number on them: shown as BLK, #6001) or <b>Color coded</b>. Type any conductor's
color or marking in its line (RED, WHT/BLK...); clear it to go back to the default. OK keeps
it with the project in one step (Edit, Undo takes it back); Cancel keeps nothing.</li>
<li><b>Save as CSV or Excel...</b>: a line per conductor (from, to, cable, type, wire, color or
marking, where it lands on each side) for a spreadsheet.</li>
<li><b>Save as PDF...</b>: a page per
run, with empty <b>Pulled</b> and <b>Landed</b> columns to tick off on the job.</li>
<li>Lengths are not part of it: they are worked out on the job. A wire landing in one
location and on a sheet or device with no location isn't listed; the window says how many
there are.</li>
</ul>

<h2 id="drawing">Drawing</h2>
<p>Start a command from the ribbon, the <b>Draw</b> and <b>Modify</b> menus, or by typing its
name or alias on the command line and pressing <b>Enter</b> or <b>Space</b>. Enter on an
empty command line repeats the last command. <b>Esc</b> cancels.</p>
<table border="1" cellpadding="3" cellspacing="0">
<tr><th>Menu command</th><th>Typed</th><th>What it does</th></tr>
<tr><td>Line</td><td>LINE, L</td><td>Lines point to point. Close (C) and Undo (U)
options.</td></tr>
<tr><td>Polyline</td><td>PLINE, PL</td><td>One connected object through all its points.</td></tr>
<tr><td>Rectangle</td><td>RECTANG, REC</td><td>Two corners (or the first corner, then
width,height, toward the mouse; D: length and width, then the side).</td></tr>
<tr><td>Circle: Center, radius</td><td>CIRCLE, C</td><td>Center, then radius (a point or a
number); D switches to a diameter. At the first prompt, 3P, 2P or TTR switch to those ways.</td></tr>
<tr><td>Circle: Center, diameter</td><td></td><td>Center, then diameter.</td></tr>
<tr><td>Circle: 2-Point</td><td>C, then 2P</td><td>The two ends of a diameter.</td></tr>
<tr><td>Circle: 3-Point</td><td>C, then 3P</td><td>Three points on the circle.</td></tr>
<tr><td>Circle: Tan, tan, radius</td><td>C, then TTR</td><td>Pick two lines, polylines, circles or
arcs near where the circle should touch them, then type its radius (Enter: the last one): of
the circles that fit, you get the one touching nearest your picks.</td></tr>
<tr><td>Arc (3 points)</td><td>ARC, A</td><td>Start, a point on the arc, end.</td></tr>
<tr><td>Text</td><td>TEXT, T, DT</td><td>Click where the text goes, then type each line and
press Enter; Enter on an empty line ends. One click only: unlike AutoCAD's TEXT, a second click
doesn't set the height. Before the click, type <b>H</b> for the height (inches on paper: 1/8
to start), <b>R</b> for the rotation (degrees), or <b>J</b> (Justify) for where the point sits
on the text, as in AutoCAD: TL, TC, TR (top), ML, MC, MR (middle), BL, BC, BR (bottom), or L,
C, R (on the baseline). All three are kept for the next texts.
<b>Double-click a text</b> to change its wording where it is: an edit box opens over it,
Enter keeps what you typed (one Undo), Esc leaves it as it was, and clicking elsewhere keeps it
too. Just above the box, <b>Left</b>, <b>Center</b> and <b>Right</b> justify it (kept with
what you typed, the same Undo; a multi-line note keeps its top, middle or bottom), and
<b>More...</b> keeps what you typed and opens its window. Right-click it and pick <b>Text
properties...</b> (or More...) for its wording, height, angle and
justification (a new justification moves the text around its insertion point; tick "Keep the
text where it is", unticked to start, to move only the insertion point instead, which is where
it snaps and turns around). Bold and italic are ticked in the Properties panel (Ctrl+1); the
edit box shows the text that way.</td></tr>
<tr><td>Multiline text</td><td>MTEXT, MT, NOTE</td><td>One text of several lines (a note): click a
corner of its box, then the opposite corner (its lines wrap at the box's width), or press
Enter after the first corner for no wrapping; type the text in the box that opens (Enter starts
a new line) and click OK. Before the first click, <b>H</b> sets its height (paper inches). It
is one object: it moves and copies whole. Selected, it has three grips: where it is placed
(drag to move it), and the <b>left</b> and <b>right sides</b> of its box, halfway down: drag a
side to make the box wider or narrower, and its lines wrap again to the new width while the
other side stays where it was (a note that didn't wrap takes the width you give it; a side
stops one text height from the other). <b>Double-click</b> it to change its text where it
is (Enter starts a new line there, <b>Ctrl+Enter</b> keeps it, Esc drops it); right-click
<b>Text properties...</b> changes its text, height, wrap width and the point it hangs from (top
left ... bottom right); the Properties panel makes it bold or italic. Some of its words alone:
choose them in that edit box and press <b>Ctrl+B</b> or <b>Ctrl+I</b>, or click <b>B</b> or
<b>I</b> over the box (again to take it off; with none chosen, what you type next); they keep
their style when the text around them changes. A DXF's or DWG's MTEXT comes in as one (bold or
italic when its text style's font is, and words AutoCAD's font codes make bold or italic stay
so), and DXF export writes it as MTEXT, its bold and italic words in those codes.</td></tr>
<tr><td>Move</td><td>MOVE, M</td><td>Select, base point, second point. A wire end it leaves
less than 0.01" from a pin or another wire is put on it (never onto a pin or wire the same
wire already reaches: a wire shorter than that keeps its length). A move that would leave a wire running
through a pin it didn't touch (joining it to that pin) is refused, and the command line says
which pin: move it less far, or to one side of the pin. An end put on a pin still lands
there. A schematic symbol moved (or dragged) onto another wire comes off the wire it was on:
that wire is joined back up where the symbol was (as Delete component joins it: never through
another symbol's pin), and the wire it lands on is cut under it, as
when it was inserted there; the command line says so. Moved to empty space, its wires follow
it as before. When it ends, nothing is left selected.</td></tr>
<tr><td>Copy objects</td><td>COPY, CO, CP</td><td>Select, base point, then as many copies as
you place (Enter ends). When it ends, nothing is left selected. A copied wire end less than 0.01" from a pin or another wire is put on
it. A copy that would leave a wire running through a pin (joining it to that pin, as the Wire
command never draws one) isn't placed, and the command line says which pin: place it
elsewhere. Nor is one that would lay a wire on top of another wire, along it for part of its
length (two wires drawn as one: <code>Copied there, wire 601 would lie on top of wire 604 for
part of its length</code>); Paste and a Ctrl+drag copy refuse it the same way.</td></tr>
<tr><td>Rotate</td><td>ROTATE, RO</td><td>Select, base point, angle (a point or degrees). When it ends, nothing is
left selected.</td></tr>
<tr><td>Scale</td><td>SCALE, SC</td><td>Select, base point, factor. Or <b>Reference</b> (R): pick
two points of a length as drawn (or type it), then type the length it should be: this brings a
manufacturer's drawing to its real size. Lengths can be typed in millimeters:
<code>45mm</code>. On a panel sheet, footprints are left out (they're real size). When it ends,
nothing is left selected.</td></tr>
<tr><td>Mirror</td><td>MIRROR, MI</td><td>Select, two points of the mirror line, keep or erase
the originals (the mirrored objects show while it asks). Text stays readable. When it ends,
nothing is left selected.</td></tr>
<tr><td>Stretch</td><td>STRETCH, S</td><td>Drag a crossing window over the ends to move (the
three ends of a bus, say), then a base point and where it goes. Wire ends in the window move
and their wires stay square (a corner slides along, or a jog is added); a line's ends and a
polyline's corners in it move; an object wholly in it, and a text or circle whose
insertion point or center is in it, moves whole; a symbol moves only when the window takes all
of it (wires on its pins follow), so a window over wire ends beside a contact leaves it. A wire
end it leaves less than 0.01" from a pin or another wire is put on it. One step. Nothing is
left selected.</td></tr>
<tr><td>Array</td><td>ARRAY, AR</td><td>Copies of the selected objects in rows and columns
(R, to start: how many rows, how many columns, the distance between rows (up; negative: down)
and between columns (across; negative: left)) or round a center (P: the center, how many in
all, the angle they fill: Enter for 360; each copy turned with it). Copied devices get tags of
their own, as with Copy; one Undo takes the whole array back. The copies stay an array, kept
with the sheet: Edit array changes it later. When it ends, nothing is left selected.</td></tr>
<tr><td>Edit array</td><td>ARRAYEDIT, AE</td><td>Select any object of an array made with Array
(Modify menu, Home tab), then type its numbers again, each offered as it is (Enter keeps it):
rows, columns and the distances between them, or how many round its center and the angle they
fill. Copies still the array's move to their new places and keep their tags, new ones get tags
of their own, those past the new count are erased (a wire drawn to one stays where it is,
unconnected). A copy you moved, turned or changed on its own has left the array and stays as
it is. <b>U</b> (Unlink) at the first question ends the array: its copies stay, objects of their
own. One Undo each.</td></tr>
<tr><td>Offset</td><td>OFFSET, O</td><td>A copy of a line, polyline or rectangle, circle or
arc, a set distance away: smaller or bigger, on the side you click. Type the distance (Enter:
the last one), pick the object, click the side; it goes on with the same distance until
Enter. <b>T</b> (Through) instead of a distance: the copy passes through the point you click.
A shape offset inward past its middle is refused (it would turn inside out); wires aren't
offset (draw a bus). Nothing is left selected.</td></tr>
<tr><td>Number texts or attributes</td><td>NUMBER, NUM, TCOUNT</td><td>Numbers the selected texts (single-
and multi-line) in order, as AutoCAD's TCOUNT: <b>1, 2, 3</b>; <b>A, B, C</b> (Z, then AA,
AB); <b>a, b, c</b>; or <b>A1, B2, C3</b> (the letter and the number together), from the start
you give (a number, or a letter), by the step (2: 1, 3, 5), with as many digits as you ask
(01, 02), a prefix before each (S: S1, S2, S3; TB1-: TB1-1...) and a suffix after. The
<b>order</b>: top to bottom, then the next column to the right; or left to right, then the
next row down (texts lined up on their insertion points make a column or a row, however long
each is). The number <b>replaces</b> the text, or goes in front of it or after it. The
window shows what it gives and remembers your choices; one Undo puts the texts back.
<ul>
<li><b>An attribute of blocks:</b> with blocks selected (footprints or symbols) whose block has
attributes, the window's <b>Number</b> picks one of them instead of the texts (IPHOST of the
22 selected blocks), and each block that has it gets the next number in the order: blocks
side by side whose boxes' middles are within half a block's height make a row (within half its
width, a column), wherever each one's insertion point is, so drives of different sizes on one
rail are one row; a block wholly above another (their boxes not side by side at all) is never
in its row, even when other selected blocks are tall enough to reach both. Each is changed as its attributes window would change it (a footprint's
attribute linked to its device's changes on the device too); one Undo puts them back. (Before
0.35.2 the command was Number texts and numbered only texts.)</li>
<li><b>Tags of devices:</b> with devices selected (coils, pushbuttons, drives...), or footprints
(each stands for its device), <b>Number</b> offers <b>Tag of the 5 selected devices</b>: each
device is renamed in the order picked, as typing its tag in Properties renames it: the tag is
locked (Renumber sheet leaves it), and its contacts and footprints show the new tag. Footprints
selected on a panel sheet go in their order on the panel (VFD1, VFD2... left to right), however
their devices lie on the schematic; two footprints of one device count once. A footprint of no
device takes the tag itself. Nothing changes, and the command line says why, when a tag would be
blank, two would get the same tag, or one is already another device's (tags the selected
devices have now can be handed round among them). A device name or other attribute you added
(DEVNAME...) is numbered the same way: pick it in <b>Number</b> instead.</li>
</ul></td></tr>
<tr><td>Erase</td><td>ERASE, E, or Delete</td><td>Removes the selected objects.</td></tr>
<tr><td>Simplify...</td><td>SIMPLIFY, SIMP</td><td>Removes detail you don't need from the
selected objects, such as a drawing from a manufacturer's website (Modify menu, Home tab):
duplicates and overlaps, small details, or everything but the outline. See <b>Simplify</b>
under Files.</td></tr>
<tr><td>Join</td><td>JOIN, J</td><td>As AutoCAD's JOIN: the selected lines, arcs and
polylines that touch end to end become one object, in one step of Undo. Lines in a line become
one line; arcs of one circle, one arc (a circle when they go all the way round); any other
chain of lines and polylines, one polyline (closed when it comes back to where it started), on
the layer and in the color of the first of them drawn. Ends touch when they are within a
millionth of an inch, as wires' ends join. Nothing joins where three or more ends meet (a
branch), where one lies back over the other (an overlap), or an arc to a line (polylines are
straight here). The command line says what it joined (<code>Joined 4 objects into 1: 1
polyline</code>) and what it couldn't, with where: ends close but not touching (a gap of up
to 0.03" on paper, with the widest), overlaps, branches, arcs meeting lines. Wires are left
out: a wire drawn on from another wire's end already joins it, and <b>Clean up wires</b>
joins the rest; joining wires changes what is connected, which only the wire tools do. Closed
polylines, circles and the rest are left out too.</td></tr>
<tr><td>Group</td><td>GROUP, G</td><td>As AutoCAD's GROUP: the selected objects (two or
more) become one group, picked and moved as one (see <b>Groups</b> below the table).</td></tr>
<tr><td>Ungroup</td><td>UNGROUP, UG</td><td>The groups of the selected objects are taken
apart (all of each group's objects, even if only one was selected), in one step of Undo; the
objects stay where they are.</td></tr>
<tr><td>Trim</td><td>TRIM, TR</td><td>Click the part of an object to cut away: it is trimmed
back to the nearest crossing objects on either side (every object is a cutting edge, as in
AutoCAD's quick mode). An object nothing crosses is erased. As the cursor goes over an
object, only the piece a click there would cut away lights up. A wire trimmed where it only
crossed another wire stops 1/16" on paper short of it, unconnected (as Trim wire); so does
one cut at an edge a hair from a wire or pin it doesn't join, rather than end so near it that
it looks joined. A cut that
would leave a wire's two pieces less than 1/32" apart on paper (between two cutting edges a hair
apart, a symbol's arcs say) isn't made: they would look like one wire. U undoes the
last trim.</td></tr>
<tr><td>Zoom</td><td>ZOOM, Z</td><td>Extents (E), Sheet (S), In (I), Out (O).</td></tr>
<tr><td>Linear dimension</td><td>DIMLINEAR, DLI, DIM</td><td>Pick the two points to measure,
then where the dimension line goes: across or up and down, whichever way you pull it.</td></tr>
<tr><td>Aligned dimension</td><td>DIMALIGNED, DAL</td><td>The same, measured along the line
between the two points (slanted too).</td></tr>
<tr><td>Wire color label</td><td>WIRECOLOR, WCL</td><td>The selected (or clicked) wires show
their color in their gauge label, or stop (the other way from how they show it now).</td></tr>
<tr><td>Dimension units</td><td>DIMUNITS, DU</td><td>The selected (or clicked) dimensions:
D decimal, F fractional, or 1/8, 1/16, 1/32, 1/64.</td></tr>
<tr><td>Hatch</td><td>HATCH, H, BHATCH, BH, FILL</td><td>Click inside a closed shape to fill it
(SOLID, ANSI31, ANSI37, LINES pick the pattern; SP the spacing, AN the angle); Enter
ends.</td></tr>
<tr><td>Leader</td><td>LEADER, LE, LEAD, MLEADER, MLD, QLEADER, BALLOON</td><td>Pick the
arrow's point, then where the line bends, Enter; type the note, or B for a balloon (Enter takes
the next item number).</td></tr>
<tr><td>Add leader</td><td>LEADERADD, MLEADERADD, ADDLEADER, AIMLEADEREDITADD</td><td>Pick a leader (or have one
selected), then click where each new arrow points; Enter ends.</td></tr>
<tr><td>Remove leader</td><td>LEADERREMOVE, MLEADERREMOVE, REMOVELEADER, AIMLEADEREDITREMOVE</td><td>Click an
added arrow of a leader to take it off; Enter ends.</td></tr>
<tr><td>DIN rail</td><td>DINRAIL, RAIL, DR</td><td>Real-size DIN rail from its start to its end
(or type the length toward the cursor). Before the first click: <b>7.5</b> (TS35 x 7.5 mm, to
start), <b>15</b> (TS35 x 15 mm) or <b>MINI</b> (TS15).</td></tr>
<tr><td>Wire duct</td><td>DUCT, WIREWAY, WD, PANDUIT</td><td>Real-size wire duct, from a corner:
click one corner and then the other end of that edge (or type the length); the duct goes on the
side of that edge the cursor is on, F puts it on the other side. Before the first click, click a
standard size on the command line or type one, width x depth: <code>2x3</code> (inches) or
<code>50x75mm</code>.</td></tr>
<tr><td>Jumper</td><td>JUMPER, JMP</td><td>A jumper (bridge) across terminal blocks: click the
first pole's center, then the last pole's (or type how many poles, toward the cursor). Before
the first click, type <b>P</b> and the pitch (<code>P5.2mm</code>, <code>P0.25</code>; or click
5.2, 6.2, 8.2 or 10.2 mm on the command line) or <b>W</b> and its width (<code>W0.2</code>).
See <b>Jumpers</b> under Panel sheets.</td></tr>
</table>
<p>Typed <b>Undo</b> (U) and <b>Redo</b> work on the command line too.</p>

<p>On the Home tab, <b>Circle</b> has an arrow beside it listing all its ways; the button then
shows the way you used last, as in AutoCAD (as every button with an arrow: see Menus and
ribbon). The Draw menu has them under Circle.</p>

<h3 id="groups">Groups</h3>
<p>A group is objects that are picked as one. Make one with <b>Group</b> (GROUP; Modify menu,
Home tab), one step of Undo.</p>
<ul>
<li><b>Picking:</b> a click, window or lasso that takes one object of a group takes the whole
group, so it moves, copies, turns and erases as one.</li>
<li><b>One object of a group:</b> turn <b>Pick groups whole</b> off (Modify menu,
<b>Ctrl+Shift+A</b>, as in AutoCAD) to pick one alone; it is on to start.</li>
<li><b>Changing one object:</b> the objects stay as they are, each its own; its grips, the
Properties panel and Trim change it alone.</li>
<li><b>Grouped again:</b> an object grouped again leaves the group it was in.</li>
<li><b>Copies:</b> a copy of a group (Copy objects, Ctrl+drag, Paste, Mirror, Array) is a group
of its own, each copy of an Array its own; Offset makes a plain object.</li>
<li><b>Hidden or locked layers:</b> an object of a group on a layer turned off or locked is
not picked with the others.</li>
<li><b>DXF:</b> groups go out to a DXF as AutoCAD groups, and a DXF's groups come in as
groups.</li>
<li><b>Ungroup:</b> (UNGROUP, UG; Modify menu, Home tab) takes the groups of the selected objects apart (all of each
group's objects, even if only one was selected), one step of Undo; the objects stay where they
are.</li>
</ul>

<h3 id="typing-points">Typing points</h3>
<ul>
<li><code>3,4</code> - the point x=3, y=4 (inches from the sheet's lower left corner).</li>
<li><code>@1,0</code> - 1 inch right of the last point.</li>
<li><code>@2&lt;45</code> - 2 inches from the last point at 45 degrees.</li>
<li><code>#3,4</code> - the point x=3, y=4 wherever a plain x,y means something else (a box's
second corner, below).</li>
<li>A <b>Rectangle</b>'s or <b>Dashed box</b>'s second corner: <code>0.19,0.15</code> is its
<b>size</b> from the first corner, 0.19 across and 0.15 up or down, <b>the way the mouse
is</b> from the first corner (move it left and down, and the box goes left and down), as
AutoCAD's dynamic input takes it. A sign typed says which way whatever the mouse does
(<code>-2,-1</code> left and down, <code>+2,+1</code> right and up); <code>#x,y</code> is a
point. Rectangle's
<b>D</b> (Dimensions) asks the length, then the width, then a click on the side it goes
(Enter: up and right).</li>
<li><code>1.5</code> - 1.5 inches from the last point toward the cursor (direct distance;
with ORTHO on, straight across or up and down).</li>
<li>Typed and not entered yet, a <b>click</b> in the drawing enters it as Enter would: type
<code>0.5</code> and click, and the point is 0.5" from the last one toward the click (the
click only aims it). A right click enters it too. A click while a command selects objects
picks them as usual, and Shift+click is a click as ever.</li>
</ul>

<h3 id="drafting-aids">Drafting aids</h3>
<ul>
<li><b>Object snap</b> (F3, OSNAP), as AutoCAD's: near the cursor, points snap onto objects;
a yellow marker in AutoCAD's shape and the snap's name show which. The snaps:
<b>Endpoint</b> (END), <b>Midpoint</b> (MID), <b>Center</b> (CEN), <b>Geometric center</b>
(GCE: the middle of a closed polyline), <b>Node</b> (NOD: symbol pins, dimension points),
a dimension's line snapping at its ends (Endpoint, as its extension lines' outer ends) and
middle (Midpoint),
<b>Quadrant</b> (QUA), <b>Intersection</b> (INT: where two lines, arcs or edges cross, a
footprint's lines and the edges of wire duct and DIN rail included), <b>Insertion</b> (INS:
blocks and text, a dimension's text too),
<b>Perpendicular</b> (PER: square to a line, or on a circle in line with its center, from the
last point), <b>Tangent</b> (TAN: touching a circle or arc, from the last point) and
<b>Nearest</b> (NEA: the closest point on any object). And three that follow what the cursor
has hovered over, as AutoCAD's tracking (a small green cross marks what was picked up):
<b>Extension</b> (EXT: hover over a line's end, then move along the line past it: a dotted line
follows it out; and, as AutoCAD's object snap tracking, hover over a wire's end, a pin, an
intersection, a midpoint, a center or a quadrant and the points straight across and straight
up or down from it snap (to center text under a box, hover the middle of the box's edge, then
move straight down), first where
that line meets the one you are drawing: draw a wire across, hover over another wire's end
above, and the wire stops exactly under it; where such a line, or a line's extension, crosses
a line, a wire or a circle, that crossing snaps too), <b>Parallel</b> (PAR: hover over a line, then move roughly its way from the
last point: the new line runs parallel to it) and <b>Apparent intersection</b> (APP: hover
over two lines, then near where they would meet if they were longer; or a line and a circle or
arc, where the line extended would meet it; with <b>Ortho</b> on, the line straight across or
up and down from the last point counts too: hover over a circle, or a line, and the point
lands exactly where your Ortho line meets it or its extension). When several are in reach,
ends, intersections, insertion points and pins go first, then centers and quadrants, then
midpoints, then tracking, then Nearest; Perpendicular and Tangent go with centers only when
their point is close to the mouse (farther, Nearest under the mouse wins).</li>
<li><b>What you are drawing snaps too</b>: the corners and sides of a polyline or a dashed
polygon already clicked, before it is finished (to close a shape on its first corner, or line
a corner up with an earlier side).</li>
<li><b>Blocks snap too</b>: the ends, middles, centers and quadrants of a placed symbol's or
footprint's own drawing (a footprint's corners, for a dimension), as in AutoCAD. A pin, or an
ordinary object's point of the same kind, comes first, so a wire still lands on a pin.</li>
<li><b>The border and title block snap too</b>: the border's corners, the zone strips' lines
and the title block's lines and texts (ends, middles, intersections, nearest...), so a
drawing lines up with them. They still can't be selected or changed on a sheet (Edit title
block to change the title block), and hiding a layer of the title block stops its snaps.</li>
<li><b>Turning snaps on and off</b>: the arrow on the status bar's <b>OSNAP</b> button lists
every snap with a check mark; click one to turn it on or off. The list stays open, so you
can tick several in a row (Select all and Clear all too); click outside it or press Esc when
done (Object snap settings... is there too). <b>Drafting settings...</b> has the same checkboxes. Endpoint,
Midpoint, Center, Node, Quadrant, Intersection and Insertion are on to start; the choice is
kept between sessions; F3 turns them all off and on at once.</li>
<li><b>A snap for one point</b>: at a point prompt, type its short name (PER, TAN, NEA,
END...) and Enter, or <b>Shift + right-click</b> and pick it from the list: the next point
uses that snap only, ticked or not, even with F3 off. NON gives the next point no snap.</li>
<li><b>Grid display</b> (F7, GRID): dots across the drawing area.</li>
<li><b>Ortho mode</b> (F8, ORTHO): lines straight across or up and down. The crosshair stays
on that line, and object snaps are looked for around it (not around where the mouse really
is), so an end or pin on the line snaps and one off to the side doesn't pull the line to
it. A dimension's points follow Ortho too, but an object snap right at the mouse (the
corner you are measuring to) still wins over the Ortho line.</li>
<li><b>Polar tracking</b> (F10, POLAR): near one of the set angles (from the last point), the
cursor locks onto that direction: a green dashed line and a tip show the distance and angle
(<i>Polar: 2.5 &lt; 45&deg;</i>). Typing a number then goes that far along it. The angles are
every 45 degrees to start; <b>Drafting settings...</b> chooses the step (90, 45, 30, 22.5, 18,
15, 10, 5 or your own) and extra angles of your own (for example 60, 120). Ortho and Polar
tracking can't be on together: turning one on turns the other off.</li>
<li><b>Snap to grid</b> (F9, SNAP): points snap to the snap spacing (1/8 inch to start); along a
polar direction, the distance snaps to it.</li>
<li><b>Drafting settings...</b>: snap spacing, grid spacing, the polar tracking
angles and the crosshair (all kept for next time).</li>
<li><b>Metric spacings and lengths:</b> the spacings are in inches; type a metric one with its
unit, <code>5mm</code> or <code>0.5cm</code>. A 5 mm grid stays on millimeters across the sheet.
Every length field in inches, in the windows and in Properties, takes millimeters and
centimeters the same way.</li>
<li><b>Crosshair</b>: short, as in AutoCAD (each line 5% of the view to start). In Drafting
settings, <b>Crosshair size</b> makes it longer or shorter (1 to 100%), and <b>Full-screen
crosshair</b> runs its lines across the whole view.</li>
</ul>

<h2 id="panel-sheets-and-dimensions">Panel sheets and dimensions</h2>
<p>A panel layout is drawn at <b>real size</b>: a 3 inch contactor is 3 inches in the drawing,
on every sheet, forever. Each sheet has <b>one scale</b> that only sets how big it prints.</p>
<h3 id="sheet-scale">Sheet scale</h3>
<ul>
<li><b>Sheet scale...</b> (Panel tab: Real size, under More) shows the sheet at its paper size with your drawing
inside at the scale you pick, says what the scale means in plain words ("1 inch on paper = 4
inches of panel") and how much of the room the drawing takes, in green when it fits, amber
when it fits but not where it is (something would run past the border or lie over the title
block there: tick <b>Move the drawing to the middle of the free space</b>), red when it is too
big (it names a scale that fits). A drawing spread around the title block, nothing on it, fits
where it is: green, and the box isn't ticked. Pick 1:1, 1:2, 1:3, 1:4, 1:5,
1:6, 1:8, 1:9, 1:10, 1:12, 1:16 or 1:20, or an architectural one (3" = 1'-0"...), or type one
(1:7).</li>
<li><b>Fit</b> picks the biggest of those scales (the architectural ones on a sheet that has
one) at which the drawing fits inside the border and clear of the title block; past 1:20, the
next whole 1:N that fits (1:23). It picks the scale for the drawing as a whole, beside or
above the title block. When at that scale nothing would run past the border or lie over the
title block where the drawing is (a drawing at the left and top right, nothing on the title
block in the corner between them), Fit leaves it where it is; else it moves the whole drawing
beside or above the title block, centered, with a little space kept around it if there is
room for that.
It moves the drawing by whole inches (by 1/2", 1/4" or 1/8" when the room is tight), so a drawing
on the snap grid stays on it and new wires still meet the old ones; turning a sheet and opening a
DXF or DWG move it the same way.
It measures the drawing as it will be at each scale it tries: text, dimensions and tags keep
their size on paper, so they take more of the drawing at a smaller scale. On a page of the
bill of materials or the table of contents, which keep themselves up to date, Fit (and the
status bar's "doesn't fit") measures only what else you drew there: the table is drawn again
at its place on the paper at whatever scale the page gets. With nothing drawn yet, give the <b>Cabinet size</b> (width, height and,
optionally, depth, in inches): Fit then makes room for the cabinet's front and, with a depth,
its side beside it, so you can draw the outside of the cabinet as well as the backplate. The
size is kept with the sheet, and the next panel sheet offers the one you used last.</li>
<li><b>Rotate sheet clockwise</b> (Ctrl+Shift+Plus) and <b>Rotate sheet counterclockwise</b>
(Ctrl+Shift+Minus), in the Sheets menu and on the Sheets tab, turn a sheet a quarter turn, for
a tall, narrow cabinet on a tall sheet. The border, the zones and the title block turn with it,
as if you turned the paper; the drawing stays upright and keeps its place from the middle of
the paper, unless something would then run past the border or lie over the title block: then
it moves to the middle of the free room (one undoable step). Grid references follow the turned zones. Sheet properties and the Sheet scale window
set it too (<b>Rotation</b>: upright, turned clockwise, upside down, turned counterclockwise).
When a quarter turn would print the drawing (or the cabinet) bigger, the Sheet scale window
says so ("Turned tall it prints bigger: 1:4 instead of 1:5") with a <b>Turn it</b> button; Fit
never turns a sheet by itself. PDF pages print the sheet as turned.</li>
<li>Click <b>Scale 1:4</b> in the status bar for a short list: <b>Fit</b> (with the scale it
would pick), the common scales, and <b>More...</b> (the Sheet scale window). A sheet's scale
is also in Sheet properties.</li>
<li><b>The scale new sheets start at</b> is a project setting, one for each kind of sheet:
<b>New panel sheets' scale</b> (Project properties, Panel tab; Panel settings...) for panel
sheets, and <b>New sheets' scale</b> (Project properties, Schematic tab; Schematic settings...)
for schematic, report and other sheets. Both start at 1:1. A new sheet takes the one for its
kind (New sheet makes one of the kind of the sheet shown); after that its scale is its own:
Sheet scale..., the status bar or Sheet properties change it for that sheet alone. Changing the
project's setting changes no sheet already made. Changing a sheet's kind in Sheet properties
while nothing is drawn on it changes its scale to the project's for that kind (shown in the
Scale box before you press OK, so you can pick another); a sheet with a drawing on it keeps its
scale.</li>
<li>When something drawn runs past the border or lies over the title block at the sheet's
scale, the status bar says <b>doesn't fit</b> (in amber), and Export to PDF and Print ask before
printing it cut off, naming what doesn't fit (see Printing). A drawing spread around the title
block (at the left and above it, nothing on it) fits, and so does an object drawn as several
pieces that each miss it: a detail view whose frame is above the title block and whose title
is beside it. Only something touching the title block or past the border is said not to
fit.</li>
<li>The border, zones and title block are drawn around the real-size drawing, enlarged by the
scale, so the sheet prints at its paper size (PDF) with the drawing at that scale. DXF
exports hold the real-size drawing with the border enlarged around it, as AutoCAD drawings
in model space do.</li>
<li>Text, multi-line text, tags, a symbol's attributes, cross-references, wire numbers,
leaders and dimension text you make in KanzonasCAD are <b>paper-sized</b>: new text at 1/8 inch prints 1/8 inch high
whatever the scale. Changing a sheet's scale changes their heights with it (in one undoable
step), unless they are set to keep their size in the drawing (below). A symbol's attributes print at the size its block gives them (Edit block), as its tag
prints at the project's Tag height.
Text, dimensions and leaders that came with a DXF or DWG are <b>drawing-sized</b>: the
program that drew them sized them for the drawing, so they keep their size in it when the
scale changes, unless you choose otherwise for them (When the scale changes, below); so do the tags and attributes of the symbols that came with one. In Sheet scale..., untick <b>Text and dimensions keep their printed size</b>
to change no text at all (for a drawing imported before version 0.15.2, whose text isn't
marked as drawing-sized).</li>
<li><b>Attribute lines one under another</b>: on a symbol they spread apart as they grow, so
they don't print over each other. On a 1:2 sheet a motor's 0.75HP, 460VAC and 1.6FLA, drawn in
its block 0.14 inch apart, sit 0.28 inch apart in the drawing, and still 0.14 inch apart on
paper. The line nearest the symbol stays where it is; the others move away from it, at their
angle.</li>
<li><b>Lines that stay put</b>: lines spaced well apart in the block, or dragged apart on the
copy, stay where they are.</li>
<li><b>A line you drag</b>: stays exactly where you drop it, at any scale. It spreads with the
others only if its text grows after that (the sheet's scale changed from 1:1 to 1:2, say).</li>
<li><b>Text when the scale changes</b> is a project setting a sheet can override. Project
properties, <b>Text keeps its printed size when a sheet's scale changes</b> (ticked to start):
ticked, texts, tags, attributes, footprint labels and dimensions grow or shrink in the drawing
so they print the same size; unticked, they keep their size in the drawing and print bigger or
smaller with the symbols and footprints around them. A sheet can choose its own in Sheet
properties, <b>Text, when the scale changes</b> (As the project, Keeps its printed size, or
Keeps its size in the drawing).</li>
<li><b>A block's choice</b>: a symbol's or footprint's <b>Block properties...</b> has <b>Text
when the scale changes</b> (As the sheet, Keeps its printed size, Keeps its size in the
drawing). Its copies' tags, attributes and labels then do that whatever their sheet says.</li>
<li><b>An object's own choice</b>: select text, a symbol or a footprint (one or many) and set
<b>When the scale changes</b> in the Properties panel. <b>Automatic</b> does as its block
says, else as its sheet says (text that came with a DXF or DWG keeps its size in the drawing);
<b>Keeps its printed size</b> or <b>Keeps its size in the drawing</b> wins over its block and
its sheet. To make imported text follow the scale like your own, select it and choose Keeps
its printed size.</li>
<li><b>The most particular choice wins</b>: an object's own, then its block's, then its
sheet's, then the project's. A copy placed after a scale change is sized to match the copies
already there, whichever choice they follow, so the same symbol's text is the same size
before and after.</li>
<li><b>Symbol tags sized in the drawing</b>: a project with symbol copies whose tag was sized
in the drawing rather than on paper (some placed from a circuit or a user-defined type before
version 0.38.1) asks once, when opened, whether to make them match the project's Tag height.
<b>Make them match</b> sizes them (Undo takes it back); <b>Leave them</b> keeps them as they
are and isn't asked again for that project. Copies that came with a DXF or DWG, and copies
scaled on purpose, are left out.</li>
<li><b>The Sheet scale window's box</b>, <b>Text and dimensions keep their printed size</b>,
starts as the sheet's setting. Change it there and the sheet keeps that as its own choice,
shown in Sheet properties, so it stays as you left it the next time.</li>
<li><b>Wire numbers, gauge labels, terminal wire labels and cross-references</b> follow the
same setting: on a sheet whose text keeps its size in the drawing, they shrink and grow with
the drawing too, and so does new text placed there (a tag, a note, a dimension), so it matches
the text already on the sheet.</li>
<li>Footprints aren't scaled by hand on a panel sheet (Scale leaves them out and says so):
bring a manufacturer's drawing to real size with Scale, Reference before it becomes a
footprint.</li>
<li><b>{{Scale}}</b> in the title block shows the sheet's scale (the ready-made title blocks
have a SCALE cell; Edit title block adds it to one of your own).</li>
</ul>
<h3 id="align-and-distribute-objects">Align and Distribute objects</h3>
<ul>
<li><b>Align objects</b> (ALIGNOBJ, ALO; Modify menu; Panel tab: Modify; Schematic tab:
Modify, under More) lines up footprints, DIN rail, duct, symbols or anything else: select them, choose <b>Left</b>, <b>Center</b>, <b>Right</b>,
<b>Top</b>, <b>Middle</b> or <b>Bottom</b> (L, C, R, T, M, B), then click the one to line
them up with, or press Enter to line them up with the selection's own outer edge (or its
middle). Each moves only straight across (Left, Center, Right) or straight up and down (Top,
Middle, Bottom), by its outline, and wires on a moved symbol's pins follow, square; one Undo
puts them back.</li>
<li><b>Distribute objects</b> (DISTRIBUTE, DIST; Modify menu; Panel tab: Modify;
Schematic tab: Modify, under More) spreads three or more selected objects out evenly: <b>Horizontally</b> or <b>Vertically</b> (H, V). The two
outermost stay where they are and the others move straight across (or straight up and down)
so the gaps between them are equal. With Snap on, each move is rounded to the snap spacing, so
symbols' pins stay on the grid and wires still meet them (the gaps can then differ by up to
one snap step); wires on a moved symbol's pins follow. One Undo puts them back.</li>
</ul>
<h3 id="din-rail-and-wire-duct">DIN rail and Wire duct</h3>
<ul>
<li><b>DIN rail</b> and <b>Wire duct</b> (Draw menu, Panel tab) are drawn at real size from
one end to the other (a rail along its middle, a duct along one edge, from a corner): the rail's outline, lips and mounting slots; the duct's outline, its finger slots
along both edges (one every half inch) and its mounting holes along the middle (every 3
inches). <b>Wire duct drawn with a light hatch</b> (Panel settings) adds light diagonal lines
across every duct, as a mask; new ducts take it too. They always go straight across or straight up and down (a snap off that line only sets
the length), and their end grips stretch them along their own line. Stretch one
with its end grips (or double-click it and type its length), move it with its middle grip. A duct's depth isn't drawn (it's a view from the front) but is part of its
size: it goes on the materials list and the bill of materials. Double-click a piece for its
properties: a rail's profile; a duct's <b>Width</b> and <b>Depth</b> (or a <b>Standard size</b>
that fills both); its length, manufacturer, catalog number and the length it is bought in
(the project's to start: Project properties, Panel; 1 m rail and 6 ft duct). With other rails
(or ducts) selected too, <b>Also the other selected...</b> gives them all the same size and part
in one step, each keeping its own length.</li>
<li><b>Hidden behind parts:</b> a DIN rail is drawn only where no footprint covers it, as a
wipeout under each part would show it, on the screen, on prints and in PDFs. A footprint
covers the area inside the outline of its lines on layers that print; air gaps drawn on a
layer whose Print is off (an AIRGAPS layer in the block) don't hide the rail, and neither do
the part's labels. A part moved onto the rail, along it or off it hides it there or shows it
again on its own.</li>
<li><b>Only the drawing changes:</b> the rail is still one piece. Click it where a part covers
it or snap to its slots there as before; its whole length goes on the materials list, the bill
of materials and into DXF.</li>
<li><b>Turning it off:</b> rails drawn with DIN rail hide behind parts. Double-click a rail and
clear <b>Hidden behind parts</b> to draw it whole; with other rails selected, <b>Also the other
selected...</b> sets them the same way. Rails drawn before version 0.39.8 are drawn whole
until you tick it.</li>
<li><b>Jumper:</b> (Draw menu, Panel tab: Rail and duct) draws a jumper across terminal blocks at
real size: a bar with a hatch, as one object, whole poles long. Click the first pole's center
and then the last's (the count is the nearest whole number of poles to where you click), or
type how many poles.</li>
<li><b>Jumper pitch:</b> from one pole's center to the next, the terminal blocks' width (5.2 mm
to start). The bar reaches half a pitch past the first and last poles, and its poles' centers
snap (Center), so it lines up on the terminals.</li>
<li><b>Jumper grips:</b> its end grips stretch it a whole pole at a time.</li>
<li><b>Jumper properties:</b> double-click it for <b>Poles</b>, <b>Pitch</b> and <b>Width</b>
(inches, or millimeters typed with mm), its manufacturer, catalog number and description. With
other jumpers selected, <b>Also the other selected jumpers</b> gives them all the same.</li>
<li><b>Jumpers on the bill of materials:</b> listed by their manufacturer and catalog number
(how many), those without one by their poles and pitch.</li>
</ul>
<h3 id="footprints-on-panel-sheets">Footprints</h3>
<ul>
<li><b>Footprint label</b> (Modify menu, the Panel tab's Footprints group, or a right-click
with footprints selected): what the selected footprints show written on them. <b>Show tag</b>
(M1, CR3), <b>Show part number</b> (its catalog number; the block's own when the copy has
none), <b>Show description</b> and <b>Show block name</b> each turn that line on, and picked
again, off: a footprint can show several at once, one under the other (a tick shows what
every selected footprint shows). <b>No label</b> takes them all off. A footprint you place
shows its tag to start (one with no tag yet shows ?, and its tag once it has one; the copy
Make block puts back too): Project properties,
Panel, <b>New footprints show</b> picks another. Select one or many, pick one: one step, Undo
takes it back. Double-click a footprint for the rest: <b>Shown on it</b> lists everything it
can show, its device's ratings too (see below). The lines are centered on the part (or at its
block's label spot, set in Edit block, each line where the block places it), turned up the
page or reading from the right as the
part is turned. Each shown line has a grip: select the footprint and drag a line's grip to put
that line anywhere; it then stays there on the part, moving and turning with it. They are
<b>0.08"</b> tall on paper to start: Panel settings, <b>Footprint label height</b>, sets it
(and <b>Footprint label color</b>, <b>In a color of their own</b>, draws them in a color of
their own on every footprint, so a tag stays readable on a white footprint on layer 0;
unticked, they take the footprint's color)
for every footprint in the project (projects made before 0.18.1 take 0.08" when opened; their
labels were the tag height). An empty tag or description shows "?"; an empty rating shows no
line. It prints and goes into PDF and DXF exports. Changing the tag, part number or
description (double-click the footprint) changes the label.</li>
<li><b>Lines shown to start:</b> Block properties..., <b>Label lines</b>, has a <b>Shown to
start</b> tick for each line (in a block's tab too). A copy of the footprint you place then
shows the lines ticked (a drive's Tag and IP, say); with none ticked it shows what the
project's <b>New footprints show</b> says (Project properties). A joined line typed in
Joined lines is listed there once the block is saved (open Block properties again). Saving
the block with its copies updated then asks whether the copies already placed show those lines
too: Yes replaces each one's own choice of lines, in the same step (Undo takes it back).</li>
<li><b>A size for each line:</b> a footprint block can give each of its label lines a text size
of its own (Block properties..., <b>Label lines</b>: a size beside Tag, Part number, each
rating and the rest, and any other line the drawing's copies show, such as an attribute of their
device or a joined line (one made of several attributes, as an IP address: see Joined lines); in inches on paper; blank takes the project's Footprint
label height),
and a placed copy can have its own over its block's: double-click it, and in <b>Shown on
it</b> set a line's <b>Text size</b> (blank: the block's, its size shown grayed, else the
project's). A line takes its copy's size, then its block's, then the project's: changing the
project's height changes only the lines with no size of their own. The sizes are on paper, so
on a 1:4 panel sheet they are drawn four times larger and print the size you typed. With other
footprints selected too, <b>Also the other selected footprints</b> gives them the sizes you
changed in one step (their other sizes stay). Lines of different sizes stack without
overlapping, each line as tall as its own text. Saving the block to your library and <b>Update
blocks from library</b> bring a block's sizes into a project like its other changes.
Lines hidden and shown again (the Footprint label menu, the attributes window's or the
Properties panel's Shown on it) come back at the size they should be, even with every line
of a footprint hidden while the project's height or the sheet's scale changed (up to 0.25
such a footprint's lines came back at the old height, or larger or smaller than the others).</li>
<li><b>Turning a line:</b> in the same window, each line's <b>Angle</b> turns it on that copy; it
then turns with the footprint (Rotate). A line is kept readable: turned to 180 it is drawn at
0, and 270 at 90, on the same spot, so it reads from the bottom or the right, as the
footprint's own lines do. Untick its <b>Keep readable</b> to draw it exactly at its angle,
upside down included. (Up to 0.24 a line's Angle wasn't kept: it went back to how the
footprint was turned.)</li>
<li><b>Turning a line in its block:</b> Block properties..., <b>Label lines</b>, also gives each
line an <b>Angle</b> and <b>Keep readable</b> for every copy of the block, as for breakers
mounted side by side that should all read upward: set Tag's Angle to 90. The angle is turned
from the footprint's own direction, as a copy's line is: a breaker placed at 0 reads upward,
one placed turned 90 reads across, still along the part. <b>automatic</b> (0) reads across, or
upward on a part turned sideways. Every copy without an angle of its own takes it, copies
placed before included (after <b>Update blocks from library</b>, or Yes when Block properties
offers to update the drawing). A copy whose line was turned on its own keeps its own angle;
typing the block's angle in its Angle, it follows its block again. Changing a copy's Keep
readable for a line that takes its block's angle makes that line the copy's own, at the
block's angle. Undo takes each change back, and DXF exports and printing draw the lines as
shown.</li>
<li><b>Which device a footprint is</b>: placing a footprint (Insert footprint, or a part's
footprint) asks which schematic device it is, as a contact asks which coil: <b>Enter</b> takes
the one offered (the next device with no footprint yet, in page order; one with the
footprint's catalog number first), a typed tag takes that device, <b>L</b> lists them, <b>N</b>
leaves it a footprint of its own. A footprint of its own becomes a device's footprint later,
once a device gets its tag. For example, a footprint tagged FU908 placed before the schematic
had a fuse FU908 links to that fuse once one is drawn or tagged FU908. That happens only when
it is the only footprint and the device is the only one with that tag, with no footprint yet.
A project opened with such footprints has them linked, and the command line names them; Undo
takes it back. A footprint of a <b>PLC I/O module</b> (a module whose symbol has a SLOT) then
asks for the module's slot: <code>Slot of PLC1501: Enter for 2, type its slot, or N to leave
it without one</code>. Enter takes the slot offered (the module's own, else the lowest number
from 1 that no other module has; 0 is the controller's), a number typed sets it, and N leaves
the module as it is. The slot is the module's <b>SLOT</b>, the one its symbol shows and its
points' addresses are made from (I:2/7), set in the same step as the footprint (one Undo). A
slot another module already has is allowed, since another rack can have its own slot 2, and
the command line warns that another module has it. A footprint linked to its device carries the device's tag (and its manufacturer,
catalog number and description where neither it nor its footprint block has one: a
footprint's own, typed on it or set in its block's <b>Properties...</b> in the library, come
first; its window shows the block's grayed where the copy has none), shows it, and follows it: renumber the
schematic and the panel's labels change with it. It has the device's ratings too
(horsepower, volts, amps, full-load amps, VA, primary and secondary volts, rating): its
window (double-click it) lists them under <b>From its device</b>, and they are the same on
both: change one there or on the symbol and the other has it (one step for Undo). Tick them
under <b>Shown on it</b> to write them on the footprint (5HP, 480V). An attribute you add to
the device's block (Edit block, Add attribute: IPA on a drive) is one of these too: listed
under From its device, kept the same on both, and offered under Shown on it, off to start.
An attribute added to the footprint block itself is offered under Shown on it as well:
ticked, it is written on the footprint as a label line, at the label's size (Footprint label
height), and no longer at its own spot in the block, where on a 1:8 panel it printed an
eighth of its size. (Up to 0.35 neither could be shown as a label line.)</li>
<li><b>Joined lines:</b> one line made of several attributes, such as an IP address made of the
network's first three numbers (IPNET, the same on every drive) and each device's own last
number (IPHOST). The block keeps only the pattern; each copy fills it in from its own values.
Setting one up takes the three steps below, in that order; they are the same for a footprint
block and a symbol block.</li>
<li><b>Step 1, the attributes:</b> open the block (select a copy, then <b>Edit block...</b>) and
use <b>Add attribute</b> once for each part: type <code>IPNET</code> and click where it shows,
then <code>IPHOST</code> and click. Each name is one word of letters, digits and _. The pattern
itself (<code>IP={{IPNET}}.{{IPHOST}}</code>) is not an attribute's name: Add attribute refuses
it and points you to Joined lines. Save the block.</li>
<li><b>Step 2, the pattern:</b> select a copy on the drawing and choose <b>Block
properties...</b> (Library menu), or pick the block in the Library panel and click its
<b>Properties...</b>. In the <b>Joined lines</b> box, type one line for each joined
line: its name, =, then the attributes' names in braces with what goes between them:
<code>IP = {{IPNET}}.{{IPHOST}}</code>. Click OK, and Yes when it asks to update the drawing's
copies. A block with two network ports takes two lines, <code>IP1 = {{IPNET1}}.{{IPHOST1}}</code>
and <code>IP2 = {{IPNET2}}.{{IPHOST2}}</code>. Open the window again to check they are
there. (Up to 0.37.18 a symbol block lost what was typed in this box when you clicked OK.)</li>
<li><b>Step 3, the values:</b> type each part on the copies, in the Properties panel or in a
copy's window (double-click it): select all the drives and type IPNET once (192.168.10), then
each one's IPHOST (21, 22...). The network can be typed with its last dot or without it:
192.168.10. and the pattern's dot still give 192.168.10.21, not two dots. A part not typed yet
shows ?; with none typed, there is no line.</li>
<li><b>Where it shows:</b> on a footprint, tick it under <b>Shown on it</b> in the copy's
window; on a symbol, tick it under <b>Shown on the drawing</b>, and it goes under the tag (drag
it by its grip to move it). Either way, the attributes it is made of are no longer drawn at
their own spots, so the address isn't shown twice.</li>
<li><b>A spot of its own:</b> to put the line at the same place on every copy, give it a spot
in the block: in Edit block..., use Add attribute with the line's own name (IP), click where its
middle goes, and save. Every copy then draws the whole line there, centered on that point
(Edit text changes its alignment), shown to start, and hidden or shown again with its box under
Shown on the drawing. Two lines placed one above the other at the same point across stay
centered on each other whatever their lengths. An IPNET aligned right and an IPHOST aligned
left at one point can't do that: they line up at the dot, not at their middles.</li>
<li><b>Nothing to type for the line itself:</b> the Properties panel and the copy's window
have boxes for its parts, never for the line; its value is shown beside its box under Shown on
the drawing.</li>
<li><b>A footprint and its device:</b> on the bill of materials the device and its footprint
are one part. Typing another tag on a footprint (double-click it) makes it that device's
footprint, or, if no device has that tag, a footprint of its own showing it.</li>
<li><b>Footprints snap onto DIN rail.</b> While you place a footprint (Insert), move it,
copy it or drag it, once its <b>DIN rail point</b> (the middle of its rail clip) comes over a
rail it locks onto the rail's centerline and slides along the rail with the mouse, whatever
its base point is; a short yellow line and "On DIN rail" show it. Brought within about ten
pixels of the end of a footprint already on that rail, it butts against it ("On DIN rail,
against the next one"), as devices sit side by side on a real rail; a copy butts against the
one it was copied from. It works on rails across and up and down, and on footprints turned
either way. Take it off the rail by moving it away; with the object snaps off (F3) it isn't
held at all. A point or distance you type (<code>@0,-0.5</code>, a length) is never pulled:
the whole selection goes exactly as typed. A point you snap to wins: with the cursor on an object snap (an intersection on
a duct's or rail's edge, an end), the part goes exactly where you snapped, held by the point
you picked it up by, and isn't pulled onto the rail. Moving a rail together with what is on it moves them all as they are. A
footprint's DIN rail point is the middle of its drawing unless its block says otherwise:
parts whose clip isn't halfway up (many breakers, contactors, power supplies) get theirs in
<b>Edit block...</b> (see <b>Changing a library block</b>); changing it there offers to
move the copies already on a rail so they stay on it. The rail's own snaps still work
for anything else: a mounting slot's center (Center, for an end stop or a screw), the middle
of a long edge (Midpoint), its centerline (Nearest, Perpendicular), and Align objects.</li>
</ul>
<h3 id="bill-of-materials">Bill of materials</h3>
<ul>
<li><b>Bill of materials...</b> (Reports menu, Output tab: Reports) lists every part the project
uses, once, with how many: one line per manufacturer and catalog number, with the
description, the tags (CR1, CR2...) and the sheets they are on, smallest first, Roman pages
before numbered ones (i, ii, 1, 2, 10; Panel materials lists its sheets the same way). A device and its panel
footprint share a tag, so they are one part (the manufacturer, catalog number and description
come from whichever has them); a contact with no catalog number belongs to its device and has
no line of its own.
Only tagged parts are listed: a block without a tag (an off-sheet connector, a ground, a
footprint placed with none) is not a part, while a device still waiting for its number (CR?)
is. A strip's terminal footprints, tagged TB1 and numbered, are a part each (TB1-1,
TB1-2...). An AutoCAD Electrical schematic component brought in with a DXF or DWG (its TAG1:
CR1, M1) is a part; its contacts (TAG2) are not. Tagged parts without a catalog number are
listed by their block's name, or left out with the box unticked. Jumpers are listed by
catalog number (without one, by their poles and pitch). DIN rail and wire duct come last, as
the stock lengths to buy (Panel materials has their cuts). The lines are numbered: a
leader's balloon (Leader, B) can show a part's item number on the panel. <b>Save as
CSV or Excel...</b> writes it for a spreadsheet or a purchase order. Give parts their manufacturer and
catalog number by double-clicking them, or through a part from the library.</li>
<li><b>Contact blocks and auxiliary contacts</b>: those with a catalog number of their own (a
pushbutton's 800F-X10 contact block, a contactor's 100-FA11 auxiliary block) are parts bought
with their device. Each is on the line of its catalog number, with its device's tag once per
part (PB1, PB1 for two blocks on PB1).</li>
<li><b>What they go on</b>: a contact block's line says it in its description, "(for
800FM-MT44)": the catalog number on its device's own line (from the device's schematic symbol
or its panel footprint, whichever has it), else the device's description. One catalog number
used on several devices lists each.</li>
<li><b>Contacts in one part</b>: an auxiliary block with two contacts (100-FA11: 1 N.O. and
1 N.C.) is one part. The bill of materials counts a device's contacts of a part by the part's
<b>Contacts in one part</b> (its Part window; the built-in 100-FA11, 100-FA20 and 140M-C-AFA11
say 2): an NO and an NC from one 100-FA11 on M1 are one part, and a third contact from it on
M1 starts a second part.</li>
<li><b>Extra parts</b> (Add part, see Parts): each is a line of its catalog number with its
device's tag once per part (4 fuses on DS201: DS201 four times), "for" the device's catalog
number. A footprint drawing one of them isn't counted again.</li>
<li><b>Another catalog number on a contact</b>: type one that isn't the part's and the contact
counts as one part of its own again.</li>
<li><b>Marked cables</b>: the cables named by <b>Cable marks</b> are listed by their type (Cable,
4C 12AWG), with how many cables and their names as the tags. Their lengths aren't drawn, so
they aren't counted: the pull list is where they're cut.</li>
<li><b>Panel materials...</b> (Panel tab: Reports) lists the project's rail and duct per size and part:
the pieces and their cut lengths, the total length, and how many stock lengths that takes
(the cuts packed into stock lengths, longest first; saw cuts take no width). <b>Save as
CSV or Excel...</b> writes it for a spreadsheet or a purchase order. The bill of materials takes it
in.</li>
</ul>
<h3 id="dimensions">Dimensions</h3>
<ul>
<li><b>Linear dimension</b> (DLI) and <b>Aligned dimension</b> (DAL), Draw menu and the Home,
Schematic and Panel tabs (Dimensions; Annotate on the Panel tab; one button: its arrow lists both), measure the true distance, so they're right at any scale; they show inches with two
decimals (12.50") or, as Project properties, Panel, <b>Dimension units</b> says, fractional
to the nearest 1/8, 1/16, 1/32 or 1/64 (1-9/16", 3/4"). Changing it there changes the
dimensions already drawn too, unless you untick <b>Change the dimensions already drawn
too</b>. The second point follows Ortho and Polar from the first, as any point
does, except that an object snap at the mouse is taken first (so a corner off the Ortho line
still snaps). Their grips move the measured points
and the line; they go on layer DIMENSIONS (its color: Project properties, Panel). When that
layer is off, placing a dimension turns it on (the command line says so; Undo turns it off
again with the dimension), so the dimension doesn't vanish as it's placed. The same goes for a
leader, and for a duct or rail on its layer. Dimension text height: Project properties.</li>
<li><b>Dimension units</b> (DIMUNITS, DU; Modify menu, the Home tab's Dimensions, and under More
in the Schematic tab's Dimensions and the Panel tab's Annotate): the selected dimensions, or dimensions you click (Enter when done), read
<b>D</b> decimal or <b>F</b> fractional (to the project's precision, 1/16 unless it says
another), or type the precision: 1/8, 1/16, 1/32, 1/64. Each dimension keeps its own.</li>
</ul>
<h3 id="hatches-and-leaders">Hatches and leaders</h3>
<ul>
<li><b>Hatch</b> (H; Draw menu, Home tab) fills an area: click inside a closed shape (a closed
polyline, a rectangle, a circle) and it is filled, the smallest shape around the click; closed
shapes inside it stay open (islands: a cutout's holes, a label). The buttons, or typing their
names, choose the pattern: <b>Solid</b>, <b>45 lines</b> (ANSI31), <b>Crosshatch</b>
(ANSI37) or <b>Level lines</b>; <b>Spacing</b> (SP) the space between the lines, in real
inches, and <b>Angle</b> (AN) their angle. Click more areas, Enter to finish; the pattern is
remembered. A hatch is its own object, not tied to the shapes it was made in: it moves,
copies, rotates and scales with them when selected with them. Click a solid fill anywhere on it
to select it, and a patterned hatch on its lines or its outline: a press in the gaps between its
lines starts a selection window there, as in AutoCAD. On screen a fill is under the lines; printed black and white (PDF), fills print light gray
so the lines and texts on them stay readable.</li>
<li><b>Hatches from DXF and DWG</b> come in as hatches and go out as HATCH entities. ANSI31
and ANSI37 come in by name, and a pattern of one set of solid lines as it is.</li>
<li><b>Other patterns from DXF and DWG are simplified.</b> KanzonasCAD draws a pattern as one set of evenly
spaced solid lines, so a pattern of several sets of lines or of dashes (BRICK, AR-CONC) comes in
as the first set of its lines, drawn solid, and its outline as it was. The import message names
each pattern simplified this way and how many hatches had it.</li>
<li><b>Leader</b> (LE; Draw menu and the Home and Schematic tabs' Dimensions, the Panel tab's Annotate) points at a part with an arrow
and says something about it: AutoCAD's leader and multileader in one. Pick the arrow's point
(on the part), then one or more points where the line goes, and press Enter. Then type the
<b>note</b> and press Enter (or Enter alone for no text), or type <b>B</b> for a
<b>balloon</b>: a circle with an item number, as a bill of materials numbers parts; Enter takes
the next number (one more than the highest balloon in the project), or type your own. The note
or balloon sits at the end of a short level landing, on the side the last line points to.
Double-click a leader to change its note (several lines), switch between note and balloon, or
change its text height (the Properties panel makes its note bold or italic); its grips move
the arrow and each bend. Its text is paper-sized, like a
dimension's (Project properties, dimension text height), and it goes on layer DIMENSIONS.
Leaders and multileaders in a DXF or DWG come in as leaders (a multileader's note or balloon
number with it; a DWG's multileaders aren't readable yet).</li>
<li><b>Add leader</b> (LEADERADD, MLEADERADD; Draw menu, the Leader button's menu, and the
right-click menu of a selected leader): more arrows to one note, as AutoCAD's Add leader. Pick
the leader (or have it selected), then click where each new arrow points: each runs straight
from there to the note's end. Enter or Esc ends; each arrow is one step to undo. Its grip
moves an added arrow's point.</li>
<li><b>Remove leader</b> (LEADERREMOVE, MLEADERREMOVE; Draw menu, the Leader button's menu,
and the right-click menu of a leader with added arrows): click an added arrow to take it off.
The arrow the leader was drawn with stays.</li>
<li><b>Wrap width</b> (Leader): double-click a leader and set <b>Wrap width</b>: its note's
words wrap to the next line at that width, and Enter still starts a new line where you typed
one. <b>No wrapping</b> (0) breaks lines only at Enter. The grip just past the note's far side
drags the width. The width is paper-sized, like the text, so the note wraps where it did when
the sheet's scale changes.</li>
<li><b>Justify</b> (Leader): <b>Left</b>, <b>Center</b> or <b>Right</b> lines the note up
within its width (no width: within its longest line). <b>Toward the leader</b>, the setting
leaders have to start, lines it up on the landing's side, as before.</li>
<li><b>Multileaders from a DXF</b>: a multileader whose leader lines all end at its note comes
in as one leader with added arrows (before 0.37.8, one leader for each line).</li>
</ul>

<h3 id="detail-views">Detail views</h3>
<p>A <b>detail view</b> shows a part of a sheet bigger, on another sheet (or on the same one),
and keeps showing it as that part is now: move a footprint, add a wire or renumber a terminal
there and the detail shows it at once. Use it for a crowded corner of a panel, a terminal
strip or a DIN rail you want to show at a readable size.</p>
<ul>
<li><b>Detail view</b> (DETAIL, DV, DETAILVIEW; Draw menu, and the Panel tab: Real size): pick
two opposite corners of the window round the part to show, or type <b>C</b> first for a round
window (click its middle, then its edge, or type its radius). Then type the detail's
<b>scale</b>, as <code>2:1</code>, <code>1:4</code> or a plain number (paper inches per real
inch: <code>0.5</code> is 1:2), or <code>3x</code> for three times the sheet's own; Enter takes
twice the sheet's. Then click where the detail goes; until you click, typing another scale
changes it, as often as you like, and the detail following the pointer shows the new size. To
put it on another sheet, go to that sheet in the Sheets panel while the command waits: it goes
on there.</li>
<li>Around the window goes the <b>callout</b>: the window's outline and a bubble joined to it by
a short line, the detail's <b>letter</b> over the page it is on (a dash when it is on the same
sheet). The <b>detail</b> is a frame of the window's shape, with what the window holds drawn
inside it at its scale, and its title under it: <b>DETAIL A</b>, then <b>SCALE 2:1, FROM SHEET
4</b>. The scale is the detail's scale to real size, so a detail of a panel drawn at 1:4 shown
at 1:2 reads SCALE 1:2.</li>
<li>Letters go A, B, C... (then AA, AB...), skipping I, O and Q, which read as 1, 0 and O.</li>
<li>Both texts look after themselves: renumber, move, add or delete sheets, or change a sheet's
scale, and the bubble's page and the title follow. A new scale for the detail's sheet keeps the
detail the same size on paper and at the same scale.</li>
<li><b>Double-click</b> a callout to go to its detail, or a detail to go to its callout.</li>
<li>What a detail shows is only a picture of the other sheet: it can't be selected or changed
there, and it is never counted in the bill of materials, device tags, wire numbers or any
report. Click the detail's frame or title to select it; inside the frame selects nothing.
To change what it shows, change the sheet it comes from.</li>
<li>A callout and its detail go together: erase either one and the other goes too (Undo brings
both back), and deleting the sheet that holds one deletes the other. Copy or paste both (a
callout and its detail on the same sheet) and the copies are a new pair with the next letter;
a callout or a detail copied alone isn't made.</li>
<li>Grips: a callout's window corners (a round one: its middle and its edge) change the window,
and the detail shows the new one at once; its bubble's grip drags the bubble anywhere. A
detail's grip moves it; <b>Scale</b> makes it bigger or smaller (its scale changes with it). To
give a placed detail a scale of your choosing, select it and type it in the Properties panel's
<b>Scale</b> (2:1, 1:4, 0.5 or 3x, as when making it): it grows or shrinks about its middle and
its title follows.
Turning or mirroring a detail moves it but keeps it upright.</li>
<li>Its texts are paper-sized (the tag height in Project properties) and both halves go on
layer NOTES. Printed and in PDFs a detail is drawn as you see it; in a DXF what it shows goes out
as plain lines and texts, cut at the frame (curves as short lines), with its frame and title.</li>
</ul>

<h2 id="selecting-and-grips">Selecting and grips</h2>
<ul>
<li>The object under the cursor <b>lights up</b> (a bright line with a blue glow) and the
cursor's square fills in: that is what a click selects. A hatch with a pattern glows along its
outline, its pattern lines lit with a thin bright line.</li>
<li>Over an object that is <b>already selected</b>, a four-way arrow shows beside the square:
press there and <b>drag</b> to move the selection, and let go where it goes (on the snap grid,
and straight with Ortho). A move that would leave a wire running through a pin it didn't
touch isn't made, as Move refuses it, and the command line says which pin: drop it elsewhere.
Hold <b>Ctrl</b> when you let go to leave the originals and drop a
<b>copy</b> (a + shows); a copy that would leave a wire running through a pin, or lying on
top of another wire, isn't dropped, as Copy objects refuses it. Undo puts it back. For exact distances use Move or Copy objects.</li>
<li><b>Ctrl+arrow keys</b> move the selection one snap step (Drafting settings, 1/8 inch to
start) left, right, up or down; <b>Ctrl+Shift+arrow</b> a tenth of a step, for fine placement.
Each press is one Undo; wires on a moved symbol's pins come along, and objects on locked
layers stay. A press that would leave a wire running through a pin is refused, as Move refuses
it.</li>
<li>Over a <b>grip</b> of a selected object, the square jumps onto the grip and the arrow shows:
a click there starts stretching it.</li>
<li><b>Groups:</b> click an object in a group (see Groups) and the whole group is
selected, and a window or lasso that takes one of its objects takes them all;
<b>Ctrl+Shift+A</b> (<b>Pick groups whole</b>, Modify menu) turns that off and on.</li>
<li>Click an object to add it to the selection; <b>Shift</b>+click removes it (an object of a group: the group). Hold
<b>Shift</b> for a window or lasso too, and what it catches is removed from the selection
instead of added (as in AutoCAD).</li>
<li><b>Window</b>: click in an empty spot, let go, move, and click again. <b>Left to
right</b> (blue) selects what is wholly inside; <b>right to left</b> (green, dashed) also
selects what it crosses.</li>
<li><b>Lasso</b>: press in an empty spot, hold the button and draw around the objects, then
let go: it is a lasso from the moment you drag, however fast the mouse goes and however
straight the drag (as in AutoCAD; for a rectangle, click corner to corner as above). Dragged
first to the <b>right</b> it is a window lasso (blue: what is wholly inside); to the
<b>left</b>, a crossing lasso (green: what it touches too). Let go with no move between, away
from where you pressed, and it is the window between the two. Pressed on an object not
selected, it is picked when pressed and let go of again once you drag on: a quick drag nearly
straight from there is a window from where you pressed to where you let go, left to right or
right to left as above, and once the drag bends away from that straight line it is a lasso
until you let go, whatever its shape.</li>
<li>While a window or lasso is open, the objects it would select light up (with up to 25,000 objects within its reach; past that, the window works the same, and shows what it selected when you click).</li>
<li><b>Select all</b> (Ctrl+A); Esc clears the selection.</li>
<li>Selected objects show blue <b>grips</b>. Click a grip, then click where it goes, to stretch
that end, corner, radius or text position (a symbol: its insertion point, its tag, an
attribute shown; multi-line text: also its box's sides, for its width). A polyline or rectangle also has a grip in the <b>middle of each side</b>:
drag it and that side moves straight out or in (a rectangle stays a rectangle, longer or
shorter); a wire has its corners only. <b>Shift+click</b> grips to pick several (on any of
the selected objects: the ends of a bus's wires, say): they turn red; click one of them and
then where it goes, and all of them move the same way, in one step (a wire's end that would
pass through a pin on the way goes round it, each wire its own way). Shift+click a picked grip
again to put it back; Esc drops them all.</li>
<li>Select first, then start Move, Copy objects, Rotate... (or start the command and then
select, pressing Enter when done).</li>
<li>Right-click: Enter while a command runs; otherwise a menu with Repeat, the clipboard and
the modify commands.</li>
</ul>

<h2 id="viewing">Viewing</h2>
<ul>
<li>Mouse wheel zooms at the cursor; hold the <b>middle button</b> to pan; double-click the
middle button for <b>Zoom extents</b>. While you pan or zoom, the picture on screen moves and
scales with the mouse (instantly, however busy the drawing), and the drawing is drawn again
sharp a moment after you stop. While the view stays still, the drawing around it (half the
window more on every side) is made ready too, so panning and zooming out show it right away.</li>
<li>The mouse wheel never changes a number box (the boxes with up and down arrows) or a closed
drop-down list, in any window or on the ribbon: it scrolls the window or list they're in, so
scrolling down a window can't change a setting by accident. Type the value, use the arrow
keys, or click the arrows; open a list to pick from it (the wheel scrolls an open list).</li>
<li><b>Zoom extents</b> (Ctrl+Shift+E), <b>Zoom to sheet</b> (Ctrl+0), <b>Zoom in</b> (Ctrl+=),
<b>Zoom out</b> (Ctrl+-). Zoom extents fits everything in the drawing window, between the panels
docked around it: everything drawn and, when something is drawn on the sheet, the sheet's
border and title block (a drawing opened away from the sheet, in its own coordinates, fits by
itself). Zooming out goes until the whole sheet and everything drawn take
about a quarter of the window, on a sheet with a scale too (at 1:24 the sheet is 24 times its
paper size).</li>
<li><b>Black drawing background</b> (on to start, as in AutoCAD): the sheet is drawn black with
white lines. Turn it off for a white sheet. <b>Export to PDF...</b> prints black on white
either way, unless you pick color in its window (or tick <b>Export to PDF in the layers'
colors</b>).</li>
<li><b>Export to PDF in the layers' colors</b> (off to start): Export to PDF... draws each layer
in its color on white paper (a white or black layer in black), as Print does with "the layers'
colors". It is the same choice as the Export to PDF window's <b>Save as type</b>: picking one
there ticks or unticks this, and this sets what that window offers first.</li>
<li><b>Theme</b>: Light, Dark or Same as system: the menus, ribbon and panels. Light stays
light and Dark stays dark whatever Windows is set to; Same as system follows Windows, also when
it switches while KanzonasCAD is open.</li>
<li><b>Command line</b>, <b>Sheets panel</b>, <b>{trace} panel</b> and <b>Properties
panel</b> show or hide those panels (each shows a check while its panel is open; the View tab's
Panels group has them too). Ctrl+E (the Project menu's <b>{trace}</b>) only ever opens the
{trace} panel, and Ctrl+1 (the Modify menu's <b>Properties</b>) only ever opens the Properties
panel.</li>
</ul>

<h2 id="edit-menu">Edit menu</h2>
<ul>
<li><b>Undo</b> (Ctrl+Z) and <b>Redo</b> (Ctrl+Y or Ctrl+Shift+Z): every change, including
sheet and layer changes, can be undone. Their arrows also sit at the left end of the ribbon's
row of tabs (Home, Schematic...), always a click away, after <b>Open</b>, <b>Save</b> and
<b>Print</b>, as in KanzonasPDF.</li>
<li><b>Cut</b> (Ctrl+X), <b>Copy</b> (Ctrl+C) and <b>Paste</b> (Ctrl+V): paste asks for an
insertion point (the copied objects' lower left corner lands there, following the cursor until
you click). Press <b>Enter</b> (or Space, or right-click) instead of clicking and they go in
at exactly the coordinates they were copied from, as AutoCAD's Paste to Original Coordinates:
copy from sheet 1, show sheet 2, Ctrl+V, Enter, and they land in the same spot. Works between projects,
and after KanzonasCAD is closed and started again. Their layers come with them: a layer the
project you paste into doesn't have is added as it was (its color, line type, wire size and
color); a layer it already has keeps its own. As with every copy, tags and wire numbers you
typed are left blank in what you paste, for you to type, and arrows aren't joined to the
originals (Device tags, Copies). As with Copy objects, a paste that would leave a wire running
through a pin isn't placed, and the command line says which: click elsewhere.</li>
<li><b>Cut, then Paste</b> moves: the first paste of a cut keeps everything as it was (tags,
terminal numbers, wire numbers you typed, and the names of off-sheet connectors and cable
markers), so a cable cut and pasted to the other side of a sheet stays joined to its other end
and its wire numbers. Pasted on another page, a tag you didn't type takes that page's number,
keeping its count when the page has it free (CR4303 pasted on page 12: CR1203). Paste the
same cut again, or after undoing the cut, for a copy, as above.</li>
<li><b>Delete</b> erases the selection.</li>
</ul>

<h2 id="files">Files</h2>
<h3 id="new-open-and-save">New, Open and Save</h3>
<ul>
<li><b>New project</b> (Ctrl+N), <b>Open...</b> (Ctrl+O, a project, or a DXF or DWG drawing),
<b>Open recent</b>, <b>Reopen for editing</b> (see Opening a project someone else has open,
below), <b>Save</b> (Ctrl+S),
<b>Save as...</b> (Ctrl+Shift+S), <b>Save a copy as...</b>,
<b>Close project</b> (Ctrl+W), <b>Exit</b> (Ctrl+Q). Save is grayed out while the project has
no unsaved changes (the tab's name shows a * when it has some); Save as... always works. In a
block's tab, Save saves the block.</li>
<li><b>Save a copy as...</b> (File menu, and the Project group on the ribbon) writes the
project to another file and keeps you on your own: the window still shows your file, and
changes not yet saved there are still to save (the tab keeps its *). Use it for a copy to send
or to keep as it is today. It suggests "<i>name</i> (copy)"; it won't write over the
project's own file, a project open here, or one someone else has open.</li>
<li><b>A project saved with a later version</b>: each project records the KanzonasCAD version
that saved it (from 0.34.2 on). Opened with an older version, it says so: "<i>name</i> was saved
with KanzonasCAD 0.35, and this is KanzonasCAD 0.34.2". When it holds something the older version
can't read (a kind of object added later), it doesn't open; otherwise it opens, with a warning
that anything newer may not show and saving it there would leave that out. Either way,
<b>Check for updates...</b> in the message updates KanzonasCAD. A version before 0.34.2 doesn't
know to say this: it only says what it couldn't read.</li>
</ul>
<h3 id="opening-a-dxf-or-dwg">Opening a DXF or DWG</h3>
<ul>
<li><b>Opening a DXF or DWG</b> (Open..., or a double-click on it) makes a new project of it
and puts the drawing on the page, wherever the other program drew it: left where it is when
it already lies on the sheet (a DXF exported from KanzonasCAD, or one drawn on a sheet of
this size), moved to the middle of the sheet when it fits, and, when it is bigger than the
sheet, the sheet gets the biggest scale it fits at (as <b>Fit</b> does; the drawing and its
text stay their real size). The command line says what was done; Sheet scale... changes the
scale.</li>
<li><b>Import DXF or DWG into this sheet...</b> keeps the drawing's own coordinates. It reads
lines, polylines (2D and 3D, flattened onto the page; polyface and mesh polylines as their
edges), circles, arcs, text and multi-line text (MTEXT), ellipses and splines (as polylines),
blocks and dimensions (exploded, with their values), and the outlines of hatches, solids,
traces and 3D faces (their fills aren't drawn); drawings in millimeters are converted to
inches. Points and objects with no 2D shape (3D solids, regions, images) are left out, and a
message names them. A drawing whose model space is empty or nearly so (fewer than 20
objects) but whose layouts (paper space) hold more is read from its layouts instead, as many
manufacturers' and older drawings keep their geometry there; the command line says so.
Opening a DXF or DWG reads it the same way. It opens in the folder you last imported from
(manufacturers' drawings usually sit together).</li>
</ul>
<h3 id="simplify">Simplify</h3>
<ul>
<li><b>Simplify</b> (since 0.35; Modify &gt; <b>Simplify...</b>, the Home tab's Modify group,
SIMPLIFY or SIMP): removes the detail you don't need from the selected objects, typically a
drawing from a manufacturer's website. It opens by itself after <b>Import DXF or DWG into this
sheet...</b> and <b>Import PDF into this sheet...</b> (and a DXF dropped on the drawing), on
what came in; untick <b>Offer after each Import DXF or PDF</b> in it to stop that, and run it
from the Modify menu when you want it. Its choices, each on or off:
<ul>
<li><b>Duplicates and overlaps</b> (the picture doesn't change): lines, polylines, arcs and
circles drawn twice (even the other way round) keep one; a line along a stretch another line or
a polyline already draws goes; lines lying over each other, or end to end along one line,
become one line (only lines of the same layer and color); an arc on a circle drawn whole goes;
pieces of no size go.</li>
<li><b>Small details, smaller than</b> a size (inches as drawn): pieces joined end to end make
a part, and a part or a circle smaller than the size both across and up and down goes: screw
threads, tiny fillets, logos, small holes. A curve a PDF brings in as many short lines is one
part, so it stays when the whole curve is big.</li>
<li><b>Outline only</b>: keeps what can be seen from outside the drawing (looking at it from
the left, right, top or bottom, and along each straight edge, so a slot open at the edge keeps
its sides) and its mounting holes: circles near the outline's edge, small beside it, with
nothing drawn inside them. Everything else inside goes, texts and hatches too. Several views
side by side (front, side, top; or many parts) each keep their own outline.</li>
</ul>
What would go is selected on the drawing while the window is open, and the window counts it.
Blocks and wires are never removed, and objects on locked layers are left out. The command line
says what went; one Undo puts it all back. Its choices are kept for next time.</li>
</ul>
<h3 id="importing-pdfs-and-pictures">Importing PDFs and pictures</h3>
<ul>
<li><b>Import PDF into this sheet...</b> (File menu, Output tab) brings in the lines and text
of a page of a PDF: one a CAD program made or printed, or a schematic or drawing someone sent
you as PDF, so there is less to draw by hand. A window asks which page, and how big:
<b>Drawing inches per page inch</b> starts at the sheet's scale, so the page looks on the sheet
as it did printed (on a panel sheet at 1:4 it starts at 4, which brings a 1:4 panel drawing in
at real size); 1 brings it in at its paper size. The page's lower left corner goes at 0,0 of the
sheet, and what comes in is selected (to move it right away); one Undo takes it out. What comes
in:
<ul>
<li>every line the PDF draws: a straight piece as a line, more as a polyline (closed when the
PDF closes it), curves followed closely; a curve that is a circle comes in as a circle, part of
one as an arc; all on layer <b>PDF LINES</b>;</li>
<li>its text, as texts on layer <b>PDF TEXT</b>: the letters on one line, of one size and turn,
as one text (turned as it was: a wire number up the page stays up the page), its height that
of capital letters;</li>
<li>a filled circle (a junction dot) as a circle. Other filled shapes are left out and counted:
most are letters drawn as shapes, which can't be read back as text, and solid arrowheads. Tick
<b>Bring in filled shapes too</b> to bring them in as closed polylines.</li>
</ul>
What can't come in: <b>text drawn as letter shapes</b> (many CAD programs print their fonts
that way, AutoCAD's SHX fonts among them, and KanzonasCAD's own PDFs do too) comes in as those
shapes (or is left out, when filled), not as text you can edit; and a <b>scanned page</b> or a
picture saved as PDF has no lines or text in it at all, only dots, so nothing comes in (the
command line says so). Lines come in as plain lines, not wires, and symbols as their lines, not
symbols. Drag a PDF from Explorer onto the drawing to bring it in where you let go (the same
window asks for the page and size first). A PDF that asks for a password to open can't be
read.</li>
<li><b>Import picture or SVG into this sheet...</b> (File menu, Output tab), or a picture or
SVG dragged onto the drawing. A <b>picture</b> (PNG, JPEG, BMP or GIF: a company logo, a drawing
to trace over) is kept in the project itself, so the project carries it wherever it goes and the
picture file isn't needed again. It comes in 2" wide on paper, in the middle of the view (or
where it was dropped), selected; drag a corner grip to size it (it keeps its shape, from the
corner across), or move, copy, rotate and scale it like anything else. It is drawn under the
lines, printed and put in PDFs; mirrored, it lands where the mirror puts it but isn't flipped.
To have a logo on every sheet, put it in the title block (Edit title block). Exported to DXF, a
picture goes out as an AutoCAD image with its file beside the DXF (sheet-picture-1.png), as
AutoCAD keeps them; a DXF with its pictures beside it brings them back in. An <b>SVG</b> comes
in as real lines, polylines, circles and texts you can snap to and edit: its shapes, paths
(curves and arcs as short straight pieces) and texts, at the size the SVG says (or 96 to the
inch); colors, fills, gradients and fonts are left out. An SVG too detailed to be worth editing
(more than 20,000 pieces or 5,000 elements, or over 5 MB) isn't brought in, and the message
says why: save it as a PNG to bring it in as a picture.</li>
</ul>
<h3 id="what-a-dxf-or-dwg-keeps">What a DXF or DWG keeps</h3>
<ul>
<li><b>Blocks stay blocks.</b> Opening or importing a DXF or DWG keeps each named block as a
block of the project: every copy (a terminal, an I/O module, a drive, the border) is one
object you click, move, copy, label (Footprint label) and list, placed where the other program
put it, at its scale and turned or mirrored as it was. Their attributes come with them, as
the copy's own: AutoCAD Electrical's <b>P_TAG1</b> or <b>TAG1</b> becomes its tag,
<b>DESC1</b> to <b>DESC3</b> its description, <b>MFG</b> its manufacturer, <b>CAT</b> its
catalog number; any other (RATING1, TERM...) keeps its name (double-click the copy to see
them all; an AutoCAD Electrical block's description lines, DESC1 to DESC3, are fields of their
own there, and its description is them joined). The values show as they do in AutoCAD: each
copy's attributes hidden on it stay hidden (AutoCAD Electrical hides most of them copy by copy:
location, installation, ratings...), those moved on it stay where they were moved to (and go
with the copy when you move or turn it), each keeps its alignment, and the description lines
show one under the other. A block with
AutoCAD Electrical's TAG1 comes in as a schematic symbol, any other as a panel footprint
(with no pins: wires don't attach to imported symbols). Their pieces keep their own colors
(or their layer's), as the other program shows them: a manufacturer's colored parts look as
they did (white or black pieces follow the copy's color). <b>Explode</b> takes a copy apart into
its lines and texts; <b>Edit block...</b> opens its drawing, and <b>Save block</b> puts it in
your library to use again. A block of the same name already in the project and different is
not replaced: the imported one is named "name (2)". Blocks scaled differently across and up
and down, arrays (MINSERT) and anonymous ones (a dimension's drawing) still come in as their
lines and texts.</li>
<li><b>Dimensions stay dimensions.</b> A linear dimension (across or up and down) or an
aligned one in a DXF or DWG comes in as a KanzonasCAD dimension: it measures the true distance,
its grips move its points and line, and it follows Sheet scale. A text it was given (34 mm /
1.34 in) stays, with &lt;&gt; standing for the length. It shows the length in inches with
two decimals (12.50"), its value centered along its line, as KanzonasCAD's own do: a vertical
one reads sideways, and a short one has its value over its arrows, where AutoCAD may have put
it level or beside. Angular, radius, diameter and ordinate dimensions, linear ones turned at
another angle, and those with a scale factor (DIMLFAC) come in as their lines and texts, as
drawn.</li>
<li><b>Drag and drop</b>: drag a DXF or DWG from Explorer (or a file manager) and drop it on
the drawing: it is imported into the sheet shown, at real size, with its middle where you let
go, and selected (to move it right away); one Undo takes it out. Several dropped at once go
side by side. Drop it anywhere else in the window (the tab bar, the ribbon, the command line,
or a window with no project open) and it opens as a project of its own, as Open... does. A
dropped <b>.kzcad</b> project opens; a dropped <b>PDF</b> is brought into the sheet shown (see
Import PDF into this sheet...). (Import DXF or DWG into this sheet... keeps the drawing's own
coordinates instead.)</li>
<li><b>AutoCAD DWG files</b> (AutoCAD R13 to 2018 format, which covers every AutoCAD version
since 2018 too) open and import directly, with nothing to install. KanzonasCAD reads them
object by object (with ezdwg, free and open source, decoding the file): every block keeps its
base point and each copy its own place, scale and rotation, block attributes show their
values (invisible ones stay hidden), dimensions come with their values, layers keep their
names, colors and line types, texts their styles (a bold or italic font comes in bold or
italic), dashed lines their dashes, and pictures come in from their files beside the drawing.
Tables, multileaders and arc dimensions in a DWG can't be read yet
(ezdwg doesn't decode them; the same drawing saved as DXF brings them in), nor 3D solids and
regions; the message after opening names what was left out. If this reader fails on a
file, KanzonasCAD tries the older way (ezdwg's own conversion to DXF, which loses blocks'
scale and attributes; the command line says so), then the free <b>ODA File Converter</b> when
it is installed; otherwise it tells you why, and saving the drawing as DXF in the program that
made it always works.</li>
</ul>
<h3 id="export-to-dxf">Export to DXF</h3>
<ul>
<li><b>Export this sheet to DXF...</b> and <b>Export all sheets to DXF...</b>: AutoCAD 2013 DXF
in inches, one file per sheet, border and title block on layer BORDER. Each symbol and footprint
goes out as an AutoCAD <b>block</b> (defined once, placed wherever it is used, turned, scaled
and flipped as it is), with its tag, description, maker, catalog number, location and ratings
as <b>attributes</b>: those shown on the sheet where KanzonasCAD shows them, the others hidden,
so AutoCAD's attribute editor and data extraction find all of them. Layers keep their names
(but see Layer names AutoCAD refuses, below) and colors; wires go out as polylines on their
layers. AutoCAD opens the DXF and can save it as a
DWG (or see Export to DWG, below). A flipped symbol's own texts (the TR of a timer coil, a module's point names) stay
readable in AutoCAD: AutoCAD would draw the texts inside a flipped block backwards, so in a
block placed flipped they go out as locked attributes (KZTEXT1...) placed on each copy as
KanzonasCAD draws them. A DXF exported this way opens again in KanzonasCAD with the same
symbols, pins and attributes. To have everything broken into plain lines and texts instead, as before version
0.20, untick <b>Export DXF with symbols and footprints as blocks</b> in Edit &gt; Options...,
General.</li>
<li><b>Layer names AutoCAD refuses:</b> a layer name can't hold <code>&lt; &gt; / \\ " : ; ? * = `</code>
in a DXF or DWG, so a layer named with one goes out with <b>_</b> in its place (480V BLK-3/0 becomes
480V BLK-3_0), its objects with it, and with a number added if that name is taken (A_B_2). The
project keeps the name you gave it.</li>
</ul>
<h3 id="export-to-dwg">Export to DWG</h3>
<ul>
<li><b>Export this sheet to DWG...</b> and <b>Export all sheets to DWG...</b> (File menu, and
Output &gt; Export on the ribbon) write the same drawing Export to DXF does, as an AutoCAD
DWG, one file per sheet.</li>
<li><b>What goes in:</b> symbols and footprints as blocks with their attributes, layers with
their names, wires, wire numbers, cross-references, hatches, notes with their bold and italic
words, dashed lines, and the border and title block.</li>
<li><b>Blocks or plain lines:</b> <b>Export DXF with symbols and footprints as blocks</b> in
Edit &gt; Options..., General, applies here too: unticked, they are broken into lines and
texts.</li>
<li><b>Pictures</b> on the sheet are written as files of their own beside the DWG, as with
DXF.</li>
<li><b>AutoCAD 2000 format</b>, which every AutoCAD since opens. That format has AutoCAD's 255 numbered colors and
no others, so a color that isn't one of them goes out as the nearest of them: KanzonasCAD's
red for wires, #FF3030, becomes #FF3F00. The status bar says how many colors that was.</li>
<li><b>Groups</b> don't go into a DWG: their objects go out one by one, and a box says how
many groups that was (export to DXF to keep them).</li>
<li><b>Opening it again:</b> a DWG exported this way opens in KanzonasCAD with the same objects
a DXF of the same sheet gives: the same symbols, pins, tags and attributes, texts in their styles, dashes and
hatches.</li>
</ul>
<h3 id="backups-and-autosave">Backups and autosave</h3>
<ul>
<li><b>Backups</b>: each Save first keeps the version before it in a folder beside the project,
"<i>name</i> backups", stamped with the date and time (the newest 10 are kept, or as many as
Edit &gt; Options..., Files, says; none turns backups off). <b>Open backups
folder</b> opens it; to go back to one, open it like any project and Save as.</li>
<li><b>Autosave</b>: every 5 minutes (Options, Files, changes it or turns it off), projects with unsaved changes are copied to a recovery
folder (never over your own file, nor over a read-only project's; in the portable version,
<code>data\\recovery</code> beside
the program). If KanzonasCAD doesn't close normally (a crash, a power
cut), it offers to recover them the next time it starts.</li>
<li><b>A save that fails</b> (a full disk, a crash part way) leaves the project's file as it
was, with no half-written copy beside it or among its backups; if KanzonasCAD is still
running, it says why.</li>
<li><b>A damaged autosave copy</b> (cut off by a crash or a full disk) is named when it can't be
recovered, and kept with <code>.damaged</code> added to its name, so it isn't offered again.
The project's own file and its backups are untouched: open the file, or the newest backup.</li>
<li><b>Crash log</b>: if KanzonasCAD closes unexpectedly, the next time it starts it says so
and names the file that records what it was doing (<code>crash-last.log</code> in its data
folder: on Windows %APPDATA%\\KanzonasCAD\\KanzonasCAD, ~/.local/share/KanzonasCAD/KanzonasCAD
on Linux, the <b>data</b> folder in the portable version). An error it didn't expect is
shown in a message naming its log, and the program keeps running. The log stays on your
computer: KanzonasCAD never sends it anywhere. It holds the program's version, your Python and
system versions, and for each error where in KanzonasCAD's own code it happened and the
error's message, which can name a file you opened or saved, with its folder, and the folder
KanzonasCAD runs from, which can include your user name, or a text from your drawing (a tag,
say); look it over before you send it. To report it, open a new issue at
github.com/keithlyding/KanzonasCAD/issues, say what you were doing and attach the file, to help
get it fixed.</li>
</ul>
<h3 id="export-to-pdf">Export to PDF</h3>
<ul>
<li><b>Export to PDF...</b>: every sheet at its real size, vector lines. Its window asks for
the file's name and, in <b>Save as type</b>, <b>PDF in black and white</b> (everything printed
black on white) or <b>PDF in color</b> (each layer in its color on white paper). Layers that
are hidden or not printed are left out (see Layers). The pick is
remembered for the next export (it is also Export to PDF in the layers' colors in Edit &gt;
Options..., General). Each cross-reference in the PDF is a link: click one in your PDF
reader and it goes to the page of the sheet it names, zoomed in on what it names, with its
neighbors in view. The line under a coil leads to that contact, the place under a contact to
its coil, a source or destination arrow's "2046 / 7-A2" to its other half, an off-sheet
connector's place to the connector there (one link per place where it lists several). A
frozen sheet's reference that is out of date leads to the zone it says (one saying "2-?", a
place outside the zones, to the middle of sheet 2). A reference to a sheet
that isn't in the PDF has no link. (The links need the pypdf library, part of the installed
and portable programs; run from source without it, the PDF is written without links and the
command line says so.)</li>
<li><b>Text in the PDF</b>: the sheets' words are written as text in an embedded font, not as
drawn letter shapes, so you can search the PDF (Ctrl+F in your PDF reader: a wire number,
a tag) and copy text out of it, and the file is about a third of the size. Printing still
draws the letters as shapes.</li>
<li><b>Blocks written once</b>: a footprint or symbol used many times has its lines written into
the PDF once, and each copy refers to them, so a panel of a hundred terminal blocks and
twenty drives makes a file a fraction of the size. Only where it makes the file smaller:
small blocks used a few times are written out copy by copy, as are blocks with dashed lines
or pieces in colors or on layers of their own. The pages look the same either way, and a PDF
reader shows and prints them as before. (Run from source without the pypdf library, every
copy is written out.)</li>
<li><b>When a file can't be written</b> (any export: PDF, DXF, DWG, a report saved as CSV or Excel,
the pull list, Print into a PDF file): a message says so and why. Most often the file is open
in another program: Adobe Acrobat or Reader, or Excel, keeps a file it shows locked on Windows,
so it can't be written over. Close it there and export again, or choose another name. The file
that was there is left as it was (a PDF is written beside it first, then put in its place), so
an old PDF never passes for the new one.</li>
</ul>

<h3 id="project-open-elsewhere">Opening a project someone else has open</h3>
<p>While a project is open for editing,
KanzonasCAD keeps a small lock note beside it: a hidden file named <code>.~lock.</code><i>file
name</i><code>#</code> (for Plant.kzcad, <code>.~lock.Plant.kzcad#</code>; the same name on
Windows, where it has the hidden attribute, and on Linux, where the dot hides it). It says who
has it open (user name, computer, the program's process and version, and since when), and goes
when the project closes: its tab or window closed, Exit, or Update now closing KanzonasCAD.
Save as... moves it to the new file. Opening a project that someone else has open (on another
computer, or another KanzonasCAD window on this one) asks first: "<i>Plant.kzcad</i> is open
on <i>computer</i> by <i>user</i> since <i>time</i>.", with three buttons:</p>
<ul>
<li><b>Open read-only</b> (the default): the project opens with "(read-only)" in its tab and
the window's title. Everything works: looking, printing, exporting, copying out of it, and
even changing it to try something out, as AutoCAD does with a read-only drawing. Only saving
over the file is refused: Save and Ctrl+S say "read-only: use Save As..." on the command line.
<b>Save as...</b> makes a copy of your own (it suggests "<i>name</i> (copy)"), which you can
then edit and save, and which is locked for you. Closing a read-only project with changes
offers Save as... for them. Its autosave copy goes to the recovery folder under a name of its
own, never over the file or the other person's autosave copy; recovered after a crash, it comes
back as an unsaved project.</li>
<li><b>Open anyway</b>: after a warning that both copies could save over each other's changes,
it opens for editing and the lock note becomes yours. If the other copy then saves, it is
warned that someone opened the file anyway, and can choose not to.</li>
<li><b>Cancel</b>: it doesn't open.</li>
</ul>
<p><b>Reopen for editing</b> (File menu) opens a read-only project again for editing once the
other copy has closed it: the file as it is saved now (changes you made read-only are lost, and
it asks first). While the other copy still has it, it says so on the command line.</p>
<p>A lock note left by a KanzonasCAD on this computer that is no longer running (a crash, a power
cut) is taken over without asking; one from another computer can't be checked from here, so
it asks, and Open anyway takes it. Two people opening the same project on a network share at
the same moment can't both get it: the note is made in one step that fails when one is
already there. A project in a folder where the note can't be written (a read-only share, no
permission), or whose file is read-only, opens read-only and the command line says why.
Opening a project already open in this KanzonasCAD window goes to its tab, as before.</p>

<h2 id="printing">Printing</h2>
<p><b>Print...</b> (File menu, Ctrl+P, the Output tab, or right-click in the Sheets panel)
opens the Print window. The <b>preview</b> on its right shows the page as it will print (the
dashed line is the edge the printer can print to), and is drawn again as you change anything;
<b>&lt;</b> and <b>&gt;</b> go through the pages. <b>Full preview...</b> shows them all
bigger. Layers that are hidden, or whose Print is off in <b>Layers...</b>, aren't printed (see
Layers).</p>
<ul>
<li><b>Printer</b>: the printers your computer has, and <b>PDF file</b> (it asks for the
file's name when you click Print). It starts with the printer you printed on last.
<b>Paper</b> lists the sizes the printer takes, starting with the one you printed on last
with that printer (else the printer's own, unless that is a custom size, else Letter);
<b>Copies</b> how many of each. Some printers draw on a page of another size than the paper
chosen and enlarge it onto the paper (a Ricoh given 11" x 17", for example); the drawing is
fit to the page the printer really draws on, so it prints as the preview shows.</li>
<li><b>Orientation</b>: <b>Automatic</b> (to start) turns each sheet a quarter turn when that
prints it bigger (an ANSI B sheet on letter paper prints sideways, its title block at the top
right, as a printer's Landscape does); <b>Portrait</b> and <b>Landscape</b> set the page's way
and never turn the drawing.</li>
<li><b>What to print</b>: <b>Whole sheet</b> (to start: the border, title block and drawing);
<b>Extents</b>, everything drawn, cross-references and wire numbers too, without the empty
paper around it; <b>Display</b>, what the drawing window shows now; <b>Window</b>, two corners
you pick: choosing it hides the Print window, you pick the corners on the drawing (snaps
work; Esc goes back without one), and the Print window comes back. <b>Pick window &lt;</b>
picks again. Display and Window print the sheet shown. To print only part of a sheet (a
few devices, one rung), use Window, as in AutoCAD. A border or title block turned off
(Project or Sheet properties) isn't printed.</li>
<li><b>Sheets</b>: <b>This sheet</b> (the one shown), <b>All sheets</b>, or <b>These
sheets</b>, ticked in the list (<b>Tick all</b>, <b>Tick none</b>). With several sheets
selected in the Sheets panel (Ctrl+click, Shift+click), the window starts with those ticked.
They print in the project's order, one sheet a page; the Print button says how many.</li>
<li><b>Fit to paper</b> (to start): what is printed as big as the paper holds. A panel sheet
prints at its scale, shrunk to the paper. Lines stay as thin on paper whatever the
shrinking.</li>
<li><b>Actual size</b>: as on the sheet's own paper (a 1:4 panel sheet at 1:4), centered on
the page; past the printer's paper is cut off at the page's edges (its middle shows).</li>
<li><b>Black on white</b> (to start), as Export to PDF; untick it to print the layers'
colors.</li>
</ul>
<p>The Print window starts as you last printed: the printer, its paper, Fit to paper or Actual
size, and Black on white or the layers' colors.</p>
<p>When a scaled sheet's drawing doesn't fit on it (the status bar's <b>doesn't fit</b>),
printing the whole sheet asks first, as Export to PDF does. The question names each sheet that
doesn't fit by its number and title, says whether its drawing runs past the border or over the
title block, and names what does (a symbol by its tag, a text by what it says, up to five a
sheet). <b>Print anyway</b> prints; <b>Go back</b> opens the Print window again as you left it;
<b>Show them</b> goes to the first of those sheets with everything on it in view and what
doesn't fit selected (the command line lists it), so you can move it or use Fit. {{Print
date}} in the title block is when you printed.</p>
<p><b>Changed since the last print</b>: Print and Export to PDF remember the drawing as it was
printed (a whole-sheet print, or any PDF made). When it has changed since and its revision is
still the one printed, they ask first:</p>
<ul>
<li><b>Update and print</b> (or <b>Update and export</b>): sets the revision number and its
date, filled with the next revision (2 becomes 3, B becomes C) and today, as you leave them, in
one step that Undo takes back.</li>
<li><b>With a revision history</b>: Update adds a row to it instead, with the description you
type.</li>
<li><b>Print as it is</b> (or <b>Export as it is</b>): prints without changing them.
<b>Cancel</b> prints nothing.</li>
<li><b>Not asked</b>: a drawing never printed, or one whose revision you changed yourself
since.</li>
<li><b>The record</b>: kept in the project, so the project counts as changed after printing
until you save it.</li>
</ul>
<p><b>A new revision highlighted</b>: the first time a sheet is printed on paper at a new
revision, the cell of its title block that shows the revision ({{Revision}}) is filled with a
highlighter color, so the people using the drawing can see at a glance that it is the new
one.</p>
<ul>
<li><b>Five colors in turn</b>: yellow, green, pink, blue and orange, the next one for each
new revision, then yellow again. Every sheet at the same revision gets the same color.</li>
<li><b>Only the first print</b>: later prints of that revision aren't highlighted, until the
revision changes again. A sheet you haven't printed yet at the new revision is still
highlighted the first time you print it.</li>
<li><b>Paper only</b>: a PDF file (Export to PDF..., or Print... with PDF file as the printer) is never
highlighted and doesn't count as the first print.</li>
<li><b>In color</b>: the highlight prints in color even with Black on white.</li>
<li><b>Whole sheet only</b>: What to print set to Extents, Display or Window doesn't
highlight, nor count as the first print.</li>
<li><b>On or off per project</b>: Project properties, General tab, <b>Highlight a new
revision on its first print</b>. It is on for every project.</li>
<li><b>Projects printed before 0.38.2</b>: their sheets count as printed at the revision
printed then.</li>
<li><b>In the preview</b>: the Print window's preview shows the highlight.</li>
</ul>

<h2 id="windows-and-two-screens">Windows and two screens</h2>
<p>Any sheet can have a window of its own, to put on another screen: the schematic on one
screen and the panel layout on the other, say.</p>
<ul>
<li><b>Open this sheet in a new window</b> (Window menu, Ctrl+Shift+N, the View tab's
<b>New window</b>): a new window on the same project, showing the sheet you are on (right-click
a sheet in the Sheets panel and <b>Open in a new window</b> for another one). With two screens
it opens filling the other one; drag it wherever you like.</li>
<li>Both windows work on <b>the same project</b>: what you draw in one is in the other at once,
<b>Undo</b> and <b>Redo</b> in either take back or redo the last change made in any of them,
and <b>Save</b> saves the project once for both. Each window has its own ribbon, command line,
Sheets panel and selection, and shows the sheet you pick in it.</li>
<li><b>Move this project to a new window</b> (Window menu, the View tab's <b>Move to
window</b>) moves the tab to a window of its own. Dragging a project tab away from the tabs and
letting go does the same, where you let go; let go over another KanzonasCAD window to move the
tab into it.</li>
<li><b>Close this window</b> (Window menu) closes that window; closing a window, or a tab, only
asks to save a project when no other window shows it. Closing the first window (the one
KanzonasCAD started with) closes the others too.</li>
<li>Settings (Black drawing area, the object snaps, Drafting settings) apply in every
window.</li>
</ul>

<h2 id="project-templates">Project templates</h2>
<p>A <b>template</b> is an ordinary project that new projects start from: everything in it
comes along, so set it up once. Its settings (Project properties), layers and their colors
(wire colors too), the title block drawing and its field values (Drawn by, say), the zones, and
its <b>sheets with what is drawn on them</b> (a cover sheet, a legend, a ladder ready to wire,
a panel sheet with its scale set). What you leave out of it isn't there: delete a sheet from
the template and new projects don't have it; leave Customer blank and it starts blank.</p>
<ul>
<li><b>Save as template...</b> (File menu) saves the open project as a template, in the
<b>Templates</b> folder of your library (a shared library can share them), then asks whether
every new project should start from it. The project you saved stays as it was.</li>
<li><b>New project</b> (Ctrl+N) starts from that default template; with none chosen, from
KanzonasCAD's own settings.</li>
<li><b>New project from template...</b> (File menu) starts one from any template you pick
(one per customer, say).</li>
<li>A new project from a template is untitled: Save asks where to put it, and the template file
is never changed by it. To change a template, open it like any project, change it and Save.</li>
<li><b>Layers into a project you have already</b>: <b>Import...</b> in Layers... (or in
Project properties, Wire layers) brings in the layers of a template or any other project,
those you tick (see Layers...).</li>
<li><b>Edit &gt; Options...</b>, Files, shows which template new projects start from;
<b>Built-in</b> goes back to KanzonasCAD's own settings.</li>
</ul>

<h2 id="options">Options</h2>
<p><b>Options...</b> (Edit menu) holds what belongs to you and this computer, for every project
(<b>Project properties</b> holds what belongs to one project):</p>
<ul>
<li><b>General</b>: the theme (Light, Dark, Same as system), the black drawing area,
checking for updates automatically, and <b>Open the files that were open when KanzonasCAD
last closed</b> (off to start): on, KanzonasCAD starts with the saved projects that were open
when you last closed it (all its windows' tabs, as tabs of one window; not when another
KanzonasCAD is already running, which has them).</li>
<li><b>Files</b>: the library folder, the template for new projects (Browse..., or Built-in),
how many backups to keep of each project (None turns them off), and how often unsaved work is
autosaved (Off turns it off).</li>
<li><b>Drafting</b>: the same settings as <b>Drafting settings...</b> (View menu): snap and grid
spacing, the crosshair, the running object snaps and polar tracking angles.</li>
</ul>

<h2 id="help">Help</h2>
<p><b>User manual</b> (F1) opens this manual in a window of its own: keep it open beside your
drawing, or on another screen, while you work (F1 again brings it to the front).</p>
<ul>
<li><b>Contents</b>, on the left: the chapters, numbered, each with its topics under it (7.1,
7.2...). Click one to go there; the one you are reading stays marked as you scroll. The page
shows one chapter at a time, with links to the chapters before and after it at its end, and
<b>Previous chapter</b> and <b>Next chapter</b> at the foot of the window.</li>
<li><b>Search</b>, at the top (Ctrl+F), looks through every chapter as you type, from the
second letter (Enter searches for a single letter), ignoring capitals and accents: the whole phrase first, otherwise paragraphs with all the words. A word
or phrase typed in quotes ("arc", "fit page") is found as whole words only: "arc" finds Arc but
not search or arcs (words outside quotes are found inside others too). The
places found replace the contents on the left (the first 200, then how many more; click one
to go there), every place in the chapter shown is marked, and Enter or F3 goes to the next one,
Shift+Enter or Shift+F3 to the one before ("3 of 17"), from chapter to chapter, through every
place found.</li>
<li><b>Maximize:</b> the window has minimize and maximize buttons, like any other.</li>
<li><b>Back</b> and <b>Forward</b> (Alt+Left, Alt+Right) go through the places you visited.</li>
<li><b>Text size:</b> <b>A&minus;</b> and <b>A+</b> (Ctrl+minus, Ctrl+plus, or Ctrl and the
mouse wheel) make the text smaller or larger. It starts at 12 points and is remembered.</li>
<li><b>All commands</b>, the last chapter, lists every command: the command line's, with their
short names, then each menu's, with its shortcut and what it does. It is made from the menus
when the manual opens, so it always matches them.</li>
<li>A <b>?</b> button in a window (Block properties, say) opens the manual at its topic.</li>
</ul>
<p><b>Save the user manual as PDF...</b> (Help menu) saves the whole manual as a PDF, to read
or print away from the program.
<b>About KanzonasCAD</b> shows the logo, the version, the license and where the source code is.
KanzonasCAD is free to use, at home or at work, under the PolyForm Shield License 1.0.0
(LICENSE.txt in the program's folder). Versions 0.20 and earlier were released under the MIT
License.</p>

<h2 id="updates">Updates</h2>
<p>KanzonasCAD asks GitHub for new versions by itself only the first time you open it each day,
and at 8 AM (your computer's time) if it is open then; never at any other time. Opened first
at 7:30, it checks at 7:30 and at 8:00; first at 9:00, only then. Left open for days, it checks
each morning at 8; asleep at 8, soon after the computer wakes. It asks only GitHub's list of
KanzonasCAD releases, sending nothing but its version (GitHub also sees your computer's
internet address, as for anyone opening its releases page). When there is nothing new, nothing
shows. When it can't reach GitHub (no connection, GitHub didn't answer or sent something
unexpected, or GitHub's limit for your network was reached), the status bar says so, for
example <b>Couldn't check for updates: no connection to GitHub.</b>, with <b>Try again</b>
and <b>Close</b>; you can keep working, and it goes away once a check gets through. It never
tries again by itself. When there is a new version, a notice at the bottom of the window
(the status bar) says <b>KanzonasCAD 0.23 is available</b> (you have 0.22), with five buttons:
<b>What's new</b> (what changed since your version), <b>Update now</b> (updates this copy; not
there when it can't update itself), <b>Download</b> (opens the release page in your browser),
<b>Skip this version</b> (you're not told about it again; a newer one still shows) and
<b>Later</b>. Nothing pops up, and nothing is downloaded or installed until you click a
button.</p>
<p><b>Check for updates...</b> (Help menu), or What's new, opens the update box: what's new
since your version, the notes of every version newer than yours, newest first (a version
without notes has a link to its release page), what Update now does for your copy, and the
buttons <b>Update now</b>, <b>Download</b> and <b>Later</b>. With nothing newer, a box says
<b>You have the latest version</b>; if GitHub can't be reached, it says why.</p>
<p>While Update now downloads, a window says <b>Downloading the new KanzonasCAD...</b> with a
progress bar; <b>Cancel</b> stops the download. If the download fails (or doesn't match the
release), a warning says why, and you can still download the new version from the release
page. Before KanzonasCAD closes for the update, every other KanzonasCAD you have running closes
first, as Quit would (each asks to save its changes); if you cancel in one, it stays open and
the update stops until you close it. With <b>Open the files that were open...</b> on
(Options), the new version opens the files all of them had open. If the setup ran but
KanzonasCAD is still the old version when it starts again, a warning says the update didn't
finish and offers to run the setup again, which shows what's in the way.</p>
<ul>
<li>Run from source (the README's way): Update now gets the new version (git pull) and what it
needs, closes KanzonasCAD and starts it again. If a step fails, a warning says which, with its
messages under Show Details.</li>
<li>Installed with the setup (KanzonasCAD-v&lt;version&gt;-setup.exe): Update now downloads
the new setup, uses it only if it matches the release exactly (its sha256), closes
KanzonasCAD and installs the new version over this one; KanzonasCAD starts again when it's
done. No administrator rights are needed for a copy installed for you; a copy installed for
all users updates for all users too, and Windows asks for administrator rights first.</li>
<li>The Windows zip (unzipped by hand): Update now downloads the new zip, checks it the same
way, closes KanzonasCAD, replaces the program files in this folder and starts it again.</li>
<li>The portable version: Update now downloads the new portable zip, checks it the same way,
closes KanzonasCAD, replaces the program files in this folder and starts it again; the data
folder (settings, library, recovery copies) is kept. Or close KanzonasCAD and unzip the new
download over the same folder, replacing the files.</li>
<li>The PortableApps.com version: the PortableApps.com Platform updates it; there is no Update
now, and Download opens the release page.</li>
<li>The Linux AppImage: Update now downloads the new KanzonasCAD-x86_64.AppImage, checks it the
same way, puts it in place of the old file (same name and place), closes KanzonasCAD and starts
the new version. If you keep a project open, the new version starts the next time you open
KanzonasCAD. If the AppImage is in a folder you can't change, the release page opens instead:
download the new file and replace the old one yourself. The Linux folder (tar.gz) has no
Update now: Download opens the release page.</li>
<li>Either way you're asked to save any changes first, and your projects and library are never
touched.</li>
</ul>
<p><b>Check for updates...</b> (Help menu) checks now. <b>Check for updates automatically</b>
turns the automatic checks on or off (off, nothing is asked and nothing is said).</p>
<h2 id="shortcuts">Keyboard shortcuts</h2>
<table border="1" cellpadding="3" cellspacing="0">
<tr><td>F1</td><td>User manual</td></tr>
<tr><td>F3</td><td>Object snap on/off</td></tr>
<tr><td>F7</td><td>Grid display on/off</td></tr>
<tr><td>F8</td><td>Ortho mode on/off</td></tr>
<tr><td>F9</td><td>Snap to grid on/off</td></tr>
<tr><td>F10</td><td>Polar tracking on/off</td></tr>
<tr><td>Ctrl+9</td><td>Command line on/off</td></tr>
<tr><td>Ctrl+1</td><td>Properties: opens the Properties panel (or brings it to the front; it
never closes it) with what is selected</td></tr>
<tr><td>Ctrl+E</td><td>{trace}: opens the {trace} panel (or brings it to the front; it never
closes it) with every place the selected device, wire or PLC point is used; Enter or a
double-click on a row goes there</td></tr>
<tr><td>Ctrl+F1</td><td>Collapse ribbon</td></tr>
<tr><td>Enter / Space</td><td>Finish a step; repeat the last command (Insert: the same
symbol; Insert circuit: the same circuit; Insert UDT: the same UDT, with the same choices)</td></tr>
<tr><td>Esc</td><td>Cancel the command; clear the selection (anywhere in the window)</td></tr>
<tr><td>Ctrl+Enter</td><td>In a window that asks something: OK (even from a box of several
lines, where Enter starts a new line)</td></tr>
<tr><td>Ctrl+B / Ctrl+I</td><td>In a multi-line note's edit box on the drawing: bold or italic
on the words chosen</td></tr>
<tr><td>Typing</td><td>Goes to the command line unless a box that takes text has the
focus</td></tr>
<tr><td>Right-click</td><td>In a command: Enter (Bus: a menu of its options, Enter first); with
none: the drawing's menu</td></tr>
<tr><td>Delete</td><td>Erase the selection</td></tr>
<tr><td>Ctrl+Shift+A</td><td>Pick groups whole on/off (a click on an object of a group picks
the group, or the object alone)</td></tr>
<tr><td>Ctrl+arrows / Ctrl+Shift+arrows</td><td>Move the selection one snap step / a tenth of one</td></tr>
<tr><td>Ctrl+N / Ctrl+O / Ctrl+S / Ctrl+Shift+S</td><td>New / Open / Save / Save as</td></tr>
<tr><td>Ctrl+W / Ctrl+Q</td><td>Close project / Exit</td></tr>
<tr><td>Ctrl+P</td><td>Print...</td></tr>
<tr><td>Ctrl+Shift+N</td><td>Open this sheet in a new window</td></tr>
<tr><td>Ctrl+Tab / Ctrl+Shift+Tab</td><td>Next / previous sheet in page order (round from
the last to the first)</td></tr>
<tr><td>Ctrl+` / Ctrl+Shift+`</td><td>The sheet you were last on; hold Ctrl and tap ` for the
ones before it (Shift+` back)</td></tr>
<tr><td>Ctrl+Z / Ctrl+Y</td><td>Undo / Redo</td></tr>
<tr><td>Ctrl+X / Ctrl+C / Ctrl+V / Ctrl+A</td><td>Cut / Copy / Paste / Select all</td></tr>
<tr><td>Ctrl+Shift+E / Ctrl+0 / Ctrl+= / Ctrl+-</td><td>Zoom extents / sheet / in / out</td></tr>
<tr><td>Ctrl+Shift+Plus / Ctrl+Shift+Minus</td><td>Rotate sheet clockwise / counterclockwise</td></tr>
</table>

"""


def html():
    """The manual's HTML: a chapter for each <h2 id>, a topic for each <h3 id> (the Kanzonas
    help window, help_window.py, numbers them when shown)."""
    return _HTML.format(version=__version__, trace=TRACE)


def chapters():
    """[(level, title, id, its text)]: the manual's chapters (2) and their topics (3), in
    order, each with the plain text under it up to the next heading."""
    import re
    text = html()
    heads = list(re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h[23]>', text, re.S))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = re.sub(r"<[^>]+>", " ", text[m.end():end])
        title = re.sub(r"<[^>]+>", "", m.group(3)).replace("&amp;", "&")
        out.append((int(m.group(1)), title, m.group(2), _unescape(body)))
    return out


def _unescape(s):
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").replace(
        "&quot;", '"')


def plain_text():
    import re
    return re.sub(r"<[^>]+>", " ", html()).replace("&lt;", "<").replace("&gt;", ">")
