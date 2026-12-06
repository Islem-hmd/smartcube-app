"""Compare an observed sequence with the target.

Rules from the protocol:
  * A missing action may only be reported AFTER the participant presses
    Finished. check_final() therefore refuses to run without it.
  * BACKGROUND events (pickup, rest...) are ignored in the comparison.
  * Target and observed sequences are always kept as separate values.

Assumption: targets never contain the same gesture twice in a row
(guaranteed by cue_generator.random_sequence).
"""
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional, Tuple

from core.gestures import ACTION_PHRASE, Gesture


class SequenceResult(str, Enum):
    CORRECT = "CORRECT"
    CHANGED_ORDER = "CHANGED_ORDER"
    MISSING_ACTION = "MISSING_ACTION"
    EXTRA_REPETITION = "EXTRA_REPETITION"
    PAUSE_BEFORE_CONTINUING = "PAUSE_BEFORE_CONTINUING"
    OTHER_MISMATCH = "OTHER_MISMATCH"

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class CheckResult:
    result: SequenceResult
    message: str                       # gentle text for the participant
    pause_noted: bool = False          # observer flagged a pause
    missing_action: Optional[Gesture] = None


def _clean(seq: Iterable) -> Tuple[Gesture, ...]:
    """Convert to Gesture tuple and drop BACKGROUND entries."""
    out = tuple(Gesture(g) for g in seq)
    return tuple(g for g in out if g is not Gesture.BACKGROUND)


def _is_subsequence(short: Tuple[Gesture, ...], long: Tuple[Gesture, ...]) -> bool:
    it = iter(long)
    return all(any(x == y for y in it) for x in short)


def _compress(seq: Tuple[Gesture, ...]) -> Tuple[Gesture, ...]:
    """Collapse immediate repeats: L,L,R,S,S -> L,R,S."""
    out = []
    for g in seq:
        if not out or out[-1] != g:
            out.append(g)
    return tuple(out)


def _first_missing(target: Tuple[Gesture, ...],
                   observed: Tuple[Gesture, ...]) -> Optional[Gesture]:
    j = 0
    for t in target:
        if j < len(observed) and observed[j] == t:
            j += 1
        else:
            return t
    return None


def progress_feedback(target: Iterable, observed: Iterable) -> str:
    """Gentle hint DURING the attempt. Never reports a missing action."""
    target, observed = _clean(target), _clean(observed)
    if not observed:
        return f"Let's start! {ACTION_PHRASE[target[0]]}."
    if observed == target:
        return "All actions done. Press Finished when you are ready."
    if observed == target[:len(observed)]:
        return f"Good! Next: {ACTION_PHRASE[target[len(observed)]].lower()}."
    return "Keep going, then press Finished."


def check_final(target: Iterable, observed: Iterable, finished: bool,
                pause_noted: bool = False) -> CheckResult:
    """Classify the attempt. Only valid after the participant pressed Finished."""
    if not finished:
        raise ValueError("Finished has not been pressed: the sequence cannot "
                         "be judged yet (no missing-action report before Finished).")
    target, observed = _clean(target), _clean(observed)

    if observed == target:
        if pause_noted:
            return CheckResult(SequenceResult.PAUSE_BEFORE_CONTINUING,
                               "Well done! You took a pause and finished the "
                               "sequence correctly.", True)
        return CheckResult(SequenceResult.CORRECT,
                           "Well done! The sequence is correct.", False)

    if len(observed) > len(target) and _compress(observed) == _compress(target):
        return CheckResult(SequenceResult.EXTRA_REPETITION,
                           "Almost! One action was repeated. Let's try once more.",
                           pause_noted)

    if len(observed) < len(target) and _is_subsequence(observed, target):
        missing = _first_missing(target, observed)
        return CheckResult(SequenceResult.MISSING_ACTION,
                           f"One action is missing. {ACTION_PHRASE[missing]}.",
                           pause_noted, missing)

    if Counter(observed) == Counter(target):
        return CheckResult(SequenceResult.CHANGED_ORDER,
                           "Good actions! Let's try the order again.", pause_noted)

    return CheckResult(SequenceResult.OTHER_MISMATCH,
                       "Nice try! Let's look at the sequence together and try again.",
                       pause_noted)