"""Headless checks for the annotation logic. Run:  python test_annotation.py"""
from core.annotation import AnnotationError, TrialAnnotation
from core.clock import HostOnlyTimeSource
from core.cue_generator import Trial, TrialType
from core.gestures import Gesture as G
from core.sequence_checker import SequenceResult as R

clock = HostOnlyTimeSource()


def raises(fn):
    try:
        fn()
    except AnnotationError:
        return True
    return False


def test_isolated():
    t = Trial("I01", TrialType.ISOLATED, cue=G.LEFT)
    a = TrialAnnotation(t)
    assert raises(lambda: a.complete(G.LEFT, clock.now()))   # no onset yet
    a.start_onset(clock.now())
    assert raises(lambda: a.start_onset(clock.now()))        # already pending
    ev = a.complete(G.RIGHT, clock.now())                    # LEFT asked, RIGHT done
    assert ev.observed_action == G.RIGHT
    assert a.cue_result(ev) == "MISMATCH"
    assert "Mismatch" in a.feedback()[0]
    a.void_last()
    assert a.cue_result(ev) == "VOID" and not a.active_events

    b = TrialAnnotation(Trial("I02", TrialType.ISOLATED, cue=G.SHAKE))
    b.add_no_response()
    assert b.cue_result(b.events[0]) == "MISSING"
    assert raises(lambda: b.add_no_response())
    c = TrialAnnotation(Trial("I03", TrialType.ISOLATED, cue=G.SHAKE))
    c.start_onset(clock.now()); c.complete(G.BACKGROUND, clock.now())  # pickup
    c.start_onset(clock.now()); e2 = c.complete(G.SHAKE, clock.now())
    assert c.cue_result(e2) == "MATCH"
    print("isolated OK")


def test_sequence():
    t = Trial("S01", TrialType.SEQUENCE, target_sequence=(G.LEFT, G.RIGHT, G.SHAKE))
    a = TrialAnnotation(t)
    for g in (G.LEFT, G.RIGHT):
        a.start_onset(clock.now()); a.complete(g, clock.now())
    assert "missing" not in a.feedback()[0].lower()          # not before Finished
    a.start_onset(clock.now())
    assert raises(lambda: a.finish(clock.now()))             # gesture pending
    a.cancel_onset()
    res = a.finish(clock.now())
    assert res.result == R.MISSING_ACTION and res.missing_action == G.SHAKE
    assert raises(lambda: a.start_onset(clock.now()))        # locked
    assert t.target_sequence == (G.LEFT, G.RIGHT, G.SHAKE)   # target untouched
    iso = TrialAnnotation(Trial("I01", TrialType.ISOLATED, cue=G.LEFT))
    assert raises(lambda: iso.finish(clock.now()))
    print("sequence OK")


if __name__ == "__main__":
    test_isolated()
    test_sequence()
    print("All tests passed.")