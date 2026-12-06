"""Headless checks for the sensor clock and receiver. Run:  python test_sensor.py"""
import csv
import random
import socket
import tempfile
import time
from pathlib import Path

from sensor.receiver import SensorError, SensorReceiver
from sensor.sensor_clock import SensorClock


class FakeTime:
    """Controllable monotonic clock (milliseconds -> nanoseconds)."""
    def __init__(self):
        self.ms = 0.0

    def __call__(self):
        return int(self.ms * 1e6)


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_conversion():
    t = FakeTime()
    c = SensorClock(time_ns=t)
    assert not c.now().sync_ok and c.now().device_ms is None   # nothing yet
    rng = random.Random(1)
    boot = 100000                       # host_ms = device_ms + boot (zero latency)
    for i in range(200):
        dev = 5000 + i * 20
        t.ms = dev + boot + rng.uniform(0, 30)       # random network delay
        c.add_sample("CUBE01", i, dev)
    last_dev = 5000 + 199 * 20
    t.ms = last_dev + boot + 57         # 57 ms after the last sample was taken
    st = c.now()
    assert st.sync_ok and st.device_epoch == 1 and st.sample_index == 199
    assert abs(st.device_ms - (last_dev + 57)) <= 30, st.device_ms
    s = c.status()
    assert s.synced and 49 <= s.rate_hz <= 51 and s.gaps == 0 and s.total == 200
    t.ms += 1500                        # no data for 1.5 s -> no device time
    st = c.now()
    assert not st.sync_ok and st.device_ms is None and st.device_epoch is None
    assert not c.status().synced
    print("conversion OK")


def test_gaps_and_reset():
    t = FakeTime()
    c = SensorClock(time_ns=t)
    for i, dev in ((10, 1000), (11, 1020), (15, 1100)):      # 3 samples missing
        t.ms += 20
        c.add_sample("CUBE01", i, dev)
    assert c.status().gaps == 3 and c.status().epoch == 1
    t.ms += 20
    c.add_sample("CUBE01", 0, 40)                            # ESP32 rebooted
    s = c.status()
    assert s.epoch == 2 and s.resets == 1 and s.gaps == 3
    t.ms += 20
    assert c.now().device_epoch == 2
    print("gaps/reset OK")


def test_receiver():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "P001" / "V01" / "P001_V01_motion.csv"
        clock = SensorClock()
        rx = SensorReceiver("127.0.0.1", 0, path, clock)
        rx.start()

        # A second receiver on the same port must refuse to start.
        try:
            SensorReceiver("127.0.0.1", rx.port, Path(tmp) / "x.csv",
                           SensorClock()).start()
            raise AssertionError("busy port must be refused")
        except SensorError:
            pass

        c = socket.create_connection(("127.0.0.1", rx.port))
        c.sendall(b"CUBE01,0,1000,0.1,0.2,9.8,0.0,0.0,0.0\n")
        c.sendall(b"CUBE01,1,1020,0.1,0.2,9.8,0.0,0.0,0.0\nCUBE01,2,10")
        time.sleep(0.1)
        c.sendall(b"40,0.1,0.2,9.8,0.0,0.0,0.0\n")            # split line
        c.sendall(b"garbage\nCUBE01,x,1,1,1,1,1,1,1\n")        # 2 invalid lines
        assert wait_for(lambda: clock.status().total == 3)
        s = clock.status()
        assert s.invalid == 2 and s.connected and s.cube_id == "CUBE01"
        assert s.last_device_ms == 1040 and s.last_index == 2
        assert clock.now().sync_ok
        c.close()
        assert wait_for(lambda: not clock.status().connected)
        rx.stop()

        rows = list(csv.reader(open(path, encoding="utf-8")))
        assert rows[0][1] == "cube_id" and len(rows) == 4
        assert rows[3][2] == "2" and rows[3][3] == "1040"

        # Restarting appends to the same file and keeps a single header.
        rx2 = SensorReceiver("127.0.0.1", 0, path, SensorClock())
        rx2.start()
        c2 = socket.create_connection(("127.0.0.1", rx2.port))
        c2.sendall(b"CUBE01,0,50,0,0,0,0,0,0\n")
        time.sleep(0.3)
        c2.close()
        rx2.stop()
        rows = list(csv.reader(open(path, encoding="utf-8")))
        assert len(rows) == 5 and sum(r[1] == "cube_id" for r in rows) == 1
    print("receiver OK")


if __name__ == "__main__":
    test_conversion()
    test_gaps_and_reset()
    test_receiver()
    print("All tests passed.")