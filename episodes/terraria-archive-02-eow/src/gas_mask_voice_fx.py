#!/usr/bin/env python3
"""
EP02 1998 矿井防毒面具 / 变声 / 防爆对讲机 音频处理工具 (Mac / Windows 通用)

用途 1 — 处理你自己的录音或 ElevenLabs / Fish Audio 变声后的干声：
  python3 src/gas_mask_voice_fx.py --in my_line.wav --out out.mp3 --preset pov_mask
  python3 src/gas_mask_voice_fx.py --in my_line.wav --out out.mp3 --preset tunnel_mask --pitch-ratio 0.86 --grit 0.25
  python3 src/gas_mask_voice_fx.py --in my_line.wav --out out.mp3 --preset radio_mask --pitch-ratio 0.88

预设说明 (--preset)：
  voice_only   仅变音（降基频+拉长声道共振峰+轻微烟嗓颗粒感，不加面具）
  pov_mask     【Style A】贴脸防毒面具内录（适合主角/持机者：橡胶腔体闷声 + 气阀气流 + 贴脸压缩）
  tunnel_mask  【Style B】隔面具 + 湿润矿道回声（适合身旁老周：隔橡胶面罩发闷 + 井下岩壁反射 + 极弱风机底噪）
  radio_mask   【Style C】防毒面具 + 1998 矿井防爆对讲机（窄带过载削波 + 真实 PTT 按键咔滋尾音 + 电流底噪）

用途 2 — 生成 EP02 全套对比试听样例（需安装 edge-tts，可用 uv run --with edge-tts 运行）：
  uv run --with edge-tts python3 src/gas_mask_voice_fx.py --build-demos
"""

import argparse
import asyncio
import math
import os
import random
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "audio" / "mask_demos"


def _resolve_ffmpeg() -> str:
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


FFMPEG_BIN = _resolve_ffmpeg()


def run_ffmpeg(args: list[str]) -> None:
    cmd = [FFMPEG_BIN, "-y", "-v", "error"] + args
    subprocess.run(cmd, check=True)


