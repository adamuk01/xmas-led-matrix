"""Tiny pixel-art sprites drawn as text.

Each picture is a list of strings, one per row.  A letter is a colour (see
COLOURS), a full stop is transparent.  Example, a 3x3 red heart-ish blob::

    Sprite([".R.R.",
            "RRRRR",
            ".RRR."])

Draw one onto a frame with ``sprite.blit(frame, x, y)``; it is clipped at the
edges, so sprites can slide on and off the display.
"""
from __future__ import annotations

import numpy as np

from . import sprites_tall as _T

COLOURS = {
    "R": (1.00, 0.05, 0.05),  # red
    "D": (0.65, 0.00, 0.03),  # dark red
    "W": (0.95, 0.95, 0.95),  # white
    "S": (1.00, 0.62, 0.45),  # skin
    "B": (0.30, 0.14, 0.04),  # dark brown (belts, boots)
    "N": (0.50, 0.24, 0.06),  # brown
    "Y": (1.00, 0.75, 0.15),  # gold
    "G": (0.05, 0.85, 0.15),  # green
    "U": (0.15, 0.35, 1.00),  # blue
    "C": (0.05, 0.85, 0.15),  # clothing colour: overridden per sprite (default green)
    "K": (0.32, 0.32, 0.42),  # slate (top hats, coal; true black would just be "off")
    "O": (1.00, 0.38, 0.00),  # orange (carrot noses)
    "T": (1.00, 0.75, 0.15),  # ribbon / trim colour: overridden per present (default gold)
    "I": (0.55, 0.80, 1.00),  # ice blue
    "A": (0.85, 0.45, 0.10),  # bright twig brown (snowman arms; plain brown is too dim on LEDs)
    "P": (1.00, 0.42, 0.38),  # pink (cheeks, noses)
    "L": (0.58, 0.66, 0.88),  # shaded snow
    "Q": (0.62, 0.62, 0.70),  # grey (beard shadow, fur)
    "M": (0.85, 0.10, 0.08),  # mid red (shading)
    "E": (0.14, 0.14, 0.20),  # eyes (very dark, but not quite off)
}


class Sprite:
    def __init__(self, rows, palette=None, tall=None):
        self.tall = tall  # optional hand-drawn version for 16-row displays
        pal = dict(COLOURS)
        pal.update(palette or {})
        height = len(rows)
        width = max(len(r) for r in rows)
        self.rgb = np.zeros((height, width, 3), np.float32)
        self.mask = np.zeros((height, width), bool)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == ".":
                    continue
                if ch not in pal:
                    raise ValueError(f"unknown colour code {ch!r} in sprite")
                self.rgb[y, x] = pal[ch]
                self.mask[y, x] = True
        self._cache = {}

    @property
    def width(self) -> int:
        return self.mask.shape[1]

    @property
    def height(self) -> int:
        return self.mask.shape[0]

    def flipped(self) -> "Sprite":
        """Mirror left to right."""
        s = Sprite.__new__(Sprite)
        s.rgb = self.rgb[:, ::-1].copy()
        s.mask = self.mask[:, ::-1].copy()
        s._cache = {}
        s.tall = self.tall.flipped() if self.tall is not None else None
        return s

    def _scaled(self, k: int):
        if k == 1:
            return self.rgb, self.mask
        k_orig = k
        if k_orig not in self._cache:
            rgb, mask = self.rgb, self.mask
            while k % 2 == 0:  # doubling steps use the smoothing pixel-art scaler
                rgb, mask = _epx(rgb, mask)
                k //= 2
            if k > 1:
                rgb = np.repeat(np.repeat(rgb, k, axis=0), k, axis=1)
                mask = np.repeat(np.repeat(mask, k, axis=0), k, axis=1)
            self._cache[k_orig] = (rgb, mask)
        return self._cache[k_orig]

    def blit(self, frame: np.ndarray, x: int, y: int, scale: int = 1, brightness: float = 1.0) -> None:
        """Draw onto ``frame`` (height, width, 3) with the top-left at (x, y)."""
        rgb, mask = self._scaled(scale)
        h, w = mask.shape
        fh, fw = frame.shape[:2]
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, fw), min(y + h, fh)
        if x0 >= x1 or y0 >= y1:
            return
        sub = mask[y0 - y : y1 - y, x0 - x : x1 - x]
        frame[y0:y1, x0:x1][sub] = rgb[y0 - y : y1 - y, x0 - x : x1 - x][sub] * brightness


