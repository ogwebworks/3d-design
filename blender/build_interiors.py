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

    def torus(self, mat, c, R, r, segs=48, tube=10):
        before = set(self.bm.faces)
        verts = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ring = []
            for j in range(tube):
                b = 2 * math.pi * j / tube
                p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
                ring.append(self.bm.verts.new(p + Vector(c)))
            verts.append(ring)
        for i in range(segs):
            for j in range(tube):
                a, b = verts[i][j], verts[(i + 1) % segs][j]
                cc, d = verts[(i + 1) % segs][(j + 1) % tube], verts[i][(j + 1) % tube]
                self.bm.faces.new((a, b, cc, d))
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
        return ob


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
    return p.build(col, loc, rot, bevel=0.03)


def coffee_table_round(col, loc, r=0.55, h=0.38, mat="travertine_furniture"):
    """DET-03: round honed travertine top on a cylinder pedestal."""
    p = Piece("FURN_coffee_table")
    p.cyl(mat, (0, 0, h - 0.04), r, 0.08, 48)
    p.cyl(mat, (0, 0, (h - 0.08) / 2), r * 0.5, h - 0.08, 40)
    return p.build(col, loc, bevel=0.015, smooth=True)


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


def bed(col, loc, rot=0, w=1.95, l=2.1, bedding="bedding_ivory", accent="oatmeal_linen", headboard_w=3.4, nightstands=True):
    """DET-05: walnut platform, upholstered linen headboard wall, ivory bedding, floating nightstands + lamps."""
    p = Piece("FURN_bed")
    p.bb("walnut_millwork", -w / 2 - 0.1, -l, 0.0, w / 2 + 0.1, 0.0, 0.28)
    p.bb(bedding, -w / 2, -l + 0.05, 0.28, w / 2, -0.05, 0.55)
    p.bb(accent, -w / 2 - 0.02, -l + 0.02, 0.45, w / 2 + 0.02, -l + 0.8, 0.58)        # throw
    for sx in (-0.45, 0.45):
        p.box(bedding, (sx * w / 1.95, -0.32, 0.66), (0.7, 0.22, 0.42))
        p.box(accent, (sx * w / 1.95, -0.5, 0.62), (0.55, 0.16, 0.34))
    p.bb("oatmeal_linen", -headboard_w / 2, 0.0, 0.0, headboard_w / 2, 0.12, 1.25)
    if nightstands:
        for sx in (-1, 1):
            x = sx * (w / 2 + 0.38)
            p.bb("walnut_millwork", x - 0.28, -0.42, 0.42, x + 0.28, 0.0, 0.6)
            p.cyl("white_ceramic", (x, -0.22, 0.76), 0.08, 0.28, 20)
            p.cyl("lamp_shade_glow", (x, -0.22, 0.98), 0.15, 0.2, 24, r2=0.12)
    return p.build(col, loc, rot, bevel=0.03)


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
    return p.build(col, loc, smooth=True)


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


def curtains(col, x0, y0, x1, y1, z0, h, name="DECOR_sheers", stack=0.7):
    """Ceiling-pocket oatmeal linen sheers, OPEN: gathered in soft folds into a stack at each end of the
    window line (as in UA-01/UA-03), with the ceiling track running the full length."""
    p = Piece(name)
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    along_x = abs(x1 - x0) > abs(y1 - y0)
    st = min(stack, L * 0.25)
    for s0 in (0.0, L - st):                                   # two gathered stacks
        n = max(3, int(st / 0.07))
        for i in range(n):
            d = s0 + (i + 0.5) * st / n
            off = 0.06 * math.sin(i * 2.1)
            x, y = x0 + ux * d, y0 + uy * d
            if along_x:
                p.box("sheer_linen", (x, y + off, z0 + h / 2), (st / n * 1.4, 0.02, h))
            else:
                p.box("sheer_linen", (x + off, y, z0 + h / 2), (0.02, st / n * 1.4, h))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    p.box("dark_bronze_metal", (cx, cy, z0 + h + 0.02), (L if along_x else 0.05, 0.05 if along_x else L, 0.03))
    return p.build(col)


# --- kitchen & millwork (UA-02, UB-02, PH-02, DET-12)
def kitchen_run(col, x0, x1, y_wall, z0, ceil, facing=-1, fridge_left=True):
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


