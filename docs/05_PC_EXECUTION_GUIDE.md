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
│   ├── build_tower.py           ← generates the full building from the spec
│   ├── render_views.py          ← stills / 360 panoramas / animations
│   ├── export_web.py            ← glb + metadata for the website
│   └── out/                     ← .blend files (created)
├── reference_images/            ← your AI images go here (by set, named by shot ID)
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

## 5. Phase 3: Build the base model (5 minutes)

```powershell
blender -b -P blender/build_tower.py -- --out blender/out/meridian_massing.blend
```
Output: `[done] 208 objects … roof at 75.1 m, crown top at 79.1 m`.
Open `blender/out/meridian_massing.blend`:
* Collections: `MERIDIAN_WILSHIRE / Site, Context, Podium (LEVEL_L1, L2), Tower (LEVEL_L3 … L20, CROWN)`. Each object is named `L10__glass`, `L10__fins`, and so on.
* Cameras: `CAM_hero_exterior`, `CAM_aerial_sw`, `CAM_aerial_ne_skyline`, `CAM_entry`, `CAM_pool_deck`, plus the animated `CAM_orbit` (600 frames) and `CAM_entry_walk` (720 frames).
* Press **Numpad 0** to look through the active camera, and **Z → Rendered** to see Cycles.

**Change the design:** edit `spec/building_spec.json` (e.g. `"fin_spacing": 2.25`, a floor height, or plate sizes) and re-run.
Flags: `--no-interiors`, `--no-context`, `--no-proxies`.

**Checkpoint:** the Rendered viewport shows a golden-hour tower with balconies and a pool deck.

## 6. Phase 4: Detailing (from your images)
Do this in a **copy**: *File → Save As → `blender/out/meridian_detailed.blend`*. Never hand-edit the generated
massing file, because the script overwrites it.

Recommended structure, so 20 floors stay fast:
* `assets/units/unit_A.blend`, `unit_B.blend` and `penthouse.blend`, each a furnished interior in its own file.
* In the main file, use *File → Link* to bring each unit collection in, then place it on every floor with Geometry Nodes or linked duplicates (Alt+D). One file to edit updates every floor.
* `assets/amenities/*.blend` for the lobby, gym, spa, pool deck and sky lounge.
* Materials live in one `assets/materials.blend`, marked as an **Asset Library** (*Preferences → File Paths → Asset Libraries*), so every file uses identical materials.

Then follow **doc 03 §3** (camera matching, facade, landscape, background, interiors, QC).

Performance tips:
* Use **instances** for chairs, fins, palms and mullions: thousands of copies cost almost nothing.
* Use **Simplify** (*Render Properties → Simplify*) for viewport speed, and **Texture Limit 2048** in the viewport.
* Turn on persistent data (*Cycles → Performance → Persistent Data*) for animation.
* Hide the **Context** collection while working on interiors.

## 7. Phase 5: Render

### 7.1 Stills (4K)
```powershell
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- stills
```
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
npx @gltf-transform/cli optimize web/models/meridian.glb web/models/meridian.glb --compress draco --texture-compress webp --texture-size 2048
```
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

**Recommended combination:** real-time exterior and floor picker (built) + 360° tours of each unit type and amenity
(built) + a hero film. Then add a Gaussian-splat free-roam for Unit A and the penthouse as a "wow" feature.

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `blender` not recognised | Add the Blender folder to PATH (Phase 1 step 1) or use the full path in quotes |
| Render is black or very dark | View transform must be **AgX**. Check that the Sun lamp is enabled and the sky strength is above 0 |
| "Out of GPU memory" | Lower texture sizes, use *Simplify → Texture Limit*, render panos at `--pct 50`, or switch to CPU (`--cpu`) |
| Glass looks white or opaque | Check that interior walls aren't on the facade line. The glass material must have Transmission 1 (the script sets it) |
| Website shows "massing from building_meta.json" | `web/models/meridian.glb` is missing. Run `export_web.py` |
| Website blank when double-clicking index.html | Run `python -m http.server` in `web/` (browsers block file:// loads) |
| 360° view says "No panorama yet" | Render it: `render_views.py -- panos --only <id>` |
| Fireflies or noise | More samples, turn caustics off (already off), clamp indirect to 10, keep OptiX denoise on |
| glb too big | Use the `gltf-transform optimize` command with `--texture-size 1024`, and decimate distant props |

## 12. Budget summary

| Item | Cost |
|---|---|
| All software in this guide | **$0** |
| Assets (Poly Haven, ambientCG, Megascans, BlenderKit free, Sketchfab CC) | **$0** (optional paid packs $50–300) |
| AI image generation (Midjourney / Gemini / Flux) | About $10–60 per month while generating |
| Google 3D Tiles (optional) | Pay-as-you-go (small for a few imports, so check current pricing) |
| Hosting (Cloudflare Pages / Netlify) | **$0** plus a domain at about $12 per year |
| Optional Unreal Pixel Streaming | About $1–3 per GPU-hour |
