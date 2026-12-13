"""
build_background.py - the "same background" as the reference images.

Three layers, near to far:
  1. CITY CARPET (next to the parcel - 4.3 km): procedural LA blocks on a street grid aligned to Wilshire: houses,
     walk-ups, Wilshire-corridor towers, parking lots, parks and street trees (veg_lib.py); a cheaper
     one-mass-per-block ring beyond 2.3 km. Real 3D, so parallax is correct when the camera moves.
  2. GROUND DISC (to 4.5 km): warm haze-tinted terrain, so the horizon has no hard edge.
  3. CYCLORAMA (R 4.5 km): a cylinder carrying assets/backdrop/la_cyclorama.png, composited by
     tools/make_cyclorama.py from YOUR reference images (EXT-02 mountains north, EXT-09 Downtown east,
     EXT-03 ocean west). The sky part is transparent, so Blender's physical sky (build_tower.build_lighting)
     shows through and stays consistent with the sun.

Optional: if assets/hdri/*.hdr|*.exr exists (blender/fetch_assets.py downloads one from Poly Haven), it is
used for lighting only (camera rays still see the physical sky + cyclorama), via a Light Path mix.

Run after build_tower.py in the same session (build_all.py does that), or alone on an open .blend:
    blender -b blender/out/meridian_detailed.blend -P blender/build_background.py
"""
import bpy
import bmesh
import glob
import math
import os
import random
import sys
from mathutils import Matrix, Vector  # noqa: F401

import json

NEAR_TREES = 600.0        # m from the tower: street trees this close use the real model when one is downloaded
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CYCLO_IMG = os.path.join(ROOT, "assets", "backdrop", "la_cyclorama.png")
HDRI_DIR = os.path.join(ROOT, "assets", "hdri")

# must match tools/make_cyclorama.py
IMG_W, IMG_H, HORIZON_ROW = 8192, 600, 478
PX_PER_DEG = IMG_W / 360.0
R_CYCLO = 4500.0
EYE_Z = 30.0                     # cyclorama horizon height: a compromise between street (1.7 m) and aerial views
WILSHIRE_Y = -58.0


def get_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)


# ----------------------------------------------------------------------------- materials
def mat_cyclorama():
    m = bpy.data.materials.new("M_cyclorama")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    if os.path.exists(CYCLO_IMG):
        tex.image = bpy.data.images.load(CYCLO_IMG, check_existing=True)
        tex.image.alpha_mode = "STRAIGHT"
    else:
        print(f"[background] WARNING {CYCLO_IMG} missing - run: python tools/make_cyclorama.py")
    tex.extension = "REPEAT"
    tex.interpolation = "Cubic"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    # slight warm grade so the photo plates sit in the render's AgX tone curve
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.9
    hsv.inputs["Value"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], em.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass
    m["strength_hint"] = "raise Emission Strength if the backdrop looks darker than the sky"
    return m


def mat_basic(name, hex_col, rough=0.85, noise_hex=None, noise_scale=0.02):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    if noise_hex:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = noise_scale
        n.inputs["Detail"].default_value = 6
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = hex_rgba(hex_col)
        ramp.color_ramp.elements[1].color = hex_rgba(noise_hex)
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = hex_rgba(hex_col)
    return m


