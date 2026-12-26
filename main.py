#!/usr/bin/env python3
"""Wordless Standoff: a robot vacuum duels one stubborn sock at high noon.

Pure standard library. Draws a 1024x1024 cartoon scene (supersampled 2x
for anti-aliasing) and writes entry.png to $MAKEFUN_OUTPUT_DIR or /output.
No text appears anywhere in the picture.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersample factor
W = H = 1024
CW, CH = W * SS, H * SS

INK = (58, 36, 28)          # warm dark-brown outline


class Canvas:
    def __init__(self):
        self.rows = [bytearray(CW * 3) for _ in range(CH)]

    # -- low level -----------------------------------------------------
    def px(self, x, y, color, alpha=255):
        if 0 <= x < CW and 0 <= y < CH:
            row = self.rows[y]
            i = x * 3
            if alpha >= 255:
                row[i], row[i + 1], row[i + 2] = color
            elif alpha > 0:
                a = alpha / 255.0
                row[i] = int(row[i] * (1 - a) + color[0] * a)
                row[i + 1] = int(row[i + 1] * (1 - a) + color[1] * a)
                row[i + 2] = int(row[i + 2] * (1 - a) + color[2] * a)

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        if alpha >= 255:
            row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            a = alpha / 255.0
            r, g, b = color
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(row[i] * (1 - a) + r * a)
                row[i + 1] = int(row[i + 1] * (1 - a) + g * a)
                row[i + 2] = int(row[i + 2] * (1 - a) + b * a)

    # -- shapes (logical 1024-space coordinates) -----------------------
    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, int(x0 * SS), int(x1 * SS) - 1, color, alpha)

    def grad_rect(self, x0, y0, x1, y1, top, bottom):
        n = max(1, int((y1 - y0) * SS))
        for k in range(n):
            t = k / n
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(int(y0 * SS) + k, int(x0 * SS), int(x1 * SS) - 1, c)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, int(cx - dx), int(cx + dx), color, alpha)

    def ellipse_ring(self, cx, cy, rx, ry, thick, color, alpha=255,
                     a0=None, a1=None):
        """Outline of an ellipse; optional angular range in degrees."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        th = thick * SS
        x_lo, x_hi = int(cx - rx - th), int(cx + rx + th)
        for y in range(int(cy - ry - th), int(cy + ry + th) + 1):
            for x in range(x_lo, x_hi + 1):
                d = math.hypot((x - cx) / rx, (y - cy) / ry)
                # approximate pixel distance from the curve
                if abs(d - 1.0) * min(rx, ry) <= th / 2:
                    if a0 is not None:
                        ang = math.degrees(math.atan2(-(y - cy), x - cx)) % 360
                        lo, hi = a0 % 360, a1 % 360
                        inside = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
                        if not inside:
                            continue
                    self.px(x, y, color, alpha)

    def polygon(self, pts, color, alpha=255):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]), color, alpha)

    def line(self, x0, y0, x1, y1, thick, color, alpha=255):
        x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
        r = thick * SS / 2
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for y in range(int(min(y0, y1) - r), int(max(y0, y1) + r) + 1):
            for x in range(int(min(x0, x1) - r), int(max(x0, x1) + r) + 1):
                t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
                if math.hypot(x - (x0 + t * dx), y - (y0 + t * dy)) <= r:
                    self.px(x, y, color, alpha)

    def polyline(self, pts, thick, color, alpha=255, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], thick, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)


