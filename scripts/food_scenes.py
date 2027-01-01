"""Realistic sets for the food delivery reel (Blender Cycles, CPU, zero cost).
usage: food_scenes.py MANIFEST SET OUT.png [W H SAMPLES]   SET = table | kitchen | ride
Missing assets fall back to plain materials, so the geometry can be checked offline."""
import json
import math
import os
import random
import sys
import tempfile

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import food_screen as fs  # noqa: E402

MAN = {"hdri": {}, "tex": {}, "model": {}}
TMP = tempfile.mkdtemp()
HD = {}            # handles the animation script needs (rigs, screens, steam, flames)
V = Vector


# ---------- node helpers ----------
def mat(name, col=(.8, .8, .8), rough=.5, metal=0.0, coat=0.0, trans=0.0, ior=1.45, emit=None, es=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    I = b.inputs
    I["Base Color"].default_value = (*col, 1)
    I["Roughness"].default_value = rough
    I["Metallic"].default_value = metal
    I["IOR"].default_value = ior
    I["Coat Weight"].default_value = coat
    I["Coat Roughness"].default_value = .04
    I["Transmission Weight"].default_value = trans
    if sss:
        I["Subsurface Weight"].default_value = sss
        I["Subsurface Radius"].default_value = (.01, .008, .006)
    if emit:
        I["Emission Color"].default_value = (*emit, 1)
        I["Emission Strength"].default_value = es
    return m


def N(m, kind, **kw):
    n = m.node_tree.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith("i_"):
            n.inputs[k[2:].replace("_", " ")].default_value = v
        else:
            setattr(n, k, v)
    return n


def L(m, a, b):
    m.node_tree.links.new(a, b)


def bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def wear(m, scale=30, lo=.2, hi=.5, bump=0.0, stretch=(1, 1, 1), detail=8):
    """Uneven roughness (smudges, wipes) and micro bump in object space."""
    tc = N(m, "ShaderNodeTexCoord")
    mp = N(m, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nz = N(m, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    mr = N(m, "ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = .3, .7
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = lo, hi
    L(m, tc.outputs["Object"], mp.inputs["Vector"])
    L(m, mp.outputs["Vector"], nz.inputs["Vector"])
    L(m, nz.outputs["Fac"], mr.inputs["Value"])
    L(m, mr.outputs["Result"], bsdf(m).inputs["Roughness"])
    if bump:
        bp = N(m, "ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = .001
        L(m, nz.outputs["Fac"], bp.inputs["Height"])
        L(m, bp.outputs["Normal"], bsdf(m).inputs["Normal"])
    return m


def pbr(name, role, size=1.0, tint=None, bump=1.0, fallback=(.4, .35, .3), rough_mul=1.0, rot=0.0, coat=0.0):
    """Scanned CC0 material, box mapped in object space; size = metres per tile."""
    m = mat(name, fallback, .6, coat=coat)
    t = MAN["tex"].get(role)
    if not t:
        return wear(m, 14, .35, .7, .3)
    tc, mp = N(m, "ShaderNodeTexCoord"), N(m, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    L(m, tc.outputs["Object"], mp.inputs["Vector"])

    def img(k, colour):
        if k not in t:
            return None
        n = N(m, "ShaderNodeTexImage", projection="BOX", projection_blend=.2)
        n.image = bpy.data.images.load(t[k], check_existing=True)
        if not colour:
            n.image.colorspace_settings.name = "Non-Color"
        L(m, mp.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Color"]
    c, r, no = img("diff", True), img("rough", False), img("nor", False)
    if c and tint:
        mx = N(m, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mx.inputs["Factor"].default_value = 1
        mx.inputs["B"].default_value = (*tint, 1)
        L(m, c, mx.inputs["A"])
        c = mx.outputs["Result"]
    if c:
        L(m, c, bsdf(m).inputs["Base Color"])
    if r:
        mu = N(m, "ShaderNodeMath", operation="MULTIPLY")
        mu.inputs[1].default_value = rough_mul
        L(m, r, mu.inputs[0])
        L(m, mu.outputs[0], bsdf(m).inputs["Roughness"])
    if no:
        nm = N(m, "ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = bump
        L(m, no, nm.inputs["Color"])
        L(m, nm.outputs["Normal"], bsdf(m).inputs["Normal"])
    return m


def picture(name, im, emit=0.0, rough=.5, coat=0.0):
    p = os.path.join(TMP, name + ".png")
    im.save(p)
    m = mat(name, (0, 0, 0), rough, coat=coat)
    n = N(m, "ShaderNodeTexImage")
    n.image = bpy.data.images.load(p)
    if emit:
        L(m, n.outputs["Color"], bsdf(m).inputs["Emission Color"])
        bsdf(m).inputs["Emission Strength"].default_value = emit
    else:
        L(m, n.outputs["Color"], bsdf(m).inputs["Base Color"])
    return m


# ---------- geometry helpers ----------
def obj(name, verts, faces, m=None, smooth=True, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uv:
        lay = me.uv_layers.new()
        for lp in me.loops:
            lay.data[lp.index].uv = uv[lp.vertex_index]
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if m:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    return o


def bevel(o, w, seg=4, angle=40):
    b = o.modifiers.new("bevel", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = w, seg, "ANGLE", math.radians(angle)
    o.modifiers.new("wn", "WEIGHTED_NORMAL")
    return o


def box(name, size, loc, m, bev=.002, rot=(0, 0, 0), seg=3):
    x, y, z = (s / 2 for s in size)
    v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = obj(name, v, f, m)
    o.location, o.rotation_euler = loc, rot
    return bevel(o, bev, seg) if bev else o


def lathe(name, prof, loc, m, seg=96, sub=0):
    v, f, n = [], [], len(prof)
    for i in range(seg):
        a = i / seg * math.tau
        v += [(r * math.cos(a), r * math.sin(a), z) for r, z in prof]
    for i in range(seg):
        for j in range(n - 1):
            a, b = i * n + j, ((i + 1) % seg) * n + j
            f.append((a, b, b + 1, a + 1))
    o = obj(name, v, f, m)
    o.location = loc
    w = o.modifiers.new("w", "WELD")
    w.merge_threshold = 1e-5
    if sub:
        s = o.modifiers.new("s", "SUBSURF")
        s.levels = s.render_levels = sub
    return o


def tube(name, pts, r, m, closed=False, res=10, radii=None):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", r, 6, res
    c.use_fill_caps = True
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(pts) - 1)
    for i, (bp, p) in enumerate(zip(s.bezier_points, pts)):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        if radii:
            bp.radius = radii[i]
    s.use_cyclic_u = closed
    o = bpy.data.objects.new(name, c)
    c.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o


def rrect(w, h, r, seg=10):
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def slab(name, w, h, t, r, m, bev=.001):
    """Rounded-rectangle slab in the XY plane, front face at +Z."""
    p = rrect(w, h, r)
    n = len(p)
    v = [(x, y, 0) for x, y in p] + [(x, y, -t) for x, y in p]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return bevel(obj(name, v, f, m), bev, 4)


def phone(im, glow=1.6):
    """Phone lying in the XY plane, screen up, origin at its centre. Returns the parent empty."""
    e = bpy.data.objects.new("phone", None)
    bpy.context.scene.collection.objects.link(e)
    W, H, T = .0735, .1535, .0082
    frame = wear(mat("frame", (.09, .095, .105), .3, 1.0), 180, .22, .42)
    body = slab("body", W, H, T, .0118, frame, .0019)
    glass = slab("glass", W - .0022, H - .0022, .0006, .0108, mat("bez", (.004, .004, .005), .06, coat=1), .0003)
    glass.location.z = .00025
    p = rrect(W - .0062, H - .0062, .009)
    ww, hh = W - .0062, H - .0062
    from PIL import ImageEnhance
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.45)).enhance(1.12)      # AgX softens a lit screen
    sm = picture("screen", im, glow, .09, .55)
    wear(sm, 55, .05, .2, 0, (1, .35, 1))
    HD["screen"] = next(n for n in sm.node_tree.nodes if n.type == "TEX_IMAGE")
    scr = obj("scr", [(x, y, 0) for x, y in p], [tuple(range(len(p)))], sm, False, [(x / ww + .5, y / hh + .5) for x, y in p])
    scr.location.z = .00032
    cam = lathe("punch", [(0, 0), (.0021, 0)], (0, H / 2 - .0088, .00042), mat("pc", (.003, .003, .006), .05, coat=1), 32)
    key = box("key", (.0012, .017, .003), (W / 2 + .0002, .028, -T / 2), frame, .0005)
    key2 = box("key2", (.0012, .03, .003), (W / 2 + .0002, -.004, -T / 2), frame, .0005)
    for o in (body, glass, scr, cam, key, key2):
        o.parent = e
    return e


def model(i, loc, rot=0.0, scale=1.0, target_h=None, tex_only=False):
    p = MAN["model"].get(i)
    if not p:
        return None
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        dst.objects = src.objects
    e = bpy.data.objects.new(i, None)
    bpy.context.scene.collection.objects.link(e)
    obs = [o for o in dst.objects if o and o.type in ({"MESH", "CURVE", "EMPTY", "ARMATURE"} if tex_only else {"MESH", "CURVE", "EMPTY"})]
    obs = [o for o in obs if "_LOD" not in o.name.upper() or o.name.upper().endswith("LOD0")]
    if tex_only:                # some files also carry rig handles, notes and test balls: keep only the scanned object
        def real(o):
            ms = [m for m in getattr(o.data, "materials", []) if m]
            return any("glass" in m.name.lower() or (m.node_tree and any(n.type == "TEX_IMAGE" and n.image for n in m.node_tree.nodes)) for m in ms)
        drop = [o for o in obs if o.type not in ("EMPTY", "ARMATURE") and not real(o)]
        print("model", i, "left out", [o.name for o in drop][:12], "kept", [o.name for o in obs if o not in drop][:12])
        for o in drop:             # stay in the scene (clock hands hang on them) but are never seen
            o.hide_render = True
            o["rig"] = 1
    for o in obs:
        bpy.context.scene.collection.objects.link(o)
        if o.parent is None or o.parent not in obs:
            o.parent = e
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ V(c) for o in obs if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    lo, hi = [V((f(q[k] for q in pts) for k in range(3))) if False else V([f(q[k] for q in pts) for k in range(3)]) for f in (min, max)]
    print("model", i, "size", tuple(round(x, 3) for x in hi - lo), len(obs))
    s = scale if not target_h else target_h / max(1e-4, (hi - lo).z)
    e.scale = (s, s, s)
    e.rotation_euler = (0, 0, rot)
    c = V(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) * s
    c.rotate(e.rotation_euler)
    e.location = V(loc) - c
    return e


# ---------- light, world, camera ----------
def world(role, strength=1.0, rot=0.0, fallback=(.3, .25, .2), sat=1.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    p = MAN["hdri"].get(role)
    if not p:
        bg.inputs["Color"].default_value = (*fallback, 1)
        return
    tc, mp, en = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexEnvironment"))
    en.image = bpy.data.images.load(p)
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = sat
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], en.inputs["Vector"])
    nt.links.new(en.outputs["Color"], hs.inputs["Color"])
    nt.links.new(hs.outputs["Color"], bg.inputs["Color"])


def area(loc, target, size, power, col=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new("area", "AREA")
    l.energy, l.color, l.size = power, col, size
    if size_y:
        l.shape, l.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new("area", l)
    o.location = loc
    o.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    o.visible_camera = False
    return o


def camera(loc, target, lens, focus, fstop, roll=0.0):
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width, c.sensor_fit = lens, 24, "HORIZONTAL"
    c.clip_start = .01
    c.dof.use_dof, c.dof.aperture_fstop, c.dof.aperture_blades = True, fstop, 0
    c.dof.focus_distance = (V(focus) - V(loc)).length
    o = bpy.data.objects.new("cam", c)
    o.location = loc
    q = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    o.rotation_euler = q
    if roll:
        o.rotation_euler.rotate_axis("Z", roll)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def steam(loc, w, h, dens=.35, seed=0.0):
    """Soft wisp on a camera-facing card (cheap, no volume)."""
    m = bpy.data.materials.new("steam")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, mix, tr, di = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission"))
    di.inputs["Color"].default_value = (.95, .93, .9, 1)
    di.inputs["Strength"].default_value = .55
    uv, mp, nz, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeValToRGB"))
    mp.inputs["Scale"].default_value = (2.2, .9, 1)
    mp.inputs["Location"].default_value = (seed, seed * .7, 0)
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value, nz.inputs["Distortion"].default_value = 1.7, 5, 1.6
    HD.setdefault("steam", []).append((mp.inputs["Location"], seed))
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .46, .78
    sx = nt.nodes.new("ShaderNodeSeparateXYZ")
    fall = nt.nodes.new("ShaderNodeMath")          # fade at the card's edges
    fall.operation = "MULTIPLY"
    grx = nt.nodes.new("ShaderNodeValToRGB")
    e = grx.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .05, (0, 0, 0, 1), .95, (0, 0, 0, 1)
    k = grx.color_ramp.elements.new(.5)
    k.color = (1, 1, 1, 1)
    gry = nt.nodes.new("ShaderNodeValToRGB")
    e = gry.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0, (0, 0, 0, 1), 1, (0, 0, 0, 1)
    k = gry.color_ramp.elements.new(.18)
    k.color = (1, 1, 1, 1)
    m2, m3 = (nt.nodes.new("ShaderNodeMath") for _ in range(2))
    m2.operation = m3.operation = "MULTIPLY"
    m3.inputs[1].default_value = dens
    lk = nt.links.new
    lk(uv.outputs["UV"], mp.inputs["Vector"]); lk(mp.outputs["Vector"], nz.inputs["Vector"]); lk(nz.outputs["Fac"], ramp.inputs["Fac"])
    lk(uv.outputs["UV"], sx.inputs["Vector"]); lk(sx.outputs["X"], grx.inputs["Fac"]); lk(sx.outputs["Y"], gry.inputs["Fac"])
    lk(grx.outputs["Color"], fall.inputs[0]); lk(gry.outputs["Color"], fall.inputs[1])
    lk(ramp.outputs["Color"], m2.inputs[0]); lk(fall.outputs[0], m2.inputs[1]); lk(m2.outputs[0], m3.inputs[0])
    lk(m3.outputs[0], mix.inputs["Fac"]); lk(tr.outputs[0], mix.inputs[1]); lk(di.outputs[0], mix.inputs[2]); lk(mix.outputs[0], out.inputs["Surface"])
    o = obj("steam", [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [(0, 1, 2, 3)], m, False, [(0, 0), (1, 0), (1, 1), (0, 1)])
    o.location = loc
    o.visible_shadow = False
    return o


def steel(name="steel", rough=(.16, .34), stretch=(1, 1, 1), scale=26):
    m = mat(name, (.72, .71, .69), .25, 1.0)
    return wear(m, scale, *rough, bump=.12, stretch=stretch)


# ---------- set 1: dining table at home, phone leaning on a steel glass ----------
def set_table():
    world(os.environ.get("HOME_HDRI", "home"), float(os.environ.get("HOME_EV", ".8")), math.radians(float(os.environ.get("HOME_ROT", "205"))), (.35, .22, .12), .62)
    box("table", (1.9, 1.5, .04), (0, .02, -.02), pbr("tabletop", "table", 1.1, (.86, .74, .64), 1.0, (.23, .11, .05), .8, coat=.12), .008, seg=5)
    st = steel("thali", (.17, .25), scale=5)
    tc, sp, ln_, nz = N(st, "ShaderNodeTexCoord"), N(st, "ShaderNodeSeparateXYZ"), N(st, "ShaderNodeVectorMath", operation="LENGTH"), N(st, "ShaderNodeTexNoise", noise_dimensions="1D")
    L(st, tc.outputs["Object"], ln_.inputs[0]); L(st, ln_.outputs["Value"], nz.inputs["W"])
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 900, 6
    sc = N(st, "ShaderNodeBump")
    sc.inputs["Strength"].default_value, sc.inputs["Distance"].default_value = .10, .0004
    L(st, nz.outputs["Fac"], sc.inputs["Height"]); L(st, sc.outputs["Normal"], bsdf(st).inputs["Normal"])
    # thali (Indian steel plate) with a rolled rim
    lathe("plate", [(0, .0022), (.118, .0022), (.128, .005), (.136, .018), (.1405, .0225), (.1425, .0228), (.1432, .0215),
                    (.142, .0195), (.138, .016), (.130, .0025), (.12, 0), (0, 0)], (-.055, -.125, 0), st, 160)
    def katori(x, y, r=.043):
        k = r / .043
        lathe("katori", [(0, .003 * k), (.028 * k, .003 * k), (.036 * k, .009 * k), (.041 * k, .028 * k), (.0435 * k, .034 * k),
                         (.0445 * k, .0345 * k), (.0446 * k, .0333 * k), (.0425 * k, .028 * k), (.0375 * k, .008 * k),
                         (.029 * k, 0), (0, 0)], (x, y, .0024), st, 96)
    katori(-.115, -.07)
    katori(-.02, -.052, .04)
    # spoon: a cupped oval bowl and a flat tapering handle
    v, f, nu, nv = [], [], 40, 10
    for i in range(nu):
        a = i / nu * math.tau
        for j in range(nv + 1):
            q = j / nv
            v.append((q * .0205 * math.cos(a), q * .029 * math.sin(a) * (1 + .12 * math.sin(a)), .0095 * (q * q - 1)))
    for i in range(nu):
        for j in range(nv):
            a, b = i * (nv + 1) + j, ((i + 1) % nu) * (nv + 1) + j
            f.append((a, b, b + 1, a + 1))
    sp = obj("spoon", v, f, st)
    hd = [(-.0035, .028, -.001), (.0035, .028, -.001), (.0032, .055, .0085), (-.0032, .055, .0085), (.0055, .115, .006), (-.0055, .115, .006),
          (.0078, .15, .0005), (-.0078, .15, .0005), (.0045, .163, -.001), (-.0045, .163, -.001)]
    h = obj("handle", hd, [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7), (7, 6, 8, 9)], st)
    for o in (sp, h):
        so = o.modifiers.new("t", "SOLIDIFY")
        so.thickness = .0014
        ss = o.modifiers.new("s", "SUBSURF")
        ss.levels = ss.render_levels = 2
        o.location, o.rotation_euler = (.152, -.235, .0105), (0, 0, math.radians(-7))
    # steel tumbler with water; the phone leans on it
    lathe("glass", [(0, .003), (.030, .003), (.0315, .006), (.0372, .118), (.0384, .1205), (.0388, .1195), (.0382, .117), (.0328, .004), (.031, 0), (0, 0)],
          (.098, .112, 0), steel("glassm", (.1, .3), scale=40), 128)
    lathe("water", [(0, .098), (.0358, .098)], (.098, .112, 0), mat("water", (1, 1, 1), .01, trans=1, ior=1.33), 64)
    ph = phone(fs.tracking(), 1.25)
    tilt = math.radians(66)
    ph.rotation_euler = (tilt, 0, math.radians(-6))
    ph.location = (.05, .045, math.sin(tilt) * .1535 / 2 + .0036)
    # folded cloth napkin under the spoon
    nx, ny, w, d = 60, 90, .105, .215
    rnd = random.Random(3)
    ph1 = [rnd.uniform(0, 6) for _ in range(6)]
    vv = [((i / nx - .5) * w, (j / ny - .5) * d, .0052 + .0012 * math.sin(i / nx * 7 + ph1[0] + j / ny * 3) + .0009 * math.sin(j / ny * 16 + ph1[1])
           - .0045 * max(0, abs(i / nx - .5) * 2 - .93) / .07 - .0045 * max(0, abs(j / ny - .5) * 2 - .96) / .04) for i in range(nx + 1) for j in range(ny + 1)]
    ff = [(i * (ny + 1) + j, (i + 1) * (ny + 1) + j, (i + 1) * (ny + 1) + j + 1, i * (ny + 1) + j + 1) for i in range(nx) for j in range(ny)]
    nap = obj("napkin", vv, ff, pbr("linen", "linen", .16, (.62, .22, .16), 1.0, (.45, .12, .08)))
    so = nap.modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset = .004, -1
    nap.location, nap.rotation_euler = (.155, -.185, 0), (0, 0, math.radians(-7))
    model("brass_diya_lantern", (-.33, .62, 0), .4, target_h=.24)
    model("potted_plant_04", (.40, .70, 0), 1.0, target_h=.33)
    model("brass_pot_02", (.29, .50, 0), .5, target_h=.062)
    area((-.9, .55, 1.0), (0, 0, 0), .55, 8, (1, .84, .66))
    area((.8, -.5, .9), (0, 0, .05), .9, 6.0, (.70, .82, 1))
    l = bpy.data.lights.new("lamp", "POINT")
    l.energy, l.color, l.shadow_soft_size = 1.6, (1, .55, .2), .02
    lo = bpy.data.objects.new("lamp", l)
    lo.location = (-.33, .62, .12)
    bpy.context.scene.collection.objects.link(lo)
    return camera((-.055, -.46, .235), (.026, .02, .062), 40, (.048, .03, .075), 3.5)


# ---------- set 2: restaurant kitchen pass, packed bag and order slip ----------
def crumple(o, strength, size, seed=0):
    t = bpy.data.textures.new("cr", "VORONOI")
    t.noise_scale, t.distance_metric = size, "DISTANCE"
    m = o.modifiers.new("cr", "DISPLACE")
    m.texture, m.strength, m.mid_level = t, strength, .5
    m.texture_coords = "LOCAL"
    t2 = bpy.data.textures.new("cr2", "CLOUDS")
    t2.noise_scale = size * 1.9
    m2 = o.modifiers.new("cr2", "DISPLACE")
    m2.texture, m2.strength, m2.texture_coords = t2, strength * 1.6, "LOCAL"


def paper_bag(loc, w=.21, d=.125, h=.27, rot=0.0):
    kraft = mat("kraft", (.40, .245, .125), .8)
    wear(kraft, 90, .66, .9)
    # paper creases: sharp voronoi facets plus fibre grain, as bump so the outline stays straight
    tc = N(kraft, "ShaderNodeTexCoord")
    nz = N(kraft, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 11
    mx = N(kraft, "ShaderNodeMix", data_type="VECTOR")
    mx.inputs["Factor"].default_value = .22
    vo = N(kraft, "ShaderNodeTexVoronoi", feature="F1", distance="EUCLIDEAN")
    vo.inputs["Scale"].default_value = 9
    fi = N(kraft, "ShaderNodeTexNoise")
    fi.inputs["Scale"].default_value = 420
    L(kraft, tc.outputs["Object"], nz.inputs["Vector"]); L(kraft, tc.outputs["Object"], mx.inputs[4]); L(kraft, nz.outputs["Color"], mx.inputs[5])
    L(kraft, mx.outputs[1], vo.inputs["Vector"]); L(kraft, tc.outputs["Object"], fi.inputs["Vector"])
    b1, b2 = N(kraft, "ShaderNodeBump"), N(kraft, "ShaderNodeBump")
    b1.inputs["Strength"].default_value, b1.inputs["Distance"].default_value = .26, .007
    b2.inputs["Strength"].default_value, b2.inputs["Distance"].default_value = .25, .0006
    L(kraft, vo.outputs["Distance"], b1.inputs["Height"]); L(kraft, fi.outputs["Fac"], b2.inputs["Height"])
    L(kraft, b1.outputs["Normal"], b2.inputs["Normal"]); L(kraft, b2.outputs["Normal"], bsdf(kraft).inputs["Normal"])
    nz, seg = 70, 26
    v, f = [], []
    side = []
    for i in range(seg):
        side.append((-w / 2 + w * i / seg, -d / 2, 0))
    for i in range(seg // 2):
        side.append((w / 2, -d / 2 + d * i / (seg // 2), 1))
    for i in range(seg):
        side.append((w / 2 - w * i / seg, d / 2, 0))
    for i in range(seg // 2):
        side.append((-w / 2, d / 2 - d * i / (seg // 2), 1))
    n = len(side)
    for k in range(nz + 1):
        z = k / nz
        pinch = max(0, (z - .52) / .48) ** 1.25          # the bag closes towards the folded top
        for x, y, gus in side:
            yy = y * (1 - .95 * pinch)
            xx = x
            if gus:                                     # side gussets fold inwards
                xx = x * (1 - (.34 * (1 - abs(y) / (d / 2)) * min(1, .25 + pinch * 1.1)))
            bul = 1 + .035 * math.sin(math.pi * min(1, z * 1.6))
            v.append((xx * bul, yy * bul, z * h))
    for k in range(nz):
        for i in range(n):
            a, b = k * n + i, k * n + (i + 1) % n
            f.append((a, b, b + n, a + n))
    f.append(tuple(range(n - 1, -1, -1)))
    o = obj("bag", v, f, kraft)
    crumple(o, .0042, .055)
    o.location, o.rotation_euler = loc, (0, 0, rot)
    # folded-over top
    fw, fh = w * 1.0, .052
    vv = [((i / 40 - .5) * fw, -.0125 + .0010 * math.sin(i * .9) + .0008 * math.sin(i * 2.3 + j), h + .004 - fh * j / 14) for i in range(41) for j in range(15)]
    ff = [(i * 15 + j, (i + 1) * 15 + j, (i + 1) * 15 + j + 1, i * 15 + j + 1) for i in range(40) for j in range(14)]
    t = obj("fold", vv, ff, kraft)
    s = t.modifiers.new("t", "SOLIDIFY")
    s.thickness = .0022
    crumple(t, .0012, .04)
    t.parent = o
    return o


def set_kitchen():
    world("kitchen", .22, math.radians(60), (.12, .11, .1))
    ct = steel("counter", (.27, .35), (.8, 40, 1), 22)
    box("counter", (2.4, .75, .05), (0, .18, -.025), ct, .006, seg=4)
    box("front", (2.4, .02, .9), (0, -.155, -.50), steel("front", (.36, .40), (.8, 1, 40), 20), .002)
    for k in (-.62, .02, .66):
        box("seam", (.004, .004, .86), (k, -.166, -.50), mat("sm", (.05, .05, .05), .6), 0)
    tl = pbr("tiles", "tiles", 1.0, (.93, .9, .84), 1.0, (.7, .68, .62), .55)
    wall = box("wall", (3.2, .04, 2.0), (0, 1.02, .7), tl, 0)
    bag = paper_bag((-.045, 0, 0), rot=math.radians(9))
    # printed slip stapled on the bag, slightly curled
    m = picture("slip", fs.slip(), 0, .62)
    vv, uv = [], []
    for i in range(13):
        for j in range(21):
            x, z = (i / 12 - .5) * .078, (j / 20 - .5) * .1254
            vv.append((x, -.0135 * (1 - j / 20) ** 2.2 - .010 * max(0, i / 12 - .55) ** 2 * (1.2 - j / 20) * 4 - .0015 * math.cos(i / 12 * 5), z))
            uv.append((i / 12, j / 20))
    ff = [(i * 21 + j, (i + 1) * 21 + j, (i + 1) * 21 + j + 1, i * 21 + j + 1) for i in range(12) for j in range(20)]
    s = obj("slip", vv, ff, m, True, uv)
    s.parent = bag
    s.location, s.rotation_euler = (.012, -.0735, .128), (math.radians(-2), math.radians(2.5), 0)
    st = box("staple", (.012, .0012, .0012), (.012, -.077, .186), mat("st", (.8, .8, .8), .2, 1), .0003)
    st.parent = bag
    HD["busy"], bsl = [], []
    for bx, by, br in ((.20, .24, -.12), (.44, .20, .1), (-.02, .30, .2)):
        before = set(bpy.data.objects)
        b2 = paper_bag((bx, by, 0), rot=br)
        s2 = s.copy()
        s2.data = s.data.copy()
        k2 = len(HD["busy"])
        s2.data.materials[0] = picture(f"slip{k2}", fs.slip(215 + len(bsl), (("2 Masala dosa", "1 Filter coffee"), ("3 Veg biryani", "1 Raita"), ("1 Chole bhature", "2 Lassi"))[len(bsl)], (6, 7, 5)[len(bsl)]), 0, .62)
        bsl.append(1)
        bpy.context.scene.collection.objects.link(s2)
        s2.parent = b2
        HD["busy"] += list(set(bpy.data.objects) - before)
    # foil containers with paper lids, stacked
    foil = wear(mat("foil", (.93, .93, .92), .18, 1.0), 75, .10, .24, 1.0, detail=2)
    lid = wear(mat("lid", (.83, .82, .79), .6), 60, .5, .7, .1)
    for k, (x, y, z, r) in enumerate(((.175, .02, 0, .12), (.178, .018, .047, .05))):
        w, d, h = .118, .092, .04
        p0, p1 = rrect(w * .84, d * .82, .015), rrect(w, d, .02)
        n = len(p0)
        rib = [1 + .02 * math.sin(i * math.tau / n * 21) for i in range(n)]
        v = [(a * rib[i], b * rib[i], 0) for i, (a, b) in enumerate(p0)] + [(a * rib[i], b * rib[i], h) for i, (a, b) in enumerate(p1)] + \
            [(a * 1.07, b * 1.09, h + .0008) for a, b in p1] + [(a * 1.075, b * 1.095, h - .002) for a, b in p1]
        f = [tuple(range(n - 1, -1, -1))] + [(q * n + i, q * n + (i + 1) % n, (q + 1) * n + (i + 1) % n, (q + 1) * n + i) for q in range(3) for i in range(n)]
        o = obj("foil", v, f, foil)
        l = slab("lid", w * 1.02, d * 1.03, .0012, .02, lid, .0003)
        l.parent, l.location = o, (0, 0, h + .0022)
        o.location, o.rotation_euler = (x, y, z), (0, 0, r)
    # gas burner with a kadhai behind the bag
    iron = wear(mat("iron", (.035, .033, .032), .45, .85), 50, .28, .6, .5)
    kx, ky = -.30, .40
    lathe("kadhai", [(0, .0), (.05, .002), (.10, .022), (.14, .062), (.152, .085), (.158, .087), (.158, .084), (.146, .06), (.105, .018), (.052, -.003), (0, -.005)],
          (kx, ky, .10), iron, 128)
    cur = mat("curry", (.52, .13, .02), .22, sss=.2, coat=.6)
    c = lathe("curry", [(0, .056), (.06, .0565), (.1, .0555), (.129, .054)], (kx, ky, .10), cur, 96)
    cd = c.modifiers.new("d", "DISPLACE")
    tx = bpy.data.textures.new("cu", "CLOUDS")
    tx.noise_scale = .03
    cd.texture, cd.strength = tx, .012
    c.modifiers.move(1, 0) if False else None
    for sx in (-1, 1):
        tube("ear", [(kx + sx * .154, ky - .028, .186), (kx + sx * .192, ky - .02, .20), (kx + sx * .192, ky + .02, .20), (kx + sx * .154, ky + .028, .186)], .0048, iron)
    box("stove", (.42, .40, .07), (kx, ky, .035), steel("stovem", (.16, .3)), .006)
    for a in range(4):
        q = a * math.pi / 2 + math.pi / 4
        tube("grate", [(kx + .05 * math.cos(q), ky + .05 * math.sin(q), .094), (kx + .12 * math.cos(q), ky + .12 * math.sin(q), .096),
                       (kx + .15 * math.cos(q), ky + .15 * math.sin(q), .07)], .005, iron)
    fl = mat("flame", (0, 0, 0), .5, emit=(.12, .38, 1), es=26)
    for a in range(26):
        q = a / 26 * math.tau
        HD.setdefault("flame", []).append(
            lathe("fl", [(.0032, 0), (.0042, .006), (.002, .016), (0, .022)], (kx + .047 * math.cos(q), ky + .047 * math.sin(q), .072), fl, 10))
    steam((kx, ky - .02, .17), .34, .55, .5, 2.0)
    steam((kx + .05, ky + .03, .19), .42, .7, .35, 7.0)
    # order rail with slips, blurred at the back
    box("rail", (1.6, .012, .035), (.1, .985, .74), steel("railm"), .003)
    rnd = random.Random(5)
    for i in range(6):
        t = obj("t", [(-.036, 0, -.13), (.036, 0, -.13), (.036, 0, 0), (-.036, 0, 0)], [(0, 1, 2, 3)], m, False, [(0, 0), (1, 0), (1, 1), (0, 1)])
        t.location, t.rotation_euler = (-.35 + i * .135 + rnd.uniform(-.02, .02), .972, .735), (math.radians(rnd.uniform(3, 9)), rnd.uniform(-.05, .05), 0)
    model("wooden_cutting_board", (.40, .33, 0), .3, target_h=None)
    model("yellow_onion", (.33, .22, 0), .3)
    model("food_lime_01", (.265, .165, 0), 1.0)
    model("food_ginger_01", (.45, .22, .02), .9)
    model("pot_enamel_01", (.36, .62, 0), .4)
    model("brass_pot_02", (.10, .66, 0), .2, target_h=.2)
    model("steel_frame_shelves_01", (1.15, .82, -.6), 0)
    model("hanging_industrial_lamp", (.32, .55, .98), 0, target_h=.36)
    area((.1, .15, 1.35), (0, .05, 0), .9, 9, (1, .93, .82), .25)
    area((-.85, -.42, .62), (0, 0, .12), .32, 8, (1, .78, .55))
    area((.9, .7, .8), (.1, .1, .15), .4, 6, (.8, .9, 1))
    return camera((.06, -.62, .275), (.035, .1, .135), 32, (-.03, -.075, .14), 2.6)


# ---------- set 3: rider's view, phone on the scooter's handlebar, wet street at dusk ----------
def wet(m, amount=.55, scale=.55):
    """Puddles: darker, mirror-smooth and flat where a large noise is low."""
    b = bsdf(m)
    tc, nz, rp = N(m, "ShaderNodeTexCoord"), N(m, "ShaderNodeTexNoise"), N(m, "ShaderNodeValToRGB")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 5
    rp.color_ramp.elements[0].position, rp.color_ramp.elements[1].position = amount - .10, amount + .13
    L(m, tc.outputs["Object"], nz.inputs["Vector"])
    L(m, nz.outputs["Fac"], rp.inputs["Fac"])
    for sock, val, dt in (("Base Color", (.006, .007, .009, 1), "RGBA"), ("Roughness", .045, "FLOAT")):
        inp = b.inputs[sock]
        mx = N(m, "ShaderNodeMix", data_type=dt)
        A, B = [i for i in mx.inputs if i.name in ("A", "B") and i.enabled][:2] if False else (None, None)
        socks = {"RGBA": (6, 7, 2), "FLOAT": (2, 3, 0)}[dt]
        fa, a, bb = mx.inputs[0], mx.inputs[socks[0]], mx.inputs[socks[1]]
        out = mx.outputs[socks[2]]
        if inp.links:
            src = inp.links[0].from_socket
            L(m, src, bb)
        else:
            bb.default_value = inp.default_value
        a.default_value = val
        L(m, rp.outputs["Color"], fa)
        L(m, out, inp)
    if b.inputs["Normal"].links:
        src = b.inputs["Normal"].links[0].from_node
        s = src.inputs["Strength"]
        mu = N(m, "ShaderNodeMath", operation="MULTIPLY")
        mu.inputs[1].default_value = s.default_value
        L(m, rp.outputs["Color"], mu.inputs[0])
        L(m, mu.outputs[0], s)
    return m


def set_ride():
    world(os.environ.get("SKY_HDRI", "street"), float(os.environ.get("SKY_EV", ".05")), math.radians(float(os.environ.get("SKY_ROT", "0"))), (.05, .06, .11), .9)
    road = wet(pbr("road", "asphalt", 2.6, (.36, .37, .41), .8, (.035, .035, .04), .42), .44, .5)
    R = obj("road", [(-4.2, -4, 0), (4.2, -4, 0), (4.2, 90, 0), (-4.2, 90, 0)], [(0, 1, 2, 3)], road, False)
    pv = pbr("pav", "pavement", 1.6, (.6, .58, .56), 1.0, (.2, .19, .18))
    for sx in (-1, 1):
        box("kerb", (.18, 94, .16), (sx * 4.25, 43, .06), pv, .015)
        box("foot", (3.4, 94, .14), (sx * 6.0, 43, .06), pv, 0)
    line = wear(mat("paint", (.62, .62, .58), .55), 6, .4, .8)
    for k in range(17):
        box("dash", (.13, 2.4, .006), (1.3, 3 + k * 5.4, .001), line, 0)
    # shop fronts: shutters, plaster, lit signs, awnings
    pl = pbr("plaster", "plaster", 2.4, (.62, .56, .5), 1.0, (.3, .25, .2))
    sh = pbr("shut", "shutter", 2.0, (.6, .7, .8), 1.0, (.2, .25, .32))
    names = [("CHAI POINT WALA", (150, 24, 20), (255, 236, 190)), ("MEDICAL STORE", (12, 104, 66), (255, 255, 255)), ("SHARMA SWEETS", (240, 176, 30), (120, 14, 20)),
             ("MOBILE REPAIR", (20, 50, 140), (255, 255, 255)), ("KIRANA STORE", (190, 40, 30), (255, 240, 120)), ("DHABA", (230, 110, 20), (255, 255, 255))]
    names[0] = ("CHAI NASHTA", (150, 24, 20), (255, 236, 190))
    rnd = random.Random(8)
    win = mat("win", (0, 0, 0), .4, emit=(1, .72, .4), es=5)
    for sx in (-1, 1):
        y = 5.0
        for i in range(18):
            w = rnd.uniform(3.6, 5.0)
            hgt = rnd.uniform(6.5, 10.5)
            X = sx * 7.7
            box("bldg", (3, w - .06, hgt), (X + sx * 1.5, y + w / 2, hgt / 2), pl, .02)
            t = names[(i * 2 + (sx > 0) * 3) % len(names)]
            sg = picture(f"sign{sx}{i}", fs.shop_sign(*t), rnd.uniform(1.0, 2.2))
            a, b = (y + .3, y + w - .3) if sx > 0 else (y + w - .3, y + .3)
            obj("sign", [(X - sx * .12, b, 2.75), (X - sx * .12, a, 2.75), (X - sx * .12, a, 3.5), (X - sx * .12, b, 3.5)], [(0, 1, 2, 3)], sg, False,
                [(0, 0), (1, 0), (1, 1), (0, 1)])
            open_ = rnd.random() < .5
            box("shop", (.08, w - .7, 2.4), (X - sx * .02, y + w / 2, 1.33), pl if open_ else sh, 0)
            if open_:
                si = picture(f"in{sx}{i}", fs.shop_inside(i * 7 + sx), rnd.uniform(.9, 1.9))
                obj("in", [(X - sx * .07, b - (.2 if sx < 0 else -.0), .2), (X - sx * .07, a, .2), (X - sx * .07, a, 2.6), (X - sx * .07, b - (.2 if sx < 0 else -.0), 2.6)],
                    [(0, 1, 2, 3)], si, False, [(0, 0), (1, 0), (1, 1), (0, 1)])
                box("awn", (1.1, w - .5, .05), (X - sx * .55, y + w / 2, 2.62), mat("aw", rnd.choice(((.10, .20, .32), (.34, .06, .05), (.06, .22, .12))), .7), .01,
                    rot=(0, sx * .28, 0))
            if open_:
                area((X - sx * .4, y + w / 2, 2.3), (X - sx * 3, y + w / 2, 0), 1.6, 55, (1, .74, .45))
            for wz in (4.6, 7.2):
                if wz + .8 < hgt:
                    for wy in (.28, .72):
                        lit = rnd.random() < .45
                        wm = picture(f"wn{sx}{i}{wz}{wy}", fs.window_in(rnd.randrange(999)), rnd.uniform(.7, 2.0)) if lit else mat("dk", (.02, .025, .03), .1)
                        yy = y + w * wy
                        obj("w", [(X - sx * .03, yy - .45, wz - .55), (X - sx * .03, yy + .45, wz - .55), (X - sx * .03, yy + .45, wz + .55), (X - sx * .03, yy - .45, wz + .55)],
                            [(0, 1, 2, 3)], wm, False, [(0, 0), (1, 0), (1, 1), (0, 1)])
                        box("sill", (.5, 1.25, .07), (X - sx * .2, yy, wz + .62), pl, .01)
                        if rnd.random() < .5:
                            box("ac", (.42, .82, .56), (X - sx * .22, yy + .2, wz - .95), mat("ac", (.55, .54, .5), .6), .03)
                    box("slab", (.9, w - .06, .12), (X - sx * .3, y + w / 2, wz - 1.3), pl, .01)
            y += w
    # street lamps, poles and wires
    lampm = mat("lm", (0, 0, 0), .4, emit=(1, .68, .34), es=60)
    dark = mat("pole", (.06, .06, .065), .5, .6)
    for k in range(9):
        for sx in (-1, 1):
            y = 7 + k * 9 + (sx > 0) * 4
            tube("pl", [(sx * 4.7, y, 0), (sx * 4.7, y, 5.4), (sx * 4.3, y, 6.1), (sx * 3.4, y, 6.25)], .05, dark)
            box("lh", (.5, .2, .07), (sx * 3.3, y, 6.2), lampm, .01)
            if k < 7:
                area((sx * 3.3, y, 6.1), (sx * 2.4, y, 0), .5, 190, (1, .7, .38))
    for z, x in ((6.9, -4.9), (6.6, -4.85), (6.75, 4.9)):
        tube("wire", [(x, 0, z), (x * .98, 12, z - .5), (x, 24, z), (x * .98, 36, z - .5), (x, 48, z)], .012, dark)
    model("tree_small_02", (-5.5, 19, 0), .4, target_h=5.2)
    model("tree_small_02", (5.4, 11, 0), 1.4, target_h=4.6)
    model("tree_small_02", (5.5, 27, 0), 2.4, target_h=5.4)
    model("covered_car", (3.15, 13.5, 0), 0)
    # traffic ahead: tail lights and an auto-rickshaw silhouette
    red = mat("tail", (.1, 0, 0), .3, emit=(1, .03, .015), es=34)
    white = mat("head", (0, 0, 0), .3, emit=(1, .93, .8), es=90)
    body = wear(mat("cab", (.012, .075, .035), .35, coat=.4), 5, .25, .5)
    yel = wear(mat("cabt", (.50, .29, .02), .6), 5, .45, .75, .4)
    def auto(x, y):
        """Auto-rickshaw seen from behind: tapered body, soft canvas hood, plate, bumper, three wheels."""
        def shell(prof, m, name):
            v, f, n = [], [], 28
            for z, w, d in prof:
                for i in range(n):
                    a = i / n * math.tau
                    c, q = math.cos(a), math.sin(a)
                    v.append((x + w / 2 * math.copysign(abs(c) ** .32, c), y + d / 2 * math.copysign(abs(q) ** .32, q), z))
            for k in range(len(prof) - 1):
                for i in range(n):
                    f.append((k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i))
            f.append(tuple(range(len(v) - n, len(v))))
            o = obj(name, v, f, m)
            sb = o.modifiers.new("s", "SUBSURF")
            sb.levels = sb.render_levels = 1
        shell([(.34, 1.16, 1.8), (.38, 1.24, 1.9), (.70, 1.27, 1.95), (1.02, 1.22, 1.9), (1.05, 1.18, 1.86)], body, "abody")
        shell([(1.03, 1.20, 1.88), (1.30, 1.18, 1.86), (1.58, 1.10, 1.8), (1.70, .96, 1.7), (1.75, .7, 1.4), (1.765, .3, .8)], yel, "ahood")
        glassm = mat("aw", (.012, .012, .015), .1, coat=1)
        blk = mat("ablk", (.02, .02, .02), .6)
        slab("awin", .62, .26, .01, .05, glassm, .004).location = (x, y - .935, 1.36)
        bpy.context.scene.collection.objects["awin"].rotation_euler = (math.radians(84), 0, 0)
        bpy.context.scene.collection.objects["awin"].name = "awin_"
        from PIL import Image, ImageDraw
        pi = Image.new("RGB", (520, 130), (214, 170, 30))
        ImageDraw.Draw(pi).text((26, 14), "AW 01 T 0214", font=fs.font(fs.FB, 72), fill=(10, 10, 10))
        pm = picture("plate", pi, 0, .5)
        obj("plate", [(x - .24, y - .985, .56), (x + .24, y - .985, .56), (x + .24, y - .985, .68), (x - .24, y - .985, .68)], [(0, 1, 2, 3)], pm, False,
            [(0, 0), (1, 0), (1, 1), (0, 1)])
        tube("bump", [(x - .6, y - .96, .40), (x, y - 1.03, .40), (x + .6, y - .96, .40)], .028, blk)
        for s in (-1, 1):
            box("tlb", (.15, .03, .20), (x + s * .50, y - .965, .84), blk, .02)
            box("tl", (.10, .03, .07), (x + s * .50, y - .985, .88), red, .015)
            box("ti", (.10, .03, .05), (x + s * .50, y - .985, .79), mat("ti", (.5, .16, .02), .3), .015)
            box("flap", (.2, .02, .22), (x + s * .46, y - .80, .20), blk, .01)
            lathe("tyre", [(.1, -.05), (.2, -.06), (.22, -.03), (.22, .03), (.2, .06), (.1, .05)], (x + s * .48, y - .55, .22), mat("ty", (.015, .015, .015), .8), 40).rotation_euler = (0, math.pi / 2, 0)
        area((x, y - 1.1, .85), (x, y - 4, 0), .4, 6, (1, .06, .03))
    mark = set(bpy.data.objects)
    auto(-.9, 9.5)
    for x, y in ((.2, 17), (-1.7, 21), (-.4, 29)):
        for s in (-1, 1):
            box("tl", (.18, .04, .12), (x + s * .62, y, .8), red, .02)
        box("car", (1.65, 3.6, 1.2), (x, y + 1.85, .82), mat("c", (.05, .05, .06), .25, coat=1), .25, seg=6)
    HD["ahead"] = list(set(bpy.data.objects) - mark)
    mark = set(bpy.data.objects)
    for x, y in ((2.5, 24), (2.7, 38), (2.4, 52)):
        for s in (-1, 1):
            lathe("hl", [(0, 0), (.1, 0)], (x + s * .6, y, .72), white, 24).rotation_euler = (math.pi / 2, 0, 0)
    HD["oncoming"] = list(set(bpy.data.objects) - mark)
    mark = set(bpy.data.objects)
    # --- scooter front, origin at the steering stem, rider looks along +Y ---
    Z = .96
    paint = wear(mat("spaint", (.16, .012, .014), .22, coat=1), 90, .18, .3)
    black = wear(mat("plast", (.022, .022, .024), .5), 260, .42, .62, .5)
    rub = wear(mat("rub", (.013, .013, .014), .8), 300, .7, .9, .8)
    chrome = mat("chrome", (.8, .8, .8), .08, 1)
    # headset cowl as a lofted shell
    prof = [(-.19, .010, .036, .026), (-.165, .010, .046, .032), (-.12, .006, .056, .037), (-.06, .002, .064, .040), (0, .0, .066, .041),
            (.06, .002, .064, .040), (.12, .006, .056, .037), (.165, .010, .046, .032), (.19, .010, .036, .026)]
    v, f, n = [], [], 32
    for x, dz, ry, rz in prof:
        for i in range(n):
            a = i / n * math.tau
            c, s = math.cos(a), math.sin(a)
            v.append((x, ry * math.copysign(abs(c) ** .75, c), dz + rz * math.copysign(abs(s) ** .75, s)))
    for k in range(len(prof) - 1):
        for i in range(n):
            f.append((k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n))
    f += [tuple(range(n)), tuple(range(len(v) - 1, len(v) - n - 1, -1))]
    cw = obj("cowl", v, f, wear(mat("cowlm", (.045, .05, .058), .38, coat=.35), 240, .3, .48, .35))
    s = cw.modifiers.new("s", "SUBSURF")
    s.levels = s.render_levels = 2
    cw.location = (0, .03, Z)
    # instrument cluster facing the rider
    cl = bpy.data.objects.new("cl", None)
    bpy.context.scene.collection.objects.link(cl)
    cl.location, cl.rotation_euler = (0, -.022, Z + .046), (math.radians(30), 0, 0)
    bz = slab("bezel", .176, .078, .022, .034, black, .006)
    from PIL import Image, ImageDraw
    di = Image.new("RGB", (900, 330), (5, 8, 10))
    dd = ImageDraw.Draw(di)
    dd.text((330, 40), "28", font=fs.font(fs.FB, 210), fill=(205, 240, 255))
    dd.text((600, 170), "km/h", font=fs.font(fs.FM, 64), fill=(140, 180, 195))
    for i in range(8):
        dd.rounded_rectangle([60 + i * 27, 230 - i * 14, 80 + i * 27, 280], 4, fill=(120, 235, 170) if i < 6 else (40, 60, 60))
    gl = slab("dash", .15, .054, .001, .022, picture("dashp", di, 1.4, .1, 1), .0002)
    me = gl.data
    lay = me.uv_layers.new()
    for lp in me.loops:
        co = me.vertices[lp.vertex_index].co
        lay.data[lp.index].uv = (co.x / .15 + .5, co.y / .054 + .5)
    gl.location.z = .0012
    bz.parent = gl.parent = cl
    for sx in (-1, 1):
        tube("bar", [(sx * .15, .03, Z), (sx * .22, .022, Z + .006), (sx * .30, -.002, Z + .012)], .0112, chrome)
        g = tube("grip", [(sx * .235, .018, Z + .008), (sx * .30, -.002, Z + .012), (sx * .365, -.028, Z + .014)], .0168, rub)
        box("sw", (.05, .036, .042), (sx * .205, .022, Z + .006), black, .008, rot=(0, 0, -sx * .15), seg=5)
        box("btn", (.012, .006, .01), (sx * .203, -.0005, Z + .012), mat("btn", (.5, .06, .04) if sx > 0 else (.5, .5, .5), .5), .002)
        tube("lever", [(sx * .20, .05, Z + .004), (sx * .26, .062, Z + .002), (sx * .36, .035, Z)], .0052, steel("lev"))
        tube("mstalk", [(sx * .165, .04, Z + .03), (sx * .19, .05, Z + .12), (sx * .235, .055, Z + .205)], .0058, black)
        mr = slab("mirb", .098, .072, .018, .03, black, .006)
        mg = slab("mirg", .088, .062, .001, .026, mat("mg", (.9, .92, .95), .015, 1), .0002)
        me_ = bpy.data.objects.new("m", None)
        bpy.context.scene.collection.objects.link(me_)
        me_.location, me_.rotation_euler = (sx * .255, .052, Z + .245), (math.radians(82), 0, math.radians(sx * 14))
        mg.location.z = .0008
        mr.parent = mg.parent = me_
    area((-1.6, -1.2, 4.2), (0, 0, Z), .7, 75, (1, .72, .42))
    area((1.5, .8, 3.2), (0, 0, Z), .8, 16, (.6, .72, 1))
    # front apron, floor and the rider's side of the scooter below the handlebar
    ap = [(-.17, .10, .86), (.17, .10, .86), (.21, .06, .55), (.2, .0, .3), (-.2, .0, .3), (-.21, .06, .55)]
    sh_ = obj("apron", ap, [(0, 1, 2, 5), (5, 2, 3, 4)], black)
    sd = sh_.modifiers.new("t", "SOLIDIFY"); sd.thickness = .03
    sb = sh_.modifiers.new("s", "SUBSURF"); sb.levels = sb.render_levels = 3
    box("floor", (.34, .5, .05), (0, -.24, .27), rub, .02)
    # phone holder: arm, back plate, four corner claws
    tube("arm", [(0, .05, Z + .02), (0, .07, Z + .085), (0, .055, Z + .135)], .011, black)
    ph = phone(fs.nav(), 1.9)
    rx = math.radians(54)
    ph.location, ph.rotation_euler = (0, .035, Z + .158), (rx, 0, 0)
    hold = slab("plate", .055, .085, .008, .012, black, .002)
    hold.parent, hold.location = ph, (0, 0, -.0125)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube("claw", [(sx * .018, sy * .03, -.0165), (sx * .0315, sy * .056, -.0165), (sx * .0405, sy * .064, -.010), (sx * .0405, sy * .064, .0005),
                          (sx * .0365, sy * .0605, .0032)], .0036, rub).parent = ph
    # rain drops on the phone and cowl
    dr = mat("drop", (1, 1, 1), .0, trans=1, ior=1.33)
    rnd = random.Random(12)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=1)
    d0 = bpy.context.object
    for p in d0.data.polygons:
        p.use_smooth = True
    d0.data.materials.append(dr)
    d0.location = (0, -50, -50)
    for _ in range(230):
        o = bpy.data.objects.new("dp", d0.data)
        bpy.context.scene.collection.objects.link(o)
        r = rnd.choice((.0005, .0007, .0009, .0013, .0018, .0024))
        o.parent = ph
        o.location = (rnd.uniform(-.033, .033), rnd.uniform(-.072, .072), .0004)
        o.scale = (r, r * rnd.uniform(1, 1.35), r * .5)
    # rain in the air, lit by the lamps
    rm = mat("rain", (.8, .85, .95), .1, emit=(.6, .68, .8), es=.35)
    bsdf(rm).inputs["Alpha"].default_value = .32
    rv, rf = [], []
    for _ in range(900):
        y = rnd.uniform(1.2, 16)
        x, z = rnd.uniform(-.45, .45) * y, rnd.uniform(0, 4.5)
        w, ln = .0011 * (1 + y * .10), rnd.uniform(.10, .22)
        k = len(rv)
        rv += [(x - w, y, z), (x + w, y, z), (x + w + .012, y, z + ln), (x - w + .012, y, z + ln)]
        rf.append((k, k + 1, k + 2, k + 3))
    HD["rain"] = obj("rain", rv, rf, rm, False)
    HD["scooter"] = list(set(bpy.data.objects) - mark)
    return camera((.01, -.31, Z + .385), (0, .55, Z + .02), 25, (0, .0, Z + .16), 4.0, math.radians(1.2))


SETS = {"table": (set_table, .15), "kitchen": (set_kitchen, .1), "ride": (set_ride, .35)}


def setup_render(W, H, spp, exposure, contrast="AgX - Medium High Contrast"):
    sc = bpy.context.scene
    r = sc.render
    r.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", spp, True, .02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.transmission_bounces, c.glossy_bounces, c.diffuse_bounces, c.transparent_max_bounces = 8, 6, 4, 3, 12
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 6, False, False
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = contrast
    except TypeError as e:
        print(e)
    sc.view_settings.exposure = exposure


def build(name, W, H, spp):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fn, ex = SETS[name]
    cam = fn()
    setup_render(W, H, spp, ex)
    return cam


if __name__ == "__main__":
    import time
    a = sys.argv[1:]
    if os.path.exists(a[0]):
        MAN.update(json.load(open(a[0])))
    W, H, S = (int(x) for x in a[3:6]) if len(a) > 5 else (540, 960, 48)
    build(a[1], W, H, S)
    bpy.context.scene.render.filepath = os.path.abspath(a[2])
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("RENDERED", a[1], round(time.time() - t), "s")
