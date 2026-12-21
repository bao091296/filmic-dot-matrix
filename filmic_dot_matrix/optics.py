"""
filmic_dot_matrix.optics — Core Circular Dot-Matrix Optical Pipeline.

Implements the verified optical formula:
  - Touching solid-filled circles (radius = pixel_size / 2, 4x SSAA anti-aliased)
  - 24% velvety local gap halation (soft_bleed * 0.24 + deep ink base #030405)
  - Filmic tone grading (micro-unsharp + gentle gamma + lifted contrast + vivid saturation)
  - Premultiplied 2x2 exact-silhouette foreground compositing (ZERO rectangular cutout boxes!)
  - Dual-path surgical bloom: general bright bloom + dedicated pure-white water-glint star halation
"""

import cv2
import numpy as np


def tone_grade_grid(grid, sat=1.30, unsharp=0.28, gamma=1.04, contrast=1.09):
    """Apply filmic micro-contrast, lifted blacks, and rich vibrant color saturation to a dot grid."""
    blur_g = cv2.GaussianBlur(grid, (0, 0), sigmaX=1.0, sigmaY=1.0)
    out = np.clip(grid + (grid - blur_g) * unsharp, 0.0, 1.0)
    out = np.power(np.clip(out, 0.0, 1.0), gamma)
    out = np.clip((out - 0.45) * contrast + 0.46, 0.0, 1.0)
    luma = 0.299 * out[:, :, 0:1] + 0.587 * out[:, :, 1:2] + 0.114 * out[:, :, 2:3]
    return np.clip(luma + (out - luma) * sat, 0.0, 1.0)


def composite_hero_rgba(
    dot_grid,
    fg_rgb_hi,
    fg_a_hi,
    fg_add_hi=None,
    water_glint_energy=None,
    sat=1.30,
):
    """
    Composite a 2x-supersampled foreground RGBA hero buffer (e.g. duck, fish, swinging lantern)
    strictly over a finished dot-grid scene using exact curved silhouettes (ZERO rectangular boxes!).

    Args:
        dot_grid: (ROWS, COLS, 3) float32 finished background/water dot grid.
        fg_rgb_hi: (ROWS*2, COLS*2, 3) float32 foreground RGB.
        fg_a_hi: (ROWS*2, COLS*2) float32 foreground alpha matte in [0, 1].
        fg_add_hi: Optional (ROWS*2, COLS*2, 3) float32 additive soft light halo/reflection.
        water_glint_energy: Optional (ROWS, COLS, 3) float32 glint bloom buffer to occlude cleanly.
        sat: Color saturation matching the base dot grid.

    Returns:
        (composited_grid, occluded_glint_energy)
    """
    rows, cols = dot_grid.shape[:2]
    grid = dot_grid.copy()

    if fg_add_hi is not None:
        fg_add_dot = fg_add_hi.reshape(rows, 2, cols, 2, 3).mean(axis=(1, 3))
        grid = np.clip(grid + fg_add_dot, 0.0, 1.0)

    fg_pre = fg_rgb_hi * fg_a_hi[:, :, None]
    fg_pre_dot = fg_pre.reshape(rows, 2, cols, 2, 3).mean(axis=(1, 3))
    fg_a_dot = fg_a_hi.reshape(rows, 2, cols, 2).mean(axis=(1, 3))

    fg_rgb_dot = np.where(
        fg_a_dot[:, :, None] > 0.02,
        fg_pre_dot / np.maximum(fg_a_dot[:, :, None], 1e-4),
        0.0,
    )
    fg_rgb_dot = np.clip((np.power(np.clip(fg_rgb_dot, 0.0, 1.0), 1.04) - 0.45) * 1.09 + 0.46, 0.0, 1.0)
    f_luma = 0.299 * fg_rgb_dot[:, :, 0:1] + 0.587 * fg_rgb_dot[:, :, 1:2] + 0.114 * fg_rgb_dot[:, :, 2:3]
    fg_rgb_dot = np.clip(f_luma + (fg_rgb_dot - f_luma) * sat, 0.0, 1.0)

    fa3 = np.clip(fg_a_dot, 0.0, 1.0)[:, :, None]
    grid = np.clip(grid * (1.0 - fa3) + fg_rgb_dot * fa3, 0.0, 1.0)

    if water_glint_energy is not None:
        water_glint_energy = water_glint_energy * (1.0 - fa3)
    return grid, water_glint_energy