def mat_city_blocks():
    """Stucco walls with a window grid on vertical faces (dark reflective glass, ~3.3 m floors), per-building
    tint from the 'tint' face attribute (cream / sand / white / terracotta on low roofs)."""
    m = bpy.data.materials.new("M_city_blocks")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N.get("Principled BSDF")
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_name = "tint"
    attr.attribute_type = "GEOMETRY"
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    stops = [(0.0, "#E3D9C8"), (0.25, "#D2C2A6"), (0.45, "#EEEAE2"), (0.62, "#BFAE96"),
             (0.78, "#A9927A"), (0.9, "#B06B4E")]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], hex_rgba(stops[0][1])
    cr.elements[1].position, cr.elements[1].color = stops[1][0], hex_rgba(stops[1][1])
    for p, h in stops[2:]:
        e = cr.elements.new(p)
        e.color = hex_rgba(h)
    L.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    # facade mask: vertical faces only
    geo = N.new("ShaderNodeNewGeometry")
    sep_n = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], sep_n.inputs[0])
    absz = N.new("ShaderNodeMath"); absz.operation = "ABSOLUTE"
    L.new(sep_n.outputs["Z"], absz.inputs[0])
    vert = N.new("ShaderNodeMath"); vert.operation = "LESS_THAN"; vert.inputs[1].default_value = 0.3
    L.new(absz.outputs[0], vert.inputs[0])
    # facade UV: u runs along the wall (x on N/S faces, y on E/W faces), v = height
    sep_p = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep_p.inputs[0])
    ax = N.new("ShaderNodeMath"); ax.operation = "ABSOLUTE"; L.new(sep_n.outputs["X"], ax.inputs[0])
    ay = N.new("ShaderNodeMath"); ay.operation = "ABSOLUTE"; L.new(sep_n.outputs["Y"], ay.inputs[0])
    ux = N.new("ShaderNodeMath"); ux.operation = "MULTIPLY"; L.new(sep_p.outputs["X"], ux.inputs[0]); L.new(ay.outputs[0], ux.inputs[1])
    uy = N.new("ShaderNodeMath"); uy.operation = "MULTIPLY"; L.new(sep_p.outputs["Y"], uy.inputs[0]); L.new(ax.outputs[0], uy.inputs[1])
    u = N.new("ShaderNodeMath"); u.operation = "ADD"; L.new(ux.outputs[0], u.inputs[0]); L.new(uy.outputs[0], u.inputs[1])
    comb = N.new("ShaderNodeCombineXYZ")
    L.new(u.outputs[0], comb.inputs["X"]); L.new(sep_p.outputs["Z"], comb.inputs["Y"])
    # per-building window module from the tint value: ribbon-window offices, punched-window apartments, ...
    wmod = N.new("ShaderNodeMapRange")
    L.new(attr.outputs["Fac"], wmod.inputs["Value"])
    wmod.inputs["To Min"].default_value, wmod.inputs["To Max"].default_value = 1.7, 3.6
    mort = N.new("ShaderNodeMapRange")
    frac = N.new("ShaderNodeMath"); frac.operation = "FRACT"
    tmul = N.new("ShaderNodeMath"); tmul.operation = "MULTIPLY"; tmul.inputs[1].default_value = 7.31
    L.new(attr.outputs["Fac"], tmul.inputs[0]); L.new(tmul.outputs[0], frac.inputs[0])
    L.new(frac.outputs[0], mort.inputs["Value"])
    mort.inputs["To Min"].default_value, mort.inputs["To Max"].default_value = 0.35, 0.85
    brick = N.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 1.0
    L.new(mort.outputs["Result"], brick.inputs["Mortar Size"])
    L.new(wmod.outputs["Result"], brick.inputs["Brick Width"])
    brick.inputs["Row Height"].default_value = 3.3
    brick.inputs["Color1"].default_value = hex_rgba("#2B323B")      # glass: dark, sky-reflecting and lit panes
    brick.inputs["Color2"].default_value = hex_rgba("#7C8794")
    brick.inputs["Mortar"].default_value = hex_rgba("#3A4048")       # storefront band between the panes
    try:
        brick.inputs["Bias"].default_value = -0.35
    except KeyError:
        pass
    L.new(comb.outputs[0], brick.inputs["Vector"])
    win = N.new("ShaderNodeMath"); win.operation = "SUBTRACT"; win.inputs[0].default_value = 1.0
    L.new(brick.outputs["Fac"], win.inputs[1])                   # 1 = window, 0 = wall
    # ground floor: storefront glass band below 4 m on taller buildings
    low = N.new("ShaderNodeMath"); low.operation = "LESS_THAN"; low.inputs[1].default_value = 3.8
    L.new(sep_p.outputs["Z"], low.inputs[0])
    shop = N.new("ShaderNodeMath"); shop.operation = "MAXIMUM"
    lowz = N.new("ShaderNodeMath"); lowz.operation = "MULTIPLY"; lowz.inputs[1].default_value = 0.85
    L.new(low.outputs[0], lowz.inputs[0])
    L.new(win.outputs[0], shop.inputs[0]); L.new(lowz.outputs[0], shop.inputs[1])
    mask = N.new("ShaderNodeMath"); mask.operation = "MULTIPLY"
    L.new(shop.outputs[0], mask.inputs[0]); L.new(vert.outputs[0], mask.inputs[1])
    # stucco grime: large soft noise + vertical rain streaks darken the walls a little
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.08
    try:
        nz.inputs["Detail"].default_value = 6.0
    except KeyError:
        pass
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    streak_v = N.new("ShaderNodeMapping"); streak_v.inputs["Scale"].default_value = (1.6, 1.6, 0.04)
    L.new(tc.outputs["Object"], streak_v.inputs["Vector"])
    streak = N.new("ShaderNodeTexNoise"); streak.inputs["Scale"].default_value = 2.2
    L.new(streak_v.outputs["Vector"], streak.inputs["Vector"])
    grime = N.new("ShaderNodeMix"); grime.data_type = "FLOAT"
    grime.inputs["Factor"].default_value = 0.5
    L.new(nz.outputs["Fac"], grime.inputs["A"]); L.new(streak.outputs["Fac"], grime.inputs["B"])
    gr = N.new("ShaderNodeMapRange")
    L.new(grime.outputs["Result"], gr.inputs["Value"])
    gr.inputs["From Min"].default_value, gr.inputs["From Max"].default_value = 0.35, 0.7
    gr.inputs["To Min"].default_value, gr.inputs["To Max"].default_value = 0.78, 1.0
    wall = N.new("ShaderNodeMix"); wall.data_type = "RGBA"; wall.blend_type = "MULTIPLY"
    wall.inputs["Factor"].default_value = 1.0
    L.new(ramp.outputs["Color"], wall.inputs["A"])
    grey = N.new("ShaderNodeCombineColor")
    for k in ("Red", "Green", "Blue"):
        L.new(gr.outputs["Result"], grey.inputs[k])
    L.new(grey.outputs["Color"], wall.inputs["B"])
    # roofs (horizontal faces): grey membrane / gravel, not facade stucco
    roofmix = N.new("ShaderNodeMix"); roofmix.data_type = "RGBA"
    L.new(vert.outputs[0], roofmix.inputs["Factor"])
    roofcol = N.new("ShaderNodeMix"); roofcol.data_type = "RGBA"
    L.new(nz.outputs["Fac"], roofcol.inputs["Factor"])
    roofcol.inputs["A"].default_value = hex_rgba("#8E8A84")
    roofcol.inputs["B"].default_value = hex_rgba("#C9C5BD")
    L.new(roofcol.outputs["Result"], roofmix.inputs["A"])
    L.new(wall.outputs["Result"], roofmix.inputs["B"])
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"
    L.new(mask.outputs[0], col.inputs["Factor"])
    L.new(roofmix.outputs["Result"], col.inputs["A"])
    L.new(brick.outputs["Color"], col.inputs["B"])
    L.new(col.outputs["Result"], bsdf.inputs["Base Color"])
    rough = N.new("ShaderNodeMapRange")
    L.new(mask.outputs[0], rough.inputs["Value"])
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.85, 0.05
    L.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    return m


