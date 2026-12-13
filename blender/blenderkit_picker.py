"""
blenderkit_picker.py - finds free BlenderKit models for every placeholder kind, lets you pick, and installs them
into assets/models/... where asset_swap.py swaps them into the whole building on the next build_all.py.

    1. search   python blender/blenderkit_picker.py search
                For each kind: free BlenderKit models, filtered by a realistic size for that kind (no "pizza" for
                "olive tree"), ranked by user rating. Writes
                    renders/blenderkit/picks.html   <- open in a browser: numbered pictures, sizes, ratings, links
                    renders/blenderkit/picks.txt    <- one line per kind, "sofa_curved = auto"
    2. choose   Edit picks.txt: "auto" installs the model checked against the Gemini images (CURATED below), a
                number the picture in picks.html, an 8-letter id prefix that model, 0 the placeholder.
    3. install  python blender/blenderkit_picker.py install
                Downloads the chosen .blend files into the swap folders (skips ones already there).
                Then:  blender -b -P blender/build_all.py

    run_pipeline.ps1 runs install (and search, the first time) before every build + render.

Options:  --only sofa_curved,bed   limit to these kinds        --n 4   candidates per kind (search)
          --key <api key>           your BlenderKit API key (optional; free models download without it). Also read
                                    from the BLENDERKIT_API_KEY variable, or from the BlenderKit add-on's preferences
                                    when run inside Blender:  blender -b -P blender/blenderkit_picker.py -- install

Models come in at real-world size, facing -Y (BlenderKit's convention, same as the placeholders). If one sits
backwards, add its kind to FURN_ROTATE in asset_swap.py. Licences: BlenderKit "Royalty Free" free models may be used
in commercial renders; each installed model is credited in assets/BLENDERKIT_CREDITS.md.
Standard library only.
"""
import html
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "renders", "blenderkit")
MODELS = os.path.join(ROOT, "assets", "models")
API = "https://www.blenderkit.com/api/v1"
PICKS_VERSION = 2          # raise when CURATED changes: old candidate lists / picks files are refreshed
UA = {"User-Agent": "MeridianWilshire-BlenderKitPicker/1.0 (Blender archviz pipeline)"}

# kind -> (folder under assets/models, search phrases, width range m (X), height range m (Z), style note)
# Width/height ranges throw out wrong objects and toy-sized or room-sized models. Folders match asset_swap.py.
CATALOG = {
    "palm":               ("palm", ["palm tree", "fan palm"], (2.5, 12.0), (6.0, 25.0), "tall Washingtonia street palm"),
    "sofa_curved":        ("furniture/sofa_curved", ["curved sofa", "boucle sofa", "round sofa"], (1.8, 4.0), (0.55, 1.0),
                           "cream boucle crescent sofa (UA-01, PH-01)"),
    "sofa":               ("furniture/sofa", ["linen sofa", "modern sofa"], (1.8, 3.0), (0.6, 1.0), "oatmeal linen 3-seater"),
    "dining_chair_cane":  ("furniture/dining_chair_cane", ["cane chair", "bentwood chair", "rattan dining chair"],
                           (0.38, 0.65), (0.7, 1.05), "bentwood + cane back"),
    "counter_stool":      ("furniture/counter_stool", ["boucle counter stool", "counter stool"], (0.35, 0.62), (0.6, 1.05),
                           "boucle seat, wood legs (kitchen islands)"),
    "bar_stool":          ("furniture/bar_stool", ["leather bar stool", "bar stool"], (0.35, 0.62), (0.75, 1.15),
                           "leather, low back (sky bar)"),
    "tub_chair":          ("furniture/tub_chair", ["swivel armchair", "barrel chair", "tub chair"], (0.6, 0.95), (0.6, 0.95),
                           "cognac / olive swivel tub chair (sky lounge)"),
    "bed":                ("furniture/bed", ["bed with nightstands", "double bed", "upholstered bed"], (1.6, 3.6), (0.7, 1.5),
                           "upholstered bed; the placeholder includes nightstands + lamps"),
    "olive_pot":          ("furniture/olive_pot", ["olive tree pot", "potted olive tree", "olive tree"], (0.6, 2.5),
                           (1.2, 3.0), "olive tree in a terracotta pot (indoors / balcony)"),
    "coffee_table_round": ("furniture/coffee_table_round", ["round coffee table", "travertine coffee table"],
                           (0.7, 1.4), (0.28, 0.5), "round travertine drum table"),
    "floor_lamp":         ("furniture/floor_lamp", ["floor lamp"], (0.25, 0.8), (1.3, 2.0), "linen shade floor lamp"),
    "treadmill":          ("furniture/treadmill", ["treadmill"], (0.6, 2.3), (0.5, 1.8), "gym treadmill"),
    "spin_bike":          ("furniture/spin_bike", ["exercise bike", "spin bike"], (0.4, 1.5), (0.8, 1.4), "spin bike"),
    "power_rack":         ("furniture/power_rack", ["power rack", "squat rack"], (1.0, 2.5), (1.8, 2.6), "power rack"),
}


