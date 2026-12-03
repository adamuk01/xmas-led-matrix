"""Render a show to an animated GIF (needs Pillow) - handy on a VM with no browser."""
from __future__ import annotations

import numpy as np


def _dot_mask(size: int) -> np.ndarray:
    c = (size - 1) / 2.0
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.hypot(xx - c, yy - c) / (size * 0.44)
    return np.clip(1.5 - d * 1.5, 0.0, 1.0).astype(np.float32)


def render_frames(show, seconds, fps, scale=14, brightness=1.0):
    """Step the show in fixed time steps and return big RGB frames (uint8)."""
    mask = _dot_mask(scale)[None, :, None, :, None]
    bg = np.array([12, 13, 18], np.float32)
    frames = []
    dt = 1.0 / fps
    t = 0.0
    for _ in range(int(seconds * fps)):
        f = np.clip(show.render(t, dt) * brightness, 0, 1) * 255.0
        t += dt
        h, w, _ = f.shape
        big = f[:, None, :, None, :] * mask  # (h, s, w, s, 3)
        big = big.reshape(h * scale, w * scale, 3)
        full = np.broadcast_to(bg, big.shape) + big * (1 - bg / 255.0)
        frames.append(np.clip(full, 0, 255).astype(np.uint8))
    return frames


def save_gif(show, path, seconds=20, fps=15, scale=14, brightness=1.0):
    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("GIF preview needs Pillow:  pip install pillow") from exc
    frames = render_frames(show, seconds, fps, scale, brightness)
    images = [Image.fromarray(fr) for fr in frames]
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=int(1000 / fps),
        loop=0,
        optimize=False,
    )
    return len(images)
