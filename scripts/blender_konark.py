"""Konark Sun Temple as a real 3D scene with Blender (bpy) and EEVEE.

Run with a Python that has the free `bpy` package:
    python scripts/blender_konark.py job.json [--shard I --of N]

job.json = {"acts": [...], "tl": [[start, end], ...], "fps": 30, "total": 38.0,
            "size": [w, h], "out": "frames_dir", "samples": 12}

Everything is built from code (procedural modelling, PBR stone, instanced
wheels/carvings/trees/diyas), lit by an animated sun with soft shadows, a
volumetric morning haze and emissive diyas. Writes out/00000.png ... and
out/meta_<shard>.json with screen positions the overlay uses for labels.
With --shard I --of N only every frame f where f % N == I is rendered, so
several machines can render one reel in parallel. Zero cost.
"""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

WHEEL_X = [-17.6 + i * 3.2 for i in range(12)]
WHEEL_R = 1.42
WHEEL_Z = 1.62
WHEEL_Y = -11.42                    # south face (facing -y)
HERO = 5                            # hero wheel index on the south face
HX = WHEEL_X[HERO]


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, k):
    return a + (b - a) * k


def lerpv(a, b, k):
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


def setattr_safe(obj, name, value):
    try:
        setattr(obj, name, value)
    except Exception:
        pass


# ── materials ─────────────────────────────────────────────────────────────

def _bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def stone(name, c1, c2, rough=0.86, bump=0.35, scale=0.9, grime=0.55):
    """Weathered sandstone/khondalite: two tones by noise, dark grime in
    Voronoi cracks, bump from fine noise. Object-space coords, so it does not
    stretch on long blocks."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = scale
    n1.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 3.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeMapRange")
    cr.inputs["From Min"].default_value = 0.0
    cr.inputs["From Max"].default_value = 0.12
    cr.inputs["To Min"].default_value = grime
    cr.inputs["To Max"].default_value = 1.0
    nt.links.new(vor.outputs["Distance"], cr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
    nt.links.new(cr.outputs["Result"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], b.inputs["Base Color"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 9.0
    n2.inputs["Detail"].default_value = 10
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.05
    nt.links.new(n2.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    return m


def flat(name, col, rough=0.6, emit=None, strength=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def sand():
    m = bpy.data.materials.new("sand")
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.08
    n.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.07, 0.12, 0.035, 1)   # lawn
    ramp.color_ramp.elements[1].color = (0.36, 0.29, 0.19, 1)    # bare sandy patches
    e = ramp.color_ramp.elements.new(0.5)
    e.color = (0.13, 0.17, 0.06, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 3.0
    n2.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.4
    nt.links.new(n2.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.95
    return m


# ── modelling helpers ─────────────────────────────────────────────────────

def _finish(o, name, m, bevel=0.0, seg=2, smooth=False):
    o.name = name
    if bevel:
        mod = o.modifiers.new("bev", "BEVEL")
        mod.width, mod.segments = bevel, seg
        mod.limit_method = "ANGLE"
    if smooth:
        bpy.ops.object.shade_smooth()
    if m:
        o.data.materials.append(m)
    return o


def box(name, loc, size, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, m, bevel)


def cyl(name, loc, r, depth, m, rot=(0, 0, 0), verts=24, r2=None, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=depth, vertices=verts, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(location=loc, radius1=r, radius2=r2, depth=depth, vertices=verts,
                                        rotation=rot)
    return _finish(bpy.context.object, name, m, bevel, smooth=True)


def sphere(name, loc, r, m, scale=(1, 1, 1), rot=(0, 0, 0), seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=seg, ring_count=seg // 2,
                                         rotation=rot)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, m, smooth=True)


def torus(name, loc, R, r, m, rot=(0, 0, 0), scale=(1, 1, 1), major=48, minor=12):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=R, minor_radius=r, rotation=rot,
                                     major_segments=major, minor_segments=minor)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    return _finish(o, name, m, smooth=True)


def join(objs, name):
    """Apply modifiers and join into one mesh object (used as an instance source)."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    return o


