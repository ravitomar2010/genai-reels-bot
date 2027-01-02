"""Edit decision list and object moves of the photo grouping reel, in plain Python: picture, graphics and
sound all read the same shots, photo positions and word times."""
import math
import random

import gift_shots as S
from gift_shots import FULL_RATE, cue, nth, pose, project, segments, shot_of, span, wanted  # noqa: F401

W, H = .092, .092 * 1336 / 996                       # a print on the table, metres
CARD0 = ((.0, -.168, .238), (.0, .027, .058))        # opening pose = last pose
S.SHOTS[:] = [
    ("hook", 0, (3, .2), "table", CARD0[0], (.012, -.140, .214), CARD0[1], (.0, .031, .061), 36, (0, .03, .06), (0, .03, .06), 4.0, ("heap",), "drift"),
    ("hook", (3, .2), (10, .55), "table", (.052, -.095, .205), (.030, -.080, .194), (.0, .040, .064), (.0, .042, .065), 36, (0, .045, .065), (0, .045, .065), 3.5, ("heap",), "snap"),
    ("hook", (10, .55), 1, "table", (.02, -.30, .42), (.0, -.44, .76), (.0, .06, .02), (.0, .135, .0), 34, (0, .05, .02), (0, .12, .01), 5.6, ("heap",), "snap"),
    ("test", 0, (3, .2), "table", (-.19, -.24, .17), (.12, -.25, .18), (-.06, .0, .0), (.055, .0, .0), 36, (-.04, -.02, .0), (.04, -.02, .0), 4.0, ("quad",), "glide"),
    ("test", (3, .2), (11, .5), "table", (.03, -.25, .40), (.0, -.19, .45), (.0, -.004, 0), (.0, -.002, 0), 36, (0, 0, 0), (0, 0, 0), 6.0, ("quad",), "snap"),
    ("test", (11, .5), .76, "table", (-.13, -.25, .385), (.13, -.24, .385), (-.006, -.004, .0), (.006, -.004, .0), 36, (0, .0, 0), (0, .0, 0), 6.0, ("quad",), "glide"),
    ("test", .76, 1, "table", (.0, -.23, .475), (.0, -.18, .43), (.0, -.002, 0), (.0, -.002, 0), 36, (0, 0, 0), (0, 0, 0), 6.0, ("quad",), "push"),
    ("flip", 0, (4, .2), "table", (-.15, -.10, .17), (-.11, -.07, .155), (-.055, .078, .0), (-.053, .082, .0), 36, (-.053, .08, .0), (-.053, .08, .0), 3.5, ("quad",), "snap"),
    ("flip", (4, .2), (9, .5), "table", (.17, -.27, .22), (.05, -.28, .29), (.0, .0, .02), (.0, .0, .01), 36, (0, -.05, .03), (0, -.05, .01), 5.0, ("quad",), "glide"),
    ("flip", (9, .5), (16, .8), "table", (.0, -.25, .41), (.0, -.18, .45), (.0, -.004, 0), (.0, -.002, 0), 36, (0, 0, 0), (0, 0, 0), 6.0, ("quad",), "snap"),
    ("flip", (16, .8), 1, "table", (-.08, -.28, .32), (.0, -.225, .42), (.0, -.004, .01), (.0, -.004, 0), 36, (0, 0, .01), (0, 0, 0), 5.6, ("quad",), "glide"),
    ("map", 0, (6, .55), "table", (.0, -.24, .44), (.0, -.18, .55), (.0, .010, 0), (.006, .004, 0), 36, (0, 0, 0), (0, 0, 0), 6.0, ("map",), "glide"),
    ("map", (6, .55), 1, "table", (.16, -.33, .33), (.05, -.34, .41), (.012, -.028, .0), (.010, -.022, .0), 36, (0, -.04, 0), (0, -.02, 0), 5.0, ("map",), "snap"),
    ("pile", 0, (6, .55), "table", (-.12, -.31, .32), (-.03, -.29, .40), (.012, -.028, .0), (.010, -.026, .0), 36, (0, -.02, 0), (0, -.01, 0), 5.0, ("map",), "glide"),
    ("pile", (6, .55), 1, "table", (-.214, -.118, .16), (-.149, -.088, .165), (-.074, .070, .006), (-.074, .072, .006), 36, (-.074, .062, .01), (-.074, .062, .01), 3.5, ("map",), "snap"),
    ("night", 0, (10, .65), "night", (.05, -.17, .20), (.02, -.145, .205), (.0, .006, .0), (.0, .008, .0), 36, (0, 0, .01), (0, 0, .01), 4.5, ("phone",), "snap"),
    ("night", (10, .65), 1, "night", (.06, -.27, .19), (.02, -.36, .21), (.0, .03, .03), (.01, .075, .045), 34, (0, 0, .01), (0, .0, .01), 4.0, ("phone",), "snap"),
    ("loop", 0, (8, .65), "night", (-.05, -.13, .19), (-.02, -.115, .175), (.0, .018, .0), (.0, .020, .0), 36, (0, .01, .01), (0, .01, .01), 4.5, ("phone",), "snap"),
    ("loop", (8, .65), 1, "table", (.03, -.46, .70), CARD0[0], (.0, .12, .0), CARD0[1], 36, (0, .08, .03), (0, .03, .06), 4.0, ("heap",), "land"),
]
SHOTS = S.SHOTS

