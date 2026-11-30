#!/usr/bin/env python3
"""EP04 Full 74.2s Dual-Aspect Cinema Compositor & H.264 Encoder (9:16 1080x1920 & 16:9 1920x1080, 30fps, 2226 frames).

Features:
- Reads `src/timeline_full.json` + mastered 0-VO orchestral/SFX audio `audio/ep04_full_master.m4a`.
- Top-Left Live Telemetry HUD: Swipe count + Numbness multiplier (x1 -> x2 -> ... -> x2.6亿 -> x0 -> x2!!) + persistent RED '电量 1%' Easter egg with vector lightning bolt (ZERO emoji tofu!).
- Top-Right Location Pill with crisp vector cyan GPS pin (`404 寝室` -> `宿舍楼梯间` -> `校园操场` -> `校门口` -> `城市大道` -> `平流层上空` -> `近地轨道` -> `国际空间站` -> `404 地板`).
- Expressive Manga Speech Bubbles (`tail='left'` & `tail='right'`) + Beat-Synced Comic Onomatopoeia Popups.
- Analog TV-Static RGB scanline glitch bursts + cyan impact flash on exact swipe/shock frames.
- Beat-locked damped camera micro-shake on every heavy downbeat / slam / coda cymbal crash.
- 2-tone kinetic safe-zone subtitles + cinema AgX S-curve LUT + soft vignette.
- Generates a 12-panel final audit contact sheet (`frames/ep04_audit_{aspect}.jpg`) for visual QA!
"""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / 'src'
OUT_DIR = ROOT / 'output'
OUT_DIR.mkdir(parents=True, exist_ok=True)

TL = json.loads((SRC_DIR / 'timeline_full.json').read_text(encoding='utf-8'))
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'
_FONTS = {}

# Subtle cinema S-curve polish LUT
_x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
_LUT = np.clip(
    np.round((_x + 0.042 * np.sin(2.0 * np.pi * (_x - 0.5)) * (1.0 - (2.0 * _x - 1.0) ** 4)) * 255.0),
    0, 255,
).astype(np.uint8)

IMPACT_STRENGTHS = {int(k): float(v) for k, v in TL['impact_frames'].items()}
HUD_STAGES = TL['hud_stages']


def get_font(sz, bold=True):
    k = (int(sz), bold)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(FONT_BOLD, size=int(sz), index=2 if bold else 0)
    return _FONTS[k]


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def make_vignette(w, h):
    yy, xx = np.ogrid[:h, :w]
    r2 = ((xx - w * 0.5) / (w * 0.53)) ** 2 + ((yy - h * 0.48) / (h * 0.56)) ** 2
    return np.clip(1.0 - 0.11 * np.maximum(0.0, r2 - 0.52), 0.87, 1.0).astype(np.float32)[:, :, None]


def get_hud_state(f):
    cur = HUD_STAGES[0]
    for st in HUD_STAGES:
        if f >= st[0]:
            cur = st
        else:
            break
    return cur[1], cur[2], cur[3], tuple(cur[4]), float(cur[5])


def get_location(f):
    for sh in TL['shots']:
        if sh['f0'] <= f <= sh['f1']:
            return sh['location']
    return '404 寝室'


def map_pos(x9, y9, aspect):
    if aspect == '9x16':
        return int(x9), int(y9)
    # Native 1920x1080 widescreen mapping aligned with VERTICAL-fit camera!
    x16 = int(round(960.0 + (x9 - 540.0) * 1.18))
    y16 = int(round(540.0 + (y9 - 960.0) * 0.5625))
    return max(260, min(1660, x16)), max(160, min(850, y16))


