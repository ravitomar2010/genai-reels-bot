"""Overlay for the Shri Krishna 3D reel: the same Pillow post-process as the
Konark reel (bloom, grade, vignette), a label per beat, place names on the map
pins, and small animated graphics (the 17-attack counter, Gandhari's 36 years,
the 5 villages). Zero cost."""
import math

from PIL import ImageDraw

from overlay_konark import GOLD, INK, WHITE, YEL, _pill, back, ease, post  # noqa: F401

SAFFRON = (255, 146, 40)
LABELS = []
PIN_NAMES = {"MATHURA": "MATHURA · GOKUL · VRINDAVAN", "DWARKA": "DWARKA", "HASTINAPUR": "HASTINAPUR",
             "KURUKSHETRA": "KURUKSHETRA", "BHALKA": "BHALKA · PRABHAS"}
# label offsets (px) so the northern pins, which sit close together, do not overlap
PIN_OFF = {"MATHURA": (0, 70), "HASTINAPUR": (150, -10), "KURUKSHETRA": (-120, -70), "DWARKA": (-30, -60),
           "BHALKA": (40, 60)}
ORDER = ["hook", "janm", "bachpan", "kansa", "jarasandh", "dwarka", "shantidoot", "inkaar", "gita", "gandhari",
         "samba", "musal", "prabhas", "bhalka", "nijdhaam", "cta"]


def setup(spec):
    LABELS[:] = spec.get("labels", [])


def _vis(pt):
    return pt[2] > 0 and 0.02 < pt[0] < 0.98 and 0.05 < pt[1] < 0.95


def draw(frame, m, t, st):
    W, H = frame.size
    d = ImageDraw.Draw(frame, "RGBA")
    act, p, li = m["act"], m["p"], m["line"]
    big, small = st.node, st.scene_title
    # place names on the map
    for name, pt in (m.get("pins") or {}).items():
        if not _vis(pt):
            continue
        x, y = pt[0] * W, pt[1] * H
        ox, oy = PIN_OFF.get(name, (0, -60))
        txt = PIN_NAMES.get(name, name)
        f = st.scene_title
        tw = d.textlength(txt, font=f)
        lx, ly = x + ox, y + oy
        x0 = min(W - tw - 40, max(24, lx - tw / 2))
        d.line([(x, y), (x0 + tw / 2, ly)], fill=(255, 214, 120, 200), width=3)
        d.rounded_rectangle([x0 - 14, ly - 26, x0 + tw + 14, ly + 26], radius=16, fill=(8, 12, 26, 225))
        d.text((x0, ly - f.size / 2 - 5), txt, font=f, fill=GOLD)
    if act == "jarasandh":
        n = max(1, min(17, int(1 + p * 26)))          # lands on 17 at ~60% and holds
        k = back((p * 26) % 1 * 2) if n < 17 else 1.0
        cx, cy = W / 2, 660
        r = 92 * (0.85 + 0.15 * k)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 12, 8, 220), outline=SAFFRON, width=6)
        txt = f"x{n}"
        tw = d.textlength(txt, font=st.count_font)
        d.text((cx - tw / 2, cy - st.count_font.size * 0.62), txt, font=st.count_font, fill=WHITE)
    elif act == "gandhari":
        k = back((p - 0.2) * 3)
        if k > 0.05:
            f = st.count_font
            tw = d.textlength("36", font=f)
            d.text((W / 2 - tw / 2, 600 - f.size * 0.5), "36", font=f, fill=(255, 90, 70, int(230 * min(1, k))))
            _pill(d, "SAAL", W / 2, 720, small, fg=INK, bg=GOLD, k=k)
    elif act == "shantidoot":
        for i in range(5):
            k = back((p - 0.3 - i * 0.08) * 5)
            if k <= 0.05:
                continue
            cx, cy = W / 2 + (i - 2) * 120, 640
            s = 38 * k
            d.polygon([(cx - s, cy), (cx, cy - s * 0.9), (cx + s, cy)], fill=SAFFRON)
            d.rectangle([cx - s * 0.7, cy, cx + s * 0.7, cy + s * 0.9], fill=(255, 214, 120))
        _pill(d, "5 GAON", W / 2, 740, small, fg=INK, bg=YEL, k=back((p - 0.7) * 4))
    elif act == "inkaar":
        k = back((p - 0.15) * 3)
        if k > 0.05:
            cx, cy = W / 2, 660
            d.line([(cx - 120 * k, cy - 120 * k), (cx + 120 * k, cy + 120 * k)], fill=(255, 70, 60), width=16)
            d.line([(cx + 120 * k, cy - 120 * k), (cx - 120 * k, cy + 120 * k)], fill=(255, 70, 60), width=16)
    elif act == "gita":
        k = ease((p - 0.4) * 2)
        if k > 0:
            for j in range(12):                       # soft rays from the top
                a = math.radians(-90 + (j - 5.5) * 9)
                x1, y1 = W / 2 + math.cos(a) * 900, 520 + math.sin(a) * -900
                d.line([(W / 2, 520), (x1, y1)], fill=(255, 220, 150, int(40 * k)), width=10)
    # the beat's label
    if 0 <= li < len(LABELS) and act != "cta":
        _pill(d, LABELS[li], W / 2, 1290, small, fg=INK, bg=GOLD if act not in ("inkaar", "gandhari") else
              (255, 120, 100), k=back(p * 4))
    elif act == "cta":
        _pill(d, LABELS[li] if li < len(LABELS) else "COMMENT KARO", W / 2, 1290, big, fg=INK, bg=YEL,
              k=back(p * 3))
    return frame
