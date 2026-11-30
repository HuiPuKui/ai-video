#!/usr/bin/env python3
"""EP04 Act 1 Cinema Compositor & H.264 Encoder (1080x1920, 30fps, 427 frames / 14.23s).

Upgraded Bilibili + Douyin Viral Visual Polish:
- Top-Left Live Telemetry HUD: Swipe count + Numbness multiplier (x1 -> x2 -> x4 -> x8 -> x16!) + live status + red 1% battery badge!
- Top-Right Location Pill ('404 寝室门口' -> '404 寝室' -> '404 地板') matching top viral Bilibili What-If format!
- Clean Manga Speech Bubbles with rounded tails popping beside Xiaojiu's head!
- Analog TV-Static RGB scanline glitch bursts + cyan impact flash on exact swipe/shock accents!
- Beat-locked damped micro-shake on every heavy downbeat / knee slam / x16 overload!
- 2-tone kinetic safe-zone subtitles (Y=1430, max_w=860) + cinema S-curve contrast LUT + soft vignette!
- Generates an 8-panel final visual audit proof image (`frames/act1_final_audit.jpg`) for QA!
"""
import json
import math
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / 'src'
RAW_DIR = ROOT / 'frames' / 'act1_raw'
OUT_DIR = ROOT / 'output'
OUT_DIR.mkdir(parents=True, exist_ok=True)

TL = json.loads((SRC_DIR / 'timeline_act1.json').read_text(encoding='utf-8'))
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'
_FONTS = {}


def get_font(sz, bold=True):
    k = (int(sz), bold)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(FONT_BOLD, size=int(sz), index=2 if bold else 0)
    return _FONTS[k]


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


# Subtle cinema AgX polish LUT + soft warm-cool vignette
_x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
_LUT = np.clip(
    np.round((_x + 0.042 * np.sin(2.0 * np.pi * (_x - 0.5)) * (1.0 - (2.0 * _x - 1.0) ** 4)) * 255.0),
    0, 255,
).astype(np.uint8)
_yy, _xx = np.ogrid[:1920, :1080]
_r2 = ((_xx - 540.0) / 570.0) ** 2 + ((_yy - 920.0) / 1060.0) ** 2
_VIG = np.clip(1.0 - 0.11 * np.maximum(0.0, _r2 - 0.50), 0.87, 1.0).astype(np.float32)[:, :, None]

IMPACT_STRENGTHS = {int(k): float(v) for k, v in TL['impact_frames'].items()}


def get_hud_state(f):
    if f < 56:
        return ('初始状态', '×1', '脚底微微发麻', (148, 163, 184), 0.10)
    if f < 167:
        return ('第 1 滑', '×2', '电视雪花初现!', (56, 189, 248), 0.28)
    if f < 226:
        return ('第 2 滑', '×4', '橡皮面条腿·失衡', (250, 204, 21), 0.52)
    if f < 376:
        return ('第 3 滑', '×8', '双膝离线·当场跪地', (249, 115, 22), 0.76)
    if f < 398:
        return ('第 4 滑', '×16', '手：再来一条!', (74, 222, 128), 0.90)
    return ('第 4 滑', '×16!!', '高压电麻彻底过载!', (239, 68, 68), 1.00)


def get_location(f):
    for sh in TL['shots']:
        if sh['f0'] <= f <= sh['f1']:
            return sh['location']
    return '404 寝室'


