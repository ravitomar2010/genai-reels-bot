"""Overlay for the food delivery reel: a light camera finish (small bloom, vignette, sensor grain)
and one label per beat. Pillow only."""
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from overlay_konark import INK, YEL, _pill, _vignette, back

LABELS = []
_G = []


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


def draw(frame, m, t, st):
    d = ImageDraw.Draw(frame, "RGBA")
    li = m.get("line", 0)
    d.rounded_rectangle([58, 376, 372, 428], 10, fill=(4, 6, 14, 190))        # keeps the "Example numbers" note readable
    if 0 < li < len(LABELS):
        _pill(d, LABELS[li], frame.width / 2, 545, st.scene_title, fg=INK, bg=YEL, k=back(m["p"] * 4))
