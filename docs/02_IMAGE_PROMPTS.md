# 02 — Image Prompt Pack (consistent images for the whole building)

There are **71 shots** in 7 sets. Each has an ID, an aspect ratio and a ready-to-paste prompt.
Every prompt = **shot text + the matching Style DNA block + the Negative block**.
The facts behind the prompts are in [01_DESIGN_BIBLE.md](01_DESIGN_BIBLE.md).

---

## 0. How to get consistent images (read first)

AI image models do not remember your building between generations. Consistency comes from 4 things:

1. **The same words every time.** Paste the Style DNA block unchanged.
2. **Reference images.** Generate the anchor images first, then feed them back as style/content references for every later shot:
   * Exterior anchor: **EXT-01** (hero). Interior anchor: **DET-00** (material board) plus **UA-01** (living room).
3. **Fixed seeds and settings.** Note the seed of each anchor and reuse it.
4. **Generate in order:** EXT-01, then DET-00, then UA-01, then everything else.

### Tool-by-tool settings

| Tool | How to lock the style | Notes |
|---|---|---|
| **Midjourney v7** | `--sref <EXT-01 url>` (style) + `--oref <EXT-01 url> --ow 100` (keep the building) · `--style raw --stylize 100 --seed 7741` · `--ar 16:9` | `--style raw` keeps it photographic. Use Vary (Region) to fix a single detail |
| **Google Gemini image ("Nano Banana") / GPT Image** | Upload EXT-01 (or DET-00) **and** say *"same building / same materials as the reference image"* | The best at editing an anchor into new views. Ask for one change at a time |
| **Flux 1.1 Pro / Flux Kontext** | Kontext: give it the anchor and ask *"show the same building from …"* | Kontext is strong at keeping identity across edits |
| **Stable Diffusion XL / Flux in ComfyUI (free, local)** | IP-Adapter (style from the anchor) + **ControlNet Depth/Canny from a Blender clay render** | **The most accurate route**: the geometry comes from our Blender model, so every image matches the 3D model exactly (see §0.1) |
| **Higgsfield / Leonardo / Krea / Ideogram** | Upload the anchor as an image/style reference, and reuse the same seed | Turn upscaling on to get at least 2K |

### 0.1 The "reverse pipeline" (recommended, gives a perfect 3D match)
Normally you make images first and then try to model them. But AI images contradict each other (balcony counts,
fin spacing, window rhythm). The professional trick is to reverse it:
1. Run `blender/build_tower.py`. It already builds the exact massing from the spec.
2. Render clay or depth passes from the same cameras (`render_views.py -- stills`).
3. Feed those renders to ControlNet (Depth plus Canny, strength 0.6–0.8) along with the prompt below. The AI then paints
   photoreal materials **onto our exact geometry**.

Results: every image matches the 3D model, the website and the floor plans. Use the pure text prompts below for
**mood, interiors and furniture direction**, and use the reverse pipeline for **exterior hero shots** that must match the model.

### 0.2 Output requirements (please follow these when you send me the images)
* At least **2048 px** on the long side (4K preferred), PNG or high-quality JPG.
* **Filename = shot ID**, e.g. `EXT-01.png`, `UA-04.png`. If you have several good versions, add `_v2`.
* Put them in `reference_images/<set>/`, using the sets *exterior, amenities, typical_units, penthouse, rooftop, details*. Commit them, or upload them in chat.
* Keep a text note with the **tool, model, seed and the exact prompt** you used for each image (`reference_images/LOG.md`).

---

## 1. Style DNA blocks (paste one into every prompt)

### EXTERIOR DNA
```
The Meridian Wilshire, a 20-storey luxury residential tower on Wilshire Boulevard, Westside Los Angeles. California contemporary architecture: crisp horizontal warm-white concrete slab edges, floor-to-ceiling neutral bronze-tinted low-iron glass curtain wall, slender anodised champagne-bronze vertical fins every 3 metres, cantilevered balconies with frameless glass balustrades and slim dark-bronze caps, L-shaped wrap balconies at every corner, a two-storey honed travertine podium with tall vertical slot windows and dark-bronze storefronts, a cantilevered champagne-aluminium porte-cochère canopy with warm wood-slat soffit, a stepped setback at the 17th floor with penthouse terraces, a glass sky lounge on top crowned by extended bronze fins. Tall Mexican fan palms line the wide boulevard, multi-trunk olive trees in travertine planters, drought-tolerant agave planting. Westside high-rises and the Santa Monica Mountains in the background. Photorealistic architectural photography, ultra-detailed, physically accurate materials, natural colour grading, high dynamic range, sharp focus, 8K.
```

