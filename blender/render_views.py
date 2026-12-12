"""
render_views.py - batch renderer for stills, 360-degree panoramas and flythrough animations.

Run against the .blend produced by build_tower.py (or your detailed version of it):

  Stills of every CAM_* listed in the spec:
    blender -b blender/out/meridian_massing.blend -P blender/render_views.py -- stills
  360 equirectangular panoramas for the web tour (one per spec "panorama_nodes" entry):
    blender -b blender/out/meridian_massing.blend -P blender/render_views.py -- panos
  Orbit / entry-walk animation frames (encode with ffmpeg, see docs/04):
    blender -b blender/out/meridian_massing.blend -P blender/render_views.py -- anim CAM_orbit
Extra flags:
    --samples N      Cycles samples (default 256 stills, 512 panos, 128 anim)
    --pct N          resolution percentage (default 100)
    --only id1,id2   restrict panos/stills to these ids
    --cpu            force CPU rendering
"""
import bpy
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["stills"]
MODE = argv[0] if argv else "stills"


def flag(name, default=None, cast=str):
    if name in argv:
        return cast(argv[argv.index(name) + 1])
    return default


ONLY = set(flag("--only", "", str).split(",")) - {""}
PCT = flag("--pct", 100, int)


def setup_cycles(samples):
    import addon_utils
    addon_utils.enable("cycles", default_set=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_percentage = PCT
    if "--cpu" in argv:
        sc.cycles.device = "CPU"
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices:
                    d.use = True
                sc.cycles.device = "GPU"
                print(f"[render] using {backend}: {[d.name for d in gpus]}")
                return
        except TypeError:
            continue
    sc.cycles.device = "CPU"
    print("[render] no GPU backend found - CPU rendering")


def level_z(level):
    z = 0.0
    for f in SPEC["floors"]:
        if f["level"] == level:
            return z
        z += f["height"]
    raise KeyError(level)


def out_dir(*parts):
    p = os.path.join(ROOT, *parts)
    os.makedirs(p, exist_ok=True)
    return p


def render_stills():
    setup_cycles(flag("--samples", 256, int))
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.image_settings.file_format = "PNG"
    d = out_dir("renders", "stills")
    for name in SPEC["cameras"]:
        if ONLY and name not in ONLY:
            continue
        cam = bpy.data.objects.get("CAM_" + name)
        if cam is None:
            continue
        sc.camera = cam
        sc.render.filepath = os.path.join(d, name + ".png")
        print(f"[still] {name}")
        bpy.ops.render.render(write_still=True)


def render_panos():
    setup_cycles(flag("--samples", 512, int))
    sc = bpy.context.scene
    camd = bpy.data.cameras.new("CAM_pano")
    camd.type = "PANO"
    camd.panorama_type = "EQUIRECTANGULAR"
    camd.clip_start = 0.05
    camd.clip_end = 5000
    cam = bpy.data.objects.new("CAM_pano", camd)
    sc.collection.objects.link(cam)
    cam.rotation_euler = (math.radians(90), 0, 0)     # horizon level, facing +Y (north) at pano centre
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 8192, 4096   # 8K equirect; use --pct 50 for drafts
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90
    d = out_dir("web", "panos")
    manifest = []
    for node in SPEC["panorama_nodes"]:
        if ONLY and node["id"] not in ONLY:
            continue
        z = level_z(node["level"]) + 0.17 + node.get("eye", 1.6)
        cam.location = (node["xy"][0], node["xy"][1], z)
        sc.render.filepath = os.path.join(d, node["id"] + ".jpg")
        print(f"[pano] {node['id']} @ {tuple(round(v, 2) for v in cam.location)}")
        bpy.ops.render.render(write_still=True)
        manifest.append({"id": node["id"], "level": node["level"], "file": f"panos/{node['id']}.jpg"})
    json.dump(manifest, open(os.path.join(d, "manifest.json"), "w"), indent=2)


def render_anim():
    cam_name = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else "CAM_orbit"
    setup_cycles(flag("--samples", 128, int))
    sc = bpy.context.scene
    sc.camera = bpy.data.objects[cam_name]
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.image_settings.file_format = "PNG"
    if cam_name == "CAM_orbit":
        sc.frame_start, sc.frame_end = 1, 600
    sc.render.filepath = os.path.join(out_dir("renders", cam_name), "frame_")
    bpy.ops.render.render(animation=True)


{"stills": render_stills, "panos": render_panos, "anim": render_anim}[MODE]()
