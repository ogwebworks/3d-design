"""
build_tower.py - procedural generator for "The Meridian Wilshire" (20-storey LA tower).

Reads ../spec/building_spec.json (the single source of truth) and builds:
  * site (ground, Wilshire Blvd, sidewalks, driveway, palm/olive PROXIES)
  * 2-level travertine podium with storefront, porte-cochere canopy, podium-roof pool deck
  * 18 tower floors (L3-L20): slabs, curtain wall glass, mullions, champagne fins,
    balconies + frameless glass rails, setbacks at L17 and L20, lantern crown
  * core + unit demising walls on residential floors (for interior work later)
  * optional generic context massing (stand-in for neighbouring towers)
  * golden-hour sun (real solar position for LA) + physical sky
  * hero / aerial / entry / pool cameras + an orbit flythrough and an entry walk-in camera
  * Cycles + AgX render settings

Every object is named "<LEVEL>__<part>" (e.g. L10__glass) and carries a custom property
"level", so the web viewer can highlight / isolate floors.

Run (Blender 4.2 LTS, 5.2 LTS or 5.3 - tested headless with Blender 5.3.1):
    blender -b -P blender/build_tower.py -- --out blender/out/meridian_massing.blend
Options after "--":
    --spec PATH        alternative spec json
    --out PATH         .blend to save (default blender/out/meridian_massing.blend)
    --no-interiors     skip core / demising walls
    --no-context       skip the generic neighbour massing
    --no-proxies       skip palm / olive proxy trees
"""
import bpy
import bmesh
import json
import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


# ----------------------------------------------------------------------------- args
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"spec": os.path.join(ROOT, "spec", "building_spec.json"),
         "out": os.path.join(HERE, "out", "meridian_massing.blend"),
         "interiors": True, "context": True, "proxies": True}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--spec":
            a["spec"] = argv[i + 1]; i += 1
        elif k == "--out":
            a["out"] = argv[i + 1]; i += 1
        elif k == "--no-interiors":
            a["interiors"] = False
        elif k == "--no-context":
            a["context"] = False
        elif k == "--no-proxies":
            a["proxies"] = False
        i += 1
    return a


ARGS = parse_args()
with open(ARGS["spec"], "r", encoding="utf-8") as fh:
    SPEC = json.load(fh)


# ----------------------------------------------------------------------------- helpers
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (1.0,)


def set_input(node, names, value):
    """Principled BSDF socket names changed between versions; try each alias."""
    for n in names if isinstance(names, (list, tuple)) else [names]:
        s = node.inputs.get(n)
        if s is not None:
            s.default_value = value
            return True
    return False


MATS = {}


def material(key, base_hex=None, rough=0.5, metal=0.0, glass=False, emission=None, alpha=1.0):
    if key in MATS:
        return MATS[key]
    pal = SPEC["palette"].get(key, {})
    base_hex = base_hex or pal.get("hex", "#808080")
    rough = pal.get("roughness", rough)
    metal = pal.get("metallic", metal)
    m = bpy.data.materials.new("M_" + key)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    m.diffuse_color = hex_rgba(base_hex)
    set_input(bsdf, "Base Color", hex_rgba(base_hex))
    set_input(bsdf, "Roughness", rough)
    set_input(bsdf, "Metallic", metal)
    if glass:
        set_input(bsdf, ["Transmission Weight", "Transmission"], 1.0)
        set_input(bsdf, "IOR", 1.52)
        m.diffuse_color = hex_rgba(base_hex)[:3] + (0.35,)
    if emission:
        set_input(bsdf, ["Emission Color", "Emission"], hex_rgba(emission))
        set_input(bsdf, "Emission Strength", 3.0)
    if alpha < 1.0:
        set_input(bsdf, "Alpha", alpha)
    m["spec_key"] = key
    MATS[key] = m
    return m


def get_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


