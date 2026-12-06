"""Small modal dialogs."""
import tkinter as tk
from tkinter import ttk
from typing import Optional, Tuple

import config


class TechnicalIssueDialog(tk.Toplevel):
    """Technical issue category, optional exclusion, and a free-text note."""

    def __init__(self, parent, issue: str, reason: str, excluded: bool,
                 notes: str) -> None:
        super().__init__(parent)
        self.title("Technical issue / exclusion / note")
        self.configure(bg=config.COLOR_BG)
        self.transient(parent)
        self.resizable(False, False)
        self.result: Optional[Tuple[str, str, bool, str]] = None

        frm = ttk.Frame(self, padding=16)
        frm.pack()
        ttk.Label(frm, text="Issue type").grid(row=0, column=0, sticky="w")
        self.issue_var = tk.StringVar(value=issue)
        ttk.Combobox(frm, textvariable=self.issue_var, state="readonly", width=28,
                     values=[""] + config.ISSUE_TYPES).grid(
            row=0, column=1, pady=4, padx=(8, 0))

        ttk.Label(frm, text="Exclusion reason").grid(row=1, column=0, sticky="w")
        self.reason_var = tk.StringVar(value=reason)
        ttk.Entry(frm, textvariable=self.reason_var, width=31).grid(
            row=1, column=1, pady=4, padx=(8, 0))

        self.excl_var = tk.BooleanVar(value=excluded)
        ttk.Checkbutton(frm, text="Exclude this trial from analysis",
                        variable=self.excl_var).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(6, 4))

        ttk.Label(frm, text="Note").grid(row=3, column=0, sticky="w")
        self.notes_var = tk.StringVar(value=notes)
        ttk.Entry(frm, textvariable=self.notes_var, width=31).grid(
            row=3, column=1, pady=4, padx=(8, 0))

        self.error = ttk.Label(frm, text="", style="Error.TLabel")
        self.error.grid(row=4, column=0, columnspan=2, sticky="w")

        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Clear", command=self._clear).pack(side="left", padx=4)
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left", padx=4)
        ttk.Button(btns, text="Save", style="Primary.TButton",
                   command=self._save).pack(side="left", padx=4)

        self.bind("<Escape>", lambda e: self.destroy())
        self.wait_visibility()
        self.grab_set()

    def _clear(self) -> None:
        self.issue_var.set("")
        self.reason_var.set("")
        self.excl_var.set(False)
        self.notes_var.set("")

    def _save(self) -> None:
        reason = self.reason_var.get().strip()
        if self.excl_var.get() and not reason:
            self.error.config(text="Please enter an exclusion reason.")
            return
        self.result = (self.issue_var.get(), reason, bool(self.excl_var.get()),
                       self.notes_var.get().strip())
        self.destroy()


def ask_technical_issue(parent, issue: str, reason: str, excluded: bool,
                        notes: str) -> Optional[Tuple[str, str, bool, str]]:
    dlg = TechnicalIssueDialog(parent, issue, reason, excluded, notes)
    parent.wait_window(dlg)
    return dlg.result