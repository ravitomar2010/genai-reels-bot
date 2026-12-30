"""Overlay for the Konark 3D world: a light post-process on each Blender frame
(bloom on the diyas and sun, colour grade, vignette), then game-style info
labels that follow the 3D positions in the meta file (wheels, spokes, horses).
Pillow only, zero cost."""
import math

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

WHITE = (245, 247, 252); YEL = (255, 204, 51); INK = (12, 16, 30); SAFFRON = (255, 146, 40)
GOLD = (255, 214, 120)
_VIG = {}


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def back(t):
    t = max(0.0, min(1.0, t))
    c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def _vignette(size):
    if size not in _VIG:
        w, h = size
        m = Image.radial_gradient("L").resize((w, int(h * 1.0)))
        m = m.point(lambda v: 255 - int(max(0, v - 140) * 0.75))
        _VIG[size] = m
    return _VIG[size]


def post(img):
    """Bloom + colour grade + vignette (the compositor step, done in Pillow)."""
    img = ImageEnhance.Contrast(img).enhance(1.16)
    img = ImageEnhance.Color(img).enhance(1.1)
    r, g, b = img.split()
    b = b.point(lambda v: min(255, int(v * 1.03 + 3)))    # cooler shadows against the warm light
    img = Image.merge("RGB", (r, g, b))
    bright = img.point(lambda v: max(0, v - 175) * 3)
    glow = bright.filter(ImageFilter.GaussianBlur(img.width / 40))
    glow2 = bright.filter(ImageFilter.GaussianBlur(img.width / 140))
    img = ImageChops.add(img, ImageChops.add(glow, glow2, scale=1.6))
    return ImageChops.multiply(img, Image.merge("RGB", [_vignette(img.size)] * 3))


def _pill(d, text, cx, cy, font, fg=INK, bg=YEL, k=1.0):
    if k <= 0.05:
        return
    w = d.textlength(text, font=font)
    h = font.size
    pw, ph = (w / 2 + 26) * k, (h / 2 + 14) * k
    d.rounded_rectangle([cx - pw, cy - ph, cx + pw, cy + ph], radius=ph, fill=bg)
    if k > 0.7:
        d.text((cx - w / 2, cy - h / 2 - 5), text, font=font, fill=fg)


def _vis(pt):
    return pt[2] > 0 and -0.1 < pt[0] < 1.1 and -0.1 < pt[1] < 1.1


def _callout(d, text, anchor, label_xy, k, font, W, H):
    """Leader line from a 3D point to a label pill."""
    if k <= 0.05 or not _vis(anchor):
        return
    ax, ay = anchor[0] * W, anchor[1] * H
    lx, ly = label_xy
    ex, ey = ax + (lx - ax) * ease(k * 1.5), ay + (ly - ay) * ease(k * 1.5)
    d.line([(ax, ay), (ex, ey)], fill=WHITE, width=4)
    d.ellipse([ax - 10, ay - 10, ax + 10, ay + 10], fill=YEL, outline=WHITE, width=3)
    _pill(d, text, lx, ly, font, k=back((k - 0.3) * 1.6))


