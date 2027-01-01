"""Edit decision list of the gift card reel in plain Python: shots cut on the beat, camera paths and a
projector, so Blender, the graphics and the sound all follow exactly the same timing."""
import math

from blender_act import act_at

GRID = .125                    # cuts land on this grid (a quarter of a beat at 120 BPM)
CARD0 = ((-.040, -.925, .128), (-.006, -.66, .094))           # opening pose, and the last pose: the reel loops
# from/to: a share of the line, or (word number, share if word times are missing)
# act, from, to, set, camera start, end, target start, end, lens, focus start, end, f-stop, groups shown, move
# move: drift (slow), snap (arrives fast, then drifts), push (speeds up)
SHOTS = [
    ("hook", 0, (4, .40), "shelf", CARD0[0], (-.012, -.900, .116), CARD0[1], (-.010, -.66, .094), 36, (0, -.66, .09), (0, -.66, .09), 3.2, ("front",), "drift"),
    ("hook", (4, .40), 1, "shelf", (-.012, -.900, .116), (.0, -1.40, .42), (-.010, -.66, .094), (0, 0, .128), 36, (0, -.66, .09), (0, -.12, .22), 2.8, ("front",), "snap"),
    ("timer", 0, .32, "shelf", (-.30, -.66, .42), (.22, -.70, .42), (-.26, 0, .345), (.23, 0, .345), 36, (0, -.1, .33), (0, -.1, .33), 4.5, (), "glide"),
    ("timer", .32, .62, "shelf", (.30, -.66, .12), (-.22, -.70, .12), (.26, 0, .045), (-.23, 0, .045), 36, (0, -.1, .03), (0, -.1, .03), 4.5, (), "glide"),
    ("timer", .62, 1, "shelf", (.05, -1.62, .34), (.0, -1.33, .28), (0, 0, .205), (0, 0, .205), 36, (0, -.1, .2), (0, -.1, .2), 5.0, (), "push"),
    ("brute", 0, (4, .28), "shelf", (-.50, -.52, .14), (-.34, -.56, .16), (-.06, 0, .075), (-.02, 0, .075), 34, (-.16, -.08, .06), (-.10, -.08, .06), 3.2, (), "snap"),
    ("brute", (4, .28), (8, .56), "shelf", (-.52, -1.20, .40), (-.30, -1.30, .35), (.0, 0, .200), (0, 0, .200), 36, (0, -.1, .2), (0, -.1, .2), 5.0, (), "snap"),
    ("brute", (8, .56), (10, .76), "shelf", (.46, -.40, .33), (.34, -.50, .36), (.02, .0, .36), (-.02, 0, .36), 34, (.16, -.08, .35), (.06, -.08, .35), 3.2, (), "snap"),
    ("brute", (10, .76), 1, "shelf", (.0, -1.00, .30), (.0, -1.62, .36), (0, 0, .24), (0, 0, .200), 36, (0, -.1, .2), (0, -.1, .2), 5.0, (), "snap"),
    ("idea", 0, (7, .52), "counter", (-.30, -.30, .46), (-.09, -.36, .36), (-.12, .05, 0), (-.045, .03, 0), 38, (-.07, .02, .01), (-.07, .02, .01), 4.5, ("book", "flat", "one"), "snap"),
    ("idea", (7, .52), 1, "counter", (-.20, -.15, .15), (-.13, -.13, .16), (-.06, .065, .01), (-.055, .070, .01), 38, (-.085, .06, .012), (-.075, .06, .012), 3.5, ("book",), "snap"),
    ("walk", 0, (1, .16), "shelf", (-.43, -.50, .43), (-.30, -.46, .40), (-.25, 0, .285), (-.255, 0, .281), 38, (-.255, -.09, .33), (-.255, -.09, .33), 3.5, (), "snap"),
    ("walk", (1, .16), (3, .40), "counter", (-.16, -.13, .15), (-.09, -.10, .12), (-.040, .19, .040), (-.026, .19, .036), 40, (-.05, .17, .04), (-.04, .165, .04), 3.0, ("book", "one"), "snap"),
    ("walk", (3, .40), (6, .66), "counter", (-.105, -.175, .275), (-.082, -.125, .235), (-.070, .072, .005), (-.072, .062, .005), 38, (-.07, .03, .01), (-.07, .04, .01), 5.0, ("book",), "snap"),
    ("walk", (6, .66), 1, "counter", (-.19, -.02, .145), (-.135, -.03, .135), (-.085, .055, .006), (-.080, .058, .006), 38, (-.10, .045, .012), (-.09, .045, .012), 4.0, ("book",), "snap"),
    ("found", 0, (1, .16), "shelf", (.20, -.52, .13), (.05, -.47, .10), (.0, 0, -.008), (.0, 0, -.013), 38, (0, -.09, .03), (0, -.09, .03), 3.5, (), "snap"),
    ("found", (1, .16), (3, .36), "counter", (.14, -.19, .17), (.06, -.16, .14), (-.01, .2, .070), (-.014, .2, .064), 38, (0, .18, .05), (0, .17, .05), 3.0, ("book", "jug"), "snap"),
    ("found", (3, .36), (6, .66), "counter", (-.06, -.200, .275), (-.078, -.110, .200), (-.070, .040, .005), (-.076, .036, .005), 38, (-.07, .02, .01), (-.08, .025, .01), 5.0, ("book",), "push"),
    ("found", (6, .66), 1, "counter", (-.16, -.66, .26), (.0, -.50, .165), (.0, .02, .060), (.0, .02, .056), 38, (0, -.02, .05), (0, -.02, .05), 3.5, ("pair",), "snap"),
    ("code", 0, (4, .50), "counter", (.125, -.195, .275), (.090, -.150, .235), (.078, .062, .005), (.080, .066, .005), 38, (.075, .04, .01), (.075, .04, .01), 5.0, ("book",), "snap"),
    ("code", (4, .50), 1, "counter", (.180, -.110, .160), (.125, -.105, .155), (.080, .045, .006), (.082, .048, .006), 38, (.080, .03, .01), (.080, .03, .01), 4.0, ("book",), "snap"),
    ("loop", 0, (7, .58), "counter", (.20, -.56, .19), (.06, -.60, .20), (.01, .0, .050), (.0, .0, .052), 38, (0, -.10, .045), (0, -.10, .045), 3.5, ("pair", "card"), "snap"),
    ("loop", (7, .58), 1, "shelf", (.05, -1.42, .36), CARD0[0], (0, -.3, .19), CARD0[1], 36, (0, -.12, .2), (0, -.66, .09), 2.8, ("front",), "land"),
]
FULL_RATE = {"snap": (0, .75), "glide": (0, 9), "push": (0, 0), "land": (0, 9), "drift": (0, 0)}       # seconds rendered at the full frame rate


