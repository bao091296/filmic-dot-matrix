"""
filmic_dot_matrix.weather — Foreground Dot-Grid Seasonal Weather Engine.

CRITICAL PIPELINE RULE:
  Always apply falling petals, tumbling autumn leaves, rain streaks, and 3-layer snowflakes
  DIRECTLY onto the final (ROWS, COLS, 3) dot grid AFTER water/ice & hero compositing!
  Drawing weather earlier on the 2x background canvas causes 2x2 downsampling washout and
  gets completely erased wherever per-pixel ice or water swells overwrite the lake!
"""

import math
import numpy as np


class ForegroundWeatherEngine:
    """Crisp dot-grid foreground weather particles: petals, tumbling leaves, snowflakes, spindrift, fireflies."""

    def __init__(self, cols, rows, duration=24.0, seed=20261224):
        self.cols = cols
        self.rows = rows
        self.duration = duration
        scale = cols / 135.0
        rng = np.random.default_rng(seed)

        self.petals = [{
            "x0": float(rng.uniform(0.02, 0.98)), "y0": float(rng.uniform(0.02, 0.72)),
            "vx": float(rng.uniform(-0.14, -0.05)) / scale, "vy": float(rng.uniform(0.08, 0.15)),
            "sway_f": int(rng.choice([3, 4, 5])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "pink": bool(rng.random() < 0.55),
        } for _ in range(int(round(36 * scale)))]

        self.leaves = [{
            "x0": float(rng.uniform(0.02, 0.98)), "y0": float(rng.uniform(0.00, 0.55)),
            "vx": float(rng.uniform(-0.15, -0.05)) / scale, "vy": float(rng.uniform(0.11, 0.20)),
            "rock_f": float(rng.uniform(1.6, 3.0)), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "col": (0.96, 0.72, 0.16) if i % 3 == 0 else ((0.90, 0.44, 0.12) if i % 3 == 1 else (0.98, 0.84, 0.28)),
        } for i in range(int(round(44 * scale)))]

        n_snow = int(round(88 * scale))
        self.snowflakes = [{
            "x0": float(rng.uniform(0.0, 1.0)), "y0": float(rng.uniform(0.0, 1.0)),
            "vx": float(rng.uniform(-0.12, -0.04)) / scale, "vy": float(rng.uniform(0.08, 0.22)),
            "sway_f": int(rng.choice([4, 5, 6])), "phase": float(rng.uniform(0, 2.0 * math.pi)),
            "r": 1 if i < int(n_snow * 0.7) else 2, "bright": float(rng.uniform(0.68, 1.0)),
        } for i in range(n_snow)]

        self.spindrift = [{
            "x0": float(rng.uniform(0.0, 1.0)), "y": float(rng.uniform(0.54, 0.82)),
            "speed": float(rng.uniform(0.14, 0.24)) / scale, "len": float(rng.uniform(0.04, 0.09)) / scale,
        } for _ in range(int(round(14 * scale)))]

    def apply(self, grid, t, petals_w=0.0, leaves_w=0.0, snow_w=0.0):
        """Composite active foreground weather particles directly onto (ROWS, COLS, 3) dot grid."""
        tau = 2.0 * math.pi * t / self.duration

        if petals_w > 0.04:
            a_p = min(1.0, petals_w * 1.15)
            for p in self.petals:
                px = ((p["x0"] + p["vx"] * (t / self.duration) * 3.0 + 0.022 * math.sin(p["sway_f"] * tau + p["phase"])) % 1.0) * self.cols
                py = ((p["y0"] + p["vy"] * (t / self.duration) * 3.0) % 0.88) * self.rows
                c0, r0 = int(round(px)), int(round(py))
                if 1 <= c0 < self.cols - 1 and 1 <= r0 < self.rows - 1:
                    col = np.array([1.00, 0.78, 0.86], np.float32) if p["pink"] else np.array([1.00, 0.99, 0.96], np.float32)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.90 * a_p) + col * (0.90 * a_p)

        if leaves_w > 0.04:
            a_l = min(1.0, leaves_w * 1.15)
            for lf in self.leaves:
                rock = math.sin(lf["rock_f"] * t + lf["phase"])
                lx = ((lf["x0"] + lf["vx"] * (t / self.duration) * 3.0 + 0.026 * rock) % 1.0) * self.cols
                ly = ((lf["y0"] + lf["vy"] * (t / self.duration) * 3.0 + 0.007 * math.cos(2.0 * lf["rock_f"] * t + lf["phase"])) % 0.90) * self.rows
                c0, r0 = int(round(lx)), int(round(ly))
                if 1 <= c0 < self.cols - 2 and 1 <= r0 < self.rows - 2:
                    col = np.array(lf["col"], np.float32)
                    grid[r0 + 1, c0] *= (1.0 - 0.22 * a_l)
                    grid[r0, c0] = grid[r0, c0] * (1.0 - 0.96 * a_l) + col * (0.96 * a_l)
                    dc = 1 if rock >= 0 else -1
                    dr = 0 if abs(rock) < 0.65 else 1
                    grid[r0 + dr, c0 + dc] = grid[r0 + dr, c0 + dc] * (1.0 - 0.72 * a_l) + (col * 0.85) * (0.72 * a_l)

        if snow_w > 0.04:
            a_s = min(1.0, snow_w * 1.15)
            for sf in self.snowflakes:
                sx = ((sf["x0"] + sf["vx"] * (t / self.duration) * 4.0 + 0.016 * math.sin(sf["sway_f"] * tau + sf["phase"])) % 1.0) * self.cols
                sy = ((sf["y0"] + sf["vy"] * (t / self.duration) * 4.0) % 0.97) * self.rows
                c0, r0 = int(round(sx)), int(round(sy))
                if 1 <= c0 < self.cols - 2 and 1 <= r0 < self.rows - 2:
                    col = np.array([0.97, 0.99, 1.00], np.float32) * sf["bright"]
                    w_s = (0.95 if sf["r"] > 1 else 0.78) * a_s
                    grid[r0, c0] = grid[r0, c0] * (1.0 - w_s) + col * w_s
                    if sf["r"] > 1:
                        grid[r0, c0 + 1] = grid[r0, c0 + 1] * (1.0 - 0.42 * a_s) + col * (0.42 * a_s)
                        grid[r0 + 1, c0] = grid[r0 + 1, c0] * (1.0 - 0.36 * a_s) + col * (0.36 * a_s)

            for sp in self.spindrift:
                xh = ((sp["x0"] - sp["speed"] * (t / self.duration) * 5.0) % 1.15 - 0.08) * self.cols
                r0 = int(round(sp["y"] * self.rows))
                l_px = max(2, int(round(sp["len"] * self.cols)))
                if 0 <= r0 < self.rows:
                    for k in range(l_px):
                        c0 = int(round(xh)) + k
                        if 0 <= c0 < self.cols:
                            env = math.sin(math.pi * (k + 0.5) / float(l_px)) * 0.36 * a_s
                            grid[r0, c0] = grid[r0, c0] * (1.0 - env) + np.array([0.94, 0.97, 1.00], np.float32) * env
        return grid