def bookshelf(col, loc, rot=0, w=2.6, h=2.6, d=0.38):
    """UA-07 / PH-05 walnut shelving wall with books and ceramics."""
    import random
    rnd = random.Random(int(loc[0] * 7 + loc[1] * 13))
    p = Piece("FURN_bookshelf")
    p.bb("walnut_millwork", -w / 2, 0, 0, w / 2, d, 0.04)
    p.bb("walnut_millwork", -w / 2, 0, h - 0.04, w / 2, d, h)
    p.bb("walnut_millwork", -w / 2, d - 0.02, 0, w / 2, d, h)
    for k in range(5):
        x = -w / 2 + k * w / 4
        p.bb("walnut_millwork", x - 0.02, 0, 0, x + 0.02, d, h)
    for r in range(1, 6):
        z = r * h / 6
        p.bb("walnut_millwork", -w / 2, 0, z - 0.02, w / 2, d, z + 0.02)
        x = -w / 2 + 0.08
        while x < w / 2 - 0.15:
            if rnd.random() < 0.7:
                bw = rnd.uniform(0.02, 0.05)
                bh = rnd.uniform(0.2, 0.3)
                p.bb(rnd.choice(("oatmeal_linen", "terracotta_linen", "cognac_leather", "bedding_ivory", "olive_velvet")),
                     x, 0.05, z + 0.02, x + bw, 0.3, z + 0.02 + bh)
                x += bw + 0.004
            else:
                p.cyl("white_ceramic", (x + 0.08, 0.18, z + 0.12), 0.07, 0.2, 16)
                x += 0.3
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
    p.torus("brushed_brass", (0, 0.02, 1.65), 0.42, 0.015)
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
            p.torus("led_warm", (x, -0.005, 1.55), 0.36, 0.008)
            p.cyl("mirror", (x, -0.015, 1.55), 0.34, 0.012, 48, axis="Y")
            p.torus("brushed_brass", (x, -0.02, 1.55), 0.345, 0.012)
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
        p.torus("appliance_steel", (0, -0.63, z + 0.42), 0.21, 0.015)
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


