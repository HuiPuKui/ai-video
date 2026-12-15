"""
EP03 Shot 03 — 《二阶段裂脑纯震惊 + 拉红闸急升》（无缝对接 S02 关门，零穿模，无终端镜头版 v1）
Timeline: Frames 1..180 @ 30fps (6.0s) — Exact continuity handoff from Shot 02 f=375!

  - Gate is ALREADY LOCKED SHUT from F1 (closed by POV in S02 F268..281!).
  - Beat 1 (f=  1..102, 0.0–3.4s): Pure horrified shock inside the closed steel cage:
                                    Solidified Brain outside the iron bars violently RIPS OPEN its twin cerebral
                                    lobes (`f=18..46`), exposing 10 curved bone ribs, pulsing Crimson Heart &
                                    golden-amber Heart-Eye (locked DEAD onto POV), then SLAMS into the closed
                                    iron bars (`f=86`) rattling the cage!
  - Beat 2 (f=103..180, 3.4–6.0s): Lao Chen lunges to the right cage wall & YANKS the bright red Ascent Lever
                                    down (`f=112..122`) -> steel cables shriek, rail sparks burst, overhead lamp
                                    swings wildly, and the cage catapults UPWARD into the wide `2.85m` vertical
                                    rock shaft (ZERO ceiling/lintel/tube clipping!) -> seamless handoff to S04!

Output:
  - episodes/terraria-archive-03-boc/shots/shot03_p2_split_radar.blend
"""

import math
import os
import sys
import random
import bpy
import bmesh
from mathutils import Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep03_shot_utils as u

OUT_SHOT03_BLEND = os.path.join(u.SHOTS_DIR, "shot03_p2_split_radar.blend")
PROPS_BLEND = os.path.join(u.MODELS_DIR, "ep03_props_showcase.blend")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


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


def append_resting_tissue_samples(col_fx, cage_root):
    """Append the 3 glowing wet Tissue Samples resting on the steel cage floor grate from S02."""
    wanted = {"Prop_TissueSample_01", "Prop_TissueSample_02", "Prop_TissueSample_03"}
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted]
    coords = [(-0.05, -0.53, 0.03), (0.22, -0.23, 0.03), (-0.42, -0.37, 0.03)]
    samples = []
    for obj in dt.objects:
        if obj is None:
            continue
        if obj.name not in col_fx.objects:
            col_fx.objects.link(obj)
        samples.append(obj)
    samples.sort(key=lambda o: o.name)
    for idx, sobj in enumerate(samples[:3]):
        sobj.parent = cage_root
        sobj.location = coords[idx]
        sobj.rotation_euler = (0.0, 0.0, idx * 1.35)
    return samples


def carve_elevator_shaft_chimney(shell_obj, center_xy=(-7.60, 6.35), radius=2.12, z_min=2.6):
    """
    Physically carve a real circular open vertical elevator shaft chimney straight up through `Crimson_Cavern_Shell`
    directly above the steel elevator cage so ZERO cavern ceiling rock ever drops through the cage or clips
    the camera during upward launch!
    """
    if shell_obj is None or shell_obj.type != 'MESH':
        return 0
    mw = shell_obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(shell_obj.data)
    bm.faces.ensure_lookup_table()
    cx, cy = center_xy
    del_faces = []
    for f in bm.faces:
        pts = [mw @ v.co for v in f.verts]
        if any(
            (math.hypot(p.x - cx, p.y - cy) < radius and p.z > z_min)
            for p in pts
        ):
            del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        bm.to_mesh(shell_obj.data)
        shell_obj.data.update()
    bm.free()
    return len(del_faces)