def _epx(rgb: np.ndarray, mask: np.ndarray):
    """Double a sprite with the EPX / Scale2x rule: corners are rounded where
    two neighbouring pixels agree, so diagonals look smooth instead of blocky."""
    h, w = mask.shape
    # one integer label per distinct colour; -1 is transparent
    key = (rgb * 255).round().astype(np.int64)
    lab = (key[..., 0] << 16) | (key[..., 1] << 8) | key[..., 2]
    lab = np.where(mask, lab, -1)
    pad = np.pad(lab, 1, mode="constant", constant_values=-1)  # outside the sprite is transparent
    P = lab
    A = pad[:-2, 1:-1]  # up
    B = pad[1:-1, 2:]  # right
    C = pad[1:-1, :-2]  # left
    D = pad[2:, 1:-1]  # down
    out = np.empty((2 * h, 2 * w), np.int64)
    out[0::2, 0::2] = np.where((C == A) & (C != D) & (A != B), A, P)
    out[0::2, 1::2] = np.where((A == B) & (A != C) & (B != D), B, P)
    out[1::2, 0::2] = np.where((D == C) & (D != B) & (C != A), C, P)
    out[1::2, 1::2] = np.where((B == D) & (B != A) & (D != C), D, P)
    omask = out >= 0
    o = np.where(omask, out, 0)
    orgb = np.stack([(o >> 16) & 255, (o >> 8) & 255, o & 255], axis=-1).astype(np.float32) / 255.0
    # keep the exact original float colours where a pixel is unchanged
    base = np.repeat(np.repeat(rgb, 2, axis=0), 2, axis=1)
    same = np.repeat(np.repeat(lab, 2, axis=0), 2, axis=1) == out
    orgb = np.where(same[..., None], base, orgb)
    return orgb * omask[..., None], omask


# --- the pictures ---------------------------------------------------------

# Santa, standing, waving (two frames).  7 wide, 8 high.
SANTA = [
    Sprite([
        "..RRR..",
        ".RRRRR.",
        ".WWWWW.",
        ".WSSSW.",
        ".WWWWW.",
        "RRRRRRR",
        "RBBYBBR",
        ".BB.BB.",
    ]),
    Sprite([
        "..RRR.S",
        ".RRRRRR",
        ".WWWWWR",
        ".WSSSWR",
        ".WWWWW.",
        "RRRRRR.",
        "RBBYBB.",
        ".BB.BB.",
    ]),
]

# Santa in his sleigh, facing right.  15 wide, 7 high.
SLEIGH = Sprite([
    "....RRR........",
    "....WSSW..NN...",
    "....WWWW.NNNN..",
    ".DDDDDDDDDDDDD.",
    "DDDDDDDDDDDDDDD",
    ".YYYYYYYYYYYYY.",
    "YY..........YYY",
])

# A reindeer with a red nose, facing right, two gallop frames.  8 wide, 6 high.
REINDEER = [
    Sprite([
        ".....N.N",
        "....NNNN",
        "NNNNNNNR",
        "NNNNNN..",
        "N.N.N.N.",
        "N.N.N.N.",
    ]),
    Sprite([
        ".....N.N",
        "....NNNN",
        "NNNNNNNR",
        "NNNNNN..",
        ".N.N.N.N",
        ".N.N.N.N",
    ]),
]


def elf(colour) -> list:
    """An elf in the given tunic colour: two frames (arms out / arms down). 5 wide, 7 high."""
    pal = {"C": colour}
    return [
        Sprite([
            "..Y..",
            ".CCC.",
            ".SSS.",
            "CCCCC",
            ".CRC.",
            ".C.C.",
            ".B.B.",
        ], pal),
        Sprite([
            "..Y..",
            ".CCC.",
            ".SSS.",
            ".CCC.",
            ".CRC.",
            "..C..",
            "..B..",
        ], pal),
    ]


