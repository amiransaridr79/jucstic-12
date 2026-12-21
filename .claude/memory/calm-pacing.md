---
name: calm-pacing
description: "pacing is now medium: ~8 letters/s, 0.3 s pauses, motion 0.9; 7 letters/s was too slow and EP02 (~9) a bit fast"
metadata:
  node_type: memory
  type: feedback
  originSessionId: e48c80c2-78a1-4519-8c80-51880a2ad8c6
  modified: 2026-12-15T05:19:50.569Z
---

On 15 Dec 2026 the user said the dialogue and narrator speed in EP01/EP03 was far too fast, the narration text was out of sync with the voice, and asked for lower subtitles and a slower, proportional video pace.

**Why:** the voice played at 1.1x with 0.12 s gaps and the subtitles were placed by letter count, so they drifted from the speech.

Later on 15 Dec the user said the calm version (7 letters/s, 0.45 s pauses, motion 0.8) was far too slow, and EP02's speed (~9 letters/s at 1.1x) is also a little fast: wanted something in between.

**How to apply:** keep config.json at `voice_rate` 8, `voice_tempo` [0.85, 1.05] per speaker per episode (rubberband), `pad_seconds` 0.3, `motion_scale` 0.9, `sub_y` 1500. Subtitles follow word times from faster-whisper, cached in `.cache/align`. Do not speed anything back up unless asked. If someone edits script.json text after a render, re-record those lines: TTS `--batch` with only 2 lines once read the instruction aloud, so record short sets with `--only`. Related: [[change-only-what-asked]], [[ep01-v3-rewrite]].

Subtitle sync (15 Dec, user: EP02 subtitles slightly ahead of speech): faster-whisper word times run ~0.2 s early. `sub_timing` now snaps each group to the nearest real voice onset (else shifts +0.2 s) and shows it 0.03 s before the voice. Measured median after the fix: 0.03 s lead.
