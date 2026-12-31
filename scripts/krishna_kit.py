"""Building blocks for the Shri Krishna 3D reel (Blender bpy, zero cost):
materials, primitives, simple low-poly people with posable arms, and props.
Imported by blender_krishna.py."""
import math
import random

import bmesh
import bpy
from mathutils import Vector


def setattr_safe(obj, name, value):
    try:
        setattr(obj, name, value)
    except Exception:
        pass


# ── materials ─────────────────────────────────────────────────────────────

def _bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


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


def noisy(name, c1, c2, rough=0.85, bump=0.35, scale=1.0):
    """Two-tone noise colour + bump in object space (stone, earth, thatch)."""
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
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = scale * 8
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    nt.links.new(n2.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    return m


def water(name, deep, rough=0.06):
    """Water: dark glossy surface with animated ripples (set the 'W' value per frame)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*deep, 1)
    b.inputs["Roughness"].default_value = rough
    setattr_safe(b.inputs.get("Specular IOR Level"), "default_value", 0.8)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = "4D"
    n.inputs["Scale"].default_value = 0.6
    n.inputs["Detail"].default_value = 6
    n.name = "ripple"
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


# ── primitives ────────────────────────────────────────────────────────────

def _finish(o, name, m, bevel=0.0, smooth=False):
    o.name = name
    if bevel:
        mod = o.modifiers.new("bev", "BEVEL")
        mod.width, mod.segments = bevel, 2
        mod.limit_method = "ANGLE"
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    if m:
        o.data.materials.append(m)
    return o


def box(name, loc, size, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, m, bevel)


def cyl(name, loc, r, depth, m, rot=(0, 0, 0), verts=16, r2=None, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=depth, vertices=verts, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(location=loc, radius1=r, radius2=r2, depth=depth, vertices=verts,
                                        rotation=rot)
    return _finish(bpy.context.object, name, m, bevel, smooth=True)


def sphere(name, loc, r, m, scale=(1, 1, 1), seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=seg, ring_count=max(6, seg // 2))
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, m, smooth=True)


def torus(name, loc, R, r, m, rot=(0, 0, 0), major=24, minor=8):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=R, minor_radius=r, rotation=rot,
                                     major_segments=major, minor_segments=minor)
    return _finish(bpy.context.object, name, m, smooth=True)


def plane(name, loc, size, m):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc)
    return _finish(bpy.context.object, name, m)


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    return o


def instance(src, name, loc, rot=(0, 0, 0), scale=1.0, parent=None):
    o = bpy.data.objects.new(name, src.data)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale
    if parent:
        o.parent = parent
    return o


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def polygon_slab(name, pts, z0, z1, m):
    """Extruded flat polygon (used for the map of India)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z0)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    return o


# ── people ────────────────────────────────────────────────────────────────

SKIN = (0.55, 0.36, 0.24)
KRISHNA_SKIN = (0.10, 0.22, 0.55)


import human_kit as _hk  # noqa: E402

_REAL_POSE = {"idle": "relaxed", "up_R": "raise_up_r", "both_up": "both_up", "point_R": "point_r", "fight": "fight",
              "bow": "bow", "pray": "pray", "teach": "teach", "flute": "flute", "reach": "reach", "down": "relaxed"}


class Person:
    """Realistic person (MakeHuman CC0 body, own rig and costume code) behind the old Person interface.
    .root is the armature object; .pose(kind, k) maps the old pose names."""

    def __init__(self, M, name, loc, rot_z=0.0, skin=SKIN, cloth=(0.8, 0.8, 0.78), top=None, kind="dhoti",
                 crown=False, feather=False, flute=False, blindfold=False, scale=1.0, hair=True, beard=False,
                 sitting=False, armour=False, subdiv=1):
        female = kind == "saree"
        child = scale < 0.7
        sk = "krishna" if tuple(skin) == tuple(KRISHNA_SKIN) else tuple(skin)
        mats = M.setdefault("_human_mats", {})
        outfit = "saree" if female else ("dhoti_legs" if sitting else "dhoti")
        self.h = _hk.Human(name, loc=tuple(loc), rot_z=rot_z, gender="female" if female else "male",
                           age="child" if child else ("old" if beard else "young"), skin=sk, outfit=outfit,
                           cloth=tuple(cloth), cloth2=tuple(top) if (top and female) else (0.82, 0.68, 0.35),
                           top=tuple(top) if (top and not female) else None, crown=crown, feather=feather,
                           flute=flute, jewels=crown, beard=beard, hair="long" if hair else None,
                           scale=1.0 if child else scale, subdiv=subdiv, mats=mats, blindfold=blindfold,
                           armour=armour)
        self.root = self.h.rig
        self.sitting = sitting
        if sitting:
            self.root.location.z -= 0.42
        self.arms = {}
        for side, bone in (("L", "hand_l"), ("R", "hand_r")):
            e = bpy.data.objects.new(f"{name}_hand{side}", None)
            bpy.context.collection.objects.link(e)
            self.h._attach(e, bone)
            self.arms[side] = e
        self.pose("idle")

    def pose(self, kind, k=1.0):
        extra = {b: v for b, v in _hk.Human.POSES["sit"].items()} if self.sitting else None
        self.h.pose(_REAL_POSE.get(kind, "relaxed"), k, extra=extra)


