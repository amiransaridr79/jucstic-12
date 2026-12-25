#!/usr/bin/env python3
"""Episode renderer, cinematic style: layered-parallax shots (tools/parallax.py),
word-by-word subtitles, cards, voice, optional music.

Usage:
  python3 tools/render_ep.py episodes/01 shots      # render the parallax clips (parallel, cached)
  python3 tools/render_ep.py episodes/01 compose    # subtitles + cards + audio per scene, then join
  python3 tools/render_ep.py episodes/01 all
Options: --only 1,2,3  (scene numbers)   --workers 6   --silent-ok (estimate time when no audio yet)
Output: output/EPNN.mp4. Scenes whose image has no layers yet are skipped (reported).

Motion: consecutive shots of one image form a run with ONE continuous camera move (never a
cut or restart inside an image). Per-image effects: FXMAP (tools/fx.py). Scene fields in
script.json: skip, fx {image|"*": {vertigo|orbit|focus|handheld}}, tin "light"|"page",
tout "light", enter/exit {to, dur, amount}, punch [words shown in gold; no zoom punch].
"""
import argparse, json, math, re, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT, font_path, settings, video_codec_args

CFG = settings()
W, H, FPS = CFG["video"]["width"], CFG["video"]["height"], CFG["video"]["fps"]
PAD = CFG["video"].get("pad_seconds", 0.12)   # breath of silence after every line
MOTION = CFG["video"].get("motion_scale", 1.0)  # overall speed of the camera moves
VZ = CFG["fonts"]["vazir"]          # one file per weight: {} = Bold, Black, ... (config.font_path)
NASKH = font_path(CFG["fonts"]["arabic"])
GOLD, IVORY, INK, RED = (226, 186, 104), (250, 244, 230), (10, 14, 24), (214, 74, 64)
SPEAKERS = {k: (v["name"], tuple(v["color"])) for k, v in CFG["speakers"].items()}
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
DEPTH = {"L0_sky": 0.1, "L1_far": 0.3, "L2_mid": 0.6, "L3_front": 1.0}

