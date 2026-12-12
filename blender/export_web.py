"""
export_web.py - export the building for the interactive website (three.js viewer in /web).

    blender -b blender/out/meridian_detailed.blend -P blender/export_web.py
    (add  -- --no-draco  to skip Draco compression, -- --with-context to include neighbours)

Writes:
    web/models/meridian.glb      building + site, one node per "<LEVEL>__<part>", Draco-compressed
    web/building_meta.json       floor elevations, heights, programme text, unit data (from the spec)

For the best web performance, after export run (needs Node.js, see docs/04):
    npx @gltf-transform/cli optimize web/models/meridian.glb web/models/meridian.glb --compress draco --texture-compress webp --texture-size 2048
"""
import bpy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

sys.path.insert(0, HERE)
import materials_lib  # noqa: E402


materials_lib.flatten_for_export(SPEC)
models = os.path.join(ROOT, "web", "models")
os.makedirs(models, exist_ok=True)

# select everything except cameras/lights/paths and (optionally) the context massing
bpy.ops.object.select_all(action="DESELECT")
for ob in bpy.data.objects:
    if ob.type != "MESH":
        continue
    lvl = ob.get("level", "")
    if lvl == "CONTEXT" and "--with-context" not in argv:
        continue
    if lvl == "BACKGROUND":
        continue                     # city carpet + cyclorama are for renders; the viewer has its own backdrop
    if ob.name.startswith("SITE__ground"):
        continue                     # the viewer draws its own ground
    ob.select_set(True)

kwargs = dict(filepath=os.path.join(models, "meridian.glb"), export_format="GLB",
              use_selection=True, export_apply=True, export_extras=True,
              export_cameras=False, export_lights=False, export_yup=True)
if "--no-draco" not in argv:
    kwargs.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
try:
    bpy.ops.export_scene.gltf(**kwargs)
except TypeError as e:               # option names differ slightly between Blender versions
    print("[export] retrying without optional args:", e)
    for k in ("export_draco_mesh_compression_enable", "export_draco_mesh_compression_level", "export_extras"):
        kwargs.pop(k, None)
    bpy.ops.export_scene.gltf(**kwargs)

z, floors = 0.0, []
for f in SPEC["floors"]:
    floors.append({"level": f["level"], "elevation": round(z, 3), "height": f["height"],
                   "plate": f["plate"], "type": f["type"], "program": f["program"]})
    z += f["height"]
meta = {"project": SPEC["project"], "floors": floors, "roof": round(z, 3),
        "crown_height": SPEC["crown"]["height"], "units": SPEC["units"],
        "podium": SPEC["podium"], "panorama_nodes": SPEC["panorama_nodes"]}
json.dump(meta, open(os.path.join(ROOT, "web", "building_meta.json"), "w"), indent=2)
print("[export] web/models/meridian.glb + web/building_meta.json written")
