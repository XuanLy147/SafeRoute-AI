"""Draw the welcome screen scene: a road through rice fields and limestone hills.

Writes a morning picture and a night picture (dark mode) as WebP. Everything is drawn
by this script, so there is no third-party image or licence involved.
Needs Pillow and a Chromium-based browser to render the SVG.

Usage (from repo root):
  python scripts/design/generate_welcome_scene.py frontend/app/src/main/res [browser_exe]
"""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

W, H = 1080, 1800
HY = 800            # horizon
K, F, CX = 1000.0, 1300.0, 540.0

DAY = dict(
    sky=[(0, "#8FC3E8"), (.35, "#C3E0EE"), (.62, "#F8E6CB"), (.8, "#FFD9A6")],
    sun="#FFF6DC", glow="#FFD58A", sun_at=(745, 520), sun_r=62, cloud="#FFFFFF", cloud_o=.75,
    haze="#FBE6C8", mist="#FFF3DF",
    karst=[("#B9CBD3", "#C9D5D6"), ("#8FB0B8", "#A9C2C0"), ("#5F9190", "#83AFA1"), ("#2F6F66", "#5C9A78")],
    fields=["#7DB548", "#93C254", "#A9CC5C", "#C6D25F", "#E3CF60", "#69A544", "#B7CF5D"],
    bund="#5C8F3E", row="#FFFFFF", row_o=.17,
    road="#5B6474", road_far="#A79F98", edge="#FFFFFF", verge="#8DB052", dash="#FFFFFF",
    tree=["#2C6B4A", "#3B7F52", "#4F9459"], tree_hi="#8CBF64",
    wall="#FFF1DC", roof="#D2613F", window="#7A5A48", front=["#2F7A4A", "#1F5F40"], shadow="#1E3A3A", stars=False,
    bird="#4C6473", light=None)
NIGHT = dict(DAY,
    sky=[(0, "#0B1636"), (.4, "#1B2D5E"), (.68, "#3A4C82"), (.82, "#5E6796")],
    sun="#FFF3D0", glow="#AFC0F5", sun_at=(760, 330), sun_r=48, cloud="#8FA2D6", cloud_o=.22,
    haze="#4D5C8C", mist="#7F90C4",
    karst=[("#3E4F82", "#4A5B8E"), ("#2D4072", "#3B4F80"), ("#1D3159", "#2B456C"), ("#12254A", "#1E3D59")],
    fields=["#1F4A52", "#25545A", "#2B5E5E", "#356660", "#456B5E", "#1B424D", "#30625E"],
    bund="#163945", row="#BFD4FF", row_o=.08,
    road="#2C3653", road_far="#4D5A84", edge="#D5DEFA", verge="#2B5557", dash="#E8EDFC",
    tree=["#0F2A3C", "#143447", "#1A3E4F"], tree_hi="#2F6069",
    wall="#3D4668", roof="#6B4450", window="#FFD27A", front=["#0E2B38", "#0A2030"], shadow="#050B1C", stars=True,
    bird=None, light="#FFE2A0")


FIELD_SEED = 8


def mix(a, b, t):
    pa, pb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def proj(X, Z):
    return CX + X / Z, HY + K / Z


def road_x(Z):
    u = math.log(Z)
    return Z * (-60 + 40 * u + (250 - 38 * u) * math.sin(2.55 * u - .75))


def road_edge(Z, off):
    e = 1e-3
    dx, dz = road_x(Z + e) - road_x(Z - e), 2 * e * F
    n = math.hypot(dx, dz)
    return proj(road_x(Z) + off * dz / n, max(.5, Z - off * dx / n / F))


def pts(seq):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in seq) + " Z"


def strip(z0, z1, a, b, n=160):
    zs = [z0 * (z1 / z0) ** (i / n) for i in range(n + 1)]
    return pts([road_edge(z, a) for z in zs] + [road_edge(z, b) for z in reversed(zs)])


