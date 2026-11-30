"""Procedural Blender build of a 48 V 15.6 Ah e-scooter battery pack (Huizhou Desay) for Roblox.

Usage:
  blender -b --factory-startup -P tools/build_battery_48v_desay.py -- <out_dir> [--render] [--export]

Works on Blender 4.2 LTS and 5.0. Modelled from two photos of a real pack: a straight top view of
the lid (rating label, QR sticker, screws, ribbed side) and a 3/4 view of the pack lying upside down
(plain bottom and long side, end tabs, leads with an XT60 and a small red plug).

Real size: the case is 290 x 143 x 72 mm. No datasheet gives it; it follows from the label
(13S6P, IEC 13INR19/66-6 = 78 cylindrical 18650-size cells, about 19 x 66 mm) standing upright in a
13 x 6 grid (about 239 x 110 x 65 mm of cells) plus holders, BMS, lid and walls. That matches the
proportions in both photos: the top face is 2.03 : 1, and the 3/4 view fits a 72 mm height.
Expect about +-5 % on each dimension.

Everything is modelled in millimetres and scaled to metres when the meshes are finalised; the
case sits on z = 0, centred on x and y. Axes while building: +Z = the lid (label side),
+X = the end the leads come out of, -Y = the long side with the ribbed band.
Every final mesh carries exactly one material because a Roblox MeshPart can only show one.
The label artwork lives in <out_dir>/textures (drawn by tools/make_battery_48v_desay_decals.py).
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv and not argv[0].startswith("--") else "assets/battery_48v_desay")
DO_RENDER = "--render" in argv
DO_EXPORT = "--export" in argv
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_TEX = os.path.join(os.path.dirname(HERE), "assets", "battery_48v_desay", "textures")
TEX = os.path.join(OUT, "textures") if os.path.isdir(os.path.join(OUT, "textures")) else REPO_TEX
os.makedirs(OUT, exist_ok=True)
TRI_LIMIT = 20000  # Roblox MeshPart limit
NAME = "Battery_48V_Desay"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
coll = scene.collection
scene.unit_settings.length_unit = "MILLIMETERS"

# ----------------------------------------------------------------- materials
def srgb(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

MAT_NAMES = {
    "lid": "TexturedPlastic", "case": "MattePlastic", "steel": "Steel", "black_steel": "BlackOxide", "rubber": "Rubber",
    "wire": "BlackWire", "red_wire": "RedWire", "xt60": "Yellow", "red": "RedPlastic", "gold": "Gold",
    "label": "BatteryLabel", "qr": "QRSticker",
}

def _noise(nt, scale, detail, rough=0.5):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = rough
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    return nz

def _bump(m, scale, strength, detail=4.0, distance=0.00015, coarse=None):
    """Moulded surface texture. Render-only; glTF/FBX keep the base colour.
    coarse = (scale, strength): a second, larger 'leather' grain added on top (the lid)."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    nz = _noise(nt, scale, detail)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    if coarse:
        # the lid's texture: rounded blobs about 1 mm across, separated by fine valleys
        vo = nt.nodes.new("ShaderNodeTexVoronoi")
        vo.feature = "SMOOTH_F1" if hasattr(vo, "feature") else vo.feature
        vo.inputs["Scale"].default_value = coarse[0]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        warp = _noise(nt, coarse[0] * 0.35, 2.0)
        mixv = nt.nodes.new("ShaderNodeVectorMath")
        mixv.operation = "MULTIPLY_ADD"
        mixv.inputs[1].default_value = (0.0006, 0.0006, 0.0006)
        nt.links.new(warp.outputs["Color"], mixv.inputs[0])
        nt.links.new(tc.outputs["Object"], mixv.inputs[2])
        nt.links.new(mixv.outputs["Vector"], vo.inputs["Vector"])
        bp2 = nt.nodes.new("ShaderNodeBump")
        bp2.inputs["Strength"].default_value = coarse[1]
        bp2.inputs["Distance"].default_value = 0.0003
        nt.links.new(vo.outputs["Distance"], bp2.inputs["Height"])
        nt.links.new(bp2.outputs["Normal"], bp.inputs["Normal"])
        # valleys a touch rougher and darker, tops a little shinier, like the photo
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.0
        ramp.inputs["From Max"].default_value = 0.5
        ramp.inputs["To Min"].default_value = b.inputs["Roughness"].default_value - 0.12
        ramp.inputs["To Max"].default_value = b.inputs["Roughness"].default_value + 0.12
        nt.links.new(vo.outputs["Distance"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], b.inputs["Roughness"])
        # speckled colour: the grain tops catch light, the valleys stay near-black
        base = b.inputs["Base Color"].default_value[:]
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = 0.15
        cr.color_ramp.elements[0].color = tuple(c * 0.45 for c in base[:3]) + (1,)
        cr.color_ramp.elements[1].position = 0.55
        cr.color_ramp.elements[1].color = tuple(min(1.0, c * 1.9) for c in base[:3]) + (1,)
        nt.links.new(vo.outputs["Distance"], cr.inputs["Fac"])
        nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])