def instance(src, name, loc, rot=(0, 0, 0), scale=1.0):
    """Linked duplicate: shares the mesh, so 24 wheels cost one wheel of memory."""
    o = bpy.data.objects.new(name, src.data)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.scale = (scale, scale, scale)
    return o


def array(o, count, offset):
    mod = o.modifiers.new("arr", "ARRAY")
    mod.count = count
    mod.use_relative_offset = False
    mod.use_constant_offset = True
    mod.constant_offset_displace = offset
    return o


# ── the scene ─────────────────────────────────────────────────────────────

def build_wheel(M):
    """Konark wheel: 8 thick spokes, 8 thin ones, carved roundels, a beaded
    rim, the hub and the axle pin whose shadow tells the time. Built facing -y
    at the origin."""
    parts = []
    R = WHEEL_R
    parts.append(torus("rim", (0, 0, 0), R - 0.08, 0.13, M["wheel"], rot=(math.pi / 2, 0, 0),
                       scale=(1, 1, 1.9)))
    parts.append(torus("tyre", (0, 0, 0), R + 0.06, 0.07, M["wheel"], rot=(math.pi / 2, 0, 0)))
    parts.append(cyl("hub", (0, -0.05, 0), 0.34, 0.55, M["wheel"], rot=(math.pi / 2, 0, 0), bevel=0.05))
    parts.append(torus("hubring", (0, -0.33, 0), 0.30, 0.04, M["wheel"], rot=(math.pi / 2, 0, 0)))
    parts.append(cyl("axle", (0, -0.72, 0), 0.09, 0.95, M["wheel"], rot=(math.pi / 2, 0, 0)))
    parts.append(sphere("axlecap", (0, -1.2, 0), 0.12, M["wheel"]))
    for k in range(8):
        a = k * math.pi / 4
        mid = (math.sin(a) * (R / 2 + 0.12), 0, math.cos(a) * (R / 2 + 0.12))
        parts.append(box(f"spoke{k}", mid, (0.17, 0.24, R - 0.42), M["wheel"], bevel=0.03,
                         rot=(0, a, 0)))
        rc = (math.sin(a) * 0.86, -0.13, math.cos(a) * 0.86)
        parts.append(cyl(f"roundel{k}", rc, 0.17, 0.08, M["wheel"], rot=(math.pi / 2, 0, 0), bevel=0.02))
        parts.append(torus(f"roundring{k}", (rc[0], -0.18, rc[2]), 0.15, 0.025, M["wheel"],
                           rot=(math.pi / 2, 0, 0), major=20, minor=6))
        b = a + math.pi / 8
        mid2 = (math.sin(b) * (R / 2 + 0.12), 0.02, math.cos(b) * (R / 2 + 0.12))
        parts.append(box(f"thin{k}", mid2, (0.075, 0.14, R - 0.42), M["wheel"], bevel=0.015,
                         rot=(0, b, 0)))
    # beads on the rim face (instanced inside the wheel mesh)
    for k in range(60):
        a = k * 2 * math.pi / 60
        parts.append(sphere(f"bead{k}", (math.sin(a) * (R - 0.08), -0.25, math.cos(a) * (R - 0.08)),
                            0.035, M["wheel"], seg=8))
    w = join(parts, "wheel_src")
    return w


