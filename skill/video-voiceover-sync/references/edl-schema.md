# Configuration & EDL Schema

Both files are plain JSON. Paths inside `sources` and `audio_parts` can be
absolute or relative to the directory containing `config.json`.

## `config.json`

```json
{
  "fps": 30,
  "canvas": [1920, 1080],
  "gap_seconds": 0.5,
  "audio_loudness_lufs": -16,
  "audio_parts": [
    "/path/to/Part 1.mp3",
    "/path/to/Part 2.mp3"
  ],
  "sources": {
    "desktop": "/path/to/desktop_screencast.webm",
    "demo": "/path/to/desktop_demo.webm",
    "phone": "/path/to/mobile_recording.mp4"
  },
  "desktop_layout": {
    "crop_top": 28,
    "crop_bottom": 0,
    "raw_size": [1920, 1148],
    "left_bg_rgb": [236, 239, 244],
    "right_bg_rgb": [245, 246, 248]
  },
  "phone_layout": {
    "x": 1222,
    "y": 42,
    "width": 460,
    "height": 996,
    "corner_radius": 38
  },
  "branding": {
    "app_name": "YourApp",
    "opening_tag": "APPLICATION WALKTHROUGH & DEMO",
    "opening_title": "YourApp",
    "opening_subtitle": "Complete Overview & Live Demo",
    "opening_footer": "Desktop Dashboard  •  Mobile Flow  •  Live Approval",
    "next_banner_tag": "UP NEXT  •  END-TO-END DEMO",
    "next_banner_title": "Live Workflow: Mobile Upload & Approval",
    "end_title": "YourApp",
    "end_subtitle": "Complete Overview & Live Demo",
    "end_pill": "Simple  •  Fast  •  Full Control",
    "phone_pill": "LIVE DEMO  •  CUSTOMER PHONE",
    "phone_footer": "YourApp  •  Customer Web Portal",
    "pill_center_x": 1160,
    "pill_center_y": 34,
    "accent_rgb": [37, 99, 235]
  },
  "chapters": [
    {"key": "ch_intro", "label": "1  •  Getting Started"},
    {"key": "ch_settings", "label": "2  •  Settings"}
  ],
  "phone_steps": [
    {
      "key": "ph_step1",
      "step": 1,
      "total_steps": 6,
      "title": "Scan QR Code",
      "subtitle": "Scan the counter QR code\nusing the mobile camera.",
      "highlight_option": null,
      "options": []
    },
    {
      "key": "ph_opt_doc",
      "step": 3,
      "total_steps": 6,
      "title": "Document Printing",
      "subtitle": "Standard A4 / Letter pages and PDFs.",
      "highlight_option": 0,
      "options": [
        ["Document", "Standard PDFs & images"],
        ["ID Card", "Front & back on one sheet"],
        ["Compact", "Multi-column preset"]
      ]
    }
  ]
}
```

### Field Notes
- `desktop_layout.crop_top`: Set to `0` if your recording has no OS title bar,
  or `28`–`40` to strip window chrome cleanly.
- `desktop_layout.left_bg_rgb` / `right_bg_rgb`: Sample edge pixels from the
  sidebar and content areas so pillarbox padding blends invisibly.
- `branding.pill_center_x` / `pill_center_y`: Place chapter pills inside empty
  top-bar whitespace where no buttons, search bars, or badges appear.
- `phone_steps[].highlight_option`: `null` (no cards), `-1` (show all neutrally),
  or `0..N-1` (highlight one option card brightly).

## `edl.json`

A JSON array of ordered segment objects. Sum of `out_dur` should equal
`sum(audio_part_durations) + gap_seconds * (len(audio_parts) - 1)`.

### Segment Kinds

1. **`desktop`** — Trimmed motion clip from a `sources` key.
   ```json
   {
     "kind": "desktop",
     "src": "desktop",
     "ss": 94.5,
     "src_dur": 1.5,
     "out_dur": 2.97,
     "pill": "ch_settings",
     "extra": null,
     "hl": [
       {
         "name": "toggle_off",
         "boxes": [
           {"rect": [1598, 422, 1876, 476], "label": "Currently Paused (OFF)", "pos": "left", "color": [217, 119, 6]}
         ],
         "st": 0.05,
         "et": 2.95
       }
     ],
     "zoom": {"z": 1.18, "cx": 1320, "cy": 490, "mode": "hold"}
   }
   ```
2. **`hold_desktop`** — Crisp static single frame (`t_frame` seconds into source).
   Ideal for explaining conceptual points or reading modal options.
   Supports `hl`, `zoom`, `pill`, and `extra` (`"opening_title"`, `"next_banner"`, `"end_fade"`).
3. **`phone`** — Motion clip from `sources.phone` framed inside a rounded bezel card.
   ```json
   {"kind": "phone", "src": "phone", "ss": 0.0, "src_dur": 3.1, "out_dur": 6.2, "bg": "ph_step1"}
   ```
4. **`hold_phone`** — Crisp held mobile frame (`t_frame`) inside the bezel card.
5. **`end_card`** — Closing branded card with fade-in/fade-out.
   ```json
   {"kind": "end_card", "out_dur": 4.2}
   ```

### Highlight Box Properties
- `rect`: `[x0, y0, x1, y1]` in **raw source video coordinates** (read directly
  from `probe_and_audit.py --grid-video` images). Mapped automatically to
  `1920×1080` after crop and scale.
- `label`: Short optional pill tag (2–4 words).
- `pos`: `"top"` | `"top_right"` | `"bottom"` | `"bottom_right"` | `"left"` | `"right"`.
- `color`: Optional `[R, G, B]` (recommended palette: Blue `[37, 99, 235]` info,
  Amber `[217, 119, 6]` paused/off/awaiting, Green `[16, 185, 129]` active/saved/done).
- `st` / `et`: Fade-in start and fade-out end times (seconds relative to segment start).

### Zoom Object Properties
- `z`: Peak zoom factor (`1.15`–`1.24` recommended; avoid `> 1.30`).
- `cx`, `cy`: Focus center in **raw source coordinates**. Automatically clamped
  so the viewport never shows outside the frame.
- `mode`:
  - `"inout"`: Smooth ease in, hold, ease out (standalone zoom).
  - `"in"`: Smooth ease `1.0 → z` (start of multi-segment zoom).
  - `"hold"`: Stay steady at `z` (middle of multi-segment zoom).
  - `"out"`: Smooth ease `z → 1.0` (end of multi-segment zoom).
