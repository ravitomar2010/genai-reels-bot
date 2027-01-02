"""The set of the song reel: a wooden board of brass pins that plays the sound, a phone listening behind it, a cafe table."""
import math

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import food_scenes as F
import reel_song as M
from food_scenes import HD, L, N, area, bevel, box, bsdf, mat, model, obj, pbr, phone, slab, wear, world
from gift_scenes import made

G = "/usr/share/fonts/truetype/google-fonts/"
SEG, RINGS = 10, ((0, 1.0), (.86, 1.0), (.95, .84), (1.0, .46))            # a pin: straight sides, rounded head
PR = M.P * .40


def ui(n, name=None):
    """The listening screen of an invented app, or the found song."""
    W, H = 720, 1504
    im = Image.new("RGB", (W, H), (10, 14, 30))
    d = ImageDraw.Draw(im)
    f = lambda s, b="Bold": ImageFont.truetype(f"{G}Poppins-{b}.ttf", s)
    cx, cy = W // 2, 640
    if name:
        for k in range(60):
            a, r = k * 2.4, 90 + k * 9
            x, y, z = cx + r * math.cos(a), cy - 60 + r * math.sin(a) * .8, 2 + (k * 7) % 5
            d.ellipse([x - z, y - z, x + z, y + z], fill=(190, 205, 255))
        p = [(cx + q * math.cos(math.radians(-90 + 36 * i)), cy - 60 + q * math.sin(math.radians(-90 + 36 * i))) for i in range(10) for q in [230 if i % 2 == 0 else 100]]
        d.polygon(p, fill=(255, 206, 84))
        d.text((cx, 1010), "Twinkle Twinkle", font=f(74), fill=(255, 255, 255), anchor="mm")
        d.text((cx, 1100), "Little Star", font=f(74), fill=(255, 255, 255), anchor="mm")
        d.text((cx, 1210), "Gaana mil gaya", font=f(46, "Medium"), fill=(120, 226, 170), anchor="mm")
        return im
    for k in range(4, 0, -1):
        r = 130 + k * 62 + 18 * math.sin(n * .9 + k)
        c = 24 + (4 - k) * 20
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(18, c, 62 + (4 - k) * 34))
    d.ellipse([cx - 130, cy - 130, cx + 130, cy + 130], fill=(92, 150, 255))
    for k in range(5):
        h = 34 + 46 * abs(math.sin(n * 1.3 + k * 1.1))
        d.rounded_rectangle([cx - 76 + k * 34, cy - h, cx - 60 + k * 34, cy + h], 8, fill=(255, 255, 255))
    d.text((cx, 1130), "Sun raha hoon...", font=f(66), fill=(240, 244, 255), anchor="mm")
    return im


