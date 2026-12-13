"""
materials_lib.py - the Meridian Wilshire material library (Blender 4.2+ / 5.x).

Every material exists in two forms:
  1. PROCEDURAL (always available, no downloads) - node setups tuned to the colours sampled from
     the reference images (DET-00 material board, EXT-01, UA-01, AMN-01 ...).
  2. SCANNED PBR (optional) - if assets/textures/<key>/ contains Poly Haven / ambientCG maps
     (downloaded by blender/fetch_assets.py) they replace the procedural colour/roughness/normal,
     box-projected at real-world scale. Nothing else changes.

All procedural textures use Object coordinates in metres, so meshes need no UVs.
"""
import bpy
import glob
import json
import os

TEX_DIR_DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures")


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(h, a=1.0):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (a,)


def mix_hex(a, b, t):
    """Blend two hex colours in sRGB space (t=0 -> a, t=1 -> b)."""
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02X}" for i in (0, 2, 4))


def sock(node, *names):
    for n in names:
        s = node.inputs.get(n)
        if s is not None:
            return s
    return None


def setv(node, names, value):
    s = sock(node, *(names if isinstance(names, (list, tuple)) else [names]))
    if s is not None:
        try:
            s.default_value = value
        except (TypeError, ValueError):
            pass


class NB:
    """Tiny node-builder helper."""

    def __init__(self, mat):
        self.m = mat
        self.nt = mat.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self.bsdf = self.n.get("Principled BSDF")
        self.out = self.n.get("Material Output")
        self.x = -300

    def node(self, t, **props):
        nd = self.n.new(t)
        nd.location = (self.x, 0)
        self.x -= 220
        for k, v in props.items():
            try:
                setattr(nd, k, v)
            except (AttributeError, TypeError):
                pass
        return nd

    def link(self, a, b):
        self.l.new(a, b)

    def coords(self, scale=(1, 1, 1), rot=(0, 0, 0)):
        tc = self.node("ShaderNodeTexCoord")
        mp = self.node("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        mp.inputs["Rotation"].default_value = rot
        self.link(tc.outputs["Object"], mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def ramp(self, src, stops, interp="LINEAR"):
        r = self.node("ShaderNodeValToRGB")
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) > 2:
            els.remove(els[-1])
        for i, (pos, col) in enumerate(stops):
            e = els[i] if i < 2 else els.new(pos)
            e.position = pos
            e.color = rgba(col) if isinstance(col, str) else col
        self.link(src, r.inputs["Fac"])
        return r

    def bump(self, height, strength=0.2, distance=0.01):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        setv(b, "Distance", distance)
        self.link(height, b.inputs["Height"])
        self.link(b.outputs["Normal"], sock(self.bsdf, "Normal"))
        return b


def new_mat(name):
    m = bpy.data.materials.get("M_" + name)
    if m:
        return m, None
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    return m, NB(m)


def base(nb, color, rough=0.5, metal=0.0):
    setv(nb.bsdf, "Base Color", rgba(color))
    setv(nb.bsdf, "Roughness", rough)
    setv(nb.bsdf, "Metallic", metal)
    nb.m.diffuse_color = rgba(color)


# ----------------------------------------------------------------------------- scanned textures
def find_maps(tex_dir, key):
    d = os.path.join(tex_dir, key)
    if not os.path.isdir(d):
        return None
    files = glob.glob(os.path.join(d, "*.*"))

    def pick(*tags):
        for f in files:
            low = os.path.basename(f).lower()
            if any(t in low for t in tags) and low.endswith((".jpg", ".jpeg", ".png", ".exr", ".tif")):
                return f
        return None
    maps = {"color": pick("diff", "color", "albedo", "basecolor"), "rough": pick("rough"),
            "normal": pick("nor_gl", "normalgl", "normal_gl", "_nor", "normal")}
    if not maps["color"]:
        return None
    meta = os.path.join(d, "meta.json")
    maps["size_m"] = json.load(open(meta)).get("size_m", 2.0) if os.path.exists(meta) else 2.0
    return maps


def _mean_luminance(image):
    """Average luminance of an image (sampled), used to normalise a scan's detail around 1.0."""
    try:
        px = image.pixels[:]
        step = max(4, (len(px) // 4 // 20000) * 4)
        vals = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px) - 3, step)]
        return max(sum(vals) / len(vals), 0.02)
    except Exception:                                          # noqa: BLE001
        return 0.4


