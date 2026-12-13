#!/usr/bin/env python3
"""
EP02 Tier 1+2 Fast Streaming Preview MP4 Exporter:
  - 1.80s High-Tension Cold Open (S04 multi-eyes + S06 right-wall breach) + 0.40s VHS `◀◀ REW` Tape Rewind (0.00..2.20s)!
  - S05 Full-Screen Hand-Drawn Comic Industrial Boss Card (`storyboard_refs/ref_04_s05_dave_yellow_boss_card.jpg`)
    with impact zoom-slam + screen shake + 2-frame VHS cut glitches synced to authentic Dave the Diver yellow-card SFX!
  - Sleek Borderless Found-Footage Cinema Subtitles (ZERO clunky RPG-Maker `[老周]` black boxes!)
  - 1998 `MINECAM-07` Bodycam HUD + Dynamic Signal/Link Status + Subtle Corner Lens Fracture + Single-Line S07 `#02` Archive Card (NO `#03` teaser!)
  - Single-pass FFmpeg rawvideo RGBA pipe (~8 seconds total encode!)
"""

import argparse
import glob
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
DEFAULT_FRAMES = str(EP_DIR / "previews" / "ep02_preview_frames")
DEFAULT_AUDIO = str(EP_DIR / "audio" / "EP02_preview_master_mix.wav")
DEFAULT_OUT = str(EP_DIR / "previews" / "EP02_TerrariaArchive02_EoW_preview.mp4")
REF_BOSS_CARD = EP_DIR / "storyboard_refs" / "ref_04_s05_dave_yellow_boss_card.jpg"

FONT_CN_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_MONO = r"C:\Windows\Fonts\consolab.ttf"
_FONT_CACHE = {}

# Exact Timeline Constants (Cold Open 1.80s + Rewind 0.40s = 2.20s offset; S07 tightened to 5.50s -> Total 55.60s!)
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
T_S07_OUTRO = T_COLD + 49.40  # Clean 3.85s readable single-line `#02` archive card right before tape cut!

# Tightened Documentary Subtitles (auto-synced from audio/ep02_audio_config.json when present!)
EP02_SUBTITLES = [
    (T_COLD +  1.72, T_COLD +  3.25, "lz",  "挖不动……上炮！"),
    (T_COLD +  8.70, T_COLD + 10.20, "lz",  "等等……这啥？"),
    (T_COLD + 14.00, T_COLD + 16.20, "pov", "老周，别往前照！撤回来！"),
    (T_COLD + 19.40, T_COLD + 20.55, "pov", "别动！"),
    (T_COLD + 21.20, T_COLD + 22.65, "pov", "全是眼睛！"),
    (T_COLD + 27.95, T_COLD + 29.15, "pov", "跑！！"),
    (T_COLD + 33.42, T_COLD + 34.85, "pov", "老周！！"),
    (T_COLD + 37.78, T_COLD + 39.15, "pov", "断了！"),
    (T_COLD + 41.58, T_COLD + 43.95, "pov", "不对……变两条了！！"),
]

_CFG_JSON = EP_DIR / "audio" / "ep02_audio_config.json"
if _CFG_JSON.exists():
    try:
        import json as _json
        with open(_CFG_JSON, "r", encoding="utf-8") as _f:
            _cfg_v = _json.load(_f).get("voices", [])
        if _cfg_v:
            EP02_SUBTITLES = [
                (
                    max(T_COLD, float(it["start_sec"]) - 0.06),
                    float(it["start_sec"]) + float(it.get("sub_dur", 1.8)) / max(0.55, float(it.get("speed", 1.0))),
                    it.get("spk_code", "pov"),
                    it["text"],
                )
                for it in _cfg_v
                if (not it.get("muted", False)) and it.get("show_sub", True) and it.get("text", "").strip()
            ]
    except Exception:
        pass


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_font(path: str, size: float):
    key = (path, max(9, int(round(size))))
    if key not in _FONT_CACHE:
        try:
            _FONT_CACHE[key] = ImageFont.truetype(path, key[1])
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
    d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, int(alpha * 0.88)))
    d.text((x, y), text, font=font, fill=(*rgb, alpha))
    return img


