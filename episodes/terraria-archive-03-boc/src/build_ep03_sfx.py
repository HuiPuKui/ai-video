#!/usr/bin/env python3
"""
EP03 Master Cinema SFX Synthesizer & Blender VSE Injector
Generates 48kHz Stereo frame-accurate SFX stems for all 5 EP03 shots (`S01..S05`)
using authentic Terraria SFX samples (`Roar_0..2`, `Shatter`, `Item_14`, `Item_17`,
`NPC_Hit_1`, `NPC_Killed_1`, `Dig_0..2`), Dave-the-Diver Yellow Card SFX, cavern
scream/panting foley, and physical DSP synthesis, then embeds & packs them cleanly
into every individual `shots/shot01..05_*.blend` Video Sequencer (4 editable channels:
  Ch 1: Ambience / Environment Bed
  Ch 2: Foley / Movement / Weapons / Gate / Cables
  Ch 3: Boss / Combat / Horror Stingers / Radar
  Ch 4: Boss Card Impact (`sfx_dave_yellow_card.wav` at S01 F149)
) with `AUDIO_SYNC`, `use_audio = True`, `use_audio_scrub = True`, `use_sequencer = True`.

Usage:
  # Run inside Blender 5.3 (both synthesizes WAV stems AND injects into all 5 shots):
  blender -b --python episodes/terraria-archive-03-boc/src/build_ep03_sfx.py
  # Or synth-only (no .blend writes):
  blender -b --python episodes/terraria-archive-03-boc/src/build_ep03_sfx.py -- --synth-only
"""

import math
import os
import shutil
import sys
import wave
from pathlib import Path

import numpy as np

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
REPO_EPISODES_DIR = EP_DIR.parent
AUDIO_DIR = EP_DIR / "audio"
TERRARIA_SFX_DIR = AUDIO_DIR / "terraria_sfx"
STEMS_DIR = AUDIO_DIR / "sfx_stems"
SHOTS_DIR = EP_DIR / "shots"

EP02_TERRARIA_SFX_DIR = REPO_EPISODES_DIR / "terraria-archive-02-eow" / "audio" / "terraria_sfx"
EP02_VOICE_HOTFIX_DIR = REPO_EPISODES_DIR / "terraria-archive-02-eow" / "audio" / "voice_hotfix"
DAVE_CARD_WAV = AUDIO_DIR / "sfx_dave_yellow_card.wav"

SR = 48000
FPS = 30.0

SHOT_SPECS = [
    ("S01", "shot01_sprint_hearts_reveal.blend",   201),
    ("S02", "shot02_p1_swarm_grenade.blend",       375),
    ("S03", "shot03_p2_split_radar.blend",         180),
    ("S04", "shot04_shaft_4brains_combat.blend",   645),
    ("S05", "shot05_boundary_surface_ending.blend",450),
]


def f2t(frame: float) -> float:
    """Convert 1-based Blender frame index to 0-based seconds."""
    return max(0.0, (frame - 1.0) / FPS)


def ensure_terraria_samples():
    """Copy authentic Terraria WAV samples from EP02 into EP03/audio/terraria_sfx if missing."""
    TERRARIA_SFX_DIR.mkdir(parents=True, exist_ok=True)
    if EP02_TERRARIA_SFX_DIR.exists():
        for wav in EP02_TERRARIA_SFX_DIR.glob("*.wav"):
            dst = TERRARIA_SFX_DIR / wav.name
            if not dst.exists():
                shutil.copy2(wav, dst)


