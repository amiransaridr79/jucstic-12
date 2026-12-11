#!/usr/bin/env python3
"""Episode renderer, cinematic style: layered-parallax shots (tools/parallax.py),
word-by-word subtitles, cards, voice, optional music.

Usage:
  python3 tools/render_ep.py episodes/01 shots      # render the parallax clips (parallel, cached)
  python3 tools/render_ep.py episodes/01 compose    # subtitles + cards + audio per scene, then join
  python3 tools/render_ep.py episodes/01 all
Options: --only 1,2,3  (scene numbers)   --workers 6   --silent-ok (estimate time when no audio yet)
Output: output/EPNN.mp4. Scenes whose image has no layers yet are skipped (reported).
"""
import argparse, json, math, re, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT, settings

CFG = settings()
W, H, FPS = CFG["video"]["width"], CFG["video"]["height"], CFG["video"]["fps"]
PAD = 0.35
VZ = CFG["fonts"]["vazir"]
NASKH = CFG["fonts"]["arabic"]
GOLD, IVORY, INK, RED = (226, 186, 104), (250, 244, 230), (10, 14, 24), (214, 74, 64)
SPEAKERS = {k: (v["name"], tuple(v["color"])) for k, v in CFG["speakers"].items()}
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
DEPTH = {"L0_sky": 0.1, "L1_far": 0.3, "L2_mid": 0.6, "L3_front": 1.0}

NOISE = "noise=alls=7:allf=t+u"
GRADES = {
    "warm": f"{NOISE},vignette=PI/4.5",
    "cool": f"colorbalance=rs=-0.05:bs=0.07:rm=-0.04:bm=0.05,eq=saturation=0.93,{NOISE},vignette=PI/4.5",
    "red": f"format=gray,format=rgb24,colorchannelmixer=rr=1:gr=0.13:br=0.08,eq=contrast=1.2,{NOISE},vignette=PI/4",
    "none": f"{NOISE},vignette=PI/5",
}
WARMDUST = {"count": 230, "color": [255, 222, 175], "speed": [0.012, -0.006]}
# per image: grade, sun/glow overlay, dust
STYLE = {
    "manuscript_red": dict(grade="none", dust={"count": 260, "color": [255, 170, 150], "speed": [0.01, -0.012]},
                           sun=dict(screen=True, pos=[0.3, 0.3], radius=0.7, color=[255, 120, 100], alpha=[0.10, 0.30])),
    "desert_lone": dict(grade="warm", dust={"count": 300, "color": [255, 225, 190], "speed": [0.035, -0.004]},
                        sun=dict(screen=True, pos=[0.82, 0.13], radius=0.55, color=[215, 228, 255], alpha=[0.10, 0.24])),
    "school_night": dict(grade="cool", dust={"count": 160, "color": [255, 235, 190], "speed": [0.006, -0.006]},
                         sun=dict(screen=True, pos=[0.5, 0.33], radius=0.6, color=[255, 214, 150], alpha=[0.05, 0.16])),
    "meeting4": dict(grade="cool", dust={"count": 110, "color": [255, 230, 190], "speed": [0.005, -0.004]},
                     sun=dict(screen=True, pos=[0.45, 0.35], radius=0.55, color=[255, 205, 140], alpha=[0.05, 0.14])),
    "radwa": dict(grade="warm", dust={"count": 120, "color": [235, 235, 245], "speed": [0.02, -0.002]}, sun=None),
    "medina_gathering": dict(grade="warm", dust=WARMDUST,
                             sun=dict(screen=True, pos=[0.88, 0.25], radius=0.75, color=[255, 198, 125], alpha=[0.12, 0.38])),
    "hadith_books": dict(grade="warm", dust={"count": 260, "color": [255, 222, 175], "speed": [0.008, -0.01]},
                         sun=dict(screen=True, pos=[0.32, 0.5], radius=0.5, color=[255, 190, 110], alpha=[0.06, 0.2])),
    "companion_mosque": dict(grade="warm", dust={"count": 320, "color": [255, 235, 195], "speed": [0.006, -0.012]},
                             sun=dict(screen=True, pos=[0.5, 0.22], radius=0.7, color=[255, 226, 170], alpha=[0.12, 0.34])),
    "earth_dawn": dict(grade="warm", dust={"count": 200, "color": [255, 226, 180], "speed": [0.014, -0.008]},
                       sun=dict(screen=True, pos=[0.3, 0.2], radius=0.85, color=[255, 205, 130], alpha=[0.10, 0.34])),
    "medina_door": dict(grade="warm", dust=WARMDUST,
                        sun=dict(screen=True, pos=[0.55, 0.3], radius=0.6, color=[255, 210, 150], alpha=[0.08, 0.24])),
    "lamps_twelve": dict(grade="warm", dust={"count": 200, "color": [255, 214, 150], "speed": [0.008, -0.008]},
                         sun=dict(screen=True, pos=[0.55, 0.45], radius=0.5, color=[255, 180, 90], alpha=[0.08, 0.26])),
    "rope_light": dict(grade="warm", dust={"count": 320, "color": [255, 215, 140], "speed": [0.004, -0.03]},
                       sun=dict(screen=True, pos=[0.5, 0.45], radius=0.6, color=[255, 200, 110], alpha=[0.14, 0.40])),
}


