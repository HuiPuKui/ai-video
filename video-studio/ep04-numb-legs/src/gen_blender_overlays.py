#!/usr/bin/env python3
"""Generate lightweight half-res transparent RGBA overlay PNG sequences (9x16: 540x960, 16x9: 960x540)
for real-time 30fps WYSIWYG HUD + Speech Bubbles + Comic Pops + Subtitles INSIDE Blender!
"""
import argparse
import concurrent.futures
import json
import math
import os
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / 'src'
TL = json.loads((SRC_DIR / 'timeline_full.json').read_text(encoding='utf-8'))
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'
HUD_STAGES = TL['hud_stages']
_FONTS = {}


def get_font(sz):
    k = max(8, int(sz))
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(FONT_BOLD, size=k, index=2)
    return _FONTS[k]


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    return 1.0 + 2.70158 * ((t - 1.0) ** 3) + 1.70158 * ((t - 1.0) ** 2)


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


def map_pos_half(x9, y9, aspect):
    if aspect == '9x16':
        return int(x9 * 0.5), int(y9 * 0.5)
    x16 = int(round(960.0 + (x9 - 540.0) * 1.18))
    y16 = int(round(540.0 + (y9 - 960.0) * 0.5625))
    x16 = max(260, min(1660, x16))
    y16 = max(160, min(850, y16))
    return int(x16 * 0.5), int(y16 * 0.5)


