"""CSV storage for observer annotations (no Tkinter).

Two files per participant and visit:
  data/P001/V01/P001_V01_events.csv       one row per observed event
  data/P001/V01/P001_V01_sequences.csv    one row per sequence attempt

Saving strategy: previous rows of the same files (from earlier sessions) are
read once and kept verbatim; after each observer action the file is rewritten
as  previous rows + this session's rows  through a temporary file and an
atomic replace. Nothing is ever truncated, and a crash cannot leave a
half-written file.
"""
import csv
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from core.annotation import TrialAnnotation
from core.cue_generator import TrialType

EVENT_HEADER = [
    "participant_id", "visit_id", "session_start_utc", "plan_seed",
    "trial_id", "trial_type", "event_index", "cue", "observed_action",
    "cue_result",
    "onset_device_ms", "onset_sample_index", "onset_epoch", "onset_host_utc",
    "completion_device_ms", "completion_sample_index", "completion_epoch",
    "completion_host_utc",
    "sync_ok", "uncertain_review", "voided",
    "technical_issue", "exclusion_reason", "excluded", "event_note",
    "trial_note",
]

SEQUENCE_HEADER = [
    "participant_id", "visit_id", "session_start_utc", "plan_seed",
    "trial_id", "target_sequence", "observed_sequence",
    "finished_status", "sequence_result", "missing_action", "pause_noted",
    "finished_device_ms", "finished_host_utc",
    "n_events", "n_voided", "any_uncertain",
    "technical_issue", "exclusion_reason", "excluded", "notes",
]


class StorageError(Exception):
    """Problem reading or writing the annotation files (message is shown)."""


