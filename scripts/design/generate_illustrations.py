"""Generate onboarding illustrations that share the logo's visual language.

A winding road on a soft brand card, plus one quiet detail per step. Colours are
theme resources, so the drawables follow light/dark mode automatically.

Usage (from repo root):
  python scripts/design/generate_illustrations.py frontend/app/src/main/res [preview_dir]
"""
import math
import sys
from pathlib import Path

W, H, R = 320, 200, 16
P = [(-30.0, 215.0), (120.0, 185.0), (150.0, 70.0), (345.0, 46.0)]
W_NEAR, W_FAR = 52.0, 12.0


def bez(t):
    u = 1 - t
    return tuple(u**3 * P[0][i] + 3 * u * u * t * P[1][i] + 3 * u * t * t * P[2][i] + t**3 * P[3][i] for i in (0, 1))


def tangent(t):
    u = 1 - t
    d = [3 * u * u * (P[1][i] - P[0][i]) + 6 * u * t * (P[2][i] - P[1][i]) + 3 * t * t * (P[3][i] - P[2][i]) for i in (0, 1)]
    n = math.hypot(*d)
    return d[0] / n, d[1] / n


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def ribbon(t0, t1, k=1.0, steps=48):
    left, right = [], []
    for i in range(steps + 1):
        t = t0 + (t1 - t0) * i / steps
        (x, y), (dx, dy) = bez(t), tangent(t)
        w = (W_NEAR + (W_FAR - W_NEAR) * t) * k / 2
        left.append((x - dy * w, y + dx * w))
        right.append((x + dy * w, y - dx * w))
    pts = left + right[::-1]
    return "M" + " L".join(f"{f(a)},{f(b)}" for a, b in pts) + " Z"


def circle(cx, cy, r):
    return f"M{f(cx - r)},{f(cy)} a{f(r)},{f(r)} 0,1 0,{f(2 * r)},0 a{f(r)},{f(r)} 0,1 0,{f(-2 * r)},0 Z"


def ring(cx, cy, r, width):
    return circle(cx, cy, r) + " " + circle(cx, cy, r - width)


def rrect(x, y, w, h, r):
    return (f"M{f(x + r)},{f(y)} L{f(x + w - r)},{f(y)} Q{f(x + w)},{f(y)} {f(x + w)},{f(y + r)} "
            f"L{f(x + w)},{f(y + h - r)} Q{f(x + w)},{f(y + h)} {f(x + w - r)},{f(y + h)} "
            f"L{f(x + r)},{f(y + h)} Q{f(x)},{f(y + h)} {f(x)},{f(y + h - r)} L{f(x)},{f(y + r)} Q{f(x)},{f(y)} {f(x + r)},{f(y)} Z")


def dashes():
    parts, t = [], 0.05
    while t < 0.93:
        length = 0.06 * (1 - 0.5 * t)
        parts.append(ribbon(t, min(t + length, 0.95), 0.07, 6))
        t += length * 2.0
    return " ".join(parts)


def sign(x, y, size, severity="medium"):
    """The app's warning triangle (see HazardSign.java): white edge, red border, yellow or red fill."""
    k = size / 2
    d = f"M{f(x)},{f(y - k * 0.66)} L{f(x + k * 0.74)},{f(y + k * 0.62)} L{f(x - k * 0.74)},{f(y + k * 0.62)} Z"
    high = severity == "high"
    mark = "@color/on_action" if high else "@color/on_sign_yellow"
    return [("@color/on_action", d, "@color/on_action", size * 0.22),
            ("@color/sign_red" if high else "@color/sign_yellow", d, "@color/sign_red", size * 0.11),
            (mark, f"M{f(x)},{f(y - k * 0.18)} L{f(x)},{f(y + k * 0.12)}", mark, size * 0.085),
            (mark, circle(x, y + k * 0.38, size * 0.05))]


def marker(t, severity, size):
    x, y = bez(t)
    return sign(x, y, size, severity), (x, y)


def base():
    return [("@color/primary_container", rrect(0, 0, W, H, R)),
            ("@color/road", ribbon(0, 1)),
            ("@color/on_action", dashes())]


def welcome():
    """Tall scene for the first screen: soft hills and a road that winds away."""
    global P, W_NEAR, W_FAR
    keep = P, W_NEAR, W_FAR
    P, W_NEAR, W_FAR = [(70.0, 400.0), (70.0, 210.0), (335.0, 262.0), (214.0, 148.0)], 104.0, 2.5
    hills = [("@color/welcome_hill_far", "M0,150 Q70,96 150,132 T320,112 L320,360 L0,360 Z"),
             ("@color/welcome_hill_near", "M0,204 Q90,150 190,184 T320,168 L320,360 L0,360 Z")]
    shapes = [("@color/primary_container", rrect(0, 0, W, 360, 0))] + hills + [("@color/road", ribbon(0, 1)), ("@color/on_action", dashes())]
    for t, severity, size in [(0.27, "high", 62), (0.54, "medium", 44), (0.79, "low", 28)]:
        shapes += marker(t, severity, size)[0]
    P, W_NEAR, W_FAR = keep
    return shapes


