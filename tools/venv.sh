#!/usr/bin/env bash
# Builds the project's own isolated Python environment in .venv/ (gitignored) and installs
# requirements.txt into it. Nothing is installed into the system's Python.
#   bash tools/venv.sh          (Windows: tools\run.cmd venv)
# Safe to run again: it only adds what is missing. Every script then runs `python3` from .venv.
# Uses uv if present (fast, no pip needed), else python's own venv + pip. uv's cache stays in
# .cache/uv, inside the project. On Windows it also adds FriBiDi for Persian text (see below).
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/platform.sh

if [ "$IS_WIN" = 1 ]; then BIN=.venv/Scripts; else BIN=.venv/bin; fi
export UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_DOWNLOADS=never UV_NO_CONFIG=1 PIP_CACHE_DIR="$PWD/.cache/pip"

if [ ! -x "$BIN/python" ] && [ ! -x "$BIN/python.exe" ]; then
  # the system Python is used only as the base of the venv, never installed into
  if [ "$IS_WIN" = 1 ]; then
    BASE="$(py -3 -c 'import sys;print(sys.executable)' 2>/dev/null || python -c 'import sys;print(sys.executable)')"
  else
    BASE="$(command -v python3)"
  fi
  [ -n "$BASE" ] || { echo "Python 3 نیست → $(install_hint python)"; exit 1; }
  echo "ساخت .venv از $BASE"
  if command -v uv >/dev/null; then uv venv -q .venv --python "$BASE"
  else "$BASE" -m venv .venv || { echo "ساخت venv نشد → $( [ "$IS_WIN" = 1 ] && echo 'winget install astral-sh.uv' || echo 'sudo apt install python3-venv')"; exit 1; }
  fi
fi

# Windows venvs have no python3.exe; the project always calls python3, so add it
if [ "$IS_WIN" = 1 ] && [ ! -e "$BIN/python3.exe" ]; then cp "$BIN/python.exe" "$BIN/python3.exe"; fi

if command -v uv >/dev/null; then uv pip install -q --python .venv -r requirements.txt
else "$BIN/python3" -m pip install -q -r requirements.txt; fi

# Windows only: Pillow's Windows wheel has no FriBiDi, without which right-to-left Persian text
# (direction="rtl" / libraqm) fails. The DLL comes from the official MSYS2 package, pinned and
# checked by SHA-256 (the value in MSYS2's ucrt64.db), and goes into .venv/dll; a .pth file in the
# venv puts that folder on the DLL search path. Nothing outside the project is touched.
FRIBIDI_PKG=mingw-w64-ucrt-x86_64-fribidi-1.0.18-1-any.pkg.tar.zst
FRIBIDI_SHA256=4837d3626349c617aaa2db3d116f9b7ea208b11644f507a6a83eab36bb3ac920
if [ "$IS_WIN" = 1 ] && [ ! -f .venv/dll/libfribidi-0.dll ]; then
  mkdir -p .cache/fribidi .venv/dll
  f=".cache/fribidi/$FRIBIDI_PKG"
  [ -f "$f" ] || curl -sSLf -o "$f" "https://repo.msys2.org/mingw/ucrt64/$FRIBIDI_PKG"
  echo "$FRIBIDI_SHA256 *$f" | sha256sum -c --quiet - || { rm -f "$f"; echo "✗ چک‌سام FriBiDi نادرست بود؛ نصب نشد"; exit 1; }
  "$BIN/python3" - "$f" <<'PYEOF'
import io, sys, tarfile
try:
    from compression import zstd          # Python 3.14+
except ImportError:
    import zstandard as zstd              # older Python: uv pip install --python .venv zstandard
raw = zstd.decompress(open(sys.argv[1], "rb").read()) if hasattr(zstd, "decompress") else zstd.ZstdDecompressor().decompress(open(sys.argv[1], "rb").read())
pkg = tarfile.open(fileobj=io.BytesIO(raw))
open(".venv/dll/libfribidi-0.dll", "wb").write(pkg.extractfile("ucrt64/bin/libfribidi-0.dll").read())
PYEOF
  echo "✓ FriBiDi 1.0.18 در .venv/dll"
fi
if [ "$IS_WIN" = 1 ]; then
  SITE="$("$BIN/python3" -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')"
  cat > "$SITE/_project_dlls.pth" <<'PTHEOF'
import os, sys; d = os.path.join(sys.prefix, "dll"); (os.name == "nt" and os.path.isdir(d)) and (os.add_dll_directory(d), os.environ.__setitem__("PATH", d + os.pathsep + os.environ.get("PATH", "")))
PTHEOF
  "$BIN/python3" -c 'from PIL import features as f; import sys; sys.exit(0 if f.check("raqm") else 1)' \
    && echo "✓ متن راست‌به‌چپ (raqm + FriBiDi) فعال است" || { echo "✗ raqm در Pillow فعال نشد"; exit 1; }
fi

echo "✓ .venv آماده است: $("$BIN/python3" -c 'import sys,PIL;print("Python",sys.version.split()[0],"· Pillow",PIL.__version__)')"
