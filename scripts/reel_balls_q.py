"""Thursday's puzzle: nine cricket balls, one a little heavier, a balance that may be used only twice."""
import math

import gift_shots as S
import balls_kit as K
from balls_kit import R

SCENES, LABEL = "balls_scenes", "3D puzzle, jawaab Sunday ko"
BIG = {("brute", 4)}
LEVELS = (.30, .72)
C0 = ((.0, -.66, .46), (.0, -.196, .030))                         # opening pose = last pose
BX = .09
SHOTS = [
    ("hook", 0, (7, .55), "bench", C0[0], (.015, -.60, .41), C0[1], (.0, -.204, .032), 36, (0, -.27, .05), (0, -.27, .05), 4.5, (), "drift"),
    ("hook", (7, .55), (10, .77), "bench", (-.20, -.53, .105), (.06, -.55, .115), (-.05, -.23, .035), (.03, -.23, .035), 40, (-.03, -.318, .04), (.03, -.318, .04), 2.8, (), "snap"),
    ("hook", (10, .77), 1, "bench", (.30, -.56, .24), (.20, -.60, .26), (.02, -.20, .05), (.01, -.19, .06), 36, (.04, -.30, .05), (.04, -.30, .05), 3.2, (), "snap"),
    ("rule", 0, (4, .6), "bench", (.02, -.86, .30), (.0, -.78, .29), (.0, .05, .235), (.0, .05, .235), 34, (0, .06, .25), (0, .06, .25), 3.5, (), "snap"),
    ("rule", (4, .6), 1, "bench", (.34, -.36, .30), (.27, -.42, .28), (.05, .09, .25), (.04, .09, .24), 34, (.12, .06, .25), (.12, .06, .25), 3.0, (), "glide"),
    ("brute", 0, .17, "bench", (-.02, -.86, .30), (-.01, -.83, .295), (0, .09, .235), (0, .09, .235), 34, (0, .06, .17), (0, .06, .17), 4.5, (), "drift"),
    ("brute", .17, .34, "bench", (.22, -.80, .28), (.21, -.78, .28), (.02, .09, .235), (.02, .09, .235), 34, (0, .06, .17), (0, .06, .17), 4.5, (), "drift"),
    ("brute", .34, .51, "bench", (-.24, -.79, .34), (-.23, -.77, .34), (-.02, .09, .235), (-.02, .09, .235), 34, (0, .06, .17), (0, .06, .17), 4.5, (), "drift"),
    ("brute", .51, .68, "bench", (.05, -.85, .24), (.04, -.82, .24), (0, .09, .235), (0, .09, .235), 34, (0, .06, .17), (0, .06, .17), 4.5, (), "drift"),
    ("brute", .68, 1, "bench", (.0, -.84, .35), (.0, -.98, .38), (0, .05, .22), (0, .04, .21), 34, (0, .06, .17), (0, .06, .17), 4.5, (), "snap"),
    ("hint", 0, (3, .35), "bench", (-.12, -.52, .50), (-.06, -.56, .47), (0, .09, .33), (0, .09, .31), 36, (0, .07, .39), (0, .07, .39), 3.0, (), "snap"),
    ("hint", (3, .35), 1, "bench", (.03, -.92, .30), (-.02, -.86, .30), (0, .08, .225), (0, .08, .235), 34, (0, .06, .2), (0, .06, .2), 4.5, (), "glide"),
    ("think", 0, .36, "bench", (-.30, -.50, .30), (.10, -.58, .34), (-.02, -.20, .035), (.01, -.20, .035), 36, (-.01, -.25, .04), (.01, -.25, .04), 4.0, (), "glide"),
    ("think", .36, .72, "bench", (.10, -.90, .42), (-.10, -.88, .40), (.0, -.04, .15), (.0, -.04, .15), 34, (0, -.1, .1), (0, -.1, .1), 5.6, (), "glide"),
    ("think", .72, 1, "bench", (.0, -.58, .62), (.0, -.48, .50), (.0, -.215, .02), (.0, -.222, .02), 36, (0, -.23, .05), (0, -.23, .05), 4.5, (), "push"),
    ("loop", 0, (3, .4), "bench", (.24, -.60, .20), (.14, -.64, .22), (.0, -.10, .10), (.0, -.10, .11), 34, (0, -.28, .05), (0, -.28, .05), 3.5, (), "snap"),
    ("loop", (3, .4), 1, "bench", (.0, -1.02, .44), C0[0], (.0, .02, .17), C0[1], 36, (0, -.1, .1), (0, -.27, .05), 4.5, (), "land"),
]
PAIRS = [(0, 1), (2, 3), (4, 5), (6, 7)]