def step_nearby():
    shapes = base()
    for t, severity, size in [(0.3, "high", 50), (0.55, "medium", 38), (0.8, "low", 28)]:
        shapes += marker(t, severity, size)[0]
    return shapes


def step_photo():
    shapes = base()
    triangle, (x, y) = marker(0.45, "medium", 42)
    shapes += triangle
    s, L, th = 40.0, 15.0, 4.0  # half size, bracket length, thickness
    brackets = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = x + sx * s, y + sy * s
            hx = cx if sx < 0 else cx - L
            vy = cy if sy < 0 else cy - L
            hy = cy if sy < 0 else cy - th
            vx = cx if sx < 0 else cx - th
            brackets.append(rrect(hx, hy, L, th, 1.5))
            brackets.append(rrect(vx, vy, th, L, 1.5))
    shapes.append(("@color/primary", " ".join(brackets)))
    return shapes


def step_community():
    shapes = base()
    triangle, (x, y) = marker(0.5, "medium", 42)
    shapes += triangle
    cx, cy = x + 26, y - 74
    shapes.append(("@color/surface", rrect(cx, cy, 104, 50, 12)))
    shapes.append(("@color/input_surface", rrect(cx + 14, cy + 16, 76, 7, 3.5)))
    shapes.append(("@color/verified", rrect(cx + 14, cy + 16, 58, 7, 3.5)))
    shapes.append(("@color/input_surface", rrect(cx + 14, cy + 30, 76, 7, 3.5)))
    shapes.append(("@color/error", rrect(cx + 14, cy + 30, 14, 7, 3.5)))
    return shapes


def step_access():
    shapes = base()
    (x, y) = bez(0.42)
    shapes.append(("@color/primary", ring(x, y, 58, 2.5)))
    shapes.append(("@color/primary", ring(x, y, 36, 2.5)))
    shapes.append(("@color/surface", circle(x, y, 13.5)))
    shapes.append(("@color/primary", circle(x, y, 10)))
    return shapes


STEPS = {"onboarding_nearby": step_nearby, "onboarding_photo": step_photo,
         "onboarding_community": step_community, "onboarding_access": step_access, "welcome_road": welcome}

PREVIEW = {"@color/primary_container": "#E4ECFC", "@color/surface": "#FFFFFF", "@color/primary": "#2257D6",
           "@color/road": "#3A465E", "@color/on_action": "#FFFFFF",
           "@color/sign_yellow": "#FFC928", "@color/on_sign_yellow": "#3A2600", "@color/sign_red": "#D8392B",
           "@color/welcome_hill_far": "#D3DFF7", "@color/welcome_hill_near": "#BFD0F0", "@color/input_surface": "#F1F4FA", "@color/verified": "#0B7A55", "@color/error": "#B92C20"}


def vector(shapes, radius=R, height=H):
    body = ""
    for fill, d, *stroke in shapes:
        line = (f' android:strokeColor="{stroke[0]}" android:strokeWidth="{f(stroke[1])}" android:strokeLineJoin="round"'
                ' android:strokeLineCap="round"') if stroke else ""
        body += f'        <path android:fillColor="{fill}" android:fillType="evenOdd"{line} android:pathData="{d}"/>\n'
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!-- Generated by scripts/design/generate_illustrations.py -->\n'
            f'<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="{W}dp" '
            f'android:height="{height}dp" android:viewportWidth="{W}" android:viewportHeight="{height}">\n'
            f'    <group>\n        <clip-path android:pathData="{rrect(0, 0, W, height, radius)}"/>\n' + body + "    </group>\n</vector>\n")


def svg(shapes):
    body = ""
    for fill, d, *stroke in shapes:
        line = f' stroke="{PREVIEW[stroke[0]]}" stroke-width="{stroke[1]}" stroke-linejoin="round" stroke-linecap="round"' if stroke else ""
        body += f'<path fill="{PREVIEW[fill]}" fill-rule="evenodd"{line} d="{d}"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{body}</svg>'


if __name__ == "__main__":
    res = Path(sys.argv[1])
    for name, build in STEPS.items():
        (res / "drawable" / f"{name}.xml").write_text(vector(build(), 0, 360) if name == "welcome_road" else vector(build()), encoding="utf-8")
    if len(sys.argv) > 2:
        out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
        cards = "".join(f"<div style='margin:12px'>{svg(b())}</div>" for b in STEPS.values())
        (out / "illustrations.html").write_text(f"<html><body style='display:flex;flex-wrap:wrap;background:#fff'>{cards}</body></html>", encoding="utf-8")
    print("ok")
