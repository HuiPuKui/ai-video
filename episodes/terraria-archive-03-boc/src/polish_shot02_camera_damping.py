#!/usr/bin/env python3
"""
EP03 Shot 02 (Option A) — Multi-Camera Timeline Marker Conversion + Cinema Spring-Damper
& Over-the-Shoulder Backpedal Glance Polish (100% Idempotent!)
Target: `episodes/terraria-archive-03-boc/shots/shot02_p1_swarm_grenade.blend`

Converts/updates Shot 02 into 3 independent Timeline Marker sub-cut cameras inside `00_Shot_Cameras`:
  1. `CAM_S02a_Retreat_GrabGun`          (F1..125)  — Backpedaling + Lao Chen grabs Undertaker off crate + Shots #1-#3
  2. `CAM_S02b_Backpedal_Glances_Impact` (F126..245)— Fighting backpedal + 2 damped glances back at elevator + Creeper visor slam
  3. `CAM_S02c_Grenade_Wipe`             (F246..375)— Inside cage + Grenade #1 wipe + 3 Tissue Samples + Brain solidifies

Guarantees:
  - ALL 20 Creepers + BOTH Hit-Creepers `TRACK_TO` constraints locked onto `Active_ShotCamera_Follow` (`-Y`, `UP_Z`)
    so every single golden-amber eyeball stares DEAD AT THE CAMERA (zero sideways eyes!).
  - Gimbal-free spherical `(az, el)` + pure local-Z `roll` 2nd-order spring-damper inertia.
  - 2 crisp panicked damped over-the-shoulder glances back at the elevator doorway (`F147..162`, `F187..202`).
"""

import math
import os
import sys
import bpy
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT02_BLEND = os.path.join(EP_DIR, "shots", "shot02_p1_swarm_grenade.blend")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def eval_catmull_path(keys, fr):
    if fr <= keys[0][0]:
        return Vector(keys[0][1])
    if fr >= keys[-1][0]:
        return Vector(keys[-1][1])
    for i in range(len(keys) - 1):
        f0, p0 = keys[i]
        f1, p1 = keys[i + 1]
        if f0 <= fr <= f1:
            t = (fr - f0) / float(f1 - f0)
            pm1 = keys[max(0, i - 1)][1]
            p2 = keys[min(len(keys) - 1, i + 2)][1]
            t2, t3 = t * t, t * t * t
            out = []
            for k in range(3):
                v = 0.5 * (
                    (2.0 * p0[k])
                    + (-pm1[k] + p1[k]) * t
                    + (2.0 * pm1[k] - 5.0 * p0[k] + 4.0 * p1[k] - p2[k]) * t2
                    + (-pm1[k] + 3.0 * p0[k] - 3.0 * p1[k] + p2[k]) * t3
                )
                out.append(v)
            return Vector(out)
    return Vector(keys[-1][1])


def spring_damper_1d(targets, dt=1.0 / 30.0, freq_hz=2.8, zeta=0.72, init_val=None, init_vel=0.0):
    if not targets:
        return []
    w = 2.0 * math.pi * freq_hz
    x = targets[0] if init_val is None else init_val
    v = init_vel
    sub = 4
    h = dt / sub
    out = []
    for u in targets:
        for _ in range(sub):
            a = (w * w) * (u - x) - (2.0 * zeta * w) * v
            v += a * h
            x += v * h
        out.append(x)
    return out


def spring_damper_vec3(vecs, dt=1.0 / 30.0, freq_hz=2.4, zeta=0.78, init_vec=None, init_vel=None):
    iv = vecs[0] if init_vec is None else init_vec
    ivel = Vector((0.0, 0.0, 0.0)) if init_vel is None else init_vel
    xs = spring_damper_1d([p.x for p in vecs], dt, freq_hz, zeta, iv.x, ivel.x)
    ys = spring_damper_1d([p.y for p in vecs], dt, freq_hz, zeta, iv.y, ivel.y)
    zs = spring_damper_1d([p.z for p in vecs], dt, freq_hz, zeta, iv.z, ivel.z)
    return [Vector((x, y, z)) for x, y, z in zip(xs, ys, zs)]


