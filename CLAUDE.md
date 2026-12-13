# پروژه‌ی «دادگستر جهان» — ویدیوهای اینستاگرام

ساخت ویدیوهای توضیحی عمودی (۹:۱۶) از کتاب «دادگستر جهان» نوشته‌ی ابراهیم امینی (`source/034.pdf`، اسکن‌شده و بدون لایه‌ی متن). کتاب گفتگومحور است (هوشیار، مهندس، دکتر امامی، فهیمی)، پس هر قسمت یک گفتگوی چندصدایی با راوی است. هر قسمت = یک فصل اصلی کتاب. هدف: توضیح روشن محتوا برای مخاطب عام.

**همیشه به فارسی با کاربر صحبت کن.**

## قانون‌های قطعی

1. **هیچ فایلی از این پروژه بیرون از این پوشه نباشد** — نه `~/.claude`، نه `~/Downloads`، نه `/tmp`، نه scratchpad. فایل موقت → `.cache/` (در git نیست؛ `tools/config.py` مسیر tempfile پایتون را هم به `.cache/tmp` می‌برد). فایلی که Chrome در `~/Downloads` می‌گذارد فوراً به پروژه منتقل شود. داده‌های Claude (چت‌ها، تاریخچه، حافظه) با `tools/link_claude_data.sh` داخل `.claude/` نگه داشته می‌شوند؛ اگر پوشه‌ی واقعی (نه symlink) از این پروژه زیر `~/.claude` دیدی، همین اسکریپت را اجرا کن.
2. **چهره‌ی پیامبر، امامان و امام زمان هرگز نشان داده نمی‌شود**؛ شخصیت‌های مقدس فقط به صورت نور.
3. **از مدل‌های ویدیوی Flow (Veo، Omni) برای کلیپ استفاده نکن.** حرکت فقط با پارالاکس لایه‌ای ساخته می‌شود (`tools/parallax.py`).
4. **مقدار کلیدها را هرگز چاپ یا در چت/لاگ تکرار نکن.** کاربر کلیدها را خودش در `.env` می‌گذارد (`bash tools/save_key.sh`).
5. همه‌ی تنظیمات داخل پروژه: رمزها و مدل‌ها در `.env`، بقیه در `config.json`؛ ابزارها فقط از طریق `tools/config.py` می‌خوانند، نه از متغیرهای محیطی یا home. مسیرهای نسبی در این دو فایل نسبت به ریشه‌ی پروژه‌اند (`config.path()`).
6. `.env` **عمداً در git است** (مخزن private است و باید private بماند). قوانین، سبک، فرایند ساخت و تنظیمات هم در git می‌مانند؛ فقط رسانه‌های حجیم و داده‌های Claude در `.gitignore` هستند.

## سبک نهایی (جزئیات: `docs/style-guide.md`)

سینمایی فوتورئال با حرکت پارالاکس چندلایه (2.5D)، گرد و نور و دانه‌ی فیلم، زیرنویس کلمه‌به‌کلمه‌ی درشت سفید (Vazirmatn)، آیات/احادیث با Noto Naskh Arabic. قسمت‌ها کوتاه و پرسرعت.
رد شده (دوباره پیشنهاد نده): مینیاتور لاجوردی‌طلایی با Ken Burns (پایلوت اول)، واقع‌گرایی سینمایی ساده، انیمیشن سه‌بعدی، موشن‌گرافیک، آبرنگ؛ و در حرکت: **حرکتی که جلو می‌رود و به عقب می‌پرد** و **ضربه‌ی زوم روی کلمه‌ی کلیدی** (کلمه‌ی کلیدی فقط طلایی می‌شود).

**حرکت (۱۲ دسامبر ۲۰۲۶، تأییدشده):** یک تصویر که پشت‌سرهم می‌آید (حتی در چند صحنه) یک حرکت پیوسته‌ی دوربین با یک نقطه‌ی نشانه دارد؛ هرگز داخل یک تصویر برش یا شروع دوباره نیست. نوع حرکت به نوبت عوض می‌شود (نزدیک، راست، دور، چپ، بالا) و حرکت حدود دو برابر قبل است. سؤال‌کننده‌ها (مهندس، دکتر، فهیمی) دوربین تندتر، هوشیار آرام‌تر. افکت‌های داخل تصویر (`tools/fx.py`): سوسوی شعله، روشن شدن چراغ‌ها یکی‌یکی، ریزش شن، پرتو نور، مه، نور جاری روی خط، تاب خوردن نخل/پارچه، دالی‌زوم، چرخش، تغییر فوکوس، لرزش دستی، زوم به داخل/بیرون از یک نقطه. گذارها: فلش نور طلایی، ورق خوردن صفحه، نوشته شدن کارت حدیث از راست به چپ. زیرنویس پایین‌تر (`sub_y` = ۱۴۰۰). جزئیات و فیلدهای script.json در `docs/style-guide.md`.
توجه: `image_style` در `config.json` هنوز متن مینیاتورِ پایلوت اول است و فقط `tools/images.py` آن را می‌خواند؛ پرامپت‌های تصویرِ مسیر فعلی کامل داخل `script.json` هستند. پیش از استفاده از `images.py` با کاربر هماهنگ کن.

