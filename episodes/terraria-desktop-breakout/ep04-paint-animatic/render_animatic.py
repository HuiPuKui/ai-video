#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EP04 Beat-Locked Line-Art Animatic Demo — 《泰拉主角 × 画图工具箱 · 桌面决战 (PAINT BREAKER)》
150 BPM (0.40s/beat, 1.60s/bar, 48.0s = EXACTLY 30 BARS / 120 BEATS!)
Every impact, parry, slider crank, drop, and Ctrl+Z resolves ON THE EXACT BEAT!

Outputs:
  - ep04_ost_sfx_150bpm.wav  (Original 150 BPM Chiptune-Rock Boss OST + synced SFX)
  - ep04_animatic_16x9.mp4   (1280x720 @ 30fps w/ beat-synced OST+SFX)
  - ep04_animatic_9x16.mp4   (720x1280 @ 30fps native Douyin close-up w/ beat-synced OST+SFX)
  - storyboard_contact.jpg   (20-frame keybeat review sheet)
"""
from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import wave
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FPS = 30
BPM = 150.0
BEAT = 60.0 / BPM          # 0.40s = 12 frames @ 30fps!
BAR = BEAT * 4.0           # 1.60s = 48 frames @ 30fps!
DURATION = 30.0 * BAR      # 48.0s = EXACTLY 30 BARS (120 BEATS)!
TOTAL_FRAMES = int(round(FPS * DURATION))

# Exact Musical Beat Landmarks (in seconds, ALL multiples of 0.40s!)
# Bar 1-4  (0.0–6.4s)   : ACT 1 — Smash out (0.0), -1/-1 tinks (3.2, 3.6), flick back (4.4)
# Bar 5-9  (6.4–14.4s)  : ACT 2 — Line click (6.8), 1px SNAP + MUSIC STOP (8.4–10.0!),
#                         Slider ratchet MAX (10.4–11.6), Charge riser (11.6–12.8),
#                         CHORUS DROP + 64px STAFF SPIN (12.8 = Bar 9 Beat 1!)
# Bar 9-15 (14.4–24.0s) : ACT 3 — Skull barrage (14.4–15.6), 3× ON-BEAT PARRIES (16.0, 16.4, 16.8!),
#                         Wall kick (19.2 = Bar 13 Beat 1!), -999 CRIT IMPACT DROP (21.6 = Bar 14 Beat 3!)
# Bar 16-20(24.0–32.0s) : ACT 4 — Boss Rage Spin (24.0 = Bar 16 Beat 1!), Staff Shatter (26.4),
#                         Steals Eraser (27.6), Eraser swipes on beats (28.4, 29.6, 30.8)
# Bar 21-26(32.0–41.6s) : ACT 5 — Select click (32.0), Box Lock (33.6 = Bar 22 Beat 1!),
#                         Shrink pitch slide (35.2–37.6), Barbie-Pink Splash (38.4 = Bar 25 Beat 1!),
#                         Throw slam (40.4)
# Bar 27-30(41.6–48.0s) : ACT 6 — Ultimate Spear Riser (41.6–44.4), 1-beat silence (44.4–44.8),
#                         FINAL NUKE IMPACT DROP (44.8 = Bar 29 Beat 1!), Terraria KO (45.2),
#                         Ctrl+Z Victorious Resolve (46.4 = Bar 30 Beat 1!)

STAGE_W, STAGE_H = 1920, 1080
TERRARIA_RECT = (48, 170, 560, 880)
PAINT_RECT = (610, 85, 1872, 975)
PAINT_TOOLBAR_Y2 = 225
CANVAS_RECT = (642, 245, 1840, 945)
FLOOR_Y = 918

TOOLS = {
    "line":   (740, 168, "直线"),
    "size":   (915, 168, "粗细"),
    "eraser": (1115, 168, "橡皮擦"),
    "bucket": (1275, 168, "油漆桶"),
    "select": (1435, 168, "选框"),
    "undo":   (1615, 168, "Ctrl+Z"),
}

BG_DESKTOP = (20, 25, 36)
TASKBAR_COL = (12, 16, 24)
INK = (16, 22, 34)
INK_SOFT = (68, 78, 98)
HERO_ACCENT = (6, 182, 212)
HERO_GLOW = (103, 232, 249)
BOSS_ACCENT = (225, 29, 72)
BOSS_PURPLE = (168, 85, 247)
PINK_SPLASH = (236, 72, 153)
GOLD_STAR = (250, 204, 21)
WHITE = (255, 255, 255)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    t = clamp(t)
    return a + (b - a) * t


def ease_out(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in(t: float) -> float:
    t = clamp(t)
    return t * t * t


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def parabola(x0: float, y0: float, x1: float, y1: float, arc_h: float, t: float) -> Tuple[float, float]:
    t = clamp(t)
    return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - 4.0 * arc_h * t * (1.0 - t)


def find_font() -> str:
    for p in (
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
    ):
        if os.path.isfile(p):
            return p
    return ""


FONT_PATH = find_font()


@lru_cache(maxsize=64)
def get_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size) if FONT_PATH else ImageFont.load_default()


# ---------------------------------------------------------------------------
# 150 BPM Chiptune-Rock Boss Battle OST + Beat-Synced SFX Synthesizer
# ---------------------------------------------------------------------------
def midi_to_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def build_hype_ost_and_sfx(out_wav: Path, sr: int = 44100) -> None:
    n_total = int(round(DURATION * sr))
    music = np.zeros(n_total, dtype=np.float32)
    sfx = np.zeros(n_total, dtype=np.float32)
    rng_global = np.random.default_rng(20261225)

    def add(target: np.ndarray, t0: float, sig: np.ndarray, gain: float = 1.0) -> None:
        i0 = int(round(t0 * sr))
        if i0 >= n_total or i0 + len(sig) <= 0:
            return
        s0 = max(0, -i0)
        d0 = max(0, i0)
        length = min(len(sig) - s0, n_total - d0)
        target[d0 : d0 + length] += sig[s0 : s0 + length] * gain

    def lp_filter(x: np.ndarray, k: int = 9) -> np.ndarray:
        if k <= 1:
            return x
        ker = np.ones(k, dtype=np.float32) / float(k)
        return np.convolve(x, ker, mode="same").astype(np.float32)

    # --- Drum Kit ---
    def mk_kick(dur: float = 0.22, punch: float = 1.0) -> np.ndarray:
        n = int(dur * sr)
        t = np.linspace(0, dur, n, endpoint=False)
        freq = 46.0 + 135.0 * np.exp(-t * 34.0)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        body = np.sin(phase) * np.exp(-t * 11.5)
        click = np.sin(2 * np.pi * 1600 * t) * np.exp(-t * 140.0) * 0.35
        return np.tanh((body + click) * 1.6 * punch).astype(np.float32)

    def mk_snare(dur: float = 0.17) -> np.ndarray:
        n = int(dur * sr)
        t = np.linspace(0, dur, n, endpoint=False)
        noise = rng_global.uniform(-1, 1, n).astype(np.float32)
        snap = (noise - lp_filter(noise, 5)) * np.exp(-t * 22.0) * 0.85
        tone = np.sin(2 * np.pi * (195.0 - 50.0 * t / dur) * t) * np.exp(-t * 28.0) * 0.65
        return np.tanh((snap + tone) * 1.4).astype(np.float32)

    def mk_hat(open_hat: bool = False) -> np.ndarray:
        dur = 0.16 if open_hat else 0.048
        n = int(dur * sr)
        t = np.linspace(0, dur, n, endpoint=False)
        noise = rng_global.uniform(-1, 1, n).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        hp = np.diff(hp, prepend=0.0)
        env = np.exp(-t * (16.0 if open_hat else 70.0))
        return (hp * env * 0.45).astype(np.float32)

    def mk_crash(dur: float = 0.95) -> np.ndarray:
        n = int(dur * sr)
        t = np.linspace(0, dur, n, endpoint=False)
        noise = rng_global.uniform(-1, 1, n).astype(np.float32)
        hp = noise - lp_filter(noise, 4)
        env = np.exp(-t * 3.4) * np.minimum(1.0, t / 0.008)
        return (hp * env * 0.38).astype(np.float32)

    # --- Melodic Synths (Terraria Boss × Undertale × Cyber-Rock feel!) ---
    def mk_bass(midi: float, dur: float, grit: float = 1.6) -> np.ndarray:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        f = midi_to_hz(midi)
        saw = 2.0 * ((f * t) % 1.0) - 1.0
        sub = np.sin(2 * np.pi * f * 0.5 * t) * 0.65
        sig = lp_filter(saw, 7) * 0.7 + sub
        env = np.minimum(1.0, t / 0.005) * np.exp(-t * 3.2) * np.minimum(1.0, (dur - t) / 0.012)
        return (np.tanh(sig * grit) * env).astype(np.float32)

    def mk_lead(midi: float, dur: float, duty: float = 0.25, vibrato: float = 0.0) -> np.ndarray:
        """Crisp detuned chiptune-rock lead (25% pulse + detuned saw harmonic)."""
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        f = midi_to_hz(midi)
        vib = 1.0 + vibrato * 0.008 * np.sin(2 * np.pi * 6.5 * t) * np.minimum(1.0, t / 0.12)
        ph1 = np.cumsum(f * vib) / sr
        ph2 = np.cumsum(f * 1.0045 * vib) / sr
        sq1 = np.where((ph1 % 1.0) < duty, 1.0, -1.0)
        sq2 = np.where((ph2 % 1.0) < 0.5, 0.7, -0.7)
        sig = lp_filter((sq1 * 0.65 + sq2 * 0.45).astype(np.float32), 4)
        env = np.minimum(1.0, t / 0.006) * (0.65 + 0.35 * np.exp(-t * 5.0)) * np.minimum(1.0, (dur - t) / 0.015)
        return (sig * env).astype(np.float32)

    def mk_arp(midi: float, dur: float = 0.095) -> np.ndarray:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        f = midi_to_hz(midi)
        w = np.where(((f * t) % 1.0) < 0.35, 1.0, -1.0).astype(np.float32)
        env = np.minimum(1.0, t / 0.003) * np.exp(-t * 14.0)
        return (lp_filter(w, 3) * env).astype(np.float32)

    def mk_power_chord(root_midi: float, dur: float) -> np.ndarray:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        acc = np.zeros(n, dtype=np.float32)
        for semi in (0, 7, 12):
            f = midi_to_hz(root_midi + semi)
            acc += (2.0 * ((f * t) % 1.0) - 1.0) * 0.35
        env = np.minimum(1.0, t / 0.01) * np.exp(-t * 1.5) * np.minimum(1.0, (dur - t) / 0.02)
        return (np.tanh(lp_filter(acc, 9) * 1.5) * env).astype(np.float32)

    kick_hit = mk_kick()
    snare_hit = mk_snare()
    hat_c = mk_hat(False)
    hat_o = mk_hat(True)
    crash_hit = mk_crash()

    # D-minor heroic boss battle chord progression (4-bar cycle): Dm -> Bb -> C -> A7/Gm
    # MIDI roots: D2=38, Bb1=34, C2=36, A1=33 (and high D3=50, etc.)
    prog_roots = [38, 34, 36, 33]
    prog_chords = [
        [62, 65, 69, 74],  # Dm
        [58, 62, 65, 70],  # Bb
        [60, 64, 67, 72],  # C
        [57, 61, 64, 69],  # A (harmonic minor tension!)
    ]

    # Catchy 4-bar heroic boss-battle melody (16th-note step grid: 16 steps/bar = 0.10s/step!)
    # Format per bar: list of (step_0_to_15, midi_note, dur_in_steps)
    melody_hero = [
        [(0, 74, 2), (2, 74, 1), (3, 77, 2), (5, 76, 1), (6, 74, 2), (8, 72, 2), (10, 74, 2), (12, 77, 4)],
        [(0, 81, 2), (2, 79, 2), (4, 77, 2), (6, 74, 2), (8, 70, 2), (10, 74, 2), (12, 77, 4)],
        [(0, 79, 2), (2, 79, 1), (3, 81, 2), (5, 79, 1), (6, 76, 2), (8, 72, 2), (10, 76, 2), (12, 79, 4)],
        [(0, 81, 3), (3, 79, 1), (4, 77, 2), (6, 76, 2), (8, 73, 4), (12, 76, 2), (14, 77, 2)],
    ]
    # Aggressive rage riff (Act 4 Boss Rage Spin)
    melody_rage = [
        [(0, 62, 1), (1, 63, 1), (2, 62, 1), (3, 69, 1), (4, 62, 1), (5, 68, 1), (6, 67, 2),
         (8, 62, 1), (9, 63, 1), (10, 62, 1), (11, 74, 2), (13, 72, 1), (14, 70, 2)],
        [(0, 65, 1), (1, 66, 1), (2, 65, 1), (3, 72, 1), (4, 65, 1), (5, 70, 1), (6, 69, 2),
         (8, 67, 2), (10, 69, 2), (12, 70, 2), (14, 73, 2)],
    ]

    step_sec = BEAT / 4.0  # 0.10s per 16th note!

    # Program all 30 Bars dynamically per Act!
    for bar in range(30):
        t_bar = bar * BAR
        chord_idx = bar % 4
        root = prog_roots[chord_idx]
        notes = prog_chords[chord_idx]

        # Decide section energy:
        # Bars 0–3   (0.0–6.4s)   : ACT 1 Intro Groove (punchy drums + bass + tension arp)
        # Bar 4      (6.4–8.0s)   : ACT 2 Approach (light bouncy groove)
        # Bar 5      (8.0–9.6s)   : COMEDY RECORD-SCRATCH CUTOUT at 8.4s!! (Only beat 0 plays!)
        # Bar 6–7    (9.6–12.8s)  : BUILD-UP RISER (snare roll accelerating into CHORUS DROP!)
        # Bars 8–13  (12.8–22.4s) : ACT 3 FULL HYPE CHORUS!! (Drop at 12.8s! Cutout on 21.6–22.4s impact!)
        # Bar 14     (22.4–24.0s) : Post-bonk dizzy comedic recovery + fill into Rage!
        # Bars 15–19 (24.0–32.0s) : ACT 4 BOSS RAGE SPIN (heavy double-kick + aggressive rage riff!)
        # Bars 20–25 (32.0–41.6s) : ACT 5 SELECT BOX COUNTER-GROOVE (punchy staccato + heroic lead!)
        # Bars 26–27 (41.6–44.8s) : ACT 6 EPIC FINAL RISER (accelerating snare + ascending arps, STOP at 44.4s!)
        # Bar 28     (44.8–46.4s) : FINAL NUKE DROP + VICTORY CHORD!
        # Bar 29     (46.4–48.0s) : Clean Ctrl+Z Victory Resolve!

        # 1. Crash cymbals on big drops!
        if bar in (0, 8, 15, 20, 28):
            add(music, t_bar, crash_hit, 0.55)

        # 2. Bar 5 (8.0–9.6s): Hard comedic stop at 8.4s (1px line snaps!)
        if bar == 5:
            add(music, t_bar, kick_hit, 0.55)
            add(music, t_bar, mk_bass(root, 0.35), 0.45)
            continue

        # 3. Bar 6–7 (9.6–12.8s): Epic snare roll & bass riser into Bar 8 (12.8s) DROP!
        if bar in (6, 7):
            if bar == 6:
                # Comedic pause until 10.0s, then rising drums start at 10.4s (Beat 2)
                for b in (2, 3):
                    add(music, t_bar + b * BEAT, kick_hit, 0.55)
                    add(music, t_bar + b * BEAT, snare_hit, 0.45)
                    add(music, t_bar + b * BEAT, mk_bass(33 + b, 0.32), 0.45)
            else:
                # Bar 7 (11.2–12.8s): accelerating 8th -> 16th snare roll + rising synth!
                for s in range(0, 14):
                    if s < 8 and s % 2 == 0:
                        add(music, t_bar + s * step_sec, snare_hit, 0.38 + s * 0.03)
                        add(music, t_bar + s * step_sec, kick_hit, 0.45)
                    elif 8 <= s < 14:
                        add(music, t_bar + s * step_sec, snare_hit, 0.45 + (s - 8) * 0.06)
                    # Rising arp notes
                    add(music, t_bar + s * step_sec, mk_arp(62 + s, 0.09), 0.24)
                # Last 2 steps (12.6–12.8s): dramatic breath before 12.8s DROP!
            continue

        # 4. Bar 26–27 (41.6–44.8s): Ultimate Spear Finale Riser -> 1-beat total silence at 44.4s!
        if bar in (26, 27):
            end_step = 16 if bar == 26 else 12  # Cut completely at 44.4s (bar 27 step 12) for 44.8s NUKE!
            for s in range(end_step):
                ts = t_bar + s * step_sec
                if s % 4 == 0:
                    add(music, ts, kick_hit, 0.65)
                if (bar == 26 and s % 2 == 0) or (bar == 27):
                    add(music, ts, snare_hit, 0.30 + (s + (bar - 26) * 16) * 0.015)
                pitch = 62 + ((bar - 26) * 16 + s) * 0.75
                add(music, ts, mk_arp(pitch, 0.09), 0.26)
                if s % 2 == 0:
                    add(music, ts, mk_bass(38 + (bar - 26) * 4, 0.18), 0.42)
            continue

        # 5. Bar 29 (46.4–48.0s): Clean Ctrl+Z Victory Resolve (one majestic chord!)
        if bar == 29:
            add(music, t_bar, mk_power_chord(50, 1.45), 0.42)
            for idx_n, m in enumerate([74, 77, 81, 86]):
                add(music, t_bar + idx_n * 0.08, mk_lead(m, 1.2 - idx_n * 0.08, 0.35, 0.6), 0.20)
            continue

        # 6. Bar 28 (44.8–46.4s): FINAL NUKE DROP!
        if bar == 28:
            add(music, t_bar, kick_hit, 0.85)
            add(music, t_bar, mk_power_chord(38, 1.5), 0.55)
            add(music, t_bar + 0.4, snare_hit, 0.70)
            add(music, t_bar + 0.8, kick_hit, 0.75)
            add(music, t_bar + 1.2, snare_hit, 0.75)
            add(music, t_bar, mk_lead(86, 1.2, 0.25, 1.0), 0.34)
            continue

        # --- Standard Full-Groove Bars ---
        is_chorus = (8 <= bar <= 13) or (20 <= bar <= 25)
        is_rage = (15 <= bar <= 19)
        is_dizzy_bar = (bar == 14)

        # Bar 13 (20.8–22.4s): Hard 2-beat impact cutout right on 21.6s (-999 CRIT!)
        max_step = 16
        if bar == 13:
            max_step = 8  # Plays 20.8–21.6s, then HARD DROP SILENCE on 21.6–22.4s!
            add(music, t_bar + 8 * step_sec, crash_hit, 0.7)
            add(music, t_bar + 8 * step_sec, mk_bass(38, 0.65, 2.2), 0.7)

        # Bar 23 (36.8–38.4s): Comedic thin-out during shrink finish before 38.4s pink splash!
        if bar == 23:
            for s in (0, 4, 8):
                add(music, t_bar + s * step_sec, hat_c, 0.35)
            add(music, t_bar + 12 * step_sec, snare_hit, 0.6)
            add(music, t_bar + 14 * step_sec, snare_hit, 0.65)
            continue

        # Drums (16th-note grid)
        for s in range(max_step):
            ts = t_bar + s * step_sec
            if is_dizzy_bar:
                if s in (0, 8, 12, 14):
                    add(music, ts, snare_hit if s >= 12 else kick_hit, 0.50)
                continue

            # Kick pattern
            if is_rage:
                if s in (0, 2, 6, 8, 10, 14):
                    add(music, ts, kick_hit, 0.66)
            elif is_chorus:
                if s in (0, 6, 8, 10, 14):
                    add(music, ts, kick_hit, 0.65)
            else:
                if s in (0, 6, 8):
                    add(music, ts, kick_hit, 0.56)

            # Snare on 2 & 4 (steps 4 & 12) + fills
            if s in (4, 12):
                add(music, ts, snare_hit, 0.62 if (is_chorus or is_rage) else 0.50)
            elif (bar in (3, 19, 25)) and s in (14, 15):
                add(music, ts, snare_hit, 0.58)

            # Hi-hats
            if s % 2 == 0:
                add(music, ts, hat_o if (s == 14 and is_chorus) else hat_c, 0.34 if is_chorus else 0.24)
            elif is_chorus or is_rage:
                add(music, ts, hat_c, 0.16)

        if is_dizzy_bar:
            continue

        # Driving Octave Synth Bass (8th notes!)
        for s in range(0, max_step, 2):
            oct_up = 12 if (s % 4 == 2) else 0
            add(music, t_bar + s * step_sec, mk_bass(root + oct_up, step_sec * 1.85, 1.9 if is_rage else 1.5), 0.38 if is_chorus else 0.32)

        # Power-chord backing on Beat 1 & Beat 3 in Chorus/Rage
        if is_chorus or is_rage:
            add(music, t_bar, mk_power_chord(root + 12, BAR * 0.45), 0.24)
            if max_step > 8:
                add(music, t_bar + 2 * BEAT, mk_power_chord(root + 12, BAR * 0.45), 0.20)

        # 16th-note sparkling chiptune arpeggios
        if is_chorus or bar <= 3:
            for s in range(0, max_step, 2):
                note_m = notes[(s // 2) % len(notes)]
                add(music, t_bar + s * step_sec, mk_arp(note_m, 0.12), 0.16 if is_chorus else 0.11)

        # Heroic Lead Melody!
        if is_chorus:
            mel = melody_hero[chord_idx]
            for st, mn, ln in mel:
                if st < max_step:
                    dur_n = min(ln, max_step - st) * step_sec * 0.94
                    lead_sig = mk_lead(mn, dur_n, duty=0.25, vibrato=0.5 if ln >= 3 else 0.0)
                    add(music, t_bar + st * step_sec, lead_sig, 0.28)
                    # Subtle 3/16th stereo-feel echo!
                    add(music, t_bar + (st + 3) * step_sec, lead_sig, 0.08)
        elif is_rage:
            mel = melody_rage[bar % 2]
            for st, mn, ln in mel:
                if st < max_step:
                    add(music, t_bar + st * step_sec, mk_lead(mn + 12, ln * step_sec * 0.9, duty=0.18), 0.25)

    # --- Punchy Beat-Locked SFX Layer ---
    def tone(dur: float, f0: float, f1: float, kind: str = "sine", decay: float = 6.0) -> np.ndarray:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        freqs = np.linspace(f0, f1, n)
        ph = 2 * np.pi * np.cumsum(freqs) / sr
        w = np.sin(ph) if kind == "sine" else (np.sign(np.sin(ph)) * 0.6 if kind == "square" else (2 * ((ph / (2 * np.pi)) % 1.0) - 1.0) * 0.55)
        env = np.exp(-decay * t / max(dur, 1e-4)) * np.minimum(1.0, t / 0.004)
        return (w * env).astype(np.float32)

    def nburst(dur: float, decay: float = 8.0, hp: bool = False) -> np.ndarray:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        w = rng_global.uniform(-1, 1, n).astype(np.float32)
        w = np.diff(w, prepend=0.0) if hp else lp_filter(w, 16)
        return (w * np.exp(-decay * t / max(dur, 1e-4)) * np.minimum(1.0, t / 0.004)).astype(np.float32)

    def sfx_boom(t0: float, g: float = 0.95) -> None:
        add(sfx, t0, tone(0.55, 135, 26, "sine", 3.8), g)
        add(sfx, t0, tone(0.18, 340, 65, "saw", 7.0), g * 0.45)
        add(sfx, t0, nburst(0.36, 5.0, False), g * 0.65)
        add(sfx, t0, nburst(0.14, 11.0, True), g * 0.45)

    def sfx_parry(t0: float, pitch: float = 1.0, g: float = 0.72) -> None:
        add(sfx, t0, tone(0.22, 1175 * pitch, 1760 * pitch, "sine", 7.0), g)
        add(sfx, t0, tone(0.16, 2350 * pitch, 3520 * pitch, "sine", 9.0), g * 0.45)
        add(sfx, t0, nburst(0.05, 16.0, True), g * 0.45)

    def sfx_whoosh(t0: float, dur: float = 0.22, g: float = 0.48) -> None:
        n = max(1, int(dur * sr))
        t = np.linspace(0, dur, n, endpoint=False)
        w = lp_filter(rng_global.uniform(-1, 1, n).astype(np.float32), 20)
        add(sfx, t0, (w * (np.sin(np.pi * t / dur) ** 1.6)).astype(np.float32), g)

    def sfx_click(t0: float, pitch: float = 1.0, g: float = 0.55) -> None:
        add(sfx, t0, tone(0.045, 920 * pitch, 1480 * pitch, "square", 14.0), g)

    # Exact Beat-Locked SFX Triggers (Matching Animation Frame-for-Frame!)
    sfx_boom(0.05, 0.78)                         # Bar 1 Beat 1: Smash out of Terraria!
    sfx_parry(3.20, 0.90, 0.45)                  # Bar 3 Beat 1: -1 tink
    sfx_parry(3.60, 1.02, 0.45)                  # Bar 3 Beat 2: -1 tink
    sfx_boom(4.40, 0.55)                         # Bar 3 Beat 4: Flick back
    sfx_click(6.80, 1.15)                        # Bar 5 Beat 2: Click [直线]
    sfx_whoosh(7.60, 0.25, 0.45)
    add(sfx, 8.40, tone(0.32, 560, 130, "saw", 4.2), 0.72)  # Bar 6 Beat 2: 1px SNAP + RECORD SCRATCH!
    for k in range(6):
        sfx_click(10.40 + k * 0.20, 0.85 + k * 0.16, 0.55)  # Ratchet MAX slider on 8th notes!
    sfx_whoosh(12.80, 0.30, 0.72)                # Bar 9 Beat 1: CHORUS DROP staff spin!
    sfx_whoosh(13.20, 0.26, 0.65)
    sfx_boom(13.60, 0.50)                        # Landing thud!

    # Act 3: 3x EXACT ON-BEAT PARRIES (16.0, 16.4, 16.8 = Bar 11 Beats 1, 2, 3!)
    sfx_parry(16.00, 1.00, 0.75)
    sfx_parry(16.40, 1.19, 0.80)
    sfx_parry(16.80, 1.41, 0.85)
    sfx_boom(17.60, 0.65)
    sfx_click(19.20, 1.60, 0.60)                 # Bar 13 Beat 1: Wall-kick off Paint border!
    sfx_whoosh(20.80, 0.32, 0.75)
    sfx_boom(21.60, 1.00)                        # Bar 14 Beat 3: -999 CRIT IMPACT FRAME DROP!

    # Act 4: Rage Spin + Shatter + Eraser Swipes
    sfx_boom(26.40, 0.82)                        # Bar 17 Beat 3: Staff shatters!
    sfx_click(27.60, 0.88, 0.60)                 # Grabs Eraser!
    sfx_whoosh(28.40, 0.42, 0.70)
    sfx_whoosh(29.60, 0.42, 0.70)
    sfx_whoosh(30.80, 0.42, 0.70)

    # Act 5: Select Box Lock -> Shrink -> Barbie Pink Splash -> Throw!
    sfx_click(32.00, 1.35, 0.65)                 # Bar 21 Beat 1: Select tool!
    sfx_parry(33.60, 1.50, 0.72)                 # Bar 22 Beat 1: Box Locked!
    add(sfx, 35.20, tone(2.20, 260, 1450, "sine", 1.4), 0.58)  # Bar 23 Beat 1: Shrink whistle!
    add(sfx, 38.40, nburst(0.32, 5.0, False), 0.72)            # Bar 25 Beat 1: Pink Splash!
    add(sfx, 38.40, tone(0.24, 580, 210, "sine", 5.5), 0.55)
    sfx_whoosh(40.00, 0.30, 0.70)
    sfx_boom(40.80, 0.82)

    # Act 6: Ultimate Light Spear -> FINAL NUKE DROP on 44.80s (Bar 29 Beat 1!) -> Ctrl+Z!
    sfx_whoosh(44.40, 0.24, 0.85)
    sfx_boom(44.80, 1.00)                        # Bar 29 Beat 1: FINAL IMPACT FRAME!
    sfx_boom(45.20, 0.85)                        # Terraria explosion!
    add(sfx, 46.40, tone(0.20, 740, 880, "sine", 7.0), 0.50)   # Bar 30 Beat 1: Ctrl+Z chime!
    add(sfx, 46.60, tone(0.32, 880, 1175, "sine", 5.5), 0.55)

    # Master bus mix & soft-clip limiter (super loud, crisp, punchy!)
    master = music * 0.58 + sfx * 0.78
    master = np.tanh(master * 1.25) * 0.94
    pcm = (master * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Drawing Primitives
# ---------------------------------------------------------------------------
def draw_desktop_and_windows(
    D: ImageDraw.ImageDraw,
    active_tool: str,
    thickness_ratio: float,
    paint_shake: Tuple[float, float],
    terraria_cracked: bool,
    undo_flash: float,
    boss_dead_in_terraria: float,
) -> None:
    D.rectangle((0, 0, STAGE_W, STAGE_H), fill=BG_DESKTOP)
    for gx in range(0, STAGE_W, 80):
        D.line((gx, 0, gx, STAGE_H - 54), fill=(26, 33, 48), width=1)
    for gy in range(0, STAGE_H - 54, 80):
        D.line((0, gy, STAGE_W, gy), fill=(26, 33, 48), width=1)

    for i, label in enumerate(["回收站", "毕业论文"]):
        ix, iy = 72 + i * 110, 42
        D.rounded_rectangle((ix, iy, ix + 56, iy + 56), 8, outline=(95, 112, 145), width=2)
        D.text((ix + 28, iy + 72), label, fill=(148, 163, 184), font=get_font(18), anchor="mm")

    tx0, ty0, tx1, ty1 = TERRARIA_RECT
    D.rounded_rectangle((tx0, ty0, tx1, ty1), 12, fill=(14, 24, 38), outline=(71, 85, 105), width=3)
    D.rounded_rectangle((tx0, ty0, tx1, ty0 + 44), 10, fill=(28, 38, 56))
    D.text((tx0 + 20, ty0 + 22), "Terraria 1.4.4", fill=(203, 213, 225), font=get_font(22), anchor="lm")
    D.line((tx0 + 10, ty1 - 120, tx1 - 10, ty1 - 120), fill=(52, 211, 153), width=4)
    D.line((tx0 + 10, ty1 - 114, tx1 - 10, ty1 - 114), fill=(120, 82, 54), width=8)
    for px in (tx0 + 100, tx0 + 240, tx0 + 380):
        D.line((px, ty1 - 120, px, ty1 - 240), fill=(110, 80, 58), width=10)
        D.ellipse((px - 42, ty1 - 300, px + 42, ty1 - 220), outline=(52, 211, 153), width=3)
    if terraria_cracked:
        cx, cy = tx1, 560
        for dx, dy in [(-65, -75), (-90, -15), (-55, 65), (-35, -110), (-40, 115)]:
            D.line((cx, cy, cx + dx, cy + dy), fill=(248, 250, 252), width=4)
            D.line((cx, cy, cx + dx * 0.7, cy + dy * 0.7), fill=HERO_ACCENT, width=2)

    if boss_dead_in_terraria > 0:
        bx, by = (tx0 + tx1) // 2, (ty0 + ty1) // 2 + 40
        r = 40 + boss_dead_in_terraria * 160
        D.ellipse((bx - r, by - r, bx + r, by + r), outline=PINK_SPLASH, width=6)
        D.text((bx, by - 90), "骷髅王已被击败!", fill=GOLD_STAR, font=get_font(30), anchor="mm")
        rng = random.Random(99)
        for _ in range(18):
            ang = rng.uniform(0, 6.28)
            dist = rng.uniform(25, 160) * min(1.0, boss_dead_in_terraria * 1.8)
            px = bx + math.cos(ang) * dist
            py = min(ty1 - 130, by + math.sin(ang) * dist + 140 * (boss_dead_in_terraria ** 2))
            D.line((px - 12, py - 6, px + 12, py + 6), fill=PINK_SPLASH if rng.random() < 0.5 else WHITE, width=5)

    sx, sy = paint_shake
    px0, py0, px1, py1 = PAINT_RECT[0] + sx, PAINT_RECT[1] + sy, PAINT_RECT[2] + sx, PAINT_RECT[3] + sy
    D.rounded_rectangle((px0 + 12, py0 + 14, px1 + 12, py1 + 14), 14, fill=(8, 10, 16))
    D.rounded_rectangle((px0, py0, px1, py1), 14, fill=(235, 240, 247), outline=(148, 163, 184), width=3)
    D.rounded_rectangle((px0, py0, px1, py0 + 46), 12, fill=(222, 229, 240))
    D.text((px0 + 24, py0 + 23), "画图 (MS Paint) — 无标题.png", fill=INK, font=get_font(23), anchor="lm")
    for idx, ch in enumerate(["—", "□", "×"]):
        D.text((px1 - 111 + idx * 42, py0 + 23), ch, fill=INK, font=get_font(22), anchor="mm")

    D.rectangle((px0 + 4, py0 + 48, px1 - 4, PAINT_TOOLBAR_Y2 + sy), fill=(241, 245, 249))
    D.line((px0 + 4, PAINT_TOOLBAR_Y2 + sy, px1 - 4, PAINT_TOOLBAR_Y2 + sy), fill=(203, 213, 225), width=2)

    for key, (tx, ty, label) in TOOLS.items():
        cx, cy = tx + sx, ty + sy
        is_active = (key == active_tool) or (key == "undo" and undo_flash > 0)
        bw = 66 if key != "size" else 92
        D.rounded_rectangle(
            (cx - bw, cy - 38, cx + bw, cy + 40),
            10,
            fill=(219, 234, 254) if is_active else WHITE,
            outline=HERO_ACCENT if is_active else (180, 192, 210),
            width=4 if is_active else 2,
        )
        if key == "line":
            D.line((cx - 26, cy + 6, cx + 26, cy - 22), fill=INK, width=5)
        elif key == "size":
            x_l, x_r = cx - 64, cx + 64
            D.line((x_l, cy - 10, x_r, cy - 10), fill=(148, 163, 184), width=6)
            kx = x_l + (x_r - x_l) * clamp(thickness_ratio)
            D.line((x_l, cy - 10, kx, cy - 10), fill=BOSS_ACCENT if thickness_ratio > 0.7 else HERO_ACCENT, width=8)
            D.ellipse((kx - 11, cy - 21, kx + 11, cy + 1), fill=INK, outline=WHITE, width=2)
            label = f"粗细 {'MAX!' if thickness_ratio > 0.92 else f'{int(1 + thickness_ratio * 63)}px'}"
        elif key == "eraser":
            D.polygon([(cx - 22, cy + 6), (cx - 4, cy - 18), (cx + 22, cy - 6), (cx + 4, cy + 14)], fill=(251, 207, 232), outline=INK, width=3)
        elif key == "bucket":
            D.polygon([(cx - 16, cy - 14), (cx + 12, cy - 18), (cx + 18, cy + 8), (cx - 10, cy + 12)], fill=PINK_SPLASH, outline=INK, width=3)
            D.ellipse((cx + 12, cy + 4, cx + 26, cy + 18), fill=PINK_SPLASH)
        elif key == "select":
            for d in range(-22, 20, 10):
                D.line((cx + d, cy - 22, cx + d + 5, cy - 22), fill=INK, width=3)
                D.line((cx + d, cy + 8, cx + d + 5, cy + 8), fill=INK, width=3)
            D.line((cx - 22, cy - 22, cx - 22, cy + 8), fill=INK, width=3)
            D.line((cx + 22, cy - 22, cx + 22, cy + 8), fill=INK, width=3)
        elif key == "undo":
            D.arc((cx - 20, cy - 22, cx + 20, cy + 10), 190, 350, fill=INK, width=4)
            D.polygon([(cx - 24, cy - 8), (cx - 12, cy - 16), (cx - 12, cy)], fill=INK)
        D.text((cx, cy + 25), label, fill=BOSS_ACCENT if (key == "size" and thickness_ratio > 0.92) else INK, font=get_font(19), anchor="mm")

    cx0, cy0, cx1, cy1 = CANVAS_RECT
    D.rectangle((cx0 + sx, cy0 + sy, cx1 + sx, cy1 + sy), fill=WHITE, outline=(186, 198, 214), width=2)

    D.rectangle((0, STAGE_H - 54, STAGE_W, STAGE_H), fill=TASKBAR_COL)
    D.line((0, STAGE_H - 54, STAGE_W, STAGE_H - 54), fill=(45, 55, 78), width=2)
    for k in range(5):
        ix = STAGE_W // 2 - 120 + k * 60
        D.rounded_rectangle((ix - 16, STAGE_H - 42, ix + 16, STAGE_H - 12), 6, outline=(100, 116, 139), width=2)


def draw_hero_lineart(
    D: ImageDraw.ImageDraw,
    x: float,
    y: float,
    facing: int = 1,
    pose: str = "idle",
    t: float = 0.0,
    squash: Tuple[float, float] = (1.0, 1.0),
    lean_deg: float = 0.0,
    arm_angle_deg: float = -20.0,
    aura: float = 0.0,
) -> Tuple[float, float]:
    sx, sy = squash
    scale = 1.25

    def pt(lx: float, ly: float) -> Tuple[float, float]:
        lx *= facing * sx * scale
        ly *= sy * scale
        rad = math.radians(lean_deg * facing)
        return x + lx * math.cos(rad) - ly * math.sin(rad), y + lx * math.sin(rad) + ly * math.cos(rad)

    if y > FLOOR_Y - 140:
        sh_w = 34 * clamp(1.0 - (FLOOR_Y - y) / 180.0, 0.25, 1.0)
        D.ellipse((x - sh_w, FLOOR_Y - 7, x + sh_w, FLOOR_Y + 7), fill=(210, 218, 228))

    if aura > 0.01:
        for r_i in range(3):
            rad_a = 45 + r_i * 26 + ((t * 150 + r_i * 30) % 45)
            D.arc((x - rad_a, y - 55 - rad_a * 0.7, x + rad_a, y - 55 + rad_a * 0.7), 180, 360, fill=HERO_GLOW if r_i % 2 == 0 else HERO_ACCENT, width=3)
        for k in range(5):
            ang = k * 1.25 + t * 9
            rx = x + math.cos(ang) * (95 - 55 * ((t * 3.5 + k * 0.2) % 1.0))
            ry = y - 50 + math.sin(ang) * (70 - 40 * ((t * 3.5 + k * 0.2) % 1.0))
            D.line((rx, ry, x, y - 52), fill=HERO_ACCENT, width=2)

    neck = pt(-4, -62)
    wave1 = math.sin(t * 15.7) * 14.0
    wave2 = math.cos(t * 15.7 + 1.1) * 18.0
    cape_back = -46 if pose in ("run", "dash", "jump", "spin", "throw") else -30
    D.polygon([neck, pt(cape_back * 0.55, -42 + wave1 * 0.4), pt(cape_back, -18 + wave2 * 0.5), pt(cape_back * 0.85, -4 + wave1 * 0.3), pt(-8, -22)], fill=(207, 250, 254), outline=HERO_ACCENT, width=3)

    hip = pt(0, -28)
    if pose == "run":
        cyc = math.sin(t * 24.0)
        lf = pt(cyc * 24, 0 if cyc > 0 else -10)
        rf = pt(-cyc * 24, 0 if cyc <= 0 else -10)
    elif pose in ("crouch", "charge"):
        lf, rf = pt(-20, 0), pt(22, 0)
    elif pose in ("jump", "wallkick", "flip"):
        lf, rf = pt(-16, -8), pt(14, -20)
    else:
        lf, rf = pt(-12, 0), pt(12, 0)

    lk = ((hip[0] + lf[0]) * 0.5 + facing * 6, (hip[1] + lf[1]) * 0.5 - 4)
    rk = ((hip[0] + rf[0]) * 0.5 + facing * 8, (hip[1] + rf[1]) * 0.5 - 6)
    D.line([hip, lk, lf], fill=INK, width=7, joint="curve")
    D.line([hip, rk, rf], fill=INK, width=7, joint="curve")

    sh = pt(0, -60)
    D.line([hip, sh], fill=INK, width=10)
    D.line([pt(-14, -58), pt(14, -58)], fill=HERO_ACCENT, width=5)

    hc = pt(2, -78)
    hr = 17 * scale
    D.ellipse((hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr), fill=WHITE, outline=INK, width=4)
    D.polygon([pt(-14, -84), pt(-20, -98), pt(-6, -93), pt(2, -104), pt(10, -93), pt(18, -96), pt(16, -82)], fill=INK, outline=INK)
    ex, ey = hc[0] + facing * 7, hc[1] - 2
    D.line((ex - 4, ey - 4, ex + 5, ey - 1), fill=HERO_ACCENT, width=4)
    D.ellipse((ex - 2, ey + 1, ex + 4, ey + 6), fill=INK)

    rad_arm = math.radians(arm_angle_deg)
    hx = sh[0] + math.cos(rad_arm) * 34 * scale * facing
    hy = sh[1] + math.sin(rad_arm) * 34 * scale
    elbow = ((sh[0] + hx) * 0.5 - facing * 6, (sh[1] + hy) * 0.5 + 8)
    D.line([sh, elbow, (hx, hy)], fill=INK, width=6, joint="curve")
    D.ellipse((hx - 5, hy - 5, hx + 5, hy + 5), fill=HERO_ACCENT, outline=INK, width=2)
    return hx, hy


def draw_skeletron_lineart(
    D: ImageDraw.ImageDraw,
    hx: float, hy: float,
    lhx: float, lhy: float,
    rhx: float, rhy: float,
    scale: float = 1.0,
    rot_deg: float = 0.0,
    expr: str = "smug",
    pink_tint: bool = False,
    t: float = 0.0,
    show_hands: bool = True,
) -> None:
    base_fill = (253, 210, 232) if pink_tint else WHITE
    outline_col = PINK_SPLASH if pink_tint else INK

    if show_hands:
        for side, (tx, ty) in [(-1, (lhx, lhy)), (1, (rhx, rhy))]:
            sx, sy = hx + side * 42 * scale, hy + 38 * scale
            mx = (sx + tx) * 0.5 + side * 48 * scale
            my = (sy + ty) * 0.5 + 52 * scale
            D.line((sx, sy, mx, my), fill=outline_col, width=max(4, int(11 * scale)))
            D.line((sx, sy, mx, my), fill=base_fill, width=max(2, int(5 * scale)))
            D.line((mx, my, tx, ty), fill=outline_col, width=max(4, int(11 * scale)))
            D.line((mx, my, tx, ty), fill=base_fill, width=max(2, int(5 * scale)))
            jr = 9 * scale
            D.ellipse((mx - jr, my - jr, mx + jr, my + jr), fill=base_fill, outline=outline_col, width=3)
            hr = 30 * scale
            D.rounded_rectangle((tx - hr, ty - hr * 0.85, tx + hr, ty + hr * 0.75), int(12 * scale), fill=base_fill, outline=outline_col, width=max(3, int(4 * scale)))
            for f in (-16, 0, 16):
                fx = tx + f * scale
                D.line((fx, ty + hr * 0.6, fx + f * 0.25 * scale, ty + hr * 1.45), fill=outline_col, width=max(3, int(6 * scale)))

    if expr == "rage" and abs(rot_deg) > 10:
        for rr in (88, 108, 126):
            r = rr * scale
            a0 = (t * 720 + rr * 3) % 360
            D.arc((hx - r, hy - r, hx + r, hy + r), a0, a0 + 115, fill=BOSS_ACCENT, width=max(3, int(5 * scale)))
            D.arc((hx - r, hy - r, hx + r, hy + r), a0 + 180, a0 + 295, fill=INK, width=max(2, int(4 * scale)))

    rx, ry = 72 * scale, 66 * scale
    jaw_drop = (14 * scale if expr in ("laugh", "shock", "rage") else 0.0) + (abs(math.sin(t * 28.0)) * 14 * scale if expr == "laugh" else 0.0)
    D.rounded_rectangle((hx - rx * 0.62, hy + ry * 0.35 + jaw_drop * 0.3, hx + rx * 0.62, hy + ry * 1.18 + jaw_drop), int(18 * scale), fill=base_fill, outline=outline_col, width=max(3, int(5 * scale)))
    D.ellipse((hx - rx, hy - ry, hx + rx, hy + ry * 0.85), fill=base_fill, outline=outline_col, width=max(3, int(5 * scale)))
    mouth_y = hy + ry * 0.78 + jaw_drop * 0.55
    D.line((hx - rx * 0.48, mouth_y, hx + rx * 0.48, mouth_y), fill=outline_col, width=max(2, int(4 * scale)))
    for k in (-3, -1, 1, 3):
        tx = hx + k * 11 * scale
        D.line((tx, mouth_y - 12 * scale, tx, mouth_y + 12 * scale), fill=outline_col, width=max(2, int(3 * scale)))

    ny = hy + 16 * scale
    D.polygon([(hx, ny - 10 * scale), (hx - 9 * scale, ny + 10 * scale), (hx + 9 * scale, ny + 10 * scale)], fill=outline_col)

    for side in (-1, 1):
        ex, ey = hx + side * 28 * scale, hy - 8 * scale
        if expr == "smug":
            er = 16 * scale
            D.ellipse((ex - er, ey - er, ex + er, ey + er), fill=outline_col)
            D.rectangle((ex - er - 2, ey - er - 2, ex + er + 2, ey - 1 * scale), fill=base_fill)
            D.line((ex - er - 4, ey - 2 * scale, ex + er + 4, ey - (8 if side == 1 else -3) * scale), fill=outline_col, width=max(3, int(5 * scale)))
            D.ellipse((ex + side * 3 * scale - 4 * scale, ey + 2 * scale, ex + side * 3 * scale + 4 * scale, ey + 10 * scale), fill=BOSS_ACCENT)
        elif expr == "confused":
            er = (18 if side == 1 else 12) * scale
            D.ellipse((ex - er, ey - er, ex + er, ey + er), fill=outline_col)
            D.ellipse((ex - 4 * scale, ey - 4 * scale, ex + 4 * scale, ey + 4 * scale), fill=WHITE)
        elif expr == "laugh":
            D.line((ex - 16 * scale, ey - 10 * scale, ex + side * 6 * scale, ey, ex - 16 * scale if side == -1 else ex + 16 * scale, ey + 10 * scale), fill=outline_col, width=max(3, int(6 * scale)))
        elif expr == "shock":
            er = 23 * scale
            D.ellipse((ex - er, ey - er, ex + er, ey + er), fill=WHITE, outline=outline_col, width=max(3, int(5 * scale)))
            D.ellipse((ex - 4 * scale, ey - 4 * scale, ex + 4 * scale, ey + 4 * scale), fill=outline_col)
        elif expr == "rage":
            er = 19 * scale
            D.ellipse((ex - er, ey - er, ex + er, ey + er), fill=outline_col)
            D.ellipse((ex - 9 * scale, ey - 9 * scale, ex + 9 * scale, ey + 9 * scale), fill=BOSS_ACCENT)
            D.line((ex - side * 22 * scale, ey - 24 * scale, ex + side * 14 * scale, ey - 10 * scale), fill=BOSS_ACCENT, width=max(3, int(6 * scale)))
        elif expr == "panic":
            er = 21 * scale
            jit = math.sin(t * 60 + side) * 2.5 * scale
            D.ellipse((ex - er + jit, ey - er, ex + er + jit, ey + er), fill=WHITE, outline=outline_col, width=max(3, int(4 * scale)))
            D.ellipse((ex - 5 * scale + jit, ey - 3 * scale, ex + 5 * scale + jit, ey + 7 * scale), fill=outline_col)
        elif expr == "dizzy":
            er = 18 * scale
            D.ellipse((ex - er, ey - er, ex + er, ey + er), fill=WHITE, outline=outline_col, width=max(2, int(4 * scale)))
            a0 = t * 500
            D.arc((ex - 11 * scale, ey - 11 * scale, ex + 11 * scale, ey + 11 * scale), a0, a0 + 250, fill=outline_col, width=max(2, int(3 * scale)))

    if expr == "confused":
        D.text((hx + 78 * scale, hy - 78 * scale), "?", fill=BOSS_ACCENT, font=get_font(max(24, int(54 * scale))), anchor="mm")
    elif expr in ("panic", "shock"):
        for k in range(2):
            sx_d = hx + (78 + k * 18) * scale
            sy_d = hy - (45 - k * 24) * scale + ((t * 60) % 16) * scale
            D.polygon([(sx_d, sy_d - 12 * scale), (sx_d - 7 * scale, sy_d + 6 * scale), (sx_d + 7 * scale, sy_d + 6 * scale)], fill=(56, 189, 248), outline=INK, width=2)
    elif expr == "dizzy":
        D.ellipse((hx - 24 * scale, hy - ry - 32 * scale, hx + 24 * scale, hy - ry + 12 * scale), fill=(254, 202, 202), outline=BOSS_ACCENT, width=4)
        for k in range(3):
            ang = t * 6.0 + k * (2 * math.pi / 3)
            D.text((hx + math.cos(ang) * 68 * scale, hy - ry - 26 * scale + math.sin(ang) * 16 * scale), "★", fill=GOLD_STAR, font=get_font(max(18, int(34 * scale))), anchor="mm")


def draw_curved_staff(D: ImageDraw.ImageDraw, p0, p1, width: int, bend: float = 0.0, smear_angle: float = 0.0, glow: bool = False) -> None:
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy) + 1e-5
    nx, ny = -dy / dist, dx / dist
    mx, my = (x0 + x1) * 0.5 + nx * bend, (y0 + y1) * 0.5 + ny * bend
    pts = [((1 - u) ** 2 * x0 + 2 * (1 - u) * u * mx + u ** 2 * x1, (1 - u) ** 2 * y0 + 2 * (1 - u) * u * my + u ** 2 * y1) for u in (i / 14 for i in range(15))]
    if abs(smear_angle) > 0.05:
        base_ang = math.atan2(dy, dx)
        smear_pts = [p0] + [(x0 + math.cos(base_ang - smear_angle * (j / 9.0)) * dist * 1.04, y0 + math.sin(base_ang - smear_angle * (j / 9.0)) * dist * 1.04) for j in range(10)]
        D.polygon(smear_pts, fill=(254, 240, 138) if glow else (207, 250, 254))
    if glow:
        D.line(pts, fill=HERO_GLOW, width=width + 16, joint="curve")
        D.line(pts, fill=WHITE, width=max(4, width - 2), joint="curve")
    else:
        D.line(pts, fill=INK, width=width, joint="curve")
        if width >= 14:
            D.line(pts, fill=HERO_ACCENT, width=max(2, width // 5), joint="curve")


def draw_skull_projectile(D: ImageDraw.ImageDraw, x: float, y: float, vx: float, vy: float, reflected: bool = False) -> None:
    col = HERO_ACCENT if reflected else BOSS_PURPLE
    D.line((x, y, x - vx * 0.06, y - vy * 0.06), fill=col, width=16)
    D.ellipse((x - 18, y - 18, x + 18, y + 18), fill=WHITE, outline=col, width=4)
    D.ellipse((x - 8, y - 5, x - 2, y + 1), fill=INK)
    D.ellipse((x + 2, y - 5, x + 8, y + 1), fill=INK)


def draw_impact_sparks(D: ImageDraw.ImageDraw, cx: float, cy: float, age: float, col=HERO_ACCENT, radius: float = 160.0) -> None:
    if age < 0 or age > 0.42:
        return
    u = age / 0.42
    r0 = 18 + radius * ease_out(u)
    D.ellipse((cx - r0, cy - r0, cx + r0, cy + r0), outline=col, width=max(1, int(8 * (1 - u))))
    for k in range(12):
        ang = k * (2 * math.pi / 12) + 0.25
        D.line((cx + math.cos(ang) * r0 * 0.55, cy + math.sin(ang) * r0 * 0.55, cx + math.cos(ang) * r0 * 1.25, cy + math.sin(ang) * r0 * 1.25), fill=col if k % 2 == 0 else INK, width=max(2, int(6 * (1 - u))))


# ---------------------------------------------------------------------------
# Beat-Locked 150 BPM Frame State Evaluator (Exact 0.40s Beat Grid!)
# ---------------------------------------------------------------------------
def render_stage_frame(frame_idx: int) -> Tuple[Image.Image, Tuple[float, float, float], str, str, bool, float]:
    t = frame_idx / FPS

    # Beat pulse (1.0 right on beat, decays sharply -> subtle kinetic camera kick during chorus!)
    beat_phase = (t % BEAT) / BEAT
    beat_pulse = max(0.0, 1.0 - beat_phase * 4.5)

    # Exact Beat-Locked Hitstops (21.60s = Bar 14 Beat 3, 44.80s = Bar 29 Beat 1!)
    hitstops = [(21.60, 5 / FPS), (44.80, 6 / FPS)]
    sim_t = t
    is_impact_invert = False
    for hs_t, hs_d in hitstops:
        if hs_t <= t < hs_t + hs_d:
            sim_t = hs_t
            if t < hs_t + (2.0 / FPS):
                is_impact_invert = True
            break
        elif t >= hs_t + hs_d:
            sim_t -= hs_d

    active_tool = ""
    thickness_ratio = 0.02
    paint_shake = (0.0, 0.0)
    terraria_cracked = True
    undo_flash = 0.0
    boss_dead_in_terraria = 0.0

    cam_x, cam_y, cam_zoom = 1220.0, 560.0, 1.15
    subtitle = ""
    act_badge = "EP04 · PAINT BREAKER"

    hx, hy = 860.0, float(FLOOR_Y)
    h_face, h_pose, h_squash, h_lean, h_arm, h_aura = 1, "idle", (1.0, 1.0), 0.0, -20.0, 0.0
    bx, by, lhx, lhy, rhx, rhy = 1480.0, 540.0, 1280.0, 680.0, 1660.0, 680.0
    b_scale, b_rot, b_expr, b_pink, b_visible, b_hands = 1.05, 0.0, "smug", False, True, True

    draw_short_sword = False
    staff_info = None
    broken_1px_age = -1.0
    broken_staff_age = -1.0
    projectiles, sparks, pop_texts, eraser_scars = [], [], [], []
    eraser_prop = None
    select_box = None
    pink_splash_fx = None

    # ACT 1 (Bars 0–3: 0.00 – 6.40s)
    if t < 6.40:
        act_badge = "ACT 1 · 破窗碾压 & 刮痧屈辱"
        if t < 1.60:
            u = ease_out(t / 1.2)
            hx, hy = parabola(420, 560, 860, FLOOR_Y, 190, u)
            h_pose = "flip" if t < 1.05 else "crouch"
            h_lean = -25 * (1 - u)
            bx, by = lerp(700, 1460, ease_out(t / 1.4)), lerp(490, 520, u)
            lhx, lhy = lerp(580, 1260, u), lerp(560, 670, u)
            rhx, rhy = bx + 180, by + 150
            if t < 0.45:
                paint_shake = (math.sin(t * 95) * 14, math.cos(t * 80) * 10)
                sparks.append((575, 560, t, BOSS_ACCENT, 150))
            pop_texts.append((hx, hy - 125, "-128", BOSS_ACCENT, 46))
            cam_x, cam_y, cam_zoom = lerp(680, 1180, u), 560, lerp(1.45, 1.18, u)
            subtitle = "被骷髅王一巴掌砸进画图！"
        elif t < 3.00:
            u = (t - 1.60) / 1.40
            hx, hy = lerp(860, 1190, ease_in(u)), FLOOR_Y
            h_pose = "run" if u > 0.2 else "crouch"
            h_arm = -30
            draw_short_sword = True
            bx, by = 1460, 520 + math.sin(t * 7.8) * 14
            lhx, lhy, rhx, rhy = 1280, 690, 1640, 660
            cam_x, cam_y, cam_zoom = lerp(1180, 1290, u), 600, 1.28
            subtitle = "反击！但原版短剑……"
        elif t < 4.40:
            # Exact Beat hits at 3.20s & 3.60s!
            u = (t - 3.00) / 1.40
            hx, hy = 1190, FLOOR_Y
            draw_short_sword = True
            h_arm = -70 + math.sin((t - 3.00) * math.pi * 5) * 95
            bx, by, lhx, lhy, rhx, rhy = 1460, 520, 1265, 780, 1650, 640
            if t >= 3.20:
                sparks.append((1265, 790, t - 3.20, GOLD_STAR, 75))
                pop_texts.append((1300, 720 - (t - 3.20) * 60, "-1", INK_SOFT, 44))
            if t >= 3.60:
                sparks.append((1265, 790, t - 3.60, GOLD_STAR, 75))
                pop_texts.append((1355, 740 - (t - 3.60) * 60, "-1", INK_SOFT, 44))
            cam_x, cam_y, cam_zoom = 1320, 640, 1.48
            subtitle = "-1  -1  完全在刮痧！"
        else:
            u = (t - 4.40) / 2.00
            hx, hy = parabola(1190, FLOOR_Y, 820, FLOOR_Y, 115, ease_out(min(1.0, u * 1.5)))
            h_pose = "crouch" if u > 0.65 else "jump"
            bx, by = 1480, 500 + math.sin(t * 7.85) * 10
            lhx, lhy, rhx, rhy = lerp(1240, 1300, u), lerp(790, 660, u), 1670, 660
            b_expr = "smug"
            if t < 4.75:
                paint_shake = (math.sin(t * 95) * 10, math.cos(t * 80) * 8)
            cam_x, cam_y, cam_zoom = lerp(1320, 1460, ease_out(u)), lerp(640, 500, ease_out(u)), lerp(1.48, 1.72, ease_out(u))
            subtitle = "骷髅王：就这？菜就多练"

    # ACT 2 (Bars 4–8: 6.40 – 14.40s — CHORUS DROP AT 12.80s!)
    elif t < 14.40:
        act_badge = "ACT 2 · 1px细线反转 → 卡点拉满抽神针！"
        if t < 7.60:
            u = (t - 6.40) / 1.20
            if u < 0.45:
                hx, hy = parabola(820, FLOOR_Y, TOOLS["line"][0], TOOLS["line"][1] + 55, 220, u / 0.45)
            else:
                active_tool = "line"
                hx, hy = parabola(TOOLS["line"][0], TOOLS["line"][1] + 55, 900, FLOOR_Y, 120, (u - 0.45) / 0.55)
            h_pose = "jump"
            bx, by, lhx, lhy, rhx, rhy = 1500, 520, 1320, 690, 1680, 680
            cam_x, cam_y, cam_zoom = lerp(1100, 960, u), lerp(520, 420, u), 1.32
            subtitle = "主角盯上了画图工具栏！"
        elif t < 8.40:
            active_tool = "line"
            u = (t - 7.60) / 0.80
            hx, hy = lerp(900, 1245, ease_in(u)), FLOOR_Y
            h_pose, h_arm = "run", -18
            staff_info = ((hx + 28, hy - 68), (hx + 215, hy - 145), 3, 0.0, 0.0, False)
            bx, by, lhx, lhy, rhx, rhy = 1500, 540, 1340, 710, 1680, 690
            cam_x, cam_y, cam_zoom = lerp(1060, 1340, u), 650, 1.44
            subtitle = "画条直线当长枪冲锋！"
        elif t < 10.00:
            # MUSIC CUTS DEAD ON 8.40s!! 1px line snaps -> '?' -> Boss laughs!
            active_tool = "line"
            u = (t - 8.40) / 1.60
            hx, hy, h_pose, h_arm = 1240, FLOOR_Y, "idle", -10
            broken_1px_age = t - 8.40
            bx, by = 1500, 540 + (math.sin(t * 36) * 8 if u > 0.42 else 0)
            lhx, lhy = 1380, 640 if u > 0.42 else 700
            rhx, rhy = 1630, 640 if u > 0.42 else 690
            b_expr = "confused" if u < 0.42 else "laugh"
            cam_x, cam_y, cam_zoom = 1365, 675, 1.44
            subtitle = "1px 细线直接折成面条了？！" if u < 0.50 else "骷髅王直接笑出声哈哈哈"
        elif t < 11.60:
            # Ratchet clicks MAX slider ON 8th notes (10.4–11.6s)!
            active_tool = "size"
            u = (t - 10.00) / 1.60
            if u < 0.25:
                hx, hy = parabola(1240, FLOOR_Y, TOOLS["size"][0] - 58, TOOLS["size"][1] + 55, 240, u / 0.25)
                h_pose = "jump"
                thickness_ratio = 0.02
            else:
                k = (u - 0.25) / 0.75
                thickness_ratio = ease_out(k)
                hx, hy = lerp(TOOLS["size"][0] - 58, TOOLS["size"][0] + 62, thickness_ratio), TOOLS["size"][1] + 55
                h_pose, h_lean = "run", 18
                paint_shake = (math.sin(t * 70) * 5 * thickness_ratio, 0)
            bx, by, lhx, lhy, rhx, rhy = 1520, 540, 1370, 660, 1670, 660
            b_expr = "laugh" if thickness_ratio < 0.65 else "confused"
            cam_x, cam_y, cam_zoom = TOOLS["size"][0] + 30, TOOLS["size"][1] + 75, 2.05
            subtitle = "把线条粗细直接拉到 MAX！！"
        elif t < 12.80:
            # Snare-roll CHARGE RISER right up to 12.80s!
            active_tool, thickness_ratio = "line", 1.0
            k = (t - 11.60) / 1.20
            hx, hy, h_pose, h_aura, h_arm = 980, FLOOR_Y, "charge", k, 15
            h_squash = (1.18 + math.sin(t * 55) * 0.04, 0.80 - math.sin(t * 55) * 0.04)
            staff_info = ((hx + 20, hy - 35), (hx + 20 + lerp(40, 320, ease_out(k)), hy - 35), 24, 0.0, 0.0, False)
            bx, by, lhx, lhy, rhx, rhy, b_expr = 1540, 530, 1360, 680, 1710, 680, "confused"
            cam_x, cam_y, cam_zoom = 1040, 760, lerp(1.55, 1.88, k)
            subtitle = "蓄力——从画布硬扯出定海神针！"
        else:
            # 12.80s BAR 9 BEAT 1: CHORUS DROP!! High-speed staff spin + Boss Shock!
            active_tool, thickness_ratio = "line", 1.0
            u = (t - 12.80) / 1.60
            bx, by, lhx, lhy, rhx, rhy, b_expr = 1540, 530, 1360, 680, 1710, 680, "shock"
            if u < 0.50:
                k = u / 0.50
                hx, hy = parabola(980, FLOOR_Y, 1040, FLOOR_Y, 150, k)
                h_pose, h_aura = "spin", 0.85
                ang = k * math.pi * 4.5 - 0.6
                staff_info = ((hx + 10 - math.cos(ang) * 140, hy - 55 - math.sin(ang) * 140), (hx + 10 + math.cos(ang) * 210, hy - 55 + math.sin(ang) * 210), 24, 30.0, 1.2, False)
                cam_x, cam_y, cam_zoom = 1140, 670, 1.50 + beat_pulse * 0.06
                subtitle = "64px 满粗度直线长棍！"
            else:
                k = (u - 0.50) / 0.50
                hx, hy, h_pose = 1040, FLOOR_Y, "crouch"
                h_squash = (1.14, 0.86) if k < 0.35 else (1.0, 1.0)
                staff_info = ((hx - 60, hy - 12), (hx + 230, hy - 190), 24, 0.0, 0.0, False)
                cam_x, cam_y, cam_zoom = lerp(1140, 1520, ease_out(k)), lerp(670, 520, ease_out(k)), lerp(1.50, 2.02, ease_out(k))
                subtitle = "骷髅王：等下，这也能拉粗？！"

    # ACT 3 (Bars 9–14: 14.40 – 24.00s — ON-BEAT PARRIES + 21.60s IMPACT DROP!)
    elif t < 24.00:
        act_badge = "ACT 3 · 卡点弹幕全垒打 & 黑白冲击帧！"
        active_tool, thickness_ratio = "line", 1.0
        if t < 18.40:
            hx, hy = 980, FLOOR_Y
            bx, by = 1530, 520 + math.sin(t * 7.85) * 16
            lhx, lhy, rhx, rhy = 1340, 680 + math.sin(t * 7.85) * 32, 1710, 660
            b_expr = "rage" if t < 17.20 else "shock"
            # EXACT ON-BEAT PARRIES: 16.00s, 16.40s, 16.80s!
            for idx_p, pt_hit in enumerate([16.00, 16.40, 16.80]):
                t_fire = pt_hit - 1.20
                if t >= t_fire:
                    if t < pt_hit:
                        ku = (t - t_fire) / 1.20
                        projectiles.append((lerp(bx - 40, hx + 90, ku), lerp(by + 30, hy - 70 - idx_p * 24, ku) + math.sin(ku * 6) * 26, -480, 0, False))
                    elif t < pt_hit + 0.60:
                        ku = (t - pt_hit) / 0.60
                        projectiles.append((lerp(hx + 90, bx - 20, ku), lerp(hy - 70 - idx_p * 24, by + (idx_p - 1) * 32, ku), 960, -180, True))
                        sparks.append((hx + 90, hy - 75, t - pt_hit, HERO_GLOW, 135))
                    elif t < pt_hit + 1.00:
                        sparks.append((bx - 20, by, t - (pt_hit + 0.60), BOSS_ACCENT, 145))
                        paint_shake = (math.sin(t * 115) * 12, math.cos(t * 95) * 9)
                        pop_texts.append((bx - 60, by - 95 - (t - pt_hit - 0.60) * 85, f"-{280 + idx_p * 110}!", HERO_ACCENT, 46))
            if t < 15.80:
                h_pose = "crouch"
                staff_info = ((hx - 50, hy - 20), (hx + 210, hy - 180), 24, 0.0, 0.0, False)
            else:
                ang = (t - 15.80) * 17.5
                h_pose, h_lean = "spin", 12
                staff_info = ((hx + 20 - math.cos(ang) * 100, hy - 65 - math.sin(ang) * 100), (hx + 20 + math.cos(ang) * 200, hy - 65 + math.sin(ang) * 200), 24, 34.0, 1.35, False)
            cam_x, cam_y, cam_zoom = 1240, 620, 1.30 + beat_pulse * 0.04
            subtitle = "满屏骷髅弹幕？" if t < 15.80 else "卡点三连全垒打抽回去！"
        elif t < 21.60:
            # 19.20s (Bar 13 Beat 1) = EXACT Wall-kick off MS Paint right border!
            bx, by, lhx, lhy, rhx, rhy = 1440, 560, 1190, 740, 1660, 720
            if t < 19.20:
                k = (t - 18.40) / 0.80
                hx, hy = parabola(980, FLOOR_Y, 1815, 420, 240, k)
                h_pose, h_face, b_expr = "jump", 1, "rage"
                staff_info = ((hx - 120, hy - 10), (hx + 140, hy - 120), 24, -18.0, 0.4, False)
                cam_x, cam_y, cam_zoom = lerp(1240, 1560, k), lerp(620, 480, k), 1.36
                subtitle = "借力蹬墙二段跳！"
            else:
                k = (t - 19.20) / 2.40
                hx, hy = parabola(1815, 420, 1460, 445, 220, ease_in(k))
                h_pose, h_face, h_aura, b_expr = "flip", -1, 0.90, "shock"
                sparks.append((1830, 420, t - 19.20, HERO_GLOW, 120))
                ang = lerp(-2.4, 1.35, ease_in(k))
                staff_info = ((hx, hy - 50), (hx + math.cos(ang) * 270, hy - 50 + math.sin(ang) * 270), 26, 50.0 * k, 1.55 * k, True)
                cam_x, cam_y, cam_zoom = lerp(1560, 1450, k), lerp(480, 535, k), lerp(1.26, 1.48, k)
                subtitle = "吃我一记满粗度天灵盖重劈！！"
        else:
            # 21.60s BAR 14 BEAT 3: MONOCHROME IMPACT FRAME + SUB-BASS DROP!
            u = (sim_t - 21.60) / 2.20
            hx, hy, h_face, h_pose = 1320, FLOOR_Y, 1, "crouch"
            bx, by = 1480, lerp(580, 845, ease_out(min(1.0, u * 3.0)))
            lhx, lhy, rhx, rhy = 1280, FLOOR_Y - 12, 1690, FLOOR_Y - 12
            b_expr = "shock" if u < 0.35 else "dizzy"
            staff_info = ((hx + 10, hy - 70), (bx - 10, by - 55), 26, -16 if u < 0.2 else 0, 1.6 if u < 0.15 else 0.0, u < 0.2)
            sparks.append((bx, by - 40, t - 21.60, BOSS_ACCENT, 240))
            if t < 22.25:
                paint_shake = (math.sin(t * 145) * 24, math.cos(t * 125) * 22)
            pop_texts.append((bx + 85, by - 140, "-999 CRIT!", BOSS_ACCENT, 58))
            cam_x, cam_y, cam_zoom = 1430, 680, 1.56 if u < 0.55 else 1.62
            subtitle = "暴击 -999！天灵盖起大包！"

    # ACT 4 (Bars 15–19: 24.00 – 32.00s — Boss Rage Spin & Steals Eraser!)
    elif t < 32.00:
        act_badge = "ACT 4 · 骷髅王狂暴转头 & 抢走「橡皮擦」！"
        thickness_ratio = 1.0
        if t < 27.20:
            b_expr = "rage"
            b_rot = (t - 24.00) * 760
            if t < 26.40:
                k = (t - 24.00) / 2.40
                bx, by = lerp(1480, 1080, ease_in(k)), lerp(830, 790, k)
                lhx, lhy, rhx, rhy = bx - 170, by - 110, bx + 170, by - 110
                hx, hy, h_pose = lerp(1280, 920, k), FLOOR_Y, "crouch"
                staff_info = ((hx + 45, hy - 145), (hx + 65, hy + 10), 24, -18 * math.sin(t * 60), 0.0, False)
                if k > 0.42:
                    sparks.append((hx + 70, hy - 70, (t * 4) % 0.35, GOLD_STAR, 120))
                    paint_shake = (math.sin(t * 120) * 11, math.cos(t * 100) * 8)
                cam_x, cam_y, cam_zoom = lerp(1360, 1040, k), 760, 1.55 + beat_pulse * 0.04
                subtitle = "不好！骷髅王进入狂暴转头！"
            else:
                k = (t - 26.40) / 0.80
                broken_staff_age = t - 26.40
                bx, by, lhx, lhy, rhx, rhy = 1120, 720, 980, 560, 1280, 560
                hx, hy = parabola(920, FLOOR_Y, 720, FLOOR_Y, 130, k)
                h_pose = "flip"
                sparks.append((960, 820, t - 26.40, BOSS_ACCENT, 190))
                paint_shake = (math.sin(t * 130) * 18, math.cos(t * 110) * 14)
                cam_x, cam_y, cam_zoom = 980, 720, 1.48
                subtitle = "长棍直接被转碎了！！"
        else:
            active_tool, b_expr = "eraser", "rage"
            if t < 28.40:
                k = (t - 27.20) / 1.20
                bx, by = 1160, lerp(720, 480, ease_out(k))
                rhx, rhy = lerp(1280, TOOLS["eraser"][0], ease_out(k)), lerp(560, TOOLS["eraser"][1] + 20, ease_out(k))
                lhx, lhy, hx, hy, h_pose = 980, 620, 720, FLOOR_Y, "crouch"
                cam_x, cam_y, cam_zoom = 1120, 420, 1.40
                subtitle = "它居然自己伸手抢走了【橡皮擦】！"
            else:
                k = (t - 28.40) / 3.60
                bx, by = lerp(1160, 960, k), 540 + math.sin(t * 7.85) * 20
                sweep = math.sin(k * math.pi * 3.0)
                rhx, rhy = 920 + sweep * 260, 790 + math.cos(k * math.pi * 3.0) * 70
                lhx, lhy = bx - 160, by + 150
                eraser_prop = (rhx, rhy, sweep * 35)
                eraser_scars.append((720, 770, 1280, 860, 52))
                if k > 0.45:
                    eraser_scars.append((690, 840, 1220, 710, 48))
                hx, hy = parabola(720, FLOOR_Y, 695, FLOOR_Y, 175, (k * 2.5) % 1.0)
                h_pose = "flip"
                cam_x, cam_y, cam_zoom = 960, 710, 1.48 + beat_pulse * 0.04
                subtitle = "橡皮擦所过之处直接抹除！极限躲闪！"

    # ACT 5 (Bars 20–25: 32.00 – 41.60s — Select Lock 33.6s -> Shrink 35.2s -> Pink 38.4s!)
    elif t < 41.60:
        act_badge = "ACT 5 · 选框封印 → 暴力缩小 → 芭比粉油漆桶！"
        if t < 35.20:
            active_tool = "select"
            bx, by, lhx, lhy, rhx, rhy = 1140, 580 + math.sin(t * 10) * 12, 960, 680, 1320, 680
            if t < 32.80:
                k = (t - 32.00) / 0.80
                hx, hy = parabola(695, FLOOR_Y, TOOLS["select"][0], TOOLS["select"][1] + 55, 220, k)
                h_pose, b_expr = "jump", "rage"
                cam_x, cam_y, cam_zoom = lerp(960, 1320, k), lerp(620, 360, k), 1.42
                subtitle = "绝境反杀——踩中【选框工具】！"
            else:
                k = ease_out(min(1.0, (t - 32.80) / 0.80))
                sx0, sy0 = 890, 420
                sx1, sy1 = lerp(sx0 + 30, 1390, k), lerp(sy0 + 30, 780, k)
                hx, hy, h_pose, h_face = sx1 + 18, sy1 + 10, "dash", -1
                b_expr = "shock" if t >= 33.60 else "rage"
                select_box = (sx0, sy0, sx1, sy1, t >= 33.60)
                if t >= 33.60:
                    sparks.append((1140, 600, t - 33.60, HERO_ACCENT, 195))
                cam_x, cam_y, cam_zoom = 1140, 590, 1.45
                subtitle = "把整个骷髅王死死框进选区！"
        elif t < 38.40:
            active_tool = "select"
            sk = ease_in_out(clamp((t - 35.20) / 2.20))
            b_scale = lerp(1.05, 0.28, sk)
            sx0, sy0 = 890, lerp(420, 680, sk)
            sx1, sy1 = lerp(1390, 1025, sk), 780
            bx, by = (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5
            lhx, lhy, rhx, rhy = bx - 165 * b_scale, by + 70 * b_scale, bx + 165 * b_scale, by + 70 * b_scale
            b_expr = "panic"
            select_box = (sx0, sy0, sx1, sy1, True)
            hx, hy, h_pose, h_face, h_lean = sx1 + 26, sy0 + 48, "crouch", -1, -22 * (1 - sk)
            if 35.20 < t < 37.40:
                paint_shake = (math.sin(t * 75) * 6, math.cos(t * 65) * 6)
            cam_x, cam_y, cam_zoom = lerp(1140, 990, sk), lerp(590, 710, sk), lerp(1.45, 2.20, sk)
            subtitle = "抓住选框锚点——给我缩小！！" if sk < 0.85 else "瞬间压成 1/4 迷你小骷髅！"
        elif t < 40.00:
            active_tool, b_scale = "bucket", 0.28
            u = (t - 38.40) / 1.60
            sx0, sy0, sx1, sy1 = 890, 680, 1025, 780
            bx, by = (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5
            lhx, lhy, rhx, rhy = bx - 50, by + 20, bx + 50, by + 20
            b_pink, b_expr = True, "shock"
            select_box = (sx0, sy0, sx1, sy1, True)
            pink_splash_fx = (bx, by, t - 38.40)
            hx, hy = parabola(1130, 520, 825, FLOOR_Y, 150, ease_out(min(1.0, u * 1.4)))
            h_pose = "jump" if u < 0.65 else "crouch"
            cam_x, cam_y, cam_zoom = 980, 725, 1.82
            subtitle = "顺手再浇一桶荧光芭比粉！"
        else:
            active_tool, b_scale, b_pink, b_expr = "select", 0.28, True, "dizzy"
            u = (t - 40.00) / 1.60
            hx, hy, h_pose = 860, FLOOR_Y, "throw"
            bx, by = parabola(960, 730, 1520, 760, 220, ease_out(u))
            lhx, lhy, rhx, rhy = bx - 48, by + 18, bx + 48, by + 18
            if 40.80 <= t < 41.15:
                paint_shake = (math.sin(t * 95) * 14, math.cos(t * 95) * 12)
            cam_x, cam_y, cam_zoom = lerp(960, 1260, u), 690, lerp(1.82, 1.35, u)
            subtitle = "连框带球狠狠甩飞！"

    # ACT 6 (Bars 26–29: 41.60 – 48.00s — 44.80s FINAL NUKE DROP + 46.40s Ctrl+Z!)
    else:
        act_badge = "ACT 6 · 终极蓄力光矛 & Ctrl+Z 潇洒收招"
        thickness_ratio, b_scale, b_pink, b_expr = 1.0, 0.28, True, "panic"
        if t < 44.40:
            active_tool = "line"
            u = (t - 41.60) / 2.80
            hx, hy, h_face, h_pose = 1520, FLOOR_Y, -1, "charge"
            h_lean, h_squash, h_aura = -20 * u, (1.16, 0.84), u
            staff_info = ((hx + 160, hy - 140), (hx - 230, hy - 35), 26, 0.0, 0.0, True)
            bx, by = 920, 680 + math.sin(t * 24) * 12
            lhx, lhy, rhx, rhy = bx - 45, by + 18, bx + 45, by + 18
            cam_x, cam_y, cam_zoom = lerp(1240, 1260, u), lerp(680, 720, u), lerp(1.32, 1.44, u)
            subtitle = "最后一击——满粗度炽白光矛！"
        elif t < 46.40:
            active_tool = "line"
            u = clamp((sim_t - 44.40) / 1.40)
            hx, hy, h_face, h_pose = 1480, FLOOR_Y, -1, "throw"
            spear_x = lerp(1360, 260, ease_in(min(1.0, u * 1.45)))
            spear_y = lerp(780, 560, min(1.0, u * 1.45))
            if u < 0.72:
                staff_info = ((spear_x + 280, spear_y + 38), (spear_x, spear_y), 28, 0.0, 0.0, True)
            if sim_t < 44.80:
                bx, by = 920, 680
                lhx, lhy, rhx, rhy = bx - 45, by + 18, bx + 45, by + 18
            elif sim_t < 45.20:
                k = (sim_t - 44.80) / 0.40
                bx, by = lerp(920, 300, k), lerp(680, 560, k)
                lhx, lhy, rhx, rhy = bx - 45, by + 18, bx + 45, by + 18
                sparks.append((920, 680, t - 44.80, HERO_GLOW, 265))
                paint_shake = (math.sin(t * 150) * 28, math.cos(t * 135) * 24)
            else:
                b_visible = False
                boss_dead_in_terraria = clamp((t - 45.20) / 1.10)
                sparks.append((310, 560, t - 45.20, PINK_SPLASH, 240))
                paint_shake = (math.sin(t * 110) * 14, math.cos(t * 100) * 10)
            cam_x, cam_y, cam_zoom = lerp(1200, 680, ease_out(u)), 610, lerp(1.45, 1.15, u)
            subtitle = "一发贯穿！轰回泰拉瑞亚窗口！！"
        else:
            active_tool, undo_flash, b_visible, boss_dead_in_terraria = "undo", 1.0, False, 1.0
            hx, hy, h_face, h_pose = 1220, FLOOR_Y, 1, "idle"
            staff_info = ((hx + 34, hy - 230), (hx + 34, hy), 22, 0.0, 0.0, False)
            cam_x, cam_y, cam_zoom = 960, 540, 1.00
            subtitle = "Ctrl+Z 复原！下期让主角拆哪个软件？"

    # Rasterize stage
    stage = Image.new("RGB", (STAGE_W, STAGE_H), BG_DESKTOP)
    D = ImageDraw.Draw(stage)
    draw_desktop_and_windows(D, active_tool, thickness_ratio, paint_shake, terraria_cracked, undo_flash, boss_dead_in_terraria)
    sx, sy = paint_shake

    for x0, y0, x1, y1, w in eraser_scars:
        D.line((x0 + sx, y0 + sy, x1 + sx, y1 + sy), fill=(224, 242, 254), width=w + 10)
        D.line((x0 + sx, y0 + sy, x1 + sx, y1 + sy), fill=WHITE, width=w)
    if broken_1px_age >= 0:
        D.line((1270, 845, 1385, 815, 1405, 865 + min(65, broken_1px_age * 120)), fill=INK, width=4)
    if broken_staff_age >= 0 and broken_staff_age < 1.2:
        k = broken_staff_age
        D.line((960 - k * 240, 810 - k * 140 + 480 * k * k, 1040 - k * 240, 740 - k * 140 + 480 * k * k), fill=INK, width=22)
        D.line((1020 + k * 280, 830 - k * 220 + 520 * k * k, 1140 + k * 280, 870 - k * 220 + 520 * k * k), fill=INK, width=22)
    if pink_splash_fx is not None and pink_splash_fx[2] >= 0:
        pcx, pcy, age = pink_splash_fx
        rr = 30 + ease_out(min(1.0, age * 3.5)) * 135
        D.ellipse((pcx - rr, pcy - rr * 0.7, pcx + rr, pcy + rr * 0.7), fill=(252, 231, 243), outline=PINK_SPLASH, width=5)
        rng = random.Random(42)
        for _ in range(12):
            a, d, dr = rng.uniform(0, 6.28), rng.uniform(0.6, 1.35) * rr, rng.uniform(6, 15)
            D.ellipse((pcx + math.cos(a) * d - dr, pcy + math.sin(a) * d * 0.8 - dr, pcx + math.cos(a) * d + dr, pcy + math.sin(a) * d * 0.8 + dr), fill=PINK_SPLASH)
    if select_box is not None:
        x0, y0, x1, y1, handles = select_box
        for px in range(int(x0), int(x1), 36):
            D.line((px, y0, min(px + 18, x1), y0), fill=HERO_ACCENT, width=4)
            D.line((px, y1, min(px + 18, x1), y1), fill=HERO_ACCENT, width=4)
        for py in range(int(y0), int(y1), 36):
            D.line((x0, py, x0, min(py + 18, y1)), fill=HERO_ACCENT, width=4)
            D.line((x1, py, x1, min(py + 18, y1)), fill=HERO_ACCENT, width=4)
        if handles:
            for hx_h in (x0, (x0 + x1) * 0.5, x1):
                for hy_h in (y0, (y0 + y1) * 0.5, y1):
                    if not (hx_h == (x0 + x1) * 0.5 and hy_h == (y0 + y1) * 0.5):
                        D.rectangle((hx_h - 8, hy_h - 8, hx_h + 8, hy_h + 8), fill=WHITE, outline=INK, width=3)

    if b_visible:
        draw_skeletron_lineart(D, bx, by, lhx, lhy, rhx, rhy, scale=b_scale, rot_deg=b_rot, expr=b_expr, pink_tint=b_pink, t=sim_t, show_hands=b_hands)
    if eraser_prop is not None:
        ex, ey, _ = eraser_prop
        D.polygon([(ex - 54, ey + 20), (ex - 10, ey - 48), (ex + 56, ey - 16), (ex + 12, ey + 52)], fill=(251, 207, 232), outline=INK, width=5)
        D.text((ex, ey), "橡皮", fill=INK, font=get_font(22), anchor="mm")

    hand_pos = draw_hero_lineart(D, hx, hy, facing=h_face, pose=h_pose, t=sim_t, squash=h_squash, lean_deg=h_lean, arm_angle_deg=h_arm, aura=h_aura)
    if draw_short_sword:
        ang_s = math.radians(h_arm)
        D.line((hand_pos[0], hand_pos[1], hand_pos[0] + math.cos(ang_s) * 58 * h_face, hand_pos[1] + math.sin(ang_s) * 58), fill=(148, 163, 184), width=8)
        D.line((hand_pos[0], hand_pos[1], hand_pos[0] + math.cos(ang_s) * 58 * h_face, hand_pos[1] + math.sin(ang_s) * 58), fill=INK, width=3)
    if staff_info is not None:
        draw_curved_staff(D, *staff_info)
    for p in projectiles:
        draw_skull_projectile(D, *p)
    for sp in sparks:
        draw_impact_sparks(D, *sp)
    for px_t, py_t, txt_s, col_s, fsz in pop_texts:
        D.text((px_t + 3, py_t + 3), txt_s, fill=INK, font=get_font(fsz), anchor="mm")
        D.text((px_t, py_t), txt_s, fill=col_s, font=get_font(fsz), anchor="mm")

    if is_impact_invert:
        arr = np.asarray(stage, dtype=np.uint8)
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        bw = np.where(lum > 140, 12, 248).astype(np.uint8)
        stage = Image.fromarray(np.stack([bw, bw, bw], axis=-1), mode="RGB")
        Di = ImageDraw.Draw(stage)
        for k in range(28):
            a = k * (2 * math.pi / 28)
            Di.line((cam_x + math.cos(a) * 160, cam_y + math.sin(a) * 160, cam_x + math.cos(a) * 1100, cam_y + math.sin(a) * 1100), fill=(250, 250, 250) if k % 2 == 0 else (20, 20, 20), width=6)

    return stage, (cam_x, cam_y, cam_zoom), subtitle, act_badge, is_impact_invert, beat_pulse


def crop_camera(stage: Image.Image, cam, out_w: int, out_h: int, subtitle: str, act_badge: str, t_sec: float, beat_pulse: float, vertical: bool = False) -> Image.Image:
    cx, cy, zoom = cam
    if vertical:
        if t_sec >= 46.40:
            cx = 1180.0
        vw = min(STAGE_W, STAGE_H * (out_w / out_h) / max(0.85, zoom * 0.72))
        vh = vw * (out_h / out_w)
        if vh > STAGE_H:
            vh, vw = STAGE_H, STAGE_H * (out_w / out_h)
    else:
        vw, vh = STAGE_W / zoom, STAGE_H / zoom

    x0 = clamp(cx - vw * 0.5, 0, STAGE_W - vw)
    y0 = clamp(cy - vh * 0.5, 0, STAGE_H - vh)
    cropped = stage.crop((x0, y0, x0 + vw, y0 + vh)).resize((out_w, out_h), Image.Resampling.BILINEAR)
    D = ImageDraw.Draw(cropped)

    # Top pill with 150 BPM live beat dot indicator!
    badge_font = get_font(21 if not vertical else 19)
    beat_no = int(t_sec / BEAT) + 1
    badge_txt = f"{act_badge}  {t_sec:04.1f}s · 150BPM #{beat_no}"
    bb = D.textbbox((0, 0), badge_txt, font=badge_font)
    bw = min(out_w - 36, (bb[2] - bb[0]) + 54)
    D.rounded_rectangle((18, 16, 18 + bw, 58), 10, fill=(15, 23, 42))
    dot_r = 6 + int(beat_pulse * 4)
    D.ellipse((34 - dot_r, 37 - dot_r, 34 + dot_r, 37 + dot_r), fill=BOSS_ACCENT if beat_pulse > 0.35 else HERO_ACCENT)
    D.text((50, 37), badge_txt, fill=HERO_GLOW, font=badge_font, anchor="lm")

    if subtitle:
        sub_y = int(out_h * (0.89 if not vertical else 0.76))
        fnt = get_font(40 if not vertical else 34)
        D.text((out_w // 2, sub_y), subtitle, fill=GOLD_STAR, font=fnt, anchor="mm", stroke_width=6, stroke_fill=INK)
    return cropped


def _render_chunk(args_tuple):
    frame_indices, out_w, out_h, vertical = args_tuple
    out = []
    for fi in frame_indices:
        stage, cam, sub, badge, _, bp = render_stage_frame(fi)
        out.append(crop_camera(stage, cam, out_w, out_h, sub, badge, fi / FPS, bp, vertical=vertical).tobytes())
    return out


def render_mp4(out_path: Path, wav_path: Path, out_w: int, out_h: int, vertical: bool = False, workers: int = 8) -> None:
    indices = list(range(TOTAL_FRAMES))
    chunk_size = max(1, (TOTAL_FRAMES + workers - 1) // workers)
    chunks = [(indices[i : i + chunk_size], out_w, out_h, vertical) for i in range(0, TOTAL_FRAMES, chunk_size)]
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-",
        "-i", str(wav_path),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for batch in ex.map(_render_chunk, chunks):
            for b in batch:
                proc.stdin.write(b)
    proc.stdin.close()
    err = proc.stderr.read()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {err.decode('utf-8', errors='ignore')}")


def render_contact_sheet(out_jpg: Path) -> None:
    sample_times = [
        0.4, 3.2, 5.0, 6.8,
        8.5, 9.4, 11.2, 13.0,
        14.0, 16.4, 20.8, 21.65,
        24.8, 29.2, 33.8, 36.8,
        38.6, 43.6, 44.85, 47.0,
    ]
    cols, rows, tw, th = 4, 5, 480, 270
    sheet = Image.new("RGB", (cols * tw, rows * th), (15, 23, 42))
    for i, ts in enumerate(sample_times):
        fi = min(TOTAL_FRAMES - 1, int(ts * FPS))
        stage, cam, sub, badge, _, bp = render_stage_frame(fi)
        tile = crop_camera(stage, cam, 960, 540, sub, badge, ts, bp, vertical=False).resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, ((i % cols) * tw, (i // cols) * th))
    sheet.save(out_jpg, quality=92)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    args = ap.parse_args()

    sheet_path = ROOT / "storyboard_contact.jpg"
    print(f"[1/4] Rendering 150 BPM contact sheet -> {sheet_path}")
    render_contact_sheet(sheet_path)

    wav_path = ROOT / "ep04_ost_sfx_150bpm.wav"
    print(f"[2/4] Synthesizing 150 BPM Chiptune-Rock Boss OST + SFX -> {wav_path}")
    build_hype_ost_and_sfx(wav_path)

    mp4_16x9 = ROOT / "ep04_animatic_16x9.mp4"
    print(f"[3/4] Rendering 16:9 Beat-Locked Animatic -> {mp4_16x9}")
    render_mp4(mp4_16x9, wav_path, 1280, 720, vertical=False, workers=args.workers)

    mp4_9x16 = ROOT / "ep04_animatic_9x16.mp4"
    print(f"[4/4] Rendering 9:16 Beat-Locked Animatic -> {mp4_9x16}")
    render_mp4(mp4_9x16, wav_path, 720, 1280, vertical=True, workers=args.workers)
    print("DONE!")


if __name__ == "__main__":
    main()
