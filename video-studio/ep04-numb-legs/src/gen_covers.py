#!/usr/bin/env python3
"""Generate 4 bespoke high-CTR 3D covers for EP04 into output/:
- cover_ep04_16x9.png (1920x1080, Bilibili 16:9 widescreen)
- cover_ep04_4x3.png  (1440x1080, Bilibili 4:3 feed card)
- cover_ep04_3x4.png  (1080x1440, Douyin / Xiaohongshu 3:4 vertical card)
- cover_ep04_9x16.png (1080x1920, Douyin / Channels 9:16 vertical fullscreen)
ZERO production-tool mentions, ZERO emoji tofu boxes.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'frames' / 'covers_raw'
OUT_DIR = ROOT / 'output'
OUT_DIR.mkdir(parents=True, exist_ok=True)
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def get_font(sz):
    return ImageFont.truetype(FONT_BOLD, size=int(sz), index=2)


def enhance_base(img: Image.Image) -> Image.Image:
    arr = np.asarray(img.convert('RGB'), dtype=np.float32) / 255.0
    # Crisp cinema micro-contrast & gentle vibrancy lift so bright cyan/blue/skin pops in mobile feeds
    arr = np.clip(arr * 1.04, 0.0, 1.0)
    arr = np.clip(arr + 0.05 * np.sin(2.0 * np.pi * (arr - 0.5)) * (1.0 - (2.0 * arr - 1.0) ** 4), 0.0, 1.0)
    return Image.fromarray((arr * 255.0).astype(np.uint8), 'RGB').convert('RGBA')


def draw_battery_badge(dr, x0, y0, label='电量 1%', scale=1.0):
    f = get_font(28 * scale)
    tb = dr.textbbox((0, 0), label, font=f)
    tw = tb[2] - tb[0]
    w = int(58 * scale + tw + 26 * scale)
    h = int(58 * scale)
    dr.rounded_rectangle(
        (x0, y0, x0 + w, y0 + h),
        radius=int(15 * scale),
        fill=(220, 38, 38, 245),
        outline=(255, 255, 255, 248),
        width=max(2, int(3.5 * scale)),
    )
    s = scale
    pts = [
        (x0 + int(30 * s), y0 + int(10 * s)),
        (x0 + int(17 * s), y0 + int(30 * s)),
        (x0 + int(28 * s), y0 + int(30 * s)),
        (x0 + int(22 * s), y0 + int(48 * s)),
        (x0 + int(41 * s), y0 + int(25 * s)),
        (x0 + int(29 * s), y0 + int(25 * s)),
    ]
    dr.polygon(pts, fill=(253, 224, 71, 255))
    dr.text((x0 + int(50 * s), y0 + h // 2), label, font=f, fill=(255, 255, 255, 255), anchor='lm')
    return w, h


def draw_pill(dr, x0, y0, text, font_sz, fill, outline=(255, 255, 255, 245), text_fill=(255, 255, 255, 255), pad_x=28, pad_y=14, stroke_w=0):
    f = get_font(font_sz)
    tb = dr.textbbox((0, 0), text, font=f)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    w, h = tw + pad_x * 2, th + pad_y * 2
    dr.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=h // 2, fill=fill, outline=outline, width=4)
    dr.text(
        (x0 + w // 2, y0 + h // 2 - 2),
        text,
        font=f,
        fill=text_fill,
        stroke_width=stroke_w,
        stroke_fill=(12, 16, 28, 255),
        anchor='mm',
    )
    return w, h


def draw_centered_pill(dr, cx, cy, text, font_sz, fill, outline=(255, 255, 255, 248), text_fill=(255, 255, 255, 255), pad_x=38, pad_y=18):
    f = get_font(font_sz)
    tb = dr.textbbox((0, 0), text, font=f)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    w, h = tw + pad_x * 2, th + pad_y * 2
    x0, y0 = int(cx - w // 2), int(cy - h // 2)
    # Soft drop shadow
    dr.rounded_rectangle((x0 + 5, y0 + 7, x0 + w + 5, y0 + h + 7), radius=int(h * 0.44), fill=(0, 0, 0, 145))
    dr.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=int(h * 0.44), fill=fill, outline=outline, width=5)
    dr.text((cx, cy - 2), text, font=f, fill=text_fill, stroke_width=3, stroke_fill=(25, 10, 8, 255), anchor='mm')
    return w, h


def add_left_vignette(dr, W, H, max_x_ratio=0.58, max_alpha=155):
    max_x = int(W * max_x_ratio)
    for x in range(0, max_x):
        a = int(max_alpha * (1.0 - x / float(max_x)) ** 1.45)
        dr.line([(x, 0), (x, H)], fill=(5, 9, 20, a))


def make_cover_16x9():
    img = enhance_base(Image.open(RAW_DIR / 'raw_16x9.png'))
    W, H = img.size
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')
    add_left_vignette(dr, W, H, max_x_ratio=0.58, max_alpha=165)

    lx = 86
    # Row 1: Red 1% Battery Bait + Cyan Premise Pill
    bw, _ = draw_battery_badge(dr, lx, 110, label='电量 1% 战神', scale=1.18)
    draw_pill(dr, lx + bw + 22, 110, '假如系列 · 物理失控', 31, fill=(14, 165, 233, 240), pad_x=26, pad_y=17)

    # Row 2 & 3: Massive 2-line Bilibili blockbuster headline (clear of Xiaojiu on the right!)
    dr.text((lx, 315), '腿麻还刷手机？', font=get_font(124), fill=(255, 255, 255, 255), stroke_width=16, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((lx, 476), '每滑一下麻感×2!', font=get_font(118), fill=(253, 206, 36, 255), stroke_width=16, stroke_fill=(8, 12, 24, 255), anchor='lm')

    # Row 4: Fiery orange-red spoiler capsule (proven CTR booster!)
    draw_pill(
        dr,
        lx,
        604,
        '第 28 滑：双腿变雪花，直接飞出地球!!',
        44,
        fill=(234, 62, 32, 248),
        outline=(255, 242, 180, 255),
        pad_x=34,
        pad_y=22,
        stroke_w=3,
    )

    # Row 5: Relatable punchline hook strip
    dr.rounded_rectangle((lx, 762, lx + 748, 846), radius=20, fill=(10, 18, 36, 215), outline=(56, 189, 248, 240), width=4)
    dr.text((lx + 374, 804), '腿：已离线　手：就再刷最后一条！', font=get_font(38), fill=(241, 245, 249, 255), anchor='mm')

    # Subtle bottom-right multiplier highlight tag tucked cleanly in corner
    draw_pill(dr, W - 365, H - 108, '最高 ×2.6亿', 38, fill=(10, 16, 32, 225), outline=(250, 204, 21, 250), text_fill=(250, 204, 21, 255), pad_x=28, pad_y=14, stroke_w=2)

    out = Image.alpha_composite(img, ov).convert('RGB')
    out_p = OUT_DIR / 'cover_ep04_16x9.png'
    out.save(out_p, quality=96)
    print(f'16:9 COVER SAVED: {out_p} ({out.size})')


def make_cover_4x3():
    img = enhance_base(Image.open(RAW_DIR / 'raw_4x3.png'))
    W, H = img.size
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')
    add_left_vignette(dr, W, H, max_x_ratio=0.58, max_alpha=165)

    lx = 52
    bw, _ = draw_battery_badge(dr, lx, 112, label='电量 1%', scale=1.10)
    draw_pill(dr, lx + bw + 16, 112, '假如系列', 30, fill=(14, 165, 233, 242), pad_x=24, pad_y=15)

    # Stacked giant headline on left half (clean breathing margin clear of Xiaojiu's arm & phone!)
    dr.text((lx, 316), '腿麻还刷手机？', font=get_font(92), fill=(255, 255, 255, 255), stroke_width=13, stroke_fill=(8, 12, 24, 255), anchor='lm')
    dr.text((lx, 456), '每滑一下麻感×2!', font=get_font(86), fill=(253, 206, 36, 255), stroke_width=13, stroke_fill=(8, 12, 24, 255), anchor='lm')

    draw_pill(
        dr,
        lx,
        588,
        '第 28 滑：直接飞出地球!!',
        40,
        fill=(234, 62, 32, 248),
        outline=(255, 242, 180, 255),
        pad_x=28,
        pad_y=18,
        stroke_w=3,
    )

    dr.rounded_rectangle((lx, 736, lx + 580, 814), radius=18, fill=(10, 18, 36, 218), outline=(56, 189, 248, 240), width=4)
    dr.text((lx + 290, 775), '腿：已离线　手：再刷一条！', font=get_font(34), fill=(241, 245, 249, 255), anchor='mm')

    draw_pill(dr, W - 340, H - 104, '最高 ×2.6亿', 35, fill=(10, 16, 32, 225), outline=(250, 204, 21, 250), text_fill=(250, 204, 21, 255), pad_x=24, pad_y=13, stroke_w=2)

    out = Image.alpha_composite(img, ov).convert('RGB')
    out_p = OUT_DIR / 'cover_ep04_4x3.png'
    out.save(out_p, quality=96)
    print(f'4:3 COVER SAVED: {out_p} ({out.size})')


def make_cover_3x4():
    img = enhance_base(Image.open(RAW_DIR / 'raw_3x4.png'))
    W, H = img.size
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # Subtle bottom gradient so the spoiler capsule pops over bright blue Earth
    for y in range(H - 250, H):
        a = int(145 * ((y - (H - 250)) / 250.0) ** 1.4)
        dr.line([(0, y), (W, y)], fill=(6, 12, 26, a))

    # Huge 2-line title cleanly in starry top space (above Xiaojiu's ahoge at y~325!)
    dr.text((W // 2, 114), '腿麻还刷手机？', font=get_font(112), fill=(255, 255, 255, 255), stroke_width=14, stroke_fill=(8, 12, 24, 255), anchor='mm')
    dr.text((W // 2, 238), '每滑一下麻感 ×2 !!', font=get_font(96), fill=(253, 206, 36, 255), stroke_width=14, stroke_fill=(8, 12, 24, 255), anchor='mm')

    # Side badges tucked cleanly in left & right starry voids beside Xiaojiu's head (ZERO overlap!)
    draw_battery_badge(dr, 44, 344, label='电量 1%', scale=1.02)
    draw_pill(dr, W - 318, 344, '最高 ×2.6亿', 32, fill=(14, 165, 233, 240), outline=(255, 255, 255, 245), pad_x=24, pad_y=13, stroke_w=2)

    # Bottom bold fiery spoiler pill below Xiaojiu's shoes!
    draw_centered_pill(dr, W // 2, H - 106, '第 28 滑：双腿变雪花，直冲外太空!!', 46, fill=(234, 62, 32, 248), outline=(255, 242, 180, 255), pad_x=38, pad_y=22)

    out = Image.alpha_composite(img, ov).convert('RGB')
    out_p = OUT_DIR / 'cover_ep04_3x4.png'
    out.save(out_p, quality=96)
    print(f'3:4 COVER SAVED: {out_p} ({out.size})')


def make_cover_9x16():
    img = enhance_base(Image.open(RAW_DIR / 'raw_9x16.png'))
    W, H = img.size
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, 'RGBA')

    # Subtle bottom dark gradient in Douyin caption zone
    for y in range(H - 420, H):
        a = int(150 * ((y - (H - 420)) / 420.0) ** 1.35)
        dr.line([(0, y), (W, y)], fill=(6, 12, 26, a))

    # Top bold viral banner (safe below status bar, cleanly above Xiaojiu's ahoge at y~445!)
    dr.text((W // 2, 198), '腿麻还刷手机？', font=get_font(112), fill=(255, 255, 255, 255), stroke_width=14, stroke_fill=(8, 12, 24, 255), anchor='mm')
    dr.text((W // 2, 326), '每滑一下麻感 ×2 !!', font=get_font(96), fill=(253, 206, 36, 255), stroke_width=14, stroke_fill=(8, 12, 24, 255), anchor='mm')

    # Compact floating badges tucked into starry voids
    draw_battery_badge(dr, 62, 412, label='电量 1% 战神', scale=1.02)
    draw_pill(dr, W - 386, 412, '最高 ×2.6亿 · 上天', 30, fill=(14, 165, 233, 240), outline=(255, 255, 255, 245), pad_x=24, pad_y=14, stroke_w=2)

    # Bottom safe-zone fiery spoiler pill (below glowing shoes at y~1570 -> wait! Check shoes y in raw_9x16: shoes end around y~1605!)
    # Place crisp pill cleanly at y=1668 (below shoes AND safely above bottom edge)
    draw_centered_pill(dr, W // 2, 1682, '第 28 滑：腿离线，人直接上天!!', 46, fill=(234, 62, 32, 248), outline=(255, 242, 180, 255), pad_x=38, pad_y=20)
    dr.text((W // 2, 1778), '腿：已离线　手：就再刷最后一条！', font=get_font(38), fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(8, 12, 24, 255), anchor='mm')

    out = Image.alpha_composite(img, ov).convert('RGB')
    out_p = OUT_DIR / 'cover_ep04_9x16.png'
    out.save(out_p, quality=96)
    print(f'9:16 COVER SAVED: {out_p} ({out.size})')


if __name__ == '__main__':
    make_cover_16x9()
    make_cover_4x3()
    make_cover_3x4()
    make_cover_9x16()
