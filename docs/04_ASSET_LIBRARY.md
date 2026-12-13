# 04 — Free assets, add-ons and data sources (checked December 2026)

**Licence key:** **CC0** = public domain, no credit needed · **CC-BY** = free, credit the author ·
**RF** = royalty-free under the site's licence · **Std** = the marketplace's standard licence (read it) ·
**ODbL** = credit OpenStreetMap and share-alike for the data.
Always keep a `CREDITS.md` with every asset's source and licence. You need it for a commercial real-estate site.

---

## 1. Software (all free)

| Tool | Use | Where |
|---|---|---|
| **Blender 5.2 LTS** (supported to July 2028) or **5.3** (latest, Nov 2026) | Modelling, materials, lighting, Cycles/EEVEE rendering, glTF export | blender.org/download |
| **fSpy** + importer (`tiktuk/fspy-blender` fork for 4.2+) | Camera matching from images | fspy.io · github.com/tiktuk/fspy-blender |
| **Img2cube** (extension) | Camera match inside Blender (free) | extensions.blender.org |
| **ComfyUI** + SDXL/Flux + ControlNet + IP-Adapter | Local AI images driven by Blender depth renders (the reverse pipeline) | github.com/comfyanonymous/ComfyUI |
| **GIMP / Krita** | Texture cleanup | gimp.org · krita.org |
| **Materialize** | Normal/roughness/AO maps from a photo | boundingboxsoftware.com/materialize |
| **ffmpeg** | Encode animation frames into MP4/WebM | ffmpeg.org |
| **Node.js 22 LTS** + `@gltf-transform/cli` | Compress glb (Draco/Meshopt + KTX2 textures) | nodejs.org |
| **VS Code** | Edit the website and scripts | code.visualstudio.com |
| **Git + GitHub Desktop** | Version control | git-scm.com |
| **QGIS** (optional) | Prepare LA terrain/lidar GeoTIFFs | qgis.org |
| **Brush / Nerfstudio (gsplat)** (optional) | Train Gaussian splats from Blender renders | github.com/ArthurBrussee/brush · nerf.studio |

## 2. Blender add-ons and extensions

| Add-on | Free? | Use |
|---|---|---|
| **Archimesh** (official extension) | Free | Parametric walls, doors, windows, kitchens, stairs |
| **Bonsai** (formerly BlenderBIM) | Free, open source | Full BIM/IFC: real walls, slabs, plans and sections, quantity take-off |
| **Building Tools** | Free (GitHub) | Fast facade, window and balcony modelling |
| **Sun Position** (official extension) | Free | Exact sun for lat/long/date/time and sky sync |
| **BlenderGIS** | Free (GitHub) | Import GeoTIFF terrain, satellite basemaps, OSM |
| **Blosm** | Free (OSM, terrain, Google 3D Tiles) / Pro paid | Real LA city context. Google tiles need your own API key with billing enabled |
| **BlenderKit** | Free tier + paid | In-app library of models, materials, HDRIs (free assets are RF or CC0) |
| **Poly Haven asset browser** | Free | Drag-and-drop CC0 assets |
| **Node Wrangler** (built in) | Free | Fast PBR material setup (Ctrl+Shift+T) |
| **Sapling Tree Gen** (extension) | Free | Procedural trees |
| **Lightmapper / native Bake** | Free | Bake lighting for the real-time web model |
| **glTF 2.0 exporter** (built in) | Free | Web export with Draco |
| *Optional paid, worth knowing:* Botaniq (plants), Photographer (physical camera), SimpleBake, Scatter, Blenspy, Perspective Plotter | Paid | Speed-ups only. Everything in this project can be done without them |

## 3. Model and texture libraries

| Library | Licence | Best for |
|---|---|---|
| **Poly Haven** — polyhaven.com | **CC0** | HDRIs (golden-hour skies), photo-scanned materials (wood, stone, plaster, fabric), props and furniture |
| **ambientCG** — ambientcg.com | **CC0** | 2,000+ PBR materials: travertine, marble, wood floors, concrete, tiles, fabric |
| **ShareTextures** — sharetextures.com | **CC0** | Textures plus furniture models, good fabrics and woods |
| **Quixel Megascans on Fab** — fab.com | **Free again since Nov 2026** (Fab Standard License, usable in Blender) | Scanned surfaces, **Megaplants** (palms, olives, agave), 3D props: the top quality |
| **BlenderKit** — blenderkit.com | RF / CC0 (free tier) | Furniture, sanitary ware, kitchens, cars, people, materials, directly in Blender |
| **Sketchfab** — sketchfab.com | Filter: *Downloadable* + **CC0 / CC-BY** | Furniture, bathroom fixtures, palms, cars. Check each model's licence |
| **Fab free listings** — fab.com | Std | Free monthly assets, architectural interiors |
| **Blender Studio** — studio.blender.org | CC-BY | Production assets and learning |
| **CGTrader / TurboSquid free sections** | Royalty-free (site licence) | Furniture, sanitary ware. Quality varies |
| **3D Warehouse** (SketchUp) | Their terms (restrictive for commercial redistribution) | Reference only; import via `.dae` |
| **Manufacturer BIM/CAD downloads** (sanitary, kitchen, lighting brands; BIMobject) | Usually free to use in projects | Exact-scale tubs, toilets, faucets, appliances. Strip logos |
| **IES light profiles** — lighting manufacturers' sites, ieslibrary.com | Free | Realistic downlight beams |
| **Free HDRI skies** — Poly Haven, ambientCG, HDRI-Skies free section | CC0 / free | Sky and lighting |

