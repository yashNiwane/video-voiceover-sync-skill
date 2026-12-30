# `video-voiceover-sync-skill`

A reusable, open-source **AI Agent Skill** for accurately editing, syncing,
highlighting, and rendering polished `1920×1080` tutorial/demo videos from
separate voiceover audio tracks and desktop/mobile screen recordings.

Designed following the standard Agent Skills layout (`SKILL.md` + `scripts/` +
`references/` + `examples/`) so **any coding agent** (Antigravity, Claude Code,
Codex, Cursor, OpenHands, etc.) or human editor can drop it in and run the full
pipeline deterministically.

## What This Skill Produces

- **Exact millisecond audio-video sync** matched to spoken cues using FFmpeg
  silence detection, visual transition detection, and dense frame auditing.
- **Zero-detour cleanup** (strips unintended tab visits, stray flashes,
  premature toasts, double-taps, and trailing idle frames).
- **Edge-matched `1920×1080` desktop framing** (crops OS window title bar and
  blends seamlessly with sidebar/content colors).
- **Branded vertical mobile mockup showcase** (`9:19.5` phone recordings placed
  inside a rounded bezel with drop shadow, glass step cards, and live progress
  indicator).
- **Locked-to-UI highlight callouts** (subtle rounded spotlight borders + soft
  glow + optional pill tags applied *before* zoom so they never drift).
- **Restrained `1.15x–1.24x` smoothstep zooms** rendered with 2× supersampling
  for zero jitter, chained continuously across consecutive shots (`in → hold → out`).
- **Broadcast-ready audio** (loudness normalized to `-16 LUFS`, `48 kHz` AAC
  stereo, automatic silent-track exclusion, clean inter-part pauses).
- **Mandatory verification & YouTube chapter export** (`0` decode error check,
  sampled verification contact sheets, and `>= 10s` validated chapter timestamps).

## Requirements

- `ffmpeg` and `ffprobe` on `PATH`
- Python 3.10+
- `Pillow` (`pip install Pillow`)
- Any standard sans-serif TTF font (`Liberation Sans`, `DejaVu Sans`, or `FreeSans` — auto-detected)

## Repository Layout

```text
video-voiceover-sync-skill/
├── README.md
├── LICENSE
├── .gitignore
└── skill/
    └── video-voiceover-sync/
        ├── SKILL.md
        ├── scripts/
        │   ├── probe_and_audit.py     # Probe media, detect silences & transitions, build contact sheets & coord grids
        │   ├── generate_assets.py     # Render PNG overlays, chapter pills, phone bezel cards, title & end cards
        │   ├── render_video.py        # Build normalized master audio, render EDL segments w/ highlights & zoom, mux MP4
        │   ├── verify_video.py        # Decode check, stream summary, verification contact sheets & spot checks
        │   └── export_chapters.py     # Generate validated >=10s YouTube chapter timestamps from EDL JSON
        ├── references/
        │   ├── edl-schema.md          # Complete JSON schema for config.json and edl.json
        │   ├── sync-and-edit-guide.md # Auditing methodology, highlight/zoom rules & FFmpeg pitfalls
        │   └── youtube-kit-template.md# Reusable YouTube upload metadata & privacy checklist
        └── examples/
            ├── sample_project_config.json
            └── sample_edl.json
```

## Installation (for Any Agent)

### Option 1: Download the Release Zip
Download the **v1.0.0** archive from
[GitHub Releases](https://github.com/yashNiwane/video-voiceover-sync-skill/releases/tag/v1.0.0)
(or directly grab
[v1.0.0.zip](https://github.com/yashNiwane/video-voiceover-sync-skill/archive/refs/tags/v1.0.0.zip)),
extract it, and copy `skill/video-voiceover-sync/` into your agent's skills
directory.

### Option 2: Clone into Workspace or Global Skills
```bash
git clone https://github.com/yashNiwane/video-voiceover-sync-skill.git

# Antigravity (workspace)
mkdir -p .agents/skills
cp -r video-voiceover-sync-skill/skill/video-voiceover-sync .agents/skills/

# Antigravity (global)
mkdir -p ~/.gemini/config/skills
cp -r video-voiceover-sync-skill/skill/video-voiceover-sync ~/.gemini/config/skills/

# Claude Code / generic agentskills.io directory
mkdir -p ~/.claude/skills
cp -r video-voiceover-sync-skill/skill/video-voiceover-sync ~/.claude/skills/
```

### Option 3: Point an Agent Directly at `SKILL.md`
Tell any agent:
> Read `skill/video-voiceover-sync/SKILL.md` and follow it to assemble my
> voiceovers and screen recordings into a synced 1080p video.

## Quickstart

```bash
SKILL=skill/video-voiceover-sync

# 1. Probe, detect pauses & transitions, create timestamped audit sheets
python3 "$SKILL/scripts/probe_and_audit.py" --input-dir ./raw_assets --work-dir ./work

# 2. Generate 100px coordinate grids for exact highlight bounding boxes
python3 "$SKILL/scripts/probe_and_audit.py" --grid-video ./raw_assets/desktop.webm --grid-times 30,88,116.5 --work-dir ./work

# 3. Copy & edit sample config + EDL, then generate PNG overlays
cp "$SKILL/examples/sample_project_config.json" ./work/config.json
cp "$SKILL/examples/sample_edl.json" ./work/edl.json
python3 "$SKILL/scripts/generate_assets.py" --config ./work/config.json --out-dir ./work/overlays

# 4. Smoke-test specific segments, then render & mux
python3 "$SKILL/scripts/render_video.py" --config ./work/config.json --edl ./work/edl.json --work-dir ./work --build-audio --output ./output.mp4

# 5. Verify decode integrity and inspect visual contact sheets
python3 "$SKILL/scripts/verify_video.py" --video ./output.mp4 --edl ./work/edl.json --out-dir ./work/verify

# 6. Export YouTube chapter timestamps
python3 "$SKILL/scripts/export_chapters.py" --edl ./work/edl.json --config ./work/config.json
```

## License

MIT License — see [LICENSE](./LICENSE).
