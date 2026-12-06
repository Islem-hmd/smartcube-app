"""Central configuration: constants, colours and ID formats.

Keeping these in one place means the rest of the code never hard-codes
values such as the port or the colour palette.
"""

# --- Application ---------------------------------------------------------
APP_TITLE = "Smart Cube - Observer Application"
WINDOW_SIZE = "1200x700"
WINDOW_MIN_SIZE = (900, 640)
# --- Sensor (must match the ESP32 firmware and server.py) ------------------
SENSOR_HOST = "0.0.0.0"
SENSOR_PORT = 5000
NOMINAL_RATE_HZ = 50

# --- Anonymous ID formats ---------------------------------------------------
# Participant: P + 3 digits (P001). Visit: V + 2 digits (V01).
PARTICIPANT_PATTERN = r"^P\d{3}$"
VISIT_PATTERN = r"^V\d{2}$"
VISIT_CHOICES = ["V01", "V02", "V03"]

# --- Colours -------------------------------------------------------------------
COLOR_BG = "#F3F5F8"
COLOR_CARD = "#FFFFFF"
COLOR_TEXT = "#1F2933"
COLOR_MUTED = "#6B7785"
COLOR_PRIMARY = "#2563EB"
COLOR_PRIMARY_DARK = "#1D4ED8"
COLOR_SUCCESS = "#15803D"
COLOR_DANGER = "#B91C1C"
COLOR_WARNING = "#B45309"
COLOR_HEADER_BG = "#1E293B"

# --- Fonts -----------------------------------------------------------------------
FONT_FAMILY = "Segoe UI"   # Tk falls back to a default font if unavailable
# --- Gesture colours (keys are Gesture values) ----------------------------
GESTURE_COLORS = {
    "LEFT": "#2563EB",
    "RIGHT": "#EA580C",
    "SHAKE": "#7C3AED",
    "BACKGROUND": "#6B7785",
    "SEQUENCE": "#0F766E",
}
# --- Technical issue categories (observer dropdown) -------------------------
ISSUE_TYPES = [
    "SENSOR_DISCONNECTED", "DEVICE_RESET", "CUBE_DROPPED",
    "PARTICIPANT_BREAK", "INSTRUCTION_PROBLEM", "OBSERVER_ERROR", "OTHER",
]
# --- Storage ---------------------------------------------------------------
from pathlib import Path
DATA_DIR = Path(__file__).resolve().parent / "data"
# --- Testing aid -------------------------------------------------------------
# True = tiny visit plan (3 practice, 3 isolated, 1 background, 3 sequences).
# Use ONLY for quick tests with a dummy participant (e.g. P999). Keep False.
QUICK_PLAN = False