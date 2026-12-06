"""Sensor connection panel (read-only status display)."""
import tkinter as tk
from tkinter import ttk
from typing import Optional

import config
from sensor.sensor_clock import SensorStatus

PAIRS = [("Rate", "rate"), ("Last device_ms", "dev"),
         ("Samples received", "total"), ("Sample index", "idx"),
         ("Missing samples", "gaps"), ("Device resets", "resets"),
         ("Invalid lines", "invalid"), ("Motion file", "file")]


class SensorPanel(ttk.LabelFrame):
    def __init__(self, parent) -> None:
        super().__init__(parent, text=" Sensor connection ",
                         style="Card.TLabelframe", padding=8)
        f = config.FONT_FAMILY
        self.status_label = tk.Label(self, text="", font=(f, 11, "bold"),
                                     bg=config.COLOR_CARD, anchor="w")
        self.status_label.grid(row=0, column=0, columnspan=4, sticky="ew")
        self.sync_label = tk.Label(self, text="", font=(f, 9),
                                   bg=config.COLOR_CARD, anchor="w")
        self.sync_label.grid(row=1, column=0, columnspan=4, sticky="ew",
                             pady=(0, 4))
        self.values = {}
        for i, (title, key) in enumerate(PAIRS):
            row, col = 2 + i % 4, (i // 4) * 2
            ttk.Label(self, text=title, style="CardMuted.TLabel").grid(
                row=row, column=col, sticky="w")
            lab = ttk.Label(self, text="-", style="Card.TLabel")
            lab.grid(row=row, column=col + 1, sticky="w", padx=(8, 16))
            self.values[key] = lab
        self.columnconfigure(3, weight=1)
        self._file_name = "-"
        self.reset()

    def _set(self, text: str, color: str) -> None:
        self.status_label.config(text=text, fg=color)

    def reset(self) -> None:
        self._set("Sensor not started (starts with the session)", config.COLOR_MUTED)
        self.sync_label.config(text="", fg=config.COLOR_MUTED)
        for lab in self.values.values():
            lab.config(text="-", foreground=config.COLOR_TEXT)

    def show_unavailable(self, reason: str) -> None:
        self.reset()
        self._set("\u25cf Sensor NOT available", config.COLOR_DANGER)
        self.sync_label.config(
            text="Annotations are stamped with the PC clock only (sync_ok = 0).",
            fg=config.COLOR_WARNING)

    def set_file(self, name: str) -> None:
        self._file_name = name
        self.values["file"].config(text=name)

    def update(self, s: SensorStatus) -> None:  # noqa: A003 (Tk has update())
        fresh = s.age_s is not None and s.age_s <= 1.0
        if s.error:
            self._set(f"\u25cf {s.error}", config.COLOR_DANGER)
        elif s.connected and fresh:
            self._set(f"\u25cf Connected \u00b7 {s.cube_id} ({s.peer})",
                      config.COLOR_SUCCESS)
        elif s.connected:
            self._set("\u25cf Connected, but no data", config.COLOR_WARNING)
        elif s.total:
            self._set("\u25cf Disconnected; waiting for reconnection",
                      config.COLOR_WARNING)
        elif s.listening:
            self._set(f"\u25cf Waiting for the cube (port {config.SENSOR_PORT})",
                      config.COLOR_WARNING)
        else:
            self._set("Sensor not started", config.COLOR_MUTED)

        if s.synced:
            self.sync_label.config(
                text="Sync OK: annotations get device_ms.", fg=config.COLOR_SUCCESS)
        else:
            self.sync_label.config(
                text="No device time: annotations get the PC clock only "
                     "(sync_ok = 0).", fg=config.COLOR_WARNING)

        rate = "-" if s.rate_hz is None else f"{s.rate_hz:.1f} Hz"
        self.values["rate"].config(
            text=rate, foreground=config.COLOR_WARNING
            if s.rate_hz is not None and s.rate_hz < 0.9 * config.NOMINAL_RATE_HZ
            else config.COLOR_TEXT)
        self.values["dev"].config(
            text="-" if s.last_device_ms is None else str(s.last_device_ms))
        self.values["total"].config(text=str(s.total))
        self.values["idx"].config(
            text="-" if s.last_index is None else str(s.last_index))
        self.values["gaps"].config(
            text=str(s.gaps),
            foreground=config.COLOR_WARNING if s.gaps else config.COLOR_TEXT)
        self.values["resets"].config(
            text=str(s.resets),
            foreground=config.COLOR_WARNING if s.resets else config.COLOR_TEXT)
        self.values["invalid"].config(
            text=str(s.invalid),
            foreground=config.COLOR_WARNING if s.invalid else config.COLOR_TEXT)
        self.values["file"].config(text=self._file_name)