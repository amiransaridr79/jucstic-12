"""Two-layer parallax from Flow edits (Chrome fallback when gflow layers fail).

episodes/NN/edits/<key>_plate.jpg  -> layers/<key>/L0_sky.jpg   (empty background)
episodes/NN/edits/<key>_green.jpg  -> layers/<key>/L2_mid.png   (subject, green keyed out)

usage: python3 tools/green_layers.py episodes/01 [--only a,b]
"""
import argparse, subprocess
from pathlib import Path
from PIL import Image

KEY = "chromakey=0x00FF00:0.22:0.10,despill=type=green:mix=0.6:expand=0.2,format=rgba"


def build(ep: Path, k: str):
    src = Image.open(ep / "images" / f"{k}.jpg")
    out = ep / "layers" / k
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*"):
        if f.is_file():
            f.unlink()
    Image.open(ep / "edits" / f"{k}_plate.jpg").convert("RGB").resize(src.size, Image.LANCZOS).save(out / "L0_sky.jpg", quality=92)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ep / "edits" / f"{k}_green.jpg"),
                    "-vf", f"scale={src.width}:{src.height},{KEY}", str(out / "L2_mid.png")], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--only")
    a = ap.parse_args()
    ep = Path(a.episode_dir)
    only = set(a.only.split(",")) if a.only else None
    for g in sorted((ep / "edits").glob("*_green.jpg")):
        k = g.stem[:-6]
        if only and k not in only:
            continue
        if not (ep / "edits" / f"{k}_plate.jpg").exists():
            print(k, "no plate yet"); continue
        build(ep, k); print(k, "ok")


if __name__ == "__main__":
    main()
