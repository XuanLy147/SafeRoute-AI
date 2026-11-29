"""Generate the SafeRoute logo from one geometry: shield + road + hazard dot.

Usage (from repo root):
  python scripts/design/generate_logo.py <preview_dir> frontend/app/src/main/res

Writes preview.html (open in a browser) and, when a res dir is given, the
in-app logo, adaptive launcher icon layers and themed monochrome icon.
Edit colours (BG_STOPS, NAVY, AMBER) or geometry (SHIELD, P, W_*, DOT) here.
"""
import math
import sys
from pathlib import Path

OUT = Path(sys.argv[1])          # preview dir
RES = Path(sys.argv[2]) if len(sys.argv) > 2 else None  # android res dir

BG_STOPS = [(0, "#1D4ED8"), (0.55, "#2563EB"), (1, "#06B6D4")]
NAVY = "#1E3A8A"
AMBER = "#F59E0B"
WHITE = "#FFFFFF"

SHIELD = "M54,24.5 C61.5,29 69.5,31 77.5,31.5 L77.5,51.5 C77.5,66.8 67.6,77.6 54,83.5 C40.4,77.6 30.5,66.8 30.5,51.5 L30.5,31.5 C38.5,31 46.5,29 54,24.5 Z"
# Road centre: cubic bezier from bottom (near) to top (far)
P = [(50.0, 90.0), (44.0, 67.0), (66.0, 62.0), (58.5, 33.0)]
W_NEAR, W_FAR = 18.0, 3.6
DOT = (69.5, 33.0, 6.0)


def bez(t):
    u = 1 - t
    x = u**3 * P[0][0] + 3 * u * u * t * P[1][0] + 3 * u * t * t * P[2][0] + t**3 * P[3][0]
    y = u**3 * P[0][1] + 3 * u * u * t * P[1][1] + 3 * u * t * t * P[2][1] + t**3 * P[3][1]
    return x, y


def deriv(t):
    u = 1 - t
    dx = 3 * u * u * (P[1][0] - P[0][0]) + 6 * u * t * (P[2][0] - P[1][0]) + 3 * t * t * (P[3][0] - P[2][0])
    dy = 3 * u * u * (P[1][1] - P[0][1]) + 6 * u * t * (P[2][1] - P[1][1]) + 3 * t * t * (P[3][1] - P[2][1])
    n = math.hypot(dx, dy)
    return dx / n, dy / n


def width(t):
    return W_NEAR + (W_FAR - W_NEAR) * t


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def ribbon(t0, t1, wscale, steps=40):
    left, right = [], []
    for i in range(steps + 1):
        t = t0 + (t1 - t0) * i / steps
        x, y = bez(t)
        dx, dy = deriv(t)
        nx, ny = -dy, dx
        w = width(t) * wscale / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    pts = left + right[::-1]
    return "M" + " L".join(f"{f(a)},{f(b)}" for a, b in pts) + " Z"


ROAD = ribbon(0.0, 1.0, 1.0)
# Dashed centre line: dashes shrink with distance (perspective)
DASHES = []
t = 0.06
while t < 0.9:
    length = 0.11 * (1 - 0.55 * t)
    DASHES.append(ribbon(t, min(t + length, 0.93), 0.12, steps=8))
    t += length * 1.9
DASH = " ".join(DASHES)


def circle(cx, cy, r):
    return f"M{f(cx - r)},{f(cy)} a{f(r)},{f(r)} 0,1 0,{f(2 * r)},0 a{f(r)},{f(r)} 0,1 0,{f(-2 * r)},0 Z"


DOT_PATH = circle(*DOT)
DOT_RING = circle(DOT[0], DOT[1], DOT[2] + 2.4)


_n=[0]
def svg(scale=1.0, mask="square", mono=False):
    _n[0]+=1; k=str(_n[0])
    grad = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in BG_STOPS)
    clip = {"square": '<rect x="0" y="0" width="108" height="108" rx="24"/>',
            "circle": '<circle cx="54" cy="54" r="36"/>'}[mask]
    vb = "18 18 72 72" if mask == "circle" else "0 0 108 108"
    tr = f'transform="translate(54 54) scale({scale}) translate(-54 -54)"'
    if mono:
        body = (f'<g {tr}><path d="{SHIELD}" fill="none" stroke="#fff" stroke-width="3.6" stroke-linejoin="round"/>'
                f'<clipPath id="s"><path d="{SHIELD}"/></clipPath><path d="{ROAD}" fill="#fff" clip-path="url(#s)"/>'
                f'<path d="{DOT_PATH}" fill="#fff"/></g>')
        bg = '<rect width="108" height="108" fill="#334155"/>'
    else:
        body = (f'<g {tr}><path d="{SHIELD}" fill="{WHITE}"/>'
                f'<clipPath id="s"><path d="{SHIELD}"/></clipPath>'
                f'<g clip-path="url(#s)"><path d="{ROAD}" fill="{NAVY}"/><path d="{DASH}" fill="{WHITE}"/></g>'
                f'<path d="{DOT_RING}" fill="{WHITE}"/><path d="{DOT_PATH}" fill="{AMBER}"/></g>')
        bg = '<rect width="108" height="108" fill="url(#g)"/>'
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="216" height="216">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">{grad}</linearGradient>'
            f'<clipPath id="m">{clip}</clipPath></defs><g clip-path="url(#m)">{bg}{body}</g></svg>')
    return out.replace('id="g"','id="g'+k+'"').replace('url(#g)','url(#g'+k+')').replace('id="s"','id="s'+k+'"').replace('url(#s)','url(#s'+k+')').replace('id="m"','id="m'+k+'"').replace('url(#m)','url(#m'+k+')')


