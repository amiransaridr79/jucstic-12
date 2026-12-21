"""Per-shot motion effects for parallax.py (all made from the still layers; no video model).

A shot.json may carry "fx": {name: params}. Positions are fractions (0-1) of the source
image and follow the camera through the box of the layer they sit on ("layer", default
the front layer). Time `sec` is seconds since the start of the whole camera move, so an
effect continues across the clips cut from one move.

Camera:   vertigo, orbit, focus, handheld, exit, enter
Elements: flicker, sand, rays, fog, flow, sway
"""
import math, random
from PIL import Image, ImageDraw, ImageFilter


# ---------------------------------------------------------------- camera

def layer_motion(fx, d, e, sec, clip_t, clip_len):
    """Extra zoom and shift of a layer of depth d. Returns (dzoom, dx, dy, focal_override)."""
    dz = dx = dy = 0.0
    foc = None
    if "vertigo" in fx:            # near layers come closer while far layers fall back
        v = fx["vertigo"].get("amount", 0.16)
        dz -= v * (1 - d) * e
    if "orbit" in fx:              # layers slide against each other: the camera circles the subject
        o = fx["orbit"].get("amount", 0.05)
        dx += o * (d - 0.5) * (2 * e - 1)
    if "handheld" in fx:
        a = fx["handheld"].get("amp", 0.0035)
        dx += a * (math.sin(sec * 1.3) + 0.5 * math.sin(sec * 3.1 + 1.0))
        dy += a * (math.sin(sec * 1.7 + 2.0) + 0.5 * math.sin(sec * 2.6))
    if "punch" in fx:              # quick push-in on a key word, slow settle
        for T in fx["punch"]:
            u = clip_t - T
            if u >= 0:
                dz += 0.07 * math.exp(-u / 0.35) * (1 - math.exp(-u / 0.05))
    if "exit" in fx:               # last moments: dive into a point (zoom-through to the next scene)
        p = fx["exit"]; dur = p.get("dur", 0.5)
        k = max(0.0, (clip_t - (clip_len - dur)) / dur)
        if k > 0:
            dz += p.get("amount", 1.2) * k ** 2.2 * (0.6 + 0.4 * d)
            foc = p["to"]
    if "enter" in fx:              # first moments: come out of a point
        p = fx["enter"]; dur = p.get("dur", 0.5)
        k = max(0.0, 1 - clip_t / dur)
        if k > 0:
            dz += p.get("amount", 1.0) * k ** 2.2 * (0.6 + 0.4 * d)
            foc = p["to"]
    return dz, dx, dy, foc


def focus_blur(fx, d, e):
    """Rack focus: blur radius for a layer of depth d."""
    if "focus" not in fx:
        return 0.0
    f = fx["focus"]; mx = f.get("max", 9.0)
    far = d < 0.5
    sharp_end = f.get("to", "bg")              # which plane is sharp at the end
    k = e if sharp_end == "bg" else 1 - e      # 0 -> foreground sharp, 1 -> background sharp
    return mx * (k if not far else 1 - k)


# ---------------------------------------------------------------- helpers

def to_screen(pos, box, W, H, OW, OH):
    return ((pos[0] * W - box[0]) / (box[2] - box[0]) * OW,
            (pos[1] * H - box[1]) / (box[3] - box[1]) * OH)


def glow(radius, color, power=2.2):
    n = 256
    g = Image.radial_gradient("L").resize((n, n))
    a = g.point(lambda v: int(255 * max(0.0, 1 - v / 255) ** power))
    im = Image.new("RGBA", (n, n), tuple(color) + (0,))
    im.putalpha(a)
    return im.resize((max(2, radius * 2), max(2, radius * 2)), Image.BILINEAR)


def with_alpha(im, k):
    k = max(0.0, min(1.0, k))
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * k)))
    return out


# ---------------------------------------------------------------- elements

