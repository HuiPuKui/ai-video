#!/usr/bin/env python3
"""EP07 V4 Final Audit-Hardened Master Preview Pipeline (`1068 frames` = 35.60s @ 30fps, 432x768 @ 6 samples)!

Fixes ALL 5 real-world Douyin/Bilibili bugs caught by the second independent auditor:
1. Right-side 15% Douyin button safe zone: ALL bottom subtitles auto-wrap within `max_w = 0.78*W` centered at `cx = 0.475*W`;
   `50g vs 40kg` moved left to `xf = 0.48`!
2. Viral gamer blackout bubble (`【楼下邻居怒吼】谁干的？！我晋级赛刚拆水晶！！`): enlarged 1.25x, extended to full `1.93s`
   (`f 692..750`), removed redundant `那物理合法版长啥样？` subtitle that competed for eyes!
3. Cold-cut silence strictly locked to `0.28s` (`f 925..933`), first Titanium knock & subtitle hit together on `f 934` (`2.00s` full read!),
   followed by `2.47s` final taunt (`别说靠反重力，螺旋桨吹凉风吗？！` + `原著党来战` tail tag) with in-frame yellow bamboo copter!
4. Fixed S07 `-5.6 dB` audio dip (`Funkorama` starts at full-bass `12.5s` instead of sparse `4.0s` intro) + strict `-14 LUFS / -1.5 dBTP`!
5. Fixed S01 `0.4s` empty sky (`60f = 2.00s` punchy hook + `9.9元物理打假 #2` series badge linking EP05 universe!).

Outputs BOTH A/B audition versions from the exact same rendered frames:
- `output/ep07_V4_35s_WITH_VOICE.mp4` (Scheme C — Fast comedy voiceover + BGM sidechain ducking + SFX!)
- `output/ep07_V4_35s_SILENT_SFX.mp4` (Scheme B — Clean silent-comedy SFX/BGM version for side-by-side comparison!)
"""
import json
import math
import re
import shutil
import subprocess
import time
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
BLEND_DIR = ROOT / 'blend'
RAW_DIR = ROOT / 'frames' / 'preview_v4_raw'
OV_DIR = ROOT / 'frames' / 'preview_v4_ov'
V3_RAW = ROOT / 'frames' / 'preview_v3_raw'
TTS_MANIFEST = ROOT / 'audio' / 'tts_v4' / 'manifest.json'

AUDIO_SILENT_RAW = ROOT / 'audio' / 'ep07_v4_silent_raw.wav'
AUDIO_SILENT = ROOT / 'audio' / 'ep07_v4_silent_lufs14.wav'
AUDIO_VOICE_RAW = ROOT / 'audio' / 'ep07_v4_voice_raw.wav'
AUDIO_VOICE = ROOT / 'audio' / 'ep07_v4_voice_lufs14.wav'

OUT_VOICE = ROOT / 'output' / 'ep07_V4_35s_WITH_VOICE.mp4'
OUT_SILENT = ROOT / 'output' / 'ep07_V4_35s_SILENT_SFX.mp4'
OUT_MAIN = ROOT / 'output' / 'ep07_FULL_ROUGH_CUT_preview.mp4'

BGM_DIR = ROOT.parent / 'ep04-numb-legs' / 'audio' / 'bgm'
BGM_DUCK = BGM_DIR / 'fluffing_a_duck.mp3'
BGM_CRISIS = BGM_DIR / 'Cut_and_Run.mp3'
BGM_FUNK = BGM_DIR / 'Funkorama.mp3'
FONT_PATH = '/System/Library/Fonts/Hiragino Sans GB.ttc'

W, H = 432, 768
TOTAL_FRAMES = 1068  # 35.60s exact!
SR = 48000
DUR = TOTAL_FRAMES / 30.0
N = int(round(SR * DUR))

# V4 Timeline (`f 1..60` S01 new 2.00s, `f 61..924` reuses unchanged S02..S08 from V3 raw frames in 0.1s!, `f 925..1068` S09 new!)
# In V3: S02..S08 were global `f 73..936` (`864` frames). In V4 they are `f 61..924` (`-12` frame shift)!

_FONT_CACHE = {}


def get_font(sz, bold=True):
    k = (int(sz), bold)
    if k not in _FONT_CACHE:
        _FONT_CACHE[k] = ImageFont.truetype(FONT_PATH, size=int(sz), index=2 if bold else 0)
    return _FONT_CACHE[k]


def parse_hl(text):
    parts, pos = [], 0
    for m in re.finditer(r'<hl>(.*?)</hl>', text):
        if m.start() > pos:
            parts.append((text[pos:m.start()], False))
        parts.append((m.group(1), True))
        pos = m.end()
    if pos < len(text):
        parts.append((text[pos:], False))
    return parts


