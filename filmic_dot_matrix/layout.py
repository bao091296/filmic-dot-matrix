"""
filmic_dot_matrix.layout — 9:16 Reels/TikTok Code Panel + HUD & 16:9 Non-Mirrored Panorama Helper.

Supports two verified delivery formats:
  1. Vertical 9:16 (1080x1920): Top 1080x1296 dot-matrix art (135x162) + 46px status bar +
     578px smoothly scrolling syntax-highlighted real source code + minimal HUD overlay.
  2. Landscape 16:9 YouTube (1920x1080): Full-bleed 240x135 dot-matrix art (zero code, zero HUD)
     with exact 1:1 non-stretched aspect ratio & seamless non-mirrored panorama extension!
"""

import math
import os
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

JS_KW = {"const", "let", "var", "function", "for", "if", "return", "new"}
TOKEN_RE = re.compile(
    r'(//.*$)|("[^"]*"|\'[^\']*\')|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)'
)


def _load_mono_font(size):
    for p in [
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


class CodePanelRenderer:
    """Composes a 1080x1296 rendered dot-matrix art frame into the signature 1080x1920 code layout."""

    def __init__(self, code_lines, filename="relaxing_loop.js", fps=30, duration=24.0):
        self.out_w, self.out_h = 1080, 1920
        self.art_h = 1296
        self.bar_h = 46
        self.code_y = self.art_h + self.bar_h
        self.code_h = self.out_h - self.code_y  # 578
        self.filename = filename
        self.fps = fps
        self.duration = duration

        self.font_code = _load_mono_font(20)
        self.font_bar = _load_mono_font(22)
        self.font_hud = _load_mono_font(21)
        self.font_tag = _load_mono_font(20)

        self.code_strip, self.code_loop_h = self._prerender_code_strip(code_lines)
        self.code_fade_mask = self._make_code_panel_fade()

    def _prerender_code_strip(self, code_lines):
        line_h = 28
        loop_h = (len(code_lines) + 4) * line_h
        strip_h = loop_h * 2 + self.code_h
        img = Image.new("RGB", (self.out_w, strip_h), (9, 10, 12))
        draw = ImageDraw.Draw(img)
        cols_c = {
            "num": (70, 74, 86), "com": (114, 120, 126), "kw": (236, 178, 104),
            "fn": (146, 200, 224), "numl": (232, 138, 106), "str": (150, 198, 140), "txt": (216, 214, 206),
        }
        for rep in range(3):
            yb = rep * loop_h + 18
            for idx, text in enumerate(code_lines):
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
        m = np.ones((self.code_h, 1, 1), dtype=np.float32)
        m[:26, 0, 0] = np.linspace(0.0, 1.0, 26) ** 1.1
        m[-84:, 0, 0] = np.linspace(1.0, 0.0, 84) ** 1.3
        return m

    def compose(self, art_u8, t, title="", subtitle="", status_dot_rgb=(142, 222, 168)):
        """Assemble 1080x1920 uint8 vertical frame with scrolling code + minimal HUD."""
        frame = np.zeros((self.out_h, self.out_w, 3), dtype=np.uint8)
        frame[: self.art_h] = art_u8
        frame[self.art_h : self.code_y] = (16, 17, 20)
        frame[self.art_h : self.art_h + 2] = (44, 46, 54)
        frame[self.code_y - 1 : self.code_y] = (28, 30, 36)

        scroll_y = int(round((t / self.duration) * self.code_loop_h)) % self.code_loop_h
        code_slice = self.code_strip[scroll_y : scroll_y + self.code_h]
        bg_c = np.array([[[9.0, 10.0, 12.0]]], dtype=np.float32)
        frame[self.code_y :] = np.clip(bg_c * (1.0 - self.code_fade_mask) + code_slice * self.code_fade_mask, 0, 255).astype(np.uint8)

        pil = Image.fromarray(frame)
        draw = ImageDraw.Draw(pil)
        draw.text((28, self.art_h + 11), self.filename, font=self.font_bar, fill=(230, 224, 214))
        status_txt = f"running · {self.fps} fps"
        sw = draw.textlength(status_txt, font=self.font_bar)
        dot_x = self.out_w - 28 - sw - 20
        draw.ellipse((dot_x, self.art_h + 18, dot_x + 9, self.art_h + 27), fill=status_dot_rgb)
        draw.text((self.out_w - 28 - sw, self.art_h + 11), status_txt, font=self.font_bar, fill=(192, 194, 200))

        def shadow_text(xy, txt, font, fill):
            x, y = xy
            draw.text((x + 2, y + 2), txt, font=font, fill=(10, 10, 12))
            draw.text((x, y), txt, font=font, fill=fill)

        t_str = f"t {t:05.2f}s"
        tw = draw.textlength(t_str, font=self.font_hud)
        tx = self.out_w - 26 - tw
        draw.ellipse((tx - 18, 31, tx - 10, 39), fill=(244, 238, 226))
        shadow_text((tx, 23), t_str, self.font_hud, (242, 238, 228))

        if title:
            shadow_text((26, self.art_h - 68), title, self.font_tag, (244, 236, 220))
        if subtitle:
            shadow_text((26, self.art_h - 36), subtitle, self.font_hud, (234, 228, 218))
        return np.array(pil, dtype=np.uint8)


def extend_panorama_non_mirrored(plate_rgb, target_w, side="left", sample_range=(0.23, 0.68), seed=20261225):
    """
    Extend a 5:6 or 3:4 plate horizontally to a 16:9 widescreen width WITHOUT stretching or mirror-island seams!
    Uses phase-shifted non-mirrored overlapping strips + subtle 2D FBM micro-variation.
    """
    from .water import make_anisotropic_fbm

    H, pw = plate_rgb.shape[:2]
    if target_w <= pw:
        return cv2.resize(plate_rgb, (target_w, H), interpolation=cv2.INTER_AREA)

    ext_w = target_w - pw
    s0, s1 = int(pw * sample_range[0]), int(pw * sample_range[1])
    strip = plate_rgb[:, s0:s1]
    sw = max(16, s1 - s0)

    ext = np.zeros((H, ext_w + 36, 3), dtype=np.float32)
    ov = min(26, sw // 3)
    cur_x, patch_idx = 0, 0
    while cur_x < ext_w + 20:
        tile = np.roll(strip, (patch_idx * 37) % sw, axis=1)
        w_t = min(sw, ext.shape[1] - cur_x)
        if cur_x == 0:
            ext[:, :w_t] = tile[:, :w_t]
        else:
            ov_c = min(ov, w_t)
            u = np.linspace(0.0, 1.0, ov_c, dtype=np.float32)
            wb = 0.5 * (1.0 - np.cos(math.pi * u))
            ext[:, cur_x : cur_x + ov_c] = ext[:, cur_x : cur_x + ov_c] * (1.0 - wb[None, :, None]) + tile[:, :ov_c] * wb[None, :, None]
            if w_t > ov_c:
                ext[:, cur_x + ov_c : cur_x + w_t] = tile[:, ov_c:w_t]
        cur_x += (sw - ov)
        patch_idx += 1

    full = np.zeros((H, target_w, 3), dtype=np.float32)
    join_w = min(36, pw // 3)
    uj = np.linspace(0.0, 1.0, join_w, dtype=np.float32)
    wj = 0.5 * (1.0 - np.cos(math.pi * uj))

    if side == "left":
        full[:, ext_w:] = plate_rgb
        full[:, :ext_w] = ext[:, :ext_w]
        full[:, ext_w : ext_w + join_w] = ext[:, ext_w : ext_w + join_w] * (1.0 - wj[None, :, None]) + plate_rgb[:, :join_w] * wj[None, :, None]
        xx = np.arange(target_w, dtype=np.float32)[None, :]
        fade = np.clip((ext_w + 35 - xx) / 55.0, 0.0, 1.0)
    else:
        full[:, :pw] = plate_rgb
        full[:, pw:] = ext[:, :ext_w]
        full[:, pw - join_w : pw] = plate_rgb[:, pw - join_w : pw] * (1.0 - wj[None, :, None]) + ext[:, :join_w] * wj[None, :, None]
        xx = np.arange(target_w, dtype=np.float32)[None, :]
        fade = np.clip((xx - (pw - 35)) / 55.0, 0.0, 1.0)

    rng = np.random.default_rng(seed)
    var = make_anisotropic_fbm(H, target_w, rng, aniso_x=2.4, power=1.5, max_f=0.22)
    return np.clip(full + ((var - 0.5) * 0.05 * fade)[:, :, None], 0.0, 1.0)
