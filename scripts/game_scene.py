"""Game-style animated stage for story shorts, drawn with pygame (zero cost).

A story whose scene is {"type": "game", "world": "...", "acts": [...]} gets a
stage that stays on screen for the whole reel. A cartoon character and props
act out each spoken line: acts[i] names what happens while line i is spoken.

Everything is drawn in code on a 960x880 logical canvas at 2x and scaled down,
which gives smooth edges. No images, no paid services.
"""
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: E402
from PIL import Image  # noqa: E402

LW, LH, SS = 960, 880, 2
FLOOR = 770

SKY = (14, 22, 46); WALL = (34, 46, 84); WALL_D = (26, 36, 68); FLOOR_C = (22, 32, 60)
WHITE = (245, 247, 252); YEL = (255, 204, 51); CYAN = (94, 214, 255)
RED = (255, 92, 92); ORANGE = (255, 146, 64); ICE = (150, 210, 255); GREEN = (80, 220, 140)
MUTED = (150, 165, 195); INK = (12, 16, 30)
SKIN = (241, 194, 150); HAIR = (40, 30, 34); SHIRT = (94, 214, 255); PANTS = (44, 58, 104)
SHOE = (20, 24, 40)

ACTS = {
    "bulbs": {"intro", "wall", "once", "ask", "hint", "cta_puzzle",
              "s1_on", "s1off_s2on", "enter_lit", "touch_warm", "touch_cold", "cta_answer"},
    "metro": {"tap", "no_server", "chip", "decide", "sync", "offline_first", "cta"},
}

_fonts = {}


