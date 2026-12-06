"""Cutest Cat Photo Contest — entry program.

Draws an original cute-kitten illustration programmatically and writes it
to $MAKEFUN_OUTPUT_DIR/entry.png (default /output).

Stdlib only: hashlib, math, os, struct, sys, zlib. No network, no
third-party packages, no Pillow. Deterministic: repeated runs produce
byte-identical output.

The picture stacks the cute signals the winners' playbook records for
this bounty type — baby proportions, huge glossy amber eyes, tongue out
(blep), a daisy crown, a smiling plush fish hugged in both front paws,
one paw waving with pink toe beans — on a plain bright warm background,
front-on, the cat filling the frame. Shapes are drawn with radial
shading and soft feathered edges to approximate a soft 3D-render look
rather than flat poster shapes.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = H = 1024
MAX_BYTES = 1_048_576
MAX_DIMENSION = 1024
OUTPUT_NAME = "entry.png"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def clamp255(value):
    if value < 0:
        return 0
    if value > 255:
        return 255
    return int(value)


class Canvas:
    """A plain RGB pixel buffer with soft-edged shape primitives."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level -----------------------------------------------------
    def blend(self, x, y, rgb, a):
        if a <= 0.0:
            return
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            px = self.px
            if a >= 1.0:
                px[i] = rgb[0]
                px[i + 1] = rgb[1]
                px[i + 2] = rgb[2]
            else:
                px[i] = int(px[i] + (rgb[0] - px[i]) * a)
                px[i + 1] = int(px[i + 1] + (rgb[1] - px[i + 1]) * a)
                px[i + 2] = int(px[i + 2] + (rgb[2] - px[i + 2]) * a)

    def disc(self, cx, cy, r, rgb, alpha=1.0):
        self.ellipse(cx, cy, r, r, rgb, shade=0.0, hi=0.0, alpha=alpha)

    # -- fills ---------------------------------------------------------
    def vgrad(self, top, bottom):
        """Vertical gradient, one flat colour per row (fast path)."""
        w, h, px = self.w, self.h, self.px
        for y in range(h):
            t = y / (h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            base = y * w * 3
            px[base:base + w * 3] = bytes((r, g, b)) * w

    def glow(self, cx, cy, r, rgb, peak):
        """Soft radial light: strongest at the centre, fading to zero."""
        w, h, px = self.w, self.h, self.px
        x0 = max(0, int(cx - r))
        x1 = min(w - 1, int(cx + r))
        y0 = max(0, int(cy - r))
        y1 = min(h - 1, int(cy + r))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / r
            dy2 = dy * dy
            row = y * w
            for x in range(x0, x1 + 1):
                dx = (x - cx) / r
                q = dx * dx + dy2
                if q >= 1.0:
                    continue
                a = peak * (1.0 - q)
                i = (row + x) * 3
                px[i] = int(px[i] + (rgb[0] - px[i]) * a)
                px[i + 1] = int(px[i + 1] + (rgb[1] - px[i + 1]) * a)
                px[i + 2] = int(px[i + 2] + (rgb[2] - px[i + 2]) * a)

    def ellipse(self, cx, cy, rx, ry, base, shade=0.0, hi=0.0,
                lx=-0.4, ly=-0.4, alpha=1.0):
        """Filled ellipse with radial shading.

        `shade` darkens toward the rim (q = normalised radius squared),
        `hi` adds a soft highlight near the normalised light point
        (lx, ly). Edges feather over ~0.1 of the radius.
        """
        w, h, px = self.w, self.h, self.px
        x0 = max(0, int(cx - rx - 2))
        x1 = min(w - 1, int(cx + rx + 2))
        y0 = max(0, int(cy - ry - 2))
        y1 = min(h - 1, int(cy + ry + 2))
        r0, g0, b0 = base
        inv_rx = 1.0 / rx
        inv_ry = 1.0 / ry
        for y in range(y0, y1 + 1):
            dy = (y - cy) * inv_ry
            dy2 = dy * dy
            ly2 = (dy - ly) * (dy - ly)
            row = y * w
            for x in range(x0, x1 + 1):
                dx = (x - cx) * inv_rx
                q = dx * dx + dy2
                if q >= 1.21:
                    continue
                if q < 1.0:
                    a = alpha
                else:
                    a = alpha * (1.1 - math.sqrt(q)) * 10.0
                    if a <= 0.0:
                        continue
                f = 1.0 - shade * q
                if hi:
                    hq = (dx - lx) * (dx - lx) + ly2
                    if hq < 1.0:
                        f += hi * (1.0 - hq)
                r = clamp255(r0 * f)
                g = clamp255(g0 * f)
                b = clamp255(b0 * f)
                i = (row + x) * 3
                if a >= 1.0:
                    px[i] = r
                    px[i + 1] = g
                    px[i + 2] = b
                else:
                    px[i] = int(px[i] + (r - px[i]) * a)
                    px[i + 1] = int(px[i + 1] + (g - px[i + 1]) * a)
                    px[i + 2] = int(px[i + 2] + (b - px[i + 2]) * a)

    def rellipse(self, cx, cy, rx, ry, angle_deg, base, shade=0.0,
                 hi=0.0, alpha=1.0):
        """Ellipse rotated by angle_deg (long axis ry tilts with it)."""
        w, h, px = self.w, self.h, self.px
        th = math.radians(angle_deg)
        cos_t = math.cos(th)
        sin_t = math.sin(th)
        reach = max(rx, ry) + 2
        x0 = max(0, int(cx - reach))
        x1 = min(w - 1, int(cx + reach))
        y0 = max(0, int(cy - reach))
        y1 = min(h - 1, int(cy + reach))
        r0, g0, b0 = base
        inv_rx = 1.0 / rx
        inv_ry = 1.0 / ry
        for y in range(y0, y1 + 1):
            dy = y - cy
            row = y * w
            for x in range(x0, x1 + 1):
                dx = x - cx
                u = (cos_t * dx + sin_t * dy) * inv_rx
                v = (-sin_t * dx + cos_t * dy) * inv_ry
                q = u * u + v * v
                if q >= 1.21:
                    continue
                if q < 1.0:
                    a = alpha
                else:
                    a = alpha * (1.1 - math.sqrt(q)) * 10.0
                    if a <= 0.0:
                        continue
                f = 1.0 - shade * q
                if hi:
                    hq = (u + 0.4) * (u + 0.4) + (v + 0.4) * (v + 0.4)
                    if hq < 1.0:
                        f += hi * (1.0 - hq)
                r = clamp255(r0 * f)
                g = clamp255(g0 * f)
                b = clamp255(b0 * f)
                i = (row + x) * 3
                if a >= 1.0:
                    px[i] = r
                    px[i + 1] = g
                    px[i + 2] = b
                else:
                    px[i] = int(px[i] + (r - px[i]) * a)
                    px[i + 1] = int(px[i + 1] + (g - px[i + 1]) * a)
                    px[i + 2] = int(px[i + 2] + (b - px[i + 2]) * a)

    def triangle(self, p1, p2, p3, rgb, alpha=1.0):
        """Filled triangle with a 2 px feathered edge."""
        w, h = self.w, self.h
        xs = (p1[0], p2[0], p3[0])
        ys = (p1[1], p2[1], p3[1])
        x0 = max(0, int(min(xs)) - 2)
        x1 = min(w - 1, int(max(xs)) + 2)
        y0 = max(0, int(min(ys)) - 2)
        y1 = min(h - 1, int(max(ys)) + 2)
        area2 = (p2[0] - p1[0]) * (p3[1] - p1[1]) \
            - (p2[1] - p1[1]) * (p3[0] - p1[0])
        if area2 == 0:
            return
        sign = 1.0 if area2 > 0 else -1.0
        e1 = (p2[0] - p1[0], p2[1] - p1[1])
        e2 = (p3[0] - p2[0], p3[1] - p2[1])
        e3 = (p1[0] - p3[0], p1[1] - p3[1])
        l1 = math.hypot(*e1)
        l2 = math.hypot(*e2)
        l3 = math.hypot(*e3)
        for y in range(y0, y1 + 1):
            row = y * w
            for x in range(x0, x1 + 1):
                d1 = sign * (e1[0] * (y - p1[1]) - e1[1] * (x - p1[0])) / l1
                d2 = sign * (e2[0] * (y - p2[1]) - e2[1] * (x - p2[0])) / l2
                d3 = sign * (e3[0] * (y - p3[1]) - e3[1] * (x - p3[0])) / l3
                m = d1
                if d2 < m:
                    m = d2
                if d3 < m:
                    m = d3
                if m < 0.0:
                    continue
                a = alpha if m >= 2.0 else alpha * m / 2.0
                self.blend(x, y, rgb, a)

    # -- strokes -------------------------------------------------------
    def bezier(self, p0, p1, p2, rgb, alpha, width):
        steps = int(math.hypot(p2[0] - p0[0], p2[1] - p0[1]) * 1.2) + 8
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            u = 1.0 - t
            x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
            self.disc(x, y, r, rgb, alpha)

    def line(self, p0, p1, rgb, alpha, width):
        steps = int(math.hypot(p1[0] - p0[0], p1[1] - p0[1])) + 4
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            self.disc(x, y, r, rgb, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, rgb, alpha, width):
        steps = int(abs(a1 - a0) / 180.0 * max(rx, ry) * 1.6) + 8
        r = width / 2.0
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.disc(cx + rx * math.cos(a), cy + ry * math.sin(a),
                      r, rgb, alpha)

    def capsule(self, p0, p1, r, rgb, alpha=1.0, shade=0.0):
        """Thick rounded limb along the segment p0 -> p1."""
        steps = int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / (r * 0.6)) + 2
        for i in range(steps + 1):
            t = i / steps
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            self.ellipse(x, y, r, r, rgb, shade=shade, alpha=alpha)