# ------------------------------------------------------------------ shots

def wav_dur(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def scene_duration(ep, i, sc, silent_ok):
    a = ep / "audio" / f"{i:02d}.wav"
    if a.exists():
        return wav_dur(a) + PAD
    if not silent_ok:
        return None
    return max(3.0, len(sc["text"]) / 13) + PAD


def has_layers(ep, key):
    d = ep / "layers" / key
    return d.exists() and (d / "L0_sky.jpg").exists()


def build_shots(ep, script, sel, silent_ok):
    shots, skipped = [], []
    for i, sc in enumerate(script["scenes"], 1):
        if sel and i not in sel:
            continue
        sh = sc["shot"]
        key = sh["image"]
        if not has_layers(ep, key):
            skipped.append((i, f"no layers for {key}")); continue
        D = scene_duration(ep, i, sc, silent_ok)
        if D is None:
            skipped.append((i, "no audio")); continue
        beat = sc.get("style") in ("beat", "hook")
        n = max(1, math.ceil(D / (2.7 if beat else 6.0)))
        d = D / n
        z, p = sh.get("zoom", 1.04), sh.get("push", 0.07) * (1.5 if beat else 1.0)
        fx, fy = sh["focal"]
        dr = sh.get("drift", [0.0, -0.006])
        for k in range(n):
            sgn = 1 if k % 2 == 0 else -1
            fcl = [min(0.9, max(0.1, fx + (0.05 * sgn if k else 0))), min(0.9, max(0.1, fy + (0.04 * sgn if k else 0)))]
            cfg = dict(duration=round(d, 3), fps=FPS, size=[W, H], focal=fcl)
            if sgn == 1:
                cfg.update(base_zoom=z, push=p, drift=dr)
            else:  # pull back for variety
                cfg.update(base_zoom=z + p * 0.9, push=-p * 0.9, drift=[-dr[0] - 0.01, dr[1]])
            st = STYLE.get(key, dict(grade="warm", dust=WARMDUST, sun=None))
            grade = st["grade"]
            if sc.get("style") == "beat" and key != "manuscript_red":
                grade = "red"
            cfg["grade"] = GRADES[grade]
            if st.get("dust"): cfg["dust"] = st["dust"]
            if st.get("sun"): cfg["sun"] = st["sun"]
            cfg["layers"] = [
                {"file": f"../../layers/{key}/{'filled/' if (ep / 'layers' / key / 'filled').exists() else ''}{n_}.{'jpg' if n_ == 'L0_sky' else 'png'}", "depth": DEPTH[n_]}
                for n_ in ("L0_sky", "L1_far", "L2_mid", "L3_front")
                if (ep / "layers" / key / f"{n_}.{'jpg' if n_ == 'L0_sky' else 'png'}").exists()
            ]
            sd = ep / "shots" / f"{i:02d}_{k}"
            sd.mkdir(parents=True, exist_ok=True)
            (sd / "shot.json").write_text(json.dumps(cfg, indent=1))
            shots.append(dict(scene=i, k=k, dir=sd, dur=d))
    return shots, skipped


def render_shot(s):
    out = s["dir"] / "clip.mp4"
    meta = s["dir"] / "shot.json"
    if out.exists() and out.stat().st_mtime > meta.stat().st_mtime:
        return out
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "parallax.py"), str(meta), "--out", str(out)],
                       capture_output=True, text=True)
    if r.returncode:
        print("FAIL", s["dir"], r.stderr[-400:], file=sys.stderr)
        return None
    print("done", s["dir"].name, flush=True)
    return out


