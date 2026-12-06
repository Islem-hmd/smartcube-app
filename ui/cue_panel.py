"""Cue panel: shows the current trial's cue or target sequence.

Navigation (Previous/Next) is manual, controlled by the observer.
Stage 3 will add a guard so an unsaved trial cannot be skipped by accident.
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

import config
from core.cue_generator import Trial, TrialPlan, TrialType
from core.gestures import INSTRUCTION

TYPE_LABEL = {
    TrialType.PRACTICE: "Practice",
    TrialType.ISOLATED: "Isolated gesture",
    TrialType.BACKGROUND: "Ordinary handling",
    TrialType.SEQUENCE: "Sequence",
}


class CuePanel(ttk.LabelFrame):
    def __init__(self, parent, on_trial_changed: Optional[Callable[[Trial], None]] = None, can_leave: Optional[Callable[[], bool]] = None):
        super().__init__(parent, text=" Gesture cue and target sequence ",
                         style="Card.TLabelframe", padding=12)
        self.plan: Optional[TrialPlan] = None
        self.on_trial_changed = on_trial_changed
        self.can_leave = can_leave
        f = config.FONT_FAMILY

        self.trial_label = ttk.Label(self, text="", style="CardMuted.TLabel")
        self.trial_label.pack(anchor="w")

        self.cue_label = tk.Label(self, text="-", font=(f, 26, "bold"),
                                  bg=config.COLOR_MUTED, fg="#FFFFFF", height=1)
        self.cue_label.pack(fill="x", pady=(8, 6))

        self.instruction_label = ttk.Label(self, text="", style="Card.TLabel",
                                           wraplength=520, justify="left")
        self.instruction_label.pack(anchor="w")

        self.tiles_frame = ttk.Frame(self, style="Card.TFrame")
        self.tiles_frame.pack(anchor="w", pady=(10, 0))

        nav = ttk.Frame(self, style="Card.TFrame")
        nav.pack(side="bottom", fill="x", pady=(10, 0))
        self.prev_btn = ttk.Button(nav, text="\u25c0 Previous", command=self._previous)
        self.prev_btn.pack(side="left")
        self.next_btn = ttk.Button(nav, text="Next \u25b6", style="Primary.TButton",
                                   command=self._next)
        self.next_btn.pack(side="right")

        self.clear()

    # --- public API ---------------------------------------------------------
    @property
    def current_trial(self) -> Optional[Trial]:
        return self.plan.current if self.plan else None

    def load_plan(self, plan: TrialPlan) -> None:
        self.plan = plan
        self._render()

    def clear(self) -> None:
        self.plan = None
        self._clear_tiles()
        self.trial_label.config(text="No active session")
        self.cue_label.config(text="-", bg=config.COLOR_MUTED)
        self.instruction_label.config(text="Start a session to load the visit plan.")
        self.prev_btn.config(state="disabled")
        self.next_btn.config(state="disabled")

    # --- internals ----------------------------------------------------------
    def _clear_tiles(self) -> None:
        for w in self.tiles_frame.winfo_children():
            w.destroy()

    def _next(self) -> None:
        if self.plan and (self.can_leave is None or self.can_leave()):
            if self.plan.next():
                self._render()

    def _previous(self) -> None:
        if self.plan and (self.can_leave is None or self.can_leave()):
            if self.plan.previous():
                self._render()

    def _render(self) -> None:
        plan = self.plan
        trial = plan.current
        n, total = plan.position_in_type()
        self.trial_label.config(
            text=f"{TYPE_LABEL[trial.trial_type]} {n}/{total}   \u00b7   "
                 f"trial {trial.trial_id}   \u00b7   overall {plan.index + 1}/{len(plan)}")
        self._clear_tiles()
        f = config.FONT_FAMILY

        if trial.trial_type in (TrialType.PRACTICE, TrialType.ISOLATED):
            key = trial.cue.value
            self.cue_label.config(text=key, bg=config.GESTURE_COLORS[key])
            self.instruction_label.config(text=INSTRUCTION[trial.cue])
        elif trial.trial_type == TrialType.BACKGROUND:
            self.cue_label.config(text="BACKGROUND",
                                  bg=config.GESTURE_COLORS["BACKGROUND"])
            self.instruction_label.config(
                text=f"Ordinary handling for {trial.duration_s // 60} minutes: "
                     "rest, regripping, pickup and put-down.")
        else:  # SEQUENCE
            self.cue_label.config(text="SEQUENCE",
                                  bg=config.GESTURE_COLORS["SEQUENCE"])
            self.instruction_label.config(
                text="Perform the actions in this order, then press Finished.")
            for i, g in enumerate(trial.target_sequence):
                if i:
                    tk.Label(self.tiles_frame, text="\u2192", font=(f, 16, "bold"),
                             bg=config.COLOR_CARD).pack(side="left", padx=4)
                tk.Label(self.tiles_frame, text=g.value, font=(f, 13, "bold"),
                         bg=config.GESTURE_COLORS[g.value], fg="#FFFFFF",
                         padx=12, pady=8).pack(side="left")

        self.prev_btn.config(state="normal" if plan.index > 0 else "disabled")
        self.next_btn.config(
            state="normal" if plan.index < len(plan) - 1 else "disabled")
        if self.on_trial_changed:
            self.on_trial_changed(trial)