#!/usr/bin/env python3
"""
EP03 Shot 03 — Multi-Camera Timeline Marker Conversion + Cinema Spring-Damper Polish (100% Idempotent!)
Target: `episodes/terraria-archive-03-boc/shots/shot03_p2_split_radar.blend` (`F1..180`, 6.0s @ 30fps)

2 Independent Sub-Cut Cameras inside `00_Shot_Cameras`:
  1. `CAM_S03a_P2_SplitShock`    (F1..102)  — Exact S02 f=375 handoff -> horrified recoil watching P2 Split-Brain
                                              rip open & SLAM into the already-closed iron bars (`F86`)!
  2. `CAM_S03b_PullLever_Ascend` (F103..180)— Spring-damped swing to Lao Chen yanking red Ascent Lever (`F112..122`)
                                              -> heavy catapult launch jolt & ZERO-CLIPPING ascent looking out through bars!

Re-locks Phase 2 Heart-Eye `DAMPED_TRACK` cleanly onto `Active_ShotCamera_Follow`.
"""

import math
import os
import sys
import bpy
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT03_BLEND = os.path.join(EP_DIR, "shots", "shot03_p2_split_radar.blend")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")
N_FRAMES = 180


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


def spring_damper_1d(targets, dt=1.0 / 30.0, freq_hz=2.5, zeta=0.72, init_val=None):
    if not targets:
        return []
    w = 2.0 * math.pi * freq_hz
    x = targets[0] if init_val is None else init_val
    v = 0.0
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


def spring_damper_vec3(vecs, dt=1.0 / 30.0, freq_hz=2.2, zeta=0.78, init_vec=None):
    iv = vecs[0] if init_vec is None else init_vec
    xs = spring_damper_1d([p.x for p in vecs], dt, freq_hz, zeta, iv.x)
    ys = spring_damper_1d([p.y for p in vecs], dt, freq_hz, zeta, iv.y)
    zs = spring_damper_1d([p.z for p in vecs], dt, freq_hz, zeta, iv.z)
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

    # Remove any old 3rd radar camera if re-running over an older file
    old_c3 = bpy.data.objects.get("CAM_S03c_Radar_TargetLost")
    if old_c3 is not None:
        bpy.data.objects.remove(old_c3, do_unlink=True)

    cuts = [
        ("CAM_S03a_P2_SplitShock",    "S03a 裂脑震惊+撞铁门", 1,   102),
        ("CAM_S03b_PullLever_Ascend", "S03b 拉红闸急升",      103, N_FRAMES),
    ]

    cams = []
    for cname, mlabel, f0, f1 in cuts:
        co = bpy.data.objects.get(cname)
        if co is None:
            cd = bpy.data.cameras.new(cname)
            cd.lens = 26.0
            cd.sensor_width = 36.0
            cd.clip_start = 0.05
            cd.clip_end = 500.0
            co = bpy.data.objects.new(cname, cd)
            cam_col.objects.link(co)
        co.rotation_mode = 'XYZ'
        co.hide_render = False
        vis_keys = []
        if f0 > 1:
            vis_keys.append((1, True))
        vis_keys.append((f0, False))
        if f1 < N_FRAMES:
            vis_keys.append((f1 + 1, True))
        set_const_keys(co, "hide_viewport", vis_keys)
        cams.append((co, mlabel, f0, f1))

    for m in list(sc.timeline_markers):
        sc.timeline_markers.remove(m)
    for co, mlabel, f0, _ in cams:
        mk = sc.timeline_markers.new(mlabel, frame=f0)
        mk.camera = co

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
        if f1 < N_FRAMES:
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
    sc.frame_start = 1
    sc.frame_end = N_FRAMES
    return [c[0] for c in cams], follow


