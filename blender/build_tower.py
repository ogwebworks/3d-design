"""
build_tower.py - procedural shell of "The Meridian Wilshire", fitted to the 71 reference images.

Reads ../spec/building_spec.json (single source of truth) and builds:
  * site: parcel, Wilshire Blvd (6 lanes + median), sidewalks, driveway, forecourt planters, procedural palms/olives (veg_lib.py)
  * L-shaped travertine podium (tower base + south-east pool wing + east wing), L1 bronze storefront between
    travertine piers, L2 vertical slot windows, porte-cochere with lit slat soffit (EXT-01/04/07)
  * podium-roof L3 deck: 25 m lap pool, round spa, cabanas, olive planters, glass rail (EXT-12, AMN-07)
  * tower L3-L20: slabs, bronze curtain wall, mullions, MAJOR (3 m) + MINOR (1.5 m) champagne fins,
    PLAN-01 corner balcony "ears" + 14 m centre balconies, L17 south setback terrace with pergola and plunge
    pools, L18/L19 end balconies, L20 sky lounge with terrace, open fin-pergola crown (EXT-10)
  * core + demising walls on typical floors (PLAN-01)
  * neighbour massing along the Wilshire corridor (sight-lines kept clear)
  * golden-hour sun (real LA solar position) + physical sky, cameras from the spec, orbit + walk-in paths
  * Cycles + AgX render settings

Objects are named "<LEVEL>__<part>" and carry a "level" custom property (used by the web viewer).

Run alone:   blender -b -P blender/build_tower.py -- --out blender/out/meridian_massing.blend
Or (recommended) everything at once:  blender -b -P blender/build_all.py
Options: --spec PATH  --out PATH  --no-interiors  --no-context  --no-proxies  --dusk
"""
import bpy
import bmesh
import json
import math
import os
import random
import sys
from datetime import datetime, timezone
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import materials_lib  # noqa: E402
import veg_lib  # noqa: E402


