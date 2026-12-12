"""
veg_lib.py - low-poly procedural vegetation, written straight into bmesh objects (no add-ons, no downloads).

  palm()        Washingtonia robusta (Mexican fan palm) - the Wilshire street palm in EXT-01/02/03
  olive()       multi-stem olive in a planter - forecourt, L3 deck, terraces (EXT-01/07, AMN-07)
  broadleaf()   generic LA street / garden tree (ficus, jacaranda, sycamore massing) for the city carpet

Each function takes target bmeshes and adds geometry in world coordinates. Polycounts are kept low
(palm ~ 1,700 faces, olive ~ 500, broadleaf 20-160) so thousands can be merged into one object.
If you download real assets (Poly Haven / Fab / Quixel palms, see docs/04_ASSET_LIBRARY.md), the objects
named *PROXY* / *palm* / *olive* can be swapped with a collection instance - names are kept for that.
"""
import bmesh
import math
import random
from mathutils import Vector


def _ring(bm, center, radius, segs, phase=0.0):
    return [bm.verts.new((center[0] + radius * math.cos(phase + 2 * math.pi * i / segs),
                          center[1] + radius * math.sin(phase + 2 * math.pi * i / segs), center[2]))
            for i in range(segs)]


def _bridge(bm, a, b):
    n = len(a)
    for i in range(n):
        try:
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        except ValueError:
            pass


def tube(bm, pts, radii, segs=8):
    """Lofted tube through points (list of Vectors) with per-point radius; capped at the top."""
    rings = [_ring(bm, p, r, segs) for p, r in zip(pts, radii)]
    for a, b in zip(rings, rings[1:]):
        _bridge(bm, a, b)
    try:
        bm.faces.new(rings[-1])
    except ValueError:
        pass
    return rings


_ICO = {}


def _ico_template(subdiv):
    """Unit icosphere (vertex coords + face index lists), built once per subdivision level. Creating spheres
    with bmesh.ops directly inside a big bmesh gets slower as the mesh grows, so we copy a template instead."""
    if subdiv not in _ICO:
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
        tmp.verts.index_update()
        _ICO[subdiv] = ([v.co.copy() for v in tmp.verts], [[v.index for v in f.verts] for f in tmp.faces])
        tmp.free()
    return _ICO[subdiv]


def lumpy_sphere(bm, center, radius, squash=0.8, subdiv=2, rough=0.22, rnd=None):
    rnd = rnd or random.Random(0)
    coords, faces = _ico_template(subdiv)
    cx, cy, cz = center
    vs = []
    for co in coords:
        k = radius * (1.0 + rnd.uniform(-rough, rough))
        vs.append(bm.verts.new((cx + co.x * k, cy + co.y * k, cz + co.z * k * squash)))
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return vs


