"""Rebuild the character sprites from the Gemini art tiles in assets/chars.
Each image was captured as two 1470x779 screenshot tiles (t0 = top, t1 = scrolled 245 px).
Stitch: t0 rows 0-778 + t1 rows 534-778 -> 1024x1024. Then key out the flat background:
flood from the top and side borders over pixels close to the background colour, keep the
largest solid silhouette (drops Gemini's corner sparkle and stray specks).
python3 tools/prep_sprites.py [assets/chars] [render/sprites]"""
import glob, os, sys
import numpy as np, cv2
from PIL import Image
src = sys.argv[1] if len(sys.argv) > 1 else "assets/chars"
dst = sys.argv[2] if len(sys.argv) > 2 else "render/sprites"
os.makedirs(dst, exist_ok=True)

def _load(path):
    """Load a tile and undo any screenshot scaling: the image is drawn 1:1 at the top-left with black to its right."""
    im = Image.open(path).convert("RGB"); a = np.asarray(im)
    dark = (a.max(2) < 24).mean(0)
    w = next((x for x in range(800, a.shape[1]) if dark[x] > 0.97), 1024)
    if abs(w - 1024) > 1:
        im = im.resize((round(a.shape[1] * 1024 / w), round(a.shape[0] * 1024 / w)), Image.LANCZOS); a = np.asarray(im)
    return a[:, :1024]


def stitch(t0, t1):
    a = _load(t0); b = _load(t1); h = min(a.shape[0], b.shape[0])
    # t1 was captured scrolled by ~245 px: find the exact shift from the overlap
    ga = a.mean(2); gb = b.mean(2)
    d = min(range(235, 256), key=lambda d: np.abs(ga[d:h - 20] - gb[:h - 20 - d]).mean())
    top = a[:h]; need = 1024 - h
    out = np.concatenate([top, b[h - d:h - d + need]]) if need > 0 else top[:1024]
    return out[:1024]

def key(img, tol=16):
    h, w, _ = img.shape
    border = np.concatenate([img[0], img[:, 0], img[:, -1]])
    bg = np.median(border, 0)
    near = (np.abs(img.astype(int) - bg).max(2) < tol).astype(np.uint8)
    # flood the background from top and side borders
    lab_n, lab = cv2.connectedComponents(near, connectivity=4)
    edge = set(np.unique(lab[0])) | set(np.unique(lab[:, 0])) | set(np.unique(lab[:, -1]))
    back = np.isin(lab, [l for l in edge if l != 0]) & (near > 0)
    fg = (~back).astype(np.uint8)
    n, cc, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if n > 1:
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])); fg = (cc == big).astype(np.uint8)
    # fill holes inside the silhouette that are not connected to the outside
    inv = 1 - fg; n2, c2 = cv2.connectedComponents(inv, connectivity=4)
    outside = set(np.unique(c2[0])) | set(np.unique(c2[:, 0])) | set(np.unique(c2[:, -1])) | set(np.unique(c2[-1]))
    holes = (inv > 0) & ~np.isin(c2, list(outside))
    holes &= ~back  # keep real see-through gaps that are background colour
    fg = np.maximum(fg, holes.astype(np.uint8))
    alpha = cv2.GaussianBlur(fg.astype(np.float32) * 255, (3, 3), 0)
    return np.dstack([img, alpha.astype(np.uint8)])

done = 0
for t0 in sorted(glob.glob(os.path.join(src, "*_t0.jpg"))):
    name = os.path.basename(t0)[:-7]; t1 = t0[:-6] + "t1.jpg"
    if not os.path.exists(t1): continue
    out = os.path.join(dst, name + ".png")
    if os.path.exists(out) and os.path.getmtime(out) > max(os.path.getmtime(t0), os.path.getmtime(t1)): continue
    Image.fromarray(key(stitch(t0, t1))).save(out); done += 1
for p in sorted(glob.glob(os.path.join(src, "bg_*.jpg"))):  # background plates (single image, any size)
    out = os.path.join(dst, "..", "bg", os.path.basename(p)); os.makedirs(os.path.dirname(out), exist_ok=True)
    if not os.path.exists(out): Image.open(p).save(out)
print("sprites ready:", done, "rebuilt")