def draw_speech_bubble(dr, text, cx, cy, sc=1.0, alpha=255, tail='left', base_fs=34):
    if sc <= 0.15 or alpha <= 5:
        return
    fnt = get_font(max(18, int(base_fs * sc)))
    bb = dr.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(26 * sc), int(16 * sc)
    x0 = int(cx - tw / 2 - pad_x)
    y0 = int(cy - th / 2 - pad_y)
    x1 = int(cx + tw / 2 + pad_x)
    y1 = int(cy + th / 2 + pad_y)
    # Soft drop shadow
    dr.rounded_rectangle((x0 + 4, y0 + 6, x1 + 4, y1 + 6), radius=int(24 * sc), fill=(8, 12, 24, int(alpha * 0.42)))
    # Crisp white speech pill with dark comic outline
    dr.rounded_rectangle((x0, y0, x1, y1), radius=int(24 * sc), fill=(255, 255, 255, alpha), outline=(15, 23, 42, alpha), width=4)
    if tail == 'left':
        tx = x0 + int(34 * sc)
        pts = [(tx, y1 - 3), (tx - int(22 * sc), y1 + int(22 * sc)), (tx + int(22 * sc), y1 - 3)]
        dr.polygon(pts, fill=(255, 255, 255, alpha))
        dr.line([pts[0], pts[1], pts[2]], fill=(15, 23, 42, alpha), width=4)
    elif tail == 'right':
        tx = x1 - int(34 * sc)
        pts = [(tx - int(22 * sc), y1 - 3), (tx + int(22 * sc), y1 + int(22 * sc)), (tx, y1 - 3)]
        dr.polygon(pts, fill=(255, 255, 255, alpha))
        dr.line([pts[0], pts[1], pts[2]], fill=(15, 23, 42, alpha), width=4)
    dr.text((cx, cy), text, font=fnt, fill=(15, 23, 42, alpha), anchor='mm')


def draw_rich_subtitle(draw, text_html, cx, y_center, font_size=48, max_w=880):
    parts = re.split(r'(<hl>.*?</hl>)', text_html)
    fs = font_size
    while fs >= 30:
        fnt = get_font(fs)
        tokens, total_w = [], 0
        for p in parts:
            if not p:
                continue
            is_hl = p.startswith('<hl>') and p.endswith('</hl>')
            s = p[4:-5] if is_hl else p
            bb = draw.textbbox((0, 0), s, font=fnt, stroke_width=7)
            w = bb[2] - bb[0]
            tokens.append((s, is_hl, w))
            total_w += w
        if total_w <= max_w:
            break
        fs -= 2
    x = cx - total_w / 2.0
    pad_x, pad_y = 28, 15
    draw.rounded_rectangle(
        (int(x - pad_x), int(y_center - fs * 0.72 - pad_y * 0.5), int(x + total_w + pad_x), int(y_center + fs * 0.72 + pad_y * 0.5)),
        radius=20,
        fill=(10, 15, 28, 156),
    )
    sx = x
    for s, _, w in tokens:
        draw.text((sx + 2, y_center + 4), s, font=fnt, fill=(0, 0, 0, 160), stroke_width=7, stroke_fill=(0, 0, 0, 160), anchor='lm')
        sx += w
    for s, is_hl, w in tokens:
        col = (253, 200, 36, 255) if is_hl else (255, 255, 255, 255)
        draw.text((x, y_center), s, font=fnt, fill=col, stroke_width=7, stroke_fill=(10, 14, 24, 255), anchor='lm')
        x += w


