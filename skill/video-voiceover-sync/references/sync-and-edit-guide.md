# Sync, Highlight, Zoom & FFmpeg Field Guide

Hard-won lessons from auditing and polishing multi-part narrated screen
recordings. Follow these rules to avoid subtle mismatches and visual bugs.

## 1. Auditing & Exact Sync Rules

- **Never rely on 5-second thumbnails alone.** Rapid UI actions — toggle
  switches flipping OFF→ON, modals opening, checkboxes unchecking, dropdowns
  closing, toasts flashing, and accidental double-taps — happen in `0.5s–2.0s`.
  Always inspect **0.5s–2.0s contact sheets** for interactive sections.
- **Check state polarity on every toggle narration.**
  If the voiceover says *"currently off, but you can turn it back on"*, verify
  the first frame literally displays the **OFF/Paused** state and the cut plays
  the actual click to **ON/Active**. Do not start the clip 2 seconds late!
- **Check typed input values on full-res frames.** A tiny `30` vs `1` inside an
  input field can look identical on a 480px thumbnail. Pull a full-res frame
  around the edit moment to confirm the exact displayed value.
- **Cut accidental detours ruthlessly.** Screen recorders frequently capture
  brief wrong-tab clicks, 1–2s flashes between sections, premature toast
  popups, double-toggles, and trailing footage after the walkthrough ends.
- **Exclude silent device audio tracks.** Mobile screen recordings often carry
  a dead AAC track (`mean_volume: -91.0 dB`). Verify with `volumedetect` and
  always replace video audio with the normalized master voiceover WAV.
- **Speed limits:**
  - Active cursor motion / clicks: `0.45x – 1.4x`
  - Repetitive file picking / upload spinners: `2.0x – 3.5x`
  - Conceptual explanations / reading lists: crisp `hold_desktop` or
    `hold_phone` rather than extreme `0.15x` slow-motion.

## 2. Highlight Callouts (Modern, Minimal, Not Noisy)

- Use thin rounded borders (`3–4px`), soft Gaussian outer glow, and a very light
  tint fill (`alpha ~18`). Avoid loud flashing arrows or thick red boxes.
- **Semantic color coding** helps viewers scan instantly:
  - Blue `#2563EB` — navigation, informational panels, options
  - Amber `#D97706` — paused, disabled, OFF, awaiting payment
  - Emerald `#10B981` — active, ON, saved, approved, completed
- **Label placement discipline:**
  - Sidebar tabs (`x < 300`): always use `"pos": "right"` so labels float into
    the content margin and never overlap sidebar text or clip off the left edge.
  - Right-panel status badges above content rows: use `"pos": "bottom_right"`
    when `"top"` would cover an order ID or card header.
  - Always fade highlights in/out (`0.25s`) so they feel gentle, not jarring.

## 3. Restraint on Zoom-In / Zoom-Out

- **Max zoom:** `1.15x – 1.24x` for desktop `1080p` tutorials. Larger zooms
  feel dizzying and cut off helpful surrounding context.
- **Zoom only when it helps legibility:** small toggle switches, modals,
  pricing tier inputs, payment gateway rows, dropdown menus, retention fields,
  notification toasts, and right-side approval panels. Keep overview & wide
  browsing shots steady at `1.0x`.
- **Chain consecutive shots continuously:** When three adjacent segments focus
  on the same area, use identical `(z, cx, cy)` with `in → hold → out` so the
  camera pushes in once, stays locked, and pulls out cleanly with zero jumps.
- **Lock highlights *before* zoom:** Composite highlight PNGs onto the
  unzoomed `1920×1080` canvas *before* applying `zoompan` so boxes stay glued
  to the exact UI buttons during camera motion. Keep chapter pills *after*
  `zoompan` so they remain fixed in the top bar.

## 4. Common FFmpeg & Pillow Gotchas

1. **`zoompan` integer-rounding jitter:** Running `zoompan` directly on
   `1920×1080` causes 1px wobble during slow zooms. Upscale the composited
   frame to `3840×2160` (`2×`) right before `zoompan=d=1:s=1920x1080:fps=30`.
2. **`shortest=1` cutting segments early:** With VP9 `.webm` inputs and
   `setpts`, `:shortest=1` on `overlay` can truncate a segment slightly short.
   Use explicit `trim=duration={out_dur:.4f},setpts=PTS-STARTPTS` at the end of
   every filtergraph instead (let `overlay` hold the last frame cleanly).
3. **Pillow RGBA drawing replaces alpha:** Calling `ImageDraw.Draw(rgba_img)`
   with a semi-transparent fill *overwrites* the pixel's alpha channel instead
   of blending it, producing washed-out flat grey boxes over dark gradients.
   Always draw translucent shapes onto a separate blank `RGBA` overlay image,
   then call `Image.alpha_composite(base, overlay)`.
4. **Uniform concat specs:** Encode every segment independently with identical
   `-c:v libx264 -pix_fmt yuv420p -r 30 -video_track_timescale 30000 -an` and
   `-movflags +faststart` on the final mux so `-c:v copy` concat has zero PTS
   glitches or browser playback stalls.
5. **Per-segment resumable batching:** Long tutorials (10–20 min) can hit
   command timeouts if rendered in one pass. Render in `--range` batches of
   ~25–30 segments, test 1–2 complex segments first with `--test-segments`, and
   re-render only modified indices with `--only` before running `--mux-only`.
6. **Loudness normalization:** Run `loudnorm=I=-16:TP=-1.5:LRA=11` per audio
   part before concatenating to eliminate volume jumps between separate voice
   recordings.