def iter_action_fcurves(act):
    if not act:
        return
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def clear_fcurves(db, data_paths):
    ad = db.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in list(bag.fcurves):
                        if fc.data_path in data_paths:
                            bag.fcurves.remove(fc)
    elif hasattr(act, "fcurves"):
        for fc in list(act.fcurves):
            if fc.data_path in data_paths:
                act.fcurves.remove(fc)


def set_const_keys(db, data_path, frame_vals):
    clear_fcurves(db, (data_path,))
    for fr, val in frame_vals:
        setattr(db, data_path, val)
        db.keyframe_insert(data_path=data_path, frame=fr)
    if db.animation_data and db.animation_data.action:
        for fc in iter_action_fcurves(db.animation_data.action):
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc.update()


def write_cam_keys(cam_obj, f_start, locs, rots, lenses):
    clear_fcurves(cam_obj, ("location", "rotation_euler"))
    clear_fcurves(cam_obj.data, ("lens",))
    for i, (loc, rot, lens) in enumerate(zip(locs, rots, lenses)):
        fr = f_start + i
        cam_obj.location = loc
        cam_obj.rotation_euler = Euler((rot.x, rot.y, rot.z), 'XYZ')
        cam_obj.data.lens = lens
        cam_obj.keyframe_insert("location", frame=fr)
        cam_obj.keyframe_insert("rotation_euler", frame=fr)
        cam_obj.data.keyframe_insert("lens", frame=fr)
    for db, paths in ((cam_obj, ("location", "rotation_euler")), (cam_obj.data, ("lens",))):
        if db.animation_data and db.animation_data.action:
            for fc in iter_action_fcurves(db.animation_data.action):
                if fc.data_path in paths:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()


def look_dir_to_euler(az, el, roll_rad, prev_euler=None):
    c_el = math.cos(el)
    fwd = Vector((c_el * math.cos(az), c_el * math.sin(az), math.sin(el)))
    q_look = fwd.to_track_quat('-Z', 'Y')
    q_final = q_look @ Quaternion((0.0, 0.0, 1.0), roll_rad)
    return q_final.to_euler('XYZ', prev_euler) if prev_euler is not None else q_final.to_euler('XYZ')


