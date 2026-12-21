---
name: flow-account-order
description: Which Chrome/Flow account to use first for edits and generations, how to pace them, and their limits
metadata:
  type: feedback
---

Use the main Flow account S (project owner; avatar "S") first, paced about 20-30 s between edits so it never gets the "unusual activity" flag. Only after S is exhausted, use the other two (A and h).

**Why:** the user decided this on 13 Dec 2026. A hit "usage limit" after ~20 edits and h after ~25; pacing does not help a usage limit. On 15 Dec 2026 S itself showed "You've reached your usage limit" after 8 image generations. Account A's own projects (not S's project) worked; its images come out 756x1344 instead of 1530x2720, so they were upscaled with Lanczos + light unsharp.

**How to apply:** browser names and ids change between sessions: list them and open the S project URL in each; the one that shows the project is S, "Project not found" is A or h, "you don't have access" is a browser without Flow. In A's project the generation mode may be set to Video/Omni: switch it to Image, Nano Banana 3, 9:16 before sending (never use video models). The send button sometimes ignores the first click after the prompt is filled; check the prompt box emptied and click again. If a prompt is refused as a policy violation, do not reword it to get around the filter. See [[flow-unusual-activity-limit]], [[ep01-v3-rewrite]].