def span(job, act):
    i = job["acts"].index(act)
    return (job["tl"][i][0] if i else 0.0), (job["tl"][i + 1][0] if i + 1 < len(job["acts"]) else job["total"])


def cue(job, act, word, share):
    """When a word of this line is spoken (or a share of the line when word times are missing)."""
    s, e = span(job, act)
    c = (job.get("cue") or {}).get(act)
    return c[word] if c else s + (e - s) * share


def nth(k):
    """Which shot of its line this is: 0, 1, 2..."""
    return sum(1 for s in SHOTS[:k] if s[0] == SHOTS[k][0])


def segments(job):
    """Shots with their real start and end, snapped to the beat grid."""
    if "_segs" not in job:
        out, acts, tl = [], job["acts"], job["tl"]
        for k, sh in enumerate(SHOTS):
            i = acts.index(sh[0])
            s = tl[i][0] if i else 0.0
            e = tl[i + 1][0] if i + 1 < len(acts) else job["total"]
            at = lambda q: s if q == 0 else e if q == 1 else round((cue(job, sh[0], *q) - .04 if isinstance(q, tuple) else s + (e - s) * q) / GRID) * GRID
            out.append((k, at(sh[1]), at(sh[2])))
        job["_segs"] = out
    return job["_segs"]


def shot_of(t, job):
    act, p, li, s, e = act_at(t, job["acts"], job["tl"], job["total"])
    segs = segments(job)
    for k, a, b in segs:
        if a - 1e-6 <= t < b - 1e-6 or k == len(segs) - 1:
            return dict(k=k, act=act, p=p, line=li, q=min(1, max(0, (t - a) / (b - a))), start=a, end=b, set=SHOTS[k][3], sh=SHOTS[k])
    raise ValueError(t)


def wanted(f, job):
    fps, n = job["fps"], int(job["total"] * job["fps"])
    i = shot_of(f / fps, job)
    a, b = FULL_RATE[i["sh"][13]]
    if f % 2 == 0 or a <= f / fps - i["start"] < b:
        return True
    same = lambda g: 0 <= g < n and shot_of(g / fps, job)["k"] == i["k"]
    return not (same(f - 1) and same(f + 1))


def curve(move, q, d):
    """How far along the path at q (0..1) of a shot that lasts d seconds."""
    if move == "snap":                     # most of the way in about half a second, then a slow drift
        x = q * d
        return .84 * (1 - math.exp(-x * 7.5)) + .16 * q
    if move == "push":
        return .35 * q + .65 * q ** 3
    if move == "land":                     # fast dive that settles exactly on the opening picture
        return 1 - (1 - q) ** 3.2
    if move == "glide":
        return q * q * (3 - 2 * q) * .6 + q * .4
    return q


def lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def pose(t, job, i=None):
    i = i or shot_of(t, job)
    sh, d = i["sh"], i["end"] - i["start"]
    q = (t - i["start"]) / d                       # may run a little outside 0..1 for motion blur
    k = curve(sh[13], max(0, min(1, q)), d)
    loc, tgt, foc = lerp(sh[4], sh[5], k), lerp(sh[6], sh[7], k), lerp(sh[9], sh[10], max(0, min(1, k * 1.05)))
    w = .0008 * min(1, (job["total"] - t) * 2, t * 2)               # tiny hand-held drift, none at the loop point
    loc = (loc[0] + w * (math.sin(t * 1.3) + .5 * math.sin(t * 2.9)), loc[1], loc[2] + w * .7 * math.cos(t * 1.1))
    return loc, tgt, foc, sh[8], sh[11]


def project(p, loc, tgt, lens, W, H):
    """World point to picture pixels (camera without roll), or None when it is behind the camera."""
    sub = lambda a, b: tuple(x - y for x, y in zip(a, b))
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    nrm = lambda a: tuple(x / math.sqrt(dot(a, a)) for x in a)
    f = nrm(sub(tgt, loc)); r = nrm(cross(f, (0, 0, 1))); u = cross(r, f)
    v = sub(p, loc)
    z = dot(v, f)
    if z < .01:
        return None
    s = lens / 24 * W
    return W / 2 + dot(v, r) / z * s, H / 2 - dot(v, u) / z * s
