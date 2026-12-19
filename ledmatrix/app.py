"""Command line entry point:  python -m ledmatrix --help"""
from __future__ import annotations

import argparse
import datetime
import logging
import signal
import threading
import time

import numpy as np

from .control import Controller
from .layout import STARTS, WIRINGS, Layout
from .outputs import DDPOutput
from .show import THEMES, Show
from .sim import FrameHub, SimOutput, SimServer

log = logging.getLogger("ledmatrix")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ledmatrix",
        description="Christmas and New Year LED matrix: browser simulator and DDP streaming to WLED.",
    )
    p.add_argument("--wled", metavar="IP", help="stream frames to this WLED controller (DDP)")
    p.add_argument("--no-sim", action="store_true", help="don't start the web simulator/control page")
    p.add_argument("--host", default="127.0.0.1", help="address for the web page (use 0.0.0.0 for LAN access)")
    p.add_argument("--port", type=int, default=8080, help="port for the web page")
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--brightness", type=float, default=0.5, help="0..1 (default 0.5)")
    p.add_argument("--gamma", type=float, default=2.2, help="gamma applied to WLED output (1.0 = off)")
    p.add_argument("--effect", help="run just this effect instead of the playlist")
    p.add_argument("--text", help="message for the scrolling text effect")
    p.add_argument("--theme", choices=THEMES, default="auto",
                   help="playlist: christmas, newyear, or auto (default: New Year from 27 December "
                        "to 1 January, Christmas the rest of the time)")
    p.add_argument("--pretend-time", metavar="'YYYY-MM-DD HH:MM:SS'",
                   help="run the clock-driven scenes as if it were this time, to try the midnight "
                        "countdown early, e.g. '2026-12-31 23:59:30'")
    p.add_argument("--list", action="store_true", help="list effects and exit")
    p.add_argument("--seed", type=int, help="random seed (repeatable animations)")
    p.add_argument("-v", "--verbose", action="store_true")

    g = p.add_argument_group("matrix size and wiring")
    g.add_argument("--width", type=int, default=64)
    g.add_argument("--height", type=int, default=8)
    g.add_argument("--physical", action="store_true",
                   help="send pixels in wiring order (WLED left as a plain 1D strip)")
    g.add_argument("--panel-height", type=int, default=8)
    g.add_argument("--wiring", choices=WIRINGS, default="columns")
    g.add_argument("--start", default="tl",
                   help="corner where LED 0 sits: tl, tr, bl or br; for stacked panels a comma list "
                        "sets each panel row, top to bottom (for example br,bl)")
    g.add_argument("--no-serpentine", action="store_true")
    g.add_argument("--rotate-odd-panels", action="store_true",
                   help="stacked panels only: every second panel is mounted rotated 180 degrees")
    g.add_argument("--bottom-first", action="store_true",
                   help="stacked panels only: the first LEDs (first output) feed the bottom row of panels")
    g.add_argument("--scale", type=int, default=None,
                   help="size of the sprites in scenes (default: height / 8; use 1 for small, full-width scenes)")
    g.add_argument("--no-wled-control", action="store_true",
                   help="don't call WLED's JSON API for power on/off")

    q = p.add_argument_group("preview")
    q.add_argument("--gif", metavar="FILE", help="render an animated GIF and exit (needs Pillow)")
    q.add_argument("--seconds", type=float, default=20.0, help="GIF length")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.pretend_time:
        from . import effects

        try:
            effects.set_pretend_time(datetime.datetime.fromisoformat(args.pretend_time))
        except ValueError:
            build_parser().error("--pretend-time wants a date and time like '2026-12-31 23:59:30'")
    if args.scale:
        from . import effects

        effects._Scene.SCALE = args.scale
    try:
        layout = Layout(
            width=args.width,
            height=args.height,
            panel_height=args.panel_height,
            wiring=args.wiring,
            serpentine=not args.no_serpentine,
            start=args.start,
            rotate_odd_panels=args.rotate_odd_panels,
            bottom_first=args.bottom_first,
        )
        show = Show(layout.width, layout.height, start=args.effect, text=args.text, seed=args.seed, theme=args.theme)
    except ValueError as exc:
        build_parser().error(str(exc))

    if args.list:
        for name, label in show.names:
            print(f"{name:10s} {label}")
        return 0

    if args.gif:
        from .preview import save_gif

        n = save_gif(show, args.gif, seconds=args.seconds, fps=15)
        print(f"wrote {args.gif} ({n} frames)")
        return 0

    if args.no_sim and not args.wled:
        build_parser().error("nothing to do: use --wled IP and/or leave the simulator on")
    if not 0.0 <= args.brightness <= 1.0:
        build_parser().error("--brightness must be between 0 and 1")

    ctrl = Controller(show, layout, fps=args.fps, brightness=args.brightness, wled=args.wled)
    outputs = []
    server = None

    if not args.no_sim:
        hub = FrameHub()
        outputs.append(SimOutput(hub))
        server = SimServer(ctrl, hub, host=args.host, port=args.port)
        server.start()
        log.info("simulator and controls: http://%s:%d/", args.host if args.host != "0.0.0.0" else "<this-machine>", server.port)

    ddp = None
    if args.wled:
        ddp = DDPOutput(
            args.wled,
            layout,
            mode="physical" if args.physical else "logical",
            gamma=args.gamma,
            json_control=not args.no_wled_control,
        )
        outputs.append(ddp)
        ctrl.add_power_listener(ddp.set_power)
        ddp.set_power(True)
        log.info("streaming to WLED at %s (%s order, gamma %.1f)", args.wled, "physical" if args.physical else "logical", args.gamma)

    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *_: stop.set())
        except ValueError:  # not in the main thread
            pass

    period = 1.0 / max(1.0, args.fps)
    t0 = last = time.perf_counter()
    next_tick = t0
    try:
        while not stop.is_set():
            now = time.perf_counter()
            dt = min(now - last, 0.25)
            last = now
            frame = show.render(now - t0, dt)
            out = ctrl.to_output(frame)
            for o in outputs:
                o.send(out)
            next_tick += period
            delay = next_tick - time.perf_counter()
            if delay > 0:
                stop.wait(delay)
            else:
                next_tick = time.perf_counter()
    finally:
        black = np.zeros((layout.height, layout.width, 3), np.uint8)
        for o in outputs:
            try:
                o.send(black)
                o.close()
            except Exception:  # noqa: BLE001
                pass
        if server:
            server.stop()
        log.info("stopped")
    return 0