def draw_speech_bubble(dr, text, cx, cy, sc=1.0, alpha=255, tail='left'):
    if sc <= 0.15 or alpha <= 5:
        return
    fnt = get_font(max(18, int(34 * sc)))
    bb = dr.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(26 * sc), int(16 * sc)
    x0 = int(cx - tw / 2 - pad_x)
    y0 = int(cy - th / 2 - pad_y)
    x1 = int(cx + tw / 2 + pad_x)
    y1 = int(cy + th / 2 + pad_y)
    # Soft shadow
    dr.rounded_rectangle((x0 + 4, y0 + 6, x1 + 4, y1 + 6), radius=int(24 * sc), fill=(8, 12, 24, int(alpha * 0.42)))
    # Crisp white speech pill with dark comic outline
    dr.rounded_rectangle((x0, y0, x1, y1), radius=int(24 * sc), fill=(255, 255, 255, alpha), outline=(15, 23, 42, alpha), width=4)
    # Little comic tail pointing down-left toward Xiaojiu's head
    if tail == 'left':
        tx = x0 + int(34 * sc)
        pts = [(tx, y1 - 3), (tx - int(22 * sc), y1 + int(22 * sc)), (tx + int(22 * sc), y1 - 3)]
        dr.polygon(pts, fill=(255, 255, 255, alpha))
        dr.line([pts[0], pts[1], pts[2]], fill=(15, 23, 42, alpha), width=4)
    dr.text((cx, cy), text, font=fnt, fill=(15, 23, 42, alpha), anchor='mm')


def draw_rich_subtitle(draw, text_html, y_center=1435, font_size=50, max_w=880):
    parts = re.split(r'(<hl>.*?</hl>)', text_html)
    fs = font_size
    while fs >= 34:
        fnt = get_font(fs)
        tokens, total_w = [], 0
        for p in parts:
            if not p:
                continue
            is_hl = p.startswith('<hl>') and p.endswith('</hl>')
            s = p[4:-5] if is_hl else p
            bb = draw.textbbox((0, 0), s, font=fnt, stroke_width=8)
            w = bb[2] - bb[0]
            tokens.append((s, is_hl, w))
            total_w += w
        if total_w <= max_w:
            break
        fs -= 2
    cx = 540
    x = cx - total_w / 2.0
    # Subtle dark pill backdrop for effortless readability over glossy bright dorm floor!
    pad_x, pad_y = 28, 16
    draw.rounded_rectangle(
        (int(x - pad_x), int(y_center - fs * 0.72 - pad_y * 0.5), int(x + total_w + pad_x), int(y_center + fs * 0.72 + pad_y * 0.5)),
        radius=20,
        fill=(10, 15, 28, 148),
    )
    sx = x
    for s, _, w in tokens:
        draw.text((sx + 2, y_center + 4), s, font=fnt, fill=(0, 0, 0, 155), stroke_width=7, stroke_fill=(0, 0, 0, 155), anchor='lm')
        sx += w
    for s, is_hl, w in tokens:
        col = (253, 200, 36, 255) if is_hl else (255, 255, 255, 255)
        draw.text((x, y_center), s, font=fnt, fill=col, stroke_width=7, stroke_fill=(10, 14, 24, 255), anchor='lm')
        x += w


