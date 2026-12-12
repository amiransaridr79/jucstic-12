---
name: dadgostar-video-series
description: Instagram video series from the book «دادگستر جهان» (Ebrahim Amini) — format and tool choices the user made
metadata:
  node_type: memory
  type: project
  originSessionId: da17463e-3974-4b37-af17-970a9c564337
  modified: 2026-12-11T12:50:33.994Z
---

Started 2026-12-11. The user is turning the book «دادگستر جهان» (scanned PDF at source/034.pdf inside the project, no text layer) into explanatory videos.

Decisions the user made: Instagram vertical 9:16 with no length limit; mixed visuals (Google Flow AI images through the gflow MCP with profile `main`, plus Persian kinetic typography); Gemini TTS through an AI Studio API key that the user sets as GEMINI_API_KEY themself. The book is written as a dialogue (Hooshyar, the engineer, Dr. Emami, Fahimi), so each episode is a multi-voice dialogue. Faces of the Prophet, the Imams and the Mahdi are never shown.

The user wants every key, variable and setting kept inside the project folder, never in the home directory or the shell environment: secrets and models go in `.env`, everything else in `config.json`, and the tools read them through `tools/config.py`. 

On 2026-12-11 the user rejected the first pilot's look: Persian miniature in lapis and gold with slow Ken Burns. They also turned down cinematic realism, 3D animation, motion graphics and watercolor as the main style, and want episodes shorter and faster. Final style (docs/style-guide.md): cinematic photoreal with layered parallax motion (tools/parallax.py, tools/render_ep.py), word-by-word large white subtitles, holy figures never shown.

The user does not want Flow's video models (Veo, Omni) used for clips; motion has to be made another way. Images come from Flow nano3, and when gflow's download gets a 403, they are downloaded from Flow's own page through Claude in Chrome.

From 2026-12-11 all Google Flow work for this project (making images, layer splits, downloads) goes through Claude in Chrome on the user's own Chrome, and gflow is no longer used, with one exception the user allowed on 2026-12-11: the layer split (`gflow image layers`), because Flow's page has no layer control. Even then, files are downloaded through Chrome, since gflow downloads get 403. The Flow project is 45a746fd-952b-428f-a83f-f9168d7634bb, signed in as the main account. Images are downloaded from Flow's menu into ~/Downloads and then moved into the project.

The user dropped the one-minute gap between gflow calls on 2026-12-11 because it costs too much time: run gflow as fast as possible, and switch to the Chrome method if that gets blocked.

**Why:** the goal is to explain the book's content clearly to a general audience.
**How to apply:** one main chapter per episode. Pipeline (see CLAUDE.md): script.json → tools/tts.py → Flow images → layers → tools/render_ep.py (parallax.py + fx.py).

**Standing rule (user, 2026-12-11):** whenever gflow fails or gets blocked (WAF exit 10, 403, auth errors), switch to the Claude in Chrome method on Flow's page, no need to ask. For layers that means the edit chat: one edit for the subject on pure green (then key with ffmpeg chromakey) and one edit for the empty background plate. Do not try other gflow surfaces (MCP tools) to get around a block; the permission classifier denies them.
Several Gemini keys live in `.env` as GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3 (user fills them; quota is per Cloud project). tools/tts.py rotates to the next key on a 429. Never print key values.
**Standing rule (user, 2026-12-11):** when Claude in Chrome breaks (frozen tab, screenshot timeouts, stuck menu or dialog), fix it straight away without asking: Escape, close/reopen the tab, open a fresh tab, reload, reconnect the extension. Never click Flow's "Add media" button: it opens the OS file picker and freezes Chrome; upload with the file_upload tool on the hidden input instead.
Chrome layer method in practice (2026-12-11): in Flow's edit view, fill the "What do you want to change?" box with JS (`document.execCommand('insertText')`), then press the "Start generation" button with a real click at its coordinates, since a JS click does not submit. The History panel lists the original first and edits after it. Save the downloads as episodes/NN/edits/<key>_green.jpg and <key>_plate.jpg, then `python3 tools/green_layers.py episodes/NN` builds L0_sky.jpg (plate) and L2_mid.png (keyed). If Chrome screenshots time out, keep working through the DOM and check images by downloading a canvas contact sheet.
Gemini TTS free tier (checked 2026-12-12): gemini-3.8-flash-tts allows only 10 requests per day per Google Cloud project; a new key from the same project adds nothing. Record with `tools/tts.py --batch 7`: one request per character, split at the pauses. Keep the style in English in config `speakers.<name>.style`, separate from the transcript. A long Persian direction placed before the text gets read aloud. Final cast: narrator Achernar (key 5), Hooshyar Algieba (key 4), engineer Orus (key 5), Dr. Emami Schedar (key 5), Fahimi Charon (key 4).
Motion decisions (user, 2026-12-12, EP01): no jump-back motion (one continuous move and one aim point per image run, no cuts inside an image); about twice the earlier motion with varied moves; all 17 proposed effects accepted ("همه عالی هستند") and placed per scene; the zoom punch on key words was then rejected ("موشن حالت ضربه ... باید حذف بشه"), so key words are only gold. Subtitles moved lower (sub_y 1400). Details in docs/style-guide.md and CLAUDE.md.
Working lesson: before replacing text in tools/render_ep.py with s.index/replace, make sure the search string occurs once; a duplicate match once deleted half the file (rebuilt from the chat history).