### INTERIOR DNA
```
Interior of a luxury residence in The Meridian Wilshire, Los Angeles. California contemporary design: wide-plank European white oak floors in a matte natural oil, warm-white plaster walls, American walnut millwork, Calacatta Oro marble with soft gold-grey veining, brushed champagne-brass fixtures and hardware (no chrome, no black), floor-to-ceiling bronze-framed windows with oatmeal linen sheers, trimless 2700K recessed lighting, a palette of oatmeal, sand, ivory, travertine and cognac leather, bouclé and linen upholstery, wool-jute rugs, ceramic vases with olive branches, abstract warm-tone art. 2.9 m ceilings. Warm late-afternoon Southern California sunlight through the windows, soft shadows. Photorealistic interior architectural photography, shot on a full-frame camera with a tilt-shift lens, verticals corrected, ultra-detailed, physically accurate materials, editorial magazine quality, 8K.
```

### AMENITY DNA (lobby, spa, gym, lounge, sky bar)
```
Amenity space inside The Meridian Wilshire luxury tower, Los Angeles. Warm minimal hospitality design: honed travertine walls, cream terrazzo with travertine chips or walnut floors, American walnut slat ceilings, dark-bronze metal accents, brushed-brass details, cognac leather and bouclé furniture, sculptural lighting, indoor olive trees in stone planters, floor-to-ceiling bronze-tinted glass with city views. Photorealistic hospitality interior photography, verticals corrected, ultra-detailed, editorial quality, 8K.
```

### NEGATIVE (add as the negative prompt, or append "Avoid: …")
```
people's faces, crowds, text, logos, readable signage, watermark, brand names, cars with visible plates, distorted perspective, curved verticals, fisheye, extra floors, missing balconies, mismatched windows, chrome fixtures, matte black fixtures, grey-blue cold palette, neon, cartoon, CGI look, plastic materials, oversaturated, lens flare overload, blurry, low resolution, warped furniture, floating objects, duplicated objects
```

---

## 2. Shot list

| Set | IDs | Count |
|---|---|---|
| A. Exterior | EXT-01 … EXT-12 | 12 |
| B. Amenities & common areas | AMN-01 … AMN-12 | 12 |
| C. Residence A (2BR+Den corner) | UA-01 … UA-12 | 12 |
| D. Residence B (1BR+Study) | UB-01 … UB-06 | 6 |
| E. Penthouse | PH-01 … PH-09 | 9 |
| F. Plans & diagrams | PLAN-01 … PLAN-06 | 6 |
| G. Materials, furniture, sanitary (product sheets) | DET-00 … DET-13 | 14 |

---

## A. EXTERIOR (EXTERIOR DNA + NEGATIVE)

**EXT-01 · Hero, street level, SW corner, golden hour** · `16:9` · *the anchor image*
```
Street-level architectural photograph from across Wilshire Boulevard looking north-east at the south-west corner of the tower, camera at 1.7 m height, 24 mm tilt-shift lens, perfect two-point perspective with vertical lines vertical. The full 20-storey tower fills two-thirds of the frame, the travertine podium and glowing porte-cochère visible at the base, palm trees framing the left edge, six-lane boulevard in the foreground with soft motion-blurred traffic. Golden hour in late October, low warm sun from the west-south-west raking across the west and south facades, champagne fins glowing, the glass reflecting a peach and pale blue sky with thin cirrus clouds. [EXTERIOR DNA]
```

**EXT-02 · Aerial drone, SW, 45°** · `16:9`
```
Aerial drone photograph from 140 m altitude south-west of the tower, looking down at about 30 degrees. The whole building is visible: the podium with the turquoise 25 m lap pool on the podium roof deck, cabanas and olive trees, the stepped penthouse setback with terraces at floor 17, and the glass sky lounge and bronze crown on top. Wilshire Boulevard runs left to right in the foreground, lined with tall fan palms. The Westside city fabric spreads out with other mid-rise towers, and the Santa Monica Mountains are behind in soft haze. Golden hour light. [EXTERIOR DNA]
```

**EXT-03 · Aerial from NE toward the ocean** · `16:9`
```
Aerial drone photograph from the north-east at 120 m altitude, looking south-west past the tower toward the Pacific Ocean glittering on the horizon. The north facade of the tower and the service side of the podium are in the foreground, the low sun is behind the building creating a rim light on the fins and glass edges, and the dense Westside cityscape and Wilshire corridor towers stretch to the sea. Warm haze. [EXTERIOR DNA]
```