def noise(rng, octaves=5, base=5, x1=W + 80):
    tables = [[rng.uniform(-1, 1) for _ in range(base * 2 ** o + 3)] for o in range(octaves)]

    def at(x):
        v, amp = 0, 1
        for o, tb in enumerate(tables):
            p = max(0, min(.99999, (x + 40) / x1)) * base * 2 ** o
            i, t = int(p), p - int(p)
            t = t * t * (3 - 2 * t)
            v += amp * (tb[i] + (tb[i + 1] - tb[i]) * t)
            amp *= .5
        return v
    return at


def ridge(rng, peaks, foot, rough):
    nz = noise(rng)
    out = []
    for x in range(-40, W + 41, 5):
        h = 0
        for cx, w, ht, p in peaks:
            d = abs(x + nz(x * .7 + 100) * w * .06 - cx) / w
            if d < 1:
                h = max(h, ht * (1 - d ** p) ** .8)
        out.append((x, foot - h - nz(x) * rough * min(1, h / 60)))
    return out


def blob(rng, x, y, r, fill, extra=""):
    n = 9
    ps = []
    for i in range(n):
        a = 2 * math.pi * i / n
        q = r * rng.uniform(.82, 1.12)
        ps.append((x + math.cos(a) * q, y + math.sin(a) * q * .86))
    d = f"M{(ps[0][0] + ps[-1][0]) / 2:.1f},{(ps[0][1] + ps[-1][1]) / 2:.1f}"
    for i in range(n):
        a, b = ps[i], ps[(i + 1) % n]
        d += f" Q{a[0]:.1f},{a[1]:.1f} {(a[0] + b[0]) / 2:.1f},{(a[1] + b[1]) / 2:.1f}"
    return f'<path d="{d}Z" fill="{fill}" {extra}/>'


def tree(rng, c, x, y, s, far):
    col = [mix(t, c["haze"], far) for t in c["tree"]]
    hi = mix(c["tree_hi"], c["haze"], far)
    o = f'<ellipse cx="{x - s * .5:.1f}" cy="{y:.1f}" rx="{s * 1.1:.1f}" ry="{s * .16:.1f}" fill="{c["shadow"]}" opacity=".22"/>'
    o += f'<path d="M{x - s * .06:.1f},{y:.1f} L{x - s * .03:.1f},{y - s:.1f} L{x + s * .04:.1f},{y - s:.1f} L{x + s * .07:.1f},{y:.1f}Z" fill="{mix("#5A4632", c["haze"], far + .1)}"/>'
    for dx, dy, r, k in [(-.42, -.85, .42, 0), (.4, -.8, .4, 0), (0, -1.2, .52, 1), (-.2, -.75, .42, 1), (.24, -1.05, .36, 2)]:
        o += blob(rng, x + dx * s, y + dy * s, r * s, col[k])
    return o + blob(rng, x + .3 * s, y - 1.35 * s, .2 * s, hi, 'opacity=".75"')


def palm(c, x, y, s, far, lean=.18):
    trunk, leaf = mix("#7A6148", c["haze"], far), [mix(t, c["haze"], far) for t in c["tree"]]
    tx, ty = x + lean * s, y - s
    o = f'<path d="M{x},{y} Q{x + lean * s * .2:.1f},{y - s * .6:.1f} {tx:.1f},{ty:.1f}" stroke="{trunk}" stroke-width="{s * .055:.1f}" fill="none" stroke-linecap="round"/>'
    for i, a in enumerate([200, 165, 235, 130, 270, 305, 340, 15, 50]):
        r = math.radians(a)
        L = s * (.52 if a not in (130, 50) else .42)
        ex, ey = tx + math.cos(r) * L, ty + math.sin(r) * L * .55 + s * .16
        mx, my = tx + math.cos(r) * L * .55, ty + math.sin(r) * L * .6 - s * .12
        o += (f'<path d="M{tx:.1f},{ty:.1f} Q{mx:.1f},{my:.1f} {ex:.1f},{ey:.1f} Q{mx:.1f},{my + s * .13:.1f} {tx:.1f},{ty + s * .03:.1f}Z" fill="{leaf[i % 3]}"/>')
    return o


