"""Friday's reel: how a phone names a song. Sound is a board of pins; the loudest points stay up like stars.
The hidden tune is the first line of "Ah! vous dirai-je, maman" (Twinkle Twinkle, 1761, public domain)."""
import math

import numpy as np

import gift_shots as S

SCENES, LABEL = "song_scenes", "Example 3D demo"
BIG = {("match", 2), ("name", 0)}
LEVELS = (.34, .74)
NC, NR, P = 32, 40, .0066                                  # columns (time), rows (pitch), pin pitch in metres
CY = -.02                                                  # middle of the board
NOTE = .375                                                # seconds per note
TUNE = [0, 0, 7, 7, 9, 9, 7]                               # semitones over C
RATE = 32 / 3.0                                            # columns a second
C0 = ((.07, -.37, .150), (.0, -.045, .012))
SHOTS = [
    ("hook", 0, (4, .5), "desk", C0[0], (-.02, -.345, .135), C0[1], (.0, -.045, .014), 36, (0, -.12, .03), (0, -.10, .03), 4.0, (), "drift"),
    ("hook", (4, .5), .47, "desk", (-.20, -.30, .075), (-.13, -.33, .09), (-.01, -.02, .02), (.0, -.02, .02), 36, (-.05, -.12, .03), (-.03, -.12, .03), 3.2, (), "snap"),
    ("hook", .47, 1, "desk", (.02, -.38, .30), (.0, -.31, .36), (.0, .0, .01), (.0, -.012, .01), 36, (0, -.02, .02), (0, -.02, .02), 5.0, (), "glide"),
    ("phone", 0, (8, .85), "desk", (.10, -.16, .20), (.03, -.12, .185), (.0, .205, .066), (.0, .205, .068), 36, (0, .19, .07), (0, .19, .07), 3.2, (), "snap"),
    ("phone", (8, .85), 1, "desk", (-.06, -.46, .20), (.0, -.40, .22), (.0, .02, .03), (.0, .02, .03), 36, (0, -.05, .02), (0, -.05, .02), 4.5, (), "snap"),
    ("map", 0, 1, "desk", (.0, -.33, .36), (.0, -.14, .50), (.0, -.015, .0), (.0, -.018, .0), 36, (0, -.02, .02), (0, -.02, .02), 5.6, (), "glide"),
    ("stars", 0, (7, .36), "desk", (-.16, -.33, .22), (-.06, -.33, .25), (.0, -.02, .01), (.0, -.02, .01), 36, (0, -.04, .03), (0, -.04, .03), 4.0, (), "snap"),
    ("stars", (7, .36), (11, .6), "desk", (.16, -.27, .10), (-.05, -.29, .11), (.0, .0, .022), (.0, .0, .022), 36, (0, -.06, .03), (0, -.06, .03), 3.0, (), "glide"),
    ("stars", (11, .6), 1, "desk", (.04, -.35, .28), (-.02, -.33, .27), (.0, -.018, .01), (.0, -.018, .01), 36, (0, -.03, .03), (0, -.03, .03), 4.5, (), "snap"),
    ("match", 0, (5, .4), "desk", (.0, -.18, .48), (.0, -.15, .47), (.0, -.018, .0), (.0, -.018, .0), 36, (0, -.02, .04), (0, -.02, .04), 5.6, ("plates",), "drift"),
    ("match", (5, .4), (11, .9), "desk", (-.15, -.31, .29), (-.02, -.28, .36), (.0, -.015, .01), (.0, -.015, .01), 36, (0, -.02, .04), (0, -.02, .04), 5.0, ("plates",), "glide"),
    ("match", (11, .9), 1, "desk", (.0, -.15, .46), (.0, -.12, .48), (.0, -.016, .0), (.0, -.016, .0), 36, (0, -.02, .04), (0, -.02, .04), 5.6, ("plates",), "snap"),
    ("name", 0, (4, .42), "desk", (.05, -.34, .20), (.03, -.32, .19), (.0, .03, .03), (.0, .03, .03), 36, (0, -.02, .03), (0, -.02, .03), 4.0, (), "snap"),
    ("name", (4, .42), 1, "desk", (-.14, -.33, .17), (.10, -.33, .18), (-.01, .01, .025), (.01, .01, .025), 36, (-.02, -.05, .03), (.02, -.05, .03), 3.6, (), "glide"),
    ("loop", 0, (6, .62), "desk", (.10, -.15, .19), (.05, -.13, .18), (.0, .205, .068), (.0, .205, .068), 36, (0, .19, .07), (0, .19, .07), 3.2, (), "snap"),
    ("loop", (6, .62), 1, "desk", (-.10, -.44, .32), C0[0], (.0, .0, .02), C0[1], 36, (0, -.05, .03), (0, -.12, .03), 4.0, (), "land"),
]
ease = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, x)))
RNG = np.random.RandomState(5)
NOISE = RNG.rand(640, NR)                                  # one strip of street noise, by absolute column
NOISE = (NOISE ** 2.2) * (1 - .35 * np.linspace(0, 1, NR))
EXTRA = [(3.1, 30), (9.4, 27), (13.2, 33), (19.0, 24), (24.2, 35), (28.6, 29), (16.6, 4), (30.3, 3)]
ROW = lambda semi: 8 + semi * .95
PEAKS = [(2 + 4 * k, ROW(s), 1.0) for k, s in enumerate(TUNE)] + [(2 + 4 * k, ROW(s) + 11.4, .78) for k, s in enumerate(TUNE)] + [(c, r, .6) for c, r in EXTRA]
PK = [(int(round(c)), int(round(r)), h) for c, r, h in PEAKS]