# the model's name/tags must contain one of these words (and none of the excluded ones): sizes alone let a beer
# barrel pass as a tub chair and a door as an olive tree
MUST = {
    "palm": (["palm"], ["fern", "leaf", "plant pot", "hand"]),
    "sofa_curved": (["sofa", "couch"], ["bed", "table"]), "sofa": (["sofa", "couch"], ["bed", "table", "corner"]),
    "dining_chair_cane": (["chair"], ["office", "arm", "lounge", "table"]),
    "counter_stool": (["stool"], ["foot", "step"]), "bar_stool": (["stool", "bar chair"], ["foot", "step"]),
    "tub_chair": (["chair", "armchair"], ["office", "dining", "table"]),
    "bed": (["bed"], ["day bed", "daybed", "table", "bunk", "baby", "dog", "cat"]),
    "olive_pot": (["olive", "ficus", "tree"], ["oil", "pizza", "branch", "montra", "barrel", "sofa", "chair", "palm"]),
    "coffee_table_round": (["table"], ["dining", "chair", "glass"]),
    "floor_lamp": (["lamp"], ["table lamp", "desk", "street"]),
    "treadmill": (["treadmill"], ["industrial", "conveyor", "roller"]), "spin_bike": (["bike", "cycle"], ["city", "motor", "bmx"]),
    "power_rack": (["rack"], ["wine", "shoe", "coat", "server"]),
}


def _relevant(kind, r):
    must, never = MUST.get(kind, ([], []))
    hay = " ".join([r.get("displayName") or "", r.get("name") or "", r.get("category") or ""]
                   + list(r.get("tags") or [])).lower()
    return (not must or any(w in hay for w in must)) and not any(w in hay for w in never)


# picks checked by eye against the Gemini images (December 2026). Used as the default number in picks.txt when the
# model is among the candidates; otherwise the best-ranked one (1). Kinds listed as None default to 0 (placeholder),
# because no free model beat it.
CURATED = {
    "palm": "a0afd1bf-1b58-4123-b197-b5f90d239097",               # Palm Tree Medium Dense
    "sofa_curved": "e3e6076e-f1e1-43fd-af70-3e56c44d3798",        # Curved sofa (crescent, gold legs; UA-01)
    "sofa": "6c3a7bfe-17e4-4a3d-bb73-70521f630a1d",               # Grammercy Modern Linen Sofa
    "dining_chair_cane": "33ef21d4-fe67-43e4-b5f6-7d6bcd5190d4",  # wood frame, cane back
    "counter_stool": "126ac079-3b52-4671-b6f5-f022fd043a3f",      # sheepskin/boucle seat, wood
    "bar_stool": "7f226638-1830-4386-8515-266b670f6e98",          # oak legs
    "tub_chair": "69ebca58-6e00-4fdb-a164-ea554cba7c17",          # Turoy cognac leather swivel (AMN-08)
    "bed": "b0e34875-cf2c-491f-9724-46b1ce3903e9",                # Floss Bed (cream upholstered, UA-03)
    "floor_lamp": "d407e6eb-cde8-44c6-984d-abca45983d50",         # linen-shade floor lamp
    "olive_pot": "52dc1079-573c-4648-9888-92c92660ec31",          # "Ficus tree": willow-leaf standard, reads as olive
    "coffee_table_round": None, "treadmill": None, "spin_bike": None, "power_rack": None,
}