**EXT-04 · Arrival: porte-cochère, eye level** · `3:2`
```
Eye-level photograph standing on the paved drop-off under the porte-cochère, 20 mm lens, looking at the double-height glass lobby entrance. The champagne-aluminium canopy overhead has a warm-lit wood-slat soffit, dark-bronze pivot entry doors, honed travertine podium walls, two multi-trunk olive trees in travertine planters, limestone-look pavers, and a luxury sedan parked to the side without visible plates. Through the glass is the warm lobby with a sculptural brass light. Early evening, the interior lights glowing warmly. [EXTERIOR DNA]
```

**EXT-05 · Blue hour, whole tower** · `4:5`
```
Blue-hour photograph from street level at the south-east corner, 28 mm tilt-shift lens. The sky is deep cobalt fading to orange at the horizon, every residence glowing with warm 2700K interior light behind the bronze glass, the balcony glass edges catching light, the crown fins washed by warm LED up-light like a lantern, and the porte-cochère soffit glowing. Light trails of traffic on Wilshire Boulevard. [EXTERIOR DNA]
```

**EXT-06 · Facade detail close-up** · `4:5`
```
Close-up architectural detail photograph looking up at the corner of the tower from a balcony two floors below, 50 mm lens. Stacked white slab edges, frameless glass balustrades with slim dark-bronze top caps, 80 mm wide by 450 mm deep champagne-bronze fins at 3 m spacing, bronze-tinted floor-to-ceiling glass reflecting palm trees and sky. Crisp golden-hour shadows. [EXTERIOR DNA]
```

**EXT-07 · Podium and retail streetscape** · `16:9`
```
Pedestrian-level photograph along the Wilshire sidewalk at the base of the tower, 35 mm lens. The double-height glass storefront has a café with warm interior and outdoor bistro seating, honed travertine podium cladding with vertical slot windows above, dark-bronze storefront frames, tall fan palm trunks, drought-tolerant planters with agave and blue chalk sticks, and wide limestone-look paving. Late afternoon sun. Pedestrians only as small blurred silhouettes seen from behind. [EXTERIOR DNA]
```

**EXT-08 · Crown and sky lounge at dusk** · `4:5`
```
Telephoto photograph (135 mm) of the top five floors at dusk: penthouse balconies, the stepped setback terrace at floor 17 with a glowing plunge pool, the double-height glass sky lounge on top with warm interior and people as tiny silhouettes, and extended champagne fins forming a lantern crown up-lit in warm light. Gradient sky from peach to violet. [EXTERIOR DNA]
```

**EXT-09 · North elevation with hills** · `16:9`
```
Photograph from a hillside street to the north, 85 mm lens, showing the north facade of the tower rising above Westwood rooftops with the Wilshire corridor towers beside it, the faint Downtown Los Angeles skyline on the far left horizon, clear afternoon light, slight haze, eucalyptus and pine trees in the foreground. [EXTERIOR DNA]
```

**EXT-10 · South elevation, orthographic drawing** · `3:4`
```
Architectural presentation elevation drawing of the south facade, orthographic front view with no perspective, 20 storeys plus crown. The two-storey travertine podium (L1 storefronts 6 m tall, L2 slot windows), floors 3-16 with 1.5 m glass modules, vertical fins every 3 m, corner wrap balconies and a 12 m centre balcony on every floor, the setback at floor 17, the sky lounge and crown. Rendered elevation style with soft shadows, entourage trees, level lines labelled L1 to L20 on the right, white background, clean line work. [EXTERIOR DNA]
```

**EXT-11 · East elevation, orthographic drawing** · `2:3`
Same as EXT-10, but the **east facade (26 m wide tower, 40 m podium)**: corner balconies on both edges, no centre balcony.

**EXT-12 · Site plan, top-down** · `1:1`
```
Top-down orthographic site plan rendering of the parcel (90 x 70 m) with north at the top. Wilshire Boulevard along the bottom edge with palms every 12 m, the driveway and porte-cochère canopy at the centre of the south frontage, the podium roof deck with the 25 m lap pool along the south side, a spa, cabanas, olive trees in square travertine planters, and the tower roof in the middle with the sky lounge and terrace. Soft architectural shadows, a north arrow, a scale bar. [EXTERIOR DNA]
```

---

## B. AMENITIES & COMMON AREAS (AMENITY DNA + NEGATIVE)

