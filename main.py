#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

One funny picture, no text and no numbers anywhere: a huge orange cat
sleeps blissfully with its head squashing a red alarm clock flat like a
pillow, one paw draped over the clock's bell to muffle it. The clock is
anthropomorphic and utterly exhausted: drooping bells, half-closed eyes
glaring up at the cat, a wavy frustrated mouth, droopy hands, splayed
legs and sweat drops. Sleep bubbles rise from the cat.

Pure Python standard library only (the grader has no Pillow). The PNG is
written by hand with struct + zlib. Rendering is deterministic: fixed
shapes, no randomness, no clock. Shapes are drawn at 2x supersampling
with scanline span fills, then box-downsampled to 1024x1024.

Usage: python3 main.py [output_path]   (default /output/entry.png)
"""

import math
import struct
import sys
import zlib

SIZE = 1024          # logical canvas, also the final PNG size
SS = 2               # supersampling factor
IW = SIZE * SS       # internal raster width/height
buf = bytearray(IW * IW * 3)

# ---------------------------------------------------------------- palette
INK = (38, 32, 58)            # dark navy outline
BG_TOP = (43, 50, 105)        # night indigo
BG_BOTTOM = (24, 26, 62)
HALO = (252, 233, 190)        # pale moon glow behind the pair
STAR = (220, 228, 255)
FLOOR = (56, 44, 104)
RUG = (154, 62, 92)
RUG_IN = (178, 86, 108)
SHADOW = (126, 50, 78)
CAT = (244, 138, 44)          # orange cat
CAT_DARK = (198, 92, 26)      # stripes
CAT_CREAM = (255, 222, 172)   # belly / muzzle
PINK = (232, 93, 117)         # nose / inner ear / paw pad
BLUSH = (250, 164, 132)
CLOCK_RED = (216, 54, 62)
CLOCK_DARK = (168, 36, 48)
FACE = (255, 243, 214)        # clock face cream
FACE_SHADE = (243, 214, 168)  # heavy eyelids
GOLD = (245, 183, 49)         # bells / cymbal
GOLD_LIGHT = (255, 216, 110)
SWEAT = (118, 198, 245)
BUBBLE = (196, 228, 252)
WHITE = (255, 255, 255)
WOOD = (206, 158, 102)        # drumstick


# ------------------------------------------------------------ raster core
def _span(y, x0, x1, color):
    """Fill one internal-resolution scanline span [x0, x1)."""
    if y < 0 or y >= IW:
        return
    if x0 < 0:
        x0 = 0
    if x1 > IW:
        x1 = IW
    if x1 <= x0:
        return
    start = (y * IW + x0) * 3
    buf[start:start + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def ellipse(cx, cy, rx, ry, color):
    """Filled axis-aligned ellipse in logical coordinates."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0 = int(math.floor(cy - ry))
    y1 = int(math.ceil(cy + ry))
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if t <= -1.0 or t >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(y, int(round(cx - dx)), int(round(cx + dx)), color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    """Filled polygon (logical coordinates) via scanline intersections."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0 = int(math.floor(min(ys)))
    y1 = int(math.ceil(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        hits = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                hits.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _span(y, int(round(hits[i])), int(round(hits[i + 1])), color)


def capsule(x1, y1, x2, y2, width, color):
    """Thick round-capped line: stamp circles along the segment."""
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(2.0, width * 0.12)))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)


def polyline(points, width, color):
    for i in range(len(points) - 1):
        capsule(points[i][0], points[i][1],
                points[i + 1][0], points[i + 1][1], width, color)


def arc(cx, cy, rx, ry, a0, a1, width, color):
    """Elliptical arc, angles in degrees, y axis pointing down."""
    sweep = abs(a1 - a0)
    steps = max(2, int(sweep / 3.0))
    r = width / 2.0
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), r, color)


def rotated_ellipse(cx, cy, rx, ry, rot_deg, color):
    rot = math.radians(rot_deg)
    pts = []
    for i in range(48):
        a = 2.0 * math.pi * i / 48.0
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                    cy + ex * math.sin(rot) + ey * math.cos(rot)))
    polygon(pts, color)


def dome(cx, cy, rx, ry, rot_deg, color):
    """Half-ellipse dome (a bell), flat side down before rotation."""
    rot = math.radians(rot_deg)
    pts = []
    for i in range(33):
        a = math.pi + math.pi * i / 32.0      # upper half, y down
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                    cy + ex * math.sin(rot) + ey * math.cos(rot)))
    polygon(pts, color)


def bezier(p0, p1, p2, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


# ------------------------------------------------------------------ scene
def draw_background():
    # vertical night gradient, one logical row at a time
    for y in range(SIZE):
        t = y / (SIZE - 1)
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t)
                      for i in range(3))
        row = bytes(color) * IW
        for sy in range(y * SS, (y + 1) * SS):
            start = sy * IW * 3
            buf[start:start + IW * 3] = row
    # a few sleepy stars outside the halo
    for x, y, r in ((90, 110, 7), (170, 60, 5), (880, 90, 7), (955, 210, 5),
                    (70, 300, 5), (945, 420, 6), (120, 520, 5), (905, 600, 5)):
        circle(x, y, r, STAR)
    # pale moon halo so the orange cat and red clock pop
    circle(512, 475, 438, HALO)
    # floor and rug
    ellipse(512, 945, 580, 175, FLOOR)
    ellipse(512, 908, 440, 128, RUG)
    ellipse(512, 908, 360, 96, RUG_IN)
    ellipse(520, 878, 425, 68, SHADOW)


def draw_clock():
    # splayed, exhausted legs with little feet
    capsule(258, 768, 198, 850, 30, INK)
    capsule(258, 768, 198, 850, 18, CLOCK_DARK)
    ellipse(190, 856, 38, 17, INK)
    ellipse(190, 853, 33, 13, CLOCK_RED)
    capsule(428, 772, 505, 848, 30, INK)
    capsule(428, 772, 505, 848, 18, CLOCK_DARK)
    ellipse(516, 854, 38, 17, INK)
    ellipse(516, 851, 33, 13, CLOCK_RED)

    # drooping golden bells; the right one will be muffled by the paw
    dome(178, 508, 92, 68, -30, INK)
    dome(178, 508, 83, 60, -30, GOLD)
    rotated_ellipse(150, 478, 30, 13, -30, GOLD_LIGHT)
    dome(462, 492, 92, 68, 26, INK)
    dome(462, 492, 83, 60, 26, GOLD)
    rotated_ellipse(488, 462, 30, 13, 26, GOLD_LIGHT)

    # bent hammer on a tired zig-zag spring, leaning away from the cat,
    # kept clear of the cat's head so it reads as part of the clock
    polyline([(300, 472), (272, 442), (298, 420), (268, 400)], 9, INK)
    circle(256, 388, 27, INK)
    circle(256, 388, 20, CLOCK_RED)

    # squashed body: the cat's head is flattening it into a pillow
    ellipse(320, 662, 240, 198, INK)
    ellipse(320, 662, 230, 188, CLOCK_RED)
    ellipse(320, 662, 192, 152, INK)
    ellipse(320, 662, 184, 144, FACE)

    # tick marks only -- no numbers, ever
    for k in range(12):
        a = math.radians(k * 30)
        x1 = 320 + 148 * math.cos(a)
        y1 = 662 + 114 * math.sin(a)
        x2 = 320 + 168 * math.cos(a)
        y2 = 662 + 130 * math.sin(a)
        capsule(x1, y1, x2, y2, 11, INK)

    # tired slanted brows; the whole expression is shifted left so both
    # eyes stay visible instead of disappearing behind the cat's body
    capsule(196, 558, 266, 576, 11, INK)
    capsule(368, 556, 298, 574, 11, INK)
    # half-closed eyes glaring up at the cat
    for ex in (232, 332):
        ellipse(ex, 604, 37, 29, INK)
        ellipse(ex, 604, 32, 24, WHITE)
        circle(ex + 8, 594, 11, INK)                    # pupil up-right
        dome(ex, 604, 34, 26, 0, FACE_SHADE)            # heavy lid
        arc(ex, 604, 34, 26, 180, 360, 9, INK)          # lid line
    # wavy frustrated mouth, centred under the shifted eyes
    wave = [(230 + i * 13, 660 + (9 if i % 2 else -9)) for i in range(9)]
    polyline(wave, 9, INK)
    # droopy clock hands hanging like tired arms
    capsule(320, 700, 252, 752, 16, INK)
    capsule(320, 700, 392, 746, 13, INK)
    circle(320, 700, 16, INK)
    circle(320, 700, 10, CLOCK_RED)

    # sweat drops flying off the effort
    for sx, sy, s in ((118, 612, 1.0), (96, 700, 0.75), (540, 636, 0.85)):
        polygon([(sx, sy - 30 * s), (sx - 17 * s, sy + 12 * s),
                 (sx + 17 * s, sy + 12 * s)], SWEAT)
        circle(sx, sy + 12 * s, 17 * s, SWEAT)
        circle(sx - 6 * s, sy + 8 * s, 5 * s, WHITE)
    # weak, muffled ring marks by the free bell
    for x1, y1, x2, y2 in ((72, 420, 44, 396), (60, 486, 26, 486),
                           (84, 548, 54, 570)):
        capsule(x1, y1, x2, y2, 10, GOLD)


def draw_cat_body():
    # big curled body dominating the right of the frame
    ellipse(688, 622, 330, 244, INK)
    ellipse(688, 622, 319, 233, CAT)
    # back stripes
    capsule(668, 414, 700, 482, 21, CAT_DARK)
    capsule(762, 432, 798, 504, 21, CAT_DARK)
    capsule(848, 478, 880, 552, 21, CAT_DARK)
    capsule(918, 552, 940, 624, 21, CAT_DARK)
    # cream belly
    ellipse(724, 698, 214, 148, CAT_CREAM)


def draw_cat_head():
    # ears first so the head circle overlaps their bases
    polygon([(368, 282), (326, 148), (462, 208)], INK)
    polygon([(368, 268), (342, 172), (446, 214)], CAT)
    polygon([(372, 246), (356, 192), (420, 220)], PINK)
    polygon([(556, 218), (648, 118), (664, 282)], INK)
    polygon([(562, 222), (636, 142), (650, 268)], CAT)
    polygon([(578, 224), (622, 168), (632, 248)], PINK)
    # head resting heavily down onto the clock
    circle(485, 378, 189, INK)
    circle(485, 378, 179, CAT)
    # forehead stripes
    capsule(485, 208, 485, 256, 17, CAT_DARK)
    capsule(428, 222, 438, 266, 17, CAT_DARK)
    capsule(542, 222, 532, 266, 17, CAT_DARK)
    # cream muzzle, blush cheeks
    ellipse(472, 468, 108, 70, CAT_CREAM)
    ellipse(358, 458, 36, 19, BLUSH)
    ellipse(592, 458, 36, 19, BLUSH)
    # blissfully closed eyes (gentle downward curves)
    arc(402, 388, 44, 32, 18, 162, 12, INK)
    arc(556, 388, 44, 32, 18, 162, 12, INK)
    # nose and tiny contented mouth
    polygon([(452, 442), (498, 442), (475, 470)], INK)
    polygon([(458, 446), (492, 446), (475, 466)], PINK)
    arc(453, 472, 23, 17, 12, 168, 8, INK)
    arc(497, 472, 23, 17, 12, 168, 8, INK)
    # whiskers
    for x1, y1, x2, y2 in ((382, 452, 282, 430), (382, 480, 288, 492),
                           (566, 452, 664, 430), (566, 480, 660, 494)):
        capsule(x1, y1, x2, y2, 6, WHITE)


def draw_paws_and_tail():
    # front leg draped down over the clock, paw pinning its top-right edge
    # flat (muffling it) instead of floating up by the cat's mouth
    capsule(648, 648, 500, 586, 98, INK)
    capsule(648, 648, 500, 586, 82, CAT)
    rotated_ellipse(478, 582, 68, 50, -18, INK)
    rotated_ellipse(478, 582, 60, 43, -18, CAT)
    capsule(450, 554, 458, 588, 8, INK)     # toe lines
    capsule(488, 548, 494, 582, 8, INK)
    # tail curling around the front along the rug
    tail = bezier((916, 742), (880, 912), (566, 892), steps=48)
    polyline(tail, 84, INK)
    polyline(tail, 68, CAT)
    for tx, ty in ((852, 838), (762, 876), (668, 888)):
        capsule(tx, ty - 30, tx + 6, ty + 30, 17, CAT_DARK)
    circle(566, 892, 34, INK)
    circle(566, 892, 27, CAT_CREAM)          # pale tail tip
    # hind paw sticking out at the bottom right
    rotated_ellipse(862, 828, 100, 57, -14, INK)
    rotated_ellipse(862, 828, 91, 49, -14, CAT)
    rotated_ellipse(886, 836, 34, 22, -14, PINK)   # paw pad
    capsule(818, 796, 828, 826, 8, INK)
    capsule(852, 788, 860, 818, 8, INK)


def draw_props_and_bubbles():
    # one fallen cymbal and a snapped drumstick: failed attempts, kept small
    ellipse(148, 884, 88, 27, INK)
    ellipse(148, 880, 80, 22, GOLD)
    ellipse(148, 872, 26, 12, GOLD_LIGHT)
    capsule(84, 806, 196, 842, 15, WOOD)
    circle(80, 804, 15, WOOD)
    capsule(232, 856, 292, 832, 13, WOOD)
    # sleep bubbles rising from the cat (circles, not letters)
    for bx, by, br in ((706, 196, 17), (766, 134, 25), (838, 66, 34)):
        circle(bx, by, br + 5, INK)
        circle(bx, by, br, BUBBLE)
        circle(bx - br // 3, by - br // 3, max(4, br // 4), WHITE)


def render():
    draw_background()
    draw_props_and_bubbles()   # bubbles behind the cat, props on the rug
    draw_clock()
    draw_cat_body()
    draw_cat_head()
    draw_paws_and_tail()


# ---------------------------------------------------------------- PNG out
def downsample():
    """Box-downsample the SS x SS raster to SIZE x SIZE RGB bytes."""
    out = bytearray(SIZE * SIZE * 3)
    src = buf
    row_bytes = IW * 3
    for y in range(SIZE):
        r0 = (2 * y) * row_bytes
        r1 = r0 + row_bytes
        dst = y * SIZE * 3
        for x in range(SIZE):
            s = x * 6
            d = dst + x * 3
            out[d] = (src[r0 + s] + src[r0 + s + 3] +
                      src[r1 + s] + src[r1 + s + 3]) >> 2
            out[d + 1] = (src[r0 + s + 1] + src[r0 + s + 4] +
                          src[r1 + s + 1] + src[r1 + s + 4]) >> 2
            out[d + 2] = (src[r0 + s + 2] + src[r0 + s + 5] +
                          src[r1 + s + 2] + src[r1 + s + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main(argv):
    out_path = argv[1] if len(argv) > 1 else "/output/entry.png"
    render()
    write_png(out_path, downsample())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
