"""Sunday's answer: nine balls, two weighings. Split in three, weigh two groups, keep one, repeat."""
import math

import gift_shots as S
import balls_kit as K
from balls_kit import R

SCENES, LABEL = "balls_scenes", "3D puzzle ka jawaab"
BIG = {("hook", 1), ("second", 1)}
FAKE = 4
HIDE = (0, 3.0, -3.0)
C0 = ((.06, -.98, .33), (.0, .07, .225))
SHOTS = [
    ("hook", 0, (5, .5), "bench", C0[0], (.03, -.90, .32), C0[1], (.01, .07, .225), 34, (.1, .06, .17), (.1, .06, .17), 4.5, (), "drift"),
    ("hook", (5, .5), (8, .78), "bench", (.33, -.34, .22), (.28, -.30, .185), (.17, .09, .125), (.175, .09, .125), 38, (.175, .06, .13), (.175, .06, .13), 2.8, (), "snap"),
    ("hook", (8, .78), 1, "bench", (-.10, -.72, .52), (.0, -.66, .47), (0, -.19, .03), (0, -.20, .03), 36, (0, -.23, .05), (0, -.23, .05), 4.5, (), "snap"),
    ("split", 0, (4, .55), "bench", (.0, -.62, .66), (.0, -.66, .72), (.0, -.235, .02), (.0, -.245, .02), 34, (0, -.24, .05), (0, -.24, .05), 5.0, (), "drift"),
    ("split", (4, .55), 1, "bench", (-.24, -.74, .32), (.10, -.80, .34), (-.02, -.22, .04), (.01, -.22, .04), 34, (0, -.30, .05), (0, -.30, .05), 4.5, (), "glide"),
    ("first", 0, (8, .5), "bench", (.0, -1.04, .36), (.0, -.96, .34), (0, .02, .205), (0, .04, .215), 34, (0, .04, .17), (0, .04, .17), 5.0, (), "glide"),
    ("first", (8, .5), (11, .66), "bench", (.36, -.34, .30), (.30, -.30, .25), (.165, .09, .130), (.17, .09, .125), 36, (.17, .05, .13), (.17, .05, .13), 3.2, (), "snap"),
    ("first", (11, .66), (13, .78), "bench", (-.05, -1.02, .38), (.0, -.98, .36), (0, .0, .205), (0, .0, .205), 34, (0, .04, .17), (0, .04, .17), 5.0, (), "snap"),
    ("first", (13, .78), 1, "bench", (.14, -.84, .28), (.04, -.78, .25), (.0, -.28, .07), (.0, -.29, .06), 36, (0, -.36, .05), (0, -.36, .05), 3.0, (), "snap"),
    ("second", 0, (4, .28), "bench", (-.16, -.72, .27), (-.05, -.74, .29), (.0, -.20, .06), (.0, -.20, .07), 36, (0, -.26, .05), (0, -.26, .05), 3.5, (), "snap"),
    ("second", (4, .28), (10, .66), "bench", (.05, -1.02, .34), (.0, -.94, .32), (0, .04, .21), (0, .05, .215), 34, (0, .04, .17), (0, .04, .17), 5.0, (), "snap"),
    ("second", (10, .66), (12, .8), "bench", (.33, -.33, .21), (.27, -.27, .175), (.175, .09, .120), (.178, .09, .118), 38, (.178, .06, .12), (.178, .06, .12), 2.8, (), "snap"),
    ("second", (12, .8), 1, "bench", (.0, -1.04, .34), (.0, -.82, .26), (0, .0, .20), (.0, -.16, .11), 35, (0, -.1, .15), (0, -.24, .05), 4.0, (), "push"),
    ("idea", 0, (6, .5), "bench", (.0, -.64, .60), (.0, -.58, .52), (.0, -.215, .02), (.0, -.215, .03), 35, (0, -.23, .05), (0, -.23, .05), 4.5, (), "drift"),
    ("idea", (6, .5), 1, "bench", (-.17, -.46, .11), (.05, -.48, .12), (.0, -.234, .045), (.0, -.234, .045), 38, (0, -.27, .04), (0, -.27, .04), 2.8, (), "glide"),
    ("loop", 0, (5, .5), "bench", (.16, -1.06, .56), (.06, -1.10, .54), (.0, -.16, .03), (.0, -.15, .04), 35, (.0, -.30, .05), (.0, -.30, .05), 4.0, ("stack",), "snap"),
    ("loop", (5, .5), (7, .75), "bench", (-.30, -.80, .20), (-.16, -.86, .21), (.0, -.28, .04), (.0, -.28, .045), 36, (-.02, -.46, .05), (-.02, -.46, .05), 3.2, ("stack",), "snap"),
    ("loop", (7, .75), 1, "bench", (.12, -1.30, .52), C0[0], (.0, .0, .20), C0[1], 34, (0, .06, .2), (.1, .06, .17), 4.5, (), "land"),
]
CEN = [(-.152, -.170), (.152, -.170), (.0, -.365)]              # where the three groups sit


