#!/usr/bin/env python3
"""Render a synced 1920x1080 video from a config.json + edl.json with:
- Per-part loudness normalization (-16 LUFS default) and configurable pauses
- Edge-matched desktop framing & rounded mobile mockup compositing
- Rounded spotlight highlight callouts locked BEFORE zoom transforms
- 2x-supersampled smoothstep zoom-in/zoom-out effects
- Resumable --range, --only, --test-segments, and --mux-only modes."""

import argparse
import glob
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def find_font():
    for p in (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if os.path.exists(p):
            return p
    found = glob.glob("/usr/share/fonts/**/*Sans*.ttf", recursive=True)
    return found[0] if found else None


def load_font(size):
    fp = find_font()
    return ImageFont.truetype(fp, size) if fp else ImageFont.load_default()


def resolve_path(base_dir, p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(base_dir, p))


def probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def run_ffmpeg(cmd, label):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {label}:\n{r.stderr[-1800:]}")


class Geometry:
    def __init__(self, cfg):
        self.cw, self.ch = cfg.get("canvas", [1920, 1080])
        dl = cfg.get("desktop_layout", {})
        self.crop_top = dl.get("crop_top", 0)
        self.crop_bottom = dl.get("crop_bottom", 0)
        self.raw_w, self.raw_h = dl.get("raw_size", [self.cw, self.ch])
        self.cropped_h = self.raw_h - self.crop_top - self.crop_bottom
        # Fit cropped desktop inside canvas while preserving aspect ratio (even dims)
        scale_w = self.cw / self.raw_w
        scale_h = self.ch / self.cropped_h
        self.scale = min(scale_w, scale_h)
        self.fit_w = int(round(self.raw_w * self.scale / 2)) * 2
        self.fit_h = int(round(self.cropped_h * self.scale / 2)) * 2
        self.off_x = (self.cw - self.fit_w) / 2.0
        self.off_y = (self.ch - self.fit_h) / 2.0

    def raw_to_out(self, x, y):
        return (self.off_x + x * self.scale, self.off_y + (y - self.crop_top) * self.scale)


def make_highlight_png(path, geom, boxes):
    w, h = geom.cw, geom.ch
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    f_lbl = load_font(19)

    for b in boxes:
        rx0, ry0, rx1, ry1 = b["rect"]
        x0, y0 = geom.raw_to_out(rx0, ry0)
        x1, y1 = geom.raw_to_out(rx1, ry1)
        x0, y0, x1, y1 = int(x0) - 4, int(y0) - 4, int(x1) + 4, int(y1) + 4
        col = tuple(b.get("color", [37, 99, 235]))
        rad = b.get("radius", 12)

        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(
            [x0 - 3, y0 - 3, x1 + 3, y1 + 3], radius=rad + 3, outline=(*col, 150), width=8
        )
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(7)))

        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(*col, 18), outline=(*col, 245), width=4)

        lbl = b.get("label")
        if lbl:
            bb = d.textbbox((0, 0), lbl, font=f_lbl)
            lw, lh = bb[2] - bb[0] + 24, 30
            pos = b.get("pos", "top")
            if pos == "top":
                lx = max(16, min(w - lw - 16, x0))
                ly = max(56, y0 - lh - 8)
            elif pos == "top_right":
                lx = max(16, min(w - lw - 16, x1 - lw))
                ly = max(56, y0 - lh - 8)
            elif pos == "bottom":
                lx = max(16, min(w - lw - 16, x0))
                ly = min(h - lh - 12, y1 + 8)
            elif pos == "bottom_right":
                lx = max(16, min(w - lw - 16, x1 - lw))
                ly = min(h - lh - 12, y1 + 8)
            elif pos == "right":
                lx = min(w - lw - 16, x1 + 12)
                ly = max(56, (y0 + y1 - lh) // 2)
            else:  # left
                lx = max(16, x0 - lw - 12)
                ly = max(56, (y0 + y1 - lh) // 2)
            d.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=15, fill=(*col, 245))
            d.text((lx + lw // 2, ly + lh // 2), lbl, font=f_lbl, fill=(255, 255, 255, 255), anchor="mm")

        im = Image.alpha_composite(im, layer)

    im.save(path)
    return path


def zoom_filter(zoom_spec, out_dur, fps, geom):
    if not zoom_spec:
        return None
    z_max = float(zoom_spec["z"])
    cx, cy = geom.raw_to_out(zoom_spec["cx"], zoom_spec["cy"])
    mode = zoom_spec.get("mode", "inout")
    ramp = min(0.9, out_dur * 0.30)
    nf = max(2, int(round(out_dur * fps)))
    rf = max(2, int(round(ramp * fps)))
    dz = z_max - 1.0

    def ss(expr):
        return f"(({expr})*({expr})*(3-2*({expr})))"

    if mode == "in":
        z_expr = f"if(lt(on,{rf}),1+{dz:.4f}*{ss(f'on/{rf}')},{z_max:.4f})"
    elif mode == "out":
        z_expr = f"if(lt(on,{nf - rf}),{z_max:.4f},{z_max:.4f}-{dz:.4f}*{ss(f'(on-{nf - rf})/{rf}')})"
    elif mode == "hold":
        z_expr = f"{z_max:.4f}"
    else:
        z_expr = (
            f"if(lt(on,{rf}),1+{dz:.4f}*{ss(f'on/{rf}')},"
            f"if(gt(on,{nf - rf}),{z_max:.4f}-{dz:.4f}*{ss(f'(on-{nf - rf})/{rf}')},{z_max:.4f}))"
        )

    w2, h2 = geom.cw * 2, geom.ch * 2
    cx2, cy2 = cx * 2.0, cy * 2.0
    x_expr = f"max(0,min(iw-iw/zoom,{cx2:.1f}-iw/zoom/2))"
    y_expr = f"max(0,min(ih-ih/zoom,{cy2:.1f}-ih/zoom/2))"
    return (
        f"scale={w2}:{h2}:flags=bilinear,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d=1:s={geom.cw}x{geom.ch}:fps={fps},"
        f"format=yuv420p"
    )


def build_master_audio(cfg, cfg_dir, out_wav):
    parts = [resolve_path(cfg_dir, p) for p in cfg.get("audio_parts", [])]
    if not parts:
        raise ValueError("config.json has no audio_parts")
    gap = float(cfg.get("gap_seconds", 0.5))
    lufs = cfg.get("audio_loudness_lufs", -16)

    inputs, fc = [], []
    for i, p in enumerate(parts):
        inputs += ["-i", p]
        pad = f",apad=pad_dur={gap}" if i < len(parts) - 1 and gap > 0 else ""
        fc.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,loudnorm=I={lufs}:TP=-1.5:LRA=11{pad}[a{i}]")
    if len(parts) == 1:
        fc.append("[a0]anull[aout]")
    else:
        concat_in = "".join(f"[a{i}]" for i in range(len(parts)))
        fc.append(f"{concat_in}concat=n={len(parts)}:v=0:a=1[aout]")

    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
           "-map", "[aout]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", out_wav]
    run_ffmpeg(cmd, "master_audio")
    dur = probe_dur(out_wav)
    print(f"Built {out_wav}: {dur:.4f}s ({len(parts)} part(s), gap={gap}s, {lufs} LUFS)")
    return dur


def render_segment(idx, seg, cfg, cfg_dir, work_dir, geom):
    fps = int(cfg.get("fps", 30))
    ov_dir = os.path.join(work_dir, "overlays")
    hl_dir = os.path.join(work_dir, "highlights")
    seg_dir = os.path.join(work_dir, "segments")
    os.makedirs(hl_dir, exist_ok=True)
    os.makedirs(seg_dir, exist_ok=True)

    sources = {k: resolve_path(cfg_dir, v) for k, v in cfg.get("sources", {}).items()}
    pl = cfg.get("phone_layout", {"x": 1222, "y": 42, "width": 460, "height": 996})

    out_path = os.path.join(seg_dir, f"seg_{idx:03d}.mp4")
    kind = seg["kind"]
    out_dur = float(seg["out_dur"])

    if kind in ("desktop", "hold_desktop"):
        src_path = sources[seg["src"]]
        crop_expr = f"crop={geom.raw_w}:{geom.cropped_h}:0:{geom.crop_top}"
        scale_expr = f"scale={geom.fit_w}:{geom.fit_h}:flags=lanczos"
        if kind == "desktop":
            ss, src_dur = float(seg["ss"]), float(seg["src_dur"])
            pts = out_dur / src_dur
            inputs = ["-ss", f"{ss:.3f}", "-t", f"{src_dur:.3f}", "-i", src_path]
            vprep = f"[0:v]setpts={pts:.6f}*(PTS-STARTPTS),{crop_expr},{scale_expr},fps={fps},format=yuv420p[vid]"
        else:
            tmp_png = os.path.join(seg_dir, f"hold_{idx:03d}.png")
            run_ffmpeg(["ffmpeg", "-y", "-ss", f"{float(seg['t_frame']):.3f}", "-i", src_path, "-frames:v", "1", tmp_png], f"extract_{idx}")
            inputs = ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", tmp_png]
            vprep = f"[0:v]{crop_expr},{scale_expr},fps={fps},format=yuv420p[vid]"

        inputs += ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, "desktop_bg.png")]
        fc = [vprep, f"[1:v]fps={fps},format=yuv420p[bg]", "[bg][vid]overlay=(W-w)/2:(H-h)/2[cur]"]
        cur = "[cur]"
        inp_idx = 2

        for h_item in seg.get("hl", []):
            hp = os.path.join(hl_dir, f"hl_{idx:03d}_{h_item['name']}.png")
            make_highlight_png(hp, geom, h_item["boxes"])
            inputs += ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", hp]
            fi_st = max(0.0, float(h_item.get("st", 0.1)))
            fo_st = max(fi_st + 0.25, min(out_dur - 0.30, float(h_item.get("et", out_dur - 0.1)) - 0.25))
            fc.append(
                f"[{inp_idx}:v]fps={fps},format=rgba,"
                f"fade=t=in:st={fi_st:.2f}:d=0.25:alpha=1,"
                f"fade=t=out:st={fo_st:.2f}:d=0.25:alpha=1[h{inp_idx}]"
            )
            fc.append(f"{cur}[h{inp_idx}]overlay=0:0[ch{inp_idx}]")
            cur = f"[ch{inp_idx}]"
            inp_idx += 1

        zf = zoom_filter(seg.get("zoom"), out_dur, fps, geom)
        if zf:
            fc.append(f"{cur}{zf}[zm]")
            cur = "[zm]"

        pill = seg.get("pill")
        if pill:
            inputs += ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, f"{pill}.png")]
            fd_out = min(4.6, max(1.5, out_dur - 0.5))
            fc.append(f"[{inp_idx}:v]fps={fps},format=rgba,fade=t=in:st=0.15:d=0.30:alpha=1,fade=t=out:st={fd_out:.2f}:d=0.40:alpha=1[p{inp_idx}]")
            fc.append(f"{cur}[p{inp_idx}]overlay=0:0[cp{inp_idx}]")
            cur = f"[cp{inp_idx}]"
            inp_idx += 1

        extra = seg.get("extra")
        if extra == "opening_title":
            inputs += ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, "opening_title.png")]
            fo = max(1.0, min(5.8, out_dur - 0.9))
            fc.append(f"[{inp_idx}:v]fps={fps},format=rgba,fade=t=in:st=0:d=0.45:alpha=1,fade=t=out:st={fo:.2f}:d=0.80:alpha=1[ot]")
            fc.append(f"{cur}[ot]overlay=0:0[cot]")
            cur = "[cot]"
        elif extra == "next_banner":
            inputs += ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, "next_banner.png")]
            fi = min(3.5, out_dur * 0.2)
            fo = max(fi + 0.6, out_dur - 0.7)
            fc.append(f"[{inp_idx}:v]fps={fps},format=rgba,fade=t=in:st={fi:.2f}:d=0.5:alpha=1,fade=t=out:st={fo:.2f}:d=0.5:alpha=1[nb]")
            fc.append(f"{cur}[nb]overlay=0:0[cnb]")
            cur = "[cnb]"
        elif extra == "end_fade":
            fc.append(f"{cur}fade=t=out:st={max(0, out_dur - 0.7):.3f}:d=0.7:color=#0F172A[cf]")
            cur = "[cf]"

        fc.append(f"{cur}trim=duration={out_dur:.4f},setpts=PTS-STARTPTS,format=yuv420p[out]")

    elif kind in ("phone", "hold_phone"):
        src_path = sources[seg["src"]]
        pw, ph, px_x, px_y = pl["width"], pl["height"], pl["x"], pl["y"]
        if kind == "phone":
            ss, src_dur = float(seg["ss"]), float(seg["src_dur"])
            pts = out_dur / src_dur
            inputs = ["-ss", f"{ss:.3f}", "-t", f"{src_dur:.3f}", "-i", src_path]
            vprep = f"[0:v]setpts={pts:.6f}*(PTS-STARTPTS),scale={pw}:{ph}:flags=lanczos,fps={fps},format=rgba[pv]"
        else:
            tmp_png = os.path.join(seg_dir, f"hold_{idx:03d}.png")
            run_ffmpeg(["ffmpeg", "-y", "-ss", f"{float(seg['t_frame']):.3f}", "-i", src_path, "-frames:v", "1", tmp_png], f"extract_{idx}")
            inputs = ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", tmp_png]
            vprep = f"[0:v]scale={pw}:{ph}:flags=lanczos,fps={fps},format=rgba[pv]"

        inputs += [
            "-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, f"{seg['bg']}.png"),
            "-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, "phone_mask.png"),
        ]
        fc = [
            vprep,
            f"[2:v]fps={fps},format=gray[pm]",
            "[pv][pm]alphamerge[pva]",
            f"[1:v]fps={fps},format=rgba[bg]",
            f"[bg][pva]overlay={px_x}:{px_y},trim=duration={out_dur:.4f},setpts=PTS-STARTPTS,format=yuv420p[out]",
        ]

    elif kind == "end_card":
        inputs = ["-loop", "1", "-t", f"{out_dur:.3f}", "-i", os.path.join(ov_dir, "end_card.png")]
        fc = [
            f"[0:v]fps={fps},fade=t=in:st=0:d=0.6:color=#0F172A,"
            f"fade=t=out:st={max(0.1, out_dur - 0.8):.3f}:d=0.8:color=black,"
            f"trim=duration={out_dur:.4f},setpts=PTS-STARTPTS,format=yuv420p[out]"
        ]
    else:
        raise ValueError(f"Unknown segment kind: {kind}")

    cmd = [
        "ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
        "-map", "[out]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-video_track_timescale", str(fps * 1000),
        out_path,
    ]
    run_ffmpeg(cmd, f"seg_{idx:03d} ({kind})")
    actual = probe_dur(out_path)
    print(f"  [seg {idx:03d}] {kind:12s} zoom={bool(seg.get('zoom'))!s:5s} hl={len(seg.get('hl', []))} target={out_dur:6.2f}s actual={actual:6.2f}s diff={actual - out_dur:+.3f}s")
    return out_path, actual


