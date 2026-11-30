"""EP04 10-Second Beat-Locked Comedy Audio Engine & Exact Accent Timeline.

Music architecture:
- 0.00s .. 5.43s (f=0..162): Fluffing a Duck (offset=0.50s) — crisp staccato pizzicato comedy beats!
  Exact heavy accents: f=0, f=15 (swipe), f=45 (cut+03:00), f=59 (05:00), f=89 (TV STATIC SNAP!), f=118 (EYE DART!), f=148 (GRIT STAND!)
- 5.43s .. 6.57s (f=163..197): Record-stop dramatic silence + rising rubber/electricity tension!
- 6.60s .. 10.00s (f=198..299): Run Amok (offset=1.63s) — explosive brass drop RIGHT ON f=198 (NOODLE LEG BUCKLE!),
  f=223 (SPLAT + CATCH PHONE!), f=249 (TOILET PAPER REVEAL!), f=255..295 (DOLLY ZOOM STING!)
"""
import asyncio
import json
import math
import subprocess
import wave
from pathlib import Path
import numpy as np
import edge_tts

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / 'audio'
BGM_DIR = AUDIO_DIR / 'bgm'
TTS_DIR = AUDIO_DIR / 'tts'
TTS_DIR.mkdir(parents=True, exist_ok=True)
SRC_DIR = ROOT / 'src'

OUT_WAV = AUDIO_DIR / 'preview_10s.wav'
OUT_AAC = AUDIO_DIR / 'preview_10s.m4a'
TL_PATH = SRC_DIR / 'timeline_10s.json'

SR = 48000
FPS = 30
TOTAL_DUR = 10.0
TOTAL_FRAMES = 300

VOICE = 'zh-CN-YunjianNeural'  # Expressive, punchy, energetic male comedy narrator!


def read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), 'rb') as wf:
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return data.reshape(-1, 2) if ch == 2 else np.stack([data, data], axis=1)


def write_wav_stereo(path: Path, audio: np.ndarray):
    pcm = (np.clip(audio, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def bandpass(x: np.ndarray, lo_hz: float, hi_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    H_lo = 1.0 / np.sqrt(1.0 + (max(lo_hz, 10.0) / np.maximum(freqs, 1.0)) ** 4)
    H_hi = 1.0 / np.sqrt(1.0 + (freqs / max(hi_hz, 50.0)) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * H_lo * H_hi, n=len(x)).astype(np.float32)


def lowpass(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    H = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff_hz, 20.0)) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * H, n=len(x)).astype(np.float32)


def add_stereo(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0):
    i0 = int(round(start_s * SR))
    if i0 < 0 or i0 >= len(buf):
        return
    if sig.ndim == 2:
        stereo = sig * gain
    else:
        gL = gain * math.sqrt(0.5 * (1.0 - pan))
        gR = gain * math.sqrt(0.5 * (1.0 + pan))
        stereo = np.stack([sig * gL, sig * gR], axis=1)
    n = min(len(stereo), len(buf) - i0)
    if n > 0:
        buf[i0 : i0 + n] += stereo[:n]


def soft_knee_limit(x: np.ndarray, knee: float = 0.76, ceiling: float = 0.94) -> np.ndarray:
    ax = np.abs(x)
    head = ceiling - knee
    over = np.maximum(0.0, ax - knee)
    return np.sign(x) * np.where(ax <= knee, ax, knee + head * np.tanh(over / head))


# ===== CRISP COMEDY & PHYSICAL SFX =====
def synth_swipe_pop(pitch=1.0) -> np.ndarray:
    dur = 0.11
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = (420.0 + 780.0 * (1.0 - np.exp(-t * 32.0))) * pitch
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 24.0) * 0.52).astype(np.float32)


def synth_tv_static_zap(dur=0.85) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(404)
    snow = bandpass(rng.standard_normal(len(t)).astype(np.float32), 1400.0, 9500.0)
    # 50Hz AC electrical hum + crackle modulation
    hum = 0.38 * np.sin(2 * np.pi * 100.0 * t) + 0.24 * np.sin(2 * np.pi * 200.0 * t)
    crackle = (0.35 + 0.65 * ((t * 48.0) % 1.0 < 0.45)) * np.exp(-t * 2.2)
    burst = np.exp(-t * 14.0) * 1.4
    env = np.minimum(1.0, t / 0.008) * np.minimum(1.0, (dur - t) / 0.08)
    return (np.tanh((snow * (crackle + burst) + hum * 0.7) * 1.5) * env * 0.78).astype(np.float32)


