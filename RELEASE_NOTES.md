# Release notes

Short, plain-language notes for each version. The full details are in
[CHANGELOG.md](CHANGELOG.md).

Every version gets a section `## <version>` (a few lines under **New** and **Fixed**). The
build fails without them.

## 0.41.5

**Fixed**
- Two of KanzonasCAD's automatic tests corrected (the program works as before): one
  failed on a slow test computer, the other expected the wrong name for an arrow on a
  tapped wire.

## 0.41.4

**Fixed**
- Security: pypdf, the library Export to PDF uses for its cross-reference links, is
  updated to 7.4.2, with fixes for crafted PDF files that could use a lot of memory.

## 0.41.3

**Fixed**
- Import... in Layer properties (and in Wire layers) works again: it failed each time it was
  pressed.
- A window closed is let go of: each window opened with Open this sheet in a new window and
  closed stayed in memory until KanzonasCAD was closed.
- A project file damaged so that an object has no layer name opens with that object on its
  usual layer, and draws and exports.

## 0.41.2

**Fixed**
- A shared library's changes made elsewhere are seen promptly however many windows have been
  opened and closed, and on Linux even when other programs are watching many folders.

## 0.41.1

**New**
- Length fields take millimeters: type `5mm` or `0.5cm` in Drafting settings' grid and
  snap spacing, or in any length field in the windows and in Properties. A 5 mm grid stays
  on millimeters across the sheet.

## 0.41

**New**
- Export to DWG: File > Export this sheet to DWG... and Export all sheets to DWG... write
  AutoCAD drawings directly, with symbols as blocks and their attributes, layers, wires,
  hatches, notes and pictures. They are in AutoCAD 2000 format, which every AutoCAD since
  opens. Colors outside AutoCAD's 255 are written as the nearest of them, and groups come out
  ungrouped.

**Fixed**
- Opening a DWG now keeps text styles (bold and italic), dashed line types, pictures, block
  descriptions and the color of hatches (solid and patterned).
- Dragging a run of wire sideways where wires lie on top of each other gives the same result
  every time: refused when a terminal or pin further along holds it.
- A wire number typed as a cross-reference puts its arrow on that wire's open end, not on
  another sheet's wire of the circuit.

## 0.40.3

**New**
- Importing a DXF or DWG tells you which hatch patterns were simplified, by name. KanzonasCAD
  draws a pattern as one set of solid lines, so a pattern such as BRICK comes in plainer than
  it was.

**Fixed**
- A save that fails (a full disk, a crash part way) no longer leaves a half-written file beside
  your project or a cut-off copy among its backups. Your project's file stays as it was.
- A damaged autosave copy is named and set aside instead of being offered at every start-up,
  and can no longer stop the recovery of the others.

## 0.40.2

**New**
- A library shared with your team (OneDrive, SharePoint, a network folder): a symbol, footprint
  or part someone else saves shows in the Library panel while KanzonasCAD is open, with no
  restart. If a project you have open uses a block that changed, the command line says so;
  Update blocks from library brings it in when you are ready.
- Opening a project tells you which of its blocks differ from the library's.

## 0.40.1

**Fixed**
- Typing a new Cable on two markers of one conductor that weren't paired (one named, one not) no longer
  gives the unnamed one a name: they stay as they were.

## 0.40

**New**
- Torque specs: a part in your library can carry the torque its terminals are tightened to,
  a value or a range for each set of terminals, with a note for a wire size or ferrule. Type
  it in N·m or lb-in and the other fills itself in; both are always shown.
- Devices placed or assigned with the part get its specs. Change them on one device in its
  attributes window without changing the part, and Use the part's puts them back.
- Torque specifications... (Reports menu) lists every part's specs with its devices' tags,
  saves it as CSV or Excel, and Report sheet... draws it on sheets of the project.

**Fixed**
- Typing a new Cable on markers of a cable name two cables share renames only the markers on
  that sheet, as renaming its jacket does, not the other cable's markers on other sheets.
- A sheet you weren't looking at, changed (by renumbering, for one) and then printed or saved
  as PDF, is drawn with its changes when you go to it, not as it was before them.
- A DIN rail drawn behind parts is drawn again whenever a part over it moves.
- Changing anything else in a terminal's attributes window keeps its tag and number as they
  are: a tag such as TB908-4 is read as strip and number only when you type it.
- Words in a note chosen across a line's end, all bold (or italic), are made plain by Ctrl+B
  (or Ctrl+I), not left as they were.
- Typing a new Cable on a cable's markers no longer gives a name to a loose marker left with
  none.

## 0.39.8

**New**
- DIN rail is hidden behind the parts on it, on the screen, on prints and in PDFs, with no
  wipeouts to draw or forget. Air gaps on a layer that doesn't print don't hide it. Double-click
  a rail and clear Hidden behind parts to draw it whole; rails drawn before this version stay
  whole until you tick it.

**Fixed**
- Dashed lines and wires on a dashed layer are drawn again with the right dashes when you
  change the sheet's scale.
## 0.39.7

**New**
- Edit part...: in the library's Parts tab, select a part and click Edit part..., or
  right-click it, to change its catalog number, description, symbol, footprint or extra parts.

## 0.39.6

**New**
- Smaller PDFs: a footprint or symbol used many times has its lines written into the PDF once,
  each copy referring to them. A panel of a hundred terminal blocks and twenty drives makes a
  file a fraction of the size; the pages look the same.

## 0.39.5

**New**
- Bold and italic words in a note: double-click the note, choose the words and press Ctrl+B or
  Ctrl+I (or click B or I over the box). They stay bold or italic when you edit the text
  around them, and go to and come from DXF as AutoCAD writes them.

**Fixed**
- Braces typed in a note are no longer lost when it goes out to DXF and back.

## 0.39.4

**Fixed**
- End plates and end stops placed before 0.39.3 lose their strip's tag and terminal number when
  the project is opened (one step Undo takes back). Their own part numbers stay.

## 0.39.3

**Fixed**
- End plates and end stops no longer count as terminals: they take no terminal number on a
  strip, aren't asked for one when placed, and Check project doesn't treat them as devices.

## 0.39.2

**Fixed**
- An attribute line you drag stays exactly where you drop it, also on sheets at big scales
  such as 1:100 (it could jump far away).
- A Fan in/out marker with no name of its own no longer takes a name like CABLE5-3 when its
  jacket is renamed.

## 0.39.1

**Fixed**
- A symbol's attribute lines drawn one under another (a motor's horsepower, voltage and
  amps) no longer print over each other on a sheet at 1:2 or other scales: they spread apart
  as their text grows, the line nearest the symbol staying where it is.
- Fan in/out markers whose lines go into a cable's jacket now always carry that jacket's
  cable: markers copied from another cable take its name at once, and typing a marker's Cable
  renames the whole cable. Older projects with markers in the wrong jacket are put right when
  opened.
- Symbols brought in with a DXF or DWG keep their tags and attributes the size they were
  drawn when a sheet's scale changes, as their texts do, and opening a project no longer
  offers to resize them.

## 0.39

**New**
- Extra parts (Add part): a device's attributes window (double-click it) has a table of the
  parts bought with it that its symbol doesn't draw, such as a disconnect's 4th pole, handle,
  shaft, terminal shields and fuses. Each goes on the bill of materials under the device's
  tag, with its quantity.
- Tick Footprint for a part drawn on the panel. Insert offers the device when you place a
  footprint of that catalog number, or type the device's tag; the footprint shows the
  device's tag. Check project lists a ticked part with no footprint yet, and a footprint
  whose part was taken off.
- A library part has the same table, so a disconnect part brings its extra parts with it.

**Fixed**
- Locking the number of a distribution block's output (1103A) or a tap (1103-1) no longer
  renumbers the wire feeding it and takes the lock off.
- A contact block or extra part on the bill of materials now says "for" the device's catalog
  number when that number is on the device's panel footprint only (it said "for E-Stop", the
  description, beside the device's own 800T line).
- A wire gauge label too long for the room beside its wire (on a sheet whose text is sized
  for a bigger scale) is now moved onto the sheet instead of running off its edge.
- Fit now counts a text set to keep its printed size in a project whose text keeps its size
  in the drawing: such a text grew at the new scale and could run past the border.
- Report sheet now says how many pages the report took once the pages after it were
  renumbered (it could say 7 for a list drawn on 10).
- Two wires of different sizes drawn exactly over each other each keep their own gauge
  label: both labels named the same wire, so Scoot could move the wrong one.
- A symbol's text size typed in Properties as its size on the drawing is now kept as typed
  on a sheet whose text keeps its size in the drawing (it could be kept at a third of it).
- Number tags automatically, down then across: devices one over the other at the same place
  along a ladder rung are numbered top first (they went in the order they were drawn, and
  an Undo could turn them around).
- Update numbers and cross-references, keeping tags, on several sheets: a device left with
  no tag because its page's counts were all taken now gets one freed on a later sheet in the
  same step (a device there moved to its own page's tag), and the window no longer asks
  about more digits then.

## 0.38.4

**New**
- Layers inside blocks: a block's pieces drawn on a layer of their own keep it in every copy,
  so a footprint can carry a non-printing layer (air gaps, clearances): turn off that layer's
  Print in Layers... and it shows on screen but not on paper. Pieces on layer 0 still take the
  copy's layer.
- Import layers: Layers... (and Project properties, Wire layers) has an Import... button that
  brings layers from another project or template, wire layers included. Tick the ones you
  want; your own On and Locked settings are kept, and one Undo takes it back.

## 0.38.3

**New**
- Contact blocks and auxiliary contacts are on the bill of materials: a contact with a catalog
  number of its own (an E-stop's 800F-X10 and 800F-X01 blocks, a contactor's 100-FA11) gets a
  line of its own, grouped by catalog number, with its device's tag and what it goes on
  ("for 800FM-MT44"). Contacts with no catalog number stay part of their device.
- A part can say how many contacts it gives (Contacts in one part), so a 100-FA11 used for an
  NO and an NC on one contactor counts as one block.
- A contact block placed with no part takes the last one's (said on the command line), and
  Check project lists contact blocks with no catalog number.

## 0.38.2

**New**
- Layers..., Where used...: select a layer and click it to see every sheet (and the title
  block) holding objects on that layer, with how many. Go shows that sheet with them selected
  and in view; a layer that is off is turned on first.
- A new revision is highlighted on its first print: the first time a sheet is printed on paper
  at a new revision, its title block's revision cell is filled with a highlighter color (the
  next of yellow, green, pink, blue and orange), so a new drawing stands out on the floor.
  Later prints of that revision aren't highlighted, and PDF files never are. Turn it off per
  project in Project properties ("Highlight a new revision on its first print").

**Fixed**
- DWG reading updated (ezdwg 0.24.0).

## 0.38.1

**New**
- Text heights both ways: the Properties panel shows a text's Height (printed), how tall it
  prints, and Height (in the drawing), in the sheet's own inches. Type either and the other
  follows. The same for dashed box notes and symbol and footprint text lines.
- Text when the scale changes: keep its printed size, or keep its size in the drawing. Set it
  for the project (Project properties), override it per sheet (Sheet properties), per block
  (Block properties) or per object (Properties). The most particular choice wins.
- Wire number, gauge label and terminal wire label heights can be set per sheet in Sheet
  properties (blank: the project's).

**Fixed**
- A symbol placed, the sheet's scale changed, and the same symbol placed again now has the same
  text size as the first.
- Wire numbers, gauge labels and cross-references follow the sheet's text setting, so they
  match the rest of the text on a sheet whose text keeps its size in the drawing.
- Projects with symbol tags sized in the drawing (some placed from circuits before this
  version) ask once, when opened, whether to make them match the project's Tag height.

## 0.38

**New**
- Cable mark (Draw menu, or CABLEMARK): names a cable whose conductors are drawn as plain
  wires, with no Fan in/out, as a 480V circuit from a terminal block in the panel to a
  disconnect and a motor in the field. Click on one side of the wires, then the other, then
  give the cable's name (Enter takes the next free one, as W1401) and its type (4C 12AWG).
- One mark on a page is enough: it names every wire it crosses. Mark it again only on a long
  run, or at its other end on another page with the same name.
- The pull list (Cables between locations...) names those conductors by the cable and its type,
  the bill of materials lists the cables by type, and Check project lists a mark that crosses
  no wire.

**Fixed**
- Erasing one of three markers of a cable's conductor left the other two unpaired; they now
  pair again.
- A terminal block's footprint typed as TB1-4 found the strip even when another device has the
  strip's tag too (it was placed linked to nothing).
- Scoot with everything attached no longer leaves a symbol's pin without its wire when that pin
  sits on the middle of a wire leaving the branch; where no way keeps every pin, nothing moves
  and it says why.
- Copy refuses a copy whose wire would lie along another wire also when a copied symbol cuts
  that wire (it was placed).
- Cut, then Paste of a source arrow keeps its name and its wire's number when its destination
  arrow is on the same sheet (the pair took another number).
- A text set at its bottom snaps to its insertion point when zoomed in.
- Terminals moved to a strip in the Properties panel no longer take a number a terminal on
  another sheet already holds on that strip.
- A device cut and pasted onto another page takes that page in its tag at once (a typed tag
  is kept).
- A symbol moved off its wires onto another wire no longer joins its old wires through
  another symbol's pin lying between its own.
- OK in the Terminal strips window with nothing changed no longer drops from a jumper the
  number of a terminal erased from it (a terminal given that number again is on the jumper).
- A device cut and pasted onto another page takes its contacts' tags with it at once, so the
  next device of the page it left takes the free number (with tags numbered automatically).
- A cable's two ends with different names pair as soon as a marker sharing one of those names
  is erased, or a third marker of that conductor moves to another cable (a jacket renamed on
  one sheet).
- A bus started or ended on wires side by side no longer turns among them, its wires doubling
  back past each other and one left off its own wire: that click is refused, and the command
  line says to click farther off them.

## 0.37.19

**New**
- A joined line (such as IP = {IPNET}.{IPHOST}) can have a spot of its own in its block: in
  Edit block..., use Add attribute with the line's name (IP) and click where its middle goes.
  Every copy draws the whole address there, centered, so two addresses one above the other
  line up on their middles.
- A cable marker's Cable can be typed: in the Properties panel for one or several markers, or
  in a marker's window. Its name (CABLE4-1) follows the new cable (CABLE5-1).
- The user manual walks through Joined lines step by step.

**Fixed**
- Joined lines typed in a symbol block's Block properties... were lost when you clicked OK.
- On a symbol, a shown joined line no longer leaves its parts (IPNET, IPHOST) drawn as well.
- A network typed with its last dot (192.168.1.) no longer gives two dots (192.168.1..21).
- Add attribute no longer accepts a joined line's pattern as an attribute's name; it says to
  type it in Block properties..., Joined lines.

## 0.37.18

**New**
- Scoot moves wire numbers: with nothing selected, run Scoot, click a wire number, then click
  where it goes. It slides along its own wire and stays there through moves, renumbering and
  saving; Scoot's R puts the numbers back where the program places them.
- A long table of contents runs in columns side by side before it takes another page: 70
  sheets fit on one ANSI B page in two columns of 35, where they took two pages.
- Report windows (wire list, terminal strip list, terminal count, bill of materials and the
  others) open wide enough to show all their columns, or as many as the screen allows.
- Bold and italic texts: tick Bold or Italic in the Properties panel (Ctrl+1) for a text, a
  multi-line note or a leader's note, or for several selected together. It shows on screen,
  printed, in a PDF and in a DXF (Arial Bold and Arial Italic text styles); a DXF's bold and
  italic texts open that way. Bold or italic for only part of a note comes later.
- A title block field {Last page}: the last page numbered the same way as the sheet it is on.
  "SHEET {Sheet} OF {Last page}" reads "SHEET ii OF iii" on front pages numbered i, ii, iii
  and "SHEET 12 OF 40" on the drawings.

**Fixed**
- Wire number label clicked again where a wire's number already shows no longer stacks a
  second copy on top: a number you placed there moves to the click, and on the program's own
  number nothing is added.
- Location names ignore upper and lower case: devices marked FIELD on one sheet and Field on
  another are one place in Cables between locations, a cable jacket's locations and a
  terminal's outside (field) side in Terminal strips.

## 0.37.17

**New**
- Print and Export to PDF ask, when the drawing changed since it was last printed, whether to
  update the revision number and date first (filled with the next revision and today).
- Project properties calls the revision's date field Revision date.
- Check project and the command line say where an open wire end, a bare tap or a near miss is
  by its sheet and zone (2-A1), not in drawing inches.
- The help window's search is much faster (it starts at the second letter typed), and the
  window can be maximized.

**Fixed**
- A detail view whose frame is clear of the title block and whose title sits beside it is no
  longer said to be over the title block: only something touching it is.

## 0.37.16

**New**
- Renaming a cable's jacket (its Cable in the Properties panel) renames the whole cable: its
  markers (W101-3 becomes W200-3), its jackets on other sheets and its cable arrows.
- Check project lists a cable name used for two cables, and cable markers under the jacket of
  another cable (copied markers that still join the cable they came from).

**Fixed**
- Typing a wire number on a wire that goes into a cable now explains that the wire takes its
  number through the cable, instead of only saying it has no open end.

## 0.37.15

**Changed**
- The user manual is easier to skim: each paragraph and list item covers one point and
  starts with its name in bold. Thirteen places that ran two or more points together are now
  split.

## 0.37.14

**New**
- Wire numbers in line, as AutoCAD Electrical draws them: Project properties, Schematic,
  Wire numbers placed: In line puts each number in its wire, with a gap round it (on the
  screen, printed, and in a DXF). Above the wire stays the default.
- A sheet can choose its own (Sheet properties: Wire numbers placed), and so can a wire
  (Properties or its Wire number window: Number placed), for every wire of its number.

**Fixed**
- With tags numbered automatically down then across, drawing, moving or erasing a ladder
  now renumbers the page's tags in their new order.

## 0.37.13

**New**
- Exported PDFs are about a third of the size, and you can search them: the text on the
  sheets is written as real text instead of drawn letter shapes, so Ctrl+F in your PDF
  reader finds a wire number or a tag, and text can be copied out. A 32-sheet project went
  from 15 MB to 5 MB. Printing is unchanged.

**Fixed**
- Lock numbers no longer locks a device that has no tag yet (as it already left a wire with
  no number alone), so numbering still gives it one.

## 0.37.12

**Fixed**
- A cable whose two ends had different conductor numbers is put right by typing the other
  end's numbers: the two markers now join as one wire. Before, they kept their old names and
  Check project still listed them as having no other end. A project saved by an earlier
  version with ends typed this way is put right when it is opened.
- Cut and Paste moves objects: everything keeps its tag, number and name, so cables cut and
  pasted to another place stay joined to their other ends. Paste the same cut again, or after
  undoing the cut, for a copy, as before. A project whose cables lost
  their names this way is put right when it is opened, and their wires take the numbers
  where the cable starts again.
- Check project lists an off-sheet connector or cable marker with no name: it joins nothing.
- A cable jacket's Locations can no longer be typed in the Properties panel, where what you
  typed was put back at once: they come from each sheet's location.
- Properties, Trace and Check project can be made much narrower. A long name, such as a
  footprint's part number, is shortened in the middle with an ellipsis; hold the mouse over it
  to read it all.

## 0.37.11

**Fixed**
- Fan in/out at a cable's second end takes the conductor numbers of its first end, letters
  included, when it has as many conductors. It numbered them 1, 2, 3 again, so after the first
  end was renamed the two ends no longer matched, and a conductor changed at one end didn't
  change at the other. To repair a cable drawn that way, erase the second end's markers and
  lines and run Fan in/out there again with the same name.

## 0.37.10

**New**
- Report sheets (the table of contents, the bill of materials and the others) are centered in
  the room the border and title block leave, kept at least 1" in from the left side for
  binding. A table that fits on one page is drawn bigger to fill it, its text up to half as
  tall again. Run Update report sheets to redraw the ones you have.

**Fixed**
- Check project: a plain click on a row sometimes only selected it instead of going to it, as
  if Ctrl were held (0.37.9).
- A sheet with many detail views of another sheet is quicker after a change: only the detail
  views whose window the change reaches are drawn again.
- Check for updates: when GitHub's limit for your network is reached, it says so again (since
  0.34.10 the check stopped with an error instead).

## 0.37.9

**New**
- Check project: select several rows (Shift+click for a run, Ctrl+click one by one), then
  right-click one of them and Mark as OK marks them all in one step (Not OK too).
- Check project keeps its place: marking a problem OK down the list no longer jumps back to
  the top; the next problem down is selected.

**Fixed**
- Fan in/out numbers a cable's conductors as they read: top to bottom for wires running across,
  left to right for wires running up or down. Before, a fan out to the right of its cable (as
  where a cable arrives on another sheet) was numbered from the bottom, so its wire numbers came
  out upside down against the source.
- A conductor number typed on a fan marker (letters too, such as 1A) now changes the marker at
  the cable's other end too, on any sheet.
- Source/destination arrows find a cable from a click anywhere on its line or its jacket, not
  only at the line's very end.
- After recovering a project, KanzonasCAD could fail naming a sheet's page (at start and in
  Check project) and then close: it had kept the sheets of the copy open before.

## 0.37.8

**New**
- Add leader: more arrows to one leader's note. Select the leader, right-click, Add leader,
  then click where each arrow points. Remove leader takes an added one off.
- A leader's note can wrap: double-click it and set a Wrap width, or drag the grip past the
  note's end. Words go to the next line at that width.
- Justify a leader's note Left, Center or Right in the same window.
- A dashed polygon has a grip in the middle of each side: drag it to move that whole side.

## 0.37.7

**New**
- A cable can go to another sheet with Source/destination arrows: click the end of the
  cable's line past its jacket, then the spot on the other sheet. The arrows are named by the
  cable, and where it arrives you get its line, a jacket and the point to fan out from.
