#!/usr/bin/env python3
"""Render an episode to a vertical 1080x1920 Instagram video.

Usage: python3 tools/render.py episodes/01 [--out output/EP01.mp4] [--scenes 1-3]
Inputs per episode dir: script.json, images/<key>.png (optional; placeholder if
missing), audio/NN.wav (optional; silent timing estimate if missing).
Optional: assets/music.mp3 is mixed quietly under the voice.
"""
import argparse, json, re, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import ROOT, font_path, settings

CFG = settings()
W, H, FPS = CFG["video"]["width"], CFG["video"]["height"], CFG["video"]["fps"]
PAD = CFG["video"]["pad_seconds"]  # silence after each line, seconds
VZ = CFG["fonts"]["vazir"]          # one file per weight: {} = Bold, Black, ... (config.font_path)
NASKH = font_path(CFG["fonts"]["arabic"])
GOLD, IVORY, INK = (226, 186, 104), (250, 244, 230), (14, 20, 38)
SPEAKERS = {k: (v["name"], tuple(v["color"])) for k, v in CFG["speakers"].items()}
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def font(weight, size):
    return ImageFont.truetype(font_path(VZ.format(weight)), size)


def tw(draw, text, f):
    return draw.textlength(text, font=f, direction="rtl", language="fa")


def wrap(draw, text, f, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            cand = f"{cur} {word}".strip()
            if cur and tw(draw, cand, f) > maxw:
                lines.append(cur); cur = word
            else:
                cur = cand
        lines.append(cur)
    return lines


def draw_lines(draw, lines, f, cx, y, fill, lh, stroke=0, stroke_fill=None):
    for ln in lines:
        x = cx - tw(draw, ln, f) / 2
        draw.text((x, y), ln, font=f, fill=fill, direction="rtl", language="fa",
                  stroke_width=stroke, stroke_fill=stroke_fill)
        y += lh
    return y


def rounded_panel(size, radius, fill, border=None, bw=3):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=fill,
                        outline=border, width=bw if border else 0)
    return img


# ---------- overlays ----------

