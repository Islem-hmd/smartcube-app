"""Check that annotated events line up with the motion stream.

Run after a session:  python check_sync.py P001 V01
For every event with device time, it lists the motion samples between onset
and completion and the peak gyro magnitude inside vs around the event. A real
gesture should show a clearly higher peak inside the event.
"""
import csv
import math
import statistics
import sys
from datetime import datetime, timedelta

import config


def load_motion(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            try:
                host = datetime.fromisoformat(r["host_time_utc"])
                dev = int(r["device_ms"])
                g = math.sqrt(sum(float(r[k]) ** 2
                                  for k in ("gx_rad_s", "gy_rad_s", "gz_rad_s")))
            except (KeyError, ValueError):
                continue
            rows.append((host, dev, g))
    return rows


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python check_sync.py P001 V01")
        return
    pid, vid = sys.argv[1:3]
    folder = config.DATA_DIR / pid / vid
    motion = load_motion(folder / f"{pid}_{vid}_motion.csv")
    print(f"{len(motion)} motion samples loaded.")
    shown = 0
    with open(folder / f"{pid}_{vid}_events.csv", newline="",
              encoding="utf-8-sig") as f:
        for e in csv.DictReader(f):
            if e["voided"] == "1" or e["sync_ok"] != "1":
                continue
            t0, t1 = int(e["onset_device_ms"]), int(e["completion_device_ms"])
            h0 = datetime.fromisoformat(e["onset_host_utc"])
            h1 = datetime.fromisoformat(e["completion_host_utc"])
            lo, hi = h0 - timedelta(seconds=5), h1 + timedelta(seconds=5)
            near = [m for m in motion if lo <= m[0] <= hi]   # same moment in host time
            inside = [m for m in near if t0 <= m[1] <= t1]
            if not near:
                print(f"{e['trial_id']} #{e['event_index']}: NO motion samples "
                      "near this event (wrong files?)")
                continue
            base = statistics.median(m[2] for m in near)
            peak = max((m[2] for m in inside), default=0.0)
            print(f"{e['trial_id']} #{e['event_index']} {e['observed_action']:<6} "
                  f"{t1 - t0:>5} ms  {len(inside):>3} samples  "
                  f"peak |gyro| {peak:.2f} rad/s (median around: {base:.2f})")
            shown += 1
    if not shown:
        print("No synchronized events found (sync_ok = 1).")


if __name__ == "__main__":
    main()