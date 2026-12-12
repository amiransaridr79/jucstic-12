#!/usr/bin/env python3
"""Turn a layered still into a moving shot: 2.5D parallax, dust particles,
sun glow, film grain and vignette. No video model is used.

Usage: python3 tools/parallax.py SHOT.json [--out OUT.mp4] [--preview]

SHOT.json (paths relative to the json file):
{
  "duration": 6, "fps": 30, "size": [1080, 1920],
  "focal": [0.5, 0.54],              # point the camera pushes toward (0-1)
  "base_zoom": 1.04,                 # start zoom of every layer (crop margin)
  "push": 0.05,                      # extra zoom of a depth-1.0 layer by the end
  "drift": [0.0, -0.01],             # extra shift of a depth-1.0 layer by the end
  "layers": [                        # back to front
    {"file": "L0_sky.jpg", "depth": 0.1},
    {"file": "L1_valley.png", "depth": 0.35, "fill_from": "../historical.jpg", "fill_below": 0.26},
    ...
  ],
  "sun": {"pos": [0.73, 0.39], "layer": 0, "radius": 0.55, "color": [255, 196, 120],
          "alpha": [0.18, 0.42]},    # glow strength at start and end
  "dust": {"count": 140, "color": [255, 222, 175], "speed": [0.012, -0.006]},
  "grade": "noise=alls=7:allf=t+u,vignette=PI/4.5"
}
"""
import argparse, json, math, random, subprocess, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import fx as FX


def ease(t):  # smooth start and stop
    return t * t * (3 - 2 * t)


def load_layer(spec, base):
    im = Image.open(base / spec["file"]).convert("RGBA")
    if "fill_from" in spec:
        # Fill gaps no layer covers with the flat original, so camera moves never
        # open holes onto the sky. Only below the horizon line `fill_below`.
        orig = Image.open(base / spec["fill_from"]).convert("RGBA").resize(im.size)
        y0 = int(spec.get("fill_below", 0) * im.height)
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rectangle((0, y0, im.width, im.height), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(25))
        plate = orig.copy()
        plate.putalpha(mask)
        im = Image.alpha_composite(plate, im)
    return im


def view_box(W, H, s, focal, shift):
    """Source rectangle seen at zoom s, pushing toward `focal`, shifted by `shift`.
    Kept inside the image so a move never shows an empty edge."""
    fx, fy = focal[0] * W, focal[1] * H
    w, h = W / s, H / s
    x0 = fx * (1 - 1 / s) + shift[0] * W
    y0 = fy * (1 - 1 / s) + shift[1] * H
    if s >= 1:
        x0 = min(max(x0, 0), W - w)
        y0 = min(max(y0, 0), H - h)
    return (x0, y0, x0 + w, y0 + h)


def dot_sprite(r, color, blur):
    pad = int(r * 2 + blur * 3) + 2
    im = Image.new("RGBA", (pad * 2, pad * 2), tuple(color) + (0,))
    ImageDraw.Draw(im).ellipse((pad - r, pad - r, pad + r, pad + r), fill=tuple(color) + (255,))
    return im.filter(ImageFilter.GaussianBlur(blur))


