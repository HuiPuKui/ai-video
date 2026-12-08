"""
Reusable CCTV / VHS Analog Horror Post-Processing Pipeline (Terraria Archives Series)
Uses Python 3.11 + Pillow (PIL) + ffmpeg.

Takes raw 1920x1080 Cycles PNGs and applies:
  1. Authentic outdoor night-vision CCTV color grading (lifted shadows, cool surveillance cast, subtle bloom)
  2. Wide-angle lens distortion + edge vignette + CRT scanlines + RGB chromatic aberration + analog tape grain
  3. Crisp Chinese + English forestry watchtower surveillance HUD (CAM-04, REC dot, timestamp, signal meter)
  4. Authentic Terraria color-coded terminal anomaly logs (green spawn omen / purple awakening / red signal lost)
  5. Optional heavy VHS horizontal tear / static snow glitches for high-energy lunge frames
"""

import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops, ImageEnhance

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
RAW_DIR = os.path.join(EP_DIR, "poc", "raw")
OUT_DIR = os.path.join(EP_DIR, "poc", "final")
os.makedirs(OUT_DIR, exist_ok=True)

FONT_CN_BOLD = "/System/Library/Fonts/STHeiti Medium.ttc"
FONT_CN_LIGHT = "/System/Library/Fonts/STHeiti Light.ttc"
FONT_MONO = "/System/Library/Fonts/Menlo.ttc"


def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def apply_ffmpeg_analog_base(in_path, tmp_path, mode="normal"):
    """
    Use ffmpeg for ultra-fast, authentic optical/analog effects:
      - subtle wide-angle security cam barrel distortion
      - surveillance cool-greenish lifted-black color grade
      - horizontal RGB chromatic aberration
      - analog tape luminance/chroma noise
    """
    if mode == "normal":
        vf = (
            "lenscorrection=k1=-0.045:k2=0.008,"
            "eq=contrast=1.08:brightness=0.015:saturation=0.72:gamma=1.06,"
            "colorbalance=rs=-0.05:gs=0.02:bs=0.03:rm=-0.03:gm=0.015:bm=0.02,"
            "rgbashift=rh=2:bh=-2:rv=0:bv=0,"
            "noise=alls=14:allf=t+u,"
            "vignette=PI/3.6"
        )
    elif mode == "interference":
        vf = (
            "lenscorrection=k1=-0.05:k2=0.008,"
            "eq=contrast=1.12:brightness=0.01:saturation=0.76:gamma=1.04,"
            "colorbalance=rs=-0.04:gs=0.02:bs=0.03:rm=-0.02:gm=0.01:bm=0.025,"
            "rgbashift=rh=4:bh=-4:rv=1:bv=-1,"
            "noise=alls=20:allf=t+u,"
            "vignette=PI/3.4"
        )
    else:  # "lunge_glitch"
        vf = (
            "lenscorrection=k1=-0.06:k2=0.01,"
            "eq=contrast=1.20:brightness=0.025:saturation=0.78:gamma=1.02,"
            "colorbalance=rs=0.025:gs=-0.01:bs=0.01:rm=0.015:gm=-0.01:bm=0.01,"
            "rgbashift=rh=5:bh=-5:rv=1:bv=-1,"
            "noise=alls=30:allf=t+u,"
            "vignette=PI/3.1"
        )

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", in_path, "-vf", vf, tmp_path]
    subprocess.run(cmd, check=True)


def add_crt_scanlines(img, darkness=0.14, pitch=3):
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    alpha = int(255 * darkness)
    for y in range(0, h, pitch):
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(img.convert("RGBA"), overlay)


