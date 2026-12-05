#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast — make.fun entry.

Procedural food photograph, pure Python 3.13 stdlib only.
Writes exactly one 1024x1024 PNG to /output/entry.png (or ./entry.png
when /output is not writable). Deterministic: fixed seed, no time,
no network, no randomness from the environment.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
OUT = "/output/entry.png"

# ---------------------------------------------------------------- palette
WOOD_DARK = (122, 74, 38)
WOOD = (168, 112, 62)
WOOD_LIGHT = (198, 145, 88)
PLATE = (250, 246, 238)
PLATE_RIM = (232, 222, 208)
PLATE_SHADOW = (90, 55, 30)
WHITE = (252, 250, 244)
WHITE_EDGE = (238, 214, 170)
YOLK = (255, 158, 26)
YOLK_DEEP = (240, 120, 8)
YOLK_HI = (255, 214, 120)
TOAST = (214, 148, 62)
TOAST_DARK = (176, 108, 40)
CRUST = (146, 84, 32)
TOMATO = (214, 62, 44)
TOMATO_DARK = (172, 38, 28)
TOMATO_HI = (240, 110, 80)
HERB = (74, 128, 52)
HERB_DARK = (52, 96, 36)
BEAN = (146, 74, 32)
BEAN_HI = (196, 116, 58)
BACON = (178, 74, 44)
BACON_FAT = (232, 170, 120)
INK = (74, 44, 26)
STEAM = (255, 250, 240)

rng = random.Random(20261206)


