"""A tiny 5x7 bitmap font for scrolling text.

Each glyph is five column bytes; bit 0 is the top row.  It covers ASCII
0x20-0x5A (space, digits, punctuation, capitals).  Lowercase is drawn as
capitals and anything else falls back to '?'.
"""
from __future__ import annotations

import numpy as np

from . import font_tall

GLYPH_W = 5
GLYPH_H = 7

_CHARS = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ"

_DATA = [
    (0x00, 0x00, 0x00, 0x00, 0x00),  # space
    (0x00, 0x00, 0x5F, 0x00, 0x00),  # !
    (0x00, 0x07, 0x00, 0x07, 0x00),  # "
    (0x14, 0x7F, 0x14, 0x7F, 0x14),  # #
    (0x24, 0x2A, 0x7F, 0x2A, 0x12),  # $
    (0x23, 0x13, 0x08, 0x64, 0x62),  # %
    (0x36, 0x49, 0x55, 0x22, 0x50),  # &
    (0x00, 0x05, 0x03, 0x00, 0x00),  # '
    (0x00, 0x1C, 0x22, 0x41, 0x00),  # (
    (0x00, 0x41, 0x22, 0x1C, 0x00),  # )
    (0x14, 0x08, 0x3E, 0x08, 0x14),  # *
    (0x08, 0x08, 0x3E, 0x08, 0x08),  # +
    (0x00, 0x50, 0x30, 0x00, 0x00),  # ,
    (0x08, 0x08, 0x08, 0x08, 0x08),  # -
    (0x00, 0x60, 0x60, 0x00, 0x00),  # .
    (0x20, 0x10, 0x08, 0x04, 0x02),  # /
    (0x3E, 0x51, 0x49, 0x45, 0x3E),  # 0
    (0x00, 0x42, 0x7F, 0x40, 0x00),  # 1
    (0x42, 0x61, 0x51, 0x49, 0x46),  # 2
    (0x21, 0x41, 0x45, 0x4B, 0x31),  # 3
    (0x18, 0x14, 0x12, 0x7F, 0x10),  # 4
    (0x27, 0x45, 0x45, 0x45, 0x39),  # 5
    (0x3C, 0x4A, 0x49, 0x49, 0x30),  # 6
    (0x01, 0x71, 0x09, 0x05, 0x03),  # 7
    (0x36, 0x49, 0x49, 0x49, 0x36),  # 8
    (0x06, 0x49, 0x49, 0x29, 0x1E),  # 9
    (0x00, 0x36, 0x36, 0x00, 0x00),  # :
    (0x00, 0x56, 0x36, 0x00, 0x00),  # ;
    (0x08, 0x14, 0x22, 0x41, 0x00),  # <
    (0x14, 0x14, 0x14, 0x14, 0x14),  # =
    (0x00, 0x41, 0x22, 0x14, 0x08),  # >
    (0x02, 0x01, 0x51, 0x09, 0x06),  # ?
    (0x32, 0x49, 0x79, 0x41, 0x3E),  # @
    (0x7E, 0x11, 0x11, 0x11, 0x7E),  # A
    (0x7F, 0x49, 0x49, 0x49, 0x36),  # B
    (0x3E, 0x41, 0x41, 0x41, 0x22),  # C
    (0x7F, 0x41, 0x41, 0x22, 0x1C),  # D
    (0x7F, 0x49, 0x49, 0x49, 0x41),  # E
    (0x7F, 0x09, 0x09, 0x09, 0x01),  # F
    (0x3E, 0x41, 0x49, 0x49, 0x7A),  # G
    (0x7F, 0x08, 0x08, 0x08, 0x7F),  # H
    (0x00, 0x41, 0x7F, 0x41, 0x00),  # I
    (0x20, 0x40, 0x41, 0x3F, 0x01),  # J
    (0x7F, 0x08, 0x14, 0x22, 0x41),  # K
    (0x7F, 0x40, 0x40, 0x40, 0x40),  # L
    (0x7F, 0x02, 0x0C, 0x02, 0x7F),  # M
    (0x7F, 0x04, 0x08, 0x10, 0x7F),  # N
    (0x3E, 0x41, 0x41, 0x41, 0x3E),  # O
    (0x7F, 0x09, 0x09, 0x09, 0x06),  # P
    (0x3E, 0x41, 0x51, 0x21, 0x5E),  # Q
    (0x7F, 0x09, 0x19, 0x29, 0x46),  # R
    (0x46, 0x49, 0x49, 0x49, 0x31),  # S
    (0x01, 0x01, 0x7F, 0x01, 0x01),  # T
    (0x3F, 0x40, 0x40, 0x40, 0x3F),  # U
    (0x1F, 0x20, 0x40, 0x20, 0x1F),  # V
    (0x3F, 0x40, 0x38, 0x40, 0x3F),  # W
    (0x63, 0x14, 0x08, 0x14, 0x63),  # X
    (0x07, 0x08, 0x70, 0x08, 0x07),  # Y
    (0x61, 0x51, 0x49, 0x45, 0x43),  # Z
]

assert len(_CHARS) == len(_DATA), "font table out of step with character list"

