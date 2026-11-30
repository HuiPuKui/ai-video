#!/usr/bin/env python3
"""Generate all 3D screen & prop textures for full 74.2s EP04 (zero missing fonts, crisp 5G + 1% battery bait!)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / 'frames' / 'textures_act1'
TEX_DIR.mkdir(parents=True, exist_ok=True)
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def draw_status_bar(dr, f_xs, bat='1%'):
    dr.text((24, 24), '14:20', font=f_xs, fill=(248, 250, 252), anchor='lm')
    for i in range(4):
        h = 6 + i * 4
        dr.rectangle((222 + i * 7, 32 - h, 226 + i * 7, 32), fill=(248, 250, 252))
    dr.text((254, 24), '5G', font=f_xs, fill=(248, 250, 252), anchor='lm')
    dr.rounded_rectangle((290, 12, 340, 35), radius=5, fill=(239, 68, 68), outline=(255, 255, 255), width=2)
    dr.rectangle((340, 18, 344, 29), fill=(255, 255, 255))
    dr.text((315, 24), bat, font=f_xs, fill=(255, 255, 255), anchor='mm')


def make_extra_phone_screens():
    f_big = ImageFont.truetype(FONT_BOLD, 36, index=2)
    f_med = ImageFont.truetype(FONT_BOLD, 28, index=2)
    f_sm = ImageFont.truetype(FONT_BOLD, 22, index=2)
    f_xs = ImageFont.truetype(FONT_BOLD, 17, index=2)

    specs = [
        ('phone_s5.png', (16, 48, 92),  (8, 16, 36),  (56, 189, 248), '第11滑 · ×2048', '鼻尖连刷三连击', (250, 204, 21), '520w'),
        ('phone_s6.png', (10, 24, 64),  (4, 8, 22),   (56, 189, 248), '×2.6亿 · 太空5G', '轨道满格刷视频', (96, 165, 250), '999w'),
        ('phone_next.png', (120, 36, 14), (36, 10, 8), (250, 204, 21), '下集更精彩!!',    '就再刷最后一条', (251, 146, 60), '888w'),
    ]
    for fname, c1, c2, acc, badge, title, mcol, likes in specs:
        im = Image.new('RGB', (360, 640), c2)
        dr = ImageDraw.Draw(im)
        for y in range(640):
            u = y / 640.0
            dr.line([(0, y), (360, y)], fill=tuple(int(c1[k]*(1-u) + c2[k]*u) for k in range(3)))
        draw_status_bar(dr, f_xs)
        dr.rounded_rectangle((18, 52, 342, 128), radius=20, fill=acc, outline=(255, 255, 255), width=4)
        dr.text((180, 90), badge, font=f_big, fill=(10, 14, 24), anchor='mm')

        dr.rounded_rectangle((22, 148, 286, 468), radius=26, fill=(24, 34, 56), outline=acc, width=4)
        dr.ellipse((74, 200, 234, 360), fill=(acc[0]//3+25, acc[1]//3+25, acc[2]//3+35))
        dr.ellipse((94, 218, 214, 338), fill=mcol, outline=(255, 255, 255), width=4)
        dr.polygon([(104, 236), (118, 194), (144, 224)], fill=mcol)
        dr.polygon([(204, 236), (190, 194), (164, 224)], fill=mcol)
        dr.ellipse((124, 260, 142, 280), fill=(15, 23, 42))
        dr.ellipse((166, 260, 184, 280), fill=(15, 23, 42))
        dr.arc((128, 278, 180, 320), 15, 165, fill=(15, 23, 42), width=6)
        dr.rounded_rectangle((42, 390, 266, 444), radius=14, fill=(10, 15, 28))
        dr.text((154, 417), title, font=f_sm, fill=(255, 255, 255), anchor='mm')

        dr.ellipse((298, 280, 342, 324), fill=(244, 63, 94))
        dr.text((320, 340), likes, font=f_xs, fill=(255, 255, 255), anchor='mm')
        dr.ellipse((298, 366, 342, 410), fill=(248, 250, 252))
        dr.ellipse((298, 434, 342, 478), fill=(250, 204, 21))

        dr.rounded_rectangle((22, 514, 338, 600), radius=20, fill=(8, 12, 24), outline=(255, 255, 255), width=3)
        dr.text((180, 546), '▲ 上滑刷下一条 ▲', font=f_med, fill=acc, anchor='mm')
        dr.text((180, 580), '@假如今天不腿麻 · 1%电量战神', font=f_xs, fill=(203, 213, 225), anchor='mm')
        im.save(TEX_DIR / fname)

    # Also create a stylized 404 Stairway sign & Campus Gate banner!
    im_st = Image.new('RGB', (320, 160), (14, 165, 233))
    dr = ImageDraw.Draw(im_st)
    dr.rectangle((10, 10, 310, 150), outline=(255, 255, 255), width=6)
    dr.text((160, 58), '4F  楼梯间', font=ImageFont.truetype(FONT_BOLD, 44, index=2), fill=(255, 255, 255), anchor='mm')
    dr.text((160, 114), '小心地滑 · 慎防腿麻', font=ImageFont.truetype(FONT_BOLD, 24, index=2), fill=(254, 240, 138), anchor='mm')
    im_st.save(TEX_DIR / 'sign_stairs.png')

    # Earth TV-static billboard texture for city screen glitch!
    im_bb = Image.new('RGB', (512, 256), (15, 23, 42))
    dr = ImageDraw.Draw(im_bb)
    dr.rectangle((10, 10, 502, 246), outline=(56, 189, 248), width=8)
    dr.text((256, 95), '全城信号已被接管', font=ImageFont.truetype(FONT_BOLD, 46, index=2), fill=(56, 189, 248), anchor='mm')
    dr.text((256, 175), 'NO SIGNAL · 腿麻 ×6700万', font=ImageFont.truetype(FONT_BOLD, 30, index=2), fill=(255, 255, 255), anchor='mm')
    im_bb.save(TEX_DIR / 'city_billboard.png')

    # Crisp floating E-Scooter battery cards: 0% red dead -> 100% green wireless supercharge!
    for fname, bg, border, pct, lbl in [
        ('scooter_bat_0.png',   (153, 27, 27),  (248, 113, 113), '0%',    '没电熄火'),
        ('scooter_bat_100.png', (21, 128, 61),  (74, 222, 128),  '100%!', '满电超充'),
    ]:
        im_b = Image.new('RGB', (320, 160), bg)
        dr = ImageDraw.Draw(im_b)
        dr.rounded_rectangle((8, 8, 312, 152), radius=24, fill=bg, outline=border, width=10)
        # Battery bar icon on left
        dr.rounded_rectangle((28, 42, 112, 118), radius=10, fill=(15, 23, 42), outline=(255, 255, 255), width=5)
        dr.rectangle((112, 64, 122, 96), fill=(255, 255, 255))
        if pct.startswith('100'):
            dr.rounded_rectangle((36, 50, 104, 110), radius=6, fill=(74, 222, 128))
        else:
            dr.rounded_rectangle((36, 50, 48, 110), radius=4, fill=(239, 68, 68))
        dr.text((216, 62), pct, font=ImageFont.truetype(FONT_BOLD, 48, index=2), fill=(255, 255, 255), anchor='mm')
        dr.text((216, 116), lbl, font=ImageFont.truetype(FONT_BOLD, 26, index=2), fill=(254, 240, 138), anchor='mm')
        im_b.save(TEX_DIR / fname)

    # Campus Stadium Track Banner (`大学田径场 · 严禁超速`)!
    im_tr = Image.new('RGB', (512, 160), (220, 38, 38))
    dr = ImageDraw.Draw(im_tr)
    dr.rectangle((8, 8, 504, 152), outline=(254, 240, 138), width=8)
    dr.text((256, 58), '大学田径场 · 严禁超速', font=ImageFont.truetype(FONT_BOLD, 42, index=2), fill=(255, 255, 255), anchor='mm')
    dr.text((256, 114), '限速 15 km/h  |  腿麻请走慢车道', font=ImageFont.truetype(FONT_BOLD, 24, index=2), fill=(254, 240, 138), anchor='mm')
    im_tr.save(TEX_DIR / 'sign_track.png')

    # Campus Gate Street Shop Signs ('校门口奶茶铺' & '24H 校园便利店')!
    for fname, bg, border, title, sub in [
        ('sign_milktea.png', (244, 63, 94),  (254, 240, 138), '校门口奶茶铺',   '买一送一 · 冰爽解麻'),
        ('sign_store.png',   (14, 165, 233), (255, 255, 255), '24H 校园便利店', '零食 · 饮料 · 共享充电'),
    ]:
        im_s = Image.new('RGB', (440, 140), bg)
        dr = ImageDraw.Draw(im_s)
        dr.rectangle((8, 8, 432, 132), outline=border, width=7)
        dr.text((220, 52), title, font=ImageFont.truetype(FONT_BOLD, 42, index=2), fill=(255, 255, 255), anchor='mm')
        dr.text((220, 102), sub, font=ImageFont.truetype(FONT_BOLD, 22, index=2), fill=(254, 240, 138), anchor='mm')
        im_s.save(TEX_DIR / fname)

    print('Generated extra full-episode textures!')


if __name__ == '__main__':
    make_extra_phone_screens()
