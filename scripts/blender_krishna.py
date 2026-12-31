"""Shri Krishna's journey (birth to nij dhaam) as a real 3D film in Blender (bpy) + EEVEE.

    python scripts/blender_krishna.py job.json [--shard I --of N] [--frames a,b,c]

job.json is the same as for blender_konark.py. Eight sets are built far apart
in one scene (map, jail, river, village, palace/court, Mathura walls, Dwarka,
Kurukshetra, Prabhas shore) and the camera cuts between them, one or two shots
per spoken line. Everything is procedural: low-poly people with posable arms,
PBR stone/earth, instanced crowds/armies/huts/reeds/rain, water with animated
ripples, torches and diyas as emissive lights, fog volumes, and moving lights
(lightning, a halo, a rising glow). Writes frames and meta_<shard>.json with
the screen positions the overlay uses. Zero cost.
"""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real_kit as rk  # noqa: E402

if os.environ.get("REAL_ASSETS"):
    rk.load_manifest(os.environ["REAL_ASSETS"])
import human_kit as _hk  # noqa: E402
from krishna_kit import (KRISHNA_SKIN, SKIN, Person, box, crowd_mesh, cyl, empty, flat, instance, join,  # noqa: E402
                         noisy, place_rain, plane, polygon_slab, rain, setattr_safe, sphere, torus, water)

MAP_O = Vector((0, 0, 0))
RIVER_O = Vector((1000, 0, 0))
VILL_O = Vector((2000, 0, 0))
GOV_O = Vector((2000, 120, 0))
PAL_O = Vector((3000, 0, 0))
JAIL_O = Vector((3000, 150, 0))
WALL_O = Vector((4000, 0, 0))
DWK_O = Vector((5000, 0, 0))
FIELD_O = Vector((6000, 0, 0))
SHORE_O = Vector((7000, 0, 0))

# coarse outline of India (lon, lat), stylised
INDIA = [(74.5, 35.5), (77.8, 35.5), (79.5, 32.5), (81.0, 30.2), (84.0, 28.5), (88.0, 27.8), (88.2, 26.5),
         (89.8, 26.7), (92.0, 27.8), (95.5, 28.9), (97.3, 27.5), (95.0, 26.0), (94.2, 23.8), (92.6, 22.0),
         (91.8, 23.9), (90.0, 25.2), (89.0, 22.0), (87.0, 21.5), (86.5, 20.0), (85.0, 19.2), (82.5, 17.0),
         (80.3, 15.5), (80.2, 13.2), (79.8, 10.3), (78.2, 8.1), (77.0, 8.3), (76.2, 10.0), (75.0, 12.8),
         (74.0, 15.5), (73.0, 18.0), (72.8, 20.5), (72.6, 21.4), (70.5, 20.8), (69.0, 22.3), (68.3, 23.6),
         (71.0, 24.5), (70.0, 25.5), (70.2, 27.0), (72.0, 28.5), (73.5, 29.8), (74.5, 31.0), (74.0, 33.0)]
PLACES = {"MATHURA": (77.67, 27.49), "DWARKA": (68.97, 22.24), "HASTINAPUR": (78.0, 29.16),
          "KURUKSHETRA": (76.88, 29.97), "BHALKA": (70.43, 20.90)}
ROUTE = ["MATHURA", "DWARKA", "HASTINAPUR", "KURUKSHETRA", "BHALKA"]
MAP_K = 0.95


def mp(lon, lat, z=1.45):
    return MAP_O + Vector(((lon - 78) * MAP_K, (lat - 22) * MAP_K, z))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, k):
    return a + (b - a) * k


def lv(a, b, k):
    return Vector(a).lerp(Vector(b), k)


HIDE = Vector((0, 0, -500))


# ── sets ──────────────────────────────────────────────────────────────────

def build_map(S, M):
    O = MAP_O
    plane("map_table", O + Vector((0, 0, 0)), 120, noisy("table", (0.12, 0.06, 0.03), (0.2, 0.1, 0.05), 0.5, 0.2, 0.6))
    box("map_plinth", O + Vector((4, -1, 0.5)), (36, 36, 1.0), M["stone"], bevel=0.3)
    pts = [((lo - 78) * MAP_K + O.x, (la - 22) * MAP_K + O.y) for lo, la in INDIA]
    polygon_slab("india", pts, 1.0, 1.35, noisy("parch", (0.62, 0.5, 0.32), (0.45, 0.34, 0.2), 0.7, 0.2, 0.4))
    pin_m = flat("pin", (0.9, 0.6, 0.2), 0.3, metal=1.0)
    head_m = flat("pinhead", (1, 0.6, 0.15), 0.4, emit=(1.0, 0.55, 0.1), strength=6.0)
    S["pins"] = {}
    for name, (lo, la) in PLACES.items():
        p = mp(lo, la)
        cyl(f"pin_{name}", p + Vector((0, 0, 0.5)), 0.08, 1.0, pin_m)
        h = sphere(f"pinhead_{name}", p + Vector((0, 0, 1.1)), 0.55, head_m)
        S["pins"][name] = (h, p + Vector((0, 0, 1.1)))
    # glowing route: dots along the path, revealed one by one
    dot_m = flat("dot", (1, 0.8, 0.3), 0.4, emit=(1.0, 0.7, 0.2), strength=8.0)
    src = sphere("dot_src", HIDE, 0.3, dot_m, seg=8)
    pts3 = [mp(*PLACES[n]) for n in ROUTE]
    dots = []
    for a, b in zip(pts3, pts3[1:]):
        n = max(3, int((b - a).length / 0.55))
        for i in range(n):
            q = a.lerp(b, i / n)
            q.z += 0.05 + 0.6 * math.sin(math.pi * i / n)
            dots.append(q)
    S["dots"] = [(instance(src, f"dot{i}", HIDE), q) for i, q in enumerate(dots)]
    # warm lamps around the table
    for i, (x, y) in enumerate(((-16, -20), (24, -20), (-16, 18), (24, 18))):
        L = bpy.data.lights.new(f"maplamp{i}", "POINT")
        L.energy, L.color, L.shadow_soft_size = 1500, (1, 0.6, 0.3), 0.5
        o = bpy.data.objects.new(f"maplamp{i}", L)
        bpy.context.collection.objects.link(o)
        o.location = O + Vector((x, y, 9))


def build_jail(S, M):
    O = JAIL_O
    st = M["darkstone"]
    box("j_floor", O + Vector((0, 0, -0.1)), (12, 12, 0.2), st)
    box("j_back", O + Vector((0, 4, 2.5)), (12, 0.6, 5), st, bevel=0.05)
    box("j_left", O + Vector((-4, 0, 2.5)), (0.6, 12, 5), st)
    box("j_right", O + Vector((4, 0, 2.5)), (0.6, 12, 5), st)
    box("j_roof", O + Vector((0, 0, 5.1)), (12, 12, 0.3), st)
    box("j_window", O + Vector((1.5, 3.95, 3.4)), (1.2, 0.8, 1.0), M["black"])
    iron = M["iron"]
    for i in range(9):
        cyl(f"j_bar{i}", O + Vector((-3.2 + i * 0.8, -2.0, 2.4)), 0.05, 4.8, iron)
    box("j_bar_top", O + Vector((0, -2.0, 4.6)), (7.5, 0.12, 0.15), iron)
    box("j_bed", O + Vector((0.6, 2.6, 0.35)), (2.2, 1.0, 0.7), M["wood"])
    S["baby_glow"] = sphere("j_baby", O + Vector((0.6, 2.5, 0.85)), 0.18, flat("babyglow", (0.3, 0.5, 1.0), 0.3,
                                                                                 emit=(0.4, 0.6, 1.0), strength=12))
    S["chains"] = []
    for k in range(7):
        c = torus(f"j_chain{k}", O + Vector((-1.6, 2.2, 3.2 - k * 0.22)), 0.08, 0.02, iron,
                  rot=(0, math.pi / 2 * (k % 2), 0))
        S["chains"].append((c, Vector(c.location)))
    Person(M, "devaki", O + Vector((-0.6, 2.4, 0)), rot_z=math.pi, cloth=(0.55, 0.12, 0.1), kind="saree")
    v = Person(M, "vasudev_j", O + Vector((1.9, 2.0, 0)), rot_z=math.pi, cloth=(0.85, 0.82, 0.75))
    v.pose("pray")
    for i, (x, e) in enumerate(((1.5, 800), (0.6, 120))):
        L = bpy.data.lights.new(f"jl{i}", "SPOT" if i == 0 else "POINT")
        L.energy, L.color = e, (0.45, 0.6, 1.0) if i == 0 else (0.5, 0.7, 1.0)
        o = bpy.data.objects.new(f"jl{i}", L)
        bpy.context.collection.objects.link(o)
        if i == 0:
            L.spot_size = 0.6
            o.location = O + Vector((1.5, 6.5, 4.2))
            o.rotation_euler = (math.radians(-60), 0, 0)
            o.rotation_euler = (Vector((0.6, 2.5, 0)) - Vector((1.5, 6.5, 4.2))).to_track_quat("-Z", "Y").to_euler()
        else:
            o.location = O + Vector((0.6, 2.4, 1.4))
        S.setdefault("jail_lights", []).append(L)


