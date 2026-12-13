#!/usr/bin/env python3
"""
EP02 Configurable Master Audio Engine (AI Edge-TTS + Gas Mask FX + Authentic Terraria SFX + Dave Yellow Card SFX)
Reads & persists editable parameters in `audio/ep02_audio_config.json` so the interactive Web Audio Studio
(`src/voice_studio_server.py`) can tune per-clip speed, volume, pitch, start_sec, preset, voice, and text!
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
AUDIO_DIR = EP_DIR / "audio"
TERRARIA_SFX_DIR = AUDIO_DIR / "terraria_sfx"
VOICE_RAW_DIR = AUDIO_DIR / "voice_raw"
STUDIO_CLIPS_DIR = AUDIO_DIR / "studio_clips"
CONFIG_JSON = AUDIO_DIR / "ep02_audio_config.json"
OUT_WAV = AUDIO_DIR / "EP02_preview_master_mix.wav"

SR = 48000
T_COLD = 2.20
TOTAL_DUR = 55.67
BLENDER_PY = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe")


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


FFMPEG = find_ffmpeg()

sys.path.insert(0, str(SRC_DIR))
import gas_mask_voice_fx as gmf
gmf.FFMPEG_BIN = FFMPEG


DEFAULT_CONFIG = {
    "sfx_bed_vol": 0.90,
    "roar_vol": 1.08,
    "roar_pitch_st": -2.5,
    "dave_card": {
        "start_sec": round(T_COLD + 26.42, 2),
        "volume": 1.22,
        "speed": 1.00,
        "muted": False,
    },
    "voices": [
        {
            "id": "v01_lz_blast", "speaker": "老周", "spk_code": "lz",
            "text": "挖不动……上炮！",
            "start_sec": round(T_COLD + 1.78, 2), "sub_dur": 1.55,
            "voice": "zh-CN-YunjianNeural", "speed": 1.08, "volume": 1.10,
            "preset": "tunnel_mask", "pitch_ratio": 0.86, "grit": 0.28, "muted": False,
        },
        {
            "id": "v02_lz_orb", "speaker": "老周", "spk_code": "lz",
            "text": "等等……这啥？",
            "start_sec": round(T_COLD + 8.75, 2), "sub_dur": 1.45,
            "voice": "zh-CN-YunjianNeural", "speed": 0.96, "volume": 1.05,
            "preset": "tunnel_mask", "pitch_ratio": 0.86, "grit": 0.26, "muted": False,
        },
        {
            "id": "v03_pov_warn", "speaker": "主角", "spk_code": "pov",
            "text": "老周，别往前照！撤回来！",
            "start_sec": round(T_COLD + 14.05, 2), "sub_dur": 2.20,
            "voice": "zh-CN-YunxiNeural", "speed": 1.18, "volume": 1.15,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.22, "muted": False,
        },
        {
            "id": "v04_lz_eyes", "speaker": "主角", "spk_code": "pov",
            "text": "别动！",
            "start_sec": round(T_COLD + 19.45, 2), "sub_dur": 1.15,
            "voice": "zh-CN-YunxiNeural", "speed": 1.05, "volume": 1.18,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.24, "muted": False,
        },
        {
            "id": "v05_pov_moving", "speaker": "主角", "spk_code": "pov",
            "text": "全是眼睛！",
            "start_sec": round(T_COLD + 21.25, 2), "sub_dur": 1.45,
            "voice": "zh-CN-YunxiNeural", "speed": 1.20, "volume": 1.25,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.26, "muted": False,
        },
        {
            "id": "v06_pov_run", "speaker": "主角", "spk_code": "pov",
            "text": "跑！！",
            "start_sec": round(T_COLD + 27.98, 2), "sub_dur": 1.15,
            "voice": "zh-CN-YunxiNeural", "speed": 1.22, "volume": 1.32,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.30, "muted": False,
        },
        {
            "id": "v07_pov_lz", "speaker": "主角", "spk_code": "pov",
            "text": "老周！！",
            "start_sec": round(T_COLD + 33.48, 2), "sub_dur": 1.40,
            "voice": "zh-CN-YunxiNeural", "speed": 1.18, "volume": 1.28,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.28, "muted": False,
        },
        {
            "id": "v08_pov_split", "speaker": "主角", "spk_code": "pov",
            "text": "断了！",
            "start_sec": round(T_COLD + 37.82, 2), "sub_dur": 1.35,
            "voice": "zh-CN-YunxiNeural", "speed": 1.18, "volume": 1.18,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.24, "muted": False,
        },
        {
            "id": "v09_pov_two", "speaker": "主角", "spk_code": "pov",
            "text": "不对……变两条了！！",
            "start_sec": round(T_COLD + 41.62, 2), "sub_dur": 2.35,
            "voice": "zh-CN-YunxiNeural", "speed": 1.24, "volume": 1.30,
            "preset": "pov_mask", "pitch_ratio": 0.92, "grit": 0.30, "muted": False,
        },
    ],
}


def load_or_init_config() -> dict:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_JSON.exists():
        try:
            with open(CONFIG_JSON, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if "voices" in cfg and "dave_card" in cfg:
                return cfg
        except Exception:
            pass
    save_config(DEFAULT_CONFIG)
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_JSON, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def atempo_chain(speed: float) -> str:
    """Build valid FFmpeg atempo filter chain for any speed in [0.4, 2.5]."""
    sp = max(0.45, min(2.5, float(speed)))
    parts = []
    while sp > 2.0:
        parts.append("atempo=2.0")
        sp /= 2.0
    while sp < 0.5:
        parts.append("atempo=0.5")
        sp /= 0.5
    if abs(sp - 1.0) > 1e-3:
        parts.append(f"atempo={sp:.4f}")
    return ",".join(parts)


def find_user_recording(vid: str) -> Path | None:
    if not VOICE_RAW_DIR.exists():
        return None
    for ext in (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"):
        cand = VOICE_RAW_DIR / f"{vid}{ext}"
        if cand.exists():
            return cand
    return None


async def synth_and_process_voice_clip(item: dict) -> Path:
    """Synthesize (or load uploaded override) a single voice clip, apply gas-mask FX + exact speed, save to studio_clips/{id}.wav."""
    STUDIO_CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    vid = item["id"]
    out_wav = STUDIO_CLIPS_DIR / f"{vid}.wav"

    with tempfile.TemporaryDirectory(prefix=f"ep02_clip_{vid}_") as td:
        tdir = Path(td)
        user_rec = find_user_recording(vid)
        if user_rec is not None:
            src_p = user_rec
        else:
            src_p = tdir / f"{vid}_raw.mp3"
            # Generate neutral-rate Edge-TTS then control exact speed via FFmpeg atempo (100% consistent with slider!)
            pitch_hint = "-4Hz" if item.get("spk_code") == "lz" else "+1Hz"
            await gmf.synth_edge_tts(item["text"], item.get("voice", "zh-CN-YunxiNeural"), "+0%", pitch_hint, src_p)

        fx_wav = tdir / f"{vid}_fx.wav"
        preset = item.get("preset", "pov_mask")
        pitch_ratio = float(item.get("pitch_ratio", 0.92))
        grit = float(item.get("grit", 0.24))
        if preset == "raw":
            gmf.normalize_to_wav(src_p, fx_wav)
        else:
            gmf.apply_preset(src_p, fx_wav, preset=preset, pitch_ratio=pitch_ratio, grit=grit)

        speed = float(item.get("speed", 1.0))
        tc = atempo_chain(speed)
        af = f"{tc},alimiter=limit=0.96" if tc else "alimiter=limit=0.96"
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-i", str(fx_wav), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
            check=True,
        )
    return out_wav


# Organic 48kHz Stereo Ambience, Foley & Real Terraria Sample Layering Engine
SFX_SYNTH_SCRIPT = r"""
import math, os, sys, wave
import numpy as np

