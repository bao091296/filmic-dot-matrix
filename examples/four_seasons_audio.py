"""
make_4seasons_audio.py — Pure 100% Organic Nature Ambience (24.0s seamless stereo loop).
ZERO background music, ZERO synth pads, ZERO bells, ZERO percussive clicks!

Natural 4-season lakeside soundscape synced to the visual loop:
  - Spring (0-6s): gentle lakeside water lapping & shoreline pebble trickle, soft warm breeze in fresh birch leaves,
    peaceful distant morning birdsong with airy lakeside echo, soft gentle water ripple on fish leaps.
  - Summer (6-12s): lush warm breeze rustling full birch canopy, calm sunlit water lapping, soft afternoon birdsong.
  - Autumn (12-18s): brisker cool breeze rustling crisp dry birch leaves, slower calm water fading as frost sets in.
  - Winter (18-24s): hushed crisp winter wind drifting across frozen ice & bare twigs, gentle airy snow-hush,
    seamlessly thawing back into gentle water ripples & spring breeze at 22.5-24.0s -> 00:00!
"""

import math
import os
import wave
import numpy as np

SR = 44100
DURATION = 24.0
N = int(round(SR * DURATION))
OUT_WAV = "/Users/baosmacbook/christmas-loops/exports/four_seasons_audio.wav"


def make_periodic_band_noise(n, f_lo, f_hi, rng, slope=0.5):
    """Exact-looping periodic filtered noise (slope=0.5 -> warm pink-ish natural character)."""
    w = rng.standard_normal(n)
    spec = np.fft.rfft(w)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    f_safe = np.maximum(freqs, 1.0)
    mask = 1.0 / (f_safe ** slope)
    if f_lo > 0:
        mask *= 1.0 / (1.0 + (f_lo / f_safe) ** 4)
    if f_hi > 0:
        mask *= 1.0 / (1.0 + (f_safe / f_hi) ** 4)
    mask[0] = 0.0
    out = np.fft.irfft(spec * mask, n=n)
    return out / max(np.std(out), 1e-6)


def add_event_with_lake_echo(buf, t_sec, sig, pan, gain):
    """Place a natural sound in stereo with soft distant lakeside air reflections (zero dry harshness)."""
    gl = gain * math.cos(pan * math.pi * 0.5)
    gr = gain * math.sin(pan * math.pi * 0.5)
    for delay, atten, flip in [(0.0, 1.0, False), (0.095, 0.24, True), (0.210, 0.10, False)]:
        i0 = int(round((t_sec + delay) * SR))
        idx = (i0 + np.arange(len(sig))) % N
        if flip:
            buf[idx, 0] += sig * gr * atten
            buf[idx, 1] += sig * gl * atten
        else:
            buf[idx, 0] += sig * gl * atten
            buf[idx, 1] += sig * gr * atten


def synth_soft_water_ripple(rng):
    """Soft distant fish surface ripple — smooth 45ms onset (NO sharp plop/click!)."""
    dur = 0.65
    nt = int(dur * SR)
    t = np.arange(nt) / float(SR)
    w = rng.standard_normal(nt)
    spec = np.fft.rfft(w)
    freqs = np.fft.rfftfreq(nt, 1.0 / SR)
    f_safe = np.maximum(freqs, 1.0)
    filt = (1.0 / (1.0 + (550.0 / f_safe) ** 3)) * (1.0 / (1.0 + (f_safe / 2600.0) ** 3))
    filt[0] = 0.0
    n_s = np.fft.irfft(spec * filt, n=nt)
    n_s = n_s / max(np.std(n_s), 1e-6)
    # Gentle smooth swell (zero transient click!)
    env = (1.0 - np.exp(-t / 0.045)) * np.exp(-t / 0.16)
    return n_s * env


def synth_bird_note(f_start, f_peak, f_end, dur, vib_hz=0.0, vib_depth=0.0):
    """Single natural smooth bird syllable with gentle harmonic warmth."""
    nt = int(dur * SR)
    t = np.arange(nt) / float(SR)
    u = t / max(dur, 1e-4)
    # Smooth quadratic pitch glide: f_start -> f_peak -> f_end
    freq = (1.0 - u) ** 2 * f_start + 2.0 * (1.0 - u) * u * f_peak + (u ** 2) * f_end
    if vib_hz > 0.0:
        freq = freq + vib_depth * np.sin(2.0 * math.pi * vib_hz * t)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    # Silky Hann-like envelope (zero clicks!)
    env = (np.sin(math.pi * u) ** 1.45) * (1.0 - 0.18 * u)
    sig = np.sin(phase) + 0.14 * np.sin(2.0 * phase)
    return sig * env


