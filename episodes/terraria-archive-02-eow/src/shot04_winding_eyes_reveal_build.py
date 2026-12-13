#!/usr/bin/env python3
"""
Shot 04 Builder (V4): S04 — 一镜到底无缝衔接 S03 + 洞顶盘踞复眼 + 垂降现身咆哮（0:15.5–0:25.5 / 300 frames @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

100% True One-Take Continuity from `shot03_terminal_alert.blend` (`f=150` -> `S04 f=1`):
  - EXACT S03 end camera transform (`loc=(-0.2217, 8.2000, 1.4540)`, `rot=(88.532°, -0.344°, -8.289°)`),
    EXACT prime lens (`22.0mm / 18.5mm`), EXACT DoF (`f/2.6`, `focus=2.40m`), EXACT headlamp (`280W / 52°`),
    EXACT cavern bounce lights (`420W / 520W` at `f=1`), EXACT cavern props (`ShadowOrb_01/02`, `Cavern_DeepRock_*`,
    `FX_ShadowOrbSmoke`), AND EXACT Lao Zhou pose (`(0.46, 10.16, -0.02)`, `yaw=180°`, `Bonus_S02_Look_Around f=126`
    + `Overlay_Cautious_Stoop`)!
  - ZERO worm visible in the middle of the cavern at `f=1`! The entire 72-segment Eater of Worlds starts
    **clinging & hunched HIGH UP along the dark cavern ceiling vault (`Z = 5.4..6.35m`, completely ABOVE the `f=1`
    camera frustum!)** so S03 `f=150` -> S04 `f=1` is a 100% seamless one-take cut!

Four escalating horror beats (300 frames = 10.0s):
  1) f=  1.. 45 (Exact S03 One-Take Carryover & Ceiling Grit): Empty dark purple cavern straight ahead. Small ceiling
     pebbles & grit trickle down from ABOVE in front of Lao Zhou -> Lao Zhou tilts his head & headlamp UP onto the roof!
  2) f= 45.. 96 (Camouflaged Ceiling Mass): Cameraman slowly pans UP following Lao Zhou's headlamp beam across the
     ceiling arch (`Z=5.5..6.3m`), revealing a massive dark wet ridged segmented mass hunched across the cavern roof
     (eyes dimmed to dark camouflaged rock blisters — "那顶上是什么……？").
  3) f= 96..195 ("全是眼睛——它在动！！" Ceiling Ignition & Wall Descent): Dozens of yellow-green eyes SNAP OPEN & BLAZE
     along the twisting ceiling S-body glaring straight DOWN at both men (`tilt = +125°..+145°`)! The colossal worm
     uncoils OFF the ceiling, pouring rapidly down the right cavern wall & sweeping across the lower cavern while
     Lao Zhou freezes (`07_S04_Terrified_Eyes`) then stumbles backward (`08_S04_Walk_Backwards`, 1:1 foot-locked!).
  4) f=195..300 (Colossal Upright Cobra Rear-Up & Roar!): The giant head rises upright out of the swirling coils dead-center
     towering `3.7m` clear above crouched 1.75m Lao Zhou in lower-left foreground (ZERO biting!), fluted bone mandibles
     cranking `34°` WIDE OPEN spewing acid-green mist & shaking down rocks, holding climactic roar at `f=292..300`
     for hard-freeze cut into S05 Dave-the-Diver Yellow Boss Card!
"""

import math
import os
import sys
import bpy
from mathutils import Vector, Euler

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su
import prop_eow_v1 as eow

OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot04_winding_eyes_reveal.blend")

# Exact evaluated S03 f=150 camera rig transform for 0.000m / 0.000° true one-take continuity!
S03_END_CAM_LOC = Vector((-0.2217, 8.2000, 1.4540))
S03_END_CAM_ROT = Euler((math.radians(88.532), math.radians(-0.344), math.radians(-8.289)), 'XYZ')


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


