"""Render the switches-and-bulbs puzzle as a real 3D scene with Blender (bpy).

Run with a Python that has the free `bpy` package:
    python scripts/blender_bulbs.py job.json

job.json = {"acts": [...], "tl": [[start, end], ...], "fps": 24, "total": 31.2,
            "size": [w, h], "out": "frames_dir", "samples": 8}

Writes out/0000.png ... and out/meta.json with, for every frame, where the
bulbs and the character's head land on screen, so text labels can be drawn
on top afterwards. One frame at a time is set from a state function (no
keyframes), the same way the 2D stages work. Everything is code, zero cost.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

BULBS_X = (1.5, 2.6, 3.7)
BULB_Y, BULB_Z = 0.7, 2.05
PANEL = (-0.04, -0.2, 1.35)        # switch panel on the corridor side of the divider wall
DOOR_Y = (0.9, 1.8)                # door gap near the back wall
STAND = (-0.62, -0.2)              # where the hero stands at the switches


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, k):
    return a + (b - a) * k


# ── scene building ────────────────────────────────────────────────────────

def mat(name, col, rough=0.6, emit=None, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 0.0
    return m


def wood():
    """Wooden planks: a brick texture with long thin bricks."""
    m = bpy.data.materials.new("wood")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (0.40, 0.23, 0.11, 1)
    br.inputs["Color2"].default_value = (0.30, 0.16, 0.07, 1)
    br.inputs["Mortar"].default_value = (0.12, 0.06, 0.03, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.008
    br.inputs["Brick Width"].default_value = 1.6
    br.inputs["Row Height"].default_value = 0.22
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    return m


def box(name, loc, size, m, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bev", "BEVEL")
        mod.width, mod.segments = bevel, 3
    o.data.materials.append(m)
    return o


def sphere(name, loc, r, m, parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=seg, ring_count=seg // 2)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def cyl(name, loc, r, depth, m, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=depth, vertices=20)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def build(samples, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.use_adaptive_sampling = True
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.025, 0.05, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    M = {
        "floor": wood(),
        "corr": mat("corr", (0.36, 0.30, 0.34)),
        "room": mat("room", (0.22, 0.30, 0.46)),
        "trim": mat("trim", (0.85, 0.84, 0.80), 0.4),
        "div": mat("div", (0.55, 0.55, 0.60)),
        "door": mat("door", (0.45, 0.24, 0.10), 0.5),
        "panel": mat("panel", (0.90, 0.90, 0.92), 0.3),
        "sw_off": mat("sw_off", (0.95, 0.95, 0.97), 0.3),
        "sw_on": mat("sw_on", (1.0, 0.75, 0.1), 0.3),
        "metal": mat("metal", (0.7, 0.7, 0.72), 0.25, metal=1.0),
        "wire": mat("wire", (0.05, 0.05, 0.06)),
        "skin": mat("skin", (0.86, 0.60, 0.42), 0.5),
        "shirt": mat("shirt", (0.10, 0.42, 0.95), 0.6),
        "pants": mat("pants", (0.08, 0.10, 0.22), 0.7),
        "hair": mat("hair", (0.04, 0.03, 0.03), 0.5),
        "shoe": mat("shoe", (0.9, 0.9, 0.92), 0.4),
        "eye": mat("eye", (0.01, 0.01, 0.01), 0.2),
        "plant": mat("plant", (0.08, 0.35, 0.12)),
        "pot": mat("pot", (0.55, 0.25, 0.12)),
        "frame": mat("frame", (0.25, 0.16, 0.08)),
        "art": mat("art", (0.20, 0.45, 0.65), emit=(0.2, 0.45, 0.65)),
        "lamp": mat("lamp", (1.0, 0.85, 0.6), emit=(1.0, 0.8, 0.5)),
    }
    M["lamp"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 6.0
    M["art"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.2

    # floors, back walls, divider wall with a door gap, skirting
    box("floor", (1.05, 0.4, -0.05), (7.5, 3.6, 0.1), M["floor"])
    box("wall_c", (-1.4, 2.2, 1.6), (2.8, 0.12, 3.2), M["corr"])
    box("wall_r", (2.5, 2.2, 1.6), (4.6, 0.12, 3.2), M["room"])
    box("skirt_c", (-1.4, 2.12, 0.08), (2.8, 0.05, 0.16), M["trim"])
    box("skirt_r", (2.5, 2.12, 0.08), (4.6, 0.05, 0.16), M["trim"])
    for i, x in enumerate((0.6, 1.4, 2.2, 3.0, 3.8, 4.6)):      # wallpaper stripes
        box(f"stripe{i}", (x, 2.13, 1.7), (0.18, 0.02, 2.9), mat(f"st{i}", (0.26, 0.35, 0.52)))
    box("div_front", (0.15, 0.0, 1.6), (0.3, 1.8, 3.2), M["div"])
    box("div_back", (0.15, 2.0, 1.6), (0.3, 0.4, 3.2), M["div"])
    box("div_top", (0.15, 1.35, 2.85), (0.3, 0.9, 0.7), M["div"])
    door_pivot = empty("door_pivot", (0.0, DOOR_Y[0], 0))     # hinge at the gap's front side
    d = box("door", (0.0, DOOR_Y[0] + 0.45, 1.15), (0.06, 0.9, 2.3), M["door"], bevel=0.01)
    d.parent = door_pivot
    d.location = (0.0, 0.45, 1.15)
    sphere("knob", (0, 0, 0), 0.04, M["metal"], parent=d).location = (-0.05, 0.35, -0.05)

    # switch panel with three toggles
    box("panel", PANEL, (0.04, 0.42, 0.62), M["panel"], bevel=0.02)
    toggles = []
    for i in range(3):
        z = PANEL[2] + 0.18 - i * 0.18
        piv = empty(f"tog{i}", (PANEL[0] - 0.04, PANEL[1], z))
        t = box(f"toggle{i}", (0, 0, 0), (0.05, 0.12, 0.08), M["sw_off"], bevel=0.01)
        t.parent = piv
        t.location = (-0.02, 0, 0)
        toggles.append((piv, t))

    # corridor props: lamp, picture, plant
    box("sconce", (-0.9, 2.1, 2.4), (0.3, 0.1, 0.25), M["lamp"], bevel=0.03)
    box("frame", (-1.95, 2.13, 1.65), (0.8, 0.04, 0.6), M["frame"])
    box("art", (-1.95, 2.1, 1.65), (0.68, 0.02, 0.48), M["art"])
    cyl("pot", (-2.35, 1.6, 0.25), 0.22, 0.5, M["pot"])
    for i, (dx, dy) in enumerate(((0, 0), (0.12, 0.05), (-0.1, 0.06), (0.04, -0.1))):
        sphere(f"leaf{i}", (-2.35 + dx, 1.6 + dy, 0.75 + i * 0.12), 0.22, M["plant"], seg=12)
    bpy.ops.object.light_add(type="POINT", location=(-0.9, 1.7, 2.3))
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = 70, (1.0, 0.78, 0.55), 0.3

    # three hanging bulbs, each with its own light
    beam = box("beam", (2.4, BULB_Y, 3.25), (3.4, 0.15, 0.12), M["div"])
    bulbs = []
    for i, x in enumerate(BULBS_X):
        cyl(f"cord{i}", (x, BULB_Y, (BULB_Z + 3.2) / 2 + 0.1), 0.012, 3.2 - BULB_Z - 0.1, M["wire"])
        cyl(f"cap{i}", (x, BULB_Y, BULB_Z + 0.2), 0.07, 0.14, M["metal"])
        gm = mat(f"glass{i}", (0.6, 0.6, 0.6), 0.15, emit=(1.0, 0.8, 0.45))
        g = sphere(f"bulb{i}", (x, BULB_Y, BULB_Z), 0.17, gm)
        bpy.ops.object.light_add(type="POINT", location=(x, BULB_Y, BULB_Z - 0.05))
        L = bpy.context.object
        L.data.color, L.data.shadow_soft_size, L.data.energy = (1.0, 0.82, 0.55), 0.15, 0
        bulbs.append((g, gm, L))

    # soft fill from the front so nothing is pitch black
    bpy.ops.object.light_add(type="AREA", location=(0.5, -6, 5))
    fill = bpy.context.object
    fill.data.energy, fill.data.size, fill.data.color = 260, 6, (0.55, 0.65, 1.0)
    fill.rotation_euler = (math.radians(50), 0, 0)

    hero = build_hero(M)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.lens = 27
    sc.camera = cam
    target = empty("cam_target", (0.4, 0.5, 1.2))
    con = cam.constraints.new("TRACK_TO")
    con.target, con.track_axis, con.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"
    return dict(sc=sc, cam=cam, target=target, toggles=toggles, bulbs=bulbs, door=door_pivot,
                hero=hero, M=M, room_fill=fill)


def build_hero(M):
    root = empty("hero", (0, 0, 0))
    hips = empty("hips", (0, 0, 0.92), parent=root)
    torso = box("torso", (0, 0, 0), (0.30, 0.46, 0.62), M["shirt"], bevel=0.12)
    torso.parent = hips
    torso.location = (0, 0, 0.36)
    head_p = empty("head_p", (0, 0, 0.84), parent=hips)
    sphere("head", (0, 0, 0), 0.24, M["skin"], parent=head_p).location = (0, 0, 0.2)
    hair = sphere("hair", (0, 0, 0), 0.25, M["hair"], parent=head_p)
    hair.location, hair.scale = (-0.04, 0, 0.29), (1, 1, 0.75)
    for s in (-1, 1):
        e = sphere(f"eye{s}", (0, 0, 0), 0.035, M["eye"], parent=head_p, seg=12)
        e.location = (0.21, s * 0.09, 0.24)
        sphere(f"ear{s}", (0, 0, 0), 0.06, M["skin"], parent=head_p, seg=12).location = (0, s * 0.24, 0.2)
    limbs = {}
    for s, name in ((-1, "r"), (1, "l")):
        leg = empty(f"leg_{name}", (0, s * 0.12, 0.02), parent=hips)
        cyl(f"thigh_{name}", (0, 0, 0), 0.085, 0.9, M["pants"], parent=leg).location = (0, 0, -0.45)
        shoe = box(f"shoe_{name}", (0, 0, 0), (0.28, 0.13, 0.1), M["shoe"], bevel=0.04)
        shoe.parent, shoe.location = leg, (0.06, 0, -0.9)
        arm = empty(f"arm_{name}", (0, s * 0.29, 0.6), parent=hips)
        cyl(f"sleeve_{name}", (0, 0, 0), 0.07, 0.3, M["shirt"], parent=arm).location = (0, 0, -0.15)
        cyl(f"fore_{name}", (0, 0, 0), 0.055, 0.32, M["skin"], parent=arm).location = (0, 0, -0.45)
        sphere(f"hand_{name}", (0, 0, 0), 0.07, M["skin"], parent=arm, seg=12).location = (0, 0, -0.63)
        limbs[name] = (leg, arm)
    return dict(root=root, hips=hips, head=head_p, limbs=limbs)


# ── per-frame state ───────────────────────────────────────────────────────

def state(t, acts, tl):
    n = len(acts)
    cur = max((i for i in range(n) if tl[i][0] <= t), default=0)
    p = (t - tl[cur][0]) / max(0.5, tl[cur][1] - tl[cur][0])
    seen, act = acts[:cur], acts[cur]
    s = dict(act=act, p=p, light=[0.0] * 3, heat=[0.0] * 3, cold=[0.0] * 3, sw=[0, 0, 0],
             pos=(-2.2, 0.85), yaw=0.0, walk=0.0, reach=0.0, wave=0.0, scratch=0.0, door=0.0,
             cam="wide", tags={}, entries=1, think=None, confetti=None, clock=None, bub=None, jump=0.0)
    if "s1_on" in seen:
        s.update(sw=[1, 0, 0], light=[1, 0, 0], heat=[1, 0, 0])
    if "s1off_s2on" in seen:
        s.update(sw=[0, 1, 0], light=[0, 1, 0], heat=[0.85, 1, 0])
    if "enter_lit" in seen:
        s.update(pos=(BULBS_X[1] - 0.55, BULB_Y - 0.25), door=1.0, entries=0)
        s["tags"][1] = 1
    if "touch_warm" in seen:
        s["tags"][0] = 1
    if "touch_cold" in seen:
        s["tags"][2] = 1
        s["cold"][2] = 1
    if any(a in seen for a in ("q_setup", "think")) or act in ("q_rule", "q_ask", "think", "s1_on", "s1off_s2on"):
        if "enter_lit" not in seen:
            s["pos"] = STAND
    if act == "q_setup":
        k = ease(p * 1.5)
        s.update(pos=(lerp(-2.2, STAND[0], k), STAND[1]), walk=p * 10 if k < 1 else 0)
    elif act == "q_rule":
        # points at the switches without pressing, so the answer stays hidden
        s.update(reach=ease(p * 4) * (1 if p < 0.8 else 0), reach_z=PANEL[2])
    elif act == "q_ask":
        s.update(yaw=-1.1 * ease(p * 3), scratch=ease(p * 3), cam="hero", bub=("Kaunsa kiska?", ease(p * 3 - 0.2)))
    elif act == "think":
        s.update(yaw=-1.1, scratch=1.0, cam="hero", think=p)
    elif act == "s1_on":
        s.update(reach=ease(p * 4) * (1 if p < 0.9 else 0), reach_z=PANEL[2] + 0.18)
        if p > 0.2:
            s["sw"][0] = 1
            s["light"][0] = ease((p - 0.2) * 6)
            s["heat"][0] = ease((p - 0.3) * 1.6)
            s["clock"] = ease((p - 0.25) * 1.4)
    elif act == "s1off_s2on":
        s.update(reach=ease(p * 4) * (1 if p < 0.92 else 0), reach_z=PANEL[2] + (0.18 if p < 0.5 else 0.0))
        if p > 0.25:
            s["sw"][0] = 0
            s["light"][0] = 1 - ease((p - 0.25) * 6)
            s["heat"][0] = 1 - 0.15 * ease((p - 0.25) * 2)
        if p > 0.55:
            s["sw"][1] = 1
            s["light"][1] = ease((p - 0.55) * 6)
            s["heat"][1] = ease((p - 0.6) * 2)
    elif act == "enter_lit":
        # walk to the door, through it, then under the lit bulb
        path = [STAND, (STAND[0], 1.35), (0.9, 1.35), (BULBS_X[1] - 0.55, BULB_Y - 0.25)]
        k = ease(p * 1.6) * (len(path) - 1)
        seg = min(int(k), len(path) - 2)
        f = k - seg
        a, b = path[seg], path[seg + 1]
        s["pos"] = (lerp(a[0], b[0], f), lerp(a[1], b[1], f))
        s["yaw"] = math.atan2(b[1] - a[1], b[0] - a[0])
        s["walk"] = p * 14 if k < len(path) - 1 else 0
        s["door"] = ease(p * 4)
        s["entries"] = 0 if p > 0.3 else 1
        s["cam"] = "room" if p > 0.45 else "wide"
        if k >= len(path) - 1:
            s.update(yaw=0.0, reach=ease((p - 0.65) * 4), reach_z=BULB_Z)
            s["tags"][1] = ease((p - 0.68) * 4)
    elif act == "touch_warm":
        k = ease(p * 2)
        s.update(pos=(lerp(BULBS_X[1] - 0.55, BULBS_X[0] - 0.55, k), BULB_Y - 0.25), cam="room",
                 yaw=math.pi if 0 < k < 1 else 0.0, walk=p * 10 if 0 < k < 1 else 0)
        if k >= 1:
            s.update(reach=ease((p - 0.5) * 5), reach_z=BULB_Z, bub=("Garam!", ease((p - 0.55) * 4)),
                     jump=0.12 * max(0.0, math.sin((p - 0.55) * 18)) * (p < 0.75))
            s["tags"][0] = ease((p - 0.6) * 4)
    elif act == "touch_cold":
        k = ease(p * 2)
        s.update(pos=(lerp(BULBS_X[0] - 0.55, BULBS_X[2] - 0.55, k), BULB_Y - 0.25), cam="room",
                 walk=p * 10 if 0 < k < 1 else 0)
        if k >= 1:
            s.update(reach=ease((p - 0.5) * 5), reach_z=BULB_Z, bub=("Thanda!", ease((p - 0.55) * 4)))
            s["cold"][2] = ease((p - 0.55) * 4)
            s["tags"][2] = ease((p - 0.6) * 4)
    elif act == "cta":
        s.update(pos=(BULBS_X[1] - 0.2, -0.3), yaw=-math.pi / 2, wave=ease(p * 3), cam="room",
                 jump=0.15 * abs(math.sin(p * 9)) * (p < 0.4), confetti=p, bub=("Sahi socha tha?", ease(p * 3)))
    return s


CAMS = {   # (camera location, look-at point)
    "wide": ((1.0, -6.6, 3.4), (1.0, 0.7, 1.25)),
    "hero": ((-0.9, -3.9, 2.1), (-0.5, 0.7, 1.35)),
    "room": ((3.0, -5.0, 2.8), (2.7, 0.6, 1.4)),
}


def apply(S, s, t, cam_state):
    for i, (piv, tog) in enumerate(S["toggles"]):
        on = s["sw"][i]
        piv.rotation_euler = (0, math.radians(-25 if on else 25), 0)
        tog.data.materials[0] = S["M"]["sw_on" if on else "sw_off"]
    for i, (g, gm, L) in enumerate(S["bulbs"]):
        light, heat, cold = s["light"][i], s["heat"][i], s["cold"][i]
        b = gm.node_tree.nodes["Principled BSDF"]
        warm = heat * (1 - light)
        b.inputs["Emission Color"].default_value = (1.0, lerp(0.82, 0.35, warm / (light + warm + 1e-6)),
                                                    lerp(0.5, 0.1, warm / (light + warm + 1e-6)), 1)
        b.inputs["Emission Strength"].default_value = 18 * light + 1.6 * warm
        b.inputs["Base Color"].default_value = (lerp(0.6, 0.55, cold), lerp(0.6, 0.8, cold), lerp(0.6, 1.0, cold), 1)
        L.data.energy = 140 * light + 4 * warm
        g.location.x = BULBS_X[i] + 0.02 * math.sin(t * 1.3 + i)
    S["door"].rotation_euler = (0, 0, math.radians(100 * s["door"]))
    # hero
    h = S["hero"]
    x, y = s["pos"]
    h["root"].location = (x, y, s["jump"])
    h["root"].rotation_euler = (0, 0, s["yaw"])
    ph = s["walk"] * math.pi
    bob = abs(math.sin(ph)) * 0.04 if s["walk"] else 0.01 * math.sin(t * 2.4)
    h["hips"].location = (0, 0, 0.92 + bob)
    for side, name in ((1, "l"), (-1, "r")):
        leg, arm = h["limbs"][name]
        swing = 0.5 * math.sin(ph + (0 if side > 0 else math.pi)) if s["walk"] else 0.0
        leg.rotation_euler = (0, swing, 0)
        ay = -swing * 0.8
        ax = side * 0.08
        if name == "r" and s["reach"] > 0:
            # raise the arm forward until the hand meets the target height
            target_z = s.get("reach_z", 1.4) - (0.92 + 0.6) - s["jump"]
            ang = math.acos(max(-1.0, min(1.0, -target_z / 0.66)))
            ay = -ang * s["reach"]
        if name == "r" and s["wave"] > 0:
            ax, ay = -2.6 * s["wave"], 0.3 * math.sin(t * 12) * s["wave"]
        if name == "l" and s["scratch"] > 0:
            ax, ay = 2.5 * s["scratch"], -0.4 * s["scratch"] + 0.15 * math.sin(t * 18) * s["scratch"]
        arm.rotation_euler = (ax, ay, 0)
    h["head"].rotation_euler = (0, 0.25 * s["scratch"], 0.0)
    # camera eases between shots
    want = CAMS[s["cam"]]
    k = 0.06
    if cam_state[0] is None:
        cam_state[0] = [list(want[0]), list(want[1])]
    for j in range(2):
        for a in range(3):
            cam_state[0][j][a] += (want[j][a] - cam_state[0][j][a]) * k
    loc, look = cam_state[0]
    drift = 0.15 * math.sin(t * 0.35)
    S["cam"].location = (loc[0] + drift, loc[1], loc[2])
    S["target"].location = look


def screen(sc, cam, co):
    v = world_to_camera_view(sc, cam, Vector(co))
    return [round(v.x, 4), round(1 - v.y, 4)]


def main(job_path):
    job = json.load(open(job_path))
    S = build(job.get("samples", 8), tuple(job["size"]))
    out, fps = job["out"], job["fps"]
    os.makedirs(out, exist_ok=True)
    acts, tl = job["acts"], job["tl"]
    n = int(job["total"] * fps)
    start = job.get("start", 0)
    step = job.get("step", 1)
    meta = {}
    cam_state = [None]
    for f in range(n):            # camera easing needs every frame, renders only ours
        t = f / fps
        s = state(t, acts, tl)
        apply(S, s, t, cam_state)
        if (f - start) % step or f < start:
            continue
        bpy.context.view_layer.update()
        S["sc"].render.filepath = os.path.join(out, f"{f:05d}.png")
        bpy.ops.render.render(write_still=True)
        hp = S["hero"]["head"].matrix_world.translation
        meta[f] = dict(
            bulbs=[screen(S["sc"], S["cam"], (BULBS_X[i], BULB_Y, BULB_Z)) for i in range(3)],
            head=screen(S["sc"], S["cam"], (hp.x, hp.y, hp.z + 0.62)),
            panel=screen(S["sc"], S["cam"], PANEL),
            s={k: s[k] for k in ("act", "p", "tags", "entries", "think", "confetti", "clock", "bub")},
        )
        print(f"frame {f}/{n}", flush=True)
    with open(os.path.join(out, f"meta_{start}.json"), "w") as fh:
        json.dump(meta, fh)


if __name__ == "__main__":
    main(sys.argv[-1])
