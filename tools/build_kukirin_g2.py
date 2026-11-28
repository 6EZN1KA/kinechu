"""Procedural Blender build of a stylized KuKirin G2 (2024) e-scooter for Roblox.

Usage:
  blender -b --factory-startup -P tools/build_kukirin_g2.py -- <out_dir> [--render] [--export]

Modelled in metres, +X = front, +Z = up. Every final mesh carries exactly one
material because a Roblox MeshPart can only show one material.
"""
import bpy, bmesh, math, random, os, sys, json
import numpy as np
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv and not argv[0].startswith("--") else "assets/kukirin_g2")
DO_RENDER = "--render" in argv
DO_EXPORT = "--export" in argv
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
coll = scene.collection

FONT = None
for fp in (os.path.join(HERE, "fonts", "DejaVuSans-Bold.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
    if os.path.exists(fp):
        FONT = bpy.data.fonts.load(fp)
        break

# ----------------------------------------------------------------- materials
def srgb(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

MAT_NAMES = {
    "gun": "Gunmetal", "charcoal": "Charcoal", "orange": "Orange", "black": "BlackPlastic",
    "blackmetal": "BlackMetal", "rubber": "Rubber", "screen": "Screen", "silver": "Silver",
    "ledwhite": "LEDWhite", "ledred": "LEDRed", "reflred": "ReflectorRed",
}

def make_mat(key, col, metal=0.0, rough=0.5, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(MAT_NAMES[key])
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(col), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*srgb(emit), 1)
        b.inputs["Emission Strength"].default_value = estr
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.03
    m.diffuse_color = (*srgb(col), 1)
    return m

MATS = {
    "gun": make_mat("gun", (0.27, 0.28, 0.30), 0.5, 0.42),
    "charcoal": make_mat("charcoal", (0.10, 0.10, 0.11), 0.35, 0.45),
    "orange": make_mat("orange", (1.0, 0.42, 0.02), 0.0, 0.38),
    "black": make_mat("black", (0.035, 0.035, 0.038), 0.0, 0.45),
    "blackmetal": make_mat("blackmetal", (0.045, 0.045, 0.05), 0.6, 0.32),
    "rubber": make_mat("rubber", (0.03, 0.03, 0.03), 0.0, 0.88),
    "screen": make_mat("screen", (0.01, 0.012, 0.015), 0.0, 0.05, coat=1.0),
    "silver": make_mat("silver", (0.78, 0.79, 0.80), 1.0, 0.22),
    "ledwhite": make_mat("ledwhite", (0.95, 0.95, 0.92), 0.0, 0.2, (1.0, 0.97, 0.9), 8.0),
    "ledred": make_mat("ledred", (0.85, 0.03, 0.02), 0.0, 0.2, (1.0, 0.04, 0.02), 6.0),
    "reflred": make_mat("reflred", (0.72, 0.03, 0.03), 0.0, 0.15),
}

# ----------------------------------------------------------------- helpers
PARTS = []   # (object, group, material key)
TEMP = []    # helper objects deleted before export

def M(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    if rot is None:
        R = Matrix.Identity(3)
    elif isinstance(rot, Matrix):
        R = rot.to_3x3()
    else:
        R = Euler(rot).to_matrix()
    return Matrix.Translation(Vector(loc)) @ R.to_4x4() @ Matrix.Diagonal((*scale, 1.0))

def basis(R, U, N):
    return Matrix((tuple(R), tuple(U), tuple(N))).transposed()

def basis_from_dir(d):
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix()

def add_obj(name, bm, mk, group, bevel=0.0, seg=2, angle=40):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(MATS[mk])
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width, md.segments = bevel, seg
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(angle)
    PARTS.append((ob, group, mk))
    return ob

def box(name, size, loc, rot=None, mk="gun", group="Frame", bevel=0.0, seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=M(loc, rot, size))
    return add_obj(name, bm, mk, group, bevel, seg)

def cyl(name, r, depth, loc, rot=None, mk="black", group="Frame", seg=16, r2=None, bevel=0.0, bseg=1):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=depth, matrix=M(loc, rot))
    return add_obj(name, bm, mk, group, bevel, bseg)

ALONG_Y = (math.pi / 2, 0, 0)

def tube(name, p1, p2, r, mk="black", group="Frame", seg=12, bevel=0.0):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    return cyl(name, r, d.length, (p1 + p2) / 2, basis_from_dir(d), mk, group, seg, bevel=bevel)

def prism(name, pts, y0, y1, mk="gun", group="Frame", bevel=0.0, seg=2):
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return add_obj(name, bm, mk, group, bevel, seg)

def hull(name, pts, mk="black", group="Frame", bevel=0.0, seg=1, angle=40):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    return add_obj(name, bm, mk, group, bevel, seg, angle)

def stadium(P, A, r0, r1, n=8):
    P, A = Vector(P), Vector(A)
    u = (A - P).normalized()
    nn = Vector((-u.y, u.x))
    pts = []
    for k in range(n + 1):
        t = -math.pi / 2 + math.pi * k / n
        pts.append(tuple(A + r1 * (u * math.cos(t) + nn * math.sin(t))))
    for k in range(n + 1):
        t = math.pi / 2 + math.pi * k / n
        pts.append(tuple(P + r0 * (u * math.cos(t) + nn * math.sin(t))))
    return pts

def squares(name, origin, R, U, N, cells, sq, group="Frame", mk="orange"):
    R, U, N, origin = Vector(R), Vector(U), Vector(N), Vector(origin)
    bm = bmesh.new()
    B = basis(R, U, N)
    for c, r in cells:
        center = origin + R * (c * sq) - U * (r * sq) + N * 0.0004
        bmesh.ops.create_cube(bm, size=1.0, matrix=M(center, B, (sq * 0.94, sq * 0.94, 0.0012)))
    return add_obj(name, bm, mk, group)

def checker_cells(cols, rows, seed, keep=0.0):
    rng = random.Random(seed)
    cells = []
    for c in range(cols):
        dens = 1.0 - 0.9 * c / max(cols - 1, 1)
        for r in range(rows):
            if (r + c) % 2 == 0 and (c < 2 or rng.random() < dens + keep):
                cells.append((c, r))
    return cells

def text(name, body, size, center, R, U, N, mk="orange", group="Frame", extrude=0.0006, shear=0.18):
    R, U, N = Vector(R), Vector(U), Vector(N)
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.resolution_u = 2
    cu.shear = shear
    if FONT:
        cu.font = FONT
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(Matrix.Translation(Vector(center) + N * (extrude + 0.0004)) @ basis(R, U, N).to_4x4())
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return add_obj(name, bm, mk, group)

def curve_tube(name, pts, r, mk="black", group="Frame"):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = r, 1, 6
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    cu.use_fill_caps = True
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return add_obj(name, bm, mk, group)

def chevrons(name, Mloc, x0, x1, step, half, w=0.006, h=0.003, ang=28, group="Frame"):
    """V-shaped raised ribs on a mat lying in the local XY plane (top at z=0), pointing +X."""
    bm = bmesh.new()
    L = half / math.cos(math.radians(ang))
    x = x0
    while x <= x1 + 1e-6:
        for s in (1, -1):
            a = math.radians(ang) * s
            c = Vector((x - math.sin(math.radians(ang)) * half / 2, s * half / 2, h / 2))
            bmesh.ops.create_cube(bm, size=1.0, matrix=Mloc @ M(c, (0, 0, math.pi / 2 - a), (L, w, h)))
        x += step
    return add_obj(name, bm, "rubber", group)

# ----------------------------------------------------------------- wheels
AZ = 0.135          # axle height before final ground offset
FRONT_AXLE = Vector((0.50, 0, AZ))
REAR_AXLE = Vector((-0.50, 0, AZ))

def tire(name, C, group):
    Rc, a, b, MU, NV = 0.095, 0.040, 0.044, 40, 12
    f = lambda x: math.copysign(abs(x) ** 0.55, x)
    bm = bmesh.new()
    grid = []
    for i in range(MU):
        th = 2 * math.pi * i / MU
        row = []
        for j in range(NV):
            ph = 2 * math.pi * j / NV
            rad = Rc + a * f(math.cos(ph))
            row.append(bm.verts.new(C + Vector((rad * math.cos(th), b * f(math.sin(ph)), rad * math.sin(th)))))
        grid.append(row)
    for i in range(MU):
        for j in range(NV):
            i2, j2 = (i + 1) % MU, (j + 1) % NV
            bm.faces.new((grid[i][j], grid[i2][j], grid[i2][j2], grid[i][j2]))
    n = 26
    rows = [(0.0, 0.0, 0.132, 0.024, 0.020, 0.0),
            (0.027, 0.5, 0.128, 0.022, 0.017, 0.0), (-0.027, 0.5, 0.128, 0.022, 0.017, 0.0),
            (0.042, 0.0, 0.114, 0.020, 0.016, 55.0), (-0.042, 0.0, 0.114, 0.020, 0.016, -55.0)]
    for lat, off, rk, tl, wl, tilt in rows:
        for k in range(n):
            th = 2 * math.pi * (k + off) / n
            rh = Vector((math.cos(th), 0, math.sin(th)))
            th_ = Vector((-math.sin(th), 0, math.cos(th)))
            B = basis(th_, Vector((0, 1, 0)), rh) @ Euler((0, 0, 0)).to_matrix()
            if tilt:
                B = B @ Matrix.Rotation(math.radians(tilt), 3, "X")
            bmesh.ops.create_cube(bm, size=1.0, matrix=M(C + rh * rk + Vector((0, lat, 0)), B, (tl, wl, 0.016)))
    return add_obj(name, bm, "rubber", group)

def rotor(name, C, y, group):
    bm = bmesh.new()
    S, t = 72, 0.0015
    top, bot, itop, ibot = [], [], [], []
    for i in range(S):
        th = 2 * math.pi * i / S
        ro = 0.074 + 0.0035 * math.cos(9 * th)
        ri = 0.047
        for lst, rr, yy in ((top, ro, y + t), (bot, ro, y - t), (itop, ri, y + t), (ibot, ri, y - t)):
            lst.append(bm.verts.new(C + Vector((rr * math.cos(th), yy - C.y, rr * math.sin(th)))))
    for i in range(S):
        j = (i + 1) % S
        bm.faces.new((top[i], top[j], itop[j], itop[i]))
        bm.faces.new((bot[i], ibot[i], ibot[j], bot[j]))
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
        bm.faces.new((itop[i], itop[j], ibot[j], ibot[i]))
    ob = add_obj(name, bm, "silver", group)
    # perforations
    cb = bmesh.new()
    for ring, rr, n, off in ((0, 0.058, 12, 0.0), (1, 0.067, 12, 0.5)):
        for k in range(n):
            th = 2 * math.pi * (k + off) / n
            bmesh.ops.create_cone(cb, cap_ends=True, segments=8, radius1=0.0032, radius2=0.0032, depth=0.02,
                                  matrix=M(C + Vector((rr * math.cos(th), y - C.y, rr * math.sin(th))), ALONG_Y))
    cme = bpy.data.meshes.new(name + "_cut")
    cb.to_mesh(cme)
    cb.free()
    cut = bpy.data.objects.new(name + "_cut", cme)
    coll.objects.link(cut)
    cut.hide_render = True
    TEMP.append(cut)
    bo = ob.modifiers.new("holes", "BOOLEAN")
    bo.operation, bo.solver, bo.object = "DIFFERENCE", "EXACT", cut
    # carrier spokes
    for k in range(5):
        th = 2 * math.pi * k / 5 + 0.3
        mid = C + Vector((0.038 * math.cos(th), y - C.y, 0.038 * math.sin(th)))
        box(name + f"_spoke{k}", (0.022, 0.003, 0.009), mid, (0, -th, 0), "silver", group)
    return ob

def wheel(prefix, C, group, caliper_deg):
    tire(prefix + "_tire", C, group)
    cyl(prefix + "_hub", 0.064, 0.072, C, ALONG_Y, "blackmetal", group, 24, bevel=0.004, bseg=2)
    cyl(prefix + "_hubface", 0.050, 0.078, C, ALONG_Y, "black", group, 24)
    cyl(prefix + "_cap", 0.020, 0.086, C, ALONG_Y, "blackmetal", group, 16, bevel=0.002)
    for side in (1, -1):
        for k in range(6):
            th = 2 * math.pi * k / 6
            mid = C + Vector((0.038 * math.cos(th), side * 0.0395, 0.038 * math.sin(th)))
            box(f"{prefix}_rib{side}{k}", (0.026, 0.004, 0.007), mid, (0, -th, 0), "blackmetal", group)
    rotor(prefix + "_rotor", C, 0.050, group)
    cyl(prefix + "_axle", 0.0075, 0.19, C, ALONG_Y, "silver", group, 12)
    th = math.radians(caliper_deg)
    rh = Vector((math.cos(th), 0, math.sin(th)))
    tg = Vector((-math.sin(th), 0, math.cos(th)))
    # Caliper bolts to the swingarm, so it belongs to the frame/steering, not the spinning wheel.
    arm_group = "Steering" if group == "FrontWheel" else "Frame"
    box(prefix + "_caliper", (0.046, 0.022, 0.026), C + rh * 0.069 + Vector((0, 0.054, 0)),
        basis(tg, Vector((0, 1, 0)), rh), "black", arm_group, bevel=0.005)
    box(prefix + "_caliperpad", (0.030, 0.006, 0.014), C + rh * 0.074 + Vector((0, 0.046, 0)),
        basis(tg, Vector((0, 1, 0)), rh), "blackmetal", arm_group)

# ----------------------------------------------------------------- suspension
def helix(name, p0, p1, R, wire, turns, mk, group, ppt=10, ring=6):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    B = basis_from_dir(d)
    bm = bmesh.new()
    rings = []
    N = int(turns * ppt)
    for i in range(N + 1):
        t = i / N
        an = 2 * math.pi * turns * t
        c = Vector((R * math.cos(an), R * math.sin(an), L * t))
        tang = Vector((-R * math.sin(an) * 2 * math.pi * turns, R * math.cos(an) * 2 * math.pi * turns, L)).normalized()
        radial = Vector((math.cos(an), math.sin(an), 0))
        binv = tang.cross(radial).normalized()
        rv = []
        for k in range(ring):
            bt = 2 * math.pi * k / ring
            v = c + wire * (radial * math.cos(bt) + binv * math.sin(bt))
            rv.append(bm.verts.new(p0 + B @ v))
        rings.append(rv)
    for i in range(N):
        for k in range(ring):
            k2 = (k + 1) % ring
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return add_obj(name, bm, mk, group)

def shock(prefix, p0, p1, group):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    cyl(prefix + "_eyeB", 0.011, 0.024, p0, ALONG_Y, "blackmetal", group, 12)
    cyl(prefix + "_eyeT", 0.011, 0.024, p1, ALONG_Y, "blackmetal", group, 12)
    tube(prefix + "_body", p0 + d * 0.06, p0 + d * 0.58, 0.0105, "blackmetal", group, 12)
    tube(prefix + "_shaft", p0 + d * 0.5, p1 - d * 0.1, 0.0055, "silver", group, 10)
    tube(prefix + "_seatB", p0 + d * 0.20, p0 + d * 0.24, 0.020, "blackmetal", group, 14)
    tube(prefix + "_seatT", p0 + d * 0.86, p0 + d * 0.90, 0.020, "blackmetal", group, 14)
    tube(prefix + "_cap", p0 + d * 0.88, p1 - d * 0.04, 0.0125, "blackmetal", group, 12)
    helix(prefix + "_spring", p0 + d * 0.24, p0 + d * 0.86, 0.0165, 0.0034, 6, "blackmetal", group)

# ================================================================= BUILD
# ---- deck ----
box("deck", (0.54, 0.20, 0.10), (-0.03, 0, 0.165), mk="gun", bevel=0.012)
box("belly", (0.48, 0.17, 0.012), (-0.035, 0, 0.11), mk="black", bevel=0.003)
box("mat", (0.48, 0.176, 0.006), (-0.04, 0, 0.2175), mk="rubber", bevel=0.003, seg=1)
chevrons("mat_ribs", M((0, 0, 0.2205)), -0.265, 0.115, 0.030, 0.082)
text("mat_logo", "G2", 0.04, (0.165, 0, 0.2205), (0, -1, 0), (1, 0, 0), (0, 0, 1))
box("mat_logo_frame", (0.05, 0.062, 0.0008), (0.165, 0, 0.2209), mk="black")

for side in (1, -1):
    N = Vector((0, side, 0))
    face = Vector((0, side * 0.1002, 0))
    R_txt = Vector((-side, 0, 0))
    U = Vector((0, 0, 1))
    text(f"deck_G2_{side}", "G2", 0.048, face + Vector((0.165, 0, 0.165)), R_txt, U, N)
    for k, (sz, off) in enumerate((((0.082, 0.005), (0, 0.025)), ((0.082, 0.005), (0, -0.025)),
                                   ((0.005, 0.055), (0.0385, 0)), ((0.005, 0.055), (-0.0385, 0)))):
        box(f"deck_badge_{side}_{k}", (sz[0], 0.0012, sz[1]),
            face + Vector((0.165 + off[0], side * 0.0004, 0.165 + off[1])), mk="orange")
    squares(f"deck_check_{side}", face + Vector((0.11, 0, 0.165 + 0.0165)), (-1, 0, 0), (0, 0, 1), N,
            checker_cells(11, 4, 7), 0.011)

# ---- front neck (frame) ----
prism("neck", [(0.20, 0.115), (0.25, 0.115), (0.28, 0.20), (0.355, 0.32), (0.355, 0.40), (0.31, 0.40), (0.17, 0.215)],
      -0.05, 0.05, "gun", bevel=0.008)

# ---- kick tail ----
prism("tail_post", [(-0.29, 0.215), (-0.25, 0.215), (-0.30, 0.305), (-0.37, 0.305), (-0.33, 0.13), (-0.30, 0.115)],
      -0.06, 0.06, "black", bevel=0.006)
box("tail_bracket", (0.03, 0.18, 0.026), (-0.345, 0, 0.298), mk="black", bevel=0.004)
pad_rot = Euler((0, math.radians(12), 0)).to_matrix()
Mpad = M((-0.37, 0, 0.322), pad_rot)
box("tail_pad", (0.15, 0.165, 0.028), (-0.37, 0, 0.322), pad_rot, "black", bevel=0.008)
chevrons("tail_ribs", Mpad @ M((0, 0, 0.014)), -0.06, 0.05, 0.022, 0.07, w=0.006, h=0.003)
box("tail_led_housing", (0.03, 0.135, 0.022), Mpad @ Vector((-0.06, 0, -0.025)), pad_rot, "black", bevel=0.004)
box("tail_led", (0.004, 0.122, 0.013), Mpad @ Vector((-0.0752, 0, -0.025)), pad_rot, "ledred")

# ---- rear swingarm + shocks ----
RP = (-0.25, 0.16)
for side in (1, -1):
    y0, y1 = sorted((side * 0.064, side * 0.082))
    prism(f"rear_arm_{side}", stadium(RP, (REAR_AXLE.x, REAR_AXLE.z), 0.032, 0.027), y0, y1, "gun", bevel=0.005)
    u = (Vector((REAR_AXLE.x, 0, REAR_AXLE.z)) - Vector((RP[0], 0, RP[1]))).normalized()
    nrm = Vector((-u.z, 0, u.x))
    if nrm.z < 0:
        nrm = -nrm
    org = Vector((RP[0], side * 0.0822, RP[1])) + u * 0.035 + nrm * 0.012
    squares(f"rear_arm_check_{side}", org, u, nrm, (0, side, 0), checker_cells(10, 3, 11 + side), 0.0115)
    shock(f"rear_shock_{side}", (-0.40, side * 0.073, 0.178), (-0.345, side * 0.073, 0.298), "Frame")
cyl("rear_pivot", 0.010, 0.18, (RP[0], 0, RP[1]), ALONG_Y, "silver", "Frame", 12)

# ---- rear hugger fender ----
def fender(C):
    bm = bmesh.new()
    prof = [(-0.058, -0.024), (-0.058, 0.0), (-0.047, 0.011), (0.047, 0.011), (0.058, 0.0), (0.058, -0.024)]
    rows = []
    steps, R = 20, 0.158
    for i in range(steps + 1):
        th = math.radians(70 + (192 - 70) * i / steps)
        rh = Vector((math.cos(th), 0, math.sin(th)))
        rows.append([bm.verts.new(C + rh * (R + off) + Vector((0, lat, 0))) for lat, off in prof])
    for i in range(steps):
        for j in range(len(prof) - 1):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    ob = add_obj("rear_fender", bm, "black", "Frame")
    sm = ob.modifiers.new("solid", "SOLIDIFY")
    sm.thickness, sm.offset = 0.005, 0.0
    th = math.radians(174)
    rh = Vector((math.cos(th), 0, math.sin(th)))
    tg = Vector((-math.sin(th), 0, math.cos(th)))
    box("rear_reflector", (0.007, 0.036, 0.022), C + rh * (R + 0.013), basis(rh, Vector((0, 1, 0)), tg), "reflred")
    for side in (1, -1):
        tube(f"fender_strut_{side}", C + Vector((0, side * 0.092, 0)), C + Vector((-0.098, side * 0.092, 0.11)), 0.006, "blackmetal")
        box(f"fender_tab_{side}", (0.022, 0.04, 0.012), C + Vector((-0.098, side * 0.074, 0.11)), mk="blackmetal")
fender(REAR_AXLE)

# ---- kickstand (rider's left = +Y) ----
box("kick_mount", (0.035, 0.022, 0.02), (-0.06, 0.085, 0.104), mk="blackmetal", bevel=0.003)
tube("kick_leg", (-0.06, 0.09, 0.102), (-0.175, 0.145, 0.0), 0.0085, "blackmetal")
box("kick_foot", (0.032, 0.02, 0.008), (-0.178, 0.147, -0.002), mk="rubber", bevel=0.002)

# ---- steering: head tube, crown, front suspension ----
TILT = math.atan2(-0.1257, 1.0)
RS = Euler((0, TILT, 0)).to_matrix()
D = RS @ Vector((0, 0, 1))      # stem axis (up)
F = RS @ Vector((1, 0, 0))      # stem forward

def sp(z):
    return Vector((0.385 - 0.1257 * (z - 0.30), 0, z))

def stem_box(name, z0, z1, w, dep, mk="charcoal", bevel=0.008, seg=2, group="Steering"):
    return box(name, (w, dep, (z1 - z0) / math.cos(TILT)), sp((z0 + z1) / 2), RS, mk, group, bevel, seg)

G = "Steering"
stem_box("head_block", 0.30, 0.47, 0.075, 0.095, "gun", 0.012)
box("reflector", (0.004, 0.05, 0.064), sp(0.395) + F * 0.0385, RS, "silver", G, bevel=0.0015, seg=1)
box("crown", (0.105, 0.172, 0.03), (0.39, 0, 0.312), mk="gun", group=G, bevel=0.006)
box("fender_lip", (0.21, 0.10, 0.008), (0.495, 0, 0.300), (0, math.radians(-4), 0), "black", G, bevel=0.003)

FP = (0.335, 0.205)
for side in (1, -1):
    y0, y1 = sorted((side * 0.062, side * 0.078))
    prism(f"fork_leg_{side}", stadium(FP, (0.372, 0.312), 0.022, 0.020), y0, y1, "gun", G, bevel=0.004)
    prism(f"front_arm_{side}", stadium(FP, (FRONT_AXLE.x, FRONT_AXLE.z), 0.030, 0.026), y0, y1, "gun", G, bevel=0.005)
    u = (Vector((FRONT_AXLE.x, 0, FRONT_AXLE.z)) - Vector((FP[0], 0, FP[1]))).normalized()
    nrm = Vector((-u.z, 0, u.x))
    if nrm.z < 0:
        nrm = -nrm
    org = Vector((FP[0], side * 0.0782, FP[1])) + u * 0.03 + nrm * 0.011
    squares(f"front_arm_check_{side}", org, u, nrm, (0, side, 0), checker_cells(9, 3, 21 + side), 0.0105, G)
    shock(f"front_shock_{side}", (0.434, side * 0.070, 0.190), (0.418, side * 0.070, 0.305), G)
cyl("front_pivot", 0.010, 0.176, (FP[0], 0, FP[1]), ALONG_Y, "silver", G, 12)

# ---- stem ----
stem_box("stem_lower", 0.46, 0.58, 0.054, 0.052)
stem_box("hinge", 0.575, 0.665, 0.066, 0.064, bevel=0.008)
cyl("hinge_pin", 0.008, 0.078, sp(0.59) + F * 0.022, ALONG_Y, "silver", G, 12)
stem_box("collar", 0.66, 0.675, 0.056, 0.054, "blackmetal", 0.003)
stem_box("stem_upper", 0.67, 1.115, 0.048, 0.046, bevel=0.008, seg=3)
# folding latch lever on the back of the hinge
lev_rot = RS @ Euler((0, math.radians(-10), 0)).to_matrix()
box("latch_lever", (0.012, 0.032, 0.10), sp(0.585) - F * 0.042, lev_rot, "blackmetal", G, bevel=0.004)
box("latch_hook", (0.03, 0.026, 0.012), sp(0.64) - F * 0.04, RS, "blackmetal", G, bevel=0.003)
for side in (1, -1):
    N = Vector((0, side, 0))
    face = Vector((0, side * 0.0232, 0))
    squares(f"stem_check_{side}", sp(0.69) + face + F * 0.011, D, F, N,
            [(c, r) for c, r in checker_cells(9, 3, 31 + side)], 0.011, G)
    U = N.cross(D)
    text(f"stem_text_{side}", "KuKirin G2", 0.028, sp(0.93) + face, D, U, N, group=G)

# ---- handlebar + head unit ----
top = sp(1.125)
BX, BZ = top.x, top.z
stem_box("bar_clamp", 1.105, 1.14, 0.05, 0.06, "charcoal", 0.006)
cyl("handlebar", 0.013, 0.62, (BX, 0, BZ), ALONG_Y, "blackmetal", G, 16)
for side in (1, -1):
    s = side
    cyl(f"grip_{s}", 0.019, 0.115, (BX, s * 0.255, BZ), ALONG_Y, "rubber", G, 16, bevel=0.003)
    for k in range(4):
        cyl(f"grip_ring_{s}{k}", 0.0205, 0.005, (BX, s * (0.21 + k * 0.03), BZ), ALONG_Y, "rubber", G, 16)
    cyl(f"grip_end_{s}", 0.021, 0.012, (BX, s * 0.318, BZ), ALONG_Y, "black", G, 16, bevel=0.003)
    cyl(f"perch_{s}", 0.018, 0.028, (BX, s * 0.178, BZ), ALONG_Y, "black", G, 16, bevel=0.003)
    box(f"reservoir_{s}", (0.024, 0.026, 0.012), (BX - 0.002, s * 0.178, BZ + 0.019), mk="black", group=G, bevel=0.003)
    p_a = Vector((BX + 0.016, s * 0.185, BZ + 0.004))
    p_b = Vector((BX + 0.042, s * 0.215, BZ))
    p_c = Vector((BX + 0.05, s * 0.295, BZ - 0.006))
    tube(f"lever_a_{s}", p_a, p_b, 0.0058, "blackmetal", G, 8)
    tube(f"lever_b_{s}", p_b, p_c, 0.0058, "blackmetal", G, 8)
    cyl(f"lever_tip_{s}", 0.0065, 0.008, p_c, ALONG_Y, "blackmetal", G, 8)
# thumb throttle on rider's right (-Y), button pod on the left (+Y)
cyl("throttle_body", 0.019, 0.03, (BX, -0.145, BZ), ALONG_Y, "black", G, 16, bevel=0.003)
box("throttle_paddle", (0.006, 0.024, 0.034), (BX - 0.022, -0.135, BZ - 0.012), (math.radians(8), math.radians(-20), 0), "black", G, bevel=0.002)
box("button_pod", (0.026, 0.026, 0.022), (BX + 0.004, 0.142, BZ + 0.01), mk="black", group=G, bevel=0.004)
cyl("button", 0.006, 0.006, (BX + 0.004, 0.142, BZ + 0.022), None, "orange", G, 10)

head_pts = []
for s in (1, -1):
    head_pts += [(0.352, s * 0.045, 1.075), (0.378, s * 0.070, 1.140), (0.335, s * 0.092, 1.165),
                 (0.268, s * 0.068, 1.205), (0.255, s * 0.040, 1.110)]
head_pts += [(0.31, 0, 1.060), (0.388, 0, 1.145)]
hull("head_unit", head_pts, "black", G, bevel=0.003, seg=1, angle=25)
# glossy top screen
topf = [Vector(p) for p in head_pts if p[2] >= 1.13]
cen = sum(topf, Vector()) / len(topf)
n = (Vector((0.268, 0, 1.205)) - Vector((0.378, 0, 1.14))).cross(Vector((0, 1, 0))).normalized()
if n.z < 0:
    n = -n
ins = [cen + (p - cen) * 0.82 for p in topf]
hull("screen", [p + n * 0.0012 for p in ins] + [p + n * 0.0042 for p in ins], "screen", G)
tilt_led = math.atan2(0.026, 0.065)
Rled = Euler((0, tilt_led, 0)).to_matrix()
nled = Rled @ Vector((1, 0, 0))
box("led_strip", (0.006, 0.080, 0.018), Vector((0.364, 0, 1.105)) + nled * 0.0015, Rled, "black", G, bevel=0.002)
for k, yy in enumerate((-0.024, 0, 0.024)):
    box(f"led_{k}", (0.004, 0.016, 0.010), Vector((0.364, yy, 1.105)) + nled * 0.0045, Rled, "ledwhite", G, bevel=0.0012, seg=1)

# ---- hanging wrist strap ----
def strap():
    anchor = sp(1.07) + F * 0.05
    length, half, wid = 0.27, 0.021, 0.03
    path = []
    steps = 10
    for k in range(steps + 1):               # down the +y side
        path.append((half, -length * k / steps))
    for k in range(1, 12):                   # bottom loop
        t = math.pi * k / 12
        path.append((half * math.cos(t), -length - half * math.sin(t)))
    for k in range(steps + 1):               # back up the -y side
        path.append((-half, -length + length * k / steps))
    for k in range(1, 6):                    # pinched top
        t = math.pi * k / 6
        path.append((-half * math.cos(t), half * 0.4 * math.sin(t)))
    bm = bmesh.new()
    rows = []
    for yy, dv in path:
        base = anchor + D * dv + Vector((0, yy, 0))
        rows.append((bm.verts.new(base - F * wid / 2), bm.verts.new(base + F * wid / 2)))
    for i in range(len(rows)):
        a, b = rows[i], rows[(i + 1) % len(rows)]
        bm.faces.new((a[0], b[0], b[1], a[1]))
    ob = add_obj("strap", bm, "black", G)
    sm = ob.modifiers.new("solid", "SOLIDIFY")
    sm.thickness, sm.offset = 0.0028, 0.0
    box("strap_clip", (0.05, 0.05, 0.022), anchor, RS, "blackmetal", G, bevel=0.004)
    for side in (1, -1):
        N = Vector((0, side, 0))
        Rt = -D
        text(f"strap_text_{side}", "KuKirin", 0.021, anchor - D * 0.14 + N * (half + 0.0014), Rt, N.cross(Rt), N, group=G, extrude=0.0004)
strap()

# ---- brake cables ----
for side in (1, -1):
    y = Vector((0, side, 0))
    curve_tube(f"cable_{side}", [Vector((BX + 0.012, side * 0.17, BZ - 0.012)), Vector((BX + 0.05, side * 0.07, BZ - 0.09)),
                                 sp(0.86) + F * 0.042 + y * 0.026, sp(0.62) + F * 0.05 + y * 0.03,
                                 sp(0.48) + F * 0.03 + y * 0.03], 0.004, "black", G)

# ---- wheels ----
wheel("front", FRONT_AXLE, "FrontWheel", 128)
wheel("rear", REAR_AXLE, "RearWheel", 42)

# ================================================================= FINALIZE
GROUND = 0.0085   # lift so knob tips rest on z=0
PIVOTS = {"FrontWheel": FRONT_AXLE, "RearWheel": REAR_AXLE}

def finalize():
    dg = bpy.context.evaluated_depsgraph_get()
    buckets = {}
    for ob, g, mk in PARTS:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(ob.matrix_world)
        buckets.setdefault((g, mk), []).append(me)
    for ob, _, _ in PARTS:
        bpy.data.objects.remove(ob)
    for ob in TEMP:
        bpy.data.objects.remove(ob)
    root = bpy.data.objects.new("KuKirin_G2", None)
    coll.objects.link(root)
    groups = {}
    stats = {}
    for (g, mk), mes in sorted(buckets.items()):
        bm = bmesh.new()
        for me in mes:
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
        piv = PIVOTS.get(g, Vector((0, 0, 0))) + Vector((0, 0, GROUND))
        bm.transform(Matrix.Translation(Vector((0, 0, GROUND)) - piv))
        name = f"{g}_{MAT_NAMES[mk]}"
        nm = bpy.data.meshes.new(name)
        bm.to_mesh(nm)
        bm.free()
        nm.materials.append(MATS[mk])
        nm.shade_smooth()
        nm.set_sharp_from_angle(angle=math.radians(35))
        if g not in groups:
            e = bpy.data.objects.new(g, None)
            coll.objects.link(e)
            e.parent = root
            groups[g] = e
        ob = bpy.data.objects.new(name, nm)
        coll.objects.link(ob)
        ob.parent = groups[g]
        ob.location = piv
        nm.calc_loop_triangles()
        stats[name] = len(nm.loop_triangles)
    return root, stats

root, stats = finalize()
total = sum(stats.values())
print("TRIS", json.dumps(stats, indent=1), "TOTAL", total)
with open(os.path.join(OUT, "stats.json"), "w") as fh:
    json.dump({"total_triangles": total, "parts": stats}, fh, indent=1)

# ================================================================= RENDER
def look_at(ob, target, up=(0, 0, 1)):
    fwd = (Vector(target) - ob.location).normalized()
    right = fwd.cross(Vector(up)).normalized()
    cu = right.cross(fwd)
    ob.rotation_euler = basis(right, cu, -fwd).to_euler()

def setup_render():
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(os.environ.get("KG2_SAMPLES", "48"))
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 0
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.63, 0.66, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.32
    for name, loc, energy, size in (("key", (2.2, 2.6, 3.2), 320, 2.5), ("fill", (-2.6, 1.8, 1.6), 110, 3.0),
                                    ("rim", (-1.2, -3.0, 2.6), 260, 2.0), ("front", (3.0, -1.2, 1.4), 90, 2.0)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy, size
        lo = bpy.data.objects.new(name, ld)
        coll.objects.link(lo)
        lo.location = loc
        look_at(lo, (0, 0, 0.5))
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.is_shadow_catcher = True
    scene.use_nodes = True
    nt = scene.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    rl = nt.nodes.new("CompositorNodeRLayers")
    ao = nt.nodes.new("CompositorNodeAlphaOver")
    comp = nt.nodes.new("CompositorNodeComposite")
    bg = srgb((0.80, 0.80, 0.81))
    ao.inputs[1].default_value = (*bg, 1)
    nt.links.new(rl.outputs["Image"], ao.inputs[2])
    nt.links.new(ao.outputs["Image"], comp.inputs["Image"])
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    coll.objects.link(cam)
    scene.camera = cam
    return cam

def shot(cam, path, loc, target, res, lens=40, ortho=None, up=(0, 0, 1)):
    cam.location = loc
    look_at(cam, target, up)
    if ortho:
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
    else:
        cam.data.type, cam.data.lens = "PERSP", lens
    k = float(os.environ.get("KG2_RES", "1.0"))
    scene.render.resolution_x, scene.render.resolution_y = int(res[0] * k), int(res[1] * k)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)

if DO_RENDER:
    cam = setup_render()
    rd = os.path.join(OUT, "renders")
    os.makedirs(rd, exist_ok=True)
    tgt = (0.0, 0, 0.58)
    shot(cam, os.path.join(rd, "hero_front34.png"), (2.05, 2.35, 1.25), (0.0, 0, 0.56), (1600, 1000))
    shot(cam, os.path.join(rd, "hero_rear34.png"), (-2.2, -2.15, 1.3), (-0.02, 0, 0.52), (1600, 1000))
    shot(cam, os.path.join(rd, "detail_head.png"), (0.95, 0.55, 1.45), (0.30, 0, 1.11), (1200, 800), lens=60)
    # Same pixels-per-metre in every panel: ortho_scale spans the wider image axis.
    views = [("side", (0.02, 4, 0.64), (0.02, 0, 0.64), (0, 0, 1), (1000, 900), 1.55),
             ("front", (4, 0, 0.64), (0, 0, 0.64), (0, 0, 1), (700, 900), 1.395),
             ("back", (-4, 0, 0.64), (0, 0, 0.64), (0, 0, 1), (700, 900), 1.395),
             ("top", (0.0, 0, 4), (0.0, 0, 0), (1, 0, 0), (700, 900), 1.395)]
    paths = []
    for nme, loc, t, up, res, osc in views:
        p = os.path.join(rd, f"ortho_{nme}.png")
        shot(cam, p, loc, t, res, ortho=osc, up=up)
        paths.append(p)
    arrs = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        arrs.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
    sheet = np.concatenate(arrs, axis=1)
    im = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0], alpha=True)
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw = os.path.join(rd, "ortho_sheet.png")
    im.file_format = "PNG"
    im.save()
    bpy.data.objects.remove(scene.camera)
    for o in [o for o in scene.objects if o.type in ("LIGHT",) or o.name.startswith("Plane")]:
        bpy.data.objects.remove(o)

# ================================================================= EXPORT
if DO_EXPORT:
    # Face Roblox's -Z (LookVector): Blender +Y becomes -Z under the FBX/glTF axis conversion.
    root.rotation_euler = (0, 0, math.pi / 2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "KuKirin_G2.blend"))
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "KuKirin_G2.fbx"), object_types={"EMPTY", "MESH"},
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False,
                             bake_anim=False, path_mode="AUTO")
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "KuKirin_G2.glb"), export_format="GLB", export_yup=True)
    print("exported to", OUT)
