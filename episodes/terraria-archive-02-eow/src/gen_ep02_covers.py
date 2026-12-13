#!/usr/bin/env python3
"""
Generate 4 high-CTR, authentic Anomaly-Archive covers for EP02:
  《07号深井永久封井录像：一炮之后，地下多出72个生命信号【泰拉瑞亚现实异常档案 #02】》

Outputs in `episodes/terraria-archive-02-eow/covers/`:
  - cover_16x9.png (1920x1080) — B站横屏主封面 / 抖音横屏
  - cover_4x3.png  (1600x1200) — B站手机双列推荐卡片
  - cover_3x4.png  (1200x1600) — 抖音主页瀑布流 / 小红书 / B站动态
  - cover_9x16.png (1080x1920) — 抖音 / 视频号 / 快手全屏竖版

Visual DNA:
  - Keeps unified series archive identity (1998 REC HUD, viewfinder corners, crimson
    `泰拉瑞亚现实异常档案 #02` stamp, official Terraria status bar) while breaking free of
    EP01's title formula with an authentic 1998 incident-archive headline (`地下184米 / 岩壁睁眼了`
    + `[!] 永久封井`).
"""

from pathlib import Path
import math
import random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

EP_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = EP_DIR / "covers" / "raw"
OUT_DIR = EP_DIR / "covers"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BASE_LANDSCAPE = RAW_DIR / "ep02_cover_base_landscape.jpg"
BASE_PORTRAIT = RAW_DIR / "ep02_cover_base_portrait.jpg"

# Cross-platform font resolution (prefers NotoSansSC-VF Weight 900 on Windows!)
FONT_NOTO_VF = Path(r"C:\Windows\Fonts\NotoSansSC-VF.ttf")
FONT_MSYH_BD = Path(r"C:\Windows\Fonts\msyhbd.ttc")
FONT_CONSOLA_BD = Path(r"C:\Windows\Fonts\consolab.ttf")
FONT_MAC_CN = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")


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
    if FONT_MAC_CN.exists():
        return ImageFont.truetype(str(FONT_MAC_CN), sz, index=2 if weight >= 600 else 0)
    return ImageFont.load_default()


def load_mono_font(size: float):
    sz = max(12, int(round(size)))
    if FONT_CONSOLA_BD.exists():
        return ImageFont.truetype(str(FONT_CONSOLA_BD), sz)
    return load_cn_font(sz, weight=700)


