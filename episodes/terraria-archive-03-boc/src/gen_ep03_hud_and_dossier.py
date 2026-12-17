#!/usr/bin/env python3
"""
Generate EP03 crisp 1920x1080 UI assets via Pillow:
  1. `assets/textures/ep03_ui/ep03_s05_dossier_ending_card.png`
     - Clean vertically-centered compact final dossier card (NO bottom vote box!)
  2. `assets/textures/ep03_ui/rec_hud_30fps/rec_0001.png .. rec_1500.png`
     - 1998 Bodycam / Helmet-Cam REC HUD overlay (blinking red ● REC, ticking 01:42:xx)
     - 100% BLANK during S01 yellow boss freeze card (F108..F156) -> ZERO double-HUD overlap!
     - Bottom-right subtle fiction disclaimer (never overlaps left handheld scanner!)
     - Cinematic high-contrast Chinese hard subtitles for all 6 voice lines + First-3s Hook
       (`[!] 猩红之心摧毁计数：3 / 3` + `“人没了……第三颗碎了！”`)
     - Safe-area razor-sharp S05 crimson breach alert (`地表猩红化：0% → 1%（正在蔓延）`)
       positioned cleanly below top-right REC HUD (ZERO edge clipping or overlap!)
"""

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
UI_DIR = EP_DIR / "assets" / "textures" / "ep03_ui"
REC_DIR = UI_DIR / "rec_hud"
REC30_DIR = UI_DIR / "rec_hud_30fps"

UI_DIR.mkdir(parents=True, exist_ok=True)
REC_DIR.mkdir(parents=True, exist_ok=True)
REC30_DIR.mkdir(parents=True, exist_ok=True)


def load_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


CN_BOLD = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
]
CN_REG = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]
MONO_BOLD = [
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\lucon.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
]


def build_centered_dossier_card():
    W, H = 1920, 1080
    img = Image.new("RGBA", (W, H), (4, 3, 4, 255))
    draw = ImageDraw.Draw(img)

    f_tag = load_font(MONO_BOLD, 24)
    f_title = load_font(CN_BOLD, 48)
    f_sub = load_font(CN_REG, 26)

    tag_txt = "ARCHIVE #03 // SECTOR-0516 // STATUS: CONTAINMENT BREACH"
    title_txt = "【卷宗 #03 封存】封控失效 · 异常组织带出地表"
    sub_txt = "确认双生态猩红蔓延 ｜ 地表矿井入口已触发最高级封控警报"

    def draw_centered(y, txt, font, fill):
        bb = draw.textbbox((0, 0), txt, font=font)
        tw = bb[2] - bb[0]
        draw.text(((W - tw) / 2, y), txt, font=font, fill=fill)

    draw_centered(432, tag_txt, f_tag, (228, 72, 42, 255))
    draw_centered(492, title_txt, f_title, (238, 240, 242, 255))
    draw_centered(572, sub_txt, f_sub, (226, 178, 122, 255))
    draw.rectangle([500, 632, W - 500, 635], fill=(165, 38, 24, 230))

    out_p = UI_DIR / "ep03_s05_dossier_ending_card.png"
    img.save(out_p)
    print(f"[SAVED CENTERED DOSSIER] {out_p}")


# Exact master frame ranges for subtitles (synced to EP03_master_all_shots.blend F1..1473)
# Master offsets: S01=-41, S02=+160, S03=+535, S04=+671, S05=+1023
SUBTITLES = [
    # (start_frame, end_frame, speaker, line)
    (3,    58,  "老陈",   "老赵！老赵！！"),
    (59,  104,  "记录员", "人没了……第三颗红心碎了！"),
    (188, 248,  "老陈",   "退！退进电梯！！"),
    (388, 444,  "老陈",   "关门！趴下！！"),
    (600, 660,  "老陈",   "拉闸！快拉闸！！"),
    (711, 752,  "记录员", "哪边是真的？！"),
    (861, 928,  "老陈",   "打着火的！打那个！！"),
]

