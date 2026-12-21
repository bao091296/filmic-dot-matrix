"""
examples/starter_scene_template.py — Clean Reusable Starter Template for ANY Relaxing Dot-Matrix Loop!

Supports BOTH verified output layouts out of the box:
  - --mode 9x16 : 1080x1920 (135x162 circular dots + status bar + scrolling code + minimal HUD)
  - --mode 16x9 : 1920x1080 (240x135 circular dots, 100% full-bleed YouTube, zero code/HUD!)

Quickstart:
  # 1. Always inspect keyframes first (~2s Mandatory QC Gate!)
  python3 examples/starter_scene_template.py --plate examples/cozy_christmas_base.jpg --mode 9x16 --keyframes --out out/qc_9x16.png
  python3 examples/starter_scene_template.py --plate examples/cozy_christmas_base.jpg --mode 16x9 --keyframes --out out/qc_16x9.png

  # 2. Export full seamless 30fps MP4 with pure organic nature ambience
  python3 examples/starter_scene_template.py --plate examples/cozy_christmas_base.jpg --mode 16x9 --duration 12 --out out/my_loop_youtube.mp4
"""

import argparse
import os
import tempfile

import cv2
import numpy as np
from PIL import Image

from filmic_dot_matrix import (
    CodePanelRenderer,
    DotMatrixRenderer,
    ForegroundWeatherEngine,
    NatureAudioEngine,
    VideoExporter,
    WaterEngine,
    extend_panorama_non_mirrored,
    save_qc_sheet,
    tone_grade_grid,
)

SAMPLE_CODE = """// my_relaxing_loop.js — Filmic Dot-Matrix Loop (pixelSize = 8)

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

// 0% jelly warp + restrained 1x1 sparkles + foreground weather
function renderFrame(t) {
  const water = applyAnisotropicSwells(dotGrid, t);
  const weather = applyForegroundParticles(water, t);
  return compositeCircularDots(weather, { halation: 0.24 });
}""".splitlines()


def load_base_canvas(plate_path, w, h, mode):
    """Load Layer-1 base image without aspect-ratio stretching (non-mirrored panorama for 16:9)."""
    src = np.array(Image.open(plate_path).convert("RGB"), dtype=np.float32) / 255.0
    sh, sw = src.shape[:2]
    if mode == "16x9" and (sw / float(sh)) < 1.35:
        # Keep 1:1 vertical proportions on the right & seamlessly extend left without mirror seams!
        pw = max(64, int(round(sw * (h / float(sh)))))
        plate_1to1 = cv2.resize(src, (pw, h), interpolation=cv2.INTER_AREA)
        return extend_panorama_non_mirrored(plate_1to1, target_w=w, side="left")
    # Center-crop cleanly to target aspect ratio
    target_ar = w / float(h)
    cur_ar = sw / float(sh)
    if cur_ar > target_ar:
        new_w = int(round(sh * target_ar))
        x0 = (sw - new_w) // 2
        src = src[:, x0 : x0 + new_w]
    else:
        new_h = int(round(sw / target_ar))
        y0 = (sh - new_h) // 2
        src = src[y0 : y0 + new_h, :]
    return cv2.resize(src, (w, h), interpolation=cv2.INTER_AREA)


def main():
    parser = argparse.ArgumentParser(description="Starter template for filmic dot-matrix relaxing loops.")
    parser.add_argument("--plate", required=True, help="Path to Layer-1 photographic or painterly base image.")
    parser.add_argument("--mode", choices=["9x16", "16x9"], default="9x16")
    parser.add_argument("--weather", choices=["none", "petals", "leaves", "snow"], default="snow")
    parser.add_argument("--water-y", type=float, default=0.58, help="Normalized horizon Y where live water begins (set >=1.0 to disable water).")
    parser.add_argument("--sun-x", type=float, default=0.20, help="Normalized X of real sun/light source for water reflection.")
    parser.add_argument("--duration", type=float, default=12.0)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--title", default="filmic.loop · relaxing")
    parser.add_argument("--keyframes", action="store_true", help="Render fast 2x2 visual QC sheet instead of full MP4.")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    is_vertical = args.mode == "9x16"
    cols, rows = (135, 162) if is_vertical else (240, 135)
    w, h = cols * 2, rows * 2
    n_frames = int(round(args.duration * args.fps))

    base_hi = load_base_canvas(args.plate, w, h, args.mode)
    base_grid = tone_grade_grid(base_hi.reshape(rows, 2, cols, 2, 3).mean(axis=(1, 3)), sat=1.30)

    rr, _cc = np.mgrid[0:rows, 0:cols].astype(np.float32)
    yn = rr / float(rows)
    dot_lake_mask = (yn >= args.water_y) & (yn <= 0.86)
    has_water = bool(np.any(dot_lake_mask))

    water = WaterEngine(
        dot_lake_mask,
        sun_x=args.sun_x,
        y_hor=min(args.water_y, 0.85),
        duration=args.duration,
        n_glints=150 if is_vertical else 195,
    ) if has_water else None

    weather = ForegroundWeatherEngine(cols, rows, duration=args.duration)
    renderer = DotMatrixRenderer(cols=cols, rows=rows, pixel_size=8, bottom_fade_px=88 if is_vertical else 0)
    code_panel = CodePanelRenderer(SAMPLE_CODE, filename="my_relaxing_loop.js", fps=args.fps, duration=args.duration) if is_vertical else None

    def render_frame(i):
        t = i / float(args.fps)
        grid = base_grid.copy()
        glint_e, sp_cnt = None, 0
        if water is not None:
            grid, glint_e, sp_cnt = water.apply(grid, t, sun_amp=0.95, glint_scale=0.90)

        # Always composite foreground weather AFTER water/ice so particles stay crisp!
        weather.apply(
            grid, t,
            petals_w=1.0 if args.weather == "petals" else 0.0,
            leaves_w=1.0 if args.weather == "leaves" else 0.0,
            snow_w=1.0 if args.weather == "snow" else 0.0,
        )
        art_u8 = renderer.render(grid, water_glint_energy=glint_e)
        if code_panel is not None:
            return code_panel.compose(art_u8, t, title=args.title, subtitle=f"{args.weather:<7} sparkles {sp_cnt:3d}")
        return art_u8

    if args.keyframes:
        idxs = [int(round(u * (n_frames - 1))) for u in (0.05, 0.35, 0.65, 0.90)]
        frames = [render_frame(idx) for idx in idxs]
        cell = (540, 960) if is_vertical else (960, 540)
        save_qc_sheet(frames, args.out, cell_size=cell)
        print(f"Saved QC sheet -> {args.out}")
        return

    # Synthesize pure organic nature ambience (zero music, zero clicks!)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = tf.name
    try:
        audio = NatureAudioEngine(duration=args.duration)
        if has_water:
            audio.add_lake_water(level=1.0)
        audio.add_breeze_and_leaves(wind_env=1.0, leaf_env=0.6 if args.weather != "snow" else 0.15)
        if args.weather in ("none", "petals"):
            audio.add_birdsong(args.duration * 0.18, species="robin", pan=0.70)
            audio.add_birdsong(args.duration * 0.62, species="warbler", pan=0.30)
        audio.export_wav(wav_path)

        out_w, out_h = (1080, 1920) if is_vertical else (1920, 1080)
        VideoExporter(out_w, out_h, fps=args.fps).export(render_frame, n_frames, args.out, audio_path=wav_path)
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


if __name__ == "__main__":
    main()
