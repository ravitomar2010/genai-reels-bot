"""A richer, game-like stage: lit rooms, soft shadows, a shaded outlined
character and a game screen overlay (level plate, entries left, countdown,
confetti). Drawn in code with pygame, zero cost.

World "bulbs_qa" asks the switches and bulbs puzzle, pauses with a 3-2-1
countdown, then acts out the answer, all in one reel.
"""
import math
import random

import pygame

from game_scene import (LW, LH, SS, Pen, ease, back, mix, WHITE, YEL, CYAN, RED, ORANGE, ICE,
                        GREEN, MUTED, INK, SKIN, HAIR, SHIRT, PANTS, SHOE, _font)

QA_ACTS = {"q_setup", "q_rule", "q_ask", "think", "s1_on", "s1off_s2on",
           "enter_lit", "touch_warm", "touch_cold", "cta"}

FLOOR = 742
OUT = (14, 16, 28)
DIV0, DIV1 = 410, 446               # divider wall between corridor and room
BULBS = (570, 700, 830)
BULB_Y = 400
PANEL = (318, 470)                  # switch panel centre
LAMP = (150, 230)                   # corridor wall lamp
DOOR_TOP = FLOOR - 250

_tex = {}


def _radial(col):
    """A soft round light: col in the middle, black at the edge (cached)."""
    if col not in _tex:
        n = 256
        s = pygame.Surface((n, n))
        s.fill((0, 0, 0))
        for i in range(64, 0, -1):
            f = (i / 64)
            k = (1 - f) ** 1.6
            pygame.draw.circle(s, tuple(int(c * k) for c in col), (n // 2, n // 2), int(n / 2 * f))
        _tex[col] = s
    return _tex[col]


def add_light(lm, col, x, y, r, k):
    if k <= 0.01:
        return
    tex = pygame.transform.smoothscale(_radial(col), (int(2 * r * SS), int(2 * r * SS)))
    if k < 0.999:
        v = int(255 * max(0.0, min(1.0, k)))
        tex.fill((v, v, v), special_flags=pygame.BLEND_MULT)
    lm.blit(tex, (int((x - r) * SS), int((y - r) * SS)), special_flags=pygame.BLEND_ADD)


class Hero:
    """Outlined, shaded cartoon character with expressions. Feet at (x, y)."""

    def __init__(self, shirt=(64, 156, 255), scale=0.9):
        self.shirt, self.k = shirt, scale

    def draw(self, pen, t, x, y=FLOOR, facing=1, walk=0.0, reach=None, wave=0.0,
             scratch=0.0, face="smile", jump=0.0):
        for outline in (True, False):
            self._draw(pen, t, x, y - jump, facing, walk, reach, wave, scratch, face, outline)

    def _draw(self, pen, t, x, y, facing, walk, reach, wave, scratch, face, outline):
        k = self.k
        o = 7 * k if outline else 0
        C = (lambda c: OUT) if outline else (lambda c: c)
        if not outline:
            sh = pygame.Surface((int(120 * k * SS), int(26 * k * SS)), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (0, 0, 0, 110), sh.get_rect())
            pen.s.blit(sh, pen.p(x - 60 * k, FLOOR - 8 * k))
        bob = -abs(math.sin(walk * math.pi)) * 6 * k if walk else 1.5 * math.sin(t * 2.4) * k
        hip = (x, y - 118 * k + bob)
        shy = hip[1] - 116 * k
        ph = walk * math.pi
        for side in (-1, 1):
            a = 0.5 * math.sin(ph + (0 if side > 0 else math.pi)) if walk else 0.0
            bend = max(0.0, -math.sin(ph + (0 if side > 0 else math.pi))) * 0.7 if walk else 0
            hx = x + side * 13 * k
            knee = (hx + math.sin(a) * 60 * k, hip[1] + math.cos(a) * 60 * k)
            foot = (knee[0] + math.sin(a - bend * facing) * 56 * k, knee[1] + math.cos(a - bend * facing) * 56 * k)
            col = PANTS if side == facing else mix(PANTS, INK, 0.25)
            pen.line(C(col), (hx, hip[1]), knee, 26 * k + o)
            pen.line(C(col), knee, foot, 24 * k + o)
            pen.rect(C(SHOE), foot[0] - 16 * k + facing * 8 * k - o / 2, foot[1] - 9 * k - o / 2,
                     foot[0] + 24 * k + facing * 8 * k + o / 2, foot[1] + 11 * k + o / 2, r=9 * k)
        # back arm first, torso, then front arm
        arms = []
        for side in (-facing, facing):
            s0 = (x + side * 34 * k, shy + 16 * k)
            front = side == facing
            if front and reach is not None:
                tx, ty, rk = reach
                dx, dy = tx - s0[0], ty - s0[1]
                d = math.hypot(dx, dy) or 1
                L = min(d, 130 * k)
                full = (s0[0] + dx / d * L, s0[1] + dy / d * L)
                rest = (s0[0] + side * 8 * k, s0[1] + 100 * k)
                hand = (rest[0] + (full[0] - rest[0]) * rk, rest[1] + (full[1] - rest[1]) * rk)
                elbow = ((s0[0] + hand[0]) / 2 + side * 12 * k * (1 - rk), (s0[1] + hand[1]) / 2 + 10 * k)
            elif front and wave > 0:
                elbow = (s0[0] + side * 46 * k * wave, s0[1] - 30 * k * wave + 50 * k * (1 - wave))
                ang = -math.pi / 2 + 0.5 * math.sin(t * 12) * wave
                hand = (elbow[0] + math.cos(ang) * 50 * k, elbow[1] + math.sin(ang) * 50 * k)
            elif not front and scratch > 0:
                elbow = (s0[0] + side * 48 * k * scratch, s0[1] + 6 * k)
                hand = (x + side * 24 * k + 4 * math.sin(t * 20) * scratch,
                        shy - 72 * k * scratch + 92 * k * (1 - scratch))
            else:
                sw = 0.45 * math.sin(ph + (math.pi if side > 0 else 0)) if walk else 0.05 * math.sin(t * 2)
                elbow = (s0[0] + math.sin(sw) * 52 * k + side * 4 * k, s0[1] + math.cos(sw) * 52 * k)
                hand = (elbow[0] + math.sin(sw * 1.4) * 50 * k, elbow[1] + math.cos(sw * 1.4) * 50 * k)
            arms.append((front, s0, elbow, hand))

        def arm(front, s0, elbow, hand):
            col = self.shirt if front else mix(self.shirt, INK, 0.3)
            pen.line(C(col), s0, elbow, 23 * k + o)
            pen.line(C(SKIN if front else mix(SKIN, INK, 0.2)), elbow, hand, 18 * k + o)
            pen.circle(C(SKIN), hand[0], hand[1], 12 * k + o / 2)

        arm(*arms[0])
        # torso with shading and a collar
        pen.rect(C(self.shirt), x - 42 * k - o / 2, shy - 8 * k - o / 2, x + 42 * k + o / 2, hip[1] + 16 * k + o / 2, r=30 * k)
        if not outline:
            pen.rect(mix(self.shirt, WHITE, 0.25), x - 30 * k * facing - 8 * k, shy + 6 * k,
                     x - 30 * k * facing + 8 * k, hip[1] - 6 * k, r=8 * k)
            pen.rect(mix(self.shirt, INK, 0.25), x + 22 * k * facing - 10 * k, shy + 4 * k,
                     x + 22 * k * facing + 14 * k, hip[1] + 8 * k, r=10 * k)
            pen.rect(mix(PANTS, INK, 0.1), x - 42 * k, hip[1] - 4 * k, x + 42 * k, hip[1] + 16 * k, r=8 * k)
            pen.rect(YEL, x - 8 * k, hip[1] - 2 * k, x + 8 * k, hip[1] + 12 * k, r=3 * k)
            pen.poly(mix(self.shirt, WHITE, 0.45), [(x - 16 * k, shy - 6 * k), (x, shy + 14 * k), (x + 16 * k, shy - 6 * k)])
        arm(*arms[1])
        # head
        hx, hy = x + facing * 3 * k, shy - 54 * k
        pen.rect(C(SKIN), x - 11 * k - o / 2, shy - 24 * k, x + 11 * k + o / 2, shy + 4 * k)
        pen.circle(C(SKIN), hx, hy, 44 * k + o / 2)
        pen.circle(C(SKIN), hx - facing * 40 * k, hy + 4 * k, 11 * k + o / 2)      # ear
        if outline:
            pen.circle(OUT, hx - facing * 4 * k, hy - 20 * k, 42 * k + o / 2)
            return
        pen.circle(mix(SKIN, INK, 0.15), hx - facing * 40 * k, hy + 4 * k, 6 * k)
        pen.circle(HAIR, hx - facing * 4 * k, hy - 20 * k, 42 * k)
        pen.circle(SKIN, hx + facing * 8 * k, hy + 8 * k, 38 * k)
        pen.circle(mix(HAIR, WHITE, 0.18), hx - facing * 18 * k, hy - 46 * k, 9 * k)
        ex = hx + facing * 12 * k
        blink = (t % 3.3) < 0.12
        for dxe in (-15, 15):
            cx = ex + dxe * k
            if blink:
                pen.line(INK, (cx - 6 * k, hy + 2 * k), (cx + 6 * k, hy + 2 * k), 3 * k)
            else:
                pen.circle(WHITE, cx, hy + 2 * k, 9 * k)
                pen.circle(INK, cx + facing * 3 * k, hy + 3 * k, 5 * k)
                pen.circle(WHITE, cx + facing * 4 * k, hy + 1 * k, 1.6 * k)
            lift = 6 * k if face in ("o", "think") else 0
            pen.line(mix(HAIR, SKIN, 0.2), (cx - 8 * k, hy - 14 * k - lift), (cx + 8 * k, hy - 16 * k - lift), 4 * k)
        pen.circle(mix(SKIN, RED, 0.25), ex - 22 * k, hy + 18 * k, 7 * k)
        pen.circle(mix(SKIN, RED, 0.25), ex + 22 * k, hy + 18 * k, 7 * k)
        if face == "o":
            pen.circle(INK, ex, hy + 24 * k, 8 * k)
        elif face == "think":
            pen.line(INK, (ex - 8 * k, hy + 24 * k), (ex + 9 * k, hy + 21 * k), 4 * k)
        else:
            pygame.draw.arc(pen.s, INK, pygame.Rect(*pen.p(ex - 13 * k, hy + 10 * k), int(26 * k * SS), int(20 * k * SS)),
                            math.pi * 1.1, math.pi * 1.9, int(4 * k * SS))


def _bulb_glass(pen, t, x, light, heat, cold, hidden, swing):
    bx = x + swing
    pen.line((70, 74, 90), (x, 142), (bx, BULB_Y - 48), 4)
    pen.rect((150, 156, 170), bx - 16, BULB_Y - 54, bx + 16, BULB_Y - 30, r=5)
    for i in range(3):
        pen.line((110, 114, 130), (bx - 15, BULB_Y - 48 + i * 7), (bx + 15, BULB_Y - 48 + i * 7), 2)
    glass = mix((60, 66, 88), (255, 236, 160), light)
    glass = mix(glass, ORANGE, heat * (1 - light) * 0.8)
    glass = mix(glass, ICE, cold * 0.8)
    pen.circle(glass, bx, BULB_Y, 34)
    if light > 0.1:
        pen.circle(mix(glass, WHITE, 0.8), bx, BULB_Y + 2, 14 * light)
    if heat > 0.2 and light < 0.5:
        pen.line(mix(glass, (255, 210, 120), heat), (bx - 8, BULB_Y + 6), (bx + 8, BULB_Y + 6), 3)
    pen.circle(mix(glass, WHITE, 0.6), bx - 12, BULB_Y - 12, 7)
    if hidden > 0.05:
        pen.text("?", bx, BULB_Y + 2, 46, mix((30, 34, 50), WHITE, hidden))


def _scene(pen, t, st):
    """Everything that gets lit: rooms, props, hero."""
    s = pen
    # corridor (BAHAR): warm wall, wainscot, picture, plant
    s.rect((88, 84, 100), 30, 142, DIV0, FLOOR)
    s.rect((70, 66, 84), 30, 560, DIV0, FLOOR)
    s.rect((110, 104, 122), 30, 552, DIV0, 562)
    s.rect((60, 48, 40), 62, 300, 196, 400, r=4)
    s.rect((150, 190, 220), 70, 308, 188, 392, r=2)
    s.poly((90, 140, 110), [(76, 392), (120, 330), (150, 360), (186, 392)])
    s.circle((250, 230, 160), 160, 330, 12)
    s.rect((120, 76, 56), 60, FLOOR - 70, 110, FLOOR, r=6)
    for i, a in enumerate((-0.6, -0.2, 0.25, 0.6)):
        s.line((60, 140, 90), (85, FLOOR - 70), (85 + math.sin(a + 0.05 * math.sin(t + i)) * 60, FLOOR - 70 - math.cos(a) * 80), 9)
    # lamp
    s.rect((60, 60, 70), LAMP[0] - 8, LAMP[1] - 30, LAMP[0] + 8, LAMP[1] - 10)
    s.poly((230, 200, 140), [(LAMP[0] - 34, LAMP[1] + 10), (LAMP[0] + 34, LAMP[1] + 10),
                             (LAMP[0] + 18, LAMP[1] - 16), (LAMP[0] - 18, LAMP[1] - 16)])
    # room (ANDAR): wallpaper stripes and skirting
    s.rect((70, 80, 112), DIV1, 142, 930, FLOOR)
    for i in range(DIV1 + 20, 930, 44):
        s.rect((76, 87, 120), i, 142, i + 18, FLOOR)
    s.rect((50, 56, 80), DIV1, FLOOR - 24, 930, FLOOR)
    # floors with depth: planks in front
    for x0, x1 in ((30, DIV0), (DIV1, 930)):
        s.rect((96, 70, 54), x0, FLOOR, x1, FLOOR + 46)
        for i in range(x0, x1, 70):
            s.line((76, 54, 42), (i, FLOOR + 2), (i - 14, FLOOR + 46), 2)
        s.rect((120, 90, 70), x0, FLOOR, x1, FLOOR + 4)
    # ceiling, divider wall, door
    s.rect((54, 58, 74), 30, 122, 930, 142)
    s.rect((96, 100, 118), DIV0, 142, DIV1, FLOOR)
    s.rect((24, 22, 30), DIV0 + 2, DOOR_TOP, DIV1 - 2, FLOOR)
    dw = (DIV1 - DIV0 - 4) * (1 - st["door"])
    if dw > 2:
        s.rect((150, 100, 64), DIV0 + 2, DOOR_TOP, DIV0 + 2 + dw, FLOOR)
        s.rect((130, 86, 54), DIV0 + 6, DOOR_TOP + 14, DIV0 + dw - 2, DOOR_TOP + 110, r=3)
        s.rect((130, 86, 54), DIV0 + 6, DOOR_TOP + 126, DIV0 + dw - 2, FLOOR - 16, r=3)
        s.circle(YEL, DIV0 + dw - 8, DOOR_TOP + 130, 4)
    # switch panel
    px, py = PANEL
    s.rect((210, 214, 222), px - 40, py - 80, px + 40, py + 80, r=10)
    s.rect((180, 184, 194), px - 34, py - 74, px + 34, py + 74, r=8)
    for i, on in enumerate(st["sw"]):
        yy = py - 48 + i * 48
        s.rect((90, 94, 106), px - 16, yy - 18, px + 16, yy + 18, r=6)
        s.rect(YEL if on else (240, 240, 246), px - 12, yy - 16 + (0 if on else 14), px + 12, yy + (0 if on else 16), r=5)
        s.text(str(i + 1), px - 28, yy, 16, (90, 94, 106))
    for i, bx in enumerate(BULBS):
        s.line((70, 74, 90), (bx, 142), (bx, BULB_Y - 48), 4)
    st["hero"].draw(s, t, st["x"], facing=st["facing"], walk=st["walk"], reach=st["reach"],
                    wave=st["wave"], scratch=st["scratch"], face=st["face"], jump=st["jump"])


def _state(t, acts, tl):
    n = len(acts)
    cur = max((i for i in range(n) if tl[i][0] <= t), default=0)
    p = (t - tl[cur][0]) / max(0.5, tl[cur][1] - tl[cur][0])
    seen, act = acts[:cur], acts[cur]
    st = dict(light=[0.0] * 3, heat=[0.0] * 3, cold=[0.0] * 3, sw=[0, 0, 0], tags={}, hidden=1.0,
              x=150.0, facing=1, walk=0.0, reach=None, wave=0.0, scratch=0.0, face="smile", jump=0.0,
              door=0.0, clock=None, bub=None, entries=1, count=None, confetti=None, press=None, act=act, p=p)
    if "s1_on" in seen:
        st.update(sw=[1, 0, 0], light=[1, 0, 0], heat=[1, 0, 0])
    if "s1off_s2on" in seen:
        st.update(sw=[0, 1, 0], light=[0, 1, 0], heat=[0.85, 1, 0])
    if "enter_lit" in seen:
        st.update(x=700.0, door=1.0, entries=0, hidden=0.0)
        st["tags"][1] = 1
    if "touch_warm" in seen:
        st["tags"][0] = 1
    if "touch_cold" in seen:
        st["tags"][2] = 1
        st["cold"][2] = 1
    if "think" in seen or act in ("s1_on", "s1off_s2on"):
        st["x"] = 236.0
    if act == "q_setup":
        k = ease(p * 1.6)
        st.update(x=110 + 126 * k, walk=p * 12 if k < 1 else 0)
    elif act == "q_rule":
        st["x"] = 236
        i = int(p * 7) % 3
        st.update(reach=(PANEL[0] - 12, PANEL[1] - 48 + 48 * i, ease(p * 5)), press=i)
        st["sw"][i] = 1 if (p * 7) % 1 < 0.5 else 0
    elif act == "q_ask":
        st.update(x=236, scratch=ease(p * 3), face="think", bub=("Kaunsa kiska?", ease(p * 3 - 0.2)))
    elif act == "think":
        st.update(x=236, face="think", scratch=1.0, count=p)
    elif act == "s1_on":
        st.update(reach=(PANEL[0] - 12, PANEL[1] - 48, ease(p * 4) * (1 if p < 0.9 else 0)))
        if p > 0.2:
            st["sw"][0] = 1
            st["light"][0] = ease((p - 0.2) * 6)
            st["heat"][0] = ease((p - 0.3) * 1.6)
            st["clock"] = ease((p - 0.25) * 1.4)
    elif act == "s1off_s2on":
        st.update(reach=(PANEL[0] - 12, PANEL[1] - 48 if p < 0.5 else PANEL[1], ease(p * 4) * (1 if p < 0.92 else 0)))
        if p > 0.25:
            st["sw"][0] = 0
            st["light"][0] = 1 - ease((p - 0.25) * 6)
            st["heat"][0] = 1 - 0.15 * ease((p - 0.25) * 2)
        if p > 0.55:
            st["sw"][1] = 1
            st["light"][1] = ease((p - 0.55) * 6)
            st["heat"][1] = ease((p - 0.6) * 2)
    elif act == "enter_lit":
        k = ease(p * 1.7)
        st.update(x=236 + (700 - 236) * k, walk=p * 15 if 0 < k < 1 else 0, door=ease(p * 4))
        st["hidden"] = 1 - ease((p - 0.15) * 3)
        st["entries"] = 0 if p > 0.3 else 1
        if k >= 1:
            st.update(reach=(BULBS[1], BULB_Y + 40, ease((p - 0.6) * 4)), face="o")
            st["tags"][1] = ease((p - 0.62) * 4)
    elif act == "touch_warm":
        k = ease(p * 2)
        st.update(x=700 + (630 - 700) * k, facing=-1, walk=p * 10 if 0 < k < 1 else 0)
        if k >= 1:
            st.update(reach=(BULBS[0] + 14, BULB_Y + 30, ease((p - 0.5) * 5)), face="o",
                      bub=("Garam!", ease((p - 0.55) * 4)), jump=12 * max(0, math.sin((p - 0.55) * 18)) * (p < 0.75))
            st["tags"][0] = ease((p - 0.6) * 4)
    elif act == "touch_cold":
        k = ease(p * 2)
        st.update(x=630 + (770 - 630) * k, walk=p * 10 if 0 < k < 1 else 0)
        if k >= 1:
            st.update(reach=(BULBS[2] - 14, BULB_Y + 30, ease((p - 0.5) * 5)), bub=("Thanda!", ease((p - 0.55) * 4)))
            st["cold"][2] = ease((p - 0.55) * 4)
            st["tags"][2] = ease((p - 0.6) * 4)
    elif act == "cta":
        st.update(x=700, wave=ease(p * 3), face="smile", jump=14 * abs(math.sin(p * 9)) * (p < 0.4),
                  confetti=p, bub=("Sahi socha tha?", ease(p * 3)))
    return st


def _hud(pen, t, st):
    pen.rect((10, 14, 28), 30, 30, 330, 92, r=18)
    pen.rect(YEL, 30, 30, 92, 92, r=18)
    pen.text("Lv1", 61, 61, 24, INK)
    pen.text("BRAIN GYM", 112, 52, 22, WHITE, center=False)
    pen.text("Switch & Bulb", 112, 76, 18, MUTED, center=False)
    pen.rect((10, 14, 28), 690, 30, 930, 92, r=18)
    pen.text("ENTRY", 740, 61, 22, MUTED)
    col = GREEN if st["entries"] else RED
    pulse = 1 + 0.12 * math.sin(t * 8) if st["entries"] else 1
    pen.rect(col, 800, 44, 800 + 34 * pulse, 78, r=6)
    pen.rect(INK, 820, 58, 826, 64)
    pen.text(f"x{st['entries']}", 880, 61, 30, col)


def _countdown(pen, p):
    shade = pygame.Surface((LW * SS, LH * SS), pygame.SRCALPHA)
    shade.fill((4, 6, 14, int(170 * ease(p * 4))))
    pen.s.blit(shade, (0, 0))
    n = 3 - min(2, int(p * 3))
    q = (p * 3) % 1
    cx, cy = LW / 2, LH / 2 - 30
    pen.circle((40, 46, 70), cx, cy, 130, 14)
    pts = [(cx + math.cos(-math.pi / 2 + a / 40 * 2 * math.pi * (1 - q)) * 130,
            cy + math.sin(-math.pi / 2 + a / 40 * 2 * math.pi * (1 - q)) * 130) for a in range(41)]
    for a_, b_ in zip(pts, pts[1:]):
        pen.line(YEL, a_, b_, 14)
    pen.text(str(n), cx, cy, int(110 * back(q * 3)) or 1, WHITE)
    pen.pill("PAUSE KARO, SOCHO!", cx, cy + 200, 34, INK, YEL, back(p * 4))


def _confetti(pen, p):
    rnd = random.Random(7)
    for i in range(90):
        x0 = rnd.uniform(60, LW - 60)
        vy = rnd.uniform(180, 420)
        sp = rnd.uniform(-2, 2)
        col = rnd.choice((YEL, CYAN, RED, GREEN, ORANGE, WHITE))
        tt = p * 4 - rnd.uniform(0, 0.4)
        if tt <= 0:
            continue
        y = 120 + vy * tt - 30 * math.sin(tt * 3)
        x = x0 + 40 * math.sin(tt * 4 + i)
        if y > FLOOR:
            continue
        a = tt * 6 * sp
        w, h = 12, 6
        pts = [(x + math.cos(a) * w - math.sin(a) * h, y + math.sin(a) * w + math.cos(a) * h),
               (x - math.cos(a) * w - math.sin(a) * h, y - math.sin(a) * w + math.cos(a) * h),
               (x - math.cos(a) * w + math.sin(a) * h, y - math.sin(a) * w - math.cos(a) * h),
               (x + math.cos(a) * w + math.sin(a) * h, y + math.sin(a) * w - math.cos(a) * h)]
        pen.poly(col, pts)


class QAWorld:
    def __init__(self):
        self.hero = Hero()
        self.lm = pygame.Surface((LW * SS, LH * SS))

    def draw(self, surf, t, acts, tl):
        st = _state(t, acts, tl)
        st["hero"] = self.hero
        pen = Pen(surf)
        surf.fill((8, 10, 20))
        _scene(pen, t, st)
        # lighting: ambient, the corridor lamp, then each bulb, clipped to its room
        lm = self.lm
        lm.fill((44, 46, 64))
        lm.set_clip(pygame.Rect(*pen.p(30, 122), int((DIV0 - 30) * SS), int((FLOOR + 50 - 122) * SS)))
        add_light(lm, (255, 214, 150), LAMP[0], LAMP[1] + 60, 470, 1.0)
        lm.set_clip(pygame.Rect(*pen.p(DIV1, 122), int((930 - DIV1) * SS), int((FLOOR + 50 - 122) * SS)))
        for i, bx in enumerate(BULBS):
            add_light(lm, (255, 226, 150), bx, BULB_Y, 520, st["light"][i])
            add_light(lm, (255, 120, 40), bx, BULB_Y, 160, st["heat"][i] * (1 - st["light"][i]) * 0.6)
        if st["door"] > 0 and max(st["light"]) > 0.5:
            add_light(lm, (255, 214, 150), DIV1 + 40, FLOOR - 120, 220, 0.6 * st["door"])
        lm.set_clip(None)
        if st["hidden"] > 0.02:     # the viewer can't see in until the door opens
            dark = pygame.Surface(((930 - DIV1) * SS, (FLOOR + 50 - 142) * SS))
            v = int(255 * (1 - 0.65 * st["hidden"]))
            dark.fill((v, v, v))
            lm.blit(dark, pen.p(DIV1, 142), special_flags=pygame.BLEND_MULT)
        surf.blit(lm, (0, 0), special_flags=pygame.BLEND_MULT)
        # emissive things on top of the lighting
        for i, bx in enumerate(BULBS):
            swing = 3 * math.sin(t * 1.3 + i)
            if st["light"][i] > 0.02:
                pen.glow((255, 220, 120), bx + swing, BULB_Y, 120, st["light"][i])
            _bulb_glass(pen, t, bx, st["light"][i], st["heat"][i], st["cold"][i], st["hidden"], swing)
            if st["heat"][i] > 0.2 and st["light"][i] < 0.5:
                for j in range(3):
                    ph = (t * 0.8 + j / 3) % 1
                    pts = [(bx - 20 + j * 20 + 7 * math.sin(ph * 8 + m), BULB_Y - 54 - ph * 50 - m * 8) for m in range(6)]
                    for a_, b_ in zip(pts, pts[1:]):
                        pen.line(mix((70, 80, 112), ORANGE, st["heat"][i] * (1 - ph)), a_, b_, 4)
            if st["cold"][i] > 0.3:
                for j in range(3):
                    a = j * math.pi / 3 + t
                    pen.line(ICE, (bx + 54 + math.cos(a) * 14, BULB_Y - 36 + math.sin(a) * 14),
                             (bx + 54 - math.cos(a) * 14, BULB_Y - 36 - math.sin(a) * 14), 3)
            if i in st["tags"]:
                pen.pill(f"Switch {i + 1}", bx, BULB_Y + 82, 24, INK, (ORANGE, YEL, ICE)[i], back(st["tags"][i]))
        pen.glow((255, 214, 150), LAMP[0], LAMP[1] - 2, 60, 0.9)
        # dust in the light
        for j in range(18):
            rx = (math.sin(j * 12.9) * 0.5 + 0.5)
            ry = ((t * 0.04 * (1 + j % 3) + j * 0.137) % 1)
            if max(st["light"]) > 0.5:
                x = DIV1 + 20 + rx * 460
                y = 160 + ry * 560
                pen.circle((255, 236, 180), x, y, 2.2)
        if st["clock"]:
            c = st["clock"]
            cx, cy = 240, 200
            pen.circle(WHITE, cx, cy, 48 * back(c))
            pen.circle(INK, cx, cy, 42 * back(c))
            a = -math.pi / 2 + c * 2 * math.pi * 5
            pen.line(YEL, (cx, cy), (cx + math.cos(a) * 30, cy + math.sin(a) * 30), 6)
            pen.pill(f"{min(5, int(c * 5.2))} min", cx, cy + 76, 26, INK, YEL, back(c * 2))
        if st["press"] is not None:
            yy = PANEL[1] - 48 + 48 * st["press"]
            r = 24 + 26 * ((st["p"] * 7) % 1)
            pen.circle(mix(WHITE, YEL, 0.5), PANEL[0], yy, r, 3)
        if st["act"] == "q_rule":
            pen.pill("Andar sirf 1 baar!", 690, 600, 30, INK, RED, back(st["p"] * 3))
        if st["act"] == "q_setup":
            pen.pill("Bahar se andar kuch nahi dikhta", 690, 600, 24, INK, CYAN, back((st["p"] - 0.3) * 3))
        if st["bub"]:
            bx = st["x"]
            pen.bubble(st["bub"][0], bx, FLOOR - 340, st["bub"][1])
        _hud(pen, t, st)
        if st["count"] is not None:
            _countdown(pen, st["count"])
        if st["confetti"] is not None:
            _confetti(pen, st["confetti"])
