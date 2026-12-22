# KanzonasCAD

![KanzonasCAD](assets/kanzonascad-logo.png)

A free electrical CAD program for Windows and Linux (macOS planned), for people
who know AutoCAD but want fewer commands, fewer settings and fewer surprises.

**Made for Linux as much as Windows.** The big electrical CAD programs run on Windows only.
KanzonasCAD runs natively on Linux: the same program, the same features and the same project
files as on Windows (a `.kzcad` saved on one opens on the other), built and tested on Linux on
every change, as a single AppImage that needs no installing and updates itself. Draw the
schematic on a Linux workstation and open it on a Windows laptop in the shop, or the other way
round. DXF and DWG in and out work the same on both, so drawings still go to and from
people on AutoCAD.

- AutoCAD-style drawing: command line, object snaps, ortho, polar tracking, grips (corners
  and the middles of sides), window/crossing/lasso selection, Array, Offset, and Number texts
  (1, 2, 3; A, B, C; S1, S2... down or across).
- Projects of ANSI sheets with a grid of zones (`6-D1` references) and an editable title block.
- A library of your own: JIC/NFPA schematic symbols, panel footprints and parts, with 44
  symbols and 34 generic footprints (breakers, contactors, relays, power supplies, terminals,
  fused disconnects, starters with overloads, drive control terminals...) built in.
- A library shared with your team: keep it in a folder OneDrive, SharePoint or a network drive
  syncs, beside one of your own. What others save shows up while KanzonasCAD is open, and
  opening a project names its blocks that differ from the library's.
- A block editor: change any symbol or footprint in a tab of its own, add pins by clicking,
  and rename, move, reorder or delete them in a list; pin names can show on the drawing.
- Wires and buses that stay attached to symbols, land on their pins, and go around the symbols
  in their way (how far is a setting); drag a run of wire sideways and the wires on it follow.
- Device tags by page number (`CR601`), contacts linked to their coil, and cross-references
  that update themselves.
- Three-phase power symbols, terminal strips that number their terminals, PLC I/O points and
  whole PLC I/O modules (Rockwell POINT I/O and generic ones, continued across sheets).
- Wire numbers (`6001`) that number themselves, with distribution blocks (`6001A`) and
  off-sheet connectors.
