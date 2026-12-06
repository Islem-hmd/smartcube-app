"""Headless check for the sequence mix counter. Run:  python test_mix.py"""
from core.annotation import TrialAnnotation
from core.clock import HostOnlyTimeSource
from core.cue_generator import Trial, TrialType
from core.gestures import Gesture as G
from core.mix_counter import tally

clock = HostOnlyTimeSource()
TARGET = (G.LEFT, G.RIGHT, G.SHAKE)


def seq(trial_id, actions, pause=False, exclude=False, finish=True):
    a = TrialAnnotation(Trial(trial_id, TrialType.SEQUENCE, target_sequence=TARGET))
    for g in actions:
        a.start_onset(clock.now())
        a.complete(g, clock.now())
    if pause:
        a.note_pause()
    if exclude:
        a.set_issue("OTHER", "test", True)
    if finish:
        a.finish(clock.now())
    return a


def test_tally():
    anns = [
        seq("S01", TARGET),                                   # correct
        seq("S02", (G.LEFT, G.RIGHT)),                        # missing
        seq("S03", (G.RIGHT, G.LEFT, G.SHAKE)),               # changed order
        seq("S04", (G.LEFT, G.LEFT, G.RIGHT, G.SHAKE)),       # extra repetition
        seq("S05", TARGET, pause=True),                       # pause
        seq("S06", (G.SHAKE, G.SHAKE, G.SHAKE)),              # other
        seq("S07", TARGET, exclude=True),                     # excluded: ignored
        seq("S08", TARGET, finish=False),                     # not finished: ignored
    ]
    iso = TrialAnnotation(Trial("I01", TrialType.ISOLATED, cue=G.LEFT))
    counts = tally(anns + [iso], previous_results=["CORRECT", "CORRECT", "junk"])
    assert counts["CORRECT"] == 3 and counts["MISSING_ACTION"] == 1
    assert counts["CHANGED_ORDER"] == 1 and counts["EXTRA_REPETITION"] == 1
    assert counts["PAUSE_BEFORE_CONTINUING"] == 1 and counts["OTHER_MISMATCH"] == 1
    print("tally OK")


if __name__ == "__main__":
    test_tally()
    print("All tests passed.")