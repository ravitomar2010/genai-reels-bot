"""Finish and graphics of the gift card reel: camera look, cut punches, big word-by-word captions,
motion-tracked pair lines, countdown, payoff. Few, large words. Pillow only."""
import math

from PIL import Image, ImageDraw, ImageFont

import gift_shots as S
from overlay_food import COOK, RED, RIDE, ROAD, WHITE, YEL, back, ease, post  # noqa: F401

INK = (10, 12, 22)
GREEN = (120, 226, 170)
G = "/usr/share/fonts/truetype/google-fonts/"
J, CAP, FN = {}, [], {}
GOODS = {120: (-.255, .30), 280: (0, .30), 350: (.255, .30), 180: (-.255, 0), 220: (0, 0), 410: (.255, 0)}
PRICES = list(GOODS)
PAIRS = [(a, b) for i, a in enumerate(PRICES) for b in PRICES[i + 1:]]


def font(s, name="Poppins-Bold"):
    if (s, name) not in FN:
        FN[(s, name)] = ImageFont.truetype(G + name + ".ttf", s)
    return FN[(s, name)]


def begin(spec, tl, total, words=None):
    J.clear()
    J.update(acts=spec["scene"]["acts"], tl=[list(a) for a in tl], total=total)
    CAP[:] = []
    for i, line in enumerate(spec["lines"]):
        toks, n = line["words"], sum(k for _, k in line["words"])
        a, b = tl[i][0], tl[i][1]
        w = (words or [[]] * 99)[i]
        if len(w) == n:                       # exact word times from the voice
            out, k = [], 0
            for s, c in toks:
                out.append((w[k][0], w[k + c - 1][0] + w[k + c - 1][1], s))
                k += c
        else:                                 # fall back: share the line by length
            end = w[-1][0] + w[-1][1] if w else a + (b - a) * (.45 if line.get("len") else .95)
            ws = [len(s) + c * 2 + (5 if s[-1] in ".?!" else 0) for s, c in toks]
            out, t = [], a + .05
            for (s, c), q in zip(toks, ws):
                d = (end - a) * q / sum(ws)
                out.append((t, t + d, s))
                t += d
        # groups of up to three short words, never across a sentence end
        g = []
        for wd in out:
            if g and (len(g) == 3 or sum(len(z[2]) + 1 for z in g) + len(wd[2]) > 15 or g[-1][2][-1] in ".?!"):
                CAP.append(g)
                g = []
            g.append(wd)
        CAP.append(g)


def text(d, xy, s, f, fill, anchor="mm", sw=10):
    w = d.textlength(s, font=f)
    if anchor == "mm" and w > 980:                   # never touches the edges
        f = font(int(f.size * 980 / w))
    d.text(xy, s, font=f, fill=(*fill, 255), anchor=anchor, stroke_width=sw, stroke_fill=(*INK, 255))


def slam(t, at, size, big=1.45):
    """Size of a word that lands hard at time `at`."""
    x = t - at
    if x < 0:
        return 0
    return max(8, int(size * (1 + (big - 1) * math.exp(-x * 20) * math.cos(x * 30))))


def captions(d, t, W, y=1395):
    for i, g in enumerate(CAP):
        nxt = CAP[i + 1][0][0] if i + 1 < len(CAP) else 1e9
        if g[0][0] - .04 <= t < min(nxt - .04, g[-1][1] + .45):
            k = min(1.0, .86 + (t - g[0][0] + .04) * 1.6)
            f = font(int(96 * k))
            sp = d.textlength(" ", font=f) * 1.05
            ws = [d.textlength(s, font=f) for _, _, s in g]
            if sum(ws) + sp * (len(g) - 1) > W - 120:
                f = font(int(96 * k * (W - 120) / (sum(ws) + sp * (len(g) - 1))))
                sp, ws = d.textlength(" ", font=f) * 1.05, [d.textlength(s, font=f) for _, _, s in g]
            x = W / 2 - (sum(ws) + sp * (len(g) - 1)) / 2
            for (a, b, s), w in zip(g, ws):
                on = a - .04 <= t
                last = max((z for z in g if z[0] - .04 <= t), key=lambda z: z[0], default=None)
                text(d, (x + w / 2, y), s, f, YEL if last and last[0] == a else WHITE if on else (176, 182, 196), sw=12)
                x += w + sp
            return


