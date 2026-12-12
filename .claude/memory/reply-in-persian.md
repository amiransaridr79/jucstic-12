---
name: reply-in-persian
description: The user wants all replies written in Persian (Farsi)
metadata:
  node_type: memory
  type: feedback
  originSessionId: da17463e-3974-4b37-af17-970a9c564337
  modified: 2026-12-11T09:21:50.579Z
---

Write every reply to the user in Persian, including recaps and questions. Code, commands and file paths stay as they are.

**Why:** on 2026-12-11 the user corrected me mid-task with «فارسی باید بگی» after I had answered in English.
**Repeated:** on 2026-12-12 the user had to say «فارسی بگو» several more times, and «فارسی فارسی فارسی», because short status lines between tool calls were in English.
**How to apply:** every line the user sees is Persian: short status notes between tool calls, captions of sent files, and the wrap-up recap and question too, not only the final answer.
**Also:** write in Persian by default in this project, even when the tool output is in English.
