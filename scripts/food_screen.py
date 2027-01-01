"""Phone screens for the food delivery reel, drawn with Pillow. The app is invented (no real brand)."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SZ = (900, 1900)
FB = ["/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf",
      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
FM = ["/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf", "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf",
      "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
TEAL, INK, GREY = (0, 128, 116), (24, 28, 36), (110, 118, 130)


def font(c, s):
    for p in c:
        try:
            return ImageFont.truetype(p, s)
        except OSError:
            pass
    return ImageFont.load_default(s)


def city(size, night=False, seed=4, route=True, prog=0.45, scale=1.0, pre=False):
    W, H = size
    bg, blk, road, rd2 = ((236, 239, 236), (223, 228, 224), (255, 255, 255), (250, 226, 160)) if not night else \
        ((30, 36, 48), (38, 46, 60), (66, 78, 98), (92, 98, 116))
    k = 1500 / max(W, H) * 0 + 1
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    r = random.Random(seed)
    skew = 0.16
    P = lambda u, v: (u * W + (v - .5) * skew * W, v * H - (u - .5) * skew * W)
    us = [-.25, -.08, .1, .24, .42, .6, .74, .92, 1.1, 1.25]
    vs = [-.15, -.02, .09, .2, .33, .43, .56, .68, .8, .92, 1.05, 1.15]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            a, b, c, e = us[i], us[i + 1], vs[j], vs[j + 1]
            park = r.random() < .1
            col = ((196, 226, 190) if not night else (34, 62, 54)) if park else blk
            d.polygon([P(a, c), P(b, c), P(b, e), P(a, e)], fill=col)
            if not park:
                for _ in range(5):
                    x, y = r.uniform(a, b - .04), r.uniform(c, e - .02)
                    q = tuple(max(0, v - (7 if not night else -7)) for v in blk)
                    d.polygon([P(x, y), P(x + .05, y), P(x + .05, y + .025), P(x, y + .025)], fill=q)
    w = max(10, int(W * .022 * scale))
    for u in us:
        d.line([P(u, -.2), P(u, 1.2)], fill=road, width=w)
    for v in vs:
        d.line([P(-.3, v), P(1.3, v)], fill=road, width=w)
    d.line([P(.42, -.2), P(.42, 1.2)], fill=rd2, width=int(w * 1.9))
    d.line([P(-.3, .56), P(1.3, .56)], fill=rd2, width=int(w * 1.9))
    if route:
        pts = [P(.74, .2), P(.74, .33), P(.42, .33), P(.42, .56), P(.24, .56), P(.24, .80)]
        col = (22, 120, 245) if not night else (70, 165, 255)
        d.line(pts, fill=tuple(int(c * .72) for c in col), width=int(w * 1.75), joint="curve")
        d.line(pts, fill=col, width=int(w * 1.25), joint="curve")
        L = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        s = prog * sum(L)
        for i, l in enumerate(L):
            if s <= l:
                f = s / l
                rp = tuple(pts[i][q] + (pts[i + 1][q] - pts[i][q]) * f for q in (0, 1))
                break
            s -= l
        if pre:                      # rider has not reached the restaurant yet: dotted first leg
            rp = P(.24, .2)
            leg = [rp, pts[0]]
            for a, b in zip(leg, leg[1:]):
                n = int(math.dist(a, b) / (w * 1.5))
                for q in range(n + 1):
                    x, y = a[0] + (b[0] - a[0]) * q / n, a[1] + (b[1] - a[1]) * q / n
                    d.ellipse([x - w * .45, y - w * .45, x + w * .45, y + w * .45], fill=(230, 92, 40))
        else:
            d.line([pts[0]] + pts[1:i + 1] + [rp], fill=(150, 160, 175), width=int(w * 1.25), joint="curve")
        R = W * .05 * scale
        for (x, y), c in ((pts[0], (230, 92, 40)), (pts[-1], TEAL)):
            d.ellipse([x - R, y - R, x + R, y + R], fill=(255, 255, 255))
            d.ellipse([x - R * .72, y - R * .72, x + R * .72, y + R * .72], fill=c)
        x, y = rp
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse([x - R * 2, y - R * 2, x + R * 2, y + R * 2], fill=(22, 120, 245, 70))
        im.paste(halo, (0, 0), halo)
        d = ImageDraw.Draw(im)
        d.ellipse([x - R, y - R, x + R, y + R], fill=(255, 255, 255))
        d.ellipse([x - R * .7, y - R * .7, x + R * .7, y + R * .7], fill=(22, 120, 245))
    return im


def status(d, col):
    f = font(FB, 38)
    d.text((70, 38), "7:34", font=f, fill=col)
    for i in range(4):
        d.rounded_rectangle([690 + i * 16, 72 - i * 8, 700 + i * 16, 80], 3, fill=col)
    d.rounded_rectangle([772, 46, 836, 78], 9, outline=col, width=4)
    d.rounded_rectangle([779, 53, 818, 71], 4, fill=col)


def tracking(mins="10", prog=0.45):
    """Customer app: map on top, big minutes below."""
    im = Image.new("RGB", SZ, (255, 255, 255))
    im.paste(city((900, 1150), scale=1.15, pre=True).crop((0, 0, 900, 1000)), (0, 0))
    d = ImageDraw.Draw(im)
    status(d, INK)
    d.rounded_rectangle([0, 920, 900, 1980], 60, fill=(255, 255, 255))
    d.rounded_rectangle([400, 946, 500, 956], 5, fill=(208, 212, 218))
    d.text((70, 990), "Khaana pahunchega", font=font(FM, 50), fill=GREY)
    f = font(FB, 330)
    d.text((56, 1010), mins, font=f, fill=TEAL)
    x = 56 + d.textlength(mins, font=f) + 36
    d.text((x, 1235), "min", font=font(FB, 116), fill=INK)
    y = 1470
    for i in range(4):
        c = TEAL if i < 3 else (222, 226, 230)
        d.rounded_rectangle([70 + i * 194, y, 70 + i * 194 + 176, y + 16], 8, fill=c)
    for i, (a, b) in enumerate((("Order mila", "7:30"), ("Khaana ban raha hai", "4 min"), ("Rider", "3 min door"))):
        yy = 1536 + i * 104
        d.ellipse([70, yy + 8, 110, yy + 48], fill=TEAL if i == 0 else (222, 240, 237))
        d.text((140, yy), a, font=font(FM, 44), fill=INK)
        fb = font(FB, 44)
        d.text((830 - d.textlength(b, font=fb), yy), b, font=fb, fill=INK)
    return im


def nav(prog=0.3, metres=300):
    """Rider app: dark map, big turn banner."""
    im = city(SZ, night=True, prog=prog, scale=1.25).rotate(180)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([30, 110, 870, 400], 48, fill=(0, 112, 100))
    d.line([(150, 340), (150, 230), (245, 230)], fill=(255, 255, 255), width=30, joint="curve")
    d.polygon([(235, 172), (235, 288), (310, 230)], fill=(255, 255, 255))
    d.text((360, 140), f"{metres} m", font=font(FB, 116), fill=(255, 255, 255))
    d.text((362, 290), "Daayein mudein", font=font(FM, 56), fill=(214, 240, 236))
    status(d, (240, 244, 250))
    d.rounded_rectangle([0, 1560, 900, 1980], 60, fill=(18, 22, 30))
    d.text((70, 1600), "4 min", font=font(FB, 150), fill=(110, 235, 190))
    d.text((72, 1782), "1.4 km  ·  Ghar tak", font=font(FM, 56), fill=(196, 204, 216))
    return im


def slip(no=214, items=("1 Paneer tikka", "2 Butter naan", "1 Dal makhani"), mins=4):
    """Printed kitchen order slip."""
    im = Image.new("RGB", (560, 900), (250, 248, 240))
    d = ImageDraw.Draw(im)
    f = lambda s: font(["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
                        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"], s)
    k = (38, 36, 40)
    y = 50
    for t, s in ((f"ORDER {no}", 78), ("7:30 PM", 50), ("----------------", 50), *((i, 50) for i in items),
                 ("----------------", 50), (f"{mins} MIN", 150)):
        d.text((40, y), t, font=f(s), fill=k)
        y += int(s * 1.42)
    r = random.Random(1)
    for _ in range(900):
        x, yy = r.randrange(560), r.randrange(900)
        d.point((x, yy), fill=(228, 224, 212))
    return im.filter(ImageFilter.GaussianBlur(.6))


def shop_inside(seed, size=(700, 420)):
    """Lit shop seen from the street: shelves full of small packets, darker towards the floor."""
    W, H = size
    r = random.Random(seed)
    im = Image.new("RGB", size, (196, 160, 112))
    d = ImageDraw.Draw(im)
    pal = [(178, 44, 36), (222, 170, 54), (40, 92, 150), (52, 124, 78), (232, 226, 210), (120, 62, 130), (206, 98, 40), (86, 60, 44)]
    for k in range(6):
        y = int(H * (.12 + k * .13))
        d.rectangle([0, y, W, y + 6], fill=(92, 68, 46))
        x = 0
        while x < W:
            w, h = r.randint(16, 70), r.randint(18, 48)
            c = pal[r.randrange(len(pal))]
            q = r.uniform(.25, .8)
            d.rectangle([x, y - h, x + w - 2, y], fill=tuple(int(v * q) for v in c))
            x += w
    d.rectangle([0, int(H * .80), W, H], fill=(70, 50, 38))
    for k in range(2):                                 # customers and counter as soft dark shapes
        x = r.randint(60, W - 90)
        d.rounded_rectangle([x, int(H * .42), x + 62, H], 26, fill=(34, 28, 30))
        d.ellipse([x + 12, int(H * .28), x + 50, int(H * .42)], fill=(40, 30, 28))
    g = Image.linear_gradient("L").resize(size).point(lambda v: 255 - int(v * .55))
    return Image.composite(im, Image.new("RGB", size, (20, 12, 8)), g).filter(ImageFilter.GaussianBlur(1.6))


def window_in(seed, size=(120, 150)):
    r = random.Random(seed)
    a = r.choice([(255, 196, 120), (255, 214, 160), (214, 226, 255), (240, 170, 96)])
    im = Image.new("RGB", size, tuple(int(v * .8) for v in a))
    d = ImageDraw.Draw(im)
    for x in range(0, size[0], 7):                      # curtain folds
        q = .45 + .4 * (.5 + .5 * math.sin(x * .55 + seed))
        d.rectangle([x, 0, x + 6, size[1]], fill=tuple(int(v * q) for v in a))
    if r.random() < .6:
        g = r.randint(20, 60)
        d.rectangle([g, 0, g + 34, size[1]], fill=tuple(int(v * .95) for v in a))
    for x in range(0, size[0], 15):                     # grille
        d.line([(x, 0), (x, size[1])], fill=(30, 26, 24), width=2)
    d.rectangle([0, 0, size[0] - 1, size[1] - 1], outline=(40, 32, 28), width=6)
    return im


def shop_sign(text, bg, fg, size=(1200, 260)):
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    f = font(FB, int(size[1] * .62))
    d.text(((size[0] - d.textlength(text, font=f)) / 2, size[1] * .1), text, font=f, fill=fg)
    return im


if __name__ == "__main__":
    import sys
    s = Image.new("RGB", (900 * 2 + 560, 1900), (90, 90, 90))
    s.paste(tracking(), (0, 0)); s.paste(nav(), (900, 0)); s.paste(slip(), (1800, 0))
    s.resize((s.width // 2, s.height // 2)).save(sys.argv[1])
