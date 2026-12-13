---
name: flow-unusual-activity-limit
description: "Flow edit view fails with \"We noticed some unusual activity\" when edits are sent back-to-back at machine speed; slow down instead of switching browsers"
metadata:
  node_type: memory
  type: project
  originSessionId: d9f2147f-8c0b-4a29-8ab7-23e296d84e48
  modified: 2026-12-13T06:54:54.170Z
---

On 2026-12-13, sending ~6 green-screen edits within ~30 s through Claude in Chrome (JS fills the prompt, real click on send, then SPA jump to the next image) made the 6th edit fail in Flow with "We noticed some unusual activity. Note that browser extensions that modify the page may cause issues."

**Why:** that is bot detection, not a quota. Moving to another Chrome/account to get around it would be evasion, so do not do that.

**How to apply:** pace edits like a person (about one every 20-30 s or more, one image at a time, wait for each result), stop at the first "unusual activity" failure and tell the user instead of retrying in a loop. Text-to-image generations at ~4 s spacing (22 in a row) did not trigger it; the edit view is the sensitive part. Related: [[dadgostar-video-series]].
