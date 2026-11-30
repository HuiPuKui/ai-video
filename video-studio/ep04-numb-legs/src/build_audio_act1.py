#!/usr/bin/env python3
"""EP04 Act 1 Pure-Orchestral Beat-Locked Audio & Timeline Generator (0.00s..14.21s, 427 frames @ 30fps).

- ZERO AI voiceover! Pure Grieg 'In the Hall of the Mountain King' (ear-verified exact Beat-1 = 75.13s -> 89.34s)
- Every camera cut, phone swipe, TV-static burst, wobble, knee slam, and floor-crawl climax locked to real accents!
- Rich synthesized tactile SFX: footsteps, screen-swipe whoosh, rising x2/x4/x8/x16 chime, analog TV-static zap,
  rubber noodle wobble, heavy knee slam + slide, phone drop clatter + tile slide, trembling static build, shock climax!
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
OUT_WAV = AUDIO_DIR / 'act1_mix.wav'
OUT_M4A = AUDIO_DIR / 'act1_mix.m4a'
OUT_MP3 = AUDIO_DIR / 'act1_mix_check.mp3'
TIMELINE_PATH = SRC_DIR / 'timeline_act1.json'

SR = 48000
FPS = 30
HALL_START_S = 75.13   # Ear-verified Bar 0 Beat 1
ACT1_DUR_S = 14.233    # 427 frames (0..426), ends right before Bar 8 brass/timpani at 14.21s + tiny tail
TOTAL_FRAMES = 427


def decode_stereo_48k(path: Path, start_s: float, dur_s: float) -> np.ndarray:
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error',
        '-ss', f'{start_s:.4f}', '-t', f'{dur_s:.4f}',
        '-i', str(path),
        '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-',
    ])
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    return arr.copy()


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


def synth_footstep(seed=1, soft=True) -> np.ndarray:
    dur = 0.09
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)
    thump = np.sin(2 * np.pi * (140 * np.exp(-t * 35) + 55) * t) * np.exp(-t * 38)
    scuff = bandpass(rng.standard_normal(len(t)).astype(np.float32), 600, 3200) * np.exp(-t * 45)
    return (thump * (0.45 if soft else 0.72) + scuff * 0.28).astype(np.float32)


def synth_swipe_whoosh(pitch=1.0) -> np.ndarray:
    """Crisp finger screen-swipe flick!"""
    dur = 0.13
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(int(pitch * 100) + 11)
    n = bandpass(rng.standard_normal(len(t)).astype(np.float32), 1400 * pitch, 6800 * min(pitch, 1.5))
    f = (420 + 980 * (t / dur)) * pitch
    chirp = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    env = (np.sin(np.pi * t / dur) ** 1.4)
    return ((n * 0.45 + chirp) * env * 0.75).astype(np.float32)


def synth_x2_chime(level=1) -> np.ndarray:
    """Bright catchy 2-note comic pop chime rising in pitch for x2, x4, x8, x16!"""
    dur = 0.24
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    base = 587.33 * (1.14 ** (level - 1))  # D5 rising
    f1 = base * (1.0 + 0.06 * np.exp(-t * 30))
    f2 = base * 1.50  # bright fifth jump!
    s1 = (np.sin(2 * np.pi * f1 * t) + 0.35 * np.sin(4 * np.pi * f1 * t)) * np.exp(-t * 22) * (t < 0.085)
    t2 = np.maximum(0.0, t - 0.055)
    s2 = (np.sin(2 * np.pi * f2 * t2) + 0.30 * np.sin(4 * np.pi * f2 * t2)) * np.exp(-t2 * 16) * (t >= 0.055)
    return ((s1 * 0.55 + s2 * 0.65) * 0.70).astype(np.float32)


def synth_tv_static_zap(dur=0.45, intensity=1.0, seed=42) -> np.ndarray:
    """Analog TV static snow burst + sharp 60Hz/120Hz electric crackle!"""
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)
    snow = bandpass(rng.standard_normal(n).astype(np.float32), 1800, 11500)
    # 50Hz/100Hz buzzing pins-and-needles carrier
    buzz = (
        0.55 * np.sign(np.sin(2 * np.pi * (95 + 45 * np.sin(2 * np.pi * 24 * t)) * t))
        + 0.45 * np.sin(2 * np.pi * 210 * t)
    )
    # Random micro-spark pops
    sparks = (rng.random(n) > 0.9965).astype(np.float32) * rng.choice([-1.0, 1.0], size=n)
    sparks = bandpass(sparks.astype(np.float32), 2500, 10000) * 8.0
    env = np.minimum(1.0, t / 0.012) * np.exp(-t * (4.2 / max(0.35, dur)))
    sig = (snow * 0.72 + buzz * 0.24 + sparks * 0.55) * env * intensity
    return (np.tanh(sig * 1.45) * 0.72).astype(np.float32)


def synth_rubber_wobble(dur=0.38, up=True) -> np.ndarray:
    """Funny cartoon rubber noodle bend / boing wobble!"""
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f0, f1 = (190.0, 390.0) if up else (360.0, 175.0)
    f = f0 + (f1 - f0) * (t / dur) + 38.0 * np.sin(2 * np.pi * 16.0 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = (0.68 * np.sin(ph) + 0.28 * np.sin(2 * ph)) * np.sin(np.pi * t / dur) ** 0.7
    return (sig * 0.44).astype(np.float32)


def synth_knee_slam_and_slide() -> np.ndarray:
    """Heavy comical knee thud on porcelain tile + slick 0.45s floor slide!"""
    dur = 0.62
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(707)
    # Deep floor impact boom
    f_sub = 42.0 + 135.0 * np.exp(-t * 28.0)
    sub = np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * np.exp(-t * 14.0)
    # Crisp slap transient
    slap = bandpass(rng.standard_normal(len(t)).astype(np.float32), 500, 4800) * np.exp(-t * 42.0)
    # Slick cloth/sneaker slide on glossy floor
    slide_env = np.clip((t - 0.05) / 0.06, 0, 1) * np.exp(-np.maximum(0, t - 0.08) * 5.2)
    slide = bandpass(rng.standard_normal(len(t)).astype(np.float32), 900, 3600) * slide_env * 0.36
    return (np.tanh((sub * 1.15 + slap * 0.85 + slide) * 1.35) * 0.86).astype(np.float32)


def synth_phone_clatter_slide() -> np.ndarray:
    """Crisp plastic/glass smartphone landing on tile & sliding smoothly forward!"""
    dur = 0.78
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(909)
    sig = np.zeros_like(t)
    # 3 rapid bounces: t=0.0, 0.13, 0.22
    for bt, amp, pitch in [(0.0, 1.0, 1.0), (0.125, 0.55, 1.15), (0.21, 0.28, 1.28)]:
        dt = np.maximum(0.0, t - bt)
        m = (t >= bt)
        click = (
            np.sin(2 * np.pi * 1650 * pitch * dt) * np.exp(-dt * 95)
            + 0.7 * np.sin(2 * np.pi * 680 * pitch * dt) * np.exp(-dt * 65)
            + 0.4 * bandpass(rng.standard_normal(len(t)).astype(np.float32), 1800, 7500) * np.exp(-dt * 120)
        )
        sig += click * m * amp
    # Smooth glass-back tile slide 0.18s..0.72s
    sl = bandpass(rng.standard_normal(len(t)).astype(np.float32), 1400, 5200)
    sl_env = np.clip((t - 0.16) / 0.06, 0, 1) * np.exp(-np.maximum(0, t - 0.22) * 4.5)
    sig += sl * sl_env * 0.22
    return (np.tanh(sig * 1.4) * 0.68).astype(np.float32)


def synth_crawl_strain_buzz(dur=1.65) -> np.ndarray:
    """Low crackling static tension building as Xiaojiu strains hand across the floor toward the phone!"""
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(314)
    snow = bandpass(rng.standard_normal(n).astype(np.float32), 2200, 9500)
    pulsing = 0.55 + 0.45 * np.sin(2 * np.pi * 11.0 * t)
    ramp = (0.35 + 0.65 * (t / dur)) * np.minimum(1.0, t / 0.10) * np.minimum(1.0, (dur - t) / 0.12)
    buzz = np.sin(2 * np.pi * (85 + 35 * (t / dur)) * t) * 0.30
    return ((snow * 0.34 * pulsing + buzz) * ramp * 0.52).astype(np.float32)


def soft_knee_limit(x: np.ndarray, knee: float = 0.78, ceiling: float = 0.95) -> np.ndarray:
    ax = np.abs(x)
    head = ceiling - knee
    over = np.maximum(0.0, ax - knee)
    return np.sign(x) * np.where(ax <= knee, ax, knee + head * np.tanh(over / head))


def main():
    n_samples = int(math.ceil(ACT1_DUR_S * SR))
    bgm_raw = decode_stereo_48k(HALL_MP3, HALL_START_S, ACT1_DUR_S + 0.05)[:n_samples]
    # Gentle musical crescendo across Act 1 (bouncy strings -> rich low cellos/brass at 7.34s!)
    rms_bgm = float(np.sqrt(np.mean(bgm_raw ** 2))) + 1e-6
    t_norm = np.linspace(0.0, 1.0, len(bgm_raw), dtype=np.float32)
    bgm = bgm_raw * (0.205 / rms_bgm) * (0.88 + 0.24 * t_norm)[:, None]
    # Crisp 25ms anti-click head & 80ms clean tail fade
    bgm[: int(0.025 * SR)] *= np.linspace(0.0, 1.0, int(0.025 * SR))[:, None]
    bgm[-int(0.08 * SR) :] *= np.linspace(1.0, 0.0, int(0.08 * SR))[:, None]

    sfx = np.zeros((n_samples, 2), dtype=np.float32)

    # ===== S01 (f=0..111, 0.00s..3.72s): Step out of bathroom -> tiny tingle -> SWIPE #1 at f=56 (1.86s) -> TV STATIC SNAP! =====
    add_stereo(sfx, 0.25, synth_footstep(1, soft=True), gain=0.55, pan=-0.15)
    add_stereo(sfx, 0.72, synth_footstep(2, soft=True), gain=0.58, pan=0.15)
    # Tiny subtle initial tingle at f=26 (0.87s)
    add_stereo(sfx, 0.87, synth_tv_static_zap(dur=0.22, intensity=0.35, seed=10), gain=0.45, pan=-0.2)
    # BAR 1 BEAT 1 (1.86s, f=56): SWIPE #1 -> x2 CHIME + FIRST TV-STATIC SNOW ZAP!!
    add_stereo(sfx, 1.76, synth_swipe_whoosh(1.0), gain=0.72, pan=0.15)
    add_stereo(sfx, 1.86, synth_x2_chime(level=1), gain=0.78, pan=0.0)
    add_stereo(sfx, 1.88, synth_tv_static_zap(dur=0.55, intensity=0.88, seed=21), gain=0.82, pan=0.0)

    # ===== S02 (f=112..219, 3.72s..7.34s): Walk into dorm -> SWIPE #2 at f=167 (5.57s) -> NOODLE WOBBLE! =====
    add_stereo(sfx, 3.92, synth_footstep(3, soft=False), gain=0.52, pan=-0.18)
    add_stereo(sfx, 4.42, synth_footstep(4, soft=False), gain=0.55, pan=0.18)
    add_stereo(sfx, 4.92, synth_footstep(5, soft=False), gain=0.52, pan=-0.15)
    # BAR 3 BEAT 1 (5.57s, f=167): SWIPE #2 -> x4 CHIME + STRONGER TV-STATIC ZAP + RUBBER WOBBLES!!
    add_stereo(sfx, 5.47, synth_swipe_whoosh(1.12), gain=0.78, pan=0.12)
    add_stereo(sfx, 5.57, synth_x2_chime(level=2), gain=0.82, pan=0.0)
    add_stereo(sfx, 5.59, synth_tv_static_zap(dur=0.60, intensity=1.02, seed=33), gain=0.88, pan=0.0)
    add_stereo(sfx, 5.82, synth_rubber_wobble(0.38, up=False), gain=0.68, pan=-0.35)
    add_stereo(sfx, 6.32, synth_rubber_wobble(0.38, up=True), gain=0.72, pan=0.35)
    add_stereo(sfx, 6.82, synth_rubber_wobble(0.38, up=False), gain=0.70, pan=-0.30)

    # ===== S03 (f=220..324, 7.34s..10.83s): MASSIVE CELLO/BASS DROP -> SWIPE #3 (7.50s) -> KNEE SLAM + PHONE SLIDE! =====
    add_stereo(sfx, 7.40, synth_swipe_whoosh(1.25), gain=0.82, pan=0.10)
    add_stereo(sfx, 7.50, synth_x2_chime(level=3), gain=0.86, pan=0.0)
    add_stereo(sfx, 7.52, synth_tv_static_zap(dur=0.65, intensity=1.18, seed=44), gain=0.92, pan=0.0)
    # Heavy knee slam & floor slide at f=234 (7.80s)
    add_stereo(sfx, 7.78, synth_knee_slam_and_slide(), gain=0.98, pan=0.0)
    # Phone bounces & slides forward on tile floor at f=244 (8.13s)
    add_stereo(sfx, 8.13, synth_phone_clatter_slide(), gain=0.86, pan=0.22)
    # Secondary knee needle spark crackle at f=274 (9.13s = Bar 5 Beat 1!)
    add_stereo(sfx, 9.12, synth_tv_static_zap(dur=0.45, intensity=0.85, seed=55), gain=0.78, pan=-0.12)

    # ===== S04 (f=325..426, 10.83s..14.21s): FRONT FLOOR-LEVEL CRAWL -> DESPERATE SWIPE #4 (12.52s) -> SHOCK CLIMAX! =====
    # Trembling electric buzz & floor-hand strain build (10.90s..12.48s)
    add_stereo(sfx, 10.90, synth_crawl_strain_buzz(1.58), gain=0.78, pan=0.0)
    # BAR 7 BEAT 1 (12.52s, f=376): PAINFUL DESPERATE SWIPE #4 -> x16 CHIME!
    add_stereo(sfx, 12.44, synth_swipe_whoosh(1.38), gain=0.88, pan=0.0)
    add_stereo(sfx, 12.52, synth_x2_chime(level=4), gain=0.95, pan=0.0)
    # 10-frame bliss pause (12.85s..13.22s), THEN f=398 (13.27s) HUGE x16 OVERLOAD ZAP CLIMAX!
    add_stereo(sfx, 13.26, synth_tv_static_zap(dur=0.88, intensity=1.45, seed=88), gain=1.08, pan=0.0)

    raw_mix = bgm * 1.00 + sfx * 0.85
    mix = soft_knee_limit(raw_mix, knee=0.78, ceiling=0.95)
    write_wav_stereo(OUT_WAV, mix)

    # Cinema mastering chain + true-peak limiter (zero phone-speaker distortion!)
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
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-i', str(OUT_WAV), '-af', eq, '-ar', str(SR), '-b:a', '192k', str(OUT_MP3)],
        check=True,
    )

    # Save master Act 1 beat-locked timeline JSON (consumed by Blender renderer AND PIL HUD/subtitle compositor!)
    timeline = {
        'fps': FPS,
        'total_frames': TOTAL_FRAMES,
        'duration_s': round(TOTAL_FRAMES / FPS, 3),
        'hall_start_s': HALL_START_S,
        'shots': [
            {'id': 'S01_step_flash',  'f0': 0,   'f1': 111, 't0': 0.00,  't1': 3.72,  'location': '404 寝室门口'},
            {'id': 'S02_wobble',      'f0': 112, 'f1': 219, 't0': 3.72,  't1': 7.34,  'location': '404 寝室'},
            {'id': 'S03_knee_drop',   'f0': 220, 'f1': 324, 't0': 7.34,  't1': 10.83, 'location': '404 寝室'},
            {'id': 'S04_floor_reach', 'f0': 325, 'f1': 426, 't0': 10.83, 't1': 14.21, 'location': '404 地板'},
        ],
        'swipe_frames': [56, 167, 226, 376],
        'impact_frames': {
            '56': 0.78,
            '167': 0.85,
            '226': 0.80,
            '234': 1.00,   # Knee floor slam!
            '376': 0.72,   # Desperate floor swipe!
            '398': 1.00,   # x16 shock climax!
        },
        'glitch_ranges': [
            [56, 64],
            [167, 175],
            [226, 234],
            [398, 409],
        ],
        'subs': [
            {'f0': 2,   'f1': 53,  'text': '假如腿麻时，每刷一下手机<hl>麻感翻一倍</hl>'},
            {'f0': 56,  'f1': 110, 'text': '第 1 滑（<hl>×2</hl>）：双腿突现<hl>电视雪花</hl>'},
            {'f0': 114, 'f1': 164, 'text': '没事，还能走两步……<hl>再刷一条</hl>'},
            {'f0': 167, 'f1': 218, 'text': '第 2 滑（<hl>×4</hl>）：双腿正式<hl>失去蓝牙连接</hl>'},
            {'f0': 224, 'f1': 322, 'text': '第 3 滑（<hl>×8</hl>）：当场给地板<hl>行了个大礼</hl>'},
            {'f0': 328, 'f1': 373, 'text': '腿已经跪了，但<hl>手机就在前面……</hl>'},
            {'f0': 376, 'f1': 426, 'text': '第 4 滑（<hl>×16</hl>）：手是真有<hl>自己的想法</hl>'},
        ],
        'bubbles': [
            # Speech/thought bubbles (pop cleanly near Xiaojiu's head in screen space!)
            {'f0': 8,   'f1': 48,  'text': '小麻，问题不大~', 'x': 735, 'y': 500, 'tail': 'left'},
            {'f0': 336, 'f1': 372, 'text': '就…再刷…一条！', 'x': 755, 'y': 540, 'tail': 'left'},
            {'f0': 384, 'f1': 397, 'text': '值了♥',           'x': 745, 'y': 520, 'tail': 'left'},
        ],
        'comic_pops': [
            {'f0': 56,  'f1': 84,  'text': '滋啦!! ×2', 'rgb': [56, 189, 248],  'x': 775, 'y': 640},
            {'f0': 167, 'f1': 195, 'text': '晃——!! ×4', 'rgb': [250, 204, 21],  'x': 785, 'y': 560},
            {'f0': 234, 'f1': 264, 'text': '啪叽!! ×8', 'rgb': [249, 115, 22],  'x': 765, 'y': 600},
            {'f0': 376, 'f1': 394, 'text': '刷! ×16',   'rgb': [74, 222, 128],  'x': 275, 'y': 1140},
            {'f0': 398, 'f1': 426, 'text': '麻爆了!!',  'rgb': [239, 68, 68],   'x': 770, 'y': 520},
        ],
    }
    TIMELINE_PATH.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'ACT 1 PURE-ORCHESTRAL AUDIO READY: {OUT_M4A} ({TOTAL_FRAMES} frames / {ACT1_DUR_S:.2f}s)')


if __name__ == '__main__':
    main()
