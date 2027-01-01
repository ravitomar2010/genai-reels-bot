"""Hero close-up of Krishna to push realism: strand hair, brows and lashes (Cycles curves),
pore-level skin with subsurface, wet eyes, silk dhoti, 85mm shallow focus, warm side light.
usage: hero_test.py MANIFEST OUT.png [cycles|eevee] [W H SAMPLES]"""
import math
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, __file__.rsplit("/", 1)[0])
argv = sys.argv[1:]
MAN, OUT = argv[0], argv[1]
ENGINE = argv[2] if len(argv) > 2 else "cycles"
W, H, S = (int(argv[3]), int(argv[4]), int(argv[5])) if len(argv) > 5 else (720, 1280, 96)
bpy.ops.wm.read_factory_settings(use_empty=True)
import real_kit as rk  # noqa: E402

rk.load_manifest(MAN)
import human_kit as hk  # noqa: E402

sc = bpy.context.scene
M = {}
DYN = []
hero = ENGINE == "cycles"


def hero_skin(tone):
    """Layered skin: tone variation, pores and fine wrinkles in the bump, oily/matte roughness zones,
    random-walk subsurface with a warm red scatter radius."""
    m = bpy.data.materials.new("hero_skin")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    blot = nt.nodes.new("ShaderNodeTexNoise")
    blot.inputs["Scale"].default_value = 9
    blot.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], blot.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (tone[0] * 0.8 + 0.015, tone[1] * 0.8, tone[2] * 0.75, 1)
    ramp.color_ramp.elements[1].color = (tone[0] * 1.15 + 0.01, tone[1] * 1.1, tone[2] * 1.12, 1)
    nt.links.new(blot.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    pores = nt.nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 1400
    pores.feature = "DISTANCE_TO_EDGE" if hasattr(pores, "feature") else pores.feature
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"])
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 420
    fine.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
    mixh = nt.nodes.new("ShaderNodeMath")
    mixh.operation = "MULTIPLY_ADD"
    mixh.inputs[1].default_value = 0.35
    nt.links.new(fine.outputs["Fac"], mixh.inputs[0])
    nt.links.new(pores.outputs["Distance"], mixh.inputs[2])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.22
    bp.inputs["Distance"].default_value = 0.0006
    nt.links.new(mixh.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.32
    rr.inputs["To Max"].default_value = 0.55
    nt.links.new(blot.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    for k, v in (("Subsurface Weight", 0.35), ("Subsurface Scale", 0.012), ("Specular IOR Level", 0.45),
                 ("Coat Weight", 0.05), ("Coat Roughness", 0.3)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if "Subsurface Radius" in b.inputs:
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.28)
    try:
        b.subsurface_method = "RANDOM_WALK_SKIN"
    except Exception:
        pass
    return m


def strands(body, name, select, count, length, align, children=40, col=(0.012, 0.009, 0.007), thick=0.00018,
            clump=0.4, rough=0.02, kink=0.0, dynamics=False):
    """Cycles hair curves grown from a vertex group."""
    vg = body.vertex_groups.new(name=name + "_vg")
    ids = [v.index for v in body.data.vertices if select(v.co)]
    vg.add(ids, 1.0, "REPLACE")
    ps = body.modifiers.new(name, "PARTICLE_SYSTEM")
    st = ps.particle_system.settings
    st.type = "HAIR"
    st.count = count
    st.hair_length = length
    st.hair_step = 6
    st.use_advanced_hair = True
    st.normal_factor = align[0]
    st.object_align_factor = align[1]
    st.child_type = "INTERPOLATED"
    st.child_percent = min(children, 20)
    st.rendered_child_count = children
    st.clump_factor = clump
    st.roughness_1 = rough
    st.roughness_endpoint = rough * 0.5
    if kink:
        st.kink = "WAVE"
        st.kink_amplitude = kink
        st.kink_frequency = 3
    st.root_radius, st.tip_radius = thick, 0.0
    st.radius_scale = 1.0
    ps.particle_system.vertex_group_density = vg.name
    if dynamics:
        ps.particle_system.use_hair_dynamics = True
        cs = ps.particle_system.cloth.settings
        cs.quality = 4
        cs.pin_stiffness = 2.0
        cs.bending_stiffness = 0.6
        cs.mass = 0.3
        DYN.append(ps)
    hm = bpy.data.materials.new(name + "_m")
    hm.use_nodes = True
    nt = hm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "COLOR"
    hb.inputs["Color"].default_value = (*col, 1)
    hb.inputs["Roughness"].default_value = 0.35
    nt.links.new(hb.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    body.data.materials.append(hm)
    st.material = len(body.data.materials)
    # move the hair system before the armature so it follows the pose
    bpy.context.view_layer.objects.active = body
    while body.modifiers.find(name) > 0:
        bpy.ops.object.modifier_move_up(modifier=name)
    return ps


# --- set: forest clearing at golden hour (background thrown out of focus)
rk.hdri_world("forest", strength=0.45, rot=math.radians(40))
patch = rk.terrain(30, rk.pbr("ff", "forest_floor", scale=12), height=0.0, sub=5, loc=(0, 4, 0))
rk.tree((-1.2, 3.5, 0), height=9, trunk_r=0.7, canopy=6, leaves=5000, seed=3)
kr = hk.Human("krishna", loc=(0, 0, 0), rot_z=math.radians(-28), skin="krishna", outfit="dhoti",
              cloth=(0.78, 0.55, 0.12), cloth2=(0.72, 0.36, 0.06), crown=True, feather=True, jewels=True,
              flute=True, mats=M, subdiv=2 if hero else 1)
kr.pose("flute")
sc.frame_set(1)
body = kr.parts[0]
for o in list(kr.rig.children):           # the hanging hair plate reads as a helmet: remove it
    if o.type == "MESH" and o.data.materials and o.data.materials[0].name.startswith("hair") and o not in kr.parts:
        o.hide_render = True
if hero:
    body.data.materials[0] = hero_skin(hk.SKIN_TONES["krishna"])
    co = kr.co
    hz = max(v.z for v in co)
    eye = kr.joint.get("joint-l-eye")
    hide = [o for o in kr.parts if o.name.endswith("_hair")]
    # the shell stays as the scalp layer; strands fall over it
    # long hair falling to the shoulders at the back and sides, shorter on top (the crown covers it)
    if False:
      strands(body, "hair_long", lambda v: v.z > hz - 0.2 and v.y > -0.02 and (v.z > hz - 0.13 or v.y > 0.04),
            500, 0.3, (0.05, (0, 0.05, -1.0)), children=60, kink=0.004, dynamics=True)

    if eye is not None and False:
        strands(body, "brows", lambda v: eye.z + 0.012 < v.z < eye.z + 0.03 and 0.01 < abs(v.x) < 0.058
                and v.y < eye.y + 0.01, 160, 0.009, (0.3, (0, 0, 0)), children=8, thick=0.00009, clump=0.0)
        strands(body, "lashes", lambda v: abs(v.z - eye.z) < 0.006 and 0.02 < abs(v.x) < 0.047 and v.y < eye.y - 0.004,
                60, 0.007, (0.8, (0, -0.3, 0.2)), children=4, thick=0.00007, clump=0.0)
    # wet eyes: a clear cornea over each eye
    corn = bpy.data.materials.new("cornea")
    corn.use_nodes = True
    cb = corn.node_tree.nodes["Principled BSDF"]
    cb.inputs["Roughness"].default_value = 0.0
    cb.inputs["Transmission Weight"].default_value = 1.0
    cb.inputs["IOR"].default_value = 1.376
    for side in ("l", "r"):
        c = kr.joint.get(f"joint-{side}-eye")
        if c is None:
            continue
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0122, location=c, segments=24, ring_count=12)
        e = bpy.context.object
        e.data.materials.append(corn)
        for p in e.data.polygons:
            p.use_smooth = True
        kr._attach(e, "head")

# --- light: warm key from the side, cool rim from behind, soft fill from the sky
head = kr.rig.matrix_world @ kr.joint.get("joint-head", Vector((0, 0, 1.6)))
head = Vector((head.x, head.y, max(v.z for v in kr.co) - 0.12))
bpy.ops.object.light_add(type="AREA", location=head + Vector((-1.6, -1.0, 0.5)))
key = bpy.context.object
key.data.energy, key.data.size, key.data.color = 140, 1.2, (1.0, 0.78, 0.55)
rk.aim(key, head)
bpy.ops.object.light_add(type="AREA", location=head + Vector((1.1, 1.6, 0.4)))
rim = bpy.context.object
rim.data.energy, rim.data.size, rim.data.color = 180, 0.8, (0.75, 0.85, 1.0)
rk.aim(rim, head)
rk.fog_box((0, 4, 5), (30, 30, 10), density=0.01, color=(1.0, 0.9, 0.8), anisotropy=0.6)
cam = rk.camera(head + Vector((0.55, -1.75, -0.05)), head + Vector((0.0, 0.0, -0.12)), lens=85, dof=1.83, fstop=2.0)

if DYN:                                  # let gravity settle the hair before the shot
    sc.frame_start, sc.frame_end = 1, 40
    for f in range(1, 41):
        sc.frame_set(f)
rk.look(sc, res=(W, H), samples=S)
if hero:
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = S
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.hair_type = "STRIP" if hasattr(sc.render, "hair_type") else None
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
