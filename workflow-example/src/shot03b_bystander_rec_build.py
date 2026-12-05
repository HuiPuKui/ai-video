#!/usr/bin/env python3
"""Build EP07 Shot 03B — Opposite Window Bystander Comedy Cut (`shot03b_bystander_rec.blend`, 78f = 2.60s @ 30fps).

Deadpan comedy payoff (inspired by EP05's streetlamp bystander cut):
- Foreground: Cozy sunny interior room + wide open window. Two bewildered stylized NPCs (coral & sunny-yellow hoodies)
  stand at the window sill staring out across the street.
- Midground/Background: Right outside the window center on the opposite building rooftop, tiny blue-and-silver Xiaojiu
  is STILL spinning wildly at 280 RPM inside a white tornado vortex!
- Acting (`f 1..78`):
  - `f  1..22`: Both bystanders stare blankly out the window, heads tilting in sync (`???`).
  - `f 23..42`: Right bystander calmly raises smartphone up into the window frame with glowing red `● REC` dot!
  - `f 43..78`: Subtle camera push-in (`32mm -> 38mm`) while red REC dot blinks & distant Xiaojiu spins like a beyblade!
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
    make_rbox,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from npc_characters import create_stylized_npc
from ep07_props import (
    vis_tree,
    setup_sunny_sky_world,
    create_iron_helmet,
    create_vortex_ribbons,
    create_bystander_window_stage,
    create_fluffy_cloud,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot03b_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 78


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


def aim_cam(cam, loc, target, lens=32.0, frame=1):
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
        samples=24,
        motion_blur=True,
        shutter=0.30,
        bloom_strength=0.14,
        bloom_threshold=1.25,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.15

    setup_sunny_sky_world(sc, zenith='#3A98F8', horizon='#C2E6FF', ground='#94B5D4', strength=1.10)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Characters')
    col_cam = ensure_collection('CameraAndLights')

    # Foreground cozy window stage
    win = create_bystander_window_stage('WindowS03B', col=col_env)

    # Opposite building rooftop right outside the window center (`Y = 10.5`, rooftop deck at `Z = 0.85`)
    m_bldg = make_mat('OppBldg', '#DCE6F2', roughness=0.62)
    m_cap = make_mat('OppCap', '#F1F5F9', roughness=0.50)
    m_win_b = make_mat('OppWin', '#5A708C', roughness=0.25)
    make_rbox('OppRoof_Body', (8.5, 6.5, 14.0), bevel=0.14, loc=(0, 11.2, -6.15), mat=m_bldg, col=col_env)
    make_rbox('OppRoof_Para', (8.7, 0.35, 0.55), bevel=0.05, loc=(0, 8.1, 1.10), mat=m_cap, col=col_env)
    # Flanking distant skyline towers + clouds
    make_rbox('SkyTower_L', (5.5, 5.5, 24.0), bevel=0.18, loc=(-8.5, 22.0, -4.0), mat=m_bldg, col=col_env)
    make_rbox('SkyTower_R', (5.5, 5.5, 25.0), bevel=0.18, loc=( 8.5, 21.0, -4.0), mat=m_bldg, col=col_env)
    for fi in range(5):
        make_rbox(f'OppW_{fi}', (6.6, 0.12, 0.85), bevel=0.03, loc=(0, 7.92, -0.5 - fi * 2.0), mat=m_win_b, col=col_env)
    create_fluffy_cloud('CloudB1', loc=(-3.8, 22.0, 8.5), scale=1.1, col=col_env)
    create_fluffy_cloud('CloudB2', loc=(4.2, 24.0, 9.6), scale=1.0, col=col_env)

    # Lighting: warm sunny outdoor key + soft cozy indoor bounce
    add_light('SunOut', 'SUN', energy=3.8, color='#FFF6E5', loc=(6, -6, 12), rot=(math.radians(46), math.radians(-18), math.radians(28)), col=col_cam)
    add_light('IndoorFill', 'AREA', energy=120.0, color='#FFF8EE', loc=(0.0, -2.0, 2.8), rot=(math.radians(52), 0, 0), size=3.5, col=col_cam)

    # TWO bewildered bystanders inside the room looking out through the window!
    # Left bystander (coral hoodie) stands at (-0.64, 0.55, 0.0), facing mostly +Y (155 deg) so we see 3/4 side-back & face turn!
    npc_l = create_stylized_npc('BystanderL', hoodie_hex='#F97316', hair_hex='#27201C', shoe_hex='#EF4444', col=col_char)
    npc_l['root'].location = (-0.66, 0.52, 0.0)
    npc_l['root'].rotation_euler = (0.0, 0.0, math.radians(150.0))

    # Right bystander (sunny-yellow hoodie) stands at (+0.66, 0.52, 0.0), facing -150 deg, raises smartphone to record!
    npc_r = create_stylized_npc('BystanderR', hoodie_hex='#EAB308', hair_hex='#1E293B', shoe_hex='#0EA5E9', col=col_char)
    npc_r['root'].location = (0.66, 0.52, 0.0)
    npc_r['root'].rotation_euler = (0.0, 0.0, math.radians(-150.0))

    # Distant Xiaojiu spinning like a beyblade on the opposite rooftop (scaled 1.25x so silhouette reads crisply on phone screens!)
    xj_far = create_xiaojiu_v4('XJ_Far', col=col_char)
    vis_tree(xj_far['hair_grp'], 1, False)
    xj_far['root'].scale = (1.28, 1.28, 1.28)
    helm_far = create_iron_helmet('IronHelmFar', col=col_char, parent=xj_far['head_squash'], loc=(0.0, 0.0, 0.235))
    vortex_far = create_vortex_ribbons('VortexFar', col=col_char)
    vortex_far['root'].scale = (1.35, 1.35, 1.35)

    # Set distant Xiaojiu centrifugal flail pose once
    apply_body_pose_v4(xj_far, {
        'pelvis_loc': (0, 0, 0.64),
        'shoulder_L': (-10, -76, 0), 'elbow_L': (-12, -14, 0),
        'shoulder_R': (-10, 76, 0), 'elbow_R': (-12, 14, 0),
        'hip_L': (10, -16, 0), 'hip_R': (-10, 16, 0),
    }, 1)
    set_face_v4(xj_far, 1, mouth='scream_huge', eye_scale=1.2)

    # Camera inside room looking through the two bystanders out onto the opposite rooftop!
    cam_data = bpy.data.cameras.new('Cam_Shot03B')
    cam_data.lens = 32.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot03B', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    # Keep bystanders' resting arms clean
    key_transform(npc_l['arms']['L']['shoulder'], 1, rot=(math.radians(-18), 0, 0))
    key_transform(npc_l['arms']['R']['shoulder'], 1, rot=(math.radians(-18), 0, 0))
    key_transform(npc_r['arms']['L']['shoulder'], 1, rot=(math.radians(-14), 0, 0))

    for f in range(1, F_END + 1):
        # Subtle comic push-in (`32mm -> 39mm`)
        t_p = smoothstep(12, 74, f)
        aim_cam(cam, (0.0, lerp(-1.75, -1.55, t_p), 1.62), (0.0, 6.0, 2.02), lens=lerp(32.0, 39.0, t_p), frame=f)

        # Distant Xiaojiu spinning nonstop on opposite rooftop (`Y = 10.2, Z = 1.45`)!
        spin_z = -math.radians(f * 46.0)
        key_transform(xj_far['root'], f, loc=(0.08 * math.sin(f * 0.3), 10.2, 1.48 + 0.08 * math.sin(f * 0.25)), rot=(0.0, 0.0, spin_z))
        key_transform(helm_far['copter']['rotor'], f, rot=(0.0, 0.0, math.radians(f * 130.0)))
        key_transform(vortex_far['root'], f, loc=(0.0, 10.2, 1.48))
        for bi, band in enumerate(vortex_far['bands']):
            key_transform(band, f, rot=(0.12 * math.sin(f * 0.2 + bi), 0.0, -math.radians(f * (38.0 + bi * 8.0))))

        # Bystander bewildered head tilts (`f 8..22`) + glancing at each other slightly (`f 50..68`)
        tilt = math.radians(14.0 * smoothstep(8, 20, f))
        glance_l = math.radians(lerp(0.0, -28.0, smoothstep(48, 62, f)))
        glance_r = math.radians(lerp(0.0, 22.0, smoothstep(52, 66, f)))
        key_transform(npc_l['head'], f, rot=(math.radians(8.0), tilt, glance_l))
        key_transform(npc_r['head'], f, rot=(math.radians(8.0), -tilt, glance_r))

        # Right bystander calmly raises smartphone (`f 20..36`) right into frame to film!
        t_ph = ease_out_cubic(20, 36, f)
        key_transform(npc_r['arms']['R']['shoulder'], f, rot=(math.radians(lerp(-14, -104, t_ph)), math.radians(lerp(0, 26, t_ph)), 0))
        key_transform(npc_r['arms']['R']['elbow'], f, rot=(math.radians(lerp(-10, -18, t_ph)), 0, 0))

        # Smartphone tracks smoothly from bystander's hand up into crisp filming position inside the window!
        show_ph = (f >= 18)
        vis_tree(win['phone'], f, show_ph)
        if show_ph:
            px = lerp(0.55, 0.41, t_ph)
            py = lerp(0.60, 0.88, t_ph)
            pz = lerp(1.05, 1.46, t_ph)
            key_transform(win['phone'], f, loc=(px, py, pz), rot=(math.radians(4.0), 0.0, math.radians(-10.0)))
            # Blinking red REC dot every 10 frames!
            rec_on = (f >= 36) and (((f - 36) // 8) % 2 == 0)
            vis_tree(win['rec_dot'], f, rec_on)

    out_blend = BLEND_DIR / 'shot03b_bystander_rec.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 03B] Saved {out_blend}')

    # Ultra-fast 6-sample QA stills (40% res, raytracing OFF)
    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (14, 42, 66):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    # Restore full HD settings in saved .blend!
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 03B] QA complete!')


if __name__ == '__main__':
    build_scene()