# ------------------------------------------------------------------ overlays

def font(w, size): return ImageFont.truetype(VZ.format(w), size)
def tw(d, t, f): return d.textlength(t, font=f, direction="rtl", language="fa")


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        c = f"{cur} {w}".strip()
        if cur and tw(d, c, f) > maxw:
            lines.append(cur); cur = w
        else:
            cur = c
    return lines + [cur]


def put(d, text, f, cx, y, fill, stroke=0, sfill=None):
    d.text((cx - tw(d, text, f) / 2, y), text, font=f, fill=fill, direction="rtl", language="fa",
           stroke_width=stroke, stroke_fill=sfill)


def panel(size, r, fill, border=None, bw=3):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=fill, outline=border,
                                         width=bw if border else 0)
    return im


def frame_overlay(script):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = Image.new("L", (1, H))
    for y in range(H):
        g.putpixel((0, y), int(max(max(0, 1 - y / 360) * 120, max(0, (y - (H - 760)) / 760) * 175)))
    sh = Image.new("RGBA", (W, H), INK + (255,)); sh.putalpha(g.resize((W, H)))
    im = Image.alpha_composite(im, sh)
    d = ImageDraw.Draw(im)
    f = font("SemiBold", 30)
    badge = f"{CFG['series_title']}  ·  {script['subtitle']}"
    bw = int(tw(d, badge, f)) + 56
    im.alpha_composite(panel((bw, 60), 30, INK + (150,), GOLD, 2), (56, 84))
    put(d, badge, f, 56 + bw / 2, 93, GOLD)
    return im


def groups_of(text):
    words = text.split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        chars = sum(len(x) for x in cur)
        end = bool(re.search(r"[.؟?!؛:،]$", w))
        if len(cur) >= 4 or (len(cur) >= 3 and chars > 12) or (end and len(cur) >= 2) or chars > 19:
            out.append(cur); cur = []
    if cur:
        if out and len(cur) == 1 and len(" ".join(out[-1])) < 24:
            out[-1] += cur
        else:
            out.append(cur)
    return [" ".join(g) for g in out]