NOISE = "noise=alls=7:allf=t+u"
GRADES = {
    "warm": f"{NOISE},vignette=PI/4.5",
    "cool": f"colorbalance=rs=-0.05:bs=0.07:rm=-0.04:bm=0.05,eq=saturation=0.93,{NOISE},vignette=PI/4.5",
    "red": f"format=gray,format=rgb24,colorchannelmixer=rr=1:rg=0:rb=0:gr=0.13:gg=0:gb=0:br=0.08:bg=0:bb=0,eq=contrast=1.25:brightness=0.03,{NOISE},vignette=PI/4",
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


# per image: moving elements (tools/fx.py). Positions are fractions of the picture.
FXMAP = {
    "hourglass": {"sand": {"x": 0.5, "y0": 0.47, "y1": 0.62}, "rays": {"origin": [0.5, -0.05], "dir": 90, "spread": 22, "layer": 0, "alpha": 0.3}},
    "book_light": {"rays": {"origin": [0.97, 0.02], "dir": 122, "spread": 16, "layer": 0, "alpha": 0.32}},
    "manuscript_red": {"handheld": {"amp": 0.003}},
    "desert_lone": {"fog": {"y": [0.5, 0.95], "alpha": 0.35, "color": [230, 215, 200], "speed": 0.03}},
    "radwa": {"fog": {"y": [0.35, 0.85], "alpha": 0.45, "color": [225, 228, 235], "speed": 0.025}},
    "earth_dawn": {"fog": {"y": [0.45, 0.9], "alpha": 0.35, "color": [255, 222, 190], "speed": 0.02}},
    "medina_dawn": {"sway": {"layer": 0, "y_from": 0.45, "amp": 0.005},
                    "fog": {"y": [0.42, 0.8], "alpha": 0.35, "color": [255, 220, 190], "speed": 0.02}},
    "crowd_listening": {"rays": {"origin": [0.66, 0.18], "dir": 112, "spread": 22, "layer": 0, "alpha": 0.3}},
    "companion_mosque": {"rays": {"origin": [0.5, 0.08], "dir": 90, "spread": 34, "layer": 0, "alpha": 0.3}},
    "door_light": {"rays": {"origin": [0.95, -0.02], "dir": 118, "spread": 14, "layer": 0, "alpha": 0.28}},
    "medina_door": {"rays": {"origin": [0.7, -0.05], "dir": 105, "spread": 18, "layer": 0, "alpha": 0.2}},
    "hadith_books": {"flicker": {"lights": [[0.73, 0.66, 0.12]], "layer": 2, "alpha": 0.5}},
    "lamps_twelve": {"flicker": {"layer": 1, "alpha": 0.55, "lights": [
        [0.16, 0.36, 0.09, 0.2], [0.24, 0.40, 0.08, 0.45], [0.31, 0.44, 0.075, 0.7], [0.37, 0.47, 0.07, 0.95],
        [0.42, 0.50, 0.065, 1.2], [0.47, 0.52, 0.06, 1.45], [0.51, 0.54, 0.055, 1.7], [0.55, 0.555, 0.05, 1.95],
        [0.59, 0.57, 0.045, 2.2], [0.62, 0.58, 0.04, 2.45], [0.65, 0.59, 0.035, 2.7], [0.69, 0.60, 0.03, 2.95]]}},
    "lamp_flame": {"flicker": {"lights": [[0.43, 0.6, 0.14], [0.6, 0.48, 0.06]], "layer": -1, "alpha": 0.55}},
    "rope_light": {"flow": {"path": [[0.5, 0.06], [0.5, 0.3], [0.5, 0.55], [0.5, 0.82]], "radius": 0.07, "period": 2.2, "layer": 2}},
    "scroll_chain": {"flow": {"path": [[0.5, 0.25], [0.54, 0.35], [0.47, 0.48], [0.53, 0.6], [0.49, 0.72]]},
                     "flicker": {"lights": [[0.03, 0.35, 0.12]], "layer": 0}},
    "meeting4": {"flicker": {"lights": [[0.56, 0.40, 0.08]], "layer": 0, "alpha": 0.4}},
    "meeting_end": {"flicker": {"lights": [[0.56, 0.49, 0.08], [0.88, 0.5, 0.07]], "layer": 0, "alpha": 0.4}},
    "cu_hooshyar": {"flicker": {"lights": [[0.72, 0.32, 0.08]], "layer": 0, "alpha": 0.35}},
}
# speech rhythm: questioners move the camera faster, the calm voices slower
RHYTHM = {"mohandes": 1.25, "doctor": 1.2, "fahimi": 1.15, "hooshyar": 0.9, "narrator": 1.0}


# ------------------------------------------------------------------ voice speed

_TEMPO = {}


def _letters(t):
    return len(re.sub(r"[\s.،,؛:!؟?«»\u064B-\u0652\u200c]", "", t))


def tempo_of(ep, sc):
    """Playback speed of a speaker's voice in this episode (pitch kept). Each speaker is brought
    toward `voice_rate` letters per second (silences included), within `voice_tempo` [min, max],
    so a fast voice is slowed more than a calm one and one voice keeps one speed all episode."""
    vt = CFG["video"].get("voice_tempo", 1.0)
    if not isinstance(vt, list):
        return vt
    key = (str(ep), sc["speaker"])
    if key not in _TEMPO:
        script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
        n = d = 0.0
        for i, x in enumerate(script["scenes"], 1):
            a = ep / "audio" / f"{i:02d}.wav"
            if x["speaker"] == sc["speaker"] and not x.get("skip") and a.exists():
                n += _letters(x["text"]); d += wav_dur(a)
        rate = n / d if d else CFG["video"].get("voice_rate", 7.0)
        _TEMPO[key] = round(min(vt[1], max(vt[0], CFG["video"].get("voice_rate", 7.0) / rate)), 3)
    return _TEMPO[key]


def stretch_filter(t):
    """ffmpeg filter that plays speech at speed t (rubberband sounds cleaner when the build has it)."""
    if not hasattr(stretch_filter, "rb"):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, errors="replace")
        stretch_filter.rb = " rubberband " in r.stdout
    if abs(t - 1) < 1e-3:
        return "anull"
    return f"rubberband=tempo={t}:pitchq=quality:window=long" if stretch_filter.rb else f"atempo={t}"


# ------------------------------------------------------------------ subtitle timing

_WHISPER = []
FA_NORM = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ؤ": "و"})


def _norm(w):
    return re.sub(r"[^\w]|[\u064B-\u0652\u0670_]", "", w.translate(FA_NORM))


