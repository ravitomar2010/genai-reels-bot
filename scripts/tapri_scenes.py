"""The set of the tea stall reel: ribbed chai glasses, an aluminium kettle, biscuit jars and a checked cloth in low sun.
Modelled here; wall, wood and light are free CC0 scans. One glass has its shadow on the wrong side on purpose."""
import math
import random

import bpy
from PIL import Image, ImageDraw, ImageFont

import food_scenes as F
import reel_tapri as M
from food_scenes import HD, L, N, V, area, box, bsdf, lathe, mat, model, obj, pbr, picture, slab, steel, tube, wear, world

G = "/usr/share/fonts/truetype/google-fonts/"


def clear_glass(name, tint=(.96, .98, .97)):
    m = mat(name, tint, .03, trans=1, ior=1.47)
    return wear(m, 90, .02, .09)


def fluted(prof, seg=160, ribs=10, deep=.0011, lo=.012, hi=.058):
    """Cutting chai glass: the lower part has flat ribs, the lip is round."""
    v, f, n = [], [], len(prof)
    for i in range(seg):
        a = math.tau * i / seg
        for r, z, out in prof:
            k = max(0, min(1, (z - lo) / .004)) * max(0, min(1, (hi - z) / .006)) if out else 0
            r2 = r - deep * k * (1 - abs(math.cos(ribs / 2 * a)) ** .7) if r > 0 else 0
            v.append((r2 * math.cos(a), r2 * math.sin(a), z))
    for i in range(seg):
        for j in range(n - 1):
            a, b = i * n + j, ((i + 1) % seg) * n + j
            f.append((a, b, b + 1, a + 1))
    return v, f


OUTER = [(0, 0, 0), (.0215, 0, 0), (.0228, .0012, 1), (.0236, .010, 1), (.0252, .030, 1), (.0272, .054, 1), (.0284, .066, 0), (.0300, M.GH - .001, 0), (.0294, M.GH, 0)]
INNER = [(.0284, M.GH - .001, 0), (.0266, .066, 0), (.0236, .030, 0), (.0216, .0085, 0), (.0195, .0068, 0), (0, .0064, 0)]


def chai(x, y, n):
    v, f = fluted(OUTER + INNER)
    g = obj("glass", v, f, HD["glassm"])
    g.location, g.rotation_euler = (x, y, .0003), (0, 0, n * .7)
    w = g.modifiers.new("w", "WELD")
    w.merge_threshold = 1e-5
    g.visible_shadow = False                                                     # thin glass lets the sun through to the tea
    top = .0665 + .0018 * math.sin(n * 2.1)
    e = .00012
    tea = lathe("tea", [(0, .0066), (.0194, .0070), (.0215 - e, .0088), (.0236 - e, .030), (.0262 - e, .062), (.0268 - e, top), (.0262, top - .0006), (.0240, top - .0008), (0, top - .0008)], (x, y, .0003), HD["team"], 96)
    r = random.Random(n + 3)
    bub, HD["bubs"] = HD["foam"], []
    for k in range(34):                                                         # a little foam at the edge
        a, q = r.uniform(0, 6.28), .0262 - abs(r.gauss(0, .0016))
        s = r.uniform(.0005, .0013)
        HD["bubs"].append(lathe("bub", [(0, 0), (s * .7, 0), (s, s * .4), (s * .7, s * .8), (0, s)], (x + q * math.cos(a), y + q * math.sin(a), top - .0006), bub, 10))
    return g, tea


def kettle(x, y, rz):
    m = steel("alu", (.22, .44), scale=18)
    bsdf(m).inputs["Base Color"].default_value = (.70, .69, .67, 1)
    nz, bp, tc = N(m, "ShaderNodeTexNoise", i_Scale=22.0, i_Detail=3.0), N(m, "ShaderNodeBump", i_Strength=.35, i_Distance=.004), N(m, "ShaderNodeTexCoord")
    L(m, tc.outputs["Object"], nz.inputs["Vector"]); L(m, nz.outputs["Fac"], bp.inputs["Height"]); L(m, bp.outputs["Normal"], bsdf(m).inputs["Normal"])
    k = bpy.data.objects.new("kettle", None)
    bpy.context.scene.collection.objects.link(k)
    body = lathe("body", [(0, 0), (.058, 0), (.066, .004), (.074, .018), (.077, .038), (.073, .062), (.060, .088), (.044, .104), (.037, .110), (.037, .116), (.039, .118)], (0, 0, 0), m, 128, 1)
    lid = lathe("lid", [(.041, .117), (.041, .120), (.032, .127), (.016, .132), (.007, .133), (.005, .137), (.009, .143), (.010, .148), (.006, .153), (0, .154)], (0, 0, 0), m, 96, 1)
    sp = tube("spout", [(.060, 0, .040), (.088, 0, .050), (.103, 0, .078), (.118, 0, .106), (.131, 0, .116)], .0085, m, False, 20, [1.75, 1.45, 1.05, .82, .78])
    wd = wear(mat("grip", (.055, .030, .018), .5), 60, .35, .65)
    ears = [tube("wire", [(s * .048, 0, .100), (s * .060, 0, .128), (s * .056, 0, .168), (s * .030, 0, .192)], .0026, m, False, 14) for s in (-1, 1)]
    gr = tube("hold", [(-.034, 0, .190), (0, 0, .199), (.034, 0, .190)], .0074, wd, False, 14, [.8, 1.05, .8])
    for o in [body, lid, sp, gr] + ears:
        o.parent = k
    k.location, k.rotation_euler, k.scale = (x, y, 0), (0, 0, rz), (1.12,) * 3


