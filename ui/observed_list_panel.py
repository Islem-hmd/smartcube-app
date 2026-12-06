"""List of observed events for the current trial."""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

import config
from core.annotation import TrialAnnotation
from core.cue_generator import Trial, TrialType

COLUMNS = (("idx", "#", 28), ("cue", "Cue", 70), ("observed", "Observed", 80),
           ("result", "Result", 80), ("onset", "Onset", 92),
           ("completion", "Completion", 92), ("flags", "Flags", 62))


class ObservedListPanel(ttk.LabelFrame):
    def __init__(self, parent, on_undo: Callable[[], None]) -> None:
        super().__init__(parent, text=" Observed gestures ",
                         style="Card.TLabelframe", padding=12)
        self.sequence_var = tk.StringVar(value="")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self.seq_label = ttk.Label(self, textvariable=self.sequence_var,
                                   style="Card.TLabel",
                                   font=(config.FONT_FAMILY, 10, "bold"))
        self.seq_label.grid(row=0, column=0, columnspan=2, sticky="w")

        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLUMNS],
                                 show="headings", height=4, selectmode="browse")
        for key, title, width in COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w", stretch=True)
        self.tree.column("idx", stretch=False)
        self.tree.grid(row=1, column=0, sticky="nsew", pady=(6, 6))
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        sb.grid(row=1, column=1, sticky="ns", pady=(6, 6))
        self.tree.configure(yscrollcommand=sb.set)

        self.tree.tag_configure("match", foreground=config.COLOR_SUCCESS)
        self.tree.tag_configure("mismatch", foreground=config.COLOR_DANGER)
        self.tree.tag_configure("uncertain", foreground=config.COLOR_WARNING)
        self.tree.tag_configure("void", foreground="#9CA3AF")

        self.undo_btn = ttk.Button(self, text="Undo last event", command=on_undo)
        self.undo_btn.grid(row=2, column=0, sticky="e")

    def refresh(self, trial: Optional[Trial], ann: Optional[TrialAnnotation]) -> None:
        self.tree.delete(*self.tree.get_children())
        if trial is None or ann is None:
            self.sequence_var.set("")
            self.undo_btn.config(state="disabled")
            return

        if trial.trial_type == TrialType.SEQUENCE:
            target = " \u2192 ".join(g.value for g in trial.target_sequence)
            observed = " \u2192 ".join(g.value for g in ann.observed_sequence)
            self.sequence_var.set(f"Target:    {target}\n"
                                  f"Observed: {observed or '(nothing yet)'}")
            cue_text = "\u2014"
        elif trial.trial_type == TrialType.BACKGROUND:
            self.sequence_var.set("")
            cue_text = "BACKGROUND"
        else:
            self.sequence_var.set("")
            cue_text = trial.cue.value

        for e in ann.events:
            result = ann.cue_result(e)
            flags = []
            if e.uncertain:
                flags.append("uncertain")
            if e.voided:
                flags.append("VOID")
            if e.voided:
                tag = "void"
            elif e.uncertain:
                tag = "uncertain"
            elif result == "MATCH":
                tag = "match"
            elif result in ("MISMATCH", "MISSING"):
                tag = "mismatch"
            else:
                tag = ""
            shown = "\u2014" if result in ("VOID", "SEQUENCE_ITEM", "N/A") else result
            self.tree.insert("", "end", tags=(tag,), values=(
                e.event_index, cue_text,
                e.observed_action.value if e.observed_action else "NONE",
                shown,
                e.onset.short() if e.onset else "\u2014",
                e.completion.short() if e.completion else "\u2014",
                ", ".join(flags)))
        self.tree.yview_moveto(1.0)
        self.undo_btn.config(
            state="normal" if ann.active_events and not ann.finished else "disabled")