def build_river(S, M):
    O = RIVER_O
    S["river"] = plane("river", O, 400, M["water"])
    for sy in (-1, 1):
        box(f"bank{sy}", O + Vector((0, sy * 34, 0.6)), (400, 30, 3), M["earth"], bevel=0.5)
    vas = Person(M, "vasudev", O + Vector((-6, 0, -0.75)), rot_z=-math.pi / 2, cloth=(0.85, 0.82, 0.75))
    vas.pose("both_up")
    S["vasudev"] = vas
    basket = cyl("basket", (0, 0, 0), 0.34, 0.22, M["wood"], r2=0.42)
    basket.parent = vas.root
    basket.location = (0, 0, 2.15)
    baby = sphere("baby", (0, 0, 2.3), 0.13, flat("babyb", KRISHNA_SKIN, 0.5, emit=(0.2, 0.4, 1.0), strength=3.0))
    baby.parent = vas.root
    naga_m = noisy("naga", (0.02, 0.04, 0.03), (0.06, 0.09, 0.05), 0.3, 0.6, 9.0)
    for i in range(7):                        # body rising behind Vasudev
        s = sphere(f"naga_b{i}", (0, 0, 0), 0.22 - i * 0.012, naga_m)
        s.parent = vas.root
        s.location = (0, 0.55 + 0.05 * i, -0.2 + i * 0.42)
    for j in range(5):                        # five hoods fanned over the basket
        a = (j - 2) * 0.38
        h = sphere(f"naga_h{j}", (0, 0, 0), 0.34, naga_m, scale=(1, 0.35, 1.25))
        h.parent = vas.root
        h.location = (math.sin(a) * 0.55, 0.45 - 0.2 * abs(j - 2) * 0.3, 3.0 + math.cos(a) * 0.35)
        h.rotation_euler = (math.radians(-35), 0, -a)
    L = bpy.data.lights.new("babylight", "POINT")
    L.energy, L.color = 250, (0.5, 0.7, 1.0)
    setattr_safe(L, "use_shadow", False)
    o = bpy.data.objects.new("babylight", L)
    bpy.context.collection.objects.link(o)
    o.parent = vas.root
    o.location = (0, -0.6, 2.6)
    S["rain"] = rain(M)


def build_village(S, M):
    O = VILL_O
    plane("v_ground", O, 260, M["earth"])
    hut_wall, thatch = M["clay"], M["thatch"]
    hut = join([box("hw", (0, 0, 1.3), (4, 4, 2.6), hut_wall, bevel=0.1),
                cyl("hr", (0, 0, 3.6), 3.4, 2.2, thatch, r2=0.1, verts=12),
                box("hd", (0, -2.01, 1.0), (1.0, 0.05, 2.0), M["black"])], "hut_src")
    hut.location = O + Vector((-9, 9, 0))
    for i, (x, y, r) in enumerate(((7, 10, 0.3), (-15, 2, -0.6), (14, 1, 0.8), (0, 18, 0), (-6, -14, 3.0))):
        instance(hut, f"hut{i}", O + Vector((x, y, 0)), rot=(0, 0, r))
    # rope beam with the makhan matka
    for sx in (-1.4, 1.4):
        cyl(f"post{sx}", O + Vector((sx, 2, 1.5)), 0.08, 3.0, M["wood"])
    cyl("beam", O + Vector((0, 2, 3.0)), 0.07, 3.0, M["wood"], rot=(0, math.pi / 2, 0))
    cyl("rope", O + Vector((0, 2, 2.65)), 0.015, 0.7, M["wood"])
    S["matka"] = sphere("matka", O + Vector((0, 2, 2.15)), 0.32, M["clay2"], scale=(1, 1, 0.85))
    cyl("matka_neck", O + Vector((0, 2, 2.45)), 0.14, 0.14, M["clay2"])
    S["butter"] = sphere("butter", O + Vector((0, 2, 2.5)), 0.12, flat("butterm", (1, 0.95, 0.75), 0.4))
    k = Person(M, "bal_krishna", O + Vector((0, 1.6, 0)), rot_z=math.pi, skin=KRISHNA_SKIN, cloth=(0.95, 0.75, 0.1),
               crown=False, feather=True, scale=0.62)
    S["bal_krishna"] = k
    S["friends"] = []
    for i, (x, c) in enumerate(((-0.9, (0.9, 0.4, 0.1)), (0.95, (0.85, 0.85, 0.8)))):
        f = Person(M, f"gopa{i}", O + Vector((x, 1.2, 0)), rot_z=math.pi + 0.3 * (1 if x < 0 else -1), cloth=c,
                   scale=0.55)
        S["friends"].append(f)
    Person(M, "yashoda", O + Vector((-7.2, 6.6, 0)), rot_z=math.pi * 0.85, cloth=(0.75, 0.2, 0.35), kind="saree")
    # Govardhan: the hill held on one finger, villagers sheltering
    G = GOV_O
    plane("g_ground", G, 200, M["earth"])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=8, location=G + Vector((0, 0, 9.6)))
    hill = bpy.context.object
    hill.name = "govardhan"
    hill.scale = (1.15, 1.0, 0.55)
    tex = bpy.data.textures.new("hilltex", "CLOUDS")
    tex.noise_scale = 1.6
    d = hill.modifiers.new("disp", "DISPLACE")
    d.texture, d.strength = tex, 2.2
    hill.data.materials.append(M["earth"] if rk.MAN.get("tex") else noisy("hill", (0.12, 0.2, 0.06), (0.3, 0.24, 0.14), 0.9, 0.6, 0.4))
    for p in hill.data.polygons:
        p.use_smooth = True
    S["hill"] = hill
    gk = Person(M, "gov_krishna", G + Vector((0, 0, 0)), rot_z=math.pi, skin=KRISHNA_SKIN, cloth=(0.95, 0.75, 0.1),
                feather=True, flute=False, scale=0.85)
    gk.pose("up_R")
    S["gov_krishna"] = gk
    vill = crowd_mesh(M, "villager_src", (0.8, 0.55, 0.3))
    vill2 = crowd_mesh(M, "villager2_src", (0.7, 0.2, 0.3), kind="saree")
    rnd = random.Random(5)
    for i in range(34):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(2.2, 7.5)
        instance(vill if i % 2 else vill2, f"vill{i}", G + Vector((math.cos(a) * r, math.sin(a) * r, 0)),
                 rot=(0, 0, a + math.pi / 2 + rnd.uniform(-0.5, 0.5)), scale=rnd.uniform(0.75, 1.0))
    for i in range(3):
        L = bpy.data.lights.new(f"govlamp{i}", "POINT")
        L.energy, L.color = 900, (1, 0.6, 0.3)
        setattr_safe(L, "use_shadow", False)
        o = bpy.data.objects.new(f"govlamp{i}", L)
        bpy.context.collection.objects.link(o)
        o.location = G + Vector((math.cos(i * 2.1) * 4, math.sin(i * 2.1) * 4, 2.5))
    # Samba dressed as a pregnant woman, the youths, and three rishis
    A = VILL_O + Vector((6, -7, 0))
    sb = Person(M, "samba", A + Vector((0, 0, 0)), rot_z=math.pi * 0.5, cloth=(0.85, 0.2, 0.45), kind="saree")
    belly = sphere("samba_belly", (0, -0.22, 0.95), 0.2, M.setdefault("sareem", flat("sareem", (0.85, 0.2, 0.45), 0.8)))
    belly.parent = sb.root
    for i, (dx, dy) in enumerate(((-1.0, 0.8), (-1.3, -0.6), (-0.4, 1.3))):
        y = Person(M, f"youth{i}", A + Vector((dx, dy, 0)), rot_z=math.pi * 0.5 + (0.4 if dy > 0 else -0.4),
                   cloth=(0.9, 0.6, 0.15), top=(0.3, 0.5, 0.7), crown=i == 0)
        y.pose("point_R")
    for i, dy in enumerate((-1.2, 0.0, 1.2)):
        r = Person(M, f"rishi{i}", A + Vector((3.2, dy, -0.45)), rot_z=-math.pi * 0.5, cloth=(0.9, 0.45, 0.1),
                   top=(0.9, 0.45, 0.1), beard=True, hair=True)
        r.pose("teach" if i == 1 else "pray")
    L = bpy.data.lights.new("rishilight", "POINT")
    L.energy, L.color = 0, (1.0, 0.25, 0.1)
    S["rishi_light"] = L
    o = bpy.data.objects.new("rishilight", L)
    bpy.context.collection.objects.link(o)
    o.location = A + Vector((2.4, 0, 2.2))