def render_overlay_frame(args_pair):
    f, aspect, out_dir = args_pair
    W, H = (540, 960) if aspect == '9x16' else (960, 540)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # 1. Top-Left HUD + persistent RED 1% Battery
    swipe_lbl, mult_str, desc, col_rgb, heat = get_hud_state(f)
    hud_bump = 0
    for sf in TL['swipe_frames']:
        if sf <= f <= sf + 5:
            hud_bump = int(round(3.0 * math.sin((f - sf) / 5.0 * math.pi)))

    if aspect == '9x16':
        hx0, hy0, hx1, hy1 = 21, 68 - hud_bump, 240, 160 - hud_bump
        m_fs = 24 if len(mult_str) >= 5 else 26
    else:
        hx0, hy0, hx1, hy1 = 23, 18 - hud_bump, 232, 105 - hud_bump
        m_fs = 22 if len(mult_str) >= 5 else 24

    dr.rounded_rectangle((hx0, hy0, hx1, hy1), radius=11, fill=(10, 16, 30, 198), outline=(col_rgb[0], col_rgb[1], col_rgb[2], 228), width=2)
    dr.text((hx0 + 12, hy0 + 14), swipe_lbl, font=get_font(12 if aspect == '16x9' else 13), fill=(226, 232, 240, 255), anchor='lm')
    bx1, bx0, by0, by1 = hx1 - 9, hx1 - 78, hy0 + 6, hy0 + 23
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=5, fill=(220, 38, 38, 240), outline=(255, 255, 255, 225), width=1)
    dr.polygon([(bx0 + 9, by0 + 3), (bx0 + 5, by0 + 9), (bx0 + 8, by0 + 9), (bx0 + 7, by0 + 14), (bx0 + 12, by0 + 7), (bx0 + 8, by0 + 7)], fill=(253, 224, 71, 255))
    dr.text((bx0 + 15, (by0 + by1) // 2), '电量 1%', font=get_font(10), fill=(255, 255, 255, 255), anchor='lm')

    dr.text((hx0 + 12, hy0 + (42 if aspect == '16x9' else 44)), f'腿麻 {mult_str}', font=get_font(m_fs), fill=(col_rgb[0], col_rgb[1], col_rgb[2], 255), stroke_width=2, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((hx0 + 12, hy0 + (67 if aspect == '16x9' else 70)), desc, font=get_font(11 if aspect == '16x9' else 12), fill=(255, 255, 255, 245), anchor='lm')
    bar_w = (hx1 - hx0) - 24
    bar_y = hy1 - 9
    dr.rounded_rectangle((hx0 + 12, bar_y, hx0 + 12 + bar_w, bar_y + 4), radius=2, fill=(30, 41, 59, 210))
    dr.rounded_rectangle((hx0 + 12, bar_y, hx0 + 12 + max(9, int(bar_w * heat)), bar_y + 4), radius=2, fill=(col_rgb[0], col_rgb[1], col_rgb[2], 250))

    # 2. Top-Right Location Pill
    loc_str = get_location(f)
    f_loc = get_font(12 if aspect == '16x9' else 13)
    lbb = dr.textbbox((0, 0), loc_str, font=f_loc)
    lw = lbb[2] - lbb[0]
    lx1 = W - 22
    lx0 = lx1 - lw - 33
    ly0 = 21 if aspect == '16x9' else 73
    ly1 = ly0 + 25
    dr.rounded_rectangle((lx0, ly0, lx1, ly1), radius=11, fill=(10, 16, 30, 194), outline=(56, 189, 248, 215), width=1)
    px_c, py_c = lx0 + 12, (ly0 + ly1) // 2 - 1
    dr.ellipse((px_c - 4, py_c - 5, px_c + 4, py_c + 3), fill=(56, 189, 248, 255))
    dr.polygon([(px_c - 3, py_c + 1), (px_c + 3, py_c + 1), (px_c, py_c + 6)], fill=(56, 189, 248, 255))
    dr.text((lx0 + 22, (ly0 + ly1) // 2), loc_str, font=f_loc, fill=(248, 250, 252, 255), anchor='lm')

    # 3. Speech Bubbles
    for b in TL['bubbles']:
        if b['f0'] <= f <= b['f1']:
            dt = f - b['f0']
            sc = ease_out_back(min(1.0, dt / 5.0))
            fade = 1.0 if f < b['f1'] - 3 else max(0.0, (b['f1'] - f) / 3.0)
            alpha = int(255 * fade)
            if sc > 0.15 and alpha > 5:
                cx, cy = map_pos_half(b['x'], b['y'] - dt * 0.5, aspect)
                fnt = get_font(max(10, int((16 if aspect == '16x9' else 17) * sc)))
                bb = dr.textbbox((0, 0), b['text'], font=fnt)
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                px, py = int(13 * sc), int(8 * sc)
                x0, y0, x1, y1 = cx - tw // 2 - px, cy - th // 2 - py, cx + tw // 2 + px, cy + th // 2 + py
                dr.rounded_rectangle((x0, y0, x1, y1), radius=int(12 * sc), fill=(255, 255, 255, alpha), outline=(15, 23, 42, alpha), width=2)
                tail = b.get('tail', 'left')
                if tail == 'left':
                    tx = x0 + int(17 * sc)
                    pts = [(tx, y1 - 2), (tx - int(11 * sc), y1 + int(11 * sc)), (tx + int(11 * sc), y1 - 2)]
                    dr.polygon(pts, fill=(255, 255, 255, alpha))
                elif tail == 'right':
                    tx = x1 - int(17 * sc)
                    pts = [(tx - int(11 * sc), y1 - 2), (tx + int(11 * sc), y1 + int(11 * sc)), (tx, y1 - 2)]
                    dr.polygon(pts, fill=(255, 255, 255, alpha))
                dr.text((cx, cy), b['text'], font=fnt, fill=(15, 23, 42, alpha), anchor='mm')

    # 4. Beat-Synced Comic Onomatopoeia Popups
    for cp in TL['comic_pops']:
        if cp['f0'] <= f <= cp['f1']:
            dt = f - cp['f0']
            sc = ease_out_back(min(1.0, dt / 4.0))
            fade = 1.0 if f < cp['f1'] - 4 else max(0.0, (cp['f1'] - f) / 4.0)
            a = int(255 * fade)
            rgb = cp['rgb']
            cx, cy = map_pos_half(cp['x'], cp['y'] - dt * 1.2, aspect)
            base_fs = 26 if aspect == '16x9' else 28
            dr.text((cx, cy), cp['text'], font=get_font(max(12, int(base_fs * sc))), fill=(rgb[0], rgb[1], rgb[2], a), stroke_width=4, stroke_fill=(10, 14, 24, a), anchor='mm')

    # 5. Opening Interactive Comment-Hook Pill (f=6..55, sits cleanly above subtitle!)
    cta = TL.get('opening_cta')
    if cta and cta['f0'] <= f <= cta['f1']:
        dt = f - cta['f0']
        sc = ease_out_back(min(1.0, dt / 5.0))
        fade = 1.0 if f < cta['f1'] - 4 else max(0.0, (cta['f1'] - f) / 4.0)
        a = int(255 * fade)
        if sc > 0.2 and a > 5:
            fnt = get_font(max(10, int((14 if aspect == '16x9' else 15) * sc)))
            txt = cta['text']
            bb = dr.textbbox((0, 0), txt, font=fnt)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            cx = W // 2
            cy = 448 if aspect == '16x9' else 674
            px, py = int(14 * sc), int(6 * sc)
            x0, y0, x1, y1 = int(cx - tw / 2 - px - 7 * sc), int(cy - th / 2 - py), int(cx + tw / 2 + px), int(cy + th / 2 + py)
            dr.rounded_rectangle((x0, y0, x1, y1), radius=int(12 * sc), fill=(220, 38, 38, int(a * 0.92)), outline=(254, 240, 138, a), width=2)
            ic_x, ic_y, r_ic = int(x0 + 11 * sc), cy, max(2, int(4 * sc))
            dr.ellipse((ic_x - r_ic, ic_y - r_ic, ic_x + r_ic, ic_y + r_ic), fill=(254, 240, 138, a))
            dr.text((cx + int(5 * sc), cy), txt, font=fnt, fill=(255, 255, 255, a), anchor='mm')

    # 6. Safe-Zone 2-Tone Subtitles
    active_sub, sub_dt = None, 99
    for ev in TL['subs']:
        if ev['f0'] <= f <= ev['f1']:
            active_sub = ev['text']
            sub_dt = f - ev['f0']
    if active_sub:
        pk = 1.0 if sub_dt >= 4 else (0.90 + 0.10 * ease_out_back(sub_dt / 4.0))
        extra = 2 if f >= 2118 else 0
        parts = re.split(r'(<hl>.*?</hl>)', active_sub)
        fs = int(round(((23 if aspect == '16x9' else 24) + extra) * pk))
        max_w = 740 if aspect == '16x9' else 440
        while fs >= 14:
            fnt = get_font(fs)
            tokens, total_w = [], 0
            for p in parts:
                if not p:
                    continue
                is_hl = p.startswith('<hl>') and p.endswith('</hl>')
                s = p[4:-5] if is_hl else p
                bb = dr.textbbox((0, 0), s, font=fnt, stroke_width=3)
                w = bb[2] - bb[0]
                tokens.append((s, is_hl, w))
                total_w += w
            if total_w <= max_w:
                break
            fs -= 1
        yc = 487 if aspect == '16x9' else 718
        x = (W // 2) - total_w / 2.0
        dr.rounded_rectangle((int(x - 14), int(yc - fs * 0.75 - 4), int(x + total_w + 14), int(yc + fs * 0.75 + 4)), radius=10, fill=(10, 15, 28, 160))
        for s, is_hl, w in tokens:
            col = (253, 200, 36, 255) if is_hl else (255, 255, 255, 255)
            dr.text((x, yc), s, font=fnt, fill=col, stroke_width=3, stroke_fill=(10, 14, 24, 255), anchor='lm')
            x += w

    ov.save(out_dir / f'ov_{f:04d}.png', compress_level=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--aspect', choices=['9x16', '16x9', 'both'], default='both')
    args = ap.parse_args()
    total = TL['total_frames']
    n_workers = min(8, os.cpu_count() or 4)
    aspects = ['9x16', '16x9'] if args.aspect == 'both' else [args.aspect]
    for asp in aspects:
        out_dir = ROOT / 'frames' / f'preview_ov_{asp}'
        out_dir.mkdir(parents=True, exist_ok=True)
        with concurrent.futures.ProcessPoolExecutor(max_workers=n_workers) as ex:
            list(ex.map(render_overlay_frame, [(f, asp, out_dir) for f in range(total)], chunksize=32))
        print(f'Generated {total} transparent Blender overlay frames in {out_dir}!', flush=True)


if __name__ == '__main__':
    main()
