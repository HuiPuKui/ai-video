#!/usr/bin/env python3
"""EP04 Full 74.2s Pure-Orchestral Beat-Locked Master Audio & Timeline (2,226 frames @ 30fps).

- ZERO AI voiceover! Pure Grieg 'In the Hall of the Mountain King' (ear-verified raw 75.13s -> 145.20s = 70.07s)
  including ALL 12 accelerating phrases + ALL 7 coda cymbal smashes + 3s timpani drumroll + FINAL GRAND BANG!
- Followed by 4.13s DEAD SILENCE punchline ending (69.80s..74.20s): crisp '叮!' + zap + comical '啪叽!' collapse + thumb taps!
- Outputs:
  * audio/ep04_full_master.m4a (mastered -14.0 LUFS, TP <= -1.2 dBFS)
  * src/timeline_full.json (complete frame-exact shot cuts, HUD stages, location pills, speech bubbles, comic pops, subtitles!)
"""
import json
import math
import subprocess
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / 'audio'
SRC_DIR = ROOT / 'src'
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

HALL_MP3 = ROOT.parent / 'ep01-phone-heat' / 'audio' / 'bgm' / 'hall_of_the_mountain_king.mp3'
OUT_WAV = AUDIO_DIR / 'ep04_full_master.wav'
OUT_M4A = AUDIO_DIR / 'ep04_full_master.m4a'
OUT_CHECK_END = AUDIO_DIR / 'ep04_end_check.mp3'
TIMELINE_PATH = SRC_DIR / 'timeline_full.json'

SR = 48000
FPS = 30
HALL_START_S = 75.13
HALL_PLAY_S = 69.85    # Stops cleanly right after final grand crash decay (144.98s -> dead silence at 69.85s!)
TOTAL_FRAMES = 2226    # 74.20s exact!
TOTAL_DUR_S = TOTAL_FRAMES / float(FPS)


