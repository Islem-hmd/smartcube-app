"""Main window and controller (Stage 6: observer window + participant window).

The panels are 'dumb': they report clicks. This class owns the session, the
per-trial annotations, the time source (sensor clock), the sensor receiver and
the CSV store, and refreshes every panel (including the participant screen)
after each action.
"""
import re
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Dict, Optional

import config
from core.annotation import AnnotationError, TrialAnnotation
from core.clock import HostOnlyTimeSource, Stamp
from core.cue_generator import Trial, TrialPlan, TrialType, build_visit_plan
from core.gestures import Gesture
from core.mix_counter import tally
from sensor.receiver import SensorError, SensorReceiver
from sensor.sensor_clock import SensorClock
from storage.csv_store import AnnotationStore, StorageError
from ui.cue_panel import CuePanel
from ui.mix_panel import MixPanel
from ui.dialogs import ask_technical_issue
from ui.feedback_panel import FeedbackPanel
from ui.observed_list_panel import ObservedListPanel
from ui.observer_panel import ObserverPanel
from ui.participant_window import ParticipantWindow
from ui.sensor_panel import SensorPanel
from ui.styles import setup_style

KEY_GESTURES = {"1": Gesture.LEFT, "2": Gesture.RIGHT,
                "3": Gesture.SHAKE, "4": Gesture.BACKGROUND}


@dataclass(frozen=True)
class SessionInfo:
    participant_id: str
    visit_id: str

    @property
    def label(self) -> str:
        return f"{self.participant_id} \u00b7 {self.visit_id}"


class MainWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(config.APP_TITLE)
        self.minsize(*config.WINDOW_MIN_SIZE)
        self.configure(bg=config.COLOR_BG)

        # Two windows side by side on one screen: participant left (38%),
        # observer right (62%).
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        pw, height = int(sw * 0.38), sh - 90
        self.geometry(f"{sw - pw}x{height}+{pw}+0")

        self.session: Optional[SessionInfo] = None
        self.plan: Optional[TrialPlan] = None
        self.store: Optional[AnnotationStore] = None
        self._unsaved = False
        self.annotations: Dict[str, TrialAnnotation] = {}

        # Sensor: a real SensorClock/SensorReceiver exist only during a session.
        self.time_source = HostOnlyTimeSource()
        self.sensor_clock: Optional[SensorClock] = None
        self.receiver: Optional[SensorReceiver] = None
        self._poll_job = None
        self._sync_warn = False

        setup_style(self)
        self._build_layout()
        self.participant = ParticipantWindow(self, self._finished,
                                             f"{pw}x{height}+0+0")
        self.participant.bind("<Key>", self._on_key)
        self.bind("<Key>", self._on_key)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_all()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        self._build_session_bar()          # packed at the top

        # Pack the bottom items BEFORE the body: pack hands out space in
        # order, so these can never be pushed off the screen.
        status_bar = ttk.Frame(self)
        status_bar.pack(side="bottom", fill="x")
        self.save_var = tk.StringVar(value="No session")
        self.save_label = ttk.Label(status_bar, textvariable=self.save_var,
                                    style="Muted.TLabel", padding=(14, 4))
        self.save_label.pack(side="right")
        self.status_var = tk.StringVar(value="Ready. Enter participant and visit.")
        self.status_label = ttk.Label(status_bar, textvariable=self.status_var,
                                      style="Muted.TLabel", padding=(14, 4))
        self.status_label.pack(side="left", fill="x", expand=True)

        self.feedback_panel = FeedbackPanel(self, on_finished=self._finished)
        self.feedback_panel.pack(side="bottom", fill="x", padx=18, pady=4)

        body = ttk.Frame(self, padding=(12, 6))
        body.pack(side="top", fill="both", expand=True)
        body.columnconfigure(0, weight=2, uniform="cols")
        body.columnconfigure(1, weight=3, uniform="cols")
        body.rowconfigure(0, weight=1)

        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew")
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")

        self.sensor_panel = SensorPanel(left)
        self.sensor_panel.pack(side="top", fill="x", padx=6, pady=4)

        self.observer_panel = ObserverPanel(left, {
            "onset": self._onset, "complete": self._complete,
            "cancel": self._cancel_onset, "uncertain": self._uncertain,
            "no_response": self._no_response, "pause": self._pause,
            "issue": self._issue})
        self.observer_panel.pack(side="top", fill="both", expand=True,
                                 padx=6, pady=4)

        self.cue_panel = CuePanel(right, on_trial_changed=self._on_trial_changed,
                                  can_leave=self._can_leave_trial)
        self.cue_panel.pack(side="top", fill="x", padx=6, pady=4)

        self.mix_panel = MixPanel(right)
        self.mix_panel.pack(side="top", fill="x", padx=6, pady=4)

        self.list_panel = ObservedListPanel(right, on_undo=self._undo)
        self.list_panel.pack(side="top", fill="both", expand=True,
                             padx=6, pady=4)

    def _build_session_bar(self) -> None:
        bar = ttk.Frame(self, style="Header.TFrame", padding=(14, 10))
        bar.pack(side="top", fill="x")
        bar.columnconfigure(5, weight=1)

        ttk.Label(bar, text="Participant", style="Header.TLabel").grid(
            row=0, column=0, padx=(0, 6))
        self.participant_var = tk.StringVar(value="P001")
        self.participant_entry = ttk.Entry(bar, textvariable=self.participant_var,
                                           width=8)
        self.participant_entry.grid(row=0, column=1, padx=(0, 14))

        ttk.Label(bar, text="Visit", style="Header.TLabel").grid(
            row=0, column=2, padx=(0, 6))
        self.visit_var = tk.StringVar(value=config.VISIT_CHOICES[0])
        self.visit_combo = ttk.Combobox(bar, textvariable=self.visit_var,
                                        values=config.VISIT_CHOICES, width=6)
        self.visit_combo.grid(row=0, column=3, padx=(0, 14))

        self.start_btn = ttk.Button(bar, text="Start session",
                                    style="Primary.TButton",
                                    command=self._start_session)
        self.start_btn.grid(row=0, column=4, padx=(0, 6))
        self.end_btn = ttk.Button(bar, text="End session", state="disabled",
                                  command=self._end_session)
        self.end_btn.grid(row=0, column=5, sticky="w")

        self.toggle_btn = ttk.Button(bar, text="Participant screen",
                                     command=lambda: self.participant.toggle())
        self.toggle_btn.grid(row=0, column=6, padx=(0, 14))

        self.session_banner = tk.Label(
            bar, text="No active session", bg=config.COLOR_HEADER_BG,
            fg="#FBBF24", font=(config.FONT_FAMILY, 16, "bold"))
        self.session_banner.grid(row=0, column=7, sticky="e")

        self.session_error = ttk.Label(bar, text="", style="Header.TLabel",
                                       foreground="#FCA5A5")
        self.session_error.grid(row=1, column=0, columnspan=8, sticky="w",
                                pady=(4, 0))

        self.participant_entry.bind("<Return>", lambda e: self._start_session())
        self.visit_combo.bind("<Return>", lambda e: self._start_session())

    # ------------------------------------------------------------------
    # Status messages and saving
    # ------------------------------------------------------------------
    def _notify(self, message: str, level: str = "info") -> None:
        color = {"error": config.COLOR_DANGER, "ok": config.COLOR_SUCCESS,
                 "warn": config.COLOR_WARNING}.get(level, config.COLOR_MUTED)
        self.status_var.set(message)
        self.status_label.config(foreground=color)

    def _save(self) -> None:
        """Write all annotations to the CSV files (called after every change)."""
        if self.store is None or self.plan is None:
            return
        ordered = [self.annotations[t.trial_id] for t in self.plan.trials
                   if t.trial_id in self.annotations]
        try:
            n_events, n_seqs = self.store.save(ordered)
        except StorageError as exc:
            self._unsaved = True
            self.save_var.set("NOT SAVED")
            self.save_label.config(foreground=config.COLOR_DANGER)
            self._notify(str(exc), "error")
        else:
            self._unsaved = False
            self.save_var.set(
                f"Saved \u00b7 {n_events} event rows \u00b7 {n_seqs} sequence rows "
                f"\u00b7 {datetime.now().strftime('%H:%M:%S')}")
            self.save_label.config(foreground=config.COLOR_SUCCESS)

    # ------------------------------------------------------------------
    # Sensor
    # ------------------------------------------------------------------
    def _start_sensor(self, info: SessionInfo, folder) -> bool:
        """Start the receiver. Returns False if the observer cancels."""
        clock = SensorClock()
        name = f"{info.participant_id}_{info.visit_id}_motion.csv"
        receiver = SensorReceiver(config.SENSOR_HOST, config.SENSOR_PORT,
                                  folder / name, clock)
        try:
            receiver.start()
        except SensorError as exc:
            if not messagebox.askyesno(
                    "Sensor not available",
                    f"{exc}\n\nContinue WITHOUT the sensor? Annotations will "
                    "then have no device time (sync_ok = 0).", parent=self):
                return False
            self.sensor_clock = None
            self.receiver = None
            self.time_source = HostOnlyTimeSource()
            self.sensor_panel.show_unavailable(str(exc))
            return True
        self.sensor_clock = clock
        self.receiver = receiver
        self.time_source = clock
        self.sensor_panel.reset()
        self.sensor_panel.set_file(name)
        self._poll_sensor()
        return True

    def _stop_sensor(self) -> None:
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        if self.receiver is not None:
            self.receiver.stop()
        self.receiver = None
        self.sensor_clock = None
        self.time_source = HostOnlyTimeSource()
        self.sensor_panel.reset()

    def _poll_sensor(self) -> None:
        """Refresh the sensor panel 4 times per second."""
        self._poll_job = None
        if self.sensor_clock is not None:
            self.sensor_panel.update(self.sensor_clock.status())
            self._poll_job = self.after(250, self._poll_sensor)

    def _stamp(self) -> Stamp:
        """Timestamp for an observer action; remembers if device time is missing."""
        stamp = self.time_source.now()
        if not stamp.sync_ok:
            self._sync_warn = True
        return stamp

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------
    def _validate_ids(self) -> Optional[SessionInfo]:
        pid = self.participant_var.get().strip().upper()
        vid = self.visit_var.get().strip().upper()
        if not re.match(config.PARTICIPANT_PATTERN, pid):
            self.session_error.config(
                text="Participant ID must look like P001 (letter P + 3 digits).")
            return None
        if not re.match(config.VISIT_PATTERN, vid):
            self.session_error.config(
                text="Visit ID must look like V01 (letter V + 2 digits).")
            return None
        self.participant_var.set(pid)
        self.visit_var.set(vid)
        self.session_error.config(text="")
        return SessionInfo(pid, vid)

    def _start_session(self) -> None:
        if self.session is not None:
            return
        info = self._validate_ids()
        if info is None:
            return

        plan = build_visit_plan(quick=config.QUICK_PLAN)
        store = AnnotationStore(config.DATA_DIR, info.participant_id,
                                info.visit_id, plan.seed)
        try:
            n_events, n_seqs = store.load_existing()   # read-only check
        except StorageError as exc:
            messagebox.showerror("Cannot start session", str(exc), parent=self)
            return
        if n_events or n_seqs:
            if not messagebox.askyesno(
                    "Existing annotation files",
                    f"Files for {info.label} already exist "
                    f"({n_events} event rows, {n_seqs} sequence rows).\n\n"
                    "New annotations will be ADDED after the existing rows. "
                    "Nothing will be overwritten.\n\nContinue?", parent=self):
                return

        if not self._start_sensor(info, store.folder):
            return

        self.session = info
        self.plan = plan
        self.store = store
        self.annotations.clear()
        self._unsaved = False
        self._set_inputs_enabled(False)
        self.session_banner.config(text=info.label, fg="#4ADE80")
        self.focus_set()   # so keyboard shortcuts work right away
        self.cue_panel.load_plan(plan)
        self._save()       # creates the files (header only on a new visit)
        if not self._unsaved:
            note = "  \u00b7  QUICK PLAN (test only)" if config.QUICK_PLAN else ""
            self._notify(f"Session active: {info.label}  \u00b7  plan seed "
                         f"{plan.seed}  \u00b7  saving to {store.folder}{note}")

    def _end_session(self) -> None:
        if self.session is None:
            return
        if not messagebox.askyesno(
                "End session",
                f"End session {self.session.label}?\n"
                "All annotations are already saved.", parent=self):
            return
        self._save()
        if self._unsaved and not messagebox.askyesno(
                "Not saved",
                "The last changes could NOT be saved. End the session anyway?",
                parent=self):
            return
        self._stop_sensor()
        self.session = None
        self.plan = None
        self.store = None
        self._unsaved = False
        self.annotations.clear()
        self.cue_panel.clear()
        self._set_inputs_enabled(True)
        self.session_banner.config(text="No active session", fg="#FBBF24")
        self.save_var.set("No session")
        self.save_label.config(foreground=config.COLOR_MUTED)
        self._notify("Session ended. Enter participant and visit.")
        self._refresh_all()
        self.focus_set()

    def _set_inputs_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.participant_entry.config(state=state)
        self.visit_combo.config(state=state)
        self.start_btn.config(state=state)
        self.end_btn.config(state="disabled" if enabled else "normal")

    # ------------------------------------------------------------------
    # Current trial helpers
    # ------------------------------------------------------------------
    def _ann(self) -> Optional[TrialAnnotation]:
        """Annotation object of the current trial (created on first use)."""
        trial = self.cue_panel.current_trial
        if trial is None or self.session is None:
            return None
        ann = self.annotations.get(trial.trial_id)
        if ann is None:
            ann = TrialAnnotation(trial)
            self.annotations[trial.trial_id] = ann
        return ann

    def _refresh_all(self) -> None:
        ann = self._ann()
        trial = ann.trial if ann else None
        self.observer_panel.update_state(trial, ann)
        self.list_panel.refresh(trial, ann)
        if ann:
            text, kind = ann.feedback()
        else:
            text, kind = "", "info"
        self.feedback_panel.update_state(trial, ann, text, kind)
        self.participant.refresh(trial, ann)
        previous = self.store.previous_sequence_results() if self.store else []
        self.mix_panel.update_counts(
            tally(self.annotations.values(), previous),
            active=self.session is not None)

    def _on_trial_changed(self, trial: Trial) -> None:
        self._refresh_all()
        if self.session is not None:
            self._notify(f"Session {self.session.label}  \u00b7  "
                         f"current trial {trial.trial_id}")

    def _dialog_parent(self):
        """Window that owns pop-up dialogs: the participant window when it is the
        active (e.g. full-screen) window, so the dialog is not hidden behind it."""
        try:
            widget = self.focus_get()
            if widget is not None and widget.winfo_toplevel() is self.participant:
                return self.participant
        except (tk.TclError, KeyError):
            pass
        return self

    def _can_leave_trial(self) -> bool:
        """Guard against skipping a trial by accident."""
        ann = self._ann()
        if ann is None:
            return True
        parent = self._dialog_parent()
        if ann.pending_onset is not None:
            if not messagebox.askyesno(
                    "Gesture in progress",
                    "An onset is recorded but not completed. Discard it and "
                    "continue?", parent=parent):
                return False
            ann.cancel_onset()
            return True
        t = ann.trial.trial_type
        if t == TrialType.SEQUENCE and not ann.finished:
            return messagebox.askyesno(
                "Sequence not finished",
                "The participant has not pressed Finished. Leave this "
                "sequence anyway?", parent=parent)
        if t == TrialType.ISOLATED and not ann.active_events:
            return messagebox.askyesno(
                "No gesture recorded",
                "No gesture or missing response is recorded for this trial. "
                "Continue anyway?", parent=parent)
        return True

    # ------------------------------------------------------------------
    # Observer actions (each wrapped so errors show in the status bar)
    # ------------------------------------------------------------------
    def _do(self, action) -> None:
        ann = self._ann()
        if ann is None:
            self._notify("Start a session first.", "error")
            return
        self._sync_warn = False
        try:
            message = action(ann)
        except AnnotationError as exc:
            self._notify(str(exc), "error")
        else:
            self._save()                        # data changed: save now
            if message and not self._unsaved:   # never hide a save error
                if self._sync_warn:
                    self._notify(message + "  \u26a0 no device time "
                                 "(sensor not synced)", "warn")
                else:
                    self._notify(message, "ok")
        self._refresh_all()

    def _onset(self) -> None:
        def act(a):
            a.start_onset(self._stamp())
            return "Onset recorded. Press Complete after the cube returns to neutral."
        self._do(act)

    def _complete(self) -> None:
        def act(a):
            ev = a.complete(self.observer_panel.selected_gesture(), self._stamp())
            return f"Recorded {ev.observed_action}."
        self._do(act)

    def _cancel_onset(self) -> None:
        def act(a):
            a.cancel_onset()
            return "Onset cancelled."
        self._do(act)

    def _uncertain(self) -> None:
        self._do(lambda a: a.mark_uncertain())

    def _no_response(self) -> None:
        def act(a):
            a.add_no_response()
            return "Missing response recorded."
        self._do(act)

    def _pause(self) -> None:
        def act(a):
            a.note_pause()
            return "Pause noted for this sequence."
        self._do(act)

    def _undo(self) -> None:
        def act(a):
            ev = a.void_last()
            return f"Event {ev.event_index} voided."
        self._do(act)

    def _finished(self) -> None:
        def act(a):
            result = a.finish(self._stamp())
            return f"Finished: {result.result}"
        self._do(act)

    def _issue(self) -> None:
        ann = self._ann()
        if ann is None:
            return
        res = ask_technical_issue(self, ann.technical_issue, ann.exclusion_reason,
                                  ann.excluded, ann.notes)
        if res is not None:
            ann.set_issue(*res)
            self._save()
            if not self._unsaved:
                self._notify("Issue / exclusion / note saved.", "ok")
            self._refresh_all()

    # ------------------------------------------------------------------
    # Keyboard shortcuts
    # ------------------------------------------------------------------
    def _on_key(self, event) -> None:
        if self.session is None:
            return
        try:
            focus = self.focus_get()
        except KeyError:        # Tk popup lists can raise this
            focus = None
        if isinstance(focus, (tk.Entry, ttk.Entry)):   # Combobox is an ttk.Entry
            return
        if event.keysym == "Escape":
            self._cancel_onset()
            return
        if event.keysym in ("Right", "Left"):
            if isinstance(focus, ttk.Treeview):         # arrows belong to the table
                return
            if event.keysym == "Right":
                self.cue_panel._next()
            else:
                self.cue_panel._previous()
            return
        ch = event.char.lower()
        if ch in KEY_GESTURES:
            self.observer_panel.select(KEY_GESTURES[ch])
            return
        action = {"o": self._onset, "c": self._complete, "u": self._uncertain,
                  "n": self._no_response, "p": self._pause, "f": self._finished,
                  "z": self._undo}.get(ch)
        if action:
            action()

    # ------------------------------------------------------------------
    # Closing
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        if self.session is not None:
            if self._unsaved:
                self._save()                      # one last attempt
            if self._unsaved:
                msg = "The last changes could NOT be saved. Quit anyway?"
            else:
                msg = ("A session is active. Annotations are saved after every "
                       "action. Quit now?")
            if not messagebox.askyesno("Quit", msg, parent=self):
                return
        self._stop_sensor()
        self.destroy()