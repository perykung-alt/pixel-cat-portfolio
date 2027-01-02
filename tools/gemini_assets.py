"""Build the room game assets from the Gemini sheets in pixel_chars/gemini/src.
Writes web/gemini/v1/<breed>.png (atlas, one row per action) and the GEM_META line in PortfolioWidget.js.
Sheet layout: 2x2 blocks of 4x2 cats: A walk down-right / up-right, B sit / lick, C sleep / eat, D jump / happy."""
import json, re
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage, signal
ROOT = Path(__file__).resolve().parent.parent
BREEDS = ["orange", "siamese", "scottish", "british"]
QW, QH = 1152, 864
STILLS = json.loads(re.search(r"const GEM_STILLS = (\[.*?\]);", (ROOT / "PortfolioWidget.js").read_text()).group(1))

def rows_of(sheet):
    a = np.array(sheet).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    fg = ndimage.binary_opening(~((r > 170) & (b > 150) & (g < 100)))
    lab, _ = ndimage.label(ndimage.binary_dilation(fg, iterations=3))
    boxes = [(i, s) for i, s in enumerate(ndimage.find_objects(lab)) if (lab[s] == i + 1).sum() > 3000]
    assert len(boxes) == 8, len(boxes)
    boxes.sort(key=lambda t: t[1][0].start + t[1][0].stop)
    out = []
    for k in (0, 4):
        row = []
        for i, s in sorted(boxes[k:k + 4], key=lambda t: t[1][1].start):
            m = ndimage.binary_erosion((lab[s] == i + 1) & fg[s])
            ys, xs = np.where(m)
            sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
            m = m[sl]
            c = a[s][sl].copy()
            ring = m & ~ndimage.binary_erosion(m, iterations=3)  # remove the magenta fringe
            pink = ring & (c[..., 2] > c[..., 1] + 15)
            c[..., 2][pink] = c[..., 1][pink]
            c[..., 0][pink] = (c[..., 0][pink] * .8).astype(int)
            im = Image.fromarray(np.dstack([c, m * 255]).astype(np.uint8))
            row.append({"im": im, "x0": s[1].start + xs.min(), "y0": s[0].start + ys.min(), "y1": s[0].start + ys.max() + 1})
        out.append(row)
    return out

def scale(im, k):
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)

def gray(im):
    x = np.array(im.convert("L"), float)
    x[np.array(im)[..., 3] == 0] = 255
    return x

def walk(row, k=.6):  # lock the head so only legs and tail move
    w0, h0 = row[0]["im"].size
    t = gray(row[0]["im"])[:int(h0 * .5), int(w0 * .45):]
    tm = t - t.mean()
    out = []
    for f in row:
        g = np.pad(gray(f["im"]), 60, constant_values=255)
        c = signal.fftconvolve(g - g.mean(), tm[::-1, ::-1], mode="valid")
        e = signal.fftconvolve((g - g.mean()) ** 2, np.ones_like(tm), mode="valid")
        yy, xx = np.unravel_index(np.argmax(c / np.sqrt(e + 1e4)), c.shape)
        dx, dy = xx - 60 - int(w0 * .45), yy - 60
        out.append((scale(f["im"], k), -(w0 / 2 + dx) * k, -(h0 + dy) * k))
    return out

def right_aligned(row, k=.6):
    ref = round(row[0]["im"].width * k)
    return [(s, ref / 2 - s.width, -s.height) for s in (scale(f["im"], k) for f in row)]

def centred(row, k=.6):
    return [(s, -s.width / 2, -s.height) for s in (scale(f["im"], k) for f in row)]

def airborne(row, fwd, lift, k=.62):
    base = max(f["y1"] for f in row)
    out = []
    for c, f in enumerate(row):
        s = scale(f["im"], k)
        cx = (f["x0"] + f["im"].width / 2 - (c * 288 + 144)) * k
        air = (base - f["y1"]) * k * lift
        out.append((s, fwd[c] + cx * .4 - s.width / 2, -s.height - air))
    return out

meta = {}
for breed in BREEDS:
    src = Image.open(ROOT / "pixel_chars/gemini/src" / f"{breed}.jpg").convert("RGB")
    hw, hh = src.width // 2, src.height // 2
    A, B, C, D = [rows_of(src.crop((x * hw, y * hh, (x + 1) * hw, (y + 1) * hh)).resize((QW, QH), Image.LANCZOS))
                  for y in (0, 1) for x in (0, 1)]
    anims = {"se": walk(A[0]), "ne": walk(A[1]), "sit": right_aligned(B[0]), "lick": right_aligned(B[1]),
             "sleep": centred(C[0]), "eat": right_aligned(C[1]), "jump": airborne(D[0], [-14, -2, 12, 22], 1.6),
             "happy": airborne(D[1], [0, 0, 0, 0], 1.0)}
    rows = list(anims.values())
    W = max(sum(s.width + 2 for s, _, _ in r) for r in rows)
    H = sum(max(s.height for s, _, _ in r) + 2 for r in rows)
    atlas = Image.new("RGBA", (W, H))
    y = 0
    meta[breed] = {}
    for name, r in anims.items():
        x = 0
        meta[breed][name] = []
        for s, ox, oy in r:
            atlas.paste(s, (x, y))
            meta[breed][name].append([x, y, s.width, s.height, round(ox), round(oy)])
            x += s.width + 2
        y += max(s.height for s, _, _ in r) + 2
    for name, r in anims.items():  # one file per pose the widget can show
        for i, (s, _, _) in enumerate(r):
            key = f"{name}_{i}"
            if key in STILLS:
                s.quantize(255, method=Image.FASTOCTREE, dither=Image.NONE).save(ROOT / "web/gemini/v1" / f"{breed}_{key}.png", optimize=True)
    atlas.quantize(255, method=Image.FASTOCTREE, dither=Image.NONE).save(ROOT / "web/gemini/v1" / f"{breed}.png", optimize=True)

p = ROOT / "PortfolioWidget.js"
code, n = re.subn(r"^const GEM_META = .*;$", lambda m: "const GEM_META = " + json.dumps(meta, separators=(",", ":")) + ";",
                  p.read_text(), flags=re.M)
assert n == 1
p.write_text(code)
print("ok")