- Wire tools: Trim wire, Delete wire, Clean up wires, double landing on a terminal, Delete
  component that joins the wire back up, Scoot and Align devices on their wires (Scoot also
  slides a wire's gauge and color label along it), wire crossings drawn plain, with a gap or a
  loop.
- Panel sheets at a scale (1:4, 3" = 1'-0"...) with dimensions, DIN rail and wire duct at real
  size, footprints that snap onto the rail, and a materials list of the rail and duct to cut.
- Leaders with notes or numbered balloons, dashed boxes with a note (on their own or belonging
  to a device), hatch and solid fill, multi-line text.
- Reports: a bill of materials (parts by manufacturer and catalog number), and Cables between
  locations: what to pull between panels and where every wire lands on both sides (TB1-12),
  with the cable, its type and the conductors' colors or numbers (CSV and PDF); a wire list, a
  terminal strip list and a terminal plan (CSV or Excel).
- Terminal strips: a strip editor (terminals in order with the wires on each side, reorder,
  renumber, spares and jumpers, one Undo), and jumpered terminals with holes: the source wire
  in the first hole and the drops in the rest, as many as the terminal block has (a group with
  more wires than holes is marked red).
- Project templates, title block position (corner, right-hand or bottom strip), Options, and
  reopening the files you had open last.
- DXF in and out, DWG in (AutoCAD R13-2018) and out (AutoCAD 2000 format), PDF out, and the lines and text of a PDF in. Imported blocks stay blocks, AutoCAD
  Electrical's attributes (P_TAG1, DESC1, MFG, CAT) become tags and parts, dimensions stay
  dimensions, and an imported title block can become the project's.

![A control circuit: field devices through terminals, cross-references and wire numbers](docs/screenshot-schematic.png)

![Its panel at 1:4: footprints on DIN rail between wire duct](docs/screenshot-panel.png)

![A panel layout drawn in AutoCAD Electrical, opened as a DWG](docs/screenshot-imported-dwg.png)

![Cables between locations: what to pull and where each wire lands](docs/screenshot-cables.png)

![A cable mark names the conductors of a 480V circuit drawn as plain wires](docs/screenshot-cable-marks.png)

![A new revision highlighted in the title block on its first print](docs/screenshot-revision.png)

![The bill of materials: an E-stop's contact blocks and a disconnect's fuses on lines of their own](docs/screenshot-bom.png)

Coming next: macOS (Apple Silicon and Intel), and check-out and check-in of sheets. The plan
is in [docs/ROADMAP.md](docs/ROADMAP.md).

Press **F1** in the app for the user manual (chapters on the left, and a search box).

## Install on Windows (the easy way)

1. Open the **[Releases page](https://github.com/keithlyding/KanzonasCAD/releases)** and, under
   the newest version, download **`KanzonasCAD-v<version>-setup.exe`**.
2. Run it. It asks whether to install for you only (no administrator rights needed) or for
   everyone on the PC (Windows asks for administrator rights). From 0.31.17 the setup and
   the program are code-signed, so Windows names their publisher; while a new signature builds
   its reputation, SmartScreen may still warn: **More info** > **Run anyway**. (Before 0.31.17
   they weren't signed, and Windows warned about an unknown publisher.)
3. Start KanzonasCAD from the Start menu. Double-clicking a `.kzcad` project opens it too.

**Updates:** KanzonasCAD tells you when a new version is out (or use **Help > Check for
updates...**). **Update now** downloads it, checks it, and installs it over your copy. Your
projects, library and settings stay as they are. A copy installed for everyone is updated
for everyone, after Windows' administrator prompt.

**Uninstall:** Windows **Settings > Apps > Installed apps > KanzonasCAD > Uninstall**. Your
projects and your library (in Documents) are kept.

**Portable (no install; nothing left on the PC):** download
**`KanzonasCAD-v<version>-portable.zip`**, unzip it anywhere (a USB stick, a network drive) and
run `KanzonasCAD\KanzonasCAD.exe`. Your settings, library and recovery copies stay in the
`data` folder beside it (because of the `portable.txt` file there). **Update now** replaces
the program files and keeps the `data` folder; or unzip a newer one over the same folder.
A PortableApps.com package (KanzonasCAD Portable) is made by every build too; see
[docs/portableapps.md](docs/portableapps.md).

## Install on Linux (the easy way)

Runs on 64-bit PC Linux from Ubuntu 22.04, Debian 12 or Fedora 36 on, and the systems built
on them (Linux Mint 21, Pop!_OS 22.04, Zorin OS 17 or newer...): it needs glibc 2.35 or newer.
Download **`KanzonasCAD-x86_64.AppImage`** from the
**[Releases page](https://github.com/keithlyding/KanzonasCAD/releases)** (64-bit PC; Ubuntu
22.04, Debian 12, Fedora 36 or newer), make it executable (`chmod +x
KanzonasCAD-x86_64.AppImage`, or Properties > Permissions > Allow executing file as program)
and run it. No installation or administrator rights needed. If it complains about FUSE or
`libfuse.so.2`: `sudo apt install libfuse2` (Ubuntu 22.04, Debian 12), `sudo apt install
libfuse2t64` (Ubuntu 24.04 and later), `sudo dnf install fuse-libs` (Fedora), or start it with
`--appimage-extract-and-run`. **Update now** replaces the AppImage with the new one (same name
and place) and starts it again. The same program is also a plain folder,
`KanzonasCAD-v<version>-linux.tar.gz` (unpack it and run `KanzonasCAD/KanzonasCAD`; it
doesn't update itself).

**In your applications menu:** a tool such as Gear Lever or AppImageLauncher adds the AppImage
to the menu (with its icon) and keeps it in one place. By hand, save this as
`~/.local/share/applications/kanzonascad.desktop`, with the path to your AppImage:

    [Desktop Entry]
    Type=Application
    Name=KanzonasCAD
    Comment=Electrical CAD: schematics and panel layouts
    Exec=/home/you/Applications/KanzonasCAD-x86_64.AppImage %f
    Categories=Graphics;Engineering;

**Checking a download:** every release is built from this repository's source code by
GitHub's own build servers, and lists the SHA-256 checksum of each download (`SHA256SUMS.txt`,
also at the end of the release notes). Compare it with `Get-FileHash <file>` in PowerShell on
Windows, or `sha256sum <file>` on Linux.

From the first release after 0.21.1, each download also has a signed build record (a GitHub
artifact attestation) saying which commit of this repository it was built from, and by which
run of its build workflow. With the [GitHub CLI](https://cli.github.com/) installed, check a
file with:

    gh attestation verify KanzonasCAD-x86_64.AppImage --owner keithlyding

It says the file passed and names the workflow and commit it came from; a changed or foreign
file fails. The records are also listed on the repository's Actions > Attestations page. This
checks that a download is genuine. From 0.31.17 the Windows setup and program are also
code-signed (Azure Artifact Signing, timestamped): right-click the file, Properties, Digital
Signatures shows the signature.

The rest of this page runs KanzonasCAD from its source code instead: for trying changes before
they're released, or on a PC where you can't run a setup.

---

## Command line basics (if you've never used it)

The steps below are typed into **Command Prompt**, a window where you give Windows commands
by typing instead of clicking. Nothing you type there can harm your drawings.

- **Opening it:** press the **Windows key**, type `cmd`, and click **Command Prompt**. (Not
  "PowerShell" or "Terminal": they work a bit differently and some lines below won't work as
  written there. If a window's title says PowerShell, close it and open Command Prompt.)
- **The prompt:** the window shows a line like `C:\Users\keith>`. That is the folder you're
  "in"; commands act on it. The `>` means it's waiting for you.
- **Typing a command:** type (or paste) **one line** from below and press **Enter**. Don't type
  the spaces at the start of the lines here; they're just how this page shows commands.
- **Pasting:** copy a line here, then in Command Prompt **right-click** (or press **Ctrl+V**)
  and press Enter.
- **Waiting:** a command is finished when the `C:\...>` line comes back. Some take a few
  minutes and print a lot (that's normal); don't type the next one until the prompt is back.
- **Red text or "error":** stop there, and copy what it printed (drag over it with the mouse,
  then press **Enter** or Ctrl+C to copy) to ask for help. See *If something goes wrong* below.
- **`cd`** means "change directory": go into a folder. `cd %USERPROFILE%\KanzonasCAD` goes
  into the KanzonasCAD folder in your user folder (`%USERPROFILE%` stands for
  `C:\Users\<you>`).
- **Up arrow** brings back the last command, so you don't have to retype it.

## Install from source on Windows (once)

This runs KanzonasCAD from its source code, so updating is one double-click. You need
**Python** (runs the program) and **Git** (downloads it and its updates).

**1. Install Python and Git.** Open **Command Prompt** (Start menu, type `cmd`) and run:

    winget install -e --id Python.Python.3.12
    winget install -e --id Git.Git

Accept the prompts. If `winget` is "not recognized", install them from the websites instead:
[Python 3.12](https://www.python.org/downloads/windows/) (tick **"Add python.exe to PATH"**)
and [Git](https://git-scm.com/download/win) (the default choices are fine).

**2. Close Command Prompt and open a new one.** A window opened before the installs doesn't
know about them yet; skipping this gives "'py' is not recognized".

**3. Check both work:**

    py --version
    git --version

You should see `Python 3.12.x` and `git version 2.x`.

**4. Download KanzonasCAD and what it needs:**

    cd %USERPROFILE%
    git clone https://github.com/keithlyding/KanzonasCAD.git
    cd KanzonasCAD
    py -m pip install -r requirements.txt -c constraints.txt

This makes the folder `C:\Users\<you>\KanzonasCAD`. The last line downloads about 200 MB (Qt,
the window toolkit) and takes a few minutes the first time only.

**5. Start it:**

    py -m kanzonascad

Or double-click **`KanzonasCAD.bat`** in the `KanzonasCAD` folder. For a desktop icon:
right-click `KanzonasCAD.bat` > **Show more options** > **Send to** > **Desktop (create
shortcut)**.

## Update from source on Windows

Double-click **`update.bat`** in the `KanzonasCAD` folder. It gets the newest tested version
(`main`) and anything new it needs, then says **Done**.

Or the same from Command Prompt:

    cd %USERPROFILE%\KanzonasCAD
    git checkout main
    git pull
    py -m pip install -r requirements.txt -c constraints.txt

Your projects (`.kzcad` files) and your symbol library are not touched by updating: they live
outside this folder. **Don't save projects inside the `KanzonasCAD` folder.**

### Trying a version that isn't finished yet

Work in progress lives on its own branch until it's built and merged into `main`. To try one
(the name comes from the person or agent working on it, for example `claude/tags`):

    cd %USERPROFILE%\KanzonasCAD
    git fetch
    git checkout claude/tags
    git pull
    py -m kanzonascad

Back to the tested version: `git checkout main` (or double-click `update.bat`).

### If something goes wrong

| What you see | What to do |
| --- | --- |
| `'py'` or `'git' is not recognized` | Open a **new** Command Prompt. Still there: install it again from the website above. |
| `Your local changes to the following files would be overwritten` | You (or something) changed a file in the folder. Throw those changes away with `git checkout -- .` and run the update again. |
| `fatal: not a git repository` | You're not in the folder: run `cd %USERPROFILE%\KanzonasCAD` first. |
| `cd %USERPROFILE%...` says the path can't be found, or `%USERPROFILE%` shows up as text | You're in PowerShell, not Command Prompt. Open Command Prompt (Windows key, type `cmd`), or in PowerShell type `cd ~\KanzonasCAD` instead. |
| Nothing happens, the cursor just blinks | The command is still working (downloads take minutes). Wait for the `C:\...>` line to come back. |
| `No module named ...` when starting | Run `py -m pip install -r requirements.txt -c constraints.txt` again. |
| Anything else | Start it from Command Prompt with `py -m kanzonascad` and send the last lines it prints. |

Starting over is always safe: delete the `KanzonasCAD` folder and repeat step 4.

## Install from source on Linux

    sudo apt install python3 python3-pip python3-venv git      # Debian/Ubuntu
    git clone https://github.com/keithlyding/KanzonasCAD.git
    cd KanzonasCAD
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt -c constraints.txt
    .venv/bin/python -m kanzonascad

Update: `git checkout main && git pull && .venv/bin/pip install -r requirements.txt -c
constraints.txt`.

## Windows without installing (the zip)

Each version on the **[Releases page](https://github.com/keithlyding/KanzonasCAD/releases)**
also has `KanzonasCAD-v<version>-windows.zip`: unzip it anywhere (a USB stick, a shared
drive) and run `KanzonasCAD\KanzonasCAD.exe`. From 0.31.17 the program is code-signed;
SmartScreen may still warn while its signature builds a reputation: **More info** > **Run
anyway**. KanzonasCAD then tells you about new versions and updates
itself (Help > Check for updates...).

---

## For developers

Self-test: `py -m kanzonascad --selftest selftest.log` (exit code 0 = passed).
Tests: `py -m unittest discover -s tests -p "test_*.py" -t .`
Development rules: [AGENTS.md](AGENTS.md).

Licensed under the PolyForm Shield License 1.0.0 (see [LICENSE](LICENSE)): free to use,
including at work and for paid projects, and the source stays open to read. Versions 0.20
and earlier were released under the MIT License and remain available under it. See
[NOTICE.md](NOTICE.md) for the libraries it is built on.
