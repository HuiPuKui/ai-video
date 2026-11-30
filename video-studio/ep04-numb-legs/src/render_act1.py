"""EP04 Act 1 High-Quality Cycles Blender Renderer (0.00s..14.21s, 427 frames, 1080x1920 @ 30fps).

Supports CLI arguments after `--`:
  --proofs               Render 8 hero audit frames cleanly at 1080x1920 (samples=8) to verify contact & framing!
  --start N --end M      Render frame range [N..M] inclusive at full cinema quality (samples=12, OpenImageDenoise)!

Choreography (100% locked to ear-verified Hall of the Mountain King accents):
- S01 (f=0..111,   0.00..3.72s): Steps out of open bathroom doorway -> tiny tingle smug grin -> f=56 SWIPE #1 (x2) -> TV Static Snow + cyan lightning snap!
- S02 (f=112..219, 3.72..7.34s): Walks into sunny Dorm 404 glued to phone -> f=167 SWIPE #2 (x4) -> Rubber S-curve Noodle Legs drunken wobbling!
- S03 (f=220..324, 7.34..10.83s): Heavy bass drop -> f=226 SWIPE #3 (x8) -> f=234 KNEE SLAM & FLOOR SLIDE -> phone tumbles & slides 1m ahead face-up!
- S04 (f=325..426, 10.83..14.21s): FRONT LOW-ANGLE FLOOR HERO SHOT (DOF!) -> left hand planted trembling on floor, right arm reaching straining toward glowing phone ->
                                   f=376 DESPERATE SWIPE #4 (x16) -> 10-frame blissful smile -> f=398 x16 ELECTRIC SHOCK FREEZE-CLIMAX!
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
RAW_DIR = ROOT / 'frames' / 'act1_raw'
PROOF_DIR = ROOT / 'frames' / 'act1_proofs'
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROOF_DIR.mkdir(parents=True, exist_ok=True)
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


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    proofs = '--proofs' in argv
    f_start, f_end = 0, 426
    if '--start' in argv:
        f_start = int(argv[argv.index('--start') + 1])
    if '--end' in argv:
        f_end = int(argv[argv.index('--end') + 1])
    return proofs, f_start, f_end


def set_phone_screen(phone, active_key, frame):
    for k, obj in phone['screens'].items():
        key_visible(obj, frame, k == active_key)


def set_cam_key(cam, frame, loc, look_at, lens=42.0, dof_dist=None, fstop=2.8):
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


def _iter_action_fcurves(anim_data):
    if not anim_data or not anim_data.action:
        return []
    act = anim_data.action
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    fcs = []
    if hasattr(act, 'layers'):
        for lyr in act.layers:
            for strip in lyr.strips:
                if hasattr(strip, 'channelbags'):
                    for bag in strip.channelbags:
                        fcs.extend(bag.fcurves)
    return fcs


def make_cam_step_cut(cam, f_cut):
    """Ensure instant 1-frame razor-sharp camera cut (zero motion-blur smear across cuts!)."""
    for ad in (cam.animation_data, cam.data.animation_data):
        for fc in _iter_action_fcurves(ad):
            for kp in fc.keyframe_points:
                if abs(kp.co.x - (f_cut - 1)) < 0.01:
                    kp.interpolation = 'CONSTANT'


def _set_vis_tree(obj, vis, frame):
    key_visible(obj, frame, vis)
    for ch in obj.children:
        _set_vis_tree(ch, vis, frame)


def animate_noodle_wobble(rig, f0, f1):
    """Hilarious drunken rubber S-curve noodle-leg wobble (f=167..219) keeping sneakers near floor!"""
    for f in range(f0, f1 + 1):
        t = (f - f0) / 30.0
        sway = math.sin(2.0 * math.pi * 1.45 * t)  # big left-right drunken sway
        # Upper body sways wildly while noodle legs bow like wet elastic spaghetti underneath!
        for side, sx in (('L', 1), ('R', -1)):
            segs = rig['noodle_legs'][side]
            # Hip counters sway with comical outward bow
            hip_y = math.radians(-sway * 24.0 - sx * 10.0)
            hip_x = math.radians(10.0 * math.sin(2.0 * math.pi * 2.9 * t + (0.0 if sx > 0 else 1.6)))
            key_transform(segs[0], f, rot=(hip_x, hip_y, sx * math.radians(8.0 * sway)))
            for si in range(1, 6):
                # Alternating S-curve noodle ripple!
                wave = math.sin(si * 1.18 - t * 18.0 + (0.0 if sx > 0 else 1.2))
                bend_y = math.radians(24.0 * wave + sway * (14.0 if si in (2, 3) else -10.0))
                bend_x = math.radians(16.0 * math.cos(si * 1.1 - t * 15.0))
                key_transform(segs[si], f, rot=(bend_x, bend_y, 0.0))


def build_act1_scene(samples=20):
    clear_scene()
    scene = bpy.context.scene
    configure_eevee_studio(
        scene,
        res_x=1080,
        res_y=1920,
        fps=30,
        samples=samples,
        motion_blur=True,
        shutter=0.14,
        bloom_strength=0.18,
        bloom_threshold=1.20,
        raytracing=True,
    )
    scene.frame_start = 0
    scene.frame_end = 426
    scene.view_settings.exposure = 0.06
    set_world_bg(scene, color='#263348', strength=0.55)

    col_env = ensure_collection('DormEnv')
    col_char = ensure_collection('Characters')
    col_fx = ensure_collection('Effects')

    world_refs = build_dorm_act1_world(col_env)
    xj = create_xiaojiu_v3('Xiaojiu', col=col_char)
    phone = create_hero_phone_v2('HeroPhone', col=col_char)
    imp_fx = create_floor_impact_fx(col_fx)
    cam = make_camera('Act1Cam', lens=42.0, fstop=3.2, dof=False, col=col_env)
    scene.camera = cam

    # Helper to position HeroPhone in world space cleanly (no parent-switching glitches!)
    # When held in hands: synced smoothly to Xiaojiu's torso/hand chest-front world position!
    # When dropped & sliding on floor (f >= 235): independent parabolic bounce & floor slide!
    def key_phone_world(f, loc, rot_deg):
        key_transform(phone['root'], f, loc=loc, rot=tuple(math.radians(a) for a in rot_deg))

    # Helper for dynamic electric leg glow point light
    zap_l = world_refs['leg_zap_light']
    def key_zap_light(f, loc, energy):
        zap_l.location = Vector(loc)
        zap_l.keyframe_insert('location', frame=f)
        zap_l.data.energy = energy
        zap_l.data.keyframe_insert('energy', frame=f)

    # Default hidden floor impact FX
    _set_vis_tree(imp_fx['root'], False, 0)

    # Initial phone screen = s0 (leg x1, 5G, 1% battery!)
    set_phone_screen(phone, 's0', 0)

    # =========================================================================
    # SHOT S01 (f=0..111, 0.00s..3.72s):
    # Steps out of open bathroom doorway -> slight tingle smug grin ->
    # f=56 (1.86s Bar 1 Beat 1) SWIPE #1 (x2) -> INSTANT TV STATIC SNOW FLASH!
    # =========================================================================
    set_leg_mode(xj, 'rigid', 0)
    set_tv_static(xj, 0.0, 0, seed_val=0.0)
    set_elec_arcs_vis(xj, False, 0)
    key_zap_light(0, (0.0, 0.65, 0.35), 0.0)

    # Camera S01: Wide Pixar full-body 3/4 framing (generous headroom for HUD & full sneakers + bathroom doorway + 404 poster!)
    set_cam_key(cam, 0,   loc=(-0.78, -2.55, 1.02), look_at=(0.04, 0.56, 0.86), lens=28.0)
    set_cam_key(cam, 55,  loc=(-0.70, -2.42, 0.98), look_at=(0.04, 0.36, 0.82), lens=29.0)
    # Crisp punch-in on f=56 TV-static snow flash keeping BOTH shocked face AND full sparkling snowy legs 100% framed!
    set_cam_key(cam, 58,  loc=(-0.56, -2.18, 0.92), look_at=(0.02, 0.36, 0.78), lens=30.0)
    set_cam_key(cam, 111, loc=(-0.50, -2.08, 0.90), look_at=(0.02, 0.36, 0.76), lens=31.0)

    # Walking out of doorway (Y: +0.92 -> +0.36) in 2 jaunty steps (f=0..34), then stops & lifts left heel slightly on tiny tingle!
    for f in range(0, 112):
        # Root position along -Y
        if f <= 34:
            u = f / 34.0
            ry = 0.92 - 0.56 * (u * u * (3 - 2 * u))
            bob = abs(math.sin(u * 2.0 * math.pi)) * 0.032
            stride = math.sin(u * 2.0 * math.pi)
            hip_L = (-26.0 * stride, 0, 0)
            knee_L = (max(0.0, 32.0 * stride), 0, 0)
            hip_R = (26.0 * stride, 0, 0)
            knee_R = (max(0.0, -32.0 * stride), 0, 0)
            torso_x = 10.0
            torso_y = 3.0 * stride
            head_x = 12.0  # looking down happily at phone
            head_y = 4.0 * stride
            head_z = 0.0
        elif f < 56:
            # Stopped at Y=0.36, feels tiny mild tingle in left foot -> raises left heel slightly, smirks!
            ry = 0.36
            u2 = (f - 34) / 22.0
            lift = math.sin(u2 * math.pi)
            bob = 0.008 * math.sin(f * 0.25)
            hip_L = (-14.0 * lift, -6.0 * lift, 0)
            knee_L = (24.0 * lift, 0, 0)
            hip_R = (0.0, 0, 0)
            knee_R = (0.0, 0, 0)
            torso_x = 11.0
            torso_y = -4.0 * lift
            head_x = 16.0
            head_y = -5.0 * lift
            head_z = 3.0 * lift
        else:
            # f=56..111: SWIPE #1 HIT! Instant recoil jump & shocked look down at TV-static snowy legs!
            ry = 0.36
            dt = f - 56
            jump = 0.075 * math.sin(min(1.0, dt / 8.0) * math.pi) if dt <= 8 else 0.0
            vib = math.sin(dt * 2.1) * (1.0 if dt < 28 else 0.45)
            bob = jump + 0.006 * vib
            # Knees knock slightly inward in sudden electric static jolt!
            hip_L = (-8.0, 6.0 + 2.5 * vib, 0)
            knee_L = (16.0, 0, 0)
            hip_R = (-8.0, -6.0 - 2.5 * vib, 0)
            knee_R = (16.0, 0, 0)
            torso_x = 18.0 + 4.0 * math.exp(-dt * 0.14)
            torso_y = 3.5 * vib
            head_x = 24.0  # staring down in disbelief at own snowy legs!
            head_y = -5.0 + 2.5 * vib
            head_z = 0.0

        key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, math.radians(-8.0)))

        # Right thumb swipe animation right on f=50..59!
        if 50 <= f <= 59:
            sw_u = (f - 50) / 9.0
            thumb_rx = -42.0 * math.sin(sw_u * math.pi)
            r_hand_rx = -10.0 * math.sin(sw_u * math.pi)
        else:
            thumb_rx = 0.0
            r_hand_rx = 0.0

        # Holding phone cleanly between BOTH palms in front of chest!
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0.0, 0.0, 0.64 + bob),
            'pelvis': (0.0, torso_y * 0.3, 0.0),
            'torso': (torso_x, torso_y, 0.0),
            'chest': (4.0, 0.0, 0.0),
            'neck': (4.0, 0.0, 0.0),
            'head': (head_x, head_y, head_z),
            'shoulder_L': (-44.0, 30.0, 0.0),
            'elbow_L': (-54.0, 0.0, -18.0),
            'hand_L': (8.0, 0.0, 0.0),
            'shoulder_R': (-44.0, -30.0, 0.0),
            'elbow_R': (-54.0, 0.0, 18.0),
            'hand_R': (8.0 + r_hand_rx, 0.0, 0.0),
            'thumb_R': (thumb_rx, 0.0, 0.0),
            'hip_L': hip_L, 'knee_L': knee_L, 'foot_L': (-knee_L[0] * 0.45, 0, 0),
            'hip_R': hip_R, 'knee_R': knee_R, 'foot_R': (-knee_R[0] * 0.45, 0, 0),
        }, f)

        # Phone centered right between both palms!
        p_dist = 0.36
        px = -0.02 + math.sin(math.radians(8.0)) * p_dist
        py = ry - math.cos(math.radians(8.0)) * p_dist
        pz = 0.99 + bob - (0.03 if f >= 56 else 0.0)
        key_phone_world(f, (px, py, pz), (24.0, 0.0, -8.0))

    # S01 Facial Acting & TV-Static Flash!
    set_face_v3(xj, 0,  mouth='smug_grin', eye_squint_z=0.68, gaze=(0.0, -0.014), brow_L=(0.01, -0.06), brow_R=(0.01, 0.06), blush_scale=1.1)
    animate_blink(xj, 22, eye_sx=1.0, eye_sz=0.68)
    set_face_v3(xj, 38, mouth='happy_open', eye_squint_z=0.62, gaze=(0.0, -0.016), happy_arcs=True, brow_L=(0.014, -0.04), brow_R=(0.014, 0.04), head_squash=(1.04, 1.04, 0.96), blush_scale=1.25)
    set_face_v3(xj, 54, mouth='smug_grin', eye_squint_z=0.72, gaze=(0.0, -0.014), happy_arcs=False, brow_L=(0.01, -0.05), brow_R=(0.01, 0.05), head_squash=(1.0, 1.0, 1.0))

    # f=56 SWIPE #1 (x2) -> PHONE FLIPS TO s1, TV STATIC EXPLODES ON LEGS, EYES FLY WIDE OPEN!
    set_phone_screen(phone, 's1', 56)
    set_tv_static(xj, 0.0, 55, seed_val=0.0)
    set_tv_static(xj, 0.92, 56, seed_val=7.3)
    set_elec_arcs_vis(xj, True, 56)
    key_zap_light(55, (0.0, 0.36, 0.34), 0.0)
    key_zap_light(56, (0.0, 0.36, 0.34), 48.0)
    key_zap_light(64, (0.0, 0.36, 0.34), 22.0)
    key_zap_light(111, (0.0, 0.36, 0.34), 18.0)

    # Squash-pop shock reaction!
    set_face_v3(xj, 56, mouth='uhoh_o', mouth_scale=(1.2, 1.0, 1.25), eye_scale=1.26, eye_squint_z=1.18, pupil_scale=0.52, gaze=(0.0, -0.022), brow_L=(0.036, 0.22), brow_R=(0.036, -0.22), head_squash=(0.90, 0.90, 1.14), sweat=1)
    set_face_v3(xj, 62, mouth='uhoh_o', mouth_scale=(1.05, 1.0, 1.08), eye_scale=1.18, eye_squint_z=1.10, pupil_scale=0.58, gaze=(0.0, -0.022), brow_L=(0.030, 0.18), brow_R=(0.030, -0.18), head_squash=(1.04, 1.04, 0.96), sweat=1)
    set_face_v3(xj, 72, mouth='uhoh_o', mouth_scale=(1.0, 1.0, 1.0), eye_scale=1.12, eye_squint_z=1.02, pupil_scale=0.66, gaze=(0.0, -0.020), brow_L=(0.024, 0.14), brow_R=(0.024, -0.14), head_squash=(1.0, 1.0, 1.0), sweat=1)

    # =========================================================================
    # SHOT S02 (f=112..219, 3.72s..7.34s):
    # Medium-wide tracking shot in sunlit Dorm 404 -> stiff walk glued to phone ->
    # f=167 (5.57s Bar 3 Beat 1) SWIPE #2 (x4) -> RUBBER NOODLE DRUNKEN WOBBLE!
    # =========================================================================
    set_cam_key(cam, 111, loc=(-0.50, -2.08, 0.90), look_at=(0.02, 0.36, 0.76), lens=31.0)
    # Razor cut at f=112 to spacious sunny dorm 3/4 wide (100% head-to-toe clearance even during max wobble!)
    set_cam_key(cam, 112, loc=(1.12, -3.45, 1.14), look_at=(0.0, -0.25, 0.80), lens=26.0)
    set_cam_key(cam, 166, loc=(0.98, -3.72, 1.08), look_at=(0.0, -0.98, 0.78), lens=26.0)
    set_cam_key(cam, 219, loc=(0.76, -3.85, 1.04), look_at=(0.0, -1.14, 0.76), lens=26.0)
    make_cam_step_cut(cam, 112)

    set_leg_mode(xj, 'rigid', 112)
    set_leg_mode(xj, 'noodle', 167)  # SNAP TO BENDY RUBBER NOODLE LEGS ON SWIPE #2!!
    set_phone_screen(phone, 's2', 167)
    set_tv_static(xj, 1.0, 167, seed_val=42.0)

    key_zap_light(112, (0.0, -0.10, 0.34), 16.0)
    key_zap_light(166, (0.0, -0.98, 0.34), 18.0)
    key_zap_light(167, (0.0, -1.00, 0.34), 56.0)
    key_zap_light(178, (0.0, -1.08, 0.34), 28.0)
    key_zap_light(219, (0.0, -1.16, 0.34), 30.0)

    for f in range(112, 220):
        if f < 167:
            # Stiff comical penguin steps forward from Y=+0.15 to Y=-1.00 while staring straight at phone!
            u = (f - 112) / 55.0
            ry = 0.15 - 1.15 * u
            step_ph = u * 3.0 * math.pi
            st = math.sin(step_ph)
            bob = abs(st) * 0.024
            rx_shift = 0.04 * math.sin(step_ph)
            # Thumb flicks UP for SWIPE #2 at f=161..167!
            sw2 = math.sin(((f - 161) / 6.0) * math.pi) if f >= 161 else 0.0
            key_transform(xj['root'], f, loc=(rx_shift, ry, 0.0), rot=(0, 0, math.radians(5.0 * st)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.64 + bob),
                'pelvis': (0.0, 7.0 * st, 0.0),
                'torso': (12.0, 5.0 * st, 0.0),
                'chest': (4.0, 0.0, 0.0),
                'neck': (4.0, 0.0, 0.0),
                'head': (14.0, -6.0 * st, 0.0),
                'shoulder_L': (-44.0, 22.0, 0.0),
                'elbow_L': (-52.0, 0.0, -12.0),
                'hand_L': (8.0, 0.0, 0.0),
                'shoulder_R': (-44.0, -22.0, 0.0),
                'elbow_R': (-50.0, 0.0, 12.0),
                'hand_R': (8.0 - 12.0 * sw2, 0.0, 0.0),
                'thumb_R': (-45.0 * sw2, 0.0, 0.0),
                'hip_L': (-18.0 * st, -4.0, 0.0), 'knee_L': (max(4.0, 24.0 * st), 0.0, 0.0), 'foot_L': (-8.0 * max(0, st), 0, 0),
                'hip_R': (18.0 * st, 4.0, 0.0),   'knee_R': (max(4.0, -24.0 * st), 0.0, 0.0), 'foot_R': (-8.0 * max(0, -st), 0, 0),
            }, f)
            key_phone_world(f, (rx_shift, ry - 0.37, 0.99 + bob), (22.0, 0.0, 0.0))
        else:
            # f=167..219: WILD DRUNKEN NOODLE-LEG WOBBLE! Left arm windmills, RIGHT ARM clings to glowing phone!
            t = (f - 167) / 30.0
            u = (f - 167) / 52.0
            ry = -1.00 - 0.16 * u
            sway = math.sin(2.0 * math.pi * 1.45 * t)  # huge L -> R -> L sway!
            sway2 = math.cos(2.0 * math.pi * 2.90 * t)
            rx_shift = 0.15 * sway
            pelvis_z = 0.62 - 0.025 * abs(sway)  # keeps sneakers cleanly kissing floor while noodles bow!
            key_transform(xj['root'], f, loc=(rx_shift, ry, 0.0), rot=(0, 0, math.radians(-10.0 * sway)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, pelvis_z),
                'pelvis': (5.0 * sway2, 20.0 * sway, 0.0),
                'torso': (12.0 + 5.0 * abs(sway), 15.0 * sway, 0.0),
                'chest': (5.0, 6.0 * sway, 0.0),
                'neck': (0.0, -8.0 * sway, 0.0),
                'head': (8.0, -14.0 * sway, 8.0 * sway),  # keeps desperately trying to look at phone while wobbling!
                # Left arm flailing / windmilling wildly out to the side for balance!
                'shoulder_L': (-15.0 + 30.0 * sway2, -72.0 - 18.0 * sway, 18.0 * sway),
                'elbow_L': (-22.0 - 15.0 * abs(sway), 0.0, 0.0),
                'hand_L': (0.0, 0.0, 15.0 * sway2),
                # Right arm stubbornly holds phone out in front of eyes!
                'shoulder_R': (-58.0 + 8.0 * sway2, -16.0 + 10.0 * sway, 0.0),
                'elbow_R': (-44.0, 0.0, 14.0),
                'hand_R': (12.0, 0.0, 0.0),
                'thumb_R': (0.0, 0.0, 0.0),
            }, f)
            # Phone rides wildly with his right hand in front of him!
            px = rx_shift - 0.14 + 0.14 * sway
            py = ry - 0.42
            pz = pelvis_z + 0.44 + 0.04 * sway2
            key_phone_world(f, (px, py, pz), (16.0, -16.0 * sway, -10.0 * sway))

    animate_noodle_wobble(xj, 167, 219)

    # S02 Facial Acting: stubborn casual -> panicked wobbling grit_teeth!
    set_face_v3(xj, 112, mouth='smug_grin', eye_scale=1.0, eye_squint_z=0.78, pupil_scale=0.95, gaze=(0.0, -0.015), brow_L=(0.01, -0.04), brow_R=(0.01, 0.04), sweat=1)
    set_face_v3(xj, 167, mouth='grit_teeth', mouth_scale=(1.15, 1.0, 1.12), eye_scale=1.22, eye_squint_z=1.08, pupil_scale=0.58, gaze=(-0.016, -0.010), brow_L=(0.032, 0.24), brow_R=(0.032, -0.24), head_squash=(1.08, 1.08, 0.92), sweat=2)
    set_face_v3(xj, 184, mouth='scream_huge', mouth_scale=(0.95, 1.0, 0.92), eye_scale=1.20, eye_squint_z=1.12, pupil_scale=0.54, gaze=(0.018, -0.008), brow_L=(0.036, 0.26), brow_R=(0.036, -0.26), head_squash=(0.94, 0.94, 1.08), sweat=2)
    set_face_v3(xj, 202, mouth='grit_teeth', mouth_scale=(1.18, 1.0, 1.15), eye_scale=1.22, eye_squint_z=1.05, pupil_scale=0.56, gaze=(-0.018, -0.012), brow_L=(0.034, 0.25), brow_R=(0.034, -0.25), head_squash=(1.06, 1.06, 0.94), sweat=2)

    # =========================================================================
    # SHOT S03 (f=220..324, 7.34s..10.83s — MASSIVE CELLO/BASS HEAVY DROP!):
    # Dynamic low-3/4 angle -> f=226 SWIPE #3 (x8) -> f=234 KNEE SLAM & FLOOR SLIDE!
    # Phone pops out of hand, bounces cleanly on tile, and slides 1m forward face-UP!
    # =========================================================================
    set_cam_key(cam, 219, loc=(0.76, -3.85, 1.04), look_at=(0.0, -1.14, 0.76), lens=26.0)
    # Razor cut at f=220 to wide low-3/4 angle showing FULL head ('><' pain!), kneeling legs, AND glowing FACE-UP phone!
    set_cam_key(cam, 220, loc=(-1.42, -3.55, 0.82), look_at=(-0.05, -1.55, 0.62), lens=26.0)
    set_cam_key(cam, 236, loc=(-1.38, -3.65, 0.68), look_at=(-0.06, -1.72, 0.50), lens=26.0)
    set_cam_key(cam, 285, loc=(-1.32, -3.72, 0.60), look_at=(-0.08, -1.86, 0.44), lens=27.0)
    set_cam_key(cam, 324, loc=(-1.28, -3.72, 0.58), look_at=(-0.08, -1.88, 0.42), lens=28.0)
    make_cam_step_cut(cam, 220)

    # Switch back to rigid legs at f=220 so knees bend & plant crisply onto the glossy floor with zero noodle soup!
    set_leg_mode(xj, 'rigid', 220)
    set_phone_screen(phone, 's3', 226)
    set_tv_static(xj, 1.0, 220, seed_val=88.0)

    # Impact Spark Ring bursts right under his knees on f=234..248!
    _set_vis_tree(imp_fx['root'], False, 233)
    _set_vis_tree(imp_fx['root'], True, 234)
    _set_vis_tree(imp_fx['root'], False, 249)
    for f_i in range(234, 249):
        iu = (f_i - 234) / 14.0
        sc = 0.35 + 1.35 * (1.0 - (1.0 - iu) ** 2)
        key_transform(imp_fx['root'], f_i, loc=(0.0, -1.34 - 0.28 * iu, 0.03), rot=(0, 0, iu * 1.4), scale=(sc, sc, 1.0 - 0.55 * iu))

    key_zap_light(220, (0.0, -1.16, 0.34), 26.0)
    key_zap_light(226, (0.0, -1.20, 0.34), 68.0)
    key_zap_light(234, (0.0, -1.34, 0.24), 85.0)
    key_zap_light(252, (0.0, -1.52, 0.24), 34.0)
    key_zap_light(274, (0.0, -1.52, 0.24), 62.0)  # Bar 5 secondary needle spark!
    key_zap_light(286, (0.0, -1.52, 0.24), 30.0)
    key_zap_light(324, (0.0, -1.52, 0.24), 28.0)

    for f in range(220, 325):
        if f < 227:
            # Brief 6-frame hold as thumb performs SWIPE #3 (x8)!
            u = (f - 220) / 6.0
            ry = -1.16 - 0.04 * u
            sw3 = math.sin(u * math.pi)
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.61),
                'pelvis': (6.0, 0.0, 0.0),
                'torso': (14.0, 0.0, 0.0),
                'chest': (6.0, 0.0, 0.0),
                'neck': (2.0, 0.0, 0.0),
                'head': (14.0, 0.0, 0.0),
                'shoulder_L': (-44.0, 20.0, 0.0), 'elbow_L': (-48.0, 0.0, -12.0), 'hand_L': (8.0, 0, 0),
                'shoulder_R': (-46.0, -20.0, 0.0), 'elbow_R': (-48.0, 0.0, 12.0), 'hand_R': (8.0 - 15.0 * sw3, 0, 0),
                'thumb_R': (-48.0 * sw3, 0.0, 0.0),
                'hip_L': (-18.0, -6.0, 0.0), 'knee_L': (32.0, 0.0, 0.0), 'foot_L': (-14.0, 0, 0),
                'hip_R': (-18.0, 6.0, 0.0),  'knee_R': (32.0, 0.0, 0.0), 'foot_R': (-14.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.02, ry - 0.38, 0.96), (22.0, 0.0, 0.0))
        elif f <= 234:
            # Fast comical collapse straight down onto knees (f=227..234 = 7 crisp frames!)
            u = (f - 227) / 7.0
            ease_in = u * u
            ry = -1.20 - 0.14 * ease_in
            pz = 0.61 - 0.24 * ease_in  # drops smoothly to kneeling height 0.37!
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, pz),
                'pelvis': (6.0 + 10.0 * ease_in, 0.0, 0.0),
                'torso': (14.0 + 18.0 * ease_in, 0.0, 0.0),
                'chest': (6.0 + 8.0 * ease_in, 0.0, 0.0),
                'neck': (-8.0 * ease_in, 0.0, 0.0),
                'head': (14.0 - 20.0 * ease_in, 0.0, 0.0),
                # Arms jerk up/forward as phone slips out of his hand!
                'shoulder_L': (-44.0 - 24.0 * ease_in, -18.0 * ease_in, 0.0), 'elbow_L': (-48.0 + 20.0 * ease_in, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-46.0 - 38.0 * ease_in, 10.0 * ease_in, 0.0),  'elbow_R': (-48.0 + 28.0 * ease_in, 0, 0), 'hand_R': (0, 0, 0),
                'thumb_R': (0, 0, 0),
                'hip_L': (-18.0 - 6.0 * ease_in, -6.0, 0.0), 'knee_L': (32.0 + 74.0 * ease_in, 0.0, 0.0), 'foot_L': (-14.0 + 28.0 * ease_in, 0, 0),
                'hip_R': (-18.0 - 6.0 * ease_in, 6.0, 0.0),  'knee_R': (32.0 + 74.0 * ease_in, 0.0, 0.0), 'foot_R': (-14.0 + 28.0 * ease_in, 0, 0),
            }, f)
            # Phone pops forward out of right hand!
            key_phone_world(f, (-0.04 - 0.04 * u, ry - 0.40 - 0.14 * u, 0.96 - 0.16 * u + 0.08 * math.sin(u * math.pi)), (22.0 - 45.0 * u, 12.0 * u, -10.0 * u))
        else:
            # f=235..324: Knees slide forward on glossy dorm floor (Y: -1.34 -> -1.52), clutching tingling thighs in pain -> spots phone ahead!
            dt = f - 234
            slide_u = min(1.0, dt / 18.0)
            slide_e = 1.0 - (1.0 - slide_u) ** 3
            ry = -1.34 - 0.18 * slide_e
            vib = math.sin(dt * 2.4) * (1.0 if dt < 45 else 0.55)
            # After f=292, he perks up staring longingly forward at the glowing phone!
            look_u = max(0.0, min(1.0, (f - 290) / 14.0))
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.375),
                'pelvis': (16.0 + 4.0 * look_u, 1.5 * vib, 0.0),
                'torso': (24.0 - 6.0 * look_u + 3.0 * vib, 2.0 * vib, 0.0),
                'chest': (10.0, 0.0, 0.0),
                'neck': (-10.0 - 8.0 * look_u, 0.0, 0.0),
                'head': (16.0 - 24.0 * look_u, 2.5 * vib, 0.0),
                # Hands clutch knees in pain (f=235..290), then lift slightly toward phone (f=291..324)
                'shoulder_L': (-38.0 - 18.0 * look_u, 20.0 - 12.0 * look_u, 0.0), 'elbow_L': (-32.0 + 16.0 * look_u, 0, -10.0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-38.0 - 34.0 * look_u, -20.0 + 10.0 * look_u, 0.0), 'elbow_R': (-32.0 + 22.0 * look_u, 0, 10.0), 'hand_R': (0, 0, 0),
                'hip_L': (-24.0, -7.0, 0.0), 'knee_L': (106.0, 0.0, 0.0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-24.0, 7.0, 0.0),  'knee_R': (106.0, 0.0, 0.0), 'foot_R': (16.0, 0, 0),
            }, f)

            # Phone parabolic arc -> bounces at f=244 -> slides smoothly on floor to resting spot (-0.16, -2.26, 0.012) FACE-UP!!
            # Screen faces +Y in local space -> rot_x = +90 deg maps +Y -> +Z (GLOWING SCREEN FACING STRAIGHT UP!!)
            # rot_z = 166 deg orients top of screen toward Xiaojiu & cleanly readable to camera!
            if f <= 244:
                pu = (f - 234) / 10.0
                px = -0.08 - 0.03 * pu
                py = -1.74 - 0.24 * pu
                pz = 0.80 * (1.0 - pu * pu) + 0.012
                key_phone_world(f, (px, py, pz), (22.0 + 68.0 * pu, 10.0 * (1.0 - pu), 180.0 * pu))
            elif f <= 253:
                # Crisp little first bounce on tile!
                pu = (f - 244) / 9.0
                px = -0.11 - 0.025 * pu
                py = -1.98 - 0.14 * pu
                pz = 0.012 + 0.095 * math.sin(pu * math.pi)
                key_phone_world(f, (px, py, pz), (90.0, 0.0, 174.0 - 4.0 * pu))
            elif f <= 268:
                # Smooth glass-back slide across glossy tile to final resting spot (-0.18, -2.18, 0.012)!
                pu = (f - 253) / 15.0
                pe = 1.0 - (1.0 - pu) ** 2
                px = -0.135 - 0.045 * pe
                py = -2.12 - 0.06 * pe
                key_phone_world(f, (px, py, 0.012), (90.0, 0.0, 170.0 - 4.0 * pe))
            else:
                key_phone_world(f, (-0.18, -2.18, 0.012), (90.0, 0.0, 166.0))

    # S03 Facial Acting: shock -> intense '><' pain squeeze on knee slam -> desperate obsessed stare at phone!
    set_face_v3(xj, 220, mouth='grit_teeth', eye_scale=1.18, eye_squint_z=1.05, pupil_scale=0.58, gaze=(0.0, -0.014), brow_L=(0.03, 0.22), brow_R=(0.03, -0.22), sweat=2)
    set_face_v3(xj, 234, mouth='scream_huge', mouth_scale=(1.18, 1.0, 1.15), squeeze_eyes=True, brow_L=(-0.01, -0.32), brow_R=(-0.01, 0.32), head_squash=(1.14, 1.14, 0.86), sweat=2)
    set_face_v3(xj, 244, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.18), squeeze_eyes=True, brow_L=(-0.008, -0.28), brow_R=(-0.008, 0.28), head_squash=(1.0, 1.0, 1.0), sweat=2)
    # Opens eyes & locks laser-obsessed gaze straight ahead onto the glowing phone on the floor!
    set_face_v3(xj, 294, mouth='uhoh_o', mouth_scale=(0.85, 1.0, 0.85), squeeze_eyes=False, eye_scale=1.16, eye_squint_z=0.92, pupil_scale=0.82, gaze=(-0.008, -0.016), brow_L=(0.026, 0.16), brow_R=(0.026, -0.16), sweat=2)

    # =========================================================================
    # SHOT S04 (f=325..426, 10.83s..14.21s — USER'S SIGNATURE PIXAR HERO SHOT!!):
    # FRONT LOW-ANGLE FLOOR-LEVEL SHOT (looking right past the glowing fallen smartphone
    # in foreground up at Xiaojiu!):
    # - LEFT HAND planted firmly trembling on glossy floor propping his body up!
    # - RIGHT ARM stretched ALL THE WAY FORWARD straining millimeter by millimeter toward phone!
    # - f=376 (12.52s Bar 7 Beat 1): DESPERATE PAINFUL SWIPE #4 (x16)!!
    # - f=384..397: 13-frame pure blissful '♥' smile of satisfaction!
    # - f=398..426: MASSIVE x16 ELECTRIC SHOCK OVERLOAD CLIMAX!
    # =========================================================================
    set_cam_key(cam, 324, loc=(-1.28, -3.72, 0.58), look_at=(-0.08, -1.88, 0.42), lens=28.0)
    # Razor cut at f=325 to dramatic FRONT FLOOR-LEVEL HERO SHOT right past the GLOWING FACE-UP smartphone!
    # Lowered slightly to match Xiaojiu's true low hands-and-knees crouch (hand_L flat on floor, hand_R reaching ONTO phone screen!)
    set_cam_key(cam, 325, loc=(0.24, -3.98, 0.42), look_at=(-0.06, -1.90, 0.36), lens=25.5, dof_dist=1.95, fstop=4.5)
    set_cam_key(cam, 374, loc=(0.20, -3.82, 0.40), look_at=(-0.08, -1.98, 0.35), lens=26.2, dof_dist=1.80, fstop=4.0)
    set_cam_key(cam, 384, loc=(0.18, -3.78, 0.40), look_at=(-0.08, -1.98, 0.35), lens=26.5, dof_dist=1.78, fstop=4.0)
    set_cam_key(cam, 400, loc=(0.22, -3.92, 0.46), look_at=(-0.04, -1.85, 0.44), lens=25.0, dof_dist=1.95, fstop=4.8)
    set_cam_key(cam, 426, loc=(0.22, -3.94, 0.46), look_at=(-0.04, -1.85, 0.44), lens=25.0, dof_dist=1.95, fstop=4.8)
    make_cam_step_cut(cam, 325)

    set_leg_mode(xj, 'rigid', 325)
    set_phone_screen(phone, 's4', 376)

    # Impact Spark FX pops AGAIN on f=398..426 x16 electric overload shock!
    _set_vis_tree(imp_fx['root'], False, 397)
    _set_vis_tree(imp_fx['root'], True, 398)
    for f_i in range(398, 427):
        iu = (f_i - 398) / 28.0
        sc = 0.80 + 0.42 * math.sin(iu * 12.0) ** 2 + 0.35 * iu
        key_transform(imp_fx['root'], f_i, loc=(0.0, -1.68, 0.04), rot=(0, 0, iu * 4.5), scale=(sc, sc, 1.0))

    key_zap_light(325, (0.0, -1.60, 0.25), 32.0)
    key_zap_light(375, (-0.08, -1.78, 0.25), 48.0)
    key_zap_light(376, (-0.16, -2.20, 0.25), 78.0)  # Swipe #4 cyan flash!
    key_zap_light(386, (0.0, -1.72, 0.25), 24.0)    # Brief blissful calm before storm!
    key_zap_light(398, (0.0, -1.72, 0.32), 130.0)   # MASSIVE x16 OVERLOAD ZAP!!
    key_zap_light(426, (0.0, -1.72, 0.32), 100.0)

    # TRUE HANDS-AND-KNEES FLOOR CRAWL!
    # Fallen phone rests FACE-UP at (-0.16, -2.28, 0.012); chest crouches low (+80 deg) so:
    # - LEFT HAND sits SOLIDLY PLANTED ON THE FLOOR (Z ~ 0.06, palm kissing tiles!)
    # - RIGHT ARM stretches forward-down & inward so fingertips LITERALLY TOUCH & SWIPE THE GLOWING PHONE SCREEN!!
    for f in range(325, 427):
        if f < 376:
            u = (f - 325) / 51.0
            ease = u * u * (3.0 - 2.0 * u)
            ry = -1.50 - 0.14 * ease
            tr = math.sin(f * 2.5) * (0.55 + 0.45 * u)
            tr2 = math.cos(f * 3.1) * (0.45 + 0.35 * u)
            # Spine leans low (+78 deg total: pelvis 24 + torso 40 + chest 14) -> shoulders at Z~0.50!
            # Left arm points straight down (-76 deg local X) with palm flat on floor!
            brace_x = -76.0 - 3.0 * ease + 1.2 * tr
            brace_y = 6.0 + 1.0 * tr2
            # Right arm reaches forward-down & INWARD directly onto glowing phone (-0.18, -2.18, 0.012)!
            reach_x = -86.0 + 4.0 * ease + 1.4 * tr
            reach_y = -18.0 - 10.0 * ease + 1.0 * tr2
            reach_z = 22.0 + 10.0 * ease
            reach_el = -28.0 + 22.0 * ease
            key_transform(xj['root'], f, loc=(0.006 * tr, ry, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.365 - 0.010 * ease),
                'pelvis': (24.0, 1.2 * tr, 0.0),
                'torso': (40.0 + 3.0 * ease, 1.6 * tr2, -5.0),
                'chest': (14.0, 0.0, -5.0 * ease),
                'neck': (-26.0, 0.0, 4.0),
                'head': (-36.0 + 1.8 * tr, 2.5 * tr2, 3.0),     # FULL expressive straining face facing straight ahead!
                'shoulder_L': (brace_x, brace_y, 8.0),
                'elbow_L': (-10.0, 0.0, 0.0),
                'hand_L': (-74.0, 0.0, 0.0),
                'shoulder_R': (reach_x, reach_y, reach_z),
                'elbow_R': (reach_el, 0.0, 0.0),
                'hand_R': (-28.0, 0.0, 0.0),
                'thumb_R': (0.0, 0.0, 0.0),
                'hip_L': (-32.0, -8.0, 0.0), 'knee_L': (104.0 + 2.0 * tr, 0.0, 0.0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0.0),  'knee_R': (104.0 - 2.0 * tr, 0.0, 0.0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.18, 0.012), (90.0, 0.0, 166.0))
        elif f <= 385:
            # f=376..385: THE CLIMACTIC PAINFUL SWIPE #4 (x16)!! Right palm/thumb PRESSES ONTO & DRAGS ACROSS THE GLOWING SCREEN!
            su = (f - 376) / 9.0
            drag = math.sin(su * math.pi * 0.5)
            ry = -1.64
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.355),
                'pelvis': (24.0, 0.0, 0.0),
                'torso': (43.0, 0.0, -5.0),
                'chest': (14.0, 0.0, -5.0),
                'neck': (-26.0, 0.0, 4.0),
                'head': (-36.0 - 4.0 * drag, 0.0, 3.0),
                'shoulder_L': (-79.0, 6.0, 8.0), 'elbow_L': (-10.0, 0, 0), 'hand_L': (-74.0, 0, 0),
                # Right hand presses right ONTO screen (Z~0.08) and drags UPWARD along glass!
                'shoulder_R': (-82.0 - 9.0 * drag, -28.0, 32.0),
                'elbow_R': (-6.0, 0.0, 0.0),
                'hand_R': (-42.0 - 16.0 * drag, 0.0, 0.0),
                'thumb_R': (-40.0 * drag, 0.0, 0.0),
                'hip_L': (-32.0, -8.0, 0.0), 'knee_L': (104.0, 0.0, 0.0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0.0),  'knee_R': (104.0, 0.0, 0.0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.18 - 0.025 * drag, 0.012), (90.0, 0.0, 166.0 - 2.0 * drag))
        elif f < 398:
            # f=386..397: 12 golden frames of PURE BLISSFUL SATISFACTION ('值了♥') — hand resting right beside phone!
            ry = -1.64
            bu = (f - 386) / 11.0
            key_transform(xj['root'], f, loc=(0.0, ry, 0.0), rot=(0, 0, math.radians(-3.0)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.360),
                'pelvis': (22.0, 0.0, 0.0),
                'torso': (38.0, 0.0, -3.0),
                'chest': (12.0, 0.0, -3.0),
                'neck': (-24.0, 0.0, 2.0),
                'head': (-32.0, 6.0 * math.sin(bu * math.pi), 0.0),
                'shoulder_L': (-74.0, 6.0, 8.0), 'elbow_L': (-10.0, 0, 0), 'hand_L': (-74.0, 0, 0),
                'shoulder_R': (-86.0, -26.0, 30.0), 'elbow_R': (-10.0, 0, 0), 'hand_R': (-40.0, 0, 0),
                'hip_L': (-32.0, -8.0, 0.0), 'knee_L': (104.0, 0.0, 0.0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-32.0, 8.0, 0.0),  'knee_R': (104.0, 0.0, 0.0), 'foot_R': (16.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.205, 0.012), (90.0, 0.0, 164.0))
        else:
            # f=398..426: MASSIVE x16 ELECTRIC SHOCK OVERLOAD CLIMAX!! Pops upright jolting wildly in shock!
            dt = f - 398
            jolt = math.sin(dt * 3.1)
            jolt2 = math.cos(dt * 3.7)
            ry = -1.64 + 0.014 * jolt
            key_transform(xj['root'], f, loc=(0.018 * jolt2, ry, 0.0), rot=(0, 0, math.radians(-3.0 + 3.0 * jolt)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.405 + 0.018 * abs(jolt)),
                'pelvis': (12.0 + 3.0 * jolt, 4.0 * jolt2, 0.0),
                'torso': (18.0 + 4.0 * jolt2, 5.0 * jolt, 0.0),
                'chest': (6.0, 3.0 * jolt2, 0.0),
                'neck': (-10.0, 0.0, 0.0),
                'head': (-12.0 + 4.0 * jolt, 6.0 * jolt2, 4.0 * jolt),
                'shoulder_L': (-54.0 + 6.0 * jolt, -20.0, 0.0), 'elbow_L': (-14.0, 0, 0), 'hand_L': (-58.0, 0, 0),
                'shoulder_R': (-82.0 + 10.0 * jolt2, 16.0, 0.0), 'elbow_R': (-18.0, 0, 0), 'hand_R': (-12.0, 0, 0),
                'hip_L': (-20.0, -9.0, 0.0), 'knee_L': (100.0 + 5.0 * jolt, 0.0, 0.0), 'foot_L': (14.0, 0, 0),
                'hip_R': (-20.0, 9.0, 0.0),  'knee_R': (100.0 - 5.0 * jolt, 0.0, 0.0), 'foot_R': (14.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -2.205, 0.012), (90.0, 0.0, 164.0))

    # S04 Facial Acting: Intense gritted-teeth strain -> pure blissful '^ ^' satisfaction -> MASSIVE x16 electric shock!
    set_face_v3(xj, 325, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.18), eye_scale=1.08, eye_squint_z=0.72, pupil_scale=0.82, gaze=(-0.008, -0.018), brow_L=(-0.006, -0.28), brow_R=(-0.006, 0.28), head_squash=(1.04, 1.04, 0.96), sweat=2)
    set_face_v3(xj, 370, mouth='grit_teeth', mouth_scale=(1.32, 1.0, 1.24), eye_scale=1.12, eye_squint_z=0.58, pupil_scale=0.72, gaze=(-0.010, -0.020), brow_L=(-0.012, -0.34), brow_R=(-0.012, 0.34), head_squash=(1.08, 1.08, 0.92), sweat=2, blush_scale=1.35)
    # f=384: Instant comical relief smile '^ ^' + blushing happy face!
    set_face_v3(xj, 384, mouth='relief_smile', mouth_scale=(1.25, 1.0, 1.25), happy_arcs=True, brow_L=(0.022, -0.05), brow_R=(0.022, 0.05), head_squash=(0.98, 0.98, 1.04), sweat=1, blush_scale=1.55)
    # f=398: x16 OVERLOAD ZAP -> BUG-EYED TERROR + GIANT SCREAM!
    set_face_v3(xj, 398, mouth='scream_huge', mouth_scale=(1.28, 1.0, 1.32), happy_arcs=False, eye_scale=1.36, eye_squint_z=1.22, pupil_scale=0.40, gaze=(0.0, 0.0), brow_L=(0.044, 0.28), brow_R=(0.044, -0.28), head_squash=(0.88, 0.88, 1.18), sweat=2, blush_scale=0.8)
    set_face_v3(xj, 412, mouth='scream_huge', mouth_scale=(1.22, 1.0, 1.24), eye_scale=1.32, eye_squint_z=1.18, pupil_scale=0.44, gaze=(0.0, 0.0), brow_L=(0.040, 0.26), brow_R=(0.040, -0.26), head_squash=(1.06, 1.06, 0.94), sweat=2)
    set_face_v3(xj, 426, mouth='scream_huge', mouth_scale=(1.26, 1.0, 1.28), eye_scale=1.35, eye_squint_z=1.20, pupil_scale=0.42, gaze=(0.0, 0.0), brow_L=(0.042, 0.28), brow_R=(0.042, -0.28), head_squash=(0.92, 0.92, 1.12), sweat=2)

    # =========================================================================
    # CONTINUOUS 30FPS ANIMATED TV STATIC SNOW SEED & DANCING CYAN ELECTRIC ARCS (f=56..426)!
    # =========================================================================
    for f in range(56, 427):
        set_tv_static(xj, 0.92 if f < 167 else 1.0, f, seed_val=float((f * 37) % 997) * 0.73)
        # Scale up electric arcs as numbness doubles x2 -> x4 -> x8 -> x16!
        arc_sc = 0.85 if f < 167 else (1.15 if f < 226 else (1.42 if f < 398 else 2.15))
        for ai, arc in enumerate(xj['elec_arcs']):
            ang = (f * 0.65 + ai * 1.45) % (2.0 * math.pi)
            flick = arc_sc * (0.78 + 0.55 * ((f + ai * 3) % 2))
            key_transform(arc, f, rot=(0.45 * math.sin(ang), -0.45 * math.cos(ang), ang), scale=(flick, flick, flick))

    # Print exact world contact check on key frames (S03 knee drop & S04 floor crawl!)
    for check_f in (238, 355, 378):
        scene.frame_set(check_f)
        bpy.context.view_layer.update()
        hl = xj['arms']['L']['hand'].matrix_world.translation
        hr = xj['arms']['R']['hand'].matrix_world.translation
        kl = xj['legs']['L']['knee'].matrix_world.translation
        ph = phone['root'].matrix_world.translation
        print(f'[KINEMATICS f={check_f}] knee_L=({kl.x:.2f},{kl.y:.2f},{kl.z:.2f}) hand_L=({hl.x:.2f},{hl.y:.2f},{hl.z:.2f}) hand_R=({hr.x:.2f},{hr.y:.2f},{hr.z:.2f}) phone=({ph.x:.2f},{ph.y:.2f},{ph.z:.2f})')

    return scene


def main():
    proofs, f_start, f_end = parse_args()
    scene = build_act1_scene(samples=12 if proofs else 20)

    if proofs:
        # Render 8 hero keyframes cleanly to inspect every shot, pose, contact & expression!
        hero_frames = [18, 60, 140, 185, 236, 280, 362, 380, 390, 404]
        for f in hero_frames:
            scene.frame_set(f)
            out_p = PROOF_DIR / f'proof_f{f:04d}.png'
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            print(f'PROOF RENDERED: {out_p}', flush=True)
    else:
        for f in range(f_start, f_end + 1):
            out_p = RAW_DIR / f'f_{f:04d}.png'
            if out_p.exists() and out_p.stat().st_size > 20000:
                continue
            scene.frame_set(f)
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            if (f - f_start) % 25 == 0 or f == f_end:
                print(f'Rendered Act1 frame {f}/{f_end}', flush=True)


if __name__ == '__main__':
    main()
