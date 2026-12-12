#!/usr/bin/env bash
# Keeps Claude's data for this project (chats, memory, per-session state, MCP logs)
# physically inside the project folder, and links Claude's expected locations to it.
# Safe to run again any time: on a new machine after `git clone`, or after new sessions.
# Never deletes: a real folder found in Claude's location is merged in, and the original is
# kept under .claude/claude-data/backups/<time>/ (inside the project, never elsewhere).
#
# Linux: symlinks. Windows (Git Bash; from PowerShell/cmd: tools\run.cmd link_claude_data):
# directory junctions, which need no admin rights or Developer Mode. Claude's locations differ:
#   Linux    ~/.claude/projects/<enc>   ~/.cache/claude-cli-nodejs/<enc>
#   Windows  %USERPROFILE%\.claude\projects\<enc>   %LOCALAPPDATA%\claude-cli-nodejs\Cache\<enc>
# Best run with no Claude session of this project open (its chat file is being written).
set -euo pipefail

P="$(cd "$(dirname "$0")/.." && pwd)"
source "$P/tools/platform.sh"
D="$P/.claude/claude-data"
# how Claude names a project folder: every non-alphanumeric char of the path -> '-'
# (Windows: from the Windows form, D:\claude\x -> D--claude-x)
ENC="$(winpath "$P" | sed 's/[^A-Za-z0-9]/-/g')"
STAMP="$(date +%Y%m%d-%H%M%S)"
if [ "$IS_WIN" = 1 ]; then
  CACHE="$(cygpath -u "${LOCALAPPDATA:-$USERPROFILE/AppData/Local}")/claude-cli-nodejs/Cache"
else
  CACHE="$HOME/.cache/claude-cli-nodejs"
fi

mkdir -p "$D/sessions" "$D/cache" "$D/file-history" "$D/session-env" "$P/.claude/memory"

# merge <from> <to>: copy files that <to> does not have yet
merge() {
  if cp --help 2>&1 | grep -q -- '--update\[=UPDATE\]\|update=none'; then cp -a --update=none "$1/." "$2/"; else cp -an "$1/." "$2/"; fi
}

# mklink <link> <target>: a folder link (Windows: junction, target must be absolute)
mklink() {
  if [ "$IS_WIN" = 1 ]; then
    MSYS2_ARG_CONV_EXCL='*' cmd /c mklink /J "$(cygpath -w "$1")" "$(cygpath -w "$2")" >/dev/null
  else
    ln -s "$2" "$1"
  fi
}

# unlink <link>: remove only the link, never what it points to
unlink_dir() {
  if [ "$IS_WIN" = 1 ]; then MSYS2_ARG_CONV_EXCL='*' cmd /c rmdir "$(cygpath -w "$1")"; else rm "$1"; fi
}

# link <folder inside project> <path Claude uses>
link() {
  local inside="$1" outside="$2"
  mkdir -p "$(dirname "$outside")" "$inside"
  if [ -L "$outside" ]; then
    [ "$(readlink -f "$outside")" = "$(readlink -f "$inside")" ] && return 0
    unlink_dir "$outside"
  elif [ -e "$outside" ]; then
    merge "$outside" "$inside"              # never overwrites what the project has
    local bak="$D/backups/$STAMP/$(basename "$(dirname "$outside")")/$(basename "$outside")"
    mkdir -p "$(dirname "$bak")"
    mv "$outside" "$bak"                    # the original is kept, but inside the project
    echo "merged; original kept at $bak"
  fi
  mklink "$outside" "$inside"
  echo "linked: $outside -> $inside"
}

link "$D/sessions" "$HOME/.claude/projects/$ENC"
link "$D/cache"    "$CACHE/$ENC"

# memory is tracked in git at .claude/memory; Claude reads it from sessions/memory
if [ ! -L "$D/sessions/memory" ]; then
  if [ -d "$D/sessions/memory" ]; then merge "$D/sessions/memory" "$P/.claude/memory"; mkdir -p "$D/backups/$STAMP"; mv "$D/sessions/memory" "$D/backups/$STAMP/memory"; fi
  if [ "$IS_WIN" = 1 ]; then mklink "$D/sessions/memory" "$P/.claude/memory"; else ln -s ../../memory "$D/sessions/memory"; fi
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
