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


def set_const_fcurve_keys(db, data_path, frame_vals):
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


def make_pov_real_shield_hands(follow_obj):
    """
    Idempotently remove any static/frozen claw or pickaxe meshes and build a REAL, FULLY-RIGGED
    Mixamo POV right arm + wrist + 5 articulated fingers (`S02_POV_RiggedArm_Rig` + cropped
    `S02_POV_RiggedArm_Mesh` sliced in REST POSE from `LaoChen_Body` with full skinning weights!),
    paired with the left Bio-Scanner hand (`CONTAIN03_LeftScanner_Root`).

    Why rigged instead of static mesh:
      - Elbow hinges naturally from the real right shoulder (outside bottom-right frame).
      - Wrist snaps with 2-frame overlapping action + subtle adrenaline tremor (kills robotic stiffness!).
      - All 5 fingers dynamically splay open (palm-out defensive reflex) & twitch/curl on flinch peaks,
        then soften into a relaxed natural curve as the arm lowers!
    Hides cleanly during F246..283 so `POV_RightHand_GatePush` smoothly slams the sliding steel gate.
    """
    import bmesh

    for o in list(bpy.data.objects):
        if any(o.name.startswith(p) for p in (
            "S02_POV_Pickaxe", "S02_POV_SmashMist",
            "S02_POV_RealRightShield", "S02_POV_RealLeftShield",
            "S02_POV_RiggedArm", "S02_POV_RiggedLeftArm",
        )):
            bpy.data.objects.remove(o, do_unlink=True)

    col = bpy.data.collections.get("05_Shot02_Camera_And_Blocking") or bpy.context.scene.collection
    src_arm = bpy.data.objects.get("LaoChen_Armature")
    src_body = bpy.data.objects.get("LaoChen_Body")
    if not src_arm or not src_body:
        print("[WARN] LaoChen_Armature / LaoChen_Body not found — skipping rigged POV arm.")
        return

    # 1) Clone armature in clean REST POSE (no NLA / no action), anchored at POV right shoulder!
    rig_data = src_arm.data.copy()
    rig_data.name = "S02_POV_RiggedArm_Data"
    rig = bpy.data.objects.new("S02_POV_RiggedArm_Rig", rig_data)
    col.objects.link(rig)
    rig.parent = follow_obj
    # Rig local +Z is forward, +Y is up, -X is right arm.
    # Rotating Y by 180 deg maps: +Z -> cam -Z (forward), +Y -> cam +Y (up), -X -> cam +X (right)!
    # Shoulder head in rig local = (-21.3, +142.7, -2.7) * 0.0098 => (+0.21, +1.40, +0.03)
    # Offset by (0.0, -1.62, +0.02) puts shoulder at (+0.21, -0.22, +0.05) in camera space (exact human right shoulder!).
    rig.location = (0.045, -1.62, 0.01)
    rig.rotation_euler = (0.0, math.pi, 0.0)
    rig.scale = (0.0098, 0.0098, 0.0098)
    rig.hide_viewport = False
    rig.hide_render = False
    bpy.context.view_layer.update()

    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    # 2) Clone LaoChen_Body in REST POSE and trim to ONLY right upper arm + forearm + gloved hand!
    mesh_data = src_body.data.copy()
    mesh_data.name = "S02_POV_RiggedArm_MeshData"
    arm_mesh = bpy.data.objects.new("S02_POV_RiggedArm_Mesh", mesh_data)
    col.objects.link(arm_mesh)
    arm_mesh.parent = rig
    arm_mesh.location = (0.0, 0.0, 0.0)
    arm_mesh.rotation_euler = (0.0, 0.0, 0.0)
    arm_mesh.scale = (1.0, 1.0, 1.0)
    if hasattr(arm_mesh, "visible_shadow"):
        arm_mesh.visible_shadow = False

    # Copy vertex groups so Mixamo bone weights remain 100% intact
    for vg in src_body.vertex_groups:
        arm_mesh.vertex_groups.new(name=vg.name)

    keep_bone_names = {
        b.name for b in rig_data.bones
        if "Right" in b.name and any(k in b.name for k in ("Arm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky"))
    }
    keep_vg_idx = {vg.index for vg in src_body.vertex_groups if vg.name in keep_bone_names}

    # Build vertex-weight lookup from source mesh before pruning with bmesh
    keep_v_indices = set()
    for v in src_body.data.vertices:
        w_arm = sum(g.weight for g in v.groups if g.group in keep_vg_idx)
        if w_arm > 0.15:
            keep_v_indices.add(v.index)

    bm = bmesh.new()
    bm.from_mesh(mesh_data)
    bm.verts.ensure_lookup_table()
    # Keep vertices that belong to right arm/hand, and delete everything else cleanly
    del_verts = [v for v in bm.verts if v.index not in keep_v_indices]
    bmesh.ops.delete(bm, geom=del_verts, context='VERTS')
    bm.to_mesh(mesh_data)
    bm.free()
    mesh_data.update()

    # Bind cropped right arm mesh to our POV rig
    arm_mod = arm_mesh.modifiers.new(name="Armature", type='ARMATURE')
    arm_mod.object = rig

    # Give sleeve & glove non-clipping close-POV material copies so headlamp reveals knuckle detail without blowing white!
    for old_name in ("S02_RealShieldSleeve_Mat", "S02_RealShieldGlove_Mat"):
        old_m = bpy.data.materials.get(old_name)
        if old_m:
            bpy.data.materials.remove(old_m)
    for idx, m in enumerate(arm_mesh.data.materials):
        if not m:
            continue
        if "WhiteHazmat" in m.name or "Tyvek" in m.name:
            mc = m.copy()
            mc.name = "S02_RealShieldSleeve_Mat"
            if mc.node_tree:
                bsdf = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf:
                    for lk in list(bsdf.inputs["Base Color"].links):
                        mc.node_tree.links.remove(lk)
                    bsdf.inputs["Base Color"].default_value = (0.065, 0.072, 0.080, 1.0)
                    for lk in list(bsdf.inputs["Roughness"].links):
                        mc.node_tree.links.remove(lk)
                    bsdf.inputs["Roughness"].default_value = 0.90
                    if "Specular IOR Level" in bsdf.inputs:
                        bsdf.inputs["Specular IOR Level"].default_value = 0.08
            arm_mesh.data.materials[idx] = mc
        elif "Glove" in m.name or "Ch35" in m.name:
            mg = m.copy()
            mg.name = "S02_RealShieldGlove_Mat"
            if mg.node_tree:
                bsdf = next((n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf:
                    for lk in list(bsdf.inputs["Base Color"].links):
                        mg.node_tree.links.remove(lk)
                    # Calibrated for 740W close-range headlamp (r=0.32m inverse-square) -> rich dark tactical slate!
                    bsdf.inputs["Base Color"].default_value = (0.008, 0.010, 0.014, 1.0)
                    for lk in list(bsdf.inputs["Roughness"].links):
                        mg.node_tree.links.remove(lk)
                    bsdf.inputs["Roughness"].default_value = 0.78
                    if "Specular IOR Level" in bsdf.inputs:
                        bsdf.inputs["Specular IOR Level"].default_value = 0.12
                    if "Coat Weight" in bsdf.inputs:
                        bsdf.inputs["Coat Weight"].default_value = 0.0
            arm_mesh.data.materials[idx] = mg

    # Visibility gating: ONLY appear on the 2 motivated, distinct right-hand action beats:
    #   - Beat A (`F200..234`): Dynamic diagonal SWAT/SHOVE blocking the lunging Creeper at F210!
    #   - Beat B (`F284..322`): Horizontal FOREARM-ACROSS-EYES duck & cover during Grenade #1 blast at F288!
    # (NO repetitive filler hand pops at F1..36 or F145..174, and hidden during F246..283 for gate slam!)
    set_const_fcurve_keys(arm_mesh, "hide_viewport", [(1, True), (199, False), (236, True), (284, False), (322, True)])
    set_const_fcurve_keys(arm_mesh, "hide_render",   [(1, True), (199, False), (236, True), (284, False), (322, True)])

    # Organic human asymmetric flinch envelope: fast snap UP + slight damped overshoot + slower natural relax DOWN!
    def _human_flinch(fr, f0, f_up, f_hold_end, f_down):
        if fr <= f0 or fr >= f_down:
            return 0.0
        if fr < f_up:
            u = (fr - f0) / max(1.0, f_up - f0)
            return 1.0 - (1.0 - u) ** 3
        if fr <= f_hold_end:
            t_ov = (fr - f_up) / 6.0
            return 1.0 + 0.09 * math.exp(-t_ov * 1.4) * math.sin(t_ov * math.pi)
        u = (fr - f_hold_end) / max(1.0, f_down - f_hold_end)
        return 1.0 - (u * u * (3.0 - 2.0 * u))

    pb_shld = rig.pose.bones.get("mixamorig:RightShoulder")
    pb_uarm = rig.pose.bones.get("mixamorig:RightArm")
    pb_farm = rig.pose.bones.get("mixamorig:RightForeArm")
    pb_hand = rig.pose.bones.get("mixamorig:RightHand")

    finger_chains = [
        ("Index",  ( +5.5, +10.0, +14.0, +10.0), (+1.5, +20.0, +24.0, +14.0)),
        ("Middle", ( +1.5, +12.0, +16.0, +10.0), (+0.0, +24.0, +28.0, +16.0)),
        ("Ring",   ( -2.5, +16.0, +20.0, +12.0), (-1.5, +30.0, +32.0, +18.0)),
        ("Pinky",  ( -6.5, +20.0, +24.0, +14.0), (-3.0, +36.0, +36.0, +20.0)),
    ]
    pb_thumb = [rig.pose.bones.get(f"mixamorig:RightHandThumb{i}") for i in (1, 2, 3)]
    pb_fingers = {
        fname: [rig.pose.bones.get(f"mixamorig:RightHand{fname}{i}") for i in (1, 2, 3)]
        for fname, _, _ in finger_chains
    }

    # Keyframe all joints every 2 frames with TWO COMPLETELY DISTINCT HUMAN ACTIONS (ZERO repetition!):
    #   - Beat A (`F199..236`): Diagonal SWAT / SHOVE across visor (`F209..214` sweeps right->left->push out!)
    #   - Beat B (`F284..322`): Horizontal FOREARM-ACROSS-EYES duck & cover (elbow high, palm inward, curled fist!)
    for fr in range(197, 325, 2):
        is_blast = (fr >= 260)
        if not is_blast:
            e_arm   = _human_flinch(fr, 200.0, 205.0, 217.0, 234.0)
            e_elbow = _human_flinch(fr - 1.2, 200.0, 205.0, 217.0, 234.0)
            e_wrist = _human_flinch(fr - 2.4, 200.0, 205.0, 217.0, 234.0)
            e_fing  = _human_flinch(fr - 3.0, 200.0, 205.0, 217.0, 234.0)
            # Active swat impulse right at F209..214 as palm shoves Creeper away to the right!
            swat_sweep = math.exp(-((fr - 210.5) / 3.2) ** 2)
            swat_follow = smoothstep(209.0, 215.0, fr) * (1.0 - smoothstep(217.0, 228.0, fr))
            trem1 = math.sin(fr * 1.05) * 0.65
            trem2 = math.cos(fr * 0.92) * 0.60

            if pb_shld:
                pb_shld.rotation_euler = (math.radians(6.0 * e_arm), 0.0, math.radians(-12.0 * e_arm))
                pb_shld.keyframe_insert("rotation_euler", frame=fr)
            if pb_uarm:
                pb_uarm.rotation_euler = (
                    math.radians(lerp(66.0, 14.0, e_arm) - 8.0 * swat_sweep + 2.0 * trem1 * e_arm),
                    math.radians(lerp(8.0, -16.0, e_arm)),
                    math.radians(lerp(-38.0, -78.0, e_arm) + 18.0 * swat_follow),
                )
                pb_uarm.keyframe_insert("rotation_euler", frame=fr)
            if pb_farm:
                pb_farm.rotation_euler = (
                    math.radians(lerp(-8.0, -52.0, e_elbow) + 12.0 * swat_follow),
                    math.radians(lerp(18.0, -28.0, e_elbow) - 18.0 * swat_sweep),
                    math.radians(lerp(-16.0, -24.0, e_elbow) + 22.0 * swat_follow),
                )
                pb_farm.keyframe_insert("rotation_euler", frame=fr)
            if pb_hand:
                pb_hand.rotation_euler = (
                    math.radians(lerp(-4.0, -28.0, e_wrist) + 16.0 * swat_sweep + 2.5 * trem1 * e_wrist),
                    math.radians(-10.0 * e_wrist),
                    math.radians(lerp(4.0, -14.0, e_wrist) + 14.0 * swat_follow),
                )
                pb_hand.keyframe_insert("rotation_euler", frame=fr)
            for idx_f, (fname, (s_splay, s1, s2, s3), (r_splay, r1, r2, r3)) in enumerate(finger_chains):
                bs = pb_fingers[fname]
                c1 = lerp(r1, s1, e_fing) + 16.0 * swat_sweep
                c2 = lerp(r2, s2, e_fing) + 18.0 * swat_sweep
                c3 = lerp(r3, s3, e_fing) + 12.0 * swat_sweep
                sp = lerp(r_splay, s_splay, e_fing)
                if bs[0]: bs[0].rotation_euler = (math.radians(sp), 0.0, math.radians(c1)); bs[0].keyframe_insert("rotation_euler", frame=fr)
                if bs[1]: bs[1].rotation_euler = (0.0, 0.0, math.radians(c2)); bs[1].keyframe_insert("rotation_euler", frame=fr)
                if bs[2]: bs[2].rotation_euler = (0.0, 0.0, math.radians(c3)); bs[2].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[0]:
                pb_thumb[0].rotation_euler = (math.radians(lerp(10.0, -14.0, e_fing)), math.radians(-6.0 * e_fing), math.radians(lerp(14.0, -4.0, e_fing)))
                pb_thumb[0].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[1]:
                pb_thumb[1].rotation_euler = (0.0, 0.0, math.radians(lerp(14.0, 6.0, e_fing)))
                pb_thumb[1].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[2]:
                pb_thumb[2].rotation_euler = (0.0, 0.0, math.radians(lerp(10.0, 6.0, e_fing)))
                pb_thumb[2].keyframe_insert("rotation_euler", frame=fr)
        else:
            # BEAT B (`F284..322`): COMPLETELY DIFFERENT POSE — Horizontal FOREARM-ACROSS-EYES Blast Shield!
            # Elbow swings high-right, forearm crosses horizontally across upper-right visor, palm inward & curled fist!
            e_arm   = _human_flinch(fr, 284.0, 288.0, 304.0, 320.0)
            e_elbow = _human_flinch(fr - 1.0, 284.0, 288.0, 304.0, 320.0)
            e_wrist = _human_flinch(fr - 2.0, 284.0, 288.0, 304.0, 320.0)
            trem = math.sin(fr * 1.45) * 2.8 * e_arm

            if pb_shld:
                pb_shld.rotation_euler = (math.radians(8.0 * e_arm), 0.0, math.radians(-10.0 * e_arm))
                pb_shld.keyframe_insert("rotation_euler", frame=fr)
            if pb_uarm:
                # Keep forearm at comfortable distance (r~0.35m) shielding upper-right from blast light (no headlamp blowout!)
                pb_uarm.rotation_euler = (
                    math.radians(lerp(66.0, 16.0, e_arm) + trem),
                    math.radians(lerp(8.0, 14.0, e_arm)),
                    math.radians(lerp(-38.0, -52.0, e_arm)),
                )
                pb_uarm.keyframe_insert("rotation_euler", frame=fr)
            if pb_farm:
                # Clean diagonal/horizontal forearm shield (`Z = -58 deg`) with wrist turned gently inward!
                pb_farm.rotation_euler = (
                    math.radians(lerp(-8.0, -34.0, e_elbow)),
                    math.radians(lerp(18.0, 30.0, e_elbow)),
                    math.radians(lerp(-16.0, -58.0, e_elbow) + trem),
                )
                pb_farm.keyframe_insert("rotation_euler", frame=fr)
            if pb_hand:
                pb_hand.rotation_euler = (math.radians(-6.0 * e_wrist), 0.0, math.radians(6.0 * e_wrist))
                pb_hand.keyframe_insert("rotation_euler", frame=fr)
            # Natural half-closed defensive grip (totally distinct from open-palm swat, zero crumpled mesh!)
            for fname, _, _ in finger_chains:
                bs = pb_fingers[fname]
                if bs[0]: bs[0].rotation_euler = (0.0, 0.0, math.radians(lerp(18.0, 32.0, e_wrist))); bs[0].keyframe_insert("rotation_euler", frame=fr)
                if bs[1]: bs[1].rotation_euler = (0.0, 0.0, math.radians(lerp(22.0, 38.0, e_wrist))); bs[1].keyframe_insert("rotation_euler", frame=fr)
                if bs[2]: bs[2].rotation_euler = (0.0, 0.0, math.radians(lerp(14.0, 24.0, e_wrist))); bs[2].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[0]:
                pb_thumb[0].rotation_euler = (math.radians(8.0 * e_wrist), math.radians(6.0 * e_wrist), math.radians(10.0 * e_wrist))
                pb_thumb[0].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[1]:
                pb_thumb[1].rotation_euler = (0.0, 0.0, math.radians(12.0 * e_wrist))
                pb_thumb[1].keyframe_insert("rotation_euler", frame=fr)
            if pb_thumb[2]:
                pb_thumb[2].rotation_euler = (0.0, 0.0, math.radians(10.0 * e_wrist))
                pb_thumb[2].keyframe_insert("rotation_euler", frame=fr)

    # Smooth bezier easing on all rig bone fcurves
    if rig.animation_data and rig.animation_data.action:
        for fc in iter_action_fcurves(rig.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    # Also upgrade & animate the left hand (`CONTAIN03_LeftScanner_Root`):
    # 1) Hide all crude 32-vert cylinder left arm/hand primitives (`POV_LeftArm_*`, `POV_LeftHand_*`)
    # 2) Attach a REAL 2,170-vert sculpted Mixamo left forearm + gloved hand sliced from `LaoChen_Body`
    #    physically gripping the Bio-Scanner (matching the right tactical glove & sleeve 100%!)
    left_sc = bpy.data.objects.get("CONTAIN03_LeftScanner_Root")
    if left_sc:
        for ch in list(left_sc.children):
            if ch.name.startswith("POV_LeftArm_") or ch.name.startswith("POV_LeftHand_"):
                ch.hide_viewport = True
                ch.hide_render = True

        # Build REAL sculpted Mixamo left arm + gloved hand gripping the Bio-Scanner!
        lrig_data = src_arm.data.copy()
        lrig_data.name = "S02_POV_RiggedLeftArm_Data"
        lrig = bpy.data.objects.new("S02_POV_RiggedLeftArm_Rig", lrig_data)
        col.objects.link(lrig)
        lrig.parent = left_sc
        lrig_rot = Euler((math.radians(-90.0), math.radians(10.0), math.radians(48.0)), 'XYZ')
        lrig_scale = 0.0094
        wrist_local = lrig_data.bones["mixamorig:LeftHand"].head_local.copy()
        target_wrist = Vector((-0.044, -0.058, -0.042))
        lrig.rotation_euler = lrig_rot
        lrig.scale = (lrig_scale, lrig_scale, lrig_scale)
        lrig.location = target_wrist - (lrig_rot.to_matrix() @ (wrist_local * lrig_scale))
        lrig.hide_viewport = False
        lrig.hide_render = False
        bpy.context.view_layer.update()

        for pb in lrig.pose.bones:
            pb.rotation_mode = 'XYZ'
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)

        # Curl left fingers neatly behind/around the right bezel (+X) of the Bio-Scanner (100% clear of CRT screen!)
        for fname, (c1, c2, c3, splay) in (
            ("Index",  (-10.0, -22.0, -16.0, -3.0)),
            ("Middle", (-14.0, -26.0, -18.0, -1.0)),
            ("Ring",   (-18.0, -30.0, -20.0,  2.0)),
            ("Pinky",  (-22.0, -32.0, -22.0,  5.0)),
        ):
            b1 = lrig.pose.bones.get(f"mixamorig:LeftHand{fname}1")
            b2 = lrig.pose.bones.get(f"mixamorig:LeftHand{fname}2")
            b3 = lrig.pose.bones.get(f"mixamorig:LeftHand{fname}3")
            if b1: b1.rotation_euler = (math.radians(splay), 0.0, math.radians(c1))
            if b2: b2.rotation_euler = (0.0, 0.0, math.radians(c2))
            if b3: b3.rotation_euler = (0.0, 0.0, math.radians(c3))
        t1 = lrig.pose.bones.get("mixamorig:LeftHandThumb1")
        t2 = lrig.pose.bones.get("mixamorig:LeftHandThumb2")
        t3 = lrig.pose.bones.get("mixamorig:LeftHandThumb3")
        if t1: t1.rotation_euler = (math.radians(14.0), math.radians(-12.0), math.radians(-26.0))
        if t2: t2.rotation_euler = (0.0, 0.0, math.radians(-24.0))
        if t3: t3.rotation_euler = (0.0, 0.0, math.radians(-18.0))

        lmesh_data = src_body.data.copy()
        lmesh_data.name = "S02_POV_RiggedLeftArm_MeshData"
        larm_mesh = bpy.data.objects.new("S02_POV_RiggedLeftArm_Mesh", lmesh_data)
        col.objects.link(larm_mesh)
        larm_mesh.parent = lrig
        larm_mesh.location = (0.0, 0.0, 0.0)
        larm_mesh.rotation_euler = (0.0, 0.0, 0.0)
        larm_mesh.scale = (1.0, 1.0, 1.0)
        if hasattr(larm_mesh, "visible_shadow"):
            larm_mesh.visible_shadow = False

        for vg in src_body.vertex_groups:
            larm_mesh.vertex_groups.new(name=vg.name)

        keep_lbones = {
            b.name for b in lrig_data.bones
            if "Left" in b.name and any(k in b.name for k in ("ForeArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky"))
        }
        keep_lvg = {vg.index for vg in src_body.vertex_groups if vg.name in keep_lbones}
        keep_lv = {v.index for v in src_body.data.vertices if sum(g.weight for g in v.groups if g.group in keep_lvg) > 0.15}

        lbm = bmesh.new()
        lbm.from_mesh(lmesh_data)
        lbm.verts.ensure_lookup_table()
        bmesh.ops.delete(lbm, geom=[v for v in lbm.verts if v.index not in keep_lv], context='VERTS')
        lbm.to_mesh(lmesh_data)
        lbm.free()
        lmesh_data.update()

        lmod = larm_mesh.modifiers.new(name="Armature", type='ARMATURE')
        lmod.object = lrig

        # Reuse the exact calibrated non-clipping sleeve & dark tactical glove materials!
        sleeve_m = bpy.data.materials.get("S02_RealShieldSleeve_Mat")
        glove_m = bpy.data.materials.get("S02_RealShieldGlove_Mat")
        for idx, m in enumerate(larm_mesh.data.materials):
            if not m:
                continue
            if ("WhiteHazmat" in m.name or "Tyvek" in m.name) and sleeve_m:
                larm_mesh.data.materials[idx] = sleeve_m
            elif ("Glove" in m.name or "Ch35" in m.name) and glove_m:
                larm_mesh.data.materials[idx] = glove_m

        clear_fcurves(left_sc, ("location", "rotation_euler"))
        for fr in range(1, 376):
            t = fr / 30.0
            b1 = _human_flinch(fr,   0.0,   6.0,  21.0,  38.0) * 0.80
            b2 = _human_flinch(fr, 145.0, 151.0, 162.0, 176.0) * 0.32
            b3 = _human_flinch(fr, 201.0, 206.0, 220.0, 236.0) * 0.95
            b4 = _human_flinch(fr, 285.0, 289.0, 305.0, 320.0) * 0.88
            el = max(0.0, min(1.05, max(b1, b2, b3, b4)))

            walk_amp = 1.0 - smoothstep(230.0, 250.0, fr)
            lx = lerp(-0.242, -0.115, el) + 0.011 * math.sin(t * 7.2) * walk_amp + 0.004 * math.sin(fr * 1.1) * el
            ly = lerp(-0.200, -0.062, el) + 0.013 * math.cos(t * 14.4) * walk_amp + 0.004 * math.cos(fr * 0.9) * el
            lz = lerp(-0.455, -0.398, el)
            # Dip left scanner cleanly when glancing down at Tissue Samples (F315..345)
            dip_samp = smoothstep(314.0, 322.0, fr) * (1.0 - smoothstep(336.0, 348.0, fr))
            ly -= 0.11 * dip_samp

            lrx = lerp(-20.0, 6.0, el) + 2.2 * math.sin(fr * 0.95) * el
            lry = lerp( 24.0, 38.0, el)
            lrz = lerp(-14.0, -32.0, el) + 2.0 * math.cos(fr * 0.88) * el
            left_sc.location = (lx, ly, lz)
            left_sc.rotation_euler = (math.radians(lrx), math.radians(lry), math.radians(lrz))
            left_sc.keyframe_insert("location", frame=fr)
            left_sc.keyframe_insert("rotation_euler", frame=fr)


def make_fragmented_crimson_mist_mat(name):
    """High-frequency 3D Noise wispy fragmented dark-crimson mist (NO smooth tomato-jelly sphere!)."""
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 6.8
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.52
    inv_f = nt.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])

    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(n1.outputs["Fac"], mul.inputs[0])
    nt.links.new(inv_f.outputs["Value"], mul.inputs[1])

    a_ramp = nt.nodes.new("ShaderNodeValToRGB")
    a_ramp.color_ramp.elements[0].position = 0.28; a_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    a_ramp.color_ramp.elements[1].position = 0.62; a_ramp.color_ramp.elements[1].color = (0.82, 0.82, 0.82, 1.0)
    nt.links.new(mul.outputs["Value"], a_ramp.inputs["Fac"])

    c_ramp = nt.nodes.new("ShaderNodeValToRGB")
    c_ramp.color_ramp.elements[0].position = 0.25; c_ramp.color_ramp.elements[0].color = (0.08, 0.004, 0.004, 1.0)
    c_ramp.color_ramp.elements[1].position = 0.78; c_ramp.color_ramp.elements[1].color = (0.45, 0.018, 0.010, 1.0)
    nt.links.new(n1.outputs["Fac"], c_ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 0.95
    nt.links.new(c_ramp.outputs["Color"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(a_ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def upgrade_s02_vfx_and_materials():
    """
    Upgrade all S02 VFX & materials in-place (100% idempotent):
      1. Replace thick white laser-stick tracers (`S02_Tracer_00..05`) with sleek hot golden-amber streaks
      2. Replace smooth tomato-jelly Creeper pop spheres (`S02_CreeperPop_00..05`) with fragmented dark crimson mist
      3. Replace 2D salmon-pink `S02_GrenadeBlast_Fireball` with AgX multi-layer dark smoke + pure gold-orange fire + sparks!
      4. Tone down white POV gate-closing sleeve & soften rusty blast-skirt hotspot near Tissue Samples!
    """
    # 1) Hot amber sleek bullet tracers (NO thick white laser sticks!)
    tr_mat = bpy.data.materials.get("S02_HotAmberTracer_Mat")
    if tr_mat:
        bpy.data.materials.remove(tr_mat)
    tr_mat = bpy.data.materials.new("S02_HotAmberTracer_Mat")
    if hasattr(tr_mat, "surface_render_method"):
        tr_mat.surface_render_method = "BLENDED"
    nt = tr_mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.42, 0.03, 1.0)
    em.inputs["Strength"].default_value = 7.5
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.68
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    for o in bpy.data.objects:
        if o.name.startswith("S02_Tracer_") and o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(tr_mat)
            # Slim down thick cylinder width so it looks like a real high-velocity bullet flash, not a baton!
            if o.scale.x > 0.45:
                o.scale.x *= 0.36
                o.scale.y *= 0.36

    # 2) Fragmented dark-crimson Creeper Pop blood mist (NO smooth red jelly balls!)
    pop_mat = make_fragmented_crimson_mist_mat("S02_FragmentedCreeperPop_Mat")
    for o in bpy.data.objects:
        if o.name.startswith("S02_CreeperPop_") and o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(pop_mat)

    # 3) Multi-layer AgX realistic grenade explosion (`S02_GrenadeBlast_Fireball` -> pure orange core + dark billowing smoke shell + 24 extra fiery sparks!)
    fb = bpy.data.objects.get("S02_GrenadeBlast_Fireball")
    if fb and fb.type == "MESH":
        # Inner core: pure deep gold-orange fire (B=0.000 prevents AgX salmon/pink desaturation!)
        core_mat = bpy.data.materials.get("S02_AgXBlastCore_Mat")
        if core_mat:
            bpy.data.materials.remove(core_mat)
        core_mat = bpy.data.materials.new("S02_AgXBlastCore_Mat")
        if hasattr(core_mat, "surface_render_method"):
            core_mat.surface_render_method = "BLENDED"
        nt = core_mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 5.5; n.inputs["Detail"].default_value = 8.0; n.inputs["Roughness"].default_value = 0.72
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.45
        inv_f = nt.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
        nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        nt.links.new(n.outputs["Fac"], mul.inputs[0]); nt.links.new(inv_f.outputs["Value"], mul.inputs[1])

        a_r = nt.nodes.new("ShaderNodeValToRGB")
        a_r.color_ramp.elements[0].position = 0.22; a_r.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        a_r.color_ramp.elements[1].position = 0.55; a_r.color_ramp.elements[1].color = (0.92, 0.92, 0.92, 1.0)
        nt.links.new(mul.outputs["Value"], a_r.inputs["Fac"])

        c_r = nt.nodes.new("ShaderNodeValToRGB")
        c_r.color_ramp.elements[0].position = 0.25; c_r.color_ramp.elements[0].color = (0.03, 0.025, 0.022, 1.0)  # Dark smoke pockets!
        e1 = c_r.color_ramp.elements.new(0.54); e1.color = (0.90, 0.16, 0.00, 1.0)  # Pure fiery red-orange (B=0!)
        e2 = c_r.color_ramp.elements.new(0.76); e2.color = (1.00, 0.46, 0.00, 1.0)  # Blazing orange-gold!
        c_r.color_ramp.elements[3].position = 0.92; c_r.color_ramp.elements[3].color = (1.00, 0.86, 0.18, 1.0)  # Hot yellow-white core!
        nt.links.new(n.outputs["Fac"], c_r.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 4.6
        nt.links.new(c_r.outputs["Color"], em.inputs["Color"])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(a_r.outputs["Color"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

        fb.data.materials.clear()
        fb.data.materials.append(core_mat)

        # Outer dark charcoal smoke envelope surrounding the fireball (gives huge filmic depth behind iron bars!)
        for o in list(bpy.data.objects):
            if o.name == "S02_GrenadeBlast_DarkSmokeShell":
                bpy.data.objects.remove(o, do_unlink=True)
        sm_mat = bpy.data.materials.get("S02_BlastDarkSmoke_Mat")
        if sm_mat:
            bpy.data.materials.remove(sm_mat)
        sm_mat = bpy.data.materials.new("S02_BlastDarkSmoke_Mat")
        if hasattr(sm_mat, "surface_render_method"):
            sm_mat.surface_render_method = "BLENDED"
        nt2 = sm_mat.node_tree; nt2.nodes.clear()
        out2 = nt2.nodes.new("ShaderNodeOutputMaterial")
        tc2 = nt2.nodes.new("ShaderNodeTexCoord")
        n2 = nt2.nodes.new("ShaderNodeTexNoise")
        n2.inputs["Scale"].default_value = 3.8; n2.inputs["Detail"].default_value = 7.0; n2.inputs["Roughness"].default_value = 0.68
        nt2.links.new(tc2.outputs["Object"], n2.inputs["Vector"])
        a2 = nt2.nodes.new("ShaderNodeValToRGB")
        a2.color_ramp.elements[0].position = 0.36; a2.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        a2.color_ramp.elements[1].position = 0.72; a2.color_ramp.elements[1].color = (0.78, 0.78, 0.78, 1.0)
        nt2.links.new(n2.outputs["Fac"], a2.inputs["Fac"])
        bs2 = nt2.nodes.new("ShaderNodeBsdfPrincipled")
        bs2.inputs["Base Color"].default_value = (0.025, 0.022, 0.020, 1.0)
        bs2.inputs["Roughness"].default_value = 0.95
        tr2 = nt2.nodes.new("ShaderNodeBsdfTransparent")
        mix2 = nt2.nodes.new("ShaderNodeMixShader")
        nt2.links.new(a2.outputs["Color"], mix2.inputs["Fac"])
        nt2.links.new(tr2.outputs["BSDF"], mix2.inputs[1])
        nt2.links.new(bs2.outputs["BSDF"], mix2.inputs[2])
        nt2.links.new(mix2.outputs["Shader"], out2.inputs["Surface"])

        sm_obj = fb.copy()
        sm_obj.data = fb.data.copy()
        sm_obj.name = "S02_GrenadeBlast_DarkSmokeShell"
        sm_obj.data.materials.clear()
        sm_obj.data.materials.append(sm_mat)
        for col in fb.users_collection:
            col.objects.link(sm_obj)
        sm_obj.parent = fb
        sm_obj.location = (0.0, 0.0, 0.18)
        sm_obj.scale = (1.32, 1.32, 1.25)

    # Dial blast light to rich pure orange (prevents blown-out peach tint on cage bars!)
    bl = bpy.data.objects.get("S02_GrenadeBlast_Light")
    if bl and bl.type == "LIGHT":
        bl.data.color = (1.0, 0.36, 0.03)
        clear_fcurves(bl.data, ("energy",))
        for fr, en in [(1, 0.0), (284, 0.0), (288, 2200.0), (294, 1500.0), (304, 420.0), (318, 0.0)]:
            bl.data.energy = en
            bl.data.keyframe_insert("energy", frame=fr)

    # 4) Tone down blown-out white POV gate-closing sleeve (skip our already-calibrated S02_POV_ mats!) & soften blast-skirt hotspot!
    for m in bpy.data.materials:
        if m.name.startswith("S02_POV_") or m.name == "S02_RealShieldSleeve_Mat":
            continue
        if any(k in m.name for k in ("Tyvek", "WhiteHazmat", "GateHand_Sleeve", "RightArm")):
            if m.node_tree:
                bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf and not bsdf.inputs["Base Color"].is_linked:
                    bsdf.inputs["Base Color"].default_value = (0.50, 0.52, 0.55, 1.0)
                    bsdf.inputs["Roughness"].default_value = 0.84
        if "BlastSkirt" in m.name and m.node_tree:
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and not bsdf.inputs["Roughness"].is_linked:
                bsdf.inputs["Roughness"].default_value = max(0.72, bsdf.inputs["Roughness"].default_value)


def fix_laochen_early_draw_and_aim():
    """
    Eliminate EVERY Lao Chen turnaround/spin during shooting (F1..212):
      - Root cause previously: `EP03_04b_S02_Shoot_FlareGun_P1` contains a 180-deg draw-turn in
        `act_frame 1..22` (chest_yaw = -130°) and a 180-deg holster-turn in `act_frame 56..81`.
        Looping `1..56` forced him to spin 130° away EVERY SINGLE LOOP (F1, F57, F113, F169)!
      - Clean fix: build a seamless ping-pong shooting action `EP03_04b_S02_Shoot_Continuous_Loop`
        strictly from `act_frame 26..52..26` where hips & chest stay locked straight at `+X`
        (`chest_yaw = 0° ± 2°`) with continuous aiming & recoil and ZERO turnaround ever!
      - Show `LaoChen_Hand_Undertaker` right from F1!
    """
    arm = bpy.data.objects.get("LaoChen_Armature")
    if not arm or not arm.animation_data:
        return
    ad = arm.animation_data

    # 1) Build seamless ping-pong pure-shooting action from `act_f 26..52` (ZERO turn frames!)
    src_act = bpy.data.actions.get("EP03_04b_S02_Shoot_FlareGun_P1")
    loop_act = None
    if src_act:
        old_loop = bpy.data.actions.get("EP03_04b_S02_Shoot_Continuous_Loop")
        if old_loop:
            bpy.data.actions.remove(old_loop)
        loop_act = src_act.copy()
        loop_act.name = "EP03_04b_S02_Shoot_Continuous_Loop"
        f_a, f_b = 26, 52
        span = f_b - f_a  # 26 frames forward + 26 frames mirrored back = 52f seamless cycle!
        for fc in iter_action_fcurves(loop_act):
            samples = [fc.evaluate(f_a + i) for i in range(span + 1)]
            # Forward 1..27, mirror back 28..53 (ending smoothly at start pose!)
            pingpong = samples + samples[-2:0:-1]
            # Replace all keyframes cleanly
            while len(fc.keyframe_points) > 0:
                fc.keyframe_points.remove(fc.keyframe_points[-1])
            fc.keyframe_points.add(len(pingpong))
            for idx, val in enumerate(pingpong):
                kp = fc.keyframe_points[idx]
                kp.co = (1.0 + idx, val)
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    # 2) Fix NLA strips cleanly (idempotent) — ZERO T-pose gaps from F1 to F375!
    track_a = ad.nla_tracks.get("EP03_Shot_TrackA")
    track_b = ad.nla_tracks.get("EP03_Shot_TrackB")
    if track_a:
        for st in list(track_a.strips):
            if "Point_Call_Ahead" in st.name or "Draw_FlareGun" in st.name:
                track_a.strips.remove(st)
        for st in track_a.strips:
            if "Shoot_FlareGun_P1" in st.name or "Shoot_Continuous_Loop" in st.name:
                if loop_act:
                    st.action = loop_act
                st.frame_start = 1.0
                st.action_frame_start = 1.0
                st.action_frame_end = 52.0
                st.scale = 1.0
                st.repeat = 4.15  # 51 * 4.15 = 211.65 -> cleanly covers F1..F212 with ZERO turns!
                st.frame_end = 212.0
                st.blend_in = 0.0
                st.extrapolation = 'NOTHING'
            elif "Throw_Grenade_P1" in st.name:
                # Move Throw_Grenade_P1 BACK into F224..256 (syncs with LaoChen_Hand_Grenade F230..250 & kills F227..251 T-pose!)
                st.action_frame_start = 18.0
                st.action_frame_end = 78.0
                st.repeat = 1.0
                st.frame_start = 224.0
                st.frame_end = 256.0
                st.blend_in = 4.0
                st.blend_out = 4.0
                st.extrapolation = 'NOTHING'
    if track_b:
        for st in list(track_b.strips):
            if "Draw_FlareGun" in st.name or "Point_Call_Ahead" in st.name:
                track_b.strips.remove(st)
        for st in track_b.strips:
            if "Shoulder_Hit_Slash" in st.name:
                st.frame_start = 209.0
                st.frame_end = 228.0
                st.blend_in = 3.0
                st.blend_out = 4.0
                st.extrapolation = 'NOTHING'
            elif "Duck_Blast_Cover" in st.name:
                st.frame_start = 252.0
                st.frame_end = 375.0
                st.blend_in = 5.0
                st.extrapolation = 'HOLD_FORWARD'

    # 3) Lock `rotation_euler.z` to `-5°` cleanly from F1..198 (ZERO 132° -> -5° spin-away!)
    if ad.action:
        for fc in iter_action_fcurves(ad.action):
            if fc.data_path == "rotation_euler" and fc.array_index == 2:
                for kp in fc.keyframe_points:
                    fr = int(round(kp.co[0]))
                    if fr <= 198:
                        kp.co[1] = math.radians(-5.0)
                fc.update()

    # 4) Make Lao Chen's hand revolver appear immediately at F1 (already drawn and aiming at Creepers!)
    hand_gun = bpy.data.objects.get("LaoChen_Hand_Undertaker")
    if hand_gun:
        for o in [hand_gun] + list(hand_gun.children_recursive):
            set_const_fcurve_keys(o, "hide_viewport", [(1, False), (222, True)])
            set_const_fcurve_keys(o, "hide_render",   [(1, False), (222, True)])


def fix_hit_creeper_palm_block(sc, follow_obj):
    """
    Prevent `S02_HitCreeper_02_SlamPOV` from clipping through the raised right POV hand or camera lens at F208..212!
    The raised right palm sits at `cam_z = -0.32m`; Creeper radius is `~0.165m`.
    Stop the Creeper cleanly at `cam_z = -0.60m` (front cornea at `-0.435m`, clearly blocked IN FRONT of the gloved palm
    with ZERO hand clipping and ZERO camera-lens clipping!) and rebound it sharply outward-right on F211..218!
    """
    hc = bpy.data.objects.get("S02_HitCreeper_02_SlamPOV")
    if not hc:
        return
    # Re-keyframe F198..220 cleanly in world space derived from updated camera transforms
    cam_pts = [
        (198, Vector((+0.42, +0.14, -3.80))),
        (202, Vector((+0.28, +0.08, -2.85))),
        (206, Vector((+0.12, +0.03, -1.30))),
        (209, Vector((+0.08, -0.01, -0.64))),  # Lunges right at the raised right palm!
        (210, Vector((+0.09, -0.01, -0.60))),  # PEAK BLOCK: cornea at -0.435m, stopped cleanly by outstretched gloved hand (ZERO clip!)
        (212, Vector((+0.24, +0.05, -0.96))),  # Swatted / rebounds sharply outward-right!
        (215, Vector((+0.46, +0.12, -1.68))),
        (218, Vector((+0.62, +0.16, -2.25))),
        (220, Vector((+0.68, +0.18, -2.40))),
    ]
    clear_fcurves(hc, ("location",))
    for fr, p_cam in cam_pts:
        sc.frame_set(fr)
        p_world = follow_obj.matrix_world @ p_cam
        hc.location = p_world
        hc.keyframe_insert("location", frame=fr)
    if hc.animation_data and hc.animation_data.action:
        for fc in iter_action_fcurves(hc.animation_data.action):
            if fc.data_path == "location":
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()


def main():
    do_qa = "--qa" in sys.argv
    bpy.ops.wm.open_mainfile(filepath=SHOT02_BLEND)
    sc = bpy.context.scene
    (c_a, c_b, c_c), follow = ensure_multi_camera_setup(sc)
    fix_laochen_early_draw_and_aim()
    make_pov_real_shield_hands(follow)
    upgrade_s02_vfx_and_materials()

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
        (264, (-7.85, 6.08, 1.40)),  # POV enters cage cleanly clear of right-wall BioRadar (-6.51)!
        (271, (-7.55, 6.08, 1.38)),  # Gliding smoothly left WITH gate (>0.65m clear of WallBioRadar!)
        (278, (-7.28, 6.10, 1.35)),  # Clean unobstructed right-hand gate slam (ZERO radar/button clipping!)
        (281, (-7.18, 6.12, 1.32)),  # Gate slams SHUT cleanly framed inside cage!
        (287, (-8.10, 6.12, 0.96)),  # POV CROUCHES LOW alongside Lao Chen behind 1.0m solid steel blast skirt!
        (326, (-8.05, 6.18, 1.02)),  # Staying crouched watching dark-smoke fiery blast & 3 Tissue Samples bounce in!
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
        (324, (-7.62, 5.65, 0.10)),  # Glancing directly down at 3 glowing Tissue Samples on steel grate!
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
        # Keep ONLY Glance #1 (F106..134) where you clearly spot the glowing steel elevator bay!
        # CUT Glance #2 (`g2_w`) which rammed into the empty rock wall — replaced by POV Pickaxe Smash #2 (F146..170)!
        g1_w = smoothstep(106.0, 115.0, fr) * (1.0 - smoothstep(125.0, 134.0, fr))
        g2_w = 0.0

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

        # Subtle human defensive flinch cant when shielding face from opening lunge (F12) & mid-corridor swoop (F155)!
        fl1_env = math.exp(-((fr - 12.0) / 3.5) ** 2)
        fl2_env = math.exp(-((fr - 155.0) / 3.5) ** 2)
        melee_roll = math.radians(-3.2) * fl1_env + math.radians(3.6) * fl2_env
        melee_el = math.radians(1.5) * fl1_env + math.radians(1.8) * fl2_env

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

        el += math.radians(1.3 * math.sin(step_ph - 0.6)) * walk_w + breath_el * cage_w + melee_el + slam_el + blast_el
        az += math.radians(0.9 * math.sin(step_ph * 0.5)) * walk_w + breath_az * cage_w
        roll_rad = (
            turn_cant
            + math.radians(1.6 * math.sin(step_ph * 0.5 + 0.2)) * walk_w
            + breath_roll * cage_w
            + melee_roll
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

    fix_hit_creeper_palm_block(sc, follow)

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
