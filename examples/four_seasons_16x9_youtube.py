"""
render_4seasons_youtube_16x9.py — 24.0s Seamless 30fps Full-Bleed 16:9 YouTube Edition (1920x1080).
100% FULL-SCREEN DOT-MATRIX ART (NO code panel, NO status bar, NO HUD text!).

Architecture:
  - Exact 1:1 circular touching dot-matrix: 240 x 135 dots (pixelSize = 8, radius = 4.0px -> 1920 x 1080 exact!).
  - ZERO aspect-ratio stretching: original 540x648 hero tree/lantern plates map at exact 5/12 scale (225x270)
    to the right third of the 480x270 (2x) canvas, while the panoramic lakeside (sky, blazing sun, distant
    forest shoreline, wide shimmering lake/glacier ice, foreground pebble bank, grass & wildflowers) extends
    seamlessly across the full 16:9 widescreen frame!
  - Preserves ALL approved v2+ visual upgrades:
      * 0% cv2.remap / zero jelly warping
      * Exact-alpha hero compositing (ZERO rectangular boxes around duck, fish, or swinging lantern)
      * True per-pixel seasonal transitions across ALL 4 seasons (sunlight/breeze waves, lake ice freeze/thaw
        crystallization front, patch-by-patch shore snow, climbing Christmas ribbon + crimson lantern wash)
      * Blazing broken pure-white sun reflection wave crests + restrained 150 diamond sparkles
      * Foreground dot-grid weather (Spring petals, Autumn tumbling leaves, Winter 3-layer snowflakes + spindrift)
"""

import argparse
import json
import math
import os
import subprocess
import time

import cv2
import numpy as np
from PIL import Image

OUT_W, OUT_H = 1920, 1080
PIXEL_SIZE = 8
RADIUS = PIXEL_SIZE / 2.0
COLS, ROWS = 240, 135      # 240*8 = 1920, 135*8 = 1080 exact!
W, H = COLS * 2, ROWS * 2  # 480 x 270 exact 2x working canvas

# Exact 1:1 scale mapping of 540x648 original plates -> 225x270 anchored on the right of 480x270
PLATE_SCALE = H / 648.0    # exact 5/12 = 0.4166667
PLATE_W = int(round(540 * PLATE_SCALE))  # 225 px exact!
OFFSET_X = W - PLATE_W                   # 255 px panoramic left extension!

FPS = 30
DURATION = 24.0
N_FRAMES = int(round(DURATION * FPS))    # 720 frames

LAYERS_DIR = "/Users/baosmacbook/christmas-loops/seasons_layers"


def smoothstep(e0, e1, x):
    u = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return u * u * (3.0 - 2.0 * u)


def smoothstep_arr(e0, e1, x):
    u = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def season_weights(t):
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
    if 0.6 <= t <= 17.0:
        return 0.0
    if 17.0 < t < 19.5:
        return smoothstep(17.0, 19.5, t)
    if 19.5 <= t <= 22.3:
        return 1.0
    u = (t - 22.3) / 2.3 if t > 22.3 else (t + 1.7) / 2.3
    return 1.0 - smoothstep(0.0, 1.0, u)


def eval_snow_progress(t):
    if 0.7 <= t <= 17.2:
        return 0.0
    if 17.2 < t < 19.6:
        return smoothstep(17.2, 19.6, t)
    if 19.6 <= t <= 22.4:
        return 1.0
    u = (t - 22.4) / 2.3 if t > 22.4 else (t + 1.6) / 2.3
    return 1.0 - smoothstep(0.0, 1.0, u)


def eval_xmas_wave_progress(t):
    if t < 17.3 or t >= 23.95:
        return 0.0
    if t < 19.4:
        return smoothstep(17.3, 19.4, t)
    if t <= 22.5:
        return 1.0
    return 1.0 - smoothstep(22.5, 23.95, t)


