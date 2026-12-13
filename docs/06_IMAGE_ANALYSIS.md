# 06 — What the 71 reference images told the model

All 71 images you generated (Google Gemini image generation, per `reference_images/LOG.md`) were read one by one.
This document records what was **measured or decided from them**, where they **disagree with each other or
with the plan**, and how each conflict was resolved. Every number listed here is now in
`spec/building_spec.json`, the single source of truth that all Blender scripts read.

Anchor images (they win any conflict): **EXT-01** (hero exterior), **EXT-12** (site plan view), **PLAN-01**
(typical floor plan), **DET-00** (material board).

---

## 1. The image set at a glance

| Set | Folder | Count | Used for |
|---|---|---|---|
| Exterior EXT-01…12 | `reference_images/exterior` | 12 | massing, facade rhythm, podium, crown, site layout, sun, background skyline |
| Amenities AMN-01…07, 10…12 | `reference_images/amenities` | 10 | lobby, fitness, spa, pool deck, lounges, furniture |
| Rooftop AMN-08, AMN-09 | `reference_images/rooftop` | 2 | L20 sky lounge and terrace |
| Unit A UA-01…12, Unit B UB-01…06 | `reference_images/typical_units` | 18 | room layouts, finishes, furniture, sanitary ware |
| Penthouse PH-01…09 | `reference_images/penthouse` | 9 | L17 setback terrace, L18/19 great room |
| Plans PLAN-01…06 | `reference_images/plans` | 6 | core, bays, unit walls, balconies, podium footprint |
| Details DET-00…13 | `reference_images/details` | 14 | colour board and furniture/fixture "catalogue" sheets |

Resolutions vary from 1024×1024 to 1493×640, with 1344×756 the most common. That is enough to read shapes and
colours, but below the 2048 px the prompt pack asked for: fine joints and small text could not be measured.

---

## 2. Exterior — measured and fitted

| Item | Read from | Value now in the spec |
|---|---|---|
| Tower position on the parcel | EXT-01, EXT-02, EXT-12 | tower at the **north-west**, podium/pool wing to the **south-east** |
| Podium shape | EXT-02, EXT-12, PLAN-06 | **L-shaped**: tower base x −24…24 / y −16…15; pool wing x 2…40 / y −34…−16; east wing x 24…40 / y −16…8 |
| Porte-cochère | EXT-01, EXT-02, EXT-04 | west end of the Wilshire frontage, centre (−11, −20), 18 × 8 m, 6 m high, walnut-tone slat soffit with linear LEDs |
| Storefront rhythm | EXT-01, EXT-07 | L1 bronze glazing between 1.2 m travertine piers every 6 m; L2 slot windows |
| Fins | EXT-01, EXT-02, EXT-05 | "pinstripe" look: **major fins every 3.0 m, 0.45 m deep**, plus **minor fins every 1.5 m, 0.2 m deep** |
| Balconies | EXT-01, EXT-10, PLAN-01 | corner "ears" 7.7 × 5.5 m, 2.2 m deep; centre balconies 14 × 1.5 m; white slab edges and glass rails |
| Setback | EXT-01, EXT-03, PH-01 | at **L17, mainly on the south side**: 4 m deep terrace with pergola and two plunge pools |
| Penthouse plates | EXT-01, EXT-10 | L17–19 plate 36 × 22 m (offset +2 m north); L20 30 × 18 m (offset +3 m north) |
| Crown | EXT-10, EXT-01, EXT-08 | **open pergola of fins** with a top ring beam, 4.5 m high; not a solid parapet |
| Pool deck | EXT-12, AMN-07 | 25 m lap pool at x 9…34 / y −30…−25, round spa (r 1.6 m), cabana row, olive grid, fire pits |
| Street | EXT-01, EXT-02 | Wilshire 30 m wide, 5 m sidewalks, Washingtonia palms on both sidewalks (none in the median) |
| Light | EXT-01, EXT-02, EXT-03 | golden hour, sun low in the WSW: modelled as 24 Oct, 17:40 PDT, real LA solar position: azimuth 252°, elevation 4.9° |
| Hero camera | EXT-01 | in the eastbound lanes of Wilshire ~135 m ESE of the tower, 22 mm, heading ~302° (the boulevard recedes left towards the mountains), verticals corrected (shift 0.2) |

## 3. Colours sampled from DET-00 (material board)

| Material | Hex | | Material | Hex |
|---|---|---|---|---|
| Bronze low-e glass | `#6D5A42` | | Cognac leather | `#8A4A22` |
| Champagne aluminium fins | `#BFA77E` | | Oatmeal bouclé | `#D9CFC0` |
| Travertine | `#CCBDAA` | | Oatmeal linen | `#D2C6B5` |
| White oak | `#CAAD8F` | | Jute rug | `#C4AF92` |
| Walnut millwork | `#6E4B33` | | Limestone porcelain | `#C9C1B6` |
| Calacatta marble | `#E6E0D6` | | Cream terrazzo | `#DCCDBB` |
| Warm plaster | `#E4DDD2` | | Soffit wood | `#8A5A35` |
| Brushed brass | `#B39363` | | Olive velvet | `#5B5E3A` |

