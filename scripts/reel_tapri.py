"""Saturday's reel: one mistake at a tea stall. Every shadow falls to the right, one glass casts its shadow to the left."""
import math

import gift_shots as S

SCENES, LABEL = "tapri_scenes", "3D scene, example"
BIG = {("reveal", 1)}
COT = .98                                                  # shadow length per unit of height
SUN = math.radians(-20)                                    # where the shadows point: right and a little to the front
GLASS = [(-.150, -.135), (-.012, -.150), (.126, -.130), (-.085, -.012), (.060, -.020)]
ODD, GH = 0, .088
TH = .0655                                                 # the tea is what blocks the sun
C0 = ((-.20, -.44, .17), (-.07, -.07, .045))
SHOTS = [
    ("hook", 0, (5, .45), "stall", C0[0], (-.06, -.46, .18), C0[1], (-.01, -.07, .048), 36, (-.05, -.15, .06), (-.01, -.15, .06), 3.5, (), "drift"),
    ("hook", (5, .45), (11, .36), "stall", (.10, -.84, .46), (.02, -.72, .48), (.0, .0, .05), (.0, -.012, .035), 34, (0, -.08, .05), (0, -.08, .05), 6.3, (), "snap"),
    ("hook", (11, .36), 1, "stall", (.012, -.70, .50), (.0, -.62, .50), (.0, -.015, .02), (.0, -.028, .02), 34, (0, -.08, .05), (0, -.08, .05), 7.0, (), "drift"),
    ("hint", 0, (2, .45), "stall", (.0, -.63, .50), (.0, -.61, .50), (.0, -.028, .02), (.0, -.028, .02), 34, (0, -.08, .05), (0, -.08, .05), 7.0, (), "drift"),
    ("hint", (2, .45), 1, "stall", (.30, -.42, .24), (.16, -.47, .26), (.06, -.09, .02), (.02, -.09, .02), 36, (.06, -.13, .03), (.02, -.13, .03), 4.0, (), "snap"),
    ("reveal", 0, (6, .55), "stall", (.04, -.58, .54), (.0, -.52, .57), (.0, -.075, .01), (.0, -.075, .01), 34, (0, -.09, .03), (0, -.09, .03), 7.0, (), "snap"),
    ("reveal", (6, .55), 1, "stall", (-.10, -.50, .33), (-.17, -.44, .30), (-.165, -.120, .025), (-.172, -.120, .025), 36, (-.15, -.14, .04), (-.15, -.14, .04), 4.5, (), "snap"),
    ("sun", 0, (4, .4), "stall", (.0, -.74, .50), (.0, -.66, .51), (.0, -.020, .03), (.0, -.025, .02), 34, (0, -.08, .05), (0, -.08, .05), 7.0, (), "glide"),
    ("sun", (4, .4), 1, "stall", (-.10, -.52, .56), (.10, -.52, .56), (.0, -.075, .01), (.0, -.075, .01), 34, (0, -.09, .03), (0, -.09, .03), 7.0, (), "glide"),
    ("ai", 0, (9, .66), "stall", (.0, -.70, .50), (.0, -.66, .50), (.0, -.018, .02), (.0, -.018, .02), 34, (0, -.08, .05), (0, -.08, .05), 7.0, (), "drift"),
    ("ai", (9, .66), 1, "stall", (.26, -.48, .17), (.05, -.52, .18), (.05, -.06, .04), (.0, -.06, .04), 36, (.05, -.14, .06), (.0, -.14, .06), 3.5, (), "glide"),
    ("loop", 0, (5, .58), "stall", (.16, -.90, .42), (.06, -.84, .44), (.0, .03, .08), (.0, .02, .07), 34, (0, -.08, .05), (0, -.08, .05), 6.0, (), "snap"),
    ("loop", (5, .58), 1, "stall", (.10, -1.00, .58), C0[0], (.0, .05, .07), C0[1], 36, (0, -.08, .05), (-.05, -.15, .06), 4.5, (), "land"),
]
ease = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, x)))