def enhance_base_art(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    im = ImageEnhance.Color(im).enhance(1.14)
    im = ImageEnhance.Contrast(im).enhance(1.09)
    im = ImageEnhance.Sharpness(im).enhance(1.18)
    return im


def fit_cover_crop(im: Image.Image, target_w: int, target_h: int, anchor_x: float = 0.5, anchor_y: float = 0.5) -> Image.Image:
    """Aspect-fill crop anchored at (anchor_x, anchor_y) in [0, 1], then LANCZOS resize."""
    sw, sh = im.size
    target_ar = target_w / target_h
    src_ar = sw / sh
    if src_ar > target_ar:
        # Crop horizontally
        cw = int(round(sh * target_ar))
        ch = sh
        max_x = max(0, sw - cw)
        x0 = int(round(max_x * anchor_x))
        y0 = 0
    else:
        # Crop vertically
        cw = sw
        ch = int(round(sw / target_ar))
        max_y = max(0, sh - ch)
        x0 = 0
        y0 = int(round(max_y * anchor_y))
    cropped = im.crop((x0, y0, x0 + cw, y0 + ch))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def apply_scrims(im: Image.Image, mode: str) -> Image.Image:
    """Add cinematic directional dark scrims so typography pops with zero muddy gray boxes."""
    w, h = im.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    if mode == "left_16x9":
        # Rich deep purple-obsidian left vignette spanning left 52%
        max_x = int(w * 0.54)
        for x in range(max_x):
            u = 1.0 - x / max_x
            a = int(208 * (u ** 1.45))
            dr.line([(x, 0), (x, h)], fill=(7, 5, 12, a))
        # Subtle top & bottom framing vignette
        for y in range(int(h * 0.16)):
            u = 1.0 - y / (h * 0.16)
            dr.line([(0, y), (w, y)], fill=(5, 4, 9, int(110 * u * u)))
        for dy in range(int(h * 0.16)):
            u = dy / (h * 0.16)
            dr.line([(0, h - int(h * 0.16) + dy), (w, h - int(h * 0.16) + dy)], fill=(5, 4, 9, int(125 * u * u)))

    elif mode == "left_4x3":
        # Left + top-left focused scrim so upper-left text & lower bar pop without darkening miner/boss
        max_x = int(w * 0.56)
        for x in range(max_x):
            u = 1.0 - x / max_x
            a = int(196 * (u ** 1.55))
            dr.line([(x, 0), (x, h)], fill=(7, 5, 12, a))
        top_h = int(h * 0.24)
        for y in range(top_h):
            u = 1.0 - y / top_h
            dr.line([(0, y), (w, y)], fill=(6, 4, 10, int(120 * u * u)))
        bot_h = int(h * 0.26)
        for dy in range(bot_h):
            u = dy / bot_h
            dr.line([(0, h - bot_h + dy), (w, h - bot_h + dy)], fill=(5, 4, 10, int(185 * (u ** 1.4))))

    elif mode == "portrait":
        # Clean top dark fade + deep bottom poster gradient scrim
        top_h = int(h * 0.24)
        for y in range(top_h):
            u = 1.0 - y / top_h
            dr.line([(0, y), (w, y)], fill=(6, 4, 11, int(185 * (u ** 1.35))))
        bot_h = int(h * 0.42)
        for dy in range(bot_h):
            u = dy / bot_h
            dr.line([(0, h - bot_h + dy), (w, h - bot_h + dy)], fill=(6, 4, 11, int(238 * (u ** 1.25))))

    return Image.alpha_composite(im.convert("RGBA"), ov)


def apply_subtle_vhs_texture(im: Image.Image) -> Image.Image:
    """Fine 1998 analog scanlines + subtle vignette edge polish (keeps monster razor-sharp)."""
    w, h = im.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    pitch = max(3, int(round(h / 320.0)))
    for y in range(0, h, pitch):
        dr.line([(0, y), (w, y)], fill=(0, 0, 0, 18))
    return Image.alpha_composite(im, ov)


def draw_hazard_stripe_bar(im: Image.Image, box, stripe_w: int = 24, angle_shift: int = 18, alpha: int = 235) -> Image.Image:
    """Draw a sleek, authentic industrial black-and-yellow diagonal hazard stripe strip."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    bw, bh = max(2, x1 - x0), max(2, y1 - y0)
    bar = Image.new("RGBA", (bw, bh), (18, 16, 14, alpha))
    dr = ImageDraw.Draw(bar)
    step = stripe_w * 2
    for sx in range(-bh - step, bw + step, step):
        poly = [
            (sx, bh),
            (sx + stripe_w, bh),
            (sx + stripe_w + angle_shift, 0),
            (sx + angle_shift, 0),
        ]
        dr.polygon(poly, fill=(242, 194, 28, alpha))
    # Subtle grime line on top/bottom edge
    dr.line([(0, 0), (bw, 0)], fill=(0, 0, 0, alpha), width=2)
    dr.line([(0, bh - 1), (bw, bh - 1)], fill=(0, 0, 0, alpha), width=2)
    im.alpha_composite(bar, (x0, y0))
    return im


def draw_viewfinder_hud(im: Image.Image, sc: float, cam_text: str = "REC  1998-07-15  //  MINECAM-07", right_text: str = "DEPTH -184M") -> Image.Image:
    """Draw EP01-consistent 1998 camera viewfinder brackets + REC indicator."""
    w, h = im.size
    dr = ImageDraw.Draw(im)

    m = int(round(38 * sc))
    blen = int(round(38 * sc))
    bw = max(2, int(round(2.5 * sc)))
    bcol = (224, 232, 230, 165)

    # 4 corner brackets
    dr.line([(m, m), (m + blen, m)], fill=bcol, width=bw)
    dr.line([(m, m), (m, m + blen)], fill=bcol, width=bw)
    dr.line([(w - m - blen, m), (w - m, m)], fill=bcol, width=bw)
    dr.line([(w - m, m), (w - m, m + blen)], fill=bcol, width=bw)
    dr.line([(m, h - m), (m + blen, h - m)], fill=bcol, width=bw)
    dr.line([(m, h - m - blen), (m, h - m)], fill=bcol, width=bw)
    dr.line([(w - m - blen, h - m), (w - m, h - m)], fill=bcol, width=bw)
    dr.line([(w - m, h - m - blen), (w - m, h - m)], fill=bcol, width=bw)

    # Blinking red REC dot with soft glow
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
    ty = dy
    dr.text((tx + 2, ty + 2), cam_text, font=f_hud, fill=(0, 0, 0, 210), anchor="lm")
    dr.text((tx, ty), cam_text, font=f_hud, fill=(238, 242, 240, 238), anchor="lm")

    if right_text:
        rx = w - m - int(round(18 * sc))
        dr.text((rx + 2, ty + 2), right_text, font=f_hud, fill=(0, 0, 0, 210), anchor="rm")
        dr.text((rx, ty), right_text, font=f_hud, fill=(242, 198, 56, 225), anchor="rm")

    return im


def draw_poster_text(
    im: Image.Image,
    pos,
    text: str,
    font,
    fill,
    stroke_fill=(8, 6, 12, 255),
    stroke_w: int = 8,
    glow_rgb=None,
    glow_alpha: int = 85,
    glow_radius: int = 12,
    shadow_off=(0, 8),
    anchor="lt",
) -> Image.Image:
    """Draw razor-sharp movie-poster typography with soft outer glow + crisp dark stroke + drop shadow."""
    w, h = im.size
    x, y = int(round(pos[0])), int(round(pos[1]))

    if glow_rgb is not None and glow_alpha > 0:
        g_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g_layer).text((x, y), text, font=font, fill=(*glow_rgb, glow_alpha), anchor=anchor)
        g_layer = g_layer.filter(ImageFilter.GaussianBlur(radius=glow_radius))
        im = Image.alpha_composite(im, g_layer)

    # Soft drop shadow
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text(
        (x + shadow_off[0], y + shadow_off[1]),
        text,
        font=font,
        fill=(0, 0, 0, 215),
        stroke_width=stroke_w + 3,
        stroke_fill=(0, 0, 0, 215),
        anchor=anchor,
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=max(2, stroke_w // 2)))
    im = Image.alpha_composite(im, sh)

    # Crisp main glyphs
    dr = ImageDraw.Draw(im)
    dr.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill, anchor=anchor)
    return im


def draw_series_badge(im: Image.Image, x: int, y: int, sc: float, centered: bool = False, include_subpill: bool = True) -> Image.Image:
    """Draw the signature crimson EP01-style archive stamp + optional yellow 72-signals warning tag."""
    w, h = im.size
    f_tag = load_cn_font(31 * sc, weight=800)
    tag_txt = "泰拉瑞亚现实异常档案 #02"

    dr_tmp = ImageDraw.Draw(im)
    bb = dr_tmp.textbbox((0, 0), tag_txt, font=f_tag)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(round(20 * sc)), int(round(12 * sc))
    bw = tw + pad_x * 2
    bh = th + pad_y * 2

    if include_subpill:
        f_pill = load_cn_font(26 * sc, weight=900)
        pill_txt = "[!] 永久封井"
        bb2 = dr_tmp.textbbox((0, 0), pill_txt, font=f_pill)
        pw = (bb2[2] - bb2[0]) + int(round(26 * sc))
        gap = int(round(14 * sc))
        total_w = bw + gap + pw
    else:
        total_w = bw

    bx0 = int(round(x - total_w / 2)) if centered else int(round(x))
    by0 = int(round(y))

    # Shadow
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle([bx0 + 4, by0 + 5, bx0 + bw + 4, by0 + bh + 5], fill=(0, 0, 0, 165))
    # Main crimson stamp box (matches EP01!)
    od.rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(168, 22, 30, 240), outline=(255, 118, 118, 220), width=max(2, int(round(2.5 * sc))))
    od.text((bx0 + bw // 2, by0 + bh // 2), tag_txt, font=f_tag, fill=(255, 250, 248, 255), anchor="mm")

    if include_subpill:
        px0 = bx0 + bw + gap
        od.rectangle([px0 + 4, by0 + 5, px0 + pw + 4, by0 + bh + 5], fill=(0, 0, 0, 165))
        od.rectangle([px0, by0, px0 + pw, by0 + bh], fill=(242, 192, 24, 245), outline=(255, 242, 165, 240), width=max(2, int(round(2 * sc))))
        od.text((px0 + pw // 2, by0 + bh // 2), pill_txt, font=f_pill, fill=(18, 14, 10, 255), anchor="mm")

    return Image.alpha_composite(im, ov)


def draw_terraria_alert_bar(im: Image.Image, x: int, y: int, sc: float, text: str, centered: bool = False) -> Image.Image:
    """Draw the iconic Terraria official purple boss-awake status bar (direct echo of EP01's green bar!)."""
    w, h = im.size
    f_bar = load_cn_font(38 * sc, weight=800)
    dr_tmp = ImageDraw.Draw(im)
    bb = dr_tmp.textbbox((0, 0), text, font=f_bar)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    stripe_w = max(7, int(round(10 * sc)))
    pad_l = int(round(22 * sc))
    pad_r = int(round(28 * sc))
    pad_y = int(round(16 * sc))
    bw = stripe_w + pad_l + tw + pad_r
    bh = th + pad_y * 2

    bx0 = int(round(x - bw / 2)) if centered else int(round(x))
    by0 = int(round(y))

    # Subtle purple outer glow
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(168, 72, 255, 78))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(4, int(round(12 * sc)))))
    im = Image.alpha_composite(im, glow)

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle([bx0, by0, bx0 + bw, by0 + bh], fill=(20, 10, 32, 224), outline=(194, 112, 255, 225), width=max(2, int(round(2.5 * sc))))
    od.rectangle([bx0, by0, bx0 + stripe_w, by0 + bh], fill=(202, 118, 255, 255))

    tx = bx0 + stripe_w + pad_l
    ty = by0 + bh // 2
    od.text((tx + 2, ty + 2), text, font=f_bar, fill=(0, 0, 0, 210), anchor="lm")
    od.text((tx, ty), text, font=f_bar, fill=(230, 178, 255, 255), anchor="lm")
    return Image.alpha_composite(im, ov)


