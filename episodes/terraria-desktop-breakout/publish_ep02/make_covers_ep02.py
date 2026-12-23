import math
import os
import random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---------- Paths ----------
OUT_DIR = r"C:\github\ai-video\episodes\terraria-desktop-breakout\publish_ep02"
BG_PATH = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\cosmic_mountain_wallpaper_bg_1797619194385.jpg"
GAME_SHOT = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\.user_uploaded\media_1797609492440_ebfe67ad.jpg"
ASSET_DIR = r"C:\Users\11374\AppData\Local\Temp\TerrariaDesktopBreakout"
MOD_TEX = r"C:\Users\11374\Documents\My Games\Terraria\tModLoader\ModSources\TerrariaChaosLab\Assets\Textures"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

os.makedirs(OUT_DIR, exist_ok=True)

# ---------- Load crisp authentic assets (NO EP02 video screenshots!) ----------
bg_raw = Image.open(BG_PATH).convert("RGBA")
shot_raw = Image.open(GAME_SHOT).convert("RGBA")
# Clean dark Terraria night forest interior crop — ZERO old hotbar, ZERO old buff icon, ZERO old hearts/minimap!
game_interior = shot_raw.crop((208, 198, 666, 422))
game_interior = ImageEnhance.Brightness(game_interior).enhance(1.68)
game_interior = ImageEnhance.Contrast(game_interior).enhance(1.18)
game_interior = ImageEnhance.Color(game_interior).enhance(1.32)

eoc_sheet = Image.open(os.path.join(ASSET_DIR, "eoc.png")).convert("RGBA")
# Frame 4 (index 4 of 6) = iconic wide open toothed Phase 2 mouth!
eoc_fh = eoc_sheet.height // 6
eoc_p2 = eoc_sheet.crop((0, 4 * eoc_fh, eoc_sheet.width, 5 * eoc_fh))
# Trim empty transparent padding for tight dramatic sizing
eoc_bbox = eoc_p2.getbbox()
if eoc_bbox:
    eoc_p2 = eoc_p2.crop(eoc_bbox)

servant_sheet = Image.open(os.path.join(ASSET_DIR, "servant.png")).convert("RGBA")
sv_fh = servant_sheet.height // 2
sv_frame = servant_sheet.crop((0, 0, servant_sheet.width, sv_fh))
sv_bbox = sv_frame.getbbox()
if sv_bbox:
    sv_frame = sv_frame.crop(sv_bbox)

heart_src = Image.open(os.path.join(ASSET_DIR, "ui_heart.png")).convert("RGBA")
heart2_src = Image.open(os.path.join(ASSET_DIR, "ui_heart2.png")).convert("RGBA")
mana_src = Image.open(os.path.join(ASSET_DIR, "ui_mana.png")).convert("RGBA")

bubble_q_sheet = Image.open(os.path.join(MOD_TEX, "BubbleConfused.png")).convert("RGBA")
bubble_q3 = bubble_q_sheet.crop((0, 4 * 64, 80, 5 * 64))  # crisp '???' bubble

bubble_h_sheet = Image.open(os.path.join(MOD_TEX, "BubbleThinkHeart.png")).convert("RGBA")
bubble_heart = bubble_h_sheet.crop((0, 64, 80, 128))  # clean hand-drawn pulsing heart thought bubble!


def f_bold(sz):
    return ImageFont.truetype(FONT_BOLD, sz)


def f_reg(sz):
    return ImageFont.truetype(FONT_REG, sz)


def cover_crop(img, tw, th):
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    resized = img.resize((nw, nh), Image.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return resized.crop((x0, y0, x0 + tw, y0 + th))


def add_glow_circle(canvas, cx, cy, radius, color_rgb, max_alpha=155):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 22
    for i in range(steps, 0, -1):
        t = i / steps
        r = radius * t
        a = int(max_alpha * ((1 - t) ** 1.65))
        if a > 0:
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*color_rgb, a))
    return Image.alpha_composite(canvas, layer)


def add_vignette(canvas, strength=140):
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    max_pad = int(min(w, h) * 0.32)
    steps = 28
    step = max(1, max_pad / steps)
    width = max(2, int(step) + 3)
    for i in range(steps):
        pad = int(i * step)
        if w - pad <= pad or h - pad <= pad:
            break
        a = int(strength * ((1 - i / steps) ** 2.2))
        d.rectangle((pad, pad, w - pad, h - pad), outline=(4, 2, 12, a), width=width)
    return Image.alpha_composite(canvas, layer)


