"""Finished button and feedback line."""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

import config
from core.annotation import TrialAnnotation
from core.cue_generator import Trial, TrialType

KIND_COLOR = {"ok": config.COLOR_SUCCESS, "warn": config.COLOR_WARNING,
              "info": config.COLOR_TEXT}


class FeedbackPanel(ttk.LabelFrame):
    def __init__(self, parent, on_finished: Callable[[], None]) -> None:
        super().__init__(parent, text=" Sequence completion and feedback ",
                         style="Card.TLabelframe", padding=10)
        f = config.FONT_FAMILY
        self.columnconfigure(1, weight=1)
        self.finish_btn = ttk.Button(self, text="FINISHED  (F)",
                                     style="Finish.TButton", command=on_finished)
        self.finish_btn.grid(row=0, column=0, rowspan=2, padx=(0, 18))
        self.feedback = tk.Label(self, text="", font=(f, 16, "bold"),
                                 bg=config.COLOR_CARD, anchor="w", justify="left",
                                 wraplength=700)
        self.feedback.grid(row=0, column=1, sticky="ew")
        self.badge = tk.Label(self, text="", font=(f, 10, "bold"),
                              bg=config.COLOR_CARD, fg=config.COLOR_DANGER,
                              anchor="w")
        self.badge.grid(row=1, column=1, sticky="ew")

    def update_state(self, trial: Optional[Trial], ann: Optional[TrialAnnotation],
                     text: str = "", kind: str = "info") -> None:
        if trial is None or ann is None:
            self.finish_btn.config(state="disabled")
            self.feedback.config(text="", fg=config.COLOR_TEXT)
            self.badge.config(text="")
            return
        can_finish = trial.trial_type == TrialType.SEQUENCE and not ann.finished
        self.finish_btn.config(state="normal" if can_finish else "disabled")
        self.feedback.config(text=text, fg=KIND_COLOR.get(kind, config.COLOR_TEXT))
        parts = []
        if ann.technical_issue:
            parts.append(f"Issue: {ann.technical_issue}")
        if ann.excluded:
            parts.append(f"TRIAL EXCLUDED ({ann.exclusion_reason})")
        self.badge.config(text="   \u00b7   ".join(parts))