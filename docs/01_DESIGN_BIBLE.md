# 01 — Design Bible: The Meridian Wilshire

This file locks every design decision so that **all images, the Blender model and the website match**.
If an AI image disagrees with this document, the document wins. The numbers come from
[`spec/building_spec.json`](../spec/building_spec.json), which the scripts also read.

> The project is a **fictional** building on a made-up parcel. It is not a real development, it does not
> copy any existing tower, and no real developer or brand name is used. Keep it that way in your marketing.
> If you later use a real address, check that the images don't look like real neighbouring buildings you
> don't own.

---

## 1. Identity

| Item | Decision |
|---|---|
| Name | **The Meridian Wilshire** (you can rename it: change it in the spec and in the prompts' Style DNA) |
| Type | Luxury residential high-rise, 20 storeys above grade, mixed-use podium |
| Location | Wilshire Boulevard corridor, Westwood / Westside, Los Angeles (lat 34.0604, lon −118.4430) |
| Orientation | **South facade faces Wilshire Blvd**, which runs east–west. North looks at the Santa Monica Mountains / Bel Air hills. Downtown LA skyline is about 20 km **east**. The Pacific is about 8 km **west**. |
| Height | Roof +75.1 m, top of crown +79.1 m (about 260 ft) |
| Architectural language | *California contemporary*: crisp horizontal white slab edges, bronze-tinted floor-to-ceiling glass, slender champagne-bronze vertical fins every 3 m, cantilevered balconies with frameless glass rails, warm travertine podium, a stepped setback at L17 and a glowing "lantern" crown |
| Hero mood | Golden hour in late October, about 17:45. Low sun from the WSW (azimuth about 252°), warm light on the south and west facades, soft LA haze, a few high cirrus clouds |
| Secondary moods | Blue hour (dusk, interiors glowing at 2700 K), and a clear midday for the interior shots |

## 2. Massing and stack (read top to bottom)

| Level | Elevation | Floor-to-floor | Plate (E-W × N-S) | Programme |
|---|---|---|---|---|
| Crown | +75.1 | 4.0 | 30 × 20 | Glass parapet with extended fins, warm LED up-light at night |
| **L20** | +70.6 | 4.5 | 30 × 20 | Sky lounge and bar, private event room. The open-air observation terrace sits on the L19 roof ring |
| **L19** | +66.8 | 3.8 | 36 × 24 | Penthouse level: 2 × PH (4BR), balconies 2.4 m on S and N |
| **L18** | +63.0 | 3.8 | 36 × 24 | Penthouse level, same as L19 |
| **L17** | +59.2 | 3.8 | 36 × 24 | Penthouse level. **Setback**: wrap-around terraces on the L16 roof (3 m E/W, 1 m N/S), with plunge pools on the E and W terraces |
| **L4–L16** | +15.0 … +55.8 | 3.4 | 42 × 26 | Typical residential: 6 residences per floor (4 × Type A corner, 2 × Type B mid-facade) |
| **L3** | +10.5 | 4.5 | 42 × 26 | Residents' lounge, screening room, kids' room. Opens onto the **podium roof deck**: 25 × 5 m lap pool, spa, cabanas, BBQ, fire pits, olive trees in travertine planters |
| **L2** | +6.0 | 4.5 | 56 × 40 (podium) | Fitness, yoga, spa (sauna, steam, cold plunge, 2 treatment rooms), co-working, private dining |
| **L1** | ±0.0 | 6.0 | 56 × 40 (podium) | Double-height lobby, concierge, parcel room, leasing gallery, café and boutique retail, porte-cochère |

Below grade (optional, not modelled): 3 levels of parking, with the ramp on the north (service) side.

## 3. Typical floor plan (L4–L16), 42 × 26 m

```
                         NORTH (hills view)
   +-----------------+-------------------------+-----------------+
   |                 |        B_N  1BR+Study    |                 |
   |   A_NW          |       17.6 x 6.7 m       |   A_NE          |
   |   2BR+Den       +---- corridor ring 1.8 ---+   2BR+Den       |
   |   12.2 x 13     |  +-------------------+   |   12.2 x 13     |
W  |-----------------|  |  CORE 14 x 9 m    |   |-----------------|  E
   |   A_SW          |  | 4 lifts, 2 stairs |   |   A_SE          |
   |   2BR+Den       |  +-------------------+   |   2BR+Den       |
   |                 +--------------------------+                 |
   |                 |        B_S  1BR+Study    |                 |
   +-----------------+-------------------------+-----------------+
                       SOUTH — WILSHIRE BLVD
   Type A: L-shaped corner balcony, 2.4 m deep (6 m on the long face + 7 m on the short face)
   Type B: straight balcony, 12 m long x 1.8 m deep, centred on the facade
```

### Residence A: 2 Bedroom + Den, corner (135 m² net / 1,453 sf; 4 per floor)
Entry foyer 2.4×2.0 · Living/Dining 7.2×5.4 (corner glass on two sides) · Open kitchen 4.2×3.6 with island ·
Den 3.0×3.0 · Primary bedroom 4.5×4.0 · Primary bath 3.6×2.7 · Walk-in closet 2.4×2.4 · Bedroom 2 3.6×3.4 ·
Bath 2 2.6×1.8 · Powder room 1.6×1.2 · Laundry 1.8×1.2 · Balcony about 37 m².

### Residence B: 1 Bedroom + Study, mid-facade (100 m² net / 1,076 sf; 2 per floor)
Wide, shallow unit with 17.6 m of continuous glass. Living/Dining 7.0×4.8 · Linear kitchen with island 4.0×2.4 ·
Glass-walled study 2.6×2.6 · Bedroom 4.2×3.8 · Bath 3.0×2.4 · Walk-in closet 2.0×1.8 · Balcony about 22 m².

### Penthouse PH (L17–L19): 4 Bedroom, half-floor (330 m² / 3,552 sf; 2 per floor, W and E)
Gallery foyer · Great room 11×7 · Chef's kitchen plus scullery · Library/media · Primary suite 6×5 with a wet-room
bath 5×3.6 and dressing room · 3 more bedrooms, each en-suite · Powder room · Laundry · Terraces up to 120 m² with
an outdoor kitchen (plunge pool on L17).

## 4. Exterior material and colour palette (use these words in every prompt)

| Element | Material | Hex |
|---|---|---|
| Curtain wall | Neutral-**bronze low-iron insulated glass**, 18% reflective, floor-to-ceiling, 1.5 m modules | `#5B6670` |
| Fins, mullions, canopy fascia | **Anodised champagne-bronze aluminium**, fins 80 mm wide × 450 mm deep at 3 m centres | `#B8A27A` |
| Slab edges, balcony slabs, soffits | Smooth **warm-white** painted concrete, 450 mm deep band | `#E9E4DA` |
| Podium (L1–L2) | **Honed Roman travertine**, vein-cut, large panels; L2 has 1.4 m vertical slot windows every 3 m | `#D8CBB3` |
| Storefront, entry portal, rail caps | **Dark bronze** metal | `#3A3029` |
| Balcony rails | **Frameless low-iron glass**, 1.07 m high, slim dark-bronze top cap | `#DCE6E8` |
| Porte-cochère | Cantilevered champagne-aluminium canopy, 18 × 8 m, **warm-lit wood-slat soffit** | — |
| Paving | Light warm limestone-look pavers; decomposed-granite paths | `#CFC6B6` |

**Landscape:** tall Mexican fan palms (*Washingtonia robusta*, 18–22 m) every 12 m along Wilshire, multi-trunk olive trees
in travertine planters at the entry and on the pool deck, *Agave attenuata*, blue chalk sticks, Lomandra and Dymondia
ground cover. Drought-tolerant only: no lawns in front of the building.

**Context:** a wide Wilshire Blvd (6 lanes, painted median), Westside mid- and high-rise towers of 10–30 storeys along
the corridor, low-rise residential behind, the Santa Monica Mountains to the north, and the faint Downtown LA skyline
on the eastern horizon.

## 5. Interior standard (every residence, so every room image matches)

| Category | Specification |
|---|---|
| Ceilings | 2.9 m in typical units, 3.2 m in penthouses. Smooth white, trimless recessed 2700 K downlights, LED cove in living rooms |
| Floors | **European white oak, 230 mm wide planks, matte natural oil** (`#C9A882`) in living areas and bedrooms. Wet areas: 1200×600 mm warm-grey **limestone-look honed porcelain** |
| Walls | Warm-white plaster finish (`#EFEAE2`). Feature walls in **American walnut** vertical slat or flat panel (`#5C4033`) |
| Doors | Flush, full-height (2.4 m), concealed hinges, painted warm white, **brushed champagne-brass** levers |
| Windows | Floor-to-ceiling glass with slim bronze frames. **Oatmeal linen sheers** in ceiling pockets, blackout rollers in bedrooms |
| Kitchen | Flat-slab **walnut** lower cabinets, matte warm-white uppers to the ceiling, **Calacatta Oro** waterfall island 3.0×1.1 m with matching backsplash slab, integrated panel-ready appliances, 90 cm induction hob with flush downdraft, **brushed-brass bridge faucet**, 3 slim linear brass pendants, 4 bouclé counter stools |
| Primary bath | Calacatta slab wainscot to 1.2 m, then plaster. **Floating walnut double vanity** with integrated stone basins, **freestanding oval white stone-resin tub** by the window, frameless walk-in shower with brass rain head plus hand shower and a linear drain, **wall-hung rimless toilet** with concealed cistern and a brass flush plate, round backlit mirrors, heated towel rail |
| Secondary bath | Warm-grey porcelain floor and walls, floating white-oak vanity, undermount basin, glass shower screen, wall-hung toilet, brushed brass |
| Powder room | Dark walnut panelling, sculptural travertine pedestal basin, round brass mirror |
| Lighting | 2700 K throughout. Linen drum or sculptural paper pendant over the dining table, brass linear pendants over the island, ceramic table lamps |
| Furniture | *California contemporary*: low-slung **bouclé / linen sofas** in oatmeal and sand, **cognac leather** lounge chairs, **travertine** coffee tables, walnut and white-oak casegoods, wool-jute rugs in cream and taupe, abstract warm-tone art (terracotta, ochre, sand), ceramic vases with olive branches, a few large indoor plants (olive tree, bird-of-paradise) |
| Colour mood | Sand, oatmeal, ivory, walnut, cognac and travertine, with brushed brass as the only metal. **No** chrome, **no** black matte fixtures, **no** grey-blue palettes |

### Amenity design notes
* **Lobby (L1):** 6 m ceiling, a travertine wall behind the walnut and travertine concierge desk, a sculptural brass
  suspended light, a large olive tree in a stone planter, a cognac leather and bouclé seating group, terrazzo floor
  (warm cream with travertine chips), and full-height glass looking onto the porte-cochère.
* **Fitness (L2):** rubber floor in charcoal, mirrored wall, walnut slat ceiling, premium cardio and strength
  equipment, views over Wilshire.
* **Spa (L2):** dark travertine walls, cedar sauna, steam room with mosaic, a cold-plunge tub, low warm lighting.
* **Pool deck (L3):** limestone pavers, a 25 m teal-tiled lap pool, white cabanas with linen curtains, teak
  loungers, gas fire pits, olive trees, and the tower rising above.
* **Sky lounge (L20):** walnut floor, a long dark-bronze and Calacatta bar with backlit onyx shelving, velvet
  lounge seating in cognac and olive, double-height glass, and a 360° view (Downtown to the east, the ocean to the west).

## 6. Consistency rules for every image
1. Always paste the **Style DNA** block from [02_IMAGE_PROMPTS.md](02_IMAGE_PROMPTS.md).
2. Keep the camera height realistic: 1.6 m for interiors, 1.7 m for the street, and drones above 80 m.
3. Use **two-point perspective** (vertical lines vertical) for architecture.
4. Use the same daylight per set: exterior = golden hour, interiors = late-afternoon sun from the west, dusk set = blue hour.
5. Always use the same materials words: *bronze-tinted glass, champagne-bronze fins, warm-white slab edges, travertine podium, white-oak floors, walnut, Calacatta Oro, brushed brass*.
6. Never allow people's faces, logos, readable signage, watermarks, chrome or black fixtures.