## ساختار

```
.env                 کلیدهای Gemini (GEMINI_API_KEY, _2.._5)، مدل‌ها، پروفایل/پروژه‌ی Flow
config.json          ابعاد ویدیو، فونت‌ها، گویندگان (صدا، سبک، کلید)، مدل TTS
docs/style-guide.md  راهنمای سبک
source/034.pdf       کتاب
assets/fonts/        فونت‌ها (داخل پروژه تا روی هر سیستمی یکسان رندر شود)
assets/music.mp3     موسیقی زمینه (+ music_CREDIT.txt)
episodes/NN/
  script.json        متن قسمت: images{key: {file|prompt}}، scenes[{speaker,text,shot,style,card,skip,fx,tin,tout,enter,exit,punch}]
  script.md          نسخه‌ی خواندنی متن
  images/            تصویر هر key (از Flow nano3)
  edits/             <key>_green.jpg و <key>_plate.jpg (روش لایه‌ی Chrome)
  layers/<key>/      L0_sky.jpg, L1_far.png, L2_mid.png, L3_front.png, filled/
  shots/NN_k/        shot.json (حرکت دوربین) و clip.mp4
  audio/             NN.wav صدای هر صحنه
  flow_ids.json, layers_log.json
output/EPNN.mp4      خروجی نهایی (در git نیست)
tools/               همه‌ی اسکریپت‌ها (parallax.py حرکت لایه‌ها، fx.py افکت‌ها، render_ep.py برنامه‌ریزی نماها و ترکیب)
.claude/memory/      حافظه‌ی Claude (در git)
.claude/claude-data/ چت‌ها و داده‌ی جلسه‌ها (در git نیست؛ با Syncthing/rsync منتقل شود)
```

## فرایند ساخت یک قسمت (مسیر فعلی)

1. **متن**: `episodes/NN/script.json` (+ `script.md`).
2. **صدا**: `python3 tools/tts.py episodes/NN --batch 7` → `audio/NN.wav`. (جزئیات پایین)
3. **تصویر**: در Google Flow با مدل nano3، پروژه‌ی `GFLOW_PROJECT` در `.env`. از طریق Claude in Chrome (پایین). مسیر gflow: `tools/flow_gen_ids.py` / `tools/flow_images.py`.
4. **لایه‌ها**: `python3 tools/flow_layers.py episodes/NN` (`gflow image layers`)؛ اگر نشد روش Chrome: دو edit در Flow ← `edits/` ← `python3 tools/green_layers.py episodes/NN` → `L0_sky.jpg` و `L2_mid.png`.
5. **پر کردن درز لایه‌ها**: `python3 tools/fill_holes.py episodes/NN`.
6. **افکت‌ها**: افکت هر تصویر در `FXMAP` داخل `tools/render_ep.py` (مختصات = کسری از تصویر)، افکت هر صحنه و گذارها در `script.json`. برای تصویر تازه جای شعله/نور/خط را با یک شبکه‌ی مختصات روی تصویر پیدا کن.
7. **رندر**: `python3 tools/render_ep.py episodes/NN shots` (کلیپ‌های پارالاکس، موازی، کش‌شده) سپس `... compose` (زیرنویس، کارت‌ها، صدا، موسیقی) → `output/EPNN.mp4`. یا `all`. گزینه‌ها: `--only 1,2` `--workers 6` `--silent-ok`.

قدیمی (پایلوت اول، سبک رد‌شده): `tools/build.sh` = `images.py` (Gemini image) + `tts.py` + `render.py` (Ken Burns). فقط اگر کاربر خواست.

## Google Flow