def paste_centered(canvas, sprite, cx, cy, scale=1.0, rot_deg=0.0, flip_x=False, nearest=True,
                   shadow=True, shadow_offset=(0, 14), shadow_blur=18, shadow_alpha=175):
    s = sprite.copy()
    if flip_x:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    nw = max(1, int(round(s.width * scale)))
    nh = max(1, int(round(s.height * scale)))
    s = s.resize((nw, nh), Image.NEAREST if nearest else Image.LANCZOS)
    if abs(rot_deg) > 0.1:
        s = s.rotate(-rot_deg, resample=Image.NEAREST if nearest else Image.BICUBIC, expand=True)
    px = int(round(cx - s.width / 2))
    py = int(round(cy - s.height / 2))
    if shadow:
        pad = int(shadow_blur * 2) + 4
        sh = Image.new("RGBA", (s.width + pad * 2, s.height + pad * 2), (0, 0, 0, 0))
        alpha = s.split()[3].point(lambda a: int(a * shadow_alpha / 255))
        sh.paste((0, 0, 0, 255), (pad, pad), mask=alpha)
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
        canvas.alpha_composite(sh, (px - pad + shadow_offset[0], py - pad + shadow_offset[1]))
    canvas.alpha_composite(s, (px, py))
    return (px, py, s.width, s.height)


