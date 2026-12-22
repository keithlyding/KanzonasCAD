"""A length field in inches that also takes a length typed in millimeters or centimeters, as
the command line does: 5mm, 0.5cm, 0.25in or 0.25" (a PLCtalk reader, Dec 2026: "cannot see
in options for grid spacing in metric"). It shows inches: 5mm typed shows 0.19685039 in.

A field with " in" as its suffix reads units; any other is a plain QDoubleSpinBox. The value is
kept to 8 decimals, whatever the field shows, so 5 mm is 0.19685039 in and 100 steps of a grid
of it are 500 mm to within 0.0001 mm; it shows the decimals it was given, more only when the
value needs them."""
import re

from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QDoubleSpinBox

KEPT = 8                    # decimals kept, whatever is shown
_UNIT = re.compile(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*(mm|cm|in|\")?\s*$", re.I)
_PART = re.compile(r"^\s*[-+]?(?:\d+\.?\d*|\.\d*)?\s*(?:m|c|i|mm|cm|in|\")?\s*$", re.I)
_PER_INCH = {"mm": 1 / 25.4, "cm": 1 / 2.54, "in": 1.0, '"': 1.0}


def inches(text):
    """The inches a length typed as text is (5mm, 0.5cm, 0.25in, 0.25", 0.25), or None."""
    m = _UNIT.match(text or "")
    if not m:
        return None
    return float(m.group(1)) * _PER_INCH[(m.group(2) or "in").lower()]


class InchBox(QDoubleSpinBox):
    """QDoubleSpinBox for a length in inches, also typed in mm or cm (see the module)."""

    def __init__(self, *args):
        self._places = 2
        super().__init__(*args)

    def setDecimals(self, n):
        self._places = n
        self._keep()

    def setSuffix(self, suffix):
        super().setSuffix(suffix)
        self._keep()

    def _keep(self):
        """KEPT decimals kept for a length, the ones shown for any other number."""
        super().setDecimals(max(self._places, KEPT) if self._lengths() else self._places)

    def _lengths(self):
        return self.suffix().strip().lower() == "in"

    def _bare(self, text):
        """The text without the field's prefix and suffix."""
        t = text
        if self.prefix() and t.startswith(self.prefix()):
            t = t[len(self.prefix()):]
        if self.suffix() and t.endswith(self.suffix()):
            t = t[:-len(self.suffix())]
        return t

    def textFromValue(self, value):
        if not self._lengths():
            return super().textFromValue(value)
        s = "%.*f" % (KEPT, value)
        if "." in s:
            head, tail = s.split(".")
            tail = tail.rstrip("0")
            tail = tail + "0" * max(0, self._places - len(tail))
            s = head + ("." + tail if tail else "")
        return s

    def valueFromText(self, text):
        if not self._lengths():
            return super().valueFromText(text)
        got = inches(self._bare(text))
        return round(got, KEPT) if got is not None else self.value()

    def validate(self, text, pos):
        if not self._lengths():
            return super().validate(text, pos)
        t = self._bare(text)
        got = inches(t)
        if got is not None and self.minimum() <= round(got, KEPT) <= self.maximum():
            return QValidator.Acceptable, text, pos
        if got is not None or _PART.match(t):
            return QValidator.Intermediate, text, pos
        return QValidator.Invalid, text, pos