def add_haze(m, near=250.0, far=3800.0, max_fac=0.8, color="#D6C4B0", strength=1.0):
    """Aerial perspective for camera rays: blend towards the warm LA haze with distance (same colour and
    brightness as the cyclorama haze band, so the city melts into the backdrop like in EXT-02/03)."""
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    out = next(n for n in N if n.type == "OUTPUT_MATERIAL")
    src = out.inputs["Surface"].links[0].from_socket
    lp = N.new("ShaderNodeLightPath")
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = near, far
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.0, max_fac
    try:
        mr.interpolation_type = "SMOOTHSTEP"
    except (AttributeError, TypeError):
        pass
    L.new(lp.outputs["Ray Length"], mr.inputs["Value"])
    # "seen directly": camera rays AND rays that only went through glass (no diffuse / glossy bounce yet), so the
    # city seen from the interiors through the windows gets the same haze as from outside (it was crisp white boxes)
    bounces = N.new("ShaderNodeMath"); bounces.operation = "ADD"
    L.new(lp.outputs["Diffuse Depth"], bounces.inputs[0]); L.new(lp.outputs["Glossy Depth"], bounces.inputs[1])
    direct = N.new("ShaderNodeMath"); direct.operation = "LESS_THAN"; direct.inputs[1].default_value = 0.5
    L.new(bounces.outputs[0], direct.inputs[0])
    cam = N.new("ShaderNodeMath"); cam.operation = "MULTIPLY"
    L.new(mr.outputs["Result"], cam.inputs[0]); L.new(direct.outputs[0], cam.inputs[1])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba(color)
    em.inputs["Strength"].default_value = strength
    mix = N.new("ShaderNodeMixShader")
    L.new(cam.outputs[0], mix.inputs["Fac"])
    L.new(src, mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------- geometry
def build_cyclorama(col, mat):
    """Open cylinder, inward-facing, UV u = bearing/360 (north = 0, clockwise), v linear in elevation."""
    segs = 256
    # elevation of each image row: row r -> (HORIZON_ROW - r) / PX_PER_DEG degrees
    rows = [0, 60, 120, 180, 240, 300, 360, 400, 430, 455, 470, 478, 490, 510, 540, 570, 600]
    me = bpy.data.meshes.new("BG_cyclorama")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid = []
    for r in rows:
        el = math.radians((HORIZON_ROW - r) / PX_PER_DEG)
        z = EYE_Z + R_CYCLO * math.tan(el)
        ring = []
        for s in range(segs + 1):
            b = 2 * math.pi * s / segs
            ring.append(bm.verts.new((R_CYCLO * math.sin(b), R_CYCLO * math.cos(b), z)))
        grid.append((ring, 1.0 - r / IMG_H))
    for i in range(len(grid) - 1):
        (top, vt), (bot, vb) = grid[i], grid[i + 1]
        for s in range(segs):
            # winding so normals face the centre
            f = bm.faces.new((top[s], top[s + 1], bot[s + 1], bot[s]))
            u0, u1 = s / segs, (s + 1) / segs
            for loop, (u, v) in zip(f.loops, ((u0, vt), (u1, vt), (u1, vb), (u0, vb))):
                loop[uv].uv = (u, v)
    bm.faces.ensure_lookup_table()
    f0 = bm.faces[0]
    f0.normal_update()
    if f0.normal.dot(f0.calc_center_median()) > 0:          # pointing outward -> flip all to face the centre
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new("BG_cyclorama", me)
    for attr in ("visible_diffuse", "visible_shadow", "visible_volume_scatter", "visible_transmission"):
        if hasattr(ob, attr):
            setattr(ob, attr, False)
    ob["level"] = "BACKGROUND"
    ob.hide_select = True
    col.objects.link(ob)
    return ob


def build_ground(col, mat):
    me = bpy.data.meshes.new("BG_ground")
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=96, radius=R_CYCLO * 1.02)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -0.35))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new("BG_ground", me)
    ob["level"] = "BACKGROUND"
    ob.hide_select = True
    col.objects.link(ob)
    return ob


