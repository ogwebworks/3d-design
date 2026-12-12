# 03 — From your images to an exact 3D building in Blender

This document covers **what happens after you send me the images**: how each image becomes geometry, materials,
furniture, lighting and background in Blender, and what I need from you. The scripts in [`/blender`](../blender)
already build the base model from the spec. The images then drive the **detailing pass**.

> **Status (phase 2 done):** this workflow has been run on your 71 images. The results are in
> **[06_IMAGE_ANALYSIS.md](06_IMAGE_ANALYSIS.md)** and in the scripts: `build_all.py` builds the fitted shell,
> furnished interiors, reference-matched cameras and the background made from your own skylines. The sections
> below remain the method for further refinement (fSpy fine-matching, scanned assets, hero polish).

---

## 1. The honest picture

| Fact | What it means for us |
|---|---|
| AI images are **not measured drawings**. Two images of "the same" building usually disagree (fin counts, balcony lengths, window rhythm) | The **spec is the master**. Images decide *look, proportion, materials and mood*. Where images conflict, I follow the spec and the anchor image (EXT-01), and I'll list every conflict for you to decide |
| One image shows only one side of an object | Hidden sides are designed to match the bible (doc 01) |
| AI interiors often have impossible geometry (a window where the core is, 4 m ceilings in a 3.4 m floor) | Rooms are fitted to the real plan (12.2 × 13 m Type A, etc.). Furniture and finishes are copied from the image |
| "Exact same background" | A real LA background is reproduced in 3D from real map data (§4). The AI image's own sky and distant city can also be used as a **camera-mapped backplate**, so hero renders match the image pixel-for-pixel |

The result: a model that **looks like your images** and also **holds together** in a 360° walkthrough, which no
set of AI images can do on its own.

---

## 2. What I need from you (checklist)

- [ ] Images named by shot ID (`EXT-01.png` …) in `reference_images/<set>/`, at least 2048 px
- [ ] `reference_images/LOG.md` with the tool, model, seed and prompt for each image
- [ ] For each set, your **favourite** image marked (e.g. `UA-01_FINAL.png`). That one wins any conflict
- [ ] Decisions: keep the name "The Meridian Wilshire"? Real or fictional address? Metric or imperial labels on the website?
- [ ] Your PC specs (GPU model + VRAM, RAM), so I can set the polygon and texture budgets

---

## 3. The image-to-3D workflow, step by step

### 3.1 Camera matching (every exterior and interior image)
For each image I recover the **camera position, focal length and orientation**, so the 3D model can be checked by
overlaying it on the image.

* **fSpy** (free, standalone app, fspy.io) → `.fspy` file → imported with the **fSpy-Blender importer**
  (stuffmatic/fSpy-Blender; for Blender 4.2+ use the maintained fork `tiktuk/fspy-blender`).
  Alternatives inside Blender: **Img2cube** (free extension, 4.2+), or Blenspy / Perspective Plotter (paid).
* Known dimensions used as references: floor-to-floor 3.4 m, 3 m fin spacing, 1.07 m rail height, 2.4 m door height,
  0.9 m kitchen counter height, 0.45 m sofa seat height.
* The image is loaded as the **camera background** (Camera → Background Images) at 50% opacity. Then the model is adjusted until edges line up.

### 3.2 Exterior detailing (EXT images)
1. Run `blender/build_tower.py`. It gives exact massing, slabs, fins, balconies and rails.
2. Camera-match EXT-01, EXT-02 and EXT-05, then adjust spec values to fit the anchor image (fin depth, slab band, podium slot widths, canopy size). Re-run the script, since everything is parametric.
3. Replace the box proxies with real detail:
   * **Curtain wall:** unitised frames with 50 mm sightlines, spandrel shadow boxes and operable vents, made with **Geometry Nodes** arrays (one module instanced thousands of times keeps memory low).
   * **Fins:** bevelled extrusions with a slight taper. Anodised champagne uses a Principled BSDF (metallic 1, roughness 0.35, anisotropic 0.3).
   * **Glass:** a real double pane with thickness, IOR 1.52, slight bronze absorption, and **interior "fake rooms"** (an interior-mapping shader or simple boxes with furniture silhouettes and warm emission) so windows look lived-in at night.
   * **Travertine:** a scanned PBR set (ambientCG / Poly Haven / Megascans) with 1.2 × 0.6 m panel joints made by a joint mask.
4. Lighting: the **Sun lamp + physical sky** created by the script are already at the correct LA solar angle for 24 Oct, 17:45. For the dusk set, the sun goes below the horizon and every unit gets an emission "lived-in" card at 2700 K, randomised per unit with a Geometry-Nodes random value.

### 3.3 Landscape and street
* **Palms (Washingtonia robusta):** free CC0 or CC-BY palms from Poly Haven, BlenderKit (free tier) or Sketchfab
  (filter *Downloadable + CC licence*), or Megascans Megaplants (free on Fab since Nov 2026). They replace the
  `PROXY_palm_*` objects in the script using Geometry Nodes "Instance on Points" at the proxy positions.
* **Olives, agave, grasses:** Megascans / Megaplants, BlenderKit, Poly Haven. Scattered with Geometry Nodes or the free *Scatter* tools.
* **Cars and street furniture:** BlenderKit (free tier), Sketchfab CC0/CC-BY, Poly Haven. No real logos.
* **People (optional):** free 2D cut-outs or rigged figures from BlenderKit or Renderpeople free samples. Keep them small and blurred.

### 3.4 The background: "the same background" in 3D
There are three levels. Pick by budget and accuracy:

