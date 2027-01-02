#!/usr/bin/env python3
"""Renders any reel of the shared kind. Command line of blender_food.py; the shot list, sets and moves come from the reel's modules."""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import blender_food as B  # noqa: E402
import food_scenes as F  # noqa: E402
import gift_shots as S  # noqa: E402
import reel_core  # noqa: E402

MOD = [None, None]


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
        """Put a picture (made once) on a screen or sheet whose texture node is F.HD[which]."""
        if key not in B.IMGS:
            p = os.path.join(F.TMP, f"pg_{key}.png")
            make().save(p)
            B.IMGS[key] = bpy.data.images.load(p)
        F.HD[which].image = B.IMGS[key]

    def key(self, o, f, fn):
        """Motion blurred move: fn(t) gives location, rotation quaternion and (if wanted) scale."""
        o.animation_data_clear()
        o.rotation_mode = "QUATERNION"
        for g in (-.5, 0, .5):
            v = fn((f + g) / self.job["fps"])
            o.location, o.rotation_quaternion = v[0], v[1]
            o.keyframe_insert("location", frame=f + g)
            o.keyframe_insert("rotation_quaternion", frame=f + g)
            if len(v) > 2:
                o.scale = v[2]
                o.keyframe_insert("scale", frame=f + g)

    def frame(self, f):
        job, c = self.job, self.cam
        fps = job["fps"]
        t = f / fps
        i = S.shot_of(t, job)
        sh = i["sh"]
        for g, obs in F.HD.items():
            if g.startswith("g_"):
                for o in obs:
                    if not o.get("rig"):
                        o.hide_render = g[2:] not in sh[12]
        MOD[1].animate(self, f, t, i)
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


if __name__ == "__main__":
    MOD[0] = reel_core.load(json.load(open(sys.argv[1]))["world"])
    MOD[1] = importlib.import_module(MOD[0].SCENES)
    F.SETS.update(MOD[1].SETS)
    B.Stage, B.shot_of, B.wanted, B.SHOTS = Stage, S.shot_of, S.wanted, S.SHOTS
    B.main(sys.argv)
