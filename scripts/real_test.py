"""Render realism test frames: field (Kurukshetra dawn), palace (Gandhari), forest (Bhalka).
usage: real_test.py MANIFEST SCENE OUT.png [W H SAMPLES]"""
import math
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, __file__.rsplit("/", 1)[0])
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
MAN, SCENE, OUT = argv[:3]
W, H, S = (int(argv[3]), int(argv[4]), int(argv[5])) if len(argv) > 5 else (720, 1280, 32)
bpy.ops.wm.read_factory_settings(use_empty=True)
import real_kit as rk  # noqa: E402

rk.load_manifest(MAN)
import human_kit as hk  # noqa: E402

sc = bpy.context.scene
rk.look(sc, res=(W, H), samples=S)
rnd = random.Random(5)
M = {}


def chariot(loc, rot=0.0):
    wood = rk.pbr("ch_wood", "wood", scale=1.5, tint=(0.85, 0.7, 0.5), fallback=(0.35, 0.22, 0.12))
    gold = hk.simple_mat("ch_gold", (0.9, 0.62, 0.25), 0.3, metal=1.0)
    parts = []
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, 1.0))
    base = bpy.context.object
    base.scale = (0.9, 0.7, 0.06)
    parts.append(base)
    for x in (-0.85, 0.85):          # side rails
        bpy.ops.mesh.primitive_cube_add(location=(x, 0, 1.35))
        r = bpy.context.object
        r.scale = (0.04, 0.7, 0.3)
        parts.append(r)
    bpy.ops.mesh.primitive_cube_add(location=(0, -0.68, 1.4))
    fr = bpy.context.object
    fr.scale = (0.9, 0.04, 0.38)
    parts.append(fr)
    for o in parts:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = 0.02, 2
        o.data.materials.append(wood)
    for (x, y, sx, sy) in ((-0.85, 0, 0.055, 0.72), (0.85, 0, 0.055, 0.72), (0, -0.68, 0.92, 0.055)):
        for z in (1.66, 1.1):
            bpy.ops.mesh.primitive_cube_add(location=(x, y, z))
            tr = bpy.context.object
            tr.scale = (sx, sy, 0.025)
            tr.data.materials.append(gold)
            parts.append(tr)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.03, location=(0, -0.73, 1.4), rotation=(math.pi / 2, 0, 0),
                                        vertices=32)
    em = bpy.context.object
    em.data.materials.append(gold)
    parts.append(em)
    bpy.ops.mesh.primitive_torus_add(location=(0, -0.75, 1.4), rotation=(math.pi / 2, 0, 0), major_radius=0.26,
                                     minor_radius=0.02)
    em2 = bpy.context.object
    em2.data.materials.append(gold)
    parts.append(em2)
    for x in (-1.05, 1.05):          # spoked wheels
        bpy.ops.mesh.primitive_torus_add(location=(x, 0.1, 0.75), rotation=(0, math.pi / 2, 0), major_radius=0.72,
                                         minor_radius=0.05, major_segments=48, minor_segments=8)
        rim = bpy.context.object
        rim.data.materials.append(wood)
        parts.append(rim)
        for k in range(12):
            a = k / 12 * math.tau
            bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.7, vertices=8,
                                                location=(x, 0.1 + math.cos(a) * 0.36, 0.75 + math.sin(a) * 0.36),
                                                rotation=(a + math.pi / 2, 0, 0))
            sp = bpy.context.object
            sp.data.materials.append(wood)
            parts.append(sp)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.16, location=(x, 0.1, 0.75), rotation=(0, math.pi / 2, 0))
        hub = bpy.context.object
        hub.data.materials.append(gold)
        parts.append(hub)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=3.2, location=(0, -2.2, 0.95), rotation=(math.pi / 2, 0, 0))
    pole = bpy.context.object
    pole.data.materials.append(wood)
    parts.append(pole)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=4.2, location=(0.75, 0.55, 3.0))   # flag mast
    mast = bpy.context.object
    mast.data.materials.append(wood)
    parts.append(mast)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.75, 0.15, 4.7))
    flag = bpy.context.object
    flag.scale = (0.02, 0.8, 0.5)
    flag.rotation_euler = (0, math.pi / 2, 0)
    flag.scale = (0.5, 0.8, 1)
    cm = hk.cloth_mat("flag", (0.75, 0.42, 0.08), sheen=0.3)
    flag.data.materials.append(cm)
    wv = flag.modifiers.new("w", "SUBSURF")
    wv.levels = wv.render_levels = 3
    wav = flag.modifiers.new("wave", "WAVE")
    wav.height, wav.width, wav.speed = 0.08, 0.4, 0.0
    parts.append(flag)
    root = bpy.data.objects.new("chariot", None)
    bpy.context.collection.objects.link(root)
    for o in parts:
        o.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, rot)
    return root