### Picks per item (start here)

| Item | Where to look first |
|---|---|
| White oak plank floor | ambientCG "WoodFloor" series, Poly Haven "wood_floor" sets |
| Walnut veneer | ambientCG "Wood" (dark), ShareTextures walnut |
| Calacatta marble | ambientCG "Marble", Poly Haven marble, Megascans marble slabs |
| Travertine | ambientCG "Travertine", Megascans travertine |
| Bouclé / linen | ShareTextures fabric, BlenderKit fabric materials |
| Brushed brass | Procedural (values in doc 03 §3.5) |
| Sofa / lounge chair / coffee table | BlenderKit (filter *free*), Sketchfab CC-BY, Poly Haven furniture |
| Bed / nightstands | BlenderKit, ShareTextures models |
| Freestanding tub, wall-hung WC, vanity | BlenderKit, Sketchfab (search "freestanding bathtub", "wall hung toilet"), manufacturers' BIM |
| Kitchen | Archimesh kitchen cabinets, then our walnut/Calacatta materials |
| Fan palms / olives / agave | Megascans Megaplants (Fab), BlenderKit, Sketchfab CC-BY |
| Cars | BlenderKit free, Sketchfab CC-BY (no logos) |
| Sky | Poly Haven golden-hour/sunset HDRIs, or the physical Sky Texture already in the scene |

## 3b. Furniture swap: real models instead of the procedural placeholders

The furniture that `build_interiors.py` builds from code is a **placeholder**: right size, right place, right
colours, but simple shapes. That is the main reason renders still look "3D". Professional studios never model this
furniture by hand; they drop in detailed library models. The pipeline now does the same automatically:

