"""Quick checks for cue generation and the sequence checker.
Run:  python test_core.py
"""
from collections import Counter

from core.cue_generator import TrialType, build_visit_plan
from core.gestures import Gesture as G
from core.sequence_checker import SequenceResult as R
from core.sequence_checker import check_final, progress_feedback


def test_plan():
    plan = build_visit_plan(seed=42)
    types = Counter(t.trial_type for t in plan.trials)
    assert types[TrialType.PRACTICE] == 3
    assert types[TrialType.ISOLATED] == 30
    assert types[TrialType.BACKGROUND] == 1
    assert types[TrialType.SEQUENCE] == 12
    iso = Counter(t.cue for t in plan.trials if t.trial_type == TrialType.ISOLATED)
    assert iso == {G.LEFT: 10, G.RIGHT: 10, G.SHAKE: 10}
    seqs = [t.target_sequence for t in plan.trials if t.trial_type == TrialType.SEQUENCE]
    assert Counter(len(s) for s in seqs) == {3: 4, 4: 4, 5: 4}
    assert len(set(seqs)) == 12
    for s in seqs:
        assert all(a != b for a, b in zip(s, s[1:])), "adjacent duplicate in target"
    # same seed -> same plan
    assert [t.trial_id for t in plan.trials] == \
           [t.trial_id for t in build_visit_plan(seed=42).trials]
    assert plan.trials == build_visit_plan(seed=42).trials
    print("plan OK")


def test_checker():
    T = (G.LEFT, G.RIGHT, G.SHAKE)
    assert check_final(T, T, True).result == R.CORRECT
    assert check_final(T, T, True, pause_noted=True).result == R.PAUSE_BEFORE_CONTINUING
    assert check_final(T, (G.LEFT, G.RIGHT), True).result == R.MISSING_ACTION
    assert check_final(T, (G.LEFT, G.RIGHT), True).missing_action == G.SHAKE
    assert check_final(T, (G.LEFT, G.SHAKE), True).missing_action == G.RIGHT
    assert check_final(T, (), True).result == R.MISSING_ACTION
    assert check_final(T, (G.RIGHT, G.LEFT, G.SHAKE), True).result == R.CHANGED_ORDER
    assert check_final(T, (G.LEFT, G.LEFT, G.RIGHT, G.SHAKE), True).result == R.EXTRA_REPETITION
    assert check_final(T, (G.LEFT, G.RIGHT, G.SHAKE, G.SHAKE), True).result == R.EXTRA_REPETITION
    assert check_final(T, (G.LEFT, G.SHAKE, G.SHAKE), True).result == R.OTHER_MISMATCH
    # BACKGROUND events are ignored
    assert check_final(T, (G.BACKGROUND, G.LEFT, G.RIGHT, G.SHAKE), True).result == R.CORRECT
    # missing action must never be judged before Finished
    try:
        check_final(T, (G.LEFT,), finished=False)
        raise AssertionError("should have refused")
    except ValueError:
        pass
    # progress feedback before Finished
    assert "Next: shake" in progress_feedback(T, (G.LEFT, G.RIGHT))
    assert "missing" not in progress_feedback(T, (G.LEFT,)).lower()
    print("checker OK")


if __name__ == "__main__":
    test_plan()
    test_checker()
    print("All tests passed.")