**AMN-01 · Grand lobby** · `16:9`
```
Wide interior photograph of the double-height 6 m tall lobby, 18 mm lens at 1.6 m. A monolithic walnut and honed travertine concierge desk in front of a full-height book-matched travertine wall, a sculptural suspended brass ring chandelier, a large olive tree in a round stone planter, a seating group of cognac leather lounge chairs and a curved bouclé sofa on a cream wool rug, cream terrazzo floor with travertine chips, and full-height bronze-tinted glass looking onto the porte-cochère. Late-afternoon sun casting long shadows. [AMENITY DNA]
```

**AMN-02 · Mail and parcel room** · `3:2`
```
Interior photograph of the residents' mail and parcel room: a wall of walnut-veneer mailboxes with brushed-brass numbers, smart parcel lockers clad in matching walnut, a travertine sorting counter, warm cove lighting, and the terrazzo floor continuing from the lobby. [AMENITY DNA]
```

**AMN-03 · Fitness centre** · `16:9`
```
Interior photograph of the second-floor fitness centre: charcoal rubber flooring, a walnut slat ceiling with linear lights, one wall fully mirrored, premium treadmills and bikes facing floor-to-ceiling glass over Wilshire Boulevard and its palm trees, a strength zone with a dark-bronze rack and dumbbells, travertine-clad columns. Morning light. [AMENITY DNA]
```

**AMN-04 · Spa: sauna, steam, cold plunge** · `3:2`
```
Interior photograph of the spa: a dark honed travertine relaxation room with a cold-plunge tub carved in stone, a cedar-lined sauna behind a frameless glass wall, low warm indirect lighting, teak benches with rolled white towels, an olive branch in a ceramic vase. Calm and moody. [AMENITY DNA]
```

**AMN-05 · Co-working suite** · `16:9`
```
Interior photograph of the residents' co-working lounge: long walnut communal tables with brass task lamps, cognac leather chairs, two glass-walled meeting rooms, a coffee bar in Calacatta marble, white oak floor, linen acoustic panels, and city views through bronze glass. [AMENITY DNA]
```

**AMN-06 · Residents' lounge (L3)** · `16:9`
```
Interior photograph of the third-floor residents' lounge: a 4.5 m ceiling, a long travertine fireplace wall with a linear fire, deep bouclé sofas and cognac leather chairs, a walnut library wall, and a catering kitchen island in Calacatta. Floor-to-ceiling glass sliders open fully onto the sunny pool deck with the turquoise lap pool visible outside. [AMENITY DNA]
```

**AMN-07 · Pool deck (L3 podium roof)** · `16:9`
```
Outdoor photograph on the podium roof deck at golden hour, 18 mm lens: a 25 m long, 5 m wide lap pool tiled in teal glass mosaic with a perfectly still reflection, teak sun loungers with oatmeal cushions, white cabanas with linen curtains, gas fire pits, multi-trunk olive trees in square travertine planters, limestone-look pavers, and frameless glass railings at the edge. The tower rises above on the right with its champagne fins and glass balconies, palm crowns along the boulevard beyond. [EXTERIOR DNA]
```

**AMN-08 · Sky lounge interior (L20)** · `16:9`
```
Interior photograph of the 20th-floor sky lounge at sunset: a long bar of dark-bronze metal with a Calacatta top in front of backlit honey-onyx shelving, cognac and olive velvet lounge chairs, a walnut floor, and 4.5 m floor-to-ceiling glass on all sides revealing a panoramic view of Los Angeles with the Pacific glowing orange to the west. [AMENITY DNA]
```

**AMN-09 · Sky terrace at dusk** · `16:9`
```
Outdoor photograph on the rooftop observation terrace at blue hour: a gas fire lounge with low sofas, frameless glass railings, the warmly glowing sky lounge behind, and the Downtown Los Angeles skyline sparkling on the eastern horizon over a carpet of city lights. [EXTERIOR DNA]
```

**AMN-10 · Elevator lobby, typical floor** · `3:2`
```
Interior photograph of a residential floor elevator lobby: brushed-bronze elevator doors set into honed travertine, a walnut slat wall, a low walnut console with a ceramic vase, soft cove lighting, a wool carpet runner in taupe, and the corridor continuing with flush walnut unit entry doors and brass numbers. [AMENITY DNA]
```

**AMN-11 · Screening room** · `16:9`
```
Interior photograph of a private 14-seat screening room: tiered cognac leather recliners, walls in dark walnut acoustic slats, a star-field ceiling, a large screen, and warm step lights. [AMENITY DNA]
```

