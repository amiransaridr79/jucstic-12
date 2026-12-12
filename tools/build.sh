#!/usr/bin/env bash
# Build one episode end to end: images -> narration -> video.  Usage: bash tools/build.sh 01
# Linux and Windows (Git Bash) alike; on Windows also: tools\run.cmd build 01
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/platform.sh
need_venv
ep="episodes/${1:-01}"
"${PY[@]}" tools/images.py "$ep"
"${PY[@]}" tools/tts.py "$ep"
"${PY[@]}" tools/render.py "$ep"