def draw(frame, m, t, st):
    W, H = frame.size
    d = ImageDraw.Draw(frame, "RGBA")
    act, p = m["act"], m["p"]
    big, small = st.node, st.scene_title
    P = lambda pt: (pt[0] * W, pt[1] * H)
    if act == "hook":
        _pill(d, "SURYA MANDIR · KONARK", W / 2, 1300, small, fg=INK, bg=GOLD, k=back((p - 0.25) * 3))
    elif act == "temple":
        _callout(d, "SURYA DEV KA RATH", m["top"], (W * 0.5, 640), p * 2.2, small, W, H)
        _callout(d, "24 PAHIYE", m["temple_wheel"], (W * 0.3, 1180), (p - 0.35) * 2.2, small, W, H)
    elif act == "temple2":
        _callout(d, "7 GHODE", m["horses"], (W * 0.5, 700), p * 2.2, big, W, H)
        _pill(d, "13th CENTURY · ODISHA", W / 2, 1290, small, bg=GOLD, k=back((p - 0.3) * 3))
    elif act == "wheel":
        # the 8 big spokes light up one by one
        for i, tip in enumerate(m["tips"]):
            k = back((p - 0.25 - i * 0.07) * 4)
            if k <= 0.05 or not _vis(tip):
                continue
            x, y = P(tip)
            r = 30 * k
            d.ellipse([x - r, y - r, x + r, y + r], fill=YEL, outline=INK, width=3)
            if k > 0.7:
                tw = d.textlength(str(i + 1), font=small)
                d.text((x - tw / 2, y - small.size / 2 - 4), str(i + 1), font=small, fill=INK)
        _pill(d, "8 BADE SPOKES", W / 2, 1270, big, k=back((p - 0.8) * 5))
    elif act == "spokes":
        c = m["wheel"]
        if _vis(c):
            cx, cy = P(c)
            a0, a1 = m["tips"][0], m["tips"][1]
            k = ease(p * 3)
            for tip in (a0, a1):
                x, y = P(tip)
                d.line([(cx, cy), (cx + (x - cx) * k, cy + (y - cy) * k)], fill=YEL, width=9)
            r = math.hypot(P(a0)[0] - cx, P(a0)[1] - cy) * 0.55
            ka = ease((p - 0.25) * 3)
            if ka > 0:
                d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 45 * ka, fill=SAFFRON, width=12)
            ang = math.radians(-90 + 22.5)
            _pill(d, "3 GHANTE", cx + math.cos(ang) * (r + 150), cy + math.sin(ang) * (r + 90), big,
                  k=back((p - 0.4) * 3))
            _pill(d, "8 x 3 = 24 GHANTE", W / 2, 1270, small, bg=GOLD, k=back((p - 0.7) * 4))
    elif act == "sundial":
        c, sp = m["wheel"], m.get("shadow")
        if sp and _vis(c) and _vis(sp):
            # trace the axle's shadow so the sweep is easy to follow
            (cx, cy), (sx_, sy_) = P(c), P(sp)
            n = 14
            for j in range(n):
                if j % 2:
                    continue
                a, b = j / n, (j + 1) / n
                d.line([(cx + (sx_ - cx) * a, cy + (sy_ - cy) * a), (cx + (sx_ - cx) * b, cy + (sy_ - cy) * b)],
                       fill=(255, 204, 51, 200), width=7)
            r = 14 + 3 * math.sin(t * 6)
            d.ellipse([sx_ - r, sy_ - r, sx_ + r, sy_ + r], fill=(255, 146, 40, 230), outline=WHITE, width=3)
        clock = m.get("clock") or ""
        k = back(p * 5)
        if k > 0.05:
            cx, cy = W / 2, 640
            w = 360 * k
            d.rounded_rectangle([cx - w / 2, cy - 62 * k, cx + w / 2, cy + 62 * k], radius=30,
                                fill=(8, 12, 26, 220), outline=YEL, width=4)
            # small sun that moves with the time
            sx = cx - w / 2 + 52
            d.ellipse([sx - 22, cy - 22, sx + 22, cy + 22], fill=SAFFRON)
            for j in range(8):
                a = j * math.pi / 4 + t
                d.line([(sx + math.cos(a) * 28, cy + math.sin(a) * 28),
                        (sx + math.cos(a) * 38, cy + math.sin(a) * 38)], fill=SAFFRON, width=4)
            if k > 0.7:
                d.text((sx + 46, cy - big.size / 2 - 6), clock, font=big, fill=WHITE)
        _pill(d, "PARCHHAI = GHADI", W / 2, 1270, small, bg=GOLD, k=back((p - 0.35) * 4))
    elif act == "close":
        k = back((p - 0.45) * 3)
        _pill(d, "UNESCO WORLD HERITAGE · 1984", W / 2, 1270, small, bg=GOLD, k=k)
    elif act == "cta":
        _pill(d, "COMMENT MEIN BATAO", W / 2, 1270, big, fg=INK, bg=YEL, k=back(p * 3))
    return frame
