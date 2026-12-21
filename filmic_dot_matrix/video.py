"""
filmic_dot_matrix.video — FFmpeg H.264 + AAC Lossless-Pipe Exporter, Audio Remuxer, and QC Contact Sheets.
"""

import os
import subprocess
import time

import cv2
import numpy as np
from PIL import Image


def save_qc_sheet(frames_rgb, out_path, cell_size=None):
    """Save 4 uint8 RGB keyframe arrays into a 2x2 visual QC contact sheet PNG."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    imgs = []
    for fr in frames_rgb:
        imgs.append(cv2.resize(fr, cell_size, interpolation=cv2.INTER_AREA) if cell_size else fr)
    if len(imgs) == 4:
        sheet = np.vstack([np.hstack([imgs[0], imgs[1]]), np.hstack([imgs[2], imgs[3]])])
    else:
        sheet = np.hstack(imgs)
    Image.fromarray(sheet).save(out_path)
    return out_path


class VideoExporter:
    """Streams raw uint8 RGB frames directly into ffmpeg H.264 (+ optional stereo AAC audio)."""

    def __init__(self, width, height, fps=30, crf=16, preset="medium"):
        self.width = width
        self.height = height
        self.fps = fps
        self.crf = crf
        self.preset = preset

    def export(self, render_frame_fn, n_frames, out_path, audio_path=None, log_every=90):
        t0 = time.time()
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{self.width}x{self.height}", "-r", str(self.fps),
            "-i", "-",
        ]
        if audio_path and os.path.exists(audio_path):
            cmd += ["-i", audio_path, "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += [
            "-c:v", "libx264", "-preset", self.preset, "-crf", str(self.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            out_path,
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        for i in range(n_frames):
            fr = render_frame_fn(i)
            proc.stdin.write(fr.tobytes())
            if log_every and ((i + 1) % log_every == 0 or i == n_frames - 1):
                print(f"Rendered {i + 1}/{n_frames} frames ({time.time() - t0:.1f}s)", flush=True)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed ({rc}):\n{err}")
        print(f"Exported {out_path} in {time.time() - t0:.1f}s")
        return out_path

    @staticmethod
    def remux_audio(video_path, audio_path, out_path=None):
        """Replace audio track in an existing MP4 with zero video re-encoding (-c:v copy)."""
        target = out_path or video_path
        tmp_path = target + ".remux_tmp.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path, "-i", audio_path,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest",
            tmp_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg remux failed:\n{res.stderr}")
        os.replace(tmp_path, target)
        return target
