"""Generate the SafeRoute logo from one geometry: a map pin holding a road, with a hazard dot.

Usage (from repo root):
  python scripts/design/generate_logo.py <preview_dir> frontend/app/src/main/res

Writes preview.html (open in a browser) and, when a res dir is given, the in-app logo,
the adaptive launcher icon layers (also used by the splash screen) and the themed
monochrome icon. Edit colours or geometry (PIN_*, HEAD_*, ROAD, DOT) here only.
"""
import math
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
RES = Path(sys.argv[2]) if len(sys.argv) > 2 else None

BG_STOPS = [(0, "#3A6CF4"), (1, "#1D45C9")]
WINDOW = "#DCE6FF"   # the pin's round window
ROAD_C = "#1D45C9"
AMBER = "#F5A524"    # recorded hazard
WHITE = "#FFFFFF"

# Pin: round head (centre HEAD, radius R) narrowing to a point at TIP. 108-unit canvas,
# all within the adaptive-icon safe circle (radius 33 around 54,54).
HX, HY, R, TIP = 54.0, 46.0, 24.0, 87.0
HEAD_R = 17.5        # window radius
ROAD = [(47.0, 72.0), (46.0, 57.0), (62.5, 51.0), (58.5, 28.0)]  # cubic, near -> far
W_NEAR, W_FAR = 17.0, 3.6
DOT = (70.8, 31.6, 5.0)  # on the rim, top right


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


PIN = (f"M{f(HX)},{f(TIP)} C{f(HX - 8)},{f(TIP - 11)} {f(HX - R)},{f(HY + 17)} {f(HX - R)},{f(HY)} "
       f"A{f(R)},{f(R)} 0 1 1 {f(HX + R)},{f(HY)} C{f(HX + R)},{f(HY + 17)} {f(HX + 8)},{f(TIP - 11)} {f(HX)},{f(TIP)} Z")


def circle(cx, cy, r):
    return f"M{f(cx - r)},{f(cy)} a{f(r)},{f(r)} 0,1 0,{f(2 * r)},0 a{f(r)},{f(r)} 0,1 0,{f(-2 * r)},0 Z"


WINDOW_PATH = circle(HX, HY, HEAD_R)


def bez(t):
    u = 1 - t
    return tuple(u**3 * ROAD[0][i] + 3 * u * u * t * ROAD[1][i] + 3 * u * t * t * ROAD[2][i] + t**3 * ROAD[3][i]
                 for i in (0, 1))


def tangent(t):
    u = 1 - t
    d = [3 * u * u * (ROAD[1][i] - ROAD[0][i]) + 6 * u * t * (ROAD[2][i] - ROAD[1][i])
         + 3 * t * t * (ROAD[3][i] - ROAD[2][i]) for i in (0, 1)]
    n = math.hypot(*d)
    return d[0] / n, d[1] / n


def ribbon(t0, t1, k=1.0, steps=40):
    left, right = [], []
    for i in range(steps + 1):
        t = t0 + (t1 - t0) * i / steps
        (x, y), (dx, dy) = bez(t), tangent(t)
        w = (W_NEAR + (W_FAR - W_NEAR) * t) * k / 2
        left.append((x - dy * w, y + dx * w))
        right.append((x + dy * w, y - dx * w))
    return "M" + " L".join(f"{f(a)},{f(b)}" for a, b in left + right[::-1]) + " Z"


ROAD_PATH = ribbon(0, 1)
DASHES = []
t = 0.1
while t < 0.86:
    length = 0.085 * (1 - 0.45 * t)
    DASHES.append(ribbon(t, min(t + length, 0.9), 0.11, 6))
    t += length * 2.1
DASH_PATH = " ".join(DASHES)
DOT_PATH = circle(*DOT)
DOT_RING = circle(DOT[0], DOT[1], DOT[2] + 2.2)

_n = [0]


def svg(scale=1.0, mask="square", mono=False, size=216):
    _n[0] += 1
    k = _n[0]
    grad = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in BG_STOPS)
    clip = {"square": '<rect width="108" height="108" rx="24"/>', "circle": '<circle cx="54" cy="54" r="36"/>'}[mask]
    vb = "18 18 72 72" if mask == "circle" else "0 0 108 108"
    tr = f'transform="translate(54 54) scale({scale}) translate(-54 -54)"'
    if mono:
        body = (f'<g {tr}><path d="{PIN} {WINDOW_PATH}" fill="#fff" fill-rule="evenodd"/>'
                f'<clipPath id="w{k}"><path d="{WINDOW_PATH}"/></clipPath>'
                f'<path d="{ROAD_PATH}" fill="#fff" clip-path="url(#w{k})"/></g>')
        bg = '<rect width="108" height="108" fill="#334155"/>'
    else:
        body = (f'<g {tr}><path d="{PIN}" fill="{WHITE}"/>'
                f'<clipPath id="w{k}"><path d="{WINDOW_PATH}"/></clipPath>'
                f'<g clip-path="url(#w{k})"><path d="{WINDOW_PATH}" fill="{WINDOW}"/>'
                f'<path d="{ROAD_PATH}" fill="{ROAD_C}"/><path d="{DASH_PATH}" fill="{WHITE}"/></g>'
                f'<path d="{DOT_RING}" fill="{WHITE}"/><path d="{DOT_PATH}" fill="{AMBER}"/></g>')
        bg = f'<rect width="108" height="108" fill="url(#g{k})"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{size}" height="{size}">'
            f'<defs><linearGradient id="g{k}" x1="0" y1="0" x2="1" y2="1">{grad}</linearGradient>'
            f'<clipPath id="m{k}">{clip}</clipPath></defs><g clip-path="url(#m{k})">{bg}{body}</g></svg>')


