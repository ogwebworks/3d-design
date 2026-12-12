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

## 4. Real-world LA data

| Data | Licence | Use |
|---|---|---|
| **OpenStreetMap** (via Blosm / BlenderGIS) | ODbL, credit "© OpenStreetMap contributors" | Real streets and building footprints around Wilshire |
| **USGS 3DEP lidar & DEM** (The National Map, LidarExplorer, OpenTopography, AWS public bucket) | Public domain | Exact terrain, hills and mountains for LA |
| **SRTM / Terrarium tiles** (Blosm) | Public / free | Quick terrain |
| **Google Photorealistic 3D Tiles** (Blosm or Tile Importer) | Google Maps Platform terms (paid API, attribution required, limits on use) | Photoreal surroundings for reference and backdrop |
| **LA County GIS Hub / LA City GeoHub** | Open data | Parcels, building footprints with heights, street centrelines |
