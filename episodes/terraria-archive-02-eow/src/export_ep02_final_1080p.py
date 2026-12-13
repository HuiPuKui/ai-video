#!/usr/bin/env python3
"""
EP02 Broadcast-Grade 1080p / 30fps Final Master MP4 Exporter
Output: `episodes/terraria-archive-02-eow/video/EP02_TerrariaArchive02_EoW_16x9_1080p.mp4`

Upgrades over Fast Preview Exporter:
  - Native 1920x1080 / 30fps lossless PNG sequence (ZERO 540p upscaling, ZERO 15fps doubling!)
  - Exact 1,670-frame (55.67s) 0.000ms-drift sync with verified master audio (`EP02_preview_master_mix.wav`)
  - Authentic irregular textured VHS tracking noise tears + RGB chroma bleed (replaces flat uniform white bars!)
  - Subtle peripheral helmet-visor dust/grime vignette + crisp 1080p NotoSansSC-VF typography
  - Broadcast archival encoding: H.264 High@L4.2, `-preset slow`, `-crf 16`, Rec.709, 48kHz 256kbps AAC, `+faststart`
"""

import argparse
import json
import math
import os
import random
import shutil
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC_DIR = Path(__file__).resolve().parent
EP_DIR = SRC_DIR.parent
DEFAULT_FRAMES = str(EP_DIR / "renders" / "ep02_final_1080p_frames")
DEFAULT_AUDIO = str(EP_DIR / "audio" / "EP02_preview_master_mix.wav")
DEFAULT_OUT = str(EP_DIR / "video" / "EP02_TerrariaArchive02_EoW_16x9_1080p.mp4")
REF_BOSS_CARD = EP_DIR / "storyboard_refs" / "ref_04_s05_dave_yellow_boss_card.jpg"

FONT_NOTO_VF = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
FONT_CN_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_MONO = r"C:\Windows\Fonts\consolab.ttf"
_FONT_CACHE = {}

# Exact Master Timeline Constants (identical 0.000ms sync with verified EP02_preview_master_mix.wav!)
T_COLD_END = 1.80
T_COLD = 2.20

T_S01_BLAST = T_COLD + 4.86
T_S02_QUAKE0 = T_COLD + 9.65
T_S02_QUAKE1 = T_COLD + 11.45
T_S03_GLITCH = T_COLD + 13.65
T_S05_START = T_COLD + 26.53
T_S05_END = T_COLD + 27.93
T_S06_SPIT = T_COLD + 32.97
T_S06_WALL2 = T_COLD + 41.40
T_S06_SWALLOW = T_COLD + 46.53
T_S07_START = T_COLD + 47.93
T_S07_OUTRO = T_COLD + 49.40


def load_subtitles_from_config():
    cfg_json = EP_DIR / "audio" / "ep02_audio_config.json"
    if cfg_json.exists():
        with open(cfg_json, "r", encoding="utf-8") as f:
            cfg_v = json.load(f).get("voices", [])
        if cfg_v:
            return [
                (
                    max(T_COLD, float(it["start_sec"]) - 0.06),
                    float(it["start_sec"]) + float(it.get("sub_dur", 1.8)) / max(0.55, float(it.get("speed", 1.0))),
                    it.get("spk_code", "pov"),
                    it["text"],
                )
                for it in cfg_v
                if (not it.get("muted", False)) and it.get("show_sub", True) and it.get("text", "").strip()
            ]
    return [
        (T_COLD + 1.72, T_COLD + 3.25, "lz", "挖不动……上炮！"),
        (T_COLD + 8.70, T_COLD + 10.20, "lz", "等等……这啥？"),
        (T_COLD + 14.00, T_COLD + 16.20, "pov", "老周，别往前照！撤回来！"),
        (T_COLD + 19.40, T_COLD + 20.55, "pov", "别动！"),
        (T_COLD + 21.20, T_COLD + 22.65, "pov", "全是眼睛！"),
        (T_COLD + 27.95, T_COLD + 29.15, "pov", "跑！！"),
        (T_COLD + 33.42, T_COLD + 34.85, "pov", "老周！！"),
    ]


