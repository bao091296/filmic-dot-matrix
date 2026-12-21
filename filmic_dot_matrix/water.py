"""
filmic_dot_matrix.water — Anisotropic FBM Lake Swells, Pure-White Sun Glare,
Restrained 1x1 Diamond Sparkles, and Per-Pixel Ice Crystallization Front.

Key Rules Enforced:
  1. Broad 5:1 horizontal FBM saturation/color swells (ZERO noisy thin scratch lines!).
  2. Broken pure-white sun-reflection wave crests (ZERO periodic sin(row) "banana-bunch" stripes,
     ZERO muddy yellow haze, ZERO solid blown-out vertical white smear!).
  3. Restrained randomized 1x1 diamond sparkles applied directly on the final dot grid AFTER 2x2
     downsampling (each sparkle hops to a brand-new random (r, c) per cycle -> NEVER repeats at fixed
     pixels, NEVER falls vertically like rain, NEVER drowns out petals/leaves/snow!).
  4. Per-pixel organic ice crystallization & thawing front (shore/shade inward -> sunlit center)
     with shimmering crystalline frost-edge glints.
"""

import math
import cv2
import numpy as np

from .physics import smoothstep_arr


def make_anisotropic_fbm(h, w, rng, aniso_x=5.0, power=1.5, max_f=0.30):
    """Generate seamless periodic 2D anisotropic FBM noise normalized to [0, 1]."""
    white = rng.standard_normal((h, w))
    f = np.fft.fft2(white)
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    freq = np.hypot(fx * aniso_x, fy)
    filt = np.where(freq > 0, 1.0 / (freq ** power + 0.025), 0.0)
    filt[freq > max_f] *= np.exp(-((freq[freq > max_f] - max_f) * 16.0) ** 2)
    fbm = np.real(np.fft.ifft2(f * filt)).astype(np.float32)
    return (fbm - fbm.min()) / max(fbm.max() - fbm.min(), 1e-6)