out_wav = sys.argv[1]
terraria_dir = sys.argv[2]
roar_vol = float(sys.argv[3])
roar_pitch_st = float(sys.argv[4])
SR = 48000
T0 = 2.20
DUR = 55.70
N = int(SR * DUR)
L = np.zeros(N, dtype=np.float64)
R = np.zeros(N, dtype=np.float64)
rng = np.random.default_rng(202603)


def add_stereo(t0, sig_l, sig_r=None, gain=1.0, pan=0.0):
    if sig_r is None:
        gl = gain * math.sqrt(max(0.0, 0.5 * (1.0 - pan)))
        gr = gain * math.sqrt(max(0.0, 0.5 * (1.0 + pan)))
        sl, sr_s = sig_l * gl, sig_l * gr
    else:
        sl, sr_s = sig_l * gain, sig_r * gain
    i0 = int(t0 * SR)
    if i0 >= N or i0 + len(sl) <= 0:
        return
    src_i0 = max(0, -i0)
    dst_i0 = max(0, i0)
    length = min(len(sl) - src_i0, N - dst_i0)
    if length > 0:
        L[dst_i0:dst_i0 + length] += sl[src_i0:src_i0 + length]
        R[dst_i0:dst_i0 + length] += sr_s[src_i0:src_i0 + length]


