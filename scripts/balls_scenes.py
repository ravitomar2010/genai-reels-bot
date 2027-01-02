"""The set of the balance puzzle reels: a brass balance and nine cricket balls on an old wooden bench.
Balance, balls and weights are modelled here; the room, the wood and the props are free CC0 scans."""
import importlib
import math
import random

import bpy
from mathutils import Matrix, Vector

import balls_kit as K
import food_scenes as F
from food_scenes import HD, V, area, box, lathe, L, mat, model, N, obj, pbr, tube, wear, world
from gift_scenes import made


def brass(name="brass", col=(.66, .43, .15), lo=.16, hi=.42):
    """Old brass: uneven polish and darker patches in the recesses."""
    m = wear(mat(name, col, .3, 1.0), 38, lo, hi, .06)
    nz = N(m, "ShaderNodeTexNoise", i_Scale=16.0, i_Detail=9.0)
    tc = N(m, "ShaderNodeTexCoord")
    cr = N(m, "ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = .36, .62
    cr.color_ramp.elements[0].color = (col[0] * .36, col[1] * .30, col[2] * .32, 1)
    cr.color_ramp.elements[1].color = (*col, 1)
    L(m, tc.outputs["Object"], nz.inputs["Vector"])
    L(m, nz.outputs["Fac"], cr.inputs["Fac"])
    L(m, cr.outputs["Color"], F.bsdf(m).inputs["Base Color"])
    return m


def leather():
    m = mat("leather", (.24, .010, .012), .34, coat=.35)
    wear(m, 34, .22, .50)
    tc = N(m, "ShaderNodeTexCoord")
    nz = N(m, "ShaderNodeTexNoise", i_Scale=46.0, i_Detail=10.0)
    cr = N(m, "ShaderNodeValToRGB")
    e = cr.color_ramp.elements
    e[0].position, e[1].position = .30, .66
    e[0].color, e[1].color = (.055, .003, .004, 1), (.205, .009, .009, 1)
    q = e.new(.80)
    q.color = (.33, .07, .045, 1)                                       # scuffs
    vo = N(m, "ShaderNodeTexVoronoi", i_Scale=620.0)
    bp = N(m, "ShaderNodeBump", i_Strength=.16, i_Distance=.0006)
    L(m, tc.outputs["Object"], nz.inputs["Vector"])
    L(m, tc.outputs["Object"], vo.inputs["Vector"])
    L(m, nz.outputs["Fac"], cr.inputs["Fac"])
    L(m, cr.outputs["Color"], F.bsdf(m).inputs["Base Color"])
    L(m, vo.outputs["Distance"], bp.inputs["Height"])
    L(m, bp.outputs["Normal"], F.bsdf(m).inputs["Normal"])
    return m


def ball_mesh():
    """Cricket ball: leather halves, a raised seam and six rows of stitches."""
    R, v, f, mi = K.R, [], [], []
    A, Bn = 96, 64
    for j in range(Bn + 1):
        ph = math.pi * j / Bn - math.pi / 2
        z = R * math.sin(ph)
        r = R * math.cos(ph) + .0007 * math.exp(-(z / .0062) ** 4) - .0005 * math.exp(-(z / .0006) ** 2)
        for i in range(A):
            a = math.tau * i / A
            v.append((r * math.cos(a), r * math.sin(a), z))
    for j in range(Bn):
        for i in range(A):
            a, b = j * A + i, j * A + (i + 1) % A
            f.append((a, b, b + A, a + A)); mi.append(0)
    rnd = random.Random(4)
    for z0 in (-.0054, -.0034, -.0014, .0014, .0034, .0054):
        for s in range(78):
            a = math.tau * (s + (z0 > 0) * .5) / 78
            ln, wd, r = .00105, .00042, math.sqrt(R * R - z0 * z0) + .0007
            t = Vector((-math.sin(a), math.cos(a), 0))
            n = Vector((math.cos(a), math.sin(a), 0))
            u = (t * 1.0 + Vector((0, 0, .32 * (1 if z0 > 0 else -1) + rnd.uniform(-.06, .06)))).normalized()
            w = n.cross(u)
            c, b0 = n * r + Vector((0, 0, z0)), len(v)
            for q in range(5):
                x = (q / 4 - .5) * 2
                e = math.sqrt(max(.04, 1 - x * x))
                for p in range(6):
                    g = math.tau * p / 6
                    v.append(tuple(c + u * x * ln + (w * math.cos(g) + n * math.sin(g)) * wd * e))
            for q in range(4):
                for p in range(6):
                    f.append((b0 + q * 6 + p, b0 + q * 6 + (p + 1) % 6, b0 + q * 6 + 6 + (p + 1) % 6, b0 + q * 6 + 6 + p)); mi.append(1)
    o = obj("ballmesh", v, f, leather())
    o.data.materials.append(mat("thread", (.80, .76, .66), .75))
    for p, k in zip(o.data.polygons, mi):
        p.material_index = k
    me = o.data
    bpy.data.objects.remove(o)
    return me


def ball(me, n):
    o = bpy.data.objects.new(f"ball{n}", me)
    bpy.context.scene.collection.objects.link(o)
    r = random.Random(n * 7 + 1)
    o["q"] = tuple(Matrix.Rotation(r.uniform(0, 6.28), 4, "Z").to_quaternion() @ Matrix.Rotation(r.uniform(.5, 1.25), 4, "X").to_quaternion() @ Matrix.Rotation(r.uniform(0, 6.28), 4, "Z").to_quaternion())
    return o


def chain(p0, p1, m):
    """Links from p0 to p1, one mesh."""
    p0, p1 = Vector(p0), Vector(p1)
    d, step = (p1 - p0), .0078
    n = int(d.length / step)
    q0 = d.to_track_quat("X", "Z")
    v, f = [], []
    for k in range(n):
        c, q = p0 + d * ((k + .5) / n), q0 @ Matrix.Rotation(math.pi / 2 * (k % 2), 4, "X").to_quaternion()
        b = len(v)
        for i in range(14):
            a = math.tau * i / 14
            cx, cy = .0040 * math.cos(a) * 1.28, .0026 * math.sin(a)
            nx, ny = math.cos(a), math.sin(a)
            for j in range(6):
                g = math.tau * j / 6
                v.append(tuple(c + q @ Vector((cx + nx * .00085 * math.cos(g), cy + ny * .00085 * math.cos(g), .00085 * math.sin(g)))))
        for i in range(14):
            for j in range(6):
                f.append((b + i * 6 + j, b + ((i + 1) % 14) * 6 + j, b + ((i + 1) % 14) * 6 + (j + 1) % 6, b + i * 6 + (j + 1) % 6))
    return obj("chain", v, f, m)


def balance():
    m, dk = brass(), brass("brass2", (.58, .37, .13), .22, .5)
    o = (K.OX, K.OY, 0)
    P = K.PIVOT
    box("plinth", (.30, .17, .022), (K.OX, K.OY, .011), pbr("plinth", "table", .5, (.42, .24, .15), .7, (.12, .05, .02), .7, coat=.3), .005, seg=5)
    lathe("foot", [(0, .022), (.066, .022), (.068, .026), (.062, .031), (.050, .034), (.046, .040), (.030, .046), (.018, .058), (.013, .075), (.0105, .10), (.0095, .20), (.0105, .206), (.0140, .210), (.0140, .216), (.0105, .220), (.0085, .226),
                   (.0078, P - .045), (.011, P - .040), (.013, P - .034), (.010, P - .028), (.0075, P - .022), (.0075, P + .012), (.0105, P + .016), (.0060, P + .022), (.0088, P + .032), (.0060, P + .042), (.0015, P + .050), (0, P + .051)], o, m, 64, 1)
    beam = bpy.data.objects.new("beam", None)
    bpy.context.scene.collection.objects.link(beam)
    A = K.ARM
    parts = [tube("arm", [(-A, 0, 0), (-A * .86, 0, .006), (-A * .5, 0, .016), (-A * .18, 0, .010), (0, 0, .004), (A * .18, 0, .010), (A * .5, 0, .016), (A * .86, 0, .006), (A, 0, 0)], .0052, m, False, 16, [.62, .7, .9, 1.15, 1.5, 1.15, .9, .7, .62]),
             tube("low", [(-A * .80, 0, .006), (-A * .4, 0, -.006), (0, 0, -.008), (A * .4, 0, -.006), (A * .80, 0, .006)], .0030, dk, False, 16),
             tube("needle", [(0, -.009, .0), (0, -.0095, -.05), (0, -.010, -.118)], .0019, dk, False, 6, [1.3, 1, .25])]
    hub = lathe("hub", [(0, -.013), (.0125, -.013), (.0145, -.010), (.0145, .010), (.0125, .013), (0, .013)], (0, 0, .002), m, 48)
    hub.rotation_euler = (math.pi / 2, 0, 0)
    parts.append(hub)
    for s in (-1, 1):
        h = lathe("tip", [(0, -.007), (.006, -.0065), (.0075, 0), (.006, .0065), (0, .007)], (s * A, 0, 0), m, 32)
        h.rotation_euler = (math.pi / 2, 0, 0)
        parts.append(h)
    for q in parts:
        q.parent = beam
    dial = lathe("dial", [(.030, 0), (.034, 0), (.034, .0022), (.030, .0022), (.030, 0)], (K.OX, K.OY - .0125, P - .118), dk, 64)          # the scale the needle points at
    dial.rotation_euler = (math.pi / 2, 0, 0)
    HD["beam"] = beam
    HD["pans"] = []
    for s in (-1, 1):
        e = bpy.data.objects.new("panrig", None)
        bpy.context.scene.collection.objects.link(e)
        D, rr = K.DROP, .0985
        bowl = lathe("bowl", [(0, 0), (.025, .0006), (.050, .0036), (.075, .0098), (.092, .0180), (rr, .0240), (rr + .0016, .0252), (rr + .0016, .0266), (rr - .0008, .0262), (.090, .0196), (.074, .0116), (.050, .0054), (.025, .0024), (0, .0018)], (0, 0, -D - .0018), brass("pan", (.70, .47, .18), .10, .30), 96, 1)
        kids = [bowl]
        ring = lathe("ring", [(.0052, 0), (.0066, .0014), (.0080, 0), (.0066, -.0014), (.0052, 0)], (0, 0, -.0125), dk, 32)
        ring.rotation_euler = (math.pi / 2, 0, 0)
        kids.append(ring)
        for q in range(3):
            a = math.radians(30 + 120 * q)
            kids.append(chain((0, 0, -.019), (rr * math.cos(a), rr * math.sin(a), -D + .0240), dk))
        for q in kids:
            q.parent = e
        HD["pans"].append(e)


def weights():
    m = brass("wbrass", (.60, .40, .15), .2, .45)
    x = .215
    for k, (r, h, y) in enumerate(((.021, .040, .16), (.017, .032, .105), (.013, .025, .062), (.010, .019, .030))):
        lathe("w", [(0, 0), (r * .96, 0), (r, .0015), (r, h * .68), (r * .94, h * .74), (r * .42, h * .80), (r * .34, h * .88), (r * .52, h * .98), (r * .52, h * 1.10), (r * .30, h * 1.18), (0, h * 1.19)], (x + (k % 2) * .012, y, 0), m, 48, 1)


def set_bench():
    world("bench", .75, math.radians(40), (.34, .27, .2), .9)
    box("top", (2.4, 2.1, .045), (0, -.12, -.0225), pbr("desk", "table", 1.0, (.86, .70, .56), 1.0, (.23, .11, .05), .95, coat=.08), .008, seg=5)
    balance()
    weights()
    me = ball_mesh()
    HD["balls"] = [ball(me, n) for n in range(9)]
    model("potted_plant_04", (-.42, .52, 0), .5, tex_only=True, target_h=.34)
    model("book_encyclopedia_set_01", (.34, .58, 0), -.12, tex_only=True, target_h=.24)
    model("brass_vase_03", (-.27, .40, 0), .4, tex_only=True, target_h=.20)
    def stack():                                                                # 27 balls, three squares of nine
        for n in range(27):
            o = ball(me, n + 20)
            cx, cy = ((-.122, -.190), (.122, -.190), (0, -.425))[n // 9]
            o.location = (cx + (n % 3 - 1) * .0735, cy + (n // 3 % 3 - 1) * .0735, K.R)
            o.rotation_mode, o.rotation_quaternion = "QUATERNION", o["q"]
    HD["g_stack"] = made(stack)
    area((-.85, -.15, 1.05), (0, -.05, .1), .45, 11, (1, .88, .72))
    area((.9, -.55, .8), (0, 0, .15), .8, 4.5, (.78, .87, 1))
    area((.3, 1.0, 1.0), (0, .05, .25), .5, 9, (1, .82, .60))                  # rim light on brass and leather
    return F.camera((0, -.7, .4), (0, 0, .1), 36, (0, 0, 0), 4)


def animate(st, f, t, i):
    j = st.job
    mod = importlib.import_module("reel_" + j["world"])
    rot = lambda th: Matrix.Rotation(th, 4, "Y").to_quaternion()
    st.key(HD["beam"], f, lambda q: ((K.OX, K.OY, K.PIVOT), rot(mod.theta(q, j))))
    for s, e in zip((-1, 1), HD["pans"]):
        st.key(e, f, lambda q, s=s: (K.end(s, mod.theta(q, j)), rot(0)))

    def one(n):
        q0 = HD["balls"][n]["q"]
        from mathutils import Quaternion
        def at(q):
            p = mod.balls(q, j)[n]
            g = K.grid(n)
            d = Vector((p[0] - g[0], p[1] - g[1]))                                # rolls as far as it travels
            r = Quaternion((-d.y, d.x, 0), d.length / K.R * .5) if d.length > 1e-5 and not (abs(p[2]) > 1) else Quaternion()
            return p, r @ Quaternion(q0)
        return at
    for n, o in enumerate(HD["balls"]):
        st.key(o, f, one(n))


SETS = {"bench": (set_bench, .1)}
