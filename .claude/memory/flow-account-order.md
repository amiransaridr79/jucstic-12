---
name: flow-account-order
description: Which Chrome/Flow account to use first for edits and how to pace them
metadata:
  type: feedback
---

Use the main Flow account S (project owner account, Browser 1 in the Claude-in-Chrome list) first, paced about 20-30 s between edits so it never gets the "unusual activity" flag. Only after S is exhausted, use the other two (A and h).

**Why:** the user decided this on 13 Dec 2026. S never showed "usage limit" (only an "unusual activity" flag after ~6 rapid edits). A hit "usage limit" after ~20 edits and h after ~25; pacing does not help a usage limit. Browser 3 shows Flow "unavailable". Browser ids change between sessions, so re-list them; identify accounts by avatar letter.

**How to apply:** alternate between accounts only when S is stuck; keep ~25 s per edit; stop at any new flag instead of retrying. If a prompt is refused as a policy violation (e.g. violence scene), do not reword it to get around the filter; build that layer another way. See [[flow-unusual-activity-limit]].
