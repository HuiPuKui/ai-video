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
N_FRAMES = 136  # Snappy frantic lever yank + fast catapult ascent (4.53s @ 30fps -> punchy cut into S04!)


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
        ("CAM_S03a_P2_SplitShock",    "S03a 裂脑震惊+撞铁门", 1,  93),
        ("CAM_S03b_PullLever_Ascend", "S03b 急拉红闸弹射",    94, N_FRAMES),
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


def setup_s03_visual_and_rig_fixes(sc, follow_obj):
    """
    Idempotently apply all 5 Shot 03 QA fixes:
      1) Lower `Gate_MidBar` / `Gate_MidRail` from eye-level Z=1.78m to waist-level Z=1.34m so the entire
         splitting Brain + 10 bone ribs + Heart-Eye sit 100% UNOBSTRUCTED in the upper bar window!
      2) Shift `LaoChen_Armature` +0.07m in X during F100..154 so his gloved right hand physically grips
         the red `AscentLever` (`LeverGrip`), and mount `WallBioRadar` cleanly right ABOVE the lever
         (`Z=1.76, Y=5.68`) so `[!] TARGET LOST` is crystal-clear in frame at F108..130!
      3) Hide all crude 32-vert `POV_LeftArm_*` / `POV_LeftHand_*` primitives on `CONTAIN03_LeftScanner_Root`!
      4) Add our real sculpted 5-finger Mixamo rigged right arm (`S03_POV_RiggedArm_Rig`) doing a brief,
         natural lower-right defensive flinch right when the Split-Brain slams the iron bars at F86 (F81..104,
         never blocking the Heart-Eye!).
    """
    import bmesh

    # 1) Move eye-level horizontal bar down to waist height (Z=1.34m) so Heart-Eye is 100% clear!
    for bar_name in ("Cavern_SteelElevatorCage_Gate_MidBar", "Cavern_SteelElevatorCage_Gate_MidRail"):
        bar = bpy.data.objects.get(bar_name)
        if bar:
            bar.location.z = 1.34

    # 2a) Mount WallBioRadar cleanly ABOVE the red Ascent Lever & restore glowing `[!] TARGET LOST` texture!
    radar = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar")
    if radar:
        if radar.parent:
            sc.frame_set(1)
            cur_w = radar.matrix_world.translation
            target_w = Vector((-6.52, 5.66, 1.80))
            delta_w = target_w - cur_w
            radar.location = radar.location + (radar.parent.matrix_world.to_3x3().inverted() @ delta_w)
        else:
            radar.location = (-6.52, 5.66, 1.80)

    radar_scr = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar_Screen")
    tex_path = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_radar_target_lost.png")
    if radar_scr and os.path.exists(tex_path):
        img = bpy.data.images.load(tex_path, check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        old_rm = bpy.data.materials.get("S03_WallCRT_TargetLost_Mat")
        if old_rm:
            bpy.data.materials.remove(old_rm)
        rm = bpy.data.materials.new("S03_WallCRT_TargetLost_Mat")
        nt = rm.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 2.2
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        radar_scr.data.materials.clear()
        radar_scr.data.materials.append(rm)

    # 2b) Speed up Lao Chen's lever yank (`F98..103`, 5-frame frantic slam!) + synced elevator catapult (`F104`)!
    arm = bpy.data.objects.get("LaoChen_Armature")
    if arm and arm.animation_data:
        if arm.animation_data.action:
            for fc in iter_action_fcurves(arm.animation_data.action):
                if fc.data_path == "location" and fc.array_index == 0:
                    pts = [(1.0, -7.04), (86.0, -7.04), (96.0, -6.97), (112.0, -6.97), (180.0, -6.97)]
                elif fc.data_path == "location" and fc.array_index == 1:
                    pts = [(1.0, 6.26), (86.0, 6.22), (96.0, 5.84), (112.0, 5.82), (180.0, 5.90)]
                elif fc.data_path == "rotation_euler" and fc.array_index == 2:
                    pts = [(1.0, 0.087), (86.0, 0.14), (96.0, 0.873), (112.0, 0.942), (180.0, 0.803)]
                else:
                    continue
                while len(fc.keyframe_points) > 0:
                    fc.keyframe_points.remove(fc.keyframe_points[-1])
                fc.keyframe_points.add(len(pts))
                for i, (fx, vy) in enumerate(pts):
                    kp = fc.keyframe_points[i]
                    kp.co = (fx, vy)
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()
        for tr in arm.animation_data.nla_tracks:
            for st in tr.strips:
                if "Point_Call_Ahead" in st.name:
                    st.frame_start = 1.0
                    st.frame_end = 90.0
                elif "Pull_Ascent_Lever" in st.name:
                    # 1.7x faster frantic arm yank synced dead-on with red lever slam F98..103!
                    st.action_frame_start = 18.0
                    st.action_frame_end = 118.0
                    st.scale = 0.50
                    st.frame_start = 88.0
                    st.frame_end = 138.0
                    st.blend_in = 3.0
                    st.extrapolation = 'HOLD_FORWARD'

    # 2c) Snap red Ascent Lever DOWN violently in 5 frames (`F98 -> F103`, rebound `F105`)!
    lever = bpy.data.objects.get("Cavern_SteelElevatorCage_AscentLever")
    if lever:
        clear_fcurves(lever, ("rotation_euler",))
        for fx, ry in [(1, 0.0), (97, 0.0), (103, -0.96), (106, -0.873), (180, -0.873)]:
            lever.rotation_euler = (0.0, ry, 0.0)
            lever.keyframe_insert("rotation_euler", frame=fx)
        if lever.animation_data and lever.animation_data.action:
            for fc in iter_action_fcurves(lever.animation_data.action):
                if fc.data_path == "rotation_euler":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()

    # 2d) Catapult elevator launch IMMEDIATELY at `F104` (1.25x faster urgent acceleration)!
    drop = bpy.data.objects.get("S03_CavernDrop_Parent")
    if drop:
        clear_fcurves(drop, ("location",))
        for fr in range(1, 181, 2):
            if fr <= 103:
                dz = 0.0
            else:
                dt_l = (fr - 103) / 30.0
                # Punchy upward catapult: cavern drops -3.2m in 1.0s (Split-Brain plunges out of sight by F132!)
                dz = -3.6 * (dt_l ** 1.65)
            drop.location = (0.0, 0.0, dz)
            drop.keyframe_insert("location", frame=fr)
        if drop.animation_data and drop.animation_data.action:
            for fc in iter_action_fcurves(drop.animation_data.action):
                if fc.data_path == "location":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()

    # 3) Hide all crude 32-vert cylinder left arm/hand primitives on Bio-Scanner
    left_sc = bpy.data.objects.get("CONTAIN03_LeftScanner_Root")
    if left_sc:
        for ch in list(left_sc.children):
            if ch.name.startswith("POV_LeftArm_") or ch.name.startswith("POV_LeftHand_"):
                ch.hide_viewport = True
                ch.hide_render = True

    # 4) Build real sculpted Mixamo rigged right arm for a snappy lower-right flinch on F86 bar slam!
    for o in list(bpy.data.objects):
        if o.name.startswith("S03_POV_RiggedArm"):
            bpy.data.objects.remove(o, do_unlink=True)

    src_arm = bpy.data.objects.get("LaoChen_Armature")
    src_body = bpy.data.objects.get("LaoChen_Body")
    if not src_arm or not src_body:
        return

    col = bpy.data.collections.get("00_Shot_Cameras") or sc.collection
    rig_data = src_arm.data.copy()
    rig_data.name = "S03_POV_RiggedArm_Data"
    rig = bpy.data.objects.new("S03_POV_RiggedArm_Rig", rig_data)
    col.objects.link(rig)
    rig.parent = follow_obj
    rig.location = (0.065, -1.64, 0.01)
    rig.rotation_euler = (0.0, math.pi, 0.0)
    rig.scale = (0.0098, 0.0098, 0.0098)
    bpy.context.view_layer.update()

    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    mesh_data = src_body.data.copy()
    mesh_data.name = "S03_POV_RiggedArm_MeshData"
    arm_mesh = bpy.data.objects.new("S03_POV_RiggedArm_Mesh", mesh_data)
    col.objects.link(arm_mesh)
    arm_mesh.parent = rig
    if hasattr(arm_mesh, "visible_shadow"):
        arm_mesh.visible_shadow = False

    for vg in src_body.vertex_groups:
        arm_mesh.vertex_groups.new(name=vg.name)

    keep_bones = {
        b.name for b in rig_data.bones
        if "Right" in b.name and any(k in b.name for k in ("Arm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky"))
    }
    keep_vg = {vg.index for vg in src_body.vertex_groups if vg.name in keep_bones}
    keep_v = {v.index for v in src_body.data.vertices if sum(g.weight for g in v.groups if g.group in keep_vg) > 0.15}

    bm = bmesh.new()
    bm.from_mesh(mesh_data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep_v], context='VERTS')
    bm.to_mesh(mesh_data)
    bm.free()
    mesh_data.update()

    amod = arm_mesh.modifiers.new(name="Armature", type='ARMATURE')
    amod.object = rig

    for old_m_name in ("S03_ShieldSleeve_Mat", "S03_ShieldGlove_Mat"):
        om = bpy.data.materials.get(old_m_name)
        if om:
            bpy.data.materials.remove(om)
    for idx, m in enumerate(arm_mesh.data.materials):
        if not m:
            continue
        if "WhiteHazmat" in m.name or "Tyvek" in m.name:
            mc = m.copy(); mc.name = "S03_ShieldSleeve_Mat"
            if mc.node_tree:
                bsdf = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf:
                    for lk in list(bsdf.inputs["Base Color"].links): mc.node_tree.links.remove(lk)
                    bsdf.inputs["Base Color"].default_value = (0.065, 0.072, 0.080, 1.0)
                    for lk in list(bsdf.inputs["Roughness"].links): mc.node_tree.links.remove(lk)
                    bsdf.inputs["Roughness"].default_value = 0.90
            arm_mesh.data.materials[idx] = mc
        elif "Glove" in m.name or "Ch35" in m.name:
            mg = m.copy(); mg.name = "S03_ShieldGlove_Mat"
            if mg.node_tree:
                bsdf = next((n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf:
                    for lk in list(bsdf.inputs["Base Color"].links): mg.node_tree.links.remove(lk)
                    bsdf.inputs["Base Color"].default_value = (0.010, 0.012, 0.016, 1.0)
                    for lk in list(bsdf.inputs["Roughness"].links): mg.node_tree.links.remove(lk)
                    bsdf.inputs["Roughness"].default_value = 0.78
                    if "Specular IOR Level" in bsdf.inputs: bsdf.inputs["Specular IOR Level"].default_value = 0.12
            arm_mesh.data.materials[idx] = mg

    # Visible ONLY during F80..104 (F86 Split-Brain gate slam flinch — clean & unobtrusive!)
    set_const_keys(arm_mesh, "hide_viewport", [(1, True), (80, False), (104, True)])
    set_const_keys(arm_mesh, "hide_render",   [(1, True), (80, False), (104, True)])

    def _lerp(a, b, t):
        return a + (b - a) * t

    def _flinch(fr, lag=0.0):
        ff = fr - lag
        if ff <= 81.0 or ff >= 103.0:
            return 0.0
        if ff < 86.0:
            u = (ff - 81.0) / 5.0
            return 1.0 - (1.0 - u) ** 3
        if ff <= 93.0:
            t_ov = (ff - 86.0) / 5.0
            return 1.0 + 0.08 * math.exp(-t_ov * 1.4) * math.sin(t_ov * math.pi)
        u = (ff - 93.0) / 10.0
        return 1.0 - (u * u * (3.0 - 2.0 * u))

    pb_uarm = rig.pose.bones.get("mixamorig:RightArm")
    pb_farm = rig.pose.bones.get("mixamorig:RightForeArm")
    pb_hand = rig.pose.bones.get("mixamorig:RightHand")
    f_chains = [
        ("Index",  (+5.0, +10.0, +14.0, +10.0)),
        ("Middle", (+1.5, +12.0, +16.0, +10.0)),
        ("Ring",   (-2.5, +16.0, +20.0, +12.0)),
        ("Pinky",  (-6.5, +20.0, +24.0, +14.0)),
    ]
    for fr in range(79, 106, 2):
        e_a = _flinch(fr, 0.0) * 0.82  # Modest lower-right flinch — never covers Heart-Eye!
        e_e = _flinch(fr, 1.2) * 0.82
        e_w = _flinch(fr, 2.4) * 0.82
        e_f = _flinch(fr, 3.0) * 0.82
        tr = math.sin(fr * 1.1) * 2.4 * e_w
        if pb_uarm:
            pb_uarm.rotation_euler = (math.radians(_lerp(68.0, 22.0, e_a)), math.radians(_lerp(8.0, -12.0, e_a)), math.radians(_lerp(-36.0, -70.0, e_a)))
            pb_uarm.keyframe_insert("rotation_euler", frame=fr)
        if pb_farm:
            pb_farm.rotation_euler = (math.radians(_lerp(-8.0, -48.0, e_e)), math.radians(_lerp(18.0, -32.0, e_e)), math.radians(_lerp(-14.0, -14.0, e_e)))
            pb_farm.keyframe_insert("rotation_euler", frame=fr)
        if pb_hand:
            pb_hand.rotation_euler = (math.radians(_lerp(-4.0, -24.0, e_w) + tr), math.radians(-8.0 * e_w), math.radians(_lerp(4.0, -8.0, e_w)))
            pb_hand.keyframe_insert("rotation_euler", frame=fr)
        for fname, (sp, c1, c2, c3) in f_chains:
            for idx_b, ang in enumerate((c1, c2, c3), start=1):
                b = rig.pose.bones.get(f"mixamorig:RightHand{fname}{idx_b}")
                if b:
                    b.rotation_euler = (math.radians(sp if idx_b == 1 else 0.0), 0.0, math.radians(_lerp(ang + 12.0, ang, e_f)))
                    b.keyframe_insert("rotation_euler", frame=fr)


def main():
    do_qa = "--qa" in sys.argv
    bpy.ops.wm.open_mainfile(filepath=SHOT03_BLEND)
    sc = bpy.context.scene
    (c_a, c_b), follow = ensure_multi_camera_setup(sc)
    setup_s03_visual_and_rig_fixes(sc, follow)

    dt = 1.0 / 30.0

    # Exact continuity from Shot 02 `F375`: `loc=(-7.96, 6.24, 1.36)` looking at `(-6.80, 2.55, 2.05)`!
    # Frantic urgent lever whip (`F94..108`) + immediate catapult ascent (`F104..136`, 4.53s)!
    pov_path = [
        (1,   (-7.96, 6.24, 1.36)),  # Exact S02 f=375 handoff!
        (46,  (-7.96, 6.50, 1.44)),  # Stunned recoil — Heart-Eye 100% unobstructed above lowered waist bar!
        (86,  (-8.10, 6.76, 1.48)),  # Split-Brain SLAMS closed iron bars — unobstructed Heart-Eye + right-hand flinch!
        (98,  (-8.08, 5.84, 1.48)),  # FRANTIC whip right to Lao Chen slamming the bright red Ascent Lever + `[!] TARGET LOST`!
        (108, (-8.06, 5.82, 1.46)),  # Brief beat holding lever slammed DOWN + glowing `[!] TARGET LOST` radar!
        (122, (-8.06, 6.18, 1.46)),  # Whipping gaze right back out through bars as elevator rockets upward!
        (136, (-8.04, 6.32, 1.46)),  # Punchy cut into S04 right as Split-Brain plunges into darkness below!
    ]
    aim_path = [
        (1,   (-6.80, 2.55, 2.05)),  # Exact S02 f=375 handoff!
        (46,  (-7.26, 2.75, 2.12)),  # Locked in pure shock on twin-lobe split, 10 bone ribs & amber Eye (100% clear!)
        (86,  (-7.52, 4.42, 1.88)),  # Split-Brain slamming against closed steel bars!
        (98,  (-6.54, 5.60, 1.58)),  # Framing BOTH red Ascent Lever (Z=1.42) AND `[!] TARGET LOST` WallBioRadar (Z=1.80)!
        (108, (-6.54, 5.60, 1.56)),  # Holding lever yank + `[!] TARGET LOST` radar reveal!
        (122, (-7.52, 3.60, 1.18)),  # Whipping gaze back out through bars watching Split-Brain drop below!
        (136, (-7.52, 3.20, 1.12)),  # Looking out into rushing crimson shaft -> immediate S04 clone ambush!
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

    damped_loc = spring_damper_vec3(spine_loc, dt=dt, freq_hz=3.1, zeta=0.76, init_vec=spine_loc[0])
    damped_az = spring_damper_1d(spine_az, dt=dt, freq_hz=3.8, zeta=0.68, init_val=spine_az[0])
    damped_el = spring_damper_1d(spine_el, dt=dt, freq_hz=3.6, zeta=0.68, init_val=spine_el[0])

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

        # Catapult elevator launch vertical compression jolt (`F104`) + high-speed shaft cable rattle (`F104..136`)!
        launch_jolt = math.exp(-((fr - 105.0) / 3.8) ** 2)
        asc_w = smoothstep(103.0, 108.0, fr)
        asc_z = -0.072 * launch_jolt + 0.011 * math.sin(fr * 2.5) * asc_w
        asc_roll = (math.radians(4.2) * launch_jolt + math.radians(0.80) * asc_w) * math.sin(fr * 2.8)
        asc_el = (math.radians(3.2) * launch_jolt + math.radians(0.55) * asc_w) * math.cos(fr * 3.1)

        # Gentle turn head-cant
        az_vel = (damped_az[min(N_FRAMES - 1, i + 1)] - damped_az[max(0, i - 1)]) / (2.0 * dt)
        turn_cant = max(-math.radians(3.5), min(math.radians(3.5), az_vel * 0.020))

        p.z += breath_z + slam_z + asc_z
        el += breath_el + slam_el + asc_el
        az += breath_az
        roll_rad = breath_roll + turn_cant + slam_roll + asc_roll

        e = look_dir_to_euler(az, el, roll_rad, prev_e)
        prev_e = e.copy()

        # Horror focal creep during split (26 -> 28.5mm), widening rapidly to 22.5mm on frantic lever whip & catapult!
        lens = 26.0 + 2.5 * smoothstep(18.0, 62.0, fr) * (1.0 - smoothstep(86.0, 95.0, fr)) - 3.5 * smoothstep(90.0, 100.0, fr)
        final_loc.append(p)
        final_rot.append(Vector((e.x, e.y, e.z)))
        final_lens.append(lens)

    write_cam_keys(c_a, 1,  final_loc[0:93], final_rot[0:93], final_lens[0:93])
    write_cam_keys(c_b, 94, final_loc[93:],  final_rot[93:],  final_lens[93:])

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
