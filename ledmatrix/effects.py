"""Christmas (and New Year) effects.

Every effect renders a float32 frame of shape (height, width, 3) with values
0..1.  Colours are "display-referred" (what you'd see on a screen); the DDP
output applies gamma for the real LEDs.
"""
from __future__ import annotations

import datetime as _dt

import numpy as np

from .font import render_line, render_mini, render_phrase, render_tall, render_text
from .sprites import (
    Art, Sprite,
    BOTTLE, BOTTLE_NECK_ROW, CORK,
    CANE_HEIGHT, CANE_WIDTH, CHIMNEY, FLAKES, PENGUIN_SLIDE, PRESENT_COLOURS, PRESENT_SHAPES, PUDDING,
    PUDDING_HOLLY, REINDEER, REINDEER_NOSE, SANTA, SANTA_LEGS, SANTA_RUN, SLEIGH, bauble, candy_cane, cracker, elf, paper_hat,
    present, skater, snowman,
)

RED = np.array([1.0, 0.08, 0.05], np.float32)
GREEN = np.array([0.05, 0.9, 0.15], np.float32)
GOLD = np.array([1.0, 0.72, 0.15], np.float32)
WHITE = np.array([1.0, 1.0, 1.0], np.float32)
BLUE = np.array([0.15, 0.35, 1.0], np.float32)
SNOW = np.array([0.92, 0.96, 1.0], np.float32)

PALETTE = np.array([GOLD, RED, GREEN, WHITE, BLUE], np.float32)
TEXT_COLOURS = np.array([RED, GREEN, GOLD, WHITE], np.float32)


def hsv_to_rgb(h, s, v):
    """Vectorised HSV->RGB; ``h`` may be an array, ``s`` and ``v`` scalars."""
    h = np.asarray(h, dtype=np.float32) % 1.0 * 6.0
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    r = np.choose(i, [v + 0 * f, q, p + 0 * f, p + 0 * f, t, v + 0 * f])
    g = np.choose(i, [t, v + 0 * f, v + 0 * f, q, p + 0 * f, p + 0 * f])
    b = np.choose(i, [p + 0 * f, p + 0 * f, t, v + 0 * f, v + 0 * f, q])
    return np.stack([r, g, b], axis=-1).astype(np.float32)


class Effect:
    name = "effect"
    label = "Effect"

    def __init__(self, width: int, height: int, rng=None):
        self.w = width
        self.h = height
        self.rng = rng if rng is not None else np.random.default_rng()

    def reset(self) -> None:
        """Called when the effect is selected."""

    def blank(self) -> np.ndarray:
        return np.zeros((self.h, self.w, 3), np.float32)

    def render(self, t: float, dt: float) -> np.ndarray:
        raise NotImplementedError


class Snow(Effect):
    name = "snow"
    label = "Snowfall"

    def __init__(self, width, height, rng=None, density=0.055, backdrop=True):
        super().__init__(width, height, rng)
        n = max(6, int(width * height * density))
        self.backdrop = backdrop
        self.x = self.rng.uniform(0, width, n)
        self.y = self.rng.uniform(0, height, n)
        self.vy = self.rng.uniform(1.5, 5.0, n)
        self.drift = self.rng.uniform(-0.8, 0.8, n)
        self.lum = self.rng.uniform(0.45, 1.0, n)
        self.phase = self.rng.uniform(0, 6.283, n)

    def render(self, t, dt):
        f = self.blank()
        if self.backdrop:
            grad = np.linspace(0.0, 1.0, self.h, dtype=np.float32)[:, None]
            f[:, :, 2] = 0.03 + 0.05 * grad
            f[:, :, 1] = 0.005 + 0.015 * grad
        self.y += self.vy * dt
        self.x += (self.drift + 0.7 * np.sin(t * 1.7 + self.phase)) * dt
        fell = self.y >= self.h
        k = int(fell.sum())
        if k:
            self.y[fell] %= self.h
            self.x[fell] = self.rng.uniform(0, self.w, k)
            self.vy[fell] = self.rng.uniform(1.5, 5.0, k)
        self.x %= self.w
        self.y %= self.h
        y0 = np.floor(self.y).astype(int)
        fy = self.y - y0
        xi = np.floor(self.x).astype(int) % self.w
        for i in range(len(xi)):
            a = float(self.lum[i])
            f[y0[i], xi[i]] += SNOW * a * (1 - fy[i])
            if y0[i] + 1 < self.h:
                f[y0[i] + 1, xi[i]] += SNOW * a * fy[i]
        return np.clip(f, 0, 1)


class Twinkle(Effect):
    name = "twinkle"
    label = "Twinkle"

    def __init__(self, width, height, rng=None, density=0.14, mean_dur=1.4):
        super().__init__(width, height, rng)
        n = width * height
        self.density = density
        self.mean_dur = mean_dur
        self.age = np.zeros(n, np.float32)
        self.dur = np.ones(n, np.float32)
        self.active = np.zeros(n, bool)
        self.col = np.zeros((n, 3), np.float32)

    def render(self, t, dt):
        n = self.w * self.h
        k = self.rng.poisson(self.density * n / self.mean_dur * dt)
        if k:
            pos = np.unique(self.rng.integers(0, n, k))
            pos = pos[~self.active[pos]]
            self.active[pos] = True
            self.age[pos] = 0.0
            self.dur[pos] = self.rng.uniform(0.6, 2.2, len(pos))
            self.col[pos] = PALETTE[self.rng.integers(0, len(PALETTE), len(pos))]
        act = self.active
        self.age[act] += dt / self.dur[act]
        self.active[act & (self.age >= 1.0)] = False
        level = np.where(
            self.active, np.sin(np.pi * np.clip(self.age, 0, 1)) ** 2, 0.0
        ).astype(np.float32)
        return (self.col * level[:, None]).reshape(self.h, self.w, 3)


class Tree(Effect):
    """Fir trees that get their lights one by one, bottom to top; then the star
    comes on with a burst, the whole lot flashes, goes dark, and starts again."""

    name = "tree"
    label = "Christmas tree"
    BUILD, HOLD, FLASH, DARK = 7.0, 2.2, 3.0, 0.8
    LIGHTS = np.array([(1.0, 0.08, 0.08), (1.0, 0.75, 0.1), (0.2, 0.5, 1.0), (0.1, 1.0, 0.3), (1.0, 0.3, 0.8), (1.0, 0.55, 0.0)], np.float32)

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        w, h = width, height
        xs = np.arange(w)
        n_trees = max(1, int(round(w / (1.45 * h))))
        centres = [(i + 0.5) * w / n_trees - 0.5 for i in range(n_trees)]
        self.green = np.zeros((h, w), bool)
        self.trunk = np.zeros((h, w), bool)
        self.stars = []
        self.lights = []  # per tree: list of (y, x, colour index)
        spread = 0.40 * 16.0 / max(h, 1) * h / 16.0  # keeps the tiers about the same shape at any height
        for ti, cx in enumerate(centres):
            top = 2 if h >= 12 else 1
            rows = max(2, h - 2 - top)
            for y in range(top, h - 2):
                u = y - top
                half = 0.5 + (0.36 * 16.0 / h * 0 + 0.40) * u * (h / 16.0 if h < 16 else 1.0) + 0.8 * ((u % 4) / 3.0)
                half = min(half, 0.47 * w / n_trees - 1)
                self.green[y] |= np.abs(xs - cx) <= half
            self.trunk[h - 2 :, :] |= (np.abs(xs - cx) <= 0.5)[None, :]
            self.stars.append((top - 1, int(round(cx))))
            gy, gx = np.nonzero(self.green & (np.abs(xs[None, :] - cx) <= 0.47 * w / n_trees))
            keep = (gy >= top + 1) & (gy <= h - 3)
            gy, gx = gy[keep], gx[keep]
            m = max(8, int(len(gy) * 0.17))
            chosen = []
            for i in self.rng.permutation(len(gy)):
                if all(abs(gy[i] - cy) + abs(gx[i] - cxx) >= 3 for cy, cxx, _ in chosen):
                    chosen.append((int(gy[i]), int(gx[i]), 0))
                if len(chosen) >= m:
                    break
            chosen.sort(key=lambda a: (-a[0], a[1]))
            self.lights.append([(y, x, (i + ti) % len(self.LIGHTS)) for i, (y, x, _) in enumerate(chosen)])
        yy, xx = np.mgrid[0:h, 0:w]
        self.shade = (0.78 + 0.22 * ((xx + yy) % 2)).astype(np.float32)
        self.snow = Snow(width, height, rng=self.rng, density=0.04, backdrop=False)
        self.sparks = _Particles()
        self.c = 0.0
        self._burst = False

    def reset(self) -> None:
        self.c = 0.0
        self._burst = False
        self.sparks.clear()

    def render(self, t, dt):
        self.c += dt
        total = self.BUILD + self.HOLD + self.FLASH + self.DARK
        if self.c >= total:
            self.c -= total
            self._burst = False
        c = self.c
        f = self.snow.render(t, dt) * 0.55
        f[self.green] = np.array([0.02, 0.42, 0.07], np.float32) * self.shade[self.green][:, None]
        f[self.trunk] = np.array([0.38, 0.16, 0.03], np.float32)
        flash_t = c - (self.BUILD + self.HOLD)
        in_flash = 0 <= flash_t < self.FLASH
        dark_t = c - (self.BUILD + self.HOLD + self.FLASH)
        fade = 1.0 if dark_t < 0 else max(0.0, 1.0 - dark_t / self.DARK)
        star_on = c >= self.BUILD * 0.97 and dark_t < 0.0
        if star_on and not self._burst:
            self._burst = True
            for sy, sx in self.stars:
                ang = self.rng.uniform(0, 6.283, 12)
                self.sparks.add(np.full(12, sx, np.float32), np.full(12, sy, np.float32),
                                np.cos(ang) * 9, np.sin(ang) * 6, np.array([1.0, 0.9, 0.4], np.float32))
        for lights in self.lights:
            n = len(lights)
            for i, (y, x, ci) in enumerate(lights):
                on_at = (i / max(1, n)) * self.BUILD * 0.95
                age = c - on_at
                if age < 0 and not in_flash and dark_t < 0:
                    continue
                if in_flash:
                    beat = int(flash_t * 5 + i * 0.0) % 2
                    colour = self.LIGHTS[ci] if beat else np.array([1.0, 1.0, 1.0], np.float32)
                    a = 1.0
                elif dark_t >= 0:
                    colour, a = self.LIGHTS[ci], fade * 0.8
                else:
                    pop = max(0.0, 1.0 - age / 0.35)  # a white pop as it switches on
                    colour = self.LIGHTS[ci] * (1 - pop) + np.array([1.0, 1.0, 1.0], np.float32) * pop
                    a = 0.65 + 0.35 * (0.5 + 0.5 * np.sin(t * 3.0 + i * 1.7 + ci)) if age > 0.35 else 1.0
                f[y, x] = np.clip(colour * a, 0, 1)
        for sy, sx in self.stars:
            if 0 <= sy < self.h and star_on:
                tw = 0.75 + 0.25 * np.sin(t * 4.0)
                if in_flash and int(flash_t * 5) % 2 == 0:
                    tw = 1.0
                f[sy, sx] = np.clip(np.array([1.0, 0.85, 0.2], np.float32) * tw + (0.5 if in_flash else 0.0), 0, 1) * fade
                if self.h >= 12:
                    for dx, dy in ((-1, 0), (1, 0), (0, 1)):
                        if 0 <= sx + dx < self.w and 0 <= sy + dy < self.h:
                            f[sy + dy, sx + dx] = np.maximum(f[sy + dy, sx + dx], np.array([1.0, 0.8, 0.15], np.float32) * 0.6 * tw * fade)
        if in_flash and self.rng.random() < 20 * dt:  # glitter over the trees
            ys, xs = np.nonzero(self.green)
            j = self.rng.integers(0, len(ys))
            self.sparks.add(xs[j], ys[j], 0.0, 0.0, np.array([1, 1, 1], np.float32))
        self.sparks.step_and_draw(f, dt, fade=0.5)
        return np.clip(f, 0, 1)


class Rainbow(Effect):
    name = "rainbow"
    label = "Rainbow"

    def render(self, t, dt):
        yy, xx = np.mgrid[0 : self.h, 0 : self.w]
        hue = xx / self.w + yy / (self.h * 3.0) + t * 0.1
        return hsv_to_rgb(hue, 1.0, 1.0)


