#!/usr/bin/env python3
"""Gemini TTS for an episode script: one WAV per scene, cached.

Usage: python3 tools/tts.py episodes/01 [--force] [--only 3]
Key and model come from the project's .env; voices from config.json.
"""
import argparse, base64, json, sys, time, urllib.error, urllib.request, wave
from pathlib import Path
from config import api_keys, env, settings

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"


def synth(text, spk, keys, model, prompt=None):
    # director's notes are kept apart from the transcript so the model never reads them aloud
    style = spk.get("style") or spk["direction"]
    prompt = prompt or ("Read ONLY the transcript below, in natural conversational Persian (Farsi). "
              "Do not read these notes aloud.\n"
              f"Voice and style: {style}\n\nTRANSCRIPT:\n{text}")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": spk["voice"]}}},
        },
    }
    data = {}
    ki = 0
    exhausted = 0   # consecutive 429s across different keys
    for attempt in range(40):
        key = keys[ki % len(keys)]
        req = urllib.request.Request(API.format(m=model), data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            return base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        except urllib.error.HTTPError as e:
            full = e.read().decode(errors="replace")
            msg = full[:300]
            if e.code == 429 and "PerDay" in full and len(keys) == 1:
                raise SystemExit("daily quota used up on this key (free tier: 10 requests/day/project)")
            if e.code == 429 and len(keys) > 1:
                exhausted += 1
                ki += 1
                if exhausted < len(keys):
                    print(f"  429 on key #{(ki - 1) % len(keys) + 1}, switching to key #{ki % len(keys) + 1}", file=sys.stderr)
                    continue
                exhausted = 0   # every key is limited: wait, then go round again
            if e.code in (429, 500, 503) and attempt < 39:
                wait = min(120, 20 * (1 + attempt // max(1, len(keys))))
                print(f"  HTTP {e.code}, retry in {wait}s", file=sys.stderr)
                time.sleep(wait); continue
            raise SystemExit(f"TTS failed: HTTP {e.code}: {msg}")
        except (KeyError, IndexError):
            if attempt < 5:
                time.sleep(5); continue
            raise SystemExit(f"TTS returned no audio: {json.dumps(data)[:300]}")


BATCH_PROMPT = ("Read ONLY the numbered lines below, in natural conversational Persian (Farsi), one after another. "
                "Do not read the numbers or these notes aloud. Leave a clear silent pause of two full seconds "
                "after every line.\nVoice and style: {style}\n\nLINES:\n{lines}")


def split_take(pcm, n, weights, rate=24000):
    """Cut one recorded take into n lines at the n-1 longest silences, in time order.
    Returns a list of PCM chunks, or None if the cut does not fit the text lengths."""
    import array
    a = array.array("h", pcm)
    win = rate // 50                      # 20 ms frames
    quiet = [max(abs(x) for x in a[i:i + win]) < 500 for i in range(0, len(a), win)]
    runs, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if j - i >= 20 and i > 0 and j < len(quiet):      # >= 0.4 s, inside the take
                runs.append((j - i, i, j))
            i = j
        else:
            i += 1
    if len(runs) < n - 1:
        return None
    # pick the n-1 pauses whose parts best follow the text lengths (dynamic programming)
    import math
    mids = sorted((i + j) // 2 for _, i, j in runs)
    total = len(a) // win
    tw = float(sum(weights))
    def cost(lo, hi, w):
        r = ((hi - lo) / total) / (w / tw)
        return math.log(max(r, 1e-3)) ** 2
    INF = 1e18
    best = {}   # (k, idx) -> (cost, prev)
    for idx, m in enumerate(mids):
        best[(1, idx)] = (cost(0, m, weights[0]), None)
    for k in range(2, n):
        for idx, m in enumerate(mids):
            for pj in range(idx):
                if (k - 1, pj) in best:
                    c = best[(k - 1, pj)][0] + cost(mids[pj], m, weights[k - 1])
                    if (k, idx) not in best or c < best[(k, idx)][0]:
                        best[(k, idx)] = (c, pj)
    fin = None
    for idx, m in enumerate(mids):
        if (n - 1, idx) in best:
            c = best[(n - 1, idx)][0] + cost(m, total, weights[n - 1])
            if fin is None or c < fin[0]:
                fin = (c, idx)
    if fin is None:
        return None
    cuts, k, idx = [], n - 1, fin[1]
    while idx is not None:
        cuts.append(mids[idx]); idx = best[(k, idx)][1]; k -= 1
    cuts = sorted(cuts)
    bounds = [0] + [c * win for c in cuts] + [len(a)]
    parts = [a[bounds[k]:bounds[k + 1]] for k in range(n)]
    tot_len, tot_w = sum(len(p) for p in parts), sum(weights)
    for p, w in zip(parts, weights):
        r = (len(p) / tot_len) / (w / tot_w)
        if r < 0.5 or r > 2.0:
            return None
    out = []
    for p in parts:                       # trim long silence at both ends, keep 0.15 s
        b = p.tobytes()
        out.append(trim(b, rate))
    return out


def strip_junk(a, rate=24000):
    """The TTS output sometimes ends with ~0.2 s of near full-scale junk (heard as a hiss/crackle).
    Cut from the first near-clipping 10 ms window in the last 0.5 s onward."""
    win = rate // 100
    # a lone 10 ms click at the very start
    while len(a) > 3 * win and max(abs(x) for x in a[:win]) >= 29000 and max(abs(x) for x in a[win:2 * win]) < 0.6 * max(abs(x) for x in a[:win]):
        a = a[win:]
    start = max(0, len(a) - rate // 2)
    for i in range(start, len(a), win):
        if max(abs(x) for x in a[i:i + win] or [0]) >= 29000:
            return a[:i]
    return a


def trim(pcm, rate=24000, keep=0.15):
    import array
    a = strip_junk(array.array("h", pcm), rate)
    win = rate // 100
    loud = [k for k in range(0, len(a), win) if max(abs(x) for x in a[k:k + win] or [0]) >= 500]
    if not loud:
        return pcm
    # drop a short stray burst (< 0.6 s) cut off from the line by a pause >= 0.6 s, at either end
    gap, short = int(0.6 * rate), int(0.6 * rate)
    def blocks(idx):
        out, st = [], idx[0]
        for p, q in zip(idx, idx[1:]):
            if q - p > gap:
                out.append((st, p)); st = q
        out.append((st, idx[-1])); return out
    bl = blocks(loud)
    while len(bl) > 1 and bl[-1][1] - bl[-1][0] < short:
        bl.pop()
    while len(bl) > 1 and bl[0][1] - bl[0][0] < short:
        bl.pop(0)
    loud = [bl[0][0], bl[-1][1]]
    s = max(0, loud[0] - int(keep * rate)); e = min(len(a), loud[-1] + win + int(keep * rate))
    return a[s:e].tobytes()


def write_wav(path, pcm, rate=24000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", type=int, help="1-based scene number")
    ap.add_argument("--model", help="override GEMINI_TTS_MODEL from .env")
    ap.add_argument("--batch", type=int, default=0, help="lines per request (one take per character, split at pauses)")
    ap.add_argument("--speakers", help="comma list: only these characters (run one process per key in parallel)")
    a = ap.parse_args()
    who = set(a.speakers.split(",")) if a.speakers else None
    keys = api_keys()
    cfg = settings()
    # one fixed model for the whole series, so a character's voice never changes
    model = a.model or cfg.get("tts_model") or env().get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    speakers = settings()["speakers"]
    ep = Path(a.episode_dir)
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    out = ep / "audio"; out.mkdir(exist_ok=True)
    if a.batch:
        return run_batches(a, script, speakers, keys, model, out, who)
    for i, sc in enumerate(script["scenes"], 1):
        if a.only and i != a.only:
            continue
        if who and sc["speaker"] not in who:
            continue
        f = out / f"{i:02d}.wav"
        if f.exists() and not a.force:
            continue
        print(f"[{i:02d}] {sc['speaker']}")
        spk = speakers[sc["speaker"]]
        # each character always uses its own key (config.json speakers.<name>.key); no switching
        own = [keys[spk["key"] - 1]] if spk.get("key") and spk["key"] <= len(keys) else keys
        write_wav(f, trim(synth(sc["text"], spk, own, model)))
    print("done")


def run_batches(a, script, speakers, keys, model, out, who):
    todo = {}
    for i, sc in enumerate(script["scenes"], 1):
        if (out / f"{i:02d}.wav").exists() and not a.force:
            continue
        if who and sc["speaker"] not in who:
            continue
        todo.setdefault(sc["speaker"], []).append((i, sc["text"]))
    takes = out.parent / "audio_takes"; takes.mkdir(exist_ok=True)
    for name, items in todo.items():
        spk = speakers[name]
        own = [keys[spk["key"] - 1]] if spk.get("key") and spk["key"] <= len(keys) else keys
        chunks, cur = [], []
        for it in items:
            if cur and (len(cur) >= a.batch or sum(len(t) for _, t in cur) + len(it[1]) > 700):
                chunks.append(cur); cur = []
            cur.append(it)
        if cur:
            chunks.append(cur)
        for ch in chunks:
            ids = [i for i, _ in ch]
            print(f"[{name}] scenes {ids}", flush=True)
            if len(ch) == 1:
                write_wav(out / f"{ids[0]:02d}.wav", trim(synth(ch[0][1], spk, own, model))); continue
            lines = "\n".join(f"{k}. {t}" for k, (_, t) in enumerate(ch, 1))
            prompt = BATCH_PROMPT.format(style=spk.get("style") or spk["direction"], lines=lines)
            pcm = synth("", spk, own, model, prompt=prompt)
            tag = "_".join(f"{i:02d}" for i in ids)
            write_wav(takes / f"{name}_{tag}.wav", pcm)
            parts = split_take(pcm, len(ch), [len(t) for _, t in ch])
            if not parts:
                print(f"  could not split the take cleanly; kept {takes.name}/{name}_{tag}.wav", flush=True)
                continue
            for i, part in zip(ids, parts):
                write_wav(out / f"{i:02d}.wav", part)
            print("  ok " + " ".join(f"{i:02d}:{len(p) / 48000:.1f}s" for i, p in zip(ids, parts)), flush=True)
    print("done")


if __name__ == "__main__":
    main()
