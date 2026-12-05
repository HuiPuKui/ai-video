#!/usr/bin/env python3
"""Build EP07 Shot 03A — 280 RPM Counter-Torque Human Washing Machine (`shot03a_spin_washer.blend`, 144f = 4.80s @ 30fps).

Matches `shot_03.jpg` + V2.1 zero-gore Full-Wrap Iron Helmet continuity:
- `f   1..18`: Low 24mm hero shot on sunny rooftop. Xiaojiu wears full-wrap silver Iron Safety Helmet + red chin buckle
  + yellow Bamboo Copter. Flicks switch (`f 6`) -> blades roar clockwise (`+Z`) -> lifts 25cm off deck!
- `f  19..52`: Newton's 3rd Law strikes! Counter-torque twists Xiaojiu counter-clockwise (`-Z`) faster and faster,
  arms flung out centrifugally, eyes flipping to comic spinning spiral eyes (`蚊香眼`) + screaming mouth!
- `f  53..144`: Full 280 RPM washing-machine vortex! 4 translucent white tornado ribbons whirl around him while
  red hardcover book (`f 56..82`), cyan sports bottle (`f 80..108`), and green plastic stool (`f 104..136`)
  whip straight past the bottom foreground lens!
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
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    setup_sunny_sky_world,
    create_rooftop_stage,
    create_iron_helmet,
    create_swirl_eyes_overlay,
    create_vortex_ribbons,
    create_rooftop_flying_props,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot03a_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 144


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


def aim_cam(cam, loc, target, roll_deg=0.0, lens=24.0, frame=1):
    dx = target[0] - loc[0]
    dy = target[1] - loc[1]
    dz = target[2] - loc[2]
    horiz = math.hypot(dx, dy) + 1e-8
    yaw = -math.atan2(dx, dy)
    pitch = math.atan2(dz, horiz)
    cam.location = loc
    cam.rotation_euler = Euler((math.pi * 0.5 + pitch, math.radians(roll_deg), yaw), 'XYZ')
    cam.keyframe_insert(data_path='location', frame=frame)
    cam.keyframe_insert(data_path='rotation_euler', frame=frame)
    cam.data.lens = lens
    cam.data.keyframe_insert(data_path='lens', frame=frame)


def build_scene():
    clear_scene()
    sc = bpy.context.scene
    configure_eevee_studio(
        sc,
        res_x=1080,
        res_y=1920,
        fps=30,
        samples=24,
        motion_blur=True,
        shutter=0.35,
        bloom_strength=0.14,
        bloom_threshold=1.25,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.18

    setup_sunny_sky_world(sc, zenith='#3898F8', horizon='#C2E6FF', ground='#94B5D4', strength=1.10)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('HeroProps')
    col_cam = ensure_collection('CameraAndLights')

    create_rooftop_stage('RooftopS03A', col=col_env, include_fg_rail=False)

    add_light('SunKey', 'SUN', energy=3.7, color='#FFF6E5', loc=(5, -6, 11), rot=(math.radians(48), math.radians(-16), math.radians(28)), col=col_cam)
    add_light('SkyFill', 'AREA', energy=145.0, color='#CBE8FF', loc=(-3.2, -2.5, 4.2), rot=(math.radians(58), 0, math.radians(-35)), size=4.0, col=col_cam)
    add_light('RimBack', 'AREA', energy=130.0, color='#FFFFFF', loc=(2.4, 3.6, 4.8), rot=(math.radians(116), 0, math.radians(146)), size=3.2, col=col_cam)

    # Xiaojiu wearing Full-Wrap Iron Helmet + Chin Strap + Bamboo Copter (hair hidden!)
    xj = create_xiaojiu_v4('XJ', col=col_char)
    vis_tree(xj['hair_grp'], 1, False)
    helmet = create_iron_helmet('IronHelmetS03', col=col_fx, parent=xj['head_squash'], loc=(0.0, 0.0, 0.235))
    swirl = create_swirl_eyes_overlay(xj['head_squash'], name='SwirlEyes', col=col_fx)

    # 4 Swirling Tornado Wind Ribbons around Xiaojiu
    vortex = create_vortex_ribbons('VortexS03', col=col_fx)

    # Iconic flying props from shot_03.jpg: Red Book, Cyan Bottle, Green Stool!
    fprops = create_rooftop_flying_props('FlyPropsS03', col=col_fx)

    # Low 24mm dramatic upward camera!
    cam_data = bpy.data.cameras.new('Cam_Shot03A')
    cam_data.lens = 24.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot03A', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    body_spin = 0.0
    blade_spin = 0.0

    for f in range(1, F_END + 1):
        # --- Spin dynamics: Blades spin CLOCKWISE (+Z), Xiaojiu counter-spins (-Z) ---
        if f < 6:
            blade_rate = 12.0
            body_rate = 0.0
            hover_z = 0.0
        elif f <= 20:
            t = smoothstep(6, 20, f)
            blade_rate = lerp(12.0, 95.0, t)
            body_rate = lerp(0.0, -8.0, smoothstep(12, 20, f))
            hover_z = lerp(0.0, 0.36, ease_out_cubic(10, 22, f))
        else:
            t_rpm = smoothstep(20, 68, f)
            blade_rate = 115.0
            # Accelerates briskly to dramatic washing-machine speed!
            body_rate = lerp(-8.0, -42.0, t_rpm)
            hover_z = 0.36 + 0.06 * math.sin(f * 0.22)

        blade_spin += math.radians(blade_rate)
        body_spin += math.radians(body_rate)

        # Slight orbital wobble at peak RPM
        wob_r = 0.05 * smoothstep(24, 65, f)
        xj_x = wob_r * math.cos(f * 0.38)
        xj_y = wob_r * math.sin(f * 0.38)
        key_transform(xj['root'], f, loc=(xj_x, xj_y, hover_z), rot=(0.0, 0.0, body_spin))

        # Rotor spins opposite to body in world space (even faster relative to helmet!)
        key_transform(helmet['copter']['rotor'], f, rot=(0.0, 0.0, blade_spin - body_spin))
        b_sc = smoothstep(8, 22, f)
        key_transform(helmet['copter']['blur_disc'], f, scale=(max(0.01, b_sc), max(0.01, b_sc), 1.0))

        # --- Low 24mm Orbit Camera + Wind Shake ---
        orb_deg = lerp(-10.0, 20.0, smoothstep(18, 144, f))
        orb_rad = math.radians(orb_deg)
        cam_dist = lerp(2.45, 2.75, smoothstep(10, 55, f))
        shake = 0.024 * smoothstep(28, 70, f)
        cx = cam_dist * math.sin(orb_rad) + shake * math.sin(f * 3.1)
        cy = -cam_dist * math.cos(orb_rad) + shake * math.cos(f * 2.7)
        cz = lerp(0.88, 0.72, smoothstep(10, 55, f)) + shake * math.sin(f * 3.7)
        aim_cam(cam, (cx, cy, cz), (0.0, 0.0, 1.25 + hover_z * 0.55), roll_deg=1.6 * smoothstep(30, 80, f) * math.sin(f * 0.45), lens=24.0, frame=f)

        # --- Xiaojiu Pose & Expressions ---
        t_flail = smoothstep(18, 42, f)
        if f <= 16:
            # Right hand flicks helmet switch (`f 1..12`), then drops as liftoff begins!
            t_sw = 1.0 - smoothstep(8, 16, f)
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64),
                'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0), 'head': (0, 0, 0),
                'shoulder_L': (-10, -8, 0), 'elbow_L': (-14, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-10, -15, t_sw), lerp(8, 154, t_sw), 0),
                'elbow_R': (lerp(-14, 0, t_sw), lerp(0, 52, t_sw), 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, 0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='evil_smirk' if f < 14 else 'uhoh_o', eye_scale=1.08, brow_L=(0.015, 0.14), brow_R=(-0.005, -0.16), sweat=0)
            vis_tree(swirl['root'], f, False)
        else:
            # Centrifugal outward arms + dangling kicking legs + SWIRLY DIZZY EYES!
            kick = 14.0 * math.sin(f * 0.65)
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64),
                'pelvis': (0, 0, 0), 'torso': (-4 * t_flail, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0), 'head': (4 * t_flail, 0, 0),
                'shoulder_L': (-12 * t_flail, lerp(-8, -74, t_flail), 0),
                'elbow_L': (-12, -14 * t_flail, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-12 * t_flail, lerp(8, 74, t_flail), 0),
                'elbow_R': (-12, 14 * t_flail, 0), 'hand_R': (0, 0, 0),
                'hip_L': (kick * t_flail, -16 * t_flail, 0), 'knee_L': (16 * t_flail, 0, 0), 'foot_L': (12 * t_flail, 0, 0),
                'hip_R': (-kick * t_flail, 16 * t_flail, 0), 'knee_R': (16 * t_flail, 0, 0), 'foot_R': (12 * t_flail, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            use_swirl = (f >= 30)
            set_face_v4(
                xj, f,
                mouth='scream_huge',
                mouth_scale=(1.02, 1.0, 1.05),
                eye_scale=0.01 if use_swirl else 1.20,
                brow_L=(0.025, 0.22),
                brow_R=(0.025, -0.22),
                sweat=2 if f < 45 else 0,
            )
            vis_tree(swirl['root'], f, use_swirl)
            if use_swirl:
                for si, sp in enumerate(swirl['spinners']):
                    key_transform(sp, f, rot=(0.0, (1 if si == 0 else -1) * math.radians(f * 26.0), 0.0))

        # --- Swirling White Tornado Ribbons (fade/scale in f 26..144) ---
        show_v = (f >= 26)
        vis_tree(vortex['root'], f, show_v)
        if show_v:
            v_sc = ease_out_cubic(26, 46, f)
            key_transform(vortex['root'], f, loc=(0.0, 0.0, hover_z), scale=(v_sc, v_sc, v_sc))
            for bi, band in enumerate(vortex['bands']):
                b_ang = -math.radians((f - 26) * (34.0 + bi * 7.0)) + bi * 1.5
                key_transform(band, f, rot=(0.10 * math.sin(f * 0.2 + bi), 0.0, b_ang))

        # --- Foreground Flying Rooftop Props (Red Book, Cyan Bottle, Green Stool!) ---
        # 1. Red Hardcover Book: sits on rooftop edge f 1..54, then whips past left-bottom foreground f 55..84!
        if f < 55:
            key_transform(fprops['book'], f, loc=(-1.35, 0.65, 0.03), rot=(0, 0, 0.35))
            vis_tree(fprops['book'], f, True)
        elif f <= 86:
            tb = smoothstep(55, 86, f)
            key_transform(
                fprops['book'], f,
                loc=(lerp(-1.35, -0.58, tb), lerp(0.65, -2.15, tb), lerp(0.03, 0.72, tb) + 0.35 * math.sin(tb * math.pi)),
                rot=(tb * 8.5, tb * 6.2, tb * 10.0),
            )
            vis_tree(fprops['book'], f, True)
        else:
            vis_tree(fprops['book'], f, False)

        # 2. Cyan Water Bottle: whips past right foreground f 78..110!
        if f < 78:
            key_transform(fprops['bottle'], f, loc=(1.45, 0.85, 0.12), rot=(0, 0, 0))
            vis_tree(fprops['bottle'], f, True)
        elif f <= 112:
            tb = smoothstep(78, 112, f)
            key_transform(
                fprops['bottle'], f,
                loc=(lerp(1.45, 0.62, tb), lerp(0.85, -2.05, tb), lerp(0.12, 0.95, tb) + 0.32 * math.sin(tb * math.pi)),
                rot=(tb * 11.0, tb * 5.0, -tb * 9.0),
            )
            vis_tree(fprops['bottle'], f, True)
        else:
            vis_tree(fprops['bottle'], f, False)

        # 3. Green Plastic Stool: tumbles across bottom-right foreground f 102..140!
        if f < 102:
            key_transform(fprops['stool'], f, loc=(1.65, -0.35, 0.18), rot=(0, 0, 0.2))
            vis_tree(fprops['stool'], f, True)
        elif f <= 142:
            tb = smoothstep(102, 142, f)
            key_transform(
                fprops['stool'], f,
                loc=(lerp(1.65, 0.45, tb), lerp(-0.35, -2.25, tb), lerp(0.18, 0.52, tb) + 0.45 * math.sin(tb * math.pi)),
                rot=(tb * 7.2, -tb * 9.5, tb * 6.0),
            )
            vis_tree(fprops['stool'], f, True)
        else:
            vis_tree(fprops['stool'], f, False)

    out_blend = BLEND_DIR / 'shot03a_spin_washer.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 03A] Saved {out_blend}')

    # Fast 4-sample QA stills (360x640, raytracing OFF) -> finishes in ~2s!
    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (12, 42, 76, 122):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    # Restore full HD settings in saved .blend!
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 03A] QA complete!')


if __name__ == '__main__':
    build_scene()