def sub_image(speaker, text):
    im = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font("Black", 92)
    lines = wrap(d, text, f, W - 140)
    y = 90
    if speaker != "narrator":
        name, col = SPEAKERS[speaker]
        nf = font("Bold", 34)
        nw = int(tw(d, name, nf)) + 50
        im.alpha_composite(panel((nw, 54), 27, col + (255,)), ((W - nw) // 2, 8))
        put(d, name, nf, W / 2, 14, INK)
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    yy = y
    for ln in lines:
        put(sd, ln, f, W / 2 + 4, yy + 8, (0, 0, 0, 200), 8, (0, 0, 0, 200)); yy += 120
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(shadow)
    d = ImageDraw.Draw(im)
    for ln in lines:
        put(d, ln, f, W / 2, y, (255, 255, 255), 7, (8, 10, 16)); y += 120
    return im


def card_image(card, text):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = card["type"]
    if t == "title":
        ar = ImageFont.truetype(NASKH, 170)
        put(d, card["ar"], ar, W / 2, 520, IVORY, 6, INK)
        d.line([(W / 2 - 150, 800), (W / 2 + 150, 800)], fill=GOLD, width=4)
        put(d, card["fa"], font("Bold", 50), W / 2, 830, GOLD, 4, INK)
        en = font("Medium", 30)
        e = card["en"]
        x = W / 2 - sum(d.textlength(c, font=en) + 6 for c in e) / 2
        for c in e:
            d.text((x, 920), c, font=en, fill=(220, 220, 228)); x += d.textlength(c, font=en) + 6
    elif t == "cast":
        order = ["hooshyar", "mohandes", "doctor", "fahimi"]
        label = {"hooshyar": "آقای هوشیار", "mohandes": "آقای مهندس", "doctor": "دکتر امامی", "fahimi": "آقای فهیمی"}
        pw, ph = 700, 56 + len(order) * 96
        x0, y0 = (W - pw) // 2, 260
        im.alpha_composite(panel((pw, ph), 34, INK + (190,), GOLD, 2), (x0, y0))
        f = font("Bold", 48)
        for n, sp in enumerate(order):
            col = SPEAKERS[sp][1]
            cy = y0 + 56 + n * 96 + 24
            d.ellipse([x0 + pw - 90, cy - 4, x0 + pw - 62, cy + 24], fill=col)
            d.text((x0 + pw - 120 - tw(d, label[sp], f), cy - 20), label[sp], font=f, fill=IVORY,
                   direction="rtl", language="fa")
    elif t == "claim":
        f = font("Bold", 52)
        lines = wrap(d, card["fa"], f, W - 300)
        ph = len(lines) * 84 + 70
        im.alpha_composite(panel((W - 140, ph), 30, INK + (205,), RED, 4), (70, 250))
        for n, ln in enumerate(lines):
            put(d, ln, f, W / 2, 285 + n * 84, IVORY)
    elif t == "define":
        im.alpha_composite(panel((W - 220, 190), 34, INK + (205,), GOLD, 3), (110, 270))
        put(d, "اصطلاح", font("Bold", 30), W / 2, 288, GOLD)
        put(d, card["fa"], font("Black", 96), W / 2, 330, IVORY, 3, INK)
    elif t == "source":
        f = font("Bold", 40)
        txt = "منبع:  " + card["fa"].translate(FA)
        w = int(tw(d, txt, f)) + 80
        im.alpha_composite(panel((w, 78), 39, INK + (200,), GOLD, 3), ((W - w) // 2, 270))
        put(d, txt, f, W / 2, 286, GOLD)
    elif t == "arabic":
        f = ImageFont.truetype(NASKH, 66)
        lines = wrap(d, card["ar"], f, W - 280)
        ph = len(lines) * 124 + 130
        im.alpha_composite(panel((W - 140, ph), 34, INK + (210,), GOLD, 3), (70, 250))
        yy = 290
        for ln in lines:
            put(d, ln, f, W / 2, yy, GOLD, 0); yy += 124
        put(d, card["fa"].translate(FA), font("Medium", 32), W / 2, yy + 6, (200, 200, 210))
    elif t == "summary":
        tail = text.split(":", 1)[-1]
        pts = [re.sub(r"^و\s+", "", p.strip().rstrip(".")) for p in tail.split("،")]
        f = font("Bold", 50)
        rows = [wrap(d, p, f, W - 360) for p in pts]
        ph = sum(len(r) * 78 + 36 for r in rows) + 60
        im.alpha_composite(panel((W - 140, ph), 34, INK + (210,), GOLD, 3), (70, 250))
        yy = 285
        for r in rows:
            d.ellipse([W - 150, yy + 22, W - 124, yy + 48], fill=GOLD)
            for ln in r:
                d.text((W - 180 - tw(d, ln, f), yy), ln, font=f, fill=IVORY, direction="rtl", language="fa")
                yy += 78
            yy += 36
    elif t == "next":
        im.alpha_composite(panel((W - 140, 520), 40, INK + (215, ), GOLD, 3), (70, 300))
        put(d, "ذخیره کن", font("Black", 110), W / 2, 350, GOLD, 4, INK)
        put(d, "تا قسمت بعد رو از دست ندی", font("Medium", 40), W / 2, 500, IVORY)
        d.line([(W / 2 - 200, 590), (W / 2 + 200, 590)], fill=GOLD, width=2)
        for n, ln in enumerate(wrap(d, card["fa"], font("Bold", 46), W - 260)):
            put(d, ln, font("Bold", 46), W / 2, 620 + n * 70, IVORY)
    return im


# ------------------------------------------------------------------ compose

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2500:])


def compose_scene(ep, i, sc, script, D, frame_png, tmp):
    clips = sorted((ep / "shots").glob(f"{i:02d}_*/clip.mp4"))
    lst = tmp / f"l{i:02d}.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    audio = ep / "audio" / f"{i:02d}.wav"
    speech = wav_dur(audio) if audio.exists() else D - PAD

    groups = groups_of(sc["text"])
    wts = [sum(len(w) + 2 for w in g.split()) + (4 if re.search(r"[.؟?!؛:،]$", g) else 0) for g in groups]
    tot, t0, timed = sum(wts), 0.04, []
    avail = speech
    for g, wt in zip(groups, wts):
        dd = avail * wt / tot
        p = tmp / f"s{i:02d}_{len(timed)}.png"
        sub_image(sc["speaker"], g).save(p)
        timed.append((p, t0, t0 + dd)); t0 += dd
    timed[-1] = (timed[-1][0], timed[-1][1], D)

    inputs = ["-f", "concat", "-safe", "0", "-i", str(lst), "-loop", "1", "-framerate", str(FPS), "-i", str(frame_png)]
    chain = [f"[0:v]fps={FPS},tpad=stop_mode=clone:stop_duration=1,trim=duration={D:.3f},setpts=PTS-STARTPTS[v0]",
             "[v0][1:v]overlay=0:0:shortest=0[v1]"]
    last, idx = "v1", 2
    if sc.get("card"):
        p = tmp / f"c{i:02d}.png"
        card_image(sc["card"], sc["text"]).save(p)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(p)]
        chain.append(f"[{idx}:v]format=rgba,fade=t=in:st=0.15:d=0.3:alpha=1,fade=t=out:st={D-0.35:.2f}:d=0.3:alpha=1[cd]")
        chain.append(f"[{last}][cd]overlay=0:0:shortest=0[vc]"); last = "vc"; idx += 1
    for j, (p, a, b) in enumerate(timed):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(p)]
        chain.append(f"[{last}][{idx}:v]overlay=0:1130:enable='between(t,{a:.3f},{b:.3f})':shortest=0[sb{j}]")
        last = f"sb{j}"; idx += 1
    chain.append(f"[{last}]format=yuv420p[v]")
    if audio.exists():
        inputs += ["-i", str(audio)]
        chain.append(f"[{idx}:a]aresample=48000,adelay=60:all=1,apad=whole_dur={D:.3f},atrim=0:{D:.3f},"
                     f"afade=t=in:d=0.04[a]")
    else:
        inputs += ["-f", "lavfi", "-t", f"{D:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
        chain.append(f"[{idx}:a]anull[a]")
    out = tmp / f"scene_{i:02d}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]",
         "-t", f"{D:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-c:a", "aac", "-b:a", "192k", "-ac", "2", str(out)])
    return out