def _default_pick(kind, lst):
    if kind in CURATED and CURATED[kind] is None:
        return 0
    for i, c in enumerate(lst, 1):
        if c["id"] == CURATED.get(kind):
            return i
    return 1 if lst else 0


def _api_key(argv):
    if "--key" in argv:
        return argv[argv.index("--key") + 1]
    if os.environ.get("BLENDERKIT_API_KEY"):
        return os.environ["BLENDERKIT_API_KEY"]
    try:                                   # inside Blender: the logged-in BlenderKit add-on keeps the key
        import bpy
        for name, addon in bpy.context.preferences.addons.items():
            if "blenderkit" in name.lower():
                key = getattr(addon.preferences, "api_key", "")
                if key:
                    return key
    except Exception:                                              # noqa: BLE001
        pass
    return ""


def _get(url, key="", binary=False, tries=4):
    headers = dict(UA)
    if key:
        headers["Authorization"] = f"Bearer {key}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                data = r.read()
            return data if binary else json.loads(data.decode("utf-8"))
        except Exception as e:                                     # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"   retry {i + 1} ({e})")
            time.sleep(2 ** i)


def _record(kind, r, phrase):
    """Candidate entry from a search result, or None if it has no .blend file."""
    dp = r.get("dictParameters") or {}
    w, d, h = (float(dp.get(k) or 0) for k in ("dimensionX", "dimensionY", "dimensionZ"))
    blend = next((f for f in r.get("files", []) if f.get("fileType") == "blend"), None)
    if not blend:
        return None
    quality = float((r.get("ratingsAverage") or {}).get("quality") or 6.0)
    votes = int((r.get("ratingsCount") or {}).get("quality") or 0) if isinstance(r.get("ratingsCount"), dict) else 0
    faces = int(dp.get("faceCount") or 0)
    # vote-weighted rating: one 10/10 vote must not beat twenty 9/10 votes (pulls few-vote models to 7)
    weighted = (quality * votes + 7.0 * 3) / (votes + 3)
    rank = weighted + 0.3 * math.log10(1 + float(r.get("score") or 0))
    rank -= 1.5 if faces > 1_500_000 else 0                 # very heavy models slow every render
    rank += 0.4 if r.get("verificationStatus") == "validated" else 0
    return {
        "kind": kind, "id": r["id"], "name": r.get("displayName") or r.get("name"),
        "author": (r.get("author") or {}).get("fullName", ""), "license": r.get("license", ""),
        "w": round(w, 2), "d": round(d, 2), "h": round(h, 2), "faces": faces, "quality": round(quality, 1), "votes": votes,
        "thumb": r.get("thumbnailMiddleUrl") or r.get("thumbnailSmallUrl") or "",
        "download": blend["downloadUrl"], "page": f"https://www.blenderkit.com/asset-gallery-detail/{r['id']}/",
        "rank": round(rank, 2), "query": phrase,
    }


def search_kind(kind, key="", n=4):
    folder, phrases, (w0, w1), (h0, h1), _ = CATALOG[kind]
    seen, pool = set(), []
    for phrase in phrases:
        q = urllib.parse.quote_plus(f"{phrase} asset_type:model is_free:true")
        data = _get(f"{API}/search/?query={q}&dict_parameters=1&page_size=40", key)
        for r in data.get("results", []):
            if r["id"] in seen or not r.get("isFree") or r.get("canDownload") is False or not _relevant(kind, r):
                continue
            seen.add(r["id"])
            dp = r.get("dictParameters") or {}
            w, h = float(dp.get("dimensionX") or 0), float(dp.get("dimensionZ") or 0)
            if not (w0 <= w <= w1 and h0 <= h <= h1):
                continue                                          # wrong object or wrong scale
            c = _record(kind, r, phrase)
            if c:
                pool.append(c)
    pool.sort(key=lambda c: -c["rank"])
    top = pool[:n]
    want = CURATED.get(kind)
    if want and all(c["id"] != want for c in top):     # the hand-checked pick is always offered, found or not
        cur = next((c for c in pool if c["id"] == want), None)
        if cur is None:
            q = urllib.parse.quote_plus(f"asset_id:{want}")
            res = _get(f"{API}/search/?query={q}&dict_parameters=1", key).get("results", [])
            cur = _record(kind, res[0], "curated") if res else None
        if cur:
            top.append(cur)
    return top


