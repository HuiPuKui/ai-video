#!/usr/bin/env python3
"""Pre-generate 5 ultra-crisp 3D smartphone short-video UI screen textures (with 5G + 1% battery bait!)
plus a dorm wall poster texture for Dorm 404.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / 'frames' / 'textures_act1'
TEX_DIR.mkdir(parents=True, exist_ok=True)
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def draw_status_bar(dr, f_xs):
    # Top status bar: time, 5G full bars, RED 1% battery!
    dr.text((24, 24), '14:20', font=f_xs, fill=(248, 250, 252), anchor='lm')
    # 5G signal bars
    for i in range(4):
        h = 6 + i * 4
        dr.rectangle((222 + i * 7, 32 - h, 226 + i * 7, 32), fill=(248, 250, 252))
    dr.text((254, 24), '5G', font=f_xs, fill=(248, 250, 252), anchor='lm')
    # Red 1% battery pill (Bilibili danmu magnet!)
    dr.rounded_rectangle((290, 12, 340, 35), radius=5, fill=(239, 68, 68), outline=(255, 255, 255), width=2)
    dr.rectangle((340, 18, 344, 29), fill=(255, 255, 255))
    dr.text((315, 24), '1%', font=f_xs, fill=(255, 255, 255), anchor='mm')


def make_phone_screens():
    f_big = ImageFont.truetype(FONT_BOLD, 38, index=2)
    f_med = ImageFont.truetype(FONT_BOLD, 28, index=2)
    f_sm = ImageFont.truetype(FONT_BOLD, 22, index=2)
    f_xs = ImageFont.truetype(FONT_BOLD, 17, index=2)

    specs = [
        # (filename, bg_top, bg_bot, accent, badge, card_title, mascot_col, likes)
        ('phone_s0.png', (20, 38, 82),  (12, 20, 44),  (56, 189, 248), '腿麻 ×1',    '爆笑猫咪翻车',   (251, 191, 36), '12.8w'),
        ('phone_s1.png', (14, 72, 98),  (10, 24, 48),  (56, 189, 248), '第1滑 · ×2',  '企鹅滑冰名场面', (96, 165, 250), '36.4w'),
        ('phone_s2.png', (98, 52, 16),  (32, 16, 14),  (250, 204, 21), '第2滑 · ×4',  '柴犬魔性摇摆舞', (249, 115, 22), '88.1w'),
        ('phone_s3.png', (112, 24, 42), (34, 10, 22),  (249, 115, 22), '第3滑 · ×8',  '全网笑疯神反转', (244, 63, 94),  '192w'),
        ('phone_s4.png', (88, 16, 124), (24, 8, 46),   (56, 189, 248), '第4滑 · ×16!', '根本停不下来!!', (52, 211, 153), '320w'),
    ]

    for fname, c1, c2, acc, badge, title, mcol, likes in specs:
        im = Image.new('RGB', (360, 640), c2)
        dr = ImageDraw.Draw(im)
        for y in range(640):
            u = y / 640.0
            r = int(c1[0] * (1 - u) + c2[0] * u)
            g = int(c1[1] * (1 - u) + c2[1] * u)
            b = int(c1[2] * (1 - u) + c2[2] * u)
            dr.line([(0, y), (360, y)], fill=(r, g, b))

        draw_status_bar(dr, f_xs)

        # Top badge banner (ultra-readable in close-ups & floor shot!)
        dr.rounded_rectangle((20, 52, 340, 128), radius=20, fill=acc, outline=(255, 255, 255), width=4)
        dr.text((180, 90), badge, font=f_big, fill=(10, 14, 24), anchor='mm')

        # Central playful video thumbnail card with expressive cute character face
        dr.rounded_rectangle((22, 148, 286, 468), radius=26, fill=(24, 34, 56), outline=acc, width=4)
        # Glow disc behind mascot
        dr.ellipse((74, 200, 234, 360), fill=(acc[0] // 3 + 25, acc[1] // 3 + 25, acc[2] // 3 + 35))
        # Cute mascot head + ears + laughing face
        dr.ellipse((94, 218, 214, 338), fill=mcol, outline=(255, 255, 255), width=4)
        dr.polygon([(104, 236), (118, 194), (144, 224)], fill=mcol)
        dr.polygon([(204, 236), (190, 194), (164, 224)], fill=mcol)
        dr.ellipse((124, 260, 142, 280), fill=(15, 23, 42))
        dr.ellipse((166, 260, 184, 280), fill=(15, 23, 42))
        dr.ellipse((128, 264, 134, 270), fill=(255, 255, 255))
        dr.ellipse((170, 264, 176, 270), fill=(255, 255, 255))
        dr.arc((128, 278, 180, 320), 15, 165, fill=(15, 23, 42), width=6)
        # Play-style bright label inside card
        dr.rounded_rectangle((42, 390, 266, 444), radius=14, fill=(10, 15, 28))
        dr.text((154, 417), title, font=f_sm, fill=(255, 255, 255), anchor='mm')

        # Right-side short-video interaction rail (Heart + Comment + Star)
        dr.ellipse((298, 280, 342, 324), fill=(244, 63, 94))
        dr.text((320, 340), likes, font=f_xs, fill=(255, 255, 255), anchor='mm')
        dr.ellipse((298, 366, 342, 410), fill=(248, 250, 252))
        dr.ellipse((298, 434, 342, 478), fill=(250, 204, 21))

        # Bottom swipe-up bar
        dr.rounded_rectangle((22, 514, 338, 600), radius=20, fill=(8, 12, 24), outline=(255, 255, 255), width=3)
        dr.text((180, 546), '▲ 上滑刷下一条 ▲', font=f_med, fill=acc, anchor='mm')
        dr.text((180, 580), '@假如今天不腿麻 · 1%电量战神', font=f_xs, fill=(203, 213, 225), anchor='mm')

        im.save(TEX_DIR / fname)
    print(f'Generated 5 phone UI textures in {TEX_DIR}')


def make_dorm_poster():
    f_big = ImageFont.truetype(FONT_BOLD, 34, index=2)
    f_sm = ImageFont.truetype(FONT_BOLD, 24, index=2)
    im = Image.new('RGB', (320, 420), (248, 250, 252))
    dr = ImageDraw.Draw(im)
    dr.rectangle((14, 14, 306, 406), outline=(14, 165, 233), width=8)
    dr.rectangle((26, 26, 294, 130), fill=(14, 165, 233))
    dr.text((160, 78), '404 寝室公约', font=f_big, fill=(255, 255, 255), anchor='mm')
    lines = ['1. 严禁早八迟到', '2. 蹲坑别带手机', '3. 腿麻概不扶起', '4. 记得关厕所灯']
    for i, ln in enumerate(lines):
        dr.text((42, 178 + i * 54), ln, font=f_sm, fill=(30, 41, 59), anchor='lm')
    im.save(TEX_DIR / 'poster_404.png')
    print('Generated dorm poster texture!')


if __name__ == '__main__':
    make_phone_screens()
    make_dorm_poster()