def lp_simple(x, cutoff_hz):
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (freqs / max(10.0, cutoff_hz)) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def bp_simple(x, lo_hz, hi_hz):
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    X = np.fft.rfft(x)
    H_hi = 1.0 / np.sqrt(1.0 + (lo_hz / np.maximum(1.0, freqs)) ** 4)
    H_lo = 1.0 / np.sqrt(1.0 + (freqs / max(20.0, hi_hz)) ** 4)
    return np.fft.irfft(X * H_hi * H_lo, n=len(x))


def add_reverb_tail(x, decay=0.65, delays_ms=(31, 67, 113, 179, 257, 367)):
    pad = int(0.85 * SR)
    y = np.zeros(len(x) + pad, dtype=np.float64)
    y[:len(x)] += x
    for idx, dm in enumerate(delays_ms):
        sh = int(dm * 0.001 * SR)
        g = (decay ** (idx + 1)) * 0.36
        if sh + len(x) <= len(y):
            y[sh:sh + len(x)] += lp_simple(x, 2600 - idx * 240) * g
    return y


def load_wav_sample(name, pitch_semitones=0.0):
    p = os.path.join(terraria_dir, name + ".wav")
    if not os.path.exists(p):
        return None, None
    with wave.open(p, "rb") as wf:
        ch = wf.getnchannels()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    sl, sr_s = (arr[0::2], arr[1::2]) if ch == 2 else (arr, arr.copy())
    if abs(pitch_semitones) > 1e-3:
        ratio = 2.0 ** (pitch_semitones / 12.0)
        new_len = max(16, int(round(len(sl) / ratio)))
        xp = np.linspace(0.0, len(sl) - 1.0, len(sl))
        xq = np.linspace(0.0, len(sl) - 1.0, new_len)
        sl = np.interp(xq, xp, sl)
        sr_s = np.interp(xq, xp, sr_s)
    return sl, sr_s


def add_terraria(name, t0, gain=1.0, pan=0.0, pitch_st=0.0, reverb=0.0):
    sl, sr_s = load_wav_sample(name, pitch_st)
    if sl is None:
        return False
    if reverb > 0.01:
        sl = add_reverb_tail(sl, reverb)
        sr_s = add_reverb_tail(sr_s, reverb)
    if abs(pan) > 1e-3:
        gl = gain * math.sqrt(max(0.0, 0.5 * (1.0 - pan))) * 1.414
        gr = gain * math.sqrt(max(0.0, 0.5 * (1.0 + pan))) * 1.414
        add_stereo(t0, sl * gl, sr_s * gr, gain=1.0)
    else:
        add_stereo(t0, sl, sr_s, gain=gain)
    return True


def make_mine_explosion(dur=2.8, intensity=1.0):
    tt = np.arange(int(dur * SR)) / SR
    sub = np.sin(2 * np.pi * (56.0 * np.exp(-tt * 3.8) + 22.0) * tt) * np.exp(-tt * 2.1)
    blast = lp_simple(rng.standard_normal(len(tt)), 420) * np.exp(-tt * 2.6) * 2.4
    crack = bp_simple(rng.standard_normal(len(tt)), 650, 4800) * np.exp(-tt * 22.0) * 1.6
    rubble_imp = (rng.random(len(tt)) > 0.9968).astype(float) * rng.uniform(-1, 1, len(tt))
    rubble = lp_simple(rubble_imp, 1200) * np.exp(-np.maximum(0.0, tt - 0.25) * 1.4) * (tt > 0.16) * 2.6
    sig = np.tanh((sub * 1.25 + blast + crack + rubble) * 1.15) * intensity
    return add_reverb_tail(sig, 0.68)


# 0. Cold Open + Rewind
tt = np.arange(int(1.80 * SR)) / SR
co_sub = (np.sin(2 * np.pi * 42.0 * tt) * 0.65 + lp_simple(rng.standard_normal(len(tt)), 180) * 1.2) * np.minimum(1.0, tt / 0.05)
add_stereo(0.0, co_sub, co_sub * 0.95, gain=0.45)
sl_r0, sr_r0 = load_wav_sample("Roar_0", roar_pitch_st - 0.5)
if sl_r0 is not None:
    cut_n = min(len(sl_r0), int(1.68 * SR))
    fade_out = np.ones(cut_n)
    fade_out[-int(0.06 * SR):] = np.linspace(1.0, 0.0, int(0.06 * SR))
    add_stereo(0.10, sl_r0[:cut_n] * fade_out, sr_r0[:cut_n] * fade_out, gain=0.68 * roar_vol)
add_terraria("Item_14", 1.18, gain=0.55, pitch_st=-4.0, reverb=0.45)

