"""Observer annotation logic for one trial (no Tkinter).

Requested cue and observed action are stored separately. A tilt and its
return, or a whole shaking episode, is ONE event: onset when it starts,
completion after the cube is back to neutral.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple

from core.clock import Stamp
from core.cue_generator import Trial, TrialType
from core.gestures import Gesture
from core.sequence_checker import (CheckResult, SequenceResult, check_final,
                                   progress_feedback)


class AnnotationError(Exception):
    """Invalid observer action; the message is shown to the observer."""


@dataclass
class ObservedEvent:
    event_index: int                     # running number inside the trial
    trial_id: str
    observed_action: Optional[Gesture]   # None = missing response
    onset: Optional[Stamp]
    completion: Optional[Stamp]
    uncertain: bool = False              # flagged for later review
    voided: bool = False                 # undone by the observer, kept for audit
    notes: str = ""


class TrialAnnotation:
    def __init__(self, trial: Trial) -> None:
        self.trial = trial
        self.events: List[ObservedEvent] = []
        self._next_index = 1
        self.pending_onset: Optional[Stamp] = None
        self.pending_uncertain = False
        self.pause_noted = False
        self.finished = False
        self.finished_stamp: Optional[Stamp] = None
        self.check: Optional[CheckResult] = None
        self.technical_issue = ""
        self.exclusion_reason = ""
        self.excluded = False
        self.notes = ""

    # --- views --------------------------------------------------------------
    @property
    def active_events(self) -> List[ObservedEvent]:
        return [e for e in self.events if not e.voided]

    @property
    def observed_sequence(self) -> Tuple[Gesture, ...]:
        """Observed actions in order (kept separate from the target)."""
        return tuple(e.observed_action for e in self.active_events
                     if e.observed_action is not None)

    def _require_open(self) -> None:
        if self.finished:
            raise AnnotationError("This sequence is already finished.")

    # --- recording ------------------------------------------------------------
    def start_onset(self, stamp: Stamp) -> None:
        self._require_open()
        if self.pending_onset is not None:
            raise AnnotationError("An onset is already recorded. Press Complete "
                                  "(after the return to neutral) or Cancel onset.")
        self.pending_onset = stamp
        self.pending_uncertain = False

    def complete(self, gesture: Gesture, stamp: Stamp) -> ObservedEvent:
        self._require_open()
        if self.pending_onset is None:
            raise AnnotationError("Record the onset first.")
        event = ObservedEvent(self._next_index, self.trial.trial_id, gesture,
                              self.pending_onset, stamp, self.pending_uncertain)
        self._next_index += 1
        self.events.append(event)
        self.pending_onset = None
        self.pending_uncertain = False
        return event

    def cancel_onset(self) -> None:
        self.pending_onset = None
        self.pending_uncertain = False

    def mark_uncertain(self) -> str:
        """Flag the pending gesture, or else the last event, for review."""
        if self.pending_onset is not None:
            self.pending_uncertain = True
            return "Pending gesture marked uncertain."
        active = self.active_events
        if not active:
            raise AnnotationError("Nothing to mark yet.")
        active[-1].uncertain = True
        return f"Event {active[-1].event_index} marked uncertain."

    def add_no_response(self) -> ObservedEvent:
        """Missing response in a practice/isolated trial."""
        self._require_open()
        if self.trial.trial_type not in (TrialType.PRACTICE, TrialType.ISOLATED):
            raise AnnotationError("'No response' is only used for isolated trials.")
        if self.pending_onset is not None:
            raise AnnotationError("Complete or cancel the pending gesture first.")
        if self.active_events:
            raise AnnotationError("This trial already has a recorded event.")
        event = ObservedEvent(self._next_index, self.trial.trial_id, None,
                              None, None, notes="no response")
        self._next_index += 1
        self.events.append(event)
        return event

    def note_pause(self) -> None:
        self._require_open()
        if self.trial.trial_type != TrialType.SEQUENCE:
            raise AnnotationError("Pauses are only noted in sequence trials.")
        self.pause_noted = True

    def void_last(self) -> ObservedEvent:
        self._require_open()
        active = self.active_events
        if not active:
            raise AnnotationError("No event to undo.")
        active[-1].voided = True
        return active[-1]

    def set_issue(self, issue: str, reason: str, excluded: bool,
                  notes: str = "") -> None:
        self.technical_issue = issue
        self.exclusion_reason = reason
        self.excluded = excluded
        self.notes = notes

    def finish(self, stamp: Stamp) -> CheckResult:
        """Participant pressed Finished: only now is the sequence judged."""
        if self.trial.trial_type != TrialType.SEQUENCE:
            raise AnnotationError("Finished is only used for sequence trials.")
        self._require_open()
        if self.pending_onset is not None:
            raise AnnotationError("A gesture is still in progress: press Complete "
                                  "or Cancel onset first.")
        self.check = check_final(self.trial.target_sequence,
                                 self.observed_sequence, True, self.pause_noted)
        self.finished = True
        self.finished_stamp = stamp
        return self.check

    # --- results -----------------------------------------------------------------
    def cue_result(self, event: ObservedEvent) -> str:
        """MATCH / MISMATCH / MISSING / EXTRA / N/A for isolated trials."""
        t = self.trial
        if event.voided:
            return "VOID"
        if t.trial_type == TrialType.SEQUENCE:
            return "SEQUENCE_ITEM"
        if t.trial_type == TrialType.BACKGROUND:
            return "N/A"
        if event.observed_action is None:
            return "MISSING"
        if event.observed_action == Gesture.BACKGROUND:
            return "N/A"
        primary = next(e for e in self.active_events
                       if e.observed_action not in (None, Gesture.BACKGROUND))
        if event is primary:
            return "MATCH" if event.observed_action == t.cue else "MISMATCH"
        return "EXTRA"

    def feedback(self) -> Tuple[str, str]:
        """(text, kind) with kind in 'ok' / 'warn' / 'info'."""
        t = self.trial
        if t.trial_type == TrialType.SEQUENCE:
            if self.finished:
                good = self.check.result in (SequenceResult.CORRECT,
                                             SequenceResult.PAUSE_BEFORE_CONTINUING)
                return self.check.message, "ok" if good else "warn"
            return progress_feedback(t.target_sequence, self.observed_sequence), "info"

        if t.trial_type == TrialType.BACKGROUND:
            return f"{len(self.active_events)} handling event(s) recorded.", "info"

        for e in self.active_events:
            r = self.cue_result(e)
            suffix = "  (uncertain: review later)" if e.uncertain else ""
            if r == "MATCH":
                return "Matches the cue." + suffix, "ok"
            if r == "MISMATCH":
                return (f"Mismatch: requested {t.cue}, observed "
                        f"{e.observed_action}." + suffix), "warn"
            if r == "MISSING":
                return "Missing response recorded.", "warn"
        return "Waiting for the participant's gesture.", "info"