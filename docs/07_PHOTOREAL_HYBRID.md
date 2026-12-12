# 07 · Photoreal hybrid: real LA + Twinmotion + AI finishing

The Blender scripts give you an **exact, measured, parametric** building. They will never look like a
photograph on their own, because the surroundings, furniture, plants and people are all procedural. The
professional fix (what archviz studios actually do) is to **keep our geometry and swap everything around it
for real-world data and library assets**:

| Layer | Old (procedural) | New (hybrid) | Tool |
|---|---|---|---|
| Surrounding city | massing boxes + painted skyline | **photogrammetry of the real Wilshire corridor** | Google Photorealistic 3D Tiles via Blosm → `integrate_google_tiles.py` |
| Materials, furniture, plants, people, cars, sky | procedural | **scanned library assets, real-time GI** | Twinmotion (free under $1M revenue) ← `export_twinmotion.py` |
| Final stills | Cycles render | **AI-refined photo finish, geometry locked** | `render_views.py -- aipass` → Gemini / ChatGPT image edit, or ComfyUI + ControlNet |

You can do any one of the three on its own. They stack: Google tiles → Twinmotion → AI pass gives the best result.

All commands below are for **PowerShell** in `D:\3d-design`, using the `blender` alias you set up in doc 05.

---

## Part A · Real Los Angeles around the tower (Google 3D Tiles)

### A1. Get a Google Maps API key (10 min, once)
1. Go to <https://console.cloud.google.com/>, create a project (e.g. "meridian").
2. **Billing → link a billing account.** A card is required even for the free allowance. Google Maps
   Platform gives a monthly free usage tier; one import of ~1.5 km² uses a small fraction of it. Check
   current pricing on the Maps Platform pricing page and **set a budget alert** (Billing → Budgets) at e.g. $5.
3. **APIs & Services → Library → "Map Tiles API" → Enable.** (A `403 Forbidden` in Blosm almost always means this step was skipped.)
4. **APIs & Services → Credentials → Create credentials → API key.** Copy it. Blosm's documentation says not to restrict the key.

### A2. Install Blosm (free)
1. Download Blosm from <https://prochitecture.gumroad.com/l/blender-osm> (enter 0 for the free version;
   Google 3D Tiles import is in the free version).
2. Blender → *Edit → Preferences → Add-ons → Install from Disk* → pick the zip → enable **Blosm**.
3. Expand Blosm's preferences: set a **data directory** (e.g. `D:\3d-design\blosm_cache`) and paste the key into
   **Google 3D Tiles Key**. Save preferences.

> **Blender 5.x note:** Blosm is updated often, but if the add-on errors on Blender 5.3, install Blender 4.2 LTS
> next to it (portable zip is fine), import the tiles there, save the .blend, and open it in 5.3. The files are compatible.

### A3. Import the area
1. Open `blender\out\meridian_detailed.blend`.
2. Press **N** in the 3D viewport → **Blosm** tab → source **Google 3D Tiles**.
3. Click **select** (opens a map in the browser), zoom to Wilshire Blvd at Westwood, **Lat 34.0604, Lon -118.4430**,
   draw a box about **1.5 × 1.5 km** around it, copy the coordinates back into Blosm.
   (Bigger = slower and heavier: 1.5 km is ~1–3 GB RAM. Start with 800 m for a test.)
4. Level of detail: **Buildings** first (fast). Use **Highest** only for the final aerial.
5. Untick *join objects* only if you want to delete individual buildings by hand later.
6. **Import.** It takes 2–10 minutes. You'll see real LA, probably floating high above our model and slightly rotated. That's expected.
7. *File → Save As* → `blender\out\meridian_google.blend`.

### A4. Fit the tiles to the model (script)
First a **preview** (moves and rotates, deletes nothing):
```powershell
blender -b blender/out/meridian_google.blend -P blender/integrate_google_tiles.py -- --preview
```
Open the file, press **Numpad 7** (top view). The real Wilshire Boulevard should run along our modelled road
(the model's road is exactly east–west, along +X). In Westwood the real Wilshire runs roughly WNW–ESE, so
you'll usually need a rotation. Measure it with the rotate tool, then rerun with the angle, plus an offset if
the real plot isn't under the tower:
```powershell
blender -b blender/out/meridian_google.blend -P blender/integrate_google_tiles.py -- --preview --rotate -18 --offset 0 0
```
Repeat until it lines up. (`--rotate` and `--offset` are **absolute**, not cumulative, so just try values.)
Then the real run, which clears the plot and the street corridor and removes the procedural city under the tiles:
```powershell
blender -b blender/out/meridian_google.blend -P blender/integrate_google_tiles.py -- --rotate -18 --offset 0 0
```
Options: `--margin 12` (clearance around the plot), `--street-clear 180` (length of our own modelled street kept
each way), `--keep-carpet` (keep the procedural city too). The script refuses to clear twice, so to redo it,
re-open the file saved in A3.

Render as usual (`render_views.py -- stills`) using **meridian_google.blend**.

### A5. Honest limits of Google tiles (read before you use them for real marketing)
* **Quality:** superb from 150 m+ (aerials, skyline shots). From street level within ~50 m they look melted and
  blurry (trees, cars, signs). That's why the script keeps our modelled street and plot. For street-level
  hero shots, rely on Twinmotion library assets (Part B) in the foreground and the tiles only behind them.
* **Lighting is baked in.** The tiles carry the shadows of the day Google flew. Match our sun (late afternoon,
  from the WSW) or the shadows will contradict each other. Our sun can be changed in `spec/building_spec.json`.
* **Legal (important):** Google's Map Tiles API terms require on-screen **attribution** ("Google" + data
  providers) and restrict storing or caching content offline. Using Blosm imports in a public commercial
  campaign is a grey area at best. For **concept and internal** work it's widely done. For **published
  marketing**, use one of these licensed alternatives:
  * buy a licensed Los Angeles city model (e.g. on CGTrader or TurboSquid: search "Los Angeles 3D city model";
    some are photogrammetry-based);
  * commission a drone photogrammetry scan of the site area, processed in RealityScan (free under $1M);
  * keep the procedural city for the far background, plus real street-level foreground from Twinmotion.

  None of this is legal advice: if the campaign matters, ask a lawyer to check the current Google terms.