def synth_warbler_phrase():
    """Gentle natural morning woodland warbler (3 delicate connected notes)."""
    dur = 0.85
    out = np.zeros(int(dur * SR), dtype=np.float64)
    notes = [
        (0.00, 2950, 3650, 3300, 0.19, 16.0, 90.0, 0.85),
        (0.24, 3400, 4050, 3550, 0.22, 20.0, 120.0, 1.00),
        (0.51, 3250, 3500, 2850, 0.28, 14.0, 75.0, 0.72),
    ]
    for t0, f0, fp, f1, d, vh, vd, g in notes:
        s = synth_bird_note(f0, fp, f1, d, vh, vd) * g
        i0 = int(round(t0 * SR))
        out[i0 : i0 + len(s)] += s
    return out


def synth_robin_call():
    """Sweet distant lakeside robin 2-note rising call."""
    dur = 0.56
    out = np.zeros(int(dur * SR), dtype=np.float64)
    n1 = synth_bird_note(2550, 3280, 3050, 0.18, 12.0, 55.0) * 0.90
    n2 = synth_bird_note(2850, 3680, 3420, 0.24, 15.0, 80.0) * 1.00
    out[: len(n1)] += n1
    i2 = int(round(0.25 * SR))
    out[i2 : i2 + len(n2)] += n2
    return out


def synth_finch_chirps():
    """Soft airy distant twin chirps from the birch canopy."""
    dur = 0.48
    out = np.zeros(int(dur * SR), dtype=np.float64)
    n1 = synth_bird_note(3800, 4420, 3950, 0.13, 24.0, 90.0) * 0.80
    n2 = synth_bird_note(3950, 4620, 4050, 0.15, 22.0, 100.0) * 0.95
    out[: len(n1)] += n1
    i2 = int(round(0.21 * SR))
    out[i2 : i2 + len(n2)] += n2
    return out


