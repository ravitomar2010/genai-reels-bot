"""Geometry and motion shared by the two balance puzzle reels (question on Thursday, answer on Sunday), plain Python."""
import math

import gift_shots as S

R = .036                                   # a cricket ball
OX, OY = 0.0, .09                          # the scale stands here
PIVOT, ARM, DROP = .395, .185, .265         # height of the beam, half its length, beam end to pan
ease = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, x)))
GRID = [((n % 3 - 1) * .084, -.150 - (n // 3) * .084) for n in range(9)]          # 1 2 3 / 4 5 6 / 7 8 9, seen from the front
AWAY = (0, 3.0, -3.0)


def settle(t, t0, a, b, w=6.2, k=2.6):
    """Beam angle that swings from a to b after t0 and comes to rest."""
    x = t - t0
    if x <= 0:
        return a
    return b + (a - b) * math.exp(-k * x) * math.cos(w * x)


def nudge(t, t0, g=.05):
    x = t - t0
    return g * math.exp(-3.2 * x) * math.sin(9 * x) if x > 0 else 0.0


def end(side, th):
    """Beam end, side -1 left, +1 right; a positive angle lowers the right side."""
    return OX + side * ARM * math.cos(th), OY, PIVOT - side * ARM * math.sin(th)


def pan(side, th):
    x, y, z = end(side, th)
    return x, y, z - DROP


def seat(n, m):
    """Where ball n of m rests in a pan, from the pan's middle."""
    if m == 1:
        return 0.0, 0.0, R + .0022
    a = math.radians(90 + 120 * n)
    r = R * 1.158
    return r * math.cos(a), r * math.sin(a), R + .0078


def in_pan(side, n, m, th):
    p, s = pan(side, th), seat(n, m)
    return p[0] + s[0], p[1] + s[1], p[2] + s[2]


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def hop(a, b, x, h=.10):
    """Lifted move from a to b while x goes 0..1."""
    k = ease(x)
    p = mix(a, b, k)
    return p[0], p[1], p[2] + h * math.sin(math.pi * k) + 0


def grid(n):
    return GRID[n][0], GRID[n][1], R


def shot(act, k, job):
    return next((s, e) for m, s, e in S.segments(job) if S.SHOTS[m][0] == act and S.nth(m) == k)
