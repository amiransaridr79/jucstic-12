---
name: project-files-stay-in-project
description: Every file of this project lives inside /home/amir/code/jucstic-12 — never in ~/.claude, ~/Downloads, /tmp or elsewhere
metadata:
  type: feedback
---

The user forbade (2026-12-12) putting any file of this project anywhere on the system outside the project folder, including Claude's global folder. Claude's own data for this project was moved in on that date and linked back with symlinks:
- chats + per-session data: `.claude/claude-data/` (gitignored; `~/.claude/projects/-home-amir-code-jucstic-12`, `~/.claude/file-history/<id>`, `~/.claude/session-env/<id>`, `~/.cache/claude-cli-nodejs/-home-amir-code-jucstic-12` are symlinks into it)
- memory: `.claude/memory/` (tracked in git, so the second machine gets the rules)
- the book PDF: `source/034.pdf`
On a new machine or after a clone, run `tools/link_claude_data.sh` to recreate the links.

**Why:** the user works on two machines and wants the project folder to hold everything; files left in ~/.claude were lost on the second machine.
**How to apply:** temp files go in a project folder (e.g. `.cache/`, gitignored), not the scratchpad or /tmp. Files downloaded through Chrome to ~/Downloads must be moved into the project right away. New memories go in `.claude/memory/`. If a new session's data shows up as a real folder under ~/.claude (not a symlink), move it in and link it back. The gflow tool's own data (`~/.local/share/gflow-cli`: browser profiles of several accounts, shared catalog) is the tool's, not this project's, and was left in place. See [[dadgostar-video-series]].
