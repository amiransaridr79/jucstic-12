"""Project-local settings: secrets and models from ROOT/.env, everything else from ROOT/config.json.
Nothing is read from the home directory or the shell environment."""
import json, shutil, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"

# Temporary files stay inside the project too (never /tmp): ROOT/.cache/tmp, gitignored.
TMP = ROOT / ".cache" / "tmp"
TMP.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(TMP)


def path(p):
    """A path from config.json/.env: relative ones are relative to the project folder."""
    return str(ROOT / p)


def gflow_bin():
    """gflow executable: GFLOW_BIN from .env if it exists on this machine, else `gflow` on PATH.
    So the same .env works on every machine."""
    b = env().get("GFLOW_BIN", "")
    if b and Path(b).expanduser().exists():
        return str(Path(b).expanduser())
    found = shutil.which("gflow")
    if not found:
        raise SystemExit("gflow پیدا نشد. نصب: uv tool install gflow-cli  (یا GFLOW_BIN را در .env درست کنید)")
    return found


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