def parse_args(argv=None):
    argv = argv if argv is not None else (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    a = {"spec": os.path.join(ROOT, "spec", "building_spec.json"),
         "out": os.path.join(HERE, "out", "meridian_massing.blend"),
         "interiors": True, "context": True, "proxies": True, "dusk": False}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k in ("--spec", "--out"):
            a[k[2:]] = argv[i + 1]; i += 1
        elif k == "--no-interiors": a["interiors"] = False
        elif k == "--no-context": a["context"] = False
        elif k == "--no-proxies": a["proxies"] = False
        elif k == "--dusk": a["dusk"] = True
        i += 1
    return a


ARGS = parse_args()
SPEC = json.load(open(ARGS["spec"], encoding="utf-8"))
MATS = {}
VEG_POINTS = []        # (kind, level, x, y, z, height): lets asset_swap.py put real plant models in their place


# ----------------------------------------------------------------------------- builder
def get_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


class Builder:
    """Accumulates boxes/cylinders into one bmesh per (level, part, material) -> one object each."""

    def __init__(self):
        self.parts = {}
        self.offset = (0.0, 0.0)

    def _bm(self, level, part, mat):
        key = (level, part, mat)
        if key not in self.parts:
            self.parts[key] = bmesh.new()
        return self.parts[key]

    def box(self, level, part, mat, center, size):
        sx, sy, sz = (max(abs(v), 1e-4) for v in size)
        c = (center[0] + self.offset[0], center[1] + self.offset[1], center[2])
        mtx = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.create_cube(self._bm(level, part, mat), size=1.0, matrix=mtx)

    def bb(self, level, part, mat, x0, y0, z0, x1, y1, z1):
        self.box(level, part, mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                 (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))

    def cyl(self, level, part, mat, center, radius, depth, segs=24):
        c = (center[0] + self.offset[0], center[1] + self.offset[1], center[2])
        bmesh.ops.create_cone(self._bm(level, part, mat), cap_ends=True, segments=segs, radius1=radius,
                              radius2=radius, depth=depth, matrix=Matrix.Translation(Vector(c)))

    def olive(self, level, x, y, z, height, seed, spread=1.0):
        rnd = random.Random(seed)
        VEG_POINTS.append(("olive", level, x + self.offset[0], y + self.offset[1], z, height))
        veg_lib.olive(self._bm(level, "olive_trunks", "palm_trunk"), self._bm(level, "olive_crowns", "olive_crown"),
                      x + self.offset[0], y + self.offset[1], z, height, rnd, spread)

    def palm(self, level, x, y, z, height, seed):
        rnd = random.Random(seed)
        VEG_POINTS.append(("palm", level, x + self.offset[0], y + self.offset[1], z, height))
        veg_lib.palm(self._bm(level, "palm_trunks", "palm_trunk"), self._bm(level, "palm_fronds", "palm_crown"),
                     x + self.offset[0], y + self.offset[1], z, height, rnd,
                     bm_skirt=self._bm(level, "palm_skirts", "palm_skirt"))

    def finalize(self, collection_for_level):
        objs = []
        for (level, part, mat_key), bm in self.parts.items():
            me = bpy.data.meshes.new(f"{level}__{part}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(MATS[mat_key])
            ob = bpy.data.objects.new(f"{level}__{part}", me)
            ob["level"], ob["part"] = level, part
            collection_for_level(level).objects.link(ob)
            objs.append(ob)
        self.parts.clear()
        return objs


# ----------------------------------------------------------------------------- helpers
def floor_table():
    rows, z = [], 0.0
    for f in SPEC["floors"]:
        rows.append(dict(f, z=z, offset=f.get("offset", [0, 0])))
        z += f["height"]
    return rows, z


def row(rows, level):
    return next(r for r in rows if r["level"] == level)


def rail_run(B, lvl, z, x0, y0, x1, y1, part="rail"):
    h = SPEC["tower"]["railing_height"]
    if abs(x1 - x0) >= abs(y1 - y0):
        B.bb(lvl, part + "_glass", "clear_rail_glass", min(x0, x1), y0 - 0.01, z, max(x0, x1), y0 + 0.01, z + h)
        B.bb(lvl, part + "_cap", "dark_bronze_metal", min(x0, x1), y0 - 0.025, z + h, max(x0, x1), y0 + 0.025, z + h + 0.04)
    else:
        B.bb(lvl, part + "_glass", "clear_rail_glass", x0 - 0.01, min(y0, y1), z, x0 + 0.01, max(y0, y1), z + h)
        B.bb(lvl, part + "_cap", "dark_bronze_metal", x0 - 0.025, min(y0, y1), z + h, x0 + 0.025, max(y0, y1), z + h + 0.04)


def rails_rect(B, lvl, z, x0, y0, x1, y1, sides="SNEW"):
    if "S" in sides: rail_run(B, lvl, z, x0, y0, x1, y0)
    if "N" in sides: rail_run(B, lvl, z, x0, y1, x1, y1)
    if "W" in sides: rail_run(B, lvl, z, x0, y0, x0, y1)
    if "E" in sides: rail_run(B, lvl, z, x1, y0, x1, y1)


def balcony(B, lvl, z, x0, y0, x1, y1, sides):
    B.bb(lvl, "balconies", "warm_white_slab", x0, y0, z - 0.25, x1, y1, z + 0.05)
    # travertine pavers on top (UA-08 Gemini image): a plain white deck made the balcony unreadable from inside
    B.bb(lvl, "balcony_deck", "travertine_podium", x0 + 0.03, y0 + 0.03, z + 0.05, x1 - 0.03, y1 - 0.03, z + 0.058)
    rails_rect(B, lvl, z + 0.05, x0, y0, x1, y1, sides)


def slab(B, lvl, z, w, d, t=None, part="slab", mat="warm_white_slab"):
    t = t or SPEC["tower"]["slab_edge_band"]
    B.box(lvl, part, mat, (0, 0, z - t / 2 + 0.15), (w + 0.1, d + 0.1, t))


def facade(B, lvl, z0, h, w, d, inset=0.15, fins=True, minor=True, sides="SNEW"):
    """Curtain wall glass + mullions + major/minor vertical fins (EXT-01/06 'pinstripe' look)."""
    T = SPEC["tower"]
    mod = T["curtain_wall_module"]
    zg0, zg1 = z0 + 0.15, z0 + h - 0.30
    hx, hy = w / 2, d / 2
    gx, gy = hx - inset, hy - inset
    for s in sides:
        horiz = s in "SN"
        length = w if horiz else d
        n = max(1, int(round(length / mod)))
        out = -1 if s in "SW" else 1
        if horiz:
            y = out * gy
            B.bb(lvl, "glass", "glass_bronze_lowe", -gx, y - 0.012, zg0, gx, y + 0.012, zg1)
        else:
            x = out * gx
            B.bb(lvl, "glass", "glass_bronze_lowe", x - 0.012, -gy, zg0, x + 0.012, gy, zg1)
        B.bb(lvl, "transom", "champagne_aluminium", *((-gx, out * gy - 0.05, zg0 + 1.1, gx, out * gy + 0.05, zg0 + 1.16)
                                                       if horiz else (out * gx - 0.05, -gy, zg0 + 1.1, out * gx + 0.05, gy, zg0 + 1.16)))
        for i in range(n + 1):
            t = -length / 2 + i * (length / n)
            t = max(-(length / 2 - inset), min(length / 2 - inset, t))
            if horiz:
                B.box(lvl, "mullions", "champagne_aluminium", (t, out * gy, (zg0 + zg1) / 2), (0.06, 0.14, zg1 - zg0))
            else:
                B.box(lvl, "mullions", "champagne_aluminium", (out * gx, t, (zg0 + zg1) / 2), (0.14, 0.06, zg1 - zg0))
            if not fins:
                continue
            major = (i % max(1, int(round(T["fin_spacing"] / mod)))) == 0
            if not major and not minor:
                continue
            depth = T["fin_depth"] if major else T["minor_fin_depth"]
            if horiz:
                B.box(lvl, "fins", "champagne_aluminium", (t, out * (hy + depth / 2 - 0.05), z0 + h / 2), (T["fin_width"], depth, h))
            else:
                B.box(lvl, "fins", "champagne_aluminium", (out * (hx + depth / 2 - 0.05), t, z0 + h / 2), (depth, T["fin_width"], h))


def walls_rect(B, lvl, z0, h, x0, y0, x1, y1, plate, t=0.2, segs=None):
    """Walls around one unit rectangle (skipping edges on the glass line). With `segs` (a dict), the edges are only
    collected, and emit_walls() later merges the ones shared by neighbouring units: two coincident wall boxes give
    coplanar faces, which Cycles renders as black patches."""
    hz = h - 0.3
    hx, hy = plate
    on = lambda v, lim: abs(abs(v) - lim) < 0.05
    edges = []
    if not on(y0, hy): edges.append(("y", y0, x0, x1))
    if not on(y1, hy): edges.append(("y", y1, x0, x1))
    if not on(x0, hx): edges.append(("x", x0, y0, y1))
    if not on(x1, hx): edges.append(("x", x1, y0, y1))
    for e in edges:
        if segs is not None:
            segs.setdefault((e[0], round(e[1], 3)), []).append((e[2], e[3]))
        else:
            _wall_seg(B, lvl, z0, hz, t, *e)


def _wall_seg(B, lvl, z0, hz, t, axis, c, a, b):
    if axis == "y":
        B.bb(lvl, "walls", "warm_plaster_walls", a, c - t / 2, z0, b, c + t / 2, z0 + hz)
    else:
        B.bb(lvl, "walls", "warm_plaster_walls", c - t / 2, a, z0, c + t / 2, b, z0 + hz)


def emit_walls(B, lvl, z0, h, segs, t=0.2):
    """Emit the collected wall edges with overlapping intervals on the same line merged into one box."""
    for (axis, c), iv in segs.items():
        iv.sort()
        cur = list(iv[0])
        for a, b in iv[1:]:
            if a <= cur[1] + 1e-3:
                cur[1] = max(cur[1], b)
            else:
                _wall_seg(B, lvl, z0, h - 0.3, t, axis, c, *cur)
                cur = [a, b]
        _wall_seg(B, lvl, z0, h - 0.3, t, axis, c, *cur)


def exposed_segments(blocks, bi, side):
    """Parts of one podium block edge not shared with another block. Returns [(a, b)] along the edge."""
    b = blocks[bi]
    (x0, x1), (y0, y1) = b["x"], b["y"]
    if side in "SN":
        line, a, c = (y0 if side == "S" else y1), x0, x1
    else:
        line, a, c = (x0 if side == "W" else x1), y0, y1
    segs = [(a, c)]
    for j, o in enumerate(blocks):
        if j == bi:
            continue
        (ox0, ox1), (oy0, oy1) = o["x"], o["y"]
        if side in "SN":
            touches = oy0 - 1e-6 <= line <= oy1 + 1e-6 and not (side == "S" and abs(oy0 - line) < 1e-6) \
                and not (side == "N" and abs(oy1 - line) < 1e-6)
            lo, hi = ox0, ox1
        else:
            touches = ox0 - 1e-6 <= line <= ox1 + 1e-6 and not (side == "W" and abs(ox0 - line) < 1e-6) \
                and not (side == "E" and abs(ox1 - line) < 1e-6)
            lo, hi = oy0, oy1
        if not touches:
            continue
        new = []
        for s0, s1 in segs:
            if hi <= s0 or lo >= s1:
                new.append((s0, s1)); continue
            if lo > s0: new.append((s0, lo))
            if hi < s1: new.append((hi, s1))
        segs = new
    return [s for s in segs if s[1] - s[0] > 0.5]


# ----------------------------------------------------------------------------- site
def build_site(B, proxies):
    S = SPEC["site"]
    yc, rw, sw = S["road_centerline_y"], S["wilshire_road_width"], S["sidewalk_width"]
    # urban ground pad around the parcel; beyond it build_background.py lays the street grid + city carpet
    pbg = S["parcel_bounds"]
    B.bb("SITE", "ground", "concrete_sidewalk", pbg["x"][0] - 12, yc - rw / 2 - sw - 2, -0.2, pbg["x"][1] + 12,
         pbg["y"][1] + 12, -0.03)
    pb0 = S["parcel_bounds"]
    B.bb("SITE", "parcel_planting", "lawn_planting", pb0["x"][0], pb0["y"][0], -0.2, pb0["x"][1], pb0["y"][1], -0.01)
    B.bb("SITE", "road", "asphalt", -600, yc - rw / 2, -0.05, 600, yc + rw / 2, 0.0)
    for k in range(-20, 21):
        for lane in (-10, -5, 5, 10):
            B.bb("SITE", "lane_paint", "lane_paint", k * 30 - 1.5, yc + lane - 0.07, 0.0, k * 30 + 1.5, yc + lane + 0.07, 0.006)
    B.bb("SITE", "median", "lawn_planting", -600, yc - 1.2, 0.0, 600, yc + 1.2, 0.18)
    y_n = yc + rw / 2
    B.bb("SITE", "sidewalk", "concrete_sidewalk", -600, y_n, -0.05, 600, y_n + sw, 0.15)
    B.bb("SITE", "sidewalk", "concrete_sidewalk", -600, yc - rw / 2 - sw, -0.05, 600, yc - rw / 2, 0.15)
    pb = S["parcel_bounds"]
    B.bb("SITE", "forecourt", "deck_pavers", pb["x"][0], y_n + sw, -0.04, pb["x"][1], -16, 0.02)
    pc = SPEC["podium"]["porte_cochere"]
    cx = pc["position"][0]
    B.bb("SITE", "driveway", "asphalt", cx - 8, y_n + sw, -0.03, cx + 8, -16, 0.03)
    # forecourt travertine planters along the frontage (EXT-01, EXT-07)
    for x in list(range(int(pb["x"][0]) + 4, int(cx - 10), 7)) + list(range(int(cx + 12), int(pb["x"][1]) - 2, 7)):
        B.bb("SITE", "planters", "travertine_podium", x - 2.6, y_n + sw + 0.6, 0.0, x + 2.6, y_n + sw + 2.4, 0.6)
        if proxies:
            B.olive("SITE", x, y_n + sw + 1.5, 0.6, 4.2, x * 7 + 1, 1.3)
    if not proxies:
        return
    for i in range(-24, 25):                                   # Washingtonia robusta along Wilshire
        x = i * 12.0 + 3
        for y in (y_n + 1.0, yc - rw / 2 - 1.0):
            hgt = 17 + (i * 7 % 6)
            B.palm("SITE", x, y, 0.15, hgt, i * 31 + int(y))


# ----------------------------------------------------------------------------- podium
def build_podium(B, rows):
    P = SPEC["podium"]
    blocks = P["blocks"]
    L1, L2, L3 = rows[0], rows[1], rows[2]
    h1, h2, zr = L1["height"], L2["height"], L3["z"]
    tw, td = SPEC["tower"]["typical_plate"]
    for bi, b in enumerate(blocks):
        (x0, x1), (y0, y1) = b["x"], b["y"]
        B.bb("L1", "slab", "terrazzo_cream", x0, y0, -0.02, x1, y1, 0.15)
        B.bb("L2", "slab", "travertine_podium", x0, y0, h1 - 0.3, x1, y1, h1 + 0.15)
        B.bb("L3", "deck", "deck_pavers", x0, y0, zr - 0.45, x1, y1, zr + 0.05)
        for side in "SNEW":
            for (a, c) in exposed_segments(blocks, bi, side):
                horiz = side in "SN"
                out = -1 if side in "SW" else 1
                line = (y0 if side == "S" else y1) if horiz else (x0 if side == "W" else x1)
                L = c - a

                def put(level, part, mat, s0, s1, depth0, depth1, z0, z1):
                    # depth measured inward from the facade line
                    if horiz:
                        yy0, yy1 = sorted((line - out * depth0, line - out * depth1))
                        B.bb(level, part, mat, s0, yy0, z0, s1, yy1, z1)
                    else:
                        xx0, xx1 = sorted((line - out * depth0, line - out * depth1))
                        B.bb(level, part, mat, xx0, s0, z0, xx1, s1, z1)
                # L1: travertine piers every 6 m, bronze-framed storefront glass between, head band
                n = max(1, int(round(L / 6.0)))
                step = L / n
                for k in range(n + 1):
                    s = a + k * step
                    put("L1", "travertine", "travertine_podium", max(a, s - 0.6), min(c, s + 0.6), 0.0, 0.6, 0.0, h1)
                put("L1", "storefront_glass", "glass_bronze_lowe", a, c, 0.38, 0.42, 0.15, h1 - 0.7)
                m = max(1, int(round(L / 1.5)))
                for k in range(m + 1):
                    s = a + k * (L / m)
                    put("L1", "storefront_frames", "dark_bronze_metal", s - 0.04, s + 0.04, 0.33, 0.45, 0.15, h1 - 0.7)
                put("L1", "storefront_frames", "dark_bronze_metal", a, c, 0.33, 0.45, 2.9, 2.98)
                put("L1", "travertine", "travertine_podium", a, c, 0.0, 0.6, h1 - 0.7, h1)
                # L2: travertine with 1.4 m vertical slot windows every 3 m
                n2 = max(1, int(round(L / 3.0)))
                st = L / n2
                for k in range(n2):
                    s = a + k * st
                    put("L2", "travertine", "travertine_podium", s, s + st - 1.4, 0.0, 0.5, h1, h1 + h2)
                    put("L2", "glass", "glass_bronze_lowe", s + st - 1.4, s + st, 0.25, 0.29, h1, h1 + h2)
                    put("L2", "window_frames", "dark_bronze_metal", s + st - 1.42, s + st - 1.36, 0.2, 0.32, h1, h1 + h2)
                put("L2", "travertine", "travertine_podium", a, c, -0.05, 0.5, h1 + h2 - 0.25, h1 + h2 + 0.6)  # parapet
                # podium-roof rail just inside the parapet
                if horiz:
                    rail_run(B, "L3", zr + 0.05, a, line - out * 0.4, c, line - out * 0.4, "deck_rail")
                else:
                    rail_run(B, "L3", zr + 0.05, line - out * 0.4, a, line - out * 0.4, c, "deck_rail")
    # porte-cochere (EXT-04): champagne fascia, slat soffit with linear LEDs, bronze columns
    pc = P["porte_cochere"]
    cx, cy = pc["position"]
    cw, cd = pc["size"]
    hz = pc["height"]
    B.bb("L1", "canopy", "champagne_aluminium", cx - cw / 2, cy - cd / 2, hz - 0.2, cx + cw / 2, cy + cd / 2, hz + 0.45)
    for k in range(int(cw / 0.15)):
        x = cx - cw / 2 + 0.3 + k * 0.15
        if x > cx + cw / 2 - 0.3:
            break
        B.bb("L1", "canopy_soffit", "canopy_soffit_wood", x, cy - cd / 2 + 0.3, hz - 0.3, x + 0.09, cy + cd / 2 - 0.3, hz - 0.2)
    for j in range(4):
        y = cy - cd / 2 + 1.2 + j * (cd - 2.4) / 3
        B.bb("L1", "canopy_leds", "led_warm", cx - cw / 2 + 0.6, y - 0.03, hz - 0.33, cx + cw / 2 - 0.6, y + 0.03, hz - 0.31)
    for sx in (-1, 1):
        B.bb("L1", "canopy_columns", "dark_bronze_metal", cx + sx * (cw / 2 - 1.2) - 0.18, cy - cd / 2 + 0.6, 0,
             cx + sx * (cw / 2 - 1.2) + 0.18, cy - cd / 2 + 0.96, hz - 0.2)
    # L3 podium roof: lap pool, spa, cabanas, loungers, olive planters (EXT-12, AMN-07)
    pool = P["pool"]
    (px0, px1), (py0, py1) = pool["x"], pool["y"]
    B.bb("L3", "pool_tile", "pool_tile", px0 - 0.3, py0 - 0.3, zr - 0.06, px1 + 0.3, py1 + 0.3, zr + 0.07)
    B.bb("L3", "pool_coping", "travertine_podium", px0 - 0.6, py0 - 0.6, zr + 0.0, px1 + 0.6, py0 - 0.3, zr + 0.09)
    B.bb("L3", "pool_coping", "travertine_podium", px0 - 0.6, py1 + 0.3, zr + 0.0, px1 + 0.6, py1 + 0.6, zr + 0.09)
    B.bb("L3", "pool_water", "pool_water", px0, py0, zr - 0.05, px1, py1, zr + 0.06)
    sx_, sy_ = pool["spa_center"]
    B.cyl("L3", "pool_tile", "pool_tile", (sx_, sy_, zr + 0.2), pool["spa_radius"] + 0.3, 0.5, 32)
    B.cyl("L3", "pool_water", "pool_water", (sx_, sy_, zr + 0.25), pool["spa_radius"], 0.5, 32)
    for i in range(5):                                          # cabanas: white frames + linen roof
        x = px0 + 2 + i * 4.6
        y = pool["cabanas_y"]
        for dx in (-1.4, 1.4):
            for dy in (-1.2, 1.2):
                B.bb("L3", "cabana_frames", "matte_white_lacquer", x + dx - 0.05, y + dy - 0.05, zr, x + dx + 0.05, y + dy + 0.05, zr + 2.5)
        B.bb("L3", "cabana_roof", "sheer_linen", x - 1.5, y - 1.3, zr + 2.5, x + 1.5, y + 1.3, zr + 2.56)
        B.bb("L3", "cabana_bed", "oatmeal_linen", x - 1.0, y - 0.9, zr + 0.05, x + 1.0, y + 0.9, zr + 0.45)
    for i in range(9):                                          # teak loungers along the pool's south edge
        x = px0 + 1.2 + i * 2.7
        B.bb("L3", "loungers", "teak", x - 0.35, py0 - 2.6, zr + 0.05, x + 0.35, py0 - 0.8, zr + 0.35)
        B.bb("L3", "lounger_cushions", "oatmeal_linen", x - 0.33, py0 - 2.2, zr + 0.35, x + 0.33, py0 - 0.8, zr + 0.42)
    # olive grid on the deck in front of the tower + perimeter planters
    deck_trees = [(-20 + i * 6, -14.8) for i in range(4)] + [(26, -10 + j * 6) for j in range(3)] + [(36, 4), (30, 4)]
    for (x, y) in deck_trees:
        B.bb("L3", "planters", "travertine_podium", x - 1.1, y - 1.1, zr, x + 1.1, y + 1.1, zr + 0.75)
        B.olive("L3", x, y, zr + 0.75, 3.6, int(x * 13 + y), 1.1)
    for k in range(3):                                          # fire pits
        B.cyl("L3", "fire_pits", "travertine_podium", (6 + k * 6, -18.2, zr + 0.25), 0.6, 0.45, 20)
        B.cyl("L3", "fire", "fire", (6 + k * 6, -18.2, zr + 0.5), 0.35, 0.06, 16)


# ----------------------------------------------------------------------------- tower
def unit_layout_typical():
    w, d = SPEC["tower"]["typical_plate"]
    cw, cd = SPEC["tower"]["core"]["size"]
    c = SPEC["tower"]["corridor_width"]
    hx, hy, ix, iy = w / 2, d / 2, cw / 2 + c, cd / 2 + c
    return {"A_SW": (-hx, -hy, -ix, 0), "A_NW": (-hx, 0, -ix, hy), "A_SE": (ix, -hy, hx, 0), "A_NE": (ix, 0, hx, hy),
            "B_S": (-ix, -hy, ix, -iy), "B_N": (-ix, iy, ix, hy), "CORE": (-cw / 2, -cd / 2, cw / 2, cd / 2)}


def build_tower(B, rows, interiors, dusk):
    T = SPEC["tower"]
    cb, ctr = T["corner_balcony"], T["center_balcony"]
    rnd = random.Random(7)
    for r in rows[2:]:
        lvl, z0, h = r["level"], r["z"], r["height"]
        w, d = r["plate"]
        ox, oy = r["offset"]
        hx, hy = w / 2, d / 2
        typ = r["type"]
        B.offset = (ox, oy)
        slab(B, lvl, z0, w, d)
        if typ == "amenity_pool_deck":
            facade(B, lvl, z0, h, w, d, fins=True, minor=False, inset=0.5)
            B.bb(lvl, "floor", "white_oak_floor", -hx + 0.5, -hy + 0.5, z0 + 0.15, hx - 0.5, hy - 0.5, z0 + 0.17)
        elif typ == "typical":
            facade(B, lvl, z0, h, w, d)
            dd, Lf, Sf = cb["depth"], cb["long_face"], cb["short_face"]
            for sx in (-1, 1):
                for sy in (-1, 1):
                    ns, ew = ("S" if sy < 0 else "N"), ("W" if sx < 0 else "E")
                    xa, xb = sorted((sx * (hx + dd), sx * (hx + dd - Lf)))
                    ya, yb = sorted((sy * hy, sy * (hy + dd)))
                    balcony(B, lvl, z0, xa, ya, xb, yb, ns + ew + ("E" if sx < 0 else "W"))
                    xa, xb = sorted((sx * hx, sx * (hx + dd)))
                    ya, yb = sorted((sy * hy, sy * (hy - Sf)))
                    balcony(B, lvl, z0, xa, ya, xb, yb, ew + ("N" if sy < 0 else "S"))
            for sy in (-1, 1):
                ya, yb = sorted((sy * hy, sy * (hy + ctr["depth"])))
                balcony(B, lvl, z0, -ctr["length"] / 2, ya, ctr["length"] / 2, yb, ("S" if sy < 0 else "N") + "WE")
            if interiors:
                segs = {}
                for k, rect in unit_layout_typical().items():
                    if k == "CORE":
                        B.bb(lvl, "core", "core_concrete", rect[0], rect[1], z0 + 0.15, rect[2], rect[3], z0 + h - 0.15)
                    else:
                        walls_rect(B, lvl, z0 + 0.15, h, *rect, plate=(hx, hy), segs=segs)
                emit_walls(B, lvl, z0 + 0.15, h, segs)
                B.bb(lvl, "floor", "white_oak_floor", -hx + 0.2, -hy + 0.2, z0 + 0.15, hx - 0.2, hy - 0.2, z0 + 0.17)
                B.bb(lvl, "ceiling", "ceiling_white", -hx + 0.2, -hy + 0.2, z0 + h - 0.47, hx - 0.2, hy - 0.2, z0 + h - 0.45)
            if dusk:                                            # "lived-in" glow cards behind the glass
                for k, rect in unit_layout_typical().items():
                    if k != "CORE" and rnd.random() < 0.7:
                        x0, y0, x1, y1 = rect
                        B.bb(lvl, "window_life", "window_life", x0 + 0.6, y0 + 0.6, z0 + h - 0.5, x1 - 0.6, y1 - 0.6, z0 + h - 0.48)
        elif typ == "penthouse":
            facade(B, lvl, z0, h, w, d)
            if lvl == "L17":                                    # setback terraces on the L16 roof
                B.offset = (0, 0)
                tw, td = T["typical_plate"]
                B.bb(lvl, "terrace", "deck_pavers", -tw / 2, -td / 2, z0 - 0.1, tw / 2, td / 2, z0 + 0.06)
                rails_rect(B, lvl, z0 + 0.06, -tw / 2, -td / 2, tw / 2, td / 2)
                pg = SPEC["setback_terrace"]["pergola"]
                (gx0, gx1), (gy0, gy1) = pg["x"], pg["y"]
                for x in (gx0, gx1):
                    for y in (gy0, gy1):
                        B.bb(lvl, "pergola", "dark_bronze_metal", x - 0.08, y - 0.08, z0, x + 0.08, y + 0.08, z0 + 2.8)
                for k in range(int((gx1 - gx0) / 0.4) + 1):
                    x = gx0 + k * 0.4
                    B.bb(lvl, "pergola_slats", "teak", x - 0.03, gy0, z0 + 2.8, x + 0.03, gy1, z0 + 2.95)
                for sx in (-1, 1):                              # plunge pools on the E / W terraces
                    xa, xb = sorted((sx * 18.4, sx * 20.6))
                    B.bb(lvl, "pool_tile", "pool_tile", xa - 0.15, -8.15, z0 - 0.05, xb + 0.15, -0.85, z0 + 0.12)
                    B.bb(lvl, "pool_water", "pool_water", xa, -8.0, z0, xb, -1.0, z0 + 0.1)
                for x in (-16, -8, 0, 8, 16):                   # terrace planters with olives
                    B.bb(lvl, "planters", "travertine_podium", x - 0.8, -12.6, z0, x + 0.8, -11.4, z0 + 0.7)
                    B.olive(lvl, x, -12.0, z0 + 0.7, 2.4, x + 500, 0.7)
                B.offset = (ox, oy)
            else:                                               # end balconies (EXT-10)
                for sx in (-1, 1):
                    xa, xb = sorted((sx * hx, sx * (hx + 2.0)))
                    balcony(B, lvl, z0, xa, -7, xb, 7, ("W" if sx < 0 else "E") + "SN")
            if interiors:
                cw, cd = T["core"]["size"]
                B.bb(lvl, "core", "core_concrete", -cw / 2, -cd / 2 - oy, z0 + 0.15, cw / 2, cd / 2 - oy, z0 + h - 0.15)
                B.bb(lvl, "walls", "warm_plaster_walls", -0.1, -hy, z0 + 0.15, 0.1, -cd / 2 - oy, z0 + h - 0.3)
                B.bb(lvl, "walls", "warm_plaster_walls", -0.1, cd / 2 - oy, z0 + 0.15, 0.1, hy, z0 + h - 0.3)
                B.bb(lvl, "floor", "white_oak_floor", -hx + 0.2, -hy + 0.2, z0 + 0.15, hx - 0.2, hy - 0.2, z0 + 0.17)
                B.bb(lvl, "ceiling", "ceiling_white", -hx + 0.2, -hy + 0.2, z0 + h - 0.47, hx - 0.2, hy - 0.2, z0 + h - 0.45)
        elif typ == "sky_lounge":
            facade(B, lvl, z0, h, w, d, fins=True, minor=False, inset=0.3)
            p19 = row(rows, "L19")
            pw, pd = p19["plate"]
            B.offset = tuple(p19["offset"])
            B.bb(lvl, "terrace", "deck_pavers", -pw / 2, -pd / 2, z0 - 0.1, pw / 2, pd / 2, z0 + 0.06)
            rails_rect(B, lvl, z0 + 0.06, -pw / 2, -pd / 2, pw / 2, pd / 2)
            B.offset = (ox, oy)
            if interiors:
                B.bb(lvl, "floor", "walnut_millwork", -hx + 0.4, -hy + 0.4, z0 + 0.15, hx - 0.4, hy - 0.4, z0 + 0.17)
                B.bb(lvl, "ceiling", "walnut_millwork", -hx + 0.4, -hy + 0.4, z0 + h - 0.47, hx - 0.4, hy - 0.4, z0 + h - 0.45)
    # roof + open fin-pergola crown above L20 (EXT-10, EXT-01, EXT-08)
    top = rows[-1]
    zr = top["z"] + top["height"]
    w, d = top["plate"]
    B.offset = tuple(top["offset"])
    ch = SPEC["crown"]["height"]
    slab(B, "CROWN", zr, w, d, part="roof")
    B.bb("CROWN", "roof_deck", "deck_pavers", -w / 2 + 0.6, -d / 2 + 0.6, zr + 0.15, w / 2 - 0.6, d / 2 - 0.6, zr + 0.2)
    mod = T["curtain_wall_module"]
    for s in "SNEW":
        horiz = s in "SN"
        length = w if horiz else d
        n = int(round(length / mod))
        out = -1 if s in "SW" else 1
        for i in range(n + 1):
            t = -length / 2 + i * length / n
            if horiz:
                B.box("CROWN", "crown_fins", "champagne_aluminium", (t, out * (d / 2 + 0.2), zr + ch / 2), (0.1, 0.45, ch))
            else:
                B.box("CROWN", "crown_fins", "champagne_aluminium", (out * (w / 2 + 0.2), t, zr + ch / 2), (0.45, 0.1, ch))
    for (a, b2, c, e) in ((-w / 2, -d / 2, w / 2, -d / 2 + 0.45), (-w / 2, d / 2 - 0.45, w / 2, d / 2),
                          (-w / 2, -d / 2, -w / 2 + 0.45, d / 2), (w / 2 - 0.45, -d / 2, w / 2, d / 2)):
        B.bb("CROWN", "crown_beam", "champagne_aluminium", a - 0.2, b2 - 0.2, zr + ch - 0.35, c + 0.2, e + 0.2, zr + ch)
    rails_rect(B, "CROWN", zr + 0.2, -w / 2 + 0.7, -d / 2 + 0.7, w / 2 - 0.7, d / 2 - 0.7)
    for x in (-11, -4, 4, 11):
        B.bb("CROWN", "planters", "travertine_podium", x - 1, d / 2 - 2.2, zr + 0.2, x + 1, d / 2 - 1.2, zr + 0.8)
        B.olive("CROWN", x, d / 2 - 1.7, zr + 0.8, 2.2, x + 900, 0.6)
    B.offset = (0, 0)


# ----------------------------------------------------------------------------- context
def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def build_context(B):
    """Wilshire-corridor neighbours: mid/high-rise slabs near the boulevard, low-rise behind (EXT-01/02/03)."""
    rnd = random.Random(90024)
    yc = SPEC["site"]["road_centerline_y"]
    for i in range(110):
        x = rnd.uniform(-650, 650)
        y = yc + rnd.choice((-1, 1)) * rnd.uniform(28, 90) if rnd.random() < 0.6 else rnd.uniform(-650, 650)
        if math.hypot(x - 8, y + 5) < 95 or abs(y - yc) < 25:
            continue
        if any(seg_dist((x, y), c["location"][:2], c["look_at"][:2]) < 50 for c in SPEC["cameras"].values()):
            continue
        tower = abs(y - yc) < 95 and rnd.random() < 0.55
        h = rnd.uniform(30, 95) if tower else rnd.uniform(8, 22)
        sx, sy = (rnd.uniform(22, 38), rnd.uniform(16, 26)) if tower else (rnd.uniform(18, 45), rnd.uniform(14, 34))
        mat = rnd.choice(("context_clay", "context_clay", "context_glass")) if tower else "context_clay"
        B.box("CONTEXT", "massing", mat, (x, y, h / 2), (sx, sy, h))
        if tower:                                               # floor bands so towers read at a distance
            for k in range(int(h / 3.4)):
                B.box("CONTEXT", "bands", "context_roof", (x, y, k * 3.4 + 3.2), (sx + 0.1, sy + 0.1, 0.25))


# ----------------------------------------------------------------------------- sun + sky
def solar_position(lat, lon, when_utc):
    jd = (when_utc - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400.0 + 2451545.0
    n = jd - 2451545.0
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.0000004 * n)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * n) % 24
    ha = math.radians(((gmst + lon / 15.0) % 24) * 15) - ra
    la = math.radians(lat)
    el = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return math.degrees(az) % 360, math.degrees(el)


def build_lighting(sc, dusk=False):
    P = SPEC["project"]
    when = datetime(2026, 10, 25, 0, 40, tzinfo=timezone.utc)   # 24 Oct 2026 17:40 PDT - golden hour
    az, el = solar_position(P["latitude"], P["longitude"], when)
    el = max(el, 3.0) if not dusk else -4.0
    col = get_collection("Lights")
    sd = bpy.data.lights.new("Sun_GoldenHour", "SUN")
    sd.energy = 0.0 if dusk else 4.5
    sd.angle = math.radians(0.53)
    sd.color = (1.0, 0.80, 0.60)
    sun = bpy.data.objects.new("Sun_GoldenHour", sd)
    to_sun = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
                     math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun["azimuth_deg"], sun["elevation_deg"] = round(az, 2), round(el, 2)
    col.objects.link(sun)
    world = bpy.data.worlds.new("World_LA_Sky")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t; break
        except TypeError:
            continue
    for k, v in (("sun_elevation", math.radians(el)), ("sun_rotation", (-math.radians(az)) % (2 * math.pi)),
                 ("sun_disc", False), ("altitude", 120.0), ("air_density", 1.0), ("aerosol_density", 2.4)):
        try:
            setattr(sky, k, v)
        except (AttributeError, TypeError):
            pass
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.08 if dusk else 0.35
    world["sun_azimuth"], world["sun_elevation"] = az, el
    print(f"[sun] azimuth {az:.1f} deg, elevation {el:.1f} deg")


# ----------------------------------------------------------------------------- cameras
def look_at_obj(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def add_path_camera(col, name, pts, frames, lens, cyclic=False, track=None):
    curve = bpy.data.curves.new("PATH_" + name, "CURVE")
    curve.dimensions = "3D"
    spl = curve.splines.new("NURBS")
    spl.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spl.points[i].co = (*p, 1)
    spl.use_cyclic_u = cyclic
    spl.use_endpoint_u = not cyclic
    spl.order_u = 4 if len(pts) > 3 else 3
    curve.path_duration = frames
    curve.use_path = True
    path = bpy.data.objects.new("PATH_" + name, curve)
    col.objects.link(path)
    cd = bpy.data.cameras.new("CAM_" + name)
    cd.lens, cd.clip_end = lens, 8000
    cam = bpy.data.objects.new("CAM_" + name, cd)
    col.objects.link(cam)
    fp = cam.constraints.new("FOLLOW_PATH")
    fp.target, fp.forward_axis = path, "FORWARD_Y"
    fp.use_curve_follow = track is None
    if track is None:
        cam.rotation_euler = (math.radians(90), 0, 0)
    else:
        tt = cam.constraints.new("TRACK_TO")
        tt.target, tt.track_axis, tt.up_axis = track, "TRACK_NEGATIVE_Z", "UP_Y"
    curve.eval_time = 0
    curve.keyframe_insert("eval_time", frame=1)
    curve.eval_time = frames
    curve.keyframe_insert("eval_time", frame=frames)
    return cam


def build_cameras(sc):
    col = get_collection("Cameras")
    first = None
    for name, c in SPEC["cameras"].items():
        cam = bpy.data.cameras.new("CAM_" + name)
        cam.lens, cam.sensor_width, cam.clip_end = c["lens_mm"], 36, 8000
        ob = bpy.data.objects.new("CAM_" + name, cam)
        ob.location = c["location"]
        look_at_obj(ob, c["look_at"])
        if c["location"][2] < 3 and name != "entry":           # street views: keep verticals vertical
            pitch = math.atan2(c["look_at"][2] - c["location"][2],
                               math.hypot(c["look_at"][0] - c["location"][0], c["look_at"][1] - c["location"][1]))
            ob.rotation_euler.x = math.radians(90)
            cam.shift_y = c.get("shift_y", min(0.45, math.tan(pitch) * cam.lens / cam.sensor_width))
        col.objects.link(ob)
        first = first or ob
    sc.camera = first
    target = bpy.data.objects.new("TARGET_tower_mid", None)
    target.location = (2, -4, 36)
    col.objects.link(target)
    pts = []
    for i in range(48):
        a = 2 * math.pi * i / 48 - math.pi * 0.75
        pts.append((math.cos(a) * 160, math.sin(a) * 160, 75 + 25 * math.sin(a * 2)))
    add_path_camera(col, "orbit", pts, 600, 35, cyclic=True, track=target)
    yc = SPEC["site"]["road_centerline_y"]
    ys = yc + SPEC["site"]["wilshire_road_width"] / 2 + 2.5
    pc = SPEC["podium"]["porte_cochere"]["position"]
    wp = [(-45, ys, 1.65), (-28, ys, 1.65), (pc[0] - 2, ys + 5, 1.65), (pc[0], pc[1] - 4, 1.65),
          (pc[0], pc[1] + 4.5, 1.65), (pc[0] + 1, -10, 1.65), (pc[0] + 5, -4, 1.65), (pc[0] + 10, 0, 1.65)]
    add_path_camera(col, "entry_walk", wp, 720, 18)
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 720, 30


def render_settings(sc):
    try:
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.samples, cy.preview_samples = 512, 64
        cy.use_denoising = True
        cy.max_bounces, cy.transparent_max_bounces = 10, 16
        cy.caustics_reflective = cy.caustics_refractive = False
        cy.sample_clamp_indirect = 10.0
        try:
            cy.device = "GPU"
        except Exception:
            pass
    except TypeError:
        print("[render] Cycles not available in this build")
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 3840, 2160, 50
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    for vt in ("AgX", "Filmic"):
        try:
            sc.view_settings.view_transform = vt; break
        except TypeError:
            continue
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass


# ----------------------------------------------------------------------------- main
LEVEL_COLS = {}


def level_collection(level):
    if level in LEVEL_COLS:
        return LEVEL_COLS[level]
    root = get_collection("MERIDIAN_WILSHIRE")
    if level in ("SITE", "CONTEXT"):
        c = get_collection(level.title(), root)
    else:
        parent = get_collection("Podium", root) if level in ("L1", "L2") else get_collection("Tower", root)
        c = get_collection(f"LEVEL_{level}", parent)
    LEVEL_COLS[level] = c
    return c


def build(args=None, reset=True):
    global ARGS, SPEC
    if args is not None:
        ARGS = args
        SPEC = json.load(open(ARGS["spec"], encoding="utf-8"))
    if reset:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    LEVEL_COLS.clear()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    MATS.clear()
    MATS.update(materials_lib.build_library(SPEC))
    rows, roof_z = floor_table()
    VEG_POINTS.clear()
    B = Builder()
    build_site(B, ARGS["proxies"])
    build_podium(B, rows)
    build_tower(B, rows, ARGS["interiors"], ARGS["dusk"])
    if ARGS["context"]:
        build_context(B)
    objs = B.finalize(level_collection)
    for r in rows:
        c = LEVEL_COLS.get(r["level"])
        if c is not None:
            c["elevation_m"], c["height_m"], c["program"] = r["z"], r["height"], r["program"]
    sc["veg_points"] = json.dumps([[round(v, 3) if isinstance(v, float) else v for v in p] for p in VEG_POINTS])
    build_lighting(sc, ARGS["dusk"])
    build_cameras(sc)
    render_settings(sc)
    print(f"[tower] {len(objs)} objects, {sum(len(o.data.polygons) for o in objs)} faces, roof {roof_z:.1f} m, "
          f"crown top {roof_z + SPEC['crown']['height']:.1f} m")
    return objs


if __name__ == "__main__":
    build()
    os.makedirs(os.path.dirname(os.path.abspath(ARGS["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(ARGS["out"]))
    print(f"[done] saved {ARGS['out']}")
