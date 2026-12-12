#!/usr/bin/env bash
# Prepares and checks this project on any machine (run after `git clone` / `git pull`).
#   ./tools/setup.sh            check everything + link Claude's data into the project
#   ./tools/setup.sh --no-link  check only
# Linux, or Windows through Git Bash (from PowerShell/cmd: tools\run.cmd setup).
# It installs nothing by itself: for each missing piece it prints the command to run
# (apt on Linux, winget/pip on Windows).
set -uo pipefail
P="$(cd "$(dirname "$0")/.." && pwd)"
cd "$P"
source tools/platform.sh
LINK=1; [ "${1:-}" = "--no-link" ] && LINK=0
ok=0; bad=0; fixes=()
pass() { echo "  ✓ $1"; ok=$((ok+1)); }
fail() { echo "  ✗ $1"; bad=$((bad+1)); [ -n "${2:-}" ] && fixes+=("$2"); }
warn() { echo "  ! $1"; }

if [ "$IS_WIN" = 1 ]; then echo "== سیستم: Windows (Git Bash)"; else echo "== سیستم: Linux"; fi

echo "== پایتون (python3 از محیط ایزوله‌ی .venv؛ چیزی در پایتون سیستم نصب نمی‌شود)"
if command -v python3 >/dev/null && [ "$(command -v python3)" = "$(cd "$VENV_BIN" 2>/dev/null && pwd)/python3" ] && python3 -c 'import sys; assert sys.version_info >= (3, 9)' 2>/dev/null; then
  pass "python3 $(python3 -c 'import sys;print(sys.version.split()[0], "←", sys.prefix)')"
  python3 -c 'import PIL' 2>/dev/null && pass "Pillow $(python3 -c 'import PIL;print(PIL.__version__)') (در .venv)" || fail "Pillow در .venv نیست" "$(install_hint pillow)"
  if python3 -c 'from PIL import features as f; import sys; sys.exit(0 if f.check("raqm") else 1)' 2>/dev/null; then
    pass "متن راست‌به‌چپ فارسی (raqm + FriBiDi $(python3 -c 'from PIL import features as f;print(f.version("fribidi"))'))"
  else
    fail "متن راست‌به‌چپ فارسی کار نمی‌کند (FriBiDi نیست)" "$( [ "$IS_WIN" = 1 ] && echo 'tools\run.cmd venv' || echo 'sudo apt install libfribidi0')"
  fi
else
  fail ".venv ساخته نشده" "$(install_hint pillow)"
  # only for the checks below (reading config, no installs): the system's Python
  if [ "$IS_WIN" = 1 ]; then command -v py >/dev/null && PY=(py -3) || PY=(python); fi
fi

echo "== ابزارهای سیستم"
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then
  pass "$(ffmpeg -hide_banner -version | head -1 | cut -d' ' -f1-3)"
  f="$(ffmpeg -hide_banner -filters 2>/dev/null)"; e="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
  for x in chromakey loudnorm sidechaincompress zoompan amix afade; do grep -qw "$x" <<<"$f" || fail "فیلتر ffmpeg «$x» نیست" "$(install_hint ffmpeg)"; done
  grep -qw libx264 <<<"$e" || fail "ffmpeg بدون libx264" "$(install_hint ffmpeg)"
else
  fail "ffmpeg/ffprobe نیست" "$(install_hint ffmpeg)"
