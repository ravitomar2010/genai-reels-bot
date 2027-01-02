#!/usr/bin/env python3
"""Photo grouping reel. Command line of blender_food.py; shots, photo moves and timing come from photo_shots.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import blender_food as B  # noqa: E402
import food_scenes as F  # noqa: E402
import photo_art as art  # noqa: E402
import photo_scenes as Q  # noqa: E402
import photo_shots as S  # noqa: E402

GROUPS = ("heap", "quad", "map", "phone")


class Stage:
    def __init__(self, name, job):
        B.IMGS.clear()
        F.HD.clear()
        art.HEADS.clear()
        self.name, self.job = name, job
        W, H = job["size"]
        pan = Q.panos()
        if pan:                                       # the phone shows the same photos as the prints
            snap = art.snapshot.__defaults__
            art.snapshot.__defaults__ = (pan,) if snap == ((),) else snap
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
        sh = i["sh"]
        for g in GROUPS:
            for o in F.HD.get(g, ()):
                if not o.get("rig"):
                    o.hide_render = g not in sh[12]
        if self.name == "night":
            if i["act"] == "night":
                k = round(min(1, .12 + i["p"] * .95) * 40) / 40
                self.page("screen", f"G{k:.3f}", lambda: art.screen_groups(k))
            else:
                a, b = S.cue(job, "loop", 1, .05) + .1, S.cue(job, "loop", 7, .6) + .1
                n = max(0, min(5, int((t - a) / (b - a) * 5.999)))
                on = int(t * 3) % 2 == 0
                self.page("screen", f"N{n}{on}", lambda: art.screen_name(n, on))
        mv = [(o, S.quad, n) for n, o in enumerate(F.HD.get("quadp", ()))] if "quad" in sh[12] else [(o, S.mapped, n) for n, o in enumerate(F.HD.get("mapp", ()))] if "map" in sh[12] else []
        for o, fn, n in mv:
            o.animation_data_clear()
            for g in (-.5, 0, .5):
                Q.put(o, *fn(n, t + g / fps, job))
                o.keyframe_insert("location", frame=f + g)
                o.keyframe_insert("rotation_quaternion", frame=f + g)
        c.animation_data_clear()
        for g in (-1, 0, 1):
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