def house(c, x, y, s, far, night):
    wall, roof = mix(c["wall"], c["haze"], far), mix(c["roof"], c["haze"], far)
    o = f'<rect x="{x - s * .5:.1f}" y="{y - s * .42:.1f}" width="{s:.1f}" height="{s * .42:.1f}" fill="{wall}"/>'
    o += f'<rect x="{x - s * .5:.1f}" y="{y - s * .42:.1f}" width="{s * .4:.1f}" height="{s * .42:.1f}" fill="{c["shadow"]}" opacity=".12"/>'
    o += f'<path d="M{x - s * .64:.1f},{y - s * .4:.1f} L{x - s * .42:.1f},{y - s * .76:.1f} L{x + s * .42:.1f},{y - s * .76:.1f} L{x + s * .64:.1f},{y - s * .4:.1f}Z" fill="{roof}"/>'
    for dx in (-.32, .02, .27):
        o += f'<rect x="{x + dx * s:.1f}" y="{y - s * .28:.1f}" width="{s * .13:.1f}" height="{s * .16:.1f}" fill="{c["window"] if night else mix(c["window"], c["haze"], far)}"/>'
    return o


def rider(c, x, y, s, night):
    """Motorbike and rider seen from behind; y is the ground line."""
    o = f'<ellipse cx="{x - s * .16}" cy="{y}" rx="{s * .42}" ry="{s * .07}" fill="{c["shadow"]}" opacity=".35"/>'
    if night:
        o += f'<ellipse cx="{x + s * .3}" cy="{y - s * 1.25}" rx="{s * .42}" ry="{s * .75}" fill="#FFE9AE" opacity=".42" transform="rotate(16 {x + s * .3} {y - s * 1.25})" filter="url(#b30)"/>'
    p = lambda d, f, e="": f'<path d="{d}" fill="{f}" {e}/>'
    g = f'<g transform="translate({x} {y}) scale({s / 100})">'
    g += '<rect x="-6" y="-34" width="12" height="34" rx="5" fill="#20242E"/>'
    g += p("M-13,-46 Q0,-54 13,-46 L10,-20 Q0,-15 -10,-20Z", "#C93C31")
    g += '<rect x="-8" y="-37" width="16" height="6" rx="3" fill="#FFB199"/><rect x="-7" y="-28" width="14" height="8" rx="1.5" fill="#F4F6FA"/>'
    g += p("M-13,-50 L-23,-24 L-16,-20 L-7,-44Z M13,-50 L23,-24 L16,-20 L7,-44Z", "#2B3A5C")
    g += p("M-40,-79 L-27,-74 M40,-79 L27,-74", "none", 'stroke="#20242E" stroke-width="3.4" stroke-linecap="round"')
    g += '<ellipse cx="-31" cy="-90" rx="5.5" ry="4" fill="#20242E"/><ellipse cx="31" cy="-90" rx="5.5" ry="4" fill="#20242E"/>'
    g += p("M-28,-87 L-25,-76 M28,-87 L25,-76", "none", 'stroke="#20242E" stroke-width="2"')
    g += p("M-19,-92 Q-32,-84 -33,-70 L-27,-68 L-14,-78Z M19,-92 Q32,-84 33,-70 L27,-68 L14,-78Z", "#1F4DB8")
    g += p("M-19,-93 Q0,-103 19,-93 L15,-46 Q0,-41 -15,-46Z", "#2F66DB")
    g += p("M4,-99 Q14,-98 19,-93 L15,-46 Q10,-43 5,-43Z", "#5C8BF0")
    g += '<rect x="-15" y="-73" width="30" height="5" rx="1" fill="#FFE27A"/><rect x="-5" y="-103" width="10" height="9" fill="#C99572"/>'
    g += p("M-13,-105 Q-14,-124 0,-125 Q14,-124 13,-105 Q0,-100 -13,-105Z", "#FFFFFF")
    g += p("M4,-125 Q14,-122 13,-105 Q9,-103 4,-102.500Z", "#FFE9C9")
    g += '<rect x="-13" y="-113" width="26" height="4" fill="#F0A33A"/>'
    return o + g + "</g>"