These drive both the procedural materials (`blender/materials_lib.py`) and the tint check when scanned
textures are downloaded (`blender/fetch_assets.py`).

## 4. Interiors and plan

* **PLAN-01 matches the designed layout exactly:** 12.2 / 17.6 / 12.2 m bays, a 14 × 9 m core, a corridor ring and corner balconies of about 24 m². Unit A (south-west corner) and Unit B (south centre) partitions were digitised from it (`units.A.plan_SW`, `units.B.plan_S`).
* Furniture was modelled from the DET catalogue sheets and the room images: L-sectional, curved bouclé sofa, cognac lounge chair with ottoman, travertine drum and block tables, oak dining set with rush seats, drum, linear and globe pendants, potted olive trees, walnut kitchen with a calacatta island, a freestanding tub, a double walnut vanity with round mirrors, and wall-hung WCs. These are in `blender/build_interiors.py`.
* Rooms that have their own reference camera (`REF_<shot>`, with the image as a 50% overlay): UA-01, UA-02, UA-03, UA-04, UA-05, UA-07, UA-08, UB-01, UB-02, AMN-01, AMN-03, AMN-08 and PH-01. Exterior spec cameras also carry their image: EXT-01, EXT-02, EXT-03, EXT-04, EXT-09 and AMN-07.

## 5. Conflicts found, and how each was resolved

| # | Conflict | Images | Resolution |
|---|---|---|---|
| 1 | Porte-cochère is **centred** on the frontage in one image and at the **west end** in others | EXT-12 vs EXT-01/02 | West end (2 of 3 images, including the anchor EXT-01) |
| 2 | Podium footprint: the plan says ~56 × 40 m, but the aerials show a larger L-shaped podium | PLAN-06 vs EXT-02/12 | L-shape from the aerials (they also show the pool wing) |
| 3 | The Unit A bathroom has a **window** in the image but is **interior** on the plan | UA-04 vs PLAN-01 | Interior bath (plan wins); the "window" is modelled as a back-lit onyx panel over the tub so the mood matches |
| 4 | A **walk-in closet** appears that is not in the Unit A layout | UA-11 | Not modelled: the plan has no room for it (storage is the hall closet). A walk-in is possible if the primary bath gives up about 2 m², so tell me if you want it |
| 5 | Balcony areas written on PLAN-01 differ slightly from the drawn sizes | PLAN-01 | Drawn geometry used (it agrees with the exteriors) |
| 6 | Fin depth varies between shots (AI drift) | EXT-01 vs EXT-05/06 | EXT-01 values (anchor) |
| 7 | Neighbouring towers differ from image to image | all EXT | Not copied one-to-one: the background uses your images' distant skyline (cyclorama) plus a procedural city in 3D |
| 8 | The LOG lists tool and references but **no seeds or prompts** | LOG.md | No effect on the model; regenerating a single image identically is not possible |

If you disagree with any resolution, change the value in `spec/building_spec.json` (or tell me) and re-run
`blender -b -P blender/build_all.py`. Everything is parametric.

## 6. "Same background" — how it is reproduced

1. **Cyclorama (distant, 4.5 km):** `tools/make_cyclorama.py` cuts the far skyline out of **your own images**: the Santa Monica Mountains and Westside towers from EXT-02 (north), Downtown LA from EXT-09 (east), and the Pacific horizon with coastal towers from EXT-03 (west). The AI tower itself is left out. The photo sky is keyed out, so Blender's physical sky (correct for the sun) shows above the ridgelines. The result is `assets/backdrop/la_cyclorama.png`, an 8192 × 600 equirectangular strip.
2. **City carpet (150 m – 4.3 km):** `blender/build_background.py` builds a real 3D street grid aligned with Wilshire. It holds houses, walk-ups, Wilshire-corridor towers, parking lots, parks and street trees, and it gives correct parallax when the camera moves.
3. **Near site:** sidewalks, palms, the olive forecourt and the porte-cochère come from `build_tower.py` (procedural vegetation in `veg_lib.py`).

## 7. Render vs reference (headless test renders, procedural materials)

Left: Blender render from the matching camera. Right: your reference image.

![render vs reference](img/compare_render_vs_reference.jpg)

## 8. Limits (honest)

