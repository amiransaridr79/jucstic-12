#!/usr/bin/env python3
"""Generate the episode's new images in Flow (nano3) and remember each image's media id.

The gflow download often gets a 403, but the image still exists in the Flow project and the
error text carries its media id. We keep that id so the next step can split the image into
layers by id, without any local file.

Usage: python3 tools/flow_gen_ids.py episodes/01 [--gap 60] [--only key,key]
Result: episodes/NN/flow_ids.json  {key: {"media_id": ..., "saved": bool}}
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT, env, gflow_bin, settings

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode_dir")
    ap.add_argument("--gap", type=int, default=60)
    ap.add_argument("--only")
    a = ap.parse_args()
    ep = Path(a.episode_dir).resolve()
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    e = env()
    style_tail = ""  # prompts in script.json are already complete
    ids_path = ep / "flow_ids.json"
    ids = json.loads(ids_path.read_text(encoding="utf-8")) if ids_path.exists() else {}
    only = set(a.only.split(",")) if a.only else None
    todo = [(k, v["prompt"]) for k, v in script["images"].items()
            if "prompt" in v and k not in ids and (not only or k in only)]
    (ep / "images").mkdir(exist_ok=True)
    first = True
    for k, prompt in todo:
        if not first:
            time.sleep(a.gap)
        first = False
        out = ep / "images" / f"{k}.png"
        cmd = [gflow_bin(), "image", "t2i", prompt, "--profile", e["GFLOW_PROFILE"],
               "--project", e["GFLOW_PROJECT"], "--model", e.get("GFLOW_IMAGE_MODEL", "nano3"),
               "--aspect", "9:16", "--out-file", str(out), "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "GFLOW_CLI_UPDATE_CHECK": "0"})
        text = r.stdout + r.stderr
        m = UUID.findall(re.sub(r".*?image/", "image/", text)) if "image/" in text else []
        mid = None
        mm = re.search(r"flow-content\.google/image/(" + UUID.pattern + ")", text)
        if mm:
            mid = mm.group(1)
        else:
            mj = re.search(r'"media_id"\s*:\s*"(' + UUID.pattern + ')"', text)
            mid = mj.group(1) if mj else None
        ids[k] = {"media_id": mid, "saved": out.exists(), "exit": r.returncode}
        ids_path.write_text(json.dumps(ids, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"{k}: media_id={mid} saved={out.exists()} exit={r.returncode}", flush=True)
        if mid is None and not out.exists():
            print("   no id and no file; tail:", text[-300:].replace("\n", " "), flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