# -- colours -----------------------------------------------------------
CREAM = (252, 243, 230)
CREAM_LIGHT = (255, 250, 242)
FUR_SHADE = (238, 222, 200)
PINK = (245, 170, 180)
PINK_DEEP = (238, 125, 140)
TONGUE = (247, 155, 170)
AMBER = (245, 170, 55)
AMBER_LIGHT = (255, 205, 95)
DARK = (40, 28, 22)
RIM = (96, 62, 38)
WHISKER = (130, 105, 85)
FISH_BLUE = (145, 205, 235)
FISH_BELLY = (215, 238, 248)
FISH_DARK = (105, 175, 210)
DAISY_YELLOW = (255, 200, 60)
WHITE = (255, 255, 255)


def draw_daisy(cv, cx, cy):
    """One small white daisy: six petals around a yellow centre."""
    for k in range(6):
        a = math.radians(k * 60.0 + 15.0)
        px = cx + 15.0 * math.cos(a)
        py = cy + 15.0 * math.sin(a)
        cv.rellipse(px, py, 9.0, 17.0, math.degrees(a) + 90.0,
                    WHITE, shade=0.06)
    cv.disc(cx, cy, 10.0, (230, 170, 30))
    cv.disc(cx, cy, 8.0, DAISY_YELLOW, alpha=1.0)


