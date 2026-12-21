#!/usr/bin/env python3
"""Two-layer parallax made locally, without Flow edits (used when Flow's usage limit is reached).

images/<key>.jpg -> layers/<key>/L2_mid.png  (subject cut out with rembg)
                 -> layers/<key>/L0_sky.jpg  (same image, subject area inpainted with OpenCV)
If edits/<key>_green.jpg exists it is keyed for the subject instead of rembg.

usage: python3 tools/auto_layers.py episodes/03 key1 key2 ... [--model isnet-general-use]
The rembg model is kept inside the project (.cache/u2net).
"""
import argparse, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["U2NET_HOME"] = str(ROOT / ".cache" / "u2net")
sys.path.insert(0, str(ROOT / "tools"))
import config  # noqa: E402,F401  (keeps tempfiles inside the project)
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


def subject_mask(img, ep, key, session):
    g = ep / "edits" / f"{key}_green.jpg"
    if g.exists():
        a = np.asarray(Image.open(g).convert("RGB").resize(img.size, Image.LANCZOS)).astype(np.int16)
        r, gg, b = a[..., 0], a[..., 1], a[..., 2]
        green = (gg > 170) & (r < 110) & (b < 110)
        return (~green).astype(np.uint8) * 255
    from rembg import remove
    m = remove(img, session=session, only_mask=True, post_process_mask=True)
    return np.asarray(m.convert("L"))


def build(ep, key, session):
    img = Image.open(ep / "images" / f"{key}.jpg").convert("RGB")
    mask = subject_mask(img, ep, key, session)
    out = ep / "layers" / key
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.*"):
        f.unlink()
    rgba = img.copy()
    rgba.putalpha(Image.fromarray(mask))
    rgba.save(out / "L2_mid.png")
    # plate: inpaint a slightly grown subject area at half size, then paste back at full size
    src = np.asarray(img)[..., ::-1].copy()
    hard = (mask > 40).astype(np.uint8) * 255
    grow = cv2.dilate(hard, np.ones((41, 41), np.uint8))
    h, w = hard.shape
    small = cv2.resize(src, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    msmall = cv2.resize(grow, (w // 2, h // 2), interpolation=cv2.INTER_NEAREST)
    filled = cv2.inpaint(small, msmall, 9, cv2.INPAINT_TELEA)
    filled = cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)
    filled = cv2.GaussianBlur(filled, (0, 0), 3)
    a = cv2.GaussianBlur(grow, (0, 0), 6).astype(np.float32)[..., None] / 255.0
    plate = (src * (1 - a) + filled * a).astype(np.uint8)
    cv2.imwrite(str(out / "L0_sky.jpg"), plate, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cover = float((mask > 128).mean())
    print(f"{key} ok, subject covers {cover:.0%}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("keys", nargs="+")
    ap.add_argument("--model", default="isnet-general-use")
    a = ap.parse_args()
    from rembg import new_session
    session = new_session(a.model)
    for k in a.keys:
        build(Path(a.episode_dir), k, session)


if __name__ == "__main__":
    main()
