"""
fetch_assets.py - downloads free CC0 scanned textures + one golden-hour HDRI from Poly Haven
(https://polyhaven.com, public API https://api.polyhaven.com - CC0, no account, no key) and drops them
where blender/materials_lib.py looks for them. Then re-run build_all.py: every material that has scans
switches from procedural to scanned automatically (the .blend records which via each material's "source").

    python blender/fetch_assets.py                 # 2k maps for all keys + plant models + HDRI (~400 MB)
    python blender/fetch_assets.py --res 4k        # sharper close-ups (~1.3 GB)
    python blender/fetch_assets.py --list          # show what it would pick, download nothing
    python blender/fetch_assets.py --only travertine_podium asphalt
    python blender/fetch_assets.py --set calacatta_marble=marble_01      # force a specific Poly Haven id

Standard library only (Python 3.9+). Poly Haven asks API users for a descriptive User-Agent; this script
sends a generic one that identifies the tool, not you. Please do not hammer the API: results are cached in
assets/textures/_polyhaven_index.json for a week.

Output:
    assets/textures/<key>/<id>_diff_2k.jpg, _rough_2k.jpg, _nor_gl_2k.jpg, meta.json {id, size_m, license}
    assets/models/palm|olive/<id>/...gltf   (only if Poly Haven has a good match; else get one from Fab)
    assets/hdri/<id>_2k.hdr                 (a "puresky" sunset sky: becomes the visible cloudy sky)
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "assets", "textures")
HDRI = os.path.join(ROOT, "assets", "hdri")
API = "https://api.polyhaven.com"
UA = {"User-Agent": "MeridianWilshire-AssetFetcher/1.0 (Blender archviz pipeline)"}

# material key -> (search words, real-world tile size in metres if the asset has no dimension info)
# Words are scored against each asset's id, name, tags and categories; the best match wins.
WANTED = {
    "travertine_podium": (["travertine"], 2.0),
    "deck_pavers": (["travertine", "limestone", "paving", "tiles"], 2.0),
    "limestone_porcelain": (["limestone", "stone tiles", "floor tiles"], 2.0),
    "white_oak_floor": (["oak", "wood floor", "planks", "laminate"], 2.5),
    "white_oak_furniture": (["oak", "veneer", "wood"], 1.0),
    "walnut_millwork": (["walnut", "dark wood", "veneer"], 1.0),
    "teak": (["teak", "wood planks", "deck"], 2.0),
    # calacatta_marble stays procedural: Poly Haven has no white Calacatta slab (its "marble" scans are beige tiles)
    "terrazzo_cream": (["terrazzo"], 1.5),
    "warm_plaster_walls": (["plaster", "painted plaster", "stucco"], 2.0),
    "oatmeal_boucle": (["boucle", "wool", "fabric"], 0.5),
    "oatmeal_linen": (["linen", "fabric", "cloth"], 0.5),
    "jute_rug": (["jute", "woven", "rug", "sisal"], 1.0),
    "cognac_leather": (["leather", "brown leather"], 0.6),
    "asphalt": (["asphalt", "road"], 4.0),
    "concrete_sidewalk": (["concrete floor", "concrete", "pavement"], 3.0),
}
# real plant models -> assets/models/<kind>/ (asset_swap.py instances them at every planned position)
WANTED_MODELS = {"palm": ["palm", "fan palm", "washingtonia"], "olive": ["olive", "olive tree"]}
# hand-checked Poly Haven models (preview renders): the "island trees" are gnarled, grey-green olive-type trees;
# the jacaranda is one of LA's commonest street trees. Poly Haven has no palm: get one from Fab (docs/04).
PREFERRED_MODELS = {"olive": ["island_tree_01", "island_tree_02"], "street_tree": ["jacaranda_tree"]}
MODELS = os.path.join(ROOT, "assets", "models")
# real furniture -> assets/models/furniture/<kind>/ (asset_swap.py replaces every placeholder tagged with that kind).
# Poly Haven's free furniture is mostly antique/rustic; only these match the Meridian's warm-modern look. For the
# rest (curved boucle sofa, beds, cane dining chairs) use BlenderKit / Sketchfab, see docs/04 "Furniture swap".
FURNITURE = {
    "lounge_chair": "modern_arm_chair_01",            # oak frame, leather cushions (recoloured cognac)
    "lounge_chair_ottoman": "mid_century_lounge_chair",  # UA-07 den reading chair
    "pendant_globe": "modern_ceiling_lamp_01",        # UB-02 opal globe pendants
    "decor_vase": "ceramic_vase_01",                  # white bottle vase (islands, consoles, sideboards)
    "decor_bowl": "carved_wooden_plate",              # carved wooden bowl (coffee tables, dining, shelves)
}

# sky-only HDRIs ("puresky": no ground) become the visible sky with real clouds; sunset ones match the golden hour
HDRI_WORDS = ["puresky", "sunset", "golden", "evening", "clouds", "partly cloudy"]


def get(url, binary=False, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                data = r.read()
            return data if binary else json.loads(data.decode("utf-8"))
        except Exception as e:                                     # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"   retry {i + 1} ({e})")
            time.sleep(2 ** i)


def index(kind):
    os.makedirs(TEX, exist_ok=True)
    cache = os.path.join(TEX, f"_polyhaven_index_{kind}.json")
    if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 7 * 86400:
        return json.load(open(cache, encoding="utf-8"))
    data = get(f"{API}/assets?t={kind}")
    json.dump(data, open(cache, "w", encoding="utf-8"))
    return data


def score(aid, a, words):
    hay = " ".join([aid.replace("_", " "), a.get("name", "")] + a.get("tags", []) + a.get("categories", [])).lower()
    s = 0.0
    for rank, w in enumerate(words):
        if w.lower() in hay:
            s += 10.0 / (1 + rank)
            if w.lower().replace(" ", "_") in aid:
                s += 4.0
    return s + min(a.get("download_count", 0), 200000) / 200000.0   # popularity as tie-break


def best(idx, words, used=()):
    ranked = sorted(((score(k, v, words), k) for k, v in idx.items() if k not in used), reverse=True)
    return ranked[0][1] if ranked and ranked[0][0] >= 5 else None


def pick_file(files, names, res):
    for n in names:
        node = files.get(n)
        if not node:
            continue
        for r in (res, "2k", "1k", "4k"):
            fmt = node.get(r)
            if fmt:
                for ext in ("jpg", "png", "exr"):
                    if ext in fmt:
                        return fmt[ext]["url"]
    return None


def fetch_texture(key, aid, idx, res):
    files = get(f"{API}/files/{aid}")
    out = os.path.join(TEX, key)
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):                    # a different pick replaces the previous scan for this key
        if old != "meta.json" and not old.startswith(aid + "_"):
            os.remove(os.path.join(out, old))
    got = {}
    for tag, names in (("diff", ["Diffuse", "diff", "Color"]), ("rough", ["Rough", "rough"]),
                       ("nor_gl", ["nor_gl", "Normal", "nor"])):
        url = pick_file(files, names, res)
        if not url:
            continue
        dst = os.path.join(out, f"{aid}_{tag}_{res}{os.path.splitext(url)[1]}")
        if not os.path.exists(dst):
            open(dst, "wb").write(get(url, binary=True))
        got[tag] = os.path.basename(dst)
    dims = idx[aid].get("dimensions")                            # mm, [w, h] when known
    size_m = (max(dims) / 1000.0) if dims else WANTED[key][1]
    json.dump({"polyhaven_id": aid, "name": idx[aid].get("name"), "size_m": size_m, "license": "CC0",
               "source": f"https://polyhaven.com/a/{aid}", "files": got},
              open(os.path.join(out, "meta.json"), "w"), indent=2)
    return got, size_m


def fetch_model(kind, aid, res):
    """Download a Poly Haven model as glTF (+ its texture files) into assets/models/<kind>/<id>/."""
    files = get(f"{API}/files/{aid}")
    node = files.get("gltf", {})
    pick = node.get(res) or node.get("2k") or node.get("1k") or next(iter(node.values()), None)
    if not pick or "gltf" not in pick:
        return False
    g = pick["gltf"]
    out = os.path.join(MODELS, kind, aid)
    os.makedirs(out, exist_ok=True)
    main_file = os.path.join(out, os.path.basename(g["url"]))
    if not os.path.exists(main_file):
        open(main_file, "wb").write(get(g["url"], binary=True))
    for rel, inc in g.get("include", {}).items():
        dst = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            open(dst, "wb").write(get(inc["url"], binary=True))
    return True


# hand-checked picks that beat the keyword search (the search found a stained, "weathered" plaster)
PREFERRED = {"warm_plaster_walls": "white_plaster_02"}


def main(argv):
    res = argv[argv.index("--res") + 1] if "--res" in argv else "2k"
    only = argv[argv.index("--only") + 1:] if "--only" in argv else None
    forced = dict(a.split("=", 1) for a in argv if "=" in a and not a.startswith("--"))
    if only:
        only = [k for k in only if not k.startswith("--") and "=" not in k]
    listing = "--list" in argv
    tidx = index("textures")
    print(f"Poly Haven: {len(tidx)} textures indexed")
    credits = []
    used = set()
    for key, (words, _) in WANTED.items():
        if only and key not in only:
            continue
        aid = forced.get(key) or (PREFERRED.get(key) if PREFERRED.get(key) in tidx else None) \
            or best(tidx, words, used if key.endswith("furniture") else ())
        if not aid:
            print(f"  {key:22s} -> no good match (stays procedural)")
            continue
        used.add(aid)
        print(f"  {key:22s} -> {aid}  ({tidx[aid].get('name')})")
        if listing:
            continue
        got, size = fetch_texture(key, aid, tidx, res)
        print(f"     {', '.join(got.values())}  tile {size:.2f} m")
        credits.append(f"- `{key}`: Poly Haven **{tidx[aid].get('name')}** (CC0) https://polyhaven.com/a/{aid}")
    if not only:
        midx = index("models")
        for kind, ids in PREFERRED_MODELS.items():
            if forced.get(kind):
                continue
            for mid in ids:
                print(f"  model {kind:11s} -> {mid}  ({midx.get(mid, {}).get('name', mid)})")
                if not listing and fetch_model(kind, mid, res):
                    credits.append(f"- model `{kind}`: Poly Haven **{midx.get(mid, {}).get('name', mid)}** (CC0) "
                                   f"https://polyhaven.com/a/{mid}")
        for kind, words in WANTED_MODELS.items():
            if kind in PREFERRED_MODELS and not forced.get(kind):
                continue
            mid = forced.get(kind) or best(midx, words)
            if not mid:
                print(f"  model {kind:6s} -> no free match on Poly Haven. Download one from Fab (Megascans/Megaplants),"
                      f" BlenderKit or Sketchfab and put the .glb/.fbx/.blend in assets/models/{kind}/")
                continue
            print(f"  model {kind:6s} -> {mid}  ({midx[mid].get('name')})")
            if not listing and fetch_model(kind, mid, res):
                credits.append(f"- model `{kind}`: Poly Haven **{midx[mid].get('name')}** (CC0) "
                               f"https://polyhaven.com/a/{mid}")
        for kind, mid in FURNITURE.items():
            mid = forced.get(kind) or mid
            print(f"  furniture {kind:20s} -> {mid}")
            if not listing and fetch_model(os.path.join("furniture", kind), mid, res):
                credits.append(f"- furniture `{kind}`: Poly Haven **{midx.get(mid, {}).get('name', mid)}** (CC0) "
                               f"https://polyhaven.com/a/{mid}")
        hidx = index("hdris")
        hid = forced.get("hdri") or best(hidx, HDRI_WORDS)
        print(f"  HDRI -> {hid}")
        if hid and not listing:
            files = get(f"{API}/files/{hid}")
            node = files.get("hdri", {}).get(res) or files.get("hdri", {}).get("2k")
            url = node["hdr"]["url"]
            os.makedirs(HDRI, exist_ok=True)
            dst = os.path.join(HDRI, f"{hid}_{res}.hdr")
            if not os.path.exists(dst):
                open(dst, "wb").write(get(url, binary=True))
            credits.append(f"- HDRI: Poly Haven **{hidx[hid].get('name')}** (CC0) https://polyhaven.com/a/{hid}")
    if credits and not listing:
        with open(os.path.join(ROOT, "assets", "DOWNLOADED_CREDITS.md"), "w", encoding="utf-8") as f:
            f.write("# Downloaded assets (all CC0, Poly Haven)\n\n" + "\n".join(credits) + "\n")
        print("Done. Now rebuild:  blender -b -P blender/build_all.py")


if __name__ == "__main__":
    main(sys.argv[1:])
