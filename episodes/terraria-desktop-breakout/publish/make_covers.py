import math
import os
import random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---------- Paths ----------
BASE_DIR = r"C:\github\ai-video\episodes\terraria-desktop-breakout\publish"
BG_PATH = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\cosmic_mountain_wallpaper_bg_1797619194385.jpg"
GAME_SHOT = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\.user_uploaded\media_1797609492440_ebfe67ad.jpg"
ASSET_DIR = r"C:\Users\11374\AppData\Local\Temp\TerrariaDesktopBreakout"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

os.makedirs(BASE_DIR, exist_ok=True)

# ---------- Load real authentic assets ----------
bg_raw = Image.open(BG_PATH).convert("RGBA")
shot_raw = Image.open(GAME_SHOT).convert("RGBA")
# Clean interior crop (excludes old title bar, old fingertips, and bottom journey tab clipping)
game_interior = shot_raw.crop((172, 136, 849, 488))
game_interior = ImageEnhance.Brightness(game_interior).enhance(1.42)
game_interior = ImageEnhance.Contrast(game_interior).enhance(1.20)
game_interior = ImageEnhance.Color(game_interior).enhance(1.25)

head_src = Image.open(os.path.join(ASSET_DIR, "skeletron_head.png")).convert("RGBA")
hand_src = Image.open(os.path.join(ASSET_DIR, "skeletron_hand.png")).convert("RGBA")
bone_src = Image.open(os.path.join(ASSET_DIR, "bone_arm.png")).convert("RGBA")
close_btn_src = Image.open(os.path.join(ASSET_DIR, "ripped_close_btn.png")).convert("RGBA")
file0_src = Image.open(os.path.join(ASSET_DIR, "real_shell_file_0.png")).convert("RGBA")  # 高数作业.txt
file1_src = Image.open(os.path.join(ASSET_DIR, "real_shell_file_1.png")).convert("RGBA")  # 神秘压缩包.zip
file2_src = Image.open(os.path.join(ASSET_DIR, "real_shell_file_2.png")).convert("RGBA")  # 毕业论文_最终版_改12.txt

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

def add_glow_circle(canvas, cx, cy, radius, color_rgb, max_alpha=150):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 20
    for i in range(steps, 0, -1):
        t = i / steps
        r = radius * t
        a = int(max_alpha * ((1 - t) ** 1.65))
        if a <= 0:
            continue
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*color_rgb, a))
    return Image.alpha_composite(canvas, layer)

def add_vignette(canvas, strength=145):
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(28):
        pad = i * 16
        a = int(strength * ((1 - i / 28) ** 2.2))
        d.rectangle((pad, pad, w - pad, h - pad), outline=(4, 2, 12, a), width=18)
    return Image.alpha_composite(canvas, layer)

def paste_centered(canvas, sprite, cx, cy, scale=1.0, rot_deg=0.0, flip_x=False, nearest=False, shadow=False, shadow_offset=(0, 12), shadow_blur=16, shadow_alpha=170):
    s = sprite.copy()
    if flip_x:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    nw = max(1, int(round(s.width * scale)))
    nh = max(1, int(round(s.height * scale)))
    resample = Image.NEAREST if nearest else Image.LANCZOS
    s = s.resize((nw, nh), resample)
    if abs(rot_deg) > 0.1:
        s = s.rotate(-rot_deg, resample=Image.BICUBIC if not nearest else Image.NEAREST, expand=True)
    px = int(round(cx - s.width / 2))
    py = int(round(cy - s.height / 2))
    if shadow:
        sh = Image.new("RGBA", s.size, (0, 0, 0, 0))
        alpha = s.split()[3].point(lambda a: int(a * shadow_alpha / 255))
        sh.paste((0, 0, 0, 255), (0, 0), mask=alpha)
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
        canvas.alpha_composite(sh, (px + shadow_offset[0], py + shadow_offset[1]))
    canvas.alpha_composite(s, (px, py))
    return (px, py, s.width, s.height)

