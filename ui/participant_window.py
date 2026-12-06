"""Child-friendly participant screen (second window, drawn on one canvas).

It only MIRRORS what the observer has recorded: feedback appears after the
observer saves an event. It never judges anything from the sensor.
Feedback is gentle: no red, no 'wrong'.
"""
import time
import tkinter as tk
from typing import Callable, Optional

import config
from core.annotation import TrialAnnotation
from core.cue_generator import Trial, TrialType
from core.gestures import ACTION_PHRASE, INSTRUCTION, Gesture
from core.sequence_checker import SequenceResult
from ui import illustrations as ill

BG = "#EAF6FF"
INK = "#1E3A5F"
KIND_BORDER = {"ok": "#16A34A", "warn": "#F59E0B", "info": "#60A5FA"}
CUE_KEYS = ("LEFT", "RIGHT", "SHAKE")
GOOD_RESULTS = (SequenceResult.CORRECT, SequenceResult.PAUSE_BEFORE_CONTINUING)


class ParticipantWindow(tk.Toplevel):
    def __init__(self, parent, on_finished: Callable[[], None],
                 geometry: str) -> None:
        super().__init__(parent)
        self.title("Smart Cube - Participant screen")
        self.geometry(geometry)
        self.minsize(460, 560)
        self.configure(bg=BG)
        self.on_finished = on_finished

        self.trial: Optional[Trial] = None
        self.ann: Optional[TrialAnnotation] = None
        self._trial_id: Optional[str] = None
        self._t0 = time.monotonic()
        self._cue = None                 # (key, success, cx, cy, s)
        self._animating = False
        self._anim_job = None
        self._finish_visible = False

        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.finish_btn = tk.Button(
            self.canvas, text="FINISHED", font=(config.FONT_FAMILY, 22, "bold"),
            fg="#FFFFFF", bg=config.COLOR_SUCCESS, activebackground="#166534",
            activeforeground="#FFFFFF", relief="flat", cursor="hand2",
            padx=34, pady=10, command=self._pressed)
        self._finish_win = self.canvas.create_window(0, 0, window=self.finish_btn,
                                                     state="hidden")
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.bind("<space>", lambda e: self._pressed())
        self.bind("<F11>", lambda e: self.attributes(
            "-fullscreen", not self.attributes("-fullscreen")))
        self.protocol("WM_DELETE_WINDOW", self.withdraw)   # hide, do not destroy

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def refresh(self, trial: Optional[Trial], ann: Optional[TrialAnnotation]) -> None:
        if trial is not None and trial.trial_id != self._trial_id:
            self._t0 = time.monotonic()      # restart the cue animation
        self._trial_id = trial.trial_id if trial else None
        self.trial, self.ann = trial, ann
        self._draw()

    def toggle(self) -> None:
        if self.state() == "withdrawn":
            self.deiconify()
            self.after(100, self._draw)
        else:
            self.withdraw()

    # ------------------------------------------------------------------
    # Finished button
    # ------------------------------------------------------------------
    def _show_finish(self, visible: bool, x: float = 0, y: float = 0) -> None:
        self._finish_visible = visible
        if visible:
            self.canvas.coords(self._finish_win, x, y)
            self.canvas.itemconfigure(self._finish_win, state="normal")
        else:
            self.canvas.itemconfigure(self._finish_win, state="hidden")

    def _pressed(self) -> None:
        if self._finish_visible:
            self.on_finished()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _draw(self) -> None:
        c = self.canvas
        W, H = c.winfo_width(), c.winfo_height()
        if W < 120 or H < 120:
            return
        c.delete("scene")
        c.delete("anim")
        self._cue = None
        self._animating = False
        self._show_finish(False)
        if self.trial is None or self.ann is None:
            self._draw_waiting(W, H)
        elif self.trial.trial_type == TrialType.SEQUENCE:
            self._draw_sequence(W, H)
        else:
            self._draw_single(W, H)
        if self._cue:
            self._draw_cue(time.monotonic() - self._t0)
        self._restart_anim()

    def _fs(self, W: int, H: int, factor: float = 1.0) -> int:
        return max(11, int(min(W, H * 1.1) * 0.035 * factor))

    def _text(self, x, y, text, size, color=INK, width=None):
        self.canvas.create_text(
            x, y, text=text, font=(config.FONT_FAMILY, size, "bold"), fill=color,
            width=width or 0, justify="center", tags="scene")

    def _bubble(self, x1, y1, x2, y2, text, kind, size) -> None:
        ill.round_rect(self.canvas, x1, y1, x2, y2, 22, fill="#FFFFFF",
                       outline=KIND_BORDER.get(kind, KIND_BORDER["info"]),
                       width=4, tags="scene")
        self._text((x1 + x2) / 2, (y1 + y2) / 2, text, size, INK, (x2 - x1) - 40)

    def _draw_waiting(self, W: int, H: int) -> None:
        ill.draw_bunny(self.canvas, W / 2, H * 0.38, H * 0.07, "scene")
        self._text(W / 2, H * 0.64, "Hello!", int(H * 0.06))
        self._text(W / 2, H * 0.72, "Get ready to play with the cube.",
                   self._fs(W, H), width=W * 0.85)

    # --- isolated / practice / background -----------------------------------
    def _single_message(self):
        trial, ann = self.trial, self.ann
        if trial.trial_type == TrialType.BACKGROUND:
            return ("Take your time. Hold the cube any way you like, put it down "
                    "and pick it up again.", "info", False)
        for e in ann.active_events:
            result = ann.cue_result(e)
            if result == "MATCH":
                return "Great job!", "ok", True
            if result in ("MISMATCH", "MISSING"):
                return ("Nice try! Let's look at the picture and try again.",
                        "warn", False)
        return INSTRUCTION[trial.cue], "info", False

    def _draw_single(self, W: int, H: int) -> None:
        trial = self.trial
        text, kind, success = self._single_message()
        key = trial.cue.value
        s = min(W * 0.15, H * 0.10)
        self._cue = (key, success, W / 2, H * 0.34, s)
        self._animating = key in CUE_KEYS and not success

        if key == "BACKGROUND":
            title, color = "Play with the cube!", config.GESTURE_COLORS["BACKGROUND"]
        else:
            title, color = ACTION_PHRASE[trial.cue], config.GESTURE_COLORS[key]
        self._text(W / 2, H * 0.58, title, int(H * 0.036), color, W * 0.9)

        ill.draw_bunny(self.canvas, W * 0.13, H * 0.80, H * 0.024, "scene")
        self._bubble(W * 0.26, H * 0.71, W * 0.95, H * 0.90, text, kind,
                     self._fs(W, H))

    def _draw_cue(self, t: float) -> None:
        key, success, cx, cy, s = self._cue
        c = self.canvas
        c.delete("anim")
        if success:
            ill.draw_cube(c, cx, cy, s, tags="anim")
            for dx, dy, r in ((-2.2, -1.0, 0.45), (2.2, -1.0, 0.45),
                              (-1.9, 1.2, 0.3), (1.9, 1.2, 0.3), (0, -1.9, 0.35)):
                ill.draw_star(c, cx + dx * s, cy + dy * s, r * s, tags="anim")
        elif key == "BACKGROUND":
            ill.draw_cube(c, cx, cy, s, tags="anim")
        else:
            ill.draw_gesture(c, key, cx, cy, s, t=t, arrows=True, tags="anim")

    # --- sequence -----------------------------------------------------------------
    def _draw_sequence(self, W: int, H: int) -> None:
        c = self.canvas
        trial, ann = self.trial, self.ann
        target = list(trial.target_sequence)
        n = len(target)
        observed = [g for g in ann.observed_sequence if g != Gesture.BACKGROUND]
        matched = 0
        for want, got in zip(target, observed):
            if want != got:
                break
            matched += 1
        finished = ann.finished
        correct = finished and ann.check.result in GOOD_RESULTS
        text, kind = ann.feedback()

        self._text(W / 2, H * 0.06, "Do the actions in this order",
                   self._fs(W, H, 1.2))

        # Picture tiles
        gap = 12
        ts = min(150, (W * 0.92 - gap * (n - 1)) / n)
        x0 = (W - (n * ts + gap * (n - 1))) / 2
        y1 = H * 0.12
        y2 = y1 + ts * 1.12
        for i, g in enumerate(target):
            tx1 = x0 + i * (ts + gap)
            tx2 = tx1 + ts
            done = i < matched
            current = i == matched and not correct
            outline, width = (("#16A34A", 4) if done else
                              ("#FBBF24", 6) if current else ("#CBD5E1", 3))
            ill.round_rect(c, tx1, y1, tx2, y2, ts * 0.12, fill="#FFFFFF",
                           outline=outline, width=width, tags="scene")
            mid = (tx1 + tx2) / 2
            ill.draw_gesture(c, g.value, mid, y1 + ts * 0.50, ts * 0.19,
                             tags="scene")
            self._text(mid, y2 - ts * 0.12, g.value, max(9, int(ts * 0.12)),
                       config.GESTURE_COLORS[g.value])
            if done:
                ill.draw_tick(c, tx2 - ts * 0.14, y1 + ts * 0.14, ts * 0.11, "scene")

        # Path with bunny and carrot
        py = y2 + H * 0.16
        k = H * 0.02
        xa, xb = W * 0.12, W * 0.88
        xs = [xa + (xb - xa) * i / n for i in range(n + 1)]
        c.create_line(xa, py, xb, py, width=max(6, H * 0.012), fill="#CBD5E1",
                      capstyle="round", tags="scene")
        if matched > 0:
            c.create_line(xa, py, xs[matched], py, width=max(6, H * 0.012),
                          fill="#16A34A", capstyle="round", tags="scene")
        r = H * 0.013
        for i in range(n):
            reached = i <= matched
            c.create_oval(xs[i] - r, py - r, xs[i] + r, py + r,
                          fill="#16A34A" if reached else "#FFFFFF",
                          outline="#16A34A" if reached else "#94A3B8", width=3,
                          tags="scene")
        ill.draw_carrot(c, xs[n], py - 1.6 * k, k * 0.9, "scene")
        bunny_x = xs[matched] - (3.4 * k if matched == n else 0)
        ill.draw_bunny(c, bunny_x, py - 2.7 * k, k, "scene")

        # Speech bubble and Finished button
        by1 = py + H * 0.06
        by2 = by1 + H * 0.14
        self._bubble(W * 0.06, by1, W * 0.94, by2, text, kind, self._fs(W, H))
        row_y = by2 + H * 0.07
        if correct:
            for i, dx in enumerate((-0.2, -0.1, 0.0, 0.1, 0.2)):
                ill.draw_star(c, W * (0.5 + dx), row_y, H * (0.03 if i % 2 == 0
                                                             else 0.022), tags="scene")
        elif not finished:
            self._show_finish(True, W / 2, row_y)

    # ------------------------------------------------------------------
    # Animation loop (only while an animated cue is on screen)
    # ------------------------------------------------------------------
    def _restart_anim(self) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        if self._animating:
            self._animate()

    def _animate(self) -> None:
        self._anim_job = None
        if self._animating and self._cue and self.state() != "withdrawn":
            self._draw_cue(time.monotonic() - self._t0)
            self._anim_job = self.after(70, self._animate)