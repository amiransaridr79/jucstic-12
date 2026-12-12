#!/usr/bin/env bash
# Shared by the tools/*.sh scripts: tells Linux from Windows (Git Bash) and picks the right commands.
#   source "$(dirname "$0")/platform.sh"
# Sets:
#   IS_WIN   1 on Windows (Git Bash / MSYS / Cygwin), 0 on Linux
#   PY       the Python to run: always python3 from the project's .venv
#   VENV_BIN .venv/bin (Linux) or .venv/Scripts (Windows), put first on PATH
# Functions:
#   install_hint <ffmpeg|python|pillow|gflow>   the install command for this system
#   winpath <path>                              the Windows form of a path (Linux: unchanged)

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) IS_WIN=1 ;;
  *) IS_WIN=0 ;;
esac

# Python: always `python3`, always the project's own isolated .venv (tools/venv.sh), never
# packages in the system's Python. Its bin folder goes first on PATH, so `python3` is the venv's
# (on Windows .venv/Scripts/python3.exe, which tools/venv.sh adds, since the system `python3`
# there is only the Microsoft Store stub).
_P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "$IS_WIN" = 1 ]; then
  VENV_BIN="$_P/.venv/Scripts"
  # Python's own UTF-8 mode, so Persian text prints and reads the same as on Linux
  export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
else
  VENV_BIN="$_P/.venv/bin"
fi
[ -d "$VENV_BIN" ] && export PATH="$VENV_BIN:$PATH" VIRTUAL_ENV="$_P/.venv"
PY=(python3)

# need_venv: stop with a clear message if .venv is not built yet
need_venv() {
  if [ ! -x "$VENV_BIN/python3" ] && [ ! -x "$VENV_BIN/python3.exe" ]; then
    echo "محیط پایتون پروژه (.venv) ساخته نشده → $( [ "$IS_WIN" = 1 ] && echo 'tools\run.cmd venv' || echo 'bash tools/venv.sh')" >&2
    exit 1
  fi
}

install_hint() {
  if [ "$IS_WIN" = 1 ]; then
    case "$1" in
      ffmpeg) echo "winget install Gyan.FFmpeg" ;;
      python) echo "winget install Python.Python.3.13" ;;
      pillow) echo "tools\\run.cmd venv" ;;
      gflow)  if command -v uv >/dev/null 2>&1; then echo "uv tool install gflow-cli"; else echo "winget install astral-sh.uv; uv tool install gflow-cli"; fi ;;
    esac
  else
    case "$1" in
      ffmpeg) echo "sudo apt install ffmpeg" ;;
      python) echo "sudo apt install python3" ;;
      pillow) echo "bash tools/venv.sh" ;;
      gflow)  echo "uv tool install gflow-cli" ;;
    esac
  fi
}

winpath() {
  if [ "$IS_WIN" = 1 ]; then cygpath -w "$1"; else printf '%s\n' "$1"; fi
}
