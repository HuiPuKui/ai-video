#!/usr/bin/env python3
"""Build EP07 Shot 01 — 1st-Person POV Bamboo Copter Hair Rip-Off (`shot01_pov_wig.blend`, 78f = 2.60s @ 30fps).

Zero-gore, high-retention 0.0s hook matching `shot_01.jpg`:
- `f  1..14`: 1st-person POV on sunny rooftop corner; both sky-blue hoodie hands lift & press yellow Bamboo Copter onto head ('咔哒!').
- `f 15..23`: Rotor spins up wildly with blur disc; hands drop to lower corners; subtle upward tug shake.
- `f 24..25`: 2-frame Hit-Stop! Glowing red concentric tension rings snap bright.
- `f 26..78`: BOOM! Camera shakes sharply (`0.3s`) as the ENTIRE dark hair wig + iconic ahoge + spinning yellow Bamboo Copter rockets straight up into the bright blue sky leaving white speed streaks, while POV hands splay wide in panic at the bottom corners!
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Euler

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from b_utils import (
    clear_scene,
    ensure_collection,
    configure_eevee_studio,
    add_light,
    key_transform,
)
from ep07_props import (
    vis_tree,
    setup_sunny_sky_world,
    create_rooftop_stage,
    create_flying_wig_unit,
    create_pov_hands,
    create_bamboo_copter,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot01_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 60


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return 1.0 - (1.0 - t) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def build_scene():
    clear_scene()
    sc = bpy.context.scene
    configure_eevee_studio(
        sc,
        res_x=1080,
        res_y=1920,
        fps=30,
        samples=32,
        motion_blur=True,
        shutter=0.14,
        bloom_strength=0.14,
        bloom_threshold=1.25,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.15

    setup_sunny_sky_world(sc, zenith='#3898F8', horizon='#BFE4FF', ground='#94B5D4', strength=1.10)

    col_env = ensure_collection('Environment')
    col_fx = ensure_collection('HeroProps')
    col_cam = ensure_collection('CameraAndLights')

    # Rooftop rotated 45 deg around Z so corner parapet sits crisply at bottom-center just like shot_01.jpg!
    stage = create_rooftop_stage('RooftopS01', col=col_env, include_fg_rail=False)
    stage['root'].rotation_euler = (0.0, 0.0, math.radians(45.0))
    stage['root'].location = (0.0, 4.9, 0.0)

    # Crisp sunny daylight lighting (warm sun key + cool sky fill + rim)
    add_light('SunKey', 'SUN', energy=3.8, color='#FFF6E5', loc=(6, -6, 12), rot=(math.radians(46), math.radians(-18), math.radians(32)), col=col_cam)
    add_light('SkyFill', 'AREA', energy=140.0, color='#C8E6FF', loc=(-3.5, -2.0, 4.5), rot=(math.radians(55), 0, math.radians(-38)), size=4.5, col=col_cam)
    add_light('RimBack', 'AREA', energy=110.0, color='#FFFFFF', loc=(2.5, 4.0, 5.0), rot=(math.radians(118), 0, math.radians(150)), size=3.5, col=col_cam)

    # Camera: 26mm 1st-Person POV looking slightly up across the rooftop corner into blue sky
    cam_data = bpy.data.cameras.new('Cam_Shot01_POV')
    cam_data.lens = 26.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot01_POV', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    # 1P POV sky-blue hoodie hands parented to camera!
    pov_hands = create_pov_hands('POVHands', col=col_fx, parent=cam)

    # Prop A: Hand-held Bamboo Copter during f 1..14 as hands place it onto head
    hand_copter = create_bamboo_copter('HandCopter', scale=0.68, col=col_fx, parent=cam, loc=(0.0, 0.0, -0.50))

    # Prop B: Detached Flying Wig + Ahoge + Bamboo Copter + Red Rings + Speed Streaks (in world space!)
    wig = create_flying_wig_unit('FlyingWig', col=col_fx)

    # Animate frame by frame for silky-smooth, jitter-free deterministic curves!
    cam_base = (0.0, -2.35, 1.88)
    rotor_angle = 0.0

    for f in range(1, F_END + 1):
        # --- Camera pitch & shake (ZERO empty-sky pause! f 1..11 plant -> f 12..13 hit-stop -> f 14..60 hair rockets up!) ---
        if f <= 11:
            pitch_deg = lerp(8.0, 18.0, smoothstep(1, 11, f))
            tug = smoothstep(7, 11, f)
            shake_x = 0.012 * tug * math.sin(f * 3.1)
            shake_z = 0.016 * tug * math.cos(f * 3.7)
            roll_deg = 0.8 * tug * math.sin(f * 2.5)
        elif f in (12, 13):
            pitch_deg = 21.0
            shake_x = 0.0
            shake_z = 0.025
            roll_deg = 1.6
        else:
            pitch_deg = lerp(21.0, 29.0, ease_out_cubic(14, 58, f))
            decay = math.exp(-(f - 14) * 0.24)
            shake_x = 0.065 * decay * math.sin((f - 14) * 2.9)
            shake_z = 0.080 * decay * math.cos((f - 14) * 3.4)
            roll_deg = 2.8 * decay * math.sin((f - 14) * 2.3)

        cam_loc = (cam_base[0] + shake_x, cam_base[1], cam_base[2] + shake_z)
        cam_rot = (math.radians(90.0 + pitch_deg), math.radians(roll_deg), 0.0)
        key_transform(cam, f, loc=cam_loc, rot=cam_rot)

        # --- POV Hands choreography ---
        if f <= 11:
            t_up = smoothstep(1, 10, f)
            lx = lerp(-0.22, -0.15, t_up)
            rx = lerp(0.22, 0.15, t_up)
            hy = lerp(-0.16, 0.14, t_up)
            hz = lerp(-0.56, -0.44, t_up)
            lrot = (math.radians(lerp(8, -20, t_up)), math.radians(lerp(-10, -22, t_up)), math.radians(lerp(-10, -16, t_up)))
            rrot = (math.radians(lerp(8, -20, t_up)), math.radians(lerp(10, 22, t_up)), math.radians(lerp(10, 16, t_up)))
        else:
            t_pan = ease_out_cubic(12, 22, f)
            trem = 0.008 * math.sin(f * 1.35)
            lx = lerp(-0.15, -0.23, t_pan) + trem
            rx = lerp(0.15, 0.23, t_pan) - trem
            hy = lerp(0.14, -0.22, t_pan) + 0.010 * math.sin(f * 0.9)
            hz = lerp(-0.44, -0.54, t_pan)
            lrot = (math.radians(lerp(-20, 4, t_pan)), math.radians(lerp(-22, -16, t_pan)), math.radians(lerp(-16, -14, t_pan)))
            rrot = (math.radians(lerp(-20, 4, t_pan)), math.radians(lerp(22, 16, t_pan)), math.radians(lerp(16, 14, t_pan)))

        key_transform(pov_hands['L'], f, loc=(lx, hy, hz), rot=lrot)
        key_transform(pov_hands['R'], f, loc=(rx, hy, hz), rot=rrot)

        # --- Prop A: Hand-held Bamboo Copter (visible f 1..11, immediately hands off to flying wig at f 12!) ---
        show_hand_c = (f <= 11)
        vis_tree(hand_copter['root'], f, show_hand_c)
        if show_hand_c:
            t_up = smoothstep(1, 11, f)
            key_transform(
                hand_copter['root'], f,
                loc=(0.0, lerp(-0.12, 0.22, t_up), lerp(-0.54, -0.36, t_up)),
                rot=(math.radians(lerp(-78, -94, t_up)), 0.0, 0.0),
            )
            hc_spin = 0.0 if f < 7 else (f - 6) * 1.4
            key_transform(hand_copter['rotor'], f, rot=(0.0, 0.0, hc_spin))
            key_transform(hand_copter['blur_disc'], f, scale=(0.01, 0.01, 0.01))

        # --- Prop B: Flying Wig + Ahoge + Bamboo Copter (bursts straight into view at f 12 — ZERO empty blue sky!) ---
        show_wig = (f >= 12)
        vis_tree(wig['root'], f, show_wig)
        if show_wig:
            if f in (12, 13):
                wz = 2.62
                wy = -0.30
                wx = 0.0
                w_rx = math.radians(20.0)
                w_ry = math.radians(8.0)
                w_rz = math.radians(18.0)
                w_sc = (1.06, 1.06, 0.92)
                ring_sc = 1.15
                streak_sc = 0.55
            else:
                t1 = ease_out_cubic(14, 34, f)
                t2 = smoothstep(34, 60, f)
                wy = lerp(-0.30, 0.30, t1) + lerp(0.0, 0.65, t2)
                wz = lerp(2.62, 3.52, t1) + lerp(0.0, 0.90, t2)
                wx = 0.06 * math.sin((f - 14) * 0.22)
                w_rx = math.radians(lerp(24.0, 14.0, t1) + 4.0 * math.sin(f * 0.28))
                w_ry = math.radians(6.5 * math.cos(f * 0.24))
                w_rz = math.radians(18.0 + 5.0 * math.sin(f * 0.20))
                st = math.exp(-(f - 14) * 0.35)
                w_sc = (1.0 - 0.08 * st, 1.0 - 0.08 * st, 1.0 + 0.14 * st)
                ring_sc = 1.0 + 0.22 * math.sin((f - 14) * 0.45)
                streak_sc = 1.0 + 0.18 * math.sin((f - 14) * 0.65)

            rotor_angle += math.radians(108.0)
            key_transform(wig['root'], f, loc=(wx, wy, wz), rot=(w_rx, w_ry, w_rz), scale=w_sc)
            key_transform(wig['copter']['rotor'], f, rot=(0.0, 0.0, rotor_angle))
            key_transform(wig['copter']['blur_disc'], f, scale=(1.0, 1.0, 1.0))
            key_transform(wig['rings'], f, loc=(0.0, 0.0, -0.29), scale=(ring_sc, ring_sc, 1.0))
            key_transform(wig['streaks'], f, loc=(0.0, 0.0, -0.34), scale=(1.0, 1.0, streak_sc))

    out_blend = BLEND_DIR / 'shot01_pov_wig.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 01 V4 NoDeadSky] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 8
    for qf in (6, 13, 28, 54):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)
    # Restore 100% full-HD settings before re-saving
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 32
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 01] QA frames complete!')


if __name__ == '__main__':
    build_scene()
