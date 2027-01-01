#!/usr/bin/env python3
"""Gift card reel (Two Sum). Command line of blender_food.py; shots and timing come from gift_shots.py."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import blender_food as B  # noqa: E402
import food_scenes as F  # noqa: E402
import gift_art as art  # noqa: E402
import gift_scenes  # noqa: E402,F401  (registers the sets)
import gift_shots as S  # noqa: E402

GROUPS = ("front", "book", "one", "jug", "pair", "card", "flat")
ramp = lambda x, a, b: max(0.0, min(1.0, (x - a) / (b - a)))


class Stage:
    def __init__(self, name, job):
        B.IMGS.clear()
        F.HD.clear()
        self.name, self.job = name, job
        W, H = job["size"]
        self.cam = F.build(name, W, H, job["samples"])
        r = bpy.context.scene.render
        bpy.context.scene.cycles.seed = 7
        r.use_motion_blur, r.motion_blur_shutter = True, .5

    def page(self, which, key, make):
        if key not in B.IMGS:
            p = os.path.join(F.TMP, f"pg_{key}.png")
            make().save(p)
            B.IMGS[key] = bpy.data.images.load(p)
        F.HD[which].image = B.IMGS[key]

    def frame(self, f):
        job, c = self.job, self.cam
        fps = job["fps"]
        t = f / fps
        i = S.shot_of(t, job)
        sh, p = i["sh"], i["p"]
        for g in GROUPS:
            for o in F.HD.get(g, ()):
                if not o.get("rig"):
                    o.hide_render = g not in sh[12]
        if self.name == "counter":
            st = lambda k: round(k * 12) / 12                                            # ink appears in small steps
            n, k, ring = 0, 0.0, 0.0
            if i["act"] == "walk":
                k = st(ramp(t, S.cue(job, "walk", 6, .68), S.cue(job, "walk", 7, .80) + .35))
            elif i["act"] in ("found", "code"):
                n, ring = 4, st(ramp(t, S.cue(job, "found", 3, .40) + .25, S.cue(job, "found", 5, .58))) if i["act"] == "found" else 1.0
            self.page("pageL", f"L{n}_{k:.2f}_{ring:.2f}", lambda: art.list_page(n, k, ring))
            w = round(ramp(p, .0, .46) * 30) / 30 if i["act"] == "code" else 0.0
            self.page("pageR", f"R{w:.3f}", lambda: art.code_page(w))
        for n2, (o, pin, base) in enumerate(F.HD.get("tags", ())):                        # tags swing on their pins when a shot opens
            a = .30 * math.exp(-(t - i["start"]) * 2.6) * math.sin((t - i["start"]) * 11 + n2 * .8) if i["act"] in ("timer", "brute") else 0
            o.rotation_euler = (base[0], base[1] + a, 0)
            o.location = pin + Vector((-math.sin(base[1] + a) * .024, 0, -math.cos(base[1] + a) * .024))
        c.animation_data_clear()
        for g in (-1, 0, 1):                                                              # real keyframes, so fast moves blur
            loc, tgt, foc, lens, stop = S.pose(t + g * .5 / fps, job, i)
            loc, d = Vector(loc), (Vector(tgt) - Vector(loc))
            c.location, c.rotation_euler = loc, d.to_track_quat("-Z", "Y").to_euler("XYZ")
            c.keyframe_insert("location", frame=f + g * .5)
            c.keyframe_insert("rotation_euler", frame=f + g * .5)
            if g == 0:
                c.data.lens, c.data.dof.aperture_fstop = lens, stop
                c.data.dof.focus_distance = max(.05, (Vector(foc) - loc).dot(d.normalized()))
        bpy.context.scene.frame_set(f)
        return i


B.Stage, B.shot_of, B.wanted, B.SHOTS = Stage, S.shot_of, S.wanted, S.SHOTS

if __name__ == "__main__":
    B.main(sys.argv)