EP02_SUBTITLES = load_subtitles_from_config()


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_cn_font(size: float, weight: int = 800):
    key = ("cn", max(10, int(round(size))), weight)
    if key not in _FONT_CACHE:
        if os.path.exists(FONT_NOTO_VF):
            f = ImageFont.truetype(FONT_NOTO_VF, key[1])
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
            _FONT_CACHE[key] = f
        elif os.path.exists(FONT_CN_BOLD):
            _FONT_CACHE[key] = ImageFont.truetype(FONT_CN_BOLD, key[1])
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def load_mono_font(size: float):
    key = ("mono", max(10, int(round(size))))
    if key not in _FONT_CACHE:
        try:
            _FONT_CACHE[key] = ImageFont.truetype(FONT_MONO, key[1])
        except Exception:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def draw_glow_text(img, pos, text, font, rgb, glow_rgb=None, alpha=238, glow_radius=2):
    w, h = img.size
    if glow_rgb is None:
        glow_rgb = rgb
    x, y = int(round(pos[0])), int(round(pos[1]))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((x, y), text, font=font, fill=(*glow_rgb, int(alpha * 0.48)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=glow_radius))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, int(alpha * 0.90)))
    d.text((x, y), text, font=font, fill=(*rgb, alpha))
    return img


def draw_vhs_tracking_tears(draw, w, h, sc, rng, intensity=1.0, band_count=4):
    """Draw authentic irregular analog VHS tape-tracking noise tears with subtle RGB chroma bleed."""
    for _ in range(band_count):
        by = rng.randint(0, h - 1)
        band_h = rng.randint(max(2, int(4 * sc)), max(8, int(22 * sc * intensity)))
        # Subtle dark tape drop shadow under tear
        draw.rectangle([0, max(0, by - 2), w, min(h, by + band_h + 2)], fill=(8, 6, 12, int(42 * intensity)))
        # Irregular horizontal jitter streaks & speckled snow grains across tear band
        n_streaks = rng.randint(18, 42)
        for _ in range(n_streaks):
            sy = min(h - 1, max(0, by + rng.randint(0, max(1, band_h - 1))))
            sh = rng.randint(1, max(2, int(3 * sc)))
            sx0 = rng.randint(0, w - 1)
            sw = rng.randint(int(12 * sc), int(260 * sc))
            sx1 = min(w, sx0 + sw)
            lum = rng.randint(120, 250)
            alp = int(rng.randint(55, 168) * intensity)
            # Subtle VHS cyan/magenta chroma fringe
            pick = rng.random()
            if pick < 0.14:
                col = (min(255, lum), max(0, lum - 65), min(255, lum + 15), int(alp * 0.78))
            elif pick < 0.28:
                col = (max(0, lum - 65), min(255, lum + 10), min(255, lum + 20), int(alp * 0.78))
            else:
                col = (lum, lum, lum, alp)
            draw.rectangle([sx0, sy, sx1, min(h, sy + sh)], fill=col)