def configure_clean_workspaces():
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
    bpy.ops.wm.open_mainfile(filepath=SHOT03_BLEND)
    sc = bpy.context.scene
    (c_a, c_b), follow = ensure_multi_camera_setup(sc)

    dt = 1.0 / 30.0

    # Exact continuity from Shot 02 `F375`: `loc=(-7.96, 6.24, 1.36)` looking at `(-6.80, 2.55, 2.05)`!
    pov_path = [
        (1,   (-7.96, 6.24, 1.36)),  # Exact S02 f=375 handoff!
        (46,  (-7.96, 6.50, 1.38)),  # Stunned recoil — Heart-Eye framed CLEANLY inside gap between vertical bars!
        (86,  (-8.08, 6.76, 1.40)),  # Split-Brain SLAMS closed iron bars!
        (106, (-8.04, 5.64, 1.44)),  # Step slightly forward-left -> clear unobstructed side-angle onto bright red Ascent Lever!
        (122, (-8.02, 5.56, 1.42)),  # Unobstructed view: Lao Chen on LEFT, bright red Ascent Lever yanked DOWN center-right!
        (148, (-7.95, 6.38, 1.42)),  # Swinging gaze back out through iron bars as lintel & cavern plummet!
        (180, (-7.92, 6.45, 1.42)),  # Shooting upward inside wide crimson rock shaft -> seamless S04 handoff!
    ]
    aim_path = [
        (1,   (-6.80, 2.55, 2.05)),  # Exact S02 f=375 handoff!
        (46,  (-7.26, 2.75, 2.12)),  # Locked in pure shock on twin-lobe split, 10 bone ribs & amber Eye (between bars!)
        (86,  (-7.52, 4.42, 1.86)),  # Split-Brain slamming against closed steel bars!
        (108, (-6.76, 5.62, 1.42)),  # Swinging cleanly RIGHT onto Lao Chen's gloved hand & bright red Ascent Lever!
        (124, (-6.74, 5.58, 1.35)),  # Red Ascent Lever pulled DOWN (100% unobstructed!)
        (148, (-7.52, 3.60, 0.95)),  # Whipping gaze back out through bars watching furious Split-Brain plummet below!
        (180, (-7.52, 3.20, 0.45)),  # Looking down/out into vertical shaft as cage rockets into S04!
    ]

    spine_loc, spine_az, spine_el = [], [], []
    prev_az = None
    for fr in range(1, N_FRAMES + 1):
        p = eval_catmull_path(pov_path, fr)
        a = eval_catmull_path(aim_path, fr)
        d = a - p
        az = math.atan2(d.y, d.x)
        if prev_az is not None:
            while az - prev_az > math.pi:
                az -= math.tau
            while az - prev_az < -math.pi:
                az += math.tau
        prev_az = az
        el = math.atan2(d.z, math.hypot(d.x, d.y))
        spine_loc.append(p)
        spine_az.append(az)
        spine_el.append(el)

    damped_loc = spring_damper_vec3(spine_loc, dt=dt, freq_hz=2.2, zeta=0.78, init_vec=spine_loc[0])
    damped_az = spring_damper_1d(spine_az, dt=dt, freq_hz=2.65, zeta=0.70, init_val=spine_az[0])
    damped_el = spring_damper_1d(spine_el, dt=dt, freq_hz=2.65, zeta=0.70, init_val=spine_el[0])

    final_loc, final_rot, final_lens = [], [], []
    prev_e = None
    for i in range(N_FRAMES):
        fr = 1 + i
        t = fr * dt
        p = damped_loc[i].copy()
        az = damped_az[i]
        el = damped_el[i]

        # Subtle terrified breathing & tremor
        breath_z = 0.009 * math.sin(t * 2.3) + 0.003 * math.sin(t * 5.7)
        breath_el = math.radians(0.50 * math.sin(t * 2.3 - 0.5))
        breath_az = math.radians(0.45 * math.sin(t * 1.6 + 0.7))
        breath_roll = math.radians(0.45 * math.sin(t * 1.9 + 1.2))

        # Split-Brain SLAMMING closed steel bars (`F86`) shock shake!
        slam_env = math.exp(-((fr - 87.0) / 3.2) ** 2)
        slam_roll = math.radians(5.8) * slam_env * math.sin(fr * 19.0)
        slam_el = math.radians(3.4) * slam_env * math.cos(fr * 23.0)
        slam_z = 0.032 * slam_env * math.sin(fr * 27.0)

        # Catapult elevator launch vertical compression jolt (`F122`) + high-speed shaft cable rattle (`F122..180`)!
        launch_jolt = math.exp(-((fr - 124.0) / 4.8) ** 2)
        asc_w = smoothstep(121.0, 127.0, fr)
        asc_z = -0.062 * launch_jolt + 0.009 * math.sin(fr * 2.1) * asc_w
        asc_roll = (math.radians(3.4) * launch_jolt + math.radians(0.65) * asc_w) * math.sin(fr * 2.4)
        asc_el = (math.radians(2.6) * launch_jolt + math.radians(0.45) * asc_w) * math.cos(fr * 2.8)

        # Gentle turn head-cant
        az_vel = (damped_az[min(N_FRAMES - 1, i + 1)] - damped_az[max(0, i - 1)]) / (2.0 * dt)
        turn_cant = max(-math.radians(3.5), min(math.radians(3.5), az_vel * 0.020))

        p.z += breath_z + slam_z + asc_z
        el += breath_el + slam_el + asc_el
        az += breath_az
        roll_rad = breath_roll + turn_cant + slam_roll + asc_roll

        e = look_dir_to_euler(az, el, roll_rad, prev_e)
        prev_e = e.copy()

        # Subtle horror focal creep during split (26 -> 28.5mm), widening back to 24mm on catapult ascent!
        lens = 26.0 + 2.5 * smoothstep(18.0, 62.0, fr) * (1.0 - smoothstep(100.0, 128.0, fr)) - 2.0 * smoothstep(122.0, 152.0, fr)
        final_loc.append(p)
        final_rot.append(Vector((e.x, e.y, e.z)))
        final_lens.append(lens)

    write_cam_keys(c_a, 1,   final_loc[0:102], final_rot[0:102], final_lens[0:102])
    write_cam_keys(c_b, 103, final_loc[102:],  final_rot[102:],  final_lens[102:])

    # Re-lock Phase 2 Heart-Eye `DAMPED_TRACK` onto `Active_ShotCamera_Follow`!
    p2_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    locked = 0
    if p2_rig and p2_rig.pose:
        pb_eye = p2_rig.pose.bones.get("Heart_Eye")
        if pb_eye:
            for con in pb_eye.constraints:
                if con.type in ("DAMPED_TRACK", "TRACK_TO"):
                    con.target = follow
                    locked += 1

    configure_clean_workspaces()
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT03_BLEND, compress=True)
    print(f"[POLISHED SHOT 03 (1..{N_FRAMES}) + DAMPING] {SHOT03_BLEND} (re-locked {locked} Heart-Eye track)")

    if do_qa:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = 960
        sc.render.resolution_y = 540
        sc.render.resolution_percentage = 100
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = 24
        qa_frames = [
            (114, "s03_v4_qa_01_f114_lever_up.png"),
            (120, "s03_v4_qa_02_f120_lever_pulled.png"),
            (148, "s03_v4_qa_03_f148_ceiling_collar.png"),
            (168, "s03_v4_qa_04_f168_shaft_ascend.png"),
        ]
        for fr, fn in qa_frames:
            sc.frame_set(fr)
            out_p = os.path.join(PREVIEW_DIR, fn)
            sc.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  [QA RENDERED] {out_p}")


if __name__ == "__main__":
    main()