def cmd_search(argv):
    key = _api_key(argv)
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 4
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    os.makedirs(OUT, exist_ok=True)
    cand_path = os.path.join(OUT, "candidates.json")
    cands = json.load(open(cand_path, encoding="utf-8")) if os.path.exists(cand_path) else {}
    for kind in CATALOG:
        if only and kind not in only:
            continue
        print(f"[blenderkit] searching {kind} ...")
        try:
            cands[kind] = search_kind(kind, key, n)
        except Exception as e:                                     # noqa: BLE001
            print(f"   failed: {e}")
            continue
        for i, c in enumerate(cands[kind], 1):
            print(f"   {i}. {c['name'][:44]:44s} {c['w']:.2f} x {c['d']:.2f} x {c['h']:.2f} m  "
                  f"rating {c['quality']} ({c['votes']} votes)  {c['faces']:,} faces")
        if not cands[kind]:
            print("   no free model of a plausible size (placeholder stays)")
    cands["_version"] = PICKS_VERSION
    json.dump(cands, open(cand_path, "w", encoding="utf-8"), indent=1)
    picks_path = os.path.join(OUT, "picks.txt")
    old = _read_picks(picks_path)
    with open(picks_path, "w", encoding="utf-8") as f:
        f.write(f"# picks v{PICKS_VERSION}\n# kind = auto (the checked default), a number from picks.html "
                "(1 = best ranked), the first 8 letters of a BlenderKit id, or 0 = keep the placeholder\n")
        for kind in CATALOG:
            if kind in cands:
                f.write(f"{kind} = {old.get(kind, 'auto')}\n")
    _write_html(cands, os.path.join(OUT, "picks.html"))
    print(f"[blenderkit] open {os.path.join(OUT, 'picks.html')} , edit {picks_path} if you want other picks,\n"
          f"             then run:  python blender/blenderkit_picker.py install")


def _read_picks(path):
    """kind -> int, 'auto' or an id prefix. Files written by an older version (numbers filled in automatically,
    which point at different models once the defaults change) are ignored."""
    picks = {}
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
        if f"# picks v{PICKS_VERSION}" not in text:
            return {}
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = (s.strip() for s in line.split("=", 1))
                picks[k] = int(v) if v.isdigit() else v.lower()
    return picks


def _choose(kind, lst, choice):
    """The candidate for a picks.txt value, or None for the placeholder."""
    if choice in (None, "auto", ""):
        choice = _default_pick(kind, lst)
    if isinstance(choice, int):
        return lst[min(choice, len(lst)) - 1] if choice > 0 and lst else None
    return next((c for c in lst if c["id"].startswith(choice)), None)


