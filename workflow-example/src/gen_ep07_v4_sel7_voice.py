#!/usr/bin/env python3
"""Generate User-Selected 7 Golden Story-Beat Voiceover Lines (`+12%..+18%` natural unhurried speed!) for EP07 V4 (35.60s)!
User's exact 7-line selection (`1, 3, 6, 9, 10, 12, 14`):
1. `0.03s`  S01  戴上竹蜻蜓第一秒，头发先飞了！
2. `4.10s`  S02b 没事，焊死铁头盔，再飞！
3. `11.83s` S04a 加层反转桨，稳了吧？
4. `19.47s` S06a 五千毫安电池，零点七一秒直接榨干！
5. `21.63s` S06b 直插市电，全城按圈跳闸！
6. `25.07s` S07  真正合法版，得装四米巨翼，背四十公斤动力包！
7. `31.10s` S09a 大雄的钛合金铁头，才是黑科技！
"""
import asyncio
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path
import edge_tts

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
sys.path.insert(0, str(SRC))
import render_ep07_v4_master_preview as m

TTS_DIR = ROOT / 'audio' / 'tts_v4_sel7'
TTS_DIR.mkdir(parents=True, exist_ok=True)
SR = 48000
SEM = asyncio.Semaphore(3)

SEL7_LINES = [
    ('s01_hook',   2,   1.92, 'zh-CN-YunxiNeural', '+14%', '+3Hz', '戴上竹蜻蜓第一秒，头发先飞了！'),
    ('s02_helmet', 124, 1.65, 'zh-CN-YunxiNeural', '+16%', '+1Hz', '没事，焊死铁头盔，再飞！'),
    ('s04_dual',   356, 1.32, 'zh-CN-YunxiNeural', '+16%', '+2Hz', '加层反转桨，稳了吧？'),
    ('s06_batt',   585, 2.08, 'zh-CN-YunxiNeural', '+16%', '+3Hz', '五千毫安电池，零点七一秒直接榨干！'),
    ('s06_plug',   650, 1.65, 'zh-CN-YunxiNeural', '+16%', '+4Hz', '直插市电，全城按圈跳闸！'),
    ('s07_legal',  753, 2.88, 'zh-CN-YunxiNeural', '+16%', '+2Hz', '真正合法版，得装四米巨翼，背四十公斤动力包！'),
    ('s09_ti',     934, 2.00, 'zh-CN-YunxiNeural', '+12%', '-2Hz', '大雄的钛合金铁头，才是黑科技！'),
]


async def synth_one(cid, voice, rate, pitch, text):
    mp3 = TTS_DIR / f'{cid}.mp3'
    async with SEM:
        for attempt in range(3):
            try:
                comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
                await comm.save(str(mp3))
                return mp3
            except Exception:
                if attempt == 2:
                    raise
                await asyncio.sleep(0.8 * (attempt + 1))
    return mp3


def process_clip(cid, mp3_path, max_dur_s):
    raw_wav = TTS_DIR / f'{cid}_raw.wav'
    out_wav = TTS_DIR / f'{cid}.wav'
    subprocess.run([
        'ffmpeg', '-y', '-v', 'error', '-i', str(mp3_path),
        '-af', 'silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,areverse',
        '-ar', str(SR), '-ac', '1', str(raw_wav),
    ], check=True)
    with wave.open(str(raw_wav), 'rb') as wf:
        dur = wf.getnframes() / float(SR)
    if dur > max_dur_s:
        speed = min(1.30, dur / max_dur_s * 1.02)
        subprocess.run([
            'ffmpeg', '-y', '-v', 'error', '-i', str(raw_wav),
            '-af', f'atempo={speed:.3f}', '-ar', str(SR), '-ac', '1', str(out_wav),
        ], check=True)
    else:
        raw_wav.replace(out_wav)
    raw_wav.unlink(missing_ok=True)
    with wave.open(str(out_wav), 'rb') as wf:
        final_dur = wf.getnframes() / float(SR)
    return out_wav, final_dur


async def main():
    tasks = [synth_one(cid, voice, rate, pitch, text) for (cid, _, _, voice, rate, pitch, text) in SEL7_LINES]
    mp3s = await asyncio.gather(*tasks)
    meta = []
    for (cid, f0, max_d, voice, _, _, text), mp3 in zip(SEL7_LINES, mp3s):
        wav_p, fd = process_clip(cid, mp3, max_d)
        meta.append({'id': cid, 'frame': f0, 'dur': round(fd, 3), 'max_dur': max_d, 'voice': voice, 'wav': str(wav_p), 'text': text})
        print(f'[{cid:10s}] f={f0:4d} ({(f0-1)/30:5.2f}s) dur={fd:.2f}s / {max_d:.2f}s | {text}')
    manifest_p = TTS_DIR / 'manifest.json'
    manifest_p.write_text(json.dumps(meta, ensure_ascii=False, indent=2))

    m.TTS_MANIFEST = manifest_p
    m.AUDIO_VOICE_RAW = ROOT / 'audio' / 'ep07_v4_sel7_raw.wav'
    m.AUDIO_VOICE = ROOT / 'audio' / 'ep07_v4_sel7_lufs14.wav'
    m.build_v4_audio_both()

    out_sel7 = ROOT / 'output' / 'ep07_V4_35s_SELECTED7_VOICE.mp4'
    subprocess.run([
        'ffmpeg', '-y', '-v', 'warning',
        '-framerate', '30', '-i', str(m.RAW_DIR / 'f_%04d.png'),
        '-framerate', '30', '-i', str(m.OV_DIR / 'ov_%04d.png'),
        '-i', str(m.AUDIO_VOICE),
        '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]',
        '-map', '[v]', '-map', '2:a',
        '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20',
        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
        str(out_sel7),
    ], check=True)
    shutil.copy2(out_sel7, m.OUT_MAIN)
    print(f'[SELECTED 7-LINE VOICE V4 READY!] {out_sel7}')


if __name__ == '__main__':
    asyncio.run(main())