def build_16x9():
    w, h = 1920, 1080
    sc = h / 1080.0
    base = enhance_base_art(Image.open(BASE_LANDSCAPE))
    im = fit_cover_crop(base, w, h, anchor_x=0.5, anchor_y=0.5)
    im = apply_scrims(im, "left_16x9")
    im = apply_subtle_vhs_texture(im)

    # Top & bottom subtle industrial hazard edge accents (right-corner callback to S05 Boss Card)
    im = draw_hazard_stripe_bar(im, (0, 0, w, int(11 * sc)), stripe_w=28, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(11 * sc), w, h), stripe_w=28, angle_shift=14, alpha=215)

    im = draw_viewfinder_hud(im, sc, cam_text="REC  1998-07-15  //  MINECAM-07", right_text="FILE  TR-ANOMALY-02")

    x_left = int(round(92 * sc))

    # Series badge + sealed-shaft industrial warning pill
    im = draw_series_badge(im, x_left, int(round(174 * sc)), sc, centered=False, include_subpill=True)

    # Massive 2-line Anomaly Archive Headline (authentic 1998 incident dossier feel!)
    f_l1 = load_cn_font(138 * sc, weight=900)
    f_l2 = load_cn_font(132 * sc, weight=900)
    im = draw_poster_text(
        im,
        (x_left - int(4 * sc), int(round(276 * sc))),
        "地下184米",
        f_l1,
        fill=(255, 255, 255, 255),
        stroke_fill=(8, 6, 12, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 255, 255),
        glow_alpha=42,
        glow_radius=12,
        shadow_off=(0, int(10 * sc)),
    )
    im = draw_poster_text(
        im,
        (x_left - int(4 * sc), int(round(456 * sc))),
        "岩壁睁眼了",
        f_l2,
        fill=(255, 212, 34, 255),
        stroke_fill=(16, 10, 6, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 190, 20),
        glow_alpha=88,
        glow_radius=18,
        shadow_off=(0, int(10 * sc)),
    )

    # Archive incident caption (cleanly clear of miner on right)
    f_sub = load_cn_font(31 * sc, weight=700)
    im = draw_poster_text(
        im,
        (x_left + int(2 * sc), int(round(654 * sc))),
        "1998.07.15  07号深井爆破事故录像（已封存）",
        f_sub,
        fill=(238, 240, 244, 248),
        stroke_fill=(6, 4, 10, 255),
        stroke_w=int(round(5 * sc)),
        glow_rgb=None,
        shadow_off=(0, int(4 * sc)),
    )

    # Official Terraria purple Boss Awake alert bar
    im = draw_terraria_alert_bar(im, x_left, int(round(746 * sc)), sc, "世界吞噬怪苏醒了！", centered=False)

    out_path = OUT_DIR / "cover_16x9.png"
    im.convert("RGB").save(out_path, optimize=True)
    print(f"[COVER] Saved {out_path} ({w}x{h})")


