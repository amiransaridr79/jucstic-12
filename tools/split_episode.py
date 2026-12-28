#!/usr/bin/env python3
"""Split a 'دادگستر جهان' episode video into 3 semantic parts with branded overlays.

- Keeps 100% of original video/audio/subtitles intact (never cuts or mutes speech).
- Cuts only at provided clean sentence + scene boundaries.
- Top-right pill badge mirrors render_ep.py's top-left badge (x-mirrored, y=210, h=84):
    0.0..4.0s -> "بخش ۱/۲/۳"
    4.0s..end -> "@dadgostar.ai"
- Parts 1 & 2 get a clean 2.6s outro card appended AFTER the clip ends:
    blurred dark last frame + "ادامه در بخش ۲/۳" + divider + "ذخیره کن تا گم نکنی" + "@dadgostar.ai"
- Part 3 uses the episode's own closing CTA card (no extra outro appended).
"""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
MARGIN_X = 56
BADGE_Y = 210
BADGE_H = 84
BADGE_R = 42

GOLD = (226, 186, 104)
IVORY = (250, 244, 230)
INK = (10, 14, 24)
MUTED = (202, 200, 195)

FONT_DIR = Path("/home/amir/code/AntiGravity/jucstic-12/assets/fonts")
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

DEFAULT_HANDLE = "@dadgostar.ai"


def load_font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Vazirmatn-{weight}.ttf"), size)


def draw_panel(size, radius, fill, outline, width=3) -> Image.Image:
    """Supersampled smooth rounded pill/panel matching render_ep.py."""
    s = 2
    pw, ph = size
    im = Image.new("RGBA", (pw * s, ph * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        [width, width, pw * s - width - 1, ph * s - width - 1],
        radius=radius * s,
        fill=fill,
        outline=outline,
        width=width * s,
    )
    return im.resize((pw, ph), Image.Resampling.LANCZOS)


def measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, direction: str = "rtl"):
    bbox = draw.textbbox((0, 0), text, font=font, direction=direction)
    return bbox[2] - bbox[0], bbox[3] - bbox[1], bbox


