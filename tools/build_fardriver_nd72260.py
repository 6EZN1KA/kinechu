"""Procedural Blender build of the Fardriver ND72260 e-scooter motor controller for Roblox.

Usage:
  blender -b --factory-startup -P tools/build_fardriver_nd72260.py -- <out_dir> [--render] [--export]

Works on Blender 4.2 LTS and 5.0. Real size from the Fardriver datasheet: 175 x 105 x 53 mm
(the installing size of the aluminium base). Everything is modelled in millimetres and scaled to
metres when the meshes are finalised; the finished model sits on z = 0, centred on x and y.

Axes while building: +X = right when you look at the green cover, -Y = the cover's front face
(connector side), +Y = the finned heatsink at the back, +Z = up.
Every final mesh carries exactly one material because a Roblox MeshPart can only show one.
The sticker artwork lives in <out_dir>/textures (drawn by tools/make_fardriver_nd72260_decals.py).
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv and not argv[0].startswith("--") else "assets/fardriver_nd72260")
DO_RENDER = "--render" in argv
DO_EXPORT = "--export" in argv
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_TEX = os.path.join(os.path.dirname(HERE), "assets", "fardriver_nd72260", "textures")
TEX = os.path.join(OUT, "textures") if os.path.isdir(os.path.join(OUT, "textures")) else REPO_TEX
os.makedirs(OUT, exist_ok=True)
TRI_LIMIT = 20000  # Roblox MeshPart limit

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
coll = scene.collection
scene.unit_settings.length_unit = "MILLIMETERS"

# ----------------------------------------------------------------- materials
def srgb(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

MAT_NAMES = {
    "green": "Green", "alu": "Aluminium", "steel": "Steel", "tin": "Tin",
    "label": "ModelLabel", "brand": "BrandSticker", "qc": "QCSticker",
}

def _bump(m, scale, strength, detail=4.0):
    """Fine surface grain (moulded plastic texture / cast aluminium). Render-only; glTF/FBX keep the base colour."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = 0.00015
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])

def make_mat(key, col, metal=0.0, rough=0.5, grain=None, image=None, coat=0.0):
    m = bpy.data.materials.new(MAT_NAMES[key])
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(col), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.15
    if grain:
        _bump(m, *grain)
    if image:
        p = os.path.join(TEX, image)
        if not os.path.exists(p):
            sys.exit(f"missing sticker texture {p}: run tools/make_fardriver_nd72260_decals.py first")
        tx = m.node_tree.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(p)
        tx.interpolation = "Cubic"
        m.node_tree.links.new(tx.outputs["Color"], b.inputs["Base Color"])
        m.node_tree.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "DITHERED"
        elif hasattr(m, "blend_method"):
            m.blend_method = "HASHED"
    m.diffuse_color = (*srgb(col), 1)
    return m

MATS = {
    # colours picked from the photos (lit faces of the cover, bead-blasted heatsink)
    "green": make_mat("green", (0.40, 0.67, 0.18), 0.0, 0.42, grain=(5200.0, 0.05, 6.0)),
    "alu": make_mat("alu", (0.63, 0.62, 0.61), 1.0, 0.48, grain=(9000.0, 0.10, 8.0)),
    "steel": make_mat("steel", (0.50, 0.51, 0.53), 1.0, 0.28),
    "tin": make_mat("tin", (0.86, 0.85, 0.80), 1.0, 0.22),
    "label": make_mat("label", (0.98, 0.98, 0.97), 0.0, 0.33, image="label_main.png"),
    "brand": make_mat("brand", (0.40, 0.41, 0.43), 0.25, 0.30, image="label_brand.png"),
    "qc": make_mat("qc", (0.93, 0.90, 0.84), 0.0, 0.45, image="label_qc.png"),
}

