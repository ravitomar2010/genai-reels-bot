"""Sets for the photo grouping reel: a wooden table full of family prints, and a bedside at night.
Scanned CC0 props, real materials, nobody in the room. Helpers come from food_scenes."""
import math
import os
import random

import bpy

import food_scenes as F
import photo_art as art
import photo_shots as P
from food_scenes import HD, V, area, box, mat, model, obj, pbr, picture, tube, wear, world
from gift_scenes import made

MATS = {}


def panos():
    return [p for k, p in sorted(F.MAN["hdri"].items()) if k.startswith("pano")]


def sheet(name, k, m, back, z, curl, seed):
    """A print: thin glossy paper with a slight curl. Front faces +Z, back faces -Z."""
    w, h, n = P.W * k, P.H * k, 10
    r = random.Random(seed)
    a, b = r.uniform(-1, 1) * curl, r.uniform(.3, 1) * curl
    hz = lambda u, v: a * (u * u) * 4 * .5 + b * (abs(u * v) * 4) ** 2 * .6 + b * .25 * (v * v * 4)
    vs, uv = [], []
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n - .5, j / n - .5
            vs.append((u * w, v * h, hz(u, v) + z))
            uv.append((1 - i / n if back else i / n, j / n))
    fs = [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1) for i in range(n) for j in range(n)]
    return obj(name, vs, [tuple(reversed(f)) for f in fs] if back else fs, m, True, uv)


def front(who, k):
    if ("f", who, k) not in MATS:
        m = picture(f"ph_{who}{k}", art.printed(art.snapshot(who, k, panos())[0]), 0, .24, .25)
        wear(m, 40, .16, .36)
        MATS[("f", who, k)] = m
    return MATS[("f", who, k)]


def backm(who, k, n):
    if ("b", who, k, n) not in MATS:
        MATS[("b", who, k, n)] = picture(f"bk_{who}{k}{n}", art.numbers(who, k, n), 0, .6)
    return MATS[("b", who, k, n)]


def plain():
    if "p" not in MATS:
        MATS["p"] = mat("paperback", (.80, .76, .68), .6)
    return MATS["p"]


def put(e, loc, rz, rx, ry):
    from mathutils import Matrix
    m = Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(ry, 4, "Y")
    e.rotation_mode = "QUATERNION"
    e.location, e.rotation_quaternion = loc, m.to_quaternion()


def photo(who, k, size=1.0, num=0, curl=.0022, seed=0):
    e = bpy.data.objects.new("photo", None)
    bpy.context.scene.collection.objects.link(e)
    a = sheet("front", size, front(who, k), False, .00018, curl, seed)
    b = sheet("back", size, backm(who, k, num) if num else plain(), True, -.00018, curl, seed)
    a.parent = b.parent = e
    return e


def set_table():
    MATS.clear()
    world("home", .8, math.radians(60), (.34, .27, .2), .85)
    box("top", (2.2, 1.7, .04), (0, .25, -.02), pbr("desk", "table", 1.1, (.84, .70, .58), 1.0, (.23, .11, .05), .95, coat=.08), .008, seg=5)

    def heap():
        for n, (w, k, x, y, z, rz, rx, ry) in enumerate(P.HEAP):
            put(photo(w, k, 1, 0, .0026, n), (x, y, z), rz, rx, ry)
        model("Camera_01", (-.235, .36, .004), .5, tex_only=True, target_h=.115)
        model("tea_set_01", (.33, .44, 0), .3, tex_only=True, target_h=.13)
        model("magnifying_glass_01", (.20, .10, .034), 2.2, tex_only=True)
        model("vintage_suitcase", (.0, .80, 0), 0, tex_only=True, target_h=.34)
    HD["heap"] = made(heap)

    def quad():
        HD["quadp"] = [photo(w, k, 1, n + 1, .0009, n) for n, (w, k) in enumerate(P.QUAD)]
        model("Camera_01", (-.20, .30, 0), .4, tex_only=True, target_h=.10)
        model("potted_plant_04", (.24, .40, 0), 1.0, tex_only=True, target_h=.22)
    HD["quad"] = made(quad)

    def mapg():
        HD["mapp"] = [photo(w, k, P.MK, 0, .0009, n) for n, (w, k) in enumerate(P.MAP)]
        model("Camera_01", (-.21, .34, 0), .4, tex_only=True, target_h=.10)
        model("brass_vase_03", (.20, .36, 0), .4, tex_only=True, target_h=.20)
    HD["map"] = made(mapg)
    area((-.9, .55, 1.0), (0, .05, 0), .55, 11, (1, .87, .70))
    area((-.45, -.95, .75), (0, 0, 0), .6, 5.0, (1, .92, .80))
    area((1.0, -.3, 1.0), (0, .1, 0), 1.0, 6.0, (.76, .86, 1))
    return F.camera((0, -.3, .3), (0, 0, 0), 36, (0, 0, 0), 4)


def set_night():
    world("night", .10, 0, (.02, .03, .05), .5)
    box("top", (.9, .62, .035), (0, .16, -.0175), pbr("desk", "table", .9, (.62, .48, .40), 1.0, (.18, .09, .04), .9, coat=.1), .006, seg=5)
    box("wall", (3, .04, 2), (0, .62, .4), pbr("wall", "plaster", 1.6, (.50, .56, .66), .8, (.20, .24, .32), 1.0), 0)

    def ph():
        e = F.phone(art.screen_groups(.1), 1.25)
        e.location = (0, 0, .0092)
        e.rotation_euler = (0, 0, math.radians(3))
        c = wear(mat("cable", (.82, .82, .80), .45), 200, .4, .55)
        tube("cable", [(-.004, -.083, .0052), (-.006, -.100, .0050), (-.020, -.140, .0030), (-.075, -.165, .0026), (-.15, -.115, .0026), (-.215, -.02, .0026), (-.265, .11, .0026), (-.30, .30, .0026), (-.33, .46, .0026)], .00155, c)
        box("plug", (.0098, .020, .0054), (-.0045, -.088, .0052), c, .0016)
    HD["phone"] = made(ph)
    model("alarm_clock_01", (.135, .20, 0), -.25, tex_only=True, target_h=.125)
    model("book_encyclopedia_set_01", (-.16, .33, 0), .06, tex_only=True, target_h=.17)
    model("potted_plant_04", (.27, .36, 0), 1.0, tex_only=True, target_h=.24)
    area((-1.1, .1, 1.1), (0, .1, 0), .5, 7.0, (.45, .60, 1.0))                # moonlight from the window
    area((.62, .40, .42), (.10, .22, .05), .10, 1.5, (1, .62, .30))            # a warm lamp just outside the picture
    area((.0, .02, .16), (0, .3, .05), .12, .16, (.55, .85, .95))              # glow of the screen
    return F.camera((0, -.3, .3), (0, 0, 0), 36, (0, 0, 0), 4)


F.SETS.update(table=(set_table, .15), night=(set_night, .7))