# S01 Yellow Boss Freeze Card master range -> keep REC HUD 100% transparent (zero double-HUD overlap!)
YELLOW_CARD_RANGE = (107, 156)
# First-3s hook counter tag range
HEART_HOOK_RANGE = (38, 105)
# S05 safe-area "1% 猩红" breach alert range (ends right before F1387 black dossier card)
CRIMSON_ALERT_RANGE = (1302, 1386)


def draw_subtitle(draw, W, H, speaker, text, f_spk, f_sub):
    full = f"{speaker}：{text}"
    bb = draw.textbbox((0, 0), full, font=f_sub)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    pad_x, pad_y = 28, 12
    # Safely positioned at Y=916 (well above mobile bottom progress bar & Douyin UI!)
    y_center = 928
    x0 = (W - tw) / 2 - pad_x
    y0 = y_center - th / 2 - pad_y
    x1 = (W + tw) / 2 + pad_x
    y1 = y_center + th / 2 + pad_y
    draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(6, 6, 8, 175))
    # Draw speaker in warm amber-gold and dialogue in crisp white with dark stroke
    spk_str = f"{speaker}："
    bb_s = draw.textbbox((0, 0), spk_str, font=f_sub)
    sw = bb_s[2] - bb_s[0]
    tx = (W - tw) / 2
    ty = y_center - th / 2 - 2
    draw.text((tx, ty), spk_str, font=f_sub, fill=(255, 204, 78, 255), stroke_width=3, stroke_fill=(0, 0, 0, 240))
    draw.text((tx + sw, ty), text, font=f_sub, fill=(250, 252, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0, 240))