def add_vhs_glitch_tears(img, seed=101, intensity=1.0):
    """Authentic analog VHS tape-tracking tears + soft organic salt-and-pepper static snow (NO artificial vector lines)."""
    rng = random.Random(seed)
    w, h = img.size
    out = img.copy()

    # 1. Subtle authentic horizontal sync-slip bands
    n_bands = int(7 * intensity)
    for _ in range(n_bands):
        y0 = rng.randint(30, h - 90)
        bh = rng.randint(5, int(30 * intensity))
        shift = rng.choice([-1, 1]) * rng.randint(int(6 * intensity), int(38 * intensity))
        strip = out.crop((0, y0, w, min(h, y0 + bh)))
        shifted = ImageChops.offset(strip, shift, 0)
        out.paste(shifted, (0, y0))

    # 2. Authentic speckled grainy VHS dropout snow streaks (soft dotted tape dropouts, NOT crisp solid vector bars!)
    snow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(snow)
    n_dropouts = int(28 * intensity)
    for _ in range(n_dropouts):
        y = rng.randint(0, h - 2)
        x0 = rng.randint(0, w - 80)
        ln = rng.randint(25, int(220 * intensity))
        # Broken grainy speckling along scanline
        x = x0
        while x < min(w - 2, x0 + ln):
            seg = rng.randint(2, 9)
            if rng.random() < 0.72:
                lum = rng.randint(175, 245) if rng.random() < 0.75 else rng.randint(15, 45)
                alpha = rng.randint(35, int(135 * min(1.2, intensity)))
                draw.rectangle([x, y, min(w, x + seg), y + 1], fill=(lum, lum + 5 if lum < 245 else 245, lum, alpha))
            x += seg + rng.randint(1, 5)

    # Slight horizontal motion blur on tape snow so it blends organically into analog CRT phosphor
    snow = snow.filter(ImageFilter.GaussianBlur(radius=0.7))
    out = Image.alpha_composite(out.convert("RGBA"), snow)

    # 3. Bottom VHS head-switching jitter bar (authentic magnetic tape bottom artifact!)
    bar_h = rng.randint(10, 15)
    bar_strip = out.crop((0, h - bar_h, w, h))
    out.paste(ImageChops.offset(bar_strip, rng.randint(14, 34), 0), (0, h - bar_h))
    return out


def draw_glow_text(base_rgba, pos, text, font, fill_rgb, glow_rgb=None, shadow=True, glow_radius=3):
    """Crisp CCTV phosphor-bloom text with dark legibility shadow."""
    w, h = base_rgba.size
    x, y = pos
    if shadow:
        sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh_layer)
        sd.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 210))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=2))
        base_rgba = Image.alpha_composite(base_rgba, sh_layer)

    if glow_rgb is not None:
        gl_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl_layer)
        gd.text((x, y), text, font=font, fill=(*glow_rgb, 145))
        gl_layer = gl_layer.filter(ImageFilter.GaussianBlur(radius=glow_radius))
        base_rgba = Image.alpha_composite(base_rgba, gl_layer)

    txt_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_layer)
    td.text((x, y), text, font=font, fill=(*fill_rgb, 242))
    return Image.alpha_composite(base_rgba, txt_layer)


