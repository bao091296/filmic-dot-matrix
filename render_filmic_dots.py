"""
render_filmic_dots.py — Reusable nostalgic circular dot-matrix renderer (1080x1920, 9:16).

Implements the optical recipe documented in RULES.md:
  - Solid-filled circular dots (default pixelSize = 8, radius = 4.0px -> 135x162 dots on 1080x1296)
  - Velvety local gap halation (~24% soft blurred bleed in the tiny corner gaps)
  - Filmic S-curve with lifted shadows & rolled highlights (no neon RGB / no dead black soot)
  - Crisp 1-2 dot luminous sparkles strictly on real light peaks
  - Minimal HUD overlay + syntax-highlighted live code panel.
"""

import argparse
import os
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_W, OUT_H = 1080, 1920
ART_H = 1296
BAR_H = 46
CODE_Y = ART_H + BAR_H
CODE_H = OUT_H - CODE_Y  # 578 px

DEFAULT_CODE = """// cozy_christmas.js — Circular Dot-Matrix Engine (135x162)

const pixelSize = 8;
const radius = pixelSize / 2;

function drawPixel(col, row, color) {
  ctx.beginPath();
  ctx.fillStyle = color;
  ctx.arc(
    (col + 0.5) * pixelSize,
    (row + 0.5) * pixelSize,
    radius, 0, Math.PI * 2
  );
  ctx.fill();
}

function stepPendulum(state, dt, pawImpulse) {
  const alpha = -(9.8 / 0.42) * Math.sin(state.theta) - 0.65 * state.omega;
  state.omega += alpha * dt + pawImpulse;
  state.theta += state.omega * dt;
  state.spin  += state.spinVel * dt;
}"""

JS_KW = {"const", "let", "var", "function", "for", "if", "return", "export", "import", "from"}
TOKEN_RE = re.compile(
    r'(//.*$)|("[^"]*"|\'[^\']*\')|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)'
)


def make_circle_cell_alpha(cell, radius, ss=4):
    """Supersampled anti-aliased solid perfect circle mask (interior = 1.0)."""
    h = cell * ss
    c = h * 0.5
    r = radius * ss
    yy, xx = np.mgrid[0:h, 0:h].astype(np.float32) + 0.5
    dist = np.hypot(xx - c, yy - c)
    hi = (dist <= r).astype(np.float32)
    alpha = hi.reshape(cell, ss, cell, ss).mean(axis=(1, 3))
    return alpha[:, :, None].astype(np.float32)


def center_crop_aspect(img_pil, target_w, target_h, bias_y=0.50):
    """Crop cleanly to target aspect ratio without distortion."""
    w, h = img_pil.size
    target_ar = target_w / float(target_h)
    src_ar = w / float(h)
    if src_ar > target_ar:
        new_w = int(round(h * target_ar))
        x0 = (w - new_w) // 2
        return img_pil.crop((x0, 0, x0 + new_w, h))
    new_h = int(round(w / target_ar))
    y0 = int(round((h - new_h) * bias_y))
    y0 = max(0, min(h - new_h, y0))
    return img_pil.crop((0, y0, w, y0 + new_h))


def parse_csv_floats(spec, expected_len):
    if not spec:
        return None
    vals = [float(v.strip()) for v in spec.split(",")]
    if len(vals) != expected_len:
        raise ValueError(f"Expected {expected_len} comma-separated floats, got {len(vals)}: {spec}")
    return vals


