"""Photoreal set-dressing helpers: HDRI sky, CC0 PBR materials, displaced terrain,
instanced grass, trees with leaf cards, fog volume, AgX grading. Zero cost."""
import json
import math
import os
import random

import bpy
from mathutils import Vector

MAN = {}


def load_manifest(path):
    MAN.update(json.load(open(path)))
    os.environ.setdefault("MPFB_DATA", MAN.get("mpfb", ""))
    return MAN


def hdri_world(role, strength=1.0, rot=0.0, tint=(1, 1, 1)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w_" + role)
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    path = MAN.get("hdri", {}).get(role)
    if path and os.path.exists(path):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(path)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, rot)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (*tint, 1)
        nt.links.new(env.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.4, 0.45, 0.55, 1)
    bg.inputs["Strength"].default_value = strength
    return w


def pbr(name, role, scale=4.0, tint=None, bump=1.0, rough_add=0.0, fallback=(0.4, 0.35, 0.3), box=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    maps = MAN.get("tex", {}).get(role, {})
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object" if box else "UV"], mp.inputs["Vector"])

    def img(key, colour):
        p = maps.get(key)
        if not p or not os.path.exists(p):
            return None
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(p, check_existing=True)
        if not colour:
            t.image.colorspace_settings.name = "Non-Color"
        if box:
            t.projection = "BOX"
            t.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    d = img("diff", True)
    if d:
        if tint:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*tint, 1)
            nt.links.new(d.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        else:
            nt.links.new(d.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*fallback, 1)
    r = img("rough", False)
    if r is None:
        arm = img("arm", False)
        if arm:
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(arm.outputs["Color"], sep.inputs["Color"])
            r = sep
            rout = sep.outputs[1]
    else:
        rout = r.outputs["Color"]
    if r is not None:
        if rough_add:
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = "ADD"
            add.use_clamp = True
            add.inputs[1].default_value = rough_add
            nt.links.new(rout, add.inputs[0])
            rout = add.outputs[0]
        nt.links.new(rout, b.inputs["Roughness"])
    n = img("nor", False)
    if n:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = bump
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def terrain(size=200, mat=None, height=0.6, scale=0.06, sub=7, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=2 ** sub, y_subdivisions=2 ** sub, size=size, location=loc)
    o = bpy.context.object
    tex = bpy.data.textures.new("terr", "CLOUDS")
    tex.noise_scale = 1.0 / max(scale, 1e-3) / size * 4
    md = o.modifiers.new("disp", "DISPLACE")
    md.texture = tex
    md.texture_coords = "GLOBAL"
    md.strength = height
    md.mid_level = 0.5
    if mat:
        o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def grass_clump(name="grass_clump", col=(0.16, 0.18, 0.06), dry=0.4):
    """One clump of tapered blades; instanced thousands of times."""
    verts, faces = [], []
    rnd = random.Random(7)
    for k in range(9):
        a = rnd.uniform(0, math.tau)
        h = rnd.uniform(0.18, 0.42)
        lean = rnd.uniform(0.05, 0.2)
        w = 0.012
        base = len(verts)
        dx, dy = math.cos(a), math.sin(a)
        ox, oy = rnd.uniform(-0.04, 0.04), rnd.uniform(-0.04, 0.04)
        for s in range(4):
            t = s / 3
            ww = w * (1 - t * 0.9)
            cx, cy = ox + dx * lean * t * t, oy + dy * lean * t * t
            verts += [(cx - dy * ww, cy + dx * ww, h * t), (cx + dy * ww, cy - dx * ww, h * t)]
        for s in range(3):
            i = base + s * 2
            faces.append((i, i + 1, i + 3, i + 2))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    m = bpy.data.materials.new(name + "_m")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*col, 1)
    ramp.color_ramp.elements[1].color = (0.42, 0.36, 0.16, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[0].position = 1 - dry
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.0
    if "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.15
    me.materials.append(m)
    o.location = (0, 0, -500)
    return o


def scatter(surface, obj, count, size=1.0, size_rand=0.5, seed=1, name="scatter", vgroup=None):
    """Instance obj over surface with a hair particle system (instancing)."""
    ps = surface.modifiers.new(name, "PARTICLE_SYSTEM")
    s = ps.particle_system.settings
    s.type = "HAIR"
    s.count = count
    s.hair_length = 1.0
    s.render_type = "OBJECT"
    s.instance_object = obj
    s.particle_size = size
    s.size_random = size_rand
    s.use_rotations = True
    s.rotation_mode = "OB_Z"
    s.phase_factor_random = 2.0
    s.use_advanced_hair = True
    s.use_emit_random = True
    s.use_even_distribution = True
    ps.particle_system.seed = seed
    if vgroup:
        ps.particle_system.vertex_group_density = vgroup
    obj.hide_render = False
    return ps


def leaf_card(name="leaf", col=(0.12, 0.2, 0.05)):
    bpy.ops.mesh.primitive_plane_add(size=0.18, location=(0, 0, -600))
    o = bpy.context.object
    o.name = name
    m = bpy.data.materials.new(name + "_m")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*col, 1)
    ramp.color_ramp.elements[1].color = (0.25, 0.3, 0.07, 1)
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    # heart-shaped peepal leaf via alpha mask
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.6, 1.1, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    mp.inputs["Location"].default_value = (0, 0, 0)
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.02
    nt.links.new(grad.outputs["Fac"], gt.inputs[0])
    nt.links.new(gt.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.45
    if "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.25
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    o.data.materials.append(m)
    return o


def tree(loc, height=9.0, trunk_r=0.55, canopy=6.0, leaves=6000, bark="bark", seed=3, lean=0.0, roots=False):
    """Trunk + branches (bark PBR) and a canopy volume filled with instanced leaf cards."""
    rnd = random.Random(seed)
    loc = Vector(loc)
    parts = []
    bm = pbr("bark_" + str(seed), bark, scale=0.7, fallback=(0.25, 0.2, 0.15), box=True)
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=trunk_r, radius2=trunk_r * 0.45, depth=height * 0.62,
                                    location=loc + Vector((0, 0, height * 0.31 - 0.3)))
    t = bpy.context.object
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=trunk_r * 1.6, radius2=trunk_r * 0.95, depth=1.2,
                                    location=loc + Vector((0, 0, 0.35)))
    fl = bpy.context.object
    fsd = fl.modifiers.new("s", "SUBSURF")
    fsd.levels = fsd.render_levels = 2
    fdd = fl.modifiers.new("d", "DISPLACE")
    ftx = bpy.data.textures.new("flare", "CLOUDS")
    ftx.noise_scale = 0.4
    fdd.texture, fdd.strength = ftx, 0.25
    parts.append(fl)
    t.rotation_euler = (lean, 0, 0)
    tex = bpy.data.textures.new("bark_d", "CLOUDS")
    tex.noise_scale = 0.25
    md = t.modifiers.new("sub", "SUBSURF")
    md.levels = md.render_levels = 2
    dd = t.modifiers.new("d", "DISPLACE")
    dd.texture = tex
    dd.strength = 0.08
    t.data.materials.append(bm)
    fl.data.materials.append(bm)
    parts.append(t)
    for k in range(7):
        a = k / 7 * math.tau + rnd.uniform(-0.3, 0.3)
        z = height * rnd.uniform(0.45, 0.62)
        L = canopy * rnd.uniform(0.45, 0.7)
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=trunk_r * 0.3, radius2=0.04, depth=L,
                                        location=loc + Vector((math.cos(a) * L * 0.35, math.sin(a) * L * 0.35,
                                                               z + L * 0.25)))
        br = bpy.context.object
        br.rotation_euler = (0, math.radians(rnd.uniform(45, 65)), a)
        br.data.materials.append(bm)
        parts.append(br)
    if roots:      # peepal: buttress roots at the base and hanging aerial roots
        for k in range(7):
            a = k / 7 * math.tau + rnd.uniform(-0.2, 0.2)
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=trunk_r * 0.5, radius2=0.03, depth=trunk_r * 2.2,
                                            location=loc + Vector((math.cos(a) * trunk_r * 0.8, math.sin(a) * trunk_r * 0.8, 0.55)))
            r = bpy.context.object
            r.rotation_euler = (0, math.radians(60), a)
            r.scale = (1, 0.32, 1)
            r.data.materials.append(bm)
            parts.append(r)
        for k in range(0):
            a = rnd.uniform(0, math.tau)
            d = rnd.uniform(1.5, canopy * 0.8)
            top = height * rnd.uniform(0.55, 0.7)
            ln = rnd.uniform(2.0, top - 0.3)
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=rnd.uniform(0.012, 0.03), depth=ln,
                                                location=loc + Vector((math.cos(a) * d, math.sin(a) * d, top - ln / 2)))
            ar = bpy.context.object
            ar.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), 0)
            ar.data.materials.append(bm)
            parts.append(ar)
    # canopy emitter: a lumpy ellipsoid that sheds leaf cards on its surface
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=canopy * 0.6,
                                          location=loc + Vector((0, 0, height * 0.78)))
    cn = bpy.context.object
    cn.scale = (1.0, 1.0, 0.62)
    tx = bpy.data.textures.new("cn", "CLOUDS")
    tx.noise_scale = 1.2
    d2 = cn.modifiers.new("d", "DISPLACE")
    d2.texture = tx
    d2.strength = canopy * 0.35
    bpy.context.view_layer.objects.active = cn
    bpy.ops.object.modifier_apply(modifier="d")
    leaf = leaf_card("leaf_%d" % seed)
    ps = scatter(cn, leaf, leaves, size=1.0, size_rand=0.5, seed=seed, name="leaves")
    st = ps.particle_system.settings
    st.rotation_mode = "NOR"
    st.rotation_factor_random = 0.9
    st.use_emit_random = True
    st.emit_from = "VOLUME"
    st.distribution = "RAND"
    cn.show_instancer_for_render = False
    return parts + [cn]