def torch(name, loc, M, energy=260):
    cyl(name + "_stick", loc, 0.05, 0.8, M["wood"])
    f = sphere(name + "_flame", loc + Vector((0, 0, 0.5)), 1, M["flame"], scale=(0.09, 0.09, 0.2), seg=8)
    f.visible_shadow = False
    L = bpy.data.lights.new(name, "POINT")
    L.energy, L.color, L.shadow_soft_size = energy, (1.0, 0.55, 0.22), 0.1
    o = bpy.data.objects.new(name, L)
    bpy.context.collection.objects.link(o)
    o.location = loc + Vector((0, 0, 0.7))
    return L, f


def build_palace(S, M):
    O = PAL_O
    marble = M["marble"]
    box("p_floor", O + Vector((0, 0, -0.15)), (30, 40, 0.3), marble)
    box("p_back", O + Vector((0, 15, 5)), (30, 1, 10), M["stone"], bevel=0.1)
    for i in range(5):
        box(f"p_arch{i}", O + Vector((-10 + i * 5, 14.4, 3.2)), (2.4, 0.3, 5.2), M["black"])
    box("p_roof", O + Vector((0, 2, 10.3)), (30, 28, 0.6), M["stone"])
    col = join([cyl("pc", (0, 0, 4.5), 0.45, 9, M["stone"], verts=20),
                box("pcb", (0, 0, 0.3), (1.3, 1.3, 0.6), M["stone"], bevel=0.08),
                box("pct", (0, 0, 9.1), (1.4, 1.4, 0.5), M["gold"], bevel=0.08)], "pillar_src")
    col.location = O + Vector((-6, -10, 0))
    S["torches"] = []
    for side in (-6, 6):
        for i in range(6):
            p = col if (side, i) == (-6, 0) else instance(col, f"pillar{side}{i}", O + Vector((side, -10 + i * 4.5, 0)))
            L, f = torch(f"ptorch{side}{i}", O + Vector((side + (0.6 if side < 0 else -0.6), -10 + i * 4.5, 3.2)), M)
            S["torches"].append((L, f))
    box("dais", O + Vector((0, 11, 0.4)), (6, 4, 0.8), marble, bevel=0.05)
    box("throne", O + Vector((0, 11.6, 1.5)), (1.8, 1.2, 1.4), M["gold"], bevel=0.1)
    box("throne_back", O + Vector((0, 12.2, 2.8)), (1.9, 0.3, 2.6), M["gold"], bevel=0.15)
    S["red_carpet"] = box("carpet", O + Vector((0, 0, 0.01)), (3, 20, 0.02), flat("carpet", (0.45, 0.04, 0.03), 0.9))
    # characters (moved per act)
    S["krishna_p"] = Person(M, "krishna_p", HIDE, skin=KRISHNA_SKIN, cloth=(0.95, 0.75, 0.1), crown=True, feather=True)
    S["kansa"] = Person(M, "kansa", HIDE, cloth=(0.35, 0.03, 0.05), top=(0.2, 0.02, 0.03), crown=True, scale=1.12,
                        beard=False)
    S["ugrasen"] = Person(M, "ugrasen", HIDE, cloth=(0.9, 0.88, 0.8), crown=True, beard=True)
    S["duryodhan"] = Person(M, "duryodhan", HIDE, cloth=(0.4, 0.05, 0.12), top=(0.3, 0.04, 0.1), crown=True)
    L = bpy.data.lights.new("gandharikey", "POINT")
    L.energy, L.color = 0, (0.7, 0.8, 1.0)
    S["gandhari_key"] = L
    o = bpy.data.objects.new("gandharikey", L)
    bpy.context.collection.objects.link(o)
    o.location = O + Vector((-1.6, -0.6, 2.6))
    S["gandhari"] = Person(M, "gandhari", HIDE, cloth=(0.9, 0.88, 0.85), kind="saree", blindfold=True)
    courtier = crowd_mesh(M, "courtier_src", (0.6, 0.15, 0.15))
    S["courtiers"] = []
    for side in (-1, 1):
        for i in range(6):
            o = instance(courtier, f"court{side}{i}", HIDE, rot=(0, 0, -side * math.pi / 2), scale=0.95)
            S["courtiers"].append((o, O + Vector((side * 3.6, -6 + i * 2.6, 0))))


def build_walls(S, M):
    O = WALL_O
    plane("w_ground", O, 400, M["earth"])
    st = M["stone"]
    box("wall", O + Vector((0, 0, 4)), (3, 90, 8), st, bevel=0.2)
    m = box("merlon_src", O + Vector((-1.2, -44, 8.6)), (0.8, 1.2, 1.2), st)
    mod = m.modifiers.new("arr", "ARRAY")
    mod.count, mod.use_relative_offset, mod.use_constant_offset = 44, False, True
    mod.constant_offset_displace = (0, 2.0, 0)
    for sy in (-6, 6):
        box(f"tower{sy}", O + Vector((0, sy, 6)), (6, 5, 12), st, bevel=0.2)
    box("gate", O + Vector((-1.6, 0, 3)), (0.4, 6, 6), M["wood"])
    S["fires"] = []
    for i, y in enumerate((-30, -18, -9, 9, 18, 30)):
        L, f = torch(f"wfire{i}", O + Vector((-0.5, y, 8.3)), M, energy=900)
        f.scale = (3, 3, 3)
        S["fires"].append((L, f))
    soldier = crowd_mesh(M, "soldier_src", (0.45, 0.15, 0.1), spear=True, shield=True)
    army = empty("army", O)
    for r in range(8):
        for c in range(14):
            instance(soldier, f"sold{r}_{c}", (-6 - r * 2.2, -13 + c * 2.0 + (r % 2) * 0.8, 0),
                     rot=(0, 0, math.pi / 2), parent=army)
    S["army"] = army
    S["chariot_j"] = chariot(M, "jchariot", (0.4, 0.1, 0.1))
    S["chariot_j"].parent = army
    S["chariot_j"].location = (-1, 0, 0)
    S["chariot_j"].rotation_euler = (0, 0, math.pi)
    jr = Person(M, "jarasandh", (0, 0, 0), rot_z=math.pi / 2, cloth=(0.25, 0.25, 0.3), top=(0.2, 0.2, 0.25),
                crown=True, scale=1.1)
    jr.root.parent = army
    jr.root.location = (-0.6, 0, 1.4)
    jr.pose("fight")
    k = Person(M, "krishna_w", O + Vector((0.4, -2.2, 8.0)), rot_z=-math.pi / 2, skin=KRISHNA_SKIN,
               cloth=(0.95, 0.75, 0.1), crown=True, feather=True)
    k.pose("point_R")
    b = Person(M, "balram_w", O + Vector((0.4, 2.2, 8.0)), rot_z=-math.pi / 2, skin=(0.8, 0.66, 0.55),
               cloth=(0.1, 0.2, 0.55), crown=True)
    b.pose("fight")


