"""
asset_swap.py - replaces the procedural palms and olives with REAL downloaded 3D models, automatically.

Drop any model file into one of these folders (one model per folder is enough; if there are several, they are
mixed for variety):

    assets/models/palm/     Washingtonia / Mexican fan palm  (street palms along Wilshire)
    assets/models/olive/    olive tree, multi-stem            (forecourt planters, L3 deck, terraces, roof)

Accepted formats: .glb  .gltf  .fbx  .obj  .blend (every mesh object in the .blend is used)

Where to get them for free (see docs/04_ASSET_LIBRARY.md for licences):
    * blender/fetch_assets.py tries Poly Haven first (CC0) and drops matches here automatically
    * Fab.com (Quixel Megascans / Megaplants, free since Nov 2026): search "Mexican fan palm", "olive tree"
    * BlenderKit (free tier, inside Blender), Sketchfab (filter: Downloadable + CC licence)

build_all.py runs this after building. Each recorded plant position (build_tower.VEG_POINTS) gets a
collection instance of the model, scaled to the planned height and randomly rotated, and the procedural
stand-ins of that kind are removed. Instances cost almost no memory, but the model itself must fit in RAM/VRAM:
models above POLY_BUDGET are simplified once and cached in assets/models/_lod/ (see _import_budgeted).

Run alone on a built file:   blender -b blender/out/meridian_detailed.blend -P blender/asset_swap.py
"""
import bpy
import glob
import json
import math
import os
import random
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODEL_DIR = os.path.join(ROOT, "assets", "models")
KINDS = {"palm": ("palm_trunks", "palm_fronds", "palm_skirts"), "olive": ("olive_trunks", "olive_crowns"),
         "street_tree": ()}   # street trees near the tower: build_background.py leaves them out when a model exists
EXTS = (".glb", ".gltf", ".fbx", ".obj", ".blend")