def board():
    """All pins in one mesh; heights and glow are rewritten for every frame."""
    nc, nr = M.NC, M.NR
    v, f = [], []
    for c in range(nc):
        for r in range(nr):
            b, (x, y, _) = len(v), M.pin(c, r)
            for z, k in RINGS:
                for s in range(SEG):
                    a = math.tau * s / SEG
                    v.append((x + PR * k * math.cos(a), y + PR * k * math.sin(a), z * .02))
            for q in range(len(RINGS) - 1):
                for s in range(SEG):
                    f.append((b + q * SEG + s, b + q * SEG + (s + 1) % SEG, b + (q + 1) * SEG + (s + 1) % SEG, b + (q + 1) * SEG + s))
            f.append(tuple(b + (len(RINGS) - 1) * SEG + s for s in range(SEG)))
    m = wear(mat("pins", (.72, .50, .22), .28, 1.0), 60, .20, .40)
    at, ht = N(m, "ShaderNodeAttribute", attribute_name="glow"), N(m, "ShaderNodeAttribute", attribute_name="lift")
    cr = N(m, "ShaderNodeValToRGB")                                          # taller pins are warmer, like a heat map
    e = cr.color_ramp.elements
    e[0].position, e[1].position = .02, .75
    e[0].color, e[1].color = (.10, .13, .20, 1), (.95, .42, .10, 1)
    q = e.new(.34)
    q.color = (.34, .30, .26, 1)
    L(m, ht.outputs["Fac"], cr.inputs["Fac"]); L(m, cr.outputs["Color"], bsdf(m).inputs["Base Color"])
    mu = N(m, "ShaderNodeMath", operation="MULTIPLY")
    mu.inputs[1].default_value = 5.0
    bsdf(m).inputs["Emission Color"].default_value = (1, .66, .26, 1)
    L(m, at.outputs["Fac"], mu.inputs[0]); L(m, mu.outputs[0], bsdf(m).inputs["Emission Strength"])
    o = obj("pins", v, f, m)
    for n in ("glow", "lift"):
        o.data.attributes.new(n, "FLOAT", "POINT")
    HD["pins"] = o
    HD["base"] = np.array(v, np.float32)
    HD["ringg"] = np.tile(np.repeat([0.0, .05, 1.0, 1.0], SEG), nc * nr)        # only the head of a pin glows
    HD["ringz"] = np.tile(np.repeat([z for z, _ in RINGS], SEG), nc * nr)
    wd = pbr("frame", "table", .5, (.34, .19, .12), .8, (.10, .045, .02), .7, coat=.3)
    w, h = nc * M.P + .012, nr * M.P + .012
    box("bed", (w, h, .012), (0, M.CY, .0045), wear(mat("felt", (.012, .013, .018), .9), 60, .7, .95), .001)
    for sx in (-1, 1):
        box("rail", (.011, h + .022, .021), (sx * (w / 2 + .0055), M.CY, .0105), wd, .002, seg=4)
        box("rail", (w, .011, .021), (0, M.CY + sx * (h / 2 + .0055), .0105), wd, .002, seg=4)