tt_rw = np.arange(int(0.38 * SR)) / SR
f_rw = 1100.0 + 1850.0 * (tt_rw / 0.38) + 220.0 * np.sin(2 * np.pi * 42.0 * tt_rw)
rew_whine = np.sin(2 * np.pi * np.cumsum(f_rw) / SR) * 0.24 + bp_simple(rng.standard_normal(len(tt_rw)), 1200, 7200) * 0.45
rew_env = np.minimum(1.0, tt_rw / 0.03) * np.minimum(1.0, (0.38 - tt_rw) / 0.04)
add_stereo(1.80, rew_whine * rew_env, rew_whine * rew_env * 0.95, gain=0.62)
tt_cl = np.arange(int(0.06 * SR)) / SR
add_stereo(2.17, bp_simple(rng.standard_normal(len(tt_cl)), 650, 4800) * np.exp(-tt_cl * 65.0) * 0.85, gain=0.68)

# 1. Ambience
n_amb = int((DUR - T0) * SR)
amb_l = lp_simple(rng.standard_normal(n_amb), 165) * 0.44 + bp_simple(rng.standard_normal(n_amb), 180, 720) * 0.07
amb_r = lp_simple(rng.standard_normal(n_amb), 165) * 0.44 + bp_simple(rng.standard_normal(n_amb), 180, 720) * 0.07
add_stereo(T0, amb_l, amb_r, gain=0.22)
for td in (T0 + 0.5, T0 + 2.9, T0 + 6.4, T0 + 9.2, T0 + 13.0, T0 + 17.5, T0 + 49.4, T0 + 51.8):
    tt = np.arange(int(0.11 * SR)) / SR
    f_d = 1280.0 + 960.0 * (tt / 0.11)
    drip = add_reverb_tail(np.sin(2 * np.pi * np.cumsum(f_d) / SR) * np.exp(-tt * 38.0) * 0.42, 0.52)
    add_stereo(td, drip, gain=0.20, pan=rng.uniform(-0.65, 0.65))

# 2. S01
for i_h, t_hit in enumerate((T0 + 0.73, T0 + 1.67)):
    add_terraria(f"Dig_{i_h % 3}", t_hit, gain=0.82, pan=0.14, pitch_st=-3.5, reverb=0.52)
    tt = np.arange(int(0.26 * SR)) / SR
    rock_cr = lp_simple(rng.standard_normal(len(tt)), 950) * np.exp(-tt * 24.0) * 0.95
    spark_tr = bp_simple(rng.standard_normal(len(tt)), 2200, 6200) * np.exp(-tt * 42.0) * 0.55
    add_stereo(t_hit, add_reverb_tail(rock_cr + spark_tr, 0.48), gain=0.55, pan=0.15)
tt = np.arange(int(0.32 * SR)) / SR
drop_s = lp_simple(rng.standard_normal(len(tt)), 620) * np.exp(-tt * 20.0) * 0.8 + bp_simple(rng.standard_normal(len(tt)), 900, 2600) * np.exp(-tt * 28.0) * 0.35
add_stereo(T0 + 2.02, add_reverb_tail(drop_s, 0.42), gain=0.48, pan=0.28)
tt = np.arange(int(1.90 * SR)) / SR
fuse = bp_simple(rng.standard_normal(len(tt)), 2800, 9600) * (0.62 + 0.38 * np.sin(2 * np.pi * 24 * tt)) * np.minimum(1.0, tt / 0.08)
add_stereo(T0 + 2.95, fuse, gain=0.28, pan=-0.22)
for tf in (T0 + 3.12, T0 + 3.40, T0 + 3.69, T0 + 3.96):
    tt = np.arange(int(0.11 * SR)) / SR
    st = bp_simple(rng.standard_normal(len(tt)), 160, 1450) * np.exp(-tt * 34.0) * 0.72
    add_stereo(tf, st, gain=0.44, pan=rng.uniform(-0.35, -0.05))
# Exact S01 detonation flash occurs at t=7.07s (T0 + 4.87s, S01 f=146)!
add_terraria("Item_14", T0 + 4.86, gain=0.88, pitch_st=-2.5, reverb=0.65)
add_terraria("Shatter", T0 + 4.96, gain=0.55, pitch_st=-3.0, reverb=0.58)
add_stereo(T0 + 4.85, make_mine_explosion(2.9, 0.92), make_mine_explosion(2.9, 0.88), gain=0.82)