def build_static_hud_template(w, h, scanline_darkness=0.062):
    sc = w / 1920.0
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)

    # Fine CRT scanlines
    pitch = max(2, int(round(3 * sc)))
    alpha_sl = int(255 * scanline_darkness)
    for y in range(0, h, pitch):
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha_sl))

    # Subtle peripheral dusty helmet-visor smudge specks (outer corners only — keeps center 100% razor sharp!)
    rng_d = random.Random(19980715)
    dust = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(65):
        # Concentrate specks in outer 18% ring
        side = rng_d.randint(0, 3)
        if side == 0:
            dx, dy = rng_d.randint(0, w), rng_d.randint(0, int(h * 0.16))
        elif side == 1:
            dx, dy = rng_d.randint(0, w), rng_d.randint(int(h * 0.84), h)
        elif side == 2:
            dx, dy = rng_d.randint(0, int(w * 0.14)), rng_d.randint(0, h)
        else:
            dx, dy = rng_d.randint(int(w * 0.86), w), rng_d.randint(0, h)
        rx = rng_d.randint(int(6 * sc), int(38 * sc))
        ry = rng_d.randint(int(4 * sc), int(26 * sc))
        dd.ellipse([dx - rx, dy - ry, dx + rx, dy + ry], fill=(165, 172, 168, rng_d.randint(4, 11)))
    dust = dust.filter(ImageFilter.GaussianBlur(radius=max(3, int(round(12 * sc)))))
    base = Image.alpha_composite(base, dust)
    draw = ImageDraw.Draw(base)

    # Viewfinder corner brackets
    m = int(round(44 * sc))
    blen = int(round(34 * sc))
    bcol = (212, 232, 226, 130)
    bw = max(1, int(round(2 * sc)))
    draw.line([(m, m), (m + blen, m)], fill=bcol, width=bw)
    draw.line([(m, m), (m, m + blen)], fill=bcol, width=bw)
    draw.line([(w - m - blen, m), (w - m, m)], fill=bcol, width=bw)
    draw.line([(w - m, m), (w - m, m + blen)], fill=bcol, width=bw)
    draw.line([(m, h - m), (m + blen, h - m)], fill=bcol, width=bw)
    draw.line([(m, h - m - blen), (m, h - m)], fill=bcol, width=bw)
    draw.line([(w - m - blen, h - m), (w - m, h - m)], fill=bcol, width=bw)
    draw.line([(w - m, h - m - blen), (w - m, h - m)], fill=bcol, width=bw)

    cx, cy = w // 2, h // 2
    ccol = (205, 228, 222, 36)
    r1, r2 = int(round(5 * sc)), int(round(14 * sc))
    draw.line([(cx - r2, cy), (cx - r1, cy)], fill=ccol, width=1)
    draw.line([(cx + r1, cy), (cx + r2, cy)], fill=ccol, width=1)
    draw.line([(cx, cy - r2), (cx, cy - r1)], fill=ccol, width=1)
    draw.line([(cx, cy + r1), (cx, cy + r2)], fill=ccol, width=1)

    f_rec = load_mono_font(26 * sc)
    f_cam = load_cn_font(24 * sc, weight=700)
    f_sub = load_mono_font(18 * sc)

    base = draw_glow_text(base, (98 * sc, 63 * sc), "REC", f_rec, (245, 235, 235), glow_rgb=(255, 60, 60), glow_radius=max(1, int(round(4 * sc))))
    base = draw_glow_text(base, (166 * sc, 60 * sc), "MINECAM-07  |  07号矿区深井爆破组", f_cam, (232, 244, 240), glow_rgb=(130, 190, 180), glow_radius=max(1, int(round(2 * sc))))
    base = draw_glow_text(base, (70 * sc, 101 * sc), "LOW-LIGHT  F/1.4  22mm  1080P/30FPS  DEPTH -184M", f_sub, (172, 198, 192), glow_radius=1)
    base = draw_glow_text(base, (w - 455 * sc, h - 56 * sc), "ARCHIVE #02  //  TERRARIA-ANOMALY", f_sub, (156, 182, 178), glow_radius=1)
    return base


def build_cracked_lens_overlay(w, h):
    sc = w / 1920.0
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    cx, cy = int(w * 0.92), int(h * 0.09)
    rng_cr = random.Random(2026)
    r_pit = max(3, int(round(9 * sc)))
    draw.ellipse([cx - r_pit, cy - r_pit, cx + r_pit, cy + r_pit], fill=(225, 240, 248, 38), outline=(235, 248, 255, 72), width=1)
    for _ in range(9):
        ang = rng_cr.uniform(1.85, 3.65)
        r_len = rng_cr.uniform(0.06, 0.20) * w
        pts = [(cx, cy)]
        cur_a = ang
        for step_k in (0.24, 0.54, 0.80, 1.0):
            cur_a += rng_cr.uniform(-0.10, 0.10)
            pts.append((cx + int(math.cos(cur_a) * r_len * step_k), cy + int(math.sin(cur_a) * r_len * step_k)))
        draw.line([(px + 1, py + 1) for px, py in pts], fill=(10, 14, 16, 70), width=max(1, int(round(1.6 * sc))))
        draw.line(pts, fill=(230, 244, 255, 58), width=1)
    return ov