def frame_overlay(script):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    grad = Image.new("L", (1, H))
    for y in range(H):
        top = max(0, 1 - y / 420) * 170
        bot = max(0, (y - (H - 900)) / 900) * 235
        grad.putpixel((0, y), int(max(top, bot)))
    shade = Image.new("RGBA", (W, H), INK + (255,))
    shade.putalpha(grad.resize((W, H)))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    badge = f"{CFG['series_title']}  ·  {script['subtitle']}"
    f = font("SemiBold", 34)
    bw = int(tw(d, badge, f)) + 70
    panel = rounded_panel((bw, 70), 35, INK + (170,), GOLD, 2)
    img.alpha_composite(panel, ((W - bw) // 2, 90))
    draw_lines(d, [badge], f, W / 2, 101, GOLD, 0)
    return img


def card_overlay(card):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    t = card["type"]
    if t in ("hook", "title"):
        big = font("Black", 104 if t == "hook" else 120)
        lines = wrap(d, card["text"], big, W - 140)
        lh = int(big.size * 1.45)
        y0 = 560 - len(lines) * lh // 2
        y = draw_lines(d, lines, big, W / 2, y0, IVORY, lh, 6, INK)
        if card.get("sub"):
            sf = font("Medium", 40)
            draw_lines(d, wrap(d, card["sub"], sf, W - 160), sf, W / 2, y + 20, GOLD, 60, 3, INK)
        return img
    # panel cards
    arabic = t == "arabic"
    f = ImageFont.truetype(NASKH, 60) if arabic else font("Bold", 54 if t != "summary" else 46)
    lines = wrap(d, card["text"], f, W - 260)
    lh = int(f.size * (1.75 if arabic else 1.55))
    sub = card.get("sub")
    sf = font("Medium", 34)
    ph = len(lines) * lh + (70 if sub else 0) + 90
    pw = W - 140
    y0 = 300
    label = {"claim": "ادعا", "point": "پاسخ", "define": "اصطلاح", "source": "حدیث",
             "arabic": "متن حدیث", "summary": "", "next": "", "cast": "شخصیت‌ها"}.get(t, "")
    border = (200, 120, 110) if t == "claim" else GOLD
    img.alpha_composite(rounded_panel((pw, ph), 34, INK + (205,), border, 3), (70, y0))
    if label:
        lf = font("Bold", 32)
        lw = int(tw(d, label, lf)) + 50
        img.alpha_composite(rounded_panel((lw, 56), 28, border + (255,)), (W - 70 - lw - 40, y0 - 28))
        draw_lines(d, [label], lf, W - 70 - 40 - lw / 2, y0 - 22, INK, 0)
    y = y0 + 50
    if t == "summary":
        for i, ln in enumerate(lines):
            c = GOLD if i == 0 else IVORY
            y = draw_lines(d, [ln], f, W / 2, y, c, lh)
    else:
        y = draw_lines(d, lines, f, W / 2, y, GOLD if arabic else IVORY, lh)
    if sub:
        draw_lines(d, [sub.translate(FA_DIGITS)], sf, W / 2, y + 10, (190, 190, 200), 0)
    return img


def subtitle_overlay(speaker, text):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    name, color = SPEAKERS[speaker]
    f = font("Bold", 52)
    lines = wrap(d, text, f, W - 150)
    lh = 84
    y0 = H - 330 - len(lines) * lh
    nf = font("Bold", 34)
    nw = int(tw(d, name, nf)) + 56
    img.alpha_composite(rounded_panel((nw, 58), 29, color + (255,)), ((W - nw) // 2, y0 - 80))
    draw_lines(d, [name], nf, W / 2, y0 - 73, INK, 0)
    draw_lines(d, lines, f, W / 2, y0, IVORY, lh, 4, INK)
    return img


def chunks(text, maxlen=70):
    parts = [p.strip() for p in re.split(r"(?<=[.؛!?:،؟])\s+", text) if p.strip()]
    out = []
    for p in parts:
        if out and len(out[-1]) + len(p) < maxlen * 0.75:
            out[-1] += " " + p
        elif len(p) > maxlen:
            words, cur = p.split(), ""
            for w in words:
                if len(cur) + len(w) > maxlen * 0.6 and cur:
                    out.append(cur); cur = w
                else:
                    cur = f"{cur} {w}".strip()
            out.append(cur)
        else:
            out.append(p)
    return out


# ---------- media ----------

TINTS = [(18, 32, 78), (40, 24, 64), (16, 48, 60), (58, 30, 30), (20, 40, 40), (44, 36, 20)]


def placeholder(key, path):
    """Designed background used when no AI image exists: lapis gradient, gold 8-point star lattice, glow."""
    import math, zlib
    base = TINTS[zlib.crc32(key.encode()) % len(TINTS)]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = 0.55 + 0.45 * (1 - abs(y - H * 0.45) / (H * 0.55))
        d.line([(0, y), (W, y)], fill=tuple(int(c * k) for c in base))
    lat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lat)
    step = 180
    for row in range(-1, H // step + 2):
        for col in range(-1, W // step + 2):
            cx, cy = col * step + (step // 2 if row % 2 else 0), row * step
            for rot in (0, math.pi / 4):
                pts = [(cx + 62 * math.cos(rot + a * math.pi / 2), cy + 62 * math.sin(rot + a * math.pi / 2))
                       for a in range(4)]
                ld.polygon(pts, outline=GOLD + (38,), width=2)
            ld.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], outline=GOLD + (30,), width=2)
    img = img.convert("RGBA")
    img.alpha_composite(lat)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.1, H * 0.22, W * 0.9, H * 0.62], fill=60)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    img.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (W, H), (255, 214, 150)).split(), glow)))
    img.convert("RGB").save(path)


