"""
build_interiors.py - furnished interiors fitted to the reference images.

Builds, on top of the shell from build_tower.py:
  * UNIT A (A_SW, L10) - room partitions from PLAN-01/PLAN-02, kitchen, living, dining, primary suite with
    bath, bedroom 2, den, bath 2, powder + laundry, balcony set.         refs: UA-01 ... UA-12, DET-01 ... DET-13
  * UNIT B (B_S, L10) - living, linear kitchen + island, glass study, bedroom, bath.   refs: UB-01 ... UB-06
  * LOBBY (L1) - concierge desk, travertine feature wall, double ring chandelier, curved boucle sofa.  AMN-01
  * FITNESS (L2, east wing) - rubber floor, walnut slat ceiling, treadmills, bikes, mirror wall.      AMN-03
  * SKY LOUNGE (L20) + terrace fire lounge - bronze/Calacatta bar, backlit onyx shelving.  AMN-08 / AMN-09
  * PENTHOUSE great room (L18 west) - curved sofa, Calacatta fireplace wall, dining for 10.          PH-01
  * Unit A / B furniture is then INSTANCED (mirrored) onto every typical floor L4-L16, so the whole tower
    looks lived-in from outside at almost no memory cost.

Every furniture piece is a procedural model sized from the DET product sheets (real-world dimensions).
To swap in downloaded high-poly assets later: replace the object, keep its name prefix (e.g. "FURN_sofa").

Normally run through build_all.py. Standalone (adds to an open/loaded shell):
    blender -b blender/out/meridian_massing.blend -P blender/build_interiors.py -- --out blender/out/x.blend
"""
import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import materials_lib  # noqa: E402

SPEC = json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))
M = {}
WARM = (1.0, 0.78, 0.56)


def level_z(level):
    z = 0.0
    for f in SPEC["floors"]:
        if f["level"] == level:
            return z
        z += f["height"]
    raise KeyError(level)


def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


