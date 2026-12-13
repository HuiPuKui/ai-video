#!/usr/bin/env python3
"""
Fast 3-Worker Parallel EEVEE Preview Frame Renderer for EP02 (S01..S07 -> 854 frames @ 15fps = 56.93s)
Usage: python render_ep02_preview_frames.py [--res 960x540] [--step 2] [--samples 6]
"""
import argparse
import os
import subprocess
import sys
import time

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOTS_DIR = os.path.join(EP_DIR, "shots")
OUT_FRAMES_DIR = os.path.join(EP_DIR, "previews", "ep02_preview_frames")

BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

SHOT_PLAN = [
    # (blend_fn, f_start, f_end, out_idx_start)  -- step=2 yields exact 854 frames = 56.93s @ 15fps
    ("shot01_blast_ebonstone.blend",     1, 165, 1),    # 83 frames -> 1..83
    ("shot02_shadow_orb_quake.blend",    1, 180, 84),   # 90 frames -> 84..173
    ("shot03_terminal_alert.blend",      1, 150, 174),  # 75 frames -> 174..248
    ("shot04_winding_eyes_reveal.blend", 1, 300, 249),  # 150 frames -> 249..398
    ("shot05_yellow_boss_card.blend",    1,  42, 399),  # 21 frames -> 399..419
    ("shot06_run_split_blockade.blend",  1, 600, 420),  # 300 frames -> 420..719
    ("shot07_corruption_spread.blend",   1, 165, 720),  # 83 frames  -> 720..802 (Tier 2 punchy 5.5s!)
]

WORKER_PY = r"""
import bpy, os, sys, json, time

jobs = json.loads(sys.argv[sys.argv.index('--') + 1])
out_dir = sys.argv[sys.argv.index('--') + 2]
res_x = int(sys.argv[sys.argv.index('--') + 3])
res_y = int(sys.argv[sys.argv.index('--') + 4])
step = int(sys.argv[sys.argv.index('--') + 5])
samples = int(sys.argv[sys.argv.index('--') + 6])

for blend_path, f_start, f_end, out_idx_start in jobs:
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = False
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    if hasattr(sc, "eevee"):
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = samples
        if hasattr(sc.eevee, "use_raytracing"):
            sc.eevee.use_raytracing = False
        if hasattr(sc.eevee, "volumetric_samples"):
            sc.eevee.volumetric_samples = 16
        if hasattr(sc.eevee, "shadow_pool_size"):
            sc.eevee.shadow_pool_size = '1024'
        if hasattr(sc.eevee, "shadow_resolution_scale"):
            sc.eevee.shadow_resolution_scale = 0.65

    out_idx = out_idx_start
    count = 0
    for f in range(f_start, f_end + 1, step):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out_dir, f"frame_{out_idx:04d}.jpg")
        bpy.ops.render.render(write_still=True)
        out_idx += 1
        count += 1
    dt = time.time() - t0
    print(f"[DONE] {os.path.basename(blend_path):34s} {count:3d}f in {dt:.1f}s ({dt/max(1,count):.2f}s/f)", flush=True)
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--res-x", type=int, default=960)
    parser.add_argument("--res-y", type=int, default=540)
    parser.add_argument("--step", type=int, default=2)
    parser.add_argument("--samples", type=int, default=6)
    args = parser.parse_args()

    os.makedirs(OUT_FRAMES_DIR, exist_ok=True)
    # Remove stale preview frames
    for fn in os.listdir(OUT_FRAMES_DIR):
        if fn.startswith("frame_") and fn.endswith(".jpg"):
            try:
                os.remove(os.path.join(OUT_FRAMES_DIR, fn))
            except OSError:
                pass

    # Recompute exact out_idx_start for arbitrary step
    all_jobs = []
    cur_idx = 1
    for fn, fs, fe, _ in SHOT_PLAN:
        bp = os.path.join(SHOTS_DIR, fn)
        n = len(range(fs, fe + 1, args.step))
        all_jobs.append((bp, fs, fe, cur_idx))
        cur_idx += n
    total_frames = cur_idx - 1

    # Balance across 3 parallel Blender processes:
    #   W1: S01 + S02 + S03 (248f)
    #   W2: S04 + S05 + S07 (306f)
    #   W3: S06 (300f)
    groups = [
        [all_jobs[0], all_jobs[1], all_jobs[2]],
        [all_jobs[3], all_jobs[4], all_jobs[6]],
        [all_jobs[5]],
    ]

    import json
    t0 = time.time()
    print(f"=== Launching 3 Parallel Blender Preview Workers ({total_frames} frames @ {args.res_x}x{args.res_y}, step={args.step}, samples={args.samples}) ===", flush=True)
    procs = []
    for gi, grp in enumerate(groups, start=1):
        cmd = [
            BLENDER_EXE, "--background", "--python-expr", WORKER_PY,
            "--", json.dumps(grp), OUT_FRAMES_DIR,
            str(args.res_x), str(args.res_y), str(args.step), str(args.samples),
        ]
        procs.append((gi, subprocess.Popen(cmd)))

    failed = False
    for gi, p in procs:
        ret = p.wait()
        if ret != 0:
            print(f"[ERR] Worker {gi} exited with code {ret}", flush=True)
            failed = True
    if failed:
        sys.exit(1)

    rendered = len([fn for fn in os.listdir(OUT_FRAMES_DIR) if fn.startswith("frame_") and fn.endswith(".jpg")])
    print(f"=== ALL FRAMES READY: {rendered}/{total_frames} in {time.time() - t0:.1f}s -> {OUT_FRAMES_DIR} ===", flush=True)


if __name__ == "__main__":
    main()
