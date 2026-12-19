"""The show: a set of effects, an automatic playlist and cross-fades."""
from __future__ import annotations

import threading

import numpy as np

from .effects import EFFECTS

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


class Show:
    FADE = 0.8  # seconds of cross-fade between effects

    def __init__(self, width, height, playlist=None, start=None, text=None, seed=None):
        self.width = width
        self.height = height
        self.effects = {}
        for i, cls in enumerate(EFFECTS):
            rng = np.random.default_rng(None if seed is None else seed + i)
            self.effects[cls.name] = cls(width, height, rng=rng)
        self.playlist = [
            (n, float(s)) for n, s in (playlist or DEFAULT_PLAYLIST) if n in self.effects
        ]
        if not self.playlist:
            raise ValueError("playlist has no known effects")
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
            if self.auto:
                self._elapsed += dt
                if self._elapsed >= self.playlist[self._idx][1]:
                    self._idx = (self._idx + 1) % len(self.playlist)
                    self._switch(self.playlist[self._idx][0])
            return np.asarray(frame, dtype=np.float32)