# A snowman, two frames (arms down / right arm waving).  9 wide, 8 high.
# 'C' is the scarf colour.
def snowman(scarf) -> list:
    pal = {"C": scarf}
    return [
        Sprite([
            "...KKK...",
            "..KKKKK..",
            "..WKWKW..",
            "..WWOWW..",
            "..CCCCC..",
            "AWWWWWWWA",
            ".WWWKWWW.",
            ".WWWWWWW.",
        ], pal),
        Sprite([
            "...KKK...",
            "..KKKKK..",
            "..WKWKW..",
            "..WWOWW.A",
            "..CCCCCA.",
            "AWWWWWWW.",
            ".WWWKWWW.",
            ".WWWWWWW.",
        ], pal),
    ]


# Snowflakes in three sizes.  The big two have a second frame with the two
# colours swapped, so they glint as they fall.
_FLAKE_L = [
    "I..W..I",
    ".I.W.I.",
    "..IWI..",
    "WWWWWWW",
    "..IWI..",
    ".I.W.I.",
    "I..W..I",
]
_FLAKE_M = [
    "I.W.I",
    ".IWI.",
    "WWWWW",
    ".IWI.",
    "I.W.I",
]
_SWAP = {"W": COLOURS["I"], "I": COLOURS["W"]}
FLAKES = [
    [Sprite(_FLAKE_L), Sprite(_FLAKE_L, _SWAP)],  # large, 7x7
    [Sprite(_FLAKE_M), Sprite(_FLAKE_M, _SWAP)],  # medium, 5x5
    [Sprite([".W.", "WWW", ".W."])],  # small, 3x3
]


# Wrapped presents.  'C' is the paper, 'T' the ribbon.
PRESENT_SHAPES = {
    "box": [  # 6x6
        ".T..T.",
        "..TT..",
        "CCTTCC",
        "TTTTTT",
        "CCTTCC",
        "CCTTCC",
    ],
    "tall": [  # 5x7
        ".T.T.",
        "..T..",
        "CCTCC",
        "CCTCC",
        "TTTTT",
        "CCTCC",
        "CCTCC",
    ],
    "wide": [  # 8x5
        "..T..T..",
        "...TT...",
        "CCCTTCCC",
        "TTTTTTTT",
        "CCCTTCCC",
    ],
    "small": [  # 4x4
        ".TT.",
        "CTTC",
        "TTTT",
        "CTTC",
    ],
    "tin": [  # 5x5, a round tin
        ".TTT.",
        "HCCCD",
        "HCWCD",
        "HCCCD",
        ".TTT.",
    ],
    "bag": [  # 5x6, a gift bag
        ".T.T.",
        "..T..",
        "CCTCC",
        "CWTCC",
        "CCTCC",
        "CCCCC",
    ],
    "ginger": [  # 5x7, a gingerbread man
        ".GGG.",
        ".GWG.",
        "GGGGG",
        ".GRG.",
        ".GGG.",
        ".G.G.",
        "G...G",
    ],
    "cane": [".TT.", "T..T", "T...", "T...", "T..."],  # replaced by a real candy cane in present()
}

# (paper, ribbon) pairs
PRESENT_COLOURS = [
    ((1.00, 0.05, 0.05), (1.00, 0.75, 0.15)),  # red + gold
    ((0.05, 0.85, 0.15), (1.00, 0.05, 0.05)),  # green + red
    ((0.15, 0.35, 1.00), (1.00, 0.75, 0.15)),  # blue + gold
    ((1.00, 0.75, 0.15), (1.00, 0.05, 0.05)),  # gold + red
    ((0.95, 0.95, 0.95), (1.00, 0.05, 0.05)),  # white + red
    ((0.70, 0.10, 0.90), (1.00, 0.75, 0.15)),  # purple + gold
]