* AI images are not surveys. Matching them is "same design, same mood, same viewpoint", not pixel-exact geometry. For a pixel-exact hero still, render from `CAM_hero_exterior` and composite over EXT-01 (the camera already carries it as a background image).
* Known gaps against the images, for the polishing pass: the pool cabanas are open frames (AMN-07 drapes them in
  linen), loungers and some furniture are simplified blocks, the city carpet is clean massing rather than detailed
  buildings, and the sky has no clouds (EXT-01 has soft cirrus: add an HDRI with clouds via `fetch_assets.py
  --set hdri=<id>` or Blender's sky + a cloud plane).
* The procedural trees and city are deliberately low-poly. For close-up hero shots, swap in scanned assets (doc 04, §Vegetation). The objects are named `*palm*` and `*olive*` so they can be found and instanced.

## 9. Interiors matched to your AI-finished images (web/gallery/)

The 15 images you finished in Gemini (now in `web/gallery/`) became the new interior target. The Blender model was
changed to match their **furniture, finishes, styling and camera framing**. Where an image disagrees with the
floor plan, the plan still wins (rows 9 to 14 below).

![Gemini target vs Blender model 1](img/interiors_vs_gemini_1.jpg)
![Gemini target vs Blender model 2](img/interiors_vs_gemini_2.jpg)

**What changed in `blender/build_interiors.py`:**

| Room | Now matches the image with |
|---|---|
| UA-01 great room | curved bouclé sofa, 2 cognac lounge chairs, travertine drum table, olive tree in a terracotta pot, walnut dining table with 6 cane chairs, paper-lantern pendant, fluted walnut sideboard and a large rust/ochre abstract |
| UA-02 kitchen | frontal composition; tapered plaster hood in a gap in the upper cabinets, marble band, open oak shelves, waterfall island, 4 fluted bouclé stools, 3 linear brass pendants |
| UA-03 primary bed | bed on the east wall (window on the right), full-height walnut wall with a channel-tufted linen headboard, brass strips, nightstand lamps, cognac bench, jute rug |
| UA-04 primary bath | full-height Calacatta walk-in shower with niche and glass, floating walnut double vanity with **vertical** round back-lit mirrors, freestanding tub, teak stool |
| UA-05 bedroom 2 | light-oak bed with terracotta linen, 2 × 2 gallery wall, rattan pendant, desk and cane chair at the glass |
| UA-07 den | lit walnut library wall (lower cabinets, books, ceramics, LED shelves), cognac lounge chair with ottoman, travertine block, oak desk |
| UA-08 balcony | olive tree in a large terracotta pot, agave, teak table with cane chairs; view framed past the sofa |
| UB-01 / UB-02 | linen sofa, cognac chairs, round walnut dining table with cane chairs, rattan pendant, walnut library wall; walnut + white fridge wall, island with fluted stools, globe pendants |
| AMN-03 gym | walnut slat ceiling with linear LED lines, travertine columns, power racks, dumbbell rack, cable machine, benches, treadmills and bikes facing the glass, rubber floor |
| AMN-08 sky lounge | curved Calacatta bar that returns to the back counter, leather stools, back-lit onyx bottle wall, walnut-clad core, curved walnut canopy, travertine columns, cognac and olive tub-chair groups |
| PH-01 penthouse | Calacatta fireplace pier with fire and lit walnut niches, curved sofa, grand piano, 10-seat cane dining table with a linen pendant, gallery wall with sideboard and art |

**Bugs found and fixed while doing this:**
* Shared walls between units were built twice (once per unit). The duplicate faces rendered as **black walls** on every typical floor. `build_tower.walls_rect` now merges shared edges.
* The gym's slat ceiling was hidden inside the roof slab.
* The UB-01 camera stood inside a closet and the PH-01 camera faced a wall.
* The den bookshelf faced the wall.
* Vanity mirrors were lying flat instead of standing upright.
* Two vanities stuck out into the hall.
* The range hood was a stack of boxes; it is now a smooth tapered hood.
* Interior lighting is about 1.8× brighter (`FILL`), and interior cameras carry exposure +2.0, closer to the bright, even look of the gallery images.

| # | Conflict (AI image vs plan) | Images | Resolution |
|---|---|---|---|
| 9 | UA-04 bath shows a corner window | UA-04 | Plan wins (interior bath): a softly glowing onyx panel stands where the window is |
| 10 | UA-07 den shows a big window | UA-07 | The den is an inner room on the plan, so it has no window; the library wall and furniture match |
| 11 | Gym shows full-height glass | AMN-03 | The podium has slot windows in all the exterior images (EXT-01/07); the slots are kept |
| 12 | UB-01 shows a corner unit with glass on two sides | UB-01 | Unit B is a mid-facade unit with glass on one side; the furniture and styling match |
| 13 | UA-01 and UA-08 show different window layouts for the same room | UA-01 vs UA-08 | Plan geometry used; the cameras look into the mirrored copy of the unit, which gives the image's left/right arrangement |
| 14 | Room sizes and ceiling heights vary between images | all | The plan's room sizes and 2.9 m unit ceilings (3.4 m floor-to-floor) are kept; cameras use 14–20 mm lenses to approximate the framing |

The views through the windows in these test renders show an empty horizon because the iteration builds skip the
city. Your full build (`build_all.py`) includes the city carpet and the cyclorama.