def make_mat(key, col, metal=0.0, rough=0.5, grain=None, image=None, coat=0.0, coarse=None):
    m = bpy.data.materials.new(MAT_NAMES[key])
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(col), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.2
    if grain:
        _bump(m, *grain, coarse=coarse)
    if image:
        p = os.path.join(TEX, image)
        if not os.path.exists(p):
            sys.exit(f"missing label texture {p}: run tools/make_battery_48v_desay_decals.py first")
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
    # colours picked from the photos: dark grey textured lid, near-black smooth case
    "lid": make_mat("lid", (0.058, 0.058, 0.062), 0.0, 0.38, grain=(6000.0, 0.12, 6.0), coarse=(650.0, 0.5)),
    "case": make_mat("case", (0.03, 0.034, 0.058), 0.0, 0.58, grain=(5000.0, 0.05, 6.0)),
    "steel": make_mat("steel", (0.52, 0.53, 0.55), 1.0, 0.32),
    "black_steel": make_mat("black_steel", (0.09, 0.09, 0.095), 0.9, 0.38),
    "rubber": make_mat("rubber", (0.045, 0.045, 0.047), 0.0, 0.62, grain=(9000.0, 0.05, 4.0)),
    "wire": make_mat("wire", (0.035, 0.035, 0.037), 0.0, 0.32),
    "red_wire": make_mat("red_wire", (0.62, 0.05, 0.05), 0.0, 0.32),
    "xt60": make_mat("xt60", (0.96, 0.74, 0.12), 0.0, 0.38),
    "red": make_mat("red", (0.84, 0.13, 0.10), 0.0, 0.40),
    "gold": make_mat("gold", (0.92, 0.75, 0.42), 1.0, 0.25),
    "label": make_mat("label", (0.27, 0.27, 0.28), 0.0, 0.42, image="label_main.png"),
    "qr": make_mat("qr", (0.96, 0.96, 0.95), 0.0, 0.35, image="label_qr.png"),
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

def box(name, x0, x1, y0, y1, z0, z1, mk="case", group="Case", bevel=0.0, seg=2, cutter=False):
    bm = bmesh.new()
    lo = Vector((min(x0, x1), min(y0, y1), min(z0, z1)))
    hi = Vector((max(x0, x1), max(y0, y1), max(z0, z1)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M((lo + hi) / 2, None, hi - lo))
    return add_obj(name, bm, mk, group, bevel, seg, cutter=cutter)

def cyl(name, p0, p1, r, mk="steel", group="Case", seg=24, r2=None, bevel=0.0, bseg=2, cutter=False):
    """Cylinder (or cone: radius r at p0 -> r2 at p1) between two points."""
    p0, p1 = Vector(p0), Vector(p1)
    axis = p1 - p0
    rot = Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=axis.length,
                          matrix=Matrix.Translation((p0 + p1) / 2) @ rot)
    return add_obj(name, bm, mk, group, bevel, bseg, cutter=cutter)

