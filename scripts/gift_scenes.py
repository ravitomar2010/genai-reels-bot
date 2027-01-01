"""Sets for the gift card reel: a gift shop shelf and the shop counter with a notebook.
Scanned CC0 props, real materials, no people. Helpers come from food_scenes."""
import math
import random

import bpy

import food_scenes as F
import gift_art as art
from food_scenes import HD, V, area, box, lathe, mat, model, obj, pbr, picture, rrect, slab, steel, wear, world

# model, height on the shelf, turn
GOODS = {120: ("wooden_bowl_02", .085, .3), 280: ("carved_wooden_elephant", .150, .35), 350: ("alarm_clock_01", .172, -.12),
         180: ("wooden_candlestick", .200, 0), 220: ("jug_01", .165, math.pi + .25), 410: ("horse_statue_01", .205, -.2)}
GAP, TIER = .255, .30


def made(fn):
    """Run fn and return every object it created (so a group can be hidden together)."""
    before = set(bpy.data.objects)
    fn()
    return [o for o in bpy.data.objects if o not in before]


def good(price, loc, turn=0.0, k=1.0):
    name, h, r = GOODS[price]
    if model(name, loc, r + turn, tex_only=True, target_h=h * k) is None:           # offline preview: a plain stand-in
        lathe("standin", [(0, 0), (h * .3, 0), (h * .34, h * .5), (h * .2, h * k), (0, h * k)], loc, mat("si", (.45, .2, .1), .4), 32)


def curl_card(name, w, h, m, curl=.004):
    """Thin paper card in the XZ plane, facing -Y, origin at its centre, with a slight natural curl."""
    nx, nz = 14, 8
    v = [((i / nx - .5) * w, curl * ((i / nx - .5) * 2) ** 2 * (-.8) + curl * .4 * math.sin(i * .6 + j * .5) * .3, (j / nz - .5) * h) for i in range(nx + 1) for j in range(nz + 1)]
    uv = [(i / nx, j / nz) for i in range(nx + 1) for j in range(nz + 1)]
    f = [(i * (nz + 1) + j, (i + 1) * (nz + 1) + j, (i + 1) * (nz + 1) + j + 1, i * (nz + 1) + j + 1) for i in range(nx) for j in range(nz)]
    return obj(name, v, f, m, True, uv)


def price_tag(price, loc, rot=(0, 0, 0), w=.112, h=.066):
    m = picture(f"tag{price}", art.tag(price, price), 0, .62)
    t = curl_card("tag", w, h, m)
    t.location, t.rotation_euler = loc, rot
    return t


def tent(price, loc, rz=0.0, w=.098, h=.058):
    """Folded tag standing on the counter."""
    a = price_tag(price, (loc[0], loc[1], loc[2] + h / 2 * .95), (math.radians(-16), 0, rz), w, h)
    bk = slab("tentback", w, h, .0005, .001, mat("tb", (.80, .74, .60), .7), 0)
    bk.rotation_euler = (math.radians(106), 0, rz)
    bk.location = V(loc) + V((-math.sin(rz) * .016, math.cos(rz) * .016, h / 2 * .95))
    return a


def gift_card(loc, tilt=76, rz=0.0, w=.110):
    h = w * 880 / 1400
    m = picture("giftcard", art.gift_card(), 0, .28, .6)
    wear(m, 60, .16, .34)
    p = rrect(w, h, .0045)
    c = obj("card", [(x, y, 0) for x, y in p], [tuple(range(len(p)))], m, False, [(x / w + .5, y / h + .5) for x, y in p])
    b = slab("cardback", w, h, .0009, .0045, mat("cb", (.85, .82, .78), .35), .0002)
    b.location.z = -.0001
    b.parent = c
    c.rotation_euler = (math.radians(tilt), 0, rz)
    c.location = V(loc) + V((0, 0, math.sin(math.radians(tilt)) * h / 2 + .001))
    return c


