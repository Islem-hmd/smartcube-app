"""Headless checks for CSV storage. Run:  python test_storage.py"""
import csv
import tempfile
from pathlib import Path

from core.annotation import TrialAnnotation
from core.clock import HostOnlyTimeSource
from core.cue_generator import Trial, TrialType
from core.gestures import Gesture as G
from storage.csv_store import AnnotationStore, StorageError

clock = HostOnlyTimeSource()
T1 = "2026-12-05T10:00:00+00:00"
T2 = "2026-12-05T11:00:00+00:00"


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def make_isolated():
    a = TrialAnnotation(Trial("I01", TrialType.ISOLATED, cue=G.LEFT))
    a.start_onset(clock.now())
    a.complete(G.RIGHT, clock.now())          # LEFT requested, RIGHT observed
    return a


def make_seq():
    a = TrialAnnotation(Trial("S01", TrialType.SEQUENCE,
                              target_sequence=(G.LEFT, G.RIGHT, G.SHAKE)))
    for g in (G.LEFT, G.RIGHT):
        a.start_onset(clock.now())
        a.complete(g, clock.now())
    return a


def test_save_and_update():
    with tempfile.TemporaryDirectory() as tmp:
        store = AnnotationStore(Path(tmp), "P001", "V01", 42, T1)
        assert store.load_existing() == (0, 0)
        store.save([])
        assert read(store.events_path) == [] and read(store.sequences_path) == []

        iso, seq = make_isolated(), make_seq()
        assert store.save([iso, seq]) == (3, 1)
        ev = read(store.events_path)
        assert [r["trial_id"] for r in ev] == ["I01", "S01", "S01"]
        assert ev[0]["cue"] == "LEFT" and ev[0]["observed_action"] == "RIGHT"
        assert ev[0]["cue_result"] == "MISMATCH"
        assert ev[0]["onset_device_ms"] == "" and ev[0]["sync_ok"] == "0"
        assert ev[0]["onset_host_utc"] != ""
        sq = read(store.sequences_path)
        assert len(sq) == 1 and sq[0]["finished_status"] == "NOT_FINISHED"
        assert sq[0]["sequence_result"] == ""            # not judged before Finished
        assert sq[0]["target_sequence"] == "LEFT>RIGHT>SHAKE"
        assert sq[0]["observed_sequence"] == "LEFT>RIGHT"

        seq.finish(clock.now())
        iso.void_last()
        store.save([iso, seq])
        ev = read(store.events_path)
        assert len(ev) == 3 and ev[0]["voided"] == "1"   # updated, not duplicated
        sq = read(store.sequences_path)
        assert len(sq) == 1 and sq[0]["finished_status"] == "FINISHED"
        assert sq[0]["sequence_result"] == "MISSING_ACTION"
        assert sq[0]["missing_action"] == "SHAKE"
        assert not list(Path(tmp).rglob("*.tmp"))
    print("save/update OK")


def test_append_keeps_old_rows():
    with tempfile.TemporaryDirectory() as tmp:
        s1 = AnnotationStore(Path(tmp), "P001", "V01", 1, T1)
        s1.load_existing()
        s1.save([make_isolated()])
        s2 = AnnotationStore(Path(tmp), "P001", "V01", 2, T2)
        assert s2.load_existing() == (1, 0)
        s2.save([make_isolated()])
        ev = read(s2.events_path)
        assert len(ev) == 2
        assert ev[0]["session_start_utc"] == T1 and ev[0]["plan_seed"] == "1"
        assert ev[1]["session_start_utc"] == T2 and ev[1]["plan_seed"] == "2"
    print("append OK")


def test_bad_header_and_order():
    with tempfile.TemporaryDirectory() as tmp:
        store = AnnotationStore(Path(tmp), "P002", "V01", 1, T1)
        try:
            store.save([])
            raise AssertionError("save before load_existing must fail")
        except StorageError:
            pass
        store.folder.mkdir(parents=True)
        store.events_path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
        try:
            store.load_existing()
            raise AssertionError("different header must be refused")
        except StorageError:
            pass
        assert store.events_path.read_text(encoding="utf-8") == "a,b,c\n1,2,3\n"
    print("header check OK")


def test_excluded_trial_without_events():
    with tempfile.TemporaryDirectory() as tmp:
        store = AnnotationStore(Path(tmp), "P003", "V01", 1, T1)
        store.load_existing()
        a = TrialAnnotation(Trial("I05", TrialType.ISOLATED, cue=G.SHAKE))
        a.set_issue("CUBE_DROPPED", "dropped", True, "child upset")
        store.save([a])
        ev = read(store.events_path)
        assert len(ev) == 1 and ev[0]["event_index"] == "0"
        assert ev[0]["observed_action"] == "" and ev[0]["excluded"] == "1"
        assert ev[0]["trial_note"] == "child upset"
    print("excluded trial OK")


if __name__ == "__main__":
    test_save_and_update()
    test_append_keeps_old_rows()
    test_bad_header_and_order()
    test_excluded_trial_without_events()
    print("All tests passed.")