1. Every placeholder carries a swap kind (`ob["swap"]`, list below).
2. Put one model file (`.blend`, `.glb`, `.gltf`, `.fbx` or `.obj`) in `assets/models/furniture/<kind>/`.
3. Re-run `build_all.py`. `asset_swap.swap_furniture()` replaces **every** placeholder of that kind in the
   building, in all 76 unit copies, at the same position and facing. The model must face **-Y** (front towards
   the viewer in Blender's Front view, numpad 1); rotate it in its own file if it does not.
   Models keep their real-world size. Sofas, desks, benches and block tables are scaled to the placeholder's width.

`python blender/fetch_assets.py` already downloads the free Poly Haven models that fit the style:
`lounge_chair` (oak and leather armchair, recoloured cognac), `lounge_chair_ottoman` (mid-century leather lounge
chair) and `pendant_globe` (opal glass globe). Most of Poly Haven's other furniture is antique or rustic and does
not suit the Meridian.

| Kind (folder name) | Where used | Free model to look for (BlenderKit free tier / Sketchfab "Downloadable") |
|---|---|---|
| `sofa_curved` | UA-01, PH-01 living | "curved boucle sofa", "Pierre Augustin Rose"-style crescent sofa |
| `sofa` | UB-01, sky terrace | "linen sofa 3 seater", "Belgian slipcover sofa" |
| `sofa_sectional` | (spare) | "modular sectional boucle" |
| `lounge_chair` | living rooms, PH, sky lounge | "safari chair leather", "lounge chair oak leather" |
| `tub_chair` | sky lounge (36) | "swivel tub chair", "barrel chair velvet" |
| `dining_chair_cane` | UA-01, UB-01, PH, balcony | "bentwood cane chair", "Thonet 811" style |
| `counter_stool` / `bar_stool` | kitchens / sky bar | "boucle counter stool", "leather bar stool" |
| `coffee_table_round` / `coffee_table_block` | living rooms | "travertine coffee table round", "travertine block table" |
| `bed` | UA-03, UA-05, UB | "upholstered bed linen" (the placeholder includes nightstands and lamps, so pick a bed *set*) |
| `desk`, `bench` | UA-05, UA-07, UA-03 | "oak writing desk", "leather bench" |
| `floor_lamp` | UA-01 | "linen floor lamp" |
| `olive_pot`, `agave_pot` | living rooms, balcony | "olive tree pot", "agave terracotta" (Fab / Megascans plants are best) |
| `toilet` | baths | "wall hung toilet" |
| `treadmill`, `spin_bike`, `power_rack`, `weight_bench`, `cable_machine`, `dumbbell_rack` | gym | "treadmill", "spin bike", "power rack" |

**Decor (automatic, Poly Haven CC0):** `fetch_assets.py` also downloads a white ceramic bottle vase (`decor_vase`)
and a carved wooden bowl (`decor_bowl`). When they are present, every vase and bowl drawn on consoles, islands,
coffee and dining tables and shelves becomes a placeholder, and `asset_swap.py` puts the scanned object there
instead, sized to the spot. To use other objects, drop a model into `assets/models/furniture/decor_vase/` or `decor_bowl/`.

**Automatic BlenderKit picker (recommended):** `blender/blenderkit_picker.py`
1. `python blender/blenderkit_picker.py search` searches BlenderKit's **free** models for every kind. It drops
   wrong objects (by keywords and by a realistic size range per kind), ranks the rest by vote-weighted rating, and
   writes `renders/blenderkit/picks.html` (numbered pictures) and `renders/blenderkit/picks.txt` (one line per
   kind).
2. `picks.txt` says `auto` for every kind: the model hand-checked against the Gemini images (`CURATED` in the
   script). That model is always fetched, even if the search would not find it:
   - **Curved sofa** (cream crescent, gold legs; recoloured oatmeal bouclé) and the Grammercy linen sofa
   - **"Ficus tree"**, a willow-leaf standard tree that reads as the potted olive. It gets a terracotta pot, is scaled to
     the planned height, and its crown is held to 1.5 m wide
   - wood-and-cane dining chair, frame recoloured walnut
   - Turoy cognac swivel chair (sky lounge), Floss upholstered bed
   - stools, a floor lamp and a tall palm

   Round coffee tables and gym machines stay as placeholders, because no free model beat them. To choose another
   model, replace `auto` with a picture number from picks.html, the first 8 letters of a BlenderKit id, or `0` for the
   placeholder. When the checked defaults change, `install` refreshes the candidate list by itself.
3. `python blender/blenderkit_picker.py install` downloads the picks into the swap folders and credits them in
   `assets/BLENDERKIT_CREDITS.md`. Free models download without a login; if BlenderKit ever asks for one, pass
   `--key <your API key>` (BlenderKit website > profile > API key).

`run_pipeline.ps1` runs these steps automatically before every build and render.

**Manual BlenderKit route (any model, including ones the picker does not offer):**
1. Install the BlenderKit add-on and log in (free account).
2. *File > New > General*. The default cube, camera and light can stay: the importer ignores cameras and lights. Delete the cube.
3. In the BlenderKit search bar choose *Models*, type the search from the table, tick *Free only*, and drag the model onto the centre of the grid.
4. Press numpad **1** (Front view). You must be looking at the model's **front**. If you see its back or side, press `R` `Z` `180` (or `90`) and Enter. Then press `Ctrl+A` > *All Transforms*.
5. *File > External Data > Pack Resources*. This keeps the textures inside the file; BlenderKit otherwise links them from its cache.
6. Use *File > Save As* to save it as `assets/models/furniture/<kind>/<name>.blend` (create the folder).
7. Repeat for the other kinds, then rebuild. Only one model per folder is used (the first by name).

Check each model's licence. BlenderKit free and Royalty Free are fine for marketing renders; Sketchfab CC-BY needs
a credit line.

**Polygon budget.** Scanned models can be enormous: Poly Haven's jacaranda tree is 3.9 M polygons, and the island
trees are 1.1 to 1.6 M. With 1,366 street trees and the textures at full size, rendering used 8.6 GB of RAM and crashed on
the P2000 workstation. `asset_swap.py` now reduces any model above its budget with a Decimate (collapse). The budgets are
350 k for palms and olives, 300 k for street trees and 150 k for furniture. This happens once and the result is cached in
`assets/models/_lod/`; later builds load the cache. To keep full detail, set the environment variable
`MERIDIAN_POLY_BUDGET=0`. At render time, `render_views.py` also caps textures at 2048 px (`--texlimit`).

## 4. Real-world LA data

| Data | Licence | Use |
|---|---|---|
| **OpenStreetMap** (via Blosm / BlenderGIS) | ODbL, credit "© OpenStreetMap contributors" | Real streets and building footprints around Wilshire |
| **USGS 3DEP lidar & DEM** (The National Map, LidarExplorer, OpenTopography, AWS public bucket) | Public domain | Exact terrain, hills and mountains for LA |
| **SRTM / Terrarium tiles** (Blosm) | Public / free | Quick terrain |
| **Google Photorealistic 3D Tiles** (Blosm or Tile Importer) | Google Maps Platform terms (paid API, attribution required, limits on use) | Photoreal surroundings for reference and backdrop |
| **LA County GIS Hub / LA City GeoHub** | Open data | Parcels, building footprints with heights, street centrelines |
