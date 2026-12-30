#!/usr/bin/env python3
"""Export YouTube-valid chapter timestamps (starting at 00:00, ascending, each >=10s)
from an edl.json and optional config.json."""

import argparse
import json
import re


def clean_label(text):
    text = re.sub(r"^\d+\s*[•·\-]\s*", "", text).strip()
    return text.replace("  •  ", " - ")


def fmt_ts(sec):
    s = int(round(sec))
    h, rem = divmod(s, 3600)
    m, sec_rem = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec_rem:02d}" if h else f"{m:02d}:{sec_rem:02d}"


def main():
    ap = argparse.ArgumentParser(description="Generate YouTube chapter timestamps from EDL.")
    ap.add_argument("--edl", required=True)
    ap.add_argument("--config", help="Optional config.json to resolve human-readable pill labels")
    ap.add_argument("--min-gap", type=float, default=10.0, help="Minimum chapter length in seconds")
    args = ap.parse_args()

    with open(args.edl) as f:
        segs = json.load(f)

    label_map = {}
    if args.config:
        with open(args.config) as f:
            cfg = json.load(f)
        for ch in cfg.get("chapters", []):
            label_map[ch["key"]] = clean_label(ch["label"])
        for st in cfg.get("phone_steps", []):
            label_map[st["key"]] = st["title"]

    raw_events = []
    t = 0.0
    for i, s in enumerate(segs):
        if i == 0:
            raw_events.append((0.0, "Intro"))
        elif s.get("pill"):
            key = s["pill"]
            raw_events.append((t, label_map.get(key, key)))
        elif s.get("bg") and (not raw_events or raw_events[-1][1] != label_map.get(s["bg"], s["bg"])):
            key = s["bg"]
            raw_events.append((t, label_map.get(key, key)))
        t += float(s["out_dur"])

    # Filter consecutive chapters shorter than min_gap (keeping 00:00 always)
    merged = []
    for ts, label in raw_events:
        if not merged:
            merged.append((ts, label))
            continue
        if ts - merged[-1][0] >= args.min_gap:
            merged.append((ts, label))

    # Drop trailing chapter if shorter than min_gap before end
    while len(merged) > 1 and (t - merged[-1][0]) < args.min_gap:
        merged.pop()

    for ts, label in merged:
        print(f"{fmt_ts(ts)} {label}")
    print(f"\n# {len(merged)} chapters | total duration {fmt_ts(t)}")


if __name__ == "__main__":
    main()