def set_shelf():
    world("shop", .55, math.radians(150), (.30, .24, .18), .8)
    wood = pbr("shelfwood", "shelf", .7, (.78, .62, .48), 1.0, (.36, .20, .09), .8, coat=.1)
    wall = pbr("wall", "plaster", 1.6, (.60, .70, .60), .8, (.34, .42, .36), 1.0)
    box("wall", (3.4, .04, 2.6), (0, .145, .2), wall, 0)
    iron = wear(mat("iron", (.03, .03, .032), .45, .8), 40, .35, .6, .3)
    for k in (-1, 0, 1, 2):
        z = k * TIER
        box("board", (1.5, .235, .030), (0, 0, z - .015), wood, .003, seg=4)
        for x in (-.52, .52):
            box("br", (.014, .20, .014), (x, .01, z - .038), iron, .002)
            box("brv", (.014, .014, .13), (x, .112, z - .10), iron, .002)
    for i, price in enumerate(GOODS):
        x, z = (i % 3 - 1) * GAP, TIER * (1 - i // 3)
        good(price, (x, .005, z))
        base = (math.radians(-3), math.radians((-1.5, 1, .6, -1, 1.4, -.5)[i]), 0)
        HD.setdefault("tags", []).append((price_tag(price, (x, -.1215, z - .030), base), V((x, -.1215, z - .006)), base))
        pin = lathe("pin", [(0, 0), (.0028, 0), (.0034, .0012), (.002, .0026), (0, .0028)], (x, -.1225, z - .006), mat("pin", (.75, .60, .25), .25, 1), 20)
        pin.rotation_euler = (math.radians(90), 0, 0)
    # blurred life above and below the six
    model("brass_vase_03", (-.34, .02, 2 * TIER), .4, tex_only=True, target_h=.20)
    model("book_encyclopedia_set_01", (.14, .02, 2 * TIER), 0, tex_only=True, target_h=.20)
    model("wicker_basket_01", (-.24, -.012, -TIER), .04, tex_only=True, target_h=.070)
    model("potted_plant_04", (.27, .0, -TIER), 1.0, tex_only=True, target_h=.20)
    area((-.9, -1.1, 1.25), (0, 0, .2), .5, 25, (1, .88, .72))
    area((1.1, -1.3, .5), (0, 0, .2), 1.1, 10, (.78, .86, 1))

    def front():
        box("desk", (1.5, .42, .035), (0, -.66, .055 - .0175), pbr("desk", "table", 1.1, (.80, .66, .54), 1.0, (.20, .10, .05), .8, coat=.12), .006, seg=5)
        gift_card((-.012, -.66, .0555), 78, math.radians(7))
        box("cardstand", (.05, .018, .011), (-.014, -.653, .0605), steel("cs", (.2, .3)), .002)
    HD["front"] = made(front)
    return F.camera((0, -1.17, .24), (0, 0, .19), 35, (0, -.1, .2), 4)


def sheet(name, sign, im):
    """One side of an open notebook: the page dips into the spine and lifts a little in the middle."""
    w, d, nx, ny = .148, .210, 44, 16
    hgt = lambda u: .0095 * (1 - math.exp(-u / .010)) + .0035 * math.sin(min(1, u / w) * math.pi) - .0022 * (u / w) ** 3
    v, uv = [], []
    for i in range(nx + 1):
        u = w * (i / nx) ** 1.35
        for j in range(ny + 1):
            v.append((sign * u, (j / ny - .5) * d, hgt(u) + .0004 * math.sin(j * .7 + i * .2)))
            uv.append(((u / w) if sign > 0 else 1 - u / w, j / ny))
    f = [(i * (ny + 1) + j, (i + 1) * (ny + 1) + j, (i + 1) * (ny + 1) + j + 1, i * (ny + 1) + j + 1) for i in range(nx) for j in range(ny)]
    if sign < 0:
        f = [tuple(reversed(q)) for q in f]
    m = picture(name, im, 0, .66)
    HD[name] = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE")
    o = obj(name, v, f, m, True, uv)
    # the stack of pages under it
    e = [i * (ny + 1) for i in range(nx + 1)]
    lay = mat("edge", (.80, .78, .70), .8)
    wv = N_lines(lay)
    for row in (0, ny):
        vv = [v[i * (ny + 1) + row] for i in range(nx + 1)]
        vv = [(x, y, z - .0003) for x, y, z in vv] + [(x, y, .0012) for x, y, z in vv]
        n = nx + 1
        obj("stack", vv, [(i, i + 1, i + 1 + n, i + n) for i in range(nx)], lay, False)
    x = sign * w
    zz = [v[nx * (ny + 1) + j] for j in range(ny + 1)]
    vv = [(a, b, c - .0003) for a, b, c in zz] + [(a, b, .0012) for a, b, c in zz]
    obj("stack", vv, [(j, j + 1, j + 2 + ny, j + 1 + ny) for j in range(ny)], lay, False)
    return o


def N_lines(m):
    """Fine page edges."""
    tc, mp, nz = F.N(m, "ShaderNodeTexCoord"), F.N(m, "ShaderNodeMapping"), F.N(m, "ShaderNodeTexNoise")
    mp.inputs["Scale"].default_value = (3, 3, 2600)
    b = F.N(m, "ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = .6, .0006
    F.L(m, tc.outputs["Object"], mp.inputs["Vector"]); F.L(m, mp.outputs["Vector"], nz.inputs["Vector"])
    F.L(m, nz.outputs["Fac"], b.inputs["Height"]); F.L(m, b.outputs["Normal"], F.bsdf(m).inputs["Normal"])
    return b


def pen(loc, rz):
    e = bpy.data.objects.new("pen", None)
    bpy.context.scene.collection.objects.link(e)
    bl, me = mat("penb", (.02, .05, .32), .22, coat=.5), steel("penm", (.12, .24))
    parts = [lathe("barrel", [(.0042, .030), (.0048, .034), (.0049, .100), (.0047, .1005)], (0, 0, 0), bl, 48),
             lathe("tip", [(.0004, 0), (.0007, .004), (.0024, .012), (.0044, .030), (.0042, .0305)], (0, 0, 0), me, 48),
             lathe("cap", [(.0047, .100), (.0050, .101), (.0050, .138), (.0036, .1405), (.0026, .1408), (.0026, .147), (0, .1475)], (0, 0, 0), me, 48),
             box("clip", (.0026, .0012, .036), (0, .0072, .119), me, .0005)]
    for p in parts:
        p.parent = e
    e.rotation_euler = (math.radians(90), math.radians(35), rz)
    e.location = V(loc) + V((0, 0, .0052))
    return e


def set_counter():
    world("shop", .85, math.radians(20), (.34, .27, .2), .85)
    box("top", (2.0, 1.1, .04), (0, .12, -.02), pbr("desk", "table", 1.1, (.86, .74, .64), 1.0, (.23, .11, .05), 1.05), .008, seg=5)

    def book():
        cov = wear(mat("cover", (.02, .075, .10), .5), 120, .35, .6, .5)
        c = slab("cover", .308, .219, .0016, .004, cov, .0004)
        c.location.z = .0017
        sheet("pageL", -1, art.list_page(0, 0))
        sheet("pageR", 1, art.code_page(0))
        pen((.02, -.150, 0), math.radians(82))
    HD["book"] = made(book)

    def one():
        good(120, (-.105, .205, 0))
        tent(120, (.012, .165, 0), math.radians(-8))
    HD["one"] = made(one)

    def jug():
        good(220, (-.10, .225, 0))
        tent(220, (.035, .170, 0), math.radians(-8))
    HD["jug"] = made(jug)

    def pair():
        good(280, (-.072, .045, 0), .25, .92)
        good(220, (.078, .055, 0), 0, .92)
        tent(280, (-.084, -.055, 0), math.radians(5), .088, .052)
        tent(220, (.084, -.050, 0), math.radians(-6), .088, .052)
    HD["pair"] = made(pair)

    def card():
        gift_card((.006, -.165, 0), 68, math.radians(-4), .084)
        box("cardstand", (.045, .016, .010), (.006, -.156, .005), steel("cs", (.2, .3)), .002)
    HD["card"] = made(card)

    def flat():                                          # the gift card lying next to the notebook
        c = gift_card((.235, .03, .0006), 0, math.radians(-14), .095)
        c.location.z = .0012
    HD["flat"] = made(flat)
    model("brass_vase_03", (-.36, .44, 0), .4, tex_only=True, target_h=.20)
    model("potted_plant_04", (.34, .50, 0), 1.0, tex_only=True, target_h=.22)
    model("book_encyclopedia_set_01", (.02, .60, 0), .05, tex_only=True, target_h=.20)
    area((-.8, .35, .95), (0, 0, 0), .5, 7.5, (1, .86, .68))
    area((-.55, -.75, .55), (-.05, .03, .05), .45, 3.2, (1, .90, .76))
    area((.8, -.6, .9), (0, 0, .05), .9, 5.0, (.74, .84, 1))
    return F.camera((0, -.3, .3), (0, 0, 0), 40, (0, 0, 0), 4)


F.SETS.update(shelf=(set_shelf, .4), counter=(set_counter, .1))
