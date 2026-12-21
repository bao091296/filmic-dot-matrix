"""
filmic_dot_matrix.physics — Zero-Jelly-Warp Procedural Physics & Per-Pixel Transition Maps.

Rules Enforced:
  - 0% cv2.remap photo warping on sky, branches, grass, or water.
  - Every cyclic motion uses integer multiples of tau = 2*pi*t/DURATION -> 100% seamless loop.
  - Single-pivot rigid pendulum in Y-down image coordinates:
      forward rotation (theta > 0 swings RIGHT):
        x' = hx + dx*cos(theta) + dy*sin(theta)
        y' = hy - dx*sin(theta) + dy*cos(theta)
      OpenCV cv2.getRotationMatrix2D(center, +math.degrees(theta), 1.0) matches exact sign!
  - All hanging fronds anchor directly onto visible gnarled cubic-bezier wooden boughs (zero floating twigs).
  - Per-pixel transition waves (directional sun/breeze FBM + dot-quantized grain -> ZERO ghostly crossfade!).
"""

import math
import cv2
import numpy as np


def smoothstep(e0, e1, x):
    u = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return u * u * (3.0 - 2.0 * u)


def smoothstep_arr(e0, e1, x):
    u = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


class RigidPendulum:
    """
    Exact single-pivot rigid-body pendulum (lantern, wind chime, hanging bauble, wooden swing)
    composited into a clean RGBA foreground buffer so water sparkles flow right up to its curved silhouette!
    """

    def __init__(self, sprite_rgba, roi, hook_xy, duration=24.0, max_rad=0.066, cycles=5.0, phase=-0.35):
        self.sprite_rgb = sprite_rgba[:, :, :3].astype(np.float32)
        self.sprite_a = sprite_rgba[:, :, 3].astype(np.float32)
        self.roi = roi  # (x0, y0, x1, y1)
        self.base_hx, self.base_hy = float(hook_xy[0]), float(hook_xy[1])
        self.duration = duration
        self.max_rad = max_rad
        self.cycles = cycles
        self.phase = phase

    def angle_at(self, t):
        tau = 2.0 * math.pi * t / self.duration
        return self.max_rad * math.sin(self.cycles * tau + self.phase)

    def draw_into_fg(self, fg_rgb, fg_a, t, hook_xy=None, sprite_rgb_override=None, ring_offset_y=12.0, arch_offset_y=18.0):
        """
        Render taut hanging wire, arched handle, and rigid rotated sprite into (fg_rgb, fg_a).
        Returns (new_cx, new_cy, theta).
        """
        H, W = fg_a.shape
        theta = self.angle_at(t)
        c, s = math.cos(theta), math.sin(theta)
        hx, hy = (self.base_hx, self.base_hy) if hook_xy is None else (float(hook_xy[0]), float(hook_xy[1]))
        x0, y0, x1, y1 = self.roi
        rw, rh = x1 - x0, y1 - y0
        dx_h, dy_h = hx - self.base_hx, hy - self.base_hy

        def rot_pt(px, py):
            dx, dy = (px + dx_h) - hx, (py + dy_h) - hy
            return (int(round(hx + dx * c + dy * s)), int(round(hy - dx * s + dy * c)))

        p_hook = (int(round(hx)), int(round(hy)))
        p_ring = rot_pt(self.base_hx, y0 + ring_offset_y)
        cv2.line(fg_rgb, p_hook, p_ring, (0.14, 0.14, 0.14), 1, cv2.LINE_AA)
        cv2.line(fg_a, p_hook, p_ring, 0.92, 1, cv2.LINE_AA)

        p_arch = rot_pt(self.base_hx, y0 + arch_offset_y)
        cv2.ellipse(fg_rgb, p_arch, (5, 5), -math.degrees(theta), 180, 360, (0.16, 0.16, 0.15), 1, cv2.LINE_AA)
        cv2.ellipse(fg_a, p_arch, (5, 5), -math.degrees(theta), 180, 360, 0.95, 1, cv2.LINE_AA)

        l_rgb = self.sprite_rgb if sprite_rgb_override is None else sprite_rgb_override
        l_cx0, l_cy0 = (x0 + x1) * 0.5 + dx_h, (y0 + y1) * 0.5 + dy_h
        new_cx = hx + (l_cx0 - hx) * c + (l_cy0 - hy) * s
        new_cy = hy - (l_cx0 - hx) * s + (l_cy0 - hy) * c

        # Positive +math.degrees(theta) rotates CCW in Y-down image coords -> matches (0, +1) -> (+sin, +cos) = RIGHT!
        M = cv2.getRotationMatrix2D((rw * 0.5, rh * 0.5), math.degrees(theta), 1.0)
        rot_rgb = cv2.warpAffine(l_rgb, M, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        rot_a = cv2.warpAffine(self.sprite_a, M, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)

        ix, iy = int(round(new_cx - rw * 0.5)), int(round(new_cy - rh * 0.5))
        dx0, dy0 = max(0, ix), max(0, iy)
        dx1, dy1 = min(W, ix + rw), min(H, iy + rh)
        if dx1 > dx0 and dy1 > dy0:
            sx0, sy0 = dx0 - ix, dy0 - iy
            sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
            la = np.clip(rot_a[sy0:sy1, sx0:sx1], 0.0, 1.0)
            fg_rgb[dy0:dy1, dx0:dx1] = fg_rgb[dy0:dy1, dx0:dx1] * (1.0 - la[:, :, None]) + rot_rgb[sy0:sy1, sx0:sx1] * la[:, :, None]
            fg_a[dy0:dy1, dx0:dx1] = np.maximum(fg_a[dy0:dy1, dx0:dx1], la)

        return new_cx, new_cy, theta


class BirchCanopyEngine:
    """
    Zero-warp gnarled wooden boughs + weeping articulated leafy fronds freshly rasterized every frame.
    Every frond root is anchored directly onto a visible wooden bough curve.
    """

    def __init__(self, width, height, boughs, duration=24.0, sun_xy=(0.145, 0.220), seed=20261224):
        self.W = width
        self.H = height
        self.boughs = boughs
        self.duration = duration
        self.sun_x, self.sun_y = sun_xy
        rng = np.random.default_rng(seed)
        self.fronds = self._build_fronds(rng)

    def eval_bough_pt(self, bough, u, wind_val):
        p0, p1, p2, p3 = bough["pts"]
        omt = 1.0 - u
        x = omt**3 * p0[0] + 3 * omt**2 * u * p1[0] + 3 * omt * u**2 * p2[0] + u**3 * p3[0]
        y = omt**3 * p0[1] + 3 * omt**2 * u * p1[1] + 3 * omt * u**2 * p2[1] + u**3 * p3[1]
        y += bough.get("crook", 0.012) * math.sin(u * bough.get("crook_f", 9.0) + bough.get("crook_ph", 0.5)) * u * (1.0 - 0.3 * u)
        flex = bough.get("flex", 0.008)
        return (x + wind_val * flex * 0.42 * (u ** 1.8)) * self.W, (y + wind_val * flex * (u ** 1.8)) * self.H

    def _build_fronds(self, rng):
        fronds = []
        for bi, bough in enumerate(self.boughs):
            nf, max_l = bough.get("nf", 14), bough.get("max_l", 0.30)
            for j in range(nf):
                u = float(np.clip((j + rng.uniform(-0.30, 0.30)) / max(nf - 1, 1), 0.06, 0.98))
                rx_px, ry_px = self.eval_bough_pt(bough, u, 0.0)
                rx, ry = rx_px / float(self.W), ry_px / float(self.H)
                length = float(rng.uniform(0.42, 1.05)) * max_l
                if abs(rx - self.sun_x) < 0.065:
                    length = float(rng.uniform(0.06, 0.12))
                sun_prox = max(0.0, 1.0 - math.hypot((rx - self.sun_x) * (self.W / float(self.H)), (ry + length * 0.45 - self.sun_y)))
                n_seg = 9
                leaves = []
                for s_i in range(1, n_seg + 1):
                    for _ in range(3 if (2 <= s_i <= 7) else 1):
                        leaves.append({
                            "seg": s_i,
                            "side": float(rng.choice([-1.0, 1.0])) * float(rng.uniform(0.6, 2.7)),
                            "along": float(rng.uniform(-0.35, 0.35)),
                            "rad_x": float(rng.uniform(1.2, 2.2)),
                            "rad_y": float(rng.uniform(0.85, 1.6)),
                            "lit": float(np.clip(sun_prox * 0.80 + rng.uniform(-0.22, 0.22), 0.0, 1.0)),
                            "shed_t": float(rng.uniform(0.15, 0.96)),
                        })
                fronds.append({
                    "bough_idx": bi, "u": u, "len": length * self.H, "n_seg": n_seg,
                    "phase": float(rng.uniform(0, 2.0 * math.pi)),
                    "stiff": float(rng.uniform(0.70, 1.40)),
                    "base_lean": float(rng.uniform(-0.24, 0.08)) - 0.08 * (1.0 - u),
                    "leaves": leaves,
                })
        return fronds

    def draw(self, canvas, t, leaf_shade=(0.10, 0.24, 0.10), leaf_sun=(0.56, 0.72, 0.26), coverage=1.0):
        """Draw flexible wooden boughs + weeping leafy fronds directly onto canvas (float32 RGB)."""
        tau = 2.0 * math.pi * t / self.duration
        wind = 0.65 * math.sin(5.0 * tau) + 0.35 * math.sin(9.0 * tau + 0.85)

        for bough in self.boughs:
            n_b = 22
            b_pts = [self.eval_bough_pt(bough, k / float(n_b), wind) for k in range(n_b + 1)]
            for k in range(n_b):
                u_mid = (k + 0.5) / float(n_b)
                thick = max(1, int(round(bough.get("r_root", 3.2) * (1.0 - u_mid) + bough.get("r_tip", 1.0) * u_mid)))
                p0 = (int(round(b_pts[k][0])), int(round(b_pts[k][1])))
                p1 = (int(round(b_pts[k + 1][0])), int(round(b_pts[k + 1][1])))
                cv2.line(canvas, p0, p1, (0.14, 0.13, 0.11), thick, lineType=cv2.LINE_AA)
                if thick >= 2:
                    cv2.line(canvas, (p0[0], p0[1] + 1), (p1[0], p1[1] + 1), (0.42, 0.40, 0.35), 1, lineType=cv2.LINE_AA)

        c_sh = np.array(leaf_shade, dtype=np.float32)
        c_su = np.array(leaf_sun, dtype=np.float32)
        for fr in self.fronds:
            x, y = self.eval_bough_pt(self.boughs[fr["bough_idx"]], fr["u"], wind)
            n = fr["n_seg"]
            seg_len = fr["len"] / float(n)
            pts = [(x, y)]
            local_w = wind * fr["stiff"] + 0.36 * math.sin(9.0 * tau - x * 0.02 + fr["phase"])
            for i in range(1, n + 1):
                s = i / float(n)
                angle = fr["base_lean"] + 0.34 * local_w * (s ** 1.35) + 0.22 * math.sin(9.0 * tau - s * 2.8 + fr["phase"]) * (s ** 1.2)
                x += math.sin(angle) * seg_len
                y += math.cos(angle) * seg_len
                pts.append((x, y))
            pts_i = np.array([[int(round(px)), int(round(py))] for px, py in pts], dtype=np.int32)
            cv2.polylines(canvas, [pts_i], False, (0.14, 0.16, 0.11), 1, lineType=cv2.LINE_AA)
            if coverage < 0.02:
                continue
            for lf in fr["leaves"]:
                if coverage < lf["shed_t"] * 0.92:
                    continue
                si = lf["seg"]
                p0, p1 = pts[si - 1], pts[si]
                tx, ty = p1[0] - p0[0], p1[1] - p0[1]
                tl = max(math.hypot(tx, ty), 1e-4)
                lx = p1[0] + (-ty / tl) * lf["side"] + tx * lf["along"]
                ly = p1[1] + (tx / tl) * lf["side"] + ty * lf["along"]
                lit = max(0.0, min(1.0, lf["lit"] + 0.10 * math.sin(12.0 * tau + fr["phase"] + si * 0.9)))
                col = tuple(float(v) for v in (c_sh * (1.0 - lit) + c_su * lit))
                ang_deg = math.degrees(math.atan2(ty, tx)) + (25.0 if lf["side"] > 0 else -25.0)
                cv2.ellipse(canvas, (int(round(lx)), int(round(ly))), (max(1, int(round(lf["rad_x"]))), max(1, int(round(lf["rad_y"])))), ang_deg, 0, 360, col, -1, cv2.LINE_AA)
        return wind


class ShoreGrassEngine:
    """Flexible wind-driven shoreline grass blades freshly drawn each frame (never static/stiff!)."""

    def __init__(self, width, height, shore_y_fn, n_blades=110, duration=24.0, seed=20261224):
        self.W = width
        self.H = height
        self.duration = duration
        rng = np.random.default_rng(seed)
        self.blades = []
        for _ in range(n_blades):
            bx = float(rng.uniform(0.01, 0.95))
            sy = shore_y_fn(bx)
            by = float(rng.uniform(sy + 0.01, 0.995))
            bh = float(rng.uniform(0.05, 0.15))
            self.blades.append({
                "bx": bx * width, "by": by * height, "h": bh * height,
                "lean": float(rng.uniform(-0.24, 0.26)),
                "phase": float(rng.uniform(0, 2.0 * math.pi)),
                "stiff": float(rng.uniform(0.75, 1.35)),
                "lit": float(rng.uniform(0.20, 0.85)),
            })

    def draw(self, canvas, t, base_col=(0.12, 0.26, 0.09), tip_shade=(0.24, 0.48, 0.16), tip_sun=(0.72, 0.85, 0.30)):
        tau = 2.0 * math.pi * t / self.duration
        wind_g = 0.65 * math.sin(5.0 * tau + 0.45) + 0.35 * math.sin(9.0 * tau + 1.3)
        c_b = np.array(base_col, dtype=np.float32)
        c_sh = np.array(tip_shade, dtype=np.float32)
        c_su = np.array(tip_sun, dtype=np.float32)
        for bl in self.blades:
            bh = bl["h"]
            local_w = wind_g * bl["stiff"] + 0.42 * math.sin(9.0 * tau - bl["bx"] * 0.035 + bl["phase"])
            tip_dx = (bl["lean"] + 0.36 * local_w) * bh
            tip_dy = math.sqrt(max(bh * bh * 0.45, bh * bh - 0.55 * tip_dx * tip_dx))
            pts = [(bl["bx"] + tip_dx * ((k / 5.0) ** 1.75), bl["by"] - tip_dy * (k / 5.0)) for k in range(6)]
            c_tip = c_sh * (1.0 - bl["lit"]) + c_su * bl["lit"]
            for k in range(5):
                s_mid = (k + 0.5) / 5.0
                col = tuple(float(v) for v in (c_b * (1.0 - s_mid) + c_tip * s_mid))
                cv2.line(canvas, (int(round(pts[k][0])), int(round(pts[k][1]))), (int(round(pts[k + 1][0])), int(round(pts[k + 1][1]))), col, 1, cv2.LINE_AA)


class PerPixelTransitions:
    """
    Dot-quantized organic per-pixel transition threshold maps (sun-outward, cold-inward, patch-by-patch snow)
    eliminating ghostly PowerPoint full-frame crossfades!
    """

    def __init__(self, cols, rows, sun_xy=(0.145, 0.220), seed=20261224):
        from .water import make_anisotropic_fbm

        self.cols, self.rows = cols, rows
        self.W, self.H = cols * 2, rows * 2
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        xn, yn = xx / float(self.W), yy / float(self.H)
        rng = np.random.default_rng(seed)

        fbm_w = make_anisotropic_fbm(self.H, self.W, rng, aniso_x=1.7, power=1.45, max_f=0.28)
        fbm_dot = cv2.resize(cv2.resize(fbm_w, (cols, rows), interpolation=cv2.INTER_AREA), (self.W, self.H), interpolation=cv2.INTER_NEAREST)
        grain_dot = cv2.resize(rng.uniform(0.0, 1.0, (rows, cols)).astype(np.float32), (self.W, self.H), interpolation=cv2.INTER_NEAREST)

        d_sun = np.hypot((xn - sun_xy[0]) * 0.95, (yn - sun_xy[1]) * 0.85)
        sun_raw = 0.56 * np.clip(d_sun / 1.05, 0.0, 1.0) + 0.30 * fbm_dot + 0.14 * grain_dot
        lo, hi = float(np.percentile(sun_raw, 2)), float(np.percentile(sun_raw, 98))
        self.sun_wave_hi = (np.clip((sun_raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0) * 0.88 + 0.06).astype(np.float32)
        self.cold_wave_hi = (1.0 - self.sun_wave_hi).astype(np.float32)

        fbm_s = make_anisotropic_fbm(self.H, self.W, rng, aniso_x=1.8, power=1.45, max_f=0.30)
        fbm_s_dot = cv2.resize(cv2.resize(fbm_s, (cols, rows), interpolation=cv2.INTER_AREA), (self.W, self.H), interpolation=cv2.INTER_NEAREST)
        grain_s = cv2.resize(rng.uniform(0.0, 1.0, (rows, cols)).astype(np.float32), (self.W, self.H), interpolation=cv2.INTER_NEAREST)
        self.snow_thresh_hi = np.clip((0.58 * fbm_s_dot + 0.24 * (1.0 - xn) + 0.18 * grain_s - 0.15) / 0.72, 0.05, 0.94).astype(np.float32)

    def blend_wave(self, img_a, img_b, progress, direction="sun", half_width=0.075):
        """Per-pixel transition from img_a to img_b along an organic dot-quantized wave."""
        tmap = self.sun_wave_hi if direction == "sun" else (self.cold_wave_hi if direction == "cold" else self.snow_thresh_hi)
        m = smoothstep_arr(tmap - half_width, tmap + half_width, progress)[:, :, None]
        return img_a * (1.0 - m) + img_b * m
