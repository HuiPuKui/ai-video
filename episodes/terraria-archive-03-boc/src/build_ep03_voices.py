#!/usr/bin/env python3
"""
EP03 AI Chinese Dialogue Synthesizer (Edge-TTS + Authentic 1998 Gas Mask & Radio FX)
Generates all 8 frame-timed EP03 dialogue clips (`audio/voice_clips/*.wav`, 48kHz stereo)
plus `audio/voice_clips/ep03_voice_manifest.json` so `build_ep03_sfx.py` and
`build_master_all_shots.py` automatically embed & pack them on VSE Channel 5 (`EP03_VOICE_*`).

Run with system Python (has `edge_tts` + `imageio_ffmpeg`):
  python episodes/terraria-archive-03-boc/src/build_ep03_voices.py
"""

import asyncio
import json
import subprocess
import sys
import tempfile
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
    {
        "id": "L01_s01_laozhao",
        "shot": "S01",
        "frame": 18,
        "speaker": "老陈",
        "text": "老赵！怎么了？！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+22%",
        "pitch": "+2Hz",
        "preset": "voice_only",   # First 3.5s: light clarity processing so every syllable cuts through on mobile!
        "pitch_ratio": 0.92,
        "grit": 0.22,
        "volume": 1.35,
    },
    {
        "id": "L02_s01_heart3",
        "shot": "S01",
        "frame": 78,
        "speaker": "老陈",
        "text": "人没了……第三颗碎了！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+12%",
        "pitch": "-2Hz",
        "preset": "voice_only",
        "pitch_ratio": 0.90,
        "grit": 0.20,
        "volume": 1.32,
    },
    {
        "id": "L03_s02_retreat",
        "shot": "S02",
        "frame": 24,
        "speaker": "老陈",
        "text": "太多了！撤进电梯！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+22%",
        "pitch": "+1Hz",
        "preset": "tunnel_mask",
        "pitch_ratio": 0.90,
        "grit": 0.26,
        "volume": 1.38,
    },
    {
        "id": "L04_s02_grenade_gate",
        "shot": "S02",
        "frame": 236,
        "speaker": "老陈",
        "text": "手雷！快进笼关门，趴下！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+26%",
        "pitch": "+3Hz",
        "preset": "tunnel_mask",
        "pitch_ratio": 0.90,
        "grit": 0.28,
        "volume": 1.42,
    },
    {
        "id": "L05_s03_ascend",
        "shot": "S03",
        "frame": 106,
        "speaker": "老陈",
        "text": "快拉闸！全速升井！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+24%",
        "pitch": "+2Hz",
        "preset": "tunnel_mask",
        "pitch_ratio": 0.90,
        "grit": 0.28,
        "volume": 1.42,
    },
    {
        "id": "L06_s04_four",
        "shot": "S04",
        "frame": 36,
        "speaker": "老陈",
        "text": "四个？！全是脑子！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+18%",
        "pitch": "+4Hz",
        "preset": "tunnel_mask",
        "pitch_ratio": 0.92,
        "grit": 0.28,
        "volume": 1.40,
    },
    {
        "id": "L07_s04_onfire",
        "shot": "S04",
        "frame": 192,
        "speaker": "老陈",
        "text": "只有它着火了！那是真的！",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+22%",
        "pitch": "+3Hz",
        "preset": "tunnel_mask",
        "pitch_ratio": 0.91,
        "grit": 0.28,
        "volume": 1.42,
    },
    {
        "id": "L08_s05_dispatch",
        "shot": "S05",
        "frame": 158,
        "speaker": "地面调度",
        "text": "信号恢复，已出异常区——安全了。",
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": "-4%",
        "pitch": "-2Hz",
        "preset": "radio_mask",   # Cold clinical 1998 surface radio dispatch with real PTT click!
        "pitch_ratio": 0.98,
        "grit": 0.14,
        "volume": 1.28,
    },
]


async def synth_one(item: dict) -> dict:
    out_wav = VOICE_DIR / f"{item['id']}.wav"
    with tempfile.TemporaryDirectory(prefix=f"ep03_v_{item['id']}_") as td:
        tdir = Path(td)
        raw_mp3 = tdir / f"{item['id']}_raw.mp3"
        fx_wav = tdir / f"{item['id']}_fx.wav"
        await gmf.synth_edge_tts(item["text"], item["voice"], item["rate"], item["pitch"], raw_mp3)
        gmf.apply_preset(
            raw_mp3,
            fx_wav,
            preset=item["preset"],
            pitch_ratio=float(item["pitch_ratio"]),
            grit=float(item["grit"]),
        )
        # Convert cleanly to 48kHz stereo PCM normalized to crisp speech loudness
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error", "-i", str(fx_wav),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=8,alimiter=limit=0.95",
                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
            ],
            check=True,
        )
    print(f"  [VOICE OK] {item['shot']} F{item['frame']:3d} [{item['speaker']}] {item['text']} -> {out_wav.name}", flush=True)
    rec = dict(item)
    rec["wav"] = out_wav.name
    return rec


async def main_async():
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Synthesizing EP03 AI Dialogue Lines (Edge-TTS + 1998 Gas Mask / Radio FX) ===")
    results = await asyncio.gather(*(synth_one(it) for it in VOICE_LINES))
    with open(MANIFEST_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"=== [SAVED VOICE MANIFEST] {MANIFEST_JSON} ({len(results)} clips) ===")


if __name__ == "__main__":
    asyncio.run(main_async())
