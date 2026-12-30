---
name: video-voiceover-sync
description: >-
  Use this skill when the user asks to assemble, edit, re-sync, or polish a
  tutorial, walkthrough, or product demo video from separate voiceover audio
  files, transcripts, and desktop or mobile screen recordings (including zip
  archives of raw assets). Covers probing and silence detection, dense frame
  auditing, removing accidental detours, exact millisecond audio-video sync,
  edge-matched 1080p framing, mobile mockup cards, minimal rounded UI
  highlight callouts, smooth 2x-supersampled zooms, batch rendering, full
  decode/visual verification, and YouTube chapter export.
---

# Video Voiceover Sync & Polish

Turn raw voiceover tracks (e.g., `Part 1.mp3`..`Part N.mp3`), an optional
transcript, and desktop/mobile screen recordings into a tightly synced,
1920×1080 walkthrough video with minimal UI highlights, restrained smooth
zooms, and clean mobile showcase framing.

## Prerequisites

- `ffmpeg` and `ffprobe` on `PATH`
- Python 3.10+ with `Pillow` (`pip install Pillow`)
- TrueType sans-serif fonts (auto-detected: `LiberationSans`, `DejaVuSans`, or `FreeSans`)

## End-to-End Workflow

### 1. Inventory & Extract Source Assets
If assets are archived (e.g., `.zip` on disk or Google Drive), extract them
into a clean project directory without modifying originals. Never invent or
drop relevant recordings unless clearly accidental detours.

### 2. Probe Media & Generate Audit Sheets
Run [probe_and_audit.py](./scripts/probe_and_audit.py) to inspect every file's
codec, resolution, frame rate, duration, audio volume (flag silent phone
tracks!), voiceover silence midpoints (`silencedetect`), visual transition
timestamps, timestamped contact sheets, and optional 100px coordinate grids:

```bash
python3 scripts/probe_and_audit.py \
  --input-dir /path/to/raw_assets \
  --work-dir /path/to/work \
  --step-desktop 3 --step-short 1 --step-phone 1
```

If a section contains rapid UI actions (e.g., toggle switches, modals,
dropdowns, typing), extract **0.5s–1.0s dense frames** and **coordinate grids**
for those exact timestamps before writing the Edit Decision List (EDL):

```bash
python3 scripts/probe_and_audit.py \
  --grid-video /path/to/screencast.webm \
  --grid-times 30,88,116.5,144,215 \
  --work-dir /path/to/work
```

### 3. Audit Spoken Cues vs. Exact Screen Actions
Listen to or transcribe each voiceover file and map every spoken sentence to its
exact silence midpoint and the **real** visual moment in the recording:
- Match state transitions precisely (e.g., when narration says *"currently off,
  turn it on"*, show the OFF frame first, then the actual click turning ON).
- Trim out accidental detours, stray flashes, premature toasts, double-taps,
  and trailing idle footage.
- Prefer gentle speed adjustments (`0.45x–1.6x`) for active actions and crisp
  static holds (`hold_desktop` / `hold_phone`) for conceptual explanations.
- Avoid freezing mid-spinner or mid-hover-glitch.

See [sync-and-edit-guide.md](./references/sync-and-edit-guide.md) for the full
checklist and common FFmpeg pitfalls.

### 4. Configure Branding & Generate Reusable Overlays
Copy [sample_project_config.json](./examples/sample_project_config.json) to
`work/config.json`, customize titles, chapter pills, edge-match colors, phone
step cards, and accent palette, then generate all PNG overlays:

```bash
python3 scripts/generate_assets.py \
  --config /path/to/work/config.json \
  --out-dir /path/to/work/overlays
```

### 5. Author the Edit Decision List (`edl.json`)
Author `work/edl.json` following [edl-schema.md](./references/edl-schema.md)
and [sample_edl.json](./examples/sample_edl.json). Rules for clean output:
- Ensure the sum of segment `out_dur` values matches the concatenated master
  audio duration (including inter-part `gap_seconds`).
- Place **rounded spotlight highlight boxes** (`color`, `rect`, `label`, `pos`)
  in raw source coordinates; the renderer transforms them automatically to
  `1920×1080` and applies them **before** zoom so boxes stay pixel-locked.
- Use **subtle zooms (`1.15x–1.24x`)** sparingly — only on small UI controls,
  toggles, modals, dropdowns, inputs, toasts, and approval panels. Chain
  consecutive shots with matching `(z, cx, cy)` using `in → hold → out`.
- Keep chapter pills in empty top-bar whitespace so they never cover UI text.

### 6. Smoke-Test, Render in Batches, and Mux
Test 1–2 complex zoomed/highlighted segments first and visually inspect them:

```bash
python3 scripts/render_video.py \
  --config /path/to/work/config.json \
  --edl /path/to/work/edl.json \
  --work-dir /path/to/work \
  --test-segments 9,10
```

Then render all segments in safe batches (resumable, avoids timeouts), and
concat-mux with loudness-normalized `48 kHz` AAC audio:

```bash
python3 scripts/render_video.py --config work/config.json --edl work/edl.json --work-dir work --build-audio --range 0 30
python3 scripts/render_video.py --config work/config.json --edl work/edl.json --work-dir work --range 30 60
python3 scripts/render_video.py --config work/config.json --edl work/edl.json --work-dir work --range 60 999
python3 scripts/render_video.py --config work/config.json --edl work/edl.json --work-dir work --mux-only --output /path/to/final.mp4
```

### 7. Mandatory Visual, Audio & Decode Verification
Run [verify_video.py](./scripts/verify_video.py) on the rendered MP4:

```bash
python3 scripts/verify_video.py \
  --video /path/to/final.mp4 \
  --edl /path/to/work/edl.json \
  --out-dir /path/to/work/verify
```

Visually inspect **every** generated contact sheet and spot-check full-res
frames for:
- `0` decode errors and A/V duration drift `< 0.1s`
- Every highlight box and pill label aligned with zero text overlap
- Exact OFF→ON / modal / dropdown / toast timing against voiceover cues
- Clean mobile mockup rounded mask and glass option cards
- No accidental detours, stray flashes, or clipped sidebar labels

If anything is off, fix only the affected segment indices (`--only 5,61,82`),
re-run `--mux-only`, and re-inspect those exact frames.

### 8. Optional: YouTube Chapters & Upload Kit
Export validated ascending YouTube chapters (starting at `00:00`, every chapter
`>= 10s`) directly from `edl.json`:

```bash
python3 scripts/export_chapters.py \
  --edl /path/to/work/edl.json \
  --config /path/to/work/config.json
```

Pair with [youtube-kit-template.md](./references/youtube-kit-template.md) and
remind the user to check for visible personal data (phone numbers, email,
keyboard autofill strips) before publishing publicly.