def _font(size):
    if size not in _fonts:
        if not pygame.font.get_init():
            pygame.font.init()
        path = next((p for p in (
            "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
            "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if os.path.exists(p)), None)
        _fonts[size] = pygame.font.Font(path, size * SS)
    return _fonts[size]


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def back(t):
    t = max(0.0, min(1.0, t))
    c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def validate_scene(sc, n_lines):
    world, acts = sc.get("world"), sc.get("acts")
    if world not in ACTS:
        return [f"scene.world must be one of {sorted(ACTS)}"]
    if not isinstance(acts, list) or len(acts) != n_lines:
        return ["scene.acts needs one act per line"]
    bad = [a for a in acts if a not in ACTS[world]]
    return [f"unknown acts for {world}: {bad}"] if bad else []


class Pen:
    """Draws in logical coordinates onto a 2x surface."""

    def __init__(self, surf):
        self.s = surf

    def p(self, x, y):
        return int(x * SS), int(y * SS)

    def circle(self, c, x, y, r, width=0):
        if r > 0:
            pygame.draw.circle(self.s, c, self.p(x, y), max(1, int(r * SS)), int(width * SS))

    def line(self, c, a, b, w):
        pa, pb = self.p(*a), self.p(*b)
        pygame.draw.line(self.s, c, pa, pb, int(w * SS))
        pygame.draw.circle(self.s, c, pa, int(w * SS / 2))
        pygame.draw.circle(self.s, c, pb, int(w * SS / 2))

    def rect(self, c, x0, y0, x1, y1, r=0, width=0):
        pygame.draw.rect(self.s, c, pygame.Rect(*self.p(x0, y0), int((x1 - x0) * SS), int((y1 - y0) * SS)),
                         int(width * SS), border_radius=int(r * SS))

    def poly(self, c, pts):
        pygame.draw.polygon(self.s, c, [self.p(*q) for q in pts])

    def glow(self, c, x, y, r, k):
        if k <= 0.01:
            return
        g = pygame.Surface((int(r * 2 * SS), int(r * 2 * SS)), pygame.SRCALPHA)
        for i in range(10, 0, -1):
            a = int(18 * k * (11 - i) / 10)
            pygame.draw.circle(g, (*c, a), (int(r * SS), int(r * SS)), int(r * SS * i / 10))
        self.s.blit(g, (int((x - r) * SS), int((y - r) * SS)))

    def text(self, msg, x, y, size, c=WHITE, center=True):
        img = _font(size).render(msg, True, c)
        w, h = img.get_size()
        self.s.blit(img, (int(x * SS - (w / 2 if center else 0)), int(y * SS - h / 2)))
        return w / SS

    def pill(self, msg, x, y, size, fg, bg, k=1.0):
        if k <= 0.02:
            return
        img = _font(int(size * max(0.3, k))).render(msg, True, fg)
        w, h = img.get_size()
        pad = 18 * SS * k
        self.rect(bg, x - (w / 2 + pad) / SS, y - (h / 2 + 6 * SS) / SS,
                  x + (w / 2 + pad) / SS, y + (h / 2 + 6 * SS) / SS, r=h / SS)
        self.s.blit(img, (int(x * SS - w / 2), int(y * SS - h / 2)))

    def bubble(self, msg, x, y, k, size=30):
        """Speech bubble whose tail points down at (x, y)."""
        if k <= 0.02:
            return
        img = _font(size).render(msg, True, INK)
        w, h = img.get_size()
        w, h = w / SS + 40, h / SS + 24
        s = back(k)
        bx, by = x - w / 2 * s, y - 40 - h * s
        self.rect(WHITE, bx, by, bx + w * s, by + h * s, r=20 * s)
        self.poly(WHITE, [(x - 14, y - 42), (x + 14, y - 42), (x, y - 18)])
        if k > 0.6:
            self.s.blit(img, (int((bx + 20 * s) * SS), int((by + 12 * s) * SS)))


class Person:
    """A flat cartoon character. Feet at (x, FLOOR)."""

    def __init__(self, shirt=SHIRT, hair=HAIR, scale=1.0):
        self.shirt, self.hair, self.k = shirt, hair, scale

    def draw(self, pen, t, x, facing=1, walk=0.0, reach=None, wave=0.0, look=0.0, scratch=0.0, y=FLOOR):
        k = self.k
        sh_ = pygame.Surface((int(110 * k * SS), int(22 * k * SS)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_, (0, 0, 0, 90), sh_.get_rect())
        pen.s.blit(sh_, pen.p(x - 55 * k, y - 6 * k))
        bob = -abs(math.sin(walk * math.pi)) * 6 * k if walk else 1.5 * math.sin(t * 2.4) * k
        hip = (x, y - 118 * k + bob)
        sh = (x, hip[1] - 120 * k)
        # legs
        for side in (-1, 1):
            a = 0.5 * math.sin(walk * math.pi + (0 if side > 0 else math.pi)) if walk else 0.0
            hx = hip[0] + side * 12 * k
            knee = (hx + math.sin(a) * 60 * k, hip[1] + math.cos(a) * 60 * k)
            bend = max(0.0, -math.sin(walk * math.pi + (0 if side > 0 else math.pi))) * 0.6 if walk else 0
            foot = (knee[0] + math.sin(a - bend * facing) * 56 * k, knee[1] + math.cos(a - bend * facing) * 56 * k)
            pen.line(PANTS, (hx, hip[1]), knee, 26 * k)
            pen.line(PANTS, knee, foot, 24 * k)
            pen.rect(SHOE, foot[0] - 14 * k + facing * 8 * k, foot[1] - 8 * k,
                     foot[0] + 22 * k + facing * 8 * k, foot[1] + 10 * k, r=8 * k)
        # torso
        pen.rect(self.shirt, x - 40 * k, sh[1] - 6 * k, x + 40 * k, hip[1] + 14 * k, r=30 * k)
        pen.rect(mix(self.shirt, INK, 0.25), x - 40 * k, hip[1] - 6 * k, x + 40 * k, hip[1] + 14 * k, r=10 * k)
        # arms: back arm, then front arm
        for side in (-1, 1):
            s0 = (x + side * 34 * k, sh[1] + 14 * k)
            front = side == facing
            if front and reach is not None:
                tx, ty, rk = reach
                dx, dy = tx - s0[0], ty - s0[1]
                d = math.hypot(dx, dy) or 1
                L = min(d, 130 * k)
                end_full = (s0[0] + dx / d * L, s0[1] + dy / d * L)
                rest = (s0[0] + side * 8 * k, s0[1] + 100 * k)
                hand = (rest[0] + (end_full[0] - rest[0]) * rk, rest[1] + (end_full[1] - rest[1]) * rk)
                elbow = ((s0[0] + hand[0]) / 2 + side * 10 * k * (1 - rk), (s0[1] + hand[1]) / 2 + 10 * k)
            elif front and wave > 0:
                elbow = (s0[0] + side * 44 * k * wave, s0[1] - 30 * k * wave + 50 * k * (1 - wave))
                ang = -math.pi / 2 + 0.5 * math.sin(t * 12) * wave
                hand = (elbow[0] + math.cos(ang) * 50 * k, elbow[1] + math.sin(ang) * 50 * k)
            elif scratch > 0 and side == -facing:
                elbow = (s0[0] + side * 46 * k * scratch, s0[1] + 10 * k)
                hand = (x + side * 26 * k + 4 * math.sin(t * 20) * scratch, sh[1] - 70 * k * scratch + 90 * k * (1 - scratch))
            else:
                sw = 0.45 * math.sin(walk * math.pi + (math.pi if side > 0 else 0)) if walk else 0.05 * math.sin(t * 2)
                elbow = (s0[0] + math.sin(sw) * 52 * k + side * 4 * k, s0[1] + math.cos(sw) * 52 * k)
                hand = (elbow[0] + math.sin(sw * 1.4) * 50 * k, elbow[1] + math.cos(sw * 1.4) * 50 * k)
            col = self.shirt if front else mix(self.shirt, INK, 0.2)
            pen.line(col, s0, elbow, 22 * k)
            pen.line(SKIN, elbow, hand, 18 * k)
            pen.circle(SKIN, hand[0], hand[1], 12 * k)
        # head
        hx, hy = x + facing * 2 * k, sh[1] - 52 * k
        pen.rect(SKIN, x - 10 * k, sh[1] - 22 * k, x + 10 * k, sh[1] + 2 * k)
        pen.circle(SKIN, hx, hy, 42 * k)
        pen.circle(self.hair, hx - facing * 4 * k, hy - 16 * k, 38 * k)
        pen.circle(SKIN, hx + facing * 6 * k, hy + 8 * k, 36 * k)
        ex = hx + facing * 10 * k + look * 8 * k
        blink = 1 if (t % 3.1) > 0.12 else 0.15
        for dxe in (-15, 15):
            pen.rect(INK, ex + dxe * k - 4 * k, hy + 2 * k - 7 * k * blink, ex + dxe * k + 4 * k,
                     hy + 2 * k + 7 * k * blink, r=4 * k)
        pygame.draw.arc(pen.s, INK, pygame.Rect(*pen.p(ex - 14 * k, hy + 6 * k), int(28 * k * SS), int(20 * k * SS)),
                        math.pi * 1.1, math.pi * 1.9, int(4 * k * SS))
        return hip, sh


# ── world: switches and bulbs ─────────────────────────────────────────────

BULBS_X = (590, 730, 870)
BULB_Y = 390
PANEL_X = 330


def _bulb(pen, t, x, light, heat, cold, hidden):
    pen.line((90, 100, 130), (x, 120), (x, BULB_Y - 46), 4)
    pen.rect((120, 130, 160), x - 20, BULB_Y - 52, x + 20, BULB_Y - 26, r=6)
    pen.glow(YEL, x, BULB_Y, 170, light)
    pen.glow(ORANGE, x, BULB_Y, 110, heat * 0.8)
    glass = mix((70, 80, 110), YEL, light)
    glass = mix(glass, ORANGE, heat * (1 - light) * 0.7)
    glass = mix(glass, ICE, cold)
    pen.circle(glass, x, BULB_Y, 36)
    pen.circle(mix(glass, WHITE, 0.5), x - 12, BULB_Y - 12, 8)
    if light > 0.5:
        for i in range(8):
            a = i * math.pi / 4 + t * 0.6
            r0, r1 = 52, 52 + 22 * light
            pen.line(YEL, (x + math.cos(a) * r0, BULB_Y + math.sin(a) * r0),
                     (x + math.cos(a) * r1, BULB_Y + math.sin(a) * r1), 5)
    if heat > 0.15 and light < 0.5:
        for i in range(3):
            ph = (t * 0.8 + i / 3) % 1
            yy = BULB_Y + 50 - ph * 0  # waves rise from the bulb top
            xs = x - 24 + i * 24
            pts = [(xs + 8 * math.sin(ph * 8 + j * 0.9), BULB_Y - 60 - ph * 50 - j * 9) for j in range(6)]
            for a_, b_ in zip(pts, pts[1:]):
                pen.line(mix(SKY, ORANGE, heat * (1 - ph)), a_, b_, 4)
    if cold > 0.3:
        for i in range(3):
            a = i * math.pi / 3 + t
            pen.line(ICE, (x + 58 + math.cos(a) * 14, BULB_Y - 40 + math.sin(a) * 14),
                     (x + 58 - math.cos(a) * 14, BULB_Y - 40 - math.sin(a) * 14), 3)
    if hidden > 0.02:
        pen.text("?", x, BULB_Y, 54, mix(WALL, WHITE, hidden))


def _panel(pen, states, press):
    pen.rect((52, 66, 112), PANEL_X - 46, 420, PANEL_X + 46, 600, r=14)
    for i, on in enumerate(states):
        y = 450 + i * 52
        pen.rect(INK, PANEL_X - 26, y - 16, PANEL_X + 26, y + 16, r=10)
        pen.rect(YEL if on > 0.5 else MUTED, PANEL_X - 22 + (22 if on > 0.5 else 0), y - 12,
                 PANEL_X + (22 if on > 0.5 else 0), y + 12, r=8)
        pen.text(str(i + 1), PANEL_X - 40, y, 18, MUTED)
        if press[i] > 0:
            pen.circle(mix(WALL, WHITE, press[i]), PANEL_X, y, 30 + 20 * (1 - press[i]), 3)


def world_bulbs(pen, t, acts, tl, people):
    hero = people[0]
    n = len(acts)
    cur = max((i for i in range(n) if tl[i][0] <= t), default=0)
    p = (t - tl[cur][0]) / max(0.5, tl[cur][1] - tl[cur][0])
    seen = acts[:cur]
    act = acts[cur]

    light = [0.0, 0.0, 0.0]; heat = [0.0, 0.0, 0.0]; cold = [0.0, 0.0, 0.0]
    sw = [0, 0, 0]; press = [0.0, 0.0, 0.0]; tags = {}
    hidden = 1.0 if acts[0] in ("intro",) else 0.0
    x, facing, walk, reach, wave, scratch, bub = 180, 1, 0.0, None, 0.0, 0.0, None
    door_open, clock = 0.0, None

    # what earlier lines left behind
    if "s1_on" in seen:
        sw[0], light[0], heat[0] = 1, 1, 1
    if "s1off_s2on" in seen:
        sw = [0, 1, 0]; light = [0, 1, 0]; heat = [0.85, 1, 0]
    if "enter_lit" in seen:
        x, door_open, tags[1] = 730, 1, 1
    if "touch_warm" in seen:
        tags[0] = 1
    if "touch_cold" in seen:
        tags[2], cold[2] = 1, 1

    if act == "intro":
        x, walk = 120 + 100 * ease(p * 2), (p * 6 if p < 0.5 else 0)
        hidden = 1
    elif act == "wall":
        x, hidden = 220, 1
        bub = ("Andar kya hai?", ease(p * 3))
    elif act == "once":
        x, hidden = 220, 1
        door_open = 0
        reach = (PANEL_X, 450 + 52 * (int(p * 6) % 3), ease(p * 4))
        press[int(p * 6) % 3] = 1 - (p * 6) % 1
    elif act == "ask":
        x, hidden, scratch = 220, 1, ease(p * 3)
        bub = ("Kaunsa kiska?", ease(p * 3 - 0.2))
    elif act == "hint":
        x, hidden = 220, 1 - ease(p * 2) * 0.6
        heat = [0.9, 0.9, 0.9]
        bub = ("Garmi!", ease(p * 3))
    elif act in ("cta_puzzle", "cta_answer"):
        x = 220 if act == "cta_puzzle" else x
        facing, wave = 1, ease(p * 3)
        hidden = 1 if act == "cta_puzzle" else 0
        bub = ("Comment karo!" if act == "cta_puzzle" else "Agla puzzle Thursday!", ease(p * 3))
    elif act == "s1_on":
        x = 120 + 100 * ease(p * 3)
        walk = p * 9 if p < 0.33 else 0
        k = ease((p - 0.3) * 4)
        reach = (PANEL_X, 450, k)
        if p > 0.45:
            sw[0] = 1
            press[0] = max(0, 1 - (p - 0.45) * 5)
        light[0] = ease((p - 0.45) * 8)
        heat[0] = ease((p - 0.5) * 2)
        clock = ease((p - 0.5) * 2)
    elif act == "s1off_s2on":
        x = 220
        reach = (PANEL_X, 450 if p < 0.5 else 502, ease(p * 4) * (1 if p < 0.95 else 0))
        if p > 0.25:
            sw[0] = 0; light[0] = 1 - ease((p - 0.25) * 8); heat[0] = 1 - 0.15 * ease((p - 0.25) * 2)
            press[0] = max(0, 1 - (p - 0.25) * 5)
        if p > 0.6:
            sw[1] = 1; light[1] = ease((p - 0.6) * 8); heat[1] = ease((p - 0.6) * 2)
            press[1] = max(0, 1 - (p - 0.6) * 5)
    elif act == "enter_lit":
        k = ease(p * 1.8)
        x = 220 + (730 - 220) * k
        walk = p * 14 if 0 < k < 1 else 0
        door_open = ease(p * 4)
        if k >= 1:
            reach = (730, BULB_Y + 50, ease((p - 0.6) * 4))
            tags[1] = ease((p - 0.65) * 4)
    elif act == "touch_warm":
        k = ease(p * 2)
        x = 730 + (590 + 60 - 730) * k
        facing = -1
        walk = p * 10 if 0 < k < 1 else 0
        if k >= 1:
            reach = (590 + 20, BULB_Y + 30, ease((p - 0.5) * 5))
            tags[0] = ease((p - 0.6) * 4)
            bub = ("Garam!", ease((p - 0.55) * 4))
    elif act == "touch_cold":
        k = ease(p * 2)
        x = 650 + (870 - 60 - 650) * k
        walk = p * 10 if 0 < k < 1 else 0
        if k >= 1:
            reach = (870 - 20, BULB_Y + 30, ease((p - 0.5) * 5))
            cold[2] = ease((p - 0.55) * 4)
            tags[2] = ease((p - 0.6) * 4)
            bub = ("Thanda!", ease((p - 0.55) * 4))
    if act == "cta_answer":
        x = 810

    # room
    pen.rect(WALL_D, 440, 120, LW, FLOOR)
    pen.rect(WALL, 0, 120, 400, FLOOR)
    pen.rect(FLOOR_C, 0, FLOOR, LW, LH)
    pen.rect((60, 74, 120), 400, 100, 452, FLOOR)            # the wall
    pen.rect((52, 66, 112), 0, 100, LW, 124)                 # ceiling
    door_h = 300
    pen.rect(INK, 402, FLOOR - door_h, 450, FLOOR)
    dw = 48 * (1 - door_open)
    pen.rect((150, 96, 60), 402, FLOOR - door_h, 402 + dw, FLOOR)
    if dw > 8:
        pen.circle(YEL, 402 + dw - 10, FLOOR - door_h / 2, 5)
    pen.text("BAHAR", 200, 160, 26, MUTED)
    pen.text("ANDAR", 730, 160, 26, MUTED)
    if act == "once":
        pen.pill("Andar sirf 1 baar", 650, 560, 30, INK, RED, back(p * 3))
    for i, bx in enumerate(BULBS_X):
        _bulb(pen, t, bx, light[i], heat[i], cold[i], hidden)
        if i in tags:
            pen.pill(f"S{i + 1}", bx, BULB_Y - 130, 34, INK, (ORANGE, YEL, ICE)[i], back(tags[i]))
    if hidden > 0.05:
        shade = pygame.Surface((int((LW - 452) * SS), int((FLOOR - 124) * SS)), pygame.SRCALPHA)
        shade.fill((8, 12, 26, int(150 * hidden)))
        pen.s.blit(shade, pen.p(452, 124))
    _panel(pen, sw, press)
    if clock is not None and clock > 0:
        cx, cy = 200, 300
        pen.circle(WHITE, cx, cy, 52 * back(clock))
        pen.circle(INK, cx, cy, 46 * back(clock))
        a = -math.pi / 2 + clock * 2 * math.pi * 5
        pen.line(YEL, (cx, cy), (cx + math.cos(a) * 34, cy + math.sin(a) * 34), 6)
        pen.text(f"{int(clock * 5)} min", cx, cy + 82, 30, YEL)
    hip, sh = hero.draw(pen, t, x, facing, walk, reach, wave, scratch=scratch)
    if bub:
        pen.bubble(bub[0], x, sh[1] - 110, bub[1])


# ── world: metro gate ─────────────────────────────────────────────────────

GATE_X = 470


def _gate(pen, t, open_k, reader, label):
    pen.rect((60, 74, 120), GATE_X - 120, FLOOR - 250, GATE_X - 70, FLOOR, r=14)
    pen.rect((60, 74, 120), GATE_X + 70, FLOOR - 250, GATE_X + 120, FLOOR, r=14)
    pen.rect(reader, GATE_X - 116, FLOOR - 250, GATE_X - 74, FLOOR - 220, r=8)
    for side in (-1, 1):
        ang = open_k * math.pi / 2
        bx = GATE_X + side * 70
        ex = bx - side * math.cos(ang) * 64
        ey = FLOOR - 150 - math.sin(ang) * 64
        pen.line(RED if open_k < 0.5 else GREEN, (bx, FLOOR - 150), (ex, ey), 14)
    pen.pill(label, GATE_X, FLOOR - 290, 24, INK, CYAN)


def _cloud(pen, x, y, k, col):
    s = back(k)
    if s <= 0.02:
        return
    for dx, dy, r in ((-40, 10, 34), (0, -6, 44), (44, 10, 32), (0, 20, 30)):
        pen.circle(col, x + dx * s, y + dy * s, r * s)
    pen.text("SERVER", x, y + 8 * s, max(8, int(20 * s)), INK)


def _card(pen, x, y, k, balance, entry):
    if k <= 0.02:
        return
    s = back(k)
    w, h = 300 * s, 190 * s
    pen.rect((40, 120, 200), x - w / 2, y - h / 2, x + w / 2, y + h / 2, r=22 * s)
    pen.rect(YEL, x - w / 2 + 26 * s, y - h / 2 + 34 * s, x - w / 2 + 82 * s, y - h / 2 + 78 * s, r=8 * s)
    if k > 0.7:
        pen.text("METRO CARD", x + 40, y - 64, 22, WHITE)
        pen.text(f"Balance  Rs {balance}", x, y + 6, 30, WHITE)
        pen.text(f"Entry  {entry}", x, y + 50, 24, (210, 230, 255))


def world_metro(pen, t, acts, tl, people):
    hero, others = people[0], people[1:]
    n = len(acts)
    cur = max((i for i in range(n) if tl[i][0] <= t), default=0)
    p = (t - tl[cur][0]) / max(0.5, tl[cur][1] - tl[cur][0])
    act = acts[cur]

    pen.rect(SKY, 0, 0, LW, LH)
    pen.rect(WALL, 0, 200, LW, FLOOR)
    pen.rect(FLOOR_C, 0, FLOOR, LW, LH)
    for i in range(6):                      # platform tiles
        pen.line(mix(FLOOR_C, WHITE, 0.08), (i * 190 - 40, FLOOR + 10), (i * 190 - 120, LH), 3)

    x, walk, reach, wave, open_k, reader, label = 160, 0.0, None, 0.0, 0.0, (40, 50, 80), "ENTRY"
    bub, card_k, balance, entry = None, 0.0, 120, "-"
    queue = 0.0

    if act == "tap":
        k1 = ease(p * 2.5)
        x = 120 + (GATE_X - 200 - 120) * k1
        walk = p * 12 if k1 < 1 else 0
        tap = ease((p - 0.35) * 6)
        reach = (GATE_X - 95, FLOOR - 236, tap * (1 if p < 0.6 else 0))
        if p > 0.45:
            reader, open_k = GREEN, ease((p - 0.45) * 6)
            pen.pill("0.3 sec", GATE_X, 150, 34, INK, YEL, back((p - 0.45) * 4))
        if p > 0.6:
            k2 = ease((p - 0.6) * 3)
            x = GATE_X - 200 + (GATE_X + 260 - (GATE_X - 200)) * k2
            walk = p * 14 if k2 < 1 else 0
    elif act == "no_server":
        x = GATE_X - 160
        _cloud(pen, GATE_X, 120, ease(p * 3), (200, 215, 240))
        k = ease((p - 0.15) * 3)
        for j in range(8):                          # dotted line to server, then a red X
            yy = FLOOR - 260 - j * 40 * k
            if yy > 170:
                pen.circle(MUTED, GATE_X + 8 * math.sin(t * 6 + j), yy, 5)
        if p > 0.45:
            pen.line(RED, (GATE_X - 40, 300), (GATE_X + 40, 380), 10)
            pen.line(RED, (GATE_X + 40, 300), (GATE_X - 40, 380), 10)
        queue = ease((p - 0.2) * 2)
        a = t * 8
        pen.circle(MUTED, GATE_X - 95, FLOOR - 300, 18, 4)
        pen.line(YEL, (GATE_X - 95, FLOOR - 300), (GATE_X - 95 + math.cos(a) * 16, FLOOR - 300 + math.sin(a) * 16), 4)
        bub = ("Itna wait?", ease((p - 0.5) * 4))
    elif act == "chip":
        x = GATE_X - 200
        card_k = ease(p * 3)
        pen.pill("Data card ke chip mein", LW / 2, 150, 28, INK, YEL, back((p - 0.3) * 3))
        entry = "-"
    elif act == "decide":
        kx = ease((p - 0.75) * 4)
        x = GATE_X - 200 + 460 * kx
        walk = p * 14 if 0 < kx < 1 else 0
        label = "EXIT"
        reach = (GATE_X - 95, FLOOR - 236, ease((p - 0.35) * 5) * (1 if p < 0.72 else 0))
        card_k = 1 - ease((p - 0.7) * 6)
        checks = ["Card valid", "Entry mili", "Fare kata"]
        for i, c in enumerate(checks):
            k = back((p - 0.1 - i * 0.18) * 4)
            if k > 0.02:
                y = 120 + i * 56
                pen.circle(GREEN, 640, y, 20 * k)
                pen.line(INK, (630, y), (638, y + 8), 5)
                pen.line(INK, (638, y + 8), (652, y - 8), 5)
                pen.text(c, 760, y, 28, WHITE)
        fare = ease((p - 0.5) * 3)
        balance = int(120 - 22 * fare)
        entry = "Sector 18"
        open_k = ease((p - 0.7) * 5)
        reader = GREEN if p > 0.65 else CYAN
    elif act == "sync":
        x = 820
        _cloud(pen, 760, 150, 1, (200, 215, 240))
        for j in range(5):
            ph = (t * 0.7 + j / 5) % 1
            px = GATE_X + (760 - GATE_X) * ph
            py = FLOOR - 260 + (150 - (FLOOR - 260)) * ph
            pen.rect(YEL, px - 12, py - 9, px + 12, py + 9, r=4)
        pen.pill("Baad mein sync", 300, 150, 28, INK, CYAN, back(p * 3))
        moon = ease(p * 2)
        pen.circle((230, 230, 200), 110, 110 - 40 * moon, 30 * moon)
    elif act == "offline_first":
        x = 820
        pen.pill("1. Local faisla", LW / 2, 140, 34, INK, YEL, back(p * 3))
        pen.pill("2. Sync baad mein", LW / 2, 210, 34, INK, CYAN, back((p - 0.25) * 3))
        open_k = 0.5 + 0.5 * math.sin(t * 3)
    elif act == "cta":
        x, wave = 760, ease(p * 3)
        bub = ("Aapka app?", ease(p * 3))

    _gate(pen, t, open_k, reader, label)
    for i, o in enumerate(others):
        qx = 60 + i * 72 - (1 - queue) * 300
        if queue > 0.02:
            o.draw(pen, t + i, qx, 1, walk=0, look=0)
    _card(pen, LW / 2, 410, card_k, balance, entry)
    hip, sh = hero.draw(pen, t, x, 1, walk, reach, wave)
    if bub:
        pen.bubble(bub[0], x, sh[1] - 110, bub[1])


WORLDS = {"bulbs": world_bulbs, "metro": world_metro}


class Stage:
    def __init__(self, scene, size):
        if not pygame.get_init():
            pygame.init()
        self.sc, self.size = scene, size
        self.surf = pygame.Surface((LW * SS, LH * SS))
        self.people = [Person()] + [Person(shirt=c, scale=0.82) for c in
                                    ((255, 160, 120), (170, 140, 255), (120, 220, 170))]

    def frame(self, t, tl):
        self.surf.fill(SKY)
        WORLDS[self.sc["world"]](Pen(self.surf), t, self.sc["acts"], tl, self.people)
        small = pygame.transform.smoothscale(self.surf, self.size)
        return Image.frombytes("RGB", self.size, pygame.image.tobytes(small, "RGB"))