class WaterEngine:
    """
    Dot-grid water renderer supporting liquid swells, pure-white broken sun reflection wave crests,
    restrained 1x1 diamond sparkles, and optional per-pixel Winter ice crystallization.
    """

    def __init__(
        self,
        dot_lake_mask,
        sun_x=0.145,
        y_hor=0.486,
        duration=24.0,
        n_glints=150,
        seed=20261224,
        ice_rgb_grid=None,
    ):
        self.dot_lake_mask = dot_lake_mask.astype(bool)
        self.rows, self.cols = dot_lake_mask.shape
        self.sun_x = sun_x
        self.y_hor = y_hor
        self.duration = duration
        self.dot_ice_rgb = ice_rgb_grid

        rr, cc = np.mgrid[0:self.rows, 0:self.cols].astype(np.float32)
        self.dot_xn = cc / float(self.cols)
        self.dot_yn = rr / float(self.rows)

        rng = np.random.default_rng(seed)
        fw = 256 if self.cols >= 200 else 128
        self.fbm_water = make_anisotropic_fbm(128, fw, rng, aniso_x=4.8, power=1.55, max_f=0.28)
        self.fbm_sun_a = make_anisotropic_fbm(128, fw, rng, aniso_x=5.6, power=1.22, max_f=0.38)
        self.fbm_sun_b = make_anisotropic_fbm(128, fw, rng, aniso_x=4.8, power=0.95, max_f=0.45)

        self.dot_freeze_map = self._build_dot_freeze_map(rng)
        self.dot_glints = self._build_dot_glints(rng, n_glints)

    def _build_dot_freeze_map(self, rng):
        """Freezes first at cold shore & shady far side -> last in warm sunlit center!"""
        d_sun = np.hypot((self.dot_xn - (self.sun_x + 0.09)) * 1.12, (self.dot_yn - 0.65) * 2.25)
        base_order = np.clip(1.0 - d_sun * 1.12, 0.0, 1.0)
        fw = 128 if self.cols >= 200 else 64
        fbm_ice = cv2.resize(make_anisotropic_fbm(64, fw, rng, aniso_x=2.2, power=1.4, max_f=0.35), (self.cols, self.rows))
        grain = rng.uniform(0.0, 1.0, (self.rows, self.cols)).astype(np.float32)
        raw = base_order * 0.64 + fbm_ice * 0.28 + grain * 0.08
        vals = raw[self.dot_lake_mask] if np.any(self.dot_lake_mask) else raw.ravel()
        lo, hi = float(np.percentile(vals, 2)), float(np.percentile(vals, 98))
        return np.clip((raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.90 + 0.05

    def _build_dot_glints(self, rng, n_glints):
        """83% concentrated tightly along the sun column, 17% sparse calm glints elsewhere."""
        glints = []
        y_min = int((self.y_hor + 0.01) * self.rows)
        y_max = int(0.845 * self.rows)
        n_sun = int(round(n_glints * 0.83))
        n_tight = int(round(n_glints * 0.60))
        scale_x = self.cols / 135.0
        for i in range(n_glints):
            cycles = int(rng.choice([8, 10, 12, 14]))
            in_sun = bool(i < n_sun)
            tight = bool(i < n_tight)
            coords = []
            for _ in range(cycles):
                r = int(rng.integers(y_min, max(y_min + 1, y_max)))
                near = (r - y_min) / float(max(1, y_max - y_min))
                sun_c = int((self.sun_x + 0.020 * near) * self.cols)
                if tight:
                    c = int(np.clip(round(rng.normal(sun_c, (4.2 + 4.8 * near) * (0.65 + 0.35 * scale_x))), 1, self.cols - 2))
                elif in_sun:
                    c = int(np.clip(round(rng.normal(sun_c, (8.2 + 7.2 * near) * (0.65 + 0.35 * scale_x))), 1, self.cols - 2))
                else:
                    c = int(rng.integers(2, self.cols - 2))
                coords.append((r, c))
            glints.append({
                "coords": coords, "cycles": cycles, "phase": float(rng.uniform(0.0, 1.0)),
                "width": float(rng.uniform(0.08, 0.13)), "in_sun": in_sun, "tight": tight,
                "amp": float(rng.uniform(0.92, 1.0)) if in_sun else float(rng.uniform(0.68, 0.88)),
            })
        return glints

    def apply(
        self,
        dot_grid,
        t,
        sun_amp=1.0,
        glint_scale=1.0,
        pool_tint=(1.00, 1.00, 0.98),
        glint_tint=(1.00, 1.00, 1.00),
        freeze_progress=0.0,
    ):
        """
        Apply live water swells, broken pure-white sun wave crests, optional per-pixel freezing,
        and restrained 1x1 diamond sparkles directly onto dot_grid.

        Returns:
            (updated_grid, water_glint_energy, active_sparkle_count)
        """
        grid = dot_grid.copy()
        tau = 2.0 * math.pi * t / self.duration

        dot_frozen = (
            smoothstep_arr(self.dot_freeze_map - 0.045, self.dot_freeze_map + 0.045, freeze_progress) * self.dot_lake_mask
            if freeze_progress > 0.005 else np.zeros((self.rows, self.cols), dtype=np.float32)
        )
        frost_front = 4.0 * dot_frozen * (1.0 - dot_frozen) * self.dot_lake_mask
        dot_liq = (1.0 - dot_frozen) * self.dot_lake_mask

        # 1. Broad 5:1 anisotropic horizontal water swells
        if np.any(dot_liq > 0.02):
            fh, fw = self.fbm_water.shape
            sx1 = int(round((t / self.duration) * fw * 4.0)) % fw
            sy1 = int(round(math.sin(4.0 * tau) * 2.0)) % fh
            sx2 = int(round(-(t / self.duration) * fw * 4.0)) % fw
            n_w1 = np.roll(np.roll(self.fbm_water, sx1, axis=1), sy1, axis=0)
            n_w2 = np.roll(self.fbm_water, sx2, axis=1)
            swell_lo = cv2.resize(0.62 * n_w1 + 0.38 * n_w2, (self.cols, self.rows), interpolation=cv2.INTER_LINEAR)
            patch_delta = (swell_lo - 0.50) * 2.2 * dot_liq
            teal_shift = np.stack([patch_delta * 0.07, patch_delta * 0.17, patch_delta * 0.15], axis=2)
            grid = np.clip(grid + teal_shift, 0.0, 1.0)

        # 2. Broken pure-white 5:1 sun-glare wave crests (high contrast, zero solid white blob!)
        sh, sw = self.fbm_sun_a.shape
        ux1 = int(round((t / self.duration) * sw * 4.0)) % sw
        uy1 = int(round(math.sin(4.0 * tau + 0.5) * 3.0)) % sh
        ux2 = int(round(-(t / self.duration) * sw * 8.0)) % sw
        uy2 = int(round(math.cos(6.0 * tau + 1.1) * 3.0)) % sh
        sa_g = cv2.resize(np.roll(np.roll(self.fbm_sun_a, ux1, axis=1), uy1, axis=0), (self.cols, self.rows), interpolation=cv2.INTER_LINEAR)
        sb_g = cv2.resize(np.roll(np.roll(self.fbm_sun_b, ux2, axis=1), uy2, axis=0), (self.cols, self.rows), interpolation=cv2.INTER_LINEAR)
        org_noise = 0.52 * sa_g + 0.48 * sb_g
        crest_break = np.clip((sb_g - 0.36) / 0.42, 0.0, 1.0)

        near_d = np.clip((self.dot_yn - self.y_hor) / 0.36, 0.0, 1.0)
        sun_cx_d = self.sun_x + 0.018 * near_d
        w_scale = 135.0 / float(self.cols)
        pillar_env = np.exp(-(((self.dot_xn - sun_cx_d) / ((0.092 + 0.100 * near_d) * w_scale)) ** 2))
        pillar_core = np.exp(-(((self.dot_xn - sun_cx_d) / ((0.068 + 0.082 * near_d) * w_scale)) ** 2))

        pool_outer = np.clip((org_noise * (0.28 + 1.05 * pillar_env) - 0.55) / 0.24, 0.0, 1.0) ** 1.15
        pool_core = np.clip((org_noise * (0.20 + 1.18 * pillar_core) * (0.44 + 0.72 * crest_break) - 0.585) / 0.18, 0.0, 1.0) ** 0.88
        pool_mask = np.clip(pool_outer * dot_liq * sun_amp, 0.0, 1.0)
        core_mask = np.clip(pool_core * dot_liq * sun_amp, 0.0, 1.0)

        p_col = np.array(pool_tint, dtype=np.float32).reshape(1, 1, 3)
        pure_white = np.array([[[1.00, 1.00, 1.00]]], dtype=np.float32)
        grid = np.clip(grid * (1.0 - pool_mask[:, :, None] * 0.56) + p_col * (pool_mask[:, :, None] * 0.56), 0.0, 1.0)
        grid = np.clip(grid * (1.0 - core_mask[:, :, None]) + pure_white * core_mask[:, :, None], 0.0, 1.0)

        water_glint_energy = core_mask[:, :, None] * pure_white * (0.68 * min(sun_amp, 1.15))

        # 3. Per-pixel glacier ice + sparkling crystallization front
        if freeze_progress > 0.005 and self.dot_ice_rgb is not None:
            df3 = dot_frozen[:, :, None]
            ice_sheen = np.clip((org_noise * (0.25 + 1.05 * pillar_core) - 0.56) / 0.22, 0.0, 1.0) * dot_frozen
            ice_cur = np.clip(self.dot_ice_rgb * (1.0 - ice_sheen[:, :, None] * 0.72) + pure_white * (ice_sheen[:, :, None] * 0.72), 0.0, 1.0)
            grid = grid * (1.0 - df3) + ice_cur * df3
            water_glint_energy += ice_sheen[:, :, None] * pure_white * 0.45
            grid = np.clip(grid + frost_front[:, :, None] * np.array([[[0.46, 0.52, 0.58]]], np.float32), 0.0, 1.0)
            water_glint_energy += frost_front[:, :, None] * np.array([[[0.55, 0.68, 0.80]]], np.float32)

        # 4. Restrained randomized 1x1 diamond sparkles directly on final dot grid
        sparkle_cnt = int(np.sum(core_mask > 0.30)) + 24
        g_col = np.array(glint_tint, dtype=np.float32)
        for g in self.dot_glints:
            total_ph = (t / self.duration) * g["cycles"] + g["phase"]
            cyc_idx = int(math.floor(total_ph)) % g["cycles"]
            ph = total_ph - math.floor(total_ph)
            flash = math.exp(-(((ph - 0.5) / g["width"]) ** 2)) * g["amp"] * glint_scale
            if flash < 0.24:
                continue
            r, c = g["coords"][cyc_idx]
            if not self.dot_lake_mask[r, c]:
                continue
            sparkle_cnt += 1
            col_dot = pure_white[0, 0] if g["tight"] else (g_col if g["in_sun"] else np.array([0.97, 1.00, 1.00], np.float32))
            w_f = min(1.0, flash * 1.25)
            grid[r, c] = grid[r, c] * (1.0 - w_f) + col_dot * w_f
            if w_f > 0.50 and g["in_sun"]:
                boost = (1.15 if g["tight"] else 0.72) * w_f
                water_glint_energy[r, c] = np.maximum(water_glint_energy[r, c], col_dot * boost)

        return grid, water_glint_energy, sparkle_cnt