def bezier(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts


def cowboy_hat(c, cx, cy, scale, tilt, band):
    """A little Stetson: wide brim + pinched crown, tilted for attitude."""
    tan, dark = (196, 141, 82), (150, 100, 55)
    # brim (two stacked ellipses, offset by tilt)
    c.ellipse(cx, cy + 4 * scale, 118 * scale, 27 * scale, dark)
    c.ellipse(cx, cy, 118 * scale, 27 * scale, tan)
    c.ellipse_ring(cx, cy, 118 * scale, 27 * scale, 5 * scale, INK)
    # crown
    crown = [(cx - 62 * scale, cy - 4 * scale),
             (cx - 52 * scale + tilt, cy - 62 * scale),
             (cx - 18 * scale + tilt, cy - 78 * scale),
             (cx + 26 * scale + tilt, cy - 76 * scale),
             (cx + 56 * scale + tilt, cy - 58 * scale),
             (cx + 64 * scale, cy - 4 * scale)]
    c.polygon(crown, tan)
    c.polyline(crown, 5 * scale, INK, closed=True)
    # pinch crease + hat band
    c.line(cx - 30 * scale + tilt, cy - 70 * scale,
           cx + 34 * scale + tilt, cy - 68 * scale, 6 * scale, dark)
    c.polygon([(cx - 63 * scale, cy - 16 * scale), (cx + 65 * scale, cy - 16 * scale),
               (cx + 64 * scale, cy - 2 * scale), (cx - 62 * scale, cy - 2 * scale)], band)
    c.polyline([(cx - 63 * scale, cy - 16 * scale), (cx + 65 * scale, cy - 16 * scale)],
               4 * scale, INK)


def draw():
    c = Canvas()

    # ---------- room: wall, window light, floor ----------
    c.grad_rect(0, 0, 1024, 575, (246, 214, 168), (238, 183, 132))
    # window with blinds, high-noon glare behind the duel
    c.rect(368, 58, 656, 452, (122, 84, 58))
    c.grad_rect(384, 74, 640, 436, (255, 244, 196), (255, 205, 130))
    c.circle(512, 205, 88, (255, 250, 222))
    c.circle(512, 205, 62, (255, 255, 240))
    for i in range(7):  # blind slats
        y = 92 + i * 50
        c.rect(384, y, 640, y + 13, (214, 164, 110))
    c.rect(502, 74, 522, 436, (122, 84, 58))
    # light shaft spilling onto the rug
    c.polygon([(392, 436), (632, 436), (760, 920), (270, 920)], (255, 236, 180), 70)
    # picture frame (blank landscape blob, no words) + floor lamp
    c.rect(96, 120, 252, 268, (110, 72, 48))
    c.rect(110, 134, 238, 254, (168, 205, 196))
    c.circle(196, 178, 24, (250, 214, 120))
    c.polygon([(110, 254), (168, 196), (214, 254)], (106, 150, 118))
    c.polygon([(168, 254), (216, 208), (238, 254)], (84, 128, 100))
    c.line(880, 300, 880, 600, 10, (90, 62, 44))
    c.polygon([(828, 300), (932, 300), (906, 208), (854, 208)], (244, 196, 110))
    c.polyline([(828, 300), (932, 300), (906, 208), (854, 208)], 5, INK, closed=True)
    c.ellipse(880, 606, 46, 10, (90, 62, 44))
    # baseboard + wood floor
    c.rect(0, 545, 1024, 578, (250, 236, 210))
    c.rect(0, 570, 1024, 578, (160, 110, 72))
    c.grad_rect(0, 578, 1024, 1024, (176, 118, 74), (138, 86, 52))
    for i, y in enumerate(range(622, 1024, 56)):
        c.rect(0, y, 1024, y + 4, (112, 70, 42))
        for x in range((i * 173) % 340, 1024, 340):
            c.rect(x, y - 52, x + 4, y, (112, 70, 42))

    # sofa silhouettes flanking the arena
    for sx in (28, 792):
        c.rect(sx, 452, sx + 204, 618, (96, 118, 128))
        c.rect(sx, 420, sx + 204, 500, (110, 134, 144))
        c.rect(sx - 6, 478, sx + 34, 618, (84, 104, 114))
        c.rect(sx + 170, 478, sx + 210, 618, (84, 104, 114))
        c.rect(sx + 44, 500, sx + 160, 560, (124, 148, 156))

    # ---------- the rug: a dusty main street ----------
    rug = [(118, 612), (906, 612), (982, 962), (42, 962)]
    c.polygon(rug, (166, 62, 52))
    inner = [(158, 646), (866, 646), (924, 928), (100, 928)]
    c.polygon(inner, (188, 82, 60))
    core = [(206, 682), (818, 682), (858, 896), (166, 896)]
    c.polygon(core, (198, 96, 66))
    c.polyline(rug, 7, INK, closed=True)
    c.polyline(inner, 5, (244, 214, 160), closed=True)
    # diamond pattern along the border
    for i in range(9):
        x = 196 + i * 79
        for y in (628, 944):
            c.polygon([(x, y - 13), (x + 17, y), (x, y + 13), (x - 17, y)],
                      (244, 214, 160))
            c.polygon([(x, y - 6), (x + 8, y), (x, y + 6), (x - 8, y)],
                      (58, 110, 116))
    # fringe
    for x in range(70, 970, 26):
        c.line(x, 962, x - 6, 992, 5, (244, 214, 160))

    # long dramatic shadows stretching toward the viewer
    c.polygon([(150, 828), (470, 828), (560, 982), (120, 982)], (90, 34, 30), 110)
    c.polygon([(600, 856), (830, 856), (900, 982), (640, 982)], (90, 34, 30), 110)

    # ---------- dust puffs behind the vacuum ----------
    for (x, y, r) in [(96, 800, 34), (66, 764, 26), (128, 758, 22), (52, 812, 20)]:
        c.circle(x, y, r, (238, 214, 182), 200)
        c.ellipse_ring(x, y, r, r, 4, (196, 160, 122), 200)

    # ================= THE VACUUM (left gunslinger) =================
    vx, vy = 312, 742
    # side brush first (behind body edge): three bristle "fingers"
    for ang in (-38, -8, 24):
        ex = 492 + 74 * math.cos(math.radians(ang))
        ey = 826 + 40 * math.sin(math.radians(ang))
        c.line(492, 826, ex, ey, 13, (244, 196, 84))
        c.line(492, 826, ex, ey, 5, INK)
        c.circle(ex, ey, 10, (244, 196, 84))
        c.ellipse_ring(ex, ey, 10, 10, 4, INK)
    c.circle(492, 826, 17, (70, 76, 84))
    c.ellipse_ring(492, 826, 17, 17, 5, INK)

    # body: dark shell, lighter top deck
    c.ellipse(vx, vy + 26, 216, 96, (44, 52, 60))
    c.ellipse(vx, vy, 216, 96, (66, 84, 96))
    c.ellipse_ring(vx, vy, 216, 96, 8, INK)
    c.ellipse(vx - 8, vy - 26, 178, 70, (96, 120, 132))
    c.ellipse_ring(vx - 8, vy - 26, 178, 70, 5, (52, 66, 76))
    # glossy highlight sweep
    c.ellipse(vx - 92, vy - 52, 74, 22, (190, 216, 226), 150)
    # front bumper band facing the sock
    c.ellipse_ring(vx, vy + 4, 200, 84, 20, (38, 44, 52), 255, -52, 52)
    for i in range(5):  # bumper sensor dots
        a = math.radians(-36 + i * 18)
        c.circle(vx + 200 * math.cos(a), vy + 4 - 84 * math.sin(a), 7, (140, 220, 220))
    # dustbin seam + power button
    c.ellipse_ring(vx - 118, vy - 18, 52, 30, 5, (52, 66, 76))
    c.circle(vx - 118, vy - 22, 13, (240, 120, 90))
    c.ellipse_ring(vx - 118, vy - 22, 13, 13, 4, INK)

    # lidar turret, swivelled toward the enemy like a squinting eye
    c.ellipse(vx + 62, vy - 88, 58, 30, (44, 52, 60))
    c.rect(vx + 12, vy - 122, vx + 112, vy - 88, (66, 84, 96))
    c.ellipse(vx + 62, vy - 122, 50, 22, (96, 120, 132))
    c.ellipse_ring(vx + 62, vy - 122, 50, 22, 5, INK)
    c.line(vx + 12, vy - 122, vx + 12, vy - 88, 6, INK)
    c.line(vx + 112, vy - 122, vx + 112, vy - 88, 6, INK)
    # the eye: white, pupil locked on the sock, angry brow
    c.ellipse(vx + 84, vy - 104, 30, 19, (252, 250, 240))
    c.ellipse_ring(vx + 84, vy - 104, 30, 19, 5, INK)
    c.circle(vx + 98, vy - 103, 9, (30, 26, 24))
    c.circle(vx + 102, vy - 107, 3, (255, 255, 255))
    c.line(vx + 48, vy - 134, vx + 116, vy - 118, 12, INK)
    # gritted vent grille low on the bumper: a clenched jaw
    for i in range(4):
        x = vx + 138 + i * 19
        c.line(x, vy + 30, x + 8, vy + 50, 7, (24, 30, 36))

    cowboy_hat(c, vx - 96, vy - 112, 0.88, -16, (176, 58, 52))
    # sweat drop of pure nerves
    c.polygon([(vx + 168, vy - 150), (vx + 186, vy - 112), (vx + 150, vy - 112)],
              (120, 200, 235))
    c.circle(vx + 168, vy - 112, 18, (120, 200, 235))
    c.ellipse_ring(vx + 168, vy - 112, 18, 18, 4, (70, 140, 180))

    # ================= THE SOCK (right gunslinger) =================
    # outline: cuff at top, leg down, heel bulge, foot toeing toward vacuum
    sock = []
    sock += bezier((688, 452), (682, 560), (684, 640), (688, 706))       # left leg
    sock += bezier((688, 706), (660, 748), (612, 762), (584, 788))       # into foot top
    sock += bezier((584, 788), (556, 812), (562, 852), (604, 862))       # toe round
    sock += bezier((604, 862), (690, 872), (786, 868), (824, 856))       # sole
    sock += bezier((824, 856), (856, 806), (852, 742), (826, 700))       # heel bulge
    sock += bezier((826, 700), (812, 620), (808, 540), (806, 452))       # right leg
    sock += bezier((806, 452), (768, 434), (726, 434), (688, 452))       # cuff top
    c.polygon(sock, (250, 240, 222))
    # shading down the right side + under the foot
    shade = bezier((806, 452), (812, 620), (840, 760), (824, 856)) + \
        bezier((824, 856), (780, 866), (730, 868), (700, 866)) + \
        bezier((700, 866), (742, 700), (756, 560), (758, 446))
    c.polygon(shade, (232, 214, 188))
    # cuff stripes (clipped by hand to the leg width)
    for i, col in enumerate([(196, 62, 54), (250, 240, 222), (58, 120, 128),
                             (250, 240, 222), (196, 62, 54)]):
        y = 452 + i * 26
        c.rect(686, y, 808, y + 26, col)
    c.rect(686, 452, 700, 582, (0, 0, 0), 0)  # no-op keeps stripe edges honest
    # toe cap + heel patch
    toe = bezier((584, 788), (556, 812), (562, 852), (604, 862)) + \
        bezier((604, 862), (636, 866), (656, 864), (668, 858)) + \
        bezier((668, 858), (646, 820), (622, 796), (584, 788))
    c.polygon(toe, (58, 120, 128))
    heel = bezier((826, 700), (852, 742), (856, 806), (824, 856)) + \
        bezier((824, 856), (796, 862), (772, 862), (756, 856)) + \
        bezier((756, 856), (780, 790), (800, 738), (826, 700))
    c.polygon(heel, (196, 62, 54))
    # knit texture: little chevrons down the leg
    for row in range(6):
        y = 606 + row * 30
        for x in (716, 748, 780):
            c.polyline([(x - 9, y), (x, y + 9), (x + 9, y)], 4, (216, 196, 168))
    c.polyline(sock, 8, INK, closed=True)
    c.line(686, 582, 808, 582, 6, INK)

    # face: narrowed eyes glaring left, flat stubborn mouth
    for ex in (716, 764):
        c.ellipse(ex, 636, 17, 12, (252, 250, 240))
        c.ellipse_ring(ex, 636, 17, 12, 4, INK)
        c.circle(ex - 7, 637, 6, (30, 26, 24))
    c.line(694, 612, 734, 624, 10, INK)     # brows slanting down-in
    c.line(788, 612, 748, 624, 10, INK)
    c.polyline([(716, 682), (740, 676), (764, 682)], 7, INK)  # grimace
    c.circle(700, 664, 13, (246, 170, 150), 170)              # cheek
    # yarn arm hovering by its "holster", fingers twitching to draw
    arm = bezier((692, 702), (634, 700), (604, 714), (612, 732))
    c.polyline(arm, 24, INK)
    c.polyline(arm, 15, (250, 240, 222))
    c.circle(612, 736, 15, (250, 240, 222))
    c.ellipse_ring(612, 736, 15, 15, 5, INK)
    for dx, dy in [(-20, 20), (-4, 28), (14, 24)]:
        c.line(612, 742, 612 + dx, 742 + dy, 11, INK)
        c.line(612, 742, 612 + dx, 742 + dy, 6, (250, 240, 222))
    # bandana knot at the cuff + its own little hat
    c.polygon([(806, 500), (856, 528), (812, 556)], (196, 62, 54))
    c.polyline([(806, 500), (856, 528), (812, 556)], 5, INK, closed=True)
    c.circle(806, 528, 13, (166, 48, 42))
    c.ellipse_ring(806, 528, 13, 13, 4, INK)
    cowboy_hat(c, 748, 442, 0.72, 12, (58, 120, 128))
    # sweat drop, mirrored
    c.polygon([(862, 470), (878, 504), (846, 504)], (120, 200, 235))
    c.circle(862, 504, 16, (120, 200, 235))
    c.ellipse_ring(862, 504, 16, 16, 4, (70, 140, 180))

    # ---------- tumbleweed of dust bunny rolling through the foreground ----------
    tx, ty = 506, 902
    c.ellipse(tx, ty + 40, 66, 13, (90, 34, 30), 120)
    c.circle(tx, ty, 44, (214, 196, 176), 235)
    for i in range(16):
        a = i * 2.39996  # golden-angle scribble of tangled lint
        r1, r2 = 12 + (i % 4) * 8, 36 + (i % 3) * 9
        c.line(tx + r1 * math.cos(a), ty + r1 * math.sin(a) * 0.85,
               tx + r2 * math.cos(a + 0.9), ty + r2 * math.sin(a + 0.9) * 0.85,
               6, (156, 134, 116))
    c.ellipse_ring(tx, ty, 44, 40, 5, (156, 134, 116))
    c.circle(tx - 8, ty - 6, 13, (232, 218, 198))
    for dx in (-118, -92):  # motion ticks trailing it
        c.line(tx + dx, ty + 22, tx + dx + 38, ty + 22, 7, (244, 214, 160))

    # a single spark of tension crackling between the rivals' glares
    sx, sy = 548, 648
    c.polygon([(sx, sy - 34), (sx + 9, sy - 9), (sx + 34, sy), (sx + 9, sy + 9),
               (sx, sy + 34), (sx - 9, sy + 9), (sx - 34, sy), (sx - 9, sy - 9)],
              (255, 214, 92))
    c.circle(sx, sy, 8, (255, 246, 210))

    # cactus in a pot, far right: the desert came indoors
    c.polygon([(918, 640), (986, 640), (972, 706), (932, 706)], (176, 92, 58))
    c.polyline([(918, 640), (986, 640), (972, 706), (932, 706)], 5, INK, closed=True)
    c.rect(940, 516, 964, 642, (84, 140, 92))
    c.ellipse(952, 516, 12, 16, (84, 140, 92))
    c.polyline([(940, 580), (918, 580), (918, 540)], 15, (84, 140, 92))
    c.polyline([(964, 600), (986, 600), (986, 556)], 15, (84, 140, 92))
    for y in range(536, 632, 22):
        c.line(946, y, 958, y, 4, (240, 240, 210))

    # vignette
    for i in range(46):
        a = int(70 * (1 - i / 46))
        c.rect(0, i * 2, 1024, i * 2 + 2, (70, 38, 24), a // 2)
        c.rect(0, 1024 - i * 2 - 2, 1024, 1024 - i * 2, (70, 38, 24), a)
        c.rect(i * 2, 0, i * 2 + 2, 1024, (70, 38, 24), a // 2)
        c.rect(1024 - i * 2 - 2, 0, 1024 - i * 2, 1024, (70, 38, 24), a // 2)
    return c


def write_png(canvas, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        top, bot = canvas.rows[2 * y], canvas.rows[2 * y + 1]
        for x in range(W):
            i = x * 6
            raw += bytes((
                (top[i] + top[i + 3] + bot[i] + bot[i + 3]) // 4,
                (top[i + 1] + top[i + 4] + bot[i + 1] + bot[i + 4]) // 4,
                (top[i + 2] + top[i + 5] + bot[i + 2] + bot[i + 5]) // 4,
            ))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(draw(), os.path.join(out_dir, "entry.png"))
    assert 0 < size <= 1024 * 1024, size
    print(f"entry.png written: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
