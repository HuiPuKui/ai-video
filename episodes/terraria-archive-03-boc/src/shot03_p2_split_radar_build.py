"""
EP03 Shot 03 — 《二阶段裂脑盯人 + 摔门拍闸急升 + 笼壁 1998 生物雷达 `[!] TARGET LOST` 清零》
Timeline: 0:18.7 – 0:28.2 (Frames 1..285 @ 30fps, 9.5s) — Seamless handoff from Shot 02 f=375!

3 Dramatic Beats inside the Left-Wing Industrial Steel Elevator Cage (master_crimson_cavern_v1.blend):
  - Beat 1 (f=  1..105, 0.0–3.5s): Vacuum stillness -> solidified Brain outside open gate violently RIPS OPEN its twin
                                    cerebral lobes, exposing 10 curved bone ribs, pulsing Crimson Heart & amber-gold
                                    Heart-Eye (locked DEAD onto POV!) -> charges savagely at the open cage doorway!
  - Beat 2 (f=105..165, 3.5–5.5s): Lao Chen slams the heavy steel sliding gate SHUT (`f=106..118`) 0.2s before the
                                    Split-Brain impacts the bars, then yanks the bright red Ascent Lever down (`f=138..148`)!
                                    Steel cables shriek, rail sparks burst, overhead lamp swings wildly, and the cavern
                                    plummets beneath the catapulting cage!
  - Beat 3 (f=165..285, 5.5–9.5s): Smooth crisp push-in onto the cage-wall-mounted 1998 Bio-Radar CRT right beside the
                                    Ascent Lever: razor-sharp `[!] TARGET LOST` (1.4.4 Phase 2 minimap removal lore!)
                                    with strobing red alert LED as Lao Chen shouts "雷达清零了！全速升井！"

Output:
  - episodes/terraria-archive-03-boc/shots/shot03_p2_split_radar.blend
  - episodes/terraria-archive-03-boc/previews/shot03_rough_preview.gif (when --preview passed)
"""

import math
import os
import sys
import random
import bpy
from mathutils import Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep03_shot_utils as u

OUT_SHOT03_BLEND = os.path.join(u.SHOTS_DIR, "shot03_p2_split_radar.blend")
OUT_SHOT03_GIF = os.path.join(u.PREVIEWS_DIR, "shot03_rough_preview.gif")
PROPS_BLEND = os.path.join(u.MODELS_DIR, "ep03_props_showcase.blend")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def eval_catmull_path(keys, fr):
    if fr <= keys[0][0]:
        return keys[0][1]
    if fr >= keys[-1][0]:
        return keys[-1][1]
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
            return tuple(out)
    return keys[-1][1]


def set_vis_const(obj, frame, visible, recursive=False):
    targets = [obj] + (list(obj.children_recursive) if recursive else [])
    for o in targets:
        o.hide_viewport = not visible
        o.hide_render = not visible
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)
        if o.animation_data and o.animation_data.action:
            act = o.animation_data.action
            fcurves = []
            if hasattr(act, "fcurves") and act.fcurves:
                fcurves.extend(act.fcurves)
            if hasattr(act, "layers"):
                for layer in act.layers:
                    for strip in layer.strips:
                        for bag in getattr(strip, "channelbags", []):
                            fcurves.extend(bag.fcurves)
            for fc in fcurves:
                if fc.data_path in ("hide_viewport", "hide_render"):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"


def append_resting_tissue_samples(col, cage_root):
    """Keep the 3 wet Tissue Samples from S02 sitting on the elevator cage steel grate (continuity -> S05!)."""
    wanted = ["Prop_TissueSample_01", "Prop_TissueSample_02", "Prop_TissueSample_03"]
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted]
    coords = [(-0.05, -0.53, 0.03), (0.22, -0.23, 0.03), (-0.42, -0.37, 0.03)]
    for i, obj in enumerate(dt.objects):
        if obj is None:
            continue
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        obj.parent = cage_root
        obj.location = coords[i % len(coords)]
        obj.rotation_euler = (0.1, 0.0, i * 1.4)