ease = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, x)))

# ---- photos: (who, photo number)
HERO = ("mummy", 3)
_r = random.Random(11)
HEAP = []                                            # (who, k, x, y, z, turn, tilt x, tilt y)


PROPS = [(-.25, .33, "brass_vase_03"), (.27, .44, "tea_set_01")]                 # no prints under these


def _heap():
    who = ["papa", "dadi", "bhai", "papa", "bhai", "dadi", "maasi", "papa", "bhai", "mummy"]
    n = -1
    while n < 119:
        n += 1
        a, q = _r.uniform(0, 6.283), math.sqrt(_r.random())
        w = who[n % len(who)]
        x, y = math.cos(a) * q * .42, .10 + math.sin(a) * q * .50
        if any(math.hypot(x - u, y - v) < .135 for u, v, _ in PROPS):
            continue
        HEAP.append((w, _r.randrange(6), x, y, .001 + n * .00030, _r.uniform(-3.1, 3.1) if n < 70 else _r.uniform(-.8, .8), _r.uniform(-.014, .014), _r.uniform(-.014, .014)))
    top = [(-.125, .060), (.118, .085), (-.015, .205), (-.165, .245), (.150, .285), (.020, .385), (-.120, .430), (.170, -.075), (-.155, -.095)]
    lay = ["mummy", "papa", "mummy", "bhai", "mummy", "dadi", "mummy", "mummy", "dadi"]
    for n, ((x, y), w) in enumerate(zip(top, lay)):
        HEAP.append((w, n % 6, x, y, .0395 + n * .0006, _r.uniform(-.42, .42), _r.uniform(-.012, .012), _r.uniform(-.012, .012)))
    HEAP.append((*HERO, .0, .030, .0600, math.radians(-3), math.radians(20), 0.0))


_heap()
QUAD = [("mummy", 0), ("maasi", 0), ("papa", 0), ("mummy", 1)]
GX, GY = .0505, .0665
QPOS = [(-GX, GY + .002), (GX, GY - .001), (-GX - .001, -GY), (GX + .001, -GY + .001)]
QROT = [.018, -.022, -.015, .020]
MK = .70                                             # the map uses smaller prints
MAP = [("mummy", 0), ("papa", 1), ("dadi", 0), ("papa", 0), ("mummy", 1), ("mummy", 4), ("dadi", 1), ("mummy", 2), ("papa", 2)]
CENTRE = {"mummy": (-.074, .072), "papa": (.098, .052), "dadi": (.006, -.112)}
NEAR = {"mummy": [(-.036, .046), (.034, .047), (-.033, -.047), (.037, -.045)], "papa": [(-.022, .052), (.026, -.003), (-.020, -.050)], "dadi": [(-.036, .002), (.036, -.003)]}


def flip(n, t, job):
    """Turn of photo n of the four: 0 shows the picture, 1 shows the numbers."""
    a = cue(job, "flip", 4, .2) + .08 + n * .16
    k = ease((t - a) / .55)
    if n in (0, 3):                                  # the matching pair turns back for the payoff
        k -= ease((t - cue(job, "flip", 16, .8) - .02 - (n == 3) * .22) / .50)
    return k


def moves(t, job):
    """How far the nine photos are: mixed up, near their own kind, in piles."""
    a, b = cue(job, "map", 1, .1), cue(job, "pile", 2, .2)
    return [ease((t - a - .07 * n) / .9) for n in range(9)], [ease((t - b - .06 * n) / .7) for n in range(9)]


def quad(n, t, job):
    """Position, turn, tilt x, tilt y of one of the four photos."""
    k = flip(n, t, job)
    lift = math.sin(math.pi * k) if 0 < k < 1 else 0
    return (*QPOS[n], .001 + .0016 * k + .052 * lift), QROT[n], -.20 * lift, math.pi * k


def mapped(n, t, job):
    who = MAP[n][0]
    m, p = moves(t, job)
    i = [q for q, w in enumerate(MAP) if w[0] == who].index(n)
    r = random.Random(n * 13 + 5)
    x0, y0, a0 = (n % 3 - 1) * .0745, (1 - n // 3) * .0965, r.uniform(-.05, .05)
    cx, cy = CENTRE[who]
    x1, y1, a1 = cx + NEAR[who][i][0], cy + NEAR[who][i][1], r.uniform(-.10, .10)
    x2, y2, a2 = cx + r.uniform(-.004, .004), cy + r.uniform(-.004, .004), (i - 1) * .13 + r.uniform(-.03, .03)
    u, v = m[n], p[n]
    f = lambda a, b, c: (a + (b - a) * u) * (1 - v) + c * v
    lift = .03 * math.sin(math.pi * u) * (0 < u < 1) + .02 * math.sin(math.pi * v) * (0 < v < 1)
    return (f(x0, x1, x2), f(y0, y1, y2), .0008 + n * .0004 + v * i * .0012 + lift), f(a0, a1, a2), 0.0, 0.0


def world_of(p, loc, rz, rx, ry):
    """Point on a print (x right, y up) to the world: turned over, tilted, turned on the table."""
    x, y = p
    x, z = x * math.cos(ry), -x * math.sin(ry)
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    return loc[0] + x * math.cos(rz) - y * math.sin(rz), loc[1] + x * math.sin(rz) + y * math.cos(rz), loc[2] + z