def render_dot_art(
    src_path,
    pixel_size=8,
    bias_y=0.50,
    halation=0.24,
    bloom_strength=0.44,
    saturation=1.08,
    gamma=1.12,
    shadow_box=None,
    exclude_sparkle=None,
    warm_key=None,
    cool_fill=None,
):
    cols = OUT_W // pixel_size
    rows = ART_H // pixel_size
    radius = pixel_size / 2.0

    im = Image.open(src_path).convert("RGB")
    im = center_crop_aspect(im, cols, rows, bias_y=bias_y)

    # Area-averaged downsample to exact dot grid
    grid = np.array(im.resize((cols, rows), Image.Resampling.BOX), dtype=np.float32) / 255.0

    # 1. Soft unsharp mask on dot grid to keep brushwork & tiny details readable
    blur_g = cv2.GaussianBlur(grid, (0, 0), sigmaX=1.1, sigmaY=1.1)
    grid = np.clip(grid + (grid - blur_g) * 0.28, 0.0, 1.0)

    # 2. Filmic tone curve with lifted shadows
    grid = np.power(np.clip(grid, 0.0, 1.0), gamma)
    grid = np.clip(grid * 1.05 + 0.015, 0.0, 1.0)

    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float32)
    xn = xx / float(cols)
    yn = yy / float(rows)

    # 3. Optional subtle directional warm/cool atmospheric polish
    if warm_key:
        wx, wy, w_str = warm_key
        fd = np.hypot((xn - wx) * 1.05, (yn - wy) * 1.15)
        grid = np.clip(
            grid + np.exp(-fd * 2.4)[:, :, None] * np.array([[[0.11, 0.055, 0.012]]], dtype=np.float32) * w_str,
            0.0,
            1.0,
        )
    if cool_fill:
        cx, cy, c_str = cool_fill
        cd = np.hypot((xn - cx) * 1.4, (yn - cy) * 1.1)
        grid = np.clip(
            grid + np.exp(-cd * 2.8)[:, :, None] * np.array([[[0.018, 0.032, 0.052]]], dtype=np.float32) * c_str,
            0.0,
            1.0,
        )

    # 4. Optional shadow-side protection (e.g., prevent light-colored chest fur on shadow side from glowing)
    if shadow_box:
        sx, sy, srx, sry, s_str = shadow_box
        s_mask = np.exp(-(((xn - sx) / srx) ** 2 + ((yn - sy) / sry) ** 2))[:, :, None]
        grid *= 1.0 - s_mask * np.array([[[s_str, s_str * 0.91, s_str * 0.64]]], dtype=np.float32)

    # 5. Balanced filmic saturation
    luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
    grid = np.clip(luma + (grid - luma) * saturation, 0.0, 1.0)

    # 6. Crisp 1-2 dot sparkle lift strictly on tiny bright light peaks
    excl = np.ones((rows, cols, 1), dtype=np.float32)
    if exclude_sparkle:
        ex, ey, erx, ery = exclude_sparkle
        excl = 1.0 - np.exp(-(((xn - ex) / erx) ** 2 + ((yn - ey) / ery) ** 2))[:, :, None]

    peak_diff = np.maximum(luma - cv2.GaussianBlur(luma, (0, 0), sigmaX=1.4)[:, :, None], 0.0)
    sparkle_boost = np.clip((luma - 0.60) * 2.1, 0.0, 1.0) * np.clip(peak_diff * 3.2, 0.0, 0.42) * excl
    grid = np.clip(grid + sparkle_boost * np.array([[[1.0, 0.96, 0.86]]], dtype=np.float32), 0.0, 1.0)

    # 7. Render touching solid circular dots with subtle velvety gap halation
    cell_alpha = make_circle_cell_alpha(pixel_size, radius, ss=4)
    tiled_alpha = np.tile(cell_alpha, (rows, cols, 1))
    up = np.repeat(np.repeat(grid, pixel_size, axis=0), pixel_size, axis=1)

    grid_w, grid_h = cols * pixel_size, rows * pixel_size
    soft_bleed = cv2.resize(
        cv2.GaussianBlur(grid, (0, 0), sigmaX=0.85),
        (grid_w, grid_h),
        interpolation=cv2.INTER_LINEAR,
    )
    gap_bg = soft_bleed * halation + np.array([[[0.010, 0.012, 0.016]]], dtype=np.float32)
    dots_core = gap_bg * (1.0 - tiled_alpha) + up * tiled_alpha

    dots = np.full((ART_H, OUT_W, 3), 0.014, dtype=np.float32)
    ox = (OUT_W - grid_w) // 2
    oy = (ART_H - grid_h) // 2
    dots[oy : oy + grid_h, ox : ox + grid_w] = dots_core

    # 8. Surgical multi-scale optical bloom strictly on true light sources
    g_luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
    bright_mask = (np.clip((g_luma - 0.68) / 0.32, 0.0, 1.0) ** 1.5) * (0.25 + 0.75 * excl)
    bright = grid * bright_mask
    br_up = cv2.resize(bright, (OUT_W // 2, ART_H // 2), interpolation=cv2.INTER_LINEAR)
    b1 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=3.5, sigmaY=3.5)
    b2 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=11.0, sigmaY=11.0)
    b3 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=24.0, sigmaY=24.0)
    bloom = cv2.resize(0.42 * b1 + 0.35 * b2 + 0.23 * b3, (OUT_W, ART_H), interpolation=cv2.INTER_LINEAR)

    # Subtle bottom-edge gradient for clean HUD readability
    bot = np.ones((ART_H, 1, 1), dtype=np.float32)
    bot[-78:, 0, 0] = np.linspace(1.0, 0.52, 78) ** 1.15

    out = (dots + bloom * bloom_strength) * bot
    out = out / (1.0 + 0.14 * np.maximum(out - 0.88, 0.0))
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def load_mono_font(size):
    font_candidates = [
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]
    for p in font_candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def compose_full(
    art_u8,
    out_path,
    title="cozy.christmas · dec 24",
    subtitle="winter   sparkles 164   snow 38   bauble +6.4°",
    time_label="t 04.80s",
    file_label="cozy_christmas.js",
    status_label="running · 30 fps",
    code_lines=None,
):
    if code_lines is None:
        code_lines = DEFAULT_CODE.splitlines()

    frame = np.zeros((OUT_H, OUT_W, 3), dtype=np.uint8)
    frame[:ART_H] = art_u8
    frame[ART_H:CODE_Y] = (16, 17, 20)
    frame[ART_H : ART_H + 2] = (44, 46, 54)
    frame[CODE_Y - 1 : CODE_Y] = (28, 30, 36)
    frame[CODE_Y:] = (9, 10, 12)

    font_code = load_mono_font(20)
    font_bar = load_mono_font(22)
    font_hud = load_mono_font(21)
    font_tag = load_mono_font(20)

    pil = Image.fromarray(frame)
    draw = ImageDraw.Draw(pil)

    # Status bar
    draw.text((28, ART_H + 11), file_label, font=font_bar, fill=(230, 224, 214))
    sw = draw.textlength(status_label, font=font_bar)
    dot_x = OUT_W - 28 - sw - 20
    draw.ellipse((dot_x, ART_H + 18, dot_x + 9, ART_H + 27), fill=(242, 178, 86))
    draw.text((OUT_W - 28 - sw, ART_H + 11), status_label, font=font_bar, fill=(192, 194, 200))

    # Minimal HUD
    def shadow_text(xy, txt, font, fill):
        x, y = xy
        draw.text((x + 2, y + 2), txt, font=font, fill=(10, 10, 12))
        draw.text((x, y), txt, font=font, fill=fill)

    tw = draw.textlength(time_label, font=font_hud)
    tx = OUT_W - 26 - tw
    draw.ellipse((tx - 18, 31, tx - 10, 39), fill=(244, 238, 226))
    shadow_text((tx, 23), time_label, font=font_hud, fill=(242, 238, 228))

    shadow_text((26, ART_H - 68), title, font_tag, (244, 234, 216))
    shadow_text((26, ART_H - 36), subtitle, font_hud, (232, 226, 214))

    # Syntax-highlighted bottom code panel
    col_num = (70, 74, 86)
    col_com = (114, 120, 126)
    col_kw = (236, 178, 104)
    col_fn = (146, 200, 224)
    col_numl = (232, 138, 106)
    col_str = (150, 198, 140)
    col_txt = (216, 214, 206)

    line_h = 28
    y0 = CODE_Y + 24
    for idx, text in enumerate(code_lines):
        y = y0 + idx * line_h
        if y > OUT_H - 36:
            break
        draw.text((24, y), f"{idx + 1:3d}", font=font_code, fill=col_num)
        x = 84
        pos = 0
        for m in TOKEN_RE.finditer(text):
            if m.start() > pos:
                seg = text[pos : m.start()]
                draw.text((x, y), seg, font=font_code, fill=col_txt)
                x += draw.textlength(seg, font=font_code)
            tok = m.group(0)
            if m.group(1):
                c = col_com
            elif m.group(2):
                c = col_str
            elif m.group(3):
                c = col_numl
            else:
                if tok in JS_KW:
                    c = col_kw
                elif m.end() < len(text) and text[m.end()] == "(":
                    c = col_fn
                else:
                    c = col_txt
            draw.text((x, y), tok, font=font_code, fill=c)
            x += draw.textlength(tok, font=font_code)
            pos = m.end()
        if pos < len(text):
            draw.text((x, y), text[pos:], font=font_code, fill=col_txt)

    # Soft bottom fade over the code panel
    arr = np.array(pil, dtype=np.float32)
    fade_bot = np.linspace(1.0, 0.0, 80, dtype=np.float32)[:, None, None] ** 1.3
    bg_c = np.array([[[9, 10, 12]]], dtype=np.float32)
    arr[-80:] = bg_c * (1.0 - fade_bot) + arr[-80:] * fade_bot

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(out_path)
    print(f"Saved {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Render a filmic circular dot-matrix 9:16 frame.")
    parser.add_argument("--src", required=True, help="Path to Layer-1 painterly base image")
    parser.add_argument("--out", required=True, help="Output PNG path")
    parser.add_argument("--pixel-size", type=int, default=8, help="Dot cell pitch in px (default: 8 -> 135x162)")
    parser.add_argument("--bias-y", type=float, default=0.50, help="Vertical crop bias 0.0 (top) .. 1.0 (bottom)")
    parser.add_argument("--halation", type=float, default=0.24, help="Soft corner-gap light halation (default: 0.24)")
    parser.add_argument("--bloom", type=float, default=0.44, help="Optical bloom strength on bright sources")
    parser.add_argument("--saturation", type=float, default=1.08, help="Saturation multiplier (default: 1.08)")
    parser.add_argument("--gamma", type=float, default=1.12, help="Filmic midtone gamma (default: 1.12)")
    parser.add_argument("--warm-key", default=None, help="Optional warm glow x,y,strength (e.g. 0.07,0.56,0.65)")
    parser.add_argument("--cool-fill", default=None, help="Optional cool fill x,y,strength (e.g. 0.50,0.28,0.45)")
    parser.add_argument("--shadow-box", default=None, help="Optional shadow protection x,y,rx,ry,strength")
    parser.add_argument("--exclude-sparkle", default=None, help="Optional sparkle/bloom exclusion x,y,rx,ry")
    parser.add_argument("--title", default="cozy.christmas · dec 24")
    parser.add_argument("--subtitle", default="winter   sparkles 164   snow 38   bauble +6.4°")
    parser.add_argument("--time", default="t 04.80s")
    parser.add_argument("--file-label", default="cozy_christmas.js")
    parser.add_argument("--status-label", default="running · 30 fps")
    parser.add_argument("--code-file", default=None, help="Optional source file to display in the bottom panel")
    args = parser.parse_args()

    code_lines = None
    if args.code_file:
        with open(args.code_file, "r", encoding="utf-8") as f:
            code_lines = f.read().splitlines()

    art = render_dot_art(
        args.src,
        pixel_size=args.pixel_size,
        bias_y=args.bias_y,
        halation=args.halation,
        bloom_strength=args.bloom,
        saturation=args.saturation,
        gamma=args.gamma,
        shadow_box=parse_csv_floats(args.shadow_box, 5),
        exclude_sparkle=parse_csv_floats(args.exclude_sparkle, 4),
        warm_key=parse_csv_floats(args.warm_key, 3),
        cool_fill=parse_csv_floats(args.cool_fill, 3),
    )
    compose_full(
        art,
        args.out,
        title=args.title,
        subtitle=args.subtitle,
        time_label=args.time,
        file_label=args.file_label,
        status_label=args.status_label,
        code_lines=code_lines,
    )


if __name__ == "__main__":
    main()