def _seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / max(1e-9, dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _load_spec():
    import json
    return json.load(open(os.path.join(ROOT, "spec", "building_spec.json"), encoding="utf-8"))


def build_city_carpet(col, m_blocks, m_trees, m_roads, m_trunks, seed=90048, r_min=40.0, r_mid=2300.0,
                      r_max=4300.0):
    """LA Westside fabric on a street grid aligned with Wilshire (E-W):
       * r_min..r_mid  lots with houses / 2-4 storey apartments, Wilshire high-rises, rooftop plant, parks,
                       parking lots and street trees (veg_lib broadleaf)
       * r_mid..r_max  one simplified mass per block (cheap, reads as texture near the horizon)
       Sight-lines of every spec camera and the parcel stay clear."""
    import veg_lib
    spec = _load_spec()
    sights = [(c["location"][:2], c["look_at"][:2]) for c in spec["cameras"].values()]
    cones = []                     # street-level cameras: keep the whole field of view in front of the subject
    for c in spec["cameras"].values():
        if c["location"][2] < 20:
            (cx0, cy0), (tx, ty) = c["location"][:2], c["look_at"][:2]
            half = math.atan(18.0 / c["lens_mm"]) + math.radians(4)
            cones.append((cx0, cy0, math.atan2(tx - cx0, ty - cy0), math.hypot(tx - cx0, ty - cy0) + 25, half))
    yc = spec["site"]["road_centerline_y"]
    wil_half = spec["site"]["wilshire_road_width"] / 2 + spec["site"]["sidewalk_width"] + 3.0
    rnd = random.Random(seed)
    bm = bmesh.new()
    tint = bm.faces.layers.float.new("tint")
    bm_t, bm_tr, bm_r = bmesh.new(), bmesh.new(), bmesh.new()
    # real street-tree model downloaded (assets/models/street_tree/)? Then trees within NEAR_TREES m become points
    # that asset_swap.py fills with instances of it; farther ones stay cheap procedural blobs.
    use_model = bool(glob.glob(os.path.join(ROOT, "assets", "models", "street_tree", "**", "*.*"), recursive=True))
    street_pts = []

    def tree(x, y, h, d, trunk=False):
        if use_model and d < NEAR_TREES:
            street_pts.append(("street_tree", "BACKGROUND", round(x, 2), round(y, 2), 0.0, round(h, 2)))
            return
        veg_lib.broadleaf(bm_t, x, y, 0, h, rnd, bm_trunk=bm_tr if (trunk and d < 600) else None,
                          detail=2 if d < 700 else 1)
    block_x, block_y, street = 110.0, 80.0, 16.0
    n_x, n_y = int(r_max / block_x) + 1, int(r_max / block_y) + 1
    count = 0

    def add_box(target, cx, cy, z0, sx, sy, sz, t=None):
        # manual cube: bmesh.ops.create_cube slows down as the target mesh grows (tens of thousands of calls)
        x0, x1, y0, y1, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, z0 + sz
        v = [target.verts.new(c) for c in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                           (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = target.faces.new([v[i] for i in q])
            if t is not None:
                f[tint] = t

    pb = spec["site"]["parcel_bounds"]

    def blocked(x, y, h):
        if math.hypot(x - 8, y + 3) < r_min:
            return True
        if pb["x"][0] - 14 < x < pb["x"][1] + 14 and pb["y"][0] - 14 < y < pb["y"][1] + 14:
            return True
        for cx0, cy0, head, reach, half in cones:
            dx, dy = x - cx0, y - cy0
            if math.hypot(dx, dy) < reach:
                dang = (math.atan2(dx, dy) - head + math.pi) % (2 * math.pi) - math.pi
                if abs(dang) < half:
                    return True
        for a, b in sights:
            if _seg_dist((x, y), a, b) < (45 if h > 20 else 18):
                return True
        return False

    for i in range(-n_x, n_x + 1):                       # N-S streets
        add_box(bm_r, i * block_x, 0, -0.3, street, 2 * r_max, 0.08)
    for j in range(-n_y, n_y + 1):                       # E-W streets, Wilshire is j = 0
        add_box(bm_r, 0, yc + j * block_y, -0.29, 2 * r_max, 30.0 if j == 0 else street, 0.08)

    for i in range(-n_x, n_x):
        for j in range(-n_y, n_y):
            bx0, by0 = i * block_x + street / 2, yc + j * block_y + street / 2
            bw, bd = block_x - street, block_y - street
            if j == 0:
                by0 += wil_half - street / 2; bd -= wil_half - street / 2
            if j == -1:
                bd -= wil_half - street / 2
            cx, cy = bx0 + bw / 2, by0 + bd / 2
            d = math.hypot(cx, cy)
            if d > r_max:
                continue
            if d > r_mid:                                 # far ring: one mass per block
                if rnd.random() < 0.15:
                    continue
                h = rnd.uniform(5, 12) if rnd.random() > 0.05 else rnd.uniform(25, 70)
                add_box(bm, cx, cy, 0, bw * 0.9, bd * 0.85, h, rnd.random() if h < 14 else rnd.random() * 0.75)
                if rnd.random() < 0.6:
                    add_box(bm_t, cx, cy + bd * 0.47, 0, bw * 0.9, 5, 8)   # tree line
                continue
            on_wilshire = j in (-1, 0)
            if rnd.random() < 0.07 and not on_wilshire:   # parks / school fields / golf
                for _ in range(16):
                    x, y = cx + rnd.uniform(-bw / 2, bw / 2), cy + rnd.uniform(-bd / 2, bd / 2)
                    if not blocked(x, y, 10):
                        tree(x, y, rnd.uniform(8, 14), d)
                continue
            lots_x, lots_y = rnd.choice((3, 4, 5)), 2
            lw, ld = bw / lots_x, bd / lots_y
            for a in range(lots_x):
                for b in range(lots_y):
                    lx, ly = bx0 + (a + 0.5) * lw, by0 + (b + 0.5) * ld
                    roll = rnd.random()
                    if roll < 0.10:                       # surface parking lot
                        add_box(bm_r, lx, ly, -0.28, lw * 0.95, ld * 0.95, 0.1)
                        continue
                    if on_wilshire and roll > 0.93:
                        h = rnd.uniform(40, 110)          # Wilshire corridor towers (EXT-01/02/03)
                        sx, sy = min(lw * 0.9, rnd.uniform(18, 30)), min(ld * 0.9, rnd.uniform(16, 26))
                    elif roll > 0.95 or (on_wilshire and roll > 0.62):
                        h = rnd.uniform(14, 40)           # mid-rise apartments / offices
                        sx, sy = lw * 0.85, ld * 0.8
                    else:
                        h = rnd.uniform(4, 12)            # houses and 2-4 storey walk-ups
                        sx, sy = lw * rnd.uniform(0.55, 0.85), ld * rnd.uniform(0.5, 0.8)
                    if blocked(lx, ly, h):
                        h = min(h, 9.0)
                        if blocked(lx, ly, h):
                            continue
                    t = rnd.random() if h < 14 else rnd.random() * 0.75     # terracotta only on low roofs
                    add_box(bm, lx, ly, 0, sx, sy, h, t)
                    if h > 14:                            # rooftop plant / stair cores
                        add_box(bm, lx + rnd.uniform(-sx, sx) * 0.25, ly + rnd.uniform(-sy, sy) * 0.25, h,
                                sx * 0.3, sy * 0.3, rnd.uniform(1.5, 3.5), 0.5)
                    count += 1
                    if h < 12 and rnd.random() < 0.55:    # garden tree
                        tree(lx + sx / 2 + 2, ly + rnd.uniform(-ld, ld) * 0.3, rnd.uniform(6, 11), d)
            for k in range(int(bw / 15)):                 # street trees
                for yy in (by0 - 2.8, by0 + bd + 2.8):
                    x = bx0 + 7 + k * 15
                    if rnd.random() < 0.65 and not blocked(x, yy, 9):
                        tree(x, yy, rnd.uniform(7, 11), d, trunk=True)

    if street_pts:
        sc = bpy.context.scene
        sc["street_tree_points"] = json.dumps(street_pts)
        print(f"[background] {len(street_pts)} near trees left for the real street-tree model")
    objs = []
    for name, b, m in (("BG_city_blocks", bm, m_blocks), ("BG_city_trees", bm_t, m_trees),
                       ("BG_city_trunks", bm_tr, m_trunks), ("BG_city_roads", bm_r, m_roads)):
        me = bpy.data.meshes.new(name)
        b.to_mesh(me)
        b.free()
        me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        ob["level"] = "BACKGROUND"
        ob.hide_select = True
        col.objects.link(ob)
        objs.append(ob)
    print(f"[background] city carpet: {count} buildings, "
          f"{sum(len(o.data.polygons) for o in objs):,} faces")
    return objs


def _hdri_sun(img):
    """Brightest pixel of an equirectangular HDRI -> (compass azimuth deg, elevation deg)."""
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    y, x = np.unravel_index(int(np.argmax(lum)), lum.shape)        # Blender pixel rows start at the bottom
    u, v = (x + 0.5) / w, (y + 0.5) / h
    theta = (0.5 - u) * 2 * math.pi                                  # Blender equirect: u=0.5 looks along +X
    el = (v - 0.5) * 180.0
    az = (90.0 - math.degrees(theta)) % 360.0                        # compass: 0 = +Y north, clockwise
    return az, el, theta


def hook_hdri(world):
    """If blender/fetch_assets.py downloaded an HDRI into assets/hdri/:
       * a sky-only ("puresky") HDRI becomes the VISIBLE sky (real clouds), rotated so its sun sits at the
         scene's real sun azimuth; the Sun lamp takes the HDRI sun's elevation and is dimmed, since the HDRI
         already contains the sun's light
       * any other HDRI is used for LIGHTING ONLY; camera rays keep the physical sky (the HDRI's own ground and
         buildings would clash with the LA backdrop)."""
    files = sorted(glob.glob(os.path.join(HDRI_DIR, "*.hdr")) + glob.glob(os.path.join(HDRI_DIR, "*.exr")))
    if not files or world is None or not world.use_nodes:
        return None
    path = next((f for f in files if "puresky" in os.path.basename(f).lower()), files[0])
    visible = "puresky" in os.path.basename(path).lower()
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    out = nt.nodes.get("World Output")
    if bg is None or out is None:
        return None
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(path, check_existing=True)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg2 = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(env.outputs["Color"], bg2.inputs["Color"])
    sun = bpy.data.objects.get("Sun_GoldenHour")
    target_az = float(world.get("sun_azimuth", 250.0))
    try:
        h_az, h_el, h_theta = _hdri_sun(env.image)
        t_theta = math.radians(90.0 - target_az)
        mp.inputs["Rotation"].default_value[2] = h_theta - t_theta   # rotate the lookup so the sun lands on target
        world["hdri_sun_elevation"] = h_el
    except Exception as e:                                           # noqa: BLE001
        print(f"[background] could not locate the HDRI sun ({e}); HDRI left unrotated")
        h_el = None
    if visible:
        bg2.inputs["Strength"].default_value = 1.0
        nt.links.new(bg2.outputs[0], out.inputs["Surface"])
        if sun is not None:
            if h_el is not None and 1.0 < h_el < 40.0:
                el, az = math.radians(h_el), math.radians(target_az)
                to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
                sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
            sun.data.energy *= 0.35
    else:
        bg2.inputs["Strength"].default_value = 0.6
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg2.outputs[0], mix.inputs[1])          # not camera -> HDRI light
        nt.links.new(bg.outputs[0], mix.inputs[2])           # camera -> physical sky
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    world["hdri"] = os.path.basename(path)
    world["hdri_visible"] = visible
    print(f"[background] HDRI {'sky' if visible else 'lighting'}: {os.path.basename(path)}")
    return path


def build(city=True):
    col = get_collection("BACKGROUND")
    m_cyc = mat_cyclorama()
    m_ground = mat_basic("M_ground_far", "#B8A98E", 0.95, noise_hex="#8C8A63", noise_scale=0.004)
    m_trees = mat_basic("M_city_trees", "#4F5F36", 0.8, noise_hex="#6B7444", noise_scale=0.05)
    m_roads = mat_basic("M_city_roads", "#55524D", 0.9)
    cyc = build_cyclorama(col, m_cyc)
    gnd = build_ground(col, m_ground)
    objs = [cyc, gnd]
    if city:
        m_trunks = mat_basic("M_city_trunks", "#5E5040", 0.9)
        m_blocks = mat_city_blocks()
        for m in (m_blocks, m_trees, m_roads, m_trunks):
            add_haze(m)
        objs += build_city_carpet(col, m_blocks, m_trees, m_roads, m_trunks)
    add_haze(m_ground, near=400.0, far=4000.0, max_fac=0.9)
    hook_hdri(bpy.context.scene.world)
    # make sure the cameras can see 4.5 km
    for cam in bpy.data.cameras:
        cam.clip_end = max(cam.clip_end, R_CYCLO * 1.3)
    return objs


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build(city="--no-city" not in argv)
    if bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