def brute(t, j):
    """Which pair is on the scale and since when."""
    for k in (4, 3, 2, 1, 0):
        s = K.shot("brute", k, j)[0]
        if t >= s - 1e-6:
            return PAIRS[min(k, 3)], K.shot("brute", min(k, 3), j)[0]


def theta(t, j):
    i = S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)
    a = i["act"]
    if a == "rule":
        return K.nudge(t, i["start"] - (.0 if S.nth(i["k"]) == 0 else .35), .11)
    if a == "brute":
        return K.nudge(t, brute(t, j)[1] - .05, .045)
    if a == "hint":
        l, r, b = (S.cue(j, "hint", w, q) - .05 for w, q in ((6, .6), (7, .7), (9, .88)))
        th = K.settle(t, l, 0, -.20)
        if t > r:
            th = K.settle(t, r, -.20, .20, 5.6, 3.4)
        if t > b:
            th = K.settle(t, b, .20, 0, 7, 4)
        return th
    return 0.0


def balls(t, j):
    """Position of every ball, and which one it is."""
    i = S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)
    out = [K.grid(n) for n in range(9)]
    pair = brute(t, j)[0] if i["act"] == "brute" else (2, 5) if i["act"] == "hint" else None
    if pair:
        th = theta(t, j)
        for side, n in zip((-1, 1), pair):
            out[n] = K.in_pan(side, 0, 1, th)
    return out


def graphics(g):
    t, W, p = g.t, g.W, balls(g.t, g.job)
    top = lambda n, k=1.0: g.pt((p[n][0], p[n][1], p[n][2] + R * .2))
    if g.act == "hook":
        if g.n == 0:
            m = int(t / .125) * 4 % 9  # the search jumps from ball to ball
            q, e = g.pt(p[m]), g.pt((p[m][0] + R * 1.15, p[m][1], p[m][2]))
            if q and e:
                g.ring(q, abs(e[0] - q[0]), g.YEL, 13)
            g.two("9 BALLS", "1 NAKLI HAI!", -1, -1, g.WHITE, g.YEL, 150, 150)
        elif g.n == 1:
            g.two("DIKHTI SAME", "", g.s, 0, sa=136, ya=390)
        else:
            g.two("BAS THODI", "BHAARI HAI", g.s, g.at(12, .93), g.WHITE, g.YEL, 130, 150)
    elif g.act == "rule":
        if g.n == 0:
            g.two("TARAAZU", "SIRF 2 BAAR!", g.s, g.at(1, .25), g.WHITE, g.YEL, 130, 156)
        else:
            g.two("KAISE", "PAKDOGE?", g.s, g.s + .2, g.WHITE, g.YEL, 140, 142, 310, 452)
    elif g.act == "brute":
        k = min(g.n, 3)
        col = g.WHITE if g.n < 2 else g.RED
        for side, n in zip((-1, 1), PAIRS[k]):
            g.badge(top(n), str(n + 1), g.k(g.s - .05, .1) if g.n < 4 else 1, r=40, size=52)
        if g.n < 4:
            g.two("EK EK KARKE?" if k < 2 else "LIMIT PAAR!", f"{k + 1} BAAR", -1 if k % 2 or not k else g.s, g.s, g.WHITE if k < 2 else g.RED, col, 120, 190, 300, 470)
            a, b = g.pt(K.pan(-1, 0)), g.pt(K.pan(1, 0))
            g.badge(((a[0] + b[0]) / 2, a[1] - 40), "=", g.k(g.s + .08, .12), g.GREEN, 62, 100)
        elif t < g.at(9, .9) - .05:
            g.two("4 BAAR", "LAG SAKTE HAIN", -1, g.s, g.RED, g.WHITE, 180, 110)
        else:
            g.word("FAIL!", 400, g.at(9, .9) - .05, 240, g.RED, 18)
    elif g.act == "hint":
        if g.n == 0:
            g.two("HINT", "3 RESULT", g.s, g.at(1, .2), g.YEL, g.WHITE, 190, 150)
        else:
            th = theta(t, g.job)
            l, r, b = g.at(6, .6) - .05, g.at(7, .7) - .05, g.at(9, .88) - .05
            s = ("LEFT", l, g.CYAN, -1) if l <= t < r else ("YA RIGHT", r, g.YEL, 1) if r <= t < b else ("YA BARABAR", b, g.GREEN, 0) if t >= b else None
            if s:
                g.word(s[0], 400, s[1], 200 if s[3] < 0 else 170 if s[3] else 138, s[2], 17)
                for side in (-1, 1):
                    q = K.pan(side, th)
                    if s[3] in (side, 0):
                        x, y, z = q
                        if s[3]:
                            g.arrow(g.pt((x, y, z - .035)), g.pt((x, y, z - .10)), s[2], 16, g.k(s[1] + .1, .25), 46)
                        else:
                            g.ring(g.pt((x, y, z + .03)), 120, s[2], 10, g.k(s[1] + .1, .25))
            else:
                g.two("3 RESULT", "HO SAKTE HAIN", -1, g.s + .1, sa=170, sb=112)
    elif g.act == "think":
        zero = g.job["tl"][g.job["acts"].index("loop")][0]
        if not g.count(zero, 5):
            g.word("AB SOCHO", 380, g.s, 190, g.YEL, 17)
        elif g.n == 2:
            g.word("9 BALLS, 2 BAAR", 1560, -1, 104, g.YEL)
        for n in range(9):
            g.badge(top(n), str(n + 1), g.k(g.s + .1 + n * .05, .15) if not g.n else 1, r=(40, 30, 40)[g.n], size=(52, 40, 52)[g.n])
    elif g.act == "loop":
        if g.n == 0:
            g.two("COMMENT KARO", "TUMHARA TAREEKA", g.s, g.at(1, .2), g.WHITE, g.YEL, 128, 104)
        elif t < g.e - .55:
            g.two("JAWAAB", "SUNDAY 4 PM", g.s, g.at(4, .45), g.WHITE, g.YEL, 150, 150)
        else:
            g.two("9 BALLS", "1 NAKLI HAI!", g.e - .55, g.e - .47, g.WHITE, g.YEL, 150, 150)
    g.cap = None if g.act == "rule" or g.act == "hint" and g.n else 1500 if g.act in ("hook", "think", "loop") else 1560


