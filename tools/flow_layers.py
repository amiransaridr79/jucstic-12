#!/usr/bin/env python3
"""Split episode images into depth layers with `gflow image layers` (layers only; the
user allowed gflow for this one step). The layer files get a 403 on gflow's own download,
so the layers are collected from the Flow page through Chrome afterwards.

Usage: python3 tools/flow_layers.py episodes/01 [--gap 60] [--only a,b]
Log: episodes/NN/layers_log.json {key: {"exit": n, "time": ...}}
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import env, gflow_bin

HINT = ("Split into 4 depth layers from back to front: sky or far background; "
        "mid-distance scenery; main subject and objects close to the camera; foreground elements nearest the camera")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--gap", type=int, default=60); ap.add_argument("--only")
    a = ap.parse_args()
    ep = Path(a.episode_dir).resolve(); e = env()
    log_p = ep / "layers_log.json"
    log = json.loads(log_p.read_text(encoding="utf-8")) if log_p.exists() else {}
    only = set(a.only.split(",")) if a.only else None
    keys = [p.stem for p in sorted((ep / "images").glob("*.jpg")) if p.stem not in log and (not only or p.stem in only)]
    first = True
    for k in keys:
        if not first: time.sleep(a.gap)
        first = False
        out = ep / "layers" / k; out.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([gflow_bin(), "image", "layers", str(ep / "images" / f"{k}.jpg"), "--prompt", HINT,
                            "--project", e["GFLOW_PROJECT"], "--profile", e["GFLOW_PROFILE"],
                            "--out-dir", str(out), "--json"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "GFLOW_CLI_UPDATE_CHECK": "0"})
        log[k] = {"exit": r.returncode, "files": len(list(out.glob("*"))), "t": time.strftime("%H:%M:%S")}
        log_p.write_text(json.dumps(log, indent=1), encoding="utf-8", newline="\n")
        print(k, log[k], flush=True)
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