- همه‌ی کار Flow (ساخت تصویر، دانلود) **از طریق Claude in Chrome روی Chrome خود کاربر** انجام می‌شود، با حساب main. gflow فقط برای تقسیم لایه (`gflow image layers`) مجاز است، چون صفحه‌ی Flow کنترل لایه ندارد؛ حتی آنجا فایل‌ها از Chrome دانلود می‌شوند (دانلود gflow خطای 403 می‌گیرد).
- **قاعده‌ی دائمی:** وقتی gflow شکست خورد یا مسدود شد (WAF exit 10، 403، خطای auth)، بدون پرسیدن به روش Chrome برو. برای دور زدن انسداد سراغ سطوح دیگر gflow (ابزارهای MCP) نرو.
- gflow را با حداکثر سرعت اجرا کن (فاصله‌ی یک‌دقیقه‌ای حذف شده)؛ اگر مسدود شد → Chrome.
- روش لایه در Chrome: در نمای edit، کادر «What do you want to change?» را با JS (`document.execCommand('insertText')`) پر کن، بعد دکمه‌ی «Start generation» را با **کلیک واقعی روی مختصات** بزن (کلیک JS ارسال نمی‌کند). یک edit: سوژه روی سبز خالص؛ یک edit: پس‌زمینه‌ی خالی. پنل History اول اصل و بعد editها را نشان می‌دهد. ذخیره به نام `edits/<key>_green.jpg` و `edits/<key>_plate.jpg`.
- **هرگز دکمه‌ی «Add media» را نزن** (پنجره‌ی فایل سیستم را باز می‌کند و Chrome قفل می‌شود)؛ آپلود با ابزار file_upload روی input مخفی.
- **قاعده‌ی دائمی:** وقتی Claude in Chrome گیر کرد (تب یخ‌زده، timeout اسکرین‌شات، منو/دیالوگ گیرکرده) بدون پرسیدن درستش کن: Escape، بستن/باز کردن تب، تب تازه، reload، اتصال مجدد افزونه. اگر اسکرین‌شات timeout شد از DOM کار کن و تصویرها را با دانلود یک contact sheet از canvas بررسی کن.

## صدا (Gemini TTS)

- مدل: `gemini-3.8-flash-tts` (`config.json` → `tts_model`). سهمیه‌ی رایگان: **۱۰ درخواست در روز برای هر پروژه‌ی Google Cloud**؛ کلید جدید از همان پروژه چیزی اضافه نمی‌کند. `tts.py` روی 429 به کلید بعدی می‌رود.
- ضبط با `--batch 7`: یک درخواست برای هر شخصیت، تقسیم در مکث‌ها. `--speakers a,b` برای اجرای موازی هر کلید در یک پروسه.
- سبک صدا انگلیسی در `config.json` → `speakers.<name>.style`، جدا از متن. دستور فارسی طولانی پیش از متن، خودش خوانده می‌شود.
- بازیگران نهایی: راوی Achernar (کلید ۵)، هوشیار Algieba (کلید ۴)، مهندس Orus (کلید ۵)، دکتر امامی Schedar (کلید ۵)، فهیمی Charon (کلید ۴). آزمون صدا: `tools/voice_audition.py` → `auditions/`.

## کار روی دو سیستم

- بعد از clone یا pull: `./tools/setup.sh` (ویندوز: `tools\run.cmd setup`) — همه‌چیز را بررسی می‌کند (Python، Pillow، ffmpeg و فیلترهایش، فونت‌ها، کلیدهای `.env` بدون چاپ مقدار، gflow و ورودش، رسانه‌های هر قسمت، git) و لینک داده‌های Claude را می‌سازد. برای هر کمبود، دستور رفع مخصوص همان سیستم‌عامل را چاپ می‌کند.
- **پایتون همیشه `python3` است و همیشه از محیط ایزوله‌ی `.venv/` داخل پروژه** (در git نیست). هیچ پکیجی در پایتون سیستم (ویندوز یا لینوکس) نصب نمی‌شود: نه `pip install` سراسری، نه `apt install python3-*`. ساخت/به‌روزرسانی: `bash tools/venv.sh` (ویندوز: `tools\run.cmd venv`) — با uv اگر هست، کش در `.cache/uv`. اسکریپت‌های `tools/*.sh` خودشان `.venv` را اول PATH می‌گذارند؛ دستی: لینوکس `.venv/bin/python3 tools/x.py`، ویندوز `.venv\Scripts\python3 tools\x.py` یا `tools\run.cmd x.py ...`.
- پیش‌نیازها: `sudo apt install ffmpeg python3-venv`؛ gflow: `uv tool install gflow-cli` و سپس `gflow auth login --browser chrome --profile main`؛ افزونه‌ی Claude in Chrome در Chrome همان سیستم.

