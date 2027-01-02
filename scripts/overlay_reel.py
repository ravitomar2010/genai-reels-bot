"""Shared finish and graphics of the reels: camera look, cut punches, large words that land on spoken words, countdown,
marks tracked to the 3D scene, word-by-word captions. Each reel module draws its own beats in graphics(g). Pillow only."""
import math

from PIL import Image, ImageDraw

import gift_shots as S
import overlay_gift as OG
import reel_core
from recut import reel_zoom
from overlay_food import RED, WHITE, YEL, ease, post
from overlay_gift import GREEN, INK, J, captions, font, slam, text

CYAN = (110, 226, 236)


def begin(spec, tl, total, words=None, job=None):
    reel_core.load(spec["scene"]["world"])
    OG.begin(spec, tl, total, words, job)
    J["recut"] = spec.get("recut", {})


class G:
    """Everything a beat needs: the drawing, the time, the shot, and helpers."""
    RED, WHITE, YEL, GREEN, INK, CYAN = RED, WHITE, YEL, GREEN, INK, CYAN

    def __init__(self, d, t, i, W, H):
        self.d, self.t, self.i, self.W, self.H = d, t, i, W, H
        self.act, self.n, self.s, self.e = i["act"], S.nth(i["k"]), i["start"], i["end"]
        r, self.mt, mi = J.get("recut", {}).get(f"{self.act}:{self.n}", {}), t, i
        if "from" in r:                                    # the picture comes from another moment of the 3D
            self.mt = r["from"][0] + (r["from"][1] - r["from"][0]) * (t - self.s) / (self.e - self.s)
            mi = S.shot_of(self.mt, J)
        self.cam = S.pose(self.mt, J, mi)
        self.job = J
        self.cap = 1400

    def at(self, w, q=.5, act=None):
        return S.cue(J, act or self.act, w, q)

    def k(self, a, dur=.22):
        return ease((self.t - a) / dur)

    def pt(self, p):
        q, r = S.project(p, self.cam[0], self.cam[1], self.cam[3], self.W, self.H), J.get("recut", {}).get(f"{self.act}:{self.n}")
        if q and r:                                        # the finish zoomed or moved this shot
            z = reel_zoom(r, self.i, self.t)
            q = (self.W / 2 + (q[0] - self.W / 2) * z, self.H / 2 + (q[1] - self.H / 2) * z + r.get("dy", 0) * self.H / 1920)
        return q

    def word(self, s, y, at, size, col=WHITE, sw=14, big=1.3):
        z = slam(self.t, at, size, big)
        if z:
            text(self.d, (self.W / 2, y), s, font(z), col, sw=sw)

    def two(self, a, b, ta, tb, ca=WHITE, cb=YEL, sa=124, sb=136, ya=325, yb=478):
        self.word(a, ya, ta, sa, ca)
        if b:
            self.word(b, yb, tb, sb, cb, 15)

    def label(self, p, s, size=56, col=WHITE, sw=10):
        if p:
            text(self.d, p, s, font(size), col, sw=sw)

    def badge(self, p, s, k=1.0, col=YEL, r=46, size=60):
        r = r * k
        if not p or r < 8:
            return
        x, y = p
        self.d.ellipse([x - r, y - r, x + r, y + r], fill=(*INK, 255))
        self.d.ellipse([x - r + 5, y - r + 5, x + r - 5, y + r - 5], fill=(*col, 255))
        text(self.d, (x, y - 2), s, font(max(8, int(size * k))), INK, sw=0)

    def ring(self, p, r, col, w=12, k=1.0):
        if not p or k <= 0:
            return
        r = r * (1 + .8 * (1 - k))
        for c, ww in ((INK, w + 10), (col, w)):
            self.d.ellipse([p[0] - r - ww / 2, p[1] - r - ww / 2, p[0] + r + ww / 2, p[1] + r + ww / 2], outline=(*c, 255), width=int(ww))

    def arrow(self, a, b, col, w=14, k=1.0, head=44):
        if not a or not b or k <= 0:
            return
        x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        q = math.atan2(b[1] - a[1], b[0] - a[0])
        u, v = math.cos(q), math.sin(q)
        tri = lambda m: [(x + u * m * .6, y + v * m * .6), (x - u * m * .6 - v * m * .62, y - v * m * .6 + u * m * .62), (x - u * m * .6 + v * m * .62, y - v * m * .6 - u * m * .62)]
        self.d.line([a, (x - u * 10, y - v * 10)], fill=(*INK, 255), width=w + 12)
        self.d.polygon(tri(head + 16), fill=(*INK, 255))
        self.d.line([a, (x - u * 10, y - v * 10)], fill=(*col, 255), width=w)
        self.d.polygon(tri(head), fill=(*col, 255))

    def count(self, zero, secs, cy=330, r=118):
        left = zero - self.t
        cx = self.W / 2
        if left > secs + .02 or left < 0:
            return False
        self.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*INK, 228))
        col = GREEN if left > secs * .6 else YEL if left > 1 else RED
        self.d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * max(0, left / secs), fill=(*col, 255), width=18)
        beat = math.exp(-((secs - left) % 1) * 9)
        text(self.d, (cx, cy - 4), str(min(secs, max(1, math.ceil(left)))), font(int(128 * (1 + .28 * beat))), WHITE, sw=0)
        return True

    def sparks(self, x0, y0, t0, n=26):
        dt = self.t - t0
        if dt < 0:
            return
        for q in range(n):
            a, v = q * 2.399, 430 + 300 * ((q * 37) % 10) / 10
            e = 1 - math.exp(-dt * 3)
            x, y = x0 + math.cos(a) * v * e, y0 + math.sin(a) * v * .8 * e + 480 * dt * dt
            r = (8 + 9 * ((q * 7) % 5) / 4) * max(0, 1 - dt / 1.2)
            if r > 1:
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 120, 235))


SHADE = {}


def compose(fr, t, st, size):
    W, H = size
    m = reel_core.CUR[0]
    i = S.shot_of(t, J)
    dt = t - i["start"]
    im = post(fr).resize((W, H), Image.LANCZOS)
    big = (i["act"], S.nth(i["k"])) in getattr(m, "BIG", ())
    punch = (.09 if big else .045) * math.exp(-dt * (8 if big else 11)) if t > .1 else 0
    if punch > .002:
        z = 1 + punch
        w, h = W / z, H / z
        im = im.resize((W, H), Image.BICUBIC, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))
    if size not in SHADE:
        sh = Image.new("L", (1, H), 0)
        for y in range(H):
            sh.putpixel((0, y), int(135 * max(0, 1 - y / 600) ** 1.1 if y < 600 else 150 * max(0, (y - 1180) / 740) if y > 1180 else 0))
        SHADE[size] = sh.resize((W, H))
    im = Image.composite(Image.new("RGB", (W, H), (4, 6, 12)), im, SHADE[size])
    d = ImageDraw.Draw(im, "RGBA")
    g = G(d, t, i, W, H)
    g.im = im
    m.graphics(g)
    if g.cap:
        captions(d, t, W, g.cap)
    d.rectangle([0, 0, W * t / J["total"], 8], fill=(*YEL, 255))
    d.text((60, 190), m.LABEL, font=font(30, "Poppins-Medium"), fill=(240, 242, 248, 235), anchor="lm", stroke_width=4, stroke_fill=(*INK, 200))
    d.text((W - 60, 190), "AgentWave", font=font(30), fill=(240, 242, 248, 210), anchor="rm", stroke_width=4, stroke_fill=(*INK, 200))
    return im
