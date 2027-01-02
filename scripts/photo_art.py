"""Printed family photos for the photo grouping reel (Pillow + numpy). Nobody in them is real: the figures come
from blender_people.py and every face is pixelated before anything else uses the picture."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import photo_people as P

G = "/usr/share/fonts/truetype/google-fonts/"
INK, RED, GREEN = (28, 44, 128), (196, 38, 34), (22, 112, 62)
PW, PH = 900, 1200                                  # the picture; the print adds a white border
NUMS = {"mummy": (.21, .83, .47, .65), "papa": (.90, .12, .33, .08), "dadi": (.55, .40, .95, .27), "bhai": (.07, .58, .16, .91), "maasi": (.62, .18, .71, .09)}


def font(name, s):
    return ImageFont.truetype(G + name + ".ttf", s)


def develop(who, k):
    """The rendered snapshot, face pixelated, with the look of a printed phone photo."""
    c = P.choice(who, k)
    p = os.path.join(os.environ.get("PHOTO_PEOPLE", "people"), f"{who}{k % len(P.CLOTHS[who])}.png")
    im = Image.open(p).convert("RGB").resize((PW, PH), Image.LANCZOS)
    x, y, r = P.face(who, k)
    x, y, r = x * PW, y * PH, r * PW * 1.08
    box = tuple(int(v) for v in (x - r, y - r * 1.18, x + r, y + r * 1.16))
    im = im.filter(ImageFilter.GaussianBlur(1.1))
    f = im.crop(box)
    n = 11
    m = int(round(n * f.size[1] / f.size[0]))
    im.paste(f.resize((n, m), Image.BOX).resize(f.size, Image.NEAREST), box[:2])
    a = np.asarray(im, np.float32) / 255
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    a *= (1 - .26 * (((xx / PW - .5) ** 2 + (yy / PH - .5) ** 2) / .5) ** 1.2)[..., None]
    w = random.Random(c["seed"]).uniform(.94, 1.10)
    a = a ** np.array([.94 / w, .99, 1.06 * w])[None, None]
    a = np.clip(a, 0, 1)
    a = a * .55 + .45 * a * a * (3 - 2 * a)                                     # a little print contrast
    a = .025 + .96 * a * 1.04 + np.random.default_rng(c["seed"]).normal(0, .012, (PH, PW, 1))
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), tuple(v / q for v, q in zip(box, (PW, PH, PW, PH)))


def printed(im, border=48):
    out = Image.new("RGB", (PW + 2 * border, PH + 2 * border + 40), (244, 241, 233))
    out.paste(im, (border, border))
    return out


CLOTHS = P.CLOTHS
SNAPS = {}


def face(who, k):
    """Middle and half width of the face on the print: x right, y up, from the middle of the paper, in paper widths."""
    x, y, r = P.face(who, k)
    w = PW + 96
    return PW * (x - .5) / w, (PH / 2 + 68 - 48 - PH * y) / w, r * PW / w


def snapshot(who, k):
    k %= len(CLOTHS[who])
    if (who, k) not in SNAPS:
        SNAPS[(who, k)] = develop(who, k)
    return SNAPS[(who, k)]


def numbers(who, k, n):
    """Back of a print: photo number and the numbers made from the face (an example, real lists are far longer)."""
    im = Image.new("RGB", (PW + 96, PH + 136), (238, 231, 214))
    g = Image.effect_noise(im.size, 30).convert("RGB").filter(ImageFilter.GaussianBlur(1))
    im = Image.blend(im, g, .05)
    d = ImageDraw.Draw(im)
    W, H = im.size
    r = random.Random(who + str(k))
    d.ellipse([W / 2 - 82, 60, W / 2 + 82, 224], outline=RED, width=10)
    d.text((W / 2, 148), str(n), font=font("Kalam-Bold", 130), fill=RED, anchor="mm")
    for q, v in enumerate(NUMS[who]):
        v = round(v + (0 if k == 1 else r.choice((-.02, -.01, .01))), 2)
        t = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((W / 2, 130), f"{v:.2f}", font=font("Kalam-Bold", 262), fill=(*INK, 255), anchor="mm")
        t = t.rotate(r.uniform(-1.6, 1.6), resample=Image.BICUBIC)
        im.paste(t, (r.randint(-14, 14), 262 + q * 246), t)
    return im


UIW, UIH = 1060, 2228


def circle(im, src, x, y, r):
    s = src.resize((2 * r, 2 * r), Image.BICUBIC)
    m = Image.new("L", s.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    im.paste(s, (x - r, y - r), m)


HEADS = {}


def head(who, k=0):
    if (who, k) not in HEADS:
        im, b = snapshot(who, k)
        x0, y0, x1, y1 = b[0] * PW, b[1] * PH, b[2] * PW, b[3] * PH
        c, h = (x0 + x1) / 2, (y1 - y0) / 2
        HEADS[(who, k)] = im.crop((int(c - h), int(y0), int(c + h), int(y1)))
    return HEADS[(who, k)]


def screen_groups(p):
    """Invented photo app: faces already grouped, nobody has a name yet."""
    im = Image.new("RGB", (UIW, UIH), (12, 15, 24))
    d = ImageDraw.Draw(im)
    d.text((70, 250), "Chehre", font=font("Poppins-Bold", 124), fill=(245, 246, 250), anchor="ls")
    d.text((72, 350), "Photos group ho rahi hain", font=font("Poppins-Medium", 58), fill=(150, 160, 182), anchor="ls")
    d.rounded_rectangle([70, 410, UIW - 70, 440], 15, fill=(40, 46, 64))
    d.rounded_rectangle([70, 410, 70 + int((UIW - 140) * max(.05, p)), 440], 15, fill=(92, 214, 190))
    for i, (w, n) in enumerate((("mummy", 4), ("papa", 3), ("dadi", 2), ("bhai", 3))):
        y = 660 + i * 380
        k = min(1, max(0, p * 5 - i))
        d.rounded_rectangle([50, y - 165, UIW - 50, y + 165], 56, fill=(24, 29, 43))
        circle(im, head(w), 210, y, 118)
        d.ellipse([92, y - 118, 328, y + 118], outline=(92, 214, 190), width=8)
        for q in range(n):
            if k * n > q:
                s = head(w, (q + 1) % len(CLOTHS[w])).resize((136, 176))
                im.paste(s, (380 + q * 152, y - 128))
        d.text((380, y + 104), "+ Naam jodein", font=font("Poppins-Medium", 50), fill=(118, 170, 255), anchor="lm")
    return im


def screen_name(n, caret=True):
    """The owner types the name, later."""
    im = Image.new("RGB", (UIW, UIH), (12, 15, 24))
    d = ImageDraw.Draw(im)
    circle(im, head("mummy"), UIW // 2, 560, 300)
    d.ellipse([UIW // 2 - 300, 260, UIW // 2 + 300, 860], outline=(92, 214, 190), width=12)
    d.text((UIW / 2, 990), "Yeh kaun hain?", font=font("Poppins-Bold", 96), fill=(245, 246, 250), anchor="mm")
    d.rounded_rectangle([80, 1090, UIW - 80, 1320], 60, fill=(30, 36, 54), outline=(118, 170, 255), width=8)
    s = "Mummy"[:n]
    f = font("Poppins-Bold", 130)
    d.text((140, 1205), s, font=f, fill=(255, 255, 255), anchor="lm")
    if caret:
        x = 146 + d.textlength(s, font=f)
        d.rectangle([x, 1135, x + 9, 1275], fill=(118, 170, 255))
    rows = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
    for a, row in enumerate(rows):
        x0 = (UIW - len(row) * 102) / 2
        for b, ch in enumerate(row):
            hot = n and "mummy"[n - 1] == ch
            d.rounded_rectangle([x0 + b * 102 + 6, 1480 + a * 172, x0 + b * 102 + 96, 1480 + a * 172 + 148], 18, fill=(118, 170, 255) if hot else (48, 54, 74))
            d.text((x0 + b * 102 + 51, 1554 + a * 172), ch, font=font("Poppins-Medium", 66), fill=(240, 242, 248), anchor="mm")
    return im


if __name__ == "__main__":
    import sys
    S = Image.new("RGB", (6 * 340, 2 * 460), (70, 40, 22))
    for i, (w, k) in enumerate([("mummy", 0), ("mummy", 1), ("papa", 0), ("papa", 1), ("dadi", 0), ("bhai", 0), ("mummy", 2), ("mummy", 3), ("papa", 2), ("dadi", 1), ("bhai", 1), ("bhai", 2)]):
        S.paste(printed(snapshot(w, k)[0]).resize((320, 428), Image.LANCZOS), ((i % 6) * 340 + 10, (i // 6) * 460 + 14))
    S.save(sys.argv[1])
