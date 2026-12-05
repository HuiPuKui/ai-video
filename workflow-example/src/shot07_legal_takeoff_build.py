#!/usr/bin/env python3
"""Build EP07 Shot 07 (V2 Refreshing Clear Blue Sky) — Physically-Legal 4m Giant Coaxial Rotor + 40kg Backpack Takeoff!
(`shot07_legal_takeoff.blend`, 156f = 5.20s @ 30fps).

Vibrant visual release right after Shot 06's pitch-black city blackout:
- Crisp Cerulean Clear Blue Sky + layered fluffy white clouds + bright sunny daylight (NO muddy all-yellow tint!).
- Rich lively rooftop deck: silver water tank on steel legs, red-white broadcast antenna mast, striped awning canopy,
  dual AC outdoor units, and 2 terracotta potted green shrubs swaying dramatically under the 4m rotor downwash!
- Xiaojiu wears cyan aviator goggles + 40kg brushed-silver/sky-blue twin-cylinder turboshaft backpack +
  massive 4-meter wide carbon-charcoal & safety-orange-tip coaxial helicopter rotors!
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
    setup_sunny_sky_world,
    create_rooftop_stage,
    create_fluffy_cloud,
    create_legal_copter_rig,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot07_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 90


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


def aim_cam(cam, loc, target, lens=22.0, frame=1):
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


def enrich_rooftop_props(col):
    """Add rich stylized rooftop details (water tower, red-white antenna, awning, swaying potted plants) around perimeter!"""
    m_tank = make_mat('RT_Tank', '#CBD5E1', roughness=0.28, metallic=0.82)
    m_leg = make_mat('RT_Leg', '#475569', roughness=0.40, metallic=0.75)
    m_red = make_mat('RT_Red', '#EF4444', roughness=0.35)
    m_wht = make_mat('RT_Wht', '#F8FAFC', roughness=0.40)
    m_blue = make_mat('RT_Blue', '#0284C7', roughness=0.45)
    m_pot = make_mat('RT_Pot', '#C26D47', roughness=0.72)
    m_leaf1 = make_mat('RT_Leaf1', '#22C55E', roughness=0.62)
    m_leaf2 = make_mat('RT_Leaf2', '#16A34A', roughness=0.66)

    # 1. Iconic Silver Rooftop Water Tank on steel stand (`back-right`, X=3.4, Y=3.2)
    wt = make_empty('WaterTank', (3.35, 3.25, 0.0), col=col)
    for lx in (-0.42, 0.42):
        for ly in (-0.42, 0.42):
            make_cylinder(f'WT_leg_{lx}_{ly}', 0.045, 0.045, 1.25, loc=(lx, ly, 0.62), mat=m_leg, parent=wt, col=col)
    make_cylinder('WT_body', 0.68, 0.68, 1.45, bevel=0.05, loc=(0, 0, 1.95), mat=m_tank, parent=wt, col=col)
    make_cylinder('WT_cap', 0.72, 0.14, 0.34, loc=(0, 0, 2.82), mat=m_tank, parent=wt, col=col)
    make_cylinder('WT_band', 0.70, 0.70, 0.12, loc=(0, 0, 1.95), mat=m_blue, parent=wt, col=col)

    # 2. Tall Red-and-White Broadcast Antenna Mast atop back-left stair hut (`X=-3.5, Y=3.5, Z=2.25`)
    ant = make_empty('RoofAntenna', (-3.45, 3.55, 2.25), col=col)
    for si in range(5):
        make_cylinder(f'Ant_{si}', 0.055 - si * 0.007, 0.048 - si * 0.007, 0.65, loc=(0, 0, 0.32 + si * 0.64), mat=m_red if si % 2 == 0 else m_wht, parent=ant, col=col)
    make_rbox('Ant_cross', (0.72, 0.035, 0.035), bevel=0.008, loc=(0, 0, 2.75), mat=m_wht, parent=ant, col=col)
    make_sphere('Ant_tip', 0.07, loc=(0, 0, 3.55), mat=m_red, parent=ant, col=col)

    # 3. Crisp Blue-and-White Striped Rooftop Awning Canopy (`far left`, X=-3.9, Y=0.2)
    awn = make_empty('RoofAwning', (-3.95, 0.20, 0.0), col=col)
    for py in (-1.0, 1.0):
        make_cylinder(f'Awn_post_{py}', 0.032, 0.032, 1.95, loc=(0.55, py, 0.97), mat=m_leg, parent=awn, col=col)
    for si in range(6):
        sy = -1.0 + si * 0.40
        make_rbox(f'Awn_str_{si}', (1.35, 0.39, 0.06), bevel=0.012, loc=(0.0, sy, 1.98), rot=(0, math.radians(14), 0), mat=m_blue if si % 2 == 0 else m_wht, parent=awn, col=col)

    # 4. Two Cute Terracotta Potted Green Shrubs near front corners (animated to sway violently in rotor wash!)
    plants = []
    for pname, px, py in (('PlantL', -2.35, 1.85), ('PlantR', 2.45, 1.70)):
        pl = make_empty(pname, (px, py, 0.0), col=col)
        make_cylinder(f'{pname}_pot', 0.24, 0.30, 0.42, bevel=0.02, loc=(0, 0, 0.21), mat=m_pot, parent=pl, col=col)
        fol = make_empty(f'{pname}_fol', (0, 0, 0.42), parent=pl, col=col)
        make_sphere(f'{pname}_b1', 0.30, loc=(0, 0, 0.24), mat=m_leaf1, parent=fol, col=col)
        make_sphere(f'{pname}_b2', 0.23, loc=(-0.18, -0.06, 0.16), mat=m_leaf2, parent=fol, col=col)
        make_sphere(f'{pname}_b3', 0.22, loc=( 0.19,  0.04, 0.18), mat=m_leaf2, parent=fol, col=col)
        make_sphere(f'{pname}_b4', 0.19, loc=(0.02, -0.08, 0.44), mat=m_leaf1, parent=fol, col=col)
        plants.append(fol)

    return plants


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
    sc.view_settings.exposure = -0.10

    # Refreshing crisp cerulean blue sky gradient (dramatic release right after Shot 06's dark blackout!)
    setup_sunny_sky_world(sc, zenith='#1B6BE0', horizon='#C8EAFF', ground='#9BC5E8', strength=1.22)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('LegalFX')
    col_cam = ensure_collection('CameraAndLights')

    stage = create_rooftop_stage('RooftopS07', col=col_env, include_fg_rail=False)
    plants = enrich_rooftop_props(col_env)

    # Extra layered bright fluffy clouds floating cleanly in the clear blue sky!
    extra_clouds = [
        create_fluffy_cloud('CloudHi_1', loc=(-7.5, 22.0, 12.0), scale=2.2, col=col_env),
        create_fluffy_cloud('CloudHi_2', loc=( 8.2, 25.0, 13.8), scale=2.5, col=col_env),
        create_fluffy_cloud('CloudHi_3', loc=(-1.2, 30.0, 16.5), scale=2.0, col=col_env),
    ]

    # Crisp daylight sun + cool sky fill + clean bright rim light!
    add_light('DaySun', 'SUN', energy=4.4, color='#FFFDF2', loc=(-8, -6, 12), rot=(math.radians(44), math.radians(-18), math.radians(32)), col=col_cam)
    add_light('SkyFill', 'AREA', energy=145.0, color='#BAE6FD', loc=(-3.0, -3.2, 4.2), rot=(math.radians(58), 0, math.radians(-30)), size=4.5, col=col_cam)
    add_light('CrispRim', 'AREA', energy=155.0, color='#FFF8E7', loc=(2.6, 3.2, 4.5), rot=(math.radians(114), 0, math.radians(145)), size=3.5, col=col_cam)

    # Xiaojiu with iconic hair + cyan goggles + 40kg metallic backpack + 4m carbon/orange-white coaxial giant rotors!
    xj = create_xiaojiu_v4('XJ', col=col_char)
    legal = create_legal_copter_rig(xj, name='LegalS07', col=col_fx, tip_hex='#F97316', accent_hex='#38BDF8')

    # Clean cool-white aerodynamic downwash dust rings!
    m_dust = make_mat('TakeoffDust', '#F8FAFC', roughness=0.75, emission='#E0F2FE', emission_strength=0.45, alpha=0.40)
    dust1 = make_torus_arc('DustRing1', 0.95, 0.09, 0, math.pi * 2.0, major_seg=36, loc=(0, 0, 0.08), mat=m_dust, col=col_fx)
    dust2 = make_torus_arc('DustRing2', 1.40, 0.06, 0, math.pi * 2.0, major_seg=36, loc=(0, 0, 0.05), mat=m_dust, col=col_fx)
    dust1.visible_shadow = False
    dust2.visible_shadow = False

    cam_data = bpy.data.cameras.new('Cam_Shot07')
    cam_data.lens = 24.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot07', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    rot_lo = 0.0
    rot_hi = 0.0

    for f in range(1, F_END + 1):
        t_sp = smoothstep(1, 22, f)
        rate = lerp(18.0, 78.0, t_sp)
        rot_lo += math.radians(rate)
        rot_hi -= math.radians(rate)
        key_transform(legal['rotors'][0], f, rot=(0.0, 0.0, rot_lo))
        key_transform(legal['rotors'][1], f, rot=(0.0, 0.0, rot_hi))
        b_sc = smoothstep(12, 24, f)
        for bd in legal['blurs']:
            key_transform(bd, f, scale=(max(0.01, b_sc), max(0.01, b_sc), 1.0))

        # Energetic 3.0s Takeoff (`f 18..90`), turned 105 deg profile so viewers CLEARLY see the huge 40kg twin-cylinder backpack!
        t_lift = smoothstep(18, 90, f)
        lift_z = lerp(0.0, 1.75, t_lift) + (0.04 * math.sin(f * 0.28) * t_lift)
        sway_x = 0.06 * math.sin(f * 0.18) * t_lift
        key_transform(xj['root'], f, loc=(sway_x, 0.0, lift_z), rot=(math.radians(4.0 * t_lift), math.radians(3.0 * math.sin(f * 0.18) * t_lift), math.radians(105.0)))

        # Potted rooftop shrubs bend outward & flutter wildly from the 4m downwash!
        wind_k = smoothstep(6, 26, f) * (1.0 - 0.30 * smoothstep(55, 90, f))
        for pi, fol in enumerate(plants):
            sx = -1.0 if pi == 0 else 1.0
            bend = sx * (18.0 + 8.5 * math.sin(f * 1.05 + pi * 2.0)) * wind_k
            key_transform(fol, f, loc=(0, 0, 0.42), rot=(math.radians(6.0 * wind_k), math.radians(bend), 0))

        for ci, cl in enumerate(extra_clouds):
            cl.location.x += 0.012 * (1 + ci * 0.3)
            cl.keyframe_insert('location', frame=f)

        # Dust rings expand & swirl
        d_sc = lerp(0.45, 1.48, smoothstep(8, 38, f)) + 0.08 * math.sin(f * 0.7)
        d_fade = 1.0 - 0.50 * smoothstep(50, 90, f)
        key_transform(dust1, f, loc=(0, 0, 0.08), rot=(0, 0, math.radians(f * 20)), scale=(d_sc * d_fade, d_sc * d_fade, 1.0))
        key_transform(dust2, f, loc=(0, 0, 0.05), rot=(0, 0, -math.radians(f * 15)), scale=(d_sc * 1.20 * d_fade, d_sc * 1.20 * d_fade, 1.0))

        # Dynamic 3/4 side-low 21mm camera showing BOTH huge 40kg twin-cylinder backpack AND massive 4m coaxial rotors!
        t_cam = smoothstep(1, 90, f)
        c_loc = (lerp(1.55, 2.25, t_cam), lerp(-2.95, -3.75, t_cam), lerp(1.10, 0.85, t_cam))
        c_tgt = (0.0, 0.0, lerp(1.52, 2.65, t_cam))
        aim_cam(cam, c_loc, c_tgt, lens=lerp(24.0, 21.0, t_cam), frame=f)

        t_air = ease_out_cubic(18, 36, f)
        pose = {
            'pelvis_loc': (0.0, 0.0, 0.64),
            'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, -20), 'head': (2, 0, -45),
            'shoulder_L': (-10, lerp(-12, -24, t_air), 0), 'elbow_L': (-18, 0, 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (-10, lerp(12, 24, t_air), 0), 'elbow_R': (-18, 0, 0), 'hand_R': (0, 0, 0),
            'hip_L': (lerp(0, 12, t_air), -4, 0), 'knee_L': (lerp(0, 16, t_air), 0, 0), 'foot_L': (lerp(0, 16, t_air), 0, 0),
            'hip_R': (lerp(0, 18, t_air), 4, 0), 'knee_R': (lerp(0, 24, t_air), 0, 0), 'foot_R': (lerp(0, 18, t_air), 0, 0),
        }
        apply_body_pose_v4(xj, pose, f)
        set_face_v4(
            xj, f,
            mouth='happy_open',
            mouth_scale=(1.10, 1.0, 0.92),
            eye_scale=1.08,
            gaze=(0.0, 0.0),
            brow_L=(0.015, 0.08),
            brow_R=(0.015, -0.08),
            sweat=0,
        )

    out_blend = BLEND_DIR / 'shot07_legal_takeoff.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 07 V3 SideHero] Saved {out_blend}')

    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (14, 48, 84):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 07 V2 ClearBlue] QA complete!')


if __name__ == '__main__':
    build_scene()