def crowd_mesh(M, name, cloth, skin=SKIN, kind="dhoti", spear=False, shield=False):
    """A realistic figure baked to one static mesh: an instance source for crowds and armies."""
    p = Person(M, name + "_p", (0, 0, 0), cloth=cloth, skin=skin, kind=kind, subdiv=0, armour=spear)
    baked = _hk.bake_static(p.h, name)
    dm = baked.modifiers.new("dec", "DECIMATE")
    dm.ratio = 0.12
    bpy.context.view_layer.objects.active = baked
    bpy.ops.object.modifier_apply(modifier="dec")
    objs = [baked]
    for o in list(p.h.parts) + list(p.root.children):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass
    bpy.data.objects.remove(p.root, do_unlink=True)
    wood = M.setdefault("_spearwood", flat("spearwood", (0.3, 0.22, 0.14), 0.6))
    if spear:
        objs.append(cyl(name + "_spear", (0.32, -0.12, 1.3), 0.015, 2.6, wood))
    if shield:
        objs.append(cyl(name + "_shield", (-0.32, -0.2, 1.15), 0.3, 0.05, M.setdefault(
            "_shieldm", flat("shieldm", (0.32, 0.22, 0.13), 0.45, metal=0.3)), rot=(math.pi / 2, 0, 0)))
    src = join(objs, name) if len(objs) > 1 else objs[0]
    src.location = (0, 0, -100)
    return src


class OldPerson:
    """Low-poly stylised person: dhoti or saree, torso, head, posable arms.
    Root empty moves/turns the whole figure; arm pivots raise the arms."""

    def __init__(self, M, name, loc, rot_z=0.0, skin=SKIN, cloth=(0.8, 0.8, 0.78), top=None, kind="dhoti",
                 crown=False, feather=False, flute=False, blindfold=False, scale=1.0, hair=True, beard=False):
        mk = lambda n, c, **k: M.setdefault(f"{n}", flat(n, c, **k))
        skin_m = mk(f"skin{skin}", skin, rough=0.55)
        cloth_m = mk(f"cloth{cloth}", cloth, rough=0.8)
        top_m = mk(f"cloth{top}", top, rough=0.8) if top else skin_m
        self.root = empty(name, loc)
        self.root.rotation_euler = (0, 0, rot_z)
        self.root.scale = (scale,) * 3
        P = []
        if kind == "saree":
            P.append(cyl(name + "_skirt", (0, 0, 0.5), 0.3, 1.0, cloth_m, r2=0.17))
            P.append(cyl(name + "_pallu", (0.02, 0, 1.15), 0.2, 0.55, cloth_m, r2=0.16))
        else:
            P.append(cyl(name + "_dhoti", (0, 0, 0.5), 0.22, 1.0, cloth_m, r2=0.17))
            P.append(cyl(name + "_torso", (0, 0, 1.15), 0.17, 0.55, top_m, r2=0.19))
        P.append(sphere(name + "_shoulders", (0, 0, 1.38), 0.2, top_m if kind != "saree" else cloth_m,
                        scale=(1.15, 0.6, 0.35)))
        P.append(sphere(name + "_head", (0, 0, 1.6), 0.13, skin_m, scale=(0.92, 1, 1.08)))
        if hair:
            hm = mk("hair", (0.02, 0.015, 0.01), rough=0.7)
            P.append(sphere(name + "_hair", (0.0, 0.03, 1.66), 0.135, hm, scale=(0.95, 0.95, 0.75)))
        if beard:
            P.append(sphere(name + "_beard", (0, -0.08, 1.52), 0.1, mk("whitehair", (0.8, 0.78, 0.74)),
                            scale=(0.9, 0.7, 1.2)))
        if crown:
            gm = mk("gold", (0.9, 0.62, 0.2), rough=0.3, metal=1.0)
            P.append(cyl(name + "_crown", (0, 0, 1.82), 0.11, 0.24, gm, r2=0.05, verts=12))
            P.append(torus(name + "_crownband", (0, 0, 1.72), 0.12, 0.025, gm))
        if feather:
            fm = mk("feather", (0.02, 0.35, 0.3), rough=0.4, emit=(0.0, 0.5, 0.45), strength=1.5)
            em = mk("feathereye", (0.05, 0.1, 0.6), emit=(0.1, 0.3, 1.0), strength=3.0)
            P.append(sphere(name + "_feather", (0, 0.06, 2.02), 0.08, fm, scale=(0.6, 0.2, 1.6)))
            P.append(sphere(name + "_feye", (0, 0.04, 2.08), 0.03, em, scale=(1, 0.4, 1.2)))
        if blindfold:
            P.append(torus(name + "_blind", (0, 0, 1.62), 0.125, 0.03, mk("blindcloth", (0.6, 0.55, 0.45))))
        for p in P:
            p.parent = self.root
        self.arms = {}
        for side, sx in (("L", 1), ("R", -1)):
            piv = empty(f"{name}_arm{side}", (0.24 * sx, 0, 1.36), self.root)
            a = cyl(f"{name}_arm{side}_m", (0, 0, -0.3), 0.05, 0.6, top_m if kind == "saree" else skin_m)
            a.parent = piv
            h = sphere(f"{name}_hand{side}", (0, 0, -0.62), 0.055, skin_m)
            h.parent = piv
            self.arms[side] = piv
        if flute:
            fl = cyl(name + "_flute", (0.05, -0.12, -0.62), 0.02, 0.5,
                     mk("flutewood", (0.5, 0.3, 0.1)), rot=(0, math.pi / 2, 0))
            fl.parent = self.arms["R"]
        self.pose("idle")

    def pose(self, kind, k=1.0):
        """Arm poses. Rotation x swings the arm forward/up (negative = forward)."""
        L, R = self.arms["L"], self.arms["R"]
        POSES = {
            "idle": ((0, 0.12, 0), (0, -0.12, 0)),
            "up_R": ((0, 0.15, 0), (-math.pi * 0.98, 0, 0)),          # Govardhan finger
            "both_up": ((-math.pi * 0.95, -0.15, 0), (-math.pi * 0.95, 0.15, 0)),  # basket overhead
            "point_R": ((0, 0.12, 0), (-math.pi / 2, 0, 0)),
            "fight": ((-math.pi / 2.4, 0.4, 0), (-math.pi * 0.7, -0.2, 0)),
            "bow": ((-math.pi / 2, 0.3, 0), (-math.pi / 2, -0.6, 0)),
            "pray": ((-math.pi / 3, -0.5, 0), (-math.pi / 3, 0.5, 0)),
            "teach": ((0, 0.15, 0), (-math.pi * 0.6, 0, 0.3)),
            "flute": ((-math.pi / 2.2, -0.8, 0), (-math.pi / 2.2, 0.6, 0)),
            "reach": ((-math.pi * 0.8, 0, 0), (-math.pi * 0.85, 0, 0)),
            "down": ((0.4, 0.1, 0), (0.4, -0.1, 0)),
        }
        P = POSES[kind]
        cur = POSES["idle"]
        for piv, a, b in ((L, cur[0], P[0]), (R, cur[1], P[1])):
            piv.rotation_euler = tuple(x + (y - x) * k for x, y in zip(a, b))


