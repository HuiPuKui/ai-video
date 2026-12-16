#!/usr/bin/env python3
"""
EP03 V8 AI Chinese Dialogue Synthesizer (7 High-Emotion Instinctual Lines + 1998 Walkie-Talkie FX)
Zero narration/description — only raw survival shouts, panic fragments, and cold surface dispatch irony.
Includes pre-radio vocal adrenaline/shouting shaping (presence boost + soft vocal overdrive + fast
compression) so yelled lines sound genuinely urgent through the 1998 walkie-talkie (`radio_mask`).

Run with uv:
  uv run --with edge-tts python3 episodes/terraria-archive-03-boc/src/build_ep03_voices.py
"""

import asyncio
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
EP02_SRC = EP_DIR.parent / "terraria-archive-02-eow" / "src"
VOICE_DIR = EP_DIR / "audio" / "voice_clips"
MANIFEST_JSON = VOICE_DIR / "ep03_voice_manifest.json"
SR = 48000

sys.path.insert(0, str(EP02_SRC))
import gas_mask_voice_fx as gmf

FFMPEG = gmf.FFMPEG_BIN

VOICE_LINES = [
    # 1. S01 (Shot F42..186 -> Master F1..145, offset -41)
    # Urgent desperate shout calling missing teammate; then DEAD SILENCE for helmet + Boss reveal + Yellow Card!
    {
        "id": "L01_s01_laozhao",
        "shot": "S01",
        "frame": 44,          # Master F3 (0.10s)
        "speaker": "老陈",
        "text": "老赵！老赵！！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+28%",
        "pitch": "+7Hz",
        "emotion": "shout",
        "preset": "radio_mask",
        "pitch_ratio": 0.94,
        "grit": 0.28,
        "volume": 1.42,
    },
    # 2. S02 (Shot F1..375 -> Master F146..520, offset +145)
    # Barking survival retreat order over Creeper swarm
    {
        "id": "L02_s02_retreat",
        "shot": "S02",
        "frame": 28,          # Master F173 (5.77s)
        "speaker": "老陈",
        "text": "退！退进电梯！！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+32%",
        "pitch": "+8Hz",
        "emotion": "shout",
        "preset": "radio_mask",
        "pitch_ratio": 0.93,
        "grit": 0.30,
        "volume": 1.45,
    },
    # 3. S02 — Raw 4-word scream synced right to grenade throw & gate slam
    {
        "id": "L03_s02_duck",
        "shot": "S02",
        "frame": 228,         # Master F373 (12.43s)
        "speaker": "老陈",
        "text": "关门！趴下！！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+34%",
        "pitch": "+9Hz",
        "emotion": "shout",
        "preset": "radio_mask",
        "pitch_ratio": 0.93,
        "grit": 0.32,
        "volume": 1.48,
    },
    # 4. S03 (Shot F1..136 -> Master F521..656, offset +520)
    # Silent shock during Brain split -> frantic shout right as [!] TARGET LOST flashes, 1.0s before lever slam!
    {
        "id": "L04_s03_lever",
        "shot": "S03",
        "frame": 65,          # Master F585 (19.50s)
        "speaker": "老陈",
        "text": "拉闸！快拉闸！！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+34%",
        "pitch": "+10Hz",
        "emotion": "shout",
        "preset": "radio_mask",
        "pitch_ratio": 0.93,
        "grit": 0.32,
        "volume": 1.48,
    },
    # 5. S04 (Shot F1..465 -> Master F657..1121, offset +656)
    # Panicked question as 4 Brains surround the shaft cage
    {
        "id": "L05_s04_which_real",
        "shot": "S04",
        "frame": 40,          # Master F696 (23.20s)
        "speaker": "主角",
        "text": "哪边是真的？！",
        "voice": "zh-CN-YunxiNeural",
        "rate": "+30%",
        "pitch": "+8Hz",
        "emotion": "panic",
        "preset": "radio_mask",
        "pitch_ratio": 0.99,
        "grit": 0.24,
        "volume": 1.44,
    },
    # 6. S04 — Combat callout the instant flare catches fire on the Real Brain
    {
        "id": "L06_s04_shoot_fire",
        "shot": "S04",
        "frame": 190,         # Master F846 (28.20s)
        "speaker": "老陈",
        "text": "打着火的！打那个！！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+32%",
        "pitch": "+9Hz",
        "emotion": "shout",
        "preset": "radio_mask",
        "pitch_ratio": 0.93,
        "grit": 0.30,
        "volume": 1.48,
    },
    # 7. S05 (Shot F114..450 -> Master F1122..1458, offset +1008; Lao Chen unconscious = 0 lines!)
    # Ice-cold, calm surface dispatch irony -> followed by DEAD SILENCE as crimson samples writhe & breach!
    {
        "id": "L07_s05_dispatch_safe",
        "shot": "S05",
        "frame": 168,         # Master F1176 (39.20s)
        "speaker": "地面调度",
        "text": "信号恢复，已出异常区，安全了。",
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": "-6%",
        "pitch": "-3Hz",
        "emotion": "calm",
        "preset": "radio_mask",
        "pitch_ratio": 0.98,
        "grit": 0.10,
        "volume": 1.32,
    },
]