def _import(path):
    """Import one model file; return the new mesh objects."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        for ob in dst.objects:
            if ob is not None:
                bpy.context.scene.collection.objects.link(ob)
    new = [o for o in bpy.data.objects if o not in before]
    keep = []
    for o in new:                    # a model file saved from a default scene also holds its camera and light:
        if o.type in ("CAMERA", "LIGHT", "LIGHT_PROBE", "SPEAKER"):   # they must not be copied into every unit
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            keep.append(o)
    return keep


# Polygon budget per model. Scanned models can be huge (Poly Haven's jacaranda is 3.9 M polygons, its island trees
# 1-1.6 M), which costs gigabytes of RAM/VRAM at render time and crashed an 8-16 GB PC ("Calloc returns null").
# Heavier models are reduced with a Decimate (collapse) once; the result is cached in assets/models/_lod/ so later
# builds load it directly. Set MERIDIAN_POLY_BUDGET=0 to keep full detail.
POLY_BUDGET = {"palm": 350_000, "olive": 350_000, "street_tree": 300_000}
FURN_POLY_BUDGET = 150_000
LOD_DIR = os.path.join(MODEL_DIR, "_lod")


def _faces(objs):
    return sum(len(o.data.polygons) for o in objs if o.type == "MESH")


def _import_budgeted(path, budget):
    """_import, but with the model reduced to at most `budget` polygons (cached)."""
    if os.environ.get("MERIDIAN_POLY_BUDGET") == "0" or not budget:
        return _import(path)
    st = os.stat(path)
    rel = os.path.relpath(path, MODEL_DIR).replace(os.sep, "__")
    cache = os.path.join(LOD_DIR, f"{os.path.splitext(rel)[0]}__{budget}__{int(st.st_mtime)}_{st.st_size}.blend")
    if os.path.isfile(cache):
        return _import(cache)
    new = _import(path)
    meshes = [o for o in new if o.type == "MESH"]
    total = _faces(meshes)
    if total <= budget:
        return new
    ratio = budget / total
    print(f"[asset_swap] simplifying {os.path.basename(path)}: {total:,} -> ~{budget:,} polygons "
          f"(one-off, cached in assets/models/_lod)")
    seen = set()
    for o in meshes:
        if o.data.name in seen or len(o.data.polygons) < 2000:
            continue
        seen.add(o.data.name)
        if o.data.users > 1:
            o.data = o.data.copy()
        m = o.modifiers.new("lod", "DECIMATE")
        m.ratio = ratio
        m.use_collapse_triangulate = False
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)
    print(f"[asset_swap]   now {_faces(meshes):,} polygons")
    os.makedirs(LOD_DIR, exist_ok=True)
    for old in glob.glob(os.path.join(LOD_DIR, f"{os.path.splitext(rel)[0]}__*.blend")):
        os.remove(old)
    bpy.data.libraries.write(cache, set(new), path_remap="ABSOLUTE", compress=True)
    return new


def _model_collection(kind, path, idx):
    """Import a model into its own (scene-excluded) collection, base centred on the origin. Returns
    (collection, height in model units)."""
    new = _import_budgeted(path, POLY_BUDGET.get(kind, FURN_POLY_BUDGET))
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        return None, 0.0
    col = bpy.data.collections.new(f"ASSET_{kind}_{idx}")
    lib = bpy.data.collections.get("ASSET_LIBRARY") or bpy.data.collections.new("ASSET_LIBRARY")
    if lib.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(lib)
    lib.children.link(col)
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    col.instance_offset = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
    col["source_file"] = os.path.relpath(path, ROOT)
    return col, max(hi.z - lo.z, 1e-3)


def swap(kinds=None):
    sc = bpy.context.scene
    points = json.loads(sc.get("veg_points", "[]")) + json.loads(sc.get("street_tree_points", "[]"))
    if not points:
        print("[asset_swap] no recorded plant positions (build with build_tower.py first)")
        return 0
    total = 0
    for kind, parts in KINDS.items():
        if kinds and kind not in kinds:
            continue
        files = sorted(f for f in glob.glob(os.path.join(MODEL_DIR, kind, "**", "*.*"), recursive=True)
                       if f.lower().endswith(EXTS))
        if not files:
            continue
        models = []
        for i, f in enumerate(files[:4]):
            col, h = _model_collection(kind, f, i)
            if col is not None:
                models.append((col, h))
        if not models:
            print(f"[asset_swap] {kind}: no meshes found in {files}")
            continue
        holder = bpy.data.collections.get(f"PLANTS_{kind}") or bpy.data.collections.new(f"PLANTS_{kind}")
        if holder.name not in sc.collection.children:
            sc.collection.children.link(holder)
        rnd = random.Random(4242)
        n = 0
        for (k, level, x, y, z, height) in points:
            if k != kind:
                continue
            col, h = models[n % len(models)]
            e = bpy.data.objects.new(f"{level}__{kind}_model_{n:03d}", None)
            e.instance_type = "COLLECTION"
            e.instance_collection = col
            e.location = (x, y, z)
            e.rotation_euler = (0, 0, rnd.uniform(0, 2 * math.pi))
            e.scale = (height / h,) * 3
            e["level"] = level
            holder.objects.link(e)
            n += 1
        # remove the procedural stand-ins of this kind
        removed = 0
        for ob in list(bpy.data.objects):
            if ob.type == "MESH" and ob.get("part") in parts:
                bpy.data.objects.remove(ob, do_unlink=True)
                removed += 1
        lib = bpy.data.collections.get("ASSET_LIBRARY")
        if lib is not None:
            bpy.context.view_layer.layer_collection.children[lib.name].exclude = True
        print(f"[asset_swap] {kind}: {n} instances of {[c.get('source_file') for c, _ in models]}, "
              f"{removed} procedural objects removed")
        total += n
    return total


# ----------------------------------------------------------------------------- furniture
# Placeholders built by build_interiors.py carry ob["swap"] = <kind>. A model found in assets/models/furniture/<kind>/
# (any format above; blender/fetch_assets.py downloads the free Poly Haven ones) replaces every placeholder of that
# kind: same position and facing (models face -Y, like the placeholders), real-world scale. Placeholders inside the
# instanced unit collections are replaced inside those collections, so all 76 unit copies pick up the model.
# Material slots whose name contains a key below are re-pointed at the project's material, so the model matches the
# palette of the gallery images (e.g. black leather -> cognac).
FURN_DIR = os.path.join(MODEL_DIR, "furniture")
# extra turn (radians) for models whose front is not -Y (checked in test renders)
FURN_ROTATE = {"lounge_chair_ottoman": math.pi,
               "sofa_curved": math.pi}   # curved placeholders face the centre of their arc (+Y), models face -Y
# kinds whose model is scaled (uniformly) so its width matches the placeholder's: sizes that the plan fixes
FIT_WIDTH = {"sofa", "sofa_sectional", "coffee_table_block", "desk", "bench", "decor_bowl"}   # not "bed": it includes nightstands
# kinds scaled (uniformly) so the model's height matches the placeholder's; MAX_WIDTH then squeezes a too-wide
# crown horizontally (plants only: a 2.4 m wide tree would grow through the window wall)
FIT_HEIGHT = {"olive_pot", "decor_vase"}
MAX_WIDTH = {"olive_pot": 1.3}       # x the placeholder's own crown width (min 1.5 m): big lobby trees stay big
FURN_MATERIALS = {
    "lounge_chair": {"pillow": "cognac_leather"},
    "olive_pot": {"pot": "terracotta_pot"},                         # BlenderKit "Ficus tree": grey pot -> terracotta
    "dining_chair_cane": {"mat_50009": "walnut_millwork"},          # black-stained frame -> walnut (Gemini UA-01)
    "sofa_curved": {"material.001": "oatmeal_boucle"},              # stark white -> oatmeal boucle
    "bed": {"black blanket": "bedding_ivory", "black pillow": "oatmeal_linen",   # Floss bed: black bedding and
            "fabric 134": "oatmeal_linen"},                                     # grey frame -> ivory / oatmeal (UA-03)
    "pendant_globe": {"glass": "lamp_shade_glow", "globe": "lamp_shade_glow"},
}


def swap_furniture():
    placeholders = {}
    for ob in bpy.data.objects:
        k = ob.get("swap")
        if k:
            placeholders.setdefault(k, []).append(ob)
    total = 0
    for kind, obs in sorted(placeholders.items()):
        files = sorted(f for f in glob.glob(os.path.join(FURN_DIR, kind, "**", "*.*"), recursive=True)
                       if f.lower().endswith(EXTS))
        if not files:
            continue
        col, h = _model_collection(f"furn_{kind}", files[0], 0)
        if col is None:
            print(f"[asset_swap] furniture {kind}: no meshes in {files[0]}")
            continue
        for o in col.all_objects:
            if o.type != "MESH":
                continue
            for slot in o.material_slots:
                for key, mat in FURN_MATERIALS.get(kind, {}).items():
                    if slot.material and key in slot.material.name.lower() and ("M_" + mat) in bpy.data.materials:
                        slot.material = bpy.data.materials["M_" + mat]
        pts = [o.matrix_world @ Vector(c) for o in col.all_objects if o.type == "MESH" for c in o.bound_box]
        mw = max(max(p.x for p in pts) - min(p.x for p in pts), 1e-3)
        md = max(max(p.y for p in pts) - min(p.y for p in pts), 1e-3)
        for ob in obs:
            e = bpy.data.objects.new(ob.name.replace("FURN_", "MODEL_").replace("LIGHT_", "MODEL_"), None)
            e.instance_type = "COLLECTION"
            e.instance_collection = col
            e.matrix_world = ob.matrix_world.copy()
            f = 1.0
            if kind in FIT_WIDTH and "swap_dims" in ob:
                f = min(max(float(ob["swap_dims"][0]) / mw, 0.85), 1.15)   # fit the plan, but never distort a model
                e.scale = (e.scale[0] * f, e.scale[1] * f, e.scale[2] * f)
            if kind in FIT_HEIGHT and "swap_dims" in ob:
                f = min(max(float(ob["swap_dims"][2]) / h, 0.6), 2.0)
                e.scale = (e.scale[0] * f, e.scale[1] * f, e.scale[2] * f)
            lim = max(1.5, MAX_WIDTH.get(kind, 0) * float(ob["swap_dims"][0])) if "swap_dims" in ob else 1.5
            if kind in MAX_WIDTH and max(mw, md) * f > lim:
                q = lim / (max(mw, md) * f)
                e.scale = (e.scale[0] * q, e.scale[1] * q, e.scale[2])
            if ob.get("swap_anchor") == "back":          # placeholder origin = its back edge (bed head at the wall)
                e.location -= ob.matrix_world.to_3x3().normalized() @ Vector((0.0, md * f / 2, 0.0))
            if kind in FURN_ROTATE:
                e.rotation_euler.z += FURN_ROTATE[kind]
            if "swap_top" in ob:                         # hanging fixture: keep its top at the ceiling point
                e.location.z += float(ob["swap_top"]) - h
            for c in ob.users_collection:
                c.objects.link(e)
            bpy.data.objects.remove(ob, do_unlink=True)
            total += 1
        print(f"[asset_swap] furniture {kind}: {len(obs)} placeholders -> {col.get('source_file')}")
    lib = bpy.data.collections.get("ASSET_LIBRARY")
    if lib is not None and lib.name in bpy.context.view_layer.layer_collection.children:
        bpy.context.view_layer.layer_collection.children[lib.name].exclude = True
    return total


if __name__ == "__main__":
    swap()
    swap_furniture()
    if bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
