"""Overlay for the food delivery reel: a light camera finish (small bloom, vignette, sensor grain)
and one small graphic per beat that explains the sum. Pillow only."""
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from overlay_konark import INK, WHITE, YEL, _pill, _vignette, back, ease

LABELS = []
_G = []
PANEL = (8, 12, 26, 215)
COOK, RIDE, ROAD, RED = (255, 150, 60), (90, 170, 255), (70, 205, 170), (255, 90, 80)
TOP = 462                    # graphics sit between the header and the subject


def setup(spec):
    LABELS[:] = spec.get("labels", [])


def grain(size):
    if not _G or _G[0].size != size:
        _G[:] = [Image.effect_noise(size, 13).filter(ImageFilter.GaussianBlur(.45)) for _ in range(5)]
    return random.choice(_G)


def post(img):
    img = ImageEnhance.Contrast(img).enhance(1.05)
    bright = img.point(lambda v: max(0, v - 215) * 4)
    img = Image.blend(img, ImageChops.screen(img, bright.filter(ImageFilter.GaussianBlur(img.width / 60))), .35)
    g = grain(img.size)
    img = Image.blend(img, ImageChops.overlay(img, Image.merge("RGB", [g] * 3)), .30)
    v = _vignette(img.size).point(lambda x: 255 - (255 - x) // 2)
    return ImageChops.multiply(img, Image.merge("RGB", [v] * 3))


def num(st):
    if not hasattr(st, "food_num"):
        st.food_num = st.count_font.font_variant(size=92)
    return st.food_num


def ctext(d, xy, s, font, fill):
    d.text(xy, s, font=font, fill=fill, anchor="mm")


def chip(d, cx, cy, w, h, val, word, col, k, st, dim=False):
    if k <= .05:
        return
    w, h = w * min(k, 1.06), h * min(k, 1.06)
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 26, fill=PANEL, outline=(*col, 255), width=5)
    if k > .7:
        ctext(d, (cx, cy - 20), val, num(st), (*(WHITE if not dim else (130, 138, 155)), 255))
        ctext(d, (cx, cy + h / 2 - 32), word, st.kicker, (*col, 255))


def bar(d, y, name, mins, full, t_min, col, st, strong=1.0):
    """One horizontal timer: a track as long as its minutes, filled up to the shared clock."""
    x0, unit = 320, 138
    L = unit * mins
    a = int(255 * strong)
    d.text((88, y), name, font=st.scene_title, fill=(*WHITE, a), anchor="lm")
    d.rounded_rectangle([x0, y - 24, x0 + L, y + 24], 24, fill=(52, 60, 82, a))
    w = min(L, unit * t_min)
    if w > 30:
        d.rounded_rectangle([x0, y - 24, x0 + w, y + 24], 24, fill=(*col, a))
    d.text((x0 + L + 16, y), f"{mins} min", font=st.scene_title, fill=(*col, a), anchor="lm")


