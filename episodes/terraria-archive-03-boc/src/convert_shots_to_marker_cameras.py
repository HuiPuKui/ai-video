#!/usr/bin/env python3
"""
Convert all 5 EP03 individual shot `.blend` files (`shots/shot01..05_*.blend`) into the
exact same clean multi-camera Timeline Marker + Layout RENDERED Viewport workflow as
`EP03_master_all_shots.blend` & `EP02_master_all_shots.blend` so every sub-cut can be
adjusted independently in Blender!

For each shot:
  1. Creates a dedicated top-level collection `00_Shot_Cameras` with one independent named
     Camera per directorial sub-cut (`CAM_S01a..e`, `CAM_S02a..c`, `CAM_S03a..c`,
     `CAM_S04a..d`, `CAM_S05a..e`), baking the exact world-space location, rotation, and lens
     for that cut's frame window `[f_start .. f_end]`.
  2. Binds every sub-cut Camera to a native Chinese-labeled Timeline Camera Marker at `f_start`
     so Spacebar playback & F12/Ctrl+F12 render auto-cut cleanly across all sub-shots.
  3. Re-parents all camera-attached props (headlamp, HUD, boss card, scanner, gun) under a
     single `Active_ShotCamera_Follow` Empty driven by CONSTANT-switched `COPY_TRANSFORMS`
     constraints pointing to each sub-cut Camera -> move any sub-cut camera and its headlamp
     / HUD follows automatically!
  4. Removes the old monolithic teleporting `CONTAIN03_Cam_16x9` & `CONTAIN03_POV_Rig`.
  5. Configures clean `Layout` (RENDERED, CAMERA view, hidden bones/extras/floor/lines) &
     `Animation` workspaces + `FRAME_DROP` playback + `use_sequencer = False`.
"""

import os
import sys
import bpy

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOTS_DIR = os.path.join(EP_DIR, "shots")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")

SHOT_CUT_SPECS = {
    "shot01_sprint_hearts_reveal.blend": [
        # (cam_name, marker_label, f_start, f_end)
        ("CAM_S01a_Sprint_Turn",         "S01a 狂奔转弯",          1,  75),
        ("CAM_S01b_CrimeScene_3rdHeart", "S01b 急刹见空头盔+第3心", 76, 104),
        ("CAM_S01c_LookUp_20Eyes",       "S01c 抬头20眼+大脑",     105, 148),
        ("CAM_S01d_BossCard_Freeze",     "S01d 警示黄卡+破冰",     149, 181),
        ("CAM_S01e_Lunge_Handoff",       "S01e 扑脸切镜",          182, 186),
    ],
    "shot02_p1_swarm_grenade.blend": [
        ("CAM_S02a_Revolver_5Shots",     "S02a 抄夺命枪5连射",     1, 135),
        ("CAM_S02b_Retreat_Cage_Slash",  "S02b 撤进电梯+划袖暗角", 136, 229),
        ("CAM_S02c_Grenade_Blast",       "S02c 老陈抛雷清场",      230, 375),
    ],
    "shot03_p2_split_radar.blend": [
        ("CAM_S03a_P2_SplitLunge",       "S03a 二阶段裂脑扑笼",    1, 104),
        ("CAM_S03b_SlamGate_Lever",      "S03b 摔铁门+拍急升闸",   105, 164),
        ("CAM_S03c_Radar_TargetLost",    "S03c 笼壁雷达清零",      165, 285),
    ],
    "shot04_shaft_4brains_combat.blend": [
        ("CAM_S04a_FourBrains_Wide",     "S04a 4脑四角穿墙+震惊拔枪", 1,  87),
        ("CAM_S04b_DoubleFlare_OTS",     "S04b 站姿双管信号枪验真",  88, 305),
        ("CAM_S04c_TopDown_Grenade",     "S04c 俯拍伸手砸雷击退",    306, 480),
        ("CAM_S04d_Solidify_Charge",     "S04d 幻象凝实四角合围",    481, 645),
    ],
    "shot05_boundary_surface_ending.blend": [
        ("CAM_S05a_Shaft_BoundaryExit",  "S05a 过界-38m四脑下沉",  1, 135),
        ("CAM_S05b_Surface_Headframe",   "S05b 上层矿洞入口出井",  136, 190),
        ("CAM_S05c_Cage_Exhausted",      "S05c 笼内老陈瘫坐喘息",  191, 240),
        ("CAM_S05d_Sleeve_Ichor",        "S05d 左袖撕裂渗孢液",    241, 288),
        ("CAM_S05e_Samples_And_Dossier", "S05e 样本染红+卷宗封存", 289, 450),
    ],
}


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


