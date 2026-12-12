# فونت‌های پروژه
فونت‌ها داخل پروژه نگه داشته می‌شوند تا روی هر سیستمی (لینوکس و ویندوز) بدون نصب، یکسان رندر شود. مسیرها در `config.json` → `fonts` نسبی و نسبت به ریشه‌ی پروژه‌اند (`assets/fonts/...`) و روی هر دو سیستم‌عامل یکی‌اند؛ چیزی برای ویندوز عوض نمی‌شود.

- Vazirmatn (Saber Rastikerdar) — SIL Open Font License 1.1
- Noto Naskh Arabic (Google) — SIL Open Font License 1.1

## اگر فونتی اینجا نبود
`tools/config.py` → `font_path()` اول همین پوشه را می‌گردد و فقط اگر فایلی نبود، پوشه‌های فونت سیستم را به نام فایل جستجو می‌کند:

| سیستم | پوشه‌ها |
|---|---|
| ویندوز | `C:\Windows\Fonts` و `%LOCALAPPDATA%\Microsoft\Windows\Fonts` (فونتی که فقط برای کاربر نصب شده) |
| لینوکس | `/usr/share/fonts`، `/usr/local/share/fonts`، `~/.local/share/fonts`، `~/.fonts` |

نصب فونت روی سیستم لازم نیست؛ راه درست این است که فایل در `assets/fonts/` باشد (`git pull`). `tools/setup.sh` نشان می‌دهد فونت‌ها از کدام پوشه خوانده می‌شوند.