# 3. S02
for idx_f, tf in enumerate([T0 + 6.08, T0 + 6.64, T0 + 7.18, T0 + 7.75, T0 + 8.30, T0 + 8.88]):
    tt = np.arange(int(0.14 * SR)) / SR
    grit = bp_simple(rng.standard_normal(len(tt)), 140, 1700) * np.exp(-tt * 28.0) * 0.58
    add_stereo(tf, grit, gain=0.38, pan=-0.16 if idx_f % 2 == 0 else 0.16)
orb_d = 5.7
tt = np.arange(int(orb_d * SR)) / SR
orb_h = (np.sin(2 * np.pi * 76.0 * tt) * 0.5 + np.sin(2 * np.pi * 114.2 * tt) * 0.30 + np.sin(2 * np.pi * 228.8 * tt) * 0.14)
orb_h *= np.sin(np.pi * tt / orb_d) ** 0.7 * (0.78 + 0.22 * np.sin(2 * np.pi * 2.2 * tt))
add_stereo(T0 + 7.80, orb_h, orb_h * 0.96, gain=0.22)
q_d = 1.95
tt = np.arange(int(q_d * SR)) / SR
quake = lp_simple(rng.standard_normal(len(tt)), 130) * 2.5 * np.sin(np.pi * tt / q_d) ** 0.65
peb_imp = (rng.random(len(tt)) > 0.9960).astype(float) * rng.uniform(-1, 1, len(tt))
peb = bp_simple(peb_imp, 600, 3800) * 2.6
add_stereo(T0 + 9.65, quake + peb, quake * 0.94 + peb * 0.85, gain=0.68)

# 4. S03
for tb in np.arange(T0 + 12.10, T0 + 13.60, 0.38):
    tt = np.arange(int(0.075 * SR)) / SR
    bp = np.sin(2 * np.pi * 1760 * tt) * np.exp(-tt * 30.0) * 0.42
    add_stereo(tb, bp, gain=0.32, pan=-0.38)
tt = np.arange(int(0.24 * SR)) / SR
gl = bp_simple(rng.standard_normal(len(tt)), 650, 7200) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 68 * tt))) * np.exp(-tt * 6.5)
add_stereo(T0 + 13.63, gl, gain=0.58, pan=-0.35)
for idx_b, tb in enumerate(np.arange(T0 + 13.82, T0 + 15.85, 0.165)):
    tt = np.arange(int(0.072 * SR)) / SR
    f_al = 2180.0 if idx_b % 2 == 0 else 1640.0
    bp = (np.sin(2 * np.pi * f_al * tt) + 0.30 * np.sin(2 * np.pi * f_al * 2 * tt)) * np.exp(-tt * 25.0) * 0.40
    add_stereo(tb, bp, gain=0.36, pan=-0.36)
add_terraria("Roar_2", T0 + 13.85, gain=0.28, pan=0.25, pitch_st=-2.0, reverb=0.78)

# 5. S04
s04_d = 10.0
tt = np.arange(int(s04_d * SR)) / SR
drone = (np.sin(2 * np.pi * 40.0 * tt) * 0.58 + np.sin(2 * np.pi * 60.2 * tt) * 0.36 + lp_simple(rng.standard_normal(len(tt)), 110) * 0.95)
drone *= (0.20 + 0.80 * (tt / s04_d) ** 1.7)
add_stereo(T0 + 16.53, drone, drone * 0.96, gain=0.40)
sl_d = 5.2
tt = np.arange(int(sl_d * SR)) / SR
slith = bp_simple(rng.standard_normal(len(tt)), 150, 1200) * (0.55 + 0.45 * np.sin(2 * np.pi * 2.6 * tt)) * np.sin(np.pi * tt / sl_d)
add_stereo(T0 + 19.80, slith, slith * 0.90, gain=0.42, pan=0.16)
for tdg in (T0 + 20.6, T0 + 21.8, T0 + 23.1, T0 + 24.1):
    add_terraria("Roar_1", tdg, gain=0.42, pan=rng.uniform(-0.3, 0.3), pitch_st=-4.0, reverb=0.58)
add_terraria("Roar_0", T0 + 24.75, gain=roar_vol, pitch_st=roar_pitch_st, reverb=0.70)
tt_sub = np.arange(int(1.85 * SR)) / SR
r_sub = np.sin(2 * np.pi * (58.0 - 22.0 * (tt_sub / 1.85)) * tt_sub) * np.minimum(1.0, tt_sub / 0.12) * np.exp(-tt_sub * 0.9)
add_stereo(T0 + 24.75, r_sub, r_sub, gain=0.45 * roar_vol)

