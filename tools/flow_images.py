#!/usr/bin/env python3
"""Generate an episode's images with Google Flow (gflow CLI), slowly paced, cached.

Usage: python3 tools/flow_images.py episodes/01 [--wait-first 1800] [--only night]
Profile, project, model and gflow path come from the project's .env;
style from config.json. Stops at the first WAF 403 instead of retrying,
as gflow's account-safety guide advises.
"""
import argparse, json, os, random, subprocess, sys, time
from pathlib import Path
from config import ROOT, env, gflow_bin, settings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir"); ap.add_argument("--only")
    ap.add_argument("--wait-first", type=int, default=0, help="seconds to cool down before the first request")
    ap.add_argument("--gap", default="60-120", help="seconds between requests, min-max")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    e, cfg = env(), settings()
    gflow = gflow_bin()
    profile, project = e.get("GFLOW_PROFILE", "main"), e.get("GFLOW_PROJECT")
    model = e.get("GFLOW_IMAGE_MODEL", "nano3")
    if not project:
        raise SystemExit("GFLOW_PROJECT در .env خالی است.")
    ep = Path(a.episode_dir)
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    out = ep / "images"; out.mkdir(exist_ok=True)
    todo = [(n, p) for n, p in script["images"].items()
            if (not a.only or n == a.only) and (a.force or not (out / f"{n}.png").exists())]
    print(f"{len(todo)} image(s) to make", flush=True)
    if todo and a.wait_first:
        print(f"cooling down {a.wait_first}s", flush=True); time.sleep(a.wait_first)
    lo, hi = (int(x) for x in a.gap.split("-"))
    style = cfg["image_style"].replace("vertical 9:16 composition", "vertical composition")
    for k, (name, prompt) in enumerate(todo):
        if k:
            time.sleep(random.uniform(lo, hi))
        dest = (out / f"{name}.png").resolve()
        r = subprocess.run([gflow, "image", "t2i", style + prompt, "--profile", profile,
                            "--project", project, "--model", model, "--aspect", cfg["image_aspect"],
                            "--out-file", str(dest)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "GFLOW_CLI_UPDATE_CHECK": "0"})
        tail = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if not l.startswith("{"))[-400:]
        if dest.exists():
            print(f"OK {name}", flush=True)
        elif "403" in tail or "WAF" in tail:
            print(f"WAF403 at {name}; stopping (do not retry right away)\n{tail}", flush=True); sys.exit(10)
        else:
            print(f"FAIL {name}\n{tail}", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