def ensure_multi_camera_setup(sc):
    """Ensure 00_Shot_Cameras + 3 sub-cut cameras + Active_ShotCamera_Follow exist cleanly."""
    cam_col = bpy.data.collections.get("00_Shot_Cameras")
    if cam_col is None:
        cam_col = bpy.data.collections.new("00_Shot_Cameras")
        sc.collection.children.link(cam_col)

    follow = bpy.data.objects.get("Active_ShotCamera_Follow")
    if follow is None:
        follow = bpy.data.objects.new("Active_ShotCamera_Follow", None)
        follow.empty_display_type = 'PLAIN_AXES'
        follow.empty_display_size = 0.08
        cam_col.objects.link(follow)

    # Re-parent any camera-attached children from old CONTAIN03_Cam_16x9 / CONTAIN03_POV_Rig onto Active_ShotCamera_Follow!
    old_cam = bpy.data.objects.get("CONTAIN03_Cam_16x9")
    old_rig = bpy.data.objects.get("CONTAIN03_POV_Rig")
    old_aim = bpy.data.objects.get("CONTAIN03_POV_Aim")

    if old_cam is not None:
        sc.frame_set(1)
        for ch in list(old_cam.children):
            local_m = ch.matrix_local.copy()
            ch.parent = follow
            ch.matrix_parent_inverse.identity()
            ch.matrix_local = local_m
    if old_rig is not None:
        sc.frame_set(1)
        for ch in list(old_rig.children):
            if ch is old_cam:
                continue
            local_m = ch.matrix_local.copy()
            ch.parent = follow
            ch.matrix_parent_inverse.identity()
            ch.matrix_local = local_m

    for old in (old_cam, old_rig, old_aim):
        if old is not None:
            try:
                bpy.data.objects.remove(old, do_unlink=True)
            except Exception:
                pass

    cuts = [
        ("CAM_S02a_Retreat_GrabGun",          "S02a 倒退摸台拿枪+压制射击",    1,   125),
        ("CAM_S02b_Backpedal_Glances_Impact", "S02b 边退边回头瞄电梯+飞眼撞镜", 126, 245),
        ("CAM_S02c_Grenade_Wipe",             "S02c 入笼手榴弹清场+组织样本",   246, 375),
    ]

    cams = []
    for cname, mlabel, f0, f1 in cuts:
        co = bpy.data.objects.get(cname)
        if co is None:
            cd = bpy.data.cameras.new(cname)
            cd.lens = 24.0
            cd.sensor_width = 36.0
            cd.clip_start = 0.05
            cd.clip_end = 500.0
            co = bpy.data.objects.new(cname, cd)
            cam_col.objects.link(co)
        co.rotation_mode = 'XYZ'
        co.hide_render = False
        # Visibility gating in 3D viewport so only active cut camera frustum is visible!
        vis_keys = []
        if f0 > 1:
            vis_keys.append((1, True))
        vis_keys.append((f0, False))
        if f1 < 375:
            vis_keys.append((f1 + 1, True))
        set_const_keys(co, "hide_viewport", vis_keys)
        cams.append((co, mlabel, f0, f1))

    # Rebuild Timeline Camera Markers cleanly
    for m in list(sc.timeline_markers):
        sc.timeline_markers.remove(m)
    for co, mlabel, f0, _ in cams:
        mk = sc.timeline_markers.new(mlabel, frame=f0)
        mk.camera = co

    # Rebuild CONSTANT COPY_TRANSFORMS constraints on Active_ShotCamera_Follow
    for c in list(follow.constraints):
        follow.constraints.remove(c)
    clear_fcurves(follow, tuple(f'constraints["Track_{co.name}"].influence' for co, _, _, _ in cams))
    for co, _, f0, f1 in cams:
        con = follow.constraints.new('COPY_TRANSFORMS')
        con.name = f"Track_{co.name}"
        con.target = co
        dp = f'constraints["{con.name}"].influence'
        vals = []
        if f0 > 1:
            vals.append((1, 0.0))
        vals.append((f0, 1.0))
        if f1 < 375:
            vals.append((f1 + 1, 0.0))
        for fr, val in vals:
            con.influence = val
            follow.keyframe_insert(data_path=dp, frame=fr)
        if follow.animation_data and follow.animation_data.action:
            for fc in iter_action_fcurves(follow.animation_data.action):
                if fc.data_path == dp:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'
                    fc.update()

    sc.camera = cams[0][0]
    return [c[0] for c in cams], follow


def configure_clean_workspaces(sc):
    for ws in bpy.data.workspaces:
        is_layout = (ws.name == "Layout")
        for scr in ws.screens:
            for area in scr.areas:
                if area.type != 'VIEW_3D':
                    continue
                sp = area.spaces.active
                sp.region_3d.view_perspective = 'CAMERA'
                sp.shading.type = 'RENDERED'
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = False
                sp.overlay.show_axis_y = False
                sp.overlay.show_axis_z = False
                sp.overlay.show_relationship_lines = False
                if is_layout:
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False
                    sp.overlay.show_cursor = False