def build_static_hud_template(w, h, scanline_darkness=0.070):
    sc = w / 1920.0
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)

    pitch = max(2, int(round(3 * sc)))
    alpha_sl = int(255 * scanline_darkness)
    for y in range(0, h, pitch):
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha_sl))

    m = int(round(44 * sc))
    blen = int(round(34 * sc))
    bcol = (212, 232, 226, 128)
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
    ccol = (205, 228, 222, 40)
    r1, r2 = int(round(5 * sc)), int(round(14 * sc))
    draw.line([(cx - r2, cy), (cx - r1, cy)], fill=ccol, width=1)
    draw.line([(cx + r1, cy), (cx + r2, cy)], fill=ccol, width=1)
    draw.line([(cx, cy - r2), (cx, cy - r1)], fill=ccol, width=1)
    draw.line([(cx, cy + r1), (cx, cy + r2)], fill=ccol, width=1)

    f_rec = load_font(FONT_MONO, 26 * sc)
    f_cam = load_font(FONT_CN_BOLD, 25 * sc)
    f_sub = load_font(FONT_MONO, 18 * sc)

    base = draw_glow_text(base, (98 * sc, 63 * sc), "REC", f_rec, (245, 235, 235), glow_rgb=(255, 60, 60), glow_radius=max(1, int(round(4 * sc))))
    base = draw_glow_text(base, (166 * sc, 61 * sc), "MINECAM-07  |  07号矿区深井爆破组", f_cam, (232, 244, 240), glow_rgb=(130, 190, 180), glow_radius=max(1, int(round(2 * sc))))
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
    draw.ellipse([cx - r_pit, cy - r_pit, cx + r_pit, cy + r_pit], fill=(225, 240, 248, 36), outline=(235, 248, 255, 68), width=1)
    for _ in range(9):
        ang = rng_cr.uniform(1.85, 3.65)
        r_len = rng_cr.uniform(0.06, 0.20) * w
        pts = [(cx, cy)]
        cur_a = ang
        for step_k in (0.24, 0.54, 0.80, 1.0):
            cur_a += rng_cr.uniform(-0.10, 0.10)
            pts.append((cx + int(math.cos(cur_a) * r_len * step_k), cy + int(math.sin(cur_a) * r_len * step_k)))
        draw.line([(px + 1, py + 1) for px, py in pts], fill=(10, 14, 16, 68), width=max(1, int(round(1.6 * sc))))
        draw.line(pts, fill=(230, 244, 255, 56), width=1)
    return ov