def sun(t, j):
    """Direction in which the shadows point; the sun travels while the voice explains it."""
    i = S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)
    if i["act"] != "sun":
        return SUN
    s, e = S.span(j, "sun")
    x = (t - s - .35) / (e - s - .7)
    k = ease(x)
    return SUN - math.radians(132) * (k if k < 1 else 1)


def wrong(t, j):
    """Is the odd shadow in the picture? Not while the sun is explained."""
    return S.shot_of(max(0, min(t, j["total"] - 1e-3)), j)["act"] != "sun"


def tip(n, t, j, k=1.0, wr=True):
    a = sun(t, j)
    x, y = GLASS[n]
    dx, dy = COT * TH * math.cos(a), COT * TH * math.sin(a)
    if n == ODD and wr and wrong(t, j):
        dx = -dx
    return x + dx * k, y + dy * k, .001


def arrow(g, n, col, k, w=15, head=46):
    x, y = GLASS[n]
    a, b = tip(n, g.t, g.job, .45), tip(n, g.t, g.job, 1.75)
    g.arrow(g.pt(a), g.pt(b), col, w, k, head)


def graphics(g):
    t, j = g.t, g.job
    if g.act == "hook":
        if g.n < 2:
            g.two("IS TAPRI MEIN", "1 GALTI HAI!", -1, -1, g.WHITE, g.YEL, 130, 156)
        elif not g.count(g.e, 5, 300, 108):
            g.word("DHOONDHO!", 330, g.s, 180, g.YEL, 17)
        else:
            g.word("GALTI KAHAN HAI?", 480, g.e - 5, 100, g.WHITE, 13)
    elif g.act == "hint":
        if g.n == 0:
            g.two("NAHI MILI?", "", g.s, 0, sa=170, ya=380)
        else:
            g.two("HINT", "PARCHHAAI!", g.s, g.at(3, .6), g.YEL, g.WHITE, 190, 156)
    elif g.act == "reveal":
        if g.n == 0:
            a = g.at(4, .4) - .05
            for m, n in enumerate((1, 2, 3, 4)):
                arrow(g, n, g.GREEN, g.k(g.s + .25 + m * .18, .25))
            g.two("SAB KI", "RIGHT MEIN", g.s, a, g.WHITE, g.GREEN, 140, 160)
        else:
            a = g.at(8, .85) - .05
            x, y = GLASS[ODD]
            p, q = g.pt((x, y, GH / 2)), g.pt((x + .064, y, GH / 2))
            if p and q:
                g.ring(p, abs(q[0] - p[0]), g.RED, 16, g.k(g.s + .05, .25))
            arrow(g, ODD, g.RED, g.k(a, .22), 20, 60)
            g.two("YEH WALI", "LEFT MEIN!", g.s, a, g.WHITE, g.RED, 140, 176)
            if p:
                g.sparks(p[0], p[1], a)
    elif g.act == "sun":
        for n in range(5):
            arrow(g, n, g.YEL, g.k(g.s + .15 + n * .05, .25), 11, 36)
        if g.n == 0:
            g.two("SURAJ EK", "", g.s, 0, g.YEL, sa=190, ya=390)
        else:
            g.two("PARCHHAAI", "EK HI TARAF", g.s, g.at(8, .75), g.WHITE, g.YEL, 130, 150)
    elif g.act == "ai":
        if g.n == 0:
            from PIL import Image, ImageFilter
            k = g.k(g.s + .05, .35)                                              # the scene becomes a photo that gets checked
            sc = 1 - .36 * k
            w, h = int(g.W * sc), int(g.W * sc * 1.18)
            src = g.im.crop((0, 420, g.W, 420 + int(g.W * 1.18))).resize((w, h), Image.BICUBIC)
            bg = g.im.filter(ImageFilter.GaussianBlur(18 * k)).point(lambda v: int(v * (1 - .45 * k)))
            g.im.paste(bg)
            X, Y = (g.W - w) // 2, int(640 - 30 * k)
            b = int(26 * k)
            g.d.rectangle([X - b - 8, Y - b + 14, X + w + b + 12, Y + h + b * 3 + 22], fill=(0, 0, 0, 110))
            g.d.rectangle([X - b, Y - b, X + w + b, Y + h + b * 3], fill=(246, 244, 238, 255))
            g.im.paste(src, (X, Y))
            y = Y + int(h * (.5 - .5 * math.cos((t - g.s) * 2.6)))
            for m in range(10):
                g.d.line([(X, y - m * 7), (X + w, y - m * 7)], fill=(*g.CYAN, int(90 * (1 - m / 10))), width=7)
            g.d.line([(X, y), (X + w, y)], fill=(*g.CYAN, 255), width=7)
            g.two("AI KI PHOTO MEIN", "BHI YEH GALTI!", g.s, g.at(4, .35), g.WHITE, g.RED, 108, 124, 300, 440)
        else:
            g.two("AGLI BAAR", "PARCHHAAI DEKHNA", g.s, g.at(11, .8), g.WHITE, g.YEL, 140, 104)
    elif g.act == "loop":
        if g.n == 0:
            g.two("COMMENT KARO", "KITNE SECOND?", g.s, g.s + .15, g.WHITE, g.YEL, 126, 132)
        elif t < g.e - .5:
            g.two("AB PHIR SE", "DEKHO!", g.s, g.s + .12, g.WHITE, g.YEL, 140, 190)
        else:
            g.two("IS TAPRI MEIN", "1 GALTI HAI!", g.e - .5, g.e - .42, g.WHITE, g.YEL, 130, 156)
    g.cap = 1620 if g.act == "ai" and g.n == 0 else 1540