def clamp(v, lo=0, hi=255):
    v = int(v)
    return lo if v < lo else hi if v > hi else v


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def get(self, x, y):
        i = (y * self.w + x) * 3
        return self.px[i], self.px[i + 1], self.px[i + 2]

    def blend(self, x, y, c, a):
        """Blend colour c over pixel with alpha a (0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = (y * self.w + x) * 3
            if a >= 1:
                self.px[i], self.px[i + 1], self.px[i + 2] = c
            else:
                b = 1.0 - a
                self.px[i] = clamp(int(self.px[i] * b + c[0] * a))
                self.px[i + 1] = clamp(int(self.px[i + 1] * b + c[1] * a))
                self.px[i + 2] = clamp(int(self.px[i + 2] * b + c[2] * a))

    def fill_rect(self, x0, y0, x1, y1, c):
        x0 = max(0, x0); y0 = max(0, y0)
        x1 = min(self.w, x1); y1 = min(self.h, y1)
        row = bytes(c) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def disc(self, cx, cy, r, c, a=1.0, soft=0):
        """Filled circle, optional soft edge of `soft` px."""
        r2 = r * r
        for y in range(int(cy - r - soft), int(cy + r + soft) + 1):
            dy = y - cy
            dx = math.sqrt(max(0.0, r2 - dy * dy)) if abs(dy) <= r else 0.0
            if dx <= 0 and soft == 0:
                continue
            for x in range(int(cx - dx - soft), int(cx + dx + soft) + 1):
                d = math.hypot(x - cx, y - cy)
                if d <= r:
                    self.blend(x, y, c, a)
                elif soft and d <= r + soft:
                    self.blend(x, y, c, a * (1.0 - (d - r) / soft) * 0.9)

    def ellipse(self, cx, cy, rx, ry, c, a=1.0, rot=0.0, soft=0):
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(int(cy - ry - rx - soft), int(cy + ry + rx + soft) + 1):
            for x in range(int(cx - rx - ry - soft), int(cx + rx + ry + soft) + 1):
                dx, dy = x - cx, y - cy
                u = dx * cosr + dy * sinr
                v = -dx * sinr + dy * cosr
                d = (u / rx) ** 2 + (v / ry) ** 2
                if d <= 1.0:
                    self.blend(x, y, c, a)
                elif soft and d <= (1.0 + soft / max(rx, ry)) ** 2:
                    self.blend(x, y, c, a * max(0.0, 1.0 - (math.sqrt(d) - 1.0) * max(rx, ry) / soft))

    def poly(self, pts, c, a=1.0):
        """Scanline fill of a simple polygon."""
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    t = (y - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                    self.blend(x, y, c, a)

    def thick_line(self, x0, y0, x1, y1, w, c, a=1.0):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for s in range(steps + 1):
            t = s / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2.0, c, a, soft=1)


cv = Canvas(W, H)

# ---------------------------------------------------------------- table
# Warm wooden table: vertical gradient + plank seams + grain.
for y in range(H):
    t = y / H
    base = (
        int(WOOD_DARK[0] + (WOOD_LIGHT[0] - WOOD_DARK[0]) * t),
        int(WOOD_DARK[1] + (WOOD_LIGHT[1] - WOOD_DARK[1]) * t),
        int(WOOD_DARK[2] + (WOOD_LIGHT[2] - WOOD_DARK[2]) * t),
    )
    # soft warm light pooling top-centre
    glow = math.exp(-(((y - 330) / 620.0) ** 2)) * 26
    row = bytes((clamp(base[0] + glow), clamp(base[1] + glow * 0.8), clamp(base[2] + glow * 0.5))) * W
    i = y * W * 3
    cv.px[i:i + len(row)] = row

# plank seams (vertical) + grain streaks
for sx in (256, 512, 768):
    for y in range(H):
        for dx in range(-1, 2):
            cv.blend(sx + dx, y, (70, 40, 20), 0.35 if dx == 0 else 0.12)
for _ in range(46):
    gx = rng.uniform(0, W)
    gy = rng.uniform(0, H)
    glen = rng.uniform(60, 260)
    gamp = rng.uniform(2, 7)
    gcol = (96, 58, 28) if rng.random() < 0.5 else (205, 155, 98)
    for s in range(int(glen)):
        x = gx + s
        y = gy + math.sin(s * 0.05 + gx) * gamp
        cv.blend(int(x), int(y), gcol, 0.10)

# ---------------------------------------------------------------- plate shadow + plate
CX, CY = 512, 470
cv.disc(CX + 14, CY + 22, 348, PLATE_SHADOW, a=0.42, soft=26)
cv.disc(CX, CY, 336, PLATE, a=1.0, soft=2)
# plate rim ring
for r, col, a in ((330, PLATE_RIM, 1.0), (322, (244, 238, 228), 1.0)):
    for y in range(CY - r, CY + r + 1):
        dy = y - CY
        dx = math.sqrt(max(0, r * r - dy * dy))
        for x in (int(CX - dx), int(CX + dx)):
            cv.blend(x, y, col, a)
# inner well shading: soft darker ring near rim
for rr in range(300, 336):
    t = (rr - 300) / 36.0
    col = (238 - int(14 * t), 230 - int(12 * t), 218 - int(10 * t))
    for y in range(CY - rr, CY + rr + 1):
        dy = y - CY
        if abs(dy) > rr:
            continue
        dx = math.sqrt(max(0, rr * rr - dy * dy))
        cv.blend(int(CX - dx), y, col, 0.5)
        cv.blend(int(CX + dx), y, col, 0.5)

# ---------------------------------------------------------------- toast (two golden slices, back of plate)
def toast_slice(cx, cy, w, h, rot, seed):
    r = random.Random(seed)
    cosr, sinr = math.cos(rot), math.sin(rot)

    def rot_pt(x, y):
        return (cx + x * cosr - y * sinr, cy + x * sinr + y * cosr)

    pts = [rot_pt(-w / 2, -h / 2), rot_pt(w / 2, -h / 2),
           rot_pt(w / 2, h / 2), rot_pt(-w / 2, h / 2)]
    cv.poly(pts, TOAST_DARK, 0.9)
    pts2 = [rot_pt(-w / 2 + 10, -h / 2 + 10), rot_pt(w / 2 - 10, -h / 2 + 10),
            rot_pt(w / 2 - 10, h / 2 - 10), rot_pt(-w / 2 + 10, h / 2 - 10)]
    cv.poly(pts2, TOAST, 1.0)
    # golden-brown toast blotches
    for _ in range(26):
        bx = r.uniform(-w / 2 + 18, w / 2 - 18)
        by = r.uniform(-h / 2 + 18, h / 2 - 18)
        px, py = rot_pt(bx, by)
        cv.disc(px, py, r.uniform(6, 20), TOAST_DARK, a=r.uniform(0.10, 0.28), soft=6)
    # butter gloss
    bx, by = rot_pt(0, -h / 6)
    cv.ellipse(bx, by, w / 4, h / 8, (255, 226, 140), a=0.55, rot=rot, soft=8)

toast_slice(350, 330, 190, 150, -0.5, 11)
toast_slice(690, 320, 190, 150, 0.45, 22)

# ---------------------------------------------------------------- tomato slices (left + right)
def tomato(cx, cy, r):
    cv.disc(cx, cy, r, TOMATO_DARK, a=1.0, soft=2)
    cv.disc(cx, cy, r - 4, TOMATO, a=1.0, soft=2)
    cv.disc(cx, cy, r - 12, (228, 96, 66), a=1.0, soft=3)
    # segments
    for k in range(6):
        ang = k * math.pi / 3 + 0.3
        x2 = cx + math.cos(ang) * (r - 16)
        y2 = cy + math.sin(ang) * (r - 16)
        cv.thick_line(cx, cy, x2, y2, 3, (244, 150, 110), 0.8)
    cv.disc(cx, cy, 7, (250, 190, 150), a=0.9, soft=3)
    cv.ellipse(cx - r * 0.3, cy - r * 0.35, r * 0.28, r * 0.14, TOMATO_HI, a=0.7, rot=-0.5, soft=4)

tomato(330, 560, 52)
tomato(700, 585, 46)

# ---------------------------------------------------------------- baked beans (small cluster, bottom right)
bean_r = random.Random(33)
for _ in range(9):
    bx = 640 + bean_r.uniform(-38, 38)
    by = 640 + bean_r.uniform(-22, 22)
    cv.ellipse(bx, by, 13, 9, BEAN, a=1.0, rot=bean_r.uniform(0, 3.14), soft=2)
    cv.ellipse(bx - 3, by - 3, 5, 3, BEAN_HI, a=0.8, rot=0.4, soft=2)

# ---------------------------------------------------------------- bacon curls (top right of plate)
def bacon(cx, cy, rot):
    # one wavy rasher: thick meaty band with a fat stripe along it
    pts = []
    for s in range(0, 101, 2):
        t = s / 100.0
        x = cx + (t - 0.5) * 150
        y = cy + math.sin(t * math.pi * 2.2) * 16
        pts.append((x, y))
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        cv.thick_line(x0, y0, x1, y1, 20, BACON, 1.0)
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        cv.thick_line(x0, y0 - 4, x1, y1 - 4, 6, BACON_FAT, 0.9)
    # crisped dark edges
    for i in range(0, len(pts) - 1, 3):
        x0, y0 = pts[i]
        cv.disc(x0, y0 + 9, 3, (120, 44, 26), a=0.5, soft=2)

bacon(660, 430, 0.2)

# ---------------------------------------------------------------- the egg (hero, centre)
EX, EY = 505, 480
# fried-white blob: irregular outline via polar radius
white_r = []
for k in range(72):
    ang = k * math.pi * 2 / 72
    base = 132 + 16 * math.sin(ang * 3 + 0.7) + 10 * math.sin(ang * 5 + 2.1)
    white_r.append(base)
for y in range(EY - 168, EY + 168):
    for x in range(EX - 168, EX + 168):
        dx, dy = x - EX, y - EY
        d = math.hypot(dx, dy)
        if d > 170:
            continue
        ang = math.atan2(dy, dx) % (2 * math.pi)
        pos = ang / (2 * math.pi) * 72
        k0 = int(pos) % 72
        k1 = (k0 + 1) % 72
        frac = pos - int(pos)
        rr = white_r[k0] * (1 - frac) + white_r[k1] * frac
        if d <= rr - 5:
            # soft shading: slightly darker toward the edge, warm centre
            t = d / rr
            col = (252 - int(10 * t), 248 - int(14 * t), 240 - int(16 * t))
            cv.blend(x, y, col, 1.0)
        elif d <= rr + 4:
            # soft golden edge falloff
            a = 0.9 * (1.0 - (d - (rr - 5)) / 9.0)
            cv.blend(x, y, WHITE_EDGE, max(0.0, a))
# crisped golden edge flecks on the white
edge_r = random.Random(7)
for _ in range(40):
    ang = edge_r.uniform(0, 2 * math.pi)
    k = int((ang % (2 * math.pi)) / (2 * math.pi) * 72) % 72
    rr = white_r[k] - edge_r.uniform(2, 9)
    x = EX + math.cos(ang) * rr
    y = EY + math.sin(ang) * rr
    cv.disc(x, y, edge_r.uniform(2, 5), (214, 164, 96), a=edge_r.uniform(0.25, 0.6), soft=2)

# yolk: glossy dome, bright orange, highlight + rim shadow
YX, YY, YR = 505, 478, 62
for y in range(YY - YR - 4, YY + YR + 4):
    for x in range(YX - YR - 4, YX + YR + 4):
        d = math.hypot(x - YX, y - YY)
        if d > YR:
            continue
        t = d / YR
        # dome shading: bright top-left, deep rim
        shade = 1.0 - 0.35 * t * t
        col = (clamp(int(255 * shade)), clamp(int(158 * shade + 20 * (1 - t))), clamp(int(26 * shade + 8)))
        cv.blend(x, y, col, 1.0)
cv.ellipse(YX - 20, YY - 24, 24, 13, YOLK_HI, a=0.85, rot=-0.5, soft=6)
cv.disc(YX - 8, YY - 10, 7, (255, 236, 180), a=0.9, soft=3)
# yolk rim shadow (bottom)
for y in range(YY, YY + YR):
    for x in range(YX - YR, YX + YR):
        d = math.hypot(x - YX, y - YY)
        if YR - 8 < d <= YR:
            cv.blend(x, y, YOLK_DEEP, 0.35)

# ---------------------------------------------------------------- herbs (parsley sprinkle)
herb_r = random.Random(99)
for _ in range(26):
    ang = herb_r.uniform(0, 2 * math.pi)
    rr = herb_r.uniform(150, 250)
    hx = 512 + math.cos(ang) * rr
    hy = 470 + math.sin(ang) * rr * 0.9
    if math.hypot(hx - EX, hy - EY) < 150:
        continue
    cv.ellipse(hx, hy, herb_r.uniform(4, 9), herb_r.uniform(2, 4),
               HERB if herb_r.random() < 0.6 else HERB_DARK,
               a=0.95, rot=herb_r.uniform(0, 3.14), soft=1)
# a sprig on the egg
cv.thick_line(560, 430, 585, 415, 3, HERB_DARK, 0.95)
for (lx, ly) in ((566, 426), (574, 421), (580, 417)):
    cv.ellipse(lx, ly, 7, 3, HERB, a=0.95, rot=0.7, soft=1)

# ---------------------------------------------------------------- steam wisps above the egg
for widx, (sx, sy, amp, ph) in enumerate(((470, 320, 26, 0.0), (520, 300, 30, 1.4), (565, 320, 22, 2.6))):
    for s in range(0, 130):
        t = s / 130.0
        x = sx + math.sin(t * 5.0 + ph) * amp * t
        y = sy - t * 170
        a = 0.42 * (1 - t) * (0.6 + 0.4 * math.sin(t * 9 + ph))
        cv.disc(x, y, 12 + 16 * t, STEAM, a=max(0.0, a), soft=10)

# ---------------------------------------------------------------- fork (right of plate, on the table)
FX = 905
cv.thick_line(FX, 300, FX, 640, 14, (196, 196, 200), 0.95)
cv.disc(FX, 300, 10, (210, 210, 214), a=0.95, soft=2)
for ti in range(4):
    tx = FX - 18 + ti * 12
    cv.thick_line(tx, 250, tx, 300, 6, (206, 206, 210), 0.95)
    cv.disc(tx, 250, 3, (216, 216, 220), a=0.95, soft=1)
cv.thick_line(FX - 8, 320, FX - 8, 620, 4, (228, 228, 232), 0.5)

# ---------------------------------------------------------------- vignette (warm, photographic)
for y in range(H):
    for x in range(W):
        dx = (x - 512) / 512.0
        dy = (y - 470) / 512.0
        d2 = dx * dx + dy * dy
        if d2 > 0.55:
            f = 1.0 - 0.22 * min(1.0, (d2 - 0.55) / 0.9)
            i = (y * W + x) * 3
            cv.px[i] = clamp(int(cv.px[i] * f + 8 * (1 - f)))
            cv.px[i + 1] = clamp(int(cv.px[i + 1] * f + 4 * (1 - f)))
            cv.px[i + 2] = clamp(int(cv.px[i + 2] * f))

# ---------------------------------------------------------------- caption (5x7 bitmap font, own code)
FONT = {
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'n': ["00000", "00000", "10110", "11001", "10001", "10001", "10001"],
    'e': ["00000", "00000", "01110", "10001", "11111", "10000", "01110"],
    'g': ["01110", "10001", "10001", "10001", "01111", "00001", "01110"],
    'd': ["00001", "00001", "01111", "10001", "10001", "10001", "01111"],
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'l': ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    'r': ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    'y': ["00000", "00000", "10001", "10001", "01111", "00001", "01110"],
    'b': ["10000", "10000", "10110", "11001", "10001", "10001", "11110"],
    'k': ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    'f': ["00110", "01001", "01000", "11110", "01000", "01000", "01000"],
    'a': ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    's': ["00000", "00000", "01111", "10000", "01110", "00001", "11110"],
    't': ["01000", "01000", "11111", "01000", "01000", "01000", "00110"],
}


def draw_text(cx, y, text, scale, colour, shadow=True):
    cw, ch, gap = 5 * scale, 7 * scale, 1 * scale
    total = len(text) * cw + (len(text) - 1) * gap
    x = cx - total // 2
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for gy in range(7):
            for gx in range(5):
                if glyph[gy][gx] == '1':
                    px0 = x + gx * scale
                    py0 = y + gy * scale
                    if shadow:
                        cv.fill_rect(px0 + 2, py0 + 2, px0 + scale, py0 + scale, (60, 32, 14))
                    cv.fill_rect(px0, py0, px0 + scale, py0 + scale, colour)
        x += cw + gap


CAPTION = "One egg. One legendary breakfast."
draw_text(512, 936, CAPTION, 4, (255, 244, 220))

# ---------------------------------------------------------------- PNG encode (stdlib zlib)
def write_png(path, canvas):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter None
        raw += canvas.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = OUT
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    n = write_png(out, cv)
    print(f"wrote {out} {n} bytes")


if __name__ == "__main__":
    main()