def add_stoop_to_lookup_overlay(arm, frame_start=1, frame_end=300):
    """
    Additive spine/neck/head overlay starting on the EXACT `S03 f=150` cautious stoop (`+5.5/+5.5/+4.5/-9.0°`),
    then smoothly pitching Lao Zhou's head & helmet headlamp UPWARD toward the ceiling (`f=26..118`) so his beam
    physically sweeps up onto the camouflaged worm clinging to the cavern roof, and smoothly returning to `0°`
    (`f=122..152`) as the giant worm cascades down to eye level and he retreats!
    """
    act_name = "S04_Stoop_To_LookUp_Add"
    if act_name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[act_name])
    act = bpy.data.actions.new(act_name)
    act.use_fake_user = True

    orig_use_nla = arm.animation_data.use_nla
    orig_act = arm.animation_data.action
    arm.animation_data.use_nla = False
    arm.animation_data.action = act

    # Keyframes: (frame, {bone: pitch_deg})
    # Starts on EXACT S03 f=150 cautious stoop, then yields smoothly to live Boss gaze DAMPED_TRACK constraints!
    pose_schedule = [
        (1,   {"mixamorig:Spine": 5.5, "mixamorig:Spine1":  5.5, "mixamorig:Spine2":  4.5, "mixamorig:Neck":  -9.0, "mixamorig:Head":   0.0}),
        (24,  {"mixamorig:Spine": 5.5, "mixamorig:Spine1":  5.5, "mixamorig:Spine2":  4.5, "mixamorig:Neck":  -9.0, "mixamorig:Head":   0.0}),
        (54,  {"mixamorig:Spine": 1.0, "mixamorig:Spine1":  0.0, "mixamorig:Spine2":  0.0, "mixamorig:Neck":   0.0, "mixamorig:Head":   0.0}),
        (300, {"mixamorig:Spine": 0.0, "mixamorig:Spine1":  0.0, "mixamorig:Spine2":  0.0, "mixamorig:Neck":   0.0, "mixamorig:Head":   0.0}),
    ]
    bones = list(pose_schedule[0][1].keys())
    for fr, bdict in pose_schedule:
        for bname, deg in bdict.items():
            pb = arm.pose.bones.get(bname)
            if not pb:
                continue
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = Euler((math.radians(deg), 0.0, 0.0), 'XYZ').to_quaternion()
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)

    arm.animation_data.action = orig_act
    arm.animation_data.use_nla = orig_use_nla

    tr = arm.animation_data.nla_tracks.new()
    tr.name = "Overlay_Stoop_To_LookUp"
    st = tr.strips.new("StoopToLookUp", frame_start, act)
    st.action_frame_start = float(frame_start)
    st.action_frame_end = float(frame_end)
    st.scale = 1.0
    if hasattr(act, "slots") and len(act.slots) > 0:
        st.action_slot = act.slots[0]
    st.blend_type = 'ADD'
    st.extrapolation = 'HOLD'
    st.use_auto_blend = False
    st.blend_in = 0.0
    st.blend_out = 0.0
    for bname in bones:
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)


def keyframe_worm_slither_timeline(seg_objs, curve_obj, seg_scale, seg_spacing, head_t_keyframes):
    deps = bpy.context.evaluated_depsgraph_get()
    eval_c = curve_obj.evaluated_get(deps)
    me_tmp = eval_c.to_mesh()
    verts = me_tmp.vertices
    curve_len = sum((verts[i + 1].co - verts[i].co).length for i in range(len(verts) - 1))
    eval_c.to_mesh_clear()
    curve_len = max(1.0, curve_len)
    dt_per_seg = (seg_spacing * seg_scale) / curve_len

    for idx, seg in enumerate(seg_objs):
        con = seg.constraints.get("Slither_Path")
        if not con:
            continue
        if seg.animation_data:
            seg.animation_data.action = None
        for f, ht in head_t_keyframes:
            t_val = max(0.0, min(1.0, ht - idx * dt_per_seg))
            con.offset_factor = t_val
            con.keyframe_insert(data_path="offset_factor", frame=f)

    print(f"  [EOW TIMELINE] Keyframed {len(seg_objs)} segs on {curve_len:.1f}m ceiling-to-roar 3D spline (dt/seg={dt_per_seg:.4f})")
    return curve_len


def animate_boss_mandibles_roar(head_obj):
    """Jaw choreography: closed on ceiling -> snaps WIDE OPEN (`34°`) for Beat 4 climactic roar!"""
    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        m_obj = bpy.data.objects.get(f"{head_obj.name}_Mandible_{tag}")
        if not m_obj:
            continue
        if m_obj.animation_data:
            m_obj.animation_data.action = None
        jaw_kfs = [
            (1,   2.0),
            (130, 3.0),
            (185, 9.0),
            (225, 14.0),
            (242, 4.0),    # Brief predatory tension clamp right before roaring!
            (256, 32.0),   # MASSIVE WIDE-OPEN ROAR!
            (272, 26.0),
            (286, 34.0),   # Maximum jaw flare!
            (300, 33.0),   # Hold clean roar freeze for S05 cut-in!
        ]
        for fr, deg in jaw_kfs:
            m_obj.rotation_euler.z = math.radians(-side * deg)
            m_obj.keyframe_insert(data_path="rotation_euler", index=2, frame=fr)


