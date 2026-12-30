#!/usr/bin/env python3
"""Probe media files, detect speech silences & UI transitions, build timestamped
audit contact sheets, and render 100px coordinate grids for exact highlight boxes."""

import argparse
import glob
import json
import os
import re
import subprocess
from PIL import Image, ImageDraw, ImageFont

AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
VIDEO_EXTS = (".mp4", ".webm", ".mov", ".mkv", ".avi")


def find_font(bold=True):
    patterns = (
        [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    )
    for p in patterns:
        if os.path.exists(p):
            return p
    found = glob.glob("/usr/share/fonts/**/*Sans*.ttf", recursive=True)
    return found[0] if found else None


def load_font(size, bold=True):
    fp = find_font(bold)
    return ImageFont.truetype(fp, size) if fp else ImageFont.load_default()


def ffprobe_info(path):
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True, text=True, check=True,
    )
    return json.loads(r.stdout)


def detect_volume(path):
    r = subprocess.run(
        ["ffmpeg", "-i", path, "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    mean_v = max_v = None
    for line in r.stderr.splitlines():
        if "mean_volume:" in line:
            mean_v = line.split("mean_volume:")[1].strip()
        elif "max_volume:" in line:
            max_v = line.split("max_volume:")[1].strip()
    return mean_v, max_v


def detect_silences(path, noise_db="-35dB", min_dur=0.30):
    r = subprocess.run(
        ["ffmpeg", "-i", path, "-af", f"silencedetect=noise={noise_db}:d={min_dur}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    out, start = [], None
    for line in r.stderr.splitlines():
        m1 = re.search(r"silence_start:\s*([0-9.]+)", line)
        m2 = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line)
        if m1:
            start = float(m1.group(1))
        if m2 and start is not None:
            end, dur = float(m2.group(1)), float(m2.group(2))
            out.append({"start": round(start, 3), "end": round(end, 3), "mid": round((start + end) / 2, 3), "dur": round(dur, 3)})
            start = None
    return out


def detect_transitions(path, fps=2, threshold=2.0):
    w, h = 80, 48
    cmd = ["ffmpeg", "-v", "quiet", "-i", path, "-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.check_output(cmd)
    fsize = w * h * 3
    n = len(raw) // fsize
    hits = []
    if n < 2:
        return hits
    prev = raw[:fsize]
    for i in range(1, n):
        cur = raw[i * fsize:(i + 1) * fsize]
        diff = sum(abs(a - b) for a, b in zip(cur[::6], prev[::6])) / (fsize // 6)
        if diff >= threshold:
            hits.append({"t": round(i / fps, 2), "diff": round(diff, 2)})
        prev = cur
    return hits


def dump_contact_sheets(src, out_dir, prefix, step=3.0, tile_w=540, cols=4, per_sheet=24, t_start=0.0, t_end=None):
    info = ffprobe_info(src)
    dur = float(info["format"]["duration"])
    end = min(dur, t_end) if t_end is not None else dur
    font = load_font(20, True)

    times = []
    cur = t_start
    while cur < end - 0.1:
        times.append(round(cur, 2))
        cur += step

    os.makedirs(out_dir, exist_ok=True)
    tmp_jpg = os.path.join(out_dir, "_tmp_tile.jpg")
    tiles = []
    for t in times:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-q:v", "4", tmp_jpg],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        im = Image.open(tmp_jpg).convert("RGB")
        th = int(im.height * tile_w / im.width)
        im = im.resize((tile_w, th), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        mm, ss = divmod(t, 60)
        label = f"t={t:6.1f}s ({int(mm):02d}:{ss:04.1f})"
        dr.rectangle([4, 4, 240, 32], fill=(0, 0, 0))
        dr.text((10, 7), label, fill=(255, 235, 0), font=font)
        tiles.append(im)

    if os.path.exists(tmp_jpg):
        os.remove(tmp_jpg)

    saved = []
    for s_idx in range(0, len(tiles), per_sheet):
        chunk = tiles[s_idx:s_idx + per_sheet]
        tw, th = chunk[0].size
        rows = (len(chunk) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * (tw + 4) + 4, rows * (th + 4) + 4), (25, 25, 25))
        for i, tile in enumerate(chunk):
            r, c = divmod(i, cols)
            canvas.paste(tile, (4 + c * (tw + 4), 4 + r * (th + 4)))
        if canvas.width > 2200:
            nh = int(canvas.height * 2200 / canvas.width)
            canvas = canvas.resize((2200, nh), Image.LANCZOS)
        dest = os.path.join(out_dir, f"{prefix}_sheet_{s_idx // per_sheet + 1:02d}.jpg")
        canvas.save(dest, quality=84)
        saved.append(dest)
    return saved


def make_coord_grids(video_path, times, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    font = load_font(20, True)
    saved = []
    for t in times:
        raw_png = os.path.join(out_dir, f"grid_{str(t).replace('.', '_')}_raw.png")
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", video_path, "-frames:v", "1", raw_png],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        im = Image.open(raw_png).convert("RGB")
        d = ImageDraw.Draw(im)
        w, h = im.size
        for x in range(0, w, 100):
            d.line([(x, 0), (x, h)], fill=(255, 0, 128) if x % 200 == 0 else (255, 160, 200), width=1)
            if x % 200 == 0:
                d.text((x + 3, 35), str(x), fill=(220, 0, 90), font=font)
        for y in range(0, h, 100):
            d.line([(0, y), (w, y)], fill=(0, 160, 255) if y % 200 == 0 else (160, 220, 255), width=1)
            if y % 200 == 0:
                d.text((5, y + 3), str(y), fill=(0, 90, 200), font=font)
        out_jpg = os.path.join(out_dir, f"grid_{str(t).replace('.', '_')}.jpg")
        im.resize((min(1280, w), int(min(1280, w) * h / w)), Image.LANCZOS).save(out_jpg, quality=85)
        saved.append(out_jpg)
    return saved


def main():
    ap = argparse.ArgumentParser(description="Audit raw voiceovers and screen recordings.")
    ap.add_argument("--input-dir", help="Directory containing audio and video files")
    ap.add_argument("--work-dir", required=True, help="Output directory for audit reports and images")
    ap.add_argument("--step-desktop", type=float, default=3.0, help="Frame step (s) for desktop videos > 60s")
    ap.add_argument("--step-short", type=float, default=1.0, help="Frame step (s) for short videos <= 60s")
    ap.add_argument("--step-phone", type=float, default=1.0, help="Frame step (s) for vertical phone recordings")
    ap.add_argument("--silence-noise", default="-35dB", help="Noise floor for ffmpeg silencedetect")
    ap.add_argument("--silence-min", type=float, default=0.30, help="Minimum silence duration (s)")
    ap.add_argument("--grid-video", help="Single video path for generating 100px coordinate grids")
    ap.add_argument("--grid-times", help="Comma-separated timestamps (s) for coordinate grids")
    ap.add_argument("--skip-transitions", action="store_true", help="Skip pixel-diff transition detection")
    args = ap.parse_args()

    os.makedirs(args.work_dir, exist_ok=True)

    if args.grid_video:
        if not args.grid_times:
            ap.error("--grid-times is required with --grid-video")
        times = [float(x.strip()) for x in args.grid_times.split(",") if x.strip()]
        saved = make_coord_grids(args.grid_video, times, os.path.join(args.work_dir, "coords"))
        print("Saved coordinate grids:")
        for s in saved:
            print(" ", s)
        return

    if not args.input_dir:
        ap.error("Provide --input-dir or --grid-video")

    report = {"audio": [], "video": []}
    sheet_dir = os.path.join(args.work_dir, "audit_sheets")

    for fn in sorted(os.listdir(args.input_dir)):
        path = os.path.join(args.input_dir, fn)
        if not os.path.isfile(path):
            continue
        low = fn.lower()
        if low.endswith(AUDIO_EXTS):
            info = ffprobe_info(path)
            dur = float(info["format"]["duration"])
            mean_v, max_v = detect_volume(path)
            silences = detect_silences(path, args.silence_noise, args.silence_min)
            entry = {"file": fn, "duration": round(dur, 4), "mean_volume": mean_v, "max_volume": max_v, "silences": silences}
            report["audio"].append(entry)
            print(f"[AUDIO] {fn}: {dur:.2f}s | mean={mean_v} max={max_v} | {len(silences)} silences")
        elif low.endswith(VIDEO_EXTS):
            info = ffprobe_info(path)
            dur = float(info["format"]["duration"])
            vs = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
            aus = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
            w, h = (vs["width"], vs["height"]) if vs else (0, 0)
            is_vertical = h > w
            mean_v, max_v = detect_volume(path) if aus else (None, None)
            silent_track = bool(aus and max_v and max_v.startswith("-9"))
            step = args.step_phone if is_vertical else (args.step_short if dur <= 60 else args.step_desktop)
            prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", os.path.splitext(fn)[0])
            sheets = dump_contact_sheets(path, sheet_dir, prefix, step=step, tile_w=270 if is_vertical else 540, cols=5 if is_vertical else 4)
            trans = [] if args.skip_transitions else detect_transitions(path, fps=4 if dur <= 60 else 2, threshold=6.0 if is_vertical else (0.8 if dur <= 60 else 2.0))
            entry = {
                "file": fn, "duration": round(dur, 4), "width": w, "height": h,
                "is_vertical": is_vertical, "has_audio": bool(aus), "audio_mean": mean_v,
                "audio_max": max_v, "silent_audio_track": silent_track,
                "contact_sheets": sheets, "transitions": trans,
            }
            report["video"].append(entry)
            print(f"[VIDEO] {fn}: {dur:.2f}s {w}x{h} vertical={is_vertical} audio={bool(aus)} silent={silent_track} | {len(sheets)} sheet(s) | {len(trans)} transitions")

    rep_path = os.path.join(args.work_dir, "audit_report.json")
    with open(rep_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Saved full audit report to {rep_path}")


if __name__ == "__main__":
    main()