def present(shape: str, paper, ribbon) -> Sprite:
    """One wrapped present (or a cane, tin, bag or gingerbread man): ``shape`` is a key of PRESENT_SHAPES."""
    p = np.array(paper, np.float32)
    pal = {"C": tuple(p), "T": ribbon, "D": tuple(p * 0.55), "H": tuple(p * 0.5 + 0.5), "W": (0.95, 0.95, 0.95),
           "G": (0.85, 0.50, 0.15), "R": (1.0, 0.1, 0.1)}
    if shape == "cane":
        stripe = (1.0, 0.05, 0.05) if p.min() > 0.8 else tuple(p)
        return candy_cane(stripe)  # already carries its own tall version
    if shape == "ginger":
        pal["W"] = (1.0, 1.0, 1.0)
        return Sprite(PRESENT_SHAPES[shape], pal, tall=Sprite(_T.GINGERBREAD, pal))
    tall = _T.GIFTS.get(shape)
    return Sprite(PRESENT_SHAPES[shape], pal, tall=Sprite(tall, pal) if tall else None)


# A penguin belly-sliding to the right.  8 wide, 4 high.  Use .flipped() for left.
PENGUIN_SLIDE = Sprite([
    ".....KK.",
    "KKKKKKWO",
    "KWWWWWK.",
    "O.KK....",
])


def skater(jumper) -> list:
    """An ice skater in a red hat and the given jumper colour.

    Two frames: arms out, then arms up (a little pirouette).  5 wide, 7 high.
    """
    pal = {"C": jumper}
    return [
        Sprite([
            "..W..",
            ".RRR.",
            ".SSS.",
            "SCCCS",
            ".CCC.",
            ".C.C.",
            "II.II",
        ], pal),
        Sprite([
            "S.W.S",
            "SRRRS",
            ".SSS.",
            ".CCC.",
            ".CCC.",
            ".C.C.",
            "II.II",
        ], pal),
    ]


# A brick chimney with a snowy cap.  8 wide, 3 high.
CHIMNEY = Sprite([
    "WWWWWWWW",
    "DNDNDNDN",
    "NDNDNDND",
])

# Santa's legs kicking out of the top of a chimney, upside down: two frames.
# Boots (K) at the top, white fur cuffs, thick red trousers below.  8 wide, 4 high.
SANTA_LEGS = [
    Sprite([
        "KK...KK.",
        "WW...WW.",
        ".RR..RR.",
        "..RRRR..",
    ]),
    Sprite([
        ".KK...KK",
        ".WW...WW",
        ".RR..RR.",
        "..RRRR..",
    ]),
]


# A big round bauble with a gold cap, a highlight and some shading.  6 wide, 7 high.
# Patterns: "plain", "band" (a stripe round the middle) or "dots".
_BAUBLE = [
    "..TT..",
    ".CHCC.",
    "CHCCCC",
    "CCCCCS",
    "CCCCCS",
    "CCCCSS",
    ".CSSS.",
]


def bauble(colour, pattern="plain", accent=(0.95, 0.95, 0.95)) -> Sprite:
    rows = list(_BAUBLE)
    if pattern == "band":
        rows[3] = "PPPPPP"
    elif pattern == "dots":
        rows[2] = "CHCPCC"
        rows[4] = "CPCCPS"
    elif pattern != "plain":
        raise ValueError(f"unknown bauble pattern {pattern!r}")
    c = np.array(colour, np.float32)
    pal = {
        "C": tuple(c),
        "H": tuple(c * 0.4 + 0.6),  # highlight: mixed towards white
        "S": tuple(c * 0.5),  # shade
        "P": tuple(accent),
    }
    return Sprite(rows, pal)


# A Christmas pudding on a plate: a dark fruity dome (currants in it), white
# brandy butter melting down the top and a sprig of holly.  12 wide, 6 high.
# The flames are drawn by the effect, not the sprite.
PUDDING = Sprite([
    ".....GRG....",
    "...WWWWWW...",
    "..WPWWWPWW..",
    ".PPCPPPPCPP.",
    "..PCPPPCPP..",
    "IIIIIIIIIIII",
], {
    "P": (0.48, 0.20, 0.05),  # pudding brown: as bright as brown goes on LEDs
    "C": (0.85, 0.05, 0.10),  # glacé cherries and currants peeping out
    "I": (0.70, 0.78, 0.95),  # china plate
})


# A candy cane: the shaft on the left, the hook curling over to the right.  6 wide, 7 high.
_CANE = [
    ".####.",
    "##..##",
    "##..##",
    "##....",
    "##....",
    "##....",
    "##....",
]


