"""Send a simple test to WLED over DDP, to check that all LEDs receive data.

First half of the LEDs blue, second half red.  Run:

    python scripts/ddp_probe.py 192.168.1.157 --count 1024

If the second half never lights, try a smaller packet size, for example --chunk 960.
"""
import argparse
import socket
import struct
import time
import urllib.request


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ip")
    ap.add_argument("--count", type=int, default=1024, help="total number of LEDs")
    ap.add_argument("--chunk", type=int, default=1440, help="bytes of pixel data per packet")
    ap.add_argument("--seconds", type=float, default=10.0)
    args = ap.parse_args()

    # WLED ignores realtime data while it is switched off, so turn it on first.
    try:
        req = urllib.request.Request(
            f"http://{args.ip}/json/state",
            data=b'{"on":true}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=2).read()
    except Exception as exc:
        print("could not switch WLED on:", exc)

    half = args.count // 2
    data = bytes([0, 0, 80]) * half + bytes([80, 0, 0]) * (args.count - half)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    end = time.time() + args.seconds
    seq = 0
    while time.time() < end:
        seq = 0  # DDP sequence 0 = not used; WLED skips its out-of-sequence filter
        for off in range(0, len(data), args.chunk):
            part = data[off : off + args.chunk]
            push = 0x01 if off + args.chunk >= len(data) else 0x00
            hdr = struct.pack("!BBBBIH", 0x40 | push, seq, 0, 1, off, len(part))
            sock.sendto(hdr + part, (args.ip, 4048))
        time.sleep(0.05)
    print("done: first half blue, second half red")


if __name__ == "__main__":
    main()