def tune0(j):
    """The tune is played when the voice has finished: with the third shot of the hook."""
    if "_t0" not in j:
        j["_t0"] = next(s for m, s, _ in S.segments(j) if S.SHOTS[m][0] == "hook" and S.nth(m) == 2)
    return j["_t0"]


def info(t, j):
    return S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)


def span(a, j):
    return S.span(j, a)


def state(t, j):
    """Scroll, noise level, star level (0 pins, 1 stars only), darkness."""
    i = info(t, j)
    a = i["act"]
    if a == "hook":
        return dict(scroll=(t - tune0(j)) * RATE - NC, noise=1, star=0, dark=0)
    if a == "phone":
        return dict(scroll=0, noise=1, star=0, dark=0)
    if a == "map":
        return dict(scroll=0, noise=1, star=0, dark=0, still=1)
    if a == "stars":
        b = S.cue(j, a, 1, .1)
        k = ease((t - b) / .7)
        n = S.cue(j, a, 11, .6) - .05
        q = ease((t - n) / .15) if t > n else 0
        return dict(scroll=0, noise=1 - k + .62 * q, star=k, dark=.93 * k - .25 * q, still=0 if q else 1)
    if a == "match":
        return dict(scroll=0, noise=0, star=1, dark=.93, still=1)
    if a == "name":
        return dict(scroll=0, noise=0, star=1, dark=.93 - .5 * ease((t - i["start"]) / .5), still=1) if S.nth(i["k"]) == 0 else dict(scroll=0, noise=0, star=1, dark=.43, still=1)
    k = ease((t - S.cue(j, "loop", 6, .62)) / .5)
    return dict(scroll=-NC * 1.0 - 30 if k > 0 else 0, noise=k, star=1 - k, dark=.43 * (1 - k), still=0)


def ring_time(k, j):
    """When note k sounds again after the name."""
    return S.cue(j, "name", 5, .4) + .42 + k * NOTE