def draw_two_bone_arm(canvas, shoulder, hand_pos, bend_sign, scale):
    sx, sy = shoulder
    hx, hy = hand_pos
    dx, dy = hx - sx, hy - sy
    dist = math.hypot(dx, dy)
    if dist < 4:
        return
    ux, uy = dx / dist, dy / dist
    ox, oy = (-uy, ux) if bend_sign < 0 else (uy, -ux)
    spread = min(dist * 0.24, 95 * scale * 0.45)
    ex = (sx + hx) * 0.5 + ox * spread
    ey = (sy + hy) * 0.5 + oy * spread

    # Stretch slightly ONLY if very huge gap? Keep strictly 2 crisp original-proportion bones!
    for (ax, ay), (bx, by) in [((sx, sy), (ex, ey)), ((ex, ey), (hx, hy))]:
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        ang = math.degrees(math.atan2(by - ay, bx - ax)) - 90.0
        seg_len = math.hypot(bx - ax, by - ay)
        # Keep genuine Terraria bone proportions (2 segments total, slight uniform scale if very long reach)
        seg_scale = max(scale, seg_len / (bone_src.height * 1.15))
        paste_centered(canvas, bone_src, mx, my, scale=seg_scale, rot_deg=ang, nearest=True, shadow=True, shadow_offset=(0, 8), shadow_blur=10, shadow_alpha=155)

