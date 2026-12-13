# 05 — Complete guide: running the whole project on your PC

From a blank PC to a live 3D walkthrough website. It is written for **Windows 10/11**; macOS and Linux differences are noted.
Follow the phases in order. Each phase ends with a checkpoint.

---

## 0. Overview

```
 [Phase 1] Set up the PC ──► [Phase 2] Generate images (doc 02) ──► [Phase 3] Base model (script)
       │                                                                   │
       ▼                                                                   ▼
 [Phase 4] Detail from images (doc 03) ──► [Phase 5] Render stills / 360s / films
       │                                                                   │
       ▼                                                                   ▼
 [Phase 6] Export web model ──► [Phase 7] Build and test website ──► [Phase 8] Deploy online
                                  (optional) [Phase 9] Gaussian-splat free-roam / Unreal
```

## 1. Hardware: what you need

| Tier | GPU | RAM | Storage | Notes |
|---|---|---|---|---|
| Minimum | NVIDIA RTX 3060 12 GB / AMD RX 6700 XT | 32 GB | 500 GB NVMe SSD | OK for the model, stills, and panoramas overnight |
| **Recommended** | **NVIDIA RTX 4070 Ti / 4080 / 5070 Ti (16 GB)** | **64 GB** | 1 TB NVMe + 2 TB HDD for renders | Comfortable for full interiors and 8K panos |
| Pro | RTX 4090 / 5090 (24–32 GB) | 128 GB | 2 TB NVMe | Fast animation, Gaussian-splat training |

* NVIDIA cards use **OptiX** in Cycles: the fastest and most stable option. AMD uses HIP (Windows/Linux). Apple Silicon uses Metal.
* VRAM is the limit for big scenes. Keep textures at 2K for anything more than 3 m from the camera.
* **No strong GPU?** Render on a cloud render farm (e.g. SheepIt, which is free and community-based, or paid farms), or rent a cloud GPU by the hour.

### Rough render times (RTX 4080, Cycles + OptiX denoise)
| Output | Settings | Time each |
|---|---|---|
| 4K exterior still | 512 samples | 3–8 min |
| 8K 360° interior pano | 512 samples | 10–25 min |
| 1080p animation frame | 128 samples | 30–90 s → a 20 s film (600 frames) ≈ 5–15 h |

## 2. Phase 1: Install the software

1. **Blender 5.2 LTS** (recommended for a long project) from blender.org/download. Use the *installer* (.msi).
   Add Blender to your PATH so the commands below work:
   *Start → "Edit the system environment variables" → Environment Variables → Path → New →*
   `C:\Program Files\Blender Foundation\Blender 5.2`
   Check in a new PowerShell window:
   ```powershell
   blender --version
   ```
2. **Git**: git-scm.com, default options. Optionally install GitHub Desktop.
3. **Node.js 22 LTS**: nodejs.org. Check with `node -v`.
4. **Python 3.12+**: python.org (tick "Add to PATH"). It's used for the local web server.
5. **ffmpeg**: in PowerShell run `winget install Gyan.FFmpeg`, then check with `ffmpeg -version`.
6. **VS Code**, **GIMP**, **fSpy** (fspy.io).
7. GPU driver: the latest NVIDIA *Studio* driver, or AMD Adrenalin.
8. In Blender: **Edit → Preferences → System → Cycles Render Devices → OptiX** (NVIDIA) / **HIP** (AMD), and tick your GPU.
9. Blender extensions: **Edit → Preferences → Get Extensions** → install **Sun Position**, **Archimesh**,
   **Node Wrangler** (built in, just enable it), **Import Images as Planes**. Optional: **Bonsai**.
   Add-ons from GitHub (Install from Disk): **Blosm**, **BlenderGIS**, **fSpy importer** (tiktuk fork), **BlenderKit** (blenderkit.com/get-blenderkit).

**macOS:** Blender is in `/Applications/Blender.app/Contents/MacOS/Blender`. Use `brew install git node ffmpeg python`.
**Linux:** use the official tarball or Steam, and `apt install git nodejs ffmpeg python3`.

**Checkpoint:** `blender --version`, `git --version`, `node -v` and `ffmpeg -version` all print versions.

## 3. Get the project