def build_horse(M):
    p = []
    st = M["horse"]
    p.append(sphere("body", (0, 0, 1.75), 1, st, scale=(1.25, 0.46, 0.55)))
    p.append(sphere("chest", (-0.95, 0, 1.95), 1, st, scale=(0.55, 0.44, 0.62)))
    p.append(sphere("rump", (0.85, 0, 1.85), 1, st, scale=(0.55, 0.47, 0.55)))
    neck = cyl("neck", (-1.35, 0, 2.55), 0.27, 1.25, st, rot=(0, math.radians(-38), 0), r2=0.2)
    p.append(neck)
    p.append(box("head", (-1.95, 0, 3.05), (0.85, 0.3, 0.34), st, bevel=0.1, rot=(0, math.radians(32), 0)))
    p.append(box("mane", (-1.4, 0, 2.75), (0.9, 0.1, 0.22), st, bevel=0.04, rot=(0, math.radians(-40), 0)))
    for s in (-1, 1):
        p.append(cyl(f"ear{s}", (-1.72, 0.11 * s, 3.33), 0.06, 0.22, st, r2=0.0, verts=8))
        p.append(cyl(f"hind{s}", (0.95, 0.24 * s, 0.68), 0.13, 1.35, st, r2=0.08))
        p.append(cyl(f"fore{s}", (-1.35 - 0.12 * (s + 1), 0.22 * s, 1.35), 0.12, 1.15, st,
                     rot=(0, math.radians(55 + 15 * s), 0), r2=0.08))
    p.append(cyl("tail", (1.55, 0, 1.6), 0.13, 0.9, st, rot=(0, math.radians(-25), 0), r2=0.04))
    p.append(torus("harness", (-0.55, 0, 1.85), 0.58, 0.05, M["dark"], rot=(0, math.pi / 2, 0),
                   scale=(1, 0.85, 1)))
    p.append(box("plinth", (0, 0, 0.18), (3.2, 1.2, 0.36), M["plat"], bevel=0.05))
    return join(p, "horse_src")


def build_palm(M):
    p = [cyl("trunk", (0.6, 0, 6), 0.22, 12, M["trunk"], rot=(0, math.radians(6), 0), r2=0.16, verts=10)]
    for k in range(9):
        a = k * 2 * math.pi / 9
        leaf = cyl(f"leaf{k}", (1.25 + math.cos(a) * 1.6, math.sin(a) * 1.6, 11.6), 0.5, 3.6, M["leaf"],
                   r2=0.02, verts=6, rot=(0, math.radians(68), a))
        leaf.scale = (1, 0.28, 1)
        p.append(leaf)
    return join(p, "palm_src")