def animate_eyeball_camouflage_to_ignite():
    """
    Upgrade `EoW_Eyeball_YellowGreen_Mat` for terrifying Beat 2 -> Beat 3 reveal:
      - Beat 1–2 (`f=1..92`): Insert a `Hue/Saturation/Value` dimmer (`Value = 0.08`, `Saturation = 0.25`) +
        `EoW_Eye_Awake_Glow = 0.0` so the ceiling eyes camouflage as dark wet purple-black rock blisters!
      - Beat 3 (`f=94..126`): Snap `Value -> 1.0`, `Saturation -> 1.0`, `EoW_Eye_Awake_Glow -> 2.15` as dozens
        of sickly yellow-green eyes blaze wide open staring straight down from the cave roof!
    """
    eye_mat = bpy.data.materials.get("EoW_Eyeball_YellowGreen_Mat")
    if not eye_mat or not eye_mat.node_tree:
        return
    nt = eye_mat.node_tree
    bsdf = su.find_node(nt, 'BSDF_PRINCIPLED')
    val_node = nt.nodes.get("EoW_Eye_Awake_Glow")

    # Insert Hue/Saturation/Value dimmer inline on Principled Base Color so headlamps don't prematurely reveal eyes!
    if bsdf and bsdf.inputs["Base Color"].is_linked:
        orig_link = bsdf.inputs["Base Color"].links[0]
        src_sock = orig_link.from_socket
        nt.links.remove(orig_link)
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.name = "S04_EyeCamoDimmer"
        hsv.inputs["Hue"].default_value = 0.5
        nt.links.new(src_sock, hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
        for f, sat, val in [
            (1,   0.20, 0.06),
            (88,  0.22, 0.07),
            (102, 0.55, 0.35),   # First eerie yellow-green glint on ceiling ("……不对，那是眼睛！")
            (118, 1.00, 1.00),   # FULL EYES WIDE OPEN!!
            (300, 1.00, 1.00),
        ]:
            hsv.inputs["Saturation"].default_value = sat
            hsv.inputs["Value"].default_value = val
            hsv.inputs["Saturation"].keyframe_insert(data_path="default_value", frame=f)
            hsv.inputs["Value"].keyframe_insert(data_path="default_value", frame=f)

    if val_node:
        for f, gv in [
            (1,   0.00),
            (88,  0.00),
            (102, 0.28),
            (118, 1.65),
            (136, 2.15),
            (248, 2.20),
            (262, 2.55),
            (300, 2.50),
        ]:
            val_node.outputs[0].default_value = gv
            val_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)


def blend_cam_start_to_s03_exact(rig, blend_frames=14):
    """
    Guarantee 0.000m / 0.000° visual continuity on `S03 f=150 -> S04 f=1` by smoothly blending
    frames `1..blend_frames` from exact evaluated `S03 f=150` transform into S04's baked camera track!
    """
    scene = bpy.context.scene
    sampled = {}
    for f in range(1, blend_frames + 1):
        scene.frame_set(f)
        sampled[f] = (rig.location.copy(), rig.rotation_euler.copy())
    q_s03 = S03_END_CAM_ROT.to_quaternion()
    for f in range(1, blend_frames + 1):
        u = (f - 1) / float(blend_frames)
        s = u * u * (3.0 - 2.0 * u)
        loc_t, rot_t = sampled[f]
        rig.location = S03_END_CAM_LOC.lerp(loc_t, s)
        rig.rotation_euler = q_s03.slerp(rot_t.to_quaternion(), s).to_euler('XYZ')
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)


def attach_laozhou_boss_gaze_tracking(scene, arm, boss_head_obj, col_fx):
    """
    Keep Lao Zhou's head & helmet headlamp CONTINUOUSLY LOCKED ON THE BOSS from ceiling reveal
    through right-wall descent, floor sweep, and climactic roar (`f=44..300`) — overriding any
    Mixamo head-turn-away while preserving exact S03 continuity at `f=1..22`!
    """
    gaze_tgt = bpy.data.objects.new("S04_BossGaze_Target", None)
    col_fx.objects.link(gaze_tgt)

    # Sample live Boss Head trajectory across f=1..300
    boss_pos = {}
    for f in range(1, 301, 2):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        boss_pos[f] = boss_head_obj.evaluated_get(deps).matrix_world.translation.copy()
    scene.frame_set(300)
    boss_pos[300] = boss_head_obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.copy()

    # Smooth gaze target: S03 straight ahead (1..24) -> ceiling mass (48..92) -> live Boss Head (100..300)!
    p_s03 = Vector((0.46, 13.50, 1.45))
    p_ceil_a = Vector((0.40, 14.10, 6.20))
    for f in sorted(boss_pos.keys()):
        bh = boss_pos[f]
        if f <= 24:
            pt = p_s03
        elif f <= 52:
            u = (f - 24) / 28.0
            s = u * u * (3.0 - 2.0 * u)
            pt = p_s03.lerp(p_ceil_a, s)
        elif f <= 96:
            u = (f - 52) / 44.0
            s = u * u * (3.0 - 2.0 * u)
            pt = p_ceil_a.lerp(bh, s)
        else:
            pt = bh
        gaze_tgt.location = pt
        gaze_tgt.keyframe_insert(data_path="location", frame=f)

    # Apply DAMPED_TRACK (+Z = Lao Zhou's face/headlamp forward!) across Spine2 -> Neck -> Head (post-NLA!)
    track_specs = [
        ("mixamorig:Spine2", 0.24),
        ("mixamorig:Neck",   0.42),
        ("mixamorig:Head",   0.94),
    ]
    for bname, max_inf in track_specs:
        pb = arm.pose.bones.get(bname)
        if not pb:
            continue
        con = pb.constraints.new('DAMPED_TRACK')
        con.name = "Track_EoW_Boss"
        con.target = gaze_tgt
        con.track_axis = 'TRACK_Z'
        for fr, inf in [(1, 0.0), (22, 0.0), (48, max_inf), (300, max_inf)]:
            con.influence = inf
            con.keyframe_insert(data_path="influence", frame=fr)
    print("  [S04 GAZE LOCK] Attached post-NLA DAMPED_TRACK (+Z -> S04_BossGaze_Target) on Spine2/Neck/Head!")
    return gaze_tgt