def horse(loc, rot=0.0, col=(0.85, 0.83, 0.8)):
    """Stylised but solid horse built from smooth primitives (white horses of Arjun)."""
    m = hk.skin_mat("horse_%d" % len(M), col, rough=0.5, sss=0.05)
    M[m.name] = m
    parts = []

    def blob(l, s, r=(0, 0, 0)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=l, segments=24, ring_count=12)
        o = bpy.context.object
        o.scale = s
        o.rotation_euler = r
        o.data.materials.append(m)
        md = o.modifiers.new("s", "SUBSURF")
        md.levels = md.render_levels = 1
        for p in o.data.polygons:
            p.use_smooth = True
        parts.append(o)

    blob((0, 0, 1.35), (0.33, 0.85, 0.38))
    blob((0, -0.85, 1.75), (0.16, 0.38, 0.18), (math.radians(-55), 0, 0))
    blob((0, -1.1, 2.0), (0.11, 0.3, 0.12), (math.radians(-20), 0, 0))
    for x in (-0.18, 0.18):
        for y in (-0.6, 0.6):
            blob((x, y, 0.6), (0.07, 0.08, 0.55))
    blob((0, 0.9, 1.25), (0.06, 0.06, 0.45), (math.radians(30), 0, 0))
    root = bpy.data.objects.new("horse", None)
    bpy.context.collection.objects.link(root)
    for o in parts:
        o.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, rot)


def army(center, rows, cols, gap=1.6, facing=0.0, cloth=(0.6, 0.55, 0.45), seed=1):
    """Bake one soldier, then instance it across a formation with jitter."""
    sold = hk.Human("soldier%d" % seed, gender="male", muscle="maxmuscle", skin="brown", outfit="dhoti_legs", armour=True,
                    cloth=cloth, cloth2=(0.45, 0.12, 0.08), hair="short", subdiv=0, mats=M)
    sold.pose("relaxed")
    bk = hk.bake_static(sold, "soldier_bake%d" % seed)
    bpy.data.objects.remove(sold.rig, do_unlink=True)
    for o in list(sold.parts):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass
    # spear + shield
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=2.6, location=(0.3, -0.1, 1.3))
    sp = bpy.context.object
    sp.data.materials.append(M.setdefault("spear", hk.simple_mat("spear", (0.3, 0.22, 0.14), 0.6)))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.32, depth=0.05, location=(-0.3, -0.2, 1.15), rotation=(math.pi / 2, 0, 0))
    sh = bpy.context.object
    sh.data.materials.append(M.setdefault("shield", hk.simple_mat("shield", (0.35, 0.25, 0.15), 0.5, metal=0.3)))
    col = bpy.data.collections.new("army%d" % seed)
    bpy.context.scene.collection.children.link(col)
    for o in (bk, sp, sh):
        for c in o.users_collection:
            c.objects.unlink(o)
        col.objects.link(o)
    col.hide_render = False
    r = random.Random(seed)
    for i in range(rows):
        for j in range(cols):
            e = bpy.data.objects.new("s", None)
            e.instance_type = "COLLECTION"
            e.instance_collection = col
            x = (j - cols / 2) * gap + r.uniform(-0.4, 0.4)
            y = i * gap + r.uniform(-0.4, 0.4)
            e.location = (center[0] + math.cos(facing) * x - math.sin(facing) * y,
                          center[1] + math.sin(facing) * x + math.cos(facing) * y, center[2])
            e.rotation_euler = (0, 0, facing + r.uniform(-0.25, 0.25))
            s = r.uniform(0.93, 1.07)
            e.scale = (s, s, s)
            bpy.context.collection.objects.link(e)
    # move the source out of view (instances keep their own transforms)
    for o in (bk, sp, sh):
        o.location += Vector((0, 0, 0))
    bpy.context.view_layer.layer_collection.children[col.name].exclude = True


