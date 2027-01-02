"""Cut the 3x3 festival sheet into rooms aligned with web/gemini/v1/room.jpg (cell 1 = the daytime original)."""
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage, signal
ROOT = Path(__file__).resolve().parent.parent
NAMES = [None, "night", "newyear", "cny", "valentine", "songkran", "halloween", "loykrathong", "christmas"]
sheet = Image.open(ROOT / "pixel_chars/gemini/src/rooms_grid.jpg").convert("RGB")
cw, ch = sheet.width // 3, sheet.height // 3
base = Image.open(ROOT / "web/gemini/v1/room.jpg").convert("RGB")
def edges(im):
    a = np.array(im.convert("L"), float)
    e = np.hypot(ndimage.sobel(a, 0), ndimage.sobel(a, 1))
    return e
# match on the furniture and floor only (walls get decorations)
BOX = (200, 330, 900, 800)
tpl = edges(base)[BOX[1]:BOX[3], BOX[0]:BOX[2]]
tpl -= tpl.mean()
for i, name in enumerate(NAMES):
    if not name:
        continue
    x, y = (i % 3) * cw, (i // 3) * ch
    cell = sheet.crop((x + 1, y + 1, x + cw - 1, y + ch - 1))
    best = None
    for k in np.arange(.90, 1.10, .005):
        up = cell.resize((round(1152 * k), round(864 * k)), Image.LANCZOS)
        e = edges(up)
        c = signal.fftconvolve(e - e.mean(), tpl[::-1, ::-1], mode="valid")
        n = np.sqrt(signal.fftconvolve((e - e.mean()) ** 2, np.ones_like(tpl), mode="valid") + 1e-6)
        s = c / n
        yy, xx = np.unravel_index(s.argmax(), s.shape)
        if best is None or s[yy, xx] > best[0]:
            best = (s[yy, xx], k, xx - BOX[0], yy - BOX[1], up)
    _, k, dx, dy, up = best
    a = np.pad(np.array(up), ((60, 60), (60, 60), (0, 0)), mode="edge")
    out = Image.fromarray(a[60 + dy:60 + dy + 864, 60 + dx:60 + dx + 1152])
    assert out.size == (1152, 864), (name, dx, dy)
    out.save(ROOT / "web/gemini/v1" / f"room_{name}.jpg", quality=86)
    print(name, round(float(k), 3), dx, dy)