**AMN-12 · Private dining room** · `3:2`
```
Interior photograph of the residents' private dining room: a 12-seat live-edge walnut table, bouclé dining chairs, a sculptural paper lantern chandelier, a wine wall behind bronze-framed glass, a travertine sideboard, and city views at dusk. [AMENITY DNA]
```

---

## C. RESIDENCE A: 2 BEDROOM + DEN, CORNER (INTERIOR DNA + NEGATIVE)

**UA-01 · Living/Dining, corner glass** · `16:9` · *interior anchor*
```
Wide interior photograph of a corner living and dining room (7.2 x 5.4 m) on the 10th floor, 18 mm lens at 1.6 m: floor-to-ceiling glass on two sides meeting at the corner, opening onto an L-shaped balcony with frameless glass balustrade and a view of palm-lined Wilshire Boulevard and the Westside skyline. A low oatmeal bouclé sectional sofa, two cognac leather lounge chairs, a round honed travertine coffee table, a cream wool-jute rug, a walnut dining table for six with woven chairs under a sculptural linen pendant, an abstract terracotta and sand painting, an olive tree in a ceramic pot. Late-afternoon sun from the west. [INTERIOR DNA]
```

**UA-02 · Kitchen** · `16:9`
```
Interior photograph of an open kitchen (4.2 x 3.6 m) seen from the dining area: a 3 m Calacatta Oro waterfall island with four bouclé counter stools, three slim linear brushed-brass pendants, flat-slab walnut lower cabinets, matte warm-white handle-less upper cabinets to the ceiling, a full-height Calacatta backsplash slab, integrated panelled refrigerator, flush induction cooktop, a brushed-brass bridge faucet, a white oak floor. The window beyond shows city views. [INTERIOR DNA]
```

**UA-03 · Primary bedroom** · `3:2`
```
Interior photograph of the primary bedroom (4.5 x 4.0 m): a low platform bed with an upholstered oatmeal linen headboard wall and a walnut panel behind, layered ivory and sand bedding, walnut floating nightstands with ceramic lamps, a cognac leather bench at the foot of the bed, sheer linen curtains half-drawn over floor-to-ceiling glass, a view of the hills. Soft morning light. [INTERIOR DNA]
```

**UA-04 · Primary bathroom** · `3:2`
```
Interior photograph of the primary bathroom (3.6 x 2.7 m): a floating walnut double vanity with integrated Calacatta stone basins and brushed-brass wall-mounted faucets, two round backlit mirrors, Calacatta slab wainscot to 1.2 m then warm plaster, a freestanding oval white stone-resin bathtub by the floor-to-ceiling window with a brass floor-mounted tub filler, a frameless glass walk-in shower with brass rain head and linear drain, a wall-hung rimless white toilet with brass flush plate, large-format warm-grey limestone-look floor tiles, rolled white towels. Soft daylight. [INTERIOR DNA]
```

**UA-05 · Bedroom 2** · `3:2`
```
Interior photograph of the second bedroom (3.6 x 3.4 m) set up as a guest room: a queen bed with a white oak frame, sand and terracotta linen bedding, a rattan pendant, a white oak desk at the window, sheer curtains, and a small abstract artwork. Afternoon light. [INTERIOR DNA]
```

**UA-06 · Bath 2** · `4:5`
```
Interior photograph of the secondary bathroom (2.6 x 1.8 m): warm-grey large-format porcelain floor and walls, a floating white oak vanity with an undermount white basin and brushed-brass faucet, a frameless glass shower screen, a wall-hung toilet with a brass flush plate, a round brass mirror, a niche with toiletries. [INTERIOR DNA]
```

**UA-07 · Den/Study** · `3:2`
```
Interior photograph of a 3 x 3 m den: a floor-to-ceiling walnut bookshelf wall with integrated brass lighting, a cognac leather reading chair with ottoman, a small travertine side table, a white oak desk facing the window, sheer curtains. [INTERIOR DNA]
```

**UA-08 · Balcony and view** · `16:9`
```
Photograph from inside the living room stepping onto the L-shaped corner balcony: a teak outdoor dining set for two, potted olive tree and agave, frameless glass balustrade, white soffit above, and a sweeping golden-hour view west over the Westside to the Pacific Ocean on the horizon, palm trees on Wilshire below. [INTERIOR DNA]
```

**UA-09 · Powder room** · `4:5`
```
Interior photograph of a small powder room (1.6 x 1.2 m): dark walnut panelled walls, a sculptural honed travertine pedestal basin, a wall-mounted brushed-brass faucet, a round brass-framed mirror, a brass wall sconce with a linen shade, a wall-hung toilet. Moody warm light. [INTERIOR DNA]
```