def decode_stereo_48k(path: Path, start_s: float, dur_s: float) -> np.ndarray:
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error',
        '-ss', f'{start_s:.4f}', '-t', f'{dur_s:.4f}',
        '-i', str(path),
        '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-',
    ])
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def write_wav_stereo(path: Path, audio: np.ndarray):
    pcm = (np.clip(audio, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def bandpass(x: np.ndarray, lo_hz: float, hi_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    h_lo = 1.0 / np.sqrt(1.0 + (max(lo_hz, 15.0) / np.maximum(freqs, 1.0)) ** 4)
    h_hi = 1.0 / np.sqrt(1.0 + (freqs / max(hi_hz, 60.0)) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * h_lo * h_hi, n=len(x)).astype(np.float32)


def add_stereo(buf: np.ndarray, t_s: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0):
    i0 = int(round(t_s * SR))
    if i0 < 0 or i0 >= len(buf):
        return
    if sig.ndim == 2:
        st = sig * gain
    else:
        gL = gain * math.sqrt(0.5 * (1.0 - pan))
        gR = gain * math.sqrt(0.5 * (1.0 + pan))
        st = np.stack([sig * gL, sig * gR], axis=1)
    n = min(len(st), len(buf) - i0)
    if n > 0:
        buf[i0 : i0 + n] += st[:n]


# ===== RICH TACTILE SFX SYNTHESIS LIBRARY =====
def synth_footstep(seed=1, soft=True):
    dur = 0.09
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)
    th = np.sin(2 * np.pi * (140 * np.exp(-t * 35) + 55) * t) * np.exp(-t * 38)
    sc = bandpass(rng.standard_normal(len(t)).astype(np.float32), 600, 3200) * np.exp(-t * 45)
    return (th * (0.45 if soft else 0.72) + sc * 0.28).astype(np.float32)


def synth_swipe(pitch=1.0):
    dur = 0.12
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(int(pitch * 100) + 11)
    n = bandpass(rng.standard_normal(len(t)).astype(np.float32), 1400 * min(pitch, 1.8), 7200)
    f = (440 + 960 * (t / dur)) * min(pitch, 1.8)
    chirp = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.36
    return ((n * 0.44 + chirp) * (np.sin(np.pi * t / dur) ** 1.3) * 0.78).astype(np.float32)


def synth_x2_chime(level=1):
    dur = 0.22
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    base = min(1450.0, 587.33 * (1.10 ** (level - 1)))
    f1 = base * (1.0 + 0.05 * np.exp(-t * 30))
    f2 = base * 1.50
    s1 = (np.sin(2 * np.pi * f1 * t) + 0.3 * np.sin(4 * np.pi * f1 * t)) * np.exp(-t * 22) * (t < 0.08)
    t2 = np.maximum(0.0, t - 0.052)
    s2 = (np.sin(2 * np.pi * f2 * t2) + 0.25 * np.sin(4 * np.pi * f2 * t2)) * np.exp(-t2 * 16) * (t >= 0.052)
    return ((s1 * 0.55 + s2 * 0.65) * 0.72).astype(np.float32)


def synth_tv_zap(dur=0.45, intensity=1.0, seed=42):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)
    snow = bandpass(rng.standard_normal(n).astype(np.float32), 1800, 11500)
    buzz = 0.55 * np.sign(np.sin(2 * np.pi * (95 + 45 * np.sin(2 * np.pi * 24 * t)) * t)) + 0.45 * np.sin(2 * np.pi * 210 * t)
    sparks = bandpass(((rng.random(n) > 0.9965).astype(np.float32) * rng.choice([-1.0, 1.0], size=n)).astype(np.float32), 2500, 10000) * 8.0
    env = np.minimum(1.0, t / 0.012) * np.exp(-t * (4.0 / max(0.32, dur)))
    return (np.tanh((snow * 0.72 + buzz * 0.24 + sparks * 0.55) * env * intensity * 1.4) * 0.72).astype(np.float32)


def synth_wobble(dur=0.36, up=True):
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f0, f1 = (190.0, 390.0) if up else (360.0, 175.0)
    f = f0 + (f1 - f0) * (t / dur) + 38.0 * np.sin(2 * np.pi * 16.0 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return ((0.68 * np.sin(ph) + 0.28 * np.sin(2 * ph)) * (np.sin(np.pi * t / dur) ** 0.7) * 0.44).astype(np.float32)


def synth_slam_slide(heavy=1.0):
    dur = 0.58
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(707)
    sub = np.sin(2 * np.pi * np.cumsum(42.0 + 135.0 * np.exp(-t * 28.0)) / SR) * np.exp(-t * 14.0)
    slap = bandpass(rng.standard_normal(len(t)).astype(np.float32), 500, 4800) * np.exp(-t * 42.0)
    sl = bandpass(rng.standard_normal(len(t)).astype(np.float32), 900, 3600) * np.clip((t - 0.05) / 0.06, 0, 1) * np.exp(-np.maximum(0, t - 0.08) * 5.2) * 0.34
    return (np.tanh((sub * 1.15 + slap * 0.85 + sl) * 1.35 * heavy) * 0.86).astype(np.float32)


def synth_phone_clatter():
    dur = 0.72
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(909)
    sig = np.zeros_like(t)
    for bt, amp, pt in [(0.0, 1.0, 1.0), (0.125, 0.55, 1.15), (0.21, 0.28, 1.28)]:
        dt = np.maximum(0.0, t - bt)
        m = (t >= bt)
        sig += (np.sin(2*np.pi*1650*pt*dt)*np.exp(-dt*95) + 0.7*np.sin(2*np.pi*680*pt*dt)*np.exp(-dt*65)) * m * amp
    sl = bandpass(rng.standard_normal(len(t)).astype(np.float32), 1400, 5200)
    sig += sl * np.clip((t - 0.16) / 0.06, 0, 1) * np.exp(-np.maximum(0, t - 0.22) * 4.5) * 0.22
    return (np.tanh(sig * 1.4) * 0.68).astype(np.float32)


def synth_hover_buzz(dur=2.2, f_base=110.0, sweep_up=True):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(515)
    f = f_base * (1.0 + (0.65 if sweep_up else 0.15) * (t / dur)) + 16.0 * np.sin(2 * np.pi * 18 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    hum = 0.45 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.15 * np.sign(np.sin(ph))
    whir = bandpass(rng.standard_normal(n).astype(np.float32), 1600, 7500) * 0.25
    env = np.minimum(1.0, t / 0.12) * np.minimum(1.0, (dur - t) / 0.18)
    return (np.tanh((hum + whir) * env * 1.1) * 0.48).astype(np.float32)


def synth_whoosh_pass(dur=0.65):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(818)
    noise = bandpass(rng.standard_normal(n).astype(np.float32), 350, 4200)
    f_dop = 480.0 - 280.0 * (t / dur)
    dop = np.sin(2 * np.pi * np.cumsum(f_dop) / SR) * 0.35
    env = np.sin(np.pi * t / dur) ** 1.6
    mono = (noise * 0.72 + dop) * env * 0.80
    pan = np.linspace(-0.85, 0.85, n, dtype=np.float32)
    return np.stack([mono * np.sqrt(0.5 * (1 - pan)), mono * np.sqrt(0.5 * (1 + pan))], axis=1).astype(np.float32)


def synth_charge_up():
    dur = 0.55
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = 280.0 * (4.5 ** (t / dur))
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (dur - t) / 0.08)
    return ((0.65 * np.sin(ph) + 0.35 * np.sin(2 * ph)) * env * 0.65).astype(np.float32)


def synth_nuclear_boom(dur=1.9):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(999)
    sub = np.sin(2 * np.pi * np.cumsum(26.0 + 175.0 * np.exp(-t * 5.2)) / SR) * np.exp(-t * 1.8)
    crackle = bandpass(rng.standard_normal(n).astype(np.float32), 1400, 9800) * np.exp(-t * 2.5)
    return (np.tanh((sub * 1.35 + crackle * 0.65) * 1.5) * 0.92).astype(np.float32)


def synth_rocket_launch(dur=2.4):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(1122)
    roar = bandpass(rng.standard_normal(n).astype(np.float32), 120, 3800)
    whine = np.sin(2 * np.pi * np.cumsum(220.0 + 680.0 * (t / dur)) / SR) * 0.25
    env = np.minimum(1.0, t / 0.15) * np.minimum(1.0, (dur - t) / 0.35)
    return (np.tanh((roar * 0.78 + whine) * env * 1.35) * 0.72).astype(np.float32)


def synth_ting_pebble():
    dur = 0.22
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    s = np.sin(2 * np.pi * 2450 * t) * np.exp(-t * 26) + 0.5 * np.sin(2 * np.pi * 4900 * t) * np.exp(-t * 36)
    return (s * 0.78).astype(np.float32)


def synth_boing_hop():
    dur = 0.26
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = 240.0 + 380.0 * (1.0 - np.exp(-t * 18.0))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10.0) * 0.55).astype(np.float32)