def prepare_boss_card_frames(w, h, n_frames, out_dir):
    """Pre-bake 1080p PNG frames of ref_04 comic Dave-the-Diver Boss Card with kinetic slam & shake."""
    if not REF_BOSS_CARD.exists():
        raise FileNotFoundError(f"Missing Boss Card reference: {REF_BOSS_CARD}")
    os.makedirs(out_dir, exist_ok=True)
    base_im = Image.open(REF_BOSS_CARD).convert("RGB")
    src_w, src_h = base_im.size
    rng_c = random.Random(505)
    paths = []
    for k in range(n_frames):
        if k < 3:
            zoom = 1.06 - 0.06 * (k / 3.0)
        else:
            zoom = 1.00 + 0.025 * ((k - 3) / max(1.0, n_frames - 3))
        amp = (14.0 * math.exp(-k * 0.48)) * (src_w / 1920.0)
        dx = int(round(rng_c.uniform(-amp, amp)))
        dy = int(round(rng_c.uniform(-amp, amp)))

        crop_w = min(src_w, int(round(src_w / zoom)))
        crop_h = min(src_h, int(round(src_h / zoom)))
        cx0 = max(0, min(src_w - crop_w, (src_w - crop_w) // 2 + dx))
        cy0 = max(0, min(src_h - crop_h, (src_h - crop_h) // 2 + dy))
        fr = base_im.crop((cx0, cy0, cx0 + crop_w, cy0 + crop_h)).resize((w, h), Image.Resampling.LANCZOS)
        fp = os.path.join(out_dir, f"card_{k:03d}.png")
        fr.save(fp, compress_level=1)
        paths.append(fp)
    return paths


def stamp_ep02_frame_hud(static_hud, cracked_ov, t_sec, total_dur):
    w, h = static_hud.size
    sc = w / 1920.0

    # --- S05 HAND-DRAWN DAVE-THE-DIVER COMIC BOSS CARD (ZERO BODYCAM HUD CLUTTER!) ---
    if T_S05_START <= t_sec < T_S05_END:
        frame = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(frame)
        dt_in = t_sec - T_S05_START
        dt_out = T_S05_END - t_sec
        if dt_in < 0.07 or dt_out < 0.08:
            rng_s = random.Random(int(t_sec * 10000) + 505)
            draw_vhs_tracking_tears(draw, w, h, sc, rng_s, intensity=1.05, band_count=5)
        return frame

    frame = static_hud.copy()
    draw = ImageDraw.Draw(frame)

    def fast_text(pos, txt, font, rgb, alpha=246):
        x, y = int(round(pos[0])), int(round(pos[1]))
        draw.text((x + 2, y + 2), txt, font=font, fill=(0, 0, 0, int(alpha * 0.90)))
        draw.text((x, y), txt, font=font, fill=(*rgb, alpha))

    def outline_text(pos, txt, font, rgb, alpha=252):
        x, y = int(round(pos[0])), int(round(pos[1]))
        sh_a = int(alpha * 0.92)
        draw.text((x + 2, y + 3), txt, font=font, fill=(4, 6, 8, sh_a), stroke_width=max(3, int(round(4 * sc))), stroke_fill=(4, 6, 8, sh_a))
        draw.text((x, y), txt, font=font, fill=(*rgb, alpha), stroke_width=max(2, int(round(2.5 * sc))), stroke_fill=(4, 6, 8, sh_a))

    # --- COLD OPEN (0.00..1.80s) & HIGH-SPEED VHS REWIND (1.80..2.20s) ---
    if t_sec < T_COLD:
        rng_co = random.Random(int(t_sec * 10000) + 101)
        is_rew = (t_sec >= T_COLD_END)
        # Authentic textured analog VHS tracking noise bands (ZERO flat solid white bars!)
        if is_rew:
            draw_vhs_tracking_tears(draw, w, h, sc, rng_co, intensity=1.15, band_count=6)
        else:
            draw_vhs_tracking_tears(draw, w, h, sc, rng_co, intensity=0.55, band_count=2)

        f_time = load_mono_font(27 * sc)
        f_sub = load_mono_font(18 * sc)
        if is_rew:
            u_rw = (t_sec - T_COLD_END) / max(0.01, (T_COLD - T_COLD_END))
            cur_s = 41.5 * (1.0 - u_rw)
            f_rew = load_mono_font(48 * sc)
            outline_text((74 * sc, h * 0.44), "<<  REW  x16", f_rew, (245, 252, 248), alpha=250)
            fast_text((w - 455 * sc, h - 94 * sc), f"1998-07-15  02:14:{cur_s:05.2f}", f_time, (245, 250, 248))
            fast_text((w - 265 * sc, 98 * sc), "LINK: REWINDING", f_sub, (245, 220, 120))
        else:
            cur_s = (22.4 + t_sec) if t_sec < 1.00 else (40.6 + t_sec)
            fast_text((w - 455 * sc, h - 94 * sc), f"1998-07-15  02:14:{cur_s:05.2f}", f_time, (245, 225, 225))
            fast_text((w - 265 * sc, 98 * sc), "LINK: CRITICAL", f_sub, (255, 84, 84))
            f_disc = load_cn_font(22 * sc, weight=600)
            fast_text((70 * sc, h - 86 * sc), "※ 基于《泰拉瑞亚》世界观虚构创作", f_disc, (212, 224, 222), alpha=208)
        return frame

    # Persistent subtle cracked corner glass after Worm #2 swallow impact
    if t_sec >= T_S06_SWALLOW + 0.35:
        frame = Image.alpha_composite(frame, cracked_ov)
        draw = ImageDraw.Draw(frame)

    # Blinking red REC dot
    if ((t_sec - T_COLD) % 1.0) < 0.55 and t_sec < total_dur - 0.14:
        draw.ellipse([int(70 * sc), int(68 * sc), int(88 * sc), int(86 * sc)], fill=(235, 38, 38, 244))

    # Dynamic signal & link status
    if t_sec >= T_S06_SWALLOW:
        sig_pct = 9 if int(t_sec * 7) % 3 == 0 else 14
        status = "DAMAGED"
    elif t_sec >= T_S06_WALL2:
        sig_pct = 24
        status = "CRITICAL"
    elif t_sec >= T_COLD + 19.5:
        sig_pct = 38 + (4 if int(t_sec * 5) % 2 == 0 else -4)
        status = "BIO-INTERF"
    elif abs(t_sec - T_S01_BLAST) < 0.6 or (T_S02_QUAKE0 <= t_sec <= T_S02_QUAKE1) or abs(t_sec - T_S03_GLITCH) < 0.35:
        sig_pct = 54
        status = "SHOCK-WARN"
    else:
        sig_pct = 91 - int(min(12, max(0.0, t_sec - T_COLD) * 0.4))
        status = "STABLE"

    bar_x0 = int(round(w - 265 * sc))
    bar_y0 = int(round(66 * sc))
    filled = max(0, min(5, round(sig_pct / 20.0)))
    bar_col = (110, 235, 165, 222) if sig_pct >= 70 else ((248, 188, 62, 232) if sig_pct >= 30 else (248, 56, 56, 242))
    for ib in range(5):
        bh = int(round((8 + ib * 4) * sc))
        bx = bar_x0 + int(round(ib * 11 * sc))
        by = bar_y0 + int(round(24 * sc)) - bh
        col = bar_col if ib < filled else (150, 170, 168, 65)
        draw.rectangle([bx, by, bx + max(2, int(round(7 * sc))), bar_y0 + int(round(24 * sc))], fill=col)

    f_sub = load_mono_font(18 * sc)
    f_time = load_mono_font(27 * sc)
    sig_rgb = (182, 236, 212) if sig_pct >= 70 else ((252, 202, 88) if sig_pct >= 30 else (255, 82, 82))
    fast_text((w - 196 * sc, 68 * sc), f"SIG {sig_pct:02d}%", f_sub, sig_rgb)
    fast_text((w - 265 * sc, 98 * sc), f"LINK: {status}", f_sub, sig_rgb)

    # Live ticking 1998-07-15 02:14:xx.xx timestamp
    story_t = max(0.0, t_sec - T_COLD)
    cur = 2 * 3600 + 14 * 60 + story_t
    hh = int(cur // 3600) % 24
    mm = int((cur % 3600) // 60)
    ss = cur % 60.0
    ts = f"1998-07-15  {hh:02d}:{mm:02d}:{ss:05.2f}"
    ts_y = (h - 196 * sc) if t_sec >= T_S07_OUTRO else (h - 94 * sc)
    fast_text((w - 455 * sc, ts_y), ts, f_time, (234, 246, 242))

    # Crisp 1080p Found-Footage Subtitles
    in_snow = (T_S06_SWALLOW - 0.04 <= t_sec <= T_S06_SWALLOW + 0.45)
    if not in_snow and t_sec < T_S07_OUTRO:
        for (st0, st1, spk, txt) in EP02_SUBTITLES:
            if st0 <= t_sec <= st1:
                f_txt = load_cn_font(44 * sc, weight=800)
                txt_w = draw.textlength(txt, font=f_txt)
                tx = (w - txt_w) * 0.5
                ty = h - 166 * sc
                txt_col = (255, 232, 186) if spk == "lz" else (246, 252, 250)
                outline_text((tx, ty), txt, f_txt, txt_col, alpha=252)
                break

    # S03 Terminal Electric Glitch tear + S06 Vile Spit impact interference
    if abs(t_sec - T_S03_GLITCH) < 0.14 or abs(t_sec - T_S06_SPIT) < 0.12:
        rng_g = random.Random(int(t_sec * 10000) + 333)
        draw_vhs_tracking_tears(draw, w, h, sc, rng_g, intensity=0.65, band_count=3)

    # S06 Swallow Impact (`T_S06_SWALLOW`): blinding flash -> 0.38s harsh VHS static snow!
    if T_S06_SWALLOW - 0.05 <= t_sec < T_S06_SWALLOW + 0.42:
        dt_s = t_sec - T_S06_SWALLOW
        rng_s = random.Random(int(t_sec * 10000) + 777)
        if dt_s < 0.06:
            draw.rectangle([0, 0, w, h], fill=(225, 255, 215, 195))
        else:
            fade_sn = 1.0 if dt_s < 0.30 else max(0.0, (0.42 - dt_s) / 0.12)
            draw.rectangle([0, 0, w, h], fill=(10, 12, 14, int(244 * fade_sn)))
            for _ in range(int(260 * sc + 160)):
                sy = rng_s.randint(0, h - 1)
                sh = rng_s.randint(1, max(2, int(5 * sc)))
                sx0 = rng_s.randint(0, w - 1)
                sw = rng_s.randint(int(14 * sc), int(320 * sc))
                lum = rng_s.randint(70, 255)
                draw.rectangle([sx0, sy, min(w, sx0 + sw), min(h, sy + sh)], fill=(lum, lum, lum, int(rng_s.randint(130, 235) * fade_sn)))
            f_err = load_mono_font(34 * sc)
            e1 = "ERR_0x7B // MINECAM-07 [IMPACT - SIGNAL DEGRADED]"
            fast_text(((w - draw.textlength(e1, font=f_err)) * 0.5, h * 0.46), e1, f_err, (255, 86, 86), alpha=int(248 * fade_sn))

    # Authentic damaged-contact irregular VHS tracking flickers in S07 (NO uniform white bars!)
    if t_sec >= T_S06_SWALLOW + 0.55 and t_sec < total_dur - 0.14:
        for tf_g in (T_COLD + 47.05, T_COLD + 47.45, T_COLD + 48.70, T_COLD + 50.00, T_COLD + 51.40, T_COLD + 52.75):
            if abs(t_sec - tf_g) < 0.07:
                rng_f = random.Random(int(t_sec * 10000) + 911)
                draw_vhs_tracking_tears(draw, w, h, sc, rng_f, intensity=0.82, band_count=3)

    # S07 Single-Line Purple Archive #02 Closing Card (ZERO `#03` teaser!) -> hard tape-stop black cut!
    if t_sec >= T_S07_OUTRO:
        if t_sec >= total_dur - 0.14:
            draw.rectangle([0, 0, w, h], fill=(2, 3, 4, 255))
        else:
            fade = min(1.0, (t_sec - T_S07_OUTRO) / 0.40)
            box_x0, box_y0 = int(round(48 * sc)), int(round(h - 154 * sc))
            box_x1, box_y1 = int(round(w - 48 * sc)), int(round(h - 36 * sc))
            bar_w = max(5, int(round(12 * sc)))
            draw.rectangle([box_x0, box_y0, box_x1, box_y1], fill=(12, 8, 22, int(224 * fade)))
            draw.rectangle([box_x0, box_y0, box_x1, box_y0 + max(1, int(round(2 * sc)))], fill=(168, 124, 255, int(160 * fade)))
            draw.rectangle([box_x0, box_y1 - max(1, int(round(2 * sc))), box_x1, box_y1], fill=(168, 124, 255, int(130 * fade)))
            draw.rectangle([box_x0, box_y0, box_x0 + bar_w, box_y1], fill=(184, 134, 255, int(252 * fade)))

            f_tag = load_cn_font(38 * sc, weight=800)
            f_line1 = load_cn_font(35 * sc, weight=700)
            tx0 = box_x0 + bar_w + 24 * sc
            l_tag = "【卷宗 #02 永久封井】"
            l_body = "07 号矿区紫黑岩层具生物感染性，正以每日 12 米速度向北林场扩散。"
            fast_text((tx0, box_y0 + 34 * sc), l_tag, f_tag, (212, 168, 255), alpha=int(252 * fade))
            tag_w = draw.textlength(l_tag, font=f_tag)
            fast_text((tx0 + tag_w + 6 * sc, box_y0 + 37 * sc), l_body, f_line1, (244, 248, 252), alpha=int(250 * fade))

    return frame


def main():
    parser = argparse.ArgumentParser(description="EP02 Broadcast-Grade 1080p/30fps Final Master MP4 Exporter")
    parser.add_argument("--input", default=DEFAULT_FRAMES)
    parser.add_argument("--audio", default=DEFAULT_AUDIO)
    parser.add_argument("--output", default=DEFAULT_OUT)
    parser.add_argument("--crf", type=int, default=16)
    parser.add_argument("--preset", default="slow")
    args = parser.parse_args()

    out_fps = 30
    ffmpeg_bin = find_ffmpeg()

    def fpath(idx):
        p = os.path.join(args.input, f"frame_{idx:04d}.png")
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Missing rendered 1080p frame: {p}")
        return p

    # Assemble exact 1,604-frame main story timeline (0.000ms drift vs verified 55.67s master audio!):
    #   S01: 0001..0165 + 1f tail hold (0165) -> 166f (matches preview 83*2=166f -> 0ms drift on S02..S07!)
    #   S02: 0166..0345 -> 180f
    #   S03: 0346..0495 -> 150f
    #   S04: 0496..0795 -> 300f
    #   S05: 42f animated 1080p ref_04 comic Boss Card -> 42f (indices 796..837)
    #   S06: 0838..1437 -> 600f
    #   S07: 1438..1602 + 1f tail hold (1602) -> 166f (total 1604 main + 66 cold/rewind = 1670f = 55.67s!)
    with Image.open(fpath(1)) as im0:
        w, h = im0.size

    card_dir = os.path.join(os.path.dirname(args.output), "_tmp_boss_card_1080p")
    card_frames = prepare_boss_card_frames(w, h, 42, card_dir)

    main_frames = (
        [fpath(i) for i in range(1, 166)] + [fpath(165)]
        + [fpath(i) for i in range(166, 346)]
        + [fpath(i) for i in range(346, 496)]
        + [fpath(i) for i in range(496, 796)]
        + card_frames
        + [fpath(i) for i in range(838, 1438)]
        + [fpath(i) for i in range(1438, 1603)] + [fpath(1602)]
    )
    assert len(main_frames) == 1604, f"Expected 1604 main frames, got {len(main_frames)}"

    # Build 1.80s Cold Open (30f S04 multi-eyes + 24f S06 right-wall smash) + 0.40s Rewind (12f reverse jump) = 66f!
    def safe_slice(start_sec, count):
        i0 = min(len(main_frames) - 1, max(0, int(round(start_sec * out_fps))))
        return [main_frames[min(len(main_frames) - 1, i0 + k)] for k in range(count)]

    co_frames = safe_slice(22.40, 30) + safe_slice(41.20, 24)
    n_rew = 12
    rew_indices = [int(round(41.0 * out_fps * (1.0 - (k + 1) / float(n_rew)))) for k in range(n_rew)]
    rew_frames = [main_frames[max(0, min(len(main_frames) - 1, idx))] for idx in rew_indices]

    exp_frames = co_frames + rew_frames + main_frames
    total_frames = len(exp_frames)
    total_dur = total_frames / float(out_fps)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    concat_path = os.path.join(os.path.dirname(args.output), "_tmp_ep02_final_concat.txt")
    frame_dur = 1.0 / out_fps
    with open(concat_path, "w", encoding="utf-8") as cf:
        for fp in exp_frames:
            safe = fp.replace("\\", "/").replace("'", "'\\''")
            cf.write(f"file '{safe}'\n")
            cf.write(f"duration {frame_dur:.6f}\n")
        last_safe = exp_frames[-1].replace("\\", "/").replace("'", "'\\''")
        cf.write(f"file '{last_safe}'\n")

    print(f"=== Encoding Broadcast-Grade EP02 1080p/30fps Master MP4 ({total_frames}f {w}x{h} @ {out_fps}fps = {total_dur:.2f}s, crf={args.crf}, preset={args.preset}) ===", flush=True)
    t0 = time.time()
    static_hud = build_static_hud_template(w, h, scanline_darkness=0.062)
    cracked_ov = build_cracked_lens_overlay(w, h)

    vf_base = (
        "lenscorrection=k1=-0.026:k2=0.005,"
        "eq=contrast=1.06:brightness=0.004:saturation=0.98:gamma=1.01,"
        "rgbashift=rh=1:bh=-1:rv=0:bv=0,"
        "noise=alls=6:allf=t+u,"
        "vignette=PI/4.1"
    )
    filter_complex = f"[0:v]{vf_base}[vbase];[vbase][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]"

    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", concat_path,
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{w}x{h}", "-r", str(out_fps), "-i", "-",
    ]
    has_audio = bool(args.audio and os.path.isfile(args.audio))
    if has_audio:
        cmd += ["-i", args.audio]

    cmd += ["-filter_complex", filter_complex, "-map", "[vout]"]
    if has_audio:
        cmd += ["-map", "2:a", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest"]

    cmd += [
        "-r", str(out_fps),
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.2",
        "-preset", str(args.preset), "-crf", str(args.crf),
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        args.output,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for idx in range(total_frames):
            t_sec = idx / float(out_fps)
            hud_img = stamp_ep02_frame_hud(static_hud, cracked_ov, t_sec, total_dur)
            proc.stdin.write(hud_img.tobytes())
            if (idx + 1) % 250 == 0 or idx + 1 == total_frames:
                print(f"  [ENCODE] {idx + 1}/{total_frames} frames piped ({time.time() - t0:.1f}s)...", flush=True)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg exited with code {ret}")
    finally:
        try:
            os.remove(concat_path)
        except OSError:
            pass
        shutil.rmtree(card_dir, ignore_errors=True)

    mb = os.path.getsize(args.output) / (1024 * 1024)
    print(f"=== [FINAL 1080P MASTER READY] {args.output} ({mb:.2f} MB in {time.time() - t0:.1f}s) ===", flush=True)


if __name__ == "__main__":
    main()