def compose_frame(raw_img: Image.Image, f: int, aspect: str, vig: np.ndarray) -> Image.Image:
    W, H = (1080, 1920) if aspect == '9x16' else (1920, 1080)
    arr = np.asarray(raw_img.convert('RGB'), dtype=np.uint8)
    arr = np.clip(_LUT[arr].astype(np.float32) * vig, 0, 255).astype(np.uint8)

    # Analog TV-Static scanline RGB glitch burst on exact swipe & shock frames!
    for g0, g1 in TL['glitch_ranges']:
        if g0 <= f <= g1:
            dt = f - g0
            inten = max(0.0, 1.0 - dt / float(g1 - g0 + 1))
            rng = np.random.default_rng(f * 1013 + 7)
            for _ in range(int(12 * inten) + 3):
                y0 = int(rng.integers(0, H - 45))
                bh = int(rng.integers(8, 38))
                sh = int(rng.integers(-32, 33))
                arr[y0 : y0 + bh] = np.roll(arr[y0 : y0 + bh], sh, axis=1)
            if dt <= 2:
                flash_a = (0.30 if g0 in (398, 1259, 2077) else 0.18) * (1.0 - dt / 3.0)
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
            amp = (18.0 if aspect == '9x16' else 14.0) * strn * math.exp(-dt * 0.42)
            sx += amp * math.sin(dt * 2.8 + bf)
            sy += amp * math.cos(dt * 3.2 + bf * 0.5)
    if abs(sx) > 0.35 or abs(sy) > 0.35:
        sc = 1.030
        nw, nh = int(round(W * sc)), int(round(H * sc))
        z = img.resize((nw, nh), Image.Resampling.BILINEAR)
        x0 = max(0, min(nw - W, int(round((nw - W) * 0.5 + sx))))
        y0 = max(0, min(nh - H, int(round((nh - H) * 0.5 + sy))))
        img = z.crop((x0, y0, x0 + W, y0 + H))

    img = img.convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # 1. Top-Left Viral Telemetry HUD (responsive for 9:16 & 16:9!)
    swipe_lbl, mult_str, desc, col_rgb, heat = get_hud_state(f)
    hud_bump = 0
    for sf in TL['swipe_frames']:
        if sf <= f <= sf + 5:
            hud_bump = int(round(6.0 * math.sin((f - sf) / 5.0 * math.pi)))

    if aspect == '9x16':
        hx0, hy0, hx1, hy1 = 42, 136 - hud_bump, 480, 320 - hud_bump
        m_fs = 48 if len(mult_str) >= 5 else 52
    else:
        hx0, hy0, hx1, hy1 = 46, 36 - hud_bump, 464, 210 - hud_bump
        m_fs = 44 if len(mult_str) >= 5 else 48

    dr.rounded_rectangle(
        (hx0, hy0, hx1, hy1),
        radius=22, fill=(10, 16, 30, 198),
        outline=(col_rgb[0], col_rgb[1], col_rgb[2], 228), width=3,
    )
    dr.text((hx0 + 24, hy0 + 28), swipe_lbl, font=get_font(24 if aspect == '16x9' else 26), fill=(226, 232, 240, 255), anchor='lm')
    # Persistent RED '电量 1%' Easter-Egg Pill with crisp vector lightning bolt!
    bx1 = hx1 - 18
    bx0 = bx1 - 138
    by0, by1 = hy0 + 12, hy0 + 46
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=10, fill=(220, 38, 38, 240), outline=(255, 255, 255, 225), width=2)
    dr.polygon([(bx0 + 18, by0 + 7), (bx0 + 11, by0 + 18), (bx0 + 17, by0 + 18), (bx0 + 14, by0 + 27), (bx0 + 23, by0 + 15), (bx0 + 17, by0 + 15)], fill=(253, 224, 71, 255))
    dr.text((bx0 + 30, (by0 + by1) // 2), '电量 1%', font=get_font(19), fill=(255, 255, 255, 255), anchor='lm')

    dr.text((hx0 + 24, hy0 + (84 if aspect == '16x9' else 88)), f'腿麻 {mult_str}', font=get_font(m_fs), fill=(col_rgb[0], col_rgb[1], col_rgb[2], 255), stroke_width=4, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((hx0 + 24, hy0 + (134 if aspect == '16x9' else 140)), desc, font=get_font(22 if aspect == '16x9' else 24), fill=(255, 255, 255, 245), anchor='lm')
    bar_w = (hx1 - hx0) - 48
    bar_y = hy1 - 18
    dr.rounded_rectangle((hx0 + 24, bar_y, hx0 + 24 + bar_w, bar_y + 9), radius=4, fill=(30, 41, 59, 210))
    dr.rounded_rectangle((hx0 + 24, bar_y, hx0 + 24 + max(18, int(bar_w * heat)), bar_y + 9), radius=4, fill=(col_rgb[0], col_rgb[1], col_rgb[2], 250))

    # 2. Top-Right Location Pill with crisp vector cyan GPS pin!
    loc_str = get_location(f)
    f_loc = get_font(24 if aspect == '16x9' else 26)
    lbb = dr.textbbox((0, 0), loc_str, font=f_loc)
    lw = lbb[2] - lbb[0]
    lx1 = W - 44
    lx0 = lx1 - lw - 66
    ly0 = 42 if aspect == '16x9' else 146
    ly1 = ly0 + 50
    dr.rounded_rectangle((lx0, ly0, lx1, ly1), radius=22, fill=(10, 16, 30, 194), outline=(56, 189, 248, 215), width=2)
    px_c, py_c = lx0 + 25, (ly0 + ly1) // 2 - 2
    dr.ellipse((px_c - 8, py_c - 10, px_c + 8, py_c + 6), fill=(56, 189, 248, 255))
    dr.polygon([(px_c - 6, py_c + 3), (px_c + 6, py_c + 3), (px_c, py_c + 13)], fill=(56, 189, 248, 255))
    dr.ellipse((px_c - 3, py_c - 5, px_c + 3, py_c + 1), fill=(10, 16, 30, 255))
    dr.text((lx0 + 44, (ly0 + ly1) // 2), loc_str, font=f_loc, fill=(248, 250, 252, 255), anchor='lm')

    # 3. Expressive Comic Speech Bubbles
    for b in TL['bubbles']:
        if b['f0'] <= f <= b['f1']:
            dt = f - b['f0']
            sc = ease_out_back(min(1.0, dt / 5.0))
            fade = 1.0 if f < b['f1'] - 3 else max(0.0, (b['f1'] - f) / 3.0)
            bx, by = map_pos(b['x'], b['y'], aspect)
            draw_speech_bubble(
                dr, b['text'], bx, int(by - dt * 0.5),
                sc=sc, alpha=int(255 * fade), tail=b.get('tail', 'left'),
                base_fs=32 if aspect == '16x9' else 34,
            )

    # 4. Beat-Synced Comic Onomatopoeia Popups
    for cp in TL['comic_pops']:
        if cp['f0'] <= f <= cp['f1']:
            dt = f - cp['f0']
            sc = ease_out_back(min(1.0, dt / 4.0))
            fade = 1.0 if f < cp['f1'] - 4 else max(0.0, (cp['f1'] - f) / 4.0)
            a = int(255 * fade)
            rgb = cp['rgb']
            cx, cy = map_pos(cp['x'], cp['y'], aspect)
            base_fs = 52 if aspect == '16x9' else 56
            dr.text(
                (cx, int(cy - dt * 1.2)),
                cp['text'],
                font=get_font(max(22, int(base_fs * sc))),
                fill=(rgb[0], rgb[1], rgb[2], a),
                stroke_width=8, stroke_fill=(10, 14, 24, a),
                anchor='mm',
            )

    # 5. Opening Interactive Comment-Hook Pill (f=6..55, sits cleanly above subtitle!)
    cta = TL.get('opening_cta')
    if cta and cta['f0'] <= f <= cta['f1']:
        dt = f - cta['f0']
        sc = ease_out_back(min(1.0, dt / 5.0))
        fade = 1.0 if f < cta['f1'] - 4 else max(0.0, (cta['f1'] - f) / 4.0)
        a = int(255 * fade)
        if sc > 0.2 and a > 5:
            fnt = get_font(max(18, int((28 if aspect == '16x9' else 30) * sc)))
            txt = cta['text']
            bb = dr.textbbox((0, 0), txt, font=fnt)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            cx = W // 2
            cy = 896 if aspect == '16x9' else 1348
            px, py = int(28 * sc), int(12 * sc)
            x0, y0, x1, y1 = int(cx - tw / 2 - px - 14 * sc), int(cy - th / 2 - py), int(cx + tw / 2 + px), int(cy + th / 2 + py)
            dr.rounded_rectangle((x0, y0, x1, y1), radius=int(24 * sc), fill=(220, 38, 38, int(a * 0.92)), outline=(254, 240, 138, a), width=3)
            # Crisp vector comment-dot icon on left (ZERO emoji tofu!)
            ic_x, ic_y, r_ic = int(x0 + 22 * sc), cy, max(4, int(8 * sc))
            dr.ellipse((ic_x - r_ic, ic_y - r_ic, ic_x + r_ic, ic_y + r_ic), fill=(254, 240, 138, a))
            dr.text((cx + int(10 * sc), cy), txt, font=fnt, fill=(255, 255, 255, a), anchor='mm')

    # 6. Kinetic Safe-Zone Subtitles
    active_sub, sub_dt = None, 99
    for ev in TL['subs']:
        if ev['f0'] <= f <= ev['f1']:
            active_sub = ev['text']
            sub_dt = f - ev['f0']
    if active_sub:
        pk = 1.0 if sub_dt >= 4 else (0.90 + 0.10 * ease_out_back(sub_dt / 4.0))
        extra = 4 if f >= 2118 else 0
        if aspect == '9x16':
            draw_rich_subtitle(dr, active_sub, cx=540, y_center=1435, font_size=int(round((48 + extra) * pk)), max_w=880)
        else:
            draw_rich_subtitle(dr, active_sub, cx=960, y_center=974, font_size=int(round((46 + extra) * pk)), max_w=1480)

    return Image.alpha_composite(img, ov).convert('RGB')


def run_aspect(aspect: str):
    W, H = (1080, 1920) if aspect == '9x16' else (1920, 1080)
    raw_dir = ROOT / 'frames' / f'full_{aspect}'
    out_mp4 = OUT_DIR / f'ep04_numb_legs_{aspect}.mp4'
    audio_p = ROOT / 'audio' / 'ep04_full_master.m4a'
    total = TL['total_frames']
    vig = make_vignette(W, H)

    # 12 key frames spanning every single act & climax for final visual QA contact sheet!
    audit_frames = [20, 180, 360, 560, 750, 862, 984, 1110, 1355, 1588, 1710, 2178]
    audit_set = set(audit_frames)
    saved_audit = {}

    cmd = [
        'ffmpeg', '-y',
        '-f', 'rawvideo', '-vcodec', 'rawvideo',
        '-s', f'{W}x{H}', '-pix_fmt', 'rgb24', '-r', '30',
        '-i', '-', '-i', str(audio_p),
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        '-c:a', 'copy', '-shortest',
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(total):
        raw_p = raw_dir / f'f_{f:04d}.png'
        with Image.open(raw_p) as im:
            comp = compose_frame(im, f, aspect, vig)
        if f in audit_set:
            tw, th = (360, 640) if aspect == '9x16' else (480, 270)
            saved_audit[f] = comp.resize((tw, th), Image.Resampling.LANCZOS)
        proc.stdin.write(comp.tobytes())
        if f % 150 == 0 or f == total - 1:
            print(f'[Composite {aspect}] frame {f}/{total - 1}', flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f'FFmpeg failed for {aspect}!')

    # Save 3x4 (or 4x3) 12-panel final audit contact sheet!
    tw, th = (360, 640) if aspect == '9x16' else (480, 270)
    cols, rows = (4, 3)
    sheet = Image.new('RGB', (tw * cols, th * rows), (10, 14, 24))
    for idx, f in enumerate(audit_frames):
        r, c = divmod(idx, cols)
        if f in saved_audit:
            sheet.paste(saved_audit[f], (c * tw, r * th))
    audit_p = ROOT / 'frames' / f'ep04_audit_{aspect}.jpg'
    sheet.save(audit_p, quality=92)
    print(f'FINAL VIDEO READY ({aspect}): {out_mp4}')
    print(f'AUDIT SHEET READY ({aspect}): {audit_p}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--aspect', choices=['9x16', '16x9', 'both'], default='both')
    args = ap.parse_args()
    if args.aspect in ('9x16', 'both'):
        run_aspect('9x16')
    if args.aspect in ('16x9', 'both'):
        run_aspect('16x9')


if __name__ == '__main__':
    main()
