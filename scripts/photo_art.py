"""Printed family photos for the photo grouping reel (Pillow + numpy). Nobody in them is real: bodies are
painted shapes, every face is pixelated, and the places behind them are free CC0 panoramas."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

G = "/usr/share/fonts/truetype/google-fonts/"
INK, RED, GREEN = (28, 44, 128), (196, 38, 34), (22, 112, 62)
PW, PH = 900, 1200                                  # the picture; the print adds a white border
WHO = {                                             # skin, hair, hair style, extras
    "mummy": dict(skin=(186, 128, 92), hair=(34, 26, 26), style="bun", bindi=True, w=1.0),
    "papa": dict(skin=(164, 110, 78), hair=(52, 48, 48), style="short", tash=True, specs=True, w=1.22),
    "dadi": dict(skin=(196, 142, 106), hair=(206, 204, 200), style="bun", specs=True, w=.98),
    "maasi": dict(skin=(198, 146, 110), hair=(58, 36, 26), style="bun", bindi=True, w=1.06),
    "bhai": dict(skin=(172, 118, 84), hair=(20, 17, 18), style="short", w=1.10),
}
NUMS = {"mummy": (.21, .83, .47, .65), "papa": (.90, .12, .33, .08), "dadi": (.55, .40, .95, .27), "bhai": (.07, .58, .16, .91), "maasi": (.62, .18, .71, .09)}


def font(name, s):
    return ImageFont.truetype(G + name + ".ttf", s)


def read_hdr(path):
    """Radiance .hdr to a float array (new-style run length encoding)."""
    b = open(path, "rb").read()
    i = b.index(b"\n\n") + 2
    j = b.index(b"\n", i)
    h, w = int(b[i:j].split()[1]), int(b[i:j].split()[3])
    d, p = np.frombuffer(b, np.uint8), j + 1
    out = np.zeros((h, 4, w), np.uint8)
    for y in range(h):
        p += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(d[p])
                if n > 128:
                    out[y, c, x:x + n - 128] = d[p + 1]
                    x += n - 128
                    p += 2
                else:
                    out[y, c, x:x + n] = d[p + 1:p + 1 + n]
                    x += n
                    p += 1 + n
    e = out[:, 3].astype(np.float32)
    return np.transpose(out[:, :3], (0, 2, 1)).astype(np.float32) * np.exp2(e - 136)[..., None]


PANO = {}


def backdrop(path, yaw, seed, blur=9):
    """A camera view cut out of a panorama, a little out of focus, like the background of a portrait."""
    if path:
        if path not in PANO:
            PANO[path] = read_hdr(path)
        a = PANO[path]
        h, w = a.shape[:2]
        ny, nx = PH // 3, PW // 3
        u, v = np.meshgrid((np.arange(nx) + .5) / nx - .5, .5 - (np.arange(ny) + .5) / ny)
        fx = 2 * math.tan(math.radians(27))
        x, y, z = u * fx, v * fx * PH / PW + .03, np.ones_like(u)
        lon = np.arctan2(x, z) + yaw
        lat = np.arctan2(y, np.hypot(x, z))
        im = a[np.clip(((.5 - lat / math.pi) * h).astype(int), 0, h - 1), (((lon / (2 * math.pi)) % 1) * w).astype(int) % w]
        im = im / (np.percentile(im.mean(2), 72) + 1e-6) * .62
        im = np.clip(im * (2.51 * im + .03) / (im * (2.43 * im + .59) + .14), 0, 1) ** (1 / 2.2)
        return Image.fromarray((im * 255).astype(np.uint8)).resize((PW, PH), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))
    r = random.Random(seed)                          # offline preview only
    c = r.choice([((120, 160, 190), (70, 110, 60)), ((200, 170, 130), (110, 70, 50)), ((150, 190, 220), (190, 170, 130))])
    im = Image.new("RGB", (PW, PH), c[0])
    d = ImageDraw.Draw(im)
    d.rectangle([0, PH * .55, PW, PH], fill=c[1])
    for _ in range(60):
        x, y, q = r.randrange(PW), r.randrange(int(PH * .8)), r.randrange(20, 90)
        k = r.uniform(.7, 1.35)
        d.ellipse([x - q, y - q, x + q, y + q], fill=tuple(min(255, int(v * k)) for v in r.choice(c)))
    return im.filter(ImageFilter.GaussianBlur(26))


def spline(pts, n=14):
    out, m = [], len(pts)
    for i in range(m):
        p = [np.array(pts[(i + k) % m], float) for k in (-1, 0, 1, 2)]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3)))
    return out


def fblur(a, s):
    """Gaussian blur of a float array (FFT, mirrored edges)."""
    k = int(3 * s)
    b = np.pad(a, k, mode="reflect")
    fy, fx = np.fft.fftfreq(b.shape[0])[:, None], np.fft.rfftfreq(b.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(b) * np.exp(-2 * (math.pi * s) ** 2 * (fy ** 2 + fx ** 2)), b.shape)[k:-k, k:-k].astype(np.float32)


def shade(mask, col, seed, folds, light, arms=None):
    """Cloth lit as a surface: body volume, creases and weave become a height map, and light falls on it."""
    r = np.random.default_rng(seed)
    q = 3
    h, w = PH // q, PW // q
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) * q
    m = np.asarray(mask.resize((w, h), Image.BOX), np.float32) / 255
    H = 150 * fblur(m, 26) + 60 * fblur(m, 8)
    warp = fblur(r.standard_normal((h, w)).astype(np.float32), 22)
    warp /= np.abs(warp).max()
    for ang, freq, amp in folds:
        u = x * math.cos(ang) + y * math.sin(ang) + 120 * warp
        v = fblur(r.standard_normal((h, w)).astype(np.float32), 16)
        v = np.clip(v / np.abs(v).max() * 1.6 + .45, 0, 1)                     # creases come and go
        s = np.sin(u * freq + r.uniform(0, 6))
        H += amp * 130 * v * np.sign(s) * np.abs(s) ** .55
    for n, s in ((5, 1.0), (3, .5)):                                          # crumple
        z = fblur(r.standard_normal((h, w)).astype(np.float32), n * 2.4)
        H += s * 2.2 * (1 - np.abs(z / z.std()))
    for ax in arms or ():                                                      # sleeve against the chest
        H -= 20 * np.exp(-((x - ax - .05 * (y - PH * .62) * np.sign(ax - PW / 2)) / 15) ** 2) * np.clip((y - PH * .70) / 110, 0, 1)
    gy, gx = np.gradient(H, q)
    n = np.stack([-gx, -gy, np.full_like(gx, 1.0)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    L = np.array([light * 1.15, -.75, .75], np.float32)
    L /= np.linalg.norm(L)
    lam = np.clip((n * L).sum(-1), 0, 1)
    ao = np.clip(1 + (H - fblur(H, 9)) * .035, .45, 1.15)
    k = (.20 + .98 * lam) * ao
    k = np.asarray(Image.fromarray(k.astype(np.float32)).resize((PW, PH), Image.BICUBIC))
    k = k + r.normal(0, .022, (PH, PW)) + .012 * np.sin(np.mgrid[0:PH, 0:PW][0] * 1.9)
    a = (np.array(col, np.float32) / 255) ** 2.0 * np.clip(k, 0, 1.5)[..., None] ** 1.5 * 1.35 + .035 * np.clip(k - .9, 0, 1)[..., None]
    return Image.fromarray((np.clip(a, 0, 1) ** .5 * 255).astype(np.uint8))


def portrait(who, cloth=(150, 30, 50), seed=0, bg=None, yaw=0.0, warm=1.0, cx=.5, size=1.0, mosaic=True):
    """One snapshot, head and shoulders, face pixelated."""
    p, r = WHO[who], random.Random(seed)
    im = backdrop(bg, yaw, seed)
    light = r.choice((-1, 1)) * .55
    X, s = PW * cx, size * 1.0
    hy, hw, hh = PH * .405, 148 * s, 192 * s                                   # head
    tilt = r.uniform(-9, 9)
    sh, top = 345 * s * p["w"], hy + 262 * s                                   # shoulders
    layer = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))

    def blob(pts, col, blur=1.6, tex=None):
        m = Image.new("L", (PW, PH), 0)
        ImageDraw.Draw(m).polygon([tuple(q) for q in pts], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(blur))
        layer.paste(tex if tex else Image.new("RGB", (PW, PH), col), (0, 0), m)
        return m
    ell = lambda x, y, a, b, n=60: [(x + a * math.cos(q * 2 * math.pi / n), y + b * math.sin(q * 2 * math.pi / n)) for q in range(n)]
    dark = lambda c, k: tuple(int(v * k) for v in c)
    if p["style"] == "bun":
        blob(ell(X - light * 80 * s, hy - 120 * s, 92 * s, 82 * s), p["hair"], 4)
        blob(ell(X, hy - 20 * s, hw * 1.16, hh * 1.02), p["hair"], 4)
    # neck
    skin = Image.fromarray((np.clip(np.array(p["skin"], np.float32)[None, None] * (1 + light * (np.mgrid[0:PH, 0:PW][1].astype(np.float32)[..., None] / PW - cx) * 1.5), 0, 255)).astype(np.uint8))
    blob([(X - 66 * s, hy + 90 * s), (X + 66 * s, hy + 90 * s), (X + 92 * s, top + 60 * s), (X, top + 150 * s), (X - 92 * s, top + 60 * s)], None, 5, Image.eval(skin, lambda v: int(v * .78)))
    # body
    body = spline([(X - 84 * s, top - 10 * s), (X, top + 42 * s), (X + 84 * s, top - 10 * s), (X + sh * .50, top + 36 * s), (X + sh * .86, top + 92 * s), (X + sh * .99, top + 215 * s), (X + sh * 1.02, PH + 200), (X - sh * 1.02, PH + 200), (X - sh * .99, top + 215 * s), (X - sh * .86, top + 92 * s), (X - sh * .50, top + 36 * s)])
    arms = (X - sh * .66, X + sh * .66)
    bm = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(bm).polygon(body, fill=255)
    if p["style"] == "bun":                                                    # blouse, then the saree over one shoulder
        bl = dark(cloth, .55) if seed % 2 else (190, 150, 70)
        blob(body, None, 2, shade(bm, bl, seed, [(1.2, .030, .05)], light, arms))
        k = -1 if light > 0 else 1
        dr = spline([(X + k * 92 * s, top + 4 * s), (X + k * sh * .74, top + 66 * s), (X + k * sh * .70, top + 260 * s), (X + k * sh * .55, PH + 160), (X - k * sh * 1.15, PH + 160), (X - k * sh * 1.04, top + 330 * s), (X - k * 60 * s, top + 190 * s)])
        dm = Image.new("L", (PW, PH), 0)
        ImageDraw.Draw(dm).polygon(dr, fill=255)
        tex = shade(dm, cloth, seed + 5, [(.5 * k + 1.0, .060, .10), (.5 * k + 1.12, .024, .13)], light)
        td = ImageDraw.Draw(tex, "RGBA")
        for q in range(260):                                                   # small woven buttis
            x, y = r.randrange(PW), r.randrange(int(top), PH)
            td.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(206, 170, 96, 150))
        blob(dr, None, 1.6, tex)
        edge = [(X + k * 92 * s, top + 4 * s), (X + k * 20 * s, top + 110 * s), (X - k * 60 * s, top + 190 * s), (X - k * sh * .6, top + 262 * s), (X - k * sh * 1.05, top + 330 * s)]
        ly = ImageDraw.Draw(layer)
        sp = spline(edge)[:len(edge) * 14 - 28]
        ly.line(sp, fill=(206, 164, 78, 255), width=int(34 * s), joint="curve")
        ly.line(sp, fill=(120, 70, 30, 255), width=4)
    else:                                                                      # shirt with a collar and buttons
        tex = shade(bm, cloth, seed, [(1.15, .026, .085), (2.05, .019, .085)], light, arms)
        if seed % 3 == 0:
            td = ImageDraw.Draw(tex, "RGBA")
            for q in range(0, PW, 46):
                td.line([(q, 0), (q, PH)], fill=(255, 255, 255, 46), width=8)
            for q in range(0, PH, 46):
                td.line([(0, q), (PW, q)], fill=(10, 10, 40, 46), width=8)
        blob(body, None, 2, tex)
        for k in (-1, 1):
            blob([(X + k * 84 * s, top - 26 * s), (X + k * 6, top + 64 * s), (X + k * 74 * s, top + 128 * s), (X + k * 134 * s, top + 24 * s)], dark(cloth, 1.16), 2)
        ly = ImageDraw.Draw(layer)
        ly.line([(X, top + 70 * s), (X + 4, PH)], fill=(*dark(cloth, .62), 255), width=5)
        for q in range(4):
            y = top + (120 + q * 120) * s
            ly.ellipse([X - 8, y - 8, X + 8, y + 8], fill=(236, 232, 220, 255))
    # head (everything here is pixelated later)
    face = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    fm = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(fm).polygon(spline([(X, hy - hh), (X + hw * .86, hy - hh * .5), (X + hw, hy), (X + hw * .74, hy + hh * .62), (X, hy + hh), (X - hw * .74, hy + hh * .62), (X - hw, hy), (X - hw * .86, hy - hh * .5)]), fill=255)
    face.paste(Image.eval(skin, lambda v: min(255, int(v * 1.08))), (0, 0), fm.filter(ImageFilter.GaussianBlur(2)))
    fd = ImageDraw.Draw(face)
    fd.polygon(spline([(X - hw * 1.08, hy - hh * .05), (X - hw * .98, hy - hh * .75), (X, hy - hh * 1.14), (X + hw * .98, hy - hh * .75), (X + hw * 1.08, hy - hh * .05), (X + hw * .80, hy - hh * .46), (X, hy - hh * .70), (X - hw * .80, hy - hh * .46)]), fill=(*p["hair"], 255))
    for k in (-1, 1):
        fd.ellipse([X + k * 62 * s - 32, hy - 26, X + k * 62 * s + 32, hy + 14], fill=(36, 22, 20, 255))
        fd.line([(X + k * 28 * s, hy - 58), (X + k * 100 * s, hy - 54)], fill=(*dark(p["hair"], .8 if who != "dadi" else .6), 255), width=18)
        if p.get("specs"):
            fd.rounded_rectangle([X + k * 62 * s - 56, hy - 42, X + k * 62 * s + 56, hy + 36], 22, outline=(24, 20, 24, 255), width=12)
    fd.polygon([(X - 24, hy + 62), (X + 24, hy + 62), (X, hy - 10)], fill=(*dark(p["skin"], .82), 255))
    fd.ellipse([X - 52, hy + 92, X + 52, hy + 126], fill=(146, 58, 56, 255))
    if p.get("tash"):
        fd.rounded_rectangle([X - 78, hy + 66, X + 78, hy + 96], 14, fill=(40, 34, 34, 255))
    if p.get("bindi"):
        fd.ellipse([X - 20, hy - 104, X + 20, hy - 64], fill=(206, 20, 32, 255))
    face = face.rotate(tilt, resample=Image.BICUBIC, center=(X, hy + hh))
    layer.alpha_composite(face)
    im.paste(layer, (0, 0), layer.filter(ImageFilter.GaussianBlur(1.4)))
    im = im.filter(ImageFilter.GaussianBlur(2.0))
    box = tuple(int(v) for v in (X - hw * 1.42, hy - hh * 1.30, X + hw * 1.42, hy + hh * 1.20))
    if mosaic:
        f = im.crop(box)
        n = 9
        m = int(round(n * f.size[1] / f.size[0]))
        im.paste(f.resize((n, m), Image.BOX).resize(f.size, Image.NEAREST), box[:2])
    a = np.asarray(im, np.float32) / 255                                       # printed snapshot look
    y, x = np.mgrid[0:PH, 0:PW].astype(np.float32)
    a *= (1 - .30 * (((x / PW - .5) ** 2 + (y / PH - .5) ** 2) / .5) ** 1.2)[..., None]
    a = a ** np.array([.94 / warm, .99, 1.07 * warm])[None, None]
    a = .035 + .93 * a + np.random.default_rng(seed).normal(0, .014, (PH, PW, 1))
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), tuple(v / q for v, q in zip(box, (PW, PH, PW, PH)))


def printed(im, border=48):
    out = Image.new("RGB", (PW + 2 * border, PH + 2 * border + 40), (244, 241, 233))
    out.paste(im, (border, border))
    return out


CLOTHS = {"mummy": [(158, 24, 48), (22, 92, 84), (196, 120, 24), (84, 36, 110), (30, 64, 130), (186, 70, 96)],
          "papa": [(66, 92, 138), (206, 202, 190), (96, 110, 88), (132, 84, 64)],
          "dadi": [(222, 214, 200), (136, 160, 168), (190, 160, 176)],
          "maasi": [(164, 26, 46)],
          "bhai": [(34, 120, 140), (196, 74, 50), (60, 60, 70), (212, 176, 70)]}


def setup(who, k):
    """Fixed choices for photo number k of a person: seed, view direction, warmth, place in the frame, size."""
    seed = sorted(WHO).index(who) * 31 + k * 7 + 3
    r = random.Random(seed)
    return seed, r.uniform(0, 6.28), r.uniform(.92, 1.12), r.uniform(.44, .56), r.uniform(.90, 1.10)


def face(who, k):
    """Middle and half width of the face on the print: x right, y up, from the middle of the paper, in paper widths."""
    _, _, _, cx, size = setup(who, k)
    w = PW + 96
    return (PW * (cx - .5)) / w, (PH / 2 + 68 - 48 - PH * .405) / w, 148 * size * 1.42 / w


def snapshot(who, k, panos=()):
    """Photo number k of a person: other clothes, other place, other light each time."""
    seed, yaw, warm, cx, size = setup(who, k)
    bg = panos[(seed * 5 + k) % len(panos)] if panos else None
    return portrait(who, CLOTHS[who][k % len(CLOTHS[who])], seed, bg, yaw, warm, cx, size)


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