def jar(x, y, h, seed, lidcol):
    r0 = .052
    g = lathe("jar", [(0, 0), (r0 - .004, 0), (r0, .005), (r0, h - .022), (r0 - .006, h - .010), (r0 - .006, h), (r0 - .0085, h), (r0 - .0085, h - .011), (r0 - .0030, h - .023), (r0 - .0030, .007), (r0 - .006, .0045), (0, .0045)], (x, y, 0), HD["glassm"], 96)
    g.visible_shadow = False
    lm = wear(mat("jl", lidcol, .35, coat=.3), 50, .25, .5)
    lathe("jarlid", [(0, .021), (.046, .021), (.0505, .018), (.0515, .014), (.0515, 0), (.049, 0), (.049, .013), (0, .016)], (x, y, h - .008), lm, 96)
    rnd = random.Random(seed)
    bm = HD["biscuit"]
    z = .006
    while z < h - .045:
        for q in range(3):
            a = math.tau * q / 3 + rnd.uniform(-.3, .3) + z * 40
            b = lathe("bis", [(0, 0), (.0195, 0), (.0215, .0016), (.0215, .0042), (.0190, .0062), (.006, .0068), (0, .0068)], (x + .0245 * math.cos(a), y + .0245 * math.sin(a), z), bm, 30)
            b.rotation_euler = (rnd.uniform(-.16, .16), rnd.uniform(-.16, .16), 0)
        z += .0078
    return g


def cloth(x, y, rz, w=.17, d=.13):
    """Folded checked cloth, as every tea seller has one."""
    im = Image.new("RGB", (1200, 900), (196, 190, 176))
    dr = ImageDraw.Draw(im, "RGBA")
    for k in range(0, 1200, 60):
        dr.rectangle([k, 0, k + 26, 900], fill=(150, 18, 22, 150))
    for k in range(0, 900, 60):
        dr.rectangle([0, k, 1200, k + 26], fill=(150, 18, 22, 150))
    im = Image.blend(im, Image.effect_noise(im.size, 60).convert("RGB"), .10)
    m = picture("gamcha", im, 0, .9)
    nx, ny = 70, 60
    r = random.Random(9)
    p = [r.uniform(0, 6) for _ in range(6)]
    hz = lambda u, v: .010 + .0042 * math.sin(u * 9 + p[0] + v * 3) + .0030 * math.sin(v * 13 + p[1] + u * 4) + .0014 * math.sin(u * 31 + v * 22 + p[2])
    v = [((i / nx - .5) * w + .004 * math.sin(k_ * 7), (k_ - .5) * d + .004 * math.sin(i / nx * 9 + p[3]), hz(i / nx, k_) * min(1, 6 * min(i / nx, 1 - i / nx, k_, 1 - k_) + .28)) for i in range(nx + 1) for k_ in [q / ny for q in range(ny + 1)]]
    f = [(i * (ny + 1) + q, (i + 1) * (ny + 1) + q, (i + 1) * (ny + 1) + q + 1, i * (ny + 1) + q + 1) for i in range(nx) for q in range(ny)]
    o = obj("gamcha", v, f, m, True, [(i / nx, q / ny) for i in range(nx + 1) for q in range(ny + 1)])
    s = o.modifiers.new("t", "SOLIDIFY")
    s.thickness, s.offset = .006, -1
    o.location, o.rotation_euler = (x, y, 0), (0, 0, rz)


def sign():
    """Hand painted board on the wall."""
    im = Image.new("RGB", (1500, 620), (178, 36, 28))
    d = ImageDraw.Draw(im)
    d.rectangle([22, 22, 1478, 598], outline=(244, 206, 92), width=14)
    d.text((500, 300), "CHAI", font=ImageFont.truetype(G + "Kalam-Bold.ttf", 400), fill=(250, 240, 214), anchor="mm")
    d.text((1180, 300), "\u20b910", font=ImageFont.truetype(G + "Poppins-Bold.ttf", 230), fill=(244, 206, 92), anchor="mm")
    return Image.blend(im, Image.effect_noise(im.size, 70).convert("RGB"), .07)


