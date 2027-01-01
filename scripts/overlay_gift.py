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


def begin(spec, tl, total, words=None, job=None):
    J.clear()
    J.update(acts=spec["scene"]["acts"], tl=[list(a) for a in tl], total=total, cue=(job or {}).get("cue"))
    for k in ("_segs", "src", "cuts"):               # a trimmed reel carries its own cut list
        if job and k in job:
            J[k] = job[k]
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


def chips(d, t, t0, y):
    f = font(52)
    for m, q in enumerate(PRICES):
        k = min(slam(t, t0 + m * .09, 100) / 100, 1.1)
        if k > 0:
            x, w = 110 + m * 172, 78 * k
            d.rounded_rectangle([x - w, y - 42 * k, x + w, y + 42 * k], 20, fill=(*INK, 225), outline=(*YEL, 255), width=4)
            text(d, (x, y - 2), str(q), f, WHITE, sw=0)


CODE = [(0, "dekha = {}"), (0, "for i, d in enumerate(daam):"), (1, "if 500 - d in dekha:"), (2, "return dekha[500 - d], i"), (1, "dekha[d] = i")]


def code_card(d, t, t0, W):
    k = ease((t - t0) / .22)
    if k <= 0:
        return
    y = 610 + 60 * (1 - k)
    d.rounded_rectangle([64, y, W - 64, y + 660], 34, fill=(*INK, int(244 * k)), outline=(*YEL, int(255 * k)), width=5)
    if k < 1:
        return
    for n, (lv, s) in enumerate(CODE):
        text(d, (116 + lv * 74, y + 84 + n * 96), s, font(54, "Poppins-Medium"), YEL if lv == 1 and n == 2 else WHITE, anchor="lm", sw=0)
    d.line([(116, y + 548), (W - 116, y + 548)], fill=(*WHITE, 90), width=3)
    text(d, (W / 2, y + 602), "Seedha jawab, poora scan nahi", font(46), GREEN, sw=0)