def sound(j, x):
    import numpy as np
    put, fx, mus, at, shot, act = x.put, x.fx, x.mus, x.at, x.shot, x.act
    pay = at("reveal", 8, .85) - .05
    lv = {"hint": (.6, .6, 0, .5), "reveal": (1, 1, 1, 1), "sun": (.8, 1, 1, .8), "ai": (1, 1, 1, .9), "loop": (1, 1, 1, .8)}
    x.groove(lambda t, a: lv.get(a, (0, 0, 0, 0)), mute=[(pay - .5, pay)])
    x.cuts()
    d = j["total"]
    q = np.arange(int(d * 44100)) / 44100
    put(fx, 0, .7 * x.noise(d, 80, 500) * (.8 + .2 * np.sin(q * .9)) + .25 * x.noise(d, 1500, 6000) * (.5 + .5 * np.sin(q * 17) ** 2), .05)      # street and a simmering pan
    clink = lambda f: sum(a * x.bell(f * r, .35) for r, a in ((1, 1), (2.32, .5), (4.25, .25)))
    for k, t0 in enumerate((.12, .30, 1.0)):
        put(fx, t0, clink(2300 + 260 * k), .07)
    put(fx, 0, x.boom(), .75)
    put(mus, 0, x.pad((174.61, 261.63, 349.23), shot("hook", 1) + .6), .14)
    put(fx, shot("hook", 1), x.boom(.6), .45)
    put(fx, at("hook", 6, .55), x.bell(311, .6) + x.bell(329.6, .6), .10)
    x.countdown(shot("hook", 2), act["hook"][1], 5)
    put(fx, at("hint", 3, .6), x.pop(520), .2)
    put(fx, at("hint", 3, .6), x.bell(783.99, .8), .05)
    for m in range(4):
        put(fx, shot("reveal", 0) + .25 + m * .18, x.pop(380 + 60 * m), .28)
    x.payoff(pay)
    s, e = act["sun"]
    put(fx, s + .35, x.whoosh(e - s - .7, True, 200, 1600), .12)
    for k in range(6):
        put(fx, s + .4 + k * (e - s - .8) / 6, x.blip(660 * 2 ** (k * 2 / 12)), .09)
    s = shot("ai", 0)
    put(fx, s + .05, x.noise(.05, 1500, 9000) * np.hanning(int(.05 * 44100)), .5)            # shutter
    put(fx, s + .13, x.noise(.05, 1000, 7000) * np.hanning(int(.05 * 44100)), .4)
    put(fx, at("ai", 4, .35), x.bass(82.4, .35) + x.bass(87.3, .35), .2)
    put(fx, at("ai", 11, .8), x.bell(783.99, .8), .09)
    put(fx, j["total"] - 1.0, x.riser(1.0, 220, 880), .13)
