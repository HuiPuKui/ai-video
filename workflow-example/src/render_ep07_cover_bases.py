#!/usr/bin/env python3
"""Render 4 native high-resolution, raytraced, zero-dark-space base frames from `shot02_bald_helmet.blend`
for EP07 Covers (`16:9`, `4:3`, `3:4`, `9:16`):
- Landscape (`16:9` 1920x1080, `4:3` 1600x1200): Xiaojiu bald-shock + flying hair wig & yellow bamboo copter shifted
  neatly to right 62% golden-ratio column, leaving crisp sunny blue sky on left for bold 3-layer typography!
- Portrait (`3:4` 1200x1600, `9:16` 1080x1920): Hero centered bald-shock + flying wig composition with clean top & bottom safe zones!
"""
import math
from pathlib import Path
import bpy
from mathutils import Euler

ROOT = Path(__file__).resolve().parent.parent
BLEND = ROOT / 'blend' / 'shot02_bald_helmet.blend'
OUT_DIR = ROOT / 'covers' / 'raw'
OUT_DIR.mkdir(parents=True, exist_ok=True)


def aim(cam, loc, tgt, lens, shift_x=0.0, shift_y=0.0):
    dx, dy, dz = tgt[0] - loc[0], tgt[1] - loc[1], tgt[2] - loc[2]
    yaw = -math.atan2(dx, dy)
    pitch = math.atan2(dz, math.hypot(dx, dy) + 1e-8)
    cam.location = loc
    cam.rotation_euler = Euler((math.pi * 0.5 + pitch, 0.0, yaw), 'XYZ')
    cam.data.lens = lens
    cam.data.shift_x = shift_x
    cam.data.shift_y = shift_y


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    sc = bpy.context.scene
    sc.render.use_sequencer = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 32
    sc.render.use_motion_blur = False  # Razor-sharp cover still!
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    sc.view_settings.exposure = -0.10

    # Frame 14 has iconic bald shock gaze UP + flying black wig + bright yellow bamboo copter hovering crisply above bald dome!
    sc.frame_set(14)

    # Clear animation from active camera so we can freely frame each aspect ratio cleanly
    cam = sc.camera
    if cam.animation_data:
        cam.animation_data_clear()
    if cam.data.animation_data:
        cam.data.animation_data_clear()
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.8

    # Remove any legacy spiky hair lock meshes (removing avoids fcurve keyframe re-enabling hide_render!)
    for obj in list(bpy.data.objects):
        if 'lock_' in obj.name:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Pull flying wig cleanly above bald head so ENTIRE yellow Bamboo Copter & ahoge sit proudly in frame!
    wig_root = bpy.data.objects.get('FlyingWigS02_root')
    if wig_root:
        if wig_root.animation_data:
            wig_root.animation_data_clear()
        wig_root.location = (0.04, 0.30, 1.94)
        wig_root.rotation_euler = (math.radians(10.0), math.radians(4.0), math.radians(12.0))
        wig_root.scale = (0.94, 0.94, 0.94)

    specs = [
        # (tag, W, H, cam_loc, cam_tgt, lens, shift_x, shift_y, fdist)
        ('16x9', 1920, 1080, (-0.10, -3.55, 1.62), (0.0, 0.30, 1.66), 36.0, -0.20,  0.04, 3.85),
        ('4x3',  1600, 1200, (-0.10, -3.55, 1.62), (0.0, 0.30, 1.66), 34.0, -0.22,  0.04, 3.85),
        ('3x4',  1200, 1600, ( 0.00, -3.65, 1.54), (0.0, 0.30, 1.64), 35.0,  0.00,  0.05, 3.95),
        ('9x16', 1080, 1920, ( 0.00, -3.75, 1.54), (0.0, 0.30, 1.64), 39.0,  0.00,  0.05, 4.05),
    ]

    for tag, w, h, loc, tgt, lens, sx, sy, fdist in specs:
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        aim(cam, loc, tgt, lens, shift_x=sx, shift_y=sy)
        cam.data.dof.focus_distance = fdist
        out_p = OUT_DIR / f'ep07_cover_raw_{tag}.png'
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f'[Cover Raw {tag}] Rendered {out_p} ({w}x{h})')


if __name__ == '__main__':
    main()
