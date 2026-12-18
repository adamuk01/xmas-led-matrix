"""Outputs: stream frames to a WLED controller over DDP."""
from __future__ import annotations

import json
import logging
import socket
import struct
import urllib.request

import numpy as np

log = logging.getLogger(__name__)

DDP_PORT = 4048
DDP_CHUNK = 1440  # bytes of pixel data per packet (480 RGB pixels)


def wled_json(ip: str, payload: dict, timeout: float = 1.5) -> bool:
    """POST to WLED's JSON API.  Returns False (and logs) on any failure."""
    req = urllib.request.Request(
        f"http://{ip}/json/state",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
        return True
    except Exception as exc:  # noqa: BLE001 - network errors are non-fatal here
        log.warning("WLED JSON call to %s failed: %s", ip, exc)
        return False


class DDPOutput:
    """Sends each frame to WLED as DDP packets over UDP (port 4048).

    ``mode="logical"`` sends row-major pixels and lets WLED's 2D matrix
    settings do the wiring.  ``mode="physical"`` reorders pixels into wiring
    order using the Layout.  ``gamma`` is applied here because WLED does not
    gamma-correct realtime data by default.
    """

    def __init__(self, ip, layout, mode="logical", gamma=2.2, port=DDP_PORT, json_control=True):
        if mode not in ("logical", "physical"):
            raise ValueError("mode must be 'logical' or 'physical'")
        self.ip = ip
        self.addr = (ip, port)
        self.json_control = json_control
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.seq = 0
        self.lut = np.round(255.0 * (np.arange(256) / 255.0) ** gamma).astype(np.uint8)
        self.order = layout.physical_index_map().ravel() if mode == "physical" else None

    def _wire_order(self, rgb: np.ndarray) -> np.ndarray:
        flat = rgb.reshape(-1, 3)
        if self.order is None:
            return flat
        out = np.empty_like(flat)
        out[self.order] = flat
        return out

    def send(self, rgb: np.ndarray) -> None:
        data = self.lut[self._wire_order(rgb)].tobytes()
        # Sequence number 0 means "not used" in DDP.  WLED's out-of-sequence filter
        # skips it, so no frame can be dropped as a "late packet".
        self.seq = 0
        total = len(data)
        for off in range(0, total, DDP_CHUNK):
            part = data[off : off + DDP_CHUNK]
            push = 0x01 if off + DDP_CHUNK >= total else 0x00
            header = struct.pack("!BBBBIH", 0x40 | push, self.seq, 0x00, 0x01, off, len(part))
            try:
                self.sock.sendto(header + part, self.addr)
            except OSError as exc:
                log.warning("DDP send failed: %s", exc)
                return

    def set_power(self, on: bool) -> None:
        if self.json_control:
            wled_json(self.ip, {"on": bool(on)})

    def close(self) -> None:
        self.sock.close()
