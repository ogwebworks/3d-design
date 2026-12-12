"""
make_cyclorama.py - builds the 360-degree LA horizon backdrop from the reference images themselves.

Crops the distant skyline bands (the AI tower is excluded) from:
  EXT-02  Santa Monica Mountains + Westside towers  -> north arc
  EXT-09  Downtown LA skyline                       -> east arc
  EXT-03  Pacific Ocean horizon + coastal towers    -> west / south-west arc
and places them at their compass bearings on an equirectangular strip (8192 x 600, 22.76 px per degree,
horizon on row 478). Edges are feathered, the photo sky is keyed out (made transparent) so Blender's physical sky
shows through, and a warm haze band fills the gaps.

Output: assets/backdrop/la_cyclorama.png (used by blender/build_background.py)
Run:    python tools/make_cyclorama.py          (needs Pillow + NumPy: pip install pillow numpy)
"""
import os
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "reference_images", "exterior")
OUT = os.path.join(ROOT, "assets", "backdrop", "la_cyclorama.png")
W, H, HORIZON = 8192, 600, 478
PX_PER_DEG = W / 360.0
HAZE = (214, 196, 176)

# (image, crop box, source horizon row inside the crop box image coords, degrees per source px,
#  [(bearing_deg_centre, mirror)])
SOURCES = [
    # north arc: mountains tiled with overlap (spacing < piece width 21 deg), alternately mirrored
    ("EXT-02.jpg", (880, 92, 1344, 214), 200, 0.046,
     [(294, False), (311, True), (328, False), (345, True), (2, False), (19, True), (36, False), (53, True),
      (68, False)]),
    ("EXT-02.jpg", (140, 100, 470, 214), 200, 0.046, [(320, False), (27, True)]),
    ("EXT-09.jpg", (0, 210, 555, 372), 352, 0.018, [(98, False), (83, True)]),
    ("EXT-03.jpg", (0, 128, 530, 214), 172, 0.046, [(262, False), (240, True), (283, False)]),
    ("EXT-03.jpg", (885, 120, 1344, 260), 205, 0.046, [(212, False), (128, True), (160, False)]),
]


def feather(im, edge=40, key_thresh=22.0, key_soft=18.0):
    """Alpha = sky key x edge feather.
    Sky key: each column's sky colour is taken from the top rows of the crop; going down the column, pixels
    that differ from it (mountains, towers, trees) become opaque, and once a column turns opaque it stays
    opaque below (cumulative max), so the photo sky is cut away and Blender's physical sky shows instead.
    This avoids the photo-sky / render-sky colour mismatch around the skyline."""
    a = np.asarray(im.convert("RGB"), dtype=np.float32)
    h, w, _ = a.shape
    sky = a[:4].mean(axis=0, keepdims=True)                          # (1, w, 3)
    # allow the sky to brighten towards the horizon: compare against a per-row blend of sky -> haze
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    sky_grad = sky * (1 - 0.35 * t) + np.array(HAZE, np.float32) * (0.35 * t)
    dist = np.minimum(np.linalg.norm(a - sky, axis=2), np.linalg.norm(a - sky_grad, axis=2))
    key = np.clip((dist - key_thresh) / key_soft, 0, 1)
    key = np.maximum.accumulate(key, axis=0)                          # opaque below the first hit
    key = np.asarray(Image.fromarray((key * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)),
                     np.float32) / 255.0
    x = np.arange(w, dtype=np.float32)
    ex = np.clip(np.minimum(x / edge, (w - 1 - x) / edge), 0, 1)[None, :] ** 1.2
    alpha = (key * ex * 255).astype(np.uint8)
    out = im.convert("RGB")
    out.putalpha(Image.fromarray(alpha))
    return out


def main():
    pano = Image.new("RGBA", (W, H), HAZE + (0,))
    # haze band (opaque below horizon, fading above)
    band = Image.new("RGBA", (W, H), HAZE + (0,))
    bp = band.load()
    for y in range(H):
        if y >= HORIZON:
            alpha = 255
        elif y >= HORIZON - 40:
            alpha = int(255 * ((y - (HORIZON - 40)) / 40.0) ** 2)
        else:
            alpha = 0
        for x in range(0, W):
            bp[x, y] = HAZE + (alpha,)
    pano = Image.alpha_composite(pano, band)
    for fname, box, src_h, deg_px, placements in SOURCES:
        src = Image.open(os.path.join(REF, fname)).convert("RGB").crop(box)
        scale = deg_px * PX_PER_DEG
        tw, th = max(1, int(src.width * scale)), max(1, int(src.height * scale))
        piece = src.resize((tw, th), Image.LANCZOS)
        horizon_in_piece = (src_h - box[1]) * scale
        for bearing, mirror in placements:
            p = piece.transpose(Image.FLIP_LEFT_RIGHT) if mirror else piece.copy()
            p = feather(p.convert("RGBA"))
            x = int(bearing * PX_PER_DEG - tw / 2) % W
            y = int(HORIZON - horizon_in_piece)
            for dx in (x, x - W):                      # wrap around 360
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                layer.paste(p, (dx, y), p)
                pano = Image.alpha_composite(pano, layer)
    pano = pano.filter(ImageFilter.GaussianBlur(0.6))   # distance softness
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pano.save(OUT)
    print("wrote", OUT, pano.size)


if __name__ == "__main__":
    main()
