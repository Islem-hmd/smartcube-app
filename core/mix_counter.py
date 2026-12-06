"""Progress counter for the planned sequence mix (no Tkinter).

Counting only: it never influences the cues, the targets or the child's task.
"""
from typing import Dict, Iterable

from core.annotation import TrialAnnotation
from core.cue_generator import TrialType
from core.sequence_checker import SequenceResult as R

# Planned mix for one visit (teacher's protocol, section 4.3): 12 sequences.
QUOTA = {
    R.CORRECT.value: 4,
    R.CHANGED_ORDER.value: 2,
    R.MISSING_ACTION.value: 2,
    R.EXTRA_REPETITION.value: 2,
    R.PAUSE_BEFORE_CONTINUING.value: 2,
}
OTHER = R.OTHER_MISMATCH.value      # outcomes with no planned quota
TOTAL = sum(QUOTA.values())


def tally(annotations: Iterable[TrialAnnotation],
          previous_results: Iterable[str] = ()) -> Dict[str, int]:
    """Count finished, non-excluded sequences by checker result.

    previous_results: sequence_result values saved by earlier sessions of the
    same participant and visit.
    """
    counts = {key: 0 for key in QUOTA}
    counts[OTHER] = 0
    for result in previous_results:
        if result in counts:
            counts[result] += 1
    for ann in annotations:
        if (ann.trial.trial_type == TrialType.SEQUENCE and ann.finished
                and ann.check is not None and not ann.excluded):
            counts[ann.check.result.value] += 1
    return counts