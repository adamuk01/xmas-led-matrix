"""Hand-drawn pictures for 16-row displays.

The small sprites in sprites.py are drawn for an 8-row display.  On a taller
display they used to be enlarged, which made them big and blocky.  These are
drawn at the real size, with more detail, and are attached to the small ones
as their ``tall`` variant (see ``Sprite.tall`` and ``Art``).
"""
from __future__ import annotations

# Santa, standing, waving (two frames).  11 wide, 16 high.
SANTA = [
    [
        ".....RRW...",
        "....RRRRW..",
        "...RRRRRR..",
        "..RRRRRRR..",
        "..WWWWWWW..",
        "..WSSSSSW..",
        "..WSESESW..",
        "..WSSPSSW..",
        "..WWSSSWW..",
        ".WWWWWWWWW.",
        ".RRRWWWRRR.",
        ".RRRRRRRRR.",
        "SRRBBYBBRRS",
        ".RRRRRRRRR.",
        "..RRR.RRR..",
        ".BBBB.BBBB.",
    ],
    [
        ".....RRW...",
        "....RRRRW..",
        "...RRRRRR..",
        "..RRRRRRR..",
        "..WWWWWWW.S",
        "..WSSSSSW.R",
        "..WSESESWRR",
        "..WSSPSSWRR",
        "..WWSSSWWR.",
        ".WWWWWWWWW.",
        ".RRRWWWRRR.",
        ".RRRRRRRRR.",
        "SRRBBYBBRR.",
        ".RRRRRRRRR.",
        "..RRR.RRR..",
        ".BBBB.BBBB.",
    ],
]

# Santa in his sleigh, facing right.  26 wide, 11 high.
SLEIGH = [
    "..................RRW.......",
    ".................RRRRW......",
    "................RRRRRRR.....",
    "................WWWWWWW.....",
    "................WSSESSW.....",
    "......NN........WSSPSSW.....",
    ".....NNNN.......WWSSSWW.....",
    "....NNYNNN....RRRWWWWWRRR...",
    "...NNNGNNN..RRRRRRRRRRRRRR..",
    "DDDDDDDDDDDDDDDDDDDDDDDDDDDY",
    ".YYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "YY.......................YYY",
]

# A reindeer with a red nose, facing right, two gallop frames.  12 wide, 10 high.
REINDEER = [
    [
        "........A.A.",
        ".........AA.",
        "........NNNN",
        ".......NNNNR",
        "NNNNNNNNNN..",
        "NNNNNNNNN...",
        "NNNNNNNNN...",
        "N.N.....N.N.",
        "N.N.....N.N.",
        "B.B.....B.B.",
    ],
    [
        "........A.A.",
        ".........AA.",
        "........NNNN",
        ".......NNNNR",
        "NNNNNNNNNN..",
        "NNNNNNNNN...",
        "NNNNNNNNN...",
        ".N.N...N.N..",
        "N..N...N..N.",
        "B..B...B..B.",
    ],
]


def elf(colour):
    """An elf: two frames (arms out, arms down).  9 wide, 14 high.  Returns row lists."""
    return [
        [
            "....Y....",
            "...CCC...",
            "..CCCCC..",
            ".WWWWWWW.",
            "S.SSSSS.S",
            ".SSESESS.",
            "..SSPSS..",
            "...SSS...",
            "..WWWWW..",
            "SSCCCCCSS",
            ".CCBYBCC.",
            ".CCCCCCC.",
            "..CC.CC..",
            ".BBB.BBB.",
        ],
        [
            "....Y....",
            "...CCC...",
            "..CCCCC..",
            ".WWWWWWW.",
            "S.SSSSS.S",
            ".SSESESS.",
            "..SSPSS..",
            "...SSS...",
            "..WWWWW..",
            ".CCCCCCC.",
            "SCCBYBCCS",
            ".CCCCCCC.",
            "..CC.CC..",
            "..B...B..",
        ],
    ]


def snowman(scarf):
    """A snowman, two frames (arms down / right arm waving).  11 wide, 16 high."""
    return [
        [
            "...KKKKK...",
            "...KKKKK...",
            "...RRRRR...",
            "..KKKKKKK..",
            "...WWWWW...",
            "..WWEWEWW..",
            "..WWWOOWW..",
            "..WEWWWEW..",
            "...WEEEW...",
            ".CCCCCCCCC.",
            "AAWWCCWWWAA",
            "..WWWEWWW..",
            ".WWWWWWWWL.",
            "WWWWWWWWWWL",
            "WWWWWEWWWWL",
            ".WWWWWWWLL.",
        ],
        [
            "...KKKKK...",
            "...KKKKK...",
            "...RRRRR...",
            "..KKKKKKK..",
            "...WWWWW...",
            "..WWEWEWW..",
            "..WWWOOWW.A",
            "..WEWWWEW.A",
            "...WEEEW.A.",
            ".CCCCCCCCA.",
            "AAWWCCWWW..",
            "..WWWEWWW..",
            ".WWWWWWWWL.",
            "WWWWWWWWWWL",
            "WWWWWEWWWWL",
            ".WWWWWWWLL.",
        ],
    ]


def skater(jumper):
    """An ice skater: two frames (arms out, arms up).  9 wide, 13 high."""
    return [
        [
            "....W....",
            "...RRR...",
            "..RRRRR..",
            "..WWWWW..",
            "..SESES..",
            "...SPS...",
            "..CCCCC..",
            "SSCCCCCSS",
            "..CCCCC..",
            "..CC.CC..",
            "..BB.BB..",
            "IIIIIIIII",
            ".........",
        ],
        [
            "S...W...S",
            ".S.RRR.S.",
            "..RRRRR..",
            "..WWWWW..",
            "..SESES..",
            "...SPS...",
            "..CCCCC..",
            "..CCCCC..",
            "..CCCCC..",
            "..CC.CC..",
            "..BB.BB..",
            "IIIIIIIII",
            ".........",
        ],
    ]


