#!/usr/bin/env bash
# Build one episode end to end: images -> narration -> video.  Usage: bash tools/build.sh 01
set -euo pipefail
cd "$(dirname "$0")/.."
ep="episodes/${1:-01}"
python3 tools/images.py "$ep"
python3 tools/tts.py "$ep"
python3 tools/render.py "$ep"