def configure_clean_layout_viewport(scene):
    """Apply identical clean Layout & Animation 3D Viewport settings as EP03_master_all_shots.blend."""
    scene.sync_mode = 'FRAME_DROP'
    scene.render.use_sequencer = False

    lay_ws = bpy.data.workspaces.get("Layout") or bpy.data.workspaces.get("布局")
    if lay_ws and bpy.context.window:
        bpy.context.window.workspace = lay_ws

    for scr in bpy.data.screens:
        is_layout = ("Layout" in scr.name or "布局" in scr.name)
        is_anim = ("Animation" in scr.name or "动画" in scr.name)
        if not (is_layout or is_anim):
            continue
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.shading.type = 'RENDERED' if is_layout else 'MATERIAL'
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.shading.use_scene_lights_render = True
                sp.shading.use_scene_world_render = True
                sp.region_3d.view_perspective = 'CAMERA'
                sp.overlay.show_relationship_lines = False
                sp.overlay.show_object_origins = False
                sp.overlay.show_object_origins_all = False
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = False
                sp.overlay.show_axis_y = False
                sp.overlay.show_axis_z = False
                if is_layout:
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False
                    sp.overlay.show_cursor = False


def convert_single_shot(blend_fn, cut_specs):
    blend_path = os.path.join(SHOTS_DIR, blend_fn)
    if not os.path.isfile(blend_path):
        raise FileNotFoundError(f"Missing shot file: {blend_path}")

    bpy.ops.wm.open_mainfile(filepath=blend_path)
    sc = bpy.context.scene
    f_min, f_max = int(sc.frame_start), int(sc.frame_end)

    # Guard against double-running on an already converted file
    if bpy.data.collections.get("00_Shot_Cameras") is not None and len(sc.timeline_markers) >= len(cut_specs):
        print(f"  [SKIP] {blend_fn} already has 00_Shot_Cameras + {len(sc.timeline_markers)} markers; refreshing viewport only.")
        configure_clean_layout_viewport(sc)
        bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
        return

    old_cam = sc.camera or bpy.data.objects.get("CONTAIN03_Cam_16x9")
    if old_cam is None:
        raise RuntimeError(f"No source camera found in {blend_fn}")
    old_rig = old_cam.parent

    # 1. Sample exact world-space camera transform + lens across every frame [f_min .. f_max]
    samples = {}
    prev_euler = None
    for fr in range(f_min, f_max + 1):
        sc.frame_set(fr)
        mw = old_cam.matrix_world.copy()
        loc = mw.translation.copy()
        rot = mw.to_euler('XYZ')
        if prev_euler is not None:
            rot.make_compatible(prev_euler)
        prev_euler = rot.copy()
        lens = float(old_cam.data.lens)
        samples[fr] = (loc, rot, lens)

    # Preserve camera optical settings (clip, sensor, dof, passepartout)
    src_cam_data = old_cam.data

    # 2. Create clean top-level collection `00_Shot_Cameras`
    col_cams = bpy.data.collections.new("00_Shot_Cameras")
    sc.collection.children.link(col_cams)

    # Clear any old markers
    for m in list(sc.timeline_markers):
        sc.timeline_markers.remove(m)

    # 3. Create one independent Camera per sub-cut & bind to Timeline Marker!
    created_cams = []
    for cam_name, marker_label, cs, ce in cut_specs:
        cs_clamped = max(f_min, cs)
        ce_clamped = min(f_max, ce)

        cd = bpy.data.cameras.new(cam_name)
        cd.sensor_width = src_cam_data.sensor_width
        cd.sensor_fit = src_cam_data.sensor_fit
        cd.clip_start = src_cam_data.clip_start
        cd.clip_end = src_cam_data.clip_end
        cd.show_passepartout = True
        cd.passepartout_alpha = 0.72
        if hasattr(cd, "dof") and hasattr(src_cam_data, "dof"):
            cd.dof.use_dof = src_cam_data.dof.use_dof
            cd.dof.focus_distance = src_cam_data.dof.focus_distance
            cd.dof.aperture_fstop = src_cam_data.dof.aperture_fstop

        cam_obj = bpy.data.objects.new(cam_name, cd)
        cam_obj.rotation_mode = 'XYZ'
        col_cams.objects.link(cam_obj)

        # Bake exact world-space location, rotation, and lens for this cut's frame window
        cut_prev_e = None
        for fr in range(cs_clamped, ce_clamped + 1):
            loc, rot, lens = samples[fr]
            r = rot.copy()
            if cut_prev_e is not None:
                r.make_compatible(cut_prev_e)
            cut_prev_e = r.copy()
            cam_obj.location = loc
            cam_obj.rotation_euler = r
            cd.lens = lens
            cam_obj.keyframe_insert(data_path="location", frame=fr)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)
            cd.keyframe_insert(data_path="lens", frame=fr)

        # Keep camera visible in viewport ONLY during its active cut (always renderable for markers!)
        cam_obj.hide_render = False
        if cs_clamped > f_min:
            cam_obj.hide_viewport = True
            cam_obj.keyframe_insert("hide_viewport", frame=f_min)
        cam_obj.hide_viewport = False
        cam_obj.keyframe_insert("hide_viewport", frame=cs_clamped)
        if ce_clamped < f_max:
            cam_obj.hide_viewport = True
            cam_obj.keyframe_insert("hide_viewport", frame=ce_clamped + 1)

        if cam_obj.animation_data and cam_obj.animation_data.action:
            for fc in iter_action_fcurves(cam_obj.animation_data.action):
                if fc.data_path == "hide_viewport":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'
                    fc.update()

        # Bind native Timeline Camera Marker!
        mk = sc.timeline_markers.new(marker_label, frame=cs_clamped)
        mk.camera = cam_obj
        created_cams.append((cam_obj, cs_clamped, ce_clamped))

    # 4. Create `Active_ShotCamera_Follow` Empty driven by CONSTANT-gated COPY_TRANSFORMS to each sub-cut Camera
    #    and re-parent all former children of `old_cam` (headlamp, HUD, boss card, scanner, gun) under it!
    cam_children = list(old_cam.children)
    if cam_children:
        follow_emp = bpy.data.objects.new("Active_ShotCamera_Follow", None)
        follow_emp.empty_display_type = 'PLAIN_AXES'
        follow_emp.empty_display_size = 0.08
        col_cams.objects.link(follow_emp)

        for idx, (cam_obj, cs, ce) in enumerate(created_cams):
            c = follow_emp.constraints.new('COPY_TRANSFORMS')
            c.name = f"Track_{cam_obj.name}"
            c.target = cam_obj
            if cs > f_min:
                c.influence = 0.0
                c.keyframe_insert("influence", frame=f_min)
            c.influence = 1.0
            c.keyframe_insert("influence", frame=cs)
            if ce < f_max:
                c.influence = 0.0
                c.keyframe_insert("influence", frame=ce + 1)

        if follow_emp.animation_data and follow_emp.animation_data.action:
            for fc in iter_action_fcurves(follow_emp.animation_data.action):
                if "constraints[" in fc.data_path and fc.data_path.endswith("].influence"):
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'
                    fc.update()

        # Preserve exact local offset relative to camera (old_cam had local (0,0,0), children had local offsets!)
        sc.frame_set(f_min)
        for ch in cam_children:
            local_loc = ch.location.copy()
            local_rot = ch.rotation_euler.copy()
            local_scl = ch.scale.copy()
            local_inv = ch.matrix_parent_inverse.copy()
            ch.parent = follow_emp
            ch.matrix_parent_inverse = local_inv
            ch.location = local_loc
            ch.rotation_euler = local_rot
            ch.scale = local_scl

        # Rebind any object or pose-bone tracking constraints (e.g. BoC Heart-Eye) from old_rig/old_cam to follow_emp!
        for ob in bpy.data.objects:
            for con in ob.constraints:
                if hasattr(con, "target") and con.target in (old_rig, old_cam):
                    con.target = follow_emp
            if ob.pose:
                for pb in ob.pose.bones:
                    for con in pb.constraints:
                        if hasattr(con, "target") and con.target in (old_rig, old_cam):
                            con.target = follow_emp

    # 5. Set active camera to first cut & remove retired old monolithic camera + POV rig!
    sc.camera = created_cams[0][0]
    if old_cam and old_cam.name in bpy.data.objects:
        old_cam_data = old_cam.data
        bpy.data.objects.remove(old_cam, do_unlink=True)
        if old_cam_data and old_cam_data.users == 0:
            bpy.data.cameras.remove(old_cam_data)
    if old_rig and old_rig.name in bpy.data.objects and len(old_rig.children) == 0:
        bpy.data.objects.remove(old_rig, do_unlink=True)

    # 6. Configure clean Layout Camera RENDERED Viewport & save!
    sc.frame_set(f_min)
    configure_clean_layout_viewport(sc)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print(f"  [OK] {blend_fn:40s} -> {len(created_cams)} independent cameras + {len(sc.timeline_markers)} markers (children_linked={len(cam_children)})")


def main():
    print("=== Converting EP03 shots/shot01..05_*.blend to Multi-Camera Timeline Marker Format ===")
    for blend_fn, specs in SHOT_CUT_SPECS.items():
        convert_single_shot(blend_fn, specs)
    print("\nALL 5 SHOT FILES CONVERTED CLEANLY!")


if __name__ == "__main__":
    main()
