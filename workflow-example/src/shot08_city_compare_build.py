#!/usr/bin/env python3
"""Build EP07 Shot 08 (V2 Vibrant Modern Metropolis) — High-Altitude Clear Blue Sky Contrast:
Clumsy 40kg Helicopter vs Tiny Original Yellow Bamboo Copter!
(`shot08_city_compare.blend`, 114f = 3.80s @ 30fps).

Completely replaces the monotonous yellow corridor with a lush, lively Pixar/Ghibli aerial cityscape:
- Bright cerulean sky + layered fluffy white clouds gliding past at altitude!
- Below: winding turquoise-blue city river + crisp white arch bridge + lush emerald Central Park with plump cartoon trees +
  varied modern cyan-blue glass curtain-wall skyscrapers, white/coral/mint towers & rooftop helipads!
- 3 cute low-poly white birds flapping nervously away from Xiaojiu's massive 4m rotors!
- Because the entire cityscape is vibrant blue, white, emerald & teal, the tiny carefree ORIGINAL YELLOW BAMBOO COPTER
  gliding past bottom-right foreground POPS with razor-sharp color contrast!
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
    make_rbox,
    make_sphere,
    make_cylinder,
    make_torus_arc,
    add_light,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    setup_sunny_sky_world,
    create_fluffy_cloud,
    create_legal_copter_rig,
    create_bamboo_copter,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot08_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 84


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def aim_cam(cam, loc, target, lens=26.0, frame=1):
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


def build_vibrant_modern_city(col):
    """Colorful modern skyline with cyan glass towers, emerald park, turquoise river, white arch bridge & clouds!"""
    m_ground = make_mat('C_Ground', '#E2E8F0', roughness=0.82)
    m_road = make_mat('C_Road', '#64748B', roughness=0.78)
    m_river = make_mat('C_River', '#38BDF8', roughness=0.14, coat=0.75)
    m_park = make_mat('C_Park', '#4ADE80', roughness=0.78)
    m_tree1 = make_mat('C_Tree1', '#22C55E', roughness=0.65)
    m_tree2 = make_mat('C_Tree2', '#16A34A', roughness=0.70)
    m_trunk = make_mat('C_Trunk', '#92400E', roughness=0.82)
    m_bridge = make_mat('C_Bridge', '#F8FAFC', roughness=0.35, coat=0.25)

    # Varied architectural materials (cool glass, bright white, soft coral, mint teal, sky slate!)
    m_glass = make_mat('C_Glass', '#7DD3FC', roughness=0.12, metallic=0.55, coat=0.65)
    m_glass_dk = make_mat('C_GlassDk', '#0284C7', roughness=0.16, metallic=0.50, coat=0.60)
    m_white = make_mat('C_White', '#F8FAFC', roughness=0.52)
    m_coral = make_mat('C_Coral', '#FCA5A5', roughness=0.56)
    m_mint = make_mat('C_Mint', '#6EE7B7', roughness=0.55)
    m_slate = make_mat('C_Slate', '#CBD5E1', roughness=0.58)
    m_trim = make_mat('C_Trim', '#FFFFFF', roughness=0.40)

    # 1. Ground deck (`Z = -14.5`) + wide Turquoise River running beneath flight path + Emerald Central Park!
    base_z = -14.5
    make_rbox('UrbanGround', (160.0, 160.0, 1.0), bevel=0.0, loc=(0, 22, base_z - 0.5), mat=m_ground, col=col)
    make_rbox('TurquoiseRiver', (7.5, 130.0, 0.25), bevel=0.0, loc=(0.8, 22, base_z + 0.05), rot=(0, 0, math.radians(-6)), mat=m_river, col=col)
    # Lush Emerald Central Park along left bank of river!
    make_rbox('CentralPark', (14.0, 48.0, 0.30), bevel=0.2, loc=(-9.5, 16.0, base_z + 0.10), mat=m_park, col=col)
    # Clean avenue along right bank
    make_rbox('RiverAve', (2.6, 110.0, 0.14), bevel=0.0, loc=(6.5, 22.0, base_z + 0.08), mat=m_road, col=col)

    # 2. Iconic Crisp White Arch Bridge spanning the turquoise river (`Y = 14.5`)!
    make_rbox('BridgeDeck', (14.5, 3.2, 0.45), bevel=0.08, loc=(0.8, 14.5, base_z + 1.45), mat=m_bridge, col=col)
    for by in (13.1, 15.9):
        make_torus_arc(f'BridgeArch_{by}', 5.2, 0.24, 0.0, math.pi, major_seg=28, loc=(0.8, by, base_z + 1.5), rot=(math.radians(90), 0, 0), mat=m_bridge, col=col)

    # 3. 14 Plump Cartoon Trees dotting the Emerald Park!
    tree_pts = [
        (-5.2, 3.0), (-5.4, 6.8), (-4.8, 10.8), (-6.8, 12.2), (-6.4, 16.8), (-7.2, 19.8),
        (-5.0, 22.5), (-6.5, 25.5), (-5.8, 29.0), (-7.2, 32.0), (-4.8, -1.5), (-5.8, 0.5),
    ]
    for ti, (tx, ty) in enumerate(tree_pts):
        sc_t = 0.85 + (ti % 3) * 0.22
        make_cylinder(f'Trk_{ti}', 0.22 * sc_t, 0.28 * sc_t, 1.3 * sc_t, loc=(tx, ty, base_z + 0.65 * sc_t), mat=m_trunk, col=col)
        make_sphere(f'Top_{ti}', 0.95 * sc_t, loc=(tx, ty, base_z + 1.65 * sc_t), mat=m_tree1 if ti % 2 == 0 else m_tree2, col=col)

    # 4. Varied Modern Skyscrapers framing the sunny aerial corridor!
    towers = [
        # (x, y, wx, wy, wz, body_mat, win_mat, has_spire)
        (-9.5,   4.5, 4.8, 4.8, 16.0, m_white, m_glass,    False),
        ( 9.2,   4.0, 5.2, 5.0, 18.5, m_glass, m_trim,     True),
        (-12.5, 13.5, 5.4, 5.2, 19.0, m_coral, m_glass,    False),
        ( 10.5, 13.0, 5.6, 5.4, 21.5, m_white, m_glass_dk, True),
        (-10.8, 24.5, 5.8, 5.4, 22.5, m_glass, m_trim,     True),
        (  9.8, 24.0, 5.5, 5.2, 20.5, m_mint,  m_glass_dk, False),
        ( -5.2, 34.0, 6.2, 5.6, 23.0, m_white, m_glass,    True),
        (  5.5, 35.5, 6.0, 5.6, 24.5, m_glass, m_trim,     True),
        (-15.5, 31.0, 5.8, 5.6, 20.0, m_slate, m_glass_dk, False),
        ( 16.5, 30.0, 5.8, 5.6, 21.0, m_coral, m_glass,    False),
        (  0.4, 44.0, 7.0, 6.0, 26.0, m_glass, m_trim,     True),
        (-11.0, 46.0, 6.4, 6.0, 22.0, m_white, m_glass_dk, False),
        ( 12.0, 47.0, 6.4, 6.0, 23.0, m_mint,  m_glass,    False),
    ]
    for i, (x, y, wx, wy, wz, bm, wm, spire) in enumerate(towers):
        make_rbox(f'MCT_{i}', (wx, wy, wz), bevel=0.20, loc=(x, y, base_z + wz * 0.5), mat=bm, col=col)
        make_rbox(f'MCT_cap_{i}', (wx * 1.04, wy * 1.04, 0.35), bevel=0.08, loc=(x, y, base_z + wz + 0.15), mat=m_trim, col=col)
        n_rows = max(5, int(wz // 2.5))
        for fi in range(n_rows):
            fz = base_z + 2.2 + fi * ((wz - 3.2) / max(1, n_rows - 1))
            make_rbox(f'MCW_{i}_{fi}', (wx * 0.80, 0.16, 0.92), bevel=0.03, loc=(x, y - wy * 0.5 - 0.03, fz), mat=wm, col=col)
        if spire:
            make_cylinder(f'MCS_{i}', 0.12, 0.04, 4.2, loc=(x, y, base_z + wz + 2.1), mat=m_trim, col=col)

    # 5. Fluffy White Aerial Clouds drifting cleanly in the clear blue sky!
    clouds = [
        create_fluffy_cloud('AirCloud_1', loc=(-6.5, 20.0, 9.5), scale=1.9, col=col),
        create_fluffy_cloud('AirCloud_2', loc=( 7.2, 26.0, 11.2), scale=2.3, col=col),
        create_fluffy_cloud('AirCloud_3', loc=(-1.5, 38.0, 14.0), scale=2.8, col=col),
        create_fluffy_cloud('AirCloud_4', loc=( 4.5, 11.0, 6.8), scale=1.1, col=col),
    ]

    # 6. 3 Cute Stylized White Seagulls flapping away in shock from the giant 4m rotors!
    m_bird = make_mat('C_Bird', '#FFFFFF', roughness=0.45)
    m_beak = make_mat('C_Beak', '#F97316', roughness=0.35)
    birds = []
    for bi in range(3):
        broot = make_empty(f'Bird_{bi}', (0, 0, 0), col=col)
        make_sphere(f'BirdBody_{bi}', 0.10, scale=(0.8, 1.5, 0.7), loc=(0, 0, 0), mat=m_bird, parent=broot, col=col)
        make_cylinder(f'BirdBeak_{bi}', 0.03, 0.005, 0.10, loc=(0, 0.16, 0), rot=(math.radians(-90), 0, 0), mat=m_beak, parent=broot, col=col)
        wl = make_rbox(f'BirdWL_{bi}', (0.34, 0.12, 0.025), bevel=0.008, loc=(-0.18, 0, 0.02), mat=m_bird, parent=broot, col=col)
        wr = make_rbox(f'BirdWR_{bi}', (0.34, 0.12, 0.025), bevel=0.008, loc=( 0.18, 0, 0.02), mat=m_bird, parent=broot, col=col)
        birds.append((broot, wl, wr))

    return clouds, birds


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
        shutter=0.32,
        bloom_strength=0.14,
        bloom_threshold=1.25,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.08

    # Crisp clear cerulean high-altitude blue sky!
    setup_sunny_sky_world(sc, zenith='#1C72E8', horizon='#D6F0FF', ground='#A3D5F7', strength=1.22)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('Props')
    col_cam = ensure_collection('CameraAndLights')

    clouds, birds = build_vibrant_modern_city(col_env)

    add_light('DaySun', 'SUN', energy=4.3, color='#FFFDF2', loc=(-8, -6, 14), rot=(math.radians(46), math.radians(-16), math.radians(30)), col=col_cam)
    add_light('SkyFill', 'AREA', energy=150.0, color='#BAE6FD', loc=(-2.5, -3.5, 5.0), rot=(math.radians(56), 0, math.radians(-28)), size=5.0, col=col_cam)
    add_light('BrightRim', 'AREA', energy=150.0, color='#FFF8E7', loc=(3.0, 3.5, 5.5), rot=(math.radians(115), 0, math.radians(145)), size=3.8, col=col_cam)

    # Midground heavy struggling Xiaojiu with 4m carbon/orange coaxial rotor + 40kg metallic backpack!
    xj = create_xiaojiu_v4('XJ', col=col_char)
    legal = create_legal_copter_rig(xj, name='LegalS08', col=col_fx, tip_hex='#F97316', accent_hex='#38BDF8')

    # Foreground BIG carefree ORIGINAL YELLOW BAMBOO COPTER (`scale=1.55` close to lens!) overtaking clumsy 40kg Xiaojiu!
    tiny_c = create_bamboo_copter('TinyOriginalCopter', scale=1.55, col=col_fx)

    cam_data = bpy.data.cameras.new('Cam_Shot08')
    cam_data.lens = 25.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 350.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot08', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    rot_lo = 0.0
    rot_hi = 0.0
    tiny_rot = 0.0

    for f in range(1, F_END + 1):
        t_fly = smoothstep(1, F_END, f)
        fly_y = lerp(0.0, 10.5, t_fly)

        wob_z = 0.16 * math.sin(f * 0.16)
        wob_x = -0.18 + 0.14 * math.cos(f * 0.13)
        tilt_x = math.radians(-22.0 + 5.0 * math.sin(f * 0.22))
        tilt_y = math.radians(-16.0 + 7.0 * math.cos(f * 0.18))
        key_transform(xj['root'], f, loc=(wob_x, fly_y, 2.55 + wob_z), rot=(tilt_x, tilt_y, math.radians(-14.0)))

        rot_lo += math.radians(78.0)
        rot_hi -= math.radians(78.0)
        key_transform(legal['rotors'][0], f, rot=(0.0, 0.0, rot_lo))
        key_transform(legal['rotors'][1], f, rot=(0.0, 0.0, rot_hi))
        for bd in legal['blurs']:
            key_transform(bd, f, scale=(1.0, 1.0, 1.0))

        # 3 cute white birds startled & flapping outward to left/top-left!
        for bi, (broot, wl, wr) in enumerate(birds):
            bx = lerp(-1.2 - bi * 0.6, -4.5 - bi * 1.1, t_fly)
            by = fly_y + 2.8 + bi * 1.4
            bz = 4.2 + bi * 0.65 + 0.25 * math.sin(f * 0.45 + bi * 1.5)
            key_transform(broot, f, loc=(bx, by, bz), rot=(0, math.radians(-12), math.radians(38)))
            flap = math.radians(32.0 * math.sin(f * 0.95 + bi * 1.8))
            key_transform(wl, f, loc=(-0.18, 0, 0.02), rot=(0, flap, 0))
            key_transform(wr, f, loc=( 0.18, 0, 0.02), rot=(0, -flap, 0))

        c_loc = (0.35, fly_y - 3.75, 4.15)
        c_tgt = (-0.05, fly_y + 0.4, 2.95)
        aim_cam(cam, c_loc, c_tgt, lens=25.0, frame=f)

        fl = math.sin(f * 0.35)
        pose = {
            'pelvis_loc': (0.0, 0.0, 0.64),
            'pelvis': (0, 0, 0), 'torso': (8, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0), 'head': (14, 0, 8),
            'shoulder_L': (-18, -32 + 8 * fl, 0), 'elbow_L': (-22, 0, 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (-18, 32 - 8 * fl, 0), 'elbow_R': (-22, 0, 0), 'hand_R': (0, 0, 0),
            'hip_L': (24 + 10 * fl, -8, 0), 'knee_L': (32, 0, 0), 'foot_L': (18, 0, 0),
            'hip_R': (18 - 10 * fl, 8, 0), 'knee_R': (28, 0, 0), 'foot_R': (18, 0, 0),
        }
        apply_body_pose_v4(xj, pose, f)
        set_face_v4(
            xj, f,
            mouth='scream_huge',
            mouth_scale=(0.90, 1.0, 0.80),
            eye_scale=1.18,
            pupil_scale=0.86,
            brow_L=(0.022, 0.24),
            brow_R=(0.022, -0.24),
            sweat=2,
        )

        # Foreground hero contrast: HUGE crisp original yellow Bamboo Copter glides effortlessly right past the lens!
        show_tc = (f >= 8)
        vis_tree(tiny_c['root'], f, show_tc)
        if show_tc:
            t_tc = smoothstep(8, 84, f)
            tx = lerp(1.18, 0.28, t_tc)
            ty = fly_y - 2.15
            tz = lerp(2.85, 3.05, t_tc) + 0.14 * math.sin((f - 8) * 0.28)
            key_transform(tiny_c['root'], f, loc=(tx, ty, tz), rot=(math.radians(16.0), math.radians(-18.0 + 10.0 * math.sin(f * 0.22)), 0.0))
            tiny_rot += math.radians(65.0)
            key_transform(tiny_c['rotor'], f, rot=(0.0, 0.0, tiny_rot))
            key_transform(tiny_c['blur_disc'], f, scale=(0.85, 0.85, 1.0))

    out_blend = BLEND_DIR / 'shot08_city_compare.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 08 V3 BoldCompare] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (16, 48, 76):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 08 V2 VibrantCity] QA complete!')


if __name__ == '__main__':
    build_scene()