def synth_eye_pop() -> np.ndarray:
    dur = 0.16
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = 340.0 + 1150.0 * (1.0 - np.exp(-t * 28.0))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 15.0) * 0.62).astype(np.float32)


def synth_record_scratch(dur=0.28) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = 920.0 * np.exp(-t * 13.0) + 55.0 + 180.0 * np.sin(2 * np.pi * 26.0 * t) * np.exp(-t * 8.0)
    env = np.minimum(1.0, t / 0.006) * np.exp(-t * 6.5)
    return (np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * 1.6) * env * 0.75).astype(np.float32)


def synth_rubber_stretch(dur=0.95) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    u = t / dur
    f = 180.0 + 520.0 * (u ** 1.4) + 38.0 * np.sin(2 * np.pi * 16.0 * t)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * np.sin(4 * np.pi * np.cumsum(f) / SR)
    env = np.minimum(1.0, t / 0.06) * np.minimum(1.0, (dur - t) / 0.06)
    return (np.tanh(sig * 1.2) * env * 0.36).astype(np.float32)


def synth_cartoon_boing(dur=0.45) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    f = 155.0 + 360.0 * (1.0 - np.exp(-t * 9.0)) + 95.0 * np.sin(2 * np.pi * 17.0 * t) * np.exp(-t * 4.5)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.32 * np.sin(2 * np.pi * 2.0 * np.cumsum(f) / SR)
    env = np.minimum(1.0, t / 0.006) * np.exp(-t * 4.8)
    return (np.tanh(sig * 1.45) * env * 0.88).astype(np.float32)


def synth_tile_splat(dur=0.30) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(77)
    thump = np.sin(2 * np.pi * (190.0 * np.exp(-t * 22.0) + 46.0) * t) * np.exp(-t * 14.0)
    slap = bandpass(rng.standard_normal(len(t)).astype(np.float32), 600.0, 5200.0) * np.exp(-t * 28.0)
    return (np.tanh((thump * 1.15 + slap * 1.1) * 1.65) * 0.90).astype(np.float32)


def synth_catch_ding(dur=0.35) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    sig = (
        0.65 * np.sin(2 * np.pi * 1568.0 * t)
        + 0.38 * np.sin(2 * np.pi * 2349.0 * t)
        + 0.22 * np.sin(2 * np.pi * 3136.0 * t)
    ) * np.exp(-t * 11.0)
    return (sig * 0.60).astype(np.float32)


def synth_dolly_sting(dur=1.45) -> np.ndarray:
    t = np.linspace(0, dur, int(dur * SR), endpoint=False, dtype=np.float32)
    u = t / dur
    # Dramatic cinema sub-drop + eerie rising shimmer for Dolly Zoom!
    sub_f = 120.0 * np.exp(-t * 3.5) + 34.0
    sub = np.sin(2 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-t * 1.5)
    shimmer = np.sin(2 * np.pi * np.cumsum(520.0 + 780.0 * (u ** 1.6)) / SR) * (u ** 1.2) * 0.32
    rng = np.random.default_rng(99)
    whoosh = bandpass(rng.standard_normal(len(t)).astype(np.float32), 240.0, 2600.0) * (np.sin(np.pi * u) ** 0.9) * 0.45
    env = np.minimum(1.0, t / 0.02) * np.minimum(1.0, (dur - t) / 0.08)
    return (np.tanh((sub * 0.85 + shimmer + whoosh) * 1.4) * env * 0.78).astype(np.float32)


# ===== EXACT 6-LINE PUNCHY COMEDY SCRIPT LOCKED TO MUSICAL BEATS (ZERO DRIFT!) =====
LINES = [
    # (id, start_frame, max_slot_s, rate_pct, pitch_hz, spoken, sub_html)
    ('L0', 2,   1.82, 14, '+2Hz', '蹲坑每多一分钟，腿麻翻倍！',   '蹲坑每多1分钟，<hl>腿麻翻倍！</hl>'),
    ('L1', 59,  0.96, 14, '+3Hz', '再刷最后一条！',               '5分钟了，<hl>再刷最后一条！</hl>'),
    ('L2', 89,  1.85, 13, '+4Hz', '低头一看，双腿变雪花！',       '低头一看，<hl>双腿变电视雪花！</hl>'),
    ('L3', 148, 1.55, 12, '+1Hz', '小场面，硬站起来！',           '小场面，<hl>咬牙硬站起来！</hl>'),
    ('L4', 198, 1.55, 14, '+5Hz', '完了！面条腿劈叉！',           '完了！<hl>面条腿当场劈叉！</hl>'),
    ('L5', 248, 1.68, 13, '+3Hz', '手机没摔，卷纸飞哪了？！',     '手机没摔，<hl>卷纸咋飞这么远？！</hl>'),
]


