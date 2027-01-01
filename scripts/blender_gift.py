#!/usr/bin/env python3
"""Gift card reel (Two Sum). Same engine and command line as blender_food.py, other sets and shots."""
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

# act, from, to, set, camera start, end, target start, end, lens, focus start, focus end, f-stop, groups shown
SHOTS = [
    ("hook", 0, 1, "shelf", (-.05, -1.03, .205), (.00, -1.10, .215), (0, 0, .05), (0, 0, .085), 36, (0, -.66, .09), (0, -.12, .25), 2.6, ("front",)),
    ("items", 0, .52, "shelf", (-.20, -.72, .44), (.20, -.72, .44), (-.20, 0, .335), (.20, 0, .335), 36, (0, -.1, .33), (0, -.1, .33), 4.5, ()),
    ("items", .52, 1, "shelf", (-.20, -.72, .14), (.20, -.72, .14), (-.20, 0, .035), (.20, 0, .035), 36, (0, -.1, .03), (0, -.1, .03), 4.5, ()),
    ("think", 0, 1, "shelf", (.02, -1.43, .31), (.0, -1.34, .28), (0, 0, .198), (0, 0, .202), 36, (0, -.1, .2), (0, -.1, .2), 5.0, ()),
    ("brute", 0, 1, "shelf", (-.44, -1.26, .37), (-.24, -1.31, .34), (-.01, 0, .190), (0, 0, .192), 36, (0, -.1, .2), (0, -.1, .2), 5.0, ()),
    ("idea", 0, 1, "counter", (-.10, -.36, .33), (-.085, -.31, .31), (-.055, .005, 0), (-.065, .0, 0), 38, (-.07, .02, .01), (-.07, .02, .01), 4.5, ("book", "flat", "one")),
    ("walk", 0, 1, "counter", (-.090, -.165, .262), (-.078, -.145, .25), (-.070, .078, .005), (-.070, .080, .005), 38, (-.07, .03, .01), (-.07, .03, .01), 5.0, ("book", "one")),
    ("found", 0, .60, "counter", (-.06, -.190, .262), (-.072, -.160, .245), (-.070, .044, .005), (-.070, .048, .005), 38, (-.07, .02, .01), (-.07, .02, .01), 5.0, ("book", "jug")),
    ("found", .60, 1, "counter", (-.06, -.56, .19), (.02, -.50, .175), (.0, .02, .050), (.0, .02, .053), 38, (0, -.02, .05), (0, -.02, .05), 3.5, ("pair",)),
    ("code", 0, 1, "counter", (.092, -.155, .235), (.082, -.135, .225), (.080, .070, .005), (.080, .074, .005), 38, (.075, .03, .01), (.075, .03, .01), 5.0, ("book", "jug")),
    ("cta", 0, 1, "counter", (.06, -.56, .20), (-.05, -.66, .235), (.004, .0, .050), (.004, .0, .052), 40, (0, -.10, .045), (0, -.10, .045), 3.5, ("pair", "card")),
]
B.SHOTS = SHOTS
GROUPS = ("front", "book", "one", "jug", "pair", "card", "flat")
ramp = lambda x, a, b: max(0.0, min(1.0, (x - a) / (b - a)))


class Stage:
    def __init__(self, name, job):
        B.IMGS.clear()
        F.HD.clear()
        self.name, self.job = name, job
        W, H = job["size"]
        self.cam = F.build(name, W, H, job["samples"])
        bpy.context.scene.cycles.seed = 7

    def page(self, which, key, make):
        if key not in B.IMGS:
            p = os.path.join(F.TMP, f"pg_{key}.png")
            make().save(p)
            B.IMGS[key] = bpy.data.images.load(p)
        F.HD[which].image = B.IMGS[key]

    def frame(self, f):
        job = self.job
        t = f / job["fps"]
        i = B.shot_of(t, job)
        sh, q, p = i["sh"], i["q"], i["p"]
        e = q * q * (3 - 2 * q) * .5 + q * .5
        mix = lambda a, b, k=e: Vector(a).lerp(Vector(b), k)
        loc, tgt = mix(sh[4], sh[5]), mix(sh[6], sh[7])
        foc = mix(sh[9], sh[10], (lambda k: k * k * (3 - 2 * k))(ramp(q, .30, .62)))      # focus pull
        loc += Vector((math.sin(t * 1.1) + .5 * math.sin(t * 2.7), 0, math.cos(t * .9) * .7)) * .0010
        bpy.context.scene.frame_set(f)
        for g in GROUPS:
            for o in F.HD.get(g, ()):
                if not o.get("rig"):
                    o.hide_render = g not in sh[12]
        if self.name == "counter":
            st = lambda k: round(k * 12) / 12                                            # ink appears in small steps
            n, k, ring = 0, 0.0, 0.0
            if i["act"] == "walk":
                k = st(ramp(p, .70, .86))
            elif i["act"] in ("found", "code"):
                n, ring = 4, st(ramp(p, .40, .54)) if i["act"] == "found" else 1.0
            self.page("pageL", f"L{n}_{k:.2f}_{ring:.2f}", lambda: art.list_page(n, k, ring))
            c = round(ramp(p, .05, .80) * 30) / 30 if i["act"] == "code" else 0.0
            self.page("pageR", f"R{c:.3f}", lambda: art.code_page(c))
        c = self.cam
        c.location = loc
        d = tgt - loc
        c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        c.data.lens, c.data.dof.aperture_fstop = sh[8], sh[11]
        c.data.dof.focus_distance = (foc - loc).dot(d.normalized())
        return i


B.Stage = Stage

if __name__ == "__main__":
    B.main(sys.argv)
