"""
export_twinmotion.py - hands the model to Twinmotion (or D5 Render / Lumion / Enscape / Unreal) as FBX files,
split so each part can be shown, hidden or replaced on its own.

    blender -b blender/out/meridian_detailed.blend -P blender/export_twinmotion.py
    blender -b blender/out/meridian_google.blend   -P blender/export_twinmotion.py -- --with-city

Writes export/twinmotion/:
    01_building_site.fbx   tower, podium, crown, pool deck, street, planters, palms/olives (or real plant models)
    02_interiors.fbx       furnished Unit A/B on every typical floor, lobby, gym, sky lounge, penthouse
    03_city_context.fbx    (--with-city) procedural city carpet, or the cleared Google tiles if present
    cameras.csv            every camera's position / target / lens (for setting up the same views)
    MATERIALS.md           each material name -> what to apply from the Twinmotion library (see docs/07)

Materials keep their names (M_travertine_podium, M_glass_bronze_lowe, ...) and their palette colours, so in
Twinmotion you can select one material and replace it everywhere it is used. Units are metres; Twinmotion
reads the FBX scale automatically ("FBX units scale" is applied). Z-up is converted by the exporter.
"""
import bpy
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import materials_lib  # noqa: E402

SPEC = json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(ROOT, "export", "twinmotion")


def in_collection_tree(ob, name):
    col = bpy.data.collections.get(name)
    return col is not None and ob.name in col.all_objects


def group_of(ob):
    lvl = ob.get("level", "")
    if lvl == "BACKGROUND":
        return "city" if ob.name.startswith("BG_city") else None       # cyclorama/ground: renders only
    if lvl == "GOOGLE_TILES":
        return "city"
    if in_collection_tree(ob, "Interiors") or ob.name.startswith("INST_"):
        return "interiors"
    if ob.type in ("MESH", "EMPTY") and (lvl or ob.name.startswith(("PLANTS_", "L"))):
        return "building"
    return None


def export(group, filename):
    bpy.ops.object.select_all(action="DESELECT")
    n = 0
    for ob in bpy.data.objects:
        if ob.type not in ("MESH", "EMPTY") or ob.hide_render:
            continue
        if group_of(ob) == group:
            ob.hide_select = False               # background objects are locked against selection
            ob.select_set(True)
            n += 1
    if not n:
        print(f"[twinmotion] {filename}: nothing to export")
        return
    path = os.path.join(OUT, filename)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH", "EMPTY"},
                             apply_scale_options="FBX_SCALE_ALL", use_mesh_modifiers=True,
                             mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False,
                             axis_forward="-Z", axis_up="Y")
    print(f"[twinmotion] {filename}: {n} objects ({os.path.getsize(path) / 1e6:.1f} MB)")


def write_cameras():
    with open(os.path.join(OUT, "cameras.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["camera", "x_m", "y_m", "z_m", "heading_deg_from_north", "pitch_deg", "lens_mm",
                    "reference_image"])
        for ob in sorted((o for o in bpy.data.objects if o.type == "CAMERA"), key=lambda o: o.name):
            fwd = ob.matrix_world.to_3x3() @ __import__("mathutils").Vector((0, 0, -1))
            heading = math.degrees(math.atan2(fwd.x, fwd.y)) % 360
            pitch = math.degrees(math.asin(max(-1, min(1, fwd.z))))
            loc = ob.matrix_world.translation
            w.writerow([ob.name, round(loc.x, 2), round(loc.y, 2), round(loc.z, 2), round(heading, 1),
                        round(pitch, 1), round(ob.data.lens, 1), ob.get("reference_image", "")])