def main():
    ap = argparse.ArgumentParser(description="Render a synced video from config.json and edl.json.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--edl", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--output", help="Final MP4 output path (required unless --range / --only / --test-segments)")
    ap.add_argument("--build-audio", action="store_true", help="Build/rebuild master_audio.wav from config audio_parts")
    ap.add_argument("--workers", type=int, default=2, help="Parallel ffmpeg workers")
    ap.add_argument("--range", nargs=2, type=int, metavar=("START", "END"), help="Render slice [START, END)")
    ap.add_argument("--only", help="Comma-separated segment indices to re-render (e.g. 5,61,82)")
    ap.add_argument("--test-segments", help="Alias for --only; skips muxing")
    ap.add_argument("--mux-only", action="store_true", help="Skip rendering; concatenate existing segments + audio")
    args = ap.parse_args()

    cfg_dir = os.path.dirname(os.path.abspath(args.config))
    with open(args.config) as f:
        cfg = json.load(f)
    with open(args.edl) as f:
        segs = json.load(f)

    os.makedirs(args.work_dir, exist_ok=True)
    master_wav = os.path.join(args.work_dir, "master_audio.wav")
    if args.build_audio or (not os.path.exists(master_wav) and not (args.only or args.test_segments or args.range)):
        audio_total = build_master_audio(cfg, cfg_dir, master_wav)
    else:
        audio_total = probe_dur(master_wav) if os.path.exists(master_wav) else 0.0

    geom = Geometry(cfg)
    target_sum = sum(float(s["out_dur"]) for s in segs)
    print(f"EDL: {len(segs)} segments | target_sum={target_sum:.3f}s | master_audio={audio_total:.3f}s (diff={target_sum - audio_total:+.3f}s)")

    if not args.mux_only:
        only_str = args.only or args.test_segments
        if only_str:
            indices = [int(x.strip()) for x in only_str.split(",") if x.strip()]
        elif args.range:
            indices = list(range(max(0, args.range[0]), min(len(segs), args.range[1])))
        else:
            indices = list(range(len(segs)))

        print(f"Rendering {len(indices)} segment(s) with {args.workers} worker(s)...")
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            futs = [ex.submit(render_segment, i, segs[i], cfg, cfg_dir, args.work_dir, geom) for i in indices]
            for fut in futs:
                fut.result()

        if only_str or args.range:
            print("Requested partial render complete.")
            return

    if not args.output:
        ap.error("--output is required for muxing")

    seg_dir = os.path.join(args.work_dir, "segments")
    concat_txt = os.path.join(args.work_dir, "concat.txt")
    total_v = 0.0
    with open(concat_txt, "w") as f:
        for i in range(len(segs)):
            p = os.path.join(seg_dir, f"seg_{i:03d}.mp4")
            if not os.path.exists(p):
                raise FileNotFoundError(f"Missing segment: {p}")
            total_v += probe_dur(p)
            f.write(f"file '{os.path.abspath(p)}'\n")

    print(f"Concatenating {len(segs)} segments (sum={total_v:.3f}s) with master_audio ({audio_total:.3f}s)...")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-i", master_wav,
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", args.output,
    ]
    run_ffmpeg(cmd, "final_mux")
    fd = probe_dur(args.output)
    sz = os.path.getsize(args.output) / (1024 * 1024)
    print(f"DONE: {args.output} | duration={fd:.2f}s | size={sz:.2f} MB")


if __name__ == "__main__":
    main()
