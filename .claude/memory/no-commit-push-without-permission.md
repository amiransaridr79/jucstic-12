---
name: no-commit-push-without-permission
description: Never git commit or git push unless the user explicitly says so in that message
metadata:
  type: feedback
---

On 2026-12-15 the user said: «بدون اجازه من دیگر کامیت و پوش نزن» — do not commit or push without their permission.

**Why:** several commits were made and pushed on their own initiative by sessions on 2026-12-14/15; the user wants to decide when work lands in git.
**How to apply:** this overrides CLAUDE.md's routine line «بعد از کار commit و git push». After finishing work, report what changed and leave it uncommitted; commit or push only when the user's current message asks for it (each time — one approval does not carry over). Pulling is still fine. See [[change-only-what-asked]].
