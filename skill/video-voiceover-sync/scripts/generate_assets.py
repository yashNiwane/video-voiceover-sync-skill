#!/usr/bin/env python3
"""Generate reusable RGBA PNG overlays (edge-matched desktop background, opening
title card, top-bar chapter pills, mobile bezel mockup cards with proper alpha
compositing, next-section banner, and closing end card) from a JSON config."""

import argparse
import glob
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def find_font(bold=True):
    candidates = (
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
    for c in candidates:
        if os.path.exists(c):
            return c
    found = glob.glob("/usr/share/fonts/**/*Sans*.ttf", recursive=True)
    return found[0] if found else None


def load_font(size, bold=True):
    fp = find_font(bold)
    return ImageFont.truetype(fp, size) if fp else ImageFont.load_default()


def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m


def make_desktop_bg(out_dir, w, h, left_rgb, right_rgb):
    im = Image.new("RGB", (w, h), tuple(right_rgb))
    ImageDraw.Draw(im).rectangle([0, 0, w // 2, h], fill=tuple(left_rgb))
    im.save(os.path.join(out_dir, "desktop_bg.png"))


def make_opening_title(out_dir, w, h, b, accent):
    im = Image.new("RGBA", (w, h), (15, 23, 42, 110))
    cw, ch = 1040, 380
    cx, cy = (w - cw) // 2, (h - ch) // 2

    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([cx, cy + 16, cx + cw, cy + ch + 16], radius=28, fill=(2, 6, 23, 145))
    im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(24)))

    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=28, fill=(15, 23, 42, 240), outline=(*accent, 190), width=2)
    d.rounded_rectangle([cx + 420, cy + 46, cx + 620, cy + 54], radius=4, fill=(*accent, 255))

    pill_txt = b.get("opening_tag", "WALKTHROUGH & DEMO")
    f_pill = load_font(20, True)
    pb = d.textbbox((0, 0), pill_txt, font=f_pill)
    pw = pb[2] - pb[0] + 44
    d.rounded_rectangle([cx + (cw - pw) // 2, cy + 78, cx + (cw + pw) // 2, cy + 116], radius=19, fill=(30, 58, 138, 220))
    d.text((cx + cw // 2, cy + 97), pill_txt, font=f_pill, fill=(191, 219, 254, 255), anchor="mm")

    d.text((cx + cw // 2, cy + 190), b.get("opening_title", b.get("app_name", "App")), font=load_font(84, True), fill=(255, 255, 255, 255), anchor="mm")
    d.text((cx + cw // 2, cy + 266), b.get("opening_subtitle", "Complete Overview & Demo"), font=load_font(32, False), fill=(203, 213, 225, 255), anchor="mm")
    d.text((cx + cw // 2, cy + 324), b.get("opening_footer", ""), font=load_font(21, False), fill=(148, 163, 184, 255), anchor="mm")

    Image.alpha_composite(im, card).save(os.path.join(out_dir, "opening_title.png"))


def make_chapter_pills(out_dir, w, h, chapters, cx, cy, accent):
    f_ch = load_font(21, True)
    for ch in chapters:
        key, label = ch["key"], ch["label"]
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        bb = d.textbbox((0, 0), label, font=f_ch)
        pw, ph = (bb[2] - bb[0]) + 56, 38
        x0, y0, x1, y1 = cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2
        d.rounded_rectangle([x0, y0, x1, y1], radius=19, fill=(239, 246, 255, 250), outline=(147, 197, 253, 255), width=2)
        d.ellipse([x0 + 16, cy - 5, x0 + 26, cy + 5], fill=(*accent, 255))
        d.text((x0 + 36, cy), label, font=f_ch, fill=(30, 64, 175, 255), anchor="lm")
        im.save(os.path.join(out_dir, f"{key}.png"))


def make_next_banner(out_dir, w, h, b, accent):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bw, bh = 860, 128
    x0, y0 = (w - bw) // 2, h - bh - 76

    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([x0, y0 + 10, x0 + bw, y0 + bh + 10], radius=22, fill=(2, 6, 23, 145))
    im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(18)))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=22, fill=(15, 23, 42, 240), outline=(*accent, 210), width=2)
    ld.text((w // 2, y0 + 42), b.get("next_banner_tag", "UP NEXT"), font=load_font(18, True), fill=(96, 165, 250, 255), anchor="mm")
    ld.text((w // 2, y0 + 84), b.get("next_banner_title", "Live End-to-End Demo"), font=load_font(27, True), fill=(255, 255, 255, 255), anchor="mm")
    Image.alpha_composite(im, layer).save(os.path.join(out_dir, "next_banner.png"))


def make_end_card(out_dir, w, h, b, accent):
    im = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([w // 2 - 520, h // 2 - 360, w // 2 + 520, h // 2 + 360], fill=(*accent, 55))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(90)))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([w // 2 - 44, h // 2 - 190, w // 2 + 44, h // 2 - 102], fill=(16, 185, 129, 255))
    d.line([(w // 2 - 18, h // 2 - 144), (w // 2 - 4, h // 2 - 129), (w // 2 + 22, h // 2 - 160)], fill=(255, 255, 255, 255), width=7, joint="curve")
    d.text((w // 2, h // 2 - 30), b.get("end_title", b.get("app_name", "App")), font=load_font(76, True), fill=(255, 255, 255, 255), anchor="mm")
    d.text((w // 2, h // 2 + 44), b.get("end_subtitle", "Thanks for Watching!"), font=load_font(30, False), fill=(203, 213, 225, 255), anchor="mm")

    pill_txt = b.get("end_pill")
    if pill_txt:
        d.rounded_rectangle([w // 2 - 220, h // 2 + 106, w // 2 + 220, h // 2 + 154], radius=24, fill=(30, 58, 138, 190), outline=(*accent, 190), width=2)
        d.text((w // 2, h // 2 + 130), pill_txt, font=load_font(22, True), fill=(191, 219, 254, 255), anchor="mm")
    Image.alpha_composite(im, layer).save(os.path.join(out_dir, "end_card.png"))


def make_phone_bezel_base(w, h, pl, accent):
    px_x, px_y, pw, ph, pr = pl["x"], pl["y"], pl["width"], pl["height"], pl.get("corner_radius", 38)
    im = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    pixels = im.load()
    for y in range(h):
        t = y / h
        c = (int(13 + 12 * t), int(20 + 18 * t), int(38 + 34 * t), 255)
        for x in range(w):
            pixels[x, y] = c

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([px_x - 180, px_y + 40, px_x + pw + 180, px_y + ph - 40], fill=(*accent, 65))
    gd.ellipse([60, 120, 980, 900], fill=(30, 64, 175, 28))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(100)))

    bx0, by0, bx1, by1 = px_x - 14, px_y - 14, px_x + pw + 14, px_y + ph + 14
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([bx0, by0 + 18, bx1, by1 + 18], radius=pr + 12, fill=(2, 6, 23, 190))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(28)))

    shell = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shell)
    sd.rounded_rectangle([bx0, by0, bx1, by1], radius=pr + 12, fill=(30, 41, 59, 255), outline=(100, 116, 139, 140), width=2)
    sd.rounded_rectangle([px_x - 2, px_y - 2, px_x + pw + 2, px_y + ph + 2], radius=pr + 2, fill=(2, 6, 23, 255))
    return Image.alpha_composite(im, shell)


def make_phone_assets(out_dir, w, h, pl, b, steps, accent):
    rounded_mask(pl["width"], pl["height"], pl.get("corner_radius", 38)).save(os.path.join(out_dir, "phone_mask.png"))
    if not steps:
        return
    base = make_phone_bezel_base(w, h, pl, accent)
    f_pill = load_font(18, True)
    f_step = load_font(22, True)
    f_title = load_font(58, True)
    f_sub = load_font(29, False)
    f_ot = load_font(26, True)
    f_od = load_font(20, False)
    f_ft = load_font(22, True)

    for st in steps:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        lx = 136
        pill_txt = b.get("phone_pill", "LIVE DEMO  •  MOBILE")
        pb = d.textbbox((0, 0), pill_txt, font=f_pill)
        pill_w = max(320, (pb[2] - pb[0]) + 46)
        d.rounded_rectangle([lx, 170, lx + pill_w, 210], radius=20, fill=(30, 58, 138, 170), outline=(96, 165, 250, 180), width=1)
        d.text((lx + pill_w // 2, 190), pill_txt, font=f_pill, fill=(191, 219, 254, 255), anchor="mm")

        step_num = st["step"]
        total_steps = max(1, st.get("total_steps", 10))
        d.text((lx, 258), f"MOBILE STEP {step_num}", font=f_step, fill=(96, 165, 250, 255), anchor="lm")
        d.text((lx, 326), st["title"], font=f_title, fill=(255, 255, 255, 255), anchor="lm")
        d.rounded_rectangle([lx, 376, lx + 110, 383], radius=3, fill=(*accent, 255))
        d.multiline_text((lx, 412), st.get("subtitle", ""), font=f_sub, fill=(203, 213, 225, 255), spacing=12)

        opts = st.get("options") or []
        opt_hi = st.get("highlight_option")
        if opts and opt_hi is not None:
            oy = 548
            for idx, (ot, od) in enumerate(opts):
                active = (idx == opt_hi) or (opt_hi == -1)
                fill = (30, 64, 175, 145) if idx == opt_hi else (30, 41, 59, 140)
                border = (96, 165, 250, 255) if idx == opt_hi else (71, 85, 105, 150)
                bw = 3 if idx == opt_hi else 1
                d.rounded_rectangle([lx, oy, lx + 780, oy + 92], radius=16, fill=fill, outline=border, width=bw)
                dot_c = (96, 165, 250, 255) if active else (100, 116, 139, 255)
                d.ellipse([lx + 26, oy + 36, lx + 46, oy + 56], fill=dot_c)
                d.text((lx + 68, oy + 33), ot, font=f_ot, fill=(255, 255, 255, 255) if active else (148, 163, 184, 255), anchor="lm")
                d.text((lx + 68, oy + 65), od, font=f_od, fill=(219, 234, 254, 255) if idx == opt_hi else (148, 163, 184, 255), anchor="lm")
                oy += 108

        d.text((lx, 960), b.get("phone_footer", ""), font=f_ft, fill=(148, 163, 184, 255), anchor="lm")
        bar_w = 780
        d.rounded_rectangle([lx, 992, lx + bar_w, 1002], radius=5, fill=(51, 65, 85, 200))
        prog = int(bar_w * min(step_num, total_steps) / total_steps)
        d.rounded_rectangle([lx, 992, lx + prog, 1002], radius=5, fill=(*accent, 255))

        Image.alpha_composite(base, overlay).save(os.path.join(out_dir, f"{st['key']}.png"))


def main():
    ap = argparse.ArgumentParser(description="Generate branded PNG overlays from project config JSON.")
    ap.add_argument("--config", required=True, help="Path to config.json")
    ap.add_argument("--out-dir", required=True, help="Output directory for PNG assets")
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = json.load(f)

    os.makedirs(args.out_dir, exist_ok=True)
    w, h = cfg.get("canvas", [1920, 1080])
    dl = cfg.get("desktop_layout", {})
    pl = cfg.get("phone_layout", {"x": 1222, "y": 42, "width": 460, "height": 996, "corner_radius": 38})
    b = cfg.get("branding", {})
    accent = tuple(b.get("accent_rgb", [37, 99, 235]))

    make_desktop_bg(args.out_dir, w, h, dl.get("left_bg_rgb", [236, 239, 244]), dl.get("right_bg_rgb", [245, 246, 248]))
    make_opening_title(args.out_dir, w, h, b, accent)
    make_chapter_pills(args.out_dir, w, h, cfg.get("chapters", []), b.get("pill_center_x", w // 2), b.get("pill_center_y", 34), accent)
    make_next_banner(args.out_dir, w, h, b, accent)
    make_end_card(args.out_dir, w, h, b, accent)
    make_phone_assets(args.out_dir, w, h, pl, b, cfg.get("phone_steps", []), accent)
    print(f"Generated {len(os.listdir(args.out_dir))} overlay assets in {args.out_dir}")


if __name__ == "__main__":
    main()
