"""
build_all.py - one command that builds the complete, detailed Meridian Wilshire scene.

    blender -b -P blender/build_all.py
    blender -b -P blender/build_all.py -- --dusk --out blender/out/meridian_dusk.blend
    blender -b -P blender/build_all.py -- --fast          (no interiors instancing / no city carpet: quick test)

Order:
  1. build_tower.build()       shell, podium, site, neighbours, sun + sky, cameras      (spec/building_spec.json)
  2. build_interiors.build()   furnished Unit A / Unit B, lobby, fitness, sky lounge, penthouse,
                               instanced onto every typical floor, REF_ cameras with the reference images
  3. build_background.build()  city carpet + ground + 360 cyclorama from your own reference skylines
  3b. asset_swap.swap()       real plant models from assets/models/palm|olive replace the procedural ones
  4. exterior reference cameras: each spec camera gets its reference image as a camera background so
     you can compare 1:1 (Numpad 0 in the viewport; the overlay is 50 % opacity)
  5. saves blender/out/meridian_detailed.blend (packed paths are relative, so the folder can be moved)

Then:   blender -b blender/out/meridian_detailed.blend -P blender/render_views.py
        blender -b blender/out/meridian_detailed.blend -P blender/export_web.py
"""
import bpy
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_tower        # noqa: E402
import build_interiors    # noqa: E402
import build_background   # noqa: E402
import asset_swap         # noqa: E402


def attach_exterior_references():
    ref_root = os.path.join(ROOT, "reference_images")
    n = 0
    for name, c in build_tower.SPEC["cameras"].items():
        ob = bpy.data.objects.get("CAM_" + name)
        rel = c.get("reference_image")
        if ob is None or not rel:
            continue
        pth = os.path.join(ref_root, rel)
        if not os.path.exists(pth):
            continue
        cd = ob.data
        cd.show_background_images = True
        bgi = cd.background_images.new()
        bgi.image = bpy.data.images.load(pth, check_existing=True)
        bgi.alpha = 0.5
        bgi.display_depth = "FRONT"
        bgi.frame_method = "CROP"
        ob["reference_image"] = rel
        n += 1
    print(f"[build_all] {n} exterior cameras carry their reference image")


def main():
    t0 = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = build_tower.parse_args(argv)
    fast = "--fast" in argv
    if not fast:
        args["context"] = False      # the background city carpet replaces the simple neighbour boxes
    if "--out" not in argv:
        args["out"] = os.path.join(HERE, "out", "meridian_detailed.blend")
    build_tower.build(args, reset=True)
    build_interiors.build(instance=not fast)
    build_background.build(city=not fast)
    asset_swap.swap()             # real palm / olive models from assets/models/, if you downloaded any
    asset_swap.swap_furniture()   # real furniture models from assets/models/furniture/, if downloaded
    attach_exterior_references()
    sc = bpy.context.scene
    sc["meridian_build"] = {"fast": fast, "dusk": args["dusk"], "seconds": round(time.time() - t0, 1)}
    out = os.path.abspath(args["out"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, relative_remap=True)
    nobj = len(bpy.data.objects)
    nfaces = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"[build_all] {nobj} objects, {nfaces:,} faces (instances not counted), "
          f"{time.time() - t0:.1f} s -> {out}")


if __name__ == "__main__":
    main()
