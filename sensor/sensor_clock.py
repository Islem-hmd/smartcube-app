"""Maps the PC clock to the ESP32 device clock (no Tkinter, thread-safe).

Every received sample gives a pair (host receive time, device_ms). Network
delay can only make a sample look LATER than it really was, so the smallest
(host - device) difference over a recent window is the best estimate of the
true clock offset. Converting "now" with that offset gives the device_ms of
an observer's button press.

If no sample arrived recently, no device time is invented: sync_ok stays
False and device_ms stays None.
"""
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional

from core.clock import Stamp


@dataclass(frozen=True)
class SensorStatus:
    listening: bool
    connected: bool
    peer: str
    cube_id: str
    error: str
    rate_hz: Optional[float]
    last_device_ms: Optional[int]
    last_index: Optional[int]
    age_s: Optional[float]      # seconds since the last sample
    total: int
    gaps: int                   # missing samples (index jumps)
    resets: int                 # device resets (counter went backwards)
    invalid: int                # rejected lines
    epoch: int
    synced: bool


class SensorClock:
    STALE_S = 1.0               # no sample for this long -> no device time
    OFFSET_WINDOW = 250         # samples used for the offset (about 5 s)
    RATE_WINDOW_MS = 2000

    def __init__(self, time_ns: Callable[[], int] = time.monotonic_ns) -> None:
        self._now_ns = time_ns
        self._lock = threading.Lock()
        self._offsets = deque(maxlen=self.OFFSET_WINDOW)
        self._recent = deque(maxlen=500)      # (device_ms, sample_index)
        self._last_idx: Optional[int] = None
        self._last_dev: Optional[int] = None
        self._last_host_ms: Optional[float] = None
        self.epoch = 0
        self.resets = 0
        self.gaps = 0
        self.total = 0
        self.invalid = 0
        self.cube_id = ""
        self.peer = ""
        self.error = ""
        self.listening = False
        self.connected = False

    # --- called by the receiver thread ----------------------------------
    def add_sample(self, cube_id: str, index: int, device_ms: int,
                   host_ns: Optional[int] = None) -> None:
        if host_ns is None:
            host_ns = self._now_ns()
        host_ms = host_ns / 1e6
        with self._lock:
            if self._last_idx is not None and (
                    index < self._last_idx or device_ms < self._last_dev):
                # Counter or clock went backwards: the ESP32 restarted.
                self.epoch += 1
                self.resets += 1
                self._offsets.clear()
                self._recent.clear()
            elif self._last_idx is not None and index > self._last_idx + 1:
                self.gaps += index - self._last_idx - 1
            if self.epoch == 0:
                self.epoch = 1
            self._offsets.append(host_ms - device_ms)
            self._recent.append((device_ms, index))
            self._last_idx = index
            self._last_dev = device_ms
            self._last_host_ms = host_ms
            self.cube_id = cube_id
            self.total += 1

    def count_invalid(self) -> None:
        with self._lock:
            self.invalid += 1

    def set_connected(self, connected: bool, peer: str = "") -> None:
        with self._lock:
            self.connected = connected
            self.peer = peer if connected else self.peer

    def set_listening(self, listening: bool) -> None:
        with self._lock:
            self.listening = listening

    def set_error(self, message: str) -> None:
        with self._lock:
            self.error = message

    # --- called by the interface -----------------------------------------
    def now(self) -> Stamp:
        """Timestamp for an observer action (same interface as HostOnlyTimeSource)."""
        host_utc = datetime.now(timezone.utc).isoformat()
        with self._lock:
            now_ms = self._now_ns() / 1e6
            if (self.epoch == 0 or not self._offsets
                    or self._last_host_ms is None
                    or now_ms - self._last_host_ms > self.STALE_S * 1000):
                return Stamp(host_utc)                 # no device time
            device_ms = int(round(now_ms - min(self._offsets)))
            index = self._recent[0][1]
            for dev, idx in reversed(self._recent):    # latest sample <= device_ms
                if dev <= device_ms:
                    index = idx
                    break
            return Stamp(host_utc, device_ms, index, self.epoch, True)

    def status(self) -> SensorStatus:
        with self._lock:
            now_ms = self._now_ns() / 1e6
            age = (None if self._last_host_ms is None
                   else (now_ms - self._last_host_ms) / 1000)
            synced = (self.epoch > 0 and bool(self._offsets)
                      and age is not None and age <= self.STALE_S)
            rate = None
            if synced and len(self._recent) >= 2:
                newest = self._recent[-1][0]
                window = [d for d, _ in self._recent
                          if d >= newest - self.RATE_WINDOW_MS]
                span = window[-1] - window[0]
                if len(window) >= 2 and span > 0:
                    rate = (len(window) - 1) * 1000.0 / span
            return SensorStatus(
                self.listening, self.connected, self.peer, self.cube_id,
                self.error, rate, self._last_dev, self._last_idx, age,
                self.total, self.gaps, self.resets, self.invalid, self.epoch,
                synced)