def rounded(pts, radii, seg=6):
    """Polygon with a fillet of radius radii[i] at corner i (convex or concave corners)."""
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

def rrect(x0, y0, x1, y1, r, seg=6):
    return rounded([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r, seg)

def slab(name, pts, z0, z1, mk="case", group="Case", top=0.0, bottom=0.0, seg=3, cutter=False):
    """Extrude an (x, y) outline from z0 to z1; round its top and bottom rims by `top` / `bottom` mm."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y, z0)) for x, y in pts]
    b = [bm.verts.new((x, y, z1)) for x, y in pts]
    fb = bm.faces.new(a[::-1])
    ft = bm.faces.new(b)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    for face, r in ((ft, top), (fb, bottom)):
        if r > 0:
            bmesh.ops.bevel(bm, geom=list(face.edges), offset=r, offset_type="OFFSET", segments=seg,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
    return add_obj(name, bm, mk, group, cutter=cutter)

def prism_x(name, pts, x0, x1, mk, group, bevel=0.0, seg=2, cutter=False):
    """Extrude a (y, z) outline along +X."""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in pts]
    b = [bm.verts.new((x1, y, z)) for y, z in pts]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return add_obj(name, bm, mk, group, bevel, seg, cutter=cutter)

def wire(name, pts, r, mk, group="Leads", res=10, ring=3):
    """Round cable along a smooth (auto-handle Bezier) path through pts, with closed ends."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = res
    cu.bevel_depth = r
    cu.bevel_resolution = ring
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    cu.materials.append(MATS[mk])
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    PARTS.append((ob, group, mk))
    return ob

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

def screw_head(name, c, n, r, h, mk="steel", group="Case"):
    """Phillips pan head standing on point c, facing direction n."""
    c, n = Vector(c), Vector(n).normalized()
    head = cyl(name, c, c + n * h, r, mk, group, seg=24, bevel=min(0.45, h * 0.45), bseg=2)
    # cross recess: two thin boxes rotated onto n
    rot = Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
    for k, (sx, sy) in enumerate(((r * 1.1, r * 0.24), (r * 0.24, r * 1.1))):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c + n * h) @ rot @ Matrix.Diagonal((sx, sy, h * 1.1, 1)))
        cut(head, add_obj(f"{name}_x{k}", bm, mk, group, cutter=True))
    return head

# ================================================================= CASE
# Measured on the straight top photo (2.58 px per mm): the lid fills the whole 290 x 143 mm footprint.
L, W, H = 290.0, 143.0, 72.0
X0, X1, Y0, Y1 = -L / 2, L / 2, -W / 2, W / 2
SEAM = H - 12.4      # lid / base parting line
CORNER = 6.0         # plan-view corner radius
outline = rrect(X0, Y0, X1, Y1, CORNER, 8)

# Base tub: plain, smooth, near-black (photo 2); soft bottom rim, small round-over at the seam.
base = slab("base", outline, 0.0, SEAM, "case", "Case", top=0.7, bottom=1.6, seg=3)
# Lid: textured, generously rounded top rim (photo 1), small round-over at the seam.
lid = slab("lid", outline, SEAM, H, "lid", "Case", top=3.2, bottom=0.7, seg=5)

# Round notches in the lid's +Y rim near both ends (photo 1 shows the backdrop through them).
for k, x in enumerate((-116.0, 116.0)):
    cut(lid, cyl(f"notch_{k}", (x, Y1 + 0.6, H - 5.5), (x, Y1 + 0.6, H + 1), 4.4, seg=32, cutter=True))