def eq(d, W, y, toks, t, size=128, gap=26):
    """(text, colour, time it lands)"""
    f = font(size)
    ws = [d.textlength(s, font=f) for s, _, _ in toks]
    k = min(1, (W - 110) / (sum(ws) + gap * (len(toks) - 1)))
    size, gap = int(size * k), gap * k
    ws = [w * k for w in ws]
    x = W / 2 - (sum(ws) + gap * (len(toks) - 1)) / 2
    for (s, c, at), w in zip(toks, ws):
        z = slam(t, at, size)
        if z:
            text(d, (x + w / 2, y), s, font(z), c, sw=12)
        x += w + gap


def tagpos(price, cam, W, H):
    x, z = GOODS[price]
    return S.project((x, -.123, z - .030), cam[0], cam[1], cam[3], W, H)


def compose(fr, t, st, size):
    W, H = size
    i = S.shot_of(t, J)
    dt = t - i["start"]
    im = post(fr).resize((W, H), Image.LANCZOS)
    act, p = i["act"], i["p"]
    s, e = J["tl"][i["line"]][0] if i["line"] else 0.0, None
    at = lambda q: s + ((J["tl"][i["line"] + 1][0] if i["line"] + 1 < len(J["tl"]) else J["total"]) - s) * q
    sub = [b for k, b, _ in S.segments(J) if S.SHOTS[k][0] == act]
    punch = .045 * math.exp(-dt * 11) if t > .1 else 0                         # every cut lands with a tiny push
    hit = None
    if act == "found" and i["k"] == S.segments(J)[14][0]:
        punch, hit = .10 * math.exp(-dt * 8), dt
    if punch > .002:
        z = 1 + punch
        w, h = W / z, H / z
        im = im.resize((W, H), Image.BICUBIC, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))
    # darken the very top and bottom a little so words read
    sh = Image.new("L", (1, H), 0)
    for y in range(H):
        a = 120 * max(0, 1 - y / 560) ** 1.1 if y < 560 else 150 * max(0, (y - 1180) / 740) ** 1.0 if y > 1180 else 0
        sh.putpixel((0, y), int(a))
    im = Image.composite(Image.new("RGB", (W, H), (4, 6, 12)), im, sh.resize((W, H)))
    d = ImageDraw.Draw(im, "RGBA")
    cam = S.pose(t, J, i)
    if act == "hook":
        if i["k"] == 0:
            z1, z2 = (slam(t + .2, 0, 212, 1.25), slam(t + .12, 0, 150, 1.25))
            text(d, (W / 2, 330), "5 SECOND", font(z1), YEL, sw=16)
            text(d, (W / 2, 500), "CHALLENGE", font(z2), WHITE, sw=14)
        else:
            eq(d, W, 330, (("?", COOK, i["start"]), ("+", WHITE, i["start"] + .12), ("?", RIDE, i["start"] + .25), ("=", WHITE, i["start"] + .37), ("₹500", YEL, i["start"] + .5)), t, 170)
    elif act == "timer":
        t0 = s + 1.0
        left = 5 - (t - t0)
        cx, cy, r = W / 2, 350, 138
        n = max(0, min(5, math.ceil(left)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*INK, 225))
        c = ROAD if left > 3 else YEL if left > 1.5 else RED
        fr_ = max(0, min(1, left / 5))
        d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * fr_, fill=(*c, 255), width=20)
        beat = math.exp(-((5 - left) % 1) * 9) if left < 5 else 0
        if left <= 0:
            text(d, (cx, cy - 4), "0", font(slam(t, t0 + 5, 150)), RED, sw=0)
        else:
            text(d, (cx, cy - 4), str(n), font(int(150 * (1 + .28 * beat))), WHITE, sw=0)
    elif act == "brute":
        ps = {q: tagpos(q, cam, W, H) for q in PRICES}
        a, b = at(.20), sub[1] - .05
        if i["k"] == 5:
            n = int(15 * ease(max(0, min(1, (t - a) / (b - a)))) + .001)
            for m, (u, v) in enumerate(PAIRS[:n]):
                if ps[u] and ps[v]:
                    (x0, y0), (x1, y1) = ps[u], ps[v]
                    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 60 - 14 * (m % 5)
                    pts = [((1 - q) ** 2 * x0 + 2 * q * (1 - q) * mx + q * q * x1, (1 - q) ** 2 * y0 + 2 * q * (1 - q) * my + q * q * y1) for q in (w / 18 for w in range(19))]
                    new = m == n - 1
                    d.line(pts, fill=(*(YEL if new else (255, 120, 90)), 255 if new else 150), width=10 if new else 5, joint="curve")
            if n:
                text(d, (W / 2, 300), f"{n}", font(210), YEL if n < 15 else RED, sw=16)
                text(d, (W / 2, 450), "JODIYAN", font(84), WHITE, sw=12)
        else:
            k = max(0, min(1, (t - sub[1]) / max(.6, at(.93) - sub[1])))
            v = int(499500 * k ** 2.2)
            a3 = f"{v:,}" if v < 100000 else f"{v // 100000},{v // 1000 % 100:02d},{v % 1000:03d}"
            text(d, (W / 2, 300), a3, font(int(178 + 14 * k)), RED, sw=16)
            text(d, (W / 2, 445), "1000 CHEEZEIN", font(72), WHITE, sw=12)
    elif act == "idea":
        eq(d, W, 320, (("500", YEL, at(.22)), ("-", WHITE, at(.34)), ("daam", COOK, at(.42)), ("= ?", ROAD, at(.58))), t, 150)
    elif act == "walk":
        eq(d, W, 320, (("500", YEL, s), ("-", WHITE, s), ("120", COOK, s + .1), ("=", WHITE, at(.18)), ("380", ROAD, at(.22))), t, 150)
        if i["k"] == S.segments(J)[11][0] and p < .72:
            text(d, (W / 2, 470), "NAHI MILA", font(slam(t, at(.46), 88) or 8), RED, sw=12) if t > at(.46) else None
    elif act == "found" and hit is None:
        eq(d, W, 320, (("500", YEL, s), ("-", WHITE, s), ("220", COOK, s + .1), ("=", WHITE, at(.15)), ("280", ROAD, at(.19))), t, 150)
        if t > at(.55):
            text(d, (W / 2, 470), "MIL GAYA!", font(slam(t, at(.55), 96)), GREEN, sw=12)
    elif hit is not None:
        if hit < .30:                                                            # one clean flash on the payoff
            im = Image.blend(im, Image.new("RGB", (W, H), (255, 240, 205)), .75 * (1 - hit / .30) ** 2)
            d = ImageDraw.Draw(im, "RGBA")
        for q in range(26):                                                      # gold sparks thrown outwards
            a, v = q * 2.399, 500 + 330 * ((q * 37) % 10) / 10
            x, y = W / 2 + math.cos(a) * v * (1 - math.exp(-hit * 3)), 860 + math.sin(a) * v * .8 * (1 - math.exp(-hit * 3)) + 520 * hit * hit
            r = (8 + 9 * ((q * 7) % 5) / 4) * max(0, 1 - hit / 1.3)
            if r > 1:
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 120, 235))
        eq(d, W, 300, (("280", COOK, i["start"]), ("+", WHITE, i["start"]), ("220", RIDE, i["start"]), ("=", WHITE, i["start"] + .1), ("500", YEL, i["start"] + .2)), t, 158)
        z = slam(t, i["start"] + .45, 104)
        if z:
            text(d, (W / 2, 455), "POORA KHATAM!", font(z), GREEN, sw=13)
    elif act == "code":
        z = slam(t, at(.14), 168)
        if z and i["k"] == S.segments(J)[15][0]:
            text(d, (W / 2, 320), "HASH MAP", font(z), YEL, sw=15)
        elif i["k"] != S.segments(J)[15][0]:
            k = ease((t - i["start"]) / .5)
            text(d, (W / 2, 290), "4,99,500", font(112), RED, sw=12)
            tw = d.textlength("4,99,500", font=font(112))
            d.line([(W / 2 - tw / 2 - 20, 296), (W / 2 - tw / 2 - 20 + (tw + 40) * k, 288)], fill=(*WHITE, 255), width=14)
            z2 = slam(t, i["start"] + .4, 190)
            if z2:
                text(d, (W / 2, 450), "1000", font(z2), GREEN, sw=15)
    elif act == "loop":
        if i["k"] == S.segments(J)[17][0]:
            z = slam(t, at(.06), 168)
            if z:
                text(d, (W / 2, 320), "TWO SUM", font(z), YEL, sw=15)
        else:
            text(d, (W / 2, 300), "KITNE SECOND", font(slam(t, i["start"], 112)), WHITE, sw=13)
            z = slam(t, i["start"] + .2, 150)
            if z:
                text(d, (W / 2, 450), "LAGE?", font(z), YEL, sw=14)
    captions(d, t, W)
    d.rectangle([0, 0, W * t / J["total"], 8], fill=(*YEL, 255))
    d.text((60, 96), "Example prices", font=font(30, "Poppins-Medium"), fill=(240, 242, 248, 235), anchor="lm", stroke_width=4, stroke_fill=(*INK, 200))
    d.text((W - 60, 96), "AgentWave", font=font(30), fill=(240, 242, 248, 210), anchor="rm", stroke_width=4, stroke_fill=(*INK, 200))
    return im