def prepare_boss_card_frames(w, h, n_frames, out_dir):
    """Pre-bake energetic hand-drawn comic Dave-the-Diver Boss Card frames from ref_04 (impact slam + shake!)."""
    if not REF_BOSS_CARD.exists():
        return []
    os.makedirs(out_dir, exist_ok=True)
    base_im = Image.open(REF_BOSS_CARD).convert("RGB")
    # Overscan 1.06x so camera jolt stays inside canvas while 100% of "世界吞噬怪" & "[!]" stay cleanly unclipped!
    src_w, src_h = base_im.size
    rng_c = random.Random(505)
    paths = []
    for k in range(n_frames):
        # Quick 3-frame comic slam punch-in (1.06x -> 1.00x) then gentle slow push (1.00 -> 1.03x)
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
        fp = os.path.join(out_dir, f"card_{k:03d}.jpg")
        fr.save(fp, quality=94)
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
            for _ in range(12):
                by = rng_s.randint(0, h - 1)
                bh = rng_s.randint(max(2, int(4 * sc)), max(5, int(18 * sc)))
                col = (245, 200, 48, 165) if rng_s.random() < 0.6 else (255, 255, 255, 135)
                draw.rectangle([0, by, w, min(h, by + bh)], fill=col)
        return frame

    frame = static_hud.copy()
    draw = ImageDraw.Draw(frame)

    def fast_text(pos, txt, font, rgb, alpha=244):
        x, y = int(round(pos[0])), int(round(pos[1]))
        draw.text((x + 2, y + 2), txt, font=font, fill=(0, 0, 0, int(alpha * 0.90)))
        draw.text((x, y), txt, font=font, fill=(*rgb, alpha))

    def outline_text(pos, txt, font, rgb, alpha=250):
        x, y = int(round(pos[0])), int(round(pos[1]))
        sh_a = int(alpha * 0.92)
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2), (-1, 1), (1, -1)):
            draw.text((x + ox, y + oy), txt, font=font, fill=(4, 6, 8, sh_a))
        draw.text((x, y), txt, font=font, fill=(*rgb, alpha))

    # --- COLD OPEN (0.00..1.80s) & HIGH-SPEED VHS REWIND (1.80..2.20s) ---
    if t_sec < T_COLD:
        rng_co = random.Random(int(t_sec * 10000) + 101)
        is_rew = (t_sec >= T_COLD_END)
        # Subtle VHS tracking tear bands
        n_bars = 18 if is_rew else 7
        for _ in range(n_bars):
            by = rng_co.randint(0, h - 1)
            bh = rng_co.randint(max(1, int(2 * sc)), max(3, int((16 if is_rew else 5) * sc)))
            bx0 = 0 if is_rew else rng_co.randint(0, int(w * 0.7))
            bw = w if is_rew else rng_co.randint(int(w * 0.15), int(w * 0.55))
            lum = rng_co.randint(155, 255)
            alp = rng_co.randint(95, 195) if is_rew else rng_co.randint(36, 76)
            draw.rectangle([bx0, by, min(w, bx0 + bw), min(h, by + bh)], fill=(lum, lum, lum, alp))

        f_time = load_font(FONT_MONO, 27 * sc)
        f_sub = load_font(FONT_MONO, 18 * sc)
        if is_rew:
            # High-speed VHS tape rewind indicator!
            u_rw = (t_sec - T_COLD_END) / max(0.01, (T_COLD - T_COLD_END))
            cur_s = 41.5 * (1.0 - u_rw)
            f_rew = load_font(FONT_MONO, 48 * sc)
            outline_text((74 * sc, h * 0.44), "<<  REW  x16", f_rew, (245, 252, 248), alpha=250)
            fast_text((w - 455 * sc, h - 94 * sc), f"1998-07-15  02:14:{cur_s:05.2f}", f_time, (245, 250, 248))
            fast_text((w - 265 * sc, 98 * sc), "LINK: REWINDING", f_sub, (245, 220, 120))
        else:
            # Cold open flash timestamp (`02:14:23..41`) + compliance fiction disclaimer
            cur_s = (22.4 + t_sec) if t_sec < 1.00 else (40.6 + t_sec)
            fast_text((w - 455 * sc, h - 94 * sc), f"1998-07-15  02:14:{cur_s:05.2f}", f_time, (245, 225, 225))
            fast_text((w - 265 * sc, 98 * sc), "LINK: CRITICAL", f_sub, (255, 84, 84))
            f_disc = load_font(FONT_CN_BOLD, 22 * sc)
            fast_text((70 * sc, h - 86 * sc), "※ 基于《泰拉瑞亚》世界观虚构创作", f_disc, (212, 224, 222), alpha=205)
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

    f_sub = load_font(FONT_MONO, 18 * sc)
    f_time = load_font(FONT_MONO, 27 * sc)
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

    # Tier 1 Sleek Borderless Found-Footage Subtitles (ZERO RPG-Maker boxes or `[老周]` prefixes!)
    in_snow = (T_S06_SWALLOW - 0.04 <= t_sec <= T_S06_SWALLOW + 0.45)
    if not in_snow and t_sec < T_S07_OUTRO:
        for (st0, st1, spk, txt) in EP02_SUBTITLES:
            if st0 <= t_sec <= st1:
                f_txt = load_font(FONT_CN_BOLD, 44 * sc)
                txt_w = draw.textlength(txt, font=f_txt)
                tx = (w - txt_w) * 0.5
                ty = h - 166 * sc
                # Subtle warm parchment-white for Lao Zhou vs crisp cool ice-white for Protagonist
                txt_col = (255, 232, 186) if spk == "lz" else (246, 252, 250)
                outline_text((tx, ty), txt, f_txt, txt_col, alpha=250)
                break

    # S03 Terminal Electric Glitch tear + S06 Vile Spit beam impact micro-interference
    if abs(t_sec - T_S03_GLITCH) < 0.14 or abs(t_sec - T_S06_SPIT) < 0.12:
        rng_g = random.Random(int(t_sec * 10000) + 333)
        for _ in range(12):
            by = rng_g.randint(0, h - 1)
            bh = rng_g.randint(1, max(2, int(4 * sc)))
            bx0 = rng_g.randint(0, int(w * 0.85))
            bw = rng_g.randint(int(w * 0.06), int(w * 0.30))
            col = (210, 175, 255, 48) if rng_g.random() < 0.5 else (185, 245, 195, 44)
            draw.rectangle([bx0, by, min(w, bx0 + bw), min(h, by + bh)], fill=col)

    # S06 Swallow Impact (`T_S06_SWALLOW`): blinding flash -> 0.38s harsh VHS static snow!
    if T_S06_SWALLOW - 0.05 <= t_sec < T_S06_SWALLOW + 0.42:
        dt_s = t_sec - T_S06_SWALLOW
        rng_s = random.Random(int(t_sec * 10000) + 777)
        if dt_s < 0.06:
            draw.rectangle([0, 0, w, h], fill=(225, 255, 215, 195))
        else:
            fade_sn = 1.0 if dt_s < 0.30 else max(0.0, (0.42 - dt_s) / 0.12)
            draw.rectangle([0, 0, w, h], fill=(12, 14, 15, int(244 * fade_sn)))
            for _ in range(int(210 * sc + 140)):
                sy = rng_s.randint(0, h - 1)
                sh = rng_s.randint(1, max(2, int(6 * sc)))
                sx0 = rng_s.randint(0, w - 1)
                sw = rng_s.randint(int(20 * sc), int(380 * sc))
                lum = rng_s.randint(75, 255)
                draw.rectangle([sx0, sy, min(w, sx0 + sw), min(h, sy + sh)], fill=(lum, lum, lum, int(rng_s.randint(140, 235) * fade_sn)))
            f_err = load_font(FONT_MONO, 34 * sc)
            e1 = "ERR_0x7B // MINECAM-07 [IMPACT - SIGNAL DEGRADED]"
            fast_text(((w - draw.textlength(e1, font=f_err)) * 0.5, h * 0.46), e1, f_err, (255, 86, 86), alpha=int(248 * fade_sn))

    # Occasional damaged-contact horizontal VHS static flickers in S07
    if t_sec >= T_S06_SWALLOW + 0.55 and t_sec < total_dur - 0.14:
        for tf_g in (T_COLD + 47.05, T_COLD + 47.45, T_COLD + 48.70, T_COLD + 50.00, T_COLD + 51.40, T_COLD + 52.75):
            if abs(t_sec - tf_g) < 0.08:
                rng_f = random.Random(int(t_sec * 10000) + 911)
                for _ in range(10):
                    by = rng_f.randint(0, h - 1)
                    bh = rng_f.randint(max(2, int(3 * sc)), max(5, int(16 * sc)))
                    lum = rng_f.randint(150, 245)
                    draw.rectangle([0, by, w, min(h, by + bh)], fill=(lum, lum, lum, 120))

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

            f_tag = load_font(FONT_CN_BOLD, 38 * sc)
            f_line1 = load_font(FONT_CN_BOLD, 35 * sc)
            tx0 = box_x0 + bar_w + 24 * sc
            l_tag = "【卷宗 #02 永久封井】"
            l_body = "07 号矿区紫黑岩层具生物感染性，正以每日 12 米速度向北林场扩散。"
            fast_text((tx0, box_y0 + 35 * sc), l_tag, f_tag, (212, 168, 255), alpha=int(252 * fade))
            tag_w = draw.textlength(l_tag, font=f_tag)
            fast_text((tx0 + tag_w + 4 * sc, box_y0 + 38 * sc), l_body, f_line1, (244, 248, 252), alpha=int(250 * fade))

    return frame