def set_stall():
    world("street", .55, math.radians(0), (.34, .40, .48), .8)
    HD["glassm"] = clear_glass("cglass")
    tm = mat("chai", (.43, .185, .062), .16, coat=.5, sss=.35)
    HD["team"] = tm
    HD["foam"] = mat("foam", (.72, .50, .30), .25, coat=.4)
    HD["biscuit"] = wear(mat("biscuit", (.56, .30, .11), .7), 120, .55, .85, .3)
    box("top", (1.7, 1.40, .04), (0, -.06, -.02), pbr("counter", "planks", .9, (.92, .78, .66), 1.0, (.27, .15, .08), .95, coat=.05), .005, seg=5)
    box("lip", (1.7, .02, .07), (0, -.768, -.022), pbr("lip", "planks", .7, (.55, .44, .36), 1.0, (.15, .08, .04), 1.0), .003)
    box("wall", (4, .04, 2.4), (0, .74, .4), pbr("wall", "plaster", 1.5, (.30, .62, .66), 1.0, (.13, .34, .38), 1.0), 0).visible_shadow = False              # the low sun comes over the roof
    sg = obj("sign", [(-.24, 0, -.10), (.24, 0, -.10), (.24, 0, .10), (-.24, 0, .10)], [(0, 1, 2, 3)], picture("sign", sign(), 0, .55), False, [(0, 0), (1, 0), (1, 1), (0, 1)])
    sg.location = (.10, .700, .300)
    box("signb", (.488, .012, .208), (.10, .708, .300), pbr("sb", "planks", .6, (.4, .3, .25), 1, (.1, .05, .03)), .002)
    for n, (x, y) in enumerate(M.GLASS):
        g, tea = chai(x, y, n)
        if n == M.ODD:
            HD["odd"] = [tea] + HD["bubs"]
    # the planned mistake: a stand-in nobody can see, sheared so that its shadow falls to the left
    px = bpy.data.materials.new("px")
    v = [(r * math.cos(math.tau * i / 48), r * math.sin(math.tau * i / 48), z) for r, z in ((.0215, 0), (.0236, .010), (.0260, .050), (.0270, .0655)) for i in range(48)]
    dx = M.COT * math.cos(M.SUN)
    v = [(x - 2 * z * dx, y, z) for x, y, z in v]
    f = [(q * 48 + i, q * 48 + (i + 1) % 48, (q + 1) * 48 + (i + 1) % 48, (q + 1) * 48 + i) for q in range(3) for i in range(48)] + [tuple(range(144, 192))]
    p = obj("proxy", v, f, px)
    p.location = (*M.GLASS[M.ODD], .0003)
    p.visible_camera = p.visible_diffuse = p.visible_glossy = p.visible_transmission = p.visible_volume_scatter = False
    HD["proxy"] = p
    kettle(-.155, .175, math.radians(-24))
    jar(.165, .190, .200, 2, (.50, .03, .03))
    jar(.060, .255, .165, 5, (.05, .16, .42))
    cloth(-.190, -.350, .30)
    st = steel("plate", (.18, .34), scale=8)
    lathe("plate", [(0, .0018), (.050, .0018), (.058, .005), (.064, .0105), (.0655, .0112), (.0650, .0095), (.059, .0035), (.050, 0), (0, 0)], (.185, -.330, 0), st, 120)
    for k in range(6):
        b = box("rusk", (.052, .024, .010), (.182 + .006 * math.sin(k * 2), -.348 + k * .0085, .008 + .0052 * (k % 2) + k * .0016), HD["biscuit"], .003, (.22, 0, .15 * math.sin(k * 3)), 4)
    model("brass_pot_02", (-.315, .30, 0), .5, tex_only=True, target_h=.12)
    model("potted_plant_04", (.40, .42, 0), .8, tex_only=True, target_h=.34)
    l = bpy.data.lights.new("sun", "SUN")
    l.energy, l.color, l.angle = 5.2, (1, .83, .62), math.radians(.9)
    o = bpy.data.objects.new("sun", l)
    bpy.context.scene.collection.objects.link(o)
    HD["sun"] = o
    for n, q in enumerate(M.GLASS):
        F.steam((q[0], q[1], .070), .050, .11, .32, n * 3.1)
    F.steam((-.028, .118, .155), .05, .14, .4, 7.0)
    area((.0, -1.1, .9), (0, 0, .05), 1.2, 3.0, (.80, .88, 1))
    return F.camera((0, -.8, .5), (0, 0, 0), 34, (0, 0, 0), 5)


def animate(st, f, t, i):
    j = st.job
    a = M.sun(t, j)
    d = V((M.COT * math.cos(a), M.COT * math.sin(a), -1))
    HD["sun"].rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    for sock, seed in HD["steam"]:
        sock.default_value = (seed + t * .04, seed * .7 - t * .26, t * .10)
    w = M.wrong(t, j)
    HD["proxy"].hide_render = not w
    for o in HD["odd"]:
        o.visible_shadow = not w


SETS = {"stall": (set_stall, .05)}