**UA-10 · Entry foyer** · `4:5`
```
Interior photograph of the entry foyer looking toward the living room: flush full-height walnut entry door, a floating walnut console with a ceramic vase and olive branch, a round brass mirror, a white oak floor, a framed glimpse of the bright corner living room and glass beyond. [INTERIOR DNA]
```

**UA-11 · Walk-in closet** · `3:2`
```
Interior photograph of a walk-in closet (2.4 x 2.4 m): walnut open shelving and hanging rails with integrated LED strips, glass-front drawers, a small travertine-topped island, a full-length brass-framed mirror, a cream wool rug. [INTERIOR DNA]
```

**UA-12 · Laundry** · `4:5`
```
Interior photograph of a compact laundry room: stacked front-loading washer and dryer in white, a warm-white cabinetry wall, a Calacatta counter with an undermount sink and brushed-brass faucet, white oak shelf, woven baskets. [INTERIOR DNA]
```

---

## D. RESIDENCE B: 1 BEDROOM + STUDY (INTERIOR DNA + NEGATIVE)

**UB-01 · Living with continuous glass** · `21:9`
```
Ultra-wide interior photograph of a shallow, wide living room with 17 m of continuous floor-to-ceiling glass along one side opening to a long straight balcony: a slim oatmeal linen sofa, a pair of cognac sling chairs, a low travertine coffee table, a walnut sideboard, a round walnut dining table for four, a sheer linen curtain track along the whole glass wall, palm-lined Wilshire Boulevard below. Late afternoon sun. [INTERIOR DNA]
```

**UB-02 · Kitchen (linear + island)** · `16:9`
```
Interior photograph of a linear kitchen wall in walnut and warm-white with a Calacatta backsplash and a 2.4 m Calacatta island with two bouclé stools, two brass globe pendants, integrated appliances, a brushed-brass faucet, white oak floor, glass wall view beyond. [INTERIOR DNA]
```

**UB-03 · Bedroom** · `3:2`
```
Interior photograph of the bedroom (4.2 x 3.8 m) with a floor-to-ceiling glass wall, a low walnut bed with ivory linen bedding, a sand-coloured upholstered headboard, a cognac leather chair in the corner, linen sheers, a city view. Morning light. [INTERIOR DNA]
```

**UB-04 · Bathroom** · `4:5`
```
Interior photograph of a bathroom (3.0 x 2.4 m): a floating walnut vanity with a Calacatta top and integrated basin, a brushed-brass faucet, a backlit round mirror, a walk-in shower with frameless glass and a brass rain head, a wall-hung toilet, warm-grey large-format porcelain. [INTERIOR DNA]
```

**UB-05 · Glass-walled study** · `3:2`
```
Interior photograph of a 2.6 x 2.6 m study enclosed by bronze-framed glass partitions within the living room: a white oak desk, a cognac leather desk chair, a walnut shelf with books and ceramics, a brass desk lamp, a view through the facade glass. [INTERIOR DNA]
```

**UB-06 · Balcony** · `16:9`
```
Photograph of a long straight balcony (12 x 1.8 m) with frameless glass balustrade, two teak lounge chairs and a slim planter of lomandra grasses, the champagne-bronze fins of the facade at each end, and a view over Wilshire Boulevard. [INTERIOR DNA]
```

---

## E. PENTHOUSE, L17–L19 (INTERIOR DNA + NEGATIVE; replace "2.9 m ceilings" with "3.2 m ceilings")

**PH-01 · Great room** · `16:9`
```
Wide interior photograph of a penthouse great room (11 x 7 m), 3.2 m ceilings: floor-to-ceiling glass on three sides with a panoramic view of Los Angeles, a large curved bouclé sofa, a pair of sculptural cognac leather lounge chairs, a monolithic travertine coffee table, a linear gas fireplace in a book-matched Calacatta wall, a 10-seat walnut dining table under a long linen pendant, a grand piano in walnut, large abstract artwork, a wool-silk rug. Golden-hour sun. [INTERIOR DNA]
```

**PH-02 · Chef's kitchen and scullery** · `16:9`
```
Interior photograph of a penthouse chef's kitchen: a 4 m Calacatta Oro island with a waterfall edge on both ends, walnut and warm-white cabinetry, a brass range hood, integrated wine column, glass-framed scullery behind in walnut, linear brass pendants, six bouclé stools, white oak floor, views through glass. [INTERIOR DNA]
```

