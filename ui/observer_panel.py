"""Observer annotation controls."""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, Optional

import config
from core.annotation import TrialAnnotation
from core.cue_generator import Trial, TrialType
from core.gestures import Gesture

GESTURES = (Gesture.LEFT, Gesture.RIGHT, Gesture.SHAKE, Gesture.BACKGROUND)


class ObserverPanel(ttk.LabelFrame):
    """Dumb panel: it reports button presses through `callbacks`.

    Expected keys: onset, complete, cancel, uncertain, no_response, pause, issue.
    """

    def __init__(self, parent, callbacks: Dict[str, Callable[[], None]]) -> None:
        super().__init__(parent, text=" Observer annotation ",
                         style="Card.TLabelframe", padding=12)
        f = config.FONT_FAMILY
        self.gesture_var = tk.StringVar(value=Gesture.LEFT.value)
        self.gesture_buttons: Dict[Gesture, tk.Button] = {}

        ttk.Label(self, text="1. Observed gesture  (keys 1-4)",
                  style="CardMuted.TLabel").grid(row=0, column=0, columnspan=3,
                                                 sticky="w")
        row = ttk.Frame(self, style="Card.TFrame")
        row.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 12))
        for i, g in enumerate(GESTURES):
            b = tk.Button(row, text=f"{i + 1}  {g.value}", font=(f, 10, "bold"),
                          relief="flat", bd=0, padx=6, pady=8, cursor="hand2",
                          command=lambda g=g: self.select(g))
            b.grid(row=0, column=i, sticky="ew", padx=3)
            row.columnconfigure(i, weight=1)
            self.gesture_buttons[g] = b

        ttk.Label(self, text="2. Record the movement (onset to return to neutral)",
                  style="CardMuted.TLabel").grid(row=2, column=0, columnspan=3,
                                                 sticky="w")
        self.onset_btn = ttk.Button(self, text="Onset  (O)", style="Primary.TButton",
                                    command=callbacks["onset"])
        self.complete_btn = ttk.Button(self, text="Complete  (C)",
                                       style="Success.TButton",
                                       command=callbacks["complete"])
        self.cancel_btn = ttk.Button(self, text="Cancel onset  (Esc)",
                                     command=callbacks["cancel"])
        self.onset_btn.grid(row=3, column=0, sticky="ew", padx=3, pady=4)
        self.complete_btn.grid(row=3, column=1, sticky="ew", padx=3, pady=4)
        self.cancel_btn.grid(row=3, column=2, sticky="ew", padx=3, pady=4)

        self.pending_label = tk.Label(self, text="", font=(f, 10, "bold"),
                                      bg=config.COLOR_CARD, fg=config.COLOR_WARNING,
                                      anchor="w")
        self.pending_label.grid(row=4, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(self, text="3. Flags", style="CardMuted.TLabel").grid(
            row=5, column=0, columnspan=3, sticky="w")
        self.uncertain_btn = ttk.Button(self, text="Uncertain  (U)",
                                        command=callbacks["uncertain"])
        self.noresp_btn = ttk.Button(self, text="No response  (N)",
                                     command=callbacks["no_response"])
        self.pause_btn = ttk.Button(self, text="Pause noted  (P)",
                                    command=callbacks["pause"])
        self.uncertain_btn.grid(row=6, column=0, sticky="ew", padx=3, pady=4)
        self.noresp_btn.grid(row=6, column=1, sticky="ew", padx=3, pady=4)
        self.pause_btn.grid(row=6, column=2, sticky="ew", padx=3, pady=4)

        self.issue_btn = ttk.Button(self, text="Issue / exclusion / note...",
                                    command=callbacks["issue"])
        self.issue_btn.grid(row=7, column=0, columnspan=3, sticky="ew",
                            padx=3, pady=(8, 0))

        for c in range(3):
            self.columnconfigure(c, weight=1, uniform="obs")
        self._paint()

    # --- gesture selection ------------------------------------------------------
    def select(self, gesture: Gesture) -> None:
        self.gesture_var.set(gesture.value)
        self._paint()

    def selected_gesture(self) -> Gesture:
        return Gesture(self.gesture_var.get())

    def _paint(self) -> None:
        for g, b in self.gesture_buttons.items():
            if g.value == self.gesture_var.get():
                b.config(bg=config.GESTURE_COLORS[g.value], fg="#FFFFFF",
                         activebackground=config.GESTURE_COLORS[g.value])
            else:
                b.config(bg="#E5E7EB", fg=config.COLOR_TEXT,
                         activebackground="#D1D5DB")

    # --- enabling / disabling -----------------------------------------------------
    def update_state(self, trial: Optional[Trial],
                     ann: Optional[TrialAnnotation]) -> None:
        def set_(btn, enabled: bool) -> None:
            btn.config(state="normal" if enabled else "disabled")

        buttons = (self.onset_btn, self.complete_btn, self.cancel_btn,
                   self.uncertain_btn, self.noresp_btn, self.pause_btn,
                   self.issue_btn)
        if trial is None or ann is None:
            for b in buttons:
                set_(b, False)
            self.pending_label.config(text="")
            return

        pending = ann.pending_onset is not None
        locked = ann.finished
        typ = trial.trial_type
        set_(self.onset_btn, not pending and not locked)
        set_(self.complete_btn, pending and not locked)
        set_(self.cancel_btn, pending and not locked)
        set_(self.uncertain_btn, pending or bool(ann.active_events))
        set_(self.noresp_btn, typ in (TrialType.PRACTICE, TrialType.ISOLATED)
             and not pending and not ann.active_events and not locked)
        set_(self.pause_btn, typ == TrialType.SEQUENCE and not locked)
        set_(self.issue_btn, True)
        self.pause_btn.config(
            text="Pause noted \u2713" if ann.pause_noted else "Pause noted  (P)")
        self.pending_label.config(
            text=("\u25cf Gesture in progress: press Complete after the return "
                  "to neutral" if pending else ""))