### ویندوز

- یک سیستم ویندوز است (پروژه در `D:\claude\jucstic-12`). اسکریپت‌های `tools/*.sh` خودشان سیستم‌عامل را تشخیص می‌دهند (`tools/platform.sh`: `IS_WIN`، `PY`، `install_hint`) و روی ویندوز داخل **Git Bash** اجرا می‌شوند.
- از PowerShell یا cmd: `tools\run.cmd <setup|build|save_key|link_claude_data|venv> [args]`، یا `tools\run.cmd <name>.py [args]` برای اجرای `tools/<name>.py` با `python3` ِ `.venv` — Git Bash را پیدا می‌کند (نه bash مربوط به WSL) و به سیاست اجرای PowerShell نیازی ندارد.
- `python3` سراسری ویندوز فقط میان‌بُر Microsoft Store است؛ برای همین `tools/venv.sh` در `.venv\Scripts\` یک `python3.exe` می‌گذارد و همه‌جا همان صدا زده می‌شود. پایتون سیستم فقط پایه‌ی ساخت venv است.
- پیش‌نیازها روی ویندوز: `winget install Git.Git Python.Python.3.13 Gyan.FFmpeg astral-sh.uv`، سپس `tools\run.cmd venv` و `uv tool install gflow-cli`.
- متن راست‌به‌چپ فارسی در Pillow به FriBiDi نیاز دارد و Pillow ویندوز آن را ندارد. `tools/venv.sh` روی ویندوز `libfribidi-0.dll` را از بسته‌ی رسمی MSYS2 (`mingw-w64-ucrt-x86_64-fribidi-1.0.18`، با چک‌سام SHA-256 ثابت) در `.venv/dll` می‌گذارد و با فایل `_project_dlls.pth` در site-packages ِ venv بارش می‌کند؛ بیرون از پروژه چیزی تغییر نمی‌کند. `setup.sh` آن را بررسی می‌کند (لینوکس: `sudo apt install libfribidi0`).
- خروجی ویدیو: `config.json` → `video.encoder` = `"amf"` یعنی کارت گرافیک AMD (`h264_amf`). `config.video_codec_args()` یک بار با یک خروجی آزمایشی بررسی می‌کند AMF روی همین سیستم کار می‌کند؛ اگر نه (مثلاً لینوکس) خودش libx264 می‌گیرد. نتیجه در `.cache/amf_<نام سیستم>.txt` می‌ماند؛ بعد از تعمیر درایور آن را پاک کن.
- `.gitattributes` پایان خط `*.sh` را LF نگه می‌دارد (با `core.autocrlf` ویندوز، CRLF باعث خطای bash می‌شود).
- کد پایتون فایل‌ها را همیشه UTF-8 می‌خواند/می‌نویسد (`encoding="utf-8"` یا `config.read`/`config.write`)؛ پیش‌فرض ویندوز کدپیج ANSI است و فارسی را خراب می‌کند. در کد تازه هم همین را رعایت کن.
- فونت‌ها: مسیرهای `config.json` نسبی‌اند (`assets/fonts/`) و روی هر دو سیستم یکی‌اند؛ اگر فایلی نبود `config.font_path()` در `C:\Windows\Fonts` و `%LOCALAPPDATA%\Microsoft\Windows\Fonts` (لینوکس: `/usr/share/fonts` و ...) می‌گردد.
- داده‌های Claude روی ویندوز: `%USERPROFILE%\.claude\projects\D--claude-jucstic-12` و `%LOCALAPPDATA%\claude-cli-nodejs\Cache\D--claude-jucstic-12`؛ `link_claude_data.sh` به‌جای symlink از junction استفاده می‌کند (بدون نیاز به admin). بهتر است وقتی هیچ جلسه‌ی Claude این پروژه باز نیست اجرا شود.
- `GFLOW_BIN` در `.env` اختیاری است؛ اگر آن مسیر روی سیستم نبود، `gflow` از PATH استفاده می‌شود (`config.gflow_bin()`).
- در git: کد، تنظیمات، `.env`، متن‌ها، فونت‌ها، موسیقی، کتاب، حافظه. **خارج از git** (با Syncthing/rsync جابه‌جا شود): `*.png *.jpg *.mp4 *.wav`، `output/`، `.claude/claude-data/`.
- روال: پیش از کار `git pull`، بعد از کار commit و `git push`. یک چت را هم‌زمان روی دو سیستم ادامه نده.