def main():
    rng = np.random.default_rng(20261224)
    buf = np.zeros((N, 2), dtype=np.float64)
    t_arr = np.arange(N) / float(SR)
    tau = 2.0 * math.pi * t_arr / DURATION

    # Smooth seasonal envelopes across 24.0s seamless loop
    def s_env(center, flat=2.0, trans=2.0):
        d = np.abs((t_arr - center + 12.0) % 24.0 - 12.0)
        return np.where(d <= flat, 1.0, np.where(d >= flat + trans, 0.0, 0.5 * (1.0 + np.cos(math.pi * (d - flat) / trans))))

    w_sp = s_env(3.0)
    w_su = s_env(9.0)
    w_au = s_env(15.0)
    w_wi = s_env(21.0)
    # Liquid water present in Spring/Summer/Autumn, smoothly quieting as the lake freezes (17.2..19.4s) & returning on thaw (22.3..0.6s)
    liq = np.clip(1.0 - w_wi, 0.0, 1.0) ** 1.15

    # ── 1. GENTLE LAKESIDE WATER LAPPING ("tiếng mặt hồ rì rào") ─────────────
    # Warm low-mid water body
    water_body_l = make_periodic_band_noise(N, 110.0, 620.0, rng, slope=0.65)
    water_body_r = make_periodic_band_noise(N, 120.0, 650.0, rng, slope=0.65)
    # Delicate shoreline pebble trickle & ripple shimmer
    water_lap_l = make_periodic_band_noise(N, 750.0, 3200.0, rng, slope=0.55)
    water_lap_r = make_periodic_band_noise(N, 780.0, 3300.0, rng, slope=0.55)

    # Organic asynchronous left/right wave surges (integer cycles -> 100% seamless loop!)
    surge_l = 0.50 + 0.30 * np.sin(4.0 * tau + 0.2) + 0.20 * np.sin(7.0 * tau + 1.4)
    surge_r = 0.50 + 0.30 * np.sin(4.0 * tau + 1.1) + 0.20 * np.sin(6.0 * tau + 2.3)
    lap_crest_l = np.clip(surge_l, 0.0, 1.0) ** 2.1
    lap_crest_r = np.clip(surge_r, 0.0, 1.0) ** 2.1

    buf[:, 0] += (water_body_l * 0.022 * (0.72 + 0.28 * surge_l) + water_lap_l * 0.011 * lap_crest_l) * liq
    buf[:, 1] += (water_body_r * 0.022 * (0.72 + 0.28 * surge_r) + water_lap_r * 0.011 * lap_crest_r) * liq

    # ── 2. NATURAL BREEZE & RUSTLING BIRCH LEAVES ("tiếng gió xào xạc nhẹ") ──
    # Synced gently with the tree wind sway (5 & 9 cycles / 24s)
    gust_l = 0.56 + 0.24 * np.sin(5.0 * tau + 0.4) + 0.16 * np.sin(3.0 * tau + 1.8)
    gust_r = 0.56 + 0.24 * np.sin(5.0 * tau + 0.9) + 0.16 * np.sin(3.0 * tau + 2.4)

    # Open airy lakeside breeze (whisper-soft in Spring/Summer, gently breezier in Autumn & Winter — NEVER stormy!)
    air_wind_l = make_periodic_band_noise(N, 160.0, 580.0, rng, slope=0.90)
    air_wind_r = make_periodic_band_noise(N, 170.0, 610.0, rng, slope=0.90)
    wind_amp = 0.012 * w_sp + 0.011 * w_su + 0.020 * w_au + 0.026 * w_wi
    buf[:, 0] += air_wind_l * wind_amp * (0.62 + 0.38 * gust_l)
    buf[:, 1] += air_wind_r * wind_amp * (0.62 + 0.38 * gust_r)

    # Birch leaf rustle (delicate leafy whisper in Spring/Summer, soft papery rustle in Autumn, silent when bare!)
    leaf_rustle_l = make_periodic_band_noise(N, 1100.0, 3400.0, rng, slope=0.75)
    leaf_rustle_r = make_periodic_band_noise(N, 1180.0, 3500.0, rng, slope=0.75)
    foliage_amp = 0.008 * w_sp + 0.009 * w_su + 0.018 * w_au + 0.002 * w_wi
    buf[:, 0] += leaf_rustle_l * foliage_amp * (np.clip(gust_l, 0.0, 1.0) ** 1.7)
    buf[:, 1] += leaf_rustle_r * foliage_amp * (np.clip(gust_r, 0.0, 1.0) ** 1.7)

    # Winter hushed cold air drift over open ice & snow (17.5..23.8s, super gentle)
    winter_air_l = make_periodic_band_noise(N, 340.0, 1350.0, rng, slope=0.85)
    winter_air_r = make_periodic_band_noise(N, 370.0, 1420.0, rng, slope=0.85)
    buf[:, 0] += winter_air_l * (0.014 * w_wi) * (0.58 + 0.42 * gust_l)
    buf[:, 1] += winter_air_r * (0.014 * w_wi) * (0.58 + 0.42 * gust_r)

    # ── 3. SOFT DISTANT FISH WATER RIPPLES (NO SHARP CLICK!) ─────────────────
    rip = synth_soft_water_ripple(rng)
    for tf, pan in [(2.32, 0.45), (5.08, 0.30), (8.62, 0.46)]:
        add_event_with_lake_echo(buf, tf, rip, pan=pan, gain=0.018)

    # ── 4. PEACEFUL DISTANT WOODLAND BIRDSONG (Spring & Summer) ──────────────
    warbler = synth_warbler_phrase()
    robin = synth_robin_call()
    finch = synth_finch_chirps()

    # Spring (0-6s): gentle peaceful morning birdsong across the lakeside trees
    add_event_with_lake_echo(buf, 0.75, robin, pan=0.72, gain=0.022)
    add_event_with_lake_echo(buf, 2.65, warbler, pan=0.28, gain=0.020)
    add_event_with_lake_echo(buf, 4.55, finch, pan=0.78, gain=0.016)

    # Summer (6-12s): relaxed warm sunlit birdsong in the birch canopy
    add_event_with_lake_echo(buf, 7.10, warbler, pan=0.68, gain=0.018)
    add_event_with_lake_echo(buf, 9.85, robin, pan=0.32, gain=0.016)

    # Early Autumn (12-14s): one last soft distant farewell bird before autumn breeze takes over
    add_event_with_lake_echo(buf, 12.60, finch, pan=0.26, gain=0.011)

    # Late Winter thaw (23.1s): one faint distant spring bird returning as ice melts -> loops cleanly into Spring!
    add_event_with_lake_echo(buf, 23.10, robin, pan=0.74, gain=0.013)

    # Silky warm natural LPF (softens digital air hiss) + calm relaxing ambient loudness (NO brickwall loudness boost!)
    for ch in range(2):
        sp = np.fft.rfft(buf[:, ch])
        freqs = np.fft.rfftfreq(N, 1.0 / SR)
        lpf = 1.0 / (1.0 + (freqs / 5400.0) ** 4)
        buf[:, ch] = np.fft.irfft(sp * lpf, n=N)

    # Calm relaxing volume (gentle headroom, never loud roaring static!)
    buf = np.tanh(buf * 2.1) * 0.42

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype(np.int16)
    os.makedirs(os.path.dirname(OUT_WAV), exist_ok=True)
    with wave.open(OUT_WAV, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Saved pure nature 24.0s stereo audio -> {OUT_WAV} ({os.path.getsize(OUT_WAV)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