fi
if [ "$IS_WIN" = 1 ]; then
  # with git's core.autocrlf, scripts checked out before .gitattributes existed may have CRLF
  if grep -l $'\r' tools/*.sh >/dev/null 2>&1; then
    fail "اسکریپت‌های tools/*.sh پایان خط ویندوزی (CRLF) دارند" "git rm --cached -r -q tools && git reset -q --hard"
  else
    pass "پایان خط اسکریپت‌ها (LF)"
  fi
fi

echo "== فایل‌های پروژه"
"${PY[@]}" - <<'PYEOF' && pass "فونت‌ها ($(cd "$P" && "${PY[@]}" -c 'import sys;sys.path.insert(0,"tools");from config import font_dir;print(font_dir())' 2>/dev/null))" || fail "فونتی کم است" "git pull"
import sys; sys.path.insert(0, "tools")
from config import font_path, settings
c = settings()["fonts"]
need = [c["vazir"].format(w) for w in ("Black", "Bold", "Medium", "SemiBold")] + [c["arabic"]]
miss = [p for p in need if not font_path(p, required=False)]
print("    missing:", *miss) if miss else None
sys.exit(1 if miss else 0)
PYEOF
[ -f assets/music.mp3 ] && pass "موسیقی (assets/music.mp3)" || warn "assets/music.mp3 نیست (ویدیو بدون موسیقی ساخته می‌شود)"
[ -f source/034.pdf ] && pass "کتاب (source/034.pdf)" || fail "source/034.pdf نیست" "git pull"

echo "== .env (فقط نام‌ها بررسی می‌شود، مقدارها چاپ نمی‌شوند)"
if [ -f .env ]; then
  "${PY[@]}" - <<'PYEOF'
import sys; sys.path.insert(0, "tools")
from config import env
e = env()
for k in ["GEMINI_API_KEY", "GEMINI_TTS_MODEL", "GFLOW_PROFILE", "GFLOW_PROJECT"]:
    print(("  ✓ " if e.get(k) else "  ✗ ") + k + ("" if e.get(k) else " خالی است"))
n = sum(1 for k, v in e.items() if k.startswith("GEMINI_API_KEY") and v)
print(f"  ✓ {n} کلید Gemini")
PYEOF
else
  fail ".env نیست" "git pull   (یا: bash tools/save_key.sh)"
fi

echo "== Google Flow (gflow)"
if gb="$("${PY[@]}" -c 'import sys;sys.path.insert(0,"tools");from config import gflow_bin;print(gflow_bin())' 2>/dev/null)"; then
  pass "gflow: $gb ($("$gb" --version 2>/dev/null | head -1))"
  prof="$("${PY[@]}" -c 'import sys;sys.path.insert(0,"tools");from config import env;print(env().get("GFLOW_PROFILE","main"))')"
  if GFLOW_CLI_UPDATE_CHECK=0 timeout 60 "$gb" auth status --profile "$prof" >/dev/null 2>&1; then   # no credits used
    pass "gflow وارد شده (پروفایل $prof)"
  else
    warn "gflow برای پروفایل «$prof» وارد نشده یا وضعیتش معلوم نیست → gflow auth login --browser chrome --profile $prof"
  fi
else
  fail "gflow نیست (فقط برای ساخت تصویر/لایه لازم است)" "$(install_hint gflow)"
fi

echo "== رسانه‌ها (در git نیستند؛ با rsync/Syncthing از سیستم دیگر بیاورید)"
for ep in episodes/*/; do
  n_img=$(find "$ep/images" -type f 2>/dev/null | wc -l)
  n_lay=$(find "$ep/layers" -type f 2>/dev/null | wc -l)
  n_aud=$(find "$ep/audio" -name '*.wav' 2>/dev/null | wc -l)
  line="$(basename "$ep"): تصویر $n_img، لایه $n_lay، صدا $n_aud"
  if [ "$n_img" -gt 0 ] && [ "$n_lay" -gt 0 ]; then pass "$line"; else warn "$line ← رسانه‌ها هنوز به این سیستم منتقل نشده‌اند"; fi
done

echo "== git"
[ -n "$(git config user.name)" ] && pass "git user: $(git config user.name)" || fail "نام git تنظیم نشده" "git config --global user.name \"amiransaridr79\""
if [ -n "$(git config credential.helper)" ]; then
  pass "credential.helper: $(git config credential.helper)"
elif [ "$IS_WIN" = 1 ]; then
  warn "توکن GitHub هر بار پرسیده می‌شود → git config --global credential.helper manager"
else
  warn "توکن GitHub هر بار پرسیده می‌شود → git config --global credential.helper 'cache --timeout=28800'"
fi

echo "== داده‌های Claude (چت‌ها و حافظه داخل پروژه)"
if [ "$LINK" = 1 ]; then
  bash tools/link_claude_data.sh | sed 's/^/  /'
else
  echo "  (رد شد: --no-link)"
fi

echo
echo "نتیجه: $ok مورد درست، $bad مورد ناقص"
if [ ${#fixes[@]} -gt 0 ]; then
  echo "برای رفع، این‌ها را اجرا کنید:"
  printf '%s\n' "${fixes[@]}" | awk '!seen[$0]++' | sed 's/^/  /'
fi
exit $(( bad > 0 ))
