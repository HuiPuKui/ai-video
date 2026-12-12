#!/usr/bin/env python3
"""
Shot 05 Builder: S05 — 潜水员戴夫式「世界吞噬怪」3D 实拍定格警示黄卡（0:25.5–0:26.9 / 42 frames @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

Built DIRECTLY from `shots/shot04_winding_eyes_reveal.blend` evaluated at `f=300` (exact climactic roaring frame!):
  - f= 1     : 100% EXACT `S04 f=300` live dark cavern frame (seamless zero-jump freeze-cut out of S04!).
  - f= 2     : High-impact white-yellow snap flash (`0.07s`) initiating Dave-the-Diver boss freeze!
  - f= 3..39 : Dark mine walls, purple fog & Lao Zhou strip away into a BLAZING GRITTY HAZARD YELLOW POSTER
               (`s05_hazard_yellow_bg.png`), leaving the **EXACT FROZEN 3D ROARING EATER OF WORLDS** (plus frozen
               mid-air flying roar rocks!) dramatically 3-point lit on the RIGHT-CENTER while bold black-yellow
               caution stripes & razor-sharp Chinese/English title typography (`[!] 异常实体确认 // 07号矿井` /
               `世界吞噬怪` / `EATER OF WORLDS` / `检测到 72 处独立生命体征`) SLAM onto the LEFT half!
               Subtle slow camera creep-in + slight orbital arc gives REAL 3D bullet-time parallax depth!
  - f=40..42 : 0.10s VHS horizontal tear + snap flash unfreezing straight back into the live mine cavern -> S06!
"""

import math
import os
import sys
import random
import bpy
from mathutils import Vector, Euler

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su

S04_BLEND = os.path.join(su.SHOTS_DIR, "shot04_winding_eyes_reveal.blend")
OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot05_yellow_boss_card.blend")
CARD_TEX_DIR = os.path.join(su.EP_DIR, "assets", "props", "boss_card")


def make_packed_emission_mat(name, img_path, strength=1.2, use_alpha=False):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(img_path, check_existing=True)
    try:
        img.pack()
    except Exception:
        pass
    tex.image = img
    tex.extension = 'CLIP'
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])

    if use_alpha:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_flash_mat(name):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.92, 0.42, 1.0)
    em.inputs["Strength"].default_value = 3.5
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.name = "FlashMix"
    mix.inputs["Fac"].default_value = 0.0
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'BLENDED'
    elif hasattr(mat, "blend_method"):
        mat.blend_method = 'BLEND'
    return mat, mix