# 6. S05 ducking
i_s05_0 = int((T0 + 26.50) * SR)
i_s05_1 = int((T0 + 27.92) * SR)
duck = np.ones(N, dtype=np.float64)
duck[i_s05_0:i_s05_1] = 0.10
xf = int(0.03 * SR)
duck[i_s05_0 - xf:i_s05_0] = np.linspace(1.0, 0.10, xf)
duck[i_s05_1:i_s05_1 + xf] = np.linspace(0.10, 1.0, xf)
L *= duck
R *= duck
tt = np.arange(int(0.08 * SR)) / SR
add_stereo(T0 + 27.88, bp_simple(rng.standard_normal(len(tt)), 900, 6200) * np.exp(-tt * 55.0) * 0.72, gain=0.52)

# 7. S06
ch_d = 18.6
tt = np.arange(int(ch_d * SR)) / SR
chase_bed = (
    lp_simple(rng.standard_normal(len(tt)), 180) * 1.9
    + bp_simple(rng.standard_normal(len(tt)), 140, 620) * (0.45 + 0.35 * np.sin(2 * np.pi * 3.8 * tt)) * 0.85
    + np.sin(2 * np.pi * 46.0 * tt) * 0.32
) * np.minimum(1.0, tt / 0.35)
add_stereo(T0 + 27.93, chase_bed, chase_bed * 0.94, gain=0.52)
for tdg in (T0 + 28.6, T0 + 29.4, T0 + 30.3, T0 + 31.1, T0 + 31.9, T0 + 34.4, T0 + 35.3, T0 + 36.1):
    add_terraria("Roar_1", tdg, gain=0.58, pan=rng.uniform(-0.22, 0.22), pitch_st=rng.uniform(-4.5, -2.0), reverb=0.52)
tf_cur = T0 + 28.18
idx_r = 0
while tf_cur < T0 + 33.15:
    tt = np.arange(int(0.13 * SR)) / SR
    st_w = bp_simple(rng.standard_normal(len(tt)), 130, 1850) * np.exp(-tt * 29.0) * rng.uniform(0.75, 1.15)
    splash = bp_simple(rng.standard_normal(len(tt)), 900, 4200) * np.exp(-tt * 38.0) * 0.38
    rail_cl = np.sin(2 * np.pi * rng.uniform(210, 290) * tt) * np.exp(-tt * 42.0) * 0.14
    add_stereo(tf_cur, st_w + splash + rail_cl, gain=0.58, pan=-0.22 if idx_r % 2 == 0 else 0.22)
    tf_cur += rng.uniform(0.19, 0.27)
    idx_r += 1
tp_cur = T0 + 28.65
while tp_cur < T0 + 36.20:
    bd = rng.uniform(0.20, 0.31)
    tt = np.arange(int(bd * SR)) / SR
    br = bp_simple(rng.standard_normal(len(tt)), 320, 1750) * (np.sin(np.pi * tt / bd) ** 1.4)
    add_stereo(tp_cur, br, gain=rng.uniform(0.28, 0.42), pan=0.0)
    tp_cur += rng.uniform(0.46, 0.68)

add_terraria("Item_17", T0 + 32.73, gain=0.92, pitch_st=-2.0, reverb=0.45)
add_terraria("Item_17", T0 + 32.82, gain=0.72, pan=-0.18, pitch_st=-3.2, reverb=0.45)
tt = np.arange(int(0.85 * SR)) / SR
wood_crack = (bp_simple(rng.standard_normal(len(tt)), 550, 4400) * np.exp(-tt * 14.0) * 1.45 + lp_simple(rng.standard_normal(len(tt)), 380) * np.exp(-tt * 9.0) * 1.35)
rock_fall_imp = (rng.random(len(tt)) > 0.9945).astype(float) * rng.uniform(-1, 1, len(tt))
rock_fall = lp_simple(rock_fall_imp, 1100) * np.exp(-tt * 2.4) * 3.2
add_stereo(T0 + 32.96, add_reverb_tail(wood_crack + rock_fall, 0.56), gain=0.88, pan=-0.12)
add_terraria("NPC_Hit_1", T0 + 32.97, gain=0.78, pitch_st=-4.0, reverb=0.45)
tt = np.arange(int(0.45 * SR)) / SR
crash = lp_simple(rng.standard_normal(len(tt)), 340) * np.exp(-tt * 13.0) * 1.15 + np.sin(2 * np.pi * 76 * tt) * np.exp(-tt * 16.0) * 0.72
add_stereo(T0 + 33.05, crash, gain=0.82, pan=-0.20)