def main():
    print("=== Building Shot 04 (V4): S04 一镜到底无缝衔接 S03 + 洞顶盘踞复眼 + 垂降咆哮 (Frames 1..300 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=True, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")
    col_eow = su.ensure_col("07_Boss_EaterOfWorlds")

    scene.frame_start = 1
    scene.frame_end = 300

    # 1. EXACT S03 Environment & Prop Continuity (`ShadowOrb`, `Breach_Tooth`, `Cavern_DeepRock`, `FX_ShadowOrbSmoke`, `Pickaxe`)
    orig_pick = bpy.data.objects.get("picke_dirty_01")
    if orig_pick:
        dropped = orig_pick.copy()
        dropped.data = orig_pick.data.copy()
        dropped.animation_data_clear()
        dropped.constraints.clear()
        dropped.parent = None
        dropped.name = "FX_Dropped_Pickaxe"
        su.link_exclusive(dropped, col_fx)
        dropped.location = (0.44, 4.92, 0.055)
        dropped.rotation_euler = (math.radians(88), math.radians(5), math.radians(28))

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

    src_deb = bpy.data.objects.get("Breach_FloorDebris_05")
    if src_deb:
        import random
        rng_d = random.Random(309)
        for idx, (rx, ry, rz, sc) in enumerate([
            (-1.85,  9.2, 0.04, 1.35), (-1.20, 10.6, 0.03, 1.10), (-2.15, 11.8, 0.05, 1.65),
            ( 1.75,  9.6, 0.04, 1.25), ( 1.95, 11.2, 0.05, 1.55), ( 1.40, 12.6, 0.03, 1.15),
            (-0.95, 12.4, 0.03, 0.95), (-1.65, 13.8, 0.06, 1.70), ( 0.85, 13.5, 0.04, 1.20),
            (-0.25, 14.2, 0.04, 1.10), ( 2.25, 14.4, 0.06, 1.80), (-2.40, 14.9, 0.06, 1.75),
        ]):
            rk = src_deb.copy()
            rk.name = f"Cavern_DeepRock_{idx:02d}"
            su.link_exclusive(rk, col_fx)
            rk.location = (rx, ry, rz)
            rk.scale = (sc * rng_d.uniform(0.85, 1.25), sc * rng_d.uniform(0.85, 1.25), sc * rng_d.uniform(0.75, 1.15))
            rk.rotation_euler = (rng_d.uniform(-0.2, 0.2), rng_d.uniform(-0.2, 0.2), rng_d.uniform(0, 6.28))

    su.spawn_rising_smoke_plume(
        col_fx, "FX_ShadowOrbSmoke",
        origin=(0.0, 7.25, 0.40), frame_start=1, frame_end=300,
        puff_count=4, color=(0.56, 0.16, 0.96), rise_height=1.55,
        base_radius=0.18, em_strength=1.05, seed=403,
    )
    for o in list(col_fx.objects):
        if "Spore_" in o.name:
            o.hide_viewport = True
            o.hide_render = True

    # Keep EXACT S03 cavern bounce lights at f=1 (`420W` & `520W`!), then gently deepen contrast as boss reveals
    # so the glowing yellow-green eyes pop dramatically without ANY jump at the S03 -> S04 cut!
    for bname, en_s03, en_mid, en_end in [
        ("Cavern_DeepBounce_0", 420.0, 180.0, 140.0),
        ("Cavern_DeepBounce_1", 520.0, 210.0, 160.0),
    ]:
        lo = bpy.data.objects.get(bname)
        if lo and lo.type == 'LIGHT':
            for f, en in [(1, en_s03), (20, en_s03), (95, en_mid), (240, en_end), (300, en_end)]:
                lo.data.energy = en
                lo.data.keyframe_insert(data_path="energy", frame=f)

    # 2. Build 72-Segment Eater of Worlds CLINGING/HUNCHED HIGH ON THE CAVERN CEILING VAULT (`f=1..105`)!
    #    - `p0..p7` stay strictly at `Z = 5.4..6.35m` (`Y = 8.4..15.8m`), mathematically ABOVE the `f=1` camera
    #      top frustum (`Z_top(14.5)=4.13m`, `Z_top(15.8)=4.68m`) -> 100% INVISIBLE at `f=1` (exact S03 match!).
    #    - `p0 = (-4.8, 8.2, 5.4)` hides the endless rear tail inside the upper-left ceiling rock (`72°` outside FOV!).
    #    - Positive ceiling tilts (`+120°..+145°`) under `Z_UP` roll the 5-eye dorsal surface DOWN-AND-TOWARD CAMERA
    #      so when the headlamps pan UP onto the cave roof, 60+ eyes stare straight DOWN from the ceiling!
    #    - From `f=112..300`, the giant worm UNCOILS OFF THE CEILING down the right cavern wall (`p8..p11`), sweeps
    #      low across the cavern behind Lao Zhou (`p11..p12`), and REARS UPRIGHT dead-center (`p13..p15`, `tilt=0°`)!
    assets = eow.build_eow_master_meshes(eye_awake_glow=0.0)

    s04_curve_pts = [
        # Hidden upper-left wall/ceiling burrow (strictly OUTSIDE f=1 frustum both left & above, hugs inner rock!)
        (-4.6, 10.2, 4.10),   # p0: deep inside left cavern rock wall
        (-4.4, 12.6, 4.55),   # p1: climbing smoothly up the upper-left wall (invisible at f=1!)
        (-3.5, 13.8, 5.45),   # p2: sweeping seamlessly onto upper-left ceiling arch
        # HERO CEILING-CLINGING IRREGULAR S-BODY (hunched flush along cavern roof Z=5.9..6.40m; ABOVE f=1 frame!)
        (-1.8, 14.2, 6.15),   # p3: emerging across upper-left ceiling vault
        (-0.2, 13.6, 6.30),   # p4: clinging hunched along ceiling crown directly overhead!
        ( 1.5, 14.4, 6.38),   # p5: arching irregularly across right ceiling crown
        ( 2.8, 15.1, 6.18),   # p6: curving onto upper-right roof arch (head waits 100% above f=1 frame!)
        # DESCENT OFF THE CEILING DOWN RIGHT WALL & LOW CAVERN SWEEP (Beat 3: f=105..215!)
        ( 3.9, 15.7, 4.55),   # p7: uncoiling off upper-right roof!
        ( 3.8, 15.2, 2.75),   # p8: pouring rapidly down right cavern wall
        ( 1.9, 14.7, 1.50),   # p9: sweeping low-right across wet cavern floor (moving -X!)
        (-1.2, 14.9, 1.75),   # p10: coiling thick across mid-left behind Lao Zhou (moving -X!)
        # COBRA REAR-UP & CLIMACTIC UPRIGHT ROAR (Beat 4: f=215..300! Zero tilt -> 100% LEVEL UPRIGHT HEAD!)
        (-1.4, 13.7, 3.25),   # p11: rearing high like a colossal king cobra
        (-0.25, 12.4, 2.90),  # p12: lunging forward towering above retreating 1.75m Lao Zhou
        ( 0.05, 10.9, 2.20),  # p13: FINAL LEVEL UPRIGHT ROARING HEAD dead-center (3.8m clear of Lao Zhou!)
    ]
    s04_tilts_deg = [
        105, 112, 125,
        138, 145, 135, 118,   # Ceiling drape (+X): positive tilt rolls 5-eye carapace DOWN & TOWARD CAMERA!
        78, -55, -82, -52,    # Right wall descent -> -X low sweep: negative tilt rolls lower-coil eyes TOWARD CAMERA!
        -10, 0, 0,            # Final cobra roar arc: 0° tilt = 100% LEVEL UPRIGHT HEAD!
    ]
    curve_obj = eow.build_coiling_3d_curve("EoW_S04_CeilingToRoarCurve", col_eow, s04_curve_pts, s04_tilts_deg)
    curve_obj.data.twist_mode = 'Z_UP'
    seg_scale = 1.02
    seg_spacing = 0.74
    worm_root, seg_objs = eow.spawn_eow_worm_on_curve(
        "EoW_S04_Boss72", curve_obj, assets, col_eow,
        n_body=70, seg_scale=seg_scale, seg_spacing=seg_spacing,
        start_head_t=0.415, end_head_t=0.996,
        frame_start=1, frame_end=300,
    )

    # Custom 4-beat slither timing:
    #   f=  1.. 96: Clinging dead-still high on the ceiling (`0.415 -> 0.425`, head parked 100% ABOVE f=1 frame!)
    #   f= 96..132: First eerie twitch & slither along ceiling as 60+ eyes snap open (`0.425 -> 0.545`)
    #   f=132..212: Rapid cascading descent down right wall & across floor (`0.545 -> 0.840`)
    #   f=212..272: Violent cobra rear-up lunge straight toward camera (`0.840 -> 0.992`)
    #   f=272..300: Menacing roaring hover hold (`0.992 -> 0.997`) ready for S05 Yellow Boss Card!
    head_t_kfs = [
        (1,   0.415),
        (92,  0.425),
        (114, 0.465),
        (140, 0.575),
        (178, 0.720),
        (215, 0.855),
        (246, 0.950),
        (268, 0.992),
        (300, 0.997),
    ]
    keyframe_worm_slither_timeline(seg_objs, curve_obj, seg_scale, seg_spacing, head_t_kfs)
    animate_boss_mandibles_roar(seg_objs[0])
    animate_eyeball_camouflage_to_ignite()

    # Dynamic Boss Rim & Roar Maw Glow (STRICTLY 0.0W at f=1..95 so S03 continuity is 100% pure!)
    # Placed off to upper-right beside boss (`(1.9, 12.2, 3.6)`) so it sculpts the giant head with ZERO front fog wash!
    ld_rim = bpy.data.lights.new("Boss_S04_DramaticRim", type='POINT')
    ld_rim.color = (0.72, 0.64, 0.96)
    ld_rim.shadow_soft_size = 1.6
    ld_rim.use_shadow = False
    lo_rim = bpy.data.objects.new("Boss_S04_DramaticRim", ld_rim)
    col_fx.objects.link(lo_rim)
    lo_rim.location = (1.9, 12.2, 3.6)
    for f, en in [(1, 0.0), (95, 0.0), (145, 110.0), (240, 210.0), (265, 260.0), (300, 250.0)]:
        ld_rim.energy = en
        ld_rim.keyframe_insert(data_path="energy", frame=f)

    ld_maw = bpy.data.lights.new("Boss_S04_MawGlow", type='POINT')
    ld_maw.color = (0.52, 0.95, 0.16)
    ld_maw.shadow_soft_size = 0.35
    ld_maw.use_shadow = False
    lo_maw = bpy.data.objects.new("Boss_S04_MawGlow", ld_maw)
    col_fx.objects.link(lo_maw)
    lo_maw.location = (0.05, 10.65, 1.98)
    for f, en in [(1, 0.0), (246, 0.0), (258, 95.0), (286, 130.0), (300, 110.0)]:
        ld_maw.energy = en
        ld_maw.keyframe_insert(data_path="energy", frame=f)

    # Acid-green toxic roar mist drifting out of open roaring jaws (`f=250..300`)
    su.spawn_rising_smoke_plume(
        col_fx, "FX_BossRoarMist",
        origin=(0.05, 10.65, 1.85), frame_start=250, frame_end=300,
        puff_count=4, color=(0.45, 0.88, 0.14), rise_height=0.85,
        base_radius=0.18, em_strength=0.55, seed=404,
    )
    for o in list(col_fx.objects):
        if o.name.startswith("FX_BossRoarMist"):
            if "Spore_" in o.name:
                o.hide_viewport = True
                o.hide_render = True
            else:
                su.keyframe_vis(o, 1, False, recursive=False)
                su.keyframe_vis(o, 252, True, recursive=False)

    # Early warning ceiling grit trickling down in front of Lao Zhou (`f=14..55`) motivating BOTH men to look UP!
    su.spawn_falling_pebbles(
        col_fx, "FX_EarlyCeilingGrit", quake_frame=14, frame_end=60,
        x_range=(-0.6, 1.4), y_range=(10.5, 13.2), z_ceil=5.6,
        count=10, seed=401,
    )
    # Climactic roar ceiling rockfall (`f=254..300`)!
    su.spawn_falling_pebbles(
        col_fx, "FX_RoarDebris", quake_frame=254, frame_end=300,
        x_range=(-2.8, 2.8), y_range=(9.0, 14.5), z_ceil=5.8,
        count=22, seed=504,
    )

    # 3. Lao Zhou NLA Choreography (EXACT S03 f=150 pose continuity -> Look UP -> IMMEDIATE 3.0m Panicked Backpedal!)
    #    - f=  1.. 86: Exact S03 pose (`Bonus_S02_Look_Around f=126`) + tilts head/headlamp UP onto ceiling!
    #    - f= 84..116: Brief horrified flinch (`07_S04_Terrified_Eyes`) as ceiling eyes snap blazing open!
    #    - f=112..254: CONTINUOUS 4.6-SECOND PANICKED BACKWARD RETREAT (`08_S04_Walk_Backwards`, `scale=0.72`,
    #                  exact `0.02458 m/f` 1:1 foot-stride lock along aligned heading `yaw=162.5°` -> ZERO foot slide!)
    #    - f=248..300: Stumbles/crouches in terror (`07_S04_Terrified_Eyes`) at breach mouth beneath roaring boss!
    strips = [
        {
            "action": "Bonus_S02_Look_Around",
            "start": 1, "act_start": 126, "act_end": 135, "repeat": 1.0, "scale": 2.0,
            "blend_in": 0.0, "prop": "none",
        },
        {
            "action": "07_S04_Terrified_Eyes",
            "start": 84, "act_start": 1, "act_end": 55, "repeat": 1.0, "scale": 0.85,
            "blend_in": 10.0, "prop": "none",
        },
        {
            "action": "08_S04_Walk_Backwards",
            "start": 112, "act_start": 1, "act_end": 46, "repeat": 4.4, "scale": 0.72,
            "blend_in": 7.0, "prop": "none",
        },
        {
            "action": "07_S04_Terrified_Eyes",
            "start": 250, "act_start": 125, "act_end": 230, "repeat": 1.0, "scale": 0.80,
            "blend_in": 9.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)
    add_stoop_to_lookup_overlay(arm, frame_start=1, frame_end=300)
    attach_laozhou_boss_gaze_tracking(scene, arm, seg_objs[0], col_fx)

    # Exact 1:1 foot-locked continuous backward retreat (`0.02458 m/f` across f=116..244 = 128f -> 3.146m travel!):
    #   From (+0.46, 10.16) -> (-0.49, 7.16): dx=-0.95m, dy=-3.00m -> dist=3.147m, exact tangent yaw = 162.4°!
    #   Then 1 final stumble-back step f=244..254 -> (-0.54, 7.02) right at left-side of breach threshold (ZERO orb/wall clip!)
    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   ( 0.46, 10.16, -0.02), 180.0),   # EXACT S03 f=150 world coordinates!
        (110, ( 0.46, 10.16, -0.02), 180.0),   # Staring UP as 60+ ceiling eyes ignite
        (116, ( 0.46, 10.16, -0.02), 162.4),   # Pivots toward descending boss & IMMEDIATELY starts backing up!
        (244, (-0.49,  7.16, -0.02), 162.4),   # 128f * 0.02458m/f = 3.15m EXACT zero-slide continuous backward retreat!
        (254, (-0.54,  7.02, -0.02), 168.0),   # Final recoil step into crouch right beside breach mouth
        (300, (-0.54,  7.02, -0.02), 170.0),   # Crouched 1.75m human scale anchor beneath towering roaring head!
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
    set_linear_loc_between(arm, 116, 244)

    # Match EXACT S03 Miner_Headlamp_Spot energy (`380.0W`)!
    lz_lamp = bpy.data.objects.get("Miner_Headlamp_Spot")
    if lz_lamp and lz_lamp.type == 'LIGHT':
        lz_lamp.data.energy = 380.0

    # 4. First-Person MINECAM-07 Rig (EXACT S03 `22.0mm / 18.5mm` prime lens, `280W` headlamp, `f/2.6` DoF!)
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=280.0)
    # Match S03 exact DoF at f=1 (`focus_distance=2.40m`), smoothly pulling deep onto ceiling & giant boss!
    for cam in (cam_16, cam_9):
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = 2.6
        for f, fd in [(1, 2.40), (22, 2.80), (60, 7.20), (140, 7.50), (255, 5.20), (300, 4.90)]:
            cam.data.dof.focus_distance = fd
            cam.data.dof.keyframe_insert(data_path="focus_distance", frame=f)

    # Smooth headlamp slight boost ONLY while looking far up at dark ceiling, zero jump at f=1!
    for f, he in [(1, 280.0), (25, 280.0), (75, 360.0), (240, 380.0), (300, 380.0)]:
        cam_lamp.data.energy = he
        cam_lamp.data.keyframe_insert(data_path="energy", frame=f)

    # Seamless 1-take camera choreography:
    #   f=  1.. 22: EXACT S03 f=150 gaze straight ahead at Lao Zhou inside empty dark cavern!
    #   f= 22.. 72: Notices pebbles falling from above & Lao Zhou looking up -> SLOWLY PANS UP onto the dark ceiling vault!
    #   f= 72..126: Sweeps across the hunched dark segmented ceiling body -> 60+ yellow-green eyes BLAZE OPEN staring DOWN!
    #   f=126..205: Tracks down-right & backs up in panic as the massive worm slithers DOWN off the ceiling wall!
    #   f=205..300: Low-angle dread framing 1.75m crouched Lao Zhou left + colossal upright roaring jaws dead-center!
    cam_kfs = [
        (1,   (-0.22, 8.20, 1.46), ( 0.42, 12.60, 1.34),  0.3),   # EXACT S03 f=150 framing!
        (22,  (-0.22, 8.22, 1.46), ( 0.40, 12.60, 1.55),  0.2),   # Pebbles fall from above; beat of eerie stillness
        (56,  (-0.24, 8.24, 1.47), (-0.35, 13.80, 5.30), -0.5),   # Panning UP following Lao Zhou's headlamp onto ceiling!
        (86,  (-0.24, 8.25, 1.47), ( 0.35, 14.20, 5.85),  0.4),   # Sweeping across dark camouflaged ceiling S-body!
        (114, (-0.26, 8.15, 1.45), ( 0.60, 14.30, 5.45), -1.1),   # 60+ YELLOW-GREEN EYES SNAP BLAZING AWAKE ON CEILING!!
        (146, (-0.20, 7.65, 1.42), ( 0.85, 14.20, 3.15), -1.6),   # Tilting down as worm pours off right wall & Lao Zhou backs up in frame!
        (188, (-0.06, 6.95, 1.38), ( 0.12, 13.90, 2.35),  0.9),   # Both men continuously backing up through breach threshold!
        (238, ( 0.06, 6.18, 1.32), (-0.04, 12.20, 2.55), -1.2),   # Lao Zhou visibly backing into lower-left foreground as head rears up!
        (275, ( 0.12, 5.82, 1.28), ( 0.04, 11.20, 2.32),  1.8),   # VIOLENT ROAR IMPACT — jaws wide open straight at lens!
        (300, ( 0.12, 5.78, 1.28), ( 0.04, 11.15, 2.30),  1.5),   # Climactic roar freeze-hold -> S05 Yellow Boss Card!
    ]
    walk_windows = [
        (118, 255, 1.85, 0.024, 0.020, 0.90),   # Continuous hurried backpedaling footsteps matching Lao Zhou!
    ]
    shake_windows = [
        (106, 138, 0.015, 1.10, 11.0),          # Shocked flinch as ceiling eyes blaze open!
        (205, 250, 0.024, 1.45, 13.0),          # Heavy rumble as boss rears up
        (255, 300, 0.070, 4.10, 17.5),          # DEAFENING BOSS ROAR SHOCKWAVE SHAKE!
    ]
    su.keyframe_cam_track(
        rig, cam_kfs, 1, 300,
        breath_amp=0.008, breath_freq=0.40,
        shake_windows=shake_windows, walk_windows=walk_windows, seed=404,
    )
    # Lock f=1..14 smoothly to exact S03 f=150 evaluated transform!
    blend_cam_start_to_s03_exact(rig, blend_frames=14)

    su.configure_shot_viewport(scene)
    scene.frame_set(120)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Console sanity check: verify head world position, distance AND Lao Zhou gaze lock dot product!
    for cf in (1, 75, 120, 145, 175, 235, 285, 300):
        scene.frame_set(cf)
        deps = bpy.context.evaluated_depsgraph_get()
        he = seg_objs[0].evaluated_get(deps)
        ae = arm.evaluated_get(deps)
        hp = he.matrix_world.translation
        lp = ae.matrix_world.translation
        hb = ae.pose.bones["mixamorig:Head"]
        hm = ae.matrix_world @ hb.matrix
        hfwd = (hm.to_3x3() @ Vector((0, 0, 1))).normalized()
        to_boss = (hp - hm.translation).normalized()
        gaze_dot = hfwd.dot(to_boss)
        dist = (hp - lp).length
        print(f"  [S04 V5 CHECK] f={cf:3d} EoW_Head=({hp.x:+.2f},{hp.y:.2f},{hp.z:.2f}) | LaoZhou=({lp.x:+.2f},{lp.y:.2f}) | dist={dist:.2f}m | gaze_dot={gaze_dot:+.3f}")

    # Ultra-fast draft preview of ALL 6 critical beats (including f=1 for exact S03 f=150 visual A/B check!)
    check_fs = [1, 145, 190, 235, 295]
    su.render_check_frames(scene, check_fs, prefix="s04_v7")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 04 (V7) Complete! ===")


if __name__ == "__main__":
    main()