def draw_speed_rays(canvas, cx, cy, count=14, min_r=150, max_r=460, color=(255, 220, 225, 95), seed=42):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        r0 = rng.uniform(min_r * 0.85, min_r * 1.25)
        r1 = rng.uniform(min_r * 1.4, max_r)
        w = rng.choice([2, 3])
        d.line(
            [(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
             (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
            fill=color,
            width=w,
        )
    return Image.alpha_composite(canvas, layer)


def draw_shards(canvas, cx, cy, count=12, min_r=110, max_r=210, seed=7):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        dist = rng.uniform(min_r, max_r)
        sx = cx + math.cos(ang) * dist
        sy = cy + math.sin(ang) * dist
        sz = rng.uniform(9, 22)
        a0 = rng.uniform(0, math.pi * 2)
        pts = [
            (sx + math.cos(a0) * sz, sy + math.sin(a0) * sz),
            (sx + math.cos(a0 + 2.1) * sz * 0.72, sy + math.sin(a0 + 2.1) * sz * 0.72),
            (sx + math.cos(a0 + 4.3) * sz * 0.55, sy + math.sin(a0 + 4.3) * sz * 0.55),
        ]
        col = rng.choice([(200, 240, 255, 225), (255, 255, 255, 235), (255, 130, 148, 215)])
        d.polygon(pts, fill=col, outline=(255, 255, 255, 240))
    return Image.alpha_composite(canvas, layer)


def draw_taskbar(canvas, bar_h=44):
    w, h = canvas.size
    bar = Image.new("RGBA", (w, bar_h), (18, 20, 30, 220))
    d = ImageDraw.Draw(bar)
    d.line((0, 0, w, 0), fill=(255, 255, 255, 55), width=1)
    # Sleek minimalist Win11-style centered icon dots (matching EP01!)
    cx = w // 2
    cy = bar_h // 2
    # Start icon
    for dx in (-7, 1):
        for dy in (-7, 1):
            d.rectangle((cx - 125 + dx, cy + dy, cx - 125 + dx + 5, cy + dy + 5), fill=(72, 182, 255, 255))
    # Search pill
    d.rounded_rectangle((cx - 98, cy - 9, cx - 18, cy + 9), radius=9, fill=(255, 255, 255, 32), outline=(255, 255, 255, 50), width=1)
    # App dots
    colors = [(58, 152, 245), (250, 198, 56), (62, 196, 118), (236, 92, 92), (168, 108, 238), (244, 152, 62)]
    for i, c in enumerate(colors):
        ix = cx + 10 + i * 28
        d.rounded_rectangle((ix - 8, cy - 8, ix + 8, cy + 8), radius=4, fill=(*c, 240))
    # Clock right
    d.text((w - 22, cy), "01:16", font=f_reg(max(14, int(bar_h * 0.36))), fill=(225, 228, 238, 210), anchor="rm")
    canvas.alpha_composite(bar, (0, h - bar_h))
    return canvas


def build_clean_window(win_w, win_h, title_h=44, hearts_total=10, hearts_missing=4, mana_total=7, mana_missing=3):
    win = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(win)
    # Crisp clean Win11 window frame
    d.rounded_rectangle((0, 0, win_w - 1, win_h - 1), radius=12, fill=(242, 243, 246, 255), outline=(255, 255, 255, 225), width=2)
    inner_h = win_h - title_h - 4
    inner_w = win_w - 6
    interior = cover_crop(game_interior, inner_w, inner_h)
    # Subtle atmospheric night vignette inside window (keeps trees legible while making hearts & boss pop!)
    dark = Image.new("RGBA", interior.size, (8, 12, 28, 36))
    interior = Image.alpha_composite(interior, dark)
    win.paste(interior, (3, title_h))
    d.rectangle((2, title_h, win_w - 3, win_h - 3), outline=(255, 255, 255, 75), width=2)

    # Clean Title bar: emerald icon + plain '泰拉瑞亚'
    icon_sz = int(title_h * 0.46)
    ix, iy = 16, (title_h - icon_sz) // 2
    d.rounded_rectangle((ix, iy, ix + icon_sz, iy + icon_sz), radius=4, fill=(76, 192, 72, 255), outline=(38, 102, 36, 255), width=2)
    d.text((ix + icon_sz + 10, title_h // 2), "泰拉瑞亚", font=f_reg(max(16, int(title_h * 0.42))), fill=(30, 32, 40, 255), anchor="lm")

    # Standard Win11 Min / Max / Close buttons
    btn_w = int(title_h * 1.2)
    cy = title_h // 2
    mx = win_w - btn_w * 3 + btn_w // 2
    d.line((mx - 6, cy, mx + 6, cy), fill=(52, 52, 58, 255), width=2)
    rx = win_w - btn_w * 2 + btn_w // 2
    d.rectangle((rx - 5, cy - 5, rx + 5, cy + 5), outline=(52, 52, 58, 255), width=2)
    xx = win_w - btn_w + btn_w // 2
    d.line((xx - 5, cy - 5, xx + 5, cy + 5), fill=(52, 52, 58, 255), width=2)
    d.line((xx - 5, cy + 5, xx + 5, cy - 5), fill=(52, 52, 58, 255), width=2)

    # Authentic crisp RED Heart bar (2 rows! Left side of top row eaten out right next to EoC's jaw!)
    h_scale = max(1.35, min(2.35, win_w / 460.0))
    hw = int(round(heart_src.width * h_scale))
    hh = int(round(heart_src.height * h_scale))
    step_x = int(round(hw * 1.12))
    right_margin = max(62, int(hw * 1.9))
    start_x = win_w - right_margin - (hearts_total - 1) * step_x
    hy_top = title_h + int(22 + hh * 0.1)
    row_gap = int(round(hh * 1.18))

    # Empty dark crimson hollow outline for bitten heart slots
    hollow = heart_src.resize((hw, hh), Image.NEAREST)
    hollow_mask = hollow.split()[3].point(lambda a: int(a * 0.72))
    hollow_fill = Image.new("RGBA", hollow.size, (32, 12, 20, 145))
    hollow_edge = hollow_mask.filter(ImageFilter.FIND_EDGES).point(lambda a: min(255, int(a * 1.35)))
    hollow_rim = Image.new("RGBA", hollow.size, (255, 86, 114, 150))

    for i in range(hearts_total):
        hx = start_x + i * step_x
        if i < hearts_missing:
            # Leftmost top-row hearts bitten right out beside EoC's roaring mouth!
            win.paste(hollow_fill, (hx - hw // 2, hy_top), mask=hollow_mask)
            win.paste(hollow_rim, (hx - hw // 2, hy_top), mask=hollow_edge)
        else:
            paste_centered(win, heart_src, hx, hy_top + hh // 2, scale=h_scale, nearest=True, shadow=True, shadow_offset=(0, 3), shadow_blur=4, shadow_alpha=120)

    # Second row of crisp red hearts (authentic 400HP Terraria look!)
    for i in range(hearts_total):
        hx = start_x + i * step_x
        paste_centered(win, heart_src, hx, hy_top + row_gap + hh // 2, scale=h_scale, nearest=True, shadow=True, shadow_offset=(0, 3), shadow_blur=4, shadow_alpha=120)

    # Vertical Mana Star column on right edge (top eaten hollow, bottom glowing blue!)
    m_scale = h_scale * 0.92
    mw = int(round(mana_src.width * m_scale))
    mh = int(round(mana_src.height * m_scale))
    mx_col = win_w - max(28, int(mw * 0.9))
    my_start = hy_top + int(hh * 0.05)
    ms_base = mana_src.resize((mw, mh), Image.NEAREST)
    ms_mask = ms_base.split()[3].point(lambda a: int(a * 0.65))
    ms_fill = Image.new("RGBA", ms_base.size, (14, 22, 48, 135))
    ms_edge = ms_mask.filter(ImageFilter.FIND_EDGES).point(lambda a: min(255, int(a * 1.25)))
    ms_rim = Image.new("RGBA", ms_base.size, (96, 175, 255, 145))

    for i in range(mana_total):
        my = my_start + i * int(round(mh * 1.12))
        if i < mana_missing:
            # Top blue stars eaten out!
            win.paste(ms_fill, (mx_col - mw // 2, my), mask=ms_mask)
            win.paste(ms_rim, (mx_col - mw // 2, my), mask=ms_edge)
        else:
            paste_centered(win, mana_src, mx_col, my + mh // 2, scale=m_scale, nearest=True, shadow=True, shadow_offset=(0, 3), shadow_blur=4, shadow_alpha=120)

    # Shattered crack lines where giant EoC bursts through the top border!
    bcx = int(win_w * 0.42)
    for ang, ln in [(15, 115), (46, 88), (134, 108), (168, 125), (82, 72), (110, 78)]:
        rad = math.radians(ang)
        ex = bcx + math.cos(rad) * ln
        ey = title_h * 0.72 + math.sin(rad) * ln
        mx1 = (bcx + ex) * 0.5 + math.sin(rad) * 7
        my1 = (title_h * 0.72 + ey) * 0.5 - math.cos(rad) * 7
        d.line([(bcx, title_h * 0.72), (mx1, my1), (ex, ey)], fill=(255, 255, 255, 210), width=2)

    return win


def draw_clean_headline(canvas, x, y, eyebrow, line1, line2_parts, subline=None,
                        eye_sz=28, main_sz=92, sub_sz=26, center=False):
    """
    Ultra-clean modern typography (ZERO yellow comic outline, ZERO tilted red box, ZERO cheesy pills!).
    line2_parts = list of (text, rgba) segments so we can accent ONE word (e.g. '血条' in crimson!).
    """
    rgba = canvas.convert("RGBA")
    fe = f_reg(eye_sz)
    fm = f_bold(main_sz)
    fs = f_reg(sub_sz)

    # Measure widths
    def tracked_w(text, font, tr):
        return sum(font.getbbox(c)[2] - font.getbbox(c)[0] for c in text) + tr * max(0, len(text) - 1)

    ew = tracked_w(eyebrow, fe, 8)
    l1w = fm.getbbox(line1)[2] - fm.getbbox(line1)[0]
    l2w = sum(fm.getbbox(t)[2] - fm.getbbox(t)[0] for t, _ in line2_parts)

    sh = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    fg = ImageDraw.Draw(rgba)

    # Eyebrow (subtle tracked white)
    ex = x - ew // 2 if center else x + 4
    cur = ex
    for ch in eyebrow:
        cw = fe.getbbox(ch)[2] - fe.getbbox(ch)[0]
        sd.text((cur, y + 2), ch, font=fe, fill=(0, 0, 0, 150))
        fg.text((cur, y), ch, font=fe, fill=(228, 232, 246, 220))
        cur += cw + 8

    # Subtle accent bar next to eyebrow? Keep pure minimalist (no clutter!)
    y1 = y + eye_sz + 14
    lx1 = x - l1w // 2 if center else x
    sd.text((lx1, y1 + 5), line1, font=fm, fill=(0, 0, 0, 185))
    fg.text((lx1, y1), line1, font=fm, fill=(255, 255, 255, 255))

    y2 = y1 + int(main_sz * 1.12)
    cur2 = x - l2w // 2 if center else x
    for txt, col in line2_parts:
        sd.text((cur2, y2 + 5), txt, font=fm, fill=(0, 0, 0, 190))
        fg.text((cur2, y2), txt, font=fm, fill=col)
        cur2 += fm.getbbox(txt)[2] - fm.getbbox(txt)[0]

    if subline:
        ys = y2 + int(main_sz * 1.24)
        sw = tracked_w(subline, fs, 3)
        sx = x - sw // 2 if center else x + 4
        cur = sx
        for ch in subline:
            cw = fs.getbbox(ch)[2] - fs.getbbox(ch)[0]
            sd.text((cur, ys + 2), ch, font=fs, fill=(0, 0, 0, 160))
            fg.text((cur, ys), ch, font=fs, fill=(220, 224, 240, 215))
            cur += cw + 3

    sh = sh.filter(ImageFilter.GaussianBlur(radius=9))
    # Composite shadow UNDER text by drawing fresh fg on top of blurred shadow
    out = Image.alpha_composite(canvas.convert("RGBA"), sh)
    d2 = ImageDraw.Draw(out)
    cur = ex
    for ch in eyebrow:
        cw = fe.getbbox(ch)[2] - fe.getbbox(ch)[0]
        d2.text((cur, y), ch, font=fe, fill=(228, 232, 246, 220))
        cur += cw + 8
    d2.text((lx1, y1), line1, font=fm, fill=(255, 255, 255, 255))
    cur2 = x - l2w // 2 if center else x
    for txt, col in line2_parts:
        d2.text((cur2, y2), txt, font=fm, fill=col)
        cur2 += fm.getbbox(txt)[2] - fm.getbbox(txt)[0]
    if subline:
        ys = y2 + int(main_sz * 1.24)
        sw = tracked_w(subline, fs, 3)
        sx = x - sw // 2 if center else x + 4
        cur = sx
        for ch in subline:
            cw = fs.getbbox(ch)[2] - fs.getbbox(ch)[0]
            d2.text((cur, ys), ch, font=fs, fill=(220, 224, 240, 215))
            cur += cw + 3
    return out


CRIMSON = (255, 76, 108, 255)
WHITE = (255, 255, 255, 255)


def build_16x9():
    w, h = 1280, 720
    canvas = cover_crop(bg_raw, w, h)
    canvas = add_vignette(canvas, 130)
    canvas = add_glow_circle(canvas, 845, 235, 315, (220, 48, 86), max_alpha=125)
    canvas = draw_speed_rays(canvas, 845, 235, count=16, min_r=170, max_r=470, color=(255, 195, 210, 78), seed=12)

    # Clean Win11 game window positioned right (same heroic balance as EP01!)
    win_w, win_h = 684, 384
    wx, wy = 548, 286
    win = build_clean_window(win_w, win_h, title_h=38, hearts_total=9, hearts_missing=4, mana_total=7, mana_missing=3)
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((wx, wy + 12, wx + win_w, wy + win_h + 12), radius=14, fill=(0, 0, 0, 175))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=22))
    canvas = Image.alpha_composite(canvas, sh)
    canvas.alpha_composite(win, (wx, wy))

    # Shattered glass shards radiating around breach edge (BEHIND EoC face, clear of heart row!)
    canvas = draw_shards(canvas, 812, 290, count=10, min_r=120, max_r=195, seed=19)

    # GIANT Eye of Cthulhu bursting OUT of the top edge — rot_deg=-34 aims roaring jaws RIGHT at the missing hearts!
    canvas = paste_eoc_hero(canvas, cx=812, cy=218, scale=2.38, rot_deg=-34)

    # Flying Hearts + Mana Star erupting between the eaten slots and EoC's jaws!
    paste_centered(canvas, heart_src, 972, 314, scale=2.12, rot_deg=-18, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, heart_src, 908, 344, scale=1.65, rot_deg=14, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, mana_src, 1142, 232, scale=1.95, rot_deg=22, nearest=True, shadow_blur=8, shadow_alpha=135)

    # 2 crisp Servants fanning out cleanly onto desktop sky (leaving mana column 100% unobstructed!)
    paste_centered(canvas, sv_frame, 616, 134, scale=1.72, rot_deg=132, nearest=True, shadow_blur=8, shadow_alpha=130)
    paste_centered(canvas, sv_frame, 1088, 128, scale=1.68, rot_deg=222, nearest=True, shadow_blur=8, shadow_alpha=130)

    # Clean heart thought bubble peeking beside the giant EoC!
    paste_centered(canvas, bubble_heart, 672, 74, scale=1.18, rot_deg=-6, nearest=True, shadow_blur=10, shadow_alpha=120)

    canvas = draw_taskbar(canvas, 44)
    # Sleek minimalist headline on the left
    canvas = draw_clean_headline(
        canvas, 68, 200,
        eyebrow="泰拉瑞亚",
        line1="克眼爬出窗口",
        line2_parts=[("把我", WHITE), ("血条", CRIMSON), ("吃了", WHITE)],
        subline="咬弓 · 吐蓝星 · 晃吐红心",
        eye_sz=28, main_sz=76, sub_sz=25, center=False
    )
    canvas.convert("RGB").save(os.path.join(OUT_DIR, "cover_16x9.png"))


def paste_eoc_hero(canvas, cx, cy, scale, rot_deg):
    # Subtle red-magenta rim glow behind EoC to pop sharply against purple sky
    canvas = add_glow_circle(canvas, cx, cy, int(110 * scale * 0.72), (255, 58, 86), max_alpha=90)
    paste_centered(canvas, eoc_p2, cx, cy, scale=scale, rot_deg=rot_deg, nearest=True,
                   shadow=True, shadow_offset=(0, 18), shadow_blur=24, shadow_alpha=195)
    return canvas


def build_4x3():
    w, h = 1280, 960
    canvas = cover_crop(bg_raw, w, h)
    canvas = add_vignette(canvas, 130)
    canvas = add_glow_circle(canvas, 575, 455, 340, (220, 48, 86), max_alpha=120)
    canvas = draw_speed_rays(canvas, 575, 455, count=16, min_r=190, max_r=540, color=(255, 195, 210, 76), seed=24)

    win_w, win_h = 1040, 408
    wx, wy = (w - win_w) // 2, 494
    win = build_clean_window(win_w, win_h, title_h=44, hearts_total=10, hearts_missing=4, mana_total=7, mana_missing=3)
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((wx, wy + 14, wx + win_w, wy + win_h + 14), radius=14, fill=(0, 0, 0, 180))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=24))
    canvas = Image.alpha_composite(canvas, sh)
    canvas.alpha_composite(win, (wx, wy))

    canvas = draw_shards(canvas, 520, 504, count=10, min_r=145, max_r=225, seed=31)
    canvas = paste_eoc_hero(canvas, cx=520, cy=455, scale=2.55, rot_deg=-32)

    paste_centered(canvas, heart_src, 718, 550, scale=2.3, rot_deg=-16, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, heart_src, 654, 588, scale=1.8, rot_deg=12, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, mana_src, 1020, 442, scale=2.05, rot_deg=20, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, sv_frame, 260, 398, scale=1.85, rot_deg=138, nearest=True, shadow_blur=8, shadow_alpha=130)
    paste_centered(canvas, sv_frame, 955, 345, scale=1.85, rot_deg=218, nearest=True, shadow_blur=8, shadow_alpha=130)
    paste_centered(canvas, bubble_heart, 345, 355, scale=1.22, rot_deg=-8, nearest=True, shadow_blur=10, shadow_alpha=125)

    canvas = draw_taskbar(canvas, 50)
    canvas = draw_clean_headline(
        canvas, w // 2, 42,
        eyebrow="泰拉瑞亚",
        line1="克眼爬出窗口",
        line2_parts=[("把我", WHITE), ("血条", CRIMSON), ("吃了", WHITE)],
        subline=None,
        eye_sz=30, main_sz=86, center=True
    )
    canvas.convert("RGB").save(os.path.join(OUT_DIR, "cover_4x3.png"))


def build_3x4():
    w, h = 960, 1280
    canvas = cover_crop(bg_raw, w, h)
    canvas = add_vignette(canvas, 138)
    canvas = add_glow_circle(canvas, 445, 650, 320, (220, 48, 86), max_alpha=125)
    canvas = draw_speed_rays(canvas, 445, 650, count=16, min_r=170, max_r=500, color=(255, 195, 210, 76), seed=44)

    win_w, win_h = 840, 466
    wx, wy = (w - win_w) // 2, 728
    win = build_clean_window(win_w, win_h, title_h=44, hearts_total=8, hearts_missing=3, mana_total=7, mana_missing=3)
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((wx, wy + 14, wx + win_w, wy + win_h + 14), radius=14, fill=(0, 0, 0, 180))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=24))
    canvas = Image.alpha_composite(canvas, sh)
    canvas.alpha_composite(win, (wx, wy))

    canvas = draw_shards(canvas, 435, 736, count=14, min_r=140, max_r=230, seed=55)
    canvas = paste_eoc_hero(canvas, cx=425, cy=655, scale=2.55, rot_deg=-32)

    paste_centered(canvas, heart_src, 622, 745, scale=2.3, rot_deg=-18, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, heart_src, 560, 795, scale=1.85, rot_deg=15, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, mana_src, 782, 658, scale=2.1, rot_deg=22, nearest=True, shadow_blur=8, shadow_alpha=135)
    paste_centered(canvas, sv_frame, 155, 565, scale=1.9, rot_deg=134, nearest=True, shadow_blur=8, shadow_alpha=130)
    paste_centered(canvas, sv_frame, 770, 520, scale=1.92, rot_deg=224, nearest=True, shadow_blur=8, shadow_alpha=130)
    paste_centered(canvas, bubble_heart, 212, 468, scale=1.28, rot_deg=-8, nearest=True, shadow_blur=10, shadow_alpha=125)

    canvas = draw_taskbar(canvas, 56)
    canvas = draw_clean_headline(
        canvas, w // 2, 86,
        eyebrow="泰拉瑞亚",
        line1="克眼爬出窗口",
        line2_parts=[("把我", WHITE), ("血条", CRIMSON), ("吃了", WHITE)],
        subline="咬弓 · 吐蓝星 · 晃吐红心",
        eye_sz=32, main_sz=96, sub_sz=28, center=True
    )
    canvas.convert("RGB").save(os.path.join(OUT_DIR, "cover_3x4.png"))


def build_9x16():
    w, h = 1080, 1920
    canvas = cover_crop(bg_raw, w, h)
    canvas = add_vignette(canvas, 145)
    canvas = add_glow_circle(canvas, 485, 965, 390, (220, 48, 86), max_alpha=130)
    canvas = draw_speed_rays(canvas, 485, 965, count=18, min_r=210, max_r=620, color=(255, 195, 210, 76), seed=77)

    win_w, win_h = 948, 588
    wx, wy = (w - win_w) // 2, 1132
    win = build_clean_window(win_w, win_h, title_h=50, hearts_total=8, hearts_missing=3, mana_total=7, mana_missing=3)
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((wx, wy + 16, wx + win_w, wy + win_h + 16), radius=16, fill=(0, 0, 0, 185))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=28))
    canvas = Image.alpha_composite(canvas, sh)
    canvas.alpha_composite(win, (wx, wy))

    canvas = draw_shards(canvas, 480, 1138, count=16, min_r=175, max_r=275, seed=88)
    canvas = paste_eoc_hero(canvas, cx=475, cy=985, scale=3.15, rot_deg=-32)

    paste_centered(canvas, heart_src, 705, 1105, scale=2.7, rot_deg=-18, nearest=True, shadow_blur=10, shadow_alpha=135)
    paste_centered(canvas, heart_src, 635, 1175, scale=2.15, rot_deg=14, nearest=True, shadow_blur=10, shadow_alpha=135)
    paste_centered(canvas, mana_src, 895, 1018, scale=2.45, rot_deg=22, nearest=True, shadow_blur=10, shadow_alpha=135)
    paste_centered(canvas, sv_frame, 175, 865, scale=2.2, rot_deg=136, nearest=True, shadow_blur=10, shadow_alpha=130)
    paste_centered(canvas, sv_frame, 882, 825, scale=2.22, rot_deg=220, nearest=True, shadow_blur=10, shadow_alpha=130)
    paste_centered(canvas, bubble_heart, 245, 742, scale=1.48, rot_deg=-8, nearest=True, shadow_blur=12, shadow_alpha=130)

    canvas = draw_taskbar(canvas, 72)
    canvas = draw_clean_headline(
        canvas, w // 2, 215,
        eyebrow="泰拉瑞亚",
        line1="克眼爬出窗口",
        line2_parts=[("把我", WHITE), ("血条", CRIMSON), ("吃了", WHITE)],
        subline="咬弓 · 吐蓝星 · 晃吐红心",
        eye_sz=38, main_sz=114, sub_sz=32, center=True
    )
    canvas.convert("RGB").save(os.path.join(OUT_DIR, "cover_9x16.png"))


if __name__ == "__main__":
    build_16x9()
    build_4x3()
    build_3x4()
    build_9x16()
    print("Generated 4 EP01-style giant EoC covers in", OUT_DIR)