```powershell
cd $HOME\Documents
git clone https://github.com/ogwebworks/3d-design.git
cd 3d-design
git checkout claude/exciting-knuth-ct0563
```

Folder layout:
```
3d-design/
├── spec/building_spec.json      ← single source of truth (dimensions, floors, palette, cameras, 360 nodes)
├── docs/                        ← this guide + design bible + prompts + pipeline + assets
├── blender/
│   ├── build_all.py             ← ONE COMMAND: tower + interiors + background → meridian_detailed.blend
│   ├── build_tower.py           ← shell, podium, site, sun + sky, cameras (fitted to your images)
│   ├── build_interiors.py       ← furnished Unit A/B, lobby, gym, sky lounge, penthouse; REF_ cameras
│   ├── build_background.py      ← 3D city carpet + ground + 360° LA cyclorama
│   ├── materials_lib.py         ← 56 PBR materials (procedural, or scanned if downloaded)
│   ├── veg_lib.py               ← procedural palms, olives, street trees
│   ├── asset_swap.py            ← swaps in real plant models from assets/models/ automatically
│   ├── fetch_assets.py          ← downloads CC0 scanned textures + HDRI from Poly Haven
│   ├── render_views.py          ← stills / REF matches / 360 panoramas / animations
│   ├── export_web.py            ← glb + metadata for the website
│   └── out/                     ← .blend files (created)
├── tools/make_cyclorama.py      ← builds the LA horizon backdrop from your own reference images
├── assets/backdrop/             ← la_cyclorama.png (generated, committed)
├── reference_images/            ← your 71 AI images (by set, named by shot ID)
├── renders/                     ← render output (created)
└── web/                         ← the walkthrough website (three.js)
    ├── index.html, app.js
    ├── building_meta.json       ← exported from the spec
    ├── models/meridian.glb      ← exported from Blender (starter massing included)
    └── panos/                   ← 360 images
```

## 4. Phase 2: Generate the images
Follow **docs/02_IMAGE_PROMPTS.md** in order: EXT-01, then DET-00, then UA-01, then the rest. Save them as
`reference_images/<set>/<ID>.png` and log the prompts and seeds in `reference_images/LOG.md`. Then commit:
```powershell
git add reference_images
git commit -m "Add reference images"
git push
```
Then tell me they're there (or upload them in chat). That starts the detailing work in doc 03.

## 5. Phase 3: Build the detailed model (one command, a few minutes)

Your 71 images are already analysed and built in (see **docs/06_IMAGE_ANALYSIS.md**), so you don't model
anything by hand to get the full scene.

**Optional first: scanned textures + HDRI (recommended, free, ~350 MB).** Needs Python 3.9+ only:
```powershell
python blender/fetch_assets.py --list
```
```powershell
python blender/fetch_assets.py
```
That puts CC0 Poly Haven scans (travertine, oak, walnut, marble, terrazzo, plaster, bouclé, linen, jute,
leather, asphalt, concrete) in `assets/textures/<material>/` and a golden-hour HDRI in `assets/hdri/`. Every
material that finds scans switches from procedural to scanned automatically; the rest stay procedural.
If you change a reference image's skyline, rebuild the backdrop: `pip install pillow numpy`, then
`python tools/make_cyclorama.py`.

**Build:**
```powershell
blender -b -P blender/build_all.py
```
Output ends with `[build_all] ~600 objects, ~1,300,000 faces … -> blender\out\meridian_detailed.blend`.
Variants: `-- --dusk` (sun below the horizon, windows lit), `-- --fast` (no unit instancing and no city:
a quick test), `-- --out other.blend`.

Open `blender/out/meridian_detailed.blend`:
* Collections: `MERIDIAN_WILSHIRE / Site, Podium (LEVEL_L1, L2), Tower (LEVEL_L3 … L20, CROWN), Interiors`, plus
  `BACKGROUND` (city carpet, ground, cyclorama), `Cameras` and `Lights`. Objects are named `L10__glass`,
  `L10__fins`, `FURN_sofa_curved` and so on.
* **Exterior cameras** `CAM_hero_exterior` (EXT-01), `CAM_aerial_sw` (EXT-02), `CAM_aerial_ne_skyline` (EXT-03),
  `CAM_entry` (EXT-04), `CAM_pool_deck` (AMN-07) and `CAM_north_hills` (EXT-09) each carry their reference image
  as a 50 % overlay. Select one, press **Numpad 0**, and compare.