# =============================================================================
# CORE 48kHz STEREO DSP & SAMPLE ENGINE
# =============================================================================
class StereoStem:
    def __init__(self, dur_sec: float, seed: int = 202603):
        self.dur = dur_sec
        self.n = int(round(dur_sec * SR))
        self.L = np.zeros(self.n, dtype=np.float64)
        self.R = np.zeros(self.n, dtype=np.float64)
        self.rng = np.random.default_rng(seed)

    def add(self, t0: float, sig_l: np.ndarray, sig_r: np.ndarray | None = None, gain: float = 1.0, pan: float = 0.0):
        if sig_l is None or len(sig_l) == 0:
            return
        if sig_r is None:
            gl = gain * math.sqrt(max(0.0, 0.5 * (1.0 - pan))) * 1.41421356
            gr = gain * math.sqrt(max(0.0, 0.5 * (1.0 + pan))) * 1.41421356
            sl, sr_s = sig_l * gl, sig_l * gr
        else:
            if abs(pan) > 1e-3:
                gl = gain * math.sqrt(max(0.0, 0.5 * (1.0 - pan))) * 1.41421356
                gr = gain * math.sqrt(max(0.0, 0.5 * (1.0 + pan))) * 1.41421356
                sl, sr_s = sig_l * gl, sig_r * gr
            else:
                sl, sr_s = sig_l * gain, sig_r * gain
        i0 = int(round(t0 * SR))
        if i0 >= self.n or i0 + len(sl) <= 0:
            return
        src0 = max(0, -i0)
        dst0 = max(0, i0)
        ln = min(len(sl) - src0, self.n - dst0)
        if ln > 0:
            self.L[dst0:dst0 + ln] += sl[src0:src0 + ln]
            self.R[dst0:dst0 + ln] += sr_s[src0:src0 + ln]

    def duck_window(self, t0: float, t1: float, level: float = 0.08, xfade: float = 0.03):
        i0 = max(0, min(self.n, int(round(t0 * SR))))
        i1 = max(0, min(self.n, int(round(t1 * SR))))
        if i1 <= i0:
            return
        xf = min(int(xfade * SR), max(1, (i1 - i0) // 4))
        env = np.ones(self.n, dtype=np.float64)
        env[i0:i1] = level
        if i0 - xf >= 0:
            env[i0 - xf:i0] = np.linspace(1.0, level, xf)
        if i1 + xf <= self.n:
            env[i1:i1 + xf] = np.linspace(level, 1.0, xf)
        self.L *= env
        self.R *= env

    def hard_cut_silence(self, t_cut: float, fade_ms: float = 8.0):
        ic = max(0, min(self.n, int(round(t_cut * SR))))
        xf = min(ic, int(fade_ms * 0.001 * SR))
        if xf > 0:
            self.L[ic - xf:ic] *= np.linspace(1.0, 0.0, xf)
            self.R[ic - xf:ic] *= np.linspace(1.0, 0.0, xf)
        self.L[ic:] = 0.0
        self.R[ic:] = 0.0

    def soft_limit(self, ceiling: float = 0.92):
        # Gentle tape saturation + peak ceiling normalization (never clips!)
        peak = max(float(np.max(np.abs(self.L))), float(np.max(np.abs(self.R))), 1e-9)
        if peak > ceiling:
            self.L = np.tanh(self.L / (peak * 0.85)) * ceiling
            self.R = np.tanh(self.R / (peak * 0.85)) * ceiling
            p2 = max(float(np.max(np.abs(self.L))), float(np.max(np.abs(self.R))), 1e-9)
            if p2 > ceiling:
                self.L *= ceiling / p2
                self.R *= ceiling / p2

    def save_wav(self, out_path: Path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self.soft_limit(0.92)
        inter = np.empty(self.n * 2, dtype=np.int16)
        inter[0::2] = np.clip(self.L * 32767.0, -32767, 32767).astype(np.int16)
        inter[1::2] = np.clip(self.R * 32767.0, -32767, 32767).astype(np.int16)
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(inter.tobytes())
        rms = math.sqrt(0.5 * float(np.mean(self.L ** 2 + self.R ** 2)))
        pk = max(float(np.max(np.abs(self.L))), float(np.max(np.abs(self.R))))
        return rms, pk


def lp(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (freqs / max(15.0, cutoff_hz)) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def hp(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (max(10.0, cutoff_hz) / np.maximum(1.0, freqs)) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def bp(x: np.ndarray, lo_hz: float, hi_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    X = np.fft.rfft(x)
    H_hi = 1.0 / np.sqrt(1.0 + (lo_hz / np.maximum(1.0, freqs)) ** 4)
    H_lo = 1.0 / np.sqrt(1.0 + (freqs / max(20.0, hi_hz)) ** 4)
    return np.fft.irfft(X * H_hi * H_lo, n=len(x))


def add_reverb(x: np.ndarray, decay: float = 0.62, tail_sec: float = 0.85,
               delays_ms=(29, 63, 109, 173, 251, 359, 487)) -> np.ndarray:
    pad = int(tail_sec * SR)
    y = np.zeros(len(x) + pad, dtype=np.float64)
    y[:len(x)] += x
    for idx, dm in enumerate(delays_ms):
        sh = int(dm * 0.001 * SR)
        g = (decay ** (idx + 1)) * 0.34
        if sh + len(x) <= len(y):
            y[sh:sh + len(x)] += lp(x, max(600.0, 2800.0 - idx * 260.0)) * g
    return y


def load_wav_file(path: Path, pitch_st: float = 0.0):
    if not path.exists():
        return None, None
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr_in = wf.getframerate()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    sl, sr_s = (arr[0::2], arr[1::2]) if ch == 2 else (arr, arr.copy())
    # Resample to SR and apply pitch_st simultaneously
    ratio = (2.0 ** (pitch_st / 12.0)) * (sr_in / float(SR))
    if abs(ratio - 1.0) > 1e-4:
        new_len = max(16, int(round(len(sl) / ratio)))
        xp = np.linspace(0.0, len(sl) - 1.0, len(sl))
        xq = np.linspace(0.0, len(sl) - 1.0, new_len)
        sl = np.interp(xq, xp, sl)
        sr_s = np.interp(xq, xp, sr_s)
    return sl, sr_s


def add_terraria(stem: StereoStem, name: str, t0: float, gain: float = 1.0,
                 pan: float = 0.0, pitch_st: float = 0.0, reverb: float = 0.0, lp_hz: float = 0.0,
                 clarity_boost: bool = False):
    sl, sr_s = load_wav_file(TERRARIA_SFX_DIR / f"{name}.wav", pitch_st)
    if sl is None:
        return False
    if clarity_boost or name.startswith("Roar"):
        # Presence & sub-bite boost so Boss roars cut clearly through explosions & mobile speakers!
        sl = sl * 1.15 + bp(sl, 900.0, 4200.0) * 0.55 + lp(sl, 180.0) * 0.35
        sr_s = sr_s * 1.15 + bp(sr_s, 900.0, 4200.0) * 0.55 + lp(sr_s, 180.0) * 0.35
    if lp_hz > 20.0:
        sl = lp(sl, lp_hz)
        sr_s = lp(sr_s, lp_hz)
    if reverb > 0.01:
        sl = add_reverb(sl, decay=reverb)
        sr_s = add_reverb(sr_s, decay=reverb)
    stem.add(t0, sl, sr_s, gain=gain, pan=pan)
    return True


def synth_gasmask_breathing(rng, dur: float, rate_hz: float = 0.95, intensity: float = 1.0):
    """Close-mic 1st-person gas-mask respirator breathing: crisp inhale valve hiss + warm rubber-cup exhale."""
    n = max(64, int(dur * SR))
    tt = np.arange(n) / SR
    phase = (tt * rate_hz) % 1.0
    # Inhale: 0.0..0.38 (sharp air intake + rubber valve flutter), Exhale: 0.44..0.88 (heavy chesty puff)
    inh = np.where((phase >= 0.02) & (phase <= 0.38), np.maximum(0.0, np.sin(np.pi * (phase - 0.02) / 0.36)) ** 1.3, 0.0)
    exh = np.where((phase >= 0.44) & (phase <= 0.88), np.maximum(0.0, np.sin(np.pi * (phase - 0.44) / 0.44)) ** 1.1, 0.0)
    noise = rng.standard_normal(n)
    # Inhale has crisp upper-mid filter hiss (700..3800 Hz) + slight nasal resonance
    inh_sig = (bp(noise, 700, 3800) * 0.85 + bp(noise, 260, 750) * 0.45) * inh
    # Exhale has deep warm mask-cup air blast (220..1800 Hz) + crisp valve click/flutter
    exh_sig = (bp(noise, 220, 1850) * 1.05 + bp(noise, 1800, 4600) * 0.32) * exh
    # Subtle micro-flutter on exhale valve
    exh_sig *= (0.85 + 0.15 * np.sin(2 * np.pi * 24.0 * tt))
    fade = np.minimum(1.0, tt / 0.15) * np.minimum(1.0, (dur - tt) / 0.20)
    return np.tanh((inh_sig + exh_sig) * 1.15) * fade * intensity


# =============================================================================
# PHYSICAL FOLEY & CINEMA SFX GENERATORS
# =============================================================================
def synth_footstep(rng, wet: float = 0.5, metal: float = 0.0):
    tt = np.arange(int(0.16 * SR)) / SR
    heel = np.sin(2 * np.pi * (115.0 * np.exp(-tt * 28.0) + 46.0) * tt) * np.exp(-tt * 32.0) * 0.65
    gravel = bp(rng.standard_normal(len(tt)), 420, 3400) * np.exp(-tt * 26.0) * 0.72
    splash = bp(rng.standard_normal(len(tt)), 1400, 6200) * np.exp(-tt * 34.0) * (0.45 * wet)
    tyvek = bp(rng.standard_normal(len(tt)), 2200, 6800) * np.exp(-tt * 19.0) * 0.22
    sig = heel + gravel + splash + tyvek
    if metal > 0.01:
        clank = (
            np.sin(2 * np.pi * 310.0 * tt) * 0.35
            + np.sin(2 * np.pi * 685.0 * tt) * 0.25
            + np.sin(2 * np.pi * 1140.0 * tt) * 0.16
        ) * np.exp(-tt * 22.0) * metal
        sig += clank
    return sig


def synth_skid_brake(rng, dur: float = 0.36):
    tt = np.arange(int(dur * SR)) / SR
    env = np.minimum(1.0, tt / 0.03) * np.exp(-tt * 6.5)
    gravel = bp(rng.standard_normal(len(tt)), 480, 4400) * env * 0.95
    thud = np.sin(2 * np.pi * (88.0 * np.exp(-tt * 14.0) + 38.0) * tt) * np.exp(-tt * 16.0) * 0.65
    return add_reverb(gravel + thud, 0.42, 0.45)


def synth_head_whoosh(rng, dur: float = 0.28, intensity: float = 0.55):
    """Organic cloth/gas-mask collar turn + subtle air whoosh for Left/Right/Up head whips."""
    tt = np.arange(int(dur * SR)) / SR
    env = np.sin(np.pi * tt / dur) ** 1.4
    air = bp(rng.standard_normal(len(tt)), 180, 950) * env * 0.75
    suit = bp(rng.standard_normal(len(tt)), 1400, 4800) * env * 0.36
    return (air + suit) * intensity


def synth_revolver_shot(rng):
    """Heavy cavern Undertaker revolver gunshot with crack, low punch, and echoing tail."""
    tt = np.arange(int(0.55 * SR)) / SR
    crack = bp(rng.standard_normal(len(tt)), 1100, 8200) * np.exp(-tt * 42.0) * 1.95
    punch = np.sin(2 * np.pi * (175.0 * np.exp(-tt * 35.0) + 52.0) * tt) * np.exp(-tt * 18.0) * 1.35
    body = lp(rng.standard_normal(len(tt)), 580) * np.exp(-tt * 14.0) * 1.45
    metal_ring = np.sin(2 * np.pi * 2480.0 * tt) * np.exp(-tt * 55.0) * 0.18
    dry = np.tanh((crack + punch + body + metal_ring) * 1.15)
    return add_reverb(dry, decay=0.66, tail_sec=0.95)


def synth_flare_launch(rng):
    """Hollow heavy double-barrel emergency flare gun THOOM + magnesium hiss streak."""
    tt = np.arange(int(0.65 * SR)) / SR
    thoom = np.sin(2 * np.pi * (140.0 * np.exp(-tt * 22.0) + 58.0) * tt) * np.exp(-tt * 14.0) * 1.45
    pop = bp(rng.standard_normal(len(tt)), 260, 1400) * np.exp(-tt * 24.0) * 1.25
    hiss = bp(rng.standard_normal(len(tt)), 2400, 9200) * np.minimum(1.0, tt / 0.03) * np.exp(-tt * 3.2) * 0.65
    return add_reverb(np.tanh(thoom + pop + hiss), decay=0.58, tail_sec=0.75)


def synth_grenade_boom(rng, dur: float = 2.6, intensity: float = 1.0, shrapnel_metal: float = 0.8):
    tt = np.arange(int(dur * SR)) / SR
    sub = np.sin(2 * np.pi * (62.0 * np.exp(-tt * 3.6) + 23.0) * tt) * np.exp(-tt * 2.0) * 1.45
    blast = lp(rng.standard_normal(len(tt)), 460) * np.exp(-tt * 2.5) * 2.35
    crack = bp(rng.standard_normal(len(tt)), 750, 5600) * np.exp(-tt * 26.0) * 1.75
    rubble_imp = (rng.random(len(tt)) > 0.9965).astype(float) * rng.uniform(-1, 1, len(tt))
    rubble = lp(rubble_imp, 1400) * np.exp(-np.maximum(0.0, tt - 0.22) * 1.5) * (tt > 0.14) * 2.5
    # Metallic shrapnel pings against steel cage shield!
    pings = np.zeros_like(tt)
    if shrapnel_metal > 0.01:
        for t_p, f_p in [(0.06, 2650), (0.11, 3420), (0.15, 1980), (0.21, 4120), (0.29, 2890)]:
            i_p = int(t_p * SR)
            if i_p < len(tt):
                t_loc = tt[i_p:] - tt[i_p]
                pings[i_p:] += np.sin(2 * np.pi * f_p * t_loc) * np.exp(-t_loc * 32.0) * 0.30 * shrapnel_metal
    sig = np.tanh((sub + blast + crack + rubble + pings) * 1.05) * intensity
    return add_reverb(sig, decay=0.68, tail_sec=1.0)


def synth_heartbeat(dur: float = 0.55, f_base: float = 48.0):
    tt = np.arange(int(dur * SR)) / SR
    lub = np.sin(2 * np.pi * (f_base * np.exp(-tt * 6.0) + 26.0) * tt) * np.exp(-tt * 14.0)
    t2 = np.maximum(0.0, tt - 0.17)
    dub = (tt >= 0.17) * np.sin(2 * np.pi * (f_base * 1.15 * np.exp(-t2 * 7.5) + 28.0) * t2) * np.exp(-t2 * 16.0) * 1.25
    return lub + dub


def synth_steel_gate_slam(rng):
    tt = np.arange(int(0.95 * SR)) / SR
    impact = lp(rng.standard_normal(len(tt)), 420) * np.exp(-tt * 16.0) * 1.35
    ring = (
        np.sin(2 * np.pi * 186.0 * tt) * 0.55
        + np.sin(2 * np.pi * 392.0 * tt) * 0.42
        + np.sin(2 * np.pi * 742.0 * tt) * 0.28
        + np.sin(2 * np.pi * 1290.0 * tt) * 0.18
    ) * np.exp(-tt * 5.8)
    clack = bp(rng.standard_normal(len(tt)), 1200, 5200) * np.exp(-np.maximum(0.0, tt - 0.08) * 35.0) * (tt >= 0.08) * 0.65
    return add_reverb(np.tanh(impact + ring + clack), decay=0.58, tail_sec=0.8)


def synth_wet_flesh_tear(rng, dur: float = 1.15):
    tt = np.arange(int(dur * SR)) / SR
    squelch_mod = 0.5 + 0.5 * np.sin(2 * np.pi * (7.5 + 9.0 * tt) * tt)
    wet = bp(rng.standard_normal(len(tt)), 320, 2600) * squelch_mod * np.sin(np.pi * tt / dur) ** 0.7 * 0.95
    bone_imp = (rng.random(len(tt)) > 0.9985).astype(float) * rng.uniform(-1, 1, len(tt))
    bones = bp(bone_imp, 900, 4800) * 4.5
    low_rip = lp(rng.standard_normal(len(tt)), 240) * np.sin(np.pi * tt / dur) * 0.95
    return add_reverb(np.tanh(wet + bones + low_rip), decay=0.55, tail_sec=0.65)


def synth_drip(rng):
    tt = np.arange(int(0.11 * SR)) / SR
    f_d = 1220.0 + 980.0 * (tt / 0.11)
    return add_reverb(np.sin(2 * np.pi * np.cumsum(f_d) / SR) * np.exp(-tt * 38.0) * 0.45, decay=0.52, tail_sec=0.5)


def synth_radar_beep(dur: float = 0.075, freq: float = 1860.0):
    tt = np.arange(int(dur * SR)) / SR
    env = np.minimum(1.0, tt / 0.004) * np.minimum(1.0, (dur - tt) / 0.012)
    return (np.sin(2 * np.pi * freq * tt) + 0.22 * np.sin(2 * np.pi * freq * 2.0 * tt)) * env * 0.42


# =============================================================================
# PER-SHOT CINEMA SFX COMPOSITIONS (EXACT FRAME-ACCURATE SYNC!)
# =============================================================================
def build_s01_stems():
    """Shot 01 (F1..201 = 6.70s): Distant Scream + Sprint + Skid + L->R Glance + 20 Eyes + Yellow Card."""
    dur = 201 / FPS
    amb = StereoStem(dur, seed=3011)
    fol = StereoStem(dur, seed=3012)
    bos = StereoStem(dur, seed=3013)

    # 1) Ch 1: Damp Crimson Cavern Ambience + Organic Flesh Pulse + Drips
    tt = np.arange(amb.n) / SR
    sub_l = lp(amb.rng.standard_normal(amb.n), 145) * 0.48 + np.sin(2 * np.pi * 41.0 * tt) * 0.16 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.9 * tt))
    sub_r = lp(amb.rng.standard_normal(amb.n), 145) * 0.48 + np.sin(2 * np.pi * 41.6 * tt) * 0.16 * (0.7 + 0.3 * np.cos(2 * np.pi * 0.9 * tt))
    amb.add(0.0, sub_l, sub_r, gain=0.28)
    for fr_d in (28, 79, 96, 111):
        amb.add(f2t(fr_d), synth_drip(amb.rng), gain=0.22, pan=float(amb.rng.uniform(-0.55, 0.55)))
    # Sizzling crimson spore mist around the shattered 3rd Heart (F74..148)
    t_mist_len = f2t(148) - f2t(74)
    tm = np.arange(int(t_mist_len * SR)) / SR
    mist = bp(amb.rng.standard_normal(len(tm)), 1800, 7400) * (0.65 + 0.35 * np.sin(2 * np.pi * 3.2 * tm)) * np.minimum(1.0, tm / 0.25)
    amb.add(f2t(74), mist, mist * 0.92, gain=0.14)

    # 2) Ch 2: Sprint Footsteps (exact 2.85 steps/sec synced to polish_shot01_camera_damping!),
    #          Skid Brake, Left->Right Glance Head Whooshes & Gas-Mask Breathing, Whip-Tilt Up!
    step_dt = 1.0 / 2.85  # Matches `stride_ph = t * 2.85 * tau`
    t_step = 0.08
    idx_s = 0
    while t_step < f2t(75):
        pan = -0.15 if idx_s % 2 == 0 else 0.15
        g_step = 0.58 * (1.0 - 0.35 * max(0.0, (t_step - f2t(62)) / (f2t(76) - f2t(62))))
        fol.add(t_step, synth_footstep(fol.rng, wet=0.65), gain=g_step, pan=pan)
        t_step += step_dt
        idx_s += 1

    # Skid brake onto Lao Zhao's glowing yellow hard hat (F76..84)
    fol.add(f2t(76), synth_skid_brake(fol.rng, dur=0.38), gain=0.72, pan=0.05)

    # Left -> Right frantic headlamp search glance whooshes & nervous mask breaths!
    fol.add(f2t(85),  synth_head_whoosh(fol.rng, dur=0.30, intensity=0.62), gain=0.75, pan=-0.38)  # Glance LEFT
    fol.add(f2t(99),  synth_head_whoosh(fol.rng, dur=0.34, intensity=0.72), gain=0.82, pan=0.38)   # Whip-glance RIGHT
    fol.add(f2t(114), synth_head_whoosh(fol.rng, dur=0.28, intensity=0.88), gain=0.92, pan=0.0)    # Explosive Whip UP!

    # Close-mic gas-mask heavy sprint panting & horrified gasp (clear, intimate helmet-cam breathing!)
    fol.add(f2t(42), synth_gasmask_breathing(fol.rng, dur=f2t(148) - f2t(42), rate_hz=1.25, intensity=0.82), gain=0.72)
    pant_l, pant_r = load_wav_file(EP02_VOICE_HOTFIX_DIR / "v09_pov_pant.wav", pitch_st=-1.0)
    if pant_l is not None:
        n_p = min(len(pant_l), int(2.6 * SR))
        env_p = np.minimum(1.0, np.arange(n_p) / (0.12 * SR)) * np.minimum(1.0, (n_p - np.arange(n_p)) / (0.20 * SR))
        fol.add(f2t(42), bp(pant_l[:n_p], 280, 3400) * env_p, bp(pant_r[:n_p], 280, 3400) * env_p, gain=0.68)
    grunt_l, grunt_r = load_wav_file(EP02_VOICE_HOTFIX_DIR / "v08_pov_grunt.wav", pitch_st=1.0)
    if grunt_l is not None:
        # Startled sharp gasp on upward whip-tilt (F116)
        n_g = min(len(grunt_l), int(0.45 * SR))
        eg = np.minimum(1.0, np.arange(n_g) / (0.03 * SR)) * np.exp(-np.arange(n_g) / (0.20 * SR))
        fol.add(f2t(116), bp(grunt_l[:n_g], 320, 3600) * eg, bp(grunt_r[:n_g], 320, 3600) * eg, gain=0.85)

    # Bio-scanner quiet nervous radar ticks during stop (F80..113)
    for fr_p in (81, 91, 101, 111):
        fol.add(f2t(fr_p), synth_radar_beep(0.055, 1680.0), gain=0.24, pan=-0.42)

    # 3) Ch 3: Opening Distant Scream + 3rd Crimson Heart Shatter Blast + Passing Hearts + 20-Eyes Reveal + Post-Card Lunge!
    # 0.0s: Distant echoing scream (around T-junction ahead-right!) + distant heart shatter
    scr_l, scr_r = load_wav_file(EP02_VOICE_HOTFIX_DIR / "v10_pov_scream.wav", pitch_st=-1.5)
    if scr_l is not None:
        n_sc = min(len(scr_l), int(1.05 * SR))
        fade_sc = np.minimum(1.0, np.arange(n_sc) / (0.03 * SR)) * np.minimum(1.0, (n_sc - np.arange(n_sc)) / (0.15 * SR))
        sc_f = add_reverb(bp(scr_l[:n_sc], 360, 2500) * fade_sc, decay=0.70, tail_sec=0.85)
        bos.add(0.02, sc_f, gain=0.68, pan=0.24)
    add_terraria(bos, "Shatter", 0.04, gain=0.52, pan=0.26, pitch_st=-2.5, reverb=0.68, lp_hz=3200)
    add_terraria(bos, "Item_14", 0.02, gain=0.58, pan=0.22, pitch_st=-4.0, reverb=0.72, lp_hz=950)

    # Subtle bio-crystalline shimmer whooshes flying past shattered Crimson Hearts #1 (F13) & #2 (F32)
    for fr_h, pan_h in ((12, -0.45), (31, 0.45)):
        th = np.arange(int(0.32 * SR)) / SR
        hum = (np.sin(2 * np.pi * 165.0 * th) * 0.4 + np.sin(2 * np.pi * 248.0 * th) * 0.3) * np.sin(np.pi * th / 0.32) ** 1.4
        bos.add(f2t(fr_h), hum, gain=0.26, pan=pan_h)

    # F115..148: 20 GLOWING EYES + PHASE 1 BRAIN REVEAL!
    rev_d = f2t(148) - f2t(114)
    tr = np.arange(int(rev_d * SR)) / SR
    riser = (
        np.sin(2 * np.pi * (44.0 + 18.0 * (tr / rev_d)) * tr) * 0.58
        + np.sin(2 * np.pi * (88.5 + 37.0 * (tr / rev_d)) * tr) * 0.32
        + bp(bos.rng.standard_normal(len(tr)), 900, 3800) * (0.25 + 0.25 * np.sin(2 * np.pi * 14.0 * tr)) * 0.28
    ) * np.minimum(1.0, tr / 0.14) * (0.45 + 0.55 * (tr / rev_d))
    bos.add(f2t(114), riser, riser * 0.94, gain=0.62)
    add_terraria(bos, "Roar_2", f2t(116), gain=1.35, pan=0.0, pitch_st=-2.4, reverb=0.32)

    # F196..201: VHS tear exit + 20-Creeper lunge roar straight into Shot 02!
    tv = np.arange(int(0.14 * SR)) / SR
    vhs = bp(bos.rng.standard_normal(len(tv)), 900, 6800) * np.exp(-tv * 28.0) * 0.72
    bos.add(f2t(196), vhs, vhs * 0.95, gain=0.65)
    add_terraria(bos, "Roar_0", f2t(196), gain=1.42, pitch_st=-1.8, reverb=0.28)
    add_terraria(bos, "Roar_1", f2t(197), gain=0.92, pan=-0.35, pitch_st=-1.0, reverb=0.25)
    add_terraria(bos, "Roar_1", f2t(198), gain=0.92, pan=0.35, pitch_st=0.5, reverb=0.25)

    # Duck cave ambience & boss bed sharply during Dave Yellow Freeze Card (F149..196.5) so Ch 4 hits clean!
    amb.duck_window(f2t(149), f2t(196.5), level=0.08, xfade=0.025)
    fol.duck_window(f2t(149), f2t(196.5), level=0.05, xfade=0.025)
    bos.duck_window(f2t(149), f2t(195.5), level=0.08, xfade=0.025)

    return amb, fol, bos


def build_s02_stems():
    """Shot 02 Option A (F1..375 = 12.50s): Backpedal -> Grab Crate Revolver (F65) -> 5+1 Shots -> 2 Elevator Glances -> Visor Slam + Sleeve Slash -> Grenade #1 Wipe!"""
    dur = 375 / FPS
    amb = StereoStem(dur, seed=3021)
    fol = StereoStem(dur, seed=3022)
    bos = StereoStem(dur, seed=3023)

    # Ch 1: Intense combat crimson cave drone + 20-Creeper wet swarming flutter (stops after F303 wipe!)
    tt = np.arange(amb.n) / SR
    drone = lp(amb.rng.standard_normal(amb.n), 170) * 0.55 + np.sin(2 * np.pi * 48.0 * tt) * 0.22
    swarm_env = np.where(tt < f2t(286), 1.0, np.exp(-(tt - f2t(286)) * 10.0))
    swarm = bp(amb.rng.standard_normal(amb.n), 240, 1400) * (0.55 + 0.45 * np.sin(2 * np.pi * 9.5 * tt)) * swarm_env * 0.34
    amb.add(0.0, drone + swarm, drone * 0.94 + swarm * 0.90, gain=0.34)

    # Ch 2: Continuous backward footsteps (`2.45 steps/sec`), crate revolver grab (`F65`),
    #       2 damped over-the-shoulder glance whooshes (`F147, F187`), visor slam tinnitus (`F210`),
    #       Tyvek sleeve tear (`F212`), Grenade #1 pin+throw (`F248, F274`), 3 Tissue Samples (`F316..338`)!
    t_s = f2t(8)
    idx = 0
    while t_s < f2t(234):
        is_metal = 1.0 if t_s >= f2t(204) else 0.0
        fol.add(t_s, synth_footstep(fol.rng, wet=0.55, metal=is_metal), gain=0.54, pan=-0.16 if idx % 2 == 0 else 0.16)
        t_s += 1.0 / 2.45
        idx += 1

    # F54..58: Lao Chen draws Undertaker revolver straight from his waist holster + hammer cock!
    tc = np.arange(int(0.18 * SR)) / SR
    cock = (bp(fol.rng.standard_normal(len(tc)), 1600, 6200) * np.exp(-tc * 38.0)
            + np.sin(2 * np.pi * 2450.0 * tc) * np.exp(-tc * 45.0) * 0.42)
    fol.add(f2t(56), cock, gain=0.72, pan=-0.18)

    # Earlier, gentler peripheral over-the-shoulder glance whooshes checking the elevator behind!
    fol.add(f2t(108), synth_head_whoosh(fol.rng, 0.34, 0.56), gain=0.68, pan=-0.30)
    fol.add(f2t(126), synth_head_whoosh(fol.rng, 0.28, 0.50), gain=0.62, pan=0.22)
    fol.add(f2t(156), synth_head_whoosh(fol.rng, 0.34, 0.60), gain=0.72, pan=-0.30)
    fol.add(f2t(174), synth_head_whoosh(fol.rng, 0.28, 0.54), gain=0.66, pan=0.22)

    # F210: Hit-Creeper #2 slams straight into POV visor + 0.85s Darkness debuff ear-ring tinnitus!
    t_tn = np.arange(int(0.92 * SR)) / SR
    thud_v = lp(fol.rng.standard_normal(len(t_tn)), 320) * np.exp(-t_tn * 22.0) * 1.45
    tinn = np.sin(2 * np.pi * 3840.0 * t_tn) * np.minimum(1.0, t_tn / 0.02) * np.exp(-t_tn * 2.6) * 0.24
    fol.add(f2t(210), thud_v + tinn, thud_v + tinn * 0.92, gain=0.86)

    # F212: Lao Chen's thin Tyvek sleeve slashed!
    trp = np.arange(int(0.26 * SR)) / SR
    rip = bp(fol.rng.standard_normal(len(trp)), 1200, 6800) * np.exp(-trp * 12.0) * 0.95
    fol.add(f2t(212), rip, gain=0.76, pan=-0.32)
    add_terraria(fol, "NPC_Hit_1", f2t(212), gain=0.62, pan=-0.30, pitch_st=-2.0, reverb=0.35)

    # F228..281: Grenade #1 pin pull + thrown OUTSIDE doorway (`F248`) -> dash inside & SLAM iron gate (`F268..281`)!
    tp = np.arange(int(0.14 * SR)) / SR
    pin = (np.sin(2 * np.pi * 3650.0 * tp) + 0.6 * np.sin(2 * np.pi * 5120.0 * tp)) * np.exp(-tp * 38.0)
    fol.add(f2t(228), pin, gain=0.62, pan=-0.16)
    fol.add(f2t(248), synth_head_whoosh(fol.rng, 0.28, 0.88), gain=0.84, pan=-0.10)
    fol.add(f2t(268), synth_steel_gate_slam(fol.rng), gain=0.90, pan=-0.15)

    # F302, F312, F322: 3 Wet Tissue Samples blasted through iron bars onto steel cage grate!
    for fr_ts, pan_ts in ((302, -0.22), (312, 0.14), (322, -0.05)):
        tts = np.arange(int(0.18 * SR)) / SR
        slap = bp(fol.rng.standard_normal(len(tts)), 260, 1900) * np.exp(-tts * 26.0) * 0.85
        grate = np.sin(2 * np.pi * 480.0 * tts) * np.exp(-tts * 32.0) * 0.22
        fol.add(f2t(fr_ts), slap + grate, gain=0.65, pan=pan_ts)

    # Ch 3: Lao Chen's 6 Undertaker Revolver Shots (`F84, 102, 120, 140, 178, 218`) + Creeper Pops + Teleport + Grenade #1 Wipe (`F286`)!
    shot_pans = [-0.12, -0.06, -0.14, -0.08, -0.12, -0.05]
    for fr_sh, pan_sh in zip((84, 102, 120, 140, 178, 218), shot_pans):
        bos.add(f2t(fr_sh), synth_revolver_shot(bos.rng), gain=0.86, pan=pan_sh)
        add_terraria(bos, "NPC_Killed_1", f2t(fr_sh + 2), gain=0.62, pan=-pan_sh, pitch_st=float(bos.rng.uniform(-2.0, 1.5)), reverb=0.42)
        add_terraria(bos, "Item_17", f2t(fr_sh + 1), gain=0.35, pan=-pan_sh, pitch_st=-1.0)

    # Close-mic panicked gas-mask panting during S02 combat retreat + shocked gasp on visor slam
    fol.add(f2t(4), synth_gasmask_breathing(fol.rng, dur=f2t(365) - f2t(4), rate_hz=1.35, intensity=0.76), gain=0.64)

    # Brain teleport whoosh & roar (F118)
    add_terraria(bos, "Roar_2", f2t(118), gain=1.05, pan=0.22, pitch_st=0.5, reverb=0.32)

    # Creeper dive screeches during retreat (F30, F164, F206, F255)
    for fr_c, p_c in ((30, 0.24), (164, 0.25), (206, 0.0), (255, 0.12)):
        add_terraria(bos, "Roar_1", f2t(fr_c), gain=0.95, pan=p_c, pitch_st=float(bos.rng.uniform(-1.5, 0.5)), reverb=0.28)

    # F286: GRENADE #1 DETONATION DOWN CORRIDOR — wipes all remaining 14 Creepers BEFORE reaching the closed gate!
    add_terraria(bos, "Item_14", f2t(286), gain=0.95, pitch_st=-2.2, reverb=0.65)
    bos.add(f2t(286), synth_grenade_boom(bos.rng, dur=2.6, intensity=0.96, shrapnel_metal=0.9), gain=0.92)
    for k in range(4):
        add_terraria(bos, "NPC_Killed_1", f2t(288 + k * 2), gain=0.52, pan=float(bos.rng.uniform(-0.55, 0.55)), pitch_st=-2.5 + k * 0.8, reverb=0.5)

    # F342..375: Ominous solidification sub-swell handing off into Shot 03!
    tsw = np.arange(int((f2t(375) - f2t(340)) * SR)) / SR
    swell = np.sin(2 * np.pi * (38.0 + 20.0 * tsw / tsw[-1]) * tsw) * (tsw / tsw[-1]) ** 1.6 * 0.65
    bos.add(f2t(340), swell, swell * 0.96, gain=0.68)

    return amb, fol, bos


def build_s03_stems():
    """Shot 03 (F1..180 = 6.00s): Pure Shock P2 Brain Split -> Slam Closed Bars (F86) -> Pull Red Lever (F114) -> Catapult Ascent!"""
    dur = 180 / FPS
    amb = StereoStem(dur, seed=3031)
    fol = StereoStem(dur, seed=3032)
    bos = StereoStem(dur, seed=3033)

    # Ch 1: F1..16 eerie dread stillness -> deep cavern sub -> F122..180 catapult elevator shaft wind roar!
    tt = np.arange(amb.n) / SR
    cav_env = np.where(tt < f2t(16), 0.16, np.minimum(1.0, (tt - f2t(16)) / 0.4 + 0.16))
    cav = lp(amb.rng.standard_normal(amb.n), 150) * 0.46 * cav_env
    shaft_env = np.where(tt < f2t(120), 0.0, np.minimum(1.0, (tt - f2t(120)) / 0.55))
    shaft_wind = (lp(amb.rng.standard_normal(amb.n), 280) * 0.85
                  + bp(amb.rng.standard_normal(amb.n), 320, 1600) * 0.35) * shaft_env
    amb.add(0.0, cav + shaft_wind, cav * 0.95 + shaft_wind * 0.92, gain=0.38)

    # Ch 2: F114 Red Ascent Lever CLUNK-YANK -> F122..180 Hoist Motor Whine + Steel Cable Shriek + Rail Sparks!
    tl = np.arange(int(0.25 * SR)) / SR
    lever = (lp(fol.rng.standard_normal(len(tl)), 550) * np.exp(-tl * 26.0) * 1.15
             + np.sin(2 * np.pi * 420.0 * tl) * np.exp(-tl * 22.0) * 0.58)
    fol.add(f2t(114), lever, gain=0.92, pan=0.22)

    t_cab_dur = f2t(180) - f2t(121)
    tcab = np.arange(int(t_cab_dur * SR)) / SR
    ramp = np.minimum(1.0, tcab / 0.45)
    f_whine = 220.0 + 520.0 * ramp + 28.0 * np.sin(2 * np.pi * 6.5 * tcab)
    cable = (
        np.sin(2 * np.pi * np.cumsum(f_whine) / SR) * 0.24
        + bp(fol.rng.standard_normal(len(tcab)), 1600, 5600) * (0.35 + 0.25 * np.sin(2 * np.pi * 11.0 * tcab)) * 0.35
    ) * ramp
    sp_imp = (fol.rng.random(len(tcab)) > 0.9960).astype(float) * fol.rng.uniform(-1, 1, len(tcab))
    sparks = bp(sp_imp, 2600, 9200) * np.exp(-tcab * 1.4) * 3.2
    fol.add(f2t(121), cable + sparks, cable * 0.94 + sparks * 0.85, gain=0.68)

    # Close-mic terrified gas-mask panting inside elevator cage (S03)
    fol.add(f2t(4), synth_gasmask_breathing(fol.rng, dur=f2t(145) - f2t(4), rate_hz=1.42, intensity=0.84), gain=0.72)

    # Ch 3: P2 Brain Split (F18..52) + Giant Heartbeat + Split-Brain Slams Closed Bars (F84..86)!
    bos.add(f2t(18), synth_wet_flesh_tear(bos.rng, dur=1.25), gain=0.94, pan=0.0)
    add_terraria(bos, "Dig_1", f2t(22), gain=0.72, pitch_st=-6.5, reverb=0.40)
    add_terraria(bos, "Dig_2", f2t(30), gain=0.75, pitch_st=-7.5, reverb=0.40)
    add_terraria(bos, "Roar_0", f2t(32), gain=1.48, pitch_st=-2.0, reverb=0.30)

    for fr_hb in (34, 52, 70, 90, 108):
        bos.add(f2t(fr_hb), synth_heartbeat(0.55, 48.0), gain=0.82)

    # F84..86: Enraged Split-Brain SLAMS violently against the closed steel bars + point-blank Boss ROAR!
    bos.add(f2t(84), synth_steel_gate_slam(bos.rng), gain=1.05, pan=0.0)
    add_terraria(bos, "Roar_0", f2t(84), gain=1.55, pitch_st=-1.4, reverb=0.25)
    add_terraria(bos, "NPC_Hit_1", f2t(86), gain=0.82, pitch_st=-4.5, reverb=0.35)
    add_terraria(bos, "Roar_2", f2t(120), gain=1.18, pitch_st=-2.2, reverb=0.32)

    return amb, fol, bos


def build_s04_stems():
    """Shot 04 (F1..645 = 21.50s): Shaft Ascent -> 4 Brains Phase -> Double Flare (On Fire!) -> Grenade #2 Knockback -> Solidify Charge!"""
    dur = 645 / FPS
    amb = StereoStem(dur, seed=3041)
    fol = StereoStem(dur, seed=3042)
    bos = StereoStem(dur, seed=3043)

    # Ch 1: Continuous high-speed vertical elevator shaft cable shriek + cage rattle + wind
    tt = np.arange(amb.n) / SR
    wind = lp(amb.rng.standard_normal(amb.n), 290) * 0.72 + bp(amb.rng.standard_normal(amb.n), 320, 1400) * 0.24
    c_mod = 0.65 + 0.35 * np.sin(2 * np.pi * 4.2 * tt)
    cable = bp(amb.rng.standard_normal(amb.n), 1500, 4800) * c_mod * 0.18 + np.sin(2 * np.pi * 610.0 * tt) * 0.06
    rattle_imp = (amb.rng.random(amb.n) > 0.9991).astype(float) * amb.rng.uniform(-1, 1, amb.n)
    rattle = bp(rattle_imp, 350, 2200) * 1.45
    amb.add(0.0, wind + cable + rattle, wind * 0.94 + cable * 0.92 + rattle * 0.85, gain=0.36)

    # Ch 2: Flare Gun Draw & Double Shots (F104, F168) + Wall Flare Explosion (F114) + Grenade #2 Drop (F362..394)!
    # F58: Instant standing flare gun draw click
    tdr = np.arange(int(0.14 * SR)) / SR
    fol.add(f2t(58), bp(fol.rng.standard_normal(len(tdr)), 1400, 5600) * np.exp(-tdr * 35.0), gain=0.52, pan=0.15)
    # F104: Flare Shot #1 (pierces Bottom-Left Ghost -> F114 small rock-wall explosion + wall fire!)
    fol.add(f2t(104), synth_flare_launch(fol.rng), gain=0.92, pan=-0.28)
    add_terraria(bos, "Item_14", f2t(114), gain=0.46, pan=-0.38, pitch_st=4.5, reverb=0.48)
    # F168: Flare Shot #2 (hits Bottom-Right Real Brain at F176 -> IGNITES!)
    fol.add(f2t(168), synth_flare_launch(fol.rng), gain=0.96, pan=0.22)

    # F332: Last Grenade #2 pin pull + F362..394 vertical drop whistle into abyss
    tp = np.arange(int(0.14 * SR)) / SR
    fol.add(f2t(332), (np.sin(2 * np.pi * 3720.0 * tp) + 0.5 * np.sin(2 * np.pi * 5300.0 * tp)) * np.exp(-tp * 36.0), gain=0.62, pan=0.15)
    tw_d = f2t(394) - f2t(362)
    tw = np.arange(int(tw_d * SR)) / SR
    f_wh = 920.0 - 460.0 * (tw / tw_d)
    whistle = (np.sin(2 * np.pi * np.cumsum(f_wh) / SR) * 0.14 + bp(fol.rng.standard_normal(len(tw)), 500, 2400) * 0.42) * np.sin(np.pi * tw / tw_d)
    fol.add(f2t(362), whistle, gain=0.52)

    # Close-mic tense rapid gas-mask breathing during S04 shaft combat
    fol.add(f2t(4), synth_gasmask_breathing(fol.rng, dur=f2t(487) - f2t(4), rate_hz=1.28, intensity=0.72), gain=0.60)

    # Ch 3: 4 Brains Phase Through Walls (2x2 Square) + On Fire! Blaze + Grenade #2 Knockback Boom + Solidify Charge!
    # F14..36: 4 Brains phasing through shaft walls in 2x2 square formation (spatial stereo surround!)
    for fr_p, pan_p, pst in ((14, -0.65, -1.8), (20, 0.65, -2.6), (26, 0.0, -3.2)):
        add_terraria(bos, "Roar_2", f2t(fr_p), gain=1.18, pan=pan_p, pitch_st=pst, reverb=0.34)

    # Rhythmic 4-brain quad heartbeat across S04a/b (F38..385)
    for fr_hb in range(38, 385, 28):
        bos.add(f2t(fr_hb), synth_heartbeat(0.50, 46.0), gain=0.42)

    # F176..645: Roaring Magnesium `On Fire!` flame envelope on Real Brain!
    t_fire_d = f2t(645) - f2t(176)
    tf = np.arange(int(t_fire_d * SR)) / SR
    # Distance attenuation when knocked down into abyss (F396..535), then ROARING back up (F535..645)!
    dist_env = np.ones_like(tf)
    i_kb0 = int((f2t(396) - f2t(176)) * SR)
    i_kb1 = int((f2t(520) - f2t(176)) * SR)
    i_kb2 = int((f2t(585) - f2t(176)) * SR)
    if i_kb1 > i_kb0:
        dist_env[i_kb0:i_kb1] = np.linspace(1.0, 0.25, i_kb1 - i_kb0)
    if i_kb2 > i_kb1:
        dist_env[i_kb1:i_kb2] = np.linspace(0.25, 1.15, i_kb2 - i_kb1)
    dist_env[i_kb2:] = 1.15
    fire_roar = (
        lp(bos.rng.standard_normal(len(tf)), 420) * (0.7 + 0.3 * np.sin(2 * np.pi * 6.0 * tf)) * 0.85
        + bp(bos.rng.standard_normal(len(tf)), 1200, 6200) * (0.55 + 0.45 * np.sin(2 * np.pi * 15.0 * tf)) * 0.45
    ) * np.minimum(1.0, tf / 0.12) * dist_env
    bos.add(f2t(176), fire_roar, fire_roar * 0.94, gain=0.52)
    # Ignition burst + agonized Boss roar!
    add_terraria(bos, "Item_14", f2t(176), gain=0.72, pitch_st=2.5, reverb=0.35)
    add_terraria(bos, "Roar_0", f2t(178), gain=1.48, pitch_st=0.4, reverb=0.30)

    # F394: GRENADE #2 MASSIVE KNOCKBACK DETONATION (`8 · Very strong`)!
    add_terraria(bos, "Item_14", f2t(394), gain=1.00, pitch_st=-2.5, reverb=0.55)
    bos.add(f2t(394), synth_grenade_boom(bos.rng, dur=2.9, intensity=1.0, shrapnel_metal=0.75), gain=0.98)
    add_terraria(bos, "NPC_Hit_1", f2t(396), gain=0.88, pitch_st=-5.0, reverb=0.42)
    add_terraria(bos, "Roar_0", f2t(402), gain=1.35, pitch_st=-3.5, reverb=0.38)

    # F485..645: 3 Ghosts rapidly solidify + enraged burning Real Brain rockets back up scraping iron bars!
    t_ch_d = f2t(645) - f2t(485)
    tch = np.arange(int(t_ch_d * SR)) / SR
    chorus = (
        np.sin(2 * np.pi * (55.0 + 32.0 * (tch / t_ch_d)) * tch) * 0.42
        + np.sin(2 * np.pi * (82.4 + 48.0 * (tch / t_ch_d)) * tch) * 0.32
        + np.sin(2 * np.pi * (116.5 + 66.0 * (tch / t_ch_d)) * tch) * 0.24
    ) * (tch / t_ch_d) ** 1.2
    bos.add(f2t(485), chorus, chorus * 0.94, gain=0.48)
    add_terraria(bos, "Roar_0", f2t(542), gain=0.95, pitch_st=-1.5, reverb=0.68)
    add_terraria(bos, "Roar_2", f2t(572), gain=0.72, pan=-0.55, pitch_st=-2.0, reverb=0.60)
    add_terraria(bos, "Roar_2", f2t(584), gain=0.72, pan=0.55, pitch_st=-2.8, reverb=0.60)
    # Metallic scraping on cage bars (F585..645)
    t_sc_d = f2t(645) - f2t(585)
    tsc = np.arange(int(t_sc_d * SR)) / SR
    scrape = (
        bp(bos.rng.standard_normal(len(tsc)), 1800, 6400) * (0.5 + 0.5 * np.sin(2 * np.pi * 13.0 * tsc)) * 0.65
        + np.sin(2 * np.pi * (2150.0 + 380.0 * np.sin(2 * np.pi * 5.0 * tsc)) * tsc) * 0.22
    ) * np.minimum(1.0, tsc / 0.15)
    bos.add(f2t(585), scrape, scrape * 0.90, gain=0.54)

    return amb, fol, bos


def build_s05_stems():
    """Shot 05 (F1..450 = 15.00s): -38m Boundary Despawn -> 0m Night Rain Headframe -> Torn Sleeve Ichor + Samples Spread -> Sensor BEEP Cut to Silence!"""
    dur = 450 / FPS
    amb = StereoStem(dur, seed=3051)
    fol = StereoStem(dur, seed=3052)
    bos = StereoStem(dur, seed=3053)

    # Ch 1: F1..135 Decelerating shaft -> F136..360 Cold Stereo Night Rain + Wind + Slow Red Beacon Relay Clicks -> F361..450 DEAD SILENCE!
    n_sh = int(f2t(136) * SR)
    t_sh = np.arange(n_sh) / SR
    decel = np.maximum(0.22, 1.0 - 0.78 * (t_sh / f2t(136)) ** 1.3)
    sh_bed = (lp(amb.rng.standard_normal(n_sh), 260) * 0.78 + bp(amb.rng.standard_normal(n_sh), 1200, 4200) * 0.18 * decel) * decel
    amb.add(0.0, sh_bed, sh_bed * 0.95, gain=0.36)

    # F136..360: Pouring cold night rain (decorrelated stereo L/R!) + low night wind
    n_rn = int((f2t(360.5) - f2t(135.5)) * SR)
    t_rn = np.arange(n_rn) / SR
    rain_l = bp(amb.rng.standard_normal(n_rn), 750, 9500) * 0.42 + lp(amb.rng.standard_normal(n_rn), 320) * 0.28
    rain_r = bp(amb.rng.standard_normal(n_rn), 750, 9500) * 0.42 + lp(amb.rng.standard_normal(n_rn), 320) * 0.28
    wind_gust = 0.78 + 0.22 * np.sin(2 * np.pi * 0.28 * t_rn)
    amb.add(f2t(135.5), rain_l * wind_gust, rain_r * wind_gust, gain=0.46)

    # Slow hypnotic red warning beacon mechanical relay click every ~0.85s (F142..355)
    t_rel = f2t(144)
    while t_rel < f2t(355):
        tr = np.arange(int(0.045 * SR)) / SR
        clk = bp(amb.rng.standard_normal(len(tr)), 1800, 7200) * np.exp(-tr * 95.0) * 0.75
        amb.add(t_rel, clk, gain=0.48, pan=0.32)
        t_rel += 0.85

    # Ch 2: F136 Cage slams out onto 0m surface lock + F160..295 Exhausted heavy panting!
    fol.add(f2t(136), synth_steel_gate_slam(fol.rng), gain=0.92)
    # Air brake release hiss right after cage stops (F140..158)
    t_br = np.arange(int(0.55 * SR)) / SR
    hiss = bp(fol.rng.standard_normal(len(t_br)), 1600, 7800) * np.exp(-t_br * 5.2) * 0.65
    fol.add(f2t(140), hiss, hiss * 0.92, gain=0.55)

    # S05 Exhausted, ragged, super-clear close-mic gas-mask breathing in the cold surface rain (F142..358)!
    fol.add(f2t(142), synth_gasmask_breathing(fol.rng, dur=f2t(359) - f2t(142), rate_hz=0.78, intensity=0.96), gain=0.86)
    pant_l, pant_r = load_wav_file(EP02_VOICE_HOTFIX_DIR / "v09_pov_pant.wav", pitch_st=-2.0)
    if pant_l is not None:
        n_p = min(len(pant_l), int(6.8 * SR))
        env_p = np.minimum(1.0, np.arange(n_p) / (0.20 * SR)) * np.minimum(1.0, (n_p - np.arange(n_p)) / (0.35 * SR))
        fol.add(f2t(152), bp(pant_l[:n_p], 260, 3400) * env_p, bp(pant_r[:n_p], 260, 3400) * env_p, gain=0.82, pan=-0.08)

    # Ch 3: F1..48 Scraping roar suddenly CHOKES OFF at -38m -> Abyss sink groan -> F245..358 Ichor Ooze + Crimson Vein Spread + HUD Alert -> F360 KNIFE BEEP!
    # F1..48: Last frantic roar & bar scrape before hitting -38m concrete boundary
    add_terraria(bos, "Roar_0", f2t(2), gain=0.72, pitch_st=-2.0, reverb=0.55)
    bos.duck_window(f2t(48), f2t(54), level=0.12, xfade=0.04)

    # F50..135: Eerie descending low-frequency abyss groan as all 4 brains freeze & sink away
    t_ab_d = f2t(134) - f2t(50)
    tab = np.arange(int(t_ab_d * SR)) / SR
    f_ab = 68.0 - 34.0 * (tab / t_ab_d)
    abyss = (np.sin(2 * np.pi * np.cumsum(f_ab) / SR) * 0.65 + lp(bos.rng.standard_normal(len(tab)), 140) * 0.55) * np.sin(np.pi * tab / t_ab_d) ** 0.7
    bos.add(f2t(50), abyss, abyss * 0.96, gain=0.68)

    # F245..359: Ultimate Horror Payoff — alien ichor ooze, living crimson flesh veins spreading across concrete, ominous sub-dread + HUD alert beeps!
    t_sp_d = f2t(360) - f2t(244)
    tsp = np.arange(int(t_sp_d * SR)) / SR
    dread = (
        np.sin(2 * np.pi * (42.0 + 26.0 * (tsp / t_sp_d)) * tsp) * 0.52
        + np.sin(2 * np.pi * (63.5 + 39.0 * (tsp / t_sp_d)) * tsp) * 0.34
    ) * (tsp / t_sp_d) ** 1.15
    sq_mod = 0.45 + 0.55 * np.sin(2 * np.pi * (5.5 + 4.0 * tsp / t_sp_d) * tsp)
    squelch = bp(bos.rng.standard_normal(len(tsp)), 380, 2900) * sq_mod * (0.25 + 0.75 * (tsp / t_sp_d)) * 0.42
    bos.add(f2t(244), dread + squelch, dread * 0.94 + squelch * 0.90, gain=0.66)

    # HUD alert `地表异常源：0 -> 1` rapid cold clinical beeps (F290..356)
    for fr_b in range(290, 356, 12):
        bos.add(f2t(fr_b), synth_radar_beep(0.065, 2120.0), gain=0.46, pan=0.28)

    # F360: Razor-sharp single electronic sensor BEEP, then 100% DEAD SILENCE on F361..450 Dossier Card!
    amb.hard_cut_silence(f2t(360.5), fade_ms=6.0)
    fol.hard_cut_silence(f2t(360.5), fade_ms=6.0)
    bos.hard_cut_silence(f2t(360.2), fade_ms=5.0)
    bos.add(f2t(360.0), synth_radar_beep(0.11, 2460.0), gain=0.82)

    return amb, fol, bos


BUILDERS = {
    "S01": build_s01_stems,
    "S02": build_s02_stems,
    "S03": build_s03_stems,
    "S04": build_s04_stems,
    "S05": build_s05_stems,
}


def synthesize_all_stems():
    ensure_terraria_samples()
    STEMS_DIR.mkdir(parents=True, exist_ok=True)
    stem_manifest = {}
    print("=== Synthesizing EP03 Cinema SFX Stems (48kHz Stereo) ===")
    for tag, blend_name, n_frames in SHOT_SPECS:
        amb, fol, bos = BUILDERS[tag]()
        paths = {}
        for suffix, st in (("ambience", amb), ("foley", fol), ("boss_combat", bos)):
            out_p = STEMS_DIR / f"{tag}_{suffix}.wav"
            rms, pk = st.save_wav(out_p)
            paths[suffix] = out_p
            print(f"  [{tag}_{suffix:11s}] {n_frames/FPS:5.2f}s  RMS={rms:.3f}  Peak={pk:.3f}  -> {out_p.name}")
        stem_manifest[tag] = paths
    return stem_manifest


def inject_stems_into_blend(blend_path: Path, tag: str, stem_paths: dict):
    import bpy

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    sc = bpy.context.scene
    if not sc.sequence_editor:
        sc.sequence_editor_create()
    se = sc.sequence_editor
    strips = se.strips if hasattr(se, "strips") else se.sequences

    # Remove any prior EP03_SFX_* strips cleanly so re-runs are 100% idempotent!
    for s in list(strips):
        if s.name.startswith("EP03_SFX_") or s.type == 'SOUND':
            strips.remove(s)

    def add_sound(name: str, wav_path: Path, channel: int, frame_start: int, volume: float = 1.0):
        st = strips.new_sound(name, str(wav_path), channel, frame_start)
        st.volume = volume
        st.show_waveform = True
        if st.sound:
            try:
                st.sound.pack()
            except Exception as e:
                print(f"    [WARN] pack failed for {name}: {e}")
        return st

    add_sound(f"EP03_SFX_{tag}_Ambience",   stem_paths["ambience"],    channel=1, frame_start=1, volume=0.95)
    add_sound(f"EP03_SFX_{tag}_Foley",      stem_paths["foley"],       channel=2, frame_start=1, volume=1.00)
    add_sound(f"EP03_SFX_{tag}_BossCombat", stem_paths["boss_combat"], channel=3, frame_start=1, volume=1.00)

    if tag == "S01" and DAVE_CARD_WAV.exists():
        add_sound("EP03_SFX_S01_DaveYellowCard", DAVE_CARD_WAV, channel=4, frame_start=149, volume=1.12)

    # Channel 5: AI Chinese Dialogue Voice Lines (from `audio/voice_clips/ep03_voice_manifest.json`)
    voice_dir = AUDIO_DIR / "voice_clips"
    v_manifest = voice_dir / "ep03_voice_manifest.json"
    if v_manifest.exists():
        import json
        with open(v_manifest, "r", encoding="utf-8") as vf:
            v_lines = json.load(vf)
        for item in v_lines:
            if item.get("shot") != tag:
                continue
            vp = voice_dir / item["wav"]
            if vp.exists():
                add_sound(
                    f"EP03_VOICE_{item['id']}",
                    vp,
                    channel=5,
                    frame_start=int(item["frame"]),
                    volume=float(item.get("volume", 1.35)),
                )

    # Enable real-time audio sync & scrubbing in Blender 3D Viewport + audio muxing on Render!
    sc.use_audio = True
    sc.use_audio_scrub = True
    sc.sync_mode = 'AUDIO_SYNC'
    sc.render.use_sequencer = True  # Sound-only VSE still renders 3D camera + muxes audio!

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    print(f"  [INJECTED VSE AUDIO] {blend_path.name} ({len(list(strips))} packed sound strips, AUDIO_SYNC=ON)")


def main():
    synth_only = "--synth-only" in sys.argv
    manifest = synthesize_all_stems()
    if synth_only:
        return
    print("=== Injecting Packed VSE SFX Stems into All 5 Shot Blends ===")
    for tag, blend_name, _ in SHOT_SPECS:
        bp_file = SHOTS_DIR / blend_name
        if bp_file.exists():
            inject_stems_into_blend(bp_file, tag, manifest[tag])
        else:
            print(f"  [SKIP] missing {bp_file}")


if __name__ == "__main__":
    main()
