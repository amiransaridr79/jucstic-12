---
name: no-smeared-plates
description: "parallax background behind a moving subject must be a real Flow \"empty background\" plate, never a local inpaint smear (auto_layers)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 8a9d4cf2-7d49-4d9e-ad5d-9c8f69430f53
  modified: 2026-12-15T17:11:17.731Z
---

On 15 Dec 2026 the user pointed at EP03 kufa_gate (scene 10): when the people moved, the area behind them showed a blurred brown smear. The user said this is wrong and must not happen again.

**Why:** tools/auto_layers.py fills the subject's hole with OpenCV inpaint, which smears. Parallax reveals that fill as soon as the subject layer moves. rembg also missed half the crowd, which stayed stuck in the background.

**How to apply:** for every new image, make layers the proper way: first gflow layers, otherwise the Chrome method with two Flow edits, "<key>_plate" (empty background) and "<key>_green" (subject on pure green), then green_layers.py. Use auto_layers.py only when its fill is never visible: a tiny subject or almost no movement. Then check the plate and the mask (every person cut out?) before rendering. If Flow quota runs out, say so instead of falling back to a smeared plate. 45 existing images (EP01: 20, EP03: 25) still have local fills; the user said "not now" to fixing them. Related: [[flow-account-order]], [[change-only-what-asked]].