# ----------------------------------------------------------------------
# Row building
# ----------------------------------------------------------------------
def _c(value) -> str:
    """Convert a value to a CSV cell."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    return str(value)


def _stamp_cells(stamp) -> List[str]:
    """[device_ms, sample_index, epoch, host_time_utc] for one timestamp."""
    if stamp is None:
        return ["", "", "", ""]
    return [_c(stamp.device_ms), _c(stamp.sample_index),
            _c(stamp.device_epoch), stamp.host_time_utc]


def build_event_rows(prefix: List[str],
                     annotations: Sequence[TrialAnnotation]) -> List[List[str]]:
    rows: List[List[str]] = []
    for ann in annotations:
        t = ann.trial
        cue = t.cue.value if t.cue is not None else ""
        trial_cells = [_c(ann.technical_issue), _c(ann.exclusion_reason),
                       _c(ann.excluded)]
        for e in ann.events:
            stamps = [s for s in (e.onset, e.completion) if s is not None]
            sync_ok = bool(stamps) and all(s.sync_ok for s in stamps)
            rows.append(
                prefix + [t.trial_id, t.trial_type.value, _c(e.event_index), cue,
                          e.observed_action.value if e.observed_action else "NONE",
                          ann.cue_result(e)]
                + _stamp_cells(e.onset) + _stamp_cells(e.completion)
                + [_c(sync_ok), _c(e.uncertain), _c(e.voided)]
                + trial_cells + [e.notes, ann.notes])
        # A trial with an issue / exclusion / note but no event still gets a row.
        if not ann.events and (ann.technical_issue or ann.excluded or ann.notes):
            rows.append(
                prefix + [t.trial_id, t.trial_type.value, "0", cue, "", ""]
                + [""] * 8 + ["0", "0", "0"] + trial_cells + ["", ann.notes])
    return rows


def build_sequence_rows(prefix: List[str],
                        annotations: Sequence[TrialAnnotation]) -> List[List[str]]:
    rows: List[List[str]] = []
    for ann in annotations:
        t = ann.trial
        if t.trial_type != TrialType.SEQUENCE:
            continue
        active = ann.active_events
        has_activity = bool(ann.events or ann.pause_noted or ann.finished
                            or ann.technical_issue or ann.excluded or ann.notes)
        if not has_activity:
            continue
        check = ann.check
        fin = ann.finished_stamp
        rows.append(prefix + [
            t.trial_id,
            ">".join(g.value for g in t.target_sequence),     # target
            ">".join(g.value for g in ann.observed_sequence),  # observed (separate)
            "FINISHED" if ann.finished else "NOT_FINISHED",
            check.result.value if check else "",
            check.missing_action.value if check and check.missing_action else "",
            _c(ann.pause_noted),
            _c(fin.device_ms) if fin else "",
            fin.host_time_utc if fin else "",
            _c(len(active)), _c(len(ann.events) - len(active)),
            _c(any(e.uncertain for e in active)),
            ann.technical_issue, ann.exclusion_reason, _c(ann.excluded), ann.notes])
    return rows


# ----------------------------------------------------------------------
# File access
# ----------------------------------------------------------------------
def _read_rows(path: Path, header: List[str]) -> List[List[str]]:
    """Existing data rows of a file ([] if the file does not exist)."""
    if not path.exists():
        return []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            first = next(reader, None)
            if first is None:
                return []
            if first != header:
                raise StorageError(
                    f"{path.name} already exists with different columns. "
                    "Move or rename it, then start the session again.")
            return [r for r in reader if r]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise StorageError(f"Cannot read {path.name}: {exc}") from exc


def _write_atomic(path: Path, header: List[str], rows: List[List[str]]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)          # atomic: old file stays intact on failure
    except OSError as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise StorageError(
            f"Cannot write {path.name}: {exc}. If the file is open in Excel, "
            "close it; the app will retry at the next action.") from exc


class AnnotationStore:
    def __init__(self, base_dir: Path, participant_id: str, visit_id: str,
                 plan_seed: int, session_start_utc: Optional[str] = None) -> None:
        self.folder = Path(base_dir) / participant_id / visit_id
        stem = f"{participant_id}_{visit_id}"
        self.events_path = self.folder / f"{stem}_events.csv"
        self.sequences_path = self.folder / f"{stem}_sequences.csv"
        self.session_start_utc = session_start_utc or datetime.now(
            timezone.utc).isoformat(timespec="seconds")
        self._prefix = [participant_id, visit_id, self.session_start_utc,
                        str(plan_seed)]
        self._previous_events: List[List[str]] = []
        self._previous_sequences: List[List[str]] = []
        self._loaded = False

    def load_existing(self) -> Tuple[int, int]:
        """Read rows from earlier sessions (read-only). Returns their counts."""
        self._previous_events = _read_rows(self.events_path, EVENT_HEADER)
        self._previous_sequences = _read_rows(self.sequences_path, SEQUENCE_HEADER)
        self._loaded = True
        return len(self._previous_events), len(self._previous_sequences)
    
    def previous_sequence_results(self) -> List[str]:
        """sequence_result of finished, non-excluded sequences from earlier
        sessions (used by the mix counter)."""
        i_result = SEQUENCE_HEADER.index("sequence_result")
        i_status = SEQUENCE_HEADER.index("finished_status")
        i_excluded = SEQUENCE_HEADER.index("excluded")
        out: List[str] = []
        for row in self._previous_sequences:
            if (len(row) == len(SEQUENCE_HEADER) and row[i_status] == "FINISHED"
                    and row[i_excluded] != "1" and row[i_result]):
                out.append(row[i_result])
        return out

    def save(self, annotations: Sequence[TrialAnnotation]) -> Tuple[int, int]:
        """Write everything. Returns this session's (event rows, sequence rows)."""
        if not self._loaded:
            raise StorageError("Internal error: load_existing() was not called.")
        events = build_event_rows(self._prefix, annotations)
        sequences = build_sequence_rows(self._prefix, annotations)
        _write_atomic(self.events_path, EVENT_HEADER,
                      self._previous_events + events)
        _write_atomic(self.sequences_path, SEQUENCE_HEADER,
                      self._previous_sequences + sequences)
        return len(events), len(sequences)