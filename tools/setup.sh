#!/usr/bin/env bash
# Prepares and checks this project on any machine (run after `git clone` / `git pull`).
#   ./tools/setup.sh            check everything + link Claude's data into the project
#   ./tools/setup.sh --no-link  check only
# It installs nothing with sudo by itself: for each missing piece it prints the command to run.
set -uo pipefail
P="$(cd "$(dirname "$0")/.." && pwd)"
cd "$P"
LINK=1; [ "${1:-}" = "--no-link" ] && LINK=0
ok=0; bad=0; fixes=()
pass() { echo "  ✓ $1"; ok=$((ok+1)); }
fail() { echo "  ✗ $1"; bad=$((bad+1)); [ -n "${2:-}" ] && fixes+=("$2"); }
warn() { echo "  ! $1"; }

echo "== ابزارهای سیستم"
command -v python3 >/dev/null && pass "python3 $(python3 -c 'import sys;print(sys.version.split()[0])')" || fail "python3 نیست" "sudo apt install python3"
python3 -c 'import PIL' 2>/dev/null && pass "Pillow $(python3 -c 'import PIL;print(PIL.__version__)')" || fail "Pillow نیست" "sudo apt install python3-pil"
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then
  pass "$(ffmpeg -hide_banner -version | head -1 | cut -d' ' -f1-3)"
  f="$(ffmpeg -hide_banner -filters 2>/dev/null)"; e="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
  for x in chromakey loudnorm sidechaincompress zoompan amix afade; do grep -qw "$x" <<<"$f" || fail "فیلتر ffmpeg «$x» نیست" "sudo apt install ffmpeg"; done
  grep -qw libx264 <<<"$e" || fail "ffmpeg بدون libx264" "sudo apt install ffmpeg"
else
  fail "ffmpeg/ffprobe نیست" "sudo apt install ffmpeg"
fi

echo "== فایل‌های پروژه"
python3 - <<'EOF' && pass "فونت‌ها (assets/fonts)" || fail "فونتی در assets/fonts کم است" "git pull"
import json, pathlib, sys
c = json.load(open("config.json"))["fonts"]
need = [c["vazir"].format(w) for w in ("Black", "Bold", "Medium", "SemiBold")] + [c["arabic"]]
miss = [p for p in need if not pathlib.Path(p).exists()]
print("    missing:", *miss) if miss else None
sys.exit(1 if miss else 0)
EOF
[ -f assets/music.mp3 ] && pass "موسیقی (assets/music.mp3)" || warn "assets/music.mp3 نیست (ویدیو بدون موسیقی ساخته می‌شود)"
[ -f source/034.pdf ] && pass "کتاب (source/034.pdf)" || fail "source/034.pdf نیست" "git pull"

echo "== .env (فقط نام‌ها بررسی می‌شود، مقدارها چاپ نمی‌شوند)"
if [ -f .env ]; then
  python3 - <<'EOF'
import sys; sys.path.insert(0, "tools")
from config import env
e = env()
for k in ["GEMINI_API_KEY", "GEMINI_TTS_MODEL", "GFLOW_PROFILE", "GFLOW_PROJECT"]:
    print(("  ✓ " if e.get(k) else "  ✗ ") + k + ("" if e.get(k) else " خالی است"))
n = sum(1 for k, v in e.items() if k.startswith("GEMINI_API_KEY") and v)
print(f"  ✓ {n} کلید Gemini")
EOF
else
  fail ".env نیست" "git pull   (یا: bash tools/save_key.sh)"
fi

echo "== Google Flow (gflow)"
if gb="$(python3 -c 'import sys;sys.path.insert(0,"tools");from config import gflow_bin;print(gflow_bin())' 2>/dev/null)"; then
  pass "gflow: $gb ($("$gb" --version 2>/dev/null | head -1))"
  prof="$(python3 -c 'import sys;sys.path.insert(0,"tools");from config import env;print(env().get("GFLOW_PROFILE","main"))')"
  if GFLOW_CLI_UPDATE_CHECK=0 timeout 60 "$gb" auth status --profile "$prof" >/dev/null 2>&1; then   # no credits used
    pass "gflow وارد شده (پروفایل $prof)"
  else
    warn "gflow برای پروفایل «$prof» وارد نشده یا وضعیتش معلوم نیست → gflow auth login --browser chrome --profile $prof"
  fi
else
  fail "gflow نیست (فقط برای ساخت تصویر/لایه لازم است)" "uv tool install gflow-cli"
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
[ -n "$(git config credential.helper)" ] && pass "credential.helper: $(git config credential.helper)" || warn "توکن GitHub هر بار پرسیده می‌شود → git config --global credential.helper 'cache --timeout=28800'"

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
