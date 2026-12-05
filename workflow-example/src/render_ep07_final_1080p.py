#!/usr/bin/env python3
"""EP07 FINAL RELEASE 1080x1920 Full-HD Production Master Pipeline (`1068 frames` = 35.60s @ 30fps)!

Release Specs:
- Video: Native 1080x1920 (9:16), 30fps, Blender 5.3 EEVEE Next with Raytracing ON, 24 samples (32 on Shot 09 DOF portrait!)
- Overlays: Native 1080x1920 ultra-crisp RGBA V4 Safe-Zone overlays (100% clear of Douyin right 15% & bottom 22% UI!)
- Audio: Locked User-Selected 7-Line Spotlight Voiceover + Seamless Continuous BGM + Foley SFX (`-14 LUFS / -1.5 dBTP`, 48kHz AAC 256k)
- Output: `output/EP07_BambooCopter_9x16_1080p.mp4` (`crf 17`, `preset medium`, `yuv420p`, `+faststart`, ready for Douyin & Bilibili!)
"""
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
BLEND_DIR = ROOT / 'blend'
RAW_DIR = ROOT / 'frames' / 'final_1080p_raw'
OV_DIR = ROOT / 'frames' / 'final_1080p_ov'
AUDIO_MASTER = ROOT / 'audio' / 'ep07_v4_sel7_lufs14.wav'
OUT_MP4 = ROOT / 'output' / 'EP07_BambooCopter_9x16_1080p.mp4'

sys.path.insert(0, str(SRC))
import render_ep07_v4_master_preview as v4

TOTAL_FRAMES = 1068  # 35.60s exact!

# Exact V4 Production Shot Map: (blend_name, local_start, local_end, global_start, samples)
SHOT_MAP = [
    ('shot01_pov_wig.blend',         1,   60,   1, 24),   # f   1..60   (2.00s)
    ('shot02_bald_helmet.blend',    43,  156,  61, 24),   # f  61..174  (3.80s)
    ('shot03a_spin_washer.blend',    1,  108, 175, 24),   # f 175..282  (3.60s)
    ('shot03b_bystander_rec.blend',  1,   72, 283, 24),   # f 283..354  (2.40s)
    ('shot04_mach_boom.blend',       1,  156, 355, 24),   # f 355..510  (5.20s)
    ('shot05_v6_engine.blend',       1,   72, 511, 24),   # f 511..582  (2.40s)
    ('shot06_battery_boom.blend',    1,  168, 583, 24),   # f 583..750  (5.60s)
    ('shot07_legal_takeoff.blend',   1,   90, 751, 24),   # f 751..840  (3.00s)
    ('shot08_city_compare.blend',    1,   84, 841, 24),   # f 841..924  (2.80s)
    ('shot09_titanium_finale.blend', 1,  144, 925, 32),   # f 925..1068 (4.80s — 32 samples shallow-DOF!)
]


def render_ov_1080p(f):
    """Render single native 1080x1920 crisp RGBA overlay frame using V4 layout engine."""
    v4.W = 1080
    v4.H = 1920
    v4.OV_DIR = OV_DIR
    v4.render_ov_frame(f)


HD_WORKER_CODE = """
import json
import sys
from pathlib import Path
import bpy

jobs = json.loads(sys.argv[sys.argv.index('--') + 1])
out_dir = Path(sys.argv[sys.argv.index('--') + 2])
out_dir.mkdir(parents=True, exist_ok=True)

for blend_path, lf0, lf1, gf0, samples in jobs:
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    # Remove any legacy spiky hair lock meshes if present
    for obj in list(bpy.data.objects):
        if 'lock_' in obj.name:
            bpy.data.objects.remove(obj, do_unlink=True)
    sc = bpy.context.scene
    sc.render.use_sequencer = False
    sc.render.resolution_x = 1080
    sc.render.resolution_y = 1920
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 15
    sc.eevee.taa_render_samples = samples
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    for idx, lf in enumerate(range(lf0, lf1 + 1)):
        gf = gf0 + idx
        out_p = out_dir / f'f_{gf:04d}.png'
        sc.frame_set(lf)
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        if (idx + 1) % 30 == 0 or lf == lf1:
            print(f'[1080p {Path(blend_path).stem}] {idx + 1}/{lf1 - lf0 + 1} -> f_{gf:04d}.png', flush=True)
"""


