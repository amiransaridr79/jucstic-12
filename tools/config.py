"""Project-local settings: secrets and models from ROOT/.env, everything else from ROOT/config.json.
Nothing is read from the home directory or the shell environment."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"


def env():
    vals = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def settings():
    return json.loads((ROOT / "config.json").read_text())


def api_key():
    k = env().get("GEMINI_API_KEY", "")
    if not k:
        raise SystemExit(f"GEMINI_API_KEY در {ENV_FILE} خالی است.")
    return k


def api_keys():
    """All Gemini keys from .env: GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3 ...
    and/or a comma list in GEMINI_API_KEYS. Order = priority. Values are never printed."""
    e = env()
    keys = [e.get("GEMINI_API_KEY", "")]
    keys += [v for k, v in sorted(e.items()) if k.startswith("GEMINI_API_KEY_") and k[15:].isdigit()]
    keys += [x.strip() for x in e.get("GEMINI_API_KEYS", "").split(",")]
    out = []
    for k in keys:
        if k and k not in out:
            out.append(k)
    if not out:
        raise SystemExit(f"GEMINI_API_KEY در {ENV_FILE} خالی است.")
    return out