def draw_cctv_hud(
    img_rgba,
    timestamp,
    cam_label="CAM-04  |  北林场 04 号瞭望哨所",
    signal_pct=92,
    signal_status="NORMAL",
    alert_lines=None,
    rec_on=True,
    glitch_hud=False,
):
    w, h = img_rgba.size
    hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(hud)

    # Subtle outer corner framing brackets
    m = 44
    blen = 34
    bcol = (210, 232, 226, 125)
    bw = 2
    # Top-left
    draw.line([(m, m), (m + blen, m)], fill=bcol, width=bw)
    draw.line([(m, m), (m, m + blen)], fill=bcol, width=bw)
    # Top-right
    draw.line([(w - m - blen, m), (w - m, m)], fill=bcol, width=bw)
    draw.line([(w - m, m), (w - m, m + blen)], fill=bcol, width=bw)
    # Bottom-left
    draw.line([(m, h - m), (m + blen, h - m)], fill=bcol, width=bw)
    draw.line([(m, h - m - blen), (m, h - m)], fill=bcol, width=bw)
    # Bottom-right
    draw.line([(w - m - blen, h - m), (w - m, h - m)], fill=bcol, width=bw)
    draw.line([(w - m, h - m - blen), (w - m, h - m)], fill=bcol, width=bw)

    # Center micro crosshair (very subtle)
    cx, cy = w // 2, h // 2
    ccol = (200, 225, 220, 48)
    draw.line([(cx - 14, cy), (cx - 5, cy)], fill=ccol, width=1)
    draw.line([(cx + 5, cy), (cx + 14, cy)], fill=ccol, width=1)
    draw.line([(cx, cy - 14), (cx, cy - 5)], fill=ccol, width=1)
    draw.line([(cx, cy + 5), (cx, cy + 14)], fill=ccol, width=1)

    # Blinking red REC indicator dot top-left
    if rec_on:
        draw.ellipse([70, 68, 88, 86], fill=(235, 38, 38, 240))

    # Signal bars top-right
    bar_x0 = w - 255
    bar_y0 = 66
    n_bars = 5
    filled = max(0, min(n_bars, round(signal_pct / 20.0)))
    bar_col_active = (110, 235, 165, 220) if signal_pct >= 70 else (
        (245, 185, 65, 230) if signal_pct >= 25 else (245, 58, 58, 240)
    )
    for ib in range(n_bars):
        bh = 8 + ib * 4
        bx = bar_x0 + ib * 11
        by = bar_y0 + (24 - bh)
        col = bar_col_active if ib < filled else (150, 170, 168, 65)
        draw.rectangle([bx, by, bx + 7, bar_y0 + 24], fill=col)

    out = Image.alpha_composite(img_rgba, hud)

    # Fonts
    f_rec = load_font(FONT_MONO, 24)
    f_cam = load_font(FONT_CN_BOLD, 24)
    f_sub = load_font(FONT_MONO, 17)
    f_time = load_font(FONT_MONO, 26)
    f_alert = load_font(FONT_CN_BOLD, 27)
    f_alert_sm = load_font(FONT_CN_LIGHT, 21)

    # Top-left HUD text
    out = draw_glow_text(out, (98, 64), "REC", f_rec, (245, 235, 235), glow_rgb=(255, 60, 60), glow_radius=4)
    out = draw_glow_text(out, (162, 64), cam_label, f_cam, (226, 240, 236), glow_rgb=(130, 190, 180), glow_radius=2)
    out = draw_glow_text(out, (70, 99), "IR-NIGHT  F/1.4  24mm  1080P/24FPS  AUTO-GAIN", f_sub, (168, 194, 188))

    # Top-right signal text
    sig_rgb = (180, 235, 210) if signal_pct >= 70 else ((250, 200, 90) if signal_pct >= 25 else (255, 82, 82))
    out = draw_glow_text(out, (w - 190, 68), f"SIG {signal_pct:02d}%", f_sub, sig_rgb, glow_rgb=sig_rgb, glow_radius=2)
    out = draw_glow_text(out, (w - 255, 98), f"LINK: {signal_status}", f_sub, sig_rgb)

    # Bottom-right Timestamp
    out = draw_glow_text(out, (w - 432, h - 92), timestamp, f_time, (232, 244, 240), glow_rgb=(135, 195, 185), glow_radius=2)
    out = draw_glow_text(out, (w - 432, h - 58), "ARCHIVE #01  //  TERRARIA-ANOMALY", f_sub, (150, 176, 172))

    # Bottom-left Terminal Anomaly Log (Terraria iconic color-coded status messages!)
    if alert_lines:
        # Subtle dark translucent backing strip for high mobile/Bilibili readability
        box_h = 34 + len(alert_lines) * 38
        box_y0 = h - 62 - box_h
        panel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pd = ImageDraw.Draw(panel)
        pd.rectangle([64, box_y0, 1080, h - 62], fill=(6, 12, 11, 125))
        pd.rectangle([64, box_y0, 69, h - 62], fill=(*alert_lines[-1][1], 220))
        out = Image.alpha_composite(out, panel)

        y_cur = box_y0 + 16
        for text, rgb, is_primary in alert_lines:
            fn = f_alert if is_primary else f_alert_sm
            out = draw_glow_text(out, (84, y_cur), text, fn, rgb, glow_rgb=rgb, glow_radius=4 if is_primary else 2)
            y_cur += 38 if is_primary else 32

    if glitch_hud:
        # Slight horizontal jitter tear on HUD too during signal-loss impact!
        out = add_vhs_glitch_tears(out, seed=909, intensity=0.55)

    return out


