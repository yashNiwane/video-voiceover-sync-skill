#!/usr/bin/env python3
"""Verify a rendered MP4: full decode error check, stream/duration alignment,
and labeled contact sheets sampled at every EDL segment midpoint."""

import argparse
import glob
import json
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont


def find_font():
    for p in (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(p):
            return p
    found = glob.glob("/usr/share/fonts/**/*Sans*.ttf", recursive=True)
    return found[0] if found else None


def main():
    ap = argparse.ArgumentParser(description="Verify decoded integrity, A/V sync, and visual frames.")
    ap.add_argument("--video", required=True, help="Path to rendered MP4")
    ap.add_argument("--edl", help="Optional path to edl.json to sample every segment midpoint")
    ap.add_argument("--out-dir", required=True, help="Directory for verification contact sheets")
    ap.add_argument("--per-sheet", type=int, default=24)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    fp_font = find_font()
    font = ImageFont.truetype(fp_font, 18) if fp_font else ImageFont.load_default()

    # 1. Stream probe
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", args.video],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(pr.stdout)
    v_dur = a_dur = None
    for s in info["streams"]:
        print(f"[STREAM] {s['codec_type']} {s['codec_name']} {s.get('width','')}x{s.get('height','')} fps={s.get('r_frame_rate')} sr={s.get('sample_rate','')} dur={s.get('duration')}")
        if s["codec_type"] == "video":
            v_dur = float(s.get("duration") or info["format"]["duration"])
        elif s["codec_type"] == "audio":
            a_dur = float(s.get("duration") or info["format"]["duration"])
    if v_dur is not None and a_dur is not None:
        drift = abs(v_dur - a_dur)
        print(f"[SYNC] video={v_dur:.3f}s audio={a_dur:.3f}s drift={drift:.3f}s")
        if drift > 0.25:
            print("WARNING: A/V drift exceeds 0.25s!")

    # 2. Full decode + volume check
    dr = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", args.video, "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    errs = [l for l in dr.stderr.splitlines() if l.strip() and "volumedetect" not in l]
    print(f"[DECODE] errors={len(errs)}")
    for e in errs[:10]:
        print("  ", e)
    for l in dr.stderr.splitlines():
        if "volume:" in l.lower():
            print(f"[AUDIO] {l.strip()}")

    # 3. Extract verification tiles
    points = []
    if args.edl:
        with open(args.edl) as f:
            segs = json.load(f)
        t = 0.0
        for i, s in enumerate(segs):
            dur = float(s["out_dur"])
            mid = t + dur * 0.5
            tag = s.get("pill") or s.get("bg") or s.get("extra") or s["kind"]
            points.append((mid, f"s{i:02d} {tag}"))
            t += dur
    else:
        total = float(info["format"]["duration"])
        step = max(1.0, total / 24.0)
        cur = 0.5
        while cur < total - 0.2:
            points.append((cur, "sample"))
            cur += step

    tiles = []
    tmp_jpg = os.path.join(args.out_dir, "_tmp.jpg")
    for t, label in points:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", args.video, "-frames:v", "1", "-q:v", "3", tmp_jpg],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        im = Image.open(tmp_jpg).convert("RGB").resize((480, 270), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 240, 480, 270], fill=(10, 15, 30))
        mm, ss = divmod(int(t), 60)
        d.text((8, 245), f"{mm:02d}:{ss:02d}  {label[:36]}", fill=(255, 255, 255), font=font)
        tiles.append(im)
    if os.path.exists(tmp_jpg):
        os.remove(tmp_jpg)

    cols = 4
    for s_idx in range(0, len(tiles), args.per_sheet):
        chunk = tiles[s_idx:s_idx + args.per_sheet]
        rows = (len(chunk) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * 484 + 4, rows * 274 + 4), (20, 20, 20))
        for j, tile in enumerate(chunk):
            r, c = divmod(j, cols)
            canvas.paste(tile, (4 + c * 484, 4 + r * 274))
        out_path = os.path.join(args.out_dir, f"verify_sheet_{s_idx // args.per_sheet + 1:02d}.jpg")
        canvas.save(out_path, quality=88)
        print(f"[SHEET] saved {out_path} ({len(chunk)} frames)")

    if errs:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
