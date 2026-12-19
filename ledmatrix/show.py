"""The show: a set of effects, an automatic playlist and cross-fades."""
from __future__ import annotations

import threading

import numpy as np

from .effects import EFFECTS, is_new_year_season, midnight_window, now

DEFAULT_PLAYLIST = [
    ("tree", 14),
    ("sleigh", 16),
    ("text", 16),
    ("snowmen", 12),
    ("pudding", 18),
    ("twinkle", 10),
    ("presents", 14),
    ("santa", 10),
    ("chimney", 16),
    ("stophere", 16),
    ("flakes", 12),
    ("snowballs", 16),
    ("baubles", 16),
    ("elves", 14),
    ("rink", 16),
    ("chase", 18),
    ("greetings", 30),
    ("snow", 8),
    ("candy", 12),
    ("eyes", 20),
    ("meter", 16),
    ("cracker", 18),
    ("countdown", 18),
]

# From the day after Boxing Day to New Year's Day (with --theme auto, the default).
NEW_YEAR_PLAYLIST = [
    ("fireworks", 20),
    ("nycountdown", 16),
    ("champagne", 14),
    ("nygreetings", 30),
    ("rollover", 12),
    ("twinkle", 10),
    ("fireworks", 20),
    ("text", 16),
    ("cracker", 18),
    ("eyes", 20),
]

PLAYLISTS = {"christmas": DEFAULT_PLAYLIST, "newyear": NEW_YEAR_PLAYLIST}
THEMES = ("auto",) + tuple(PLAYLISTS)
THEME_TEXT = {"christmas": "MERRY CHRISTMAS", "newyear": "HAPPY NEW YEAR"}


def theme_for(day) -> str:
    """The playlist the "auto" theme plays on ``day``."""
    return "newyear" if is_new_year_season(day) else "christmas"


class Show:
    FADE = 0.8  # seconds of cross-fade between effects

    def __init__(self, width, height, playlist=None, start=None, text=None, seed=None, theme="auto"):
        self.width = width
        self.height = height
        self.effects = {}
        for i, cls in enumerate(EFFECTS):
            rng = np.random.default_rng(None if seed is None else seed + i)
            self.effects[cls.name] = cls(width, height, rng=rng)
        if theme not in THEMES:
            raise ValueError(f"unknown theme {theme!r} (choose from {', '.join(THEMES)})")
        self._custom_playlist = playlist
        self._custom_text = bool(text)
        self.theme = theme
        self.playing = None  # the theme whose playlist is loaded (None for a custom playlist)
        self._load_playlist()
        if start is not None and start not in self.effects:
            raise ValueError(f"unknown effect {start!r}")
        self._lock = threading.RLock()
        self.auto = start is None
        self._idx = 0
        self.current = start or self.playlist[0][0]
        self._elapsed = 0.0
        self._prev = None
        self._fade = 1.0
        if text:
            self.effects["text"].set_text(text)
        self.effects[self.current].reset()

    def _load_playlist(self) -> bool:
        """(Re)load the playlist for the theme.  Returns True if it changed."""
        if self._custom_playlist:
            playing, source = None, self._custom_playlist
        else:
            playing = self.theme if self.theme != "auto" else theme_for(now().date())
            source = PLAYLISTS[playing]
        playlist = [(n, float(s)) for n, s in source if n in self.effects]
        if not playlist:
            raise ValueError("playlist has no known effects")
        changed = playlist != getattr(self, "playlist", None)
        self.playlist, self.playing = playlist, playing
        if playing and not self._custom_text and self.effects["text"].text != THEME_TEXT[playing]:
            self.effects["text"].set_text(THEME_TEXT[playing])
        return changed

    def set_theme(self, theme):
        """Switch to the Christmas or New Year playlist, or "auto" to go by the date."""
        if theme not in THEMES:
            raise ValueError(f"unknown theme {theme!r}")
        with self._lock:
            self.theme = theme
            self._custom_playlist = None
            self._load_playlist()
            self._idx = 0
            if self.auto:
                self._switch(self.playlist[0][0])

    @property
    def names(self):
        return [(c.name, c.label) for c in EFFECTS]

    def _switch(self, name):
        if name != self.current:
            self._prev = self.current
            self._fade = 0.0
            self.current = name
        self.effects[name].reset()
        self._elapsed = 0.0

    def select(self, name, auto=False):
        with self._lock:
            if name not in self.effects:
                raise KeyError(name)
            self._switch(name)
            self.auto = auto
            for i, (n, _) in enumerate(self.playlist):
                if n == name:
                    self._idx = i
                    break

    def set_auto(self, on):
        with self._lock:
            self.auto = bool(on)
            self._elapsed = 0.0

    def set_text(self, text):
        with self._lock:
            self._custom_text = True
            self.effects["text"].set_text(text)
            self.select("text")

    def render(self, t, dt):
        with self._lock:
            cur = self.effects[self.current].render(t, dt)
            frame = cur
            if self._prev is not None:
                old = self.effects[self._prev].render(t, dt)
                self._fade = min(1.0, self._fade + dt / self.FADE)
                frame = old * (1.0 - self._fade) + cur * self._fade
                if self._fade >= 1.0:
                    self._prev = None
            if self.auto and self.playing == "newyear" and midnight_window():
                # New Year's Eve: the countdown holds the display through midnight
                if self.current != "nycountdown":
                    self._switch("nycountdown")
                self._elapsed = 0.0
            elif self.auto:
                self._elapsed += dt
                if self._elapsed >= self.playlist[self._idx][1]:
                    self._idx = (self._idx + 1) % len(self.playlist)
                    if self._idx == 0 and self.theme == "auto":
                        self._load_playlist()  # going round again: check the date
                    self._switch(self.playlist[self._idx][0])
            return np.asarray(frame, dtype=np.float32)
