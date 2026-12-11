#!/usr/bin/env python3
"""Voice auditions: each character reads one line in each candidate voice. Usage:
  python3 tools/voice_audition.py --key 3 --model gemini-3.8-flash-tts
Output: auditions/<character>_<voice>.wav and auditions/all.mp3
"""
import argparse, base64, json, subprocess, sys, urllib.error, urllib.request, wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT, api_keys

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"

CAST = {
    "narrator": dict(fa="راوی", voices=["Sulafat", "Achernar"],
                     direction="زنی حدوداً سی‌وپنج‌ساله، با صدای بسیار نرم، گرم و آرامش‌بخش، آهسته و دلنشین",
                     line="یه سؤال ساده، که خیلیا جوابشو نمی‌دونن: باور به امام زمان، از کِی شروع شد؟"),
    "hooshyar": dict(fa="هوشیار", voices=["Gacrux", "Algieba"],
                     direction="مردی شصت‌وپنج‌ساله با صدای بم، مردانه، بسیار نرم، مهربان و آرامش‌بخش، مثل استادی باحوصله",
                     line="کورکورانه نیست. با تحقیق قبولش کردم. ولی حاضرم دوباره، با هم بررسیش کنیم."),
    "mohandes": dict(fa="مهندس", voices=["Alnilam", "Orus"],
                     direction="مردی سی‌ساله با صدای مردانه و پُر، کنجکاو و کمی تردیدآمیز",
                     line="آقای هوشیار، شما واقعاً به امامِ غایب ایمان دارید؟ از روی تحقیقه؟"),
    "doctor": dict(fa="دکتر امامی", voices=["Rasalgethi", "Schedar"],
                   direction="مردی پنجاه‌ساله با صدای بم و مردانه، جدی و تحصیل‌کرده",
                   line="بعضیا نوشتن که مهدی‌باوری، اولِ اسلام اصلاً نبوده."),
    "fahimi": dict(fa="فهیمی", voices=["Algenib", "Charon"],
                   direction="مردی شصت‌ساله با صدای بم، خش‌دار و مردانه، محترم و منتقد",
                   line="ولی آقای هوشیار، این حدیث‌ها فقط توی کتاب‌های شیعه‌ست، نه کتاب‌های معتبرِ اهل سنت."),
}


def request(key, model, voice, c):
    prompt = f"این جمله را با لحن {c['direction']} بخوان:\n{c['line']}"
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(API.format(m=model), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        msg = json.loads(e.read() or b"{}").get("error", {}).get("message", "")[:160]
        raise RuntimeError(f"HTTP {e.code}: {msg}")
    return base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])


def wav(path, pcm, rate=24000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", type=int, default=1, help="1-based index into the .env keys")
    ap.add_argument("--model", default="gemini-3.8-flash-tts")
    ap.add_argument("--only")
    a = ap.parse_args()
    key = api_keys()[a.key - 1]
    out = ROOT / "auditions"; out.mkdir(exist_ok=True)
    for name, c in CAST.items():
        if a.only and name not in a.only.split(","):
            continue
        for v in c["voices"]:
            f = out / f"{name}_{v}.wav"
            if f.exists():
                continue
            try:
                wav(f, request(key, a.model, v, c)); print(name, v, "ok")
            except RuntimeError as e:
                print(name, v, e)


if __name__ == "__main__":
    main()
