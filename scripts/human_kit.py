"""Realistic rigged humans for the reels, zero cost.

Uses only the CC0 data files of MakeHuman/MPFB2 (base mesh, macro targets,
rig and skin weights; see LICENSE.ASSETS.md in that repo) and builds the
human with our own bpy code: shape from macro targets, a game-engine
skeleton with the MakeHuman weights, a subsurface skin shader, eyes, hair,
and period clothing (dhoti, uttariya, saree, jewellery, crown, peacock
feather) cut from the body itself so it deforms with the rig.

Set MPFB_DATA to the mpfb2 'src/mpfb/data' folder (the workflow downloads it).
"""
import gzip
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

DATA = os.environ.get("MPFB_DATA", "/tmp/mh_dl/x/mpfb2-master/src/mpfb/data")
_BASE = {}


def _conv(x, y, z):
    return Vector((x * 0.1, -z * 0.1, y * 0.1))


def load_base():
    """Parse base.obj once: vertices, body faces, and the joint helper groups."""
    if _BASE:
        return _BASE
    verts, faces, groups = [], [], {}
    g = None
    with open(os.path.join(DATA, "3dobjs", "base.obj")) as fh:
        for line in fh:
            if line.startswith("v "):
                x, y, z = map(float, line.split()[1:4])
                verts.append((x, y, z))
            elif line.startswith("g "):
                g = line.split()[1].strip()
            elif line.startswith("f "):
                idx = [int(p.split("/")[0]) - 1 for p in line.split()[1:]]
                if g == "body":
                    faces.append(idx)
                elif g and g.startswith("joint-"):
                    groups.setdefault(g, set()).update(idx)
    _BASE.update(verts=verts, faces=faces, groups=groups)
    return _BASE


_TGT = {}


def _target(name):
    if name in _TGT:
        return _TGT[name]
    _TGT[name] = _target_load(name)
    return _TGT[name]


def _target_load(name):
    path = os.path.join(DATA, "targets", name)
    out = []
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            i, dx, dy, dz = line.split()[:4]
            out.append((int(i), float(dx), float(dy), float(dz)))
    return out


def shaped(gender="male", age="young", muscle="averagemuscle", weight="averageweight", race=(0.45, 0.35, 0.2),
           soft=0.0):
    """Vertex positions for a body: universal macro target plus a race mix
    (caucasian, asian, african) weighted for a South Asian look."""
    base = load_base()["verts"]
    co = [list(v) for v in base]
    mix = [(f"macrodetails/universal-{gender}-{age}-{muscle}-{weight}.target.gz", 1.0)]
    for r, w in zip(("caucasian", "asian", "african"), race):
        mix.append((f"macrodetails/{r}-{gender}-{age}.target.gz", w))
    if soft and gender == "male":
        mix[0] = (mix[0][0], 1.0 - soft)
        mix.append((f"macrodetails/universal-female-{age}-{muscle}-{weight}.target.gz", soft))
    for name, w in mix:
        try:
            for i, dx, dy, dz in _target(name):
                co[i][0] += dx * w
                co[i][1] += dy * w
                co[i][2] += dz * w
        except FileNotFoundError:
            pass
    return [_conv(*c) for c in co]


# ── materials ─────────────────────────────────────────────────────────────

