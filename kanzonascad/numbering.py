"""Numbering texts (no Qt; the owner, 0.16: "automatic numbering. So I would select whatever
text boxes and then choose 1,2,3...; A,B,C...; S1, S2, S3...; A1, B2,C3... etc and it would
change the ones selected either top to bottom, left to right or left to right, top to
bottom"), as AutoCAD Express Tools' TCOUNT.

A number is prefix + the sequence's value + suffix. Sequences:
- "number": 1, 2, 3 (start and step any whole numbers; padded to digits: 01, 02);
- "letter": A, B, C ... Z, AA, AB (start a letter; step whole);
- "lower": a, b, c ...;
- "letter_number": A1, B2, C3 (the letter and the number go up together).
The texts are taken in order: "down" (top to bottom, then the next column to the right) or
"across" (left to right, then the next row down); texts at about the same height (or the same
place across) make one row (or column)."""

SEQUENCES = ("number", "letter", "lower", "letter_number")
ORDERS = ("down", "across")
MODES = ("replace", "before", "after")


def letters(n):
    """1 -> A, 26 -> Z, 27 -> AA (as spreadsheet columns)."""
    out = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def letter_index(s):
    """A -> 1, Z -> 26, AA -> 27; None when it isn't letters."""
    s = (s or "").strip().upper()
    if not s or not s.isalpha() or not s.isascii():
        return None
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n


def value(sequence, i, start="1", step=1, digits=0, letter_start="A"):
    """The i-th (from 0) value of a sequence."""
    if sequence in ("letter", "lower"):
        k = (letter_index(start) or 1) + i * step
        v = letters(max(1, k))
        return v.lower() if sequence == "lower" else v
    num = int(start) + i * step
    txt = str(abs(num)).zfill(max(0, int(digits)))
    txt = ("-" + txt) if num < 0 else txt
    if sequence == "letter_number":
        k = (letter_index(letter_start) or 1) + i * step
        return letters(max(1, k)) + txt
    return txt


def labels(count, sequence="number", start="1", step=1, digits=0, prefix="", suffix="",
           letter_start="A"):
    return [prefix + value(sequence, i, start, step, digits, letter_start) + suffix
            for i in range(count)]


# (a block's attributes Number texts or attributes doesn't offer: its identity and links,
# numbered by their own commands)
NOT_NUMBERED = ("TAG", "DEV", "PARENT", "TAG_LOCK", "TAGLINK", "PINS", "XREF", "FROM", "XDEV",
                "TERM", "STRIPGRP", "PINS_TYPED")


def _middle(e):
    """Where a text is for ordering: its insertion point (texts in a column line up on it,
    however long each is: their middles don't), else the middle of its box (a block's: its
    insertion point can be anywhere on it, a corner of one footprint, the middle of another)."""
    pos = getattr(e, "pos", None)
    if pos is not None and hasattr(e, "height"):
        return pos
    bb = e.bbox()
    return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)


def _size(e, k):
    """How big a thing is for lining up: a text's height; a block's width (k 0, a column) or
    height (k 1, a row): footprints of a row, drives on a rail, are one row though their tops
    differ by more than a text's height (the owner, Dec 8 2026, numbering their IP addresses)."""
    h = getattr(e, "height", None)
    if h is not None:
        return h or 0.1
    bb = e.bbox()
    return ((bb[2] - bb[0]) if k == 0 else (bb[3] - bb[1])) or 0.1


def _span(e, k):
    """A block's box across (k 0, a column) or up and down (k 1, a row); None for a text
    (texts line up on their insertion points)."""
    if getattr(e, "height", None) is not None and getattr(e, "pos", None) is not None:
        return None
    bb = e.bbox()
    return (bb[0], bb[2]) if k == 0 else (bb[1], bb[3])


def ordered(texts, order="down"):
    """The texts in numbering order. down: columns left to right, each top to bottom;
    across: rows top to bottom, each left to right. Texts whose middles are within half the
    usual text height of each other across (or up and down) are one column (or row), by their
insertion points; blocks (numbering an attribute) within half the usual block's width (or
height), by the middles of their boxes, and only while their boxes overlap across (or up and
down): one block clearly above another is never in its row, however big the others are."""
    texts = list(texts)
    if not texts:
        return []
    k = 0 if order == "down" else 1             # (what makes a column, or a row)
    hs = sorted(_size(e, k) for e in texts)
    tol = hs[len(hs) // 2] * 0.5
    mids = {id(e): _middle(e) for e in texts}
    keyed = sorted(texts, key=lambda e: (mids[id(e)][k] if k == 0 else -mids[id(e)][k]))
    groups, cur, last, span = [], [], None, None
    for e in keyed:
        c = mids[id(e)][k]
        sp = _span(e, k)
        if last is not None and (abs(c - last) > tol or (
                sp is not None and span is not None and (sp[0] > span[1] or sp[1] < span[0]))):
            groups.append(cur)
            cur = []
        cur.append(e)
        last, span = c, sp
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        if order == "down":
            g.sort(key=lambda e: (-mids[id(e)][1], mids[id(e)][0]))
        else:
            g.sort(key=lambda e: (mids[id(e)][0], -mids[id(e)][1]))
        out += g
    return out


def apply_to(text, label, mode="replace"):
    if mode == "before":
        return label + text
    if mode == "after":
        return text + label
    return label