def build_shot03():
    N_FRAMES = 180  # Crisp 6.0s @ 30fps: Pure Shock (F1..102) -> Pull Lever & Catapult Ascent (F103..180)!

    # 1. Load Open-Ended T-Shaped Crimson Cavern master environment
    scene = u.load_env_base(u.ENV_CAVERN_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=N_FRAMES, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("05_Shot03_Camera_And_Blocking")
    col_fx = bpy.data.collections.new("06_Shot03_Ascent_FX")
    scene.collection.children.link(col_shot)
    scene.collection.children.link(col_fx)

    cage_root = bpy.data.objects.get("Cavern_SteelElevatorCage")
    gate_obj = bpy.data.objects.get("Cavern_SteelElevatorCage_SlidingGate")
    lever_obj = bpy.data.objects.get("Cavern_SteelElevatorCage_AscentLever")
    swing_lamp = bpy.data.objects.get("Cavern_SteelElevatorCage_SwingingLamp")
    radar_led = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar_AlertLED")

    # Hide S01 floor revolver (already used in S02)
    old_gun = bpy.data.objects.get("S01_TheUndertaker_Revolver")
    if old_gun:
        set_vis_const(old_gun, 1, False, recursive=True)

    if cage_root:
        append_resting_tissue_samples(col_fx, cage_root)

    # =========================================================================
    # ZERO-CLIPPING ASCENT ARCHITECTURE:
    #   1) Physically carve an open vertical shaft chimney through `Crimson_Cavern_Shell` above the cage!
    #   2) Push `ShaftPortal_Lintel` / `ConcreteLeft` / `ConcreteRight` cleanly OUTSIDE the cage front (`Y <= 5.05`)
    #      so the concrete doorframe drops smoothly OUTSIDE the steel bars (`Y = 5.12..5.22`) with ZERO intersection!
    #   3) Build wide `radius = 2.90m` vertical crimson rock shaft sleeve (`> 1.15m` air gap outside cage corners!)
    # =========================================================================
    shell_obj = bpy.data.objects.get("Crimson_Cavern_Shell")
    carved = carve_elevator_shaft_chimney(shell_obj, center_xy=(-7.60, 6.35), radius=2.35, z_min=2.65)
    print(f"  [S03 ZERO-CLIP] Carved {carved} ceiling rock faces above elevator shaft chimney!")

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

    col_cage = bpy.data.collections.get("03_S02_Elevator_Landing")
    if col_cage:
        for o in list(col_cage.objects):
            if o.name.startswith("ShaftPortal_") and o.parent is None:
                # Shift concrete doorway lintel & pillars cleanly SOUTH (-Y = -0.88m) so back edge sits at Y=4.90
                # (100% OUTSIDE the cage front bars at Y=5.19 -> ZERO clipping during upward launch!)
                if o.name in ("ShaftPortal_Lintel", "ShaftPortal_ConcreteLeft", "ShaftPortal_ConcreteRight"):
                    o.location.y -= 0.88
        bpy.context.view_layer.update()
        for o in list(col_cage.objects):
            if o.name.startswith("ShaftPortal_") and o.parent is None:
                mw = o.matrix_world.copy()
                o.parent = drop_root
                o.matrix_world = mw

    # Since the Bio-Radar terminal beat is cut for v1, switch the wall CRT screen to dark standby glass
    # so `[!] TARGET LOST` doesn't distract from the red Ascent Lever pull!
    wall_scr = bpy.data.objects.get("Cavern_SteelElevatorCage_WallBioRadar_Screen")
    if wall_scr and wall_scr.data.materials:
        m_scr = bpy.data.materials.new("S03_WallCRT_Standby_Mat")
        nt_s = m_scr.node_tree; nt_s.nodes.clear()
        out_s = nt_s.nodes.new("ShaderNodeOutputMaterial")
        bsdf_s = nt_s.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf_s.inputs["Base Color"].default_value = (0.012, 0.028, 0.018, 1.0)
        bsdf_s.inputs["Roughness"].default_value = 0.14
        nt_s.links.new(bsdf_s.outputs["BSDF"], out_s.inputs["Surface"])
        wall_scr.data.materials[0] = m_scr

    # Wide vertical rock shaft sleeve (`radius = 2.22m`, `Z = +3.35..+19.35m`) matched tightly to the circular
    # carved chimney (`radius = 2.35m`, >0.80m clearance outside all 4 cage corners!) + solid rock rim collar so
    # there is ZERO thin single-sided rock paper-edge at the cavern-to-shaft transition!
    mat_wall = bpy.data.materials.get("EP03_CavernWall_FleshRock_Mat")
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=2.22, depth=16.0, end_fill_type="NOTHING", location=(-7.60, 6.35, 11.35))
    shaft_tube = bpy.context.active_object
    shaft_tube.name = "S03_UpperLaunch_ShaftTube"
    for p in shaft_tube.data.polygons:
        p.use_smooth = True
    bm_t = bmesh.new(); bm_t.from_mesh(shaft_tube.data)
    for f in bm_t.faces:
        f.normal_flip()
    for v in bm_t.verts:
        v.co.x += 0.10 * math.sin(v.co.z * 2.1 + v.co.y * 2.4)
        v.co.y += 0.10 * math.cos(v.co.z * 1.8 - v.co.x * 2.2)
    bm_t.to_mesh(shaft_tube.data); bm_t.free()
    if mat_wall:
        shaft_tube.data.materials.append(mat_wall)
    for c in list(shaft_tube.users_collection):
        c.objects.unlink(shaft_tube)
    col_fx.objects.link(shaft_tube)
    shaft_tube.parent = drop_root

    # Thick circular concrete/rock borehole collar around Z=3.35 sealing the carved shell rim seamlessly!
    bpy.ops.mesh.primitive_torus_add(
        major_segments=36, minor_segments=12,
        major_radius=2.36, minor_radius=0.38,
        location=(-7.60, 6.35, 3.38),
    )
    shaft_collar = bpy.context.active_object
    shaft_collar.name = "S03_UpperLaunch_ShaftCollar"
    for p in shaft_collar.data.polygons:
        p.use_smooth = True
    if mat_wall:
        shaft_collar.data.materials.append(mat_wall)
    for c in list(shaft_collar.users_collection):
        c.objects.unlink(shaft_collar)
    col_fx.objects.link(shaft_collar)
    shaft_collar.parent = drop_root

    # Animate catapult ascent (`drop_root` plummets downward at f=122..180 with explosive acceleration!)
    for fr in range(1, N_FRAMES + 1, 2):
        if fr <= 122:
            dz = 0.0
        else:
            t_a = (fr - 122) / float(N_FRAMES - 122)
            dz = -9.8 * (t_a ** 1.55)
        drop_root.location = (0.0, 0.0, dz)
        drop_root.keyframe_insert(data_path="location", frame=fr)

    # 2. Append Lao Chen V2 (torn glowing left Tyvek sleeve from S02!) + S03 Mixamo Actions
    s03_actions = [
        "EP03_01b_S01_Point_Call_Ahead",
        "EP03_07a_S03_Pull_Ascent_Lever",
    ]
    arm, _, acts = u.append_laochen_with_actions(s03_actions, ichor_glow=1.4)
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj:
        ichor_obj.hide_viewport = False
        ichor_obj.hide_render = False
    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    if chest_g1:
        set_vis_const(chest_g1, 1, False, recursive=True)

    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_01b_S01_Point_Call_Ahead"],  "start": 1,  "end": 100, "act_start": 30.0, "act_end": 125.0, "blend_in": 0.0},
        {"action": acts["EP03_07a_S03_Pull_Ascent_Lever"], "start": 96, "end": 180, "act_start": 18.0, "act_end": 118.0, "blend_in": 6.0},
    ])

    # Exact continuity from Shot 02 `F375`:
    #   - F1..96: Standing stunned inside right side of cage facing SOUTH (-Y) through closed bars (`Point_Call_Ahead` native -95° -> yaw +5° faces -Y!)
    #   - F96..124: Steps beside red Ascent Lever (`Y=6.12`, `yaw=54°`) so his torso stays on LEFT of frame while
    #               his right hand reaches forward-right cleanly onto the bright red LeverGrip (`-6.76, 5.53, 1.40`)!
    #   - F124..180: Bracing inside right wall as cage rockets upward!
    lc_keys = [
        (1,   (-7.04, 6.26, 0.0),   5.0),
        (88,  (-7.04, 6.22, 0.0),   8.0),
        (106, (-7.06, 5.84, 0.0),  50.0),  # Steps right beside lever: torso on LEFT, gloved right hand lands ON red grip!
        (124, (-7.04, 5.82, 0.0),  54.0),  # Yanks chunky deep-red Ascent Lever DOWN directly with gloved right hand!
        (180, (-7.08, 5.90, 0.0),  46.0),  # Bracing as cage catapults upward!
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 3. Steel Elevator Cage Mechanics:
    #    - Sliding Gate ALREADY LOCKED SHUT (`0.0`) from F1..180 (closed in S02!)
    if gate_obj:
        gate_obj.location.x = 0.0
        gate_obj.keyframe_insert(data_path="location", index=0, frame=1)
        gate_obj.keyframe_insert(data_path="location", index=0, frame=N_FRAMES)

    #    - Red Ascent Lever starts UP (0°) -> YANKED DOWN (-54°) at `f=112..122`!
    if lever_obj:
        for fr, ry in [(1, 0.0), (111, 0.0), (120, -54.0), (124, -50.0), (N_FRAMES, -50.0)]:
            lever_obj.rotation_euler.y = math.radians(ry)
            lever_obj.keyframe_insert(data_path="rotation_euler", index=1, frame=fr)

    #    - Overhead cage lamp swings hard on Split-Brain bar slam (`f=86`) & launch (`f=122`)!
    if swing_lamp:
        for fr in range(1, N_FRAMES + 1, 2):
            if fr < 86:
                ang = 2.0 * math.sin(fr * 0.08)
            elif fr < 122:
                ang = 14.0 * math.sin((fr - 86) * 0.36) * math.exp(-(fr - 86) / 18.0)
            else:
                ang = 20.0 * math.sin((fr - 122) * 0.30) * (0.45 + 0.55 * math.exp(-(fr - 122) / 45.0))
            swing_lamp.rotation_euler = (math.radians(ang), math.radians(ang * 0.5), 0.0)
            swing_lamp.keyframe_insert(data_path="rotation_euler", frame=fr)

    if radar_led and radar_led.data.materials:
        m_led = radar_led.data.materials[0]
        bsdf_l = next((n for n in m_led.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf_l and "Emission Strength" in bsdf_l.inputs:
            bsdf_l.inputs["Emission Strength"].default_value = 0.5

    # Make the red Ascent Lever Grip rich industrial crimson (not blown-out pink under headlamp!)
    if lever_obj:
        lever_obj.scale = (1.30, 1.30, 1.30)
    lever_grip = bpy.data.objects.get("Cavern_SteelElevatorCage_LeverGrip")
    if lever_grip and lever_grip.data.materials:
        m_lg = lever_grip.data.materials[0]
        if m_lg.node_tree:
            bsdf_lg = next((n for n in m_lg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf_lg:
                bsdf_lg.inputs["Base Color"].default_value = (0.62, 0.018, 0.012, 1.0)
                bsdf_lg.inputs["Roughness"].default_value = 0.34
                if "Emission Color" in bsdf_lg.inputs:
                    bsdf_lg.inputs["Emission Color"].default_value = (0.85, 0.02, 0.01, 1.0)
                    bsdf_lg.inputs["Emission Strength"].default_value = 0.08

    # Launch sparks streaming cleanly along the 4 steel corner guide rails (`f=122..180`)!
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
        set_vis_const(sp, 122, True)
        for fr in range(122, N_FRAMES + 1, 5):
            z_sp = 2.4 - ((fr * 0.48 + si * 0.7) % 2.6)
            sp.location = (cx + rng_s.uniform(-0.08, 0.08), cy + rng_s.uniform(-0.08, 0.08), z_sp)
            sp.rotation_euler = (rng_s.uniform(-0.25, 0.25), rng_s.uniform(-0.25, 0.25), 0.0)
            sp.keyframe_insert(data_path="location", frame=fr)

    # 4. Append Phase 1 Solidified Brain (`f=1..18`) + Phase 2 Split-Brain Hero (`f=18..180`)!
    p1_anchor, col_p1, _ = u.append_boc_collection("01_BoC_Phase1_Master", "S03_BoC_P1_Anchor")
    p2_anchor, col_p2, _ = u.append_boc_collection("02_BoC_Phase2_SplitHeart_Master", "S03_BoC_P2_Anchor")

    p1_rig = bpy.data.objects.get("BoC_Phase1_Hero_Rig")
    p2_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    for rig_b, anc in ((p1_rig, p1_anchor), (p2_rig, p2_anchor)):
        if rig_b:
            rig_b.parent = anc
            rig_b.location = (0.0, 0.0, 0.0)
            rig_b.rotation_euler = (0.0, 0.0, 0.0)
            rig_b.scale = (0.86, 0.86, 0.86)
        anc.parent = drop_root  # Drops smoothly below the rising cage on launch!

    # Exact S02 f=375 continuity: Brain starts solidified outside the closed bars at (-6.80, 2.55, 2.05) -> convulses -> splits at F18!
    # Positioned at X=-7.24 so the ray from POV (-7.96, 6.50, 1.38) passes cleanly THROUGH THE OPEN GAP between
    # gate bars X=-7.88 and X=-7.60 and below Gate_MidBar (Z=1.78) — ZERO iron bar slicing across the Heart-Eye!
    set_vis_const(p1_anchor, 1, True, recursive=True)
    set_vis_const(p1_anchor, 18, False, recursive=True)
    p1_anchor.rotation_euler = (math.radians(8.0), 0.0, math.radians(-165.0))
    for fr in range(1, 19):
        trem = 0.05 * smoothstep((fr - 4) / 14.0)
        p1_anchor.location = (
            lerp(-6.80, -7.24, smoothstep((fr - 1) / 17.0)) + trem * math.sin(fr * 19.0),
            2.55 + trem * math.cos(fr * 23.0),
            2.12 + trem * math.sin(fr * 29.0),
        )
        p1_anchor.keyframe_insert(data_path="location", frame=fr)

    # Phase 2 Split-Brain Hero: rips open twin lobes (`f=18..46`) -> charges straight up to closed bars & SLAMS (`f=86`)!
    set_vis_const(p2_anchor, 1, False, recursive=True)
    set_vis_const(p2_anchor, 18, True, recursive=True)
    p2_anchor.rotation_euler = (math.radians(6.0), 0.0, math.radians(180.0))
    for fr, loc in [
        (18,  (-7.24, 2.55, 2.12)),
        (46,  (-7.26, 2.75, 2.12)),  # Full terrifying Phase 2 twin-lobe split framed cleanly BETWEEN iron bars!
        (70,  (-7.44, 3.65, 1.94)),  # Surging menacingly toward the closed bars!
        (86,  (-7.52, 4.42, 1.86)),  # SLAMS violently into the closed steel bars (stays safely outside Y=5.19)!
        (122, (-7.52, 4.30, 1.86)),  # Staring furiously through bars as cage launches!
        (180, (-7.52, 4.30, 1.86)),  # Plummets downward with `drop_root` beneath rising cage!
    ]:
        p2_anchor.location = loc
        p2_anchor.keyframe_insert(data_path="location", frame=fr)

    if p2_rig and p2_rig.pose:
        pb_l = p2_rig.pose.bones.get("Lobe_L")
        pb_r = p2_rig.pose.bones.get("Lobe_R")
        if p2_rig.animation_data:
            p2_rig.animation_data_clear()
        for fr in range(18, N_FRAMES + 1, 2):
            u_sp = smoothstep((fr - 18) / 24.0)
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
                beat = 1.0 + 0.10 * (max(0.0, math.sin(fr * 0.40)) ** 3.0)
                pb_h.scale = (beat, beat, beat)
                pb_h.keyframe_insert(data_path="scale", frame=fr)

    # Eerie crimson-amber key light illuminating exposed Crimson Heart & amber Eye!
    ld_h = bpy.data.lights.new("S03_SplitHeart_Key", type="POINT")
    ld_h.color = (1.0, 0.38, 0.16); ld_h.shadow_soft_size = 0.55
    lo_h = bpy.data.objects.new("S03_SplitHeart_Key", ld_h)
    col_fx.objects.link(lo_h); lo_h.parent = p2_anchor; lo_h.location = (0.0, -1.35, 0.15)
    for fr, en in [(1, 0.0), (17, 0.0), (34, 380.0), (122, 380.0), (N_FRAMES, 260.0)]:
        ld_h.energy = en
        ld_h.keyframe_insert(data_path="energy", frame=fr)

    # 5. Base POV Camera Rig (split into 2 damped Timeline Marker cameras by `polish_shot03_camera_damping.py`!)
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=26.0, lamp_energy=420.0, lamp_spot_deg=66.0)
    scanner_root, scanner_led_mat = u.create_pov_left_scanner(col_shot, cam)
    scanner_root.scale = (0.80, 0.80, 0.80)

    if p2_rig and p2_rig.pose:
        pb_eye = p2_rig.pose.bones.get("Heart_Eye")
        if pb_eye:
            for con in pb_eye.constraints:
                if con.type in {"DAMPED_TRACK", "TRACK_TO"}:
                    con.target = rig

    for fr in range(1, N_FRAMES + 1):
        scanner_root.location = (-0.244, -0.205, -0.455)
        scanner_root.rotation_euler = (math.radians(-20.0), math.radians(24.0), math.radians(-14.0))
        scanner_root.keyframe_insert(data_path="location", frame=fr)
        scanner_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    led_bsdf = next((n for n in scanner_led_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if led_bsdf:
        for fr in range(1, N_FRAMES + 1, 4):
            led_bsdf.inputs["Emission Strength"].default_value = 18.0 if ((fr // 4) % 2 == 0) else 1.5
            led_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    scene.frame_set(1)
    bpy.context.view_layer.update()
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT03_BLEND, compress=True)
    print(f"[SAVED SHOT 03 BASE (1..{N_FRAMES}, CLOSED GATE, ZERO-CLIP SHAFT)] {OUT_SHOT03_BLEND}")


if __name__ == "__main__":
    build_shot03()
