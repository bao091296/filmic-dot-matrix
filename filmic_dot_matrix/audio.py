"""
filmic_dot_matrix.audio — Pure Organic Nature Ambience Synthesizer (Seamless Stereo Loop).

Audio Rules Enforced:
  - ZERO synth music, ZERO chord pads, ZERO metallic bells, ZERO percussive plops/clicks ("cạch cạch").
  - 100% pure periodic organic environment sounds: gentle lakeside water lapping, whispering breeze &
    foliage rustle, soft distant woodland birdsong with airy lakeside reflection, gentle water ripples.
  - Calm relaxing loudness (tanh soft ceiling ~0.42, silky 5.4kHz warm LPF -> never roaring storm static!).
"""

import math
import os
import wave

import numpy as np


class NatureAudioEngine:
    """Modular seamless stereo nature ambience builder for relaxing dot-matrix loops."""

    def __init__(self, duration=24.0, sr=44100, seed=20261224):
        self.duration = float(duration)
        self.sr = int(sr)
        self.n = int(round(self.sr * self.duration))
        self.rng = np.random.default_rng(seed)
        self.t = np.arange(self.n, dtype=np.float64) / float(self.sr)
        self.tau = 2.0 * math.pi * self.t / self.duration
        self.buf = np.zeros((self.n, 2), dtype=np.float64)

    def periodic_band_noise(self, f_lo, f_hi, slope=0.70):
        w = self.rng.standard_normal(self.n)
        spec = np.fft.rfft(w)
        freqs = np.fft.rfftfreq(self.n, 1.0 / self.sr)
        f_safe = np.maximum(freqs, 1.0)
        mask = 1.0 / (f_safe ** slope)
        if f_lo > 0:
            mask *= 1.0 / (1.0 + (f_lo / f_safe) ** 4)
        if f_hi > 0:
            mask *= 1.0 / (1.0 + (f_safe / f_hi) ** 4)
        mask[0] = 0.0
        out = np.fft.irfft(spec * mask, n=self.n)
        return out / max(np.std(out), 1e-6)

    def add_lake_water(self, envelope=1.0, level=1.0):
        """Add calm lakeside lapping water & gentle shoreline pebble ripples."""
        body_l = self.periodic_band_noise(110.0, 620.0, slope=0.65)
        body_r = self.periodic_band_noise(120.0, 650.0, slope=0.65)
        lap_l = self.periodic_band_noise(750.0, 3200.0, slope=0.55)
        lap_r = self.periodic_band_noise(780.0, 3300.0, slope=0.55)
        surge_l = 0.50 + 0.30 * np.sin(4.0 * self.tau + 0.2) + 0.20 * np.sin(7.0 * self.tau + 1.4)
        surge_r = 0.50 + 0.30 * np.sin(4.0 * self.tau + 1.1) + 0.20 * np.sin(6.0 * self.tau + 2.3)
        self.buf[:, 0] += (body_l * 0.022 * (0.72 + 0.28 * surge_l) + lap_l * 0.011 * (np.clip(surge_l, 0, 1) ** 2.1)) * envelope * level
        self.buf[:, 1] += (body_r * 0.022 * (0.72 + 0.28 * surge_r) + lap_r * 0.011 * (np.clip(surge_r, 0, 1) ** 2.1)) * envelope * level

    def add_breeze_and_leaves(self, wind_env=1.0, leaf_env=1.0, level=1.0):
        """Add whispering lakeside breeze + organic foliage rustle synced to 5-cycle wind gusts."""
        gust_l = 0.56 + 0.24 * np.sin(5.0 * self.tau + 0.4) + 0.16 * np.sin(3.0 * self.tau + 1.8)
        gust_r = 0.56 + 0.24 * np.sin(5.0 * self.tau + 0.9) + 0.16 * np.sin(3.0 * self.tau + 2.4)
        air_l = self.periodic_band_noise(160.0, 580.0, slope=0.90)
        air_r = self.periodic_band_noise(170.0, 610.0, slope=0.90)
        leaf_l = self.periodic_band_noise(1100.0, 3400.0, slope=0.75)
        leaf_r = self.periodic_band_noise(1180.0, 3500.0, slope=0.75)
        self.buf[:, 0] += (air_l * 0.014 * wind_env * (0.62 + 0.38 * gust_l) + leaf_l * 0.010 * leaf_env * (np.clip(gust_l, 0, 1) ** 1.7)) * level
        self.buf[:, 1] += (air_r * 0.014 * wind_env * (0.62 + 0.38 * gust_r) + leaf_r * 0.010 * leaf_env * (np.clip(gust_r, 0, 1) ** 1.7)) * level

    def add_event_with_echo(self, t_sec, sig, pan=0.5, gain=0.02):
        gl = gain * math.cos(pan * math.pi * 0.5)
        gr = gain * math.sin(pan * math.pi * 0.5)
        for delay, atten, flip in [(0.0, 1.0, False), (0.095, 0.24, True), (0.210, 0.10, False)]:
            i0 = int(round((t_sec + delay) * self.sr))
            idx = (i0 + np.arange(len(sig))) % self.n
            self.buf[idx, 0] += sig * (gr if flip else gl) * atten
            self.buf[idx, 1] += sig * (gl if flip else gr) * atten

    def _bird_note(self, f0, fp, f1, dur, vib_hz=0.0, vib_depth=0.0):
        t = np.arange(int(dur * self.sr)) / float(self.sr)
        u = t / max(dur, 1e-4)
        freq = (1.0 - u) ** 2 * f0 + 2.0 * (1.0 - u) * u * fp + (u ** 2) * f1
        if vib_hz > 0:
            freq = freq + vib_depth * np.sin(2.0 * math.pi * vib_hz * t)
        phase = 2.0 * math.pi * np.cumsum(freq) / self.sr
        env = (np.sin(math.pi * u) ** 1.45) * (1.0 - 0.18 * u)
        return (np.sin(phase) + 0.14 * np.sin(2.0 * phase)) * env

    def add_birdsong(self, t_sec, species="robin", pan=0.65, gain=0.020):
        """Place a gentle distant songbird phrase ('robin', 'warbler', or 'finch') with lakeside echo."""
        if species == "warbler":
            out = np.zeros(int(0.85 * self.sr), dtype=np.float64)
            for t0, f0, fp, f1, d, vh, vd, g in [
                (0.00, 2950, 3650, 3300, 0.19, 16.0, 90.0, 0.85),
                (0.24, 3400, 4050, 3550, 0.22, 20.0, 120.0, 1.00),
                (0.51, 3250, 3500, 2850, 0.28, 14.0, 75.0, 0.72),
            ]:
                s = self._bird_note(f0, fp, f1, d, vh, vd) * g
                i0 = int(round(t0 * self.sr))
                out[i0 : i0 + len(s)] += s
        elif species == "finch":
            out = np.zeros(int(0.48 * self.sr), dtype=np.float64)
            n1 = self._bird_note(3800, 4420, 3950, 0.13, 24.0, 90.0) * 0.80
            n2 = self._bird_note(3950, 4620, 4050, 0.15, 22.0, 100.0) * 0.95
            out[: len(n1)] += n1
            i2 = int(round(0.21 * self.sr))
            out[i2 : i2 + len(n2)] += n2
        else:
            out = np.zeros(int(0.56 * self.sr), dtype=np.float64)
            n1 = self._bird_note(2550, 3280, 3050, 0.18, 12.0, 55.0) * 0.90
            n2 = self._bird_note(2850, 3680, 3420, 0.24, 15.0, 80.0) * 1.00
            out[: len(n1)] += n1
            i2 = int(round(0.25 * self.sr))
            out[i2 : i2 + len(n2)] += n2
        self.add_event_with_echo(t_sec, out, pan=pan, gain=gain)

    def add_soft_water_ripple(self, t_sec, pan=0.45, gain=0.018):
        """Add a soft distant fish surface ripple (45ms smooth onset — ZERO sharp click!)."""
        nt = int(0.65 * self.sr)
        t = np.arange(nt) / float(self.sr)
        w = self.rng.standard_normal(nt)
        freqs = np.fft.rfftfreq(nt, 1.0 / self.sr)
        f_safe = np.maximum(freqs, 1.0)
        filt = (1.0 / (1.0 + (550.0 / f_safe) ** 3)) * (1.0 / (1.0 + (f_safe / 2600.0) ** 3))
        filt[0] = 0.0
        sig = np.fft.irfft(np.fft.rfft(w) * filt, n=nt)
        sig = (sig / max(np.std(sig), 1e-6)) * (1.0 - np.exp(-t / 0.045)) * np.exp(-t / 0.16)
        self.add_event_with_echo(t_sec, sig, pan=pan, gain=gain)

    def export_wav(self, out_path, lpf_hz=5400.0, ceiling=0.42):
        """Apply silky warm LPF + calm ambient loudness limiter and write 16-bit stereo WAV."""
        out = self.buf.copy()
        freqs = np.fft.rfftfreq(self.n, 1.0 / self.sr)
        lpf = 1.0 / (1.0 + (freqs / lpf_hz) ** 4)
        for ch in range(2):
            out[:, ch] = np.fft.irfft(np.fft.rfft(out[:, ch]) * lpf, n=self.n)
        out = np.tanh(out * 2.1) * ceiling
        pcm = np.clip(out * 32767.0, -32768, 32767).astype(np.int16)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with wave.open(out_path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(self.sr)
            wf.writeframes(pcm.tobytes())
        return out_path