# Ribbed band along the -Y side of the lid: a 2.4 mm deep channel with ribs every 22 mm.
CH_Z0, CH_Z1, CH_D = SEAM + 0.9, SEAM + 7.4, 2.4
cut(lid, box("channel", X0 + 9.0, X1 - 9.0, Y0 - 2, Y0 + CH_D, CH_Z0, CH_Z1, bevel=0.4, seg=1, cutter=True))
for k in range(13):
    x = -132.0 + 22.0 * k
    if k == 6:
        continue   # the centre screw boss sits there
    box(f"rib_{k}", x - 1.0, x + 1.0, Y0 + 0.15, Y0 + CH_D + 0.05, CH_Z0 - 0.05, CH_Z1 + 0.05, "lid", "Case", bevel=0.3, seg=1)
# centre: round boss with a bright pan-head screw, seen in the channel
cyl("boss_c", (0, Y0 + CH_D + 0.05, (CH_Z0 + CH_Z1) / 2), (0, Y0 + 0.9, (CH_Z0 + CH_Z1) / 2), 3.6, "lid", "Case", seg=28, bevel=0.3, bseg=1)
screw_head("screw_c", (0, Y0 + 0.95, (CH_Z0 + CH_Z1) / 2), (0, -1, 0), 2.4, 1.1)
# rounded lobes on the -Y lid edge near both ends (screw towers)
for k, x in enumerate((-122.5, 122.5)):
    cyl(f"lobe_{k}", (x, Y0 + 2.2, SEAM + 1.5), (x, Y0 + 2.2, H - 1.0), 5.6, "lid", "Case", seg=32, bevel=2.4, bseg=4)

# Two screws in counterbores flanking the label.
for k, x in enumerate((-68.7, 68.7)):
    cut(lid, cyl(f"cbore_{k}", (x, 5.8, H - 2.2), (x, 5.8, H + 1), 3.5, seg=32, cutter=True),
        cyl(f"cbore_ch_{k}", (x, 5.8, H - 0.6), (x, 5.8, H + 0.4), 3.5, r2=4.4, seg=32, cutter=True))
    screw_head(f"screw_{k}", (x, 5.8, H - 2.25), (0, 0, 1), 2.6, 1.2, "black_steel")

# Tabs at the bottom of both ends, at the -Y side (photo 2, where the pack lies upside down).
for s in (-1, 1):
    xa, xb = (X1 - 0.3, X1 + 3.2) if s > 0 else (X0 - 3.2, X0 + 0.3)
    box(f"tab_{s}", xa, xb, Y0 + 1.5, Y0 + 22.0, 0.0, 15.0, "case", "Case", bevel=0.7, seg=2)

# Cable grommet on the +X end, near the +Y side, just under the seam.
GY, GZ = 55.5, 42.0
cyl("grommet_flange", (X1 - 0.2, GY, GZ), (X1 + 2.0, GY, GZ), 7.4, "rubber", "Leads", seg=32, bevel=0.7, bseg=2)
cyl("grommet_body", (X1 + 1.8, GY, GZ), (X1 + 6.0, GY, GZ), 5.6, "rubber", "Leads", seg=32, r2=5.0, bevel=1.1, bseg=2)

# ================================================================= LEADS
# Red and black battery wires leave the grommet, run into a black heat-shrink joint, and split into
# a thick discharge lead (yellow XT60) and a thin lead (small red plug), as in photo 2.
wire("wire_red", [(X1 + 5.0, GY + 1.9, GZ), (X1 + 13, GY + 2.2, GZ - 0.8), (X1 + 23, GY + 1.2, GZ - 2.6)], 1.8, "red_wire")
wire("wire_black", [(X1 + 5.0, GY - 1.9, GZ), (X1 + 13, GY - 2.2, GZ - 0.8), (X1 + 23, GY - 1.2, GZ - 2.6)], 1.8, "wire")
wire("heatshrink", [(X1 + 20, GY, GZ - 2.2), (X1 + 34, GY, GZ - 4.6), (X1 + 48, GY, GZ - 6.6)], 4.4, "rubber", res=8, ring=4)
THICK_END = Vector((X1 + 82.0, GY - 1.0, GZ - 19.0))
THIN_END = Vector((X1 + 80.0, GY - 0.5, GZ - 2.0))
wire("lead_xt60", [(X1 + 46, GY + 0.8, GZ - 6.6), (X1 + 56, GY + 1.0, GZ - 12.5), (X1 + 70, GY + 0.2, GZ - 17.8), tuple(THICK_END)], 3.0, "wire")
wire("lead_thin", [(X1 + 46, GY - 1.0, GZ - 5.6), (X1 + 58, GY - 0.8, GZ - 3.6), (X1 + 70, GY - 0.6, GZ - 2.4), tuple(THIN_END)], 1.35, "wire")