def wav_duration_sec(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def shape_emotion(src_mp3: Path, dst_wav: Path, emotion: str) -> None:
    """Apply pre-radio vocal intensity shaping so shouts sound high-SPL & urgent, not flat TTS."""
    if emotion == "shout":
        # High-SPL adrenaline shout: trim sub-lows, boost 2.2kHz chest/throat bite, soft overdrive + punchy comp
        af = (
            "highpass=f=140,"
            "equalizer=f=2200:t=q:w=1.3:g=5.0,"
            "equalizer=f=3600:t=q:w=1.5:g=3.0,"
            "acompressor=threshold=-20dB:ratio=5.5:attack=4:release=45:makeup=5,"
            "volume=1.35,asoftclip=type=atan:threshold=0.55"
        )
    elif emotion == "panic":
        # Breathless urgent panic: tight mid-high lift, fast transient snap
        af = (
            "highpass=f=150,"
            "equalizer=f=2600:t=q:w=1.4:g=4.2,"
            "acompressor=threshold=-18dB:ratio=4.5:attack=4:release=40:makeup=4,"
            "volume=1.20,asoftclip=type=atan:threshold=0.65"
        )
    else:
        # Cold clinical dispatch: flat, detached, clean
        af = "highpass=f=100,acompressor=threshold=-16dB:ratio=2.5:attack=10:release=80:makeup=2"

    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", str(src_mp3), "-af", af, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)],
        check=True,
    )


async def synth_one(item: dict) -> dict:
    out_wav = VOICE_DIR / f"{item['id']}.wav"
    with tempfile.TemporaryDirectory(prefix=f"ep03_v_{item['id']}_") as td:
        tdir = Path(td)
        raw_mp3 = tdir / f"{item['id']}_raw.mp3"
        shaped_wav = tdir / f"{item['id']}_shaped.wav"
        fx_wav = tdir / f"{item['id']}_fx.wav"
        await gmf.synth_edge_tts(item["text"], item["voice"], item["rate"], item["pitch"], raw_mp3)
        shape_emotion(raw_mp3, shaped_wav, item.get("emotion", "calm"))
        gmf.apply_preset(
            shaped_wav,
            fx_wav,
            preset=item["preset"],
            pitch_ratio=float(item["pitch_ratio"]),
            grit=float(item["grit"]),
        )
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error", "-i", str(fx_wav),
                "-af", "loudnorm=I=-13.5:TP=-1.2:LRA=7,alimiter=limit=0.96",
                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
            ],
            check=True,
        )
    dur = wav_duration_sec(out_wav)
    print(f"  [VOICE OK] {item['shot']} F{item['frame']:3d} ({dur:.2f}s) [{item['speaker']}/{item['emotion']}] {item['text']} -> {out_wav.name}", flush=True)
    rec = dict(item)
    rec["wav"] = out_wav.name
    rec["duration_sec"] = round(dur, 3)
    return rec


async def main_async():
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    valid_names = {f"{it['id']}.wav" for it in VOICE_LINES}
    for old_wav in VOICE_DIR.glob("L*.wav"):
        if old_wav.name not in valid_names:
            old_wav.unlink()
    print("=== Synthesizing EP03 V8 High-Emotion Walkie-Talkie Lines (7 Instinctual Lines) ===")
    results = await asyncio.gather(*(synth_one(it) for it in VOICE_LINES))
    with open(MANIFEST_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"=== [SAVED VOICE MANIFEST] {MANIFEST_JSON} ({len(results)} clips) ===")


if __name__ == "__main__":
    asyncio.run(main_async())