def main():
    do_qa = "--qa" in sys.argv
    bpy.ops.wm.open_mainfile(filepath=SHOT02_BLEND)
    sc = bpy.context.scene
    (c_a, c_b, c_c), follow = ensure_multi_camera_setup(sc)

    dt = 1.0 / 30.0

    # =========================================================================
    # 1) CANONICAL CONTINUOUS SHOT 02 OPTION A TRAJECTORY (F1..375)
    # =========================================================================
    pov_path = [
        (1,   ( 3.45, 2.35, 1.42)),  # Exact S01 f=186 handoff!
        (42,  ( 1.65, 2.48, 1.48)),  # Backing up facing oncoming swarm & UPRIGHT Lao Chen!
        (60,  ( 0.55, 2.55, 1.48)),  # Watching Lao Chen draw Undertaker cleanly from his waist holster (`F56`)!
        (100, (-0.85, 2.65, 1.48)),  # Backpedaling as Lao Chen fires Shots #1-#2!
        (132, (-2.85, 2.75, 1.48)),  # Glance Back #1 (earlier, slower ~108 deg peripheral check!)
        (166, (-5.15, 2.95, 1.48)),  # Glance Back #2 (earlier, slower ~112 deg peripheral check!)
        (194, (-6.55, 3.25, 1.48)),  # Still IN CORRIDOR approaching elevator entrance!
        (212, (-6.85, 3.55, 1.46)),  # Hit-Creeper #2 slams visor (`F210`) IN CORRIDOR + Darkness!
        (246, (-7.15, 3.95, 1.48)),  # IN CORRIDOR right before entering elevator: Lao Chen HURLS Grenade #1!
        (264, (-7.82, 5.95, 1.42)),  # POV enters cage facing SOUTH (-Y): gate handle (-8.18) sits cleanly on SCREEN-RIGHT!
        (271, (-7.20, 5.92, 1.38)),  # Body + camera lead slightly left (+X) so handle (-7.65) stays on SCREEN-RIGHT!
        (278, (-6.62, 5.94, 1.34)),  # Body + camera glide left WITH gate -> handle (-6.98) stays on SCREEN-RIGHT!
        (281, (-6.54, 5.96, 1.32)),  # Gate slams SHUT (-6.74) -> real gloved right hand STILL cleanly on SCREEN-RIGHT!
        (287, (-8.18, 6.06, 1.04)),  # POV CROUCHES DOWN ALONGSIDE LAO CHEN right behind 1.0m blast skirt!
        (326, (-8.12, 6.16, 1.06)),  # Staying crouched watching blast thru bars & 3 Tissue Samples bouncing onto grate!
        (375, (-7.95, 6.25, 1.38)),  # Rising back up as distant Brain slowly emerges & solidifies through bars!
    ]
    aim_path = [
        (1,   ( 6.45, 3.00, 3.35)),  # Exact S01 f=186 handoff!
        (45,  ( 4.85, 3.45, 1.95)),  # Framing upright Lao Chen drawing from waist holster & oncoming eyes!
        (60,  ( 3.90, 3.40, 1.75)),  # Smoothly holding Lao Chen & eyes (no crate detour!)
        (84,  ( 4.80, 3.30, 1.95)),  # Lao Chen Shot #1 -> Creepers!
        (120, ( 2.80, 3.25, 1.88)),  # Lao Chen Shots #2-#3!
        (140, ( 1.25, 3.30, 1.92)),  # Lao Chen Shot #4!
        (178, (-1.20, 3.20, 1.85)),  # Lao Chen Shot #5!
        (210, (-4.80, 3.25, 1.65)),  # Facing corridor as Hit-Creeper #2 slams visor!
        (246, (-3.60, 3.00, 1.75)),  # Watching Lao Chen hurl Grenade #1 down corridor BEFORE entering elevator!
        (266, (-7.60, 4.85, 1.26)),  # Facing SOUTH (-Y): handle (-8.18) + real RIGHT HAND cleanly on SCREEN-RIGHT!
        (273, (-6.92, 4.85, 1.26)),  # Gliding left with gate: handle (-7.46) + real RIGHT HAND stay on SCREEN-RIGHT!
        (281, (-6.36, 4.85, 1.24)),  # Gate slams shut (-6.74): real RIGHT HAND stays on SCREEN-RIGHT the entire push!
        (288, (-4.40, 2.95, 1.50)),  # Crouched peeking over 1.0m steel skirt THROUGH IRON BARS as Grenade #1 BLOWS!
        (324, (-7.65, 5.55, 0.25)),  # Glancing down at 3 glowing Tissue Samples on steel grate!
        (352, (-5.40, 2.80, 2.05)),  # Rising back up through bars into smoky corridor!
        (375, (-6.65, 2.55, 2.05)),  # Locking onto distant solidifying Brain through bars -> S03!
    ]

    spine_loc, spine_az, spine_el = [], [], []
    prev_az = None

    for fr in range(1, 376):
        p = eval_catmull_path(pov_path, fr)
        a = eval_catmull_path(aim_path, fr)

        # ---------------------------------------------------------------------
        # TWO EARLIER, SLOWER, NATURAL ~108° PERIPHERAL OVER-THE-SHOULDER GLANCES!
        #   - NOT spinning 180° — turning ~108..112° left so the 24mm wide-angle lens catches
        #     the corridor & glowing steel elevator bay comfortably in peripheral vision!
        #   - Glance #1 (F106..134, 28f = 0.93s): smooth unhurried peripheral check earlier in corridor!
        #   - Glance #2 (F154..182, 28f = 0.93s): smooth unhurried peripheral check confirming elevator bay!
        # ---------------------------------------------------------------------
        g1_w = smoothstep(106.0, 115.0, fr) * (1.0 - smoothstep(125.0, 134.0, fr))
        g2_w = smoothstep(154.0, 163.0, fr) * (1.0 - smoothstep(173.0, 182.0, fr))

        d_base = a - p
        az_base = math.atan2(d_base.y, d_base.x)
        el_base = math.atan2(d_base.z, math.hypot(d_base.x, d_base.y))

        # Turn ~+130 deg LEFT (Glance #1) and ~+126 deg LEFT (Glance #2) — natural peripheral check
        # clearly catching the corridor & glowing steel elevator bay in the left third (NOT staring flat at rock wall, NOT 180°)!
        az = az_base + math.radians(130.0) * g1_w + math.radians(126.0) * g2_w
        el = el_base + (math.radians(-1.0) - el_base) * (g1_w + g2_w)

        if prev_az is not None:
            while az - prev_az > math.pi:
                az -= math.tau
            while az - prev_az < -math.pi:
                az += math.tau
        prev_az = az

        spine_loc.append(p)
        spine_az.append(az)
        spine_el.append(el)

    # =========================================================================
    # 2) SECOND-ORDER SPRING-DAMPER PHYSICS (Silkier, less frantic head-turn freq=2.45 Hz!)
    # =========================================================================
    damped_loc = spring_damper_vec3(spine_loc, dt=dt, freq_hz=2.30, zeta=0.80, init_vec=spine_loc[0])
    damped_az = spring_damper_1d(spine_az, dt=dt, freq_hz=2.45, zeta=0.74, init_val=spine_az[0])
    damped_el = spring_damper_1d(spine_el, dt=dt, freq_hz=2.55, zeta=0.74, init_val=spine_el[0])

    # =========================================================================
    # 3) HUMAN HANDHELD BIOMECHANICS (Backward Steps, Glance Cant, Visor Slam, Blast Shake!)
    # =========================================================================
    n_tot = len(damped_loc)
    final_loc, final_rot, final_lens = [], [], []
    prev_e = None

    for i in range(n_tot):
        fr = 1 + i
        t = fr * dt
        p = damped_loc[i].copy()
        az = damped_az[i]
        el = damped_el[i]

        # Authentic frightened backward walking footsteps (F6..234)
        walk_w = smoothstep(4.0, 14.0, fr) * (1.0 - smoothstep(224.0, 238.0, fr))
        step_ph = t * 2.45 * math.tau
        step_dip = -0.036 * (max(0.0, math.sin(step_ph)) ** 1.6) + 0.018 * math.cos(step_ph)
        step_sway = 0.026 * math.sin(step_ph * 0.5)

        # Head-turn roll cant proportional to yaw angular velocity (makes both over-the-shoulder glances feel 100% human!)
        az_vel = (damped_az[min(n_tot - 1, i + 1)] - damped_az[max(0, i - 1)]) / (2.0 * dt)
        turn_cant = max(-math.radians(4.8), min(math.radians(4.8), az_vel * 0.025))

        # Alive handheld breath tremor when stationary/crouched inside cage (F232..375)
        cage_w = smoothstep(228.0, 244.0, fr)
        breath_z = 0.010 * math.sin(t * 2.2) + 0.003 * math.sin(t * 5.1)
        breath_el = math.radians(0.55 * math.sin(t * 2.2 - 0.4))
        breath_az = math.radians(0.45 * math.sin(t * 1.5 + 0.7))
        breath_roll = math.radians(0.45 * math.sin(t * 1.8 + 1.5))

        # Hit-Creeper #2 Visor Slam Jolt (`F210..222`)!
        slam_env = math.exp(-((fr - 210.5) / 2.6) ** 2)
        slam_roll = math.radians(-9.5) * slam_env
        slam_el = math.radians(4.2) * slam_env
        slam_recoil_y = 0.075 * slam_env  # Knocked backward toward cage!

        # Grenade #1 Blast Shockwave Shudder (`F286..304`)!
        blast_env = math.exp(-((fr - 288.0) / 4.2) ** 2)
        blast_roll = math.radians(6.2) * blast_env * math.sin(fr * 19.0)
        blast_el = math.radians(3.8) * blast_env * math.cos(fr * 23.0)
        blast_z = 0.042 * blast_env * math.sin(fr * 27.0)

        p.y += step_sway * walk_w + slam_recoil_y
        p.z += step_dip * walk_w + breath_z * cage_w + blast_z

        el += math.radians(1.3 * math.sin(step_ph - 0.6)) * walk_w + breath_el * cage_w + slam_el + blast_el
        az += math.radians(0.9 * math.sin(step_ph * 0.5)) * walk_w + breath_az * cage_w
        roll_rad = (
            turn_cant
            + math.radians(1.6 * math.sin(step_ph * 0.5 + 0.2)) * walk_w
            + breath_roll * cage_w
            + slam_roll
            + blast_roll
        )

        e = look_dir_to_euler(az, el, roll_rad, prev_e)
        prev_e = e.copy()

        # Subtle tense focal creep on solidifying Brain at end (24.0 -> 26.2mm)
        lens = 24.0 + 2.2 * smoothstep(345.0, 375.0, fr)

        final_loc.append(p)
        final_rot.append(Vector((e.x, e.y, e.z)))
        final_lens.append(lens)

    write_cam_keys(c_a, 1,   final_loc[0:125],   final_rot[0:125],   final_lens[0:125])
    write_cam_keys(c_b, 126, final_loc[125:245], final_rot[125:245], final_lens[125:245])
    write_cam_keys(c_c, 246, final_loc[245:375], final_rot[245:375], final_lens[245:375])

    # =========================================================================
    # 4) FORCE-LOCK ALL 20 CREEPERS + BOTH HIT-CREEPERS ONTO `Active_ShotCamera_Follow`!
    #    (Explicitly SKIP `LaoChen_Hand_Undertaker` so Lao Chen's gun stays locked onto Creepers!)
    # =========================================================================
    locked = 0
    for obj in bpy.data.objects:
        if "Undertaker" in obj.name or "LaoChen" in obj.name:
            continue
        for con in obj.constraints:
            if con.type in ("TRACK_TO", "DAMPED_TRACK"):
                con.target = follow
                if con.type == "TRACK_TO":
                    con.track_axis = "TRACK_NEGATIVE_Y"
                    con.up_axis = "UP_Z"
                locked += 1
        if obj.type == 'ARMATURE' and obj.pose:
            for pb in obj.pose.bones:
                for con in pb.constraints:
                    if con.type in ("TRACK_TO", "DAMPED_TRACK"):
                        con.target = follow
                        locked += 1

    configure_clean_workspaces(sc)
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT02_BLEND, compress=True)
    print(f"[POLISHED SHOT 02 OPTION A + DAMPING] {SHOT02_BLEND} (re-locked {locked} Creeper eye-tracking constraints)")

    for fr, label in [
        (1,   "Start"),
        (65,  "GrabCrateGun"),
        (102, "ShootBackped"),
        (154, "GlanceBack1"),
        (178, "ShootBack2"),
        (194, "GlanceBack2"),
        (210, "VisorSlam"),
        (248, "ThrowOutGate"),
        (290, "BlastThruBar"),
        (372, "BrainSolid"),
    ]:
        sc.frame_set(fr)
        cam = sc.camera
        p = cam.location
        r = [round(math.degrees(a), 1) for a in cam.rotation_euler]
        print(f"  f={fr:3d} [{label:12s}] cam={cam.name:33s} loc=({p.x:+.2f},{p.y:+.2f},{p.z:+.2f}) rot={r} lens={cam.data.lens:.1f}")

    if do_qa:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = 960
        sc.render.resolution_y = 540
        sc.render.resolution_percentage = 100
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = 24
        qa_frames = [
            (270, "s02_v5_qa_01_f270_realhand_start.png"),
            (276, "s02_v5_qa_02_f276_realhand_mid.png"),
            (280, "s02_v5_qa_03_f280_realhand_shut.png"),
            (290, "s02_v5_qa_04_f290_crouch_blast_bars.png"),
        ]
        for fr, fn in qa_frames:
            sc.frame_set(fr)
            out_p = os.path.join(PREVIEW_DIR, fn)
            sc.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  [QA RENDERED] {out_p}")


if __name__ == "__main__":
    main()