# ================================================================= CONNECTORS
# XT60 (Amass pattern): 15.8 x 8.2 mm yellow nylon body with two chamfered corners, two gold
# sockets, black heat-shrink boot over the solder cups.
G = "Connectors"
bx = THICK_END.x - 1.0
cy, cz = THICK_END.y, THICK_END.z
cyl("xt60_boot", (bx, cy, cz), (bx + 13.0, cy, cz), 3.6, "rubber", G, seg=28, r2=5.3, bevel=0.6, bseg=2)
xb0, xb1 = bx + 12.0, bx + 28.0
xt_pts = [(-7.9, -4.1), (7.9, -4.1), (7.9, 1.9), (5.7, 4.1), (-5.7, 4.1), (-7.9, 1.9)]
xt = prism_x("xt60_body", [(cy + y, cz + z) for y, z in rounded(xt_pts, [0.8, 0.8, 0.5, 0.5, 0.5, 0.5], 3)],
             xb0, xb1, "xt60", G, bevel=0.35, seg=2)
for k, dy in enumerate((-3.6, 3.6)):
    cut(xt, cyl(f"xt60_hole_{k}", (xb1 - 7.0, cy + dy, cz - 0.2), (xb1 + 1, cy + dy, cz - 0.2), 2.15, seg=24, cutter=True))
    cyl(f"xt60_socket_{k}", (xb1 - 6.8, cy + dy, cz - 0.2), (xb1 - 0.9, cy + dy, cz - 0.2), 2.0, "gold", G, seg=24)
    cyl(f"xt60_socket_bore_{k}", (xb1 - 6.0, cy + dy, cz - 0.2), (xb1 - 0.8, cy + dy, cz - 0.2), 1.45, "rubber", G, seg=20)
# grip ridges on top of the body
for k in range(3):
    x = xb0 + 2.5 + k * 1.6
    box(f"xt60_grip_{k}", x - 0.4, x + 0.4, cy - 5.0, cy + 5.0, cz + 4.0, cz + 4.45, "xt60", G)

# Small red 2-pin plug on the thin lead (JST-RCY style).
rx0 = THIN_END.x - 0.8
ry, rz = THIN_END.y, THIN_END.z
rp = prism_x("red_body", [(ry + y, rz + z) for y, z in rounded([(-3.0, -2.3), (3.0, -2.3), (3.0, 2.3), (-3.0, 2.3)], 0.6, 2)],
             rx0, rx0 + 14.5, "red", G, bevel=0.3, seg=1)
for k, dy in enumerate((-1.25, 1.25)):
    cut(rp, box(f"red_hole_{k}", rx0 + 10.5, rx0 + 15.5, ry + dy - 0.7, ry + dy + 0.7, rz - 0.9, rz + 0.9, cutter=True))
box("red_latch", rx0 + 4.0, rx0 + 9.5, ry - 1.4, ry + 1.4, rz + 2.2, rz + 2.9, "red", G, bevel=0.2, seg=1)

# ================================================================= LABELS (textures)
E = 0.06  # float the decals just off the surface
decal("label_main", "label", (0.0, 0.0, H + E), (1, 0, 0), (0, 1, 0), 122.0, 74.0)
decal("label_qr", "qr", (-93.0, 1.0, H + E), (1, 0, 0), (0, 1, 0), 16.0, 56.0)

# ================================================================= FINALIZE
apply_cuts()
SCALE = 0.001