def main():
    parser = argparse.ArgumentParser(description="EP02 Tier 1+2 Streaming Bodycam HUD + Cold Open + Hand-Drawn Boss Card Exporter")
    parser.add_argument("--input", default=DEFAULT_FRAMES)
    parser.add_argument("--audio", default=DEFAULT_AUDIO)
    parser.add_argument("--output", default=DEFAULT_OUT)
    parser.add_argument("--src-fps", type=int, default=15)
    parser.add_argument("--out-fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=19)
    args = parser.parse_args()

    ffmpeg_bin = find_ffmpeg()
    frames = sorted(glob.glob(os.path.join(args.input, "frame_*.jpg")) + glob.glob(os.path.join(args.input, "frame_*.png")))
    if not frames:
        raise FileNotFoundError(f"No frame_*.jpg/png found in {args.input}")

    with Image.open(frames[0]) as im0:
        w, h = im0.size

    # Expand 15fps source sequence to 30fps main story timeline
    rep = max(1, int(round(args.out_fps / float(args.src_fps))))
    main_frames = []
    for fp in frames:
        for _ in range(rep):
            main_frames.append(fp)

    # 1. Swap S05 (796..837 in 30fps main story, i.e. 26.53s..27.93s) with hand-drawn comic ref_04 slam frames!
    s05_i0 = int(round(26.53 * args.out_fps))
    s05_i1 = min(len(main_frames), int(round(27.93 * args.out_fps)))
    card_dir = os.path.join(os.path.dirname(args.output), "_tmp_boss_card_frames")
    card_frames = prepare_boss_card_frames(w, h, s05_i1 - s05_i0, card_dir)
    if card_frames:
        main_frames[s05_i0:s05_i1] = card_frames
        print(f"  [BOSS CARD] Replaced {len(card_frames)} S05 frames with hand-drawn comic ref_04 slam sequence!", flush=True)

    # 2. Build 1.80s Cold Open (54f @ 30fps: 30f S04 multi-eyes + 24f S06 right-wall breach) + 0.40s Rewind (12f reverse jump)!
    n_co1 = int(round(1.00 * args.out_fps))  # 30f from S04 eyes/jaw reveal (`22.4s..23.4s`)
    n_co2 = int(round(0.80 * args.out_fps))  # 24f from S06 right-wall smash (`41.2s..42.0s`)
    n_rew = int(round(0.40 * args.out_fps))  # 12f rapid reverse tape-rewind frames back to S01!

    def safe_slice(start_sec, count):
        i0 = min(len(main_frames) - 1, max(0, int(round(start_sec * args.out_fps))))
        return [main_frames[min(len(main_frames) - 1, i0 + k)] for k in range(count)]

    co_frames = safe_slice(22.40, n_co1) + safe_slice(41.20, n_co2)
    rew_indices = [int(round(41.0 * args.out_fps * (1.0 - (k + 1) / float(n_rew)))) for k in range(n_rew)]
    rew_frames = [main_frames[max(0, min(len(main_frames) - 1, idx))] for idx in rew_indices]

    exp_frames = co_frames + rew_frames + main_frames
    total_frames = len(exp_frames)
    total_dur = total_frames / float(args.out_fps)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    concat_path = os.path.join(os.path.dirname(args.output), "_tmp_ep02_concat.txt")
    frame_dur = 1.0 / args.out_fps
    with open(concat_path, "w", encoding="utf-8") as cf:
        for fp in exp_frames:
            safe = fp.replace("\\", "/").replace("'", "'\\''")
            cf.write(f"file '{safe}'\n")
            cf.write(f"duration {frame_dur:.6f}\n")
        last_safe = exp_frames[-1].replace("\\", "/").replace("'", "'\\''")
        cf.write(f"file '{last_safe}'\n")

    print(f"=== Exporting EP02 Tier 1+2 Preview MP4 ({total_frames}f {w}x{h} @ {args.out_fps}fps = {total_dur:.2f}s) -> {args.output} ===", flush=True)
    t0 = time.time()
    static_hud = build_static_hud_template(w, h, scanline_darkness=0.070)
    cracked_ov = build_cracked_lens_overlay(w, h)

    vf_base = (
        "lenscorrection=k1=-0.028:k2=0.005,"
        "eq=contrast=1.05:brightness=0.005:saturation=0.98:gamma=1.02,"
        "rgbashift=rh=1:bh=-1:rv=0:bv=0,"
        "noise=alls=7:allf=t+u,"
        "vignette=PI/4.0"
    )
    filter_complex = f"[0:v]{vf_base}[vbase];[vbase][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]"

    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", concat_path,
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{w}x{h}", "-r", str(args.out_fps), "-i", "-",
    ]
    has_audio = bool(args.audio and os.path.isfile(args.audio))
    if has_audio:
        cmd += ["-i", args.audio]

    cmd += ["-filter_complex", filter_complex, "-map", "[vout]"]
    if has_audio:
        cmd += ["-map", "2:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]

    cmd += [
        "-r", str(args.out_fps),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        args.output,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for idx in range(total_frames):
            t_sec = idx / float(args.out_fps)
            hud_img = stamp_ep02_frame_hud(static_hud, cracked_ov, t_sec, total_dur)
            proc.stdin.write(hud_img.tobytes())
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg exited with code {ret}")
    finally:
        for p_rm in (concat_path,):
            try:
                os.remove(p_rm)
            except OSError:
                pass
        shutil.rmtree(card_dir, ignore_errors=True)

    mb = os.path.getsize(args.output) / (1024 * 1024)
    print(f"=== [PREVIEW MP4 READY] {args.output} ({mb:.2f} MB in {time.time() - t0:.1f}s) ===", flush=True)


if __name__ == "__main__":
    main()