def wav_dur(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


def render_scene(i, sc, ep, tmp, frame_png, script):
    img = ep / "images" / f"{sc['image']}.png"
    if not img.exists():
        img = tmp / f"ph_{sc['image']}.png"
        if not img.exists():
            placeholder(sc["image"], img)
    audio = ep / "audio" / f"{i:02d}.wav"
    speech = wav_dur(audio) if audio.exists() else max(2.5, len(sc["text"]) / 14)
    dur = speech + PAD
    frames = int(dur * FPS)

    layers = [frame_png]
    if sc.get("card"):
        p = tmp / f"card_{i:02d}.png"; card_overlay(sc["card"]).save(p); layers.append(p)
    subs = chunks(sc["text"])
    total = sum(len(c) for c in subs)
    t, timed = 0.0, []
    for k, c in enumerate(subs):
        d = speech * len(c) / total
        p = tmp / f"sub_{i:02d}_{k}.png"; subtitle_overlay(sc["speaker"], c).save(p)
        timed.append((p, t, t + d if k < len(subs) - 1 else dur)); t += d

    # Ken Burns: alternate zoom in / out, gentle drift
    zin = i % 2 == 1
    z = f"1.0+0.12*on/{frames}" if zin else f"1.12-0.12*on/{frames}"
    xdrift = "(iw-iw/zoom)/2 + (iw-iw/zoom)/2*0.3*sin(on/90)"
    kb = (f"[0:v]scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{z}':x='{xdrift}':y='(ih-ih/zoom)/2':d={frames}:s={W}x{H}:fps={FPS},"
          f"format=yuva420p[bg]")
    inputs = ["-loop", "1", "-i", str(img)]
    chain = [kb]
    last = "bg"
    for j, p in enumerate(layers, 1):
        inputs += ["-loop", "1", "-i", str(p)]
        chain.append(f"[{last}][{j}:v]overlay=0:0:shortest=1[l{j}]"); last = f"l{j}"
    base = len(layers) + 1
    for j, (p, a, b) in enumerate(timed):
        inputs += ["-loop", "1", "-i", str(p)]
        chain.append(f"[{last}][{base + j}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})':shortest=1[s{j}]")
        last = f"s{j}"
    chain.append(f"[{last}]fade=t=in:d=0.3,fade=t=out:st={dur-0.3:.2f}:d=0.3,format=yuv420p[v]")
    if audio.exists():
        inputs += ["-i", str(audio)]
        ai = base + len(timed)
        chain.append(f"[{ai}:a]aresample=48000,apad=whole_dur={dur:.3f},afade=t=in:d=0.05[a]")
    else:
        inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
        chain.append(f"[{base + len(timed)}:a]anull[a]")
    out = tmp / f"scene_{i:02d}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain),
         "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "192k",
         "-ac", "2", str(out)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir")
    ap.add_argument("--out")
    ap.add_argument("--scenes", help="e.g. 1-3")
    a = ap.parse_args()
    ep = Path(a.episode_dir).resolve()
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    out = Path(a.out or ROOT / "output" / f"EP{script['episode']:02d}.mp4").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    sel = None
    if a.scenes:
        lo, _, hi = a.scenes.partition("-"); sel = range(int(lo), int(hi or lo) + 1)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        frame_png = tmp / "frame.png"; frame_overlay(script).save(frame_png)
        segs = []
        for i, sc in enumerate(script["scenes"], 1):
            if sel and i not in sel:
                continue
            print(f"scene {i:02d}"); segs.append(render_scene(i, sc, ep, tmp, frame_png, script))
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{Path(s).as_posix()}'\n" for s in segs), encoding="utf-8", newline="\n")
        joined = tmp / "joined.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c", "copy", str(joined)])
        music = ROOT / "assets" / "music.mp3"
        if music.exists():
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-stream_loop", "-1",
                 "-i", str(music), "-filter_complex",
                 f"[1:a]volume={CFG['video']['music_volume']}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                 "-movflags", "+faststart", str(out)])
        else:
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-c", "copy",
                 "-movflags", "+faststart", str(out)])
    print(out)


if __name__ == "__main__":
    main()
