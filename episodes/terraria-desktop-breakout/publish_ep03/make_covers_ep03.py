import math
import os
import random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---------- Paths ----------
OUT_DIR = r"C:\github\ai-video\episodes\terraria-desktop-breakout\publish_ep03"
BG_PATH = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\cosmic_mountain_wallpaper_bg_1797619194385.jpg"
GAME_SHOT = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\.user_uploaded\media_1797609492440_ebfe67ad.jpg"
ASSET_DIR = r"C:\Users\11374\AppData\Local\Temp\TerrariaDesktopBreakout"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

os.makedirs(OUT_DIR, exist_ok=True)


def crop_frame(sheet, frames, idx, trim=True):
    fh = sheet.height // frames
    fr = sheet.crop((0, idx * fh, sheet.width, (idx + 1) * fh))
    if trim:
        bb = fr.getbbox()
        if bb:
            fr = fr.crop(bb)
    return fr


# ---------- Load crisp authentic Terraria assets ----------
bg_raw = Image.open(BG_PATH).convert("RGBA")
shot_raw = Image.open(GAME_SHOT).convert("RGBA")
# Clean dark Terraria night-forest interior (zero clipped HUD clutter!)
game_interior = shot_raw.crop((208, 198, 666, 422))
game_interior = ImageEnhance.Brightness(game_interior).enhance(1.65)
game_interior = ImageEnhance.Contrast(game_interior).enhance(1.18)
game_interior = ImageEnhance.Color(game_interior).enhance(1.30)

prime_head_sheet = Image.open(os.path.join(ASSET_DIR, "prime_head.png")).convert("RGBA")
# Frame 2 = Iconic 5-spike enraged iron skull with glowing crimson eyes!
head_spiked = crop_frame(prime_head_sheet, 6, 2, trim=True)

prime_saw_sheet = Image.open(os.path.join(ASSET_DIR, "prime_saw.png")).convert("RGBA")
saw_src = crop_frame(prime_saw_sheet, 2, 0, trim=True)

prime_vice_sheet = Image.open(os.path.join(ASSET_DIR, "prime_vice.png")).convert("RGBA")
vice_open = crop_frame(prime_vice_sheet, 2, 1, trim=True)

cannon_src = Image.open(os.path.join(ASSET_DIR, "prime_cannon.png")).convert("RGBA")
laser_src = Image.open(os.path.join(ASSET_DIR, "prime_laser.png")).convert("RGBA")
bone2_src = Image.open(os.path.join(ASSET_DIR, "bone_arm2.png")).convert("RGBA")

bomb_sheet = Image.open(os.path.join(ASSET_DIR, "proj_prime_bomb.png")).convert("RGBA")
bomb_src = crop_frame(bomb_sheet, 2, 0, trim=True)
heart_src = Image.open(os.path.join(ASSET_DIR, "ui_heart.png")).convert("RGBA")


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
    max_pad = int(min(w, h) * 0.34)
    steps = 28
    step = max(1, max_pad / steps)
    width = max(2, int(step) + 4)
    for i in range(steps):
        pad = int(i * step)
        if w - pad <= pad or h - pad <= pad:
            break
        a = int(strength * ((1 - i / steps) ** 2.2))
        d.rectangle((pad, pad, w - pad, h - pad), outline=(4, 2, 12, a), width=width)
    return Image.alpha_composite(canvas, layer)


def paste_centered(canvas, sprite, cx, cy, scale=1.0, rot_deg=0.0, flip_x=False, nearest=True,
                   shadow=True, shadow_offset=(0, 12), shadow_blur=14, shadow_alpha=175):
    s = sprite.copy()
    if flip_x:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    nw = max(1, int(round(s.width * scale)))
    nh = max(1, int(round(s.height * scale)))
    resample = Image.NEAREST if nearest else Image.LANCZOS
    s = s.resize((nw, nh), resample)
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


def draw_two_bone_arm(canvas, shoulder, hand_pos, bend_sign, scale):
    """Seamless 2-segment authentic BoneArm2 chain with zero disconnected elbow gaps!"""
    sx, sy = shoulder
    hx, hy = hand_pos
    dx, dy = hx - sx, hy - sy
    dist = math.hypot(dx, dy)
    if dist < 4:
        return
    ux, uy = dx / dist, dy / dist
    ox, oy = (-uy, ux) if bend_sign < 0 else (uy, -ux)
    spread = min(dist * 0.22, 95 * scale * 0.38)
    ex = (sx + hx) * 0.5 + ox * spread
    ey = (sy + hy) * 0.5 + oy * spread

    for (ax, ay), (bx, by) in [((sx, sy), (ex, ey)), ((ex, ey), (hx, hy))]:
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        ang = math.degrees(math.atan2(by - ay, bx - ax)) - 90.0
        seg_len = math.hypot(bx - ax, by - ay)
        # Ensure bone segment overlaps joints cleanly (zero gap!)
        seg_scale = max(scale * 0.90, (seg_len + 14) / (bone2_src.height * 0.94))
        paste_centered(canvas, bone2_src, mx, my, scale=seg_scale, rot_deg=ang, nearest=True,
                       shadow=True, shadow_offset=(0, 8), shadow_blur=10, shadow_alpha=160)


