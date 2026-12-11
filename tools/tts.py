#!/usr/bin/env python3
"""Gemini TTS for an episode script: one WAV per scene, cached.

Usage: python3 tools/tts.py episodes/01 [--force] [--only 3]
Key and model come from the project's .env; voices from config.json.
"""
import argparse, base64, json, sys, time, urllib.error, urllib.request, wave
from pathlib import Path
from config import api_keys, env, settings

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"


def synth(text, spk, keys, model):
    prompt = f"این متن را {spk['direction']} بخوان:\n{text}"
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
            msg = e.read().decode(errors="replace")[:300]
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


def write_wav(path, pcm, rate=24000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", type=int, help="1-based scene number")
    ap.add_argument("--model", help="override GEMINI_TTS_MODEL from .env")
    a = ap.parse_args()
    keys = api_keys()
    print(f"{len(keys)} API key(s) loaded")
    model = a.model or env().get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    speakers = settings()["speakers"]
    ep = Path(a.episode_dir)
    script = json.loads((ep / "script.json").read_text())
    out = ep / "audio"; out.mkdir(exist_ok=True)
    for i, sc in enumerate(script["scenes"], 1):
        if a.only and i != a.only:
            continue
        f = out / f"{i:02d}.wav"
        if f.exists() and not a.force:
            continue
        print(f"[{i:02d}] {sc['speaker']}")
        write_wav(f, synth(sc["text"], speakers[sc["speaker"]], keys, model))
    print("done")


if __name__ == "__main__":
    main()
