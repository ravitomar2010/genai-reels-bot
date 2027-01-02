"""Finish and graphics of the photo grouping reel: face brackets and links tracked to the prints,
a 3 second challenge, few large words, big word-by-word captions. Pillow only."""
import math

from PIL import Image, ImageDraw

import photo_art as art
import photo_shots as S
from overlay_gift import GREEN, INK, J, captions, font, slam, text
from overlay_gift import begin  # noqa: F401
from overlay_food import RED, WHITE, YEL, ease, post

CYAN = (110, 226, 236)


def cam_of(t, i):
    return S.pose(t, J, i)


DOWN = [0]                                            # a re-cut picture sits this much lower


def pt(p, obj, size, cam, W, H):
    """Point of a print (in paper widths from its middle) on the picture."""
    loc, rz, rx, ry = obj
    w = S.world_of((p[0] * S.W * size, p[1] * S.W * size), loc, rz, rx, ry)
    q = S.project(w, cam[0], cam[1], cam[3], W, H)
    return (q[0], q[1] + DOWN[0]) if q else None


def face_box(who, k, obj, size, cam, W, H):
    x, y, r = art.face(who, k)
    c = pt((x, y), obj, size, cam, W, H)
    e = pt((x + r, y), obj, size, cam, W, H)
    if not c or not e:
        return None
    return c[0], c[1], math.hypot(e[0] - c[0], e[1] - c[1])


def brackets(d, x, y, r, col, w=12, k=1.0):
    """Four corners closing in on a face."""
    r = r * (1.12 + .9 * (1 - k))
    q = r * .55
    a = int(255 * min(1, k * 1.6))
    for c, ww in ((INK, w + 10), (col, w)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                X, Y = x + sx * r, y + sy * r * 1.16
                d.line([(X - sx * q, Y), (X, Y), (X, Y - sy * q)], fill=(*c, a), width=int(ww), joint="curve")


def outline(d, obj, size, cam, W, H, col, w=14, k=1.0):
    h = S.H / S.W / 2
    p = [pt(q, obj, size * (1.05 + .25 * (1 - k)), cam, W, H) for q in ((-.5, -h), (.5, -h), (.5, h), (-.5, h))]
    if all(p):
        p.append(p[0]); p.append(p[1])
        d.line(p, fill=(*INK, 230), width=w + 12, joint="curve")
        d.line(p, fill=(*col, 255), width=w, joint="curve")


def badge(d, x, y, s, k, col=YEL, r=58):
    r = r * k
    if r < 8:
        return
    d.ellipse([x - r, y - r, x + r, y + r], fill=(*INK, 255))
    d.ellipse([x - r + 6, y - r + 6, x + r - 6, y + r - 6], fill=(*col, 255))
    text(d, (x, y - 2), s, font(max(8, int(76 * k))), INK, sw=0)


def two(d, W, a, b, t, ta, tb, ca=WHITE, cb=YEL, sa=116, sb=132, ya=325, yb=478):
    z = slam(t, ta, sa, 1.3)
    if z:
        text(d, (W / 2, ya), a, font(z), ca, sw=14)
    z = slam(t, tb, sb, 1.3)
    if z and b:
        text(d, (W / 2, yb), b, font(z), cb, sw=15)


def sparks(d, W, x0, y0, dt, n=26):
    for q in range(n):
        a, v = q * 2.399, 430 + 300 * ((q * 37) % 10) / 10
        e = 1 - math.exp(-dt * 3)
        x, y = x0 + math.cos(a) * v * e, y0 + math.sin(a) * v * .8 * e + 480 * dt * dt
        r = (8 + 9 * ((q * 7) % 5) / 4) * max(0, 1 - dt / 1.2)
        if r > 1:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 120, 235))


