"""Drawing helpers for the participant screen (plain Tk canvas, no image files)."""
import math

import config

CUBE_TOP = "#F97316"
CUBE_LEFT = "#2DD4BF"
CUBE_RIGHT = "#0D9488"
CUBE_LINE = "#0F5F58"
INK = "#1E3A5F"


def _rot(x: float, y: float, deg: float):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def round_rect(c, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle (smoothed polygon)."""
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def draw_cube(c, cx, cy, s, tilt=0.0, dx=0.0, tags=()):
    """Isometric cube centred on (cx, cy); tilt in degrees (negative = left)."""
    faces = [
        ([(0, -1), (0.87, -0.5), (0, 0), (-0.87, -0.5)], CUBE_TOP),
        ([(-0.87, -0.5), (0, 0), (0, 1), (-0.87, 0.5)], CUBE_LEFT),
        ([(0, 0), (0.87, -0.5), (0.87, 0.5), (0, 1)], CUBE_RIGHT),
    ]
    for pts, color in faces:
        flat = []
        for px, py in pts:
            rx, ry = _rot(px * s, py * s, tilt)
            flat += [cx + dx + rx, cy + ry]
        c.create_polygon(flat, fill=color, outline=CUBE_LINE,
                         width=max(2, s / 18), joinstyle="round", tags=tags)


def draw_arrow(c, x1, y1, x2, y2, color, width, tags=()):
    c.create_line(x1, y1, x2, y2, fill=color, width=width, arrow="last",
                  arrowshape=(width * 2.2, width * 2.6, width * 1.1),
                  capstyle="round", tags=tags)


def draw_curved_arrow(c, cx, cy, r, a_from, a_to, color, width, tags=()):
    """Arc from angle a_from to a_to (degrees, counter-clockwise), arrow at the end."""
    pts = []
    for i in range(17):
        a = math.radians(a_from + (a_to - a_from) * i / 16)
        pts += [cx + r * math.cos(a), cy - r * math.sin(a)]
    c.create_line(pts, smooth=True, fill=color, width=width, arrow="last",
                  arrowshape=(width * 2.2, width * 2.6, width * 1.1),
                  capstyle="round", tags=tags)


def pose(key: str, t, s: float):
    """(tilt_degrees, shake_offset) of the cube. t=None gives a still picture."""
    if t is None:
        return {"LEFT": (-18.0, 0.0), "RIGHT": (18.0, 0.0)}.get(key, (0.0, 0.0))
    if key in ("LEFT", "RIGHT"):
        amount = max(0.0, math.sin(t * 2.0))      # tilt out, return, short rest
        return (-24.0 if key == "LEFT" else 24.0) * amount, 0.0
    if key == "SHAKE" and (t % 2.6) < 1.3:         # shake, then settle
        return 0.0, 0.22 * s * math.sin(t * 22)
    return 0.0, 0.0


def draw_gesture(c, key, cx, cy, s, t=None, arrows=True, tags=()):
    """Cube plus direction arrows for LEFT / RIGHT / SHAKE / BACKGROUND."""
    color = config.GESTURE_COLORS.get(key, "#64748B")
    tilt, dx = pose(key, t, s)
    draw_cube(c, cx, cy, s, tilt, dx, tags)
    if not arrows:
        return
    w = max(3, s * 0.14)
    if key == "LEFT":
        draw_curved_arrow(c, cx, cy + 0.1 * s, 1.6 * s, 55, 125, color, w, tags)
    elif key == "RIGHT":
        draw_curved_arrow(c, cx, cy + 0.1 * s, 1.6 * s, 125, 55, color, w, tags)
    elif key == "SHAKE":
        draw_arrow(c, cx - 1.25 * s, cy, cx - 2.0 * s, cy, color, w, tags)
        draw_arrow(c, cx + 1.25 * s, cy, cx + 2.0 * s, cy, color, w, tags)


def draw_star(c, cx, cy, r, color="#FACC15", tags=()):
    pts = []
    for i in range(10):
        rad = r if i % 2 == 0 else r * 0.45
        a = math.radians(-90 + i * 36)
        pts += [cx + rad * math.cos(a), cy + rad * math.sin(a)]
    c.create_polygon(pts, fill=color, outline="#EAB308", width=2, tags=tags)


def draw_tick(c, cx, cy, r, tags=()):
    c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#16A34A",
                  outline="#FFFFFF", width=2, tags=tags)
    c.create_line(cx - 0.5 * r, cy, cx - 0.1 * r, cy + 0.45 * r,
                  cx + 0.55 * r, cy - 0.4 * r, fill="#FFFFFF",
                  width=max(2, r * 0.28), capstyle="round", joinstyle="round",
                  tags=tags)


def draw_bunny(c, x, y, k, tags=()):
    """Cartoon bunny; (x, y) is the head centre, k the scale (about head radius)."""
    line = "#94A3B8"
    c.create_oval(x - 1.1 * k, y + 0.5 * k, x + 1.1 * k, y + 2.3 * k,
                  fill="#FFFFFF", outline=line, width=2, tags=tags)         # body
    c.create_oval(x + 0.9 * k, y + 1.4 * k, x + 1.5 * k, y + 2.0 * k,
                  fill="#FFFFFF", outline=line, width=2, tags=tags)         # tail
    for sx in (-1, 1):                                                       # ears
        ex = x + sx * 0.5 * k
        c.create_oval(ex - 0.35 * k, y - 2.5 * k, ex + 0.35 * k, y - 0.4 * k,
                      fill="#FFFFFF", outline=line, width=2, tags=tags)
        c.create_oval(ex - 0.17 * k, y - 2.1 * k, ex + 0.17 * k, y - 0.6 * k,
                      fill="#FBCFE8", outline="", tags=tags)
    c.create_oval(x - 1.0 * k, y - 1.0 * k, x + 1.0 * k, y + 0.9 * k,
                  fill="#FFFFFF", outline=line, width=2, tags=tags)         # head
    for sx in (-1, 1):
        ex = x + sx * 0.42 * k
        c.create_oval(ex - 0.12 * k, y - 0.27 * k, ex + 0.12 * k, y - 0.03 * k,
                      fill=INK, outline="", tags=tags)                      # eye
        cx_ = x + sx * 0.62 * k
        c.create_oval(cx_ - 0.2 * k, y + 0.16 * k, cx_ + 0.2 * k, y + 0.44 * k,
                      fill="#FBCFE8", outline="", tags=tags)                # cheek
    c.create_oval(x - 0.13 * k, y + 0.12 * k, x + 0.13 * k, y + 0.32 * k,
                  fill="#F472B6", outline="", tags=tags)                    # nose


def draw_carrot(c, x, y, k, tags=()):
    """Carrot centred on (x, y)."""
    for dx, dy in ((-0.45, -1.5), (0.0, -1.8), (0.45, -1.5)):               # leaves
        c.create_polygon(x, y - 0.8 * k, x + dx * k - 0.18 * k, y + dy * k,
                         x + dx * k + 0.18 * k, y + dy * k,
                         fill="#22C55E", outline="#15803D", tags=tags)
    c.create_polygon(x - 0.55 * k, y - 0.8 * k, x + 0.55 * k, y - 0.8 * k,
                     x, y + 1.3 * k, fill="#F97316", outline="#C2410C",
                     width=2, tags=tags)