**Alternative engines for the same data:** *Cesium for Unreal* (free) streams the same Google tiles live into
Unreal Engine without importing them, with real-time GI, which suits a fly-through film. It's more setup than Blosm.

---

## Part B · Twinmotion: real materials, furniture, plants, people, video

### B1. Why Twinmotion (and the alternatives)
| Tool | Price (check current terms) | Strength | Weakness |
|---|---|---|---|
| **Twinmotion** (Epic) | **Free** for individuals/companies under **$1M** revenue a year; otherwise ~$445/seat/yr | huge free library (Quixel Megascans, trees, people, cars), real-time path tracer, 360 and video export, beginner friendly | heavy scenes need a good GPU (RTX 3060+ / 8 GB+ VRAM) |
| D5 Render | free tier, Pro subscription | very fast, great vegetation and people, AI tools | free tier limits library and resolution |
| Lumion | paid, expensive | industry standard for archviz | cost |
| Unreal Engine | free under $1M | ultimate quality and interactivity (web/VR) | steep learning curve |
| Blender + paid assets (Evermotion, BlenderKit, Botaniq) | asset costs | stay in one tool | slow to make photoreal |

The recommended choice is **Twinmotion**. The steps below use it; D5 imports the same FBX files the same way.

### B2. Export from Blender
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/export_twinmotion.py
```
Or, with the Google tiles from Part A included as the city:
```powershell
blender -b blender/out/meridian_google.blend -P blender/export_twinmotion.py -- --with-city
```
You get `export\twinmotion\`:
* `01_building_site.fbx` (~8 MB): tower, podium, pool deck, street, planting
* `02_interiors.fbx` (~7 MB): every furnished unit, lobby, gym, lounge, penthouse
* `03_city_context.fbx` (only with `--with-city`; 30–300 MB): procedural city or the fitted Google tiles
* `cameras.csv`: position, heading, pitch and lens of every view, matching the reference images
* `MATERIALS.md`: for each material in the FBX, which Twinmotion library material to drag on

### B3. Import into Twinmotion
1. Install the **Epic Games Launcher → Twinmotion** (or the standalone installer from twinmotion.com).
2. New project → **Import** → `01_building_site.fbx`. Option: **Collapse by material** (fastest; or *Keep
   hierarchy* if you want to hide single objects such as one floor). Units and axes come in correctly from the FBX.
3. Import `02_interiors.fbx` the same way, then `03_city_context.fbx` if you made it. They line up automatically
   (same origin).
4. **Location:** *Settings → Location*: Los Angeles, lat 34.0604, lon -118.4430, date **24 Oct, 17:40** (the
   reference images' golden hour). Twinmotion then computes the real sun.

### B4. Replace materials (the biggest single realism jump)
Open `export\twinmotion\MATERIALS.md` side by side. For each row: **Library → Materials**, search the
suggested material, drag it onto any surface with that material. Every object using it updates. Priorities:
1. `M_glass_bronze_lowe`: tinted glass, bronze, high reflectivity. **This is the building's identity.**
2. `M_travertine_podium`, `M_champagne_aluminium`, `M_dark_bronze_metal` (exterior)
3. `M_white_oak_floor`, `M_warm_plaster_walls`, `M_calacatta_marble`, fabrics (interiors)
4. In each material, set **Scale** so the grain or tiles are true size (oak plank ~20 cm wide, travertine ~60 × 120 cm).

### B5. Populate with library assets
* **Trees:** select our palms → delete. Library → Vegetation → *Washingtonia/fan palm*, paint them along Wilshire
  with the **Scatter / Paint** tool. Add *olive* trees in planters. Add grass to lawns with the grass tool.
* **Furniture:** our sofas and beds are placeholders. Swap the hero rooms (UA-01 living, PH-01) for library
  furniture of the same size and spot (Library → Furniture), and leave the rest.
* **People and cars:** Library → Characters (animated walkers on the sidewalk, a couple by the pool), Vehicles →
  paths along Wilshire (moving traffic in video).
* **Decor:** books, vases, throws, fruit bowls, towels. Small objects are what make an interior read as real.
* **Lights:** turn on interior lights (*Light → Area / Spot*) in units for dusk shots.

### B6. Cameras, stills, 360 and video
* Create cameras matching `cameras.csv` (place the camera at x, y, z; Twinmotion is in metres too, with the
  same origin and north). Lens mm becomes the focal length. Name them like the CSV (EXT-01 etc.).
* **Path tracer:** switch to *Path tracer* mode for final stills (top-right). Samples 256+, resolution 4K.
* **Media → Image / Panorama / Video / Phasing.** Panoramas (360) can replace `web\panos\*.jpg` for the web tour
  (keep the same file names).
* **Video:** create a sequence of camera keyframes for the orbit and entry walk, 30 fps, export MP4.
* Save the project often. Twinmotion projects are self-contained `.tm` files.

### B7. If you change the design later
Rebuild in Blender → re-export → in Twinmotion right-click the imported file → **Reimport**. Material
replacements are kept as long as the material names don't change.

---

## Part C · AI finishing pass (stills only)

### C1. Make the guide images
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- aipass
```
(Use `meridian_google.blend` if you did Part A; `--only hero_exterior,UA-01` for a few cameras; `--width 2560`
for larger.) For every camera, `renders\ai\<camera>\` gets:
* `beauty.png`: the normal render
* `depth.png`: white = near, black = far (25 m range indoors, 300 m outdoors)
* `normal.png`: camera-space surface directions

It also writes `renders\ai\PROMPTS.md` with a ready-to-paste prompt per camera.

![guide passes](img/ai_guide_passes.jpg)

### C2. Easiest: Gemini (Nano Banana) or ChatGPT image editing
1. Open Gemini (or ChatGPT) and attach **beauty.png** first, then the matching **reference image** (shown in PROMPTS.md).
2. Paste that camera's prompt from PROMPTS.md. It tells the model to keep geometry and camera exactly and only
   replace materials, light and detail.
3. Check the result against the render: windows, floor lines and furniture must not move. If something
   changed, reply with "keep X exactly as in image 1" and regenerate.
4. Upscale the keeper (Gemini output is ~1–2 MP) with Topaz Gigapixel, Magnific, or free Upscayl.

**Pros:** no setup, very good materials and light. **Cons:** may drift details (window counts, railings), and
limited resolution. Always compare against the render before using it in marketing: you're selling the real design.

### C3. Most control: ComfyUI + ControlNet (free, local, needs an NVIDIA GPU with 8 GB+)
1. Install **ComfyUI Desktop** (comfy.org). Models: **Flux.1-dev** (best, 12 GB+ VRAM) or **SDXL**
   (RealVisXL / Juggernaut XL, 8 GB), plus a **Depth ControlNet** for that model (Flux: *Union Pro* or
   *Depth*; SDXL: *controlnet-depth-sdxl* or *Union*).
2. Workflow: Load Image (beauty) → VAE Encode → KSampler with **denoise 0.35–0.5**. Load Image (depth) →
   Apply ControlNet, strength **0.6–0.8**, end 0.8. Optional second ControlNet: Canny of beauty, strength 0.3–0.5.
3. Prompt: the PROMPTS.md text without the "Image 1/image 2" sentences. Negative (SDXL): `cgi, render, plastic,
   cartoon, blurry, distorted windows, warped lines`.
4. Lower denoise means closer to our render; higher means more photographic but more drift. 0.4 is the sweet spot.
5. Upscale: *Ultimate SD Upscale* at 0.2–0.3 denoise with the same ControlNet, to 4K.

### C4. Video
AI per-frame enhancement flickers. For film, use Twinmotion (Part B). An AI video tool (Runway, Kling, Luma)
can animate a finished **still** into a 5–10 s clip (slow push-in, moving clouds), which works well for
social posts. Generated video invents detail, so don't use it for floor-plan-accurate walkthroughs.

---

## Which order should you do it in?
1. **Today (1–2 h):** Part C2 on the existing renders. Instant, convincing stills for the website.
2. **This week:** Part B (Twinmotion). Photoreal interiors, people and video; this is where most of the
   realism comes from.
3. **When you need aerials:** Part A. Real LA around the tower for skyline and aerial shots.

## Troubleshooting
| Problem | Fix |
|---|---|
| Blosm `403 Forbidden` | Map Tiles API not enabled, or billing not linked (A1) |
| Tiles float or sink | the script drops them to the ground at the plot edge; if the plot edge is a hill or building, use `--offset` so open ground sits next to the plot, or move `GOOGLE_TILES_ROOT` Z by hand |
| Tiles over the tower after the script | the rotation or offset was wrong: re-open the A3 save and redo with `--preview` |
| Twinmotion import is black/white | normal: our procedural textures can't travel in FBX. Replace materials (B4) |
| Twinmotion is slow | hide `03_city_context` while working; use *Collapse by material* on import |
| AI changes the building | lower denoise / raise ControlNet strength (ComfyUI); in Gemini, say "do not change architecture" first |