tt = np.arange(int(0.28 * SR)) / SR
add_stereo(T0 + 36.35, bp_simple(rng.standard_normal(len(tt)), 350, 2100) * np.sin(np.pi * tt / 0.28) ** 1.5, gain=0.50, pan=0.30)
tt = np.arange(int(0.65 * SR)) / SR
add_stereo(T0 + 36.40, bp_simple(rng.standard_normal(len(tt)), 2400, 9000) * 0.32, gain=0.38, pan=0.10)
add_terraria("Item_14", T0 + 37.07, gain=0.95, pitch_st=-2.0, reverb=0.65)
add_terraria("NPC_Killed_1", T0 + 37.14, gain=0.72, pitch_st=-3.0, reverb=0.55)
add_stereo(T0 + 37.06, make_mine_explosion(2.5, 0.95), make_mine_explosion(2.5, 0.90), gain=0.86)

add_terraria("NPC_Hit_1", T0 + 39.15, gain=0.68, pan=-0.10, pitch_st=-5.0, reverb=0.55)
add_terraria("NPC_Killed_1", T0 + 39.55, gain=0.62, pan=-0.12, pitch_st=-6.0, reverb=0.55)
for tdg in (T0 + 40.25, T0 + 40.55, T0 + 40.85, T0 + 41.15):
    add_terraria("Roar_1", tdg, gain=0.72, pan=0.45, pitch_st=-3.5, reverb=0.52)

add_terraria("Item_14", T0 + 41.40, gain=0.85, pan=0.42, pitch_st=-3.5, reverb=0.62)
tt = np.arange(int(1.6 * SR)) / SR
smash_r = make_mine_explosion(1.6, 0.85)
wood_snap = bp_simple(rng.standard_normal(len(tt)), 700, 4800) * np.exp(-tt * 14.0) * 1.05
add_stereo(T0 + 41.39, (smash_r[:len(tt)] + wood_snap) * 0.62, (smash_r[:len(tt)] + wood_snap) * 1.08, gain=0.88)

add_terraria("Roar_0", T0 + 43.80, gain=0.92 * roar_vol, pan=-0.25, pitch_st=roar_pitch_st + 0.7, reverb=0.65)
add_terraria("Roar_0", T0 + 44.35, gain=0.88 * roar_vol, pan=0.35, pitch_st=roar_pitch_st - 1.0, reverb=0.65)

add_terraria("Shatter", T0 + 46.52, gain=0.95, pitch_st=-1.5, reverb=0.42)
tt = np.arange(int(0.50 * SR)) / SR
crunch = np.tanh((lp_simple(rng.standard_normal(len(tt)), 450) * 1.5 + bp_simple(rng.standard_normal(len(tt)), 2200, 9500) * 1.1) * np.exp(-tt * 9.0))
add_stereo(T0 + 46.52, crunch, crunch * 0.96, gain=0.95)
tt = np.arange(int(0.46 * SR)) / SR
snow = bp_simple(rng.standard_normal(len(tt)), 450, 8200) * 0.64 * np.minimum(1.0, (0.46 - tt) / 0.08)
add_stereo(T0 + 46.56, snow, snow * 0.95, gain=0.68)
for tb, g in [(T0 + 46.92, 0.62), (T0 + 47.18, 0.36)]:
    tt = np.arange(int(0.18 * SR)) / SR
    bnc = lp_simple(rng.standard_normal(len(tt)), 520) * np.exp(-tt * 28.0) * 0.80
    add_stereo(tb, bnc, gain=g)

# 8. S07
for tf in (T0 + 47.05, T0 + 47.45, T0 + 48.70, T0 + 50.00, T0 + 51.40, T0 + 52.75):
    tt = np.arange(int(0.10 * SR)) / SR
    bz = bp_simple(rng.standard_normal(len(tt)), 900, 6500) * np.exp(-tt * 24.0) * 0.42
    add_stereo(tf, bz, gain=0.38, pan=rng.uniform(-0.3, 0.3))
c_d = 5.3
tt = np.arange(int(c_d * SR)) / SR
crackle_imp = (rng.random(len(tt)) > 0.9978).astype(float) * rng.uniform(-1, 1, len(tt))
crackle = add_reverb_tail(bp_simple(crackle_imp, 1200, 5800), 0.50)[:len(tt)] * 3.8
corr_hum = (np.sin(2 * np.pi * 58.0 * tt) * 0.28 + np.sin(2 * np.pi * 87.3 * tt) * 0.18) * (0.45 + 0.55 * tt / c_d)
add_stereo(T0 + 47.95, crackle + corr_hum, crackle * 0.85 + corr_hum, gain=0.38, pan=-0.18)
add_terraria("Roar_1", T0 + 51.80, gain=0.36, pan=0.10, pitch_st=-6.5, reverb=0.80)
tt = np.arange(int(0.07 * SR)) / SR
add_stereo(T0 + 53.24, bp_simple(rng.standard_normal(len(tt)), 600, 4500) * np.exp(-tt * 65.0) * 0.78, gain=0.68)

