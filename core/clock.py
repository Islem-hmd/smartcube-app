"""Timestamps attached to annotations.

A Stamp always keeps the host time. The device fields stay None until the
sensor receiver (Stage 5) can supply them: we never present the PC clock as
the ESP32 clock. `sync_ok` tells later code whether device_ms is trustworthy.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class Stamp:
    host_time_utc: str
    device_ms: Optional[int] = None
    sample_index: Optional[int] = None
    device_epoch: Optional[int] = None
    sync_ok: bool = False

    def short(self) -> str:
        """Compact text for the interface."""
        if self.device_ms is not None:
            return f"{self.device_ms} ms"
        return f"{self.host_time_utc.split('T')[1][:12]} (host)"


class HostOnlyTimeSource:
    """Placeholder until Stage 5: host clock only, no device time."""

    def now(self) -> Stamp:
        return Stamp(datetime.now(timezone.utc).isoformat())