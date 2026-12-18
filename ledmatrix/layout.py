"""Matrix geometry and the mapping from (x, y) to LED number.

Two ways to feed WLED:

* ``logical`` (default): send pixels in plain row-major order (left to right,
  top to bottom).  WLED's own 2D matrix settings (panels, serpentine, first
  LED) do the wiring translation.
* ``physical``: this program works out the wiring order itself.  Use it if you
  leave WLED as a plain 1D strip.  ``Layout`` describes the wiring.

The default describes two 8x32 panels side by side as one 64x8 display: columns
of 8 LEDs that zig-zag, starting at the top-left, with the output lead of the
first panel plugged into the input of the second (so the zig-zag simply
carries on across the join).  For panels stacked on top of each other use
``width=32, height=16`` (and ``rotate_odd_panels`` if the lower one is upside
down, or ``bottom_first`` if the first output feeds the bottom row of panels).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

STARTS = ("tl", "tr", "bl", "br")
WIRINGS = ("columns", "rows")


@dataclass(frozen=True)
class Layout:
    width: int = 64
    height: int = 8
    panel_height: int = 8
    wiring: str = "columns"
    serpentine: bool = True
    start: str = "tl"
    rotate_odd_panels: bool = False
    bottom_first: bool = False

    def __post_init__(self):
        if self.width < 1 or self.height < 1 or self.panel_height < 1:
            raise ValueError("width, height and panel_height must be positive")
        if self.height % self.panel_height:
            raise ValueError("height must be a multiple of panel_height")
        if self.wiring not in WIRINGS:
            raise ValueError(f"wiring must be one of {WIRINGS}")
        starts = self.row_starts()
        for st in starts:
            if st not in STARTS:
                raise ValueError(f"start must be one of {STARTS} (or a comma list of them)")
        if len(starts) not in (1, self.height // self.panel_height):
            raise ValueError("a comma list for start needs one entry per panel row")

    def row_starts(self) -> list:
        """The start corner of each panel row, top to bottom ("br,bl" sets them per row)."""
        parts = [x.strip() for x in str(self.start).split(",")]
        n = self.height // self.panel_height
        return parts * n if len(parts) == 1 else parts

    @property
    def count(self) -> int:
        return self.width * self.height

    def physical_index_map(self) -> np.ndarray:
        """Return an (height, width) array: the LED number at each (y, x)."""
        w, h, ph = self.width, self.height, self.panel_height
        starts = self.row_starts()
        idx = np.zeros((h, w), dtype=np.int64)
        n = h // ph
        for p in range(n):
            row = n - 1 - p if self.bottom_first else p
            fx = starts[row] in ("tr", "br")
            fy = starts[row] in ("bl", "br")
            if self.rotate_odd_panels and p % 2 == 1:
                fx, fy = (not fx), (not fy)
            for ly in range(ph):
                for lx in range(w):
                    x = w - 1 - lx if fx else lx
                    y = ph - 1 - ly if fy else ly
                    if self.wiring == "columns":
                        r = ph - 1 - y if (self.serpentine and x % 2 == 1) else y
                        led = x * ph + r
                    else:
                        c = w - 1 - x if (self.serpentine and y % 2 == 1) else x
                        led = y * w + c
                    idx[row * ph + ly, lx] = p * w * ph + led
        return idx