def field(t, j):
    """Pin heights 0..1 and glow 0..1, arrays of NC x NR."""
    s = state(t, j)
    c = np.arange(NC) + s["scroll"]
    h = np.zeros((NC, NR))
    if s["noise"] > 0:
        base = np.floor(c).astype(int)
        f = (c - base)[:, None]
        f = f * f * (3 - 2 * f)
        n = NOISE[(base + 200) % 640] * (1 - f) + NOISE[(base + 201) % 640] * f
        if not s.get("still"):                             # the pins also shiver with the sound
            fr = t * 9
            a = int(fr)
            g = fr - a
            R = lambda q: np.random.RandomState(q % 997).rand(NC, NR)
            n = n * (.55 + .9 * (R(a) * (1 - g) + R(a + 1) * g))
        h += n * (.44 if s.get("still") else .50) * s["noise"]
    glow = np.zeros((NC, NR))
    cc, rr = c[:, None], np.arange(NR)[None, :]
    tune = np.zeros((NC, NR))
    for n, (pc, pr, ph) in enumerate(PEAKS):
        tune = np.maximum(tune, ph * np.exp(-((cc - pc) / .85) ** 2 - ((rr - pr) / .8) ** 2))
    k = s["star"]
    h = np.maximum(h, tune * .95 * (1 - k))
    if k > 0:
        for n, (pc, pr, ph) in enumerate(PK):
            e = 1.0
            if n < 14 and info(t, j)["act"] == "name":     # the notes ring in order
                x = t - ring_time(n % 7, j)
                e = 1 + (.55 * math.exp(-x * 5) if x > 0 else 0)
                glow[pc, pr] = k * (.55 if n < 14 else .3) + (1.6 * math.exp(-x * 4) if x > 0 else 0)
            else:
                glow[pc, pr] = k * (.55 + .45 * ph)
            h[pc, pr] = max(h[pc, pr], (.34 + .5 * ph) * e * k + h[pc, pr] * (1 - k))
    return np.clip(h, 0, 1.25), glow


def pin(c, r, h=0):
    return (c - (NC - 1) / 2) * P, CY + (r - (NR - 1) / 2) * P, .012 + h * .042


def plates(t, j):
    """Three song cards slide over the stars: two miss, the third fits. Returns x, z of each."""
    b = S.cue(j, "match", 5, .4)
    e = S.cue(j, "match", 11, .9) - .05
    st = span("match", j)[0]
    d = (e - b - .15) / 2
    w = [(st + .15, b), (b + .0, b + d), (b + d, 1e9)]
    out = []
    for k, (a, z) in enumerate(w):
        u = ease((t - a) / .40)
        if k == 2:
            u = ease((t - a) / max(.3, e - a))
        v = ease((t - z) / .32)
        out.append(((1 - u) * .42 - v * .42, .0535 + .012 * (1 - u) + .012 * v))
    return out, w, e


def purple(g):
    """The listening screen glows violet, a colour of our own."""
    from PIL import Image
    a = np.asarray(g.im).astype(np.int16)
    top = a[:g.H * 7 // 10]
    d = np.clip(top[..., 2] - np.maximum(top[..., 0], top[..., 1]), 0, 255)
    m = d * np.clip((top[..., 2] - 50) / 50, 0, 1)
    top[..., 0] += (m * .85).astype(np.int16)
    top[..., 1] -= (m * .25).astype(np.int16)
    g.im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))


SYL = ("TWIN", "KLE", "TWIN", "KLE", "LIT", "TLE", "STAR")


def sung(g, k0, n, y, size):
    """Syllables of the song, each lights up with its note."""
    from overlay_gift import font, text
    f = font(size)
    ws = [g.d.textlength(s, font=f) for s in SYL[k0:k0 + n]]
    gaps = [size * (.30 if (k0 + q) in (1, 5) else .05) for q in range(n - 1)] + [0]
    x = g.W / 2 - (sum(ws) + sum(gaps)) / 2
    for q, w in enumerate(ws):
        a = min(ring_time(k0 + q, g.job), g.e - .2) - .03
        on = g.t >= a
        z = int(size * (1 + .22 * math.exp(-(g.t - a) * 9))) if on else size
        text(g.d, (x + w / 2, y), SYL[k0 + q], font(z), g.YEL if on else (196, 200, 212), sw=14)
        x += w + gaps[q]


def wrong(g, a, label):
    """A red cross: this card does not fit."""
    x = g.t - a
    if 0 <= x < .75:
        r = 150 * (1 + .5 * math.exp(-x * 14))
        X, Y = g.W / 2, 1010
        for c, w in ((g.INK, 58), (g.RED, 34)):
            for s in (1, -1):
                g.d.line([(X - r, Y - r * s), (X + r, Y + r * s)], fill=(*c, 255), width=w)
        g.label((X, Y + 260), label, 84, g.RED, 14)