if SCENE == "field":
    rk.hdri_world("dawn", strength=0.55, rot=math.radians(110))
    rk.sun((0, math.radians(78), math.radians(10)), energy=12.0, color=(1.0, 0.6, 0.33), angle=2)   # low sun behind: hot rim
    bpy.ops.object.light_add(type="AREA", location=(-2.5, -1.5, 3.0))
    fill = bpy.context.object
    fill.data.energy, fill.data.size, fill.data.color = 35, 3, (0.6, 0.72, 1.0)
    rk.aim(fill, (0, 0, 1.8))
    dirt = rk.pbr("dirt", "ground_dirt", scale=60, rough_add=0.1)
    g = rk.terrain(400, dirt, height=1.2, scale=0.04)
    patch = rk.terrain(40, dirt, height=0.0, sub=6, loc=(0, 8, 0.02))
    clump = rk.grass_clump(dry=0.75)
    rk.scatter(patch, clump, 30000, size=1.0, size_rand=0.6)
    clump2 = rk.grass_clump("grass_b", col=(0.3, 0.27, 0.12), dry=0.9)
    clump2.scale = (1.4, 1.4, 0.6)
    rk.scatter(patch, clump2, 20000, size=1.0, size_rand=0.7, seed=4, name="scatter2")
    chariot((0, 0, 0), rot=0)
    kr = hk.Human("krishna", loc=(0.0, -0.3, 1.06), rot_z=math.pi, skin="krishna", outfit="dhoti", cloth=(0.78, 0.55, 0.12),
                  cloth2=(0.82, 0.68, 0.35), crown=True, feather=True, jewels=True, mats=M)
    kr.pose("teach")
    ar = hk.Human("arjun", loc=(0.05, 0.42, 0.62), rot_z=0.0, skin="wheat", outfit="dhoti_legs", cloth=(0.82, 0.8, 0.74),
                  cloth2=(0.55, 0.1, 0.08), jewels=True, crown=True, armour=True, mats=M)
    ar.pose("kneel")
    army((0, -55, 0), 6, 26, facing=math.pi, seed=1)
    army((22, -6, 0), 3, 26, facing=-math.pi / 2, cloth=(0.32, 0.26, 0.2), seed=2)
    army((40, -8, 0), 4, 34, facing=-math.pi / 2, cloth=(0.3, 0.25, 0.2), seed=3)
    rk.fog_box((0, 0, 10), (300, 300, 20), density=0.012, color=(1.0, 0.84, 0.7), anisotropy=0.7, falloff=3)
    rk.camera((-3.3, -1.0, 2.75), (0.0, 0.1, 2.0), lens=40, dof=3.5, fstop=2.8)
