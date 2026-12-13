#!/usr/bin/env python3
"""
EP02 Interactive MP3 Waveform Region Editor & AI Voice Studio (@ http://127.0.0.1:8765)
Zero external dependencies (pure Python ThreadingHTTPServer + FFmpeg + Web Audio API).

Features:
  - Tab 1 (Default): DAW-style MP3 Waveform Drag-Region Editor
      * HiDPI interactive peak waveform of `EP02_preview_master_mix.mp3` (or ANY loaded/selected clip or local MP3!)
      * Left-drag directly on the waveform to create/select ANY time interval `[t0, t1]`
      * Drag left/right resize handles on any interval; click to select; double-click to seek video & playhead
      * Per-region real-time Speed (0.40x..2.50x), Volume (0%..300%), Pitch (-6..+6 semitones), Mute, Delete
      * Live waveform amplitude scaling & instant 0ms Web Audio audition (single region OR full track with all edits!)
      * Zoom 1x..10x + horizontal scroll + Scene markers (`冷开场`, `S01`..`S07`) + Synced embedded `<video>` preview
      * Two timing modes: Lock-Sync (keeps video aligned) vs Free-Stretch (changes total MP3 duration)
      * One-click FFmpeg Export edited MP3 (auto-download) AND 1-second lossless-video MP4 remux!
  - Tab 2: 9-Line AI Dialogue Voice/Text/Mask-FX Studio (re-synth any line & refresh master MP3!)
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
AUDIO_DIR = EP_DIR / "audio"
STUDIO_CLIPS_DIR = AUDIO_DIR / "studio_clips"
MASTER_WAV = AUDIO_DIR / "EP02_preview_master_mix.wav"
MASTER_MP3 = AUDIO_DIR / "EP02_preview_master_mix.mp3"
EDITED_MP3 = AUDIO_DIR / "EP02_edited_mix.mp3"
REGIONS_JSON = AUDIO_DIR / "ep02_waveform_regions.json"
PREVIEW_MP4 = EP_DIR / "previews" / "EP02_TerrariaArchive02_EoW_preview.mp4"

sys.path.insert(0, str(SRC_DIR))
import build_ep02_preview_audio as audio_mod

PORT = int(os.environ.get("EP02_STUDIO_PORT", "8765"))
FFMPEG = audio_mod.FFMPEG
SR = 48000
BUILD_LOCK = threading.Lock()


def ensure_master_mp3() -> Path:
    if not MASTER_WAV.exists():
        audio_mod.build_all_from_config(audio_mod.load_or_init_config(), rebuild_voices=True)
    if (not MASTER_MP3.exists()) or (MASTER_WAV.stat().st_mtime > MASTER_MP3.stat().st_mtime):
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-i", str(MASTER_WAV), "-ar", str(SR), "-ac", "2", "-b:a", "192k", str(MASTER_MP3)],
            check=True,
        )
    return MASTER_MP3


def build_atempo(speed: float) -> list[str]:
    sp = max(0.35, min(3.0, float(speed)))
    parts = []
    while sp > 2.0:
        parts.append("atempo=2.0")
        sp /= 2.0
    while sp < 0.5:
        parts.append("atempo=0.5")
        sp /= 0.5
    if abs(sp - 1.0) > 1e-3:
        parts.append(f"atempo={sp:.5f}")
    return parts


def render_mp3_with_regions(src_audio: Path, regions: list[dict], keep_sync: bool, out_mp3: Path, out_wav: Path | None = None) -> tuple[float, float]:
    """
    Apply arbitrary non-overlapping dragged time regions `[start, end]` with custom speed, volume, pitch_st, mute
    onto `src_audio` via high-precision FFmpeg filter_complex!
    - If `keep_sync=True`: each modified region preserves its exact slot duration `[start, end]` (pads silence when sped up,
      smoothly trims with 15ms fade when slowed down) so ALL subsequent video frames stay 100% locked in sync!
    - If `keep_sync=False`: free-stretch mode — total MP3 duration stretches/shrinks naturally with each region's speed.
    """
    t0 = time.time()
    # Measure exact duration using ffmpeg
    probe = subprocess.run([FFMPEG, "-i", str(src_audio)], capture_output=True, text=True)
    total_dur = 55.67
    import re
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr)
    if m:
        total_dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

    # Clean, sort, and clamp non-overlapping regions
    clean_regs = []
    for r in sorted(regions, key=lambda x: float(x.get("start", 0.0))):
        a = max(0.0, min(total_dur, float(r.get("start", 0.0))))
        b = max(0.0, min(total_dur, float(r.get("end", 0.0))))
        if b - a < 0.04:
            continue
        if clean_regs and a < clean_regs[-1]["end"]:
            a = clean_regs[-1]["end"]
        if b - a < 0.04:
            continue
        clean_regs.append({
            "start": a, "end": b,
            "speed": max(0.40, min(2.50, float(r.get("speed", 1.0)))),
            "volume": max(0.0, min(3.0, float(r.get("volume", 1.0)))),
            "pitch_st": max(-6.0, min(6.0, float(r.get("pitch_st", 0.0)))),
            "muted": bool(r.get("muted", False)),
        })

    # Partition [0, total_dur] into alternating untouched + modified segments
    segs = []
    cur = 0.0
    for r in clean_regs:
        if r["start"] - cur > 0.01:
            segs.append({"start": cur, "end": r["start"], "mod": False})
        segs.append({**r, "mod": True})
        cur = r["end"]
    if total_dur - cur > 0.01:
        segs.append({"start": cur, "end": total_dur, "mod": False})

    if not segs or not clean_regs:
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(src_audio), "-ar", str(SR), "-ac", "2", "-b:a", "192k", str(out_mp3)], check=True)
        if out_wav:
            subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(out_mp3), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)], check=True)
        return round(time.time() - t0, 2), round(out_mp3.stat().st_size / (1024 * 1024), 2)

    fparts = []
    labels = []
    for idx, s in enumerate(segs):
        lbl = f"s{idx}"
        a, b = s["start"], s["end"]
        slot_dur = b - a
        chain = [f"atrim=start={a:.4f}:end={b:.4f}", "asetpts=PTS-STARTPTS"]
        if s["mod"]:
            if s["muted"] or s["volume"] <= 0.001:
                chain.append("volume=0")
            else:
                pitch_st = s["pitch_st"]
                speed = s["speed"]
                if abs(pitch_st) > 1e-2:
                    pr = 2.0 ** (pitch_st / 12.0)
                    chain.append(f"asetrate={int(round(SR * pr))}")
                    chain.append(f"aresample={SR}")
                    # Compensate tempo for pitch shift while applying requested speed!
                    chain.extend(build_atempo(speed / pr))
                else:
                    chain.extend(build_atempo(speed))
                if abs(s["volume"] - 1.0) > 1e-3:
                    chain.append(f"volume={s['volume']:.4f}")
                # Micro 8ms edge anti-click fades
                fd = min(0.012, slot_dur * 0.15)
                chain.append(f"afade=t=in:st=0:d={fd:.4f}")
            if keep_sync:
                # Pad with silence if faster than slot, or cleanly trim if slower than slot -> zero downstream video drift!
                chain.append(f"apad=whole_dur={slot_dur:.4f}")
                chain.append(f"atrim=0:{slot_dur:.4f}")
                chain.append("asetpts=PTS-STARTPTS")
        fparts.append(f"[0:a]{','.join(chain)}[{lbl}];")
        labels.append(f"[{lbl}]")

    fc = "".join(fparts) + "".join(labels) + f"concat=n={len(labels)}:v=0:a=1,alimiter=limit=0.96[out]"
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", str(src_audio), "-filter_complex", fc, "-map", "[out]", "-ar", str(SR), "-ac", "2", "-b:a", "192k", str(out_mp3)],
        check=True,
    )
    if out_wav:
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-i", str(out_mp3), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
            check=True,
        )
    return round(time.time() - t0, 2), round(out_mp3.stat().st_size / (1024 * 1024), 2)


def remux_video_with_audio(mp4_path: Path, audio_path: Path) -> tuple[float, float]:
    """Ultra-fast (<1s) lossless-video audio replacement on the preview MP4!"""
    t0 = time.time()
    tmp_out = mp4_path.with_suffix(".tmp_remux.mp4")
    subprocess.run(
        [
            FFMPEG, "-y", "-v", "error",
            "-i", str(mp4_path),
            "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(tmp_out),
        ],
        check=True,
    )
    shutil.move(str(tmp_out), str(mp4_path))
    return round(time.time() - t0, 2), round(mp4_path.stat().st_size / (1024 * 1024), 2)


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>EP02 MP3 波形拖拽调音台 — 泰拉瑞亚现实异常档案 #02</title>
<style>
  :root {
    --bg: #0b0d13;
    --panel: #131722;
    --card: #191f2e;
    --border: #2a344d;
    --text: #e9effa;
    --muted: #8c9ab8;
    --accent: #a855f7;
    --cyan: #22d3ee;
    --amber: #f59e0b;
    --green: #22c55e;
    --red: #ef4444;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--text);
    font-family: "Microsoft YaHei", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    line-height: 1.45; user-select: none;
  }
  header {
    position: sticky; top: 0; z-index: 40;
    background: rgba(11,13,19,0.95); backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--border);
    padding: 10px 18px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  }
  .brand { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .brand h1 { margin: 0; font-size: 16px; }
  .tabs { display: flex; gap: 6px; background: #0e121c; padding: 4px; border-radius: 9px; border: 1px solid var(--border); }
  .tab { padding: 6px 13px; border-radius: 6px; font-size: 12px; font-weight: 700; color: var(--muted); cursor: pointer; border: none; background: transparent; }
  .tab.active { background: linear-gradient(135deg, #7c3aed, #a855f7); color: #fff; }
  .status-pill { font-size: 12px; color: #86efac; padding: 5px 11px; border-radius: 999px; background: rgba(34,197,94,0.12); border: 1px solid rgba(34,197,94,0.3); }

  button {
    cursor: pointer; border: 1px solid var(--border); background: #222a3f; color: var(--text);
    padding: 7px 12px; border-radius: 8px; font-size: 12px; font-weight: 600; transition: all .14s;
  }
  button:hover:not(:disabled) { background: #2d3854; border-color: #506490; }
  button:disabled { opacity: 0.48; cursor: not-allowed; }
  .btn-primary { background: linear-gradient(135deg, #7c3aed, #a855f7); border-color: #c084fc; color: #fff; }
  .btn-cyan { background: rgba(34,211,238,0.16); border-color: rgba(34,211,238,0.48); color: #67e8f9; }
  .btn-green { background: rgba(34,197,94,0.16); border-color: rgba(34,197,94,0.48); color: #86efac; }
  .btn-amber { background: rgba(245,158,11,0.16); border-color: rgba(245,158,11,0.48); color: #fcd34d; }
  .btn-danger { background: rgba(239,68,68,0.16); border-color: rgba(239,68,68,0.45); color: #fca5a5; }

  .container { max-width: 1380px; margin: 0 auto; padding: 14px 18px 50px; }
  .hidden { display: none !important; }

  /* WAVEFORM STUDIO LAYOUT */
  .top-row { display: grid; grid-template-columns: 360px 1fr; gap: 14px; margin-bottom: 14px; align-items: stretch; }
  @media (max-width: 980px) { .top-row { grid-template-columns: 1fr; } }

  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px; }
  .panel-hdr { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
  .panel-hdr h2 { margin: 0; font-size: 14px; color: #d3dcf8; }

  video { width: 100%; border-radius: 8px; background: #000; display: block; aspect-ratio: 16/9; }

  .toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
  select, input[type=text] {
    background: #0e121d; color: var(--text); border: 1px solid #303c58; border-radius: 7px;
    padding: 6px 10px; font-size: 12px; outline: none;
  }

  .wave-scroll {
    width: 100%; overflow-x: auto; overflow-y: hidden;
    background: #090c12; border: 1px solid #2b3652; border-radius: 10px; position: relative;
  }
  #waveCanvas { display: block; height: 235px; cursor: crosshair; }

  .inspector {
    margin-top: 12px; background: #161c2c; border: 1px solid #354264; border-radius: 10px; padding: 13px 15px;
    display: grid; grid-template-columns: 1fr 1fr; gap: 10px 24px;
  }
  @media (max-width: 820px) { .inspector { grid-template-columns: 1fr; } }
  .slider-row { display: grid; grid-template-columns: 96px 1fr 64px; align-items: center; gap: 8px; font-size: 12px; margin: 5px 0; }
  .slider-row label { color: var(--muted); }
  .slider-row input[type=range] { width: 100%; accent-color: var(--cyan); cursor: pointer; }
  .slider-row .val { text-align: right; font-family: Consolas, monospace; font-weight: 700; color: #f8fafc; }

  .reg-list { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .reg-chip {
    display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 8px;
    background: #1a2236; border: 1px solid #334264; font-size: 12px; cursor: pointer;
  }
  .reg-chip.active { border-color: var(--cyan); background: rgba(34,211,238,0.14); box-shadow: 0 0 0 1px rgba(34,211,238,0.35); }
  .reg-dot { width: 10px; height: 10px; border-radius: 3px; }
  .hint { font-size: 12px; color: var(--muted); }

  /* TAB 2 AI VOICE CARDS */
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(560px, 1fr)); gap: 12px; }
  @media (max-width: 650px) { .cards { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px;
    border-left: 4px solid var(--cyan); user-select: text;
  }
  .card.lz { border-left-color: var(--amber); }
  .card.muted { opacity: 0.5; }
  .card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
  .spk { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 6px; }
  .spk.lz { background: rgba(245,158,11,0.18); color: #fcd34d; }
  .spk.pov { background: rgba(34,211,238,0.16); color: #67e8f9; }
  .edit-row { display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 7px; margin-bottom: 8px; }
</style>
</head>
<body>

<header>
  <div class="brand">
    <h1>EP02 MP3 波形拖拽调音台</h1>
    <div class="tabs">
      <button id="tabWaveBtn" class="tab active" onclick="switchTab('wave')">📈 MP3 波形区间拖拽</button>
      <button id="tabVoiceBtn" class="tab" onclick="switchTab('voices')">🎙️ 9句 AI 配音文本/音色</button>
    </div>
  </div>
  <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
    <span id="statusPill" class="status-pill">正在加载 MP3 波形…</span>
  </div>
</header>

<div class="container">
  <!-- ===================== TAB 1: MP3 WAVEFORM REGION EDITOR ===================== -->
  <div id="paneWave">
    <div class="top-row">
      <!-- Synced Video Preview -->
      <div class="panel">
        <div class="panel-hdr">
          <h2>同步视频预览</h2>
          <span id="playTimeLbl" style="font-family:Consolas,monospace;color:#67e8f9;font-size:12px;">00.00s / 55.67s</span>
        </div>
        <video id="previewVideo" controls preload="metadata" src="/video/preview.mp4"></video>
        <div class="hint" style="margin-top:8px;">
          👉 在下方<b>MP3 波形图上按住鼠标左键直接拖动</b>，就能拉出任意时间区间，随时调该区间的<b>快慢、音量、音调、静音</b>，拖动区间边缘可微调长度，双击波形可跳播！
        </div>
      </div>

      <!-- Track & Export Actions Panel -->
      <div class="panel" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">
        <div>
          <div class="panel-hdr">
            <h2>音频源 & 全局操作</h2>
            <a id="downloadOrigLink" href="/audio/master.mp3" download="EP02_preview_master_mix.mp3" style="color:#67e8f9;font-size:12px;text-decoration:none;">⬇ 下载当前原 MP3</a>
          </div>
          <div class="toolbar">
            <label style="font-size:12px;color:var(--muted);">当前波形轨道:</label>
            <select id="trackSelect" onchange="loadSelectedTrack()">
              <option value="master">EP02 总混音完整版 (EP02_preview_master_mix.mp3)</option>
              <option value="sfx_bed">纯音效+环境底噪轨 (sfx_bed.wav)</option>
              <option value="dave_s05">S05 戴夫黄卡原版音效 (sfx_dave_yellow_card.wav)</option>
            </select>
            <label style="display:inline-block;">
              <input id="localFileInput" type="file" accept="audio/*" style="display:none;" onchange="loadLocalFile(this)" />
              <button type="button" onclick="document.getElementById('localFileInput').click()">📂 打开本地任意 MP3</button>
            </label>
          </div>
          <div class="toolbar">
            <button class="btn-cyan" onclick="playAllEdited()">▶ 从头试听（实时带所有区间效果）</button>
            <button class="btn-green" onclick="playActiveRegion()">▶ 仅试听选中区间</button>
            <button onclick="stopAudio()">⏹ 停止</button>
            <button class="btn-amber" onclick="presetDialogueRegions()">✨ 一键标出9句台词+黄卡区间</button>
            <button class="btn-danger" onclick="clearAllRegions()">清空全部区间</button>
          </div>
        </div>

        <div style="border-top:1px solid var(--border);padding-top:10px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
          <label style="font-size:12px;display:flex;align-items:center;gap:6px;cursor:pointer;color:#cbd5f5;">
            <input id="keepSyncChk" type="checkbox" checked />
            <b>锁定后续音画同步</b> <span style="color:var(--muted);">(加速补静音/减速截断，保证后续镜头不错位；取消则自由伸缩总时长)</span>
          </label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="exportMp3Btn" class="btn-green" onclick="exportEditedMp3(false)">💾 导出修改后的 MP3</button>
            <button id="applyVideoBtn" class="btn-primary" onclick="exportEditedMp3(true)">🎬 写入视频并秒出 MP4 (~1s)</button>
          </div>
        </div>
      </div>
    </div>

    <!-- MAIN INTERACTIVE WAVEFORM PANEL -->
    <div class="panel">
      <div class="panel-hdr">
        <h2>MP3 音频波形图 <span style="font-weight:400;font-size:12px;color:var(--muted);">（左键拖拉选区 · 拖左右竖条改范围 · 滚轮/滑块缩放 · 空格播放/暂停）</span></h2>
        <div style="display:flex;align-items:center;gap:10px;">
          <span style="font-size:12px;color:var(--muted);">波形缩放:</span>
          <input id="zoomSlider" type="range" min="1" max="10" step="0.25" value="1" style="width:130px;accent-color:#a855f7;" oninput="setZoom(this.value)" />
          <span id="zoomVal" style="font-family:Consolas,monospace;font-size:12px;min-width:34px;">1.0x</span>
        </div>
      </div>

      <div class="wave-scroll" id="waveScroll">
        <canvas id="waveCanvas" height="235"></canvas>
      </div>

      <!-- Region Chips -->
      <div class="reg-list" id="regionList"></div>

      <!-- Active Region Inspector -->
      <div id="regionInspector" class="inspector hidden">
        <div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
            <strong id="inspTitle" style="font-size:14px;color:#67e8f9;">区间 #1</strong>
            <div style="display:flex;gap:6px;">
              <button class="btn-green" style="padding:4px 10px;" onclick="playActiveRegion()">▶ 实时试听此区间</button>
              <button id="inspMuteBtn" style="padding:4px 10px;" onclick="toggleActiveMute()">🔊 未静音</button>
              <button class="btn-danger" style="padding:4px 10px;" onclick="deleteActiveRegion()">🗑 删除区间</button>
            </div>
          </div>
          <div class="slider-row">
            <label style="color:#67e8f9;">区间快慢 Speed</label>
            <input id="regSpeed" type="range" min="0.40" max="2.50" step="0.02" oninput="onRegSlider('speed', this.value)" />
            <span id="regSpeedVal" class="val">1.00x</span>
          </div>
          <div class="slider-row">
            <label style="color:#86efac;">区间声音大小</label>
            <input id="regVol" type="range" min="0.00" max="3.00" step="0.05" oninput="onRegSlider('volume', this.value)" />
            <span id="regVolVal" class="val">100%</span>
          </div>
        </div>

        <div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
            <span id="inspRange" style="font-family:Consolas,monospace;font-size:12px;color:#c4b5fd;">0.00s — 0.00s (0.00s)</span>
            <button style="padding:4px 10px;" onclick="resetActiveRegion()">↺ 重置此区间</button>
          </div>
          <div class="slider-row">
            <label style="color:#fcd34d;">音调高低 Pitch</label>
            <input id="regPitch" type="range" min="-6.0" max="6.0" step="0.5" oninput="onRegSlider('pitch_st', this.value)" />
            <span id="regPitchVal" class="val">0.0st</span>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px;">
            <label style="font-size:12px;color:var(--muted);">开始(秒): <input id="regStartInp" type="number" step="0.05" style="width:76px;background:#0e121d;color:#fff;border:1px solid #334264;border-radius:5px;padding:3px 6px;" onchange="onRegTimeInput()" /></label>
            <label style="font-size:12px;color:var(--muted);">结束(秒): <input id="regEndInp" type="number" step="0.05" style="width:76px;background:#0e121d;color:#fff;border:1px solid #334264;border-radius:5px;padding:3px 6px;" onchange="onRegTimeInput()" /></label>
          </div>
        </div>
      </div>

      <div id="emptyHint" class="hint" style="margin-top:10px;text-align:center;padding:12px;background:#101420;border-radius:8px;border:1px dashed #2e3b5c;">
        💡 还没有选中区间 —— 直接在上方 <b>MP3 波形图</b> 上按住鼠标左键拖动即可框选任意一段调快慢/音量，或点上方 <b>✨ 一键标出9句台词+黄卡区间</b>！
      </div>
    </div>
  </div>

  <!-- ===================== TAB 2: 9 AI DIALOGUE VOICE CARDS ===================== -->
  <div id="paneVoices" class="hidden">
    <div class="panel" style="margin-bottom:12px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
      <span class="hint">修改任意一句 AI 台词、声线、防毒面具预设或单句速度后，点右侧按钮重新合成完整 MP3 并自动刷新波形图与视频。</span>
      <button id="rebuildAllBtn" class="btn-primary" onclick="rebuildAllAiAndRefreshWave()">🎙️ 重新合成 9 句 AI 总混音并刷新波形 (~12s)</button>
    </div>
    <div class="cards" id="voiceCards"></div>
  </div>
</div>

<script>
// ===================== GLOBAL STATE =====================
let CFG = null;
let audioCtx = null;
let decodedBuffer = null;
let currentTrackKey = "master";
let currentLocalFile = null;
let zoom = 1.0;

let regions = [];  // [{id, label, start, end, speed, volume, pitch_st, muted, color}]
let activeId = null;
let nextRegNum = 1;

// Playback state
let activeNodes = [];
let playStartCtxTime = 0;
let playStartAudioSec = 0;
let playDurationSec = 0;
let isPlaying = false;
let playheadSec = 0;
let animFrameId = null;

// Drag interaction state
let dragMode = null; // 'create' | 'resize-l' | 'resize-r' | 'move'
let dragReg = null;
let dragAnchorSec = 0;
let dragOrigStart = 0;
let dragOrigEnd = 0;

const COLORS = ["#22d3ee", "#a855f7", "#f59e0b", "#22c55e", "#f43f5e", "#38bdf8", "#ec4899", "#84cc16"];
const SHOT_MARKERS = [
  [0.0, "冷开场"], [2.2, "S01"], [7.7, "S02"], [13.7, "S03终端"],
  [18.7, "S04现身"], [28.7, "S05黄卡"], [30.1, "S06逃命"], [50.1, "S07封井"]
];
const VOICES = [
  ["zh-CN-YunjianNeural", "云健 · 粗犷厚重男"],
  ["zh-CN-YunxiNeural",   "云希 · 紧张青年男"],
  ["zh-CN-YunyangNeural", "云扬 · 沉稳低音男"],
  ["zh-TW-YunJheNeural",  "云哲 · 自然男声"],
  ["zh-CN-YunxiaNeural",  "云夏 · 偏高音"],
];
const PRESETS = [
  ["tunnel_mask", "矿道防毒面具"],
  ["pov_mask",    "贴脸防毒面具"],
  ["radio_mask",  "1998防爆对讲机"],
  ["voice_only",  "纯变音无面具"],
  ["raw",         "纯AI干声"],
];

const canvas = document.getElementById("waveCanvas");
const ctx = canvas.getContext("2d");
const waveScroll = document.getElementById("waveScroll");
const vid = document.getElementById("previewVideo");

function setStatus(txt, color="#86efac") {
  const el = document.getElementById("statusPill");
  el.textContent = txt;
  el.style.color = color;
}

function switchTab(tab) {
  document.getElementById("paneWave").classList.toggle("hidden", tab !== "wave");
  document.getElementById("paneVoices").classList.toggle("hidden", tab !== "voices");
  document.getElementById("tabWaveBtn").classList.toggle("active", tab === "wave");
  document.getElementById("tabVoiceBtn").classList.toggle("active", tab === "voices");
  if (tab === "wave") drawWaveform();
}

function ensureAudioCtx() {
  if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  if (audioCtx.state === "suspended") audioCtx.resume();
  return audioCtx;
}

// ===================== LOAD & DECODE MP3 INTO WAVEFORM =====================
async function loadTrackUrl(url, label) {
  stopAudio();
  setStatus(`正在解码波形 (${label})…`, "#fcd34d");
  try {
    const ac = ensureAudioCtx();
    const res = await fetch(url + (url.includes("?") ? "&" : "?") + "t=" + Date.now());
    const arr = await res.arrayBuffer();
    decodedBuffer = await ac.decodeAudioData(arr);
    playheadSec = 0;
    updateTimeLbl();
    resizeAndDraw();
    setStatus(`✅ MP3 波形已加载 (${decodedBuffer.duration.toFixed(2)}s) — 直接在波形上拖拽选区！`);
  } catch (e) {
    setStatus("音频解码失败: " + e.message, "#fca5a5");
  }
}

function loadSelectedTrack() {
  currentLocalFile = null;
  currentTrackKey = document.getElementById("trackSelect").value;
  if (currentTrackKey === "master") loadTrackUrl("/audio/master.mp3", "总混音 MP3");
  else if (currentTrackKey === "sfx_bed") loadTrackUrl("/clip/sfx_bed.wav", "纯音效轨");
  else if (currentTrackKey === "dave_s05") loadTrackUrl("/clip/dave_s05.wav", "戴夫黄卡音效");
  else loadTrackUrl(`/clip/${currentTrackKey}.wav`, currentTrackKey);
}

async function loadLocalFile(inp) {
  const file = inp.files && inp.files[0];
  if (!file) return;
  stopAudio();
  currentLocalFile = file;
  setStatus(`正在解码本地文件 ${file.name}…`, "#fcd34d");
  try {
    const ac = ensureAudioCtx();
    const arr = await file.arrayBuffer();
    decodedBuffer = await ac.decodeAudioData(arr);
    regions = [];
    activeId = null;
    playheadSec = 0;
    renderRegionChips();
    updateInspector();
    resizeAndDraw();
    setStatus(`✅ 已载入本地音频 ${file.name} (${decodedBuffer.duration.toFixed(2)}s)`);
  } catch (e) {
    setStatus("本地音频解析失败: " + e.message, "#fca5a5");
  }
}

function setZoom(val) {
  zoom = parseFloat(val);
  document.getElementById("zoomVal").textContent = zoom.toFixed(1) + "x";
  resizeAndDraw();
}

function canvasPixelWidth() {
  const baseW = Math.max(700, waveScroll.clientWidth - 2);
  return Math.round(baseW * zoom);
}

function secToX(sec) {
  if (!decodedBuffer) return 0;
  return (sec / decodedBuffer.duration) * canvasPixelWidth();
}

function xToSec(x) {
  if (!decodedBuffer) return 0;
  return Math.max(0, Math.min(decodedBuffer.duration, (x / canvasPixelWidth()) * decodedBuffer.duration));
}

function resizeAndDraw() {
  const dpr = window.devicePixelRatio || 1;
  const w = canvasPixelWidth();
  const h = 235;
  canvas.style.width = w + "px";
  canvas.style.height = h + "px";
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  drawWaveform();
}

function getRegionAt(sec) {
  for (let i = regions.length - 1; i >= 0; i--) {
    if (sec >= regions[i].start && sec <= regions[i].end) return regions[i];
  }
  return null;
}

function drawWaveform() {
  const w = canvasPixelWidth();
  const h = 235;
  const rulerH = 26;
  const waveTop = rulerH;
  const waveH = h - rulerH;
  const midY = waveTop + waveH * 0.5;

  ctx.clearRect(0, 0, w, h);

  // Background
  ctx.fillStyle = "#090c12";
  ctx.fillRect(0, 0, w, h);

  // Ruler strip
  ctx.fillStyle = "#111625";
  ctx.fillRect(0, 0, w, rulerH);
  ctx.strokeStyle = "#26314a";
  ctx.beginPath(); ctx.moveTo(0, rulerH); ctx.lineTo(w, rulerH); ctx.stroke();

  if (!decodedBuffer) return;
  const dur = decodedBuffer.duration;

  // Time grid & labels
  const secStep = zoom >= 5 ? 0.5 : (zoom >= 2.5 ? 1 : (zoom >= 1.5 ? 2 : 5));
  ctx.font = "11px Consolas, monospace";
  for (let t = 0; t <= dur + 0.001; t += secStep) {
    const x = secToX(t);
    ctx.strokeStyle = "rgba(148,163,184,0.12)";
    ctx.beginPath(); ctx.moveTo(x, rulerH); ctx.lineTo(x, h); ctx.stroke();
    ctx.fillStyle = "#8c9ab8";
    ctx.fillText(t.toFixed(secStep < 1 ? 1 : 0) + "s", x + 3, 16);
  }

  // Shot markers (only on master/sfx_bed tracks)
  if (currentTrackKey === "master" || currentTrackKey === "sfx_bed") {
    for (const [st, lbl] of SHOT_MARKERS) {
      if (st > dur) continue;
      const x = secToX(st);
      ctx.strokeStyle = "rgba(168,85,247,0.35)";
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(x, rulerH); ctx.lineTo(x, h); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "rgba(216,180,254,0.75)";
      ctx.fillText(lbl, x + 3, h - 6);
    }
  }

  // Draw Region Backdrops
  for (const r of regions) {
    const x0 = secToX(r.start);
    const x1 = secToX(r.end);
    const isAct = (r.id === activeId);
    ctx.fillStyle = r.muted ? "rgba(239,68,68,0.16)" : (isAct ? "rgba(34,211,238,0.22)" : "rgba(168,85,247,0.16)");
    ctx.fillRect(x0, waveTop, Math.max(2, x1 - x0), waveH);

    // Region border & resize handles
    ctx.strokeStyle = r.muted ? "#ef4444" : (isAct ? "#22d3ee" : r.color);
    ctx.lineWidth = isAct ? 2 : 1.2;
    ctx.strokeRect(x0 + 0.5, waveTop + 0.5, Math.max(1, x1 - x0 - 1), waveH - 1);
    ctx.lineWidth = 1;

    // Resize edge bars
    ctx.fillStyle = isAct ? "#22d3ee" : r.color;
    ctx.fillRect(x0, waveTop, 4, waveH);
    ctx.fillRect(Math.max(x0, x1 - 4), waveTop, 4, waveH);

    // Tag pill inside top of region
    const badge = `${r.label}  ${r.muted ? "静音" : (r.speed.toFixed(2) + "x · " + Math.round(r.volume * 100) + "%")}`;
    ctx.font = "bold 11px 'Microsoft YaHei', Consolas, sans-serif";
    const tw = ctx.measureText(badge).width + 10;
    if (x1 - x0 > 38) {
      ctx.fillStyle = "rgba(10,13,20,0.84)";
      ctx.fillRect(x0 + 5, waveTop + 5, Math.min(tw, x1 - x0 - 10), 19);
      ctx.fillStyle = r.muted ? "#fca5a5" : (isAct ? "#67e8f9" : "#f1f5f9");
      ctx.fillText(badge, x0 + 9, waveTop + 18, Math.max(10, x1 - x0 - 16));
    }
  }

  // Center line
  ctx.strokeStyle = "rgba(148,163,184,0.22)";
  ctx.beginPath(); ctx.moveTo(0, midY); ctx.lineTo(w, midY); ctx.stroke();

  // Draw crisp Peak Waveform (visually scaled by each region's live volume!)
  const data = decodedBuffer.getChannelData(0);
  const totalSamps = data.length;
  const sampsPerPx = Math.max(1, Math.floor(totalSamps / w));

  for (let x = 0; x < w; x++) {
    const i0 = Math.floor((x / w) * totalSamps);
    const i1 = Math.min(totalSamps, i0 + sampsPerPx);
    let mn = 0, mx = 0;
    const step = Math.max(1, Math.floor((i1 - i0) / 32));
    for (let i = i0; i < i1; i += step) {
      const v = data[i];
      if (v < mn) mn = v;
      if (v > mx) mx = v;
    }
    const sec = (x / w) * dur;
    const reg = getRegionAt(sec);
    let gainVis = 1.0;
    let col = "#5b7cfa";
    if (reg) {
      if (reg.muted) { gainVis = 0.08; col = "#ef4444"; }
      else {
        gainVis = Math.min(1.65, reg.volume);
        col = (reg.id === activeId) ? "#22d3ee" : reg.color;
      }
    }
    const yTop = midY - Math.min(1.0, mx * gainVis) * (waveH * 0.44);
    const yBot = midY - Math.max(-1.0, mn * gainVis) * (waveH * 0.44);
    ctx.fillStyle = col;
    ctx.fillRect(x, yTop, 1, Math.max(1, yBot - yTop));
  }

  // Live Playhead Cursor
  const px = secToX(playheadSec);
  ctx.strokeStyle = "#f43f5e";
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, h); ctx.stroke();
  ctx.fillStyle = "#f43f5e";
  ctx.beginPath(); ctx.moveTo(px - 5, 0); ctx.lineTo(px + 5, 0); ctx.lineTo(px, 9); ctx.closePath(); ctx.fill();
  ctx.lineWidth = 1;
}

// ===================== MOUSE DRAG REGION CREATION & RESIZING =====================
function getCanvasX(e) {
  const rect = canvas.getBoundingClientRect();
  return e.clientX - rect.left;
}

canvas.addEventListener("mousemove", (e) => {
  if (!decodedBuffer) return;
  const x = getCanvasX(e);
  const sec = xToSec(x);

  if (!dragMode) {
    // Update cursor shape when hovering region edges
    let cur = "crosshair";
    for (const r of regions) {
      const x0 = secToX(r.start), x1 = secToX(r.end);
      if (Math.abs(x - x0) <= 7 || Math.abs(x - x1) <= 7) { cur = "ew-resize"; break; }
      if (x > x0 + 7 && x < x1 - 7) { cur = "pointer"; }
    }
    canvas.style.cursor = cur;
    return;
  }

  if (dragMode === "create" && dragReg) {
    dragReg.start = Math.min(dragAnchorSec, sec);
    dragReg.end = Math.max(dragAnchorSec, sec);
  } else if (dragMode === "resize-l" && dragReg) {
    dragReg.start = Math.max(0, Math.min(dragReg.end - 0.08, sec));
  } else if (dragMode === "resize-r" && dragReg) {
    dragReg.end = Math.min(decodedBuffer.duration, Math.max(dragReg.start + 0.08, sec));
  }
  updateInspector();
  drawWaveform();
});

canvas.addEventListener("mousedown", (e) => {
  if (!decodedBuffer || e.button !== 0) return;
  const x = getCanvasX(e);
  const sec = xToSec(x);

  // 1. Check resize handles first
  for (let i = regions.length - 1; i >= 0; i--) {
    const r = regions[i];
    const x0 = secToX(r.start), x1 = secToX(r.end);
    if (Math.abs(x - x0) <= 8) {
      activeId = r.id; dragMode = "resize-l"; dragReg = r;
      renderRegionChips(); updateInspector(); drawWaveform(); return;
    }
    if (Math.abs(x - x1) <= 8) {
      activeId = r.id; dragMode = "resize-r"; dragReg = r;
      renderRegionChips(); updateInspector(); drawWaveform(); return;
    }
  }

  // 2. Check click inside existing region -> select & seek
  const hit = getRegionAt(sec);
  if (hit) {
    activeId = hit.id;
    playheadSec = sec;
    if (currentTrackKey === "master") vid.currentTime = sec;
    updateTimeLbl();
    renderRegionChips(); updateInspector(); drawWaveform();
    return;
  }

  // 3. Start creating a brand-new dragged region right on the waveform!
  const newReg = {
    id: "r_" + Date.now() + "_" + nextRegNum,
    label: "区间 #" + nextRegNum,
    start: sec,
    end: sec,
    speed: 1.0,
    volume: 1.0,
    pitch_st: 0.0,
    muted: false,
    color: COLORS[(nextRegNum - 1) % COLORS.length],
  };
  nextRegNum++;
  regions.push(newReg);
  activeId = newReg.id;
  dragMode = "create";
  dragReg = newReg;
  dragAnchorSec = sec;
  renderRegionChips();
  updateInspector();
  drawWaveform();
});

window.addEventListener("mouseup", () => {
  if (!dragMode) return;
  if (dragMode === "create" && dragReg) {
    if (dragReg.end - dragReg.start < 0.08) {
      // Tiny click -> seek playhead instead of making a 0-width region!
      playheadSec = dragReg.start;
      if (currentTrackKey === "master") vid.currentTime = playheadSec;
      regions = regions.filter(r => r.id !== dragReg.id);
      if (activeId === dragReg.id) activeId = regions.length ? regions[regions.length - 1].id : null;
      nextRegNum = Math.max(1, nextRegNum - 1);
      updateTimeLbl();
    } else {
      playheadSec = dragReg.start;
      if (currentTrackKey === "master") vid.currentTime = dragReg.start;
      setStatus(`✅ 已框选 ${dragReg.label} (${dragReg.start.toFixed(2)}s – ${dragReg.end.toFixed(2)}s)，拖动下方滑块调快慢/音量！`);
    }
  }
  dragMode = null;
  dragReg = null;
  renderRegionChips();
  updateInspector();
  drawWaveform();
});

canvas.addEventListener("dblclick", (e) => {
  if (!decodedBuffer) return;
  playheadSec = xToSec(getCanvasX(e));
  if (currentTrackKey === "master") { vid.currentTime = playheadSec; }
  playFromSec(playheadSec);
});

window.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    e.preventDefault();
    if (isPlaying) stopAudio(); else playFromSec(playheadSec);
  }
});

// ===================== REGION INSPECTOR & CHIPS =====================
function getActiveRegion() { return regions.find(r => r.id === activeId) || null; }

function renderRegionChips() {
  const el = document.getElementById("regionList");
  el.innerHTML = "";
  for (const r of regions) {
    const chip = document.createElement("div");
    chip.className = "reg-chip" + (r.id === activeId ? " active" : "");
    chip.onclick = () => {
      activeId = r.id;
      playheadSec = r.start;
      if (currentTrackKey === "master") vid.currentTime = r.start;
      renderRegionChips(); updateInspector(); drawWaveform();
    };
    chip.innerHTML = `
      <span class="reg-dot" style="background:${r.muted?'#ef4444':r.color};"></span>
      <strong>${r.label}</strong>
      <span style="font-family:Consolas,monospace;color:#94a3b8;">${r.start.toFixed(2)}-${r.end.toFixed(2)}s</span>
      <span style="color:${r.muted?'#fca5a5':'#67e8f9'};font-weight:700;">${r.muted?'静音':(r.speed.toFixed(2)+'x · '+Math.round(r.volume*100)+'%')}</span>
    `;
    el.appendChild(chip);
  }
}

function updateInspector() {
  const r = getActiveRegion();
  document.getElementById("regionInspector").classList.toggle("hidden", !r);
  document.getElementById("emptyHint").classList.toggle("hidden", !!r);
  if (!r) return;
  document.getElementById("inspTitle").textContent = r.label;
  document.getElementById("inspRange").textContent = `${r.start.toFixed(2)}s — ${r.end.toFixed(2)}s  (时长 ${(r.end - r.start).toFixed(2)}s)`;
  document.getElementById("regSpeed").value = r.speed;
  document.getElementById("regSpeedVal").textContent = r.speed.toFixed(2) + "x";
  document.getElementById("regVol").value = r.volume;
  document.getElementById("regVolVal").textContent = Math.round(r.volume * 100) + "%";
  document.getElementById("regPitch").value = r.pitch_st;
  document.getElementById("regPitchVal").textContent = (r.pitch_st >= 0 ? "+" : "") + r.pitch_st.toFixed(1) + "st";
  document.getElementById("regStartInp").value = r.start.toFixed(2);
  document.getElementById("regEndInp").value = r.end.toFixed(2);
  const mb = document.getElementById("inspMuteBtn");
  mb.textContent = r.muted ? "🔇 已静音" : "🔊 未静音";
  mb.className = r.muted ? "btn-danger" : "";
}

function onRegSlider(key, val) {
  const r = getActiveRegion();
  if (!r) return;
  r[key] = parseFloat(val);
  updateInspector();
  renderRegionChips();
  drawWaveform();
}

function onRegTimeInput() {
  const r = getActiveRegion();
  if (!r || !decodedBuffer) return;
  let a = parseFloat(document.getElementById("regStartInp").value);
  let b = parseFloat(document.getElementById("regEndInp").value);
  if (isNaN(a) || isNaN(b)) return;
  r.start = Math.max(0, Math.min(decodedBuffer.duration - 0.05, a));
  r.end = Math.max(r.start + 0.05, Math.min(decodedBuffer.duration, b));
  updateInspector(); renderRegionChips(); drawWaveform();
}

function toggleActiveMute() {
  const r = getActiveRegion();
  if (!r) return;
  r.muted = !r.muted;
  updateInspector(); renderRegionChips(); drawWaveform();
}

function resetActiveRegion() {
  const r = getActiveRegion();
  if (!r) return;
  r.speed = 1.0; r.volume = 1.0; r.pitch_st = 0.0; r.muted = false;
  updateInspector(); renderRegionChips(); drawWaveform();
}

function deleteActiveRegion() {
  regions = regions.filter(r => r.id !== activeId);
  activeId = regions.length ? regions[regions.length - 1].id : null;
  renderRegionChips(); updateInspector(); drawWaveform();
}

function clearAllRegions() {
  regions = []; activeId = null; nextRegNum = 1;
  renderRegionChips(); updateInspector(); drawWaveform();
}

function presetDialogueRegions() {
  if (!CFG || !decodedBuffer) return;
  regions = [];
  nextRegNum = 1;
  CFG.voices.forEach((v, i) => {
    const st = Math.max(0, v.start_sec - 0.05);
    const en = Math.min(decodedBuffer.duration, v.start_sec + (v.sub_dur || 1.6));
    regions.push({
      id: "pre_" + v.id,
      label: `${v.speaker}:${v.text.slice(0, 6)}`,
      start: st, end: en, speed: 1.0, volume: 1.0, pitch_st: 0.0, muted: false,
      color: v.spk_code === "lz" ? "#f59e0b" : "#22d3ee",
    });
    nextRegNum++;
  });
  // Add Dave Yellow Card region!
  regions.push({
    id: "pre_dave", label: "戴夫黄卡音效",
    start: 28.60, end: 30.35, speed: 1.0, volume: 1.0, pitch_st: 0.0, muted: false, color: "#eab308",
  });
  nextRegNum++;
  activeId = regions[0].id;
  renderRegionChips(); updateInspector(); drawWaveform();
  setStatus("✅ 已自动标出 9 句台词 + 戴夫黄卡区间，点击或拖动任意区间调整快慢和音量！");
}

// ===================== REAL-TIME WEB AUDIO PLAYBACK WITH LIVE REGION FX =====================
function stopAudio() {
  activeNodes.forEach(n => { try { n.stop(); } catch(e){} });
  activeNodes = [];
  isPlaying = false;
  if (animFrameId) { cancelAnimationFrame(animFrameId); animFrameId = null; }
  vid.pause();
}

function updateTimeLbl() {
  const dur = decodedBuffer ? decodedBuffer.duration : 55.67;
  document.getElementById("playTimeLbl").textContent = `${playheadSec.toFixed(2).padStart(5,"0")}s / ${dur.toFixed(2)}s`;
}

function playActiveRegion() {
  const r = getActiveRegion();
  if (!r || !decodedBuffer) return;
  stopAudio();
  const ac = ensureAudioCtx();
  const src = ac.createBufferSource();
  src.buffer = decodedBuffer;
  const rate = r.speed * Math.pow(2, r.pitch_st / 12.0);
  src.playbackRate.value = Math.max(0.25, Math.min(3.5, rate));
  const gain = ac.createGain();
  gain.gain.value = r.muted ? 0.0 : r.volume;
  src.connect(gain); gain.connect(ac.destination);

  const segDur = r.end - r.start;
  const realPlayDur = segDur / src.playbackRate.value;
  src.start(0, r.start, segDur);
  activeNodes.push(src);

  isPlaying = true;
  playStartCtxTime = ac.currentTime;
  playStartAudioSec = r.start;
  playDurationSec = realPlayDur;
  const speedEff = src.playbackRate.value;

  if (currentTrackKey === "master") {
    vid.muted = true;
    vid.currentTime = r.start;
    vid.play().catch(()=>{});
  }

  function tick() {
    if (!isPlaying) return;
    const elapsed = ac.currentTime - playStartCtxTime;
    if (elapsed >= realPlayDur) {
      stopAudio();
      playheadSec = r.start;
      updateTimeLbl(); drawWaveform();
      return;
    }
    playheadSec = Math.min(r.end, r.start + elapsed * speedEff);
    updateTimeLbl(); drawWaveform();
    animFrameId = requestAnimationFrame(tick);
  }
  tick();
}

function playAllEdited() { playFromSec(0); }

function playFromSec(startSec) {
  if (!decodedBuffer) return;
  stopAudio();
  const ac = ensureAudioCtx();
  const dur = decodedBuffer.duration;
  const keepSync = document.getElementById("keepSyncChk").checked;

  // Build ordered segment schedule from startSec .. dur
  const sorted = [...regions].filter(r => r.end > startSec).sort((a,b) => a.start - b.start);
  const segs = [];
  let cur = startSec;
  for (const r of sorted) {
    const rs = Math.max(cur, r.start);
    if (rs > cur + 0.01) segs.push({ start: cur, end: rs, speed: 1, volume: 1, pitch_st: 0, muted: false });
    if (r.end > rs + 0.01) segs.push({ start: rs, end: r.end, speed: r.speed, volume: r.volume, pitch_st: r.pitch_st, muted: r.muted });
    cur = Math.max(cur, r.end);
  }
  if (cur < dur - 0.01) segs.push({ start: cur, end: dur, speed: 1, volume: 1, pitch_st: 0, muted: false });

  let when = ac.currentTime + 0.02;
  const timeline = [];
  for (const s of segs) {
    const slot = s.end - s.start;
    const rate = Math.max(0.25, Math.min(3.5, s.speed * Math.pow(2, s.pitch_st / 12.0)));
    const naturalPlay = slot / rate;
    const schedDur = keepSync ? slot : naturalPlay;

    const src = ac.createBufferSource();
    src.buffer = decodedBuffer;
    src.playbackRate.value = rate;
    const gain = ac.createGain();
    gain.gain.value = s.muted ? 0.0 : s.volume;
    src.connect(gain); gain.connect(ac.destination);
    src.start(when, s.start, Math.min(slot, schedDur * rate));
    activeNodes.push(src);

    timeline.push({ t0: when, t1: when + schedDur, a0: s.start, a1: s.end });
    when += schedDur;
  }

  isPlaying = true;
  if (currentTrackKey === "master") {
    vid.muted = true;
    vid.currentTime = startSec;
    vid.play().catch(()=>{});
  }

  function tick() {
    if (!isPlaying) return;
    const now = ac.currentTime;
    if (now >= when) { stopAudio(); return; }
    for (const seg of timeline) {
      if (now >= seg.t0 && now <= seg.t1) {
        const u = (now - seg.t0) / Math.max(0.001, seg.t1 - seg.t0);
        playheadSec = seg.a0 + (seg.a1 - seg.a0) * u;
        break;
      }
    }
    updateTimeLbl(); drawWaveform();
    animFrameId = requestAnimationFrame(tick);
  }
  tick();
}

// ===================== BACKEND FFMPEG EXPORT (MP3 & 1s MP4 REMUX) =====================
async function exportEditedMp3(applyToVideo) {
  stopAudio();
  const btn = document.getElementById(applyToVideo ? "applyVideoBtn" : "exportMp3Btn");
  const origTxt = btn.textContent;
  btn.disabled = true;
  btn.textContent = applyToVideo ? "⏳ 正在生成音轨并写入视频…" : "⏳ 正在导出 MP3…";
  setStatus("FFmpeg 正在高精度渲染全部拖拽区间…", "#fcd34d");
  try {
    let bodyObj = {
      track: currentTrackKey,
      keep_sync: document.getElementById("keepSyncChk").checked,
      apply_to_video: applyToVideo,
      regions: regions.map(r => ({ start: r.start, end: r.end, speed: r.speed, volume: r.volume, pitch_st: r.pitch_st, muted: r.muted })),
    };
    const res = await fetch("/api/render_regions", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(bodyObj),
    });
    const j = await res.json();
    if (!res.ok || !j.ok) throw new Error(j.error || "导出失败");

    if (applyToVideo) {
      vid.muted = false;
      const curT = vid.currentTime || 0;
      vid.src = "/video/preview.mp4?t=" + Date.now();
      vid.addEventListener("loadedmetadata", () => { vid.currentTime = Math.min(curT, vid.duration || 0); }, { once: true });
      setStatus(`✅ 已将波形修改写入视频 (${j.elapsed}s, ${j.mb} MB)！左侧可直接播放检验`, "#86efac");
    } else {
      setStatus(`✅ 修改后的 MP3 已生成 (${j.elapsed}s, ${j.mb} MB)，正在下载！`, "#86efac");
      const a = document.createElement("a");
      a.href = "/audio/edited.mp3?t=" + Date.now();
      a.download = "EP02_edited_mix.mp3";
      a.click();
    }
  } catch (e) {
    setStatus("处理失败: " + e.message, "#fca5a5");
  } finally {
    btn.disabled = false;
    btn.textContent = origTxt;
  }
}

// ===================== TAB 2: 9 AI DIALOGUE VOICE CARDS =====================
function renderVoiceCards() {
  const box = document.getElementById("voiceCards");
  box.innerHTML = "";
  const sel = document.getElementById("trackSelect");
  // Add individual voice clips to waveform track dropdown once
  if (sel.options.length <= 3) {
    CFG.voices.forEach((v, i) => {
      const opt = document.createElement("option");
      opt.value = v.id;
      opt.textContent = `单句 #${i+1} [${v.speaker}] ${v.text}`;
      sel.appendChild(opt);
    });
  }

  CFG.voices.forEach((v, idx) => {
    const isLz = v.spk_code === "lz";
    const card = document.createElement("div");
    card.className = "card " + (isLz ? "lz" : "pov") + (v.muted ? " muted" : "");
    const voiceOpts = VOICES.map(([val, lbl]) => `<option value="${val}" ${v.voice===val?"selected":""}>${lbl}</option>`).join("");
    const presetOpts = PRESETS.map(([val, lbl]) => `<option value="${val}" ${v.preset===val?"selected":""}>${lbl}</option>`).join("");
    card.innerHTML = `
      <div class="card-top">
        <div style="display:flex;align-items:center;gap:8px;">
          <span class="spk ${isLz?'lz':'pov'}">${v.speaker} #${idx+1}</span>
          <span style="font-family:Consolas,monospace;font-size:12px;color:#c4b5fd;">${v.start_sec.toFixed(2)}s</span>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="btn-cyan" style="padding:4px 9px;" onclick="loadVoiceInWave('${v.id}')">📈 在波形里编辑此句</button>
          <button class="btn-amber" style="padding:4px 9px;" id="rg_${v.id}" onclick="regenOneVoice(${idx})">↻ 重生成并试听</button>
        </div>
      </div>
      <div class="edit-row">
        <input type="text" value="${v.text.replace(/"/g,'&quot;')}" oninput="CFG.voices[${idx}].text=this.value" />
        <select onchange="CFG.voices[${idx}].voice=this.value">${voiceOpts}</select>
        <select onchange="CFG.voices[${idx}].preset=this.value">${presetOpts}</select>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 14px;">
        <div class="slider-row"><label>快慢</label><input type="range" min="0.60" max="1.70" step="0.02" value="${v.speed}" oninput="CFG.voices[${idx}].speed=parseFloat(this.value);this.nextElementSibling.textContent=parseFloat(this.value).toFixed(2)+'x'" /><span class="val">${v.speed.toFixed(2)}x</span></div>
        <div class="slider-row"><label>声音大小</label><input type="range" min="0" max="2.5" step="0.05" value="${v.volume}" oninput="CFG.voices[${idx}].volume=parseFloat(this.value);this.nextElementSibling.textContent=Math.round(this.value*100)+'%'" /><span class="val">${Math.round(v.volume*100)}%</span></div>
        <div class="slider-row"><label>变声粗细</label><input type="range" min="0.76" max="1.18" step="0.01" value="${v.pitch_ratio}" oninput="CFG.voices[${idx}].pitch_ratio=parseFloat(this.value);this.nextElementSibling.textContent=parseFloat(this.value).toFixed(2)" /><span class="val">${v.pitch_ratio.toFixed(2)}</span></div>
        <div class="slider-row"><label>出场秒</label><input type="range" min="${Math.max(2.2, v.start_sec-3).toFixed(2)}" max="${Math.min(54, v.start_sec+3).toFixed(2)}" step="0.05" value="${v.start_sec}" oninput="CFG.voices[${idx}].start_sec=parseFloat(this.value);this.nextElementSibling.textContent=parseFloat(this.value).toFixed(2)+'s'" /><span class="val">${v.start_sec.toFixed(2)}s</span></div>
      </div>
    `;
    box.appendChild(card);
  });
}

function loadVoiceInWave(vidId) {
  document.getElementById("trackSelect").value = vidId;
  switchTab("wave");
  regions = []; activeId = null; renderRegionChips(); updateInspector();
  loadSelectedTrack();
}

async function regenOneVoice(idx) {
  const v = CFG.voices[idx];
  const btn = document.getElementById("rg_" + v.id);
  btn.disabled = true; btn.textContent = "⏳…";
  try {
    const res = await fetch("/api/regen_clip", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ config: CFG, clip_id: v.id }) });
    const j = await res.json();
    if (!j.ok) throw new Error(j.error);
    const ac = ensureAudioCtx();
    const r2 = await fetch(`/clip/${v.id}.wav?t=${Date.now()}`);
    const b = await ac.decodeAudioData(await r2.arrayBuffer());
    const s = ac.createBufferSource(); s.buffer = b;
    const g = ac.createGain(); g.gain.value = v.volume;
    s.connect(g); g.connect(ac.destination); s.start(0);
    setStatus(`✅ #${idx+1} 已重新生成！`);
  } catch(e) { setStatus("失败: "+e.message, "#fca5a5"); }
  finally { btn.disabled = false; btn.textContent = "↻ 重生成并试听"; }
}

async function rebuildAllAiAndRefreshWave() {
  const btn = document.getElementById("rebuildAllBtn");
  btn.disabled = true; btn.textContent = "⏳ 正在合成总混音 MP3 并更新视频…";
  try {
    const res = await fetch("/api/export", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(CFG) });
    const j = await res.json();
    if (!j.ok) throw new Error(j.error);
    document.getElementById("trackSelect").value = "master";
    switchTab("wave");
    await loadSelectedTrack();
    vid.src = "/video/preview.mp4?t=" + Date.now();
    setStatus(`✅ AI 语音已重新混音并刷新波形 (${j.elapsed}s)！`);
  } catch(e) { setStatus("失败: "+e.message, "#fca5a5"); }
  finally { btn.disabled = false; btn.textContent = "🎙️ 重新合成 9 句 AI 总混音并刷新波形 (~12s)"; }
}

window.addEventListener("resize", () => { if (decodedBuffer) resizeAndDraw(); });

async function init() {
  const res = await fetch("/api/config");
  CFG = await res.json();
  renderVoiceCards();
  await loadSelectedTrack();
}
init();
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_file_range(self, path: Path, mime: str):
        if not path.exists():
            self.send_error(404, "File not found")
            return
        size = path.stat().st_size
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            parts = rng.replace("bytes=", "").split("-")
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else size - 1
            end = min(end, size - 1)
            length = end - start + 1
            self.send_response(206)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with open(path, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        else:
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)

    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p in ("/", "/index.html"):
            data = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif p == "/api/config":
            self._send_json(audio_mod.load_or_init_config())
        elif p == "/audio/master.mp3":
            self._serve_file_range(ensure_master_mp3(), "audio/mpeg")
        elif p == "/audio/edited.mp3":
            self._serve_file_range(EDITED_MP3, "audio/mpeg")
        elif p == "/video/preview.mp4":
            self._serve_file_range(PREVIEW_MP4, "video/mp4")
        elif p.startswith("/clip/"):
            fn = os.path.basename(p[len("/clip/"):])
            if fn == "dave_s05.wav":
                self._serve_file_range(AUDIO_DIR / "sfx_dave_yellow_card.wav", "audio/wav")
            else:
                self._serve_file_range(STUDIO_CLIPS_DIR / fn, "audio/wav")
        else:
            self.send_error(404)

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        try:
            payload = json.loads(body.decode("utf-8"))
        except Exception as e:
            self._send_json({"ok": False, "error": f"Invalid JSON: {e}"}, 400)
            return

        if p == "/api/render_regions":
            track = payload.get("track", "master")
            regions = payload.get("regions", [])
            keep_sync = bool(payload.get("keep_sync", True))
            apply_vid = bool(payload.get("apply_to_video", False))

            if track == "master":
                src = ensure_master_mp3()
            elif track == "sfx_bed":
                src = STUDIO_CLIPS_DIR / "sfx_bed.wav"
            elif track == "dave_s05":
                src = AUDIO_DIR / "sfx_dave_yellow_card.wav"
            else:
                src = STUDIO_CLIPS_DIR / f"{os.path.basename(track)}.wav"

            try:
                with BUILD_LOCK:
                    with open(REGIONS_JSON, "w", encoding="utf-8") as rf:
                        json.dump(payload, rf, ensure_ascii=False, indent=2)
                    elapsed, mb = render_mp3_with_regions(src, regions, keep_sync, EDITED_MP3, out_wav=(MASTER_WAV if apply_vid else None))
                    if apply_vid:
                        e2, mb2 = remux_video_with_audio(PREVIEW_MP4, EDITED_MP3)
                        elapsed = round(elapsed + e2, 2)
                        mb = mb2
                self._send_json({"ok": True, "elapsed": elapsed, "mb": mb})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)

        elif p == "/api/regen_clip":
            cfg = payload.get("config", {})
            clip_id = payload.get("clip_id", "")
            audio_mod.save_config(cfg)
            target = next((it for it in cfg.get("voices", []) if it["id"] == clip_id), None)
            if not target:
                self._send_json({"ok": False, "error": "Clip not found"}, 404)
                return
            try:
                with BUILD_LOCK:
                    asyncio.run(audio_mod.synth_and_process_voice_clip(target))
                self._send_json({"ok": True})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)

        elif p == "/api/export":
            audio_mod.save_config(payload)
            t0 = time.time()
            try:
                with BUILD_LOCK:
                    audio_mod.build_all_from_config(payload, rebuild_voices=True)
                    ensure_master_mp3()
                    subprocess.run([sys.executable, str(SRC_DIR / "export_ep02_preview_mp4.py")], check=True)
                mb = round(PREVIEW_MP4.stat().st_size / (1024 * 1024), 2)
                self._send_json({"ok": True, "elapsed": round(time.time() - t0, 1), "mb": mb})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)
        else:
            self.send_error(404)


def main():
    ensure_master_mp3()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), StudioHandler)
    print(f"=== EP02 MP3 Waveform Drag-Region Studio LIVE at http://127.0.0.1:{PORT} ===", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