* **Interior cameras** `REF_UA-01`, `REF_UA-02` … `REF_AMN-01`, `REF_PH-01` do the same for the interiors.
* Animated `CAM_orbit` (600 frames) and `CAM_entry_walk` (720 frames).
* Press **Z → Rendered** to see Cycles.

**Change the design:** edit `spec/building_spec.json` (e.g. `"fin_spacing": 2.25`, a floor height, a palette
colour, a camera) and re-run `build_all.py`. Everything is parametric.

**Checkpoint:** `CAM_hero_exterior` in Rendered view shows the bronze-and-champagne tower at golden hour, with the
palms of Wilshire and the mountains on the horizon.

## 6. Phase 4: Polishing (optional, by hand)
The generated file is complete. These are upgrades for hero-quality close-ups. Do them in a **copy**
(*File → Save As → `meridian_hero.blend`*), because `build_all.py` overwrites `meridian_detailed.blend`.

* **Vegetation (automatic):** put any downloaded palm model (.glb/.gltf/.fbx/.obj/.blend) in
  `assets/models/palm/` and an olive tree in `assets/models/olive/`, then re-run `build_all.py`.
  `asset_swap.py` places it at every planned position, scaled to height and randomly rotated, and removes the
  procedural stand-ins. Free sources: Fab.com (Megascans/Megaplants: "Mexican fan palm", "olive tree"),
  BlenderKit, Sketchfab (Downloadable + CC). `fetch_assets.py` tries Poly Haven first.
* **Cloudy sky (automatic):** `fetch_assets.py` downloads a sunset "puresky" HDRI. Any `*puresky*.hdr` in
  `assets/hdri/` becomes the visible sky, rotated so its sun matches the scene's sun.
* **Furniture:** replace `FURN_*` pieces with downloaded models of the same type (the DET sheets name them).
  Replacing a piece inside `UNIT_A_furniture` / `UNIT_B_furniture` updates all floors, because the other
  floors are instances.
* **Camera fine-match:** for pixel-level matches, use fSpy on a reference image (doc 03 §3.1) and copy the
  camera values into the spec.
* Materials live in the file. Mark it as an **Asset Library** (*Preferences → File Paths → Asset Libraries*)
  so other files can reuse them.

Performance tips:
* Unit furniture is already **instanced** on all typical floors: 76 instances cost almost nothing.
* Use **Simplify** (*Render Properties → Simplify*) for viewport speed, and **Texture Limit 2048** in the viewport.
* Turn on persistent data (*Cycles → Performance → Persistent Data*) for animation.
* Hide the **BACKGROUND** collection while working on interiors (it holds 1.2 M faces).

## 7. Phase 5: Render

