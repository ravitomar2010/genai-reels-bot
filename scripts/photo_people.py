"""Who is in the family prints, what they wear and how each snapshot is taken. Plain Python: the 3D renderer,
the print maker and the graphics all read it, so face brackets land on the faces."""
import math
import random

PW, PH = 900, 1200
HEAD, LENS, STOP = 1.582, 50, 3.2                            # middle of the head (m), lens on a 24 mm wide sensor
WHO = {
    "mummy": dict(skin=(190, 128, 92), hair=(30, 23, 22), style="bun", bindi=True, w=1.0, jaw=1.0, top=1.0),
    "papa": dict(skin=(158, 104, 74), hair=(70, 66, 66), style="short", tash=True, specs=True, w=1.08, jaw=1.10, top=.92),
    "dadi": dict(skin=(200, 146, 112), hair=(214, 212, 208), style="bun", specs=True, w=.94, jaw=1.0, top=.96),
    "maasi": dict(skin=(214, 160, 126), hair=(112, 66, 40), style="bun", specs=True, w=1.10, jaw=1.22, top=1.10),
    "bhai": dict(skin=(172, 116, 84), hair=(20, 17, 18), style="short", w=1.0, jaw=1.0, top=1.06),
}
CLOTHS = {"mummy": [(150, 22, 44), (18, 88, 78), (190, 112, 24), (88, 40, 112), (26, 58, 124), (176, 66, 92)],
          "papa": [(58, 84, 130), (204, 200, 188), (88, 102, 80), (126, 82, 62)],
          "dadi": [(214, 206, 192), (128, 152, 160), (178, 148, 164)],
          "maasi": [(156, 24, 44)],
          "bhai": [(30, 108, 126), (176, 70, 50), (62, 62, 72), (196, 164, 70)]}
KIND = ["check", "plain", "stripe", "plain"]
PANOS = 7


def choice(who, k):
    """Every fixed choice for photo number k of a person."""
    k %= len(CLOTHS[who])
    seed = sorted(WHO).index(who) * 31 + k * 7 + 3
    r = random.Random(seed)
    col = CLOTHS[who][k]
    bl = tuple(int(v * .5) for v in col) if k % 2 else (176, 134, 58)
    return dict(seed=seed, cloth=col, blouse=bl, kind=KIND[k % 4], side=r.choice((-1, 1)), yaw=r.uniform(-.42, .42), lean=r.uniform(-.05, .05),
                tilt=r.uniform(-.13, .13), nod=r.uniform(-.25, .25), key=r.choice((-1, 1)), pano=f"pano{(seed * 5 + k) % PANOS}", turn=r.uniform(0, 6.28),
                dx=r.uniform(-.055, .055), dz=r.uniform(-.02, .03), far=r.uniform(1.30, 1.55), high=r.uniform(-.06, .12))


def cam(c):
    t = (c["dx"], 0, 1.465 + c["dz"])
    return (c["dx"] * .4, -c["far"], t[2] + c["high"]), t


def face(who, k):
    """Middle of the face and half its width on the picture, 0..1 from the top left."""
    c = choice(who, k)
    x, y, z = 0.0, -.02, HEAD - 1.47
    rot = lambda a, b, q: (a * math.cos(q) - b * math.sin(q), a * math.sin(q) + b * math.cos(q))
    x, y = rot(x, y, c["nod"])
    z2, x = rot(z, x, c["tilt"])[0], rot(z, x, c["tilt"])[1]
    z = z2 + 1.47
    z3, x = rot(z, x, c["lean"])
    x, y = rot(x, y, c["yaw"])
    import gift_shots
    loc, tgt = cam(c)
    px, py = gift_shots.project((x, y, z3), loc, tgt, LENS, PW, PH)
    s = LENS / 24 * PW / c["far"]
    return px / PW, py / PH, .128 * s / PW
