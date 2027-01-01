#!/usr/bin/env python3
"""Food delivery reel (Blender Cycles on the CPU, zero cost).
usage: blender_food.py plan/job.json [--shard I --of N] [--max M] [--frames 1,2,3]
Slow shots are rendered at half rate (even frames) and filled in later by food_fill.py;
the scooter shots are rendered at the full rate with motion blur."""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import food_scenes as F  # noqa: E402
import food_screen as fs  # noqa: E402

Z = .96
# act, from, to, set, camera start, camera end, target start, target end, lens, focus point, f-stop
SHOTS = [
    ("table", 0, 1, "table", (-.085, -.53, .255), (-.045, -.42, .212), (.026, .02, .058), (.032, .02, .060), 40, (.048, .03, .075), 3.5),
    ("sum", 0, .34, "kitchen", (.05, -.47, .215), (.03, -.43, .205), (-.02, 0, .120), (-.022, 0, .120), 44, (-.03, -.075, .14), 3.2),
    ("sum", .34, 1, "table", (.005, -.245, .175), (.015, -.215, .165), (.047, .03, .102), (.048, .03, .102), 44, (.049, .035, .095), 5.0),
    ("think", 0, 1, "table", (.10, -.25, .125), (.085, -.20, .115), (.050, .03, .090), (.050, .03, .082), 44, (.05, .03, .06), 4.5),
    ("kitchen", 0, 1, "kitchen", (.105, -.64, .285), (.03, -.58, .27), (.04, .1, .115), (.03, .1, .115), 32, (-.03, -.075, .14), 2.8),
    ("answer", 0, 1, "table", (.19, -.40, .20), (.15, -.35, .185), (.055, .02, .078), (.053, .02, .078), 42, (.05, .03, .075), 3.5),
    ("ride", 0, 1, "ride", (.02, -.34, Z + .41), (.0, -.31, Z + .395), (0, .55, Z - .10), (0, .55, Z - .08), 27, (0, .03, Z + .16), 2.4),
    ("traffic", 0, 1, "ride", (.055, -.215, Z + .315), (.03, -.19, Z + .305), (.004, .08, Z + .172), (.002, .08, Z + .172), 39, (0, .035, Z + .165), 2.0),
    ("busy", 0, 1, "kitchen", (.30, -.60, .33), (.22, -.56, .31), (.13, .15, .115), (.12, .15, .115), 31, (.17, .05, .10), 3.2),
    ("cta", 0, 1, "table", (-.03, -.40, .20), (-.075, -.52, .25), (.032, .02, .060), (.026, .02, .056), 40, (.048, .03, .075), 3.5),
]
SPEED = 6.2           # metres per second down the street


def act_at(t, acts, tl, total):
    for i in range(len(acts)):
        s = tl[i][0] if i else 0.0
        e = tl[i + 1][0] if i + 1 < len(acts) else total
        if t < e or i == len(acts) - 1:
            return acts[i], max(0.0, min(.99999, (t - s) / max(e - s, .01))), i, s, e
    raise ValueError(t)


def shot_of(t, job):
    act, p, li, s, e = act_at(t, job["acts"], job["tl"], job["total"])
    for k, sh in enumerate(SHOTS):
        if sh[0] == act and sh[1] <= p < sh[2]:
            a, b = s + (e - s) * sh[1], s + (e - s) * sh[2]
            return dict(k=k, act=act, p=p, line=li, q=(t - a) / (b - a), start=a, end=b, set=sh[3], sh=sh)
    raise ValueError((act, p))


def wanted(f, job):
    """Frames that really get rendered; the others are interpolated."""
    i = shot_of(f / job["fps"], job)
    if i["set"] == "ride" or f % 2 == 0:
        return True
    n = int(job["total"] * job["fps"])
    first = f == 0 or shot_of((f - 1) / job["fps"], job)["k"] != i["k"]
    last = f == n - 1 or shot_of((f + 1) / job["fps"], job)["k"] != i["k"]
    return first or last


IMGS = {}


def screen_image(key, make):
    if key not in IMGS:
        from PIL import ImageEnhance
        p = os.path.join(F.TMP, f"scr_{key}.png")
        ImageEnhance.Contrast(ImageEnhance.Color(make()).enhance(1.45)).enhance(1.12).save(p)
        IMGS[key] = bpy.data.images.load(p)
    return IMGS[key]


def rig_for(objs, name):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    for o in objs:
        if o.parent is None or o.parent not in objs:
            o.parent = e
    return e


def linear(o, v0, v1, f0, f1):
    """Straight, constant-speed move with real keyframes, so motion blur works."""
    o.animation_data_clear()
    for fr, v in ((f0, v0), (f1, v1)):
        o.location = v
        o.keyframe_insert("location", frame=fr)
    ad = o.animation_data
    try:
        curves = ad.action.fcurves
    except AttributeError:
        curves = [c for lay in ad.action.layers for st in lay.strips for b in st.channelbags for c in b.fcurves]
    for c in curves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"