def draw_speed_lines(canvas, cx, cy, count=26, r_in=150, r_out=540, color=(255, 210, 130), alpha=88, seed=7):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        r1 = r_in + rng.uniform(-25, 65)
        r2 = r_out + rng.uniform(-80, 120)
        p1 = (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        p2 = (cx + math.cos(ang) * r2, cy + math.sin(ang) * r2)
        d.line([p1, p2], fill=(*color, rng.randint(alpha // 2, alpha)), width=rng.randint(2, 4))
    return Image.alpha_composite(canvas, layer)


def draw_shards(canvas, cx, cy, count=18, radius_min=45, radius_max=250, seed=42, tint=(210, 245, 255)):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        dist = rng.uniform(radius_min, radius_max)
        px = cx + math.cos(ang) * dist
        py = cy + math.sin(ang) * dist
        sz = rng.uniform(9, 26)
        pts = []
        for k in range(3):
            a2 = ang + k * 2.1 + rng.uniform(-0.4, 0.4)
            pts.append((px + math.cos(a2) * sz * rng.uniform(0.6, 1.3),
                        py + math.sin(a2) * sz * rng.uniform(0.5, 1.2)))
        col = (*tint, rng.randint(170, 245))
        d.polygon(pts, fill=col, outline=(255, 255, 255, 240))
    return Image.alpha_composite(canvas, layer)


def draw_sparks(canvas, cx, cy, count=34, r_min=10, r_max=170, seed=99):
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        ang = rng.uniform(0, math.pi * 2)
        d0 = rng.uniform(r_min, r_max * 0.45)
        ln = rng.uniform(16, 58)
        x0, y0 = cx + math.cos(ang) * d0, cy + math.sin(ang) * d0
        x1, y1 = x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln
        col = rng.choice([(255, 248, 200, 255), (255, 190, 50, 245), (255, 115, 30, 235)])
        d.line([(x0, y0), (x1, y1)], fill=col, width=rng.choice([2, 3, 4]))
    return Image.alpha_composite(canvas, layer)


def build_base_win11_game_window(win_w, win_h, title_h=44, hearts=7):
    win = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(win)
    d.rounded_rectangle((0, 0, win_w - 1, win_h - 1), radius=12,
                        fill=(242, 244, 248, 255), outline=(255, 255, 255, 235), width=2)
    inner_h = win_h - title_h - 4
    inner_w = win_w - 6
    interior = cover_crop(game_interior, inner_w, inner_h)
    tint = Image.new("RGBA", interior.size, (10, 12, 30, 28))
    interior = Image.alpha_composite(interior, tint)
    win.paste(interior, (3, title_h))
    d.rectangle((2, title_h, win_w - 3, win_h - 3), outline=(70, 210, 255, 115), width=2)

    # Title bar icon + crisp title (100% readable on Left Half!)
    icon_sz = int(title_h * 0.48)
    ix, iy = 16, (title_h - icon_sz) // 2
    d.rounded_rectangle((ix, iy, ix + icon_sz, iy + icon_sz), radius=4,
                        fill=(72, 188, 68, 255), outline=(36, 98, 34, 255), width=2)
    d.text((ix + icon_sz + 10, title_h // 2), "泰拉瑞亚：四只手 :)",
           font=f_bold(max(16, int(title_h * 0.44))), fill=(24, 28, 36, 255), anchor="lm")

    # Standard Win11 Min / Max / Close buttons on Right Half
    btn_w = int(title_h * 1.22)
    cy = title_h // 2
    mx = win_w - btn_w * 3 + btn_w // 2
    d.line((mx - 7, cy, mx + 7, cy), fill=(48, 50, 56, 255), width=2)
    rx = win_w - btn_w * 2 + btn_w // 2
    d.rectangle((rx - 6, cy - 6, rx + 6, cy + 6), outline=(48, 50, 56, 255), width=2)
    xx = win_w - btn_w + btn_w // 2
    d.line((xx - 6, cy - 6, xx + 6, cy + 6), fill=(48, 50, 56, 255), width=2)
    d.line((xx - 6, cy + 6, xx + 6, cy - 6), fill=(48, 50, 56, 255), width=2)

    # Authentic crisp Terraria red hearts in top-right of window interior
    h_scale = max(1.4, min(2.2, win_w / 490.0))
    hw = int(round(heart_src.width * h_scale))
    hh = int(round(heart_src.height * h_scale))
    step_x = int(round(hw * 1.12))
    start_x = win_w - 28 - (hearts - 1) * step_x
    hy = title_h + 18 + hh // 2
    for i in range(hearts):
        paste_centered(win, heart_src, start_x + i * step_x, hy, scale=h_scale, nearest=True,
                       shadow=True, shadow_offset=(0, 3), shadow_blur=4, shadow_alpha=130)

    return win


def build_split_win11_halves(win_w, win_h, title_h=44):
    """Build real Win11 Terraria window sawed DIAGONALLY into two halves with molten cut seams!"""
    base = build_base_win11_game_window(win_w, win_h, title_h=title_h)

    pts = [
        (int(win_w * 0.57), 0),
        (int(win_w * 0.53), int(win_h * 0.16)),
        (int(win_w * 0.50), int(win_h * 0.34)),
        (int(win_w * 0.45), int(win_h * 0.54)),
        (int(win_w * 0.42), int(win_h * 0.74)),
        (int(win_w * 0.36), win_h),
    ]

    left_mask = Image.new("L", (win_w, win_h), 0)
    ImageDraw.Draw(left_mask).polygon([(0, 0)] + pts + [(0, win_h)], fill=255)

    right_mask = Image.new("L", (win_w, win_h), 0)
    ImageDraw.Draw(right_mask).polygon(pts + [(win_w, win_h), (win_w, 0)], fill=255)

    def make_half(mask_img):
        half = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
        half.paste(base, (0, 0), mask=mask_img)
        glow = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.line(pts, fill=(255, 95, 20, 235), width=22, joint="curve")
        gd.line(pts, fill=(255, 205, 55, 255), width=11, joint="curve")
        gd.line(pts, fill=(255, 252, 230, 255), width=4, joint="curve")
        glow_clipped = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
        glow_clipped.paste(glow, (0, 0), mask=mask_img)
        return Image.alpha_composite(half, glow_clipped)

    return make_half(left_mask), make_half(right_mask)


def build_win11_error_popup(w=330, h=148, title="机械骷髅王", body="还开无敌？？"):
    pop = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pop)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=10,
                        fill=(252, 253, 255, 255), outline=(210, 215, 226, 255), width=2)
    th = int(h * 0.24)
    d.line((1, th, w - 2, th), fill=(228, 232, 240, 255), width=1)
    d.text((14, th // 2), title, font=f_bold(max(13, int(th * 0.48))), fill=(32, 36, 44, 255), anchor="lm")
    cx, cy = w - 18, th // 2
    d.line((cx - 5, cy - 5, cx + 5, cy + 5), fill=(70, 72, 80, 255), width=2)
    d.line((cx - 5, cy + 5, cx + 5, cy - 5), fill=(70, 72, 80, 255), width=2)

    ir = int(h * 0.16)
    icx, icy = 22 + ir, th + int((h - th) * 0.36)
    d.ellipse((icx - ir, icy - ir, icx + ir, icy + ir), fill=(224, 38, 48, 255), outline=(170, 22, 32, 255), width=2)
    xr = int(ir * 0.44)
    d.line((icx - xr, icy - xr, icx + xr, icy + xr), fill=(255, 255, 255, 255), width=4)
    d.line((icx - xr, icy + xr, icx + xr, icy - xr), fill=(255, 255, 255, 255), width=4)

    d.text((icx + ir + 14, icy), body, font=f_bold(max(21, int(h * 0.22))), fill=(18, 20, 28, 255), anchor="lm")

    fh = int(h * 0.27)
    d.rounded_rectangle((1, h - fh, w - 2, h - 1), radius=8, fill=(242, 244, 248, 255))
    d.rectangle((1, h - fh, w - 2, h - fh + 8), fill=(242, 244, 248, 255))
    bw, bh = int(w * 0.28), int(fh * 0.68)
    bx, by = w - bw - 14, h - fh + (fh - bh) // 2
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6, fill=(0, 103, 192, 255))
    d.text((bx + bw // 2, by + bh // 2), "确定", font=f_bold(max(13, int(bh * 0.56))), fill=(255, 255, 255, 255), anchor="mm")
    return pop


def build_ripped_taskbar_chunk(chunk_w=330, bar_h=56):
    """High-contrast frosted Win11 taskbar chunk snapped off & gripped by PrimeVice!"""
    im = Image.new("RGBA", (chunk_w, bar_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    poly = [
        (18, 2), (chunk_w - 14, 2),
        (chunk_w - 4, bar_h // 3), (chunk_w - 18, (bar_h * 2) // 3), (chunk_w - 6, bar_h - 3),
        (8, bar_h - 3), (22, (bar_h * 2) // 3), (4, bar_h // 3),
    ]
    # Brighter slate-blue Win11 Acrylic fill so it POPS sharply against the dark game interior!
    d.polygon(poly, fill=(38, 46, 72, 250))
    # Crisp light-cyan frosted top & bottom borders
    d.line([(18, 2), (chunk_w - 14, 2)], fill=(175, 225, 255, 240), width=3)
    d.line([(8, bar_h - 3), (chunk_w - 6, bar_h - 3)], fill=(120, 175, 235, 190), width=2)
    # Glowing jagged snap-break tears on both snapped ends
    d.line([(18, 2), (4, bar_h // 3), (22, (bar_h * 2) // 3), (8, bar_h - 3)], fill=(255, 215, 95, 255), width=4)
    d.line([(chunk_w - 14, 2), (chunk_w - 4, bar_h // 3), (chunk_w - 18, (bar_h * 2) // 3), (chunk_w - 6, bar_h - 3)],
           fill=(255, 215, 95, 255), width=4)

    cy = bar_h // 2
    tile = int(bar_h * 0.48)
    step = int(tile * 1.46)
    # Mini Windows 4-pane Start button + 5 vibrant app tiles (with 1 empty plucked socket!)
    items = ["WIN", (56, 174, 255), (255, 202, 54), None, (245, 86, 94), (176, 122, 255)]
    start_x = (chunk_w - (len(items) - 1) * step) // 2
    for i, item in enumerate(items):
        tx = start_x + i * step
        if item == "WIN":
            s = max(5, tile // 2 - 2)
            for ox, oy in [(-s - 1, -s - 1), (1, -s - 1), (-s - 1, 1), (1, 1)]:
                d.rectangle((tx + ox, cy + oy, tx + ox + s, cy + oy + s), fill=(82, 198, 255, 255))
        elif item is None:
            # Plucked hollow red-outlined socket!
            d.rounded_rectangle((tx - tile // 2, cy - tile // 2, tx + tile // 2, cy + tile // 2),
                                radius=5, fill=(10, 10, 18, 235), outline=(255, 115, 75, 235), width=2)
        else:
            d.rounded_rectangle((tx - tile // 2, cy - tile // 2, tx + tile // 2, cy + tile // 2),
                                radius=5, fill=(*item, 255), outline=(255, 255, 255, 190), width=2)
    return im


def build_flying_app_icon(sz=46, color=(48, 218, 122)):
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, sz - 3, sz - 3), radius=9, fill=(*color, 255), outline=(255, 255, 255, 245), width=3)
    m = sz // 4
    d.rounded_rectangle((m, m, sz - m, sz - m), radius=5, fill=(255, 255, 255, 180))
    return im


def draw_broken_bottom_taskbar(canvas, bar_h=54, gap_x0_frac=0.56, gap_x1_frac=0.84):
    """Dark Win11 bottom taskbar with a jagged RIPPED-OUT missing gap!"""
    w, h = canvas.size
    bar = Image.new("RGBA", (w, bar_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(bar)
    gx0 = int(w * gap_x0_frac)
    gx1 = int(w * gap_x1_frac)

    left_poly = [(0, 0), (gx0, 0), (gx0 - 12, bar_h // 3), (gx0 + 8, (bar_h * 2) // 3), (gx0 - 6, bar_h - 1), (0, bar_h - 1)]
    d.polygon(left_poly, fill=(22, 24, 38, 232))
    d.line([(0, 0), (gx0, 0)], fill=(255, 255, 255, 75), width=2)
    d.line([(gx0, 0), (gx0 - 12, bar_h // 3), (gx0 + 8, (bar_h * 2) // 3), (gx0 - 6, bar_h - 1)],
           fill=(255, 205, 80, 250), width=3)

    right_poly = [(gx1, 0), (w, 0), (w, bar_h - 1), (gx1 + 6, bar_h - 1), (gx1 - 8, (bar_h * 2) // 3), (gx1 + 10, bar_h // 3)]
    d.polygon(right_poly, fill=(22, 24, 38, 232))
    d.line([(gx1, 0), (w, 0)], fill=(255, 255, 255, 75), width=2)
    d.line([(gx1, 0), (gx1 + 10, bar_h // 3), (gx1 - 8, (bar_h * 2) // 3), (gx1 + 6, bar_h - 1)],
           fill=(255, 205, 80, 250), width=3)

    cx = min(w // 2 - 40, gx0 - 140)
    cy = bar_h // 2
    lx = max(36, cx - 80)
    s = max(6, bar_h // 6)
    for ox, oy in [(-s - 1, -s - 1), (1, -s - 1), (-s - 1, 1), (1, 1)]:
        d.rectangle((lx + ox, cy + oy, lx + ox + s, cy + oy + s), fill=(68, 182, 255, 255))
    if lx + 125 < gx0 - 18:
        d.rounded_rectangle((lx + 26, cy - 11, lx + 115, cy + 11), radius=11,
                            fill=(255, 255, 255, 34), outline=(255, 255, 255, 58), width=1)

    d.text((w - 26, cy), "04:30", font=f_bold(max(16, int(bar_h * 0.36))), fill=(255, 110, 110, 240), anchor="rm")
    canvas.alpha_composite(bar, (0, h - bar_h))
    return canvas


# ---------- EP01 Proven Viral Typography Helpers ----------
def draw_pill_badge(canvas, cx, cy, text, font_size, bg=(228, 30, 42), fg=(255, 255, 255), border=(255, 232, 92), tilt=0.0):
    font = f_bold(font_size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = tmp.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = int(font_size * 0.72), int(font_size * 0.34)
    bw, bh = tw + pad_x * 2, th + pad_y * 2 + 6
    box = Image.new("RGBA", (bw + 24, bh + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle((12, 12, 12 + bw, 12 + bh), radius=bh // 2,
                        fill=(*bg, 255), outline=(*border, 255), width=max(3, font_size // 10))
    d.text((12 + bw // 2, 12 + bh // 2), text, font=font, fill=(*fg, 255), anchor="mm")
    if abs(tilt) > 0.1:
        box = box.rotate(-tilt, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", box.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 195), (0, 0), mask=box.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    canvas.alpha_composite(sh, (int(cx - box.width / 2), int(cy - box.height / 2) + 6))
    canvas.alpha_composite(box, (int(cx - box.width / 2), int(cy - box.height / 2)))


def draw_banner_text(canvas, cx, cy, text, font_size, bg=(222, 24, 36), fg=(255, 255, 255), stroke=(20, 6, 12), tilt=-2.2):
    font = f_bold(font_size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = tmp.textbbox((0, 0), text, font=font, stroke_width=max(4, font_size // 16))
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = int(font_size * 0.48), int(font_size * 0.24)
    bw, bh = tw + pad_x * 2, th + pad_y * 2 + 6
    box = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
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


def draw_stroked_text(canvas, cx, cy, text, font_size, fill=(255, 234, 42), stroke=(12, 6, 18),
                      stroke_w=None, anchor="mm", glow_rgb=None):
    if stroke_w is None:
        stroke_w = max(6, int(font_size * 0.11))
    font = f_bold(font_size)
    if glow_rgb:
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        dl.text((cx, cy), text, font=font, fill=(*glow_rgb, 185), anchor=anchor,
                stroke_width=stroke_w + 10, stroke_fill=(*glow_rgb, 140))
        layer = layer.filter(ImageFilter.GaussianBlur(16))
        canvas.alpha_composite(layer)
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.text((cx + 6, cy + 10), text, font=font, fill=(0, 0, 0, 215), anchor=anchor,
            stroke_width=stroke_w, stroke_fill=(0, 0, 0, 215))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    canvas.alpha_composite(sh)
    d = ImageDraw.Draw(canvas)
    d.text((cx, cy), text, font=font, fill=(*fill, 255), anchor=anchor,
           stroke_width=stroke_w, stroke_fill=(*stroke, 255))


def render_prime_scene(
    canvas,
    win_center,
    win_size,
    split_sep,
    head_pos,
    boss_scale,
    laser_pos,
    saw_pos,
    cannon_pos,
    vice_pos,
    popup_cfg,
    crit_pos,
    crit_size,
    bar_h=54,
    gap_frac=(0.56, 0.84),
    seed=42,
):
    wcx, wcy = win_center
    ww, wh = win_size
    title_h = max(36, int(ww * 0.044))

    # 1. Dramatic crimson + fiery orange glow & speed lines behind Skeletron Prime & saw cut
    canvas = add_glow_circle(canvas, head_pos[0], head_pos[1], int(340 * boss_scale * 0.42), (225, 38, 68), max_alpha=130)
    canvas = add_glow_circle(canvas, saw_pos[0], saw_pos[1], int(230 * boss_scale * 0.36), (255, 130, 28), max_alpha=145)
    canvas = draw_speed_lines(canvas, head_pos[0], head_pos[1] + 40, count=26,
                              r_in=int(130 * boss_scale * 0.34), r_out=int(520 * boss_scale * 0.42),
                              color=(255, 200, 115), alpha=84, seed=seed)

    # 2. Build SAWED-IN-TWO Win11 Terraria game window halves!
    left_half, right_half = build_split_win11_halves(ww, wh, title_h=title_h)
    paste_centered(canvas, left_half, wcx - split_sep, wcy - int(split_sep * 0.14),
                   scale=1.0, rot_deg=-5.2, nearest=False, shadow=True,
                   shadow_offset=(-6, 16), shadow_blur=20, shadow_alpha=205)
    paste_centered(canvas, right_half, wcx + split_sep, wcy + int(split_sep * 0.34),
                   scale=1.0, rot_deg=9.8, nearest=False, shadow=True,
                   shadow_offset=(10, 18), shadow_blur=20, shadow_alpha=210)

    # 3. Shattered glass shards & molten orange sparks erupting out of the diagonal saw split!
    canvas = draw_shards(canvas, saw_pos[0], saw_pos[1] - 10, count=18, radius_min=36, radius_max=int(ww * 0.28), seed=seed)
    canvas = draw_sparks(canvas, saw_pos[0], saw_pos[1] + 8, count=36, r_min=14, r_max=175, seed=seed + 13)

    # 4. Crisp -99999 red crit damage cleanly positioned inside the open Left Window Half!
    if crit_pos:
        draw_stroked_text(canvas, crit_pos[0], crit_pos[1], "-99999", crit_size,
                          fill=(255, 68, 52), stroke=(26, 4, 8), stroke_w=max(6, crit_size // 7),
                          glow_rgb=(255, 38, 30))

    # 5. Floating crisp Win11 Error Popup ("还开无敌？？") on wide-open desktop space!
    if popup_cfg:
        px, py, pw, ph, prot = popup_cfg
        pop = build_win11_error_popup(pw, ph, title="机械骷髅王", body="还开无敌？？")
        paste_centered(canvas, pop, px, py, scale=1.0, rot_deg=prot, nearest=False,
                       shadow=True, shadow_offset=(0, 12), shadow_blur=16, shadow_alpha=185)

    # 6. Four seamless authentic BoneArm2 mechanical chains anchored to the iron skull!
    arm_scale = boss_scale * 0.94
    tl_sh = (head_pos[0] - 28 * boss_scale, head_pos[1] + 4 * boss_scale)
    bl_sh = (head_pos[0] - 22 * boss_scale, head_pos[1] + 26 * boss_scale)
    tr_sh = (head_pos[0] + 28 * boss_scale, head_pos[1] + 4 * boss_scale)
    br_sh = (head_pos[0] + 24 * boss_scale, head_pos[1] + 26 * boss_scale)

    draw_two_bone_arm(canvas, tl_sh, laser_pos, -1, arm_scale)
    draw_two_bone_arm(canvas, bl_sh, saw_pos, -1, arm_scale)
    draw_two_bone_arm(canvas, tr_sh, cannon_pos, +1, arm_scale)
    draw_two_bone_arm(canvas, br_sh, vice_pos, +1, arm_scale)

    # 7. Crisp red laser beam firing cleanly out of PrimeLaser's emitter barrel (below title bar!)
    laser_ang = math.degrees(math.atan2((wcy + 90) - laser_pos[1], (wcx - split_sep * 1.1) - laser_pos[0])) - 90.0
    rad_l = math.radians(laser_ang + 90)
    l_start = (laser_pos[0] + math.cos(rad_l) * 24 * boss_scale, laser_pos[1] + math.sin(rad_l) * 24 * boss_scale)
    l_end = (l_start[0] + math.cos(rad_l) * 195, l_start[1] + math.sin(rad_l) * 195)
    l_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(l_layer)
    ld.line([l_start, l_end], fill=(255, 36, 72, 165), width=16)
    ld.line([l_start, l_end], fill=(255, 225, 235, 250), width=5)
    canvas = Image.alpha_composite(canvas, l_layer)

    # 8. High-contrast snapped Win11 Taskbar chunk gripped right inside PrimeVice's steel pincers + flying app icon!
    tb_chunk = build_ripped_taskbar_chunk(chunk_w=int(305 * boss_scale * 0.42), bar_h=max(46, int(bar_h * 0.98)))
    tb_pos = (vice_pos[0] - int(18 * boss_scale), vice_pos[1] + int(24 * boss_scale))
    # Subtle cool cyan rim glow behind snapped taskbar chunk so it leaps off the dark window!
    canvas = add_glow_circle(canvas, tb_pos[0], tb_pos[1], int(70 * boss_scale * 0.65), (72, 185, 255), max_alpha=95)
    paste_centered(canvas, tb_chunk, tb_pos[0], tb_pos[1], scale=1.0, rot_deg=-17, nearest=False,
                   shadow=True, shadow_offset=(0, 14), shadow_blur=16, shadow_alpha=215)
    # Popping vibrant green app icon bursting upward from the plucked empty taskbar socket!
    fly_icon = build_flying_app_icon(sz=max(36, int(19 * boss_scale)), color=(48, 218, 122))
    fi_pos = (vice_pos[0] - int(66 * boss_scale), vice_pos[1] - int(22 * boss_scale))
    canvas = add_glow_circle(canvas, fi_pos[0], fi_pos[1], int(34 * boss_scale * 0.65), (255, 180, 50), max_alpha=145)
    paste_centered(canvas, fly_icon, fi_pos[0], fi_pos[1], scale=1.0, rot_deg=-26, nearest=False,
                   shadow=True, shadow_offset=(0, 8), shadow_blur=10, shadow_alpha=175)

    # 9. Paste all 4 crisp pixel weapons (NEAREST neighbor!)
    paste_centered(canvas, laser_src, laser_pos[0], laser_pos[1], scale=boss_scale * 0.96,
                   rot_deg=laser_ang, nearest=True, shadow=True, shadow_offset=(0, 10), shadow_blur=12)

    paste_centered(canvas, saw_src, saw_pos[0], saw_pos[1], scale=boss_scale * 1.05,
                   rot_deg=22, nearest=True, shadow=True, shadow_offset=(0, 12), shadow_blur=14)
    canvas = add_glow_circle(canvas, saw_pos[0] - int(10 * boss_scale), saw_pos[1] + int(22 * boss_scale),
                             int(44 * boss_scale * 0.72), (255, 225, 120), max_alpha=195)

    # PrimeCannon (top-right): angled cleanly downward into open sky right above the Right Window Half (ZERO elbow overlap!)
    can_ang = -8.0
    paste_centered(canvas, cannon_src, cannon_pos[0], cannon_pos[1], scale=boss_scale * 0.98,
                   rot_deg=can_ang, nearest=True, shadow=True, shadow_offset=(0, 10), shadow_blur=12)
    rad_c = math.radians(can_ang + 90)
    muzzle = (cannon_pos[0] + math.cos(rad_c) * 38 * boss_scale, cannon_pos[1] + math.sin(rad_c) * 38 * boss_scale)
    bomb_p = (cannon_pos[0] + math.cos(rad_c) * 76 * boss_scale, cannon_pos[1] + math.sin(rad_c) * 76 * boss_scale)
    # Glowing fiery trail connecting muzzle -> bomb (drawn IN FRONT of arms so bomb reads 100% cleanly!)
    tr_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tr_layer)
    td.line([muzzle, bomb_p], fill=(255, 130, 30, 175), width=max(10, int(6 * boss_scale)))
    td.line([muzzle, bomb_p], fill=(255, 240, 170, 235), width=max(4, int(2.4 * boss_scale)))
    canvas = Image.alpha_composite(canvas, tr_layer)
    canvas = add_glow_circle(canvas, muzzle[0], muzzle[1], int(36 * boss_scale * 0.72), (255, 150, 35), max_alpha=195)
    canvas = add_glow_circle(canvas, bomb_p[0], bomb_p[1], int(26 * boss_scale * 0.72), (255, 125, 30), max_alpha=155)
    paste_centered(canvas, bomb_src, bomb_p[0], bomb_p[1], scale=boss_scale * 1.10, rot_deg=26, nearest=True,
                   shadow=True, shadow_offset=(0, 6), shadow_blur=8)

    # PrimeVice (bottom-right steel pincer clamping the ripped taskbar!)
    paste_centered(canvas, vice_open, vice_pos[0], vice_pos[1], scale=boss_scale * 1.04,
                   rot_deg=-18, nearest=True, shadow=True, shadow_offset=(0, 12), shadow_blur=14)

    # 10. Giant Pixel-Crisp Spiked Skeletron Prime Iron Skull in front!
    canvas = add_glow_circle(canvas, head_pos[0], head_pos[1], int(78 * boss_scale * 0.72), (255, 36, 56), max_alpha=110)
    paste_centered(canvas, head_spiked, head_pos[0], head_pos[1], scale=boss_scale * 0.94,
                   rot_deg=-4, nearest=True, shadow=True, shadow_offset=(0, 16), shadow_blur=22, shadow_alpha=215)

    # 11. Bottom broken Win11 Taskbar with snapped gap!
    if bar_h > 0:
        canvas = draw_broken_bottom_taskbar(canvas, bar_h=bar_h, gap_x0_frac=gap_frac[0], gap_x1_frac=gap_frac[1])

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
    for x in range(0, 900, 8):
        a = int(162 * ((1 - x / 900) ** 1.38))
        sd.line((x, 0, x, H), fill=(6, 4, 16, a), width=10)
    c = Image.alpha_composite(c, scrim)

    c = render_prime_scene(
        c,
        win_center=(1345, 730),
        win_size=(920, 505),
        split_sep=46,
        head_pos=(1355, 290),
        boss_scale=2.75,
        laser_pos=(915, 370),       # Cleanly ABOVE left title bar so '泰拉瑞亚：四只手 :)' is 100% readable!
        saw_pos=(1330, 650),
        cannon_pos=(1720, 265),
        vice_pos=(1700, 815),       # Right above the snapped bottom taskbar gap!
        popup_cfg=(255, 895, 330, 145, -4.5),
        crit_pos=(1045, 745),       # Crisp -99999 cleanly centered in open Left Window Half!
        crit_size=64,
        bar_h=52,
        gap_frac=(0.56, 0.85),
        seed=169,
    )

    draw_pill_badge(c, 375, 210, "真实实机 · 并非剪辑", 36, tilt=-2.2)
    draw_stroked_text(c, 425, 365, "把窗口锯两半!", 116, fill=(255, 234, 42), glow_rgb=(255, 130, 20))
    draw_banner_text(c, 425, 520, "还掰断了任务栏", 80, bg=(222, 24, 34), tilt=-2.1)
    draw_stroked_text(c, 425, 658, "20连弹窗 · 关我无敌 · 撞碎屏幕", 37, fill=(242, 246, 255), stroke=(12, 6, 18), stroke_w=5)

    out = os.path.join(OUT_DIR, "cover_16x9.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 2) 4:3  (1440 x 1080) — Bilibili Mobile Home Feed (#1 PRIORITY!)
# =========================================================
def make_4x3():
    W, H = 1440, 1080
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=145)

    c = render_prime_scene(
        c,
        win_center=(705, 825),
        win_size=(1060, 415),
        split_sep=52,
        head_pos=(720, 515),
        boss_scale=2.45,
        laser_pos=(215, 535),       # Cleanly above left title bar!
        saw_pos=(690, 775),
        cannon_pos=(1155, 495),
        vice_pos=(1160, 860),       # Hovering boldly right above the ripped taskbar gap!
        popup_cfg=(185, 345, 275, 122, -6.5),  # Clean open left sky, ZERO overlap with yellow/red title!
        crit_pos=(375, 815),        # Crisp -99999 in open Left Window Half!
        crit_size=62,
        bar_h=48,
        gap_frac=(0.60, 0.88),
        seed=43,
    )

    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 340, 6):
        a = int(152 * ((1 - y / 340) ** 1.45))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 305, 68, "真实实机 · 并非剪辑", 32, tilt=-2.0)
    draw_stroked_text(c, 720, 162, "把窗口锯两半!", 116, fill=(255, 234, 42), glow_rgb=(255, 130, 20))
    draw_banner_text(c, 720, 288, "还掰断了任务栏", 76, bg=(222, 24, 34), tilt=-1.8)

    out = os.path.join(OUT_DIR, "cover_4x3.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 3) 3:4  (1080 x 1440) — Portrait Feed / Xiaohongshu
# =========================================================
def make_3x4():
    W, H = 1080, 1440
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=150)

    c = render_prime_scene(
        c,
        win_center=(535, 1125),
        win_size=(860, 470),
        split_sep=42,
        head_pos=(540, 715),
        boss_scale=2.72,
        laser_pos=(145, 780),       # Cleanly above left title bar!
        saw_pos=(520, 1065),
        cannon_pos=(895, 725),
        vice_pos=(855, 1185),       # Right above the snapped bottom taskbar gap!
        popup_cfg=(205, 565, 295, 132, -6.5),
        crit_pos=(265, 1135),       # Crisp -99999 cleanly inside Left Window Half!
        crit_size=58,
        bar_h=56,
        gap_frac=(0.52, 0.85),
        seed=34,
    )

    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 475, 6):
        a = int(162 * ((1 - y / 475) ** 1.38))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 540, 116, "真实实机 · 并非剪辑", 38, tilt=-1.8)
    draw_stroked_text(c, 540, 248, "把窗口锯两半!", 126, fill=(255, 234, 42), glow_rgb=(255, 130, 20))
    draw_banner_text(c, 540, 394, "还掰断了任务栏", 84, bg=(222, 24, 34), tilt=-2.0)

    out = os.path.join(OUT_DIR, "cover_3x4.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 4) 9:16  (1080 x 1920) — Bilibili Story / Douyin / Shorts
# =========================================================
def make_9x16():
    W, H = 1080, 1920
    c = cover_crop(bg_raw, W, H)
    c = add_vignette(c, strength=155)

    c = render_prime_scene(
        c,
        win_center=(535, 1445),
        win_size=(875, 530),
        split_sep=44,
        head_pos=(540, 965),
        boss_scale=3.02,
        laser_pos=(145, 1055),      # Cleanly above left title bar!
        saw_pos=(525, 1380),
        cannon_pos=(905, 985),
        vice_pos=(855, 1525),       # Right above the snapped bottom taskbar gap!
        popup_cfg=(225, 795, 315, 140, -6.0),
        crit_pos=(265, 1455),       # Crisp -99999 cleanly inside Left Window Half!
        crit_size=64,
        bar_h=68,
        gap_frac=(0.50, 0.85),
        seed=916,
    )

    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, 640, 6):
        a = int(165 * ((1 - y / 640) ** 1.38))
        sd.line((0, y, W, y), fill=(6, 4, 16, a), width=8)
    c = Image.alpha_composite(c, scrim)

    draw_pill_badge(c, 540, 205, "真实实机 · 并非剪辑", 42, tilt=-2.0)
    draw_stroked_text(c, 540, 358, "把窗口锯两半!", 134, fill=(255, 234, 42), glow_rgb=(255, 135, 20))
    draw_banner_text(c, 540, 518, "还掰断了任务栏", 92, bg=(222, 24, 34), tilt=-2.2)
    draw_stroked_text(c, 540, 636, "20连弹窗 · 关我无敌 · 撞碎屏幕", 42, fill=(242, 246, 255), stroke=(12, 6, 18), stroke_w=6)

    out = os.path.join(OUT_DIR, "cover_9x16.png")
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


if __name__ == "__main__":
    make_16x9()
    make_4x3()
    make_3x4()
    make_9x16()
    print("ALL 4 POLISHED EP03 COVERS DONE!")
