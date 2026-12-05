#!/usr/bin/env python3
"""Build EP07 Shot 04 V3 (Anti-15s-Dropoff High-Energy Cut!) — 0.6s Dizzy Plop -> 0.8s Tight Head Close-Up Dual-Rotor Snap
-> 3.8s Extreme 20mm Low-Angle Prandtl-Glauert White Mach Cone & Shattered Glass!
(`shot04_mach_boom.blend`, 156f = 5.20s @ 30fps).

Eliminates the 15s dead-air wobble & 13.8s static medium-shot fatigue:
- Beat 4A (`f  1..18`, 0.60s): Snappy plop bounce + brief spiral eyes & gold stars (ZERO dead pause!).
- Beat 4B (`f 19..42`, 0.80s): HARD CUT to tight 65mm head close-up! Grits teeth -> '咔哒!' snaps 2nd counter-rotating rotor!
- Beat 4C (`f 43..156`, 3.80s): HARD DROP to dramatic 20mm floor-level upward angle + dark-blue cyan/red crisis lighting!
  2-frame hit-stop flash (`f 56..57`) -> Crisp translucent WHITE Prandtl-Glauert Mach Vapor Cone + pure-white shock halos
  + shattered glass shards & concrete rubble blasting right past camera!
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
    hex_to_rgba,
    add_light,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    create_rooftop_stage,
    create_iron_helmet,
    create_coaxial_copter,
    create_swirl_eyes_overlay,
    create_dizzy_stars,
    create_mach_boom_fx,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot04_qa'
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


def setup_animated_crisis_world(scene):
    if not scene.world:
        scene.world = bpy.data.worlds.new('CrisisSkyWorld')
    w = scene.world
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(tc.outputs['Generated'], sep.inputs['Vector'])

    r_day = nodes.new('ShaderNodeValToRGB')
    r_day.color_ramp.elements[0].position = 0.0
    r_day.color_ramp.elements[0].color = hex_to_rgba('#A5CBE8', 1.0)
    r_day.color_ramp.elements[1].position = 0.45
    r_day.color_ramp.elements[1].color = hex_to_rgba('#3898F8', 1.0)
    links.new(sep.outputs['Z'], r_day.inputs['Fac'])

    r_night = nodes.new('ShaderNodeValToRGB')
    r_night.color_ramp.elements[0].position = 0.0
    r_night.color_ramp.elements[0].color = hex_to_rgba('#0D2448', 1.0)
    r_night.color_ramp.elements[1].position = 0.50
    r_night.color_ramp.elements[1].color = hex_to_rgba('#040D20', 1.0)
    links.new(sep.outputs['Z'], r_night.inputs['Fac'])

    mix_val = nodes.new('ShaderNodeValue')
    mix_val.name = 'CrisisMix'
    mix_val.outputs[0].default_value = 0.0

    mix_col = nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    links.new(mix_val.outputs[0], mix_col.inputs['Factor'])
    links.new(r_day.outputs['Color'], mix_col.inputs['A'])
    links.new(r_night.outputs['Color'], mix_col.inputs['B'])
    links.new(mix_col.outputs['Result'], bg.inputs['Color'])

    mr = nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 1.08
    mr.inputs['To Max'].default_value = 0.42
    links.new(mix_val.outputs[0], mr.inputs['Value'])
    links.new(mr.outputs['Result'], bg.inputs['Strength'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])
    return mix_val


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
        shutter=0.28,
        bloom_strength=0.20,
        bloom_threshold=1.12,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.14

    crisis_mix = setup_animated_crisis_world(sc)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('MachFX')
    col_cam = ensure_collection('CameraAndLights')

    create_rooftop_stage('RooftopS04', col=col_env, include_fg_rail=False)

    sun_key = add_light('SunKey', 'SUN', energy=3.7, color='#FFF6E5', loc=(5, -6, 11), rot=(math.radians(48), math.radians(-16), math.radians(28)), col=col_cam)
    sky_fill = add_light('SkyFill', 'AREA', energy=140.0, color='#CBE8FF', loc=(-3.0, -2.5, 4.2), rot=(math.radians(58), 0, math.radians(-35)), size=4.0, col=col_cam)
    rim_cyan = add_light('RimCyanL', 'AREA', energy=0.0, color='#00E5FF', loc=(-2.6, 0.2, 2.2), rot=(math.radians(78), 0, math.radians(-85)), size=2.4, col=col_cam)
    rim_red = add_light('RimRedR', 'AREA', energy=0.0, color='#FF2A44', loc=(2.6, 0.2, 2.2), rot=(math.radians(78), 0, math.radians(85)), size=2.4, col=col_cam)
    front_boom = add_light('FrontBoom', 'AREA', energy=0.0, color='#E0F2FE', loc=(0.0, -2.4, 2.6), rot=(math.radians(65), 0, 0), size=2.2, col=col_cam)

    xj = create_xiaojiu_v4('XJ', col=col_char)
    vis_tree(xj['hair_grp'], 1, False)
    helmet = create_iron_helmet('IronHelmetS04', col=col_char, parent=xj['head_squash'], loc=(0.0, 0.0, 0.235))
    vis_tree(helmet['copter']['root'], 1, False)
    coax = create_coaxial_copter('CoaxS04', scale=1.24, col=col_fx, parent=helmet['root'], loc=(0.0, 0.0, 0.325))

    swirl = create_swirl_eyes_overlay(xj['head_squash'], name='SwirlEyesS04', col=col_fx)
    stars = create_dizzy_stars('DizzyStarsS04', col=col_fx, parent=xj['head_squash'], loc=(0.0, 0.0, 0.56))
    boom_fx = create_mach_boom_fx('MachBoomFX', col=col_fx)

    cam_data = bpy.data.cameras.new('Cam_Shot04')
    cam_data.lens = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot04', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    lo_ang = 0.0
    hi_ang = 0.0

    for f in range(1, F_END + 1):
        # Lighting crossfade (`f 43..55`)
        t_cr = smoothstep(43, 55, f)
        crisis_mix.outputs[0].default_value = t_cr
        crisis_mix.outputs[0].keyframe_insert('default_value', frame=f)

        flash = 360.0 if f in (56, 57) else 0.0
        sun_key.data.energy = lerp(3.7, 0.45, t_cr)
        sky_fill.data.energy = lerp(140.0, 28.0, t_cr)
        rim_cyan.data.energy = lerp(0.0, 400.0, t_cr) + (80.0 * math.sin(f * 0.8) if f >= 58 else 0.0)
        rim_red.data.energy = lerp(0.0, 400.0, t_cr) + (80.0 * math.cos(f * 0.8) if f >= 58 else 0.0)
        front_boom.data.energy = lerp(0.0, 100.0, t_cr) + flash
        for lt in (sun_key, sky_fill, rim_cyan, rim_red, front_boom):
            lt.data.keyframe_insert('energy', frame=f)

        # ======================== 3 DISTINCT CAMERA SHOTS (NO STATIC MEDIUM-SHOT FATIGUE!) ========================
        if f <= 18:
            # Beat 4A (0.60s): Snappy 34mm drop-in bounce
            bump = -0.03 * math.exp(-(f - 6) * 0.45) * math.cos((f - 6) * 2.2) if f >= 6 else 0.0
            aim_cam(cam, (0.0, -2.50, 1.38 + bump), (0.0, 0.0, 1.25), roll_deg=0.0, lens=34.0, frame=f)
        elif f <= 42:
            # Beat 4B (0.80s): HARD CUT to tight 64mm head close-up for crisp dual-rotor '咔哒!' snap!
            aim_cam(cam, (0.28, -1.78, 1.72), (0.0, 0.0, 1.66), roll_deg=-2.5, lens=62.0, frame=f)
        else:
            # Beat 4C (3.80s): HARD DROP to EXTREME FLOOR-LEVEL 19mm UPWARD HERO ANGLE!
            t_cam = ease_out_cubic(43, 56, f)
            sh = 0.042 if f >= 58 else (0.015 * smoothstep(46, 56, f))
            sx = sh * math.sin(f * 3.8)
            sz = sh * math.cos(f * 4.4)
            c_loc = (lerp(-0.22, 0.12, smoothstep(58, 156, f)) + sx, lerp(-2.15, -1.92, t_cam), lerp(0.55, 0.34, t_cam) + sz)
            c_tgt = (0.0, 0.0, lerp(1.38, 1.32, t_cam))
            c_roll = (2.4 * math.sin(f * 3.0)) if f >= 58 else 0.0
            aim_cam(cam, c_loc, c_tgt, roll_deg=c_roll, lens=lerp(24.0, 19.0, t_cam), frame=f)

        # ======================== COAXIAL DUAL PROPELLER ========================
        show_hi = (f >= 23)
        vis_tree(coax['upper_grp'], f, show_hi)
        if show_hi:
            t_sn = ease_out_cubic(23, 29, f)
            key_transform(coax['upper_grp'], f, loc=(0.0, 0.0, lerp(0.55, 0.18, t_sn)))

        if f <= 12:
            lo_rate = lerp(65.0, 0.0, smoothstep(1, 12, f))
            hi_rate = 0.0
            b_sc = lerp(0.55, 0.01, smoothstep(1, 10, f))
        elif f <= 31:
            lo_rate = 0.0
            hi_rate = 0.0
            b_sc = 0.01
        else:
            t_rev = smoothstep(31, 56, f)
            lo_rate = lerp(24.0, 132.0, t_rev)
            hi_rate = -lo_rate
            b_sc = smoothstep(35, 52, f)

        lo_ang += math.radians(lo_rate)
        hi_ang += math.radians(hi_rate)
        key_transform(coax['rotor_lo'], f, rot=(0.0, 0.0, lo_ang))
        key_transform(coax['rotor_hi'], f, rot=(0.0, 0.0, hi_ang))
        key_transform(coax['blur_lo'], f, scale=(max(0.01, b_sc), max(0.01, b_sc), 1.0))
        key_transform(coax['blur_hi'], f, scale=(max(0.01, b_sc), max(0.01, b_sc), 1.0))

        # ======================== XIAOJIU ACTING ========================
        if f <= 18:
            # Beat 4A (0.60s): Plop & brief dizzy stars
            if f <= 6:
                t_f = smoothstep(1, 6, f)
                rz = lerp(0.55, 0.0, t_f * t_f)
                pel_z = 0.64
                wob = 0.0
            else:
                rz = 0.0
                d = f - 6
                bnc = math.exp(-d * 0.45) * math.cos(d * 1.6)
                pel_z = 0.64 - 0.08 * max(0.0, bnc)
                wob = math.sin(d * 0.65)
            key_transform(xj['root'], f, loc=(0.05 * wob, 0.0, rz), rot=(0, 0, 0))
            pose = {
                'pelvis_loc': (0.0, 0.0, pel_z),
                'pelvis': (0, 5 * wob, 0), 'torso': (5, 10 * wob, 0), 'chest': (0, 0, 0),
                'neck': (0, 0, 0), 'head': (6, -12 * wob, 8 * wob),
                'shoulder_L': (-18, -50, 0), 'elbow_L': (-22, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-18, 50, 0), 'elbow_R': (-22, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, -8, 0), 'knee_L': (8, 0, 0), 'foot_L': (-4, 0, 0),
                'hip_R': (0, 8, 0), 'knee_R': (8, 0, 0), 'foot_R': (-4, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='uhoh_o', mouth_scale=(1.1, 1.0, 0.85), eye_scale=0.01, brow_L=(0.02, 0.25), brow_R=(0.02, -0.25), sweat=1)
            vis_tree(swirl['root'], f, True)
            for si, sp in enumerate(swirl['spinners']):
                key_transform(sp, f, rot=(0.0, (1 if si == 0 else -1) * math.radians(f * 24.0), 0.0))
            vis_tree(stars['root'], f, True)
            key_transform(stars['root'], f, loc=(0.0, 0.0, 0.58), rot=(0.0, 0.0, math.radians(f * 22.0)))

        elif f <= 42:
            # Beat 4B (0.80s): Tight head close-up — snaps 2nd rotor on ('咔哒!') + smug grin!
            key_transform(xj['root'], f, loc=(0, 0, 0), rot=(0, 0, 0))
            vis_tree(swirl['root'], f, False)
            vis_tree(stars['root'], f, False)
            t_r = ease_out_cubic(20, 27, f) * (1.0 - smoothstep(32, 39, f))
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64),
                'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0), 'head': (0, 0, 0),
                'shoulder_L': (-10, -10, 0), 'elbow_L': (-15, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-10, -16, t_r), lerp(10, 152, t_r), 0),
                'elbow_R': (lerp(-15, 0, t_r), lerp(0, 50, t_r), 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, 0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='happy_open' if f >= 33 else 'grit_teeth', mouth_scale=(0.9, 1.0, 0.8), eye_scale=1.08, brow_L=(-0.01, -0.22), brow_R=(-0.01, 0.22), sweat=0)

        else:
            # Beat 4C (3.80s): Deep brace crouch + hands clamped over helmet ears as 2.6 Mach cone blasts!
            key_transform(xj['root'], f, loc=(0, 0, 0), rot=(0, 0, 0))
            vis_tree(swirl['root'], f, False)
            vis_tree(stars['root'], f, False)
            t_crh = ease_out_cubic(54, 64, f)
            vib = math.sin(f * 3.4) if f >= 58 else 0.0
            pose = {
                'pelvis_loc': (0.0, 0.0, lerp(0.64, 0.45, t_crh) + 0.012 * vib),
                'pelvis': (0, 0, 0), 'torso': (lerp(0, 16, t_crh), 0, 0), 'chest': (0, 0, 0),
                'neck': (0, 0, 0), 'head': (lerp(0, 8, t_crh), 2.5 * vib, 0),
                'shoulder_L': (lerp(-10, -28, t_crh), lerp(-12, -134, t_crh), 0),
                'elbow_L': (0, lerp(0, -68, t_crh), 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-10, -28, t_crh), lerp(12, 134, t_crh), 0),
                'elbow_R': (0, lerp(0, 68, t_crh), 0), 'hand_R': (0, 0, 0),
                'hip_L': (lerp(0, -48, t_crh), -10, 0), 'knee_L': (lerp(0, 74, t_crh), 0, 0), 'foot_L': (lerp(0, -24, t_crh), 0, 0),
                'hip_R': (lerp(0, -48, t_crh), 10, 0), 'knee_R': (lerp(0, 74, t_crh), 0, 0), 'foot_R': (lerp(0, -24, t_crh), 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='scream_huge', mouth_scale=(1.15, 1.0, 1.05), eye_scale=1.24, pupil_scale=0.68, brow_L=(0.025, 0.30), brow_R=(0.025, -0.30), sweat=2)

        # ======================== 2.6 MACH WHITE CONE + SHATTERED GLASS FX (`f 56..156`) ========================
        show_fx = (f >= 56)
        vis_tree(boom_fx['root'], f, show_fx)
        if show_fx:
            t_pop = ease_out_cubic(56, 65, f)
            pulse = 1.0 + 0.10 * math.sin((f - 56) * 0.85)
            key_transform(boom_fx['mach_grp'], f, loc=(0, 0, 1.56), rot=(0, 0, math.radians((f - 56) * 26.0)), scale=(t_pop * pulse, t_pop * pulse, t_pop))
            # Expanding white shockwave pulse cycle every 16 frames!
            sw_u = ((f - 56) % 16) / 16.0
            sw_sc = lerp(0.55, 1.85, sw_u) * t_pop
            key_transform(boom_fx['sonic_grp'], f, loc=(0, 0, 1.56), scale=(sw_sc, sw_sc, 1.0))
            key_transform(boom_fx['wind_grp'], f, loc=(0, 0, 0.0), rot=(0, 0, math.radians((f - 56) * 22.0)), scale=(t_pop, t_pop, t_pop))
            for ri, (rk, (rx, ry, rz)) in enumerate(boom_fx['rocks']):
                cyc = ((f - 56 + ri * 5) % 24) / 24.0
                mult = lerp(0.35, 2.35, cyc)
                key_transform(
                    rk, f,
                    loc=(rx * mult, ry * mult, max(0.05, rz + 0.50 * cyc - 0.35 * cyc * cyc)),
                    rot=(math.radians(f * (18 + ri * 4)), math.radians(f * (12 + ri * 3)), 0),
                    scale=(1.0, 1.0, 1.0),
                )

    out_blend = BLEND_DIR / 'shot04_mach_boom.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 04 V3 SnappyMach] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (10, 28, 72, 130):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 04 V3 SnappyMach] QA complete!')


if __name__ == '__main__':
    build_scene()