- One cable jacket on each sheet the cable is on, each showing the cable's name, its type and
  the locations it runs between (MCP - JB-1, from the sheets' locations).
- Type the cable type on any of its jackets and every jacket of that cable shows it.

## 0.37.6

**Changed**
- Fan in/out is drawn like a harness drawing: the conductors curve into the cable's point, a
  hatched cable jacket with the cable's name over it and its type under it, then the cable's
  one line to draw on to its other end.
- The Fan in/out marker shows only its conductor number: its circle looked like a terminal.
  An older project's markers change the next time Fan in/out runs in it.

**New**
- Fan in/out: while it asks for the cable's point, the middle of the selected wires' ends is a
  Midpoint snap. With Extension on too, you can put the point off to the side, level with the
  middle.

## 0.37.5

**WARNING: this version can change your tag and wire numbers.** The next time a sheet is
renumbered (Renumber sheet, Update numbers, or numbering that runs by itself), unlocked tags
and wire numbers may come out in a different order than before. Lock any tag or wire number
you don't want changed before renumbering.

**Changed**
- Across, then down now numbers line by line, as AutoCAD Electrical does: from the top of the
  sheet down, and left to right along each line. Zones no longer count: before, a wire higher
  up in the next zone over was numbered after one lower down in the first zone.
- Down, then across now goes down each ladder rung by rung (left to right along each rung),
  then on to the next ladder. Anything not on a ladder goes down its zone column.

**WARNING: this version can change your tag and wire numbers.** Lock what you don't want
renumbered before you renumber.

## 0.37.4

**Fixed**
- A symbol's attributes (ratings, descriptions...) now print at the size their block gives
  them on any sheet scale, as its tag does. On a page at 1:2 they printed at half size; such
  pages' attributes grow to their right size when the project is opened. Symbols that came
  from a DXF or DWG keep the size they were drawn at.
- The Properties panel's grayed text sizes now say whose they are: "0.06, the block's" or
  "0.1, the project's". A copy brought from a sheet of another scale shows both:
  "0.03 (the block's 0.06)".
- Changing the project's Tag height kept tags the right size only on sheets at 1:1; on a sheet
  at 1:2 they came out at half size. They now follow each sheet's scale.

## 0.37.3

**Fixed**
- Sheets with many wire junction dots draw faster when zoomed out: 6,000 dots took 0.75 s to
  draw, now 0.02 s.

## 0.37.2

**New**
- Move, Rotate, Scale, Mirror and Array leave nothing selected when they end, as Copy now
  does (and as AutoCAD does), whether ended with Enter or Esc.

## 0.37.1

**Fixed**
- Export to DXF no longer stops on a layer whose name AutoCAD doesn't allow (a / in
  480V BLK-3/0, or < > \ " : ; ? * = `). That layer goes out as 480V BLK-3_0, with its objects;
  the project keeps the name you gave it.
- A symbol block's Part in cross-references or Tag prefix changed in Properties... now
  links its copies at once: contacts to the devices of their tags. Before, they linked
  only after some other change to the drawing.

## 0.37

**New**
- Groups, as in AutoCAD: select objects and use Group (Modify menu, Home tab, or GROUP) and a
  click or window on any of them picks them all, so they move, copy and erase together. Each
  object can still be changed by itself. Ungroup takes a group apart.
- Pick groups whole (Ctrl+Shift+A) turns that off to pick one object of a group.
- A copy of a group is a group of its own. Groups go out to a DXF as AutoCAD groups, and a
  DXF's groups come in as groups.
- Jumper (Draw menu, Panel tab): a jumper across terminal blocks, drawn as one hatched bar.
  Click the first terminal's center and the last's, or type how many poles; type P5.2mm for
  the pitch. Double-click it to change its poles, pitch, width and part. The bill of
  materials lists jumpers by catalog number.
- Layers are listed alphabetically everywhere: the layer box, the layer list, Layers..., the
  wire layer box and the Properties panel (WIRE 2 before WIRE 10).
- A symbol can show any of its attributes under its tag (manufacturer, catalog number, an IP
  address...): tick them in its window's Shown on the drawing, or for many symbols at once in
  Show or hide attributes. Only the tag shows to start.
- Joined lines work on symbols too: set IP = {IPNET}.{IPHOST} in the symbol block's
  Properties and type each copy's last number.
- A terminal block footprint placed shows its tag alone (TB1), with no -1. Its number is
  kept for panel wiring; tick Terminal number to show TB1-1. Footprints placed before keep
  showing their number.

**Fixed**
- In the user manual, A+ and A- change the text size again (they only changed the margins).
  The text starts larger, 12 points, and keeps the size you choose.
- Check project no longer says a source arrow is on two wires when its wire passes through a
  feed-through terminal with the same wire number on both sides.
- Wire numbers stay clear of cross-references, as they do of symbols and other wires: one no
  longer covers a contact's 2-F10 on the rung above.
- With Number tags automatically on, a tag number freed or taken on another sheet now
  renumbers the page it belongs to (a device typed K701 on page 28 kept page 7's devices off
  K701 after it was retagged). The same for pages numbered in Roman numerals, which share
  one count (CR1, CR2...).
- A jumper pitch or width typed in JUMPER is undone with the jumper.
- Terminals moved to a strip together by typing its tag in Properties: each one whose
  number the strip has free keeps it, whatever order they were selected in (one could
  take another's number, leaving that one the next free number).
- Copy objects lets go of what it copied: when it ends, nothing is left selected.
- A sheet with many devices that have no footprint draws faster (their orange dots: 1,500
  of them took a third of a second, now a hundredth).
- Import blocks lists a big folder in shorter steps, so the program keeps answering.

## 0.36.13

**New**
- Typing goes to the command line whenever no text box has the focus: no need to click the
  drawing first, even right after picking a sheet in the Sheets panel. Enter, Space and Esc
  work as on the drawing.
- A schematic symbol moved or dragged onto another wire comes off its old wire, which is
  joined back up, and the new wire is cut under it. Moved to empty space, its wires still
  follow it.
- A wire tapped off the middle of another, with no terminal or device there, offers a
  terminal on the tap: Enter puts one, a strip's tag picks the strip, N leaves it bare. Check
  project lists bare taps (turn that check off and nothing is offered).
- An arrow paired with another shows its Comes from / Goes to on a line of its own under its
  place ("To IO Link JB").
- Ctrl+Enter presses OK in any window that asks something.
- A terminal's Tag is in the Properties panel: select several terminals and type another
  strip's tag (TB1901) to move them all to that strip at once. Each keeps its number unless
  that strip has it already, then takes the strip's lowest free number.
- Help: a word or phrase in quotes is searched as whole words only ("arc" finds Arc, not
  search).

**Fixed**
- A dashed polygon or polyline being drawn snaps to its own corners and sides (Endpoint,
  Midpoint, Intersection, Apparent intersection...).

## 0.36.12

**New**
- A wire on a terminal can choose how it's numbered, whatever the project says: double-click
  it and set Leaving in its Wire number window to From the terminal (the feeding wire's number
  and the terminal's, 9016-1) or A new number of its own. As the project numbers them is the
  default. The choice stays with the wire through renumbering, and "Apply to wires set one by
  one too" in Project properties puts every wire back to the project's setting.
- Terminals jumpered together into a bus number the wires leaving them off the wire feeding
  them (2011-1, -2, -3); single terminals, even two to four side by side for a motor, give
  their wires numbers of their own. This is the new choice "Off the feeding wire where
  terminals are jumpered" in Project properties, the default for new projects; a project you
  already have keeps its setting until you change it there.
- A terminal can number its wires its own way: select it and set Wires leaving it in the
  Properties panel.

## 0.36.11

**New**
- A wire's gauge can be turned off in its label for that wire alone, as its color already
  could: select the wires and set Gauge in its label in the Properties panel (As its layer,
  Shown or Off). Off, the label shows only the wire's color if that's shown; Shown, the gauge
  shows even on a layer whose gauge is hidden.

- Bus: type **V** (Vertical) or **H** (Horizontal), before the start or after any click, to
  say which way the bus runs from there. A bus started in open space used to go whichever way
  the pointer was farther.
- Command line: Enter runs the command highlighted in the list as you type, the first row
  included, without pressing Down first. A short name or whole name typed exactly is always
  the first row (AR is Array, ahead of Arc).

**Fixed**
- Stretching a wire's end straight on past the terminal pin it lands on now carries the wire on
  through the terminal, so a bus can continue below it to be tapped. It used to go round the
  terminal and leave it. The bus keeps its number and the wire on the terminal's other side
  takes the bus's with the terminal's (10005-22).
- Wire gauge and color labels stay inside the border and off the title block. A label for
  wires near the sheet's edge could go out over the row letters.
- Stretch no longer moves a symbol that its window only partly covers. A window over wire ends
  beside a contact took the contact with them when it reached the contact's middle. A symbol
  now moves only when the window takes all of it.

## 0.36.10

**New**
- Number tags automatically (Project properties, Schematic; on for new projects): each
  page's device tags stay in its numbering order after every change, as wire numbers do.
  Place a relay above CR601 and it becomes CR601; move or erase one and the others follow.
  Typed or locked tags stay. Turning it on renumbers every page in one step.
- A symbol with no tag prefix (one you made) asks for one the first time it's placed, and
  remembers it for the next ones.
- Belongs to, when placing a contact, lists each device's NO and NC contacts and where they
  are.
- Wires numbered by their PLC address show the page they start on in front: 6-O:7/4
  (Project properties, Schematic, "...with the page in front"; on to start, turn it off for
  the address alone). An analog channel with both its voltage and current terminals wired
  numbers them O:7/4V and O:7/4I instead of both O:7/4.

- Checking for updates now follows the Kanzonas standard: only the first time you open
  KanzonasCAD each day, and at 8 AM if it's open then. If a check can't reach GitHub, the
  status bar says so, with Try again.

**Fixed**
- Copy, Paste and Ctrl+drag no longer put a wire on top of another wire for part of its
  length (two wires drawn as one); they refuse and say where.
- Terminal count listed the wire leaving one terminal as a tap of another terminal's wire when
  the two were drawn together.
- Objects on a dashed layer (or made dashed) drawn after a footprint with a label on the same
  sheet were drawn with dashes far too long, showing one piece or nothing, on the screen, on
  paper and in a PDF.
- A wire going around a symbol could be laid on top of a wire already there (two PLC outputs
  wired together); it now takes its own way round. Drawing a wire along another one is
  refused, and the command line names the wire.
- Setting a field in the Properties panel for several terminal footprints could stop halfway to
  ask about a terminal number already used. It no longer asks there: the number is kept and
  the command line says which one is free.
- A bus started off wires side by side, clicked on one of them, was drawn as a single wire
  along it. It's now refused.
- With Number tags automatically on, a tag freed on a page numbered i, ii, iii... is now taken
  by the next such page's devices too (they share one count).

## 0.36.9

**Fixed**
- A terminal copied or pasted takes its strip's next free number, also when the strip has no
  Terminal strip symbol (it was left with no number).
- Placing a contact offers the nearest device that doesn't have a contact of that kind yet,
  instead of the nearest one every time.
- A footprint placed before its schematic device existed (tagged FU908, no fuse FU908 yet)
  stayed a footprint of its own, so it lost the device's rating. It now becomes the device's
  footprint once a device has that tag; projects opened with such footprints are linked, and
  the command line says which.
- Typing a terminal number its strip already has in the Properties panel asks before the
  change starts, not halfway through it. This may stop a crash seen after choosing the next
  free number; that crash couldn't be reproduced, so it isn't certain.

**New**
- Placing a PLC I/O module's footprint asks for the module's slot (Enter takes the next free
  one). It sets the module's SLOT, which its I/O addresses are made from.
- If KanzonasCAD closes unexpectedly, the next start says so and names a log of what it was
  doing; an unexpected error shows a message naming its log. The log stays on your computer;
  to report a crash, open an issue at github.com/keithlyding/KanzonasCAD/issues and attach it.

## 0.36.8

**New**
- A schematic symbol's tag and attributes (ratings, terminal numbers...) can have sizes of
  their own: select one or more symbols and type a **Text size** in the Properties panel's
  Text lines. Leave it blank for the project's tag height or the block's size. A size of
  its own stays the same on paper when the project's tag height or the sheet's scale changes.

## 0.36.7

**New**
- A layer can be shown on the screen but left off prints and PDFs, as AutoCAD's Plot: click
  its printer in **Layers...** (the new **Print** column) or in the layer list. Useful for
  notes to yourself, construction lines or checking markups. A DXF export marks such a layer
  as not plotted.

**Fixed**
- Wire numbers and gauge labels now hide, and stay off prints, with their wire's layer;
  before, a hidden wire layer's numbers were still drawn and printed.

## 0.36.6

**New**
- The note in a dashed box or dashed polygon can be justified like other text: top, middle
  or bottom, and left, center or right (in its window and in Properties).
- Dashed box and Dashed polygon are on the Panel tab too, in its Annotate group (the
  Dimensions group renamed).
- A less crowded ribbon: Trim wire and Delete wire share a button, as do Wire size and Wire
  color label, and Linear and Aligned dimension. A shared button shows the command you used
  last, and still does the next time you start KanzonasCAD.
- A **More** button, with its name on it, at the end of several groups on the Schematic and
  Panel tabs lists the commands used less often (Mirror, Align objects, Distribute objects,
  Explode, Tag side, Delete dot, Clean up wires, Lock numbers, Dimension units...). The
  Panel tab's Arrange group is gone: Align objects and Distribute objects are in its Modify
  group.

**Fixed**
- Turning off Page numbers i, ii, iii... (for a kind of sheet, or for one sheet) left the
  devices on those pages tagged as on a Roman page (CR7 on page 2). Their tags now follow the
  page (CR207), as the manual says. A tag with no page that you typed on a numbered page
  stays as you typed it.

## 0.36.5

**New**
- One Ethernet cable can differ from its layer: in Properties (Ctrl+1), Named by device is
  As its layer, Yes or No, and each end on a device has its own Label at field (VFD201,
  PLC1401...) where you can type the text shown at that end. Blank keeps the automatic one.

**Fixed**
- A PLC's cable to the Ethernet switch is named by the PLC alone (PLC1401), not
  ETH102 / PLC1401. A PLC with three or more cables was taken for a switch; a switch is now
  a device whose block or description says "switch" with Ethernet, network or port.

## 0.36.4

**New**
- Ethernet cables are numbered by the devices they connect: the cable from VFD201 to the
  switch is VFD201 at both ends, and a cable between two drives is VFD201 / VFD202, each
  end showing its own drive first (VFD202 / VFD201 at VFD202). Renaming a drive renames its
  cables. It's the new Named by device column in Layers..., on for the Ethernet layer the
  preset adds; turn it on for an Ethernet layer you already have.

## 0.36.3

**New**
- Library > Update blocks from library... lists the project's blocks that differ from the
  library's, with how many copies each has and what differs (drawing, pins, tag, attributes,
  part...). Untick the ones to keep as they are; only the ticked ones are updated.

**Fixed**
- Update numbers on several sheets at once could skip free tags on a panel page numbered
  in Roman numerals (CR8 where CR4 was free) when other sheets in the same update still held
  old tags.

## 0.36.2

**New**
- A new user manual window (Help > User manual, F1), the same in every Kanzonas app: a
  contents list of numbered chapters and topics, search with Next and Previous, Back and
  Forward, and an All commands chapter listing every command, its menu and its shortcut.
- The manual's long chapters are split into numbered topics, so each is easier to find.
- Typing on the command line shows a list of matching commands from the second letter. Up and
  Down pick one, Enter or a click runs it. Enter runs what you typed only when it names one
  command for sure; Esc clears what you typed first.
- Help > Save the user manual as PDF... saves the whole manual to read or print elsewhere.

## 0.36.1

**New**
- A wire drawn out of a contact, fuse, breaker, disconnect, overload or terminal takes the
  layer of the wire on the pin across from it: brown, orange and yellow wires into L1-L3 come
  out of T1-T3 brown, orange and yellow. Set it for each symbol in Block properties (Wire
  layer passes through). Never for transformers, power supplies, drives or PLC modules.
  Thanks to Benji for the idea.

**Fixed**
- Tags on pages numbered in Roman numerals are now CR1, CR2... (no page number in them).
  Renumber sheet or Update numbers changes tags given before.
- A bus's wire 1 is on top or on the left by default; F flips it.
- Pin numbers you type are kept. Numbers the program gave follow a block's pins when they
  are renamed.

## 0.36

**New**
- Dashed lines and wires, by layer as in AutoCAD. Click a layer's Line type in Layers (or
  Project properties, Wire layers) to switch it between Continuous and Dashed: everything on
  it follows, such as a "Field wiring" wire layer whose wires are all dashed.
- Any wire, line, polyline, rectangle, arc or circle can have its own Line type in the
  Properties panel: ByLayer, Continuous or Dashed. The dashes match the links between the
  poles of the built-in disconnects, so a 4th pole's link added in Edit block looks like the
  rest. Thanks to Benji for finding this.
- Dashed lines and wires stay dashed in print, PDF and DXF.
- Tags are always in capitals: one typed in lowercase turns to capitals as you type, and a
  drawing's lowercase tags are put in capitals when it is opened (cr601 becomes CR601).

**Fixed**
- Switching sheets with Ctrl+Tab or a shortcut no longer leaves the sheet before highlighted
  in the Sheets panel too: only the sheet shown is, unless you pick several with Ctrl or
  Shift.
- Block properties offers a size and angle for every label line the drawing's footprints
  show, including an attribute of their device or a line joined in the project, each listed
  once.
- Number could count a block clearly above another as in its row, numbering them out of
  order, when a much bigger block was selected with them.
- A terminal block of several poles drawn twice under one tag (on two sheets) took the wire
  labels away from footprints numbered as the other one's poles.
- With one pole of a terminal block of several poles jumpered, the footprints of its other
  poles lost their wire labels.
- A dimension whose line sat exactly half its text height from its points could lose or gain
  two snap points after being moved away and back.
- A bill of materials or table of contents that got a page shorter took away its last page
  with whatever you had drawn there. That page now stays as a sheet of its own, with only the
  table taken off it.
- Update numbers, reading old tags such as TB901-1 as a strip's terminals, could give a
  terminal block of several poles numbers it had just given to other terminals in the same
  step, so two terminals had one number. That block is now left as it is and named.

## 0.35.9

**Fixed**
- The Print window starts as you last printed: Fit to paper or Actual size, and Black on white
  or the layers' colors, as it already did for the printer and its paper.

## 0.35.8

**New**
- Press in an empty spot and drag: it is a lasso from the first move, with no wait for the
  drag to bend, however straight or fast. For a rectangle window, click one corner, let go,
  and click the other.

**Fixed**
- Dragging the selection (without Ctrl) no longer leaves a wire running through a pin it
  didn't touch: the move isn't made and the command line names the pin, as Move does.

## 0.35.7

**New**
- Check project: right-click a row and pick Mark as OK for a problem that is meant, such as
  PLC modules whose footprints interlock. It stops being listed; Checks, Show problems marked
  OK lists those again.
- Check project warns about a device with no tag, such as a block of your own made without a
  tag prefix.
- Layers...: the On column shows a light bulb (lit when on) and Locked a padlock.
- Project properties, Schematic: "Wires on jumpered terminals go" puts each wire in a hole of
  the terminal the schematic draws it on, so the terminal plan agrees with the wire numbers.
  New projects start with it; projects made before keep their holes as they were.

**Fixed**
- Copy, Paste and Ctrl+drag no longer put a wire across a terminal's or device's pin,
  joining it to the wire; they say so and let you place it elsewhere, as Move and Wire do.
- Bus no longer draws a wire lying along another circuit's wire, which joined the two.
- A window or lasso over a busy panel keeps up with the mouse better.

## 0.35.6

**New**
- Trace colors each row by what it is: schematic, footprint, wire, PLC, terminal or other,
  with a key above the list. The colors are lighter in dark mode, and a selected row stays readable.
- Number texts or attributes can number device tags: select devices (or their footprints on a
  panel) and pick "Tag of the N selected devices". Each device is renamed in order, with its
  contacts and footprints, in one Undo. A device name attribute is numbered the same way.

## 0.35.5

**New**
- Edit block on a footprint shows a purple marker for each line of its label (TAG, CAT, IP...).
  Move a marker and that line goes there on every copy of the footprint.
- Block properties: a "Shown to start" column picks which label lines new copies show.
- Dashed boxes and dashed polygons: set their text height and line thickness in the
  Properties panel. The thickness prints and goes into PDF and DXF.

**Fixed**
- Check project no longer lists a small text as too small when a detail view shows it large
  enough to read, such as a panel's terminal labels shown larger in a detail.

## 0.35.4

**Fixed**
- A terminal on a junction whose branch goes on through a destination or source arrow (or an
  off-sheet connector) now shows where the wire really lands, such as ETH101's pin on another
  page, in the terminal plan, the hole plan and the Device wiring list. It showed as landing
  nowhere.

## 0.35.3

**Fixed**
- Security: updated Qt, the library KanzonasCAD draws its windows with, to 6.12.1, which
  fixes security problems in how it reads pictures and files.

## 0.35.2

**New**
- Number texts is now Number texts or attributes (Modify menu, NUMBER): with blocks
  selected, it can number one of their attributes instead of texts, such as the last part of
  each drive's IP address, left to right or top to bottom. Drives of different sizes on one
  rail count as one row. One Undo puts them back.

## 0.35.1

**New**
- A footprint's own attributes (added with Add attribute, like IPA on a drive) can be shown on
  its label: double-click the footprint and tick it under Shown on it. It's written at the
  label's size. Attributes added to a device's symbol come over to its footprint too.
- Joined lines (Block properties): make one label line from two attributes, such as
  IP = {IPNET}.{IPHOST}. Type the network part once with all the drives selected in the
  Properties panel, then each drive's own number.

**Fixed**
- A footprint with stacked ratings and an attribute shown on its label could fail to draw.

## 0.35

**New**
- Simplify (Modify menu, Home tab, or type SIMPLIFY): removes the detail you don't need from a
  drawing, such as one from a manufacturer's website. Choose what goes: duplicates and overlaps
  (the picture doesn't change), small details under a size you set (screw threads, logos, tiny
  fillets), or everything but the outline and its mounting holes. What would go is selected on
  the drawing before you say OK, and one Undo puts it all back.
- Simplify opens by itself after Import DXF or Import PDF, on what came in. Untick "Offer after
  each Import DXF or PDF" in it to stop that.

## 0.34.14

**New**
- Wires that leave these drawings or come in from outside them (an Ethernet cable from another
  cabinet, power from the plant's panel): type where they go in a Source or Destination
  arrow's "Comes from / Goes to" field in the Properties panel. The arrow shows it, Check
  project no longer asks for its other half, and the Wire list and the Device wiring list say
  "to ..." or "from ...".

## 0.34.13

**Fixed**
- A copied panel footprint no longer takes its original's tag. It becomes the next schematic
  device of the same catalog number that has no footprint yet, or shows ? when there's none
  (double-click it to link it).
- Two footprints of one device are now flagged: a red frame on each, a message on the command
  line, and a line in Check project.
- A footprint tagged with a tag no schematic device has gets an orange frame and is named on
  the command line as soon as it happens, not only in Check project. Red frames stay for
  duplicates.
- A copied wire whose number was typed gets the next number instead of being left blank.
  Blank wires left by earlier versions are numbered when you open the project.

## 0.34.12

**Fixed**
- A window or lasso over a big drawing (one from a manufacturer, with thousands of lines) now
  lights everything it would select. Past 3,000 objects the glow stopped showing, though the
  click still selected them all. It now lights up to 25,000.

## 0.34.11

**New**
- Make block asks where a footprint's label goes. Press Enter to put it just above the part,
  so you no longer have to open Edit block to move it every time.
- A footprint made from a drawing sitting on a DIN rail keeps its place on the rail: its rail
  point is where the rail crosses the drawing, not the middle of the drawing.
- A footprint shows its tag to start (? until it has one), not its block's name.

**Fixed**
- Object snap on dimensions: the ends and middle of a dimension's line, the ends of its
  extension lines and its text now snap, so you can put text right at a dimension.

## 0.34.10

**Fixed**
- A dimension no longer vanishes when you click where its line goes. It was placed, but on the
  DIMENSIONS layer, which was turned off in the drawing. Placing a dimension now turns its
  layer on and says so on the command line; Undo takes the dimension away and turns the layer
  off again. Leaders, ducts and rails do the same.

## 0.34.9

**New**
- Selector switch 2-position NC in the Library (JIC/Pushbuttons and switches): a selector
  switch drawn normally closed, closed in OFF. It is a device, tagged by itself (SS901), and
  contact blocks can belong to it. A selector switch's NC contact block placed on its own has
  no tag of its own (it shows SS?), so use this one for a switch with a single NC contact.

## 0.34.8

**Fixed**
- A wire's gauge label (16 AWG BLU/WHT) no longer lands on a symbol or its pin texts. It goes
  beside the wire number when there's room, else slides along the wire to a clear spot. When
  the wire has no clear spot, it stays where it was, and Scoot moves it.

## 0.34.7

**Changed**
- A sheet now starts on the wire layer most of its wires are on, so new wires go on the layer
  that sheet uses most. A sheet with no wires yet starts on its default. Projects saved
  before switch to this when you open them; to go back, pick "The sheet's default wire
  layer" under Project properties, Wire layers, "A sheet starts on", and it stays.

## 0.34.6

**New**
- A terminal takes the lowest free number on its strip: with 1, 2 and 7 used, the next one is 3.
  This works when you type just the strip's tag (TB902) as it asks which strip the terminal
  belongs to, even when there is no Terminal strip symbol for it. Before, such a terminal got no
  number.
- Typing a terminal number the strip already uses (TB902-24 when 24 exists) now asks first. It
  says where the other one is and offers the lowest free number: Use it, Keep yours, or Cancel.

## 0.34.5

**Fixed**
- Typing a distance and then clicking, instead of pressing Enter, now uses the distance: type
  0.5 and click, and the point goes 0.5" toward where you clicked. Before, the click's own
  point was taken and what you typed was lost (a linear dimension measured to the click, not
  0.5"). A right click enters it too. This works in every command that asks for points.
- A terminal with no number placed on a wire junction no longer renumbers the branch when
  your project gives taps numbers of their own: the branch keeps 3016 instead of becoming
  3015-1.

## 0.34.4

**New**
- A wire leaving a terminal takes the number of the wire feeding it, a dash and the terminal's
  number: 2011 into TB902-11 comes out as 2011-11, and 10004 into TB1001-22 as 10004-22. A
  terminal on a junction numbers the branch the same way (2011-31). Through a second
  terminal the wire follows the last one: 2011 through TB902-11 and then TB903-4 is 2011-4.
  Renumber the terminal and the wire follows.
  Turn it on or off in Project properties, "Wires leaving a terminal are numbered". It's on
  for new projects; projects made before keep the numbers they have until you turn it on. A
  number you typed or locked stays as it is.

## 0.34.3

**Fixed**
- The terminal plan, the Terminal strips window and the Terminal plan report sheet now show a
  terminal block of several poles (a 3-phase terminal with PE, like TB201) as one terminal per
  pole: 1 (1-2), 2 (3-4), 3 (5-6), 4 (PE1-PE2), each with its own wires and what they go to.
  Before, the block was one terminal numbered "?", pairing its first pin's wire with its last
  pin's and leaving the other wires out. Renumbering the poles in Terminal strips puts the new
  numbers in the block's Terminal numbers.
- A terminal block of several poles on a Terminal strip holds a number for each pole there.
  A terminal placed after it takes the next number past its poles (after a block numbered 2,
  holding 2 to 5, it takes 6, not 4), a block placed with no number takes free numbers for all
  its poles, an old TB301-3 tag isn't read as terminal 3 when a pole already holds 3, and a
  panel footprint numbered as one of its poles is that pole's footprint.

## 0.34.2

**New**
- Each project now records the KanzonasCAD version that saved it. Opened with an older version,
  it says which version saved it and which one is running ("saved with KanzonasCAD 0.35, and
  this is KanzonasCAD 0.34.2"), with a button to check for updates. One that holds something the
  older version can't read doesn't open; one it can read opens with a warning. (Versions before
  0.34.2 don't know to say this.)

## 0.34.1

**Fixed**
- A very short wire (under 0.01") from a pin, moved or stretched, could have its other end
  pulled onto that same pin, leaving a wire with no length. An end is now never pulled onto a
  pin or wire its own wire already reaches.

## 0.34

**New**
- **Check project** (View menu, and the Output tab's Reports): every problem KanzonasCAD finds
  in the project in one list, each an error, a warning or information, with its sheet and grid
  zone. Click a row to go there. It lists duplicate tags, wire numbers, source arrows and
  terminals; contacts whose device is gone; arrows and connectors with no other end; wire ends
  joined to nothing or almost touching; devices without a footprint and footprints without a
  device; footprints overlapping on a panel sheet, or not wholly inside the enclosure (the
  largest closed outline on a layer named PANEL, ENCLOSURE or BACKPANEL); text printing smaller than 0.08"; and
  devices without a catalog number. The Checks button turns each check on or off for the
  project and sets the smallest text height.
- **Save a copy as...** (File menu): the project written to another file while you keep
  working on your own.
- New projects draw cross-references in a dark teal that prints clearly on white paper (the
  light cyan before was hard to read). Layers... changes an existing project's.

**Fixed**
- A footprint placed as a device's or a terminal strip's now takes the catalog number, maker
  and description set on the project's copy of its block (Block properties), not the device's
  or the strip's, when the library's copy has none.
- A wire routed around symbols that sit slightly off the grid (a circuit copied by an odd base
  point) now runs on their grid, not a few thousandths of an inch beside their pins.
- Fan in/out from a port with one pin wired already: the lines from the markers now go the
  way the markers face, not back past them, when the cable's point is about as far off one
  way as the other.
- A new pair of source and destination arrows no longer takes the name of another pair kept
  on a wire numbered differently: the two wires stayed separate wires.
- Terminals on junctions no longer reuses the number of an erased terminal its strip still
  keeps in a jumper, which bridged the new terminals to that jumper's.
- A wire's end moved off a symbol's pin and on across the symbol (dragged by its grip,
  Stretch or Scoot) no longer runs through the pin it left, which shorted that pole: it goes
  round.
- Bus no longer says it will land on a symbol's pins when landing there would pass a wire's
  end just short of joining it: it says why it can't, and tries another way in first.

## 0.33.3

**New**
- Fan in/out draws its lines the way a cable fans in: each one straight, then in at 45 degrees
  onto the line they come together on, then on to the cable's point as one line.
- Fanned out from a port's pins, the markers stand in a column on the cable's side, and each
  pin's short wire goes at 45 degrees then straight, never crossing the port or another wire.

**Fixed**
- The wire numbers of a port's short wires no longer print over each other: each stands just
  past its marker.

## 0.33.2

**New**
- A detail view's scale can be changed after you type it: while the detail follows the pointer
  waiting for its place, type another scale (3:1, 1:2, 4x) as often as you like. Once it is
  placed, select it and type a new scale in the Properties panel's Scale; it grows or shrinks
  about its middle and its title follows.

**Fixed**
- On a page whose wire numbers were locked (Lock numbers...), a new wire tapped off a locked
  wire could get a tap number a locked wire already had (a second 2001-3), marked as a
  duplicate. It now gets the next number no locked wire has.

## 0.33.1

**Fixed**
- On Linux, dragging a symbol's attributes window or Block properties dragged the whole
  program with it on GNOME desktops, so it couldn't be moved off the drawing it covered. Both
  now move on their own.
- Moving the mouse over wire duct and DIN rail on a panel sheet was laggy, most of all across
  two ducts side by side or over duct drawn with the light hatch. Each move now looks only at
  the part of the duct under the pointer, and passing back and forth between two objects
  reuses their highlight instead of drawing it again: about 7 to 20 times faster.

## 0.33

**New**
- Detail views (DETAIL, DV; Draw menu, Panel tab): pick a rectangle or a circle round a part of
  a sheet, give it a scale (2:1, 1:4, 3x), and place it on that sheet or another one. The
  detail shows that part bigger and follows it as you change it: move a footprint or add a
  wire there and the detail shows it at once.
- Around the part goes a callout with a bubble: the detail's letter over the page it is on.
  Under the detail goes its title: DETAIL A, SCALE 2:1, FROM SHEET 4. Both stay true when you
  renumber, move or delete sheets or change a scale. Letters skip I, O and Q.
- Double-click a callout to go to its detail, or a detail to go to its callout. Erasing one
  erases the other; copying both makes a new pair.
- A detail is only a picture: it is never counted in the bill of materials, tags, wire numbers
  or reports. It prints and goes into PDFs as you see it, and into a DXF as plain lines.

**Fixed**
- Adding, retagging or erasing a part in a big project draws again only the pages of the bill
  of materials that change, not every page: about three times faster with 60 pages.
- A bill of materials or table of contents page whose scale you changed went back to the
  first page's scale when the list was drawn again, but what you had drawn on it kept its
  size in inches, so it printed larger or smaller. It now changes as Sheet scale changes it.
- A bill of materials or table of contents page given its own scale or paper size kept it
  until some later edit, of a part or a sheet anywhere, quietly put it back, which could also
  change how Update numbers ordered the devices drawn on it. Now the change is kept and its
  other pages take it in the same step.
- Update numbers and cross-references could stop with an error when, run on every sheet, it
  made the bill of materials a page shorter. It now finishes and reports the sheets left.
- A second source arrow with the same name as another, on a wire whose number you then typed
  through another arrow pair, kept its old name instead of taking the wire's new number. It
  now takes it.
- In the Properties panel, a text's height set after choosing a text on a sheet of another
  scale was set at that other sheet's scale (16 times too big after a 1:16 sheet). Every field
  now works on the sheet of what you chose.
- With "A second wire on a pin leaves it on a 45-degree lead" on, a bus drawn in one straight
  run onto pins that already had wires had its start pulled off its own pins, and two of its
  wires could end up on top of each other. A straight run now keeps both ends on their pins.
- If drawing the Print window's preview ran into an error, the program could close without
  warning. It now shows the error and keeps running.
- A text with a field that shows less than you typed (such as {Sheets} showing 5) could be
  selected by a window or click that reached only where the typed braces would end. It is now
  selected only by what it shows, as it already was when it shows more.
- Adding a sheet before others (or a bill of materials growing by a page) could change device
  tags' numbers on the pages after it: CR202 on page 2 became CR301 on page 3 instead of
  CR302. Tags now keep their numbers as they follow their pages.
- Wire numbers did the same: page 15's 1510 became 1611 when its page became 16. Wire numbers
  now keep their counts too (1510 becomes 1610), and so do the source and destination arrows
  that show them.
- The Properties panel showed a text smaller than 0.001" (one scaled down a long way) as
  0.001". It shows its real height now.
- A report drawn on a sheet left very little room by a wide title block strip came out with
  every cell cut down to "...". When its columns can't fit, the table is now drawn smaller,
  so every cell can be read.
- After undoing an erase, the bill of materials could show another description for a part
  whose tag two symbols share. It now reads the same before and after an Undo.
- A wire following a symbol turned or moved far away could be stretched straight through the
  pins of other symbols when no simple way into its pin was clear (the symbol's own next pin
  right beside it), wiring them together. It now steps out beside both of its ends to find a
  clear square way.

## 0.32.4

**Fixed**
- Printing on some printers (a Ricoh on 11" x 17", for one) came out bigger than the preview
  and cut off on two sides. The drawing is now fit to the page the printer really draws on,
  so the print matches the preview.
- The Print window starts with the printer and paper you printed on last, instead of the
  printer's "Custom paper size".

## 0.32.3

**New**
- Fields work on any sheet, not just the title block: type {Project} or {Drawing number} in a
  text or multi-line text (on a title page, for example), or PAGE {Sheet} OF {Sheets} in a
  note. It shows the value on screen, printed and in PDFs and DXFs, and follows it when the
  value changes. Editing the text shows the braces again. Capitals don't need to match.
- The bill of materials keeps itself up to date, as the table of contents does: adding,
  erasing or retagging a part, giving it a catalog number, or adding, moving or renumbering
  sheets draws its sheets again in the same step (one Undo puts it all back). Moving a part
  or drawing wires leaves it as it is.
- The bill of materials lists only tagged parts. A device still waiting for its number (CR?)
  is listed; an off-sheet connector or ground is not. Each numbered terminal of a strip is a
  part of its own (TB1-1, TB1-2...).
- Its Sheets column lists pages smallest first, with Roman pages before numbered ones (i, ii,
  1, 2, 10). Panel materials does the same.
- Report sheets are titled in title case (Bill of Materials, Table of Contents). Older report
  sheets take their new titles the next time they are drawn (Update report sheets does it for
  all of them).
- Multi-line text has grips on the left and right sides of its box: drag one to make the box
  wider or narrower, and the text wraps again to fit.

**Fixed**
- Zoom extents now fits the drawing between the panels docked around it, with the sheet's
  border and title block, instead of leaving part of it under a panel.
- Fit on a bill of materials or table of contents page you had also drawn on picked a smaller
  scale than your drawing needed. It now measures only your drawing: the list is drawn again
  at its place on the paper at whatever scale the page gets.
- A report whose later pages were added while the sheets were renumbered could list old device
  tags, and a bill of materials could keep the room of a title block strip that had changed.
  Both are drawn again with what is current.
- A footprint with a device's tag typed on it but not linked to it kept the old tag when the
  device's page moved (a bill of materials page added before it, for example), so it named a
  device that no longer had that tag. It now follows the device's new tag.
- Move (and Ctrl+arrow) could leave a moved wire running straight through a pin of a symbol
  it wasn't moved with, joining the two without saying so. That move is now refused, and the
  command line says which pin.
- Trim could cut a wire at a line a hair from another wire or a pin (a column line of a bill
  of materials table, say), leaving its end so near it that it looked joined. It now stops
  short of it, as it does at a wire it only crossed.
- Lines or texts copied from a bill of materials or table of contents and pasted on one of
  its pages were taken away the next time the list was drawn again (at once, when parts were
  pasted with them). The list now takes away only what it drew itself.
- Scoot could lose track of a gauge label shared by wires of different colors lying exactly
  over each other: clicking it afterward picked only one of them. Each one is kept now.

## 0.32.2

**Fixed**
- Fan in/out from a connector's pins: on a sheet at a smaller scale than its symbols (an
  IO-Link master drawn full size on a sheet at 1:9), the middle pin's marker came almost on
  top of a corner pin's. Its wire now goes out as far as it needs to keep its marker a quarter
  inch from the others.

## 0.32.1

**New**
- Fan in/out works from a connector's pins, such as an IO-Link master's M12 port: while it
  asks you to select, click one of the port's pins. Every pin of that port is picked (click a
  picked pin to leave it out). Each pin gets a short wire out from the port with its marker on
  the end, numbered by the pin, and a line to the cable's point.

## 0.32

**New**
- Jumpered terminals with holes: a group of jumpered terminals is one connection point, and
  each terminal has as many wire holes as its block says (Block properties, Holes per terminal:
  2 to 8, 2 unless you change it). The source wire takes the first hole and the drops fill the rest, so
  24 two-hole terminals take 47 drops. Terminals on junctions numbers the drops that way
  (two drops can share a terminal number). The terminal plan, the device wiring list and the
  panel's terminal wire labels show which hole each wire is in, and Terminal count works out
  terminals from the holes. A group with more wires than holes is warned about and marked red.
- Sheets panel: drag sheets into a new order (click the lock button to unlock it first), and
  select several sheets to change their Sheet properties together (for example, set their
  page numbers to automatic) or delete them in one step.
- Scoot can move a wire's gauge and color label: with nothing selected, run Scoot, click the
  label (or its oval), then click where it goes along its wire. It stays there. An oval goes
  only where its wires run side by side. R puts the sheet's labels back where the program
  places them.
- Project properties, Wire layers: choose the wire layer a sheet starts on: the project's
  wire layer, the layer most of that sheet's wires are on, or the last one you picked.
- The Sheets menu is split into four: Sheets, Project, Terminals and Reports.
- Report sheet... (which adds a table of contents, bill of materials and other reports as
  sheets) now has a button on the Output tab, in the Reports group, with Update report sheets
  on its menu.

**Fixed**
- Project properties opens taller (three quarters of the screen) and wide enough for the wire
  layers table, whose columns can now be resized (double-click a divider to fit a column).
- With wire gauge labels turned off, or every labeled wire on a sheet erased, the ovals round
  bundles of wires stayed on the drawing (and in its DXF and PDF). They go with the labels now.
- Tag side's J (justify) moved an upright tag across and along. It now stays where it is.
- Typing a wire's number on another wire as a Source cross-reference, when that wire already
  had its source arrow, gave it a second one and split the wire. A wire keeps one source:
  Destination now adds just a destination arrow of its name, and a second source is refused
  with a message saying where the first one is.
- Scoot with everything attached could move a terminal sitting on the middle of a wire off
  that wire, leaving its pin with no wire (and the circuit through it open). Such a scoot is
  now refused with a message, as Scoot does when a wire would come off any other pin.
- Dragging a run of wire a long way could leave one of its new legs running through a
  symbol's pin (wiring it in) when no way around the pin was found. That drag is now refused,
  and the command line names the pin.
- A slanted wire whose moved end was pulled the last few thousandths onto a wire or pin (after
  Move, Stretch or a grip) was redrawn square, with corners halfway along, which on a long wire
  could run through another pin. It now stays slanted: only its end moves.
- A destination arrow whose pin sat on the end of one wire and the middle of another could
  give the source's wire number to one of them while its cross-reference read the other's. Both
  now take the wire that ends on the arrow.
- Carrying a bus on from its open ends and clicking its corner within its own width could end
  one of its wires on another, joining two circuits with a dot. That click is now refused.
- A bus tapped off wires drawn slightly off the grid could run its wire 1/128" beside a
  terminal's pin: it looked joined and wasn't. A bus wire that would pass that close to a pin
  or another wire's end without joining it is now refused, and the command line says which.
- Trim between two cutting edges a hair apart (a wire drawn across a symbol's arcs) left the
  wire's two pieces 0.01" apart: cut, but looking whole. Such a cut is now refused, and the
  command line says why.
- Ladder rungs on a page numbered in Roman numerals were numbered as if it were a numbered page
  (page ii's rungs 200, 201..., the same as page 2's), so a cross-reference to rung 201 could
  point to the wrong page and its PDF link go nowhere. A Roman page's rungs are now the page
  and the rung from 00 (ii00, ii01...), as its wire numbers are.
- A report of several pages whose first page has a size of its own gave the other pages that
  size but left them marked as following the project's, so the next change in Project
  properties resized them: the report could lose a page and renumber every sheet after it,
  with its device tags. Every page of a report now has its first page's own size, marked so.
- Unlock (Lock numbers...) on device tags locked while their sheet was another page left them
  with the old page's number until some later change to the sheets. They now take their
  sheet's page when unlocked.
- Terminal strips: a terminal with no number yet, on a junction of the same wire as a
  numbered terminal of its strip, showed no jumper once numbered in the window, yet OK saved
  one. The window now shows that jumper (J1) as soon as both terminals have numbers.

## 0.31.18

**New**
- Fan in/out (FAN; Draw menu, and the Schematic tab's On the wire group): select the wires of a
  cable's conductors and click where they meet. Each wire gets a numbered marker, with a line
  drawn to that point, and you give the cable a name (W2101 is offered). Do the same at the
  cable's other end with the same name: markers with the same number become one wire, with one
  wire number through.
- The pull list gives those conductors the cable's name.

## 0.31.17

**New**
- The Windows setup and KanzonasCAD.exe are now code-signed, so Windows shows who published
  them instead of "Unknown publisher". While the signature is new, SmartScreen may still warn
  for a while: More info, then Run anyway.

**Fixed**
- Terminal strips... opens faster on projects with many terminals.

## 0.31.16

**New**
- The light of an illuminated pushbutton or emergency stop: **Pushbutton lamp** and
  **Pushbutton lamp with color letter** (Library, JIC/Pushbuttons and switches). It belongs to
  the pushbutton as a contact block does: it takes its tag, uses its footprint, and is listed
  under it as LAMP 10-D3.
- A lamp block of your own can be one too: in Block properties, make it a contact of another
  device with contact type **Lamp**.
- A pilot light already placed can't be turned into one: erase it and place a Pushbutton lamp
  at the same point (its wires land on it again), then pick the pushbutton.

**Fixed**
- With wire numbers taken from PLC I/O addresses, a PLC module with no SLOT left its wires
  numbered by page with no word why. The command line now says so ("PLC1503 has no SLOT:
  the wires on its I/O points take page numbers") as soon as a wire lands on one of its
  points. Double-click the module and type its SLOT.

## 0.31.15

**New**
- Roman page numbers for more kinds of sheets: Project properties, General tab, **Page
  numbers i, ii, iii...** has a tick each for Panel, Report (bill of materials, wire list...)
  and Other sheets (cover, title page, notes). The panel tick moved here from the Panel tab.
- Each sheet can choose for itself in its Sheet properties: **Page numbers** as the project
  says, i, ii, iii..., or 1, 2, 3...
- In the Properties panel, a number stepped with its arrows, the Up and Down keys or the mouse
  wheel takes effect at once. A typed number still waits for Enter.
- The user manual (F1) opens in a window of its own: keep it open beside your drawing, or on
  another screen, while you work. F1 again brings it to the front. (From 0.31.14, which was
  built but not published: it comes to you in this release.)
- **Save as PDF...** at the foot of the manual saves the whole manual as a PDF.

**Fixed**
- The manual's description of the sheet grid now says that places can go by ladder rung
  (6-01) instead of grid zone (6-D1).
- A terminal block of several terminals on the schematic (a 3-phase terminal with PE) now
  matches the separate terminal footprints on the panel: each of its terminals has its own
  number (1, 2, 3, 4 to start), and the footprint with the same number is that terminal's.
  The wiring list finds them, and the panel's terminal wire labels show their wires.
- To number a block's terminals otherwise (5, 6, 7, 8 on a strip, say), select it and type
  them in the Properties panel's **Terminal numbers**.
- A terminal tagged with a strip's tag alone (TB901) now gets that strip's next number
  (11 when 1 to 10 are used). Before, it got no number at all.
- A terminal number used twice on one strip is now marked red on the drawing and named on
  the command line, as a duplicate tag is.
- Project properties was taller than some screens, hiding settings at the bottom of a tab.
  Each tab now scrolls.
- A terminal block footprint got no terminal number unless its name said "Terminal". A
  footprint with the tag prefix TB, or a TERM attribute, is now a terminal whatever its name,
  and its Terminal number shows in the Properties panel.

## 0.31.14

**New**
- The user manual (F1) opens in a window of its own: keep it open beside your drawing, or on
  another screen, while you work. F1 again brings it to the front.
- **Save as PDF...** at the foot of the manual saves the whole manual as a PDF.

**Fixed**
- The manual's description of the sheet grid now says that places can go by ladder rung
  (6-01) instead of grid zone (6-D1).

## 0.31.13

**Fixed**
- Terminal strip list: each pin now shows its own wire's number. Terminals on wire junctions
  show the run's number on one pin and the branch's tap number (10004-1) on the other, not
  10004 twice.
- Terminal strip list: a terminal block of several poles (a 3-phase terminal with PE) is
  listed a row per pole, in the block's own pin order: 7 (1-2), 7 (3-4)...

## 0.31.12

**New**
- Color... is on the Home tab's Layers group too, as on the Schematic and Panel tabs.

**Fixed**
- Moving the mouse over a hatch was very slow. A hatch under the cursor now glows along its
  outline with its pattern lines lit thin, and moving over it is quick again.
- Terminal strips: picking terminals on a jumper the drawing makes together with others,
  Remove jumper now says which ones stay jumpered and why; take a terminal off the wire to
  part them.
- UDT properties applied to all is about twice as fast again.
- A tap off a wire whose number you typed could get another wire's number (1051) when that
  wire itself became a tap. It now counts from the typed number (105-a).
- The wiring list now always lists pins that read alike (PLC201:04 and PLC201:4) in the
  same order.
- Properties: typing a tag with several objects selected, a source arrow among them, now
  always says to select the arrow alone.
- Scoot with everything attached no longer slides a wire through another symbol's pins: the
  wire takes a way around them, as with Move and Stretch.

## 0.31.11

0.31.10 was not released; its changes are in this version.

**New**
- Table of contents: Sheets > Report sheet... > Table of contents adds a contents page at the
  front of the set, listing every sheet's page, title and revision. Its pages are numbered
  i, ii... so no schematic page renumbers, and it keeps itself up to date as you add,
  remove, move or rename sheets.
- Panel pages can be numbered apart from the schematic pages: tick "Number panel sheets i,
  ii, iii... apart from the others" in Project properties (Panel tab). Panel sheets then
  number i, ii, iii and the schematic sheets 1, 2, 3, so adding a panel page never changes a
  schematic page's number, wire numbers or tags. Grid references, cross-references, title
  blocks and reports show the Roman page (ii-D1).

**Fixed**
- Terminal strips: Remove jumper no longer seems to take off a jumper that terminals on one
  wire's junctions always have (the button now stays grayed for them).

## 0.31.10

**New**
- Panel pages can be numbered apart from the schematic pages: tick "Number panel sheets i,
  ii, iii... apart from the others" in Project properties (Panel tab). Panel sheets then
  number i, ii, iii and the schematic sheets 1, 2, 3, so adding a panel page never changes a
  schematic page's number, wire numbers or tags. Grid references, cross-references, title
  blocks and reports show the Roman page (ii-D1).

**Fixed**
- Terminal strips: Remove jumper no longer seems to take off a jumper that terminals on one
  wire's junctions always have (the button now stays grayed for them).

## 0.31.9

**New**
- Tag side (Library menu): select symbols and put all their tags on one side at once (Left,
  Right, Above or Below), back as the block has them (Default), or change just their
  justification (Left, Center, Right). A terminal's number moves with its tag.

**Fixed**
- A terminal placed on a junction now keeps its tag and number off the wires: on the
  right-hand rail of a ladder they go on the right, where there is room.

## 0.31.8

0.31.7 was not released; its changes are in this version.

**New**
- Title blocks can show the sheets around each sheet: {Next sheet}, {Prev sheet} (or
  {Previous sheet}), {First sheet} and {Last sheet} give those sheets' page numbers, and are
  empty where there is none. With panel sheets numbered i, ii in front, {Sheet} OF
  {Last sheet} gives "12 OF 40" while {Sheets} still counts every sheet.
- A terminal dropped on a wire junction (a tee, or a cross with a dot) now sits right on
  the junction in place of the dot. No wire is cut: every wire there lands on it, the run
  on one side and the branch on the other, and the branch keeps its tap number (10004-1).
  Terminals of one strip on the same wire are jumpered, and Terminal count counts the
  terminals you placed.
- Terminals on junctions (Sheets menu): puts a strip's terminals on many junctions at once,
  the ones your selected wires branch off from, or on sheets you pick, every junction on
  the wire numbers you type. They are numbered in order along the bus.

**Fixed**
- Trimming a wire where it only crossed another wire no longer leaves its end on that wire
  (which connected them with a dot): the end now stops just short of it.
- When inserting a contact or terminal, the "Belongs to" prompt now shows "on its own" as
  the default, matching what Enter does.
- A footprint you insert now gets its block's catalog number, manufacturer and
  description, also when you set them with Block properties in the project. If it is
  linked to a device with a different catalog number, the device's is kept and you are
  told.

## 0.31.7

**New**
- A terminal dropped on a wire junction (a tee, or a cross with a dot) now sits right on
  the junction in place of the dot. No wire is cut: every wire there lands on it, the run
  on one side and the branch on the other, and the branch keeps its tap number (10004-1).
  Terminals of one strip on the same wire are jumpered, and Terminal count counts the
  terminals you placed.
- Terminals on junctions (Sheets menu): puts a strip's terminals on many junctions at once,
  the ones your selected wires branch off from, or on sheets you pick, every junction on
  the wire numbers you type. They are numbered in order along the bus.

**Fixed**
- Trimming a wire where it only crossed another wire no longer leaves its end on that wire
  (which connected them with a dot): the end now stops just short of it.
- When inserting a contact or terminal, the "Belongs to" prompt now shows "on its own" as
  the default, matching what Enter does.
- A footprint you insert now gets its block's catalog number, manufacturer and
  description, also when you set them with Block properties in the project. If it is
  linked to a device with a different catalog number, the device's is kept and you are
  told.

## 0.31.6

**Fixed**
- A symbol moved (or rotated, aligned, stretched) next to other symbols could still drag one
  of its wires through another symbol's pin, joining two circuits, when the usual ways were
  all blocked. Its wires now look for any square way through the gaps between the pins
  before falling back to a slanted piece, and may come back onto the wire at a pin it
  already ran through.
- Stretch could run a wire through a pin when the window caught both of its ends but not its
  corners.
- A dragged or stretched wire could stop a hair (0.0024") short of another wire's end, so
  the two looked joined and weren't. Such ways are now avoided.

## 0.31.5

**Fixed**
- Security: the DWG reader (ezdwg) is updated to 0.22.0, which checks DWG files more
  carefully for damage before reading them.

## 0.31.4

**Fixed**
- Moving a symbol whose wire has another wire teed onto it no longer drags that wire
  straight through the pins of a symbol in its way. The wire now goes around them and
  comes back in at the tee, so nothing is wired together by accident.

## 0.31.3

**Fixed**
- The Schematic tab's "Freeze sheet" button is now called **Freeze xrefs**. It only ever
  froze a sheet's cross-references; to keep a sheet's wire numbers and device tags as they
  are, use Lock numbers....
- Dragging a wire's run sideways no longer takes a pin off the wire: when the run beside it
  got longer and had to go round other pins, its way round could skip a pin that was on it.
  The way round now comes back in before that pin.

## 0.31.2

**Fixed**
- Dragging a wire's run sideways no longer runs its legs through another symbol's pin, which
  joined two circuits. The legs take another square way, else go round the symbols. A run
  dropped right across a pin isn't moved, and the command line names the pin.
- Dragging a wire's end with its grip no longer passes the wire through pins on the way. The
  end still lands where you drop it, on a pin too.
- The first bus drawn on a sheet at another scale than 1:1 (1:50, say) put its wires almost on
  top of each other, and the next bus on a 1:1 sheet did the same. A bus now starts 1/2 inch
  apart on paper on every sheet, as the manual says.

## 0.31.1

**New**
- M12 connectors: a 5-pin A-coded one for sensors and a 4-pin D-coded one for Ethernet. Each has
  a schematic symbol (tagged X) and male and female panel footprints drawn to scale as seen
  from the mating side, numbered as the makers number them. The descriptions give the usual
  cable colors.
- Number terminal footprints (Panel tab, Terminals): select a strip's terminal block
  footprints and they are numbered TB901-1, -2, -3... along their DIN rail, each linked to the
  schematic terminal of its number.
- A Terminal clicked on or near a tee goes with its pin on the tee and turns along the drop:
  the rail stays whole and the drop leaves from the terminal's other pin.
- Typing TB901-1 as a terminal's tag makes it terminal 1 of strip TB901. Update numbers offers
  to convert terminals and footprints tagged that way before.
- The numbering order (across then down, down then across, or along the wires) is set for the
  whole project in Project properties, Schematic. A sheet can still choose its own; new sheets
  follow the project. Projects saved before number exactly as they did.
- A footprint label's angle can be set once in its block (all breakers vertical, say).
- Library symbols can be marked "No footprint needed" (motors and local disconnects are).
- Moving a footprint's DIN rail point in Edit block asks whether to keep the copies already on
  a rail on it; Yes moves them back onto their rail.
- Adjacent terminals of one strip are tagged once on the panel, each showing its number.
- A terminal footprint whose block has no pins: the command line says so once and how to add
  them.

**Fixed**
- Moving a symbol no longer drags its wires through the pins of the symbols nearby. A wire
  that can't keep its shape takes another square route, going round the symbols if it must,
  and only takes a slanted piece where no way round is clear. Stretch does the same.
- A sheet drawn around its title block, with nothing on it, no longer says it doesn't fit, and
  Print no longer asks about it. Fit and the Sheet scale window leave such a drawing where it
  is.
- The orange missing-footprint marks never print.
- The message refusing a source arrow name used on another wire says what you can do.

## 0.31

**New**
- New projects number wires with the page number and two digits: 601, 602 on page 6. When a
  page would get its 100th wire number, KanzonasCAD asks whether to switch the project to
  three-digit wire numbers (6001); at the 1,000th, to four (60001). Yes renumbers every
  numbered wire in one step of Undo, keeping its page and count; locked numbers stay as typed.
  No leaves the new wires without a number. Project properties, Schematic, Wire number digits
  changes it later.
- Projects saved with earlier versions keep their three-digit wire numbers (6001); nothing in
  them changes.
- Device tags: with three-digit counts, the 1,000th device of a letter on a page asks whether
  to switch to four (CR10001). Project properties, Schematic, Tag count digits sets 2, 3 or 4.

**Fixed**
- The 1,000th wire on a page no longer gets a number that reads as another page's (11000 on
  page 1 read as page 11).
- A source arrow given another wire's number, answered Source or Destination, no longer
  renumbers its wire while keeping its old name when arrows of that name are on a third wire:
  it is refused, with a message, and nothing changes.
- Terminal strips: moving terminals that have no number yet among themselves no longer says
  the strips changed when nothing did.
- The Insert object snap now finds a block's insertion point when it lies away from the
  block's drawing and pins.
- A junction dot could stay behind after one of two wire ends a hair apart was taken away
  (Clean up wires, Erase); it now goes, as it does when the sheet is opened.

## 0.30.9

0.30.8 was not released; its changes are in this version.

**New**
- Copies leave what you typed blank for you to type again: a locked device tag (it shows CR?),
  a locked wire number, and the names of arrows and off-sheet connectors. A copied source
  arrow takes its new wire's number. Automatic tags and wire numbers still get the next free
  one.

**Fixed**
- Destination arrows now always carry their source's wire number, also when the source is
  renamed away from another source of the same name. A number typed on a wire before a
  destination arrow joined it to its source no longer takes over the source's number, on the
  source's own page too (it already gave way on other pages).
- Save circuit: a circuit saved with Enter as its base point is placed with its pins on the
  grid, so wires drawn to them join.
- A rung copied with its source arrow no longer takes the original wire's number. A source
  arrow always takes its own wire's number, and its destinations follow it. Renumber sheet or
  Update numbers puts right projects already saved that way.
- Two source arrows with the same name on different wires are now marked as duplicates ("two
  sources named 9003").
- A source arrow name already used by arrows on another wire is refused, whichever answer you
  give. Moving terminals with no number among themselves in Terminal strips no longer counts
  as a change.

## 0.30.8

**New**
- Copies leave what you typed blank for you to type again: a locked device tag (it shows CR?),
  a locked wire number, and the names of arrows and off-sheet connectors. A copied source
  arrow takes its new wire's number. Automatic tags and wire numbers still get the next free
  one.

**Fixed**
- A rung copied with its source arrow no longer takes the original wire's number. A source
  arrow always takes its own wire's number, and its destinations follow it. Renumber sheet or
  Update numbers puts right projects already saved that way.
- Two source arrows with the same name on different wires are now marked as duplicates ("two
  sources named 9003").
- A source arrow name already used by arrows on another wire is refused, whichever answer you
  give. Moving terminals with no number among themselves in Terminal strips no longer counts
  as a change.

## 0.30.7

**Fixed**
- Import blocks from folder: putting many blocks in the library is quicker on a busy Windows
  disk, and the window keeps answering while the writing starts. A crash in the middle, or
  Cancel, still never leaves a half-written block file.

## 0.30.6

**Fixed**
- Opening a big project and working out its wire numbers, terminal plan, pull list and reports
  is faster: the wires' connections are worked out about three times as fast the first time.

## 0.30.5

**New**
- More than 99 devices of one letter on a page: when the 100th would be numbered, KanzonasCAD
  asks whether to switch the project to three-digit tag counts (CR1001, CR1002 on page 1). Yes
  retags every numbered device in one step of Undo; No leaves the new devices without a tag
  (CR?). Project properties, Schematic, Three-digit tag counts switches it later.

**Fixed**
- The 100th device of a letter on a page no longer gets a tag that reads as another page's
  (CR1100 on page 1 read as page 11), and the devices after it are no longer all given the
  same tag.

## 0.30.4

**Fixed**
- The first edit after opening a big project no longer pauses while near misses are checked on
  every sheet.

## 0.30.3

**Fixed**
- With Number wires on PLC I/O points by their address on, a wire on two PLC points could take
  the same address as another wire even though its other address was free. It now takes an
  address no other wire has. Two wires share one only when there is no other, such as two
  modules in one slot, and they are marked as duplicates.

## 0.30.2

**Fixed**
- In a project of IEC 60617 symbols, a terminal not on a strip yet now shows as X? in the wire
  list, pull list, terminal strip list, terminal plan and device wiring list, and in their report
  sheets, Excel and PDF files, as it does on the drawing. They said TB? before.

## 0.30.1

**Fixed**
- A contact left behind when you erase its device (a relay coil, an overload relay) keeps its
  tag, and new devices no longer take that tag. Before, the next new device of that letter got
  it, and the contact moved onto that device (an overload contact could end up on fuses). To
  put the contact back on a device, type its tag on that device.

## 0.30

**New**
- UDTs: circuit types such as a whole motor circuit, with choices (a manual motor starter or
  fuses), optional parts (line and load reactors) and ratings. Library > Insert UDT... places
  one as ordinary devices and wires, each with its own tag and wire numbers. UDT properties...
  changes its choices, horsepower and ratings and rebuilds it in place; what stays keeps its
  tags.
- Two motor circuits are built in (VFD, and full-voltage starter). Make your own with Make
  UDT..., or from a saved circuit.
- Ratings are worked out from the NEC motor tables (full-load current; fuse, breaker and
  disconnect sizes). You can type over any of them, and each placed circuit keeps its own
  unless you apply them to all. Update from UDT... brings placed circuits up to a changed UDT,
  showing what will change first.
- Copying a placed UDT (Copy, Ctrl+C and Ctrl+V, Ctrl+drag, Duplicate sheet, or into another
  project) makes a new one with the same choices and ratings and its own tags and wire numbers.
- Insert UDT asks which terminal strip its terminals go on (one of the project's, a new one, or
  none yet) and numbers them from that strip's next free numbers. It remembers your choice.
- In an IEC project, UDTs are placed with IEC symbols wherever one exists, tagged with IEC
  letters (Q, F, M, T...).

**Fixed**
- Terminal strips: numbering a terminal that had no number no longer shows it in a different
  place from where the strip puts it.
- Sheets at a large scale (such as 1/4" = 1'-0") open much faster and use far less memory: a
  project with many of them could use hundreds of megabytes just to open.
- A circuit a hair off the grid (copied from an odd point): a bus landed on its pins now runs
  in line with its wires instead of a few thousandths beside them, and a position typed in the
  Properties panel keeps it in line with them too.
- A name typed for a source arrow that the arrows of another wire already have (in capitals or
  not) is now refused with a message, unless you make it a cross-reference. Before, its wire
  took the number but the arrow and its destinations kept their old name.
- Terminal strips: a jumper to a terminal that has no number yet is no longer shown as if it
  were kept (a jumper takes two numbered terminals).

## 0.29

**New**
- Saved circuits: select part of a schematic and use Library > Save circuit... to keep it in your
  library with a name and category. Library > Insert circuit... shows your circuits with
  pictures and places one whole. Its devices get new tags for the sheet, its contacts stay
  linked to their own coils, and its wires get the sheet's numbers. Rename or delete circuits
  in the same window.
- More Allen-Bradley: symbols for a motor protection circuit breaker (140M), an electronic
  overload (E300/193), a 3-position selector switch and a pilot light showing its color, and
  ControlLogix, CompactLogix, Compact 5000 and POINT I/O modules. PowerFlex 525 footprints by
  frame, and about 60 built-in parts by catalog number (100-C, 140M, 700-HA, 800F, 1492,
  1606, PowerFlex 525, PLC modules) that Assign part offers.
- PLC modules show their real terminals: the screw number with the input or output beside it
  ("11  IN 8"), plus the commons, supplies and unused terminals, taken from Rockwell's wiring
  diagrams. CompactLogix 1769 terminals are numbered by position from the top, because Rockwell
  doesn't print numbers on them. Wires on a PLC point are still numbered by its address, and
  the device wiring list and terminal wire labels name the screw (PLC1:11).
- IEC symbols: set Symbol standard to IEC 60617 in Project properties and Insert symbol offers
  IEC symbols (coils, contacts, pushbuttons, breakers, fuses, overloads, motors, lamps,
  transformer, terminals, protective earth). Existing projects stay JIC.
- In an IEC project, devices are tagged with IEC 81346-2 letters: K for relays, timers and PLC
  modules, Q for contactors, breakers and disconnects, S for pushbuttons and selector switches,
  B for limit, pressure, temperature and float switches, F for fuses and overloads, P for pilot
  lights, M for motors, T for transformers, power supplies and drives, X for terminal strips. A
  device with no tag yet shows its letter and a question mark (K?, X?).
- Changing a project's Symbol standard asks whether to retag the unlocked devices with the new
  letters: Yes retags them all in one step you can undo (CR601 becomes K601, TB601 becomes X601
  with its terminals; contacts and cross-references follow, locked tags stay), No keeps their
  tags, Cancel changes nothing.

**Fixed**
- IEC and Allen-Bradley contacts now show their pin numbers (13-14) on the drawing, as JIC ones
  do.
- In a narrow window every ribbon button now shrinks to its icon: Wire color label, Dimension
  units, Edit array and Block tab kept their names, so the Schematic tab could run off a
  1000-pixel-wide window.
- Import blocks from folder stays responsive while it reads the drawings, even when the disk or
  a virus scanner is slow to open them, and a large DWG no longer freezes the window while it's
  read.

## 0.28

**New**
- Device wiring list... (Sheets menu; Panel and Output tabs): every device and terminal, pin
  by pin, with its wire number, size, color and layer, where the wire goes (CR101:A1, across
  sheets) and where the pin is on its panel footprint. Save it as CSV or Excel, or draw it on
  a report sheet.
- Terminal wire labels (Panel tab): on a panel sheet, each footprint terminal is labeled with
  its wire number and where it goes, such as 6001 → CR101:A1. The labels follow every change
  to the schematic, stay readable when a footprint is turned, and print. Their size is in
  Panel settings.
- A footprint's terminals are its block's pins, named as the device's. The program's own
  terminal blocks, breakers, fuse holders, contactors, overload relay, motor protector and
  disconnect now have them. A footprint without them is named in the wiring list and on the
  command line.
- A terminal block's footprint can be a strip's terminal: type TB1-4 when placing it, or set
  its Terminal number.
- Contacts are numbered as they are placed, the way contactors and relays are marked: a
  device's first NO contact 13-14, its first NC 21-22, then 31-32, 43-44 and so on; timed
  contacts 17-18 and 25-26; overload contacts 95-96 and 97-98. The numbers show beside the
  contact, in the list under its coil (NO 13-14 6-D3), in Trace and in the wiring list. A copy
  on the same device takes the next free pair. Type your own in Pin numbers (double-click the
  contact, or the Properties panel). Drawings made before keep their 1 and 2.
- The contactor footprints have their auxiliary contacts 13-14 and 21-22, the overload relay
  95-96 and 97-98, and the relay and timer footprints now have their coil and contact screws, so
  terminal wire labels and the wiring list find them.

**Fixed**
- A bus that fans onto a device's pins no longer leaves a wire that runs out and straight back
  over itself (a hidden corner).

## 0.27.3

**Fixed**
- Typing a name for a source arrow on a numbered wire (Tag in the Properties panel, or its
  attributes window) now renumbers the wire, as typing the number on the wire does: the wire
  takes it, locked, and its destination arrows follow. If another wire has that number, you
  are asked whether it is a cross-reference. One Undo takes it all back.
- Typing a new name for a destination arrow linked to its source now pairs it with the source
  of that name. Before, the old name came straight back.
- Importing blocks from a folder no longer makes the window pause now and then on a slow or
  busy disk.

## 0.27.1

**New**
- Terminal strips... (Panel tab; Sheets menu): a window listing your terminal strips. Pick one
  to see its terminals in order, with the wire numbers on each side and the device and pin
  each wire goes to. The internal side is wired inside the panel, the external side goes to
  the field (from the sheets' and devices' locations).
- In that window you can move terminals up and down, renumber the strip in its new order, add
  and remove spare terminals, add and remove jumpers, and type a terminal's number. OK puts
  the changes on the drawing in one step, so one Undo takes them back.
- Terminal plan... (Sheets menu; Output tab, under Terminals): every strip, terminal by
  terminal: the internal and external wires and where they go, and the jumpers. Save it as
  CSV or Excel, or draw it on report sheets with Report sheet....
- Wire ends and pins that almost touch a wire without connecting are marked in red on the
  drawing, and the command line says where. This happens most with symbols turned to odd
  angles, whose pins are off the grid. Move them apart, or join them with the snaps, and the
  mark goes.

**Fixed**
- Showing the tag of a contact block joined to its pushbutton or selector switch by the
  dashed line (Tag in the Properties panel, or Shown on the drawing) did nothing: the line hid
  it again at once. It now stays shown until you hide it.
- Move and Copy left a wire end that landed a few thousandths of an inch from another wire or a
  pin without joining it, so it looked connected and wasn't. Such an end is now put on it, as
  Stretch and grips already did.
- Importing a big folder of blocks (Import blocks from folder...) no longer slows to a crawl on a
  busy or slow disk: the blocks are written several at a time.

## 0.26

**New**
- Export to PDF asks for color or black and white in its window (Save as type), and remembers
  your last choice.
- After Ctrl+V, press Enter instead of clicking and the pasted objects go exactly where they
  were copied from, even on another sheet.
- Dashed polygon (Draw menu; Schematic tab, under Dashed box): a dashed outline of any shape.
  Click its corners, then Enter or C. It has the same note and Belongs to window as a dashed
  box.
- Join (Modify menu, Home tab; type J): lines, arcs and polylines that touch end to end become
  one line, arc or polyline. The command line tells you what couldn't be joined and where:
  gaps, overlaps and branches.
- Bus: W (or right-click, Swap 1 and 3) lands phase 1 on the device's third pin and phase 3 on
  its first, to run a motor backward. The wires cross over just before the pins, and you see
  it before you click. Right-click in Bus now opens a menu (Enter is first).
- Point at a symbol or footprint and the status bar shows its tag and its X and Y. In the
  Properties panel, type a new Position X or Y to move it.

**Fixed**
- The window no longer freezes for a moment now and then while you work on big projects.
- Exporting over a PDF that is open in Adobe (or a spreadsheet open in Excel) used to fail
  without a word. Now a message says the file is probably open in another program, and your
  old file is left as it was.
- A footprint's label lines, all hidden and shown again, now come back at the right size.

## 0.25

**New**
- Properties panel (Ctrl+1, or View > Properties panel), like AutoCAD's Properties palette: it
  stays open beside the drawing and shows what you select, so you don't have to double-click
  or right-click each time. Change a field there and it applies at once (Enter, or click
  away); Undo takes it back.
- It shows a symbol's or footprint's tag, description, attributes and each text line (shown
  or not, its size, its angle, keep readable), a wire's number, lock, gauge and color label,
  a text's wording and height, a line's length and angle, and for anything its layer, color,
  position and rotation.
- Select several and a field they share shows their value, or *varies*; set it and they all
  take it in one step. It never holds up the drawing: it fills a moment after you click.
- Devices without a footprint: every schematic device that no panel footprint stands for yet
  is framed in orange on the drawing, and the status bar counts them ("12 devices without a
  footprint"). Click the count for the list; double-click a row to go to the device. It is
  also a report (Sheets menu, Output tab), a report sheet, and saves as CSV or Excel.
- Contacts, off-sheet arrows and other drawing aids are left out, and so are devices in the
  field (a Location called FIELD, or one no panel sheet has). Tick "No footprint needed" on a
  device (double-click it, or in the Properties panel) to leave it out too. Project
  properties, Panel, turns the orange marks off.
- Explode is on the Home tab, and on the Block tab while you edit a block (to take apart a
  block placed inside it). Block properties... is back beside Edit block on the Schematic and
  Panel tabs.
- Footprint label text sizes, line by line: in Block properties a footprint has Label text
  sizes, a size for its tag, part number, each rating and the rest. Leave one blank to use
  the project's Footprint label height. A placed footprint can have its own sizes over its
  block's (double-click it: Text size in Shown on it); with other footprints selected, they
  can take the same sizes in one step. The sizes are on paper, so they print the same on a
  1:4 panel sheet.

- A project open for editing is marked as such. Opening it in a second KanzonasCAD, on your
  computer or someone else's, says who has it open and since when, and offers Open read-only
  (the default), Open anyway or Cancel. Read-only, "(read-only)" shows in the tab and title,
  and everything works but saving over the file: Save As makes your own copy, which you can
  edit. File > Reopen for editing opens it for editing once the other copy has closed it.
- A note left by a KanzonasCAD that crashed on this computer is taken over without asking. A
  project in a folder you can't write to opens read-only, and the command line says why.

**Fixed**
- Turning a footprint label line (its Angle) now stays: it went back to how the footprint was
  turned. A turned line turns with the footprint and is kept readable (180 is drawn as 0, 270
  as 90); untick Keep readable to draw it exactly at its angle.
- A symbol and a footprint with the same name now stay apart everywhere: Make block, Import
  I/O list and Save to library as part could still put one in the other's place. Lists,
  reports and labels show the name you gave it, not "name (footprint)". A project where one
  already took the other's place gets the lost one back from your library when it opens.
- A cross-reference to something exactly half a rung below a ladder's last rung named a rung
  past the end (763 under a ladder ending at 762); it names the last rung now.
- Trim on a closed polyline clicked right where something crosses it now cuts it: it lit the
  whole loop as cut away and then kept it all.
- Make block now tags the device it places (CR101), as Insert does; it had no tag, and a
  copy of it locked with Lock numbers stayed without one, so a footprint linked to it showed
  no tag.
- In a PDF export, a frozen sheet's out-of-date reference to a place outside the zones ("2-?")
  now links to that sheet.
- Import I/O list no longer puts a module over a large title block: it is moved clear of it,
  or the sheet gets a scale it fits at.
- One piece of a block in a color of its own (a small rectangle, say) now stays that color
  after Save block: every copy draws it in that color and the rest of the block in the copy's
  color. It went back to the copy's color. Make block keeps such a color too. The Block tab has
  Color, and the Properties panel's Color works in a block's tab.

## 0.24

**New**
- Import blocks from folder... (Library menu): bring the blocks you made yourself in AutoCAD
  or AutoCAD Electrical into your KanzonasCAD library in one go. Pick a folder of DWG and DXF
  files (and its subfolders if you like) or a single drawing.
- A file saved as one block comes in under the file's name; a drawing holding many named
  blocks gives each of them.
- A window lists every block found with a picture of it, whether it is a schematic symbol or a
  panel footprint (change it if the guess is wrong), how many pins it has and whether its name
  is already in your library (skip it, replace it, or keep both). Files that can't be read are
  listed with the reason, and the rest still come in.
- Pins come from AutoCAD Electrical's wire connection points (X1TERM01...), named by their
  terminal numbers, and the tag goes where TAG1 was. Drawings in millimeters are scaled to
  inches.
- Choose the category (Imported to start) and which library folder they go to. Cancel while
  they go in leaves your library as it was.

## 0.23.2

**Changed**
- The Trace button (Schematic tab, View tab, and Trace panel in the View menu) now shows and
  hides the Trace panel, and shows checked while the panel is open. If the panel is open but
  behind another panel's tab, the button brings it to the front instead.
- Ctrl+E always opens the Trace panel, or brings it to the front; it never closes it.

**New**
- With several things selected, Trace lists the one you picked last. After a window or a
  lasso, it lists the device (or else the wire) nearest the top left of what you caught. The
  line at the top says how many others are selected: "CR101 — 5 places (and 4 others
  selected)".

## 0.23.1

**New**
- Cross-references are links in an exported PDF: click "NO 2-F3" under a coil, "1-B2" under a
  contact, or an arrow's "2046 / 7-A2", and your PDF reader goes to that page, zoomed in on the
  contact, coil or other arrow.
- A text listing several places (an off-sheet connector's "7-A2, 8-B1") has a link for each.
- A reference to a sheet left out of the PDF has no link.

## 0.23

**New**
- Trace (Ctrl+E): select a device, a wire or a PLC point and press Ctrl+E to see every place
  it is in the project, on every sheet, in a panel along the bottom of the window: a coil and
  each of its contacts (NO or NC), its footprints; a wire on every sheet with its arrows and
  the pins and terminals it lands on; a PLC point with input or output and its address.
- Double-click a row, or press Enter on it, to go there: the sheet is shown and the object
  selected in the middle of the screen. Up and Down move through the rows.
- While the panel is open it follows what you click, so you can keep it open while you work.
  Drag it to the left or right side if you like it there; it stays where you put it.
- Trace never holds up the drawing: it fills in while you keep panning, zooming, selecting
  and drawing.

**Fixed**
- Use as title block on objects off the sheet's paper made a title block drawn off every
  sheet, and report sheets and imported I/O lists then came out with empty cells or past
  their frame. It now says to move the title block onto the sheet first.
- Dragging a run of wire by its middle grip onto the far end of a short wire ending on it left
  that wire as a single point; it is now taken away, as Clean up wires does.
- A symbol turned upside down (180 degrees) and placed by one of its pins could put that pin a
  hair (0.0000000000000002") off the point you picked. Quarter turns are now exact, so the pin
  lands exactly on it.
- Terminal count could list a tap that touches two wires in the other wire's row, not the row of
  the number it carries (1047a4's row listing 1030b and its taps). Each tap is now in the row of
  the wire its number comes from.
- Moving a ladder could change its rung spacing by a hair (0.49999999999999994" for 0.5"); it
  now stays exactly as it was.
- A report sheet with little room (for example on a portrait sheet with a wide title block
  strip) shrank every column alike, so short columns such as a BOM's Item number could come
  out empty. Wide columns now give up room first, and short ones keep what they need.

## 0.22.4

**New**
- Tap numbers can end in -1, -2, -3 (2007-1, as before), a, b, c (2007a) or -a, -b, -c
  (2007-a): Project properties, Schematic, Tap numbers end in. A sheet can choose otherwise
  (Sheet properties), and so can a single tap (double-click it: Wire number window).
- A tap off a tap takes the other kind: 2007-1a, 2007a1, 2007-a1. Letters are lowercase, so a
  tap isn't mistaken for a distribution outlet's 2007A.
- Title blocks you keep: Save as title block... (in the title block's tab) keeps yours in your
  library by name; Title blocks... (Sheets) puts one in any project, a ready-made one (corner,
  right-hand strip or bottom strip) or one of yours. Undo puts the old one back.
- Your logo in the title block: Picture or SVG is on the Title block tab.
- Wire colors in the gauge labels on every wire at once (16 AWG BLU): Project properties,
  Schematic, "...and its color". Wire color label still turns it on or off for single wires.
- A new version is now announced as in KanzonasPDF: a notice at the bottom of the window (no
  window pops up) with What's new, Update now, Download, Skip this version and Later.
- Help > Check for updates... (and What's new) shows what's new since your version, what Update
  now does for your copy, and the buttons Update now, Download and Later.
- While the new version downloads, a window shows its progress, with Cancel.

**Changed**
- A tap three levels down is now 2007-1a1 (it was 2007-1aa).
- Edit title block opens the title block in a tab of its own, as Edit block opens a block, with
  a Title block ribbon tab. Save title block (or Ctrl+S) puts it in the project and takes you
  back to your drawing, on the Sheets tab; Close title block leaves it as it was, asking first
  if you changed anything.

**Fixed**
- Footprint label color (Project properties, Panel) works again: a footprint's tag and other
  labels are drawn, printed and saved to PDF in that color. They had kept the footprint's.
- Switching the title block to a strip and back to the corner (Replace the title block with
  one made for this position) gives you back the title block you had there, with your edits,
  instead of a ready-made one.
- PLC modules brought in with Import I/O list were lost when the project was saved and opened
  again.
- A bus carried on from its ends onto wires side by side could run its wires back over their
  own; it's refused with a message now.
- If an update with the setup didn't finish, KanzonasCAD now says so the next time it starts
  and offers to run the setup again.
- Edit array moved only some copies of a contact block sitting on a pushbutton's dashed line;
  it moves them all now.
- A title block strip down the right (or along the bottom) is never wider than the title
  block itself: one drawn away from its corner could take nearly the whole sheet.
- Check for updates could, rarely, miss another copy of KanzonasCAD that was just starting,
  and install the update without asking it to close.

## 0.22.3

**Fixed**
- Ctrl+Shift+Tab (the sheet before) and Ctrl+Shift+` (back through the sheets you were last on)
  did nothing on Windows. They work now.
- Terminal count... could show a power distribution outlet's wire as a tap of its own tap
  (1006A-1, tapped by 1006A) when another wire crossed the outlet's pin. It now shows 1006A,
  tapped by 1006A-1. The totals were already right.

## 0.22.2

**New**
- Ctrl+Tab goes to the next sheet in page order and Ctrl+Shift+Tab to the one before, going
  round from the last sheet to the first (on sheet 13 of 15: 14, 15, then 1).
- Going back to the sheet you were last on (hold Ctrl and tap to go further back) is now
  Ctrl+` (the key above Tab), Ctrl+Shift+` to step back.
- Terminal count... (Sheets menu; Output tab, Reports: on the Terminals button) adds up the
  terminals and jumpers your tapped wires need: a wire number and each of its taps (-1, -2...)
  one terminal, bridged by jumpers, with the totals. It counts one wire per terminal side, the
  most you can need; multi-level terminals or two wires on a side need fewer.
- Editing a text where it is: Left, Center and Right just above the edit box justify it, and
  More... opens its full window (height, angle and the rest).
- The Block tab has Linear and Aligned dimensions to measure a block as you draw it; they
  aren't saved into the block.

**Changed**
- The standard title block in the lower right corner is smaller (5" by 1-1/16", was 6-1/2"
  by 1-3/8") and shows the sheet's SCALE. New projects get it. To use it in a project you
  already have: Project properties, Title block position: Lower right corner, and tick
  "Replace the title block with one made for this position" (Undo puts the old one back).

**Fixed**
- Security: the DWG reader (ezdwg) is updated to 0.21.3. A deliberately malformed DWG file
  could make the older one use up memory and crash KanzonasCAD when opened; now such a file is
  refused with an error.
- When a drawing doesn't fit its sheet and you print, the question now names each sheet (its
  number and title) and what on it doesn't fit (a symbol by its tag, a text by what it says).
  Go back opens the Print window again instead of stopping; Show them goes to that sheet with
  those objects selected.
- Block properties... on the Block tab works in a block's own tab, on the block you are
  editing.
- A pin name's justification set in a block's tab is kept when the block is saved (it went
  back to how it was), and copies showing their pin names show it so.
- Pin names on a placed block no longer land on top of each other near a corner (PE2 and T3
  on a drive): a pin on the bottom edge reads as a bottom pin.
- A bus carried on from its open ends in the direction its ends lie, onto a device's
  terminals, no longer runs one wire through the next one's end (a dot) or back over its own
  wire: each wire goes on the way it was heading, then turns. A click that would take the
  wires straight back over their own is refused with a message.

## 0.22.1

**New**
- A wire takes its layer from the pin it starts on: from a PLC input or output it goes on
  24VDC BLU, from a PLC common on 24VDC BLU-WHT, from a motor's or drive's power terminal on
  480V BLK (its ground on 480V GRN), from a control transformer's X1 on 120V RED. The command
  line says which. It uses the layers Add wire layers brings in; a wire joined to another still
  takes that wire's layer. Project properties, Schematic turns it off.
- In a block's tab, Pins... gives each pin a wire layer of its own if you like.

**Fixed**
- Zooming and panning are faster on sheets with many notes and pictures: what is off the
  screen is no longer drawn.
- A report sheet (Report sheet...) on a project whose title block isn't in the lower right
  corner or down the right side now uses the room around it; with the title block at the top
  left, its table came out empty.

## 0.22

**New**
- Ladder references, as an option. Draw > Ladder (or LADDER) draws a ladder's two rails with
  its rungs numbered down the left: 600, 601, 602... on page 6, a second ladder carrying on
  from the first (or 6-01, 6-02... : Project properties, Rung numbers). Pages renumbered, the
  rungs follow.
- With References set to Ladder (Project properties, General, or one sheet in Sheet
  properties), cross-references give the rung a device is on instead of its grid zone: NO 603
  under a coil, 603 beside its contact. Arrows, reports and the status bar follow. A device
  off every ladder still gives its grid zone.

**Fixed**
- A bus started on a symbol's pins or on wires side by side no longer changes the spacing of
  the next bus you draw: that one keeps the spacing you chose. (On a sheet of another scale,
  the next bus could come out with its wires almost on top of each other.)

## 0.21.4

**Changed**
- The installer shows the KanzonasCAD icon (violet) at the top right of its pages, and on its
  welcome and finish pages, instead of Inno Setup's own picture.

## 0.21.3

**Changed**
- Open, Save and Print, then Undo and Redo, now sit at the left end of the ribbon's row of tabs,
  as in KanzonasPDF, instead of after the menus.
- Save is grayed out while the project has no unsaved changes. Save as... always works.

**Fixed**
- The mouse wheel no longer changes a number box or a closed drop-down list when it passes over
  one: it scrolls the window or list instead, so scrolling can't change a setting by accident.
- A bus too wide to go round a symbol from where you clicked could run straight through it. The
  click isn't taken now, and the command line says why. A bus also keeps the same spacing on
  paper when you move to a sheet of another scale (it could come out many times wider).
- With wire numbers by PLC I/O address on, a second wire on the same input or output point
  (one teed onto the other right at the terminal) kept its usual number. Both take the
  address now.

## 0.21.2

**New**
- Wire layers per project and per sheet. Project properties has a new Wire layers tab: the
  layer new wires go on, and every wire layer in one list (add, rename, color, gauge and wire
  color). Sheet properties can give a sheet its own. The Schematic tab's layer box now lists
  only the wire layers: pick one to draw on it; pick layer 0 and wires go back to the sheet's
  default.
- Wire numbers by PLC I/O address (an option in Project properties, Schematic): a wire on a
  PLC module's input or output point is numbered by its address, O:3/0 or I:2/7, or the address
  Import I/O list brought in. Power and common terminals keep normal numbers.
- Ctrl+Tab goes to the sheet you were last on; keep tapping Tab for the ones before it.
- Align objects and Distribute objects on the Schematic tab too.
- Duplicate sheet titles the copy "-2", "-3" instead of "(copy)".
- Output modules (OB8, OB8E, OE4C...) have their terminals on the right and are placed on the
  left of the sheet, as sourcing outputs are drawn.

**Fixed**
- A quick drag for a window or lasso selection could be missed, and one started on an object
  only picked that object. Both make the window now.
- Faster drawing of sheets with many hatches and texts.

## 0.21.1

**Fixed**
- Stretch could leave a wire teed into a stretched wire a few thousandths of an inch off it,
  not connected, when the stretched wire's end was pulled onto a slanted wire nearby.
- A bus landed on a turned symbol's pins could end one wire a hair off its pin.

## 0.21

**New**
- Pictures and SVG: File > Import picture or SVG into this sheet... (or drag one onto the
  drawing). A picture (a logo, a drawing to trace over) is kept in the project itself, drawn
  under the lines, printed and exported. A simple SVG comes in as real lines and text you can
  edit; one too detailed for that is refused, with the reason.
- Report sheets (Sheets > Report sheet...): the bill of materials, wire list, terminal strip
  list, pull list or panel materials drawn as a table on sheets of the project, so they print
  with the drawings. Update report sheets draws them again after changes.
- Reports save as Excel workbooks too: the wire list, terminal strip list, bill of materials,
  panel materials and pull list (Save as CSV or Excel..., then Excel workbook as the type).
- Import I/O list... (Sheets menu): an I/O list (CSV or Excel: slot, catalog, point, address,
  tag, description) brought in as its PLC modules, each on a sheet of its own, with every
  point's tag and description beside its terminal.
- Assign part... (Library menu): give every selected device a part from your library in one
  go, your brand's parts listed first. The project keeps its own copy of each part.
- Save to library as part (Library menu): a placed device with its catalog number, symbol and
  footprint saved to your library as a part to use again.
- A second library folder (Library > Second library folder...), searched with the first: one
  shared with your team, one of your own. Things save back where they are; new ones go to
  the first, or to the second when you tick Save new blocks and parts to the second library.
- Power distribution blocks (Library, JIC/Wiring): Distribution block 3-pole takes the three
  phases, and its outlets (PDB101-1, PDB101-2...) go on any sheet. Each outlet's wires take
  their phase's number with the outlet's letter (6001A, 6002A, 6003A), outlets past the
  block's count (OUTLETS, 1:18) are marked red, and a block placed on a bus of another spacing
  is drawn to fit it.
- Edit array (Modify menu, Home tab): change an array after making it, its spacing, rows and
  columns, or count round its center. Copies keep their tags, new ones get their own, and a
  copy you changed on its own stays as it is. U unlinks the array.
- Add attribute, in a block's tab (Library menu and the Block tab): give a symbol or footprint
  attributes of your own (KW, FLA, a part's frame size...). Type the name, then click where its
  value shows, or type S to put it under the block's ratings. Each copy then has a box for it
  in its Properties... window.
- Export to PDF can keep the layers' colors (Edit > Options..., General).

**Changed**
- Double-click a text or a note to edit it right on the drawing: Enter keeps it (Ctrl+Enter
  in a note), Esc cancels. Its height and angle are under right-click, Text properties....
- Save block closes the block's tab and goes back to your drawing.
- Your library keeps each part in a file of its own (the parts folder), so a library in a
  synced folder (OneDrive, Dropbox...) shared by several people doesn't get sync conflict
  copies. Your existing parts move there the first time you save or delete one.
- KanzonasCAD's license is now the PolyForm Shield License 1.0.0 (LICENSE.txt beside the
  program). It stays free to use, at home and at work, including for paid projects, and its
  source code stays public. The license doesn't allow using KanzonasCAD's code to make a
  competing product. Versions 0.20 and earlier remain under the MIT License.

**Fixed**
- Renumber sheet and Update numbers now give a page's devices 01, 02, 03... every time. A
  footprint or a drive's power section carrying a device's tag held its number, so a page
  could come out 204, 205, 206 one time and 201, 202, 203 the next.
- A wire no longer runs through a symbol's pin on its way (it was wired to that pin without
  being asked): the click isn't taken, and the command line says which pin.
- Updating with another copy of KanzonasCAD open: a copy slow to answer could be taken for
  closed, and the update went ahead with it still running.
- DXF export: the texts inside a flipped symbol (a timer coil's TR, a module's point names)
  read backwards in AutoCAD. They now read as they do in KanzonasCAD.

## 0.20

**New**
- DXF export keeps symbols and footprints as AutoCAD blocks: each one defined once and placed
  where it is used, with its tag, description, maker, catalog number, location and ratings as
  attributes (the ones shown on the sheet shown in AutoCAD too, the others hidden), so AutoCAD's
  attribute editor and data extraction work on them. The DXF opens again in KanzonasCAD with the
  same symbols, pins and attributes. Edit > Options... turns it off for plain lines and texts.

## 0.19.12

**Fixed**
- A bus no longer runs its wires through a symbol's pins: leaving its pins back through the
  same symbol's other pins, or carried on across another symbol it couldn't land on. That click
  isn't taken, and the command line says which pin is in the way.
- A source or destination arrow's reference with the device on a second line now keeps both
  lines clear of its wire, also where the wire loops round the arrow.

## 0.19.11

**Fixed**
- Wires feeding a column of devices (each drive's S1 drawn on from the corner of the wire
  above) now number each drop as a tap (9005-1, 9005-2...) instead of all sharing the run's
  number. For a drawing made before this version, run Clean up wires on the sheet once.
- Source and destination arrows carried down one ladder, across to the next ladder on the same
  sheet, and on to another sheet now show the right places: the left ladder's foot shows the
  right ladder's head, and so on. A source with nothing after it yet shows "?".
- A wire carried by a source arrow keeps a number of the source's page. A number locked on a
  destination's wire on another page no longer takes the source's wire over (page 2's wire
  taking a page 11 number).

**New**
- A destination arrow paired with List... or Pick on drawing now stays linked to that source
  arrow: it shows that one, and follows it when its wire is renumbered, until you delete that
  source arrow. Double-click a destination arrow to change it (Comes from) or set it back to
  Automatic.

## 0.19.10

**New**
- Contact blocks for pushbuttons, emergency stops and selector switches (Library,
  JIC/Pushbuttons and switches: Pushbutton contact NO/NC, Selector switch contact NO/NC): more
  contacts of one operator on other rungs. Placed straight above or below it, they are joined to
  it by a dashed line drawn by itself, which follows them when they move. Only the operator
  shows the tag; blocks on the line don't repeat it.
- A Save button just left of Undo and Redo, after the menus.
- Bus can start from pins you pick one at a time: type P (Pick pins), click each pin (a safety
  relay's S52, S12, S21 and S22, say, skipping S11), and press Enter. The pins must be on one
  side of one symbol and evenly spaced.
- A wire you draw from or onto another wire (a tap, or carrying it on) now goes on that wire's
  layer, so it has the same voltage, color and gauge, whatever layer is current. A wire that
  joins wires of two different layers stays on the current layer, and the command line warns
  you that it may tie two conductors together.
- Changing a sheet's kind in Sheet properties (to Panel, say) while nothing is drawn on it now
  sets its scale to the project's scale for that kind. A sheet with a drawing keeps its scale.
- The device under a source or destination arrow's reference now skips terminals and shows the
  device past them (PLC1 rather than TB1-12). A terminal with nothing past it still shows.
- The 45-degree lead of a second wire on a pin is now 1/4 inch on paper (it was 1/8). On pins
  closer together it keeps off the next pin's wire, going the other side or getting shorter.

**Fixed**
- Copying, moving or pasting a symbol (a breaker, say) onto a wire now cuts the wire and lands
  it on both of the symbol's terminals, as inserting it there does.
- With the 45-degree lead on, a jumper between two pins one above the other (S11 to S52) now
  goes straight out, straight down and down the lead, instead of running past the lead and back.

## 0.19.5

**Fixed**
- A wire carried over several sheets by source and destination arrows: each arrow now shows
  only the next or previous sheet's arrow, not every arrow of that wire.
- The device under an arrow's reference is now the one device that wire goes straight to on
  the other sheet. When the wire tees off there, or goes on to another arrow, no device shows.

## 0.19.4

**New**
- Set the scale new sheets start at for the whole project: New panel sheets' scale (Panel
  settings) and New sheets' scale for schematic sheets (Schematic settings). Each sheet can
  still have its own scale (Sheet scale, the status bar, Sheet properties); sheets you already
  made keep theirs.

## 0.19.3

**New**
- Source and destination arrows now show, on a second line under their reference
  (4001 / 9-D2), the device the wire goes to at the other arrow (VFD201). Turn it off for the
  whole project (Project properties, Schematic), for one sheet (Sheet properties), or for one
  arrow (double-click it); each of those can override the one before.

## 0.19.2

**New**
- A contact's cross-reference (where its device is, 2-E6) can be moved: select the contact and
  drag the grip under it, inside a big block if you like. It stays there when the block
  moves or turns.

**Fixed**
- Picking the device a contact belongs to on the drawing (P), or the arrow a destination pairs
  with (Pick on drawing), now uses the pick box, and the device under the cursor lights up as
  you go over it. Before, the cursor was the drawing crosshair and nothing lit up.

## 0.19.1

**New**
- Wire list... and Terminal strip list... (Sheets menu, Output tab: Reports): every wire by
  number with its size and color and what it lands on (CR1:A1 (6-B3), TB1-4 (6-C1)), and every
  terminal with the wires on its left and right. Save as CSV for Excel or a label printer.
- PLC analog input modules with two terminals a channel (IN/RTN: IN-0 on terminal 2 above
  RTN-0 on 1), of 4, 8 or 16 channels.
- A PLC module over two sheets: "points 0-7" on the first (its tag and slot) and "points 8-15
  continued" on the next, which belongs to the module, shows its tag and CONTINUED, and
  follows it when it's retagged.

**Fixed**
- The tag of a symbol turned sideways, dragged onto the symbol's own line, could jump from one
  side to the other when the symbol was moved. It now stays centered on its spot.

## 0.19

**New**
- PLC I/O modules drawn whole (Library, JIC/PLC): a box with the catalog number at the top
  and the terminals down the left, one a rung, each with its number and what it is
  ("0  IN 0"); wires land on them and keep their own numbers. Its slot shows over the catalog
  number. Rockwell POINT I/O as their wiring diagrams give: 1734-IB8, OB8, OB8E, IE8C, OE4C,
  VTM and CTM. For other makes, generic digital and analog input and output modules of 4, 8
  or 16 points (Edit block renames their terminals). They go on the Bill of materials with
  their catalog number.

**Fixed**
- A bus started on a symbol's pins and taken back through that same symbol (from a
  disconnect's L side toward another to its right, say) no longer claims to land with its
  wires cut under the symbol: it says why, and how to start it from the other side.

## 0.18.7

**New**
- Source arrows follow their wire's number: renumber the wire (or the sheet) and the source
  arrow takes the new number; its destination arrows follow their source. A wire carried on
  by arrows is numbered on its source's page.
- The Schematic tab has the layer box and layer list too (its Layers group, with Wire
  layers), as Home and Panel do: pick 24VDC BLU and draw, without going back to Home.
- Footprint labels (tag, part number...) in a color of their own: Panel settings, Footprint
  label color. A tag stays readable on a white footprint on layer 0.
- The Schematic and Panel tabs are laid out alike: drawing first, then Symbols or Footprints
  (the same buttons in the same order), Modify, Dimensions, the tab's own tools, and Parts,
  Layers and Settings at the right end. Stretch is on the Panel tab too.

**Fixed**
- A footprint linked to a device keeps its own manufacturer, catalog number and description
  (typed on it, or set in its block's Properties...) instead of taking the device's; the
  device's fill in only what the footprint doesn't have. Its window shows the footprint's
  greyed where the copy has none, and its label shows the block's description too.
- Double-clicking a sheet in the Sheets list opens its Sheet properties again: the first
  click rebuilt the list under the mouse and the second click was lost.
- Wire numbering's tap bookkeeping no longer depends on which wire it looks at first when two
  wire ends are a hair apart.

## 0.18.5

**New**
- Placing a destination arrow (or an off-sheet connector), pick exactly which one it continues:
  List... on the command line shows them with their wire number and place, waiting ones
  first; Pick on drawing lets you go to that sheet and click it. Typing a name still works.
- Drawing a second wire on a pin asks how it's numbered, as a tap does: Enter as the project
  numbers taps (2001-1), S the same number, N a number of its own. Double-click it to change
  it later.
- Wires side by side that share a gauge label get a thin oval drawn across them with a short
  leader out to the label ("12 AWG"). Gauge labels are now in DXF exports too.
- Turn a layer's gauge label off: click its Gauge shown in Layers... (control power all 16 AWG
  blue, say). Project properties still turns them all off at once.

**Fixed**
- A bus started (or ended) on pins that already have wires leaves each pin on a 45-degree
  lead, as a single wire does, when "A second wire on a pin leaves it on a 45-degree lead" is
  on. Before, a bus came straight off the pins.
- In Edit block, an attribute's alignment (middle center for a rating, say) and angle are kept;
  they went back to baseline.
- Leaving a block's tab, the ribbon goes back to the tab you were on instead of Home.

## 0.18.4

**Fixed**
- Taps you had set one by one (a number of their own, or the wire's number) kept that choice
  when you changed "Wires tapped off a wire are numbered" for the project. Project properties
  now has "Apply to taps set one by one too" under it (ticked when you change the setting):
  every tap then follows the project, in one step.

## 0.18.3

**New**
- Wires tapped off a wire (the drops off a bus) are numbered from it: off bus wire 2007, the
  drops are 2007-1, 2007-2, 2007-3 in the sheet's numbering order, and a tap off a tap is
  2007-1a. A drop where the bus wire ends and another carries on straight counts too.
  Project properties, Schematic, "Wires tapped off a wire are numbered" chooses this,
  the same number as the wire, or a number of their own. New projects start with -1, -2;
  projects from before keep their numbers until you change it.
- Drawing a tap asks as before: Enter numbers it as the project says, S keeps the wire's
  number (a ladder branch, say), N gives it a number of its own. Double-click a tap to change
  it later.
- Turn the border and zones, and the title block, off and on: for every sheet in Project
  properties (General, "Show on sheets"), or for one sheet in its Sheet properties (as the
  project, shown, or off). What's off isn't drawn, printed or exported.
- Dimensions in fractions: Project properties, Panel, "Dimension units" (decimal, or to the
  nearest 1/8, 1/16, 1/32 or 1/64: 1-9/16"). Dimension units (Modify menu, DU) changes the
  dimensions you select: D decimal, F fractional, or type 1/32.
- Wire gauge labels sit in line with the wire number ("2018  12 AWG") where the wire has room,
  are smaller and show the gauge only ("12 AWG"), once for wires side by
  side (a starter's conductors to its drive, a bus), beside the outside wire. Wire color label
  (Modify menu, WCL) adds the color on the wires you pick ("12 AWG BRN"). Project properties,
  Schematic: "Gauge label height", and "Gauge and color shown" to put it on every wire.
- A source arrow placed on a numbered wire takes the wire's number as its name: nothing to
  type. A destination arrow's wire takes the source's number and its layer too.
- Duplicate sheet (Sheets menu and tab): a copy of the sheet shown, everything on it, on a
  page of its own, its devices and wires numbered for that page.
- Each source or destination arrow shows only its other half's place: a destination its
  source, not every arrow of that name.

**Fixed**
- A gauge label no longer sits on another wire's number: it moves along its wire to a clear
  spot.
- Pasting into another project brings the layers that project doesn't have with their colors
  and settings; a layer it already has keeps its own.
- A wire end moved by Stretch or a grip that stops less than 0.01" from a pin or another wire
  is put on it, instead of being left a hair short and not connected.
- A wire crossing's loop (or gap) is drawn in the colors of its own wires, stripes too, and
  exported on the jumping wire's layer. Before, it kept the default wire layer's color after
  the wires were moved to another layer.
- The text of a source or destination arrow turns with the arrow: on a wire running up and
  down it reads up, in line with the wire past the arrow's tip, instead of lying level.
- Tracking (Extension) now picks up a midpoint, a center or a quadrant you hover, as AutoCAD
  does: hover the middle of a box's edge, move straight down, and text or a part centers under
  it. Before, only ends, intersections, pins and insertion points were picked up, and Parallel
  took the point.

## 0.18.2

**New**
- Add wire layers... (Format menu, Schematic tab): layers for 480 V (BLK, RED, ORG, BRN, YEL, a
  WHT neutral and a GRN ground, 12 AWG), 120 V (RED, BLK, a WHT neutral, 14 AWG), 24 VDC (BLU,
  and a blue common with white stripes, 16 AWG) and Ethernet (green), with their colors, sizes
  and wire colors. Pick one as the current layer and draw.
- Wire size (Modify menu, Schematic tab: Edit wires): give wires a gauge of their own (10, 1/0,
  250 kcmil), or L for their layer's again. Their label shows it.
- A wire color of two names, BLU/WHT for one, draws the wires striped, on the screen and
  printed.

**Fixed**
- Editing a wire duct's size (or maker) in its Properties window took its light hatch (the
  mask, Panel settings) off it. It stays now.
- A Move or Copy typed (@0,-0.5, say) with the object snaps on could go a different distance
  than typed, for the whole selection, when a footprint in it came over a DIN rail: the rail
  magnet pulled it. Typed points and distances now go exactly as typed; the magnet works for
  the mouse only.
- With every object snap on (Extension among them), moving the mouse over big footprints (a
  maker's drive drawings) lagged, in Move most of all. It's about five times quicker.
- With everything selected on a heavy sheet (a panel of maker drive footprints), every mouse
  move lagged. It's quick now, and Select all itself takes about half the time it did.
- Printing a heavy sheet (a panel with maker footprints, wire duct, rails and dimensions)
  could leave whole groups of objects off the paper on Windows, though the screen and a PDF
  were right. They print now.
- A kcmil size showed "250 kcmil AWG"; it now shows "250 kcmil".
- Wires of different layers or sizes meeting end to end are no longer made one wire (one would
  lose its layer or size).
- Scoot with everything attached could pull a wire off another device's pins, when a wire of
  the branch ran on through them. It now refuses that move and says why.
- A rectangle's (or dashed box's) size typed after its first corner, 72,72 say, now goes the
  way the mouse is from that corner. It always went up and to the right. A sign typed (-72 or
  +72) still says which way.
- Clicking off the running snaps menu (the arrow by OSNAP), or off a right-click menu on the
  drawing, only closes it: it no longer also clicks on the drawing (on Windows it put the
  point there).
- A dimension's second point (or any point after the first) snaps Nearest under the mouse:
  a Perpendicular point anywhere in the snap box went first. Perpendicular and Tangent now win
  only when they are close to the mouse.
- Dragging a run of a wire by its middle grip onto the wire's own run beside it could fold the
  wire back over itself (a hidden corner). It's now refused, saying why.
- A bus ended on a symbol's pins could go on instead of landing, when another symbol shared the
  first pin of that side. It now lands, as its preview showed.
- Center snap found an arc's center when zoomed in, on arcs less than half a circle (a
  breaker's, for one); zoomed in, it didn't.
- Scoot could leave a moved device's pin with no wire, when a wire leaving the branch ran
  through that pin to a far end that stays. It's now refused, saying why.

## 0.18.1

**New**
- A footprint can show **several things at once**: Footprint label's Show tag, Show part
  number, Show description and Show block name each turn a line on or off (a tick shows
  what's on). Double-click a footprint for everything it can show.
- **Each line has a grip**: drag it to put that line anywhere on or beside the part. It moves
  and turns with the part.
- Footprint labels are **smaller**: 0.08" on paper to start. Panel settings has **Footprint
  label height** to change it for the whole project. Projects made earlier take 0.08" when
  opened.
- **Wire numbers keep out of the way**: a number moves along its wire, or to its other side,
  to a spot clear of other wires, symbols, texts and numbers. With no room anywhere beside the
  wire, it goes off to the side with a short line back to the wire.
- **Duplicates are marked**: a device tag or wire number used twice anywhere in the project
  gets a red frame on the drawing until you fix it (it doesn't print), and the command line
  says which when one appears. Wires joined by connectors or arrows, and a number kept with
  "just the same number", aren't duplicates.
- A footprint linked to a schematic device has the **device's ratings** (horsepower, volts,
  amps...). Its window lists them; change one there or on the symbol and both have it. Tick
  one to show it on the footprint (5HP, 480V).

## 0.18

**New**
- **Source/destination arrows** (Schematic tab, Cross-references; Draw menu): click the open
  end of a wire where it leaves, then the open end where it arrives, on this sheet or another.
  A Source arrow and a Destination arrow go there; the wires become one wire with the source's
  number, and each arrow shows that number and where the other is (2046 / 7-A2).
- **Update numbers and cross-references...** (Schematic tab, Numbering; Sheets menu): device
  tags, wire numbers and cross-references, together or apart, on this sheet, the sheets you
  tick or the whole project. Renumber them in order, or keep them and only fix what's missing
  or on the wrong page. One Undo takes it back.
- The Library can show only **three-phase** symbols, or only single-phase and control ones
  (the third list above the symbols). Block **Properties...** has Phases to correct the guess.
- **Lock numbers...** (Schematic tab, Numbering; Sheets menu): lock or unlock wire numbers and
  device tags as they are, for the selected ones, this sheet, the sheets you tick or the whole
  project. Locked ones stay when you renumber.
- **Stretch** (S; Modify menu, Home and Schematic tabs): drag a window over the ends of a bus's
  wires and move them all at once; the wires stay square. Or Shift+click several grips (they
  turn red) and drag one: they all move together.
- Numbering can **follow your bus**: **Numbering source** (Schematic tab, Numbering): click
  the disconnect the wires start from, and Renumber numbers each branch in the order it leaves
  the bus, however the bus winds round the sheet, with the branch's wires numbered together.
- Whether wire numbers follow the tags' order is a project setting (Project properties,
  Schematic) and a sheet setting (Sheet properties) that can override it.
- **Wire duct** is drawn from a corner: click one corner and the other end of that edge; the
  duct goes on the side the cursor is (F for the other side). It now shows its finger slots
  and mounting holes, and Panel settings can add a light hatch to every duct.
- A connector's cross-reference text is always outside it, on the side away from its wire,
  however the connector is turned, and moves over or under it when the wire comes back round
  past that side.
- Cross-reference text is on a layer of its own, **XREFS**, in cyan, and a little smaller.
  Projects made earlier get the layer and the new size when opened.
- The ribbon fits the window: when a tab is too wide, its groups shrink from the right (big
  buttons become small ones, then icons with their names as tooltips) and grow back when you
  widen the window.
- A block's tools (Save block, Save block as, Block properties, Duplicate block, Add pin, Pins)
  are on a new **Block** tab that shows up while you edit a block, instead of on the Schematic
  and Panel tabs. **Edit block** stays there to open one; View > **Block tab** keeps the tab
  shown all the time.

**Fixed**
- Renumbering a sheet could give a device the same tag as a device on another sheet. Update
  numbers' "Keep the numbers" now also fixes a tag two devices share.
- Scooting a device whose pin sits on the corner of a wire (not cut there) could slide the pin
  off the wire. It now refuses that move.
- The Schematic tab ran off the screen.
- Trim on a small circle, clicked right where something crosses it (or in its middle), left
  the circle whole. It now cuts it there.
- Dragging a wire's end straight past its last corner, back along the wire, left a hidden
  corner where the wire ran back over itself. The wire now runs straight to where you drop it.
- **Intersection** didn't snap where a line (or a dimension's point, or a Copy or Move point)
  crosses the edge of wire duct or DIN rail, or where duct and rail cross. It does now.
- Carrying a bus on from its open ends with a symbol in the way could route one wire onto the
  bus's own other ends (a stray dot and tangled wires). The bus now leaves its ends straight
  on, and a way round whose wires would touch isn't used.
- Moving or stretching something so a wire's end went back along its own last leg left a
  hidden corner where the wire ran back over itself. The wire now runs straight. Clean up
  wires could also join two wires into one that ran back over itself; it no longer does.
- Typing a wire number that two other wires already had (one kept with "just the same
  number") and answering Source or Destination could say there was no open end when one of
  them had one. The arrow now goes on the one with an open end.
- Dragging a run of wire by its middle grip could leave a symbol's pin with no wire, when a
  wire tapping that run passed through the pin. Such a drag is now refused, with the reason.
- Scooting a breaker with everything attached, or stretching a wire's end onto its other end,
  could squeeze a wire down to nothing and leave it broken. That wire is now removed.
- Copying or moving a footprint to a point you snapped to near DIN rail pulled it onto the
  rail, away from the point you picked it up by. A snapped point now wins.
- Placing a footprint with the same name as a symbol already in the project gave the
  footprint the symbol's drawing. The footprint now keeps its own (as "name (footprint)"), and
  updating one from the library no longer changes the other.

## 0.17.5

**New**
- Motors, drives, starters, breakers, disconnects, fuses, overloads, the control transformer
  and the power supply have fields for their ratings: horsepower, volts, amps (full-load amps
  for a motor), VA and primary/secondary volts, as applies. Type a number (5) and it shows with
  its unit (5HP), each on its own line under the symbol. The bill of materials lists them.
- Double-click a symbol: each attribute in **Shown on the drawing** has an **Angle**, to turn
  its text (the tag too). Hide or show any of them there, or for many symbols at once with
  Modify > Show or hide attributes...
- Projects started earlier get the new fields with **Update blocks from library...**.
- The **Wire number** window has **Lock this number**, as tags have: it ticks itself when you
  type a number; untick it to let numbering change the number later.
- Typing a wire number another wire already has asks whether it's a cross-reference:
  **Source** or **Destination** puts a **Source arrow** and a **Destination arrow** (new in the
  Library, JIC/Wiring) on the open ends of the two wires, so they become one wire and each
  shows where the other is. Or keep just the same number. A source arrow sits on the end of
  its wire pointing away from the line, a destination arrow's tip touches the line pointing
  into it, and past each the wire's number and the other's place (2046 / 7-A2).

**Fixed**
- Moving, scooting or turning a symbol with two pins of the same name (a drive with two GND
  pins) left the wire on one of them behind. Both now come along.
- A three-pole fuse block listed its Rating three times under Shown on the drawing.
- Edit block lost the stacking and angle of a symbol's attribute texts when saving.
- Junction dots show only where a wire taps off another. A wire drawn out and then clicked
  straight back over itself made a hidden corner that showed a dot: Wire and Bus no longer take
  that click, and **Clean up wires** straightens such wires in drawings you already have.
- A bus clicked onto a 3-pole device whose pins line up with another device's (stacked half an
  inch apart) could land one pin over, on the other device. It lands on the pins you click.
- A bus fanned onto a device's pins could leave a wire jogging over and straight back along
  itself.
- Scoot with everything attached could leave a pin off its wire: a pin on a wire's corner, or
  a device whose pin sits on the middle of a wire that moves along. That device now comes
  along, or Scoot refuses the move.

## 0.17.4

**New**
- The **Variable frequency drive** has a ground on each side: PE1 on the line side and PE2 on
  the load side.
- **Linear dimension** and **Aligned dimension** follow Ortho and Polar (an object snap at the
  mouse still comes first), and the dimension tools are on the Home and Schematic tabs too.
- **Extension** snap: where the dotted tracking line crosses a line, a wire or a circle, that
  crossing snaps.
- **Scoot** moves a device with everything attached to it: scoot a motor and its drive and
  contactor come along with the wires between; its drops slide along the bus (or stretch, when
  you scoot toward or away from the bus). Type O to slide only the selected device along its
  own wire, as before.

**Fixed**
- Scoot no longer leaves a wire behind that runs straight through a device's pins across the
  way it moves: it says so and moves nothing.

## 0.17.3

Not released on its own: its changes came out in 0.17.4.

## 0.17.2

**New**
- Drawing a wire off the middle of another asks: Enter keeps that wire's number, N gives the
  new wire a number of its own. Double-click it to change your mind later.
- A wire longer than 6 inches shows its number near both ends (Project properties,
  Schematic, to change the length or turn it off).
- **Wire number label** (Modify menu, Schematic tab): click a wire wherever you want its
  number shown again. It always shows the wire's current number, and moves, copies and is
  saved with the wire.

## 0.17.1

**New**
- Inserting a symbol: **F** flips it horizontally and **V** vertically, as you see it,
  however it's turned.
- A placed symbol's grip is its first pin, where a wire joins it, not its middle.
- Apparent intersection works with circles and arcs: where a line extended would meet one,
  and, with Ortho on, where your Ortho line meets a circle or a line extended.

**Fixed**
- Placing a contact no longer links it to a device unless you choose one: the nearest device
  is offered as a button, and Enter places it on its own.
- The Starter 3-pole is a device with its own tag, not a contact of a coil.
- A bus ended on or near a device lands on its nearest pins, as many as it has wires, on a
  side facing it, jogging in when the pins are closer together or farther apart than its
  wires. Before, it ended where you clicked without connecting.
- A wire clicked on a symbol's drawing goes to its nearest pin.
- Wire crossings are drawn as a loop in new projects (they were drawn plain, so they didn't
  show). Change it in Project properties, Schematic.

## 0.17

**New**
- **Import PDF into this sheet...** (File menu, Output tab): brings in the lines and text of a
  page of a PDF, one a CAD program made or printed, so there's less to draw. Lines, circles and
  arcs come in as lines, circles and arcs, and real text as text you can edit, turned as it
  was. Choose the page and the size (the sheet's scale to start, so it looks as it did
  printed). You can also drag a PDF onto the drawing.
- Text that the PDF draws as letter shapes (many CAD programs print it that way) can't come in
  as text, and a scanned page has no lines in it at all: bringing in pictures and scans comes
  next.

**Fixed**
- A bus started on the pins of a symbol turned at a slant laid its other wires on no pins; it
  now starts there as an ordinary bus.

**Also new since 0.16.6** (0.16.7 wasn't released on its own)
- Wires go around the symbols in their way instead of through them, and arrive at a pin
  straight out of its side. Project properties, Schematic: "Wires go around the symbols in
  their way" turns it off.
- A bus goes around symbols too, all its wires.
- How far wires keep from symbols is a setting (Project properties, Schematic): 1/8 inch to
  start, or 1/4 inch, or what you like.
- Drag a run of wire sideways by the grip in its middle (or with Scoot): the wires on it
  follow and stay connected.

## 0.16.8

**New**
- In a block's tab (Edit block...), **Add pin** adds pins by clicking: click where the pin
  goes, then type its name or press Enter for the next number.
- **Pins...** lists a block's pins with their names and places: rename one, type where it
  goes, drag them into another order, delete one, or find it on the drawing. Undo takes it
  all back in one step.

**Fixed**
- Edit text: "Keep the text where it is on the drawing" no longer starts ticked.
- A bus whose first wire passed just beside a symbol could run its other wires straight
  through it; now it goes around.
- A wire drawn back along another wire from its end was joined to it as one wire doubling
  back over itself; they now stay two wires.
- Wire numbers on extremely long wires no longer slow the drawing down.

## 0.16.7

**New**
- Wires go around the symbols in their way instead of through them, and arrive at a pin
  straight out of its side (a wire from above to a terminal on a drive's bottom edge goes
  down beside the drive and comes up into it). Nothing in the way, a wire is as before.
  Project properties, Schematic: "Wires go around the symbols in their way" turns it off.
- A bus goes around symbols too, all its wires.
- How far wires keep from symbols is a setting (Project properties, Schematic): 1/8 inch to
  start, or 1/4 inch, or what you like.
- Drag a run of wire sideways by the grip in its middle (or with Scoot): the wires on it
  follow and stay connected.

## 0.16.6

**New**
- Symbols can show their pin names (terminal numbers) on the drawing: tick "Show the pin
  names on the drawing" in Make block or Block properties (ticked to start for symbols you
  make). Hide them on one copy like any attribute.
- **Drive control terminals** symbol: a drive's control terminals (S1, S2, S+, 01-08, 11-19,
  R1-R6, C1, C2) with what each one is; it takes its drive's tag.
- **Number texts** (Modify menu, Home tab): number the selected texts 1, 2, 3 / A, B, C /
  S1, S2, S3 / A1, B2, C3 ..., top to bottom or left to right, replacing the text or added
  before or after it.
- The user manual (F1) has its chapters on the left and a search box: type to find, with
  Next and Previous.

## 0.16.5

**New**
- **Array** (Modify menu, Home tab): copies of the selected objects in rows and columns, or
  round a center.
- **Offset** (Modify menu, Home tab): a copy of a line, rectangle, polyline, circle or arc a
  set distance away, smaller or bigger, on the side you click (T: through a point).
- Rectangles and polylines have a grip in the middle of each side: drag it to make it longer
  or shorter.
- Rectangle: D asks the length and the width.
- Trim lights up only the piece a click would cut away, not the whole object.

**Fixed**
- A rectangle's size typed after its first corner (0.19,0.15) is now its size, as in AutoCAD.
  It used to be taken as a point on the sheet, giving a much bigger rectangle. Type #x,y for
  a point.
- Mirror shows the mirrored objects while it asks whether to erase the originals.

## 0.16.4

**New**
- **Dashed box** (Draw menu, Schematic tab): drag two corners and write any note inside it.
  It can belong to nothing, or to a device: pick one from the list, type its tag, or choose
  Pick on drawing... and click the device on any sheet. A box that belongs to a device shows
  its tag and where it is, follows it when it is renumbered, and is listed under it. Drag its
  corners, note and tag by their grips; double-click it to change it.
- When placing a contact, **P** lets you pick its coil or device on the drawing, on any sheet.

**Fixed**
- A bus landing on a symbol right after turning close to the pins it started from could land
  with its wires running backward and crossing each other. It now takes a better route, or
  says to click a point farther out first.

## 0.16.3

**New**
- Drawing a wire or bus, pins and wire ends always pull the point onto them, even with Object
  snap (F3) off, and a symbol's middle is never a target, so wires land exactly on pins.
- A wire end that stops just short of a pin or another wire without joining it gets a red
  ring, and the command line says how far and from what.
- A bus that can't land wire for wire on a symbol says why (pin count, spacing, poles the
  other way, or that side facing away) and keeps drawing.

**Fixed**
- A bus ended on a 3-pole symbol below or above where it started now lands wire for wire,
  taking an extra corner when it needs one. Before, it ended there with only its first wire
  on a pin and the others beside the symbol.
- A bus ended on a 3-pole symbol turned the other way no longer claims to land with only its
  first wire connected.

## 0.16.2

**New**
- Two new three-phase symbols in the Library: **Fused disconnect 3-pole** (the disconnect and
  its fuses in one, the fuse rating shown in each fuse) and **Starter 3-pole** (the
  contactor's power contacts and the overload heaters in one). The starter belongs to its
  Contactor coil like any contact: it shows the coil's tag and is listed under it. Both line
  up pole for pole and tag for tag with the other three-pole symbols.
- Overload heaters are drawn as two hooks (the usual US heater symbol) instead of a hump up
  and a hump down. A drawing you already have keeps the old look until you use
  Library > Update blocks from library...
- Move a symbol's tag: select the symbol and drag the grip on its tag (or on its rating)
  wherever you want it. It stays there on that copy and follows the symbol when you move it.

- Edit > Options..., General: **Open the files that were open when KanzonasCAD last closed**.
  Turn it on and KanzonasCAD starts with the projects you had open.

**Fixed**
- Updating with two or more KanzonasCAD windows running closes all of them (each asks to save
  its changes first), not just the one you updated from.
- A symbol turned sideways shows its tag beside it, clear of its poles, instead of on top of
  the outer pole.
- A 3-pole symbol turned either way now lands every pole on the bus you click it onto (turned
  one way, only L1 used to land); it flips itself to fit, and the preview shows it.

## 0.16.1

**Fixed**
- The mouse disappeared over the page while drawing a bus, and the bus showed no preview.
  It is back, with the bus drawn under it as you go.

## 0.16

**New**
- Print (File > Print..., Ctrl+P): print this sheet, all sheets, or the ones you tick, on any
  printer or into a PDF file. Select several sheets in the Sheets panel with Ctrl+click or
  Shift+click and Print starts with those. Print the whole sheet, its extents (everything
  drawn), what the window shows, or a window you pick on the drawing; fit to paper or actual
  size; automatic, portrait or landscape. A preview beside the settings shows each page as it
  will print, and changes as you change them.
- Inserting a symbol holds it by its first pin (L1, 1, A1...): click the pin or wire it joins
  and it lands there. A 3-pole fuse clicked on a disconnect's T1 now joins all three poles.
  Type B while placing it to hold it by another pin, or by its middle as before.
- The tags of the built-in symbols line up: every three-pole device's tag sits at the same
  height, and every one-line symbol's at another, so a disconnect, fuses and contactor in a
  row have their tags in a row. Library > Update blocks from library... gives a drawing you
  already have the new heights (it asks first; Undo takes it back).
- Ratings: fuses, breakers, disconnects, overloads, motors, the transformer, the VFD and the
  power supply have a Rating (30A, 5HP...): double-click the symbol to type it; it shows under
  the symbol and goes on the bill of materials.
- Bus: start it on a symbol's pin (a disconnect's L1, L2 or L3) and it takes that symbol's
  poles and spacing by itself, each wire from its own pin; it no longer asks how many and how
  far apart first. S runs it straight instead of turning; L puts its wires on layers: brown,
  orange, yellow (480 V), black, red, blue, all black, or one by one.
- Distribute objects (Modify menu, Panel tab): spread three or more selected objects out
  evenly, horizontally or vertically.
- Copy (with Move, Rotate, Mirror and Erase) is on the Schematic and Panel tabs.
- A second wire on a pin runs straight onto it: the little 45-degree bend is gone (Schematic
  settings can turn it back on).
- Trim wire on a wire with a bend trims only up to the bend, not the whole wire.
- Lining up with another wire's end: with Extension on, hover over the end, then draw; the
  point straight across or up and down from it snaps, with a dotted line.
- After placing a symbol, Enter places the same symbol again.
- Bus: start it on the open ends of a bus to carry it on (each wire joins its own); end it
  on three phase wires running across (or start it on them) and each wire lands on (or leaves
  from) its own phase: a vertical 3-phase drop onto horizontal L1, L2, L3. Clicking any pin of
  the next symbol lands the bus wire for wire.
- Wire gauge and color: Layers has AWG and Wire color columns; wires on such a layer show
  "10 AWG BRN" under their wire number.
- Fuse ratings show inside the fuse's box (on each pole of a 3-pole fuse block).
- Footprints are labeled as you place them: placing one asks which schematic device it is
  (Enter takes the next one without a footprint), and it shows that device's tag, which
  follows the schematic when it is renumbered. New footprints show their tag to start.
- Delete dot (Modify menu, Schematic tab): click a junction dot to remove it (the wires still
  connect); click again to bring it back. Why a dot sometimes appears when a wire is added at
  the end of another: that point was already a bend, or two wires met there, so three wires
  now meet (the manual explains it under Wires).
- Sheets in their own windows: Window > Open this sheet in a new window (Ctrl+Shift+N) opens
  the sheet you are on in a window you can put on another screen (it fills your second screen
  if you have one). Both windows work on the same project: one Undo, one Save. You can also
  drag a project tab out of the tabs to give it its own window.

**Fixed**
- The layer box: picking a layer for selected objects moved them but the box went back to
  the current layer, as if nothing happened; it now shows their layer. And wires drawn with
  a wire layer current (WIRE BROWN, or one with a gauge) go on it instead of always WIRES.
- Esc deselects (or cancels the command) wherever the keyboard is: after clicking a ribbon
  button, in the layer box or the Sheets list. Ribbon buttons no longer take the keyboard from
  the drawing.
- Block properties: a block made as a panel footprint (Make block makes one on a panel sheet)
  had its tag prefix, part in cross-references and the rest greyed out, with no way to change
  it. Its Kind can now be changed to schematic symbol (and back), and the window says why
  those rows are greyed.

## 0.15.14

**Fixed**
- Fit, turning a sheet and opening a DXF or DWG move the drawing by whole inches (or 1/2",
  1/4", 1/8" when the room is tight), so it stays on the snap grid. They could move it by odd
  amounts, and a wire drawn on the grid afterwards stopped a few thousandths of an inch short
  of an old one without joining it.
- Security: the library that reads DWG files is updated (ezdwg 0.20.0). It checks malformed
  files more strictly and reads some AutoCAD 2004 files it could lose parts of. DWG files
  also open faster. (Version 0.15.13 had this but was never released.)

## 0.15.13

**Fixed**
- Security: the library that reads DWG files is updated (ezdwg 0.20.0). It checks malformed
  files more strictly and reads some AutoCAD 2004 files it could lose parts of. DWG files
  also open faster.

## 0.15.12

**Fixed**
- The geometric center snap (GCE) lands exactly on the center of small closed shapes far from
  the origin, as in imported drawings (it could be a hair off).
- Zoom extents shows a drawing of any size (it stopped short of showing one over about
  600,000 inches).

## 0.15.11

**Fixed**
- Fewer empty edges while panning and zooming out: while the view stays still, the drawing
  around it is made ready, so it shows right away when you pan or zoom out, and the sharp
  picture comes back sooner after you stop.

## 0.15.10

**Fixed**
- You can start a selection window by pressing in the empty space inside a hatch, as in
  AutoCAD. A patterned hatch is selected by clicking its lines or outline; a solid fill is
  still selected anywhere on it.
- Panning and zooming are smooth: the picture moves and scales with the mouse right away,
  however busy the drawing, and is drawn again sharp a moment after you stop.

## 0.15.9

**New**
- More standard scales: 1:3, 1:6, 1:9 and 1:12, in the Scale list on the status bar, the Sheet
  scale window and Sheet properties. Fit tries them too, so a drawing that fits at 1:3 gets 1:3
  instead of 1:4.
- A wire duct's width and depth can be changed: double-click a duct for separate Width and
  Depth fields and a list of standard sizes. With several ducts selected, they can all take
  the new size at once. The depth goes on the materials list and the bill of materials.
- The Wire duct command shows the standard sizes as buttons to click before you draw.

## 0.15.8

**Fixed**
- Fit no longer leaves the drawing running past the border or over the title block when it
  holds notes, dimensions or tags: they keep their size on paper, so they take more room at
  a smaller scale, and Fit now measures the drawing as it will be at the scale it picks. The
  Sheet scale window's preview measures it the same way.
- Export to DXF works on a drawing that has its own layer named Border (it used to stop with
  "LAYER 'BORDER' already exists").

## 0.15.7

**Fixed**
- Fit picks the biggest scale the drawing really fits at: it no longer chooses a smaller scale
  (1:5) when the drawing fits at a bigger one (1:4) inside the border and clear of the title
  block. Fit and the status bar's "doesn't fit" now agree.
- Open recent no longer lists the same file twice (once with \ and once with / in its
  name, after a Save as), and opening a project that's already open from there goes to its
  tab instead of opening it again.
- Zooming out on a sheet with a scale (1:24, 1:48...) now goes far enough to see the whole
  sheet and drawing. It used to stop too close, and right after Zoom extents a step out
  zoomed in instead.

## 0.15.6

**Fixed**
- A selection window or lasso around a big drawing (an imported DWG or DXF, a panel at real
  size) now selects everything in it. It used to catch only what was in its lower left 32
  inches, so it sometimes selected everything and sometimes only some things. Objects bigger
  than 32 inches (an imported frame, a large outline) can now be picked and snapped to
  anywhere along them, not only near one corner.
- Junction dots no longer stay behind after moving a long wire on a big drawing.

## 0.15.5

**New**
- Object snaps now reach the sheet's border and title block: snap to their corners, line ends,
  middles and intersections to line a drawing up with them. They still can't be selected on a
  sheet (use Edit title block to change the title block).

## 0.15.4

**New**
- Update now shows a progress bar while it downloads (how many MB of how many, and the
  percent), with a Cancel button to stop it. You'll see it from the next update after this
  one: the version you update from does the downloading.

## 0.15.3

**New**
- Show or hide attributes: double-click a symbol or block and choose which of its attributes
  show on the drawing (Shown on the drawing), or select many and use Show or hide
  attributes... (Modify menu, Schematic and Panel tabs) to do it on all of them at once. Hidden
  ones keep their values, and reports still use them.

**Fixed**
- AutoCAD Electrical drawings no longer show text piled on top of itself: attributes hidden on
  a block in AutoCAD stay hidden (an imported drawing showed hundreds of them over the others),
  attributes moved on a block stay where they were moved to, each keeps its alignment, and a
  device's description lines show one under the other instead of as one long line.

**Security**
- The DWG reader (ezdwg) is updated to 0.19.2. Its changes since 0.19.0 are speed
  improvements, with no security fixes; DWG files open about a fifth faster.

## 0.15.2

**Fixed**
- The lasso no longer turns into a rectangle: once your drag bends away from a straight line it
  stays a lasso until you let go (a thin loop along a slanting row of devices too). A quick,
  nearly straight drag still makes a window.
- The lasso is fast again on big drawings: on an imported AutoCAD panel a mouse move took 3 to
  7 seconds; it now takes a few milliseconds, and selects exactly the same.
- Changing a sheet's scale no longer makes imported text huge: text and dimensions that came
  with a DXF or DWG keep their size in the drawing. Your own notes, tags and dimensions still
  keep their size on paper, multi-line text too. Sheet scale has a new box, "Text and
  dimensions keep their size on paper": untick it to change no text at all (for drawings
  imported before this version).

## 0.15.1

**New**
- Panel footprints come built in: 34 generic devices at typical real sizes, ready to place on
  DIN rail (Library, Generic categories): breakers 1, 2 and 3 pole, fuse holders, a motor
  protector, a rotary disconnect, contactors, an overload relay, plug-in and slim relays, a timer
  relay, 24 VDC power supplies, terminal blocks with end plates and end stops, a PLC processor
  and I/O module, control transformers, and 22 mm door devices. Each one's description gives
  its size; for a part you buy, use its maker's drawing (Make block, or Edit block one of these
  and save it under your own name).

## 0.15

**New**
- Cables between locations (Sheets menu, Output tab): what has to be pulled between panels and
  boxes, and where every wire lands on both sides. Give each sheet its location in Sheet
  properties (MCP, JB-1, FIELD), or a single device its own (double-click it: Location); every
  wire number that lands in two locations is listed, run by run, with the terminal (TB1-12) or
  device pin (CR1:A1) it lands on at each end.
- Type each run's cable and type (W101, 12C #14 TC), choose numbered or color-coded
  conductors, and type any conductor's color. Save the pull list as CSV, or as a PDF with a
  page per run and columns to tick off what's pulled and landed.

## 0.14.1

**Faster**
- Sheets with a lot of text draw and zoom much faster: text is now drawn the way Qt draws it
  fastest (a sheet of 2,000 notes zoomed in 0.6 s instead of 22 s). It looks the same; PDFs
  and printouts still get exact vector letters.

**Fixed**
- AutoCAD Electrical schematic components brought in with a DXF or DWG (TAG1: CR1, M1) are
  now counted in the bill of materials.
- Export to DXF no longer stops with "LAYER 'Defpoints' already exists" after a DXF or DWG
  drawing with dimensions was imported into the project.

## 0.14

**New**
- Bill of materials (Sheets menu, Output tab): every part the project uses, once, with how
  many, by manufacturer and catalog number, with its tags and sheets; a device and its panel
  footprint count once; DIN rail and wire duct as the stock lengths to buy. Save it as CSV for
  a spreadsheet or a purchase order.

## 0.13.5

**New**
- Use as title block (Sheets menu): select a title block that came with a DXF or DWG drawing and
  make it the project's title block, on every sheet. Its attribute fields become fields
  (AutoCAD Electrical's drawing number, sheet, revisions...), with their values.

## 0.13.4

**New**
- Multiline text (MT): a note of several lines as one object, wrapped to the width of a box
  you draw, typed in a box; double-click to edit it. Multiline text in DXF and DWG drawings
  comes in as one, and goes out as one.

## 0.13.3

**New**
- Hatch (H): click inside a closed shape to fill it solid, with 45-degree lines, a crosshatch
  or level lines; shapes inside it stay open. Hatches in DXF and DWG drawings come in as
  hatches and are written out as hatches.
- Parts from other programs' drawings keep their colors, as they showed there.
- Leader arrowheads are filled.

## 0.13.2

**New**
- Dimensions in DXF and DWG drawings come in as dimensions: linear and aligned ones measure,
  stretch with their grips and follow the sheet's scale, keeping any text they were given.

## 0.13.1

**New**
- Leader (LE): an arrow pointing at a part, with a note (one or several lines) or a balloon
  with an item number that counts up by itself. One tool for AutoCAD's leaders and
  multileaders; double-click one to change it. Leaders and multileaders in DXF drawings come
  in as leaders.

## 0.13

**New**
- Blocks in DXF and DWG drawings stay blocks: each terminal, module or drive comes in as one
  object you can click, move, copy and label, with its attributes. AutoCAD Electrical's
  P_TAG1, DESC1-3, MFG and CAT become the part's tag, description, manufacturer and catalog
  number. Explode still takes one apart, and Edit block saves one to your library.
- Opening a drawing made of blocks is lighter: a panel drawing that came in as 100,000 loose
  lines now comes in as a few hundred parts.

## 0.12.11

**Fixed**
- DWG files come in right: blocks keep their size and place (a scaled border no longer swallows
  the drawing), block attributes and dimensions with their values come through, and layers
  keep their names and colors. Before, many drawings made of blocks lost most of their
  content or had it in the wrong place and at the wrong size.
- Opening big DXF and DWG drawings made of blocks is much faster.

## 0.12.10

**New**
- Drag a DXF or DWG from Explorer onto the drawing to import it right there (it comes in
  selected, ready to move). Drop it anywhere else in the window to open it as its own
  project; dropping a KanzonasCAD project opens it.

## 0.12.9

**New**
- The drawn date fills itself in: a new project starts with today's date ({Drawn date}).
- A print stamp: {Print date} shows when a PDF or DXF was made, so a paper copy shows how old
  it is. The built-in title blocks show DRAWN, REV DATE and PRINTED (a project made before
  this keeps its title block: Project properties can swap in the new one).

**Fixed**
- KanzonasCAD could crash some time after the Sheet scale window had been opened and closed.

## 0.12.8

**New**
- Revisions: New revision... (Sheets menu and Sheets tab) adds the next revision (0, 1, 2...)
  dated today; Revisions... shows and edits the whole history. The title block's revision and
  date now follow it on their own, sheet by sheet, and new fields ({Rev 1}, {Rev 1 date}...)
  fill a revision table.

**Fixed**
- Clicking OK in Project properties without changing anything marked the project as changed.

## 0.12.7

**New**
- Footprint label: select footprints and choose what they show written on them: their tag,
  part number, description or block name, or nothing (Modify > Footprint label, the Panel
  tab, or right-click). Each footprint keeps its own choice, and one Undo takes it back.

## 0.12.6

**New**
- Footprints snap onto DIN rail: while you place, move, copy or drag one, it locks onto the
  rail's centerline as soon as it comes over a rail, and slides along it. Bring it close to a
  part already on the rail and it butts right up against it.
- Each footprint can say where its rail clip is (for parts whose clip isn't halfway up): in
  Edit block, move the pink DIN RAIL marker to the middle of the clip.

## 0.12.5

**New**
- Duplicate a symbol or footprint to make one that is almost the same: Duplicate... in the
  Library (or Library > Duplicate block...) asks for a new name, copies everything but the
  catalog number, and opens the copy in Edit block right away.
- Save block as... in a block's tab saves it under a new name and leaves the original as it
  was.

**Fixed**
- Imported DXF and DWG drawings that came in with only a few lines: flat 3D polylines,
  hatches (their outlines), solids, multileaders, arrays of blocks (MINSERT) and objects from
  AutoCAD Electrical or Mechanical were left out; now they come in.
- Arcs, circles and text inside mirrored blocks landed mirrored in the wrong place.
- A drawing kept in its layout (paper space) instead of model space came in all but empty;
  it is now read from its layout.
- Anything still left out is named in a message after the import.

## 0.12.4

**New**
- Delete several layers at once: in Layers..., select them (Ctrl+click or Shift+click, or
  Select unused for the empty ones) and click Delete. Empty layers go right away; for layers
  that still hold objects, it asks whether to delete them too or keep them. One Undo brings
  everything back.
- The Panel tab has the layers too: the current layer, the list of layers to show, hide,
  lock or unlock, Layers..., Color, Hide layer and Show all.

**Fixed**
- A layer used only by the title block could be deleted as if it were empty.
- Black objects (or a black layer) no longer disappear on the black drawing: they are drawn
  white there, and still print black.
- DIN rail and wire duct always go straight (a snap a little off the line made them slant),
  and stretching an end keeps them straight. To center things on a rail, snap to a mounting
  slot's center, the middle of an edge, or anywhere along its centerline.

## 0.12.3

**New**
- The ribbon shows each group's name under its buttons (Rail and duct, Dimensions, Blocks...),
  so things are easier to find. View > Ribbon group names turns them off.
- Typing PANDUIT starts Wire duct.
- Hold Shift with a window or lasso to take everything it catches out of the selection (as
  Shift+click does for one object).
- Blocks can carry a catalog (part) number too: Make block and Block properties ask for it,
  placing the block fills it in, and the Library's search finds it.

**Fixed**
- Imported DXF and DWG drawings lost their dimension values and all their multi-line text
  (MTEXT): they come through now, each where it belongs.

## 0.12.2

**Fixed**
- Measuring: the second point of a dimension snaps again with Ortho on (Ortho no longer bends
  the points a dimension measures), and the corners, ends and middles of footprints and other
  placed blocks snap too, as in AutoCAD. Wires still go to a symbol's pins first.

## 0.12.1

**Fixed**
- A quick drag to select (press, move fast, let go) selected nothing. It now selects as a
  window from where you pressed to where you let go: left to right what is wholly inside,
  right to left what it crosses too. Drawing a loop around objects is still a lasso.
- With Ortho on, object snaps no longer grab points far from the crosshair: they are looked
  for where the crosshair is, on the Ortho line, not where the mouse really is.

## 0.12

**New**
- Symbols and footprints can say who makes them: **Manufacturer**, **Family** and **Series**
  (all optional). Each field explains itself, offers what your library already holds, and a
  "?" button opens a short section of the manual about what they mean.
- The Library popup searches them too, and two lists above the symbols show one
  manufacturer's or one family's blocks. Placing a block fills in its manufacturer.
- **Properties...** changes a library block's name, category, description, manufacturer,
  family, series and pin names. Renaming it keeps your parts linked to it.
- **Edit block...** opens a library block's drawing in a tab of its own, with its pins and tag
  shown as texts you can move, rename, copy or erase. Change it with any command, then
  **Save block**.
- After a block is changed, KanzonasCAD asks whether to update its copies in your project:
  one step (Undo takes it back), and the wires stay on the pins.
- **Align objects** on the Panel tab lines up footprints, DIN rail and duct: left, center,
  right, top, middle or bottom, to one of them you pick.
- Ctrl+arrow keys move the selected objects one snap step (1/8 inch to start);
  Ctrl+Shift+arrow keys move them a tenth of that. Wires on a moved symbol come along.

**Fixed**
- Footprints made from a manufacturer's drawing (thousands of lines and arcs) no longer make
  the program freeze: moving one, hovering over one and snapping near one are quick again.
- Opening a DXF or DWG drawing (with a double-click, or Open...) showed it in a random place,
  sometimes off the page. The drawing is now put on the sheet and shown: moved to the middle
  when it was drawn somewhere else, and, when it is bigger than the sheet, the sheet gets a
  scale it fits at (the drawing stays its real size). Importing into a sheet keeps its
  coordinates, as before.
- Import DXF or DWG remembers the folder you last imported from.
- The list of running object snaps (the arrow next to OSNAP in the status bar) stays open
  while you tick and untick snaps, so you can set several in a row. Click outside it or press
  Esc when done.
- Make block on a panel sheet starts on Panel footprint (on Schematic symbol on other
  sheets).

## 0.11.9

**Fixed**
- Moving the mouse while drawing, with object snaps on, no longer lags behind on a busy sheet
  (it was worst zoomed out, and still noticeable zoomed in). The crosshair and snap markers
  now follow the mouse without the whole drawing being drawn again on every move.

## 0.11.8

**New**
- A violet icon, so KanzonasCAD is easy to tell apart from KanzonasPDF on the taskbar, the
  desktop and the Start menu (both were red). The logo in Help > About is violet to match.
  Your projects, library and settings are not affected.

## 0.11.7

**New**
- Rotate a sheet: Rotate sheet clockwise (Ctrl+Shift+Plus) and Rotate sheet counterclockwise
  (Ctrl+Shift+Minus), in the Sheets menu. The border, zones and title block turn with the
  sheet, and your drawing stays upright: a tall, narrow cabinet on a tall sheet.
- The Sheet scale window says when turning the sheet would print the drawing bigger ("1:4
  instead of 1:8") and turns it in one click.

## 0.11.6

**New**
- Setting a panel sheet's scale is easier. Sheet scale... shows the sheet with your drawing on
  it at the scale you pick, says what the scale means ("1 inch on paper = 4 inches of panel"),
  and turns red when the drawing is too big, naming a scale that fits.
- Fit picks the biggest scale at which everything fits, clear of the title block. Before
  anything is drawn, give the cabinet's width, height and depth: Fit leaves room for its front
  and its side.
- Click Scale in the status bar for Fit and the common scales in one click. It warns
  ("doesn't fit") when the drawing runs past the border, and Export to PDF asks first.

## 0.11.5

**New**
- A portable version for Windows (the portable zip on the Releases page): unzip it anywhere, a USB
  stick say, and run it. Your settings, library and recovery copies stay in a data folder
  beside it, and nothing is left on the computer. Update now keeps that folder.
- Linux: KanzonasCAD-x86_64.AppImage, one file that runs on Ubuntu 22.04, Debian 12, Fedora 36
  and newer. Make it executable and run it; Update now replaces it with the new version.
- A KanzonasCAD Portable package for the PortableApps.com Platform is on its way.

## 0.11.4

**Fixed**
- Opening a damaged DXF file could garble long multi-line text; DXF files saved in the Korean
  Johab code page couldn't be read. (The DXF library, ezdxf, updated to 1.4.5.)

## 0.11.3

**New**
- A refreshed logo, matching KanzonasPDF's letter for letter. Help > About KanzonasCAD now shows it.

## 0.11.2

**Fixed**
- Moving two symbols with a wire between them could crash KanzonasCAD and lose the move (when
  they moved exactly the wire's length). The wire now moves along with them.

## 0.11.1

**Fixed**
- Drawing on big sheets is much faster: on a sheet with 12,000 wires, adding a wire (with its
  number, dots and crossings) takes about a twentieth of a second instead of more than half a
  second.
- Wire numbers no longer sit on top of a crossing's loop or gap.
- On/off menu items (Help > Check for updates automatically, View > Grid display, Snap to
  grid...) show a check box, so you can see whether they're on.

## 0.11

**New**
- Project templates: set a project up once (settings, wire colors, title block and its fields,
  even sheets) and File > Save as template.... New projects start from it, or pick one with
  New project from template....
- Edit > Options...: the theme, library folder, template for new projects, how many backups to
  keep, how often to autosave, and the drafting settings, in one place.

## 0.10.12

**New**
- Delete component: deletes a symbol and joins its wire back up, so deleting a contact
  leaves the rung whole. The Delete key still just erases.

## 0.10.11

**New**
- Two wires on one terminal: a second wire on a pin leaves it on a short angled lead, then runs
  straight beside the first. A third goes on the other side.

**Fixed**
- Three or more wires on a pin no longer get a junction dot.

## 0.10.10

**New**
- Trim wire: click a piece of wire and it goes, up to the nearest wire or pin. No cutting
  edges to pick.
- Delete wire: deletes only the wires among the selected objects, or the wires you click.
- Clean up wires: joins wires that meet end to end, removes wires drawn twice or of no
  length, and tells you how many wire ends connect to nothing.
- Wires are cleaned up as you draw: a wire carried on from another's end joins it, and one
  drawn over another isn't added twice (Project properties, Schematic, to turn it off).

## 0.10.9

**New**
- Title block position (Project properties, General): in the lower right corner, as a
  right-hand strip, or along the bottom. With a strip the zones stop at the title block, so
  grid references never point into it.
- A ready-made title block for each position, with the same fields (Undo puts yours back).

## 0.10.8

**New**
- The last AutoCAD snaps: Extension, Parallel and Apparent intersection, with AutoCAD's
  tracking (hover over a line or its end first).
- Turn each snap on or off from the status bar: the arrow on OSNAP lists them all.

## 0.10.7

**New**
- Scoot: slide devices along their wire, as in AutoCAD Electrical. The wires follow, and the
  device never leaves its wire.
- Align devices: line devices up on their own wires (the same column on rungs), as AutoCAD
  Electrical's Align.

## 0.10.6

**Fixed**
- Text could come in huge: a second click set its height, and every new text kept it. Now you
  click once and type. Type H, R or J before clicking for the height, rotation or
  justification. A height left huge goes back to 1/8 inch.
- Saving several times within a second could keep the wrong backups (and delete the newest
  ones). Backups are now kept in the order they were saved.

## 0.10.5

**New**
- Undo and Redo arrows right after the menus.
- Layers, quickly: a layer list with a light bulb and a lock for each layer; Hide layer, Show
  only this layer, Show all layers, Lock layer and Unlock all layers.

**Fixed**
- The Sheets menu listed dimension, DIN rail, wire duct and wire crossing commands that belong in Draw.

## 0.10.4

**New**
- Object snaps as in AutoCAD: Node, Perpendicular, Tangent, Nearest and Geometric center join
  Endpoint, Midpoint, Center, Quadrant, Intersection and Insertion. Choose the ones that run
  all the time in Drafting settings.
- A snap for one point: type PER, TAN, NEA... at a point prompt, or Shift + right-click.

## 0.10.3

**New**
- Wire crossings: choose how wires that cross are drawn, plain, with a gap or with a loop
  (Project properties, Schematic). They're found by themselves.
- Wire crossing (WX) adds one by hand where one wasn't found, or hides one (N).

## 0.10.2

**New**
- A bigger CAD on the icon (and on the installer's blue one).

## 0.10.1

**New**
- KanzonasCAD has its own icon: the KanzonasPDF cactus and sunflower with a green CAD tag. It
  shows in the window, the taskbar, the Start menu and on .kzcad files. The installer's icon is
  the same in blue, as KanzonasPDF's is.

## 0.10

**New**
- DIN rail (TS35 x 7.5, TS35 x 15, TS15) and wire duct (2 x 3, 50 x 75 mm... any size) at
  real size: click both ends or type the length, and stretch them with their grips.
- Panel materials: how much rail and duct the project takes, how many stock lengths that is,
  and the cut lengths. Save it as CSV.

## 0.9

**New**
- Panel sheets have a scale (1:4, 3" = 1'-0"...): draw the panel at real size and it prints at
  that scale, with the border, title block and text at their normal size. Sheet scale... on
  the Panel tab, or click Scale in the status bar.
- Dimensions: Linear dimension (DLI) and Aligned dimension (DAL) measure the real distance.
- {Scale} for the title block. Footprints can't be scaled by accident on a panel sheet.

## 0.8

**New**
- Open and import AutoCAD DWG drawings directly (AutoCAD 2018 format and older, which is what
  every current AutoCAD saves), with nothing to install. File > Open... or Import DXF or DWG
  into this sheet....
- If a DWG can't be read and the free ODA File Converter is installed, KanzonasCAD uses it by
  itself.

## 0.7

**New**
- Three-phase symbols: 3-pole breaker, disconnect and fuses, contactor power contacts, overload
  heaters, a 3-phase motor and a VFD. Their poles line up with a 3-wire bus.
- Terminal strips: terminals belong to a strip, show its tag and number themselves 1, 2, 3.
- PLC I/O: input and output points belong to a PLC card, list under it and show their address.
- A power supply (AC in, DC out).

## 0.6

**New**
- Wire numbers: every wire gets its number by itself (6001, 6002 on page 6), one per connected
  wire, and keeps it. Double-click a wire to type your own; Renumber sheet puts them in order.
- Distribution blocks: the wires coming out take the incoming number with A, B, C added.
- Off-sheet connectors: a wire continuing on another sheet keeps its number, and each end
  shows where the other one is.

**Fixed**
- Trimming a wire turned the pieces into plain lines.

## 0.5

**New**
- Contacts belong to their coil: place a contact and press Enter to take the nearest coil, or
  type a tag. The contact shows the coil's tag and follows it when it changes.
- Cross-references: under each coil, a list of its contacts and where they are (NO 6-D3);
  under each contact, where its coil is (6-D1). They update by themselves.
- Freeze cross-references on an issued sheet, or turn automatic updates off for the project
  and use Update cross-references. The status bar tells you when they're out of date.

## 0.4.1

**New**
- A Windows installer: download `KanzonasCAD-v0.4.1-setup.exe` and run it. Install it for
  yourself (no administrator rights needed) or for everyone on the PC. You get a Start menu
  entry, and .kzcad projects open with a double-click.
- An installed KanzonasCAD updates itself with Update now. A copy installed for everyone asks
  for administrator rights first.

## 0.4

**New**
- Devices tag themselves by page: CR601, CR602, M601 on page 6. Copies get their own tag, and
  tags follow when a sheet's page number changes.
- Type a tag yourself and it stays (locked). Renumber sheet puts the rest in order, across then
  down or down then across.

**Fixed**
- Mirror, keeping the originals, could replace an original instead of adding the copy.

## 0.3.3

**Fixed**
- The tool icons vanished when Windows was in dark mode. Light, Dark and Same as system now
  mean exactly that, and the icons always stand out from what's behind them.

## 0.3.2

**New**
- KanzonasCAD now updates itself: it checks for new versions once a day, shows what changed,
  and Update now installs it (Help > Check for updates...).
- Each new version is published on the Releases page with a Windows download.

## 0.3.1

**New**
- The Library opens as a popup (Insert symbol, Insert footprint) instead of taking room at
  the side of the drawing, as AutoCAD Electrical's icon menu does.
- Circle has AutoCAD's other ways: center and diameter, 2-point, 3-point, tangent to two
  objects with a radius; the ribbon button shows the one used last.
- Bus: several wires side by side, as many turns as you need, all turning together.
- Lines on screen are drawn crisp, as in AutoCAD.

## 0.3

**New**
- Wires (W): click to click, straight across and up or down; a wire ends by itself on a pin
  or another wire, with a dot where wires join.
- Moving a symbol drags its wires along; dropping a symbol onto a wire wires it in.

**Fixed**
- Starting another command no longer throws away a wire or polyline being drawn.

## 0.2

**New**
- Your own library of schematic symbols, panel footprints and parts, kept in a folder outside
  the program (Documents\KanzonasCAD Library), for every project from now on.
- 27 built-in JIC/NFPA symbols: coils, contacts, pushbuttons, switches, fuses, breakers,
  overloads, lights, motor and more.
- Make block (B) turns a drawing into a symbol (with pins and a tag) or a panel footprint;
  parts link a manufacturer and catalog number to both.
- Scale by Reference brings a manufacturer's drawing to its real size; lengths can be typed in
  millimeters (45mm).
- Sheets start with rows A to H; the zones along the top and down the left are editable
  (how many, and where they start), and references follow them.
- Project properties (General, Schematic, Panel) and Sheet properties, as in AutoCAD
  Electrical: sheets follow the project's size and zones unless they have their own, and can
  have their own revision.
- Automatic backups: each Save keeps the version before it (the last 10), and unsaved work
  is autosaved every 5 minutes and offered back if KanzonasCAD didn't close normally.
- Sheets have a type (Schematic, Panel, Report, Other) that brings up the matching ribbon tab.
- Schematic and Panel ribbon tabs; objects take their layer's color unless you give them
  their own (Color...); wire, symbol, footprint and dimension colors in Project properties.
- Text justification like AutoCAD's (top, middle, bottom; left, center, right), and
  double-click a text to change its wording, height, angle or justification.

## 0.1

**New**
- The first version of KanzonasCAD, a free electrical CAD program for Windows and Linux.
- Projects with as many sheets as you need, each with a grid of zones (6-D1) along the top and
  left, and a title block you can redraw yourself (Sheets > Edit title block), with fields
  like {Customer} and {Sheet} OF {Sheets} filled in on every sheet.
- A black drawing area like AutoCAD's; PDFs always print black on white.
- AutoCAD-style drawing: command line (L, PL, C, M, CO, RO, TR...), object snaps, ortho, polar
  tracking at the angles you choose, grid snap, grips, undo and redo.
- Selecting like AutoCAD: the object under the cursor lights up, window and crossing
  selection, and the lasso (hold the button and draw around objects).
- Drag selected objects to move them (hold Ctrl to copy); the cursor shows a move arrow
  when you are over something you can drag.
- Layers, copy and paste, DXF import and export, PDF export.
- The same look as KanzonasPDF: menus, ribbon tabs and light or dark theme.
