#!/usr/bin/env python3
"""
Shot 03 Builder: S03 — 复古终端三重告警（0:10.5–0:15.5 / 150 frames @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

Continuity from S02:
  - Picks up right at the breach threshold (`cam=(-0.30, 5.40, 1.44)`, Lao Zhou standing beside us at `(+0.66, 6.20)`),
    with lingering mild subterranean tremor (`f=1..38`), smoking shattered Shadow Orb, and S01's dropped pickaxe.
  - LEFT FOREGROUND (sharp DoF `0.35m`): Real 3D rugged 1998 military-green handheld anomaly terminal
    (`FieldTerminalRoot` with beveled rubber bumpers, stub antenna, tactile keypad, blinking red alert LED,
    and subtle green->purple screen glow) held in our REAL extracted sculpted left leather-gloved hand!
    - `f=  1.. 16`: Briskly lifted from lower-left into foreground left half of frame.
    - `f= 16.. 63`: Stage 1 phosphor-green dot-matrix screen (`#01 寒意` + `#02 尖叫` + scanning `#03`, `2.5Hz` red LED).
    - `f= 64.. 68`: 5-frame electric violet-green glitch tear (`term_screen_s2_glitch.png`) + handheld shock jolt!
    - `f= 69..128`: Stage 3 official Terraria purple critical alert: **`世界吞噬怪苏醒了！`** + `BIO_SIGNALS: 72` + `6Hz` frenzied red LED!
    - `f=128..140`: Terminal yanked sharply down-left out of frame as focus snaps to `3.8m` onto Lao Zhou deep in the dark cavern!
  - RIGHT BACKGROUND (cinematic shallow DoF bokeh -> sharp at end):
    - While you read the terminal, Lao Zhou walks step-by-step (1:1 zero-foot-slide `06_S02_Mine_Walk` + slight stoop)
      past the glowing shattered Shadow Orb deeper into the pitch-black corruption cavern (`Y=6.20 -> 8.85`),
      freezing at `f=102..150` with his cold-white headlamp piercing the dark tunnel ahead (direct bridge to S04!).
"""

import math
import os
import sys
import bmesh
import bpy
from mathutils import Vector, Euler, Matrix

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su

OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot03_terminal_alert.blend")
TERM_TEX_DIR = os.path.join(su.EP_DIR, "assets", "props", "terminal")


def add_cautious_stoop_overlay(arm, frame_start=1, frame_end=150):
    """Consistent subtle cautious waist stoop matching S02."""
    act_name = "S03_CautiousStoop_Add"
    if act_name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[act_name])
    act = bpy.data.actions.new(act_name)
    act.use_fake_user = True
    orig_use_nla = arm.animation_data.use_nla
    orig_act = arm.animation_data.action
    arm.animation_data.use_nla = False
    arm.animation_data.action = act

    bone_pitches = {
        "mixamorig:Spine":  math.radians(5.5),
        "mixamorig:Spine1": math.radians(5.5),
        "mixamorig:Spine2": math.radians(4.5),
        "mixamorig:Neck":   math.radians(-9.0),
    }
    for bname, ang in bone_pitches.items():
        pb = arm.pose.bones.get(bname)
        if not pb:
            continue
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Euler((ang, 0.0, 0.0), 'XYZ').to_quaternion()
        pb.keyframe_insert(data_path="rotation_quaternion", frame=1)
        pb.keyframe_insert(data_path="rotation_quaternion", frame=10)

    arm.animation_data.action = orig_act
    arm.animation_data.use_nla = orig_use_nla

    tr = arm.animation_data.nla_tracks.new()
    tr.name = "Overlay_Cautious_Stoop"
    st = tr.strips.new("CautiousStoop", frame_start, act)
    st.action_frame_start = 1.0
    st.action_frame_end = 10.0
    st.scale = (frame_end - frame_start) / 9.0
    if hasattr(act, "slots") and len(act.slots) > 0:
        st.action_slot = act.slots[0]
    st.blend_type = 'ADD'
    st.extrapolation = 'HOLD'
    st.use_auto_blend = False
    st.blend_in = 0.0
    st.blend_out = 0.0
    for bname in bone_pitches:
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)