class Stage:
    def __init__(self, name, job):
        IMGS.clear()
        F.HD.clear()
        self.name, self.job = name, job
        W, H = job["size"]
        self.cam = F.build(name, W, H, job["samples"])
        sc = bpy.context.scene
        sc.render.fps = job["fps"]
        sc.cycles.seed = 7
        self.shot = None
        if name == "ride":
            sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .55
            self.me = rig_for(F.HD["scooter"] + [self.cam], "rig")
            self.ahead = rig_for(F.HD["ahead"], "ahead")
            self.onc = rig_for(F.HD["oncoming"], "onc")

    def frame(self, f):
        job, H = self.job, F.HD
        t = f / job["fps"]
        i = shot_of(t, job)
        sh, q, lt = i["sh"], i["q"], t - i["start"]
        sc = bpy.context.scene
        e = q * q * (3 - 2 * q) * .5 + q * .5                   # gentle ease, never fully stops
        mix = lambda a, b: Vector(a).lerp(Vector(b), e)
        loc, tgt, foc = mix(sh[4], sh[5]), mix(sh[6], sh[7]), Vector(sh[9])
        hand = .0012 if self.name != "ride" else .0022          # tiny hand-held drift
        loc += Vector((math.sin(t * 1.1) + .5 * math.sin(t * 2.7), 0, math.cos(t * .9) * .7)) * hand
        if self.name == "ride":
            jig = .0011 * math.sin(t * 31) + .0008 * math.sin(t * 47 + 1)
            loc.z += jig
            if self.shot != i["k"]:
                f0 = int(math.ceil(i["start"] * job["fps"]))
                n = 600
                o = 0 if i["act"] == "ride" else 9
                d = SPEED * n / job["fps"]
                linear(self.me, (0, o, 0), (0, o + d, 0), f0, f0 + n)
                linear(self.ahead, (0, o, 0), (0, o + d * .93, 0), f0, f0 + n)
                linear(self.onc, (0, o + 14, 0), (0, o + 14 - d * .8, 0), f0, f0 + n)
            sc.frame_set(f)
            r = random.Random(f)
            H["rain"].location = (r.uniform(-.5, .5), r.uniform(-.2, .6), r.uniform(-.5, .5))
            H["rain"].scale.x = r.choice((-1, 1))
            step = int((t - i["start"]) / .5)
            m = (300 if i["act"] == "ride" else 260) - step * 10
            pr = (.30 if i["act"] == "ride" else .36) + step * .006
            H["screen"].image = screen_image(f"nav{m}_{pr:.3f}", lambda: fs.nav(pr, m))
        else:
            sc.frame_set(f)
        if self.name == "table":
            mins = "12" if i["act"] == "cta" and q > .36 else "10"
            H["screen"].image = screen_image("tr" + mins, lambda: fs.tracking(mins))
        if self.name == "kitchen":
            for sock, seed in H["steam"]:
                sock.default_value = (seed + lt * .05, seed * .7 - lt * .34, lt * .12)
            r = random.Random(f // 2)
            for fl in H["flame"]:
                fl.scale = (1, 1, r.uniform(.75, 1.25))
            for o in H["busy"]:
                o.hide_render = i["act"] != "busy"
        self.shot = i["k"]
        c = self.cam
        c.location = loc
        c.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        c.data.lens, c.data.dof.aperture_fstop = sh[8], sh[10]
        c.data.dof.focus_distance = (foc - loc).length
        return i


def main(argv):
    job = json.load(open(argv[1]))
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    man = os.environ.get("FOOD_ASSETS", "")
    if os.path.exists(man):
        F.MAN.update(json.load(open(man)))
    shard, of, cap = int(opt("--shard", 0)), int(opt("--of", 1)), int(opt("--max", 10 ** 6))
    out, n = job["out"], int(job["total"] * job["fps"])
    os.makedirs(out, exist_ok=True)
    if opt("--frames"):
        mine = [int(x) for x in opt("--frames").split(",")]
    elif "--stills" in argv:                  # two check frames per shot, spread over the runners
        by = {}
        for f in range(n):
            by.setdefault(shot_of(f / job["fps"], job)["k"], []).append(f)
        mine = [v[k] for v in by.values() for k in (len(v) // 4, -4)][shard::of]
    else:
        todo = [f for f in range(n) if wanted(f, job)]
        # neighbouring frames of one set go to the same runner in blocks, evenly by cost
        todo.sort(key=lambda f: (shot_of(f / job["fps"], job)["set"], f))
        mine = todo[shard::of]
    meta = {}
    for f in range(shard, n, of):
        i = shot_of(f / job["fps"], job)
        meta[f] = dict(act=i["act"], p=round(i["p"], 4), line=i["line"], set=i["set"])
    json.dump(meta, open(os.path.join(out, f"meta_{shard}.json"), "w"))
    left = [f for f in mine if not os.path.exists(os.path.join(out, f"{f:05d}.png"))]
    stage = None
    for c, f in enumerate(left):
        if c >= cap:
            print("more to do", flush=True)
            sys.exit(3)
        name = shot_of(f / job["fps"], job)["set"]
        if stage is None or stage.name != name:
            stage = Stage(name, job)
        stage.frame(f)
        bpy.context.scene.render.filepath = os.path.abspath(os.path.join(out, f"{f:05d}.png"))
        bpy.ops.render.render(write_still=True)
        print(f"frame {f}/{n} {name}", flush=True)


if __name__ == "__main__":
    main(sys.argv)