OUT.mkdir(parents=True, exist_ok=True)
html = ['<html><body style="margin:0;padding:24px;background:#e5e7eb;font-family:sans-serif">',
        '<div style="display:flex;gap:28px;align-items:end;flex-wrap:wrap">']
for label, s in [("in-app 216px", svg(1.32)), ("launcher circle", svg(1.0, "circle")),
                 ("themed mono", svg(1.0, "circle", True))]:
    html.append(f'<div style="text-align:center">{s}<div>{label}</div></div>')
small = svg(1.32).replace('width="216" height="216"', 'width="48" height="48"')
smaller = svg(1.32).replace('width="216" height="216"', 'width="32" height="32"')
html.append(f'<div style="text-align:center">{small} {smaller}<div>48/32px</div></div>')
dark = svg(1.32).replace('width="216" height="216"', 'width="96" height="96"')
html.append(f'<div style="background:#0c1423;padding:16px;border-radius:12px;color:#fff;text-align:center">{dark}<div>dark</div></div>')
html.append("</div></body></html>")
(OUT / "preview.html").write_text("".join(html), encoding="utf-8")

if RES:
    A = 'xmlns:android="http://schemas.android.com/apk/res/android"'
    AAPT = 'xmlns:aapt="http://schemas.android.com/aapt"'

    def gradient(x0, y0, x1, y1):
        items = "".join(f'<item android:offset="{o}" android:color="{c}"/>' for o, c in BG_STOPS)
        return (f'<aapt:attr name="android:fillColor"><gradient android:type="linear" android:startX="{x0}" '
                f'android:startY="{y0}" android:endX="{x1}" android:endY="{y1}">{items}</gradient></aapt:attr>')

    def mark(scale):
        return (f'<group android:pivotX="54" android:pivotY="54" android:scaleX="{scale}" android:scaleY="{scale}">\n'
                f'  <path android:fillColor="{WHITE}" android:pathData="{SHIELD}"/>\n'
                f'  <group>\n    <clip-path android:pathData="{SHIELD}"/>\n'
                f'    <path android:fillColor="{NAVY}" android:pathData="{ROAD}"/>\n'
                f'    <path android:fillColor="{WHITE}" android:pathData="{DASH}"/>\n  </group>\n'
                f'  <path android:fillColor="{WHITE}" android:pathData="{DOT_RING}"/>\n'
                f'  <path android:fillColor="{AMBER}" android:pathData="{DOT_PATH}"/>\n</group>\n')

    head = '<?xml version="1.0" encoding="utf-8"?>\n<!-- Generated SafeRoute mark: shield + road + hazard dot. -->\n'
    vec = f'<vector {A} {{x}} android:width="{{d}}dp" android:height="{{d}}dp" android:viewportWidth="108" android:viewportHeight="108">\n'
    d = RES / "drawable"
    (d / "ic_saferoute_logo.xml").write_text(
        head + vec.format(x=AAPT, d=72) +
        f'<path android:pathData="M24,0 L84,0 Q108,0 108,24 L108,84 Q108,108 84,108 L24,108 Q0,108 0,84 L0,24 Q0,0 24,0 Z">'
        f'{gradient(0, 0, 108, 108)}</path>\n' + mark(1.32) + "</vector>\n", encoding="utf-8")
    (d / "ic_launcher_background.xml").write_text(
        head + vec.format(x=AAPT, d=108) +
        f'<path android:pathData="M0,0 L108,0 L108,108 L0,108 Z">{gradient(0, 0, 108, 108)}</path>\n</vector>\n',
        encoding="utf-8")
    (d / "ic_launcher_foreground.xml").write_text(head + vec.format(x="", d=108) + mark(1.0) + "</vector>\n",
                                                  encoding="utf-8")
    (d / "ic_launcher_monochrome.xml").write_text(
        head + vec.format(x="", d=108) +
        f'<path android:strokeColor="#FFFFFF" android:strokeWidth="3.6" android:strokeLineJoin="round" android:pathData="{SHIELD}"/>\n'
        f'<group>\n  <clip-path android:pathData="{SHIELD}"/>\n  <path android:fillColor="#FFFFFF" android:pathData="{ROAD}"/>\n</group>\n'
        f'<path android:fillColor="#FFFFFF" android:pathData="{DOT_PATH}"/>\n</vector>\n', encoding="utf-8")
    m = RES / "mipmap-anydpi-v26"
    m.mkdir(exist_ok=True)
    icon = ('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <background android:drawable="@drawable/ic_launcher_background"/>\n'
            '    <foreground android:drawable="@drawable/ic_launcher_foreground"/>\n'
            '    <monochrome android:drawable="@drawable/ic_launcher_monochrome"/>\n</adaptive-icon>\n')
    (m / "ic_launcher.xml").write_text(icon, encoding="utf-8")
    (m / "ic_launcher_round.xml").write_text(icon, encoding="utf-8")
print("ok")