def captions(d, t, W, y=1400):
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
        z = slam(t, at, size, 1.22)
        if z:
            text(d, (x + w / 2, y), s, font(z), c, sw=12)
        elif s in ("380", "280"):                      # the gap is a question until the number lands
            text(d, (x + w / 2, y), "?", font(size), c, sw=12)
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
    at = lambda w, q: S.cue(J, act, w, q)
    sub = [b for k, b, _ in S.segments(J) if S.SHOTS[k][0] == act]
    nth = S.nth(i["k"])
    punch = .045 * math.exp(-dt * 11) if t > .1 else 0                         # every cut lands with a tiny push
    hit = None
    if act == "found" and nth == 3:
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
    if "src" in J:                                                            # camera of the footage under this moment
        ts = t
        for a, b in J["cuts"]:
            if ts >= a - 1e-6:
                ts += b - a
        cam = S.pose(ts, J["src"])
    else:
        cam = S.pose(t, J, i)
    if act == "hook":
        if nth == 0:
            z1, z2 = (slam(t + .2, 0, 212, 1.25), slam(t + .12, 0, 150, 1.25))
            text(d, (W / 2, 345), "5 SECOND", font(z1), YEL, sw=16)
            text(d, (W / 2, 510), "2 KA TOTAL = ₹500?", font(int(z2 * .70)), WHITE, sw=14)
            chips(d, t, s + .25, 660)
        else:
            eq(d, W, 330, (("?", COOK, i["start"]), ("+", WHITE, i["start"] + .12), ("?", RIDE, i["start"] + .25), ("=", WHITE, i["start"] + .37), ("₹500", YEL, i["start"] + .5)), t, 170)
    elif act == "timer":
        t0 = s + 1.25                                                          # zero lands exactly on the next cut
        left = 5 - (t - t0)
        cx, cy, r = W / 2, 300, 112
        n = max(0, min(5, math.ceil(left)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*INK, 225))
        c = ROAD if left > 3 else YEL if left > 1.5 else RED
        fr_ = max(0, min(1, left / 5))
        d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * fr_, fill=(*c, 255), width=18)
        beat = math.exp(-((5 - left) % 1) * 9) if left < 5 else 0
        if left <= 0:
            text(d, (cx, cy - 4), "0", font(slam(t, t0 + 5, 120)), RED, sw=0)
        else:
            text(d, (cx, cy - 4), str(n), font(int(120 * (1 + .28 * beat))), WHITE, sw=0)
        chips(d, t, s + .15, 492)                                              # all six prices stay in sight
    elif act == "brute":
        ps = {q: tagpos(q, cam, W, H) for q in PRICES}
        edge = {q: (v[0], v[1] - 44) if v else None for q, v in ps.items()}
        a, b = sub[1] + .1, at(6, .42) + .25
        if nth == 0:
            if t < s + 1.1:
                d.rounded_rectangle([W / 2 - 440, 205, W / 2 + 440, 430], 50, fill=(*INK, 200))
                text(d, (W / 2, 320), "TIME UP!", font(slam(t, s, 170)), RED, sw=15)
        elif nth == 1:
            n = int(15 * ease(max(0, min(1, (t - a) / (b - a)))) + .001)
            for m, (u, v) in enumerate(PAIRS[:n]):
                if ps[u] and ps[v]:
                    (x0, y0), (x1, y1) = edge[u], edge[v]                       # lines stop at the tags, digits stay clear
                    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 60 - 14 * (m % 5)
                    pts = [((1 - q) ** 2 * x0 + 2 * q * (1 - q) * mx + q * q * x1, (1 - q) ** 2 * y0 + 2 * q * (1 - q) * my + q * q * y1) for q in (w / 18 for w in range(19))]
                    new = m == n - 1
                    d.line(pts, fill=(*(YEL if new else (255, 120, 90)), 255 if new else 150), width=10 if new else 5, joint="curve")
            if n:
                text(d, (W / 2, 300), f"{n}", font(210), YEL if n < 15 else RED, sw=16)
                text(d, (W / 2, 450), "JODIYAN", font(84), WHITE, sw=12)
        else:
            k = max(0, min(1, (t - sub[2]) / max(.6, at(11, .9) - sub[2])))
            v = int(499500 * k ** 2.2)
            a3 = f"{v:,}" if v < 100000 else f"{v // 100000},{v // 1000 % 100:02d},{v % 1000:03d}"
            text(d, (W / 2, 300), a3, font(int(178 + 14 * k)), RED, sw=16)
            text(d, (W / 2, 445), "1000 CHEEZEIN", font(72), WHITE, sw=12)
    elif act == "idea":
        eq(d, W, 320, (("500", YEL, at(2, .22)), ("-", WHITE, at(4, .34)), ("daam", COOK, at(5, .42)), ("= ?", ROAD, at(7, .58))), t, 150)
    elif act == "walk":
        q = at(7, .7) - .25
        if nth == 3 and t > q:                                                  # the other prices, quickly: no partner seen yet, so each is written down
            for m, n in enumerate((280, 350, 180)):
                z = slam(t, q + m * .2, 104)
                if z:
                    X = 230 + m * 310
                    text(d, (X, 310), str(n), font(z), COOK, sw=12)
                    d.line([(X - 96, 430), (X - 78, 450), (X - 46, 408)], fill=(*INK, 255), width=30, joint="curve")
                    d.line([(X - 96, 430), (X - 78, 450), (X - 46, 408)], fill=(*GREEN, 255), width=14, joint="curve")
                    text(d, (X + 34, 430), "LIKHA", font(56), GREEN, sw=10)
        else:
            eq(d, W, 320, (("500", YEL, s), ("-", WHITE, s), ("120", COOK, s + .1), ("=", WHITE, s + .25), ("380", ROAD, at(1, .2))), t, 150)
        if nth == 3 and t > at(7, .7) - .25:
            pass
        elif nth == 2 and t > at(5, .5):
            text(d, (W / 2, 470), "NAHI MILA", font(slam(t, at(5, .5), 96)), RED, sw=12)
    elif act == "found" and hit is None:
        eq(d, W, 320, (("500", YEL, s), ("-", WHITE, s), ("220", COOK, s + .1), ("=", WHITE, s + .25), ("280", ROAD, at(1, .17))), t, 150)
        if t > at(5, .55):
            text(d, (W / 2, 470), "MIL GAYA!", font(slam(t, at(5, .55), 104)), GREEN, sw=12)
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
        z = slam(t, at(1, .14), 168)
        if z and nth == 0:
            text(d, (W / 2, 320), "HASH MAP", font(z), YEL, sw=15)
            z = slam(t, at(3, .3), 78)
            if z:
                text(d, (W / 2, 465), "500 - d  in  dekha ?", font(z), WHITE, sw=12)
        elif nth == 1:
            k = ease((t - i["start"]) / .5)
            text(d, (W / 2, 290), "4,99,500", font(112), RED, sw=12)
            tw = d.textlength("4,99,500", font=font(112))
            d.line([(W / 2 - tw / 2 - 20, 296), (W / 2 - tw / 2 - 20 + (tw + 40) * k, 288)], fill=(*WHITE, 255), width=14)
            z2 = slam(t, i["start"] + .4, 190)
            if z2:
                text(d, (W / 2, 450), "1000 CHECKS", font(int(z2 * .72)), GREEN, sw=15)
            code_card(d, t, i["start"] + .12, W)
    elif act == "loop":
        if nth == 0:
            z = slam(t, at(3, .3), 176)
            q = at(5, .55) + .25
            if t > q:
                text(d, (W / 2, 300), "COMMENT KARO", font(slam(t, q, 112)), WHITE, sw=13)
                text(d, (W / 2, 450), "KITNE SECOND?", font(slam(t, q + .1, 124) or 8), YEL, sw=14)
            elif z:
                text(d, (W / 2, 320), "TWO SUM", font(z), YEL, sw=15)
        else:
            text(d, (W / 2, 300), "COMMENT KARO", font(112), WHITE, sw=13)
            text(d, (W / 2, 450), "KITNE SECOND?", font(124), YEL, sw=14)
    captions(d, t, W, 1500 if act == "hook" and nth == 1 else 1400)
    d.rectangle([0, 0, W * t / J["total"], 8], fill=(*YEL, 255))
    d.text((60, 190), "Example prices", font=font(30, "Poppins-Medium"), fill=(240, 242, 248, 235), anchor="lm", stroke_width=4, stroke_fill=(*INK, 200))
    d.text((W - 60, 190), "AgentWave", font=font(30), fill=(240, 242, 248, 210), anchor="rm", stroke_width=4, stroke_fill=(*INK, 200))
    return im
