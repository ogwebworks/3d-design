"""
integrate_google_tiles.py - fits REAL photo-scanned Los Angeles (Google Photorealistic 3D Tiles, imported with
the Blosm add-on) around the Meridian Wilshire model, and clears the plot so the tower stands in it.

Why: the procedural city is massing, while Google's tiles are photogrammetry of the actual Wilshire corridor
(real buildings, trees, hills, colours). From mid-distance and aerial views they make the surroundings photoreal.
At street level within ~50 m they look soft/melted, so the script keeps our own modelled street and plot.

STEP 1 - import the tiles (once, in the Blender UI, see docs/07_PHOTOREAL_HYBRID.md for screenshots-level steps)
    * install Blosm (free: https://prochitecture.gumroad.com/l/blender-osm), set your Google Maps API key in
      its preferences (Google Cloud console -> enable "Map Tiles API" -> create API key)
    * open blender/out/meridian_detailed.blend
    * N panel -> Blosm -> source "Google 3D Tiles", draw/enter an area around 34.0604, -118.4430
      (about 1.5 km x 1.5 km; level of detail "buildings" or higher), Import
    * File -> Save As -> blender/out/meridian_google.blend

STEP 2 - run this script on that file (it finds the tiles by itself, or select them first):
    blender -b blender/out/meridian_google.blend -P blender/integrate_google_tiles.py
    blender -b blender/out/meridian_google.blend -P blender/integrate_google_tiles.py -- --rotate -18 --offset 0 0

    --rotate DEG       turn the tiles about the site so the REAL Wilshire lines up with the model's road (+X).
                       Wilshire in Westwood is not exactly east-west: check in top view (Numpad 7) and adjust.
    --offset X Y       slide the tiles (metres) if the real plot is not under the tower
    --margin M         extra clearance around the parcel (default 12 m)
    --street-clear M   half-length of the cleared street corridor along our modelled Wilshire (default 180 m)
    --preview          only align (rotate/offset/ground) and save - nothing is deleted; check, then run again
    --keep-carpet      leave the procedural city untouched (default: removed where the tiles are)
    --collection NAME  name of the collection holding the tiles (default: auto-detect)

What it does:
    1. groups the tile objects under GOOGLE_TILES_ROOT, applies rotate/offset
    2. ray-casts the tiles just outside the plot to find real ground height and drops it to z = 0
    3. deletes tile faces over the plot (+ margin) and along our modelled street, so nothing overlaps, and
       trims our own street/palms to that corridor so the real Wilshire continues beyond it
    4. removes the procedural city inside the tiles' footprint (kept beyond it, out to the mountain cyclorama)
    5. saves the file
"""
import bpy
import bmesh
import json
import os
import math
import statistics
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, n=1, cast=float, default=None):
    if name not in argv:
        return default
    i = argv.index(name)
    vals = [cast(v) for v in argv[i + 1:i + 1 + n]]
    return vals[0] if n == 1 else vals


OURS = ("MERIDIAN_WILSHIRE", "BACKGROUND", "Cameras", "Lights", "ASSET_LIBRARY", "PLANTS_palm", "PLANTS_olive")


def find_tiles():
    name = arg("--collection", cast=str)
    if name:
        col = bpy.data.collections.get(name)
        return [o for o in col.all_objects if o.type == "MESH"] if col else []
    sel = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if sel:
        return sel
    ours = set()
    for cname in OURS:
        c = bpy.data.collections.get(cname)
        if c:
            ours |= set(c.all_objects)
    tiles = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o in ours or ("level" in o.keys() and o["level"] != "GOOGLE_TILES"):
            continue
        tiles.append(o)                       # anything that is not part of our build = imported tiles
    return tiles


def bvh_of(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    trees = []
    for o in objs:
        bm = bmesh.new()
        bm.from_object(o, dg)
        bm.transform(o.matrix_world)
        trees.append(BVHTree.FromBMesh(bm))
        bm.free()
    return trees


def ground_height(trees, pts):
    hits = []
    for (x, y) in pts:
        best = None
        for t in trees:
            loc, _n, _i, _d = t.ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1)), 10000.0)
            if loc is not None:
                best = loc.z if best is None else max(best, loc.z)
        if best is not None:
            hits.append(best)
    return statistics.median(hits) if hits else None