def candy_cane(stripe=(1.00, 0.05, 0.05), white=(0.95, 0.95, 0.95)) -> Sprite:
    """A striped candy cane, hook to the right.  Use .flipped() for a left hook."""
    rows = []
    for y, row in enumerate(_CANE):
        rows.append("".join(
            "." if ch == "." else ("S" if (x + y) // 2 % 2 == 0 else "W")
            for x, ch in enumerate(row)
        ))
    tall = []
    for y, row in enumerate(_T.CANE):
        tall.append("".join(
            "." if ch == "." else ("S" if (x + y) // 3 % 2 == 0 else "W")
            for x, ch in enumerate(row)
        ))
    return Sprite(rows, {"S": stripe, "W": white}, tall=Sprite(tall, {"S": stripe, "W": white}))

CANE_HEIGHT = len(_CANE)
CANE_WIDTH = len(_CANE[0])

# Just the holly sprig off the top of the pudding, to draw again in front of the flames.
PUDDING_HOLLY = Sprite([
    ".....GRG....",
])
PUDDING.tall = Sprite(_T.PUDDING, {
    "P": (0.48, 0.20, 0.05), "C": (0.85, 0.05, 0.10), "I": (0.70, 0.78, 0.95),
})
PUDDING_HOLLY.tall = Sprite(_T.PUDDING_HOLLY)


# Santa running to the right, two frames: bobble flying out behind his hat,
# arms pumping, legs mid-stride then together.  7 wide, 8 high.
# Use .flipped() for running left.
SANTA_RUN = [
    Sprite([
        "W.RRR..",
        ".RRRRR.",
        "..WSSS.",
        "..WWWW.",
        ".RRRRRS",
        "SRBYBR.",
        ".RR.RR.",
        "KK...KK",
    ]),
    Sprite([
        "..RRR..",
        "WRRRRR.",
        "..WSSS.",
        "..WWWW.",
        "SRRRRR.",
        ".RBYBRS",
        "..RRR..",
        "..KKK..",
    ]),
]

# Where Rudolph's nose is on a REINDEER sprite facing right: (row, column).
REINDEER_NOSE = (2, 7)


class Art:
    """A sprite at a given picture scale ``k``: uses the hand-drawn tall version
    from scale 2 up (and enlarges it further for k = 4, 6, ...)."""

    def __init__(self, sprite: Sprite, k: int):
        if k >= 2 and sprite.tall is not None:
            self.sprite, self.k = sprite.tall, max(1, k // 2)
        else:
            self.sprite, self.k = sprite, k

    @property
    def width(self) -> int:
        return self.sprite.width * self.k

    @property
    def height(self) -> int:
        return self.sprite.height * self.k

    def blit(self, frame, x, y, brightness=1.0):
        self.sprite.blit(frame, x, y, self.k, brightness)


# A Christmas cracker, 32 wide and 6 high: frilly ends, pinched necks tied with
# ribbon (T) and a body with two bands and a diamond.  C = paper, H = its
# highlight, D = its shadow.  Split down the middle into two halves when pulled.
_CRACKER_END = ["H.HH..", "HHHHT.", ".CCCTT", ".CCCTT", "DDDDT.", "D.DD.."]
_CRACKER_BODY = [
    "HTHHHHHHHHHHHHHHHHTH",
    "CTCCCCCCCTTCCCCCCCTC",
    "CTCCCCCCTCCTCCCCCCTC",
    "CTCCCCCCTCCTCCCCCCTC",
    "CTCCCCCCCTTCCCCCCCTC",
    "DTDDDDDDDDDDDDDDDDTD",
]
CRACKER = [e + b + e[::-1] for e, b in zip(_CRACKER_END, _CRACKER_BODY)]


def cracker(paper, accent) -> tuple:
    """The two halves of a cracker in the given paper and ribbon colours: (left, right)."""
    p = np.array(paper, np.float32)
    pal = {"C": tuple(p), "H": tuple(p * 0.5 + 0.5), "D": tuple(p * 0.55), "T": accent}
    half = len(CRACKER[0]) // 2
    return Sprite([r[:half] for r in CRACKER], pal), Sprite([r[half:] for r in CRACKER], pal)


def paper_hat(colour) -> Sprite:
    """A tissue-paper crown from a cracker, 7 wide and 4 high."""
    p = np.array(colour, np.float32)
    pal = {"C": tuple(p), "H": tuple(p * 0.5 + 0.5), "D": tuple(p * 0.6)}
    tall = Sprite([  # 13 x 7 for 16-row displays, with crinkles in the tissue
        "C.....C.....C",
        "CC...CCC...CC",
        "CCC.CCCCC.CCC",
        "CCCCCCCCCCCCC",
        "CHCCHCCHCCHCC",
        "CCCCCCCCCCCCC",
        "DDDDDDDDDDDDD",
    ], pal)
    return Sprite([
        "C..C..C",
        "CC.C.CC",
        "CCCCCCC",
        "DDDDDDD",
    ], pal, tall=tall)


# --- New Year ----------------------------------------------------------------

# A bottle of fizz lying on its side, neck to the right, with a gold foil neck
# and a label.  The cork is a separate sprite so it can fly off.
_BOTTLE_PAL = {
    "V": (0.02, 0.42, 0.12),  # bottle green
    "H": (0.30, 0.78, 0.42),  # the shine along the top of the glass
}
BOTTLE = Sprite([
    "VVVVVVVVVV.......",
    "HHHHHHHHHHVV.....",
    "VVWWWWVVVVVVVYYYY",
    "VVWYYWVVVVVVVYYYY",
    "VVVVVVVVVVVV.....",
    "VVVVVVVVVV.......",
], _BOTTLE_PAL, tall=Sprite([  # 34 x 12 for 16-row displays
    "VVVVVVVVVVVVVVVVVVV...............",
    "HHHHHHHHHHHHHHHHHHHVV.............",
    "VVVVVVVVVVVVVVVVVVVVVV............",
    "VVVWWWWWWWVVVVVVVVVVVVVV..........",
    "VVVWYYYYYWVVVVVVVVVVVVVVVVVYYYYYYY",
    "VVVWYDDDYWVVVVVVVVVVVVVVVVVYYYYYYY",
    "VVVWYDDDYWVVVVVVVVVVVVVVVVVYYYYYYY",
    "VVVWYYYYYWVVVVVVVVVVVVVVVVVYYYYYYY",
    "VVVWWWWWWWVVVVVVVVVVVVVV..........",
    "VVVVVVVVVVVVVVVVVVVVVV............",
    "VVVVVVVVVVVVVVVVVVVVV.............",
    "VVVVVVVVVVVVVVVVVVV...............",
], _BOTTLE_PAL))
BOTTLE_NECK_ROW = 2  # (at scale 1) the top row of the neck, where the cork sits
CORK = Sprite([
    "NN",
    "NN",
], tall=Sprite([
    "NNNN",
    "ANNA",
    "NNNN",
    "ANNA",
]))


# --- attach the hand-drawn tall versions ------------------------------------


def _with_tall(factory, tall_rows):
    """Wrap a colour-taking sprite factory so its frames carry the tall drawings."""

    def make(colour):
        frames = factory(colour)
        for frame, rows in zip(frames, tall_rows(colour)):
            frame.tall = Sprite(rows, {"C": colour})
        return frames

    make.__doc__ = factory.__doc__
    return make


elf = _with_tall(elf, _T.elf)
snowman = _with_tall(snowman, _T.snowman)
skater = _with_tall(skater, _T.skater)

for _small, _rows in zip(SANTA, _T.SANTA):
    _small.tall = Sprite(_rows)
SLEIGH.tall = Sprite(_T.SLEIGH)
for _small, _rows in zip(REINDEER, _T.REINDEER):
    _small.tall = Sprite(_rows)
PENGUIN_SLIDE.tall = Sprite(_T.PENGUIN_SLIDE)
CHIMNEY.tall = Sprite(_T.CHIMNEY)
for _small, _rows in zip(SANTA_LEGS, _T.SANTA_LEGS):
    _small.tall = Sprite(_rows)

for _kind, _tall in zip(FLAKES, _T.FLAKES):
    for _i, _small in enumerate(_kind):
        _small.tall = Sprite(_tall[_i % len(_tall)])
