"""TCP receiver for the ESP32 stream (the logic of server.py, as a thread).

Same input format and validation as server.py, same CSV columns, append-only
file. Differences: it runs in the background so Tkinter stays responsive,
reads with timeouts (a dead Wi-Fi link is noticed), and refuses to start when
another program (e.g. server.py) is already listening on the port.
"""
import csv
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sensor.sensor_clock import SensorClock

HEADER = ["host_time_utc", "cube_id", "sample_index", "device_ms",
          "ax_ms2", "ay_ms2", "az_ms2", "gx_rad_s", "gy_rad_s", "gz_rad_s"]
IDLE_LIMIT = 5          # seconds without data before a connection is dropped
MAX_LINE = 65536


class SensorError(Exception):
    """The receiver cannot start (message is shown to the observer)."""


def _port_in_use(host: str, port: int) -> bool:
    """True if something already listens there (e.g. server.py is running)."""
    probe = "127.0.0.1" if host in ("", "0.0.0.0") else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((probe, port)) == 0


class SensorReceiver:
    def __init__(self, host: str, port: int, csv_path: Path,
                 clock: SensorClock) -> None:
        self.host = host
        self.port = port
        self.csv_path = Path(csv_path)
        self.clock = clock
        self._server: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._file = None
        self._writer = None
        self._write_failed = False

    # --- life cycle ---------------------------------------------------------
    def start(self) -> None:
        if _port_in_use(self.host, self.port):
            raise SensorError(
                f"Port {self.port} is already in use. Close server.py (or any "
                "other program listening on this port) and try again.")
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind((self.host, self.port))
            srv.listen(1)
            self._open_csv()
        except OSError as exc:
            srv.close()
            raise SensorError(f"Cannot start the sensor receiver: {exc}") from exc
        srv.settimeout(0.5)
        self.port = srv.getsockname()[1]
        self._server = srv
        self.clock.set_listening(True)
        self._thread = threading.Thread(target=self._run, name="sensor-rx",
                                        daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
        if self._server is not None:
            self._server.close()
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
        self.clock.set_listening(False)
        self.clock.set_connected(False)

    def _open_csv(self) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.csv_path, "a+", newline="", encoding="utf-8")
        self._file.seek(0, 2)
        self._writer = csv.writer(self._file)
        if self._file.tell() == 0:
            self._writer.writerow(HEADER)
            self._file.flush()

    # --- background thread -----------------------------------------------------
    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                conn, addr = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self._handle(conn, addr[0])

    def _handle(self, conn: socket.socket, peer: str) -> None:
        conn.settimeout(1.0)
        self.clock.set_connected(True, peer)
        buf = b""
        idle = 0
        try:
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(4096)
                except socket.timeout:
                    idle += 1
                    if idle >= IDLE_LIMIT:
                        break
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                idle = 0
                received_ns = time.monotonic_ns()
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)   # TCP is a stream
                    self._process(line, received_ns)
                if len(buf) > MAX_LINE:               # no newline for too long
                    buf = b""
                    self.clock.count_invalid()
        finally:
            conn.close()
            self.clock.set_connected(False)

    def _process(self, raw: bytes, received_ns: int) -> None:
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return
        fields = text.split(",")
        if len(fields) != 9:
            self.clock.count_invalid()
            return
        try:
            index = int(fields[1])
            device_ms = int(fields[2])
            for value in fields[3:]:
                float(value)
        except ValueError:
            self.clock.count_invalid()
            return
        received = datetime.now(timezone.utc).isoformat()
        try:
            self._writer.writerow([received] + fields)
            self._file.flush()
            if self._write_failed:
                self._write_failed = False
                self.clock.set_error("")
        except (OSError, ValueError) as exc:
            self._write_failed = True
            self.clock.set_error(f"Cannot write motion file: {exc}")
        self.clock.add_sample(fields[0], index, device_ms, received_ns)