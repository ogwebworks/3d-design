# The Meridian Wilshire: 3D real-estate walkthrough

A 20-storey luxury residential tower on Wilshire Blvd, Los Angeles (a fictional project), taken from
**AI concept images**, to a **Blender model**, to an **interactive 3D walkthrough website**.

![Generated massing, hero camera](docs/img/massing_hero.png)

## What's in this repo

| Path | What it is |
|---|---|
| [`docs/01_DESIGN_BIBLE.md`](docs/01_DESIGN_BIBLE.md) | Every design decision: stack, plans, units, exterior and interior materials, furniture, sanitary ware, lighting, consistency rules |
| [`docs/02_IMAGE_PROMPTS.md`](docs/02_IMAGE_PROMPTS.md) | **71 ready-to-paste prompts** (exterior, amenities, Unit A, Unit B, penthouse, plans, material/furniture/sanitary sheets), Style DNA blocks, tool settings for consistency |
| [`docs/03_IMAGES_TO_BLENDER.md`](docs/03_IMAGES_TO_BLENDER.md) | How your images become an exact 3D model: camera matching, facade, landscape, the real LA background, interiors, QC |
| [`docs/04_ASSET_LIBRARY.md`](docs/04_ASSET_LIBRARY.md) | Free software, add-ons, models, textures, plants and LA map/terrain data, with licences |
| [`docs/05_PC_EXECUTION_GUIDE.md`](docs/05_PC_EXECUTION_GUIDE.md) | **Step-by-step guide for your PC**: hardware, installs, commands, rendering, website, deployment, troubleshooting |
| [`spec/building_spec.json`](spec/building_spec.json) | Single source of truth that every script reads |
| [`blender/build_tower.py`](blender/build_tower.py) | Generates the whole building and site: 20 floors, podium, pool deck, setbacks, crown, sun, sky, cameras and flythrough paths |
| [`blender/render_views.py`](blender/render_views.py) | Batch renders 4K stills, 8K 360° panoramas and animations |
| [`blender/export_web.py`](blender/export_web.py) | Exports the glb and metadata for the website |
| [`web/`](web/) | three.js walkthrough: floor picker, cut-away, 360° tour viewer |

## Quick start
```bash
blender -b -P blender/build_tower.py -- --out blender/out/meridian_massing.blend
```
```bash
blender -b blender/out/meridian_massing.blend -P blender/export_web.py
```
```bash
cd web && python -m http.server 8080
```
Then open http://localhost:8080.

| Website: floor picker | Website: cut-away of L10 |
|---|---|
| ![](docs/img/web_viewer.png) | ![](docs/img/web_viewer_cutaway.png) |

| Aerial (generated massing) | Pool deck camera |
|---|---|
| ![](docs/img/massing_aerial.png) | ![](docs/img/massing_pool_deck.png) |

These are quick test renders of the **generated massing** at low samples, before detailing. The final look comes
from the detailing pass driven by your reference images (doc 03).

## Workflow
1. Generate the images with doc 02, then put them in `reference_images/<set>/<SHOT-ID>.png`.
2. Detail the model from the images, following doc 03 (camera match, materials, furniture, background).
3. Render stills, panos and films, then export the web model and deploy, following doc 05.
