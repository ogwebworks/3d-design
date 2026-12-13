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
  AI-enhancement guide passes (beauty + depth + normal per camera, plus ready-made prompts):
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- aipass
    -> renders/ai/<camera>/beauty.png, depth.png, normal.png and renders/ai/PROMPTS.md (see docs/07)
  Orbit / entry-walk animation frames (encode with ffmpeg, see docs/05):
    blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- anim CAM_orbit
Extra flags:
    --samples N      Cycles samples (default 256 stills, 512 panos, 128 anim)
    --pct N          resolution percentage (default 100)
    --texlimit N     largest texture size at render time: 512/1024/2048/4096/8192/OFF (default 2048, 1024 at --pct 50)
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
    # Memory: textures are the biggest user (2.7 GB at full size). Cycles shrinks any texture above this limit at
    # render time; 2048 is invisible at 4K for room-scale surfaces, 1024 for half-size drafts. --texlimit 4096/OFF
    # for hero close-ups on a machine with plenty of RAM/VRAM. Tiled rendering keeps the 4K frame buffers small.
    tl = str(flag("--texlimit", "1024" if PCT <= 50 else "2048"))
    sc.cycles.texture_limit_render = "OFF" if tl.upper() == "OFF" else tl
    sc.render.use_simplify = sc.cycles.texture_limit_render != "OFF"   # the limit only works with Simplify on
    sc.render.simplify_subdivision_render = 6                         # (its other render settings left at "full")
    sc.render.simplify_child_particles_render = 1.0
    sc.cycles.use_auto_tile = True
    sc.cycles.tile_size = 1024
    sc.render.use_persistent_data = False
    print(f"[render] texture limit {sc.cycles.texture_limit_render}, tiles {sc.cycles.tile_size}px")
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


# Auto-exposure for interiors: a tiny, fast test render of the view is metered (scene-linear, the brightest 15 % - the
# windows - and the darkest 10 % ignored) and the exposure set so the room lands at the same brightness as the
# reference view UA-01, which was tuned by eye against its Gemini image. Rooms with less daylight (bedrooms, gym)
# then come out as bright as the living room instead of dim. --no-autoexpose turns it off.
AE_TARGET = 0.20      # scene-linear room luminance x 2^exposure; measured on UA-01 (0.22) after tuning it by eye
AE_LIMIT = (4.5, 1.75)   # at most this many stops darker / brighter than the camera's own exposure


def _meter(sc):
    import array
    import tempfile
    keep = (sc.render.resolution_percentage, sc.cycles.samples, sc.render.filepath,
            sc.render.image_settings.file_format, sc.render.image_settings.color_depth)
    tmp = os.path.join(tempfile.gettempdir(), "meridian_meter.exr")
    sc.render.resolution_percentage = 8
    sc.cycles.samples = 16
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    (sc.render.resolution_percentage, sc.cycles.samples, sc.render.filepath,
     sc.render.image_settings.file_format, sc.render.image_settings.color_depth) = keep
    img = bpy.data.images.load(tmp, check_existing=False)
    px = array.array("f", [0.0]) * (img.size[0] * img.size[1] * 4)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    lum = sorted(0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4))
    mid = lum[int(len(lum) * 0.10):int(len(lum) * 0.85)] or lum
    return math.exp(sum(math.log(max(v, 1e-5)) for v in mid) / len(mid))


def auto_exposure(sc, cam, ev):
    if "--no-autoexpose" in argv or not cam.get("look"):     # only interior cameras carry a "look"
        return ev
    m = _meter(sc)
    target = AE_TARGET or float(cam.get("ae_target", 0)) or 0.0
    if not target:
        return ev
    new = max(ev - AE_LIMIT[0], min(ev + AE_LIMIT[1], math.log2(target / m)))
    print(f"[exposure] {cam.name}: room luminance {m:.4f} -> exposure {new:+.2f} (camera default {ev:+.2f})")
    return new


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
    base_ev, base_look = sc.view_settings.exposure, sc.view_settings.look
    names = list(SPEC["cameras"]) if prefix == "CAM_" else \
        sorted(o.name[len(prefix):] for o in bpy.data.objects if o.type == "CAMERA" and o.name.startswith(prefix))
    for name in names:
        if ONLY and name not in ONLY:
            continue
        cam = bpy.data.objects.get(prefix + name)
        if cam is None:
            continue
        sc.camera = cam
        set_exposure(auto_exposure(sc, cam, base_ev + float(cam.get("exposure", 0.0))))
        try:
            sc.view_settings.look = cam.get("look", base_look)
        except TypeError:
            pass
        out = os.path.join(d, name + ".png")
        sc.render.filepath = out
        print(f"[still] {prefix}{name}")
        bpy.ops.render.render(write_still=True)
        compare_sheet(out, cam)
    set_exposure(base_ev)
    sc.view_settings.look = base_look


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


def _pass_material(kind, far):
    """Emission-only override material: 'depth' (white near -> black at `far` metres) or 'normal' (camera space)."""
    m = bpy.data.materials.new("AI_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    if kind == "depth":
        lp = nt.nodes.new("ShaderNodeLightPath")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = far
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        nt.links.new(lp.outputs["Ray Length"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], em.inputs["Color"])
    else:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        vt = nt.nodes.new("ShaderNodeVectorTransform")
        vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "WORLD", "CAMERA"
        ma = nt.nodes.new("ShaderNodeVectorMath")
        ma.operation = "MULTIPLY_ADD"
        ma.inputs[1].default_value = (0.5, 0.5, -0.5)     # camera looks down -Z: flip so facing = blue
        ma.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geo.outputs["Normal"], vt.inputs["Vector"])
        nt.links.new(vt.outputs["Vector"], ma.inputs[0])
        nt.links.new(ma.outputs["Vector"], em.inputs["Color"])
    return m


