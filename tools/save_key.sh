#!/usr/bin/env bash
# Asks for the Gemini API key without echoing it and stores it in the project's .env.
# Linux and Windows (Git Bash) alike; on Windows also: tools\run.cmd save_key
cd "$(dirname "$0")/.."
source tools/platform.sh
need_venv
read -rsp "Gemini API key را اینجا بچسبانید و Enter بزنید: " k
echo
k="$(printf '%s' "$k" | tr -d '[:space:]')"
if [ -z "$k" ]; then echo "خالی بود؛ ذخیره نشد."; exit 1; fi
umask 077
touch .env
K="$k" "${PY[@]}" -c '
import os, pathlib
p = pathlib.Path(".env"); k = os.environ["K"]
lines = [l for l in p.read_text(encoding="utf-8").splitlines() if not l.startswith("GEMINI_API_KEY=")]
lines.insert(0, "GEMINI_API_KEY=" + k)
p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")'
unset k
echo "در .env ذخیره شد ✓"
