"""Flat artwork for the gift card reel: price tags, the card and the notebook pages (Pillow only)."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

G = "/usr/share/fonts/truetype/google-fonts/"
INK, RED, GREEN = (28, 44, 128), (196, 38, 34), (22, 112, 62)
ITEMS = [(120, "katori"), (280, "haathi"), (350, "ghadi"), (180, "stand"), (220, "jug"), (410, "ghoda")]


def font(name, s):
    return ImageFont.truetype(G + name + ".ttf", s)


def paper(size, col, seed=1, amt=5):
    im = Image.new("RGB", size, col)
    n = Image.effect_noise((size[0] // 2, size[1] // 2), 26).resize(size).filter(ImageFilter.GaussianBlur(1.2))
    return Image.blend(im, Image.merge("RGB", [n] * 3), amt / 100)


def tag(price, seed=0):
    """Handwritten shelf price tag."""
    im = paper((880, 520), (246, 236, 208))
    d = ImageDraw.Draw(im)
    d.rectangle([22, 22, 858, 498], outline=(176, 52, 40), width=9)
    f = font("Kalam-Bold", 276)
    s = f"₹{price}"
    t = Image.new("RGBA", (880, 520), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((440, 268), s, font=f, fill=(26, 24, 30, 255), anchor="mm")
    t = t.rotate(random.Random(seed).uniform(-2.5, 2.5), resample=Image.BICUBIC)
    im.paste(t, (0, 0), t)
    return im


def gift_card():
    """Invented gift card, no shop name."""
    W, H = 1400, 880
    im = Image.new("RGB", (W, H))
    a, b = (142, 18, 44), (214, 64, 46)
    d = ImageDraw.Draw(im)
    for x in range(W):
        k = x / W
        d.line([(x, 0), (x, H)], fill=tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)))
    gold, r = (246, 206, 120), random.Random(4)
    for _ in range(70):
        x, y, q = r.randrange(W), r.randrange(H), r.choice((5, 7, 11))
        d.ellipse([x - q, y - q, x + q, y + q], fill=(226, 150, 92))
    d.rectangle([1040, 0, 1130, H], fill=gold)
    d.rectangle([0, 190, W, 268], fill=gold)
    for s in (-1, 1):                                     # bow
        d.polygon([(1085, 229), (1085 + s * 190, 110), (1085 + s * 205, 340)], fill=(255, 224, 150))
        d.polygon([(1085, 229), (1085 + s * 120, 170), (1085 + s * 128, 292)], fill=(214, 166, 84))
    d.ellipse([1040, 184, 1130, 274], fill=(255, 232, 170))
    d.text((80, 330), "GIFT CARD", font=font("Poppins-Bold", 118), fill=(255, 244, 222))
    d.text((72, 470), "₹500", font=font("Poppins-Bold", 300), fill=(255, 255, 255))
    return im


def page(w=1184, h=1680):
    im = paper((w, h), (250, 248, 240), 2, 4)
    d = ImageDraw.Draw(im)
    for y in range(230, h - 40, 104):
        d.line([(0, y), (w, y)], fill=(168, 190, 220), width=3)
    d.line([(150, 0), (150, h)], fill=(226, 130, 130), width=4)
    return im


def hand(layer, x, y, s, f, col, seed):
    """Write a string letter by letter with small changes in tilt, height, size and ink."""
    r = random.Random(seed)
    for ch in s:
        w = f.getlength(ch)
        if ch != " ":
            B = int(f.size * 2)
            t = Image.new("RGBA", (B, B), (0, 0, 0, 0))
            c = tuple(int(v * r.uniform(.82, 1.22)) for v in col)
            ImageDraw.Draw(t).text((B / 2 - w / 2, B * .66), ch, font=f, fill=(*c, r.randint(214, 255)), anchor="ls")
            k = r.uniform(.94, 1.06)
            t = t.rotate(r.uniform(-4.5, 4.5), resample=Image.BICUBIC, center=(B / 2, B * .5)).resize((int(B * k), int(B * k)), Image.LANCZOS)
            layer.alpha_composite(t, (max(0, int(x + w / 2 - B * k / 2)), max(0, int(y - B * .66 * k + r.uniform(-5, 5)))))
        x += w * r.uniform(.97, 1.05)


def reveal(layer, x0, x1, k):
    """Show handwriting from left to right, like ink being put down."""
    if k >= 1:
        return layer
    m = Image.new("L", layer.size, 0)
    ImageDraw.Draw(m).rectangle([0, 0, x0 + (x1 - x0) * max(0, k), layer.size[1]], fill=255)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.paste(layer, (0, 0), m)
    return out


def list_page(n=0, k=1.0, ring=0.0):
    """Prices seen so far: n full rows, then row n written up to k; ring circles 280."""
    im = page()
    W, H = im.size
    d = ImageDraw.Draw(im)
    d.text((190, 212), "Dekhe hue daam", font=font("Kalam-Bold", 112), fill=INK, anchor="ls")
    f = font("Kalam-Bold", 158)
    g = font("Kalam-Regular", 96)
    for i, (p, name) in enumerate(ITEMS[:n + (1 if k > 0 else 0)]):
        y = 438 + i * 208 - 4
        la = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        q = ImageDraw.Draw(la)
        hand(la, 210, y, f"₹{p}", f, INK, i * 7 + 1)
        hand(la, 690, y, name, g, (70, 84, 150), i * 7 + 2)
        la = reveal(la, 200, 980, k if i == n else 1)
        im.paste(la, (0, 0), la)
    if ring > 0:
        y = 438 + 208 - 58
        pts, n = [], 150                                  # one quick, uneven stroke whose ends overlap
        for k2 in range(int(n * min(1, ring)) + 1):
            a = 3.6 + k2 / n * 7.05
            g2 = 1 + .055 * math.sin(a * 1.7 + 1) + .05 * (k2 / n)
            pts.append((420 + 246 * g2 * math.cos(a), y - 4 + 97 * g2 * math.sin(a) + 7 * math.sin(a * .5)))
        q = ImageDraw.Draw(im)
        for k2, (a, b) in enumerate(zip(pts, pts[1:])):
            w = 9 + 3 * math.sin(k2 * .09)
            q.line([a, b], fill=RED, width=int(w))
            q.ellipse([b[0] - w / 2, b[1] - w / 2, b[0] + w / 2, b[1] + w / 2], fill=RED)
    return im


CODE = ["dekha = {}", "for i, d in enumerate(daam):", "    if 500 - d in dekha:", "        return dekha[500 - d], i", "    dekha[d] = i"]


def code_page(k=1.0):
    im = page()
    W, H = im.size
    d = ImageDraw.Draw(im)
    d.text((190, 212), "Python mein", font=font("Kalam-Bold", 112), fill=INK, anchor="ls")
    f = font("Kalam-Bold", 73)
    for i, s in enumerate(CODE):
        q = k * len(CODE) - i
        if q <= 0:
            continue
        la = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ind = (len(s) - len(s.lstrip())) * 20
        hand(la, 178 + ind, 438 + i * 104 - 6, s.strip(), f, RED if i == 2 else INK, 40 + i)
        la = reveal(la, 170, 1160, q)
        im.paste(la, (0, 0), la)
    return im


if __name__ == "__main__":
    s = Image.new("RGB", (3 * 1184, 1680 + 900), (120, 120, 120))
    for i, p in enumerate((list_page(0, .6), list_page(5, 0, 1), code_page())):
        s.paste(p, (i * 1184, 0))
    s.paste(tag(280), (20, 1700)); s.paste(gift_card(), (950, 1690))
    s.resize((s.width // 3, s.height // 3)).save("/tmp/o/art.png")