def build_win11_game_window(win_w, win_h, title_h=44, cracked_x=True):
    win = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(win)
    # Outer crisp border + title bar
    d.rounded_rectangle((0, 0, win_w - 1, win_h - 1), radius=12, fill=(242, 243, 246, 255), outline=(255, 255, 255, 220), width=2)
    # Game interior
    inner_h = win_h - title_h - 4
    inner_w = win_w - 6
    interior = cover_crop(game_interior, inner_w, inner_h)
    win.paste(interior, (3, title_h))
    # Subtle inner border line
    d.rectangle((2, title_h, win_w - 3, win_h - 3), outline=(40, 220, 255, 110), width=2)

    # Title bar icon (tiny emerald dot/pixel square) + text
    icon_sz = int(title_h * 0.48)
    ix, iy = 16, (title_h - icon_sz) // 2
    d.rounded_rectangle((ix, iy, ix + icon_sz, iy + icon_sz), radius=4, fill=(72, 188, 68, 255), outline=(36, 98, 34, 255), width=2)
    d.text((ix + icon_sz + 10, title_h // 2), "泰拉瑞亚：它爬出窗口了！", font=f_bold(max(16, int(title_h * 0.44))), fill=(25, 28, 36, 255), anchor="lm")

    # Min / Max buttons
    btn_w = int(title_h * 1.25)
    cy = title_h // 2
    # Minimize
    mx = win_w - btn_w * 3 + btn_w // 2
    d.line((mx - 7, cy, mx + 7, cy), fill=(50, 50, 55, 255), width=2)
    # Maximize
    rx = win_w - btn_w * 2 + btn_w // 2
    d.rectangle((rx - 6, cy - 6, rx + 6, cy + 6), outline=(50, 50, 55, 255), width=2)

    # Ripped X socket (empty shattered red hole!)
    if cracked_x:
        x0 = win_w - btn_w - 2
        d.rectangle((x0, 2, win_w - 3, title_h - 2), fill=(36, 12, 18, 255), outline=(255, 58, 58, 255), width=3)
        # Jagged crack radiating from missing X
        cx, cy2 = x0 + btn_w // 2, title_h // 2
        for ang, ln in [(155, 56), (185, 74), (210, 48), (125, 36)]:
            rad = math.radians(ang)
            ex, ey = cx + math.cos(rad) * ln, cy2 + math.sin(rad) * ln
            mx1 = (cx + ex) * 0.5 + math.sin(rad) * 7
            my1 = (cy2 + ey) * 0.5 - math.cos(rad) * 7
            d.line([(cx, cy2), (mx1, my1), (ex, ey)], fill=(255, 92, 92, 230), width=3)

    # Shattered glass cracks on top-center title bar where Skeletron burst through!
    bcx = int(win_w * 0.48)
    for ang, ln in [(15, 130), (38, 105), (142, 118), (168, 140), (75, 78), (105, 86), (195, 95)]:
        rad = math.radians(ang)
        p1 = (bcx + math.cos(rad) * ln * 0.42 + (ln % 9 - 4), title_h * 0.65 + math.sin(rad) * ln * 0.42)
        p2 = (bcx + math.cos(rad) * ln, title_h * 0.65 + math.sin(rad) * ln)
        d.line([(bcx, title_h * 0.65), p1, p2], fill=(220, 245, 255, 210), width=3)
        d.line([(bcx, title_h * 0.65), p1, p2], fill=(255, 255, 255, 255), width=1)
    # Bright crack rim highlight along burst hole
    d.line((bcx - 160, title_h, bcx + 160, title_h), fill=(255, 210, 80, 235), width=4)
    return win

def draw_taskbar(canvas, bar_h=56):
    w, h = canvas.size
    bar = Image.new("RGBA", (w, bar_h), (18, 16, 30, 215))
    d = ImageDraw.Draw(bar)
    d.line((0, 0, w, 0), fill=(255, 255, 255, 55), width=2)
    # Centered crisp Win11 icon dots
    cx = w // 2
    cy = bar_h // 2
    # Windows 4-pane logo
    lx = cx - 150
    s = 9
    for ox, oy in [(-s-1, -s-1), (1, -s-1), (-s-1, 1), (1, 1)]:
        d.rectangle((lx + ox, cy + oy, lx + ox + s, cy + oy + s), fill=(68, 182, 255, 255))
    # Search pill
    d.rounded_rectangle((cx - 115, cy - 12, cx - 20, cy + 12), radius=12, fill=(255, 255, 255, 34), outline=(255, 255, 255, 55), width=1)
    # App tiles
    colors = [(52, 168, 255), (255, 198, 52), (48, 212, 118), (242, 88, 92), (170, 120, 255), (255, 145, 52)]
    for i, c in enumerate(colors):
        tx = cx + 8 + i * 34
        d.rounded_rectangle((tx, cy - 11, tx + 22, cy + 11), radius=5, fill=(*c, 235))
    # Subtle clock on far right
    d.text((w - 28, cy), "02:36", font=f_reg(18), fill=(230, 232, 240, 220), anchor="rm")
    canvas.alpha_composite(bar, (0, h - bar_h))

def draw_shards(canvas, cx, cy, count=18, radius_min=55, radius_max=280, seed=42, tint=(210, 245, 255)):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        dist = rng.uniform(radius_min, radius_max)
        px = cx + math.cos(ang) * dist
        py = cy + math.sin(ang) * dist
        sz = rng.uniform(10, 30)
        pts = []
        for k in range(3):
            a2 = ang + k * 2.1 + rng.uniform(-0.4, 0.4)
            pts.append((px + math.cos(a2) * sz * rng.uniform(0.6, 1.3), py + math.sin(a2) * sz * rng.uniform(0.5, 1.2)))
        col = (*tint, rng.randint(155, 245))
        d.polygon(pts, fill=col, outline=(255, 255, 255, 235))
    canvas.alpha_composite(layer)

def draw_speed_lines(canvas, cx, cy, count=26, r_in=150, r_out=540, color=(255, 230, 120), alpha=95, seed=7):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        r1 = r_in + rng.uniform(-25, 65)
        r2 = r_out + rng.uniform(-90, 120)
        p1 = (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        p2 = (cx + math.cos(ang) * r2, cy + math.sin(ang) * r2)
        d.line([p1, p2], fill=(*color, rng.randint(alpha // 2, alpha)), width=rng.randint(2, 5))
    canvas.alpha_composite(layer)

def draw_pill_badge(canvas, cx, cy, text, font_size, bg=(228, 30, 42), fg=(255, 255, 255), border=(255, 232, 92), tilt=0.0):
    font = f_bold(font_size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = tmp.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = int(font_size * 0.72), int(font_size * 0.34)
    bw, bh = tw + pad_x * 2, th + pad_y * 2 + 6
    box = Image.new("RGBA", (bw + 24, bh + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle((12, 12, 12 + bw, 12 + bh), radius=bh // 2, fill=(*bg, 255), outline=(*border, 255), width=max(3, font_size // 10))
    d.text((12 + bw // 2, 12 + bh // 2), text, font=font, fill=(*fg, 255), anchor="mm")
    if abs(tilt) > 0.1:
        box = box.rotate(-tilt, resample=Image.BICUBIC, expand=True)
    # Drop shadow
    sh = Image.new("RGBA", box.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 190), (0, 0), mask=box.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    canvas.alpha_composite(sh, (int(cx - box.width / 2), int(cy - box.height / 2) + 6))
    canvas.alpha_composite(box, (int(cx - box.width / 2), int(cy - box.height / 2)))

def draw_banner_text(canvas, cx, cy, text, font_size, bg=(220, 22, 34), fg=(255, 255, 255), stroke=(20, 6, 12), tilt=-2.2):
    font = f_bold(font_size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = tmp.textbbox((0, 0), text, font=font, stroke_width=max(4, font_size // 16))
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = int(font_size * 0.48), int(font_size * 0.24)
    bw, bh = tw + pad_x * 2, th + pad_y * 2 + 6
    box = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    # Sharp skewed ribbon polygon
    sk = int(bh * 0.18)
    poly = [(20 + sk, 20), (20 + bw, 20), (20 + bw - sk, 20 + bh), (20, 20 + bh)]
    d.polygon(poly, fill=(*bg, 255), outline=(255, 232, 92, 255))
    d.line(poly + [poly[0]], fill=(255, 232, 92, 255), width=max(4, font_size // 16))
    d.text((20 + bw // 2, 20 + bh // 2 - 2), text, font=font, fill=(*fg, 255), anchor="mm",
           stroke_width=max(4, font_size // 16), stroke_fill=(*stroke, 255))
    if abs(tilt) > 0.1:
        box = box.rotate(-tilt, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", box.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 205), (0, 0), mask=box.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(sh, (int(cx - box.width / 2), int(cy - box.height / 2) + 10))
    canvas.alpha_composite(box, (int(cx - box.width / 2), int(cy - box.height / 2)))

def draw_stroked_text(canvas, cx, cy, text, font_size, fill=(255, 234, 42), stroke=(12, 6, 18), stroke_w=None, anchor="mm", glow_rgb=None):
    if stroke_w is None:
        stroke_w = max(6, int(font_size * 0.11))
    font = f_bold(font_size)
    # Soft outer glow if desired
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)
    if glow_rgb:
        dl.text((cx, cy), text, font=font, fill=(*glow_rgb, 185), anchor=anchor, stroke_width=stroke_w + 10, stroke_fill=(*glow_rgb, 140))
        layer = layer.filter(ImageFilter.GaussianBlur(16))
        canvas.alpha_composite(layer)
    # Hard offset shadow
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.text((cx + 6, cy + 10), text, font=font, fill=(0, 0, 0, 215), anchor=anchor, stroke_width=stroke_w, stroke_fill=(0, 0, 0, 215))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    canvas.alpha_composite(sh)
    # Crisp foreground
    d = ImageDraw.Draw(canvas)
    d.text((cx, cy), text, font=font, fill=(*fill, 255), anchor=anchor, stroke_width=stroke_w, stroke_fill=(*stroke, 255))

def draw_crit_tag(canvas, cx, cy, text="-160", font_size=56):
    draw_stroked_text(canvas, cx, cy, text, font_size, fill=(255, 76, 52), stroke=(28, 4, 8), stroke_w=max(6, font_size // 7), glow_rgb=(255, 45, 35))

def render_hero_scene(canvas, win_rect, head_pos, boss_scale, left_hand_pos, right_hand_pos, grabbed_file_pos, file_scale, ripped_x_pos, x_scale, crit_pos, crit_size, spare_files=None, bar_h=56, seed=42):
    wx, wy, ww, wh = win_rect
    # Speed lines & dramatic energy burst behind Skeletron bursting out of title bar
    burst_x, burst_y = head_pos[0], wy + 18
    canvas = add_glow_circle(canvas, burst_x, burst_y, int(360 * boss_scale * 0.48), (195, 70, 255), max_alpha=135)
    canvas = add_glow_circle(canvas, head_pos[0], head_pos[1], int(230 * boss_scale * 0.48), (255, 72, 65), max_alpha=110)
    draw_speed_lines(canvas, burst_x, burst_y, count=24, r_in=int(120 * boss_scale * 0.35), r_out=int(480 * boss_scale * 0.42), color=(255, 224, 130), alpha=80, seed=seed)

    # Real spare desktop files along desktop side
    if spare_files:
        for sprite, fx, fy, fs, frot in spare_files:
            paste_centered(canvas, sprite, fx, fy, scale=fs, rot_deg=frot, shadow=True, shadow_offset=(0, 8), shadow_blur=10, shadow_alpha=160)

    # Win11 real game window with shadow
    win = build_win11_game_window(ww, wh, title_h=max(36, int(ww * 0.04)), cracked_x=True)
    sh = Image.new("RGBA", (ww + 60, wh + 60), (0, 0, 0, 0))
    sh.paste((0, 0, 0, 215), (30, 36), mask=win.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    canvas.alpha_composite(sh, (wx - 30, wy - 24))
    canvas.alpha_composite(win, (wx, wy))

    # Shattered glass shards bursting upward from title bar + missing X
    draw_shards(canvas, burst_x, wy + 10, count=18, radius_min=35, radius_max=int(ww * 0.25), seed=seed)
    draw_shards(canvas, wx + ww - 26, wy + 20, count=10, radius_min=20, radius_max=110, seed=seed + 5, tint=(255, 130, 130))

    # Two authentic un-stretched 2-bone arms anchored to skull shoulders!
    l_shoulder = (head_pos[0] - 26 * boss_scale, head_pos[1] + 22 * boss_scale)
    r_shoulder = (head_pos[0] + 26 * boss_scale, head_pos[1] + 22 * boss_scale)
    draw_two_bone_arm(canvas, l_shoulder, left_hand_pos, -1, boss_scale)
    draw_two_bone_arm(canvas, r_shoulder, right_hand_pos, +1, boss_scale)

    # Real Hands (pixel-crisp NEAREST!)
    l_ang = math.degrees(math.atan2(left_hand_pos[1] - l_shoulder[1], left_hand_pos[0] - l_shoulder[0])) - 90.0
    r_ang = math.degrees(math.atan2(right_hand_pos[1] - r_shoulder[1], right_hand_pos[0] - r_shoulder[0])) - 90.0
    paste_centered(canvas, hand_src, left_hand_pos[0], left_hand_pos[1], scale=boss_scale * 0.96, rot_deg=l_ang * 0.32, flip_x=False, nearest=True, shadow=True, shadow_offset=(0, 10), shadow_blur=14)
    paste_centered(canvas, hand_src, right_hand_pos[0], right_hand_pos[1], scale=boss_scale * 0.96, rot_deg=r_ang * 0.32, flip_x=True, nearest=True, shadow=True, shadow_offset=(0, 10), shadow_blur=14)

    # Grabbed real Windows file icon + crit damage!
    if grabbed_file_pos:
        paste_centered(canvas, file2_src, grabbed_file_pos[0], grabbed_file_pos[1], scale=file_scale, rot_deg=-13, shadow=True, shadow_offset=(0, 10), shadow_blur=14)
    if crit_pos:
        draw_crit_tag(canvas, crit_pos[0], crit_pos[1], "-160", font_size=crit_size)

    # Ripped real X close button flying out!
    canvas = add_glow_circle(canvas, ripped_x_pos[0], ripped_x_pos[1], int(68 * x_scale * 0.55), (255, 50, 50), max_alpha=150)
    paste_centered(canvas, close_btn_src, ripped_x_pos[0], ripped_x_pos[1], scale=x_scale, rot_deg=24, nearest=False, shadow=True, shadow_offset=(0, 8), shadow_blur=10)

    # Giant Skeletron Head in front!
    paste_centered(canvas, head_src, head_pos[0], head_pos[1], scale=boss_scale * 1.15, rot_deg=-4, nearest=True, shadow=True, shadow_offset=(0, 14), shadow_blur=18, shadow_alpha=200)

    # Bottom real-style Win11 Taskbar
    if bar_h > 0:
        draw_taskbar(canvas, bar_h=bar_h)

    return canvas

# =========================================================
# 1) 16:9  (1920 x 1080) — Bilibili PC / Video Player / Universal
# =========================================================
def make_16x9():
    W, H = 1920, 1080
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=140)
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for x in range(0, 880, 8):
        a = int(150 * ((1 - x / 880) ** 1.4))
        sd.line((x, 0, x, H), fill=(6, 4, 16, a), width=10)
    c = Image.alpha_composite(c, scrim)

    c = render_hero_scene(
        c,
        win_rect=(835, 465, 1015, 555),
        head_pos=(1345, 325),
        boss_scale=2.95,
        left_hand_pos=(995, 470),
        right_hand_pos=(1715, 300),
        grabbed_file_pos=(945, 625),
        file_scale=1.18,
        ripped_x_pos=(1785, 185),
        x_scale=2.3,
        crit_pos=(1045, 735),
        crit_size=74,
        spare_files=[
            (file0_src, 130, 885, 0.90, -6),
            (file1_src, 305, 905, 0.90, 5),
        ],
        bar_h=52,
        seed=169,
    )

    draw_pill_badge(c, 355, 220, "真实实机 · 并非剪辑", 36, tilt=-2.4)
    draw_stroked_text(c, 405, 375, "爬出窗口了!", 130, fill=(255, 234, 42), glow_rgb=(255, 140, 20))
    draw_banner_text(c, 405, 535, "还扯飞了关闭键", 82, bg=(222, 24, 34), tilt=-2.2)
    draw_stroked_text(c, 405, 675, "抓论文砸我 · 夹扁窗口 · 摔散架", 39, fill=(242, 246, 255), stroke=(12, 6, 18), stroke_w=5)

    out = os.path.join(BASE_DIR, "cover_16x9.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)

# =========================================================
# 2) 4:3  (1440 x 1080) — Bilibili Mobile Home Feed (#1 PRIORITY!)
# =========================================================
def make_4x3():
    W, H = 1440, 1080
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=145)
    c = render_hero_scene(
        c,
        win_rect=(120, 625, 1200, 400),
        head_pos=(720, 520),
        boss_scale=2.55,
        left_hand_pos=(330, 595),
        right_hand_pos=(1125, 520),
        grabbed_file_pos=(265, 735),
        file_scale=1.15,
        ripped_x_pos=(1250, 405),
        x_scale=2.15,
        crit_pos=(415, 805),
        crit_size=72,
        spare_files=[
            (file0_src, 130, 265, 0.85, -10),
            (file1_src, 1305, 255, 0.85, 9),
        ],
        bar_h=48,
        seed=43,
    )
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 325, 6):
        a = int(145 * ((1 - y / 325) ** 1.5))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 320, 68, "真实实机 · 并非剪辑", 32, tilt=-2.0)
    draw_stroked_text(c, 720, 158, "爬出窗口了!", 122, fill=(255, 234, 42), glow_rgb=(255, 130, 20))
    draw_banner_text(c, 720, 282, "还扯飞了关闭键", 78, bg=(222, 24, 34), tilt=-1.8)

    out = os.path.join(BASE_DIR, "cover_4x3.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)

# =========================================================
# 3) 3:4  (1080 x 1440) — Portrait Feed / Xiaohongshu
# =========================================================
def make_3x4():
    W, H = 1080, 1440
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=150)
    c = render_hero_scene(
        c,
        win_rect=(70, 880, 940, 495),
        head_pos=(540, 725),
        boss_scale=3.1,
        left_hand_pos=(205, 835),
        right_hand_pos=(875, 765),
        grabbed_file_pos=(190, 1020),
        file_scale=1.18,
        ripped_x_pos=(945, 620),
        x_scale=2.2,
        crit_pos=(330, 1110),
        crit_size=72,
        spare_files=[
            (file0_src, 130, 585, 0.90, -10),
            (file1_src, 945, 505, 0.86, 8),
        ],
        bar_h=56,
        seed=34,
    )
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 465, 6):
        a = int(155 * ((1 - y / 465) ** 1.4))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 540, 120, "真实实机 · 并非剪辑", 38, tilt=-1.8)
    draw_stroked_text(c, 540, 255, "爬出窗口了!", 136, fill=(255, 234, 42), glow_rgb=(255, 135, 20))
    draw_banner_text(c, 540, 400, "还扯飞了关闭键", 88, bg=(222, 24, 34), tilt=-2.0)

    out = os.path.join(BASE_DIR, "cover_3x4.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)

# =========================================================
# 4) 9:16  (1080 x 1920) — Bilibili Story / Douyin / Shorts
# =========================================================
def make_9x16():
    W, H = 1080, 1920
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=155)
    c = render_hero_scene(
        c,
        win_rect=(65, 1150, 950, 550),
        head_pos=(540, 950),
        boss_scale=3.45,
        left_hand_pos=(185, 1080),
        right_hand_pos=(890, 1000),
        grabbed_file_pos=(185, 1300),
        file_scale=1.22,
        ripped_x_pos=(945, 845),
        x_scale=2.35,
        crit_pos=(330, 1410),
        crit_size=76,
        spare_files=[
            (file0_src, 145, 765, 0.95, -11),
            (file1_src, 930, 725, 0.92, 9),
        ],
        bar_h=68,
        seed=916,
    )
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 620, 6):
        a = int(160 * ((1 - y / 620) ** 1.4))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 540, 220, "真实实机 · 并非剪辑", 42, tilt=-2.0)
    draw_stroked_text(c, 540, 380, "爬出窗口了!", 148, fill=(255, 234, 42), glow_rgb=(255, 135, 20))
    draw_banner_text(c, 540, 545, "还扯飞了关闭键", 96, bg=(222, 24, 34), tilt=-2.2)
    draw_stroked_text(c, 540, 660, "抓论文砸我 · 夹扁真窗口", 44, fill=(242, 246, 255), stroke=(12, 6, 18), stroke_w=6)

    out = os.path.join(BASE_DIR, "cover_9x16.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)

if __name__ == "__main__":
    make_16x9()
    make_4x3()
    make_3x4()
    make_9x16()
    print("ALL 4 COVERS DONE!")