class DotMatrixRenderer:
    """
    Turns any (ROWS, COLS, 3) float32 dot grid into crisp touching circular dots
    with velvety local gap halation and surgical dual-path optical bloom.

    Standard presets:
      - 9:16 Reels/TikTok art panel: cols=135, rows=162, pixel_size=8 -> 1080 x 1296
      - 16:9 YouTube full-bleed:     cols=240, rows=135, pixel_size=8 -> 1920 x 1080
    """

    def __init__(
        self,
        cols=135,
        rows=162,
        pixel_size=8,
        halation=0.24,
        bloom_strength=0.34,
        glint_bloom_strength=0.44,
        bottom_fade_px=0,
    ):
        self.cols = cols
        self.rows = rows
        self.pixel_size = pixel_size
        self.radius = pixel_size / 2.0
        self.out_w = cols * pixel_size
        self.out_h = rows * pixel_size
        self.halation = halation
        self.bloom_strength = bloom_strength
        self.glint_bloom_strength = glint_bloom_strength

        self.dot_alpha_tiled = self._make_tiled_circle_alpha(ss=4)
        self.bot_fade = None
        if bottom_fade_px > 0:
            fade = np.ones((self.out_h, 1, 1), dtype=np.float32)
            fade[-bottom_fade_px:, 0, 0] = np.linspace(1.0, 0.38, bottom_fade_px) ** 1.15
            self.bot_fade = fade

    def _make_tiled_circle_alpha(self, ss=4):
        h = self.pixel_size * ss
        c, r = h * 0.5, self.radius * ss
        yy, xx = np.mgrid[0:h, 0:h].astype(np.float32) + 0.5
        hi = (np.hypot(xx - c, yy - c) <= r).astype(np.float32)
        cell = hi.reshape(self.pixel_size, ss, self.pixel_size, ss).mean(axis=(1, 3))[:, :, None].astype(np.float32)
        return np.tile(cell, (self.rows, self.cols, 1))

    def render(self, grid, water_glint_energy=None):
        """Render a (rows, cols, 3) float32 grid -> (out_h, out_w, 3) uint8 RGB image."""
        up = np.repeat(np.repeat(grid, self.pixel_size, axis=0), self.pixel_size, axis=1)
        soft_bleed = cv2.resize(
            cv2.GaussianBlur(grid, (0, 0), sigmaX=0.85),
            (self.out_w, self.out_h),
            interpolation=cv2.INTER_LINEAR,
        )
        gap_bg = soft_bleed * self.halation + np.array([[[0.010, 0.014, 0.020]]], dtype=np.float32)
        dots = gap_bg * (1.0 - self.dot_alpha_tiled) + up * self.dot_alpha_tiled

        g_luma = 0.299 * grid[:, :, 0:1] + 0.587 * grid[:, :, 1:2] + 0.114 * grid[:, :, 2:3]
        bright_mask = np.clip((g_luma - 0.78) / 0.22, 0.0, 1.0) ** 1.45
        br_up = cv2.resize(grid * bright_mask, (self.out_w // 2, self.out_h // 2), interpolation=cv2.INTER_LINEAR)
        b1 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=3.0)
        b2 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=9.5)
        b3 = cv2.GaussianBlur(br_up, (0, 0), sigmaX=20.0)
        bloom = cv2.resize(0.45 * b1 + 0.34 * b2 + 0.21 * b3, (self.out_w, self.out_h), interpolation=cv2.INTER_LINEAR)

        out = dots + bloom * self.bloom_strength

        if water_glint_energy is not None and self.glint_bloom_strength > 0.0:
            wg_up = cv2.resize(water_glint_energy, (self.out_w // 2, self.out_h // 2), interpolation=cv2.INTER_LINEAR)
            wg_tight = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=1.6)
            wg_wide = cv2.GaussianBlur(wg_up, (0, 0), sigmaX=5.5)
            glint_bloom = cv2.resize(0.68 * wg_tight + 0.32 * wg_wide, (self.out_w, self.out_h), interpolation=cv2.INTER_LINEAR)
            out = out + glint_bloom * self.glint_bloom_strength

        if self.bot_fade is not None:
            out = out * self.bot_fade

        # High-knee filmic roll-off preserves blazing pure-white 1.0 specular sparkle punch!
        out = out / (1.0 + 0.08 * np.maximum(out - 0.96, 0.0))
        return np.clip(out * 255.0, 0, 255).astype(np.uint8)