def soft_knee_limit(x: np.ndarray, knee: float = 0.78, ceiling: float = 0.95) -> np.ndarray:
    ax = np.abs(x)
    head = ceiling - knee
    over = np.maximum(0.0, ax - knee)
    return np.sign(x) * np.where(ax <= knee, ax, knee + head * np.tanh(over / head))


def main():
    n_samples = int(math.ceil(TOTAL_DUR_S * SR))
    bgm = np.zeros((n_samples, 2), dtype=np.float32)
    hall_raw = decode_stereo_48k(HALL_MP3, HALL_START_S, HALL_PLAY_S)
    # Musical dynamic leveling so early pizzicato/strings are rich & full while climax brass still roars!
    n_h = min(len(hall_raw), n_samples)
    h_seg = hall_raw[:n_h].copy()
    # Gentle smooth gain curve (boost quiet early 0..21s gently by +3.5dB so it never sounds thin!)
    t_h = np.linspace(0.0, HALL_PLAY_S, n_h, dtype=np.float32)
    gain_curve = np.interp(t_h, [0.0, 14.2, 21.0, 42.0, 64.5, 69.85], [1.65, 1.38, 1.05, 0.95, 1.05, 1.10]).astype(np.float32)
    h_seg *= gain_curve[:, None]
    rms_h = float(np.sqrt(np.mean(h_seg ** 2))) + 1e-6
    h_seg *= (0.210 / rms_h)
    h_seg[: int(0.025 * SR)] *= np.linspace(0.0, 1.0, int(0.025 * SR))[:, None]
    h_seg[-int(0.18 * SR) :] *= np.linspace(1.0, 0.0, int(0.18 * SR))[:, None]
    bgm[:n_h] = h_seg

    sfx = np.zeros((n_samples, 2), dtype=np.float32)

    # ===== ACT 1 (0.00s..14.21s, f=0..426) =====
    add_stereo(sfx, 0.25, synth_footstep(1, True), 0.55, -0.15)
    add_stereo(sfx, 0.72, synth_footstep(2, True), 0.58, 0.15)
    add_stereo(sfx, 0.87, synth_tv_zap(0.22, 0.35, 10), 0.45, -0.2)
    # Swipe #1 (1.86s, f=56)
    add_stereo(sfx, 1.76, synth_swipe(1.0), 0.72, 0.15)
    add_stereo(sfx, 1.86, synth_x2_chime(1), 0.78)
    add_stereo(sfx, 1.88, synth_tv_zap(0.55, 0.88, 21), 0.82)
    # S02 walk + Swipe #2 (5.57s, f=167) + rubber wobbles
    for ts, sd, pn in [(3.92, 3, -0.18), (4.42, 4, 0.18), (4.92, 5, -0.15)]:
        add_stereo(sfx, ts, synth_footstep(sd, False), 0.52, pn)
    add_stereo(sfx, 5.47, synth_swipe(1.12), 0.78, 0.12)
    add_stereo(sfx, 5.57, synth_x2_chime(2), 0.82)
    add_stereo(sfx, 5.59, synth_tv_zap(0.60, 1.02, 33), 0.88)
    add_stereo(sfx, 5.82, synth_wobble(0.36, False), 0.68, -0.35)
    add_stereo(sfx, 6.32, synth_wobble(0.36, True), 0.72, 0.35)
    add_stereo(sfx, 6.82, synth_wobble(0.36, False), 0.70, -0.30)
    # S03 Swipe #3 (7.50s) + knee slam (7.78s) + phone bounce/slide (8.13s)
    add_stereo(sfx, 7.40, synth_swipe(1.25), 0.82, 0.10)
    add_stereo(sfx, 7.50, synth_x2_chime(3), 0.86)
    add_stereo(sfx, 7.52, synth_tv_zap(0.65, 1.15, 44), 0.90)
    add_stereo(sfx, 7.78, synth_slam_slide(1.0), 0.98)
    add_stereo(sfx, 8.13, synth_phone_clatter(), 0.86, 0.22)
    add_stereo(sfx, 9.12, synth_tv_zap(0.45, 0.85, 55), 0.76, -0.12)
    # S04 Floor crawl build + Swipe #4 (12.52s) + x16 shock (13.26s)
    add_stereo(sfx, 10.90, synth_hover_buzz(1.55, 85.0, True), 0.62)
    add_stereo(sfx, 12.44, synth_swipe(1.38), 0.88)
    add_stereo(sfx, 12.52, synth_x2_chime(4), 0.95)
    add_stereo(sfx, 13.26, synth_tv_zap(0.85, 1.38, 88), 1.05)

    # ===== S05 (14.21s..21.05s): Roomba floor hover-drift + Shocked roommate! =====
    add_stereo(sfx, 14.25, synth_hover_buzz(3.10, 125.0, True), 0.72)
    add_stereo(sfx, 17.46, synth_whoosh_pass(0.75), 0.85)
    add_stereo(sfx, 18.20, synth_boing_hop(), 0.78, -0.35)  # roommate basin jump!
    add_stereo(sfx, 19.15, synth_swipe(1.45), 0.82, 0.25)
    add_stereo(sfx, 19.22, synth_x2_chime(5), 0.88)
    add_stereo(sfx, 19.24, synth_tv_zap(0.48, 1.0, 102), 0.80)

    # ===== S06 (21.05s..26.44s): Staircase tumble — NOSE-SWIPING 3 VIDEOS IN A ROW! =====
    add_stereo(sfx, 21.05, synth_slam_slide(1.1), 0.95)
    for idx_n, tn in enumerate([21.93, 22.73, 23.53]):
        add_stereo(sfx, tn - 0.08, synth_slam_slide(0.75), 0.72, -0.25 + 0.25 * idx_n)
        add_stereo(sfx, tn, synth_swipe(1.50 + 0.1 * idx_n), 0.86)
        add_stereo(sfx, tn + 0.04, synth_x2_chime(6 + idx_n), 0.92)
        add_stereo(sfx, tn + 0.06, synth_tv_zap(0.32, 0.95, 120 + idx_n), 0.75)
    add_stereo(sfx, 24.22, synth_slam_slide(1.05), 0.95)
    add_stereo(sfx, 24.65, synth_phone_clatter(), 0.88, 0.28)

    # ===== S07 (26.44s..30.96s): Campus track 120 km/h hover-drift past runner! =====
    add_stereo(sfx, 26.50, synth_hover_buzz(4.10, 155.0, True), 0.76)
    add_stereo(sfx, 28.10, synth_whoosh_pass(0.70), 1.05)
    add_stereo(sfx, 28.60, synth_swipe(1.62), 0.84)
    add_stereo(sfx, 28.68, synth_x2_chime(9), 0.90)

    # ===== S08 (30.96s..35.17s): E-scooter wireless supercharge! =====
    add_stereo(sfx, 31.10, synth_hover_buzz(3.80, 175.0, True), 0.74)
    add_stereo(sfx, 32.35, synth_tv_zap(0.60, 1.25, 201), 0.95)
    add_stereo(sfx, 32.60, synth_charge_up(), 0.98, 0.30)
    add_stereo(sfx, 33.25, synth_whoosh_pass(0.65), 0.95)

    # ===== S09 (35.17s..38.59s): City avenue shaking traffic lights! =====
    add_stereo(sfx, 35.20, synth_hover_buzz(3.20, 95.0, False), 0.82)
    add_stereo(sfx, 36.85, synth_swipe(1.70), 0.85)
    add_stereo(sfx, 36.93, synth_x2_chime(10), 0.92)

    # ===== S10..S11 (38.59s..48.34s): Tiny pebble -> TING! -> NUCLEAR SHOCKWAVE + SOUL LAUNCH! =====
    add_stereo(sfx, 41.95, synth_ting_pebble(), 1.10)
    add_stereo(sfx, 42.12, synth_nuclear_boom(2.0), 1.15)
    add_stereo(sfx, 42.18, synth_tv_zap(1.10, 1.55, 303), 1.05)
    add_stereo(sfx, 45.16, synth_rocket_launch(2.90), 0.95)

    # ===== S12 (48.34s..55.01s): Orbital static + space swipe! =====
    add_stereo(sfx, 48.40, synth_tv_zap(0.80, 1.10, 404), 0.82)
    add_stereo(sfx, 52.80, synth_swipe(1.75), 0.88)
    add_stereo(sfx, 52.88, synth_x2_chime(11), 0.94)

    # ===== S13..S14 (55.01s..65.00s): 7 CODA SMASHES -> Re-entry -> Crash back to dorm -> Recovery! =====
    add_stereo(sfx, 56.50, synth_whoosh_pass(0.75), 0.82)
    add_stereo(sfx, 58.67, synth_rocket_launch(2.60), 0.95)
    add_stereo(sfx, 61.10, synth_slam_slide(1.25), 1.08)   # Crash back into dorm!
    add_stereo(sfx, 62.54, synth_charge_up(), 0.78)        # Static clears cleanly!
    add_stereo(sfx, 63.55, synth_boing_hop(), 0.85, -0.15) # Happy jump 1
    add_stereo(sfx, 64.02, synth_boing_hop(), 0.88, 0.15)  # Happy jump 2

    # ===== S15..S16 (65.00s..69.80s): 3.5s Timpani Suspense -> FINAL GRAND BANG SWIPE! =====
    add_stereo(sfx, 65.50, synth_x2_chime(2), 0.72)        # Tempting phone notification lights up!
    add_stereo(sfx, 69.14, synth_swipe(1.25), 0.95)        # Treacherous thumb swipes on FINAL BANG!

    # ===== S17 (69.80s..74.20s): TOTAL DEAD SILENCE -> 叮! -> 滋啦! -> 啪叽! -> mechanical thumb taps! =====
    add_stereo(sfx, 70.05, synth_x2_chime(1), 0.92)        # Crisp lonely '叮!' in dead silence!
    add_stereo(sfx, 70.18, synth_tv_zap(0.55, 1.05, 777), 0.88)
    add_stereo(sfx, 70.48, synth_slam_slide(1.05), 1.02)   # Instant comical '啪叽!' flop back onto floor!
    # Mechanical thumb swipe taps in dead silence (71.75s, 72.55s, 73.35s) — comedic perfection!!
    for tk in (71.75, 72.55, 73.35):
        add_stereo(sfx, tk, synth_swipe(0.95), 0.65, 0.08)

    raw_mix = bgm * 1.00 + sfx * 0.86
    mix = soft_knee_limit(raw_mix, knee=0.78, ceiling=0.95)
    write_wav_stereo(OUT_WAV, mix)

    eq = (
        'highpass=f=32,'
        'equalizer=f=240:t=q:w=1.2:g=-1.2,'
        'equalizer=f=3200:t=q:w=1.2:g=1.8,'
        'highshelf=f=8500:g=1.5,'
        'loudnorm=I=-14.0:TP=-1.8:LRA=9,'
        'alimiter=limit=0.86:attack=3:release=45:level=disabled'
    )
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-i', str(OUT_WAV), '-af', eq, '-ar', str(SR), '-c:a', 'aac', '-b:a', '192k', str(OUT_M4A)],
        check=True,
    )
    # Export last 20s check clip (54s..74.2s) so we can verify the 7-smash climax + silent twist by ear!
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-ss', '54.0', '-i', str(OUT_M4A), '-b:a', '192k', str(OUT_CHECK_END)],
        check=True,
    )

    # Build complete master timeline_full.json!
    tl = {
        'fps': FPS,
        'total_frames': TOTAL_FRAMES,
        'duration_s': round(TOTAL_DUR_S, 3),
        'hall_start_s': HALL_START_S,
        'shots': [
            {'id': 'S01_doorway',     'scene': 'A', 'f0': 0,    'f1': 111,  'location': '404 寝室门口'},
            {'id': 'S02_wobble',      'scene': 'A', 'f0': 112,  'f1': 219,  'location': '404 寝室'},
            {'id': 'S03_knee_drop',   'scene': 'A', 'f0': 220,  'f1': 324,  'location': '404 寝室'},
            {'id': 'S04_floor_reach', 'scene': 'A', 'f0': 325,  'f1': 426,  'location': '404 地板'},
            {'id': 'S05_roomba_mate', 'scene': 'A', 'f0': 427,  'f1': 631,  'location': '404 寝室'},
            {'id': 'S06_stairs_nose', 'scene': 'B', 'f0': 632,  'f1': 793,  'location': '宿舍楼梯间'},
            {'id': 'S07_track_hover', 'scene': 'B', 'f0': 794,  'f1': 928,  'location': '校园操场'},
            {'id': 'S08_scooter_chg', 'scene': 'B', 'f0': 929,  'f1': 1054, 'location': '校门口'},
            {'id': 'S09_city_shake',  'scene': 'B', 'f0': 1055, 'f1': 1157, 'location': '城市大道'},
            {'id': 'S10_pebble_zoom', 'scene': 'B', 'f0': 1158, 'f1': 1258, 'location': '城市大道'},
            {'id': 'S11_soul_launch', 'scene': 'B', 'f0': 1259, 'f1': 1449, 'location': '平流层上空'},
            {'id': 'S12_earth_orbit', 'scene': 'C', 'f0': 1450, 'f1': 1650, 'location': '近地轨道'},
            {'id': 'S13_iss_reentry', 'scene': 'C', 'f0': 1651, 'f1': 1875, 'location': '国际空间站'},
            {'id': 'S14_recover_joy', 'scene': 'C', 'f0': 1876, 'f1': 1950, 'location': '404 寝室'},
            {'id': 'S15_temptation',  'scene': 'C', 'f0': 1951, 'f1': 2076, 'location': '404 寝室'},
            {'id': 'S16_final_swipe', 'scene': 'C', 'f0': 2077, 'f1': 2094, 'location': '404 寝室'},
            {'id': 'S17_deadpan_end', 'scene': 'C', 'f0': 2095, 'f1': 2225, 'location': '404 地板'},
        ],
        'hud_stages': [
            # [start_frame, swipe_lbl, mult_str, desc, rgb, heat]
            [0,    '初始状态',  '×1',      '脚底微微发麻',       [148, 163, 184], 0.06],
            [56,   '第 1 滑',   '×2',      '电视雪花初现!',      [56, 189, 248],  0.14],
            [167,  '第 2 滑',   '×4',      '橡皮面条腿·失衡',    [250, 204, 21],  0.22],
            [226,  '第 3 滑',   '×8',      '双膝离线·当场跪地',  [249, 115, 22],  0.30],
            [376,  '第 4 滑',   '×16',     '手：再来一条!',      [74, 222, 128],  0.36],
            [398,  '第 4 滑',   '×16!!',   '高压电麻彻底过载!',  [239, 68, 68],   0.42],
            [427,  '第 5 滑',   '×32',     '人形电动扫地机',     [56, 189, 248],  0.48],
            [576,  '第 6 滑',   '×64',     '贴地丝滑过室友',     [56, 189, 248],  0.54],
            [632,  '第 8 滑',   '×256',    '双腿石化刹不住!',    [250, 204, 21],  0.60],
            [658,  '第 9 滑',   '×512',    '鼻尖被动第 1 刷!',   [249, 115, 22],  0.64],
            [682,  '第 10 滑',  '×1,024',  '鼻尖被动第 2 刷!',   [249, 115, 22],  0.68],
            [706,  '第 11 滑',  '×2,048',  '鼻尖连刷三连击!!',   [239, 68, 68],   0.72],
            [794,  '第 14 滑',  '×1.6 万', '操场磁悬浮 120 码',  [56, 189, 248],  0.78],
            [929,  '第 18 滑',  '×26 万',  '100W 无线超充场',    [74, 222, 128],  0.84],
            [1055, '第 20 滑',  '×104 万', '全城路灯跟着抖',     [250, 204, 21],  0.90],
            [1158, '第 22 滑',  '×419 万', '前方高能：小石子!',  [239, 68, 68],   0.95],
            [1259, '第 22 滑',  '×419 万', '酸爽突破物理上限!!', [239, 68, 68],   1.00],
            [1450, '第 26 滑',  '×6700万', '全球屏幕变雪花',     [56, 189, 248],  1.00],
            [1586, '第 28 滑',  '×2.6 亿', '太空 5G 满格刷屏',   [168, 85, 247],  1.00],
            [1876, '强制返航',  '×0',      '双腿奇迹恢复正常!!', [74, 222, 128],  0.02],
            [2077, '又滑 1 下', '×2!!',    '手欠重启失败……',     [239, 68, 68],   0.35],
        ],
        'swipe_frames': [56, 167, 226, 376, 576, 658, 682, 706, 860, 1108, 1586, 2077],
        'impact_frames': {
            '56': 0.78, '167': 0.85, '226': 0.80, '234': 1.00, '376': 0.72, '398': 1.00,
            '632': 0.90, '658': 0.75, '682': 0.80, '706': 0.88, '726': 0.95,
            '978': 0.82, '1259': 1.00, '1264': 1.00, '1355': 0.85,
            '1651': 0.78, '1672': 0.78, '1761': 0.92, '1789': 0.95, '1833': 1.00,
            '1876': 0.75, '1906': 0.72, '1934': 0.80, '2077': 1.00, '2114': 0.95,
        },
        'glitch_ranges': [
            [56, 64], [167, 175], [226, 234], [398, 409],
            [658, 663], [682, 687], [706, 712],
            [1259, 1274], [1450, 1460], [2077, 2085], [2104, 2112],
        ],
        'subs': [
            {'f0': 2,    'f1': 53,   'text': '假如腿麻时，每刷一下手机<hl>麻感翻一倍</hl>'},
            {'f0': 56,   'f1': 110,  'text': '第 1 滑（<hl>×2</hl>）：双腿突现<hl>电视雪花</hl>'},
            {'f0': 114,  'f1': 164,  'text': '没事，还能走两步……<hl>再刷一条</hl>'},
            {'f0': 167,  'f1': 218,  'text': '第 2 滑（<hl>×4</hl>）：双腿正式<hl>失去蓝牙连接</hl>'},
            {'f0': 224,  'f1': 322,  'text': '第 3 滑（<hl>×8</hl>）：当场给地板<hl>行了个大礼</hl>'},
            {'f0': 328,  'f1': 373,  'text': '腿已经跪了，但<hl>手机就在前面……</hl>'},
            {'f0': 376,  'f1': 426,  'text': '第 4 滑（<hl>×16</hl>）：手是真有<hl>自己的想法</hl>'},
            {'f0': 430,  'f1': 520,  'text': '第 5 滑（<hl>×32</hl>）：双腿升级为<hl>电动扫地机</hl>'},
            {'f0': 524,  'f1': 629,  'text': '室友：<hl>这寝室我是待不下去了</hl>'},
            {'f0': 634,  'f1': 722,  'text': '滚下楼梯：<hl>鼻尖替我连刷了 3 条</hl>'},
            {'f0': 726,  'f1': 791,  'text': '手机：<hl>毫发无损</hl>　　腿：彻底静音'},
            {'f0': 796,  'f1': 925,  'text': '第 14 滑（<hl>×1.6 万</hl>）：操场贴地<hl>磁悬浮 120 码</hl>'},
            {'f0': 932,  'f1': 1051, 'text': '路过熄火电瓶车：<hl>免费无线超充已到账</hl>'},
            {'f0': 1058, 'f1': 1154, 'text': '第 20 滑（<hl>×104 万</hl>）：全城路灯<hl>跟着我腿抖</hl>'},
            {'f0': 1160, 'f1': 1256, 'text': '千万别在腿麻 <hl>×400 万</hl> 时踢到<hl>小石子</hl>……'},
            {'f0': 1260, 'f1': 1350, 'text': '一脚轻触：<hl>酸爽度直接突破物理上限</hl>'},
            {'f0': 1354, 'f1': 1446, 'text': '灵魂：<hl>先去火星</hl>　　肉体：随后就到'},
            {'f0': 1452, 'f1': 1546, 'text': '第 26 滑（<hl>×6700 万</hl>）：全球信号已被<hl>腿雪花接管</hl>'},
            {'f0': 1550, 'f1': 1648, 'text': '第 28 滑（<hl>×2.6 亿</hl>）：上了太空，<hl>手还是没停</hl>'},
            {'f0': 1651, 'f1': 1756, 'text': '空间站：<hl>外面飘过去那玩意是啥？！</hl>'},
            {'f0': 1761, 'f1': 1872, 'text': '麻度过载：<hl>强制返航精准回床！</hl>'},
            {'f0': 1876, 'f1': 1948, 'text': '雪花清零：<hl>双腿终于活过来了！！</hl>'},
            # S15 (1951..2076): silent timpani suspense — zero bottom subtitle so eyes lock on face & phone!
            {'f0': 2077, 'f1': 2098, 'text': '<hl>啪——！又滑了一下！！</hl>'},
            {'f0': 2118, 'f1': 2225, 'text': '腿麻可以治，<hl>手欠真没救。</hl>'},
        ],
        'bubbles': [
            {'f0': 8,    'f1': 48,   'text': '小麻，问题不大~', 'x': 790, 'y': 430, 'tail': 'left'},
            {'f0': 336,  'f1': 372,  'text': '就…再刷…一条！', 'x': 815, 'y': 350, 'tail': 'left'},
            {'f0': 384,  'f1': 397,  'text': '值了~',           'x': 815, 'y': 350, 'tail': 'left'},
            {'f0': 536,  'f1': 595,  'text': '？？？',          'x': 310, 'y': 470, 'tail': 'right'},
            {'f0': 574,  'f1': 625,  'text': '借过借过！',      'x': 785, 'y': 640, 'tail': 'left'},
            {'f0': 845,  'f1': 915,  'text': '这滑板哪买的?!',  'x': 310, 'y': 470, 'tail': 'right'},
            {'f0': 1185, 'f1': 1252, 'text': '别碰我脚趾!!!',   'x': 770, 'y': 420, 'tail': 'left'},
            {'f0': 1682, 'f1': 1748, 'text': '顺手点个赞~',     'x': 785, 'y': 460, 'tail': 'left'},
            {'f0': 1934, 'f1': 1968, 'text': '再也不刷了!',     'x': 785, 'y': 440, 'tail': 'left'},
        ],
        'comic_pops': [
            {'f0': 56,   'f1': 84,   'text': '滋啦!! ×2',   'rgb': [56, 189, 248],  'x': 775, 'y': 640},
            {'f0': 167,  'f1': 195,  'text': '晃——!! ×4',   'rgb': [250, 204, 21],  'x': 785, 'y': 560},
            {'f0': 234,  'f1': 264,  'text': '啪叽!! ×8',   'rgb': [249, 115, 22],  'x': 765, 'y': 600},
            {'f0': 376,  'f1': 394,  'text': '刷! ×16',     'rgb': [74, 222, 128],  'x': 275, 'y': 1140},
            {'f0': 398,  'f1': 426,  'text': '麻爆了!!',    'rgb': [239, 68, 68],   'x': 770, 'y': 520},
            {'f0': 658,  'f1': 678,  'text': '鼻尖×512!',   'rgb': [250, 204, 21],  'x': 755, 'y': 540},
            {'f0': 682,  'f1': 702,  'text': '×1,024!!',    'rgb': [249, 115, 22],  'x': 300, 'y': 610},
            {'f0': 706,  'f1': 730,  'text': '×2,048!!!',   'rgb': [239, 68, 68],   'x': 765, 'y': 650},
            {'f0': 978,  'f1': 1025, 'text': '100% 满电!!', 'rgb': [74, 222, 128],  'x': 750, 'y': 520},
            {'f0': 1259, 'f1': 1298, 'text': '叮——轰!!',    'rgb': [56, 189, 248],  'x': 540, 'y': 560},
            {'f0': 1320, 'f1': 1380, 'text': '灵魂出窍!!',  'rgb': [125, 211, 252], 'x': 750, 'y': 470},
            {'f0': 2104, 'f1': 2145, 'text': '啪叽!!',      'rgb': [239, 68, 68],   'x': 760, 'y': 620},
        ],
    }
    TIMELINE_PATH.write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'EP04 FULL 74.2s MASTER AUDIO READY: {OUT_M4A} ({TOTAL_FRAMES} frames)')


if __name__ == '__main__':
    main()