def build_shot03(render_preview=False, extra_kf_dir=None):
    # 1. Load Open-Ended T-Shaped Crimson Cavern master environment
    scene = u.load_env_base(u.ENV_CAVERN_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=285, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("05_Shot03_Camera_And_Blocking")
    col_fx = bpy.data.collections.new("06_Shot03_Ascent_FX")
    scene.collection.children.link(col_shot)
    scene.collection.children.link(col_fx)

    cage_root = bpy.data.objects.get("Cavern_SteelElevatorCage")
    gate_obj = bpy.data.objects.get("Cavern_SteelElevatorCage_SlidingGate")
    lever_obj = bpy.data.objects.get("Cavern_SteelElevatorCage_AscentLever")
    swing_lamp = bpy.data.objects.get("Cavern_SteelElevatorCage_SwingingLamp")
    radar_led = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar_AlertLED")
    radar_scr = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar_Screen")

    # Place the 3 Tissue Samples from S02 on the steel floor grate inside the cage!
    if cage_root:
        append_resting_tissue_samples(col_fx, cage_root)

    # Create a World-Drop parent (`S03_CavernDrop_Parent`) for the static cavern shell/floor/portal so when the
    # elevator launches upward at f=146..285, the cavern smoothly plummets downward beneath the cage!
    drop_root = bpy.data.objects.new("S03_CavernDrop_Parent", None)
    col_fx.objects.link(drop_root)
    drop_root.location = (0.0, 0.0, 0.0)
    for col_name in ("01_Crimson_Cavern_Geo", "02_S01_3Hearts_And_LaoZhao_Props"):
        c_env = bpy.data.collections.get(col_name)
        if c_env:
            for o in list(c_env.objects):
                if o.parent is None:
                    mw = o.matrix_world.copy()
                    o.parent = drop_root
                    o.matrix_world = mw
    # Also attach the concrete portal pillars/lintel/apron to drop_root so the shaft entrance falls below the rising cage!
    col_cage = bpy.data.collections.get("03_S02_Elevator_Landing")
    if col_cage:
        for o in list(col_cage.objects):
            if o.name.startswith("ShaftPortal_") and o.parent is None:
                mw = o.matrix_world.copy()
                o.parent = drop_root
                o.matrix_world = mw

    # Build a dark vertical rock shaft sleeve right around the cage bay (`X=-7.6, Y=6.35, Z=+2.8..+14.0m`)
    # parented to `drop_root` so as the cage shoots upward, dark crimson-veined shaft rock rushes cleanly past the bars!
    mat_wall = bpy.data.materials.get("EP03_CavernWall_FleshRock_Mat")
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1.95, depth=14.0, end_fill_type="NOTHING", location=(-7.60, 6.35, 9.5))
    shaft_tube = bpy.context.active_object
    shaft_tube.name = "S03_UpperLaunch_ShaftTube"
    for p in shaft_tube.data.polygons:
        p.use_smooth = True
    # Flip normals inward
    import bmesh
    bm_t = bmesh.new(); bm_t.from_mesh(shaft_tube.data)
    for f in bm_t.faces:
        f.normal_flip()
    for v in bm_t.verts:
        v.co.x += 0.14 * math.sin(v.co.z * 2.2 + v.co.y * 3.0)
        v.co.y += 0.14 * math.cos(v.co.z * 1.9 - v.co.x * 2.6)
    bm_t.to_mesh(shaft_tube.data); bm_t.free()
    if mat_wall:
        shaft_tube.data.materials.append(mat_wall)
    for c in list(shaft_tube.users_collection):
        c.objects.unlink(shaft_tube)
    col_fx.objects.link(shaft_tube)
    shaft_tube.parent = drop_root

    # Animate catapult ascent (`drop_root` plummets downward at f=146..285 with heavy acceleration!)
    for fr in range(1, 286, 3):
        if fr <= 146:
            dz = 0.0
        else:
            t_a = (fr - 146) / 139.0
            # Fast smooth catapult acceleration (drops ~9.5m over 4.6s!)
            dz = -9.5 * (t_a ** 1.45)
        drop_root.location = (0.0, 0.0, dz)
        drop_root.keyframe_insert(data_path="location", frame=fr)

    # 2. Append Lao Chen V2 (with torn left Tyvek sleeve glowing subtly from S02!) + S03 Mixamo Actions
    s03_actions = [
        "EP03_03_S01_Terrified_20Eyes",
        "EP03_07a_S03_Pull_Ascent_Lever",
        "EP03_07b_S03_Check_Radar_Panic",
    ]
    arm, _, acts = u.append_laochen_with_actions(s03_actions, ichor_glow=1.4)
    # Show S02's torn sleeve ichor stain continuously + hide Chest_Grenade_01 (thrown in S02!)
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj:
        ichor_obj.hide_viewport = False
        ichor_obj.hide_render = False
    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    if chest_g1:
        set_vis_const(chest_g1, 1, False, recursive=True)

    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],   "start": 1,   "end": 106, "act_start": 30.0, "act_end": 120.0, "blend_in": 0.0},
        {"action": acts["EP03_07a_S03_Pull_Ascent_Lever"], "start": 102, "end": 172, "act_start": 1.0,  "act_end": 110.0, "blend_in": 6.0},
        {"action": acts["EP03_07b_S03_Check_Radar_Panic"], "start": 166, "end": 285, "act_start": 1.0,  "act_end": 145.0, "blend_in": 8.0},
    ])

    # Lao Chen inside the steel elevator cage:
    # f=1..102: Terrified at right-front of cage watching Brain split open (yaw=-14° facing SOUTH -Y out gate)
    # f=102..126: Lunges toward gate handle to SLAM sliding gate shut!
    # f=126..162: Pivots RIGHT (+X, yaw=90°) toward red Ascent Lever (-6.54, 5.53) & slams lever DOWN!
    # f=162..285: Steps slightly south-left of the Bio-Radar screen (-7.02, 5.45, yaw=72°) facing the CRT screen
    #             so POV has a 100% UNOBSTRUCTED close-up of `[!] TARGET LOST` while Lao Chen reacts on the left!
    lc_keys = [
        (1,   (-7.10, 6.22, 0.0),  -14.0),
        (98,  (-7.10, 6.18, 0.0),  -14.0),
        (114, (-7.35, 5.65, 0.0),  -28.0),  # Lunges to slam steel sliding gate shut!
        (134, (-7.08, 5.55, 0.0),   84.0),  # Turns RIGHT toward red Ascent Lever on right wall!
        (152, (-7.04, 5.55, 0.0),   86.0),  # Slams red Ascent Lever down!
        (178, (-7.12, 5.42, 0.0),   62.0),  # Steps clear of Bio-Radar sightline, staring terrified at `[!] TARGET LOST`!
        (285, (-7.12, 5.42, 0.0),   62.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 3. Animate Steel Elevator Cage Mechanics (Gate Slam, Ascent Lever Pull, Swinging Lamp, Strobing Radar LED, Rail Sparks!)
    if gate_obj:
        # Gate starts OPEN (-1.44) -> SLAMS SHUT (0.0) at f=106..118 right before Split-Brain impact!
        for fr, gx in [(1, -1.44), (105, -1.44), (116, 0.03), (118, 0.0), (285, 0.0)]:
            gate_obj.location.x = gx
            gate_obj.keyframe_insert(data_path="location", index=0, frame=fr)

    if lever_obj:
        # Red Ascent Lever starts UP (0°) -> YANKED DOWN (-54°) at f=138..146!
        for fr, ry in [(1, 0.0), (137, 0.0), (146, -54.0), (149, -50.0), (285, -50.0)]:
            lever_obj.rotation_euler.y = math.radians(ry)
            lever_obj.keyframe_insert(data_path="rotation_euler", index=1, frame=fr)

    if swing_lamp:
        for fr in range(1, 286, 3):
            if fr < 116:
                ang = 2.0 * math.sin(fr * 0.08)
            elif fr < 146:
                ang = 12.0 * math.sin((fr - 116) * 0.35) * math.exp(-(fr - 116) / 20.0)
            else:
                ang = 18.0 * math.sin((fr - 146) * 0.28) * (0.45 + 0.55 * math.exp(-(fr - 146) / 60.0))
            swing_lamp.rotation_euler = (math.radians(ang), math.radians(ang * 0.5), 0.0)
            swing_lamp.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Boost Bio-Radar CRT screen emission slightly so `[!] TARGET LOST` pops razor-sharp on mobile!
    if radar_scr and radar_scr.data.materials:
        m_scr = radar_scr.data.materials[0]
        if m_scr and m_scr.node_tree:
            for n in m_scr.node_tree.nodes:
                if n.type == "EMISSION":
                    n.inputs["Strength"].default_value = 2.6
                elif n.type == "BSDF_PRINCIPLED" and "Emission Strength" in n.inputs:
                    n.inputs["Emission Strength"].default_value = 2.6

    # Frantic 6 Hz red alert LED strobe on Bio-Radar!
    if radar_led and radar_led.data.materials:
        m_led = radar_led.data.materials[0]
        bsdf_l = next((n for n in m_led.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_l and "Emission Strength" in bsdf_l.inputs:
            for fr in range(1, 286, 3):
                if fr < 150:
                    val = 14.0 if ((fr // 6) % 2 == 0) else 2.0
                else:
                    val = 36.0 if ((fr // 3) % 2 == 0) else 1.0  # Frantic TARGET LOST strobe!
                bsdf_l.inputs["Emission Strength"].default_value = val
                bsdf_l.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    # Steel-cable launch sparks bursting along cage guide rails at f=146..285!
    rng_s = random.Random(303)
    mat_sp = bpy.data.materials.new("S03_LaunchSpark_Mat")
    nt_sp = mat_sp.node_tree; nt_sp.nodes.clear()
    out_sp = nt_sp.nodes.new("ShaderNodeOutputMaterial")
    em_sp = nt_sp.nodes.new("ShaderNodeEmission")
    em_sp.inputs["Color"].default_value = (1.0, 0.62, 0.14, 1.0)
    em_sp.inputs["Strength"].default_value = 34.0
    nt_sp.links.new(em_sp.outputs["Emission"], out_sp.inputs["Surface"])
    for si in range(14):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        sp = bpy.context.active_object
        sp.name = f"S03_RailSpark_{si:02d}"
        sp.scale = (0.012, 0.012, rng_s.uniform(0.14, 0.30))
        sp.data.materials.append(mat_sp)
        for c in list(sp.users_collection):
            c.objects.unlink(sp)
        col_fx.objects.link(sp)
        cx = -6.42 if (si % 2 == 0) else -8.78
        cy = 5.17 if (si % 3 != 0) else 7.53
        set_vis_const(sp, 1, False)
        set_vis_const(sp, 146, True)
        for fr in range(146, 286, 6):
            z_sp = 2.4 - ((fr * 0.45 + si * 0.7) % 2.6)
            sp.location = (cx + rng_s.uniform(-0.08, 0.08), cy + rng_s.uniform(-0.08, 0.08), z_sp)
            sp.rotation_euler = (rng_s.uniform(-0.25, 0.25), rng_s.uniform(-0.25, 0.25), 0.0)
            sp.keyframe_insert(data_path="location", frame=fr)

    # 4. Append Phase 1 Solidified Brain (`f=1..22`) + Phase 2 Split-Brain Hero (`f=22..285`)!
    p1_anchor, col_p1, _ = u.append_boc_collection("01_BoC_Phase1_Master", "S03_BoC_P1_Anchor")
    p2_anchor, col_p2, _ = u.append_boc_collection("02_BoC_Phase2_SplitHeart_Master", "S03_BoC_P2_Anchor")

    # Center both rigs cleanly on their anchors and match exact Shot 02 f=375 position (-7.60, 2.25, 2.00, rot_z=180° facing +Y into cage!)
    p1_rig = bpy.data.objects.get("BoC_Phase1_Hero_Rig")
    p2_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    for rig_b, anc in ((p1_rig, p1_anchor), (p2_rig, p2_anchor)):
        if rig_b:
            rig_b.parent = anc
            rig_b.location = (0.0, 0.0, 0.0)
            rig_b.rotation_euler = (0.0, 0.0, 0.0)
            rig_b.scale = (0.86, 0.86, 0.86)
        anc.parent = drop_root  # So as elevator launches upward at f=146+, the Split-Brain drops below the cage!

    # Phase 1 Solid Brain: exact S02 f=375 handoff (f=1..21) -> convulses -> swaps to splitting Phase 2 at f=22!
    set_vis_const(p1_anchor, 1, True, recursive=True)
    set_vis_const(p1_anchor, 22, False, recursive=True)
    p1_anchor.rotation_euler = (math.radians(8.0), 0.0, math.radians(180.0))
    for fr in range(1, 23):
        trem = 0.045 * smoothstep((fr - 8) / 14.0)
        p1_anchor.location = (
            -7.60 + trem * math.sin(fr * 19.0),
            2.25 + trem * math.cos(fr * 23.0),
            2.00 + trem * math.sin(fr * 29.0),
        )
        p1_anchor.keyframe_insert(data_path="location", frame=fr)

    # Phase 2 Split-Brain Hero: appears at f=22, RIPS OPEN twin lobes (f=22..46), locks amber Heart-Eye onto POV,
    # then CHARGES SAVAGELY at the steel elevator gate (f=56..122), slamming the bars right after the gate closes!
    set_vis_const(p2_anchor, 1, False, recursive=True)
    set_vis_const(p2_anchor, 22, True, recursive=True)
    p2_anchor.rotation_euler = (math.radians(6.0), 0.0, math.radians(180.0))
    for fr, loc in [
        (22,  (-7.60, 2.25, 2.00)),
        (52,  (-7.60, 2.40, 2.05)),  # Full terrifying split reveal!
        (88,  (-7.60, 3.25, 1.95)),  # Lurching ominously closer!
        (114, (-7.60, 4.35, 1.85)),  # Charging full speed right at the closing steel bars!
        (122, (-7.60, 4.55, 1.82)),  # SLAMS against the locked steel gate!
        (146, (-7.60, 4.45, 1.85)),  # Staring furiously through the bars as cage launches upward!
        (285, (-7.60, 4.45, 1.85)),
    ]:
        p2_anchor.location = loc
        p2_anchor.keyframe_insert(data_path="location", frame=fr)

    # Animate live bone-driven TWIN-LOBE CRACK-OPEN on `BoC_Phase2_Hero_Rig` (`f=22..46`)!
    if p2_rig and p2_rig.pose:
        pb_l = p2_rig.pose.bones.get("Lobe_L")
        pb_r = p2_rig.pose.bones.get("Lobe_R")
        # Clear showcase action on Lobe_L/Lobe_R only if needed? Easier: clear action & animate clean split + heart pulse!
        if p2_rig.animation_data:
            p2_rig.animation_data_clear()
        for fr in range(22, 286, 2):
            u_sp = smoothstep((fr - 22) / 22.0)  # Rips wide open from f=22 to f=44!
            # Clamp inward at u_sp=0 -> rip wide open to 0.0 (plus menacing flare +0.06) at u_sp=1!
            cl = 1.0 - u_sp
            vib = 0.03 * math.sin(fr * 1.8) * (1.0 - 0.6 * u_sp)
            if pb_l:
                pb_l.location = (0.34 * cl - 0.05 * u_sp, 0.0, 0.0)
                pb_l.rotation_euler = (0.0, 0.0, 0.30 * cl - 0.06 * u_sp + vib)
                pb_l.keyframe_insert(data_path="location", frame=fr)
                pb_l.keyframe_insert(data_path="rotation_euler", frame=fr)
            if pb_r:
                pb_r.location = (-0.34 * cl + 0.05 * u_sp, 0.0, 0.0)
                pb_r.rotation_euler = (0.0, 0.0, -0.30 * cl + 0.06 * u_sp - vib)
                pb_r.keyframe_insert(data_path="location", frame=fr)
                pb_r.keyframe_insert(data_path="rotation_euler", frame=fr)
            pb_h = p2_rig.pose.bones.get("Heart_Core")
            if pb_h:
                # Heavy thumping Crimson Heart beat (1.8 Hz)!
                beat = 1.0 + 0.10 * (max(0.0, math.sin(fr * 0.38)) ** 3.0)
                pb_h.scale = (beat, beat, beat)
                pb_h.keyframe_insert(data_path="scale", frame=fr)

    # Dedicated eerie crimson-amber rim illuminating the exposed Crimson Heart & amber Eye!
    ld_h = bpy.data.lights.new("S03_SplitHeart_Key", type="POINT")
    ld_h.color = (1.0, 0.38, 0.16)
    ld_h.shadow_soft_size = 0.55
    lo_h = bpy.data.objects.new("S03_SplitHeart_Key", ld_h)
    col_fx.objects.link(lo_h)
    lo_h.parent = p2_anchor
    lo_h.location = (0.0, -1.35, 0.15)
    for fr, en in [(1, 0.0), (21, 0.0), (36, 360.0), (146, 360.0), (285, 220.0)]:
        ld_h.energy = en
        ld_h.keyframe_insert(data_path="energy", frame=fr)

    # 5. Create CONTAIN-03 POV Camera Rig (`28mm` -> smoothly zooms to `34mm` on `[!] TARGET LOST` CRT!)
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=28.0, lamp_energy=420.0, lamp_spot_deg=64.0)
    scanner_root, scanner_led_mat = u.create_pov_left_scanner(col_shot, cam)
    scanner_root.scale = (0.80, 0.80, 0.80)

    # Lock Phase 2 Heart-Eye (`DAMPED_TRACK`) DEAD onto `CONTAIN03_POV_Rig`!
    if p2_rig and p2_rig.pose:
        pb_eye = p2_rig.pose.bones.get("Heart_Eye")
        if pb_eye:
            for con in pb_eye.constraints:
                if con.type in {"DAMPED_TRACK", "TRACK_TO"}:
                    con.target = rig

    # Smooth lens push-in on Beat 3 so `[!] TARGET LOST` fills mobile screen crisply!
    for fr, ln in [(1, 28.0), (165, 28.0), (195, 36.0), (285, 38.0)]:
        cam.data.lens = ln
        cam.data.keyframe_insert(data_path="lens", frame=fr)

    # POV Trajectory inside the Steel Elevator Cage:
    # f=1..105: Looking out SOUTH (-Y) watching Brain split open & charge at gate!
    # f=105..165: Slight recoil as gate slams shut & lever yanks down -> heavy catapult launch jolt!
    # f=165..285: Swings smoothly RIGHT onto Wall-Mounted 1998 Bio-Radar CRT (-6.52, 5.89, 1.48) locking `[!] TARGET LOST`!
    pov_path = [
        (1,   (-7.80, 6.55, 1.38)),  # Exact S02 f=375 handoff!
        (48,  (-7.90, 6.68, 1.42)),  # Staring in horror at twin-lobe split & amber Heart-Eye!
        (104, (-8.05, 6.85, 1.44)),  # Backing against cage wall as Split-Brain charges!
        (126, (-8.05, 6.80, 1.44)),  # Gate slams shut!
        (150, (-7.85, 6.45, 1.45)),  # Tracking Lao Chen slamming red Ascent Lever!
        (182, (-7.42, 6.02, 1.48)),  # Pushing cleanly right onto wall-mounted 1998 Bio-Radar CRT!
        (215, (-7.26, 5.94, 1.48)),  # Razor-sharp close-up of `[!] TARGET LOST`!
        (285, (-7.22, 5.92, 1.48)),
    ]
    aim_path = [
        (1,   (-7.60, 2.25, 2.00)),  # Exact S02 f=375 handoff!
        (48,  (-7.60, 2.40, 2.02)),  # Centered straight on pulsing Crimson Heart & golden Eye!
        (104, (-7.60, 3.85, 1.88)),  # Tracking charging Split-Brain!
        (122, (-7.55, 4.65, 1.80)),  # Split-Brain slams closed iron bars!
        (146, (-6.65, 5.55, 1.44)),  # Swinging right to Lao Chen slamming red Ascent Lever!
        (178, (-6.52, 5.89, 1.48)),  # Locking straight onto Bio-Radar `[!] TARGET LOST` CRT screen!
        (285, (-6.52, 5.89, 1.48)),
    ]

    for fr in range(1, 286):
        t_sec = (fr - 1) / 30.0
        px, py, pz = eval_catmull_path(pov_path, fr)
        ax, ay, az = eval_catmull_path(aim_path, fr)
        roll_deg, pitch_deg, yaw_deg = 0.0, 0.0, 0.0

        # Gate slam impact shake (f=116..124)
        if 116 <= fr <= 125:
            sh = math.exp(-((fr - 117.5) / 2.8) ** 2)
            roll_deg += 4.5 * sh * math.sin(fr * 19.0)
            pitch_deg += 2.6 * sh * math.cos(fr * 23.0)
        # Catapult elevator launch vertical jolt & high-speed steel-cable rattle (f=146..285)!
        elif fr >= 146:
            jolt = math.exp(-((fr - 148.0) / 5.0) ** 2)
            pz += -0.055 * jolt + 0.008 * math.sin(fr * 1.9)
            roll_deg += (3.2 * jolt + 0.45) * math.sin(fr * 2.3)
            pitch_deg += (2.4 * jolt + 0.35) * math.cos(fr * 2.7)

        # Keep left Bio-Scanner subtly low on left edge during split reveal, tucked out of way during wall-radar close-up!
        u_tuck = smoothstep((fr - 165) / 18.0) if fr >= 165 else 0.0
        scanner_root.location = (-0.244, lerp(-0.205, -0.34, u_tuck), -0.455)
        scanner_root.rotation_euler = (math.radians(lerp(-20.0, -5.0, u_tuck)), math.radians(24.0), math.radians(-14.0))

        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)
        scanner_root.keyframe_insert(data_path="location", frame=fr)
        scanner_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Dim POV headlamp gently during CRT close-up (f=175..285) so zero white glare washes out `[!] TARGET LOST`!
    for fr, en in [(1, 440.0), (146, 440.0), (175, 160.0), (200, 65.0), (285, 65.0)]:
        lamp.data.energy = en
        lamp.data.keyframe_insert(data_path="energy", frame=fr)

    led_bsdf = next((n for n in scanner_led_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if led_bsdf:
        for fr in range(1, 286, 4):
            led_bsdf.inputs["Emission Strength"].default_value = 18.0 if ((fr // 4) % 2 == 0) else 1.5
            led_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    scene.frame_set(1)
    bpy.context.view_layer.update()

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.region_3d.view_perspective = "CAMERA"
                    space.shading.type = "RENDERED"

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT03_BLEND, compress=True)
    print(f"[SAVED SHOT 03] {OUT_SHOT03_BLEND}")

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot03_gif")
        kfs = [
            (12,  "s03_kf1_f012_p1_tremble.png"),
            (46,  "s03_kf2_f046_p2_split_heart_eye.png"),
            (118, "s03_kf3_f118_gate_slam_bars.png"),
            (148, "s03_kf4_f148_pull_lever_launch.png"),
            (225, "s03_kf5_f225_radar_target_lost.png"),
        ]
        u.render_rough_gif(
            OUT_SHOT03_GIF,
            tmp_dir,
            keyframe_dir=extra_kf_dir or u.PREVIEWS_DIR,
            keyframes=kfs,
            step=3,
            res=(640, 360),
            samples=8,
        )


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_preview = "--preview" in argv
    kf_dir = None
    if "--kf-dir" in argv:
        kf_dir = argv[argv.index("--kf-dir") + 1]
    build_shot03(render_preview=do_preview, extra_kf_dir=kf_dir)