peak = max(np.max(np.abs(L)), np.max(np.abs(R)), 1e-6)
if peak > 0.94:
    L *= 0.94 / peak
    R *= 0.94 / peak

interleaved = np.empty(N * 2, dtype=np.int16)
interleaved[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
interleaved[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)
with wave.open(out_wav, "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(interleaved.tobytes())
print(f"[SFX BED OK] {out_wav} ({DUR:.2f}s @ 48kHz stereo)", flush=True)
"""


def build_all_from_config(cfg: dict | None = None, rebuild_voices: bool = True) -> Path:
    t0 = time.time()
    if cfg is None:
        cfg = load_or_init_config()
    STUDIO_CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    sfx_wav = STUDIO_CLIPS_DIR / "sfx_bed.wav"

    py_np = str(BLENDER_PY) if BLENDER_PY.exists() else sys.executable
    sfx_proc = subprocess.Popen([
        py_np, "-c", SFX_SYNTH_SCRIPT,
        str(sfx_wav), str(TERRARIA_SFX_DIR),
        str(float(cfg.get("roar_vol", 1.08))),
        str(float(cfg.get("roar_pitch_st", -2.5))),
    ])

    async def _all_voices():
        tasks = []
        for item in cfg["voices"]:
            clip_p = STUDIO_CLIPS_DIR / f"{item['id']}.wav"
            if rebuild_voices or not clip_p.exists():
                tasks.append(synth_and_process_voice_clip(item))
        if tasks:
            await asyncio.gather(*tasks)

    asyncio.run(_all_voices())
    if sfx_proc.wait() != 0:
        raise RuntimeError("SFX synthesizer failed!")

    # Mix SFX bed + Dave Yellow Card SFX (with configurable speed & volume!) + all active voice clips
    sfx_vol = float(cfg.get("sfx_bed_vol", 0.90))
    inputs = ["-i", str(sfx_wav)]
    filter_parts = [f"[0:a]atrim=0:{TOTAL_DUR:.3f},asetpts=PTS-STARTPTS,volume={sfx_vol:.3f}[sfx];"]
    mix_labels = ["[sfx]"]
    next_idx = 1

    dc = cfg.get("dave_card", {})
    dave_sfx = AUDIO_DIR / "sfx_dave_yellow_card.wav"
    if dave_sfx.exists() and not dc.get("muted", False):
        inputs += ["-i", str(dave_sfx)]
        d_ms = max(0, int(round(float(dc.get("start_sec", T_COLD + 26.42)) * 1000)))
        d_vol = float(dc.get("volume", 1.22))
        d_sp = atempo_chain(float(dc.get("speed", 1.0)))
        sp_part = f"{d_sp}," if d_sp else ""
        filter_parts.append(
            f"[{next_idx}:a]aformat=sample_rates={SR}:channel_layouts=stereo,"
            f"{sp_part}adelay={d_ms}|{d_ms},volume={d_vol:.3f}[dave_s05];"
        )
        mix_labels.append("[dave_s05]")
        next_idx += 1

    for item in cfg["voices"]:
        if item.get("muted", False):
            continue
        clip_p = STUDIO_CLIPS_DIR / f"{item['id']}.wav"
        if not clip_p.exists():
            continue
        inputs += ["-i", str(clip_p)]
        delay_ms = max(0, int(round(float(item.get("start_sec", 0.0)) * 1000)))
        vol = float(item.get("volume", 1.0))
        filter_parts.append(
            f"[{next_idx}:a]aformat=sample_rates={SR}:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},volume={vol:.3f}[v{next_idx}];"
        )
        mix_labels.append(f"[v{next_idx}]")
        next_idx += 1

    fc = (
        "".join(filter_parts)
        + "".join(mix_labels)
        + f"amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        + "alimiter=limit=0.96,loudnorm=I=-15:TP=-1.5:LRA=11[out]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-v", "error"]
        + inputs
        + ["-filter_complex", fc, "-map", "[out]", "-t", f"{TOTAL_DUR:.3f}", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(OUT_WAV)],
        check=True,
    )
    mb = OUT_WAV.stat().st_size / (1024 * 1024)
    print(f"=== [AUDIO READY] {OUT_WAV} ({mb:.2f} MB in {time.time() - t0:.1f}s) ===", flush=True)
    return OUT_WAV


def main():
    cfg = load_or_init_config()
    build_all_from_config(cfg, rebuild_voices=True)


if __name__ == "__main__":
    main()