elif SCENE == "palace":
    rk.hdri_world("indoor", strength=0.08)
    marble = rk.pbr("marble", "marble", scale=5, rough_add=-0.15, fallback=(0.8, 0.78, 0.74))
    plaster = rk.pbr("plaster", "marble", scale=0.6, tint=(0.95, 0.82, 0.64), rough_add=0.25, box=True)
    stone = rk.pbr("stone", "marble", scale=1.2, tint=(0.9, 0.75, 0.55), rough_add=0.15, box=True)
    wood = rk.pbr("beam", "wood", scale=1, tint=(0.5, 0.35, 0.25), box=True)
    brass = hk.simple_mat("brass", (0.85, 0.55, 0.22), 0.3, metal=1.0)
    flame = hk.simple_mat("flame", (1, 0.6, 0.2), emit=(1.0, 0.5, 0.12), strength=60)
    silk = hk.cloth_mat("drape", (0.42, 0.04, 0.05), sheen=0.8, rough=0.45, pattern="border")
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(marble)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 9), rotation=(math.pi, 0, 0))
    bpy.context.object.data.materials.append(plaster)
    for (loc, sc_) in (((0, 9, 4.5), (20, 0.3, 4.5)), ((-8, 0, 4.5), (0.3, 20, 4.5)), ((8, 0, 4.5), (0.3, 20, 4.5))):
        bpy.ops.mesh.primitive_cube_add(location=loc)
        w_ = bpy.context.object
        w_.scale = sc_
        w_.data.materials.append(plaster)
    # tall window on the left wall: cool moonlight
    bpy.ops.object.light_add(type="AREA", location=(-7.6, 1.5, 5.0))
    moon = bpy.context.object
    moon.data.shape, moon.data.size, moon.data.size_y = "RECTANGLE", 1.4, 4.0
    moon.data.energy, moon.data.color = 900, (0.55, 0.68, 1.0)
    rk.aim(moon, (0, 1.5, 0.5))
    for y in range(-8, 10, 2):
        bpy.ops.mesh.primitive_cube_add(location=(0, y, 8.75))
        bm_ = bpy.context.object
        bm_.scale = (8, 0.18, 0.25)
        bm_.data.materials.append(wood)
    for side in (-1, 1):
        for k in range(5):
            y = -6 + k * 3.2
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.42, depth=7.4, location=(side * 3.4, y, 4.1))
            p = bpy.context.object
            p.data.materials.append(stone)
            md = p.modifiers.new("b", "BEVEL")
            md.width = 0.03
            for zz, h_ in ((0.25, 0.5), (7.8, 0.4)):
                for j, r_ in enumerate((0.7, 0.58)):
                    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=r_, depth=h_ / 2,
                                                        location=(side * 3.4, y, zz + (j - 0.5) * h_ / 2 * (1 if zz < 1 else -1)))
                    cap = bpy.context.object
                    cap.data.materials.append(stone)
                    cb = cap.modifiers.new("b", "BEVEL")
                    cb.width, cb.segments = 0.04, 3
            # brass diya on a stand in front of each pillar
            x0 = side * 2.7
            bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=1.3, location=(x0, y, 0.65))
            bpy.context.object.data.materials.append(brass)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(x0, y, 1.33))
            bowl = bpy.context.object
            bowl.scale = (1, 1, 0.35)
            bowl.data.materials.append(brass)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.035, location=(x0, y, 1.44))
            fl = bpy.context.object
            fl.scale = (1, 1, 2.2)
            fl.data.materials.append(flame)
            bpy.ops.object.light_add(type="POINT", location=(x0, y, 1.55))
            L = bpy.context.object
            L.data.energy, L.data.color, L.data.shadow_soft_size = 140, (1.0, 0.55, 0.22), 0.05
            if k < 4:      # silk drapes hanging between pillars
                bpy.ops.mesh.primitive_plane_add(size=1, location=(side * 3.5, y + 1.6, 6.2), rotation=(math.pi / 2, 0, math.pi / 2))
                dr = bpy.context.object
                dr.scale = (2.6, 3.5, 1)
                sd = dr.modifiers.new("s", "SUBSURF")
                sd.levels = sd.render_levels = 4
                sd.subdivision_type = "SIMPLE"
                wv = dr.modifiers.new("w", "WAVE")
                wv.use_x, wv.use_y = True, False
                wv.height, wv.width, wv.narrowness, wv.speed = 0.08, 0.18, 1.0, 0
                dr.data.materials.append(silk)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1.0, 0.01))
    rug = bpy.context.object
    rug.scale = (2.6, 9, 1)
    rug.data.materials.append(hk.cloth_mat("rug", (0.3, 0.2, 0.13), rough=0.9, pattern="border"))
    for (x0, y0) in ((-1.5, 1.9), (0.5, 2.4)):
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.16, radius2=0.04, depth=0.75, location=(x0, y0, 0.375))
        bpy.context.object.data.materials.append(brass)
        bpy.ops.mesh.primitive_torus_add(location=(x0, y0, 0.78), major_radius=0.09, minor_radius=0.035)
        bpy.context.object.data.materials.append(brass)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(x0, y0, 0.82))
        bw = bpy.context.object
        bw.scale = (1, 1, 0.3)
        bw.data.materials.append(brass)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, location=(x0, y0, 0.9))
        fl = bpy.context.object
        fl.scale = (1, 1, 2.2)
        fl.data.materials.append(flame)
        bpy.ops.object.light_add(type="POINT", location=(x0, y0, 1.3))
        L = bpy.context.object
        L.location.z = 0.98
        L.data.energy, L.data.color, L.data.shadow_soft_size = 90, (1.0, 0.55, 0.22), 0.04
    rk.fog_box((0, 0, 4.5), (16, 30, 9), density=0.03, color=(1.0, 0.86, 0.72), anisotropy=0.55)
    ga = hk.Human("gandhari", loc=(-0.45, 1.35, 0), rot_z=math.radians(-35), gender="female", age="old", skin="fair",
                  outfit="saree", cloth=(0.88, 0.84, 0.76), cloth2=(0.36, 0.06, 0.06), blindfold=True, jewels=True, mats=M)
    ga.pose("relaxed")
    kr = hk.Human("krishna", loc=(0.75, 0.0, 0), rot_z=math.radians(150), skin="krishna", outfit="dhoti",
                  cloth=(0.78, 0.55, 0.12), cloth2=(0.82, 0.68, 0.35), crown=True, feather=False, jewels=True, mats=M)
    kr.pose("pray")
    bpy.ops.object.light_add(type="AREA", location=(1.5, -1.5, 3.2))
    key = bpy.context.object
    key.data.energy, key.data.size, key.data.color = 180, 1.5, (1.0, 0.75, 0.5)
    rk.aim(key, (-0.45, 1.35, 1.55))
    bpy.ops.object.light_add(type="AREA", location=(-1.2, 3.2, 2.2))
    rim = bpy.context.object
    rim.data.energy, rim.data.size, rim.data.color = 160, 1.0, (1.0, 0.6, 0.3)
    rk.aim(rim, (0.6, 0.0, 1.6))
    rk.camera((1.45, -1.05, 1.72), (-0.45, 1.35, 1.5), lens=50, dof=3.0, fstop=2.2)