def draw_eye(cv, cx, cy):
    """One huge glossy amber eye with lash line and highlights."""
    # dark rim, then white of the eye
    cv.ellipse(cx, cy, 84, 90, RIM)
    cv.ellipse(cx, cy, 80, 86, WHITE, shade=0.04)
    # amber iris, darker at the rim, lighter toward the top-left
    cv.ellipse(cx, cy, 62, 66, AMBER, shade=0.28, hi=0.22)
    cv.ellipse(cx - 14, cy - 16, 34, 36, AMBER_LIGHT, alpha=0.45)
    # tall dark pupil
    cv.ellipse(cx, cy + 2, 24, 42, DARK)
    # glossy highlights
    cv.disc(cx - 22, cy - 26, 15.0, WHITE)
    cv.disc(cx + 18, cy + 24, 6.0, WHITE, alpha=0.9)
    # upper lash line
    cv.arc(cx, cy, 80, 86, 200, 340, RIM, 1.0, 6.0)


def draw_scene(cv):
    # -- plain bright warm background ----------------------------------
    cv.vgrad((255, 243, 222), (255, 224, 192))
    cv.glow(512, 420, 560, WHITE, 0.12)
    # a few very soft pastel bokeh dots, kept faint and out of the way
    cv.glow(120, 150, 42, (255, 210, 215), 0.35)
    cv.glow(905, 175, 55, (255, 230, 170), 0.35)
    cv.glow(880, 855, 46, (255, 205, 210), 0.30)
    cv.glow(135, 830, 50, (205, 225, 245), 0.30)

    # -- soft ground shadow --------------------------------------------
    cv.ellipse(512, 962, 330, 40, (120, 90, 70), alpha=0.16)

    # -- curled tail, peeking out on the left ---------------------------
    # Two passes: a slightly larger, darker underlay offset down-right
    # for a soft drop shadow, then the flat-cream tail on top. Flat
    # fills only — shaded discs would ring like a caterpillar.
    tail_pts = [(255, 845), (150, 800), (128, 700), (185, 618)]
    for (dx, dy, rad, colour) in [(4, 6, 3, (232, 214, 192)),
                                  (0, 0, 0, CREAM)]:
        for i in range(48):
            t = i / 47.0
            x, y = catmull(tail_pts, t)
            r = 52.0 - 24.0 * t + rad
            cv.ellipse(x + dx, y + dy, r, r, colour)
    cv.ellipse(185, 618, 26, 26, CREAM)

    # -- body ------------------------------------------------------------
    cv.ellipse(512, 780, 300, 210, CREAM, shade=0.15, hi=0.10)
    cv.ellipse(512, 825, 190, 130, CREAM_LIGHT, shade=0.05)
    # soft shadow where the chin will fall on the chest
    cv.ellipse(512, 648, 180, 42, (120, 90, 70), alpha=0.10)

    # -- waving arm (right side, raised): one smooth rotated ellipse,
    # not a capsule of discs (those ring like a caterpillar)
    cv.rellipse(764, 656, 46, 112, -137, CREAM, shade=0.12, hi=0.08)

    # -- ears (drawn before the head so the head overlaps their base) ----
    cv.rellipse(330, 232, 58, 102, 160, CREAM, shade=0.13, hi=0.08)
    cv.rellipse(694, 232, 58, 102, -160, CREAM, shade=0.13, hi=0.08)
    cv.rellipse(338, 252, 30, 62, 160, PINK, shade=0.08)
    cv.rellipse(686, 252, 30, 62, -160, PINK, shade=0.08)

    # -- head: big and round, baby proportions ---------------------------
    cv.ellipse(512, 430, 265, 265, CREAM, shade=0.15, hi=0.11)

    # -- daisy crown across the forehead ----------------------------------
    cv.rellipse(392, 236, 26, 12, -25, (140, 190, 110), shade=0.08)
    cv.rellipse(632, 236, 26, 12, 25, (140, 190, 110), shade=0.08)
    for (dx, dy) in [(390, 214), (450, 190), (512, 180),
                     (574, 190), (634, 214)]:
        draw_daisy(cv, dx, dy)

    # -- plush fish, hugged at the chest ----------------------------------
    # The fish faces left; its eye and smile sit clear of the paws so
    # the face reads instead of hiding under them.
    cv.triangle((668, 762), (668, 848), (738, 805), FISH_BLUE)
    cv.ellipse(512, 805, 165, 88, FISH_BLUE, shade=0.12, hi=0.10)
    cv.ellipse(512, 830, 120, 46, FISH_BELLY, alpha=0.85)
    cv.triangle((480, 730), (546, 730), (513, 690), FISH_DARK)
    for sx in (500, 545, 590):
        cv.ellipse(sx, 766, 8, 30, FISH_DARK, alpha=0.4)
    # the fish's own cute face: big eye, smile, blush
    cv.disc(400, 770, 17.0, WHITE)
    cv.disc(400, 770, 8.5, DARK)
    cv.disc(397, 767, 3.5, WHITE)
    cv.arc(400, 792, 22, 14, 15, 165, RIM, 1.0, 4.0)
    cv.ellipse(372, 800, 15, 8, PINK, alpha=0.55)

    # -- front paws wrapped over the fish, low so the fish's face shows ----
    cv.ellipse(375, 845, 56, 36, CREAM, shade=0.10, hi=0.08)
    cv.ellipse(649, 845, 56, 36, CREAM, shade=0.10, hi=0.08)
    for px in (362, 382):
        cv.line((px, 860), (px, 874), RIM, 0.7, 3.0)
    for px in (636, 656):
        cv.line((px, 860), (px, 874), RIM, 0.7, 3.0)

    # -- waving paw with pink toe beans ------------------------------------
    cv.ellipse(845, 565, 62, 72, CREAM, shade=0.12, hi=0.10)
    cv.ellipse(845, 592, 30, 22, PINK, shade=0.06)
    for (bx, by) in [(814, 532), (837, 519), (861, 519), (884, 533)]:
        cv.disc(bx, by, 11.0, PINK)
    # little motion ticks beside the waving paw
    cv.line((908, 500), (928, 478), WHISKER, 0.6, 4.0)
    cv.line((922, 528), (946, 516), WHISKER, 0.6, 4.0)
    cv.line((912, 556), (938, 556), WHISKER, 0.6, 4.0)

    # -- face ----------------------------------------------------------------
    draw_eye(cv, 405, 425)
    draw_eye(cv, 619, 425)

    # blush on both cheeks
    cv.ellipse(322, 545, 44, 26, PINK, alpha=0.45)
    cv.ellipse(702, 545, 44, 26, PINK, alpha=0.45)

    # whiskers
    for (sx, sy, ex, ey) in [(352, 512, 228, 472), (350, 528, 222, 526),
                             (352, 544, 232, 580)]:
        cv.line((sx, sy), (ex, ey), WHISKER, 0.55, 2.5)
    for (sx, sy, ex, ey) in [(672, 512, 796, 472), (674, 528, 802, 526),
                             (672, 544, 792, 580)]:
        cv.line((sx, sy), (ex, ey), WHISKER, 0.55, 2.5)

    # nose, mouth, and the blep tongue
    cv.triangle((495, 540), (529, 540), (512, 562), PINK_DEEP)
    cv.line((512, 562), (512, 578), RIM, 0.9, 3.0)
    cv.bezier((512, 578), (496, 594), (478, 590), RIM, 0.9, 3.0)
    cv.bezier((512, 578), (528, 594), (546, 590), RIM, 0.9, 3.0)
    cv.ellipse(512, 618, 30, 38, TONGUE, shade=0.08, hi=0.06)
    cv.line((512, 596), (512, 640), (210, 110, 125), 0.8, 3.0)


