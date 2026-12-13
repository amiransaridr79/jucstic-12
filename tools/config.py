"""Project-local settings: secrets and models from ROOT/.env, everything else from ROOT/config.json.
Nothing is read from the home directory or the shell environment.
Works the same on Linux and Windows: files are read and written as UTF-8 (Windows' default
would be the ANSI code page, which breaks Persian), and paths go through pathlib."""
import json, os, shutil, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
IS_WIN = os.name == "nt"

# Persian output on a Windows console/pipe (default there: cp1252/cp720) -> UTF-8
if IS_WIN:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

# Temporary files stay inside the project too (never /tmp): ROOT/.cache/tmp, gitignored.
TMP = ROOT / ".cache" / "tmp"
TMP.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(TMP)


def path(p):
    """A path from config.json/.env: relative ones are relative to the project folder."""
    return str(ROOT / p)


def read(p):
    """Text of a project file, always UTF-8 (also on Windows)."""
    return Path(p).read_text(encoding="utf-8")


def write(p, text):
    """Write a project file as UTF-8 with LF line endings (also on Windows)."""
    Path(p).write_text(text, encoding="utf-8", newline="\n")


# Fonts: the project's own copies in assets/fonts/ come first, so every machine renders the
# same. Only if one is missing, the system's font folders are searched by file name.
if IS_WIN:
    SYSTEM_FONT_DIRS = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
                        Path.home() / "AppData" / "Local" / "Microsoft" / "Windows" / "Fonts"]
elif sys.platform == "darwin":
    SYSTEM_FONT_DIRS = [Path("/Library/Fonts"), Path.home() / "Library" / "Fonts"]
else:
    SYSTEM_FONT_DIRS = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                        Path.home() / ".local" / "share" / "fonts", Path.home() / ".fonts"]


def font_path(p, required=True):
    """A font from config.json → fonts (one weight, `{}` already filled in)."""
    own = ROOT / p
    if own.exists():
        return str(own)
    for d in SYSTEM_FONT_DIRS:
        hit = next(d.rglob(own.name), None) if d.is_dir() else None
        if hit:
            return str(hit)
    if required:
        raise SystemExit(f"فونت {own.name} نه در {own.parent} پیدا شد نه در فونت‌های سیستم "
                         f"({', '.join(map(str, SYSTEM_FONT_DIRS))}).")
    return None


def font_dir():
    """Where the fonts are taken from on this machine (for setup.sh's report)."""
    f = font_path(settings()["fonts"]["arabic"], required=False)
    return str(Path(f).parent) if f else "?"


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
        for line in read(ENV_FILE).splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def settings():
    return json.loads(read(ROOT / "config.json"))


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


_AMF = None


def amf_works():
    """True if ffmpeg can really encode with h264_amf on this machine (AMD GPU + driver).
    config.json is shared by every machine, so "amf" there must not break one without it.
    Checked once with a tiny test encode; the answer is kept per machine in .cache/."""
    global _AMF
    if _AMF is None:
        import platform, subprocess
        mark = ROOT / ".cache" / f"amf_{platform.node() or 'host'}.txt"
        if mark.exists():
            _AMF = read(mark).strip() == "yes"
        else:
            try:
                r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
                                    "-c:v", "h264_amf", "-f", "null", "-"],
                                   capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
                _AMF = r.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                _AMF = False
            write(mark, "yes\n" if _AMF else "no\n")
            if not _AMF:
                print("h264_amf روی این سیستم کار نمی‌کند؛ خروجی با libx264 (CPU) ساخته می‌شود.", file=sys.stderr)
    return _AMF


def video_codec_args(crf=18, maxrate=None):
    """ffmpeg video-encoder arguments. config.json -> video.encoder: "amf" uses the AMD GPU
    (h264_amf, constant-QP) where it works (amf_works), else and for any other value the CPU
    (libx264, CRF). Delete .cache/amf_<machine>.txt to check the GPU again (e.g. after a driver fix)."""
    if settings().get("video", {}).get("encoder") == "amf" and amf_works():
        q = int(crf) - 2
        return ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp",
                "-qp_i", str(q), "-qp_p", str(q + 2), "-qp_b", str(q + 4), "-pix_fmt", "yuv420p"]
    a = ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p"]
    if maxrate:
        a += ["-maxrate", maxrate, "-bufsize", str(2 * int(maxrate.rstrip("M"))) + "M"]
    return a

