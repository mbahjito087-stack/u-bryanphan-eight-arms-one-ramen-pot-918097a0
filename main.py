#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A single square illustration drawn entirely with the Python standard
library: a very focused octopus chef running a busy ramen counter.
Everything is painted into a supersampled pixel buffer and encoded as
PNG by hand (zlib + struct), so the result is deterministic.
"""

import math
import os
import struct
import zlib

OUT = 1024          # final image is OUT x OUT
SS = 2              # supersampling factor for smooth edges
W = OUT * SS
H = OUT * SS


def C(hexcode):
    """'#rrggbb' -> (r, g, b)."""
    h = hexcode.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """A tiny painter: scanline fills, thick strokes, alpha dabs."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level -----------------------------------------------------
    def _span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = y * self.w * 3
        if alpha >= 255:
            chunk = bytes(col) * (x1 - x0 + 1)
            self.px[row + x0 * 3: row + (x1 + 1) * 3] = chunk
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            for x in range(x0, x1 + 1):
                i = row + x * 3
                self.px[i] = int(self.px[i] * ia + col[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * ia + col[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * ia + col[2] * a)

    # -- shapes (coordinates are in final-image units) -----------------
    def rect(self, x, y, w, h, col, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, col, alpha)

    def vgrad(self, x, y, w, h, top, bottom):
        for i in range(int(h * SS)):
            t = i / max(1, int(h * SS) - 1)
            self._span(int(y * SS) + i, x * SS, (x + w) * SS - 1,
                       mix(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            fy = (yy / SS - cy) / ry
            if abs(fy) > 1:
                continue
            dx = rx * math.sqrt(1 - fy * fy)
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS, col, alpha)

    def circle(self, cx, cy, r, col, alpha=255):
        self.ellipse(cx, cy, r, r, col, alpha)

    def ring(self, cx, cy, r, width, col, alpha=255, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0) * r / 6))
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(t), cy + r * math.sin(t),
                        width / 2, col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            fy = yy / SS
            hits = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= fy < yy2) or (yy2 <= fy < yy1):
                    hits.append(x1 + (fy - yy1) / (yy2 - yy1) * (x2 - x1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(yy, hits[i] * SS, hits[i + 1] * SS, col, alpha)

    def stroke(self, pts, width, col, alpha=255, taper=1.0):
        """Thick polyline with round joints; taper shrinks the far end."""
        total = 0.0
        segs = []
        for i in range(len(pts) - 1):
            d = math.hypot(pts[i + 1][0] - pts[i][0],
                           pts[i + 1][1] - pts[i][1])
            segs.append(d)
            total += d
        done = 0.0
        for i, d in enumerate(segs):
            steps = max(2, int(d / 3))
            for s in range(steps + 1):
                t = s / steps
                x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t
                y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t
                frac = (done + d * t) / total if total else 0
                r = width / 2 * (1 - (1 - taper) * frac)
                self.circle(x, y, max(1.2, r), col, alpha)
            done += d


def bez(p0, p1, p2, p3, n=40):
    """Cubic Bezier sampled into a polyline."""
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = (u**3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t**3 * p3[0])
        y = (u**3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t**3 * p3[1])
        pts.append((x, y))
    return pts


def join(*curves):
    pts = []
    for c in curves:
        pts.extend(c[1:] if pts else c)
    return pts


# ---------------------------------------------------------------- palette
INK = C('#3b2320')        # warm dark outline
CREAM = C('#fff3dd')
PAPER = C('#ffe9c4')
WALL_HI = C('#ffd9a0')
WALL_LO = C('#f7b267')
WOOD = C('#9c5a33')
WOOD_D = C('#77401f')
WOOD_L = C('#c07f4a')
RED = C('#d64541')
RED_D = C('#a9322e')
TEAL = C('#1f7a72')
TEAL_D = C('#14554f')
GOLD = C('#f2b33d')
SKIN = C('#ff8f6b')       # octopus coral
SKIN_L = C('#ffb08a')
SKIN_D = C('#e56b4a')
SUCKER = C('#ffd9c2')
BROTH = C('#f6c453')
NOODLE = C('#ffe3a3')
GREEN = C('#4da34d')
GREEN_L = C('#7cc46a')
WHITE = C('#fffaf0')
STEAM = C('#ffffff')


def steam_curl(cv, x, y, size, alpha=120, flip=1):
    """A lazy S of steam made from fading soft circles."""
    for i in range(16):
        t = i / 15
        cx = x + flip * math.sin(t * math.pi * 1.6) * size * 0.32
        cy = y - t * size * 1.9
        r = size * (0.16 + 0.30 * t)
        cv.circle(cx, cy, r, STEAM, int(alpha * (1 - t * 0.75)))


def lantern(cv, x, y, r, col, glow=True):
    if glow:
        cv.circle(x, y, r * 2.1, GOLD, 26)
        cv.circle(x, y, r * 1.55, GOLD, 34)
    cv.stroke([(x, 0), (x, y - r)], 5, INK)
    cv.ellipse(x, y, r * 0.82, r, col)
    for k in (-0.55, -0.28, 0.0, 0.28, 0.55):   # paper ribs
        cv.ring(x, y, r * 0.98, 3, mix(col, INK, 0.25), 120,
                90 + k * 130, 270 - k * 130)
    cv.rect(x - r * 0.34, y - r - 7, r * 0.68, 12, INK)
    cv.rect(x - r * 0.34, y + r - 5, r * 0.68, 12, INK)
    cv.stroke([(x, y + r + 6), (x, y + r + 34)], 4, GOLD)
    cv.circle(x, y + r + 40, 6, GOLD)


def jar(cv, x, y, w, h, col, lid):
    cv.rect(x, y, w, h, col)
    cv.ellipse(x + w / 2, y + h, w / 2, 6, mix(col, INK, 0.18))
    cv.rect(x - 3, y - 10, w + 6, 12, lid)
    cv.rect(x + w * 0.18, y + h * 0.22, w * 0.2, h * 0.55, WHITE, 70)


def background(cv):
    cv.vgrad(0, 0, OUT, OUT, WALL_HI, WALL_LO)
    # soft radial warmth behind the chef
    for r, a in ((560, 20), (450, 26), (340, 32)):
        cv.circle(500, 430, r, C('#fff6e0'), a)
    # tiled lower wall
    cv.rect(0, 560, OUT, 190, C('#f3c98b'))
    for gx in range(0, OUT + 1, 86):
        cv.rect(gx, 560, 4, 190, C('#e0aa66'), 160)
    for gy in (606, 652, 698):
        cv.rect(0, gy, OUT, 4, C('#e0aa66'), 160)

    # noren curtain across the top
    cv.rect(0, 0, OUT, 26, WOOD_D)
    panels = 5
    pw = OUT / panels
    for i in range(panels):
        x = i * pw
        col = TEAL if i % 2 == 0 else TEAL_D
        cv.poly([(x + 6, 24), (x + pw - 6, 24), (x + pw - 6, 128),
                 (x + pw / 2, 108), (x + 6, 128)], col)
        cv.circle(x + pw / 2, 72, 26, CREAM, 235)
        cv.ring(x + pw / 2, 72, 17, 6, RED, 235)
        cv.circle(x + pw / 2, 72, 5, RED, 235)

    lantern(cv, 118, 218, 52, RED)
    lantern(cv, 906, 218, 52, GOLD)
    lantern(cv, 512, 168, 34, C('#ff9d5c'))

    # side shelves with jars and stacked bowls
    for sx in (36, 812):
        cv.rect(sx, 372, 176, 14, WOOD)
        cv.rect(sx, 386, 176, 6, WOOD_D)
        jar(cv, sx + 14, 316, 40, 56, C('#e2703a'), WOOD_D)
        jar(cv, sx + 66, 328, 34, 44, C('#7fb069'), WOOD_D)
        jar(cv, sx + 112, 308, 44, 64, C('#f2b33d'), RED_D)
    # menu boards (blank, no lettering) flanking the chef
    for bx in (58, 892):
        cv.rect(bx, 430, 74, 104, WOOD_D)
        cv.rect(bx + 8, 438, 58, 88, PAPER)
        for i in range(3):
            cv.circle(bx + 37, 462 + i * 26, 9, RED if i != 1 else TEAL)


def bowl(cv, cx, cy, r, body=RED, toppings=True):
    """A ramen bowl seen slightly from above; cy is the rim centre."""
    depth = r * 0.72
    cv.ellipse(cx, cy + depth + 8, r * 0.92, 14, INK, 60)      # shadow
    pts = []
    for i in range(25):                                          # bowl belly
        t = math.pi * i / 24
        pts.append((cx + r * math.cos(t), cy + depth * math.sin(t)))
    cv.poly([(cx - r, cy)] + pts + [(cx + r, cy)], mix(body, INK, 0.35))
    pts = [(cx + (r - 7) * math.cos(math.pi * i / 24),
            cy + (depth - 5) * math.sin(math.pi * i / 24))
           for i in range(25)]
    cv.poly([(cx - r + 7, cy)] + pts + [(cx + r - 7, cy)], body)
    cv.ellipse(cx, cy + depth - 2, r * 0.34, 10, mix(body, INK, 0.3))
    cv.ellipse(cx, cy, r, r * 0.30, mix(body, WHITE, 0.55))     # rim
    cv.ellipse(cx, cy, r * 0.90, r * 0.25, BROTH)               # soup
    if not toppings:
        return
    # noodle swirls
    for k, (ox, oy, rr) in enumerate(((-0.38, 0.02, 0.30), (0.05, 0.10, 0.34),
                                      (0.42, -0.03, 0.26), (-0.05, -0.10, 0.28))):
        cv.ring(cx + ox * r, cy + oy * r, rr * r * 0.62, 7, NOODLE,
                255, 15 + k * 40, 330 + k * 40)
        cv.ring(cx + ox * r, cy + oy * r, rr * r * 0.36, 6, NOODLE,
                255, 60 + k * 50, 380 + k * 50)
    # halved egg
    ex, ey = cx - r * 0.52, cy - r * 0.10
    cv.ellipse(ex, ey, r * 0.20, r * 0.15, WHITE)
    cv.ellipse(ex, ey, r * 0.11, r * 0.085, GOLD)
    cv.ellipse(ex - r * 0.03, ey - r * 0.03, r * 0.035, r * 0.025, CREAM)
    # narutomaki swirl
    nx, ny = cx + r * 0.55, cy + r * 0.08
    cv.circle(nx, ny, r * 0.16, WHITE)
    cv.ring(nx, ny, r * 0.10, 6, C('#f28bb4'), 255, 0, 300)
    cv.ring(nx, ny, r * 0.045, 5, C('#f28bb4'), 255, 40, 340)
    # chashu slice
    cv.ellipse(cx + r * 0.18, cy - r * 0.14, r * 0.22, r * 0.13, C('#b06a4a'))
    cv.ellipse(cx + r * 0.18, cy - r * 0.14, r * 0.13, r * 0.07, C('#e0a184'))
    # nori sheet standing at the back
    cv.poly([(cx - r * 0.16, cy - r * 0.16), (cx + r * 0.10, cy - r * 0.20),
             (cx + r * 0.16, cy - r * 0.52), (cx - r * 0.08, cy - r * 0.56)],
            C('#23443a'))
    # chopped spring onions
    spots = [(-0.25, 0.13), (0.30, 0.16), (-0.62, 0.10), (0.66, -0.08),
             (0.02, 0.02), (-0.35, -0.14), (0.45, 0.14)]
    for ox, oy in spots:
        cv.ring(cx + ox * r, cy + oy * r, 6, 5, GREEN_L)


def pot(cv, cx, cy, r):
    """The big stock pot; cy is the rim centre."""
    h = r * 1.02
    cv.ellipse(cx, cy + h + 16, r * 1.02, 18, INK, 70)
    cv.ring(cx - r - 16, cy + 42, 26, 13, INK)                   # handles
    cv.ring(cx + r + 16, cy + 42, 26, 13, INK)
    cv.rect(cx - r, cy, r * 2, h - 26, C('#4a4a55'))
    cv.ellipse(cx, cy + h - 26, r, 30, C('#4a4a55'))
    cv.rect(cx - r, cy + h * 0.55, r * 2, 12, C('#33333d'))
    cv.rect(cx - r * 0.78, cy + 26, r * 0.20, h * 0.62, WHITE, 46)
    cv.rect(cx + r * 0.55, cy + 26, r * 0.10, h * 0.5, WHITE, 30)
    cv.ellipse(cx, cy, r, r * 0.27, C('#2e2e38'))               # rim
    cv.ellipse(cx, cy, r * 0.92, r * 0.225, C('#e8a33d'))        # broth
    cv.ellipse(cx - r * 0.25, cy - 4, r * 0.5, r * 0.13, C('#f6c453'))
    for ox, oy, rr in ((-0.55, 0.05, 13), (-0.15, -0.10, 17), (0.30, 0.08, 12),
                       (0.58, -0.06, 15), (0.05, 0.12, 10)):
        cv.circle(cx + ox * r, cy + oy * r, rr, C('#ffe3a3'), 200)
        cv.circle(cx + ox * r - rr * 0.3, cy + oy * r - rr * 0.3,
                  rr * 0.35, WHITE, 220)


def counter(cv):
    cv.rect(0, 742, OUT, 54, WOOD_L)                            # top slab
    cv.rect(0, 742, OUT, 10, C('#d99a5f'))
    for gx in range(30, OUT, 128):                               # grain
        cv.stroke([(gx, 766), (gx + 74, 762)], 4, WOOD, 130)
    cv.rect(0, 796, OUT, OUT - 796, WOOD)                        # front face
    cv.rect(0, 796, OUT, 12, WOOD_D)
    for gx in range(0, OUT + 1, 146):
        cv.rect(gx, 796, 7, OUT - 796, WOOD_D, 170)
    cv.rect(0, 1006, OUT, 18, WOOD_D)
    # hanging cloth strips on the front
    for i, x in enumerate((150, 470, 790)):
        col = RED if i != 1 else TEAL
        cv.poly([(x, 830), (x + 84, 830), (x + 84, 940),
                 (x + 42, 918), (x, 940)], col)
        cv.circle(x + 42, 878, 17, CREAM)
        cv.ring(x + 42, 878, 10, 5, col)


def tentacle(cv, pts, width=64, taper=0.42, suckers=True):
    """One arm: dark rim, coral body, pale suckers near the tip half."""
    cv.stroke(pts, width + 13, mix(SKIN, INK, 0.42), taper=taper)
    cv.stroke(pts, width, SKIN, taper=taper)
    hi = [(x - width * 0.16, y - width * 0.20) for x, y in pts]
    cv.stroke(hi, width * 0.34, SKIN_L, 150, taper=taper)
    if suckers:
        n = len(pts)
        for i in range(n // 2, n, 5):
            frac = i / max(1, n - 1)
            r = width * 0.17 * (1 - (1 - taper) * frac)
            cv.circle(pts[i][0] + width * 0.10, pts[i][1] + width * 0.16,
                      max(3.5, r), SUCKER, 225)
            cv.circle(pts[i][0] + width * 0.10, pts[i][1] + width * 0.16,
                      max(1.8, r * 0.45), SKIN_D, 160)


def octopus_body(cv):
    # apron-clad body disappearing behind the counter
    cv.ellipse(468, 690, 205, 190, mix(SKIN, INK, 0.42))
    cv.ellipse(468, 684, 196, 182, SKIN)
    cv.poly([(352, 596), (584, 596), (622, 800), (314, 800)], TEAL)
    cv.poly([(352, 596), (584, 596), (594, 660), (342, 660)], TEAL_D)
    cv.stroke([(392, 600), (420, 520)], 20, TEAL_D)              # straps
    cv.stroke([(544, 600), (516, 520)], 20, TEAL_D)
    cv.rect(428, 678, 80, 52, TEAL_D)                            # pocket
    cv.rect(428, 678, 80, 11, GOLD)
    cv.circle(468, 640, 17, CREAM)                               # apron emblem
    cv.ring(468, 640, 10, 5, RED)


def octopus_head(cv):
    cx, cy, rx, ry = 468, 402, 196, 188
    cv.ellipse(cx, cy + 6, rx + 8, ry + 8, mix(SKIN, INK, 0.42))
    cv.ellipse(cx, cy, rx, ry, SKIN)
    cv.ellipse(cx - 58, cy - 78, 96, 66, SKIN_L, 120)           # sheen
    for ox, oy, r in ((-150, -30, 17), (152, -52, 14), (-128, 66, 12),
                      (140, 52, 16), (-84, -128, 11), (96, -124, 12)):
        cv.circle(cx + ox, cy + oy, r, SKIN_D, 110)             # speckles

    # hachimaki headband with two short ribbon tails
    for dy, ln in ((-118, 74), (-72, 62)):
        cv.poly([(cx + rx - 28, cy + dy), (cx + rx + ln, cy + dy - 16),
                 (cx + rx + ln - 14, cy + dy + 14),
                 (cx + rx - 10, cy + dy + 30)], mix(WHITE, INK, 0.22))
        cv.poly([(cx + rx - 28, cy + dy + 3), (cx + rx + ln - 6, cy + dy - 12),
                 (cx + rx + ln - 18, cy + dy + 12),
                 (cx + rx - 10, cy + dy + 26)], WHITE)
    band = [(cx - rx + 16 + i * 8,
             cy - 104 + 34 * math.sin(math.pi * i / 46))
            for i in range(47)]
    cv.stroke(band, 62, mix(WHITE, INK, 0.30))
    cv.stroke(band, 52, WHITE)
    cv.circle(cx, cy - 76, 27, RED)                              # rising disc
    cv.circle(cx - 8, cy - 84, 8, C('#ff8a7a'))

    # focused eyes, pupils locked onto the pot (down-right)
    for ex in (cx - 82, cx + 82):
        cv.ellipse(ex, cy + 34, 47, 54, mix(WHITE, INK, 0.25))
        cv.ellipse(ex, cy + 32, 43, 50, WHITE)
        cv.circle(ex + 15, cy + 48, 21, INK)
        cv.circle(ex + 22, cy + 40, 7, WHITE)
        cv.circle(ex + 8, cy + 56, 3.5, WHITE)
    # determined brows slanting inwards
    cv.stroke([(cx - 138, cy - 34), (cx - 40, cy - 6)], 17, INK)
    cv.stroke([(cx + 138, cy - 34), (cx + 40, cy - 6)], 17, INK)
    # cheeks and a small, very serious mouth
    cv.ellipse(cx - 138, cy + 96, 34, 19, C('#ff7d6e'), 170)
    cv.ellipse(cx + 138, cy + 96, 34, 19, C('#ff7d6e'), 170)
    mouth = [(cx - 30 + i * 4, cy + 116 + 7 * math.sin(i * 1.5))
             for i in range(16)]
    cv.stroke(mouth, 9, INK)
    # flying sweat drop: the lunch rush is real
    cv.poly([(cx - 238, cy - 150), (cx - 218, cy - 112), (cx - 258, cy - 112)],
            C('#7fd4e8'))
    cv.circle(cx - 238, cy - 112, 20, C('#7fd4e8'))
    cv.circle(cx - 245, cy - 120, 6, WHITE, 220)


def sparkle(cv, x, y, r, col=GOLD):
    cv.poly([(x, y - r), (x + r * 0.24, y - r * 0.24), (x + r, y),
             (x + r * 0.24, y + r * 0.24), (x, y + r),
             (x - r * 0.24, y + r * 0.24), (x - r, y),
             (x - r * 0.24, y - r * 0.24)], col)


def scene(cv):
    background(cv)

    # --- back arms (roots tucked behind the head) --------------------
    # 1. balancing a stack of clean bowls, top-left
    tentacle(cv, join(bez((306, 428), (208, 452), (150, 486), (146, 528)),
                      bez((146, 528), (144, 556), (168, 566), (186, 552))),
             58, 0.5)
    bowl(cv, 158, 492, 68, TEAL, toppings=False)
    bowl(cv, 158, 454, 62, RED, toppings=False)
    bowl(cv, 158, 418, 56, GOLD, toppings=False)

    # 2. sprinkling spring onions over the pot, top-right
    tentacle(cv, bez((628, 348), (742, 268), (842, 282), (838, 368)),
             56, 0.45)
    for i, (ox, oy) in enumerate(((-52, 26), (-18, 58), (16, 34), (-38, 96),
                                  (4, 118), (34, 82), (-8, 158), (-58, 140),
                                  (24, 176), (-30, 196))):
        cv.ring(838 + ox, 368 + oy, 7, 6, GREEN_L if i % 2 else GREEN)

    # 3. fanning the steam with a round fan, mid-left
    tentacle(cv, bez((322, 624), (232, 668), (176, 676), (146, 640)),
             60, 0.5)
    cv.stroke([(146, 640), (112, 580)], 13, WOOD_D)
    fan = [(112, 580)] + [(112 + 80 * math.cos(math.radians(a)),
                           580 + 80 * math.sin(math.radians(a)))
                          for a in range(195, 346, 15)]
    cv.poly(fan, PAPER)
    cv.ring(112, 580, 80, 7, RED, 255, 195, 345)
    cv.circle(102, 546, 22, RED)
    cv.ring(102, 546, 13, 6, CREAM)
    for a in (225, 255, 285, 315):
        t = math.radians(a)
        cv.stroke([(112, 580),
                   (112 + 74 * math.cos(t), 580 + 74 * math.sin(t))],
                  4, WOOD, 160)
    for r in (100, 122):                                        # breeze arcs
        cv.ring(118, 596, r, 6, WHITE, 70, 316, 346)

    octopus_body(cv)
    octopus_head(cv)
    counter(cv)

    pot(cv, 782, 626, 138)
    bowl(cv, 214, 812, 130, RED)                                 # hero bowl

    # --- front arms ---------------------------------------------------
    # 4. chopsticks lifting a glossy tangle of noodles, lower-left
    tentacle(cv, bez((386, 668), (356, 624), (362, 596), (390, 588)),
             58, 0.55)
    for dx in (-10, 10):
        cv.stroke([(390 + dx, 588), (266 + dx, 710)], 9, WOOD_D)
    for i in range(8):                                           # strands
        x0 = 232 + i * 9
        pts = [(x0 + 8 * math.sin((y - 710) / 24 + i), y)
               for y in range(710, 808, 10)]
        cv.stroke(pts, 8, NOODLE)
    cv.ellipse(264, 708, 38, 22, NOODLE)
    cv.ring(264, 706, 23, 8, C('#f2c96b'), 255, 0, 320)
    cv.ring(264, 706, 12, 7, C('#f2c96b'), 255, 30, 350)

    # 5. ladle stirring the big pot, mid-right
    tentacle(cv, bez((596, 616), (648, 566), (664, 536), (690, 522)),
             60, 0.55)
    cv.stroke([(690, 522), (752, 612)], 13, WOOD_D)
    cv.ring(756, 616, 24, 6, C('#ffe3a3'), 200, 0, 360)          # ripple
    cv.ring(756, 616, 13, 5, C('#fff3d0'), 200, 0, 360)
    for r in (56, 84):                                          # stir swirls
        cv.ring(782, 622, r, 6, C('#ffe3a3'), 110, 205, 320)

    # 6 + 7. two base tentacles curled on the counter
    curl = join(bez((408, 750), (352, 766), (312, 762), (298, 738)),
                bez((298, 738), (288, 716), (310, 704), (324, 718)),
                bez((324, 718), (334, 730), (326, 742), (315, 740)))
    tentacle(cv, curl, 50, 0.45)
    curl2 = join(bez((540, 754), (500, 770), (466, 768), (456, 746)),
                 bez((456, 746), (449, 726), (469, 714), (481, 728)),
                 bez((481, 728), (491, 740), (483, 752), (473, 750)))
    tentacle(cv, curl2, 48, 0.45)

    # 8. serving a finished bowl on a tray, straight at the viewer
    tentacle(cv, join(bez((592, 700), (676, 756), (742, 820), (752, 878)),
                      bez((752, 878), (754, 902), (724, 910), (700, 898))),
             62, 0.55)
    cv.ellipse(676, 890, 166, 31, mix(WOOD, INK, 0.35))
    cv.ellipse(676, 882, 166, 31, WOOD_L)
    cv.ellipse(676, 882, 134, 22, WOOD)
    bowl(cv, 676, 844, 116, TEAL)
    tip = join(bez((756, 884), (792, 884), (806, 864), (794, 848)),
               bez((794, 848), (786, 838), (772, 844), (776, 856)))
    tentacle(cv, tip, 34, 0.5)                                   # curled tip

    # steam everywhere the food is hot
    steam_curl(cv, 742, 596, 62, 130)
    steam_curl(cv, 828, 600, 54, 115, flip=-1)
    steam_curl(cv, 176, 762, 46, 110)
    steam_curl(cv, 262, 700, 34, 95, flip=-1)
    steam_curl(cv, 640, 796, 40, 105)
    steam_curl(cv, 716, 800, 34, 90, flip=-1)

    sparkle(cv, 356, 250, 20)
    sparkle(cv, 688, 216, 16)
    sparkle(cv, 128, 690, 15, C('#ffd98a'))
    sparkle(cv, 930, 512, 17, C('#ffd98a'))
    sparkle(cv, 512, 150, 13, C('#fff0c8'))

    # gentle vignette to keep the eye on the chef
    for i in range(46):
        a = int(70 * (1 - i / 46))
        cv.rect(0, i * 2, OUT, 2, INK, a // 2)
        cv.rect(0, OUT - i * 2 - 2, OUT, 2, INK, a)
        cv.rect(i * 2, 0, 2, OUT, INK, a // 2)
        cv.rect(OUT - i * 2 - 2, 0, 2, OUT, INK, a // 2)


def encode_png(cv):
    """Box-downsample the supersampled buffer and write a PNG."""
    raw = bytearray()
    px, w = cv.px, cv.w
    for y in range(OUT):
        raw.append(0)                                            # no filter
        top = (y * SS) * w * 3
        bot = (y * SS + 1) * w * 3
        for x in range(OUT):
            i = top + x * SS * 3
            j = bot + x * SS * 3
            for ch in range(3):
                raw.append((px[i + ch] + px[i + 3 + ch]
                            + px[j + ch] + px[j + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    ihdr = struct.pack('>IIBBBBB', OUT, OUT, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
            + chunk(b'IEND', b''))


def main():
    cv = Canvas(W, H)
    scene(cv)
    data = encode_png(cv)
    try:
        os.makedirs('/output', exist_ok=True)
        path = '/output/entry.png'
        with open(path, 'wb') as fh:
            fh.write(data)
    except OSError:
        os.makedirs('output', exist_ok=True)
        path = os.path.join('output', 'entry.png')
        with open(path, 'wb') as fh:
            fh.write(data)
    print(f'wrote {path} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
