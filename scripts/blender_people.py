#!/usr/bin/env python3
"""Snapshots of an invented family for the photo grouping reel: simple figures in real cloth (simulated shirts,
pleated sarees) photographed in free CC0 panoramas. Faces are blank on purpose and pixelated afterwards.
usage: blender_people.py OUTDIR [--shard I --of N] [--only who:k,...] [--size WxH] [--spp N]"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Matrix, Vector as V  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import food_scenes as F  # noqa: E402
import photo_people as P  # noqa: E402

link = lambda o: bpy.context.scene.collection.objects.link(o)


def nodes(m):
    return m.node_tree, next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def cloth_mat(name, col, kind, seed, scale=1.0):
    """Woven cloth: tiny weave bump, uneven dye, soft sheen; sarees get small gold motifs and a gold border."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = nodes(m)
    N = lambda k, **kw: (lambda n: [setattr(n, a, v) for a, v in kw.items()] and n or n)(nt.nodes.new(k))
    L = nt.links.new
    lin = tuple((c / 255) ** 2.2 for c in col)
    tc = N("ShaderNodeTexCoord")
    ns = N("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = 9, 8
    L(tc.outputs["Object"], ns.inputs["Vector"])
    mix = N("ShaderNodeMix", data_type="RGBA")
    mix.inputs[6].default_value = (*[c * .72 for c in lin], 1)
    mix.inputs[7].default_value = (*[min(1, c * 1.22 + .004) for c in lin], 1)
    L(ns.outputs["Fac"], mix.inputs[0])
    out = mix.outputs[2]
    b.inputs["Roughness"].default_value = .72
    b.inputs["Sheen Weight"].default_value = .25
    b.inputs["Sheen Roughness"].default_value = .4
    wv = N("ShaderNodeTexNoise")
    wv.inputs["Scale"].default_value = 900
    L(tc.outputs["Object"], wv.inputs["Vector"])
    bp = N("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .35, .0006
    L(wv.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs["Normal"], b.inputs["Normal"])
    math_ = lambda op, a, c, **k: (lambda n: [L(x, n.inputs[i]) if hasattr(x, "is_linked") else setattr(n.inputs[i], "default_value", x) for i, x in enumerate((a, c)) if x is not None] and n.outputs[0])(N("ShaderNodeMath", operation=op))
    if kind in ("check", "stripe"):
        sx = N("ShaderNodeSeparateXYZ")
        L(tc.outputs["Object"], sx.inputs["Vector"])
        s1 = math_("GREATER_THAN", math_("FRACT", math_("MULTIPLY", sx.outputs["X"], 62.0), None), .84)
        s2 = math_("GREATER_THAN", math_("FRACT", math_("MULTIPLY", sx.outputs["Z"], 62.0), None), .80)
        f = math_("MAXIMUM", s1, s2) if kind == "check" else s1
        mx = N("ShaderNodeMix", data_type="RGBA")
        L(math_("MULTIPLY", f, .42), mx.inputs[0])
        L(out, mx.inputs[6])
        mx.inputs[7].default_value = (.80, .78, .72, 1) if sum(lin) < 1.2 else (.10, .14, .24, 1)
        out = mx.outputs[2]
    if kind == "saree":
        uv = N("ShaderNodeUVMap")
        sx = N("ShaderNodeSeparateXYZ")
        L(uv.outputs["UV"], sx.inputs["Vector"])
        vo = N("ShaderNodeTexVoronoi")
        mp = N("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (26, 40, 1)
        L(uv.outputs["UV"], mp.inputs["Vector"]); L(mp.outputs["Vector"], vo.inputs["Vector"])
        vo.inputs["Scale"].default_value, vo.inputs["Randomness"].default_value = 1.0, .15
        dot = math_("LESS_THAN", vo.outputs["Distance"], .17)
        edge = math_("MAXIMUM", math_("LESS_THAN", sx.outputs["X"], .075), math_("GREATER_THAN", sx.outputs["X"], .925))
        zig = math_("GREATER_THAN", math_("SINE", math_("MULTIPLY", sx.outputs["Y"], 420.0), None), -.45)
        gold = math_("MAXIMUM", math_("MULTIPLY", dot, .8), math_("MULTIPLY", edge, math_("ADD", math_("MULTIPLY", zig, .35), .62)))
        mx = N("ShaderNodeMix", data_type="RGBA")
        L(gold, mx.inputs[0]); L(out, mx.inputs[6])
        mx.inputs[7].default_value = (.56, .34, .09, 1)
        out = mx.outputs[2]
        L(math_("MULTIPLY", gold, .55), b.inputs["Metallic"])
        L(math_("SUBTRACT", .62, math_("MULTIPLY", gold, .24)), b.inputs["Roughness"])
    L(out, b.inputs["Base Color"])
    return m


def skin(name, col):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    _, b = nodes(m)
    c = tuple((v / 255) ** 2.2 for v in col)
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = .46
    b.inputs["Subsurface Weight"].default_value = .25
    b.inputs["Subsurface Radius"].default_value = (.012, .005, .003)
    ns = m.node_tree.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 260
    bp = m.node_tree.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .25, .0006
    m.node_tree.links.new(ns.outputs["Fac"], bp.inputs["Height"])
    m.node_tree.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def flat(name, col, rough=.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    _, b = nodes(m)
    b.inputs["Base Color"].default_value = (*[(v / 255) ** 2.2 for v in col], 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    return m


def mesh(name, vs, fs, m=None, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in vs], [], fs)
    o = bpy.data.objects.new(name, me)
    link(o)
    if uv:
        l = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for i in p.loop_indices:
                l.data[i].uv = uv[me.loops[i].vertex_index]
    for p in me.polygons:
        p.use_smooth = True
    if m:
        me.materials.append(m)
    return o


def tube(rings, n=28, close=True):
    """Rings: (centre, half width, half depth, frame) -> verts, faces."""
    vs, fs = [], []
    for c, a, b, (ax, ay) in rings:
        for k in range(n):
            q = 2 * math.pi * k / n
            co, si = math.cos(q), math.sin(q)
            co, si = math.copysign(abs(co) ** .85, co), math.copysign(abs(si) ** .85, si)
            vs.append(V(c) + V(ax) * co * a + V(ay) * si * b)
    for r in range(len(rings) - 1):
        for k in range(n):
            fs.append((r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k))
    if close:
        fs += [tuple(reversed(range(n))), tuple(range((len(rings) - 1) * n, len(rings) * n))]
    return vs, fs


def limb(pts, rad):
    out = []
    for i, p in enumerate(pts):
        d = (V(pts[min(i + 1, len(pts) - 1)]) - V(pts[max(i - 1, 0)])).normalized()
        ax = d.cross(V((0, 1, 0))).normalized()
        out.append((p, rad[i], rad[i], (ax, d.cross(ax))))
    return tube(out, 20)


def sm(pts, n=8):
    """Smooth path through points."""
    out = []
    for i in range(len(pts) - 1):
        p = [V(pts[max(0, min(len(pts) - 1, i + k))]) for k in (-1, 0, 1, 2)]
        for q in range(n):
            t = q / n
            out.append(.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3))
    return out + [V(pts[-1])]


def body(w, fem, grow=0.0, sleeves=None, low=.80, neck=True, voxel=.008):
    """One smooth body (or the same shape a little larger, as the cut of a garment)."""
    hz = [(.80, .165, .115), (.95, .158, .108), (1.08, .140 if fem else .155, .100), (1.20, .158 if fem else .168, .112), (1.30, .165 if fem else .180, .114), (1.37, .160 if fem else .178, .098), (1.415, .125, .078), (1.45, .075, .062)]
    parts = [tube([((0, -.006 if fem and 1.15 < z < 1.33 else 0, z), a * w + grow, b + grow + (.010 if fem and 1.15 < z < 1.33 else 0), ((1, 0, 0), (0, 1, 0))) for z, a, b in hz if z >= low])]
    for s in (-1, 1):
        p = sm([(s * .120 * w, 0, 1.365), (s * .176 * w, 0, 1.338), (s * .208 * w, .012, 1.22), (s * .222 * w, .010, 1.09), (s * .240 * w, -.035, .97), (s * .225 * w, -.085, .86)], 6)
        r = [.050, .056, .047, .041, .037, .031]
        rr = [r[min(5, i // 6)] + (r[min(5, i // 6 + 1)] - r[min(5, i // 6)]) * (i % 6) / 6 for i in range(len(p))]
        n = len(p) if sleeves is None else int(len(p) * sleeves)
        parts.append(limb(p[:n], [(q * (.92 if fem else 1.04)) + grow for q in rr[:n]]))
    for s in (-1, 1):                                        # slope from neck to shoulder
        parts.append(limb([(s * .020, .012, 1.452), (s * .075 * w, .010, 1.408), (s * .130 * w, .004, 1.378), (s * .172 * w, 0, 1.350)], [q + grow for q in (.046, .038, .038, .040)]))
    if neck:
        parts.append(tube([((0, .004 - .006 * i, 1.42 + .035 * i), .055 * (.9 if fem else 1.08) + grow, .056 * (.9 if fem else 1.08) + grow, ((1, 0, 0), (0, 1, 0))) for i in range(5)], 24))
    vs, fs = [], []
    for v, f in parts:
        b = len(vs)
        vs += v
        fs += [tuple(i + b for i in q) for q in f]
    o = mesh("body", vs, fs)
    r = o.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size = "VOXEL", voxel
    s = o.modifiers.new("s", "SMOOTH")
    s.iterations = 8
    return bake(o)


def bake(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    for p in me.polygons:
        p.use_smooth = True
    return o


def cut(o, keep):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
    for _ in range(14):                                      # a hem is a smooth line, not a row of steps
        mv = {}
        for v in bm.verts:
            e = [q for q in v.link_edges if q.is_boundary]
            if len(e) == 2:
                mv[v] = (v.co * 2 + e[0].other_vert(v).co + e[1].other_vert(v).co) / 4
        for v, c in mv.items():
            v.co = c
    bm.to_mesh(o.data)
    bm.free()
    return o


def sim(garment, collider, pin, frames=26, shrink=-.05, mass=.25, stiff=12, seed=0):
    """Let the cloth fall on the body: real creases instead of painted ones."""
    collider.modifiers.new("c", "COLLISION")
    collider.collision.thickness_outer = .003
    g = garment.vertex_groups.new(name="pin")
    for v in garment.data.vertices:
        k = pin(v.co)
        if k > 0:
            g.add([v.index], k, "REPLACE")
    c = garment.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality, s.mass = 7, mass
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness, s.bending_stiffness = stiff * .3, .06
    s.tension_damping = s.compression_damping = 8
    s.shrink_min = shrink                                    # negative = extra cloth, so it folds
    s.vertex_group_mass = "pin"
    c.collision_settings.distance_min = .003
    c.collision_settings.use_self_collision = False
    c.point_cache.frame_start, c.point_cache.frame_end = 1, frames
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    bake(garment)
    from mathutils import noise
    for v in garment.data.vertices:                          # finer creases: across the belly, down the chest and round the elbows
        c, n2 = v.co, V((seed * 1.7, seed * .9, 0))
        a = noise.noise(V((c.x * 7 + c.z * 9, c.y * 6, c.z * 26 - c.x * 10)) + n2)
        b2 = noise.noise(V((c.x * 24, c.y * 10, c.z * 5)) + n2 * 2)
        arm = min(1, max(0, (abs(c.x) - .16) / .04))
        e = noise.noise(V((c.x * 8, c.y * 8, c.z * 46)) + n2) * arm * math.exp(-((c.z - 1.10) / .10) ** 2)
        k = 1 - .7 * max(0, min(1, (c.z - 1.36) / .05))
        v.co += v.normal * k * (.0085 * (abs(a) ** .6) * (1 if a > 0 else -.5) + .0035 * abs(b2) + .006 * e)
    sub = garment.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    so = garment.modifiers.new("so", "SOLIDIFY")
    so.thickness, so.offset = .0016, 1


def shirt(w, col, kind, seed, col_body):
    o = body(w, False, .0075, 1.0, .82, False, .0075)
    cut(o, lambda c: (math.hypot(c.x, c.y) > .076 or c.z < 1.40) and c.z < 1.46 and c.z > .83 and not (abs(c.x) > .17 and c.z < .90))
    r = random.Random(seed)
    sim(o, col_body, lambda c: .9 if c.z > 1.392 else .0, shrink=-.13 - r.random() * .04, frames=34, seed=seed)
    m = cloth_mat("shirt", col, kind, seed)
    o.data.materials.append(m)
    bv = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())

    def on(x, z, off=.002):
        h = bv.ray_cast(V((x, -.6, z)), V((0, 1, 0)))
        return (h[0] + V((0, -off, 0))) if h[0] else V((x, -.12, z))
    # placket and buttons
    zs = [1.415 - i * .0095 for i in range(58)]
    vs = [p for z in zs for p in (on(-.014, z, .0018), on(.014, z, .0018))]
    mesh("placket", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(zs) - 1)], m)
    bt = flat("button", (226, 220, 206), .3)
    for i in range(6):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.0052, location=on(.0, 1.375 - i * .088, .003), scale=(1, .4, 1), segments=16, ring_count=8)
        bpy.context.object.data.materials.append(bt)
    # collar: a folded band round the neck with two points
    n, vs, fs = 40, [], []
    for i in range(n + 1):
        a = math.pi * (-.5 + .07) + 2 * math.pi * (1 - .07) * i / n
        c, s = math.cos(a), math.sin(a)
        f = min(i, n - i) / n
        pt = max(0, 1 - f * 9)
        rx, ry, up = .071, .071, .016 * (s + 1) * .5
        top = V((c * rx, s * ry + .002, 1.468 + up))
        mid = V((c * (rx + .009), s * (ry + .009) + .002, 1.465 + up))
        lowp = V((c * (rx + .030) + math.copysign(.020 * pt, c), s * (ry + .032) - .010 * pt, 1.424 - .040 * pt + up))
        vs += [V((c * (rx + .004), s * (ry + .006) + .002, 1.420)), top, mid, lowp]
    for i in range(n):
        for k in range(3):
            fs.append((i * 4 + k, i * 4 + k + 1, i * 4 + k + 5, i * 4 + k + 4))
    q = mesh("collar", vs, fs, m)
    so = q.modifiers.new("so", "SOLIDIFY")
    so.thickness = .002


def saree(w, col, blouse, seed, b, side):
    r = random.Random(seed)
    bl = body(w, True, .0032, .40, .82, False, .0085)
    cut(bl, lambda c: (math.hypot(c.x * .95, c.y + .012) > .098 or c.z < 1.365) and c.z < 1.46 and c.z > 1.10)
    bl.data.materials.append(cloth_mat("blouse", blouse, "plain", seed + 1))
    so = bl.modifiers.new("so", "SOLIDIFY")
    so.thickness, so.offset = .0018, 1
    m = cloth_mat("saree", col, "saree", seed)
    wr = body(w, True, .007, 0.0, .80, False, .010)
    cut(wr, lambda c: c.z < 1.12 + .05 * side * c.x / .15)
    wr.data.materials.append(cloth_mat("wrap", col, "plain", seed))
    bv = BVHTree.FromObject(b, bpy.context.evaluated_depsgraph_get())
    torso = body(w, True, .004, .16, .80, False, .010)          # the cloth follows the trunk, not the arms
    bv = BVHTree.FromObject(torso, bpy.context.evaluated_depsgraph_get())
    bpy.data.objects.remove(torso)
    # the drape runs from one hip across the chest and over the other shoulder, in pleats
    path = sm([(-side * .150, -.07, .93), (-side * .085, -.13, 1.07), (side * .005, -.14, 1.21), (side * .075, -.12, 1.33), (side * .108 * w, -.045, 1.425), (side * .112 * w, .03, 1.440), (side * .110 * w, .10, 1.36), (side * .10 * w, .13, 1.15)], 16)
    wid = sm([(.27, 0, 0), (.25, 0, 0), (.225, 0, 0), (.185, 0, 0), (.115, 0, 0), (.110, 0, 0), (.14, 0, 0), (.20, 0, 0)], 16)
    nu, vs, uv, fs = 130, [], [], []
    ph = [r.uniform(0, 6.28) for _ in range(6)]
    for j, p in enumerate(path):
        d = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
        q = bv.find_nearest(p)
        nrm = q[1] if q[0] else V((0, -1, 0))
        ac = d.cross(nrm).normalized()
        t = j / (len(path) - 1)
        for i in range(nu + 1):
            u = i / nu
            s = p + ac * (u - .5) * wid[j].x * side
            h = bv.find_nearest(s)
            if not h[0]:
                h = (s, nrm)
            o = h[0] + h[1] * .010
            far = (s - h[0]).length                       # past the edge of the body the cloth hangs free
            if far > .05:
                o = h[0].lerp(s, min(1, (far - .05) / .10) * .55) + h[1] * .010
            tight = max(0, 1 - abs(t - .60) / .34)
            x = u * 7 + .30 * math.sin(t * 5 + ph[0]) + .14 * math.sin(u * 9 + t * 7 + ph[1])
            pl = abs((x % 1) - .5) * 2
            amp = .0035 + .0085 * tight
            big = .006 * (1 - tight) * math.sin(u * 6.5 - t * 9 + ph[2]) + .004 * (1 - tight) * math.sin(u * 14 + t * 16 + ph[3])
            vs.append(o + h[1] * (amp * (pl ** .7) + big + .003))
            uv.append((u, t))
    for j in range(len(path) - 1):
        for i in range(nu):
            a = j * (nu + 1) + i
            fs.append((a, a + 1, a + nu + 2, a + nu + 1))
    o = mesh("drape", vs, fs, m, uv)
    s = o.modifiers.new("s", "SMOOTH")
    s.iterations, s.factor = 3, .5
    so = o.modifiers.new("so", "SOLIDIFY")
    so.thickness, so.offset = .0012, 1


def head(p, sk):
    """Only colours and rough forms: this part is always pixelated."""
    hz = P.HEAD
    def ball(loc, sc, m, seg=40):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=loc, scale=sc, segments=seg, ring_count=seg // 2)
        o = bpy.context.object
        o.data.materials.append(m)
        for q in o.data.polygons:
            q.use_smooth = True
        return o
    hair, dark = flat("hair", p["hair"], .5), flat("dark", (30, 20, 18), .4)
    obs = [ball((0, 0, hz), (.072 * p["jaw"], .090, .112), sk), ball((0, .022, hz + .030), (.082, .094, .104 * p["top"]), hair), ball((0, -.092, hz - .012), (.013, .018, .022), sk, 20)]
    if p["style"] == "bun":
        obs.append(ball((0, .115, hz + .035), (.050, .045, .050), hair))
        for s in (-1, 1):
            obs.append(ball((s * .070, .005, hz - .005), (.020, .055, .070), hair))
    for s in (-1, 1):
        obs += [ball((s * .030, -.079, hz + .012), (.016, .010, .009), dark, 16), ball((s * .031, -.080, hz + .036), (.022, .010, .006), hair, 16), ball((s * .074, .004, hz - .004), (.010, .018, .030), sk, 16)]
        if p.get("specs"):
            bpy.ops.mesh.primitive_torus_add(location=(s * .033, -.094, hz + .010), rotation=(math.pi / 2, 0, 0), major_radius=.027, minor_radius=.0035)
            obs.append(bpy.context.object)
            obs[-1].data.materials.append(dark)
    obs.append(ball((0, -.082, hz - .052), (.026, .012, .009), flat("lip", (150, 60, 58), .4), 16))
    if p.get("tash"):
        obs.append(ball((0, -.086, hz - .036), (.036, .012, .009), dark, 16))
    if p.get("bindi"):
        obs.append(ball((0, -.088, hz + .048), (.010, .006, .010), flat("bindi", (200, 16, 30), .4), 16))
    return obs


def shoot(who, k, out, W, H, spp):
    c = P.choice(who, k)
    p = P.WHO[who]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fem = p["style"] == "bun"
    b = body(p["w"], fem, 0.0, None, .80, True)
    sk = skin("skin", p["skin"])
    b.data.materials.append(sk)
    if fem:
        saree(p["w"], c["cloth"], c["blouse"], c["seed"], b, c["side"])
    else:
        shirt(p["w"], c["cloth"], c["kind"], c["seed"], b)
    if fem:                                                 # a thin gold chain
        n = 60
        bv = BVHTree.FromObject(b, bpy.context.evaluated_depsgraph_get())
        pts = []
        for i in range(n + 1):
            a = math.pi * i / n
            s = V((math.cos(a) * .070, -.10, 1.455 - .085 * math.sin(a)))
            h = bv.ray_cast(V((s.x, -.5, s.z)), V((0, 1, 0)))
            pts.append((h[0] if h[0] else s) + V((0, -.0045, 0)))
        v, f = limb(pts, [.0017] * len(pts))
        mesh("chain", v, f, flat("gold", (232, 176, 84), .25, 1.0))
    hd = head(p, sk)
    piv = V((0, 0, 1.47))
    R = Matrix.Translation(piv) @ Matrix.Rotation(c["tilt"], 4, "Y") @ Matrix.Rotation(c["nod"], 4, "Z") @ Matrix.Translation(-piv)
    for o in hd:
        o.matrix_world = R @ o.matrix_basis
    T = Matrix.Rotation(c["yaw"], 4, "Z") @ Matrix.Rotation(c["lean"], 4, "Y")
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.matrix_world = T @ o.matrix_world
    cam = F.camera(P.cam(c)[0], P.cam(c)[1], P.LENS, (0, -.08, 1.45), P.STOP)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 24
    pan = F.MAN["hdri"].get(c["pano"])
    F.world(c["pano"], 1.0, c["turn"], (.55, .62, .70), 1.0)
    F.setup_render(W, H, spp, 0.0, "AgX - Base Contrast")
    if pan:                                                 # expose for the person, like a phone camera would
        import numpy as np
        im = bpy.data.images.load(pan, check_existing=True)
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        m = px.reshape(-1, 4)[:, :3].clip(0, 8).mean()
        bpy.context.scene.view_settings.exposure = max(-3.5, min(4, math.log2(.62 / m)))
    F.area((c["key"] * 1.2, -1.3, 2.3), (0, 0, 1.4), .7, (9 if not pan else 6 / 2 ** bpy.context.scene.view_settings.exposure), (1, .93, .84))
    bpy.context.scene.render.filepath = os.path.abspath(os.path.join(out, f"{who}{k}.png"))
    bpy.ops.render.render(write_still=True)
    print("shot", who, k, c["pano"], round(bpy.context.scene.view_settings.exposure, 2), flush=True)


if __name__ == "__main__":
    a = sys.argv
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    man = os.environ.get("FOOD_ASSETS", "")
    if os.path.exists(man):
        F.MAN.update(json.load(open(man)))
    W, H = (int(x) for x in opt("--size", "900x1200").split("x"))
    todo = [(w, k) for w in P.WHO for k in range(len(P.CLOTHS[w]))]
    if "--only" in a:
        todo = [(q.split(":")[0], int(q.split(":")[1])) for q in opt("--only", "").split(",")]
    os.makedirs(a[1], exist_ok=True)
    for w, k in todo[int(opt("--shard", 0))::int(opt("--of", 1))]:
        shoot(w, k, a[1], W, H, int(opt("--spp", 96)))
