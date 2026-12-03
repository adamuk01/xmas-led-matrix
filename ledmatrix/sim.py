"""Browser simulator and control page, served with the standard library only.

Frames reach the browser as Server-Sent Events (base64 RGB bytes).  The same
page controls the show through a small JSON API.
"""
from __future__ import annotations

import base64
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

WEB_DIR = Path(__file__).parent / "web"
MAX_BODY = 4096


class FrameHub:
    """Holds the newest frame and wakes up every connected browser."""

    def __init__(self):
        self._cond = threading.Condition()
        self._seq = 0
        self._payload = b""

    def publish(self, rgb: np.ndarray) -> None:
        payload = base64.b64encode(np.ascontiguousarray(rgb, dtype=np.uint8).tobytes())
        with self._cond:
            self._seq += 1
            self._payload = payload
            self._cond.notify_all()

    def wait(self, last_seq: int, timeout: float):
        with self._cond:
            self._cond.wait_for(lambda: self._seq != last_seq, timeout)
            return self._seq, self._payload


class SimOutput:
    """Output adaptor so the simulator looks like any other output."""

    def __init__(self, hub: FrameHub):
        self.hub = hub

    def send(self, rgb: np.ndarray) -> None:
        self.hub.publish(rgb)

    def close(self) -> None:
        pass


def _make_handler(controller, hub, stop_event, index_html):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ledmatrix"

        def log_message(self, fmt, *args):  # keep the console quiet
            log.debug("%s - %s", self.address_string(), fmt % args)

        def _send(self, code, body, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj).encode())

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send(200, index_html, "text/html; charset=utf-8")
            elif path == "/api/state":
                self._json(200, controller.state())
            elif path == "/stream":
                self._stream()
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if path != "/api/set":
                self._json(404, {"error": "not found"})
                return
            # Requiring JSON also stops other websites POSTing here from a
            # browser (that would need a CORS preflight, which we don't answer).
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                self._json(415, {"error": "send Content-Type: application/json"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if not 0 < length <= MAX_BODY:
                self._json(400, {"error": "bad request body"})
                return
            try:
                controller.apply(json.loads(self.rfile.read(length)))
            except (ValueError, json.JSONDecodeError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(200, controller.state())

        def _stream(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            last = -1
            try:
                while not stop_event.is_set():
                    seq, payload = hub.wait(last, 5.0)
                    if seq == last:
                        self.wfile.write(b": keepalive\n\n")
                    elif payload:
                        self.wfile.write(b"data: " + payload + b"\n\n")
                    self.wfile.flush()
                    last = seq
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

    return Handler


class SimServer:
    def __init__(self, controller, hub, host="127.0.0.1", port=8080):
        self.stop_event = threading.Event()
        html = (WEB_DIR / "index.html").read_bytes()
        handler = _make_handler(controller, hub, self.stop_event, html)
        self.httpd = ThreadingHTTPServer((host, port), handler)
        self.httpd.daemon_threads = True
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return self.httpd.server_address[1]

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.httpd.shutdown()
        self.httpd.server_close()