else:  # forest / Bhalka
    rk.hdri_world("forest", strength=0.8, rot=math.radians(40))
    rk.sun((math.radians(70), 0, math.radians(-60)), energy=6.0, color=(1.0, 0.8, 0.55), angle=1)   # from behind Krishna
    ffm = rk.pbr("ff", "forest_floor", scale=40)
    g = rk.terrain(200, ffm, height=0.6, scale=0.05)
    patch = rk.terrain(36, ffm, height=0.0, sub=6, loc=(0, 6, 0.02))
    clump = rk.grass_clump(col=(0.1, 0.17, 0.04), dry=0.3)
    rk.scatter(patch, clump, 30000, size=1.1, size_rand=0.6)
    clump2 = rk.grass_clump("grass_b", col=(0.18, 0.2, 0.06), dry=0.6)
    clump2.scale = (1.6, 1.6, 0.5)
    rk.scatter(patch, clump2, 20000, size=1.0, size_rand=0.7, seed=4, name="scatter2")
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.5, location=(0.15, 1.0, 0.18))
    rock = bpy.context.object
    rock.scale = (1.1, 0.8, 0.55)
    tx = bpy.data.textures.new("rk", "VORONOI")
    dm = rock.modifiers.new("d", "DISPLACE")
    dm.texture, dm.strength = tx, 0.12
    rock.data.materials.append(rk.pbr("rockm", "ground_dirt", scale=1.0, tint=(0.75, 0.75, 0.7), box=True, fallback=(0.4, 0.38, 0.34)))
    rk.tree((0.0, 1.8, 0), height=10, trunk_r=0.85, canopy=7, leaves=9000, seed=3, roots=False)
    for k, (x, y) in enumerate([(-12, 14), (10, 18), (-20, 30), (18, 35), (-6, 40), (25, 12)]):
        rk.tree((x, y, 0), height=rnd.uniform(9, 14), trunk_r=0.45, canopy=rnd.uniform(5, 7),
                leaves=4000, seed=10 + k)
    kr = hk.Human("krishna", loc=(0.15, 0.95, 0.0), rot_z=math.radians(-35), skin="krishna", outfit="dhoti_legs",
                  cloth=(0.78, 0.55, 0.12), cloth2=(0.82, 0.68, 0.35), crown=True, feather=True, flute=True,
                  jewels=True, mats=M)
    kr.pose("sit")
    kr.rig.location.z = -0.42
    rk.fog_box((0, 10, 6), (120, 120, 12), density=0.025, color=(0.9, 0.95, 0.85), anisotropy=0.7, falloff=2.5)
    rk.camera((3.0, -0.6, 1.15), (0.1, 1.0, 0.8), lens=50, dof=3.0, fstop=2.4)

sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
