#!/usr/bin/env python3
"""Composite 4 ultra-crisp, high-CTR, zero-dark-space EP07 covers (`16:9`, `4:3`, `3:4`, `9:16`)!
- Landscape (`16:9` 1920x1080, `4:3` 1600x1200): Clean left-side typography block over bright sunny sky + subtle
  left gradient scrim for razor-sharp contrast; Xiaojiu bald-shock + flying hair wig shines cleanly on right!
- Portrait (`3:4` 1200x1600, `9:16` 1080x1920): Centered 3-layer giant high-CTR title at top + bold punchline hook
  pill at bottom-center (never covers Xiaojiu's shocked face or flying yellow bamboo copter!).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'covers' / 'raw'
OUT_DIR = ROOT / 'covers'
OUT_DIR.mkdir(parents=True, exist_ok=True)
FONT_PATH = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def get_font(sz, bold=True):
    return ImageFont.truetype(FONT_PATH, size=int(sz), index=2 if bold else 0)


def add_subtle_scrim(im, mode='left'):
    w, h = im.size
    ov = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    if mode == 'left':
        # Subtle navy-blue readability vignette only on far left 48%
        max_x = int(w * 0.56)
        for x in range(max_x):
            a = int(118 * ((1.0 - x / max_x) ** 1.6))
            dr.line([(x, 0), (x, h)], fill=(8, 20, 48, a))
    else:
        # Subtle top & bottom gradient scrims for portrait legibility
        top_h = int(h * 0.28)
        for y in range(top_h):
            a = int(95 * ((1.0 - y / top_h) ** 1.5))
            dr.line([(0, y), (w, y)], fill=(8, 22, 54, a))
        bot_h = int(h * 0.24)
        for dy in range(bot_h):
            a = int(130 * ((dy / bot_h) ** 1.5))
            dr.line([(0, h - bot_h + dy), (w, h - bot_h + dy)], fill=(8, 16, 36, a))
    return Image.alpha_composite(im.convert('RGBA'), ov)


def draw_stroked(dr, pos, text, font, fill, stroke_fill, sw, anchor='lt', shadow_off=8):
    x, y = pos
    dr.text((x + shadow_off // 2, y + shadow_off), text, font=font, fill=(0, 0, 0, 155), stroke_width=sw + 2, stroke_fill=(0, 0, 0, 155), anchor=anchor)
    dr.text((x, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke_fill, anchor=anchor)


def build_landscape(tag):
    raw = Image.open(RAW_DIR / f'ep07_cover_raw_{tag}.png').convert('RGB')
    raw = ImageEnhance.Color(raw).enhance(1.12)
    raw = ImageEnhance.Contrast(raw).enhance(1.06)
    im = add_subtle_scrim(raw, mode='left')
    dr = ImageDraw.Draw(im)
    w, h = im.size
    sc = h / 1080.0

    x_left = int(76 * sc)

    # Layer 1: Gold-bordered series tag + red weight warning pill
    f_pill = get_font(38 * sc)
    t1 = '9.9 元物理打假 #2'
    bb1 = dr.textbbox((0, 0), t1, font=f_pill)
    pw1 = (bb1[2] - bb1[0]) + int(46 * sc)
    ph1 = int(68 * sc)
    y1 = int(138 * sc)
    dr.rounded_rectangle((x_left, y1, x_left + pw1, y1 + ph1), radius=int(18 * sc), fill=(15, 23, 42, 235), outline=(250, 204, 21, 255), width=max(3, int(4 * sc)))
    dr.text((x_left + pw1 // 2, y1 + ph1 // 2), t1, font=f_pill, fill=(254, 240, 138, 255), anchor='mm')

    t2 = '超 80 斤 = 光头'
    bb2 = dr.textbbox((0, 0), t2, font=f_pill)
    pw2 = (bb2[2] - bb2[0]) + int(42 * sc)
    x2 = x_left + pw1 + int(20 * sc)
    dr.rounded_rectangle((x2, y1, x2 + pw2, y1 + ph1), radius=int(18 * sc), fill=(220, 38, 38, 242), outline=(255, 255, 255, 245), width=max(3, int(4 * sc)))
    dr.text((x2 + pw2 // 2, y1 + ph1 // 2), t2, font=f_pill, fill=(255, 255, 255, 255), anchor='mm')

    # Layer 2: Giant Main Hook Question (2 crisp big lines on left!)
    f_main = get_font(124 * sc)
    sw = max(8, int(14 * sc))
    draw_stroked(dr, (x_left, int(265 * sc)), '戴上竹蜻蜓', f_main, (255, 255, 255, 255), (10, 18, 38, 255), sw, anchor='lt', shadow_off=int(10 * sc))
    draw_stroked(dr, (x_left, int(420 * sc)), '飞上天？', f_main, (255, 255, 255, 255), (10, 18, 38, 255), sw, anchor='lt', shadow_off=int(10 * sc))

    # Layer 3: High-CTR Bottom Yellow Punchline Banner (sized neatly to never touch Xiaojiu on 4:3!)
    f_hook = get_font((64 if tag == '4x3' else 76) * sc)
    hook_txt = '第 1 秒，头发先起飞！'
    bbh = dr.textbbox((0, 0), hook_txt, font=f_hook)
    bh_w = (bbh[2] - bbh[0]) + int(48 * sc)
    bh_h = int((108 if tag == '4x3' else 124) * sc)
    yh = int(660 * sc)
    dr.rounded_rectangle((x_left + 6, yh + 8, x_left + bh_w + 6, yh + bh_h + 8), radius=int(24 * sc), fill=(0, 0, 0, 160))
    dr.rounded_rectangle((x_left, yh, x_left + bh_w, yh + bh_h), radius=int(24 * sc), fill=(185, 28, 28, 245), outline=(254, 240, 138, 255), width=max(4, int(6 * sc)))
    draw_stroked(dr, (x_left + bh_w // 2, yh + bh_h // 2), hook_txt, f_hook, (255, 232, 72, 255), (30, 10, 10, 255), max(4, int(7 * sc)), anchor='mm', shadow_off=int(5 * sc))

    # Subtle bottom-left physics subtitle line
    f_sub = get_font(40 * sc)
    draw_stroked(dr, (x_left + int(8 * sc), int(838 * sc)), '头顶扛 20 倍大气压 · 全城跳闸实测', f_sub, (226, 232, 240, 255), (10, 18, 38, 255), max(3, int(6 * sc)), anchor='lt', shadow_off=int(4 * sc))

    out_p = OUT_DIR / f'EP07_Cover_{tag}.png'
    im.convert('RGB').save(out_p, quality=96)
    print(f'[Cover Final] Saved {out_p} ({w}x{h})')


def build_portrait(tag):
    raw = Image.open(RAW_DIR / f'ep07_cover_raw_{tag}.png').convert('RGB')
    raw = ImageEnhance.Color(raw).enhance(1.12)
    raw = ImageEnhance.Contrast(raw).enhance(1.06)
    im = add_subtle_scrim(raw, mode='portrait')
    dr = ImageDraw.Draw(im)
    w, h = im.size
    sc = w / 1080.0
    cx = w // 2

    # Layer 1: Top Series Pill + Weight Warning Pill cleanly above flying wig
    f_pill = get_font(36 * sc)
    t1 = '9.9 元物理打假 #2'
    t2 = '超 80 斤 = 光头'
    pw1 = (dr.textbbox((0, 0), t1, font=f_pill)[2] - dr.textbbox((0, 0), t1, font=f_pill)[0]) + int(44 * sc)
    pw2 = (dr.textbbox((0, 0), t2, font=f_pill)[2] - dr.textbbox((0, 0), t2, font=f_pill)[0]) + int(40 * sc)
    gap = int(18 * sc)
    tot_w = pw1 + gap + pw2
    x0 = cx - tot_w // 2
    y1 = int(h * (0.048 if tag == '3x4' else 0.068))
    ph = int(64 * sc)
    dr.rounded_rectangle((x0, y1, x0 + pw1, y1 + ph), radius=int(18 * sc), fill=(15, 23, 42, 235), outline=(250, 204, 21, 255), width=max(3, int(4 * sc)))
    dr.text((x0 + pw1 // 2, y1 + ph // 2), t1, font=f_pill, fill=(254, 240, 138, 255), anchor='mm')
    dr.rounded_rectangle((x0 + pw1 + gap, y1, x0 + tot_w, y1 + ph), radius=int(18 * sc), fill=(220, 38, 38, 242), outline=(255, 255, 255, 245), width=max(3, int(4 * sc)))
    dr.text((x0 + pw1 + gap + pw2 // 2, y1 + ph // 2), t2, font=f_pill, fill=(255, 255, 255, 255), anchor='mm')

    # Layer 2: Giant Main Title cleanly across upper sky!
    f_main = get_font(104 * sc)
    y_main = y1 + ph + int(82 * sc)
    draw_stroked(dr, (cx, y_main), '戴上竹蜻蜓飞上天？', f_main, (255, 255, 255, 255), (10, 18, 38, 255), max(7, int(13 * sc)), anchor='mm', shadow_off=int(9 * sc))

    # Layer 3: Giant Red-Gold Bottom Punchline Pill safely below shocked face!
    f_hook = get_font(74 * sc)
    hook_txt = '第 1 秒，头发先起飞！'
    bbh = dr.textbbox((0, 0), hook_txt, font=f_hook)
    bh_w = (bbh[2] - bbh[0]) + int(62 * sc)
    bh_h = int(124 * sc)
    yh = int(h * (0.855 if tag == '3x4' else 0.845)) - bh_h // 2
    xh = cx - bh_w // 2
    dr.rounded_rectangle((xh + 6, yh + 8, xh + bh_w + 6, yh + bh_h + 8), radius=int(26 * sc), fill=(0, 0, 0, 165))
    dr.rounded_rectangle((xh, yh, xh + bh_w, yh + bh_h), radius=int(26 * sc), fill=(185, 28, 28, 245), outline=(254, 240, 138, 255), width=max(4, int(6 * sc)))
    draw_stroked(dr, (cx, yh + bh_h // 2), hook_txt, f_hook, (255, 232, 72, 255), (30, 10, 10, 255), max(4, int(7 * sc)), anchor='mm', shadow_off=int(5 * sc))

    out_p = OUT_DIR / f'EP07_Cover_{tag}.png'
    im.convert('RGB').save(out_p, quality=96)
    print(f'[Cover Final] Saved {out_p} ({w}x{h})')


def main():
    for tag in ('16x9', '4x3'):
        build_landscape(tag)
    for tag in ('3x4', '9x16'):
        build_portrait(tag)


if __name__ == '__main__':
    main()