def word_times(ep, i, text, audio):
    """Start time (seconds of the recording) of every word of `text`, from the voice itself:
    a speech recogniser (faster-whisper, prompted with the text) gives word times and its
    letters are matched to the script's letters. None when the recogniser is not installed.
    Cached in .cache/align by text and recording."""
    import hashlib
    words = text.split()
    h = hashlib.sha1((text + "|" + str(audio.stat().st_size) + "|" + str(audio.stat().st_mtime_ns)).encode()).hexdigest()[:16]
    cache = ROOT / ".cache" / "align" / f"{ep.name}_{i:02d}_{h}.json"
    if cache.exists():
        asr = json.loads(cache.read_text(encoding="utf-8"))
    else:
        try:
            if not _WHISPER:
                import os
                os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
                from faster_whisper import WhisperModel
                _WHISPER.append(WhisperModel(CFG["video"].get("align_model", "large-v3-turbo"),
                                             device="cpu", compute_type="int8"))
        except Exception as e:   # not installed: fall back to the voiced-time estimate
            print("  (no faster-whisper, subtitles follow voiced time only)", e.__class__.__name__)
            _WHISPER.append(None)
        if _WHISPER[0] is None:
            return None
        import numpy as np
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True).stdout
        segs, _ = _WHISPER[0].transcribe(np.frombuffer(pcm, np.int16).astype(np.float32) / 32768, language="fa",
                                         word_timestamps=True, initial_prompt=text, vad_filter=False)
        asr = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s_ in segs for w in s_.words]
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(asr, ensure_ascii=False), encoding="utf-8")
    # letters of the script (-> word index) against letters of the recognised words (-> time)
    import difflib
    S, sw = [], []
    for k, w in enumerate(words):
        for c in _norm(w):
            S.append(c); sw.append(k)
    A, at = [], []
    for w, a, b in asr:
        n = _norm(w)
        for j, c in enumerate(n):
            A.append(c); at.append(a + (b - a) * j / max(1, len(n)))
    first = [None] * len(words)
    sm = difflib.SequenceMatcher(None, S, A, autojunk=False)
    for blk in sm.get_matching_blocks():
        if blk.size < 3:          # a lone letter or two matching far away is noise, not the word
            continue
        for q in range(blk.size):
            k = sw[blk.a + q]
            if first[k] is None:
                first[k] = at[blk.b + q]
    if not any(t is not None for t in first):
        return None
    # words that were not matched: spread between their matched neighbours
    # (the recording's start and end are anchors too: the recogniser sometimes drops the last words)
    known = [(-1, 0.0)] + [(k, t) for k, t in enumerate(first) if t is not None] + [(len(words), wav_dur(audio) - 0.3)]
    for k in range(len(words)):
        if first[k] is None:
            lo = max((x for x in known if x[0] < k), key=lambda x: x[0])
            hi = min((x for x in known if x[0] > k), key=lambda x: x[0])
            first[k] = lo[1] + (hi[1] - lo[1]) * (k - lo[0]) / (hi[0] - lo[0])
    for k in range(1, len(first)):            # never backwards
        first[k] = max(first[k], first[k - 1])
    return first