TM_LIBRARY = {   # material key -> what to drag on in Twinmotion (Library > Materials); D5/Lumion have equivalents
    "glass_bronze_lowe": "Glass > tinted/reflective glass, colour bronze #6D5A42, reflectivity high",
    "clear_rail_glass": "Glass > clear glass",
    "champagne_aluminium": "Metal > brushed/anodised aluminium, tint champagne #BFA77E",
    "dark_bronze_metal": "Metal > painted/anodised metal, dark bronze #3A3029",
    "brushed_brass": "Metal > brushed brass/gold",
    "travertine_podium": "Stone > travertine (vein-cut, honed), colour #CCBDAA",
    "deck_pavers": "Stone > travertine / limestone pavers",
    "white_oak_floor": "Wood > oak planks, light natural",
    "oak_herringbone": "Wood > oak herringbone",
    "walnut_millwork": "Wood > walnut veneer",
    "white_oak_furniture": "Wood > light oak",
    "calacatta_marble": "Stone > white marble (Calacatta, gold-grey veins)",
    "terrazzo_cream": "Stone > terrazzo, cream",
    "warm_plaster_walls": "Plaster > smooth plaster / limewash, warm white #E4DDD2",
    "oatmeal_boucle": "Fabric > boucle / wool, oatmeal",
    "oatmeal_linen": "Fabric > linen, oatmeal",
    "travertine_veincut": "Stone > travertine (vein-cut, honed)",
    "sheer_linen": "Fabric > sheer curtain (translucent)",
    "jute_rug": "Fabric > jute / sisal rug",
    "cognac_leather": "Leather > aniline leather, cognac",
    "limestone_porcelain": "Tiles > large-format limestone-look porcelain",
    "pool_water": "Water > pool water",
    "pool_tile": "Tiles > small mosaic, aqua",
    "asphalt": "Ground > asphalt", "concrete_sidewalk": "Ground > concrete pavement",
    "lawn_planting": "Vegetation > grass (or use the Grass tool / scatter)",
    "palm_crown": "Replace the palm objects with Library > Vegetation > palm trees (Washingtonia)",
    "olive_crown": "Replace the olive objects with Library > Vegetation > olive tree",
    "palm_trunk": "(goes with the palms - replace the whole tree)", "palm_skirt": "(goes with the palms)",
    "appliance_steel": "Metal > brushed stainless steel", "mirror": "Glass > mirror",
    "black_glass": "Glass > black glass / glossy black", "bedding_ivory": "Fabric > cotton, ivory",
    "canopy_soffit_wood": "Wood > walnut or teak slats, satin", "ceiling_white": "Paint > matte white",
    "core_concrete": "Concrete > smooth cast concrete", "fire": "keep (emissive) or use Library > Fire",
    "lamp_shade_glow": "keep (emissive) - or Light > lamp from the library", "led_warm": "keep (emissive, 2700 K strip)",
    "lane_paint": "Paint > road marking white", "matte_white_lacquer": "Paint > satin white lacquer",
    "olive_velvet": "Fabric > velvet, olive green", "onyx_backlit": "Stone > onyx (honey), add a light behind it",
    "rubber_floor": "Floor > rubber gym flooring, black", "stone_resin_white": "Plastic > white solid-surface / Corian",
    "teak": "Wood > teak, weathered outdoor", "terracotta_linen": "Fabric > linen, terracotta",
    "travertine_furniture": "Stone > travertine, honed", "warm_white_slab": "Concrete > painted white concrete",
    "white_ceramic": "Ceramic > glossy white sanitaryware",
    "city_blocks": "keep (distant context - hide this file if you use Google tiles)",
    "city_roads": "keep (distant context)", "city_trees": "keep (distant context)", "city_trunks": "keep (distant context)",
    "ground_far": "Ground > dry grass / earth (distant)", "cyclorama": "not exported - use Twinmotion's sky / HDRI",
    # interiors matched to the AI-finished gallery images (web/gallery/)
    "rattan_cane": "Fabric > rattan / wicker weave, natural #C6A06C", "terracotta_pot": "Ceramic > terracotta, unglazed",
    "piano_mahogany": "Wood > mahogany, high gloss lacquer", "paper_shade_glow": "keep (emissive - paper lantern; or Light > area light behind white fabric)",
    "bottle_amber": "Glass > coloured glass, amber", "bottle_clear": "Glass > clear glass",
    "agave_leaf": "Vegetation > swap for a library agave / succulent", "towel_white": "Fabric > cotton terry, white",
    "books_mixed": "keep (or Library > Objects > books)", "art_rust": "Paint > matte, rust #A65A3A",
    "art_ochre": "Paint > matte, ochre #C99A5B", "art_cream": "Paint > matte, cream #EADFCC",
    "onyx_soft": "Stone > onyx (honey), add a dim area light behind it", "screen_white": "keep (emissive screen)",
}


def write_materials():
    used = sorted({m.name for o in bpy.data.objects if o.type == "MESH" for m in o.data.materials if m})
    with open(os.path.join(OUT, "MATERIALS.md"), "w", encoding="utf-8") as f:
        f.write("# Material map for Twinmotion / D5 / Lumion\n\nSelect the material in the scene, then drag the "
                "library material onto it: every object that uses it updates.\n\n| Material in the FBX | Use from the library |\n|---|---|\n")
        for name in used:
            key = name[2:] if name.startswith("M_") else name
            f.write(f"| `{name}` | {TM_LIBRARY.get(key, 'keep, or pick a close library match')} |\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    materials_lib.flatten_for_export(SPEC)       # in memory only: the .blend is not saved
    export("building", "01_building_site.fbx")
    export("interiors", "02_interiors.fbx")
    if "--with-city" in argv:
        export("city", "03_city_context.fbx")
    write_cameras()
    write_materials()
    print(f"[twinmotion] done -> {OUT}")


main()
