"""Gesture definitions shared by the whole application."""
from enum import Enum


class Gesture(str, Enum):
    LEFT = "LEFT"              # one left tilt + return to upright
    RIGHT = "RIGHT"            # one right tilt + return to upright
    SHAKE = "SHAKE"            # one shaking episode, ends when the cube settles
    BACKGROUND = "BACKGROUND"  # rest, regripping, pickup, put-down

    def __str__(self) -> str:  # always print the plain value, e.g. "LEFT"
        return self.value


# Gestures that can be requested as a cue (BACKGROUND is never a cue to repeat).
CUE_GESTURES = (Gesture.LEFT, Gesture.RIGHT, Gesture.SHAKE)

# Instruction shown to the observer under an isolated cue.
INSTRUCTION = {
    Gesture.LEFT: "Tilt the cube to the left, then return it upright.",
    Gesture.RIGHT: "Tilt the cube to the right, then return it upright.",
    Gesture.SHAKE: "Shake the cube once (short side-to-side), then let it settle.",
}

# Short action phrases used in feedback messages.
ACTION_PHRASE = {
    Gesture.LEFT: "Tilt the cube left",
    Gesture.RIGHT: "Tilt the cube right",
    Gesture.SHAKE: "Shake the cube",
}