**PH-03 · Primary suite** · `16:9`
```
Interior photograph of the penthouse primary suite (6 x 5 m): a king bed on a walnut plinth with an oatmeal upholstered wall-to-wall headboard, a seating area with two cognac chairs and a travertine side table, a corner of floor-to-ceiling glass with the city and hills beyond, sheer linen curtains, a fireplace. Dusk light with warm lamps on. [INTERIOR DNA]
```

**PH-04 · Primary wet-room bath** · `16:9`
```
Interior photograph of a penthouse primary bathroom (5 x 3.6 m) designed as a wet room behind frameless glass: a sculpted freestanding stone bathtub and dual brass rain showers on Calacatta book-matched slab walls, heated Calacatta floor, a 2.4 m floating walnut double vanity, two backlit oval mirrors, a separate WC room with a wall-hung toilet, and a floor-to-ceiling window with the city view. [INTERIOR DNA]
```

**PH-05 · Library/media** · `3:2`
```
Interior photograph of a penthouse library: floor-to-ceiling walnut shelving with a rolling brass ladder, a deep olive velvet sofa, a cognac leather club chair, a concealed media wall, a travertine side table, warm lamps. [INTERIOR DNA]
```

**PH-06 · L17 terrace with plunge pool, dusk** · `16:9`
```
Outdoor photograph of a wide penthouse terrace at the 17th-floor setback at blue hour: a glowing teal plunge pool, an outdoor kitchen in travertine and dark bronze, teak loungers, a fire table, potted olive trees, frameless glass railings, the tower's champagne fins rising above, and the Los Angeles city lights below. [EXTERIOR DNA]
```

**PH-07 · Dressing room** · `3:2`
```
Interior photograph of a penthouse dressing room (4 x 3 m): walnut and bronze-glass wardrobes with integrated lighting, a central island in Calacatta with velvet-lined drawers, a cognac leather ottoman, a full-length mirror, a cream rug. [INTERIOR DNA]
```

**PH-08 · Gallery foyer** · `4:5`
```
Interior photograph of a penthouse gallery foyer arriving from the private elevator: book-matched travertine walls, a sculptural bronze console with a large ceramic vessel, a statement artwork, a white oak herringbone floor, a framed view down the hallway into the bright great room. [INTERIOR DNA]
```

**PH-09 · Secondary en-suite bedroom** · `3:2`
```
Interior photograph of a penthouse secondary bedroom (4.2 x 3.8 m): a white oak bed with sand linen bedding, a walnut writing desk, a sheer-curtained corner window with a hills view, and an en-suite door ajar showing Calacatta tile. [INTERIOR DNA]
```

---

## F. PLANS & DIAGRAMS (no DNA block; use these as written)

**PLAN-01 · Typical floor plan, furnished** · `16:10`
```
Architectural 2D floor plan, top-down orthographic, of a residential tower floor 42 m wide by 26 m deep with north at the top. A central core 14 x 9 m with 4 elevators and 2 stairs, wrapped by a 1.8 m corridor ring. Four corner 2-bedroom-plus-den apartments (12.2 x 13 m each) with L-shaped corner balconies, and two wide 1-bedroom-plus-study apartments (17.6 x 6.7 m) in the middle of the north and south facades with straight balconies. Furnished with beds, sofas, kitchen islands, bathroom fixtures; white oak floor texture in living areas, grey tiles in bathrooms, room labels and areas in square metres, clean real-estate marketing plan style, soft shadows, white background.
```

**PLAN-02 · Residence A isometric 3D cutaway plan** · `4:3`
```
3D isometric cutaway floor plan of a 135 m2 corner apartment with 2 bedrooms plus den, walls cut at 2 m height. Entry foyer, open corner living/dining with two glass walls, kitchen with island, den, primary suite with walk-in closet and bath with freestanding tub, second bedroom, second bath, powder room, laundry, L-shaped balcony. White oak floors, walnut and Calacatta finishes, furniture in oatmeal and cognac, soft studio lighting, white background, real-estate marketing style.
```

**PLAN-03 · Residence B isometric 3D cutaway plan** · `4:3` — same as PLAN-02 but for a **100 m² 1BR + glass study, 17.6 × 6.7 m**, with a straight balcony along the long side.

**PLAN-04 · Penthouse isometric 3D cutaway plan** · `4:3` — same as PLAN-02 but for a **330 m² 4-bedroom half-floor penthouse** with a great room on three glass sides, a chef's kitchen and scullery, a library, a primary suite with wet room and dressing room, 3 en-suite bedrooms, and a wrap terrace with plunge pool.