HUD_STAGES = [
    (61,  '第 1 关 · 头发极限',   '>80斤变卤蛋!',  (251, 113, 133), 0.14),
    (120, '第 2 关 · 焊死头盔',   '全包铁头盔',    (250, 204, 21),  0.24),
    (175, '第 3 关 · 牛顿反扭矩', '280 转/分',     (56, 189, 248),  0.34),
    (283, '路人视角 · 社死现场',  '● REC 录屏',    (239, 68, 68),   0.42),
    (355, '第 4 关 · 双层反转桨', '2.6 马赫音爆',  (34, 211, 238),  0.54),
    (511, '第 5 关 · 功率怪物',   '132 马力 SUV',  (251, 146, 60),  0.64),
    (583, '第 6 关 · 续航极限',   '仅撑 0.71 秒',  (56, 189, 248),  0.74),
    (665, '第 6 关 · 直插市电',   '全城跳闸!!',    (250, 204, 21),  0.82),
    (751, '物理合法版',           '4 米巨翼+40kg', (250, 204, 21),  0.90),
    (841, '理想 vs 现实',         '50g vs 40kg',   (251, 146, 60),  0.95),
    (925, '真正黑科技',           '钛合金铁头!!',  (226, 232, 240), 1.00),
]

# Every line strictly concise & auto-wrapped safely inside `0.78*W` so ZERO right-edge Douyin UI clipping!
SUBS = [
    (62,  122,  '超 <hl>80 斤</hl> 直接一键光头！'),
    (124, 173,  '焊死 <hl>全包铁头盔</hl>，再飞！'),
    (176, 281,  '反扭矩变 <hl>280 转洗衣机</hl>！'),
    (284, 353,  '邻居：<hl>已录屏发朋友圈</hl>！'),
    (356, 396,  '加层 <hl>反转桨</hl>，稳了吧？'),
    (398, 509,  '2.6 马赫！<hl>3 倍台风</hl>贴脸吹！'),
    (512, 581,  '悬停 = <hl>头顶一台 SUV</hl> 地板油！'),
    (584, 648,  '5000mAh 电池：<hl>0.71 秒</hl>榨干！'),
    (650, 691,  '直插市电？<hl>全城按圈停电</hl>！'),
    # `f 692..750` deliberately leaves bottom subtitle CLEAR so 100% eyes focus on the huge viral Gamer Blackout Bubble!
    (752, 839,  '合法版：<hl>4 米巨翼</hl>+40 公斤包！'),
    (842, 923,  '理想 50g，现实 <hl>工地无人机</hl>！'),
    (934, 994,  '大雄的 <hl>钛合金铁头</hl> 才是黑科技！'),
    (995, 1068, '别说靠 <hl>反重力</hl>，螺旋桨吹凉风吗？！'),
]

POPS = [
    (12,  36,  '咻!!',        0.48, 0.34, 'gold'),
    (146, 162, '咔哒!',       0.48, 0.32, 'gold'),
    (182, 224, '280 RPM!',    0.66, 0.25, 'cyan'),
    (381, 396, '咔哒!',       0.62, 0.26, 'gold'),
    (412, 454, '轰!! 音爆',   0.48, 0.24, 'red'),
    (522, 554, '哐当!!',      0.48, 0.24, 'red'),
    (618, 646, '没电了?!',    0.66, 0.25, 'red'),
    (664, 678, '滋啦!!',      0.34, 0.38, 'cyan'),
    (768, 802, '起飞!!',      0.48, 0.24, 'gold'),
    (860, 914, '50g vs 40kg', 0.48, 0.56, 'cyan'),   # Shifted cleanly LEFT of Douyin right-button zone!
    (934, 960, '铛铛!!',      0.66, 0.24, 'gold'),
    (1038, 1068, '原著党来战!', 0.48, 0.785, 'gold'), # Punchy final 1.0s call-to-comment below safe subtitle!
]


