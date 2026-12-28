"""Game screen overlay drawn with Pillow on top of the 3D (Blender) frames:
level plate, entries left, labels that follow the bulbs, speech bubbles that
follow the character's head, a 5 minute clock, a 3-2-1 think countdown and
confetti. Positions come from the meta file the Blender script writes."""
import math
import random

from PIL import Image, ImageDraw

WHITE = (245, 247, 252); YEL = (255, 204, 51); CYAN = (94, 214, 255); RED = (255, 92, 92)
GREEN = (80, 220, 140); ORANGE = (255, 146, 64); ICE = (150, 210, 255); INK = (12, 16, 30)
MUTED = (150, 165, 195)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def back(t):
    t = max(0.0, min(1.0, t))
    c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def _pill(d, text, cx, cy, font, fg, bg, k=1.0):
    if k <= 0.05:
        return
    w = d.textlength(text, font=font)
    h = font.size
    pw, ph = (w / 2 + 22) * k, (h / 2 + 12) * k
    d.rounded_rectangle([cx - pw, cy - ph, cx + pw, cy + ph], radius=ph, fill=bg)
    if k > 0.7:
        d.text((cx - w / 2, cy - h / 2 - 4), text, font=font, fill=fg)


def _bubble(d, text, x, y, font, k):
    if k <= 0.05:
        return
    s = back(k)
    w = d.textlength(text, font=font) + 44
    h = font.size + 30
    x0, y0 = x - w / 2 * s, y - 30 - h * s
    d.rounded_rectangle([x0, y0, x0 + w * s, y0 + h * s], radius=22 * s, fill=WHITE)
    d.polygon([(x - 14, y - 32), (x + 14, y - 32), (x, y - 8)], fill=WHITE)
    if k > 0.6:
        d.text((x0 + 22 * s, y0 + 10 * s), text, font=font, fill=INK)


def draw(frame, m, t, st):
    """frame: PIL image of the 3D stage (changed in place). m: this frame's meta."""
    W, H = frame.size
    d = ImageDraw.Draw(frame, "RGBA")
    s = m["s"]
    big, mid, small = st.node, st.scene_title, st.scene_small
    P = lambda xy: (xy[0] * W, xy[1] * H)
    # level plate and entries left
    d.rounded_rectangle([18, 18, 330, 86], radius=20, fill=(8, 12, 26, 215))
    d.rounded_rectangle([18, 18, 86, 86], radius=20, fill=YEL)
    d.text((30, 34), "Lv1", font=mid, fill=INK)
    d.text((100, 24), "BRAIN GYM", font=small, fill=WHITE)
    d.text((100, 54), "Switch & Bulb", font=small, fill=MUTED)
    col = GREEN if s["entries"] else RED
    d.rounded_rectangle([W - 250, 18, W - 18, 86], radius=20, fill=(8, 12, 26, 215))
    d.text((W - 232, 34), "ENTRY", font=small, fill=MUTED)
    pulse = 4 * math.sin(t * 8) if s["entries"] else 0
    d.rounded_rectangle([W - 120 - pulse, 30 - pulse, W - 90 + pulse, 74 + pulse], radius=6, fill=col)
    d.text((W - 76, 28), f"x{s['entries']}", font=mid, fill=col)
    # labels over the bulbs
    for i_str, k in s["tags"].items():
        i = int(i_str)
        x, y = P(m["bulbs"][i])
        _pill(d, f"S{i + 1}", x, y - 62, mid, INK, (ORANGE, YEL, ICE)[i], back(k))
    if s.get("bub"):
        x, y = P(m["head"])
        if s["act"] == "cta":
            y += 40                 # keep clear of the bulb labels
        _bubble(d, s["bub"][0], min(W - 160, max(160, x)), y, mid, s["bub"][1])
    if s.get("clock"):
        c = s["clock"]
        x, y = P(m["panel"])
        cx, cy = min(W - 90, x + 150), max(150, y - 140)
        r = 50 * back(c)
        if r > 8:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE)
            d.ellipse([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], fill=INK)
        a = -math.pi / 2 + c * 2 * math.pi * 5
        d.line([(cx, cy), (cx + math.cos(a) * 32, cy + math.sin(a) * 32)], fill=YEL, width=6)
        _pill(d, f"{min(5, int(c * 5.2))} min", cx, cy + 82, small, INK, YEL, back(c * 2))
    if s.get("think") is not None:
        p = s["think"]
        d.rectangle([0, 0, W, H], fill=(4, 6, 14, int(160 * ease(p * 4))))
        n = 3 - min(2, int(p * 3))
        q = (p * 3) % 1
        cx, cy = W / 2, H / 2 - 30
        d.ellipse([cx - 130, cy - 130, cx + 130, cy + 130], outline=(60, 66, 96), width=16)
        d.arc([cx - 130, cy - 130, cx + 130, cy + 130], -90, -90 + 360 * (1 - q), fill=YEL, width=16)
        f = st.count_font
        tw = d.textlength(str(n), font=f)
        d.text((cx - tw / 2, cy - f.size * 0.62), str(n), font=f, fill=WHITE)
        _pill(d, "PAUSE KARO, SOCHO!", cx, cy + 200, mid, INK, YEL, back(p * 4))
    if s.get("confetti") is not None:
        p = s["confetti"]
        rnd = random.Random(7)
        for i in range(110):
            x0 = rnd.uniform(30, W - 30)
            vy = rnd.uniform(220, 520)
            sp = rnd.uniform(-2, 2)
            colc = rnd.choice((YEL, CYAN, RED, GREEN, ORANGE, WHITE))
            tt = p * 4 - rnd.uniform(0, 0.4)
            if tt <= 0:
                continue
            y = -20 + vy * tt
            x = x0 + 40 * math.sin(tt * 4 + i)
            if y > H:
                continue
            a = tt * 6 * sp
            w, h = 13, 6
            pts = [(x + math.cos(a) * w - math.sin(a) * h, y + math.sin(a) * w + math.cos(a) * h),
                   (x - math.cos(a) * w - math.sin(a) * h, y - math.sin(a) * w + math.cos(a) * h),
                   (x - math.cos(a) * w + math.sin(a) * h, y - math.sin(a) * w - math.cos(a) * h),
                   (x + math.cos(a) * w + math.sin(a) * h, y + math.sin(a) * w - math.cos(a) * h)]
            d.polygon(pts, fill=colc)
    return frame