**PLAN-05 · Building section/stack diagram** · `9:16`
```
Architectural section diagram of a 20-storey tower: a two-level travertine podium (lobby 6 m tall, amenity level 4.5 m), a podium roof pool deck at level 3, typical residential floors 4-16 at 3.4 m, a setback penthouse floors 17-19 at 3.8 m, a sky lounge at level 20 and a 4 m crown. Each level colour-coded and labelled with its programme on the right, and elevations in metres on the left. Clean infographic style in warm sand, walnut and bronze tones, white background.
```

**PLAN-06 · Amenity level plans (L1, L2, L3)** · `16:9`
```
Three side-by-side furnished 2D floor plans of a 56 x 40 m podium: level 1 lobby with concierge, mail room, leasing gallery, café and boutique, porte-cochère at the south; level 2 fitness, yoga, spa with sauna, steam and cold plunge, co-working and private dining; level 3 residents' lounge and screening room opening onto a roof deck with a 25 x 5 m lap pool, spa, cabanas and planters. Real-estate marketing style, labelled, white background.
```

---

## G. MATERIALS, FURNITURE & SANITARY PRODUCT SHEETS (white background, for asset matching)
These let me pick or match the exact free 3D assets and PBR textures. Use: *"product photograph on a seamless
warm-white background, soft studio light, three-quarter view, photorealistic, 4K"* plus the item text.
Add **"no logos, no brand names"**.

| ID | Item |
|---|---|
| **DET-00** | **Material board** (*interior anchor*): flat-lay of physical samples on linen. White oak plank, walnut veneer, Calacatta Oro slab, honed travertine, warm-grey limestone porcelain, brushed-brass plate and lever, oatmeal bouclé, oatmeal linen, cognac leather, cream wool-jute rug corner, bronze-tinted glass sample, champagne-bronze anodised aluminium fin section, warm-white plaster sample |
| DET-01 | Low-slung modular sectional sofa in oatmeal bouclé, deep seat, rounded edges, walnut plinth base |
| DET-02 | Cognac leather lounge chair with a curved walnut frame + ottoman |
| DET-03 | Round honed travertine coffee table on a cylindrical pedestal, 110 cm diameter; matching travertine side table |
| DET-04 | Solid walnut dining table 240 × 100 cm with 6 woven paper-cord dining chairs in natural oak |
| DET-05 | Low platform king bed with upholstered oatmeal linen headboard + walnut floating nightstand with a ceramic table lamp |
| DET-06 | Bouclé counter stool with a brushed-brass footrest; slim linear brass pendant light; sculptural linen drum pendant |
| DET-07 | Cream wool-jute flat-weave rug 300 × 400 cm, subtle taupe border (top view) |
| DET-08 | **Freestanding oval white stone-resin bathtub** 170 cm + brushed-brass floor-mounted tub filler |
| DET-09 | **Floating walnut double vanity** 160 cm with integrated Calacatta basins + 2 brushed-brass wall-mounted mixers + round backlit mirrors |
| DET-10 | **Wall-hung rimless white ceramic toilet** with concealed cistern + rectangular brushed-brass flush plate; matching wall-hung bidet (optional) |
| DET-11 | **Shower set**: square 300 mm brushed-brass ceiling rain head, thermostatic valve, hand shower on a slide bar, linear brass drain, frameless 10 mm glass panel |
| DET-12 | **Kitchen fixtures**: brushed-brass bridge faucet, single-bowl undermount sink in stainless with a brass strainer, flush induction hob with an integrated downdraft, panel-ready integrated fridge (front) |
| DET-13 | **Hardware and lighting**: brushed-brass door lever on a round rose, slim brass cabinet pull, trimless recessed downlight, linear LED cove profile, brass wall sconce with a linen shade |

---

## H. Video / motion prompts (optional, for image-to-video tools: Kling, Runway, Veo, Higgsfield, Luma)

* **VID-01 (from EXT-02):** *"Slow cinematic drone orbit clockwise around the tower at golden hour, steady, no camera shake, the building stays perfectly rigid and unchanged, palm trees swaying gently."*
* **VID-02 (from EXT-04):** *"Smooth gimbal walk-in from under the porte-cochère through the glass doors into the lobby, eye level, steady forward motion."*
* **VID-03 (from UA-01):** *"Slow dolly toward the corner window, sheer curtains moving softly in the breeze, sunlight shifting slightly."*

> AI video tools change the building's geometry (warping fins, varying balcony counts). Use them only for
> social teasers. The real walkthrough comes from Blender (see docs 03 and 05).
