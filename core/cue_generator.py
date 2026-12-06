"""Randomized cue and sequence generation for one visit.

No Tkinter code here, so everything can be tested without a window.
A seed makes a plan reproducible (it is shown in the status bar and should
be saved with the session notes in a later stage).
"""
import random
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple

from core.gestures import CUE_GESTURES, Gesture

# Protocol constants (teacher's PDF, section 4.3)
PRACTICE_TRIALS = 3
ISOLATED_PER_GESTURE = 10
N_SEQUENCES = 12
SEQUENCE_LENGTHS = (3, 4, 5)
BACKGROUND_SECONDS = 120
MAX_RUN = 2  # never show the same cue more than twice in a row


class TrialType(str, Enum):
    PRACTICE = "PRACTICE"
    ISOLATED = "ISOLATED"
    BACKGROUND = "BACKGROUND"
    SEQUENCE = "SEQUENCE"

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class Trial:
    """One item of the visit plan.

    cue              -> requested gesture (PRACTICE / ISOLATED), else None
    target_sequence  -> requested sequence (SEQUENCE), else empty
    """
    trial_id: str
    trial_type: TrialType
    cue: Optional[Gesture] = None
    target_sequence: Tuple[Gesture, ...] = ()
    duration_s: Optional[int] = None


def _max_run_length(items: list) -> int:
    best = run = 1
    for a, b in zip(items, items[1:]):
        run = run + 1 if a == b else 1
        best = max(best, run)
    return best


def balanced_cues(rng: random.Random, per_gesture: int,
                  max_run: int = MAX_RUN) -> List[Gesture]:
    """Shuffled list with exactly `per_gesture` of each cue, limited repeats."""
    pool = [g for g in CUE_GESTURES for _ in range(per_gesture)]
    for _ in range(1000):
        rng.shuffle(pool)
        if _max_run_length(pool) <= max_run:
            break
    return list(pool)


def random_sequence(rng: random.Random, length: int) -> Tuple[Gesture, ...]:
    """Random target with no gesture repeated twice in a row."""
    seq: List[Gesture] = []
    for _ in range(length):
        options = [g for g in CUE_GESTURES if not seq or g != seq[-1]]
        seq.append(rng.choice(options))
    return tuple(seq)


def sequence_targets(rng: random.Random, n: int = N_SEQUENCES
                     ) -> List[Tuple[Gesture, ...]]:
    """n distinct targets, lengths balanced (4 each of 3, 4, 5 for n=12)."""
    lengths = [SEQUENCE_LENGTHS[i % len(SEQUENCE_LENGTHS)] for i in range(n)]
    rng.shuffle(lengths)
    targets: List[Tuple[Gesture, ...]] = []
    for length in lengths:
        for _ in range(200):
            candidate = random_sequence(rng, length)
            if candidate not in targets:
                break
        targets.append(candidate)
    return targets


class TrialPlan:
    """Ordered list of trials with a movable 'current' position."""

    def __init__(self, seed: int, trials: List[Trial]) -> None:
        self.seed = seed
        self.trials = trials
        self.index = 0

    def __len__(self) -> int:
        return len(self.trials)

    @property
    def current(self) -> Trial:
        return self.trials[self.index]

    def next(self) -> bool:
        if self.index < len(self.trials) - 1:
            self.index += 1
            return True
        return False

    def previous(self) -> bool:
        if self.index > 0:
            self.index -= 1
            return True
        return False

    def position_in_type(self) -> Tuple[int, int]:
        """(number of current trial within its type, total of that type)."""
        t = self.current.trial_type
        same = [i for i, tr in enumerate(self.trials) if tr.trial_type == t]
        return same.index(self.index) + 1, len(same)


def build_visit_plan(seed: Optional[int] = None, quick: bool = False) -> TrialPlan:
    """Build the full plan for one visit: practice, isolated, background, sequences.

    quick=True builds a tiny plan for testing only.
    """
    if seed is None:
        seed = random.randrange(1, 1_000_000)
    rng = random.Random(seed)
    per_gesture = 1 if quick else ISOLATED_PER_GESTURE
    n_sequences = 3 if quick else N_SEQUENCES
    trials: List[Trial] = []

    for i, cue in enumerate(balanced_cues(rng, PRACTICE_TRIALS // len(CUE_GESTURES),
                                          max_run=3), start=1):
        trials.append(Trial(f"PR{i:02d}", TrialType.PRACTICE, cue=cue))

    for i, cue in enumerate(balanced_cues(rng, per_gesture), start=1):
        trials.append(Trial(f"I{i:02d}", TrialType.ISOLATED, cue=cue))

    trials.append(Trial("B01", TrialType.BACKGROUND, cue=Gesture.BACKGROUND,
                        duration_s=BACKGROUND_SECONDS))

    for i, target in enumerate(sequence_targets(rng, n_sequences), start=1):
        trials.append(Trial(f"S{i:02d}", TrialType.SEQUENCE, target_sequence=target))

    return TrialPlan(seed, trials)