def draw_chat_bubble(dr, sc, cx, cy, lines, bg_rgba, border_rgba, text_rgba, title_line=None, pop_sc=1.0, font_px=34):
    fp = get_font(font_px * sc * pop_sc)
    fp_t = get_font((font_px - 8) * sc * pop_sc)
    pad_x, pad_y = int(24 * sc), int(16 * sc)
    widths, heights = [], []
    if title_line:
        bb = dr.textbbox((0, 0), title_line, font=fp_t)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1] + int(10 * sc))
    for ln in lines:
        bb = dr.textbbox((0, 0), ln, font=fp)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1] + int(10 * sc))
    bw = max(widths) + pad_x * 2
    bh = sum(heights) + pad_y * 2
    # Keep bubble strictly clear of Douyin's right 15% button column (`x <= 0.85 * W`)!
    max_x1 = int(W * 0.85)
    x0 = max(int(26 * sc), min(max_x1 - bw, cx - bw // 2))
    y0 = cy - bh // 2
    dr.rounded_rectangle((x0 + 3, y0 + 5, x0 + bw + 3, y0 + bh + 5), radius=int(22 * sc), fill=(0, 0, 0, 150))
    dr.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=int(22 * sc), fill=bg_rgba, outline=border_rgba, width=max(2, int(4.5 * sc)))
    yy = y0 + pad_y
    if title_line:
        dr.text((x0 + pad_x, yy), title_line, font=fp_t, fill=(254, 240, 138, 255))
        yy += heights[0]
        h_rest = heights[1:]
    else:
        h_rest = heights
    for ln, lh in zip(lines, h_rest):
        dr.text((x0 + pad_x, yy), ln, font=fp, fill=text_rgba)
        yy += lh


def draw_safe_bottom_sub(dr, sc, active, age):
    """Auto-wrapping giant borderless subtitle strictly inside safe zone (`x: 4%..84%`, `cy = 68.5%`) — ZERO right-UI overlap!"""
    pop = 1.0 if age >= 4 else (0.86 + 0.14 * (age / 4.0))
    parts = parse_hl(active)
    plain = ''.join(t for t, _ in parts)
    # Safe width = 77% of frame centered at 46.5% X so right 15% Douyin icon column is 100% untouched!
    max_w = int(W * 0.77)
    center_x = int(W * 0.465)

    # Decide single-line vs clean 2-line wrap (split neatly at Chinese punctuation `！`/`，` if > 11 chars!)
    lines_parts = [parts]
    fp_test = get_font(62 * sc * pop)
    w_one = dr.textbbox((0, 0), plain, font=fp_test)[2] - dr.textbbox((0, 0), plain, font=fp_test)[0]
    if w_one > max_w and len(plain) >= 11:
        # Find clean split character (`，` or `：` or `！` near middle)
        split_at = -1
        for sep in ('，', '：', '！', '+'):
            idx = plain.find(sep)
            if 3 <= idx <= len(plain) - 4:
                split_at = idx + 1
                break
        if split_at > 0:
            l1, l2, acc = [], [], 0
            for txt, is_hl in parts:
                if acc + len(txt) <= split_at:
                    l1.append((txt, is_hl))
                elif acc >= split_at:
                    l2.append((txt, is_hl))
                else:
                    cut = split_at - acc
                    l1.append((txt[:cut], is_hl))
                    l2.append((txt[cut:], is_hl))
                acc += len(txt)
            lines_parts = [l1, l2]

    font_sz = (60 if len(lines_parts) == 2 else 64) * sc * pop
    while True:
        fp = get_font(font_sz)
        line_widths = []
        for lp in lines_parts:
            lw = sum(dr.textbbox((0, 0), t, font=fp)[2] - dr.textbbox((0, 0), t, font=fp)[0] for t, _ in lp)
            line_widths.append(lw)
        if max(line_widths) <= max_w or font_sz <= 36 * sc:
            break
        font_sz -= 3 * sc

    line_h = int(font_sz * 1.26)
    cy_base = int(H * (0.665 if len(lines_parts) == 2 else 0.685))
    sw = max(3, int(9 * sc))
    sh_off = max(2, int(6 * sc))
    for li, (lp, lw) in enumerate(zip(lines_parts, line_widths)):
        cy = cy_base + li * line_h
        cur_x = max(int(W * 0.045), center_x - lw // 2)
        for txt, is_hl in lp:
            col = (255, 224, 58, 255) if is_hl else (255, 255, 255, 255)
            dr.text((cur_x, cy + sh_off), txt, font=fp, fill=(0, 0, 0, 175), stroke_width=sw + 1, stroke_fill=(0, 0, 0, 175), anchor='lm')
            dr.text((cur_x, cy), txt, font=fp, fill=col, stroke_width=sw, stroke_fill=(10, 15, 28, 255), anchor='lm')
            cur_x += dr.textbbox((0, 0), txt, font=fp)[2] - dr.textbbox((0, 0), txt, font=fp)[0]


def render_ov_frame(f):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    sc = W / 1080.0

    # 1. Shot 01 Instant Safe-Zone Hook Title + Series Badge (`9.9元物理打假 #2` linking EP05!) (`f 1..60`)
    if f <= 60:
        pop = 1.0 if f >= 5 else (0.86 + 0.14 * (f / 5.0))
        sw = max(3, int(10 * sc))
        # Compact series pill cleanly at y = 10.5%
        bx0, by0, bx1, by1 = int(W * 0.25), int(H * 0.095), int(W * 0.75), int(H * 0.130)
        dr.rounded_rectangle((bx0, by0, bx1, by1), radius=int(18 * sc), fill=(15, 23, 42, 215), outline=(250, 204, 21, 240), width=max(2, int(3 * sc)))
        dr.text((W // 2, (by0 + by1) // 2), '9.9 元物理打假 #2', font=get_font(30 * sc), fill=(254, 240, 138, 255), anchor='mm')
        dr.text((W // 2, int(H * 0.170)), '戴上竹蜻蜓第 1 秒', font=get_font(60 * sc * pop), fill=(255, 255, 255, 255), stroke_width=sw, stroke_fill=(10, 15, 28, 255), anchor='mm')
        dr.text((W // 2, int(H * 0.228)), '人没飞，头发先飞了!!', font=get_font(66 * sc * pop), fill=(255, 224, 58, 255), stroke_width=sw, stroke_fill=(140, 20, 20, 255), anchor='mm')

    # 2. Compact 2-Line Top-Left HUD (`f 61..1068`)
    if f >= 61:
        cur = HUD_STAGES[0]
        for st in HUD_STAGES:
            if f >= st[0]:
                cur = st
        _, stage_lbl, big_val, rgb, prog = cur
        x0, y0 = int(38 * sc), int(112 * sc)
        bw, bh = int(410 * sc), int(134 * sc)
        dr.rounded_rectangle(
            (x0, y0, x0 + bw, y0 + bh), radius=int(20 * sc),
            fill=(10, 16, 30, 210), outline=(rgb[0], rgb[1], rgb[2], 235), width=max(2, int(3.5 * sc)),
        )
        dr.text((x0 + int(20 * sc), y0 + int(16 * sc)), stage_lbl, font=get_font(24 * sc), fill=(203, 213, 225, 255))
        dr.text((x0 + int(20 * sc), y0 + int(52 * sc)), big_val, font=get_font(44 * sc), fill=(rgb[0], rgb[1], rgb[2], 255), stroke_width=max(1, int(3 * sc)), stroke_fill=(6, 10, 20, 255))
        px0, py0 = x0 + int(20 * sc), y0 + bh - int(18 * sc)
        pw_max, ph = bw - int(40 * sc), max(3, int(8 * sc))
        dr.rounded_rectangle((px0, py0, px0 + pw_max, py0 + ph), radius=ph // 2, fill=(30, 41, 59, 205))
        dr.rounded_rectangle((px0, py0, px0 + max(ph, int(pw_max * prog)), py0 + ph), radius=ph // 2, fill=(rgb[0], rgb[1], rgb[2], 255))

    # 3a. Shot 03b Bystander Live-Stream Tag (`f 290..350`)
    if 290 <= f <= 350:
        age = f - 290
        psc = 0.88 + 0.12 * min(1.0, age / 4.0)
        draw_chat_bubble(
            dr, sc, int(W * 0.48), int(H * 0.25),
            ['● LIVE  天台滚筒洗衣机实拍'],
            bg_rgba=(220, 38, 38, 228), border_rgba=(254, 240, 138, 255), text_rgba=(255, 255, 255, 255), pop_sc=psc,
        )

    # 3b. Shot 06 Live 100% -> 0% Battery Drain (`f 594..616`, shifted safely inward from right edge!)
    if 594 <= f <= 616:
        u = (f - 594) / 22.0
        pct = max(0, int(round(100 * (1.0 - u))))
        rem = max(0.0, 0.71 * (1.0 - u))
        col = (74, 222, 128, 255) if pct > 45 else ((250, 204, 21, 255) if pct > 15 else (255, 95, 109, 255))
        dr.text((int(W * 0.62), int(H * 0.25)), f'{pct}% ({rem:.2f}s)', font=get_font(46 * sc), fill=col, stroke_width=max(3, int(8 * sc)), stroke_fill=(10, 15, 28, 255), anchor='mm')

    # 3c. Shot 06 HUGE VIRAL GAMER BLACKOUT BUBBLE (`f 692..750`, full 1.93s read, 1.25x larger font, ZERO bottom subtitle competition!)
    if 692 <= f <= 750:
        age = f - 692
        psc = 0.84 + 0.20 * math.sin(min(math.pi * 0.65, age * 0.42))
        draw_chat_bubble(
            dr, sc, int(W * 0.46), int(H * 0.56),
            ['谁干的？！', '我晋级赛刚拆水晶！！'],
            title_line='【楼下邻居怒吼】',
            bg_rgba=(185, 28, 28, 244), border_rgba=(254, 240, 138, 255), text_rgba=(255, 255, 255, 255), pop_sc=psc, font_px=44,
        )

    # 4. Crisp 2-3 Char SFX Pops (all safely clear of right 15% button band!)
    for f0, f1, txt, xf, yf, style in POPS:
        if not (f0 <= f <= f1):
            continue
        age = f - f0
        pop_sc = 0.82 + 0.24 * math.sin(min(math.pi * 0.65, age * 0.45))
        cx, cy = int(W * xf), int(H * yf)
        if style == 'cyan':
            col, bg_st = (103, 232, 249, 255), (12, 74, 110, 255)
        elif style == 'red':
            col, bg_st = (254, 240, 138, 255), (185, 28, 28, 255)
        else:
            col, bg_st = (254, 240, 138, 255), (146, 64, 14, 255)
        dr.text((cx, cy), txt, font=get_font(54 * sc * pop_sc), fill=col, stroke_width=max(3, int(9 * sc)), stroke_fill=bg_st, anchor='mm')

    # 5. Safe-Zone Auto-Wrapping Giant Bottom Subtitle!
    for f0, f1, txt in SUBS:
        if f0 <= f <= f1:
            draw_safe_bottom_sub(dr, sc, txt, f - f0)
            break

    im.save(OV_DIR / f'ov_{f:04d}.png', compress_level=1)


def load_bgm_seg(mp3_path, start_s, dur_s, target_rms=0.18):
    tmp = ROOT / 'audio' / f'_v4_bgm_{mp3_path.stem}.wav'
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-ss', f'{start_s:.3f}', '-t', f'{dur_s:.3f}',
         '-i', str(mp3_path), '-ar', str(SR), '-ac', '2', '-f', 'wav', str(tmp)],
        check=True,
    )
    with wave.open(str(tmp), 'rb') as wf:
        raw = wf.readframes(wf.getnframes())
    tmp.unlink(missing_ok=True)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32).reshape(-1, 2) / 32768.0
    rms = float(np.sqrt(np.mean(arr ** 2))) + 1e-6
    arr *= (target_rms / rms)
    return arr


def build_v4_audio_both():
    """Build BOTH `-14 LUFS / -1.5 dBTP` Master Audio tracks:
    1) `AUDIO_SILENT`: Seamless SFX + full-energy BGM (fixes S07 `-5.6dB` dip + exact `0.28s` silence at 30.80s!)
    2) `AUDIO_VOICE`: Adds all 15 timed comedy TTS clips with smooth automatic `-7 dB` BGM sidechain ducking!
    """
    rng = np.random.default_rng(20260704)
    bgm = np.zeros((N, 2), dtype=np.float32)

    def place_bgm(t0_s, arr, fade_in=0.15, fade_out=0.15):
        i0 = int(t0_s * SR)
        m = min(len(arr), N - i0)
        if m <= 0:
            return
        seg = arr[:m].copy()
        if fade_in > 0:
            fi = min(m, int(fade_in * SR))
            seg[:fi] *= np.linspace(0, 1, fi)[:, None]
        if fade_out > 0:
            fo = min(m, int(fade_out * SR))
            seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
        bgm[i0:i0 + m] += seg

    # Segment 1 (`0.00s -> 13.45s`, S1..S4a): Upbeat `Fluffing a Duck`
    place_bgm(0.0, load_bgm_seg(BGM_DUCK, 0.5, 13.55, target_rms=0.18), fade_in=0.04, fade_out=0.22)
    # Segment 2 (`13.30s -> 25.15s`, S4b Mach Boom -> S5 Q-SUV -> S6 Blackout): Intense `Cut_and_Run`
    place_bgm(13.30, load_bgm_seg(BGM_CRISIS, 10.0, 11.90, target_rms=0.18), fade_in=0.22, fade_out=0.22)
    # Segment 3 (`25.00s -> 30.80s`, S7 Legal Takeoff -> S8 City Compare): FULL-DRUM `Funkorama` starting at 12.5s (NO -5.6dB weak intro!)
    place_bgm(25.00, load_bgm_seg(BGM_FUNK, 12.5, 5.80, target_rms=0.19), fade_in=0.18, fade_out=0.02)
    # Segment 4 (`31.85s -> 35.60s`, AFTER exact 0.28s dead silence + double Titanium head knock!): Soft cheeky `Funkorama` outro!
    place_bgm(31.85, load_bgm_seg(BGM_FUNK, 28.0, 3.75, target_rms=0.14), fade_in=0.22, fade_out=0.38)

    sfx = np.zeros((N, 2), dtype=np.float32)

    def add(frame, sig, gain=0.45, pan=0.0):
        idx = int(max(0.0, (frame - 1) / 30.0) * SR)
        m2 = min(len(sig), N - idx)
        if m2 <= 0:
            return
        sfx[idx:idx + m2, 0] += sig[:m2] * gain * math.sqrt(0.5 * (1.0 - pan))
        sfx[idx:idx + m2, 1] += sig[:m2] * gain * math.sqrt(0.5 * (1.0 + pan))

    t_ck = np.linspace(0, 0.04, int(0.04 * SR), endpoint=False)
    # S01 (`f 1..60`): Click (`f 8`) -> Hair-rip slide whistle (`f 12`)!
    add(8, np.sin(2 * np.pi * 1800 * t_ck) * np.exp(-t_ck * 90), 0.50)
    t_wh = np.linspace(0, 0.65, int(0.65 * SR), endpoint=False)
    f_wh = 320.0 + 1850.0 * (t_wh / 0.65) ** 1.3
    add(12, (0.7 * np.sin(2 * np.pi * np.cumsum(f_wh) / SR) + 0.3 * rng.uniform(-1, 1, len(t_wh)) * np.exp(-t_wh * 6)) * np.exp(-t_wh * 2.2), 0.55)

    # S02 (`f 61..174`): Helmet CLANG (`f 146`), buckle SNAP (`f 158`)
    t_cl = np.linspace(0, 0.42, int(0.42 * SR), endpoint=False)
    add(146, (0.6 * np.sin(2 * np.pi * 340 * t_cl) + 0.4 * np.sin(2 * np.pi * 785 * t_cl) + 0.25 * np.sin(2 * np.pi * 1490 * t_cl)) * np.exp(-t_cl * 8.5), 0.60)
    add(158, np.sin(2 * np.pi * 2200 * t_ck) * np.exp(-t_ck * 85), 0.54)

    # S03a (`f 175..282`): Spinning washer whoosh
    t_sp = np.linspace(0, 3.55, int(3.55 * SR), endpoint=False)
    add(175, np.convolve(rng.uniform(-1, 1, len(t_sp)), np.ones(18) / 18.0, mode='same') * (0.45 + 0.55 * np.sin(2 * np.pi * 6.5 * t_sp) ** 2), 0.36)

    # S03b (`f 283..354`): Phone camera shutters (`f 300`, `f 326`)
    for sf in (300, 326):
        t_sh = np.linspace(0, 0.08, int(0.08 * SR), endpoint=False)
        add(sf, rng.uniform(-1, 1, len(t_sh)) * np.exp(-t_sh * 55) + 0.5 * np.sin(2 * np.pi * 2800 * t_sh) * np.exp(-t_sh * 70), 0.62)

    # S04 (`f 355..510`): Dizzy thud (`f 360`), dual snap (`f 383`), 2.6 Mach boom + glass shatter (`f 410`)!
    t_td = np.linspace(0, 0.24, int(0.24 * SR), endpoint=False)
    add(360, np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t_td * 12) + 42) / SR) * np.exp(-t_td * 10), 0.54)
    add(383, np.sin(2 * np.pi * 2100 * t_ck) * np.exp(-t_ck * 85), 0.56)
    t_mb = np.linspace(0, 2.8, int(2.8 * SR), endpoint=False)
    boom = np.sin(2 * np.pi * np.cumsum(210 * np.exp(-t_mb * 7.5) + 34) / SR) * np.exp(-t_mb * 3.0)
    typhoon = np.convolve(rng.uniform(-1, 1, len(t_mb)), np.ones(12) / 12.0, mode='same') * np.minimum(1.0, t_mb / 0.12) * np.exp(-t_mb * 0.45)
    add(410, 0.65 * boom + 0.48 * typhoon, 0.62)
    t_gl = np.linspace(0, 0.42, int(0.42 * SR), endpoint=False)
    add(424, (0.4 * np.sin(2 * np.pi * 3800 * t_gl) + 0.35 * np.sin(2 * np.pi * 5400 * t_gl) + 0.5 * rng.uniform(-1, 1, len(t_gl))) * np.exp(-t_gl * 11.0), 0.40, pan=0.35)

    # S05 (`f 511..582`): Q-SUV massive floor-cracking SLAM (`f 522`) + 2 turbo rev bursts (`f 536`, `f 562`)!
    t_sm = np.linspace(0, 0.52, int(0.52 * SR), endpoint=False)
    add(522, np.sin(2 * np.pi * np.cumsum(165 * np.exp(-t_sm * 9.0) + 30) / SR) * np.exp(-t_sm * 5.2) + 0.45 * rng.uniform(-1, 1, len(t_sm)) * np.exp(-t_sm * 16.0), 0.64)
    for rf in (536, 562):
        t_rv = np.linspace(0, 0.48, int(0.48 * SR), endpoint=False)
        f_rv = 95.0 + 185.0 * np.sin(np.pi * t_rv / 0.48)
        add(rf, (0.55 * np.sin(2 * np.pi * np.cumsum(f_rv) / SR) + 0.30 * np.sin(2 * np.pi * np.cumsum(f_rv * 2.0) / SR)) * np.sin(np.pi * t_rv / 0.48), 0.48)

    # S06 (`f 583..750`): Battery drain blips -> dead droop -> ZAP (`f 664`) -> 5 city blackout THUDs -> game disconnect chime (`f 692`)!
    add(592, np.sin(2 * np.pi * 1850 * t_ck) * np.exp(-t_ck * 90), 0.52)
    for bf, pitch in ((596, 1520), (601, 1280), (606, 1020), (611, 760)):
        tb = np.linspace(0, 0.07, int(0.07 * SR), endpoint=False)
        add(bf, np.sin(2 * np.pi * pitch * tb) * np.exp(-tb * 28.0), 0.44)
    t_pd = np.linspace(0, 0.58, int(0.58 * SR), endpoint=False)
    add(615, np.sin(2 * np.pi * np.cumsum(680.0 * np.exp(-t_pd * 4.2) + 65.0) / SR) * np.exp(-t_pd * 3.8), 0.54)
    t_zp = np.linspace(0, 0.36, int(0.36 * SR), endpoint=False)
    add(664, (rng.uniform(-1, 1, len(t_zp)) * (0.5 + 0.5 * np.sin(2 * np.pi * 120 * t_zp)) + 0.45 * np.sin(2 * np.pi * 1900 * t_zp)) * np.exp(-t_zp * 9.5), 0.60, pan=-0.25)
    for ri, tf in enumerate((680, 694, 708, 722, 736)):
        t_th = np.linspace(0, 0.46, int(0.46 * SR), endpoint=False)
        bf = 112.0 - ri * 13.0
        add(tf, np.sin(2 * np.pi * np.cumsum(bf * np.exp(-t_th * 6.5) + 28.0) / SR) * np.exp(-t_th * 5.2) + 0.35 * rng.uniform(-1, 1, len(t_th)) * np.exp(-t_th * 45.0), 0.54 + ri * 0.03, pan=(-0.4 if ri % 2 else 0.4) if ri else 0.0)
    t_gm = np.linspace(0, 0.24, int(0.24 * SR), endpoint=False)
    add(692, (np.sin(2 * np.pi * 920 * t_gm) * (t_gm < 0.10) + np.sin(2 * np.pi * 460 * t_gm) * (t_gm >= 0.11)) * np.exp(-t_gm * 6.5), 0.52, pan=0.30)

    # S07–08 (`f 751..924`): Beefier 4m helicopter thump (`gain=0.58`) + cute tiny toy buzz (`f 850..922`)!
    t_h = np.linspace(0, 5.78, int(5.78 * SR), endpoint=False)
    chop_hz = np.minimum(11.5, 5.5 + t_h * 4.5)
    chop_env = 0.45 + 0.55 * (np.sin(2 * np.pi * np.cumsum(chop_hz) / SR) ** 2)
    wind_h = np.convolve(rng.uniform(-1, 1, len(t_h)), np.ones(24) / 24.0, mode='same')
    heli = (np.sin(2 * np.pi * 56.0 * t_h) * 0.65 + wind_h * 0.85) * chop_env * np.minimum(1.0, t_h / 0.4)
    heli[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR))
    add(751, heli, 0.58)
    t_tz = np.linspace(0, 2.3, int(2.3 * SR), endpoint=False)
    add(850, (0.6 * np.sin(2 * np.pi * 440 * t_tz) + 0.3 * np.sin(2 * np.pi * 880 * t_tz)) * np.sin(np.pi * t_tz / 2.3), 0.18, pan=0.55)

    # S09 (`f 925..1068`): STRICT 0.28s DEAD SILENCE (`f 925..933`) -> DOUBLE TITANIUM HEAD KNOCK (`f 934`, `f 946`!) -> Tiny breeze (`f 998`)!
    for kf in (934, 946):
        t_kn = np.linspace(0, 0.60, int(0.60 * SR), endpoint=False)
        knock = (
            0.60 * np.sin(2 * np.pi * 1320 * t_kn) * np.exp(-t_kn * 5.2)
            + 0.42 * np.sin(2 * np.pi * 2640 * t_kn) * np.exp(-t_kn * 7.5)
            + 0.25 * np.sin(2 * np.pi * 3960 * t_kn) * np.exp(-t_kn * 10.0)
        )
        add(kf, knock, 0.64)
    t_bz = np.linspace(0, 2.2, int(2.2 * SR), endpoint=False)
    add(998, (0.32 * np.sin(2 * np.pi * 360 * t_bz) + 0.48 * np.convolve(rng.uniform(-1, 1, len(t_bz)), np.ones(14) / 14.0, mode='same')) * np.minimum(1.0, t_bz / 0.2) * np.exp(-t_bz * 0.25), 0.22, pan=-0.20)

    def write_and_master(arr, raw_p, out_p):
        peak = float(np.max(np.abs(arr))) + 1e-6
        if peak > 0.88:
            arr = arr * (0.88 / peak)
        pcm = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
        with wave.open(str(raw_p), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm.tobytes())
        subprocess.run([
            'ffmpeg', '-y', '-v', 'error', '-i', str(raw_p),
            '-af', 'loudnorm=I=-14:TP=-1.5:LRA=8,alimiter=limit=0.84:attack=3:release=40',
            '-ar', str(SR), '-ac', '2', str(out_p),
        ], check=True)

    # 1. Master SILENT-COMEDY track
    write_and_master(bgm + sfx, AUDIO_SILENT_RAW, AUDIO_SILENT)
    print(f'[Audio V4 Silent] Wrote -14 LUFS / -1.5 dBTP -> {AUDIO_SILENT}')

    # 2. Master VOICEOVER track (smooth automatic -7 dB sidechain ducking on BGM & subtle -3.5 dB on SFX during speech!)
    vo = np.zeros((N, 2), dtype=np.float32)
    duck_env = np.ones(N, dtype=np.float32)
    manifest = json.loads(TTS_MANIFEST.read_text())
    for item in manifest:
        with wave.open(item['wav'], 'rb') as wf:
            mono = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        # Normalize each voice clip to crisp uniform broadcast presence
        rms = float(np.sqrt(np.mean(mono ** 2))) + 1e-6
        mono = mono * (0.28 / rms)
        idx = int(max(0.0, (item['frame'] - 1) / 30.0) * SR)
        m2 = min(len(mono), N - idx)
        if m2 <= 0:
            continue
        vo[idx:idx + m2, 0] += mono[:m2]
        vo[idx:idx + m2, 1] += mono[:m2]
        # Mark ducking zone with 60ms smooth ramp
        pad = int(0.06 * SR)
        d0 = max(0, idx - pad)
        d1 = min(N, idx + m2 + pad)
        duck_env[d0:d1] = np.minimum(duck_env[d0:d1], 0.44)

    # Smooth duck envelope cleanly (40ms moving average)
    win = int(0.04 * SR)
    duck_env = np.convolve(duck_env, np.ones(win) / win, mode='same')
    # Keep Shot 09 dead silence (`f 925..933`) 100% absolute zero!
    i_s0, i_s1 = int((924 / 30.0) * SR), int((933 / 30.0) * SR)
    bgm_v = bgm * duck_env[:, None]
    sfx_v = sfx * (0.68 + 0.32 * duck_env[:, None])
    mix_v = bgm_v + sfx_v + vo
    mix_v[i_s0:i_s1] = 0.0
    write_and_master(mix_v, AUDIO_VOICE_RAW, AUDIO_VOICE)
    print(f'[Audio V4 WithVoice] Wrote -14 LUFS / -1.5 dBTP -> {AUDIO_VOICE}')


WORKER_CODE = """
import json
import sys
from pathlib import Path
import bpy

jobs = json.loads(sys.argv[sys.argv.index('--') + 1])
out_dir = Path(sys.argv[sys.argv.index('--') + 2])
out_dir.mkdir(parents=True, exist_ok=True)

for blend_path, lf0, lf1, gf0 in jobs:
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    sc = bpy.context.scene
    sc.render.use_sequencer = False
    sc.render.resolution_x = 1080
    sc.render.resolution_y = 1920
    sc.render.resolution_percentage = 40
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 10
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for idx, lf in enumerate(range(lf0, lf1 + 1)):
        gf = gf0 + idx
        sc.frame_set(lf)
        sc.render.filepath = str(out_dir / f'f_{gf:04d}.png')
        bpy.ops.render.render(write_still=True)
    print(f'[DONE] {Path(blend_path).stem} -> f_{gf0:04d}..f_{gf0 + (lf1 - lf0):04d}', flush=True)
"""


def main():
    t0 = time.time()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OV_DIR.mkdir(parents=True, exist_ok=True)
    for p in RAW_DIR.glob('f_*.png'):
        p.unlink()
    for p in OV_DIR.glob('ov_*.png'):
        p.unlink()

    # Reuse unchanged V3 raw frames for S02..S08 (`V3 f 73..936` -> `V4 f 61..924`) in <0.1s!
    for v3_f in range(73, 937):
        v4_f = v3_f - 12
        shutil.copy2(V3_RAW / f'f_{v3_f:04d}.png', RAW_DIR / f'f_{v4_f:04d}.png')
    print('[V4 Raw] Copied 864 unchanged S02..S08 frames from V3!')

    # Render ONLY upgraded Shot 01 (`f 1..60`) and Shot 09 (`f 925..1068`) across 2 parallel Blender workers (~25s total!)
    wpy = SRC / '_v4_worker_tmp.py'
    wpy.write_text(WORKER_CODE)
    p1 = subprocess.Popen(['blender', '--background', '--python', str(wpy), '--', json.dumps([[str(BLEND_DIR / 'shot01_pov_wig.blend'), 1, 60, 1]]), str(RAW_DIR)])
    p2 = subprocess.Popen(['blender', '--background', '--python', str(wpy), '--', json.dumps([[str(BLEND_DIR / 'shot09_titanium_finale.blend'), 1, 144, 925]]), str(RAW_DIR)])

    # Generate all 1068 V4 Safe-Zone RGBA overlays & BOTH audio tracks IN PARALLEL!
    with ProcessPoolExecutor() as ex:
        list(ex.map(render_ov_frame, range(1, TOTAL_FRAMES + 1)))
    build_v4_audio_both()

    if p1.wait() != 0 or p2.wait() != 0:
        raise RuntimeError('V4 S01/S09 render failed!')
    wpy.unlink(missing_ok=True)

    # Mux BOTH Scheme C (WITH_VOICE) and Scheme B (SILENT_SFX) A/B comparison previews!
    for aud, out_mp4 in ((AUDIO_VOICE, OUT_VOICE), (AUDIO_SILENT, OUT_SILENT)):
        subprocess.run([
            'ffmpeg', '-y', '-v', 'warning',
            '-framerate', '30', '-i', str(RAW_DIR / 'f_%04d.png'),
            '-framerate', '30', '-i', str(OV_DIR / 'ov_%04d.png'),
            '-i', str(aud),
            '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]',
            '-map', '[v]', '-map', '2:a',
            '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
            str(out_mp4),
        ], check=True)
    shutil.copy2(OUT_VOICE, OUT_MAIN)
    print(f'[EP07 V4 35.6s WITH_VOICE + SILENT_SFX COMPLETE!] built in {time.time() - t0:.1f}s!')


if __name__ == '__main__':
    main()