def _write_html(cands, path):
    rows = []
    for kind, lst in cands.items():
        if kind not in CATALOG:
            continue
        note = CATALOG.get(kind, ("", [], (0, 0), (0, 0), ""))[4]
        cells = []
        for i, c in enumerate(lst, 1):
            cells.append(
                f'<figure><span class="n">{i}</span><a href="{html.escape(c["page"])}" target="_blank">'
                f'<img src="{html.escape(c["thumb"])}" loading="lazy" alt=""></a>'
                f'<figcaption><b>{html.escape(c["name"])}</b><br>{c["w"]} × {c["d"]} × {c["h"]} m · '
                f'{c["faces"]:,} faces<br>rating {c["quality"]} ({c.get("votes", 0)} votes) · {html.escape(c["license"])} · '
                f'{html.escape(c["author"])}</figcaption></figure>')
        rows.append(f'<section><h2>{html.escape(kind)} <small>{html.escape(note)}</small></h2>'
                    f'<div class="row">{"".join(cells) or "<p>no plausible free model - placeholder stays</p>"}'
                    f'</div></section>')
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>BlenderKit picks - The Meridian</title>
<style>body{{font:14px system-ui,sans-serif;margin:24px;background:#f6f3ee;color:#222}}
h1{{font-weight:600}}h2{{margin:28px 0 8px;font-size:17px}}small{{color:#777;font-weight:400}}
.row{{display:flex;gap:14px;flex-wrap:wrap}}figure{{margin:0;width:230px;background:#fff;border-radius:8px;
padding:8px;position:relative;box-shadow:0 1px 3px #0002}}img{{width:100%;aspect-ratio:1;object-fit:cover;
border-radius:4px;background:#ddd}}.n{{position:absolute;top:12px;left:12px;background:#222;color:#fff;
border-radius:50%;width:26px;height:26px;display:grid;place-items:center;font-weight:700}}
figcaption{{font-size:12px;line-height:1.4;margin-top:6px}}</style></head><body>
<h1>BlenderKit picks</h1><p>Write the number you like for each kind in <code>renders/blenderkit/picks.txt</code>
(0 = keep the placeholder), then run <code>python blender/blenderkit_picker.py install</code>. Click a picture to
see the model on BlenderKit.</p>{"".join(rows)}</body></html>"""
    open(path, "w", encoding="utf-8").write(page)


def cmd_install(argv):
    key = _api_key(argv)
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    cand_path = os.path.join(OUT, "candidates.json")
    if not os.path.exists(cand_path):
        print("[blenderkit] no candidates yet - searching first")
        cmd_search([a for a in argv if a != "install"])
    cands = json.load(open(cand_path, encoding="utf-8"))
    if cands.get("_version") != PICKS_VERSION:          # defaults changed since the last search: refresh the list
        print("[blenderkit] the checked picks were updated - refreshing the candidates")
        cmd_search([a for a in argv if a != "install"])
        cands = json.load(open(cand_path, encoding="utf-8"))
    picks = _read_picks(os.path.join(OUT, "picks.txt"))
    credits_path = os.path.join(ROOT, "assets", "BLENDERKIT_CREDITS.md")
    credits = {}
    if os.path.exists(credits_path):
        for line in open(credits_path, encoding="utf-8"):
            if line.startswith("- `"):
                credits[line.split("`")[1]] = line.rstrip("\n")
    scene_uuid = str(uuid.uuid4())
    for kind, lst in cands.items():
        if (only and kind not in only) or kind not in CATALOG:
            continue
        folder = os.path.join(MODELS, *CATALOG[kind][0].split("/"))
        c = _choose(kind, lst, picks.get(kind, "auto"))
        if c is None:
            print(f"[blenderkit] {kind:20s} -> placeholder")
            for old in (os.listdir(folder) if os.path.isdir(folder) else []):   # remove an earlier pick
                if old.startswith("bk_"):
                    os.remove(os.path.join(folder, old))
            continue
        os.makedirs(folder, exist_ok=True)
        dst = os.path.join(folder, f"bk_{c['id'][:8]}.blend")
        for old in os.listdir(folder):           # one model per kind: a new pick replaces the previous file
            p = os.path.join(folder, old)
            if os.path.isfile(p) and p != dst:
                os.remove(p)
        if os.path.exists(dst):
            print(f"[blenderkit] {kind:20s} -> {c['name']} (already installed)")
        else:
            print(f"[blenderkit] {kind:20s} -> downloading {c['name']} ...")
            try:
                sep = "&" if "?" in c["download"] else "?"
                info = _get(f"{c['download']}{sep}scene_uuid={scene_uuid}", key)
                url = info.get("filePath") or (info.get("filePaths") or [{}])[0].get("url")
                if not url:
                    raise RuntimeError(f"no file link in the answer: {str(info)[:200]}")
                open(dst, "wb").write(_get(url, binary=True))
            except Exception as e:                                 # noqa: BLE001
                print(f"   failed: {e}\n   (log in to the BlenderKit add-on, or pass --key, then run install again)")
                continue
        credits[kind] = (f"- `{kind}`: BlenderKit **{c['name']}** by {c['author']} ({c['license']}) {c['page']}")
    with open(credits_path, "w", encoding="utf-8") as f:
        f.write("# BlenderKit models used (free)\n\n" + "\n".join(credits[k] for k in sorted(credits)) + "\n")
    print("[blenderkit] done. Now build:  blender -b -P blender/build_all.py")


def main(argv):
    if "--" in argv:                                  # run inside Blender: blender -b -P ... -- install
        argv = argv[argv.index("--") + 1:]
    cmd = next((a for a in argv if a in ("search", "install")), None)
    if cmd == "search":
        cmd_search(argv)
    elif cmd == "install":
        cmd_install(argv)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:] if "bpy" not in sys.modules else sys.argv)