def old_crowd_mesh(M, name, cloth, skin=SKIN, kind="dhoti", spear=False, shield=False):
    """One joined mesh of a standing figure, used as an instance source for crowds/armies."""
    p = OldPerson(M, name, (0, 0, -100), cloth=cloth, skin=skin, kind=kind)
    objs = [c for c in p.root.children_recursive if c.type == "MESH"]
    if spear:
        sp = cyl(name + "_spear", (-0.25, -0.1, 1.3), 0.02, 2.6, M.setdefault("wood", flat("wood", (0.3, 0.2, 0.1))))
        sp.location.z = -100 + 1.3
        objs.append(sp)
    if shield:
        sh = cyl(name + "_shield", (0.28, -0.12, -100 + 1.1), 0.25, 0.05,
                 M.setdefault("bronze", flat("bronze", (0.5, 0.32, 0.12), 0.35, metal=1.0)), rot=(math.pi / 2, 0, 0))
        objs.append(sh)
    # bake parenting into world space before joining
    bpy.context.view_layer.update()
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    j = join(objs, name)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for v in j.data.vertices:
        v.co.z += 100
    j.location = (0, 0, -200)
    return j


def rain(M, n=260, seed=3):
    m = M.setdefault("rain", flat("rain", (0.7, 0.75, 0.85), 0.2, emit=(0.6, 0.7, 0.9), strength=0.6))
    src = cyl("rain_src", (0, 0, -300), 0.006, 0.7, m, verts=4)
    src.visible_shadow = False
    rnd = random.Random(seed)
    drops = []
    for i in range(n):
        o = src if i == 0 else instance(src, f"rain{i}", (0, 0, -300))
        o.visible_shadow = False
        drops.append((o, (rnd.uniform(-1, 1), rnd.uniform(0.2, 1), rnd.uniform(0, 1))))
    return drops


def place_rain(drops, cam, t, on, lens):
    if not on:
        for o, _ in drops:
            o.location = (0, 0, -300)
        return
    m = cam.matrix_world
    tan = 36 / lens / 2
    for o, (u, d, ph) in drops:
        z = 1.5 + d * 9
        y = (1 - ((t * 2.2 + ph) % 1.0) * 2) * z * tan
        x = u * z * tan * 0.6
        o.location = m @ Vector((x, y, -z))
        o.rotation_euler = cam.rotation_euler