| Option | Accuracy | Cost | How |
|---|---|---|---|
| **A. Real 3D city from map data** | ★★★★★ real LA | Free (OSM) / pay-as-you-go (Google) | The **Blosm** add-on: import **OpenStreetMap** buildings and roads (free, ODbL, you must credit OSM) and **terrain** (SRTM/Terrarium). Or **Google Photorealistic 3D Tiles** for photoreal real-world surroundings (needs a Google Maps Platform key with billing enabled; read and follow Google's attribution and usage terms. Some uses, such as offline caching or editing the tiles, are restricted) |
| **B. Real terrain + skyline backdrop** | ★★★★ | Free | **USGS 3DEP lidar / DEM** for LA (public domain) via The National Map / OpenTopography → GeoTIFF → Blender (*BlenderGIS* add-on, or a displace modifier). Then a distant **Downtown LA skyline card** or a 360° HDRI horizon |
| **C. Camera-mapped backplate from your AI image** | ★★★ looks exactly like the image from that one camera | Free | Use EXT-01's own background as a **camera projection** on large planes/terrain (UV Project modifier from the matched camera). It's pixel-perfect for that view and degrades as the camera moves away. Ideal for hero stills and short moves |

**Recommended mix:** A (OSM massing within ~1 km, re-skinned with generic facade materials), plus B (terrain and
mountains), plus a **sky HDRI** (Poly Haven, CC0, e.g. a clear golden-hour sky). Use C only for the marketing hero frames.

> Context buildings are generic on purpose. Copying real neighbouring buildings' designs into marketing may
> mislead buyers, and Google tiles carry usage terms, so use them as background reference only.

### 3.5 Interiors (UA / UB / PH / AMN images)
1. **Plan first:** room rectangles from the spec (`units.*.rooms`). Walls go in from PLAN-01 to PLAN-04, using
   the Blender **Archimesh** extension (walls, doors, windows, kitchen cabinets) or **Bonsai (ex-BlenderBIM)** if you want a real IFC/BIM model and drawings.
2. **Camera-match** each interior image, then place walls, windows, millwork and furniture to line up.
3. **Furniture:** for every visible item, find the closest free asset (doc 04 lists the sources), or model it.
   DET-01 … DET-13 product sheets are the targets. Simple items like the travertine table, walnut slab table, bed
   plinth and vanity are modelled directly (10–30 min each). Upholstery comes from BlenderKit or Sketchfab, then gets our bouclé/linen materials.
4. **Sanitary ware:** freestanding tub, wall-hung toilet, vanity basins, brass fixtures. Free models on BlenderKit
   and Sketchfab, and manufacturers' free BIM/CAD downloads (many brands publish free `.dwg`/`.rfa`/`.3ds` files: check each licence, and remove brand logos).
5. **Materials:** a PBR library (doc 04). Specific looks:
   * **White oak plank:** a Poly Haven / ambientCG wood set, with per-plank random tint and length via a *Plank* node group (free node setups on BlenderKit).
   * **Calacatta Oro:** a high-res marble scan, or texture extracted from the AI image (see 3.6).
   * **Bouclé:** a ShareTextures / BlenderKit fabric, with a micro-displacement loop texture.
   * **Brushed brass:** metallic 1, roughness 0.28, anisotropic 0.6, base colour `#B08D57`.
6. **Lighting:** sun through the windows (same solar angle), the sky as fill, 2700 K IES downlights (free IES profiles
   from lighting manufacturers' sites), and emission strips in coves. **Light Linking** keeps practicals from blowing out walls.

### 3.6 Taking textures straight from your images
* Crop flat areas (marble slab, travertine, rug) from the AI image, then make them tileable and generate normal/roughness maps with **Materialize** (free, Windows) or **ArmorLab**, or by hand in GIMP/Krita.
* **AI image-to-3D for small props only** (vase, sculpture, lamp): Hunyuan3D, TRELLIS, TripoSR (free, open source)
  or online services. Never use them for architecture: the topology and scale are unreliable.

### 3.7 Quality control (I do this for each image)
1. Overlay the matched camera on the image: edges should be within about 1% of frame width.
2. Check scale with a human figure: eye height 1.6 m, door 2.4 m.
3. Check that materials match DET-00 under neutral light.
4. Do a side-by-side render vs image (same camera, AgX, same exposure) and fix differences.

---

## 4. How the 3D work maps to the walkthrough website

| Output | Made with | Used on the site as |
|---|---|---|
| Hero stills 4K | `render_views.py -- stills` | Landing page, gallery |
| 360° panoramas 8K | `render_views.py -- panos` (positions in `spec.panorama_nodes`) | "360° tour" buttons per floor (already wired in `web/app.js`) |
| Flythrough videos | `render_views.py -- anim CAM_orbit` / `CAM_entry_walk` + ffmpeg | Hero background video, "Arrival" film |
| Real-time model (glb) | `export_web.py` + gltf-transform | Interactive floor picker / cut-away in the browser |
| (Advanced) Gaussian splat | render 200–400 views → train 3DGS → Spark viewer | Free-roam photoreal walk in the browser (see doc 05 §9) |

## 5. Turnaround once your images arrive (approximate)

| Phase | Work | Effort |
|---|---|---|
| 1 | Camera-match all exteriors, tune the spec, re-run the generator | 1–2 days |
| 2 | Facade detail, materials, landscape, context and background | 3–5 days |
| 3 | Amenities (L1, L2, L3, L20) | 4–6 days |
| 4 | Unit A, Unit B, Penthouse interiors (fully furnished) | 6–10 days |
| 5 | Lighting, renders, panoramas, videos | 3–5 days (render time depends on your GPU) |
| 6 | Website integration and deployment | 2–3 days |

The other floors don't need separate interiors: identical typical floors reuse the same unit files as **linked
library overrides**, so one Unit A file serves all 52 Type A residences.