def sign(c, x, y, s):
    o = f'<ellipse cx="{x - s * .3}" cy="{y}" rx="{s * .5}" ry="{s * .06}" fill="{c["shadow"]}" opacity=".3"/>'
    o += f'<rect x="{x - s * .04}" y="{y - s * 1.7}" width="{s * .08}" height="{s * 1.7}" fill="#C9D0DC"/><rect x="{x - s * .04}" y="{y - s * 1.7}" width="{s * .03}" height="{s * 1.7}" fill="#8F9AAD"/>'
    t = lambda k, f: (f'<path d="M{x},{y - s * 2.25 + (1 - k) * s * .34} L{x + s * .56 * k},{y - s * 1.27 - (1 - k) * s * .17} L{x - s * .56 * k},{y - s * 1.27 - (1 - k) * s * .17}Z" '
                      f'fill="{f}" stroke="{f}" stroke-width="{s * .13 * k}" stroke-linejoin="round"/>')
    o += t(1, "#D8392B") + t(.68, "#FFC928")
    return o + (f'<path d="M{x},{y - s * 1.82} L{x},{y - s * 1.6}" stroke="#3A2600" stroke-width="{s * .085}" stroke-linecap="round"/>'
                f'<circle cx="{x}" cy="{y - s * 1.44}" r="{s * .05}" fill="#3A2600"/>')