def flares(g):
    """Small star flares on the glowing pins, each twinkling in its own time."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    h, glow = field(g.mt, g.job)
    lay = Image.new("RGB", (g.W // 2, g.H // 2))
    d = ImageDraw.Draw(lay)
    for n, (c, r, _) in enumerate(PK):
        v = float(glow[c, r])
        p = g.pt(pin(c, r, float(h[c, r]))) if v > .05 else None
        if p:
            a = (20 + 26 * abs(math.sin(g.t * 3.1 + n * 1.9))) * min(2.2, v) * 1.1
            for dx, dy, k in ((1, 0, 1), (0, 1, 1.25), (.7, .7, .45), (.7, -.7, .45)):
                d.line([(p[0] / 2 - dx * a * k, p[1] / 2 - dy * a * k), (p[0] / 2 + dx * a * k, p[1] / 2 + dy * a * k)], fill=(255, 214, 140), width=3)
            d.ellipse([p[0] / 2 - 6, p[1] / 2 - 6, p[0] / 2 + 6, p[1] / 2 + 6], fill=(255, 240, 210))
    soft = ImageChops.add(lay.filter(ImageFilter.GaussianBlur(2)), lay.filter(ImageFilter.GaussianBlur(14)).point(lambda q: min(255, int(q * 2.2))))
    g.im.paste(ImageChops.screen(g.im, soft.resize((g.W, g.H), Image.BICUBIC)))


def graphics(g):
    t, j = g.t, g.job
    purple(g)
    if state(g.mt, j)["star"] > 0:
        flares(g)
    if g.act == "hook":
        if g.n < 2:
            g.two("IS SHOR MEIN", "1 GAANA HAI!", -1, -1, g.WHITE, g.YEL, 130, 146)
        else:
            zero = g.e
            if not g.count(zero, 3, 300, 104):
                g.word("SUNO...", 330, g.s, 190, g.YEL, 17)
            g.word("KAUNSA GAANA?", 1570, g.s + .15, 128, g.WHITE, 14)
            for k in range(7):                                                   # a note flies up with every sound
                x = t - tune0(j) - k * NOTE
                if 0 < x < .9:
                    p = g.pt(pin(NC - 2, ROW(TUNE[k]), .9))
                    if p:
                        q = ease(x / .9)
                        X, Y, r = p[0] + 24 * math.sin(k * 2 + x * 5), p[1] - 190 * q, int(30 * (1 - q * .4))
                        a = int(255 * (1 - q ** 3))
                        for c, w in ((g.INK, 7), (g.YEL, 0)):
                            g.d.ellipse([X - r - w, Y - r * .75 - w, X + r + w, Y + r * .75 + w], fill=(*c, a))
                            g.d.line([(X + r - 4, Y), (X + r - 4, Y - 84)], fill=(*c, a), width=10 + 2 * w)
    elif g.act == "phone":
        if g.n == 0:
            g.two("10 SECOND", "MEIN NAAM!", g.at(1, .15) - .05, g.at(4, .5), g.YEL, g.WHITE, 170, 140)
        else:
            g.word("KAISE?", 400, g.s, 230, g.YEL, 18)
    elif g.act == "map":
        g.two("AWAAZ KI", "TASVEER", g.s, g.at(4, .6), g.WHITE, g.YEL, 140, 180, 300, 450)
        k = g.k(g.s + .7, .35)
        if k > 0:
            a, b, c = (g.pt((x, y, .02)) for x, y in ((-.122, -.176), (.122, -.176), (-.122, .092)))
            g.arrow(a, b, g.CYAN, 12, k, 40)
            g.arrow(a, c, g.CYAN, 12, k, 40)
            if k > .9 and a and b:
                g.label(((a[0] + b[0]) / 2, a[1] + 48), "TIME", 50, g.CYAN)
                g.label((c[0] + 200, c[1] + 34), "OONCHA SUR", 50, g.CYAN)
    elif g.act == "stars":
        if g.n == 0:
            g.two("SIRF SABSE", "LOUD POINTS", g.s, g.at(3, .2), g.WHITE, g.YEL, 130, 142)
        elif g.n == 1:
            g.two("JAISE", "RAAT KE TAARE", g.s, g.at(8, .45), g.WHITE, g.YEL, 130, 132)
        else:
            f = math.exp(-(t - g.at(11, .6)) * 2.2) if t > g.at(11, .6) - .05 else 0
            g.d.rectangle([0, 0, g.W, g.H], fill=(255, 40, 30, int(70 * min(1, f) + 16 + 12 * math.sin(t * 31))))
            g.two("SHOR AAYE", "TAARE TIKE RAHE", g.s, g.at(16, .85), g.RED, g.GREEN, 150, 118)
    elif g.act == "match":
        p, w, e = plates(t, j)
        if g.n == 0:
            g.two("HAR GAANE KE", "TAARE ALAG", g.s, g.at(3, .3), g.WHITE, g.YEL, 116, 136, 295, 425)
            wrong(g, w[0][0] + .45, "GAANA 1: NAHI")
        elif g.n == 1:
            q = min(1, max(0, (t - g.s) / max(.1, e - g.s)))
            n = int(10 ** (3 + q ** .8 * 3))
            s = f"{n:,}" if n < 10 ** 5 else f"{n // 100000},{n // 1000 % 100:02d},{n % 1000:03d}"
            g.two("LAAKHON GAANE", s, g.s, g.s, g.WHITE, g.RED, 112, 140, 295, 425)
            wrong(g, w[1][0] + .45, "GAANA 2: NAHI")
        else:
            a = g.at(11, .9) - .05
            g.word("MATCH!", 365, a, 230, g.GREEN, 19)
            for c, r, h in PK:
                u = g.pt(pin(c, r, .34 + .5 * h))
                if u:
                    g.ring(u, 19, g.GREEN, 6, g.k(a, .2))
            g.sparks(g.W / 2, 950, a, 34)
    elif g.act == "name":
        if g.n == 0:
            g.two("TWINKLE", "TWINKLE", g.at(2, .2) - .05, g.at(3, .3) - .05, g.YEL, g.YEL, 170, 170, 300, 460)
        else:
            sung(g, 0, 4, 285, 106)
            sung(g, 4, 3, 408, 106)
            hh = field(t, j)[0]
            for k in range(7):                             # the star of this note answers
                x = t - ring_time(k, j)
                if 0 <= x < .7:
                    c, r, _ = PK[k]
                    q = g.pt(pin(c, r, float(hh[c, r])))
                    if q:
                        g.ring(q, 34 + 90 * ease(x / .5), g.YEL, 9 * (1 - x / .7) + 2)
                        g.label((q[0], q[1] - 96), SYL[k], 66, g.WHITE, 12)
    elif g.act == "loop":
        if g.n == 0:
            b = g.at(3, .5) - .05
            if t < b:
                g.two("GAANA SAMJHA?", "NAHI!", g.s, g.at(2, .25) - .05, g.WHITE, g.RED, 118, 190, 300, 455)
            else:
                g.two("BAS TAARE", "MILAYE!", b, g.at(5, .8) - .05, g.WHITE, g.YEL, 150, 160, 300, 455)
        elif t < g.e - .5:
            g.two("PHIR SE", "SUNO!", g.s, g.s + .12, g.WHITE, g.YEL, 160, 190)
        else:
            g.two("IS SHOR MEIN", "1 GAANA HAI!", g.e - .5, g.e - .42, g.WHITE, g.YEL, 130, 146)
    g.cap = None if g.act in ("name", "loop") or (g.act, g.n) in (("hook", 2), ("match", 2)) else 1660 if g.act == "map" else 1560 if g.act == "match" else 1480


def sound(j, x):
    put, fx, mus, at, shot, act = x.put, x.fx, x.mus, x.at, x.shot, x.act
    SR = 44100
    # the street: hum, chatter-like bands, horns and cups, all made here
    h0, h1 = act["hook"]
    d = h1 + .4
    q = np.arange(int(d * SR)) / SR
    r = np.random.RandomState(3)
    street = .8 * x.noise(d, 60, 420) + .55 * x.noise(d, 500, 2600) * (.55 + .45 * np.sin(q * 11 + 2 * np.sin(q * 3.1))) * (.6 + .4 * np.sin(q * 5.3 + 1)) + .22 * x.noise(d, 3000, 9000)
    street *= np.minimum(1, q / .05) * np.minimum(1, (d - q) / .4)
    put(fx, 0, street, .44)
    for t0, f, dd in ((.5, 392, .28), (1.9, 466, .2), (4.1, 415, .35), (5.1, 392, .16)):
        y = np.sin(2 * np.pi * f * np.arange(int(dd * SR)) / SR) + .7 * np.sin(2 * np.pi * f * 1.26 * np.arange(int(dd * SR)) / SR)
        put(fx, t0, np.tanh(2 * y) * np.hanning(len(y)) ** .3, .075)
    for k in range(9):
        put(fx, .3 + k * .62 + r.uniform(-.2, .2), x.bell(2600 + 500 * r.rand(), .18), .05)
    note = lambda s, dd=.5: x.bell(523.25 * 2 ** (s / 12), dd * 2)
    T0 = tune0(j)
    for k, s in enumerate(TUNE):                                                # hidden, but there
        put(fx, T0 + k * NOTE, note(s), .14)
        if k * NOTE + .1 < T0 - .2:
            put(fx, .1 + k * NOTE, note(s), .07)
    for k in range(3):
        put(fx, h1 - 3 + k, x.tick(1900), .16)
    put(fx, 0, x.boom(), .6)
    lv = {"phone": (1, 1, 1, .9), "map": (1, 1, 1, .9), "stars": (0, .8, 1, .6), "match": (1, 1, .6, 1), "loop": (.7, .7, .4, .5)}
    _, w, e = plates(0, j)
    x.groove(lambda t, a: lv.get(a, (0, 0, 0, 0)), mute=[(e - .3, act["name"][1] + .01), (shot("loop", 1), j["total"])])
    x.cuts()
    put(fx, shot("phone", 0), x.boom(.6), .45)
    for k in range(4):
        put(fx, shot("phone", 0) + .2 + k * .3, x.blip(988), .08)
    b = at("stars", 1, .1)
    put(fx, b - .1, x.whoosh(.9, False, 200, 4200), .30)
    for k in range(12):
        put(fx, b + .15 + k * .06, x.bell(1046.5 * 2 ** (r.choice([0, 2, 4, 7, 9, 12]) / 12), .9), .035)
    s, z = act["stars"]
    put(mus, s + .4, x.pad((174.61, 261.63, 349.23), act["match"][1] - s - .6), .16)
    n = at("stars", 11, .6) - .05
    dd = z - n
    put(fx, n, (.8 * x.noise(dd, 60, 420) + .7 * x.noise(dd, 400, 3000)) * np.hanning(int(dd * SR)) ** .25, .6)
    for t0, f in ((.05, 392), (.9, 466), (1.5, 415)):
        y = np.sin(2 * np.pi * f * np.arange(int(.3 * SR)) / SR) + .7 * np.sin(2 * np.pi * f * 1.26 * np.arange(int(.3 * SR)) / SR)
        put(fx, n + t0, np.tanh(2 * y) * np.hanning(len(y)) ** .3, .09)
    put(fx, at("stars", 16, .85), x.bell(1046.5, .9), .08)
    for k, (a, _) in enumerate(w[:2]):
        put(fx, a, x.whoosh(.4), .16)
        put(fx, a + .42, x.bass(87.3, .2) + x.bass(92.5, .2), .18)
    put(fx, w[2][0], x.whoosh(.5), .16)
    x.payoff(e)
    s, z = act["name"]
    put(mus, s, x.pad((261.63, 329.63, 392), z - s + .3), .16)
    for k, v in enumerate(TUNE):                                                # the tune, clean this time
        tt = ring_time(k, j)
        put(fx, tt, note(v, .9), .26 if k < 6 else .11)
        put(fx, tt, x.bell(523.25 * 2 ** ((v - 12) / 12), 1.6), .13 if k < 6 else .05)
    put(fx, at("loop", 2, .25) - .05, x.bass(82.4, .4) + x.bass(87.3, .4), .17)
    a = shot("loop", 1)
    dd = j["total"] - a
    q = np.arange(int(dd * SR)) / SR
    put(fx, a, (.8 * x.noise(dd, 60, 420) + .55 * x.noise(dd, 500, 2600))[:len(q)] * np.minimum(1, q / dd), .30)
    put(fx, j["total"] - 1.0, x.riser(1.0, 220, 880), .16)
