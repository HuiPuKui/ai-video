#!/usr/bin/env python3
"""
Generate 4 high-CTR, series-consistent Anomaly-Archive covers for EP03:
  《0516扇区封控失效录像：砸碎三颗红心后，电梯外同时出现四个大脑【泰拉瑞亚现实异常档案 #03】》

Outputs in `episodes/terraria-archive-03-boc/covers/`:
  - cover_16x9.png (1920x1080) — B站横屏主封面 / 抖音横屏
  - cover_4x3.png  (1600x1200) — B站手机双列推荐卡片
  - cover_3x4.png  (1200x1600) — 抖音主页瀑布流 / 小红书 / B站动态
  - cover_9x16.png (1080x1920) — 抖音 / 视频号 / 快手全屏竖版
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

EP_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = EP_DIR / "covers" / "raw"
OUT_DIR = EP_DIR / "covers"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BASE_LANDSCAPE = RAW_DIR / "ep03_cover_base_landscape.png"

FONT_NOTO_VF = Path(r"C:\Windows\Fonts\NotoSansSC-VF.ttf")
FONT_MSYH_BD = Path(r"C:\Windows\Fonts\msyhbd.ttc")
FONT_CONSOLA_BD = Path(r"C:\Windows\Fonts\consolab.ttf")


def load_cn_font(size: float, weight: int = 900):
    sz = max(12, int(round(size)))
    if FONT_NOTO_VF.exists():
        f = ImageFont.truetype(str(FONT_NOTO_VF), sz)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        return f
    if FONT_MSYH_BD.exists():
        return ImageFont.truetype(str(FONT_MSYH_BD), sz)
    return ImageFont.load_default()


def load_mono_font(size: float):
    sz = max(12, int(round(size)))
    if FONT_CONSOLA_BD.exists():
        return ImageFont.truetype(str(FONT_CONSOLA_BD), sz)
    return load_cn_font(sz, weight=700)


def enhance_base_art(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    im = ImageEnhance.Color(im).enhance(1.18)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Sharpness(im).enhance(1.22)
    return im


def fit_cover_crop(im: Image.Image, target_w: int, target_h: int, anchor_x: float = 0.5, anchor_y: float = 0.5) -> Image.Image:
    sw, sh = im.size
    target_ar = target_w / target_h
    src_ar = sw / sh
    if src_ar > target_ar:
        cw = int(round(sh * target_ar))
        ch = sh
        x0 = int(round(max(0, sw - cw) * anchor_x))
        y0 = 0
    else:
        cw = sw
        ch = int(round(sw / target_ar))
        x0 = 0
        y0 = int(round(max(0, sh - ch) * anchor_y))
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((target_w, target_h), Image.Resampling.LANCZOS)


def apply_scrims(im: Image.Image, mode: str) -> Image.Image:
    w, h = im.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    if mode == "left_16x9":
        max_x = int(w * 0.55)
        for x in range(max_x):
            u = 1.0 - x / max_x
            dr.line([(x, 0), (x, h)], fill=(12, 4, 5, int(218 * (u ** 1.4))))
        for y in range(int(h * 0.16)):
            u = 1.0 - y / (h * 0.16)
            dr.line([(0, y), (w, y)], fill=(8, 3, 4, int(125 * u * u)))
        for dy in range(int(h * 0.16)):
            u = dy / (h * 0.16)
            dr.line([(0, h - int(h * 0.16) + dy), (w, h - int(h * 0.16) + dy)], fill=(8, 3, 4, int(140 * u * u)))

    elif mode == "left_4x3":
        max_x = int(w * 0.58)
        for x in range(max_x):
            u = 1.0 - x / max_x
            dr.line([(x, 0), (x, h)], fill=(12, 4, 5, int(210 * (u ** 1.48))))
        top_h = int(h * 0.24)
        for y in range(top_h):
            u = 1.0 - y / top_h
            dr.line([(0, y), (w, y)], fill=(8, 3, 4, int(130 * u * u)))
        bot_h = int(h * 0.28)
        for dy in range(bot_h):
            u = dy / bot_h
            dr.line([(0, h - bot_h + dy), (w, h - bot_h + dy)], fill=(8, 3, 4, int(205 * (u ** 1.35))))

    elif mode == "portrait":
        top_h = int(h * 0.26)
        for y in range(top_h):
            u = 1.0 - y / top_h
            dr.line([(0, y), (w, y)], fill=(10, 3, 4, int(200 * (u ** 1.3))))
        bot_h = int(h * 0.44)
        for dy in range(bot_h):
            u = dy / bot_h
            dr.line([(0, h - bot_h + dy), (w, h - bot_h + dy)], fill=(10, 3, 4, int(242 * (u ** 1.2))))

    return Image.alpha_composite(im.convert("RGBA"), ov)


def apply_subtle_vhs_texture(im: Image.Image) -> Image.Image:
    w, h = im.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    pitch = max(3, int(round(h / 320.0)))
    for y in range(0, h, pitch):
        dr.line([(0, y), (w, y)], fill=(0, 0, 0, 18))
    return Image.alpha_composite(im, ov)


def draw_hazard_stripe_bar(im: Image.Image, box, stripe_w: int = 24, angle_shift: int = 18, alpha: int = 235) -> Image.Image:
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    bw, bh = max(2, x1 - x0), max(2, y1 - y0)
    bar = Image.new("RGBA", (bw, bh), (18, 16, 14, alpha))
    dr = ImageDraw.Draw(bar)
    step = stripe_w * 2
    for sx in range(-bh - step, bw + step, step):
        poly = [(sx, bh), (sx + stripe_w, bh), (sx + stripe_w + angle_shift, 0), (sx + angle_shift, 0)]
        dr.polygon(poly, fill=(242, 194, 28, alpha))
    dr.line([(0, 0), (bw, 0)], fill=(0, 0, 0, alpha), width=2)
    dr.line([(0, bh - 1), (bw, bh - 1)], fill=(0, 0, 0, alpha), width=2)
    im.alpha_composite(bar, (x0, y0))
    return im


def draw_viewfinder_hud(im: Image.Image, sc: float, cam_text: str = "REC  1998-07-16  //  CONTAIN-03", right_text: str = "FILE  TR-ANOMALY-03") -> Image.Image:
    w, h = im.size
    dr = ImageDraw.Draw(im)
    m = int(round(38 * sc))
    blen = int(round(38 * sc))
    bw = max(2, int(round(2.5 * sc)))
    bcol = (228, 232, 230, 165)

    for p0, p1 in [
        ((m, m), (m + blen, m)), ((m, m), (m, m + blen)),
        ((w - m - blen, m), (w - m, m)), ((w - m, m), (w - m, m + blen)),
        ((m, h - m), (m + blen, h - m)), ((m, h - m - blen), (m, h - m)),
        ((w - m - blen, h - m), (w - m, h - m)), ((w - m, h - m - blen), (w - m, h - m)),
    ]:
        dr.line([p0, p1], fill=bcol, width=bw)

    dot_r = int(round(10 * sc))
    dx = int(round(m + 24 * sc))
    dy = int(round(m + 24 * sc))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([dx - dot_r * 2, dy - dot_r * 2, dx + dot_r * 2, dy + dot_r * 2], fill=(255, 42, 42, 130))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(7 * sc)))))
    im = Image.alpha_composite(im, glow)
    dr = ImageDraw.Draw(im)
    dr.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=(242, 44, 44, 255))

    f_hud = load_mono_font(23 * sc)
    tx = dx + dot_r + int(round(14 * sc))
    dr.text((tx + 2, dy + 2), cam_text, font=f_hud, fill=(0, 0, 0, 210), anchor="lm")
    dr.text((tx, dy), cam_text, font=f_hud, fill=(238, 242, 240, 238), anchor="lm")

    if right_text:
        rx = w - m - int(round(18 * sc))
        dr.text((rx + 2, dy + 2), right_text, font=f_hud, fill=(0, 0, 0, 210), anchor="rm")
        dr.text((rx, dy), right_text, font=f_hud, fill=(242, 198, 56, 225), anchor="rm")
    return im


def draw_poster_text(im, pos, text, font, fill, stroke_fill=(12, 5, 6, 255), stroke_w=8,
                     glow_rgb=None, glow_alpha=85, glow_radius=12, shadow_off=(0, 8), anchor="lt"):
    w, h = im.size
    x, y = int(round(pos[0])), int(round(pos[1]))
    if glow_rgb is not None and glow_alpha > 0:
        g_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g_layer).text((x, y), text, font=font, fill=(*glow_rgb, glow_alpha), anchor=anchor)
        g_layer = g_layer.filter(ImageFilter.GaussianBlur(radius=glow_radius))
        im = Image.alpha_composite(im, g_layer)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x + shadow_off[0], y + shadow_off[1]), text, font=font, fill=(0, 0, 0, 215),
                            stroke_width=stroke_w + 3, stroke_fill=(0, 0, 0, 215), anchor=anchor)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=max(2, stroke_w // 2)))
    im = Image.alpha_composite(im, sh)
    ImageDraw.Draw(im).text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill, anchor=anchor)
    return im


def draw_series_badge(im: Image.Image, x: int, y: int, sc: float, centered: bool = False, include_subpill: bool = True) -> Image.Image:
    w, h = im.size
    f_tag = load_cn_font(31 * sc, weight=800)
    tag_txt = "泰拉瑞亚现实异常档案 #03"
    dr_tmp = ImageDraw.Draw(im)
    bb = dr_tmp.textbbox((0, 0), tag_txt, font=f_tag)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(round(20 * sc)), int(round(12 * sc))
    bw, bh = tw + pad_x * 2, th + pad_y * 2

    if include_subpill:
        f_pill = load_cn_font(26 * sc, weight=900)
        pill_txt = "[!] 封控失效"
        bb2 = dr_tmp.textbbox((0, 0), pill_txt, font=f_pill)
        pw = (bb2[2] - bb2[0]) + int(round(26 * sc))
        gap = int(round(14 * sc))
        total_w = bw + gap + pw
    else:
        total_w = bw

    bx0 = int(round(x - total_w / 2)) if centered else int(round(x))
    by0 = int(round(y))
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle([bx0 + 4, by0 + 5, bx0 + bw + 4, by0 + bh + 5], fill=(0, 0, 0, 165))
    od.rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(168, 22, 30, 242), outline=(255, 118, 118, 220), width=max(2, int(round(2.5 * sc))))
    od.text((bx0 + bw // 2, by0 + bh // 2), tag_txt, font=f_tag, fill=(255, 250, 248, 255), anchor="mm")

    if include_subpill:
        px0 = bx0 + bw + gap
        od.rectangle([px0 + 4, by0 + 5, px0 + pw + 4, by0 + bh + 5], fill=(0, 0, 0, 165))
        od.rectangle([px0, by0, px0 + pw, by0 + bh], fill=(242, 192, 24, 245), outline=(255, 242, 165, 240), width=max(2, int(round(2 * sc))))
        od.text((px0 + pw // 2, by0 + bh // 2), pill_txt, font=f_pill, fill=(18, 14, 10, 255), anchor="mm")
    return Image.alpha_composite(im, ov)


def draw_terraria_crimson_bar(im: Image.Image, x: int, y: int, sc: float, text: str, centered: bool = False) -> Image.Image:
    """Official Terraria crimson Boss-Awake status bar (echo of EP01 green & EP02 purple!)."""
    w, h = im.size
    f_bar = load_cn_font(38 * sc, weight=800)
    bb = ImageDraw.Draw(im).textbbox((0, 0), text, font=f_bar)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    stripe_w = max(7, int(round(10 * sc)))
    pad_l, pad_r, pad_y = int(round(22 * sc)), int(round(28 * sc)), int(round(16 * sc))
    bw, bh = stripe_w + pad_l + tw + pad_r, th + pad_y * 2
    bx0 = int(round(x - bw / 2)) if centered else int(round(x))
    by0 = int(round(y))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(235, 52, 42, 85))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(4, int(round(12 * sc)))))
    im = Image.alpha_composite(im, glow)

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(34, 8, 10, 228), outline=(255, 96, 86, 230), width=max(2, int(round(2.5 * sc))))
    od.rectangle([bx0, by0, bx0 + stripe_w, by0 + bh], fill=(255, 76, 62, 255))
    tx, ty = bx0 + stripe_w + pad_l, by0 + bh // 2
    od.text((tx + 2, ty + 2), text, font=f_bar, fill=(0, 0, 0, 210), anchor="lm")
    od.text((tx, ty), text, font=f_bar, fill=(255, 198, 190, 255), anchor="lm")
    return Image.alpha_composite(im, ov)


def build_16x9():
    w, h = 1920, 1080
    sc = h / 1080.0
    base = enhance_base_art(Image.open(BASE_LANDSCAPE))
    # Shift Brain slightly right so massive left headline pops cleanly!
    im = fit_cover_crop(base, w, h, anchor_x=0.35, anchor_y=0.5)
    im = apply_scrims(im, "left_16x9")
    im = apply_subtle_vhs_texture(im)
    im = draw_hazard_stripe_bar(im, (0, 0, w, int(11 * sc)), stripe_w=28, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(11 * sc), w, h), stripe_w=28, angle_shift=14, alpha=215)
    im = draw_viewfinder_hud(im, sc)

    x_left = int(round(92 * sc))
    im = draw_series_badge(im, x_left, int(round(172 * sc)), sc, centered=False, include_subpill=True)
    im = draw_poster_text(im, (x_left - int(4 * sc), int(round(274 * sc))), "砸碎三颗红心", load_cn_font(130 * sc, 900),
                          fill=(255, 255, 255, 255), stroke_w=int(round(11 * sc)), glow_rgb=(255, 255, 255), glow_alpha=42)
    im = draw_poster_text(im, (x_left - int(4 * sc), int(round(452 * sc))), "大脑裂开了", load_cn_font(134 * sc, 900),
                          fill=(255, 212, 34, 255), stroke_fill=(18, 8, 6, 255), stroke_w=int(round(11 * sc)),
                          glow_rgb=(255, 175, 20), glow_alpha=92, glow_radius=18)
    im = draw_poster_text(im, (x_left + int(2 * sc), int(round(650 * sc))), "1998.07.16  0516扇区异常封控录像（已封存）",
                          load_cn_font(30 * sc, 700), fill=(238, 240, 244, 248), stroke_w=int(round(5 * sc)), shadow_off=(0, int(4 * sc)))
    im = draw_terraria_crimson_bar(im, x_left, int(round(742 * sc)), sc, "克苏鲁之脑苏醒了！", centered=False)

    out_p = OUT_DIR / "cover_16x9.png"
    im.convert("RGB").save(out_p, optimize=True)
    print(f"[COVER] Saved {out_p} ({w}x{h})")


def build_4x3():
    w, h = 1600, 1200
    sc = h / 1200.0
    base = enhance_base_art(Image.open(BASE_LANDSCAPE))
    im = fit_cover_crop(base, w, h, anchor_x=0.52, anchor_y=0.5)
    im = apply_scrims(im, "left_4x3")
    im = apply_subtle_vhs_texture(im)
    im = draw_hazard_stripe_bar(im, (0, 0, w, int(12 * sc)), stripe_w=26, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(12 * sc), w, h), stripe_w=26, angle_shift=14, alpha=215)
    im = draw_viewfinder_hud(im, sc * 1.04)

    x_left = int(round(78 * sc))
    im = draw_series_badge(im, x_left, int(round(134 * sc)), sc * 0.94, centered=False, include_subpill=True)
    im = draw_poster_text(im, (x_left - int(4 * sc), int(round(222 * sc))), "砸碎三颗红心", load_cn_font(118 * sc, 900),
                          fill=(255, 255, 255, 255), stroke_w=int(round(10 * sc)), glow_rgb=(255, 255, 255), glow_alpha=42)
    im = draw_poster_text(im, (x_left - int(4 * sc), int(round(372 * sc))), "大脑裂开了", load_cn_font(122 * sc, 900),
                          fill=(255, 212, 34, 255), stroke_fill=(18, 8, 6, 255), stroke_w=int(round(10 * sc)),
                          glow_rgb=(255, 175, 20), glow_alpha=92, glow_radius=18)
    im = draw_terraria_crimson_bar(im, x_left, int(round(926 * sc)), sc * 1.02, "克苏鲁之脑苏醒了！", centered=False)
    im = draw_poster_text(im, (x_left + int(2 * sc), int(round(1044 * sc))), "1998.07.16  0516扇区异常封控录像（已封存）",
                          load_cn_font(29 * sc, 700), fill=(232, 236, 240, 245), stroke_w=int(round(5 * sc)), shadow_off=(0, int(4 * sc)))

    out_p = OUT_DIR / "cover_4x3.png"
    im.convert("RGB").save(out_p, optimize=True)
    print(f"[COVER] Saved {out_p} ({w}x{h})")


def build_portrait(w: int, h: int, filename: str):
    sc = w / 1080.0
    base = enhance_base_art(Image.open(BASE_LANDSCAPE))
    # Center tightly on the glowing split Brain heart-eye behind iron bars!
    im = fit_cover_crop(base, w, h, anchor_x=0.50, anchor_y=0.45)
    im = apply_scrims(im, "portrait")
    im = apply_subtle_vhs_texture(im)
    im = draw_hazard_stripe_bar(im, (0, 0, w, int(13 * sc)), stripe_w=24, angle_shift=12, alpha=220)
    im = draw_hazard_stripe_bar(im, (0, h - int(13 * sc), w, h), stripe_w=24, angle_shift=12, alpha=220)
    im = draw_viewfinder_hud(im, sc * 0.96, cam_text="REC 1998-07-16 // CONTAIN-03", right_text="SECTOR-0516")

    cx = w // 2
    # Top centered archive badge
    im = draw_series_badge(im, cx, int(round(h * 0.115)), sc * 0.92, centered=True, include_subpill=True)

    # Bottom poster headline stack
    y_base = int(round(h * 0.635))
    im = draw_poster_text(im, (cx, y_base), "砸碎三颗红心", load_cn_font(126 * sc, 900),
                          fill=(255, 255, 255, 255), stroke_w=int(round(10 * sc)), glow_rgb=(255, 255, 255), glow_alpha=42, anchor="mt")
    im = draw_poster_text(im, (cx, y_base + int(round(148 * sc))), "大脑裂开了", load_cn_font(132 * sc, 900),
                          fill=(255, 212, 34, 255), stroke_fill=(18, 8, 6, 255), stroke_w=int(round(10 * sc)),
                          glow_rgb=(255, 175, 20), glow_alpha=95, glow_radius=18, anchor="mt")
    im = draw_terraria_crimson_bar(im, cx, y_base + int(round(326 * sc)), sc * 0.96, "克苏鲁之脑苏醒了！", centered=True)
    im = draw_poster_text(im, (cx, y_base + int(round(442 * sc))), "1998.07.16  0516扇区封控失效录像（已封存）",
                          load_cn_font(27 * sc, 700), fill=(232, 236, 240, 245), stroke_w=int(round(4 * sc)), shadow_off=(0, int(4 * sc)), anchor="mt")

    out_p = OUT_DIR / filename
    im.convert("RGB").save(out_p, optimize=True)
    print(f"[COVER] Saved {out_p} ({w}x{h})")


if __name__ == "__main__":
    build_16x9()
    build_4x3()
    build_portrait(1200, 1600, "cover_3x4.png")
    build_portrait(1080, 1920, "cover_9x16.png")
    print("=== ALL 4 EP03 COVERS GENERATED ===")
