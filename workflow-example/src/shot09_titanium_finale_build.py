#!/usr/bin/env python3
"""Build EP07 Shot 09 V3 (ALIVE Comedy Mic-Drop!) — 0.3s Cold-Cut Silence -> Knock Titanium Head Twice ('咚咚!')
-> Skeptical Smirk + Tiny Bamboo Copter Literally Blowing Flapping Bangs Lock ('螺旋桨吹刘海吗?!')!
(`shot09_titanium_finale.blend`, 144f = 4.80s @ 30fps).

Eliminates the static 5.5s PPT talking head and creates an unstoppable comment-section war:
- `f   1..9`  (0.30s): Absolute dead silence cold-cut onto gleaming silver Titanium Iron Head!
- `f  10..50` (1.35s): Xiaojiu lifts his LEFT hand and KNOCKS TWICE ('咚！咚！' at `f 18` & `f 30`) on his metallic
  Titanium forehead — triggering the razor-sharp 4-point diamond glint + metallic specular sweep on each knock!
- `f  51..144`(3.15s): Right as the grey '原著党：其实靠反重力场！' bubble pops in (`f 54`), Xiaojiu tilts one brow up
  into a hilarious deadpan smirk, raises the tiny yellow Bamboo Copter up beside his left temple, spins its yellow blades,
  and LITERALLY BLOWS a lone clip-on lock of black bangs fluttering wildly across his shiny metallic forehead!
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
    make_mat,
    make_empty,
    make_sphere,
    make_cylinder,
    make_torus_arc,
    add_light,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    setup_magic_hour_world,
    create_rooftop_stage,
    create_bamboo_copter,
    apply_titanium_head_mat,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot09_qa'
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


def aim_cam(cam, loc, target, lens=74.0, frame=1):
    dx = target[0] - loc[0]
    dy = target[1] - loc[1]
    dz = target[2] - loc[2]
    horiz = math.hypot(dx, dy) + 1e-8
    yaw = -math.atan2(dx, dy)
    pitch = math.atan2(dz, horiz)
    cam.location = loc
    cam.rotation_euler = Euler((math.pi * 0.5 + pitch, 0.0, yaw), 'XYZ')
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
        motion_blur=False,
        bloom_strength=0.22,
        bloom_threshold=1.15,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.22

    setup_magic_hour_world(sc, zenith='#1B2958', mid='#7C5F99', horizon='#F7BDA0', strength=1.12)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('HeroProps')
    col_cam = ensure_collection('CameraAndLights')

    stage = create_rooftop_stage('RooftopS09', col=col_env, include_fg_rail=False)
    for cl in stage['clouds']:
        vis_tree(cl, 1, False)

    # Dreamy far-background glowing bokeh dots
    m_bk_g = make_mat('BokehPeach', '#FFD8B0', roughness=0.2, emission='#FFBF88', emission_strength=6.5)
    m_bk_c = make_mat('BokehCyan',  '#BAE6FD', roughness=0.2, emission='#7DD3FC', emission_strength=6.5)
    m_bk_p = make_mat('BokehPink',  '#FBCFE8', roughness=0.2, emission='#F472B6', emission_strength=5.5)
    bokeh_pts = [
        (-2.8, 18.0, 2.9, 0.22, m_bk_g), (-1.4, 21.0, 1.9, 0.28, m_bk_c), ( 1.8, 19.5, 3.2, 0.24, m_bk_p),
        ( 3.0, 17.5, 2.0, 0.20, m_bk_g), (-2.1, 23.0, 0.9, 0.26, m_bk_p), ( 0.9, 24.0, 1.2, 0.24, m_bk_c),
        ( 2.4, 22.0, 0.6, 0.22, m_bk_g), (-0.7, 20.5, 3.6, 0.18, m_bk_c), (-3.3, 19.0, 1.4, 0.20, m_bk_g),
    ]
    for bi, (bx, by, bz, br, bm) in enumerate(bokeh_pts):
        bs = make_sphere(f'Bokeh_{bi}', br, segments=12, rings=8, loc=(bx, by, bz), mat=bm, col=col_env)
        bs.visible_shadow = False

    add_light('CoolSkyKey', 'SUN', energy=3.2, color='#DCEEFF', loc=(-6, -5, 8), rot=(math.radians(52), math.radians(-22), math.radians(36)), col=col_cam)
    add_light('SoftWhiteCard', 'AREA', energy=75.0, color='#F8FAFC', loc=(-1.6, -2.2, 2.4), rot=(math.radians(66), 0, math.radians(-30)), size=1.4, col=col_cam)
    add_light('PeachRimR', 'AREA', energy=130.0, color='#FFAE82', loc=(2.0, -1.2, 1.9), rot=(math.radians(78), 0, math.radians(55)), size=2.0, col=col_cam)
    add_light('RoseRimBack', 'AREA', energy=165.0, color='#F5B5D2', loc=(0.8, 2.5, 2.9), rot=(math.radians(118), 0, math.radians(162)), size=2.6, col=col_cam)
    sweep_lt = add_light('GlintSweep', 'AREA', energy=0.0, color='#FFFFFF', loc=(-1.0, -1.3, 2.2), rot=(math.radians(60), 0, 0), size=0.30, col=col_cam)

    # Xiaojiu with gleaming BRUSHED SILVER TITANIUM HEAD (hair hidden!)
    xj = create_xiaojiu_v4('XJ', col=col_char)
    vis_tree(xj['hair_grp'], 1, False)
    apply_titanium_head_mat(xj, name='TitaniumHeadS09')

    # Sleek serene curved smile arc (`f 1..58`), tilts slightly cheeky during bangs-blow punchline!
    m_smile = make_mat('SereneSmileMat', '#1E293B', roughness=0.35)
    smile_arc = make_torus_arc(
        'SereneSmileArc', 0.056, 0.009, math.pi * 1.12, math.pi * 1.88, major_seg=20,
        loc=(0.0, -0.268, 0.145), rot=(math.radians(90.0), 0.0, 0.0),
        mat=m_smile, parent=xj['head_squash'], col=col_fx,
    )
    smile_arc.visible_shadow = False

    # Hilarious Lone Flapping Black Bangs Lock (`f 62..144`) stuck on forehead & blown wildly by the tiny Bamboo Copter!
    m_hair = make_mat('FlapBangsHair', '#151926', roughness=0.32, coat=0.35)
    bangs_piv = make_empty('FlapBangsPiv', (0.04, -0.255, 0.42), parent=xj['head_squash'], col=col_fx)
    for bi, (bx, blen, bthick, brot) in enumerate(((-0.04, 0.15, 0.022, 0.12), (0.0, 0.19, 0.026, 0.0), (0.04, 0.14, 0.020, -0.14))):
        make_cylinder(f'BangLock_{bi}', r1=0.005, r2=bthick, depth=blen, segments=8, loc=(bx, -0.015, -blen * 0.48), rot=(0.18, brot, 0), mat=m_hair, parent=bangs_piv, col=col_fx)

    # Subtle cyan breeze streaks blowing from tiny bamboo copter across the flapping bangs (`f 64..144`)!
    m_breeze = make_mat('BangsBreeze', '#E0F2FE', roughness=0.15, emission='#BAE6FD', emission_strength=3.5, alpha=0.72)
    breeze_grp = make_empty('BangsBreezeGrp', (-0.16, -0.34, 1.56), col=col_fx)
    for wi, wz in enumerate((-0.04, 0.01, 0.05)):
        brz = make_cylinder(f'Brz_{wi}', 0.004, 0.004, 0.22, segments=6, loc=(0.06, 0, wz), rot=(0, math.pi * 0.5, 0), mat=m_breeze, parent=breeze_grp, col=col_fx)
        brz.visible_shadow = False

    # Delicate tapered 4-point diamond forehead sparkle (pops on BOTH head knocks at f 18 & f 30!)
    m_glint = make_mat('TiGlintDiamond', '#FFFFFF', roughness=0.05, emission='#FEF9C3', emission_strength=9.5)
    glint_star = make_empty('TiGlint', (0.145, -0.264, 0.372), parent=xj['head_squash'], col=col_fx)
    make_sphere('GlintCore', 0.011, segments=10, rings=8, loc=(0, 0, 0), mat=m_glint, parent=glint_star, col=col_fx).visible_shadow = False
    for name_s, loc_s, rot_s, h_s in (
        ('SpU', (0, 0,  0.036), (0, 0, 0), 0.072),
        ('SpD', (0, 0, -0.036), (math.pi, 0, 0), 0.072),
        ('SpL', (-0.028, 0, 0), (0, -math.pi * 0.5, 0), 0.056),
        ('SpR', ( 0.028, 0, 0), (0,  math.pi * 0.5, 0), 0.056),
    ):
        make_cylinder(name_s, 0.0085, 0.0005, h_s, segments=6, loc=loc_s, rot=rot_s, mat=m_glint, parent=glint_star, col=col_fx).visible_shadow = False

    # Tiny original yellow Bamboo Copter — held politely in front of chest (`f 1..54`), then lifted to temple to BLOW BANGS (`f 55..144`)!
    tiny_c = create_bamboo_copter('HeldTinyCopter', scale=0.66, col=col_fx)

    cam_data = bpy.data.cameras.new('Cam_Shot09')
    cam_data.lens = 72.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 2.65
    cam_data.dof.aperture_fstop = 1.8
    cam = bpy.data.objects.new('Cam_Shot09', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    copter_ang = 0.0

    for f in range(1, F_END + 1):
        br = 0.007 * math.sin(f * 0.14)

        # ======================== ACTING: KNOCK TITANIUM HEAD TWICE (`f 10..44`) -> BLOW BANGS (`f 55..144`)! ========================
        # Left hand knocks Titanium temple twice (`f 10` & `f 22` — exact 0.28s silence ending cleanly on f 10!)
        if 4 <= f <= 36:
            t_up = ease_out_cubic(4, 9, f) * (1.0 - smoothstep(27, 36, f))
            kn1 = math.exp(-((f - 10) ** 2) / 3.2)
            kn2 = math.exp(-((f - 22) ** 2) / 3.2)
            kn = kn1 + kn2
            l_sh_x = lerp(-10, -28, t_up)
            l_sh_y = lerp(-8, -124, t_up) + 10.0 * kn
            l_el_x = lerp(-16, -8, t_up)
            l_el_y = lerp(0, -92, t_up) - 14.0 * kn
            head_tilt = -6.0 * kn
        else:
            l_sh_x, l_sh_y, l_el_x, l_el_y = -10, -8, -16, 0
            head_tilt = 0.0

        # Right hand lifts tiny Bamboo Copter cleanly IN-FRAME beside temple (`f 64..78`, never cropped at left edge!)
        t_blow = ease_out_cubic(64, 78, f)
        r_sh_x = lerp(-62, -38, t_blow)
        r_sh_y = lerp(18, 92, t_blow)
        r_el_x = lerp(-28, -16, t_blow)
        r_el_y = lerp(-58, 72, t_blow)

        pose = {
            'pelvis_loc': (0.0, 0.0, 0.64 + br),
            'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0),
            'head': (2, head_tilt + 4.0 * t_blow, -6.0 * t_blow),
            'shoulder_L': (l_sh_x, l_sh_y, 0), 'elbow_L': (l_el_x, l_el_y, 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (r_sh_x, r_sh_y, 0), 'elbow_R': (r_el_x, r_el_y, 0), 'hand_R': (0, 0, 0),
            'hip_L': (0, 0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
            'hip_R': (0, 0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
        }
        apply_body_pose_v4(xj, pose, f)

        # Cheeky skeptical brow flip once '原著党：反重力' bubble appears (`f >= 56`)!
        brow_l = (lerp(0.014, 0.026, t_blow), lerp(0.05, 0.22, t_blow))
        brow_r = (lerp(0.014, -0.008, t_blow), lerp(-0.05, -0.24, t_blow))
        set_face_v4(
            xj, f,
            mouth='happy_open',
            mouth_scale=(0.01, 0.01, 0.01),
            eye_scale=1.08,
            pupil_scale=1.02,
            gaze=(lerp(0.0, 0.015, t_blow), lerp(0.0, 0.010, t_blow)),
            brow_L=brow_l,
            brow_R=brow_r,
            sweat=0,
            blush_scale=0.65,
        )
        # Subtle smirk tilt on smile arc during punchline!
        key_transform(smile_arc, f, loc=(0.0, -0.268, 0.145), rot=(math.radians(90.0), math.radians(-10.0 * t_blow), 0.0))

        # Tiny Bamboo Copter moves cleanly from chest palm -> neatly IN-FRAME beside cheek/temple (zero left-edge crop!)
        tc_x = lerp(-0.10, -0.21, t_blow)
        tc_y = lerp(-0.35, -0.42, t_blow)
        tc_z = lerp(1.03, 1.38, t_blow) + br
        tc_ry = math.radians(lerp(0.0, 62.0, t_blow))
        key_transform(tiny_c['root'], f, loc=(tc_x, tc_y, tc_z), rot=(math.radians(8.0), tc_ry, math.radians(12.0)))
        copter_ang += math.radians(88.0 if f >= 74 else 3.5)
        key_transform(tiny_c['rotor'], f, rot=(0.0, 0.0, copter_ang))
        key_transform(tiny_c['blur_disc'], f, scale=(0.85, 0.85, 1.0) if f >= 76 else (0.01, 0.01, 0.01))

        # Keep Titanium Head 100% gleaming clean bald silver (no clip-on bangs lock!)
        vis_tree(bangs_piv, f, False)
        vis_tree(breeze_grp, f, False)

        # Diamond glint star pops crisply on BOTH Titanium head knocks (`f 9..17` and `f 20..30`)!
        g1 = math.sin(clamp((f - 9) / 8.0) * math.pi) if 9 <= f <= 17 else 0.0
        g2 = math.sin(clamp((f - 20) / 10.0) * math.pi) if 20 <= f <= 30 else 0.0
        g_val = max(g1, g2)
        vis_tree(glint_star, f, g_val > 0.05)
        if g_val > 0.05:
            key_transform(glint_star, f, loc=(0.145, -0.264, 0.372), rot=(0, math.radians(f * 14.0), 0), scale=(g_val * 1.15, 1.0, g_val * 1.15))
            sweep_lt.location = (lerp(-1.1, 1.1, g_val), -1.25, 2.0)
            sweep_lt.keyframe_insert('location', frame=f)
            sweep_lt.data.energy = 85.0 * g_val
        else:
            sweep_lt.data.energy = 0.0
        sweep_lt.data.keyframe_insert('energy', frame=f)

        t_cam = smoothstep(1, F_END, f)
        c_y = lerp(-2.72, -2.44, t_cam)
        aim_cam(cam, (0.0, c_y, 1.38), (0.0, 0.0, 1.35), lens=lerp(72.0, 80.0, t_cam), frame=f)
        cam.data.dof.focus_distance = abs(c_y) - 0.12
        cam.data.dof.keyframe_insert('focus_distance', frame=f)

    out_blend = BLEND_DIR / 'shot09_titanium_finale.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 09 V3 KnockAndBlowBangs] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 8
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (19, 32, 95, 128):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 32
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 09 V3 KnockAndBlowBangs] QA complete!')


if __name__ == '__main__':
    build_scene()
