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


def flatten_materials_for_gltf():
    """glTF can't carry procedural node colours (noise/ramps/mix shaders), which export as white. On this
    in-memory copy (the .blend is not saved) each material is reduced to its Principled BSDF wired straight
    to the output, with the spec palette colour as a flat Base Color. Scanned image textures are kept."""
    recipes = materials_lib.recipes(SPEC.get("palette", {}))
    n = 0
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        out = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out is None:
            continue
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        bc = bsdf.inputs["Base Color"]
        src = bc.links[0].from_node if bc.is_linked else None
        if src is not None and src.type != "TEX_IMAGE":
            args = recipes.get(m.get("spec_key", ""), (None, ()))[1]
            hexcol = args[0] if args and isinstance(args[0], str) else None
            for l in list(bc.links):
                nt.links.remove(l)
            if hexcol:
                bc.default_value = materials_lib.rgba(hexcol)
            n += 1
        for name in ("Normal", "Roughness"):              # procedural bumps / roughness maps don't export
            sock = bsdf.inputs.get(name)
            if sock is not None and sock.is_linked and sock.links[0].from_node.type != "TEX_IMAGE" \
                    and sock.links[0].from_node.type != "NORMAL_MAP":
                for l in list(sock.links):
                    nt.links.remove(l)
    print(f"[export] flattened {n} procedural materials to palette colours")


flatten_materials_for_gltf()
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
