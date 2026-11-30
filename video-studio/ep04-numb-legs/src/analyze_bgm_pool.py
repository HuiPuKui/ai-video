#!/usr/bin/env python3
"""Analyze candidate BGM tracks for fixed heavy-beat rhythm, BPM, punch ratio,
and best beat-aligned 24s audition window for rapid beat-cut short videos.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np

SR = 22050
HOP = 256  # 11.61 ms per frame
FPS_ENV = SR / HOP

POOL_DIR = Path("/Users/huipukui/Desktop/AllFile/video-studio/ep04-numb-legs/audio/bgm_pool")
OUT_JSON = Path("/Users/huipukui/Desktop/AllFile/video-studio/ep04-numb-legs/audio/bgm_analysis.json")


def decode_mono(path: Path) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"
    ]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.float32)


def compute_band_onsets(y: np.ndarray):
    """Return (kick_onset, perc_onset, rms_env) at FPS_ENV frame rate."""
    n_frames = (len(y) - 1024) // HOP
    if n_frames < 200:
        return None
    win = np.hanning(1024).astype(np.float32)
    idx = np.arange(1024)[None, :] + (np.arange(n_frames) * HOP)[:, None]
    frames = y[idx] * win[None, :]
    spec = np.abs(np.fft.rfft(frames, axis=1))
    freqs = np.fft.rfftfreq(1024, d=1.0 / SR)

    # Sub/kick band: 35..170 Hz
    m_kick = (freqs >= 35) & (freqs <= 170)
    # Snare/clap/percussion band: 170..5500 Hz
    m_perc = (freqs > 170) & (freqs <= 5500)

    # Log-compressed spectral flux (half-wave rectified)
    s_log = np.log1p(10.0 * spec)
    diff = np.maximum(0.0, np.diff(s_log, axis=0, prepend=s_log[:1]))

    kick_flux = diff[:, m_kick].mean(axis=1)
    perc_flux = diff[:, m_perc].mean(axis=1)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)

    # Combined heavy-accent onset (emphasize kick + sharp percussive attack)
    combined = 0.60 * (kick_flux / (np.percentile(kick_flux, 95) + 1e-6)) + \
               0.40 * (perc_flux / (np.percentile(perc_flux, 95) + 1e-6))
    return kick_flux, perc_flux, combined, rms


def estimate_bpm_and_grid(onset: np.ndarray, rms: np.ndarray):
    """Find best active 24s window, exact fixed BPM, beat phase, punch ratio, stability."""
    dur_s = len(onset) / FPS_ENV
    win_frames = int(min(24.0, max(12.0, dur_s - 4.0)) * FPS_ENV)

    # Scan candidate start times (every 2s, skip very end) to pick the punchiest active groove
    # (preferring early-to-mid track so it's representative and full energy)
    step = int(2.0 * FPS_ENV)
    best_win = (0, win_frames, -1.0)
    max_start = max(0, len(onset) - win_frames - int(2.0 * FPS_ENV))
    for st in range(0, max_start + 1, step):
        seg_o = onset[st:st + win_frames]
        seg_r = rms[st:st + win_frames]
        # Score by mean energy * onset peakiness (p95 / median)
        energy = float(np.mean(seg_r))
        peakiness = float(np.percentile(seg_o, 95) / (np.median(seg_o) + 1e-4))
        score = energy * np.log1p(peakiness)
        if score > best_win[2]:
            best_win = (st, st + win_frames, score)

    st, en, _ = best_win
    seg = onset[st:en]
    seg_norm = seg - np.mean(seg)
    seg_norm = np.maximum(0.0, seg)

    # Fine BPM grid search using phase-maximized comb filter (92..148 BPM)
    # Test every 0.25 BPM, then refine around best ±1.0 BPM at 0.05 BPM
    def eval_bpm(bpm: float, signal: np.ndarray):
        period = (60.0 / bpm) * FPS_ENV
        # Search phase in [0, period)
        n_phases = int(round(period))
        best_val = -1.0
        best_ph = 0.0
        n = len(signal)
        for ph_i in range(n_phases):
            ph = ph_i * (period / n_phases)
            ks = np.arange(int((n - ph) / period))
            if len(ks) < 8:
                continue
            pos = np.round(ph + ks * period).astype(int)
            pos = pos[(pos >= 1) & (pos < n - 1)]
            # Local max within ±2 frames (±23ms)
            hits = np.maximum(signal[pos], np.maximum(signal[pos - 1], signal[pos + 1]))
            # Compare against midpoint offbeats
            off = np.round(ph + (ks + 0.5) * period).astype(int)
            off = off[(off >= 1) & (off < n - 1)]
            val = float(np.mean(hits))
            if val > best_val:
                best_val = val
                best_ph = ph
        return best_val, best_ph

    # First coarse scan (favor 105..136 slightly only as tie-breaker against double-time)
    best_bpm = 120.0
    best_score = -1.0
    best_ph = 0.0
    for bpm in np.arange(92.0, 146.5, 0.5):
        v, ph = eval_bpm(bpm, seg_norm)
        # Gentle prior centered at 122 BPM so 120 beats 60 or 240, and 128 beats 96 harmonic
        prior = 1.0 - 0.06 * ((bpm - 122.0) / 30.0) ** 2
        if v * prior > best_score:
            best_score = v * prior
            best_bpm = float(bpm)
            best_ph = ph

    # Fine refine ±1.0 BPM at 0.05 BPM
    for bpm in np.arange(best_bpm - 1.0, best_bpm + 1.01, 0.05):
        v, ph = eval_bpm(bpm, seg_norm)
        if v > best_score:
            best_score = v
            best_bpm = float(bpm)
            best_ph = ph

    # Also check if half/double or exact integer BPM (electronic music is almost always integer BPM!)
    int_bpm = round(best_bpm)
    v_int, ph_int = eval_bpm(float(int_bpm), seg_norm)
    v_raw, ph_raw = eval_bpm(best_bpm, seg_norm)
    if v_int >= 0.96 * v_raw:
        best_bpm = float(int_bpm)
        best_ph = ph_int

    # Compute punch_ratio & grid stability across the 24s segment
    period = (60.0 / best_bpm) * FPS_ENV
    n = len(seg_norm)
    ks = np.arange(int((n - best_ph) / period))
    pos = np.round(best_ph + ks * period).astype(int)
    pos = pos[(pos >= 2) & (pos < n - 2)]
    hits = np.array([np.max(seg_norm[p - 2:p + 3]) for p in pos])

    # Off-beat troughs (quarter & three-quarter between beats, avoiding eighth-note hi-hats slightly)
    bg = np.median(seg_norm) + 1e-4
    punch_ratio = float(np.mean(hits) / bg)

    # Beat consistency: fraction of beats in window that exceed 1.5x median
    hit_consistency = float(np.mean(hits > 1.5 * bg))

    # Phase stability: compare first half vs second half optimal phase at same BPM
    mid = n // 2
    _, ph1 = eval_bpm(best_bpm, seg_norm[:mid])
    _, ph2 = eval_bpm(best_bpm, seg_norm[mid:])
    # Expected phase in second half
    exp_ph2 = (ph1 - (mid % period)) % period
    drift = min(abs(ph2 - exp_ph2), period - abs(ph2 - exp_ph2))
    drift_ms = float(drift / FPS_ENV * 1000.0)

    # Snap window start to an exact downbeat (pick strongest of 4 beats mod 4!)
    bar_strengths = [float(np.mean(hits[m::4])) for m in range(4)]
    downbeat_mod = int(np.argmax(bar_strengths))
    bar_contrast = float(max(bar_strengths) / (np.mean(bar_strengths) + 1e-6))

    first_downbeat_frame = st + int(round(best_ph + downbeat_mod * period))
    start_sec = float(first_downbeat_frame / FPS_ENV)

    # Check if an earlier section (near 0..16s) already has strong beats
    return {
        "duration_s": round(dur_s, 2),
        "bpm": round(best_bpm, 2),
        "beat_s": round(60.0 / best_bpm, 4),
        "bar4_s": round(240.0 / best_bpm, 3),
        "bar8_s": round(480.0 / best_bpm, 3),
        "frames_per_beat_30fps": round(30.0 * 60.0 / best_bpm, 2),
        "punch_ratio": round(punch_ratio, 2),
        "hit_consistency": round(hit_consistency, 3),
        "phase_drift_ms": round(drift_ms, 1),
        "bar_contrast": round(bar_contrast, 2),
        "audition_start_s": round(start_sec, 3),
    }


def main():
    files = sorted(POOL_DIR.glob("*.mp3"))
    results = []
    for p in files:
        if p.stat().st_size < 100_000:
            continue
        try:
            y = decode_mono(p)
            res = compute_band_onsets(y)
            if res is None:
                continue
            kick_f, perc_f, comb, rms = res
            info = estimate_bpm_and_grid(comb, rms)
            # Also compute kick-only punch on the exact same grid
            kick_energy = float(np.percentile(kick_f, 95) / (np.median(kick_f) + 1e-4))
            perc_energy = float(np.percentile(perc_f, 95) / (np.median(perc_f) + 1e-4))
            info["file"] = p.name
            info["kick_punch"] = round(kick_energy, 2)
            info["perc_punch"] = round(perc_energy, 2)
            # Composite score: high punch, high consistency, low phase drift!
            drift_pen = 1.0 if info["phase_drift_ms"] <= 25 else 0.65
            info["rhythm_score"] = round(
                info["punch_ratio"] * info["hit_consistency"] * drift_pen * (0.7 + 0.3 * info["bar_contrast"]),
                2,
            )
            results.append(info)
        except Exception as e:
            print(f"ERR {p.name}: {e}", file=sys.stderr)

    results.sort(key=lambda x: x["rhythm_score"], reverse=True)
    OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False))

    print(f"{'FILE':<26} {'BPM':>6} {'4拍(s)':>6} {'PUNCH':>6} {'CONS':>5} {'DRIFT':>6} {'KICK':>6} {'SCORE':>6} {'START':>6}")
    print("-" * 86)
    for r in results:
        print(
            f"{r['file']:<26} {r['bpm']:>6.1f} {r['bar4_s']:>6.2f} "
            f"{r['punch_ratio']:>6.2f} {r['hit_consistency']:>5.2f} "
            f"{r['phase_drift_ms']:>5.1f}ms {r['kick_punch']:>6.1f} "
            f"{r['rhythm_score']:>6.2f} {r['audition_start_s']:>6.2f}"
        )


if __name__ == "__main__":
    main()
