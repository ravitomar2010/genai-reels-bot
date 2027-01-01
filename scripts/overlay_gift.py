"""Overlay for the gift card reel: one small graphic per line in a fixed band under the heading."""
from PIL import ImageDraw

import overlay_food as O
from overlay_food import COOK, RED, RIDE, ROAD, TOP, WHITE, YEL, back, chip, ctext, ease, num, post  # noqa: F401
from overlay_konark import INK, _pill

MID = TOP + 84
PANEL = (8, 12, 26, 242)


def setup(spec):
    O.setup(spec)


def row(d, W, toks, p, st):
    """An equation that builds up: (text, colour, small word, appears at)."""
    f = num(st)
    gap = 34
    ws = [max(d.textlength(t, font=f), d.textlength(w or "", font=st.kicker)) for t, _, w, _ in toks]
    x = W / 2 - (sum(ws) + gap * (len(toks) - 1)) / 2
    d.rounded_rectangle([56, TOP, W - 56, TOP + 168], 28, fill=PANEL)
    for (t, c, w, at), tw in zip(toks, ws):
        k = back((p - at) * 8)
        if k > .4 and t == "->":                       # the font has no arrow
            cx = x + tw / 2
            d.line([(cx - 40, MID), (cx + 22, MID)], fill=(*c, 255), width=11)
            d.polygon([(cx + 14, MID - 26), (cx + 46, MID), (cx + 14, MID + 26)], fill=(*c, 255))
        elif k > .4:
            ctext(d, (x + tw / 2, TOP + (74 if w else 84)), t, f, (*c, 255))
            if w:
                ctext(d, (x + tw / 2, TOP + 143), w, st.kicker, (*c, 255))
        x += tw + gap


def pill(d, W, s, p, at, st, bg=YEL, y=402, x=None):        # sits beside the "Example prices" note, clear of the objects
    k = back((p - at) * 6)
    if k > .05:
        _pill(d, s, (x or (W / 2 if y != 402 else W - 64 - d.textlength(s, font=st.scene_title) / 2 - 34)), y, st.scene_title, fg=INK, bg=bg, k=k)


def draw(frame, m, t, st):
    d = ImageDraw.Draw(frame, "RGBA")
    W = frame.width
    act, p = m["act"], m["p"]
    d.rounded_rectangle([58, 376, 84 + d.textlength("Example prices", font=st.sub), 428], 10, fill=(4, 6, 14, 225))
    if act == "items":
        pill(d, W, "6 CHEEZEIN, 6 DAAM", p, .03, st, y=MID)
    elif act == "think":
        row(d, W, (("?", COOK, None, .05), ("+", WHITE, None, .12), ("?", RIDE, None, .18), ("=", WHITE, None, .24), ("₹500", YEL, None, .30)), p, st)
        pill(d, W, "PAUSE KARO, SOCHO!", p, .50, st)
    elif act == "brute":
        if p < .60:
            row(d, W, (("6", COOK, "CHEEZEIN", .22), ("->", WHITE, None, .36), ("15", RED, "JODIYAN", .40)), p, st)
        else:
            row(d, W, (("1000", COOK, "CHEEZEIN", .60), ("->", WHITE, None, .74), ("4,99,500", RED, "JODIYAN", .78)), p, st)
    elif act == "idea":
        row(d, W, (("500", YEL, "CARD", .24), ("-", WHITE, None, .32), ("daam", COOK, "CHEEZ KA", .36), ("=", WHITE, None, .46), ("?", ROAD, "BAAKI", .50)), p, st)
    elif act == "walk":
        row(d, W, (("500", YEL, "CARD", .0), ("-", WHITE, None, .05), ("120", COOK, "KATORI", .08), ("=", WHITE, None, .22), ("380", ROAD, "CHAHIYE", .26)), p, st)
        pill(d, W, "380 NOTEBOOK MEIN? NAHI", p, .46, st)
    elif act == "found":
        row(d, W, (("500", YEL, "CARD", .0), ("-", WHITE, None, .05), ("220", COOK, "JUG", .12), ("=", WHITE, None, .28), ("280", ROAD, "CHAHIYE", .32)), p, st)
        pill(d, W, "280 MIL GAYA!", p, .52, st, bg=(120, 226, 170))
    elif act == "code":
        d.rounded_rectangle([56, TOP, W - 56, TOP + 168], 28, fill=PANEL)
        for y, name, v, L, c, at in ((TOP + 50, "HAR JODI", "4,99,500", 470, RED, .18), (TOP + 120, "NOTEBOOK", "1000", 16, ROAD, .48)):
            k = ease((p - at) * 5)
            if k > .02:
                d.text((88, y), name, font=st.scene_title, fill=(*WHITE, 255), anchor="lm")
                w = max(14, L * k)
                d.rounded_rectangle([350, y - 22, 350 + w, y + 22], 7, fill=(*c, 255))
                if k > .8:
                    d.text((350 + w + 18, y), v, font=st.scene_title, fill=(*c, 255), anchor="lm")
    elif act == "cta":
        if p < .55:
            row(d, W, (("280", COOK, "HAATHI", .0), ("+", WHITE, None, .03), ("220", RIDE, "JUG", .06), ("=", WHITE, None, .10), ("500", YEL, "POORA KHATAM", .12)), p, st)
        else:
            pill(d, W, "3 CHEEZEIN HON TOH?", p, .56, st, y=MID)