class FourSeasonsYouTube16x9Engine:
    def __init__(self):
        with open(os.path.join(LAYERS_DIR, "seasons_meta.json")) as f:
            self.meta = json.load(f)

        rng = np.random.default_rng(20261225)
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.xn = self.xx / float(W)
        self.yn = self.yy / float(H)
        self.y_hor = 0.486
        self.sun_x = 0.195
        self.sun_y = 0.225

        # Gentle organic panoramic shoreline curve across all 480px (matches right-plate bank seamlessly!)
        self.shore_y_2d = (
            0.848
            + 0.011 * np.sin(self.xn * 12.5 + 0.3)
            + 0.008 * np.cos(self.xn * 6.2 - 0.8)
            - 0.068 * np.clip((self.xn - 0.83) / 0.12, 0.0, 1.0)
        )

        # Load & seamlessly extend all 4 seasonal plates to 480x270 (1:1 aspect ratio, ZERO stretching!)
        self.bgs_orig = []
        for k in ("spring", "summer", "autumn", "winter"):
            hi = np.array(Image.open(os.path.join(LAYERS_DIR, f"bg_{k}.png")).convert("RGB"), dtype=np.float32) / 255.0
            plate = cv2.resize(hi, (PLATE_W, H), interpolation=cv2.INTER_AREA)
            self.bgs_orig.append(self._extend_plate_panorama(plate, rng, is_winter=(k == "winter")))

        # Exact 1:1 scaled lantern RGBA sprites anchored at the exact right-plate coordinates!
        lx0_o, ly0_o, lx1_o, ly1_o = self.meta["lantern_roi"]
        x0 = OFFSET_X + int(round(lx0_o * PLATE_SCALE))
        y0 = int(round(ly0_o * PLATE_SCALE))
        rw = int(round((lx1_o - lx0_o) * PLATE_SCALE))
        rh = int(round((ly1_o - ly0_o) * PLATE_SCALE))
        self.l_roi = (x0, y0, x0 + rw, y0 + rh)
        self.lanterns_rgb = []
        self.lantern_a = None
        for k in ("spring", "summer", "autumn", "winter"):
            rgba_hi = np.array(Image.open(os.path.join(LAYERS_DIR, f"lantern_{k}.png")).convert("RGBA"), dtype=np.float32) / 255.0
            rgba = cv2.resize(rgba_hi, (rw, rh), interpolation=cv2.INTER_AREA)
            self.lanterns_rgb.append(rgba[:, :, :3])
            if self.lantern_a is None:
                self.lantern_a = rgba[:, :, 3]

        self.hx = OFFSET_X + self.meta["hook_xy"][0] * PLATE_SCALE
        self.hy = self.meta["hook_xy"][1] * PLATE_SCALE

        # ── 1. CLEAN ZERO-BLEED 16:9 ANCHORS + WIDE LAKE BASES + PER-PIXEL MAPS ──
        (
            self.anchors,
            self.lake_bases,
            self.lake_mask,
            self.trunk_fg_a,
            self.trunk_rgbs,
            self.sun_rays_full,
        ) = self._build_seasonal_anchors(rng)

        self.snow_thresh_hi = self._build_snow_threshold_map(rng)
        self.dot_sun_wave_hi, self.dot_cold_wave_hi = self._build_directional_wave_maps(rng)
        self.trunk_rib_s_hi = np.clip((0.86 - self.yn) / (0.86 - 0.26), 0.0, 1.0) * 0.56

        # ── 2. WIDESCREEN BIRCH BOUGHS + 74 SWAYING FRONDS ───────────────────────
        self.fronds = self._build_birch_fronds(rng)

        # ── 3. FULL-WIDTH SHORE GRASS (180 BLADES), WILDFLOWERS & AUTUMN LEAVES ──
        self.grass_blades = self._build_lakeside_grass(rng)
        self.shore_flowers = self._build_shore_flowers(rng)
        self.shore_fallen_leaves = self._build_shore_fallen_leaves(rng)
        self.floating_autumn_leaves = self._build_floating_autumn_leaves(rng)

        # ── 4. WIDE WEATHER PARTICLES & LAKESIDE LIFE ────────────────────────────
        self.petals = self._build_petals(rng)
        self.falling_leaves = self._build_falling_leaves(rng)
        self.snowflakes = self._build_snowflakes(rng)
        self.spindrift = self._build_spindrift(rng)
        self.shore_laps = self._build_shore_laps(rng)
        self.fish_events = [
            {"t0": 2.30, "x": 0.52, "y": 0.580, "dir": 1.0, "h": 10.5, "dx": 14.0},
            {"t0": 5.05, "x": 0.36, "y": 0.620, "dir": -1.0, "h": 9.5, "dx": 12.0},
            {"t0": 8.60, "x": 0.54, "y": 0.585, "dir": 1.0, "h": 11.0, "dx": 14.5},
        ]

        # ── 5. 240x135 DOT-GRID WATER FBM, PER-PIXEL ICE MAP & RESTRAINED GLINTS ─
        dot_lake_2d = cv2.resize(self.lake_mask * (1.0 - self.trunk_fg_a), (COLS, ROWS), interpolation=cv2.INTER_AREA)
        self.dot_lake_mask = dot_lake_2d > 0.48
        self.dot_rr, self.dot_cc = np.mgrid[0:ROWS, 0:COLS].astype(np.float32)
        self.dot_xn = self.dot_cc / float(COLS)
        self.dot_yn = self.dot_rr / float(ROWS)

        self.dot_ice_rgb = self.lake_bases[3].reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        self.dot_ice_rgb = self._tone_grade_grid(self.dot_ice_rgb, sat=1.28)
        self.dot_freeze_map = self._build_dot_freeze_map(rng)

        self.fbm_water = self._make_aniso_fbm(128, 256, rng, aniso_x=4.8, power=1.55, max_f=0.28)
        self.fbm_sun_a = self._make_aniso_fbm(128, 256, rng, aniso_x=5.6, power=1.22, max_f=0.38)
        self.fbm_sun_b = self._make_aniso_fbm(128, 256, rng, aniso_x=4.8, power=0.95, max_f=0.45)
        self.dot_glints = self._build_dot_grid_glints(rng)

        # Exact touching solid circular dot mask for full 1920x1080!
        self.dot_alpha_tiled = self._make_tiled_circle_alpha()

    def _extend_plate_panorama(self, plate, rng, is_winter=False):
        """Seamlessly extend 225x270 plate leftwards to 480x270 with ZERO mirror symmetry or duplicate sunspots."""
        full = np.zeros((H, W, 3), dtype=np.float32)
        full[:, OFFSET_X:] = plate

        # Sample clean evenly-lit mid-strip from original plate (x_plate = 52..154, avoiding left sunspot & right trunk!)
        s0, s1 = 52, 154
        strip = plate[:, s0:s1]  # width 102px
        sw = s1 - s0

        # Tile cleanly with randomized vertical/horizontal micro-shifts & smooth 24px overlaps (ZERO mirror islands!)
        ext = np.zeros((H, OFFSET_X + 36, 3), dtype=np.float32)
        # Fill left-to-right using clean overlapping non-mirrored patches shifted by different offsets
        ov = 26
        cur_x = 0
        patch_idx = 0
        while cur_x < OFFSET_X + 20:
            # Vary crop phase subtly per tile so pebbles/bank never repeat visibly
            shift = (patch_idx * 37) % sw
            tile = np.roll(strip, shift, axis=1)
            # Softly blend the roll seam inside tile if needed
            w_t = min(sw, ext.shape[1] - cur_x)
            if cur_x == 0:
                ext[:, :w_t] = tile[:, :w_t]
            else:
                ov_c = min(ov, w_t)
                u = np.linspace(0.0, 1.0, ov_c, dtype=np.float32)
                w_b = 0.5 * (1.0 - np.cos(math.pi * u))
                ext[:, cur_x : cur_x + ov_c] = (
                    ext[:, cur_x : cur_x + ov_c] * (1.0 - w_b[None, :, None])
                    + tile[:, :ov_c] * w_b[None, :, None]
                )
                if w_t > ov_c:
                    ext[:, cur_x + ov_c : cur_x + w_t] = tile[:, ov_c:w_t]
            cur_x += (sw - ov)
            patch_idx += 1

        # Smoothly feather the extension into the original right plate across [OFFSET_X - 6 .. OFFSET_X + 34]
        join_w = 36
        uj = np.linspace(0.0, 1.0, join_w, dtype=np.float32)
        wj = 0.5 * (1.0 - np.cos(math.pi * uj))
        full[:, :OFFSET_X] = ext[:, :OFFSET_X]
        full[:, OFFSET_X : OFFSET_X + join_w] = (
            ext[:, OFFSET_X : OFFSET_X + join_w] * (1.0 - wj[None, :, None])
            + plate[:, :join_w] * wj[None, :, None]
        )

        # Remove the old left-edge shore sun-glare spot near x=OFFSET_X (was left edge of original vertical plate!)
        # by softly blending the pebble shoreline zone around OFFSET_X with evenly-lit shore pebbles
        shore_zone = np.clip((self.yn - 0.82) / 0.04, 0.0, 1.0)
        old_spot = np.exp(-(((self.xx - (OFFSET_X + 22.0)) / 32.0) ** 2)) * shore_zone
        full = full * (1.0 - old_spot[:, :, None] * 0.72) + ext[:, :W] * (old_spot[:, :, None] * 0.72) if ext.shape[1] >= W else full
        if ext.shape[1] < W:
            # Use clean shore patch directly from ext[:, 60:160]
            clean_patch = cv2.resize(ext[:, 60:160], (W, H), interpolation=cv2.INTER_LINEAR)
            full = full * (1.0 - old_spot[:, :, None] * 0.65) + clean_patch * (old_spot[:, :, None] * 0.65)

        # Subtle organic FBM tonal variation across the extended left panorama
        var_fbm = self._make_aniso_fbm(H, W, rng, aniso_x=2.4, power=1.5, max_f=0.22)
        left_fade = np.clip((OFFSET_X + 35 - self.xx) / 55.0, 0.0, 1.0)
        tone_shift = (var_fbm - 0.5) * (0.06 if not is_winter else 0.04) * left_fade
        full = np.clip(full + tone_shift[:, :, None], 0.0, 1.0)
        return full

    def _shore_y_at(self, xn):
        return (
            0.848
            + 0.011 * math.sin(xn * 12.5 + 0.3)
            + 0.008 * math.cos(xn * 6.2 - 0.8)
            - 0.068 * max(0.0, min(1.0, (xn - 0.83) / 0.12))
        )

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
        """Physical lake crystallization order [0..1]: freezes FIRST at cold shore & shady right -> LAST in sunlit left-center!"""
        d_sun_pool = np.hypot((self.dot_xn - 0.28) * 1.10, (self.dot_yn - 0.65) * 2.25)
        base_order = np.clip(1.0 - d_sun_pool * 1.10, 0.0, 1.0)
        fbm_ice = cv2.resize(self._make_aniso_fbm(64, 128, rng, aniso_x=2.4, power=1.4, max_f=0.35), (COLS, ROWS))
        grain = rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32)
        raw = base_order * 0.64 + fbm_ice * 0.28 + grain * 0.08
        vals = raw[self.dot_lake_mask]
        lo, hi = float(np.percentile(vals, 2)), float(np.percentile(vals, 98))
        return np.clip((raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.90 + 0.05

    def _build_snow_threshold_map(self, rng):
        fbm_s = self._make_aniso_fbm(H, W, rng, aniso_x=2.0, power=1.45, max_f=0.30)
        fbm_dot = cv2.resize(cv2.resize(fbm_s, (COLS, ROWS), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_NEAREST)
        grain_dot = cv2.resize(rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
        raw = 0.56 * fbm_dot + 0.26 * (1.0 - self.xn) + 0.18 * grain_dot
        return np.clip((raw - 0.15) / 0.72, 0.05, 0.94)

    def _build_directional_wave_maps(self, rng):
        fbm_w = self._make_aniso_fbm(H, W, rng, aniso_x=1.8, power=1.45, max_f=0.28)
        fbm_dot = cv2.resize(cv2.resize(fbm_w, (COLS, ROWS), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_NEAREST)
        grain_dot = cv2.resize(rng.uniform(0.0, 1.0, (ROWS, COLS)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
        d_sun = np.hypot((self.xn - self.sun_x) * 0.95, (self.yn - self.sun_y) * 0.72)
        d_sun_n = np.clip(d_sun / 0.95, 0.0, 1.0)
        sun_raw = 0.58 * d_sun_n + 0.28 * fbm_dot + 0.14 * grain_dot
        lo, hi = float(np.percentile(sun_raw, 2)), float(np.percentile(sun_raw, 98))
        sun_wave = np.clip((sun_raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.88 + 0.06
        return sun_wave.astype(np.float32), (1.0 - sun_wave).astype(np.float32)

    def _tone_grade_grid(self, grid, sat=1.30):
        blur_g = cv2.GaussianBlur(grid, (0, 0), sigmaX=1.0, sigmaY=1.0)
        grid = np.clip(grid + (grid - blur_g) * 0.28, 0.0, 1.0)
        grid = np.power(np.clip(grid, 0.0, 1.0), 1.04)
        grid = np.clip((grid - 0.45) * 1.09 + 0.46, 0.0, 1.0)
        luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
        return np.clip(luma + (grid - luma) * sat, 0.0, 1.0)

    def _build_seasonal_anchors(self, rng):
        # Exact geometric solid birch trunk polygon mapped cleanly to right edge of 480x270!
        trunk_left_px = OFFSET_X + PLATE_W * np.where(
            self.yn < 0.46,
            0.842 + 0.038 * np.clip(self.yn / 0.46, 0.0, 1.0),
            0.880 + 0.076 * np.clip((self.yn - 0.46) / 0.34, 0.0, 1.0),
        )
        trunk_left_x = trunk_left_px / float(W)
        trunk_fg_a = np.clip((self.xn - trunk_left_x) / 0.008, 0.0, 1.0)
        trunk_fg_a = cv2.GaussianBlur(trunk_fg_a.astype(np.float32), (0, 0), 0.55)
        solid_trunk = np.clip((self.xn - (trunk_left_x - 0.010)) / 0.016, 0.0, 1.0)

        shore_y = self.shore_y_2d
        lake_mask = (
            np.clip((self.yn - 0.486) / 0.008, 0.0, 1.0)
            * np.clip((shore_y - self.yn) / 0.016, 0.0, 1.0)
            * (1.0 - trunk_fg_a)
        )

        # Clean any stray far-right blue edge sliver on all 4 trunk textures
        trunk_rgbs = []
        for bg_o in self.bgs_orig:
            tr = bg_o.copy()
            b_excess = tr[:, :, 2] - tr[:, :, 0]
            blue_sliver = (self.xn > 0.972) & (self.yn > 0.42) & (self.yn < 0.66) & (b_excess > 0.04)
            tr[blue_sliver] = np.roll(tr, 10, axis=1)[blue_sliver]
            trunk_rgbs.append(tr)

        sun_cx_sky, sun_cy_sky = self.sun_x, self.sun_y
        # True circular distance in 16:9 pixels (aspect ratio W/H = 1.778!)
        sun_d = np.hypot((self.xn - sun_cx_sky) * (W / float(H)), (self.yn - sun_cy_sky))
        u_y = np.clip(self.yn / 0.45, 0.0, 1.0)[:, :, None]
        u_x = np.clip(self.xn, 0.0, 1.0)[:, :, None]
        ang_s = np.arctan2(self.yn - sun_cy_sky, (self.xn - sun_cx_sky) * (W / float(H)))
        rays = ((0.5 + 0.5 * np.sin(ang_s * 12.0 + 0.5)) ** 2.4) * np.exp(-sun_d * 1.9) * np.clip((self.yn - 0.16) / 0.12, 0.0, 1.0)
        sun_rays_full = rays * np.clip((0.68 - self.yn) / 0.20, 0.0, 1.0)

        sky_specs = [
            (
                np.array([[[0.46, 0.74, 0.94]]], np.float32), np.array([[[0.92, 0.96, 0.95]]], np.float32),
                np.array([[[1.00, 0.97, 0.84]]], np.float32), 0.52, np.array([[[0.28, 0.26, 0.16]]], np.float32), 0.44,
                np.array([0.06, 0.34, 0.48], np.float32), np.array([0.16, 0.48, 0.60], np.float32), 0.06,
            ),
            (
                np.array([[[0.44, 0.70, 0.91]]], np.float32), np.array([[[0.94, 0.92, 0.82]]], np.float32),
                np.array([[[1.00, 0.88, 0.50]]], np.float32), 0.74, np.array([[[0.48, 0.35, 0.10]]], np.float32), 0.82,
                np.array([0.04, 0.25, 0.41], np.float32), np.array([0.12, 0.38, 0.54], np.float32), 0.15,
            ),
            (
                np.array([[[0.40, 0.54, 0.74]]], np.float32), np.array([[[0.96, 0.78, 0.56]]], np.float32),
                np.array([[[1.00, 0.68, 0.34]]], np.float32), 0.72, np.array([[[0.42, 0.24, 0.08]]], np.float32), 0.56,
                np.array([0.08, 0.21, 0.34], np.float32), np.array([0.20, 0.32, 0.44], np.float32), 0.22,
            ),
            (
                np.array([[[0.44, 0.64, 0.86]]], np.float32), np.array([[[0.82, 0.88, 0.94]]], np.float32),
                np.array([[[0.96, 0.92, 0.82]]], np.float32), 0.42, np.array([[[0.26, 0.22, 0.14]]], np.float32), 0.36,
                np.array([0.34, 0.52, 0.68], np.float32), np.array([0.50, 0.66, 0.80], np.float32), 0.05,
            ),
        ]

        # Organic continuous distant wooded treeline silhouette across the entire 16:9 horizon (ZERO mirror islands!)
        x_1d = np.linspace(0.0, 1.0, W, dtype=np.float32)
        treeline_h = (
            0.036
            + 0.011 * np.sin(x_1d * 7.2 + 0.5)
            + 0.008 * np.sin(x_1d * 17.5 + 2.1)
            + 0.005 * np.sin(x_1d * 39.0 + 0.9)
            + 0.003 * np.sin(x_1d * 83.0 + 1.7)
            + 0.009 * np.exp(-(((x_1d - 0.68) / 0.14) ** 2))
            + 0.007 * np.exp(-(((x_1d - 0.08) / 0.10) ** 2))
        )
        treeline_top_2d = (self.y_hor - treeline_h[None, :]).astype(np.float32)
        in_sky = np.clip((treeline_top_2d + 0.004 - self.yn) / 0.010, 0.0, 1.0)
        clean_sky_m = cv2.GaussianBlur((in_sky * (1.0 - solid_trunk)).astype(np.float32), (0, 0), 0.9)
        in_forest = (
            np.clip((self.yn - treeline_top_2d) / 0.008, 0.0, 1.0)
            * np.clip((self.y_hor + 0.006 - self.yn) / 0.008, 0.0, 1.0)
            * (1.0 - solid_trunk)
        )
        forest_tex = self._make_aniso_fbm(H, W, rng, aniso_x=0.55, power=1.2, max_f=0.42)
        forest_palettes = [
            (np.array([[[0.18, 0.34, 0.20]]], np.float32), np.array([[[0.44, 0.58, 0.32]]], np.float32)),  # Spring fresh woods
            (np.array([[[0.12, 0.26, 0.16]]], np.float32), np.array([[[0.36, 0.48, 0.24]]], np.float32)),  # Summer deep woods
            (np.array([[[0.30, 0.22, 0.14]]], np.float32), np.array([[[0.76, 0.48, 0.20]]], np.float32)),  # Autumn russet woods
            (np.array([[[0.36, 0.44, 0.54]]], np.float32), np.array([[[0.76, 0.82, 0.90]]], np.float32)),  # Winter frosted woods
        ]
        ice_tex_fbm = self._make_aniso_fbm(H, W, rng, aniso_x=4.5, power=1.55, max_f=0.28)

        anchors = []
        lake_bases = []
        for idx, (bg_o, tr_rgb, spec) in enumerate(zip(self.bgs_orig, trunk_rgbs, sky_specs)):
            c_tr, c_hor, c_hcol, h_str, c_cor, d_str, w_near, w_far, w_tint = spec
            sky = c_tr * ((1.0 - u_y) * (0.36 + 0.64 * u_x)) + c_hor * (1.0 - (1.0 - u_y) * (0.36 + 0.64 * u_x))
            sky_halo = np.exp(-sun_d * 2.2)[:, :, None]
            sky = sky * (1.0 - sky_halo * h_str) + c_hcol * (sky_halo * h_str)
            sun_corona = np.exp(-((sun_d / 0.13) ** 1.6))[:, :, None]
            sun_disc = np.clip((0.062 - sun_d) / 0.024, 0.0, 1.0)[:, :, None]
            sky = np.clip(
                sky + sun_corona * c_cor + sun_disc * (d_str * np.array([[[1.0, 0.97, 0.84]]], np.float32))
                + rays[:, :, None] * (0.14 * d_str) * np.array([[[1.0, 0.91, 0.64]]], np.float32),
                0.0, 1.0,
            )

            bg = bg_o.copy()
            bg = bg * (1.0 - trunk_fg_a[:, :, None]) + tr_rgb * trunk_fg_a[:, :, None]
            bg = bg * (1.0 - clean_sky_m[:, :, None]) + sky * clean_sky_m[:, :, None]

            # Continuous natural wooded horizon (blends organically with atmospheric mist near the sun!)
            f_dk, f_lt = forest_palettes[idx]
            f_v = np.clip(0.30 + 0.65 * forest_tex + 0.25 * np.clip((self.y_hor - self.yn) / 0.04, 0.0, 1.0), 0.0, 1.0)[:, :, None]
            forest_rgb = f_dk * (1.0 - f_v) + f_lt * f_v
            sun_haze = (np.exp(-(((self.xn - self.sun_x) / 0.24) ** 2)) * (0.34 if idx < 3 else 0.22))[:, :, None]
            forest_rgb = forest_rgb * (1.0 - sun_haze) + c_hor * sun_haze
            bg = bg * (1.0 - in_forest[:, :, None]) + forest_rgb * in_forest[:, :, None]

            # Clean static painted grass patches on bank so our live swaying grass blades read cleanly
            r, g, b = bg[:, :, 0], bg[:, :, 1], bg[:, :, 2]
            green_ex = g - 0.5 * (r + b)
            old_grass = (
                np.clip((self.yn - shore_y + 0.015) / 0.03, 0.0, 1.0)
                * np.clip((green_ex - 0.025) / 0.08, 0.0, 1.0)
            )
            bank_tones = [
                np.array([[[0.18, 0.28, 0.12]]], np.float32),
                np.array([[[0.14, 0.22, 0.10]]], np.float32),
                np.array([[[0.24, 0.18, 0.10]]], np.float32),
                np.array([[[0.84, 0.89, 0.95]]], np.float32),
            ]
            bg = bg * (1.0 - old_grass[:, :, None] * 0.55) + bank_tones[idx] * (old_grass[:, :, None] * 0.55)

            if idx == 3:
                on_shore = np.clip((self.yn - (shore_y - 0.005)) / 0.025, 0.0, 1.0) * (1.0 - trunk_fg_a * 0.75)
                luma_s = 0.299 * bg[:, :, 0] + 0.587 * bg[:, :, 1] + 0.114 * bg[:, :, 2]
                snow_w = on_shore * np.clip(0.42 + 0.52 * luma_s, 0.28, 0.86)
                bg = bg * (1.0 - snow_w[:, :, None]) + np.array([[[0.88, 0.92, 0.98]]], np.float32) * snow_w[:, :, None]

            anchors.append(np.clip(bg, 0.0, 1.0))

            if idx == 3:
                # Pure smooth glacier-blue frozen ice base across full 16:9 width (ZERO misaligned center glare!)
                lake_base = np.zeros_like(bg)
                for row in range(int(0.482 * H), int(0.885 * H)):
                    yn_r = row / float(H)
                    depth = max(yn_r - self.y_hor, 0.004)
                    near_f = np.clip(depth / 0.37, 0.0, 1.0)
                    # Smooth cool glacier-blue gradient: paler icy horizon -> richer cool sapphire near shore
                    ice_row = w_far * (1.0 - near_f) + w_near * near_f
                    # Subtle winter sky & tree reflection muted through frosted ice
                    src_row = int(np.clip(round((self.y_hor - depth * 0.75) * H), 0, int(self.y_hor * H) - 1))
                    refl = cv2.GaussianBlur(bg[max(0, src_row - 3) : src_row + 4, :], (0, 0), 3.0)[min(3, src_row)]
                    line_rgb = ice_row * 0.70 + refl * 0.30
                    # Gentle frosty snow-dust patches & subtle right-side tree shadow
                    frost_var = (ice_tex_fbm[row] - 0.5)[:, None] * 0.13
                    right_sh = (np.clip((self.xn[row] - 0.78) / 0.22, 0.0, 1.0) ** 1.6)[:, None] * 0.20
                    # Soft winter sun glow on ice aligned strictly to self.sun_x (0.195)!
                    sun_ice = np.exp(-(((self.xn[row] - (self.sun_x + 0.015 * near_f)) / (0.095 + 0.075 * near_f)) ** 2))[:, None]
                    line_rgb = line_rgb * (1.0 - right_sh) + frost_var + sun_ice * np.array([0.20, 0.21, 0.22], np.float32)
                    lake_base[row] = np.clip(line_rgb, 0.0, 1.0)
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

                    sun_cx = self.sun_x + 0.015 * near_f
                    sun_halo = np.exp(-(((self.xn[row] - sun_cx) / (0.082 + 0.068 * near_f)) ** 2))[:, None]
                    warm_col = np.array([0.96, 0.84, 0.54], np.float32) if idx != 2 else np.array([0.98, 0.70, 0.38], np.float32)
                    line_rgb = line_rgb * (1.0 - sun_halo * w_tint) + warm_col * (sun_halo * w_tint)

                    right_shade = (np.clip((self.xn[row] - 0.78) / 0.22, 0.0, 1.0) ** 1.6)[:, None] * 0.24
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
        flex_x = wind_val * bough["flex"] * 0.38 * (u ** 1.8)
        return (x + flex_x) * W, (y + flex_y) * H

    def _build_birch_fronds(self, rng):
        # 4 graceful wide-sweeping birch boughs anchored to the solid trunk on the right (x=0.94),
        # reaching gracefully over the lantern & framing the blazing sun on the left third!
        # Bough #2 passes right through the lantern hook at u=0.68 -> (self.hx/W ≈ 0.8246, self.hy/H ≈ 0.225)!
        self.boughs = [
            {
                "pts": [(0.942, 0.145), (0.760, 0.030), (0.500, -0.025), (0.280, 0.075)],
                "r_root": 3.6, "r_tip": 1.0, "flex": 0.010, "nf": 24, "max_l": 0.34,
                "crook": 0.017, "crook_f": 9.5, "crook_ph": 0.7,
            },
            {
                "pts": [(0.945, 0.215), (0.805, 0.105), (0.630, 0.085), (0.445, 0.160)],
                "r_root": 3.2, "r_tip": 1.0, "flex": 0.008, "nf": 18, "max_l": 0.32,
                "crook": 0.014, "crook_f": 8.8, "crook_ph": 2.2,
            },
            {
                # Lower lantern-holding bough: at u=0.68 evaluates right near (0.8246, 0.225)!
                "pts": [(0.948, 0.285), (0.892, 0.225), (0.842, 0.215), (0.765, 0.258)],
                "r_root": 2.9, "r_tip": 1.0, "flex": 0.005, "nf": 12, "max_l": 0.24,
                "crook": 0.008, "crook_f": 8.0, "crook_ph": 1.3,
            },
            {
                "pts": [(0.940, 0.095), (0.855, 0.018), (0.730, -0.010), (0.595, 0.030)],
                "r_root": 2.6, "r_tip": 1.0, "flex": 0.007, "nf": 12, "max_l": 0.22,
                "crook": 0.010, "crook_f": 10.5, "crook_ph": 0.2,
            },
        ]

        # Calibrate bough #2's exact lantern attachment point u_hook so lantern hangs cleanly!
        best_u, best_d = 0.68, 1e9
        for k in range(200):
            uu = k / 199.0
            bx, by = self._eval_bough_pt(self.boughs[2], uu, 0.0)
            dd = abs(bx - self.hx)
            if dd < best_d:
                best_d, best_u = dd, uu
        self.lantern_bough_u = best_u
        bx0, by0 = self._eval_bough_pt(self.boughs[2], self.lantern_bough_u, 0.0)
        self.hx, self.hy = bx0, by0

        fronds = []
        for bi, bough in enumerate(self.boughs):
            nf, max_l = bough["nf"], bough["max_l"]
            for j in range(nf):
                u = float(np.clip((j + rng.uniform(-0.30, 0.30)) / max(nf - 1, 1), 0.06, 0.98))
                u = float(np.clip(u + 0.04 * math.sin(u * 13.0), 0.06, 0.98))
                rx_px, ry_px = self._eval_bough_pt(bough, u, 0.0)
                rx, ry = rx_px / float(W), ry_px / float(H)

                # Keep clean air window around the lantern wire and blazing sun orb!
                if abs(rx - self.hx / float(W)) < 0.032 and bi == 2:
                    length = float(rng.uniform(0.05, 0.09))
                elif abs(rx - self.sun_x) < 0.065:
                    length = float(rng.uniform(0.06, 0.12))
                else:
                    length = float(rng.uniform(0.42, 1.05)) * max_l
                    if bi == 0 and u > 0.76:
                        length *= max(0.35, 1.0 - (u - 0.76) * 2.4)
                    if rx > 0.85:
                        length *= float(rng.uniform(0.95, 1.15))

                sun_prox = max(0.0, 1.0 - math.hypot((rx - self.sun_x) * (W / float(H)), (ry + length * 0.45 - self.sun_y)))
                n_seg = 9
                leaves = []
                for s_i in range(1, n_seg + 1):
                    n_l = 3 if (2 <= s_i <= 7) else 1
                    for _ in range(n_l):
                        leaves.append({
                            "seg": s_i,
                            "side": float(rng.choice([-1.0, 1.0])) * float(rng.uniform(0.6, 2.7)),
                            "along": float(rng.uniform(-0.35, 0.35)),
                            "rad_x": float(rng.uniform(1.2, 2.2)),
                            "rad_y": float(rng.uniform(0.85, 1.6)),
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
                    "base_lean": float(rng.uniform(-0.24, 0.08)) - (0.08 * (1.0 - u) if bi < 4 else -0.08),
                    "au_shift": float(rng.uniform(-0.6, 0.6)),
                    "leaves": leaves,
                })
        return fronds

    def _build_lakeside_grass(self, rng):
        blades = []
        # Left & left-center lush sunlit lakeside grass bank (110 blades)
        for _ in range(110):
            bx = float(rng.uniform(0.005, 0.46))
            edge_w = max(0.28, 1.0 - (bx / 0.52) ** 1.35)
            sy = self._shore_y_at(bx)
            by = float(rng.uniform(sy + 0.015, 0.995))
            bh = float(rng.uniform(0.055, 0.160)) * edge_w
            lit = float(np.clip(0.38 + 0.55 * math.exp(-(((bx - self.sun_x) / 0.22) ** 2)) + rng.uniform(-0.2, 0.2), 0.0, 1.0))
            blades.append({
                "bx": bx * W, "by": by * H, "h": bh * H,
                "lean": float(rng.uniform(-0.24, 0.28)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.75, 1.35)),
                "lit": lit, "is_sapling": False,
                "s_shift": float(rng.uniform(-0.7, 0.7)),
            })
        # Sparse delicate mid-shore pebbles tufts (24 blades)
        for _ in range(24):
            bx = float(rng.uniform(0.46, 0.76))
            sy = self._shore_y_at(bx)
            by = float(rng.uniform(sy + 0.03, 0.995))
            bh = float(rng.uniform(0.04, 0.09))
            blades.append({
                "bx": bx * W, "by": by * H, "h": bh * H,
                "lean": float(rng.uniform(-0.22, 0.22)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.80, 1.30)),
                "lit": float(rng.uniform(0.25, 0.65)), "is_sapling": False,
                "s_shift": float(rng.uniform(-0.7, 0.7)),
            })
        # Right shady bank grasses & young birch saplings near trunk (46 blades)
        for i in range(46):
            bx = float(rng.uniform(0.76, 0.96))
            sy = self._shore_y_at(bx)
            by = float(rng.uniform(max(0.80, sy + 0.005), 0.98))
            is_sap = i < 12 and 0.82 <= bx <= 0.93
            bh = float(rng.uniform(0.13, 0.22)) if is_sap else float(rng.uniform(0.05, 0.13))
            blades.append({
                "bx": bx * W, "by": by * H, "h": bh * H,
                "lean": float(rng.uniform(-0.30, 0.08)) if is_sap else float(rng.uniform(-0.24, 0.20)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.75, 1.30)),
                "lit": float(rng.uniform(0.15, 0.55)), "is_sapling": is_sap,
                "s_shift": float(rng.uniform(-0.7, 0.7)),
            })
        return blades

    def _build_shore_flowers(self, rng):
        fls = []
        for _ in range(56):
            r_u = rng.random()
            bx = float(rng.uniform(0.015, 0.44)) if r_u < 0.65 else (float(rng.uniform(0.45, 0.75)) if r_u < 0.80 else float(rng.uniform(0.78, 0.95)))
            sy = self._shore_y_at(bx)
            by = float(rng.uniform(sy + 0.015, 0.985))
            col = (0.99, 0.96, 0.97) if rng.random() < 0.45 else ((1.0, 0.76, 0.84) if rng.random() < 0.65 else (1.0, 0.92, 0.45))
            fls.append({
                "bx": bx * W, "by": by * H, "stem_h": float(rng.uniform(4.5, 11.0)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)), "col": col,
                "bloom_t": float(rng.uniform(0.1, 1.5)),
                "fade_t": float(rng.uniform(4.8, 6.6)),
            })
        return fls

    def _build_shore_fallen_leaves(self, rng):
        lvs = []
        for i in range(120):
            bx = float(rng.uniform(0.01, 0.96))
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
        for i in range(34):
            x0 = float(rng.uniform(0.04, 0.90))
            u = float(rng.uniform(0.08, 0.90))
            sy = self._shore_y_at(x0)
            y = self.y_hor + 0.015 + (u ** 1.4) * (sy - self.y_hor - 0.03)
            col = (0.96, 0.72, 0.16) if i % 2 == 0 else (0.90, 0.46, 0.14)
            fls.append({
                "x0": x0, "y": y,
                "drift": float(rng.uniform(0.008, 0.022)) * float(rng.choice([-1.0, 1.0])),
                "phase": float(rng.uniform(0, 2.0 * math.pi)), "col": col,
                "appear_t": float(rng.uniform(12.0, 15.8)),
            })
        return fls

    def _build_petals(self, rng):
        return [{
            "x0": float(rng.uniform(0.02, 0.98)), "y0": float(rng.uniform(0.02, 0.72)),
            "vx": float(rng.uniform(-0.11, -0.04)), "vy": float(rng.uniform(0.08, 0.15)),
            "sway_f": int(rng.choice([3, 4, 5])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "pink": bool(rng.random() < 0.55),
        } for _ in range(54)]

    def _build_falling_leaves(self, rng):
        return [{
            "x0": float(rng.uniform(0.02, 0.98)), "y0": float(rng.uniform(0.00, 0.55)),
            "vx": float(rng.uniform(-0.12, -0.04)), "vy": float(rng.uniform(0.11, 0.20)),
            "rock_f": float(rng.uniform(1.6, 3.0)), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "col": (0.96, 0.72, 0.16) if i % 3 == 0 else ((0.90, 0.44, 0.12) if i % 3 == 1 else (0.98, 0.84, 0.28)),
        } for i in range(68)]

    def _build_snowflakes(self, rng):
        return [{
            "x0": float(rng.uniform(0.0, 1.0)), "y0": float(rng.uniform(0.0, 1.0)),
            "vx": float(rng.uniform(-0.09, -0.03)), "vy": float(rng.uniform(0.08, 0.22)),
            "sway_f": int(rng.choice([4, 5, 6])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "r": 1 if i < 96 else 2, "bright": float(rng.uniform(0.70, 1.0)),
        } for i in range(136)]

    def _build_spindrift(self, rng):
        return [{
            "x0": float(rng.uniform(0.0, 1.0)), "y": float(rng.uniform(0.54, 0.82)),
            "speed": float(rng.uniform(0.11, 0.19)), "len": float(rng.uniform(0.03, 0.07)),
        } for _ in range(20)]

    def _build_shore_laps(self, rng):
        return [{
            "x": float(0.02 + 0.88 * (i / 33.0) + rng.uniform(-0.012, 0.012)),
            "w": float(rng.uniform(0.022, 0.052)), "cycles": int(rng.choice([4, 5, 6])),
            "phase": float(rng.uniform(0, 2.0 * math.pi)),
        } for i in range(34)]

    def _build_dot_grid_glints(self, rng):
        glints = []
        y_min, y_max = int(0.495 * ROWS), int(0.845 * ROWS)
        # Restrained 195 glints across wide 240-col lake: 84% tightly hugging the pure-white sun column!
        for i in range(195):
            cycles = int(rng.choice([8, 10, 12, 14]))
            in_sun = bool(i < 164)
            tight_core = bool(i < 118)
            coords = []
            for _k in range(cycles):
                r = int(rng.integers(y_min, y_max))
                near = (r - y_min) / float(max(1, y_max - y_min))
                sun_c = int((self.sun_x + 0.015 * near) * COLS)
                if tight_core:
                    c = int(np.clip(round(rng.normal(sun_c, 4.8 + 5.2 * near)), 1, COLS - 2))
                elif in_sun:
                    c = int(np.clip(round(rng.normal(sun_c, 9.5 + 8.5 * near)), 1, COLS - 2))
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

    # ── 1. PER-PIXEL TRANSITIONED 16:9 BACKGROUND ────────────────────────────
    def _eval_warm_pair(self, t, hw=0.075):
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
        ia, ib, m_warm = self._eval_warm_pair(t, hw=0.070)
        if m_warm is None:
            warm_anchor = self.anchors[ia]
            liq_lake = self.lake_bases[ia]
            warm_trunk = self.trunk_rgbs[ia]
        else:
            warm_anchor = self.anchors[ia] * (1.0 - m_warm) + self.anchors[ib] * m_warm
            liq_lake = self.lake_bases[ia] * (1.0 - m_warm) + self.lake_bases[ib] * m_warm
            warm_trunk = self.trunk_rgbs[ia] * (1.0 - m_warm) + self.trunk_rgbs[ib] * m_warm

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

        in_sky = np.clip((0.50 - self.yn) / 0.04, 0.0, 1.0)[:, :, None]
        dot_snow = smoothstep_arr(self.snow_thresh_hi - 0.045, self.snow_thresh_hi + 0.045, snow_p)[:, :, None]
        shore_blended = warm_anchor * (1.0 - dot_snow) + self.anchors[3] * dot_snow

        canvas = shore_blended * (1.0 - in_sky) + sky_blended * in_sky

        m3 = self.lake_mask[:, :, None]
        canvas[:] = canvas * (1.0 - m3) + liq_lake * m3

        rib_climb_mask = smoothstep_arr(self.trunk_rib_s_hi - 0.030, self.trunk_rib_s_hi + 0.030, xmas_p)[:, :, None]
        trunk_cur = warm_trunk * (1.0 - rib_climb_mask) + self.trunk_rgbs[3] * rib_climb_mask
        ta3 = self.trunk_fg_a[:, :, None]
        canvas[:] = canvas * (1.0 - ta3) + trunk_cur * ta3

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
                    sun_w = math.exp(-(((xn - self.sun_x) / 0.16) ** 2))
                    foam = (
                        np.array([0.82 + 0.16 * sun_w, 0.90 + 0.08 * sun_w, 0.90], np.float32) * (w0 + w1)
                        + np.array([0.92, 0.80, 0.64], np.float32) * w2
                    )
                    canvas[y_lap, x_l:x_r] = canvas[y_lap, x_l:x_r] * (1.0 - a_lap * 0.62) + foam * (a_lap * 0.62)
                    canvas[y_lap + 1 : y_lap + 3, x_l:x_r] = np.clip(
                        canvas[y_lap + 1 : y_lap + 3, x_l:x_r] * (1.0 - 0.16 * surge * liq_shore) + foam * (0.09 * surge * liq_shore),
                        0.0, 1.0,
                    )

        if 11.4 <= t <= 19.6:
            for lv in self.shore_fallen_leaves:
                lx, ly = lv["x"], lv["y"]
                if not (2 <= lx < W - 2 and 2 <= ly < H - 2):
                    continue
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

    # ── 2. BIRCH BOUGHS + 74 SWAYING FRONDS + RIBBON SPIRAL ──────────────────
    def draw_seasonal_birch_tree(self, canvas, t, ws, xmas_p):
        tau = 2.0 * math.pi * t / DURATION
        wind_global = 0.65 * math.sin(5.0 * tau) + 0.35 * math.sin(9.0 * tau + 0.85)
        snow_p = eval_snow_progress(t)

        for bi, bough in enumerate(self.boughs):
            n_b = 24
            b_pts = [self._eval_bough_pt(bough, k / float(n_b), wind_global) for k in range(n_b + 1)]
            for k in range(n_b):
                u_mid = (k + 0.5) / float(n_b)
                thick = max(1, int(round(bough["r_root"] * (1.0 - u_mid) + bough["r_tip"] * u_mid)))
                p0 = (int(round(b_pts[k][0])), int(round(b_pts[k][1])))
                p1 = (int(round(b_pts[k + 1][0])), int(round(b_pts[k + 1][1])))
                cv2.line(canvas, p0, p1, (0.14, 0.13, 0.11), thick, lineType=cv2.LINE_AA)
                if thick >= 2:
                    cv2.line(canvas, (p0[0], p0[1] + 1), (p1[0], p1[1] + 1), (0.42, 0.40, 0.35), 1, lineType=cv2.LINE_AA)
                b_snow_w = smoothstep(0.15 + 0.65 * u_mid - 0.12, 0.15 + 0.65 * u_mid + 0.12, snow_p)
                if b_snow_w > 0.08 and thick >= 2:
                    ov_s = canvas.copy()
                    cv2.line(ov_s, (p0[0], p0[1] - 1), (p1[0], p1[1] - 1), (0.92, 0.95, 0.99), 1, lineType=cv2.LINE_AA)
                    canvas[:] = canvas * (1.0 - 0.85 * b_snow_w) + ov_s * (0.85 * b_snow_w)
                if bi == 2 and u_mid < self.lantern_bough_u:
                    seg_s = 0.52 + (u_mid / max(self.lantern_bough_u, 1e-4)) * 0.32
                    seg_on = smoothstep(seg_s - 0.025, seg_s + 0.025, xmas_p)
                    if seg_on > 0.10:
                        rib_c = (0.84, 0.14, 0.16) if (k % 2 == 0) else (0.96, 0.95, 0.94)
                        ov_r = canvas.copy()
                        cv2.line(ov_r, p0, p1, rib_c, max(2, thick), lineType=cv2.LINE_AA)
                        canvas[:] = canvas * (1.0 - 0.92 * seg_on) + ov_r * (0.92 * seg_on)

        tail_prog = smoothstep(0.60, 0.78, xmas_p)
        if tail_prog > 0.04:
            rx0, ry0 = self._eval_bough_pt(self.boughs[2], 0.24, wind_global)
            pts_rib = [(rx0, ry0)]
            x_r, y_r = rx0, ry0
            for k in range(1, 7):
                s = k / 6.0
                ang = -0.18 + 0.42 * wind_global * (s ** 1.3) + 0.24 * math.sin(10.0 * tau - s * 3.0) * s
                x_r += math.sin(ang) * 3.8
                y_r += math.cos(ang) * 3.8
                pts_rib.append((x_r, y_r))
            n_draw = max(1, int(round(tail_prog * 6)))
            for k in range(n_draw):
                rc = (0.84, 0.14, 0.16) if k % 2 == 0 else (0.96, 0.95, 0.94)
                p0 = (int(round(pts_rib[k][0])), int(round(pts_rib[k][1])))
                p1 = (int(round(pts_rib[k + 1][0])), int(round(pts_rib[k + 1][1])))
                cv2.line(canvas, p0, p1, rc, 2, lineType=cv2.LINE_AA)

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

            local_wind = wind_global * fr["stiff"] + 0.36 * math.sin(9.0 * tau - x * 0.018 + fr["phase"])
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

                d_sun_l = math.hypot((lx / float(W) - self.sun_x) * (W / float(H)), (ly / float(H) - self.sun_y))
                backlit = (max(0.0, 1.0 - d_sun_l / 0.24) ** 1.6) * (0.45 * ws[0] + 1.0 * ws[1] + 0.65 * ws[2])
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

        return self._eval_bough_pt(self.boughs[2], self.lantern_bough_u, wind_global)

    # ── 3. FULL-WIDTH SHORE GRASS & SPRING WILDFLOWERS ───────────────────────
    def draw_seasonal_shore_grass(self, canvas, t, ws, snow_p):
        tau = 2.0 * math.pi * t / DURATION
        wind_g = 0.65 * math.sin(5.0 * tau + 0.45) + 0.35 * math.sin(9.0 * tau + 1.3)

        for bl in self.grass_blades:
            t_b = (t + bl["s_shift"]) % DURATION
            ws_b = season_weights(t_b)
            ix_b, iy_b = int(np.clip(bl["bx"], 0, W - 1)), int(np.clip(bl["by"], 0, H - 1))
            b_frost = smoothstep(self.snow_thresh_hi[iy_b, ix_b] - 0.08, self.snow_thresh_hi[iy_b, ix_b] + 0.08, snow_p)

            w_sum = max(ws_b[0] + ws_b[1] + ws_b[2], 1e-4)
            base_col = (
                np.array([0.14, 0.30, 0.10], np.float32) * ws_b[0]
                + np.array([0.09, 0.21, 0.08], np.float32) * ws_b[1]
                + np.array([0.30, 0.20, 0.09], np.float32) * ws_b[2]
            ) / w_sum
            base_col = base_col * (1.0 - b_frost) + np.array([0.48, 0.52, 0.56], np.float32) * b_frost

            tip_sh = (
                np.array([0.28, 0.54, 0.18], np.float32) * ws_b[0]
                + np.array([0.20, 0.42, 0.14], np.float32) * ws_b[1]
                + np.array([0.62, 0.42, 0.16], np.float32) * ws_b[2]
            ) / w_sum
            tip_sh = tip_sh * (1.0 - b_frost) + np.array([0.80, 0.86, 0.92], np.float32) * b_frost

            tip_sun = (
                np.array([0.74, 0.88, 0.34], np.float32) * ws_b[0]
                + np.array([0.70, 0.82, 0.28], np.float32) * ws_b[1]
                + np.array([0.92, 0.68, 0.24], np.float32) * ws_b[2]
            ) / w_sum
            tip_sun = tip_sun * (1.0 - b_frost) + np.array([0.93, 0.96, 0.99], np.float32) * b_frost

            bh = bl["h"] * (1.0 - 0.35 * b_frost)
            local_w = wind_g * bl["stiff"] + 0.42 * math.sin(9.0 * tau - bl["bx"] * 0.03 + bl["phase"])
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

    # ── 4. FOREGROUND DOT-GRID SEASONAL WEATHER (PETALS, LEAVES, 3-LAYER SNOW) ──
    def apply_foreground_weather_dots(self, grid, t, ws):
        tau = 2.0 * math.pi * t / DURATION
        if ws[0] > 0.04:
            a_p = min(1.0, ws[0] * 1.15)
            for p in self.petals:
                px = ((p["x0"] + p["vx"] * (t / DURATION) * 3.0 + 0.018 * math.sin(p["sway_f"] * tau + p["phase"])) % 1.0) * COLS
                py = ((p["y0"] + p["vy"] * (t / DURATION) * 3.0) % 0.88) * ROWS
                c0, r0 = int(round(px)), int(round(py))
                if 1 <= c0 < COLS - 1 and 1 <= r0 < ROWS - 1:
                    col = np.array([1.00, 0.78, 0.86], np.float32) if p["pink"] else np.array([1.00, 0.99, 0.96], np.float32)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.90 * a_p) + col * (0.90 * a_p)

        if ws[2] > 0.04:
            a_l = min(1.0, ws[2] * 1.15)
            for lf in self.falling_leaves:
                rock = math.sin(lf["rock_f"] * t + lf["phase"])
                lx = ((lf["x0"] + lf["vx"] * (t / DURATION) * 3.0 + 0.022 * rock) % 1.0) * COLS
                ly = ((lf["y0"] + lf["vy"] * (t / DURATION) * 3.0 + 0.007 * math.cos(2.0 * lf["rock_f"] * t + lf["phase"])) % 0.90) * ROWS
                c0, r0 = int(round(lx)), int(round(ly))
                if 1 <= c0 < COLS - 2 and 1 <= r0 < ROWS - 2:
                    col = np.array(lf["col"], np.float32)
                    grid[r0 + 1, c0] *= (1.0 - 0.22 * a_l)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.96 * a_l) + col * (0.96 * a_l)
                    dc = 1 if rock >= 0 else -1
                    dr = 0 if abs(rock) < 0.65 else 1
                    grid[r0 + dr, c0 + dc] = grid[r0 + dr, c0 + dc] * (1.0 - 0.72 * a_l) + (col * 0.85) * (0.72 * a_l)

        if ws[3] > 0.04:
            a_s = min(1.0, ws[3] * 1.15)
            for sf in self.snowflakes:
                sx = ((sf["x0"] + sf["vx"] * (t / DURATION) * 4.0 + 0.014 * math.sin(sf["sway_f"] * tau + sf["phase"])) % 1.0) * COLS
                sy = ((sf["y0"] + sf["vy"] * (t / DURATION) * 4.0) % 0.97) * ROWS
                c0, r0 = int(round(sx)), int(round(sy))
                if 1 <= c0 < COLS - 2 and 1 <= r0 < ROWS - 2:
                    col = np.array([0.97, 0.99, 1.00], np.float32) * sf["bright"]
                    w_s = (0.95 if sf["r"] > 1 else 0.78) * a_s
                    grid[r0, c0] = grid[r0, c0] * (1.0 - w_s) + col * w_s
                    if sf["r"] > 1:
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

    # ── 5. EXACT-SILHOUETTE FOREGROUND HERO LAYER (DUCK, FISH & RIGID LANTERN) ──
    def build_hero_fg_layer(self, t, ws, xmas_p, hook_xy):
        tau = 2.0 * math.pi * t / DURATION
        fg_rgb = np.zeros((H, W, 3), dtype=np.float32)
        fg_a = np.zeros((H, W), dtype=np.float32)
        fg_add = np.zeros((H, W, 3), dtype=np.float32)

        # (a) Colorful Mallard Duck gliding gracefully across the wide open center lake!
        if 0.0 <= t <= 10.8:
            u = t / 10.8
            a_duck = smoothstep(0.0, 0.9, t) * (1.0 - smoothstep(9.2, 10.8, t)) * (ws[0] + ws[1])
            if a_duck > 0.02:
                dx = int(round((0.26 + 0.36 * u) * W))
                dy = int(round((0.640 - 0.032 * u + 0.006 * math.sin(u * math.pi)) * H + math.sin(t * 4.5) * 0.5))

                for k in range(1, 7):
                    f = k / 6.0
                    wx = dx - int(f * 32)
                    wy1, wy2 = dy + 1 - int(f * 4), dy + 2 + int(f * 6)
                    a_w = (1.0 - f) * 0.56 * a_duck
                    if 1 <= wx < W - 2:
                        if 0 <= wy1 < H:
                            fg_rgb[wy1, wx - 1 : wx + 2] = (0.96, 0.98, 0.96)
                            fg_a[wy1, wx - 1 : wx + 2] = np.maximum(fg_a[wy1, wx - 1 : wx + 2], a_w)
                        if 0 <= wy2 < H:
                            fg_rgb[wy2, wx - 1 : wx + 2] = (0.94, 0.97, 0.96)
                            fg_a[wy2, wx - 1 : wx + 2] = np.maximum(fg_a[wy2, wx - 1 : wx + 2], a_w)

                rj = int(round(math.sin(t * 7.0) * 0.8))
                cv2.ellipse(fg_rgb, (dx + rj, dy + 4), (5, 2), 0, 0, 360, (0.36, 0.44, 0.44), -1, cv2.LINE_AA)
                cv2.ellipse(fg_a, (dx + rj, dy + 4), (5, 2), 0, 0, 360, 0.42 * a_duck, -1, cv2.LINE_AA)
                cv2.circle(fg_rgb, (dx + 5 + rj, dy + 5), 2, (0.14, 0.46, 0.34), -1, cv2.LINE_AA)
                cv2.circle(fg_a, (dx + 5 + rj, dy + 5), 2, 0.42 * a_duck, -1, cv2.LINE_AA)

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

        # (b) Leaping silver fish & expanding perspective rings
        for ev in self.fish_events:
            t0 = ev["t0"]
            x0, y0 = ev["x"] * W, ev["y"] * H
            for r_t0, x_off in [(t0, 0.0), (t0 + 0.52, ev["dir"] * ev["dx"])]:
                age = t - r_t0
                if 0.0 <= age <= 1.65:
                    rx = int(round(3.0 + age * 15.0))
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

        # (c) Rigid Single-Pivot Lantern + Taut Wire (1:1 aspect ratio, Crimson-Gold wash down!)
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
        p_ring = rot_pt(self.hx, y0 + 10.0)
        cv2.line(fg_rgb, p_hook, p_ring, (0.14, 0.14, 0.14), 1, cv2.LINE_AA)
        cv2.line(fg_a, p_hook, p_ring, 0.92, 1, cv2.LINE_AA)
        p_arch = rot_pt(self.hx, y0 + 15.0)
        cv2.ellipse(fg_rgb, p_arch, (5, 5), -math.degrees(theta), 180, 360, (0.16, 0.16, 0.15), 1, cv2.LINE_AA)
        cv2.ellipse(fg_a, p_arch, (5, 5), -math.degrees(theta), 180, 360, 0.95, 1, cv2.LINE_AA)

        warm_sum = max(ws[0] + ws[1] + ws[2], 1e-4)
        l_warm = (self.lanterns_rgb[0] * ws[0] + self.lanterns_rgb[1] * ws[1] + self.lanterns_rgb[2] * ws[2]) / warm_sum

        lyy, lxx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        l_s = 0.80 + (lyy / float(max(1, rh - 1))) * 0.18
        l_xmas = smoothstep_arr(l_s - 0.025, l_s + 0.025, xmas_p)
        l_front = 4.0 * l_xmas * (1.0 - l_xmas)
        l_rgb = l_warm * (1.0 - l_xmas[:, :, None]) + self.lanterns_rgb[3] * l_xmas[:, :, None]
        l_rgb = np.clip(l_rgb + l_front[:, :, None] * np.array([[[0.55, 0.42, 0.12]]], np.float32), 0.0, 1.0)

        candle_lvl = max(0.06 * ws[1] + 0.65 * ws[2], float(np.mean(l_xmas)))
        flicker = 0.45 * math.sin(13 * tau + 0.4) + 0.30 * math.sin(23 * tau + 1.9) + 0.25 * math.sin(37 * tau + 0.7)
        l_cx0, l_cy0 = (x0 + x1) * 0.5 + dx_h, (y0 + y1) * 0.5 + dy_h
        new_cx = hx + (l_cx0 - hx) * c + (l_cy0 - hy) * s
        new_cy = hy - (l_cx0 - hx) * s + (l_cy0 - hy) * c

        if candle_lvl > 0.08:
            c_glow = np.exp(-(((lxx - rw * 0.5) / 6.5) ** 2 + ((lyy - rh * 0.66) / 9.0) ** 2)) * self.lantern_a
            l_rgb = np.clip(
                l_rgb + c_glow[:, :, None] * (candle_lvl * (0.15 + 0.12 * flicker)) * np.array([[[1.0, 0.68, 0.14]]], np.float32),
                0.0, 1.0,
            )
            hd = np.hypot((self.xx - new_cx) / 16.0, (self.yy - (new_cy + 2.5)) / 18.0)
            fg_add += (np.exp(-hd * hd) * candle_lvl * (0.16 + 0.05 * flicker))[:, :, None] * np.array([[[1.0, 0.62, 0.14]]], np.float32)

            near_glow = (
                np.exp(-(((self.xx - new_cx) / 16.0) ** 2 + ((self.yn - 0.818) / 0.036) ** 2))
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

        return fg_rgb, fg_a, fg_add

    # ── 6. FULL-BLEED 1920x1080 DOT-MATRIX COMPOSITOR (ZERO CODE, ZERO HUD!) ─
    def render_dot_frame(self, bg_f32, fg_rgb_hi, fg_a_hi, fg_add_hi, t, ws, freeze_p):
        tau = 2.0 * math.pi * t / DURATION
        sat = 1.30 * ws[0] + 1.34 * ws[1] + 1.32 * ws[2] + 1.28 * ws[3]
        grid = bg_f32.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        grid = self._tone_grade_grid(grid, sat=sat)

        dot_frozen = smoothstep_arr(self.dot_freeze_map - 0.045, self.dot_freeze_map + 0.045, freeze_p) * self.dot_lake_mask
        frost_front = 4.0 * dot_frozen * (1.0 - dot_frozen) * self.dot_lake_mask
        dot_liq = (1.0 - dot_frozen) * self.dot_lake_mask

        # 5:1 anisotropic horizontal water swells across wide liquid lake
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

        # Crisp broken pure-white 5:1 sun-glare wave crests along the left-third sun column!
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
        crest_break = np.clip((sb_g - 0.36) / 0.42, 0.0, 1.0)

        near_d = np.clip((self.dot_yn - self.y_hor) / 0.36, 0.0, 1.0)
        sun_cx_d = self.sun_x + 0.015 * near_d
        pillar_env = np.exp(-(((self.dot_xn - sun_cx_d) / (0.056 + 0.062 * near_d)) ** 2))
        pillar_core = np.exp(-(((self.dot_xn - sun_cx_d) / (0.042 + 0.052 * near_d)) ** 2))

        sun_pool_amp = 0.85 * ws[0] + 1.15 * ws[1] + 0.88 * ws[2] + 0.28 * ws[3]
        pool_outer = np.clip((org_noise * (0.28 + 1.05 * pillar_env) - 0.55) / 0.24, 0.0, 1.0) ** 1.15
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

        water_glint_energy = np.zeros((ROWS, COLS, 3), dtype=np.float32)
        water_glint_energy += core_mask[:, :, None] * pure_white * (0.58 * ws[0] + 0.76 * ws[1] + 0.62 * ws[2])

        # Per-pixel Winter glacier ice + crystalline frost wave front
        if freeze_p > 0.005:
            df3 = dot_frozen[:, :, None]
            ice_sheen = np.clip((org_noise * (0.25 + 1.05 * pillar_core) - 0.56) / 0.22, 0.0, 1.0) * dot_frozen
            ice_cur = np.clip(self.dot_ice_rgb * (1.0 - ice_sheen[:, :, None] * 0.72) + pure_white * (ice_sheen[:, :, None] * 0.72), 0.0, 1.0)
            grid = grid * (1.0 - df3) + ice_cur * df3
            water_glint_energy += ice_sheen[:, :, None] * pure_white * 0.45
            grid = np.clip(grid + frost_front[:, :, None] * np.array([[[0.46, 0.52, 0.58]]], np.float32), 0.0, 1.0)
            water_glint_energy += frost_front[:, :, None] * np.array([[[0.55, 0.68, 0.80]]], np.float32)

        # Restrained 1x1 pure-white diamond sparkles focused along the sun path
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
            if w_f > 0.50 and g["in_sun"]:
                boost = (1.15 if g["tight"] else 0.72) * w_f
                water_glint_energy[r, c] = np.maximum(water_glint_energy[r, c], col_dot * boost)

        # Exact-alpha foreground duck, fish & rigid lantern composited OVER finished water
        fg_add_dot = fg_add_hi.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        grid = np.clip(grid + fg_add_dot, 0.0, 1.0)

        fg_pre = fg_rgb_hi * fg_a_hi[:, :, None]
        fg_pre_dot = fg_pre.reshape(ROWS, 2, COLS, 2, 3).mean(axis=(1, 3))
        fg_a_dot = fg_a_hi.reshape(ROWS, 2, COLS, 2).mean(axis=(1, 3))
        fg_rgb_dot = np.where(fg_a_dot[:, :, None] > 0.02, fg_pre_dot / np.maximum(fg_a_dot[:, :, None], 1e-4), 0.0)
        fg_rgb_dot = np.clip((np.power(np.clip(fg_rgb_dot, 0.0, 1.0), 1.04) - 0.45) * 1.09 + 0.46, 0.0, 1.0)
        f_luma = 0.299 * fg_rgb_dot[:, :, 0:1] + 0.587 * fg_rgb_dot[:, :, 1:2] + 0.114 * fg_rgb_dot[:, :, 2:3]
        fg_rgb_dot = np.clip(f_luma + (fg_rgb_dot - f_luma) * sat, 0.0, 1.0)

        fa3 = np.clip(fg_a_dot, 0.0, 1.0)[:, :, None]
        grid = np.clip(grid * (1.0 - fa3) + fg_rgb_dot * fa3, 0.0, 1.0)
        water_glint_energy *= (1.0 - fa3)

        # Foreground seasonal weather directly on 240x135 dot grid (NEVER erased by ice!)
        self.apply_foreground_weather_dots(grid, t, ws)

        # Paint exact 240x135 touching solid circular dots -> 1920x1080 full bleed!
        up = np.repeat(np.repeat(grid, PIXEL_SIZE, axis=0), PIXEL_SIZE, axis=1)
        soft_bleed = cv2.resize(cv2.GaussianBlur(grid, (0, 0), sigmaX=0.85), (OUT_W, OUT_H), interpolation=cv2.INTER_LINEAR)
        gap_bg = soft_bleed * 0.24 + np.array([[[0.010, 0.014, 0.020]]], dtype=np.float32)
        dots = gap_bg * (1.0 - self.dot_alpha_tiled) + up * self.dot_alpha_tiled

        g_luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
        bright_mask = np.clip((g_luma - 0.78) / 0.22, 0.0, 1.0) ** 1.45
        br_up = cv2.resize(grid * bright_mask, (OUT_W // 2, OUT_H // 2), interpolation=cv2.INTER_LINEAR)
        b1 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=3.0)
        b2 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=9.5)
        b3 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=20.0)
        bloom = cv2.resize(0.45 * b1 + 0.34 * b2 + 0.21 * b3, (OUT_W, OUT_H), interpolation=cv2.INTER_LINEAR)

        wg_up = cv2.resize(water_glint_energy, (OUT_W // 2, OUT_H // 2), interpolation=cv2.INTER_LINEAR)
        wg_tight = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=1.6)
        wg_wide = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=5.5)
        glint_bloom = cv2.resize(0.68 * wg_tight + 0.32 * wg_wide, (OUT_W, OUT_H), interpolation=cv2.INTER_LINEAR)

        out = dots + bloom * 0.34 + glint_bloom * 0.44
        out = out / (1.0 + 0.08 * np.maximum(out - 0.96, 0.0))
        return np.clip(out * 255.0, 0, 255).astype(np.uint8)

    def render_frame(self, i):
        t = i / float(FPS)
        ws = season_weights(t)
        freeze_p = eval_freeze_progress(t)
        snow_p = eval_snow_progress(t)
        xmas_p = eval_xmas_wave_progress(t)

        canvas = self.build_background_canvas(t, ws, snow_p, xmas_p)
        hook_xy = self.draw_seasonal_birch_tree(canvas, t, ws, xmas_p)
        self.draw_seasonal_shore_grass(canvas, t, ws, snow_p)
        fg_rgb, fg_a, fg_add = self.build_hero_fg_layer(t, ws, xmas_p, hook_xy)

        return self.render_dot_frame(canvas, fg_rgb, fg_a, fg_add, t, ws, freeze_p)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--keyframes", action="store_true")
    parser.add_argument("--out", default="/Users/baosmacbook/christmas-loops/exports/four_seasons_christmas_youtube_16x9.mp4")
    parser.add_argument("--audio", default=None)
    args = parser.parse_args()

    t0 = time.time()
    engine = FourSeasonsYouTube16x9Engine()

    if args.keyframes:
        times = [3.00, 9.00, 15.00, 21.00]
        imgs = []
        for ts in times:
            idx = min(N_FRAMES - 1, int(round(ts * FPS)))
            fr = engine.render_frame(idx)
            imgs.append(cv2.resize(fr, (960, 540), interpolation=cv2.INTER_AREA))
        sheet = np.vstack([np.hstack([imgs[0], imgs[1]]), np.hstack([imgs[2], imgs[3]])])
        out_p = "/Users/baosmacbook/christmas-loops/stills/yt_16x9_qc.png"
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