def build_4x3():
    w, h = 1600, 1200
    sc = h / 1200.0
    base = enhance_base_art(Image.open(BASE_LANDSCAPE))
    # Anchor x=0.61 keeps 100% of Eater of Worlds coil + Lao Zhou while shifting him cleanly right of upper-left title!
    im = fit_cover_crop(base, w, h, anchor_x=0.61, anchor_y=0.5)
    im = apply_scrims(im, "left_4x3")
    im = apply_subtle_vhs_texture(im)

    im = draw_hazard_stripe_bar(im, (0, 0, w, int(12 * sc)), stripe_w=26, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(12 * sc), w, h), stripe_w=26, angle_shift=14, alpha=215)

    im = draw_viewfinder_hud(im, sc * 1.04, cam_text="REC  1998-07-15  //  MINECAM-07", right_text="FILE  TR-ANOMALY-02")

    x_left = int(round(78 * sc))

    # Compact upper-left title stack ending ABOVE y=500 so Lao Zhou's yellow hard hat & headlamp beam are 100% unobstructed!
    im = draw_series_badge(im, x_left, int(round(134 * sc)), sc * 0.94, centered=False, include_subpill=True)

    f_l1 = load_cn_font(124 * sc, weight=900)
    f_l2 = load_cn_font(118 * sc, weight=900)
    im = draw_poster_text(
        im,
        (x_left - int(4 * sc), int(round(222 * sc))),
        "地下184米",
        f_l1,
        fill=(255, 255, 255, 255),
        stroke_fill=(8, 6, 12, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 255, 255),
        glow_alpha=42,
        glow_radius=12,
        shadow_off=(0, int(9 * sc)),
    )
    im = draw_poster_text(
        im,
        (x_left - int(4 * sc), int(round(376 * sc))),
        "岩壁睁眼了",
        f_l2,
        fill=(255, 212, 34, 255),
        stroke_fill=(16, 10, 6, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 190, 20),
        glow_alpha=92,
        glow_radius=18,
        shadow_off=(0, int(9 * sc)),
    )

    # Bottom-left Terraria alert bar + archive caption neatly anchored at bottom over dark rock/rails!
    im = draw_terraria_alert_bar(im, x_left, int(round(926 * sc)), sc * 1.04, "世界吞噬怪苏醒了！", centered=False)
    f_sub = load_cn_font(30 * sc, weight=700)
    im = draw_poster_text(
        im,
        (x_left + int(2 * sc), int(round(1044 * sc))),
        "1998.07.15  07号深井爆破事故录像（已封存）",
        f_sub,
        fill=(232, 236, 240, 245),
        stroke_fill=(6, 4, 10, 255),
        stroke_w=int(round(5 * sc)),
        shadow_off=(0, int(4 * sc)),
    )

    out_path = OUT_DIR / "cover_4x3.png"
    im.convert("RGB").save(out_path, optimize=True)
    print(f"[COVER] Saved {out_path} ({w}x{h})")