def scene(c, night, seed=11):
    rng = random.Random(seed)
    sx, sy = c["sun_at"]
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>'
    s += f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="{HY / .8}" gradientUnits="userSpaceOnUse">' + "".join(f'<stop offset="{a}" stop-color="{b}"/>' for a, b in c["sky"]) + "</linearGradient>"
    s += f'<radialGradient id="glow"><stop offset="0" stop-color="{c["glow"]}" stop-opacity="{.55 if night else .95}"/><stop offset=".35" stop-color="{c["glow"]}" stop-opacity="{.18 if night else .45}"/><stop offset="1" stop-color="{c["glow"]}" stop-opacity="0"/></radialGradient>'
    s += '<linearGradient id="beam" x1="0" y1="1" x2="0.3" y2="0"><stop offset="0" stop-color="#FFE9AE" stop-opacity=".6"/><stop offset="1" stop-color="#FFE9AE" stop-opacity="0"/></linearGradient>'
    s += '<filter id="b6" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="9"/></filter><filter id="b30" x="-50%" y="-150%" width="200%" height="400%"><feGaussianBlur stdDeviation="26 14"/></filter><filter id="b3"><feGaussianBlur stdDeviation="2.4"/></filter>'
    s += f'<linearGradient id="near" x1="0" y1="{HY}" x2="0" y2="{H}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{c["haze"]}" stop-opacity=".85"/><stop offset=".16" stop-color="{c["haze"]}" stop-opacity=".28"/><stop offset=".45" stop-color="{c["haze"]}" stop-opacity="0"/></linearGradient>'
    s += f'<linearGradient id="roadg" x1="0" y1="{HY}" x2="0" y2="{H}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{c["road_far"]}"/><stop offset=".35" stop-color="{mix(c["road"], c["road_far"], .25)}"/><stop offset="1" stop-color="{c["road"]}"/></linearGradient></defs>'
    s += f'<rect width="{W}" height="{H}" fill="url(#sky)"/>'
    if c["stars"]:
        for _ in range(95):
            y = rng.uniform(0, 520)
            s += f'<circle cx="{rng.uniform(0, W):.0f}" cy="{y:.0f}" r="{rng.choice([1.4, 1.8, 2.6])}" fill="#fff" opacity="{(1 - y / 620) * rng.uniform(.4, 1):.2f}"/>'
    s += f'<circle cx="{sx}" cy="{sy}" r="{360 if night else 620}" fill="url(#glow)"/><circle cx="{sx}" cy="{sy}" r="{c["sun_r"]}" fill="{c["sun"]}"/>'
    # long, soft clouds
    for x, y, w, h in [(190, 215, 230, 26), (320, 245, 260, 20), (120, 262, 170, 16), (860, 150, 190, 18), (960, 178, 210, 16), (610, 372, 190, 11), (430, 392, 160, 9), (960, 430, 170, 10)]:
        s += f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{c["cloud"]}" opacity="{c["cloud_o"]}" filter="url(#b6)"/>'
    if c["bird"]:
        for x, y, k in [(395, 318, 17), (440, 296, 13), (352, 292, 11), (478, 326, 10)]:
            s += f'<path d="M{x - k},{y - k * .3} Q{x - k * .45},{y - k * .75} {x},{y} Q{x + k * .45},{y - k * .75} {x + k},{y - k * .3}" stroke="{c["bird"]}" stroke-width="{k * .19:.1f}" fill="none" stroke-linecap="round"/>'
    # limestone hills, far to near
    layers = [
        ([(120, 190, 250, 2.2), (330, 150, 190, 2.4), (560, 200, 215, 2.2), (800, 160, 170, 2.4), (985, 200, 260, 2.2)], 12),
        ([(20, 170, 300, 2.6), (235, 120, 235, 2.8), (455, 140, 150, 2.4), (640, 110, 120, 2.6), (905, 130, 245, 2.8), (1080, 150, 330, 2.6)], 16),
        ([(-10, 150, 395, 3), (140, 105, 260, 3), (300, 95, 130, 2.6), (850, 90, 150, 2.6), (985, 110, 330, 3.2), (1100, 110, 260, 3)], 18),
        ([(-30, 135, 270, 3), (95, 85, 120, 2.6), (1000, 80, 120, 2.6), (1095, 110, 235, 3)], 14)]
    for i, (peaks, rough) in enumerate(layers):
        line = ridge(rng, peaks, HY + 14, rough)
        body = pts([(-40, HY + 40)] + line + [(W + 40, HY + 40)])
        dark, lit = c["karst"][i]
        top = min(y for _, y in line)
        s += f'<linearGradient id="k{i}" x1="0" y1="{top:.0f}" x2="0" y2="{HY + 14}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{lit}"/><stop offset=".6" stop-color="{mix(lit, c["haze"], .25)}"/><stop offset="1" stop-color="{mix(lit, c["haze"], .8)}"/></linearGradient>'
        s += f'<linearGradient id="d{i}" x1="0" y1="{top:.0f}" x2="0" y2="{HY + 14}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{dark}"/><stop offset=".6" stop-color="{mix(dark, c["haze"], .22)}"/><stop offset="1" stop-color="{mix(dark, c["haze"], .78)}"/></linearGradient>'
        s += f'<clipPath id="c{i}"><path d="{body}"/></clipPath><path d="{body}" fill="url(#k{i})"/><g clip-path="url(#c{i})">'
        for cx, w, ht, _ in peaks:  # shaded flank away from the light
            side = -1 if cx < sx else 1
            nz = noise(rng, 4, 6, 1.0)
            edge = [(cx + side * (-w * .04 + w * .2 * t + rng.uniform(-1, 1) * w * .035), HY + 30 - (ht + 40) * (1 - t)) for t in [j / 14 for j in range(15)]]
            s += f'<path d="{pts(edge + [(cx + side * w * 1.02, HY + 30), (cx + side * w * 1.02, HY - ht - 40)])}" fill="url(#d{i})" opacity=".75" filter="url(#b6)"/>'
        if i >= 1:  # tufts of forest
            tufts = []
            for _ in range([0, 520, 900, 700][i]):
                x, y0 = rng.choice(line)
                tufts.append((y0 + abs(rng.gauss(0, 1)) * 120 + rng.uniform(0, 8), x))
            for y, x in sorted(tufts):
                k = max(0, min(1, (y - top) / (HY - top)))
                q = rng.uniform(5, 9 + 2 * i)
                fade = .06 + .74 * k ** 1.4
                s += blob(rng, x, y, q, mix(mix(dark, lit, rng.uniform(.1, .55)), c["haze"], fade), 'opacity=".8"')
                s += blob(rng, x + (q * .28 if x < sx else -q * .28), y - q * .3, q * .6, mix(mix(lit, c["tree_hi"], rng.uniform(.05, .4)), c["haze"], fade), 'opacity=".75"')
        s += "</g>"
        s += "".join(f'<ellipse cx="{rng.uniform(0, W):.0f}" cy="{HY - 4 - (3 - i) * 16}" rx="{rng.uniform(220, 420):.0f}" ry="{rng.uniform(12, 24):.0f}" fill="{c["mist"]}" opacity="{.5 if night else .8}" filter="url(#b30)"/>' for _ in range(3))
    # the valley floor: rice fields in true perspective
    s += f'<rect y="{HY + 6}" width="{W}" height="{H - HY}" fill="{c["bund"]}"/>'
    keep, rng = rng, random.Random(FIELD_SEED)
    z, rows = .78, []
    while z < 34:
        rows.append(z)
        z *= rng.uniform(1.17, 1.33)
    skew = lambda X, Z: Z + .00016 * X
    for a, b in zip(rows, rows[1:]):
        X = -1000 * b
        while X < 1000 * b:
            wd = rng.uniform(260, 620) * (b ** .75)
            j = lambda: rng.uniform(-.025, .025) * a
            q = [(X, skew(X * .3, a) + j()), (X + wd, skew((X + wd) * .3, a) + j()), (X + wd + 30, skew((X + wd) * .3, b) + j()), (X + 30, skew(X * .3, b) + j())]
            gap = 7 * a ** .4
            q = [(q[0][0] + gap, q[0][1] + .008 * a), (q[1][0] - gap, q[1][1] + .008 * a), (q[2][0] - gap, q[2][1] - .008 * a), (q[3][0] + gap, q[3][1] - .008 * a)]
            sc = [proj(x, max(.55, zz)) for x, zz in q]
            if max(p[0] for p in sc) > -20 and min(p[0] for p in sc) < W + 20:
                s += f'<path d="{pts(sc)}" fill="{rng.choice(c["fields"])}"/>'
                if a < 9:
                    n = int(wd / (24 * a ** .55))
                    d = ""
                    for m in range(1, n):
                        t = m / n
                        p0 = proj(q[0][0] + (q[1][0] - q[0][0]) * t, max(.55, q[0][1] + (q[1][1] - q[0][1]) * t))
                        p1 = proj(q[3][0] + (q[2][0] - q[3][0]) * t, max(.55, q[3][1] + (q[2][1] - q[3][1]) * t))
                        d += f"M{p0[0]:.1f},{p0[1]:.1f}L{p1[0]:.1f},{p1[1]:.1f}"
                    s += f'<path d="{d}" stroke="{c["row"]}" stroke-opacity="{c["row_o"]}" stroke-width="{max(.8, 3.4 / a):.1f}" stroke-dasharray="{9 / a ** .5:.1f} {5 / a ** .5:.1f}"/>'
            X += wd
    rng = keep
    s += f'<rect y="{HY + 6}" width="{W}" height="{H - HY}" fill="url(#near)"/>'
    for x, y, w, h, o in [(200, HY + 6, 420, 20, .9), (640, HY + 2, 460, 18, .9), (980, HY + 8, 380, 20, .85), (420, HY + 34, 300, 9, .45), (860, HY + 40, 260, 8, .4)]:
        s += f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{c["mist"]}" opacity="{o * (.55 if night else 1):.2f}" filter="url(#b30)"/>'
    # road
    hw, zmax = 178, 26
    s += f'<path d="{strip(.6, zmax, -hw * 1.2, hw * 1.2)}" fill="{c["shadow"]}" opacity=".16" transform="translate(-7 6)" filter="url(#b3)"/>'
    s += f'<path d="{strip(.6, zmax, -hw * 1.17, hw * 1.17)}" fill="{c["verge"]}"/><path d="{strip(.6, zmax, -hw, hw)}" fill="url(#roadg)"/>'
    for side in (-1, 1):
        s += f'<path d="{strip(.6, 11, side * hw * .9, side * hw * .865)}" fill="{c["edge"]}" opacity=".85"/>'
    # evenly spaced dashes along the ground
    z, on = .62, True
    while z < 12:
        dz = .17 if on else .2
        if on:
            s += f'<path d="{strip(z, z + dz, -5.500, 5.500, 10)}" fill="{c["dash"]}" opacity="{max(.35, 1 - z / 14):.2f}"/>'
        z, on = z + dz, not on
    # things standing in the fields, far to near
    items = []
    for X, Z, kind, size in [(-3300, 13, "t", 620), (-4300, 13.500, "h", 560), (-2600, 12.500, "h", 480), (-2000, 13, "t", 560), (5300, 12.500, "t", 640), (4500, 12.800, "h", 560), (3700, 12, "t", 560), (6100, 12, "h", 500), (6300, 11.500, "p", 900), (-5200, 12, "p", 900), (-4800, 11.500, "t", 600),
                             (1900, 6.200, "t", 270), (2250, 6, "t", 230), (-2250, 5.600, "p", 520), (-2050, 5.500, "p", 420), (-1500, 7.800, "t", 260), (2150, 4.400, "h", 330), (2450, 4.200, "p", 560), (1850, 4.250, "t", 220)]:
        items.append((Z, X, kind, size))
    for Z, X, kind, size in sorted(items, reverse=True):
        x, y = proj(X, Z)
        far = min(.62, Z / 22)
        k = size / Z
        s += {"t": lambda: tree(rng, c, x, y, k, far), "h": lambda: house(c, x, y, k, far * .7, night), "p": lambda: palm(c, x, y, k, far, rng.choice([-.2, .18, .26]))}[kind]()
    x, y = road_edge(2.05, hw * 1.42)
    s += sign(c, x, y, 78)
    x, y = road_edge(1.62, hw * .47)
    s += rider(c, x, y, 128, night)
    # grass at the very front
    for col, n, hgt, y0 in [(c["front"][0], 120, 105, H + 12), (c["front"][1], 150, 70, H + 14)]:
        for _ in range(n):
            x = rng.choice([rng.gauss(0, 120), rng.gauss(W, 170)])
            h = hgt * rng.uniform(.5, 1.25) * max(.25, 1 - min(abs(x), abs(W - x)) / 420)
            lean = rng.uniform(-28, 28)
            s += f'<path d="M{x - 6:.0f},{y0} Q{x + lean * .2:.0f},{y0 - h * .6:.0f} {x + lean:.0f},{y0 - h:.0f} Q{x + lean * .5 + 6:.0f},{y0 - h * .5:.0f} {x + 7:.0f},{y0}Z" fill="{col}"/>'
    return s + "</svg>"


def render(svg, target, browser):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, shot = Path(tmp, "scene.html"), Path(tmp, "scene.png")
        page.write_text(f'<html><body style="margin:0">{svg}</body></html>', encoding="utf-8")
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile",
                        f"--window-size={W},{H}", f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=90)
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.open(shot).convert("RGB").save(target, "WEBP", quality=86, method=6)
    print(target.name, target.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    res = Path(sys.argv[1])
    exe = sys.argv[2] if len(sys.argv) > 2 else r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    render(scene(DAY, False), res / "drawable-nodpi" / "welcome_scene.webp", exe)
    render(scene(NIGHT, True), res / "drawable-night-nodpi" / "welcome_scene.webp", exe)