def chariot(M, name, col):
    wood, gold = M["wood"], M["gold"]
    parts = [box(name + "_bed", (0, 0, 1.2), (2.6, 1.8, 0.4), wood, bevel=0.05),
             box(name + "_rail", (0.4, 0, 1.75), (1.6, 1.8, 0.7), M["wood"], bevel=0.05),
             cyl(name + "_pole", (-2.2, 0, 1.05), 0.06, 3.0, wood, rot=(0, math.pi / 2, 0)),
             cyl(name + "_flagpole", (1.1, 0.7, 3.2), 0.04, 3.4, wood),
             box(name + "_flag", (1.1, 0.7, 4.4), (0.02, 0.9, 0.6), flat(name + "f", (1.0, 0.45, 0.05), 0.6,
                                                                       emit=(1, 0.4, 0), strength=0.6))]
    for sy in (-1, 1):
        parts.append(torus(name + f"_wheel{sy}", (0.3, sy * 1.0, 0.85), 0.8, 0.07, gold, rot=(math.pi / 2, 0, 0)))
        for k in range(6):
            a = k * math.pi / 3
            parts.append(box(name + f"_sp{sy}{k}", (0.3, sy * 1.0, 0.85), (0.05, 0.05, 1.55), wood, rot=(0, a, 0)))
    for i, sy in enumerate((-1.05, -0.35, 0.35, 1.05)):
        if not rk.MAN.get("tex"):          # primitive horses read as toys in the realistic look
            parts += horse(M, f"{name}_h{i}", (-3.6, sy, 0))
    return join(parts, name)


def horse(M, name, at):
    w = M["horsewhite"]
    x, y, z = at
    return [sphere(name + "b", (x, y, z + 1.25), 1, w, scale=(0.9, 0.28, 0.36)),
            cyl(name + "n", (x - 0.85, y, z + 1.6), 0.15, 0.8, w, rot=(0, math.radians(-40), 0), r2=0.1),
            box(name + "h", (x - 1.25, y, z + 1.95), (0.5, 0.17, 0.2), w, bevel=0.06, rot=(0, math.radians(30), 0)),
            cyl(name + "l1", (x - 0.6, y, z + 0.5), 0.06, 1.0, w), cyl(name + "l2", (x + 0.6, y, z + 0.5), 0.06, 1.0, w)]


def build_dwarka(S, M):
    O = DWK_O
    S["sea"] = plane("sea", O, 900, M["sea"])
    box("d_land", O + Vector((40, 0, 0.6)), (80, 120, 1.4), M["sandstone"], bevel=0.5)
    house = join([box("dh", (0, 0, 2), (4, 4, 4), M["white"], bevel=0.1),
                  sphere("dd", (0, 0, 4.2), 1.6, M["gold"], scale=(1, 1, 0.8))], "dhouse_src")
    temple = join([box("dt", (0, 0, 2.5), (5, 5, 5), M["sandstone"], bevel=0.2),
                   cyl("ds", (0, 0, 8), 2.6, 6.5, M["gold"], r2=0.3, verts=8)], "dtemple_src")
    house.location = O + Vector((12, -20, 1.3))
    temple.location = O + Vector((60, 40, 1.3))
    rnd = random.Random(9)
    for i in range(46):
        x, y = rnd.uniform(8, 70), rnd.uniform(-50, 50)
        src = temple if i % 6 == 0 else house
        instance(src, f"dbuild{i}", O + Vector((x, y, 1.3)), rot=(0, 0, rnd.uniform(0, 1.5)),
                 scale=rnd.uniform(0.8, 1.6) * (1 + x / 60))
    box("d_palace", O + Vector((10, 0, 3.3)), (10, 14, 4), M["white"], bevel=0.2)
    sphere("d_palace_dome", O + Vector((10, 0, 6.4)), 4, M["gold"], scale=(1, 1, 0.9))
    lamp_m = M["flame"]
    lsrc = sphere("dlamp_src", O + Vector((1.5, -50, 1.5)), 0.25, lamp_m, seg=8)
    for i in range(1, 50):
        instance(lsrc, f"dlamp{i}", O + Vector((1.5, -50 + i * 2.0, 1.5)))
    k = Person(M, "krishna_d", O + Vector((6.2, -2, 5.3)), rot_z=math.pi / 2, skin=KRISHNA_SKIN,
               cloth=(0.95, 0.75, 0.1), crown=True, feather=True)
    k.pose("point_R", 0.6)
    S["krishna_d"] = k


def build_field(S, M):
    O = FIELD_O
    plane("f_ground", O, 600, M["earth"] if rk.MAN.get("tex") else noisy("field", (0.25, 0.2, 0.12), (0.32, 0.28, 0.15), 0.95, 0.4, 0.08))
    kaur = crowd_mesh(M, "kaurava_src", (0.5, 0.08, 0.08), spear=True, shield=True)
    pand = crowd_mesh(M, "pandava_src", (0.85, 0.82, 0.7), spear=True, shield=True)
    banner = join([cyl("bp", (0, 0, 3), 0.04, 6, M["wood"]),
                   box("bf", (0, 0.45, 5.4), (0.02, 0.9, 1.1), flat("banner", (0.9, 0.5, 0.05), 0.6))], "banner_src")
    banner.location = O + Vector((-30, -18, 0))
    for side, src in ((-1, kaur), (1, pand)):
        for r in range(6):
            for c in range(22):
                instance(src, f"army{side}{r}{c}", O + Vector((-24 + c * 2.2, side * (14 + r * 2.0), 0)),
                         rot=(0, 0, -side * math.pi / 2))
        for c in range(6):
            instance(banner, f"ban{side}{c}", O + Vector((-22 + c * 8, side * 13, 0)))
    S["gita_chariot"] = chariot(M, "gchariot", (0.42, 0.26, 0.14))
    S["gita_chariot"].location = O + Vector((2, 0, 0))
    k = Person(M, "krishna_f", O + Vector((1.2, 0, 1.4)), rot_z=math.pi / 2 + 0.25, skin=KRISHNA_SKIN,
               cloth=(0.95, 0.75, 0.1), crown=True, feather=True)
    S["krishna_f"] = k
    a = Person(M, "arjun", O + Vector((2.6, 0.2, 1.1)), rot_z=-math.pi / 2, cloth=(0.85, 0.85, 0.8),
               top=(0.6, 0.6, 0.62), crown=True, scale=0.82)
    a.pose("pray")
    S["halo"] = torus("halo", HIDE, 0.32, 0.03, flat("halom", (1, 0.85, 0.4), 0.3, emit=(1, 0.8, 0.3), strength=5),
                      rot=(0, math.pi / 2, 0))
    L = bpy.data.lights.new("halolight", "POINT")
    L.energy, L.color = 0, (1, 0.85, 0.5)
    S["halo_light"] = L
    o = bpy.data.objects.new("halolight", L)
    bpy.context.collection.objects.link(o)
    o.location = O + Vector((1.2, 0, 3.4))