async def synth_line(tag: str, spoken: str, max_slot_s: float, rate_pct: int, pitch_hz: str) -> np.ndarray:
    meta_p = TTS_DIR / f'{tag}.txt'
    wav = TTS_DIR / f'{tag}.wav'
    wav_fit = TTS_DIR / f'{tag}_fit.wav'
    sig = f'{VOICE}|{rate_pct}|{pitch_hz}|{spoken}|{max_slot_s:.3f}'
    if meta_p.exists() and meta_p.read_text(encoding='utf-8').strip() == sig:
        for cand in (wav_fit, wav):
            if cand.exists():
                return read_wav_stereo(cand)
    for r in (rate_pct, rate_pct + 5, rate_pct + 10):
        mp3 = TTS_DIR / f'{tag}.mp3'
        await edge_tts.Communicate(text=spoken, voice=VOICE, rate=f'+{r}%', pitch=pitch_hz).save(str(mp3))
        subprocess.run(
            [
                'ffmpeg', '-y', '-i', str(mp3),
                '-af', 'silenceremove=start_periods=1:start_silence=0.02:start_threshold=-40dB,areverse,silenceremove=start_periods=1:start_silence=0.02:start_threshold=-40dB,areverse',
                '-ar', str(SR), '-ac', '2', str(wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        arr = read_wav_stereo(wav)
        if len(arr) / SR <= max_slot_s:
            if wav_fit.exists():
                wav_fit.unlink()
            meta_p.write_text(sig, encoding='utf-8')
            return arr
    ratio = min(1.10, (len(arr) / SR) / max(0.5, max_slot_s))
    subprocess.run(
        ['ffmpeg', '-y', '-i', str(wav), '-af', f'atempo={ratio:.3f}', '-ar', str(SR), '-ac', '2', str(wav_fit)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    meta_p.write_text(sig, encoding='utf-8')
    return read_wav_stereo(wav_fit)


async def build_all_tts():
    out = []
    for tag, f0, slot, r, p, spoken, html in LINES:
        arr = await synth_line(tag, spoken, slot, r, p)
        print(f'  TTS [{tag}] @f={f0:3d} ({f0/FPS:4.2f}s) slot={slot:.2f}s actual={len(arr)/SR:.2f}s | {spoken}')
        out.append((tag, f0, html, arr))
    return out


def main():
    n_samples = int(TOTAL_DUR * SR)
    fluff = read_wav_stereo(BGM_DIR / 'fluffing_48k.wav')
    amok = read_wav_stereo(BGM_DIR / 'run_amok_48k.wav')

    bgm = np.zeros((n_samples, 2), dtype=np.float32)

    # Part A: Fluffing a Duck (f=0..162 -> 0.00s..5.40s), offset=0.50s so f=0 lands ON beat 1!
    p1_dur = 163 / FPS  # 5.433s
    f_i0 = int(round(0.50 * SR))
    f_n = int(round(p1_dur * SR))
    seg1 = fluff[f_i0 : f_i0 + f_n].copy()
    seg1 *= 0.21 / (float(np.sqrt(np.mean(seg1 ** 2))) + 1e-6)
    seg1[: int(0.02 * SR)] *= np.linspace(0.0, 1.0, int(0.02 * SR))[:, None]
    # Hard comedic stop right at f=163!
    seg1[-int(0.04 * SR) :] *= np.linspace(1.0, 0.0, int(0.04 * SR))[:, None]
    bgm[: len(seg1)] = seg1

    # Part B: f=163..197 (5.43s..6.57s) = DRAMATIC MUSICAL SILENCE (only stretch/grit SFX & voice!)

    # Part C: Run Amok EXPLOSIVE BRASS DROP at f=198 (6.60s..10.00s), offset=1.63s -> lands dead-on 6.43 strength hit!
    p3_start_i = int(round((198 / FPS) * SR))
    p3_n = n_samples - p3_start_i
    a_i0 = int(round(1.63 * SR))
    seg2 = amok[a_i0 : a_i0 + p3_n].copy()
    seg2 *= 0.25 / (float(np.sqrt(np.mean(seg2 ** 2))) + 1e-6)
    seg2[: int(0.015 * SR)] *= np.linspace(0.0, 1.0, int(0.015 * SR))[:, None]
    seg2[-int(0.10 * SR) :] *= np.linspace(1.0, 0.0, int(0.10 * SR))[:, None]
    bgm[p3_start_i : p3_start_i + len(seg2)] = seg2

    voice_track = np.zeros((n_samples, 2), dtype=np.float32)
    duck_mask = np.ones(n_samples, dtype=np.float32)
    sfx_track = np.zeros((n_samples, 2), dtype=np.float32)

    tts_res = asyncio.run(build_all_tts())
    sub_events = []
    prev_end = -1.0
    for tag, f0, html, clip in tts_res:
        rms = float(np.sqrt(np.mean(clip ** 2))) + 1e-6
        c_norm = soft_knee_limit(clip * (0.215 / rms), knee=0.68, ceiling=0.84)
        t_st = max(f0 / FPS, prev_end + 0.04)
        max_k = max(0, int((TOTAL_DUR - 0.05 - t_st) * SR))
        c_norm = c_norm[:max_k]
        add_stereo(voice_track, t_st, c_norm, gain=1.0)
        prev_end = t_st + len(c_norm) / SR
        i_a = max(0, int((t_st - 0.07) * SR))
        i_b = min(n_samples, int((prev_end + 0.08) * SR))
        duck_mask[i_a:i_b] = np.minimum(duck_mask[i_a:i_b], 0.48)
        sub_events.append({'frame': int(round(t_st * FPS)), 'end_frame': int(round(prev_end * FPS)) + 4, 'text': html})

    # EXACT BEAT-LOCKED SFX HITS (every single sound lands ON the exact visual + musical accent frame!)
    beat_hits = [
        (15,  'swipe1',   synth_swipe_pop(1.00),      0.62, 0.0),
        (45,  'swipe2',   synth_swipe_pop(1.18),      0.72, 0.0),
        (59,  'swipe3',   synth_swipe_pop(1.36),      0.75, 0.0),
        (89,  'static',   synth_tv_static_zap(1.10),  0.96, 0.0),
        (118, 'eyepop',   synth_eye_pop(),            0.85, 0.0),
        (163, 'scratch',  synth_record_scratch(0.28), 0.92, 0.0),
        (168, 'stretch',  synth_rubber_stretch(0.92), 0.72, 0.0),
        (198, 'boing',    synth_cartoon_boing(0.45),  0.98, 0.0),
        (198, 'zap2',     synth_tv_static_zap(0.55),  0.75, 0.0),
        (223, 'splat',    synth_tile_splat(0.30),     0.98, 0.0),
        (228, 'catch',    synth_catch_ding(0.35),     0.88, 0.2),
        (252, 'dolly',    synth_dolly_sting(1.45),    0.88, 0.0),
    ]
    for bf, name, sig, g, pan in beat_hits:
        add_stereo(sfx_track, bf / FPS, sig, gain=g, pan=pan)

    k_len = int(0.10 * SR)
    duck_smooth = np.convolve(duck_mask, np.ones(k_len, dtype=np.float32) / k_len, mode='same')
    raw_mix = bgm * duck_smooth[:, None] * 0.92 + voice_track * 1.15 + sfx_track * 0.78
    mix = soft_knee_limit(raw_mix, knee=0.76, ceiling=0.94)
    write_wav_stereo(OUT_WAV, mix)

    eq_chain = 'highpass=f=36,equalizer=f=250:t=q:w=1.2:g=-2.0,equalizer=f=3000:t=q:w=1.1:g=2.4,highshelf=f=7800:g=1.8,loudnorm=I=-14.0:TP=-1.8:LRA=9,alimiter=limit=0.86:attack=3:release=40:level=disabled'
    subprocess.run(
        ['ffmpeg', '-y', '-i', str(OUT_WAV), '-af', eq_chain, '-ar', str(SR), '-c:a', 'aac', '-b:a', '192k', str(OUT_AAC)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    tl = {
        'total_duration': TOTAL_DUR,
        'fps': FPS,
        'total_frames': TOTAL_FRAMES,
        'beat_frames': {
            'swipe1': 15,
            'cut_s02_03min': 45,
            'clock_05min': 59,
            'cut_s03_static_snap': 89,
            'cut_s04_eye_dart': 118,
            'grit_stand_prep': 148,
            'music_stop_push': 163,
            'cut_s05_noodle_drop': 198,
            'floor_splat': 223,
            'phone_catch': 228,
            'cut_s06_paper_reveal': 249,
            'dolly_zoom_start': 255,
            'dolly_zoom_end': 295,
        },
        'impact_frames': [45, 59, 89, 118, 198, 223, 255],
        'glitch_ranges': [[89, 102], [198, 206]],
        'subs': sub_events,
    }
    TL_PATH.write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'EP04 10s BEAT-LOCKED AUDIO READY: {OUT_AAC}')


if __name__ == '__main__':
    main()