# how far a palette-locked scan's own light/dark detail may swing around the design colour (default 0.85..1.15).
# Terrazzo needs its chips to read, so it keeps more of the scan's contrast; it is also honed to a soft sheen.
TINT_RANGE = {"terrazzo_cream": (0.55, 1.3)}
ROUGH_SCALE = {"terrazzo_cream": 0.45}


def apply_scanned(nb, maps, tint=None, key=None):
    vec = nb.coords(scale=(1.0 / maps["size_m"],) * 3)

    def img(path, noncolor=False):
        t = nb.node("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        if noncolor:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"
        t.projection_blend = 0.25
        nb.link(vec, t.inputs["Vector"])
        return t
    c = img(maps["color"])
    if tint:
        # palette-locked: keep the design colour, take only the scan's light/dark detail (weave, grain, creases).
        # detail = scan luminance / its mean, squeezed to 0.85..1.15, so a dark or patterned scan cannot change the hue
        mean = _mean_luminance(c.image)
        bw = nb.node("ShaderNodeRGBToBW")
        nb.link(c.outputs["Color"], bw.inputs[0])
        mr = nb.node("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 2.0 * mean
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = TINT_RANGE.get(key, (0.85, 1.15))
        nb.link(bw.outputs[0], mr.inputs["Value"])
        mix = nb.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mix.inputs[0].default_value = 1.0
        mix.inputs[6].default_value = rgba(tint)
        nb.link(mr.outputs["Result"], mix.inputs[7])
        nb.link(mix.outputs[2], sock(nb.bsdf, "Base Color"))
    else:
        nb.link(c.outputs["Color"], sock(nb.bsdf, "Base Color"))
    if maps.get("rough"):
        r = img(maps["rough"], True).outputs["Color"]
        if key in ROUGH_SCALE:
            m = nb.node("ShaderNodeMath", operation="MULTIPLY")
            m.inputs[1].default_value = ROUGH_SCALE[key]
            nb.link(r, m.inputs[0])
            r = m.outputs[0]
        nb.link(r, sock(nb.bsdf, "Roughness"))
    if maps.get("normal"):
        nm = nb.node("ShaderNodeNormalMap")
        nb.link(img(maps["normal"], True).outputs["Color"], nm.inputs["Color"])
        nb.link(nm.outputs["Normal"], sock(nb.bsdf, "Normal"))


# ----------------------------------------------------------------------------- procedural recipes
def m_travertine(nb, col="#CCBDAA", bold=False):
    base(nb, col, 0.6)
    v = nb.coords(scale=(1.2, 1.2, 6.0))                         # vein-cut: bands run horizontally
    wave = nb.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
    wave.inputs["Scale"].default_value = 0.9 if bold else 3.0     # bold: wide book-matched feature-wall bands
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 6.0
    nb.link(v, wave.inputs["Vector"])
    stops = ([(0.0, "#9C8468"), (0.3, "#BCA88C"), (0.5, col), (0.75, "#E4DACA"), (1.0, "#B09A7E")] if bold
             else [(0.0, "#B9A78F"), (0.5, col), (1.0, "#E2D7C4")])
    r = nb.ramp(wave.outputs["Fac"], stops)
    pits = nb.node("ShaderNodeTexVoronoi")
    pits.inputs["Scale"].default_value = 60
    nb.link(nb.coords(), pits.inputs["Vector"])
    pr = nb.ramp(pits.outputs["Distance"], [(0.0, (0.25, 0.22, 0.18, 1)), (0.06, (1, 1, 1, 1))], "LINEAR")
    mix = nb.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mix.inputs[0].default_value = 1.0
    nb.link(r.outputs["Color"], mix.inputs[6])
    nb.link(pr.outputs["Color"], mix.inputs[7])
    nb.link(mix.outputs[2], sock(nb.bsdf, "Base Color"))
    nb.bump(pits.outputs["Distance"], 0.15, 0.004)


def m_planks(nb, col="#CAAD8F", plank_w=0.23, plank_l=1.9, dark="#9C7B5C", herringbone=False):
    base(nb, col, 0.42)
    v = nb.coords()
    br = nb.node("ShaderNodeTexBrick")
    br.offset = 0.37
    br.offset_frequency = 1
    br.inputs["Scale"].default_value = 1.0
    setv(br, "Mortar Size", 0.0015)
    setv(br, "Brick Width", plank_l)
    setv(br, "Row Height", plank_w)
    br.inputs["Color1"].default_value = rgba(col)
    br.inputs["Color2"].default_value = rgba(dark)
    br.inputs["Mortar"].default_value = rgba("#5A4634")
    nb.link(v, br.inputs["Vector"])
    grain = nb.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    grain.inputs["Scale"].default_value = 0.6
    grain.inputs["Distortion"].default_value = 9.0
    grain.inputs["Detail"].default_value = 8.0
    nb.link(nb.coords(scale=(0.25, 6.0, 6.0)), grain.inputs["Vector"])
    gr = nb.ramp(grain.outputs["Fac"], [(0.0, (0.82, 0.8, 0.78, 1)), (1.0, (1.05, 1.03, 1.0, 1))])
    mix = nb.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mix.inputs[0].default_value = 1.0
    nb.link(br.outputs["Color"], mix.inputs[6])
    nb.link(gr.outputs["Color"], mix.inputs[7])
    nb.link(mix.outputs[2], sock(nb.bsdf, "Base Color"))
    nb.bump(br.outputs["Fac"], 0.25, 0.002)


def m_wood(nb, col="#6E4B33", light="#8B6446", scale=0.5):
    base(nb, col, 0.4)
    grain = nb.node("ShaderNodeTexWave", wave_type="RINGS")
    grain.inputs["Scale"].default_value = scale
    grain.inputs["Distortion"].default_value = 7.0
    grain.inputs["Detail"].default_value = 6.0
    nb.link(nb.coords(scale=(0.15, 1.0, 8.0)), grain.inputs["Vector"])
    r = nb.ramp(grain.outputs["Fac"], [(0.0, col), (0.6, light), (1.0, col)])
    nb.link(r.outputs["Color"], sock(nb.bsdf, "Base Color"))
    setv(nb.bsdf, ["Coat Weight", "Clearcoat"], 0.15)


def m_marble(nb, col="#E6E0D6", vein="#8E8270", gold="#B49A6E"):
    base(nb, col, 0.12)
    n = nb.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.4
    n.inputs["Detail"].default_value = 12.0
    setv(n, "Roughness", 0.62)
    setv(n, "Distortion", 1.6)
    nb.link(nb.coords(scale=(1, 1, 1), rot=(0.3, 0.6, 0.2)), n.inputs["Vector"])
    r = nb.ramp(n.outputs["Fac"], [(0.0, col), (0.475, col), (0.495, vein), (0.505, gold), (0.53, col), (1.0, "#F1EDE6")])
    nb.link(r.outputs["Color"], sock(nb.bsdf, "Base Color"))
    setv(nb.bsdf, ["Coat Weight", "Clearcoat"], 0.3)


def m_terrazzo(nb, col="#DCCDBB"):
    base(nb, col, 0.3)
    vo = nb.node("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = 45
    nb.link(nb.coords(), vo.inputs["Vector"])
    r = nb.ramp(vo.outputs["Color"], [(0.0, "#BFAE98"), (0.55, col), (0.8, "#E9DFD2"), (1.0, "#A58F75")], "CONSTANT")
    nb.link(r.outputs["Color"], sock(nb.bsdf, "Base Color"))


def m_fabric(nb, col, loop_scale=380, strength=0.35, sheen=0.6):
    base(nb, col, 0.95)
    vo = nb.node("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = loop_scale
    nb.link(nb.coords(), vo.inputs["Vector"])
    nb.bump(vo.outputs["Distance"], strength, 0.002)
    setv(nb.bsdf, ["Sheen Weight", "Sheen"], sheen)


def m_sheer(nb, col, translucency=0.55, alpha=0.82):
    """Sheer linen curtains: diffuse fabric mixed with a Translucent BSDF (daylight glows through the folds) and a
    little transparency, so the city shows faintly through, as in the Gemini interiors."""
    base(nb, col, 0.9)
    setv(nb.bsdf, ["Sheen Weight", "Sheen"], 0.5)
    setv(nb.bsdf, "Alpha", alpha)
    tl = nb.node("ShaderNodeBsdfTranslucent")
    tl.inputs["Color"].default_value = rgba(mix_hex(col, "#FFE7C2", 0.25))
    mix = nb.node("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = translucency
    nb.link(nb.bsdf.outputs[0], mix.inputs[1])
    nb.link(tl.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], nb.out.inputs["Surface"])
    nb.m.diffuse_color = rgba(col, alpha)
    try:
        nb.m.blend_method = "BLEND"          # EEVEE / viewport; Cycles reads Alpha directly
    except (AttributeError, TypeError):
        pass


def m_leather(nb, col="#8A4A22"):
    base(nb, col, 0.45)
    n = nb.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 160
    nb.link(nb.coords(), n.inputs["Vector"])
    r = nb.ramp(n.outputs["Fac"], [(0.3, "#6E3817"), (0.7, col)])
    nb.link(r.outputs["Color"], sock(nb.bsdf, "Base Color"))
    nb.bump(n.outputs["Fac"], 0.12, 0.002)


def m_metal(nb, col, rough, aniso=0.0):
    base(nb, col, rough, 1.0)
    setv(nb.bsdf, ["Anisotropic"], aniso)


def m_glass(nb, col, rough=0.02, ior=1.52, coating=0.0, shadow_pass=True):
    """coating > 0 fakes a low-e reflective coat (stronger Fresnel), as on the tower glass in EXT-01."""
    base(nb, col, rough)
    if coating:
        # low-e metallic coat: stronger, warm-tinted reflection (Principled v2 Specular Tint colours F0),
        # darker transmission - reads bronze-gold at golden hour like EXT-01/02 instead of sky-grey
        setv(nb.bsdf, ["Specular IOR Level"], 0.5 + coating)
        setv(nb.bsdf, ["Specular Tint"], rgba("#E9BC7E"))
        # Base Color tints TRANSMISSION in Principled v2: keep it light (~45 % visible light transmission,
        # like real bronze low-e IGUs) so interiors see the city; the bronze read comes from the tinted reflection
        setv(nb.bsdf, "Base Color", rgba(mix_hex(col, "#FFFFFF", 0.62)))
    setv(nb.bsdf, ["Transmission Weight", "Transmission"], 1.0)
    setv(nb.bsdf, "IOR", ior)
    nb.m.diffuse_color = rgba(col, 0.35)
    if shadow_pass:
        # archviz glass: Cycles cannot trace sunlight through refractive glass without caustics, so shadow
        # rays see a tinted Transparent BSDF instead -> daylight and sun patches reach the interiors
        lp = nb.node("ShaderNodeLightPath")
        tr = nb.node("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = rgba(mix_hex(col, "#FFFFFF", 0.55))
        mix = nb.node("ShaderNodeMixShader")
        nb.link(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nb.link(nb.bsdf.outputs[0], mix.inputs[1])
        nb.link(tr.outputs[0], mix.inputs[2])
        nb.link(mix.outputs[0], nb.out.inputs["Surface"])


def m_water(nb):
    m_glass(nb, "#7FC4CF", 0.01, 1.333, shadow_pass=False)
    n = nb.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 3
    nb.link(nb.coords(scale=(1, 1, 0.2)), n.inputs["Vector"])
    nb.bump(n.outputs["Fac"], 0.08, 0.05)


def m_emission(nb, col, strength):
    base(nb, col, 0.5)
    setv(nb.bsdf, ["Emission Color", "Emission"], rgba(col))
    setv(nb.bsdf, "Emission Strength", strength)


def m_foliage(nb, col):
    base(nb, col, 0.7)
    setv(nb.bsdf, ["Subsurface Weight"], 0.15)
    n = nb.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4
    nb.link(nb.coords(), n.inputs["Vector"])
    r = nb.ramp(n.outputs["Fac"], [(0.3, "#4C5E33"), (0.7, col)])
    nb.link(r.outputs["Color"], sock(nb.bsdf, "Base Color"))


# key -> (recipe, args, tint for scanned)
def recipes(pal):
    P = lambda k, d: pal.get(k, {}).get("hex", d)
    return {
        "glass_bronze_lowe": (m_glass, (P("glass_bronze_lowe", "#6D5A42"), 0.015, 1.52, 0.6)),
        "clear_rail_glass": (m_glass, ("#DCE6E8", 0.01)),
        "champagne_aluminium": (m_metal, (P("champagne_aluminium", "#BFA77E"), 0.32, 0.3)),
        "dark_bronze_metal": (m_metal, (P("dark_bronze_metal", "#3A3029"), 0.38, 0.2)),
        "brushed_brass": (m_metal, (P("brushed_brass", "#B39363"), 0.28, 0.6)),
        "warm_white_slab": (base, (P("warm_white_slab", "#E9E4DA"), 0.55)),
        "travertine_podium": (m_travertine, (P("travertine_podium", "#CCBDAA"),)),
        "travertine_furniture": (m_travertine, ("#D6C7B1",)),
        "travertine_veincut": (m_travertine, ("#CDBDA4", True)),     # AMN-01 feature wall: strong horizontal bands
        "white_oak_floor": (m_planks, (P("white_oak_floor", "#CAAD8F"),)),
        "oak_herringbone": (m_planks, ("#C29F7C", 0.12, 0.6, "#A9865F")),
        "white_oak_furniture": (m_wood, ("#C8A882", "#D9BC98", 0.7)),
        "walnut_millwork": (m_wood, (P("walnut_millwork", "#6E4B33"), "#8B6446")),
        "calacatta_marble": (m_marble, (P("calacatta_marble", "#E6E0D6"),)),
        "terrazzo_cream": (m_terrazzo, (P("terrazzo_cream", "#DCCDBB"),)),
        "warm_plaster_walls": (m_fabric, (P("warm_plaster_walls", "#E4DDD2"), 30, 0.05, 0.0)),
        "ceiling_white": (base, ("#EEEAE3", 0.85)),
        "oatmeal_boucle": (m_fabric, (P("oatmeal_boucle", "#D9CFC0"), 420, 0.5)),
        "oatmeal_linen": (m_fabric, (P("oatmeal_linen", "#D2C6B5"), 900, 0.2)),
        "sheer_linen": (m_sheer, ("#F1EADF",)),
        "bedding_ivory": (m_fabric, ("#ECE6DC", 700, 0.15)),
        "terracotta_linen": (m_fabric, ("#B7714F", 700, 0.15)),
        "olive_velvet": (m_fabric, (P("olive_velvet", "#5B5E3A"), 1200, 0.1, 1.0)),
        "jute_rug": (m_fabric, (P("jute_rug", "#C4AF92"), 160, 0.6, 0.0)),
        "cognac_leather": (m_leather, (P("cognac_leather", "#8A4A22"),)),
        "limestone_porcelain": (base, (P("limestone_porcelain", "#C9C1B6"), 0.45)),
        "white_ceramic": (base, ("#F4F2EE", 0.08)),
        "stone_resin_white": (base, ("#F2F0EB", 0.25)),
        "mirror": (m_metal, ("#E8E8E8", 0.02)),
        "matte_white_lacquer": (base, ("#ECE7DE", 0.45)),
        "appliance_steel": (m_metal, ("#9A9A98", 0.3)),
        "black_glass": (base, ("#151515", 0.05)),
        "rubber_floor": (base, ("#181818", 0.85)),
        "cedar": (m_wood, ("#A06A43", "#B9845A", 0.9)),
        "teak": (m_wood, ("#9B7350", "#B28B66", 0.8)),
        "core_concrete": (base, ("#A8A49C", 0.9)),
        "deck_pavers": (m_travertine, ("#D3C8B6",)),
        "concrete_sidewalk": (base, ("#B9B4AA", 0.85)),
        "asphalt": (base, ("#2E2E30", 0.9)),
        "lane_paint": (base, ("#E8E4D8", 0.6)),
        "lawn_planting": (m_foliage, ("#7C8452",)),
        "palm_trunk": (m_wood, ("#7A6A55", "#8E7C64", 2.0)),
        "palm_crown": (m_foliage, ("#5B7340",)),
        "palm_skirt": (base, ("#7A6248", 0.95)),
        "olive_crown": (m_foliage, ("#8A9470",)),
        "context_clay": (base, ("#D6D0C6", 0.8)),
        "context_roof": (base, ("#BDB6AA", 0.85)),
        "context_glass": (m_metal, ("#6F7A80", 0.12)),
        "city_tree": (m_foliage, ("#55663A",)),
        "pool_tile": (base, (P("pool_tile", "#3E8E9C"), 0.2)),
        "pool_water": (m_water, ()),
        "canopy_soffit_wood": (m_wood, (P("soffit_wood", "#8A5A35"), "#A06B42", 1.2)),
        "led_warm": (m_emission, ("#FFD7A0", 12.0)),
        "lamp_shade_glow": (m_emission, ("#F6E2C4", 2.5)),
        "onyx_backlit": (m_emission, ("#E9B56A", 3.0)),
        "onyx_soft": (m_emission, ("#E2B57A", 0.22)),
        "screen_white": (m_emission, ("#F4F4F2", 0.6)),
        "fire": (m_emission, ("#FF8A2A", 25.0)),
        "window_life": (m_emission, ("#FFCF94", 1.6)),
        # interior styling materials added to match the AI-finished gallery images (docs/07)
        "rattan_cane": (m_fabric, ("#C6A06C", 140, 0.7, 0.0)),
        "terracotta_pot": (base, ("#B26E4A", 0.85)),
        "piano_mahogany": (m_wood, ("#4E2818", "#6E3A22", 0.6)),
        "paper_shade_glow": (m_emission, ("#F5E3C8", 0.35)),
        "bottle_amber": (base, ("#7A4317", 0.12)),
        "bottle_clear": (base, ("#C9CFC6", 0.08)),
        "agave_leaf": (m_foliage, ("#8BA090",)),
        "art_rust": (base, ("#A65A3A", 0.9)),
        "art_ochre": (base, ("#C99A5B", 0.9)),
        "art_cream": (base, ("#EADFCC", 0.9)),
        "towel_white": (m_fabric, ("#F1EEE8", 260, 0.5, 0.4)),
        "books_mixed": (base, ("#B9A58A", 0.8)),
    }


# scans whose colour must not override the design palette (fabrics/leather/rug picked by keyword may come in any
# colour or pattern): only their detail, roughness and normal are used, tinted with the recipe's own colour
PALETTE_LOCKED = {"oatmeal_boucle", "oatmeal_linen", "jute_rug", "cognac_leather", "warm_plaster_walls",
                  "terrazzo_cream"}      # the downloaded terrazzo scan is brown: keep its chips, use the cream

SCANNED_KEYS = ["travertine_podium", "white_oak_floor", "walnut_millwork", "terrazzo_cream",
                "warm_plaster_walls", "oatmeal_boucle", "oatmeal_linen", "jute_rug", "cognac_leather",
                "limestone_porcelain", "deck_pavers", "asphalt", "concrete_sidewalk", "teak", "white_oak_furniture"]


def build_library(spec, tex_dir=TEX_DIR_DEFAULT):
    """Create every material once. Returns {key: material}."""
    lib = {}
    pal = spec.get("palette", {})
    for key, (fn, args) in recipes(pal).items():
        mat, nb = new_mat(key)
        if nb is not None:
            maps = find_maps(tex_dir, key) if key in SCANNED_KEYS else None
            if maps:
                colour = args[0] if args and isinstance(args[0], str) and args[0].startswith("#") else "#888888"
                base(nb, colour, 0.5)
                apply_scanned(nb, maps, tint=colour if key in PALETTE_LOCKED else None, key=key)
                mat["source"] = "scanned:" + os.path.basename(os.path.dirname(maps["color"]))
            else:
                fn(nb, *args)
                mat["source"] = "procedural"
            mat["spec_key"] = key
            if key in BEVEL_RADIUS or not any(t in key for t in NO_BEVEL):
                add_bevel(nb, BEVEL_RADIUS.get(key, 0.008))
        lib[key] = mat
    return lib


# Real edges are never knife-sharp: a render-time Bevel shader rounds every edge by a few mm so stone, metal,
# millwork and furniture catch a highlight line (one of the strongest "it's a photo" cues). No geometry cost.
NO_BEVEL = ("glass", "water", "led", "lamp", "onyx", "screen", "fire", "window_life", "crown", "lawn", "palm",
            "olive", "city_tree", "lane_paint", "asphalt", "mirror", "sheer", "bedding", "shade", "agave",
            "bottle", "art_")
BEVEL_RADIUS = {"travertine_podium": 0.012, "champagne_aluminium": 0.006, "warm_white_slab": 0.01,
                "oatmeal_boucle": 0.03, "oatmeal_linen": 0.02, "cognac_leather": 0.025, "olive_velvet": 0.02}


def add_bevel(nb, radius):
    """Insert a Bevel node in front of the BSDF normal, keeping any existing bump/normal map chained in."""
    nsock = sock(nb.bsdf, "Normal")
    if nsock is None:
        return
    bev = nb.node("ShaderNodeBevel")
    try:
        bev.samples = 6
    except AttributeError:
        pass
    bev.inputs["Radius"].default_value = radius
    if nsock.is_linked:
        src = nsock.links[0].from_socket
        nb.l.remove(nsock.links[0])
        nb.link(src, bev.inputs["Normal"])
    nb.link(bev.outputs["Normal"], nsock)


def flatten_for_export(spec):
    """glTF / FBX can't carry procedural node colours (noise/ramps/mix shaders), which export as white. On this
    in-memory copy (the .blend is not saved) each material is reduced to its Principled BSDF wired straight
    to the output, with the spec palette colour as a flat Base Color. Scanned image textures are kept."""
    recipes_ = recipes(spec.get("palette", {}))
    n = 0
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        out = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out is None:
            continue
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        bc = bsdf.inputs["Base Color"]
        src = bc.links[0].from_node if bc.is_linked else None
        if src is not None and src.type != "TEX_IMAGE":
            args = recipes_.get(m.get("spec_key", ""), (None, ()))[1]
            hexcol = args[0] if args and isinstance(args[0], str) else None
            for l in list(bc.links):
                nt.links.remove(l)
            if hexcol:
                bc.default_value = rgba(hexcol)
            n += 1
        for name in ("Normal", "Roughness"):              # procedural bumps / roughness maps don't export
            sock = bsdf.inputs.get(name)
            if sock is not None and sock.is_linked and sock.links[0].from_node.type != "TEX_IMAGE" \
                    and sock.links[0].from_node.type != "NORMAL_MAP":
                for l in list(sock.links):
                    nt.links.remove(l)
    print(f"[export] flattened {n} procedural materials to palette colours")