def make_badge_overlay(text: str, weight: str = "Bold", size: int = 40, text_color=GOLD,
                       border_alpha: int = 255, fill_alpha: int = 175, direction: str = "rtl",
                       pad_x: int = 34) -> Image.Image:
    """Transparent 1080x1920 PNG containing only the top-right pill badge."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    f = load_font(weight, size)
    tw, th, bbox = measure_text(draw, text, f, direction=direction)
    bw = int(tw) + pad_x * 2
    bx = W - MARGIN_X - bw
    by = BADGE_Y

    pill = draw_panel((bw, BADGE_H), BADGE_R, INK + (fill_alpha,), GOLD + (border_alpha,), 3)
    canvas.alpha_composite(pill, (bx, by))

    # Visually center glyphs inside pill
    tx = bx + (bw - tw) / 2 - bbox[0]
    ty = by + (BADGE_H - th) / 2 - bbox[1] - 1
    draw.text((tx, ty), text, font=f, fill=text_color + (255,), direction=direction)
    return canvas


def make_outro_card(last_frame_path: Path, next_part_num: int, handle: str) -> Image.Image:
    """1080x1920 RGB outro card on blurred, darkened last frame."""
    bg = Image.open(last_frame_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=30))
    tint = Image.new("RGBA", (W, H), INK + (182,))
    canvas = Image.alpha_composite(bg.convert("RGBA"), tint)
    d = ImageDraw.Draw(canvas)

    # Slight radial-like vignette darkening top/bottom
    f_title = load_font("ExtraBold", 82)
    f_sub = load_font("Medium", 46)
    f_handle = load_font("Medium", 38)

    title = f"ادامه در بخش {str(next_part_num).translate(FA_DIGITS)}"
    sub = "ذخیره کن تا گم نکنی"

    tw, th, tb = measure_text(d, title, f_title, direction="rtl")
    sw, sh, sb = measure_text(d, sub, f_sub, direction="rtl")
    hw, hh, hb = measure_text(d, handle, f_handle, direction="ltr")

    cx = W / 2
    # Center block around y=940
    title_y = 825
    line_y = 965
    sub_y = 1005
    handle_y = 1098

    # Subtle drop shadow for crisp legibility
    d.text((cx - tw / 2 - tb[0], title_y - tb[1] + 4), title, font=f_title, fill=(0, 0, 0, 120), direction="rtl")
    d.text((cx - tw / 2 - tb[0], title_y - tb[1]), title, font=f_title, fill=GOLD + (255,), direction="rtl")

    # Gold divider
    d.rounded_rectangle([cx - 210, line_y, cx + 210, line_y + 4], radius=2, fill=GOLD + (210,))

    d.text((cx - sw / 2 - sb[0], sub_y - sb[1]), sub, font=f_sub, fill=IVORY + (255,), direction="rtl")
    d.text((cx - hw / 2 - hb[0], handle_y - hb[1]), handle, font=f_handle, fill=MUTED + (240,), direction="ltr")

    return canvas.convert("RGB")


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Command failed:\n{' '.join(cmd)}\n\nSTDERR:\n{r.stderr[-3000:]}")
    return r


def get_duration(path: Path) -> float:
    r = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return float(r.stdout.strip())


def render_part(
    src: Path,
    out_path: Path,
    start: float,
    end: float,
    part_num: int,
    has_outro: bool,
    handle: str = DEFAULT_HANDLE,
    badge_duration: float = 4.0,
    outro_duration: float = 2.6,
    tmp_dir: Path = None,
):
    seg_dur = end - start
    assert seg_dur > 1.0, f"Invalid segment duration {seg_dur}"

    badge_part_png = tmp_dir / f"badge_part{part_num}.png"
    badge_id_png = tmp_dir / "badge_id.png"

    make_badge_overlay(
        f"بخش {str(part_num).translate(FA_DIGITS)}",
        weight="Bold", size=40, text_color=GOLD, border_alpha=255, fill_alpha=180, direction="rtl", pad_x=34,
    ).save(badge_part_png)

    make_badge_overlay(
        handle,
        weight="Medium", size=31, text_color=IVORY, border_alpha=190, fill_alpha=170, direction="ltr", pad_x=28,
    ).save(badge_id_png)

    # Render main segment with exact trim, clean fade-in/out badge swap, NO audio changes except encoding
    main_mp4 = tmp_dir / f"main_p{part_num}.mp4" if has_outro else out_path
    fade_d = 0.35
    b_out = max(1.5, badge_duration - fade_d)

    # Subtle 30ms audio edge fade only at cut silence edges to prevent sample-boundary clicks
    audio_filters = ["aresample=48000"]
    if start > 0.05:
        audio_filters.append("afade=t=in:st=0:d=0.04")
    if has_outro:
        audio_filters.append(f"afade=t=out:st={seg_dur - 0.06:.3f}:d=0.06")

    filter_complex = (
        f"[0:v]setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[base];"
        f"[1:v]format=rgba,fade=t=out:st={b_out:.3f}:d={fade_d:.3f}:alpha=1[bpart];"
        f"[2:v]format=rgba,fade=t=in:st={badge_duration - 0.10:.3f}:d={fade_d:.3f}:alpha=1[bid];"
        f"[base][bpart]overlay=0:0:format=auto:shortest=1[v1];"
        f"[v1][bid]overlay=0:0:format=auto:shortest=1,format=yuv420p[vout];"
        f"[0:a]asetpts=PTS-STARTPTS,{','.join(audio_filters)}[aout]"
    )

    run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{start:.4f}", "-t", f"{seg_dur:.4f}", "-i", str(src),
        "-loop", "1", "-t", f"{seg_dur + 0.5:.4f}", "-i", str(badge_part_png),
        "-loop", "1", "-t", f"{seg_dur + 0.5:.4f}", "-i", str(badge_id_png),
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(main_mp4),
    ])

    if not has_outro:
        print(f"Part {part_num}: {out_path} ({get_duration(out_path):.2f}s) [no extra outro]")
        return

    # Extract last clean frame of segment (from original source, without top-right badge)
    last_jpg = tmp_dir / f"last_p{part_num}.png"
    run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{max(start, end - 0.08):.4f}", "-i", str(src),
        "-frames:v", "1", str(last_jpg),
    ])

    outro_png = tmp_dir / f"outro_p{part_num}.png"
    make_outro_card(last_jpg, part_num + 1, handle).save(outro_png)

    outro_mp4 = tmp_dir / f"outro_p{part_num}.mp4"
    run([
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-t", f"{outro_duration:.3f}", "-i", str(outro_png),
        "-f", "lavfi", "-t", f"{outro_duration:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-filter_complex", f"[0:v]fps={FPS},fade=t=in:st=0:d=0.28,fade=t=out:st={outro_duration - 0.25:.3f}:d=0.25,format=yuv420p[v]",
        "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", str(outro_mp4),
    ])

    # Concatenate main + outro cleanly
    concat_txt = tmp_dir / f"concat_p{part_num}.txt"
    concat_txt.write_text(f"file '{main_mp4}'\nfile '{outro_mp4}'\n", encoding="utf-8")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c", "copy", "-movflags", "+faststart",
        str(out_path),
    ])
    print(f"Part {part_num}: {out_path} ({get_duration(out_path):.2f}s) [seg={seg_dur:.2f}s + outro={outro_duration:.2f}s]")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--cuts", required=True, help="Comma-separated end/start pairs or cut points: e.g. '67.72:67.75,132.84:132.87'")
    p.add_argument("--handle", default=DEFAULT_HANDLE)
    p.add_argument("--badge-duration", type=float, default=4.0)
    p.add_argument("--outro-duration", type=float, default=2.6)
    args = p.parse_args()

    src = Path(args.src)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    total = get_duration(src)

    # Parse cuts into [(start, end), ...]
    raw_cuts = [c.strip() for c in args.cuts.split(",") if c.strip()]
    segments = []
    cur_start = 0.0
    for c in raw_cuts:
        if ":" in c:
            seg_end, next_start = map(float, c.split(":"))
        else:
            seg_end = next_start = float(c)
        segments.append((cur_start, seg_end))
        cur_start = next_start
    segments.append((cur_start, total))

    with tempfile.TemporaryDirectory(prefix="dadgostar_split_") as td:
        tmp_dir = Path(td)
        for i, (s, e) in enumerate(segments, start=1):
            out_path = out_dir / f"{args.prefix}_part{i}.mp4"
            has_outro = i < len(segments)
            render_part(
                src=src,
                out_path=out_path,
                start=s,
                end=e,
                part_num=i,
                has_outro=has_outro,
                handle=args.handle,
                badge_duration=args.badge_duration,
                outro_duration=args.outro_duration,
                tmp_dir=tmp_dir,
            )


if __name__ == "__main__":
    main()