OUT.mkdir(parents=True, exist_ok=True)
items = [("in-app 216px", svg(1.25)), ("launcher circle", svg(1.0, "circle")), ("themed mono", svg(1.0, "circle", True)),
         ("48/32px", svg(1.25, size=48) + " " + svg(1.25, size=32))]
html = ['<html><body style="margin:0;padding:24px;background:#e5e7eb;font-family:Segoe UI,sans-serif">',
        '<div style="display:flex;gap:28px;align-items:end;flex-wrap:wrap">']
html += [f'<div style="text-align:center">{s}<div>{label}</div></div>' for label, s in items]
html.append('<div style="background:#0c1423;padding:16px;border-radius:12px;color:#fff;text-align:center">'
            f'{svg(1.25, size=96)}<div>dark</div></div>')
html.append('<div style="background:#2459E0;padding:16px;border-radius:12px;color:#fff;text-align:center">'
            f'{svg(1.0, "circle", size=96).replace("url(#g", "url(#none")}<div>splash</div></div>')
html.append("</div></body></html>")
(OUT / "preview.html").write_text("".join(html), encoding="utf-8")

if RES:
    A = 'xmlns:android="http://schemas.android.com/apk/res/android"'
    AAPT = 'xmlns:aapt="http://schemas.android.com/aapt"'

    def gradient():
        stops = "".join(f'<item android:offset="{o}" android:color="{c}"/>' for o, c in BG_STOPS)
        return ('<aapt:attr name="android:fillColor"><gradient android:type="linear" android:startX="0" '
                f'android:startY="0" android:endX="108" android:endY="108">{stops}</gradient></aapt:attr>')

    def mark(scale):
        return (f'<group android:pivotX="54" android:pivotY="54" android:scaleX="{scale}" android:scaleY="{scale}">\n'
                f'  <path android:fillColor="{WHITE}" android:pathData="{PIN}"/>\n'
                f'  <group>\n    <clip-path android:pathData="{WINDOW_PATH}"/>\n'
                f'    <path android:fillColor="{WINDOW}" android:pathData="{WINDOW_PATH}"/>\n'
                f'    <path android:fillColor="{ROAD_C}" android:pathData="{ROAD_PATH}"/>\n'
                f'    <path android:fillColor="{WHITE}" android:pathData="{DASH_PATH}"/>\n  </group>\n'
                f'  <path android:fillColor="{WHITE}" android:pathData="{DOT_RING}"/>\n'
                f'  <path android:fillColor="{AMBER}" android:pathData="{DOT_PATH}"/>\n</group>\n')

    head = '<?xml version="1.0" encoding="utf-8"?>\n<!-- Generated by scripts/design/generate_logo.py: map pin + road + hazard dot. -->\n'
    vec = (f'<vector {A} {{x}} android:width="{{d}}dp" android:height="{{d}}dp" '
           'android:viewportWidth="108" android:viewportHeight="108">\n')
    d = RES / "drawable"
    (d / "ic_saferoute_logo.xml").write_text(
        head + vec.format(x=AAPT, d=72)
        + '<path android:pathData="M24,0 L84,0 Q108,0 108,24 L108,84 Q108,108 84,108 L24,108 Q0,108 0,84 L0,24 Q0,0 24,0 Z">'
        + gradient() + "</path>\n" + mark(1.25) + "</vector>\n", encoding="utf-8")
    (d / "ic_launcher_background.xml").write_text(
        head + vec.format(x=AAPT, d=108) + f'<path android:pathData="M0,0 L108,0 L108,108 L0,108 Z">{gradient()}</path>\n'
        + "</vector>\n", encoding="utf-8")
    (d / "ic_launcher_foreground.xml").write_text(head + vec.format(x="", d=108) + mark(1.0) + "</vector>\n",
                                                  encoding="utf-8")
    (d / "ic_launcher_monochrome.xml").write_text(
        head + vec.format(x="", d=108)
        + f'<path android:fillColor="#FFFFFF" android:fillType="evenOdd" android:pathData="{PIN} {WINDOW_PATH}"/>\n'
        + f'<group>\n  <clip-path android:pathData="{WINDOW_PATH}"/>\n'
        + f'  <path android:fillColor="#FFFFFF" android:pathData="{ROAD_PATH}"/>\n</group>\n</vector>\n',
        encoding="utf-8")
    m = RES / "mipmap-anydpi-v26"
    m.mkdir(exist_ok=True)
    icon = ('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <background android:drawable="@drawable/ic_launcher_background"/>\n'
            '    <foreground android:drawable="@drawable/ic_launcher_foreground"/>\n'
            '    <monochrome android:drawable="@drawable/ic_launcher_monochrome"/>\n</adaptive-icon>\n')
    (m / "ic_launcher.xml").write_text(icon, encoding="utf-8")
    (m / "ic_launcher_round.xml").write_text(icon, encoding="utf-8")
print("ok")