def compose(ep, script, sel, silent_ok):
    import tempfile
    out = ROOT / "output" / f"EP{script['episode']:02d}.mp4"
    out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        frame_png = tmp / "frame.png"; frame_overlay(script).save(frame_png)
        segs = []
        for i, sc in enumerate(script["scenes"], 1):
            if sel and i not in sel:
                continue
            D = scene_duration(ep, i, sc, silent_ok)
            if D is None or not list((ep / "shots").glob(f"{i:02d}_*/clip.mp4")):
                print(f"scene {i:02d}: skipped (no clip or audio)"); continue
            print(f"scene {i:02d} {D:.1f}s", flush=True)
            segs.append(compose_scene(ep, i, sc, script, D, frame_png, tmp))
        lst = tmp / "all.txt"
        lst.write_text("".join(f"file '{s}'\n" for s in segs))
        music = ROOT / "assets" / "music.mp3"
        joined = tmp / "joined.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
        if music.exists():
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-stream_loop", "-1", "-i", str(music),
                 "-filter_complex", f"[1:a]volume={CFG['video']['music_volume']}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
        else:
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-c", "copy", "-movflags", "+faststart", str(out)])
    print(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir")
    ap.add_argument("step", choices=["shots", "compose", "all"])
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--silent-ok", action="store_true")
    a = ap.parse_args()
    ep = Path(a.episode_dir).resolve()
    script = json.loads((ep / "script.json").read_text())
    sel = {int(x) for x in a.only.split(",")} if a.only else None
    if a.step in ("shots", "all"):
        shots, skipped = build_shots(ep, script, sel, a.silent_ok)
        for s in skipped: print("skip scene", *s)
        print(len(shots), "shots,", round(sum(s["dur"] for s in shots)), "s of video")
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(render_shot, shots))
    if a.step in ("compose", "all"):
        compose(ep, script, sel, a.silent_ok)


if __name__ == "__main__":
    main()