def draw(frame, m, t, st):
    d = ImageDraw.Draw(frame, "RGBA")
    W = frame.width
    li, act, p = m.get("line", 0), m["act"], m["p"]
    d.rounded_rectangle([58, 376, 84 + d.textlength("Example numbers", font=st.sub), 428], 10, fill=(4, 6, 14, 225))        # keeps the "Example numbers" note readable
    mid = TOP + 84
    if act == "sum":
        for i, (n, w, c, at) in enumerate((("4", "KHAANA", COOK, .10), ("3", "RIDER", RIDE, .42), ("6", "GHAR TAK", ROAD, .76))):
            cx = W / 2 + (i - 1) * 310
            k = back((p - at) * 6)
            chip(d, cx, mid, 244, 168, n, w, c, k, st)
            if i and k > .5:
                ctext(d, (cx - 155, mid), "+", num(st), (*WHITE, 255))
    elif act == "think":
        chip(d, W / 2 - 190, mid, 270, 168, "13", "TOTAL", RED, back(p * 7), st)
        k = back((p - .22) * 7)
        chip(d, W / 2 + 190, mid, 270, 168, "10", "APP BOLA", ROAD, k, st)
        if k > .5:
            s = 34
            d.line([(W / 2 - s, mid - 14), (W / 2 + s, mid - 14)], fill=(*WHITE, 255), width=11)
            d.line([(W / 2 - s, mid + 14), (W / 2 + s, mid + 14)], fill=(*WHITE, 255), width=11)
            d.line([(W / 2 - 24, mid + 42), (W / 2 + 24, mid - 42)], fill=(*RED, 255), width=11)
        q = ease((p - .52) * 5)
        if q > .05:
            _pill(d, "PAUSE KARO, SOCHO!", W / 2, mid + 138, st.scene_title, fg=INK, bg=YEL, k=back((p - .52) * 5))
    elif act in ("kitchen", "answer"):
        d.rounded_rectangle([56, TOP, W - 56, TOP + 168], 28, fill=PANEL)
        clock = 4.0 * ease(min(1, p / .82)) if act == "kitchen" else 4.0
        fade = 1.0 if act == "kitchen" else 1 - .62 * ease((p - .12) * 6)
        if act == "kitchen" or p < .46:
            bar(d, TOP + 50, "KHAANA", 4, 4, clock, COOK, st)
            bar(d, TOP + 120, "RIDER", 3, 4, clock, RIDE, st, fade)
        else:
            a = [back((p - .46) * 9), back((p - .58) * 9), back((p - .76) * 9)]
            for i, (s, c, k) in enumerate((("4", COOK, a[0]), ("+", WHITE, a[1]), ("6", ROAD, a[1]), ("=", WHITE, a[2]), ("10 min", YEL, a[2]))):
                x = (190, 300, 410, 530, 765)[i]
                if k > .4:
                    ctext(d, (x, TOP + 78), s, num(st), (*c, 255))
            for x, s, c, k in ((190, "KHAANA", COOK, a[0]), (410, "GHAR TAK", ROAD, a[1])):
                if k > .6:
                    ctext(d, (x, TOP + 142), s, st.kicker, (*c, 255))
    elif act == "traffic":
        for y in range(1600, frame.height, 2):       # fades the speed display out behind the footer
            d.rectangle([0, y, W, y + 1], fill=(6, 8, 14, int(240 * min(1, (y - 1600) / 130))))
        d.rounded_rectangle([56, TOP, W - 56, TOP + 168], 28, fill=PANEL)
        d.text((88, TOP + 84), "Wahi\nsadak", font=st.scene_title, fill=(*WHITE, 255), anchor="lm", spacing=8)
        for i, (h, mn) in enumerate((("SUBAH", 9), ("DOPAHAR", 5), ("SHAAM", 11))):
            x, k = 360 + i * 210, ease((p - .12 - i * .14) * 5)
            H = 8.2 * mn * k
            c = (ROAD, YEL, RED)[0 if mn < 7 else 1 if mn < 10 else 2]
            d.rounded_rectangle([x - 46, TOP + 122 - H, x + 46, TOP + 122], 8, fill=(*c, 255))
            if k > .8:
                ctext(d, (x + 92, TOP + 100), f"{mn}", st.scene_title, (*c, 255))
            ctext(d, (x, TOP + 145), h, st.kicker, (*WHITE, 255))
    elif act == "busy":
        k = back((p - .1) * 5)
        chip(d, W / 2 - 205, mid, 300, 168, "4", "KHAALI KITCHEN", COOK, k, st, dim=p > .5)
        k2 = back((p - .5) * 6)
        chip(d, W / 2 + 205, mid, 300, 168, "6", "BUSY KITCHEN", RED, k2, st)
        if k2 > .5:
            d.line([(W / 2 - 36, mid), (W / 2 + 24, mid)], fill=(*WHITE, 255), width=11)
            d.polygon([(W / 2 + 14, mid - 26), (W / 2 + 46, mid), (W / 2 + 14, mid + 26)], fill=(*WHITE, 255))
    if act in ("kitchen", "traffic") and li < len(LABELS):
        _pill(d, LABELS[li], W / 2, mid + 132, st.scene_title, fg=INK, bg=YEL, k=back((p - .05) * 5))
    elif act in ("ride", "cta") and li < len(LABELS):
        _pill(d, LABELS[li], W / 2, mid, st.scene_title, fg=INK, bg=YEL, k=back(p * 4))