def build_3x4():
    w, h = 1200, 1600
    sc = w / 1200.0
    base = enhance_base_art(Image.open(BASE_PORTRAIT))
    # Anchor y=0.61 shifts monster + miner slightly up so full yellow hi-vis vest & headlamp stay cleanly above title!
    im = fit_cover_crop(base, w, h, anchor_x=0.5, anchor_y=0.61)
    im = apply_scrims(im, "portrait")
    im = apply_subtle_vhs_texture(im)

    im = draw_hazard_stripe_bar(im, (0, 0, w, int(13 * sc)), stripe_w=24, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(13 * sc), w, h), stripe_w=24, angle_shift=14, alpha=215)

    im = draw_viewfinder_hud(im, sc * 0.96, cam_text="REC  1998-07-15  //  MINECAM-07", right_text="TR-ANOMALY-02")

    # Top centered series badge + sealed-shaft warning tag cleanly above monster crown
    im = draw_series_badge(im, w // 2, int(round(104 * sc)), sc * 0.96, centered=True, include_subpill=True)

    # Bottom centered giant 2-line Anomaly Archive headline sitting cleanly below Lao Zhou's hi-vis vest!
    f_l1 = load_cn_font(134 * sc, weight=900)
    f_l2 = load_cn_font(128 * sc, weight=900)
    im = draw_poster_text(
        im,
        (w // 2, int(round(1070 * sc))),
        "地下184米",
        f_l1,
        fill=(255, 255, 255, 255),
        stroke_fill=(8, 6, 12, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 255, 255),
        glow_alpha=45,
        glow_radius=12,
        shadow_off=(0, int(9 * sc)),
        anchor="mt",
    )
    im = draw_poster_text(
        im,
        (w // 2, int(round(1224 * sc))),
        "岩壁睁眼了",
        f_l2,
        fill=(255, 212, 34, 255),
        stroke_fill=(16, 10, 6, 255),
        stroke_w=int(round(11 * sc)),
        glow_rgb=(255, 190, 20),
        glow_alpha=95,
        glow_radius=18,
        shadow_off=(0, int(9 * sc)),
        anchor="mt",
    )

    # Official Terraria purple status bar + dossier caption
    im = draw_terraria_alert_bar(im, w // 2, int(round(1386 * sc)), sc * 0.98, "世界吞噬怪苏醒了！", centered=True)

    f_sub = load_cn_font(29 * sc, weight=700)
    im = draw_poster_text(
        im,
        (w // 2, int(round(1494 * sc))),
        "1998.07.15 07号深井封存录像 // 72处生命体征",
        f_sub,
        fill=(228, 232, 238, 245),
        stroke_fill=(6, 4, 10, 255),
        stroke_w=int(round(5 * sc)),
        shadow_off=(0, int(4 * sc)),
        anchor="mt",
    )

    out_path = OUT_DIR / "cover_3x4.png"
    im.convert("RGB").save(out_path, optimize=True)
    print(f"[COVER] Saved {out_path} ({w}x{h})")


def build_9x16():
    w, h = 1080, 1920
    sc = w / 1080.0
    base = enhance_base_art(Image.open(BASE_PORTRAIT))
    im = fit_cover_crop(base, w, h, anchor_x=0.5, anchor_y=0.5)
    im = apply_scrims(im, "portrait")
    im = apply_subtle_vhs_texture(im)

    im = draw_hazard_stripe_bar(im, (0, 0, w, int(14 * sc)), stripe_w=24, angle_shift=14, alpha=215)
    im = draw_hazard_stripe_bar(im, (0, h - int(14 * sc), w, h), stripe_w=24, angle_shift=14, alpha=215)

    im = draw_viewfinder_hud(im, sc * 0.94, cam_text="REC  1998-07-15  //  MINECAM-07", right_text="TR-ANOMALY-02")

    # Top centered series badge + sealed-shaft pill (sits cleanly over dark mine ceiling above monster!)
    im = draw_series_badge(im, w // 2, int(round(188 * sc)), sc * 0.96, centered=True, include_subpill=True)

    # Bottom centered giant 2-line Anomaly Archive headline (cleanly below Lao Zhou's full figure & boots!)
    f_l1 = load_cn_font(140 * sc, weight=900)
    f_l2 = load_cn_font(134 * sc, weight=900)
    im = draw_poster_text(
        im,
        (w // 2, int(round(1326 * sc))),
        "地下184米",
        f_l1,
        fill=(255, 255, 255, 255),
        stroke_fill=(8, 6, 12, 255),
        stroke_w=int(round(12 * sc)),
        glow_rgb=(255, 255, 255),
        glow_alpha=45,
        glow_radius=12,
        shadow_off=(0, int(10 * sc)),
        anchor="mt",
    )
    im = draw_poster_text(
        im,
        (w // 2, int(round(1494 * sc))),
        "岩壁睁眼了",
        f_l2,
        fill=(255, 212, 34, 255),
        stroke_fill=(16, 10, 6, 255),
        stroke_w=int(round(12 * sc)),
        glow_rgb=(255, 190, 20),
        glow_alpha=95,
        glow_radius=18,
        shadow_off=(0, int(10 * sc)),
        anchor="mt",
    )

    # Official Terraria purple status bar + dossier info
    im = draw_terraria_alert_bar(im, w // 2, int(round(1668 * sc)), sc * 1.0, "世界吞噬怪苏醒了！", centered=True)

    f_sub = load_cn_font(29 * sc, weight=700)
    im = draw_poster_text(
        im,
        (w // 2, int(round(1782 * sc))),
        "1998.07.15 07号深井封存录像 // 72处生命体征",
        f_sub,
        fill=(228, 232, 238, 245),
        stroke_fill=(6, 4, 10, 255),
        stroke_w=int(round(5 * sc)),
        shadow_off=(0, int(4 * sc)),
        anchor="mt",
    )

    out_path = OUT_DIR / "cover_9x16.png"
    im.convert("RGB").save(out_path, optimize=True)
    print(f"[COVER] Saved {out_path} ({w}x{h})")


if __name__ == "__main__":
    build_16x9()
    build_4x3()
    build_3x4()
    build_9x16()
    print("[COVER] All 4 EP02 covers generated successfully!")
