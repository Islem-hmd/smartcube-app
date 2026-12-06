"""Simulated Smart Cube (ESP32 stand-in) for testing without hardware.

Sends the same lines as the Arduino sketch at 50 Hz:
  CUBE01,<sample_index>,<device_ms>,ax,ay,az,gx,gy,gz

Run (app must be listening, i.e. a session started):
  python fake_cube.py
  python fake_cube.py --reset-at 20     # simulate an ESP32 reboot after 20 s
  python fake_cube.py --drop-at 30      # simulate a 3 s Wi-Fi drop after 30 s
"""
import argparse
import math
import socket
import time


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--reset-at", type=float, default=0, help="seconds")
    ap.add_argument("--drop-at", type=float, default=0, help="seconds")
    args = ap.parse_args()

    sock = socket.create_connection((args.host, args.port))
    print("Connected. Ctrl+C to stop.")
    start = boot = time.monotonic()
    next_tick = start
    idx = 0
    did_reset = did_drop = False
    burst = False
    try:
        while True:
            now = time.monotonic()
            elapsed = now - start
            if args.reset_at and not did_reset and elapsed >= args.reset_at:
                did_reset, boot, idx = True, now, 0
                print("Simulated reboot: counter and device clock restart.")
            if args.drop_at and not did_drop and elapsed >= args.drop_at:
                did_drop = True
                sock.close()
                print("Simulated Wi-Fi drop (3 s)...")
                time.sleep(3)
                idx += 150                      # samples 'taken' but not sent
                sock = socket.create_connection((args.host, args.port))
                next_tick = time.monotonic()
                print("Reconnected.")
            in_burst = 2.0 <= (elapsed % 6.0) <= 3.5   # a 'gesture' every 6 s
            if in_burst != burst:
                burst = in_burst
                print("-- movement burst START" if burst else "-- movement burst END")
            device_ms = int((time.monotonic() - boot) * 1000) + 5000
            g = 3.0 * math.sin(elapsed * 14) if burst else 0.02 * math.sin(elapsed)
            line = (f"CUBE01,{idx},{device_ms},{0.2 * math.sin(elapsed):.4f},"
                    f"0.1000,9.8100,{g:.4f},{g / 2:.4f},0.0100\n")
            sock.sendall(line.encode())
            idx += 1
            next_tick += 0.02
            delay = next_tick - time.monotonic()
            if delay > 0:
                time.sleep(delay)
    except (KeyboardInterrupt, ConnectionError):
        print("Stopped.")
    finally:
        sock.close()


if __name__ == "__main__":
    main()