def glow_sprite(radius, color):
    n = 256
    g = Image.radial_gradient("L").resize((n, n))  # 0 centre -> 255 edge
    a = g.point(lambda v: int(255 * max(0.0, 1 - v / 255) ** 2.2))
    im = Image.new("RGBA", (n, n), tuple(color) + (0,))
    im.putalpha(a)
    return im.resize((radius * 2, radius * 2), Image.BILINEAR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shot")
    ap.add_argument("--out")
    ap.add_argument("--preview", action="store_true", help="half size, 12 fps")
    a = ap.parse_args()

    shot_path = Path(a.shot).resolve()
    base = shot_path.parent
    S = json.loads(shot_path.read_text(encoding="utf-8"))
    OW, OH = S.get("size", [1080, 1920])
    fps = S.get("fps", 30)
    if a.preview:
        OW, OH, fps = OW // 2, OH // 2, 12
    n = int(S["duration"] * fps)
    out = Path(a.out) if a.out else shot_path.with_suffix(".mp4")

    layers = [(load_layer(l, base), l.get("depth", 0.5)) for l in S["layers"]]
    W, H = layers[0][0].size
    focal, z0 = S.get("focal", [0.5, 0.5]), S.get("base_zoom", 1.04)
    push, drift = S.get("push", 0.05), S.get("drift", [0, 0])

    rnd = random.Random(7)
    dust = S.get("dust")
    parts = []
    if dust:
        sprites = {}
        for _ in range(dust.get("count", 120)):
            near = rnd.random() < 0.15  # a few big out-of-focus specks close to camera
            r = rnd.uniform(5, 11) if near else rnd.uniform(1.2, 3.2)
            blur = r * (0.9 if near else 0.45)
            key = (round(r), round(blur))
            if key not in sprites:
                sprites[key] = dot_sprite(key[0] * OW / 1080, dust["color"], key[1] * OW / 1080 + 0.3)
            parts.append(dict(spr=sprites[key], x=rnd.random(), y=rnd.uniform(0.15, 1.0),
                              a=rnd.uniform(0.4, 0.95) * (0.6 if near else 1),
                              sp=rnd.uniform(0.5, 1.6) * (2.2 if near else 1),
                              ph=rnd.uniform(0, 6.28), wob=rnd.uniform(0.002, 0.008)))
    sun = S.get("sun")
    glow = glow_sprite(int(sun["radius"] * OW), sun["color"]) if sun else None

    ff = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
          "-s", f"{OW}x{OH}", "-r", str(fps), "-i", "-",
          "-vf", S.get("grade", "noise=alls=7:allf=t+u,vignette=PI/4.5"),
          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(out)]
    proc = subprocess.Popen(ff, stdin=subprocess.PIPE)

    # "range": the part [a, b] of one longer camera move that this clip shows, so clips
    # cut from the same move join without a jump; "t_offset": seconds into that move (dust)
    ra, rb = S.get("range", [0.0, 1.0])
    t_off = S.get("t_offset", 0.0)
    fxs = S.get("fx", {})
    els = FX.Elements(fxs, OW, OH)
    clip_len = n / fps
    for i in range(n):
        t = i / max(1, n - 1)
        e = ease(ra + (rb - ra) * (i / n))
        frame = Image.new("RGBA", (OW, OH), (0, 0, 0, 255))
        boxes = []
        sec_all = t_off + i / fps
        for li, (im, d) in enumerate(layers):
            dz, dx, dy, foc = FX.layer_motion(fxs, d, e, sec_all, i / fps, clip_len)
            s = max(1.0, z0 + push * d * e + dz)
            box = view_box(W, H, s, foc or focal, (drift[0] * d * e + dx, drift[1] * d * e + dy))
            boxes.append(box)
            lay = im.transform((OW, OH), Image.EXTENT, box, Image.BILINEAR)
            lay = els.sway(lay, sec_all, li)
            br = FX.focus_blur(fxs, d, e)
            if br > 0.3:
                small = lay.resize((OW // 4, OH // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(br / 4))
                lay = small.resize((OW, OH), Image.BILINEAR)
            frame.alpha_composite(lay)
            if li == 0:
                els.after_back(frame, sec_all)
            if glow and not sun.get("screen") and len(boxes) - 1 == sun.get("layer", 0):
                bx = boxes[-1]
                sx = (sun["pos"][0] * W - bx[0]) / (bx[2] - bx[0]) * OW
                sy = (sun["pos"][1] * H - bx[1]) / (bx[3] - bx[1]) * OH
                lo, hi = sun.get("alpha", [0.2, 0.4])
                k = lo + (hi - lo) * e + 0.03 * math.sin(t * 9)
                g = glow.copy()
                g.putalpha(g.getchannel("A").point(lambda v: int(v * k)))
                frame.alpha_composite(g, (int(sx - g.width / 2), int(sy - g.height / 2)))
        if glow and sun.get("screen"):
            # glow drawn over every layer, at a fixed spot of the frame
            lo, hi = sun.get("alpha", [0.2, 0.4])
            k = lo + (hi - lo) * e + 0.03 * math.sin(t * 9)
            g = glow.copy()
            g.putalpha(g.getchannel("A").point(lambda v: int(v * k)))
            frame.alpha_composite(g, (int(sun["pos"][0] * OW - g.width / 2), int(sun["pos"][1] * OH - g.height / 2)))
        els.front(frame, sec_all, e, boxes, W, H)
        if dust:
            vx, vy = dust.get("speed", [0.01, -0.005])
            sec = t_off + i / fps
            for p in parts:
                x = (p["x"] + vx * p["sp"] * sec + p["wob"] * math.sin(sec * 0.9 + p["ph"])) % 1.0
                y = (p["y"] + vy * p["sp"] * sec + p["wob"] * math.cos(sec * 0.7 + p["ph"])) % 1.0
                flicker = 0.75 + 0.25 * math.sin(sec * 2.3 + p["ph"] * 3)
                spr = p["spr"]
                al = spr.getchannel("A").point(lambda v, k=p["a"] * flicker: int(v * k))
                s2 = spr.copy(); s2.putalpha(al)
                frame.alpha_composite(s2, (int(x * OW - spr.width / 2), int(y * OH - spr.height / 2)))
        proc.stdin.write(frame.convert("RGB").tobytes())
        if i % 30 == 0:
            print(f"frame {i}/{n}", file=sys.stderr, flush=True)
    proc.stdin.close()
    proc.wait()
    print(out)


if __name__ == "__main__":
    main()