def finalize():
    dg = bpy.context.evaluated_depsgraph_get()
    buckets = {}
    for ob, g, mk in PARTS:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(Matrix.Scale(SCALE, 4) @ ob.matrix_world)
        buckets.setdefault((g, mk), []).append(me)
    for ob, _, _ in PARTS:
        bpy.data.objects.remove(ob)
    for ob in TEMP:
        bpy.data.objects.remove(ob)
    for c in list(CUT_COLL.children) + [CUT_COLL]:
        bpy.data.collections.remove(c)
    root = bpy.data.objects.new(NAME, None)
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
        nm.materials.clear()
        nm.materials.append(MATS[mk])
        for p in nm.polygons:
            p.material_index = 0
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

def bbox_mm(objs):
    lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    for ob in objs:
        for v in ob.data.vertices:
            lo = Vector(map(min, lo, v.co)); hi = Vector(map(max, hi, v.co))
    return [round((hi[i] - lo[i]) * 1000, 2) for i in range(3)]

root, stats = finalize()
total = sum(stats.values())
print("TRIS", json.dumps(stats, indent=1), "TOTAL", total)
meshes = [o for o in root.children_recursive if o.type == "MESH"]
size_mm = bbox_mm(meshes)
case_mm = bbox_mm([o for o in meshes if o.name in ("Case_MattePlastic", "Case_TexturedPlastic")])
print("SIZE_MM", size_mm, "CASE_MM", case_mm)
with open(os.path.join(OUT, "stats.json"), "w") as fh:
    json.dump({"total_triangles": total, "max_triangles_per_mesh": max(stats.values()),
               "case_size_mm_xyz": case_mm, "size_with_leads_mm_xyz": size_mm, "parts": stats}, fh, indent=1)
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
    scene.cycles.samples = int(os.environ.get("BAT_SAMPLES", "128"))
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
    env.inputs[1].default_value = float(os.environ.get("BAT_ENV", "0.3"))
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes["World Output"]
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(env.outputs[0], mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    # White table for contact shadows. Its colour is pushed up so the lit table reads paper-white
    # like the photo backdrops while shadows stay.
    fm = bpy.data.materials.new("Floor")
    fm.use_nodes = True
    fb = fm.node_tree.nodes["Principled BSDF"]
    fb.inputs["Base Color"].default_value = (1, 1, 1, 1)
    fb.inputs["Roughness"].default_value = 0.9
    # camera-only glow: keeps the table paper-white in frame without lighting the pack from below
    fnt = fm.node_tree
    em = fnt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = float(os.environ.get("BAT_FLOOR_GLOW", "0.75"))
    add = fnt.nodes.new("ShaderNodeAddShader")
    flp = fnt.nodes.new("ShaderNodeLightPath")
    fmix = fnt.nodes.new("ShaderNodeMixShader")
    fnt.links.new(fb.outputs["BSDF"], add.inputs[0])
    fnt.links.new(em.outputs["Emission"], add.inputs[1])
    fnt.links.new(flp.outputs["Is Camera Ray"], fmix.inputs[0])
    fnt.links.new(fb.outputs["BSDF"], fmix.inputs[1])
    fnt.links.new(add.outputs["Shader"], fmix.inputs[2])
    fnt.links.new(fmix.outputs["Shader"], fnt.nodes["Material Output"].inputs["Surface"])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20.0)
    me = bpy.data.meshes.new("floor")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(fm)
    floor = bpy.data.objects.new("floor", me)
    coll.objects.link(floor)
    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit, cd.sensor_width = "HORIZONTAL", 36.0
    cd.clip_start = 0.01
    cam = bpy.data.objects.new("cam", cd)
    coll.objects.link(cam)
    scene.camera = cam
    lights = []
    for name, size in (("key", 0.9), ("fill", 1.0), ("top", 1.2), ("rim", 0.6)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        lo_ = bpy.data.objects.new(name, ld)
        lo_.visible_camera = False   # the softbox in front of the lid must not hide it
        coll.objects.link(lo_)
        lights.append(lo_)
    return cam, lights, floor

def shot(rig, path, loc, res, lens, target, power=1.0, lights=None):
    cam, lamps, _ = rig
    cam.location = Vector(loc)
    right, up, fwd = look_at(cam, target, up=(0, 1, 0) if abs(Vector(loc).z - target[2]) > 0.6 else (0, 0, 1))
    cam.data.type, cam.data.lens = "PERSP", lens
    # big soft studio boxes that follow the camera: key upper-left, fill right, top, rim behind
    rig_l = lights or ((-0.6, 0.6, -0.7, 3.4), (0.8, 0.1, -0.6, 1.2), (0.0, 0.2, 0.9, 2.5), (0.3, 0.7, 0.8, 1.6))
    for lo_, (dr, du, df, e) in zip(lamps, rig_l):
        lo_.location = Vector(target) + right * dr + up * du + fwd * df
        look_at(lo_, target)
        lo_.data.energy = e * power
    k = float(os.environ.get("BAT_RES", "1.0"))
    scene.render.resolution_x, scene.render.resolution_y = int(res[0] * k), int(res[1] * k)
    scene.render.resolution_percentage = 100
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)
    return path