def plate(k):
    """A song card: thin glass with that song's own stars."""
    e = bpy.data.objects.new("plate", None)
    bpy.context.scene.collection.objects.link(e)
    w, h = M.NC * M.P, M.NR * M.P
    g = bpy.data.materials.new("glass")
    g.use_nodes = True
    nt = g.node_tree
    nt.nodes.clear()
    tr, gl, mx, out, fr = (nt.nodes.new(x) for x in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeMixShader", "ShaderNodeOutputMaterial", "ShaderNodeFresnel"))
    tr.inputs[0].default_value = (.86, .92, .96, 1)
    gl.inputs["Roughness"].default_value = .04
    nt.links.new(fr.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    fr.inputs["IOR"].default_value = 1.25
    s = obj("sheet", [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], g, False)
    edge = mat("edge", (.3, .7, .7), .2, emit=(.35, .85, .85), es=1.1)
    kids = [s] + [box("edge", a, b, edge, 0) for a, b in (((w, .0012, .0024), (0, h / 2, -.001)), ((w, .0012, .0024), (0, -h / 2, -.001)), ((.0012, h, .0024), (w / 2, 0, -.001)), ((.0012, h, .0024), (-w / 2, 0, -.001)))]
    col = ((1, .25, .18), (1, .25, .18), (.25, 1, .55))[k]
    m = mat("dot", col, .4, emit=col, es=6)
    r = np.random.RandomState(k + 20)
    pts = [(c, q) for c, q, _ in M.PK] if k == 2 else [(r.randint(1, 31), r.randint(2, 38)) for _ in range(22)]
    v, f = [], []
    for c, q in pts:
        x, y = M.pin(c, q)[:2]
        b = len(v)
        for rr in (.0026, .0038):
            v += [(x + rr * math.cos(math.tau * s / 24), y - M.CY + rr * math.sin(math.tau * s / 24), .0006) for s in range(24)]
        f += [(b + s, b + (s + 1) % 24, b + 24 + (s + 1) % 24, b + 24 + s) for s in range(24)]
    kids.append(obj("dots", v, f, m, False))
    for o in kids:
        o.parent = e
    return e


def set_desk():
    world("cafe", .7, math.radians(70), (.30, .22, .15), .85)
    HD["bg"] = bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"]
    box("top", (2.2, 1.5, .04), (0, .25, -.02), pbr("desk", "table", 1.0, (.80, .64, .52), 1.0, (.20, .095, .045), .9, coat=.12), .008, seg=5)
    board()
    ph = phone(ui(0), 1.3)
    tilt = math.radians(68)
    ph.rotation_euler = (tilt, 0, 0)
    ph.location = (0, .205, math.sin(tilt) * .1535 / 2 + .005)
    st = wear(mat("stand", (.10, .10, .11), .5), 90, .35, .6)
    box("stand", (.060, .050, .008), (0, .228, .004), st, .002)
    box("stand2", (.040, .006, .085), (0, .236, .046), st, .002, (math.radians(-22), 0, 0))
    HD["plates"] = []
    HD["g_plates"] = made(lambda: HD["plates"].extend(plate(k) for k in range(3)))
    model("potted_plant_04", (-.24, .56, 0), .5, tex_only=True, target_h=.30)
    model("tea_set_01", (.25, .46, 0), -.4, tex_only=True, target_h=.12)
    model("brass_vase_03", (-.19, .36, 0), .4, tex_only=True, target_h=.15)
    ls = [area((-.8, .35, .85), (0, 0, 0), .45, 9, (1, .85, .66)), area((.7, -.5, .8), (0, 0, 0), .7, 4.5, (.72, .84, 1)), area((.2, .9, .7), (0, 0, .03), .5, 6, (1, .78, .55))]
    HD["lights"] = [(l.data, l.data.energy) for l in ls]
    moon = area((-.5, .6, .9), (0, 0, 0), .5, 0, (.42, .55, 1))
    HD["moon"] = moon.data
    return F.camera((0, -.4, .2), (0, 0, 0), 36, (0, 0, 0), 4)


def animate(st, f, t, i):
    j = st.job
    h, glow = M.field(t, j)
    s = M.state(t, j)
    n = len(RINGS) * SEG
    co = HD["base"].copy()
    hh = np.repeat(h.reshape(-1), n)
    z0 = .008
    co[:, 2] = z0 + HD["ringz"] * (.0045 + hh * .042)
    top = (.0045 + hh * .042)
    co[:, 2] = np.where(HD["ringz"] > .5, z0 + top - (1 - HD["ringz"]) * .018, z0)      # the rounded head keeps its shape
    me = HD["pins"].data
    me.vertices.foreach_set("co", co.reshape(-1))
    me.attributes["lift"].data.foreach_set("value", hh.astype(np.float32))
    me.attributes["glow"].data.foreach_set("value", (np.repeat(glow.reshape(-1), n) * HD["ringg"]).astype(np.float32))
    me.update()
    k = 1 - s["dark"]
    HD["bg"].default_value = .7 * (.02 + .98 * k)
    for l, e in HD["lights"]:
        l.energy = e * (.01 + .99 * k)
    HD["moon"].energy = 1.1 * s["dark"]
    done = i["act"] in ("name", "loop") and t < M.S.cue(j, "loop", 6, .62)
    q = int(t * 7.5)
    if done:
        st.page("screen", "found", lambda: ui(0, True))
    else:
        st.page("screen", f"u{q}", lambda: ui(q))
    from mathutils import Quaternion
    if "plates" in i["sh"][12]:
        for m, e in enumerate(HD["plates"]):
            st.key(e, f, lambda u, m=m: ((M.plates(u, j)[0][m][0], M.CY, M.plates(u, j)[0][m][1]), Quaternion()))


SETS = {"desk": (set_desk, .15)}