def process_shot(raw_name, out_name, mode, timestamp, signal_pct, signal_status, alert_lines, glitch_level=0.0):
    raw_path = os.path.join(RAW_DIR, raw_name)
    tmp_path = os.path.join(OUT_DIR, f"_tmp_{out_name}")
    out_path = os.path.join(OUT_DIR, out_name)

    if not os.path.exists(raw_path):
        print(f"[SKIP] Missing raw render: {raw_path}")
        return

    apply_ffmpeg_analog_base(raw_path, tmp_path, mode=mode)
    img = Image.open(tmp_path).convert("RGBA")

    # Add subtle analog phosphor soft bloom on highlights
    bright = ImageEnhance.Contrast(img.convert("RGB")).enhance(1.35).filter(ImageFilter.GaussianBlur(radius=6))
    img_rgb = ImageChops.screen(img.convert("RGB"), ImageEnhance.Brightness(bright).enhance(0.18))
    img = img_rgb.convert("RGBA")

    if glitch_level > 0.0:
        img = add_vhs_glitch_tears(img, seed=404 + int(glitch_level * 100), intensity=glitch_level)

    img = add_crt_scanlines(img, darkness=0.13 if glitch_level < 0.8 else 0.19, pitch=3)
    img = draw_cctv_hud(
        img,
        timestamp=timestamp,
        signal_pct=signal_pct,
        signal_status=signal_status,
        alert_lines=alert_lines,
        rec_on=True,
        glitch_hud=(glitch_level >= 0.8),
    )

    img.convert("RGB").save(out_path, quality=95)
    try:
        os.remove(tmp_path)
    except OSError:
        pass
    print(f"[CCTV OK] {out_path}")


def main():
    # Shot 1: 00:13:42 — Eerie stillness + Terraria green spawn omen
    process_shot(
        raw_name="shot01_warning_raw.png",
        out_name="poc_01_warning_cctv.png",
        mode="normal",
        timestamp="2026-03-14  00:13:42.19",
        signal_pct=92,
        signal_status="STABLE",
        alert_lines=[
            ("[00:13:39] SYS: 哨所红外感应器异常触发 — 林区风速骤降至 0 m/s", (175, 205, 198), False),
            ("[00:13:42] WARN: 你感到有一个邪恶的存在在注视着你……", (82, 255, 118), True),
        ],
        glitch_level=0.0,
    )

    # Shot 2: 00:14:06 — Colossal Phase 1 Eye looming over clearing + Servants + Terraria purple awakening text!
    process_shot(
        raw_name="shot02_looming_raw.png",
        out_name="poc_02_looming_cctv.png",
        mode="interference",
        timestamp="2026-03-14  00:14:06.84",
        signal_pct=41,
        signal_status="INTERFERENCE",
        alert_lines=[
            ("[00:14:05] RADAR: 林线上空探测到超大型未知生命体 (距离 31m)", (248, 204, 92), False),
            ("[00:14:06] ALERT: 克苏鲁之眼已苏醒！", (198, 132, 255), True),
        ],
        glitch_level=0.35,
    )

    # Shot 3: 00:14:21 — Phase 2 fanged maw lunging into IR lens + heavy VHS tear + signal lost!
    process_shot(
        raw_name="shot03_phase2_raw.png",
        out_name="poc_03_phase2_lunge_cctv.png",
        mode="lunge_glitch",
        timestamp="2026-03-14  00:14:21.03",
        signal_pct=3,
        signal_status="SIGNAL LOST",
        alert_lines=[
            ("[00:14:20] CRIT: 目标形态发生剧烈畸变 — 极速逼近瞭望塔！", (255, 145, 95), False),
            ("[00:14:21] ERR_0x4F: 设备遭撞击离线 [NO SIGNAL]", (255, 68, 68), True),
        ],
        glitch_level=0.85,
    )


if __name__ == "__main__":
    main()
