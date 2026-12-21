---
name: ep01-v3-rewrite
description: EP01 v3 (new faces; opening rewritten again 15 Dec, now a viewer-question hook) and EP03 v1 were fully built and rendered on 15 Dec 2026; where their images and layers came from
metadata:
  type: project
---

On 15 Dec 2026 the user asked to make EP01's text more gripping and match it to the new EP02 faces; `episodes/01/script.json` is v3 (v2 backup in `.cache/ep01_script_v2_backup.json`). Same day the user asked to build EP01 and then EP03 end to end without any questions (away 6 h); both were rendered to `output/EP01.mp4` and `output/EP03.mp4`.

Sources used: old EP01 images and their gflow "Decomposed Layers" collections were still in the S Flow project (matched to originals by compositing, layer order in a collection = front, subject, far, then the JPEG sky); some had green/plate edits in their edit history. New images (snow, school, cu_mohandes, doctor_question, all 17 EP03 scenes) were generated in Flow with refs `ref_hooshyar/engineer/doctor` uploaded as files. Layers for new images were made locally with `tools/auto_layers.py` (rembg + OpenCV inpaint), not Flow edits.

**Why:** S hit Flow's usage limit after 8 generations; edits would have cost the same quota.
**How to apply:** if the user dislikes a smeared plate behind a big subject (cu_mohandes, doctor_question, school_teacher), redo that image's layers with Flow green/plate edits. See [[flow-account-order]], [[change-only-what-asked]].

**Update 15 Dec 2026 (later):** the user disliked the EP01 opening. Scenes 1–2 were rewritten (hook = a direct question to the viewer, "به مهدی ایمان داری؟ یا فقط چون از بچگی شنیدی؟", then a bridge to "1400 years ago"); images `snow_crawl` and `desert_lone` were dropped and `night_doubt`, `time_bridge` added (prompts only, not generated). Scenes 4 onward are unchanged. The rendered EP01 is now stale for scenes 1–3: those need new audio and images. Later the user asked to fix the issues raised: scene 19's snow hadith (a probable Abbasid forgery per the book pp. 52–54) was replaced with «خوی او خوی من و رفتارش رفتار من» (book p.23, Bihar 51 p.73), image `quran_light`. `night_doubt`, `time_bridge`, `quran_light` were generated on Flow account A (S was at its usage limit), upscaled, layered with auto_layers.py (time_bridge mask holes closed by hand), and EP01 re-rendered at the medium pacing.