class Builder:
    """Accumulates boxes into one bmesh per (level, part) -> one object each."""

    def __init__(self):
        self.parts = {}

    def box(self, level, part, mat_key, center, size):
        sx, sy, sz = (max(abs(v), 1e-4) for v in size)
        key = (level, part, mat_key)
        bm = self.parts.get(key)
        if bm is None:
            bm = bmesh.new()
            self.parts[key] = bm
        mtx = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mtx)

    def box_minmax(self, level, part, mat_key, x0, y0, z0, x1, y1, z1):
        self.box(level, part, mat_key,
                 ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                 (x1 - x0, y1 - y0, z1 - z0))

    def finalize(self, collection_for_level):
        objs = []
        for (level, part, mat_key), bm in self.parts.items():
            me = bpy.data.meshes.new(f"{level}__{part}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(MATS[mat_key])
            ob = bpy.data.objects.new(f"{level}__{part}", me)
            ob["level"] = level
            ob["part"] = part
            collection_for_level(level).objects.link(ob)
            objs.append(ob)
        self.parts.clear()
        return objs


# ----------------------------------------------------------------------------- scene reset
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


# ----------------------------------------------------------------------------- materials
def build_materials():
    material("glass_bronze_lowe", glass=True)
    material("clear_rail_glass", glass=True)
    for k in ("champagne_aluminium", "warm_white_slab", "travertine_podium", "dark_bronze_metal",
              "white_oak_floor", "warm_plaster_walls", "walnut_millwork", "pool_tile"):
        material(k)
    material("asphalt", "#2E2E30", rough=0.9)
    material("concrete_sidewalk", "#B9B4AA", rough=0.85)
    material("deck_pavers", "#CFC6B6", rough=0.7)
    material("lawn_planting", SPEC["palette"]["landscape_green"]["hex"], rough=0.95)
    material("palm_trunk", "#7A6A55", rough=0.9)
    material("palm_crown", "#4F6B3A", rough=0.8)
    material("olive_crown", "#8A9470", rough=0.8)
    material("context_clay", "#C8C3BA", rough=0.8)
    material("core_concrete", "#A8A49C", rough=0.9)
    material("canopy_soffit_wood", "#9C7552", rough=0.6, emission="#FFD9A0")
    material("pool_water", "#7FC4CF", rough=0.02, glass=True)
    material("lane_paint", "#E8E4D8", rough=0.6)


# ----------------------------------------------------------------------------- geometry
def floor_table():
    rows, z = [], 0.0
    for f in SPEC["floors"]:
        rows.append(dict(f, z=z))
        z += f["height"]
    return rows, z


def facade(B, lvl, z0, h, w, d, inset=0.15, fins=True, sides=("S", "N", "E", "W"), glass_only=False):
    """Curtain wall: glass + mullions + optional vertical fins on a w x d rectangle."""
    T = SPEC["tower"]
    mod, fin_sp = T["curtain_wall_module"], T["fin_spacing"]
    fin_d, fin_w = T["fin_depth"], T["fin_width"]
    zg0, zg1 = z0 + 0.15, z0 + h - 0.30
    hx, hy = w / 2, d / 2
    gx, gy = hx - inset, hy - inset
    for s in sides:
        if s in ("S", "N"):
            y = -gy if s == "S" else gy
            B.box_minmax(lvl, "glass", "glass_bronze_lowe", -gx, y - 0.012, zg0, gx, y + 0.012, zg1)
            if glass_only:
                continue
            n = int(round(w / mod))
            for i in range(n + 1):
                x = -hx + i * (w / n)
                x = max(-gx, min(gx, x))
                B.box(lvl, "mullions", "champagne_aluminium", (x, y, (zg0 + zg1) / 2), (0.06, 0.14, zg1 - zg0))
            if fins:
                nf = int(round(w / fin_sp))
                out = -1 if s == "S" else 1
                for i in range(nf + 1):
                    x = -hx + i * (w / nf)
                    B.box(lvl, "fins", "champagne_aluminium",
                          (x, out * (hy + fin_d / 2 - 0.05), z0 + h / 2), (fin_w, fin_d, h))
        else:
            x = -gx if s == "W" else gx
            B.box_minmax(lvl, "glass", "glass_bronze_lowe", x - 0.012, -gy, zg0, x + 0.012, gy, zg1)
            if glass_only:
                continue
            n = int(round(d / mod))
            for i in range(n + 1):
                y = -hy + i * (d / n)
                y = max(-gy, min(gy, y))
                B.box(lvl, "mullions", "champagne_aluminium", (x, y, (zg0 + zg1) / 2), (0.14, 0.06, zg1 - zg0))
            if fins:
                nf = int(round(d / fin_sp))
                out = -1 if s == "W" else 1
                for i in range(nf + 1):
                    y = -hy + i * (d / nf)
                    B.box(lvl, "fins", "champagne_aluminium",
                          (out * (hx + fin_d / 2 - 0.05), y, z0 + h / 2), (fin_d, fin_w, h))


def slab(B, lvl, z, w, d, mat="warm_white_slab", t=None, part="slab"):
    t = t or SPEC["tower"]["slab_edge_band"]
    B.box(lvl, part, mat, (0, 0, z - t / 2 + 0.15), (w + 0.1, d + 0.1, t))


def rail_run(B, lvl, z, x0, y0, x1, y1):
    """Frameless glass balustrade between two points (axis-aligned) + bronze cap."""
    h = SPEC["tower"]["railing_height"]
    if abs(x1 - x0) > abs(y1 - y0):
        B.box_minmax(lvl, "rail_glass", "clear_rail_glass", min(x0, x1), y0 - 0.01, z, max(x0, x1), y0 + 0.01, z + h)
        B.box_minmax(lvl, "rail_cap", "dark_bronze_metal", min(x0, x1), y0 - 0.025, z + h, max(x0, x1), y0 + 0.025, z + h + 0.04)
    else:
        B.box_minmax(lvl, "rail_glass", "clear_rail_glass", x0 - 0.01, min(y0, y1), z, x0 + 0.01, max(y0, y1), z + h)
        B.box_minmax(lvl, "rail_cap", "dark_bronze_metal", x0 - 0.025, min(y0, y1), z + h, x0 + 0.025, max(y0, y1), z + h + 0.04)


def balcony_rect(B, lvl, z, x0, y0, x1, y1, open_sides):
    """Balcony slab (x0..x1, y0..y1) at floor level z, rails on listed sides (S,N,E,W)."""
    B.box_minmax(lvl, "balconies", "warm_white_slab", x0, y0, z - 0.25, x1, y1, z + 0.05)
    zr = z + 0.05
    if "S" in open_sides: rail_run(B, lvl, zr, x0, y0, x1, y0)
    if "N" in open_sides: rail_run(B, lvl, zr, x0, y1, x1, y1)
    if "W" in open_sides: rail_run(B, lvl, zr, x0, y0, x0, y1)
    if "E" in open_sides: rail_run(B, lvl, zr, x1, y0, x1, y1)


def walls_rect(B, lvl, z0, h, x0, y0, x1, y1, t=0.2, part="walls", mat="warm_plaster_walls", plate=None):
    """Walls on the 4 edges of a rectangle, skipping edges that lie on the facade line."""
    hz = h - 0.3
    hx, hy = plate if plate else (1e9, 1e9)
    on = lambda v, lim: abs(abs(v) - lim) < 0.05
    if not on(y0, hy): B.box_minmax(lvl, part, mat, x0, y0 - t / 2, z0, x1, y0 + t / 2, z0 + hz)
    if not on(y1, hy): B.box_minmax(lvl, part, mat, x0, y1 - t / 2, z0, x1, y1 + t / 2, z0 + hz)
    if not on(x0, hx): B.box_minmax(lvl, part, mat, x0 - t / 2, y0, z0, x0 + t / 2, y1, z0 + hz)
    if not on(x1, hx): B.box_minmax(lvl, part, mat, x1 - t / 2, y0, z0, x1 + t / 2, y1, z0 + hz)


def build_site(B, proxies):
    S = SPEC["site"]
    yc, rw, sw = S["road_centerline_y"], S["wilshire_road_width"], S["sidewalk_width"]
    B.box_minmax("SITE", "ground", "lawn_planting", -2500, -2500, -0.2, 2500, 2500, -0.02)
    B.box_minmax("SITE", "road", "asphalt", -400, yc - rw / 2, -0.05, 400, yc + rw / 2, 0.0)
    for k in range(-6, 7):                                  # lane markings
        for lane in (-7.5, -3.75, 3.75, 7.5):
            B.box_minmax("SITE", "lane_paint", "lane_paint", k * 30 - 1.5, yc + lane - 0.07, 0.0, k * 30 + 1.5, yc + lane + 0.07, 0.005)
        B.box_minmax("SITE", "lane_paint", "lane_paint", k * 30 - 12, yc - 0.12, 0.0, k * 30 + 12, yc + 0.12, 0.005)
    y_n = yc + rw / 2
    B.box_minmax("SITE", "sidewalk", "concrete_sidewalk", -400, y_n, -0.05, 400, y_n + sw, 0.15)
    B.box_minmax("SITE", "sidewalk", "concrete_sidewalk", -400, yc - rw / 2 - sw, -0.05, 400, yc - rw / 2, 0.15)
    pc = SPEC["podium"]["porte_cochere"]
    B.box_minmax("SITE", "driveway", "deck_pavers", pc["position"][0] - 7, y_n + sw, -0.03, pc["position"][0] + 7,
                 pc["position"][1] + pc["size"][1] / 2, 0.02)
    px, py = SPEC["site"]["parcel_size"]
    B.box_minmax("SITE", "plaza", "deck_pavers", -px / 2, y_n + sw, -0.04, px / 2, -SPEC["podium"]["footprint"][1] / 2 + SPEC["podium"]["offset"][1], 0.01)
    if not proxies:
        return
    # palm proxies along Wilshire (replace with real palms - see docs/03)
    for i in range(-10, 11):
        x = i * 12.0
        for y in (y_n + 1.2, yc - rw / 2 - 1.2):
            hgt = 18 + (i * 7 % 5)
            B.box("SITE", "PROXY_palm_trunk", "palm_trunk", (x, y, hgt / 2), (0.45, 0.45, hgt))
            B.box("SITE", "PROXY_palm_crown", "palm_crown", (x, y, hgt + 0.6), (4.5, 4.5, 1.6))
    for x in (-10, 10):                                     # olive proxies at entry
        B.box("SITE", "PROXY_olive_trunk", "palm_trunk", (x, pc["position"][1] + 1, 1.0), (0.4, 0.4, 2.0))
        B.box("SITE", "PROXY_olive_crown", "olive_crown", (x, pc["position"][1] + 1, 3.0), (4.0, 4.0, 2.4))


def build_podium(B, rows):
    P = SPEC["podium"]
    w, d = P["footprint"]
    ox, oy = P["offset"]
    x0, x1, y0, y1 = ox - w / 2, ox + w / 2, oy - d / 2, oy + d / 2
    L1, L2, L3 = rows[0], rows[1], rows[2]
    # L1 - storefront glazing in bronze frames, travertine end piers
    lvl = "L1"
    B.box_minmax(lvl, "slab", "travertine_podium", x0, y0, -0.02, x1, y1, 0.15)
    B.box_minmax(lvl, "storefront_glass", "glass_bronze_lowe", x0 + 0.6, y0 + 0.3, 0.15, x1 - 0.6, y0 + 0.34, L1["height"] - 0.6)
    B.box_minmax(lvl, "storefront_glass", "glass_bronze_lowe", x1 - 0.34, y0 + 0.6, 0.15, x1 - 0.3, y1 - 0.6, L1["height"] - 0.6)
    B.box_minmax(lvl, "storefront_glass", "glass_bronze_lowe", x0 + 0.3, y0 + 0.6, 0.15, x0 + 0.34, y1 - 0.6, L1["height"] - 0.6)
    B.box_minmax(lvl, "travertine", "travertine_podium", x0 + 0.6, y1 - 0.6, 0.0, x1 - 0.6, y1, L1["height"])  # north service wall
    for k in range(int(w // 3) + 1):
        x = x0 + 0.6 + k * ((w - 1.2) / int(w // 3))
        B.box(lvl, "storefront_frames", "dark_bronze_metal", (x, y0 + 0.32, L1["height"] / 2), (0.09, 0.18, L1["height"]))
    for k in range(int(d // 3) + 1):
        y = y0 + 0.6 + k * ((d - 1.2) / int(d // 3))
        for x in (x0 + 0.32, x1 - 0.32):
            B.box(lvl, "storefront_frames", "dark_bronze_metal", (x, y, L1["height"] / 2), (0.18, 0.09, L1["height"]))
    for (cx, cy) in ((x0 + 0.3, y0 + 0.3), (x1 - 0.3, y0 + 0.3), (x0 + 0.3, y1 - 0.3), (x1 - 0.3, y1 - 0.3)):
        B.box(lvl, "travertine", "travertine_podium", (cx, cy, L1["height"] / 2), (0.6, 0.6, L1["height"]))
    B.box_minmax(lvl, "travertine", "travertine_podium", x0, y0, L1["height"] - 0.6, x1, y1, L1["height"])  # head band
    # porte-cochere canopy
    pc = P["porte_cochere"]
    cx, cy = pc["position"]
    cw, cd = pc["size"]
    B.box_minmax(lvl, "canopy", "champagne_aluminium", cx - cw / 2, cy - cd / 2, pc["height"] - 0.2, cx + cw / 2, cy + cd / 2, pc["height"] + 0.35)
    B.box_minmax(lvl, "canopy_soffit", "canopy_soffit_wood", cx - cw / 2 + 0.2, cy - cd / 2 + 0.2, pc["height"] - 0.24, cx + cw / 2 - 0.2, cy + cd / 2 - 0.2, pc["height"] - 0.2)
    for sx in (-1, 1):
        B.box(lvl, "canopy", "dark_bronze_metal", (cx + sx * (cw / 2 - 1.0), cy - cd / 2 + 0.6, pc["height"] / 2), (0.35, 0.35, pc["height"]))
    # L2 - travertine piers with vertical slot windows
    lvl = "L2"
    z0, h = L2["z"], L2["height"]
    B.box_minmax(lvl, "slab", "travertine_podium", x0, y0, z0 - 0.3, x1, y1, z0 + 0.15)
    bay, slot = 3.0, 1.4
    for side in ("S", "N", "E", "W"):
        length = w if side in ("S", "N") else d
        n = int(length // bay)
        step = length / n
        for k in range(n):
            a = (x0 if side in ("S", "N") else y0) + k * step
            pier = step - slot
            if side in ("S", "N"):
                yy = y0 if side == "S" else y1 - 0.5
                B.box_minmax(lvl, "travertine", "travertine_podium", a, yy, z0, a + pier, yy + 0.5, z0 + h)
                B.box_minmax(lvl, "glass", "glass_bronze_lowe", a + pier, yy + 0.2, z0, a + step, yy + 0.24, z0 + h)
            else:
                xx = x0 if side == "W" else x1 - 0.5
                B.box_minmax(lvl, "travertine", "travertine_podium", xx, a, z0, xx + 0.5, a + pier, z0 + h)
                B.box_minmax(lvl, "glass", "glass_bronze_lowe", xx + 0.2, a + pier, z0, xx + 0.24, a + step, z0 + h)
    # podium roof = L3 deck: pavers, lap pool, spa, planters, glass rail
    lvl = "L3"
    zr = L3["z"]
    B.box_minmax(lvl, "deck", "deck_pavers", x0, y0, zr - 0.45, x1, y1, zr + 0.05)
    tw, td = SPEC["tower"]["typical_plate"]
    pool_y0 = y0 + 2.0
    B.box_minmax(lvl, "pool_tile", "pool_tile", -12.5 - 0.3, pool_y0 - 0.3, zr - 0.05, 12.5 + 0.3, pool_y0 + 5.3, zr + 0.08)
    B.box_minmax(lvl, "pool_water", "pool_water", -12.5, pool_y0, zr - 0.04, 12.5, pool_y0 + 5.0, zr + 0.06)
    B.box_minmax(lvl, "pool_tile", "pool_tile", 15.5, pool_y0, zr - 0.05, 19.5, pool_y0 + 4.0, zr + 0.45)       # spa
    B.box_minmax(lvl, "pool_water", "pool_water", 15.8, pool_y0 + 0.3, zr, 19.2, pool_y0 + 3.7, zr + 0.47)
    for (px, py) in ((-25, y0 + 3), (25, y0 + 3), (-25, 0), (25, 0), (-25, y1 - 3), (25, y1 - 3)):
        B.box(lvl, "planters", "travertine_podium", (px, py, zr + 0.4), (2.4, 2.4, 0.8))
        B.box(lvl, "PROXY_olive_crown", "olive_crown", (px, py, zr + 2.6), (2.8, 2.8, 2.2))
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        rail_run(B, lvl, zr + 0.05, ax, ay, bx, by)
    for i in range(6):                                      # cabanas (simple frames)
        cxx = -24 + i * 4.2 if i < 3 else 12 + (i - 3) * 4.2
        if abs(cxx) < tw / 2 + 1:
            continue
        B.box(lvl, "cabanas", "champagne_aluminium", (cxx, y1 - 2.5, zr + 1.4), (3.4, 2.6, 0.1))


def unit_layout_typical():
    """Rectangles (x0,y0,x1,y1) for the 6 typical-floor units, core and corridor ring."""
    w, d = SPEC["tower"]["typical_plate"]
    cw, cd = SPEC["tower"]["core"]["size"]
    c = SPEC["tower"]["corridor_width"]
    hx, hy = w / 2, d / 2
    ix, iy = cw / 2 + c, cd / 2 + c
    return {
        "A_SW": (-hx, -hy, -ix, 0), "A_NW": (-hx, 0, -ix, hy),
        "A_SE": (ix, -hy, hx, 0), "A_NE": (ix, 0, hx, hy),
        "B_S": (-ix, -hy, ix, -iy), "B_N": (-ix, iy, ix, hy),
        "CORE": (-cw / 2, -cd / 2, cw / 2, cd / 2),
    }


def build_tower(B, rows, interiors):
    T = SPEC["tower"]
    bd = T["balcony_depth"]
    for r in rows[2:]:                                      # L3 .. L20
        lvl, z0, h = r["level"], r["z"], r["height"]
        w, d = r["plate"]
        hx, hy = w / 2, d / 2
        slab(B, lvl, z0, w, d)
        typ = r["type"]
        if typ == "amenity_pool_deck":
            facade(B, lvl, z0, h, w, d, fins=False, inset=0.6)        # tall lounge glazing, recessed
            B.box_minmax(lvl, "floor", "white_oak_floor", -hx + 0.6, -hy + 0.6, z0 + 0.15, hx - 0.6, hy - 0.6, z0 + 0.17)
        elif typ == "typical":
            facade(B, lvl, z0, h, w, d)
            # Type A wrap balconies at 4 corners, Type B straight balconies mid S/N
            for sx in (-1, 1):
                for sy in (-1, 1):
                    xs = sorted((sx * hx, sx * (hx - 6.0)))
                    ys = (sy * hy, sy * (hy + bd))
                    balcony_rect(B, lvl, z0, xs[0], min(ys), xs[1], max(ys), ("S" if sy < 0 else "N",) + (("W",) if sx < 0 else ("E",)))
                    xw = (sx * hx, sx * (hx + bd))
                    yw = sorted((sy * (hy + bd), sy * (hy - 7.0)))
                    balcony_rect(B, lvl, z0, min(xw), yw[0], max(xw), yw[1], ("W" if sx < 0 else "E",) + (("S",) if sy < 0 else ("N",)))
            for sy in (-1, 1):
                ys = (sy * hy, sy * (hy + 1.8))
                balcony_rect(B, lvl, z0, -6, min(ys), 6, max(ys), ("S" if sy < 0 else "N", "W", "E"))
            if interiors:
                lay = unit_layout_typical()
                for k, rect in lay.items():
                    if k == "CORE":
                        B.box_minmax(lvl, "core", "core_concrete", *rect[:2], z0 + 0.15, *rect[2:], z0 + h - 0.15)
                    else:
                        walls_rect(B, lvl, z0 + 0.15, h, *rect, plate=(hx, hy))
                B.box_minmax(lvl, "floor", "white_oak_floor", -hx + 0.2, -hy + 0.2, z0 + 0.15, hx - 0.2, hy - 0.2, z0 + 0.17)
        elif typ == "penthouse":
            facade(B, lvl, z0, h, w, d)
            if lvl == "L17":                                  # terraces on the L16 setback roof
                tw, td = T["typical_plate"]
                B.box_minmax(lvl, "terrace", "deck_pavers", -tw / 2, -td / 2, z0 - 0.1, tw / 2, td / 2, z0 + 0.06)
                for (ax, ay, bx, by) in ((-tw / 2, -td / 2, tw / 2, -td / 2), (-tw / 2, td / 2, tw / 2, td / 2),
                                         (-tw / 2, -td / 2, -tw / 2, td / 2), (tw / 2, -td / 2, tw / 2, td / 2)):
                    rail_run(B, lvl, z0 + 0.06, ax, ay, bx, by)
                for sx in (-1, 1):                            # plunge pools on the E and W terrace strips
                    xa, xb = sorted((sx * 18.4, sx * 20.7))
                    B.box_minmax(lvl, "pool_tile", "pool_tile", xa - 0.15, -11.15, z0 - 0.05, xb + 0.15, -3.85, z0 + 0.1)
                    B.box_minmax(lvl, "pool_water", "pool_water", xa, -11.0, z0 + 0.0, xb, -4.0, z0 + 0.09)
            else:
                for sy in (-1, 1):
                    ys = (sy * hy, sy * (hy + bd))
                    balcony_rect(B, lvl, z0, -hx + 1.0, min(ys), hx - 1.0, max(ys), ("S" if sy < 0 else "N", "W", "E"))
            if interiors:
                cw, cd = T["core"]["size"]
                B.box_minmax(lvl, "core", "core_concrete", -cw / 2, -cd / 2, z0 + 0.15, cw / 2, cd / 2, z0 + h - 0.15)
                B.box_minmax(lvl, "walls", "warm_plaster_walls", -0.1, -hy, z0 + 0.15, 0.1, -cd / 2, z0 + h - 0.3)   # party wall
                B.box_minmax(lvl, "walls", "warm_plaster_walls", -0.1, cd / 2, z0 + 0.15, 0.1, hy, z0 + h - 0.3)
                B.box_minmax(lvl, "floor", "white_oak_floor", -hx + 0.2, -hy + 0.2, z0 + 0.15, hx - 0.2, hy - 0.2, z0 + 0.17)
        elif typ == "sky_lounge":
            facade(B, lvl, z0, h, w, d, fins=False, inset=0.3)
            pw, pd = rows[r_index(rows, "L19")]["plate"]
            B.box_minmax(lvl, "terrace", "deck_pavers", -pw / 2, -pd / 2, z0 - 0.1, pw / 2, pd / 2, z0 + 0.06)
            for (ax, ay, bx, by) in ((-pw / 2, -pd / 2, pw / 2, -pd / 2), (-pw / 2, pd / 2, pw / 2, pd / 2),
                                     (-pw / 2, -pd / 2, -pw / 2, pd / 2), (pw / 2, -pd / 2, pw / 2, pd / 2)):
                rail_run(B, lvl, z0 + 0.06, ax, ay, bx, by)
            if interiors:
                B.box_minmax(lvl, "floor", "walnut_millwork", -hx + 0.4, -hy + 0.4, z0 + 0.15, hx - 0.4, hy - 0.4, z0 + 0.17)
                B.box_minmax(lvl, "bar", "dark_bronze_metal", -6, 5, z0 + 0.17, 6, 6.2, z0 + 1.25)
    # roof + lantern crown above L20
    top = rows[-1]
    zr = top["z"] + top["height"]
    w, d = top["plate"]
    ch = SPEC["crown"]["height"]
    slab(B, "CROWN", zr, w, d, part="roof")
    facade(B, "CROWN", zr, ch, w, d, fins=True, glass_only=False, inset=0.2)
    B.box_minmax("CROWN", "crown_cap", "champagne_aluminium", -w / 2 - 0.5, -d / 2 - 0.5, zr + ch - 0.15, w / 2 + 0.5, d / 2 + 0.5, zr + ch)


def r_index(rows, level):
    return next(i for i, r in enumerate(rows) if r["level"] == level)


def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def build_context(B):
    """Generic stand-in massing for the Wilshire corridor. Replace with Blosm/OSM import (docs/03)."""
    rnd = random.Random(90024)
    yc = SPEC["site"]["road_centerline_y"]
    for i in range(70):
        ang = rnd.uniform(0, 2 * math.pi)
        dist = rnd.uniform(110, 420)
        x, y = math.cos(ang) * dist, math.sin(ang) * dist
        if abs(y - yc) < 30:
            continue
        if any(seg_dist((x, y), c["location"][:2], (0, 0)) < 45 for c in SPEC["cameras"].values()):
            continue                                        # keep camera sight-lines to the tower clear
        near_wilshire = abs(y - yc) < 90
        h = rnd.uniform(25, 95) if near_wilshire else rnd.uniform(6, 18)
        sx, sy = rnd.uniform(18, 40), rnd.uniform(16, 34)
        B.box("CONTEXT", "massing", "context_clay", (x, y, h / 2), (sx, sy, h))


# ----------------------------------------------------------------------------- sun + sky
def solar_position(lat, lon, when_utc):
    """NOAA approximate solar azimuth (deg clockwise from N) and elevation (deg)."""
    jd = (when_utc - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400.0 + 2451545.0
    n = jd - 2451545.0
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.0000004 * n)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * n) % 24
    lst = math.radians(((gmst + lon / 15.0) % 24) * 15)
    ha = lst - ra
    la = math.radians(lat)
    el = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return (math.degrees(az) % 360), math.degrees(el)


def build_lighting(sc):
    P = SPEC["project"]
    # 24 Oct 2026 17:45 PDT (UTC-7, daylight time) - golden hour
    when = datetime(2026, 10, 25, 0, 45, tzinfo=timezone.utc)
    az, el = solar_position(P["latitude"], P["longitude"], when)
    el = max(el, 4.0)
    col = get_collection("Lights")
    sun_data = bpy.data.lights.new("Sun_GoldenHour", "SUN")
    sun_data.energy = 4.0
    sun_data.angle = math.radians(0.53)
    sun_data.color = (1.0, 0.82, 0.62)
    sun = bpy.data.objects.new("Sun_GoldenHour", sun_data)
    to_sun = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
                     math.cos(math.radians(az)) * math.cos(math.radians(el)),
                     math.sin(math.radians(el))))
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
            sky.sky_type = t
            break
        except TypeError:
            continue
    try:
        sky.sun_elevation = math.radians(el)
        sky.sun_rotation = (-math.radians(az)) % (2 * math.pi)   # Blender sky: 0 = +Y(north), CCW
        sky.sun_disc = False                                       # the Sun lamp provides the disc/shadows
        sky.altitude = 120.0
        sky.air_density = 1.0
        sky.aerosol_density = 2.2                                  # LA haze
    except AttributeError:
        pass
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
    print(f"[sun] azimuth {az:.1f} deg, elevation {el:.1f} deg")


# ----------------------------------------------------------------------------- cameras
def look_at_obj(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def build_cameras(sc, rows):
    col = get_collection("Cameras")
    first = None
    for name, c in SPEC["cameras"].items():
        cam = bpy.data.cameras.new("CAM_" + name)
        cam.lens = c["lens_mm"]
        cam.sensor_width = 36
        cam.clip_end = 5000
        ob = bpy.data.objects.new("CAM_" + name, cam)
        ob.location = c["location"]
        look_at_obj(ob, c["look_at"])
        if name == "hero_exterior":                          # two-point perspective: vertical lines stay vertical
            ob.rotation_euler.x = math.radians(90)
            cam.shift_y = 0.28
        col.objects.link(ob)
        first = first or ob
    sc.camera = first

    # orbit flythrough: 20 s @ 30 fps around the tower, tracking a target at mid-height
    target = bpy.data.objects.new("TARGET_tower_mid", None)
    target.location = (0, 0, 38)
    col.objects.link(target)
    curve = bpy.data.curves.new("PATH_orbit", "CURVE")
    curve.dimensions = "3D"
    spl = curve.splines.new("NURBS")
    pts, R = 48, 150
    spl.points.add(pts - 1)
    for i in range(pts):
        a = 2 * math.pi * i / pts - math.pi * 0.75
        spl.points[i].co = (math.cos(a) * R, math.sin(a) * R, 70 + 25 * math.sin(a * 2), 1)
    spl.use_cyclic_u = True
    spl.order_u = 4
    curve.path_duration = 600
    path = bpy.data.objects.new("PATH_orbit", curve)
    col.objects.link(path)
    camd = bpy.data.cameras.new("CAM_orbit")
    camd.lens = 35
    camd.clip_end = 5000
    cam = bpy.data.objects.new("CAM_orbit", camd)
    col.objects.link(cam)
    fp = cam.constraints.new("FOLLOW_PATH")
    fp.target = path
    fp.use_curve_follow = False
    fp.forward_axis = "FORWARD_Y"
    curve.use_path = True
    curve.eval_time = 0
    curve.keyframe_insert("eval_time", frame=1)
    curve.eval_time = 600
    curve.keyframe_insert("eval_time", frame=600)
    tt = cam.constraints.new("TRACK_TO")
    tt.target = target
    tt.track_axis = "TRACK_NEGATIVE_Z"
    tt.up_axis = "UP_Y"

    # entry walk-in: sidewalk -> under canopy -> into lobby (eye height 1.65 m)
    yc = SPEC["site"]["road_centerline_y"]
    y_side = yc + SPEC["site"]["wilshire_road_width"] / 2 + 2.5
    lob = SPEC["podium"]["offset"][1]
    wp = [(-30, y_side, 1.65), (-12, y_side, 1.65), (-2, y_side + 6, 1.65), (0, -26, 1.65),
          (0, -20.5, 1.65), (0, -12, 1.65), (4, -4, 1.65), (10, 2, 1.65)]
    wcurve = bpy.data.curves.new("PATH_entry_walk", "CURVE")
    wcurve.dimensions = "3D"
    ws = wcurve.splines.new("NURBS")
    ws.points.add(len(wp) - 1)
    for i, p in enumerate(wp):
        ws.points[i].co = (*p, 1)
    ws.use_endpoint_u = True
    ws.order_u = 3
    wcurve.path_duration = 720
    wpath = bpy.data.objects.new("PATH_entry_walk", wcurve)
    col.objects.link(wpath)
    wcd = bpy.data.cameras.new("CAM_entry_walk")
    wcd.lens = 18
    wcam = bpy.data.objects.new("CAM_entry_walk", wcd)
    col.objects.link(wcam)
    wfp = wcam.constraints.new("FOLLOW_PATH")
    wfp.target = wpath
    wfp.use_curve_follow = True
    wfp.forward_axis = "FORWARD_Y"
    wcam.rotation_euler = (math.radians(90), 0, 0)
    wcurve.use_path = True
    wcurve.eval_time = 0
    wcurve.keyframe_insert("eval_time", frame=1)
    wcurve.eval_time = 720
    wcurve.keyframe_insert("eval_time", frame=720)
    sc.frame_start, sc.frame_end = 1, 720
    sc.render.fps = 30


# ----------------------------------------------------------------------------- render settings
def render_settings(sc):
    try:
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.samples = 512
        cy.preview_samples = 64
        cy.use_denoising = True
        cy.max_bounces = 8
        cy.transparent_max_bounces = 16
        cy.caustics_reflective = False
        cy.caustics_refractive = False
        try:
            cy.device = "GPU"
        except Exception:
            pass
    except TypeError:
        print("[render] Cycles not available in this build - leaving default engine")
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.resolution_percentage = 50
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    for vt in ("AgX", "Filmic"):
        try:
            sc.view_settings.view_transform = vt
            break
        except TypeError:
            continue
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass


# ----------------------------------------------------------------------------- main
def main():
    sc = reset_scene()
    build_materials()
    rows, roof_z = floor_table()

    root = get_collection("MERIDIAN_WILSHIRE")
    groups = {"SITE": get_collection("Site", root), "CONTEXT": get_collection("Context", root),
              "PODIUM": get_collection("Podium", root), "TOWER": get_collection("Tower", root)}
    level_cols = {}

    def col_for(level):
        if level in level_cols:
            return level_cols[level]
        if level in ("SITE", "CONTEXT"):
            c = groups[level]
        else:
            parent = groups["PODIUM"] if level in ("L1", "L2") else groups["TOWER"]
            c = get_collection(f"LEVEL_{level}", parent)
        level_cols[level] = c
        return c

    B = Builder()
    build_site(B, ARGS["proxies"])
    build_podium(B, rows)
    build_tower(B, rows, ARGS["interiors"])
    if ARGS["context"]:
        build_context(B)
    objs = B.finalize(col_for)

    for r in rows:                                         # metadata on the level collections
        c = level_cols.get(r["level"])
        if c is not None:
            c["elevation_m"] = r["z"]
            c["height_m"] = r["height"]
            c["program"] = r["program"]

    build_lighting(sc)
    build_cameras(sc, rows)
    render_settings(sc)

    os.makedirs(os.path.dirname(os.path.abspath(ARGS["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(ARGS["out"]))
    tris = sum(len(o.data.polygons) for o in objs)
    print(f"[done] {len(objs)} objects, {tris} faces, roof at {roof_z:.1f} m, "
          f"crown top at {roof_z + SPEC['crown']['height']:.1f} m -> {ARGS['out']}")


if __name__ == "__main__":
    main()
