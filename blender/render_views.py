"""
render_views.py - batch renderer for stills, 360-degree panoramas and flythrough animations.

Run against the .blend produced by build_all.py (blender/out/meridian_detailed.blend):

  Stills of every CAM_* listed in the spec:
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- stills
  Stills from every REF_* camera (the interior shots matched to your reference images):
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- refs
  Side-by-side comparison sheets (render | reference) for every camera that carries a reference image:
    add  --compare  to stills or refs (needs Pillow inside Blender's Python; skipped if missing)
  360 equirectangular panoramas for the web tour (one per spec "panorama_nodes" entry):
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- panos
  Orbit / entry-walk animation frames (encode with ffmpeg, see docs/05):
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- anim CAM_orbit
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


def set_exposure(ev):
    bpy.context.scene.view_settings.exposure = ev


def compare_sheet(render_png, cam):
    """render | reference side by side, for checking the match."""
    rel = cam.get("reference_image")
    if not rel or "--compare" not in argv:
        return
    try:
        from PIL import Image
    except ImportError:
        print("[compare] Pillow not available in Blender's Python - skipped")
        return
    ref = None
    for sub in ("", "exterior", "typical_units", "amenities", "rooftop", "penthouse"):
        for cand in (os.path.join(ROOT, "reference_images", sub, rel), os.path.join(ROOT, "reference_images", sub, rel + ".jpg")):
            if os.path.isfile(cand):
                ref = cand
    if not ref:
        return
    a, b = Image.open(render_png).convert("RGB"), Image.open(ref).convert("RGB")
    h = 900
    a, b = a.resize((int(a.width * h / a.height), h)), b.resize((int(b.width * h / b.height), h))
    sheet = Image.new("RGB", (a.width + b.width + 20, h), (20, 20, 20))
    sheet.paste(a, (0, 0)); sheet.paste(b, (a.width + 20, 0))
    sheet.save(render_png.replace(".png", "_COMPARE.jpg"), quality=88)


def render_stills(prefix="CAM_"):
    setup_cycles(flag("--samples", 256, int))
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.image_settings.file_format = "PNG"
    d = out_dir("renders", "stills" if prefix == "CAM_" else "refs")
    base_ev = sc.view_settings.exposure
    names = list(SPEC["cameras"]) if prefix == "CAM_" else \
        sorted(o.name[len(prefix):] for o in bpy.data.objects if o.type == "CAMERA" and o.name.startswith(prefix))
    for name in names:
        if ONLY and name not in ONLY:
            continue
        cam = bpy.data.objects.get(prefix + name)
        if cam is None:
            continue
        sc.camera = cam
        set_exposure(base_ev + float(cam.get("exposure", 0.0)))
        out = os.path.join(d, name + ".png")
        sc.render.filepath = out
        print(f"[still] {prefix}{name}")
        bpy.ops.render.render(write_still=True)
        compare_sheet(out, cam)
    set_exposure(base_ev)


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
        outdoor = any(k in node["id"] for k in ("terrace", "pool"))
        set_exposure(float(node.get("exposure", 0.0 if outdoor else 1.3)))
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


{"stills": render_stills, "refs": lambda: render_stills("REF_"), "panos": render_panos,
 "anim": render_anim}[MODE]()
