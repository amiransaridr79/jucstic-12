---
name: change-only-what-asked
description: When editing a video, never change text, voice, subtitles or anything else the user did not mention
metadata:
  type: feedback
---

When fixing a video, change only what the user asked about. Scene text, cards, audio, subtitle splitting and timing, colour, motion and music stay as they are unless the user mentioned them. If a fix necessarily touches something else, say exactly what and where before doing it and wait for a yes.

**Why:** on 15 Dec 2026 the user noticed text differences between two EP02 renders (the subtitle split of scene 11 changed with the «title» fix; earlier the audio re-split dropped a sentence the TTS had added) and made this a permanent rule (CLAUDE.md rule 7).

**How to apply:** after each re-render, diff `script.json`, subtitle groups and audio against the previous version and report any difference. See [[ep02-character-choices]], [[flow-character-consistency]].