def main():
    t0 = time.time()
    if not AUDIO_MASTER.exists():
        raise FileNotFoundError(f'Missing locked 7-line master audio: {AUDIO_MASTER}')

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OV_DIR.mkdir(parents=True, exist_ok=True)
    for p in RAW_DIR.glob('f_*.png'):
        p.unlink()
    for p in OV_DIR.glob('ov_*.png'):
        p.unlink()

    wpy = SRC / '_hd1080p_worker_tmp.py'
    wpy.write_text(HD_WORKER_CODE)

    # Split 1068 frames across 3 balanced parallel Blender workers (~356 frames each!)
    w1_jobs = [(str(BLEND_DIR / b), l0, l1, g0, sm) for (b, l0, l1, g0, sm) in SHOT_MAP[0:4]]   # 354f (S1, S2, S3a, S3b)
    w2_jobs = [(str(BLEND_DIR / b), l0, l1, g0, sm) for (b, l0, l1, g0, sm) in SHOT_MAP[4:7]]   # 396f (S4, S5, S6)
    w3_jobs = [(str(BLEND_DIR / b), l0, l1, g0, sm) for (b, l0, l1, g0, sm) in SHOT_MAP[7:10]]  # 318f (S7, S8, S9)

    p1 = subprocess.Popen(['blender', '--background', '--python', str(wpy), '--', json.dumps(w1_jobs), str(RAW_DIR)])
    p2 = subprocess.Popen(['blender', '--background', '--python', str(wpy), '--', json.dumps(w2_jobs), str(RAW_DIR)])
    p3 = subprocess.Popen(['blender', '--background', '--python', str(wpy), '--', json.dumps(w3_jobs), str(RAW_DIR)])

    # Generate all 1068 native 1080x1920 RGBA overlays in parallel while Blender renders!
    print('[1080p Overlays] Generating 1068 native 1080x1920 RGBA overlays...', flush=True)
    with ProcessPoolExecutor() as ex:
        list(ex.map(render_ov_1080p, range(1, TOTAL_FRAMES + 1)))
    print(f'[1080p Overlays] Done in {time.time() - t0:.1f}s! Waiting for 3 Blender HD workers...', flush=True)

    r1, r2, r3 = p1.wait(), p2.wait(), p3.wait()
    wpy.unlink(missing_ok=True)
    if r1 != 0 or r2 != 0 or r3 != 0:
        raise RuntimeError(f'One or more 1080p Blender workers failed: ({r1}, {r2}, {r3})')

    # Verify exact frame count
    n_raw = len(list(RAW_DIR.glob('f_*.png')))
    if n_raw != TOTAL_FRAMES:
        raise RuntimeError(f'Expected {TOTAL_FRAMES} raw HD frames, got {n_raw}')

    # Final High-Quality Release Mux (H.264 High Profile CRF 17, yuv420p, AAC 256k, +faststart)
    print(f'[1080p Mux] Encoding release master -> {OUT_MP4}', flush=True)
    subprocess.run([
        'ffmpeg', '-y', '-v', 'warning',
        '-framerate', '30', '-i', str(RAW_DIR / 'f_%04d.png'),
        '-framerate', '30', '-i', str(OV_DIR / 'ov_%04d.png'),
        '-i', str(AUDIO_MASTER),
        '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]',
        '-map', '[v]', '-map', '2:a',
        '-c:v', 'libx264', '-profile:v', 'high', '-level:v', '4.2', '-preset', 'medium', '-crf', '17',
        '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        '-c:a', 'aac', '-b:a', '256k', '-ar', '48000',
        '-movflags', '+faststart',
        str(OUT_MP4),
    ], check=True)
    print(f'[EP07 FINAL 1080p MASTER COMPLETE!] {OUT_MP4} built in {time.time() - t0:.1f}s!', flush=True)


if __name__ == '__main__':
    main()