def sound(j, x):
    put, fx, at, shot, act = x.put, x.fx, x.at, x.shot, x.act
    lv = {"hook": (0, 0, 0, 0), "rule": (1, 1, 1, .9), "brute": (1, 1, 0, 1), "hint": (.8, 1, 1, .8), "loop": (1, 1, 1, .9)}
    fail = at("brute", 9, .9) - .05
    x.groove(lambda t, a: (1, 1, 1, .8) if a == "hook" and t >= shot("hook", 2) else lv.get(a, (0, 0, 0, 0)), mute=[(fail - .25, act["brute"][1])])
    x.cuts()
    put(x.mus, 0, x.pad((174.61, 261.63, 349.23), shot("hook", 2) + .3), .14)
    put(fx, 0, x.boom(), .75)
    for k in range(int(shot("hook", 1) / .125)):                       # the search
        put(fx, k * .125, x.tick(1300 + 160 * (k % 4)), .17)
    put(fx, at("hook", 5, .4), x.boom(.5), .4)
    put(fx, shot("hook", 2) - .7, x.riser(.7), .09)
    put(fx, at("hook", 12, .93), x.boom(.6), .45)
    clink = lambda f: sum(a * x.bell(f * r, .5) for r, a in ((1, 1), (1.51, .6), (2.63, .35)))
    put(fx, shot("rule", 0) + .02, clink(1900), .05)
    put(fx, at("rule", 1, .25), x.boom(.6), .45)
    put(fx, shot("rule", 1), clink(1500), .04)
    for k in range(4):
        s = shot("brute", k)
        put(fx, s, x.thud(), .55)
        put(fx, s + .01, clink(1700 + 120 * k), .05)
        put(fx, s + .02, x.pop(360 + 60 * k), .2)
    put(fx, fail, x.bass(82.4, .5) + x.bass(87.3, .5), .34)
    put(fx, fail, x.boom(.8), .6)
    for w, q, f in ((6, .6, 523.25), (7, .7, 587.33), (9, .88, 783.99)):
        put(fx, at("hint", w, q) - .05, x.bell(f, .8), .10)
        put(fx, at("hint", w, q), clink(1500), .05)
    a, zero = act["think"]
    x.countdown(a, zero, 5)
    put(fx, at("loop", 4, .45), x.bell(783.99, .9), .09)
    put(fx, j["total"] - 1.0, x.riser(1.0, 220, 880), .2)
