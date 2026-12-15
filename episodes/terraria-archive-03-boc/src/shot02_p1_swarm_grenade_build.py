"""
EP03 Shot 02 — 《夺命枪点射打眼睛 → 撤入左侧电梯井 → 划袖/黑暗减益 → 老陈扔第1枚手榴弹清场爆组织样本》
Timeline: 0:06.2 – 0:18.7 (Frames 1..375 @ 30fps, 12.5s) — Seamless handoff from Shot 01 f=186!

Updated Script Beats (User-directed):
  - Beat 1 (f=  1..136, 0.0– 4.5s): Glance down at Lao Zhao's fallen relics, snatch `The Undertaker` revolver (`夺命枪`)
                                     with gloved right hand, whip up & fire 5 rapid shots (`f=50, 68, 86, 104, 122`)
                                     visibly popping 5 diving Creepers into crimson mist while the translucent P1 Brain
                                     teleports & looms behind the swarm!
  - Beat 2 (f=136..230, 4.5– 7.7s): Fighting sprint retreat LEFT (-X) across T-junction down Left Wing into the
                                     North-Wall Industrial Steel Elevator Bay ("马头门")! At the doorway: Creeper #1
                                     slashes Lao Chen's thin Tyvek left sleeve (`Bleeding` foreshadowing), POV fires
                                     final 6th revolver shot (`f=208`) point-blank, Creeper #2 grazes goggles
                                     (`0.8s` `Darkness` radial vignette, ZERO horizontal flip!).
  - Beat 3 (f=230..375, 7.7–12.5s): Lao Chen hurls Grenade #1 straight into the remaining oncoming Creepers; both duck
                                     behind the `1.0m` solid steel blast-shield skirt -> BOOM! All remaining Creepers
                                     shatter completely, 3 glossy Tissue Samples bounce onto the cage floor grate,
                                     and the distant Brain solidifies (`alpha -> 1.0`) for seamless S03 Phase 2 split!

Output:
  - episodes/terraria-archive-03-boc/shots/shot02_p1_swarm_grenade.blend
  - episodes/terraria-archive-03-boc/previews/shot02_rough_preview.gif (when --preview passed)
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

OUT_SHOT02_BLEND = os.path.join(u.SHOTS_DIR, "shot02_p1_swarm_grenade.blend")
OUT_SHOT02_GIF = os.path.join(u.PREVIEWS_DIR, "shot02_rough_preview.gif")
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


def make_emissive_mat(name, rgba, strength=18.0, blend_alpha=False):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = strength
    if blend_alpha:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.name = "AlphaMix"
        mix.inputs["Fac"].default_value = 0.0
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        return m, mix
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def create_darkness_vignette_plane(col, parent_cam, lens_mm=24.0):
    dist = 0.22
    w = dist * (36.0 / lens_mm) * 1.06
    h = w * (9.0 / 16.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.active_object
    pl.name = "S02_DarknessDebuff_Vignette"
    pl.scale = (w, h, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    for c in list(pl.users_collection):
        c.objects.unlink(pl)
    col.objects.link(pl)
    pl.parent = parent_cam
    pl.location = (0.0, 0.0, -dist)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    mat = bpy.data.materials.new("S02_DarknessDebuff_Mat")
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])

    inv = nt.nodes.new("ShaderNodeMapRange")
    inv.clamp = True
    inv.inputs["From Min"].default_value = 0.02
    inv.inputs["From Max"].default_value = 0.58
    inv.inputs["To Min"].default_value = 1.0
    inv.inputs["To Max"].default_value = 0.0
    nt.links.new(grad.outputs["Fac"], inv.inputs["Value"])

    val_str = nt.nodes.new("ShaderNodeValue")
    val_str.name = "Darkness_Strength"
    val_str.outputs[0].default_value = 0.0

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.use_clamp = True
    nt.links.new(inv.outputs["Result"], mul.inputs[0])
    nt.links.new(val_str.outputs[0], mul.inputs[1])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    blk = nt.nodes.new("ShaderNodeEmission")
    blk.inputs["Color"].default_value = (0.01, 0.003, 0.005, 1.0)
    blk.inputs["Strength"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(blk.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    pl.data.materials.append(mat)
    return pl, val_str


def append_props_for_s02(col):
    wanted = [
        "Prop_TissueSample_01",
        "Prop_TissueSample_02",
        "Prop_TissueSample_03",
        "Prop_FragGrenade_01",
    ]
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted or n.startswith("Prop_FragGrenade_01_")]

    samples = []
    grenade_root = bpy.data.objects.get("Prop_FragGrenade_01")
    for obj in dt.objects:
        if obj is None:
            continue
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        if obj.name.startswith("Prop_TissueSample_"):
            samples.append(obj)
    return samples, grenade_root


def build_shot02(render_preview=False, extra_kf_dir=None):
    # 1. Load Open-Ended T-Shaped Crimson Cavern master environment
    scene = u.load_env_base(u.ENV_CAVERN_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=375, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("05_Shot02_Camera_And_Blocking")
    col_fx = bpy.data.collections.new("06_Shot02_Combat_VFX")
    scene.collection.children.link(col_shot)
    scene.collection.children.link(col_fx)

    # Hide the floor Undertaker revolver the exact instant POV snatches it up at f=32!
    floor_gun = bpy.data.objects.get("S01_TheUndertaker_Revolver")
    if floor_gun:
        set_vis_const(floor_gun, 1, True, recursive=True)
        set_vis_const(floor_gun, 32, False, recursive=True)

    # 2. Append Lao Chen V2 + S02 Mixamo Optical Mocap Actions
    #    (Lao Chen stays focused on urging retreat + throwing Grenade #1 — saving his Flare Gun for S04!)
    s02_actions = [
        "EP03_03_S01_Terrified_20Eyes",
        "EP03_01b_S01_Point_Call_Ahead",
        "EP03_01a_S01_Fast_Run",
        "EP03_05b_S02_Push_POV_InCage",
        "EP03_05a_S02_Shoulder_Hit_Slash",
        "EP03_06a_S02_Throw_Grenade_P1",
        "EP03_06b_S02_Duck_Blast_Cover",
    ]
    arm, _, acts = u.append_laochen_with_actions(s02_actions, ichor_glow=0.0)

    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],   "start": 1,   "end": 92,  "act_start": 25.0, "act_end": 120.0, "blend_in": 0.0},
        {"action": acts["EP03_01b_S01_Point_Call_Ahead"],  "start": 88,  "end": 132, "act_start": 10.0, "act_end": 65.0,  "blend_in": 6.0},
        {"action": acts["EP03_01a_S01_Fast_Run"],          "start": 128, "end": 192, "repeat": 4.2,                        "blend_in": 6.0},
        {"action": acts["EP03_05b_S02_Push_POV_InCage"],   "start": 188, "end": 206, "act_start": 5.0,  "act_end": 48.0,  "blend_in": 5.0},
        {"action": acts["EP03_05a_S02_Shoulder_Hit_Slash"],"start": 200, "end": 236, "act_start": 1.0,  "act_end": 48.0,  "blend_in": 4.0},
        {"action": acts["EP03_06a_S02_Throw_Grenade_P1"],  "start": 232, "end": 280, "act_start": 10.0, "act_end": 96.0,  "blend_in": 6.0},
        {"action": acts["EP03_06b_S02_Duck_Blast_Cover"],  "start": 274, "end": 375, "act_start": 1.0,  "act_end": 46.0,  "blend_in": 6.0},
    ])

    # Lao Chen Trajectory:
    # f=1..126: On left side of Right Boss Chamber backing off & pointing left ("太多了！撤进电梯！") while POV shoots Creepers!
    # f=126..190: Sprints LEFT (-X) across T-junction -> turns right (+Y) into North-Wall Industrial Steel Elevator Cage!
    # f=190..375: Guards doorway (left sleeve slashed!) -> throws Grenade #1 wiping out ALL remaining Creepers -> ducks!
    lc_keys = [
        (1,   ( 5.05, 4.35, 0.0),   74.0),
        (55,  ( 4.60, 4.35, 0.0),   78.0),
        (95,  ( 3.90, 4.10, 0.0),  -72.0),  # Turns left gesturing toward T-crossbar escape route!
        (128, ( 2.50, 3.35, 0.0),  -88.0),
        (152, (-3.60, 2.85, 0.0),  -90.0),  # Cleanly 1.6m ahead-left of POV so zero gun/hood clipping!
        (172, (-7.15, 3.65, 0.0), -110.0),  # Reaching North-Wall Elevator Bay cleanly ahead of POV!
        (182, (-7.45, 5.10, 0.0), -175.0),  # Turning sharp RIGHT (+Y) through open steel gate!
        (192, (-7.28, 5.65, 0.0),    0.0),  # Spins facing SOUTH (-Y) into tunnel guarding doorway!
        (218, (-7.22, 5.72, 0.0),   -8.0),  # Hit #1: Left Tyvek shoulder slashed by Creeper #1!
        (242, (-7.12, 6.05, 0.0),  -12.0),  # Steps deeper inside cage pulling Grenade #1!
        (276, (-7.12, 6.18, 0.0),  -10.0),  # Hurls Grenade #1 out gate into remaining swarm!
        (292, (-7.12, 6.28, 0.0),  -14.0),  # Ducks down behind 1.0m solid steel blast-shield!
        (375, (-7.12, 6.28, 0.0),  -14.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Weapon & Torn-Sleeve visibility state transitions:
    # Flare Gun stays holstered in S02 (saved for S04!), Grenade #1 pulled at f=234 & thrown at f=264!
    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    hand_g = bpy.data.objects.get("LaoChen_Hand_Grenade")
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if chest_g1:
        set_vis_const(chest_g1, 1, True, recursive=True)
        set_vis_const(chest_g1, 234, False, recursive=True)
    if hand_g:
        set_vis_const(hand_g, 1, False, recursive=True)
        set_vis_const(hand_g, 234, True, recursive=True)
        set_vis_const(hand_g, 264, False, recursive=True)
    if ichor_obj:
        set_vis_const(ichor_obj, 1, False, recursive=False)
        set_vis_const(ichor_obj, 203, True, recursive=False)
    mat_ichor = bpy.data.materials.get("LaoChen_AlienIchor_Mat")
    if mat_ichor and mat_ichor.node_tree:
        val_ig = mat_ichor.node_tree.nodes.get("Ichor_Glow")
        if val_ig:
            for fr, gv in [(1, 0.0), (202, 0.0), (205, 1.8), (375, 1.4)]:
                val_ig.outputs[0].default_value = gv
                val_ig.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    # 3. Append Phase 1 Brain + 20 Animated Creepers Swarm (`05_Boss_Swarm_Formation`)
    boc_anchor, col_boc, _ = u.append_boc_collection("05_Boss_Swarm_Formation", "S02_BoC_Swarm_Anchor")
    boss_rig = bpy.data.objects.get("BoC_SwarmBoss_P1_Rig")
    swarm_root = bpy.data.objects.get("BoC_Swarm_SwarmRoot")
    for r in (boss_rig, swarm_root):
        if r:
            r.parent = None
            r.scale = (0.86, 0.86, 0.86)

    # (a) Phase 1 Brain: teleports across Right Chamber (f=88..96), follows into Left Wing, SOLIDIFIES after Grenade #1 wipes Creepers!
    if boss_rig:
        for fr, loc, rz_deg in [
            (1,   ( 7.20, 3.30, 3.60), -98.0),
            (88,  ( 7.60, 3.40, 3.60), -94.0),
            (92,  ( 8.60, 4.95, 3.40), -74.0),  # Silent ghost teleport!
            (132, ( 8.60, 4.95, 3.40), -74.0),
            (195, (-1.80, 3.20, 2.65),  90.0),
            (260, (-7.60, 1.65, 2.25), 180.0),
            (318, (-7.60, 1.85, 2.15), 180.0),
            (375, (-7.60, 2.25, 2.00), 180.0),
        ]:
            boss_rig.location = loc
            boss_rig.rotation_euler = (math.radians(8.0), 0.0, math.radians(rz_deg))
            boss_rig.keyframe_insert(data_path="location", frame=fr)
            boss_rig.keyframe_insert(data_path="rotation_euler", frame=fr)

        for fr, a in [(1, 0.56), (87, 0.56), (90, 0.0), (93, 0.0), (97, 0.56), (318, 0.56), (348, 0.94), (375, 1.00)]:
            u.set_boc_object_alpha(boss_rig, a, frame=fr)

    # (b) 20 Creepers Swarm:
    #     5 Creepers get shot down individually by POV's Undertaker Revolver at f=51, 69, 87, 105, 123 (+1 at f=209)!
    #     Remaining 14 Creepers chase runners into Left Wing -> WIPED OUT COMPLETELY at f=303 by Lao Chen's Grenade #1!
    if swarm_root:
        for fr, loc, sc in [
            (1,   ( 6.80, 3.15, 3.45), 0.86),
            (45,  ( 7.15, 3.35, 2.55), 0.84),
            (126, ( 6.45, 3.35, 2.30), 0.80),
            (168, (-1.50, 3.20, 2.10), 0.68),
            (200, (-6.80, 3.10, 1.95), 0.66),
            (238, (-7.55, 2.55, 1.85), 0.68),
            (296, (-7.60, 1.95, 1.65), 0.72),
            (303, (-7.60, 1.95, 1.65), 0.72),
        ]:
            swarm_root.location = loc
            swarm_root.scale = (sc, sc, sc)
            swarm_root.keyframe_insert(data_path="location", frame=fr)
            swarm_root.keyframe_insert(data_path="scale", frame=fr)

        # Wipe ALL remaining Creepers on Grenade #1 detonation at f=303!
        set_vis_const(swarm_root, 1, True, recursive=True)
        set_vis_const(swarm_root, 303, False, recursive=True)

    # Identify individual Creepers inside swarm to shoot down with The Undertaker!
    creeper_roots = sorted(
        [o for o in col_boc.all_objects if "Creeper_" in o.name and o.parent == swarm_root],
        key=lambda o: o.name
    )
    # 6 Revolver shot frames: 5 in Right Chamber shootout + 1 point-blank in elevator doorway!
    shot_frames = [50, 68, 86, 104, 122, 208]
    # Pick 6 distinct Creepers that are killed & burst into crimson mist on each shot!
    kill_targets = creeper_roots[:6]
    # Override the 5 killed Creepers' flight paths briefly right before their death so each dives INTO the gun's aim line!
    kill_coords = [
        (7.15, 3.25, 2.25),  # Shot #1 (f=50)
        (6.75, 3.85, 2.55),  # Shot #2 (f=68)
        (6.90, 2.65, 2.15),  # Shot #3 (f=86)
        (6.55, 3.45, 2.40),  # Shot #4 (f=104)
        (6.15, 3.10, 2.10),  # Shot #5 (f=122)
        (-7.45, 3.75, 1.65), # Shot #6 point-blank in elevator doorway (f=208)!
    ]
    mat_pop, _ = make_emissive_mat("S02_CreeperPopMist_Mat", (0.55, 0.04, 0.03, 1.0), strength=3.5, blend_alpha=True)
    for ki, (sfr, kloc) in enumerate(zip(shot_frames, kill_coords)):
        if ki < len(kill_targets):
            kc = kill_targets[ki]
            # Detach this victim Creeper cleanly at sfr-14 so it swoops straight into the crosshair & POPS at sfr+1!
            kc.parent = None
            if kc.animation_data:
                kc.animation_data_clear()
            kc.scale = (0.76, 0.76, 0.76)
            set_vis_const(kc, 1, True, recursive=True)
            set_vis_const(kc, sfr + 2, False, recursive=True)
            # Swoop smoothly from swarm toward camera right into bullet impact!
            start_pt = (kloc[0] + (1.4 if ki < 5 else 0.0), kloc[1] + (-0.4 if ki < 5 else -1.8), kloc[2] + 0.85)
            for fr_k, pos in [(1, start_pt), (max(1, sfr - 18), start_pt), (sfr, kloc), (sfr + 1, kloc)]:
                kc.location = pos
                kc.keyframe_insert(data_path="location", frame=fr_k)

        # Spawn realistic dark-crimson Fresnel blood-mist burst at impact point (ZERO flat salmon cartoon blob!)
        m_pop = bpy.data.materials.new(f"S02_PopMist_{ki}_Mat")
        if hasattr(m_pop, "surface_render_method"):
            m_pop.surface_render_method = "BLENDED"
        ntp = m_pop.node_tree; ntp.nodes.clear()
        outp = ntp.nodes.new("ShaderNodeOutputMaterial")
        lwp = ntp.nodes.new("ShaderNodeLayerWeight"); lwp.inputs["Blend"].default_value = 0.55
        invp = ntp.nodes.new("ShaderNodeMath"); invp.operation = "SUBTRACT"; invp.inputs[0].default_value = 1.0
        ntp.links.new(lwp.outputs["Facing"], invp.inputs[1])
        tcp = ntp.nodes.new("ShaderNodeTexCoord")
        np_n = ntp.nodes.new("ShaderNodeTexNoise"); np_n.inputs["Scale"].default_value = 5.5; np_n.inputs["Detail"].default_value = 6.0
        ntp.links.new(tcp.outputs["Object"], np_n.inputs["Vector"])
        m1p = ntp.nodes.new("ShaderNodeMath"); m1p.operation = "MULTIPLY"
        ntp.links.new(invp.outputs["Value"], m1p.inputs[0]); ntp.links.new(np_n.outputs["Fac"], m1p.inputs[1])
        val_pf = ntp.nodes.new("ShaderNodeValue"); val_pf.outputs[0].default_value = 0.0
        m2p = ntp.nodes.new("ShaderNodeMath"); m2p.operation = "MULTIPLY"; m2p.use_clamp = True
        ntp.links.new(m1p.outputs["Value"], m2p.inputs[0]); ntp.links.new(val_pf.outputs[0], m2p.inputs[1])
        emp = ntp.nodes.new("ShaderNodeEmission"); emp.inputs["Color"].default_value = (0.28, 0.015, 0.012, 1.0); emp.inputs["Strength"].default_value = 1.2
        trp = ntp.nodes.new("ShaderNodeBsdfTransparent")
        mixp = ntp.nodes.new("ShaderNodeMixShader")
        ntp.links.new(m2p.outputs["Value"], mixp.inputs["Fac"])
        ntp.links.new(trp.outputs["BSDF"], mixp.inputs[1]); ntp.links.new(emp.outputs["Emission"], mixp.inputs[2])
        ntp.links.new(mixp.outputs["Shader"], outp.inputs["Surface"])

        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.18, location=kloc)
        pop_o = bpy.context.active_object
        pop_o.name = f"S02_CreeperPop_{ki:02d}"
        for v in pop_o.data.vertices:
            v.co *= 1.0 + 0.38 * math.sin(v.co.x * 22.0 + ki) * math.cos(v.co.z * 20.0)
        for p in pop_o.data.polygons:
            p.use_smooth = True
        pop_o.data.materials.append(m_pop)
        for c in list(pop_o.users_collection):
            c.objects.unlink(pop_o)
        col_fx.objects.link(pop_o)
        if hasattr(pop_o, "visible_shadow"):
            pop_o.visible_shadow = False
        set_vis_const(pop_o, 1, False)
        set_vis_const(pop_o, sfr + 1, True)
        set_vis_const(pop_o, sfr + 11, False)
        for fr_p, sc_p, fa_p in [(sfr + 1, 0.6, 1.4), (sfr + 4, 2.5, 1.1), (sfr + 10, 4.0, 0.0)]:
            pop_o.scale = (sc_p, sc_p, sc_p)
            pop_o.keyframe_insert(data_path="scale", frame=fr_p)
            val_pf.outputs[0].default_value = fa_p
            val_pf.outputs[0].keyframe_insert(data_path="default_value", frame=fr_p)

    # (c) Two foreground swooping Creepers for the 2 single-debuff hits at cage doorway!
    hit_creepers = []
    src_creeper = creeper_roots[-1] if creeper_roots else None
    if src_creeper:
        for hname in ("S02_HitCreeper_01_SlashLaoChen", "S02_HitCreeper_02_GrazePOV"):
            hroot = bpy.data.objects.new(hname, None)
            col_fx.objects.link(hroot)
            for ch in src_creeper.children_recursive:
                if ch.type == "MESH":
                    dup = ch.copy()
                    col_fx.objects.link(dup)
                    dup.parent = hroot
                    dup.matrix_local = ch.matrix_local.copy()
            hroot.scale = (0.78, 0.78, 0.78)
            hit_creepers.append(hroot)

    # 4. Create CONTAIN-03 POV Camera Rig (24mm) + Left Bio-Scanner + RIGHT-HAND UNDERTAKER REVOLVER + Darkness Vignette!
    lens_mm = 24.0
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=lens_mm, lamp_energy=380.0, lamp_spot_deg=68.0)
    scanner_root, scanner_led_mat = u.create_pov_left_scanner(col_shot, cam)
    scanner_root.scale = (0.82, 0.82, 0.82)
    gun_root, muzzle_flash, muzzle_light = u.create_pov_right_undertaker(col_shot, cam)
    vignette_pl, darkness_val = create_darkness_vignette_plane(col_fx, cam, lens_mm=lens_mm)

    # Right-hand Undertaker revolver starts HIDDEN until you snatch it off the mud at f=32!
    set_vis_const(gun_root, 1, False, recursive=True)
    set_vis_const(gun_root, 32, True, recursive=True)
    # Keep muzzle flash hidden except for crisp 2-frame bursts on each of the 6 revolver shots!
    set_vis_const(muzzle_flash, 1, False, recursive=True)
    for sfr in shot_frames:
        set_vis_const(muzzle_flash, sfr, True, recursive=True)
        set_vis_const(muzzle_flash, sfr + 2, False, recursive=True)
        for fr_m, en in [(sfr - 1, 0.0), (sfr, 520.0), (sfr + 1, 220.0), (sfr + 2, 0.0)]:
            muzzle_light.energy = en
            muzzle_light.keyframe_insert(data_path="energy", frame=fr_m)

    # Lock ALL 20 Creepers + 2 Hit-Creepers' golden-amber pupils straight onto POV!
    for obj in list(col_boc.all_objects) + hit_creepers:
        for con in list(obj.constraints):
            if con.type in {"TRACK_TO", "DAMPED_TRACK"}:
                con.target = rig
        if obj.type == "ARMATURE" and obj.pose:
            for pb in obj.pose.bones:
                for con in list(pb.constraints):
                    if con.type in {"TRACK_TO", "DAMPED_TRACK"}:
                        con.target = rig
        if (obj in hit_creepers) or (obj in creeper_roots):
            if not any(c.type in {"TRACK_TO", "DAMPED_TRACK"} for c in obj.constraints):
                ct = obj.constraints.new("TRACK_TO")
                ct.target = rig
                ct.track_axis = "TRACK_NEGATIVE_Y"
                ct.up_axis = "UP_Z"

    # Animate Hit-Creeper #1 (slashes Lao Chen left sleeve at f=202) & Hit-Creeper #2 (grazes goggles at f=215)
    if len(hit_creepers) == 2:
        hc1, hc2 = hit_creepers
        set_vis_const(hc1, 1, False, recursive=True)
        set_vis_const(hc1, 190, True, recursive=True)
        set_vis_const(hc1, 222, False, recursive=True)
        for fr, loc in [
            (190, (-7.45, 2.40, 2.20)),
            (198, (-7.15, 4.35, 1.75)),
            (203, (-6.92, 5.55, 1.48)),
            (212, (-6.35, 4.80, 1.85)),
            (222, (-5.80, 3.10, 2.15)),
        ]:
            hc1.location = loc
            hc1.keyframe_insert(data_path="location", frame=fr)

        set_vis_const(hc2, 1, False, recursive=True)
        set_vis_const(hc2, 204, True, recursive=True)
        set_vis_const(hc2, 228, False, recursive=True)
        for fr, loc in [
            (204, (-8.10, 2.30, 1.95)),
            (211, (-7.85, 4.55, 1.62)),
            (215, (-7.65, 6.22, 1.54)),
            (221, (-8.35, 5.15, 1.85)),
            (228, (-8.80, 3.20, 2.05)),
        ]:
            hc2.location = loc
            hc2.keyframe_insert(data_path="location", frame=fr)

    for fr, dv in [(1, 0.0), (213, 0.0), (217, 0.84), (229, 0.72), (241, 0.0), (375, 0.0)]:
        darkness_val.outputs[0].default_value = dv
        darkness_val.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    # 5. Combat VFX:
    #    (Bullet tracer is parented straight onto `POV_Undertaker_MuzzleFlash` so it always shoots cleanly out the barrel!)
    #    (a) Lao Chen's Grenade #1 Flying Ballistic Arc (`f=264..298`) + Realistic Turbulent Fireball & Sparks!
    samples, grenade_root = append_props_for_s02(col_fx)
    if grenade_root:
        set_vis_const(grenade_root, 1, False, recursive=True)
        set_vis_const(grenade_root, 264, True, recursive=True)
        set_vis_const(grenade_root, 299, False, recursive=True)
        for fr in range(264, 300, 2):
            t_g = (fr - 264) / 34.0
            gx = lerp(-7.15, -7.60, t_g)
            gy = lerp(5.75, 1.95, t_g)
            gz = lerp(1.52, 1.35, t_g) + 0.95 * math.sin(t_g * math.pi)
            grenade_root.location = (gx, gy, gz)
            grenade_root.rotation_euler = (fr * 0.35, fr * 0.22, fr * 0.18)
            grenade_root.keyframe_insert(data_path="location", frame=fr)
            grenade_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    mat_blast = bpy.data.materials.new("S02_BlastFireSmoke_Mat")
    if hasattr(mat_blast, "surface_render_method"):
        mat_blast.surface_render_method = "BLENDED"
    nt_b = mat_blast.node_tree
    nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    tc_b = nt_b.nodes.new("ShaderNodeTexCoord")
    lw_b = nt_b.nodes.new("ShaderNodeLayerWeight")
    lw_b.inputs["Blend"].default_value = 0.55
    n_b = nt_b.nodes.new("ShaderNodeTexNoise")
    n_b.inputs["Scale"].default_value = 3.8
    n_b.inputs["Detail"].default_value = 8.0
    n_b.inputs["Roughness"].default_value = 0.68
    nt_b.links.new(tc_b.outputs["Object"], n_b.inputs["Vector"])

    inv_f = nt_b.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
    nt_b.links.new(lw_b.outputs["Facing"], inv_f.inputs[1])
    edge_m = nt_b.nodes.new("ShaderNodeMath"); edge_m.operation = "MULTIPLY"
    nt_b.links.new(inv_f.outputs["Value"], edge_m.inputs[0])
    nt_b.links.new(n_b.outputs["Fac"], edge_m.inputs[1])
    val_bfade = nt_b.nodes.new("ShaderNodeValue"); val_bfade.name = "Blast_Alpha"
    val_bfade.outputs[0].default_value = 0.0
    a_mul = nt_b.nodes.new("ShaderNodeMath"); a_mul.operation = "MULTIPLY"; a_mul.use_clamp = True
    nt_b.links.new(edge_m.outputs["Value"], a_mul.inputs[0])
    nt_b.links.new(val_bfade.outputs[0], a_mul.inputs[1])

    ramp_b = nt_b.nodes.new("ShaderNodeValToRGB")
    ramp_b.color_ramp.elements[0].position = 0.25; ramp_b.color_ramp.elements[0].color = (0.02, 0.008, 0.006, 1.0)
    e_m1 = ramp_b.color_ramp.elements.new(0.55); e_m1.color = (0.62, 0.08, 0.01, 1.0)
    e_m2 = ramp_b.color_ramp.elements.new(0.78); e_m2.color = (1.00, 0.36, 0.03, 1.0)
    ramp_b.color_ramp.elements[3].position = 0.93; ramp_b.color_ramp.elements[3].color = (1.00, 0.80, 0.28, 1.0)
    nt_b.links.new(n_b.outputs["Fac"], ramp_b.inputs["Fac"])

    em_b = nt_b.nodes.new("ShaderNodeEmission")
    em_b.inputs["Strength"].default_value = 4.8
    nt_b.links.new(ramp_b.outputs["Color"], em_b.inputs["Color"])
    tr_b = nt_b.nodes.new("ShaderNodeBsdfTransparent")
    mix_b = nt_b.nodes.new("ShaderNodeMixShader")
    nt_b.links.new(a_mul.outputs["Value"], mix_b.inputs["Fac"])
    nt_b.links.new(tr_b.outputs["BSDF"], mix_b.inputs[1])
    nt_b.links.new(em_b.outputs["Emission"], mix_b.inputs[2])
    nt_b.links.new(mix_b.outputs["Shader"], out_b.inputs["Surface"])

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.45, location=(-7.60, 1.95, 1.45))
    blast_obj = bpy.context.active_object
    blast_obj.name = "S02_GrenadeBlast_Fireball"
    for v in blast_obj.data.vertices:
        p = v.co
        d = 1.0 + 0.32 * math.sin(p.x * 11.0) * math.cos(p.y * 10.0) + 0.22 * math.sin(p.z * 14.0 + p.x * 7.0)
        v.co *= d
    for p in blast_obj.data.polygons:
        p.use_smooth = True
    blast_obj.data.materials.append(mat_blast)
    for c in list(blast_obj.users_collection):
        c.objects.unlink(blast_obj)
    col_fx.objects.link(blast_obj)
    if hasattr(blast_obj, "visible_shadow"):
        blast_obj.visible_shadow = False

    set_vis_const(blast_obj, 1, False)
    set_vis_const(blast_obj, 298, True)
    set_vis_const(blast_obj, 322, False)
    for fr, sc, fac in [(298, 0.5, 1.65), (301, 2.8, 1.55), (306, 4.1, 0.95), (314, 5.2, 0.30), (321, 5.8, 0.0)]:
        blast_obj.scale = (sc, sc, sc)
        blast_obj.rotation_euler = (fr * 0.12, fr * 0.08, fr * 0.15)
        blast_obj.keyframe_insert(data_path="scale", frame=fr)
        blast_obj.keyframe_insert(data_path="rotation_euler", frame=fr)
        val_bfade.outputs[0].default_value = fac
        val_bfade.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    rng_sp = random.Random(202)
    mat_spark = make_emissive_mat("S02_BlastSpark_Mat", (1.0, 0.65, 0.16, 1.0), strength=32.0)
    for si in range(12):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-7.60, 1.95, 1.45))
        sp = bpy.context.active_object
        sp.name = f"S02_BlastSpark_{si:02d}"
        sp.scale = (0.018, 0.22, 0.018)
        sp.data.materials.append(mat_spark)
        for c in list(sp.users_collection):
            c.objects.unlink(sp)
        col_fx.objects.link(sp)
        dx = rng_sp.uniform(-1.6, 1.6)
        dy = rng_sp.uniform(0.8, 3.2)
        dz = rng_sp.uniform(-0.8, 1.4)
        set_vis_const(sp, 1, False)
        set_vis_const(sp, 299, True)
        set_vis_const(sp, 313, False)
        sp.rotation_euler = (math.atan2(dz, dy), 0.0, math.atan2(-dx, dy))
        for fr, t_sp in [(299, 0.0), (312, 1.0)]:
            sp.location = (-7.60 + dx * t_sp, 1.95 + dy * t_sp, 1.45 + dz * t_sp - 0.55 * t_sp * t_sp)
            sp.keyframe_insert(data_path="location", frame=fr)

    ld_b = bpy.data.lights.new("S02_GrenadeBlast_Light", type="POINT")
    ld_b.color = (1.0, 0.56, 0.18)
    ld_b.shadow_soft_size = 0.75
    lo_b = bpy.data.objects.new("S02_GrenadeBlast_Light", ld_b)
    col_fx.objects.link(lo_b)
    lo_b.location = (-7.60, 2.20, 1.55)
    for fr, en in [(1, 0.0), (297, 0.0), (299, 4800.0), (303, 2800.0), (310, 650.0), (322, 0.0), (375, 0.0)]:
        ld_b.energy = en
        ld_b.keyframe_insert(data_path="energy", frame=fr)

    #    (c) 3 Glowing Wet Tissue Samples tumbling INTO elevator floor grate (`f=310..344`)!
    sample_targets = [
        ((-7.65, 5.82, 0.03), (-7.95, 2.35, 1.40)),
        ((-7.38, 6.12, 0.03), (-7.35, 2.15, 1.60)),
        ((-8.02, 5.98, 0.03), (-7.70, 2.50, 1.30)),
    ]
    for idx, sobj in enumerate(samples[:3]):
        end_p, start_p = sample_targets[idx]
        f0 = 310 + idx * 4
        f_land = f0 + 20
        f_roll = f_land + 10
        set_vis_const(sobj, 1, False)
        set_vis_const(sobj, f0, True)
        for fr in range(f0, f_roll + 1, 2):
            if fr <= f_land:
                t_s = (fr - f0) / float(f_land - f0)
                sx = lerp(start_p[0], end_p[0] * 0.96 + start_p[0] * 0.04, t_s)
                sy = lerp(start_p[1], end_p[1] - 0.55, t_s)
                sz = lerp(start_p[2], 0.04, t_s) + 0.75 * math.sin(t_s * math.pi)
            else:
                t_r = (fr - f_land) / float(f_roll - f_land)
                sx = lerp(end_p[0] * 0.96 + start_p[0] * 0.04, end_p[0], smoothstep(t_r))
                sy = lerp(end_p[1] - 0.55, end_p[1], smoothstep(t_r))
                sz = 0.03 + 0.14 * abs(math.sin(t_r * math.pi)) * (1.0 - t_r)
            sobj.location = (sx, sy, sz)
            sobj.rotation_euler = (fr * 0.25, fr * 0.18, idx * 1.4 + fr * 0.12)
            sobj.keyframe_insert(data_path="location", frame=fr)
            sobj.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 6. First-Person CONTAIN-03 POV Camera Trajectory:
    #    f=1..38: Spot The Undertaker revolver beside Lao Zhao's glowing yellow hat -> crouch-snatch it!
    #    f=38..128: Whip back up & rapid-fire 5 shots popping Creepers!
    #    f=128..194: Sprint LEFT (-X) across T-junction -> into North-Wall Steel Elevator Cage -> spin 180 deg!
    #    f=194..375: Point-blank 6th shot -> Lao Chen throws Grenade #1 -> duck behind 1.0m steel skirt -> Tissue Samples -> Brain solidifies!
    pov_path = [
        (1,   ( 3.45, 2.35, 1.42)),  # Exact S01 f=186 handoff!
        (18,  ( 4.45, 2.85, 1.32)),  # Spotting The Undertaker gleaming in mud right next to helmet!
        (31,  ( 5.55, 3.25, 0.96)),  # Quick crouch-snatch grab!
        (44,  ( 4.45, 2.75, 1.48)),  # Rising back up with Undertaker revolver aimed!
        (124, ( 3.45, 2.65, 1.48)),  # Backpedaling slightly while popping 5 diving Creepers!
        (136, ( 2.50, 2.90, 1.52)),  # Whipping left (-X) to sprint back down T-crossbar!
        (158, (-2.60, 3.05, 1.54)),  # Full speed past T-junction heading LEFT!
        (178, (-7.15, 3.25, 1.54)),  # Cool-white steel elevator bay rushing up on right!
        (188, (-7.75, 5.45, 1.52)),  # Charging through open steel gate into elevator cage!
        (196, (-7.85, 6.45, 1.50)),  # Whipping 180 deg facing SOUTH (-Y) out open gate!
        (228, (-7.92, 6.72, 1.48)),
        (274, (-7.92, 6.82, 1.48)),  # Watching Lao Chen hurl Grenade #1!
        (290, (-7.90, 6.75, 0.86)),  # DUCKING DOWN behind 1.0m solid steel blast-shield skirt!
        (344, (-7.85, 6.65, 0.90)),  # Crouched watching 3 glowing Tissue Samples bounce onto grate!
        (375, (-7.80, 6.55, 1.38)),  # Rising slowly to see distant Brain solidifying for S03!
    ]
    aim_path = [
        (1,   ( 6.45, 3.00, 3.35)),  # Exact S01 f=186 handoff!
        (18,  ( 7.22, 3.68, 0.08)),  # Sharp glance down onto The Undertaker revolver next to yellow helmet!
        (32,  ( 7.22, 3.68, 0.08)),  # Snatching the gun!
        (50,  ( 7.15, 3.25, 2.25)),  # Shot #1 locked onto Creeper #1!
        (68,  ( 6.75, 3.85, 2.55)),  # Shot #2 tracking Creeper #2!
        (86,  ( 6.90, 2.65, 2.15)),  # Shot #3 tracking Creeper #3!
        (104, ( 6.55, 3.45, 2.40)),  # Shot #4 tracking Creeper #4!
        (122, ( 6.15, 3.10, 2.10)),  # Shot #5 tracking Creeper #5!
        (138, (-4.50, 3.40, 1.45)),  # Whipping LEFT (-X) down T-crossbar!
        (164, (-7.50, 4.20, 1.50)),  # Locking eyes onto glowing cool-white elevator bay!
        (182, (-7.55, 7.20, 1.48)),  # Turning into steel cage!
        (196, (-7.30, 3.50, 1.50)),  # Spinning 180 deg facing SOUTH (-Y): Creeper #1 slashes Lao Chen!
        (208, (-7.45, 3.75, 1.65)),  # Shot #6 point-blank in doorway!
        (220, (-7.55, 3.20, 1.55)),  # Creeper #2 grazes right goggle edge!
        (264, (-7.45, 2.50, 1.65)),  # Watching Lao Chen's Grenade #1 arc straight into remaining swarm!
        (294, (-7.60, 2.10, 1.15)),  # Ducking behind 1.0m steel skirt as blast hits!
        (334, (-7.65, 5.55, 0.18)),  # Glancing down at 3 glowing Tissue Samples on steel grate!
        (356, (-7.60, 2.10, 1.95)),  # Raising gaze back out into red-hazed tunnel!
        (375, (-7.60, 2.25, 2.00)),  # Locking onto solidifying Brain -> S03 Phase 2 split!
    ]

    for fr in range(1, 376):
        t_sec = (fr - 1) / 30.0
        px, py, pz = eval_catmull_path(pov_path, fr)
        ax, ay, az = eval_catmull_path(aim_path, fr)

        roll_deg, pitch_deg, yaw_deg = 0.0, 0.0, 0.0
        # 1. Revolver recoil kick on each of the 6 shots!
        gun_recoil = 0.0
        for sfr in shot_frames:
            if sfr <= fr <= sfr + 7:
                u_r = (fr - sfr) / 7.0
                rec = math.exp(-u_r * 3.8) * math.cos(u_r * math.pi * 0.5)
                gun_recoil = max(gun_recoil, rec)
                pitch_deg += 2.8 * rec
                roll_deg += -1.4 * rec

        # 2. Visceral first-person sprint shake ONLY during left retreat (f=132..192)!
        if 132 <= fr <= 192:
            w_in = smoothstep((fr - 132) / 8.0)
            w_out = 1.0 - smoothstep((fr - 180) / 12.0)
            sw = w_in * w_out
            ph = t_sec * math.pi * 3.05
            pz += (0.105 * (abs(math.sin(ph)) ** 0.72) - 0.050) * sw
            py += 0.065 * math.sin(ph * 0.5) * sw
            turn_bank = -5.0 * math.exp(-((fr - 180) / 6.0) ** 2)
            roll_deg += (4.6 * math.sin(ph * 0.5) + 1.1 * math.sin(ph * 1.5)) * sw + turn_bank
            pitch_deg += (-2.4 * ((1.0 - abs(math.sin(ph))) ** 1.6) + 0.8 * math.cos(ph * 2.0)) * sw
            yaw_deg += 1.1 * math.cos(ph * 0.5) * sw
        # 3. Creeper #2 goggle graze jolt (f=214..221)
        elif 214 <= fr <= 221:
            imp = math.exp(-((fr - 215.5) / 2.2) ** 2)
            roll_deg += -7.5 * imp
            pitch_deg += 3.2 * imp
        # 4. Grenade #1 heavy blast shockwave shake (f=298..312)!
        elif 298 <= fr <= 312:
            sh = math.exp(-((fr - 299.5) / 4.2) ** 2)
            roll_deg += 6.5 * sh * math.sin(fr * 19.0)
            pitch_deg += 4.2 * sh * math.cos(fr * 23.0)
            pz += 0.045 * sh * math.sin(fr * 27.0)

        # Left handheld Bio-Scanner ergonomics (screen facing INWARD & UPWARD at eyes)
        if 132 <= fr <= 192:
            ph_s = t_sec * math.pi * 3.05 - 0.55
            sx = -0.238 + 0.015 * math.sin(ph_s * 0.5)
            sy = -0.186 + 0.026 * abs(math.sin(ph_s)) - 0.012
            srx = -22.0 + 6.0 * math.sin(ph_s)
        elif 282 <= fr <= 345:
            sx, sy, srx = -0.252, -0.255, -10.0
        else:
            sx, sy, srx = -0.242, -0.205, -20.0
        scanner_root.location = (sx, sy, -0.455)
        scanner_root.rotation_euler = (math.radians(srx), math.radians(24.0), math.radians(-14.0))

        # Right-hand Undertaker Revolver pose: rises cleanly from grab (f=32..42), recoils crisply on every shot,
        # pumps naturally while sprinting left, lowers while ducking behind blast-shield!
        if fr < 42:
            u_up = smoothstep((fr - 32) / 10.0)
            gx, gy, gz = lerp(0.24, 0.175, u_up), lerp(-0.34, -0.135, u_up), lerp(-0.36, -0.40, u_up)
            grx, gry, grz = lerp(-32.0, 2.0, u_up), 10.0, 3.0
        elif 132 <= fr <= 192:
            ph_g = t_sec * math.pi * 3.05 + 0.45
            gx = 0.195 - 0.018 * math.sin(ph_g * 0.5)
            gy = -0.165 + 0.028 * abs(math.sin(ph_g)) - 0.014
            gz = -0.415 + 0.016 * math.cos(ph_g)
            grx, gry, grz = -12.0 + 7.0 * math.sin(ph_g), 18.0, 8.0
        elif 282 <= fr <= 345:
            gx, gy, gz = 0.215, -0.245, -0.40
            grx, gry, grz = -24.0, 16.0, 10.0
        else:
            # Active aiming stance with snappy upward muzzle climb on each shot!
            gx = 0.175
            gy = -0.135 + 0.022 * gun_recoil
            gz = -0.400 + 0.042 * gun_recoil
            grx = 2.0 + 18.0 * gun_recoil
            gry = 10.0 - 3.0 * gun_recoil
            grz = 3.0 - 4.0 * gun_recoil
        gun_root.location = (gx, gy, gz)
        gun_root.rotation_euler = (math.radians(grx), math.radians(gry), math.radians(grz))

        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)
        scanner_root.keyframe_insert(data_path="location", frame=fr)
        scanner_root.keyframe_insert(data_path="rotation_euler", frame=fr)
        gun_root.keyframe_insert(data_path="location", frame=fr)
        gun_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    led_bsdf = next((n for n in scanner_led_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if led_bsdf:
        for fr in range(1, 376, 4):
            led_bsdf.inputs["Emission Strength"].default_value = 18.0 if ((fr // 4) % 2 == 0) else 1.5
            led_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    ld_sw = bpy.data.lights.new("S02_LeftCorridor_SwarmRim", type="POINT")
    ld_sw.color = (1.0, 0.22, 0.10)
    ld_sw.energy = 260.0
    ld_sw.shadow_soft_size = 1.1
    lo_sw = bpy.data.objects.new("S02_LeftCorridor_SwarmRim", ld_sw)
    col_shot.objects.link(lo_sw)
    lo_sw.location = (-7.60, 0.40, 3.20)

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
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT02_BLEND, compress=True)
    print(f"[SAVED SHOT 02] {OUT_SHOT02_BLEND}")

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot02_gif")
        kfs = [
            (24,  "s02_kf1_f024_spot_undertaker.png"),
            (50,  "s02_kf2_f050_shoot_creeper_blam.png"),
            (105, "s02_kf3_f105_creeper_pop_mist.png"),
            (164, "s02_kf4_f164_retreat_left_elevator.png"),
            (208, "s02_kf5_f208_doorway_last_shot.png"),
            (301, "s02_kf6_f301_grenade_wipeout.png"),
            (372, "s02_kf7_f372_brain_solidifies_s03.png"),
        ]
        u.render_rough_gif(
            OUT_SHOT02_GIF,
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
    build_shot02(render_preview=do_preview, extra_kf_dir=kf_dir)
