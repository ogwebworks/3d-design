# The Meridian Wilshire: 3D real-estate walkthrough

A 20-storey luxury residential tower on Wilshire Blvd, Los Angeles (a fictional project), taken from
**AI concept images**, to a **Blender model**, to an **interactive 3D walkthrough website**.

![Hero camera, matched to reference EXT-01](docs/img/render_hero.jpg)

**Status:** phase 2 done. All **71 reference images** you generated are analysed and built into the Blender
pipeline (see [docs/06_IMAGE_ANALYSIS.md](docs/06_IMAGE_ANALYSIS.md)). One command builds the furnished,
detailed scene with the LA background taken from your own images.

**Photoreal route (phase 3):** procedural Blender alone won't look like a photograph, so the model now
hands off to real-world data and tools: **real LA photogrammetry** (Google 3D Tiles fitted around the tower),
**Twinmotion** for scanned materials, furniture, plants, people and film, and an **AI finishing pass** with
depth/normal guides. Step by step: [docs/07_PHOTOREAL_HYBRID.md](docs/07_PHOTOREAL_HYBRID.md).

| Aerial (EXT-02 camera) | Unit A living room (UA-01 camera) |
|---|---|
| ![](docs/img/render_aerial.jpg) | ![](docs/img/render_UA-01.jpg) |
| **Grand lobby (AMN-01 camera)** | **Pool deck (AMN-07 camera)** |
| ![](docs/img/render_lobby.jpg) | ![](docs/img/render_pool_deck.jpg) |

*Headless test renders: Cycles on CPU, 48 samples + denoise, procedural materials (before `fetch_assets.py`).*

## What's in this repo

| Path | What it is |
|---|---|
| [`docs/01_DESIGN_BIBLE.md`](docs/01_DESIGN_BIBLE.md) | Every design decision: stack, plans, units, exterior and interior materials, furniture, sanitary ware, lighting, consistency rules |
| [`docs/02_IMAGE_PROMPTS.md`](docs/02_IMAGE_PROMPTS.md) | **71 ready-to-paste prompts** (exterior, amenities, Unit A, Unit B, penthouse, plans, material/furniture/sanitary sheets), Style DNA blocks, tool settings for consistency |
| [`docs/03_IMAGES_TO_BLENDER.md`](docs/03_IMAGES_TO_BLENDER.md) | How images become a 3D model: camera matching, facade, landscape, background, interiors, QC |
| [`docs/04_ASSET_LIBRARY.md`](docs/04_ASSET_LIBRARY.md) | Free software, add-ons, models, textures, plants and LA map/terrain data, with licences |
| [`docs/05_PC_EXECUTION_GUIDE.md`](docs/05_PC_EXECUTION_GUIDE.md) | **Step-by-step guide for your PC**: hardware, installs, commands, rendering, website, deployment, troubleshooting |
| [`docs/06_IMAGE_ANALYSIS.md`](docs/06_IMAGE_ANALYSIS.md) | **What your 71 images told the model**: measured values, sampled colours, conflicts and how each was resolved |
| [`docs/07_PHOTOREAL_HYBRID.md`](docs/07_PHOTOREAL_HYBRID.md) | **Photoreal hybrid**: Google 3D Tiles (real LA), Twinmotion (materials, people, video), AI finishing (Gemini / ComfyUI) |
| [`spec/building_spec.json`](spec/building_spec.json) | Single source of truth that every script reads (now fitted to your images) |
| [`reference_images/`](reference_images/) | Your 71 reference images, by set |
| [`blender/build_all.py`](blender/build_all.py) | **One command** for the whole detailed scene → `blender/out/meridian_detailed.blend` |
| [`blender/build_tower.py`](blender/build_tower.py) | Shell, L-shaped podium, porte-cochère, pool deck, fins, balconies, L17 setback, fin-pergola crown, street, sun, sky, cameras |
| [`blender/build_interiors.py`](blender/build_interiors.py) | Furnished Unit A + B (instanced on every typical floor), lobby, gym, sky lounge, penthouse; `REF_` cameras overlaid with your images |
| [`blender/build_background.py`](blender/build_background.py) | 3D LA city carpet (to 4.3 km), ground, and a 360° cyclorama |
| [`tools/make_cyclorama.py`](tools/make_cyclorama.py) | Cuts the mountains, Downtown and ocean skylines out of **your** images → `assets/backdrop/la_cyclorama.png` |
| [`blender/materials_lib.py`](blender/materials_lib.py), [`blender/veg_lib.py`](blender/veg_lib.py) | 56 materials from the DET-00 palette (procedural, or scanned when downloaded); procedural palms, olives, trees |
| [`blender/fetch_assets.py`](blender/fetch_assets.py) | Downloads free CC0 scanned textures, plant models and a cloudy sunset sky (HDRI) from Poly Haven |
| [`blender/asset_swap.py`](blender/asset_swap.py) | Drop real palm/olive models in `assets/models/palm|olive/`, and they replace the procedural ones everywhere |
| [`blender/render_views.py`](blender/render_views.py) | Batch renders 4K stills, reference matches with comparison sheets, 8K 360° panoramas, animations, AI guide passes (`aipass`) |
| [`blender/integrate_google_tiles.py`](blender/integrate_google_tiles.py) | Fits imported Google 3D Tiles to the model: rotate/offset, ground to z=0, clears the plot and street, removes the procedural city underneath |
| [`blender/export_twinmotion.py`](blender/export_twinmotion.py) | FBX for Twinmotion / D5 / Lumion (building, interiors, city), plus a camera list and a material replacement map |
| [`blender/export_web.py`](blender/export_web.py) | Exports the glb and metadata for the website |
| [`web/`](web/) | three.js walkthrough: floor picker, cut-away into furnished floors, 360° tour viewer, photo gallery (`web/gallery/`, edit `gallery.json` to add photos) |

## Quick start
```bash
python blender/fetch_assets.py
```
```bash
blender -b -P blender/build_all.py
```
```bash
blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- stills
```
```bash
blender -b blender/out/meridian_detailed.blend -P blender/export_web.py
```
```bash
cd web && python -m http.server 8080
```
Then open http://localhost:8080. The first command is optional: without it, everything renders with procedural materials.

| Website: floor picker | Website: cut-away of L10 |
|---|---|
| ![](docs/img/web_viewer.png) | ![](docs/img/web_viewer_cutaway.png) |

## Workflow
1. ~~Generate the images with doc 02~~ ✔ done (71 images in `reference_images/`).
2. ~~Build the model from the images~~ ✔ done: `build_all.py` (decisions in doc 06; change anything in the spec and rebuild).
3. On your PC: fetch scanned assets, build, render stills, panos and films, export the web model and deploy (doc 05).
