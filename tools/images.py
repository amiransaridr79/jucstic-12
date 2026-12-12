#!/usr/bin/env python3
"""Generate an episode's images with the Gemini API, cached.

Usage: python3 tools/images.py episodes/01 [--force] [--only night]
Key and model come from the project's .env; style from config.json.
"""
import argparse, base64, json, sys, time, urllib.error, urllib.request
from pathlib import Path
from config import api_key, env, settings

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"


def generate(prompt, key, model, cfg):
    body = {"contents": [{"parts": [{"text": cfg["image_style"] + prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": cfg["image_aspect"]}}}
    req = urllib.request.Request(API.format(m=model), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    data = {}
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            for p in data["candidates"][0]["content"]["parts"]:
                if "inlineData" in p:
                    return base64.b64decode(p["inlineData"]["data"])
            raise KeyError("no image part")
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 503) and attempt < 5:
                time.sleep(20 * (attempt + 1)); continue
            raise SystemExit(f"Image failed: HTTP {e.code}: {msg}")
        except (KeyError, IndexError):
            if attempt < 5:
                time.sleep(5); continue
            raise SystemExit(f"No image returned: {json.dumps(data)[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    key = api_key()
    model = env().get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    cfg = settings()
    ep = Path(a.episode_dir)
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    out = ep / "images"; out.mkdir(exist_ok=True)
    for name, prompt in script["images"].items():
        if a.only and name != a.only:
            continue
        f = out / f"{name}.png"
        if f.exists() and not a.force:
            continue
        print(f"[{name}]", file=sys.stderr)
        f.write_bytes(generate(prompt, key, model, cfg))
    print("done")


if __name__ == "__main__":
    main()