def palm(bm_trunk, bm_crown, x, y, z, height, rnd, fronds=18, bm_skirt=None):
    """Washingtonia: slender slightly-leaning trunk, brown 'skirt' of dead fronds, drooping fan crown."""
    lean = Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0))
    pts, radii = [], []
    for k in range(7):
        t = k / 6
        pts.append(Vector((x, y, z + t * height)) + lean * (t * t))
        radii.append(0.30 - 0.12 * t)
    tube(bm_trunk, pts, radii, segs=7)
    top = pts[-1]
    # skirt (thatch of dead fronds) - an inverted cone under the crown
    sk = bm_skirt or bm_trunk
    r0 = _ring(sk, top + Vector((0, 0, -2.4)), radii[-1] + 0.02, 9)      # tight thatch hugging the trunk
    r1 = _ring(sk, top + Vector((0, 0, -1.0)), radii[-1] + 0.22, 9)
    r2 = _ring(sk, top + Vector((0, 0, -0.05)), radii[-1] + 0.30, 9)
    _bridge(sk, r0, r1)
    _bridge(sk, r1, r2)
    # fronds: a petiole arcing out from the crown, ending in a palmate FAN of ~22 narrow leaflets that radiate
    # in a half-disc and droop at the tips (Washingtonia robusta), plus a few hanging dead fronds
    for i in range(fronds):
        az = 2 * math.pi * i / fronds + rnd.uniform(-0.15, 0.15)
        up = rnd.uniform(-0.15, 0.85)
        L = rnd.uniform(1.3, 1.7)                                   # petiole length
        d = Vector((math.cos(az), math.sin(az), 0))
        side = Vector((-math.sin(az), math.cos(az), 0))
        prev = None
        n = 4
        for k in range(n + 1):                                      # petiole strip
            t = k / n
            p = top + d * (L * t) + Vector((0, 0, L * (up * t - 0.35 * t * t)))
            w = 0.035
            a = bm_crown.verts.new(p - side * w)
            b = bm_crown.verts.new(p + side * w)
            if prev:
                bm_crown.faces.new((prev[0], prev[1], b, a))
            prev = (a, b)
        hub = top + d * L + Vector((0, 0, L * (up - 0.35)))
        tangent = (d + Vector((0, 0, up - 0.7))).normalized()        # direction of the petiole at its end
        fan_up = side.cross(tangent).normalized()
        if fan_up.z < 0:
            fan_up = -fan_up
        leaflets = 22
        for j in range(leaflets):
            ang = math.radians(-85 + 170 * j / (leaflets - 1)) + rnd.uniform(-0.04, 0.04)
            ray = (tangent * math.cos(ang) + side * math.sin(ang)).normalized()
            ll = rnd.uniform(0.75, 0.95) * (1.0 - 0.25 * abs(math.sin(ang)))
            pv = None
            for k in range(4):
                t = k / 3
                droop = 0.55 * t * t * ll
                p = hub + ray * (ll * t) - Vector((0, 0, droop)) + fan_up * 0.03 * math.sin(ang * 3)
                w = 0.045 * (1.0 - 0.8 * t) + 0.004
                perp = ray.cross(fan_up).normalized() * w
                a = bm_crown.verts.new(p - perp)
                b = bm_crown.verts.new(p + perp)
                if pv:
                    bm_crown.faces.new((pv[0], pv[1], b, a))
                pv = (a, b)


def olive(bm_trunk, bm_crown, x, y, z, height, rnd, spread=1.0):
    """Multi-stem olive: 3 leaning stems + 5-7 lumpy silver-green clumps."""
    stems = rnd.choice((2, 3, 3))
    crown_z = z + height * 0.62
    for s in range(stems):
        a = 2 * math.pi * s / stems + rnd.uniform(-0.4, 0.4)
        off = Vector((math.cos(a), math.sin(a), 0)) * 0.55 * spread
        p0 = Vector((x, y, z))
        pts = [p0, p0 + off * 0.35 + Vector((0, 0, height * 0.3)), p0 + off + Vector((0, 0, height * 0.6))]
        tube(bm_trunk, pts, [0.11, 0.08, 0.05], segs=5)
    for k in range(rnd.randint(5, 7)):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.3, 0.9) * spread
        c = (x + math.cos(a) * r, y + math.sin(a) * r, crown_z + rnd.uniform(0.1, 0.7) * height * 0.35)
        lumpy_sphere(bm_crown, c, rnd.uniform(0.55, 0.85) * spread * height / 3.0, 0.75, 1, 0.25, rnd)


def broadleaf(bm_crown, x, y, z, height, rnd, bm_trunk=None, detail=1):
    """Generic street tree massing: short trunk (optional) + 1-3 lumpy blobs."""
    r = height * rnd.uniform(0.28, 0.36)
    if bm_trunk is not None:
        tube(bm_trunk, [Vector((x, y, z)), Vector((x, y, z + height * 0.45))], [0.18, 0.12], segs=5)
    for k in range(rnd.choice((1, 2, 2, 3))):
        c = (x + rnd.uniform(-r, r) * 0.5, y + rnd.uniform(-r, r) * 0.5, z + height - r * rnd.uniform(0.7, 1.1))
        lumpy_sphere(bm_crown, c, r * rnd.uniform(0.75, 1.0), 0.8, detail, 0.18, rnd)