# ----------------------------------------------------------------- helpers (all sizes in mm)
PARTS = []   # (object, group, material key)
TEMP = []    # cutters etc., deleted before export
CUTS = {}    # target object -> [cutter objects]
CUT_COLL = bpy.data.collections.new("cutters")
coll.children.link(CUT_COLL)
CUT_COLL.hide_render = True

def M(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    R = Matrix.Identity(3) if rot is None else Euler(rot).to_matrix()
    return Matrix.Translation(Vector(loc)) @ R.to_4x4() @ Matrix.Diagonal((*scale, 1.0))

def add_obj(name, bm, mk, group, bevel=0.0, seg=2, angle=40, cutter=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width, md.segments = bevel, seg
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(angle)
    if cutter:
        CUT_COLL.objects.link(ob)
        ob.display_type = "WIRE"
        TEMP.append(ob)
    else:
        coll.objects.link(ob)
        me.materials.append(MATS[mk])
        PARTS.append((ob, group, mk))
    return ob

def box(name, x0, x1, y0, y1, z0, z1, mk="green", group="Cover", bevel=0.0, seg=2, cutter=False):
    bm = bmesh.new()
    lo = Vector((min(x0, x1), min(y0, y1), min(z0, z1)))
    hi = Vector((max(x0, x1), max(y0, y1), max(z0, z1)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M((lo + hi) / 2, None, hi - lo))
    return add_obj(name, bm, mk, group, bevel, seg, cutter=cutter)

def cyl_y(name, x, z, r, y0, y1, mk="alu", group="Heatsink", seg=24, r2=None, bevel=0.0, bseg=2, cutter=False):
    """Cylinder (or cone, radius r at y0 -> r2 at y1) along +Y."""
    bm = bmesh.new()
    y0, y1 = (y0, y1)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=abs(y1 - y0),
                          matrix=M((x, (y0 + y1) / 2, z), (-math.pi / 2 if y1 > y0 else math.pi / 2, 0, 0)))
    return add_obj(name, bm, mk, group, bevel, bseg, cutter=cutter)

def cyl_z(name, x, y, r, z0, z1, mk="alu", group="Heatsink", seg=12):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r,
                          depth=z1 - z0, matrix=M((x, y, (z0 + z1) / 2)))
    return add_obj(name, bm, mk, group)

def rounded(pts, radii, seg=6):
    """Rectilinear (or any) polygon with a fillet of radius radii[i] at corner i; works for
    convex and concave corners. pts are (x, z) pairs, counter-clockwise or clockwise."""
    out = []
    n = len(pts)
    for i in range(n):
        P = Vector(pts[i]); A = Vector(pts[i - 1]); B = Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if r <= 0:
            out.append(P)
            continue
        a = (P - A).normalized(); b = (B - P).normalized()
        C = P - a * r + b * r
        S = P - a * r; E = P + b * r
        t0 = math.atan2(S.y - C.y, S.x - C.x); t1 = math.atan2(E.y - C.y, E.x - C.x)
        d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(seg + 1):
            t = t0 + d * k / seg
            out.append(Vector((C.x + r * math.cos(t), C.y + r * math.sin(t))))
    return [(p.x, p.y) for p in out]

def rrect(x0, z0, x1, z1, r, seg=6):
    return rounded([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], r, seg)

def prism_y(name, pts, y0, y1, mk="green", group="Cover", bevel=0.0, seg=2, cutter=False):
    """Extrude an (x, z) outline along Y."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return add_obj(name, bm, mk, group, bevel, seg, cutter=cutter)

def ring_y(name, x, z, r_out, r_in, y0, y1, mk="alu", group="Heatsink", seg=24):
    bm = bmesh.new()
    rows = []
    for y in (y0, y1):
        rows.append([bm.verts.new((x + r * math.cos(2 * math.pi * k / seg), y, z + r * math.sin(2 * math.pi * k / seg)))
                     for r in (r_out, r_in) for k in range(seg)])
    for k in range(seg):
        j = (k + 1) % seg
        o0, i0, o1, i1 = rows[0][:seg], rows[0][seg:], rows[1][:seg], rows[1][seg:]
        bm.faces.new((o0[k], o0[j], o1[j], o1[k]))
        bm.faces.new((i0[j], i0[k], i1[k], i1[j]))
        bm.faces.new((o1[k], o1[j], i1[j], i1[k]))
        bm.faces.new((o0[j], o0[k], i0[k], i0[j]))
    return add_obj(name, bm, mk, group)

def decal(name, mk, center, right, up, w, h, group="Labels"):
    """Flat sticker quad with 0-1 UVs; texture top follows `up`."""
    c, R, U = Vector(center), Vector(right).normalized(), Vector(up).normalized()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(c + R * (sx * w / 2) + U * (sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(vs)
    for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = (u, v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(MATS[mk])
    PARTS.append((ob, group, mk))
    return ob

def cut(target, *cutters):
    CUTS.setdefault(target, []).extend(cutters)

def apply_cuts():
    for k, (target, cutters) in enumerate(CUTS.items()):
        c = bpy.data.collections.new(f"cut_{k}")
        CUT_COLL.children.link(c)
        for ob in cutters:
            c.objects.link(ob)
        md = target.modifiers.new("cuts", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.operand_type = "COLLECTION"
        md.collection = c
        md.solver = "EXACT"

# ================================================================= GREEN COVER
# Front-view measurements come from the straight-on photo (7.2 px per mm): x is mm from the
# cover's left edge, t is mm down from its top. The cover is 175 x 102.5 mm and 37.5 mm deep
# (40 mm at the bottom lid), sitting centred on the 105 mm tall heatsink.
W, H_COVER = 175.0, 102.5
TOP = 105.0 - (105.0 - H_COVER) / 2
FRONT = -37.5      # front face of the cover body
LID_FRONT = -40.0  # the bottom lid stands 2.5 mm proud of it
BACK = -0.05       # cover back face, against the heatsink (y = 0)

def fx(x): return x - W / 2
def fz(t): return TOP - t

def outline(pts, radii, seg=6):
    return rounded([(fx(x), fz(t)) for x, t in pts], radii, seg)

# Body: full width from t = 14, the top 14 mm is narrower so the heatsink's corner ears stay free.
body_pts = [(13.9, 0), (160.5, 0), (160.5, 14), (175, 14), (175, 87.5), (0, 87.5), (0, 14), (13.9, 14)]
body = prism_y("cover_body", outline(body_pts, [5, 5, 6, 5, 4, 4, 5, 6]), FRONT, BACK, bevel=2.2, seg=4)
# Bottom lid: wider top part, narrower foot below the body, two screw holes.
lid_pts = [(7.6, 53.5), (167.4, 53.5), (167.4, 89), (163.2, 89), (163.2, 102.5), (11.8, 102.5), (11.8, 89), (7.6, 89)]
lid = prism_y("cover_lid", outline(lid_pts, [2.5, 2.5, 1.8, 2.2, 5, 5, 2.2, 1.8]), LID_FRONT, BACK, bevel=1.4, seg=3)
for k, x in enumerate((87.5 - 27.3, 87.5 + 27.3)):
    cut(lid,
        cyl_y(f"lid_csk_{k}", fx(x), fz(74.3), 2.9, LID_FRONT - 0.01, LID_FRONT + 1.4, r2=1.6, seg=24, cutter=True),
        cyl_y(f"lid_hole_{k}", fx(x), fz(74.3), 1.6, LID_FRONT + 1.2, LID_FRONT + 12, seg=20, cutter=True))

# Connector bay: a 5.5 mm deep channel in the top between the shoulders (rounding back up to
# full height 19 mm in, so the heatsink stays hidden behind it), and a 13.5 mm
# deep pocket in the front that holds the connector shroud.
PX0, PX1 = 49.3, 127.0
cut(body,
    box("channel_cut", fx(PX0), fx(PX1), FRONT - 5, FRONT + 24, fz(5.5), fz(-8), bevel=5.0, seg=6, cutter=True),
    box("pocket_cut", fx(PX0), fx(PX1), FRONT - 5, FRONT + 13.5, fz(34), fz(-8), bevel=4.0, seg=5, cutter=True))

# ================================================================= CONNECTOR (30 pins, 3 x 10)
G = "Connector"
CX0, CX1, CT0, CT1 = 64.6, 111.0, 13.2, 30.5      # shroud outside, from the photo
S_FRONT, S_BACK, FLOOR = FRONT + 2.5, FRONT + 14.5, FRONT + 10.0
WALL = 1.8
shroud = box("shroud", fx(CX0), fx(CX1), S_FRONT, S_BACK, fz(CT1), fz(CT0), "green", G, bevel=0.6, seg=2)
cut(shroud, box("shroud_cavity", fx(CX0 + WALL), fx(CX1 - WALL), S_FRONT - 2, FLOOR, fz(CT1 - WALL), fz(CT0 + WALL),
                bevel=0.5, seg=2, cutter=True))
for k, x in enumerate((78.2, 96.9)):     # keying ribs on the top inner wall
    box(f"key_{k}", fx(x - 0.6), fx(x + 0.6), S_FRONT + 0.3, FLOOR + 0.1, fz(CT0 + WALL + 0.9), fz(CT0 + WALL - 0.1), "green", G)
for k, x in enumerate((CX0 - 1.2, CX1)):  # latch bumps on the outer sides
    box(f"latch_{k}", fx(x), fx(x + 1.2), S_FRONT + 1.0, S_FRONT + 7.0, fz(24.3), fz(19.4), "green", G, bevel=0.3, seg=1)
PITCH_X, PITCH_Z = 3.95, 3.8
CXM, CTM = (CX0 + CX1) / 2, (CT0 + CT1) / 2
for i in range(10):
    for j in range(3):
        x, z = fx(CXM + (i - 4.5) * PITCH_X), fz(CTM + (j - 1) * PITCH_Z)
        box(f"boss_{i}_{j}", x - 1.4, x + 1.4, FLOOR - 0.8, FLOOR + 0.1, z - 1.4, z + 1.4, "green", G, bevel=0.35, seg=1)
        box(f"pin_{i}_{j}", x - 0.45, x + 0.45, FLOOR - 5.6, FLOOR, z - 0.45, z + 0.45, "tin", G, bevel=0.15, seg=1)

# ================================================================= HEATSINK
# Back-view measurements from the rear photo: u is mm from the left edge *as seen from behind*
# (so u runs along -X), v is mm down from the top. Base plate 175 x 105 x 5 mm, features 8 mm tall.
G = "Heatsink"
BASE0, BASE1, TIP = 0.0, 5.0, 13.0
def hx(u): return W / 2 - u
def hz(v): return 105.0 - v

base = prism_y("hs_base", rrect(-W / 2, 0, W / 2, 105.0, 4.0, 6), BASE0, BASE1, "alu", G, bevel=0.8, seg=2)
HOLES = [(7.0, 6.0), (W - 7.0, 6.0), (7.0, 99.0), (W - 7.0, 99.0)]        # mounting holes in the corner ears
SCREWS = [(5.2, 16.8), (W - 5.2, 16.8), (5.2, 88.2), (W - 5.2, 88.2), (W / 2, 5.0), (W / 2, 100.0)]
hole_cutters = []
for k, (u, v) in enumerate(HOLES):
    hole_cutters.append(cyl_y(f"hole_{k}", hx(u), hz(v), 3.2, -2, TIP + 2, seg=28, cutter=True))
    hole_cutters.append(cyl_y(f"hole_ch_{k}", hx(u), hz(v), 3.2, TIP - 0.7, TIP + 0.6, r2=4.0, seg=28, cutter=True))
bore_cutters = [cyl_y(f"bore_{k}", hx(u), hz(v), 2.75, TIP - 2.6, TIP + 2, seg=24, cutter=True) for k, (u, v) in enumerate(SCREWS)]
cut(base, *hole_cutters)

frame = []
# Each short end is one cast frame: rim, corner blocks round the ear holes, screw bosses and the
# inner bar, with the long slot between rim and inner bar.
EDGE = 0.4   # keep the raised frame just inside the plate outline (no coincident faces)
end_pts = [(EDGE, 0.6), (19.0, 0.6), (19.0, 14.5), (14.0, 14.5), (14.0, 90.5), (19.0, 90.5), (19.0, 104.4), (EDGE, 104.4)]
end_r = [3.5, 1.0, 1.0, 1.2, 1.2, 1.0, 1.0, 3.5]
for side in (0, 1):
    pts = [(hx(u if side == 0 else W - u), hz(v)) for u, v in end_pts]
    if side:
        pts = pts[::-1]
        radii = end_r[::-1]
    else:
        radii = end_r
    ob = prism_y(f"end_frame_{side}", rounded(pts, radii, 4), BASE1 - 0.5, TIP, "alu", G, bevel=0.6, seg=2)
    u0, u1 = (6.3, 11.3) if side == 0 else (W - 11.3, W - 6.3)
    slot = box(f"end_slot_{side}", hx(u0), hx(u1), BASE1 + 0.6, TIP + 2, hz(83.5), hz(21.5), bevel=1.2, seg=3, cutter=True)
    cut(ob, slot)
    frame.append(ob)
for (v0, v1) in ((0.6, 17.6), (87.4, 104.4)):             # centre tabs, top and bottom
    frame.append(box("tab", hx(83.5), hx(91.5), BASE1 - 0.5, TIP + 0.2, hz(v1), hz(v0), "alu", G, bevel=0.8, seg=2))
for ob in frame:
    cut(ob, *hole_cutters, *bore_cutters)
# cast-in round marks
for (u, v) in ((14.6, 8.4), (W - 14.6, 8.4), (14.6, 96.6), (W - 14.6, 96.6)):
    cyl_y("mark", hx(u), hz(v), 3.1, TIP - 0.1, TIP + 0.25, "alu", G, seg=24, bevel=0.15, bseg=1)
for v in (12.2, 92.8):
    cyl_y("mark", hx(W / 2), hz(v), 2.3, TIP + 0.1, TIP + 0.4, "alu", G, seg=20, bevel=0.12, bseg=1)

# Fins: 24, pitch 6.1 mm, with the toothed tips seen in the photo; a low rounded rib runs
# along the floor between each pair.
FIN_T, FIN_PITCH, TOOTH, GAP = 2.1, 6.1, 1.6, 0.8
fin_us = sorted(W / 2 + s * (FIN_PITCH / 2 + FIN_PITCH * k) for s in (-1, 1) for k in range(12))
def fin(name, u, v0, v1):
    bm = bmesh.new()
    x = hx(u)
    zt, zb = hz(v0), hz(v1)
    body_top = TIP - 0.8
    bmesh.ops.create_cube(bm, size=1.0, matrix=M((x, (BASE1 - 0.3 + body_top) / 2, (zt + zb) / 2), None,
                                                 (FIN_T, body_top - BASE1 + 0.3, zt - zb)))
    n = int((zt - zb + GAP) // (TOOTH + GAP))
    off = ((zt - zb) - (n * TOOTH + (n - 1) * GAP)) / 2
    for k in range(n):
        z0 = zb + off + k * (TOOTH + GAP)
        bmesh.ops.create_cube(bm, size=1.0, matrix=M((x, body_top + 0.4 - 0.05, z0 + TOOTH / 2), None, (FIN_T * 0.92, 0.9, TOOTH)))
    return add_obj(name, bm, "alu", "Fins")
for k, u in enumerate(fin_us):
    if abs(u - W / 2) < 6:          # the two fins next to the centre tabs stop short of them
        v0, v1 = 18.2, 86.8
    elif u < 19.5 or u > W - 19.5:  # outermost fins stop at the corner blocks
        v0, v1 = 15.0, 90.0
    else:
        v0, v1 = 1.4, 103.6
    fin(f"fin_{k}", u, v0, v1)
for k in range(len(fin_us) - 1):
    u = (fin_us[k] + fin_us[k + 1]) / 2
    if abs(u - W / 2) < 1:
        continue                      # centre channel stays open
    v0, v1 = (15.0, 90.0) if (u < 19.5 or u > W - 19.5) else (2.0, 103.0)
    cyl_z(f"rib_{k}", hx(u), BASE1, 1.25, hz(v1), hz(v0), "alu", "Fins", seg=10)

# Four round pads with 2 x 3 square dimples (thermal pads / ejector bosses on the casting).
for k, (u, v) in enumerate(((44.5, 45.5), (W - 44.5, 45.5), (44.5, 79.2), (W - 44.5, 79.2))):
    pad = cyl_y(f"pad_{k}", hx(u), hz(v), 7.0, BASE1 - 0.5, TIP + 0.15, "alu", G, seg=40, bevel=0.35, bseg=2)
    cut(pad, *[box(f"dimple_{k}_{i}_{j}", hx(u + du) - 0.8, hx(u + du) + 0.8, TIP - 0.6, TIP + 1, hz(v + dv) - 0.8, hz(v + dv) + 0.8,
                   bevel=0.2, seg=1, cutter=True) for i, du in enumerate((-3.2, 3.2)) for j, dv in enumerate((-4.0, 0.0, 4.0))])
# Nameplate with the cast logo and four engraved slots.
NP_V0, NP_V1 = 58.0, 67.2
plate = prism_y("nameplate", rrect(hx(W / 2 + 18.75), hz(NP_V1), hx(W / 2 - 18.75), hz(NP_V0), 2.0, 5),
                BASE1 - 0.5, TIP + 0.3, "alu", G, bevel=0.4, seg=2)
slots = []
for su in (-1, 1):
    for sv in (-1, 1):
        cu, cv = W / 2 + su * 11.6, (NP_V0 + NP_V1) / 2 + sv * 2.25
        slots.append(prism_y("slot", rrect(hx(cu + 5.6), hz(cv + 0.85), hx(cu - 5.6), hz(cv - 0.85), 0.84, 4),
                             TIP - 0.35, TIP + 1, cutter=True))
cut(plate, *slots)
LX, LZ = hx(W / 2), hz((NP_V0 + NP_V1) / 2)
ring_y("logo_ring", LX, LZ, 2.7, 2.3, TIP + 0.3, TIP + 0.55, "alu", G, 28)
for s in (-1, 1):  # ears and eyes of the little cat-face logo
    box("logo_ear", LX + s * 1.9 - 0.45, LX + s * 1.9 + 0.45, TIP + 0.3, TIP + 0.55, LZ + 2.0, LZ + 3.0, "alu", G)
    cyl_y("logo_eye", LX + s * 0.95, LZ + 0.3, 0.42, TIP + 0.3, TIP + 0.55, "alu", G, seg=10)

# Phillips pan-head screws, sunk in counterbores.
G = "Heatsink"
for k, (u, v) in enumerate(SCREWS):
    x, z = hx(u), hz(v)
    head = cyl_y(f"screw_{k}", x, z, 2.35, TIP - 2.6, TIP - 1.0, "steel", G, seg=24, bevel=0.5, bseg=2)
    cut(head, box(f"cross_a_{k}", x - 1.3, x + 1.3, TIP - 1.8, TIP, z - 0.28, z + 0.28, cutter=True),
        box(f"cross_b_{k}", x - 0.28, x + 0.28, TIP - 1.8, TIP, z - 1.3, z + 1.3, cutter=True))

# ================================================================= STICKERS (textures)
E = 0.06  # float the decals just off the surface
decal("label_main", "label", (fx(150.75), FRONT - E, fz(42.25)), (1, 0, 0), (0, 0, 1), 41.0, 21.5)
decal("label_brand", "brand", (fx(24.6), FRONT - E, fz(14.5)), (1, 0, 0), (0, 0, 1), 16.4, 21.5)
decal("label_qc", "qc", (W / 2 + E, -8.0, fz(51.0)), (0, 1, 0), (0, 0, 1), 12.0, 12.0)

# ================================================================= FINALIZE
apply_cuts()
SCALE = 0.001
Y_SHIFT = -(LID_FRONT + TIP) / 2     # centre the 53 mm depth on y = 0

def finalize():
    dg = bpy.context.evaluated_depsgraph_get()
    buckets = {}
    for ob, g, mk in PARTS:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(Matrix.Scale(SCALE, 4) @ Matrix.Translation((0, Y_SHIFT, 0)) @ ob.matrix_world)
        buckets.setdefault((g, mk), []).append(me)
    for ob, _, _ in PARTS:
        bpy.data.objects.remove(ob)
    for ob in TEMP:
        bpy.data.objects.remove(ob)
    for c in list(CUT_COLL.children) + [CUT_COLL]:
        bpy.data.collections.remove(c)
    root = bpy.data.objects.new("Fardriver_ND72260", None)
    coll.objects.link(root)
    groups, stats = {}, {}
    for (g, mk), mes in sorted(buckets.items()):
        bm = bmesh.new()
        for me in mes:
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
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
        # area-weighted normals keep big flat faces flat next to their rounded edges
        wn = ob.modifiers.new("weighted_normals", "WEIGHTED_NORMAL")
        wn.mode, wn.keep_sharp, wn.weight = "FACE_AREA", True, 50
        nm.calc_loop_triangles()
        stats[name] = len(nm.loop_triangles)
    return root, stats

root, stats = finalize()
total = sum(stats.values())
print("TRIS", json.dumps(stats, indent=1), "TOTAL", total)
lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
for ob in root.children_recursive:
    if ob.type == "MESH":
        for v in ob.data.vertices:
            lo = Vector(map(min, lo, v.co)); hi = Vector(map(max, hi, v.co))
size_mm = [round((hi[i] - lo[i]) * 1000, 2) for i in range(3)]
print("SIZE_MM", size_mm)
with open(os.path.join(OUT, "stats.json"), "w") as fh:
    json.dump({"total_triangles": total, "max_triangles_per_mesh": max(stats.values()),
               "size_mm_xyz": size_mm, "parts": stats}, fh, indent=1)
over = {k: v for k, v in stats.items() if v > TRI_LIMIT}
if over:
    sys.exit(f"meshes over Roblox's {TRI_LIMIT}-triangle MeshPart limit: {over}")

# ================================================================= RENDER
# No compositor: Blender 5.0 replaced Scene.node_tree, so the background is done in the world shader.
def basis(R, U, N):
    return Matrix((tuple(R), tuple(U), tuple(N))).transposed()

def look_at(ob, target, up=(0, 0, 1)):
    fwd = (Vector(target) - ob.location).normalized()
    right = fwd.cross(Vector(up)).normalized()
    cu = right.cross(fwd)
    ob.rotation_euler = basis(right, cu, -fwd).to_euler()
    return right, cu, fwd

def setup_render():
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(os.environ.get("FD_SAMPLES", "96"))
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 8
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    env = nt.nodes["Background"]
    env.inputs[0].default_value = (0.92, 0.92, 0.93, 1)  # white studio, as in the photos
    env.inputs[1].default_value = 0.9
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes["World Output"]
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(env.outputs[0], mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit, cd.sensor_width = "HORIZONTAL", 36.0
    cd.clip_start = 0.01
    cam = bpy.data.objects.new("cam", cd)
    coll.objects.link(cam)
    scene.camera = cam
    lights = []
    for name, size in (("key", 0.45), ("fill", 0.6), ("top", 0.5), ("rim", 0.3)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        lo_ = bpy.data.objects.new(name, ld)
        coll.objects.link(lo_)
        lights.append(lo_)
    return cam, lights, bg

CENTER = Vector((0, 0, 0.0525))

def shot(rig, path, loc, res, lens, target=CENTER, bg=1.0, power=1.0):
    cam, lights, bgnode = rig
    cam.location = Vector(loc)
    right, up, fwd = look_at(cam, target)
    cam.data.type, cam.data.lens = "PERSP", lens
    bgnode.inputs[0].default_value = (bg, bg, bg, 1)
    # soft studio rig that follows the camera: key upper-left, fill right, top, rim from behind
    for lo_, (dr, du, df, e) in zip(lights, ((-0.45, 0.45, -0.55, 3.2), (0.65, 0.05, -0.45, 1.2),
                                             (0.0, 0.75, 0.0, 1.8), (0.25, 0.35, 0.6, 1.2))):
        lo_.location = Vector(target) + right * dr + up * du + fwd * df
        look_at(lo_, target)
        lo_.data.energy = e * power
    k = float(os.environ.get("FD_RES", "1.0"))
    scene.render.resolution_x, scene.render.resolution_y = int(res[0] * k), int(res[1] * k)
    scene.render.resolution_percentage = 100
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)
    return path

if DO_RENDER:
    rig = setup_render()
    rd = os.path.join(OUT, "renders")
    os.makedirs(rd, exist_ok=True)
    FRONT_Y = (LID_FRONT + Y_SHIFT) * SCALE
    BACK_Y = (TIP + Y_SHIFT) * SCALE
    # The same three angles as the reference photos (front 3/4, straight front, straight back).
    # photo 1 is a close phone shot: camera 21 cm away, 42 degrees to the right (fitted to the photo's outline)
    yaw = math.radians(42)
    d = 0.21
    p1 = shot(rig, os.path.join(rd, "photo1_front34.png"),
              (math.sin(yaw) * d, -math.cos(yaw) * d, 0.0525), (1280, 960), 38, target=(0.018, 0, 0.0525))
    p2 = shot(rig, os.path.join(rd, "photo2_front.png"), (0, FRONT_Y - 0.415, 0.0525), (1280, 960), 85)
    p3 = shot(rig, os.path.join(rd, "photo3_back.png"), (0, BACK_Y + 0.577, 0.0525), (1080, 655), 85, bg=0.93)
    p4 = shot(rig, os.path.join(rd, "hero_rear34.png"), (-0.30, 0.34, 0.20), (1280, 960), 50, target=(0, 0, 0.045))
    p5 = shot(rig, os.path.join(rd, "detail_connector.png"), (0.07, -0.20, 0.16), (1280, 960), 70, target=(0.0, -0.02, 0.085))
    for o in [o for o in scene.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o)

# ================================================================= EXPORT
if DO_EXPORT:
    # Face Roblox's -Z (LookVector) with the connector side: the cover front is Blender -Y, and
    # Blender +Y becomes -Z under the FBX/glTF axis conversion, so turn the model half a turn.
    root.rotation_euler = (0, 0, math.pi)
    bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backup next to the asset
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Fardriver_ND72260.blend"), relative_remap=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Fardriver_ND72260.fbx"), object_types={"EMPTY", "MESH"},
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False,
                             bake_anim=False, path_mode="COPY", embed_textures=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "Fardriver_ND72260.glb"), export_format="GLB", export_yup=True, export_apply=True)
    print("exported to", OUT)