def write_mono_wav(path: Path, samples: list[float], sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        clipped = [max(-0.99, min(0.99, s)) for s in samples]
        pcm = struct.pack(f"<{len(clipped)}h", *(int(s * 32767.0) for s in clipped))
        wf.writeframes(pcm)


def read_mono_wav(path: Path) -> tuple[list[float], int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        ch = wf.getnchannels()
        raw = wf.readframes(n)
    ints = struct.unpack(f"<{n * ch}h", raw)
    if ch > 1:
        floats = [sum(ints[i : i + ch]) / (ch * 32768.0) for i in range(0, len(ints), ch)]
    else:
        floats = [x / 32768.0 for x in ints]
    return floats, sr


def normalize_to_wav(src: Path, dst: Path) -> None:
    run_ffmpeg([
        "-i", str(src),
        "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-46dB,"
               "areverse,silenceremove=start_periods=1:start_silence=0.06:start_threshold=-46dB,areverse,"
               "apad=pad_dur=0.18",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst),
    ])


def apply_voice_change(src_wav: Path, dst_wav: Path, pitch_ratio: float = 1.0, grit: float = 0.0) -> None:
    """
    Formant + pitch shift via asetrate+aresample+atempo (zero robotic phase vocoder artifacts),
    plus optional subtle mid-band throat gravel saturation.
    pitch_ratio < 1.0 deepens voice & thickens vocal tract (e.g. 0.86 ≈ older rough miner).
    """
    chain = []
    if abs(pitch_ratio - 1.0) > 1e-3:
        inv_tempo = 1.0 / pitch_ratio
        # Chain atempo if needed (valid range 0.5..2.0, our ratios 0.78..1.25 are always safe)
        chain.append(f"asetrate={int(round(SR * pitch_ratio))}")
        chain.append(f"aresample={SR}")
        chain.append(f"atempo={inv_tempo:.5f}")

    if grit > 0.01:
        # Parallel mid-band gravel saturation + slight chest warmth
        pre = ",".join(chain) + "," if chain else ""
        fc = (
            f"[0:a]{pre}highpass=f=85,equalizer=f=155:t=q:w=1.2:g=2.5,asplit=2[dry][drv];"
            f"[drv]highpass=f=320,lowpass=f=2200,volume=2.6,asoftclip=type=atan:threshold=0.42,"
            f"volume={grit:.3f}[grit];"
            f"[dry][grit]amix=inputs=2:normalize=0,alimiter=limit=0.95[out]"
        )
        run_ffmpeg(["-i", str(src_wav), "-filter_complex", fc, "-map", "[out]", "-ar", str(SR), "-ac", "1", str(dst_wav)])
    elif chain:
        run_ffmpeg(["-i", str(src_wav), "-af", ",".join(chain), "-ar", str(SR), "-ac", "1", str(dst_wav)])
    else:
        shutil.copy2(src_wav, dst_wav)


def synthesize_valve_hiss_layer(voice_wav: Path, dst_wav: Path, seed: int = 7) -> None:
    """
    Physically modeled rubber respirator valve air-hiss driven by the speech amplitude envelope.
    Air only pushes through the rubber exhale flap when the speaker talks/exhales.
    """
    samples, sr = read_mono_wav(voice_wav)
    n = len(samples)
    win = max(1, int(sr * 0.018))

    # Fast smoothed RMS envelope
    env = [0.0] * n
    acc = 0.0
    for i, s in enumerate(samples):
        acc += s * s
        if i >= win:
            old = samples[i - win]
            acc -= old * old
        env[i] = math.sqrt(max(0.0, acc / min(i + 1, win)))

    peak_env = max(env) if env else 1.0
    if peak_env < 1e-6:
        peak_env = 1.0

    # Smooth attack / slightly slower release (air lingers ~70ms after plosives inside the mask)
    smooth = [0.0] * n
    cur = 0.0
    atk = 1.0 - math.exp(-1.0 / (sr * 0.012))
    rel = 1.0 - math.exp(-1.0 / (sr * 0.075))
    for i, e in enumerate(env):
        ne = e / peak_env
        coef = atk if ne > cur else rel
        cur += coef * (ne - cur)
        smooth[i] = cur

    rng = random.Random(seed)
    raw_hiss = [0.0] * n
    lp = 0.0
    hp_prev_in = 0.0
    hp_prev_out = 0.0
    for i in range(n):
        w = rng.uniform(-1.0, 1.0)
        # Simple pink-ish shaping + rubber valve 34Hz subtle flap flutter
        lp = 0.72 * lp + 0.28 * w
        hp = 0.88 * (hp_prev_out + lp - hp_prev_in)
        hp_prev_in = lp
        hp_prev_out = hp
        flutter = 0.82 + 0.18 * math.sin(2.0 * math.pi * 34.0 * i / sr)
        raw_hiss[i] = hp * smooth[i] * flutter * 0.22

    tmp_raw = dst_wav.with_suffix(".raw_hiss.wav")
    write_mono_wav(tmp_raw, raw_hiss, sr)
    # Band-shape through respirator canister air channel (650Hz - 2200Hz)
    run_ffmpeg([
        "-i", str(tmp_raw),
        "-af", "highpass=f=650:poles=2,lowpass=f=2200:poles=2,equalizer=f=1250:t=q:w=1.4:g=4",
        "-ar", str(sr), "-ac", "1", str(dst_wav),
    ])
    tmp_raw.unlink(missing_ok=True)


def synthesize_ptt_clicks(start_wav: Path, end_wav: Path, seed: int = 42) -> None:
    """Generate authentic 1998 industrial mine walkie-talkie PTT key-down & squelch-tail clicks."""
    rng = random.Random(seed)

    # Start PTT click: ~105 ms (plastic switch transient + brief carrier burst)
    n_start = int(SR * 0.105)
    s_buf = [0.0] * n_start
    for i in range(n_start):
        t = i / SR
        click = 0.0
        if t < 0.009:
            click = math.sin(2.0 * math.pi * 1650.0 * t) * math.exp(-t * 420.0) * 0.75
            click += math.sin(2.0 * math.pi * 410.0 * t) * math.exp(-t * 280.0) * 0.45
        burst_env = math.sin(math.pi * min(1.0, max(0.0, (t - 0.006) / 0.095)))
        static = rng.uniform(-1.0, 1.0) * burst_env * 0.18
        # Very subtle carrier thump
        thump = math.sin(2.0 * math.pi * 920.0 * t) * math.exp(-max(0.0, t - 0.012) * 55.0) * (0.09 if t > 0.012 else 0.0)
        s_buf[i] = click + static + thump

    tmp_s = start_wav.with_suffix(".tmp.wav")
    write_mono_wav(tmp_s, s_buf, SR)
    run_ffmpeg([
        "-i", str(tmp_s),
        "-af", "highpass=f=450:poles=2,lowpass=f=2700:poles=2,asoftclip=type=tanh:threshold=0.65,volume=0.58",
        "-ar", str(SR), "-ac", "1", str(start_wav),
    ])
    tmp_s.unlink(missing_ok=True)

    # End squelch tail: ~155 ms (static tail + sharp squelch gate snap)
    n_end = int(SR * 0.155)
    e_buf = [0.0] * n_end
    for i in range(n_end):
        t = i / SR
        if t < 0.115:
            env = 0.85 + 0.15 * math.sin(2.0 * math.pi * 50.0 * t)
            e_buf[i] = rng.uniform(-1.0, 1.0) * env * 0.24
        elif t < 0.130:
            # Squelch snap
            dt = t - 0.115
            e_buf[i] = (math.sin(2.0 * math.pi * 1900.0 * dt) * 0.55 + rng.uniform(-0.3, 0.3)) * math.exp(-dt * 260.0)
        else:
            e_buf[i] = 0.0

    tmp_e = end_wav.with_suffix(".tmp.wav")
    write_mono_wav(tmp_e, e_buf, SR)
    run_ffmpeg([
        "-i", str(tmp_e),
        "-af", "highpass=f=520:poles=2,lowpass=f=2900:poles=2,asoftclip=type=tanh:threshold=0.6,volume=0.55",
        "-ar", str(SR), "-ac", "1", str(end_wav),
    ])
    tmp_e.unlink(missing_ok=True)


def synthesize_mask_breath(dst_wav: Path, dur: float = 0.42, inhale: bool = True, seed: int = 19) -> None:
    """Subtle muffled rubber-mask breath (short tense inhale before urgent line)."""
    rng = random.Random(seed)
    n = int(SR * dur)
    buf = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        # Asymmetric breath swell
        env = (math.sin(math.pi * (u ** 0.72)) if inhale else math.sin(math.pi * (u ** 1.35))) ** 1.4
        w = rng.uniform(-1.0, 1.0)
        lp = 0.82 * lp + 0.18 * w
        # Faint valve turbulence
        turbulence = 0.88 + 0.12 * math.sin(2.0 * math.pi * 26.0 * t)
        buf[i] = lp * env * turbulence * 0.26

    tmp = dst_wav.with_suffix(".tmp.wav")
    write_mono_wav(tmp, buf, SR)
    freq_hi = 1750 if inhale else 1450
    freq_res = 620 if inhale else 420
    run_ffmpeg([
        "-i", str(tmp),
        "-af", f"highpass=f=240:poles=2,lowpass=f={freq_hi}:poles=2,"
               f"equalizer=f={freq_res}:t=q:w=2.0:g=6,aecho=0.85:0.75:5|11:0.30|0.16,volume=0.38",
        "-ar", str(SR), "-ac", "1", str(dst_wav),
    ])
    tmp.unlink(missing_ok=True)


def apply_preset(src_wav: Path, dst_path: Path, preset: str, pitch_ratio: float = 1.0, grit: float = 0.0) -> None:
    with tempfile.TemporaryDirectory(prefix="gasmask_fx_") as td:
        tdir = Path(td)
        clean_wav = tdir / "00_clean.wav"
        vc_wav = tdir / "01_vc.wav"
        normalize_to_wav(src_wav, clean_wav)
        apply_voice_change(clean_wav, vc_wav, pitch_ratio=pitch_ratio, grit=grit)

        final_wav = tdir / "99_final.wav"

        if preset == "voice_only":
            run_ffmpeg([
                "-i", str(vc_wav),
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar", str(SR), "-ac", "1", str(final_wav),
            ])

        elif preset == "pov_mask":
            # Style A: Close-mic POV inside thick rubber respirator cup (Helmetcam right beside mask!)
            mask_core = tdir / "02_mask_core.wav"
            hiss_wav = tdir / "03_valve_hiss.wav"
            run_ffmpeg([
                "-i", str(vc_wav),
                "-af", (
                    "highpass=f=120:poles=2,"
                    "equalizer=f=210:t=q:w=1.1:g=4.5,"      # Heavy close-mic chest proximity inside mask
                    "equalizer=f=345:t=q:w=2.4:g=8.5,"      # Strong hollow rubber-cup primary resonance!
                    "equalizer=f=690:t=q:w=2.8:g=5.0,"      # Cheek & charcoal canister secondary resonance
                    "equalizer=f=1250:t=q:w=1.4:g=-6.5,"    # Thick rubber wall kills open-air nasal clarity
                    "equalizer=f=1800:t=q:w=2.2:g=2.5,"     # Speech diaphragm consonant readability
                    "lowpass=f=1850:poles=2,"               # Steep thick-rubber high-cut (unmistakably inside mask!)
                    "lowpass=f=2400:poles=1,"
                    "aecho=0.86:0.78:4.2|9.1|14.5:0.38|0.24|0.12,"  # Tight claustrophobic rubber cup comb resonance
                    "acompressor=threshold=-20dB:ratio=6:attack=3:release=50:makeup=5dB,"
                    "asoftclip=type=tanh:threshold=0.68,"
                    "loudnorm=I=-16:TP=-1.5:LRA=10"
                ),
                "-ar", str(SR), "-ac", "1", str(mask_core),
            ])
            synthesize_valve_hiss_layer(vc_wav, hiss_wav)
            run_ffmpeg([
                "-i", str(mask_core),
                "-i", str(hiss_wav),
                "-filter_complex", (
                    "[1:a]lowpass=f=1700:poles=2,volume=0.18[h];"
                    "[0:a][h]amix=inputs=2:duration=first:normalize=0,"
                    "loudnorm=I=-16:TP=-1.5:LRA=10[out]"
                ),
                "-map", "[out]", "-ar", str(SR), "-ac", "1", str(final_wav),
            ])

        elif preset == "tunnel_mask":
            # Style B: Coworker (Lao Zhou) wearing rubber respirator 2-3m away in damp rock mine shaft
            mask_dry = tdir / "02_mask_dry.wav"
            mask_tunnel = tdir / "03_mask_tunnel.wav"
            # Step 1: Thick rubber respirator muffle (voice trapped behind rubber + canister)
            run_ffmpeg([
                "-i", str(vc_wav),
                "-af", (
                    "highpass=f=175:poles=2,"
                    "equalizer=f=360:t=q:w=2.5:g=7.5,"      # Hollow rubber mask cavity
                    "equalizer=f=740:t=q:w=2.6:g=4.0,"      # Filter canister nasal boxiness
                    "equalizer=f=1300:t=q:w=1.4:g=-6.0,"    # Muffled behind rubber wall
                    "equalizer=f=1820:t=q:w=2.0:g=2.0,"     # Preserve Chinese consonant intelligibility
                    "lowpass=f=1680:poles=2,"               # Mask + 2.5m distance high-freq absorption
                    "aecho=0.86:0.78:4.8|10.5:0.34|0.18,"   # Tight mask-cup boxiness first
                    "acompressor=threshold=-22dB:ratio=4.5:attack=6:release=70:makeup=4dB,"
                    "asoftclip=type=tanh:threshold=0.72"
                ),
                "-ar", str(SR), "-ac", "1", str(mask_dry),
            ])
            # Step 2: Parallel dark wet mine-shaft reflection tail (no slapback echo, smooth dark rock space!)
            run_ffmpeg([
                "-i", str(mask_dry),
                "-filter_complex", (
                    "[0:a]apad=pad_dur=0.45,asplit=2[direct][rev_in];"
                    "[rev_in]highpass=f=220,lowpass=f=1150:poles=2,"
                    "aecho=0.75:0.65:21|37|58|89|127|178:0.32|0.26|0.21|0.16|0.11|0.06,"
                    "aecho=0.80:0.60:14|29:0.25|0.16,volume=0.46[wet];"
                    "[direct][wet]amix=inputs=2:duration=first:normalize=0[out]"
                ),
                "-map", "[out]", "-ar", str(SR), "-ac", "1", str(mask_tunnel),
            ])
            # Step 3: Blend subtle subterranean mine air rumble (-33 dB)
            with wave.open(str(mask_tunnel), "rb") as wf:
                dur = wf.getnframes() / float(SR)
            run_ffmpeg([
                "-i", str(mask_tunnel),
                "-f", "lavfi", "-i", f"anoisesrc=color=brown:r={SR}:d={dur + 0.15:.3f}",
                "-filter_complex", (
                    "[1:a]lowpass=f=200:poles=2,equalizer=f=68:t=q:w=1.4:g=4,volume=0.048[amb];"
                    "[0:a][amb]amix=inputs=2:duration=first:normalize=0,"
                    "loudnorm=I=-16:TP=-1.5:LRA=11[out]"
                ),
                "-map", "[out]", "-ar", str(SR), "-ac", "1", str(final_wav),
            ])

        elif preset == "radio_mask":
            # Style C: Rubber mask + 1998 explosion-proof mine walkie-talkie + real PTT squelch clicks
            radio_body = tdir / "02_radio_body.wav"
            ptt_start = tdir / "03_ptt_start.wav"
            ptt_end = tdir / "04_ptt_end.wav"
            synthesize_ptt_clicks(ptt_start, ptt_end)

            run_ffmpeg([
                "-i", str(vc_wav),
                "-af", (
                    "highpass=f=410:poles=2,"               # Narrowband 1998 radio bass cut
                    "equalizer=f=480:t=q:w=2.4:g=4.5,"      # Rubber mask lower-mid boxiness
                    "equalizer=f=1220:t=q:w=1.4:g=6.0,"     # Walkie-talkie harsh midrange peak
                    "lowpass=f=2300:poles=2,"               # Radio + mask bandwidth ceiling
                    "acompressor=threshold=-24dB:ratio=7:attack=3:release=50:makeup=7dB,"
                    "asoftclip=type=tanh:threshold=0.46,"   # Overdriven mine-radio capsule breakup
                    "aecho=0.80:0.74:5|34|68:0.25|0.24|0.14"
                ),
                "-ar", str(SR), "-ac", "1", str(radio_body),
            ])
            with wave.open(str(radio_body), "rb") as wf:
                dur = wf.getnframes() / float(SR)

            radio_with_static = tdir / "05_radio_static.wav"
            run_ffmpeg([
                "-i", str(radio_body),
                "-f", "lavfi", "-i", f"anoisesrc=color=pink:r={SR}:d={dur + 0.1:.3f}",
                "-filter_complex", (
                    "[1:a]highpass=f=550:poles=2,lowpass=f=2600:poles=2,volume=0.038[st];"
                    "[0:a][st]amix=inputs=2:duration=first:normalize=0[out]"
                ),
                "-map", "[out]", "-ar", str(SR), "-ac", "1", str(radio_with_static),
            ])

            run_ffmpeg([
                "-i", str(ptt_start),
                "-i", str(radio_with_static),
                "-i", str(ptt_end),
                "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=10[out]",
                "-map", "[out]", "-ar", str(SR), "-ac", "1", str(final_wav),
            ])

        else:
            raise ValueError(f"Unknown preset: {preset}")

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        if dst_path.suffix.lower() == ".mp3":
            run_ffmpeg(["-i", str(final_wav), "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(dst_path)])
        else:
            shutil.copy2(final_wav, dst_path)


async def synth_edge_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    import edge_tts

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            await comm.save(str(out_mp3))
            return
        except Exception:
            if attempt == 2:
                raise
            await asyncio.sleep(0.8 * (attempt + 1))


async def build_all_demos() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[EP02 Mask Demos] Output folder: {DEMO_DIR}")

    with tempfile.TemporaryDirectory(prefix="ep02_tts_") as td:
        tdir = Path(td)

        # 1) Generate clean base lines using Edge-TTS
        laozhou_main = tdir / "laozhou_main.mp3"
        pov_main = tdir / "pov_main.mp3"

        # Individual scene clips for the mini-scene mix
        s_lz_1 = tdir / "lz_1.mp3"
        s_lz_2 = tdir / "lz_2.mp3"
        s_lz_3 = tdir / "lz_3.mp3"
        s_pov_1 = tdir / "pov_1.mp3"
        s_pov_2 = tdir / "pov_2.mp3"

        await asyncio.gather(
            synth_edge_tts(
                "这块紫色的石头挖不动，上炮！……等等，这啥玩意儿？别动，上面全是眼睛……",
                "zh-CN-YunjianNeural", "+6%", "-4Hz", laozhou_main,
            ),
            synth_edge_tts(
                "老周别往前照！那不是矿道……它在动！快跑！！",
                "zh-CN-YunxiNeural", "+14%", "-2Hz", pov_main,
            ),
            synth_edge_tts("挖不动，上炮！", "zh-CN-YunjianNeural", "+8%", "-5Hz", s_lz_1),
            synth_edge_tts("等等……这啥玩意儿？", "zh-CN-YunjianNeural", "-4%", "-5Hz", s_lz_2),
            synth_edge_tts("别动。那是眼睛……", "zh-CN-YunjianNeural", "-6%", "-6Hz", s_lz_3),
            synth_edge_tts("全是眼睛！它在动！！", "zh-CN-YunxiNeural", "+18%", "+2Hz", s_pov_1),
            synth_edge_tts("快跑！炸断了——不对！", "zh-CN-YunxiNeural", "+22%", "+3Hz", s_pov_2),
        )

        # 2) Build the 6 clear progression demos (clean ASCII filenames for Mac/Win/IDE compatibility)
        out_01 = DEMO_DIR / "01_raw_dry.mp3"
        out_02 = DEMO_DIR / "02_voice_changed_miner.mp3"
        out_03 = DEMO_DIR / "03_mask_A_pov_closeup.mp3"
        out_04 = DEMO_DIR / "04_mask_B_tunnel_laozhou.mp3"
        out_05 = DEMO_DIR / "05_mask_C_radio_1998.mp3"
        out_06 = DEMO_DIR / "06_ep02_mini_scene_mix.mp3"
        out_00 = DEMO_DIR / "00_all_in_one_compare.mp3"

        apply_preset(laozhou_main, out_01, preset="voice_only", pitch_ratio=1.0, grit=0.0)
        apply_preset(laozhou_main, out_02, preset="voice_only", pitch_ratio=0.86, grit=0.28)
        apply_preset(pov_main,     out_03, preset="pov_mask",   pitch_ratio=0.91, grit=0.22)
        apply_preset(laozhou_main, out_04, preset="tunnel_mask", pitch_ratio=0.86, grit=0.28)
        apply_preset(laozhou_main, out_05, preset="radio_mask", pitch_ratio=0.86, grit=0.28)

        # 3) Build 06: Realistic EP02 Mini-Scene (Lao Zhou tunnel_mask + Protagonist pov_mask + muffled inhale + dark mine ambience)
        c_lz1 = tdir / "c_lz1.wav"
        c_lz2 = tdir / "c_lz2.wav"
        c_lz3 = tdir / "c_lz3.wav"
        c_pov1 = tdir / "c_pov1.wav"
        c_pov2 = tdir / "c_pov2.wav"
        c_inhale = tdir / "c_inhale.wav"

        apply_preset(s_lz_1, c_lz1, preset="tunnel_mask", pitch_ratio=0.86, grit=0.28)
        apply_preset(s_lz_2, c_lz2, preset="tunnel_mask", pitch_ratio=0.86, grit=0.28)
        apply_preset(s_lz_3, c_lz3, preset="radio_mask",  pitch_ratio=0.86, grit=0.28)
        apply_preset(s_pov_1, c_pov1, preset="pov_mask",  pitch_ratio=0.91, grit=0.24)
        apply_preset(s_pov_2, c_pov2, preset="pov_mask",  pitch_ratio=0.90, grit=0.28)
        synthesize_mask_breath(c_inhale, dur=0.38, inhale=True, seed=99)

        total_dur = 13.5
        run_ffmpeg([
            "-f", "lavfi", "-i", f"anoisesrc=color=brown:r={SR}:d={total_dur:.2f}",
            "-i", str(c_lz1),
            "-i", str(c_lz2),
            "-i", str(c_lz3),
            "-i", str(c_inhale),
            "-i", str(c_pov1),
            "-i", str(c_pov2),
            "-filter_complex", (
                "[0:a]lowpass=f=190:poles=2,equalizer=f=62:t=q:w=1.5:g=5,volume=0.08,"
                "afade=t=in:d=0.4,afade=t=out:st=12.6:d=0.9[bg];"
                "[1:a]adelay=400|400,volume=0.95[a1];"
                "[2:a]adelay=2500|2500,volume=0.92[a2];"
                "[3:a]adelay=5000|5000,volume=0.90[a3];"
                "[4:a]adelay=7350|7350,volume=0.85[a4];"
                "[5:a]adelay=7750|7750,volume=1.05[a5];"
                "[6:a]adelay=10200|10200,volume=1.08[a6];"
                "[bg][a1][a2][a3][a4][a5][a6]amix=inputs=7:duration=first:normalize=0,"
                "loudnorm=I=-15:TP=-1.5:LRA=11[out]"
            ),
            "-map", "[out]", "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(out_06),
        ])

        # 4) Build 00: Single all-in-one comparison reel with brief Chinese section labels
        labels = [
            ("lbl_1", "第一条，原始干声，未变音。", out_01),
            ("lbl_2", "第二条，仅变音，粗犷烟嗓老矿工。", out_02),
            ("lbl_3", "第三条，面具样式A，贴脸防毒面具内录。", out_03),
            ("lbl_4", "第四条，面具样式B，隔面具加矿道回声。", out_04),
            ("lbl_5", "第五条，面具样式C，面具加1998对讲机。", out_05),
            ("lbl_6", "第六条，EP02双人矿井面具对话小剧场。", out_06),
        ]
        lbl_mp3s = [tdir / f"{k}.mp3" for k, _, _ in labels]
        await asyncio.gather(*[
            synth_edge_tts(txt, "zh-CN-XiaoxiaoNeural", "+10%", "+0Hz", p)
            for (_, txt, _), p in zip(labels, lbl_mp3s)
        ])
        sil_short = tdir / "sil_04.wav"
        sil_gap = tdir / "sil_09.wav"
        run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.45", str(sil_short)])
        run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.95", str(sil_gap)])

        concat_inputs = []
        filter_parts = []
        idx = 0
        for lbl_p, (_, _, demo_p) in zip(lbl_mp3s, labels):
            concat_inputs += ["-i", str(lbl_p), "-i", str(sil_short), "-i", str(demo_p), "-i", str(sil_gap)]
            filter_parts.append(f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,loudnorm=I=-18:TP=-1.5[s{idx}];")
            filter_parts.append(f"[{idx+1}:a]aformat=sample_rates=44100:channel_layouts=stereo[s{idx+1}];")
            filter_parts.append(f"[{idx+2}:a]aformat=sample_rates=44100:channel_layouts=stereo[s{idx+2}];")
            filter_parts.append(f"[{idx+3}:a]aformat=sample_rates=44100:channel_layouts=stereo[s{idx+3}];")
            idx += 4
        streams = "".join(f"[s{i}]" for i in range(idx))
        fc = "".join(filter_parts) + f"{streams}concat=n={idx}:v=0:a=1[out]"
        run_ffmpeg(concat_inputs + ["-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(out_00)])

        for p in [out_00, out_01, out_02, out_03, out_04, out_05, out_06]:
            sz = p.stat().st_size / 1024.0
            print(f"  OK  {p.name} ({sz:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="EP02 1998 Gas Mask & Mine Radio Voice FX")
    parser.add_argument("--build-demos", action="store_true", help="Generate all 6 comparison demos")
    parser.add_argument("--in", dest="inp", type=Path, help="Input dry audio (.wav/.mp3/.m4a)")
    parser.add_argument("--out", dest="out", type=Path, help="Output audio (.wav/.mp3)")
    parser.add_argument(
        "--preset",
        choices=["voice_only", "pov_mask", "tunnel_mask", "radio_mask"],
        default="pov_mask",
        help="Acoustic preset",
    )
    parser.add_argument(
        "--pitch-ratio",
        type=float,
        default=1.0,
        help="Formant+pitch shift ratio (1.0=unchanged, 0.86=older deeper miner, 0.91=rougher young male)",
    )
    parser.add_argument("--grit", type=float, default=0.0, help="Subtle throat gravel drive (0.0 - 0.4)")
    args = parser.parse_args()

    if args.build_demos:
        asyncio.run(build_all_demos())
        return

    if not args.inp or not args.out:
        parser.error("Provide --in and --out, or pass --build-demos")

    apply_preset(args.inp, args.out, preset=args.preset, pitch_ratio=args.pitch_ratio, grit=args.grit)
    print(f"[DONE] {args.out}")


if __name__ == "__main__":
    main()
