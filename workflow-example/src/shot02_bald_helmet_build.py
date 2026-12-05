#!/usr/bin/env python3
"""Build EP07 Shot 02 — Bald Shock + 20 atm Crown Pull + Full-Wrap Iron Helmet Lock-On
(`shot02_bald_helmet.blend`, 156f = 5.20s @ 30fps, Global `f 79..234`).

Zero-gore toy comedy choreography matching `shot_02.jpg` + V2.1 script:
- Beat 2A (`f  1..48`, 2.6–4.2s): 50mm front medium close-up with shallow-DOF foreground silver railing.
  Xiaojiu stands completely BALD (glossy peach dome!), huge shocked eyes gazing UP & scream mouth,
  watching his dark hair wig + ahoge + yellow Bamboo Copter rocket into the sunny blue sky!
- Beat 2B (`f 49..96`, 4.2–5.8s): Snappy Crash Zoom (`50mm -> 68mm`) onto his bald crown; glowing red `2cm`
  tension ring pulses on top of his head (`20倍大气压`), both hands frantically pat his smooth bald dome
  in disbelief ('我头发呢?!') with sweat drops popping!
- Beat 2C (`f 97..156`, 5.8–7.8s): Camera pulls cleanly back (`68mm -> 44mm`); expression flips to stubborn
  gritted-teeth determination (`grit_teeth`). Both hands hoist a cute full-wrap brushed-silver Iron Safety
  Helmet (with yellow Bamboo Copter bolted on top) and SLAM it onto his head (`f 128` 2-frame hit-stop +
  squash bounce!), then SNAP the red chin-strap buckle shut (`f 140` gold spark pop!) and flash a sly smirk
  reaching up to flick the switch!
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
    make_mat,
    make_empty,
    make_torus_arc,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    setup_sunny_sky_world,
    create_rooftop_stage,
    create_flying_wig_unit,
    create_iron_helmet,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot02_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 156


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


def lerp3(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def aim_cam(cam, loc, target, roll_deg=0.0, lens=50.0, frame=1):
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
        samples=32,
        motion_blur=True,
        shutter=0.30,
        bloom_strength=0.14,
        bloom_threshold=1.25,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.18

    setup_sunny_sky_world(sc, zenith='#3A98F8', horizon='#C2E6FF', ground='#94B5D4', strength=1.10)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('HeroProps')
    col_cam = ensure_collection('CameraAndLights')

    # Rooftop stage with foreground silver safety railing bar (blurred across bottom foreground like shot_02.jpg!)
    stage = create_rooftop_stage('RooftopS02', col=col_env, include_fg_rail=True)
    stage['fg_rail'].location = (0.0, -1.55, 0.98)

    # Crisp bright daylight 3-point lighting
    add_light('SunKey', 'SUN', energy=3.7, color='#FFF6E5', loc=(5, -6, 11), rot=(math.radians(48), math.radians(-16), math.radians(28)), col=col_cam)
    add_light('SkyFill', 'AREA', energy=145.0, color='#CBE8FF', loc=(-3.2, -2.5, 4.2), rot=(math.radians(58), 0, math.radians(-35)), size=4.0, col=col_cam)
    add_light('RimBack', 'AREA', energy=130.0, color='#FFFFFF', loc=(2.4, 3.6, 4.8), rot=(math.radians(116), 0, math.radians(146)), size=3.2, col=col_cam)

    # Xiaojiu standing at center rooftop facing camera (-Y), completely BALD (hair_grp hidden!)
    xj = create_xiaojiu_v4('XJ', col=col_char)
    xj['root'].location = (0.0, 0.30, 0.0)
    vis_tree(xj['hair_grp'], 1, False)  # Hair already flew off!

    # Detached Flying Wig + Bamboo Copter shooting straight up above his shiny bald head!
    wig = create_flying_wig_unit('FlyingWigS02', col=col_fx)

    # Glowing Red 2cm Crown Suction Stress Ring (for Beat 2B `20倍大气压` visual cue!)
    m_red = make_mat('CrownStressRed', '#FF3B4E', roughness=0.2, emission='#FF3B4E', emission_strength=4.5, alpha=0.92)
    crown_ring = make_empty('CrownStressRing', (0, 0, 0.49), parent=xj['head_squash'], col=col_fx)
    r1 = make_torus_arc('CRing_Out', 0.145, 0.014, 0, math.pi * 2.0, major_seg=32, loc=(0, 0, 0.02), mat=m_red, parent=crown_ring, col=col_fx)
    r2 = make_torus_arc('CRing_In', 0.082, 0.011, 0, math.pi * 2.0, major_seg=28, loc=(0, 0, 0.06), mat=m_red, parent=crown_ring, col=col_fx)
    r1.visible_shadow = False
    r2.visible_shadow = False

    # Cute Full-Wrap Silver Iron Safety Helmet + Chin Strap + mounted Bamboo Copter (parented to head_squash so once worn it locks 1:1!)
    helmet = create_iron_helmet('IronHelmet', col=col_fx, parent=xj['head_squash'], loc=(0.0, 0.0, 0.235))

    # Bright gold buckle-lock spark ring at chin buckle (`f 139..145`)
    m_spark = make_mat('BuckleSparkGold', '#FDE047', roughness=0.15, emission='#FDE047', emission_strength=6.0, alpha=0.92)
    spark_ring = make_torus_arc('BuckleSpark', 0.11, 0.014, 0, math.pi * 2.0, major_seg=28, loc=(0, -0.24, -0.01), rot=(math.pi * 0.5, 0, 0), mat=m_spark, parent=xj['head_squash'], col=col_fx)
    spark_ring.visible_shadow = False

    # Camera with creamy shallow DOF focused on Xiaojiu (so foreground railing blurs naturally like shot_02.jpg!)
    cam_data = bpy.data.cameras.new('Cam_Shot02')
    cam_data.lens = 50.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 2.95
    cam_data.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new('Cam_Shot02', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    wig_rotor_ang = 0.0
    helm_rotor_ang = 0.0

    for f in range(1, F_END + 1):
        # ======================== CAMERA CHOREOGRAPHY ========================
        if f <= 48:
            # Beat 2A: Crisp 46mm front shot matching shot_02.jpg (bald head + ENTIRE yellow bamboo copter + blurred fg railing!)
            t_b = smoothstep(1, 48, f)
            c_loc = (0.0, lerp(-3.05, -2.92, t_b), lerp(1.56, 1.58, t_b))
            c_tgt = (0.0, 0.30, lerp(1.66, 1.62, t_b))
            c_lens = 46.0
            f_dist = 3.28
            c_roll = 0.0
        elif f <= 96:
            # Beat 2B: Snappy Crash Zoom (`46mm -> 64mm`) onto shiny bald crown + frantic patting!
            t_cz = ease_out_cubic(49, 57, f)
            c_loc = (0.0, lerp(-2.92, -2.42, t_cz), lerp(1.58, 1.64, t_cz))
            c_tgt = (0.0, 0.30, lerp(1.62, 1.58, t_cz))
            c_lens = lerp(46.0, 64.0, t_cz)
            f_dist = lerp(3.28, 2.72, t_cz)
            c_roll = 0.6 * math.sin(f * 0.6) if f >= 58 else 0.0
        else:
            # Beat 2C: Pull back (`64mm -> 42mm`) for Iron Helmet slam + chin strap snap + sly switch reach!
            t_pb = ease_out_cubic(97, 108, f)
            # Tiny camera bump on helmet slam (`f 128..134`)
            bump_z = 0.0
            if 128 <= f <= 135:
                bump_z = -0.035 * math.exp(-(f - 128) * 0.45) * math.cos((f - 128) * 2.4)
            c_loc = (0.0, lerp(-2.42, -2.85, t_pb), lerp(1.64, 1.52, t_pb) + bump_z)
            c_tgt = (0.0, 0.30, lerp(1.58, 1.54, t_pb))
            c_lens = lerp(64.0, 42.0, t_pb)
            f_dist = lerp(2.72, 3.15, t_pb)
            c_roll = 0.0

        aim_cam(cam, c_loc, c_tgt, roll_deg=c_roll, lens=c_lens, frame=f)
        cam.data.dof.focus_distance = f_dist
        cam.data.dof.keyframe_insert(data_path='focus_distance', frame=f)

        # ======================== FLYING WIG (Beat 2A) ========================
        show_wig = (f <= 48)
        vis_tree(wig['root'], f, show_wig)
        if show_wig:
            # f 1..18: sits squarely in upper third above bald head with FULL yellow copter visible (shot_02.jpg!), then rockets out top!
            t_rise1 = ease_out_cubic(1, 16, f)
            t_rise2 = smoothstep(18, 46, f)
            wz = lerp(1.88, 2.08, t_rise1) + lerp(0.0, 2.35, t_rise2)
            wx = 0.03 * math.sin(f * 0.45)
            w_rot = (math.radians(-6.0 + 4.0 * math.sin(f * 0.35)), math.radians(4.0 * math.cos(f * 0.3)), 0.0)
            wig_rotor_ang += math.radians(105.0)
            key_transform(wig['root'], f, loc=(wx, 0.30, wz), rot=w_rot, scale=(0.95, 0.95, 0.95))
            key_transform(wig['copter']['rotor'], f, rot=(0.0, 0.0, wig_rotor_ang))
            key_transform(wig['copter']['blur_disc'], f, scale=(1.0, 1.0, 1.0))
            vis_tree(wig['rings'], f, False)
            key_transform(wig['streaks'], f, loc=(0, 0, -0.32), scale=(1.0, 1.0, 0.72))

        # ======================== CROWN RED STRESS RING (Hidden in V3 for cleaner visual read!) ========================
        vis_tree(crown_ring, f, False)

        # ======================== FULL-WRAP IRON HELMET (Beat 2C) ========================
        show_helmet = (f >= 108)
        vis_tree(helmet['root'], f, show_helmet)
        if show_helmet:
            if f <= 127:
                # Lifted up from lower-front and arcs cleanly down onto Xiaojiu's bald head!
                t_lift = smoothstep(108, 118, f)
                t_drop = ease_out_cubic(118, 128, f)
                if f <= 118:
                    h_loc = (0.0, lerp(-0.52, -0.20, t_lift), lerp(-0.35, 0.86, t_lift))
                    h_rot = (math.radians(lerp(24, -10, t_lift)), 0.0, 0.0)
                else:
                    h_loc = (0.0, lerp(-0.20, 0.0, t_drop), lerp(0.86, 0.235, t_drop))
                    h_rot = (math.radians(lerp(-10, 0.0, t_drop)), 0.0, 0.0)
                # Chin strap hidden until slammed on head & buckled!
                vis_tree(helmet['strap'], f, False)
            else:
                # Seated solidly on head!
                h_loc = (0.0, 0.0, 0.235)
                h_rot = (0.0, 0.0, 0.0)
                vis_tree(helmet['strap'], f, f >= 136)
                if f >= 136:
                    t_st = ease_out_cubic(136, 141, f)
                    key_transform(helmet['strap'], f, loc=(0, 0, lerp(-0.08, 0.0, t_st)), scale=(1.0, 1.0, lerp(0.6, 1.0, t_st)))

            key_transform(helmet['root'], f, loc=h_loc, rot=h_rot)
            # Spin top Bamboo Copter blades on final cliffhanger frames (`f 149..156`)!
            if f >= 149:
                helm_rotor_ang += math.radians((f - 148) * 18.0)
                blur_s = smoothstep(150, 156, f)
            else:
                blur_s = 0.01
            key_transform(helmet['copter']['rotor'], f, rot=(0.0, 0.0, helm_rotor_ang))
            key_transform(helmet['copter']['blur_disc'], f, scale=(max(0.01, blur_s), max(0.01, blur_s), 1.0))

        # Buckle lock gold spark (`f 140..146`)
        show_spark = (140 <= f <= 146)
        vis_tree(spark_ring, f, show_spark)
        if show_spark:
            t_sp = (f - 140) / 6.0
            sp_sc = lerp(0.35, 1.85, t_sp)
            key_transform(spark_ring, f, loc=(0.0, -0.25, -0.01), rot=(math.pi * 0.5, 0, 0), scale=(sp_sc, sp_sc, sp_sc))

        # ======================== XIAOJIU BODY & FACE ACTING ========================
        if f <= 48:
            # Beat 2A: Frozen shock gazing straight up at flying hair (exact shot_02.jpg!)
            recoil = math.exp(-(f - 1) * 0.28)
            head_sq = (1.0 + 0.05 * recoil, 1.0 + 0.05 * recoil, 1.0 - 0.07 * recoil)
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64 - 0.025 * recoil),
                'pelvis': (0, 0, 0),
                'torso': (lerp(-4, -2, smoothstep(1, 20, f)), 0, 0),
                'chest': (0, 0, 0),
                'neck': (lerp(10, 6, smoothstep(1, 40, f)), 0, 0),
                'head': (lerp(12, 8, smoothstep(1, 40, f)), 0, 0),
                'shoulder_L': (8, 0, 14),
                'elbow_L': (-18, 0, 0),
                'hand_L': (0, 0, 0),
                'shoulder_R': (8, 0, -14),
                'elbow_R': (-18, 0, 0),
                'hand_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(
                xj, f,
                mouth='scream_huge',
                mouth_scale=(0.86, 1.0, 0.96),
                eye_scale=1.22,
                pupil_scale=0.92,
                gaze=(0.0, 0.022),
                brow_L=(0.028, 0.16),
                brow_R=(0.028, -0.16),
                head_squash=head_sq,
                sweat=1 if f >= 24 else 0,
                blush_scale=0.85,
            )

        elif f <= 96:
            # Beat 2B: Mathematically verified FK! Arms arc cleanly OUTSIDE head so both hands visibly pat top of bald dome!
            t_raise = ease_out_cubic(49, 60, f)
            pat = math.sin((f - 60) * 0.72) if f >= 60 else 0.0
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64),
                'pelvis': (0, 0, 0),
                'torso': (-2, 0, 3.0 * pat),
                'chest': (0, 0, 2.0 * pat),
                'neck': (2, 0, 0),
                'head': (lerp(8, -2, t_raise), 4.0 * pat, -5.0 * pat),
                'shoulder_L': (lerp(-8, -22, t_raise), lerp(0, -148, t_raise) - 10 * pat, 0),
                'elbow_L': (lerp(-14, 0, t_raise), lerp(0, -52, t_raise) - 12 * pat, 0),
                'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-8, -22, t_raise), lerp(0, 148, t_raise) - 10 * pat, 0),
                'elbow_R': (lerp(-14, 0, t_raise), lerp(0, 52, t_raise) - 12 * pat, 0),
                'hand_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(
                xj, f,
                mouth='scream_huge' if f >= 66 else 'uhoh_o',
                mouth_scale=(0.95, 1.0, 0.98) if f >= 66 else (1.15, 1.0, 1.15),
                eye_scale=1.18,
                pupil_scale=0.84,
                gaze=(0.012 * pat, 0.012),
                brow_L=(0.022, 0.24),
                brow_R=(0.022, -0.24),
                head_squash=(1.0, 1.0, 1.0),
                sweat=2,
                blush_scale=0.9,
            )

        else:
            # Beat 2C: Determined gritted teeth -> hoist & SLAM Iron Helmet -> buckle chin strap -> sly switch flick!
            if f <= 108:
                t = smoothstep(97, 108, f)
                sh_x = lerp(-22, -45, t)
                sh_y = lerp(-148, -32, t)
                el_x = lerp(0, -30, t)
                el_y = lerp(-52, 18, t)
                head_rx = lerp(-2, -6, t)
                head_sq = (1.0, 1.0, 1.0)
                pel_z = 0.64
            elif f <= 127:
                # Hoist helmet (`f 109..118`) with hands gripping left/right helmet sides, then SLAM onto head (`f 119..127`)!
                if f <= 118:
                    t = smoothstep(109, 118, f)
                    sh_x = lerp(-45, -18, t)
                    sh_y = lerp(-32, -152, t)
                    el_x = lerp(-30, 0, t)
                    el_y = lerp(18, -32, t)
                    head_rx = lerp(-6, 6, t)
                else:
                    t = ease_out_cubic(118, 127, f)
                    sh_x = lerp(-18, -22, t)
                    sh_y = lerp(-152, -125, t)
                    el_x = 0.0
                    el_y = lerp(-32, -75, t)
                    head_rx = lerp(6, -4, t)
                head_sq = (1.0, 1.0, 1.0)
                pel_z = 0.64
            elif f <= 135:
                # SLAM IMPACT! 2-frame hit-stop squash bounce on head & knees!
                d = f - 128
                sq = math.exp(-d * 0.42) * math.cos(d * 1.45)
                head_sq = (1.0 + 0.08 * sq, 1.0 + 0.08 * sq, 1.0 - 0.11 * sq)
                pel_z = 0.64 - 0.045 * max(0.0, sq)
                sh_x, sh_y, el_x, el_y = -22, -122, 0.0, -76
                head_rx = -4
            elif f <= 146:
                # Both hands neatly come forward to SNAP red buckle right under chin (`Z=1.24, Y=-0.26, X=±0.10`)!
                t = smoothstep(135, 141, f)
                sh_x = lerp(-22, -96, t)
                sh_y = lerp(-122, -26, t)
                el_x = lerp(0, -10, t)
                el_y = lerp(-76, 82, t)
                head_rx = lerp(-4, 6, t)
                head_sq = (1.0, 1.0, 1.0)
                pel_z = 0.64
            else:
                # Confident sly smirk! Left arm drops casually, right arm reaches UP to Bamboo Copter switch!
                t = ease_out_cubic(146, 155, f)
                sh_x = lerp(-96, -8, t)
                sh_y = lerp(-26, -6, t)
                el_x = lerp(-10, -14, t)
                el_y = lerp(82, 0, t)
                head_rx = lerp(6, 2, t)
                head_sq = (1.0, 1.0, 1.0)
                pel_z = 0.64

            # Right arm mirrors L (`sh_y = -sh_y, el_y = -el_y`), EXCEPT at f >= 147 reaches UP to helmet switch!
            if f >= 147:
                t_sw = ease_out_cubic(146, 154, f)
                r_sh_x = lerp(-96, -15, t_sw)
                r_sh_y = lerp(26, 154, t_sw)
                r_el_x = lerp(-10, 0, t_sw)
                r_el_y = lerp(-82, 52, t_sw)
            else:
                r_sh_x, r_sh_y, r_el_x, r_el_y = sh_x, -sh_y, el_x, -el_y

            pose = {
                'pelvis_loc': (0.0, 0.0, pel_z),
                'pelvis': (0, 0, 0),
                'torso': (2 if f >= 147 else 0, 0, 0),
                'chest': (0, 0, 0),
                'neck': (0, 0, 0),
                'head': (head_rx, 0, -4 if f >= 147 else 0),
                'shoulder_L': (sh_x, sh_y, 0),
                'elbow_L': (el_x, el_y, 0),
                'hand_L': (0, 0, 0),
                'shoulder_R': (r_sh_x, r_sh_y, 0),
                'elbow_R': (r_el_x, r_el_y, 0),
                'hand_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)

            if f < 145:
                # Fierce stubborn gritted teeth!
                set_face_v4(
                    xj, f,
                    mouth='grit_teeth',
                    mouth_scale=(1.05, 1.0, 1.05),
                    eye_scale=1.02,
                    eye_squint_z=0.84,
                    pupil_scale=1.0,
                    gaze=(0.0, 0.0),
                    brow_L=(-0.014, -0.32),
                    brow_R=(-0.014, 0.32),
                    head_squash=head_sq,
                    sweat=0,
                    blush_scale=0.65,
                )
            else:
                # Confident sly smirk ('这下稳了吧!')
                set_face_v4(
                    xj, f,
                    mouth='evil_smirk',
                    mouth_scale=(1.12, 1.0, 1.12),
                    eye_scale=1.06,
                    eye_squint_z=0.90,
                    pupil_scale=1.02,
                    gaze=(-0.008, 0.006),
                    brow_L=(0.018, 0.14),
                    brow_R=(-0.008, -0.18),
                    head_squash=head_sq,
                    sweat=0,
                    blush_scale=0.95,
                )

    out_blend = BLEND_DIR / 'shot02_bald_helmet.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 02] Saved {out_blend}')

    # Render 5 fast QA keyframes (540x960) to verify all beats visually!
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    for qf in (12, 68, 120, 141, 152):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)
    # Restore 100% full-HD settings before re-saving
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 32
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 02] QA frames complete!')


if __name__ == '__main__':
    build_scene()