def catmull(points, t):
    """Point on the Catmull-Rom spline through `points` at parameter t."""
    n = len(points) - 1
    if t <= 0.0:
        return float(points[0][0]), float(points[0][1])
    if t >= 1.0:
        return float(points[-1][0]), float(points[-1][1])
    seg = min(int(t * n), n - 1)
    u = t * n - seg
    p0 = points[max(seg - 1, 0)]
    p1 = points[seg]
    p2 = points[seg + 1]
    p3 = points[min(seg + 2, n)]
    u2 = u * u
    u3 = u2 * u
    x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * u
               + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * u2
               + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * u3)
    y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * u
               + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * u2
               + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * u3)
    return x, y


# -- PNG encoding (stdlib only) -----------------------------------------
def _chunk(chunk_type, payload):
    out = struct.pack(">I", len(payload)) + chunk_type + payload
    out += struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)
    return out


def write_png(path, px, w, h):
    """Encode 8-bit RGB pixels as a PNG (Up filter, zlib level 9)."""
    stride = w * 3
    scanlines = bytearray()
    prev = bytes(stride)
    for y in range(h):
        row = bytes(px[y * stride:(y + 1) * stride])
        if y == 0:
            scanlines.append(0)
            scanlines += row
        else:
            scanlines.append(2)
            scanlines += bytes((a - b) & 0xFF for a, b in zip(row, prev))
        prev = row
    png = bytearray(PNG_MAGIC)
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(scanlines), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(png)
    return len(png)