AI_STYLE = ("Photorealistic architectural photograph, shot on a full-frame camera with a tilt-shift lens, "
            "natural light, true-to-life materials with fine surface detail, subtle imperfections, "
            "realistic reflections, correct shadows, no CGI look.")


def render_aipass():
    """Guide images for AI enhancement (Gemini / ChatGPT image edit, or ComfyUI + ControlNet depth/normal).
    The geometry is locked by depth+normal; the AI only replaces surfaces, light and detail."""
    sc = bpy.context.scene
    vl = sc.view_layers[0]
    setup_cycles(flag("--samples", 128, int))
    W = flag("--width", 1920, int)
    sc.render.resolution_x, sc.render.resolution_y = W, int(W * 9 / 16)
    sc.render.image_settings.file_format = "PNG"
    base = out_dir("renders", "ai")
    cams = [o for o in bpy.data.objects if o.type == "CAMERA" and o.name.startswith(("CAM_", "REF_"))
            and o.name not in ("CAM_orbit", "CAM_pano")]
    cams.sort(key=lambda o: o.name)
    base_ev, base_vt = sc.view_settings.exposure, sc.view_settings.view_transform
    base_world, base_look = sc.world, sc.view_settings.look
    black = bpy.data.worlds.new("AI_black")
    black.use_nodes = True
    bg = black.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)
    prompts = ["# AI enhancement prompts\n",
               "Generated by `render_views.py -- aipass`. Workflow and tool choices: docs/07_PHOTOREAL_HYBRID.md.\n",
               "Per camera folder: `beauty.png` (the Blender render), `depth.png` (white = near), "
               "`normal.png` (camera-space normals).\n"]
    for cam in cams:
        key = cam.name
        if ONLY and key.split("_", 1)[1] not in ONLY and key not in ONLY:
            continue
        d = out_dir("renders", "ai", key)
        sc.camera = cam
        interior = cam.name.startswith("REF_") or float(cam.get("exposure", 0.0)) >= 0.5   # interior cams carry +EV
        far = 25.0 if interior else 300.0
        # 1 beauty
        sc.world, vl.material_override = base_world, None
        sc.view_settings.view_transform, sc.view_settings.look = base_vt, base_look
        sc.view_settings.exposure = base_ev + float(cam.get("exposure", 0.0))
        sc.cycles.samples = flag("--samples", 128, int)
        sc.cycles.use_denoising = True
        sc.render.filepath = os.path.join(d, "beauty.png")
        print(f"[ai] {key} beauty")
        bpy.ops.render.render(write_still=True)
        # 2 depth, 3 normal: flat emission, no tone mapping, no denoise
        sc.world = black
        sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
        sc.view_settings.exposure = 0.0
        sc.cycles.samples, sc.cycles.use_denoising = 8, False
        backdrop = [o for o in bpy.data.objects if o.name.startswith("BG_cyclorama")]
        for o in backdrop:
            o.hide_render = True                      # painted skyline is not geometry: keep it out of the guides
        for kind in ("depth", "normal"):
            vl.material_override = _pass_material(kind, far)
            sc.render.filepath = os.path.join(d, kind + ".png")
            print(f"[ai] {key} {kind}")
            bpy.ops.render.render(write_still=True)
        vl.material_override = None
        for o in backdrop:
            o.hide_render = False
        ref = cam.get("reference_image")
        what = "interior" if interior else "exterior"
        prompts += [f"\n## {key}\n",
                    f"Files: `renders/ai/{key}/beauty.png` + depth/normal." +
                    (f" Style reference: `reference_images/.../{ref}`." if ref else "") + "\n",
                    "\n**Gemini / ChatGPT image edit** (attach beauty.png first" + (", then the reference" if ref else "") + "):\n\n```\n"
                    f"Image 1 is a 3D render of a luxury {what} in Westwood, Los Angeles. Keep its exact "
                    "camera angle, composition, architecture, window and floor layout, furniture positions and "
                    "proportions - do not add, remove or move any object or wall. "
                    + ("Use image 2 only as the guide for materials, colour palette and lighting mood. " if ref else "")
                    + "Replace every surface with a real-world material (" +
                    ("oak floor grain, linen and boucle fabric, veined marble, brushed brass, soft contact shadows, "
                     "light falling through the glass, a few books and decor objects on surfaces" if interior else
                     "bronze-tinted glass curtain wall with real reflections of sky and neighbours, precast concrete, "
                     "mature palms and street trees, realistic cars and pedestrians at small scale, warm late-afternoon light, "
                     "light atmospheric haze toward the distant LA skyline") +
                    "). " + AI_STYLE + "\n```\n",
                    "\n**ComfyUI (Flux.1-dev or SDXL + ControlNet)**: load beauty.png as the init image "
                    "(denoise 0.35-0.5), depth.png into a Depth ControlNet (strength 0.6-0.8), and optionally "
                    "normal.png or a Canny of beauty.png into a second ControlNet (strength 0.3-0.5). Use the prompt "
                    "above without the 'Image 1 / image 2' sentences.\n"]
    sc.world = base_world
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = base_vt, base_look, base_ev
    open(os.path.join(base, "PROMPTS.md"), "w", encoding="utf-8").write("".join(prompts))
    print(f"[ai] done -> {base}")


{"stills": render_stills, "aipass": render_aipass, "refs": lambda: render_stills("REF_"), "panos": render_panos,
 "anim": render_anim}[MODE]()
