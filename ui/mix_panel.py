"""Sequence-mix progress strip (display only)."""
import tkinter as tk
from tkinter import ttk
from typing import Dict

import config
from core.mix_counter import OTHER, QUOTA, TOTAL

ITEMS = (("Correct", "CORRECT"), ("Order", "CHANGED_ORDER"),
         ("Missing", "MISSING_ACTION"), ("Extra", "EXTRA_REPETITION"),
         ("Pause", "PAUSE_BEFORE_CONTINUING"))


class MixPanel(ttk.LabelFrame):
    def __init__(self, parent) -> None:
        super().__init__(parent, text=" Sequence mix: progress only ",
                         style="Card.TLabelframe", padding=(10, 4))
        f = config.FONT_FAMILY
        self.cells = {}
        for i, (title, key) in enumerate(ITEMS):
            lab = tk.Label(self, text=f"{title} 0/{QUOTA[key]}",
                           font=(f, 10, "bold"), bg=config.COLOR_CARD,
                           fg=config.COLOR_MUTED, anchor="w")
            lab.grid(row=0, column=i, sticky="w", padx=(0, 12))
            self.cells[key] = (title, lab)
        self.summary = tk.Label(self, text="", font=(f, 9), bg=config.COLOR_CARD,
                                fg=config.COLOR_MUTED, anchor="w")
        self.summary.grid(row=1, column=0, columnspan=len(ITEMS), sticky="w")
        self.update_counts({}, active=False)

    def update_counts(self, counts: Dict[str, int], active: bool = True) -> None:
        for key, (title, lab) in self.cells.items():
            n = counts.get(key, 0) if active else 0
            quota = QUOTA[key]
            if n >= quota:
                text, color = f"\u2713 {title} {n}/{quota}", config.COLOR_SUCCESS
            elif n > 0:
                text, color = f"{title} {n}/{quota}", config.COLOR_PRIMARY
            else:
                text, color = f"{title} 0/{quota}", config.COLOR_MUTED
            lab.config(text=text, fg=color)
        total = sum(counts.values()) if active else 0
        other = counts.get(OTHER, 0) if active else 0
        self.summary.config(
            text=f"Finished sequences: {total}/{TOTAL}  \u00b7  other outcomes: "
                 f"{other}  \u00b7  counts only, the child is never asked to "
                 "make mistakes")