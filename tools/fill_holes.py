#!/usr/bin/env python3
"""Fill the gap behind each parallax layer so camera moves never open a bright seam.

For every non-sky layer, the band around all NEARER layers (where this layer is
transparent) is painted with the original image's pixels. Result goes to
layers/<key>/filled/. Usage: python3 tools/fill_holes.py episodes/01 [key ...]
"""
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter

ORDER = ["L1_far", "L2_mid", "L3_front"]  # far -> near


def dilate(mask, px):
    return mask.filter(ImageFilter.GaussianBlur(px * 0.55)).point(lambda v: 255 if v > 6 else 0)


def process(ep, key, band=56):
    d = ep / "layers" / key
    orig = Image.open(ep / "images" / f"{key}.jpg").convert("RGBA")
    layers = {n: Image.open(d / f"{n}.png").convert("RGBA") for n in ORDER if (d / f"{n}.png").exists()}
    out = d / "filled"
    out.mkdir(exist_ok=True)
    names = [n for n in ORDER if n in layers]
    for idx, n in enumerate(names):
        im = layers[n]
        if orig.size != im.size:
            o = orig.resize(im.size)
        else:
            o = orig
        nearer = None
        for m in names[idx + 1:]:
            a = layers[m].getchannel("A").point(lambda v: 255 if v > 24 else 0)
            nearer = a if nearer is None else ImageChops.lighter(nearer, a)
        if nearer is None:
            im.save(out / f"{n}.png")
            continue
        zone = dilate(nearer, band)
        own = im.getchannel("A")
        need = ImageChops.multiply(zone, ImageChops.invert(own))      # inside band, where this layer is empty
        plate = o.copy()
        plate.putalpha(need.filter(ImageFilter.GaussianBlur(2)))
        Image.alpha_composite(plate, im).save(out / f"{n}.png")
    (out / "L0_sky.jpg").write_bytes((d / "L0_sky.jpg").read_bytes())
    print("filled", key, names)


if __name__ == "__main__":
    ep = Path(sys.argv[1]).resolve()
    keys = sys.argv[2:] or sorted(p.name for p in (ep / "layers").iterdir()
                                   if p.is_dir() and (p / "L0_sky.jpg").exists())
    for k in keys:
        process(ep, k)