def area_light(col, name, loc, size, energy, color=WARM, shape="RECTANGLE"):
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

    # great room: living (UA-01)
    rug(col, (-18.4, -10.4, Z()), 3.8, 2.8)
    sectional_L(col, (-18.4, -8.95, Z()), 0.0)
    lounge_chair(col, (-19.6, -12.1, Z()), math.pi + 0.35, ottoman=False)
    lounge_chair(col, (-17.2, -12.1, Z()), math.pi - 0.35, ottoman=False)
    coffee_table_round(col, (-18.3, -10.6, Z()))
    side_table(col, (-20.6, -8.7, Z()))
    olive_tree(col, (-20.5, -12.5, Z()), 2.1)
    art(col, (-12.88, -10.9, Z(1.55)), -math.pi / 2, 1.3, 1.1)
    # dining (UA-01)
    dining_set(col, (-14.6, -10.6, Z()), math.pi / 2)
    pendant_drum(col, (-14.6, -10.6, Z(ceil - 1.05)), 0.42)
    point_light(lights, "L_A_dining_pendant", (-14.6, -10.6, Z(ceil - 1.25)), 60, 0.2)
    # kitchen (UA-02)
    kitchen_run(col, -20.0, -15.6, -4.26, z, ceil, facing=-1, fridge_left=True)
    island(col, (-17.6, -6.5, Z()), 0.0)
    for k in range(4):
        stool(col, (-18.7 + k * 0.72, -7.35, Z()), math.pi)
    for k in range(3):
        pendant_linear(col, (-17.6, -6.5, Z(ceil - 0.8)), 0, 0.8) if k == 1 else pendant_globe(col, (-18.6 + k * 1.0, -6.5, Z(ceil - 0.85)))
    curtains(col, -20.85, -12.8, -12.95, -12.8, z, ceil - 0.05)
    curtains(col, -20.8, -12.85, -20.8, -4.35, z, ceil - 0.05)
    area_light(lights, "L_A_great_room", (-17, -8.6, Z(ceil - 0.02)), (6.0, 6.0), 650)
    # primary bedroom (UA-03): headboard on the bath wall, facing the south glass
    rug(col, (-10.8, -11.1, Z()), 2.8, 2.4)
    bed(col, (-10.8, -8.7, Z()), 0.0, headboard_w=3.6)
    p = Piece("DECOR_walnut_headboard_panel")
    p.bb("walnut_millwork", -12.7, -8.68, 0, -8.9, -8.64, ceil - 0.05)
    p.build(col, (0, 0, z))
    bench(col, (-10.8, -11.25, Z()), 0.0)
    curtains(col, -12.7, -12.8, -8.95, -12.8, z, ceil - 0.05)
    area_light(lights, "L_A_primary", (-10.8, -10.8, Z(ceil - 0.02)), (2.5, 2.5), 140)
    # primary bath (UA-04): double vanity on the hall wall, tub on the west wall, shower, WC
    wall_tile(col, -12.74, -8.55, -8.86, -5.66, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    wall_tile(col, -12.74, -5.72, -8.86, -5.66, z, 1.2)
    wall_tile(col, -12.74, -8.55, -12.68, -5.66, z, 1.2)
    vanity(col, (-11.4, -5.66, Z()), math.pi, 1.6)
    bathtub(col, (-12.15, -7.4, Z()), math.pi / 2)
    shower(col, -9.95, -6.95, -8.86, -5.66, z, ceil, glass_side="x0")
    toilet(col, (-8.86, -7.9, Z()), math.pi / 2)
    # UA-04 shows a window over the tub, but the plan puts this bath inside the unit: a back-lit onyx panel
    # gives the same glow without breaking the plan (docs/06 conflict 3)
    p = Piece("DECOR_onyx_window_panel")
    p.bb("onyx_backlit", -12.67, -8.1, 0.75, -12.64, -6.7, ceil - 0.35)
    p.build(col, (0, 0, z))
    area_light(lights, "L_A_bath", (-10.8, -7.1, Z(ceil - 0.02)), (1.8, 1.4), 70)
    # hall / foyer (UA-10)
    console(col, (-11.6, -4.26, Z()), math.pi)
    area_light(lights, "L_A_hall", (-10.8, -4.9, Z(ceil - 0.02)), (2.0, 0.6), 25)
    # bedroom 2 (UA-05): headboard on the north (demising) wall
    rug(col, (-18.7, -2.6, Z()), 2.2, 1.8)
    bed(col, (-18.7, -0.05, Z()), math.pi, w=1.6, l=2.0, bedding="bedding_ivory", accent="terracotta_linen", headboard_w=1.8)
    desk(col, (-20.45, -3.3, Z()), math.pi / 2, 1.2, 0.6)
    chair(col, (-19.95, -3.3, Z()), -math.pi / 2)
    curtains(col, -20.8, -4.1, -20.8, -0.15, z, ceil - 0.05)
    area_light(lights, "L_A_bed2", (-18.8, -2.1, Z(ceil - 0.02)), (2.0, 2.0), 90)
    # den (UA-07)
    bookshelf(col, (-12.8, -0.06, Z()), math.pi, 2.6, 2.6)
    lounge_chair(col, (-13.4, -2.6, Z()), -0.5)
    side_table(col, (-12.3, -3.3, Z()))
    rug(col, (-12.8, -2.2, Z()), 2.2, 1.6)
    area_light(lights, "L_A_den", (-12.8, -2.1, Z(ceil - 0.02)), (1.8, 1.8), 70)
    # bath 2 (UA-06)
    wall_tile(col, -16.74, -4.14, -14.46, -1.66, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    vanity(col, (-15.6, -4.14, Z()), math.pi, 0.9, double=False, mat="white_oak_furniture", top="white_ceramic")
    shower(col, -16.74, -2.7, -15.4, -1.66, z, ceil, glass_side="x1")
    toilet(col, (-14.46, -2.3, Z()), math.pi / 2)
    area_light(lights, "L_A_bath2", (-15.6, -2.9, Z(ceil - 0.02)), (1.2, 1.2), 40)
    # powder (UA-09) + laundry (UA-12)
    wall_tile(col, -11.14, -4.14, -11.08, -2.26, z, ceil - 0.05, "walnut_millwork", "DECOR_powder_panelling")
    pedestal_basin(col, (-10.0, -2.55, Z()))
    toilet(col, (-11.14, -3.5, Z()), -math.pi / 2)
    washer_dryer(col, (-10.6, -0.06, Z()), math.pi)
    p = Piece("FURN_laundry_counter")
    p.bb("matte_white_lacquer", -10.2, -0.62, 0, -8.9, -0.06, 0.88)
    p.bb("calacatta_marble", -10.2, -0.64, 0.88, -8.9, -0.06, 0.92)
    p.build(col, (0, 0, z))
    area_light(lights, "L_A_powder", (-10.0, -3.2, Z(ceil - 0.02)), (0.8, 0.8), 25)
    # balcony (UA-08)
    bz = level_z(level) + 0.05
    p = Piece("FURN_balcony_table")
    p.cyl("teak", (0, 0, 0.72), 0.45, 0.04, 32)
    p.cyl("teak", (0, 0, 0.36), 0.05, 0.72, 12)
    p.build(col, (-19.3, -14.1, bz))
    chair(col, (-19.9, -14.1, bz), -math.pi / 2, "teak", "oatmeal_linen")
    chair(col, (-18.7, -14.1, bz), math.pi / 2, "teak", "oatmeal_linen")
    olive_tree(col, (-22.4, -14.4, bz), 1.6, 0.28)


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
    # living (UB-01)
    rug(col, (1.4, -10.8, Z()), 3.4, 2.4)
    sofa_straight(col, (1.4, -9.15, Z()), 0.0, 2.6)
    lounge_chair(col, (0.4, -12.2, Z()), math.pi + 0.3, ottoman=False)
    lounge_chair(col, (2.4, -12.2, Z()), math.pi - 0.3, ottoman=False)
    block_table(col, (1.4, -10.8, Z()))
    dining = Piece("FURN_dining_round")
    dining.cyl("walnut_millwork", (0, 0, 0.74), 0.6, 0.04, 40)
    dining.cyl("walnut_millwork", (0, 0, 0.36), 0.12, 0.72, 20)
    dining.build(col, (6.8, -11.0, Z()))
    for a in range(4):
        ang = a * math.pi / 2 + math.pi / 4
        chair(col, (6.8 + math.cos(ang) * 0.75, -11.0 + math.sin(ang) * 0.75, Z()), ang + math.pi / 2)
    pendant_drum(col, (6.8, -11.0, Z(ceil - 1.0)), 0.3)
    # kitchen (UB-02)
    kitchen_run(col, -4.2, 1.8, -6.36, z, ceil, facing=-1, fridge_left=False)
    island(col, (-1.2, -7.75, Z()), 0.0, 2.4, 0.9)
    for k in range(2):
        stool(col, (-1.7 + k * 1.0, -8.45, Z()), math.pi)
        pendant_globe(col, (-1.7 + k * 1.0, -7.75, Z(ceil - 0.85)))
    # study (UB-05)
    desk(col, (-3.3, -12.5, Z()), math.pi, 1.4)
    chair(col, (-3.3, -11.9, Z()), 0.0, "cognac_leather", "cognac_leather")
    bookshelf(col, (-4.54, -11.7, Z()), -math.pi / 2, 1.6, 2.2, 0.3)
    # bedroom (UB-03): headboard on the west (demising) wall
    rug(col, (-6.6, -11.1, Z()), 2.4, 2.0)
    bed(col, (-8.75, -11.1, Z()), -math.pi / 2, headboard_w=2.8)
    lounge_chair(col, (-5.2, -12.4, Z()), 2.4, ottoman=False)
    # bath (UB-04)
    wall_tile(col, -8.74, -9.14, -5.66, -6.36, z, 0.0, "limestone_porcelain", "SAN_floor_tile")
    vanity(col, (-7.6, -6.36, Z()), math.pi, 1.2, double=False)
    shower(col, -6.6, -9.14, -5.66, -7.9, z, ceil, glass_side="y1")
    toilet(col, (-8.74, -8.4, Z()), -math.pi / 2)
    washer_dryer(col, (6.0, -6.36, Z()), math.pi)
    curtains(col, -8.7, -12.8, 8.7, -12.8, z, ceil - 0.05)
    area_light(lights, "L_B_living", (2.4, -10.6, Z(ceil - 0.02)), (6.0, 3.6), 380)
    area_light(lights, "L_B_bed", (-6.6, -11.1, Z(ceil - 0.02)), (2.4, 2.4), 110)
    area_light(lights, "L_B_bath", (-7.2, -7.7, Z(ceil - 0.02)), (1.4, 1.4), 45)


# ----------------------------------------------------------------------------- LOBBY (AMN-01)
def build_lobby(col, lights):
    z = 0.15
    h = 5.7
    wall(col, -24, -2, 2, -2, z, h, mat="travertine_podium", name="WALL_lobby_north")
    wall(col, 2, -16, 2, -2, z, h, doors=[(-6.0, -4.0)], mat="walnut_millwork", name="WALL_lobby_east")
    p = Piece("DECOR_lobby_travertine_wall")
    p.bb("travertine_podium", -9.5, -2.4, z, -2.5, -2.06, z + h)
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
    olive_tree(col, (-1.2, -5.6, z), 3.6, 0.7)
    olive_tree(col, (-19.5, -5.0, z), 3.2, 0.6)
    area_light(lights, "L_lobby", (-11, -9, z + h - 0.5), (18, 9), 1400)
    point_light(lights, "L_lobby_chandelier", (-6, -7.2, z + 3.6), 250, 1.0)


# ----------------------------------------------------------------------------- FITNESS (AMN-03)
def build_fitness(col, lights):
    z = level_z("L2") + 0.15
    h = 4.0
    p = Piece("FLOOR_fitness_rubber")
    p.bb("rubber_floor", 24.5, -15.5, z, 39.5, 7.5, z + 0.02)
    p.build(col)
    p = Piece("DECOR_fitness_slat_ceiling")
    for k in range(int(15 / 0.15)):
        x = 24.5 + k * 0.15
        p.bb("walnut_millwork", x, -15.5, z + h - 0.05, x + 0.07, 7.5, z + h)
    p.build(col)
    p = Piece("DECOR_mirror_wall")
    p.bb("mirror", 24.4, -14, z, 24.46, 6, z + 2.6)
    p.build(col)
    for k in range(5):
        t = Piece("FURN_treadmill")
        t.bb("rubber_floor", -0.4, -1.0, 0, 0.4, 1.0, 0.25)
        t.bb("appliance_steel", -0.42, 0.9, 0, -0.36, 1.0, 1.3)
        t.bb("appliance_steel", 0.36, 0.9, 0, 0.42, 1.0, 1.3)
        t.bb("black_glass", -0.4, 0.95, 1.2, 0.4, 1.05, 1.5)
        t.build(col, (27 + k * 2.2, -12.0, z), math.pi)
    for k in range(4):
        b = Piece("FURN_bike")
        b.bb("black_glass", -0.06, -0.6, 0, 0.06, 0.6, 0.1)
        b.bb("appliance_steel", -0.04, -0.1, 0, 0.04, 0.0, 0.85)
        b.bb("rubber_floor", -0.12, -0.2, 0.85, 0.12, 0.08, 0.92)
        b.bb("appliance_steel", -0.25, 0.45, 1.0, 0.25, 0.5, 1.05)
        b.build(col, (28 + k * 2.4, -8.5, z), math.pi)
    area_light(lights, "L_fitness", (32, -4, z + h - 0.1), (14, 20), 900)


# ----------------------------------------------------------------------------- SKY LOUNGE (AMN-08/09)
def build_sky_lounge(col, lights):
    z = level_z("L20") + 0.17
    h = 4.0
    oy = 3.0
    p = Piece("FURN_sky_bar")
    p.bb("dark_bronze_metal", -6, 7.8 + oy - 3, z, 6, 8.6 + oy - 3, z + 1.08)
    p.bb("calacatta_marble", -6.1, 7.7 + oy - 3, z + 1.08, 6.1, 8.7 + oy - 3, z + 1.14)
    p.bb("walnut_millwork", -6, 10.2 + oy - 3, z, 6, 10.8 + oy - 3, z + 0.95)
    p.build(col, bevel=0.01)
    p = Piece("DECOR_onyx_shelving")
    p.bb("onyx_backlit", -5, 11.6 + oy - 3, z + 1.0, 5, 11.7 + oy - 3, z + 3.4)
    for k in range(4):
        p.bb("dark_bronze_metal", -5, 11.3 + oy - 3, z + 1.3 + k * 0.6, 5, 11.6 + oy - 3, z + 1.33 + k * 0.6)
    p.build(col)
    for k in range(9):
        stool(col, (-5 + k * 1.25, 7.2 + oy - 3, z), math.pi, 0.76)
    for gi, (gx, gy) in enumerate(((-10, -2), (-3, -3), (4, -3), (10.5, -2), (-10, 4.5), (10.5, 4.5))):
        rug(col, (gx, gy, z), 3.2, 2.6, mat="oatmeal_linen")
        coffee_table_round(col, (gx, gy, z), 0.45, 0.42)
        for a in range(3):
            ang = a * 2 * math.pi / 3 + gi
            lounge_chair(col, (gx + math.cos(ang) * 1.1, gy + math.sin(ang) * 1.1, z), ang + math.pi / 2, ottoman=False,
                         leather="olive_velvet" if (a + gi) % 2 else "cognac_leather")
    area_light(lights, "L_sky_lounge", (0, 3, z + h - 0.1), (26, 14), 1500)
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
    z = level_z(level) + 0.17
    ceil = 3.2
    p = Piece("DECOR_PH_fireplace_wall")
    p.bb("calacatta_marble", -2.4, -8.6, z, -2.1, -2.2, z + ceil)
    p.bb("fire", -2.42, -6.9, z + 0.45, -2.39, -3.9, z + 0.75)
    p.build(col)
    rug(col, (-8.5, -5.4, z), 5.0, 4.0, mat="oatmeal_linen")
    sofa_curved(col, (-9.2, -3.4, z), 0.0, R=2.0, name="FURN_PH_sofa")
    lounge_chair(col, (-6.0, -6.6, z), 2.2, ottoman=False)
    lounge_chair(col, (-7.4, -7.5, z), 2.7, ottoman=False)
    block_table(col, (-8.8, -5.6, z), 0.0, 1.6, 0.9)
    dining_set(col, (-11.5, 5.0, z), 0.0, 3.2, 1.1, seats=10)
    pendant_linear(col, (-11.5, 5.0, z + ceil - 1.0), 0.0, 2.2)
    island(col, (-6.0, 8.5, z), 0.0, 4.0, 1.2)
    for k in range(6):
        stool(col, (-7.7 + k * 0.68, 7.65, z), math.pi)
    olive_tree(col, (-17.0, -8.0, z), 2.4)
    curtains(col, -17.8, -8.8, -2.6, -8.8, z, ceil - 0.05)
    area_light(lights, "L_PH_great_room", (-9, -2, z + ceil - 0.02), (12, 12), 1300)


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
    "UA-01": ((-13.6, -5.6, "L10", 1.55), (-19.5, -11.5, "L10", 1.0), 18),
    "UA-02": ((-15.0, -10.2, "L10", 1.55), (-18.0, -5.0, "L10", 1.2), 22),
    "UA-03": ((-9.4, -12.4, "L10", 1.5), (-11.2, -8.8, "L10", 0.9), 20),
    "UA-04": ((-9.3, -8.3, "L10", 1.55), (-12.4, -6.2, "L10", 1.1), 16),
    "UA-05": ((-17.2, -3.9, "L10", 1.5), (-20.0, -1.0, "L10", 1.0), 18),
    "UA-07": ((-11.6, -3.9, "L10", 1.5), (-13.5, -0.5, "L10", 1.1), 18),
    "UA-08": ((-17.5, -11.0, "L10", 1.55), (-21.5, -14.5, "L10", 1.3), 18),
    "UB-01": ((7.6, -7.0, "L10", 1.55), (-2.0, -12.0, "L10", 1.1), 14),
    "UB-02": ((2.8, -11.8, "L10", 1.55), (-2.0, -6.6, "L10", 1.2), 20),
    "AMN-01": ((-8.5, -15.4, "L1", 1.6), (-6.0, -2.2, "L1", 2.2), 16),
    "AMN-03": ((38.5, -14.5, "L2", 1.6), (28.0, -4.0, "L2", 1.2), 16),
    "AMN-08": ((10.5, -4.5, "L20", 1.6), (-2.0, 8.0, "L20", 1.6), 16),
    "PH-01": ((-3.4, 7.0, "L18", 1.6), (-10.5, -6.0, "L18", 1.1), 16),
}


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
        ob["exposure"] = 1.3              # interiors need ~1.3 EV more than the exteriors (render_views.py)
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
    nobj = sum(len(c.all_objects) for c in [icol])
    print(f"[interiors] {nobj} interior objects")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build(instance="--no-instances" not in argv)
    if "--out" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(argv[argv.index("--out") + 1]))
