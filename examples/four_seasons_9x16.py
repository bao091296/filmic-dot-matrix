"""
render_4seasons_final.py — v2 24.0s Seamless 30fps Four-Season Lakeside Christmas Loop (1080x1920).
100% ZERO-JELLY-WARP (0% cv2.remap) + ZERO RECTANGULAR BOXES + PER-PIXEL SEASONAL TRANSITIONS!

Upgrades over v1:
  1. ZERO RECTANGULAR BOXES AROUND LANTERN OR DUCK:
     - 100% of lake water FBM swells, irregular sun pools, per-pixel ice crystallization, and 1x1 diamond
       sparkles are computed across the ENTIRE lake surface FIRST.
     - Duck, leaping fish, and single-pivot rigid lantern (with taut wire) are composited cleanly AFTER
       using their EXACT pixel silhouettes (alpha mattes) -> water sparkles flow right up to every curved edge!
  2. TRUE PER-PIXEL ORGANIC SEASONAL TRANSITIONS (NO GHOSTLY FULL-FRAME CROSSFADE!):
     - Lake freezing (17.0-19.4s) & thawing (22.3-0.5s): crystallizes pixel-by-pixel from the cold shore &
       shady right bank inward toward the sunlit center, with a crisp shimmering frost-crystal wave front!
     - Shore bank snow blanket & melt: organic FBM + dithered patches spread pixel-by-pixel across the pebbles!
     - Christmas ribbon & festive lantern (17.4-19.2s): ribbon climbs pixel-by-pixel UP the birch trunk ->
       spirals OUT along the lower wooden bough -> washes Crimson-Red & Gold DOWN the lantern from roof to base!
     - Birch leaves & flowers: every individual leaf turns gold & sheds organically on its own schedule!
"""

import argparse
import json
import math
import os
import re
import subprocess
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_W, OUT_H = 1080, 1920
PIXEL_SIZE = 8
RADIUS = PIXEL_SIZE / 2.0
COLS, ROWS = 135, 162
ART_H = ROWS * PIXEL_SIZE  # 1296
BAR_H = 46
CODE_Y = ART_H + BAR_H
CODE_H = OUT_H - CODE_Y    # 578

W, H = COLS * 2, ROWS * 2  # 270 x 324 (exact 2x of 135x162 dot grid)
FPS = 30
DURATION = 24.0
N_FRAMES = int(round(DURATION * FPS))  # 720 frames

LAYERS_DIR = "/Users/baosmacbook/christmas-loops/seasons_layers"

SCROLL_CODE = """// four_seasons_xmas.js — Per-Pixel Seasonal Dot-Matrix (135x162)

const pixelSize = 8;
const radius = pixelSize / 2;
const DURATION = 24.0; // Spring -> Summer -> Autumn -> Christmas Winter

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

// Per-pixel organic lake freezing front (shore inward -> sunlit center)
function evalIceDot(r, c, freezeProgress) {
  const th = FREEZE_ORDER[r][c];
  const frozen = smoothstep(th - 0.045, th + 0.045, freezeProgress);
  const frostEdge = 4.0 * frozen * (1.0 - frozen); // sparkling ice front!
  return { frozen, frostEdge };
}

// Christmas ribbon climbs trunk -> bough -> washes crimson down lantern
function evalChristmasWave(s, xmasProgress) {
  return smoothstep(s - 0.035, s + 0.035, xmasProgress);
}

// Exact alpha-composited foreground duck & rigid pendulum over live water
function compositeHeroLayer(waterGrid, duckLayer, lanternLayer) {
  blendAlpha(waterGrid, duckLayer.rgb, duckLayer.alpha);
  blendAlpha(waterGrid, lanternLayer.rgb, lanternLayer.alpha);
}

// 5:1 anisotropic water swells + randomized 1x1 diamond sparkles
function renderWaterGrid(grid, t, ws, iceMask) {
  applyAnisotropicWaterPatches(grid, t, 1.0 - iceMask);
  applyIrregularSunPools(grid, t, ws, iceMask);
  for (const g of GLINTS) {
    const [r, c] = g.coords[Math.floor(t * g.rate + g.phase) % g.cycles];
    grid[r][c] = mix(grid[r][c], DIAMOND_WHITE, g.flash(t));
  }
}""".splitlines()

JS_KW = {"const", "let", "var", "function", "for", "if", "return", "new"}
TOKEN_RE = re.compile(
    r'(//.*$)|("[^"]*"|\'[^\']*\')|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)'
)


def smoothstep(e0, e1, x):
    u = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return u * u * (3.0 - 2.0 * u)


def smoothstep_arr(e0, e1, x):
    u = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def season_weights(t):
    """Smooth global seasonal weights [spring, summer, autumn, winter] for sky daylight & HUD."""
    centers = [3.0, 9.0, 15.0, 21.0]
    raw = []
    for c in centers:
        d = abs((t - c + 12.0) % 24.0 - 12.0)
        if d <= 1.8:
            w = 1.0
        elif d >= 4.2:
            w = 0.0
        else:
            u = (d - 1.8) / 2.4
            w = 0.5 * (1.0 + math.cos(math.pi * u))
        raw.append(w)
    s = sum(raw)
    return [w / s for w in raw]


def eval_freeze_progress(t):
    """0.0 = liquid water; ramps 0->1 across 17.0..19.5s (freezing), holds 1.0, melts 1->0 across 22.3..0.6s!"""
    if 0.6 <= t <= 17.0:
        return 0.0
    if 17.0 < t < 19.5:
        return smoothstep(17.0, 19.5, t)
    if 19.5 <= t <= 22.3:
        return 1.0
    # Wrap-around thaw across 22.3 -> 24.0 -> 0.6 (total 2.3s)
    u = (t - 22.3) / 2.3 if t > 22.3 else (t + 1.7) / 2.3
    return 1.0 - smoothstep(0.0, 1.0, u)


def eval_snow_progress(t):
    """Organic shore-bank snow blanket growth (17.2..19.6s) and spring melt (22.4..0.7s)."""
    if 0.7 <= t <= 17.2:
        return 0.0
    if 17.2 < t < 19.6:
        return smoothstep(17.2, 19.6, t)
    if 19.6 <= t <= 22.4:
        return 1.0
    u = (t - 22.4) / 2.3 if t > 22.4 else (t + 1.6) / 2.3
    return 1.0 - smoothstep(0.0, 1.0, u)


def eval_xmas_wave_progress(t):
    """Christmas ribbon climbing trunk -> bough -> crimson lantern wash (17.3..19.4s), unwrapping (22.5..23.9s)."""
    if t < 17.3 or t >= 23.95:
        return 0.0
    if t < 19.4:
        return smoothstep(17.3, 19.4, t)
    if t <= 22.5:
        return 1.0
    return 1.0 - smoothstep(22.5, 23.95, t)