def build_shore(S, M):
    O = SHORE_O
    S["shore_sea"] = plane("shore_sea", O + Vector((-150, 0, 0)), 500, M["sea"])
    box("sand", O + Vector((60, 0, 0.0)), (120, 200, 0.4), M["sand"])
    reed_m = noisy("reed", (0.35, 0.4, 0.15), (0.55, 0.5, 0.25), 0.8, 0.2, 2.0)
    reed = cyl("reed_src", O + Vector((10, 30, 0.9)), 0.03, 1.8, reed_m, r2=0.0, verts=5)
    rnd = random.Random(4)
    for i in range(240):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 10)
        instance(reed, f"reed{i}", O + Vector((14 + math.cos(a) * r, -12 + math.sin(a) * r * 1.6, 0.9)),
                 rot=(rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), 0), scale=rnd.uniform(0.7, 1.4))
    # musal and the dust it becomes
    S["musal"] = cyl("musal", O + Vector((6, 6, 0.75)), 0.12, 1.5, M["iron"], rot=(0, math.pi / 2 - 0.2, 0))
    box("grindstone", O + Vector((6, 6, 0.3)), (2.2, 1.2, 0.5), M["stone"], bevel=0.1)
    dsrc = sphere("mdust_src", HIDE, 0.18, flat("mdust", (0.6, 0.55, 0.45), 0.4, metal=0.5, emit=(1.0, 0.75, 0.4),
                                               strength=6), seg=6)
    S["mdust"] = [(instance(dsrc, f"md{i}", HIDE), (rnd.uniform(0, 1), rnd.uniform(-1, 1), rnd.uniform(0, 1)))
                  for i in range(90)]
    for i, x in enumerate((7.5, 4.5)):
        p = Person(M, f"grinder{i}", O + Vector((x, 7.2, 0.2)), rot_z=math.pi * (0.8 if i else 1.2),
                   cloth=(0.6, 0.45, 0.3))
        p.pose("down")
    # Yadava fighters at Prabhas
    S["fighters"] = []
    for i in range(8):
        side = 1 if i % 2 else -1
        p = Person(M, f"yadav{i}", O + Vector((14 + (i // 2) * 2.4, -12 + side * 1.2, 0.2)),
                   rot_z=side * math.pi / 2, cloth=((0.7, 0.3, 0.1) if side > 0 else (0.25, 0.3, 0.6)), crown=i < 2)
        rod = cyl(f"rod{i}", (0, -0.1, -0.6), 0.03, 1.6, reed_m)
        rod.parent = p.arms["R"]
        S["fighters"].append((p, Vector(p.root.location), side))
    S["balram_orb"] = sphere("orb", HIDE, 0.35, flat("orbm", (1, 1, 1), 0.3, emit=(0.9, 0.95, 1.0), strength=40))
    # peepal tree at Bhalka
    T = O + Vector((30, 22, 0))
    if rk.MAN.get("tex"):
        rk.tree(T, height=10, trunk_r=0.85, canopy=7, leaves=8000, seed=3)
        for j, (dx, dy) in enumerate(((-14, 12), (12, 16), (-22, 28), (20, 32), (-6, 38))):
            rk.tree(T + Vector((dx, dy, 0)), height=rnd.uniform(9, 13), trunk_r=0.45, canopy=rnd.uniform(5, 7),
                    leaves=3500, seed=10 + j)
        patch = rk.terrain(40, rk.pbr("bh_floor", "forest_floor", scale=10), height=0.0, sub=6, loc=T + Vector((0, 0, 0.21)))
        rk.scatter(patch, rk.grass_clump("bh_grass", col=(0.12, 0.17, 0.05), dry=0.4), 26000, size=1.0, size_rand=0.6)
    else:
        bark = noisy("bark", (0.18, 0.13, 0.08), (0.3, 0.22, 0.14), 0.9, 0.8, 3.0)
        cyl("trunk", T + Vector((0, 0, 2.5)), 0.6, 5, bark, r2=0.4, verts=12)
    k = Person(M, "krishna_b", T + Vector((0.4, -1.0, 0.2)), rot_z=math.pi * 0.25, skin=KRISHNA_SKIN,
               cloth=(0.95, 0.75, 0.1), crown=True, feather=True, flute=True, sitting=True)
    k.root.rotation_euler = (0, 0, math.pi * 0.25)
    rock = sphere("bh_rock", T + Vector((0.4, -1.0, 0.38)), 0.5, M["stone"], scale=(1.1, 0.8, 0.55))
    k.pose("flute")
    S["krishna_b"] = k
    jara = Person(M, "jara", T + Vector((7.0, 10.0, 0.2)), rot_z=-0.6, skin=(0.3, 0.2, 0.12),
                  cloth=(0.3, 0.2, 0.1), hair=True, scale=0.9)
    jara.pose("bow")
    S["arrow"] = cyl("arrow", HIDE, 0.015, 0.8, M["wood"], rot=(0, math.pi / 2, 0))
    S["arrow_path"] = (T + Vector((6.6, 9.4, 1.4)), T + Vector((0.8, -1.6, 0.4)))
    S["glow_pillar"] = cyl("glowp", HIDE, 0.5, 40, flat("glowpm", (1, 0.85, 0.5), 0.4, emit=(1, 0.8, 0.4), strength=1.6))
    S["glow_pillar"].visible_shadow = False
    L = bpy.data.lights.new("nijlight", "POINT")
    L.energy, L.color, L.shadow_soft_size = 0, (1, 0.8, 0.45), 1.0
    S["nij_light"] = L
    o = bpy.data.objects.new("nijlight", L)
    bpy.context.collection.objects.link(o)
    o.location = T + Vector((0.4, -1, 2.5))
    S["tree_at"] = T


def build(samples, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    e = sc.eevee
    for k, v in (("taa_render_samples", samples), ("use_shadows", True), ("shadow_ray_count", 1),
                 ("shadow_step_count", 4), ("use_volumetric_shadows", False), ("volumetric_tile_size", "16"),
                 ("volumetric_samples", 32), ("volumetric_end", 200.0), ("use_raytracing", False),
                 ("use_gtao", True)):
        setattr_safe(e, k, v)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "AgX - Punchy"):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            pass
    M = {
        "stone": noisy("stone", (0.5, 0.42, 0.33), (0.3, 0.25, 0.2), 0.8, 0.4, 0.8),
        "darkstone": noisy("dstone", (0.2, 0.19, 0.18), (0.1, 0.09, 0.09), 0.9, 0.6, 1.2),
        "marble": noisy("marble", (0.85, 0.82, 0.76), (0.62, 0.58, 0.52), 0.25, 0.05, 0.6),
        "sandstone": noisy("sandst", (0.72, 0.55, 0.36), (0.55, 0.4, 0.26), 0.8, 0.3, 0.6),
        "earth": noisy("earth", (0.3, 0.22, 0.13), (0.2, 0.25, 0.1), 0.95, 0.4, 0.1),
        "sand": noisy("sandm", (0.75, 0.62, 0.42), (0.6, 0.5, 0.34), 0.95, 0.3, 0.2),
        "clay": noisy("clay", (0.6, 0.38, 0.22), (0.5, 0.3, 0.18), 0.9, 0.3, 1.0),
        "clay2": flat("clay2", (0.45, 0.18, 0.08), 0.6),
        "thatch": noisy("thatch", (0.55, 0.42, 0.2), (0.38, 0.28, 0.12), 0.95, 0.9, 6.0),
        "wood": flat("wood", (0.28, 0.16, 0.08), 0.7),
        "white": flat("whitew", (0.85, 0.82, 0.75), 0.6),
        "gold": flat("gold", (0.9, 0.62, 0.2), 0.3, metal=1.0),
        "iron": flat("iron", (0.25, 0.25, 0.27), 0.4, metal=1.0),
        "black": flat("black", (0.01, 0.01, 0.01), 0.9),
        "horsewhite": _hk.skin_mat("horsew", (0.72, 0.68, 0.62), rough=0.55, sss=0.08),
        "flame": flat("flame", (1, 0.5, 0.15), 0.5, emit=(1.0, 0.45, 0.1), strength=30.0),
        "water": water("riverw", (0.02, 0.04, 0.06), 0.08),
        "sea": water("seaw", (0.02, 0.09, 0.14), 0.05),
        "dust": flat("dust", (1, 0.9, 0.7), 0.5, emit=(1.0, 0.82, 0.55), strength=8.0),
    }
    if rk.MAN.get("tex"):
        M.update({
            "stone": rk.pbr("stone_p", "sandstone", scale=0.5, tint=(1.0, 0.88, 0.72), box=True),
            "darkstone": rk.pbr("dstone_p", "sandstone", scale=0.6, tint=(0.4, 0.38, 0.36), box=True),
            "marble": rk.pbr("marble_p", "marble", scale=0.35, rough_add=-0.15, box=True),
            "sandstone": rk.pbr("sandst_p", "sandstone", scale=0.4, tint=(1.0, 0.82, 0.6), box=True),
            "earth": rk.pbr("earth_p", "ground_dirt", scale=0.25, box=True),
            "sand": rk.pbr("sand_p", "sand", scale=0.3, box=True),
            "clay": rk.pbr("clay_p", "ground_dirt", scale=0.6, tint=(1.0, 0.7, 0.5), box=True),
            "wood": rk.pbr("wood_p", "wood", scale=0.9, tint=(0.75, 0.55, 0.4), box=True),
        })
        M["gold"] = _hk.gold_mat()
    S = {"sc": sc, "M": M}
    # each set lives in its own collection; apply() renders only the active one
    S["groups"] = {}
    for grp, fn in (("map", build_map), ("jail", build_jail), ("river", build_river), ("village", build_village),
                    ("palace", build_palace), ("walls", build_walls), ("dwarka", build_dwarka),
                    ("field", build_field), ("shore", build_shore)):
        before = set(bpy.data.objects)
        fn(S, M)
        col = bpy.data.collections.new("set_" + grp)
        sc.collection.children.link(col)
        for o in set(bpy.data.objects) - before:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        S["groups"][grp] = col
    # sky
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements.new(0.06)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    S["sky"], S["bg"] = ramp, bg
    S["env"], S["env_img"] = None, {}
    if rk.MAN.get("hdri"):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        S["env_img"] = {r: bpy.data.images.load(p) for r, p in rk.MAN["hdri"].items() if os.path.exists(p)}
        bg2 = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(env.outputs["Color"], bg2.inputs["Color"])
        bg2.inputs["Strength"].default_value = 1.0
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes["World Output"]
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg2.outputs["Background"], mix.inputs[1])
        nt.links.new(bg.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        S["env"], S["bg_env"] = env, bg2
    setattr_safe(e, "shadow_pool_size", "1024")
    # fog volume that follows the active set
    fm = bpy.data.materials.new("fog")
    fm.use_nodes = True
    fnt = fm.node_tree
    fnt.nodes.remove(fnt.nodes["Principled BSDF"])
    vol = fnt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Anisotropy"].default_value = 0.55
    fnt.links.new(vol.outputs["Volume"], fnt.nodes["Material Output"].inputs["Volume"])
    S["fogbox"] = box("fogbox", (0, 0, 30), (360, 360, 60), fm)
    S["fogbox"].visible_shadow = False
    S["fog"] = vol
    sun = bpy.data.lights.new("sun", "SUN")
    sun.angle = math.radians(2.0)
    S["sun"] = bpy.data.objects.new("sun", sun)
    sc.collection.objects.link(S["sun"])
    cam = bpy.data.cameras.new("cam")
    cam.clip_end = 1500
    S["cam"] = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(S["cam"])
    sc.camera = S["cam"]
    dsrc = sphere("dust_src", HIDE, 0.016, M["dust"], seg=6)
    dsrc.visible_shadow = False
    rnd = random.Random(11)
    S["dust"] = [(dsrc if k == 0 else instance(dsrc, f"dust{k}", HIDE),
                  (rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(1.5, 9), rnd.uniform(0, 6.28)))
                 for k in range(110)]
    for o, _ in S["dust"]:
        o.visible_shadow = False
    return S


# ── shots ─────────────────────────────────────────────────────────────────
# light presets: sun (azimuth deg, elevation deg, colour, energy), sky (horizon, zenith, strength), fog
NIGHT = dict(env="night", sun=(200, 35, (0.5, 0.62, 1.0), 0.6), sky=((0.04, 0.06, 0.12), (0.005, 0.01, 0.03), 0.6), fog=0.01,
             fogc=(0.5, 0.6, 0.8))
GOLD = dict(env="dusk", sun=(250, 18, (1.0, 0.7, 0.42), 4.5), sky=((1.0, 0.62, 0.35), (0.2, 0.3, 0.6), 0.8), fog=0.004,
            fogc=(1, 0.85, 0.7))
DUSK = dict(env="dusk", sun=(260, 6, (1.0, 0.42, 0.2), 3.5), sky=((0.9, 0.3, 0.15), (0.12, 0.08, 0.2), 0.6), fog=0.008,
            fogc=(1, 0.6, 0.45))
DAWN = dict(env="dawn", sun=(10, 8, (1.0, 0.65, 0.4), 4.0), sky=((1.0, 0.6, 0.4), (0.25, 0.32, 0.55), 0.8), fog=0.012,
            fogc=(1, 0.85, 0.72))
STORM = dict(env="night", sun=(200, 40, (0.55, 0.62, 0.8), 2.2), sky=((0.2, 0.23, 0.3), (0.07, 0.08, 0.12), 0.8),
             fog=0.008, fogc=(0.6, 0.65, 0.75))
INDOOR = dict(env="indoor", sun=(200, 45, (1.0, 0.85, 0.7), 1.0), sky=((0.15, 0.12, 0.1), (0.05, 0.05, 0.06), 0.25), fog=0.006,
              fogc=(1, 0.75, 0.5))
GLOOM = dict(env="night", sun=(200, 45, (0.5, 0.6, 0.9), 0.4), sky=((0.04, 0.05, 0.1), (0.01, 0.01, 0.03), 0.2), fog=0.01,
             fogc=(0.45, 0.55, 0.8))
TABLE = dict(env="indoor", sun=(230, 50, (1.0, 0.85, 0.7), 2.5), sky=((0.08, 0.05, 0.04), (0.02, 0.015, 0.01), 0.3), fog=0.0,
             fogc=(1, 0.8, 0.6))


def S_(o, loc, tgt, lens, light, fog_at, **kw):
    d = dict(loc=Vector(o) + Vector(loc), tgt=Vector(o) + Vector(tgt), lens=lens, fog_at=Vector(fog_at), **light)
    d.update(kw)
    return d


def shot(act, p, t):
    k = ease(p)
    if act == "hook":
        if p < 0.42:                                      # jail bars, divine glow, chains fall
            q = ease(p / 0.42)
            return S_(JAIL_O, lv((0, -7, 1.7), (0, -4.6, 1.6), q), (0.3, 2.4, 1.2), 32, NIGHT, JAIL_O, set="jail",
                      chain=q)
        q = ease((p - 0.42) / 0.58)
        return S_(MAP_O, lv((4, -26, 40), (4, -18, 44), q), (3, 1, 0), 30, TABLE, MAP_O, set="map", route=q,
                  pins=list(PLACES))
    if act == "janm":
        return S_(RIVER_O, lv((-9.5, -4.2, 1.0), (-4.5, -3.6, 1.3), k), lv((-8, 0, 2.0), (-3, 0, 2.2), k), 30, STORM,
                  RIVER_O, set="river", walk=p, rain=True, lightning=True)
    if act == "bachpan":
        if p < 0.45:
            q = ease(p / 0.45)
            return S_(VILL_O, lv((2.5, -3.5, 1.3), (1.6, -2.6, 1.2), q), (0, 2, 1.6), 30, GOLD, VILL_O, set="vill",
                      reach=q)
        q = ease((p - 0.45) / 0.55)
        return S_(GOV_O, lv((0, -11, 1.4), (0, -14.5, 2.6), q), (0, 0, 4.2), 26, STORM, GOV_O, set="gov", lift=q,
                  rain=True)
    if act == "kansa":
        if p < 0.55:
            q = ease(p / 0.55)
            return S_(PAL_O, lv((-3.2, -5.5, 1.9), (-2.4, -4.0, 1.8), q), (0, 0.2, 1.4), 30, INDOOR, PAL_O, set="pal",
                      scene="kansa", q=q)
        q = ease((p - 0.55) / 0.45)
        return S_(PAL_O, lv((-2.6, 5.0, 1.8), (-2.0, 6.4, 1.8), q), (0, 11.4, 1.9), 32, INDOOR, PAL_O, set="pal",
                  scene="ugrasen", q=q)
    if act == "jarasandh":
        return S_(WALL_O, lv((-34, -20, 5), (-28, -16, 7), k), (-6, 0, 4), 28, DUSK, WALL_O, set="walls", march=p)
    if act == "dwarka":
        if p < 0.38:
            q = ease(p / 0.38)
            return S_(MAP_O, lv((-1, -14, 30), (-5, -12, 26), q), (-4, 2, 0), 32, TABLE, MAP_O, set="map",
                      route=1.0, pins=["MATHURA", "DWARKA"], focus="DWARKA")
        q = ease((p - 0.38) / 0.62)
        return S_(DWK_O, lv((-40, -38, 14), (-28, -24, 10), q), (14, 0, 4), 28, GOLD, DWK_O + Vector((20, 0, 0)),
                  set="dwarka", sun=(110, 10, (1.0, 0.62, 0.35), 4.0))
    if act in ("shantidoot", "inkaar"):
        a = act == "inkaar"
        loc = lv((0.6, -0.5, 2.2), (0.5, 1.5, 2.1), k) if not a else lv((1.5, 4, 1.8), (0.9, 6.5, 1.9), k)
        tgt = (0, 11.6, 2.0) if not a else (0, 11.6, 2.2)
        light = INDOOR if not a else dict(INDOOR, sky=((0.2, 0.05, 0.04), (0.05, 0.01, 0.01), 0.2))
        return S_(PAL_O, loc, tgt, 30 if not a else 34, light, PAL_O, set="pal", scene=act, q=k)
    if act == "gita":
        return S_(FIELD_O, lv((6.8, -3.4, 2.5), (5.2, -2.4, 2.4), k), (1.2, 0, 2.3), 30, dict(DAWN, fog=0.004),
                  FIELD_O, set="field",
                  halo=ease((p - 0.35) / 0.4))
    if act == "gandhari":
        return S_(PAL_O, lv((-2.6, -2.4, 1.7), (-2.0, -1.6, 1.7), k), (0, 1.6, 1.5), 34, GLOOM, PAL_O, set="pal",
                  scene="gandhari", q=k)
    if act == "samba":
        return S_(VILL_O, lv((1.5, -12.5, 1.8), (2.5, -11.2, 1.7), k), (7.5, -7, 1.2), 30,
                  dict(GOLD, sun=(250, 14, (1.0, 0.55, 0.3), 3.5)), VILL_O, set="samba", q=k)
    if act == "musal":
        return S_(SHORE_O, lv((9.5, 1.2, 1.7), (9.0, 2.0, 2.0), k), lv((6, 6, 0.8), (0, 7, 1.4), k), 30,
                  dict(DUSK, sun=(250, 12, (1.0, 0.5, 0.25), 3.5)), SHORE_O, set="shore", grind=p)
    if act == "prabhas":
        return S_(SHORE_O, lv((26, -26, 3.2), (24, -22, 2.8), k), (16, -12, 1.2), 30, DUSK, SHORE_O, set="shore",
                  fight=p)
    T = Vector((30, 22, 0))
    if act == "bhalka":
        return S_(SHORE_O, lv(T + Vector((-5, -13, 2.2)), T + Vector((-4, -11, 2.0)), k), T + Vector((0.5, -1, 2.6)),
                  28, dict(DUSK, sun=(270, 5, (1.0, 0.45, 0.25), 3.0)), SHORE_O + T, set="bhalka", arrow=p)
    if act == "nijdhaam":
        return S_(SHORE_O, lv(T + Vector((-4, -11, 2.0)), T + Vector((-7, -18, 4)), k), T + Vector((0.5, -1, 3.0 + 1.5 * k)),
                  30, dict(DUSK, sun=(270, 3, (1.0, 0.45, 0.25), 2.5)), SHORE_O + T, set="bhalka", arrow=1.0,
                  glow=k)
    # cta: the map again, every place lit
    return S_(MAP_O, lv((14, -24, 40), (8, -26, 42), k), (3, 1, 0), 30, TABLE, MAP_O, set="map", route=1.0,
              pins=list(PLACES), allpins=True)


def act_at(t, acts, tl, total):
    for i in range(len(acts)):
        s = tl[i][0] if i else 0.0
        e = tl[i + 1][0] if i + 1 < len(acts) else total
        if t < e or i == len(acts) - 1:
            return acts[i], max(0.0, min(1.0, (t - s) / max(e - s, 0.01))), i
    return acts[-1], 1.0, len(acts) - 1


def sun_vec(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def place(person, loc, rot_z=None):
    person.root.location = loc
    if rot_z is not None:
        person.root.rotation_euler = (0, 0, rot_z)


SET_GROUP = {"map": "map", "jail": "jail", "river": "river", "vill": "village", "gov": "village",
             "samba": "village", "pal": "palace", "walls": "walls", "dwarka": "dwarka", "field": "field",
             "shore": "shore", "bhalka": "shore"}


def apply(S, sh, t):
    act_grp = SET_GROUP.get(sh["set"])
    for g, col in S.get("groups", {}).items():
        col.hide_render = g != act_grp
    cam = S["cam"]
    loc = sh["loc"] + Vector((0.08 * math.sin(t * 0.6), 0, 0.05 * math.sin(t * 0.45)))
    cam.location = loc
    cam.rotation_euler = (sh["tgt"] - loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = sh["lens"]
    az, el, col, en = sh["sun"]
    if sh.get("lightning"):
        flash = max(0.0, 1 - abs(((t * 0.9) % 1.7) - 0.15) * 14) + max(0.0, 1 - abs(((t * 0.9) % 1.7) - 0.4) * 18)
        en = en + 10 * flash
        sh["sky"] = (tuple(c + 0.5 * flash for c in sh["sky"][0]), sh["sky"][1], sh["sky"][2] + flash)
    v = sun_vec(az, el)
    S["sun"].rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    S["sun"].data.color, S["sun"].data.energy = col, en
    hz, zn, strength = sh["sky"]
    if S.get("env") is not None:
        img = S["env_img"].get(sh.get("env", "dawn")) or next(iter(S["env_img"].values()))
        if S["env"].image is not img:
            S["env"].image = img
        S["bg_env"].inputs["Strength"].default_value = max(0.15, strength * 1.2)
    el_ = S["sky"].color_ramp.elements
    el_[0].color = (*[c * 0.4 for c in hz], 1)
    el_[1].color = (*zn, 1)
    el_[2].color = (*hz, 1)
    S["bg"].inputs["Strength"].default_value = strength
    S["fogbox"].location = sh["fog_at"] + Vector((0, 0, 30))
    S["fog"].inputs["Density"].default_value = sh["fog"]
    S["fog"].inputs["Color"].default_value = (*sh["fogc"], 1)
    for nm in ("water", "sea"):
        node = S["M"][nm].node_tree.nodes.get("ripple")
        if node:
            node.inputs["W"].default_value = t * 0.6
    place_rain(S["rain"], cam, t, sh.get("rain", False), sh["lens"])
    # dust motes in daylight shots
    on = sh["set"] in ("vill", "samba", "dwarka", "field", "shore", "bhalka", "map", "pal")
    m = cam.matrix_world
    tan = 36 / sh["lens"] / 2
    for o, (u, vv, dep, ph) in S["dust"]:
        if not on:
            o.location = HIDE
            continue
        z = ((dep + t * 0.15) % 7.5) + 1.5
        o.location = m @ Vector((u * z * tan * 0.56 + 0.15 * math.sin(t * 0.7 + ph),
                                 ((vv + t * 0.03 + 1) % 2 - 1) * z * tan, -z))
    st = sh["set"]
    if st == "map":
        route = sh.get("route", 0.0)
        n = len(S["dots"])
        for i, (o, q) in enumerate(S["dots"]):
            o.location = q if i < route * n else HIDE
        for name, (h, p) in S["pins"].items():
            lit = name in sh.get("pins", []) or sh.get("allpins")
            s = (1.0 + 0.15 * math.sin(t * 5)) if lit else 0.45
            if sh.get("focus") == name:
                s *= 1.6
            h.scale = (s, s, s)
    if st == "jail":
        q = sh.get("chain", 0)
        for i, (c, base) in enumerate(S["chains"]):
            c.location = base + Vector((0, 0, -min(1.0, q * 1.6) * (base.z - 0.05 - i * 0.02) * ease(q * 1.4)))
        S["baby_glow"].scale = (1 + q,) * 3
        for L in S["jail_lights"][1:]:
            L.energy = 120 + 900 * q
    if st == "river":
        w = sh.get("walk", 0)
        place(S["vasudev"], RIVER_O + Vector((-8 + 5 * w, 0, -0.75 + 0.06 * math.sin(t * 3))))
    if st == "vill":
        q = sh.get("reach", 0)
        S["bal_krishna"].pose("reach", q)
        S["bal_krishna"].root.location = VILL_O + Vector((0, 1.6, 0.25 * q))
        S["butter"].location = VILL_O + Vector((0, 2, 2.5 - 0.9 * max(0, q - 0.6) / 0.4 * 0))
    if st == "gov":
        q = sh.get("lift", 0)
        S["hill"].location = GOV_O + Vector((0, 0, 7.2 + 2.4 * q))
    if st == "pal":
        sc = sh["scene"]
        q = sh.get("q", 0)
        S["gandhari_key"].energy = 260 if sc == "gandhari" else 0
        for P in ("krishna_p", "kansa", "ugrasen", "duryodhan", "gandhari"):
            place(S[P], HIDE)
        for o, pos in S["courtiers"]:
            o.location = pos if sc in ("shantidoot", "inkaar") else HIDE
        for L, f in S["torches"]:
            L.energy = (150 if sc == "gandhari" else 260) * (1 + 0.15 * math.sin(t * 17 + f.location.y))
        if sc == "kansa":
            place(S["krishna_p"], PAL_O + Vector((-0.2, -1.6, 0)), 0.0)
            S["krishna_p"].pose("fight", min(1, q * 2))
            fall = ease((q - 0.45) / 0.45)
            place(S["kansa"], PAL_O + Vector((0.2, 1.0 + 0.8 * fall, 0)), math.pi)
            S["kansa"].root.rotation_euler = (math.radians(-80) * fall, 0, math.pi)
            S["kansa"].pose("fight")
        elif sc == "ugrasen":
            place(S["ugrasen"], PAL_O + Vector((0, 10.4, 0.8)), math.pi)
            place(S["krishna_p"], PAL_O + Vector((0.9, 8.6, 0)), math.pi)
            S["krishna_p"].pose("pray", q)
        elif sc in ("shantidoot", "inkaar"):
            place(S["duryodhan"], PAL_O + Vector((0, 10.4, 0.8)), math.pi)
            S["duryodhan"].pose("point_R" if sc == "inkaar" else "idle", q)
            place(S["krishna_p"], PAL_O + Vector((0, 4.5, 0)), 0.0)
            S["krishna_p"].pose("teach" if sc == "shantidoot" else "idle", q)
        elif sc == "gandhari":
            place(S["gandhari"], PAL_O + Vector((0, 1.6, 0)), math.pi)
            S["gandhari"].pose("point_R", q)
            place(S["krishna_p"], PAL_O + Vector((-0.6, -0.4, 0)), 0.0)
            S["krishna_p"].pose("pray")
    if st == "field":
        h = sh.get("halo", 0)
        S["halo"].location = FIELD_O + Vector((1.45, 0, 3.05)) if (h > 0 and not rk.MAN.get("tex")) else HIDE
        S["halo"].scale = (0.4 + 0.8 * h,) * 3
        S["halo_light"].energy = 800 * h
        S["krishna_f"].pose("teach", h)
    S["rishi_light"].energy = 2500 * ease((sh.get("q", 0) - 0.4) / 0.5) if st == "samba" else 0
    if st == "shore":
        g = sh.get("grind")
        if g is not None:
            S["musal"].scale = (max(0.05, 1 - g),) * 3
            for o, (ph, sy, sp) in S["mdust"]:
                tt = g * 1.6 - ph * 0.6
                o.location = (SHORE_O + Vector((6 - tt * 14, 6 + sy * tt * 4, 0.9 + tt * 2.5 - tt * tt * 1.2))
                              if tt > 0 else HIDE)
        else:
            S["musal"].scale = (0.01,) * 3
            for o, _ in S["mdust"]:
                o.location = HIDE
        f = sh.get("fight")
        for i, (p, base, side) in enumerate(S["fighters"]):
            if f is None:
                place(p, base)
                p.pose("idle")
                continue
            lunge = math.sin(t * 6 + i) * 0.35
            p.root.location = base + Vector((0, -side * lunge, 0))
            p.pose("fight", 0.5 + 0.5 * abs(math.sin(t * 6 + i)))
            if f > 0.6 and i < 2:                    # the leaders fall last
                p.root.rotation_euler = (math.radians(-70) * ease((f - 0.6) / 0.3), 0, side * math.pi / 2)
        orb = S["balram_orb"]
        if f is not None and f > 0.55:
            q = ease((f - 0.55) / 0.45)
            orb.location = SHORE_O + Vector((20 - 26 * q, -6, 2 + 2 * q))
        else:
            orb.location = HIDE
    if st == "bhalka":
        a = sh.get("arrow", 0)
        A, B = S["arrow_path"]
        q = ease((a - 0.25) / 0.45)
        S["arrow"].location = A.lerp(B, q) if 0 < q < 1 else (B if q >= 1 else HIDE)
        d = B - A
        S["arrow"].rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        g = sh.get("glow", 0)
        S["glow_pillar"].location = HIDE
        for o, (ph, sy, sp) in S["mdust"]:
            if g <= 0.02:
                o.location = HIDE
                continue
            tt = (g * 1.5 + ph) % 1.0
            a = ph * 40 + t * 0.6
            r = 0.4 + 1.6 * sy * sy
            o.location = S["tree_at"] + Vector((0.4 + math.cos(a) * r, -1.0 + math.sin(a) * r, 0.3 + tt * 6 * g))
        S["nij_light"].energy = 1500 * g
        kb = S["krishna_b"]
        kb.root.scale = (max(0.02, 1 - g * 0.98),) * 3


def screen(sc, cam, co):
    v = world_to_camera_view(sc, cam, Vector(co))
    return [round(v.x, 4), round(1 - v.y, 4), round(v.z, 2)]


def main(argv):
    job = json.load(open(argv[1]))
    shard, of = 0, 1
    if "--shard" in argv:
        shard = int(argv[argv.index("--shard") + 1])
        of = int(argv[argv.index("--of") + 1])
    only = None
    if "--frames" in argv:
        only = {int(x) for x in argv[argv.index("--frames") + 1].split(",")}
    # EEVEE on software OpenGL can crash after many renders in one process, so
    # each run renders at most --max frames, skips frames already on disk and
    # writes the meta per frame; run it in a loop until it exits with 0.
    cap = int(argv[argv.index("--max") + 1]) if "--max" in argv else 10 ** 9
    out, fps = job["out"], job["fps"]
    os.makedirs(out, exist_ok=True)
    acts, tl, total = job["acts"], job["tl"], job["total"]
    n = int(total * fps)
    acts_only = set(argv[argv.index("--acts") + 1].split(",")) if "--acts" in argv else None
    todo = [f for f in range(n) if (f in only if only is not None else f % of == shard)
            and (acts_only is None or act_at(f / fps, acts, tl, total)[0] in acts_only)
            and not os.path.exists(os.path.join(out, f"meta_f{f:05d}.json"))]
    if not todo:
        return 0
    S = build(job.get("samples", 12), tuple(job["size"]))
    for f in todo[:cap]:
        t = f / fps
        act, p, li = act_at(t, acts, tl, total)
        sh = shot(act, p, t)
        apply(S, sh, t)
        bpy.context.view_layer.update()
        S["sc"].render.filepath = os.path.join(out, f"{f:05d}.png")
        bpy.ops.render.render(write_still=True)
        sc, cam = S["sc"], S["cam"]
        pins = {}
        if sh["set"] == "map":
            for name in sh.get("pins", []):
                pins[name] = screen(sc, cam, S["pins"][name][1])
        with open(os.path.join(out, f"meta_f{f:05d}.json"), "w") as fh:
            json.dump({str(f): dict(act=act, p=round(p, 4), line=li, pins=pins, set=sh["set"])}, fh)
        print(f"frame {f}/{n}", flush=True)
    return 3 if len(todo) > cap else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