# ----------------------------------------------------------------------------- piece builder
class Piece:
    """One furniture object made of boxes / cylinders / spheres with several materials."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.decor = []          # (kind, local position, size): real decor models placed by asset_swap

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _tag(self, geom, mat):
        mi = self._mi(mat)
        for f in geom:
            f.material_index = mi

    def box(self, mat, c, s):
        before = set(self.bm.faces)
        mtx = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((max(s[0], 1e-4), max(s[1], 1e-4), max(s[2], 1e-4), 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mtx)
        self._tag([f for f in self.bm.faces if f not in before], mat)

    def bb(self, mat, x0, y0, z0, x1, y1, z1):
        self.box(mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))

    def cyl(self, mat, c, r, h, segs=24, r2=None, axis="Z", scale=(1, 1, 1)):
        before = set(self.bm.faces)
        rot = Matrix.Identity(4)
        if axis == "X":
            rot = Matrix.Rotation(math.pi / 2, 4, "Y")
        elif axis == "Y":
            rot = Matrix.Rotation(math.pi / 2, 4, "X")
        mtx = Matrix.Translation(Vector(c)) @ rot @ Matrix.Diagonal((*scale, 1))
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2,
                              depth=h, matrix=mtx)
        self._tag([f for f in self.bm.faces if f not in before], mat)

    def sphere(self, mat, c, r, scale=(1, 1, 1), subdiv=2):
        before = set(self.bm.faces)
        mtx = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((*scale, 1))
        bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=r, matrix=mtx)
        self._tag([f for f in self.bm.faces if f not in before], mat)

    def torus(self, mat, c, R, r, segs=48, tube=10, axis="Z"):
        """Ring in the XY plane (axis="Z"), or standing upright facing Y (axis="Y", mirrors / washer doors)."""
        before = set(self.bm.faces)
        verts = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ring = []
            for j in range(tube):
                b = 2 * math.pi * j / tube
                p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
                if axis == "Y":
                    p = Vector((p.x, p.z, p.y))
                ring.append(self.bm.verts.new(p + Vector(c)))
            verts.append(ring)
        for i in range(segs):
            for j in range(tube):
                a, b = verts[i][j], verts[(i + 1) % segs][j]
                cc, d = verts[(i + 1) % segs][(j + 1) % tube], verts[i][(j + 1) % tube]
                self.bm.faces.new((a, b, cc, d))
        self._tag([f for f in self.bm.faces if f not in before], mat)

    def pleat(self, mat, x0, y0, x1, y1, z0, h, period=0.13, depth=0.07, rows=8):
        """Hanging fabric between two points: a sheet with sine folds (period m, depth m), the hem flaring a little."""
        before = set(self.bm.faces)
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        cols = max(8, int(L / period * 10))
        grid = []
        for j in range(rows + 1):
            t = j / rows                                    # 0 = hem, 1 = top
            amp = depth * (1.0 + 0.35 * (1 - t) ** 2)       # folds open up a little towards the floor
            row = []
            for i in range(cols + 1):
                d = L * i / cols
                o = amp * math.sin(2 * math.pi * d / period)
                row.append(self.bm.verts.new((x0 + ux * d + nx * o, y0 + uy * d + ny * o, z0 + 0.012 + t * (h - 0.012))))
            grid.append(row)
        for j in range(rows):
            for i in range(cols):
                self.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
        self._tag([f for f in self.bm.faces if f not in before], mat)

    def build(self, collection, loc=(0, 0, 0), rot_z=0.0, bevel=0.0, smooth=False):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(M[m])
        ob = bpy.data.objects.new(self.name, me)
        ob.location = loc
        ob.rotation_euler.z = rot_z
        if bevel > 0:
            bv = ob.modifiers.new("Bevel", "BEVEL")
            bv.width, bv.segments, bv.limit_method = bevel, 3, "ANGLE"
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        collection.objects.link(ob)
        rz = Matrix.Rotation(rot_z, 3, "Z")
        for k, (kind, pos, dims) in enumerate(self.decor):
            e = bpy.data.objects.new(f"DECOR_{kind}", None)
            e.empty_display_size = 0.05
            e.location = Vector(loc) + rz @ Vector(pos)
            e.rotation_euler.z = rot_z + (k * 2.399) % (2 * math.pi)    # vary the turn of repeated pieces
            e["swap"], e["swap_dims"] = kind, list(dims)
            collection.objects.link(e)
        return ob


# Real decor models (Poly Haven, downloaded by fetch_assets.py into assets/models/furniture/decor_*): when present,
# the drawn vases / bowls become placeholders that asset_swap replaces with the scanned objects.
def _decor_ready(kind):
    d = os.path.join(ROOT, "assets", "models", "furniture", kind)
    return os.path.isdir(d) and any(f.lower().endswith((".gltf", ".glb", ".blend", ".fbx", ".obj"))
                                    for _, _, fs in os.walk(d) for f in fs)


DECOR = {k: _decor_ready(k) for k in ("decor_vase", "decor_bowl")}


# ----------------------------------------------------------------------------- furniture library (DET sheets)
def sectional_L(col, loc, rot=0, w=3.3, d=2.3):
    """DET-01: low modular sectional in oatmeal boucle on a walnut plinth, chaise on the left."""
    p = Piece("FURN_sofa_sectional")
    p.bb("walnut_millwork", -w / 2, -0.5, 0.0, w / 2, 0.5, 0.08)
    p.bb("walnut_millwork", -w / 2, -d + 0.5, 0.0, -w / 2 + 1.0, -0.5, 0.08)
    p.bb("oatmeal_boucle", -w / 2, -0.5, 0.08, w / 2, 0.5, 0.42)                    # seat base
    p.bb("oatmeal_boucle", -w / 2, -d + 0.5, 0.08, -w / 2 + 1.0, -0.5, 0.42)       # chaise
    p.bb("oatmeal_boucle", -w / 2, 0.22, 0.42, w / 2, 0.5, 0.78)                    # back
    for k in range(3):
        x0 = -w / 2 + 1.0 + k * (w - 1.0) / 3
        p.bb("oatmeal_boucle", x0 + 0.02, -0.46, 0.42, x0 + (w - 1.0) / 3 - 0.02, 0.2, 0.52)
    p.bb("oatmeal_boucle", w / 2 - 0.25, -0.5, 0.42, w / 2, 0.22, 0.62)            # arm
    for (x, z) in ((-0.6, 0.62), (0.4, 0.6), (1.1, 0.62)):
        p.box("oatmeal_linen" if x < 0 else "cognac_leather" if x > 1 else "terracotta_linen", (x, 0.12, z), (0.45, 0.14, 0.4))
    return p.build(col, loc, rot, bevel=0.06)


def sofa_straight(col, loc, rot=0, w=2.6, mat="oatmeal_linen"):
    p = Piece("FURN_sofa")
    p.bb("walnut_millwork", -w / 2, -0.45, 0.0, w / 2, 0.45, 0.08)
    p.bb(mat, -w / 2, -0.45, 0.08, w / 2, 0.45, 0.42)
    p.bb(mat, -w / 2, 0.2, 0.42, w / 2, 0.45, 0.8)
    p.bb(mat, -w / 2, -0.45, 0.42, -w / 2 + 0.22, 0.2, 0.62)
    p.bb(mat, w / 2 - 0.22, -0.45, 0.42, w / 2, 0.2, 0.62)
    return p.build(col, loc, rot, bevel=0.05)


def sofa_curved(col, loc, rot=0, R=1.9, arc=150, mat="oatmeal_boucle", name="FURN_sofa_curved"):
    """AMN-01 / PH-01 curved boucle sofa built from segments along an arc."""
    p = Piece(name)
    n = 9
    for i in range(n):
        a = math.radians(-arc / 2 + arc * (i + 0.5) / n)
        cx, cy = math.sin(a) * R, -math.cos(a) * R + R
        p_mtx = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(a, 4, "Z")
        for (c, s) in (((0, 0, 0.22), (2 * math.pi * R * arc / 360 / n + 0.02, 0.95, 0.44)), ((0, 0.38, 0.6), (2 * math.pi * (R + 0.4) * arc / 360 / n + 0.02, 0.22, 0.4))):
            before = set(p.bm.faces)
            mtx = p_mtx @ Matrix.Translation(Vector(c)) @ Matrix.Diagonal((*s, 1))
            bmesh.ops.create_cube(p.bm, size=1.0, matrix=mtx)
            p._tag([f for f in p.bm.faces if f not in before], mat)
    return p.build(col, loc, rot, bevel=0.07)


def lounge_chair(col, loc, rot=0, ottoman=True, leather="cognac_leather"):
    """DET-02: curved walnut frame + cognac leather cushions (+ ottoman)."""
    p = Piece("FURN_lounge_chair")
    for sx in (-0.36, 0.36):
        p.bb("walnut_millwork", sx - 0.03, -0.4, 0.0, sx + 0.03, -0.34, 0.6)
        p.bb("walnut_millwork", sx - 0.03, 0.3, 0.0, sx + 0.03, 0.36, 0.95)
        p.bb("walnut_millwork", sx - 0.03, -0.4, 0.58, sx + 0.03, 0.36, 0.63)       # arm
    p.bb(leather, -0.33, -0.38, 0.28, 0.33, 0.3, 0.45)
    p.box(leather, (0, 0.33, 0.72), (0.64, 0.16, 0.6))
    if ottoman:
        p.bb(leather, -0.3, -0.95, 0.2, 0.3, -0.55, 0.4)
        for sx in (-0.26, 0.26):
            p.bb("walnut_millwork", sx - 0.02, -0.92, 0.0, sx + 0.02, -0.58, 0.2)
    ob = p.build(col, loc, rot, bevel=0.03)
    ob["swap"] = "lounge_chair_ottoman" if ottoman else "lounge_chair"   # asset_swap.py: real model if downloaded
    return ob


def coffee_table_round(col, loc, r=0.55, h=0.38, mat="travertine_podium"):
    """DET-03 / Gemini UA-01: chunky round travertine table - a thick top with a soft rounded edge over a wide
    drum pedestal, a shadow reveal between them. Scanned honed travertine (pits and veining)."""
    p = Piece("FURN_coffee_table")
    top_t = 0.1
    p.cyl(mat, (0, 0, h - top_t / 2), r, top_t, 64)
    p.cyl(mat, (0, 0, h - top_t - 0.012), r * 0.52, 0.024, 48)                       # shadow reveal
    p.cyl(mat, (0, 0, (h - top_t - 0.024) / 2), r * 0.6, h - top_t - 0.024, 48, r2=r * 0.56)
    return p.build(col, loc, bevel=0.03, smooth=True)


def side_table(col, loc, mat="travertine_furniture"):
    return coffee_table_round(col, loc, 0.25, 0.5, mat)


def block_table(col, loc, rot=0, w=1.4, d=0.8, h=0.36, mat="travertine_furniture"):
    p = Piece("FURN_coffee_table_block")
    p.bb(mat, -w / 2, -d / 2, 0, w / 2, d / 2, h)
    return p.build(col, loc, rot, bevel=0.02)


def dining_set(col, loc, rot=0, L=2.4, W=1.0, seats=6):
    """DET-04: solid walnut table + woven paper-cord oak chairs."""
    p = Piece("FURN_dining_table")
    p.bb("walnut_millwork", -L / 2, -W / 2, 0.72, L / 2, W / 2, 0.76)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.bb("walnut_millwork", sx * (L / 2 - 0.12) - 0.035, sy * (W / 2 - 0.1) - 0.035, 0, sx * (L / 2 - 0.12) + 0.035, sy * (W / 2 - 0.1) + 0.035, 0.72)
    t = p.build(col, loc, rot, bevel=0.008)
    per_side = seats // 2
    for side in (-1, 1):
        for k in range(per_side):
            x = -L / 2 + L * (k + 0.5) / per_side
            lx, ly = x, side * (W / 2 + 0.25)
            c, s = math.cos(rot), math.sin(rot)
            chair(col, (loc[0] + lx * c - ly * s, loc[1] + lx * s + ly * c, loc[2]), rot + (0 if side < 0 else math.pi))
    return t


def chair(col, loc, rot=0, mat="white_oak_furniture", seat="jute_rug"):
    p = Piece("FURN_chair")
    for sx in (-0.2, 0.2):
        for sy in (-0.2, 0.2):
            p.bb(mat, sx - 0.018, sy - 0.018, 0, sx + 0.018, sy + 0.018, 0.45)
    p.bb(seat, -0.22, -0.22, 0.43, 0.22, 0.22, 0.47)
    p.bb(mat, -0.22, -0.24, 0.47, 0.22, -0.2, 0.8)
    p.bb(mat, -0.22, -0.24, 0.62, 0.22, -0.2, 0.67)
    return p.build(col, loc, rot + math.pi, bevel=0.005)


def bed(col, loc, rot=0, w=1.95, l=2.1, bedding="bedding_ivory", accent="oatmeal_linen", headboard_w=3.4, nightstands=True,
        frame="walnut_millwork", head_mat="oatmeal_linen", head_h=1.25, stand_mat="walnut_millwork", lamp_base="white_ceramic"):
    """DET-05: platform bed, headboard, layered bedding with a knitted throw, nightstands with gourd lamps."""
    p = Piece("FURN_bed")
    p.bb(frame, -w / 2 - 0.1, -l, 0.0, w / 2 + 0.1, 0.0, 0.32)
    p.bb(bedding, -w / 2, -l + 0.05, 0.32, w / 2, -0.05, 0.58)
    p.bb(bedding, -w / 2 - 0.03, -l + 0.03, 0.2, w / 2 + 0.03, -0.25, 0.56)          # duvet drop
    p.bb(accent, -w / 2 - 0.05, -l + 0.02, 0.36, w / 2 + 0.05, -l + 0.75, 0.62)      # throw over the foot
    for sx in (-0.45, 0.45):
        p.box(bedding, (sx * w / 1.95, -0.3, 0.72), (0.72, 0.2, 0.42))
        p.box(bedding, (sx * w / 1.95, -0.45, 0.68), (0.66, 0.18, 0.36))
        p.box(accent, (sx * w / 3.2, -0.6, 0.66), (0.45, 0.14, 0.32))
    if headboard_w:
        p.bb(head_mat, -headboard_w / 2, 0.0, 0.0, headboard_w / 2, 0.12, head_h)
    if nightstands:                    # separate object: stays when a real bed model replaces the bed
        ns = Piece("FURN_nightstands")
        for sx in (-1, 1):
            x = sx * (w / 2 + 0.38)
            ns.bb(stand_mat, x - 0.28, -0.42, 0.42, x + 0.28, 0.0, 0.6)
            table_lamp(ns, x - sx * 0.05, -0.2, 0.6, lamp_base, 0.52)
            book_stack(ns, x + sx * 0.12, -0.25, 0.6, 2, 0.18, 0.14)
        ns.build(col, loc, rot, bevel=0.03)
    ob = p.build(col, loc, rot, bevel=0.03)
    ob["swap_anchor"] = "back"         # origin is the headboard wall: a real bed goes in front of it, not across it
    return ob


def bench(col, loc, rot=0, w=1.4):
    p = Piece("FURN_bench")
    p.bb("cognac_leather", -w / 2, -0.22, 0.32, w / 2, 0.22, 0.45)
    for sx in (-1, 1):
        p.bb("walnut_millwork", sx * (w / 2 - 0.08) - 0.03, -0.18, 0, sx * (w / 2 - 0.08) + 0.03, 0.18, 0.32)
    return p.build(col, loc, rot, bevel=0.02)


def stool(col, loc, rot=0, seat_h=0.66):
    """DET-06: boucle counter stool on brushed-brass legs."""
    p = Piece("FURN_stool")
    for sx in (-0.18, 0.18):
        for sy in (-0.18, 0.18):
            p.bb("brushed_brass", sx - 0.012, sy - 0.012, 0, sx + 0.012, sy + 0.012, seat_h)
    p.bb("brushed_brass", -0.18, -0.19, 0.25, 0.18, -0.17, 0.27)
    p.cyl("oatmeal_boucle", (0, 0, seat_h + 0.04), 0.22, 0.09, 24)
    p.box("oatmeal_boucle", (0, 0.17, seat_h + 0.2), (0.4, 0.07, 0.25))
    return p.build(col, loc, rot, bevel=0.02)


def rug(col, loc, w, d, rot=0, mat="jute_rug"):
    p = Piece("FURN_rug")
    p.bb(mat, -w / 2, -d / 2, 0, w / 2, d / 2, 0.012)
    return p.build(col, loc, rot)


def pendant_drum(col, loc, r=0.35, drop=0.9):
    p = Piece("LIGHT_pendant_drum")
    p.cyl("brushed_brass", (0, 0, drop / 2), 0.004, drop, 6)
    p.cyl("lamp_shade_glow", (0, 0, 0), r, 0.18, 32)
    p.cyl("lamp_shade_glow", (0, 0, -0.17), r * 0.8, 0.16, 32)
    return p.build(col, loc)


def pendant_linear(col, loc, rot=0, L=1.2, drop=0.8):
    p = Piece("LIGHT_pendant_linear")
    for sx in (-L / 2 + 0.1, L / 2 - 0.1):
        p.cyl("brushed_brass", (sx, 0, drop / 2), 0.003, drop, 6)
    p.bb("brushed_brass", -L / 2, -0.025, -0.02, L / 2, 0.025, 0.03)
    p.bb("led_warm", -L / 2 + 0.03, -0.015, -0.025, L / 2 - 0.03, 0.015, -0.02)
    return p.build(col, loc, rot)


def pendant_globe(col, loc, r=0.13, drop=0.9):
    p = Piece("LIGHT_pendant_globe")
    p.cyl("brushed_brass", (0, 0, drop / 2), 0.004, drop, 6)
    p.sphere("lamp_shade_glow", (0, 0, 0), r)
    p.cyl("brushed_brass", (0, 0, r * 0.6), r * 0.7, 0.08, 24, r2=0.02)
    ob = p.build(col, loc, smooth=True)
    ob["swap"], ob["swap_top"] = "pendant_globe", drop    # real model hangs from the same ceiling point
    return ob


def olive_tree(col, loc, h=2.2, pot_r=0.32):
    p = Piece("PLANT_olive_tree")
    p.cyl("white_ceramic", (0, 0, 0.25), pot_r, 0.5, 24, r2=pot_r * 0.85)
    for k, (dx, dy) in enumerate(((0, 0), (0.05, 0.04), (-0.05, 0.03))):
        p.cyl("palm_trunk", (dx, dy, 0.5 + h * 0.3), 0.03, h * 0.6, 8)
    import random
    rnd = random.Random(int(loc[0] * 100 + loc[1] * 10))
    for i in range(9):
        p.sphere("olive_crown", (rnd.uniform(-0.35, 0.35), rnd.uniform(-0.35, 0.35), 0.5 + h * 0.62 + rnd.uniform(-0.2, 0.35)),
                 rnd.uniform(0.22, 0.34), subdiv=1)
    return p.build(col, loc, smooth=True)


def art(col, loc, rot, w=1.2, h=1.0, palette=("terracotta_linen", "oatmeal_linen", "jute_rug")):
    p = Piece("DECOR_art")
    p.bb("walnut_millwork", -w / 2, -0.02, -h / 2, w / 2, 0.02, h / 2)
    p.bb(palette[1], -w / 2 + 0.03, -0.03, -h / 2 + 0.03, w / 2 - 0.03, 0.0, h / 2 - 0.03)
    p.bb(palette[0], -w / 2 + 0.15, -0.035, -h / 2 + 0.2, w * 0.05, -0.03, h / 2 - 0.15)
    p.bb(palette[2], -w * 0.1, -0.034, -h / 2 + 0.12, w / 2 - 0.12, -0.03, 0.05)
    return p.build(col, loc, rot)


def curtains(col, x0, y0, x1, y1, z0, h, name="DECOR_sheers", stack=1.1):
    """Ceiling-track oatmeal linen sheers, OPEN: floor-to-ceiling pleated panels gathered at each end of the window
    line (as in the Gemini UA-01 / UA-03 / UA-08 images), plus the bronze ceiling track over the full length.
    The fabric is a real folded sheet with a translucent sheer material (light glows through it)."""
    p = Piece(name)
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux                                           # move the line 0.12 m into the room (towards the
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2                      # plate centre) so the folds clear the glass
    if nx * -cx + ny * -cy < 0:
        nx, ny = -nx, -ny
    x0, y0, x1, y1 = x0 + nx * 0.12, y0 + ny * 0.12, x1 + nx * 0.12, y1 + ny * 0.12
    st = min(stack, L * 0.3)
    for s0 in (0.0, L - st):                                   # two gathered panels
        p.pleat("sheer_linen", x0 + ux * s0, y0 + uy * s0, x0 + ux * (s0 + st), y0 + uy * (s0 + st), z0, h - 0.02)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    along_x = abs(x1 - x0) > abs(y1 - y0)
    p.box("dark_bronze_metal", (cx, cy, z0 + h + 0.0), (L if along_x else 0.04, 0.04 if along_x else L, 0.025))
    ob = p.build(col, smooth=True)
    ob.visible_shadow = True
    return ob


# --- styling pieces matched to the AI-finished gallery images (gallery/*.jpg, docs/07)
def cane_chair(col, loc, rot=0, frame="white_oak_furniture", name="FURN_cane_chair"):
    """UA-01 / PH-01 / UB-01 dining: bentwood frame, woven cane back panel and rush seat. Faces -Y locally."""
    p = Piece(name)
    for sx in (-0.21, 0.21):
        p.bb(frame, sx - 0.017, -0.21, 0, sx + 0.017, -0.18, 0.46)               # front legs
        p.bb(frame, sx - 0.017, 0.18, 0, sx + 0.017, 0.22, 0.86)                 # back legs run up into the back
    p.bb(frame, -0.23, -0.23, 0.43, 0.23, 0.23, 0.47)                            # seat frame
    p.bb("rattan_cane", -0.2, -0.2, 0.465, 0.2, 0.2, 0.475)
    p.bb(frame, -0.22, 0.19, 0.84, 0.22, 0.23, 0.88)                             # top rail
    p.bb("rattan_cane", -0.19, 0.2, 0.55, 0.19, 0.215, 0.84)                     # cane back panel
    p.bb(frame, -0.21, -0.19, 0.2, 0.21, -0.17, 0.22)
    return p.build(col, loc, rot, bevel=0.006)


def dining_cane(col, loc, rot=0, L=2.4, W=1.0, seats=6, frame="white_oak_furniture"):
    """Walnut dining table (UA-01 / PH-01) with cane chairs on both long sides."""
    p = Piece("FURN_dining_table")
    p.bb("walnut_millwork", -L / 2, -W / 2, 0.72, L / 2, W / 2, 0.77)
    for sx in (-1, 1):
        p.bb("walnut_millwork", sx * (L / 2 - 0.3) - 0.05, -W / 2 + 0.12, 0, sx * (L / 2 - 0.3) + 0.05, W / 2 - 0.12, 0.72)
    p.bb("walnut_millwork", -L / 2 + 0.3, -0.04, 0.12, L / 2 - 0.3, 0.04, 0.2)
    t = p.build(col, loc, rot, bevel=0.01)
    per_side = seats // 2
    c, s = math.cos(rot), math.sin(rot)
    for side in (-1, 1):
        for k in range(per_side):
            lx, ly = -L / 2 + L * (k + 0.5) / per_side, side * (W / 2 + 0.28)
            cane_chair(col, (loc[0] + lx * c - ly * s, loc[1] + lx * s + ly * c, loc[2]), rot + (math.pi if side < 0 else 0), frame)
    return t


def lantern_pendant(col, loc, r=0.26, drop=0.7):
    """UA-01 dining: two stacked paper lanterns."""
    p = Piece("LIGHT_paper_lantern")
    p.cyl("brushed_brass", (0, 0, drop / 2 + 0.1), 0.004, drop + 0.2, 6)
    p.sphere("paper_shade_glow", (0, 0, 0), r, scale=(1, 1, 0.62), subdiv=3)
    p.sphere("paper_shade_glow", (0, 0, -r * 1.05), r * 0.82, scale=(1, 1, 0.6), subdiv=3)
    return p.build(col, loc, smooth=True)


def rattan_pendant(col, loc, r=0.28, drop=0.8):
    """UA-05 / UB-01: woven rattan dome."""
    p = Piece("LIGHT_rattan_pendant")
    p.cyl("brushed_brass", (0, 0, drop / 2 + 0.15), 0.004, drop, 6)
    p.cyl("rattan_cane", (0, 0, 0.08), r, 0.3, 32, r2=r * 0.25)
    p.cyl("paper_shade_glow", (0, 0, -0.06), r * 0.9, 0.01, 32)
    return p.build(col, loc, smooth=True)


def linen_pendant(col, loc, rot=0, L=1.6, drop=0.9):
    """PH-01 dining: long rectangular linen shade."""
    p = Piece("LIGHT_linen_pendant")
    for sx in (-L / 2 + 0.15, L / 2 - 0.15):
        p.cyl("dark_bronze_metal", (sx, 0, drop / 2 + 0.15), 0.003, drop, 6)
    p.bb("lamp_shade_glow", -L / 2, -0.18, -0.15, L / 2, 0.18, 0.15)
    return p.build(col, loc, rot, bevel=0.01)


def table_lamp(p, x, y, z, base="white_ceramic", h=0.55):
    """Ceramic gourd lamp with linen shade, drawn into an existing Piece at (x, y, z) = base bottom."""
    p.sphere(base, (x, y, z + h * 0.22), h * 0.2, scale=(1, 1, 1.15))
    p.cyl("brushed_brass", (x, y, z + h * 0.55), 0.008, h * 0.3, 8)
    p.cyl("lamp_shade_glow", (x, y, z + h * 0.82), h * 0.24, h * 0.3, 28, r2=h * 0.18)


def vase_branches(p, x, y, z, h=0.55, vase="white_ceramic"):
    """Ceramic vase with a few olive branches (decor on islands, consoles, tables)."""
    if DECOR["decor_vase"]:
        p.decor.append(("decor_vase", (x, y, z), (0.2, 0.2, 0.3 + 0.25 * h)))
        return
    p.sphere(vase, (x, y, z + 0.1), 0.09, scale=(1, 1, 1.2))
    for k in range(5):
        a = k * 2.4
        dx, dy = math.cos(a) * 0.06, math.sin(a) * 0.06
        p.cyl("palm_trunk", (x + dx * 0.5, y + dy * 0.5, z + 0.2 + h * 0.3), 0.004, h * 0.6, 5)
        for j in range(3):
            p.sphere("olive_crown", (x + dx * (1 + j), y + dy * (1 + j), z + 0.25 + h * (0.35 + 0.2 * j)), 0.035, subdiv=1)


def bowl(p, x, y, z, r=0.16, mat="walnut_millwork"):
    if DECOR["decor_bowl"]:
        p.decor.append(("decor_bowl", (x, y, z), (2 * r, 2 * r, 0.06)))
        return
    p.cyl(mat, (x, y, z + 0.04), r, 0.08, 28, r2=r * 0.6)


def book_stack(p, x, y, z, n=3, w=0.28, d=0.2):
    cols = ("oatmeal_linen", "terracotta_linen", "bedding_ivory", "olive_velvet", "cognac_leather")
    for k in range(n):
        p.bb(cols[(k + int(x * 10)) % len(cols)], x - w / 2 + k * 0.01, y - d / 2, z + k * 0.035, x + w / 2 - k * 0.01, y + d / 2, z + (k + 1) * 0.035)


def credenza(col, loc, rot=0, w=1.8, top="walnut_millwork", lamp=False, name="FURN_credenza"):
    """UA-01 / UB-01 / PH-01: low floating walnut sideboard with fluted doors and styled top. Wall at y=0, faces -Y."""
    p = Piece(name)
    p.bb("walnut_millwork", -w / 2, -0.45, 0.12, w / 2, 0.0, 0.78)
    p.bb(top, -w / 2 - 0.01, -0.46, 0.78, w / 2 + 0.01, 0.0, 0.81)
    n = max(3, int(w / 0.06))
    for k in range(n):
        x = -w / 2 + (k + 0.5) * w / n
        p.bb("walnut_millwork", x - 0.012, -0.465, 0.16, x + 0.012, -0.45, 0.74)   # fluting
    for sx in (-1, 1):
        p.bb("walnut_millwork", sx * (w / 2 - 0.1) - 0.02, -0.4, 0, sx * (w / 2 - 0.1) + 0.02, -0.05, 0.12)
    vase_branches(p, -w / 2 + 0.3, -0.22, 0.81, 0.5)
    bowl(p, 0.1, -0.24, 0.81, 0.18)
    book_stack(p, w / 2 - 0.35, -0.22, 0.81)
    if lamp:
        table_lamp(p, w / 2 - 0.3, -0.22, 0.81 + 0.105)
    return p.build(col, loc, rot, bevel=0.004)


def channel_headboard(col, x0, x1, y, z, h=2.55, depth=0.1, flank=0.75, face=-1):
    """UA-03: full-height channel-tufted linen headboard panel framed by walnut panels on a walnut wall.
    Wall plane at y, panel faces `face` (-1 = -Y)."""
    p = Piece("DECOR_channel_headboard")
    w = x1 - x0
    ya, yb = sorted((y, y + face * 0.04))
    p.bb("walnut_millwork", x0, ya, 0, x1, yb, h + 0.3)
    cx0, cx1 = x0 + flank, x1 - flank
    n = 7
    for k in range(n):
        za, zb = 0.5 + k * (h - 0.5) / n, 0.5 + (k + 1) * (h - 0.5) / n
        c0, c1 = sorted((y + face * 0.04, y + face * depth))
        p.bb("oatmeal_linen", cx0, c0, za + 0.012, cx1, c1, zb - 0.012)
    ob = p.build(col, (0, 0, z), bevel=0.03)
    return ob


def floating_nightstands(col, cx, y, z, bed_w, face=-1, mat="walnut_millwork", lamp_base="white_ceramic"):
    """UA-03 / UA-05: wall-hung nightstands with a drawer, gourd lamp, book; either side of a bed centred at cx."""
    p = Piece("FURN_nightstands")
    for sx in (-1, 1):
        x = cx + sx * (bed_w / 2 + 0.36)
        ya, yb = sorted((y, y + face * 0.42))
        p.bb(mat, x - 0.28, ya, 0.4, x + 0.28, yb, 0.58)
        table_lamp(p, x - sx * 0.06, y + face * 0.2, 0.58, lamp_base, 0.5)
        book_stack(p, x + sx * 0.12, y + face * 0.25, 0.58, 2, 0.18, 0.14)
    return p.build(col, (0, 0, z), bevel=0.006)


def gallery_frames(col, loc, rot=0, cols_=2, rows=2, fw=0.42, fh=0.52, gap=0.12):
    """UA-05: grid of framed abstract prints (terracotta / ochre / cream)."""
    p = Piece("DECOR_gallery_wall")
    pal = (("art_cream", "art_rust", "art_ochre"), ("art_cream", "terracotta_linen", "jute_rug"),
           ("art_cream", "art_ochre", "art_rust"), ("art_cream", "jute_rug", "terracotta_linen"))
    k = 0
    for r in range(rows):
        for c in range(cols_):
            x = (c - (cols_ - 1) / 2) * (fw + gap) + (0.08 if r else -0.05)
            zc = (r - (rows - 1) / 2) * (fh + gap) * -1
            a, b, cc = pal[k % 4]
            p.bb("white_oak_furniture", x - fw / 2, -0.03, zc - fh / 2, x + fw / 2, 0, zc + fh / 2)
            p.bb(a, x - fw / 2 + 0.05, -0.035, zc - fh / 2 + 0.05, x + fw / 2 - 0.05, -0.03, zc + fh / 2 - 0.05)
            p.cyl(b, (x - 0.04, -0.038, zc + 0.05), 0.11, 0.004, 24, axis="Y")
            p.bb(cc, x - 0.02, -0.04, zc - fh / 2 + 0.1, x + fw / 2 - 0.1, -0.036, zc - 0.05)
            k += 1
    return p.build(col, loc, rot)


def abstract_art(col, loc, rot=0, w=1.6, h=1.1, name="DECOR_art_large"):
    """UA-01 / PH-01: large layered abstract canvas in rust, ochre and cream (thin oak float frame)."""
    p = Piece(name)
    p.bb("white_oak_furniture", -w / 2, -0.03, -h / 2, w / 2, 0, h / 2)
    p.bb("art_cream", -w / 2 + 0.03, -0.04, -h / 2 + 0.03, w / 2 - 0.03, -0.03, h / 2 - 0.03)
    blocks = ((-0.42, 0.1, 0.5, 0.6, "art_rust"), (0.05, -0.15, 0.55, 0.45, "art_ochre"), (0.3, 0.2, 0.4, 0.4, "jute_rug"),
              (-0.2, -0.3, 0.5, 0.25, "terracotta_linen"), (0.4, -0.3, 0.3, 0.25, "oatmeal_linen"))
    for k, (cx, cz, bw, bh, m) in enumerate(blocks):
        p.bb(m, w * cx - w * bw / 2, -0.042 - k * 0.001, h * cz - h * bh / 2, w * cx + w * bw / 2, -0.04 - k * 0.001, h * cz + h * bh / 2)
    return p.build(col, loc, rot)


def potted_olive(col, loc, h=2.2, pot_r=0.34, pot="terracotta_pot"):
    """Olive tree in a terracotta (or stone) pot, as in UA-01 / UA-08 / PH-01."""
    import random
    rnd = random.Random(int(loc[0] * 100 + loc[1] * 10))
    p = Piece("PLANT_olive_tree")
    p.cyl(pot, (0, 0, pot_r * 0.75), pot_r, pot_r * 1.5, 32, r2=pot_r * 1.12)
    p.cyl(pot, (0, 0, pot_r * 1.52), pot_r * 1.16, 0.06, 32)
    p.cyl("palm_skirt", (0, 0, pot_r * 1.5), pot_r * 1.05, 0.02, 24)
    for k in range(3):
        a = k * 2.1
        lean = 0.12
        p.cyl("palm_trunk", (math.cos(a) * lean * 0.5, math.sin(a) * lean * 0.5, pot_r * 1.5 + h * 0.25), 0.035 - k * 0.006, h * 0.5, 8)
    top = pot_r * 1.5 + h * 0.45
    for i in range(16):
        a = rnd.uniform(0, 2 * math.pi)
        rr = rnd.uniform(0.0, 0.45) * h / 2.2
        p.sphere("olive_crown", (math.cos(a) * rr, math.sin(a) * rr, top + rnd.uniform(0.0, 0.55) * h / 2.2), rnd.uniform(0.14, 0.24) * h / 2.2,
                 scale=(1, 1, 0.75), subdiv=2)
    return p.build(col, loc, smooth=True)


def agave_pot(col, loc, r=0.26):
    p = Piece("PLANT_agave")
    p.cyl("terracotta_pot", (0, 0, r * 0.6), r, r * 1.2, 24, r2=r * 1.1)
    for k in range(14):
        a = k * 2 * math.pi / 14 + (0.3 if k % 2 else 0)
        tilt = 0.5 if k % 2 else 0.9
        for j in range(4):
            t = (j + 1) / 4
            p.sphere("agave_leaf", (math.cos(a) * 0.35 * t * tilt, math.sin(a) * 0.35 * t * tilt, r * 1.2 + 0.45 * t * (1.1 - tilt * 0.6)),
                     0.05 * (1.2 - t * 0.6), subdiv=1)
    return p.build(col, loc, smooth=True)


def grand_piano(col, loc, rot=0):
    """PH-01: mahogany grand piano, lid propped open. Keyboard on the -Y side locally."""
    p = Piece("FURN_grand_piano")
    # case outline: rectangle + rounded tail (stacked cylinders scaled)
    p.bb("piano_mahogany", -0.75, -0.9, 0.62, 0.75, 0.3, 0.98)
    p.cyl("piano_mahogany", (0.15, 0.3, 0.8), 1.0, 0.36, 40, scale=(0.6, 0.8, 1))
    p.bb("bedding_ivory", -0.7, -1.05, 0.72, 0.7, -0.9, 0.75)                     # keys
    p.bb("black_glass", -0.7, -0.98, 0.75, 0.7, -0.92, 0.77)
    p.bb("piano_mahogany", -0.75, -1.08, 0.62, 0.75, -0.9, 0.72)
    for (x, y) in ((-0.65, -0.8), (0.65, -0.8), (0.3, 0.9)):
        p.cyl("piano_mahogany", (x, y, 0.31), 0.05, 0.62, 12)
    # propped lid (tilted slab)
    p.cyl("piano_mahogany", (0.15, 0.0, 1.4), 0.02, 0.85, 6)
    ob = p.build(col, loc, rot, bevel=0.01, smooth=False)
    q = Piece("FURN_grand_piano_lid")
    q.bb("piano_mahogany", -0.75, -0.6, -0.015, 0.75, 1.0, 0.015)
    lo = q.build(col, (0, 0, 0))
    lo.parent = ob
    lo.location = (0.0, -0.3, 1.0)
    lo.rotation_euler = (0, -0.55, 0)
    s = Piece("FURN_piano_bench")
    s.bb("cognac_leather", -0.45, -0.18, 0.46, 0.45, 0.18, 0.52)
    for sx in (-0.4, 0.4):
        s.bb("piano_mahogany", sx - 0.03, -0.15, 0, sx + 0.03, 0.15, 0.46)
    c, sn = math.cos(rot), math.sin(rot)
    s.build(col, (loc[0] + 1.45 * sn, loc[1] - 1.45 * c, loc[2]), rot, bevel=0.01)
    return ob


def range_hood(col, loc, w=0.95, top_z=2.9, bottom_z=1.75, depth=0.55, face=-1):
    """UA-02 / UB-02: tapered plaster hood (a frustum from a w x depth base to a narrow chimney). Wall at y=loc[1]."""
    me = bpy.data.meshes.new("FURN_plaster_hood")
    tw, td, kz = w * 0.55, depth * 0.5, bottom_z + 0.12
    V = [(-w / 2, 0, bottom_z), (w / 2, 0, bottom_z), (w / 2, face * depth, bottom_z), (-w / 2, face * depth, bottom_z),
         (-w / 2, 0, kz), (w / 2, 0, kz), (w / 2, face * depth, kz), (-w / 2, face * depth, kz),
         (-tw / 2, 0, top_z), (tw / 2, 0, top_z), (tw / 2, face * td, top_z), (-tw / 2, face * td, top_z)]
    F = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
         (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11), (8, 9, 10, 11)]
    if face > 0:
        F = [tuple(reversed(f)) for f in F]
    me.from_pydata(V, [], F)
    me.materials.append(M["warm_plaster_walls"])
    ob = bpy.data.objects.new("FURN_plaster_hood", me)
    ob.location = loc
    bv = ob.modifiers.new("Bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method = 0.02, 3, "ANGLE"
    col.objects.link(ob)
    return ob


def open_shelves(col, x0, x1, y, z, levels=(1.2, 1.55), face=-1, mat="walnut_millwork", depth=0.26):
    """Open walnut shelves on a marble splash with ceramics (UA-02 / UB-02)."""
    import random
    rnd = random.Random(int(x0 * 31))
    p = Piece("FURN_open_shelves")
    for lv in levels:
        ya, yb = sorted((y, y + face * depth))
        p.bb(mat, x0, ya, lv, x1, yb, lv + 0.04)
        x = x0 + 0.12
        while x < x1 - 0.12:
            r = rnd.uniform(0.04, 0.08)
            if rnd.random() < 0.5:
                p.cyl("white_ceramic", (x, y + face * 0.13, lv + 0.04 + r * 1.3), r, r * 2.6, 18)
            else:
                bowl(p, x, y + face * 0.13, lv + 0.04, r + 0.03, rnd.choice(("white_ceramic", "terracotta_pot", "walnut_millwork")))
            x += r * 2 + rnd.uniform(0.08, 0.2)
    return p.build(col, (0, 0, z))


def fluted_stool(col, loc, rot=0, seat_h=0.66, legs="walnut_millwork"):
    """UA-02 / UB-02: rounded boucle counter stool with a curved back on walnut legs."""
    p = Piece("FURN_stool")
    for sx in (-0.17, 0.17):
        for sy in (-0.17, 0.17):
            p.bb(legs, sx - 0.016, sy - 0.016, 0, sx + 0.016, sy + 0.016, seat_h)
    p.bb(legs, -0.17, -0.18, 0.24, 0.17, -0.16, 0.27)
    p.cyl("oatmeal_boucle", (0, 0, seat_h + 0.05), 0.23, 0.1, 28)
    p.cyl("oatmeal_boucle", (0, 0.12, seat_h + 0.25), 0.21, 0.32, 28, scale=(1, 0.42, 1))
    return p.build(col, loc, rot, bevel=0.03, smooth=True)


def tub_stool(col, loc):
    """UA-04: little teak stool by the tub with rolled towels."""
    p = Piece("DECOR_tub_stool")
    p.bb("teak", -0.2, -0.13, 0.38, 0.2, 0.13, 0.43)
    for sx in (-0.15, 0.15):
        p.bb("teak", sx - 0.025, -0.1, 0, sx + 0.025, 0.1, 0.38)
    for k in range(2):
        p.cyl("towel_white", (-0.05 + k * 0.1, 0, 0.5), 0.065, 0.3, 16, axis="Y")
    p.cyl("towel_white", (0, 0, 0.62), 0.06, 0.28, 16, axis="Y")
    return p.build(col, loc, bevel=0.01, smooth=True)


def floor_lamp(col, loc, h=1.55):
    p = Piece("LIGHT_floor_lamp")
    p.cyl("brushed_brass", (0, 0, 0.01), 0.15, 0.02, 24)
    p.cyl("brushed_brass", (0, 0, h / 2), 0.01, h, 8)
    p.cyl("lamp_shade_glow", (0, 0, h), 0.2, 0.28, 28, r2=0.16)
    return p.build(col, loc)


def obox(p, mat, c, s, ang):
    """Box rotated about Z by `ang`, drawn into Piece p."""
    before = set(p.bm.faces)
    mtx = Matrix.Translation(Vector(c)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Diagonal((max(s[0], 1e-4), max(s[1], 1e-4), max(s[2], 1e-4), 1))
    bmesh.ops.create_cube(p.bm, size=1.0, matrix=mtx)
    p._tag([f for f in p.bm.faces if f not in before], mat)


def sofa_round(col, loc, rot=0, R=1.7, arc=140, mat="oatmeal_boucle", name="FURN_sofa_curved", pillows=True):
    """UA-01 / PH-01 curved boucle sofa: seat faces the centre of the curve (local +Y), back on the outer arc."""
    p = Piece(name)
    n = 12
    seg = math.radians(arc) / n
    for i in range(n):
        a = math.radians(-arc / 2) + seg * (i + 0.5)
        sx, sy = math.sin(a), -math.cos(a)                    # outward direction from the centre (0, R)
        for (rad, d, z0, z1) in ((R, 0.9, 0.08, 0.44), (R + 0.36, 0.26, 0.44, 0.78)):
            c = (sx * rad, R + sy * rad, (z0 + z1) / 2)
            obox(p, mat, c, (seg * rad + 0.03, d, z1 - z0), a)
        obox(p, "walnut_millwork", (sx * (R + 0.05), R + sy * (R + 0.05), 0.04), (seg * R + 0.02, 0.7, 0.08), a)
    for side in (-1, 1):                                        # rounded arm ends
        a = side * math.radians(arc / 2)
        sx, sy = math.sin(a), -math.cos(a)
        p.cyl(mat, (sx * (R + 0.1), R + sy * (R + 0.1), 0.33), 0.32, 0.5, 20)
    if pillows:
        for k, a in enumerate((-0.45, -0.15, 0.2, 0.5)):
            sx, sy = math.sin(a), -math.cos(a)
            obox(p, ("oatmeal_linen", "bedding_ivory", "terracotta_linen", "oatmeal_linen")[k],
                 (sx * (R + 0.15), R + sy * (R + 0.15), 0.62), (0.45, 0.16, 0.4), a + (0.15 if k % 2 else -0.1))
    return p.build(col, loc, rot, bevel=0.06, smooth=True)


def tub_chair(col, loc, rot=0, mat="cognac_leather"):
    """AMN-08: swivel tub chair (rounded back wrapping the seat). Faces -Y locally."""
    p = Piece("FURN_tub_chair")
    p.cyl("dark_bronze_metal", (0, 0, 0.02), 0.28, 0.04, 24)
    p.cyl("dark_bronze_metal", (0, 0, 0.12), 0.04, 0.2, 12)
    p.cyl(mat, (0, 0, 0.32), 0.38, 0.22, 28)
    n = 12
    for i in range(n):
        t = math.radians(-25 + 230 * (i + 0.5) / n)               # wraps the back (+Y) and both sides
        hh = 0.28 + 0.16 * max(0.0, math.sin(t))
        obox(p, mat, (math.cos(t) * 0.33, math.sin(t) * 0.33, 0.43 + hh / 2), (0.2, 0.12, hh), t + math.pi / 2)
    return p.build(col, loc, rot, bevel=0.04, smooth=True)


def bar_stool(col, loc, rot=0, seat_h=0.76, mat="cognac_leather"):
    """AMN-08: tall leather bar stool with a low back on walnut legs. Faces -Y locally (back at +Y)."""
    p = Piece("FURN_bar_stool")
    for sx in (-0.17, 0.17):
        for sy in (-0.17, 0.17):
            p.bb("walnut_millwork", sx - 0.017, sy - 0.017, 0, sx + 0.017, sy + 0.017, seat_h)
    p.bb("brushed_brass", -0.18, -0.19, 0.3, 0.18, -0.17, 0.32)
    p.bb(mat, -0.22, -0.21, seat_h, 0.22, 0.21, seat_h + 0.08)
    p.bb(mat, -0.21, 0.15, seat_h + 0.08, 0.21, 0.22, seat_h + 0.38)
    return p.build(col, loc, rot, bevel=0.025)


def stone_column(col, x, y, z, h, r=0.45, mat="travertine_podium"):
    p = Piece("DECOR_travertine_column")
    p.bb(mat, x - r, y - r, z, x + r, y + r, z + h)
    return p.build(col, bevel=0.01)


def downlights(col, x0, y0, x1, y1, z, step=1.6):
    """Recessed warm downlights (emissive discs) on a grid, as in PH-01 / UA-03."""
    p = Piece("LIGHT_downlights")
    nx, ny = max(1, int((x1 - x0) / step)), max(1, int((y1 - y0) / step))
    for i in range(nx):
        for j in range(ny):
            x = x0 + (i + 0.5) * (x1 - x0) / nx
            y = y0 + (j + 0.5) * (y1 - y0) / ny
            p.cyl("led_warm", (x, y, z), 0.045, 0.01, 16)
            p.cyl("dark_bronze_metal", (x, y, z + 0.006), 0.06, 0.006, 16)
    return p.build(col)


def power_rack(col, loc, rot=0):
    p = Piece("FURN_power_rack")
    for sx in (-0.6, 0.6):
        for sy in (-0.6, 0.6):
            p.bb("black_glass", sx - 0.04, sy - 0.04, 0, sx + 0.04, sy + 0.04, 2.3)
    for sy in (-0.6, 0.6):
        p.bb("black_glass", -0.64, sy - 0.04, 2.26, 0.64, sy + 0.04, 2.34)
    p.cyl("appliance_steel", (0, -0.6, 1.4), 0.015, 2.1, 10, axis="X")
    for sx in (-0.85, 0.85):
        for k in range(3):
            p.cyl("black_glass", (sx + (0.04 if sx > 0 else -0.04) * k, -0.6, 1.4), 0.22 - 0.04 * k, 0.04, 28, axis="X")
    return p.build(col, loc, rot, bevel=0.005)


def dumbbell_rack(col, loc, rot=0, w=2.4):
    p = Piece("FURN_dumbbell_rack")
    for sx in (-w / 2, w / 2):
        p.bb("black_glass", sx - 0.03, -0.3, 0, sx + 0.03, 0.3, 0.9)
    for k, (z, y) in enumerate(((0.35, -0.12), (0.7, 0.12))):
        p.bb("black_glass", -w / 2, y - 0.12, z - 0.03, w / 2, y + 0.12, z)
        n = int(w / 0.22)
        for i in range(n):
            x = -w / 2 + (i + 0.5) * w / n
            rr = 0.05 + 0.006 * i
            for dx in (-0.08, 0.08):
                p.cyl("black_glass", (x + dx * 0, y + dx, z + rr), rr, 0.05, 16, axis="Y")
            p.cyl("appliance_steel", (x, y, z + rr), 0.015, 0.16, 8, axis="Y")
    return p.build(col, loc, rot)


def weight_bench(col, loc, rot=0):
    p = Piece("FURN_weight_bench")
    p.bb("cognac_leather", -0.15, -0.6, 0.42, 0.15, 0.6, 0.5)
    p.bb("black_glass", -0.04, -0.5, 0, 0.04, 0.5, 0.42)
    p.bb("black_glass", -0.3, -0.55, 0, 0.3, -0.48, 0.05)
    p.bb("black_glass", -0.3, 0.48, 0, 0.3, 0.55, 0.05)
    return p.build(col, loc, rot, bevel=0.02)


def treadmill(col, loc, rot=0):
    """Faces -Y locally (screen at -Y)."""
    p = Piece("FURN_treadmill")
    p.bb("black_glass", -0.42, -0.9, 0, 0.42, 1.0, 0.22)
    p.bb("rubber_floor", -0.3, -0.85, 0.22, 0.3, 0.95, 0.24)
    for sx in (-0.4, 0.4):
        p.bb("appliance_steel", sx - 0.03, -0.95, 0, sx + 0.03, -0.85, 1.25)
        p.bb("appliance_steel", sx - 0.025, -0.95, 1.0, sx + 0.025, -0.45, 1.04)
    p.bb("black_glass", -0.35, -1.0, 1.2, 0.35, -0.9, 1.55)
    p.bb("screen_white", -0.3, -0.89, 1.25, 0.3, -0.885, 1.5)
    return p.build(col, loc, rot, bevel=0.01)


def spin_bike(col, loc, rot=0):
    """Faces -Y locally (screen at -Y)."""
    p = Piece("FURN_bike")
    p.bb("black_glass", -0.05, -0.55, 0, 0.05, 0.55, 0.06)
    p.cyl("black_glass", (0, -0.25, 0.32), 0.24, 0.06, 32, axis="X")
    p.cyl("appliance_steel", (0, -0.25, 0.32), 0.12, 0.065, 24, axis="X")
    obox(p, "black_glass", (0, 0.1, 0.45), (0.06, 0.08, 0.9), 0)
    p.bb("rubber_floor", -0.12, 0.05, 0.9, 0.12, 0.32, 0.96)
    p.bb("black_glass", -0.04, -0.45, 0.3, 0.04, -0.37, 1.15)
    p.bb("appliance_steel", -0.25, -0.5, 1.1, 0.25, -0.44, 1.14)
    p.bb("black_glass", -0.2, -0.62, 1.15, 0.2, -0.56, 1.42)
    p.bb("screen_white", -0.17, -0.625, 1.18, 0.17, -0.62, 1.39)
    return p.build(col, loc, rot, bevel=0.01)


def cable_machine(col, loc, rot=0):
    p = Piece("FURN_cable_machine")
    for sx in (-0.7, 0.7):
        p.bb("black_glass", sx - 0.05, -0.2, 0, sx + 0.05, 0.2, 2.3)
        p.bb("appliance_steel", sx - 0.15, -0.1, 0.2, sx + 0.15, 0.1, 1.2)       # weight stacks
    p.bb("black_glass", -0.75, -0.2, 2.25, 0.75, 0.2, 2.33)
    return p.build(col, loc, rot)


# --- kitchen & millwork (UA-02, UB-02, PH-02, DET-12)
def kitchen_run(col, x0, x1, y_wall, z0, ceil, facing=-1, fridge_left=True, hood_w=0.0):
    """Linear kitchen on a wall at y_wall, facing -Y (facing=-1) or +Y. Walnut bases, white uppers, marble splash."""
    p = Piece("FURN_kitchen_run")
    d0 = y_wall + facing * 0.62
    ya, yb = sorted((y_wall, d0))
    p.bb("walnut_millwork", x0, ya, 0.1, x1, yb, 0.88)
    p.bb("black_glass", x0, ya + 0.05 if facing < 0 else ya, 0.0, x1, yb - 0.05 if facing > 0 else yb, 0.1)
    p.bb("calacatta_marble", x0, ya - 0.02, 0.88, x1, yb + 0.02, 0.92)
    sa, sb = sorted((y_wall, y_wall + facing * 0.02))
    p.bb("calacatta_marble", x0, sa, 0.92, x1, sb, 1.55)
    ua, ub = sorted((y_wall, y_wall + facing * 0.36))
    xm_ = (x0 + x1) / 2
    if hood_w:
        p.bb("matte_white_lacquer", x0, ua, 1.75, xm_ - hood_w / 2, ub, ceil - 0.02)
        p.bb("matte_white_lacquer", xm_ + hood_w / 2, ua, 1.75, x1, ub, ceil - 0.02)
        p.bb("calacatta_marble", x0, sa, 1.55, x1, sb, 1.75)
    else:
        p.bb("matte_white_lacquer", x0, ua, 1.55, x1, ub, ceil - 0.02)
    n = max(2, int((x1 - x0) / 0.6))
    for i in range(1, n):
        x = x0 + i * (x1 - x0) / n
        p.bb("black_glass", x - 0.002, ya - 0.004, 0.12, x + 0.002, yb + 0.004, 0.86)
    xm = (x0 + x1) / 2
    p.bb("black_glass", xm - 0.45, ya + 0.05, 0.92, xm + 0.45, yb - 0.05, 0.925)       # induction
    p.bb("appliance_steel", xm - 1.4, ya + 0.12, 0.86, xm - 0.8, yb - 0.12, 0.925)      # sink
    p.cyl("brushed_brass", (xm - 1.1, y_wall + facing * 0.08, 1.12), 0.015, 0.4, 12)
    p.cyl("brushed_brass", (xm - 1.1, y_wall + facing * 0.2, 1.32), 0.012, 0.25, 12, axis="Y")
    fx0, fx1 = (x0 - 0.9, x0) if fridge_left else (x1, x1 + 0.9)
    fa, fb = sorted((y_wall, y_wall + facing * 0.65))
    p.bb("walnut_millwork", fx0, fa, 0, fx1, fb, ceil - 0.02)
    p.bb("brushed_brass", fx1 - 0.08 if fridge_left else fx0 + 0.06, fb + 0.01 if facing > 0 else fa - 0.03, 0.9,
         fx1 - 0.06 if fridge_left else fx0 + 0.08, fb + 0.03 if facing > 0 else fa - 0.01, 1.7)
    ob = p.build(col, (0, 0, z0), bevel=0.004)
    return ob


def island(col, loc, rot=0, L=3.0, W=1.1, H=0.92, mat="calacatta_marble", base="walnut_millwork"):
    """UA-02 / PH-02: Calacatta waterfall island with walnut back cabinets."""
    p = Piece("FURN_island")
    p.bb(mat, -L / 2, -W / 2, H - 0.05, L / 2, W / 2, H)
    p.bb(mat, -L / 2, -W / 2, 0, -L / 2 + 0.05, W / 2, H)
    p.bb(mat, L / 2 - 0.05, -W / 2, 0, L / 2, W / 2, H)
    p.bb(base, -L / 2 + 0.05, -W / 2 + 0.05, 0.08, L / 2 - 0.05, 0.1, H - 0.05)
    p.bb(mat, -L / 2 + 0.05, 0.1, 0.0, L / 2 - 0.05, W / 2 - 0.02, H - 0.05)
    return p.build(col, loc, rot, bevel=0.005)


def bookshelf(col, loc, rot=0, w=2.6, h=2.6, d=0.38, lower=True, leds=True, bays=3):
    """UA-07 / UB-01 / PH-01 walnut library wall: closed lower cabinets, lit open shelves with books and ceramics.
    Local frame: front at y=0 facing -Y, back panel at y=d."""
    import random
    rnd = random.Random(int(loc[0] * 7 + loc[1] * 13))
    p = Piece("FURN_bookshelf")
    base_h = 0.78 if lower else 0.04
    p.bb("walnut_millwork", -w / 2, 0, 0, w / 2, d, base_h)
    if lower:
        for k in range(bays * 2):
            x = -w / 2 + k * w / (bays * 2)
            p.bb("walnut_millwork", x + 0.004, -0.02, 0.06, x + w / (bays * 2) - 0.004, 0.0, base_h - 0.02)   # doors
    p.bb("walnut_millwork", -w / 2, -0.02, base_h, w / 2, d, base_h + 0.04)
    p.bb("walnut_millwork", -w / 2, 0, h - 0.04, w / 2, d, h)
    p.bb("walnut_millwork", -w / 2, d - 0.02, base_h, w / 2, d, h)
    for k in range(bays + 1):
        x = -w / 2 + k * w / bays
        p.bb("walnut_millwork", x - 0.025, 0, base_h, x + 0.025, d, h)
    rows = 4
    for r in range(rows):
        z = base_h + 0.04 + r * (h - base_h - 0.04) / rows
        if r:
            p.bb("walnut_millwork", -w / 2, 0, z - 0.02, w / 2, d, z + 0.02)
        if leds:
            zt = base_h + 0.04 + (r + 1) * (h - base_h - 0.04) / rows
            p.bb("led_warm", -w / 2 + 0.03, 0.03, zt - 0.03, w / 2 - 0.03, 0.05, zt - 0.022)
        x = -w / 2 + 0.08
        while x < w / 2 - 0.15:
            u = rnd.random()
            if u < 0.4:
                n = rnd.randint(4, 9)
                for _ in range(n):
                    bw, bh = rnd.uniform(0.025, 0.05), rnd.uniform(0.2, 0.3)
                    p.bb(rnd.choice(("oatmeal_linen", "terracotta_linen", "bedding_ivory", "books_mixed", "cognac_leather", "art_cream")),
                         x, 0.06, z + 0.02, x + bw, 0.3, z + 0.02 + bh)
                    x += bw + 0.003
                x += 0.08
            elif u < 0.75:
                r_ = rnd.uniform(0.05, 0.1)
                if rnd.random() < 0.5:
                    p.sphere(rnd.choice(("white_ceramic", "terracotta_pot", "art_cream")), (x + r_, 0.18, z + 0.02 + r_ * 1.1), r_, scale=(1, 1, 1.15))
                else:
                    p.cyl(rnd.choice(("white_ceramic", "terracotta_pot", "walnut_millwork")), (x + r_, 0.18, z + 0.02 + r_ * 1.3), r_, r_ * 2.6, 18, r2=r_ * 0.6)
                x += r_ * 2 + 0.12
            else:
                book_stack(p, x + 0.16, 0.18, z + 0.02, 3, 0.26, 0.18)
                x += 0.4
    return p.build(col, loc, rot)


def desk(col, loc, rot=0, w=1.4, d=0.65, mat="white_oak_furniture"):
    p = Piece("FURN_desk")
    p.bb(mat, -w / 2, -d / 2, 0.72, w / 2, d / 2, 0.75)
    for sx in (-1, 1):
        p.bb(mat, sx * (w / 2 - 0.04) - 0.025, -d / 2 + 0.03, 0, sx * (w / 2 - 0.04) + 0.025, d / 2 - 0.03, 0.72)
    p.cyl("brushed_brass", (w / 2 - 0.2, d / 2 - 0.15, 0.95), 0.01, 0.4, 8)
    p.cyl("lamp_shade_glow", (w / 2 - 0.2, d / 2 - 0.15, 1.15), 0.09, 0.1, 16, r2=0.05)
    return p.build(col, loc, rot, bevel=0.004)


def console(col, loc, rot=0, w=1.4):
    p = Piece("FURN_console")
    p.bb("walnut_millwork", -w / 2, 0, 0.8, w / 2, 0.38, 0.95)
    p.cyl("white_ceramic", (w / 4, 0.2, 1.1), 0.1, 0.3, 20)
    p.torus("brushed_brass", (0, 0.02, 1.65), 0.42, 0.015, axis="Y")
    p.cyl("mirror", (0, 0.015, 1.65), 0.41, 0.01, 40, axis="Y")
    return p.build(col, loc, rot)


# --- sanitary (DET-08 ... DET-11)
def bathtub(col, loc, rot=0, L=1.7, W=0.8, H=0.58):
    """DET-08: freestanding oval stone-resin tub + brass floor-mounted filler (hollowed with a boolean)."""
    p = Piece("SAN_bathtub")
    p.cyl("stone_resin_white", (0, 0, H / 2), 1.0, H, 48, r2=1.0, scale=(L / 2, W / 2, 1))
    tub = p.build(col, loc, rot, smooth=True)
    tub.scale = (1, 1, 1)
    q = Piece("_tub_cut")
    q.sphere("stone_resin_white", (0, 0, H + 0.02), 1.0, scale=(L / 2 - 0.07, W / 2 - 0.07, H - 0.12), subdiv=3)
    cutter = q.build(col, loc, rot)
    cutter.display_type = "WIRE"
    cutter.hide_render = True
    bo = tub.modifiers.new("Hollow", "BOOLEAN")
    bo.operation, bo.object = "DIFFERENCE", cutter
    try:
        bo.solver = "EXACT"
    except TypeError:
        pass
    f = Piece("SAN_tub_filler")
    f.cyl("brushed_brass", (0, 0, 0.5), 0.02, 1.0, 16)
    f.cyl("brushed_brass", (0, -0.08, 1.0), 0.018, 0.18, 16, axis="Y")
    c, s = math.cos(rot), math.sin(rot)
    f.build(col, (loc[0] + (L / 2 + 0.2) * c, loc[1] + (L / 2 + 0.2) * s, loc[2]), rot + math.pi / 2)
    return tub


def vanity(col, loc, rot=0, w=1.6, double=True, mat="walnut_millwork", top="calacatta_marble", mirrors="round"):
    """DET-09: floating walnut vanity, Calacatta top with integrated basins, wall mixers, backlit mirrors.
    Local frame: wall at y=0, vanity extends to -Y."""
    p = Piece("SAN_vanity")
    p.bb(mat, -w / 2, -0.55, 0.38, w / 2, 0.0, 0.82)
    p.bb("black_glass", -w / 2 + 0.01, -0.556, 0.6, w / 2 - 0.01, -0.55, 0.605)
    p.bb(top, -w / 2 - 0.01, -0.56, 0.82, w / 2 + 0.01, 0.0, 0.86)
    xs = (-w / 4, w / 4) if double else (0,)
    for x in xs:
        p.bb("white_ceramic", x - 0.22, -0.45, 0.85, x + 0.22, -0.13, 0.862)
        p.bb("brushed_brass", x - 0.03, -0.02, 1.0, x + 0.03, 0.0, 1.06)
        p.cyl("brushed_brass", (x, -0.1, 1.03), 0.012, 0.18, 12, axis="Y")
        if mirrors == "round":
            p.torus("led_warm", (x, -0.005, 1.55), 0.36, 0.008, axis="Y")
            p.cyl("mirror", (x, -0.015, 1.55), 0.34, 0.012, 48, axis="Y")
            p.torus("brushed_brass", (x, -0.02, 1.55), 0.345, 0.012, axis="Y")
        elif mirrors == "oval":
            p.cyl("mirror", (x, -0.015, 1.55), 0.3, 0.012, 48, axis="Y", scale=(1, 1.6, 1))
    return p.build(col, loc, rot, bevel=0.004)


def toilet(col, loc, rot=0):
    """DET-10: wall-hung rimless WC + rectangular brushed-brass flush plate. Wall at y=0, faces -Y."""
    p = Piece("SAN_wc")
    p.cyl("white_ceramic", (0, -0.28, 0.33), 1.0, 0.3, 32, scale=(0.18, 0.28, 1))
    p.cyl("white_ceramic", (0, -0.28, 0.49), 1.0, 0.03, 32, scale=(0.185, 0.29, 1))
    p.bb("white_ceramic", -0.17, -0.1, 0.2, 0.17, 0.0, 0.5)
    p.bb("brushed_brass", -0.12, -0.012, 1.0, 0.12, 0.0, 1.16)
    return p.build(col, loc, rot, bevel=0.02, smooth=True)


def shower(col, x0, y0, x1, y1, z0, ceil, glass_side="x0", drain=True):
    """DET-11: brass ceiling rain head + valve + hand shower, frameless glass panel, linear drain."""
    p = Piece("SAN_shower")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    p.bb("brushed_brass", cx - 0.15, cy - 0.15, ceil - 0.06, cx + 0.15, cy + 0.15, ceil - 0.05)
    p.cyl("brushed_brass", (cx, cy, ceil - 0.025), 0.01, 0.05, 8)
    if glass_side in ("x0", "x1"):
        x = x0 if glass_side == "x0" else x1
        p.bb("clear_rail_glass", x - 0.005, y0, 0.0, x + 0.005, y1, 2.1)
    else:
        y = y0 if glass_side == "y0" else y1
        p.bb("clear_rail_glass", x0, y - 0.005, 0.0, x1, y + 0.005, 2.1)
    if drain:
        p.bb("brushed_brass", x0 + 0.1, y1 - 0.12, 0.0, x1 - 0.1, y1 - 0.06, 0.004)
    p.bb("limestone_porcelain", x0, y0, -0.005, x1, y1, 0.0)
    return p.build(col, (0, 0, z0))


def wall_tile(col, x0, y0, x1, y1, z0, h, mat="calacatta_marble", name="SAN_wall_slab"):
    p = Piece(name)
    p.bb(mat, x0, y0, z0, x1, y1, z0 + h)
    return p.build(col)


def washer_dryer(col, loc, rot=0):
    p = Piece("FURN_washer_dryer")
    for k, z in enumerate((0.0, 0.88)):
        p.bb("matte_white_lacquer", -0.3, -0.62, z, 0.3, 0.0, z + 0.85)
        p.cyl("black_glass", (0, -0.625, z + 0.42), 0.2, 0.01, 32, axis="Y")
        p.torus("appliance_steel", (0, -0.63, z + 0.42), 0.21, 0.015, axis="Y")
    return p.build(col, loc, rot, bevel=0.01)


def pedestal_basin(col, loc):
    """UA-09: sculptural travertine pedestal basin."""
    p = Piece("SAN_pedestal_basin")
    p.cyl("travertine_furniture", (0, 0, 0.44), 0.21, 0.88, 32, r2=0.23)
    p.cyl("white_ceramic", (0, 0, 0.885), 0.17, 0.01, 32)
    return p.build(col, loc, smooth=True)


# ----------------------------------------------------------------------------- room shell helpers
def wall(col_part, x0, y0, x1, y1, z0, h, doors=(), t=0.12, mat="warm_plaster_walls", name="WALL_partition"):
    """Partition from (x0,y0) to (x1,y1) (axis-aligned) with door gaps [(a,b)] along its length (2.4 m doors)."""
    p = Piece(name)
    horiz = abs(x1 - x0) > abs(y1 - y0)
    a0, a1 = (min(x0, x1), max(x0, x1)) if horiz else (min(y0, y1), max(y0, y1))
    cuts = sorted(doors)
    segs, s = [], a0
    for (da, db) in cuts:
        segs.append((s, da)); s = db
    segs.append((s, a1))
    for (sa, sb) in segs:
        if sb - sa < 0.02:
            continue
        if horiz:
            p.bb(mat, sa, y0 - t / 2, z0, sb, y0 + t / 2, z0 + h)
        else:
            p.bb(mat, x0 - t / 2, sa, z0, x0 + t / 2, sb, z0 + h)
    for (da, db) in cuts:                                         # header above 2.4 m door
        if horiz:
            p.bb(mat, da, y0 - t / 2, z0 + 2.4, db, y0 + t / 2, z0 + h)
        else:
            p.bb(mat, x0 - t / 2, da, z0 + 2.4, x0 + t / 2, db, z0 + h)
    return p.build(col_part)


# ----------------------------------------------------------------------------- real-model swap tags
# Every placeholder below is tagged ob["swap"] = <kind>. Drop a real model (BlenderKit, Sketchfab, Poly Haven,
# a manufacturer's file...) into assets/models/furniture/<kind>/ and asset_swap.swap_furniture() replaces every
# placeholder of that kind in the whole building (see docs/04, "Furniture swap"). ob["swap_dims"] keeps the
# placeholder's size so models can be fitted to it.
SWAP_KINDS = {
    "sectional_L": "sofa_sectional", "sofa_straight": "sofa", "sofa_curved": "sofa_curved", "sofa_round": "sofa_curved",
    "coffee_table_round": "coffee_table_round", "block_table": "coffee_table_block", "chair": "dining_chair",
    "cane_chair": "dining_chair_cane", "bed": "bed", "bench": "bench", "fluted_stool": "counter_stool",
    "bar_stool": "bar_stool", "tub_chair": "tub_chair", "floor_lamp": "floor_lamp", "potted_olive": "olive_pot", "olive_tree": "olive_pot",
    "agave_pot": "agave_pot", "desk": "desk", "toilet": "toilet", "treadmill": "treadmill", "spin_bike": "spin_bike",
    "power_rack": "power_rack", "weight_bench": "weight_bench", "cable_machine": "cable_machine",
    "dumbbell_rack": "dumbbell_rack",
}


def _tagged(fn, kind):
    def wrapper(*a, **k):
        ob = fn(*a, **k)
        if ob is not None and hasattr(ob, "keys") and "swap" not in ob:
            ob["swap"] = kind
            if ob.type == "MESH" and len(ob.data.vertices):
                vs = [v.co for v in ob.data.vertices]
                ob["swap_dims"] = [max(c[i] for c in vs) - min(c[i] for c in vs) for i in range(3)]
        return ob
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


for _fn, _kind in SWAP_KINDS.items():
    globals()[_fn] = _tagged(globals()[_fn], _kind)


FILL = 6.0      # interior fill-light multiplier (the AI-finished gallery images are bright and evenly lit; 2.5 left
                # UA-01 dim with a brown ceiling, checked in test renders December 2026)


def area_light(col, name, loc, size, energy, color=WARM, shape="RECTANGLE"):
    energy *= FILL
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size[0]
    try:
        ld.size_y = size[1]
    except AttributeError:
        pass
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    # fill panels stand in for bounce light, not fixtures: keep them out of reflections (no hot spot on polished
    # floors / glass); the visible fixtures (pendants, coves, chandeliers) still reflect
    ob.visible_glossy = False
    col.objects.link(ob)
    return ob


def point_light(col, name, loc, energy, radius=0.05, color=WARM):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    try:
        ld.shadow_soft_size = radius
    except AttributeError:
        pass
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    if radius >= 0.3:            # a big soft "glow" light (chandeliers): the emissive fixture reflects, not this sphere
        ob.visible_glossy = False
    col.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------- UNIT A (A_SW on L10)
def build_unit_A(col, lights, level="L10"):
    z = level_z(level) + 0.17
    ceil = 2.9
    Z = lambda dz=0: z + dz
    # partitions (PLAN-01 unit 04 / PLAN-02, see docs/06 for the digitised layout)
    W = lambda *a, **k: wall(col, *a, **k)
    W(-12.8, -13, -12.8, -4.2, z, ceil, doors=[(-9.9, -9.0)])                   # great room | primary suite
    W(-12.8, -8.6, -8.8, -8.6, z, ceil, doors=[(-9.9, -9.0)])                    # bedroom | bath
    W(-12.8, -5.6, -8.8, -5.6, z, ceil)                                          # bath | hall
    W(-21, -4.2, -11.2, -4.2, z, ceil, doors=[(-14.2, -12.9)])                   # kitchen wall | north rooms
    W(-11.2, -4.2, -8.8, -4.2, z, ceil, doors=[(-10.6, -9.8)])                   # powder door from hall
    W(-16.8, -4.2, -16.8, 0, z, ceil, doors=[(-1.3, -0.4)])                      # bedroom 2 | bath2 + hall
    W(-14.4, -4.2, -14.4, 0, z, ceil, doors=[(-1.5, -0.2)])                      # bath2/hall | den
    W(-16.8, -1.6, -14.4, -1.6, z, ceil, doors=[(-16.0, -15.2)])                 # bath2 | little hall
    W(-11.2, -4.2, -11.2, 0, z, ceil)                                            # den | powder/laundry
    W(-11.2, -2.2, -8.8, -2.2, z, ceil, doors=[(-10.4, -9.6)])                   # powder | laundry
    W(-8.8, -5.6, -8.8, -4.2, z, ceil, doors=[(-5.4, -4.4)], t=0.2, name="WALL_entry")
    door = Piece("DOOR_entry")
    door.bb("walnut_millwork", -8.86, -5.4, 0, -8.82, -4.4, 2.4)
    door.bb("brushed_brass", -8.9, -4.6, 1.0, -8.88, -4.5, 1.04)
    door.build(col, (0, 0, z))

    # ---- great room: living (UA-01, gallery/ref-ua-01.jpg). The UA-01 camera looks into the mirrored A_SE copy,
    # which is how the gallery image is composed (glass corner on the left, dining + sideboard on the right).
    rug(col, (-18.3, -10.5, Z()), 3.8, 3.2)
    sofa_round(col, (-18.3, -12.05, Z()), 0.0, R=1.75, arc=135)               # in front of the glass, facing the room
    lounge_chair(col, (-19.25, -8.95, Z()), 0.5, ottoman=False)   # cognac chairs facing the sofa
    lounge_chair(col, (-17.45, -8.85, Z()), -0.45, ottoman=False)
    coffee_table_round(col, (-18.3, -10.55, Z()), 0.55, 0.38)
    p = Piece("DECOR_coffee_table_styling")
    book_stack(p, -18.45, -10.45, 0.38, 3, 0.3, 0.22)
    bowl(p, -18.05, -10.7, 0.38, 0.14, "white_ceramic")
    p.build(col, (0, 0, z))
    side_table(col, (-16.3, -11.9, Z()))
    potted_olive(col, (-20.35, -12.35, Z()), 2.0, 0.32)
    floor_lamp(col, (-20.4, -9.6, Z()))
    # dining (UA-01): walnut table + cane chairs, paper lanterns, fluted walnut sideboard + large abstract on the east wall
    dining_cane(col, (-15.0, -11.0, Z()), math.pi / 2, 2.2, 0.95, seats=6)
    lantern_pendant(col, (-15.0, -11.0, Z(ceil - 0.95)), 0.26)
    point_light(lights, "L_A_dining_pendant", (-15.0, -11.0, Z(ceil - 1.1)), 45, 0.25)
    credenza(col, (-12.86, -10.8, Z()), -math.pi / 2, 2.4, top="calacatta_marble")
    abstract_art(col, (-12.86, -10.8, Z(1.75)), -math.pi / 2, 1.5, 1.05)
    # ---- kitchen (UA-02): walnut bases, white uppers either side of a tapered plaster hood, open walnut shelves on the
    # Calacatta splash, tall walnut pantry on the right, waterfall island with four boucle stools, three brass bar pendants
    kitchen_run(col, -20.4, -16.3, -4.26, z, ceil, facing=-1, fridge_left=False, hood_w=1.0)
    range_hood(col, (-18.35, -4.26, z), 1.0, ceil - 0.02, 1.75, 0.55)
    open_shelves(col, -20.3, -19.0, -4.26, z, levels=(1.25,), depth=0.24)
    open_shelves(col, -17.7, -16.4, -4.26, z, levels=(1.25,), depth=0.24)
    island(col, (-18.35, -6.55, Z()), 0.0, 2.9, 1.05)
    for k in range(4):
        fluted_stool(col, (-19.4 + k * 0.7, -7.4, Z()), math.pi)
    for k in range(3):
        pendant_linear(col, (-19.35 + k * 1.0, -6.55, Z(ceil - 0.85)), 0, 0.8)
    p = Piece("DECOR_island_styling")
    vase_branches(p, -18.9, -6.4, 0.92, 0.5)
    bowl(p, -17.7, -6.5, 0.92, 0.17, "walnut_millwork")
    p.build(col, (0, 0, z))
    curtains(col, -20.85, -12.8, -12.95, -12.8, z, ceil - 0.05)
    curtains(col, -20.8, -12.85, -20.8, -4.35, z, ceil - 0.05)
    area_light(lights, "L_A_great_room", (-17, -8.6, Z(ceil - 0.02)), (6.0, 6.0), 650)
    # ---- primary bedroom (UA-03): bed against the east wall facing west, so the window is on the right as in the image;
    # full-height channel-tufted linen panel framed by walnut, floating nightstands, cognac bench, jute rug
    rug(col, (-10.6, -10.75, Z()), 2.6, 3.0, math.pi / 2)
    bed(col, (-8.96, -10.75, Z()), -math.pi / 2, headboard_w=0, frame="oatmeal_linen", stand_mat="walnut_millwork")
    p = Piece("DECOR_channel_headboard")                                       # wall face x=-8.90, faces -X
    p.bb("walnut_millwork", -8.94, -12.8, 0, -8.905, -8.66, ceil - 0.05)       # stand proud of the plaster (no coplanar faces)
    for k in range(7):
        za, zb = 0.45 + k * 2.05 / 7, 0.45 + (k + 1) * 2.05 / 7
        p.bb("oatmeal_linen", -9.04, -11.85, za + 0.012, -8.94, -9.65, zb - 0.012)
    p.bb("brushed_brass", -8.97, -11.87, 0.0, -8.94, -11.85, ceil - 0.05)
    p.bb("brushed_brass", -8.97, -9.65, 0.0, -8.94, -9.63, ceil - 0.05)
    p.build(col, (0, 0, z), bevel=0.008)     # bevel must stay below half the 4 cm panel thickness
    bench(col, (-11.3, -10.75, Z()), math.pi / 2)
    curtains(col, -12.7, -12.8, -8.95, -12.8, z, ceil - 0.05)
    downlights(col, -12.4, -12.4, -9.2, -9.0, Z(ceil - 0.01), 1.6)
    area_light(lights, "L_A_primary", (-10.8, -10.8, Z(ceil - 0.02)), (2.5, 2.5), 160)
    # ---- primary bath (UA-04): marble walk-in shower on the left (west), floating walnut double vanity with round
    # back-lit mirrors on the north wall, freestanding tub on the right with a teak stool and towels, limestone floor
    wall_tile(col, -12.74, -8.55, -8.86, -5.66, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    wall_tile(col, -12.74, -8.55, -12.68, -5.66, z, ceil - 0.05)                 # shower walls, full height Calacatta
    wall_tile(col, -12.74, -5.72, -11.6, -5.66, z, ceil - 0.05)
    wall_tile(col, -12.74, -8.55, -11.6, -8.49, z, ceil - 0.05)
    wall_tile(col, -11.6, -5.72, -8.86, -5.66, z, 1.2)                          # vanity splash
    p = Piece("SAN_shower_niche")
    p.bb("calacatta_marble", -12.68, -7.3, 1.05, -12.6, -6.5, 1.07)
    p.cyl("bottle_clear", (-12.64, -7.1, 1.15), 0.035, 0.18, 12)
    p.cyl("bottle_amber", (-12.64, -6.95, 1.14), 0.03, 0.16, 12)
    p.build(col, (0, 0, z))
    shower(col, -12.68, -8.49, -11.6, -5.72, z, ceil, glass_side="x1")
    vanity(col, (-10.7, -5.66, Z()), 0.0, 1.5)
    p = Piece("DECOR_vanity_styling")
    vase_branches(p, -10.7, -5.85, 0.86, 0.35)
    p.build(col, (0, 0, z))
    bathtub(col, (-9.36, -7.15, Z()), math.pi / 2)
    tub_stool(col, (-9.45, -8.25, Z()))
    toilet(col, (-11.3, -8.55, Z()), math.pi)
    # UA-04 shows a window behind the tub, but the plan puts this bath inside the unit (demising wall): a back-lit
    # onyx panel gives the same glow without breaking the plan (docs/06 conflict 3)
    p = Piece("DECOR_onyx_window_panel")
    p.bb("onyx_soft", -8.94, -8.1, 0.7, -8.91, -6.2, ceil - 0.3)
    p.build(col, (0, 0, z))
    area_light(lights, "L_A_bath", (-10.8, -7.1, Z(ceil - 0.02)), (1.8, 1.4), 90)
    # ---- hall / foyer (UA-10)
    console(col, (-11.6, -4.26, Z()), math.pi)
    area_light(lights, "L_A_hall", (-10.8, -4.9, Z(ceil - 0.02)), (2.0, 0.6), 25)
    # ---- bedroom 2 (UA-05): light-oak bed with terracotta linen, gallery wall, rattan pendant, desk + cane chair at the glass
    rug(col, (-18.75, -2.4, Z()), 2.6, 2.0)
    bed(col, (-18.75, -0.19, Z()), 0.0, w=1.6, l=2.05, bedding="terracotta_linen", accent="oatmeal_linen",
        headboard_w=1.75, frame="white_oak_furniture", head_mat="white_oak_furniture", head_h=0.95,
        stand_mat="white_oak_furniture", lamp_base="white_ceramic")
    gallery_frames(col, (-18.75, -0.07, Z(1.75)), 0.0)
    rattan_pendant(col, (-17.6, -0.9, Z(ceil - 0.9)))
    desk(col, (-20.45, -3.0, Z()), math.pi / 2, 1.2, 0.6)
    cane_chair(col, (-19.9, -3.0, Z()), -math.pi / 2)
    curtains(col, -20.8, -4.1, -20.8, -0.15, z, ceil - 0.05)
    area_light(lights, "L_A_bed2", (-18.8, -2.1, Z(ceil - 0.02)), (2.0, 2.0), 110)
    # ---- den (UA-07): full-width walnut library wall (lower cabinets, lit shelves), cognac lounge chair + ottoman,
    # oak desk with an upholstered chair, travertine side table. The den is an inner room on the plan (no window).
    bookshelf(col, (-12.8, -0.06 - 0.36, Z()), 0.0, 3.0, ceil - 0.15, 0.36)
    lounge_chair(col, (-13.55, -2.7, Z()), -0.45, ottoman=True)
    block_table(col, (-14.0, -1.6, Z()), 0.0, 0.4, 0.4, 0.5)
    desk(col, (-11.85, -2.6, Z()), -math.pi / 2, 1.3, 0.6)
    chair(col, (-12.45, -2.6, Z()), math.pi / 2, "white_oak_furniture", "oatmeal_boucle")
    rug(col, (-12.8, -2.3, Z()), 2.6, 2.0)
    downlights(col, -14.1, -3.9, -11.5, -0.6, Z(ceil - 0.01), 1.3)
    area_light(lights, "L_A_den", (-12.8, -2.1, Z(ceil - 0.02)), (2.4, 2.4), 170)
    # ---- bath 2 (UA-06)
    wall_tile(col, -16.74, -4.14, -14.46, -1.66, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    vanity(col, (-15.6, -4.14, Z()), math.pi, 0.9, double=False, mat="white_oak_furniture", top="white_ceramic")
    shower(col, -16.74, -2.7, -15.4, -1.66, z, ceil, glass_side="x1")
    toilet(col, (-14.46, -2.3, Z()), math.pi / 2)
    area_light(lights, "L_A_bath2", (-15.6, -2.9, Z(ceil - 0.02)), (1.2, 1.2), 40)
    # ---- powder (UA-09) + laundry (UA-12)
    wall_tile(col, -11.14, -4.14, -11.08, -2.26, z, ceil - 0.05, "walnut_millwork", "DECOR_powder_panelling")
    pedestal_basin(col, (-10.0, -2.55, Z()))
    toilet(col, (-11.14, -3.5, Z()), -math.pi / 2)
    washer_dryer(col, (-10.6, -0.06, Z()), math.pi)
    p = Piece("FURN_laundry_counter")
    p.bb("matte_white_lacquer", -10.2, -0.62, 0, -8.9, -0.06, 0.88)
    p.bb("calacatta_marble", -10.2, -0.64, 0.88, -8.9, -0.06, 0.92)
    p.build(col, (0, 0, z))
    area_light(lights, "L_A_powder", (-10.0, -3.2, Z(ceil - 0.02)), (0.8, 0.8), 25)
    # ---- balcony (UA-08): olive tree in a big terracotta pot, agave, teak table with cane chairs
    bz = level_z(level) + 0.05
    p = Piece("FURN_balcony_table")
    p.bb("teak", -0.55, -0.4, 0.71, 0.55, 0.4, 0.75)
    for sx in (-0.48, 0.48):
        for sy in (-0.33, 0.33):
            p.bb("teak", sx - 0.025, sy - 0.025, 0, sx + 0.025, sy + 0.025, 0.71)
    p.build(col, (-16.6, -14.0, bz), bevel=0.005)
    cane_chair(col, (-17.35, -14.0, bz), math.pi / 2, "teak")
    cane_chair(col, (-15.85, -14.0, bz), -math.pi / 2, "teak")
    potted_olive(col, (-18.7, -14.35, bz), 2.3, 0.42)
    agave_pot(col, (-19.7, -14.2, bz), 0.24)


# ----------------------------------------------------------------------------- UNIT B (B_S on L10)
def build_unit_B(col, lights, level="L10"):
    z = level_z(level) + 0.17
    ceil = 2.9
    Z = lambda dz=0: z + dz
    wall(col, -4.6, -13, -4.6, -9.2, z, ceil, doors=[(-10.2, -9.4)])           # bedroom | study/kitchen
    wall(col, -8.8, -9.2, -4.6, -9.2, z, ceil, doors=[(-6.6, -5.8)])           # bedroom | bath
    wall(col, -5.6, -9.2, -5.6, -6.3, z, ceil)                                 # bath | kitchen
    wall(col, 4.8, -9.0, 4.8, -6.3, z, ceil, doors=[(-8.4, -7.6)])             # closet/laundry
    wall(col, 4.8, -9.0, 8.8, -9.0, z, ceil)
    p = Piece("WALL_study_glass")                                              # UB-05 bronze-framed glass study
    p.bb("clear_rail_glass", -4.6, -10.42, z, -2.0, -10.38, z + ceil)
    p.bb("clear_rail_glass", -2.02, -13, z, -1.98, -10.4, z + ceil)
    for k in range(5):
        p.bb("dark_bronze_metal", -4.6 + k * 0.65 - 0.02, -10.44, z, -4.6 + k * 0.65 + 0.02, -10.36, z + ceil)
        p.bb("dark_bronze_metal", -2.04, -13 + k * 0.65 - 0.02, z, -1.96, -13 + k * 0.65 + 0.02, z + ceil)
    p.bb("dark_bronze_metal", -4.6, -10.44, z + 2.2, -2.0, -10.36, z + 2.24)
    p.build(col)
    # ---- living (UB-01): linen sofa with its back to the glass, two cognac chairs facing it, round travertine table,
    # round walnut dining table with cane chairs under a rattan pendant, walnut sideboard + art on the closet wall,
    # lit walnut library on the east wall. The UB-01 camera looks into the mirrored B_N copy (glass on the left).
    rug(col, (2.0, -10.7, Z()), 3.4, 2.6)
    sofa_straight(col, (2.0, -11.9, Z()), math.pi, 2.6)
    p = Piece("DECOR_sofa_pillows")
    for k, x in enumerate((0.95, 1.55, 2.45, 3.05)):
        p.box(("oatmeal_linen", "bedding_ivory", "terracotta_linen", "oatmeal_linen")[k], (x, -11.97, 0.62), (0.45, 0.15, 0.4))
    p.build(col, (0, 0, z))
    lounge_chair(col, (1.3, -9.4, Z()), 0.35, ottoman=False)
    lounge_chair(col, (2.75, -9.35, Z()), -0.35, ottoman=False)
    coffee_table_round(col, (2.0, -10.7, Z()), 0.5, 0.38)
    p = Piece("DECOR_coffee_table_styling")
    book_stack(p, 1.85, -10.6, 0.38, 2, 0.28, 0.2)
    bowl(p, 2.2, -10.8, 0.38, 0.13, "white_ceramic")
    p.build(col, (0, 0, z))
    potted_olive(col, (4.4, -12.3, Z()), 2.0, 0.3)
    dining = Piece("FURN_dining_round")
    dining.cyl("walnut_millwork", (0, 0, 0.74), 0.6, 0.04, 40)
    dining.cyl("walnut_millwork", (0, 0, 0.36), 0.14, 0.72, 20, r2=0.22)
    bowl(dining, 0, 0, 0.76, 0.16, "white_ceramic")
    dining.build(col, (6.5, -11.15, Z()), smooth=True)
    for a_ in range(4):
        ang = a_ * math.pi / 2 + math.pi / 4
        cane_chair(col, (6.5 + math.cos(ang) * 0.72, -11.15 + math.sin(ang) * 0.72, Z()), ang - math.pi / 2)
    rattan_pendant(col, (6.5, -11.15, Z(ceil - 0.95)), 0.3)
    point_light(lights, "L_B_dining_pendant", (6.5, -11.15, Z(ceil - 1.15)), 35, 0.25)
    credenza(col, (6.6, -9.06, Z()), 0.0, 1.8, lamp=True)
    abstract_art(col, (6.6, -9.06, Z(1.7)), 0.0, 1.2, 0.9)
    bookshelf(col, (8.74 - 0.34, -10.95, Z()), -math.pi / 2, 3.6, ceil - 0.15, 0.34)
    # ---- kitchen (UB-02): walnut tall unit + white integrated fridge on the left, marble splash with open walnut
    # shelves and a plaster hood, tall walnut unit on the right, waterfall island with two boucle stools, brass globes
    kitchen_run(col, -4.2, 1.8, -6.36, z, ceil, facing=-1, fridge_left=False, hood_w=0.9)
    range_hood(col, (-1.2, -6.36, z), 0.9, ceil - 0.02, 1.75, 0.5)
    open_shelves(col, -3.9, -2.2, -6.36, z, levels=(1.25, 1.6), depth=0.24)
    open_shelves(col, -0.2, 1.5, -6.36, z, levels=(1.25,), depth=0.24)
    p = Piece("FURN_fridge_wall")
    p.bb("matte_white_lacquer", -5.1, -6.99, 0, -4.2, -6.36, ceil - 0.02)
    p.bb("walnut_millwork", -5.54, -6.99, 0, -5.1, -6.36, ceil - 0.02)
    p.bb("brushed_brass", -4.32, -7.02, 0.95, -4.3, -6.99, 1.55)
    p.bb("brushed_brass", -4.32, -7.02, 0.3, -4.3, -6.99, 0.75)
    p.build(col, (0, 0, z), bevel=0.004)
    island(col, (-1.0, -7.85, Z()), 0.0, 2.2, 0.95)
    for k in range(2):
        fluted_stool(col, (-1.45 + k * 0.9, -8.62, Z()), math.pi)
        pendant_globe(col, (-1.5 + k * 1.0, -7.85, Z(ceil - 0.85)), 0.15)
    p = Piece("DECOR_island_styling")
    bowl(p, -0.6, -7.8, 0.92, 0.17, "white_ceramic")
    for k in range(3):
        p.sphere("art_ochre", (-0.65 + k * 0.06, -7.78 - k * 0.03, 0.99), 0.035)
    p.build(col, (0, 0, z))
    # ---- study (UB-05)
    desk(col, (-3.3, -12.5, Z()), math.pi, 1.4)
    chair(col, (-3.3, -11.9, Z()), 0.0, "cognac_leather", "cognac_leather")
    bookshelf(col, (-4.54 + 0.3, -11.7, Z()), math.pi / 2, 1.6, 2.2, 0.3, lower=False, leds=False, bays=2)
    # ---- bedroom (UB-03): headboard on the west (demising) wall
    rug(col, (-6.6, -11.1, Z()), 2.4, 2.0)
    bed(col, (-8.62, -11.1, Z()), -math.pi / 2, headboard_w=2.8)
    lounge_chair(col, (-5.2, -12.4, Z()), 2.4, ottoman=False)
    # ---- bath (UB-04)
    wall_tile(col, -8.74, -9.14, -5.66, -6.36, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    vanity(col, (-7.6, -6.36, Z()), 0.0, 1.2, double=False)
    shower(col, -6.6, -9.14, -5.66, -7.9, z, ceil, glass_side="y1")
    toilet(col, (-8.74, -8.4, Z()), -math.pi / 2)
    washer_dryer(col, (6.0, -6.36, Z()), math.pi)
    curtains(col, -8.7, -12.8, 8.7, -12.8, z, ceil - 0.05)
    area_light(lights, "L_B_living", (2.4, -10.6, Z(ceil - 0.02)), (6.0, 3.6), 420)
    area_light(lights, "L_B_kitchen", (-1.2, -7.6, Z(ceil - 0.02)), (4.0, 1.6), 160)
    area_light(lights, "L_B_bed", (-6.6, -11.1, Z(ceil - 0.02)), (2.4, 2.4), 110)
    area_light(lights, "L_B_bath", (-7.2, -7.7, Z(ceil - 0.02)), (1.4, 1.4), 45)


# ----------------------------------------------------------------------------- LOBBY (AMN-01)
def build_lobby(col, lights):
    z = 0.15
    h = 5.7
    wall(col, -24, -2, 2, -2, z, h, mat="travertine_podium", name="WALL_lobby_north")
    wall(col, 2, -16, 2, -2, z, h, doors=[(-6.0, -4.0)], mat="walnut_millwork", name="WALL_lobby_east")
    p = Piece("DECOR_lobby_travertine_wall")
    p.bb("travertine_veincut", -9.5, -2.4, z, -2.5, -2.06, z + h)
    p.build(col)
    p = Piece("FURN_concierge_desk")
    p.bb("walnut_millwork", -7.8, -5.2, z, -4.2, -4.4, z + 1.05)
    p.bb("travertine_furniture", -7.9, -5.3, z + 1.05, -4.1, -4.3, z + 1.12)
    p.build(col, bevel=0.01)
    # AMN-01: central coffer of deep walnut slats (running N-S) inside a white plaster border with a cove
    p = Piece("DECOR_slat_ceiling")
    for k in range(int(20 / 0.22)):
        x = -21 + k * 0.22
        p.bb("canopy_soffit_wood", x, -13.8, z + h - 0.32, x + 0.07, -3.8, z + h - 0.02)
    p.build(col)
    p = Piece("DECOR_ceiling_border")
    for (a, b, c, d) in ((-24, -15.9, 2, -13.8), (-24, -3.8, 2, -2.1), (-24, -13.8, -21, -3.8), (-1, -13.8, 2, -3.8)):
        p.bb("ceiling_white", a, b, z + h - 0.45, c, d, z + h - 0.35)
    p.bb("led_warm", -21, -13.85, z + h - 0.36, -1, -13.8, z + h - 0.34)
    p.bb("led_warm", -21, -3.85, z + h - 0.36, -1, -3.8, z + h - 0.34)
    p.build(col)
    ch = Piece("LIGHT_ring_chandelier")
    ch.torus("brushed_brass", (0, 0, 0), 1.2, 0.035, 64, 10)
    ch.torus("led_warm", (0, 0, -0.04), 1.2, 0.015, 64, 8)
    ch.torus("brushed_brass", (0, 0, -0.55), 0.85, 0.03, 64, 10)
    ch.torus("led_warm", (0, 0, -0.59), 0.85, 0.013, 64, 8)
    for k in range(3):
        a = k * 2 * math.pi / 3
        ch.cyl("brushed_brass", (math.cos(a) * 1.2, math.sin(a) * 1.2, 0.7), 0.003, 1.4, 6)
    ch.build(col, (-6, -7.2, z + 3.9))
    # seating group on the walnut (east) side, as in AMN-01: curved boucle sofa against the panelling,
    # two cognac chairs facing it across a travertine block table, olive tree in a stone pot behind
    rug(col, (-2.6, -10.2, z), 3.6, 4.6, mat="jute_rug")
    sofa_curved(col, (-0.9, -10.2, z), -math.pi / 2)            # back to the walnut wall (+x)
    lounge_chair(col, (-4.4, -9.3, z), math.pi / 2 + 0.3, ottoman=False)   # facing +x, toed in
    lounge_chair(col, (-4.4, -11.1, z), math.pi / 2 - 0.3, ottoman=False)
    block_table(col, (-2.6, -10.2, z), math.pi / 2, 1.3, 0.75, 0.36)
    olive_tree(col, (-1.2, -5.6, z), 4.2, 0.7)
    olive_tree(col, (-19.5, -5.0, z), 3.8, 0.6)
    # ---- AMN-01 dressing (reference_images/amenities/AMN-01.jpg): the room read empty
    # fluted walnut wainscot on the east wall (vertical slats to 2.7 m, brass cap), door opening kept clear
    p = Piece("DECOR_lobby_fluted_walnut")
    y = -15.8
    while y < -2.2:
        if not (-6.05 < y < -3.95):
            p.bb("walnut_millwork", 1.86, y, z, 1.93, y + 0.05, z + 2.7)
        y += 0.09
    p.bb("brushed_brass", 1.84, -15.8, z + 2.7, 1.94, -6.05, z + 2.72)
    p.bb("brushed_brass", 1.84, -3.95, z + 2.7, 1.94, -2.2, z + 2.72)
    p.build(col)
    # book-matched travertine feature: bronze reveals either side, warm light grazing down it from the ceiling
    p = Piece("DECOR_lobby_feature_reveals")
    for x in (-9.56, -2.5):
        p.bb("dark_bronze_metal", x, -2.42, z, x + 0.06, -2.06, z + h)
    p.build(col)
    area_light(lights, "L_lobby_feature_graze", (-6.0, -2.75, z + h - 0.25), (6.8, 0.25), 220)
    # west seating group: curved sofa, two cognac chairs, travertine drum table on a wool rug, floor lamp
    rug(col, (-15.6, -9.4, z), 4.4, 3.6, mat="jute_rug")
    sofa_curved(col, (-17.6, -9.4, z), math.pi / 2)              # back to the west, facing the room
    lounge_chair(col, (-13.6, -8.5, z), -math.pi / 2 - 0.3, ottoman=False)
    lounge_chair(col, (-13.6, -10.3, z), -math.pi / 2 + 0.3, ottoman=False)
    coffee_table_round(col, (-15.6, -9.4, z), 0.6, 0.38)
    p = Piece("DECOR_lobby_table_styling")
    book_stack(p, -15.35, -9.25, z + 0.38, 3, 0.3, 0.22)
    bowl(p, -15.9, -9.6, z + 0.38, 0.16)
    p.build(col)
    floor_lamp(col, (-18.6, -7.4, z))
    # console on the north wall (left of the feature) with ceramics, a bowl and a large abstract above
    credenza(col, (-15.5, -2.08, z), 0, 2.6, top="travertine_furniture", name="FURN_lobby_console")
    abstract_art(col, (-15.5, -2.08, z + 2.35), 0, 2.4, 1.6, name="DECOR_lobby_art")
    # olive trees in big stone planters (real models when downloaded)
    olive_tree(col, (-21.6, -13.4, z), 4.0, 0.6)
    olive_tree(col, (-10.8, -3.2, z), 3.4, 0.55)
    # benches by the entrance glass
    bench(col, (-12.5, -14.6, z), 0, 1.8)
    bench(col, (-3.5, -14.6, z), 0, 1.8)
    area_light(lights, "L_lobby_west", (-15.6, -9.4, z + h - 0.6), (5, 4), 90)
    area_light(lights, "L_lobby", (-11, -9, z + h - 0.5), (18, 9), 160)    # 1400 x FILL washed the room out; the sun through the glass carries it
    point_light(lights, "L_lobby_chandelier", (-6, -7.2, z + 3.6), 250, 1.0)


# ----------------------------------------------------------------------------- FITNESS (AMN-03)
def build_fitness(col, lights):
    """AMN-03 (gallery/ref-amn-03.jpg): long room with walnut slat ceiling crossed by linear LED lines, travertine
    columns, free weights on the west side, treadmills and bikes facing the east windows. The podium keeps its
    slot windows (EXT-01/07) - the gallery image shows full-height glass, which the exterior design does not have."""
    z = level_z("L2") + 0.15
    h = level_z("L3") - 0.5 - z          # slat ceiling hangs just below the 0.5 m roof-deck slab (was hidden inside it)
    p = Piece("FLOOR_fitness_rubber")
    p.bb("rubber_floor", 24.5, -15.5, z, 39.5, 7.5, z + 0.02)
    p.build(col)
    p = Piece("DECOR_fitness_slat_ceiling")
    for k in range(int(15 / 0.15)):
        x = 24.5 + k * 0.15
        p.bb("walnut_millwork", x, -15.5, z + h - 0.05, x + 0.07, 7.5, z + h)
    for k in range(7):                                               # linear LED lines across the slats
        y = -13.0 + k * 3.0
        p.bb("led_warm", 25.5, y - 0.02, z + h - 0.07, 38.5, y + 0.02, z + h - 0.05)
    p.build(col)
    p = Piece("DECOR_mirror_wall")
    p.bb("mirror", 24.4, -14, z, 24.46, 6, z + 2.6)
    p.build(col)
    for y in (-10.0, -4.0, 2.0):
        stone_column(col, 38.7, y, z, h)
        stone_column(col, 25.3, y, z, h)
    for k in range(5):
        treadmill(col, (37.2, -8.2 + k * 1.6, z), -math.pi / 2)            # facing the east windows
    for k in range(3):
        spin_bike(col, (37.4, -13.4 + k * 1.3, z), -math.pi / 2)
    power_rack(col, (27.2, -6.5, z), math.pi / 2)
    power_rack(col, (27.2, -2.0, z), math.pi / 2)
    dumbbell_rack(col, (25.2, -11.0, z), -math.pi / 2, 3.0)
    cable_machine(col, (26.2, 3.5, z), math.pi / 2)
    weight_bench(col, (29.6, -10.8, z), 0.0)
    weight_bench(col, (30.4, -6.5, z), math.pi / 2)
    area_light(lights, "L_fitness", (32, -4, z + h - 0.15), (14, 20), 1400)


# ----------------------------------------------------------------------------- SKY LOUNGE (AMN-08/09)
def build_sky_lounge(col, lights):
    """AMN-08 (gallery/ref-amn-08.jpg): curved Calacatta bar with leather stools in front of a back-lit onyx bottle
    wall on the walnut-clad lift core, curved walnut canopy with linear pendants, travertine columns, lounge groups of
    cognac and olive-velvet tub chairs on jute along the north and west glass, sunset to the west."""
    z = level_z("L20") + 0.17
    h = 4.0
    p = Piece("DECOR_core_cladding")                                  # lift core (14 x 9) clad in walnut / travertine
    p.bb("walnut_millwork", -7, -4.5, z, 7, 4.5, z + h - 0.3)
    p.build(col)
    # back bar on the core's north face
    p = Piece("DECOR_onyx_shelving")
    p.bb("onyx_backlit", -5.2, 4.5, z + 1.0, 4.0, 4.56, z + 3.3)
    import random
    rnd = random.Random(20)
    for k in range(3):
        zs = z + 1.35 + k * 0.62
        p.bb("brushed_brass", -5.2, 4.56, zs - 0.02, 4.0, 4.86, zs)
        x = -5.1
        while x < 3.9:
            hb = rnd.uniform(0.22, 0.34)
            p.cyl(rnd.choice(("bottle_amber", "bottle_amber", "bottle_clear")), (x + 0.04, 4.72, zs + hb / 2), 0.04, hb, 10)
            x += rnd.uniform(0.1, 0.2)
    p.bb("travertine_podium", -6.2, 4.5, z, -5.2, 4.7, z + h - 0.3)
    p.bb("travertine_podium", 4.0, 4.5, z, 5.0, 4.7, z + h - 0.3)
    p.build(col)
    p = Piece("FURN_back_counter")
    p.bb("walnut_millwork", -5.2, 4.56, z, 4.0, 5.2, z + 0.92)
    p.bb("calacatta_marble", -5.2, 4.56, z + 0.92, 4.0, 5.22, z + 0.95)
    p.build(col, bevel=0.005)
    # curved bar: straight run along x, curving north at the east end
    p = Piece("FURN_sky_bar")
    def bar_seg(cx, cy, length, ang, nx, ny):
        """(nx, ny) = unit normal pointing to the bartender side."""
        obox(p, "calacatta_marble", (cx, cy, z + 0.53), (length, 0.08, 1.06), ang)                       # front panel
        obox(p, "calacatta_marble", (cx + nx * 0.3, cy + ny * 0.3, z + 1.1), (length, 0.75, 0.06), ang)  # top
        obox(p, "walnut_millwork", (cx + nx * 0.35, cy + ny * 0.35, z + 0.45), (length, 0.5, 0.9), ang)
        obox(p, "brushed_brass", (cx - nx * 0.15, cy - ny * 0.15, z + 0.2), (length, 0.04, 0.04), ang)   # foot rail
    bar_seg(-1.6, 6.6, 6.8, 0.0, 0.0, -1.0)
    R, cx0, cy0 = 1.4, 1.8, 5.2      # the east end curves back south to the back counter
    n = 10
    for i in range(n):
        a = (math.pi / 2) * (i + 0.5) / n
        px, py = cx0 + R * math.cos(a), cy0 + R * math.sin(a)
        bar_seg(px, py, R * (math.pi / 2) / n + 0.02, a + math.pi / 2, -math.cos(a), -math.sin(a))
    p.build(col, bevel=0.006)
    for k in range(8):
        bar_stool(col, (-4.6 + k * 0.82, 7.05, z), 0.0)
    for k in range(2):
        a = 0.45 + k * 0.6
        bar_stool(col, (cx0 + (R + 0.5) * math.cos(a), cy0 + (R + 0.5) * math.sin(a), z), a - math.pi / 2)
    # curved walnut canopy over the bar + linear pendants
    p = Piece("DECOR_bar_canopy")
    p.bb("walnut_millwork", -5.6, 4.5, z + h - 0.75, 1.8, 7.4, z + h - 0.5)
    p.cyl("walnut_millwork", (1.8, 5.6, z + h - 0.625), 1.8, 0.25, 40)
    p.bb("led_warm", -5.6, 7.4, z + h - 0.76, 1.8, 7.42, z + h - 0.74)
    p.build(col, bevel=0.02)
    for k in range(3):
        pendant_linear(col, (-4.2 + k * 2.2, 6.3, z + h - 1.35), 0.0, 1.2, 0.6)
    for (x, y) in ((-9.0, 9.0), (-1.5, 9.0), (8.6, 8.2)):
        stone_column(col, x, y, z, h, 0.4)
    # lounge groups
    groups = ((-11.6, 10.0), (-6.0, 10.4), (0.4, 10.4), (6.2, 10.4), (11.6, 9.8), (-11.6, 3.0), (11.4, 3.0), (-11.6, -3.0), (11.4, -3.0))
    for gi, (gx, gy) in enumerate(groups):
        rug(col, (gx, gy, z), 3.0, 2.6, mat="jute_rug")
        if gi % 2:
            coffee_table_round(col, (gx, gy, z), 0.45, 0.42)
        else:
            block_table(col, (gx, gy, z), 0.0, 1.0, 0.7, 0.4)
        for a_ in range(4):
            ang = a_ * math.pi / 2 + math.pi / 4 + gi * 0.2
            tub_chair(col, (gx + math.cos(ang) * 1.05, gy + math.sin(ang) * 1.05, z), ang - math.pi / 2,
                      "olive_velvet" if (a_ + gi) % 2 else "cognac_leather")
        pz = Piece("DECOR_table_styling")
        book_stack(pz, gx - 0.12, gy, 0.42, 2, 0.26, 0.18)
        bowl(pz, gx + 0.2, gy + 0.05, 0.42, 0.11, "white_ceramic")
        pz.build(col, (0, 0, z))
    area_light(lights, "L_sky_lounge", (0, 8, z + h - 0.1), (26, 7), 1100)
    area_light(lights, "L_sky_lounge_ends", (0, 0, z + h - 0.1), (28, 12), 500)
    # terrace fire lounge on the L19 roof (south strip)
    tz = level_z("L20") + 0.06
    p = Piece("FURN_fire_table")
    p.bb("travertine_furniture", -1.4, -0.4, 0, 1.4, 0.4, 0.4)
    p.bb("fire", -1.1, -0.1, 0.4, 1.1, 0.1, 0.46)
    p.build(col, (-6, -7.5, tz))
    sofa_straight(col, (-6, -6.6, tz), math.pi, 3.0, "oatmeal_linen")
    sofa_straight(col, (-6, -8.45, tz), 0.0, 3.0, "oatmeal_linen")
    point_light(lights, "L_fire", (-6, -7.5, tz + 0.7), 120, 0.4, (1.0, 0.55, 0.25))


# ----------------------------------------------------------------------------- PENTHOUSE great room (PH-01/02)
def build_penthouse(col, lights, level="L18"):
    """PH-01 (gallery/ref-ph-01.jpg): book-matched Calacatta fireplace pier on the south glass with lit walnut niches
    either side, curved boucle sofa + cognac chairs + travertine block table on jute, grand piano by the glass,
    walnut dining for ten with cane chairs under a linen pendant, sideboard + large abstract, tray ceiling, downlights."""
    z = level_z(level) + 0.17
    ceil = 3.2
    gy = -8.75                                                      # inside face of the south glass (L18 plate y -9..13)
    p = Piece("DECOR_PH_fireplace_wall")
    p.bb("calacatta_marble", -12.6, gy, z, -9.4, gy + 0.45, z + ceil)
    p.bb("black_glass", -12.0, gy + 0.44, z + 0.45, -10.0, gy + 0.46, z + 0.85)
    p.bb("fire", -11.9, gy + 0.43, z + 0.5, -10.1, gy + 0.455, z + 0.62)
    p.bb("travertine_furniture", -12.6, gy + 0.45, z, -9.4, gy + 0.75, z + 0.06)
    p.build(col)
    bookshelf(col, (-13.05, gy + 0.42, z), math.pi, 0.9, ceil - 0.1, 0.4, lower=True, leds=True, bays=1)
    bookshelf(col, (-8.95, gy + 0.42, z), math.pi, 0.9, ceil - 0.1, 0.4, lower=True, leds=True, bays=1)
    rug(col, (-11.0, -5.6, z), 4.6, 3.6)
    sofa_round(col, (-13.35, -5.7, z), -math.pi / 2, R=1.6, arc=120, name="FURN_PH_sofa")
    lounge_chair(col, (-9.1, -4.6, z), -1.07, ottoman=False)
    lounge_chair(col, (-8.7, -6.2, z), -1.77, ottoman=False)
    block_table(col, (-11.1, -5.7, z), 0.0, 1.3, 0.8, 0.36)
    p = Piece("DECOR_coffee_table_styling")
    book_stack(p, -11.3, -5.6, 0.36, 3, 0.3, 0.22)
    bowl(p, -10.8, -5.8, 0.36, 0.14, "white_ceramic")
    p.build(col, (0, 0, z))
    potted_olive(col, (-7.6, -7.9, z), 2.4, 0.38)
    grand_piano(col, (-15.4, -7.2, z), math.pi * 0.85)
    dining_cane(col, (-15.0, -3.2, z), math.pi / 2, 3.4, 1.1, seats=10)
    linen_pendant(col, (-15.0, -3.2, z + ceil - 1.0), math.pi / 2, 1.7)
    point_light(lights, "L_PH_dining", (-15.0, -3.2, z + ceil - 1.25), 60, 0.4)
    p = Piece("WALL_PH_gallery")                                      # gallery wall on the west side: sideboard + art
    p.bb("warm_plaster_walls", -17.9, -1.8, z, -17.45, 3.2, z + ceil)
    p.build(col)
    credenza(col, (-17.45, 0.7, z), math.pi / 2, 2.6)
    abstract_art(col, (-17.45, 0.7, z + 1.85), math.pi / 2, 2.0, 1.3)
    island(col, (-6.0, 8.5, z), 0.0, 4.0, 1.2)
    for k in range(6):
        fluted_stool(col, (-7.7 + k * 0.68, 7.65, z), math.pi)
    p = Piece("DECOR_PH_tray_ceiling")                                # perimeter soffit -> tray ceiling
    for (a0, b0, a1, b1) in ((-17.9, gy, -7.0, gy + 0.9), (-17.9, gy, -17.0, 4.5)):
        p.bb("ceiling_white", a0, b0, z + ceil - 0.3, a1, b1, z + ceil - 0.02)
    p.build(col)
    downlights(col, -16.6, -7.6, -7.8, 3.6, z + ceil - 0.01, 2.2)
    curtains(col, -17.8, -8.7, -2.6, -8.7, z, ceil - 0.05)
    curtains(col, -17.85, -8.6, -17.85, -1.9, z, ceil - 0.05)
    area_light(lights, "L_PH_great_room", (-11, -3, z + ceil - 0.02), (11, 10), 1300)


# ----------------------------------------------------------------------------- instancing to all typical floors
def instance_units(src_cols, src_level="L10"):
    """Mirror-instance Unit A (A_SW) and Unit B (B_S) furniture to every unit of every typical floor."""
    z10 = level_z(src_level)
    inst_col = coll("INSTANCES_typical_floors", coll("MERIDIAN_WILSHIRE"))
    n = 0
    for f in SPEC["floors"]:
        if f["type"] != "typical":
            continue
        zf = level_z(f["level"])
        for name, sc_list in (("A", [(1, 1), (-1, 1), (1, -1), (-1, -1)]), ("B", [(1, 1), (1, -1)])):
            src = src_cols[name]
            src.instance_offset = (0, 0, z10)
            for (sx, sy) in sc_list:
                if f["level"] == src_level and (sx, sy) == (1, 1):
                    continue
                e = bpy.data.objects.new(f"INST_{f['level']}_{name}_{'E' if sx < 0 else 'W'}{'N' if sy < 0 else 'S'}", None)
                e.instance_type = "COLLECTION"
                e.instance_collection = src
                e.location = (0, 0, zf)
                e.scale = (sx, sy, 1)
                e["level"] = f["level"]
                inst_col.objects.link(e)
                n += 1
    print(f"[interiors] {n} unit instances placed on typical floors")


# ----------------------------------------------------------------------------- reference-image cameras for interiors
INTERIOR_CAMS = {
    # name: ((x, y, level, eye), (target x, y, level, height), lens mm). Composed to match the AI-finished gallery
    # images (web/gallery/). UA-01 and UB-01 look into the mirrored unit copies (A_SE, B_N) on L10.
    "UA-01": ((14.2, -7.9, "L10", 1.55), (18.0, -12.3, "L10", 0.95), 20),
    "UA-02": ((-18.35, -9.0, "L10", 1.45), (-18.35, -4.3, "L10", 1.3), 20),
    "UA-03": ((-12.55, -9.35, "L10", 1.5), (-9.0, -10.95, "L10", 1.05), 20),
    "UA-04": ((-10.4, -8.42, "L10", 1.5), (-10.55, -5.7, "L10", 1.2), 14),
    "UA-05": ((-16.95, -3.95, "L10", 1.5), (-19.9, -0.6, "L10", 1.05), 18),
    "UA-07": ((-12.75, -3.95, "L10", 1.45), (-12.75, -0.1, "L10", 1.25), 16),
    "UA-08": ((-16.1, -11.4, "L10", 1.5), (-19.0, -15.3, "L10", 1.25), 18),
    "UB-01": ((0.4, 7.4, "L10", 1.55), (6.0, 12.0, "L10", 1.0), 18),
    "UB-02": ((-1.0, -10.75, "L10", 1.5), (-1.0, -6.4, "L10", 1.25), 20),
    "AMN-01": ((-8.5, -15.4, "L1", 1.6), (-6.0, -2.2, "L1", 2.2), 16),
    "AMN-03": ((31.0, -15.1, "L2", 1.6), (31.8, 7.0, "L2", 1.4), 18),
    "AMN-08": ((6.6, 8.4, "L20", 1.6), (-14.0, 6.4, "L20", 1.3), 16),
    "PH-01": ((-9.0, 2.6, "L18", 1.6), (-12.0, -8.8, "L18", 1.2), 16),
}

# lights are not part of the instanced unit collections: the mirrored units seen by UA-01 / UB-01 get copies
MIRRORED_LIGHTS = {"L_A_": (-1, 1), "L_B_": (1, -1)}


def mirror_unit_lights(lights):
    for ob in list(lights.objects):
        for prefix, (sx, sy) in MIRRORED_LIGHTS.items():
            if ob.name.startswith(prefix) and ob.type == "LIGHT":
                c = ob.copy()
                c.name = ob.name + "_mirror"
                c.location = (ob.location.x * sx, ob.location.y * sy, ob.location.z)
                lights.objects.link(c)


def build_interior_cameras():
    col = coll("Cameras_interiors", coll("Cameras"))
    ref_root = os.path.join(ROOT, "reference_images")
    for shot, ((x, y, lv, e), (tx, ty, tlv, te), lens) in INTERIOR_CAMS.items():
        cd = bpy.data.cameras.new("REF_" + shot)
        cd.lens, cd.clip_start = lens, 0.05
        ob = bpy.data.objects.new("REF_" + shot, cd)
        ob.location = (x, y, level_z(lv) + 0.17 + e)
        tgt = Vector((tx, ty, level_z(tlv) + 0.17 + te))
        d = tgt - ob.location
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        ob.rotation_euler.x = math.radians(90)                     # verticals corrected like the reference photos
        cd.shift_y = 0.0
        img = None
        for sub in ("typical_units", "amenities", "rooftop", "penthouse"):
            for ext in (".jpg", ".png"):
                pth = os.path.join(ref_root, sub, shot + ext)
                if os.path.exists(pth):
                    img = pth
        if img:
            cd.show_background_images = True
            bgi = cd.background_images.new()
            bgi.image = bpy.data.images.load(img, check_existing=True)
            bgi.alpha = 0.5
            bgi.display_depth = "FRONT"
        ob["reference_image"] = shot
        ob["exposure"] = 2.0              # interiors are exposed brighter than the exteriors, as in the gallery images
        ob["look"] = "AgX - Base Contrast"   # softer than the exteriors' Medium High: bright, airy rooms
        col.objects.link(ob)


# ----------------------------------------------------------------------------- main
def build(instance=True):
    M.clear()
    M.update(materials_lib.build_library(SPEC))
    root = coll("MERIDIAN_WILSHIRE")
    icol = coll("Interiors", root)
    lights = coll("Lights_interiors", coll("Lights"))
    cols = {k: coll(f"UNIT_{k}_furniture", icol) for k in ("A", "B")}
    build_unit_A(cols["A"], lights)
    build_unit_B(cols["B"], lights)
    if instance:
        mirror_unit_lights(lights)
    for name, fn in (("Lobby", build_lobby), ("Fitness", build_fitness), ("SkyLounge", build_sky_lounge), ("Penthouse", build_penthouse)):
        fn(coll(f"INT_{name}", icol), lights)
    for k, c in cols.items():
        for ob in c.objects:
            ob["level"] = "L10"
    for name in ("Lobby", "Fitness", "SkyLounge", "Penthouse"):
        lv = {"Lobby": "L1", "Fitness": "L2", "SkyLounge": "L20", "Penthouse": "L18"}[name]
        for ob in bpy.data.collections[f"INT_{name}"].objects:
            ob["level"] = lv
    if instance:
        instance_units(cols)
    build_interior_cameras()
    # lamp shades glow by emission; their bulbs sit inside them, so a shade that casts shadows paints a dark blot on
    # the ceiling above every pendant (UA-01 paper lanterns). Shades let light through instead.
    for ob in icol.all_objects:
        if ob.name.startswith("LIGHT_") and ob.type == "MESH":
            ob.visible_shadow = False
    nobj = sum(len(c.all_objects) for c in [icol])
    print(f"[interiors] {nobj} interior objects")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build(instance="--no-instances" not in argv)
    if "--out" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(argv[argv.index("--out") + 1]))