def clear_faces(objs, rects, zmin=-5.0):
    removed = 0
    for o in objs:
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        mw = o.matrix_world
        kill = []
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            if c.z > zmin and any(x0 < c.x < x1 and y0 < c.y < y1 for (x0, y0, x1, y1) in rects):
                kill.append(f)
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bm.to_mesh(me)
            removed += len(kill)
        bm.free()
    return removed


def main():
    tiles = find_tiles()
    if not tiles:
        print("[tiles] no tile objects found. Import Google 3D Tiles with Blosm first (see docstring).")
        return
    print(f"[tiles] {len(tiles)} tile objects")
    root = bpy.data.objects.get("GOOGLE_TILES_ROOT") or bpy.data.objects.new("GOOGLE_TILES_ROOT", None)
    if root.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(root)
    for o in tiles:
        if o.parent is None:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
    rot = arg("--rotate", default=0.0)
    off = arg("--offset", n=2, default=[0.0, 0.0])
    root.rotation_euler.z = math.radians(rot)           # absolute values: re-running with new numbers is safe
    root.location = (off[0], off[1], 0.0)
    bpy.context.view_layer.update()

    pb = SPEC["site"]["parcel_bounds"]
    margin = arg("--margin", default=12.0)
    x0, x1 = pb["x"][0] - margin, pb["x"][1] + margin
    y0, y1 = pb["y"][0] - margin, pb["y"][1] + margin
    ring = [(x0 - 15, (y0 + y1) / 2), (x1 + 15, (y0 + y1) / 2), ((x0 + x1) / 2, y1 + 15),
            (x0 - 15, y1 + 15), (x1 + 15, y1 + 15), (x0 - 25, y0), (x1 + 25, y0)]
    trees = bvh_of(tiles)
    gz = ground_height(trees, ring)
    if gz is not None:
        root.location.z -= gz
        bpy.context.view_layer.update()
        print(f"[tiles] real ground at {gz:.1f} m -> moved to 0")
    else:
        print("[tiles] could not find ground under the probe points - check --offset/--rotate")

    if "--preview" in argv:
        if bpy.data.filepath:
            bpy.ops.wm.save_mainfile()
        print("[tiles] preview only: aligned, nothing deleted. Check in top view, then run again without --preview")
        return
    if root.get("cleared"):
        print("[tiles] faces were already cleared in an earlier run; re-import the tiles to change the alignment")
        return
    yc = SPEC["site"]["road_centerline_y"]
    half = SPEC["site"]["wilshire_road_width"] / 2 + SPEC["site"]["sidewalk_width"] + 3
    sc = arg("--street-clear", default=180.0)
    rects = [(x0, y0, x1, y1), (-sc, yc - half, sc, y0 + 0.01)]
    n = clear_faces(tiles, rects)
    root["cleared"] = True
    print(f"[tiles] cleared {n} faces over the plot and the modelled street")
    # our own modelled street (road, sidewalks, palms) only where the tiles were cleared; the real street beyond
    ours = [o for o in bpy.data.objects if o.type == "MESH" and o.get("level") == "SITE"
            and o.get("part") in ("road", "lane_paint", "median", "sidewalk", "palm_trunks", "palm_fronds",
                                  "palm_skirts")]
    clear_faces(ours, [(-1e5, -1e5, -sc, 1e5), (sc, -1e5, 1e5, 1e5)], zmin=-1e5)
    for o in list(bpy.data.objects):
        if o.type == "EMPTY" and "_palm_model_" in o.name and abs(o.location.x) > sc:
            bpy.data.objects.remove(o, do_unlink=True)

    if "--keep-carpet" not in argv:
        # procedural city only OUTSIDE the tiles' footprint, so the city continues to the mountain backdrop
        pts = [o.matrix_world @ Vector(c) for o in tiles for c in o.bound_box]
        fx0, fx1 = min(p.x for p in pts) + 20, max(p.x for p in pts) - 20
        fy0, fy1 = min(p.y for p in pts) + 20, max(p.y for p in pts) - 20
        carpet = [o for o in bpy.data.objects if o.name in ("BG_city_blocks", "BG_city_trees", "BG_city_trunks",
                                                              "BG_city_roads")]
        k = clear_faces(carpet, [(fx0, fy0, fx1, fy1)], zmin=-1e5)
        print(f"[tiles] procedural city removed inside the tiles' footprint "
              f"({fx1 - fx0:.0f} x {fy1 - fy0:.0f} m, {k} faces), kept beyond it")
    for o in tiles:
        o["level"] = "GOOGLE_TILES"
    if bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
        print(f"[tiles] saved {bpy.data.filepath}")


main()
