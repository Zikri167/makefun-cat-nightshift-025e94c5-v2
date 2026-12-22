#!/usr/bin/env python3
"""One image: a cat working the night shift at a convenience store.

Pure standard library. The scene is painted with flat vector-style shapes
onto a supersampled raster, averaged down to 1024x1024, and encoded as a
PNG by hand (zlib + struct). No arguments writes /output/entry.png; one
argument is taken as the output path.
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2  # supersampling factor for clean edges

# Palette: night teal against warm orange, one dark outline colour.
INK = (32, 38, 46)
WALL = (216, 236, 226)
CEILING = (250, 231, 184)
LIGHT = (255, 253, 240)
NAVY = (24, 34, 64)
MOON = (252, 230, 160)
TEAL = (14, 122, 116)
TEAL_DARK = (10, 84, 88)
TEAL_DEEP = (16, 66, 76)
ORANGE = (244, 154, 62)
ORANGE_DARK = (214, 116, 40)
CREAM = (255, 240, 214)
PINK = (240, 130, 140)
RED = (226, 62, 62)
YELLOW = (250, 196, 66)
PAPER = (255, 255, 252)
GREY = (150, 158, 166)
COUNTER_TOP = (250, 236, 205)
FLOOR = (92, 98, 116)
PURPLE = (138, 108, 216)
SKIN = (250, 206, 170)
HAIR = (74, 52, 44)
PRODUCTS = [
    (226, 74, 74), (250, 196, 66), (84, 140, 230), (96, 196, 120),
    (240, 130, 180), (150, 110, 220), (240, 150, 70), (90, 200, 200),
]


class Canvas:
    """A tiny scanline painter. Coordinates are in final-image units."""

    def __init__(self, size, ss):
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, colour):
        s = self.ss
        x0, x1 = round(x * s), round((x + w) * s) - 1
        for yy in range(round(y * s), round((y + h) * s)):
            self._span(yy, x0, x1, colour)

    def rrect(self, x, y, w, h, r, colour, outline=None, lw=5):
        if outline is not None:
            self.rrect(x - lw, y - lw, w + 2 * lw, h + 2 * lw, r + lw, outline)
        s = self.ss
        for yy in range(round(y * s), round((y + h) * s)):
            cy = (yy + 0.5) / s
            if cy < y + r:
                dy = (y + r) - cy
            elif cy > y + h - r:
                dy = cy - (y + h - r)
            else:
                dy = 0.0
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            self._span(yy, round((x + inset) * s), round((x + w - inset) * s) - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour, outline=None, lw=5):
        if outline is not None:
            self.ellipse(cx, cy, rx + lw, ry + lw, outline)
        s = self.ss
        for yy in range(round((cy - ry) * s), round((cy + ry) * s)):
            t = ((yy + 0.5) / s - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, round((cx - dx) * s), round((cx + dx) * s) - 1, colour)

    def circle(self, cx, cy, r, colour, outline=None, lw=5):
        self.ellipse(cx, cy, r, r, colour, outline, lw)

    def polygon(self, points, colour, outline=None, lw=5):
        s = self.ss
        ys = [p[1] for p in points]
        for yy in range(round(min(ys) * s), round(max(ys) * s)):
            cy = (yy + 0.5) / s
            hits = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    hits.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(yy, round(hits[i] * s), round(hits[i + 1] * s) - 1, colour)
        if outline is not None:
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                self.line(x1, y1, x2, y2, lw * 2, outline)

    def line(self, x1, y1, x2, y2, width, colour):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], colour)
        self.circle(x1, y1, width / 2, colour)
        self.circle(x2, y2, width / 2, colour)

    def polyline(self, points, width, colour):
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], width, colour)

    def paw(self, cx, cy, scale, colour):
        self.ellipse(cx, cy + 8 * scale, 17 * scale, 13 * scale, colour)
        for dx, dy in ((-20, -6), (-7, -13), (7, -13), (20, -6)):
            self.ellipse(cx + dx * scale, cy + dy * scale,
                         6.5 * scale, 8.5 * scale, colour)

    def downsample(self):
        """Average each SSxSS block into one final pixel row set."""
        s, w = self.ss, self.w
        out_w = w // s
        rows = []
        src = self.px
        for oy in range(self.h // s):
            row = bytearray(out_w * 3)
            base = oy * s * w * 3
            for ox in range(out_w):
                i = base + ox * s * 3
                j = i + w * 3
                o = ox * 3
                row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) // 4
                row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) // 4
                row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) // 4
            rows.append(bytes(row))
        return rows


def write_png(path, rows, size):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


# ---------------------------------------------------------------- scene parts

def shelf(c, x, y, w, rows):
    """A tidy snack shelf: dark teal frame, rows of colourful packets."""
    c.rrect(x, y, w, rows * 92 + 18, 10, TEAL_DEEP, INK, 4)
    for r in range(rows):
        top = y + 14 + r * 92
        count = 3
        pw = (w - 40) / count
        for i in range(count):
            colour = PRODUCTS[(r * 3 + i + (1 if x > 400 else 0)) % len(PRODUCTS)]
            px = x + 14 + i * (pw + 6)
            c.rrect(px, top, pw - 6, 66, 8, colour)
            c.rect(px + 8, top + 12, pw - 22, 12, LIGHT)
            c.circle(px + (pw - 6) / 2, top + 44, 8, LIGHT)
        if r < rows - 1:
            c.rect(x + 6, top + 76, w - 12, 7, INK)


def window(c):
    c.rrect(38, 78, 252, 216, 18, NAVY, INK, 6)
    for sx, sy in ((80, 120), (130, 170), (95, 240), (200, 255), (245, 205), (70, 200)):
        c.circle(sx, sy, 3.5, LIGHT)
    c.circle(232, 140, 34, MOON)
    c.circle(252, 128, 30, NAVY)  # bite out of the moon: crescent
    c.rect(158, 78, 9, 216, INK)
    c.rect(38, 180, 252, 9, INK)


def clock(c):
    cx, cy, r = 884, 168, 64
    c.circle(cx, cy, r, LIGHT, INK, 6)
    for k in range(12):
        a = k * math.pi / 6
        inner = r - (16 if k % 3 == 0 else 11)
        c.line(cx + inner * math.sin(a), cy - inner * math.cos(a),
               cx + (r - 6) * math.sin(a), cy - (r - 6) * math.cos(a),
               5 if k % 3 == 0 else 3, INK)
    c.line(cx, cy, cx, cy - 42, 7, RED)       # minute hand straight up
    c.line(cx, cy, cx + 34, cy, 8, INK)       # hour hand on three
    c.circle(cx, cy, 7, INK)


def cat_body(c):
    # Torso in a staff vest, well above the counter line.
    c.polygon([(292, 742), (308, 548), (380, 505), (545, 505), (618, 548),
               (634, 742)], TEAL, INK, 5)
    c.polygon([(408, 742), (463, 540), (518, 742)], CREAM)  # chest fur
    c.polygon([(408, 560), (463, 540), (440, 612)], TEAL_DARK)  # vest collar
    c.polygon([(518, 560), (463, 540), (486, 612)], TEAL_DARK)
    c.line(463, 560, 463, 742, 5, TEAL_DARK)
    c.rrect(536, 672, 62, 42, 8, TEAL_DARK)                  # pocket
    # Name tag with a paw, clear of the coffee and the scanner.
    c.rrect(342, 624, 88, 52, 9, LIGHT, INK, 4)
    c.paw(370, 650, 0.85, TEAL)
    c.rect(396, 640, 24, 7, GREY)
    c.rect(396, 654, 24, 7, GREY)


def cat_head(c):
    cx = 463
    # Ears first so the cap can sit over their bases.
    c.polygon([(268, 318), (282, 118), (402, 224)], ORANGE, INK, 5)
    c.polygon([(658, 318), (644, 118), (524, 224)], ORANGE, INK, 5)
    c.polygon([(300, 286), (308, 166), (372, 232)], PINK)
    c.polygon([(626, 286), (618, 166), (554, 232)], PINK)
    # Head.
    c.ellipse(cx, 385, 232, 188, ORANGE, INK, 6)
    for sx in (-1, 1):  # cheek stripes
        c.line(cx + sx * 196, 400, cx + sx * 158, 408, 9, ORANGE_DARK)
        c.line(cx + sx * 200, 440, cx + sx * 164, 444, 9, ORANGE_DARK)
    # Staff cap.
    c.rrect(cx - 168, 168, 336, 104, 34, TEAL, INK, 5)
    c.ellipse(cx, 272, 196, 30, TEAL_DARK, INK, 5)
    c.circle(cx, 218, 27, YELLOW, INK, 4)
    c.paw(cx, 218, 0.8, TEAL_DEEP)
    # Muzzle.
    c.ellipse(cx, 478, 126, 82, CREAM)
    # Heavy-lidded deadpan eyes.
    for ex in (cx - 92, cx + 92):
        c.ellipse(ex, 402, 52, 34, LIGHT, INK, 4)
        c.circle(ex + 6, 414, 17, INK)
        c.circle(ex + 12, 407, 5, LIGHT)
        # Lid dragged down over the top half of the eye.
        c.polygon([(ex - 54, 402), (ex - 40, 366), (ex + 40, 366),
                   (ex + 54, 402)], ORANGE)
        c.line(ex - 54, 402, ex + 54, 402, 8, INK)
        c.line(ex - 44, 348, ex + 44, 354, 10, ORANGE_DARK)  # flat brow
    # Nose and a perfectly flat mouth.
    c.polygon([(cx - 17, 452), (cx + 17, 452), (cx, 472)], PINK, INK, 3)
    c.line(cx, 472, cx, 490, 5, INK)
    c.line(cx - 38, 494, cx + 38, 494, 7, INK)
    # Whiskers.
    for sx in (-1, 1):
        c.line(cx + sx * 105, 452, cx + sx * 238, 438, 5, INK)
        c.line(cx + sx * 108, 478, cx + sx * 240, 478, 5, INK)
        c.line(cx + sx * 100, 502, cx + sx * 226, 518, 5, INK)


def till(c):
    # Register on the left of the counter, printer slot on top.
    c.rrect(52, 606, 196, 122, 14, (74, 84, 98), INK, 5)
    c.rrect(76, 512, 150, 104, 14, (74, 84, 98), INK, 5)
    c.rrect(92, 528, 118, 66, 8, (170, 232, 196))
    for i in range(3):
        c.rect(106, 542 + i * 17, 62 - i * 14, 8, TEAL_DEEP)
    c.circle(192, 578, 7, RED)
    for r in range(3):
        for i in range(5):
            c.rrect(72 + i * 34, 626 + r * 30, 26, 20, 5, LIGHT)
    c.rrect(196, 686, 34, 20, 5, YELLOW)
    c.rrect(196, 592, 44, 18, 6, INK)  # printer slot the receipt pours from


def scanner_and_can(c):
    # Scanner plate with one tidy red beam, tuna can sliding across it.
    c.rrect(566, 690, 212, 42, 16, (52, 60, 72), INK, 5)
    c.rrect(590, 700, 164, 20, 9, (96, 30, 44))
    c.circle(672, 710, 6, RED)
    # The one and only purchase: a tuna can with a fish on the label.
    c.rrect(612, 612, 120, 84, 10, (84, 140, 230), INK, 5)
    c.ellipse(672, 614, 60, 17, (206, 216, 226), INK, 4)
    c.ellipse(672, 614, 40, 10, (168, 180, 194))
    c.ellipse(664, 656, 30, 15, LIGHT)                       # fish body
    c.polygon([(690, 656), (712, 642), (712, 670)], LIGHT)  # fish tail
    c.circle(648, 652, 4, INK)
    c.rect(612, 680, 120, 8, LIGHT)
    # One neat scanner beam straight down the front of the can.
    c.line(700, 626, 700, 706, 5, RED)
    c.circle(700, 706, 6, RED)


def coffee(c):
    c.polygon([(508, 664), (556, 664), (549, 728), (515, 728)], LIGHT, INK, 4)
    c.rrect(503, 648, 58, 18, 7, (74, 84, 98), INK, 4)
    c.rect(512, 686, 40, 20, RED)


def receipt(c):
    """The joke: an absurdly long receipt for a single can of tuna.

    A white ribbon pours from the printer, folds over the counter edge and
    waves down the front panel almost to the floor.
    """
    centre = [(218, 584), (224, 644), (208, 704), (196, 762),
              (216, 824), (230, 882), (218, 942)]
    half = 36
    left = [(x - half, y) for x, y in centre]
    right = [(x + half, y) for x, y in reversed(centre)]
    # Dark backing slightly wider gives the ribbon its outline.
    wide = [(x - half - 5, y) for x, y in centre] + \
           [(x + half + 5, y) for x, y in reversed(centre)]
    c.polygon(wide, INK)
    c.polygon(left + right, PAPER)
    # Printed lines: the same tiny purchase, itemised forever.
    for i in range(11):
        y = 622 + i * 29
        if y > 918:
            break
        # Follow the ribbon's sideways drift.
        drift = 0
        for (x1, y1), (x2, y2) in zip(centre, centre[1:]):
            if y1 <= y <= y2:
                drift = x1 + (x2 - x1) * (y - y1) / (y2 - y1) - 218
                break
        c.rect(196 + drift, y, 28, 7, GREY)
        c.rect(232 + drift, y, 14, 7, GREY)
    c.rect(190, 912, 54, 9, RED)  # the grand total, near the floor
    # Printer slot drawn over the ribbon's top so the join reads clearly.
    c.rrect(186, 576, 64, 17, 7, INK)
    c.rect(196, 582, 44, 5, (90, 100, 112))


def cat_arms(c):
    # Right paw pressing the tuna can down onto the scanner.
    c.polyline([(606, 606), (640, 600)], 50, INK)
    c.polyline([(606, 606), (640, 600)], 40, ORANGE)
    c.ellipse(662, 600, 40, 21, ORANGE, INK, 5)
    for tx in (638, 660, 682):  # toe separations along the front edge
        c.line(tx, 608, tx, 618, 5, INK)
    # Left arm draped over the counter, paw gripping the receipt's edge
    # so its end and the red total stay visible beside the paw.
    path = [(316, 612), (288, 698), (264, 798), (258, 878)]
    c.polyline(path, 54, INK)
    c.polyline(path, 44, ORANGE)
    c.ellipse(260, 898, 38, 29, ORANGE, INK, 5)
    for tx in (242, 262, 280):
        c.line(tx, 884, tx, 902, 5, INK)


def counter(c):
    c.rect(0, 728, 1024, 34, COUNTER_TOP)
    c.rect(0, 728, 1024, 7, INK)
    c.rect(0, 756, 1024, 6, INK)
    c.rect(0, 762, 1024, 198, TEAL_DEEP)
    for x in range(128, 1024, 128):  # front panel seams
        c.rect(x, 762, 6, 198, TEAL_DARK)
    # Hanging moon sign and a paw logo keep the panel from being empty.
    c.line(430, 762, 430, 800, 6, INK)
    c.circle(430, 852, 52, NAVY, INK, 5)
    c.circle(446, 842, 30, MOON)
    c.circle(462, 832, 26, NAVY)
    for sx, sy in ((402, 822), (412, 876), (398, 852)):
        c.circle(sx, sy, 3.5, LIGHT)
    c.paw(610, 856, 1.7, TEAL)
    c.rrect(38, 806, 96, 62, 10, LIGHT, INK, 4)  # small open sign, icon only
    c.circle(66, 837, 17, YELLOW)
    c.circle(76, 830, 14, LIGHT)
    c.rect(92, 826, 30, 8, TEAL)
    c.rect(92, 842, 30, 8, TEAL)
    # Floor tiles.
    c.rect(0, 960, 1024, 64, FLOOR)
    c.rect(0, 960, 1024, 6, INK)
    for x in range(0, 1024, 128):
        c.rect(x, 960, 5, 64, (70, 76, 94))


def customer(c):
    # Sleepy customer on the right, whole figure inside the frame.
    c.rrect(842, 706, 118, 252, 34, PURPLE, INK, 5)          # coat
    c.ellipse(874, 968, 34, 14, INK)                          # shoes
    c.ellipse(932, 968, 34, 14, INK)
    c.circle(901, 640, 60, SKIN, INK, 5)                      # head
    c.ellipse(901, 600, 62, 38, HAIR)                         # hair cap
    for hx in (862, 901, 940):                                # fringe bumps
        c.circle(hx, 622, 21, HAIR)
    for ex in (876, 926):                                     # shut eyes
        c.line(ex - 14, 648, ex + 14, 652, 6, INK)
    c.ellipse(901, 686, 17, 22, (120, 44, 52), INK, 4)        # yawn
    c.ellipse(901, 696, 10, 9, PINK)
    # Arm down to a basket holding exactly one item.
    c.polyline([(852, 752), (800, 828)], 40, INK)
    c.polyline([(852, 752), (800, 828)], 31, PURPLE)
    c.circle(798, 834, 17, SKIN, INK, 4)
    c.line(758, 856, 798, 830, 6, INK)
    c.line(838, 856, 798, 830, 6, INK)
    c.rrect(776, 812, 42, 52, 7, (96, 196, 120), INK, 4)      # the one item
    c.polygon([(744, 856), (852, 856), (838, 946), (758, 946)], YELLOW, INK, 5)
    for bx in (772, 798, 824):
        c.line(bx, 866, bx - 4, 936, 6, INK)
    c.rect(744, 856, 108, 12, ORANGE_DARK)


def draw():
    c = Canvas(SIZE, SS)
    c.rect(0, 0, 1024, 1024, WALL)
    c.rect(0, 0, 1024, 58, CEILING)
    c.rect(0, 54, 1024, 7, INK)
    for lx in (90, 420, 750):  # ceiling tube lights
        c.rrect(lx, 16, 190, 24, 12, LIGHT)
    window(c)
    clock(c)
    shelf(c, 26, 330, 218, 3)
    shelf(c, 742, 292, 256, 4)
    cat_body(c)
    cat_head(c)
    counter(c)
    till(c)
    coffee(c)
    scanner_and_can(c)
    receipt(c)
    cat_arms(c)
    customer(c)
    return c


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    canvas = draw()
    write_png(out, canvas.downsample(), SIZE)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