class Scroller(Effect):
    name = "text"
    label = "Scrolling text"

    def __init__(self, width, height, rng=None, text="MERRY CHRISTMAS", speed=18.0, scale=None):
        super().__init__(width, height, rng)
        self.speed = speed
        self.scale = scale if scale is not None else (2 if height >= 14 else 1)
        self.snow = Snow(width, height, rng=self.rng, density=0.03, backdrop=False)
        self.text = ""
        self.set_text(text)

    def set_text(self, text: str) -> None:
        self.text = text
        self.bitmap, self.owner = render_line(text + "   ", self.h, self.scale)
        self.offset = float(self.w)

    def reset(self) -> None:
        self.offset = float(self.w)

    def render(self, t, dt):
        self.offset -= self.speed * dt
        bw = self.bitmap.shape[1]
        if self.offset < -bw:
            self.offset = float(self.w)
        f = self.snow.render(t, dt) * 0.3
        bh = self.bitmap.shape[0]
        y0 = max(0, (self.h - bh) // 2)
        ox = int(round(self.offset))
        for x in range(self.w):
            c = x - ox
            if 0 <= c < bw:
                col = self.bitmap[:, c]
                if col.any():
                    colour = TEXT_COLOURS[self.owner[c] % len(TEXT_COLOURS)]
                    rows = np.nonzero(col)[0] + y0
                    rows = rows[rows < self.h]
                    f[rows, x] = colour
        return np.clip(f, 0, 1)


GREETINGS = [
    "MERRY CHRISTMAS",
    "JOYEUX NOEL",
    "FELIZ NAVIDAD",
    "FROHE WEIHNACHTEN",
    "NOLLAIG SHONA",
    "BUON NATALE",
    "NADOLIG LLAWEN",
    "GOD JUL",
    "ZALIG KERSTFEEST",
    "FELIZ NATAL",
    "HYVAA JOULUA",
    "WESOLYCH SWIAT",
    "NOLLAIG CHRIDHEIL",
    "MELE KALIKIMAKA",
    "MERI KURISUMASU",
]
# (the 5x7 font has no accents, so Noel, Hyvaa and Wesolych Swiat lose theirs there;
# the 16-row font uses the proper spellings below)
GREETINGS_TALL = {
    "JOYEUX NOEL": "Joyeux Noël",
    "HYVAA JOULUA": "Hyvää joulua",
    "WESOLYCH SWIAT": "Wesołych Świąt",
    "NOLLAIG CHRIDHEIL": "Nollaig Chridheil",
}


class Greetings(Scroller):
    """Merry Christmas in many languages, one after another with no dead air."""

    name = "greetings"
    label = "Merry Christmas in many languages"
    COLOURS = [RED, GREEN, GOLD, WHITE, BLUE]
    PHRASES = GREETINGS
    PHRASES_TALL = GREETINGS_TALL

    def __init__(self, width, height, rng=None, speed=20.0, scale=None):
        super().__init__(width, height, rng, text=self.PHRASES[0], speed=speed, scale=scale)
        self.reset()

    def reset(self) -> None:
        self.next = 0
        self.items = []  # [x, bitmap, colour]

    def _greeting(self, i):
        g = self.PHRASES[i]
        return self.PHRASES_TALL.get(g, g) if self.h >= 16 else g

    def _enqueue(self):
        i = self.next
        self.next = (self.next + 1) % len(self.PHRASES)
        bitmap, _ = render_line(self._greeting(i) + "    ", self.h, self.scale)
        if self.items:
            last = self.items[-1]
            x = max(float(self.w), last[0] + last[1].shape[1])
        else:
            x = float(self.w)
        self.items.append([x, bitmap, self.COLOURS[i % len(self.COLOURS)]])

    def render(self, t, dt):
        for it in self.items:
            it[0] -= self.speed * dt
        self.items = [it for it in self.items if it[0] + it[1].shape[1] > 0]
        while not self.items or self.items[-1][0] + self.items[-1][1].shape[1] <= self.w:
            self._enqueue()
        f = self.snow.render(t, dt) * 0.3
        bh = self.items[0][1].shape[0]
        y0 = max(0, (self.h - bh) // 2)
        for x0, bitmap, colour in self.items:
            ox = int(round(x0))
            for c in range(bitmap.shape[1]):
                x = ox + c
                if 0 <= x < self.w:
                    col = bitmap[:, c]
                    if col.any():
                        rows = np.nonzero(col)[0] + y0
                        rows = rows[rows < self.h]
                        f[rows, x] = colour
        return np.clip(f, 0, 1)


def countdown_text(today: _dt.date | None = None) -> str:
    today = today or _dt.date.today()
    xmas = _dt.date(today.year, 12, 25)
    if today > xmas:
        xmas = _dt.date(today.year + 1, 12, 25)
    days = (xmas - today).days
    if days == 0:
        return "MERRY CHRISTMAS"
    if days == 1:
        return "1 SLEEP TO CHRISTMAS"
    return f"{days} SLEEPS TO CHRISTMAS"


class Countdown(Scroller):
    name = "countdown"
    label = "Countdown"

    def __init__(self, width, height, rng=None, speed=18.0, scale=None):
        super().__init__(width, height, rng, text=countdown_text(), speed=speed, scale=scale)
        self._day = _dt.date.today()

    def render(self, t, dt):
        today = _dt.date.today()
        if today != self._day:
            self._day = today
            self.set_text(countdown_text(today))
        return super().render(t, dt)


def _splat(f, x, y, colour, amount=1.0):
    """Draw anti-aliased points: each (x, y) is shared between its four nearest pixels."""
    h, w = f.shape[:2]
    x = np.atleast_1d(np.asarray(x, np.float32))
    y = np.atleast_1d(np.asarray(y, np.float32))
    amount = np.broadcast_to(np.asarray(amount, np.float32), x.shape)
    colour = np.broadcast_to(np.asarray(colour, np.float32), x.shape + (3,))
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                        (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = x0 + dx, y0 + dy
        ok = (xx >= 0) & (xx < w) & (yy >= 0) & (yy < h)
        if ok.any():
            np.maximum.at(f, (yy[ok], xx[ok]), colour[ok] * (wgt * amount)[ok, None])


class _Scene(Effect):
    """Base for sprite scenes.

    They keep their own clock so they start from the beginning whenever they
    are selected, and they scale the pictures up on taller displays (the
    sprites are drawn for an 8-row display).
    """

    SCALE = None  # force the picture scale (--scale); None = height // 8

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        self.k = self.SCALE or max(1, height // 8)
        self.clock = 0.0

    def reset(self) -> None:
        self.clock = 0.0


def _W(sprite, k):
    """Width of ``sprite`` at picture scale ``k`` (hand-drawn tall art where there is some)."""
    return Art(sprite, k).width


def _H(sprite, k):
    return Art(sprite, k).height


def _B(sprite, f, x, y, k):
    Art(sprite, k).blit(f, x, y)


def _fit_phrase(phrases, width, k):
    """The first phrase whose text fits ``width`` columns at scale ``k``, or None."""
    for ph in phrases:
        bitmap, owner = render_phrase(ph, k)
        if bitmap.shape[1] - k <= width:  # the last column is letter spacing
            return ph, bitmap, owner
    return None


def _draw_text(f, text, x, y, colour, shown=None):
    """Draw a ``_fit_phrase`` result at (x, y), optionally only the first ``shown`` letters."""
    if text is None:
        return
    _, bitmap, owner = text
    h, w = f.shape[:2]
    for c in range(bitmap.shape[1]):
        xx = x + c
        if not 0 <= xx < w or (shown is not None and owner[c] >= shown):
            continue
        rows = np.nonzero(bitmap[:, c])[0] + y
        rows = rows[(rows >= 0) & (rows < h)]
        f[rows, xx] = colour


def _phase(clock, phases):
    """Which of ``phases`` [(name, seconds), ...] we are in, looping: (name, seconds in, length)."""
    local = clock % sum(d for _, d in phases)
    for name, d in phases:
        if local < d:
            return name, local, d
        local -= d
    name, d = phases[-1]
    return name, d, d


def _team_width(k):
    """Width of Santa's sleigh, the reins and two reindeer, as drawn by ``_draw_team``."""
    return _W(SLEIGH, k) + 2 * k + 2 * _W(REINDEER[0], k) + k


def _draw_team(f, x0, y0, k, clock):
    """Santa's sleigh at (x0, y0) pulled by two galloping reindeer, all facing right."""
    h, w = f.shape[:2]
    deer_w = _W(REINDEER[0], k)
    deer2_x = x0 + _W(SLEIGH, k) + 2 * k
    deer1_x = deer2_x + deer_w + k
    line_y = y0 + 3 * k
    if 0 <= line_y < h:
        for x in range(max(0, x0 + _W(SLEIGH, k)), min(w, deer1_x)):
            f[line_y : line_y + k, x] = GOLD * 0.6
    _B(SLEIGH, f, x0, y0, k)
    gallop = int(clock * 6) % 2
    _B(REINDEER[gallop], f, deer2_x, y0 + k, k)
    _B(REINDEER[1 - gallop], f, deer1_x, y0 + k, k)


def _night_sky(f, clock, star_x, star_y, star_phase):
    h = f.shape[0]
    f[:, :, 2] = 0.02 + 0.03 * np.linspace(0, 1, h, dtype=np.float32)[:, None]
    twinkle = 0.2 + 0.4 * (0.5 + 0.5 * np.sin(clock * 2.0 + star_phase))
    f[star_y, star_x] = np.maximum(f[star_y, star_x], np.array([0.8, 0.85, 1.0], np.float32) * twinkle[:, None])


class _Particles:
    """A handful of fading dots (glitter, snow spray): x, y, vx, vy, life, colour."""

    def __init__(self):
        self.p = np.zeros((0, 5), np.float32)
        self.col = np.zeros((0, 3), np.float32)

    def clear(self):
        self.__init__()

    def add(self, x, y, vx, vy, col):
        x = np.atleast_1d(np.asarray(x, np.float32))
        n = len(x)
        new = np.zeros((n, 5), np.float32)
        new[:, 0], new[:, 1], new[:, 2], new[:, 3], new[:, 4] = x, y, vx, vy, 1.0
        self.p = np.vstack([self.p, new])
        self.col = np.vstack([self.col, np.broadcast_to(np.asarray(col, np.float32), (n, 3))])

    def step_and_draw(self, f, dt, fade=1.0, gravity=0.0):
        if not len(self.p):
            return
        h, w = f.shape[:2]
        self.p[:, 0] += self.p[:, 2] * dt
        self.p[:, 1] += self.p[:, 3] * dt
        self.p[:, 3] += gravity * dt
        self.p[:, 4] -= dt / fade
        keep = self.p[:, 4] > 0
        self.p, self.col = self.p[keep], self.col[keep]
        for (x, y, _, _, life), c in zip(self.p, self.col):
            ix, iy = int(np.floor(x)), int(np.floor(y))
            if 0 <= ix < w and 0 <= iy < h:
                f[iy, ix] = np.maximum(f[iy, ix], c * life)


class Sleigh(_Scene):
    name = "sleigh"
    label = "Santa's sleigh"

    def __init__(self, width, height, rng=None, speed=15.0):
        super().__init__(width, height, rng)
        k = self.k
        self.speed = speed * k
        self.sleigh_w = _W(SLEIGH, k)
        self.gap = 2 * k
        self.deer_w = _W(REINDEER[0], k)
        self.group_w = self.sleigh_w + self.gap + self.deer_w + k + self.deer_w
        self.span = width + self.group_w + 16 * k  # one pass, plus a quiet gap
        n = max(8, width * height // 25)
        self.star_x = self.rng.integers(0, width, n)
        self.star_y = self.rng.integers(0, height, n)
        self.star_phase = self.rng.uniform(0, 6.283, n)
        self.spark = np.zeros((0, 4), np.float32)  # x, y, life, colour index

    def reset(self) -> None:
        super().reset()
        self.spark = np.zeros((0, 4), np.float32)

    def render(self, t, dt):
        self.clock += dt
        k, h = self.k, self.h
        f = self.blank()
        _night_sky(f, self.clock, self.star_x, self.star_y, self.star_phase)

        x0 = int(round((self.clock * self.speed) % self.span - self.group_w))
        spare = max(0, h - _H(SLEIGH, k))
        y0 = int(round(spare * (0.5 + 0.5 * np.sin(self.clock * 3.0))))

        # glitter left behind the sleigh
        n = self.rng.poisson(30 * dt)
        if n:
            new = np.zeros((n, 4), np.float32)
            new[:, 0] = x0 + self.rng.uniform(0, 4 * k, n)
            new[:, 1] = y0 + self.rng.uniform(2 * k, 6 * k, n)
            new[:, 2] = 1.0
            new[:, 3] = self.rng.integers(0, len(PALETTE), n)
            self.spark = np.vstack([self.spark, new])
        self.spark[:, 2] -= dt / 1.0
        self.spark = self.spark[self.spark[:, 2] > 0]
        for sx, sy, life, ci in self.spark:
            ix, iy = int(sx), int(sy)
            if 0 <= ix < self.w and 0 <= iy < h:
                f[iy, ix] = np.maximum(f[iy, ix], PALETTE[int(ci)] * life)

        _draw_team(f, x0, y0, k, self.clock)
        return np.clip(f, 0, 1)


class SantaWave(_Scene):
    name = "santa"
    label = "Santa says hello"

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.snow = Snow(width, height, rng=self.rng, density=0.04, backdrop=True)
        self.gap = 5 * k if k < 2 else 4
        self.phrase = None
        self.bitmap = self.owner = None
        self.scroll = False
        for phrase in ("HO HO HO", "HO HO", "HO"):
            bitmap, owner = render_phrase(phrase, k)
            if _W(SANTA[0], k) + self.gap + bitmap.shape[1] - k <= width:
                self.phrase, self.bitmap, self.owner = phrase, bitmap, owner
                break
        if k >= 2 and self.phrase != "HO HO HO":  # too wide to sit beside Santa: let the full laugh scroll past him
            self.phrase = "HO HO HO"
            self.bitmap, self.owner = render_phrase(self.phrase, k)
            self.scroll = True

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.6
        sw = _W(SANTA[0], k)
        content = sw
        if self.phrase and not self.scroll:
            content += self.gap + self.bitmap.shape[1] - k
        x0 = 1 if self.scroll else max(0, (w - content) // 2)
        _B(SANTA[int(self.clock * 2.5) % 2], f, x0, h - _H(SANTA[0], k), k)
        if self.phrase:
            tx = x0 + sw + self.gap
            ty = max(0, (h - self.bitmap.shape[0]) // 2)
            bw = self.bitmap.shape[1]
            if self.scroll:
                shown = len(self.phrase)
                pos = w - int((self.clock * 16 * (k if k < 2 else 1)) % (bw + w - tx + 8))
            else:
                shown = int(self.clock * 3.5) % (len(self.phrase) + 5)  # type it out, then pause
                pos = tx
            for c in range(bw):
                x = pos + c
                if not tx <= x < w or self.owner[c] >= shown:
                    continue
                col = self.bitmap[:, c]
                if col.any():
                    ci = int(self.owner[c])
                    glow = 0.7 + 0.3 * np.sin(self.clock * 6 + ci * 0.9)
                    rows = np.nonzero(col)[0] + ty
                    rows = rows[rows < h]
                    f[rows, x] = TEXT_COLOURS[ci % len(TEXT_COLOURS)] * glow
        return np.clip(f, 0, 1)


class Elves(_Scene):
    name = "elves"
    label = "Marching elves"
    TUNICS = [GREEN, RED, BLUE, GREEN, RED]

    def __init__(self, width, height, rng=None, speed=11.0):
        super().__init__(width, height, rng)
        k = self.k
        self.speed = speed * k
        self.elves = [elf(c) for c in self.TUNICS]
        self.elf_w = _W(self.elves[0][0], k)
        n = len(self.elves)
        # spacing is chosen so the wrap-around always happens off-screen
        self.spacing = -(-(width + self.elf_w) // n)
        self.period = self.spacing * n
        self.snow = Snow(width, height, rng=self.rng, density=0.05, backdrop=True)

    def render(self, t, dt):
        self.clock += dt
        k, h = self.k, self.h
        f = self.snow.render(t, dt) * 0.7
        eh = _H(self.elves[0][0], k)
        for i, frames in enumerate(self.elves):
            x = int((self.clock * self.speed + i * self.spacing) % self.period) - self.elf_w
            pose = int(self.clock * 3 + i * 0.37) % 2
            y = h - eh - (k if pose else 0)  # hop on every other beat
            _B(frames[pose], f, x, y, k)
        return np.clip(f, 0, 1)


class Snowmen(_Scene):
    """A row of snowmen who take turns to wave."""

    name = "snowmen"
    label = "Waving snowmen"
    SCARVES = [RED, GREEN, BLUE, GOLD]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.n = max(1, width // (21 * k if k < 2 else 17))
        self.men = [snowman(self.SCARVES[i % len(self.SCARVES)]) for i in range(self.n)]
        self.man_w = _W(self.men[0][0], k)
        self.snow = Snow(width, height, rng=self.rng, density=0.05, backdrop=True)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.7
        active = int(self.clock / 2.2) % self.n  # whose turn it is to wave
        for i, frames in enumerate(self.men):
            cx = (i + 0.5) * w / self.n
            x = int(round(cx - self.man_w / 2))
            pose = int(self.clock * 4) % 2 if i == active else 0
            _B(frames[pose], f, x, h - _H(frames[0], k), k)
        return np.clip(f, 0, 1)


class Presents(_Scene):
    """A parade of wrapped presents sliding right to left, hopping in a wave."""

    name = "presents"
    label = "Present parade"
    ORDER = ["box", "cane", "tall", "tin", "small", "ginger", "wide", "bag", "box", "cane", "small", "tall"]

    def __init__(self, width, height, rng=None, speed=12.0):
        super().__init__(width, height, rng)
        k = self.k
        self.speed = speed * k
        gap = 3 * k
        self.items = []  # (sprite, position along the loop)
        pos, i = 0, 0
        longest = max(len(r) for rows in PRESENT_SHAPES.values() for r in rows) * k
        # keep adding presents until the loop is long enough that they only
        # wrap round while off-screen
        while pos < width + longest + gap or i < len(self.ORDER):
            shape = self.ORDER[i % len(self.ORDER)]
            paper, ribbon = PRESENT_COLOURS[i % len(PRESENT_COLOURS)]
            sp = present(shape, paper, ribbon)
            self.items.append((sp, pos))
            pos += _W(sp, k) + gap
            i += 1
        self.length = pos
        self.maxw = longest
        self.glint = [[0.0, 0, 0] for _ in self.items]  # time left, pixel x, pixel y
        self.snow = Snow(width, height, rng=self.rng, density=0.04, backdrop=True)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.55
        shift = self.clock * self.speed
        for i, (sp, pos) in enumerate(self.items):
            x = int(round((pos - shift) % self.length)) - self.maxw
            room = h - _H(sp, k)
            hop = min(k, room) if int(self.clock * 3 + i * 0.6) % 2 else 0
            y = h - _H(sp, k) - hop
            _B(sp, f, x, y, k)
            g = self.glint[i]
            if g[0] > 0:
                g[0] -= dt
                gx, gy = x + g[1] * k, y + g[2] * k
                a = max(0.0, g[0] / 0.25)
                for yy in range(gy, gy + k):
                    for xx in range(gx, gx + k):
                        if 0 <= xx < w and 0 <= yy < h:
                            f[yy, xx] = np.maximum(f[yy, xx], WHITE * a)
            elif self.rng.random() < 0.9 * dt:  # start a glint on a random lit pixel
                ys, xs = np.nonzero(sp.mask)
                j = int(self.rng.integers(0, len(xs)))
                g[:] = [0.25, int(xs[j]), int(ys[j])]
        return np.clip(f, 0, 1)


class BigFlakes(_Scene):
    """Large snowflakes in three sizes, bigger ones falling faster."""

    name = "flakes"
    label = "Big snowflakes"

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        counts = [max(1, width // (24 * k)), max(2, width // (14 * k)), max(2, width // (10 * k))]
        if k >= 2:  # finer flakes, so more of them
            counts = [max(2, width // 16), max(3, width // 9), max(3, width // 7)]
        speeds = [4.0, 3.0, 2.0]
        glow = [1.0, 0.8, 0.6]
        self.sizes = [_H(FLAKES[0][0], k), _H(FLAKES[1][0], k), _H(FLAKES[2][0], k)]
        self.flakes = []  # kind, x, y, vy, sway phase, glint phase
        for kind in (2, 1, 0):  # small first, so the big ones are drawn on top
            for _ in range(counts[kind]):
                self.flakes.append([
                    kind,
                    float(self.rng.uniform(0, width)),
                    float(self.rng.uniform(-self.sizes[kind], height)),
                    speeds[kind] * k * float(self.rng.uniform(0.85, 1.15)),
                    float(self.rng.uniform(0, 6.283)),
                    float(self.rng.uniform(0, 6.283)),
                ])
        self.glow = glow
        self.snow = Snow(width, height, rng=self.rng, density=0.02, backdrop=True)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.5
        for fl in self.flakes:
            kind = fl[0]
            fl[2] += fl[3] * dt
            if fl[2] >= h:  # fell off the bottom: start again above the top
                fl[2] = -float(self.sizes[kind])
                fl[1] = float(self.rng.uniform(0, w))
            x = int(round(fl[1] + (1.5 * k if k < 2 else 3.0) * np.sin(self.clock * 0.9 + fl[4])))
            frames = FLAKES[kind]
            frame = frames[int(self.clock * 1.5 + fl[5]) % len(frames)]
            art = Art(frame, k)
            art.blit(f, x - art.width // 2, int(round(fl[2])), self.glow[kind])
        return np.clip(f, 0, 1)


class SnowballFight(_Scene):
    """Two snowmen lob snowballs at each other.  Some hit, some miss."""

    name = "snowballs"
    label = "Snowball fight"
    HIT_CHANCE = 0.7

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.men = [snowman(RED), [fr.flipped() for fr in snowman(BLUE)]]
        self.mw = _W(self.men[0][0], k)
        self.mh = _H(self.men[0][0], k)
        self.x = [3 * k, max(3 * k + self.mw + k, width - self.mw - 3 * k)]
        self.snow = Snow(width, height, rng=self.rng, density=0.02, backdrop=True)
        self.reset()

    def reset(self) -> None:
        super().reset()
        self.turn = 0  # who throws next: 0 = left snowman, 1 = right
        self.phase = "wind"  # wind (arm up) -> fly -> after (a pause)
        self.ptime = 0.0
        self.ball = None
        self.shake = [0.0, 0.0]
        self.parts = np.zeros((0, 5), np.float32)  # x, y, vx, vy, life

    def _throw(self):
        k = self.k
        thrower, target = self.turn, 1 - self.turn
        hit = bool(self.rng.random() < self.HIT_CHANCE)
        x0 = self.x[0] + self.mw if thrower == 0 else self.x[1] - k
        y0 = 3 * k
        face = self.x[1] + k if target == 1 else self.x[0] + self.mw - k  # edge facing the thrower
        away = 1 if target == 1 else -1
        if hit:
            x1, y1 = face, (3 if self.rng.random() < 0.6 else 5) * k  # face or tummy
        else:
            x1, y1 = face + away * int(self.rng.integers(8, 15)) * k, self.h - k
        dur = max(0.6, abs(x1 - x0) / (28.0 * k))
        self.ball = dict(x0=x0, y0=y0, x1=x1, y1=y1, dur=dur, hit=hit, target=target)
        self.phase, self.ptime = "fly", 0.0

    def _pos(self, u):
        b, k = self.ball, self.k
        x = b["x0"] + (b["x1"] - b["x0"]) * u
        y = b["y0"] + (b["y1"] - b["y0"]) * u - 3 * k * 4 * u * (1 - u)
        return x, y

    def _burst(self, x, y, n, speed):
        a = self.rng.uniform(0, 6.283, n)
        v = self.rng.uniform(0.4, 1.0, n) * speed * self.k
        new = np.stack([np.full(n, x), np.full(n, y), np.cos(a) * v, np.sin(a) * v - 4 * self.k, np.ones(n)], 1)
        self.parts = np.vstack([self.parts, new.astype(np.float32)])

    def render(self, t, dt):
        self.clock += dt
        self.ptime += dt
        k, h, w = self.k, self.h, self.w
        thrower = self.turn
        if self.phase == "wind" and self.ptime >= 0.5:
            self._throw()
        elif self.phase == "fly" and self.ptime >= self.ball["dur"]:
            x, y = self._pos(1.0)
            if self.ball["hit"]:
                self._burst(x, y, 14, 14)
                self.shake[self.ball["target"]] = 0.6
            elif 0 <= x < w:
                self._burst(x, y, 6, 7)
            self.phase, self.ptime = "after", 0.0
        elif self.phase == "after" and self.ptime >= 0.9:
            self.turn, self.phase, self.ptime = 1 - self.turn, "wind", 0.0

        f = self.snow.render(t, dt) * 0.5
        arm_up = (self.phase == "wind" and self.ptime > 0.2) or (self.phase == "fly" and self.ptime < 0.25)
        for i in (0, 1):
            self.shake[i] = max(0.0, self.shake[i] - dt)
            dx = int(round(np.sin(self.clock * 45) * k * min(1.0, self.shake[i] / 0.3))) if self.shake[i] else 0
            frames = self.men[i]
            _B(frames[1 if (arm_up and i == thrower) else 0], f, self.x[i] + dx, h - self.mh, k)

        if self.phase == "fly":
            u = self.ptime / self.ball["dur"]
            for lag, a in ((0.08, 0.2), (0.04, 0.5), (0.0, 1.0)):  # faint trail, then the ball
                x, y = self._pos(max(0.0, u - lag))
                for yy in range(int(round(y)), int(round(y)) + 2 * k):
                    for xx in range(int(round(x)), int(round(x)) + 2 * k):
                        if 0 <= xx < w and 0 <= yy < h:
                            f[yy, xx] = np.maximum(f[yy, xx], WHITE * a)

        if len(self.parts):
            self.parts[:, 0] += self.parts[:, 2] * dt
            self.parts[:, 1] += self.parts[:, 3] * dt
            self.parts[:, 3] += 30 * k * dt
            self.parts[:, 4] -= dt / 0.55
            self.parts = self.parts[self.parts[:, 4] > 0]
            for px, py, _, _, life in self.parts:
                ix, iy = int(px), int(py)
                if 0 <= ix < w and 0 <= iy < h:
                    f[iy, ix] = np.maximum(f[iy, ix], WHITE * life)
        return np.clip(f, 0, 1)


class Rink(_Scene):
    """A penguin belly-slides one way while a skater glides the other."""

    name = "rink"
    label = "Penguin and skater"
    ICE = np.array([0.35, 0.62, 0.95], np.float32)

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.skate = skater(BLUE)
        self.slide = PENGUIN_SLIDE.flipped()  # heads left
        self.sw = _W(self.skate[0], k)
        self.pw = _W(PENGUIN_SLIDE, k)
        self.v_s, self.v_p = 13.0 * k, 22.0 * k
        # the two have different loop lengths, so they pass at different places each lap
        self.per_s = width + self.sw + 18 * k
        self.per_p = width + self.pw + 34 * k
        self.snow = Snow(width, height, rng=self.rng, density=0.03, backdrop=True)

    def _ice_trail(self, f, x_from, step, length):
        k, h, w = self.k, self.h, self.w
        for d in range(length):
            x = x_from + step * d
            if 0 <= x < w:
                a = 0.7 * (1 - d / length)
                f[h - k : h, x] = np.maximum(f[h - k : h, x], self.ICE * a + 0.25 * a)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.55
        xs = np.arange(w, dtype=np.float32)
        shimmer = 0.55 + 0.25 * np.sin(xs * 0.8 + self.clock * 2.0)
        f[h - k : h, :] = self.ICE[None, None, :] * shimmer[None, :, None] * 0.6

        sx = int(round((self.clock * self.v_s) % self.per_s)) - self.sw
        self._ice_trail(f, sx, -1, 10 * k)
        _B(self.skate[int(self.clock * 1.5) % 2], f, sx, h - k - _H(self.skate[0], k), k)

        px = w - int(round((self.clock * self.v_p + 0.4 * self.per_p) % self.per_p))
        self._ice_trail(f, px + self.pw, 1, 14 * k)
        _B(self.slide, f, px, h - k - _H(PENGUIN_SLIDE, k), k)
        return np.clip(f, 0, 1)


class Candy(_Scene):
    """A row of real striped candy canes, hooks this way and that, hopping in
    a wave; now and then one twirls round, and the hooks glint."""

    name = "candy"
    label = "Candy canes"
    STRIPES = [RED, RED, np.array([0.05, 0.80, 0.15], np.float32)]  # every third is peppermint green

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.cw = _W(candy_cane(), k)
        self.ch = _H(candy_cane(), k)
        self.n = max(1, width // (self.cw + 3 * k))
        self.canes = []
        for i in range(self.n):
            sp = candy_cane(tuple(self.STRIPES[i % len(self.STRIPES)]))
            self.canes.append([sp, sp.flipped()] if i % 2 == 0 else [sp.flipped(), sp])
        self.spin = [0.0] * self.n
        self.glint = [0.0] * self.n
        self.snow = Snow(width, height, rng=self.rng, density=0.03, backdrop=True)

    def reset(self) -> None:
        super().reset()
        self.spin = [0.0] * self.n
        self.glint = [0.0] * self.n

    def render(self, t, dt):
        self.clock += dt
        c, k, h, w = self.clock, self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.6
        rest = h - self.ch
        for i in range(self.n):
            x = int(round((i + 0.5) * w / self.n - self.cw / 2))
            hop = max(0.0, np.sin(c * 4.0 - i * 0.7))  # a hopping wave along the row
            y = rest - int(round(hop * min(rest, k)))
            if self.spin[i] > 0:  # twirling: the hook flips round and round
                self.spin[i] -= dt
                face = int(self.spin[i] / 0.12) % 2
            else:
                face = 0
                if self.rng.random() < 0.08 * dt:
                    self.spin[i] = 0.96
            _B(self.canes[i][face], f, x, y, k)
            if self.glint[i] > 0:  # a flash of light on top of the hook
                self.glint[i] -= dt
                a = max(0.0, self.glint[i] / 0.25)
                gx = x + ((2 if face == 0 else self.cw // k - 3) * k if k < 2 else (3 if face == 0 else self.cw - 4))
                for yy in range(y, y + k):
                    for xx in range(gx, gx + k):
                        if 0 <= xx < w and 0 <= yy < h:
                            f[yy, xx] = np.maximum(f[yy, xx], WHITE * a)
            elif self.rng.random() < 0.3 * dt:
                self.glint[i] = 0.25
        return np.clip(f, 0, 1)


class Pudding(_Scene):
    """Christmas puddings on plates, set alight with brandy: blue flames with
    golden tips that whoosh up, flicker and die down, then get lit again."""

    name = "pudding"
    label = "Flaming Christmas pudding"
    BLUE = np.array([0.12, 0.25, 1.00], np.float32)
    VIOLET = np.array([0.45, 0.25, 1.00], np.float32)
    TIP = np.array([1.00, 0.60, 0.10], np.float32)
    CYCLE = 7.0  # seconds from one lighting of the brandy to the next

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        art = Art(PUDDING, k)
        self.spr, ke = art.sprite, art.k  # the sprite drawn, and how much it is enlarged
        self.ke = ke
        hr = 2 if art.sprite is not PUDDING else 1  # holly rows on top and plate rows underneath
        pw = art.width
        self.n = max(1, min(3, width // (pw + 8 * k)))
        self.xs = [int(round((i + 0.5) * width / self.n - pw / 2)) for i in range(self.n)]
        self.y0 = height - _H(PUDDING, k)
        self.offset = [i / self.n + self.rng.uniform(0, 0.15) for i in range(self.n)]
        # the top of the pudding in each of its columns (the holly sprig doesn't count)
        body = self.spr.mask[hr:-hr]
        self.surface = []
        for c in range(self.spr.width):
            rows = np.nonzero(body[:, c])[0]
            if len(rows):
                self.surface.append((c, (int(rows[0]) + hr) * ke))
        self.phase = self.rng.uniform(0, 6.283, (self.n, self.spr.width))
        self.sparks = np.zeros((0, 5), np.float32)  # x, y, vx, vy, life
        self.dark = np.zeros((height, width, 3), np.float32)
        self.dark[:, :, 0] = 0.03
        self.dark[:, :, 2] = 0.02

    def reset(self) -> None:
        super().reset()
        self.sparks = np.zeros((0, 5), np.float32)

    def _blaze(self, i):
        """How fiercely pudding ``i`` is burning: a whoosh, then a slow fade."""
        u = (self.clock / self.CYCLE + self.offset[i]) % 1.0
        if u < 0.06:
            return 1.4 * u / 0.06  # whoosh as the brandy catches
        if u < 0.15:
            return 1.4 - 0.4 * (u - 0.06) / 0.09
        return 1.0 - 0.55 * (u - 0.15) / 0.85  # slowly burning off

    def render(self, t, dt):
        self.clock += dt
        c, k, h, w = self.clock, self.k, self.h, self.w
        f = self.dark.copy()
        f[h - k :, :] = np.array([0.30, 0.02, 0.03], np.float32)  # red tablecloth
        for i, x0 in enumerate(self.xs):
            blaze = self._blaze(i)
            # a warm glow on the tablecloth around the plate
            for x in range(max(0, x0 - 3 * k), min(w, x0 + _W(PUDDING, k) + 3 * k)):
                f[h - k :, x] += self.TIP * 0.08 * blaze
            _B(PUDDING, f, x0, self.y0, k)
            for col, top in self.surface:
                ph = self.phase[i, col]
                flick = 0.6 + 0.3 * np.sin(c * 9.0 + ph) + 0.2 * np.sin(c * 23.0 + 2 * ph)
                flick += 0.1 * self.rng.standard_normal()
                height_px = max(0.0, blaze * flick * 5.0 * k)
                base = self.y0 + top  # flames lick the pudding's surface and rise above it
                for y in range(base, min(h - k, base + 3 * k)):  # a blue film over the pudding itself
                    lick = min(1.0, 0.8 * blaze * flick * (1 - (y - base) / (3.0 * k)))
                    for xx in range(x0 + col * self.ke, min(w, x0 + (col + 1) * self.ke)):
                        if xx >= 0:
                            f[y, xx] = f[y, xx] * (1 - 0.6 * lick) + self.BLUE * lick
                for y in range(base - 1, -1, -1):
                    d = (base - y - 0.5) / max(height_px, 1e-3)
                    if d >= 1.0:
                        break
                    a = (1.0 - d) ** 0.5
                    colour = self.BLUE * (1 - d) + self.VIOLET * d if d < 0.7 else self.TIP
                    for xx in range(x0 + col * self.ke, min(w, x0 + (col + 1) * self.ke)):
                        if xx >= 0:
                            f[y, xx] = np.maximum(f[y, xx], colour * a)
            if blaze > 0.9 and self.rng.random() < 6 * dt:  # a spark flies up
                s = np.array([[x0 + self.rng.uniform(2, self.spr.width - 2) * self.ke, self.y0 + k,
                               self.rng.uniform(-2, 2) * k, -self.rng.uniform(5, 9) * k, 1.0]], np.float32)
                self.sparks = np.vstack([self.sparks, s])
            # the holly stays in front of the flames
            _B(PUDDING_HOLLY, f, x0, self.y0, k)
        if len(self.sparks):
            self.sparks[:, 0] += self.sparks[:, 2] * dt
            self.sparks[:, 1] += self.sparks[:, 3] * dt
            self.sparks[:, 4] -= dt / 0.6
            self.sparks = self.sparks[(self.sparks[:, 4] > 0) & (self.sparks[:, 1] > -1)]
            for px, py, _, _, life in self.sparks:
                ix, iy = int(px), int(py)
                if 0 <= ix < w and 0 <= iy < h:
                    f[iy, ix] = np.maximum(f[iy, ix], self.TIP * life)
        return np.clip(f, 0, 1)


class Chimney(_Scene):
    """Santa's legs kick out of a chimney while he calls for help."""

    name = "chimney"
    label = "Santa stuck in the chimney"
    PHRASES = ["HELP!", "OH NO!", "STUCK!", "OOPS!", "HO HO?"]
    CHAR_T = 0.2
    HOLD = 1.6

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.x0 = 6 * k if k < 2 else 2  # tall text needs the room
        self.mouth = self.x0 + _W(CHIMNEY, k) + (4 * k if k < 2 else 3)  # where the speech starts
        avail = width - self.mouth - 1
        self.phrases = []
        for ph in self.PHRASES:
            bitmap, owner = render_phrase(ph, k)
            if bitmap.shape[1] <= avail:
                self.phrases.append((ph, bitmap, owner))
        self.durations = [len(ph) * self.CHAR_T + self.HOLD for ph, _, _ in self.phrases]
        self.snow = Snow(width, height, rng=self.rng, density=0.04, backdrop=True)
        self.puffs = np.zeros((0, 5), np.float32)  # x, y, vx, vy, life

    def reset(self) -> None:
        super().reset()
        self.puffs = np.zeros((0, 5), np.float32)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.6
        roof_y = h - k
        chim_y = roof_y - _H(CHIMNEY, k)
        legs_y = chim_y - _H(SANTA_LEGS[0], k)
        f[roof_y:, :] = np.array([0.40, 0.50, 0.75], np.float32) * 0.8  # snowy roof

        # soot puffs drifting up out of the chimney
        n = self.rng.poisson(7 * dt)
        if n:
            new = np.zeros((n, 5), np.float32)
            new[:, 0] = self.x0 + _W(CHIMNEY, k) / 2 + self.rng.uniform(-2 * k, 2 * k, n)
            new[:, 1] = chim_y
            new[:, 2] = self.rng.uniform(-1.5 * k, 1.5 * k, n)
            new[:, 3] = -self.rng.uniform(4 * k, 7 * k, n)
            new[:, 4] = 1.0
            self.puffs = np.vstack([self.puffs, new])
        if len(self.puffs):
            self.puffs[:, 0] += self.puffs[:, 2] * dt
            self.puffs[:, 1] += self.puffs[:, 3] * dt
            self.puffs[:, 4] -= dt / 1.3
            self.puffs = self.puffs[(self.puffs[:, 4] > 0) & (self.puffs[:, 1] > -k)]
            for px, py, _, _, life in self.puffs:
                ix, iy = int(px), int(py)
                if 0 <= ix < w and 0 <= iy < h:
                    f[iy, ix] = np.maximum(f[iy, ix], np.array([0.42, 0.42, 0.46], np.float32) * life)

        _B(CHIMNEY, f, self.x0, chim_y, k)
        legs = SANTA_LEGS[int(self.clock * 4) % 2]
        _B(legs, f, self.x0 + (_W(CHIMNEY, k) - _W(legs, k)) // 2, legs_y, k)

        if self.phrases:  # his muffled cries, typed out letter by letter
            total = sum(self.durations)
            local = self.clock % total
            idx = 0
            while local >= self.durations[idx]:
                local -= self.durations[idx]
                idx += 1
            ph, bitmap, owner = self.phrases[idx]
            shown = min(len(ph), int(local / self.CHAR_T) + 1)
            blink = local > len(ph) * self.CHAR_T + 0.2 and int(local * 6) % 2 == 0 and local > self.durations[idx] - 0.7
            ty = max(0, (h - bitmap.shape[0]) // 2)
            colour = TEXT_COLOURS[idx % len(TEXT_COLOURS)]
            if not blink:
                for c in range(bitmap.shape[1]):
                    x = self.mouth + c
                    if x >= w or owner[c] >= shown:
                        continue
                    col = bitmap[:, c]
                    if col.any():
                        rows = np.nonzero(col)[0] + ty
                        rows = rows[rows < h]
                        f[rows, x] = colour
        return np.clip(f, 0, 1)


class Chase(_Scene):
    """Santa chases Rudolph across the display... then Rudolph chases him back,
    nose flashing red and blue like a police siren."""

    name = "chase"
    label = "Santa chases Rudolph"
    SIREN_BLUE = np.array([0.10, 0.30, 1.00], np.float32)

    def __init__(self, width, height, rng=None, speed=24.0):
        super().__init__(width, height, rng)
        k = self.k
        self.speed = speed * k
        self.santa_w = _W(SANTA_RUN[0], k)
        self.deer_w = _W(REINDEER[0], k)
        self.group_w = self.santa_w + 10 * k + self.deer_w
        run = (width + self.group_w + 4 * k) / self.speed
        self.shout1 = _fit_phrase(["COME BACK!", "OI!", "!"], width, k)
        self.shout2 = _fit_phrase(["HO HO NO!", "HELP!", "EEK!", "!"], width, k)
        self.phases = [("chase", run), ("shout1", 2.6), ("flee", run), ("shout2", 2.6)]
        self.snow = Snow(width, height, rng=self.rng, density=0.035, backdrop=True)
        self.dust = _Particles()
        self.run_right = [s for s in SANTA_RUN]
        self.run_left = [s.flipped() for s in SANTA_RUN]
        self.deer_left = [d.flipped() for d in REINDEER]

    def reset(self) -> None:
        super().reset()
        self.dust.clear()

    def _gap(self):
        """Space between the two: Santa nearly catches up, then gets left behind."""
        return int(round(self.k * (6 + 5 * np.sin(self.clock * 2.1))))

    def _nose(self, f, x, y, colour):
        h, w = f.shape[:2]
        k = self.k
        f[max(0, y) : max(0, y + k), max(0, x) : max(0, x + k)] = colour
        for dx in (-k, k):  # a little glow either side
            xs = slice(max(0, x + dx), max(0, min(w, x + dx + k)))
            ys = slice(max(0, y), max(0, min(h, y + k)))
            f[ys, xs] = np.maximum(f[ys, xs], colour * 0.35)

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.snow.render(t, dt) * 0.55
        name, local, length = _phase(self.clock, self.phases)
        stride = int(self.clock * 8) % 2
        santa_y = h - _H(SANTA_RUN[0], k)
        deer_base = h - _H(REINDEER[0], k)
        hop = k * (int(self.clock * 8) % 2)
        gap = self._gap()
        dist = local * self.speed

        if name == "chase":  # Rudolph in front, Santa running after him, left to right
            sx = int(round(dist - self.group_w))
            dx = sx + self.santa_w + gap
            deer = REINDEER[stride]
            _B(deer, f, dx, deer_base - hop, k)
            r, c = REINDEER_NOSE
            glow = 0.75 + 0.25 * np.sin(self.clock * 9)
            self._nose(f, dx + c * k, deer_base - hop + r * k, RED * glow)
            _B(self.run_right[stride], f, sx, santa_y, k)
            if self.rng.random() < 12 * dt:  # snow kicked up behind them
                self.dust.add([sx, dx], h - k, -3.0 * k, -4.0 * k, SNOW * 0.6)
        elif name == "flee":  # Rudolph chasing Santa back, right to left, siren blazing
            sx = int(round(w + 4 * k - dist))
            dx = sx + self.santa_w + gap
            deer = self.deer_left[stride]
            _B(deer, f, dx, deer_base - hop, k)
            r, c = REINDEER_NOSE
            siren = RED if int(self.clock * 7) % 2 else self.SIREN_BLUE
            self._nose(f, dx + (REINDEER[0].width - 1 - c) * k, deer_base - hop + r * k, siren)
            _B(self.run_left[stride], f, sx, santa_y, k)
            if self.rng.random() < 12 * dt:
                self.dust.add([sx + self.santa_w, dx + self.deer_w], h - k, 3.0 * k, -4.0 * k, SNOW * 0.6)
        else:
            text = self.shout1 if name == "shout1" else self.shout2
            if text is not None:
                ph, bitmap, _ = text
                shown = int(local / 0.12) + 1
                x = (w - bitmap.shape[1] + k) // 2
                y = max(0, (h - bitmap.shape[0]) // 2)
                colour = RED if name == "shout1" else GOLD
                if not (local > length - 0.6 and int(local * 8) % 2 == 0):
                    _draw_text(f, text, x, y, colour, shown)
        self.dust.step_and_draw(f, dt, fade=0.5, gravity=10.0 * k)
        return np.clip(f, 0, 1)


class StopHere(_Scene):
    """A "SANTA STOP HERE!" sign. The sleigh zooms straight past it, skids,
    reverses back (reversing light blinking), lobs a present out and zooms off."""

    name = "stophere"
    label = "Santa, stop here!"
    SIGN_RED = np.array([1.0, 0.10, 0.06], np.float32)
    REVERSE = 1.8  # seconds to back up

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.team_w = _team_width(k)
        self.y0 = max(0, height - _H(SLEIGH, k)) // 2
        self.santa = _fit_phrase(["SANTA", "STOP"], width, k)
        self.sign = _fit_phrase(["STOP HERE!", "STOP!", "STOP"], width, k)
        self.hey = _fit_phrase(["HEY!!", "OI!", "!"], width, k)
        self.box = present("small", *PRESENT_COLOURS[0])
        self.box_w = _W(self.box, k)
        self.box_x = k
        self.worked = _fit_phrase(["IT WORKS!", "YAY!", "!"], width - self.box_x - self.box_w - k, k)
        self.zoom_t = (width + self.team_w) / (75.0 * k)
        self.stop_x = (width - self.team_w) // 2
        self.phases = [
            ("santa", 1.0), ("sign", 2.4), ("zoom", self.zoom_t), ("hey", 1.3),
            ("reverse", self.REVERSE), ("drop", 1.6), ("leave", 1.2), ("worked", 2.8),
        ]
        n = max(8, width * height // 25)
        self.star_x = self.rng.integers(0, width, n)
        self.star_y = self.rng.integers(0, height, n)
        self.star_phase = self.rng.uniform(0, 6.283, n)
        self.bits = _Particles()

    def reset(self) -> None:
        super().reset()
        self.bits.clear()

    def _sign(self, f, text, colour, flash=False):
        if text is None:
            return
        ph, bitmap, _ = text
        if flash and int(self.clock * 6) % 2 == 0:
            return
        x = (self.w - bitmap.shape[1] + self.k) // 2
        y = max(0, (self.h - bitmap.shape[0]) // 2)
        _draw_text(f, text, x, y, colour)

    def _box_arc(self, u):
        """Where the present is, ``u`` = 0 (leaving the sleigh) to 1 (landed)."""
        k = self.k
        sx, sy = self.stop_x + 5 * k, self.y0
        ex, ey = self.box_x, self.h - _H(self.box, k)
        x = sx + (ex - sx) * u
        y = sy + (ey - sy) * u - 5 * k * np.sin(np.pi * u)
        return int(round(x)), int(round(y))

    def render(self, t, dt):
        self.clock += dt
        k, h, w = self.k, self.h, self.w
        f = self.blank()
        _night_sky(f, self.clock, self.star_x, self.star_y, self.star_phase)
        name, local, length = _phase(self.clock, self.phases)
        bob = int(round(min(1, h - _H(SLEIGH, k) - self.y0) * (0.5 + 0.5 * np.sin(self.clock * 4))))

        if name == "santa":
            self._sign(f, self.santa, WHITE)
        elif name == "sign":
            pulse = 0.65 + 0.35 * np.sin(self.clock * 7)
            self._sign(f, self.sign, self.SIGN_RED * pulse)
        elif name == "zoom":  # whoosh, straight past
            self._sign(f, self.sign, self.SIGN_RED * 0.3)
            x0 = int(round(local / length * (w + self.team_w))) - self.team_w
            n = self.rng.poisson(60 * dt)
            if n:
                self.bits.add(x0 + self.rng.uniform(0, 3 * k, n), self.y0 + self.rng.uniform(2 * k, 6 * k, n),
                              0.0, 0.0, PALETTE[self.rng.integers(0, len(PALETTE))])
            _draw_team(f, x0, self.y0 + bob, k, self.clock * 2)
        elif name == "hey":
            self._sign(f, self.hey, self.SIGN_RED, flash=True)
        elif name == "reverse":  # backs up into view, overshoots a touch, settles
            u = local / length
            c = 1.7
            ease = 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2  # ease-out-back
            start = w + k
            x0 = int(round(start + (self.stop_x - start) * ease))
            _draw_team(f, x0, self.y0, k, self.clock * 0.5)
            if int(local * 4) % 2 == 0:  # reversing light on the back of the sleigh
                f[self.y0 + 4 * k : self.y0 + 5 * k, max(0, x0 - k) : max(0, x0)] = WHITE
            if u < 0.75 and self.rng.random() < 25 * dt:  # snow spraying off the runners
                self.bits.add(x0 + self.rng.uniform(0, _W(SLEIGH, k), 2), self.y0 + 6 * k,
                              self.rng.uniform(-6 * k, 2 * k, 2), -4.0 * k, SNOW)
        elif name in ("drop", "leave"):
            if name == "drop":
                x0 = self.stop_x
                _draw_team(f, x0, self.y0 + bob, k, self.clock * 0.5)
            else:
                x0 = self.stop_x + int(round(0.5 * 90 * k * local ** 2))  # floor it
                _draw_team(f, x0, self.y0 + bob, k, self.clock * 2)
            u = min(1.0, local / 0.9) if name == "drop" else 1.0
            bx, by = self._box_arc(u)
            _B(self.box, f, bx, by, k)
        else:  # "worked": the present is delivered
            _B(self.box, f, self.box_x, h - _H(self.box, k), k)
            if self.worked is not None:
                ph, bitmap, _ = self.worked
                tx = self.box_x + self.box_w + k
                ty = max(0, (h - bitmap.shape[0]) // 2)
                shown = int(local / 0.1) + 1
                _draw_text(f, self.worked, tx, ty, TEXT_COLOURS[int(self.clock * 3) % len(TEXT_COLOURS)], shown)
        self.bits.step_and_draw(f, dt, fade=0.6, gravity=12.0 * k)
        return np.clip(f, 0, 1)


class Baubles(_Scene):
    """Big baubles of every colour bobbing and swaying on a green fir background."""

    name = "baubles"
    label = "Christmas baubles"
    SHADES = [
        ((1.00, 0.05, 0.05), "plain", (0.95, 0.95, 0.95)),  # red
        ((1.00, 0.75, 0.15), "band", (0.95, 0.95, 0.95)),   # gold
        ((0.15, 0.35, 1.00), "dots", (0.95, 0.95, 0.95)),   # blue
        ((0.70, 0.10, 0.90), "plain", (1.00, 0.75, 0.15)),  # purple
        ((0.80, 0.85, 0.95), "band", (1.00, 0.05, 0.05)),   # silver
        ((1.00, 0.25, 0.60), "dots", (0.95, 0.95, 0.95)),   # pink
        ((1.00, 0.40, 0.00), "plain", (0.95, 0.95, 0.95)),  # orange
    ]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        self.n = max(1, width // (9 * k))
        self.sprites = [bauble(*self.SHADES[i % len(self.SHADES)]) for i in range(self.n)]
        self.phase = np.arange(self.n) * 0.9 + self.rng.uniform(0, 0.5, self.n)
        self.glint = [0.0] * self.n
        if self.k >= 2:  # a longer, thinner row of small baubles on strings of different lengths
            nb = max(2, width // 9)
            self.fine = []
            for i in range(nb):
                colour, pattern, accent = self.SHADES[i % len(self.SHADES)]
                if pattern == "plain":
                    pattern = "dots" if i % 2 else "plain"
                r = 2.6 + 0.5 * (i % 3)  # 2.6 to 3.6 pixels
                length = float(2.0 + (i * 5) % 6) * height / 16.0 + 1.0
                self.fine.append((colour, accent, pattern, r, length, i * 1.1 + float(self.rng.uniform(0, 0.5)),
                                  (i + 0.5) * width / nb))
        ys, xs = np.mgrid[0:height, 0:width]
        self.xs = xs.astype(np.float32)
        needle = 0.5 + 0.5 * np.sin(xs * 1.1 + ys * 0.8)  # diagonal fir needles
        noise = self.rng.random((height, width))
        self.bg = (0.10 + 0.10 * needle + 0.07 * noise).astype(np.float32)

    def reset(self) -> None:
        super().reset()
        self.glint = [0.0] * self.n

    def _render_fine(self, dt):
        """Taller displays: small round shaded baubles on long strings, swinging like pendulums."""
        c, h, w = self.clock, self.h, self.w
        shimmer = 1.0 + 0.12 * np.sin(c * 0.6 + self.xs * 0.25)
        f = self.blank()
        f[:, :, 1] = self.bg * shimmer
        f[:, :, 0] = self.bg * 0.15
        f[:, :, 2] = self.bg * 0.10
        n = len(self.fine)
        ys, xs = np.mgrid[0:h, 0:w]
        for i, (colour, accent, pattern, r, length, ph, anchor) in enumerate(self.fine):
            ang = 0.16 * np.sin(c * 1.3 + ph) + 0.05 * np.sin(c * 2.9 + ph * 2)
            cx = anchor + np.sin(ang) * (length + r)
            cy = np.cos(ang) * (length + r)
            # the string, from the top edge to the cap
            ty = cy - r - 1
            steps = np.linspace(0, 1, max(2, int(length * 2)))
            _splat(f, anchor + (cx - anchor) * steps, ty * steps, np.array([0.7, 0.7, 0.65], np.float32), 0.7)
            # the cap
            _splat(f, np.array([cx - 0.5, cx + 0.5]), np.array([cy - r, cy - r]), np.array([1.0, 0.75, 0.2], np.float32))
            # the ball: a lit sphere
            dx, dy = xs - cx, ys - cy
            d2 = (dx * dx + dy * dy) / (r * r)
            inside = d2 <= 1.0
            nz = np.sqrt(np.clip(1.0 - d2, 0, 1))
            light = np.clip(0.35 + 0.65 * (-0.5 * dx / r - 0.6 * dy / r + 0.6 * nz), 0, 1.2)
            col = np.broadcast_to(np.asarray(colour, np.float32), (h, w, 3)).copy()
            if pattern == "band":
                band = np.abs(dy) < r * 0.22
                col[band] = accent
            elif pattern == "dots":
                dots = (((dx * 1.3 + dy) % 3.0) < 0.8) & (d2 < 0.8)
                col[dots] = accent
            elif pattern == "stripe":
                col[np.abs(np.sin((dx + dy) * 1.4)) > 0.7] = accent
            shade = col * light[..., None]
            spec = np.exp(-(((dx + 0.35 * r) ** 2 + (dy + 0.4 * r) ** 2) / (0.28 * r) ** 2)) * 0.9
            shade = np.clip(shade + spec[..., None], 0, 1)
            edge = np.clip((1.0 - d2) * r * 1.6, 0, 1)  # soft anti-aliased rim
            f = np.where(inside[..., None], f * (1 - edge[..., None]) + shade * edge[..., None], f)
        return np.clip(f, 0, 1)

    def render(self, t, dt):
        self.clock += dt
        if self.k >= 2:
            return self._render_fine(dt)
        c, k, h, w = self.clock, self.k, self.h, self.w
        shimmer = 1.0 + 0.12 * np.sin(c * 0.6 + self.xs * 0.25)
        f = self.blank()
        f[:, :, 1] = self.bg * shimmer
        f[:, :, 0] = self.bg * 0.15
        f[:, :, 2] = self.bg * 0.10
        for i, sp in enumerate(self.sprites):
            ph = self.phase[i]
            ox = int(round(k * np.sin(c * 1.2 + ph * 1.3)))
            room = max(0, h - _H(sp, k))
            oy = min(room, int((0.5 + 0.5 * np.sin(c * 1.8 + ph)) * (room + 0.999)))
            x = int(round((i + 0.5) * w / self.n - _W(sp, k) / 2)) + ox
            for yy in range(oy):  # the string it hangs from, as it bobs down
                if 0 <= x + 2 * k < w:
                    f[yy, x + 2 * k : x + 3 * k] = np.array([0.6, 0.6, 0.55], np.float32)
            _B(sp, f, x, oy, k)
            if self.glint[i] > 0:  # a flash of light on the highlight
                self.glint[i] -= dt
                a = max(0.0, self.glint[i] / 0.25)
                for yy in range(oy + 2 * k, oy + 3 * k):
                    for xx in range(x + k, x + 2 * k):
                        if 0 <= xx < w and 0 <= yy < h:
                            f[yy, xx] = np.maximum(f[yy, xx], WHITE * a)
            elif self.rng.random() < 0.5 * dt:
                self.glint[i] = 0.25
        return np.clip(f, 0, 1)


class SnowballRoll(_Scene):
    """A snowball rolls down a hill, picking up snow and growing as it goes, and
    flattens the little fir trees in its way."""

    name = "snowball"
    label = "Snowball down the hill"
    PAUSE = 1.2  # ball waiting at the top
    END = 1.5  # empty hill before it starts again
    TREE_L = [  # 9 wide, 11 high
        "....Y....",
        "....G....",
        "...GGG...",
        "..GGLGG..",
        "...GGG...",
        "..GGGGG..",
        ".GGLGGGG.",
        "..GGGGG..",
        ".GGGGGGGG",
        "....N....",
        "....N....",
    ]
    TREE_S = ["..G..", ".GGG.", "GGGGG", ".GGG.", "..N.."]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        s = height / 16.0
        self.s = s
        tree = self.TREE_L if height >= 16 else self.TREE_S
        sp = Sprite(tree, {"G": (0.05, 0.65, 0.15), "L": (0.35, 0.95, 0.45), "N": (0.45, 0.25, 0.08)})
        self.tree_mask, self.tree_rgb = sp.mask, sp.rgb
        self.tree_h, self.tree_w = sp.mask.shape
        self.r0, self.r1 = 1.3 * s + 0.5, 5.2 * s + 0.8
        self.sparks = _Particles()
        self.snow = Snow(width, height, rng=self.rng, density=0.02, backdrop=True)
        x = np.arange(width, dtype=np.float32)
        top, bottom = 3.2 * s, height - 1.6 * s
        u = np.clip(x / max(1, width - 1), 0, 1)
        self.ground = (top + (bottom - top) * (0.35 * u + 0.65 * u * u)).astype(np.float32)  # steepening hill
        self._new_run()

    def reset(self) -> None:
        super().reset()
        self._new_run()

    def _new_run(self):
        self.t = 0.0
        w = self.w
        n = max(2, w // 18)
        xs = np.linspace(0.38 * w, 0.88 * w, n) + self.rng.uniform(-3, 3, n)
        self.trees = [{"x": float(x), "fall": None} for x in xs]
        self.sparks.clear()

    def _ball_x(self, t):
        # accelerates down the slope
        return 2.0 + self.s * (3.0 * t + 1.1 * t * t)

    def _radius(self, x):
        return self.r0 + (self.r1 - self.r0) * np.clip((x - 2.0) / (self.w * 0.95), 0, 1)

    def _draw_tree(self, f, x, base_y, ang):
        """Draw the tree standing at (x, base_y), tipped over by ``ang`` radians to the right."""
        th, tw = self.tree_h, self.tree_w
        reach = int(max(th, tw)) + 2
        c, sn = np.cos(ang), np.sin(ang)
        for yy in range(int(base_y) - reach, int(base_y) + 2):
            for xx in range(int(x) - reach, int(x) + reach + 1):
                if not (0 <= xx < self.w and 0 <= yy < self.h):
                    continue
                dx, dy = xx + 0.5 - x, yy + 0.5 - base_y
                # rotate back by ang about the base (clockwise tip to the right)
                sx = dx * c + dy * sn
                sy = -dx * sn + dy * c
                col = int(np.floor(sx + tw / 2))
                row = int(np.floor(sy + th))
                if 0 <= col < tw and 0 <= row < th and self.tree_mask[row, col]:
                    f[yy, xx] = self.tree_rgb[row, col]

    def render(self, t, dt):
        self.clock += dt
        s, h, w = self.s, self.h, self.w
        f = self.snow.render(t, dt) * 0.5
        self.t += dt
        run_end = self.PAUSE + (-3.0 + np.sqrt(9.0 + 4.4 * (w + 8) / s)) / 2.2
        if self.t > run_end + self.END:
            self._new_run()
        tr = max(0.0, self.t - self.PAUSE)
        bx = self._ball_x(tr) if self.t >= self.PAUSE else 2.0
        r = float(self._radius(bx))
        gi = lambda x: self.ground[int(np.clip(round(x), 0, w - 1))]

        # the hill
        ys = np.arange(h, dtype=np.float32)[:, None]
        hill = ys >= self.ground[None, :]
        shade = 0.85 + 0.15 * np.clip((ys - self.ground[None, :]) / 3.0, 0, 1)
        f = np.where(hill[..., None], np.array([0.85, 0.92, 1.0], np.float32) * shade[..., None] * 0.95, f)

        # trees, knocked flat as the ball reaches them
        for tree in self.trees:
            if tree["fall"] is None and bx + r * 0.6 >= tree["x"] - 1:
                tree["fall"] = 0.0
                tree["spray"] = True
                n = 14
                self.sparks.add(tree["x"] + self.rng.uniform(-2, 2, n), gi(tree["x"]) - 1,
                                self.rng.uniform(-6, 14, n) * s, -self.rng.uniform(4, 14, n) * s, SNOW)
            if tree["fall"] is not None:
                tree["fall"] = min(1.0, tree["fall"] + dt / 0.55)
            ang = 0.0 if tree["fall"] is None else (1.0 - (1.0 - tree["fall"]) ** 2) * 1.45
            self._draw_tree(f, tree["x"], gi(tree["x"]) + 0.5, ang)
        if self.t < self.PAUSE + 20:
            pass

        # the ball: a lit sphere with a few lumps that turn as it rolls
        if bx - r < w:
            cx = bx
            cy = gi(bx) - r * 0.92
            ys2, xs2 = np.mgrid[0:h, 0:w]
            dx, dy = xs2 - cx, ys2 - cy
            d2 = (dx * dx + dy * dy) / (r * r)
            inside = d2 <= 1.0
            nz = np.sqrt(np.clip(1.0 - d2, 0, 1))
            light = np.clip(0.55 + 0.5 * (-0.4 * dx / r - 0.5 * dy / r + 0.5 * nz), 0, 1.1)
            roll = (bx - 2.0) / max(r, 1.0)  # radians turned so far
            a = np.arctan2(dy, dx) - roll
            lumps = (np.sin(a * 3 + d2 * 4) > 0.6) & (d2 > 0.05)
            col = np.array([0.95, 0.98, 1.0], np.float32) * light[..., None]
            col = np.where(lumps[..., None], col * np.array([0.72, 0.8, 0.98], np.float32), col)
            edge = np.clip((1.0 - d2) * r * 1.5, 0, 1)[..., None]
            f = np.where(inside[..., None], f * (1 - edge) + np.clip(col, 0, 1) * edge, f)
            if tr > 0 and self.rng.random() < 25 * dt:  # snow kicked up behind it
                self.sparks.add(bx - r * 0.7 + self.rng.uniform(-1, 1), gi(bx - r * 0.7) - 1,
                                -self.rng.uniform(2, 8) * s, -self.rng.uniform(3, 9) * s, SNOW * 0.8)
        self.sparks.step_and_draw(f, dt, fade=0.6, gravity=30.0 * s)
        return np.clip(f, 0, 1).astype(np.float32)


class SpinTree(_Scene):
    """Little 3D fir trees turning on the spot, hung with chasing coloured lights."""

    name = "spintree"
    label = "Spinning 3D trees"
    LIGHTS = [np.array(c, np.float32) for c in (
        (1.0, 0.1, 0.1), (1.0, 0.75, 0.1), (0.2, 0.5, 1.0), (0.1, 1.0, 0.3), (1.0, 0.3, 0.8), (1.0, 1.0, 1.0))]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        rr = self.rng
        self.n = max(1, width // 21)
        s = height / 16.0
        self.th = 13.0 * s  # tree height in pixels
        self.tr = 5.2 * s  # base radius
        self.snow = Snow(width, height, rng=self.rng, density=0.03, backdrop=True)
        # foliage: points on stacked, drooping cone tiers; y runs 0 (bottom) to 1 (top)
        pts = []
        for tier in range(5):
            y0, y1 = 0.12 + tier * 0.17, 0.12 + tier * 0.17 + 0.30
            for _ in range(int(280 * (1.2 - tier * 0.15))):
                v = rr.uniform(0, 1)
                y = y0 + (y1 - y0) * v
                rad = (1.0 - y) * (1.0 - 0.08 * tier) * (0.55 + 0.45 * (1 - v) ** 0.6) * rr.uniform(0.85, 1.0)
                a = rr.uniform(0, 2 * np.pi)
                pts.append((np.cos(a) * rad, y, np.sin(a) * rad, rr.uniform(0.7, 1.0)))
        self.pts = np.array(pts, np.float32)
        # lights: a spiral garland round the tree
        lights = []
        for i in range(18):
            u = i / 17
            y = 0.16 + 0.70 * u
            rad = (1.0 - y) * 1.04
            lights.append((rad, y, u * 6.2 * 2.0))
        self.lights = np.array(lights, np.float32)
        self.spin = [float(rr.uniform(0, 6.28)) for _ in range(self.n)]
        self.dir = [1 if i % 2 == 0 else -1 for i in range(self.n)]
        self.offset = [i * 2 for i in range(self.n)]

    def _tree(self, f, cx, base_y, yaw, which):
        th, tr = self.th, self.tr
        c, sn = np.cos(yaw), np.sin(yaw)
        # trunk
        _splat(f, np.full(6, cx), base_y - np.arange(6) * 0.45, np.array([0.5, 0.28, 0.08], np.float32), 0.9)
        x = self.pts[:, 0] * c - self.pts[:, 2] * sn
        z = self.pts[:, 0] * sn + self.pts[:, 2] * c  # +z is towards the viewer
        px = cx + x * tr
        py = base_y - 1.0 - self.pts[:, 1] * th
        shade = (0.5 + 0.5 * (z * 0.5 + 0.5)) * self.pts[:, 3]
        order = np.argsort(z)
        base = np.array([0.04, 0.55, 0.12], np.float32)
        tip = np.array([0.25, 0.85, 0.35], np.float32)
        mix = np.clip((self.pts[:, 1] - 0.1) / 0.9, 0, 1)[:, None]
        col = base * (1 - mix) + tip * mix
        _splat(f, px[order], py[order], col[order], np.clip(shade[order] * 1.5, 0, 1))
        # lights, with the far side dimmer
        r, y, a = self.lights[:, 0], self.lights[:, 1], self.lights[:, 2]
        lx = np.cos(a + yaw) * r
        lz = np.sin(a + yaw) * r
        lpx = cx + lx * tr
        lpy = base_y - 1.0 - y * th
        for i in np.argsort(lz):
            phase = (self.clock * 3.0 + i * 0.7 + which) % 6.0
            lit = 1.0 if phase < 3.0 else 0.25  # chasing on and off
            depth = 0.45 + 0.55 * (lz[i] * 0.5 + 0.5)
            colour = self.LIGHTS[(i + which) % len(self.LIGHTS)]
            a = float(np.clip(lit * depth * 1.4, 0, 1))
            _splat(f, np.round(lpx[i]) + 0.0, np.round(lpy[i]) + 0.0, colour, a)  # crisp, saturated bulbs
        # the star on top
        tw = 0.7 + 0.3 * np.sin(self.clock * 7 + which)
        _splat(f, np.array([cx, cx, cx - 1, cx + 1]), base_y - 1.0 - th + np.array([-0.5, 0.5, 0.0, 0.0]) - 0.8,
               np.array([1.0, 0.85, 0.2], np.float32), tw)

    def render(self, t, dt):
        self.clock += dt
        h, w = self.h, self.w
        f = self.snow.render(t, dt) * 0.5
        f[h - 1 :, :] = np.array([0.5, 0.58, 0.8], np.float32) * 0.6  # snowy ground
        for i in range(self.n):
            cx = (i + 0.5) * w / self.n
            yaw = self.spin[i] + self.dir[i] * self.clock * (0.9 + 0.15 * (i % 3))
            self._tree(f, cx, h - 1.5, yaw, self.offset[i])
        return np.clip(f, 0, 1).astype(np.float32)


class SpinStar(_Scene):
    """Solid 3D stars turning on the spot: gold faces lit from one side, so they
    flash as they catch the light."""

    name = "star3d"
    label = "Spinning 3D star"
    COLOURS = [np.array([1.0, 0.78, 0.12], np.float32), np.array([0.75, 0.88, 1.0], np.float32)]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        self.n = max(1, width // 32)
        R = 0.47 * height
        self.R = R
        t = 0.30 * R
        ring = []
        for i in range(10):
            a = -np.pi / 2 + i * np.pi / 5
            rad = R if i % 2 == 0 else 0.44 * R
            ring.append((rad * np.cos(a), rad * np.sin(a)))
        pts, nrm = [], []
        m = 16
        grid = [(a / m, b / m) for a in range(m + 1) for b in range(m + 1 - a)]
        for zsign in (1, -1):  # the two big faces, as fans of triangles round the middle
            for i in range(10):
                p, q = np.array(ring[i]), np.array(ring[(i + 1) % 10])
                for a, b in grid:
                    xy = a * p + b * q
                    pts.append((xy[0], xy[1], zsign * t))
                    nrm.append((0, 0, zsign))
        for i in range(10):  # the thin edge round the outside
            p, q = np.array(ring[i]), np.array(ring[(i + 1) % 10])
            e = q - p
            nx, ny = e[1], -e[0]
            ln = np.hypot(nx, ny) or 1.0
            for u in np.linspace(0, 1, 14):
                for z in np.linspace(-t, t, 6):
                    xy = p + u * e
                    pts.append((xy[0], xy[1], z))
                    nrm.append((nx / ln, ny / ln, 0))
        self.pts = np.array(pts, np.float32)
        self.nrm = np.array(nrm, np.float32)
        self.snow = Snow(width, height, rng=self.rng, density=0.015, backdrop=False)
        self.phase = [float(self.rng.uniform(0, 6.28)) for _ in range(self.n)]
        self.tw = self.rng.uniform(0, 6.28, (width * height // 40, 3))

    def _star(self, f, cx, cy, yaw, tilt, colour):
        cyw, syw = np.cos(yaw), np.sin(yaw)
        ct, st = np.cos(tilt), np.sin(tilt)

        def rot(v):
            x = v[:, 0] * cyw + v[:, 2] * syw
            z = -v[:, 0] * syw + v[:, 2] * cyw
            y = v[:, 1] * ct - z * st
            z2 = v[:, 1] * st + z * ct
            return x, y, z2

        x, y, z = rot(self.pts)
        nx, ny, nz = rot(self.nrm)
        vis = nz > 0.02
        light = np.array([-0.45, -0.55, 0.70], np.float32)
        d = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
        shade = 0.28 + 0.72 * d
        order = np.argsort(z[vis])
        px, py = (cx + x[vis])[order], (cy + y[vis])[order]
        col = colour[None, :] * shade[vis][order][:, None] + np.array([1, 1, 1], np.float32) * (np.clip(d[vis][order] - 0.82, 0, 1) * 3.0)[:, None]
        _splat(f, px, py, np.clip(col, 0, 1), 1.0)

    def render(self, t, dt):
        self.clock += dt
        h, w = self.h, self.w
        f = self.snow.render(t, dt) * 0.4
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        for i in range(self.n):
            cx, cy = (i + 0.5) * w / self.n, (h - 1) / 2.0
            colour = self.COLOURS[i % 2]
            glow = np.exp(-(((xs - cx) ** 2 + (ys - cy) ** 2) / (self.R * 1.7) ** 2))[..., None]
            f = np.maximum(f, colour * glow * 0.16)
            yaw = self.phase[i] + (1 if i % 2 == 0 else -1) * self.clock * 1.1
            tilt = 0.25 * np.sin(self.clock * 0.7 + self.phase[i])
            self._star(f, cx, cy, yaw, tilt, colour)
            if self.rng.random() < 6 * dt:  # a twinkle near the points
                a = self.rng.uniform(0, 6.28)
                _splat(f, cx + np.cos(a) * self.R * 1.25, cy + np.sin(a) * self.R * 1.25, np.array([1, 1, 1], np.float32), 0.9)
        return np.clip(f, 0, 1).astype(np.float32)


class Village(_Scene):
    """A snowy village at night: lit windows, smoking chimneys, a moon, and now
    and then Santa's sleigh crossing the sky."""

    name = "village"
    label = "Snowy village"
    WALLS = [(0.30, 0.10, 0.08), (0.12, 0.20, 0.34), (0.26, 0.17, 0.08), (0.12, 0.26, 0.16), (0.30, 0.12, 0.22)]
    WARM = np.array([1.0, 0.72, 0.22], np.float32)

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        rr = self.rng
        s = max(0.5, height / 16.0)
        h, w = height, width
        base = np.zeros((h, w, 3), np.float32)
        grad = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        base[:, :, 2] = 0.05 + 0.07 * grad
        base[:, :, 1] = 0.01 + 0.03 * grad
        base[:, :, 0] = 0.01 + 0.02 * grad
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        mx, my, mr = 0.10 * w, 0.20 * h, max(1.3, 0.11 * h)  # the moon
        base = np.maximum(base, np.array([0.95, 0.95, 0.80], np.float32) * np.clip(mr + 0.5 - np.hypot(xs - mx, ys - my), 0, 1)[..., None])
        # distant hills
        hill = (h - 4.2 * s - 1.3 * s * np.sin(np.arange(w) * 0.12) - 0.8 * s * np.sin(np.arange(w) * 0.31 + 1))
        base = np.where((ys >= hill[None, :])[..., None], np.array([0.20, 0.26, 0.42], np.float32) * 0.65, base)
        ground = h - max(1, int(round(1.6 * s)))
        self.windows, self.chimneys, self.lights = [], [], []
        x = 1
        i = 0
        while x < w - 3:
            hw = int(round(rr.choice([9, 10, 11, 12]) * s))
            hw = max(5, hw)
            if x + hw > w:
                hw = w - x - 1
                if hw < 5:
                    break
            bh = max(3, int(round(rr.choice([4, 5, 6]) * s)))
            roof = max(2, int(round(hw * 0.32)))
            top = ground - bh
            wall = np.array(self.WALLS[i % len(self.WALLS)], np.float32)
            base[top:ground, x : x + hw] = wall
            for r in range(roof):  # a snow-covered pitched roof
                inset = r
                y = top - 1 - r
                if y < 0:
                    break
                base[y, x - 1 + inset : x + hw + 1 - inset] = np.array([0.85, 0.9, 1.0], np.float32) * (0.95 - 0.05 * r)
            # windows (lit later) and a door
            nwin = 2 if hw >= 8 else 1
            for j in range(nwin):
                wx = x + (hw * (2 * j + 1)) // (2 * nwin) - (1 if s >= 1 else 0)
                wy = top + max(1, bh // 3)
                self.windows.append((wx, wy, 2 if s >= 1 else 1, float(rr.uniform(0, 6.28)), float(rr.uniform(0.6, 1.0))))
            dx = x + hw // 2
            base[ground - max(1, int(2 * s)) : ground, dx : dx + max(1, int(round(s)))] = np.array([0.22, 0.12, 0.05], np.float32)
            if hw >= 8 or rr.random() < 0.5:
                cx = x + int(hw * 0.7)
                ctop = max(0, top - roof)
                base[ctop : top, cx : cx + 1] = np.array([0.25, 0.1, 0.08], np.float32)
                self.chimneys.append((cx + 0.5, float(ctop)))
            if i % 3 == 1:  # roof-edge fairy lights on this one
                for r in range(roof):
                    y = top - 1 - r
                    if y >= 0:
                        self.lights.append((x - 1 + r, y))
                        self.lights.append((x + hw - r, y))
            x += hw + int(rr.choice([1, 2]))
            i += 1
        base[ground:, :] = np.array([0.80, 0.88, 1.0], np.float32) * 0.8  # snowy street
        self.base = base
        self.s = s
        self.ground = ground
        self.snow = Snow(width, height, rng=self.rng, density=0.03, backdrop=False)
        self.smoke = np.zeros((0, 5), np.float32)
        self.stars = np.stack([rr.uniform(0.2 * w, w, 10), rr.uniform(0, 0.35 * h, 10), rr.uniform(0, 6.28, 10)], 1)

    def reset(self) -> None:
        super().reset()
        self.smoke = np.zeros((0, 5), np.float32)

    def render(self, t, dt):
        self.clock += dt
        c, h, w, s = self.clock, self.h, self.w, self.s
        f = self.base.copy()
        for sx, sy, ph in self.stars:
            f[int(sy), int(sx)] = np.maximum(f[int(sy), int(sx)], np.array([0.8, 0.85, 1.0], np.float32) * (0.2 + 0.3 * (0.5 + 0.5 * np.sin(c * 2 + ph))))
        # Santa passes over every so often
        cyc = c % 16.0
        if cyc < 7.0 and h >= 12:
            x0 = int(round(-36 + cyc / 7.0 * (w + 40)))
            _draw_team(f, x0, int(0.08 * h + 1.0 * np.sin(c * 2)), 1, c)
        for wx, wy, size, ph, bright in self.windows:  # lit windows, flickering a little
            flick = 0.8 + 0.2 * np.sin(c * 1.3 + ph) * np.sin(c * 0.37 + ph * 2)
            f[wy : wy + size, wx : wx + size] = self.WARM * bright * flick
        for i, (lx, ly) in enumerate(self.lights):  # chasing fairy lights
            if 0 <= lx < w and 0 <= ly < h:
                phase = (c * 2.0 - i * 0.5) % 4.0
                f[ly, lx] = [(1, 0.1, 0.1), (0.2, 1.0, 0.3), (1, 0.8, 0.1), (0.3, 0.5, 1.0)][int(phase) % 4]
        for cx, cy in self.chimneys:  # smoke
            if self.rng.random() < 3.0 * dt:
                self.smoke = np.vstack([self.smoke, np.array([[cx, cy - 0.5, self.rng.uniform(0.3, 1.2) * s, -self.rng.uniform(1.8, 3.0) * s, 1.0]], np.float32)])
        if len(self.smoke):
            self.smoke[:, 0] += self.smoke[:, 2] * dt
            self.smoke[:, 1] += self.smoke[:, 3] * dt
            self.smoke[:, 4] -= dt / 2.2
            self.smoke = self.smoke[(self.smoke[:, 4] > 0) & (self.smoke[:, 1] > -1)]
            for px, py, _, _, life in self.smoke:
                ix, iy = int(px), int(py)
                if 0 <= ix < w and 0 <= iy < h:
                    f[iy, ix] = np.maximum(f[iy, ix], np.array([0.5, 0.5, 0.58], np.float32) * life * 0.8)
        f = np.maximum(f, self.snow.render(t, dt) * 0.8)
        return np.clip(f, 0, 1).astype(np.float32)


class Fireplace(_Scene):
    """A cosy hearth: a flickering fire, a mantelpiece with stockings, a little
    lit tree on one side and a snowy window on the other."""

    name = "fireplace"
    label = "Fireplace and stockings"
    STOCKING = ["WWWW", ".RRR", ".RRR", ".RRR", "TRRR", "TTRR"]

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        h, w = height, width
        self.oy = h - 16  # all the layout below is drawn for 16 rows, anchored to the bottom
        self.cx = w // 2
        self.fw = 30  # fireplace width
        self.x0 = self.cx - self.fw // 2
        self.snow = Snow(w, h, rng=self.rng, density=0.05, backdrop=False)
        self.stockings = []
        cols = [((0.9, 0.05, 0.05), (1, 0.8, 0.1)), ((0.1, 0.7, 0.2), (1, 0.2, 0.2)), ((0.15, 0.3, 1.0), (1, 0.8, 0.1)), ((0.9, 0.05, 0.05), (0.2, 0.8, 0.3))]
        for off, (cr, tr) in zip((-12, -8, 9, 13), cols):
            sp = Sprite(self.STOCKING, {"R": cr, "T": tr})
            self.stockings.append((off, sp, float(self.rng.uniform(0, 6.28))))
        self.flame_ph = self.rng.uniform(0, 6.28, 12)
        self.embers = _Particles()
        self.tree_ph = self.rng.uniform(0, 6.28, 8)

    def reset(self) -> None:
        super().reset()
        self.embers.clear()

    def _rect(self, f, x, y, w_, h_, col):
        y += self.oy
        f[max(0, y) : max(0, y + h_), max(0, x) : max(0, x + w_)] = col

    def render(self, t, dt):
        self.clock += dt
        c, h, w, oy = self.clock, self.h, self.w, self.oy
        f = np.zeros((h, w, 3), np.float32)
        f[:, :] = np.array([0.10, 0.04, 0.04], np.float32)  # wallpaper
        flame = 0.8 + 0.2 * np.sin(c * 7.3) * np.sin(c * 3.1 + 1) + 0.06 * self.rng.standard_normal()
        warm = np.array([1.0, 0.45, 0.1], np.float32)
        x0, fw = self.x0, self.fw
        # wall panelling, lit by the fire
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        glow = np.exp(-(((xs - self.cx) / 22.0) ** 2 + ((ys - (h - 4)) / 9.0) ** 2))[..., None]
        f = f + warm * glow * 0.22 * flame
        # brick surround
        for y in range(4, 16):
            for x in range(x0, x0 + fw):
                brick = ((x + (y % 2) * 2) % 4 != 0) and (y % 2 == 0 or True)
                base = np.array([0.42, 0.14, 0.09], np.float32) if brick else np.array([0.22, 0.10, 0.08], np.float32)
                d = abs(x - self.cx) / (fw / 2)
                lit = 0.55 + 0.6 * flame * (1 - 0.5 * d) * (0.4 + 0.6 * (y - 4) / 12)
                if 0 <= y + oy < h and 0 <= x < w:
                    f[y + oy, x] = base * lit
        self._rect(f, x0 - 2, 3, fw + 4, 2, np.array([0.45, 0.25, 0.08], np.float32))  # the mantel
        self._rect(f, x0 - 2, 3, fw + 4, 1, np.array([0.62, 0.38, 0.14], np.float32))
        # the firebox
        bx0, bw = self.cx - 6, 12
        self._rect(f, bx0 - 1, 7, bw + 2, 9, np.array([0.03, 0.02, 0.02], np.float32))
        self._rect(f, bx0, 8, bw, 8, np.array([0.06, 0.02, 0.01], np.float32))
        for i in range(bw):  # the flames
            ph = self.flame_ph[i % len(self.flame_ph)]
            centre = 1 - abs((i - bw / 2 + 0.5) / (bw / 2)) ** 1.5
            ht = (1.5 + 6.5 * centre * flame * (0.7 + 0.3 * np.sin(c * 9 + ph) + 0.15 * np.sin(c * 21 + ph * 2))) * (h / 16 if h < 16 else 1)
            for j in range(int(ht + 1)):
                y = 15 - 2 - j + oy  # above the logs
                if 0 <= y < h:
                    u = j / max(ht, 1e-3)
                    col = np.array([1.0, 0.9, 0.35], np.float32) * (1 - u) + np.array([1.0, 0.25, 0.02], np.float32) * u
                    f[y, bx0 + i] = col * np.clip(1.1 - 0.5 * u, 0, 1)
        self._rect(f, bx0 + 1, 14, bw - 2, 2, np.array([0.30, 0.15, 0.05], np.float32))  # logs
        self._rect(f, bx0 + 2, 14, 3, 1, np.array([0.85, 0.30, 0.05], np.float32) * (0.6 + 0.4 * flame))
        self._rect(f, bx0 + 7, 15, 3, 1, np.array([0.85, 0.30, 0.05], np.float32) * (0.6 + 0.4 * flame))
        if self.rng.random() < 5 * dt:
            self.embers.add(self.cx + self.rng.uniform(-3, 3), 12 + oy, self.rng.uniform(-2, 2), -self.rng.uniform(4, 9), np.array([1.0, 0.55, 0.1], np.float32))
        self.embers.step_and_draw(f, dt, fade=0.9, gravity=-0.5)
        # stockings along the mantel, swaying a little
        for off, sp, ph in self.stockings:
            sway = np.sin(c * 1.6 + ph)
            sx = self.cx + off - 2
            for r in range(sp.height):
                shift = int(round(sway * (r / (sp.height - 1)) * 1.2))
                y = 5 + r + oy
                for col in range(sp.width):
                    if sp.mask[r, col] and 0 <= y < h and 0 <= sx + col + shift < w:
                        f[y, sx + col + shift] = sp.rgb[r, col] * (0.75 + 0.35 * flame)
        # a lit tree on the left
        tx = max(6, x0 // 2 - 1)
        for r in range(11):
            half = 1 + r // 2 if r < 9 else 0
            for xx in range(tx - half, tx + half + 1):
                y = 4 + r + oy
                if 0 <= y < h and 0 <= xx < w:
                    f[y, xx] = np.array([0.05, 0.5, 0.12], np.float32) * (0.8 + 0.2 * flame)
            if r in (9, 10) and 0 <= 4 + r + oy < h:
                f[4 + r + oy, tx] = np.array([0.35, 0.18, 0.05], np.float32)
        lights = [(-1, 3), (1, 5), (-2, 6), (0, 7), (2, 8), (-3, 9)]
        cols = [(1, 0.1, 0.1), (1, 0.8, 0.1), (0.3, 0.5, 1), (1, 0.3, 0.8), (0.2, 1, 0.3), (1, 0.8, 0.1)]
        for i, (dx, r) in enumerate(lights):
            y = 4 + r + oy
            if 0 <= y < h and (int(c * 2 + i * 0.7) % 3):
                f[y, tx + dx] = cols[i]
        if 0 <= 3 + oy < h:
            f[3 + oy, tx] = np.array([1.0, 0.85, 0.2], np.float32) * (0.7 + 0.3 * np.sin(c * 6))
        # a snowy window on the right
        wx = min(w - 11, self.x0 + fw + (w - self.x0 - fw) // 2 - 4)
        self._rect(f, wx - 1, 4, 10, 9, np.array([0.40, 0.25, 0.10], np.float32))
        self._rect(f, wx, 5, 8, 7, np.array([0.02, 0.04, 0.12], np.float32))
        snow = self.snow.render(t, dt)
        for yy in range(5 + oy, 12 + oy):
            for xx in range(wx, wx + 8):
                if 0 <= yy < h and 0 <= xx < w:
                    f[yy, xx] = np.maximum(f[yy, xx], snow[yy - 5 - oy + 3, (xx - wx) * 8 % w] if False else snow[(yy - 5 - oy) % h, (xx - wx + 20) % w])
        self._rect(f, wx + 3, 5, 1, 7, np.array([0.40, 0.25, 0.10], np.float32))
        # the floor
        self._rect(f, 0, 15, w, 1, np.array([0.22, 0.10, 0.04], np.float32) * (0.7 + 0.5 * flame))
        return np.clip(f, 0, 1).astype(np.float32)


class Eyes(_Scene):
    """A pair of big cartoon eyes, like the LED eyes on the back of a lorry:
    one per panel, glancing about, blinking, winking, rolling, going
    cross-eyed, getting sleepy, cross or startled, and following a snowflake
    as it drifts down between them."""

    name = "eyes"
    label = "Googly lorry eyes"
    SCLERA = np.array([0.80, 0.80, 0.74], np.float32)
    LID = np.array([0.95, 0.95, 0.90], np.float32)
    PUPIL = np.array([0.0, 0.0, 0.0], np.float32)
    IRISES = [
        np.array([0.10, 0.45, 1.00], np.float32),  # blue
        np.array([0.05, 0.85, 0.20], np.float32),  # green
        np.array([0.75, 0.30, 0.05], np.float32),  # brown
    ]
    SPEED = 16.0  # how quickly the pupils dart to where they're looking
    LID_SPEED = 12.0

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        self.ry = height / 2.0
        self.rx = min(self.ry * 2.1, width / 4.0 - 1.0)
        self.cy = (height - 1) / 2.0
        self.cxs = [(width / 4.0) - 0.5, (3 * width / 4.0) - 0.5]
        self.ir = self.ry * 0.78  # iris radius
        self.yy, self.xx = np.mgrid[0:height, 0:width].astype(np.float32)
        self.reset()

    def reset(self) -> None:
        super().reset()
        self.iris = self.IRISES[int(self.rng.integers(len(self.IRISES)))]
        # per eye: current and target gaze, openness, droop, frown and pupil size
        self.state = [dict(gx=0.0, gy=0.0, open=1.0, droop=0.0, frown=0.0, pupil=1.0) for _ in self.cxs]
        self.target = [dict(s) for s in self.state]
        self.speed = self.SPEED
        self.LID_SPEED = type(self).LID_SPEED
        self.flake = None
        self.script = self._idle()
        self.wait = 0.0
        self.next_blink = self.rng.uniform(1.5, 4.0)
        self.blinking = 0.0

    # --- the routines: generators that set targets and yield how long to hold them

    def _set(self, eye=None, **kw):
        for i in ((0, 1) if eye is None else (eye,)):
            self.target[i].update(kw)

    def _calm(self):
        self._set(droop=0.0, frown=0.0, pupil=1.0, open=1.0)
        self.speed = self.SPEED

    def _idle(self):
        yield 0.8

    def _look_about(self):
        for _ in range(int(self.rng.integers(2, 5))):
            self._set(gx=float(self.rng.uniform(-1, 1)), gy=float(self.rng.uniform(-0.8, 0.8)))
            yield float(self.rng.uniform(0.5, 1.4))

    def _left_right(self):
        side = float(self.rng.choice([-1.0, 1.0]))
        for _ in range(2):
            self._set(gx=side, gy=0.0)
            yield 0.7
            side = -side
        self._set(gx=0.0)
        yield 0.5

    def _roll(self):
        self.speed = 9.0
        start = float(self.rng.uniform(0, 2 * np.pi))
        steps = 24
        for s in range(steps + 1):
            a = start + 2 * np.pi * s / steps
            self._set(gx=float(np.cos(a)), gy=float(np.sin(a)))
            yield 1.4 / steps
        self._set(gx=0.0, gy=-0.6, droop=0.3)  # "whatever"
        yield 0.9
        self._calm()
        self._set(gy=0.0)
        yield 0.3

    def _cross_eyed(self):
        self._set(0, gx=1.0, gy=0.2)
        self._set(1, gx=-1.0, gy=0.2)
        yield 1.3
        self._set(gx=0.0, gy=0.0)
        for _ in range(3):  # shake it off
            self._set(gx=-0.5)
            yield 0.1
            self._set(gx=0.5)
            yield 0.1
        self._set(gx=0.0)
        yield 0.5

    def _wink(self):
        eye = int(self.rng.integers(2))
        self._set(gx=0.0, gy=0.0)
        yield 0.3
        self._set(eye, open=0.0)
        self._set(1 - eye, droop=0.25)
        yield 0.5
        self._calm()
        yield 0.6

    def _sleepy(self):
        self.speed = 4.0
        self._set(gx=0.0, gy=0.3)
        self.LID_SPEED, saved = 3.0, self.LID_SPEED
        for droop in (0.4, 0.65, 0.85, 1.0):
            self._set(droop=droop)
            yield 0.9
        yield 0.8
        self.LID_SPEED = saved
        self._calm()  # wakes with a start
        self._set(pupil=0.45, gy=0.0)
        yield 0.9
        self._set(pupil=1.0)
        for gx in (-1.0, 1.0, 0.0):  # did anyone see that?
            self._set(gx=gx)
            yield 0.5

    def _cross(self):
        self._set(gx=0.0, gy=0.0, frown=1.0, droop=0.15)
        yield 0.4
        self._set(pupil=0.75)
        for gx in (-0.4, 0.4, 0.0):
            self._set(gx=gx)
            yield 0.45
        self._calm()
        yield 0.5

    def _startled(self):
        self._set(gx=float(self.rng.uniform(-0.3, 0.3)), gy=-0.2, pupil=0.4)
        yield 1.1
        self._set(pupil=1.0, gy=0.0)
        yield 0.5

    def _snowflake(self):
        """A snowflake drifts down between the eyes and they follow it."""
        self.speed = 10.0
        mid = (self.cxs[0] + self.cxs[1]) / 2.0
        self.flake = [mid + float(self.rng.uniform(-3, 3)), -1.0]
        fall = 1.6 * self.ry  # pixels a second
        while self.flake[1] < self.h - 1:
            fx, fy = self.flake
            for i, cx in enumerate(self.cxs):
                dx, dy = (fx - cx) / self.rx, (fy - self.cy) / self.ry
                n = max(1.0, float(np.hypot(dx, dy)))
                self._set(i, gx=dx / n, gy=dy / n)
            yield 1 / 30
            self.flake[1] += fall / 30
            self.flake[0] = mid + 2.5 * np.sin(self.flake[1] * 0.9)
        yield 0.6
        self.flake = None
        self._set(gx=0.0, gy=0.0, pupil=0.6)  # where did it go?
        yield 0.6
        self._calm()
        yield 0.4

    ROUTINES = [
        ("_look_about", 6), ("_left_right", 3), ("_roll", 2), ("_cross_eyed", 2), ("_wink", 2),
        ("_sleepy", 1), ("_cross", 1), ("_startled", 1), ("_snowflake", 2),
    ]

    def _next_routine(self):
        names = [n for n, _ in self.ROUTINES]
        weights = np.array([w for _, w in self.ROUTINES], np.float64)
        self._calm()
        return getattr(self, str(self.rng.choice(names, p=weights / weights.sum())))()

    # --- drawing

    def _step(self, dt):
        self.wait -= dt
        while self.wait <= 0:
            try:
                self.wait += next(self.script)
            except StopIteration:
                self.script = self._next_routine()
        # blink now and then, unless an eye is already being shut on purpose
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blinking = 0.16
            self.next_blink = self.rng.uniform(2.0, 5.0)
        self.blinking = max(0.0, self.blinking - dt)
        a = 1.0 - np.exp(-self.speed * dt)
        al = 1.0 - np.exp(-self.LID_SPEED * dt)
        for s, tg in zip(self.state, self.target):
            for key in ("gx", "gy", "pupil"):
                s[key] += (tg[key] - s[key]) * a
            for key in ("droop", "frown"):
                s[key] += (tg[key] - s[key]) * al
            want_open = 0.0 if self.blinking > 0 else tg["open"]
            s["open"] += (want_open - s["open"]) * (1.0 - np.exp(-30.0 * dt))

    def _draw_eye(self, f, cx, side, s):
        X, Y = self.xx, self.yy
        rx, ry, cy, ir = self.rx, self.ry, self.cy, self.ir
        e = np.hypot((X - cx) / rx, (Y - cy) / ry)
        inside = np.clip((1.0 - e) * min(rx, ry) + 0.5, 0.0, 1.0)
        # eyelids: the top one droops and, when cross, slopes down towards the nose
        inner = np.clip((X - cx) / rx * side, -1.0, 1.0)
        top = cy - ry * s["open"] + s["droop"] * ry * s["open"] * 1.6
        top = top + s["frown"] * ry * 0.55 * (inner + 1.0)
        bottom = cy + ry * s["open"]
        lids = np.clip(Y - top + 0.5, 0.0, 1.0) * np.clip(bottom - Y + 0.5, 0.0, 1.0)
        # iris and pupil, which can slide partly behind the edge of the eye
        px = cx + s["gx"] * (rx - ir * 0.75)
        py = cy + s["gy"] * (ry - ir * 0.55)
        d = np.hypot(X - px, Y - py)
        iris = np.clip(ir - d + 0.5, 0.0, 1.0)
        pupil = np.clip(ir * 0.5 * s["pupil"] - d + 0.5, 0.0, 1.0)
        glint = np.clip(1.25 - np.hypot(X - (px - ir * 0.4), Y - (py - ir * 0.4)), 0.0, 1.0)
        col = self.SCLERA * (1 - iris[..., None]) + self.iris * iris[..., None]
        col = col * (1 - pupil[..., None])
        col = np.maximum(col, WHITE * glint[..., None] * iris[..., None])
        eye = col * (inside * lids)[..., None]
        # the edge of the lid, so a closed or droopy eye still shows a line
        lowered = np.clip((top - (cy - ry)) * 1.5, 0.0, 1.0)
        edge = np.clip(1.0 - np.abs(Y - top), 0.0, 1.0) * np.clip((1.0 - np.abs(X - cx) / rx) * rx, 0.0, 1.0)
        edge = edge * lowered * (np.abs(X - cx) < rx * np.sqrt(np.clip(1 - ((top - cy) / ry) ** 2, 0.04, 1)))
        eye = np.maximum(eye, self.LID * edge[..., None] * 0.8)
        mask = np.abs(X - cx) <= rx + 1
        f[mask] = np.maximum(f[mask], eye[mask])

    def render(self, t, dt):
        self.clock += dt
        self._step(dt)
        f = self.blank()
        for i, cx in enumerate(self.cxs):
            self._draw_eye(f, cx, 1.0 if i == 0 else -1.0, self.state[i])
        if self.flake is not None:
            fx, fy = int(round(self.flake[0])), int(round(self.flake[1]))
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                x, y = fx + dx, fy + dy
                if 0 <= x < self.w and 0 <= y < self.h:
                    f[y, x] = SNOW if (dx, dy) == (0, 0) else SNOW * 0.45
        return np.clip(f, 0, 1)


class NaughtyNice(_Scene):
    """A naughty-or-nice meter: a big dial across the display, red NAUGHTY at
    one end and green NICE at the other.  It scans whoever is walking past,
    the needle jitters and swings about while it makes its mind up, creeps
    towards NICE, wobbles, then lands on a verdict: NICE! with sparkles,
    NAUGHTY! with a lump of coal, or now and then SYSTEM ERROR: TOO NAUGHTY."""

    name = "meter"
    label = "Naughty or nice meter"
    OUTCOMES = ("nice", "naughty", "error")
    WEIGHTS = (0.5, 0.35, 0.15)
    NAUGHTY_RED = np.array([1.0, 0.06, 0.04], np.float32)
    NICE_GREEN = np.array([0.08, 1.0, 0.15], np.float32)
    AMBER = np.array([1.0, 0.55, 0.0], np.float32)
    SCAN = np.array([0.3, 0.9, 1.0], np.float32)
    COAL = np.array([0.22, 0.22, 0.25], np.float32)
    COAL_GLINT = np.array([0.55, 0.55, 0.62], np.float32)
    METER_T = 7.2
    ERROR_MSG = "SYSTEM ERROR: TOO NAUGHTY"
    ERROR_SPEED = 42.0  # columns per second, at scale 1
    _COAL = [".XXXX.", "XXXXXX", "XXXXXX", "XXXXXX", ".XXXX."]

    def __init__(self, width, height, rng=None, outcome=None):
        super().__init__(width, height, rng)
        k = self.k
        self.outcome_override = outcome
        self.y0 = max(0, height - 8 * k) // 2
        self.margin = 2 * k
        self.labels = None
        for lk in range(k, 0, -1):  # the biggest label size that fits both ends
            naughty, nice = render_mini("NAUGHTY", lk), render_mini("NICE", lk)
            if naughty.shape[1] + nice.shape[1] + 2 * k <= width:
                self.labels = (naughty, nice)
                break
        self.scan_text = _fit_phrase(["SCANNING", "SCAN", "?"], width, k)
        self.nice_text = _fit_phrase(["NICE!", "NICE", "OK!"], width, k)
        coal = np.array([[c == "X" for c in row] for row in self._COAL], bool)
        self.coal = np.repeat(np.repeat(coal, k, 0), k, 1)
        self.coal_w = self.coal.shape[1]
        self.naughty_text = _fit_phrase(["NAUGHTY!", "NAUGHTY", "BAD!", "!"], width - self.coal_w - 2 * k, k)
        self.error_flash = _fit_phrase(["ERROR!", "ERROR", "ERR", "!"], width, k)
        self.error_msg = render_phrase(self.ERROR_MSG, k)[0]
        x = np.arange(width, dtype=np.float32)
        u = np.clip((x - self.margin) / max(1, width - 1 - 2 * self.margin), 0, 1)
        self.band_col = np.where(
            (u < 0.5)[:, None],
            self.NAUGHTY_RED + (self.AMBER - self.NAUGHTY_RED) * (u / 0.5)[:, None],
            self.AMBER + (self.NICE_GREEN - self.AMBER) * ((u - 0.5) / 0.5)[:, None],
        ).astype(np.float32)
        self.sparkles = _Particles()
        self._new_round()

    def reset(self) -> None:
        super().reset()
        self._new_round()

    # -- one round: scan, meter, verdict -----------------------------------------

    def _new_round(self):
        self.round_clock = 0.0
        if self.outcome_override:
            self.outcome = self.outcome_override
        else:
            self.outcome = self.OUTCOMES[self.rng.choice(len(self.OUTCOMES), p=self.WEIGHTS)]
        n = 10
        self.wander_v = self.rng.uniform(0.12, 0.88, n)
        self.wander_t = 1.1 + np.cumsum(self.rng.uniform(0.25, 0.55, n))
        self.v, self.vel = 0.0, 0.0
        self.sparkles.clear()
        self.coal_y, self.coal_vy, self.coal_bounces = -float(self.coal.shape[0]), 0.0, 0
        if self.outcome == "nice":
            verdict = 3.2
        elif self.outcome == "naughty":
            verdict = 3.6
        else:
            verdict = 1.4 + (self.w + self.error_msg.shape[1]) / (self.ERROR_SPEED * self.k)
        self.phases = [("scan", 1.8), ("meter", self.METER_T), (self.outcome, verdict)]

    def _target(self, local):
        """Where the needle is being pulled to, and how hard, ``local`` seconds into the meter."""
        if local < 0.6:  # power-on self test: full sweep...
            return 1.0, 90.0
        if local < 1.1:  # ...and back to the middle
            return 0.5, 90.0
        if local < 4.0:  # making its mind up
            i = int(np.searchsorted(self.wander_t, local))
            return float(self.wander_v[min(i, len(self.wander_v) - 1)]), 120.0
        if local < 5.6:  # creeping towards NICE...
            u = (local - 4.0) / 1.6
            return 0.5 + 0.33 * u + 0.03 * np.sin(local * 9), 60.0
        if local < 6.0:  # ...hesitating...
            return 0.84 + 0.04 * np.sin(local * 23), 80.0
        return {"nice": (0.94, 70.0), "naughty": (0.05, 260.0), "error": (-0.4, 300.0)}[self.outcome]

    def _step_needle(self, local, dt):
        target, stiff = self._target(local)
        jitter = 4.0 if local < 1.1 else 9.0
        if local >= 6.0 and self.outcome == "error":
            jitter = 40.0
        n = max(1, int(np.ceil(dt * 240)))
        h = dt / n
        damp = 2.0 * np.sqrt(stiff) * 0.35  # under-damped: it overshoots and wobbles
        for _ in range(n):
            acc = stiff * (target - self.v) - damp * self.vel + self.rng.normal() * jitter
            self.vel += acc * h
            self.v += self.vel * h
            if self.v < 0.0:  # end stops
                self.v, self.vel = 0.0, -self.vel * 0.45
            elif self.v > 1.0:
                self.v, self.vel = 1.0, -self.vel * 0.45

    def _needle_x(self, v):
        return self.margin + v * (self.w - 1 - 2 * self.margin)

    def _draw_meter(self, f, local, flash_red=False):
        k, y0 = self.k, self.y0
        v = self.v
        nx = self._needle_x(v)
        xs = np.arange(self.w, dtype=np.float32)
        glow = np.exp(-(((xs - nx) / (3.0 * k)) ** 2))[:, None]
        band = self.band_col * (0.22 + 0.78 * glow)
        if flash_red and int(self.round_clock * 8) % 2 == 0:
            band = np.broadcast_to(self.NAUGHTY_RED, band.shape)
        f[y0 + 6 * k : y0 + 8 * k, :] = band[None, :, :]
        for i in range(9):  # tick marks
            tx = int(round(self._needle_x(i / 8)))
            f[y0 + 5 * k : y0 + 6 * k, tx : tx + k] = WHITE * (0.35 if i % 4 else 0.6)
        if self.labels is not None:
            settled = local > 6.6
            blink = settled and int(self.round_clock * 6) % 2 == 0
            naughty, nice = self.labels
            lit_n = 0.3 + 0.7 * (1 - v)
            lit_g = 0.3 + 0.7 * v
            if settled and self.outcome in ("naughty", "error"):
                lit_n = 1.0 if blink else 0.25
            if settled and self.outcome == "nice":
                lit_g = 1.0 if blink else 0.25
            rows = slice(y0, y0 + naughty.shape[0])
            f[rows, : naughty.shape[1]][naughty] = self.NAUGHTY_RED * lit_n
            f[rows, self.w - nice.shape[1] :][nice] = self.NICE_GREEN * lit_g
        # the needle: pivots somewhere below the display, so it leans as it swings
        lean = (v - 0.5) * 3.0 * k
        for r in range(8 * k):
            x = nx + lean * (8 * k - 1 - r) / (8 * k - 1) - (k - 1) / 2
            x0 = int(np.floor(x))
            fr = x - x0
            y = y0 + r
            # k pixels wide, anti-aliased across the two edge columns
            cols = [(x0 + j, 1.0) for j in range(1, k)] + [(x0, 1 - fr), (x0 + k, fr)]
            for xx, a in cols:
                if 0 <= xx < self.w:
                    f[y, xx] = np.maximum(f[y, xx], WHITE * a)

    def _centre(self, f, text, colour, dy=0):
        if text is None:
            return
        bitmap = text[1]
        x = (self.w - bitmap.shape[1] + self.k) // 2
        y = max(0, (self.h - bitmap.shape[0]) // 2) + dy
        _draw_text(f, text, x, y, colour)

    def render(self, t, dt):
        self.clock += dt
        self.round_clock += dt
        if self.round_clock >= sum(d for _, d in self.phases):
            self._new_round()
        k, h, w = self.k, self.h, self.w
        f = self.blank()
        name, local, length = _phase(self.round_clock, self.phases)

        if name == "scan":  # a scanner beam sweeps back and forth over the word
            if self.scan_text is not None:
                self._centre(f, self.scan_text, self.SCAN * 0.45)
            bx = (0.5 - 0.5 * np.cos(local / length * 2 * np.pi * 2)) * (w - 1)
            xs = np.arange(w, dtype=np.float32)
            beam = np.exp(-(((xs - bx) / (1.5 * k)) ** 2))[None, :, None]
            lit = f.max(axis=2, keepdims=True) > 0
            f = np.where(lit, f + beam * 0.8, f + self.SCAN * beam * 0.25)
        elif name == "meter":
            self._step_needle(local, dt)
            self._draw_meter(f, local, flash_red=self.outcome == "error" and local > 6.0)
        elif name == "nice":
            if self.rng.random() < 18 * dt:  # bursts of glitter
                n = 6
                x = self.rng.uniform(0, w)
                y = self.rng.uniform(0, h)
                ang = self.rng.uniform(0, 2 * np.pi, n)
                self.sparkles.add(np.full(n, x), np.full(n, y), np.cos(ang) * 10 * k, np.sin(ang) * 6 * k,
                                  PALETTE[self.rng.integers(0, len(PALETTE))])
            self.sparkles.step_and_draw(f, dt, fade=0.7)
            pulse = 0.75 + 0.25 * np.sin(self.clock * 10)
            shimmer = self.NICE_GREEN * pulse + WHITE * (0.25 if int(self.clock * 5) % 2 else 0.0)
            self._centre(f, self.nice_text, np.clip(shimmer, 0, 1))
        elif name == "naughty":
            f[:, :, 0] = 0.05 + 0.03 * np.sin(self.clock * 6)  # a sulky red glow
            if self.naughty_text is not None:
                bitmap = self.naughty_text[1]
                _draw_text(f, self.naughty_text, k, max(0, (h - bitmap.shape[0]) // 2), self.NAUGHTY_RED)
                cx = k + bitmap.shape[1]
            else:
                cx = (w - self.coal_w) // 2
            cx = min(cx, w - self.coal_w)
            floor = h - self.coal.shape[0]
            if local > 0.5:  # the coal drops in and bounces
                self.coal_vy += 60.0 * k * dt
                self.coal_y += self.coal_vy * dt
                if self.coal_y >= floor:
                    self.coal_y = floor
                    if self.coal_bounces < 2 and self.coal_vy > 8 * k:
                        self.sparkles.add(cx + self.rng.uniform(0, self.coal_w, 5), floor + self.coal.shape[0] - 1,
                                          self.rng.uniform(-8, 8, 5) * k, -self.rng.uniform(4, 10, 5) * k,
                                          np.array([1.0, 0.35, 0.05], np.float32))
                        self.coal_bounces += 1
                    self.coal_vy = -self.coal_vy * 0.35
            cy = int(round(self.coal_y))
            for r in range(self.coal.shape[0]):
                y = cy + r
                if 0 <= y < h:
                    row = self.coal[r]
                    f[y, cx : cx + self.coal_w][row] = self.COAL
            glint = cy + k
            if 0 <= glint < h and int(self.clock * 3) % 3 == 0:
                f[glint, cx + k : cx + 2 * k] = self.COAL_GLINT
            self.sparkles.step_and_draw(f, dt, fade=0.5, gravity=30.0 * k)
        else:  # "error": the dial gave up
            flash = int(self.clock * 8) % 2 == 0
            if local < 1.4:
                if flash:
                    f[:] = self.NAUGHTY_RED * 0.25
                self._centre(f, self.error_flash, WHITE if flash else self.NAUGHTY_RED)
            else:
                f[:, :, 0] = 0.12 if int(self.clock * 3) % 2 == 0 else 0.04  # alarm beacon
                bitmap = self.error_msg
                x = w - int((local - 1.4) * self.ERROR_SPEED * k)
                y = max(0, (h - bitmap.shape[0]) // 2)
                colour = WHITE if int(self.clock * 6) % 2 else GOLD
                cols = np.arange(bitmap.shape[1]) + x
                ok = (cols >= 0) & (cols < w)
                for c in np.nonzero(ok)[0]:
                    rows = np.nonzero(bitmap[:, c])[0] + y
                    f[rows[rows < h], cols[c]] = colour
        return np.clip(f, 0, 1).astype(np.float32)


class Cracker(_Scene):
    """A Christmas cracker gets tugged from both ends, wobbles, and goes BANG!
    The halves fly apart in a burst of confetti, a paper hat shoots up and
    flutters down, and a couple of presents tumble out.  Every cracker is a
    new colour, with a hat in a different colour again."""

    name = "cracker"
    label = "Christmas cracker"
    COLOURS = [  # (paper, ribbon)
        ((1.00, 0.05, 0.05), (1.00, 0.75, 0.15)),  # red + gold
        ((0.05, 0.85, 0.15), (1.00, 0.75, 0.15)),  # green + gold
        ((0.15, 0.35, 1.00), (0.95, 0.95, 0.95)),  # blue + silver
        ((0.70, 0.10, 0.90), (1.00, 0.75, 0.15)),  # purple + gold
        ((1.00, 0.75, 0.15), (1.00, 0.05, 0.05)),  # gold + red
        ((1.00, 0.30, 0.60), (0.95, 0.95, 0.95)),  # pink + white
        ((0.70, 0.75, 0.85), (1.00, 0.05, 0.05)),  # silver + red
        ((0.00, 0.75, 0.70), (1.00, 0.75, 0.15)),  # teal + gold
    ]
    HATS = [
        (1.00, 0.10, 0.10), (0.10, 0.90, 0.20), (0.20, 0.45, 1.00), (1.00, 0.85, 0.10),
        (1.00, 0.35, 0.70), (0.75, 0.25, 1.00), (1.00, 0.45, 0.05),
    ]
    CONFETTI = np.array([GOLD, RED, GREEN, WHITE, BLUE, (1.0, 0.35, 0.7), (0.75, 0.25, 1.0)], np.float32)
    PRESENTS = ["small", "box", "tin", "bag"]
    # seconds: tugging, then the bang and everything settling, then fading out
    TUG, SHOW, FADE = 2.4, 6.0, 0.6
    BANG_TEXT = 0.5  # how long "BANG!" stays up before the contents pop out

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        # the cracker is 32 columns at scale 1: drop the scale until it fits
        self.kc = self.k
        while self.kc > 1 and 32 * self.kc > width:
            self.kc -= 1
        self.last = -1
        self.bg = np.zeros((height, width, 3), np.float32)
        self.bg[:, :, 0] = 0.03
        self.bg[:, :, 2] = 0.03
        self.bang = _fit_phrase(["BANG!", "BANG"], width, self.k)
        self.confetti = _Particles()
        self._new_cracker()

    @property
    def cycle(self):
        return self.TUG + self.SHOW + self.FADE

    def reset(self) -> None:
        super().reset()
        self._new_cracker()

    def _new_cracker(self):
        """Pick colours for the next cracker (never the same as the last) and set it up."""
        n = len(self.COLOURS)
        i = int(self.rng.integers(0, n - 1)) if self.last >= 0 else int(self.rng.integers(0, n))
        if self.last >= 0 and i >= self.last:
            i += 1  # skip the previous colour
        self.last = i
        paper, ribbon = self.COLOURS[i]
        self.paper = np.array(paper, np.float32)
        self.left, self.right = cracker(paper, ribbon)
        hats = [c for c in self.HATS if np.abs(np.array(c) - self.paper).sum() > 0.7]
        self.hat_colour = np.array(hats[int(self.rng.integers(0, len(hats)))], np.float32)
        self.hat = paper_hat(self.hat_colour)
        picks = self.rng.choice(len(self.PRESENTS), 2, replace=False)
        cols = self.rng.choice(len(PRESENT_COLOURS), 2, replace=False)
        self.gifts = [present(self.PRESENTS[p], *PRESENT_COLOURS[c]) for p, c in zip(picks, cols)]
        self.items = []  # [sprite, x, y, vx, vy, scale, is_hat]
        self.popped = False
        self.burst = False
        self.hop_timer = 0.0
        self.confetti.clear()
        self.number = int(self.clock // self.cycle)

    # -- layout -------------------------------------------------------------

    def _geometry(self):
        """Where the cracker sits: (x of left half, y, half width, height)."""
        kc = self.kc
        half_w, ch = self.left.width * kc, self.left.height * kc
        x0 = (self.w - 2 * half_w) // 2
        y0 = max(0, (self.h - ch) // 2)
        return x0, y0, half_w, ch

    def _apart(self):
        """How far each half travels once it is pulled open."""
        x0, _, half_w, _ = self._geometry()
        visible = max(4 * self.kc, min(half_w, (self.w - 40 * self.kc) // 2))
        return x0 + half_w - visible

    def _room(self):
        """The floor between the two flown-apart halves: (left x, right x)."""
        x0, _, half_w, _ = self._geometry()
        d = self._apart()
        return max(0, x0 + half_w - d), min(self.w, x0 + half_w + d)

    # -- the action ---------------------------------------------------------

    def _pop(self):
        """Launch the hat and the presents out of the middle of the cracker."""
        k = self.k
        x0, y0, half_w, ch = self._geometry()
        cx, cy = x0 + half_w, y0 + ch / 2
        hat = Art(self.hat, k)
        self.items.append([self.hat, cx - hat.width / 2, cy - hat.height / 2, 0.0, -24.0 * k, k, True])
        for g, side in zip(self.gifts, (-1, 1)):
            a = Art(g, k)
            vx = side * self.rng.uniform(7, 12) * k
            vy = -self.rng.uniform(12, 17) * k
            self.items.append([g, cx - a.width / 2, cy - a.height / 2, vx, vy, k, False])
        # the hat is drawn last so it lands in front
        self.items.sort(key=lambda it: it[6])
        self.popped = True

    def _burst(self, cx, cy):
        k = self.k
        n = 70 * k
        ang = self.rng.uniform(0, 2 * np.pi, n)
        speed = self.rng.uniform(6, 22, n) * k
        cols = self.CONFETTI[self.rng.integers(0, len(self.CONFETTI), n)]
        for a, s, c in zip(ang, speed, cols):
            self.confetti.add(cx, cy, np.cos(a) * s * 1.4, np.sin(a) * s - 6 * k, c)
        self.burst = True

    def _step_items(self, dt, settled):
        g = 45.0 * self.k
        lo, hi = self._room()
        for it in self.items:
            sp, x, y, vx, vy, k, is_hat = it
            a = Art(sp, k)
            floor = self.h - a.height
            # the hat flutters: it falls more slowly than the presents
            vy += (g * (0.45 if is_hat and vy > 0 else 1.0)) * dt
            x += vx * dt
            y += vy * dt
            if y >= floor:
                y = floor
                vy = -0.35 * vy if vy > 6 * self.k else 0.0
                vx *= 0.6
            if x < lo:
                x, vx = lo, abs(vx) * 0.5
            if x > hi - a.width:
                x, vx = hi - a.width, -abs(vx) * 0.5
            if is_hat:
                # the hat glides to the middle and does a little hop now and then
                vx += ((lo + hi) / 2 - a.width / 2 - x) * 2.0 * dt if y >= floor else 0.0
                if settled and y >= floor and vy == 0.0:
                    self.hop_timer -= dt
                    if self.hop_timer <= 0:
                        vy = -9.0 * self.k
                        self.hop_timer = 1.4
            it[1:5] = x, y, vx, vy

    def render(self, t, dt):
        self.clock += dt
        if int(self.clock // self.cycle) != self.number:
            self._new_cracker()
        k, kc, h, w = self.k, self.kc, self.h, self.w
        local = self.clock % self.cycle
        f = self.bg.copy()
        x0, y0, half_w, ch = self._geometry()
        cx, cy = x0 + half_w, y0 + ch / 2
        if local < self.TUG:
            # tugged from both ends: it strains, shakes harder, then gives
            strain = local / self.TUG
            shake = int(self.rng.integers(-1, 2)) * kc if strain > 0.55 and self.rng.random() < strain else 0
            pull = kc if strain > 0.3 and int(local * (4 + 10 * strain)) % 2 else 0
            jy = int(self.rng.integers(-1, 2)) if strain > 0.8 and self.rng.random() < 0.5 else 0
            self.left.blit(f, x0 - pull + shake, y0 + jy, kc)
            self.right.blit(f, x0 + half_w + pull + shake, y0 + jy, kc)
        else:
            since = local - self.TUG
            if not self.burst:
                self._burst(cx, cy)
            # the halves fly apart and come to rest at the edges
            u = min(1.0, since / 0.35)
            d = int(round(self._apart() * (1 - (1 - u) ** 3)))
            jolt = int(round(kc * 2 * max(0.0, 1 - since / 0.2)))  # a recoil as they snap
            self.left.blit(f, x0 - d, y0 - jolt, kc)
            self.right.blit(f, x0 + half_w + d, y0 - jolt, kc)
            if since >= self.BANG_TEXT and not self.popped:
                self._pop()
            self._step_items(dt, settled=since > 2.5)
            for sp, x, y, _, _, kk, _ in self.items:
                Art(sp, kk).blit(f, int(round(x)), int(round(y)))
            # a flash from the middle of the cracker
            flash = max(0.0, 1 - since / 0.25)
            if flash > 0:
                yy, xx = np.mgrid[0:h, 0:w]
                glow = np.exp(-np.hypot(xx - cx, (yy - cy) * 2) / (10.0 * k)) * flash
                f += np.array([1.0, 0.85, 0.55], np.float32) * glow[..., None].astype(np.float32)
            if since < self.BANG_TEXT and self.bang is not None:
                bh, bw = self.bang[1].shape
                colour = WHITE if int(since * 16) % 2 else GOLD
                _draw_text(f, self.bang, (w - bw + k) // 2, (h - bh) // 2, colour)
            # a little confetti keeps drifting down while the hat is admired
            if since > 1.5 and local < self.TUG + self.SHOW and self.rng.random() < 3 * dt:
                c = self.CONFETTI[self.rng.integers(0, len(self.CONFETTI))]
                self.confetti.add(self.rng.uniform(0, w), -0.5, self.rng.uniform(-2, 2) * k, 4.0 * k, c)
        self.confetti.step_and_draw(f, dt, fade=1.6, gravity=12.0 * k)
        if local > self.TUG + self.SHOW:  # fade out before the next cracker
            f *= max(0.0, 1 - (local - self.TUG - self.SHOW) / self.FADE)
        return np.clip(f, 0, 1)


# ---------------------------------------------------------------------------
# New Year
# ---------------------------------------------------------------------------

_CLOCK_OFFSET = _dt.timedelta(0)

MIDNIGHT_LEAD = _dt.timedelta(minutes=2)  # the countdown takes over the playlist this long before midnight
CELEBRATE = _dt.timedelta(minutes=15)  # ...and keeps the display this long after it


def set_pretend_time(when: _dt.datetime | None) -> None:
    """Make the clock-driven scenes act as if it were ``when`` now (None = the real time).

    The pretend clock keeps ticking from there, so pretending it is 23:59:30 on
    New Year's Eve shows the last half minute of the countdown and the midnight
    celebration."""
    global _CLOCK_OFFSET
    _CLOCK_OFFSET = _dt.timedelta(0) if when is None else when - _dt.datetime.now()


def now() -> _dt.datetime:
    """Local time, as the New Year scenes see it (see ``set_pretend_time``)."""
    return _dt.datetime.now() + _CLOCK_OFFSET


def new_year_years(when: _dt.datetime | None = None) -> tuple:
    """(old year, new year): in December the year about to start, otherwise the one just begun."""
    when = when or now()
    return (when.year, when.year + 1) if when.month == 12 else (when.year - 1, when.year)


def is_new_year_season(day: _dt.date) -> bool:
    """27 December (the day after Boxing Day) to New Year's Day, inclusive."""
    return (day.month == 12 and day.day >= 27) or (day.month == 1 and day.day == 1)


def midnight_window(when: _dt.datetime | None = None) -> bool:
    """True from MIDNIGHT_LEAD before midnight on New Year's Eve until CELEBRATE after it."""
    when = when or now()
    ahead = _dt.datetime(when.year + 1, 1, 1) - when
    since = when - _dt.datetime(when.year, 1, 1)
    return ahead <= MIDNIGHT_LEAD or since < CELEBRATE


def _trim(bitmap, owner):
    """Drop the blank spacing columns at the right-hand end of a rendered line."""
    used = np.nonzero(bitmap.any(axis=0))[0]
    if not len(used):
        return bitmap, owner
    return bitmap[:, : used[-1] + 1], owner[: used[-1] + 1]


def _fit_bitmap(text, width, height):
    """The biggest rendering of ``text`` that fits: the 5x7 font scaled up (bold,
    blocky digits), then the tall font, then the plain 5x7 font."""
    tries = [render_text(text, scale=s) for s in range(height // 7, 1, -1)]
    if height >= 16:
        tries.append(render_tall(text))
    tries.append(render_text(text))
    for bitmap, owner in tries:
        bitmap, owner = _trim(bitmap, owner)
        if bitmap.shape[1] <= width and bitmap.shape[0] <= height:
            return bitmap, owner
    return _trim(*tries[-1])


def _blit_bitmap(f, bitmap, x, y, colour, rows=None):
    """Light the set pixels of ``bitmap`` at (x, y) in ``colour``: one (r, g, b),
    or one per bitmap column.  ``rows`` = (top, bottom) clips it vertically."""
    h, w = f.shape[:2]
    ys, xs = np.nonzero(bitmap)
    yy, xx = ys + int(y), xs + int(x)
    top, bottom = rows if rows is not None else (0, h)
    ok = (yy >= max(0, top)) & (yy < min(h, bottom)) & (xx >= 0) & (xx < w)
    colour = np.asarray(colour, np.float32)
    f[yy[ok], xx[ok]] = colour[xs[ok]] if colour.ndim == 2 else colour


class Fireworks(Effect):
    """Rockets whoosh up and burst into peonies, rings, two-colour shells, golden
    willows and crackling stars, with a big salvo every so often."""

    name = "fireworks"
    label = "Fireworks"
    COLOURS = np.array([
        (1.0, 0.10, 0.08), (1.0, 0.72, 0.15), (0.10, 1.0, 0.25), (0.20, 0.45, 1.0), (0.75, 0.25, 1.0),
        (1.0, 0.35, 0.70), (0.10, 0.90, 1.0), (1.0, 0.45, 0.05), (1.0, 1.0, 1.0),
    ], np.float32)
    WILLOW = np.array([1.0, 0.62, 0.20], np.float32)
    KINDS = ("peony", "peony", "ring", "double", "willow", "crackle")
    WIDE = 1.7  # the display is long and low, so the bursts are stretched sideways

    def __init__(self, width, height, rng=None, rate=1.2, sky=True):
        super().__init__(width, height, rng)
        self.k = max(1, height // 8)
        self.rate = rate  # rockets per second, on top of the salvos
        self.sky = sky
        self.g = 9.0 * self.k  # gravity on the rockets, pixels per second squared
        self.reset()

    def reset(self) -> None:
        self.glow = self.blank()  # fades a little every frame, which draws the trails
        self.rockets = []  # [x, y, vx, vy, colour index]
        self.p = np.zeros((0, 8), np.float32)  # sparks: x, y, vx, vy, life, fade, drag, gravity
        self.col = np.zeros((0, 3), np.float32)
        self.crackle = np.zeros(0, bool)
        self.flash = 0.0
        self.quiet = 0.0  # seconds with nothing in the sky
        self.clock = 0.0
        self.queue = []  # clock times of rockets still to launch in a salvo
        self.next_salvo = float(self.rng.uniform(8, 14))
        self.launch()  # something to look at straight away

    def launch(self):
        h, w = self.h, self.w
        x = float(self.rng.uniform(0.08, 0.92) * w)
        top = float(self.rng.uniform(0.12, 0.45) * h)  # where it bursts
        vy = -float(np.sqrt(2 * self.g * (h - top)))
        vx = float(self.rng.uniform(-1.5, 1.5)) * self.k
        self.rockets.append([x, float(h), vx, vy, int(self.rng.integers(0, len(self.COLOURS)))])

    def salvo(self, n, spread=1.2):
        """Queue ``n`` rockets to go up over the next ``spread`` seconds."""
        self.queue = sorted(self.queue + list(self.clock + self.rng.uniform(0, spread, n)))

    def _add(self, x, y, vx, vy, col, fade, drag, gravity, crackle=False):
        n = len(vx)
        new = np.empty((n, 8), np.float32)
        new[:, 0], new[:, 1], new[:, 2], new[:, 3], new[:, 4] = x, y, vx, vy, 1.0
        new[:, 5] = fade * self.rng.uniform(0.75, 1.25, n)
        new[:, 6], new[:, 7] = drag, gravity
        self.p = np.vstack([self.p, new])
        self.col = np.vstack([self.col, np.broadcast_to(np.asarray(col, np.float32), (n, 3))])
        self.crackle = np.concatenate([self.crackle, np.full(n, crackle)])

    def burst(self, x, y, ci):
        k = self.k
        kind = self.KINDS[int(self.rng.integers(0, len(self.KINDS)))]
        colour = self.COLOURS[ci]
        speed = 12.0 * k
        n = 40 * k
        if kind == "ring":
            a = np.linspace(0, 2 * np.pi, n, endpoint=False) + self.rng.uniform(0, 1)
            s = np.full(n, 0.9 * speed)
        else:
            a = self.rng.uniform(0, 2 * np.pi, n)
            s = speed * np.sqrt(self.rng.uniform(0.05, 1.0, n))
        vx, vy = np.cos(a) * s * self.WIDE, np.sin(a) * s
        if kind == "willow":
            self._add(x, y, vx * 0.8, vy * 0.8, self.WILLOW, fade=2.4, drag=1.2, gravity=4.0 * k)
        elif kind == "crackle":
            self._add(x, y, vx, vy, (1.0, 0.9, 0.6), fade=1.4, drag=1.6, gravity=3.0 * k, crackle=True)
        elif kind == "double":
            # an outer shell in one colour and a smaller inner one in another
            m = len(self.COLOURS)
            other = self.COLOURS[(ci + 1 + int(self.rng.integers(0, m - 1))) % m]
            half = n // 2
            self._add(x, y, vx[:half], vy[:half], colour, fade=1.6, drag=1.5, gravity=3.0 * k)
            self._add(x, y, vx[half:] * 0.55, vy[half:] * 0.55, other, fade=1.6, drag=1.5, gravity=3.0 * k)
        else:
            self._add(x, y, vx, vy, colour, fade=1.6, drag=1.5, gravity=3.0 * k)
        self.flash = max(self.flash, 0.10)

    def render(self, t, dt):
        self.clock += dt
        for _ in range(self.rng.poisson(self.rate * dt)):
            self.launch()
        # never leave the sky empty for long
        self.quiet = 0.0 if (self.rockets or len(self.p)) else self.quiet + dt
        if self.quiet > 0.8:
            self.launch()
        if self.clock >= self.next_salvo:
            self.salvo(int(self.rng.integers(4, 7)))
            self.next_salvo = self.clock + float(self.rng.uniform(12, 20))
        while self.queue and self.queue[0] <= self.clock:
            self.queue.pop(0)
            self.launch()

        self.glow *= np.float32(np.exp(-dt * 5.0))
        flying = []
        for r in self.rockets:
            r[0] += r[2] * dt
            r[1] += r[3] * dt
            r[3] += self.g * dt
            if r[3] >= -0.5 * self.k:  # at the top of its climb
                self.burst(r[0], r[1], r[4])
            else:
                flying.append(r)
                _splat(self.glow, r[0], r[1], (1.0, 0.8, 0.45), 0.9)
        self.rockets = flying

        if len(self.p):
            p = self.p
            p[:, 2:4] *= 1.0 - np.minimum(p[:, 6:7] * dt, 0.9)  # air drag
            p[:, 3] += p[:, 7] * dt
            p[:, 0] += p[:, 2] * dt
            p[:, 1] += p[:, 3] * dt
            p[:, 4] -= dt / p[:, 5]
            keep = (p[:, 4] > 0) & (p[:, 1] < self.h + 1) & (p[:, 0] > -2) & (p[:, 0] < self.w + 2)
            self.p, self.col, self.crackle = p[keep], self.col[keep], self.crackle[keep]
            life = self.p[:, 4]
            amount = np.minimum(1.0, 1.6 * life ** 1.2)  # the anti-aliasing spreads each spark thin
            hot = np.clip((life - 0.85) / 0.15, 0, 1)[:, None]  # fresh sparks start white-hot
            col = self.col * (1 - hot) + hot
            crackling = self.crackle & (life < 0.6)
            if crackling.any():
                amount = np.where(crackling, (self.rng.random(len(life)) < 0.35).astype(np.float32), amount)
            _splat(self.glow, self.p[:, 0], self.p[:, 1], col, amount)

        f = self.glow.copy()
        if self.sky:
            f[:, :, 2] += 0.025 + 0.03 * np.linspace(0, 1, self.h, dtype=np.float32)[:, None]
            f[:, :, 0] += 0.006
        if self.flash > 0:
            f += np.float32(self.flash) * np.array([1.0, 0.9, 0.7], np.float32)
            self.flash = max(0.0, self.flash - dt * 0.8)
        return np.clip(f, 0, 1).astype(np.float32)


class NewYearCountdown(_Scene):
    """Counts down to midnight on New Year's Eve, then celebrates.

    Days before, it scrolls "3 SLEEPS TO 2027".  On New Year's Eve it is a clock
    counting down the hours, minutes and seconds; the last minute is a big
    number, and the last ten seconds pulse with a ring of sparks.  At midnight
    the sky fills with fireworks and HAPPY NEW YEAR scrolls past, all New
    Year's Day.  In the playlist it takes over the display two minutes before
    midnight and keeps it for a quarter of an hour after (see ``Show``)."""

    name = "nycountdown"
    label = "Countdown to midnight"
    CLOCK_COLOUR = np.array([1.0, 0.78, 0.30], np.float32)

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        self.fireworks = Fireworks(width, height, rng=self.rng, rate=1.8)
        self.twinkle = Twinkle(width, height, rng=self.rng, density=0.05)
        self.sparks = _Particles()
        self.scroll = None  # (text, bitmap, owner)
        self.scroll_x = float(width)
        self._second = None
        self._celebrating = False

    def reset(self) -> None:
        super().reset()
        self.fireworks.reset()
        self.sparks.clear()
        self.scroll_x = float(self.w)
        self._second = None
        self._celebrating = False

    def _scroll(self, f, text, dt, colours):
        """Scroll ``text`` across the middle, one colour per word."""
        if self.scroll is None or self.scroll[0] != text:
            bitmap, owner = render_line(text + "    ", self.h, 1)
            words = np.cumsum([c == " " for c in text + "    "])
            self.scroll = (text, bitmap, words[owner])
        _, bitmap, word = self.scroll
        self.scroll_x -= 18.0 * dt
        if self.scroll_x < -bitmap.shape[1]:
            self.scroll_x = float(self.w)
        cols = np.asarray(colours, np.float32)[word % len(colours)]
        _blit_bitmap(f, bitmap, int(round(self.scroll_x)), (self.h - bitmap.shape[0]) // 2, cols)

    def _centred(self, f, text, colour, dim_colons=False):
        bitmap, owner = _fit_bitmap(text, self.w, self.h)
        colour = np.asarray(colour, np.float32)
        cols = np.broadcast_to(colour, (bitmap.shape[1], 3)).copy()
        if dim_colons:
            cols[np.array([text[i] == ":" for i in owner], bool)] *= 0.25
        x = (self.w - bitmap.shape[1]) // 2
        y = (self.h - bitmap.shape[0]) // 2
        _blit_bitmap(f, bitmap, x, y, cols)
        return x + bitmap.shape[1] / 2, y + bitmap.shape[0] / 2

    def render(self, t, dt):
        self.clock += dt
        n = now()
        midnight = _dt.datetime(n.year + 1, 1, 1)
        if n.month == 1 and n.day == 1:
            return self._celebrate(t, dt, n.year)
        self._celebrating = False
        left = (midnight - n).total_seconds()
        secs = int(np.ceil(left))
        frac = secs - left  # 0 at the start of each second, up to 1 at its end
        f = self.twinkle.render(t, dt) * 0.25
        if secs <= 60:
            # the last minute: one big number, pulsing on every second
            hue = (secs * 0.13) % 1.0
            colour = hsv_to_rgb(hue, 0.55 if secs > 10 else 0.85, 1.0)
            level = 1.0 - (0.6 if secs <= 10 else 0.3) * frac
            cx, cy = self._centred(f, str(secs), colour * level)
            if secs <= 10 and secs != self._second:
                self._ring(cx, cy, colour)
            self._second = secs
        elif left < 24 * 3600:
            h_, rem = divmod(secs, 3600)
            m_, s_ = divmod(rem, 60)
            text = f"{h_}:{m_:02d}:{s_:02d}" if h_ else f"{m_}:{s_:02d}"
            self._centred(f, text, self.CLOCK_COLOUR, dim_colons=frac > 0.5)
        else:
            days = (midnight.date() - n.date()).days
            sleeps = "1 SLEEP" if days == 1 else f"{days} SLEEPS"
            self._scroll(f, f"{sleeps} TO {midnight.year}", dt, [self.CLOCK_COLOUR, WHITE, self.CLOCK_COLOUR, GOLD])
        self.sparks.step_and_draw(f, dt, fade=0.7, gravity=4.0 * self.k)
        return np.clip(f, 0, 1)

    def _ring(self, cx, cy, colour):
        n = 28 * self.k
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        s = 16.0 * self.k
        for ang in a:
            self.sparks.add(cx, cy, np.cos(ang) * s * 1.8, np.sin(ang) * s, colour)

    def _celebrate(self, t, dt, year):
        if not self._celebrating:
            self._celebrating = True
            self.scroll_x = float(self.w)
            self.fireworks.salvo(8, spread=1.5)  # midnight!
        f = self.fireworks.render(t, dt) * 0.85
        colours = [GOLD, WHITE, np.array([1.0, 0.35, 0.7], np.float32), hsv_to_rgb(t * 0.3, 0.7, 1.0)]
        self._scroll(f, f"HAPPY NEW YEAR {year}", dt, colours)
        return np.clip(f, 0, 1)


class Rollover(_Scene):
    """The year ticks over like a mileometer: 2026 rolls up to 2027, then the new
    year flashes in rainbow colours in a burst of sparks."""

    name = "rollover"
    label = "New year rollover"
    HOLD, ROLL, CHEER, FADE = 1.8, 0.9, 4.5, 0.6

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        self.sparks = _Particles()
        self.twinkle = Twinkle(width, height, rng=self.rng, density=0.04)
        s = max(1, height // 7)
        while s > 1 and 4 * 6 * s - s > width:
            s -= 1
        self.s = s
        self.gh = 7 * s
        self.pitch = 6 * s
        self.x0 = (width - (4 * self.pitch - s)) // 2
        self.y0 = (height - self.gh) // 2
        self.glyphs = {d: render_text(d, scale=s)[0][:, : 5 * s] for d in "0123456789"}
        self._setup()

    @property
    def cycle(self):
        return self.HOLD + self.ROLL + self.CHEER + self.FADE

    def reset(self) -> None:
        super().reset()
        self._setup()

    def _setup(self):
        old, new = new_year_years()
        self.old, self.new = f"{old % 10000:04d}", f"{new % 10000:04d}"
        self.burst = False
        self.sparks.clear()
        self.number = int(self.clock // self.cycle)

    def render(self, t, dt):
        self.clock += dt
        if int(self.clock // self.cycle) != self.number:
            self._setup()
        local = self.clock % self.cycle
        f = self.twinkle.render(t, dt) * 0.25
        u = float(np.clip((local - self.HOLD) / self.ROLL, 0, 1))
        u = u * u * (3 - 2 * u)  # ease in and out
        done = local >= self.HOLD + self.ROLL
        step = self.gh + self.s  # the old and new digits sit one above the other on the drum
        window = (self.y0, self.y0 + self.gh)
        for i, (a, b) in enumerate(zip(self.old, self.new)):
            x = self.x0 + i * self.pitch
            colour = hsv_to_rgb(local * 0.4 + i * 0.25, 0.75, 1.0) if done else WHITE * 0.85
            if a == b or u <= 0:
                _blit_bitmap(f, self.glyphs[a], x, self.y0, colour)
            elif u >= 1:
                _blit_bitmap(f, self.glyphs[b], x, self.y0, colour)
            else:
                _blit_bitmap(f, self.glyphs[a], x, self.y0 - int(round(u * step)), colour, rows=window)
                _blit_bitmap(f, self.glyphs[b], x, self.y0 + int(round((1 - u) * step)), colour, rows=window)
        if done and not self.burst:
            self.burst = True
            k = self.k
            for i, (a, b) in enumerate(zip(self.old, self.new)):
                if a == b:
                    continue
                cx, cy = self.x0 + i * self.pitch + 2.5 * self.s, self.y0 + self.gh / 2
                n = 40 * k
                ang = self.rng.uniform(0, 2 * np.pi, n)
                sp = self.rng.uniform(6, 20, n) * k
                cols = Fireworks.COLOURS[self.rng.integers(0, len(Fireworks.COLOURS), n)]
                for an, s_, c in zip(ang, sp, cols):
                    self.sparks.add(cx, cy, np.cos(an) * s_ * 1.6, np.sin(an) * s_ - 4 * k, c)
        if done:
            flash = max(0.0, 1 - (local - self.HOLD - self.ROLL) / 0.3)
            f += np.float32(0.25 * flash) * np.array([1.0, 0.9, 0.7], np.float32)
        self.sparks.step_and_draw(f, dt, fade=1.3, gravity=10.0 * self.k)
        if local > self.cycle - self.FADE:
            f *= max(0.0, (self.cycle - local) / self.FADE)
        return np.clip(f, 0, 1)


class Champagne(_Scene):
    """A bottle of fizz is shaken until the cork goes POP! and flies off, foam
    sprays out, bubbles rise and CHEERS! comes up beside it."""

    name = "champagne"
    label = "Champagne"
    SHAKE, SPRAY, CHEERS, FADE = 1.8, 1.4, 4.2, 0.6
    FOAM = np.array([(1.0, 1.0, 0.95), (1.0, 0.92, 0.6), (1.0, 0.85, 0.45)], np.float32)
    BUBBLE = np.array([0.75, 0.65, 0.32], np.float32)

    def __init__(self, width, height, rng=None):
        super().__init__(width, height, rng)
        k = self.k
        # the text uses the scene's own font size; the bottle shrinks until CHEERS! fits beside it
        for kb in range(k, 0, -1):
            bw = _W(BOTTLE, kb)
            bx = min(k, max(0, width - bw))
            room = width - (bx + bw) - 1
            self.cheers = _fit_phrase(["CHEERS!", "CHEERS"], room, k)
            if self.cheers is not None:
                break
        self.kb = kb
        self.bw, self.bh = bw, _H(BOTTLE, kb)
        self.bx = bx
        self.by = max(0, (height - self.bh) // 2)
        self.mouth = (self.bx + self.bw, self.by + BOTTLE_NECK_ROW * kb)
        self.pop = _fit_phrase(["POP!", "POP"], room, k)
        self.bg = self.blank()
        self.bg[:, :, 0] = 0.025
        self.bg[:, :, 1] = 0.012
        self.bg[:, :, 2] = 0.03
        self.foam = _Particles()
        self.bubbles = _Particles()
        self._new_round()

    @property
    def cycle(self):
        return self.SHAKE + self.SPRAY + self.CHEERS + self.FADE

    def reset(self) -> None:
        super().reset()
        self._new_round()

    def _new_round(self):
        self.cork = None  # [x, y, vx, vy] once it has popped
        self.foam.clear()
        self.bubbles.clear()
        self.number = int(self.clock // self.cycle)

    def _text_x(self, text):
        if text is None:
            return 0
        room_x = self.mouth[0] + 1
        return room_x + max(0, self.w - room_x - text[1].shape[1] + self.k) // 2

    def render(self, t, dt):
        self.clock += dt
        if int(self.clock // self.cycle) != self.number:
            self._new_round()
        k, h, w = self.k, self.h, self.w
        local = self.clock % self.cycle
        f = self.bg.copy()
        mx, my = self.mouth
        if local < self.SHAKE:
            # shaken harder and harder
            s = local / self.SHAKE
            dx = int(self.rng.integers(-1, 2)) * k if self.rng.random() < s else 0
            dy = int(self.rng.integers(-1, 2)) if s > 0.6 and self.rng.random() < s * 0.5 else 0
            _B(BOTTLE, f, self.bx + dx, self.by + dy, self.kb)
            _B(CORK, f, mx + dx, my + dy, self.kb)
            if s > 0.6 and self.rng.random() < 6 * dt:  # a little fizz leaks out round the cork
                self.foam.add(mx + 2 * k, my + k, self.rng.uniform(2, 6) * k, self.rng.uniform(-3, 1) * k, self.FOAM[0])
        else:
            since = local - self.SHAKE
            if self.cork is None:
                self.cork = [float(mx), float(my), 42.0 * k, -7.0 * k]
            c = self.cork
            c[0] += c[2] * dt
            c[1] += c[3] * dt
            c[3] += 20.0 * k * dt
            recoil = -k if since < 0.15 else 0
            if since > 0.3 and self.rng.random() < 12 * k * dt:
                bx = self.rng.uniform(min(mx, w - 1), w)
                self.bubbles.add(bx, h - 0.5, self.rng.uniform(-0.6, 0.6), -self.rng.uniform(2.5, 5.5) * k, self.BUBBLE)
            self.bubbles.step_and_draw(f, dt, fade=2.5)
            if since < 0.6:
                colour = WHITE if int(since * 14) % 2 else GOLD
                _draw_text(f, self.pop, self._text_x(self.pop), (h - _phrase_h(self.pop)) // 2, colour)
            elif since > self.SPRAY * 0.7:
                fade_in = min(1.0, (since - self.SPRAY * 0.7) / 0.4)
                glint = 0.85 + 0.15 * np.sin(self.clock * 5)
                _draw_text(f, self.cheers, self._text_x(self.cheers), (h - _phrase_h(self.cheers)) // 2,
                           GOLD * fade_in * glint)
            _B(BOTTLE, f, self.bx + recoil, self.by, self.kb)
            _B(CORK, f, int(round(c[0])), int(round(c[1])), self.kb)
            if since < self.SPRAY:
                strength = 1.0 - since / self.SPRAY
                for _ in range(self.rng.poisson(110 * k * strength * dt + 0.5 * strength)):
                    col = self.FOAM[int(self.rng.integers(0, len(self.FOAM)))]
                    self.foam.add(mx + recoil, my + self.rng.uniform(0, 2 * k), self.rng.uniform(16, 42) * k,
                                  self.rng.uniform(-9, 3) * k, col)
            if since < 0.12:  # the flash of the pop
                f += np.float32(0.15) * np.array([1.0, 0.95, 0.8], np.float32)
        self.foam.step_and_draw(f, dt, fade=0.9, gravity=26.0 * k)
        if local > self.cycle - self.FADE:
            f *= max(0.0, (self.cycle - local) / self.FADE)
        return np.clip(f, 0, 1)


def _phrase_h(text):
    return 0 if text is None else text[1].shape[0]


NEW_YEAR_GREETINGS = [
    "HAPPY NEW YEAR",
    "BONNE ANNEE",
    "FELIZ ANO NUEVO",
    "FROHES NEUES JAHR",
    "ATHBHLIAIN FAOI MHAISE",
    "BUON ANNO",
    "BLWYDDYN NEWYDD DDA",
    "GOTT NYTT AR",
    "GELUKKIG NIEUWJAAR",
    "FELIZ ANO NOVO",
    "HYVAA UUTTA VUOTTA",
    "SZCZESLIWEGO NOWEGO ROKU",
    "BLIADHNA MHATH UR",
    "HAUOLI MAKAHIKI HOU",
    "AKEMASHITE OMEDETO",
]
# proper spellings for the 16-row font (the 5x7 font has no accents)
NEW_YEAR_GREETINGS_TALL = {
    "BONNE ANNEE": "Bonne année",
    "FELIZ ANO NUEVO": "Feliz Año Nuevo",
    "ATHBHLIAIN FAOI MHAISE": "Athbhliain faoi mhaise",
    "GOTT NYTT AR": "Gott nytt år",
    "HYVAA UUTTA VUOTTA": "Hyvää uutta vuotta",
    "SZCZESLIWEGO NOWEGO ROKU": "Szczęśliwego Nowego Roku",
    "BLIADHNA MHATH UR": "Bliadhna Mhath Ùr",
    "AKEMASHITE OMEDETO": "Akemashite omedeto",
}


class NewYearGreetings(Greetings):
    """Happy New Year in many languages, over a sprinkle of glitter."""

    name = "nygreetings"
    label = "Happy New Year in many languages"
    COLOURS = [GOLD, WHITE, np.array([1.0, 0.35, 0.7], np.float32), np.array([0.1, 0.9, 1.0], np.float32),
               np.array([0.75, 0.25, 1.0], np.float32)]
    PHRASES = NEW_YEAR_GREETINGS
    PHRASES_TALL = NEW_YEAR_GREETINGS_TALL

    def __init__(self, width, height, rng=None, speed=20.0, scale=None):
        super().__init__(width, height, rng, speed=speed, scale=scale)
        self.snow = Twinkle(width, height, rng=self.rng, density=0.06)  # glitter, not snow


class TestPattern(Effect):
    """Corner markers plus a scanning pixel: use it to check orientation.

    Red = top-left, green = top-right, blue = bottom-left, white = bottom-right,
    and a yellow pixel sweeps left to right, row by row, from the top-left.
    """

    name = "test"
    label = "Orientation test"

    def render(self, t, dt):
        f = self.blank()
        f[0, 0] = RED
        f[0, self.w - 1] = GREEN
        f[self.h - 1, 0] = BLUE
        f[self.h - 1, self.w - 1] = WHITE
        y, x = divmod(int(t * 12) % (self.w * self.h), self.w)
        f[y, x] = (1.0, 1.0, 0.0)
        return f


EFFECTS = [
    Tree, Sleigh, SantaWave, Elves, Snowmen, Presents, BigFlakes, SnowballFight, SnowballRoll, SpinTree, SpinStar, Village, Fireplace, Rink, Greetings, Pudding, Chimney, StopHere, Chase, Baubles, Snow, Scroller, Twinkle, Candy, Eyes, NaughtyNice, Cracker, Countdown,
    Fireworks, NewYearCountdown, Rollover, Champagne, NewYearGreetings,
    Rainbow, TestPattern,
]
