"""
Terraria Analog Horror Archive #01 (V2.0) — Streaming Video Bodycam / CCTV Post-Processing Pipeline
Cross-platform (Windows 10/11 + macOS + Linux) — Python 3.11+ + Pillow + ffmpeg (PATH or imageio-ffmpeg).

Solves V1 static-grain bug via TRUE temporal per-frame VHS/tape grain in a single streaming ffmpeg pipeline:
  Pass 1 (Static HUD template): Pre-bakes corner brackets, scanlines, camera label & spec ONCE (0 extra cost!)
  Pass 2 (Streaming pipe): Renders ONLY the ticking timestamp, blinking red REC dot & signal bars per frame
                           and pipes RGBA directly into ffmpeg alongside Blender's PNG sequence:
                             - wide-angle barrel distortion (`lenscorrection`)
                             - night-vision surveillance color grade (`eq` + `colorbalance`)
                             - RGB chromatic aberration (`rgbashift`)
                             - TRUE temporal moving film/tape grain (`noise=alls=10:allf=t+u`)
                             - edge vignette + CRT scanlines + crisp HUD overlay -> H.264 MP4!

Usage:
  python apply_cctv_vhs_video.py --input shots/s02_preview_frames --output shots/S02_preview_720p.mp4 --fps 15 --src-step 2
  python apply_cctv_vhs_video.py --input shots/s02_final_frames   --output shots/S02_final_1080p30.mp4 --fps 30 --src-step 1
"""

import argparse
import glob
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)


def find_ffmpeg():
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def pick_font(candidates):
    for p in candidates:
        if p and os.path.exists(p):
            return p
    return None


WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
FONT_CN_BOLD = pick_font([
    os.path.join(WIN_FONTS, "msyhbd.ttc"),
    os.path.join(WIN_FONTS, "Dengb.ttf"),
    os.path.join(WIN_FONTS, "simhei.ttf"),
    "/System/Library/Fonts/STHeiti Medium.ttc",
])
FONT_MONO = pick_font([
    os.path.join(WIN_FONTS, "consola.ttf"),
    os.path.join(WIN_FONTS, "consolab.ttf"),
    "/System/Library/Fonts/Menlo.ttc",
])


def load_font(path, size):
    try:
        if path:
            return ImageFont.truetype(path, max(8, int(round(size))))
    except Exception:
        pass
    return ImageFont.load_default()


def draw_glow_text(base_rgba, pos, text, font, fill_rgb, glow_rgb=None, shadow=True, glow_radius=3):
    w, h = base_rgba.size
    x, y = int(round(pos[0])), int(round(pos[1]))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 210))
        sh = sh.filter(ImageFilter.GaussianBlur(radius=max(1, glow_radius - 1)))
        base_rgba = Image.alpha_composite(base_rgba, sh)
    if glow_rgb is not None:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(gl).text((x, y), text, font=font, fill=(*glow_rgb, 140))
        gl = gl.filter(ImageFilter.GaussianBlur(radius=glow_radius))
        base_rgba = Image.alpha_composite(base_rgba, gl)
    txt = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((x, y), text, font=font, fill=(*fill_rgb, 242))
    return Image.alpha_composite(base_rgba, txt)


def build_static_hud_template(w, h, cam_label, cam_spec, archive_tag, scanline_darkness=0.09):
    """Pre-bake CRT scanlines + corner brackets + crosshair + static camera labels ONCE."""
    sc = w / 1920.0
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)

    # 1. Subtle CRT scanlines baked cleanly into overlay (zero ffmpeg geq overhead!)
    pitch = max(2, int(round(3 * sc)))
    alpha_sl = int(255 * scanline_darkness)
    for y in range(0, h, pitch):
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha_sl))

    # 2. Outer corner brackets
    m = int(round(44 * sc))
    blen = int(round(34 * sc))
    bcol = (210, 232, 226, 125)
    bw = max(1, int(round(2 * sc)))
    draw.line([(m, m), (m + blen, m)], fill=bcol, width=bw)
    draw.line([(m, m), (m, m + blen)], fill=bcol, width=bw)
    draw.line([(w - m - blen, m), (w - m, m)], fill=bcol, width=bw)
    draw.line([(w - m, m), (w - m, m + blen)], fill=bcol, width=bw)
    draw.line([(m, h - m), (m + blen, h - m)], fill=bcol, width=bw)
    draw.line([(m, h - m - blen), (m, h - m)], fill=bcol, width=bw)
    draw.line([(w - m - blen, h - m), (w - m, h - m)], fill=bcol, width=bw)
    draw.line([(w - m, h - m - blen), (w - m, h - m)], fill=bcol, width=bw)

    # 3. Micro center crosshair
    cx, cy = w // 2, h // 2
    ccol = (200, 225, 220, 42)
    r1, r2 = int(round(5 * sc)), int(round(14 * sc))
    draw.line([(cx - r2, cy), (cx - r1, cy)], fill=ccol, width=1)
    draw.line([(cx + r1, cy), (cx + r2, cy)], fill=ccol, width=1)
    draw.line([(cx, cy - r2), (cx, cy - r1)], fill=ccol, width=1)
    draw.line([(cx, cy + r1), (cx, cy + r2)], fill=ccol, width=1)

    f_rec = load_font(FONT_MONO, 26 * sc)
    f_cam = load_font(FONT_CN_BOLD, 25 * sc)
    f_sub = load_font(FONT_MONO, 18 * sc)

    base = draw_glow_text(base, (98 * sc, 63 * sc), "REC", f_rec, (245, 235, 235), glow_rgb=(255, 60, 60), glow_radius=max(1, int(round(4 * sc))))
    base = draw_glow_text(base, (166 * sc, 61 * sc), cam_label, f_cam, (228, 242, 238), glow_rgb=(130, 190, 180), glow_radius=max(1, int(round(2 * sc))))
    base = draw_glow_text(base, (70 * sc, 101 * sc), cam_spec, f_sub, (168, 194, 188), glow_radius=1)
    base = draw_glow_text(base, (w - 455 * sc, h - 56 * sc), archive_tag, f_sub, (150, 176, 172), glow_radius=1)
    return base