def build_scene(M):
    S = {}
    # ground
    bpy.ops.mesh.primitive_plane_add(size=700, location=(0, 0, 0))
    _finish(bpy.context.object, "ground", M["sand"])

    # chariot platform with moldings
    box("plinth", (0, 0, 0.3), (41.6, 23.6, 0.6), M["plat"], bevel=0.08)
    box("platform", (0, 0, 2.8), (40.0, 22.0, 4.6), M["plat"], bevel=0.12)
    box("band1", (0, 0, 3.55), (40.5, 22.5, 0.32), M["plat"], bevel=0.08)
    box("cornice", (0, 0, 5.15), (41.2, 23.2, 0.5), M["plat"], bevel=0.15)
    # carved frieze panels, arrayed along both long faces and the ends (instancing)
    for y, sgn in ((-11.06, -1), (11.06, 1)):
        pnl = box(f"frieze{sgn}", (-19.6, y, 4.35), (0.5, 0.18, 0.9), M["carve"], bevel=0.06)
        array(pnl, 60, (0.665, 0, 0))
        pil = box(f"pilaster{sgn}", (WHEEL_X[0] - 1.6, y, 1.9), (0.42, 0.2, 2.6), M["carve"], bevel=0.05)
        array(pil, 13, (3.2, 0, 0))
    for x in (-20.06, 20.06):
        pnl = box(f"friezeE{x}", (x, -10.6, 4.35), (0.18, 0.5, 0.9), M["carve"], bevel=0.06)
        array(pnl, 32, (0, 0.665, 0))

    # 24 wheels, 12 a side (linked duplicates of one wheel)
    wheel = build_wheel(M)
    wheel.location = (HX, WHEEL_Y, WHEEL_Z)
    S["hero_wheel"] = wheel
    for i, x in enumerate(WHEEL_X):
        if i != HERO:
            instance(wheel, f"wheelS{i}", (x, WHEEL_Y, WHEEL_Z))
        instance(wheel, f"wheelN{i}", (x, -WHEEL_Y, WHEEL_Z), rot=(0, 0, math.pi))

    # jagamohana (the porch hall that still stands) with its stepped roof
    cx = 4.0
    box("hall", (cx, 0, 10.2), (21.0, 21.0, 10.0), M["plat"], bevel=0.15)
    box("ratha_x", (cx, 0, 10.2), (8.0, 22.4, 10.0), M["plat"], bevel=0.12)
    box("ratha_y", (cx, 0, 10.2), (22.4, 8.0, 10.0), M["plat"], bevel=0.12)
    box("hall_band", (cx, 0, 7.0), (22.8, 22.8, 0.35), M["plat"], bevel=0.08)
    box("door", (cx - 11.1, 0, 8.6), (0.6, 3.6, 6.4), M["dark"], bevel=0.05)
    box("door_frame", (cx - 11.3, 0, 8.8), (0.4, 5.0, 7.4), M["carve"], bevel=0.1)
    z = 15.2
    for i in range(12):
        s = 22.6 - i * 1.25
        box(f"pida{i}", (cx, 0, z + 0.5), (s, s, 1.0), M["roof"], bevel=0.28)
        box(f"pidaband{i}", (cx, 0, z + 1.2), (s - 1.4, s - 1.4, 0.5), M["carve"], bevel=0.05)
        if i in (3, 7):         # sculpture terraces between the three tiers
            for sgn in (-1, 1):
                fig = box(f"fig{i}{sgn}", (cx - s / 2 + 1, sgn * (s / 2 - 0.9), z + 1.9),
                          (0.6, 0.6, 1.4), M["carve"], bevel=0.12)
                array(fig, int(s // 1.6), (1.55, 0, 0))
            z += 1.2
        z += 1.5
    S["roof_top"] = (cx, 0, z)
    cyl("neck", (cx, 0, z + 0.6), 3.0, 1.2, M["roof"])
    cyl("amalaka", (cx, 0, z + 1.9), 4.4, 1.6, M["roof"], bevel=0.5, verts=40)
    for k in range(28):
        a = k * 2 * math.pi / 28
        sphere(f"rib{k}", (cx + math.cos(a) * 4.3, math.sin(a) * 4.3, z + 1.9), 0.42, M["roof"],
               scale=(1, 1, 1.6), seg=10)
    sphere("kalasha", (cx, 0, z + 3.4), 1.1, M["gold"], scale=(1, 1, 1.15))
    cyl("finial", (cx, 0, z + 4.8), 0.3, 1.8, M["gold"], r2=0.02)
    S["top"] = (cx, 0, z + 5.6)
    # ruins of the main tower behind, as a low broken mass
    box("deul_base", (17.2, 0, 8.2), (6.0, 14.0, 5.6), M["plat"], bevel=0.3)
    for k in range(9):
        box(f"rubble{k}", (15 + (k % 3) * 2.1, -4 + (k // 3) * 3.6, 11.4 + (k % 2) * 0.6),
            (1.8, 2.6, 1.0 + (k % 3) * 0.5), M["plat"], bevel=0.25)

    # front steps
    for k in range(9):
        box(f"step{k}", (-20.4 - k * 0.55, 0, 5.0 - k * 0.56 - 0.28), (0.6, 7.0, 0.56), M["plat"], bevel=0.04)
    for sgn in (-1, 1):
        box(f"balustrade{sgn}", (-22.6, sgn * 3.8, 2.6), (5.2, 0.6, 5.2), M["carve"], bevel=0.08,
            rot=(0, math.radians(-44), 0))

    # 7 horses pulling the chariot (instanced)
    horse = build_horse(M)
    ys = [-10.5, -7.0, -3.5, 0.0, 3.5, 7.0, 10.5]
    for i, y in enumerate(ys):
        h = horse if i == 0 else instance(horse, f"horse{i}", (0, 0, 0))
        h.location = (-29.0 + abs(y) * 0.12, y, 0)
        h.rotation_euler = (0, 0, math.radians(random.Random(i).uniform(-4, 4)))
    S["horses"] = (-30.5, 0, 3.6)

    # palms, bushes and rocks around (instanced)
    palm = build_palm(M)
    rnd = random.Random(3)
    palm.location = (-48, -40, 0)
    for k in range(22):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(48, 95)
        x, y = math.cos(a) * r, math.sin(a) * r
        if x < -30 and abs(y) < 30:           # keep the sunrise view open
            continue
        instance(palm, f"palm{k}", (x, y, 0), rot=(0, 0, rnd.uniform(0, 6.28)), scale=rnd.uniform(0.8, 1.25))
    bush = sphere("bush_src", (40, 60, 0.6), 1.0, M["leaf"], scale=(1.4, 1.2, 0.8), seg=12)
    for k in range(70):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(30, 90)
        instance(bush, f"bush{k}", (math.cos(a) * r, math.sin(a) * r, 0.3), scale=rnd.uniform(0.5, 1.6))
    rock = sphere("rock_src", (0, -14, 0.1), 0.3, M["carve"], scale=(1.3, 1, 0.6), seg=8)
    for k in range(40):
        instance(rock, f"rock{k}", (rnd.uniform(-24, 24), rnd.choice((-1, 1)) * rnd.uniform(12.8, 16), 0.05),
                 rot=(0, 0, rnd.uniform(0, 6.28)), scale=rnd.uniform(0.4, 1.4))

    # diyas: clay lamps with emissive flames and a few real lights
    bowl = cyl("diya_src", (0, 0, 0), 0.06, 0.07, M["clay"], r2=0.13, verts=14)
    bowl.location = (WHEEL_X[0], -12.9, 0.04)
    flame = sphere("flame_src", (0, 0, 0), 1, M["flame"], scale=(0.035, 0.035, 0.085), seg=10)
    flame.location = (WHEEL_X[0], -12.9, 0.16)
    flame.visible_shadow = False
    diyas = [(x + dx, -12.9, 0.04) for x in WHEEL_X for dx in (-0.8, 0.0, 0.8)]
    diyas += [(-24.8 - k * 0.0, y, 0.04) for k in range(1) for y in (-3.0, -2.0, -1.0, 1.0, 2.0, 3.0)]
    for i, d in enumerate(diyas):
        if i:
            instance(bowl, f"diya{i}", d)
            fl = instance(flame, f"flame{i}", (d[0], d[1], d[2] + 0.12))
            fl.visible_shadow = False
    for i, d in enumerate(diyas[::3][:12] + [diyas[-3]]):
        L = bpy.data.lights.new(f"diyaL{i}", "POINT")
        L.energy = 18
        L.color = (1.0, 0.55, 0.2)
        L.shadow_soft_size = 0.05
        setattr_safe(L, "use_shadow", False)
        o = bpy.data.objects.new(f"diyaL{i}", L)
        bpy.context.collection.objects.link(o)
        o.location = (d[0], d[1], d[2] + 0.3)
    return S


def build(samples, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    e = sc.eevee
    setattr_safe(e, "taa_render_samples", samples)
    setattr_safe(e, "use_shadows", True)
    setattr_safe(e, "shadow_ray_count", 1)
    setattr_safe(e, "shadow_step_count", 4)
    setattr_safe(e, "shadow_resolution_scale", 1.0)
    setattr_safe(e, "use_volumetric_shadows", False)
    setattr_safe(e, "volumetric_tile_size", "16")
    setattr_safe(e, "volumetric_samples", 32)
    setattr_safe(e, "volumetric_start", 0.5)
    setattr_safe(e, "volumetric_end", 260.0)
    setattr_safe(e, "use_raytracing", False)
    setattr_safe(e, "use_gtao", True)
    setattr_safe(e, "fast_gi_distance", 6.0)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "AgX - Punchy", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            pass

    M = {
        "plat": stone("plat", (0.31, 0.26, 0.21), (0.16, 0.14, 0.12)),
        "carve": stone("carve", (0.28, 0.23, 0.19), (0.13, 0.11, 0.10), bump=0.7, scale=1.6, grime=0.35),
        "roof": stone("roof", (0.24, 0.22, 0.20), (0.11, 0.10, 0.09), scale=0.5),
        "wheel": stone("wheel", (0.36, 0.30, 0.24), (0.18, 0.15, 0.12), bump=0.6, scale=2.2, grime=0.4),
        "horse": stone("horse", (0.33, 0.28, 0.22), (0.17, 0.14, 0.12), bump=0.5, scale=1.4),
        "sand": sand(),
        "dark": flat("dark", (0.02, 0.018, 0.015), 0.9),
        "gold": flat("gold", (0.85, 0.6, 0.25), 0.3, metal=1.0),
        "trunk": flat("trunk", (0.18, 0.12, 0.07), 0.9),
        "leaf": flat("leaf", (0.06, 0.13, 0.04), 0.7),
        "clay": flat("clay", (0.35, 0.14, 0.06), 0.8),
        "flame": flat("flame", (1, 0.6, 0.2), 0.5, emit=(1.0, 0.42, 0.08), strength=22.0),
        "dust": flat("dust", (1, 0.9, 0.7), 0.5, emit=(1.0, 0.82, 0.55), strength=10.0),
        "sun": flat("sun", (1, 0.8, 0.5), 0.5, emit=(1.0, 0.78, 0.45), strength=40.0),
    }
    S = build_scene(M)
    S["sc"], S["M"] = sc, M

    # sky: gradient by view height, colours set per frame
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].position = 0.45
    mid = ramp.color_ramp.elements.new(0.06)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    # morning haze: a big fog volume (a world volume would block the sun and
    # sky entirely in EEVEE, so the fog lives in a cube around the scene)
    fm = bpy.data.materials.new("fog")
    fm.use_nodes = True
    fnt = fm.node_tree
    fnt.nodes.remove(fnt.nodes["Principled BSDF"])
    vol = fnt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Anisotropy"].default_value = 0.6
    fnt.links.new(vol.outputs["Volume"], fnt.nodes["Material Output"].inputs["Volume"])
    fogbox = box("fogbox", (0, 0, 35), (420, 420, 70), fm)
    fogbox.visible_shadow = False
    S["sky"], S["fog"], S["bg"] = ramp, vol, bg

    sun = bpy.data.lights.new("sun", "SUN")
    sun.angle = math.radians(1.0)
    S["sun"] = bpy.data.objects.new("sun", sun)
    sc.collection.objects.link(S["sun"])
    S["sundisc"] = sphere("sundisc", (0, 0, -100), 14, M["sun"], seg=24)
    S["sundisc"].visible_shadow = False

    cam = bpy.data.cameras.new("cam")
    cam.clip_end = 900
    S["cam"] = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(S["cam"])
    sc.camera = S["cam"]

    # dust motes: one tiny mesh instanced, placed in front of the camera each frame
    dust = sphere("dust_src", (0, 0, -50), 0.018, M["dust"], seg=6)
    dust.visible_shadow = False
    rnd = random.Random(11)
    S["dust"] = [(instance(dust, f"dust{k}", (0, 0, -50)) if k else dust,
                  (rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(1.5, 9), rnd.uniform(0, 6.28)))
                 for k in range(140)]
    for o, _ in S["dust"]:
        o.visible_shadow = False
    return S


# ── shots and timing ──────────────────────────────────────────────────────

def orbit(a_deg, r, h, c=(0, 0, 0)):
    a = math.radians(a_deg)
    return (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, h)


WC = (HX, WHEEL_Y, WHEEL_Z)


def shot(act, p):
    """Camera (loc, target, lens), sun (azimuth, elevation in degrees),
    fog density and a warmth 0..1 for one act at progress p (0..1)."""
    k = ease(p)
    if act == "hook":          # rise over the temple at sunrise, in fog
        loc = lerpv((-66, -34, 2.5), (-60, -31, 19), k)
        return dict(loc=loc, tgt=lerpv((2, 0, 9), (2, 0, 13), k), lens=28,
                    sun=(186, lerp(2.5, 6.5, p)), fog=0.0045, warm=1.0)
    if act == "temple":        # orbit along the south side: chariot, wheels
        return dict(loc=orbit(lerp(-58, -104, k), 64, lerp(16, 11, k)), tgt=(0, 0, 9), lens=30,
                    sun=(196, lerp(7, 11, p)), fog=0.0025, warm=0.85)
    if act == "temple2":       # swing to the front: the 7 horses
        return dict(loc=orbit(lerp(-142, -170, k), 26, lerp(5.5, 3.6, k), c=(-20, 0, 0)),
                    tgt=lerpv((-28, 0, 3.2), (-26, 0, 4.5), k), lens=26,
                    sun=(196, lerp(11, 13, p)), fog=0.002, warm=0.8)
    if act == "wheel":         # dolly into one carved wheel
        return dict(loc=lerpv((HX - 9, -25, 5.5), (HX - 1.2, -16.8, 2.0), k),
                    tgt=lerpv((HX, WHEEL_Y, 2.6), WC, k), lens=lerp(30, 34, k),
                    sun=(215, 24), fog=0.0012, warm=0.55)
    if act == "spokes":        # square on to the wheel
        return dict(loc=lerpv((HX - 0.5, -17.6, 1.75), (HX, -18.0, WHEEL_Z), k), tgt=WC, lens=34,
                    sun=(230, 34), fog=0.0008, warm=0.45, amb=0.45)
    if act == "sundial":       # time-lapse: the axle's shadow sweeps the wheel
        return dict(loc=(HX + 0.9, -17.6, 2.05), tgt=(HX + 0.1, WHEEL_Y, WHEEL_Z), lens=34,
                    sun=(lerp(212, 328, p), 14 + 20 * math.sin(math.pi * p)), fog=0.0008, amb=0.18,
                    warm=0.5 - 0.3 * math.sin(math.pi * p))
    if act == "close":         # golden hour, pull back to the full temple
        return dict(loc=lerpv((HX - 2.5, -17.5, 2.4), (-44, -74, 16), k),
                    tgt=lerpv(WC, (2, 0, 19), k), lens=lerp(34, 28, k),
                    sun=(288, lerp(12, 8, p)), fog=0.0015, warm=0.9)
    # cta: slow orbit at dusk with the diyas glowing
    return dict(loc=orbit(lerp(-120, -132, k), 80, 12), tgt=(2, 0, 18), lens=28,
                sun=(296, lerp(7, 4.5, p)), fog=0.0018, warm=1.0)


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


def clock_of(az):
    """Sun azimuth (degrees, 180 = east, 270 = south) to a rough local time."""
    h = 6 + (az - 180) / 180 * 12
    hh, mm = int(h), int((h % 1) * 60)
    ap = "AM" if hh < 12 else "PM"
    return f"{(hh - 1) % 12 + 1}:{mm:02d} {ap}"


def apply(S, sh, t):
    cam = S["cam"]
    loc = Vector(sh["loc"]) + Vector((0.12 * math.sin(t * 0.5), 0, 0.08 * math.sin(t * 0.37)))
    cam.location = loc
    d = Vector(sh["tgt"]) - loc
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = sh["lens"]
    az, el = sh["sun"]
    v = sun_vec(az, el)
    S["sun"].rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    w = sh["warm"]
    col = lerpv((1.0, 0.93, 0.84), (1.0, 0.58, 0.30), w)
    S["sun"].data.color = col
    S["sun"].data.energy = lerp(4.5, 5.5, min(1, el / 30)) * (0.8 if el < 4 else 1.0) * (1.15 if "amb" in sh else 1.0)
    S["sundisc"].location = cam.location + v * 600
    S["sundisc"].scale = (1 + w,) * 3
    sky = S["sky"].color_ramp.elements
    horizon = lerpv((0.62, 0.70, 0.82), (1.0, 0.45, 0.18), w)
    zen = lerpv((0.06, 0.16, 0.45), (0.10, 0.12, 0.30), w)
    sky[0].color = (*lerpv(horizon, (0.25, 0.22, 0.2), 0.3), 1)
    sky[1].color = (*zen, 1)
    sky[2].color = (*horizon, 1)
    S["bg"].inputs["Strength"].default_value = sh.get("amb", lerp(0.75, 0.6, w))
    S["fog"].inputs["Density"].default_value = sh["fog"]
    S["fog"].inputs["Color"].default_value = (*lerpv((0.85, 0.88, 0.92), (1.0, 0.8, 0.62), w), 1)
    # dust drifts in the light, always in front of the camera
    m = cam.matrix_world
    tan = 36 / sh["lens"] / 2
    for o, (u, vv, dep, ph) in S["dust"]:
        z = ((dep + t * 0.15) % 7.5) + 1.5
        lx = u * z * tan * 0.56 + 0.15 * math.sin(t * 0.7 + ph)
        ly = ((vv + t * 0.03 + 1) % 2 - 1) * z * tan + 0.1 * math.cos(t * 0.5 + ph)
        o.location = m @ Vector((lx, ly, -z))
        s = 0.6 + 0.5 * math.sin(t * 2 + ph) ** 2
        o.scale = (s, s, s)


def screen(sc, cam, co):
    v = world_to_camera_view(sc, cam, Vector(co))
    return [round(v.x, 4), round(1 - v.y, 4), round(v.z, 2)]


def spoke_tips():
    return [(HX + math.sin(k * math.pi / 4) * (WHEEL_R - 0.15), WHEEL_Y - 0.25,
             WHEEL_Z + math.cos(k * math.pi / 4) * (WHEEL_R - 0.15)) for k in range(8)]


def axle_shadow(az, el):
    """Where the tip of the axle pin's shadow lands on the face of the spokes."""
    tip = Vector((HX, WHEEL_Y - 1.2, WHEEL_Z))
    v = sun_vec(az, el)
    lam = 0.95 / max(abs(v.y), 0.05)
    return tuple(tip - v * lam)


def main(argv):
    job = json.load(open(argv[1]))
    shard, of = 0, 1
    if "--shard" in argv:
        shard = int(argv[argv.index("--shard") + 1])
        of = int(argv[argv.index("--of") + 1])
    only = None
    if "--frames" in argv:           # quick stills: --frames 10,200,500
        only = {int(x) for x in argv[argv.index("--frames") + 1].split(",")}
    S = build(job.get("samples", 12), tuple(job["size"]))
    out, fps = job["out"], job["fps"]
    os.makedirs(out, exist_ok=True)
    acts, tl, total = job["acts"], job["tl"], job["total"]
    n = int(total * fps)
    meta = {}
    tips = spoke_tips()
    for f in range(n):
        if only is not None:
            if f not in only:
                continue
        elif f % of != shard:
            continue
        t = f / fps
        act, p, li = act_at(t, acts, tl, total)
        sh = shot(act, p)
        apply(S, sh, t)
        bpy.context.view_layer.update()
        S["sc"].render.filepath = os.path.join(out, f"{f:05d}.png")
        bpy.ops.render.render(write_still=True)
        sc, cam = S["sc"], S["cam"]
        meta[f] = dict(
            act=act, p=round(p, 4), line=li,
            wheel=screen(sc, cam, WC),
            tips=[screen(sc, cam, c) for c in tips],
            horses=screen(sc, cam, S["horses"]),
            temple_wheel=screen(sc, cam, (WHEEL_X[2], WHEEL_Y - 0.3, WHEEL_Z + WHEEL_R + 0.3)),
            top=screen(sc, cam, S["top"]),
            clock=clock_of(sh["sun"][0]) if act == "sundial" else None,
            shadow=screen(sc, cam, axle_shadow(*sh["sun"])) if act == "sundial" else None,
        )
        print(f"frame {f}/{n}", flush=True)
    with open(os.path.join(out, f"meta_{shard}.json"), "w") as fh:
        json.dump(meta, fh)


if __name__ == "__main__":
    main(sys.argv)
