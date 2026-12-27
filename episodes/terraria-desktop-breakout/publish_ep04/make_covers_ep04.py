#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
EP04 Split-Screen High-Impact Real-Sprite Desktop VS Covers (`publish_ep04/`, v11):
  - cover_16x9.png  (1920 x 1080)  Bilibili PC / Universal Horizontal
  - cover_4x3.png   (1440 x 1080)  Bilibili Mobile Home Feed (#1 PRIORITY, 175px-verified!)
  - cover_3x4.png   (1080 x 1440)  Xiaohongshu / Portrait Feed
  - cover_9x16.png  (1080 x 1920)  Douyin / Kuaishou / Channels (100% UI & 3:4 profile crop safe!)

ARCHITECTURE (User-Directed Left-vs-Right Split-Screen Close-Up + S-Tier CTR Hook):
  - LEFT HALF: Bright royal-blue Win11 Desktop + 3 authentic video icons (`Terraria` selected tree /
      `Steam` / `泰拉素材`) + HUGE 3/4-body Shadow Armor + Shield of Cthulhu Hero in a brand-new dynamic
      aerial Shield-charge combat pose (`T06_F02`, 100% native Terraria 2x2 pixel grid, cropped stylishly
      — NOT full body!) lunging fiercely right toward the center!
  - RIGHT HALF: Ominous crimson-corrupted Win11 Desktop + HUGE close-up Terraria 1.4 Skeletron
      (`NPC035` skull w/ pure pixel-art blazing crimson-gold eyes + massive lunging foreground bone claw
      & arm `NPC036`, close-up framing — NOT full body, zero cramped T-Rex fold!)
  - CENTER DIVIDER: Razor-sharp diagonal anime/fighting-game split rift (solid black comic cut +
      blazing violet-white official `永夜刃_Proj0972.png` slash energy + pixel sparks) anchored by the
      MASSIVE blazing official `永夜刃_Item0273.png` plunged right down the seam + GIANT classic 0-deg
      pure-white Windows Mouse Cursor air-dropping it right into the split!
  - TOP POSTER TYPOGRAPHY (S-Tier CTR): `鼠标场外发挂` / `空投永夜刃！` (electric gold accent on `空投`,
      crisp 3D stepped black comic extrusion, 0 overlap with Bilibili/XHS titles!).
"""
from __future__ import annotations

import math
import random
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT_DIR = Path(r"C:\github\ai-video\episodes\terraria-desktop-breakout\publish_ep04")
WALLPAPER_RAW = Path(r"C:\Windows\Web\Wallpaper\Windows\img19.jpg")
TERRARIA_ICO = Path(r"C:\github\ai-video\Terraria1.4\Terraria\Terraria.ico")
HERO_ACTION_LIB = Path(
    r"C:\github\ai-video\episodes\terraria-desktop-breakout\ep04-paint-animatic\暗影套克盾_纯净原子动作库"
)
TERRARIA_LIB = Path(r"C:\github\ai-video\泰拉瑞亚贴图序列帧")

HERO_POSE_PATH = HERO_ACTION_LIB / "T06_腾空飞踢与连踢8帧/frame_02.png"
NE_ITEM_PATH = TERRARIA_LIB / "05_武器与物品/06_盔甲饰品与时装/永夜刃_Item0273.png"
NE_SLASH_PATH = TERRARIA_LIB / "06_弹幕与特效/02_单帧弹幕与投射物/永夜刃_Proj0972.png"
SKULL_HEAD_PATH = TERRARIA_LIB / "01_Boss/骷髅王_头部_NPC035/frame_00.png"
SKULL_HAND_PATH = TERRARIA_LIB / "01_Boss/骷髅王_手部_NPC036/frame_00.png"
BONE_ARM_PATH = TERRARIA_LIB / "01_Boss/Boss额外配件/骷髅王_额外配件_骨臂/完整精灵图.png"

FONT_NOTO_SC = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
FONT_BAHN = r"C:\Windows\Fonts\bahnschrift.ttf"
FONT_MSYH = r"C:\Windows\Fonts\msyh.ttc"

OUT_DIR.mkdir(parents=True, exist_ok=True)
_ICON_CACHE: Dict[str, Image.Image] = {}


def load_real_os_icons() -> Dict[str, Image.Image]:
    if _ICON_CACHE:
        return _ICON_CACHE

    cache_dir = Path(tempfile.gettempdir()) / "ep04_win11_os_icons_v1"
    cache_dir.mkdir(parents=True, exist_ok=True)
    needed = ["folder", "explorer", "edge", "steam"]

    if not all((cache_dir / f"{k}.png").exists() for k in needed[:3]):
        ps = rf"""
Add-Type -AssemblyName System.Drawing
$code = @"
using System;
using System.Runtime.InteropServices;
public class HiIcon2 {{
  [DllImport("user32.dll", CharSet = CharSet.Auto)]
  public static extern uint PrivateExtractIcons(string lpszFile, int nIconIndex, int cxIcon, int cyIcon, IntPtr[] phicon, uint[] piconid, uint nIcons, uint flags);
  [DllImport("user32.dll", SetLastError = true)]
  public static extern bool DestroyIcon(IntPtr hIcon);
}}
"@
Add-Type -TypeDefinition $code
$outDir = '{cache_dir}'
function Save-Hi($file, $idx, $name) {{
  if (!(Test-Path $file)) {{ return }}
  $h = New-Object IntPtr[] 1
  $id = New-Object uint32[] 1
  $n = [HiIcon2]::PrivateExtractIcons($file, $idx, 64, 64, $h, $id, 1, 0)
  if ($n -gt 0 -and $h[0] -ne [IntPtr]::Zero) {{
    $ic = [System.Drawing.Icon]::FromHandle($h[0])
    $bmp = $ic.ToBitmap()
    $bmp.Save((Join-Path $outDir "$name.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose(); $ic.Dispose()
    [HiIcon2]::DestroyIcon($h[0]) | Out-Null
  }}
}}
Save-Hi 'C:\Windows\System32\imageres.dll' 3 'folder'
Save-Hi 'C:\Windows\explorer.exe' 0 'explorer'
Save-Hi 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' 0 'edge'
$steam = @('C:\Program Files (x86)\Steam\steam.exe','D:\Steam\steam.exe','E:\Steam\steam.exe') | Where-Object {{ Test-Path $_ }} | Select-Object -First 1
if ($steam) {{ Save-Hi $steam 0 'steam' }}
"""
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, capture_output=True)

    for k in needed:
        p = cache_dir / f"{k}.png"
        if p.exists():
            _ICON_CACHE[k] = Image.open(p).convert("RGBA")

    if TERRARIA_ICO.exists():
        _ICON_CACHE["terraria"] = Image.open(TERRARIA_ICO).convert("RGBA")
    return _ICON_CACHE


def noto_sc(size: int, weight: int = 900) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(FONT_NOTO_SC, size)
    f.set_variation_by_axes([weight])
    return f


def msyh(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_MSYH, size)


def bahn(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BAHN, size)


def cover_crop(img: Image.Image, tw: int, th: int) -> Image.Image:
    sw, sh = img.size
    sc = max(tw / sw, th / sh)
    nw, nh = int(round(sw * sc)), int(round(sh * sc))
    r = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0, y0 = (nw - tw) // 2, (nh - th) // 2
    return r.crop((x0, y0, x0 + tw, y0 + th))


def add_radial_glow(
    canvas: Image.Image,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    color_rgb: Tuple[int, int, int],
    max_alpha: int = 120,
    steps: int = 24,
) -> Image.Image:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(max_alpha * ((1.0 - t) ** 1.85))
        if a > 0:
            d.ellipse((cx - rx * t, cy - ry * t, cx + rx * t, cy + ry * t), fill=(*color_rgb, a))
    return Image.alpha_composite(canvas, layer)


def tint_sprite(im: Image.Image, rgb: Tuple[int, int, int], alpha_mul: float = 1.0) -> Image.Image:
    a = im.getchannel("A").point(lambda v: int(v * alpha_mul))
    out = Image.new("RGBA", im.size, (*rgb, 255))
    out.putalpha(a)
    return out


def add_crisp_pixel_outline(spr_native: Image.Image, color_rgba: Tuple[int, int, int, int], thickness: int = 1) -> Image.Image:
    w, h = spr_native.size
    pad = thickness + 1
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    a = spr_native.getchannel("A")
    rim = Image.new("RGBA", spr_native.size, color_rgba)
    rim.putalpha(a)
    for dy in range(-thickness, thickness + 1):
        for dx in range(-thickness, thickness + 1):
            if dx == 0 and dy == 0:
                continue
            if abs(dx) + abs(dy) <= thickness + 1:
                out.alpha_composite(rim, (pad + dx, pad + dy))
    out.alpha_composite(spr_native, (pad, pad))
    return out


def paste_sprite_shadow(
    canvas: Image.Image,
    spr: Image.Image,
    cx: float,
    cy: float,
    glow_rgb: Tuple[int, int, int] | None = None,
    glow_blur: int = 18,
    glow_alpha: int = 100,
    shadow_alpha: int = 210,
    shadow_offset: Tuple[int, int] = (0, 12),
    shadow_blur: int = 14,
):
    px = int(round(cx - spr.width * 0.5))
    py = int(round(cy - spr.height * 0.5))
    if glow_rgb:
        pad = glow_blur * 2 + 8
        gl = Image.new("RGBA", (spr.width + pad * 2, spr.height + pad * 2), (0, 0, 0, 0))
        gl.paste((*glow_rgb, glow_alpha), (pad, pad), mask=spr.split()[3])
        gl = gl.filter(ImageFilter.GaussianBlur(glow_blur))
        canvas.alpha_composite(gl, (px - pad, py - pad))
    if shadow_alpha > 0:
        pad = shadow_blur * 2 + 8
        sh = Image.new("RGBA", (spr.width + pad * 2, spr.height + pad * 2), (0, 0, 0, 0))
        sh.paste((0, 0, 0, shadow_alpha), (pad, pad), mask=spr.split()[3])
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
        canvas.alpha_composite(sh, (px - pad + shadow_offset[0], py - pad + shadow_offset[1]))
    canvas.alpha_composite(spr, (px, py))


# ---------------------------------------------------------
# SPLIT-SCREEN DUAL-TONE WIN11 DESKTOP PANELS + JAGGED DIVIDER
# ---------------------------------------------------------
def make_jagged_split_points(
    W: int,
    H: int,
    x_top: float,
    x_bot: float,
    y_start: int = 0,
    y_end: int | None = None,
    n_segs: int = 18,
    jag_amp: float = 16.0,
    seed: int = 77,
) -> List[Tuple[float, float]]:
    if y_end is None:
        y_end = H
    rng = random.Random(seed)
    pts: List[Tuple[float, float]] = []
    for i in range(n_segs + 1):
        t = i / float(n_segs)
        y = y_start + (y_end - y_start) * t
        x = x_top + (x_bot - x_top) * t
        if 0 < i < n_segs:
            # Subtle sharp anime lightning crack jitter (keep small near center sword so it hugs cleanly!)
            amp = jag_amp * (0.65 if 0.35 < t < 0.65 else 1.0)
            x += (1 if i % 2 == 0 else -1) * rng.uniform(amp * 0.45, amp)
        pts.append((x, y))
    return pts


def build_split_masks(W: int, H: int, split_pts: List[Tuple[float, float]]) -> Tuple[Image.Image, Image.Image]:
    left_poly = [(0, 0), (split_pts[0][0], 0)] + split_pts + [(split_pts[-1][0], H), (0, H)]
    right_poly = [(W, 0), (split_pts[0][0], 0)] + split_pts + [(split_pts[-1][0], H), (W, H)]
    m_left = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_left).polygon(left_poly, fill=255)
    m_right = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_right).polygon(right_poly, fill=255)
    return m_left, m_right


def build_split_win11_backgrounds(
    W: int,
    H: int,
    hero_glow_pt: Tuple[float, float],
    boss_glow_pt: Tuple[float, float],
) -> Tuple[Image.Image, Image.Image]:
    """
    LEFT PANEL: Bright, iconic Win11 Dark Bloom royal-blue desktop w/ electric violet Hero lighting!
    RIGHT PANEL: Same Win11 Bloom petals corrupted into ominous deep crimson-obsidian Boss atmosphere!
    """
    wp = Image.open(WALLPAPER_RAW).convert("RGB")
    bg_raw = cover_crop(wp, W, H)

    # Left panel: vibrant unmistakable Win11 royal blue
    left_rgb = ImageEnhance.Brightness(bg_raw).enhance(0.90)
    left_rgb = ImageEnhance.Contrast(left_rgb).enhance(1.12)
    left_rgb = ImageEnhance.Color(left_rgb).enhance(1.16)
    left_c = left_rgb.convert("RGBA")
    left_c = add_radial_glow(left_c, hero_glow_pt[0], hero_glow_pt[1], max(W, H) * 0.34, max(W, H) * 0.30, (147, 51, 234), max_alpha=115)
    left_c = add_radial_glow(left_c, hero_glow_pt[0] - 80, hero_glow_pt[1] - 40, max(W, H) * 0.24, max(W, H) * 0.22, (56, 189, 248), max_alpha=65)

    # Right panel: dark ominous crimson-corrupted Win11 Bloom (still recognizably Win11 petals, burning red-black!)
    r_ch, g_ch, b_ch = bg_raw.split()
    # Map blue Bloom petal luminance dramatically into crimson-scarlet highlights while keeping deep obsidian shadows
    new_r = Image.eval(b_ch, lambda v: min(255, int(v * 0.78 + 14)))
    new_g = Image.eval(g_ch, lambda v: int(v * 0.22))
    new_b = Image.eval(b_ch, lambda v: int(v * 0.28 + 10))
    right_rgb = Image.merge("RGB", (new_r, new_g, new_b))
    right_rgb = ImageEnhance.Contrast(right_rgb).enhance(1.18)
    right_c = right_rgb.convert("RGBA")
    right_c = add_radial_glow(right_c, boss_glow_pt[0], boss_glow_pt[1], max(W, H) * 0.36, max(W, H) * 0.32, (220, 38, 38), max_alpha=130)
    right_c = add_radial_glow(right_c, boss_glow_pt[0], boss_glow_pt[1] - 60, max(W, H) * 0.20, max(W, H) * 0.18, (251, 113, 133), max_alpha=65)

    return left_c, right_c


def add_subtle_speed_lines(panel: Image.Image, origin: Tuple[float, float], color_rgba: Tuple[int, int, int, int], seed: int = 11, count: int = 26) -> Image.Image:
    """Clean graphic fighting-game radial motion streaks behind the close-up characters (crisp, non-messy)."""
    W, H = panel.size
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = random.Random(seed)
    ox, oy = origin
    max_r = math.hypot(W, H)
    for _ in range(count):
        ang = rng.uniform(0, math.tau)
        r0 = rng.uniform(max_r * 0.14, max_r * 0.28)
        r1 = rng.uniform(max_r * 0.55, max_r * 0.95)
        w = rng.choice([2, 3, 4])
        p0 = (ox + math.cos(ang) * r0, oy + math.sin(ang) * r0)
        p1 = (ox + math.cos(ang) * r1, oy + math.sin(ang) * r1)
        d.line([p0, p1], fill=color_rgba, width=w)
    layer = layer.filter(ImageFilter.GaussianBlur(1.5))
    return Image.alpha_composite(panel, layer)


# ---------------------------------------------------------
# 100% REAL TERRARIA HERO CLOSE-UP (BRAND-NEW FIERCE ACTION POSE `T06_F02`!)
# ---------------------------------------------------------
def add_crisp_screen_outline(spr_up: Image.Image, color_rgba: Tuple[int, int, int, int], px_thick: int = 6) -> Image.Image:
    """
    Adds a razor-crisp uniform screen-space pixel rim outline strictly around the EXTERIOR silhouette
    (closing interior transparent pixel holes via border flood-fill so NO hollow white boxes appear inside limbs!).
    """
    from collections import deque

    w, h = spr_up.size
    pad = px_thick + 4
    pw, ph = w + pad * 2, h + pad * 2
    a_pad = Image.new("L", (pw, ph), 0)
    a_pad.paste(spr_up.getchannel("A"), (pad, pad))
    px = a_pad.load()

    # BFS from outer border (0, 0) to mark ONLY true exterior background pixels (a < 128)
    ext = bytearray(pw * ph)
    q = deque([(0, 0)])
    ext[0] = 1
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < pw and 0 <= ny < ph:
                idx = ny * pw + nx
                if not ext[idx] and px[nx, ny] < 128:
                    ext[idx] = 1
                    q.append((nx, ny))

    # Solid silhouette mask (interior transparent gaps filled solid -> zero internal white outline squares!)
    solid = Image.new("L", (pw, ph), 255)
    spx = solid.load()
    for y in range(ph):
        row = y * pw
        for x in range(pw):
            if ext[row + x]:
                spx[x, y] = 0

    dilated = solid.filter(ImageFilter.MaxFilter(px_thick * 2 + 1))
    # Subtract interior solid so outline only draws OUTSIDE the silhouette (leaves interior gaps transparent!)
    dpx = dilated.load()
    for y in range(ph):
        for x in range(pw):
            if spx[x, y] > 0:
                dpx[x, y] = 0

    out = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    rim = Image.new("RGBA", (pw, ph), color_rgba)
    rim.putalpha(dilated)
    out.alpha_composite(rim, (0, 0))
    out.alpha_composite(spr_up, (pad, pad))
    return out


def draw_closeup_action_hero(
    panel: Image.Image,
    cx: float,
    cy: float,
    pixel_scale: int = 12,
    outline_px: int = 6,
    tag: str = "",
) -> Tuple[int, int, int, int]:
    """
    HUGE 3/4-body / close-up Shadow Armor + Shield of Cthulhu Hero in brand-new dynamic aerial
    Shield-charge combat pose (`T06_F02`, 100% native 2x2 official Terraria pixel grid!).
    Razor-crisp uniform 6px rim outline (ZERO chunky marshmallow border!) — cropped stylishly (`不必全身`).
    """
    raw = Image.open(HERO_POSE_PATH).convert("RGBA")
    bb = raw.getbbox()
    if bb:
        raw = raw.crop(bb)
    raw = ImageEnhance.Brightness(raw).enhance(1.24)
    raw = ImageEnhance.Contrast(raw).enhance(1.16)
    raw = ImageEnhance.Color(raw).enhance(1.20)

    raw_up = raw.resize((raw.width * pixel_scale, raw.height * pixel_scale), Image.Resampling.NEAREST)
    up = add_crisp_screen_outline(raw_up, (246, 228, 255, 245), px_thick=outline_px)

    # Dark localized shadow cushion behind Hero so Shadow Armor & Shield pop violently at 175px
    dk = Image.new("RGBA", panel.size, (0, 0, 0, 0))
    ImageDraw.Draw(dk).ellipse(
        (cx - up.width * 0.60, cy - up.height * 0.58, cx + up.width * 0.60, cy + up.height * 0.58),
        fill=(5, 8, 24, 175),
    )
    dk = dk.filter(ImageFilter.GaussianBlur(40))
    panel.alpha_composite(dk)

    # Single crisp pixel afterimage trail behind his lunge for explosive anime rush feel!
    gh = tint_sprite(raw_up, (168, 85, 247), 0.32)
    panel.alpha_composite(gh, (int(cx - 32 - gh.width * 0.5), int(cy + 12 - gh.height * 0.5)))

    paste_sprite_shadow(
        panel, up, cx, cy,
        glow_rgb=(192, 132, 252), glow_blur=24, glow_alpha=105,
        shadow_alpha=230, shadow_offset=(0, 16), shadow_blur=18,
    )
    x0, x1 = int(cx - up.width * 0.5), int(cx + up.width * 0.5)
    y0, y1 = int(cy - up.height * 0.5), int(cy + up.height * 0.5)
    if tag:
        print(f"  [{tag}] Hero ({up.width}x{up.height}) x=[{x0}..{x1}] y=[{y0}..{y1}]")
    return x0, y0, x1, y1


# ---------------------------------------------------------
# 100% REAL OFFICIAL SKELETRON CLOSE-UP (MASSIVE SKULL + PREDATORY CLAW!)
# ---------------------------------------------------------
def build_pixel_rage_skeletron_head(scale: float) -> Image.Image:
    raw = Image.open(SKULL_HEAD_PATH).convert("RGBA")
    px = raw.load()
    eye_boxes = [(28, 52, 46, 70), (68, 52, 86, 70)]
    for x0, y0, x1, y1 in eye_boxes:
        ecx, ecy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b, a = px[x, y]
                if a > 128 and r < 98 and g < 98 and b < 78:
                    dist = math.hypot((x - ecx) / 7.2, (y - ecy) / 7.2)
                    if dist < 0.32:
                        px[x, y] = (255, 252, 215, 255)
                    elif dist < 0.68:
                        px[x, y] = (255, 36, 62, 255)
                    else:
                        px[x, y] = (155, 10, 30, 255)
        icx, icy = int(round(ecx)), int(round(ecy))
        for dx in range(-5, 6):
            px[icx + dx, icy] = (255, 252, 225, 255) if abs(dx) <= 2 else (255, 72, 92, 255)
        for dy in range(-3, 4):
            px[icx, icy + dy] = (255, 252, 225, 255) if abs(dy) <= 1 else (255, 72, 92, 255)

    bb = raw.getbbox()
    cropped = raw.crop(bb)
    # Crisp 1px pale-crimson bone highlight outline? Keep authentic bone edges crisp!
    nw, nh = int(round(cropped.width * scale)), int(round(cropped.height * scale))
    return cropped.resize((nw, nh), Image.Resampling.NEAREST)


def fade_bone_shoulder_end(bone_im: Image.Image, fade_top_ratio: float = 0.18) -> Image.Image:
    out = bone_im.copy()
    w, h = out.size
    px = out.load()
    fade_h = max(1, int(h * fade_top_ratio))
    for y in range(fade_h):
        t = y / float(fade_h)
        mul_a = t ** 1.15
        mul_c = 0.44 + 0.56 * t
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 0:
                px[x, y] = (int(r * mul_c), int(g * mul_c), int(b * mul_c), int(a * mul_a))
    return out


def draw_closeup_boss_skeletron(
    panel: Image.Image,
    hx: float,
    hy: float,
    lx: float,
    ly: float,
    rx: float | None,
    ry: float | None,
    head_scale: float,
    l_arm_scale: float,
    r_arm_scale: float = 2.4,
    head_rot: float = -10.0,
    l_hand_rot: float | None = None,
    r_hand_rot: float = 28.0,
    tag: str = "",
) -> Tuple[int, int]:
    """
    HUGE CLOSE-UP TERRIFYING SKELETRON occupying the Right Half (`不必全身`!):
      - Massive pure-pixel crimson-eyed skull glaring furiously across the center split!
      - Natural anatomically continuous IK bone arms (`l_hand_rot` auto-aligned within natural wrist
        range of the forearm vector when omitted -> ZERO 90-deg dislocated wrist snap, ZERO `<` fold!)
    """
    bone_raw = Image.open(BONE_ARM_PATH).convert("RGBA")
    hand_raw = Image.open(SKULL_HAND_PATH).convert("RGBA")

    def draw_arm(hand_cx: float, hand_cy: float, side: float, asc: float, hand_rot_deg: float | None):
        bone_up = bone_raw.resize(
            (int(round(bone_raw.width * asc)), int(round(bone_raw.height * asc))),
            Image.Resampling.NEAREST,
        )
        bone_upper = fade_bone_shoulder_end(bone_up, fade_top_ratio=0.18)

        R = 114.0 * asc
        sh_x = hx - (22.0 if side > 0 else 18.0) * side * head_scale
        sh_y = hy + (46.0 if side > 0 else 40.0) * head_scale

        # Preliminary wrist estimate using initial guess (or straight down if auto)
        init_rot = hand_rot_deg if hand_rot_deg is not None else (-18.0 if side > 0 else 28.0)
        rad_h = math.radians(-init_rot)
        wrist_off_y = -34.0 * asc
        wx = hand_cx - wrist_off_y * math.sin(rad_h)
        wy = hand_cy + wrist_off_y * math.cos(rad_h)

        dx, dy = wx - sh_x, wy - sh_y
        D = max(1.0, math.hypot(dx, dy))
        max_d = 1.94 * R
        min_d = 1.38 * R  # Keeps elbow open & natural (prevents sharp `<` inward kink!)
        if D > max_d:
            wx = sh_x + dx * (max_d / D)
            wy = sh_y + dy * (max_d / D)
            dx, dy = wx - sh_x, wy - sh_y
            D = max_d
        elif D < min_d:
            wx = sh_x + dx * (min_d / D)
            wy = sh_y + dy * (min_d / D)
            dx, dy = wx - sh_x, wy - sh_y
            D = min_d

        half_d = D * 0.5
        h_perp = math.sqrt(max(0.0, R * R - half_d * half_d))
        ux, uy = dx / D, dy / D
        n1 = (-uy, ux)
        n2 = (uy, -ux)
        pref_x, pref_y = -side * 1.0, -0.15
        nx, ny = n1 if (n1[0] * pref_x + n1[1] * pref_y) >= (n2[0] * pref_x + n2[1] * pref_y) else n2
        ex = (sh_x + wx) * 0.5 + nx * h_perp
        ey = (sh_y + wy) * 0.5 + ny * h_perp

        forearm_deg = -(math.degrees(math.atan2(wy - ey, wx - ex)) - 90.0)
        if hand_rot_deg is None:
            # Anatomically natural slight predatory curl (~8 deg inward from forearm axis -> ZERO broken wrist!)
            final_rot = forearm_deg - (10.0 * side)
        else:
            final_rot = hand_rot_deg
        rad_f = math.radians(-final_rot)
        hand_cx = wx + wrist_off_y * math.sin(rad_f)
        hand_cy = wy - wrist_off_y * math.cos(rad_f)

        for seg_idx, ((ax, ay), (bx, by)) in enumerate([((sh_x, sh_y), (ex, ey)), ((ex, ey), (wx, wy))]):
            cx_s, cy_s = (ax + bx) * 0.5, (ay + by) * 0.5
            ang = -(math.degrees(math.atan2(by - ay, bx - ax)) - 90.0)
            src = bone_upper if seg_idx == 0 else bone_up
            rot = src.rotate(ang, resample=Image.Resampling.NEAREST, expand=True)
            paste_sprite_shadow(panel, rot, cx_s, cy_s, glow_rgb=None, shadow_alpha=205, shadow_offset=(0, 12), shadow_blur=14)
        return hand_cx, hand_cy, final_rot, forearm_deg, (ex, ey), (min(sh_x, ex, wx), max(sh_x, ex, wx), min(sh_y, ey, wy), max(sh_y, ey, wy))

    sh_pool = Image.new("RGBA", panel.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh_pool).ellipse(
        (hx - 95 * head_scale, hy - 25 * head_scale, hx + 95 * head_scale, hy + 125 * head_scale),
        fill=(12, 2, 10, 180),
    )
    sh_pool = sh_pool.filter(ImageFilter.GaussianBlur(int(26 * head_scale)))
    panel.alpha_composite(sh_pool)

    # Outer right arm (if enabled) behind skull
    r_info = None
    if rx is not None and ry is not None:
        rx_f, ry_f, r_rot_f, r_fa_deg, r_elb, r_bb = draw_arm(rx, ry, side=-1.0, asc=r_arm_scale, hand_rot_deg=r_hand_rot)
        r_info = (rx_f, ry_f, r_rot_f, r_fa_deg, r_bb)

    # Foreground left lunging arm behind skull
    lx_f, ly_f, l_rot_f, l_fa_deg, l_elb, l_bb = draw_arm(lx, ly, side=1.0, asc=l_arm_scale, hand_rot_deg=l_hand_rot)

    # Massive Rage Skull
    head_up = build_pixel_rage_skeletron_head(head_scale)
    head_rot_im = head_up.rotate(head_rot, resample=Image.Resampling.NEAREST, expand=True)
    paste_sprite_shadow(
        panel, head_rot_im, hx, hy,
        glow_rgb=(239, 38, 64), glow_blur=34, glow_alpha=125,
        shadow_alpha=235, shadow_offset=(0, 16), shadow_blur=20,
    )

    # Claws cleanly on top
    if r_info is not None:
        rx_f, ry_f, r_rot_f, r_fa_deg, r_bb = r_info
        hand_r = hand_raw.resize(
            (int(round(hand_raw.width * r_arm_scale)), int(round(hand_raw.height * r_arm_scale))),
            Image.Resampling.NEAREST,
        ).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        hr_rot = hand_r.rotate(r_rot_f, resample=Image.Resampling.NEAREST, expand=True)
        paste_sprite_shadow(panel, hr_rot, rx_f, ry_f, glow_rgb=None, shadow_alpha=215, shadow_offset=(0, 12), shadow_blur=14)
    else:
        hr_rot = None

    hand_l = hand_raw.resize(
        (int(round(hand_raw.width * l_arm_scale)), int(round(hand_raw.height * l_arm_scale))),
        Image.Resampling.NEAREST,
    )
    hl_rot = hand_l.rotate(l_rot_f, resample=Image.Resampling.NEAREST, expand=True)
    paste_sprite_shadow(panel, hl_rot, lx_f, ly_f, glow_rgb=(220, 38, 38), glow_blur=18, glow_alpha=70, shadow_alpha=220, shadow_offset=(0, 14), shadow_blur=16)

    skull_top = int(hy - head_rot_im.height * 0.5)
    skull_bot = int(hy + head_rot_im.height * 0.5)
    skull_left = int(hx - head_rot_im.width * 0.5)
    skull_right = int(hx + head_rot_im.width * 0.5)
    if tag:
        l_min_x = int(min(l_bb[0], lx_f - hl_rot.width * 0.5))
        l_max_y = int(max(l_bb[3], ly_f + hl_rot.height * 0.5))
        r_str = ""
        if r_info is not None and hr_rot is not None:
            r_max_x = int(max(r_info[4][1], r_info[0] + hr_rot.width * 0.5))
            r_max_y = int(max(r_info[4][3], r_info[1] + hr_rot.height * 0.5))
            r_str = f" | R_hand=({int(r_info[0])},{int(r_info[1])}) r_fa={r_info[3]:.1f} r_rot={r_info[2]:.1f} max_x={r_max_x} max_y={r_max_y}"
        print(
            f"  [{tag}] Skull x=[{skull_left}..{skull_right}] y=[{skull_top}..{skull_bot}] | "
            f"L_elb=({int(l_elb[0])},{int(l_elb[1])}) L_hand=({int(lx_f)},{int(ly_f)}) "
            f"l_fa={l_fa_deg:.1f} l_rot={l_rot_f:.1f} min_x={l_min_x} max_y={l_max_y}{r_str}"
        )
    return skull_top, skull_bot


# ---------------------------------------------------------
# CENTER DIVIDER: JAGGED COMIC RIFT + OFFICIAL PROJ0972 SLASH + NIGHT'S EDGE + GIANT WHITE MOUSE CURSOR!
# ---------------------------------------------------------
def make_classic_upright_windows_cursor(scale: float = 6.0) -> Image.Image:
    pts = [(2, 2), (2, 27), (8.5, 20.5), (13, 31.5), (17.5, 29.5), (13, 19), (22, 19)]
    pad = 10
    w = int((26 + pad * 2) * scale)
    h = int((34 + pad * 2) * scale)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sc_pts = [((x + pad) * scale, (y + pad) * scale) for x, y in pts]

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 6, y + 10) for x, y in sc_pts], fill=(0, 0, 0, 235))
    sh = sh.filter(ImageFilter.GaussianBlur(11))
    im.alpha_composite(sh)

    bw = max(5, int(round(scale * 1.50)))
    d.polygon(sc_pts, fill=(255, 255, 255, 255))
    for k in range(len(sc_pts)):
        d.line([sc_pts[k], sc_pts[(k + 1) % len(sc_pts)]], fill=(8, 12, 22, 255), width=bw)
    d.polygon(sc_pts, fill=(255, 255, 255, 255))
    for k in range(len(sc_pts)):
        d.line([sc_pts[k], sc_pts[(k + 1) % len(sc_pts)]], fill=(8, 12, 22, 255), width=max(4, bw - 1))

    bb = im.getbbox()
    return im.crop(bb) if bb else im


def draw_center_rift_and_airdrop_divider(
    canvas: Image.Image,
    split_pts: List[Tuple[float, float]],
    sword_cx: float,
    sword_cy: float,
    sword_scale: int = 6,
    cursor_scale: float = 6.2,
    spine_w: int = 18,
    slash_scale: float = 3.2,
    tag: str = "",
):
    """
    THE SIGNATURE EP04 CENTER DIVIDER separating Left Hero & Right Skeletron:
      1. Thick pitch-black comic/fighting-game jagged split spine + blazing violet-magenta aura
      2. Crisp razor-bright electric-white lightning core + official Terraria `永夜刃_Proj0972.png`
         purple energy surge + square pixel sparks bursting along the seam!
      3. MASSIVE blazing official `永夜刃_Item0273.png` plunged right down the center split
         + GIANT classic 0-deg pure-white Windows Mouse Cursor air-dropping it right along the rift!
    """
    W, H = canvas.size

    # 1. Violet-magenta energy aura glowing softly out from the split seam
    aura = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aura)
    ad.line(split_pts, fill=(192, 64, 255, 200), width=spine_w * 3)
    aura = aura.filter(ImageFilter.GaussianBlur(22))
    canvas.alpha_composite(aura)

    # 2. Bold solid black comic cut spine + crisp bright electric-white lightning core right down the split!
    #    (Clean razor-sharp comic rift — zero fuzzy blob stuck behind the sword!)
    seam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(seam)
    sd.line(split_pts, fill=(6, 6, 16, 255), width=spine_w + 10, joint="curve")
    sd.line(split_pts, fill=(216, 110, 255, 255), width=max(8, spine_w // 2 + 2), joint="curve")
    sd.line(split_pts, fill=(255, 248, 255, 255), width=max(4, spine_w // 4 + 1), joint="curve")
    canvas.alpha_composite(seam)

    # 4. Crisp Terraria square pixel sparks bursting out along the split seam
    sp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    spd = ImageDraw.Draw(sp)
    rng = random.Random(2026)
    for px_s, py_s in split_pts[2:-2]:
        for _ in range(3):
            ox = rng.uniform(-95, 95)
            oy = rng.uniform(-45, 45)
            sz = rng.choice([7, 9, 12])
            col = rng.choice([(255, 255, 255, 245), (245, 208, 254, 245), (217, 70, 239, 240), (253, 224, 71, 235)])
            spd.rectangle([px_s + ox - sz * 0.5, py_s + oy - sz * 0.5, px_s + ox + sz * 0.5, py_s + oy + sz * 0.5], fill=col)
    canvas.alpha_composite(sp)

    # 5. MASSIVE Blazing Official Terraria Night's Edge (`永夜刃_Item0273.png`) plunged down the center split!
    ne_raw = Image.open(NE_ITEM_PATH).convert("RGBA")
    ne_pop = ImageEnhance.Brightness(ne_raw).enhance(1.38)
    ne_pop = ImageEnhance.Color(ne_pop).enhance(1.32)
    ne_pop = ImageEnhance.Contrast(ne_pop).enhance(1.18)
    ne_rim = add_crisp_pixel_outline(ne_pop, (255, 236, 255, 250), thickness=1)
    ne_up = ne_rim.resize((ne_rim.width * sword_scale, ne_rim.height * sword_scale), Image.Resampling.NEAREST)
    # -135 deg turns the 45-deg Terraria sword into a razor-sharp vertical pixel diamond pointing straight down!
    ne_up = ne_up.rotate(-135.0, resample=Image.Resampling.NEAREST, expand=True)

    paste_sprite_shadow(
        canvas, ne_up, sword_cx, sword_cy,
        glow_rgb=(217, 70, 239), glow_blur=28, glow_alpha=200,
        shadow_alpha=240, shadow_offset=(0, 14), shadow_blur=18,
    )

    # 6. GIANT Classic 0-deg Upright Pure-White Windows Mouse Cursor gripping/air-dropping Night's Edge by its HILT/CROSSGUARD!
    #    Positioned cleanly at upper-right hilt (`-0.36*h`), physically realistic drag-and-drop AND opens full clear space below for Skeletron's left arm!
    cursor_im = make_classic_upright_windows_cursor(scale=cursor_scale)
    cur_x = int(sword_cx + ne_up.width * 0.025)
    cur_y = int(sword_cy - ne_up.height * 0.36)
    canvas.alpha_composite(cursor_im, (cur_x, cur_y))

    if tag:
        print(
            f"  [{tag}] Center Night's Edge ({ne_up.width}x{ne_up.height}) "
            f"x=[{int(sword_cx-ne_up.width*0.5)}..{int(sword_cx+ne_up.width*0.5)}] "
            f"y=[{int(sword_cy-ne_up.height*0.5)}..{int(sword_cy+ne_up.height*0.5)}] | "
            f"Cursor ({cursor_im.width}x{cursor_im.height}) x=[{cur_x}..{cur_x+cursor_im.width}] y=[{cur_y}..{cur_y+cursor_im.height}]"
        )


# ---------------------------------------------------------
# AUTHENTIC VIDEO DESKTOP ICONS + WIN11 TASKBAR
# ---------------------------------------------------------
def draw_authentic_video_desktop_icons(
    canvas: Image.Image,
    positions: List[Tuple[int, int]],
    icon_px: int = 70,
):
    icons = load_real_os_icons()
    ic_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ic_layer)
    f_ic = msyh(max(15, int(round(icon_px * 0.26))))

    entries = [
        ("terraria", "Terraria"),
        ("steam", "Steam"),
        ("folder", "泰拉素材"),
    ]

    for (key, label_txt), (x_center, cy) in zip(entries, positions):

        if key == "terraria":
            bw = int(icon_px * 1.48)
            bh = int(icon_px * 1.64)
            bx0 = int(x_center - bw * 0.5)
            by0 = int(cy - icon_px * 0.60)
            d.rounded_rectangle(
                [bx0, by0, bx0 + bw, by0 + bh],
                radius=9,
                fill=(96, 185, 255, 92),
                outline=(180, 228, 255, 245),
                width=2,
            )

        im = icons.get(key)
        if im is not None:
            if key == "terraria":
                bb = im.getbbox()
                ic_trim = im.crop(bb) if bb else im
                sc = icon_px / max(ic_trim.width, ic_trim.height)
                resized = ic_trim.resize((int(round(ic_trim.width * sc)), int(round(ic_trim.height * sc))), Image.Resampling.LANCZOS)
            else:
                resized = im.resize((icon_px, icon_px), Image.Resampling.LANCZOS)
                resized = ImageEnhance.Brightness(resized).enhance(1.12)

            sh = Image.new("RGBA", (resized.width + 14, resized.height + 14), (0, 0, 0, 0))
            sh.paste((0, 0, 0, 180), (7, 7), mask=resized.split()[3])
            sh = sh.filter(ImageFilter.GaussianBlur(4))
            ic_layer.alpha_composite(sh, (int(x_center - sh.width * 0.5), int(cy - sh.height * 0.5 + 3)))
            ic_layer.alpha_composite(resized, (int(x_center - resized.width * 0.5), int(cy - resized.height * 0.5)))

        bb = d.textbbox((0, 0), label_txt, font=f_ic)
        tx = int(x_center - (bb[2] - bb[0]) * 0.5)
        ty = int(cy + icon_px * 0.5 + 6)
        tw_lbl = bb[2] - bb[0]
        th_lbl = bb[3] - bb[1]
        pill = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle(
            [tx - 8, ty - 2, tx + tw_lbl + 8, ty + th_lbl + 8],
            radius=8,
            fill=(4, 8, 22, 145),
        )
        pill = pill.filter(ImageFilter.GaussianBlur(5))
        ic_layer = Image.alpha_composite(ic_layer, pill)
        d = ImageDraw.Draw(ic_layer)
        for ox, oy in ((-1, 1), (1, 1), (0, 2), (2, 2)):
            d.text((tx + ox, ty + oy), label_txt, fill=(0, 0, 0, 250), font=f_ic)
        d.text((tx, ty), label_txt, fill=(255, 255, 255, 255), font=f_ic)

    canvas.alpha_composite(ic_layer)


def draw_real_win11_taskbar(canvas: Image.Image, taskbar_h: int = 52):
    icons = load_real_os_icons()
    W, H = canvas.size
    tb = Image.new("RGBA", (W, taskbar_h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tb)
    td.rectangle([0, 0, W, taskbar_h], fill=(14, 18, 30, 244))
    td.line([(0, 0), (W, 0)], fill=(148, 178, 220, 160), width=2)
    tcy = taskbar_h // 2
    cx = W // 2
    s = max(7, taskbar_h // 5)
    sx = cx - 142
    for r in range(2):
        for c_i in range(2):
            col = (56, 189, 248, 255) if (r + c_i == 0) else ((37, 150, 235, 255) if (r + c_i == 1) else (29, 120, 216, 255))
            td.rectangle(
                [sx + c_i * (s + 2), tcy - s - 1 + r * (s + 2), sx + c_i * (s + 2) + s, tcy - s - 1 + r * (s + 2) + s],
                fill=col,
            )
    td.rounded_rectangle(
        [sx + 38, tcy - 14, sx + 168, tcy + 14], radius=14,
        fill=(30, 36, 52, 235), outline=(95, 115, 148, 120), width=1,
    )
    td.ellipse([sx + 50, tcy - 6, sx + 60, tcy + 4], outline=(185, 200, 222, 225), width=2)
    td.line([(sx + 59, tcy + 3), (sx + 64, tcy + 8)], fill=(185, 200, 222, 225), width=2)
    td.text((sx + 74, tcy), "搜索", fill=(175, 190, 215, 225), font=noto_sc(max(13, taskbar_h // 4), 500), anchor="lm")

    ic_sz = max(24, int(taskbar_h * 0.54))
    ex = sx + 198
    if "explorer" in icons:
        e_im = icons["explorer"].resize((ic_sz, ic_sz), Image.Resampling.LANCZOS)
        tb.alpha_composite(e_im, (ex - ic_sz // 2, tcy - ic_sz // 2))
    edx = ex + 44
    if "edge" in icons:
        ed_im = icons["edge"].resize((ic_sz, ic_sz), Image.Resampling.LANCZOS)
        tb.alpha_composite(ed_im, (edx - ic_sz // 2, tcy - ic_sz // 2))
    tx = edx + 46
    td.rounded_rectangle(
        [tx - 20, tcy - 19, tx + 20, tcy + 19], radius=6,
        fill=(44, 56, 86, 235), outline=(192, 132, 252, 205), width=1,
    )
    if "terraria" in icons:
        t_im = icons["terraria"]
        bb = t_im.getbbox()
        t_trim = t_im.crop(bb) if bb else t_im
        sc = (ic_sz + 2) / max(t_trim.width, t_trim.height)
        t_res = t_trim.resize((int(round(t_trim.width * sc)), int(round(t_trim.height * sc))), Image.Resampling.LANCZOS)
        tb.alpha_composite(t_res, (tx - t_res.width // 2, tcy - t_res.height // 2))
    td.rounded_rectangle([tx - 8, taskbar_h - 5, tx + 8, taskbar_h - 2], radius=2, fill=(216, 180, 254, 255))
    td.text((W - 24, tcy), "23:59", fill=(225, 232, 245, 230), font=bahn(max(15, int(taskbar_h * 0.34))), anchor="rm")
    canvas.alpha_composite(tb, (0, H - taskbar_h))


# ---------------------------------------------------------
# S-TIER HIGH-LUMINANCE POSTER TYPOGRAPHY (`鼠标场外发挂 / 空投永夜刃！`)
# ---------------------------------------------------------
def render_gradient_word(
    txt: str,
    font: ImageFont.FreeTypeFont,
    top_rgb: Tuple[int, int, int],
    bot_rgb: Tuple[int, int, int],
    stroke_w: int,
) -> Tuple[Image.Image, Tuple[int, int]]:
    pad = stroke_w + 16
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bb = tmp.textbbox((0, 0), txt, font=font, stroke_width=stroke_w)
    tw = bb[2] - bb[0] + pad * 2
    th = bb[3] - bb[1] + pad * 2
    ox, oy = pad - bb[0], pad - bb[1]

    stroke_im = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(stroke_im).text(
        (ox, oy), txt, font=font, fill=(6, 8, 20, 255),
        stroke_width=stroke_w, stroke_fill=(6, 8, 20, 255),
    )

    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).text((ox, oy), txt, font=font, fill=255)
    grad = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    y0, y1 = max(0, oy + bb[1]), min(th, oy + bb[3])
    span = max(1, y1 - y0)
    for y in range(th):
        t = max(0.0, min(1.0, (y - y0) / span))
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        gd.line([(0, y), (tw, y)], fill=(r, g, b, 255))
    grad.putalpha(mask)

    return Image.alpha_composite(stroke_im, grad), (ox, oy)


def draw_bold_poster_title(
    canvas: Image.Image,
    anchor_x: float,
    top_y: float,
    align: str,
    line1_parts: List[Tuple[str, str]],
    line2_parts: List[Tuple[str, str]],
    line1_sz: int,
    line2_sz: int,
    tilt_deg: float = 1.6,
    tag: str = "",
) -> Tuple[Image.Image, int, int]:
    f1 = noto_sc(line1_sz, 900)
    f2 = noto_sc(line2_sz, 900)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

    w1 = sum(tmp.textlength(t, font=f1) for t, _ in line1_parts)
    w2 = sum(tmp.textlength(t, font=f2) for t, _ in line2_parts)

    pad_b = 48
    bw = int(max(w1, w2)) + pad_b * 2
    bh = int(line1_sz * 1.05 + line2_sz * 1.24) + pad_b * 2
    block = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(block)

    lx1 = (bw - w1) * 0.5 if align == "center" else pad_b
    lx2 = (bw - w2) * 0.5 if align == "center" else pad_b
    ly1 = pad_b
    ly2 = pad_b + int(line1_sz * 1.03)

    stroke_w = max(5, line2_sz // 22)

    for step in range(11, 0, -2):
        for y_c, x_s, parts, font in [(ly1, lx1, line1_parts, f1), (ly2, lx2, line2_parts, f2)]:
            cx = x_s
            for txt, _ in parts:
                d.text((cx + step * 0.65, y_c + step), txt, font=font, fill=(6, 8, 20, 248), stroke_width=stroke_w, stroke_fill=(6, 8, 20, 248))
                cx += tmp.textlength(txt, font=font)

    for y_c, x_s, parts, font in [(ly1, lx1, line1_parts, f1), (ly2, lx2, line2_parts, f2)]:
        cx = x_s
        for txt, style in parts:
            if style == "gold":
                top_rgb, bot_rgb = (255, 248, 175), (245, 158, 11)
            elif style == "violet":
                top_rgb, bot_rgb = (250, 224, 255), (192, 132, 252)
            else:
                top_rgb, bot_rgb = (255, 255, 255), (225, 238, 255)
            w_im, (ox, oy) = render_gradient_word(txt, font, top_rgb, bot_rgb, stroke_w)
            block.alpha_composite(w_im, (int(round(cx - ox)), int(round(y_c - oy))))
            cx += tmp.textlength(txt, font=font)

    if abs(tilt_deg) > 0.1:
        block = block.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
    bb_b = block.getbbox()
    if bb_b:
        block = block.crop(bb_b)

    paste_y = int(top_y)
    paste_x = int(anchor_x - block.width * 0.5) if align == "center" else int(anchor_x)
    out = canvas.copy()
    out.alpha_composite(block, (paste_x, paste_y))
    exact_top = paste_y
    exact_bot = paste_y + block.height
    if tag:
        print(f"  [{tag}] Poster Title w={block.width} ({100*block.width/canvas.width:.1f}% width) x=[{paste_x}..{paste_x+block.width}] y=[{exact_top}..{exact_bot}]")
    return out, exact_top, exact_bot


def compose_split_scene(
    left_panel: Image.Image,
    right_panel: Image.Image,
    split_pts: List[Tuple[float, float]],
) -> Image.Image:
    W, H = left_panel.size
    m_left, _ = build_split_masks(W, H, split_pts)
    return Image.composite(left_panel, right_panel, m_left)


def apply_top_scrim(c: Image.Image, height: int, max_alpha: int = 165) -> Image.Image:
    W, H = c.size
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(0, height, 4):
        a = int(max_alpha * ((1.0 - y / float(height)) ** 1.35))
        sd.line((0, y, W, y), fill=(4, 6, 18, a), width=6)
    return Image.alpha_composite(c, scrim)


# =========================================================
# 1) 16:9 (1920 x 1080) — Bilibili PC / Universal Horizontal
# =========================================================
def make_16x9():
    W, H = 1920, 1080
    TASKBAR_H = 52
    split_pts = make_jagged_split_points(W, H, x_top=1030, x_bot=890, y_start=0, y_end=H - TASKBAR_H, n_segs=18, jag_amp=15.0, seed=169)

    left_p, right_p = build_split_win11_backgrounds(W, H, hero_glow_pt=(520, 680), boss_glow_pt=(1460, 520))
    left_p = add_subtle_speed_lines(left_p, (520, 660), (168, 210, 255, 42), seed=11, count=24)
    right_p = add_subtle_speed_lines(right_p, (1450, 500), (255, 80, 95, 48), seed=22, count=24)

    # LEFT HALF: 3 authentic icons cleanly left of Hero + HUGE 3/4-body Hero (`scale=13`, cropped stylishly at lower legs!)
    draw_authentic_video_desktop_icons(left_p, [(88, 285), (88, 470), (88, 655)], icon_px=72)
    draw_closeup_action_hero(left_p, cx=545, cy=735, pixel_scale=13, outline_px=6, tag="16x9")

    # RIGHT HALF: HUGE close-up Crimson-Eyed Skeletron — BOTH wrists auto-aligned naturally (`None`), 0px cursor overlap & 0px clipping!
    draw_closeup_boss_skeletron(
        right_p,
        hx=1470, hy=440,
        lx=1240, ly=780,
        rx=1725, ry=780,
        head_scale=3.56,
        l_arm_scale=2.16,
        r_arm_scale=2.02,
        head_rot=-10.0,
        l_hand_rot=None,
        r_hand_rot=None,
        tag="16x9",
    )

    c = compose_split_scene(left_p, right_p, split_pts)

    # CENTER DIVIDER: Blazing Jagged Rift + Giant Night's Edge + Giant Classic White Mouse Cursor!
    draw_center_rift_and_airdrop_divider(
        c, split_pts, sword_cx=946, sword_cy=615, sword_scale=6, cursor_scale=6.2, spine_w=18, tag="16x9",
    )

    c = apply_top_scrim(c, height=340, max_alpha=175)
    c, _, _ = draw_bold_poster_title(
        c, anchor_x=W * 0.5, top_y=24, align="center",
        line1_parts=[("鼠标场外发挂", "white")],
        line2_parts=[("空投", "gold"), ("永夜刃！", "white")],
        line1_sz=96, line2_sz=132, tilt_deg=1.5, tag="16x9",
    )

    draw_real_win11_taskbar(c, taskbar_h=TASKBAR_H)
    out = OUT_DIR / "cover_16x9.png"
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 2) 4:3 (1440 x 1080) — Bilibili Mobile Home Feed (#1 PRIORITY!)
#    - Left Half: Bright Win11 Desktop + 3 unobstructed icons + HUGE 3/4-body Hero (`T06_F02`)!
#    - Center Divider: Jagged violet-white slash rift + Giant Blazing Night's Edge + Giant White Mouse Cursor!
#    - Right Half: Crimson Win11 Desktop + MASSIVE Red-Eyed Skeletron skull + huge lunging claw ABOVE y=920!
# =========================================================
def make_4x3():
    W, H = 1440, 1080
    TASKBAR_H = 52
    split_pts = make_jagged_split_points(W, H, x_top=775, x_bot=665, y_start=0, y_end=H - TASKBAR_H, n_segs=18, jag_amp=14.0, seed=430)

    left_p, right_p = build_split_win11_backgrounds(W, H, hero_glow_pt=(410, 660), boss_glow_pt=(1120, 505))
    left_p = add_subtle_speed_lines(left_p, (410, 645), (168, 210, 255, 42), seed=31, count=22)
    right_p = add_subtle_speed_lines(right_p, (1120, 485), (255, 80, 95, 48), seed=42, count=22)

    # LEFT HALF: 3 authentic icons strictly left of Hero + HUGE 3/4-body Hero (`scale=11`, 0px icon overlap & 0px split-seam clip!)
    draw_authentic_video_desktop_icons(left_p, [(74, 325), (74, 500), (74, 675)], icon_px=64)
    draw_closeup_action_hero(left_p, cx=394, cy=725, pixel_scale=11, outline_px=6, tag="4x3")

    # RIGHT HALF: HUGE close-up Crimson-Eyed Skeletron — BOTH wrists auto-aligned (`None`), strictly ABOVE bottom 13% (`y<=935`)!
    draw_closeup_boss_skeletron(
        right_p,
        hx=1102, hy=425,
        lx=945, ly=725,
        rx=1255, ry=710,
        head_scale=3.16,
        l_arm_scale=1.80,
        r_arm_scale=1.74,
        head_rot=-10.0,
        l_hand_rot=None,
        r_hand_rot=None,
        tag="4x3",
    )

    c = compose_split_scene(left_p, right_p, split_pts)

    # CENTER DIVIDER: Jagged Rift + Giant Blazing Night's Edge + Giant Pure-White Mouse Cursor gripping hilt!
    draw_center_rift_and_airdrop_divider(
        c, split_pts, sword_cx=700, sword_cy=595, sword_scale=5, cursor_scale=5.2, spine_w=16, tag="4x3",
    )

    c = apply_top_scrim(c, height=325, max_alpha=178)
    c, _, _ = draw_bold_poster_title(
        c, anchor_x=W * 0.5, top_y=24, align="center",
        line1_parts=[("鼠标场外发挂", "white")],
        line2_parts=[("空投", "gold"), ("永夜刃！", "white")],
        line1_sz=90, line2_sz=124, tilt_deg=1.5, tag="4x3",
    )

    draw_real_win11_taskbar(c, taskbar_h=TASKBAR_H)
    out = OUT_DIR / "cover_4x3.png"
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 3) 3:4 (1080 x 1440) — Xiaohongshu / Portrait Feed
#    - Left Half: 3 completely UNOBSTRUCTED icons above Hero + HUGE 3/4-body Hero (`T06_F02`)!
#    - Center Divider: Jagged Diagonal Slash Rift + Giant Night's Edge + Giant White Mouse Cursor!
#    - Right Half: HUGE Close-Up Red-Eyed Skeletron skull + massive lunging claw!
# =========================================================
def make_3x4():
    W, H = 1080, 1440
    TASKBAR_H = 54
    split_pts = make_jagged_split_points(W, H, x_top=595, x_bot=485, y_start=0, y_end=H - TASKBAR_H, n_segs=20, jag_amp=14.0, seed=340)

    left_p, right_p = build_split_win11_backgrounds(W, H, hero_glow_pt=(275, 1020), boss_glow_pt=(820, 745))
    left_p = add_subtle_speed_lines(left_p, (275, 1000), (168, 210, 255, 42), seed=51, count=20)
    right_p = add_subtle_speed_lines(right_p, (820, 725), (255, 80, 95, 48), seed=62, count=20)

    # LEFT HALF: Genuine Win11 2-column desktop icon cluster cleanly ABOVE Hero + HUGE Hero (`0px` split-seam clip!)
    draw_authentic_video_desktop_icons(left_p, [(84, 445), (84, 600), (218, 445)], icon_px=62)
    draw_closeup_action_hero(left_p, cx=248, cy=1050, pixel_scale=10, outline_px=6, tag="3x4")

    # RIGHT HALF: HUGE close-up Crimson-Eyed Skeletron — BOTH wrists auto-aligned (`None`), 0px overlap w/ Mouse Cursor, right margin >=45px!
    skull_top, _ = draw_closeup_boss_skeletron(
        right_p,
        hx=812, hy=688,
        lx=648, ly=1178,
        rx=955, ry=1095,
        head_scale=2.96,
        l_arm_scale=1.62,
        r_arm_scale=1.68,
        head_rot=-10.0,
        l_hand_rot=None,
        r_hand_rot=None,
        tag="3x4",
    )

    c = compose_split_scene(left_p, right_p, split_pts)

    # CENTER DIVIDER: Blazing Jagged Rift + Giant Night's Edge + Giant White Mouse Cursor raised cleanly ABOVE Skeletron left arm (`0px` overlap)!
    draw_center_rift_and_airdrop_divider(
        c, split_pts, sword_cx=522, sword_cy=825, sword_scale=5, cursor_scale=4.4, spine_w=15, tag="3x4",
    )

    c = apply_top_scrim(c, height=395, max_alpha=182)
    c, _, t_bot = draw_bold_poster_title(
        c, anchor_x=W * 0.5, top_y=40, align="center",
        line1_parts=[("鼠标场外发挂", "white")],
        line2_parts=[("空投", "gold"), ("永夜刃！", "white")],
        line1_sz=110, line2_sz=146, tilt_deg=1.5, tag="3x4",
    )
    print(f"  [3x4] Title->Skull breathing gap = {skull_top - t_bot} px")

    draw_real_win11_taskbar(c, taskbar_h=TASKBAR_H)
    out = OUT_DIR / "cover_3x4.png"
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


# =========================================================
# 4) 9:16 (1080 x 1920) — Douyin / Kuaishou / Channels
#    - Title strictly inside `x <= 908 < 918` & `y = 310..585` (>=70px margin below y=240 3:4 crop!)
#    - Left Half: 3 completely UNOBSTRUCTED Win11 icons cleanly ABOVE Hero + HUGE 3/4-body Hero (`y<=1425 < 1440`)!
#    - Center Divider: Jagged Diagonal Slash Rift + Giant Night's Edge + Giant White Mouse Cursor!
#    - Right Half: HUGE Close-Up Red-Eyed Skeletron — skull (`x<=906`) & foreground lunging claw (`max_y<=1385 < 1440`)
#      100% inside Douyin safe zone, outer right arm framing close-up right margin!
#    - Bottom 25% (`y=1440..1920`): ZERO taskbar, ZERO clutter — pure silky dark-fade vignette!
# =========================================================
def make_9x16():
    W, H = 1080, 1920
    split_pts = make_jagged_split_points(W, H, x_top=600, x_bot=470, y_start=0, y_end=H, n_segs=22, jag_amp=14.0, seed=916)

    left_p, right_p = build_split_win11_backgrounds(W, H, hero_glow_pt=(265, 1140), boss_glow_pt=(770, 940))
    left_p = add_subtle_speed_lines(left_p, (265, 1130), (168, 210, 255, 42), seed=71, count=20)
    right_p = add_subtle_speed_lines(right_p, (770, 920), (255, 80, 95, 48), seed=82, count=20)

    # LEFT HALF: Genuine Win11 2-column desktop icon cluster cleanly ABOVE Hero (`y=690..875 < Hero top 940`!) — ZERO overlap!
    draw_authentic_video_desktop_icons(left_p, [(84, 695), (84, 845), (218, 695)], icon_px=60)
    draw_closeup_action_hero(left_p, cx=268, cy=1185, pixel_scale=9, outline_px=5, tag="9x16")

    # RIGHT HALF: HUGE close-up Red-Eyed Skeletron — BOTH wrists auto-aligned (`None`), skull (`x<=906`) & front claw (`y<1440`) 100% UI SAFE!
    skull_top, _ = draw_closeup_boss_skeletron(
        right_p,
        hx=772, hy=880,
        lx=616, ly=1320,
        rx=965, ry=1230,
        head_scale=2.76,
        l_arm_scale=1.58,
        r_arm_scale=1.68,
        head_rot=-10.0,
        l_hand_rot=None,
        r_hand_rot=None,
        tag="9x16",
    )

    c = compose_split_scene(left_p, right_p, split_pts)

    # CENTER DIVIDER: Blazing Jagged Rift + Giant Night's Edge + Giant White Mouse Cursor gripping hilt cleanly above left arm!
    draw_center_rift_and_airdrop_divider(
        c, split_pts, sword_cx=520, sword_cy=1040, sword_scale=5, cursor_scale=4.5, spine_w=14, tag="9x16",
    )

    # 100% PURE clean dark vignette fade across Douyin's bottom 25% (`y=1430..1920`) — ZERO taskbar, ZERO clutter!
    bot_scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bot_scrim)
    for y in range(1430, H, 4):
        t = (y - 1430) / float(H - 1430)
        bd.line((0, y, W, y), fill=(4, 6, 16, int(242 * (t ** 1.05))), width=6)
    c = Image.alpha_composite(c, bot_scrim)

    c = apply_top_scrim(c, height=580, max_alpha=150)

    c, _, t_bot = draw_bold_poster_title(
        c, anchor_x=W * 0.49, top_y=310, align="center",
        line1_parts=[("鼠标场外发挂", "white")],
        line2_parts=[("空投", "gold"), ("永夜刃！", "white")],
        line1_sz=104, line2_sz=136, tilt_deg=1.5, tag="9x16",
    )
    print(f"  [9x16] Title->Skull breathing gap = {skull_top - t_bot} px")

    out = OUT_DIR / "cover_9x16.png"
    c.convert("RGB").save(out, quality=96)
    print("Saved:", out, c.size)


if __name__ == "__main__":
    make_16x9()
    make_4x3()
    make_3x4()
    make_9x16()
    print("ALL 4 V11 SPLIT-SCREEN EP04 COVERS GENERATED!")
