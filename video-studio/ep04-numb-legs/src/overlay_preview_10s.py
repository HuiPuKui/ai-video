"""EP04 10-Second Beat-Locked Preview Compositor & Encoder (1080x1920, 30fps).

Features:
- Beat-synced physical damped camera shake on exact musical heavy accents (f=45, 59, 89, 118, 198, 223, 255)
- Authentic Analog TV-Static Scanline Glitch burst on f=89..98 (TV-Static Legs Snap!) & f=198..204 (Noodle Drop!)
- Compact sleek top-left live bathroom timer HUD ('蹲坑 01:00 -> 03:00 -> 05:00 | 腿麻 ×32!!')
- Punchy comic popups on exact accents ('滋滋!!', '蛤?!', '啪叽!!', '纸——!!')
- Douyin + Bilibili 100% UI safe-zone kinetic 2-tone subtitles (Y=1420, max_w=840)
- Cinema S-curve contrast LUT + soft vignette + FFmpeg H.264 High CRF 18 mux with preview_10s.m4a!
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
RAW_DIR = ROOT / 'frames' / 'raw'
OUT_DIR = ROOT / 'output'
OUT_DIR.mkdir(parents=True, exist_ok=True)

TL = json.loads((SRC_DIR / 'timeline_10s.json').read_text(encoding='utf-8'))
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


# Subtle cinema S-curve + vignette
_x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
_LUT = np.clip(np.round((_x + 0.048 * np.sin(2.0 * np.pi * (_x - 0.5)) * (1.0 - (2.0 * _x - 1.0) ** 4)) * 255.0), 0, 255).astype(np.uint8)
_yy, _xx = np.ogrid[:1920, :1080]
_r2 = ((_xx - 540.0) / 560.0) ** 2 + ((_yy - 920.0) / 1040.0) ** 2
_VIG = np.clip(1.0 - 0.13 * np.maximum(0.0, _r2 - 0.48), 0.85, 1.0).astype(np.float32)[:, :, None]


def draw_rich_subtitle(draw, text_html, y_center=1420, font_size=52, max_w=840):
    parts = re.split(r'(<hl>.*?</hl>)', text_html)
    fs = font_size
    while fs >= 36:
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
    cx = 490 if total_w > 760 else 540
    x = cx - total_w / 2.0
    sx = x
    for s, _, w in tokens:
        draw.text((sx + 3, y_center + 5), s, font=fnt, fill=(0, 0, 0, 155), stroke_width=8, stroke_fill=(0, 0, 0, 155), anchor='lm')
        sx += w
    for s, is_hl, w in tokens:
        col = (253, 186, 28, 255) if is_hl else (255, 255, 255, 255)
        draw.text((x, y_center), s, font=fnt, fill=col, stroke_width=8, stroke_fill=(10, 14, 24, 255), anchor='lm')
        x += w


def get_hud_state(f):
    if f < 45:
        return ('01:00', '×2', '微微发麻', (56, 189, 248), 0.15)
    if f < 59:
        return ('03:00', '×8', '开始蚂蚁爬', (250, 204, 21), 0.35)
    if f < 89:
        return ('05:00', '×32', '还在刷最后一条', (249, 115, 22), 0.58)
    if f < 198:
        return ('05:00', '×32', '双腿变电视雪花!', (56, 189, 248), 0.72)
    return ('05:00', '×32', '面条腿当场劈叉!', (239, 68, 68), 0.95)


COMIC_POPS = [
    (89,  114, '滋滋滋!!', (56, 189, 248), 760, 620),
    (118, 144, '蛤?!',     (253, 186, 28), 770, 560),
    (198, 222, '完了!!',   (239, 68, 68),  760, 520),
    (228, 247, '手机没摔!', (74, 222, 128), 720, 600),
    (256, 298, '纸——!!',   (253, 224, 71), 760, 520),
]

IMPACT_STRENGTHS = {45: 0.35, 59: 0.45, 89: 0.95, 118: 0.55, 198: 1.00, 223: 0.92, 255: 0.50}


def compose_frame(raw_img: Image.Image, f: int) -> Image.Image:
    arr = np.asarray(raw_img.convert('RGB'), dtype=np.uint8)
    arr = np.clip(_LUT[arr].astype(np.float32) * _VIG, 0, 255).astype(np.uint8)

    # Analog TV-Static scanline edge glitch flash on f=89..98 & f=198..203!
    for g0, g1 in TL['glitch_ranges']:
        if g0 <= f <= g1:
            dt = f - g0
            inten = max(0.0, 1.0 - dt / float(g1 - g0 + 1))
            rng = np.random.default_rng(f * 997)
            # Crisp horizontal RGB glitch bars + subtle cyan static flash
            for _ in range(int(10 * inten) + 2):
                y0 = int(rng.integers(0, 1860))
                bh = int(rng.integers(10, 42))
                sh = int(rng.integers(-28, 29))
                arr[y0 : y0 + bh] = np.roll(arr[y0 : y0 + bh], sh, axis=1)
            if dt <= 2:
                flash_a = 0.22 * (1.0 - dt / 3.0)
                arr = np.clip(arr.astype(np.float32) * (1.0 - flash_a) + np.array([140, 225, 255], dtype=np.float32) * flash_a, 0, 255).astype(np.uint8)

    img = Image.fromarray(arr, 'RGB')

    # Beat-locked damped camera micro-shake!
    sx, sy = 0.0, 0.0
    for bf, strn in IMPACT_STRENGTHS.items():
        if bf <= f <= bf + 7:
            dt = f - bf
            amp = 16.0 * strn * math.exp(-dt * 0.44)
            sx += amp * math.sin(dt * 2.7 + bf)
            sy += amp * math.cos(dt * 3.1 + bf * 0.5)
    if abs(sx) > 0.4 or abs(sy) > 0.4:
        sc = 1.028
        nw, nh = int(round(1080 * sc)), int(round(1920 * sc))
        z = img.resize((nw, nh), Image.Resampling.BILINEAR)
        x0 = max(0, min(nw - 1080, int(round((nw - 1080) * 0.5 + sx))))
        y0 = max(0, min(nh - 1920, int(round((nh - 1920) * 0.5 + sy))))
        img = z.crop((x0, y0, x0 + 1080, y0 + 1920))

    img = img.convert('RGBA')
    ov = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # 1. Compact Top-Left Sleek Bathroom Timer + Numbness Multiplier HUD (Y=145..320, 100% Douyin safe!)
    t_str, mult_str, desc, col_rgb, heat = get_hud_state(f)
    dr.rounded_rectangle((46, 146, 462, 316), radius=24, fill=(10, 16, 30, 188), outline=(col_rgb[0], col_rgb[1], col_rgb[2], 215), width=3)
    dr.text((70, 174), f'蹲坑计时  {t_str}', font=get_font(28), fill=(226, 232, 240, 255), anchor='lm')
    dr.text((70, 228), f'腿麻 {mult_str}', font=get_font(50), fill=(col_rgb[0], col_rgb[1], col_rgb[2], 255), stroke_width=4, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((70, 276), desc, font=get_font(24), fill=(255, 255, 255, 240), anchor='lm')
    # Live heat bar
    bw = int(368 * heat)
    dr.rounded_rectangle((70, 298, 70 + max(18, bw), 305), radius=4, fill=(col_rgb[0], col_rgb[1], col_rgb[2], 245))

    # 2. Beat-Synced Comic Onomatopoeia Popups
    for f0, f1, txt, rgb, px, py in COMIC_POPS:
        if f0 <= f <= f1:
            dt = f - f0
            sc = ease_out_back(min(1.0, dt / 4.0))
            fade = 1.0 if f < f1 - 4 else max(0.0, (f1 - f) / 4.0)
            a = int(255 * fade)
            dr.text((px, int(py - dt * 1.4)), txt, font=get_font(max(22, int(56 * sc))), fill=(rgb[0], rgb[1], rgb[2], a), stroke_width=8, stroke_fill=(10, 14, 24, a), anchor='mm')

    # 3. Kinetic Safe-Zone Subtitles (Y=1420)
    active_sub = None
    sub_dt = 99
    for ev in TL['subs']:
        if ev['frame'] <= f <= ev['end_frame']:
            active_sub = ev['text']
            sub_dt = f - ev['frame']
    if active_sub:
        pk = 1.0 if sub_dt >= 4 else (0.90 + 0.10 * ease_out_back(sub_dt / 4.0))
        draw_rich_subtitle(dr, active_sub, y_center=1420, font_size=int(round(52 * pk)), max_w=840)

    return Image.alpha_composite(img, ov).convert('RGB')


def main():
    out_mp4 = OUT_DIR / 'ep04_preview_10s_9x16.mp4'
    audio_p = ROOT / 'audio' / 'preview_10s.m4a'
    cmd = [
        'ffmpeg', '-y',
        '-f', 'rawvideo', '-vcodec', 'rawvideo',
        '-s', '1080x1920', '-pix_fmt', 'rgb24', '-r', '30',
        '-i', '-', '-i', str(audio_p),
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        '-c:a', 'copy', '-shortest',
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(300):
        raw_p = RAW_DIR / f'f_{f:04d}.png'
        im = Image.open(raw_p)
        comp = compose_frame(im, f)
        proc.stdin.write(comp.tobytes())
        if f % 60 == 0:
            print(f'Encoding EP04 10s frame {f}/300...', flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError('FFmpeg failed!')
    print(f'EP04 10S PREVIEW READY: {out_mp4}')


if __name__ == '__main__':
    main()
