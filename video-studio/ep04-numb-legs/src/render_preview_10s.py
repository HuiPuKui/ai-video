"""EP04 10-Second Beat-Locked Comedy Preview Renderer (300 frames, 30fps, 1080x1920).

EVERY major comedic gesture & camera cut lands ON AN EXACT MUSICAL HEAVY ACCENT:
- S01 (f=0..44,   0.00s..1.47s): Warm bathroom close-up — Xiaojiu sits happily scrolling phone (smug gremlin squint + real eye blink + thumb swipe ON f=15!)
- S02 (f=45..88,  1.50s..2.93s): Over-shoulder / 3/4 phone shot — beat-locked thumb swipes ON f=45 ('03:00') & f=59 ('05:00 腿麻×32!!') + happy laugh!
- S03 (f=89..117, 2.97s..3.90s): Low dramatic shot on legs — ON f=89 heavy accent, denim SNAPS into live-flickering B&W TV Static Snow + crackling blue lightning arcs!
- S04 (f=118..197,3.93s..6.57s): Tight expressive face close-up!
    * f=118 (heavy accent): Pupils DART sharply down, asymmetrical '蛤?!' brows, tiny 'o' mouth, sweat drop pops, head squash-stretch!
    * f=148 (accent): Confident squinting grit-teeth face ('小场面，硬站起来！'), slams hands on knees!
    * f=163..197 (RECORD-STOP SILENCE): Trembling teeth-clenched strain pushing UP off toilet as legs buzz!
- S05 (f=198..248,6.60s..8.27s): EXPLOSIVE Run Amok BRASS DROP ON f=198!
    * Legs instantly swap to 6-segment BENDY S-CURVE RUBBER NOODLES buckling sideways!
    * Bug-eyed HUGE-JAW screaming face + pinpoint pupils + dual flying sweat drops + phone launches spinning!
    * f=223 (accent): SPLAT into noodle-leg floor split!
    * f=228 (accent ding): Heroically dives one hand out to catch phone 2cm off tile + squished relieved smile ('手机没摔！')!
- S06 (f=249..299,8.30s..10.0s): POV / Over-Shoulder Holy-Grail Toilet Paper DOLLY ZOOM!
    * f=249: Eyes pop wide spotting the glowing white toilet paper roll!
    * f=255..295: Authentic Hitchcock Dolly Zoom (camera pulls back while focal length zooms + paper shelf slides 10m back under golden halo spotlight!)
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path
import bpy
from mathutils import Vector

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from b_utils import (
    clear_scene,
    ensure_collection,
    configure_eevee_studio,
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
    animate_noodle_legs,
    apply_body_pose_v3,
)
from world_bathroom import build_bathroom_world, create_smartphone_prop

RAW_DIR = ROOT / 'frames' / 'raw'
QA_DIR = ROOT / 'frames' / 'qa'
RAW_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)


def set_vis_tree(obj, visible, frame):
    key_visible(obj, frame, visible)
    for ch in obj.children:
        set_vis_tree(ch, visible, frame)


def key_cam(cam, frame, loc, target, lens=38.0, fstop=2.4, dof=True):
    cam.location = Vector(loc)
    aim_object_at(cam, Vector(target))
    cam.keyframe_insert('location', frame=frame)
    cam.keyframe_insert('rotation_euler', frame=frame)
    cam.data.lens = lens
    cam.data.keyframe_insert('lens', frame=frame)
    cam.data.dof.use_dof = dof
    cam.data.dof.focus_distance = max(0.3, (Vector(target) - Vector(loc)).length)
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.keyframe_insert('focus_distance', frame=frame)
    cam.data.dof.keyframe_insert('aperture_fstop', frame=frame)


def make_cam_stepped(cam, cut_frames):
    cut_set = set(cut_frames)
    for owner in (cam, cam.data):
        if not owner.animation_data or not owner.animation_data.action:
            continue
        act = owner.animation_data.action
        fcurves = []
        if hasattr(act, 'fcurves'):
            fcurves.extend(act.fcurves)
        if hasattr(act, 'layers'):
            for lyr in act.layers:
                for st in lyr.strips:
                    for cb in getattr(st, 'channelbags', []):
                        fcurves.extend(cb.fcurves)
        for fc in fcurves:
            pts = fc.keyframe_points
            for i in range(len(pts) - 1):
                if int(round(pts[i + 1].co.x)) in cut_set and int(round(pts[i + 1].co.x)) - int(round(pts[i].co.x)) <= 2:
                    pts[i].interpolation = 'CONSTANT'


def show_phone_screen(phone, active_key, frame):
    for k, scr in phone['screens'].items():
        key_visible(scr, frame, k == active_key)


def build_and_animate_ep04_10s(samples=8):
    clear_scene()
    s = bpy.context.scene
    configure_eevee_studio(s, res_x=1080, res_y=1920, fps=30, samples=samples, motion_blur=True, shutter=0.38, bloom_strength=0.18)
    set_world_bg(s, '#101828', strength=0.35)

    col = ensure_collection('BathStage')
    bath = build_bathroom_world(col)
    xj = create_xiaojiu_v3('XJ3', col=col)
    phone = create_smartphone_prop('Phone', col=col)
    cam = make_camera('BathCam', lens=36.0, fstop=2.4, dof=True, col=col)
    s.camera = cam

    cut_frames = [45, 89, 118, 198, 249]

    # Seat Xiaojiu cleanly on cute white toilet (legs forward -Y with NEGATIVE hip_x, arms forward -Y with NEGATIVE shoulder_x!)
    seat_root = (0.0, 0.74, 0.02)
    key_transform(xj['root'], 0, loc=seat_root, rot=(0, 0, 0))
    key_transform(xj['root'], 162, loc=seat_root, rot=(0, 0, 0))

    # Clean Pixar seated scrolling pose: thighs forward (-86 deg), knees bent down (+86 deg), sneakers planted on glossy tile!
    POSE_SIT_SCROLL = {
        'pelvis_loc': (0, 0, 0.52),
        'pelvis': (0, 0, 0),
        'torso': (8, 0, 0),
        'chest': (5, 0, 0),
        'head': (8, 0, 0),
        'hip_L': (-86, 0, -10), 'knee_L': (86, 0, 0), 'foot_L': (0, 0, 0),
        'hip_R': (-86, 0, 10),  'knee_R': (86, 0, 0), 'foot_R': (0, 0, 0),
        'shoulder_L': (-46, 0, -24), 'elbow_L': (-52, 0, -18), 'hand_L': (0, 0, 0),
        'shoulder_R': (-46, 0, 24),  'elbow_R': (-52, 0, 18),  'hand_R': (0, 0, 0),
        'thumb_R': (0, 0, 0),
    }
    apply_body_pose_v3(xj, POSE_SIT_SCROLL, frame=0)

    # ===== S01 & S02 (f=0..88): BEAT-LOCKED PHONE SCROLLING + SMUG EXPRESSIONS =====
    # Phone sits naturally right in Xiaojiu's forward hands (world loc ~ (0.0, 0.30, 0.88), tilted up toward his face!)
    phone_hold_loc = (0.0, 0.30, 0.88)
    phone_hold_rot = (math.radians(-32), 0, 0)
    key_transform(phone['root'], 0, loc=phone_hold_loc, rot=phone_hold_rot, scale=1.18)
    show_phone_screen(phone, '01', 0)

    # Smug happy scroll face (flush vinyl eyes gently squinted at 0.72, looking down at phone!)
    set_face_v3(
        xj, 0, mouth='smug_grin', eye_scale=1.02, eye_squint_z=0.72, pupil_scale=1.0,
        gaze=(0.0, -0.015),
        brow_L=(0.014, -0.14), brow_R=(0.004, 0.08),
        head_squash=(1.0, 1.0, 1.0), sweat=0, blush_scale=1.05,
    )
    animate_blink(xj, 26, eye_sx=1.02, eye_sz=0.72)

    # BEAT-LOCKED THUMB SWIPES + HEAD BOUNCE on f=15, f=45 (03:00), f=59 (05:00)!
    for bf, scr_k, grin_m, use_arcs in [(15, '01', 'smug_grin', False), (45, '03', 'happy_open', False), (59, '05', 'happy_open', True)]:
        show_phone_screen(phone, scr_k, bf)
        key_transform(xj['arms']['R']['thumb'], bf - 3, rot=(0, 0, 0))
        key_transform(xj['arms']['R']['thumb'], bf,     rot=(math.radians(-42), 0, math.radians(-18)))
        key_transform(xj['arms']['R']['thumb'], bf + 5, rot=(0, 0, 0))
        key_transform(phone['root'], bf - 2, loc=phone_hold_loc, rot=phone_hold_rot, scale=1.18)
        key_transform(phone['root'], bf,     loc=(0.0, 0.29, 0.905), rot=(math.radians(-28), 0, math.radians(3)), scale=1.22)
        key_transform(phone['root'], bf + 5, loc=phone_hold_loc, rot=phone_hold_rot, scale=1.18)
        set_face_v3(
            xj, bf, mouth=grin_m, mouth_scale=(1.12, 1.0, 1.12) if grin_m == 'happy_open' else (1.06, 1.0, 1.06),
            eye_scale=1.04, eye_squint_z=0.76, pupil_scale=1.0, gaze=(0.0, -0.015),
            happy_arcs=use_arcs,
            brow_L=(0.022, -0.16), brow_R=(0.022, 0.16),
            head_squash=(1.06, 1.0, 0.94), sweat=0, blush_scale=1.20,
        )
        key_transform(xj['head_squash'], bf + 5, scale=(1.0, 1.0, 1.0))

    # ===== S03 (f=89..117): EXACT HEAVY BEAT SNAP -> ANIMATED B&W TV STATIC SNOW LEGS + BLUE ELECTRIC ARCS! =====
    set_tv_static(xj, 0.0, frame=88, seed_val=0.0)
    set_tv_static(xj, 1.0, frame=89, seed_val=1.0)
    set_elec_arcs_vis(xj, False, frame=88)
    set_elec_arcs_vis(xj, True, frame=89)

    for f in range(89, 300):
        set_tv_static(xj, 1.0, frame=f, seed_val=float(f * 3.73))
        if f % 2 == 0:
            for ai, arc in enumerate(xj['elec_arcs']):
                ang = (f * 0.95 + ai * 1.7) % (math.pi * 2)
                sc = 0.90 + 0.65 * ((f + ai) % 3 == 0)
                key_transform(arc, f, rot=(0.5 * math.sin(ang), 0.6 * math.cos(ang), ang), scale=sc)
    # Subtle knee shiver on rigid knees (+86 deg is bent down!)
    for f in range(89, 198, 2):
        shv = 3.2 if (f % 4 == 0) else -3.2
        key_transform(xj['legs']['L']['knee'], f, rot=(math.radians(86 + shv), 0, math.radians(shv * 0.6)))
        key_transform(xj['legs']['R']['knee'], f, rot=(math.radians(86 - shv), 0, math.radians(-shv * 0.6)))

    # ===== S04 (f=118..197): TRUE PIXAR FACIAL ACTING CLOSE-UP! =====
    # f=118 (HEAVY BEAT): Pupils DART sharply down, asymmetrical '蛤?!' brows, tiny 'o' mouth, sweat drop pops!
    key_transform(xj['head'], 117, rot=(math.radians(8), 0, 0))
    key_transform(xj['head'], 121, rot=(math.radians(14), math.radians(-5), math.radians(4)))
    set_face_v3(
        xj, 118, mouth='uhoh_o', mouth_scale=(1.0, 1.0, 1.0),
        eye_scale=1.22, eye_squint_z=1.08, pupil_scale=0.62, gaze=(0.006, -0.022),
        happy_arcs=False, squeeze_eyes=False,
        brow_L=(0.036, -0.22), brow_R=(-0.008, -0.26),  # Classic asymmetrical '蛤?!' brow!
        head_squash=(0.92, 1.0, 1.12), sweat=1, blush_scale=0.6,
    )
    key_transform(xj['head_squash'], 124, scale=(1.0, 1.0, 1.0))

    # f=148 (BEAT HIT): Determined grit-teeth face! Holds phone in left hand, plants right hand to push up!
    key_transform(xj['head'], 148, rot=(math.radians(6), 0, 0))
    set_face_v3(
        xj, 148, mouth='grit_teeth', mouth_scale=(1.12, 1.0, 1.08),
        eye_scale=1.06, eye_squint_z=0.66, pupil_scale=0.88, gaze=(0.0, 0.0),
        brow_L=(-0.014, 0.34), brow_R=(-0.014, -0.34),  # Intense furrowed V-brows!
        head_squash=(1.08, 1.0, 0.92), sweat=1, blush_scale=1.25,
    )
    key_transform(xj['arms']['L']['shoulder'], 148, rot=(math.radians(-40), 0, math.radians(22)))
    key_transform(xj['arms']['L']['elbow'], 148, rot=(math.radians(-42), 0, math.radians(-10)))
    key_transform(xj['arms']['R']['shoulder'], 148, rot=(math.radians(-30), 0, math.radians(-24)))
    key_transform(xj['arms']['R']['elbow'], 148, rot=(math.radians(-22), 0, math.radians(10)))
    key_transform(phone['root'], 148, loc=(0.24, 0.34, 0.88), rot=(math.radians(-15), math.radians(20), math.radians(-18)), scale=1.12)

    # f=163..197 (RECORD-STOP SILENCE): Straining UP off toilet — squeezed '><' pain eyes + clenched teeth!
    set_face_v3(
        xj, 165, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.18),
        squeeze_eyes=True,
        brow_L=(-0.018, 0.42), brow_R=(-0.018, -0.42),
        head_squash=(1.12, 1.0, 0.88), sweat=2, blush_scale=1.45,
    )
    key_transform(xj['root'], 163, loc=seat_root, rot=(0, 0, 0))
    key_transform(xj['root'], 196, loc=(0.0, 0.46, 0.02), rot=(0, 0, 0))
    key_transform(xj['pelvis'], 163, loc=(0, 0, 0.52), rot=(0, 0, 0))
    key_transform(xj['pelvis'], 196, loc=(0, 0, 0.64), rot=(0, 0, 0))
    key_transform(xj['torso'], 163, rot=(math.radians(14), 0, 0))
    key_transform(xj['torso'], 196, rot=(math.radians(4), 0, 0))
    for side, sx in (('L', 1), ('R', -1)):
        key_transform(xj['legs'][side]['hip'], 163, rot=(math.radians(-86), 0, -sx * math.radians(10)))
        key_transform(xj['legs'][side]['hip'], 196, rot=(math.radians(-14), 0, -sx * math.radians(8)))
        key_transform(xj['legs'][side]['knee'], 196, rot=(math.radians(18), 0, 0))
    key_transform(phone['root'], 163, loc=(0.24, 0.34, 0.88), rot=(math.radians(-15), math.radians(20), math.radians(-18)), scale=1.12)
    key_transform(phone['root'], 196, loc=(0.30, 0.22, 1.02), rot=(math.radians(-10), math.radians(18), math.radians(-12)), scale=1.12)

    # ===== S05 (f=198..248): EXPLOSIVE RUN AMOK BRASS DROP -> BENDY NOODLE LEGS BUCKLE + SCREAM + PHONE CATCH! =====
    set_leg_mode(xj, 'rigid', frame=197)
    set_leg_mode(xj, 'noodle', frame=198)
    animate_noodle_legs(xj, 198, 224, mode='buckle_split')
    animate_noodle_legs(xj, 225, 299, mode='flat_twitch')

    # f=198: BUG-EYED SCREAMING CARTOON HORROR! (eyes 1.38x, pinpoint 0.42x pupils, giant screaming jaw, both sweats!)
    set_face_v3(
        xj, 198, mouth='scream_huge', mouth_scale=(1.18, 1.0, 1.24),
        eye_scale=1.38, eye_squint_z=1.08, pupil_scale=0.42, gaze=(0.0, 0.012),
        squeeze_eyes=False, happy_arcs=False,
        brow_L=(0.052, -0.35), brow_R=(0.052, 0.35),
        head_squash=(0.86, 1.0, 1.18), sweat=2, blush_scale=0.6,
    )
    for f in range(200, 223, 3):
        sc_m = 1.26 if (f % 2 == 0) else 1.02
        key_transform(xj['face']['mouths']['scream_huge'], f, scale=(1.16, 1.0, sc_m))

    key_transform(xj['root'], 198, loc=(0.0, 0.42, 0.04), rot=(0, 0, 0))
    key_transform(xj['pelvis'], 198, loc=(0, 0, 0.62), rot=(math.radians(-8), math.radians(8), 0))
    key_transform(xj['torso'], 198, rot=(math.radians(-10), 0, 0))
    key_transform(xj['head'], 198, rot=(math.radians(-10), math.radians(-8), 0))
    # Arms flail UPWARD (-145 deg around X swings arms forward & skyward!)
    key_transform(xj['arms']['L']['shoulder'], 198, rot=(math.radians(-145), 0, math.radians(34)))
    key_transform(xj['arms']['L']['elbow'], 198, rot=(math.radians(-15), 0, 0))
    key_transform(xj['arms']['R']['shoulder'], 198, rot=(math.radians(-138), 0, math.radians(-38)))
    key_transform(xj['arms']['R']['elbow'], 198, rot=(math.radians(-20), 0, 0))

    # Mid-air tumble peak (f=210) -> SPLAT on tiles at f=223 (propped upright-leaning in wide noodle split holding caught phone!)
    key_transform(xj['root'], 210, loc=(0.0, 0.28, 0.05), rot=(0, 0, 0))
    key_transform(xj['pelvis'], 210, loc=(0, 0, 0.42), rot=(math.radians(12), math.radians(-10), 0))
    key_transform(xj['root'], 223, loc=(0.0, 0.10, 0.0), rot=(0, 0, 0))
    key_transform(xj['pelvis'], 223, loc=(0, 0, 0.24), rot=(math.radians(16), 0, 0))
    key_transform(xj['torso'], 223, rot=(math.radians(14), 0, 0))
    key_transform(xj['head'], 223, rot=(math.radians(-8), math.radians(8), 0))
    # Right arm lunges forward holding caught phone proudly 8cm off glossy floor, left arm braces!
    key_transform(xj['arms']['R']['shoulder'], 223, rot=(math.radians(-78), 0, math.radians(-14)))
    key_transform(xj['arms']['R']['elbow'], 223, rot=(math.radians(-28), 0, 0))
    key_transform(xj['arms']['L']['shoulder'], 223, rot=(math.radians(-32), 0, math.radians(48)))
    key_transform(xj['arms']['L']['elbow'], 223, rot=(math.radians(-24), 0, 0))

    # Phone launches spinning at f=198 -> arcs high at f=211 -> HEROICALLY CAUGHT FACE-UP at f=224!
    key_transform(phone['root'], 198, loc=(0.30, 0.22, 1.05), rot=(0.2, 0.4, -0.2), scale=1.12)
    key_transform(phone['root'], 211, loc=(-0.10, -0.28, 1.48), rot=(3.8, 2.4, 1.8), scale=1.15)
    key_transform(phone['root'], 224, loc=(-0.34, -0.44, 0.56), rot=(math.radians(-25), math.radians(16), math.radians(145)), scale=1.22)
    key_transform(phone['root'], 248, loc=(-0.34, -0.44, 0.58), rot=(math.radians(-22), math.radians(14), math.radians(145)), scale=1.22)

    # f=228 (CATCH DING BEAT!): Squished relieved proud grin ('手机没摔！')!
    set_face_v3(
        xj, 228, mouth='relief_smile', mouth_scale=(1.15, 1.0, 1.12),
        eye_scale=1.08, eye_squint_z=0.72, pupil_scale=0.95, gaze=(-0.014, -0.008),
        brow_L=(0.018, -0.18), brow_R=(0.018, 0.18),
        head_squash=(1.12, 1.0, 0.88), sweat=1, blush_scale=1.20,
    )
    key_transform(xj['head_squash'], 235, scale=(1.0, 1.0, 1.0))

    # ===== S06 (f=249..299): HOLY-GRAIL TOILET PAPER REVEAL + CINEMATIC DOLLY ZOOM (希区柯克变焦)! =====
    set_face_v3(
        xj, 249, mouth='scream_huge', mouth_scale=(1.10, 1.0, 1.18),
        eye_scale=1.38, eye_squint_z=1.08, pupil_scale=0.45, gaze=(0.0, 0.008),
        brow_L=(0.048, -0.32), brow_R=(0.048, 0.32),
        head_squash=(0.90, 1.0, 1.14), sweat=2, blush_scale=0.5,
    )
    bath['paper_spot'].data.energy = 0.0
    bath['paper_spot'].data.keyframe_insert('energy', frame=248)
    bath['paper_spot'].data.energy = 680.0
    bath['paper_spot'].data.keyframe_insert('energy', frame=255)
    bath['paper_spot'].data.energy = 1100.0
    bath['paper_spot'].data.keyframe_insert('energy', frame=299)

    # Xiaojiu tucked slightly left reaching his trembling left arm into bottom-left foreground toward Holy Toilet Paper!
    key_transform(xj['root'], 249, loc=(-0.54, 0.18, 0.0), rot=(0, 0, math.radians(-16)))
    key_transform(xj['arms']['L']['shoulder'], 252, rot=(math.radians(-92), 0, math.radians(-12)))
    key_transform(xj['arms']['L']['elbow'], 252, rot=(math.radians(-6), 0, 0))
    key_transform(bath['paper_grp'], 0,   loc=(0.0, -2.15, 0.88), scale=1.35)
    key_transform(bath['paper_grp'], 254, loc=(0.0, -2.15, 0.88), scale=1.35)
    key_transform(bath['paper_grp'], 296, loc=(0.0, -7.6, 0.94),  scale=2.35)

    # ===== 6-SHOT BEAT-LOCKED CINEMATIC CAMERAS (RAZOR-SHARP FOCUS ON EVERY SHOT!) =====
    # S01 (f=0..44): Cozy warm 3/4 medium shot — FULL Xiaojiu seated cleanly on toilet cupping phone!
    key_cam(cam, 0,  loc=(-0.92, -1.18, 1.24), target=(0.0, 0.56, 0.94), lens=34.0, fstop=4.0)
    key_cam(cam, 44, loc=(-0.76, -1.04, 1.22), target=(0.0, 0.54, 0.96), lens=38.0, fstop=4.0)

    # S02 (f=45..88): Clean unobstructed angled close-up outside right shoulder framing FULL GLOWING PHONE UI ('03:00'->'05:00')!
    key_cam(cam, 45, loc=(-0.44, 0.54, 1.02), target=(0.0, 0.29, 0.87), lens=36.0, fstop=5.6)
    key_cam(cam, 88, loc=(-0.38, 0.49, 0.99), target=(0.0, 0.29, 0.87), lens=42.0, fstop=5.6)

    # S03 (f=89..117): Low dramatic close-up ON FORWARD LEGS — Crisp B&W TV Static Snow + Crackling Blue Lightning!
    key_cam(cam, 89,  loc=(-0.68, -0.82, 0.44), target=(0.0, 0.42, 0.32), lens=34.0, fstop=4.0)
    key_cam(cam, 117, loc=(-0.50, -0.68, 0.40), target=(0.0, 0.42, 0.30), lens=40.0, fstop=4.0)

    # S04 (f=118..197): RAZOR-SHARP PIXAR FACIAL ACTING HERO SHOT — eye dart -> asymmetrical brow -> '><' grit push!
    key_cam(cam, 118, loc=(-0.20, -0.96, 1.28), target=(0.0, 0.62, 1.22), lens=44.0, fstop=4.5)
    key_cam(cam, 155, loc=(-0.14, -0.84, 1.28), target=(0.0, 0.62, 1.24), lens=48.0, fstop=4.5)
    key_cam(cam, 197, loc=(-0.22, -0.96, 1.42), target=(0.0, 0.48, 1.34), lens=40.0, fstop=4.5)

    # S05 (f=198..248): WIDE DYNAMIC ACTION SHOT catching full S-curve Rubber Noodle Legs + screaming face + proud phone catch!
    key_cam(cam, 198, loc=(-0.95, -1.72, 0.92), target=(0.0, 0.32, 0.72), lens=26.0, fstop=4.5)
    key_cam(cam, 224, loc=(-0.98, -1.86, 0.84), target=(-0.04, 0.02, 0.44), lens=25.0, fstop=4.5)
    key_cam(cam, 248, loc=(-0.82, -1.68, 0.78), target=(-0.06, -0.04, 0.44), lens=28.0, fstop=4.5)

    # S06 (f=249..299): CLEAN UNOBSTRUCTED HITCHCOCK DOLLY ZOOM!
    # Camera sits cleanly right of Xiaojiu's head, framing his reaching hand bottom-left + Glowing Holy Toilet Paper DEAD CENTER!
    key_cam(cam, 249, loc=(0.24, -0.22, 0.86), target=(-0.04, -2.15, 0.86), lens=28.0, fstop=4.5)
    key_cam(cam, 255, loc=(0.24, -0.22, 0.86), target=(-0.04, -2.15, 0.86), lens=30.0, fstop=4.5)
    key_cam(cam, 299, loc=(0.22,  0.55, 0.92), target=(-0.02, -7.6,  0.94), lens=56.0, fstop=5.0)

    make_cam_stepped(cam, cut_frames)
    s.frame_start = 0
    s.frame_end = 299

    qa_map = {
        '01_smug_scroll': 16,
        '02_phone_05min': 62,
        '03_tv_static_legs': 96,
        '04_face_eyedart': 122,
        '05_face_grit_push': 172,
        '06_noodle_scream': 202,
        '07_floor_phone_catch': 232,
        '08_dolly_toilet_paper': 286,
    }
    return s, qa_map, cut_frames


def main():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['qa', 'full'], required=True)
    ap.add_argument('--samples', type=int, default=8)
    args = ap.parse_args(argv)

    t0 = time.time()
    s, qa_map, cut_frames = build_and_animate_ep04_10s(samples=args.samples)
    cut_guard = set()
    for cf in cut_frames:
        cut_guard.add(cf - 1)
        cut_guard.add(cf)

    if args.mode == 'qa':
        for tag, f in qa_map.items():
            s.render.use_motion_blur = (f not in cut_guard)
            s.frame_set(f)
            s.render.filepath = str(QA_DIR / f'{tag}_f{f:03d}.png')
            bpy.ops.render.render(write_still=True)
            print(f'QA saved: {tag} @ f={f}')
    else:
        for f in range(300):
            out_p = RAW_DIR / f'f_{f:04d}.png'
            if out_p.exists() and out_p.stat().st_size > 10000:
                continue
            s.render.use_motion_blur = (f not in cut_guard)
            s.frame_set(f)
            s.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            if f % 30 == 0:
                print(f'[ep04_10s] f={f:03d}/299 ({(time.time()-t0)/(f+1):.2f}s/f)', flush=True)
    print(f'EP04_10S_RENDER_DONE in {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