def tri(c, k):
    a = math.radians(90 + 120 * k)
    return c[0] + .0425 * math.cos(a), c[1] + .0425 * math.sin(a), R


def group(n):
    return tri(CEN[n // 3], n % 3)


def info(t, j):
    return S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)


def theta(t, j):
    i = info(t, j)
    a, n = i["act"], S.nth(i["k"])
    c = lambda w, q: S.cue(j, a, w, q)
    if a == "hook":
        return K.settle(t, .22, 0, .235, 5.4, 2.6) if n < 2 else 0
    if a == "first":
        if n < 2:
            return K.nudge(t, c(2, .15) + .62, -.03) + K.settle(t, c(7, .46) - .12, 0, .235, 5.4, 2.8)
        return K.nudge(t, i["start"] - .1, .05) if n == 2 else 0
    if a == "second":
        if n in (1, 2):
            return K.nudge(t, c(4, .28) + .55, -.03) + K.settle(t, c(9, .6) - .12, 0, .235, 5.4, 2.8)
        return K.nudge(t, i["start"] - .1, .05) if n == 3 else 0
    return 0.0


def balls(t, j):
    i = info(t, j)
    a, n = i["act"], S.nth(i["k"])
    c = lambda w, q: S.cue(j, a, w, q)
    th = theta(t, j)
    g = [K.grid(m) for m in range(9)]
    grp = [group(m) for m in range(9)]
    last = a == "loop" and n == 2
    if (a == "hook" and n < 2) or last:
        out = [grp[m] for m in range(9)]
        out[3], out[FAKE] = K.in_pan(-1, 0, 1, th), K.in_pan(1, 0, 1, th)
        out[5] = (.235, -.235, R)
        return out
    if a == "hook":
        return g
    if a == "split":
        x = (t - c(1, .12)) / .7
        return [K.hop(g[m], grp[m], x - (m // 3) * .22, .02) for m in range(9)]
    if a == "first":
        t0, t1 = (c(2, .15) - .05, c(4, .27) - .05) if n < 2 else (-9, -9)
        out = list(grp)
        for m in range(3):
            out[m] = K.hop(grp[m], K.in_pan(-1, m, 3, th), (t - t0 - m * .07) / .5, .12)
            out[m + 3] = K.hop(grp[m + 3], K.in_pan(1, m, 3, th), (t - t1 - m * .07) / .5, .12)
        return out
    if a == "second":
        rest = [tri((0, -.215), k) for k in range(3)]
        t0, t1 = (c(4, .28) - .05, c(6, .42) - .05) if n < 3 else (-9, -9)
        out = [HIDE] * 9
        out[3] = K.hop(rest[1], K.in_pan(-1, 0, 1, th), (t - t0) / .5, .12)
        out[FAKE] = K.hop(rest[2], K.in_pan(1, 0, 1, th), (t - t1) / .5, .12)
        out[5] = (0, -.245, R)
        if t < t0 + .25 and n < 1:
            out[5] = rest[0]
        elif n == 1:
            out[5] = K.hop(rest[0], (0, -.245, R), (t - t0) / .5, .0)
        return out
    if a == "idea":
        out = []
        t3, t1 = c(2, .2) - .05, c(5, .45) - .05
        for m in range(9):
            p = g[m]
            if m // 3 != 1:
                p = K.mix(p, (p[0] * 1.6 + (.9 if m % 2 else -.9), p[1] - .05 if m < 3 else p[1] - .6, R), max(0, min(1, (t - t3) / .55)) ** 1.6)
                p = HIDE if t > t3 + .6 else p
            elif m != FAKE:
                p = K.mix(p, (p[0] + (1.1 if m == 5 else -1.1), p[1] - .05, R), max(0, min(1, (t - t1) / .5)) ** 1.6)
                p = HIDE if t > t1 + .55 else p
            out.append(p)
        return out
    return [HIDE] * 9


def graphics(g):
    t, p, job = g.t, balls(g.t, g.job), g.job
    top = lambda n: g.pt((p[n][0], p[n][1], p[n][2] + R * .2))
    A, B, C = g.CYAN, g.YEL, g.GREEN

    def halo(c, r, col, a, w=12):
        q, e = g.pt(c), g.pt((c[0] + r, c[1], c[2]))
        if q and e:
            g.ring(q, abs(e[0] - q[0]), col, w, g.k(a, .25))
    def level():                                           # both pans the same: a green equals sign
        a, b = g.pt(K.pan(-1, 0)), g.pt(K.pan(1, 0))
        g.badge(((a[0] + b[0]) / 2, a[1] - 40), "=", g.k(g.s + .1, .12), g.GREEN, 62, 100)

    def chain(y, size, a, b):                              # 9, 3, 1 stays on screen and grows
        for s, x, at, c in (("9", .2, -1, g.WHITE), ("3", .5, a, g.YEL), ("1", .8, b, g.RED)):
            if t >= at:
                from overlay_gift import font, text
                text(g.d, (g.W * x, y), s, font(int(size * (1 + .5 * math.exp(-(t - at) * 12) * (at > 0)))), c, sw=18)
        for x, at, s in ((.35, a, "1 baar"), (.65, b, "2 baar")):
            if t >= at - .12:
                g.arrow((g.W * x - 70, y), (g.W * x + 70, y), g.WHITE, 14, g.k(at - .12, .15), 44)
                g.label((g.W * x, y - size * .48), s, 50, g.WHITE, 10)
    if g.act == "hook":
        if g.n == 0:
            g.two("9 BALLS, 1 BHAARI", "SIRF 2 BAAR!", -1, -1, g.WHITE, g.YEL, 112, 158, 310, 455)
        elif g.n == 1:
            halo(p[FAKE], R * 1.25, g.RED, g.s + .05, 15)
            g.two("PAKDI GAYI!", "", g.at(6, .6) - .05, 0, g.RED, sa=156, ya=400)
        else:
            g.two("1 NAKLI BALL", "THODI BHAARI HAI", g.s, g.s + .2, g.WHITE, g.YEL, 130, 112)
    elif g.act == "split":
        if g.n == 0:
            g.two("3 GROUP", "BANAO", g.s, g.at(3, .4), g.YEL, g.WHITE, 190, 150)
        else:
            for m, (c, col, w, q) in enumerate(zip(CEN, (A, B, C), (4, 5, 7), (.55, .7, .9))):
                a = g.at(w, q) - .05
                halo((*c, R), .088, col, a, 11)
                if t > a:
                    g.label(g.pt((*c, .135)), "3", int(130 * (1 + .4 * math.exp(-(t - a) * 14))), col, 15)
            g.two("3 + 3 + 3", "", g.s, 0, sa=180, ya=390)
    elif g.act == "first":
        if g.n < 2:
            g.word("PEHLI BAAR", 300 if g.n == 0 else 300, g.s if g.n == 0 else -1, 120, g.WHITE, 14)
            dn = g.at(7, .46) - .08
            if g.n == 0:
                if t > dn:
                    x, y, z = K.pan(1, theta(t, job))
                    g.arrow(g.pt((x, y, z - .035)), g.pt((x, y, z - .10)), g.RED, 16, g.k(dn, .25), 46)
                    g.word("NEECHE!", 455, dn, 170, g.RED, 16)
                else:
                    g.two("", "3 IDHAR" if t < g.at(4, .27) - .05 else "3 UDHAR", 0, g.at(2, .15) - .05 if t < g.at(4, .27) - .05 else g.at(4, .27) - .05, g.WHITE, A if t < g.at(4, .27) - .05 else B, sb=160, yb=450)
            else:
                x, y, z = K.pan(1, theta(t, job))
                halo((x, y, z + .035), .098, g.RED, g.s + .05, 15)
                g.word("NAKLI YAHAN!", 450, g.s, 140, g.RED, 15)
        else:
            if g.n == 2:
                g.two("YA AGAR", "BARABAR?", g.s, g.s + .08, g.WHITE, g.GREEN, 120, 160, 300, 440)
                level()
            else:
                halo((*CEN[2], R), .092, g.RED, g.s + .05, 15)
                g.two("TOH BACHI HUI", "3 MEIN!", g.s, g.at(15, .9), g.WHITE, g.RED, 120, 160, 300, 440)
    elif g.act == "second":
        if g.n == 0:
            g.two("3 BACHI", "", g.s, 0, g.YEL, sa=200, ya=390)
        elif g.n == 1:
            dn = g.at(9, .6) - .08
            g.word("DOOSRI BAAR", 300, g.s, 120, g.WHITE, 14)
            if t > dn:
                x, y, z = K.pan(1, theta(t, job))
                g.arrow(g.pt((x, y, z - .035)), g.pt((x, y, z - .10)), g.RED, 16, g.k(dn, .25), 46)
                g.word("NEECHE!", 455, dn, 170, g.RED, 16)
            else:
                b = g.at(6, .42) - .05
                g.word("1 IDHAR" if t < b else "1 UDHAR", 450, g.s if t < b else b, 160, A if t < b else B, 15)
        elif g.n == 2:
            halo(p[FAKE], R * 1.25, g.RED, g.s + .05, 16)
            a = g.at(11, .74) - .05
            g.two("WAHI", "NAKLI HAI!", g.s, a, g.WHITE, g.RED, 150, 176)
            q = g.pt(p[FAKE])
            if q:
                g.sparks(q[0], q[1], a)
        else:
            a = g.at(14, .92) - .05
            g.two("YA BARABAR?", "TOH TEESRI!", g.s, a, g.GREEN, g.RED, 128, 128, 300, 430)
            level()
            if t > a:
                halo(p[5], R * 1.25, g.RED, a, 15)
    elif g.act == "idea":
        if g.n == 0:
            a, b = g.at(2, .2) - .05, g.at(5, .45) - .05
            chain(420, 250, a, b)
            for q in (a, b):
                if 0 <= t - q < .16:                       # flash on the cut
                    g.d.rectangle([0, 0, g.W, g.H], fill=(255, 250, 235, int(170 * (1 - (t - q) / .16))))
        else:
            halo(p[FAKE], R * 1.25, g.RED, g.s + .05, 15)
            chain(330, 170, g.s - 9, g.s - 9)
            g.two("", "2 GROUP BAHAR!", 0, g.at(8, .6), g.WHITE, g.YEL, sb=118, yb=500)
    elif g.act == "loop":
        if g.n == 0:
            g.two("27 BALLS", "", g.at(2, .2) - .05, 0, g.YEL, sa=200, ya=390)
        elif g.n == 1:
            g.two("27 BALLS", "KITNI BAAR?", -1, g.s, g.YEL, g.WHITE, 150, 150)
        else:
            g.two("27 BALLS = ?", "COMMENT KARO!", g.s, g.s + .1, g.YEL, g.WHITE, 150, 120)
    g.cap = None if (g.act, g.n) in (("first", 0), ("first", 2), ("hook", 0), ("loop", 2)) else 1560 if g.act in ("first", "second", "split") else 1500


def sound(j, x):
    put, fx, at, shot, act = x.put, x.fx, x.at, x.shot, x.act
    lv = {"hook": (0, 0, 0, 0), "split": (1, 1, 1, .9), "first": (1, 1, .8, 1), "second": (1, 1, 1, 1), "idea": (1, 1, 1, 1), "loop": (1, 1, 1, .8)}
    pay = at("second", 11, .74) - .05
    x.groove(lambda t, a: (1, 1, 1, .8) if a == "hook" and t >= shot("hook", 1) else lv[a], mute=[(pay - .45, pay)])
    x.cuts()
    put(x.mus, 0, x.pad((174.61, 261.63, 349.23), shot("hook", 1) + .3), .14)
    clink = lambda f: sum(a * x.bell(f * r, .5) for r, a in ((1, 1), (1.51, .6), (2.63, .35)))
    put(fx, 0, x.boom(), .75)
    put(fx, .22, clink(1500), .06)
    put(fx, .30, x.whoosh(.6, False, 300, 2400), .14)
    put(fx, at("hook", 6, .6) - .05, x.boom(.7), .6)
    put(fx, at("hook", 6, .6) - .05, x.bell(523.25, .9), .10)
    for m, (w, q) in enumerate(((4, .55), (5, .7), (7, .9))):
        put(fx, at("split", 1, .12) + m * .16 + .5, x.thud(), .3)
        put(fx, at("split", w, q) - .05, x.pop(380 + 90 * m), .3)
    for m in range(3):
        put(fx, at("first", 2, .15) - .05 + m * .07 + .45, x.thud(), .4)
        put(fx, at("first", 4, .27) - .05 + m * .07 + .45, x.thud(), .4)
    for a, w, q in (("first", 7, .46), ("second", 9, .6)):
        put(fx, at(a, w, q) - .1, x.boom(.7), .55)
        put(fx, at(a, w, q) - .05, clink(1400), .07)
    put(fx, at("second", 4, .28) + .4, x.thud(), .45)
    put(fx, at("second", 6, .42) + .4, x.thud(), .45)
    for a, k in (("first", 2), ("second", 3)):
        put(fx, shot(a, k), x.bell(783.99, .8), .09)
    for a, k in (("first", 2), ("second", 3)):                                 # back to level: the other case
        put(fx, shot(a, k) - .12, x.whoosh(.5, False), .3)
    put(fx, at("first", 15, .9), x.pop(420), .3)
    x.payoff(pay)
    put(fx, at("second", 14, .92) - .05, x.pop(520), .3)
    put(fx, at("idea", 2, .2) - .05, x.whoosh(.5), .2)
    put(fx, at("idea", 2, .2) - .05, x.boom(.5), .4)
    put(fx, at("idea", 5, .45) - .05, x.whoosh(.5), .2)
    put(fx, at("idea", 5, .45) - .05, x.boom(.6), .5)
    put(fx, at("loop", 2, .2) - .05, x.boom(.6), .45)
    for k in range(9):
        put(fx, at("loop", 2, .2) + k * .05, x.thud(), .16)
    put(fx, j["total"] - 1.0, x.riser(1.0, 220, 880), .2)