def build_rec_hud_30fps(total_frames=1480):
    W, H = 1920, 1080
    f_rec = load_font(MONO_BOLD, 36)
    f_meta = load_font(CN_BOLD, 28)
    f_mono = load_font(MONO_BOLD, 28)
    f_disc = load_font(CN_REG, 20)
    f_sub = load_font(CN_BOLD, 40)
    f_hook = load_font(CN_BOLD, 26)
    f_al_t = load_font(CN_BOLD, 20)
    f_al_b = load_font(CN_BOLD, 34)

    # Pre-render 1 transparent blank PNG for yellow card & post-dossier frames
    blank_p = REC_DIR / "rec_blank.png"
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank_p)

    # Cache rendered frames by state key so we only draw ~80 unique PNGs and hardlink all 1480 frames in <1s!
    cache = {}

    for fr in range(1, total_frames + 1):
        dst_p = REC30_DIR / f"rec_{fr:04d}.png"
        if dst_p.exists():
            dst_p.unlink()

        # Blank during S01 yellow card OR after F1386 (black dossier card)
        if (YELLOW_CARD_RANGE[0] <= fr <= YELLOW_CARD_RANGE[1]) or fr > 1386:
            try:
                os.link(blank_p, dst_p)
            except OSError:
                import shutil
                shutil.copy2(blank_p, dst_p)
            continue

        sec = (fr - 1) // 30
        sub_hit = None
        for s0, s1, spk, txt in SUBTITLES:
            if s0 <= fr <= s1:
                sub_hit = (spk, txt)
                break
        hook_on = (HEART_HOOK_RANGE[0] <= fr <= HEART_HOOK_RANGE[1])
        alert_on = (CRIMSON_ALERT_RANGE[0] <= fr <= CRIMSON_ALERT_RANGE[1])
        alert_blink = ((fr // 10) % 2 == 0) if alert_on else False

        key = (sec, sub_hit, hook_on, alert_on, alert_blink)
        if key not in cache:
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Camcorder corner brackets
            bc = (230, 236, 240, 130)
            m, L, th = 46, 54, 3
            draw.rectangle([m, m, m + L, m + th], fill=bc)
            draw.rectangle([m, m, m + th, m + L], fill=bc)
            draw.rectangle([W - m - L, m, W - m, m + th], fill=bc)
            draw.rectangle([W - m - th, m, W - m, m + L], fill=bc)
            draw.rectangle([m, H - m - th, m + L, H - m], fill=bc)
            draw.rectangle([m, H - m - L, m + th, H - m], fill=bc)
            draw.rectangle([W - m - L, H - m - th, W - m, H - m], fill=bc)
            draw.rectangle([W - m - th, H - m - L, W - m, H - m], fill=bc)

            # Top-Left & Top-Right pill backings
            draw.rounded_rectangle([68, 56, 615, 152], radius=8, fill=(8, 10, 12, 125))
            draw.rounded_rectangle([W - 520, 56, W - 68, 138], radius=8, fill=(8, 10, 12, 125))

            # Blinking red REC dot + ticking 01:42:XX
            blink_on = (sec % 2 == 0)
            dot_col = (242, 36, 28, 255) if blink_on else (120, 20, 18, 140)
            draw.ellipse([86, 72, 110, 96], fill=dot_col)
            draw.text((124, 65), f"REC  01:42:{sec:02d}", font=f_rec, fill=(245, 248, 250, 240))
            draw.text((86, 112), "CONTAIN-03 // 异常封控组", font=f_meta, fill=(224, 232, 236, 220))

            # Top-Right metadata
            draw.text((W - 498, 66), "SECTOR-0516 // 1998-07-16", font=f_mono, fill=(226, 232, 236, 230))
            draw.text((W - 498, 102), "HELMET-CAM #03  [RAW-VHS]", font=f_mono, fill=(170, 212, 185, 200))

            # First-3s hook: Crimson Heart counter pill cleanly below Top-Left REC box
            if hook_on:
                draw.rounded_rectangle([68, 166, 488, 214], radius=6, fill=(120, 14, 18, 215), outline=(255, 86, 74, 240), width=2)
                draw.text((86, 174), "[!] 猩红之心摧毁计数：3 / 3", font=f_hook, fill=(255, 228, 198, 255))

            # S05 Safe-Area "1% 猩红" Breach Alert cleanly BELOW Top-Right REC box (ZERO crop, ZERO overlap!)
            if alert_on:
                bg_a = (46, 6, 8, 228) if alert_blink else (30, 5, 7, 210)
                bd_a = (255, 68, 52, 255) if alert_blink else (210, 46, 38, 230)
                draw.rounded_rectangle([W - 650, 154, W - 68, 258], radius=8, fill=bg_a, outline=bd_a, width=3)
                draw.text((W - 628, 166), "[!] BIO-CONTAINMENT BREACH // 封控失效", font=f_al_t, fill=(255, 118, 96, 255))
                draw.text((W - 628, 202), "地表猩红化：0% → 1%（正在蔓延）", font=f_al_b, fill=(255, 232, 175, 255))

            # Bottom-Right subtle fiction disclaimer (moved away from left handheld scanner!)
            draw.text((W - 448, H - 72), "※ 基于《泰拉瑞亚》世界观虚构创作", font=f_disc, fill=(215, 220, 224, 150))

            # Cinematic hard subtitle
            if sub_hit:
                draw_subtitle(draw, W, H, sub_hit[0], sub_hit[1], f_meta, f_sub)

            cache_p = REC_DIR / f"rec_state_{len(cache):03d}.png"
            img.save(cache_p)
            cache[key] = cache_p

        try:
            os.link(cache[key], dst_p)
        except OSError:
            import shutil
            shutil.copy2(cache[key], dst_p)

    print(f"[SAVED REC HUD + SUBTITLES] {total_frames} frames ({len(cache)} unique states) -> {REC30_DIR}")


if __name__ == "__main__":
    build_centered_dossier_card()
    build_rec_hud_30fps(1480)