_GLYPHS = dict(zip(_CHARS, _DATA))


def render_text(text: str, scale: int = 1, spacing: int = 1, vscale: int | None = None):
    """Render *text* to a boolean bitmap.

    Returns ``(bitmap, char_index)``: ``bitmap`` has shape (7*scale, columns)
    and ``char_index[c]`` says which character column ``c`` belongs to, so
    callers can colour the text per letter.  ``vscale`` stretches the glyphs
    vertically only (default: same as ``scale``), which keeps tall text narrow.
    """
    vs = scale if vscale is None else vscale
    cols = []
    owner = []
    for i, ch in enumerate(text):
        glyph = _GLYPHS.get(ch.upper(), _GLYPHS["?"])
        for byte in glyph:
            cols.append([(byte >> r) & 1 for r in range(GLYPH_H)])
            owner.append(i)
        for _ in range(spacing):
            cols.append([0] * GLYPH_H)
            owner.append(i)
    if not cols:
        return np.zeros((GLYPH_H * vs, 0), dtype=bool), np.zeros(0, dtype=int)
    bitmap = np.array(cols, dtype=bool).T
    owner_arr = np.array(owner, dtype=int)
    if vs > 1:
        bitmap = np.repeat(bitmap, vs, axis=0)
    if scale > 1:
        bitmap = np.repeat(bitmap, scale, axis=1)
        owner_arr = np.repeat(owner_arr, scale)
    return bitmap, owner_arr


# A very small 5-row font, just the letters the naughty-or-nice meter needs
# for its dial labels.  Glyphs are rows of "X" (lit) and "." (dark).
_MINI = {
    "N": ["X..X", "XX.X", "X.XX", "X..X", "X..X"],
    "A": [".X.", "X.X", "XXX", "X.X", "X.X"],
    "U": ["X.X", "X.X", "X.X", "X.X", "XXX"],
    "G": [".XX", "X..", "X.X", "X.X", ".XX"],
    "H": ["X.X", "X.X", "XXX", "X.X", "X.X"],
    "T": ["XXX", ".X.", ".X.", ".X.", ".X."],
    "Y": ["X.X", "X.X", ".X.", ".X.", ".X."],
    "I": ["XXX", ".X.", ".X.", ".X.", "XXX"],
    "C": [".XX", "X..", "X..", "X..", ".XX"],
    "E": ["XXX", "X..", "XX.", "X..", "XXX"],
    " ": ["..", "..", "..", "..", ".."],
}
MINI_H = 5


def render_mini(text: str, scale: int = 1) -> np.ndarray:
    """Render *text* in the 5-row mini font: a boolean bitmap with no trailing spacing."""
    cols = []
    for i, ch in enumerate(text.upper()):
        rows = _MINI[ch]
        if i:
            cols.append([False] * MINI_H)
        for c in range(len(rows[0])):
            cols.append([rows[r][c] == "X" for r in range(MINI_H)])
    bitmap = np.array(cols, dtype=bool).T if cols else np.zeros((MINI_H, 0), bool)
    if scale > 1:
        bitmap = np.repeat(np.repeat(bitmap, scale, axis=0), scale, axis=1)
    return bitmap


def render_tall(text: str, spacing: int = 1):
    """Render mixed-case text with the proportional 16-row font.

    Returns ``(bitmap, char_index)`` like ``render_text``; the bitmap is
    ``font_tall.HEIGHT`` rows tall.  Unknown characters become '?'.
    """
    h = font_tall.HEIGHT
    cols = []
    owner = []
    for i, ch in enumerate(text):
        glyph = font_tall.GLYPHS.get(ch)
        if ch == " ":
            glyph = (0,) * font_tall.SPACE_WIDTH
        elif glyph is None:
            glyph = font_tall.GLYPHS["?"]
        for v in glyph:
            cols.append([(v >> r) & 1 for r in range(h)])
            owner.append(i)
        for _ in range(spacing):
            cols.append([0] * h)
            owner.append(i)
    if not cols:
        return np.zeros((h, 0), dtype=bool), np.zeros(0, dtype=int)
    return np.array(cols, dtype=bool).T, np.array(owner, dtype=int)


_SMALL_WORDS = {"a", "an", "and", "of", "the", "to", "in", "on", "at"}


def nice_case(text: str, sentence: bool = False) -> str:
    """Turn SHOUTED text into mixed case (text that already has lowercase is left alone)."""
    if not text.isupper():
        return text
    if sentence:
        return text.capitalize()
    words = text.lower().split(" ")
    return " ".join(w if (i and w in _SMALL_WORDS) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def render_phrase(text: str, k: int):
    """Short speech or label text for a scene drawn at picture scale ``k``.

    On 8-row displays this is the 5x7 capitals font; from scale 2 up it is
    the 16-row mixed-case font (sentence case: "Ho ho ho!").
    """
    if k <= 1:
        return render_text(text, scale=1)
    return render_tall(nice_case(text, sentence=True))


def render_line(text: str, height: int, scale: int = 1):
    """A line of scrolling text for a display ``height`` rows tall."""
    if height >= 16:
        return render_tall(nice_case(text))
    return render_text(text, scale=scale)