SUBTITLE_PRESETS = {
    "act1": [
        (0.42,  5.25, "同伴",   "那个不说话的新住客，大晚上在半空钉着百十米木板干嘛呢？"),
        (5.80, 10.22, "同伴",   "哎你看，今晚月亮怎么这么低……上面红的是云吗？"),
        (12.80, 14.40, "巡护员", "等等，别照了！"),
        (23.45, 24.72, "同伴",   "关门！"),
    ],
}


def stamp_dynamic_hud(static_hud, t_sec, start_sec=19 * 3600 + 31 * 60 + 2.0, date_str="1998-07-14",
                      sig_pct=93, status="STABLE", s03_alert_start=None, lang="zh",
                      rf_glitch_start=None, rf_cut_text="BODYCAM-02 [SIGNAL LOST] // SWITCHING -> CAM-04",
                      s07_smash_at=None, s08_outro_at=None, total_dur=10.0,
                      subtitles=None, rewind_banner="", rewind_dur=3.4):
    """Fast per-frame stamp of blinking REC dot, live ticking timestamp, subtitles, rewind banner & RF/smash overlays."""
    w, h = static_hud.size
    sc = w / 1920.0
    frame = static_hud.copy()
    draw = ImageDraw.Draw(frame)

    # Blinking red REC dot (0.55s on, 0.45s off)
    if (t_sec % 1.0) < 0.55:
        draw.ellipse([int(70 * sc), int(68 * sc), int(88 * sc), int(86 * sc)], fill=(235, 38, 38, 242))

    # Signal bars top-right
    bar_x0 = int(round(w - 255 * sc))
    bar_y0 = int(round(66 * sc))
    n_bars = 5
    filled = max(0, min(n_bars, round(sig_pct / 20.0)))
    bar_col = (110, 235, 165, 220) if sig_pct >= 70 else ((245, 185, 65, 230) if sig_pct >= 25 else (245, 58, 58, 240))
    for ib in range(n_bars):
        bh = int(round((8 + ib * 4) * sc))
        bx = bar_x0 + int(round(ib * 11 * sc))
        by = bar_y0 + int(round(24 * sc)) - bh
        col = bar_col if ib < filled else (150, 170, 168, 65)
        draw.rectangle([bx, by, bx + max(2, int(round(7 * sc))), bar_y0 + int(round(24 * sc))], fill=col)

    f_sub = load_font(FONT_MONO, 18 * sc)
    f_time = load_font(FONT_MONO, 27 * sc)
    sig_rgb = (180, 235, 210) if sig_pct >= 70 else ((250, 200, 90) if sig_pct >= 25 else (255, 82, 82))

    def fast_text(pos, txt, font, rgb, alpha=242):
        x, y = int(round(pos[0])), int(round(pos[1]))
        draw.text((x + 2, y + 2), txt, font=font, fill=(0, 0, 0, int(alpha * 0.88)))
        draw.text((x, y), txt, font=font, fill=(*rgb, alpha))

    fast_text((w - 190 * sc, 68 * sc), f"SIG {sig_pct:02d}%", f_sub, sig_rgb)
    fast_text((w - 255 * sc, 98 * sc), f"LINK: {status}", f_sub, sig_rgb)

    cur = start_sec + t_sec
    hh = int(cur // 3600) % 24
    mm = int((cur % 3600) // 60)
    ss = cur % 60.0
    ts = f"{date_str}  {hh:02d}:{mm:02d}:{ss:05.2f}"
    # Lift timestamp cleanly above the enlarged mobile-readable S08 purple archive card when active!
    ts_y = (h - 298 * sc) if (s08_outro_at is not None and t_sec >= s08_outro_at) else (h - 94 * sc)
    fast_text((w - 455 * sc, ts_y), ts, f_time, (232, 244, 240))

    # Multi-cam Rewind Indicator Banner (top-center, clears 4s timeline continuity on CAM-04 entry!)
    if rewind_banner and t_sec <= rewind_dur:
        fade_r = 1.0 if t_sec <= rewind_dur - 0.45 else max(0.0, (rewind_dur - t_sec) / 0.45)
        blink_r = 0.85 + 0.15 * (1.0 if (t_sec * 4.0) % 1.0 < 0.65 else 0.0)
        al_r = int(245 * fade_r * blink_r)
        f_rw = load_font(FONT_CN_BOLD, 28 * sc)
        rw_w = draw.textlength(rewind_banner, font=f_rw)
        px, py = 24 * sc, 10 * sc
        bx0 = int(round((w - rw_w) * 0.5 - px))
        by0 = int(round(138 * sc))
        bx1 = int(round((w + rw_w) * 0.5 + px))
        by1 = int(round(by0 + 34 * sc + 2 * py))
        draw.rectangle([bx0, by0, bx1, by1], fill=(12, 10, 6, int(198 * fade_r)))
        draw.rectangle([bx0, by0, bx0 + max(3, int(round(6 * sc))), by1], fill=(248, 178, 52, al_r))
        draw.rectangle([bx0, by0, bx1, by0 + 1], fill=(248, 178, 52, int(130 * fade_r)))
        draw.rectangle([bx0, by1 - 1, bx1, by1], fill=(248, 178, 52, int(130 * fade_r)))
        fast_text((bx0 + px, by0 + py - 2 * sc), rewind_banner, f_rw, (252, 208, 108), alpha=al_r)

    # Analog Documentary Hard Subtitles (Bilibili mobile safe area, zero overlap with HUD/terminal/outro!)
    in_rf_snow = (rf_glitch_start is not None and t_sec >= rf_glitch_start)
    in_s08_card = (s08_outro_at is not None and t_sec >= s08_outro_at)
    if subtitles and not in_rf_snow and not in_s08_card:
        for (st0, st1, spk, txt) in subtitles:
            if st0 <= t_sec <= st1:
                f_spk = load_font(FONT_CN_BOLD, 34 * sc)
                f_txt = load_font(FONT_CN_BOLD, 38 * sc)
                spk_str = f"[{spk}] " if spk else ""
                spk_w = draw.textlength(spk_str, font=f_spk) if spk_str else 0.0
                txt_w = draw.textlength(txt, font=f_txt)
                tot_w = spk_w + txt_w
                pad_x, pad_y = 26 * sc, 12 * sc
                by1 = int(round(h - 116 * sc))
                by0 = int(round(by1 - (46 * sc + 2 * pad_y)))
                bx0 = int(round((w - tot_w) * 0.5 - pad_x))
                bx1 = int(round((w + tot_w) * 0.5 + pad_x))
                draw.rectangle([bx0, by0, bx1, by1], fill=(5, 9, 11, 188))
                draw.rectangle([bx0, by0, bx1, by0 + 1], fill=(185, 218, 212, 72))
                draw.rectangle([bx0, by1 - 1, bx1, by1], fill=(185, 218, 212, 72))
                tx_start = bx0 + pad_x
                ty_text = by0 + pad_y
                if spk_str:
                    spk_col = (255, 198, 118) if "巡护" in spk else (152, 224, 240)
                    fast_text((tx_start, ty_text + 2 * sc), spk_str, f_spk, spk_col, alpha=244)
                fast_text((tx_start + spk_w, ty_text), txt, f_txt, (244, 248, 246), alpha=250)
                break

    # Timed S03 Terraria Official Green Terminal Warning Box (bottom-left!)
    if s03_alert_start is not None and t_sec >= s03_alert_start:
        dt_a = t_sec - s03_alert_start
        flash_on = True
        if dt_a < 0.36:
            flash_on = (dt_a < 0.12) or (0.20 <= dt_a)
        if flash_on:
            box_x0, box_y0 = int(round(64 * sc)), int(round(h - 166 * sc))
            box_x1, box_y1 = int(round(1090 * sc)), int(round(h - 62 * sc))
            draw.rectangle([box_x0, box_y0, box_x1, box_y1], fill=(5, 14, 9, 155))
            draw.rectangle([box_x0, box_y0, box_x0 + max(3, int(round(6 * sc))), box_y1], fill=(82, 255, 118, 235))

            f_alert = load_font(FONT_CN_BOLD, 28 * sc)
            f_arg = load_font(FONT_MONO, 16 * sc)
            rem_s = max(0, int(math.ceil(19 * 3600 + 31 * 60 + 21.0 - cur)))
            if lang == "zh":
                line1 = "[19:30:00] 你感到有个邪恶的东西在看着你……"
            else:
                line1 = "[19:30:00] You feel an evil presence watching you..."
            line2 = f"SITE-04 // RESIDENT: 03(+01_EAST_RUINS) | HEART_CRYSTAL: 05 | ARMOR: 11 | T-00:{rem_s:02d}"

            fast_text((box_x0 + 20 * sc, box_y0 + 18 * sc), line1, f_alert, (82, 255, 118))
            fast_text((box_x0 + 22 * sc, box_y0 + 64 * sc), line2, f_arg, (168, 194, 182), alpha=215)

    # Authentic Electromagnetic RF VHS Tear & Static Snow Cutoff (S05 / S07 / S01!)
    if rf_glitch_start is not None and t_sec >= rf_glitch_start:
        g_u = min(1.0, (t_sec - rf_glitch_start) / 0.68)
        rng_g = random.Random(int(t_sec * 10000) + 987)
        if g_u >= 0.84:
            # Final hard RF snow blackout + TOP-LAYER high-contrast signal lost banner (ZERO snow occlusion!)
            draw.rectangle([0, 0, w, h], fill=(12, 14, 15, 248))
            for _ in range(int(180 * sc + 160)):
                sy = rng_g.randint(0, h - 1)
                sh = rng_g.randint(1, max(2, int(6 * sc)))
                sx0 = rng_g.randint(0, w - 1)
                sw = rng_g.randint(int(20 * sc), int(380 * sc))
                lum = rng_g.randint(70, 245)
                draw.rectangle([sx0, sy, min(w, sx0 + sw), min(h, sy + sh)], fill=(lum, lum, lum, rng_g.randint(140, 235)))
            # Solid dark charcoal banner backing on TOP of snow so text reads instantaneously on mobile!
            b_y0, b_y1 = int(round(h * 0.39)), int(round(h * 0.61))
            draw.rectangle([0, b_y0, w, b_y1], fill=(8, 10, 12, 236))
            draw.rectangle([0, b_y0, w, b_y0 + max(2, int(round(4 * sc)))], fill=(238, 62, 62, 245))
            draw.rectangle([0, b_y1 - max(2, int(round(4 * sc))), w, b_y1], fill=(238, 62, 62, 245))
            f_cut_m = load_font(FONT_MONO, 28 * sc)
            f_cut_zh = load_font(FONT_CN_BOLD, 44 * sc)
            w_m = draw.textlength(rf_cut_text, font=f_cut_m)
            zh_line = "信号中断  //  正在回溯切入监控 CAM-04"
            w_zh = draw.textlength(zh_line, font=f_cut_zh)
            fast_text(((w - w_m) * 0.5, b_y0 + 36 * sc), rf_cut_text, f_cut_m, (255, 92, 92), alpha=250)
            fast_text(((w - w_zh) * 0.5, b_y0 + 96 * sc), zh_line, f_cut_zh, (246, 248, 250), alpha=252)
        else:
            # Escalating horizontal VHS sync tear bands & electromagnetic snow bursts!
            n_bands = int(5 + 32 * (g_u ** 1.4))
            for _ in range(n_bands):
                by = rng_g.randint(0, h - 1)
                bh = rng_g.randint(max(2, int(3 * sc)), max(4, int((16 + 38 * g_u) * sc)))
                alpha_b = int((95 + 145 * g_u) * rng_g.uniform(0.6, 1.0))
                if rng_g.random() < 0.28:
                    # Chroma tear streak (cyan / magenta VHS head-switch artifact)
                    col_b = (40, 230, 220, alpha_b) if rng_g.random() < 0.5 else (235, 55, 145, alpha_b)
                    draw.rectangle([0, by, w, min(h, by + max(2, bh // 3))], fill=col_b)
                else:
                    # Dense horizontal snow burst segments
                    draw.rectangle([0, by, w, min(h, by + bh)], fill=(18, 22, 22, int(alpha_b * 0.65)))
                    for _ in range(18):
                        sx = rng_g.randint(0, w - 1)
                        sw = rng_g.randint(int(8 * sc), int(120 * sc))
                        lum = rng_g.randint(140, 255)
                        draw.rectangle([sx, by, min(w, sx + sw), min(h, by + max(1, bh // 2))], fill=(lum, lum, lum, alpha_b))

    # S07 Post-Smash Sequence: IR Whiteout + Cracked Lens Spiderweb -> Static Snow -> Red Archive Flash -> Dynamic-Clock Blackout!
    if s07_smash_at is not None and t_sec >= s07_smash_at - 0.12:
        dt_s = t_sec - s07_smash_at
        rng_s = random.Random(int(t_sec * 10000) + 777)
        if -0.12 <= dt_s < 0.04:
            # Split-second blinding IR overexposure whiteout + sharp bright glass-refraction lens fracture!
            al_w = int(175 * min(1.0, (dt_s + 0.12) / 0.10))
            draw.rectangle([0, 0, w, h], fill=(228, 248, 240, al_w))
            if dt_s >= -0.07:
                cx_cr, cy_cr = int(w * 0.53), int(h * 0.46)
                rng_cr = random.Random(4207)
                # Crushed white impact glass core
                draw.ellipse([cx_cr - int(18 * sc), cy_cr - int(18 * sc), cx_cr + int(18 * sc), cy_cr + int(18 * sc)], fill=(255, 255, 255, 225))
                # Jagged refractive radial fractures (bright specular white edges + subtle dark refraction shadow!)
                for _ in range(18):
                    ang = rng_cr.uniform(0.0, math.tau)
                    r_len = rng_cr.uniform(0.28, 0.78) * w
                    pts = [(cx_cr, cy_cr)]
                    cur_a = ang
                    for step_k in (0.18, 0.42, 0.70, 1.0):
                        cur_a += rng_cr.uniform(-0.09, 0.09)
                        pts.append((cx_cr + int(math.cos(cur_a) * r_len * step_k), cy_cr + int(math.sin(cur_a) * r_len * step_k)))
                    draw.line([(px + 1, py + 1) for px, py in pts], fill=(22, 32, 30, 115), width=max(1, int(round(2 * sc))))
                    draw.line(pts, fill=(248, 255, 252, 235), width=max(1, int(round(2 * sc))))
                # Irregular broken concentric shards (arcs, not neat octagons!)
                for ring_r in (int(58 * sc), int(125 * sc)):
                    for _ in range(5):
                        a0 = rng_cr.uniform(0.0, math.tau)
                        a1 = a0 + rng_cr.uniform(0.35, 0.95)
                        p_a = (cx_cr + int(math.cos(a0) * ring_r), cy_cr + int(math.sin(a0) * ring_r))
                        p_m = (cx_cr + int(math.cos((a0 + a1) * 0.5) * ring_r * rng_cr.uniform(0.88, 1.12)),
                               cy_cr + int(math.sin((a0 + a1) * 0.5) * ring_r * rng_cr.uniform(0.88, 1.12)))
                        p_b = (cx_cr + int(math.cos(a1) * ring_r), cy_cr + int(math.sin(a1) * ring_r))
                        draw.line([p_a, p_m, p_b], fill=(242, 255, 250, 210), width=max(1, int(round(1.5 * sc))))
        elif 0.04 <= dt_s < 0.45:
            # Violent high-contrast analog snow destruction!
            draw.rectangle([0, 0, w, h], fill=(14, 16, 16, 252))
            for _ in range(int(240 * sc + 180)):
                sy = rng_s.randint(0, h - 1)
                sh = rng_s.randint(1, max(2, int(7 * sc)))
                sx0 = rng_s.randint(0, w - 1)
                sw = rng_s.randint(int(18 * sc), int(420 * sc))
                lum = rng_s.randint(70, 255)
                draw.rectangle([sx0, sy, min(w, sx0 + sw), min(h, sy + sh)], fill=(lum, lum, lum, rng_s.randint(150, 245)))
        elif 0.45 <= dt_s < 0.88:
            # 0.43s CHILLING RED ARCHIVE REVIEW FLASH FRAME (EP01_SCRIPT_AND_STORYBOARD.md exact wording!)
            draw.rectangle([0, 0, w, h], fill=(18, 4, 5, 255))
            for _ in range(36):
                sy = rng_s.randint(0, h - 1)
                draw.line([(0, sy), (w, sy)], fill=(95, 16, 18, 120), width=max(1, int(2 * sc)))
            f_hdr = load_font(FONT_MONO, 24 * sc)
            f_red = load_font(FONT_CN_BOLD, 46 * sc)
            f_sub2 = load_font(FONT_MONO, 20 * sc)
            fast_text((w * 0.11, h * 0.33), "ARCHIVE REVIEW // ANOMALY FILE #01  [EYEBALL-ENTITY]", f_hdr, (215, 62, 62), alpha=240)
            if lang == "zh":
                fast_text((w * 0.11, h * 0.43), "【行为研判：剥离视觉体 #01】", f_red, (255, 76, 76), alpha=250)
                fast_text((w * 0.11, h * 0.54), "它不是月亮，它在等月亮醒来。", f_red, (255, 205, 205), alpha=250)
            else:
                fast_text((w * 0.11, h * 0.43), "[ASSESSMENT: DETACHED OCULAR ENTITY #01]", f_red, (255, 76, 76), alpha=250)
                fast_text((w * 0.11, h * 0.54), "IT IS NOT THE MOON. IT IS WAITING FOR THE MOON TO WAKE.", f_sub2, (255, 195, 195), alpha=250)
        else:
            # Pitch-black dead silence NO SIGNAL hold with DYNAMIC exact disconnect timestamp (NEVER hardcoded wrong!)
            draw.rectangle([0, 0, w, h], fill=(3, 4, 5, 255))
            disc_cur = start_sec + s07_smash_at
            d_hh = int(disc_cur // 3600) % 24
            d_mm = int((disc_cur % 3600) // 60)
            d_ss = int(disc_cur % 60)
            disc_str = f"{d_hh:02d}:{d_mm:02d}:{d_ss:02d}"
            f_err = load_font(FONT_MONO, 36 * sc)
            f_err_zh = load_font(FONT_CN_BOLD, 34 * sc)
            f_err2 = load_font(FONT_MONO, 24 * sc)
            e1 = "ERR_0x4F // CAM-04 [NO SIGNAL]"
            e2 = f"[光学探头物理断连  //  {disc_str}]"
            e3 = f"OPTICAL MOUNT DISCONNECTED  {disc_str}"
            fast_text(((w - draw.textlength(e1, font=f_err)) * 0.5, h * 0.40), e1, f_err, (240, 68, 68), alpha=248)
            fast_text(((w - draw.textlength(e2, font=f_err_zh)) * 0.5, h * 0.49), e2, f_err_zh, (226, 234, 234), alpha=240)
            fast_text(((w - draw.textlength(e3, font=f_err2)) * 0.5, h * 0.57), e3, f_err2, (150, 168, 168), alpha=215)

    # S08 Mobile-First Enlarged Purple Archive Closing Card (crystal-clear on 6" Bilibili phone screens, sits cleanly below hero loot!)
    if s08_outro_at is not None and t_sec >= s08_outro_at:
        if t_sec >= total_dur - 0.12:
            # Crisp analog tape stop hard cut to black on final frames!
            draw.rectangle([0, 0, w, h], fill=(2, 3, 4, 255))
        else:
            fade = min(1.0, (t_sec - s08_outro_at) / 0.45)
            box_x0, box_y0 = int(round(48 * sc)), int(round(h - 256 * sc))
            box_x1, box_y1 = int(round(w - 48 * sc)), int(round(h - 32 * sc))
            bar_w = max(5, int(round(12 * sc)))
            draw.rectangle([box_x0, box_y0, box_x1, box_y1], fill=(12, 8, 22, int(222 * fade)))
            draw.rectangle([box_x0, box_y0, box_x1, box_y0 + max(1, int(round(2 * sc)))], fill=(168, 124, 255, int(155 * fade)))
            draw.rectangle([box_x0, box_y1 - max(1, int(round(2 * sc))), box_x1, box_y1], fill=(168, 124, 255, int(125 * fade)))
            draw.rectangle([box_x0, box_y0, box_x0 + bar_w, box_y1], fill=(182, 134, 255, int(252 * fade)))

            f_tag = load_font(FONT_CN_BOLD, 48 * sc)
            f_line1 = load_font(FONT_CN_BOLD, 46 * sc)
            f_line2 = load_font(FONT_CN_BOLD, 39 * sc)
            tx0 = box_x0 + bar_w + 26 * sc
            if lang == "zh":
                l_tag = "【卷宗 #01 归档】"
                l_body = "异常视觉体未在日出撤离，04:12 遭未知个体击杀。"
                l2 = ">> 异常卷宗 #02：受损磁带修复中 // 待解密"
                fast_text((tx0, box_y0 + 30 * sc), l_tag, f_tag, (208, 168, 255), alpha=int(252 * fade))
                tag_w = draw.textlength(l_tag, font=f_tag)
                fast_text((tx0 + tag_w + 6 * sc, box_y0 + 32 * sc), l_body, f_line1, (244, 248, 252), alpha=int(250 * fade))
                fast_text((tx0 + 6 * sc, box_y0 + 124 * sc), l2, f_line2, (198, 166, 255), alpha=int(246 * fade))
            else:
                l1 = "[ARCHIVE #01 CLOSED] OCULAR ENTITY NEUTRALIZED AT 04:12."
                l2 = ">> PENDING #02: WESTERN CORRUPTION CHASM // MINE 09 METALLIC TREMOR"
                fast_text((tx0, box_y0 + 36 * sc), l1, load_font(FONT_MONO, 40 * sc), (242, 246, 252), alpha=int(250 * fade))
                fast_text((tx0, box_y0 + 124 * sc), l2, load_font(FONT_MONO, 32 * sc), (196, 162, 255), alpha=int(242 * fade))

    return frame


def main():
    parser = argparse.ArgumentParser(description="Streaming Bodycam/CCTV video encoder (Terraria Archive #01)")
    parser.add_argument("--input", required=True, help="Directory of rendered PNG frames (frame_XXXX.png)")
    parser.add_argument("--output", required=True, help="Output MP4 file path")
    parser.add_argument("--fps", type=int, default=30, help="Input sequence FPS (15 for step=2, 30 for step=1)")
    parser.add_argument("--out-fps", type=int, default=0, help="Output video FPS (defaults to --fps; set 30 with --fps 15 for authentic 15fps CCTV in 30fps container!)")
    parser.add_argument("--src-fps", type=int, default=30, help="Original animation timeline FPS (always 30)")
    parser.add_argument("--audio-bitrate", default="192k", help="AAC audio bitrate (e.g. 192k preview, 256k final)")
    parser.add_argument("--start-time", default="19:31:02.00", help="HUD start wall-clock HH:MM:SS.ff")
    parser.add_argument("--date", default="1998-07-14", help="HUD date string YYYY-MM-DD")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="HUD language")
    parser.add_argument("--mode", choices=["bodycam", "cctv", "bodycam05"], default="bodycam")
    parser.add_argument("--audio", default="", help="Optional WAV/MP3 audio file to mux into output MP4")
    parser.add_argument("--s03-alert-at", type=float, default=-1.0, help="Timestamp (sec) to flash S03 Terraria green terminal warning")
    parser.add_argument("--rf-glitch-start", type=float, default=-1.0, help="Timestamp (sec) to start escalating RF static tear & signal cutoff")
    parser.add_argument("--rf-cut-text", default="BODYCAM-02 [SIGNAL LOST] // SWITCHING -> CAM-04", help="Banner text on final RF static cutoff")
    parser.add_argument("--s07-smash-at", type=float, default=-1.0, help="Timestamp (sec) for S07 camera smash snow -> red archive flash -> blackout")
    parser.add_argument("--s08-outro-at", type=float, default=-1.0, help="Timestamp (sec) to fade in restrained S08 archive closing caption")
    parser.add_argument("--sub-preset", default="", help="Optional built-in subtitle preset (e.g. 'act1')")
    parser.add_argument("--rewind-banner", default="", help="Optional top-center multi-cam rewind indicator text")
    parser.add_argument("--rewind-dur", type=float, default=3.4, help="Duration (sec) to display rewind banner")
    parser.add_argument("--hold-end-sec", type=float, default=0.0, help="Extra seconds to hold last frame alive with VHS grain & ticking HUD (zero 3D rerender!)")
    parser.add_argument("--crf", type=int, default=18, help="H.264 CRF quality (16-20)")
    args = parser.parse_args()

    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found! Install via `pip install imageio-ffmpeg`.")

    in_dir = args.input if os.path.isabs(args.input) else os.path.join(EP_DIR, args.input)
    out_mp4 = args.output if os.path.isabs(args.output) else os.path.join(EP_DIR, args.output)
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)

    frames = sorted(glob.glob(os.path.join(in_dir, "frame_*.png")))
    if not frames:
        raise FileNotFoundError(f"No frame_*.png found in {in_dir}")

    # Inspect resolution from first frame
    with Image.open(frames[0]) as im0:
        w, h = im0.size

    # Parse start wall-clock seconds
    parts = args.start_time.split(":")
    start_sec = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

    # Extract true frame numbers so step=2 preview timestamps match exact real-time duration!
    frame_nums = []
    for fp in frames:
        m = re.search(r"frame_(\d+)\.png$", os.path.basename(fp))
        frame_nums.append(int(m.group(1)) if m else len(frame_nums) + 1)

    # Optional zero-rerender tail hold (keeps live VHS grain, ticking clock & archive card alive!)
    out_fps = args.out_fps if args.out_fps > 0 else args.fps
    step_src = max(1, int(round(args.src_fps / float(args.fps))))
    n_hold = int(round(max(0.0, args.hold_end_sec) * args.fps))
    if n_hold > 0:
        last_fp = frames[-1]
        last_fn = frame_nums[-1]
        for ih in range(1, n_hold + 1):
            frames.append(last_fp)
            frame_nums.append(last_fn + ih * step_src)

    # Support authentic 15fps CCTV footage wrapped cleanly inside a 30fps release stream (2x frame repeat + 30fps HUD/grain!)
    rep = max(1, int(round(out_fps / float(args.fps))))
    if rep > 1:
        exp_frames = []
        exp_fnums = []
        for fp, fn in zip(frames, frame_nums):
            for rk in range(rep):
                exp_frames.append(fp)
                exp_fnums.append(fn + rk * (args.src_fps / float(out_fps)))
        frames = exp_frames
        frame_nums = exp_fnums
    total_dur = len(frames) / float(out_fps)
    subtitles = SUBTITLE_PRESETS.get(args.sub_preset, None)

    if args.lang == "zh":
        if args.mode == "bodycam05":
            cam_label = "BODYCAM-05  |  北林场 04 号晨间勘查"
        elif args.mode == "bodycam":
            cam_label = "BODYCAM-02  |  北林场 04 号夜间巡护"
        else:
            cam_label = "CAM-04  |  北林场 04 号瞭望哨所"
        archive_tag = "ARCHIVE #01  //  TERRARIA-ANOMALY"
    else:
        if args.mode == "bodycam05":
            cam_label = "BODYCAM-05  |  MORNING RECON SECTOR-04"
        elif args.mode == "bodycam":
            cam_label = "BODYCAM-02  |  NORTH FOREST SECTOR-04"
        else:
            cam_label = "CAM-04  |  WATCHTOWER SECTOR-04"
        archive_tag = "ARCHIVE #01  //  TERRARIA-ANOMALY"

    if args.mode == "bodycam05":
        cam_spec = f"OVERCAST-DAWN  F/2.0  24mm  {h}P/{args.src_fps}FPS  AUTO-WB"
    elif args.mode == "bodycam":
        cam_spec = f"LOW-LIGHT  F/1.4  22mm  {h}P/{args.src_fps}FPS  AUTO-GAIN"
    else:
        cam_spec = f"IR-NIGHT  F/1.4  24mm  {h}P/15FPS  AUTO-GAIN"

    print(f"[VIDEO] Encoding {len(frames)} frames ({w}x{h} @ {out_fps}fps) -> {out_mp4}")
    t0 = time.time()
    static_hud = build_static_hud_template(
        w, h, cam_label, cam_spec, archive_tag,
        scanline_darkness=0.060 if args.mode == "bodycam05" else 0.085,
    )

    # Write concat list file for exact ordered PNG sequence (handles arbitrary step=1 or step=2 seamlessly!)
    concat_path = os.path.join(os.path.dirname(out_mp4), "_tmp_concat_list.txt")
    frame_dur = 1.0 / out_fps
    with open(concat_path, "w", encoding="utf-8") as cf:
        for fp in frames:
            safe = fp.replace("\\", "/").replace("'", "'\\''")
            cf.write(f"file '{safe}'\n")
            cf.write(f"duration {frame_dur:.6f}\n")
        # Repeat last file per ffmpeg concat demuxer spec
        last_safe = frames[-1].replace("\\", "/").replace("'", "'\\''")
        cf.write(f"file '{last_safe}'\n")

    # Single streaming filtergraph:
    #   [0:v] optical distortion + cool surveillance grade + chromatic aberration + TEMPORAL grain + vignette -> [base]
    #   [base][1:v] overlay live RGBA HUD -> [out]
    if args.mode == "bodycam05":
        # Cold overcast Pacific Northwest dawn VHS grade: crisp desaturated cool-slate palette, lighter grain!
        vf_base = (
            "lenscorrection=k1=-0.028:k2=0.005,"
            "eq=contrast=1.05:brightness=0.00:saturation=0.76:gamma=1.02,"
            "colorbalance=rs=-0.030:gs=0.006:bs=0.024:rm=-0.020:gm=0.004:bm=0.018,"
            "rgbashift=rh=1:bh=-1:rv=0:bv=0,"
            "noise=alls=6:allf=t+u,"
            "vignette=PI/4.2"
        )
    else:
        vf_base = (
            "lenscorrection=k1=-0.036:k2=0.006,"
            "eq=contrast=1.06:brightness=0.01:saturation=0.96:gamma=1.04,"
            "colorbalance=rs=-0.015:gs=0.007:bs=0.016:rm=-0.004:gm=0.004:bm=0.010,"
            "rgbashift=rh=2:bh=-2:rv=0:bv=0,"
            "noise=alls=10:allf=t+u,"
            "vignette=PI/3.8"
        )
    filter_complex = f"[0:v]{vf_base}[vbase];[vbase][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]"

    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", concat_path,
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{w}x{h}", "-r", str(out_fps), "-i", "-",
    ]
    audio_path = ""
    if args.audio:
        audio_path = args.audio if os.path.isabs(args.audio) else os.path.join(EP_DIR, args.audio)
        if os.path.exists(audio_path):
            cmd += ["-i", audio_path]
        else:
            print(f"[WARN] Audio not found, encoding silent: {audio_path}")
            audio_path = ""

    cmd += [
        "-filter_complex", filter_complex,
        "-map", "[vout]",
    ]
    if audio_path:
        cmd += ["-map", "2:a", "-c:a", "aac", "-b:a", args.audio_bitrate, "-shortest"]

    cmd += [
        "-r", str(out_fps),
        "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        out_mp4,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        s03_t = args.s03_alert_at if args.s03_alert_at >= 0.0 else None
        rf_t = args.rf_glitch_start if args.rf_glitch_start >= 0.0 else None
        s07_t = args.s07_smash_at if args.s07_smash_at >= 0.0 else None
        s08_t = args.s08_outro_at if args.s08_outro_at >= 0.0 else None
        for idx, fnum in enumerate(frame_nums):
            t_sec = (fnum - 1) / float(args.src_fps)
            # Subtle organic signal dip, or severe crash if RF glitch / S07 smash active!
            if s07_t is not None and t_sec >= s07_t - 0.8:
                sig = 0 if t_sec >= s07_t else max(8, int(round(52 * (1.0 - (t_sec - (s07_t - 0.8)) / 0.8))))
                status = "NO SIGNAL" if t_sec >= s07_t else "SURGE WARN"
            elif rf_t is not None and t_sec >= rf_t:
                g_u = min(1.0, (t_sec - rf_t) / 0.68)
                sig = max(0, int(round(78 * (1.0 - g_u) ** 1.5)))
                status = "NO SIGNAL" if g_u >= 0.84 else "RF INTERFERENCE"
            else:
                sig = int(round(94 - 9.0 * min(1.0, max(0.0, (t_sec - 6.0) / 7.5)) + (1 if (idx % 17 == 0) else 0)))
                status = "WARN" if (s03_t is not None and t_sec >= s03_t) else "STABLE"
            hud_img = stamp_dynamic_hud(
                static_hud, t_sec, start_sec=start_sec, date_str=args.date, sig_pct=sig, status=status,
                s03_alert_start=s03_t, lang=args.lang,
                rf_glitch_start=rf_t, rf_cut_text=args.rf_cut_text,
                s07_smash_at=s07_t, s08_outro_at=s08_t, total_dur=total_dur,
                subtitles=subtitles, rewind_banner=args.rewind_banner, rewind_dur=args.rewind_dur,
            )
            proc.stdin.write(hud_img.tobytes())
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg exited with code {ret}")
    finally:
        try:
            os.remove(concat_path)
        except OSError:
            pass

    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"[MP4 OK] {out_mp4} ({size_mb:.2f} MB, {time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
