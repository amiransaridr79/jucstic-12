---
name: voices-locked
description: "EP01–03 voices are the fixed reference (never touch their audio); later episodes must sound exactly like them; the user picks takes by ear, metrics don't match their hearing"
metadata:
  node_type: memory
  type: feedback
  originSessionId: e48c80c2-78a1-4519-8c80-51880a2ad8c6
  modified: 2026-12-21T08:40:00.000Z
---

On 15 Dec 2026, after hearing EP01–EP03 at the medium pace, the user said the character and narrator voices are good and must never change in later episodes. On 19 Dec 2026 the user repeated it more strongly: «بهت نگفتم صدای قسمت ۱ تا ۳ رو عوض کنی… قسمت ۴ و ۵ و جدیدها را باید شبیه و دقیقاً مثل ۳ قسمت اول کنی» (I never asked you to change the EP01–03 voices; EP04, EP05 and all new episodes must sound exactly like the first three).

**Why:** the user wants the series to sound the same in every episode. EP01–03 are the approved reference. The user heard EP04/05 as different voices, rejected the narrator re-record, and rejected the kNN-VC voice conversion ("not similar at all").

**How to apply:**
- Never re-record, convert or overwrite anything in `episodes/01–03/audio`. Reading those files as a reference is fine. Say this plainly when a test only repeats an old request into `.cache`.
- Settings stay exactly as in config.json:
  - TTS model `gemini-3.8-flash-tts`.
  - Narrator: Achernar (key 5).
  - Hooshyar: Algieba (key 4).
  - Mohandes: Orus (key 5).
  - Doctor Emami: Schedar (key 5).
  - Fahimi: Charon (key 4).
  - Each speaker's `style` and `direction` text stays as it is.
  - Playback: `voice_rate` 8, `voice_tempo` [0.85, 1.05], `pad_seconds` 0.3.
- Identical settings are not enough. Gemini gives a different-sounding take every time (checked 19 Dec: the same EP03 doctor request sent twice gave two different voices).
- Each request (batch) is its own performance. A take the user picks covers only the lines in that batch, so keep a character's lines in as few batches as possible (≤7 lines each).
- **Request length changes the delivery** (found 21 Dec): above about 760 characters, every take came back fast (~10 letters/s) and higher-pitched (15 of 15 takes). Requests of 350–380 characters (3–4 lines) sounded natural (~7–8.5 letters/s). Keep each request well under 760 characters.
- **The user's ear decides; numbers do not** (learned 20 Dec).
  - Speaker embedding (ECAPA), pitch, speed and tone colour did not predict what the user hears: versions they rejected scored as close to EP01–03, and to their pick, as the version they chose.
  - Automatic picks matched the user's choice for only 2 of 5 characters.
- **For every new episode:**
  - Record each character several times with the EP01–03 batch prompt (`.cache/bestof/bestof.py run`).
  - Make a blind listening file (`.cache/bestof/listen.py`):
    - per character, one or two EP01–03 lines first;
    - then the same new line from every take, plus any earlier recording, shuffled and numbered;
    - each played with the render's tempo and loudness;
    - send it with a table of start times.
  - The user answers with a number per character (e.g. «راوی 2، هوشیار 4…»), or «هیچکدام» (none). Use exactly what they picked, with no pitch shift, EQ or voice conversion.
  - For lines outside the picked batch:
    - Anchoring (putting a sentence of the picked take first in the batch, `.cache/bestof/anchor.py`) did not work on 21 Dec: the anchored request was too long, so all takes came back fast.
    - What worked: several short requests of 3–4 lines (`.cache/bestof/variant.py NAME N EP_LINE...`).
    - Rank them against the picked take by pace and pitch only to choose which to play (`.cache/bestof/listen3.py`).
    - In the listening file, play each option straight after the end of the picked neighbouring line, as it sounds in the video.
- EP04/05 picks (20–21 Dec):
  - narrator: narrator_0 take1 and narrator_1 take4;
  - hooshyar: hooshyar_2 take2 and hooshyar_3 take1;
    - EP05 lines 11–14 = r1 take4, lines 16–18 = r2 take3;
    - the user answered "You choose", so the top-ranked takes were used;
  - doctor: doctor_6 take2;
  - mohandes and fahimi: the 19 Dec recordings;
  - which file went where (40 lines): `.cache/bestof/applied.json`.
  - EP04 was re-rendered 20 Dec and EP05 on 21 Dec; every line was checked against the script with whisper.
  - 21 Dec: the user listened to the new EP05 and confirmed its voices match EP01–03 ("Yes, they match"). The voice fix for EP04/05 is finished; this procedure is the confirmed one for new episodes.
- If a voice is retired or the model stops working, ask the user before picking a replacement.

Related: [[calm-pacing]], [[change-only-what-asked]].