def skin_mat(name, tone, rough=0.5, sss=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 90.0
    n.inputs["Detail"].default_value = 10
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    # slight colour variation (blotches) and pores
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (tone[0] * 1.0 + 0.012, tone[1] * 0.85, tone[2] * 0.8, 1)
    ramp.color_ramp.elements[1].color = (*[min(1, c * 1.1) for c in tone], 1)
    nt.links.new(n2.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    for key, val in (("Subsurface Weight", sss), ("Subsurface Scale", 0.02)):
        if key in b.inputs:
            b.inputs[key].default_value = val
    if "Subsurface Radius" in b.inputs:
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.25)
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough - 0.08
    rr.inputs["To Max"].default_value = rough + 0.1
    nt.links.new(n.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def cloth_mat(name, col, sheen=0.0, rough=0.75, pattern=None):
    """Woven cotton/silk: weave bump, roughness variation, optional gold border band."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 160.0
    wv.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 12
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[c * 0.72 for c in col], 1)
    ramp.color_ramp.elements[1].color = (*col, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    if pattern == "border":                      # gold zari band near the hem
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        band = nt.nodes.new("ShaderNodeValToRGB")
        band.color_ramp.interpolation = "CONSTANT"
        band.color_ramp.elements[0].color = (0.8, 0.55, 0.12, 1)
        band.color_ramp.elements[1].position = 0.08
        band.color_ramp.elements[1].color = (0, 0, 0, 0)
        e = band.color_ramp.elements.new(0.12)
        e.color = (0, 0, 0, 0)
        nt.links.new(sep.outputs["Z"], band.inputs["Fac"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(band.outputs["Alpha"], mix.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        nt.links.new(band.outputs["Color"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        nt.links.new(band.outputs["Alpha"], b.inputs["Metallic"])
    else:
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.003
    nt.links.new(wv.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def hair_mat():
    m = bpy.data.materials.new("hair")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 520
    wv.inputs["Distortion"].default_value = 6
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.008, 0.006, 0.005, 1)
    ramp.color_ramp.elements[1].color = (0.05, 0.035, 0.025, 1)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.32
    if "Anisotropic" in b.inputs:
        b.inputs["Anisotropic"].default_value = 0.6
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.3
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.4
    nt.links.new(wv.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def gold_mat():
    """Worn gold: roughness varies with a fine noise, slight hammered bump."""
    m = bpy.data.materials.new("goldj")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.78, 0.55, 0.24, 1)
    b.inputs["Metallic"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 180
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.28
    mr.inputs["To Max"].default_value = 0.5
    nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = 90
    try:
        vo.feature = "DISTANCE_TO_EDGE"
    except Exception:
        pass
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    ad = nt.nodes.new("ShaderNodeMath")
    ad.operation = "MULTIPLY_ADD"
    ad.inputs[1].default_value = 0.3
    nt.links.new(n.outputs["Fac"], ad.inputs[0])
    nt.links.new(vo.outputs["Distance"], ad.inputs[2])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(ad.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def simple_mat(name, col, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ── the human ─────────────────────────────────────────────────────────────

SKIN_TONES = {"krishna": (0.05, 0.08, 0.19), "wheat": (0.52, 0.33, 0.21), "brown": (0.38, 0.22, 0.13),
              "fair": (0.62, 0.42, 0.30), "dark": (0.22, 0.12, 0.07)}


class Human:
    """A rigged realistic human. Pose with .pose(name, k). Root is the armature."""

    def __init__(self, name, loc=(0, 0, 0), rot_z=0.0, gender="male", age="young", muscle="averagemuscle",
                 weight="averageweight", skin="wheat", outfit="dhoti", cloth=(0.85, 0.8, 0.7),
                 cloth2=(0.9, 0.55, 0.1), crown=False, feather=False, flute=False, jewels=False, beard=False,
                 hair="long", scale=1.0, subdiv=1, mats=None, blindfold=False, armour=False, top=None,
                 krishna_look=False):
        mats = mats if mats is not None else {}
        self.name = name
        B = load_base()
        co = shaped(gender, age, muscle, weight, soft=0.22 if krishna_look else 0.0)
        ground = min(v.z for v in co)
        co = [v - Vector((0, 0, ground)) for v in co]
        self.co = co
        me = bpy.data.meshes.new(name + "_body")
        me.from_pydata([tuple(v) for v in co], [], B["faces"])
        me.update()
        body = bpy.data.objects.new(name + "_body", me)
        bpy.context.collection.objects.link(body)
        for p in me.polygons:
            p.use_smooth = True
        key = f"skin_{skin}"
        if key not in mats:
            mats[key] = skin_mat(key, SKIN_TONES.get(skin, skin))
        me.materials.append(mats[key])
        self.mats = mats
        # skeleton
        arm = bpy.data.armatures.new(name + "_rig")
        rig = bpy.data.objects.new(name, arm)
        bpy.context.collection.objects.link(rig)
        self.rig = rig
        if "R" not in _BASE:
            _BASE["R"] = json.load(open(os.path.join(DATA, "rigs", "standard", "rig.game_engine.json")))
            _BASE["W"] = json.load(open(os.path.join(DATA, "rigs", "standard", "weights.game_engine.json")))["weights"]
        R, W = _BASE["R"], _BASE["W"]
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")

        def pos(spec):
            if spec["strategy"] == "CUBE" and spec.get("cube_name") in B["groups"]:
                ids = B["groups"][spec["cube_name"]]
            elif spec.get("vertex_indices"):
                ids = spec["vertex_indices"]
            else:
                return Vector(spec.get("default_position", (0, 0, 0)))
            s = Vector()
            for i in ids:
                s += co[i]
            return s / len(ids)

        ebs = {}
        for bn, spec in R.items():
            eb = arm.edit_bones.new(bn)
            eb.head = pos(spec["head"])
            eb.tail = pos(spec["tail"])
            if (eb.tail - eb.head).length < 1e-4:
                eb.tail = eb.head + Vector((0, 0, 0.05))
            eb.roll = spec.get("roll", 0)
            ebs[bn] = eb
        for bn, spec in R.items():
            if spec.get("parent"):
                ebs[bn].parent = ebs[spec["parent"]]
        bpy.ops.object.mode_set(mode="OBJECT")
        dom = {}
        for bn, ws in W.items():
            vg = body.vertex_groups.new(name=bn)
            for i, w in ws:
                vg.add([i], w, "REPLACE")
                if w > dom.get(i, ("", 0))[1]:
                    dom[i] = (bn, w)
        self.dom = {i: b for i, (b, _) in dom.items()}
        self.joint = {g: sum((co[i] for i in ids), Vector()) / len(ids) for g, ids in B["groups"].items()}
        # clothing cut from the body (shares weights, so it deforms with the rig)
        self.parts = [body]
        z = lambda g: self.joint[g].z
        waist, knee, ankle = z("joint-pelvis") + 0.12, z("joint-l-knee"), z("joint-l-ankle")
        shoulder = z("joint-l-shoulder")
        if outfit == "saree":
            self._skirt(body, f"{name}_skirt", cloth, waist, ankle + 0.015, flare=0.1)
        if outfit == "dhoti":
            self._skirt(body, f"{name}_dhoti", cloth, waist + 0.02, ankle + 0.17, flare=0.08, pleat=0.07)
            bpy.ops.mesh.primitive_torus_add(location=(0, self.joint["joint-pelvis"].y, waist + 0.01),
                                             major_radius=0.16, minor_radius=0.022, major_segments=40, minor_segments=8)
            sash = bpy.context.object
            sash.scale = (1.0, 0.72, 1.0)
            sash.data.materials.append(cloth_mat(f"{name}_sash", cloth2, sheen=0.5, pattern=None))
            self._attach(sash, "pelvis")
        if outfit == "dhoti_legs":
            lo = ankle + 0.12
            flare = 0.04
            self._cloth(body, f"{name}_lower", cloth, lambda v: lo < v.z < waist + 0.03,
                        lambda v: 0.012 + flare * max(0, (waist - v.z) / (waist - lo)) ** 1.5,
                        pattern="border", sheen=0.4 if outfit == "dhoti" else 0.2)
        if outfit == "saree":
            self._cloth(body, f"{name}_blouse", cloth2, lambda v: waist + 0.1 < v.z < shoulder + 0.06,
                        lambda v: 0.012, keep_arms=True)
        # uttariya / pallu: a clean cloth ribbon looping from the left shoulder across the chest
        # to the right hip and around the back, shrink-wrapped onto the body
        if outfit in ("dhoti", "saree", "dhoti_legs"):
            a = self.joint["joint-l-shoulder"] + Vector((-0.02, 0, 0.06))
            b_ = self.joint["joint-r-upper-leg"] + Vector((0.0, 0, 0.1 if outfit == "dhoti" else 0.04))
            self._ribbon(body, f"{name}_uttariya", a, b_, 0.2 if outfit == "saree" else 0.11,
                         cloth if outfit == "saree" else cloth2)
        if top is not None:
            self._cloth(body, f"{name}_top", top, lambda v: waist - 0.02 < v.z < shoulder + 0.04,
                        lambda v: 0.012, sheen=0.4, keep_arms=False)
        if armour:
            brz = mats.setdefault("bronze", simple_mat("bronze", (0.55, 0.36, 0.16), 0.35, metal=1.0))
            self._cloth(body, f"{name}_kavach", None, lambda v: waist + 0.04 < v.z < shoulder - 0.02,
                        lambda v: 0.016, mat=brz)
        # hair: scalp shell, plus a bun or long hair at the back
        top = self.joint["joint-head"] if "joint-head" in self.joint else co[0]
        hz = max(v.z for v in co)
        if hair:
            hm = mats.get("hair") or hair_mat()
            mats["hair"] = hm
            self._cloth(body, f"{name}_hair", None,
                        lambda v: (v.z > hz - 0.035) or (v.z > hz - 0.085 and v.y > -0.06) or
                        (v.z > hz - 0.13 and v.y > -0.01) or (v.z > hz - 0.24 and v.y > 0.035),
                        lambda v: 0.014, mat=hm)
            if hair == "long" and gender == "male" and not krishna_look:
                hc = self.joint.get("joint-head", Vector((0, 0, hz - 0.1)))
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.08, location=(0, hc.y + 0.09, hz - 0.2), segments=20,
                                                     ring_count=10)
                lh = bpy.context.object
                lh.scale = (1.1, 0.45, 1.5)
                lh.data.materials.append(hm)
                self._attach(lh, "head")
        if hair and gender == "female":
            hm = mats["hair"]
            hc = self.joint.get("joint-head", Vector((0, 0, hz - 0.1)))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.105, location=(0, hc.y + 0.035, hz - 0.1), segments=24,
                                                 ring_count=12)
            hb = bpy.context.object
            hb.scale = (1.0, 0.9, 1.05)
            for p_ in hb.data.polygons:
                p_.use_smooth = True
            sdh = hb.modifiers.new("s", "SUBSURF")
            sdh.levels = sdh.render_levels = 2
            hb.data.materials.append(hm)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, location=(0, hc.y + 0.13, hz - 0.17), segments=16,
                                                 ring_count=8)
            bun = bpy.context.object
            bun.data.materials.append(hm)
            for o in (hb, bun):
                self._attach(o, "head")
        if blindfold:
            e = self.joint.get("joint-l-eye", Vector((0.03, -0.08, hz - 0.12)))
            hc = Vector((0, e.y + 0.075, e.z + 0.005))
            self._ribbon(body, f"{name}_blindfold", hc + Vector((0.2, 0, 0)), hc - Vector((0.2, 0, 0)), 0.045,
                         (0.7, 0.62, 0.5), horizontal=True, offset=0.018)
        # eyes
        em_w = mats.setdefault("eyewhite", simple_mat("eyewhite", (0.85, 0.83, 0.8), 0.15))
        em_i = mats.setdefault("iris", simple_mat("iris", (0.05, 0.03, 0.02), 0.1))
        for side in ("l", "r"):
            c = self.joint.get(f"joint-{side}-eye")
            if c is None:
                continue
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0115, location=c, segments=16, ring_count=8)
            e = bpy.context.object
            e.data.materials.append(em_w)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0062, location=c + Vector((0, -0.0085, 0)), segments=12,
                                                 ring_count=6)
            i_ = bpy.context.object
            i_.data.materials.append(em_i)
            for o in (e, i_):
                self._attach(o, "head")
        gold = mats.setdefault("goldj", gold_mat())
        neck = self.joint.get("joint-neck", self.joint["joint-l-shoulder"])
        if False:
            bpy.ops.mesh.primitive_torus_add(location=(0, neck.y - 0.025, shoulder - 0.05), major_radius=0.105,
                                             minor_radius=0.007, major_segments=40, minor_segments=8)
            nk = bpy.context.object
            nk.rotation_euler = (math.radians(-32), 0, 0)
            nk.scale = (1.0, 0.85, 1.0)
            nk.data.materials.append(gold)
            self._attach(nk, "spine_03")
        if crown:
            cy0 = self.joint.get("joint-head", Vector((0, 0, 0))).y + 0.012
            parts = []
            prof = [(0.094, -0.04), (0.097, -0.025), (0.09, -0.005), (0.083, 0.02), (0.088, 0.035), (0.072, 0.06),
                    (0.05, 0.09), (0.056, 0.105), (0.035, 0.13), (0.018, 0.16), (0.006, 0.19), (0.0, 0.205)]
            ring = 48
            cv, cf = [], []
            for (r, z) in prof:
                for k in range(ring):
                    a = k / ring * math.tau
                    cv.append((r * math.cos(a), cy0 + r * math.sin(a), hz + z))
            for i in range(len(prof) - 1):
                for k in range(ring):
                    a_, b_ = i * ring + k, i * ring + (k + 1) % ring
                    cf.append((a_, b_, b_ + ring, a_ + ring))
            cm = bpy.data.meshes.new(name + "_mukut")
            cm.from_pydata(cv, [], cf)
            for p_ in cm.polygons:
                p_.use_smooth = True
            mk = bpy.data.objects.new(name + "_mukut", cm)
            bpy.context.collection.objects.link(mk)
            sm = mk.modifiers.new("sub", "SUBSURF")
            sm.levels = sm.render_levels = 1
            so = mk.modifiers.new("sol", "SOLIDIFY")
            so.thickness = 0.003
            parts = [mk]
            for k in range(9):                       # petals around the top band, tallest at the front
                a = -math.pi / 2 + (k - 4) * 0.42
                tall = 0.03 + 0.03 * (1 - abs(k - 4) / 4)
                bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.022, radius2=0.0, depth=tall,
                                                location=(math.cos(a) * 0.086, cy0 + math.sin(a) * 0.086,
                                                          hz + 0.035 + tall / 2))
                pt = bpy.context.object
                pt.scale = (1, 0.35, 1)
                pt.rotation_euler = (0, 0, a + math.pi / 2)
                parts.append(pt)
            gem = mats.setdefault("gem", simple_mat("gem", (0.35, 0.01, 0.03), 0.05))
            for k in range(5):
                a = -math.pi / 2 + (k - 2) * 0.5
                bpy.ops.mesh.primitive_ico_sphere_add(radius=0.009 + 0.004 * (k == 2), subdivisions=2,
                                                      location=(math.cos(a) * 0.097, cy0 + math.sin(a) * 0.097, hz - 0.035))
                g_ = bpy.context.object
                g_.data.materials.append(gem)
                self._attach(g_, "head")
            for o in parts:
                o.data.materials.append(gold)
                b = o.modifiers.new("bev", "BEVEL")
                b.width, b.segments = 0.002, 2
                self._attach(o, "head")
        if feather:
            self._feather(Vector((0.03, self.joint.get("joint-head", Vector()).y + 0.05, hz + 0.16)))
        if flute:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=0.42, location=self.joint["joint-r-hand"],
                                                rotation=(0, math.pi / 2, 0))
            fl = bpy.context.object
            fl.data.materials.append(mats.setdefault("bamboo", cloth_mat("bamboo", (0.45, 0.3, 0.12), rough=0.5)))
            self._attach(fl, "hand_r")
        if krishna_look:
            self._krishna_adornments(hz, waist, shoulder)
        # skin everything to the rig
        for o in self.parts:
            if o.type == "MESH" and o.vertex_groups:
                o.parent = rig
                md = o.modifiers.new("arm", "ARMATURE")
                md.object = rig
                if subdiv and o is body:
                    sd = o.modifiers.new("sub", "SUBSURF")
                    sd.levels = sd.render_levels = subdiv
        if beard:
            bm_ = mats.setdefault("beard", simple_mat("beard", (0.6, 0.58, 0.55), 0.6))
            self._cloth(body, f"{name}_beard", None,
                        lambda v: hz - 0.22 < v.z < hz - 0.12 and v.y < -0.03 and abs(v.x) < 0.065,
                        lambda v: 0.012, mat=bm_)
            o = self.parts[-1]
            o.parent = rig
            md = o.modifiers.new("arm", "ARMATURE")
            md.object = rig
        rig.location = loc
        rig.rotation_euler = (0, 0, rot_z)
        rig.scale = (scale,) * 3
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
        self.pose("relaxed")

    def _attach(self, o, bone):
        o.parent = self.rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        pb = self.rig.data.bones[bone]
        o.matrix_parent_inverse = (Matrix.Translation(pb.tail_local) @ pb.matrix_local.to_3x3().to_4x4()).inverted()

    def _cloth(self, body, name, col, select, offset, pattern=None, sheen=0.0, mat=None, keep_arms=False):
        me = body.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        arms = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "clavicle")
        okv = {v.index for v in bm.verts if select(v.co) and (keep_arms or not self.dom.get(v.index, "").startswith(arms))}
        drop = [f for f in bm.faces if not all(v.index in okv for v in f.verts)]
        bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * offset(v.co)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        me.materials.clear()
        if mat is None:
            key = f"cloth_{name}"
            mat = cloth_mat(key, col, sheen=sheen, pattern=pattern)
        me.materials.append(mat)
        if len(me.polygons):
            sol = o.modifiers.new("sol", "SOLIDIFY")
            sol.thickness = 0.004
        self.parts.append(o)
        return o

    def _krishna_adornments(self, hz, waist, shoulder):
        """From the Bhagavata: locks of dark hair over the cheeks (10.23.22), makara earrings and Kaustubha
        gem (11.30.28-32), forest-flower Vaijayanti garland (10.21.5), belt, armlets and bangles (10.3.9-10).
        Tilak is temple-art tradition."""
        mats, name = self.mats, self.name
        gold = mats.setdefault("goldj", gold_mat())
        hm = mats.get("hair") or hair_mat()
        mats["hair"] = hm
        J = self.joint
        rnd = random.Random(7)
        head_c = J.get("joint-head", Vector((0, 0, hz - 0.1)))
        # hanging locks: curved, tapered strands from the scalp edge to the shoulders
        for k in range(200):
            a = math.radians(-36 + 252 * (k % 100) / 99 + rnd.uniform(-1.5, 1.5))   # cheeks round the back
            r0 = 0.09
            base = Vector((math.cos(a) * r0 * 0.95, head_c.y + 0.02 + math.sin(a) * r0 * 0.85,
                           hz - 0.05 - rnd.uniform(0, 0.06)))
            out = Vector((math.cos(a), math.sin(a) * 0.9, 0)).normalized()
            tang = out.cross(Vector((0, 0, 1))).normalized()
            L = rnd.uniform(0.18, 0.3) * (0.75 if math.sin(a) < -0.3 else 1.0)
            ph = rnd.uniform(0, 6.28)
            cu = bpy.data.curves.new(f"{name}_lock{k}", "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth = rnd.uniform(0.0035, 0.0055)
            cu.bevel_resolution = 1
            sp = cu.splines.new("POLY")
            n = 10
            sp.points.add(n - 1)
            for i in range(n):
                t = i / (n - 1)
                curl = (0.01 + 0.006 * t) * t
                p = (base + out * (0.006 + 0.022 * t) + Vector((0, 0, -L * t)) +
                     tang * curl * math.sin(t * 11 + ph) + out * curl * math.cos(t * 11 + ph))
                sp.points[i].co = (*p, 1)
                sp.points[i].radius = 1.0 - 0.8 * t
            o = bpy.data.objects.new(f"{name}_lock{k}", cu)
            bpy.context.collection.objects.link(o)
            cu.materials.append(hm)
            self._attach(o, "head")
        # makara (shark-shaped) earrings
        for side in ("l", "r"):
            eye = J.get(f"joint-{side}-eye")
            if eye is None:
                continue
            ear = Vector((eye.x * 2.3, head_c.y + 0.01, eye.z - 0.045))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.014, location=ear, segments=12, ring_count=8)
            e = bpy.context.object
            e.scale = (0.5, 1.6, 1.0)
            e.rotation_euler = (math.radians(30), 0, 0)
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.009, depth=0.022,
                                            location=ear + Vector((0, 0.02, -0.004)), rotation=(math.radians(-80), 0, 0))
            tail = bpy.context.object
            for o in (e, tail):
                o.data.materials.append(gold)
                self._attach(o, "head")
        # Kaustubha gem with a bead necklace, and the tilak
        neck = J.get("joint-neck", J["joint-l-shoulder"])
        chest_y = min(v.y for v in self.co if abs(v.z - (shoulder - 0.12)) < 0.02 and abs(v.x) < 0.03)
        gem_m = mats.setdefault("kaustubha", simple_mat("kaustubha", (0.55, 0.03, 0.06), 0.02))
        for k in range(25):
            t = k / 24
            ang = math.pi * (0.15 + 0.7 * t)
            p = Vector((math.cos(ang) * 0.1, chest_y - 0.005 - 0.03 * math.sin(ang) ** 4,
                        shoulder - 0.02 - 0.1 * math.sin(ang) ** 2))
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.0042, subdivisions=2, location=p)
            bd = bpy.context.object
            bd.data.materials.append(gold)
            self._attach(bd, "spine_03")
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.016, subdivisions=3, location=(0, chest_y - 0.035, shoulder - 0.125))
        g = bpy.context.object
        g.scale = (1, 0.6, 1.2)
        g.data.materials.append(gem_m)
        self._attach(g, "spine_03")
        # Vaijayanti: a long garland of forest flowers and leaves from the neck to the knees
        fl_m = mats.setdefault("flowers", simple_mat("flowers", (0.55, 0.08, 0.12), 0.55))
        lf_m = mats.setdefault("leafg", simple_mat("leafg", (0.05, 0.16, 0.04), 0.5))
        knee = J["joint-l-knee"].z
        for k in range(60):
            t = k / 59
            side = 1 if t < 0.5 else -1
            u = t * 2 if t < 0.5 else (1 - t) * 2
            z = shoulder + 0.01 - (shoulder - knee - 0.05) * (u ** 1.2)
            band = [v for v in self.co if abs(v.z - z) < 0.025 and abs(v.x) < 0.2] or self.co
            fy = min(v.y for v in band) - 0.008
            x = side * (0.11 * (1 - u) + 0.03)
            p = Vector((x, fy, z))
            if k % 3 == 0:
                bpy.ops.mesh.primitive_plane_add(size=0.02, location=p, rotation=(math.radians(80), 0, rnd.uniform(0, 6)))
                lf = bpy.context.object
                lf.data.materials.append(lf_m)
                self._attach(lf, "spine_02" if z > waist else "pelvis")
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0075, location=p, segments=10, ring_count=6)
            fo = bpy.context.object
            fo.scale = (1, 0.7, 1)
            fo.data.materials.append(fl_m if k % 2 else mats.setdefault("flowers2", simple_mat("flowers2", (0.85, 0.5, 0.08), 0.55)))
            self._attach(fo, "spine_02" if z > waist else "pelvis")
        # gold belt, armlets and bangles
        bpy.ops.mesh.primitive_torus_add(location=(0, J["joint-pelvis"].y, waist - 0.02), major_radius=0.165,
                                         minor_radius=0.012, major_segments=40, minor_segments=8)
        belt = bpy.context.object
        belt.scale = (1, 0.72, 1)
        belt.data.materials.append(gold)
        self._attach(belt, "pelvis")
        for bone, jn in (("upperarm_l", "joint-l-elbow"), ("upperarm_r", "joint-r-elbow"),
                         ("lowerarm_l", "joint-l-hand"), ("lowerarm_r", "joint-r-hand")):
            if jn not in J:
                continue
            sh_ = J[jn.replace("elbow", "shoulder")] if bone.startswith("upper") else J[jn.replace("hand", "elbow")]
            tip = J[jn]
            c = (tip * 0.55 + sh_ * 0.45) if bone.startswith("upper") else (tip * 0.9 + sh_ * 0.1)
            ax = (tip - sh_).normalized()
            bpy.ops.mesh.primitive_torus_add(location=c, major_radius=0.046 if bone.startswith("upper") else 0.036,
                                             minor_radius=0.005, major_segments=24, minor_segments=6)
            ar = bpy.context.object
            ar.rotation_euler = ax.to_track_quat("Z", "Y").to_euler()
            ar.data.materials.append(gold)
            self._attach(ar, bone)
        # tilak: a slim U of sandal paste with a red line, on the forehead (art tradition)
        e = J.get("joint-l-eye")
        if e is not None:
            fy = min(v.y for v in self.co if abs(v.z - (e.z + 0.045)) < 0.01 and abs(v.x) < 0.01)
            tk = mats.setdefault("tilak", simple_mat("tilak", (0.95, 0.85, 0.6), 0.6))
            rd = mats.setdefault("tilakred", simple_mat("tilakred", (0.7, 0.03, 0.03), 0.5))
            for x, m_, w in ((-0.0045, tk, 0.0015), (0.0045, tk, 0.0015), (0.0, rd, 0.0012)):
                bpy.ops.mesh.primitive_cube_add(location=(x, fy + 0.001, e.z + 0.038))
                t_ = bpy.context.object
                t_.scale = (w, 0.0012, 0.013)
                t_.data.materials.append(m_)
                self._attach(t_, "head")

    def _skirt(self, body, name, col, top, bottom, flare=0.08, rings=16, seg=56, pleat=0.0):
        """A wrap skirt (saree/lehenga) around the hips, flaring to the hem, skinned by
        copying weights from the nearest body surface."""
        legs = [v for i, v in enumerate(self.co) if bottom < v.z < top and
                not self.dom.get(i, "").startswith(("upperarm", "lowerarm", "hand", "thumb", "index",
                                                    "middle", "ring", "pinky"))]
        cy = sum(v.y for v in legs) / max(1, len(legs))
        verts, faces = [], []
        for r in range(rings):
            t = r / (rings - 1)
            z = top + (bottom - top) * t
            band = [v for v in legs if abs(v.z - z) < 0.03] or legs
            rx = max(abs(v.x) for v in band) + 0.02 + flare * t ** 1.3
            ry = max(abs(v.y - cy) for v in band) + 0.03 + flare * 0.8 * t ** 1.3
            for k in range(seg):
                a = 2 * math.pi * k / seg
                wob = 1 + (0.02 + 0.03 * t) * math.sin(a * 11 + t * 3 + math.sin(a * 3) * 2)        # folds
                front = math.exp(-((a - 0.5 * math.pi) % (2 * math.pi) - math.pi) ** 2 / 0.08)   # -Y = front
                wob += pleat * front * (0.6 + 0.4 * math.sin(a * 60)) * (0.3 + t)                # front pleats (kaccha)
                verts.append((rx * math.cos(a) * wob, cy + ry * math.sin(a) * wob, z))
        for r in range(rings - 1):
            for k in range(seg):
                a, b = r * seg + k, r * seg + (k + 1) % seg
                faces.append((a, b, b + seg, a + seg))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        for p in me.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        me.materials.append(cloth_mat(f"cloth_{name}", col, sheen=0.3, pattern="border"))
        for vg in body.vertex_groups:
            o.vertex_groups.new(name=vg.name)
        dt = o.modifiers.new("dt", "DATA_TRANSFER")
        dt.object = body
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.datalayout_transfer(modifier="dt")
        bpy.ops.object.modifier_apply(modifier="dt")
        wr = bpy.data.textures.new(name + "_wr", "CLOUDS")
        wr.noise_scale = 0.06
        wr.noise_depth = 3
        dm = o.modifiers.new("wrinkle", "DISPLACE")
        dm.texture = wr
        dm.texture_coords = "LOCAL"
        dm.strength = 0.018
        sol = o.modifiers.new("sol", "SOLIDIFY")
        sol.thickness = 0.004
        self.parts.append(o)
        if pleat:     # the pleated front fall of a dhoti: a narrow fan of folds hanging from the waist
            fv, ff = [], []
            cols, rws = 14, 12
            for r in range(rws):
                t = r / (rws - 1)
                z = top - 0.02 + (bottom - top + 0.02) * t
                band = [v for v in legs if abs(v.z - z) < 0.03] or legs
                fy = min(v.y for v in band) - 0.035 - 0.05 * t
                w = 0.07 + 0.05 * t
                for c in range(cols):
                    u = c / (cols - 1) - 0.5
                    fv.append((u * w * 2, fy - 0.012 * (c % 2) * (0.4 + t), z))
            for r in range(rws - 1):
                for c in range(cols - 1):
                    a_ = r * cols + c
                    ff.append((a_, a_ + 1, a_ + cols + 1, a_ + cols))
            pm = bpy.data.meshes.new(name + "_pleats")
            pm.from_pydata(fv, [], ff)
            for p in pm.polygons:
                p.use_smooth = True
            po = bpy.data.objects.new(name + "_pleats", pm)
            bpy.context.collection.objects.link(po)
            pm.materials.append(me.materials[0])
            for vg in body.vertex_groups:
                po.vertex_groups.new(name=vg.name)
            dt2 = po.modifiers.new("dt", "DATA_TRANSFER")
            dt2.object = body
            dt2.use_vert_data = True
            dt2.data_types_verts = {"VGROUP_WEIGHTS"}
            dt2.vert_mapping = "POLYINTERP_NEAREST"
            bpy.context.view_layer.objects.active = po
            bpy.ops.object.datalayout_transfer(modifier="dt")
            bpy.ops.object.modifier_apply(modifier="dt")
            s2 = po.modifiers.new("sol", "SOLIDIFY")
            s2.thickness = 0.004
            self.parts.append(po)
        return o

    def _ribbon(self, body, name, a, b, width, col, seg=96, horizontal=False, offset=0.014):
        u = (b - a)
        L = u.length
        u.normalize()
        y = Vector((0, 1, 0))
        n = u.cross(y).normalized()
        c = (a + b) / 2
        if horizontal:
            n = Vector((0, 0, 1))
        verts, faces = [], []
        rows = 4
        for i in range(seg):
            t = i / seg * math.tau
            p = c + u * math.cos(t) * L * 0.55 + y * math.sin(t) * (0.12 if horizontal else 0.25)
            for r in range(rows):
                verts.append(tuple(p + n * (r / (rows - 1) - 0.5) * width))
        for i in range(seg):
            j = (i + 1) % seg
            for r in range(rows - 1):
                faces.append((i * rows + r, j * rows + r, j * rows + r + 1, i * rows + r + 1))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        for p in me.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        me.materials.append(cloth_mat(f"cloth_{name}", col, sheen=0.9, rough=0.45, pattern="border"))
        sw = o.modifiers.new("sw", "SHRINKWRAP")
        sw.target = body
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.wrap_mode = "OUTSIDE_SURFACE"
        sw.offset = offset
        for vg in body.vertex_groups:
            o.vertex_groups.new(name=vg.name)
        dt = o.modifiers.new("dt", "DATA_TRANSFER")
        dt.object = body
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.datalayout_transfer(modifier="dt")
        bpy.ops.object.modifier_apply(modifier="sw")
        bpy.ops.object.modifier_apply(modifier="dt")
        sd = o.modifiers.new("sub", "SUBSURF")
        sd.levels = sd.render_levels = 1
        fx = bpy.data.textures.new(name + "_fold", "CLOUDS")
        fx.noise_scale = 0.03
        fd = o.modifiers.new("fold", "DISPLACE")
        fd.texture, fd.strength, fd.texture_coords = fx, 0.006, "LOCAL"
        sol = o.modifiers.new("sol", "SOLIDIFY")
        sol.thickness = 0.003
        self.parts.append(o)
        return o

    def _feather(self, at):
        """Peacock feather: tapered vane with an eye made of concentric colour rings."""
        m = self.mats.get("feather")
        if m is None:
            m = bpy.data.materials.new("feather")
            m.use_nodes = True
            nt = m.node_tree
            b = nt.nodes["Principled BSDF"]
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Location"].default_value = (0, 0, -0.07)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            grad = nt.nodes.new("ShaderNodeTexGradient")
            grad.gradient_type = "SPHERICAL"
            mp2 = nt.nodes.new("ShaderNodeMapping")
            mp2.inputs["Scale"].default_value = (22, 22, 14)
            nt.links.new(mp.outputs["Vector"], mp2.inputs["Vector"])
            nt.links.new(mp2.outputs["Vector"], grad.inputs["Vector"])
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            el = ramp.color_ramp.elements
            el[0].color = (0.02, 0.1, 0.06, 1)
            el[1].position = 1.0
            el[1].color = (0.02, 0.02, 0.15, 1)
            for pos_, col in ((0.55, (0.02, 0.05, 0.25)), (0.72, (0.0, 0.35, 0.32)), (0.83, (0.55, 0.4, 0.05)),
                              (0.93, (0.05, 0.25, 0.08))):
                e = el.new(pos_)
                e.color = (*col, 1)
            nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.3
            b.inputs["Metallic"].default_value = 0.35
            # feather outline: ellipse alpha with ragged barbs
            g2 = nt.nodes.new("ShaderNodeTexGradient")
            g2.gradient_type = "SPHERICAL"
            mp3 = nt.nodes.new("ShaderNodeMapping")
            mp3.inputs["Scale"].default_value = (2.0, 2.0, 1)
            nt.links.new(tc.outputs["UV"], mp3.inputs["Vector"])
            mp3.inputs["Location"].default_value = (-1.0, -1.0, 0)
            nt.links.new(mp3.outputs["Vector"], g2.inputs["Vector"])
            nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 40
            nt.links.new(tc.outputs["UV"], nz.inputs["Vector"])
            ad = nt.nodes.new("ShaderNodeMath")
            ad.operation = "MULTIPLY_ADD"
            ad.inputs[1].default_value = 0.15
            nt.links.new(nz.outputs["Fac"], ad.inputs[0])
            nt.links.new(g2.outputs["Fac"], ad.inputs[2])
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.12
            nt.links.new(ad.outputs[0], gt.inputs[0])
            nt.links.new(gt.outputs[0], b.inputs["Alpha"])
            mp.inputs["Location"].default_value = (0, 0, 0)
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
            mp.inputs["Location"].default_value = (-0.5, -0.72, 0)
            mp2.inputs["Scale"].default_value = (7, 4, 1)
            try:
                m.surface_render_method = "DITHERED"
            except Exception:
                pass
            self.mats["feather"] = m
        bpy.ops.mesh.primitive_plane_add(size=1, location=at)
        f = bpy.context.object
        f.scale = (0.03, 0.1, 1)
        f.rotation_euler = (math.radians(90), math.radians(-10), math.radians(15))
        f.data.materials.append(m)
        self._attach(f, "head")

    # Rotations in degrees about world axes, applied on top of the A-pose rest.
    # Character faces -Y. -X tilts a limb forward; +Y lowers the left arm, -Y the right.
    POSES = {
        "relaxed": {"upperarm_l": (0, 32, 0), "upperarm_r": (0, -32, 0), "lowerarm_l": (-8, 0, 0),
                    "lowerarm_r": (-8, 0, 0)},
        "pray": {"upperarm_l": (-15, 30, -10), "upperarm_r": (-15, -30, 10), "lowerarm_l": (-40, 0, -60),
                 "lowerarm_r": (-40, 0, 60)},
        "teach": {"upperarm_l": (0, 32, 0), "upperarm_r": (-55, -5, 20), "lowerarm_r": (-50, 0, 30)},
        "raise_r": {"upperarm_l": (0, 32, 0), "upperarm_r": (-20, 70, 0), "lowerarm_r": (-10, 0, 0)},
        "point_r": {"upperarm_l": (0, 32, 0), "upperarm_r": (-75, -10, 10)},
        "raise_up_r": {"upperarm_l": (0, 32, 0), "upperarm_r": (0, 128, 0), "lowerarm_r": (0, 8, 0)},
        "both_up": {"upperarm_l": (0, -125, 0), "upperarm_r": (0, 125, 0), "lowerarm_l": (0, 25, 0),
                    "lowerarm_r": (0, -25, 0)},
        "reach": {"upperarm_l": (-115, 15, 0), "upperarm_r": (-115, -15, 0)},
        "fight": {"upperarm_l": (-60, 10, -20), "upperarm_r": (-40, 40, 10), "lowerarm_l": (-40, 0, -30),
                  "lowerarm_r": (-50, 0, 30)},
        "flute": {"upperarm_l": (-35, 10, -25), "upperarm_r": (-30, -20, 10), "lowerarm_l": (-55, 0, -60),
                  "lowerarm_r": (-50, 0, 40)},
        "reins": {"upperarm_l": (-40, 25, -15), "upperarm_r": (-40, -25, 15), "lowerarm_l": (-45, 0, -20),
                  "lowerarm_r": (-45, 0, 20)},
        "kneel": {"thigh_l": (-12, 0, 3), "thigh_r": (-12, 0, -3), "calf_l": (98, 0, 0), "calf_r": (98, 0, 0),
                  "upperarm_l": (-25, 28, -15), "upperarm_r": (-25, -28, 15), "lowerarm_l": (-55, 0, -55),
                  "lowerarm_r": (-55, 0, 55)},
        "sit": {"thigh_l": (-85, 0, 6), "thigh_r": (-85, 0, -6), "calf_l": (85, 0, 0), "calf_r": (85, 0, 0)},
        "rest": {"thigh_l": (-75, 0, 10), "thigh_r": (-60, 0, -15), "calf_l": (70, 0, 0), "calf_r": (20, 0, 0),
                 "spine_01": (-10, 0, 0), "upperarm_l": (-50, 15, -40), "upperarm_r": (-45, -10, 30),
                 "lowerarm_l": (-60, 0, -80), "lowerarm_r": (-60, 0, 60)},
        "bow": {"upperarm_l": (-85, -60, 0), "upperarm_r": (-80, 30, 30), "lowerarm_r": (0, 0, 100)},
    }

    CURL = {"pray": 8, "teach": 12, "point_r": 20, "fight": 70, "reins": 65, "flute": 30}

    def pose(self, name, k=1.0, extra=None):
        rig = self.rig
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        spec = dict(self.POSES.get(name, {}))
        if "relaxed" != name:
            for bn, v in self.POSES["relaxed"].items():
                spec.setdefault(bn, tuple(x * (1 - k) for x in v) if False else v)
        if extra:
            spec.update(extra)
        for bn, (rx, ry, rz) in spec.items():
            if bn not in rig.pose.bones:
                continue
            kk = k if bn in self.POSES.get(name, {}) else 1.0
            pb = rig.pose.bones[bn]
            rest = rig.data.bones[bn].matrix_local.to_3x3()
            Rw = Euler((math.radians(rx * kk), math.radians(ry * kk), math.radians(rz * kk)), "XYZ").to_matrix()
            pb.matrix_basis = (rest.inverted() @ Rw @ rest).to_4x4()
        curl = math.radians(self.CURL.get(name, 28))
        for pb in rig.pose.bones:
            n = pb.name
            if n.startswith(("index", "middle", "ring", "pinky")):
                seg = int(n.split("_")[1])
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (curl * (0.8 + 0.25 * seg) * (1.15 if n.startswith(("ring", "pinky")) else 1), 0, 0)
            elif n.startswith("thumb"):
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (curl * 0.4, 0, 0)


def bake_static(h, name):
    """Freeze a posed human into one mesh (for instanced crowds and armies)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    objs = []
    for o in h.parts + [c for c in h.rig.children if c not in h.parts]:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(o.matrix_world)
        objs.append(me)
    bm = bmesh.new()
    mats = []
    for me in objs:
        offs = len(mats)
        mats += list(me.materials)
        tmp = bmesh.new()
        tmp.from_mesh(me)
        for f in tmp.faces:
            f.material_index += offs
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    o = bpy.data.objects.new(name, out)
    bpy.context.collection.objects.link(o)
    return o
