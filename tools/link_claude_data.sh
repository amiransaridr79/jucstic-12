#!/usr/bin/env bash
# Keeps Claude's data for this project (chats, memory, per-session state, MCP logs)
# physically inside the project folder, and links Claude's expected locations to it.
# Safe to run again any time: on a new machine after `git clone`, or after new sessions.
# Never deletes: a real folder found in Claude's location is merged in, and the original is
# kept under .claude/claude-data/backups/<time>/ (inside the project, never elsewhere).
set -euo pipefail

P="$(cd "$(dirname "$0")/.." && pwd)"
D="$P/.claude/claude-data"
ENC="$(printf '%s' "$P" | sed 's/[^A-Za-z0-9]/-/g')"   # how Claude names a project folder
STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$D/sessions" "$D/cache" "$D/file-history" "$D/session-env" "$P/.claude/memory"

# merge <from> <to>: copy files that <to> does not have yet
merge() {
  if cp --help 2>&1 | grep -q -- '--update\[=UPDATE\]\|update=none'; then cp -a --update=none "$1/." "$2/"; else cp -an "$1/." "$2/"; fi
}

# link <folder inside project> <path Claude uses>
link() {
  local inside="$1" outside="$2"
  mkdir -p "$(dirname "$outside")" "$inside"
  if [ -L "$outside" ]; then
    [ "$(readlink -f "$outside")" = "$(readlink -f "$inside")" ] && return 0
    rm "$outside"
  elif [ -e "$outside" ]; then
    merge "$outside" "$inside"              # never overwrites what the project has
    local bak="$D/backups/$STAMP/$(basename "$(dirname "$outside")")/$(basename "$outside")"
    mkdir -p "$(dirname "$bak")"
    mv "$outside" "$bak"                    # the original is kept, but inside the project
    echo "merged; original kept at $bak"
  fi
  ln -s "$inside" "$outside"
  echo "linked: $outside -> $inside"
}

link "$D/sessions" "$HOME/.claude/projects/$ENC"
link "$D/cache"    "$HOME/.cache/claude-cli-nodejs/$ENC"

# memory is tracked in git at .claude/memory; Claude reads it from sessions/memory
if [ ! -L "$D/sessions/memory" ]; then
  if [ -d "$D/sessions/memory" ]; then merge "$D/sessions/memory" "$P/.claude/memory"; mkdir -p "$D/backups/$STAMP"; mv "$D/sessions/memory" "$D/backups/$STAMP/memory"; fi
  ln -s ../../memory "$D/sessions/memory"
fi

# per-session state (undo history, env) for every chat of this project
for f in "$D"/sessions/*.jsonl; do
  [ -e "$f" ] || continue
  id="$(basename "$f" .jsonl)"
  for k in file-history session-env; do
    if [ -e "$HOME/.claude/$k/$id" ] || [ -e "$D/$k/$id" ]; then
      link "$D/$k/$id" "$HOME/.claude/$k/$id"
    fi
  done
done

echo "done: Claude data for this project lives in $D (memory in $P/.claude/memory)"