def set_linear_loc_between(obj, f_start, f_end):
    if not obj.animation_data or not obj.animation_data.action:
        return
    act = obj.animation_data.action
    fcurves = []
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcurves.extend(bag.fcurves)
    elif hasattr(act, "fcurves"):
        fcurves = list(act.fcurves)
    for fc in fcurves:
        if fc.data_path == "location":
            for kp in fc.keyframe_points:
                if f_start <= kp.co.x <= f_end:
                    kp.interpolation = 'LINEAR'


def make_image_emission_mat(name, img_path, strength=2.6):
    """Pure glare-free emission screen shader with packed PNG image (100% readable Chinese LCD text!)."""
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
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def extract_fp_left_hand_for_terminal(scene, arm, col_fx, term_root):
    """
    Extract Lao Zhou's REAL high-poly sculpted LEFT forearm & leather-gloved hand from `LaoZhou_Body`
    and position it cleanly gripping the lower-left bezel of `FieldTerminalRoot`!
    """
    body = bpy.data.objects.get("LaoZhou_Body")
    if not body:
        return None

    scene.frame_set(1)
    deps = bpy.context.evaluated_depsgraph_get()
    ae = arm.evaluated_get(deps)
    be = body.evaluated_get(deps)

    mw_a = ae.matrix_world
    p_wr = mw_a @ ae.pose.bones["mixamorig:LeftHand"].head
    p_mid = mw_a @ ae.pose.bones["mixamorig:LeftHandMiddle1"].head
    p_idx = mw_a @ ae.pose.bones["mixamorig:LeftHandIndex1"].head
    p_pnk = mw_a @ ae.pose.bones["mixamorig:LeftHandPinky1"].head

    # Orthonormal wrist-local frame for LEFT hand:
    #   +Y = wrist -> fingertips
    #   +X = pinky -> index (rightward toward terminal face when viewing thumb/inner side)
    #   +Z = palm/back normal
    y_ax = (p_mid - p_wr).normalized()
    x_raw = (p_idx - p_pnk).normalized()
    z_ax = x_raw.cross(y_ax).normalized()
    x_ax = y_ax.cross(z_ax).normalized()
    basis_inv = Matrix((x_ax, y_ax, z_ax))

    keep_vgs = {
        g.index for g in body.vertex_groups
        if g.name == "mixamorig:LeftForeArm" or g.name.startswith("mixamorig:LeftHand")
    }
    eval_mesh = be.to_mesh()
    mw_b = be.matrix_world
    keep_verts = {
        v.index for v in eval_mesh.vertices
        if sum(g.weight for g in v.groups if g.group in keep_vgs) > 0.35
    }

    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    del_faces = [f for f in bm.faces if not all(v.index in keep_verts for v in f.verts)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    stray = [v for v in bm.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context='VERTS')

    for v in bm.verts:
        v.co = basis_inv @ ((mw_b @ v.co) - p_wr)
    bm.normal_update()

    hand_me = bpy.data.meshes.new("FP_LeftHand_HoldTerminal_Mesh")
    bm.to_mesh(hand_me)
    bm.free()
    be.to_mesh_clear()

    for mat in body.data.materials:
        hand_me.materials.append(mat)
    for p in hand_me.polygons:
        p.use_smooth = True

    hand_obj = bpy.data.objects.new("FP_LeftHand_HoldTerminal", hand_me)
    col_fx.objects.link(hand_obj)
    hand_obj.parent = term_root
    # Grip the lower-left chassis naturally: 4 fingers wrap BEHIND the -Z back of the terminal to support its weight,
    # thumb & inner palm cradle the front-left rubber side grip, dark miner sleeve exits cleanly down-left!
    hand_obj.location = (-0.086, -0.082, -0.036)
    hand_obj.rotation_euler = (math.radians(-18), math.radians(-58), math.radians(-22))
    print(f"  [FP LEFT HAND] Extracted {len(hand_me.polygons)} polys from LaoZhou_Body left forearm & glove!")
    return hand_obj


def build_field_terminal(scene, arm, col_fx, cam_rig):
    """
    Build 1998 rugged military-green handheld anomaly monitor (`FieldTerminalRoot`, series signature prop!)
    with 3 swappable high-res packed Chinese LCD screen textures, blinking red alert LED, screen spill glow,
    and real extracted gloved left hand gripping the chassis.
    """
    root = bpy.data.objects.new("FieldTerminalRoot", None)
    col_fx.objects.link(root)
    root.parent = cam_rig

    # Materials (matte olive military plastic, dark rubber bumpers, charcoal metal bezel, glowing alert LED)
    mat_body = su.make_emissive_mat("Term_MilitaryGreen_Mat", (0.095, 0.125, 0.082, 1.0), (0, 0, 0, 1), 0.0, roughness=0.72)
    mat_rub  = su.make_emissive_mat("Term_Rubber_Mat",        (0.025, 0.028, 0.028, 1.0), (0, 0, 0, 1), 0.0, roughness=0.88)
    mat_bez  = su.make_emissive_mat("Term_DarkBezel_Mat",     (0.042, 0.048, 0.044, 1.0), (0, 0, 0, 1), 0.0, roughness=0.55)
    mat_key  = su.make_emissive_mat("Term_Keypad_Mat",        (0.065, 0.072, 0.065, 1.0), (0, 0, 0, 1), 0.0, roughness=0.78)
    mat_warn = su.make_emissive_mat("Term_AmberBtn_Mat",      (0.55,  0.34,  0.04,  1.0), (0.35, 0.18, 0.02, 1.0), 0.3, roughness=0.55)

    # Red alert LED material with animated emission strength!
    mat_led = bpy.data.materials.new("Term_AlertLED_Mat")
    bsdf_led = su.find_node(mat_led.node_tree, 'BSDF_PRINCIPLED')
    bsdf_led.inputs["Base Color"].default_value = (0.75, 0.03, 0.03, 1.0)
    bsdf_led.inputs["Roughness"].default_value = 0.22
    bsdf_led.inputs["Emission Color"].default_value = (1.0, 0.05, 0.04, 1.0)
    bsdf_led.inputs["Emission Strength"].default_value = 0.0

    def _add_box(name, loc, scale, mat, bevel=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = name
        o.scale = scale
        bpy.ops.object.transform_apply(scale=True)
        if bevel > 0:
            mod = o.modifiers.new("Bevel", 'BEVEL')
            mod.width = bevel
            mod.segments = 2
            bpy.ops.object.modifier_apply(modifier=mod.name)
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(mat)
        su.link_exclusive(o, col_fx)
        o.parent = root
        o.location = loc
        return o

    # Main military-green ruggedized body (W=0.168m, H=0.225m, D=0.034m; front face at +Z = +0.017m facing camera!)
    _add_box("Term_Chassis", (0.0, 0.0, 0.0), (0.168, 0.225, 0.034), mat_body, bevel=0.005)
    # Recessed dark screen bezel surround (upper half)
    _add_box("Term_ScreenBezel", (0.0, 0.030, 0.0165), (0.146, 0.116, 0.006), mat_bez, bevel=0.002)
    # 4 corner black rubber shock bumpers
    for sx in (-1, 1):
        for sy in (-1, 1):
            _add_box(f"Term_Bumper_{sx:+d}_{sy:+d}", (sx * 0.080, sy * 0.106, 0.0), (0.022, 0.028, 0.040), mat_rub, bevel=0.003)
    # Side rubber grip ribs
    for sx in (-1, 1):
        _add_box(f"Term_SideGrip_{sx:+d}", (sx * 0.086, -0.02, 0.0), (0.008, 0.12, 0.026), mat_rub, bevel=0.002)

    # Top-left stub coiled radio antenna
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0065, depth=0.088, location=(0, 0, 0))
    ant = bpy.context.active_object
    ant.name = "Term_Antenna"
    ant.data.materials.append(mat_rub)
    su.link_exclusive(ant, col_fx)
    ant.parent = root
    ant.location = (-0.056, 0.152, -0.002)
    ant.rotation_euler = (math.radians(90), 0.0, 0.0)

    # Top-right recessed glowing red Alert LED dome + shadowless red pulse light
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.0062, location=(0, 0, 0))
    led = bpy.context.active_object
    led.name = "Term_AlertLED"
    for p in led.data.polygons:
        p.use_smooth = True
    led.data.materials.append(mat_led)
    su.link_exclusive(led, col_fx)
    led.parent = root
    led.location = (0.058, 0.098, 0.0185)

    ld_led = bpy.data.lights.new("Term_LED_Light", type='POINT')
    ld_led.color = (1.0, 0.06, 0.04)
    ld_led.energy = 0.0
    ld_led.shadow_soft_size = 0.015
    ld_led.use_shadow = False
    lo_led = bpy.data.objects.new("Term_LED_Light", ld_led)
    col_fx.objects.link(lo_led)
    lo_led.parent = root
    lo_led.location = (0.058, 0.098, 0.032)

    # Lower keypad: 3 rows x 4 cols dark tactile keys + 1 amber emergency button
    for row in range(3):
        for col_i in range(4):
            kx = -0.046 + col_i * 0.0305
            ky = -0.044 - row * 0.021
            km = mat_warn if (row == 0 and col_i == 3) else mat_key
            _add_box(f"Term_Key_{row}_{col_i}", (kx, ky, 0.0185), (0.022, 0.013, 0.006), km, bevel=0.0012)

    # 3 Swappable 4:3 High-Res LCD Screen Planes (`0.136m x 0.102m`) facing +Z cleanly toward camera!
    # (Tier 2 Fix: Crisp non-blooming emission strengths so mobile Chinese text never blurs!)
    screen_specs = [
        ("Term_Screen_S1_Scan",   os.path.join(TERM_TEX_DIR, "term_screen_s1_scan.png"),   1.38, 1,  63, 0.0201),
        ("Term_Screen_S2_Glitch", os.path.join(TERM_TEX_DIR, "term_screen_s2_glitch.png"), 1.95, 64, 68, 0.0203),
        ("Term_Screen_S3_Awoke",  os.path.join(TERM_TEX_DIR, "term_screen_s3_awoke.png"),  1.48, 69, 150, 0.0205),
    ]
    for sname, spath, em_str, f_on, f_off, z_off in screen_specs:
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
        pl = bpy.context.active_object
        pl.name = sname
        pl.scale = (0.136, 0.102, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        pl.data.materials.append(make_image_emission_mat(f"{sname}_Mat", spath, strength=em_str))
        su.link_exclusive(pl, col_fx)
        pl.parent = root
        pl.location = (0.0, 0.030, z_off)
        pl.rotation_euler = (0.0, 0.0, 0.0)
        # Keyframe exact screen stage swap (CONSTANT; NEVER overwrite with recursive root vis!)
        if f_on > 1:
            su.keyframe_vis(pl, 1, False, recursive=False)
        su.keyframe_vis(pl, f_on, True, recursive=False)
        if f_off < 150:
            su.keyframe_vis(pl, f_off + 1, False, recursive=False)

    # Subtle shadowless screen spill light illuminating bezel & gloved hand (shifts phosphor-green -> violet at f=65!)
    ld_scr = bpy.data.lights.new("Term_ScreenGlow", type='POINT')
    ld_scr.color = (0.22, 1.0, 0.45)
    ld_scr.energy = 1.6
    ld_scr.shadow_soft_size = 0.06
    ld_scr.use_shadow = False
    lo_scr = bpy.data.objects.new("Term_ScreenGlow", ld_scr)
    col_fx.objects.link(lo_scr)
    lo_scr.parent = root
    lo_scr.location = (0.0, 0.030, 0.065)

    for f, col_rgb, en in [
        (1,  (0.22, 1.0,  0.45), 1.5),
        (63, (0.22, 1.0,  0.45), 1.5),
        (66, (0.85, 0.35, 1.0 ), 2.8),
        (69, (0.72, 0.24, 1.0 ), 2.0),
        (150,(0.72, 0.24, 1.0 ), 2.0),
    ]:
        ld_scr.color = col_rgb
        ld_scr.energy = en
        ld_scr.keyframe_insert(data_path="color", frame=f)
        ld_scr.keyframe_insert(data_path="energy", frame=f)

    # Animate Red Alert LED: 2.5Hz urgent blink in Stage 1 (f=1..63), FRENZIED 6Hz strobe in Stage 3 (f=64..150)!
    for f in range(1, 151):
        if f < 64:
            on = ((f // 6) % 2 == 0)
            led_e = 28.0 if on else 0.4
            pt_e = 1.4 if on else 0.0
        else:
            on = ((f // 3) % 2 == 0)
            led_e = 48.0 if on else 0.8
            pt_e = 2.6 if on else 0.0
        bsdf_led.inputs["Emission Strength"].default_value = led_e
        bsdf_led.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=f)
        ld_led.energy = pt_e
        ld_led.keyframe_insert(data_path="energy", frame=f)

    # Attach real sculpted left gloved hand gripping the terminal!
    extract_fp_left_hand_for_terminal(scene, arm, col_fx, root)

    # Animate FieldTerminalRoot in camera local space (+X right, +Y up, -Z forward):
    #   (CRITICAL: do NOT call recursive keyframe_vis(root, 1, True) — it would overwrite S1/S2/S3 screen planes!
    #    Terminal moves cleanly off-screen at f=139, and we hide all children only at f=142 after it exits frame.)
    for ch in root.children_recursive:
        if not ch.name.startswith("Term_Screen_"):
            su.keyframe_vis(ch, 1, True, recursive=False)
            su.keyframe_vis(ch, 142, False, recursive=False)

    # Tier 2 Fix: Pull terminal ~26% closer & flatter to lens so enlarged official Chinese alerts read effortlessly on mobile!
    base_loc = Vector((-0.064, 0.008, -0.264))
    base_rot = (math.radians(-2.2), math.radians(11.0), math.radians(-1.2))

    term_kfs = [
        (1,   (-0.24, -0.32, -0.29), (-18.0, 22.0,  12.0)),   # Down-left below frame
        (16,  (-0.064,  0.008, -0.264), (-2.2, 11.0, -1.2)),  # Snapped up LARGE & SHARP in left foreground!
        (63,  (-0.062,  0.010, -0.262), (-2.0, 10.5, -1.0)),  # Steady hold reading huge green #01/#02 lines
        (66,  (-0.070,  0.002, -0.254), (-5.2, 13.5, -4.0)),  # Electric glitch jolt!
        (72,  (-0.058,  0.012, -0.252), (-1.8, 10.0, -0.8)),  # Pulling even closer in shock reading "世界吞噬怪苏醒了！"
        (126, (-0.060,  0.008, -0.256), (-2.0, 10.5, -1.0)),  # Frozen half-beat in dread
        (139, (-0.28,  -0.36,  -0.29),  (-24.0, 26.0,  16.0)), # Yanked rapidly down-left out of frame!
    ]
    for f, loc, rdeg in term_kfs:
        root.location = loc
        root.rotation_euler = tuple(math.radians(a) for a in rdeg)
        root.keyframe_insert(data_path="location", frame=f)
        root.keyframe_insert(data_path="rotation_euler", frame=f)

    # Add subtle nervous hand micro-tremor during hold (`f=20..124`, step 4)
    for f in range(20, 125, 4):
        if f in (63, 66, 72):
            continue
        t = f / 30.0
        amp = 0.0018 if f < 64 else 0.0030
        u_zoom = max(0.0, min(1.0, (f - 68) / 8.0))
        z_cur = -0.262 + 0.009 * u_zoom
        root.location = (
            base_loc.x + math.sin(t * 7.3) * amp,
            base_loc.y + math.cos(t * 8.9) * amp,
            z_cur,
        )
        root.rotation_euler = (
            base_rot[0] + math.radians(math.sin(t * 6.4) * 0.7),
            base_rot[1] + math.radians(math.cos(t * 5.7) * 0.8),
            base_rot[2] + math.radians(math.sin(t * 9.1) * 0.6),
        )
        root.keyframe_insert(data_path="location", frame=f)
        root.keyframe_insert(data_path="rotation_euler", frame=f)

    return root


def main():
    print("=== Building Shot 03: S03 复古终端三重告警 (Frames 1..150 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=True, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")

    scene.frame_start = 1
    scene.frame_end = 150

    # 1. Continuity Props from S01/S02: dropped pickaxe + 3 shattered Shadow Orbs + clear right walkway into dark cavern
    orig_pick = bpy.data.objects.get("picke_dirty_01")
    if orig_pick:
        dropped = orig_pick.copy()
        dropped.data = orig_pick.data.copy()
        dropped.animation_data_clear()
        dropped.constraints.clear()
        dropped.parent = None
        dropped.name = "FX_Dropped_Pickaxe"
        su.link_exclusive(dropped, col_fx)
        dropped.location = (0.48, 4.92, 0.055)
        dropped.rotation_euler = (math.radians(88), math.radians(5), math.radians(28))

    # Open clean double-lane stepping clearance past ShadowOrb_03 (`(0.0, 7.25)`) so BOTH cameraman (left) & Lao Zhou (right)
    # walk smoothly through the jagged breach archway into the pitch-black corruption cavern!
    tooth_l = bpy.data.objects.get("Breach_Tooth_06")
    tooth_r = bpy.data.objects.get("Breach_Tooth_08")
    if tooth_l:
        tooth_l.location = (-1.18, 6.74, 0.23)
    if tooth_r:
        tooth_r.location = (1.14, 6.75, 0.23)
    old_l = bpy.data.objects.get("ShadowOrb_01_OldShell_L")
    old_r = bpy.data.objects.get("ShadowOrb_02_OldShell_R")
    if old_l:
        old_l.location = (-0.88, 8.15, 0.22)
    if old_r:
        old_r.location = (1.14, 8.32, 0.22)

    # Scatter extra jagged purple Ebonstone rocks along the deeper cavern floor (Y=8.8..15.5m)
    # so the deep cavern feels rugged, natural, and richly grounded as both walk inside!
    src_deb = bpy.data.objects.get("Breach_FloorDebris_05")
    if src_deb:
        import random
        rng_d = random.Random(309)
        cavern_rocks = [
            (-1.85,  9.2, 0.04, 1.35), (-1.20, 10.6, 0.03, 1.10), (-2.15, 11.8, 0.05, 1.65),
            ( 1.75,  9.6, 0.04, 1.25), ( 1.95, 11.2, 0.05, 1.55), ( 1.40, 12.6, 0.03, 1.15),
            (-0.95, 12.4, 0.03, 0.95), (-1.65, 13.8, 0.06, 1.70), ( 0.85, 13.5, 0.04, 1.20),
            (-0.25, 14.2, 0.04, 1.10), ( 2.25, 14.4, 0.06, 1.80), (-2.40, 14.9, 0.06, 1.75),
        ]
        for idx, (rx, ry, rz, sc) in enumerate(cavern_rocks):
            rk = src_deb.copy()
            rk.name = f"Cavern_DeepRock_{idx:02d}"
            su.link_exclusive(rk, col_fx)
            rk.location = (rx, ry, rz)
            rk.scale = (sc * rng_d.uniform(0.85, 1.25), sc * rng_d.uniform(0.85, 1.25), sc * rng_d.uniform(0.75, 1.15))
            rk.rotation_euler = (rng_d.uniform(-0.2, 0.2), rng_d.uniform(-0.2, 0.2), rng_d.uniform(0, 6.28))

    # Subtle purple orb vapor continuing seamlessly from S02 (hide oversized spore dots so cavern stays dark & ominous!)
    su.spawn_rising_smoke_plume(
        col_fx, "FX_ShadowOrbSmoke",
        origin=(0.0, 7.25, 0.40), frame_start=1, frame_end=150,
        puff_count=4, color=(0.56, 0.16, 0.96), rise_height=1.55,
        base_radius=0.18, em_strength=1.05, seed=403,
    )
    for o in list(col_fx.objects):
        if "Spore_" in o.name:
            o.scale = (0.35, 0.35, 0.35)
            o.hide_viewport = True
            o.hide_render = True

    # 2. BOTH Lao Zhou & Cameraman walk TOGETHER past the breach deeper into the pitch-black corruption cavern!
    #    - f=  1.. 18: Brief turn forward from S02 end pose
    #    - f= 14..122: Natural slow walk deeper into dark cavern (`06_S02_Mine_Walk`, scale=1.25 -> exact 0.03776 m/f lock!)
    #    - f=116..150: Halts dead still inside deep dark cavern (`Y=10.16`) peering forward with headlamp (direct bridge to S04!)
    strips = [
        {
            "action": "Bonus_S02_Look_Around",
            "start": 1, "act_start": 92, "act_end": 135, "repeat": 1.0, "scale": 1.0,
            "blend_in": 0.0, "prop": "none",
        },
        {
            "action": "06_S02_Mine_Walk",
            "start": 14, "act_start": 1, "act_end": 36, "repeat": 3.0, "scale": 1.25,
            "blend_in": 7.0, "prop": "none",
        },
        {
            "action": "Bonus_S02_Look_Around",
            "start": 116, "act_start": 92, "act_end": 135, "repeat": 1.2, "scale": 1.0,
            "blend_in": 8.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)
    add_cautious_stoop_overlay(arm, frame_start=1, frame_end=150)

    # Exact 1:1 foot-stride linear path (`0.03776 m/frame` across f=20..116 -> 96f * 0.03776 = 3.63m!)
    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   (0.66,  6.20, -0.02), 192.0),   # Exact S02 end position beside breach!
        (16,  (0.66,  6.22, -0.02), 184.0),   # Turns forward & begins stepping past the shattered orb
        (20,  (0.64,  6.35, -0.02), 182.0),   # Entering steady zero-slide walk into breach
        (116, (0.48,  9.98, -0.02), 180.0),   # 96f * 0.03776 = 3.63m exact foot-locked walk deep into cavern!
        (124, (0.46, 10.16, -0.02), 180.0),   # Halts smoothly deep inside pitch-black corruption cavern
        (150, (0.46, 10.16, -0.02), 180.0),   # Frozen staring into dark abyss (seamless bridge to S04!)
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
    set_linear_loc_between(arm, 20, 116)

    # Make sure Lao Zhou's headlamp cuts cleanly into the deep dark cavern so background silhouette reads clearly!
    lz_lamp = bpy.data.objects.get("Miner_Headlamp_Spot")
    if lz_lamp and lz_lamp.type == 'LIGHT':
        lz_lamp.data.energy = max(340.0, lz_lamp.data.energy)

    # Subtle lingering mine lamp flicker during residual tremor (f=1..42)
    su.animate_mine_lamp_flicker(frame_start=1, frame_end=42, drop_prob=0.22, min_mult=0.60, max_mult=1.08, seed=31)

    # 3. First-Person MINECAM-07 Rig (Dual 16:9 + 9:16) WALKING INTO THE CAVERN TOGETHER WITH LAO ZHOU!
    #    - Dim cameraman's headlamp gently (`18W`) while reading terminal so zero glare hits the right bezel,
    #      then surge back to `280W` at f=128..140 as you drop the terminal and illuminate the dark abyss ahead!
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=22.0)
    for f, he in [(1, 210.0), (16, 18.0), (126, 18.0), (138, 280.0), (150, 280.0)]:
        cam_lamp.data.energy = he
        cam_lamp.data.keyframe_insert(data_path="energy", frame=f)

    # Enable sharp DoF locked cleanly onto closer terminal (`0.258m`), then snapping to Lao Zhou!
    for cam in (cam_16, cam_9):
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = 3.8
        for f, fd in [(1, 2.2), (16, 0.264), (68, 0.262), (76, 0.252), (126, 0.255), (138, 2.35), (150, 2.40)]:
            cam.data.dof.focus_distance = fd
            cam.data.dof.keyframe_insert(data_path="focus_distance", frame=f)

    # Cameraman walks smoothly from Y=5.40 -> Y=8.15 right THROUGH the breach arch behind/beside Lao Zhou (`~2.1m` spacing)!
    cam_kfs = [
        (1,   (-0.30, 5.40, 1.44), ( 0.24,  7.45, 1.24), -0.2),   # Exact S02 end pose!
        (18,  (-0.30, 5.52, 1.42), ( 0.22,  8.60, 1.15), -0.5),   # Lifting terminal as both start stepping through breach
        (54,  (-0.34, 6.55, 1.42), ( 0.20,  9.85, 1.15), -0.4),   # Passing right through jagged Ebonstone arch past glowing Shadow Orbs!
        (68,  (-0.32, 6.95, 1.41), ( 0.18, 10.40, 1.16), -0.9),   # Micro recoil on electric glitch while stepping inside dark cavern!
        (102, (-0.26, 7.82, 1.42), ( 0.16, 11.40, 1.16), -0.6),   # Deeper inside pitch-black cavern reading "世界吞噬怪苏醒了！"
        (124, (-0.24, 8.15, 1.42), ( 0.18, 11.75, 1.18), -0.5),   # Halting dead still inside cavern, 2.1m behind Lao Zhou!
        (138, (-0.22, 8.18, 1.46), ( 0.44, 11.60, 1.34),  0.6),   # WHIP UP-RIGHT as terminal drops! Sharp lock onto close Lao Zhou inside abyss!
        (150, (-0.22, 8.20, 1.46), ( 0.42, 12.60, 1.34),  0.3),   # Both men inside pitch-black corruption cavern (direct start of S04!)
    ]
    walk_windows = [
        (14, 122, 1.55, 0.024, 0.016, 0.75),  # Gentle natural walking footsteps while reading terminal (text stays crisp!)
    ]
    shake_windows = [
        (1,   36, 0.008, 0.45, 14.5),   # Residual S02 subtle ground tremor fading out
        (64,  72, 0.012, 0.85, 16.0),   # Startled jolt on electric screen glitch!
        (128, 142, 0.014, 1.10, 9.0),   # Quick urgent whip-up movement
    ]
    su.keyframe_cam_track(
        rig, cam_kfs, 1, 150,
        breath_amp=0.007, breath_freq=0.38,
        shake_windows=shake_windows, walk_windows=walk_windows, seed=303,
    )

    # 4. Build 3D Retro Military-Green Terminal (`FieldTerminalRoot`) + Real Left Gloved Hand!
    build_field_terminal(scene, arm, col_fx, rig)

    su.configure_shot_viewport(scene)
    scene.frame_set(96)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    check_fs = [96, 144]
    su.render_check_frames(scene, check_fs, prefix="s03_v5")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)  # Keep all objects deselected & origin dots + floor grid OFF on final save!
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 03 (V5) Complete! ===")


if __name__ == "__main__":
    main()