def voiced_track(audio, tempo):
    """(frame seconds, voiced flags) of a wav, in video time (speech plays at speed `tempo`)."""
    import numpy as np
    with wave.open(str(audio)) as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    hop = max(1, sr // 100)                       # 10 ms frames
    m = len(x) // hop
    rms = np.sqrt((x[:m * hop].reshape(m, hop) ** 2).mean(1))
    thr = max(0.04 * np.percentile(rms, 95), 1.0)
    voiced = np.convolve((rms > thr).astype(float), np.ones(5) / 5, mode="same") > 0.4
    return hop / sr / tempo, voiced


def sub_timing(ep, i, sc, D):
    """Subtitle groups with their start / end (seconds in the scene). Words are spread over the
    time that is really voiced in the recording (pauses and leading silence take no weight),
    so the text follows the voice instead of an even guess over the whole clip."""
    audio = ep / "audio" / f"{i:02d}.wav"
    groups = groups_of(sc["text"])
    wts = [max(1, sum(len(w) for w in g.split())) for g in groups]
    if not audio.exists():
        speech = D - PAD
        tot, t0, out = sum(wts), 0.04, []
        for g, wt in zip(groups, wts):
            dd = speech * wt / tot
            out.append([g, t0, t0 + dd]); t0 += dd
        out[-1][2] = D
        return out
    tempo = tempo_of(ep, sc)
    fs, voiced = voiced_track(audio, tempo)
    idx = [k for k, v in enumerate(voiced) if v]
    wt_ = word_times(ep, i, sc["text"], audio)
    if wt_ and idx:
        # each group starts when its first word is heard. The recogniser's word times run ~0.2 s
        # early, so a group start snaps to the real voice onset (after a pause) when one is near,
        # otherwise it is moved by that bias; then only a hair (0.03 s) before the voice.
        gap = max(1, int(0.15 / fs))
        onsets = [k * fs for k in range(1, len(voiced))
                  if voiced[k] and not voiced[k - 1] and not voiced[max(0, k - gap):k].any()]
        n, starts = 0, []
        for g in groups:
            ts = wt_[n] / tempo; n += len(g.split())
            near = [o for o in onsets if -0.15 <= o - ts <= 0.45]
            ts = min(near, key=lambda o: abs(o - ts - 0.2)) if near else ts + 0.2
            starts.append(max(0.0, ts - 0.03))
        starts[0] = max(0.0, idx[0] * fs - 0.03)
        for k in range(1, len(starts)):
            starts[k] = max(starts[k], starts[k - 1] + 0.3)
        return [[g, starts[k], starts[k + 1] if k + 1 < len(groups) else D] for k, g in enumerate(groups)]
    if not idx:
        return [[g, 0.04, D] for g in groups][:1] if len(groups) == 1 else sub_timing_flat(groups, wts, D)
    vt = [k * fs for k in idx]                    # times (video seconds) of every voiced frame
    tot, cum, starts = sum(wts), 0.0, []
    for wt in wts:
        k = min(len(vt) - 1, int(len(vt) * cum / tot))
        starts.append(max(0.0, vt[k] - 0.03)); cum += wt
    starts[0] = max(0.0, vt[0] - 0.06)
    # snap each inner boundary to the voice onset after a real pause (>= 0.25 s) when one is near
    onsets = [vt[k] for k in range(1, len(vt)) if vt[k] - vt[k - 1] >= 0.25]
    used = -1.0
    for k in range(1, len(starts)):
        near = [o for o in onsets if abs(o - starts[k]) <= 0.8 and o > used + 0.2]
        if near:
            starts[k] = min(near, key=lambda o: abs(o - starts[k])) - 0.03
        starts[k] = max(starts[k], starts[k - 1] + 0.25)
        used = starts[k]
    out = []
    for k, g in enumerate(groups):
        out.append([g, starts[k], starts[k + 1] if k + 1 < len(groups) else D])
    return out


def sub_timing_flat(groups, wts, D):
    tot, t0, out = sum(wts), 0.04, []
    for g, wt in zip(groups, wts):
        dd = (D - PAD) * wt / tot
        out.append([g, t0, t0 + dd]); t0 += dd
    out[-1][2] = D
    return out


# ------------------------------------------------------------------ shots

def wav_dur(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def scene_duration(ep, i, sc, silent_ok):
    a = ep / "audio" / f"{i:02d}.wav"
    if a.exists():
        return wav_dur(a) / tempo_of(ep, sc) + PAD
    if not silent_ok:
        return None
    return max(3.0, len(sc["text"]) / 13) + PAD


def has_layers(ep, key):
    d = ep / "layers" / key
    return d.exists() and (d / "L0_sky.jpg").exists()


# camera moves, used in turn so the motion never repeats the same way twice in a row
MOVES = [
    dict(name="push", zoom=1.06, push=0.17, drift=[0.0, -0.012]),
    dict(name="truck_r", zoom=1.16, push=0.05, drift=[0.05, 0.0]),
    dict(name="pull", zoom=1.24, push=-0.16, drift=[0.0, 0.01]),
    dict(name="truck_l", zoom=1.16, push=0.05, drift=[-0.05, 0.0]),
    dict(name="rise", zoom=1.14, push=0.07, drift=[0.0, -0.045]),
]
TIGHT = 0.22      # extra zoom of the close framing used for every second setup of a long run
MAX_SETUP = 8.0   # seconds before the same image cuts to a different framing
BEAT_SETUP = 2.7


def build_shots(ep, script, sel, silent_ok):
    """Timeline -> clips. Consecutive shots of the same image (also across scenes) form a run
    with ONE continuous camera move, so nothing jumps back. A run longer than MAX_SETUP is
    split into setups that alternate wide / close framing (a real cut, not a jump).
    Each clip renders its own time window of its setup's move (`range` in shot.json)."""
    shots, skipped = [], []
    timeline = []   # (scene, sh, dur, beat)
    scene_D = {}
    for i, sc in enumerate(script["scenes"], 1):
        if sc.get("skip"):
            continue
        base = sc["shot"]
        D = scene_duration(ep, i, sc, silent_ok)
        if D is None:
            skipped.append((i, "no audio")); continue
        seq = [dict(base, **x) for x in base["seq"]] if base.get("seq") else [dict(base)]
        for x in seq: x.pop("seq", None)
        missing = [x["image"] for x in seq if not has_layers(ep, x["image"])]
        if missing:
            skipped.append((i, f"no layers for {missing}")); continue
        wts = [x.get("w", 1.0) for x in seq]
        beat = sc.get("style") in ("beat", "hook")
        for x, wt in zip(seq, wts):
            timeline.append((i, x, D * wt / sum(wts), beat))
        scene_D[i] = D

    runs = []
    for item in timeline:
        if runs and runs[-1][-1][1]["image"] == item[1]["image"]:
            runs[-1].append(item)
        else:
            runs.append([item])

    move_n = 0
    pieces = {}   # scene -> list of piece configs in order
    for run in runs:
        T = sum(d for _, _, d, _ in run)
        beat = any(bt for *_, bt in run)
        # one setup per run: cutting within the same image reads as a jump, so never do it;
        # a longer run gets a longer travel instead (up to 1.5x)
        m = 1
        L = T
        run_amp = MOTION * min(1.5, max(1.0, T / 7.0)) * RHYTHM.get(script["scenes"][run[0][0] - 1]["speaker"], 1.0)
        cam = run[0][1]   # one aim point / move for the whole run (scenes may differ)
        # setup boundaries and scene boundaries both cut the run into pieces
        t = 0.0
        for (i, sh, d, _) in run:
            t0, t1 = t, t + d
            cuts = sorted({t0, t1, *[k * L for k in range(1, m) if t0 < k * L < t1]})
            for c0, c1 in zip(cuts, cuts[1:]):
                j = min(m - 1, int((c0 + 1e-6) // L))
                pieces.setdefault(i, []).append(dict(sh=dict(sh, focal=cam["focal"], motion=cam.get("motion", 1.0) * run_amp),
                                                     dur=c1 - c0, setup=move_n + j, tight=(j % 2 == 1),
                                                     rng=[(c0 - j * L) / L, (c1 - j * L) / L], toff=c0 - j * L,
                                                     beat=beat))
            t = t1
        move_n += m

    for i, plist in pieces.items():
        if sel and i not in sel:
            continue
        sc = script["scenes"][i - 1]
        t_in = 0.0
        for k, pc in enumerate(plist):
            sh, key = pc["sh"], pc["sh"]["image"]
            mv = MOVES[pc["setup"] % len(MOVES)]
            amp = sh.get("motion", 1.0) * (1.25 if pc["beat"] else 1.0)
            z = mv["zoom"] + (TIGHT if pc["tight"] else 0.0)
            fx, fy = sh["focal"]
            cfg = dict(duration=round(pc["dur"], 3), fps=FPS, size=[W, H], focal=[fx, fy],
                       base_zoom=round(z, 3), push=round(mv["push"] * amp, 3),
                       drift=[round(v * amp, 4) for v in mv["drift"]],
                       range=[round(pc["rng"][0], 4), round(pc["rng"][1], 4)], t_offset=round(pc["toff"], 3))
            fx = dict(script.get("fxmap", {}).get(key, FXMAP.get(key, {})))   # per-episode override first
            fx.update(sc.get("fx", {}).get(key, sc.get("fx", {}).get("*", {})))
            for nm in ("enter", "exit"):
                fx.pop(nm, None)
            if k == 0 and sc.get("enter"): fx["enter"] = sc["enter"]
            if k == len(plist) - 1 and sc.get("exit"): fx["exit"] = sc["exit"]
            # key words are shown in gold only; the zoom punch on them was dropped (felt like a jolt)
            if "vertigo" in fx: cfg["base_zoom"] = round(cfg["base_zoom"] + fx["vertigo"].get("amount", 0.16), 3)
            if fx: cfg["fx"] = fx
            t_in += pc["dur"]
            st = STYLE.get(key, dict(grade="warm", dust=WARMDUST, sun=None))
            grade = sh.get("grade", st["grade"])
            if sc.get("style") == "hook" and key != "manuscript_red" and not key.startswith("cu_") and "grade" not in sh:
                grade = "red"
            cfg["grade"] = GRADES[grade]
            if st.get("dust"): cfg["dust"] = st["dust"]
            if st.get("sun"): cfg["sun"] = st["sun"]
            fd = "filled/" if (ep / "layers" / key / "filled").exists() else ""
            present = [n_ for n_ in ("L0_sky", "L1_far", "L2_mid", "L3_front")
                       if (ep / "layers" / key / f"{n_}.{'jpg' if n_ == 'L0_sky' else 'png'}").exists()]
            two = present == ["L0_sky", "L2_mid"]   # plate + subject: separate them more
            cfg["layers"] = [
                {"file": f"../../layers/{key}/{fd}{n_}.{'jpg' if n_ == 'L0_sky' else 'png'}",
                 "depth": ({"L0_sky": 0.15, "L2_mid": 1.0}[n_] if two else DEPTH[n_])}
                for n_ in present
            ]
            sd = ep / "shots" / f"{i:02d}_{k}"
            sd.mkdir(parents=True, exist_ok=True)
            txt = json.dumps(cfg, indent=1)
            f = sd / "shot.json"
            if not f.exists() or f.read_text(encoding="utf-8") != txt:
                f.write_text(txt, encoding="utf-8", newline="\n")
                (sd / "clip.mp4").unlink(missing_ok=True)
            shots.append(dict(scene=i, k=k, dir=sd, dur=pc["dur"]))
        for old in (ep / "shots").glob(f"{i:02d}_*"):
            if int(old.name.split("_")[1]) >= len(plist):
                import shutil; shutil.rmtree(old)
    # scenes that are skipped now leave no clips behind
    for old in (ep / "shots").glob("*_*"):
        if int(old.name.split("_")[0]) not in pieces and not sel:
            import shutil; shutil.rmtree(old)
    return shots, skipped


def render_shot(s):
    out = s["dir"] / "clip.mp4"
    meta = s["dir"] / "shot.json"
    if out.exists():
        return out
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "parallax.py"), str(meta), "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print("FAIL", s["dir"], r.stderr[-400:], file=sys.stderr)
        return None
    print("done", s["dir"].name, flush=True)
    return out


# ------------------------------------------------------------------ overlays

def font(w, size): return ImageFont.truetype(font_path(VZ.format(w)), size)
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
    f = font("Bold", 44)
    badge = f"{CFG['series_title']}  ·  {script['subtitle']}"
    bw = int(tw(d, badge, f)) + 70
    im.alpha_composite(panel((bw, 84), 42, INK + (170,), GOLD, 3), (56, 210))
    put(d, badge, f, 56 + bw / 2, 222, GOLD)
    return im


def groups_of(text):
    # a «quoted title» stays in one subtitle group (split, its guillemets land in different groups)
    words = re.findall(r"\S*«[^»]*»\S*|\S+", text)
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


SUB_Y = CFG["video"].get("sub_y", 1250)   # top of the subtitle strip (text starts ~90 px lower)


GOLD = (255, 214, 120)


def sub_image(speaker, text, color=(255, 255, 255)):
    im = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font("Black", 92)
    lines = wrap(d, text, f, W - 280)
    y = 90
    if speaker != "narrator":
        name, col = SPEAKERS[speaker]
        nf = font("Bold", 48)
        nw = int(tw(d, name, nf)) + 64
        im.alpha_composite(panel((nw, 72), 36, col + (255,)), ((W - nw) // 2, 0))
        put(d, name, nf, W / 2, 7, INK)
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    yy = y
    for ln in lines:
        put(sd, ln, f, W / 2 + 4, yy + 8, (0, 0, 0, 200), 8, (0, 0, 0, 200)); yy += 120
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(shadow)
    d = ImageDraw.Draw(im)
    for ln in lines:
        put(d, ln, f, W / 2, y, color, 7, (8, 10, 16)); y += 120
    return im


def card_image(card, text):
    """Cards start at y=300 so Instagram's top bar never covers them; sizes read on a phone."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = card["type"]
    Y0 = 300
    if t == "hook":
        f = font("Black", 118)
        lines = wrap(d, card["fa"], f, W - 120)
        y = 760 - len(lines) * 165 // 2
        for ln in lines:
            put(d, ln, f, W / 2, y, (255, 255, 255), 9, (8, 8, 10)); y += 165
    elif t == "title":
        ar = ImageFont.truetype(NASKH, 190)
        put(d, card["ar"], ar, W / 2, 560, IVORY, 7, INK)
        d.line([(W / 2 - 180, 860), (W / 2 + 180, 860)], fill=GOLD, width=5)
        put(d, card["fa"], font("Bold", 60), W / 2, 895, GOLD, 5, INK)
        en = font("Medium", 34)
        e = card["en"]
        x = W / 2 - sum(d.textlength(c, font=en) + 7 for c in e) / 2
        for c in e:
            d.text((x, 1000), c, font=en, fill=(225, 225, 232)); x += d.textlength(c, font=en) + 7
    elif t == "cast":
        order = ["hooshyar", "mohandes", "doctor", "fahimi"]
        label = {"hooshyar": "آقای هوشیار", "mohandes": "آقای مهندس", "doctor": "دکتر امامی", "fahimi": "آقای فهیمی"}
        pw, ph = 820, 70 + len(order) * 118
        x0 = (W - pw) // 2
        im.alpha_composite(panel((pw, ph), 40, INK + (215,), GOLD, 3), (x0, Y0))
        f = font("Bold", 62)
        for n, sp in enumerate(order):
            col = SPEAKERS[sp][1]
            cy = Y0 + 62 + n * 118 + 30
            d.ellipse([x0 + pw - 104, cy - 2, x0 + pw - 68, cy + 34], fill=col)
            d.text((x0 + pw - 140 - tw(d, label[sp], f), cy - 30), label[sp], font=f, fill=IVORY,
                   direction="rtl", language="fa")
    elif t == "claim":
        f = font("Black", 66)
        lines = wrap(d, card["fa"], f, W - 240)
        ph = len(lines) * 104 + 150
        im.alpha_composite(panel((W - 100, ph), 36, INK + (225,), RED, 5), (50, Y0))
        lf = font("Bold", 36)
        lw = int(tw(d, "ادعا", lf)) + 60
        im.alpha_composite(panel((lw, 64), 32, RED + (255,)), ((W - lw) // 2, Y0 - 32))
        put(d, "ادعا", lf, W / 2, Y0 - 26, (255, 255, 255))
        body = card["fa"].split(":", 1)[-1].strip()
        lines = wrap(d, body, f, W - 240)
        for n, ln in enumerate(lines):
            put(d, ln, f, W / 2, Y0 + 60 + n * 104, IVORY)
    elif t == "define":
        im.alpha_composite(panel((W - 160, 300), 40, INK + (220,), GOLD, 4), (80, Y0))
        lf = font("Bold", 36)
        lw = int(tw(d, "اصطلاح", lf)) + 60
        im.alpha_composite(panel((lw, 64), 32, GOLD + (255,)), ((W - lw) // 2, Y0 - 32))
        put(d, "اصطلاح", lf, W / 2, Y0 - 26, INK)
        put(d, card["fa"], font("Black", 150), W / 2, Y0 + 40, IVORY, 4, INK)
    elif t == "source":
        f = font("Bold", 52)
        txt = "منبع:  " + card["fa"].translate(FA)
        w = int(tw(d, txt, f)) + 100
        im.alpha_composite(panel((w, 100), 50, INK + (220,), GOLD, 4), ((W - w) // 2, Y0))
        put(d, txt, f, W / 2, Y0 + 16, GOLD)
    elif t == "arabic":
        compact = card.get("compact", False)
        f = ImageFont.truetype(NASKH, 52 if compact else 80)
        lines = wrap(d, card["ar"], f, W - (160 if compact else 220))
        step = 90 if compact else 150
        ph = len(lines) * step + (106 if compact else 150)
        im.alpha_composite(panel((W - 100, ph), 40, INK + (225,), GOLD, 4), (50, Y0))
        yy = Y0 + (15 if compact else 40)
        for ln in lines:
            put(d, ln, f, W / 2, yy, GOLD, 0); yy += step
        put(d, card["fa"].translate(FA), font("Medium", 40), W / 2, yy + 10, (210, 210, 220))
    elif t == "summary":
        tail = text.split(":", 1)[-1]
        pts = card.get("points") or [re.sub(r"^و\s+", "", p.strip().rstrip(".")) for p in tail.split("،")]
        compact = card.get("compact", False)
        f = font("Bold", 49 if compact else 64)
        rows = [wrap(d, p, f, W - (240 if compact else 300)) for p in pts]
        step, gap = (79, 22) if compact else (96, 44)
        ph = sum(len(r) * step + gap for r in rows) + 80
        im.alpha_composite(panel((W - 100, ph), 40, INK + (225,), GOLD, 4), (50, Y0))
        yy = Y0 + 44
        for r in rows:
            d.ellipse([W - 140, yy + 30, W - 106, yy + 64], fill=GOLD)
            for ln in r:
                d.text((W - 170 - tw(d, ln, f), yy), ln, font=f, fill=IVORY, direction="rtl", language="fa")
                yy += step
            yy += gap
    elif t == "next" and card.get("compact"):
        im.alpha_composite(panel((W - 100, 340), 40, INK + (225,), GOLD, 4), (50, Y0))
        put(d, "ذخیره کن", font("Black", 84), W / 2, Y0 + 12, GOLD)
        put(d, "تا قسمت بعد رو از دست ندی", font("Medium", 44), W / 2, Y0 + 135, IVORY)
        d.line([(210, Y0 + 218), (W - 210, Y0 + 218)], fill=GOLD, width=3)
        put(d, card["fa"], font("Bold", 47), W / 2, Y0 + 238, IVORY)
    elif t == "next":
        im.alpha_composite(panel((W - 100, 640), 44, INK + (225, ), GOLD, 4), (50, Y0))
        put(d, "ذخیره کن", font("Black", 140), W / 2, Y0 + 40, GOLD, 5, INK)
        put(d, "تا قسمت بعد رو از دست ندی", font("Medium", 50), W / 2, Y0 + 240, IVORY)
        d.line([(W / 2 - 240, Y0 + 340), (W / 2 + 240, Y0 + 340)], fill=GOLD, width=3)
        for n, ln in enumerate(wrap(d, card["fa"], font("Bold", 58), W - 220)):
            put(d, ln, font("Bold", 58), W / 2, Y0 + 380 + n * 88, IVORY)
    return im


# ------------------------------------------------------------------ compose

def run(cmd, tries=3):
    if cmd[0] == "ffmpeg":
        cmd = [cmd[0], "-nostdin", *cmd[1:]]
    for t in range(tries):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300)
            break
        except subprocess.TimeoutExpired:
            print("  ffmpeg timed out, retrying", flush=True)
    else:
        raise SystemExit("ffmpeg kept timing out")
    if r.returncode:
        raise SystemExit(r.stderr[-2500:])


LIGHT = "0xFFE6B4"   # colour of the light transition


def compose_scene(ep, i, sc, script, D, frame_png, tmp, prev=None):
    clips = sorted((ep / "shots").glob(f"{i:02d}_*/clip.mp4"), key=lambda c: int(c.parent.name.split("_")[1]))
    lst = tmp / f"l{i:02d}.txt"
    lst.write_text("".join(f"file '{Path(c).as_posix()}'\n" for c in clips), encoding="utf-8", newline="\n")
    audio = ep / "audio" / f"{i:02d}.wav"

    timed = []
    for g, t0, t1 in sub_timing(ep, i, sc, D):
        p = tmp / f"s{i:02d}_{len(timed)}.png"
        hit = any(w in g for w in sc.get("punch", []))
        sub_image(sc["speaker"], g, GOLD if hit else (255, 255, 255)).save(p)
        timed.append((p, t0, t1))

    if sc.get("card", {}).get("type") in ("title", "hook") and not sc["card"].get("dur"):
        timed = []   # the card already says it; no duplicate subtitle

    inputs = ["-f", "concat", "-safe", "0", "-i", str(lst), "-loop", "1", "-framerate", str(FPS), "-i", str(frame_png)]
    chain = [f"[0:v]fps={FPS},tpad=stop_mode=clone:stop_duration=1,trim=duration={D:.3f},setpts=PTS-STARTPTS[v0]",
             "[v0][1:v]overlay=0:0:shortest=0[v1]"]
    last, idx = "v1", 2
    if sc.get("tin") == "page" and prev:
        # the previous picture turns away like a page (to the right, as a Persian book does)
        pg = tmp / f"pg{i:02d}.png"
        run(["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.1", "-i", str(prev), "-frames:v", "1", "-update", "1", str(pg)])
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "0.7", "-i", str(pg)]
        chain.append(f"[{idx}:v]format=rgba,colorchannelmixer=aa=1,fade=t=out:st=0.35:d=0.3:alpha=1[pg]")
        chain.append(f"[{last}][pg]overlay=x='{W}*pow(min(t/0.6,1),1.8)':y=0:eof_action=pass:shortest=0[vp]")
        last = "vp"; idx += 1
    fades = []
    if sc.get("tin") == "light":
        fades.append(f"fade=t=in:st=0:d=0.45:color={LIGHT}")
    if sc.get("tout") == "light":
        fades.append(f"fade=t=out:st={D - 0.3:.3f}:d=0.3:color={LIGHT}")
    if fades:
        chain.append(f"[{last}]{','.join(fades)}[vf]"); last = "vf"
    if sc.get("card"):
        p = tmp / f"c{i:02d}.png"
        card_image(sc["card"], sc["text"]).save(p)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(p)]
        wo = ""
        if sc["card"]["type"] in ("source", "arabic"):
            wo = f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*clip((X-{W}*(1-T/1.4))/60,0,1)',"
        chain.append(f"[{idx}:v]format=rgba,{wo}fade=t=in:st={0 if sc["card"]["type"] == "hook" else 0.15}:d={0.01 if sc["card"]["type"] == "hook" else 0.3}:alpha=1,fade=t=out:st={min(D, sc["card"].get("dur", D)) - 0.35:.2f}:d=0.3:alpha=1[cd]")
        chain.append(f"[{last}][cd]overlay=0:0:shortest=0[vc]"); last = "vc"; idx += 1
    for j, (p, a, b) in enumerate(timed):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(p)]
        chain.append(f"[{last}][{idx}:v]overlay=0:{SUB_Y}:enable='between(t,{a:.3f},{b:.3f})':shortest=0[sb{j}]")
        last = f"sb{j}"; idx += 1
    chain.append(f"[{last}]format=yuv420p[v]")
    if audio.exists():
        inputs += ["-i", str(audio)]
        chain.append(f"[{idx}:a]aresample=48000,{stretch_filter(tempo_of(ep, sc))},loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000,apad=whole_dur={D:.3f},atrim=0:{D:.3f},"
                     f"afade=t=in:d=0.04[a]")
    else:
        inputs += ["-f", "lavfi", "-t", f"{D:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
        chain.append(f"[{idx}:a]anull[a]")
    out = tmp / f"scene_{i:02d}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]",
         "-t", f"{D:.3f}", "-r", str(FPS), *video_codec_args(22, "9M"),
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
            if sc.get("skip"):
                continue
            if sel and i not in sel:
                continue
            D = scene_duration(ep, i, sc, silent_ok)
            if D is None or not list((ep / "shots").glob(f"{i:02d}_*/clip.mp4")):
                print(f"scene {i:02d}: skipped (no clip or audio)"); continue
            print(f"scene {i:02d} {D:.1f}s", flush=True)
            segs.append(compose_scene(ep, i, sc, script, D, frame_png, tmp, segs[-1] if segs else None))
        lst = tmp / "all.txt"
        lst.write_text("".join(f"file '{Path(s).as_posix()}'\n" for s in segs), encoding="utf-8", newline="\n")
        music = ROOT / "assets" / "music.mp3"
        joined = tmp / "joined.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
        # scene start times -> whoosh at every cut between scenes
        starts, t = [], 0.0
        for sg in segs:
            starts.append(t)
            t += float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                       str(sg)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout)
        total = t
        whoosh = tmp / "whoosh.wav"   # filtered noise swell, made here (no download)
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=d=0.7:c=brown:a=0.6:r=48000",
             "-af", "highpass=f=120,lowpass=f=1600,afade=t=in:d=0.45:curve=exp,afade=t=out:st=0.45:d=0.25,"
                    f"volume={CFG['video'].get('whoosh_volume', 0.18)}",
             "-ac", "2", str(whoosh)])
        cuts = [x for x in starts[1:]]
        ins = ["-i", str(joined)]
        flt = []
        mix = ["[voice]"]
        flt.append("[0:a]aresample=48000,asplit=2[voice][key]")
        if music.exists():
            ins += ["-stream_loop", "-1", "-i", str(music)]
            flt.append(f"[1:a]aresample=48000,atrim=0:{total:.3f},volume={CFG['video'].get('music_volume', 0.12)},"
                       f"afade=t=in:d=1.5,afade=t=out:st={max(0, total - 2.5):.3f}:d=2.5[mraw]")
            flt.append("[mraw][key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=450[music]")
            mix.append("[music]")
        else:
            flt.append("[key]anullsink")
        wi = 2 if music.exists() else 1
        for n, c in enumerate(cuts):
            ins += ["-i", str(whoosh)]
            flt.append(f"[{wi + n}:a]adelay={max(0, int((c - 0.45) * 1000))}:all=1[w{n}]")
            mix.append(f"[w{n}]")
        flt.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.84:level=disabled[a]")
        run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt),
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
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
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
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