### 7.1 Stills (4K)
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- stills
```
Interior matches of your reference shots, plus side-by-side "render | reference" sheets:
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- refs --compare
```
(`--compare` needs Pillow in Blender's Python: `"<blender folder>\5.3\python\bin\python.exe" -m pip install pillow`.)
Output goes to `renders/stills/`. Draft quickly with `--pct 50 --samples 64`, or render one view with `--only hero_exterior`.

### 7.2 360° panoramas (for the web tour)
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- panos
```
This writes `web/panos/<id>.jpg` (8192×4096) for each node in `spec.panorama_nodes`: lobby, fitness, pool deck,
Unit A living/kitchen/primary, Unit B living, PH great room, PH terrace, sky lounge.
To add a viewpoint, add an entry to `panorama_nodes` (`level`, `xy`). The website shows the button automatically.

### 7.3 Films
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- anim CAM_orbit
```
```powershell
ffmpeg -framerate 30 -i renders/CAM_orbit/frame_%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart renders/orbit.mp4
```
Web-friendly WebM:
```powershell
ffmpeg -i renders/orbit.mp4 -c:v libvpx-vp9 -b:v 0 -crf 32 renders/orbit.webm
```
Interrupted? Blender skips frames that already exist if you tick *Output → Overwrite off / Placeholders on*.

**Lighting variants:** in Blender, duplicate the scene (*Scene → New → Linked Copy*) and name it "Dusk". Lower the sun,
set sky strength to 0.05 and turn on the emissive "lived-in" windows. Render the same cameras.

## 8. Phase 6 and 7: The website

### 8.1 Export the model
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/export_web.py
```
```powershell
npx @gltf-transform/cli dedup web/models/meridian.glb web/models/meridian.glb
```
```powershell
npx @gltf-transform/cli draco web/models/meridian.glb web/models/meridian.glb
```
That takes the export from ~17 MB to ~1 MB. Don't use `optimize` with its defaults: it joins meshes, which
removes the per-floor `L10__…` names the floor picker relies on. The exporter flattens procedural materials
to their palette colours (glTF can't carry node colours) and skips the background city.
**Web budget:** under 25 MB for the glb, under 500k triangles in the exported model. The exporter skips the
context and ground. For the real-time model, **bake** lighting into textures (*Cycles → Bake → Combined*) for the podium and
interiors you want to show in real time, or keep real-time to the exterior and use 360° panos for interiors (recommended).

### 8.2 Run locally
```powershell
cd web
python -m http.server 8080
```
Open http://localhost:8080. A web server is required: opening `index.html` by double-click won't load the model.

What you get (already working with the starter model):
* A golden-hour 3D tower with orbit controls and auto-rotate.
* **Floor list**: click a floor (or click on the building) and the camera flies there. The floor highlights and the panel shows the programme and unit types.
* **Cut-away**: hides every floor above the selected one, so you look straight into that floor's layout.
* **360° buttons** for the panorama nodes on that floor: a full-screen drag-to-look viewer with mouse-wheel zoom and Esc to close.

### 8.3 Making it a full marketing site (next steps)
* A landing section with the hero film (`orbit.webm`) and gallery stills.
* An **availability / residences** page: unit cards (A, B, PH) with plans (PLAN-02 … 04), areas and an enquiry form. Use a form service or your CRM, and never collect payments on a static page.
* Hotspots inside panoramas (jump room to room). Either extend `app.js`, or use **Marzipano** (free, by Google) or **Pannellum** (free) for the tour section.
* Analytics and SEO: page titles, Open Graph image (EXT-01), and a sitemap.
* Accessibility: alt text for every image, keyboard focus (the floor list already supports Enter).

## 9. Phase 8: Deploy online (free options)

| Host | How | Notes |
|---|---|---|
| **Cloudflare Pages** | Dashboard → Pages → Connect GitHub repo → build command *none*, output dir `web` | Free, fast global CDN, custom domain. 25 MB per-file limit, so keep the glb and videos under it or put them on R2 |
| **Netlify** | Drag-and-drop the `web` folder | Free tier |
| **GitHub Pages** | Settings → Pages → deploy from branch (serve `/web` via an action) | Free, 100 MB per-file limit |
| **Large files** (videos, splats) | Cloudflare R2, Bunny CDN, or YouTube/Vimeo for films | Keep big media off the repo, or use Git LFS |

Custom domain: buy one (e.g. themeridianwilshire.com, after checking it's not someone else's brand), then point DNS at the host.

## 10. Phase 9 (optional): Next-level walkthroughs

| Option | Quality | Interactivity | Cost / effort | When |
|---|---|---|---|---|
| **360° panorama tour** (built in) | ★★★★★ (path-traced) | Look around at fixed points | Low | **The default for real estate.** Works on every phone |
| **Real-time glTF** (built in) | ★★★ | Free orbit, floor picking | Low–medium | Building overview, floor stacking, availability map |
| **Gaussian splatting** | ★★★★☆ photoreal | Free walk in the browser | Medium | Render 200–400 views of an interior from Blender (export camera poses) → train with **Brush** or **Nerfstudio/gsplat** → view with **Spark** (sparkjs.dev, three.js) or three.js's native splat support (KHR_gaussian_splatting glTF extension) |
| **Unreal Engine 5 + Pixel Streaming** | ★★★★★ real-time | Full walk, change finishes, day/night | High (a GPU server runs all the time, about $1–3 per hour per viewer) | Sales-gallery kiosks, premium launches. Blender → UE via FBX/USD, or Datasmith |
| **Twinmotion / D5 Render / Lumion** | ★★★★ | Fast presentations, packaged tours | Free tiers / licences vary | If you prefer a click-based workflow over scripting |
| **Matterport-style** | Only for real built spaces | — | — | After construction |

> **For photoreal results**, follow **docs/07_PHOTOREAL_HYBRID.md**: real LA from Google 3D Tiles
> (`integrate_google_tiles.py`), Twinmotion import (`export_twinmotion.py`) and the AI finishing pass
> (`render_views.py -- aipass`).

**Recommended combination:** real-time exterior and floor picker (built) + 360° tours of each unit type and amenity
(built) + a hero film. Then add a Gaussian-splat free-roam for Unit A and the penthouse as a "wow" feature.

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `blender` not recognised | Add the Blender folder to PATH (Phase 1 step 1) or use the full path in quotes |
| Render is black or very dark | View transform must be **AgX**. Check that the Sun lamp is enabled and the sky strength is above 0 |
| "Out of GPU memory" | Lower texture sizes, use *Simplify → Texture Limit*, render panos at `--pct 50`, or switch to CPU (`--cpu`) |
| Render crashes with `Calloc returns null` / `EXCEPTION_ACCESS_VIOLATION` | Out of RAM. Pull the latest version: it simplifies heavy scanned models (the jacaranda was 3.9 M polygons) once, caches them in `assets/models/_lod/`, and renders with a 2048 px texture limit. Before the fix, the scene used 8.6 GB to render; it now uses 3.9 GB. Still crashing: close other programs, add `-TexLimit 1024`, and let Windows manage the page file (Advanced system settings → Performance → Virtual memory) |
| Glass looks white or opaque | Check that interior walls aren't on the facade line. The glass material must have Transmission 1 (the script sets it) |
| Website shows "massing from building_meta.json" | `web/models/meridian.glb` is missing. Run `export_web.py` |
| Website blank when double-clicking index.html | Run `python -m http.server` in `web/` (browsers block file:// loads) |
| 360° view says "No panorama yet" | Render it: `render_views.py -- panos --only <id>` |
| Fireflies or noise | More samples, turn caustics off (already off), clamp indirect to 10, keep OptiX denoise on |
| glb too big | Run `gltf-transform dedup` then `draco` (§8.1); with scanned textures add `gltf-transform resize --width 1024 --height 1024` |
| Interiors too dark / too bright | `render_views.py` meters every interior view with a tiny test render and sets its exposure so the room matches UA-01, which was tuned by eye against its Gemini image (log line `[exposure] ...`). Turn it off with `--no-autoexpose`. In the viewport, set *Color Management → Exposure* to about 2 and *Look* to *AgX - Base Contrast* |
| Backdrop looks darker than the sky | Select `BG_cyclorama`, material `M_cyclorama`, raise Emission Strength (1.0 → 1.5) |
| Website models are white | Re-export with the current `export_web.py` (it flattens procedural materials to palette colours) |

## 12. Budget summary

| Item | Cost |
|---|---|
| All software in this guide | **$0** |
| Assets (Poly Haven, ambientCG, Megascans, BlenderKit free, Sketchfab CC) | **$0** (optional paid packs $50–300) |
| AI image generation (Midjourney / Gemini / Flux) | About $10–60 per month while generating |
| Google 3D Tiles (optional) | Pay-as-you-go (small for a few imports, so check current pricing) |
| Hosting (Cloudflare Pages / Netlify) | **$0** plus a domain at about $12 per year |
| Optional Unreal Pixel Streaming | About $1–3 per GPU-hour |

## One command for everything (Windows): `run_pipeline.ps1`

From `D:\3d-design` in PowerShell:

```
powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1 -Quick
```

This runs, in order:
1. `git pull`
2. `fetch_assets.py` (Poly Haven textures, sky image, trees, furniture)
3. `blenderkit_picker.py` (search the first time, then install the picks)
4. `build_all.py`
5. A render

`-Quick` renders only UA-01 at half size with 128 samples, to check things fast. Without `-Quick` it renders every
interior camera at 4K with 256 samples (hours on two Quadro P2000s).

Options:
* `-Views stills`: exterior cameras instead of interiors.
* `-Only UA-01,UA-03`: just these cameras.
* `-Search`: refresh the BlenderKit candidates.
* `-NoRender`: stop after the build.
* `-Blender "<path to blender.exe>"`: use a different Blender (the default is `D:\New Folder\blender.exe`).