def compose(fr, t, st, size):
    W, H = size
    i = S.shot_of(t, J)
    act, n, s = i["act"], S.nth(i["k"]), i["start"]
    dt = t - s
    at = lambda w, q=.5: S.cue(J, act, w, q)
    im = post(fr).resize((W, H), Image.LANCZOS)
    pay = act == "flip" and n == 3
    punch = (.09 if pay else .045) * math.exp(-dt * (8 if pay else 11)) if t > .1 else 0
    if punch > .002:
        z = 1 + punch
        w, h = W / z, H / z
        im = im.resize((W, H), Image.BICUBIC, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))
    sh = Image.new("L", (1, H), 0)
    for y in range(H):
        sh.putpixel((0, y), int(135 * max(0, 1 - y / 600) ** 1.1 if y < 600 else 150 * max(0, (y - 1180) / 740) if y > 1180 else 0))
    im = Image.composite(Image.new("RGB", (W, H), (4, 6, 12)), im, sh.resize((W, H)))
    d = ImageDraw.Draw(im, "RGBA")
    cam = cam_of(t, i)
    DOWN[0] = 90 if (act, n) in (("test", 1), ("test", 2), ("flip", 2)) else 0
    k = lambda a, dur=.22: ease((t - a) / dur)
    if act == "hook":
        boxes = [(w, q, ((x, y, z), rz, rx, ry)) for w, q, x, y, z, rz, rx, ry in S.HEAP[-10:] if w == "mummy" and (w, q) not in S.QUAD]
        if n < 2:
            b = face_box(*S.HERO, boxes[-1][2], 1, cam, W, H)
            a = -.2 if n == 0 else -9
            if b and t > a:
                brackets(d, *b, GREEN if t > at(8, .5) else WHITE, 14, k(a, .45))
            if t < at(8, .5):
                two(d, W, "PHONE KO MUMMY", "KAISE MILI?", t, -1, -1, sa=122, sb=150)
            else:
                text(d, (W / 2, 400), "BINA NAAM BATAYE!", font(slam(t, at(8, .5), 150)), GREEN, sw=17)
        else:
            for m, (w, q, o) in enumerate(reversed(boxes)):
                b = face_box(w, q, o, 1, cam, W, H)
                a = s + .30 + m * .16
                if b and t > a:
                    brackets(d, *b, GREEN, 9, k(a))
            if t < at(13, .9) - .05:
                two(d, W, "HAZAARON PHOTOS", "1 INSAAN", t, s, s + .30 + 2 * .16, sa=122, sb=150)
            else:
                text(d, (W / 2, 390), "KAISE?", font(slam(t, at(13, .9) - .05, 230)), YEL, sw=18)
    elif act == "test":
        for m in range(4):
            o = S.quad(m, t, J)
            p = pt((-.5 + .09, S.H / S.W / 2 - .09), o, 1, cam, W, H)
            z = k(J["tl"][1][0] + .15 + m * .12, .2)
            if p and z > 0:
                badge(d, *p, str(m + 1), z)
        if n == 0:
            two(d, W, "3 SECOND", "CHALLENGE", t, s, s + .25, YEL, WHITE, 190, 130)
        elif n == 1:
            two(d, W, "KAUNSI 2 PHOTO", "EK HI INSAAN?", t, s, at(6, .4), sa=124, sb=138)
        else:
            e = J["tl"][2][0]
            left = e - t
            cx, cy, r = W / 2, 342, 112
            if left > 3.02:
                two(d, W, "TIME SHURU!", "", t, s, 0, YEL, sa=170, ya=380)
            else:
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*INK, 228))
                col = GREEN if left > 2 else YEL if left > 1 else RED
                d.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], -90, -90 + 360 * max(0, left / 3), fill=(*col, 255), width=18)
                beat = math.exp(-((3 - left) % 1) * 9)
                text(d, (cx, cy - 4), str(max(1, math.ceil(left))), font(int(128 * (1 + .28 * beat))), WHITE, sw=0)
                if left < 1.7:
                    text(d, (W / 2, 508), "HINT: KAPDE MAT DEKHO", font(62), WHITE, sw=12)
    elif act == "flip":
        q = [S.quad(m, t, J) for m in range(4)]
        if n == 0:
            b = face_box(*S.QUAD[0], q[0], 1, cam, W, H)
            if b:
                brackets(d, *b, CYAN, 14, k(s + .15, .3))
                for m in range(25):                                            # measuring points run over the face
                    a = s + .45 + m * .03
                    if t > a:
                        x = b[0] + (m % 5 - 2) * b[2] * .36
                        y = b[1] + (m // 5 - 2) * b[2] * .40
                        r = 9 * min(1, (t - a) * 9)
                        d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill=(*INK, 200))
                        d.ellipse([x - r, y - r, x + r, y + r], fill=(*CYAN, 255))
            two(d, W, "JAWAAB", "NUMBERS MEIN HAI", t, s, s + .2, YEL, WHITE, sa=170, sb=116) if t < at(2, .2) else two(d, W, "CHEHRA", "", t, at(2, .2), 0, sa=170, ya=390)
        elif n == 1:
            two(d, W, "CHEHRA", "= NUMBERS", t, -1, at(4, .25), sa=130, sb=160)
        elif n == 2:
            for m, w in ((0, 11), (3, 13)):
                if t > at(w, .6) - .05:
                    outline(d, q[m], 1, cam, W, H, GREEN, 15, k(at(w, .6) - .05))
            if t > at(15, .75) - .05:
                two(d, W, "1 AUR 4", "LAGBHAG SAME!", t, -1, at(15, .75) - .05, cb=GREEN, sa=130, sb=132)
            elif t > at(11, .6) - .05:
                two(d, W, "1" if t < at(13, .68) - .05 else "1 AUR 4", "", t, at(11, .6) - .05 if t < at(13, .68) - .05 else at(13, .68) - .05, 0, sa=130)
            else:
                two(d, W, "SABOOT DEKHO", "", t, s, 0, sa=128, ya=390)
        else:
            if t > at(18, .9) - .05:
                for m in (0, 3):
                    outline(d, q[m], 1, cam, W, H, GREEN, 15)
                sparks(d, W, W / 2, 900, t - at(18, .9) + .05)
            two(d, W, "KAPDE ALAG", "INSAAN WAHI!", t, s, at(18, .9) - .05, cb=GREEN, sa=140, sb=150)
    elif act in ("map", "pile"):
        o = [S.mapped(m, t, J) for m in range(9)]
        mv, pl = S.moves(t, J)
        c = lambda m: pt((0, -.42), o[m], S.MK, cam, W, H)
        if act == "map":
            kind = lambda w: [m for m, v in enumerate(S.MAP) if v[0] == w]
            for w in ("mummy", "papa", "dadi"):
                g = kind(w)
                u = min(mv[m] for m in g)
                if u > .92:
                    ring = [0, 1, 3, 2] if len(g) == 4 else list(range(len(g)))
                    pts = [c(g[q]) for q in ring]
                    if all(pts):
                        for a, b in zip(pts, pts[1:] + (pts[:1] if len(g) > 2 else [])):
                            d.line([a, b], fill=(*INK, 200), width=18)
                            d.line([a, b], fill=(*GREEN, 255), width=9)
                        for p in pts:
                            d.ellipse([p[0] - 17, p[1] - 17, p[0] + 17, p[1] + 17], fill=(*GREEN, 255), outline=(*INK, 255), width=5)
            if n == 1:
                z = k(at(7, .6), .4)
                pr = lambda w: S.project((*S.CENTRE[w], .004), cam[0], cam[1], cam[3], W, H)
                for a, b in (("mummy", "papa"), ("papa", "dadi"), ("dadi", "mummy")):
                    p, q = pr(a), pr(b)
                    if p and q and z > 0:
                        g = lambda u, v, c: (u[0] + (v[0] - u[0]) * c, u[1] + (v[1] - u[1]) * c)
                        p, q = g(p, q, .30), g(p, q, .70)                        # only the gap between two groups
                        m = int(14 * z)
                        for v in range(m):
                            f = lambda x: (p[0] + (q[0] - p[0]) * x, p[1] + (q[1] - p[1]) * x)
                            d.line([f(v / 14), f((v + .55) / 14)], fill=(*INK, 210), width=22)
                            d.line([f(v / 14), f((v + .55) / 14)], fill=(*RED, 255), width=12)
                two(d, W, "ALAG INSAAN", "NUMBERS DUR", t, s, at(10, .9) - .1, cb=RED, sa=128, sb=132)
            else:
                two(d, W, "SAME INSAAN", "NUMBERS PAAS", t, s, at(4, .45) - .05, cb=GREEN, sa=128, sb=132)
        elif n == 0:
            two(d, W, "PAAS WALE", "1 DHER", t, s, at(4, .4), sa=132, sb=170)
        else:
            two(d, W, "1 DHER", "= 1 INSAAN", t, s, at(8, .75), cb=GREEN, sa=150, sb=150)
            if t > at(8, .75) + .3:
                text(d, (W / 2, 1640), "Kabhi kabhi galti bhi hoti hai", font(60), WHITE, sw=9)
    elif act == "night":
        if n == 0:
            two(d, W, "YEH KAAM", "iPHONE KE ANDAR", t, s, at(4, .3), sa=130, sb=130)
        else:
            two(d, W, "AKSAR RAAT KO", "CHARGING PAR", t, s, at(13, .85), sa=124, sb=132)
    elif act == "loop":
        if n == 0:
            two(d, W, "AUR NAAM?", "AAP LIKHTE HO", t, s, at(3, .25), sa=150, sb=134)
        else:
            two(d, W, "PHONE KO MUMMY", "KAISE MILI?", t, -1 if t > s + .5 else s, -1 if t > s + .5 else s + .08, sa=122, sb=150)
    captions(d, t, W, 1660 if DOWN[0] else 1600 if act == "night" else 1570 if (act == "loop" and n == 0) or (act == "flip" and n == 1) else 1500 if act in ("flip", "map", "pile") or (act == "test" and n in (1, 3)) else 1400)
    d.rectangle([0, 0, W * t / J["total"], 8], fill=(*YEL, 255))
    d.text((60, 190), "Example photos, chehre blur kiye hain", font=font(30, "Poppins-Medium"), fill=(240, 242, 248, 235), anchor="lm", stroke_width=4, stroke_fill=(*INK, 200))
    d.text((W - 60, 190), "AgentWave", font=font(30), fill=(240, 242, 248, 210), anchor="rm", stroke_width=4, stroke_fill=(*INK, 200))
    return im