def fog_box(center, size, density=0.02, color=(0.85, 0.82, 0.78), anisotropy=0.4, falloff=0.0):
    bpy.ops.mesh.primitive_cube_add(location=center)
    o = bpy.context.object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    m = bpy.data.materials.new("fog")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    vs = nt.nodes.new("ShaderNodeVolumePrincipled")
    vs.inputs["Density"].default_value = density
    vs.inputs["Color"].default_value = (*color, 1)
    vs.inputs["Anisotropy"].default_value = anisotropy
    if falloff:          # height fog: dense near the ground, thinning upward, with soft noise wisps
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "SUBTRACT"
        pw.inputs[0].default_value = 1.0
        nt.links.new(sep.outputs["Z"], pw.inputs[1])
        pw2 = nt.nodes.new("ShaderNodeMath")
        pw2.operation = "POWER"
        pw2.inputs[1].default_value = falloff
        nt.links.new(pw.outputs[0], pw2.inputs[0])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 6
        nt.links.new(tc.outputs["Generated"], nz.inputs["Vector"])
        mu = nt.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        nt.links.new(pw2.outputs[0], mu.inputs[0])
        nt.links.new(nz.outputs["Fac"], mu.inputs[1])
        mu2 = nt.nodes.new("ShaderNodeMath")
        mu2.operation = "MULTIPLY"
        mu2.inputs[1].default_value = density * 2.2
        nt.links.new(mu.outputs[0], mu2.inputs[0])
        nt.links.new(mu2.outputs[0], vs.inputs["Density"])
    nt.links.new(vs.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    o.data.materials.append(m)
    return o


def look(scene, exposure=0.0, contrast="Medium High Contrast", res=(720, 1280), samples=32):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - " + contrast
    except Exception:
        pass
    scene.view_settings.exposure = exposure
    e = scene.eevee
    for attr, val in (("use_shadows", True), ("use_raytracing", True), ("volumetric_tile_size", "4"),
                      ("volumetric_samples", 48), ("volumetric_end", 250.0), ("use_volumetric_shadows", True),
                      ("shadow_ray_count", 2), ("use_gtao", True), ("gtao_distance", 0.6), ("shadow_pool_size", "1024")):
        try:
            setattr(e, attr, val)
        except Exception:
            pass
    scene.render.film_transparent = False


def sun(rot, energy=4.0, color=(1, 0.9, 0.78), angle=1.5):
    bpy.ops.object.light_add(type="SUN", rotation=rot)
    s = bpy.context.object
    s.data.energy = energy
    s.data.color = color
    s.data.angle = math.radians(angle)
    return s


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=35, dof=None, fstop=2.8):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.object
    aim(c, target)
    c.data.lens = lens
    if dof:
        c.data.dof.use_dof = True
        c.data.dof.focus_distance = dof
        c.data.dof.aperture_fstop = fstop
    bpy.context.scene.camera = c
    return c