def compose_frame(raw_img: Image.Image, f: int) -> Image.Image:
    arr = np.asarray(raw_img.convert('RGB'), dtype=np.uint8)
    arr = np.clip(_LUT[arr].astype(np.float32) * _VIG, 0, 255).astype(np.uint8)

    # Analog TV-Static scanline RGB glitch burst on exact swipe & x16 shock accents!
    for g0, g1 in TL['glitch_ranges']:
        if g0 <= f <= g1:
            dt = f - g0
            inten = max(0.0, 1.0 - dt / float(g1 - g0 + 1))
            rng = np.random.default_rng(f * 1013 + 7)
            for _ in range(int(12 * inten) + 3):
                y0 = int(rng.integers(0, 1860))
                bh = int(rng.integers(8, 38))
                sh = int(rng.integers(-30, 31))
                arr[y0 : y0 + bh] = np.roll(arr[y0 : y0 + bh], sh, axis=1)
            # Crisp subtle cyan/white static edge flash on first 3 frames
            if dt <= 2:
                flash_a = (0.28 if g0 == 398 else 0.18) * (1.0 - dt / 3.0)
                arr = np.clip(
                    arr.astype(np.float32) * (1.0 - flash_a) + np.array([120, 220, 255], dtype=np.float32) * flash_a,
                    0, 255,
                ).astype(np.uint8)

    img = Image.fromarray(arr, 'RGB')

    # Beat-locked damped camera micro-shake!
    sx, sy = 0.0, 0.0
    for bf, strn in IMPACT_STRENGTHS.items():
        if bf <= f <= bf + 8:
            dt = f - bf
            amp = 18.0 * strn * math.exp(-dt * 0.42)
            sx += amp * math.sin(dt * 2.8 + bf)
            sy += amp * math.cos(dt * 3.2 + bf * 0.5)
    if abs(sx) > 0.35 or abs(sy) > 0.35:
        sc = 1.030
        nw, nh = int(round(1080 * sc)), int(round(1920 * sc))
        z = img.resize((nw, nh), Image.Resampling.BILINEAR)
        x0 = max(0, min(nw - 1080, int(round((nw - 1080) * 0.5 + sx))))
        y0 = max(0, min(nh - 1920, int(round((nh - 1920) * 0.5 + sy))))
        img = z.crop((x0, y0, x0 + 1080, y0 + 1920))

    img = img.convert('RGBA')
    ov = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # 1. Top-Left Bilibili/Douyin Viral Telemetry HUD (Y=136..322, 100% safe zone!)
    swipe_lbl, mult_str, desc, col_rgb, heat = get_hud_state(f)
    # Pop-bounce HUD slightly on swipe frames!
    hud_bump = 0
    for sf in TL['swipe_frames']:
        if sf <= f <= sf + 5:
            hud_bump = int(round(6.0 * math.sin((f - sf) / 5.0 * math.pi)))
    dr.rounded_rectangle(
        (42, 136 - hud_bump, 474, 320 - hud_bump),
        radius=24, fill=(10, 16, 30, 196),
        outline=(col_rgb[0], col_rgb[1], col_rgb[2], 225), width=3,
    )
    dr.text((66, 166 - hud_bump), swipe_lbl, font=get_font(26), fill=(226, 232, 240, 255), anchor='lm')
    # Persistent RED '电量 1%' Easter-Egg Pill with crisp vector lightning bolt (ZERO emoji tofu boxes!)
    bx0, by0, bx1, by1 = 310, 149 - hud_bump, 452, 183 - hud_bump
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=10, fill=(220, 38, 38, 238), outline=(255, 255, 255, 225), width=2)
    # Vector battery icon + crisp '电量 1%' text
    dr.polygon([(bx0 + 18, by0 + 7), (bx0 + 11, by0 + 18), (bx0 + 17, by0 + 18), (bx0 + 14, by0 + 27), (bx0 + 23, by0 + 15), (bx0 + 17, by0 + 15)], fill=(253, 224, 71, 255))
    dr.text((bx0 + 30, (by0 + by1) // 2), '电量 1%', font=get_font(20), fill=(255, 255, 255, 255), anchor='lm')

    dr.text((66, 224 - hud_bump), f'腿麻 {mult_str}', font=get_font(52), fill=(col_rgb[0], col_rgb[1], col_rgb[2], 255), stroke_width=4, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((66, 276 - hud_bump), desc, font=get_font(24), fill=(255, 255, 255, 245), anchor='lm')
    # Live heat bar
    dr.rounded_rectangle((66, 298 - hud_bump, 448, 307 - hud_bump), radius=4, fill=(30, 41, 59, 210))
    dr.rounded_rectangle((66, 298 - hud_bump, 66 + max(20, int(382 * heat)), 307 - hud_bump), radius=4, fill=(col_rgb[0], col_rgb[1], col_rgb[2], 250))

    # 2. Top-Right Location Pill with crisp vector cyan GPS pin dot (ZERO emoji tofu!)
    loc_str = get_location(f)
    f_loc = get_font(26)
    lbb = dr.textbbox((0, 0), loc_str, font=f_loc)
    lw = lbb[2] - lbb[0]
    lx1 = 1036
    lx0 = lx1 - lw - 68
    dr.rounded_rectangle((lx0, 146, lx1, 198), radius=22, fill=(10, 16, 30, 192), outline=(56, 189, 248, 215), width=2)
    # Vector location pin
    px_c, py_c = lx0 + 26, 170
    dr.ellipse((px_c - 8, py_c - 10, px_c + 8, py_c + 6), fill=(56, 189, 248, 255))
    dr.polygon([(px_c - 6, py_c + 3), (px_c + 6, py_c + 3), (px_c, py_c + 13)], fill=(56, 189, 248, 255))
    dr.ellipse((px_c - 3, py_c - 5, px_c + 3, py_c + 1), fill=(10, 16, 30, 255))
    dr.text((lx0 + 46, 172), loc_str, font=f_loc, fill=(248, 250, 252, 255), anchor='lm')

    # 3. Expressive Comic Speech Bubbles
    for b in TL['bubbles']:
        if b['f0'] <= f <= b['f1']:
            dt = f - b['f0']
            sc = ease_out_back(min(1.0, dt / 5.0))
            fade = 1.0 if f < b['f1'] - 3 else max(0.0, (b['f1'] - f) / 3.0)
            draw_speech_bubble(dr, b['text'], b['x'], int(b['y'] - dt * 0.6), sc=sc, alpha=int(255 * fade), tail=b.get('tail', 'left'))

    # 4. Beat-Synced Comic Onomatopoeia Popups
    for cp in TL['comic_pops']:
        if cp['f0'] <= f <= cp['f1']:
            dt = f - cp['f0']
            sc = ease_out_back(min(1.0, dt / 4.0))
            fade = 1.0 if f < cp['f1'] - 4 else max(0.0, (cp['f1'] - f) / 4.0)
            a = int(255 * fade)
            rgb = cp['rgb']
            dr.text(
                (cp['x'], int(cp['y'] - dt * 1.4)),
                cp['text'],
                font=get_font(max(22, int(56 * sc))),
                fill=(rgb[0], rgb[1], rgb[2], a),
                stroke_width=8, stroke_fill=(10, 14, 24, a),
                anchor='mm',
            )

    # 5. Kinetic Safe-Zone Subtitles (Y=1435, zero overlap with Douyin/Bilibili bottom UI!)
    active_sub, sub_dt = None, 99
    for ev in TL['subs']:
        if ev['f0'] <= f <= ev['f1']:
            active_sub = ev['text']
            sub_dt = f - ev['f0']
    if active_sub:
        pk = 1.0 if sub_dt >= 4 else (0.90 + 0.10 * ease_out_back(sub_dt / 4.0))
        draw_rich_subtitle(dr, active_sub, y_center=1435, font_size=int(round(48 * pk)), max_w=880)

    return Image.alpha_composite(img, ov).convert('RGB')


def main():
    total = TL['total_frames']
    out_mp4 = OUT_DIR / 'ep04_act1_9x16.mp4'
    audio_p = ROOT / 'audio' / 'act1_mix.m4a'
    audit_frames = {18, 60, 140, 185, 236, 280, 362, 380, 390, 404}
    saved_audit = {}

    cmd = [
        'ffmpeg', '-y',
        '-f', 'rawvideo', '-vcodec', 'rawvideo',
        '-s', '1080x1920', '-pix_fmt', 'rgb24', '-r', '30',
        '-i', '-', '-i', str(audio_p),
        '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        '-c:a', 'copy', '-shortest',
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(total):
        raw_p = RAW_DIR / f'f_{f:04d}.png'
        im = Image.open(raw_p)
        comp = compose_frame(im, f)
        if f in audit_frames:
            saved_audit[f] = comp.resize((360, 640), Image.Resampling.LANCZOS)
        proc.stdin.write(comp.tobytes())
        if f % 60 == 0 or f == total - 1:
            print(f'Encoding Act 1 frame {f}/{total - 1}...', flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError('FFmpeg failed!')

    # Build 2x5 contact sheet of final composited Act 1 frames for visual QA!
    sheet = Image.new('RGB', (360 * 5, 640 * 2), (10, 14, 24))
    for idx, f in enumerate(sorted(saved_audit.keys())):
        r, c = divmod(idx, 5)
        sheet.paste(saved_audit[f], (c * 360, r * 640))
    audit_p = ROOT / 'frames' / 'act1_final_audit.jpg'
    sheet.save(audit_p, quality=92)
    print(f'ACT 1 FINAL VIDEO READY: {out_mp4}')
    print(f'AUDIT SHEET READY:       {audit_p}')


if __name__ == '__main__':
    main()