class FourSeasonsPerPixelEngine:
    def __init__(self):
        with open(os.path.join(LAYERS_DIR, "seasons_meta.json")) as f:
            self.meta = json.load(f)

        self.bgs_orig = []
        for k in ("spring", "summer", "autumn", "winter"):
            hi = np.array(Image.open(os.path.join(LAYERS_DIR, f"bg_{k}.png")).convert("RGB"), dtype=np.float32) / 255.0
            self.bgs_orig.append(cv2.resize(hi, (W, H), interpolation=cv2.INTER_AREA))

        x0, y0, x1, y1 = [v // 2 for v in self.meta["lantern_roi"]]
        self.l_roi = (x0, y0, x1, y1)
        self.lanterns_rgb = []
        self.lantern_a = None
        for k in ("spring", "summer", "autumn", "winter"):
            rgba_hi = np.array(Image.open(os.path.join(LAYERS_DIR, f"lantern_{k}.png")).convert("RGBA"), dtype=np.float32) / 255.0
            rgba = cv2.resize(rgba_hi, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
            self.lanterns_rgb.append(rgba[:, :, :3])
            if self.lantern_a is None:
                self.lantern_a = rgba[:, :, 3]

        self.hx = self.meta["hook_xy"][0] * 0.5
        self.hy = self.meta["hook_xy"][1] * 0.5

        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.xn = self.xx / float(W)
        self.yn = self.yy / float(H)
        self.y_hor = 0.486
        self.shore_y_2d = 0.848 + 0.010 * np.sin(self.xn * 9.5 + 0.4) - 0.068 * np.clip((self.xn - 0.66) / 0.25, 0.0, 1.0)

        rng = np.random.default_rng(20261224)

        # ── 1. BUILD CLEAN ZERO-BLEED SEASONAL ANCHORS + LAKE BASES + PER-PIXEL TRANSITION MAPS! ──
        (
            self.anchors,
            self.lake_bases,
            self.lake_mask,
            self.trunk_fg_a,
            self.trunk_rgbs,
            self.sun_rays_full,
        ) = self._build_seasonal_anchors()

        # Precompute per-pixel transition threshold maps (quantized to 2x2 dots so every dot switches crisply!)
        self.fbm_trans_hi = self._make_aniso_fbm(H, W, rng, aniso_x=1.4, power=1.55, max_f=0.25)
        self.jitter_hi = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
        self.snow_thresh_hi = self._build_snow_threshold_map(rng)
        self.dot_sun_wave_hi, self.dot_cold_wave_hi = self._build_directional_wave_maps(rng)
        self.trunk_rib_s_hi = np.clip((0.86 - self.yn) / (0.86 - 0.26), 0.0, 1.0) * 0.56  # bottom trunk (0.0) -> bough fork (0.56)!

        # ── 2. BUILD 4 ORGANIC GNARLY BIRCH BOUGHS + 50 HANGING FRONDS ──
        self.fronds = self._build_birch_fronds(rng)

        # ── 3. BUILD 106 FLEXIBLE LAKESIDE GRASS BLADES + SHORE WILDFLOWERS + SHORE/FLOATING AUTUMN LEAVES ──
        self.grass_blades = self._build_lakeside_grass(rng)
        self.shore_flowers = self._build_shore_flowers(rng)
        self.shore_fallen_leaves = self._build_shore_fallen_leaves(rng)
        self.floating_autumn_leaves = self._build_floating_autumn_leaves(rng)

        # ── 4. SEASONAL WEATHER & LAKESIDE LIFE ──
        self.petals = self._build_petals(rng)
        self.falling_leaves = self._build_falling_leaves(rng)
        self.snowflakes = self._build_snowflakes(rng)
        self.spindrift = self._build_spindrift(rng)
        self.shore_laps = self._build_shore_laps(rng)
        self.fish_events = [
            {"t0": 2.30, "x": 0.46, "y": 0.575, "dir": 1.0, "h": 11.5, "dx": 13.0},
            {"t0": 5.05, "x": 0.28, "y": 0.610, "dir": -1.0, "h": 10.5, "dx": 11.5},
            {"t0": 8.60, "x": 0.45, "y": 0.580, "dir": 1.0, "h": 12.0, "dx": 13.5},
        ]

        # ── 5. PRECOMPUTE 135x162 DOT-GRID WATER FBM, PER-PIXEL ICE FREEZE MAP & RANDOMIZED 1x1 GLINTS! ──
        dot_lake_2d = cv2.resize(self.lake_mask * (1.0 - self.trunk_fg_a), (COLS, ROWS), interpolation=cv2.INTER_AREA)
        self.dot_lake_mask = dot_lake_2d > 0.48
        self.dot_rr, self.dot_cc = np.mgrid[0:ROWS, 0:COLS].astype(np.float32)
        self.dot_xn = self.dot_cc / float(COLS)
        self.dot_yn = self.dot_rr / float(ROWS)

        # Downsampled frozen ice dot-grid base (135x162) for crisp per-dot liquid <-> ice switching!
        self.dot_ice_rgb = self.lake_bases[3].reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        self.dot_ice_rgb = self._tone_grade_grid(self.dot_ice_rgb, sat=1.28)
        self.dot_freeze_map = self._build_dot_freeze_map(rng)

        self.fbm_water = self._make_aniso_fbm(128, 128, rng, aniso_x=4.8, power=1.55, max_f=0.28)
        self.fbm_sun_a = self._make_aniso_fbm(128, 128, rng, aniso_x=5.6, power=1.22, max_f=0.38)
        self.fbm_sun_b = self._make_aniso_fbm(128, 128, rng, aniso_x=4.8, power=0.95, max_f=0.45)
        self.dot_glints = self._build_dot_grid_glints(rng)

        # Precompute Dot-Matrix optical masks & scrolling code panel
        self.dot_alpha_tiled = self._make_tiled_circle_alpha()
        self.bot_fade = np.ones((ART_H, 1, 1), dtype=np.float32)
        self.bot_fade[-88:, 0, 0] = np.linspace(1.0, 0.38, 88) ** 1.15

        self.font_code = self._load_mono_font(20)
        self.font_bar = self._load_mono_font(22)
        self.font_hud = self._load_mono_font(21)
        self.font_tag = self._load_mono_font(20)
        self.code_strip, self.code_loop_h = self._prerender_code_strip()
        self.code_fade_mask = self._make_code_panel_fade()

    def _shore_y_at(self, xn):
        return 0.848 + 0.010 * math.sin(xn * 9.5 + 0.4) - 0.068 * max(0.0, min(1.0, (xn - 0.66) / 0.25))

    def _make_aniso_fbm(self, h, w, rng, aniso_x=5.0, power=1.5, max_f=0.30):
        white = rng.standard_normal((h, w))
        f = np.fft.fft2(white)
        fy = np.fft.fftfreq(h)[:, None]
        fx = np.fft.fftfreq(w)[None, :]
        freq = np.hypot(fx * aniso_x, fy)
        filt = np.where(freq > 0, 1.0 / (freq ** power + 0.025), 0.0)
        filt[freq > max_f] *= np.exp(-((freq[freq > max_f] - max_f) * 16.0) ** 2)
        fbm = np.real(np.fft.ifft2(f * filt)).astype(np.float32)
        return (fbm - fbm.min()) / max(fbm.max() - fbm.min(), 1e-6)

    def _build_dot_freeze_map(self, rng):
        """Physical lake crystallization order [0..1]: freezes FIRST at cold shore & shady right -> LAST in sunlit center-left!"""
        # Distance from the warm sunlit open water center (x=0.24, y=0.65)
        d_sun_pool = np.hypot((self.dot_xn - 0.24) * 1.15, (self.dot_yn - 0.65) * 2.25)
        # Inverted so outer edges (shore, horizon, shady right) = 0.0 (freeze FIRST), sunlit center = 1.0 (freezes LAST!)
        base_order = np.clip(1.0 - d_sun_pool * 1.15, 0.0, 1.0)
        # Add organic crystalline FBM + subtle per-dot grain so ice grows in jagged frost fingers pixel-by-pixel!
        fbm_ice = cv2.resize(self._make_aniso_fbm(64, 64, rng, aniso_x=2.2, power=1.4, max_f=0.35), (COLS, ROWS))
        grain = rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32)
        raw = base_order * 0.64 + fbm_ice * 0.28 + grain * 0.08
        # Normalize cleanly to [0.05 .. 0.95] over the lake mask so full freeze/thaw completes crisply!
        vals = raw[self.dot_lake_mask]
        lo, hi = float(np.percentile(vals, 2)), float(np.percentile(vals, 98))
        return np.clip((raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.90 + 0.05

    def _build_snow_threshold_map(self, rng):
        """Per-pixel organic snow-accumulation threshold on bottom lakeside shore bank (0 = snows first, 1 = snows last)."""
        # Shady right bank & pebble pockets collect snow first, sunlit left pebbles slightly later!
        fbm_s = self._make_aniso_fbm(H, W, rng, aniso_x=1.8, power=1.45, max_f=0.30)
        # Quantize lightly to 2x2 dot blocks so every circular dot transitions crisply!
        fbm_dot = cv2.resize(cv2.resize(fbm_s, (COLS, ROWS), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_NEAREST)
        grain_dot = cv2.resize(rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
        raw = 0.58 * fbm_dot + 0.24 * (1.0 - self.xn) + 0.18 * grain_dot
        return np.clip((raw - 0.15) / 0.72, 0.05, 0.94)

    def _build_directional_wave_maps(self, rng):
        """2x2 dot-quantized organic per-pixel wave maps: sun-outward (Spring/Summer) & cold-inward (Autumn/Winter)."""
        fbm_w = self._make_aniso_fbm(H, W, rng, aniso_x=1.6, power=1.45, max_f=0.28)
        fbm_dot = cv2.resize(cv2.resize(fbm_w, (COLS, ROWS), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_NEAREST)
        grain_dot = cv2.resize(rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
        # Distance outward from the sun at (0.145, 0.22)
        d_sun = np.hypot((self.xn - 0.145) * 0.95, (self.yn - 0.22) * 0.90)
        d_sun_n = np.clip(d_sun / 1.10, 0.0, 1.0)
        sun_raw = 0.56 * d_sun_n + 0.30 * fbm_dot + 0.14 * grain_dot
        lo, hi = float(np.percentile(sun_raw, 2)), float(np.percentile(sun_raw, 98))
        sun_wave = np.clip((sun_raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.88 + 0.06
        cold_wave = 1.0 - sun_wave
        return sun_wave.astype(np.float32), cold_wave.astype(np.float32)

    def _tone_grade_grid(self, grid, sat=1.30):
        blur_g = cv2.GaussianBlur(grid, (0, 0), sigmaX=1.0, sigmaY=1.0)
        grid = np.clip(grid + (grid - blur_g) * 0.28, 0.0, 1.0)
        grid = np.power(np.clip(grid, 0.0, 1.0), 1.04)
        grid = np.clip((grid - 0.45) * 1.09 + 0.46, 0.0, 1.0)
        luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
        return np.clip(luma + (grid - luma) * sat, 0.0, 1.0)

    def _build_seasonal_anchors(self):
        trunk_left_x = np.where(
            self.yn < 0.46,
            0.842 + 0.038 * np.clip(self.yn / 0.46, 0.0, 1.0),
            0.880 + 0.076 * np.clip((self.yn - 0.46) / 0.34, 0.0, 1.0),
        )
        trunk_fg_a = np.clip((self.xn - trunk_left_x) / 0.012, 0.0, 1.0)
        trunk_fg_a = cv2.GaussianBlur(trunk_fg_a.astype(np.float32), (0, 0), 0.55)
        solid_trunk = np.clip((self.xn - (trunk_left_x - 0.015)) / 0.025, 0.0, 1.0)

        shore_y = self.shore_y_2d
        lake_mask = (
            np.clip((self.yn - 0.486) / 0.008, 0.0, 1.0)
            * np.clip((shore_y - self.yn) / 0.016, 0.0, 1.0)
            * (1.0 - trunk_fg_a)
        )

        # Clean stray far-right blue edge sliver on ALL 4 trunk textures
        trunk_rgbs = []
        for bg_o in self.bgs_orig:
            tr = bg_o.copy()
            b_excess = tr[:, :, 2] - tr[:, :, 0]
            blue_sliver = (self.xn > 0.945) & (self.yn > 0.42) & (self.yn < 0.66) & (b_excess > 0.04)
            tr[blue_sliver] = np.roll(tr, 10, axis=1)[blue_sliver]
            trunk_rgbs.append(tr)

        sun_cx_sky, sun_cy_sky = 0.145, 0.220
        sun_d = np.hypot((self.xn - sun_cx_sky) * 1.0, (self.yn - sun_cy_sky) * (H / float(W)))
        u_y = np.clip(self.yn / 0.45, 0.0, 1.0)[:, :, None]
        u_x = np.clip(self.xn, 0.0, 1.0)[:, :, None]
        ang_s = np.arctan2(self.yn - sun_cy_sky, self.xn - sun_cx_sky)
        rays = ((0.5 + 0.5 * np.sin(ang_s * 12.0 + 0.5)) ** 2.4) * np.exp(-sun_d * 2.0) * np.clip((self.yn - 0.16) / 0.12, 0.0, 1.0)
        sun_rays_full = rays * np.clip((0.68 - self.yn) / 0.20, 0.0, 1.0)

        sky_specs = [
            (
                np.array([[[0.46, 0.74, 0.94]]], np.float32), np.array([[[0.92, 0.96, 0.95]]], np.float32),
                np.array([[[1.00, 0.97, 0.84]]], np.float32), 0.52, np.array([[[0.28, 0.26, 0.16]]], np.float32), 0.42,
                np.array([0.06, 0.34, 0.48], np.float32), np.array([0.16, 0.48, 0.60], np.float32), 0.06,
            ),
            (
                np.array([[[0.44, 0.70, 0.91]]], np.float32), np.array([[[0.94, 0.92, 0.82]]], np.float32),
                np.array([[[1.00, 0.88, 0.50]]], np.float32), 0.74, np.array([[[0.48, 0.35, 0.10]]], np.float32), 0.78,
                np.array([0.04, 0.25, 0.41], np.float32), np.array([0.12, 0.38, 0.54], np.float32), 0.16,
            ),
            (
                np.array([[[0.40, 0.54, 0.74]]], np.float32), np.array([[[0.96, 0.78, 0.56]]], np.float32),
                np.array([[[1.00, 0.68, 0.34]]], np.float32), 0.72, np.array([[[0.42, 0.24, 0.08]]], np.float32), 0.52,
                np.array([0.08, 0.21, 0.34], np.float32), np.array([0.20, 0.32, 0.44], np.float32), 0.22,
            ),
            (
                np.array([[[0.48, 0.68, 0.88]]], np.float32), np.array([[[0.90, 0.93, 0.95]]], np.float32),
                np.array([[[0.98, 0.94, 0.84]]], np.float32), 0.46, np.array([[[0.22, 0.20, 0.16]]], np.float32), 0.28,
                np.array([0.36, 0.54, 0.68], np.float32), np.array([0.52, 0.68, 0.80], np.float32), 0.05,
            ),
        ]

        in_sky = np.clip((0.432 - self.yn) / 0.022, 0.0, 1.0)
        clean_sky_m = cv2.GaussianBlur((in_sky * (1.0 - solid_trunk)).astype(np.float32), (0, 0), 1.4)

        anchors = []
        lake_bases = []
        for idx, (bg_o, tr_rgb, spec) in enumerate(zip(self.bgs_orig, trunk_rgbs, sky_specs)):
            c_tr, c_hor, c_hcol, h_str, c_cor, d_str, w_near, w_far, w_tint = spec
            sky = c_tr * ((1.0 - u_y) * (0.38 + 0.62 * u_x)) + c_hor * (1.0 - (1.0 - u_y) * (0.38 + 0.62 * u_x))
            sky_halo = np.exp(-sun_d * 2.5)[:, :, None]
            sky = sky * (1.0 - sky_halo * h_str) + c_hcol * (sky_halo * h_str)
            sun_corona = np.exp(-((sun_d / 0.11) ** 1.6))[:, :, None]
            sun_disc = np.clip((0.052 - sun_d) / 0.022, 0.0, 1.0)[:, :, None]
            sky = np.clip(
                sky + sun_corona * c_cor + sun_disc * (d_str * np.array([[[1.0, 0.96, 0.80]]], np.float32))
                + rays[:, :, None] * (0.14 * d_str) * np.array([[[1.0, 0.90, 0.62]]], np.float32),
                0.0, 1.0,
            )

            bg = bg_o.copy()
            bg = bg * (1.0 - trunk_fg_a[:, :, None]) + tr_rgb * trunk_fg_a[:, :, None]
            bg = bg * (1.0 - clean_sky_m[:, :, None]) + sky * clean_sky_m[:, :, None]

            r, g, b = bg[:, :, 0], bg[:, :, 1], bg[:, :, 2]
            green_ex = g - 0.5 * (r + b)
            old_grass_l = (
                np.clip((self.yn - shore_y + 0.015) / 0.03, 0.0, 1.0)
                * np.clip((0.36 - self.xn) / 0.08, 0.0, 1.0)
                * np.clip((green_ex - 0.025) / 0.08, 0.0, 1.0)
            )
            bank_tones = [
                np.array([[[0.18, 0.28, 0.12]]], np.float32),
                np.array([[[0.14, 0.22, 0.10]]], np.float32),
                np.array([[[0.24, 0.18, 0.10]]], np.float32),
                np.array([[[0.84, 0.89, 0.95]]], np.float32),
            ]
            bg = bg * (1.0 - old_grass_l[:, :, None] * 0.60) + bank_tones[idx] * (old_grass_l[:, :, None] * 0.60)

            if idx == 3:
                on_shore = np.clip((self.yn - (shore_y - 0.005)) / 0.025, 0.0, 1.0) * (1.0 - trunk_fg_a * 0.75)
                luma_s = 0.299 * bg[:, :, 0] + 0.587 * bg[:, :, 1] + 0.114 * bg[:, :, 2]
                snow_w = on_shore * np.clip(0.42 + 0.52 * luma_s, 0.28, 0.86)
                bg = bg * (1.0 - snow_w[:, :, None]) + np.array([[[0.88, 0.92, 0.98]]], np.float32) * snow_w[:, :, None]

            anchors.append(np.clip(bg, 0.0, 1.0))

            if idx == 3:
                lake_base = bg_o.copy()
                ice_soft = cv2.GaussianBlur(lake_base, (0, 0), 1.0)
                lake_base = np.clip(lake_base * 0.65 + ice_soft * 0.35, 0.0, 1.0)
                lake_base[:, :, 0] = np.clip(lake_base[:, :, 0] * 0.95, 0, 1)
                lake_base[:, :, 2] = np.clip(lake_base[:, :, 2] * 1.06 + 0.03, 0, 1)
            else:
                lake_base = np.zeros_like(bg)
                for row in range(int(0.482 * H), int(0.885 * H)):
                    yn_r = row / float(H)
                    depth = max(yn_r - self.y_hor, 0.004)
                    src_row = int(np.clip(round((self.y_hor - depth * 0.88) * H), 0, int(self.y_hor * H) - 1))
                    refl_line = cv2.GaussianBlur(bg[max(0, src_row - 2) : src_row + 3, :], (0, 0), 1.8)[min(2, src_row)]
                    near_f = np.clip(depth / 0.37, 0.0, 1.0)
                    water_col = w_near * near_f + w_far * (1.0 - near_f)
                    fres = 0.20 + 0.70 * ((1.0 - min(0.55, 0.08 + depth * 0.95)) ** 3.2)
                    line_rgb = water_col * (1.0 - fres) + refl_line * fres

                    sun_cx = 0.145 + 0.025 * near_f
                    sun_halo = np.exp(-(((self.xn[row] - sun_cx) / (0.135 + 0.095 * near_f)) ** 2))[:, None]
                    warm_col = np.array([0.96, 0.82, 0.50], np.float32) if idx != 2 else np.array([0.98, 0.68, 0.36], np.float32)
                    line_rgb = line_rgb * (1.0 - sun_halo * w_tint) + warm_col * (sun_halo * w_tint)

                    right_shade = (np.clip((self.xn[row] - 0.64) / 0.36, 0.0, 1.0) ** 1.6)[:, None] * 0.24
                    lake_base[row] = np.clip(line_rgb * (1.0 - right_shade), 0.0, 1.0)
            lake_bases.append(lake_base)

        return anchors, lake_bases, lake_mask, trunk_fg_a, trunk_rgbs, sun_rays_full

    def _eval_bough_pt(self, bough, u, wind_val):
        p0, p1, p2, p3 = bough["pts"]
        omt = 1.0 - u
        x = omt**3 * p0[0] + 3 * omt**2 * u * p1[0] + 3 * omt * u**2 * p2[0] + u**3 * p3[0]
        y = omt**3 * p0[1] + 3 * omt**2 * u * p1[1] + 3 * omt * u**2 * p2[1] + u**3 * p3[1]
        y += bough["crook"] * math.sin(u * bough["crook_f"] + bough["crook_ph"]) * u * (1.0 - 0.3 * u)
        flex_y = wind_val * bough["flex"] * (u ** 1.8)
        flex_x = wind_val * bough["flex"] * 0.45 * (u ** 1.8)
        return (x + flex_x) * W, (y + flex_y) * H

    def _build_birch_fronds(self, rng):
        self.boughs = [
            {
                "pts": [(0.875, 0.145), (0.640, 0.035), (0.280, -0.025), (0.005, 0.085)],
                "r_root": 3.8, "r_tip": 1.0, "flex": 0.010, "nf": 18, "max_l": 0.34,
                "crook": 0.018, "crook_f": 9.5, "crook_ph": 0.7,
            },
            {
                "pts": [(0.880, 0.220), (0.675, 0.105), (0.435, 0.082), (0.205, 0.155)],
                "r_root": 3.4, "r_tip": 1.0, "flex": 0.008, "nf": 14, "max_l": 0.32,
                "crook": 0.015, "crook_f": 8.8, "crook_ph": 2.2,
            },
            {
                "pts": [(0.885, 0.285), (0.765, 0.225), (0.660, 0.215), (0.520, 0.258)],
                "r_root": 3.0, "r_tip": 1.0, "flex": 0.005, "nf": 10, "max_l": 0.24,
                "crook": 0.009, "crook_f": 8.0, "crook_ph": 1.3,
            },
            {
                "pts": [(0.870, 0.095), (0.750, 0.020), (0.630, -0.005), (0.485, 0.028)],
                "r_root": 2.8, "r_tip": 1.0, "flex": 0.007, "nf": 8, "max_l": 0.22,
                "crook": 0.010, "crook_f": 10.5, "crook_ph": 0.2,
            },
        ]

        fronds = []
        for bi, bough in enumerate(self.boughs):
            nf, max_l = bough["nf"], bough["max_l"]
            for j in range(nf):
                u = float(np.clip((j + rng.uniform(-0.30, 0.30)) / max(nf - 1, 1), 0.06, 0.98))
                u = float(np.clip(u + 0.04 * math.sin(u * 13.0), 0.06, 0.98))
                rx_px, ry_px = self._eval_bough_pt(bough, u, 0.0)
                rx, ry = rx_px / float(W), ry_px / float(H)

                if abs(rx - 0.625) < 0.055 and bi == 2:
                    length = float(rng.uniform(0.06, 0.11))
                elif 0.080 < rx < 0.215:
                    length = float(rng.uniform(0.06, 0.13))
                else:
                    length = float(rng.uniform(0.42, 1.05)) * max_l
                    if rx < 0.085:
                        length *= float(rng.uniform(0.95, 1.18))

                sun_prox = max(0.0, 1.0 - math.hypot((rx - 0.145) * 1.25, (ry + length * 0.45 - 0.22) * 1.15))
                n_seg = 9
                leaves = []
                for s_i in range(1, n_seg + 1):
                    n_l = 3 if (2 <= s_i <= 7) else 1
                    for _ in range(n_l):
                        leaves.append({
                            "seg": s_i,
                            "side": float(rng.choice([-1.0, 1.0])) * float(rng.uniform(0.6, 2.9)),
                            "along": float(rng.uniform(-0.35, 0.35)),
                            "rad_x": float(rng.uniform(1.3, 2.3)),
                            "rad_y": float(rng.uniform(0.9, 1.7)),
                            "lit": float(np.clip(sun_prox * 0.80 + rng.uniform(-0.22, 0.22), 0.0, 1.0)),
                            "shed_t": float(rng.uniform(0.15, 0.96)),
                            "au_tint": float(rng.uniform(0.0, 1.0)),
                            "is_blossom": bool(rng.random() < 0.18),
                            "blossom_pink": bool(rng.random() < 0.55),
                        })
                fronds.append({
                    "bough_idx": bi, "u": u, "len": length * H, "n_seg": n_seg,
                    "phase": float(rng.uniform(0, 2.0 * math.pi)),
                    "stiff": float(rng.uniform(0.70, 1.40)),
                    "base_lean": float(rng.uniform(-0.26, 0.08)) - 0.10 * (1.0 - u),
                    "au_shift": float(rng.uniform(-0.6, 0.6)),
                    "leaves": leaves,
                })
        return fronds

    def _build_lakeside_grass(self, rng):
        blades = []
        for i in range(66):
            bx = float(rng.uniform(0.005, 0.345))
            edge_w = max(0.25, 1.0 - (bx / 0.36) ** 1.4)
            by = float(rng.uniform(0.865, 0.995))
            bh = float(rng.uniform(0.06, 0.165)) * edge_w
            lit = float(np.clip(0.40 + 0.55 * (1.0 - bx / 0.36) + rng.uniform(-0.2, 0.2), 0.0, 1.0))
            blades.append({
                "bx": bx * W, "by": by * H, "h": bh * H,
                "lean": float(rng.uniform(-0.24, 0.28)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.75, 1.35)),
                "lit": lit, "is_sapling": False,
                "s_shift": float(rng.uniform(-0.7, 0.7)),  # per-blade organic seasonal color shift!
            })
        for i in range(40):
            bx = float(rng.uniform(0.67, 0.91))
            by = float(rng.uniform(0.80, 0.96))
            is_sap = i < 10 and 0.72 <= bx <= 0.86
            bh = float(rng.uniform(0.14, 0.24)) if is_sap else float(rng.uniform(0.05, 0.13))
            blades.append({
                "bx": bx * W, "by": by * H, "h": bh * H,
                "lean": float(rng.uniform(-0.32, 0.08)) if is_sap else float(rng.uniform(-0.25, 0.20)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.75, 1.30)),
                "lit": float(rng.uniform(0.15, 0.55)), "is_sapling": is_sap,
                "s_shift": float(rng.uniform(-0.7, 0.7)),
            })
        return blades

    def _build_shore_flowers(self, rng):
        fls = []
        for _ in range(34):
            bx = float(rng.uniform(0.015, 0.32)) if rng.random() < 0.72 else float(rng.uniform(0.70, 0.89))
            by = float(rng.uniform(0.86, 0.98))
            col = (0.99, 0.96, 0.97) if rng.random() < 0.45 else ((1.0, 0.76, 0.84) if rng.random() < 0.65 else (1.0, 0.92, 0.45))
            fls.append({
                "bx": bx * W, "by": by * H, "stem_h": float(rng.uniform(5.0, 12.0)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)), "col": col,
                "bloom_t": float(rng.uniform(0.1, 1.5)),
                "fade_t": float(rng.uniform(4.8, 6.6)),
            })
        return fls

    def _build_shore_fallen_leaves(self, rng):
        lvs = []
        for i in range(72):
            bx = float(rng.uniform(0.01, 0.92))
            sy = self._shore_y_at(bx)
            by = float(rng.uniform(sy + 0.005, 0.992))
            col = (0.96, 0.72, 0.16) if i % 3 == 0 else ((0.90, 0.44, 0.12) if i % 3 == 1 else (0.98, 0.84, 0.28))
            lvs.append({
                "x": int(round(bx * W)), "y": int(round(by * H)), "col": col,
                "appear_t": float(rng.uniform(11.6, 16.4)),
            })
        return lvs

    def _build_floating_autumn_leaves(self, rng):
        fls = []
        for i in range(22):
            x0 = float(rng.uniform(0.04, 0.82))
            u = float(rng.uniform(0.08, 0.90))
            sy = self._shore_y_at(x0)
            y = self.y_hor + 0.015 + (u ** 1.4) * (sy - self.y_hor - 0.03)
            col = (0.96, 0.72, 0.16) if i % 2 == 0 else (0.90, 0.46, 0.14)
            fls.append({
                "x0": x0, "y": y,
                "drift": float(rng.uniform(0.012, 0.032)) * float(rng.choice([-1.0, 1.0])),
                "phase": float(rng.uniform(0, 2.0 * math.pi)), "col": col,
                "appear_t": float(rng.uniform(12.0, 15.8)),
            })
        return fls

    def _build_petals(self, rng):
        return [{
            "x0": float(rng.uniform(0.04, 0.94)), "y0": float(rng.uniform(0.02, 0.72)),
            "vx": float(rng.uniform(-0.14, -0.05)), "vy": float(rng.uniform(0.08, 0.15)),
            "sway_f": int(rng.choice([3, 4, 5])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "pink": bool(rng.random() < 0.55),
        } for _ in range(36)]

    def _build_falling_leaves(self, rng):
        return [{
            "x0": float(rng.uniform(0.05, 0.95)), "y0": float(rng.uniform(0.00, 0.55)),
            "vx": float(rng.uniform(-0.15, -0.05)), "vy": float(rng.uniform(0.11, 0.20)),
            "rock_f": float(rng.uniform(1.6, 3.0)), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "col": (0.96, 0.72, 0.16) if i % 3 == 0 else ((0.90, 0.44, 0.12) if i % 3 == 1 else (0.98, 0.84, 0.28)),
        } for i in range(44)]

    def _build_snowflakes(self, rng):
        return [{
            "x0": float(rng.uniform(0.0, 1.0)), "y0": float(rng.uniform(0.0, 1.0)),
            "vx": float(rng.uniform(-0.12, -0.04)), "vy": float(rng.uniform(0.08, 0.22)),
            "sway_f": int(rng.choice([4, 5, 6])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "r": 1 if i < 62 else 2, "bright": float(rng.uniform(0.68, 1.0)),
        } for i in range(88)]

    def _build_spindrift(self, rng):
        return [{
            "x0": float(rng.uniform(0.0, 1.0)), "y": float(rng.uniform(0.54, 0.82)),
            "speed": float(rng.uniform(0.14, 0.24)), "len": float(rng.uniform(0.04, 0.09)),
        } for _ in range(14)]

    def _build_shore_laps(self, rng):
        return [{
            "x": float(0.03 + 0.78 * (i / 21.0) + rng.uniform(-0.018, 0.018)),
            "w": float(rng.uniform(0.035, 0.075)), "cycles": int(rng.choice([4, 5, 6])),
            "phase": float(rng.uniform(0, 2.0 * math.pi)),
        } for i in range(22)]

    def _build_dot_grid_glints(self, rng):
        glints = []
        y_min, y_max = int(0.495 * ROWS), int(0.845 * ROWS)
        # Restrained 150 randomized 1x1 diamond sparkles: 83% tightly hugging the sun reflection path,
        # only 25 sparse subtle sparkles across the rest of the lake so water stays calm & weather reads clearly!
        for i in range(150):
            cycles = int(rng.choice([8, 10, 12, 14]))
            in_sun = bool(i < 125)
            tight_core = bool(i < 90)
            coords = []
            for _k in range(cycles):
                r = int(rng.integers(y_min, y_max))
                near = (r - y_min) / float(max(1, y_max - y_min))
                sun_c = int((0.15 + 0.025 * near) * COLS)
                if tight_core:
                    c = int(np.clip(round(rng.normal(sun_c, 4.2 + 4.8 * near)), 1, COLS - 2))
                elif in_sun:
                    c = int(np.clip(round(rng.normal(sun_c, 8.2 + 7.2 * near)), 1, COLS - 2))
                else:
                    c = int(rng.integers(2, COLS - 2))
                coords.append((r, c))
            glints.append({
                "coords": coords, "cycles": cycles, "phase": float(rng.uniform(0.0, 1.0)),
                "width": float(rng.uniform(0.08, 0.13)), "in_sun": in_sun, "tight": tight_core,
                "amp": float(rng.uniform(0.92, 1.0)) if in_sun else float(rng.uniform(0.68, 0.88)),
            })
        return glints

    def _make_tiled_circle_alpha(self, ss=4):
        h = PIXEL_SIZE * ss
        c, r = h * 0.5, RADIUS * ss
        yy, xx = np.mgrid[0:h, 0:h].astype(np.float32) + 0.5
        hi = (np.hypot(xx - c, yy - c) <= r).astype(np.float32)
        cell = hi.reshape(PIXEL_SIZE, ss, PIXEL_SIZE, ss).mean(axis=(1, 3))[:, :, None].astype(np.float32)
        return np.tile(cell, (ROWS, COLS, 1))

    def _load_mono_font(self, size):
        for p in ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"]:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()

    def _prerender_code_strip(self):
        line_h = 28
        loop_h = (len(SCROLL_CODE) + 4) * line_h
        strip_h = loop_h * 2 + CODE_H
        img = Image.new("RGB", (OUT_W, strip_h), (9, 10, 12))
        draw = ImageDraw.Draw(img)
        cols_c = {
            "num": (70, 74, 86), "com": (114, 120, 126), "kw": (236, 178, 104),
            "fn": (146, 200, 224), "numl": (232, 138, 106), "str": (150, 198, 140), "txt": (216, 214, 206),
        }
        for rep in range(3):
            yb = rep * loop_h + 18
            for idx, text in enumerate(SCROLL_CODE):
                y = yb + idx * line_h
                if y >= strip_h - 10:
                    break
                draw.text((24, y), f"{idx + 1:3d}", font=self.font_code, fill=cols_c["num"])
                x, pos = 84, 0
                for m in TOKEN_RE.finditer(text):
                    if m.start() > pos:
                        seg = text[pos : m.start()]
                        draw.text((x, y), seg, font=self.font_code, fill=cols_c["txt"])
                        x += draw.textlength(seg, font=self.font_code)
                    tok = m.group(0)
                    c = (
                        cols_c["com"] if m.group(1) else
                        cols_c["str"] if m.group(2) else
                        cols_c["numl"] if m.group(3) else
                        cols_c["kw"] if tok in JS_KW else
                        cols_c["fn"] if (m.end() < len(text) and text[m.end()] == "(") else
                        cols_c["txt"]
                    )
                    draw.text((x, y), tok, font=self.font_code, fill=c)
                    x += draw.textlength(tok, font=self.font_code)
                    pos = m.end()
                if pos < len(text):
                    draw.text((x, y), text[pos:], font=self.font_code, fill=cols_c["txt"])
        return np.array(img, dtype=np.float32), loop_h

    def _make_code_panel_fade(self):
        m = np.ones((CODE_H, 1, 1), dtype=np.float32)
        m[:26, 0, 0] = np.linspace(0.0, 1.0, 26) ** 1.1
        m[-84:, 0, 0] = np.linspace(1.0, 0.0, 84) ** 1.3
        return m

    # ── 1. BUILD PER-PIXEL TRANSITIONED BACKGROUND (ZERO FULL-FRAME CROSSFADE ACROSS ALL 4 SEASONS!) ──
    def _eval_warm_pair(self, t, hw=0.075):
        """Return (a_idx, b_idx, mask_2d) for organic per-pixel warm-season shifts (Spring->Summer->Autumn; resets invisibly under full Winter)."""
        if 0.6 <= t <= 5.0 or t >= 19.8 or t < 0.6:
            return 0, 0, None
        if 5.0 < t < 7.0:
            p = smoothstep(5.0, 7.0, t)
            m = smoothstep_arr(self.dot_sun_wave_hi - hw, self.dot_sun_wave_hi + hw, p)
            return 0, 1, m[:, :, None]
        if 7.0 <= t <= 11.0:
            return 1, 1, None
        if 11.0 < t < 13.0:
            p = smoothstep(11.0, 13.0, t)
            m = smoothstep_arr(self.dot_cold_wave_hi - hw, self.dot_cold_wave_hi + hw, p)
            return 1, 2, m[:, :, None]
        return 2, 2, None

    def build_background_canvas(self, t, ws, snow_p, xmas_p):
        tau = 2.0 * math.pi * t / DURATION

        # (a) Warm-season base (shifts PIXEL-BY-PIXEL along organic directional FBM waves: Spring->Summer->Autumn!)
        ia, ib, m_warm = self._eval_warm_pair(t, hw=0.070)
        if m_warm is None:
            warm_anchor = self.anchors[ia]
            liq_lake = self.lake_bases[ia]
            warm_trunk = self.trunk_rgbs[ia]
        else:
            warm_anchor = self.anchors[ia] * (1.0 - m_warm) + self.anchors[ib] * m_warm
            liq_lake = self.lake_bases[ia] * (1.0 - m_warm) + self.lake_bases[ib] * m_warm
            warm_trunk = self.trunk_rgbs[ia] * (1.0 - m_warm) + self.trunk_rgbs[ib] * m_warm

        # (b) Sky & far treeline: Autumn->Winter (cold breeze right->left) & Winter->Spring (warm sun left->right) PIXEL-BY-PIXEL!
        if 17.1 < t < 19.4:
            p_wi = smoothstep(17.1, 19.4, t)
            m_sky_wi = smoothstep_arr(self.dot_cold_wave_hi - 0.11, self.dot_cold_wave_hi + 0.11, p_wi)[:, :, None]
            sky_blended = self.anchors[2] * (1.0 - m_sky_wi) + self.anchors[3] * m_sky_wi
        elif 19.4 <= t <= 22.35:
            sky_blended = self.anchors[3]
        elif t > 22.35 or t < 0.65:
            u_th = (t - 22.35) / 2.30 if t > 22.35 else (t + 1.65) / 2.30
            p_sp = smoothstep(0.0, 1.0, u_th)
            m_sky_sp = smoothstep_arr(self.dot_sun_wave_hi - 0.11, self.dot_sun_wave_hi + 0.11, p_sp)[:, :, None]
            sky_blended = self.anchors[3] * (1.0 - m_sky_sp) + self.anchors[0] * m_sky_sp
        else:
            sky_blended = warm_anchor

        # (c) Bottom shore bank transitions PIXEL-BY-PIXEL into white Winter snow patches (NO ghostly global fade!)
        in_sky = np.clip((0.50 - self.yn) / 0.04, 0.0, 1.0)[:, :, None]
        dot_snow = smoothstep_arr(self.snow_thresh_hi - 0.045, self.snow_thresh_hi + 0.045, snow_p)[:, :, None]
        shore_blended = warm_anchor * (1.0 - dot_snow) + self.anchors[3] * dot_snow

        canvas = shore_blended * (1.0 - in_sky) + sky_blended * in_sky

        # (d) Liquid seasonal lake base (Spring/Summer/Autumn — Winter ice switches PER-PIXEL on the 135x162 grid!)
        m3 = self.lake_mask[:, :, None]
        canvas[:] = canvas * (1.0 - m3) + liq_lake * m3

        # (e) Solid birch trunk: Red-and-White Christmas ribbon CLIMBS PIXEL-BY-PIXEL from trunk base up to bough fork!
        #     (xmas_p: 0.0 -> 0.56 climbs up the solid trunk cleanly without ghostly fading!)
        rib_climb_mask = smoothstep_arr(self.trunk_rib_s_hi - 0.030, self.trunk_rib_s_hi + 0.030, xmas_p)[:, :, None]
        trunk_cur = warm_trunk * (1.0 - rib_climb_mask) + self.trunk_rgbs[3] * rib_climb_mask
        ta3 = self.trunk_fg_a[:, :, None]
        canvas[:] = canvas * (1.0 - ta3) + trunk_cur * ta3

        # (f) Shoreline lapping wavelets (only where water is not yet frozen near shore!)
        warm_sum = max(ws[0] + ws[1] + ws[2], 1e-4)
        w0, w1, w2 = ws[0] / warm_sum, ws[1] / warm_sum, ws[2] / warm_sum
        liq_shore = max(0.0, 1.0 - smoothstep(0.0, 0.35, eval_freeze_progress(t)))
        if liq_shore > 0.03:
            for lp in self.shore_laps:
                ph = lp["cycles"] * tau + lp["phase"]
                surge = 0.5 + 0.5 * math.sin(ph)
                xn = lp["x"]
                sy = self._shore_y_at(xn)
                y_lap = int(round((sy - 0.006 + 0.014 * surge) * H))
                x_l = max(1, int(round((xn - lp["w"] * 0.5) * W)))
                x_r = min(W - 2, int(round((xn + lp["w"] * 0.5) * W)))
                if 0 <= y_lap < H - 3:
                    a_lap = (0.26 + 0.34 * surge) * liq_shore
                    sun_w = math.exp(-(((xn - 0.14) / 0.24) ** 2))
                    foam = (
                        np.array([0.82 + 0.16 * sun_w, 0.90 + 0.08 * sun_w, 0.90], np.float32) * (w0 + w1)
                        + np.array([0.92, 0.80, 0.64], np.float32) * w2
                    )
                    canvas[y_lap, x_l:x_r] = canvas[y_lap, x_l:x_r] * (1.0 - a_lap * 0.62) + foam * (a_lap * 0.62)
                    canvas[y_lap + 1 : y_lap + 3, x_l:x_r] = np.clip(
                        canvas[y_lap + 1 : y_lap + 3, x_l:x_r] * (1.0 - 0.16 * surge * liq_shore) + foam * (0.09 * surge * liq_shore),
                        0.0, 1.0,
                    )

        # (f) AUTUMN: Fallen golden birch leaves accumulating on shore bank & buried pixel-by-pixel as snow covers them!
        if 11.4 <= t <= 19.6:
            for lv in self.shore_fallen_leaves:
                lx, ly = lv["x"], lv["y"]
                if not (2 <= lx < W - 2 and 2 <= ly < H - 2):
                    continue
                # Buried cleanly pixel-by-pixel once local snow covers that exact pebble!
                local_snow = smoothstep(self.snow_thresh_hi[ly, lx] - 0.04, self.snow_thresh_hi[ly, lx] + 0.04, snow_p)
                a_lv = smoothstep(lv["appear_t"] - 0.5, lv["appear_t"] + 0.3, t) * (1.0 - local_snow)
                if a_lv < 0.08:
                    continue
                c_l = np.array(lv["col"], np.float32)
                canvas[ly - 1 : ly + 1, lx - 1 : lx + 2] = canvas[ly - 1 : ly + 1, lx - 1 : lx + 2] * (1.0 - 0.88 * a_lv) + c_l * (0.88 * a_lv)

            for fl in self.floating_autumn_leaves:
                a_fl = smoothstep(fl["appear_t"] - 0.5, fl["appear_t"] + 0.4, t) * (1.0 - smoothstep(17.2, 18.6, t))
                if a_fl < 0.08:
                    continue
                fx = int(round((fl["x0"] + fl["drift"] * math.sin(2.0 * tau + fl["phase"])) * W))
                fy = int(round((fl["y"] + 0.004 * math.cos(3.0 * tau + fl["phase"])) * H))
                if 2 <= fx < W - 2 and 2 <= fy < H - 2 and self.lake_mask[fy, fx] > 0.3:
                    c_l = np.array(fl["col"], np.float32)
                    canvas[fy + 1, fx - 1 : fx + 2] *= (1.0 - 0.25 * a_fl)
                    canvas[fy, fx - 1 : fx + 2] = canvas[fy, fx - 1 : fx + 2] * (1.0 - 0.90 * a_fl) + c_l * (0.90 * a_fl)

        return canvas

    # ── 2. BIRCH BOUGHS + 50 FRONDS + PIXEL-BY-PIXEL RIBBON SPIRAL ALONG BOUGH #2! ──
    def draw_seasonal_birch_tree(self, canvas, t, ws, xmas_p):
        tau = 2.0 * math.pi * t / DURATION
        wind_global = 0.65 * math.sin(5.0 * tau) + 0.35 * math.sin(9.0 * tau + 0.85)
        snow_p = eval_snow_progress(t)

        # (A) 4 gnarly birch boughs (ribbon spirals progressively from fork u=0 -> hook u=0.68 as xmas_p goes 0.52 -> 0.84!)
        for bi, bough in enumerate(self.boughs):
            n_b = 22
            b_pts = [self._eval_bough_pt(bough, k / float(n_b), wind_global) for k in range(n_b + 1)]
            for k in range(n_b):
                u_mid = (k + 0.5) / float(n_b)
                thick = max(1, int(round(bough["r_root"] * (1.0 - u_mid) + bough["r_tip"] * u_mid)))
                p0 = (int(round(b_pts[k][0])), int(round(b_pts[k][1])))
                p1 = (int(round(b_pts[k + 1][0])), int(round(b_pts[k + 1][1])))
                cv2.line(canvas, p0, p1, (0.14, 0.13, 0.11), thick, lineType=cv2.LINE_AA)
                if thick >= 2:
                    cv2.line(canvas, (p0[0], p0[1] + 1), (p1[0], p1[1] + 1), (0.42, 0.40, 0.35), 1, lineType=cv2.LINE_AA)
                # Crisp snow frosting grows progressively along top of bough in Winter!
                b_snow_w = smoothstep(0.15 + 0.65 * u_mid - 0.12, 0.15 + 0.65 * u_mid + 0.12, snow_p)
                if b_snow_w > 0.08 and thick >= 2:
                    ov_s = canvas.copy()
                    cv2.line(ov_s, (p0[0], p0[1] - 1), (p1[0], p1[1] - 1), (0.92, 0.95, 0.99), 1, lineType=cv2.LINE_AA)
                    canvas[:] = canvas * (1.0 - 0.85 * b_snow_w) + ov_s * (0.85 * b_snow_w)
                # Pixel-by-pixel red-and-white Christmas ribbon crawling OUT along bough #2 (s: 0.52 -> 0.84)!
                if bi == 2 and u_mid < 0.68:
                    seg_s = 0.52 + (u_mid / 0.68) * 0.32
                    seg_on = smoothstep(seg_s - 0.025, seg_s + 0.025, xmas_p)
                    if seg_on > 0.10:
                        rib_c = (0.84, 0.14, 0.16) if (k % 2 == 0) else (0.96, 0.95, 0.94)
                        ov_r = canvas.copy()
                        cv2.line(ov_r, p0, p1, rib_c, max(2, thick), lineType=cv2.LINE_AA)
                        canvas[:] = canvas * (1.0 - 0.92 * seg_on) + ov_r * (0.92 * seg_on)

        # Fluttering Christmas ribbon tail unfurls progressively segment-by-segment as xmas_p passes 0.62!
        tail_prog = smoothstep(0.60, 0.78, xmas_p)
        if tail_prog > 0.04:
            rx0, ry0 = self._eval_bough_pt(self.boughs[2], 0.24, wind_global)
            pts_rib = [(rx0, ry0)]
            x_r, y_r = rx0, ry0
            for k in range(1, 7):
                s = k / 6.0
                ang = -0.18 + 0.42 * wind_global * (s ** 1.3) + 0.24 * math.sin(10.0 * tau - s * 3.0) * s
                x_r += math.sin(ang) * 4.2
                y_r += math.cos(ang) * 4.2
                pts_rib.append((x_r, y_r))
            n_draw = max(1, int(round(tail_prog * 6)))
            for k in range(n_draw):
                rc = (0.84, 0.14, 0.16) if k % 2 == 0 else (0.96, 0.95, 0.94)
                p0 = (int(round(pts_rib[k][0])), int(round(pts_rib[k][1])))
                p1 = (int(round(pts_rib[k + 1][0])), int(round(pts_rib[k + 1][1])))
                cv2.line(canvas, p0, p1, rc, 2, lineType=cv2.LINE_AA)

        # (B) Per-leaf organic time-lapse foliage progression
        shed_prog = smoothstep(13.8, 18.6, t) if (13.0 <= t <= 22.0) else (1.0 if t > 22.0 else 0.0)
        regrow = smoothstep(22.2, 24.0, t) if t >= 22.2 else (1.0 if t >= 0.8 else 0.45 + 0.55 * smoothstep(0.0, 0.8, t))
        base_leaf_cov = regrow if t < 13.5 else ((1.0 - shed_prog) if t <= 22.2 else smoothstep(22.2, 24.0, t) * 0.45)
        blossom_w = ws[0] * (1.0 - 0.5 * ws[1])

        c_sp_sh, c_sp_su = np.array([0.16, 0.36, 0.14], np.float32), np.array([0.66, 0.84, 0.32], np.float32)
        c_su_sh, c_su_su = np.array([0.08, 0.20, 0.09], np.float32), np.array([0.54, 0.66, 0.22], np.float32)
        c_au_gold, c_au_orng = np.array([0.96, 0.74, 0.18], np.float32), np.array([0.86, 0.38, 0.10], np.float32)
        c_rim_sun = np.array([1.00, 0.94, 0.58], np.float32)

        for fr in self.fronds:
            bough = self.boughs[fr["bough_idx"]]
            x, y = self._eval_bough_pt(bough, fr["u"], wind_global)
            n = fr["n_seg"]
            seg_len = fr["len"] / float(n)
            pts = [(x, y)]

            local_wind = wind_global * fr["stiff"] + 0.36 * math.sin(9.0 * tau - x * 0.025 + fr["phase"])
            for i in range(1, n + 1):
                s = i / float(n)
                tip_wave = 0.22 * math.sin(9.0 * tau - s * 2.8 + fr["phase"]) * (s ** 1.2)
                angle = fr["base_lean"] + (0.34 * local_wind * (s ** 1.35)) + tip_wave
                x += math.sin(angle) * seg_len
                y += math.cos(angle) * seg_len
                pts.append((x, y))

            twig_col = (
                (0.14, 0.16, 0.11) if snow_p < 0.05 else
                tuple(float(v) for v in (np.array([0.14, 0.15, 0.12]) * (1.0 - snow_p * 0.55) + np.array([0.30, 0.34, 0.40]) * (snow_p * 0.55)))
            )
            pts_i = np.array([[int(round(px)), int(round(py))] for px, py in pts], dtype=np.int32)
            cv2.polylines(canvas, [pts_i], False, twig_col, 1, lineType=cv2.LINE_AA)

            au_local = smoothstep(10.5 + fr["au_shift"], 14.0 + fr["au_shift"], t) if t >= 9.0 else 0.0
            if base_leaf_cov < 0.02:
                continue

            for lf in fr["leaves"]:
                if base_leaf_cov < lf["shed_t"] * 0.92:
                    continue
                leaf_scale = min(1.0, (base_leaf_cov - lf["shed_t"] * 0.92) / 0.18)
                si = lf["seg"]
                p0, p1 = pts[si - 1], pts[si]
                tx, ty = p1[0] - p0[0], p1[1] - p0[1]
                tl = max(math.hypot(tx, ty), 1e-4)
                nx_s, ny_s = -ty / tl, tx / tl
                lx = p1[0] + nx_s * lf["side"] + tx * lf["along"]
                ly = p1[1] + ny_s * lf["side"] + ty * lf["along"]

                d_sun_l = math.hypot((lx / float(W) - 0.145), (ly / float(H) - 0.22) * (H / float(W)))
                backlit = (max(0.0, 1.0 - d_sun_l / 0.18) ** 1.6) * (0.45 * ws[0] + 1.0 * ws[1] + 0.65 * ws[2])
                shimmer = 0.10 * math.sin(12.0 * tau + fr["phase"] + si * 0.9)
                lit = max(0.0, min(1.0, lf["lit"] + shimmer + backlit * 0.50))

                sp_su_sum = max(ws[0] + ws[1], 1e-4)
                g_sh = (c_sp_sh * ws[0] + c_su_sh * ws[1]) / sp_su_sum
                g_su = (c_sp_su * ws[0] + c_su_su * ws[1]) / sp_su_sum
                green_c = g_sh * (1.0 - lit) + g_su * lit
                au_c = (c_au_gold * (1.0 - lf["au_tint"]) + c_au_orng * lf["au_tint"]) * (0.52 + 0.58 * lit)
                leaf_c = green_c * (1.0 - au_local) + au_c * au_local

                if lf["is_blossom"] and blossom_w > 0.08:
                    b_col = np.array([1.00, 0.84, 0.90], np.float32) if lf["blossom_pink"] else np.array([0.99, 0.98, 0.97], np.float32)
                    leaf_c = leaf_c * (1.0 - blossom_w * 0.92) + b_col * (blossom_w * 0.92)

                leaf_c = np.clip(leaf_c * (1.0 - backlit * 0.50) + c_rim_sun * (backlit * 0.50), 0.0, 1.0)
                ang_deg = math.degrees(math.atan2(ty, tx)) + (25.0 if lf["side"] > 0 else -25.0)
                cv2.ellipse(
                    canvas,
                    (int(round(lx)), int(round(ly))),
                    (max(1, int(round(lf["rad_x"] * leaf_scale))), max(1, int(round(lf["rad_y"] * leaf_scale)))),
                    ang_deg, 0, 360, tuple(float(v) for v in leaf_c), -1, cv2.LINE_AA,
                )

        ray_amp = (0.04 * ws[0] + 0.14 * ws[1] + 0.07 * ws[2] + 0.02 * ws[3]) * (0.78 + 0.22 * math.sin(4.0 * tau + 0.4))
        if ray_amp > 0.01:
            r_col = np.array([[[1.0, 0.92, 0.62]]], np.float32) if ws[2] < 0.5 else np.array([[[1.0, 0.78, 0.45]]], np.float32)
            canvas[:] = np.clip(canvas + self.sun_rays_full[:, :, None] * ray_amp * r_col, 0.0, 1.0)

        return self._eval_bough_pt(self.boughs[2], 0.68, wind_global)

    # ── 3. PER-BLADE ORGANIC 4-SEASON SHORE GRASS & SPRING WILDFLOWERS ───────
    def draw_seasonal_shore_grass(self, canvas, t, ws, snow_p):
        tau = 2.0 * math.pi * t / DURATION
        wind_g = 0.65 * math.sin(5.0 * tau + 0.45) + 0.35 * math.sin(9.0 * tau + 1.3)

        for bl in self.grass_blades:
            # Each grass blade shifts seasons organically on its own local time offset!
            t_b = (t + bl["s_shift"]) % DURATION
            ws_b = season_weights(t_b)
            # Local snow check right at this blade's root!
            ix_b, iy_b = int(np.clip(bl["bx"], 0, W - 1)), int(np.clip(bl["by"], 0, H - 1))
            b_frost = smoothstep(self.snow_thresh_hi[iy_b, ix_b] - 0.08, self.snow_thresh_hi[iy_b, ix_b] + 0.08, snow_p)

            base_col = (
                np.array([0.14, 0.30, 0.10], np.float32) * ws_b[0]
                + np.array([0.09, 0.21, 0.08], np.float32) * ws_b[1]
                + np.array([0.30, 0.20, 0.09], np.float32) * ws_b[2]
            ) / max(ws_b[0] + ws_b[1] + ws_b[2], 1e-4)
            base_col = base_col * (1.0 - b_frost) + np.array([0.48, 0.52, 0.56], np.float32) * b_frost

            tip_sh = (
                np.array([0.28, 0.54, 0.18], np.float32) * ws_b[0]
                + np.array([0.20, 0.42, 0.14], np.float32) * ws_b[1]
                + np.array([0.62, 0.42, 0.16], np.float32) * ws_b[2]
            ) / max(ws_b[0] + ws_b[1] + ws_b[2], 1e-4)
            tip_sh = tip_sh * (1.0 - b_frost) + np.array([0.80, 0.86, 0.92], np.float32) * b_frost

            tip_sun = (
                np.array([0.74, 0.88, 0.34], np.float32) * ws_b[0]
                + np.array([0.70, 0.82, 0.28], np.float32) * ws_b[1]
                + np.array([0.92, 0.68, 0.24], np.float32) * ws_b[2]
            ) / max(ws_b[0] + ws_b[1] + ws_b[2], 1e-4)
            tip_sun = tip_sun * (1.0 - b_frost) + np.array([0.93, 0.96, 0.99], np.float32) * b_frost

            bh = bl["h"] * (1.0 - 0.35 * b_frost)
            local_w = wind_g * bl["stiff"] + 0.42 * math.sin(9.0 * tau - bl["bx"] * 0.04 + bl["phase"])
            tip_dx = (bl["lean"] + 0.36 * local_w) * bh
            tip_dy = math.sqrt(max(bh * bh * 0.45, bh * bh - 0.55 * tip_dx * tip_dx))

            pts = [(bl["bx"] + tip_dx * ((k / 5.0) ** 1.75), bl["by"] - tip_dy * (k / 5.0)) for k in range(6)]
            c_tip = tip_sh * (1.0 - bl["lit"]) + tip_sun * bl["lit"]
            for k in range(5):
                s_mid = (k + 0.5) / 5.0
                col = tuple(float(v) for v in (base_col * (1.0 - s_mid) + c_tip * s_mid))
                cv2.line(canvas, (int(round(pts[k][0])), int(round(pts[k][1]))), (int(round(pts[k + 1][0])), int(round(pts[k + 1][1]))), col, 1, cv2.LINE_AA)

            if bl["is_sapling"] and b_frost < 0.55:
                for k in (2, 3, 4, 5):
                    px, py = pts[k]
                    side = 2.0 if (k % 2 == 0) else -2.0
                    cv2.ellipse(canvas, (int(round(px + side)), int(round(py))), (2, 1), 25 if side > 0 else -25, 0, 360, tuple(float(v) for v in c_tip), -1, cv2.LINE_AA)

        # Spring wildflowers bloom & fade individually flower-by-flower!
        if t <= 7.0:
            for fl in self.shore_flowers:
                a_fl = smoothstep(fl["bloom_t"] - 0.3, fl["bloom_t"] + 0.3, t) * (1.0 - smoothstep(fl["fade_t"] - 0.5, fl["fade_t"] + 0.4, t))
                if a_fl < 0.08:
                    continue
                sway = (wind_g * 0.42 + 0.25 * math.sin(9.0 * tau + fl["phase"])) * fl["stem_h"]
                fx, fy = int(round(fl["bx"] + sway)), int(round(fl["by"] - fl["stem_h"]))
                if 2 <= fx < W - 2 and 2 <= fy < H - 2:
                    c_f = np.array(fl["col"], np.float32)
                    canvas[fy - 1 : fy + 1, fx - 1 : fx + 1] = canvas[fy - 1 : fy + 1, fx - 1 : fx + 1] * (1.0 - 0.92 * a_fl) + c_f * (0.92 * a_fl)

    # ── 4. FOREGROUND DOT-GRID SEASONAL WEATHER (DRAWN AFTER WATER/ICE SO PETALS, LEAVES & SNOW READ CRISPLY!) ──
    def apply_foreground_weather_dots(self, grid, t, ws):
        tau = 2.0 * math.pi * t / DURATION

        # (a) Spring fluttering pink & white cherry/birch petals
        if ws[0] > 0.04:
            a_p = min(1.0, ws[0] * 1.15)
            for p in self.petals:
                px = ((p["x0"] + p["vx"] * (t / DURATION) * 3.0 + 0.025 * math.sin(p["sway_f"] * tau + p["phase"])) % 1.0) * COLS
                py = ((p["y0"] + p["vy"] * (t / DURATION) * 3.0) % 0.88) * ROWS
                c0, r0 = int(round(px)), int(round(py))
                if 1 <= c0 < COLS - 1 and 1 <= r0 < ROWS - 1:
                    col = np.array([1.00, 0.78, 0.86], np.float32) if p["pink"] else np.array([1.00, 0.99, 0.96], np.float32)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.90 * a_p) + col * (0.90 * a_p)

        # (b) Autumn tumbling golden & orange birch leaves (clear 2-dot leaf silhouette with dark micro-contrast!)
        if ws[2] > 0.04:
            a_l = min(1.0, ws[2] * 1.15)
            for lf in self.falling_leaves:
                rock = math.sin(lf["rock_f"] * t + lf["phase"])
                lx = ((lf["x0"] + lf["vx"] * (t / DURATION) * 3.0 + 0.030 * rock) % 1.0) * COLS
                ly = ((lf["y0"] + lf["vy"] * (t / DURATION) * 3.0 + 0.007 * math.cos(2.0 * lf["rock_f"] * t + lf["phase"])) % 0.90) * ROWS
                c0, r0 = int(round(lx)), int(round(ly))
                if 1 <= c0 < COLS - 2 and 1 <= r0 < ROWS - 2:
                    col = np.array(lf["col"], np.float32)
                    # Subtle 1-dot shadow below leaf so warm gold/orange leaf pops crisply over both sky & lake!
                    grid[r0 + 1, c0] *= (1.0 - 0.22 * a_l)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.96 * a_l) + col * (0.96 * a_l)
                    dc = 1 if rock >= 0 else -1
                    dr = 0 if abs(rock) < 0.65 else 1
                    grid[r0 + dr, c0 + dc] = grid[r0 + dr, c0 + dc] * (1.0 - 0.72 * a_l) + (col * 0.85) * (0.72 * a_l)

        # (c) Winter 3-layer drifting snowflakes + gentle low spindrift (NEVER overwritten by frozen ice!)
        if ws[3] > 0.04:
            a_s = min(1.0, ws[3] * 1.15)
            for sf in self.snowflakes:
                sx = ((sf["x0"] + sf["vx"] * (t / DURATION) * 4.0 + 0.018 * math.sin(sf["sway_f"] * tau + sf["phase"])) % 1.0) * COLS
                sy = ((sf["y0"] + sf["vy"] * (t / DURATION) * 4.0) % 0.97) * ROWS
                c0, r0 = int(round(sx)), int(round(sy))
                if 1 <= c0 < COLS - 2 and 1 <= r0 < ROWS - 2:
                    col = np.array([0.97, 0.99, 1.00], np.float32) * sf["bright"]
                    w_s = (0.95 if sf["r"] > 1 else 0.78) * a_s
                    grid[r0, c0] = grid[r0, c0] * (1.0 - w_s) + col * w_s
                    if sf["r"] > 1:
                        # Soft crisp foreground flake cross-edge (1 neighboring dot at lower alpha)
                        grid[r0, c0 + 1] = grid[r0, c0 + 1] * (1.0 - 0.42 * a_s) + col * (0.42 * a_s)
                        grid[r0 + 1, c0] = grid[r0 + 1, c0] * (1.0 - 0.36 * a_s) + col * (0.36 * a_s)

            for sp in self.spindrift:
                xh = ((sp["x0"] - sp["speed"] * (t / DURATION) * 5.0) % 1.15 - 0.08) * COLS
                r0 = int(round(sp["y"] * ROWS))
                l_px = max(2, int(round(sp["len"] * COLS)))
                if 0 <= r0 < ROWS:
                    for k in range(l_px):
                        c0 = int(round(xh)) + k
                        if 0 <= c0 < COLS:
                            env = math.sin(math.pi * (k + 0.5) / float(l_px)) * 0.36 * a_s
                            grid[r0, c0] = grid[r0, c0] * (1.0 - env) + np.array([0.94, 0.97, 1.00], np.float32) * env

    # ── 5. BUILD EXACT-SILHOUETTE FOREGROUND RGBA LAYER (DUCK, FISH & RIGID LANTERN — ZERO BOXES!) ──
    def build_hero_fg_layer(self, t, ws, xmas_p, hook_xy):
        """Render duck, fish & swinging lantern into a clean separate RGBA buffer to composite AFTER live water!"""
        tau = 2.0 * math.pi * t / DURATION
        fg_rgb = np.zeros((H, W, 3), dtype=np.float32)
        fg_a = np.zeros((H, W), dtype=np.float32)
        fg_add = np.zeros((H, W, 3), dtype=np.float32)  # additive soft lantern halo & near-shore ice glow!

        # (a) Colorful Mallard Duck + V-wake + flipped reflection (Spring & early Summer!)
        if 0.0 <= t <= 10.8:
            u = t / 10.8
            a_duck = smoothstep(0.0, 0.9, t) * (1.0 - smoothstep(9.2, 10.8, t)) * (ws[0] + ws[1])
            if a_duck > 0.02:
                dx = int(round((0.15 + 0.42 * u) * W))
                dy = int(round((0.635 - 0.032 * u + 0.006 * math.sin(u * math.pi)) * H + math.sin(t * 4.5) * 0.6))

                # Crisp V-wake ripples
                for k in range(1, 7):
                    f = k / 6.0
                    wx = dx - int(f * 34)
                    wy1, wy2 = dy + 1 - int(f * 4), dy + 2 + int(f * 7)
                    a_w = (1.0 - f) * 0.58 * a_duck
                    if 1 <= wx < W - 2:
                        if 0 <= wy1 < H:
                            fg_rgb[wy1, wx - 1 : wx + 2] = (0.96, 0.98, 0.96)
                            fg_a[wy1, wx - 1 : wx + 2] = np.maximum(fg_a[wy1, wx - 1 : wx + 2], a_w)
                        if 0 <= wy2 < H:
                            fg_rgb[wy2, wx - 1 : wx + 2] = (0.94, 0.97, 0.96)
                            fg_a[wy2, wx - 1 : wx + 2] = np.maximum(fg_a[wy2, wx - 1 : wx + 2], a_w)

                # Soft flipped colorful reflection directly below duck
                rj = int(round(math.sin(t * 7.0) * 0.8))
                cv2.ellipse(fg_rgb, (dx + rj, dy + 4), (5, 2), 0, 0, 360, (0.36, 0.44, 0.44), -1, cv2.LINE_AA)
                cv2.ellipse(fg_a, (dx + rj, dy + 4), (5, 2), 0, 0, 360, 0.42 * a_duck, -1, cv2.LINE_AA)
                cv2.circle(fg_rgb, (dx + 5 + rj, dy + 5), 2, (0.14, 0.46, 0.34), -1, cv2.LINE_AA)
                cv2.circle(fg_a, (dx + 5 + rj, dy + 5), 2, 0.42 * a_duck, -1, cv2.LINE_AA)

                # Exact duck body silhouette (ZERO bounding box!)
                d_rgb = np.zeros((H, W, 3), dtype=np.float32)
                d_a = np.zeros((H, W), dtype=np.float32)
                cv2.ellipse(d_rgb, (dx, dy), (6, 3), 0, 0, 360, (0.78, 0.70, 0.60), -1, cv2.LINE_AA)
                cv2.ellipse(d_a, (dx, dy), (6, 3), 0, 0, 360, a_duck, -1, cv2.LINE_AA)
                cv2.ellipse(d_rgb, (dx + 3, dy + 1), (3, 2), 0, 0, 360, (0.60, 0.28, 0.16), -1, cv2.LINE_AA)
                cv2.ellipse(d_a, (dx + 3, dy + 1), (3, 2), 0, 0, 360, a_duck, -1, cv2.LINE_AA)
                cv2.ellipse(d_rgb, (dx - 4, dy), (2, 1), -15, 0, 360, (0.24, 0.22, 0.22), -1, cv2.LINE_AA)
                cv2.ellipse(d_a, (dx - 4, dy), (2, 1), -15, 0, 360, a_duck, -1, cv2.LINE_AA)
                cv2.line(d_rgb, (dx + 3, dy - 1), (dx + 5, dy - 1), (0.98, 0.98, 0.98), 1, cv2.LINE_AA)
                cv2.line(d_a, (dx + 3, dy - 1), (dx + 5, dy - 1), a_duck, 1, cv2.LINE_AA)
                cv2.circle(d_rgb, (dx + 5, dy - 3), 2, (0.08, 0.62, 0.38), -1, cv2.LINE_AA)
                cv2.circle(d_a, (dx + 5, dy - 3), 2, a_duck, -1, cv2.LINE_AA)
                cv2.line(d_rgb, (dx + 7, dy - 3), (dx + 9, dy - 2), (0.99, 0.82, 0.16), 1, cv2.LINE_AA)
                cv2.line(d_a, (dx + 7, dy - 3), (dx + 9, dy - 2), a_duck, 1, cv2.LINE_AA)

                fg_rgb = fg_rgb * (1.0 - d_a[:, :, None]) + d_rgb * d_a[:, :, None]
                fg_a = np.maximum(fg_a, d_a)

        # (b) Leaping silver fish & expanding perspective water rings
        for ev in self.fish_events:
            t0 = ev["t0"]
            x0, y0 = ev["x"] * W, ev["y"] * H
            for r_t0, x_off in [(t0, 0.0), (t0 + 0.52, ev["dir"] * ev["dx"])]:
                age = t - r_t0
                if 0.0 <= age <= 1.65:
                    rx = int(round(3.0 + age * 16.0))
                    ry = max(1, int(round(rx * 0.27)))
                    fade = ((1.0 - age / 1.65) ** 1.35) * 0.76
                    cv2.ellipse(fg_rgb, (int(round(x0 + x_off)), int(round(y0 + 1))), (rx, ry), 0, 0, 360, (0.98, 0.99, 1.0), 1, cv2.LINE_AA)
                    cv2.ellipse(fg_a, (int(round(x0 + x_off)), int(round(y0 + 1))), (rx, ry), 0, 0, 360, fade, 1, cv2.LINE_AA)
            dt_f = t - t0
            if 0.0 <= dt_f <= 0.52:
                uf = dt_f / 0.52
                fx, fy = x0 + ev["dir"] * ev["dx"] * uf, y0 - ev["h"] * 4.0 * uf * (1.0 - uf)
                ang = -math.degrees(math.atan2(4.0 * ev["h"] * (1.0 - 2.0 * uf), ev["dx"])) * ev["dir"]
                cv2.ellipse(fg_rgb, (int(round(fx)), int(round(fy))), (3, 1), ang, 0, 360, (0.96, 0.99, 1.0), -1, cv2.LINE_AA)
                cv2.ellipse(fg_a, (int(round(fx)), int(round(fy))), (3, 1), ang, 0, 360, 1.0, -1, cv2.LINE_AA)

        # (c) Rigid Single-Pivot Lantern + Taut Wire — Crimson-Gold Christmas paint washes PIXEL-BY-PIXEL down from roof to base!
        theta = 0.066 * math.sin(5.0 * tau - 0.35)
        c, s = math.cos(theta), math.sin(theta)
        hx, hy = hook_xy
        x0, y0, x1, y1 = self.l_roi
        rw, rh = x1 - x0, y1 - y0
        dx_h, dy_h = hx - self.hx, hy - self.hy

        def rot_pt(px, py):
            dx, dy = (px + dx_h) - hx, (py + dy_h) - hy
            return (int(round(hx + dx * c + dy * s)), int(round(hy - dx * s + dy * c)))

        p_hook = (int(round(hx)), int(round(hy)))
        p_ring = rot_pt(self.hx, y0 + 12.0)
        cv2.line(fg_rgb, p_hook, p_ring, (0.14, 0.14, 0.14), 1, cv2.LINE_AA)
        cv2.line(fg_a, p_hook, p_ring, 0.92, 1, cv2.LINE_AA)
        p_arch = rot_pt(self.hx, y0 + 18.0)
        cv2.ellipse(fg_rgb, p_arch, (6, 6), -math.degrees(theta), 180, 360, (0.16, 0.16, 0.15), 1, cv2.LINE_AA)
        cv2.ellipse(fg_a, p_arch, (6, 6), -math.degrees(theta), 180, 360, 0.95, 1, cv2.LINE_AA)

        # Warm-season lantern base (Spring/Summer/Autumn)
        warm_sum = max(ws[0] + ws[1] + ws[2], 1e-4)
        l_warm = (self.lanterns_rgb[0] * ws[0] + self.lanterns_rgb[1] * ws[1] + self.lanterns_rgb[2] * ws[2]) / warm_sum

        # Per-pixel Crimson-Gold wash down the lantern (xmas_p: 0.80 at roof -> 0.98 at base!) + golden wave-front shimmer!
        lyy, lxx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        l_s = 0.80 + (lyy / float(max(1, rh - 1))) * 0.18
        l_xmas = smoothstep_arr(l_s - 0.025, l_s + 0.025, xmas_p)
        l_front = 4.0 * l_xmas * (1.0 - l_xmas)  # bright golden sparkle right along the transformation wave!
        l_rgb = l_warm * (1.0 - l_xmas[:, :, None]) + self.lanterns_rgb[3] * l_xmas[:, :, None]
        l_rgb = np.clip(l_rgb + l_front[:, :, None] * np.array([[[0.55, 0.42, 0.12]]], np.float32), 0.0, 1.0)

        # Live organic flickering candle glow inside the glass
        candle_lvl = max(0.06 * ws[1] + 0.65 * ws[2], float(np.mean(l_xmas)))
        flicker = 0.45 * math.sin(13 * tau + 0.4) + 0.30 * math.sin(23 * tau + 1.9) + 0.25 * math.sin(37 * tau + 0.7)
        l_cx0, l_cy0 = (x0 + x1) * 0.5 + dx_h, (y0 + y1) * 0.5 + dy_h
        new_cx = hx + (l_cx0 - hx) * c + (l_cy0 - hy) * s
        new_cy = hy - (l_cx0 - hx) * s + (l_cy0 - hy) * c

        if candle_lvl > 0.08:
            c_glow = np.exp(-(((lxx - rw * 0.5) / 7.5) ** 2 + ((lyy - rh * 0.66) / 10.5) ** 2)) * self.lantern_a
            l_rgb = np.clip(
                l_rgb + c_glow[:, :, None] * (candle_lvl * (0.15 + 0.12 * flicker)) * np.array([[[1.0, 0.68, 0.14]]], np.float32),
                0.0, 1.0,
            )
            hd = np.hypot((self.xx - new_cx) / 19.0, (self.yy - (new_cy + 3.0)) / 21.0)
            fg_add += (np.exp(-hd * hd) * candle_lvl * (0.16 + 0.05 * flicker))[:, :, None] * np.array([[[1.0, 0.62, 0.14]]], np.float32)

            near_glow = (
                np.exp(-(((self.xx - new_cx) / 18.0) ** 2 + ((self.yn - 0.818) / 0.036) ** 2))
                * np.clip((self.yn - 0.762) / 0.028, 0.0, 1.0)
                * self.lake_mask
                * candle_lvl
                * (0.17 + 0.06 * flicker)
            )
            fg_add += near_glow[:, :, None] * np.array([[[1.0, 0.62, 0.14]]], np.float32)

        M = cv2.getRotationMatrix2D((rw * 0.5, rh * 0.5), math.degrees(theta), 1.0)
        rot_rgb = cv2.warpAffine(l_rgb, M, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        rot_a = cv2.warpAffine(self.lantern_a, M, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)

        ix, iy = int(round(new_cx - rw * 0.5)), int(round(new_cy - rh * 0.5))
        dx0, dy0 = max(0, ix), max(0, iy)
        dx1, dy1 = min(W, ix + rw), min(H, iy + rh)
        if dx1 > dx0 and dy1 > dy0:
            sx0, sy0 = dx0 - ix, dy0 - iy
            sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
            la = np.clip(rot_a[sy0:sy1, sx0:sx1], 0.0, 1.0)
            fg_rgb[dy0:dy1, dx0:dx1] = fg_rgb[dy0:dy1, dx0:dx1] * (1.0 - la[:, :, None]) + rot_rgb[sy0:sy1, sx0:sx1] * la[:, :, None]
            fg_a[dy0:dy1, dx0:dx1] = np.maximum(fg_a[dy0:dy1, dx0:dx1], la)

        return fg_rgb, fg_a, fg_add, theta

    # ── 6. DOT-MATRIX COMPOSITOR: LIVE WATER + PER-PIXEL ICE FREEZE FRONT + EXACT-ALPHA HERO OVERLAY! ──
    def render_dot_frame(self, bg_f32, fg_rgb_hi, fg_a_hi, fg_add_hi, t, ws, freeze_p, theta):
        tau = 2.0 * math.pi * t / DURATION

        # 1. Downsample clean background (WITHOUT duck or lantern!) -> 135x162 dot grid & tone-grade
        sat = 1.30 * ws[0] + 1.34 * ws[1] + 1.32 * ws[2] + 1.28 * ws[3]
        grid = bg_f32.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        grid = self._tone_grade_grid(grid, sat=sat)

        # 2. PER-PIXEL ORGANIC ICE CRYSTALLIZATION MAP on the 135x162 lake grid!
        #    Freezes dot-by-dot from cold shore/shady right inward -> sunlit center (ZERO ghostly fade!)
        dot_frozen = smoothstep_arr(self.dot_freeze_map - 0.045, self.dot_freeze_map + 0.045, freeze_p) * self.dot_lake_mask
        frost_front = 4.0 * dot_frozen * (1.0 - dot_frozen) * self.dot_lake_mask  # shimmering crystallization rim!
        dot_liq = (1.0 - dot_frozen) * self.dot_lake_mask

        # 3. 5:1 ANISOTROPIC HORIZONTAL WATER SWELLS strictly on LIQUID lake dots (dot_liq)!
        if np.any(dot_liq > 0.02):
            fh, fw = self.fbm_water.shape
            sx1 = int(round((t / DURATION) * fw * 4.0)) % fw
            sy1 = int(round(math.sin(4.0 * tau) * 2.0)) % fh
            sx2 = int(round(-(t / DURATION) * fw * 4.0)) % fw
            n_w1 = np.roll(np.roll(self.fbm_water, sx1, axis=1), sy1, axis=0)
            n_w2 = np.roll(self.fbm_water, sx2, axis=1)
            swell_lo = cv2.resize(0.62 * n_w1 + 0.38 * n_w2, (COLS, ROWS), interpolation=cv2.INTER_LINEAR)
            patch_delta = (swell_lo - 0.50) * 2.2 * dot_liq
            teal_shift = np.stack([patch_delta * 0.07, patch_delta * 0.17, patch_delta * 0.15], axis=2)
            grid = np.clip(grid + teal_shift, 0.0, 1.0)

        # 4. CRISP BROKEN PURE-WHITE 5:1 SUN-GLARE WAVE CRESTS on liquid lake (high contrast, ZERO white smudge!)
        sh, sw = self.fbm_sun_a.shape
        ux1 = int(round((t / DURATION) * sw * 4.0)) % sw
        uy1 = int(round(math.sin(4.0 * tau + 0.5) * 3.0)) % sh
        ux2 = int(round(-(t / DURATION) * sw * 8.0)) % sw
        uy2 = int(round(math.cos(6.0 * tau + 1.1) * 3.0)) % sh
        sa = np.roll(np.roll(self.fbm_sun_a, ux1, axis=1), uy1, axis=0)
        sb = np.roll(np.roll(self.fbm_sun_b, ux2, axis=1), uy2, axis=0)
        sa_g = cv2.resize(sa, (COLS, ROWS), interpolation=cv2.INTER_LINEAR)
        sb_g = cv2.resize(sb, (COLS, ROWS), interpolation=cv2.INTER_LINEAR)
        org_noise = 0.52 * sa_g + 0.48 * sb_g
        # High-frequency ripple-crest breakup so turquoise troughs ALWAYS slice cleanly between pure-white islands!
        crest_break = np.clip((sb_g - 0.36) / 0.42, 0.0, 1.0)

        near_d = np.clip((self.dot_yn - self.y_hor) / 0.36, 0.0, 1.0)
        sun_cx_d = 0.145 + 0.025 * near_d
        pillar_env = np.exp(-(((self.dot_xn - sun_cx_d) / (0.092 + 0.100 * near_d)) ** 2))
        pillar_core = np.exp(-(((self.dot_xn - sun_cx_d) / (0.068 + 0.082 * near_d)) ** 2))

        sun_pool_amp = 0.85 * ws[0] + 1.15 * ws[1] + 0.88 * ws[2] + 0.28 * ws[3]
        # Tier A: Soft shimmering silver-white wave halos (preserves turquoise water troughs between crests!)
        pool_outer = np.clip((org_noise * (0.28 + 1.05 * pillar_env) - 0.55) / 0.24, 0.0, 1.0) ** 1.15
        # Tier B: Broken, crisp PURE-WHITE specular wave-crest islands (multiplied by crest_break -> never a solid blob!)
        pool_core = np.clip((org_noise * (0.20 + 1.18 * pillar_core) * (0.44 + 0.72 * crest_break) - 0.585) / 0.18, 0.0, 1.0) ** 0.88

        pool_mask = np.clip(pool_outer * dot_liq * sun_pool_amp, 0.0, 1.0)
        core_mask = np.clip(pool_core * dot_liq * sun_pool_amp, 0.0, 1.0)

        pool_col = (
            np.array([[[0.96, 1.00, 1.00]]], np.float32) * ws[0]
            + np.array([[[1.00, 1.00, 0.98]]], np.float32) * ws[1]
            + np.array([[[1.00, 0.95, 0.82]]], np.float32) * ws[2]
            + np.array([[[0.96, 0.99, 1.00]]], np.float32) * ws[3]
        )
        pure_white = np.array([[[1.00, 1.00, 1.00]]], np.float32)
        grid = np.clip(grid * (1.0 - pool_mask[:, :, None] * 0.56) + pool_col * (pool_mask[:, :, None] * 0.56), 0.0, 1.0)
        grid = np.clip(grid * (1.0 - core_mask[:, :, None]) + pure_white * core_mask[:, :, None], 0.0, 1.0)

        # Track crisp specular bloom energy strictly on peak white wave-crests & 1x1 diamond sparkles!
        water_glint_energy = np.zeros((ROWS, COLS, 3), dtype=np.float32)
        water_glint_energy += core_mask[:, :, None] * pure_white * (0.58 * ws[0] + 0.76 * ws[1] + 0.62 * ws[2])

        # 5. SWITCH FROZEN LAKE DOTS PIXEL-BY-PIXEL TO CRISP GLACIER ICE + SPARKLING FROST FRONT!
        if freeze_p > 0.005:
            df3 = dot_frozen[:, :, None]
            # Crisp icy sun sheen on frozen glacier ice along the winter sun path
            ice_sheen = np.clip((org_noise * (0.25 + 1.05 * pillar_core) - 0.56) / 0.22, 0.0, 1.0) * dot_frozen
            ice_cur = np.clip(self.dot_ice_rgb * (1.0 - ice_sheen[:, :, None] * 0.72) + pure_white * (ice_sheen[:, :, None] * 0.72), 0.0, 1.0)
            grid = grid * (1.0 - df3) + ice_cur * df3
            water_glint_energy += ice_sheen[:, :, None] * pure_white * 0.45
            # Crisp crystalline ice-formation glints strictly along the moving freezing/thawing wave front!
            grid = np.clip(grid + frost_front[:, :, None] * np.array([[[0.46, 0.52, 0.58]]], np.float32), 0.0, 1.0)
            water_glint_energy += frost_front[:, :, None] * np.array([[[0.55, 0.68, 0.80]]], np.float32)

        # 6. RESTRAINED RANDOMIZED 1x1 PURE-WHITE DIAMOND SPARKLES (concentrated along sun path, calm clean lake elsewhere!)
        sparkle_cnt = int(np.sum(core_mask > 0.30)) + 24
        glint_scale = 0.92 * ws[0] + 1.12 * ws[1] + 0.56 * ws[2] + 0.16 * ws[3]
        for g in self.dot_glints:
            total_ph = (t / DURATION) * g["cycles"] + g["phase"]
            cyc_idx = int(math.floor(total_ph)) % g["cycles"]
            ph = total_ph - math.floor(total_ph)
            flash = math.exp(-(((ph - 0.5) / g["width"]) ** 2)) * g["amp"] * glint_scale
            if flash < 0.24:
                continue
            r, c = g["coords"][cyc_idx]
            if not self.dot_lake_mask[r, c]:
                continue
            sparkle_cnt += 1
            if g["tight"]:
                col_dot = (
                    np.array([1.00, 1.00, 1.00], np.float32) * (ws[0] + ws[1] + ws[3])
                    + np.array([1.00, 0.98, 0.92], np.float32) * ws[2]
                )
            elif g["in_sun"]:
                col_dot = (
                    np.array([1.00, 1.00, 0.99], np.float32) * (ws[0] + ws[1] + ws[3])
                    + np.array([1.00, 0.95, 0.82], np.float32) * ws[2]
                )
            else:
                col_dot = np.array([0.97, 1.00, 1.00], np.float32)
            w_f = min(1.0, flash * 1.25)
            grid[r, c] = grid[r, c] * (1.0 - w_f) + col_dot * w_f
            # Feed peak 1x1 sun-path sparkles directly into crisp white star-glint halation!
            if w_f > 0.50 and g["in_sun"]:
                boost = (1.15 if g["tight"] else 0.72) * w_f
                water_glint_energy[r, c] = np.maximum(water_glint_energy[r, c], col_dot * boost)

        # 7. COMPOSITE EXACT-SILHOUETTE DUCK, FISH & RIGID LANTERN OVER FINISHED LIVE WATER (ZERO RECTANGULAR BOXES!)
        fg_add_dot = fg_add_hi.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        grid = np.clip(grid + fg_add_dot, 0.0, 1.0)

        # Premultiplied 2x2 downsample of hero foreground layer -> razor-clean exact curved edge blending!
        fg_pre = fg_rgb_hi * fg_a_hi[:, :, None]
        fg_pre_dot = fg_pre.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        fg_a_dot = fg_a_hi.reshape(ROWS, 2, COLS, 2).mean(axis=(1, 3))
        # Un-premultiply cleanly where alpha > 0.02 and apply matching contrast/saturation to hero colors!
        fg_rgb_dot = np.where(fg_a_dot[:, :, None] > 0.02, fg_pre_dot / np.maximum(fg_a_dot[:, :, None], 1e-4), 0.0)
        fg_rgb_dot = np.clip((np.power(np.clip(fg_rgb_dot, 0.0, 1.0), 1.04) - 0.45) * 1.09 + 0.46, 0.0, 1.0)
        f_luma = 0.299 * fg_rgb_dot[:, :, 0:1] + 0.587 * fg_rgb_dot[:, :, 1:2] + 0.114 * fg_rgb_dot[:, :, 2:3]
        fg_rgb_dot = np.clip(f_luma + (fg_rgb_dot - f_luma) * sat, 0.0, 1.0)

        fa3 = np.clip(fg_a_dot, 0.0, 1.0)[:, :, None]
        grid = np.clip(grid * (1.0 - fa3) + fg_rgb_dot * fa3, 0.0, 1.0)
        # Occlude lake glint bloom cleanly behind the exact silhouette of the duck & lantern!
        water_glint_energy *= (1.0 - fa3)

        # 7b. FOREGROUND SEASONAL WEATHER ON DOT GRID (Spring petals, Autumn falling leaves, Winter snow — NEVER erased by ice!)
        self.apply_foreground_weather_dots(grid, t, ws)

        # 8. Paint exact 135x162 touching solid circular dots + velvety 24% gap halation!
        up = np.repeat(np.repeat(grid, PIXEL_SIZE, axis=0), PIXEL_SIZE, axis=1)
        soft_bleed = cv2.resize(cv2.GaussianBlur(grid, (0, 0), sigmaX=0.85), (OUT_W, ART_H), interpolation=cv2.INTER_LINEAR)
        gap_bg = soft_bleed * 0.24 + np.array([[[0.010, 0.014, 0.020]]], dtype=np.float32)
        dots = gap_bg * (1.0 - self.dot_alpha_tiled) + up * self.dot_alpha_tiled

        g_luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
        bright_mask = np.clip((g_luma - 0.78) / 0.22, 0.0, 1.0) ** 1.45
        br_up = cv2.resize(grid * bright_mask, (OUT_W // 2, ART_H // 2), interpolation=cv2.INTER_LINEAR)
        b1 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=3.0)
        b2 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=9.5)
        b3 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=20.0)
        bloom = cv2.resize(0.45 * b1 + 0.34 * b2 + 0.21 * b3, (OUT_W, ART_H), interpolation=cv2.INTER_LINEAR)

        # Dedicated crisp pure-white specular twinkle bloom strictly from sunlit wave crests & 1x1 diamond sparkles!
        wg_up = cv2.resize(water_glint_energy, (OUT_W // 2, ART_H // 2), interpolation=cv2.INTER_LINEAR)
        wg_tight = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=1.6)
        wg_wide = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=5.5)
        glint_bloom = cv2.resize(0.68 * wg_tight + 0.32 * wg_wide, (OUT_W, ART_H), interpolation=cv2.INTER_LINEAR)

        out = (dots + bloom * 0.34 + glint_bloom * 0.44) * self.bot_fade
        out = out / (1.0 + 0.08 * np.maximum(out - 0.96, 0.0))
        art_u8 = np.clip(out * 255.0, 0, 255).astype(np.uint8)

        frame = np.zeros((OUT_H, OUT_W, 3), dtype=np.uint8)
        frame[:ART_H] = art_u8
        frame[ART_H:CODE_Y] = (16, 17, 20)
        frame[ART_H : ART_H + 2] = (44, 46, 54)
        frame[CODE_Y - 1 : CODE_Y] = (28, 30, 36)

        scroll_y = int(round((t / DURATION) * self.code_loop_h)) % self.code_loop_h
        code_slice = self.code_strip[scroll_y : scroll_y + CODE_H]
        bg_c = np.array([[[9.0, 10.0, 12.0]]], dtype=np.float32)
        frame[CODE_Y:] = np.clip(bg_c * (1.0 - self.code_fade_mask) + code_slice * self.code_fade_mask, 0, 255).astype(np.uint8)

        pil = Image.fromarray(frame)
        draw = ImageDraw.Draw(pil)
        draw.text((28, ART_H + 11), "four_seasons_xmas.js", font=self.font_bar, fill=(230, 224, 214))
        status_txt = "running · 30 fps"
        sw = draw.textlength(status_txt, font=self.font_bar)
        dot_x = OUT_W - 28 - sw - 20
        s_idx = int(np.argmax(ws))
        dot_cols = [(142, 222, 168), (248, 208, 96), (242, 154, 78), (232, 82, 82)]
        draw.ellipse((dot_x, ART_H + 18, dot_x + 9, ART_H + 27), fill=dot_cols[s_idx])
        draw.text((OUT_W - 28 - sw, ART_H + 11), status_txt, font=self.font_bar, fill=(192, 194, 200))

        def shadow_text(xy, txt, font, fill):
            x, y = xy
            draw.text((x + 2, y + 2), txt, font=font, fill=(10, 10, 12))
            draw.text((x, y), txt, font=font, fill=fill)

        t_str = f"t {t:05.2f}s"
        tw = draw.textlength(t_str, font=self.font_hud)
        tx = OUT_W - 26 - tw
        draw.ellipse((tx - 18, 31, tx - 10, 39), fill=(244, 238, 226))
        shadow_text((tx, 23), t_str, self.font_hud, (242, 238, 228))

        s_names = ["spring", "summer", "autumn", "winter"]
        s_tags = ["blossoms · duck", "golden sun · glints", "falling leaves", "frozen ice · xmas"]
        deg = math.degrees(theta)
        shadow_text((26, ART_H - 68), f"four.seasons · {s_tags[s_idx]}", self.font_tag, (244, 236, 220))
        shadow_text((26, ART_H - 36), f"{s_names[s_idx]:<7} sparkles {sparkle_cnt:3d}   lantern {deg:+5.1f}°", self.font_hud, (234, 228, 218))
        return np.array(pil, dtype=np.uint8)

    def render_frame(self, i):
        t = i / float(FPS)
        ws = season_weights(t)
        freeze_p = eval_freeze_progress(t)
        snow_p = eval_snow_progress(t)
        xmas_p = eval_xmas_wave_progress(t)

        # 1. Background + liquid seasonal lake + per-pixel snow bank + climbing ribbon on solid trunk
        canvas = self.build_background_canvas(t, ws, snow_p, xmas_p)
        # 2. 4 gnarly wooden birch boughs + 50 swaying fronds + progressive bough ribbon spiral!
        hook_xy = self.draw_seasonal_birch_tree(canvas, t, ws, xmas_p)
        # 3. 106 per-blade seasonal swaying lakeside grass & Spring wildflowers
        self.draw_seasonal_shore_grass(canvas, t, ws, snow_p)
        # 4. Exact-silhouette hero foreground buffer (duck, fish & rigid lantern — ZERO rectangular cutouts!)
        fg_rgb, fg_a, fg_add, theta = self.build_hero_fg_layer(t, ws, xmas_p, hook_xy)

        return self.render_dot_frame(canvas, fg_rgb, fg_a, fg_add, t, ws, freeze_p, theta)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--keyframes", action="store_true")
    parser.add_argument("--out", default="/Users/baosmacbook/christmas-loops/exports/four_seasons_christmas_loop.mp4")
    parser.add_argument("--audio", default=None)
    args = parser.parse_args()

    t0 = time.time()
    engine = FourSeasonsPerPixelEngine()

    if args.keyframes:
        # Inspect all 4 peak seasons to verify blazing pure-white sun reflections & diamond lake sparkles:
        # 03.00s (Spring), 09.00s (Summer peak glare), 15.00s (Autumn sunset glare), 21.00s (Winter ice sheen)
        times = [3.00, 9.00, 15.00, 21.00]
        imgs = []
        for ts in times:
            idx = min(N_FRAMES - 1, int(round(ts * FPS)))
            fr = engine.render_frame(idx)
            imgs.append(cv2.resize(fr[:ART_H], (540, 648), interpolation=cv2.INTER_AREA))
        sheet = np.vstack([np.hstack([imgs[0], imgs[1]]), np.hstack([imgs[2], imgs[3]])])
        out_p = "/Users/baosmacbook/christmas-loops/stills/v2_transition_qc.png"
        Image.fromarray(sheet).save(out_p)
        print(f"Saved {out_p} in {time.time() - t0:.2f}s")
        return

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{OUT_W}x{OUT_H}", "-r", str(FPS),
        "-i", "-",
    ]
    if args.audio and os.path.exists(args.audio):
        cmd += ["-i", args.audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += [
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        args.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(N_FRAMES):
        fr = engine.render_frame(i)
        proc.stdin.write(fr.tobytes())
        if (i + 1) % 90 == 0 or i == N_FRAMES - 1:
            print(f"Rendered {i + 1}/{N_FRAMES} frames ({time.time() - t0:.1f}s)", flush=True)
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed ({rc}):\n{err}")
    print(f"Done! Exported {args.out} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
