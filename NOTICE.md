# Notices

KanzonasCAD is licensed under the PolyForm Shield License 1.0.0 (see LICENSE); versions 0.20
and earlier were released under the MIT License. It is built on:

- Qt for Python (PySide6), LGPL-3.0 - https://www.qt.io/qt-for-python
- ezdxf, MIT - https://github.com/mozman/ezdxf
- QtAwesome, MIT, for its copy of the Material Design Icons font (Apache-2.0) -
  https://github.com/spyder-ide/qtawesome
- ezdwg, MIT - DWG reading and writing - https://pypi.org/project/ezdwg/
- openpyxl, MIT - reports saved as Excel workbooks - https://foss.heptapod.net/openpyxl/openpyxl;
  with et_xmlfile (MIT), which it asks for
- pdfminer.six, MIT - Import PDF - https://github.com/pdfminer/pdfminer.six; with
  charset-normalizer (MIT), cryptography (Apache-2.0 or BSD-3-Clause), cffi (MIT) and
  pycparser (BSD-3-Clause), which it asks for
- pypdf, BSD-3-Clause - the cross-reference links in Export to PDF -
  https://github.com/py-pdf/pypdf

Artwork and type: the app icon, logo and their cactus and sunflower are the owner's artwork
(`assets/`). The logo's lettering is set in Roboto Condensed ("Kanzonas"), Saira Condensed
("CAD") and Inter (the tagline), all under the SIL Open Font License 1.1 (Google Fonts);
The logos are made in the Kanzonas-Site repository's `brand/` folder
(https://github.com/keithlyding/Kanzonas-Site), the single source of truth for every Kanzonas logo.

The ribbon (`kanzonascad/ribbon.py`) and theme (`kanzonascad/theme.py`) come from KanzonasPDF
(same owner), so the two apps look alike. So does the packaging (`kanzonascad/paths.py`, the
self-updating parts of `kanzonascad/updates.py`, `packaging/linux/`,
`tools/make_portableapps.py`, `tools/make_paf_icon.py`), so the two install and update alike.

The Linux AppImage starts with the AppImage runtime (MIT, https://github.com/AppImage/type2-runtime),
packed by appimagetool (MIT, https://github.com/AppImage/appimagetool).
