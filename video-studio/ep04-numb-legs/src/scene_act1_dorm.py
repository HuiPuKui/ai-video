"""EP04 Scene A: Sunny Dorm 404 (Frames 0..631, S01..S05 — Dual-Aspect 9:16 & 16:9).

- S01 (f=0..111):   Steps out of bathroom doorway -> tiny tingle -> f=56 SWIPE #1 (x2) TV Static Snow flash!
- S02 (f=112..219): Walks into Dorm 404 glued to phone -> f=167 SWIPE #2 (x4) Rubber S-curve Noodle Wobble!
- S03 (f=220..324): Bass drop -> f=226 SWIPE #3 (x8) -> f=234 Knee slam + floor slide -> glowing face-up phone!
- S04 (f=325..426): Front low-angle floor crawl -> hand braced on floor, other reaching -> f=376 SWIPE #4 (x16) -> bliss -> x16 shock!
- S05 (f=427..631): Electric Roomba Hover-Drift (x32) -> Shocked Roommate drops/pops shower basin -> f=576 SWIPE #6 (x64) zooms out door!

CLI:
  --aspect 9x16 | 16x9
  --proofs
  --start N --end M
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from b_utils import (
    clear_scene,
    configure_eevee_studio,
    ensure_collection,
    set_world_bg,
    make_camera,
    aim_object_at,
    key_transform,
    key_visible,
)
from rig_xiaojiu_v3 import (
    create_xiaojiu_v3,
    set_leg_mode,
    set_tv_static,
    set_elec_arcs_vis,
    set_face_v3,
    animate_blink,
    apply_body_pose_v3,
)
from world_dorm_act1 import (
    build_dorm_act1_world,
    create_hero_phone_v2,
    create_floor_impact_fx,
)
from npc_characters import create_stylized_npc, create_shower_basin


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    proofs = '--proofs' in argv
    aspect = '9x16'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    f_start, f_end = 0, 631
    if '--start' in argv:
        f_start = int(argv[argv.index('--start') + 1])
    if '--end' in argv:
        f_end = int(argv[argv.index('--end') + 1])
    samples = 16
    if '--samples' in argv:
        samples = int(argv[argv.index('--samples') + 1])
    return aspect, proofs, f_start, f_end, samples


def _iter_fcurves(ad):
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    fcs = []
    if hasattr(act, 'layers'):
        for lyr in act.layers:
            for st in lyr.strips:
                if hasattr(st, 'channelbags'):
                    for b in st.channelbags:
                        fcs.extend(b.fcurves)
    return fcs


def make_cam_step_cut(cam, f_cut):
    for ad in (cam.animation_data, cam.data.animation_data):
        for fc in _iter_fcurves(ad):
            for kp in fc.keyframe_points:
                if abs(kp.co.x - (f_cut - 1)) < 0.01:
                    kp.interpolation = 'CONSTANT'


def set_vis_tree(obj, vis, frame):
    key_visible(obj, frame, vis)
    for ch in obj.children:
        set_vis_tree(ch, vis, frame)


def set_phone_screen(phone, active_key, frame):
    for k, obj in phone['screens'].items():
        key_visible(obj, frame, k == active_key)


def set_cam_key(cam, frame, loc, look_at, lens=28.0, dof_dist=None, fstop=3.5):
    cam.location = Vector(loc)
    aim_object_at(cam, look_at)
    cam.data.lens = lens
    cam.keyframe_insert('location', frame=frame)
    cam.keyframe_insert('rotation_euler', frame=frame)
    cam.data.keyframe_insert('lens', frame=frame)
    if dof_dist is not None:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = dof_dist
        cam.data.dof.aperture_fstop = fstop
    else:
        cam.data.dof.use_dof = False
        cam.data.dof.focus_distance = 2.5
        cam.data.dof.aperture_fstop = 8.0
    cam.data.dof.keyframe_insert('use_dof', frame=frame)
    cam.data.dof.keyframe_insert('focus_distance', frame=frame)
    cam.data.dof.keyframe_insert('aperture_fstop', frame=frame)


def animate_noodle_wobble(rig, f0, f1):
    for f in range(f0, f1 + 1):
        t = (f - f0) / 30.0
        sway = math.sin(2.0 * math.pi * 1.45 * t)
        for side, sx in (('L', 1), ('R', -1)):
            segs = rig['noodle_legs'][side]
            hip_y = math.radians(-sway * 24.0 - sx * 10.0)
            hip_x = math.radians(10.0 * math.sin(2.0 * math.pi * 2.9 * t + (0.0 if sx > 0 else 1.6)))
            key_transform(segs[0], f, rot=(hip_x, hip_y, sx * math.radians(8.0 * sway)))
            for si in range(1, 6):
                wave = math.sin(si * 1.18 - t * 18.0 + (0.0 if sx > 0 else 1.2))
                bend_y = math.radians(24.0 * wave + sway * (14.0 if si in (2, 3) else -10.0))
                bend_x = math.radians(16.0 * math.cos(si * 1.1 - t * 15.0))
                key_transform(segs[si], f, rot=(bend_x, bend_y, 0.0))


def build_scene_a(aspect='9x16', samples=16):
    clear_scene()
    scene = bpy.context.scene
    res_x, res_y = (1080, 1920) if aspect == '9x16' else (1920, 1080)
    configure_eevee_studio(
        scene,
        res_x=res_x, res_y=res_y, fps=30, samples=samples,
        motion_blur=True, shutter=0.14,
        bloom_strength=0.18, bloom_threshold=1.20, raytracing=True,
    )
    scene.frame_start = 0
    scene.frame_end = 631
    scene.view_settings.exposure = 0.06
    set_world_bg(scene, color='#263348', strength=0.55)

    col_env = ensure_collection('DormEnv')
    col_char = ensure_collection('Characters')
    col_fx = ensure_collection('Effects')

    world_refs = build_dorm_act1_world(col_env)
    xj = create_xiaojiu_v3('Xiaojiu', col=col_char)
    phone = create_hero_phone_v2('HeroPhone', col=col_char)
    imp_fx = create_floor_impact_fx(col_fx)

    # Roommate + Yellow Shower Basin (hidden until S05b f=524!)
    mate = create_stylized_npc('Roommate', hoodie_hex='#F97316', pants_hex='#334155', hair_hex='#3F2212', shoe_hex='#EF4444', col=col_char)
    basin = create_shower_basin(col=col_char)
    set_vis_tree(mate['root'], False, 0)
    set_vis_tree(basin, False, 0)

    cam = make_camera('Act1Cam', lens=28.0, fstop=3.5, dof=False, col=col_env)
    # VERTICAL sensor_fit keeps IDENTICAL vertical headroom/floor framing in BOTH 9:16 AND 16:9!!
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 36.0
    scene.camera = cam

    def key_phone_world(f, loc, rot_deg):
        key_transform(phone['root'], f, loc=loc, rot=tuple(math.radians(a) for a in rot_deg))

    zap_l = world_refs['leg_zap_light']
    def key_zap_light(f, loc, energy):
        zap_l.location = Vector(loc)
        zap_l.keyframe_insert('location', frame=f)
        zap_l.data.energy = energy
        zap_l.data.keyframe_insert('energy', frame=f)

    set_vis_tree(imp_fx['root'], False, 0)
    set_phone_screen(phone, 's0', 0)

    # =========================================================================
    # S01 (f=0..111): Bathroom doorway -> tiny tingle -> f=56 SWIPE #1 (x2) TV static!
    # =========================================================================
    set_leg_mode(xj, 'rigid', 0)
    set_tv_static(xj, 0.0, 0, seed_val=0.0)
    set_elec_arcs_vis(xj, False, 0)
    key_zap_light(0, (0.0, 0.65, 0.35), 0.0)

    set_cam_key(cam, 0,   loc=(-0.78, -2.55, 1.02), look_at=(0.04, 0.56, 0.86), lens=28.0)
    set_cam_key(cam, 55,  loc=(-0.70, -2.42, 0.98), look_at=(0.04, 0.36, 0.82), lens=29.0)
    set_cam_key(cam, 58,  loc=(-0.56, -2.18, 0.92), look_at=(0.02, 0.36, 0.78), lens=30.0)
    set_cam_key(cam, 111, loc=(-0.50, -2.08, 0.90), look_at=(0.02, 0.36, 0.76), lens=31.0)

    for f in range(0, 112):
        if f <= 34:
            u = f / 34.0
            ry = 0.92 - 0.56 * (u * u * (3 - 2 * u))
            bob = abs(math.sin(u * 2.0 * math.pi)) * 0.032
            stride = math.sin(u * 2.0 * math.pi)
            hip_L, knee_L = (-26.0 * stride, 0, 0), (max(0.0, 32.0 * stride), 0, 0)
            hip_R, knee_R = (26.0 * stride, 0, 0), (max(0.0, -32.0 * stride), 0, 0)
            torso_x, torso_y, head_x, head_y, head_z = 10.0, 3.0 * stride, 12.0, 4.0 * stride, 0.0
        elif f < 56:
            ry = 0.36
            u2 = (f - 34) / 22.0
            lift = math.sin(u2 * math.pi)
            bob = 0.008 * math.sin(f * 0.25)
            hip_L, knee_L = (-14.0 * lift, -6.0 * lift, 0), (24.0 * lift, 0, 0)
            hip_R, knee_R = (0.0, 0, 0), (0.0, 0, 0)
            torso_x, torso_y, head_x, head_y, head_z = 11.0, -4.0 * lift, 16.0, -5.0 * lift, 3.0 * lift
        else:
            ry = 0.36
            dt = f - 56
            jump = 0.075 * math.sin(min(1.0, dt / 8.0) * math.pi) if dt <= 8 else 0.0
            vib = math.sin(dt * 2.1) * (1.0 if dt < 28 else 0.45)
            bob = jump + 0.006 * vib
            hip_L, knee_L = (-8.0, 6.0 + 2.5 * vib, 0), (16.0, 0, 0)
            hip_R, knee_R = (-8.0, -6.0 - 2.5 * vib, 0), (16.0, 0, 0)
            torso_x, torso_y, head_x, head_y, head_z = 18.0 + 4.0 * math.exp(-dt * 0.14), 3.5 * vib, 24.0, -5.0 + 2.5 * vib, 0.0

        key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, math.radians(-8.0)))
        sw = math.sin(((f - 50) / 9.0) * math.pi) if 50 <= f <= 59 else 0.0
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0.0, 0.0, 0.64 + bob),
            'pelvis': (0.0, torso_y * 0.3, 0.0), 'torso': (torso_x, torso_y, 0.0), 'chest': (4.0, 0, 0),
            'neck': (4.0, 0, 0), 'head': (head_x, head_y, head_z),
            'shoulder_L': (-44.0, 30.0, 0), 'elbow_L': (-54.0, 0, -18.0), 'hand_L': (8.0, 0, 0),
            'shoulder_R': (-44.0, -30.0, 0), 'elbow_R': (-54.0, 0, 18.0), 'hand_R': (8.0 - 10.0 * sw, 0, 0),
            'thumb_R': (-42.0 * sw, 0, 0),
            'hip_L': hip_L, 'knee_L': knee_L, 'foot_L': (-knee_L[0] * 0.45, 0, 0),
            'hip_R': hip_R, 'knee_R': knee_R, 'foot_R': (-knee_R[0] * 0.45, 0, 0),
        }, f)
        p_dist = 0.36
        px = -0.02 + math.sin(math.radians(8.0)) * p_dist
        py = ry - math.cos(math.radians(8.0)) * p_dist
        pz = 0.99 + bob - (0.03 if f >= 56 else 0.0)
        key_phone_world(f, (px, py, pz), (24.0, 0.0, -8.0))

    set_face_v3(xj, 0,  mouth='smug_grin', eye_squint_z=0.68, gaze=(0.0, -0.014), brow_L=(0.01, -0.06), brow_R=(0.01, 0.06), blush_scale=1.1)
    animate_blink(xj, 22, eye_sx=1.0, eye_sz=0.68)
    set_face_v3(xj, 38, mouth='happy_open', eye_squint_z=0.62, gaze=(0.0, -0.016), happy_arcs=True, brow_L=(0.014, -0.04), brow_R=(0.014, 0.04), head_squash=(1.04, 1.04, 0.96), blush_scale=1.25)
    set_face_v3(xj, 54, mouth='smug_grin', eye_squint_z=0.72, gaze=(0.0, -0.014), happy_arcs=False, brow_L=(0.01, -0.05), brow_R=(0.01, 0.05), head_squash=(1.0, 1.0, 1.0))

    set_phone_screen(phone, 's1', 56)
    set_tv_static(xj, 0.0, 55, seed_val=0.0)
    set_tv_static(xj, 0.92, 56, seed_val=7.3)
    set_elec_arcs_vis(xj, True, 56)
    key_zap_light(55, (0.0, 0.36, 0.34), 0.0)
    key_zap_light(56, (0.0, 0.36, 0.34), 48.0)
    key_zap_light(64, (0.0, 0.36, 0.34), 22.0)
    key_zap_light(111, (0.0, 0.36, 0.34), 18.0)
    set_face_v3(xj, 56, mouth='uhoh_o', mouth_scale=(1.2, 1.0, 1.25), eye_scale=1.26, eye_squint_z=1.18, pupil_scale=0.52, gaze=(0.0, -0.022), brow_L=(0.036, 0.22), brow_R=(0.036, -0.22), head_squash=(0.90, 0.90, 1.14), sweat=1)
    set_face_v3(xj, 62, mouth='uhoh_o', mouth_scale=(1.05, 1.0, 1.08), eye_scale=1.18, eye_squint_z=1.10, pupil_scale=0.58, gaze=(0.0, -0.022), brow_L=(0.030, 0.18), brow_R=(0.030, -0.18), head_squash=(1.04, 1.04, 0.96), sweat=1)
    set_face_v3(xj, 72, mouth='uhoh_o', eye_scale=1.12, eye_squint_z=1.02, pupil_scale=0.66, gaze=(0.0, -0.020), brow_L=(0.024, 0.14), brow_R=(0.024, -0.14), head_squash=(1.0, 1.0, 1.0), sweat=1)

    # =========================================================================
    # S02 (f=112..219): Match-cut from S01 stiff standing -> gingerly awkward numb shuffle -> f=167 SWIPE #2 (x4) Rubber Noodle Wobble!
    # =========================================================================
    set_cam_key(cam, 111, loc=(-0.50, -2.08, 0.90), look_at=(0.02, 0.36, 0.76), lens=31.0)
    set_cam_key(cam, 112, loc=(0.92, -3.15, 1.12), look_at=(0.0, 0.25, 0.78), lens=26.0)
    set_cam_key(cam, 166, loc=(0.88, -3.55, 1.08), look_at=(0.0, -0.60, 0.76), lens=26.0)
    set_cam_key(cam, 219, loc=(0.76, -3.85, 1.04), look_at=(0.0, -1.14, 0.76), lens=26.0)
    make_cam_step_cut(cam, 112)

    set_leg_mode(xj, 'rigid', 112)
    set_leg_mode(xj, 'noodle', 167)
    set_phone_screen(phone, 's2', 167)
    set_tv_static(xj, 1.0, 167, seed_val=42.0)

    key_zap_light(112, (0.0, 0.36, 0.34), 18.0)
    key_zap_light(166, (0.0, -0.64, 0.34), 24.0)
    key_zap_light(167, (0.0, -0.66, 0.34), 56.0)
    key_zap_light(178, (0.0, -0.78, 0.34), 28.0)
    key_zap_light(219, (0.0, -1.16, 0.34), 30.0)

    for f in range(112, 220):
        if f < 167:
            # Seamless match from S01 f=111 (ry=0.36, rot_z=-8 deg, stiff bent knees, trembling!)
            # Brief 6-frame tense freeze (f=112..117), then 4 tiny, stiff, side-rocking penguin numb baby-steps (f=118..166)!
            dt_s = max(0, f - 117)
            u_walk = dt_s / 49.0  # 0.0 -> 1.0 across 49 frames
            n_steps = 4.0
            raw_step = u_walk * n_steps
            step_i = min(int(raw_step), 3)
            loc_u = raw_step - step_i
            # Hesitant stop-start shuffle per step: pause slightly, gingerly inch foot forward, plant & wince!
            step_ease = loc_u * loc_u * (3.0 - 2.0 * loc_u)
            prog = (step_i + step_ease) / n_steps

            ry = 0.36 - 1.00 * prog  # 0.36 -> -0.64 little by little!
            sgn = 1.0 if (step_i % 2 == 0) else -1.0
            # Heavy penguin side-to-side body tilt to peel stiff numb leg off the floor!
            ramp = min(1.0, dt_s / 10.0)
            rock = math.sin(loc_u * math.pi) * sgn * ramp
            # Micro-tremble shiver in the stiff legs & knees throughout!
            vib = math.sin(f * 2.4) * 0.55
            bob = 0.014 * abs(rock) + 0.005 * vib
            rx_shift = 0.055 * rock
            yaw_deg = -8.0 * (1.0 - min(1.0, u_walk * 2.5)) + 9.0 * rock

            # Stiff peg-legged baby shuffle: one leg lifts slightly & stiffly forward while standing leg trembles
            lift_L = max(0.0, math.sin(loc_u * math.pi)) * (1.0 if sgn > 0 else 0.0) * ramp
            lift_R = max(0.0, math.sin(loc_u * math.pi)) * (1.0 if sgn < 0 else 0.0) * ramp
            hip_L = (-8.0 - 11.0 * lift_L, 6.0 - 4.0 * lift_L + 2.2 * vib, 0)
            knee_L = (16.0 - 4.0 * lift_L, 0, 0)  # stays stiffly locked!
            hip_R = (-8.0 - 11.0 * lift_R, -6.0 + 4.0 * lift_R - 2.2 * vib, 0)
            knee_R = (16.0 - 4.0 * lift_R, 0, 0)

            # Left arm gradually sticks slightly out for awkward balance while right hand clutches phone & swipes #2!
            bal = min(1.0, max(0.0, (f - 122) / 18.0))
            sw2 = math.sin(((f - 161) / 6.0) * math.pi) if f >= 161 else 0.0

            key_transform(xj['root'], f, loc=(rx_shift, ry, 0.0), rot=(0, 0, math.radians(yaw_deg)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.635 + bob),
                'pelvis': (2.0, 12.0 * rock + 1.5 * vib, 4.0 * rock),
                'torso': (18.0 - 3.0 * u_walk, 10.0 * rock + 2.0 * vib, 0),
                'chest': (4.0, 4.0 * rock, 0),
                'neck': (4.0, -3.0 * rock, 0),
                'head': (24.0 - 6.0 * u_walk, -8.0 * rock + 2.0 * vib, 0),
                'shoulder_L': (-44.0 + 18.0 * bal, 30.0 - 78.0 * bal - 10.0 * rock, 0),
                'elbow_L': (-54.0 + 26.0 * bal, 0, -18.0 * (1.0 - bal)),
                'hand_L': (8.0, 0, 0),
                'shoulder_R': (-44.0 - 6.0 * bal, -30.0 + 8.0 * bal, 0),
                'elbow_R': (-54.0 + 4.0 * bal, 0, 18.0),
                'hand_R': (8.0 - 12.0 * sw2, 0, 0),
                'thumb_R': (-45.0 * sw2, 0, 0),
                'hip_L': hip_L, 'knee_L': knee_L, 'foot_L': (-knee_L[0] * 0.45 + 6.0 * lift_L, 0, 0),
                'hip_R': hip_R, 'knee_R': knee_R, 'foot_R': (-knee_R[0] * 0.45 + 6.0 * lift_R, 0, 0),
            }, f)
            p_dist = 0.38
            px = rx_shift - 0.02 - 0.16 * bal - math.sin(math.radians(yaw_deg)) * p_dist
            py = ry - math.cos(math.radians(yaw_deg)) * p_dist
            key_phone_world(f, (px, py, 0.96 + bob + 0.01 * bal), (24.0, -6.0 * rock, yaw_deg))
        else:
            t = (f - 167) / 30.0
            u = (f - 167) / 52.0
            ry = -0.64 - 0.52 * u  # smoothly staggers from -0.64 -> -1.16 into S03!
            sway = math.sin(2.0 * math.pi * 1.45 * t)
            sway2 = math.cos(2.0 * math.pi * 2.90 * t)
            rx_shift = 0.15 * sway
            pelvis_z = 0.62 - 0.025 * abs(sway)
            key_transform(xj['root'], f, loc=(rx_shift, ry, 0.0), rot=(0, 0, math.radians(-10.0 * sway)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, pelvis_z),
                'pelvis': (5.0 * sway2, 20.0 * sway, 0), 'torso': (12.0 + 5.0 * abs(sway), 15.0 * sway, 0),
                'chest': (5.0, 6.0 * sway, 0), 'neck': (0, -8.0 * sway, 0), 'head': (8.0, -14.0 * sway, 8.0 * sway),
                'shoulder_L': (-15.0 + 30.0 * sway2, -72.0 - 18.0 * sway, 18.0 * sway),
                'elbow_L': (-22.0 - 15.0 * abs(sway), 0, 0), 'hand_L': (0, 0, 15.0 * sway2),
                'shoulder_R': (-58.0 + 8.0 * sway2, -16.0 + 10.0 * sway, 0),
                'elbow_R': (-44.0, 0, 14.0), 'hand_R': (12.0, 0, 0), 'thumb_R': (0, 0, 0),
            }, f)
            key_phone_world(f, (rx_shift - 0.14 + 0.14 * sway, ry - 0.42, pelvis_z + 0.44 + 0.04 * sway2), (16.0, -16.0 * sway, -10.0 * sway))

    animate_noodle_wobble(xj, 167, 219)
    # Match S01 f=111 tense expression -> nervous wincing balance face -> addicted glance at phone -> full panic on f=167!
    set_face_v3(xj, 112, mouth='uhoh_o', eye_scale=1.12, eye_squint_z=1.00, pupil_scale=0.66, gaze=(0.0, -0.020), brow_L=(0.024, 0.14), brow_R=(0.024, -0.14), sweat=1)
    set_face_v3(xj, 128, mouth='grit_teeth', mouth_scale=(1.02, 1.0, 0.96), eye_scale=1.06, eye_squint_z=0.72, pupil_scale=0.76, gaze=(0.0, -0.022), brow_L=(-0.004, -0.20), brow_R=(-0.004, 0.20), sweat=2)
    set_face_v3(xj, 156, mouth='uhoh_o', mouth_scale=(0.88, 1.0, 0.88), eye_scale=1.08, eye_squint_z=0.84, pupil_scale=0.82, gaze=(-0.010, -0.018), brow_L=(0.018, 0.10), brow_R=(0.018, -0.10), sweat=2)
    set_face_v3(xj, 167, mouth='grit_teeth', mouth_scale=(1.15, 1.0, 1.12), eye_scale=1.22, eye_squint_z=1.08, pupil_scale=0.58, gaze=(-0.016, -0.010), brow_L=(0.032, 0.24), brow_R=(0.032, -0.24), head_squash=(1.08, 1.08, 0.92), sweat=2)
    set_face_v3(xj, 184, mouth='scream_huge', mouth_scale=(0.95, 1.0, 0.92), eye_scale=1.20, eye_squint_z=1.12, pupil_scale=0.54, gaze=(0.018, -0.008), brow_L=(0.036, 0.26), brow_R=(0.036, -0.26), head_squash=(0.94, 0.94, 1.08), sweat=2)
    set_face_v3(xj, 202, mouth='grit_teeth', mouth_scale=(1.18, 1.0, 1.15), eye_scale=1.22, eye_squint_z=1.05, pupil_scale=0.56, gaze=(-0.018, -0.012), brow_L=(0.034, 0.25), brow_R=(0.034, -0.25), head_squash=(1.06, 1.06, 0.94), sweat=2)

    # =========================================================================
    # S03 (f=220..324): Bass drop -> SWIPE #3 (x8) -> Knee slam + Face-UP phone slide!
    # =========================================================================
    set_cam_key(cam, 219, loc=(0.76, -3.85, 1.04), look_at=(0.0, -1.14, 0.76), lens=26.0)
    set_cam_key(cam, 220, loc=(-1.42, -3.55, 0.82), look_at=(-0.05, -1.55, 0.62), lens=26.0)
    set_cam_key(cam, 236, loc=(-1.38, -3.65, 0.68), look_at=(-0.06, -1.72, 0.50), lens=26.0)
    set_cam_key(cam, 285, loc=(-1.32, -3.72, 0.60), look_at=(-0.08, -1.86, 0.44), lens=27.0)
    set_cam_key(cam, 324, loc=(-1.28, -3.72, 0.58), look_at=(-0.08, -1.88, 0.42), lens=28.0)
    make_cam_step_cut(cam, 220)

    set_leg_mode(xj, 'rigid', 220)
    set_phone_screen(phone, 's3', 226)
    set_vis_tree(imp_fx['root'], False, 233)
    set_vis_tree(imp_fx['root'], True, 234)
    set_vis_tree(imp_fx['root'], False, 249)
    for f_i in range(234, 249):
        iu = (f_i - 234) / 14.0
        sc = 0.35 + 1.35 * (1.0 - (1.0 - iu) ** 2)
        key_transform(imp_fx['root'], f_i, loc=(0.0, -1.34 - 0.28 * iu, 0.03), rot=(0, 0, iu * 1.4), scale=(sc, sc, 1.0 - 0.55 * iu))

    key_zap_light(220, (0.0, -1.16, 0.34), 26.0)
    key_zap_light(226, (0.0, -1.20, 0.34), 68.0)
    key_zap_light(234, (0.0, -1.34, 0.24), 85.0)
    key_zap_light(252, (0.0, -1.52, 0.24), 34.0)
    key_zap_light(274, (0.0, -1.52, 0.24), 62.0)
    key_zap_light(286, (0.0, -1.52, 0.24), 30.0)
    key_zap_light(324, (0.0, -1.52, 0.24), 28.0)

    for f in range(220, 325):
        if f < 227:
            u = (f - 220) / 6.0
            ry = -1.16 - 0.04 * u
            sw3 = math.sin(u * math.pi)
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.61), 'pelvis': (6.0, 0, 0), 'torso': (14.0, 0, 0), 'chest': (6.0, 0, 0),
                'neck': (2.0, 0, 0), 'head': (14.0, 0, 0),
                'shoulder_L': (-44.0, 20.0, 0), 'elbow_L': (-48.0, 0, -12.0), 'hand_L': (8.0, 0, 0),
                'shoulder_R': (-46.0, -20.0, 0), 'elbow_R': (-48.0, 0, 12.0), 'hand_R': (8.0 - 15.0 * sw3, 0, 0),
                'thumb_R': (-48.0 * sw3, 0, 0),
                'hip_L': (-18.0, -6.0, 0), 'knee_L': (32.0, 0, 0), 'foot_L': (-14.0, 0, 0),
                'hip_R': (-18.0, 6.0, 0), 'knee_R': (32.0, 0, 0), 'foot_R': (-14.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.02, ry - 0.38, 0.96), (22.0, 0.0, 0.0))
        elif f <= 234:
            u = (f - 227) / 7.0
            e = u * u
            ry = -1.20 - 0.14 * e
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.61 - 0.24 * e), 'pelvis': (6.0 + 10.0 * e, 0, 0),
                'torso': (14.0 + 18.0 * e, 0, 0), 'chest': (6.0 + 8.0 * e, 0, 0),
                'neck': (-8.0 * e, 0, 0), 'head': (14.0 - 20.0 * e, 0, 0),
                'shoulder_L': (-44.0 - 24.0 * e, -18.0 * e, 0), 'elbow_L': (-48.0 + 20.0 * e, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-46.0 - 38.0 * e, 10.0 * e, 0), 'elbow_R': (-48.0 + 28.0 * e, 0, 0), 'hand_R': (0, 0, 0),
                'thumb_R': (0, 0, 0),
                'hip_L': (-18.0 - 6.0 * e, -6.0, 0), 'knee_L': (32.0 + 74.0 * e, 0, 0), 'foot_L': (-14.0 + 28.0 * e, 0, 0),
                'hip_R': (-18.0 - 6.0 * e, 6.0, 0), 'knee_R': (32.0 + 74.0 * e, 0, 0), 'foot_R': (-14.0 + 28.0 * e, 0, 0),
            }, f)
            key_phone_world(f, (-0.04 - 0.04 * u, ry - 0.40 - 0.14 * u, 0.96 - 0.16 * u + 0.08 * math.sin(u * math.pi)), (22.0 + 18.0 * u, 10.0 * u, 40.0 * u))
        else:
            dt = f - 234
            se = 1.0 - (1.0 - min(1.0, dt / 18.0)) ** 3
            ry = -1.34 - 0.18 * se
            vib = math.sin(dt * 2.4) * (1.0 if dt < 45 else 0.55)
            lu = max(0.0, min(1.0, (f - 290) / 14.0))
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.375), 'pelvis': (16.0 + 4.0 * lu, 1.5 * vib, 0),
                'torso': (24.0 - 6.0 * lu + 3.0 * vib, 2.0 * vib, 0), 'chest': (10.0, 0, 0),
                'neck': (-10.0 - 8.0 * lu, 0, 0), 'head': (16.0 - 24.0 * lu, 2.5 * vib, 0),
                'shoulder_L': (-38.0 - 18.0 * lu, 20.0 - 12.0 * lu, 0), 'elbow_L': (-32.0 + 16.0 * lu, 0, -10.0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-38.0 - 34.0 * lu, -20.0 + 10.0 * lu, 0), 'elbow_R': (-32.0 + 22.0 * lu, 0, 10.0), 'hand_R': (0, 0, 0),
                'hip_L': (-24.0, -7.0, 0), 'knee_L': (106.0, 0, 0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-24.0, 7.0, 0), 'knee_R': (106.0, 0, 0), 'foot_R': (16.0, 0, 0),
            }, f)
            if f <= 244:
                pu = (f - 234) / 10.0
                key_phone_world(f, (-0.08 - 0.03 * pu, -1.74 - 0.24 * pu, 0.80 * (1.0 - pu * pu) + 0.012), (40.0 + 50.0 * pu, 10.0 * (1.0 - pu), 40.0 + 134.0 * pu))
            elif f <= 253:
                pu = (f - 244) / 9.0
                key_phone_world(f, (-0.11 - 0.025 * pu, -1.98 - 0.14 * pu, 0.012 + 0.095 * math.sin(pu * math.pi)), (90.0, 0.0, 174.0 - 4.0 * pu))
            elif f <= 268:
                pu = (f - 253) / 15.0
                pe = 1.0 - (1.0 - pu) ** 2
                key_phone_world(f, (-0.135 - 0.045 * pe, -2.12 - 0.06 * pe, 0.012), (90.0, 0.0, 170.0 - 4.0 * pe))
            else:
                key_phone_world(f, (-0.18, -2.18, 0.012), (90.0, 0.0, 166.0))

    set_face_v3(xj, 220, mouth='grit_teeth', eye_scale=1.18, eye_squint_z=1.05, pupil_scale=0.58, gaze=(0.0, -0.014), brow_L=(0.03, 0.22), brow_R=(0.03, -0.22), sweat=2)
    set_face_v3(xj, 234, mouth='scream_huge', mouth_scale=(1.18, 1.0, 1.15), squeeze_eyes=True, brow_L=(-0.01, -0.32), brow_R=(-0.01, 0.32), head_squash=(1.14, 1.14, 0.86), sweat=2)
    set_face_v3(xj, 244, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.18), squeeze_eyes=True, brow_L=(-0.008, -0.28), brow_R=(-0.008, 0.28), head_squash=(1.0, 1.0, 1.0), sweat=2)
    set_face_v3(xj, 294, mouth='uhoh_o', mouth_scale=(0.85, 1.0, 0.85), squeeze_eyes=False, eye_scale=1.16, eye_squint_z=0.92, pupil_scale=0.82, gaze=(-0.008, -0.016), brow_L=(0.026, 0.16), brow_R=(0.026, -0.16), sweat=2)

    # =========================================================================
    # S04 (f=325..426): Front low-angle floor crawl -> hand on floor + desperate SWIPE #4 (x16)!
    # =========================================================================
    set_cam_key(cam, 324, loc=(-1.28, -3.72, 0.58), look_at=(-0.08, -1.88, 0.42), lens=28.0)
    set_cam_key(cam, 325, loc=(0.24, -3.98, 0.42), look_at=(-0.06, -1.90, 0.36), lens=25.5, dof_dist=1.95, fstop=4.5)
    set_cam_key(cam, 374, loc=(0.20, -3.82, 0.40), look_at=(-0.08, -1.98, 0.35), lens=26.2, dof_dist=1.80, fstop=4.0)
    set_cam_key(cam, 384, loc=(0.18, -3.78, 0.40), look_at=(-0.08, -1.98, 0.35), lens=26.5, dof_dist=1.78, fstop=4.0)
    set_cam_key(cam, 400, loc=(0.22, -3.92, 0.46), look_at=(-0.04, -1.85, 0.44), lens=25.0, dof_dist=1.95, fstop=4.8)
    set_cam_key(cam, 426, loc=(0.22, -3.94, 0.46), look_at=(-0.04, -1.85, 0.44), lens=25.0, dof_dist=1.95, fstop=4.8)
    make_cam_step_cut(cam, 325)

    set_leg_mode(xj, 'rigid', 325)
    set_phone_screen(phone, 's4', 376)
    set_vis_tree(imp_fx['root'], False, 397)
    set_vis_tree(imp_fx['root'], True, 398)
    set_vis_tree(imp_fx['root'], False, 427)
    for f_i in range(398, 427):
        iu = (f_i - 398) / 28.0
        sc = 0.80 + 0.42 * math.sin(iu * 12.0) ** 2 + 0.35 * iu
        key_transform(imp_fx['root'], f_i, loc=(0.0, -1.68, 0.04), rot=(0, 0, iu * 4.5), scale=(sc, sc, 1.0))

    key_zap_light(325, (0.0, -1.60, 0.25), 32.0)
    key_zap_light(375, (-0.08, -1.78, 0.25), 48.0)
    key_zap_light(376, (-0.16, -2.20, 0.25), 78.0)
    key_zap_light(386, (0.0, -1.72, 0.25), 24.0)
    key_zap_light(398, (0.0, -1.72, 0.32), 130.0)
    key_zap_light(426, (0.0, -1.72, 0.32), 100.0)

    for f in range(325, 427):
        if f < 376:
            u = (f - 325) / 51.0
            ease = u * u * (3.0 - 2.0 * u)
            ry = -1.50 - 0.14 * ease
            tr = math.sin(f * 2.5) * (0.55 + 0.45 * u)
            tr2 = math.cos(f * 3.1) * (0.45 + 0.35 * u)
            key_transform(xj['root'], f, loc=(0.006 * tr, ry, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.365 - 0.010 * ease), 'pelvis': (24.0, 1.2 * tr, 0),
                'torso': (40.0 + 3.0 * ease, 1.6 * tr2, -5.0), 'chest': (14.0, 0, -5.0 * ease),
                'neck': (-26.0, 0, 4.0), 'head': (-36.0 + 1.8 * tr, 2.5 * tr2, 3.0),
                'shoulder_L': (-76.0 - 3.0 * ease + 1.2 * tr, 6.0 + 1.0 * tr2, 8.0), 'elbow_L': (-10.0, 0, 0), 'hand_L': (-74.0, 0, 0),
                'shoulder_R': (-86.0 + 4.0 * ease + 1.4 * tr, -18.0 - 10.0 * ease + 1.0 * tr2, 22.0 + 10.0 * ease),
                'elbow_R': (-28.0 + 22.0 * ease, 0, 0), 'hand_R': (-28.0, 0, 0), 'thumb_R': (0, 0, 0),
                'hip_L': (-32.0, -8.0, 0), 'knee_L': (104.0 + 2.0 * tr, 0, 0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0), 'knee_R': (104.0 - 2.0 * tr, 0, 0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.18, 0.012), (90.0, 0.0, 166.0))
        elif f <= 385:
            drag = math.sin(((f - 376) / 9.0) * math.pi * 0.5)
            key_transform(xj['root'], f, loc=(0.0, -1.64, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.355), 'pelvis': (24.0, 0, 0), 'torso': (43.0, 0, -5.0), 'chest': (14.0, 0, -5.0),
                'neck': (-26.0, 0, 4.0), 'head': (-36.0 - 4.0 * drag, 0, 3.0),
                'shoulder_L': (-79.0, 6.0, 8.0), 'elbow_L': (-10.0, 0, 0), 'hand_L': (-74.0, 0, 0),
                'shoulder_R': (-82.0 - 9.0 * drag, -28.0, 32.0), 'elbow_R': (-6.0, 0, 0), 'hand_R': (-42.0 - 16.0 * drag, 0, 0), 'thumb_R': (-40.0 * drag, 0, 0),
                'hip_L': (-32.0, -8.0, 0), 'knee_L': (104.0, 0, 0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0), 'knee_R': (104.0, 0, 0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.18 - 0.025 * drag, 0.012), (90.0, 0.0, 166.0 - 2.0 * drag))
        elif f < 398:
            bu = (f - 386) / 11.0
            key_transform(xj['root'], f, loc=(0.0, -1.64, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.360), 'pelvis': (22.0, 0, 0), 'torso': (38.0, 0, -3.0), 'chest': (12.0, 0, -3.0),
                'neck': (-24.0, 0, 2.0), 'head': (-32.0, 6.0 * math.sin(bu * math.pi), 0),
                'shoulder_L': (-74.0, 6.0, 8.0), 'elbow_L': (-10.0, 0, 0), 'hand_L': (-74.0, 0, 0),
                'shoulder_R': (-86.0, -26.0, 30.0), 'elbow_R': (-10.0, 0, 0), 'hand_R': (-40.0, 0, 0),
                'hip_L': (-32.0, -8.0, 0), 'knee_L': (104.0, 0, 0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0), 'knee_R': (104.0, 0, 0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.205, 0.012), (90.0, 0.0, 164.0))
        else:
            dt = f - 398
            jolt, jolt2 = math.sin(dt * 3.1), math.cos(dt * 3.7)
            key_transform(xj['root'], f, loc=(0.018 * jolt2, -1.64 + 0.014 * jolt, 0.0), rot=(0, 0, math.radians(-3.0 + 3.0 * jolt)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.405 + 0.018 * abs(jolt)), 'pelvis': (12.0 + 3.0 * jolt, 4.0 * jolt2, 0),
                'torso': (18.0 + 4.0 * jolt2, 5.0 * jolt, 0), 'chest': (6.0, 3.0 * jolt2, 0),
                'neck': (-10.0, 0, 0), 'head': (-12.0 + 4.0 * jolt, 6.0 * jolt2, 4.0 * jolt),
                'shoulder_L': (-54.0 + 6.0 * jolt, -20.0, 0), 'elbow_L': (-14.0, 0, 0), 'hand_L': (-58.0, 0, 0),
                'shoulder_R': (-82.0 + 10.0 * jolt2, 16.0, 0), 'elbow_R': (-18.0, 0, 0), 'hand_R': (-12.0, 0, 0),
                'hip_L': (-20.0, -9.0, 0), 'knee_L': (100.0 + 5.0 * jolt, 0, 0), 'foot_L': (14.0, 0, 0),
                'hip_R': (-20.0, 9.0, 0), 'knee_R': (100.0 - 5.0 * jolt, 0, 0), 'foot_R': (14.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.205, 0.012), (90.0, 0.0, 164.0))

    set_face_v3(xj, 325, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.18), eye_scale=1.08, eye_squint_z=0.72, pupil_scale=0.82, gaze=(-0.008, -0.018), brow_L=(-0.006, -0.28), brow_R=(-0.006, 0.28), head_squash=(1.04, 1.04, 0.96), sweat=2)
    set_face_v3(xj, 370, mouth='grit_teeth', mouth_scale=(1.32, 1.0, 1.24), eye_scale=1.12, eye_squint_z=0.58, pupil_scale=0.72, gaze=(-0.010, -0.020), brow_L=(-0.012, -0.34), brow_R=(-0.012, 0.34), head_squash=(1.08, 1.08, 0.92), sweat=2, blush_scale=1.35)
    set_face_v3(xj, 384, mouth='relief_smile', mouth_scale=(1.25, 1.0, 1.25), happy_arcs=True, brow_L=(0.022, -0.05), brow_R=(0.022, 0.05), head_squash=(0.98, 0.98, 1.04), sweat=1, blush_scale=1.55)
    set_face_v3(xj, 398, mouth='scream_huge', mouth_scale=(1.28, 1.0, 1.32), happy_arcs=False, eye_scale=1.36, eye_squint_z=1.22, pupil_scale=0.40, gaze=(0.0, 0.0), brow_L=(0.044, 0.28), brow_R=(0.044, -0.28), head_squash=(0.88, 0.88, 1.18), sweat=2, blush_scale=0.8)
    set_face_v3(xj, 426, mouth='scream_huge', mouth_scale=(1.26, 1.0, 1.28), eye_scale=1.35, eye_squint_z=1.20, pupil_scale=0.42, gaze=(0.0, 0.0), brow_L=(0.042, 0.28), brow_R=(0.042, -0.28), head_squash=(0.92, 0.92, 1.12), sweat=2)

    # =========================================================================
    # S05 (f=427..631, 14.21s..21.05s):
    # S05a (f=427..523): Painful desperate arm-crawl dragging dead TV-static legs across Dorm 404 (x32)!
    # S05b (f=524..631): Crawls painfully past shocked Roommate (dropping yellow shower basin) -> f=576 SWIPE #6 (x64)!
    # =========================================================================
    set_cam_key(cam, 426, loc=(0.22, -3.94, 0.46), look_at=(-0.04, -1.85, 0.44), lens=25.0, dof_dist=1.95, fstop=4.8)
    # S05a wider low side-front tracking camera showing FULL crawling Xiaojiu + pulling arms + dragging snowy legs + floor phone!
    set_cam_key(cam, 427, loc=(-1.72, -4.18, 0.72), look_at=(-0.05, -2.00, 0.32), lens=24.0)
    set_cam_key(cam, 523, loc=(-1.62, -4.45, 0.68), look_at=(-0.02, -2.65, 0.32), lens=24.0)
    make_cam_step_cut(cam, 427)

    # S05b wide hero 2-shot: Shocked Roommate facing 3/4 toward camera (-0.56, -2.55) + Painfully crawling Xiaojiu inching past on right!
    set_cam_key(cam, 524, loc=(0.82, -4.48, 0.96), look_at=(-0.18, -2.55, 0.64), lens=24.0)
    set_cam_key(cam, 576, loc=(0.90, -4.48, 0.92), look_at=(-0.14, -2.68, 0.62), lens=24.0)
    set_cam_key(cam, 631, loc=(0.95, -4.48, 0.90), look_at=(-0.12, -2.80, 0.60), lens=24.0)
    make_cam_step_cut(cam, 524)

    set_leg_mode(xj, 'rigid', 427)
    set_vis_tree(mate['root'], True, 524)
    set_vis_tree(basin, True, 524)
    set_phone_screen(phone, 's5', 576)

    # S05a + S05b Desperate Arm-Crawl Animation (f=427..631) — alternating hand pulls + heavy torso heave + dragging dead legs!
    for f in range(427, 632):
        dt_f = f - 427
        # Faster frantic crawling after x64 zap at f=576!
        crawl_ph = dt_f * 0.24 if f < 576 else (576 - 427) * 0.24 + (f - 576) * 0.34
        stroke = math.sin(crawl_ph)          # +1 = Left arm reaches forward, -1 = Right arm reaches forward
        pull_pulse = math.sin(crawl_ph * 2.0)  # surges forward on each hand pull!
        lift = abs(math.cos(crawl_ph))       # chest lifts slightly during arm pull
        buzz = math.sin(f * 4.2)

        if f <= 523:
            u = (f - 427) / 96.0
            rx = -0.06 * math.sin(u * math.pi) + 0.035 * stroke
            ry = -1.62 - 0.95 * u - 0.035 * pull_pulse
            yaw = -8.0 * math.cos(u * math.pi) + 7.5 * stroke
        else:
            u = (f - 524) / 107.0
            rx = 0.28 + 0.04 * stroke
            ry = -1.72 - 1.32 * u - 0.040 * pull_pulse
            yaw = 6.0 * math.cos(u * math.pi) + 8.0 * stroke

        sw6 = math.sin(((f - 571) / 8.0) * math.pi) if 571 <= f <= 579 else 0.0
        # Stay firmly grounded on the glossy floor (Z=0.0, zero floating hover!)
        key_transform(xj['root'], f, loc=(rx, ry, 0.0), rot=(0, 0, math.radians(yaw)))

        # Alternating army-crawl arms: one reaches forward flat on tiles, other bends & pulls body forward!
        # Left arm reaches when stroke > 0, pulls back when stroke < 0
        sh_L_x = -102.0 - 34.0 * stroke
        sh_L_y = 26.0 + 18.0 * stroke
        el_L_x = -46.0 + 30.0 * stroke   # straighter (-16 deg) when reaching, bent (-76 deg) when pulling!
        hd_L_x = -42.0 - 22.0 * stroke

        # Right arm alternates opposite (-stroke), and snaps to flick phone on f=571..579!
        sh_R_x = (-102.0 + 34.0 * stroke) * (1.0 - sw6) + (-128.0) * sw6
        sh_R_y = (-26.0 + 18.0 * stroke) * (1.0 - sw6) + (-14.0) * sw6
        el_R_x = (-46.0 - 30.0 * stroke) * (1.0 - sw6) + (-18.0) * sw6
        hd_R_x = (-42.0 + 22.0 * stroke) * (1.0 - sw6) + (-58.0) * sw6

        apply_body_pose_v3(xj, {
            'pelvis_loc': (0.0, 0.0, 0.205 + 0.024 * lift),
            'pelvis': (82.0 - 4.0 * lift, 9.0 * stroke + 2.5 * buzz, -7.0 * stroke),
            'torso': (8.0 + 4.0 * lift, 7.0 * stroke, -11.0 * stroke),
            'chest': (-8.0, 4.0 * stroke, -8.0 * stroke),
            'neck': (-26.0, 0.0, 5.0 * stroke),
            'head': (-34.0 + 5.0 * lift, 6.0 * stroke, -18.0 if f >= 542 else 4.0 * stroke),
            'shoulder_L': (sh_L_x, sh_L_y, 10.0 * stroke), 'elbow_L': (el_L_x, 0, -14.0), 'hand_L': (hd_L_x, 0, 0),
            'shoulder_R': (sh_R_x, sh_R_y, 10.0 * stroke), 'elbow_R': (el_R_x, 0, 14.0),  'hand_R': (hd_R_x, 0, 0),
            'thumb_R': (-48.0 * sw6, 0, 0),
            # Completely dead-weight stiff TV-static legs dragging helplessly along floor tiles!
            'hip_L': (5.0 + 4.5 * buzz, -9.0 - 2.0 * stroke, 0.0), 'knee_L': (6.0 + 3.5 * buzz, 0, 0), 'foot_L': (28.0, 0, 0),
            'hip_R': (5.0 - 4.5 * buzz, 9.0 - 2.0 * stroke, 0.0),  'knee_R': (6.0 - 3.5 * buzz, 0, 0), 'foot_R': (28.0, 0, 0),
        }, f)
        # Phone lies flat FACE-UP on the glossy tiles right ahead of his crawling hands, pushed forward step by step!
        phone_push = 0.04 * max(0.0, -stroke)
        key_phone_world(f, (rx - 0.10, ry - 0.88 - phone_push, 0.012), (90.0, 0.0, 168.0 + yaw * 0.5))
        key_zap_light(f, (rx, ry + 0.35, 0.22), 58.0 + 28.0 * abs(buzz))

    # Painful, suffering, straining facial expressions throughout S05 (ZERO smiling!!):
    set_face_v3(xj, 427, mouth='grit_teeth', mouth_scale=(1.28, 1.0, 1.24), squeeze_eyes=True, brow_L=(-0.012, -0.34), brow_R=(-0.012, 0.34), head_squash=(1.05, 1.05, 0.94), sweat=2, blush_scale=1.35)
    set_face_v3(xj, 468, mouth='grit_teeth', mouth_scale=(1.32, 1.0, 1.22), squeeze_eyes=False, eye_scale=1.10, eye_squint_z=0.52, pupil_scale=0.66, gaze=(0.0, -0.016), brow_L=(-0.014, -0.34), brow_R=(-0.014, 0.34), head_squash=(1.04, 1.04, 0.96), sweat=2, blush_scale=1.50)
    set_face_v3(xj, 524, mouth='grit_teeth', mouth_scale=(1.26, 1.0, 1.18), squeeze_eyes=False, eye_scale=1.16, eye_squint_z=0.66, pupil_scale=0.62, gaze=(-0.014, -0.010), brow_L=(0.026, 0.24), brow_R=(0.026, -0.24), head_squash=(1.0, 1.0, 1.0), sweat=2, blush_scale=1.40)
    set_face_v3(xj, 576, mouth='scream_huge', mouth_scale=(1.30, 1.0, 1.32), squeeze_eyes=True, brow_L=(-0.010, -0.36), brow_R=(-0.010, 0.36), head_squash=(0.94, 0.94, 1.10), sweat=2, blush_scale=1.55)
    set_face_v3(xj, 608, mouth='grit_teeth', mouth_scale=(1.34, 1.0, 1.26), squeeze_eyes=True, brow_L=(-0.014, -0.36), brow_R=(-0.014, 0.36), head_squash=(1.04, 1.04, 0.95), sweat=2, blush_scale=1.55)

    # S05b Shocked Roommate facing 3/4 RIGHT TOWARD CAMERA & XIAOJIU (+24 deg Z) + Popping Yellow Shower Basin!
    for f in range(524, 632):
        hop, basin_pop, head_turn = 0.0, 0.0, 0.0
        if f >= 546:
            du = (f - 546) / 14.0
            hop = 0.16 * math.sin(min(1.0, du) * math.pi)
            bu = (f - 546) / 24.0
            basin_pop = 0.34 * math.sin(min(1.0, bu) * math.pi)
            head_turn = -18.0 * min(1.0, (f - 546) / 36.0)
        key_transform(mate['root'], f, loc=(-0.56, -2.55, hop), rot=(0, 0, math.radians(24.0)))
        key_transform(mate['torso'], f, rot=(math.radians(-8.0 if f >= 546 else 0.0), 0, 0))
        key_transform(mate['head'], f, rot=(math.radians(14.0), 0, math.radians(head_turn)))
        arm_up = -64.0 if f >= 546 else -44.0
        for side, sx in (('L', 1), ('R', -1)):
            key_transform(mate['arms'][side]['shoulder'], f, rot=(math.radians(arm_up), math.radians(sx * 18.0), 0))
            key_transform(mate['arms'][side]['elbow'], f, rot=(math.radians(-42.0), 0, 0))
        # Yellow shower basin held cleanly in front-right of roommate -> pops 34cm into air!
        bx = -0.56 - math.sin(math.radians(24.0)) * 0.36
        by = -2.55 - math.cos(math.radians(24.0)) * 0.36
        key_transform(basin, f, loc=(bx, by, 0.80 + hop + basin_pop), rot=(math.radians(22.0 * basin_pop), math.radians(-16.0 * basin_pop), 0))

    # Continuous 30fps TV Static & Electric Arcs (f=56..631)!
    for f in range(56, 632):
        set_tv_static(xj, 0.92 if f < 167 else 1.0, f, seed_val=float((f * 37) % 997) * 0.73)
        arc_sc = 0.85 if f < 167 else (1.15 if f < 226 else (1.42 if f < 398 else 1.95))
        for ai, arc in enumerate(xj['elec_arcs']):
            ang = (f * 0.68 + ai * 1.45) % (2.0 * math.pi)
            flick = arc_sc * (0.78 + 0.55 * ((f + ai * 3) % 2))
            key_transform(arc, f, rot=(0.45 * math.sin(ang), -0.45 * math.cos(ang), ang), scale=(flick, flick, flick))

    return scene


def main():
    aspect, proofs, f_start, f_end, samples = parse_args()
    out_dir = ROOT / 'frames' / f'full_{aspect}'
    proof_dir = ROOT / 'frames' / 'proofs_full'
    out_dir.mkdir(parents=True, exist_ok=True)
    proof_dir.mkdir(parents=True, exist_ok=True)

    scene = build_scene_a(aspect=aspect, samples=12 if proofs else samples)
    if proofs:
        for f in (60, 465, 554, 584):
            scene.frame_set(f)
            p = proof_dir / f'sceneA_{aspect}_f{f:04d}.png'
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            print(f'PROOF: {p}', flush=True)
    else:
        for f in range(f_start, f_end + 1):
            p = out_dir / f'f_{f:04d}.png'
            if p.exists() and p.stat().st_size > 20000:
                continue
            scene.frame_set(f)
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            if (f - f_start) % 30 == 0 or f == f_end:
                print(f'SceneA[{aspect}] {f}/{f_end}', flush=True)


if __name__ == '__main__':
    main()
