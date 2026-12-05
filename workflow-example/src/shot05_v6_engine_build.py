#!/usr/bin/env python3
"""Build EP07 Shot 05 V3 (Q-Version Red Family SUV Slam!) — 2.40s Punchy Impact Cut!
(`shot05_v6_engine.blend`, 72f = 2.40s @ 30fps).

Replaces the abstract red engine block & 5.2s static drag with an INSTANT 0.5-SECOND VISUAL PUNCHLINE:
- Dramatic 20mm low-angle dusk-crisis rooftop shot (smoothly bridges Shot 04 dark crisis -> Shot 06 night blackout!).
- `f  1..11`: An adorable, instantly recognizable **Q-Version Red Family SUV** (headlights blazing, 4 spinning tires,
  silver roof rack, twin flaming exhaust pipes!) plummets from the sky and SLAMS straight onto Xiaojiu's helmet shaft!
- `f 12..13`: 2-frame HIT-STOP IMPACT! 7 jagged concrete cracks explode outward across the rooftop floor!
- `f 14..72`: Xiaojiu is squashed wide-stance beneath the full roaring Q-SUV while all 4 tires spin wildly in midair
  and twin rear exhausts blast orange turbo flames ('悬停=头顶一台 SUV 地板油！')!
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
    create_q_suv_car,
    create_floor_cracks,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot05_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 72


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


def aim_cam(cam, loc, target, roll_deg=0.0, lens=22.0, frame=1):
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


def setup_overdrive_dusk_world(scene):
    """Deep slate-indigo + warm amber-orange dusk horizon — bridges Shot 04 dark blue -> Shot 06 night seamlessly!"""
    if not scene.world:
        scene.world = bpy.data.worlds.new('OverdriveDuskWorld')
    w = scene.world
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.85

    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex_to_rgba('#F97316', 1.0)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = hex_to_rgba('#172554', 1.0)
    em = ramp.color_ramp.elements.new(0.14)
    em.color = hex_to_rgba('#4338CA', 1.0)

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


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
        shutter=0.25,
        bloom_strength=0.20,
        bloom_threshold=1.15,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.10

    setup_overdrive_dusk_world(sc)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('SUVProps')
    col_cam = ensure_collection('CameraAndLights')

    stage = create_rooftop_stage('RooftopS05', col=col_env, include_fg_rail=False)
    for cl in stage['clouds']:
        vis_tree(cl, 1, False)

    add_light('DuskSun', 'SUN', energy=3.2, color='#FFD1A0', loc=(-6, -5, 10), rot=(math.radians(52), math.radians(-18), math.radians(32)), col=col_cam)
    add_light('CoolFill', 'AREA', energy=120.0, color='#93C5FD', loc=(3.0, -2.5, 4.0), rot=(math.radians(58), 0, math.radians(35)), size=4.0, col=col_cam)
    flame_lt = add_light('TurboGlow', 'POINT', energy=0.0, color='#FF7A1A', loc=(0.0, -0.5, 2.0), col=col_cam)

    # Xiaojiu wearing Full-Wrap Iron Helmet + Bamboo Copter (continuous!)
    xj = create_xiaojiu_v4('XJ', col=col_char)
    vis_tree(xj['hair_grp'], 1, False)
    helmet = create_iron_helmet('IronHelmetS05', col=col_char, parent=xj['head_squash'], loc=(0.0, 0.0, 0.235))

    # Full cute Q-Version Red Family SUV slamming cleanly onto top of helmet!
    suv = create_q_suv_car('Q_SUV', col=col_fx)
    cracks = create_floor_cracks('CracksS05', col=col_fx)

    cam_data = bpy.data.cameras.new('Cam_Shot05')
    cam_data.lens = 21.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot05', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    wheel_ang = 0.0

    for f in range(1, F_END + 1):
        # Dramatic 20mm low-angle upward shot (`angle shift from Shot 04 + shows cracked concrete floor AND full Q-SUV!`)
        if f < 12:
            sh_x = sh_z = roll = 0.0
        else:
            dec = math.exp(-(f - 12) * 0.24)
            rev_sh = 0.025 if (26 <= f <= 42 or 52 <= f <= 66) else 0.0
            sh_x = (0.09 * dec + rev_sh) * math.sin(f * 3.9)
            sh_z = (0.10 * dec + rev_sh) * math.cos(f * 4.5)
            roll = (3.4 * dec + 1.2 * (rev_sh > 0)) * math.sin(f * 3.1)

        t_push = smoothstep(12, 72, f)
        aim_cam(
            cam,
            (lerp(0.65, 0.85, t_push) + sh_x, lerp(-2.95, -2.65, t_push), lerp(0.58, 0.52, t_push) + sh_z),
            (0.0, 0.0, lerp(1.52, 1.38, t_push)),
            roll_deg=roll,
            lens=lerp(22.0, 20.0, t_push),
            frame=f,
        )

        # Q-SUV plummets from sky (`f 1..11`) -> 2-frame hit-stop (`f 12..13`) -> revs violently on helmet (`f 14..72`)!
        if f <= 11:
            t_d = (f - 1) / 10.0
            suv_z = lerp(4.8, 1.62, t_d * t_d)
            suv_sc = (1.0, 1.0, 1.0)
            suv_rot = (0.0, 0.0, math.radians(-22.0))
        else:
            d = f - 12
            bnc = math.exp(-d * 0.42) * math.cos(d * 1.6)
            rev = 1.0 if (26 <= f <= 42 or 52 <= f <= 66) else 0.0
            vib = 0.032 * math.sin(f * 4.4) * (0.3 + 0.7 * rev)
            suv_z = 1.54 - 0.10 * bnc + vib
            suv_sc = (1.0 + 0.06 * bnc, 1.0 + 0.06 * bnc, 1.0 - 0.08 * bnc)
            suv_rot = (math.radians(3.5 * rev * math.sin(f * 3.2)), math.radians(4.0 * rev * math.cos(f * 2.8)), math.radians(-22.0))
        key_transform(suv['root'], f, loc=(0.0, 0.05, suv_z), rot=suv_rot, scale=suv_sc)

        # All 4 SUV tires spin wildly in midair!
        wheel_ang += math.radians(65.0 if (26 <= f <= 42 or 52 <= f <= 66) else 24.0)
        for w_piv in suv['wheels']:
            key_transform(w_piv, f, rot=(wheel_ang, 0.0, 0.0))

        # Twin exhaust flames blast outward on 2 floor-it throttle bursts (`f 26..42`, `f 52..66`)!
        fl_on = (26 <= f <= 42) or (52 <= f <= 66)
        for fl in suv['flames']:
            vis_tree(fl, f, fl_on)
            if fl_on:
                fsc = 0.85 + 0.35 * math.sin(f * 3.6)
                key_transform(fl, f, loc=(0, 0, -0.16), scale=(fsc, fsc, fsc * 1.25))
        flame_lt.data.energy = 320.0 if fl_on else 35.0
        flame_lt.data.keyframe_insert('energy', frame=f)

        # Concrete rooftop cracks appear right on impact (`f >= 12`)!
        vis_tree(cracks['root'], f, f >= 12)
        if f >= 12:
            tc = ease_out_cubic(12, 17, f)
            key_transform(cracks['root'], f, loc=(0, 0, 0.008), scale=(tc, tc, 1.0))

        # Xiaojiu crushed wide-stance bracing the full Q-SUV!
        t_sq = ease_out_cubic(11, 16, f)
        vib_x = 0.015 * math.sin(f * 3.8) if f >= 12 else 0.0
        pose = {
            'pelvis_loc': (vib_x, 0.0, lerp(0.64, 0.42, t_sq)),
            'pelvis': (0, 0, 0), 'torso': (lerp(0, 12, t_sq), 0, 0), 'chest': (0, 0, 0),
            'neck': (0, 0, 0), 'head': (lerp(-10, 4, t_sq), 0, 0),
            'shoulder_L': (-18, lerp(-14, -142, t_sq), 0), 'elbow_L': (0, lerp(0, -45, t_sq), 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (-18, lerp(14, 142, t_sq), 0), 'elbow_R': (0, lerp(0, 45, t_sq), 0), 'hand_R': (0, 0, 0),
            'hip_L': (lerp(0, -52, t_sq), -16, 0), 'knee_L': (lerp(0, 82, t_sq), 0, 0), 'foot_L': (lerp(0, -28, t_sq), 0, 0),
            'hip_R': (lerp(0, -52, t_sq), 16, 0), 'knee_R': (lerp(0, 82, t_sq), 0, 0), 'foot_R': (lerp(0, -28, t_sq), 0, 0),
        }
        apply_body_pose_v4(xj, pose, f)
        set_face_v4(
            xj, f,
            mouth='scream_huge' if f >= 12 else 'shock_o',
            mouth_scale=(1.12, 1.0, 0.96),
            eye_scale=1.22,
            pupil_scale=0.72,
            brow_L=(0.025, 0.28),
            brow_R=(0.025, -0.28),
            head_squash=(1.0 + 0.10 * t_sq, 1.0 + 0.10 * t_sq, 1.0 - 0.12 * t_sq),
            sweat=2,
        )

    out_blend = BLEND_DIR / 'shot05_v6_engine.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 05 V3 Q-SUV Slam] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (6, 14, 34, 60):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 05 V3 Q-SUV Slam] QA complete!')


if __name__ == '__main__':
    build_scene()
