"""Cut the two 2x2 festival sheets into rooms aligned with web/gemini/v1/room.jpg."""
from pathlib import Path
from PIL import Image
import numpy as np
import cv2
ROOT = Path(__file__).resolve().parent.parent
SHEETS = {"rooms_a.jpg": ["night", "newyear", "cny", "valentine"], "rooms_b.jpg": ["songkran", "halloween", "loykrathong", "christmas"]}
base = Image.open(ROOT / "web/gemini/v1/room.jpg").convert("RGB")
CELLS = []
for file, names in SHEETS.items():
    sheet = Image.open(ROOT / "pixel_chars/gemini/src" / file).convert("RGB")
    cw, ch = sheet.width // 2, sheet.height // 2
    for i, name in enumerate(names):
        x, y = (i % 2) * cw, (i // 2) * ch
        CELLS.append((name, sheet.crop((x + 1, y + 1, x + cw - 1, y + ch - 1))))
ROOM = np.int32([(145, 272), (577, 61), (1008, 272), (1008, 606), (577, 817), (145, 606)])  # outline in room.jpg
day = np.array(base).astype(float)
sift = cv2.SIFT_create(nfeatures=6000)
kb, db = sift.detectAndCompute(np.array(base.convert("L")), None)
for name, cell in CELLS:
    up = cell.resize((1152, 864), Image.LANCZOS)
    kc, dc = sift.detectAndCompute(np.array(up.convert("L")), None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(dc, db, k=2) if m.distance < .8 * n.distance]
    src = np.float32([kc[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    _, inl = cv2.estimateAffine2D(src, dst, ransacReprojThreshold=4, maxIters=20000, confidence=.999)
    inl = inl.ravel().astype(bool)
    # Gemini keeps the angle but stretches a little: fit x and y scale separately, no rotation
    sx, tx = np.polyfit(src[inl, 0], dst[inl, 0], 1)
    sy, ty = np.polyfit(src[inl, 1], dst[inl, 1], 1)
    M = np.float32([[sx, 0, tx], [0, sy, ty]])
    a = np.array(up)
    warped = cv2.warpAffine(a, M, (1152, 864), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE).astype(float)
    # area the cell really covers (Gemini clips the floor tip and the sky margin)
    x0, x1 = int(np.ceil(tx)) + 3, int(sx * 1152 + tx) - 3
    y0, y1 = int(np.ceil(ty)) + 3, min(863, int(sy * 864 + ty) - 3)
    cover = np.zeros((864, 1152), np.float32)
    cover[y0:y1, x0:x1] = 1
    cover = cv2.GaussianBlur(cover, (0, 0), 3)
    cover[(cover > 0) & (np.pad(np.ones((y1 - y0, x1 - x0)), ((y0, 864 - y1), (x0, 1152 - x1))) == 0)] = 0
    inside = np.zeros((864, 1152), np.uint8)
    cv2.fillPoly(inside, [ROOM], 1)
    # sky: extend the gradient found at the left edge of the cell
    sky = np.repeat(warped[np.clip(np.arange(864), y0, y1 - 1), x0 + 4][:, None, :], 1152, axis=1)
    # missing floor: the daytime room, tinted like this scene
    band = (inside == 1) & (cover > .99)
    band[:y1 - 90] = False
    gain = np.median(warped[band], axis=0) / np.median(day[band], axis=0)
    fill = np.where(inside[..., None] == 1, day * gain, sky)
    out = warped * cover[..., None] + fill * (1 - cover[..., None])
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(ROOT / "web/gemini/v1" / f"room_{name}.jpg", quality=90)
    print(name, int(inl.sum()), round(float(sx), 3), round(float(sy), 3), round(float(tx)), round(float(ty)))