def freeze_s04_world_at_frame300(scene):
    """
    Evaluate Shot 04 at `f=300` and freeze ALL 3D actors (72-segment Eater of Worlds, mandibles,
    flying roar debris, Lao Zhou, and exact S04 f=300 camera rig transform) so every single object
    stays 100.000% locked to Shot 04's final climactic roar frame!
    """
    scene.frame_set(300)
    deps = bpy.context.evaluated_depsgraph_get()

    rig = bpy.data.objects["MINECAM_07_Rig"]
    rig_e = rig.evaluated_get(deps)
    s04_end_rig_loc = rig_e.matrix_world.translation.copy()
    s04_end_rig_rot = rig_e.matrix_world.to_euler('XYZ')

    # 1. Freeze 72-segment Eater of Worlds & open roaring mandibles at exact f=300 pose!
    #    Extend 4 stacked tail segments smoothly backward along the last visible segment's tangent so the upper-left
    #    coils sweep cleanly OFF the left edge of the frame (ZERO stacked bulge & ZERO hollow cut tube end!).
    col_eow = bpy.data.collections.get("07_Boss_EaterOfWorlds")
    eow_frozen_mats = {}
    mandible_rots = {}
    stacked_tail_objs = []
    last_visible_mw = None
    last_visible_t = 1.0
    if col_eow:
        for obj in col_eow.objects:
            oe = obj.evaluated_get(deps)
            if "_Mandible_" in obj.name:
                mandible_rots[obj.name] = oe.rotation_euler.copy()
            elif obj.type == 'MESH':
                con = obj.constraints.get("Slither_Path")
                if con and con.offset_factor <= 0.005:
                    stacked_tail_objs.append(obj)
                else:
                    if con and con.offset_factor < last_visible_t:
                        last_visible_t = con.offset_factor
                        last_visible_mw = oe.matrix_world.copy()
                eow_frozen_mats[obj.name] = oe.matrix_world.copy()

        # Repurpose the first 4 stacked body segments to seamlessly extend past the left border!
        ext_body = [o for o in stacked_tail_objs if "_Tail" not in o.name][:4]
        ext_set = set(ext_body)
        if last_visible_mw is not None and ext_body:
            from mathutils import Matrix
            # Segment local +Y points forward toward head, so -Y extends cleanly backward along the spine!
            back_dir = (last_visible_mw.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()
            step_m = 0.74
            for k, ex_obj in enumerate(ext_body, start=1):
                m_ext = last_visible_mw.copy()
                m_ext.translation = last_visible_mw.translation + back_dir * (step_m * k)
                eow_frozen_mats[ex_obj.name] = m_ext
            stacked_tail_objs = [o for o in stacked_tail_objs if o not in ext_set]

        # Clear path constraints & animations on segments, lock to exact f=300 world matrices!
        for obj in col_eow.objects:
            if "_Mandible_" in obj.name:
                if obj.animation_data:
                    obj.animation_data_clear()
                obj.rotation_euler = mandible_rots[obj.name]
            elif obj.name in eow_frozen_mats:
                for con in list(obj.constraints):
                    obj.constraints.remove(con)
                if obj.animation_data:
                    obj.animation_data_clear()
                obj.parent = None
                obj.matrix_world = eow_frozen_mats[obj.name]

    # 2. Freeze flying roar rocks (`FX_RoarDebris_*`) mid-air in bullet-time!
    debris_mats = {}
    for obj in bpy.data.objects:
        if obj.name.startswith("FX_RoarDebris_") and obj.type == 'MESH':
            oe = obj.evaluated_get(deps)
            debris_mats[obj.name] = (oe.matrix_world.copy(), oe.hide_render)
    for name, (mw, h_ren) in debris_mats.items():
        obj = bpy.data.objects[name]
        if obj.animation_data:
            obj.animation_data_clear()
        obj.matrix_world = mw
        # Keep floating rocks visible in bullet-time if they're above floor (`Z > 0.65m`)!
        is_midair = (mw.translation.z > 0.65 and not h_ren)
        obj.hide_viewport = not is_midair
        obj.hide_render = not is_midair

    # Hide early warning grit & smoke wisps that aren't needed in freeze card
    for obj in list(bpy.data.objects):
        if obj.name.startswith("FX_EarlyCeilingGrit"):
            obj.hide_viewport = True
            obj.hide_render = True

    # 3. Freeze Lao Zhou at exact S04 f=300 pose (shift NLA strips by -299 so f=1..42 evaluates f=300!)
    arm = bpy.data.objects.get("LaoZhou_Armature")
    if arm:
        ae = arm.evaluated_get(deps)
        arm_loc = ae.location.copy()
        arm_rot = ae.rotation_euler.copy()
        if arm.animation_data:
            arm.animation_data.action = None
            for tr in arm.animation_data.nla_tracks:
                for st in tr.strips:
                    st.frame_start -= 299.0
                    st.frame_end -= 299.0
                    st.extrapolation = 'HOLD_FORWARD'
        arm.location = arm_loc
        arm.rotation_euler = arm_rot

    # 4. Freeze eyeball shader at maximum climactic blaze (`Value=1.0, Sat=1.0, Glow=2.65`)
    eye_mat = bpy.data.materials.get("EoW_Eyeball_YellowGreen_Mat")
    if eye_mat and eye_mat.node_tree:
        nt = eye_mat.node_tree
        if nt.animation_data:
            nt.animation_data_clear()
        hsv = nt.nodes.get("S04_EyeCamoDimmer")
        if hsv:
            hsv.inputs["Saturation"].default_value = 1.0
            hsv.inputs["Value"].default_value = 1.0
        val_n = nt.nodes.get("EoW_Eye_Awake_Glow")
        if val_n:
            val_n.outputs[0].default_value = 2.65

    # Freeze S04 lights at exact f=300 energy values
    for lname in ("Cavern_DeepBounce_0", "Cavern_DeepBounce_1", "Boss_S04_DramaticRim", "Boss_S04_MawGlow", "Cam_Headlamp_Spot"):
        lo = bpy.data.objects.get(lname)
        if lo and lo.type == 'LIGHT':
            le = lo.evaluated_get(deps)
            en_val = le.data.energy
            if lo.data.animation_data:
                lo.data.animation_data_clear()
            lo.data.energy = en_val

    return rig, s04_end_rig_loc, s04_end_rig_rot, stacked_tail_objs


def add_cam_plane(name, col, parent_cam, dist, lens_mm, mat, scale_mult=1.0):
    """Create a 16:9 plane strictly filling `parent_cam`'s view frustum at local `-Z = dist`."""
    w = dist * (36.0 / lens_mm) * scale_mult
    h = w * (9.0 / 16.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.active_object
    pl.name = name
    pl.scale = (w, h, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(mat)
    su.link_exclusive(pl, col)
    pl.parent = parent_cam
    pl.location = (0.0, 0.0, -dist)
    pl.rotation_euler = (0.0, 0.0, 0.0)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False
    return pl


def main():
    print("=== Building Shot 05: S05 潜水员戴夫式 3D 实拍定格警示黄卡 (Frames 1..42 @ 30fps) ===")
    bpy.ops.wm.open_mainfile(filepath=S04_BLEND)
    scene = bpy.context.scene

    # 1. Freeze ENTIRE Shot 04 world at exact `f=300` roaring peak!
    rig, s04_loc, s04_rot, stacked_tail_objs = freeze_s04_world_at_frame300(scene)
    cam_16 = bpy.data.objects["MINECAM_07_16x9"]
    cam_9 = bpy.data.objects["MINECAM_07_9x16_Douyin"]
    col_s05 = su.ensure_col("08_S05_BossCard_FX")

    scene.frame_start = 1
    scene.frame_end = 42

    # 2. Identify live-cavern objects to HIDE during the stylized hazard-yellow freeze (`f=3..40`)
    #    Keep ONLY the visible spaced 3D Eater of Worlds + mid-air frozen roar pebbles against the yellow poster!
    eow_col = bpy.data.collections.get("07_Boss_EaterOfWorlds")
    eow_objs = set(eow_col.objects) if eow_col else set()

    cavern_toggle_objs = list(stacked_tail_objs)
    for obj in bpy.data.objects:
        if obj in eow_objs:
            continue
        if obj.name.startswith(("MINECAM_", "Cam_Headlamp", "FX_RoarDebris_", "Boss_S04_MawGlow", "FX_BossRoarMist")):
            continue
        if obj.type in ('MESH', 'LIGHT', 'CURVE') and not obj.hide_render:
            cavern_toggle_objs.append(obj)

    # Keyframe cavern visibility: ON at f=1..2 -> OFF during yellow poster f=3..40 -> ON at f=41..42 (unfreeze!)
    for obj in cavern_toggle_objs:
        su.keyframe_vis(obj, 1, True, recursive=False)
        su.keyframe_vis(obj, 3, False, recursive=False)
        su.keyframe_vis(obj, 41, True, recursive=False)

    # Also animate `Mine_DustHaze_Volume` density: normal at f=1..2 -> 0.0 during crisp yellow poster f=3..40 -> back at f=41!
    dust_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if dust_mat and dust_mat.node_tree:
        vol_n = su.find_node(dust_mat.node_tree, 'VOLUME_SCATTER')
        if vol_n:
            orig_d = vol_n.inputs["Density"].default_value
            for f, dv in [(1, orig_d), (2, orig_d), (3, 0.0), (40, 0.0), (41, orig_d), (42, orig_d)]:
                vol_n.inputs["Density"].default_value = dv
                vol_n.inputs["Density"].keyframe_insert(data_path="default_value", frame=f)

    # 3. Create Graphic Poster Layers parented cleanly to `MINECAM_07_16x9`!
    lens_mm = cam_16.data.lens  # Exact 22.0mm match to S04!
    mat_bg = make_packed_emission_mat(
        "S05_HazardYellowBG_Mat",
        os.path.join(CARD_TEX_DIR, "s05_hazard_yellow_bg.png"),
        strength=1.32, use_alpha=False,
    )
    mat_hud = make_packed_emission_mat(
        "S05_BossTitleOverlay_Mat",
        os.path.join(CARD_TEX_DIR, "s05_boss_title_overlay.png"),
        strength=1.18, use_alpha=True,
    )
    mat_flash, mix_flash = make_flash_mat("S05_SnapFlash_Mat")

    # (a) Hazard-yellow poster backdrop at local `-Z = 28.0m` (safely BEHIND all 72 boss segments!)
    pl_bg = add_cam_plane("S05_YellowBackdrop", col_s05, cam_16, dist=28.0, lens_mm=lens_mm, mat=mat_bg, scale_mult=1.08)
    # (b) Foreground transparent title + hazard caution stripes at local `-Z = 0.36m` (cleanly IN FRONT of 3D boss!)
    pl_hud = add_cam_plane("S05_TitleOverlay", col_s05, cam_16, dist=0.36, lens_mm=lens_mm, mat=mat_hud, scale_mult=1.0)
    # (c) Full-screen white-yellow impact flash plane at local `-Z = 0.25m`
    pl_flash = add_cam_plane("S05_SnapFlash", col_s05, cam_16, dist=0.25, lens_mm=lens_mm, mat=mat_flash, scale_mult=1.10)

    for pl in (pl_bg, pl_hud):
        su.keyframe_vis(pl, 1, False, recursive=False)
        su.keyframe_vis(pl, 3, True, recursive=False)
        su.keyframe_vis(pl, 41, False, recursive=False)

    # Animate impact flash (f=2 snap IN, f=40 VHS tear OUT!)
    su.keyframe_vis(pl_flash, 1, False, recursive=False)
    su.keyframe_vis(pl_flash, 2, True, recursive=False)
    su.keyframe_vis(pl_flash, 5, False, recursive=False)
    su.keyframe_vis(pl_flash, 39, True, recursive=False)
    su.keyframe_vis(pl_flash, 42, False, recursive=False)
    for f, fac in [(1, 0.0), (2, 0.88), (3, 0.45), (4, 0.0), (39, 0.0), (40, 0.78), (41, 0.25), (42, 0.0)]:
        mix_flash.inputs["Fac"].default_value = fac
        mix_flash.inputs["Fac"].keyframe_insert(data_path="default_value", frame=f)

    # Animate `S05_TitleOverlay` Dave-the-Diver SLAM-IN bounce (`f=3..7`) + subtle VHS glitch jolt (`f=40`)!
    hud_kfs = [
        (3,  (0.0, 0.0, -0.36), (1.28, 1.28, 1.0), -2.5),  # Oversized slam impact!
        (5,  (0.0, 0.0, -0.36), (0.985, 0.985, 1.0), 0.4), # Crisp punch overshoot
        (7,  (0.0, 0.0, -0.36), (1.00, 1.00, 1.0),  0.0),  # Locked crisp!
        (38, (0.0, 0.0, -0.36), (1.015, 1.015, 1.0), 0.0), # Subtle slow pressure creep
        (40, (0.038, -0.008, -0.36), (1.04, 1.04, 1.0), 1.8), # VHS horizontal tear exit!
    ]
    for f, loc, sc, rz in hud_kfs:
        pl_hud.location = loc
        pl_hud.scale = sc
        pl_hud.rotation_euler = (0.0, 0.0, math.radians(rz))
        pl_hud.keyframe_insert(data_path="location", frame=f)
        pl_hud.keyframe_insert(data_path="scale", frame=f)
        pl_hud.keyframe_insert(data_path="rotation_euler", frame=f)

    # 4. High-Contrast Comic Poster 3-Point Lighting on the Frozen 3D Roaring Boss (`f=3..40` ONLY!)
    #    Makes every dark purple chitin plate, pale fluted bone mandible, acid-green maw, and 356 eyeballs POP
    #    against the blazing hazard-yellow poster backdrop!
    poster_lights = [
        ("S05_BossKeyLight",   ( -2.8,  7.5,  4.4), (1.00, 0.96, 0.86), 1650.0, 2.6),  # Rich contrast comic key light!
        ("S05_BossYellowRim",  (  4.5, 13.8,  4.8), (1.00, 0.82, 0.22), 2600.0, 2.2),  # Golden rim echoing yellow BG!
        ("S05_BossVioletFill", ( -3.5, 12.8,  1.2), (0.58, 0.34, 0.98),  850.0, 2.2),  # Deep corruption purple shadow fill!
    ]
    for lname, loc, col_rgb, en, soft in poster_lights:
        ld = bpy.data.lights.new(lname, type='POINT')
        ld.color = col_rgb
        ld.energy = en
        ld.shadow_soft_size = soft
        ld.use_shadow = False
        lo = bpy.data.objects.new(lname, ld)
        col_s05.objects.link(lo)
        lo.location = loc
        su.keyframe_vis(lo, 1, False, recursive=False)
        su.keyframe_vis(lo, 3, True, recursive=False)
        su.keyframe_vis(lo, 41, False, recursive=False)

    # Boost toxic acid-green Maw Glow during poster freeze so the roaring throat glows fiercely!
    maw_lo = bpy.data.objects.get("Boss_S04_MawGlow")
    if maw_lo and maw_lo.type == 'LIGHT':
        orig_maw = maw_lo.data.energy
        for f, en in [(1, orig_maw), (2, orig_maw), (3, 280.0), (40, 280.0), (41, orig_maw), (42, orig_maw)]:
            maw_lo.data.energy = en
            maw_lo.data.keyframe_insert(data_path="energy", frame=f)

    # 5. Camera Choreography:
    #    - f=1..2  : Exact S04 f=300 transform (seamless zero-jump transition!)
    #    - f=3..39 : SLAM-IN closer & pan LEFT so the frozen 3D roaring Eater of Worlds sits cleanly on the
    #                RIGHT-CENTER (~65% X) leaving the LEFT half wide open for bold `世界吞噬怪` typography!
    #                Gentle 3D bullet-time creep-in + subtle orbital arc + energetic bass tremor!
    #    - f=41..42: Snap back cleanly to exact S04 f=300 live framing ready for S06 180° turn & sprint!
    if rig.animation_data:
        rig.animation_data_clear()

    # Focus crisp across ENTIRE depth during yellow poster (`f/64`), restore `f/2.6` at f=1..2 and f=41..42!
    for cam in (cam_16, cam_9):
        if cam.data.animation_data:
            cam.data.animation_data_clear()
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = 4.90
        for f, fstop in [(1, 2.6), (2, 2.6), (3, 64.0), (40, 64.0), (41, 2.6), (42, 2.6)]:
            cam.data.dof.aperture_fstop = fstop
            cam.data.dof.keyframe_insert(data_path="aperture_fstop", frame=f)

    # Target slightly LEFT of boss head `(0.03, 10.98, 2.24)` -> aiming at `(-1.35, 11.2, 2.45)` pushes the
    # colossal roaring 3D boss cleanly onto the RIGHT 55% of the frame, just like `ref_04`!
    pose_card_start_loc = Vector((0.35, 6.95, 1.55))
    pose_card_start_rot = su.aim_euler(pose_card_start_loc, (-1.28, 11.30, 2.52), roll_deg=-2.2)

    pose_card_end_loc = Vector((0.52, 7.28, 1.62))
    pose_card_end_rot = su.aim_euler(pose_card_end_loc, (-1.18, 11.25, 2.50), roll_deg=-1.2)

    # Set exact f=1..2 & f=41..42 S04 poses
    for f in (1, 2, 41, 42):
        rig.location = s04_loc
        rig.rotation_euler = s04_rot
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)

    # Bake crisp bullet-time 3D parallax creep + low-frequency bass tremble across f=3..40!
    rng = random.Random(505)
    q0 = pose_card_start_rot.to_quaternion()
    q1 = pose_card_end_rot.to_quaternion()
    for f in range(3, 41):
        u = (f - 3) / 37.0
        loc = pose_card_start_loc.lerp(pose_card_end_loc, u)
        rot = q0.slerp(q1, u).to_euler('XYZ')

        # Initial punch recoil (f=3..6) + continuous low-frequency roar-bass vibrate (f=7..39)
        impact = max(0.0, 1.0 - (f - 3) / 4.0)
        amp_p = 0.008 + 0.045 * impact
        amp_r = 0.30 + 1.80 * impact
        t = f / 30.0
        loc.x += math.sin(t * 95.0) * amp_p
        loc.z += math.cos(t * 112.0) * amp_p
        rot.x += math.radians(math.sin(t * 88.0) * amp_r)
        rot.z += math.radians(math.cos(t * 102.0) * amp_r)

        if f == 40:
            # 1-frame VHS snap-jolt right before unfreezing!
            loc.x -= 0.14
            rot.y += math.radians(3.5)

        rig.location = loc
        rig.rotation_euler = rot
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)

    # Make f=2 -> f=3 and f=40 -> f=41 CONSTANT snap cuts so the camera never interpolates across the flash!
    if rig.animation_data and rig.animation_data.action:
        act = rig.animation_data.action
        fcurves = []
        if hasattr(act, "layers") and act.layers:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        fcurves.extend(bag.fcurves)
        elif hasattr(act, "fcurves"):
            fcurves = list(act.fcurves)
        for fc in fcurves:
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in (2, 40):
                    kp.interpolation = 'CONSTANT'

    su.configure_shot_viewport(scene)
    scene.frame_set(18)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Ultra-fast draft preview of ALL key frames (f=1 live S04 match -> f=2 flash -> f=4 slam -> f=20 hold -> f=40 glitch -> f=42 unfreeze!)
    check_fs = [1, 20, 42]
    su.render_check_frames(scene, check_fs, prefix="s05_v3")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 05 (V3) Complete! ===")


if __name__ == "__main__":
    main()