def orbit(target, dist, yaw_deg, elev_deg):
    """Camera position: yaw 0 = looking from -Y towards +Y, positive yaw swings to +X."""
    y, e = math.radians(yaw_deg), math.radians(elev_deg)
    t = Vector(target)
    return tuple(t + dist * Vector((math.sin(y) * math.cos(e), -math.cos(y) * math.cos(e), math.sin(e))))

if DO_RENDER:
    rig = setup_render()
    rd = os.path.join(OUT, "renders")
    os.makedirs(rd, exist_ok=True)
    # Photo 1: straight down on the lid, tilted 5 degrees towards the ribbed -Y side; 85 mm lens.
    t1 = (0.018, 0.001, H * SCALE)
    shot(rig, os.path.join(rd, "photo1_top.png"), orbit(t1, 0.77, 0, 77), (1080, 1080), 85, t1,
         lights=((-0.5, 0.5, 0.1, 1.0), (0.7, -0.2, 0.1, 0.4), (0.32, 0.05, -0.42, 8.0), (0.0, 0.9, 0.5, 1.5)))
    # Photo 2: the pack lying upside down, seen from its plain long side, 28 degrees up, 50 mm lens.
    root.rotation_euler = (math.pi, 0, 0)
    root.location = (0, 0, H * SCALE)
    t2 = (0.039, 0.0, 0.028)
    shot(rig, os.path.join(rd, "photo2_bottom.png"), orbit(t2, 0.735, -6, 34), (1080, 1080), 50, t2)
    root.rotation_euler = (0, 0, 0)
    root.location = (0, 0, 0)
    # Extra views: lid-up 3/4 from the lead end, and the leads close up.
    shot(rig, os.path.join(rd, "hero_34.png"), orbit((0.03, 0, 0.03), 0.62, 38, 32), (1280, 960), 50, (0.03, 0, 0.03))
    shot(rig, os.path.join(rd, "detail_leads.png"), orbit((0.20, 0.045, 0.035), 0.24, 30, 24), (1280, 960), 60, (0.20, 0.045, 0.035))
    for o in [o for o in scene.objects if o.type in ("LIGHT", "CAMERA")] + [scene.objects["floor"]]:
        bpy.data.objects.remove(o)

# ================================================================= EXPORT
if DO_EXPORT:
    # Face Roblox's -Z (LookVector) with the ribbed long side: that is Blender -Y, and Blender +Y
    # becomes -Z under the FBX/glTF axis conversion, so turn the model half a turn.
    root.rotation_euler = (0, 0, math.pi)
    bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backup next to the asset
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}.blend"), relative_remap=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{NAME}.fbx"), object_types={"EMPTY", "MESH"},
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False,
                             bake_anim=False, path_mode="COPY", embed_textures=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f"{NAME}.glb"), export_format="GLB", export_yup=True, export_apply=True)
    print("exported to", OUT)