class Elements:
    """Sprites and textures prepared once per clip; drawn per frame."""

    def __init__(self, fx, OW, OH, seed=11):
        self.fx, self.OW, self.OH = fx, OW, OH
        rnd = random.Random(seed)
        self.rnd = rnd
        if "flicker" in fx:
            f = fx["flicker"]
            self.flk = [(glow(int(l[2] * OW), f.get("color", [255, 180, 90])), rnd.uniform(0, 6.28)) for l in f["lights"]]
        if "sand" in fx:
            s = fx["sand"]
            self.grains = [(rnd.random(), rnd.uniform(-1, 1), rnd.uniform(0.7, 1.3)) for _ in range(s.get("count", 70))]
            self.grain = glow(max(2, int(OW * 0.0035)), s.get("color", [255, 214, 150]), 1.2)
        if "rays" in fx:
            self.ray_spr = None    # built on the first frame (needs the screen origin)
        if "fog" in fx:
            f = fx["fog"]
            small = Image.effect_noise((48, 40), 80).filter(ImageFilter.GaussianBlur(2))
            tex = small.resize((OW * 2, OH), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30))
            y0, y1 = f.get("y", [0.35, 1.0])
            mask = Image.linear_gradient("L").resize((1, OH))   # 0 top -> 255 bottom
            band = mask.point(lambda v: int(255 * max(0, min(1, (v / 255 - y0) / max(0.05, (y1 - y0) * 0.5)))))
            a = Image.composite(tex, Image.new("L", tex.size, 0), band.resize(tex.size))
            a = a.point(lambda v: int(max(0, v - 90) * 2.2 * f.get("alpha", 0.35)))
            self.fog = Image.new("RGBA", tex.size, tuple(f.get("color", [235, 220, 200])) + (0,))
            self.fog.putalpha(a)
        if "flow" in fx:
            f = fx["flow"]
            self.flow_spr = glow(int(f.get("radius", 0.05) * OW), f.get("color", [255, 226, 150]), 1.8)
            self.spark = glow(max(3, int(OW * 0.006)), [255, 240, 200], 1.4)
            self.flow_parts = [(rnd.random(), rnd.uniform(-1, 1), rnd.uniform(0.6, 1.0)) for _ in range(26)]

    # fog sits between the back plate and the rest
    def after_back(self, frame, sec):
        if "fog" in self.fx:
            sp = self.fx["fog"].get("speed", 0.02)
            x = int((sec * sp * self.OW) % self.OW)
            frame.alpha_composite(self.fog.crop((x, 0, x + self.OW, self.OH)))

    def sway(self, im, sec, layer_index):
        """Wind: rows below y_from drift sideways a little (palms, cloth)."""
        if "sway" not in self.fx or self.fx["sway"].get("layer", 0) != layer_index:
            return im
        s = self.fx["sway"]
        amp = s.get("amp", 0.006) * self.OW
        y0 = int(s.get("y_from", 0.5) * self.OH)
        strips = 40
        hh = self.OH // strips
        out = im.copy()
        for k in range(strips):
            y = k * hh
            if y < y0:
                continue
            w = (y - y0) / max(1, self.OH - y0)
            off = int(amp * w * math.sin(sec * 2 * math.pi / s.get("period", 3.4) + y / self.OH * 7))
            out.paste(im.crop((0, y, self.OW, y + hh)), (off, y))
        return out

    def front(self, frame, sec, e, boxes, W, H):
        OW, OH, fx = self.OW, self.OH, self.fx
        def scr(pos, layer):
            # a layer index past the image's own layers (e.g. a 4-layer FXMAP entry on a 2-layer image) means its nearest layer
            i = min(layer, len(boxes) - 1) if layer >= 0 else max(0, len(boxes) + layer)
            return to_screen(pos, boxes[i], W, H, OW, OH)

        if "rays" in fx:
            r = fx["rays"]
            ox, oy = scr(r["origin"], r.get("layer", 0))
            if self.ray_spr is None:
                self.ray_org = (ox, oy)
                spr = Image.new("L", (OW, OH), 0)
                d = ImageDraw.Draw(spr)
                ang, spread, n = r.get("dir", 100), r.get("spread", 26), r.get("count", 7)
                L = OH * 1.6
                for k in range(n):
                    a = math.radians(ang - spread / 2 + spread * (k + self.rnd.uniform(0.2, 0.8)) / n)
                    w = math.radians(self.rnd.uniform(1.2, 3.2))
                    pts = [(ox, oy), (ox + L * math.cos(a - w), oy + L * math.sin(a - w)),
                           (ox + L * math.cos(a + w), oy + L * math.sin(a + w))]
                    d.polygon(pts, fill=int(self.rnd.uniform(90, 200)))
                spr = spr.filter(ImageFilter.GaussianBlur(OW * 0.018))
                self.ray_spr = Image.new("RGBA", (OW, OH), tuple(r.get("color", [255, 226, 170])) + (0,))
                self.ray_spr.putalpha(spr)
            k = r.get("alpha", 0.35) * (0.75 + 0.25 * math.sin(sec * 1.1) * math.sin(sec * 0.43 + 1))
            frame.alpha_composite(with_alpha(self.ray_spr, k),
                                  (int(ox - self.ray_org[0] + 12 * math.sin(sec * 0.5)), int(oy - self.ray_org[1])))

        if "flicker" in fx:
            f = fx["flicker"]
            for (spr, ph), l in zip(self.flk, f["lights"]):
                x, y = scr(l[:2], f.get("layer", -1))
                on = 1.0 if len(l) < 4 else max(0.0, min(1.0, (sec - l[3]) / 0.35))   # light-up time
                if on <= 0:
                    continue
                k = on * f.get("alpha", 0.45) * (0.7 + 0.18 * math.sin(sec * 9.1 + ph) + 0.12 * math.sin(sec * 23.7 + ph * 2))
                frame.alpha_composite(with_alpha(spr, k), (int(x - spr.width / 2), int(y - spr.height / 2)))

        if "sand" in fx:
            s = fx["sand"]
            x, y0 = scr([s["x"], s["y0"]], s.get("layer", -1))
            _, y1 = scr([s["x"], s["y1"]], s.get("layer", -1))
            sp = s.get("speed", 0.9)
            for ph, jit, v in self.grains:
                p = (ph + sec * sp * v) % 1.0
                yy = y0 + (y1 - y0) * p ** 1.6
                xx = x + jit * OW * 0.0035 * (0.3 + p)
                frame.alpha_composite(with_alpha(self.grain, 0.9 * (1 - p * 0.4)),
                                      (int(xx - self.grain.width / 2), int(yy - self.grain.height / 2)))

        if "flow" in fx:
            f = fx["flow"]
            pts = [scr(p, f.get("layer", -1)) for p in f["path"]]
            seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            tot = sum(seg) or 1

            def at(u):
                u = u % 1.0 * tot
                for (a, b), l in zip(zip(pts, pts[1:]), seg):
                    if u <= l:
                        t = u / max(1e-6, l)
                        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                    u -= l
                return pts[-1]
            per = f.get("period", 2.6)
            for off in (0.0, 0.5):
                x, y = at(sec / per + off)
                spr = self.flow_spr
                frame.alpha_composite(with_alpha(spr, f.get("alpha", 0.85)), (int(x - spr.width / 2), int(y - spr.height / 2)))
            for ph, jit, a in self.flow_parts:   # sparks trailing along the line
                u = (sec / per + ph) % 1.0
                x, y = at(u)
                x += jit * OW * 0.012
                frame.alpha_composite(with_alpha(self.spark, a * (0.5 + 0.5 * math.sin(sec * 7 + ph * 9))),
                                      (int(x - self.spark.width / 2), int(y - self.spark.height / 2)))