# A penguin sliding on its belly, facing right.  16 wide, 8 high.
PENGUIN_SLIDE = [
    "...........KKK..",
    "......KKKKKKKKK.",
    "....KKKKKKKKWKOO",
    "..KKKWWWWWWWKKK.",
    ".KKKKWWWWWWWWKK.",
    "KKKKKKWWWWWKKK..",
    "..OO..KKKK..OO..",
    "..........OOOO..",
]

# A brick chimney with a snowy cap.  12 wide, 6 high.
CHIMNEY = [
    "WWWWWWWWWWWW",
    "LLWWWWWWWWLL",
    "DNDNDNDNDNDN",
    "NDNDNDNDNDND",
    "DNDNDNDNDNDN",
    "NDNDNDNDNDND",
]

# Santa's legs kicking out of the top of a chimney, upside down.  10 wide, 8 high.
SANTA_LEGS = [
    [
        "KKK....KKK",
        "KKK....KKK",
        "WWW....WWW",
        ".RR....RR.",
        ".RRR..RRR.",
        "..RRRRRR..",
        "..RRRRRR..",
        "..RRRRRR..",
    ],
    [
        ".KKK...KKK",
        ".KKK...KKK",
        ".WWW...WWW",
        "..RR...RR.",
        "..RRR.RRR.",
        "..RRRRRR..",
        "..RRRRRR..",
        "..RRRRRR..",
    ],
]


# A candy cane, hook to the right.  8 wide, 15 high.  ("#" is striped by candy_cane().)
CANE = [
    "..####..",
    ".######.",
    "###..###",
    "###..###",
    "###...##",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
    "###.....",
]

# A Christmas pudding on a plate, holly on top.  16 wide, 11 high (2 holly rows, 2 plate rows).
PUDDING = [
    "......GG.G......",
    ".....GGRRGG.....",
    "....WWWWWWWW....",
    "...WWPPWWPPWW...",
    "..WPPPPWWPPPPW..",
    ".PPPCPPPPPPCPPP.",
    "PPPPPPPPPPPPPPPP",
    "PPCPPPPPPPPPCPPP",
    ".PPPPPPPPPPPPPP.",
    "IIIIIIIIIIIIIIII",
    ".IIIIIIIIIIIIII.",
]
PUDDING_HOLLY = PUDDING[:2] + ["................"] * 9


# Snowflakes for 16-row displays: crisp, thin and delicate.  Each size has two
# frames (the second is the "turned" version), shown alternately so they sparkle.
FLAKES = [
    [  # large, 7x7
        ["W..W..W", ".W.W.W.", "..LWL..", "WWWWWWW", "..LWL..", ".W.W.W.", "W..W..W"],
        ["...W...", ".L.W.L.", "..LWL..", "WWWWWWW", "..LWL..", ".L.W.L.", "...W..."],
    ],
    [  # medium, 5x5
        ["W.W.W", ".LWL.", "WWWWW", ".LWL.", "W.W.W"],
        ["..W..", ".LWL.", "WWWWW", ".LWL.", "..W.."],
    ],
    [  # small, 3x3
        [".L.", "LWL", ".L."],
        ["L.L", ".W.", "L.L"],
    ],
]


# --- presents for 16-row displays -------------------------------------------
# C paper, T ribbon, H lit edge of the paper, D shaded edge, W a pattern dot.

_BOW = [".TT.TT.", "T..T..T", ".TTTTT."]


def _gift(w, h, dots=True):
    """A wrapped box ``w`` wide: a three-row bow, then a lid, then the body with a cross of ribbon."""
    pad = (w - 7) // 2
    rows = ["." * pad + r + "." * (w - 7 - pad) for r in _BOW]
    mid = w // 2
    cross = 3 + (h - 3) // 2 + 1
    for y in range(h):
        if y == 2:
            row = ["D"] * w
        else:
            row = ["H"] + ["C"] * (w - 2) + ["D"]
            if dots and y > 2 and (y % 2 == 0):
                for x in range(2 + (y // 2) % 2, w - 2, 4):
                    row[x] = "W"
        row[mid] = "T"
        if y + 3 == cross or y == h - 1 and False:
            row = ["T"] * w
        rows.append("".join(row))
    rows[-1] = "".join("D" if c in "HC" else c for c in rows[-1])
    return rows


GIFTS = {
    "box": _gift(11, 8),
    "tall": _gift(7, 11),
    "wide": _gift(15, 6),
    "small": _gift(7, 5, dots=False),
    "tin": [
        ".TTTTTTT.", "TTTTTTTTT", "HCCCCCCCD", "HCCWWWCCD", "HCWTTTWCD", "HCCWWWCCD",
        "HCCCCCCCD", "HCCCCCCCD", "TTTTTTTTT", ".DDDDDDD.",
    ],
    "bag": [
        ".TT.TT.TT", "T..T.T..T", ".TTTTTTT.", "..HCTCD..", ".HCCTCCD.", "HCCCTCCCD",
        "HCWCTCCWD", "HCCCTCCCD", "HCCWTWCCD", "HCCCTCCCD", "DDDDDDDDD",
    ],
}
GINGERBREAD = [
    "..GGGGG..",
    ".GGGGGGG.",
    ".GGWGWGG.",
    ".GGGGGGG.",
    "..GWGWG..",
    "GGGGGGGGG",
    "GGGGRGGGG",
    ".GGGWGGG.",
    "..GGRGG..",
    ".GGGGGGG.",
    ".GG...GG.",
    "GG.....GG",
]
