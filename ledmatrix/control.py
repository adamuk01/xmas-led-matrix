"""Shared state and the small control API used by the web page and the CLI."""
from __future__ import annotations

import threading

import numpy as np

from .show import THEMES


class Controller:
    MAX_TEXT = 120

    def __init__(self, show, layout, fps=30.0, brightness=0.5, wled=None):
        self.show = show
        self.layout = layout
        self.fps = fps
        self.wled = wled
        self._brightness = min(1.0, max(0.0, float(brightness)))
        self._power = True
        self._listeners = []
        self._lock = threading.Lock()

    @property
    def brightness(self):
        return self._brightness

    @property
    def power(self):
        return self._power

    def add_power_listener(self, fn):
        self._listeners.append(fn)

    def set_power(self, on: bool) -> None:
        with self._lock:
            changed = on != self._power
            self._power = on
        if changed:
            for fn in self._listeners:
                fn(on)

    def apply(self, data) -> None:
        """Apply a settings dict.  Raises ValueError for anything invalid."""
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        if "effect" in data:
            name = data["effect"]
            if not isinstance(name, str) or name not in self.show.effects:
                raise ValueError(f"unknown effect {name!r}")
        if "theme" in data and data["theme"] not in THEMES:
            raise ValueError(f"theme must be one of {', '.join(THEMES)}")
        if "auto" in data and not isinstance(data["auto"], bool):
            raise ValueError("auto must be true or false")
        if "power" in data and not isinstance(data["power"], bool):
            raise ValueError("power must be true or false")
        if "brightness" in data:
            b = data["brightness"]
            if isinstance(b, bool) or not isinstance(b, (int, float)) or not 0.0 <= b <= 1.0:
                raise ValueError("brightness must be a number from 0 to 1")
        if "text" in data:
            if not isinstance(data["text"], str):
                raise ValueError("text must be a string")
            if not data["text"].strip():
                raise ValueError("text must not be empty")
            if len(data["text"]) > self.MAX_TEXT:
                raise ValueError(f"text is limited to {self.MAX_TEXT} characters")

        if "theme" in data:
            self.show.set_theme(data["theme"])
        if "effect" in data:
            self.show.select(data["effect"], auto=False)
        if "text" in data:
            self.show.set_text(data["text"].strip())
        if "auto" in data:
            self.show.set_auto(data["auto"])
        if "brightness" in data:
            self._brightness = float(data["brightness"])
        if "power" in data:
            self.set_power(data["power"])

    def to_output(self, frame: np.ndarray) -> np.ndarray:
        """Float frame (0..1) -> uint8 frame with brightness and power applied."""
        if not self._power:
            return np.zeros(frame.shape, np.uint8)
        scaled = np.clip(frame, 0.0, 1.0) * (self._brightness * 255.0) + 0.5
        return scaled.astype(np.uint8)

    def state(self) -> dict:
        return {
            "width": self.layout.width,
            "height": self.layout.height,
            "effects": [{"name": n, "label": l} for n, l in self.show.names],
            "current": self.show.current,
            "auto": self.show.auto,
            "theme": self.show.theme,
            "playing": self.show.playing,
            "brightness": self._brightness,
            "power": self._power,
            "text": self.show.effects["text"].text,
            "fps": self.fps,
            "wled": self.wled,
        }