def read_png_dimensions(data):
    if len(data) < 33 or data[:8] != PNG_MAGIC:
        return None
    length = struct.unpack(">I", data[8:12])[0]
    if data[12:16] != b"IHDR" or length != 13:
        return None
    return struct.unpack(">II", data[16:24])


def fail(message):
    print("error: " + message, file=sys.stderr)
    return 1


def main():
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    output_path = os.path.join(output_dir, OUTPUT_NAME)

    canvas = Canvas(W, H)
    draw_scene(canvas)

    try:
        os.makedirs(output_dir, exist_ok=True)
        size = write_png(output_path, canvas.px, W, H)
    except OSError as exc:
        return fail("cannot write %s: %s" % (output_path, exc))

    if size > MAX_BYTES:
        return fail("entry.png is %d bytes, over the 1 MiB gate" % size)
    try:
        with open(output_path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        return fail("cannot verify %s: %s" % (output_path, exc))
    dimensions = read_png_dimensions(data)
    if dimensions is None:
        return fail("entry.png has no readable IHDR chunk")
    width, height = dimensions
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        return fail("entry.png is %dx%d, over the 1024x1024 gate"
                    % (width, height))

    print("wrote %s (%d bytes, %dx%d, sha256 %s)"
          % (output_path, size, width, height,
             hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
