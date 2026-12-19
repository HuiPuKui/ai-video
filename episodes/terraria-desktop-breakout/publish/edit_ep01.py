import os
import subprocess
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FF = imageio_ffmpeg.get_ffmpeg_exe()
SRC = r"C:\Users\11374\Videos\2026-12-19 12-42-05.mp4"
OUT_DIR = r"C:\github\ai-video\episodes\terraria-desktop-breakout\publish"
TMP_DIR = r"C:\Users\11374\.gemini\antigravity\brain\012cefc5-603e-435b-aa9a-89de73cd607a\scratch\edit_tmp"
OUT_MP4 = os.path.join(OUT_DIR, "EP01_FINAL_60FPS.mp4")
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(TMP_DIR, exist_ok=True)

W, H = 1920, 1080

def f_bold(sz):
    return ImageFont.truetype(FONT_BOLD, sz)

def draw_banner_png(out_path, text, y_center, font_size=58, fg=(255, 236, 48), bg=(14, 12, 22, 215), stroke=(0, 0, 0), border=(255, 220, 60, 230), subtext=None, align_bottom=False, x_center=None):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font = f_bold(font_size)
    cx = W // 2 if x_center is None else x_center

    bbox = d.textbbox((0, 0), text, font=font, stroke_width=4)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = int(font_size * 0.56), int(font_size * 0.28)
    bw = tw + pad_x * 2
    bh = th + pad_y * 2 + 8

    sub_h = 0
    sub_font = None
    if subtext:
        sub_font = f_bold(max(26, int(font_size * 0.52)))
        sb = d.textbbox((0, 0), subtext, font=sub_font, stroke_width=2)
        bw = max(bw, sb[2] - sb[0] + pad_x * 2)
        sub_h = (sb[3] - sb[1]) + 18
        bh += sub_h

    x0 = cx - bw // 2
    y0 = y_center - bh // 2

    # Drop shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle((x0, y0 + 8, x0 + bw, y0 + bh + 8), radius=22, fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    im = Image.alpha_composite(im, sh)
    d = ImageDraw.Draw(im)

    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=22, fill=bg, outline=border, width=4)
    ty = y0 + pad_y + th // 2
    d.text((cx, ty), text, font=font, fill=(*fg, 255), anchor="mm", stroke_width=4, stroke_fill=(*stroke, 255))
    if subtext and sub_font:
        d.text((cx, y0 + bh - pad_y - sub_h // 2 + 4), subtext, font=sub_font, fill=(240, 245, 255, 255), anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0, 255))

    im.save(out_path)
    return out_path

def make_end_card_png(out_path):
    # Grab last clean frame from 43.0s and darken softly
    last_jpg = os.path.join(TMP_DIR, "last_frame.jpg")
    subprocess.run([FF, "-y", "-ss", "43.0", "-i", SRC, "-frames:v", "1", last_jpg], check=True, capture_output=True)
    bg = Image.open(last_jpg).convert("RGBA").filter(ImageFilter.GaussianBlur(10))
    dim = Image.new("RGBA", (W, H), (10, 8, 22, 185))
    im = Image.alpha_composite(bg, dim)
    d = ImageDraw.Draw(im)

    # Main vote headline
    f_h = f_bold(84)
    d.text((W // 2, 235), "下期让哪只 Boss 爬出桌面？", font=f_h, fill=(255, 236, 48, 255), anchor="mm", stroke_width=6, stroke_fill=(12, 6, 18, 255))

    # 4 crisp voting cards (2x2 grid)
    opts = [
        ("【1】克苏鲁之眼", (235, 68, 76), 560, 465),
        ("【2】血肉墙（肉山）", (196, 52, 220), 1360, 465),
        ("【3】月亮领主（月总）", (40, 195, 190), 560, 625),
        ("【4】史莱姆王", (62, 158, 255), 1360, 625),
    ]
    f_opt = f_bold(50)
    cw, ch = 640, 118
    for txt, col, cx, cy in opts:
        d.rounded_rectangle((cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2), radius=24, fill=(24, 22, 38, 235), outline=(*col, 255), width=6)
        d.text((cx, cy), txt, font=f_opt, fill=(255, 255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 255))

    # Bottom CTA
    f_cta = f_bold(42)
    d.rounded_rectangle((310, 775, 1610, 868), radius=46, fill=(225, 32, 42, 240), outline=(255, 232, 92, 255), width=4)
    d.text((W // 2, 822), "想要测试包评论区扣「想玩」· 求个三连支持下！", font=f_cta, fill=(255, 255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(20, 6, 12, 255))

    im.convert("RGB").save(out_path, quality=96)
    return out_path

def make_rewind_card_png(out_path):
    im = Image.new("RGBA", (W, H), (8, 6, 18, 245))
    d = ImageDraw.Draw(im)
    d.text((W // 2, H // 2), "<<  25 秒前……", font=f_bold(88), fill=(255, 236, 48, 255), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 255))
    im.convert("RGB").save(out_path, quality=96)
    return out_path

def run_ff(args):
    r = subprocess.run([FF, "-y"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("FFMPEG ERROR:\n", r.stderr[-2000:])
        raise RuntimeError("ffmpeg failed")

def encode_segment_with_overlays(seg_idx, start, end, speed, overlays):
    """
    overlays: list of (png_path, rel_start, rel_end)
    """
    out = os.path.join(TMP_DIR, f"seg_{seg_idx}.mp4")
    dur = end - start
    inputs = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", SRC]
    for p, _, _ in overlays:
        inputs += ["-i", p]

    fc = []
    if abs(speed - 1.0) > 1e-3:
        pts_factor = 1.0 / speed
        fc.append(f"[0:v]setpts={pts_factor:.5f}*PTS,fps=60,format=yuv420p[v0]")
        fc.append(f"[0:a]atempo={speed:.4f},aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[aout]")
    else:
        fc.append("[0:v]setpts=PTS-STARTPTS,fps=60,format=yuv420p[v0]")
        fc.append("[0:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[aout]")

    cur = "v0"
    for i, (_, rs, re) in enumerate(overlays):
        nxt = f"v{i+1}"
        fc.append(f"[{cur}][{i+1}:v]overlay=0:0:enable='between(t,{rs:.3f},{re:.3f})'[{nxt}]")
        cur = nxt

    args = inputs + [
        "-filter_complex", ";".join(fc),
        "-map", f"[{cur}]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "60",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        out
    ]
    print(f"Encoding seg_{seg_idx}: {start:.2f}->{end:.2f} speed={speed}x overlays={len(overlays)}")
    run_ff(args)
    return out

def encode_still_card(seg_idx, img_path, dur):
    out = os.path.join(TMP_DIR, f"seg_{seg_idx}.mp4")
    args = [
        "-loop", "1", "-t", f"{dur:.3f}", "-i", img_path,
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "60",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", out
    ]
    print(f"Encoding still seg_{seg_idx}: {dur:.2f}s")
    run_ff(args)
    return out

def main():
    # Generate all crisp PNG overlays
    ov_hook = draw_banner_png(
        os.path.join(TMP_DIR, "ov_hook.png"),
        "不是剪辑！它真把泰拉窗口压扁了！",
        y_center=145, font_size=64, fg=(255, 236, 48), bg=(180, 18, 28, 235), border=(255, 232, 92, 255),
        subtext="Win11 原生窗口 · 全程实机录屏"
    )
    ov_breakout = draw_banner_png(
        os.path.join(TMP_DIR, "ov_breakout.png"),
        "骷髅王砸穿真标题栏爬出来了！",
        y_center=115, font_size=52, fg=(255, 238, 66)
    )
    ov_file1 = draw_banner_png(
        os.path.join(TMP_DIR, "ov_file1.png"),
        "抓走桌面《高数作业.txt》砸我 -88！",
        y_center=115, font_size=50, fg=(255, 255, 255), bg=(198, 24, 34, 230), border=(255, 224, 80, 255)
    )
    ov_shake = draw_banner_png(
        os.path.join(TMP_DIR, "ov_shake.png"),
        "把整个真 Win11 窗口摇成摇骰盅！",
        y_center=115, font_size=52, fg=(255, 238, 66)
    )
    ov_dual = draw_banner_png(
        os.path.join(TMP_DIR, "ov_dual.png"),
        "双手连砸：压缩包 -120  ＋  毕业论文 -160！",
        y_center=115, font_size=48, fg=(255, 255, 255), bg=(198, 24, 34, 230), border=(255, 224, 80, 255)
    )
    ov_dodge = draw_banner_png(
        os.path.join(TMP_DIR, "ov_dodge.png"),
        "想点 × 关游戏？它亲手拽着窗口连躲 2 次！",
        y_center=115, font_size=48, fg=(255, 238, 66)
    )
    ov_rip = draw_banner_png(
        os.path.join(TMP_DIR, "ov_rip.png"),
        "第 3 次：直接把关闭键 × 扯飞了！",
        y_center=130, font_size=58, fg=(255, 255, 255), bg=(206, 22, 32, 235), border=(255, 232, 92, 255)
    )
    ov_crush = draw_banner_png(
        os.path.join(TMP_DIR, "ov_crush.png"),
        "三连压！真窗口压成 69 像素缝夹死我！",
        y_center=125, font_size=56, fg=(255, 236, 48), bg=(165, 16, 26, 230), border=(255, 232, 92, 255)
    )
    ov_taunt = draw_banner_png(
        os.path.join(TMP_DIR, "ov_taunt.png"),
        "还弹真记事本嘲讽我！",
        y_center=195, font_size=46, fg=(255, 238, 66), x_center=385
    )
    ov_yeet = draw_banner_png(
        os.path.join(TMP_DIR, "ov_yeet.png"),
        "忍不了！拎头直接把记事本砸飞！",
        y_center=120, font_size=56, fg=(255, 255, 255), bg=(210, 26, 36, 235), border=(255, 232, 92, 255)
    )
    ov_slam = draw_banner_png(
        os.path.join(TMP_DIR, "ov_slam.png"),
        "往任务栏狠摔 3 下！！",
        y_center=120, font_size=58, fg=(255, 236, 48)
    )
    ov_shatter = draw_banner_png(
        os.path.join(TMP_DIR, "ov_shatter.png"),
        "当 场 摔 散 架 ！",
        y_center=145, font_size=74, fg=(255, 236, 48), bg=(200, 20, 28, 235), border=(255, 238, 110, 255)
    )
    ov_kill_chat = draw_banner_png(
        os.path.join(TMP_DIR, "ov_kill_chat.png"),
        "骷髅王 被你狠狠摔散架了！",
        y_center=855, font_size=54, fg=(255, 218, 62), bg=(14, 12, 22, 225), border=(255, 218, 62, 240)
    )
    ov_bones_top = draw_banner_png(
        os.path.join(TMP_DIR, "ov_bones_top.png"),
        "骨头全散在任务栏上面了！",
        y_center=115, font_size=50, fg=(255, 255, 255)
    )

    rewind_img = make_rewind_card_png(os.path.join(TMP_DIR, "card_rewind.jpg"))
    end_img = make_end_card_png(os.path.join(TMP_DIR, "card_end.jpg"))

    segs = [
        # 1) 00:00 - 00:02.60 Flash-forward crush hook!
        encode_segment_with_overlays(0, 26.85, 29.40, 1.0, [(ov_hook, 0.0, 2.55)]),
        # 2) Crisp 0.35s rewind card
        encode_still_card(1, rewind_img, 0.38),
        # 3) Main run: breakout -> single throw -> shake -> dual throw -> 2-dodge yank
        encode_segment_with_overlays(2, 1.60, 22.80, 1.0, [
            (ov_breakout, 0.2, 3.0),
            (ov_file1, 6.2, 9.0),
            (ov_shake, 9.9, 13.4),
            (ov_dual, 15.6, 18.2),
            (ov_dodge, 18.6, 21.1),
        ]),
        # 4) Slow-mo X close button rip!
        encode_segment_with_overlays(3, 22.80, 23.85, 0.55, [
            (ov_rip, 0.0, 1.90),
        ]),
        # 5) 3-press crush -> taunt Notepad -> yeet Notepad -> slam 3x
        encode_segment_with_overlays(4, 23.85, 38.30, 1.0, [
            (ov_crush, 2.65, 5.55),
            (ov_taunt, 8.15, 10.90),
            (ov_yeet, 11.05, 12.60),
            (ov_slam, 12.75, 14.40),
        ]),
        # 6) Slow-mo shatter climax!
        encode_segment_with_overlays(5, 38.30, 39.40, 0.55, [
            (ov_shatter, 0.0, 1.98),
        ]),
        # 7) Aftermath + magnified real kill chat subtitle + bones resting on taskbar!
        encode_segment_with_overlays(6, 39.40, 43.80, 1.0, [
            (ov_kill_chat, 0.15, 4.30),
            (ov_bones_top, 0.15, 3.40),
        ]),
        # 8) 2.8s voting end card!
        encode_still_card(7, end_img, 2.80),
    ]

    concat_list = os.path.join(TMP_DIR, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"file '{s.replace(os.sep, '/')}'\n")

    print("Concatenating all segments ->", OUT_MP4)
    run_ff([
        "-f", "concat", "-safe", "0", "-i", concat_list,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "60",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        OUT_MP4
    ])

    # Verify output duration & size
    r = subprocess.run([FF, "-i", OUT_MP4], capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stderr.splitlines():
        if "Duration:" in line or "Stream #" in line:
            print(line)
    print("SIZE MB:", round(os.path.getsize(OUT_MP4) / 1048576, 2))
    print("DONE ->", OUT_MP4)

if __name__ == "__main__":
    main()
