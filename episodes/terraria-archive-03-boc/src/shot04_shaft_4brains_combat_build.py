"""
EP03 Shot 04 — 《高潮：垂直竖井急升 → 四脑 1 真 3 假穿墙 → 双管信号枪连射引燃真身 → 手榴弹唯一击退 → 3 幻象急速凝实二次反扑》
Timeline: 0:28.2 – 0:49.7 (Frames 1..645 @ 30fps, 21.5s) — Scene B (`master_elevator_shaft_v1.blend`)

4 High-Contrast Camera Cuts (every 4.5–6.0s):
  - S04a (f=  1..135,  0.0– 4.5s): Wide interior pan (`22mm`): 1 Real (alpha=1.0) + 3 Translucent Ghost Split-Brains
                                    (alpha=0.38) phase straight through the wet crimson vertical shaft walls!
  - S04b (f=136..315,  4.5–10.5s): Over-shoulder on Lao Chen (`28mm`): panic double-barrel Flare Gun shots!
                                    Shot #1 pierces Left Ghost with ZERO reaction; Shot #2 pierces Front-Lower Real Brain
                                    & ignites it in roaring orange-red magnesium fire (`On Fire!` — ONLY it burns!)!
  - S04c (f=316..480, 10.5–16.0s): Vertical top-down over cage rail (`24mm`): Lao Chen drops his LAST Grenade #2 straight
                                    into the burning Real Brain's heart -> BOOM! Massive knockback (`8 · Very strong`)
                                    blasts the burning Real Brain -7.5m down the abyss while 3 Ghosts stay unmoved!
  - S04d (f=481..645, 16.0–21.5s): Interior wide (`22mm`): Enraged burning Real Brain rockets back up from the abyss
                                    while ALL 3 Ghost Illusions rapidly solidify (`alpha 0.38 -> 0.90`, Expert/1.4.4!)
                                    closing in on all 4 sides of the ascending steel cage -> handoff to S05!

Output:
  - episodes/terraria-archive-03-boc/shots/shot04_shaft_4brains_combat.blend
  - episodes/terraria-archive-03-boc/previews/shot04_rough_preview.gif (when --preview passed)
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

OUT_SHOT04_BLEND = os.path.join(u.SHOTS_DIR, "shot04_shaft_4brains_combat.blend")
OUT_SHOT04_GIF = os.path.join(u.PREVIEWS_DIR, "shot04_rough_preview.gif")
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


def make_emissive_mat(name, rgba, strength=20.0, blend_alpha=False):
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = strength
    if blend_alpha:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = 0.0
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        return m, mix
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def make_turbulent_fire_mat(name, strength=6.5):
    """Procedural Fresnel + 3D Noise fiery orange-red magnesium flame shader (for `On Fire!` & Grenade #2 blast!)."""
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.55
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4.2
    n.inputs["Detail"].default_value = 7.0
    n.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

    inv_f = nt.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    edge_m = nt.nodes.new("ShaderNodeMath"); edge_m.operation = "MULTIPLY"
    nt.links.new(inv_f.outputs["Value"], edge_m.inputs[0])
    nt.links.new(n.outputs["Fac"], edge_m.inputs[1])

    val_a = nt.nodes.new("ShaderNodeValue"); val_a.name = "Fire_Alpha"
    val_a.outputs[0].default_value = 0.0
    a_mul = nt.nodes.new("ShaderNodeMath"); a_mul.operation = "MULTIPLY"; a_mul.use_clamp = True
    nt.links.new(edge_m.outputs["Value"], a_mul.inputs[0])
    nt.links.new(val_a.outputs[0], a_mul.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24; ramp.color_ramp.elements[0].color = (0.04, 0.008, 0.004, 1.0)
    e1 = ramp.color_ramp.elements.new(0.52); e1.color = (0.85, 0.14, 0.01, 1.0)
    e2 = ramp.color_ramp.elements.new(0.76); e2.color = (1.00, 0.44, 0.04, 1.0)
    ramp.color_ramp.elements[3].position = 0.92; ramp.color_ramp.elements[3].color = (1.00, 0.88, 0.36, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(a_mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, val_a, mp


def duplicate_p2_brain(src_rig, col, prefix):
    """Deep-duplicate a rigged Phase 2 Split-Brain hierarchy so 4 independent Brains can have separate alpha & motion!"""
    new_rig = src_rig.copy()
    new_rig.data = src_rig.data.copy()
    new_rig.name = f"{prefix}_Rig"
    if new_rig.animation_data:
        new_rig.animation_data_clear()
    col.objects.link(new_rig)

    for ch in src_rig.children:
        dup = ch.copy()
        dup.name = f"{prefix}_{ch.name.replace('BoC_Phase2_Hero_', '')}"
        if dup.animation_data:
            dup.animation_data_clear()
        col.objects.link(dup)
        dup.parent = new_rig
        dup.parent_type = ch.parent_type
        if ch.parent_type == "BONE":
            dup.parent_bone = ch.parent_bone
        dup.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        dup.location = ch.location.copy()
        dup.rotation_euler = ch.rotation_euler.copy()
        dup.scale = ch.scale.copy()
        # Rebind Armature modifier to the new rig!
        for mod in dup.modifiers:
            if mod.type == "ARMATURE":
                mod.object = new_rig
    return new_rig


def build_on_fire_envelope(col, parent_rig):
    """Build multi-layered roaring orange-red magnesium `On Fire!` flames + rising sparks + flickering light around Real Brain!"""
    fire_root = bpy.data.objects.new("S04_RealBrain_OnFire_Root", None)
    col.objects.link(fire_root)
    fire_root.parent = parent_rig
    fire_root.location = (0.0, 0.0, 0.0)

    mat_fire, val_fa, mp_fire = make_turbulent_fire_mat("S04_MagnesiumOnFire_Mat", strength=4.2)
    # 5 licking flame lobes wrapping tightly around the left/right lobes & exposed Crimson Heart!
    lobe_specs = [
        ("Flame_Center", ( 0.00, -0.15,  0.35), (0.95, 0.85, 1.35)),
        ("Flame_Left",   (-0.85, -0.05,  0.40), (0.78, 0.72, 1.25)),
        ("Flame_Right",  ( 0.85, -0.05,  0.40), (0.78, 0.72, 1.25)),
        ("Flame_TopL",   (-0.45,  0.10,  1.05), (0.65, 0.60, 1.15)),
        ("Flame_TopR",   ( 0.45,  0.10,  1.05), (0.65, 0.60, 1.15)),
    ]
    for fn, loc, sc in lobe_specs:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.62, location=(0, 0, 0))
        fo = bpy.context.active_object
        fo.name = f"S04_{fn}"
        for v in fo.data.vertices:
            p = v.co
            # Taper upward like roaring licking flames!
            t_up = max(0.0, (p.z + 0.62) / 1.24)
            taper = 1.0 - 0.55 * (t_up ** 1.4)
            wisp = 1.0 + 0.28 * math.sin(p.z * 9.0 + p.x * 7.0) * math.cos(p.y * 8.0)
            v.co.x *= taper * wisp * sc[0]
            v.co.y *= taper * wisp * sc[1]
            v.co.z *= wisp * sc[2]
        for p in fo.data.polygons:
            p.use_smooth = True
        fo.data.materials.append(mat_fire)
        for c in list(fo.users_collection):
            c.objects.unlink(fo)
        col.objects.link(fo)
        fo.parent = fire_root
        fo.location = loc
        if hasattr(fo, "visible_shadow"):
            fo.visible_shadow = False

    # Flickering orange magnesium firelight illuminating ONLY the burning Real Brain & nearby cage bars!
    ld_f = bpy.data.lights.new("S04_RealBrain_FireLight", type="POINT")
    ld_f.color = (1.0, 0.40, 0.08)
    ld_f.energy = 0.0
    ld_f.shadow_soft_size = 0.65
    lo_f = bpy.data.objects.new("S04_RealBrain_FireLight", ld_f)
    col.objects.link(lo_f)
    lo_f.parent = fire_root
    lo_f.location = (0.0, -0.65, 0.45)

    return fire_root, val_fa, mp_fire, ld_f


def append_props_for_s04(col, cage_root):
    wanted = ["Prop_TissueSample_01", "Prop_TissueSample_02", "Prop_TissueSample_03", "Prop_FragGrenade_02"]
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted or n.startswith("Prop_FragGrenade_02_")]
    coords = [(-0.05, -0.53, 0.03), (0.22, -0.23, 0.03), (-0.42, -0.37, 0.03)]
    si = 0
    grenade_root = bpy.data.objects.get("Prop_FragGrenade_02")
    for obj in dt.objects:
        if obj is None:
            continue
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        if obj.name.startswith("Prop_TissueSample_"):
            obj.parent = cage_root
            obj.location = coords[si % len(coords)]
            obj.rotation_euler = (0.1, 0.0, si * 1.4)
            si += 1
    return grenade_root


def build_shot04(render_preview=False, extra_kf_dir=None):
    # 1. Load Scene B: Origin-Locked Elevator Cage + 12m Looping Vertical Shaft!
    scene = u.load_env_base(u.ENV_SHAFT_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=645, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("04_Shot04_Camera_And_Blocking")
    col_brains = bpy.data.collections.new("05_Shot04_Four_SplitBrains")
    col_fx = bpy.data.collections.new("06_Shot04_Combat_VFX")
    for c in (col_shot, col_brains, col_fx):
        scene.collection.children.link(c)

    cage_root = bpy.data.objects.get("Shaft_ElevatorCage_Origin")
    loop_root = bpy.data.objects.get("Shaft_LoopScroll_Root")
    swing_lamp = bpy.data.objects.get("Shaft_ElevatorCage_Origin_SwingingLamp")
    lever_obj = bpy.data.objects.get("Shaft_ElevatorCage_Origin_AscentLever")

    # Clear any showcase animation on Shaft_Concrete_Blend & lock 0.0 (100% wet crimson flesh-rock throughout S04!)
    mat_sw = bpy.data.materials.get("EP03_ShaftWall_BiomeSwitch_Mat")
    if mat_sw and mat_sw.node_tree:
        if mat_sw.node_tree.animation_data:
            mat_sw.node_tree.animation_data_clear()
        vb = mat_sw.node_tree.nodes.get("Shaft_Concrete_Blend")
        if vb:
            vb.outputs[0].default_value = 0.0

    # Keep Ascent Lever locked DOWN (-50 deg) and animate continuous rapid shaft scrolling + lamp swing across 1..645!
    if lever_obj:
        lever_obj.rotation_euler.y = math.radians(-50.0)
    if loop_root:
        if loop_root.animation_data:
            loop_root.animation_data_clear()
        # Seamless 12m modulo scroll at ~8.5 m/s (cycles cleanly every 42 frames!)
        for fr in range(1, 646):
            loop_root.location.z = -((fr * 0.2857) % 12.0)
            loop_root.keyframe_insert(data_path="location", index=2, frame=fr)
        if loop_root.animation_data and loop_root.animation_data.action:
            act = loop_root.animation_data.action
            fcurves = list(getattr(act, "fcurves", []))
            if hasattr(act, "layers"):
                for layer in act.layers:
                    for strip in layer.strips:
                        for bag in getattr(strip, "channelbags", []):
                            fcurves.extend(bag.fcurves)
            for fc in fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    if swing_lamp:
        if swing_lamp.animation_data:
            swing_lamp.animation_data_clear()
        for fr in range(1, 646, 4):
            ang = 11.0 * math.sin(fr * 0.22) + 4.0 * math.cos(fr * 0.37)
            swing_lamp.rotation_euler = (math.radians(ang), math.radians(ang * 0.55), 0.0)
            swing_lamp.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Keep the 3 Tissue Samples on steel cage floor grate + append Grenade #2 flying prop
    grenade2 = append_props_for_s04(col_fx, cage_root)

    # 2. Append Lao Chen V2 (with S02 torn sleeve ichor + ONLY Grenade #2 left on chest!) + S04 Mixamo Actions
    s04_actions = [
        "EP03_03_S01_Terrified_20Eyes",
        "EP03_08a_S04_Panic_Double_Flare",
        "EP03_08b_S04_Drop_Last_Grenade",
    ]
    arm, _, acts = u.append_laochen_with_actions(s04_actions, ichor_glow=1.4)
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj:
        ichor_obj.hide_viewport = False
        ichor_obj.hide_render = False
    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    chest_g2 = bpy.data.objects.get("LaoChen_Chest_Grenade_02")
    holster_fg = bpy.data.objects.get("LaoChen_Holster_FlareGun")
    hand_fg = bpy.data.objects.get("LaoChen_Hand_FlareGun")
    hand_g = bpy.data.objects.get("LaoChen_Hand_Grenade")
    if chest_g1:
        set_vis_const(chest_g1, 1, False, recursive=True)

    # Weapon swaps: Flare Gun drawn in S04b (`f=136..315`), Last Grenade #2 pulled in S04c (`f=325`) & dropped (`f=362`)!
    if holster_fg:
        set_vis_const(holster_fg, 1, True, recursive=True)
        set_vis_const(holster_fg, 136, False, recursive=True)
        set_vis_const(holster_fg, 316, True, recursive=True)
    if hand_fg:
        set_vis_const(hand_fg, 1, False, recursive=True)
        set_vis_const(hand_fg, 136, True, recursive=True)
        set_vis_const(hand_fg, 316, False, recursive=True)
    if chest_g2:
        set_vis_const(chest_g2, 1, True, recursive=True)
        set_vis_const(chest_g2, 325, False, recursive=True)
    if hand_g:
        set_vis_const(hand_g, 1, False, recursive=True)
        set_vis_const(hand_g, 325, True, recursive=True)
        set_vis_const(hand_g, 362, False, recursive=True)

    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],    "start": 1,   "end": 140, "act_start": 40.0, "act_end": 160.0, "blend_in": 0.0},
        {"action": acts["EP03_08a_S04_Panic_Double_Flare"], "start": 135, "end": 318, "repeat": 2.4,                       "blend_in": 6.0},
        {"action": acts["EP03_08b_S04_Drop_Last_Grenade"],  "start": 314, "end": 482, "act_start": 1.0,  "act_end": 95.0,  "blend_in": 6.0},
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],    "start": 476, "end": 645, "act_start": 80.0, "act_end": 220.0, "blend_in": 8.0},
    ])

    # Lao Chen inside origin-locked steel cage (X ∈ [-0.85, +0.85], Y ∈ [-0.85, +0.85]):
    # S04a: Front-right looking out (-Y) at 4 emerging Brains
    # S04b: Steps center-front turning left for Flare #1 (Ghost L, f=172), then pivoting right-front for Flare #2 (Real Brain, f=226)!
    # S04c: Steps to front-right rail (0.42, -0.62) leaning over to drop Last Grenade #2 (f=362)!
    # S04d: Recoils back-right as all 4 solidified Brains scrape the iron bars!
    lc_keys = [
        (1,   ( 0.36, -0.35, 0.0),   -8.0),
        (134, ( 0.36, -0.35, 0.0),  -12.0),
        (158, ( 0.25, -0.45, 0.0),  -52.0),  # Aims Flare #1 LEFT toward Ghost_L!
        (195, ( 0.25, -0.45, 0.0),  -52.0),
        (220, ( 0.28, -0.52, 0.0),   -4.0),  # Swings Flare #2 FRONT-DOWN onto Real Brain!
        (315, ( 0.28, -0.52, 0.0),   -4.0),
        (345, ( 0.44, -0.64, 0.0),   -8.0),  # Leaning over front rail to drop Last Grenade #2!
        (478, ( 0.44, -0.52, 0.0),   -8.0),
        (520, ( 0.38,  0.10, 0.0),  -16.0),  # Recoiling back inside cage as all 4 Brains close in!
        (645, ( 0.35,  0.22, 0.0),  -18.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 3. Spawn 4 Independent Phase 2 Split-Brains (1 Real Solid + 3 Ghost Illusions)!
    _, col_p2_src, _ = u.append_boc_collection("02_BoC_Phase2_SplitHeart_Master", "S04_P2_TempAnchor")
    src_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    if src_rig:
        src_rig.parent = None
        if src_rig.animation_data:
            src_rig.animation_data_clear()
        # Move source rig into col_brains as `S04_Brain_Real`
        brain_real = src_rig
        brain_real.name = "S04_Brain_Real_Rig"
        for o in [brain_real] + list(brain_real.children_recursive):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col_brains.objects.link(o)
    else:
        raise RuntimeError("Failed to append BoC_Phase2_Hero_Rig")

    brain_gl = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostL")
    brain_gr = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostR")
    brain_gu = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostU")
    all_brains = [brain_real, brain_gl, brain_gr, brain_gu]
    for br in all_brains:
        br.scale = (0.76, 0.76, 0.76)

    # Animate heavy pulsing Crimson Heart beat on all 4 Split-Brains!
    for bi, br in enumerate(all_brains):
        pb_h = br.pose.bones.get("Heart_Core")
        if pb_h:
            for fr in range(1, 646, 4):
                beat = 1.0 + 0.10 * (max(0.0, math.sin(fr * 0.42 + bi * 1.1)) ** 3.0)
                pb_h.scale = (beat, beat, beat)
                pb_h.keyframe_insert(data_path="scale", frame=fr)

    # (a) S04_Brain_Real (TRUE BOSS — Solid alpha=1.0, Ignited `On Fire!` at f=234, Blasted -7.5m DOWN by Grenade #2 at f=395, Rockets back UP enraged at f=485..645!)
    u.set_boc_object_alpha(brain_real, 0.0, frame=1)
    u.set_boc_object_alpha(brain_real, 0.0, frame=26)
    u.set_boc_object_alpha(brain_real, 1.0, frame=46)
    u.set_boc_object_alpha(brain_real, 1.0, frame=645)
    for fr, loc, rot_deg in [
        (1,   ( 0.00, -4.60,  1.05), (  6, 0, 180)),  # Hidden behind crimson rock wall
        (28,  ( 0.00, -4.40,  1.05), (  6, 0, 180)),
        (56,  ( 0.00, -2.75,  1.15), (  8, 0, 180)),  # Phases straight out of front wall cleanly ABOVE 1.0m steel skirt!
        (135, ( 0.00, -2.65,  1.15), (  8, 0, 180)),
        (234, ( 0.05, -2.75,  1.10), (  6, 0, 180)),  # HIT BY FLARE #2 -> IGNITES `ON FIRE!`
        (315, ( 0.05, -2.70, -0.55), (  4, 0, 180)),  # Drops below cage as elevator pulls away (`7m` safe distance for Grenade #2!)
        (360, ( 0.00, -2.35, -3.55), ( 35, 0, 180)),  # Hovering directly below front rail, Heart-Eye glaring UP!
        (394, ( 0.00, -2.30, -3.45), ( 35, 0, 180)),  # GRENADE #2 DETONATES RIGHT IN ITS HEART!!
        (418, ( 0.15, -2.55, -7.85), ( 58, 12, 170)), # MASSIVE KNOCKBACK (`8 · Very strong`) BLASTED DOWN THE SHAFT!!
        (465, ( 0.05, -2.50,-11.40), ( 42, -8, 182)), # Reaches bottom abyss recoil peak!
        (485, ( 0.05, -2.50,-10.80), ( 36,  0, 180)), # Enraged counter-charge begins!
        (545, ( 0.00, -2.25, -2.85), ( 24,  0, 180)), # ROCKETS BACK UPWARD BLAZING WITH RAGE!!
        (610, ( 0.00, -1.95,  1.25), (  8,  0, 180)), # Scraping right against the front iron bars!
        (645, ( 0.00, -1.85,  1.35), (  6,  0, 180)),
    ]:
        brain_real.location = loc
        brain_real.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        brain_real.keyframe_insert(data_path="location", frame=fr)
        brain_real.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Build roaring `On Fire!` flame envelope + flickering orange light attached ONLY to `S04_Brain_Real_Rig`!
    fire_root, val_fa, mp_fire, ld_fire = build_on_fire_envelope(col_fx, brain_real)
    set_vis_const(fire_root, 1, False, recursive=True)
    set_vis_const(fire_root, 234, True, recursive=True)
    for fr in range(233, 646, 3):
        if fr < 234:
            fa, en = 0.0, 0.0
        else:
            ramp_in = smoothstep((fr - 234) / 10.0)
            flick = 0.85 + 0.30 * math.sin(fr * 1.7) * math.cos(fr * 0.9)
            fa = 0.92 * ramp_in * (0.9 + 0.15 * math.sin(fr * 1.3))
            en = 1150.0 * ramp_in * flick
        val_fa.outputs[0].default_value = fa
        val_fa.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        ld_fire.energy = en
        ld_fire.keyframe_insert(data_path="energy", frame=fr)
        mp_fire.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.14))
        mp_fire.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)

    # (b) 3 Ghost Illusions (alpha = 0.38 translucent in S04a/b/c -> RAPIDLY SOLIDIFY 0.38 -> 0.90 in S04d after Real Brain takes grenade damage!)
    ghost_specs = [
        (brain_gl, [
            (1,   (-4.40, -1.80, 1.55), ( 4, 0, -135)),
            (28,  (-4.20, -1.75, 1.55), ( 4, 0, -135)),
            (58,  (-2.55, -1.55, 1.55), ( 4, 0, -125)),  # Phases out of LEFT shaft wall!
            (180, (-2.50, -1.60, 1.55), ( 4, 0, -125)),  # Pierced by Flare #1 with ZERO flinch/fire!
            (480, (-2.50, -1.50, 1.45), ( 4, 0, -122)),  # Unmoved by Grenade #2!
            (565, (-2.10, -1.05, 1.45), ( 4, 0, -112)),  # Rapidly solidifying & closing in on left bars!
            (645, (-1.92, -0.75, 1.48), ( 4, 0, -104)),
        ]),
        (brain_gr, [
            (1,   ( 4.40, -1.80, 1.55), ( 4, 0,  135)),
            (28,  ( 4.20, -1.75, 1.55), ( 4, 0,  135)),
            (58,  ( 2.55, -1.55, 1.55), ( 4, 0,  125)),  # Phases out of RIGHT shaft wall!
            (480, ( 2.50, -1.50, 1.45), ( 4, 0,  122)),
            (565, ( 2.10, -1.05, 1.45), ( 4, 0,  112)),  # Rapidly solidifying & closing in on right bars!
            (645, ( 1.92, -0.75, 1.48), ( 4, 0,  104)),
        ]),
        (brain_gu, [
            (1,   ( 0.15, -4.50, 3.30), (-16, 0, 180)),
            (28,  ( 0.15, -4.30, 3.25), (-16, 0, 180)),
            (60,  ( 0.15, -2.70, 2.85), (-18, 0, 180)),  # Phases out of UPPER-FRONT shaft wall!
            (480, ( 0.15, -2.65, 2.75), (-18, 0, 180)),
            (565, ( 0.10, -2.15, 2.45), (-22, 0, 180)),  # Rapidly solidifying & descending!
            (645, ( 0.10, -1.92, 2.35), (-24, 0, 180)),
        ]),
    ]
    for g_rig, klist in ghost_specs:
        for fr, loc, rdeg in klist:
            g_rig.location = loc
            g_rig.rotation_euler = tuple(math.radians(a) for a in rdeg)
            g_rig.keyframe_insert(data_path="location", frame=fr)
            g_rig.keyframe_insert(data_path="rotation_euler", frame=fr)
        # Translucent 0.38 during S04a/b/c -> RAPIDLY SOLIDIFIES 0.38 -> 0.90 in S04d (`f=485..615`)!
        for fr, av in [(1, 0.0), (26, 0.0), (50, 0.38), (485, 0.38), (565, 0.76), (625, 0.90), (645, 0.92)]:
            u.set_boc_object_alpha(g_rig, av, frame=fr)

    # 4. Combat VFX:
    #    (a) Double-Barrel Flare Shot #1 (pierces Left Ghost harmlessly -> sticks wall!) & Shot #2 (pierces Real Brain -> IGNITES!)
    def build_flare(name, f_fire, p_start, p_hit, p_wall):
        mf = make_emissive_mat(f"{name}_Core_Mat", (1.0, 0.25, 0.06, 1.0), strength=46.0)
        ms, smix = make_emissive_mat(f"{name}_Streak_Mat", (1.0, 0.36, 0.08, 1.0), strength=24.0, blend_alpha=True)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=0.06, location=(0, 0, 0))
        fo = bpy.context.active_object; fo.name = name
        fo.data.materials.append(mf)
        for c in list(fo.users_collection):
            c.objects.unlink(fo)
        col_fx.objects.link(fo)
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.022, depth=2.2, location=(-1.1, 0, 0), rotation=(0, math.radians(90), 0))
        st = bpy.context.active_object; st.name = f"{name}_Streak"
        st.data.materials.append(ms)
        for c in list(st.users_collection):
            c.objects.unlink(st)
        col_fx.objects.link(st); st.parent = fo
        if hasattr(st, "visible_shadow"):
            st.visible_shadow = False
        ld = bpy.data.lights.new(f"{name}_Light", type="POINT")
        ld.color = (1.0, 0.28, 0.08); ld.energy = 750.0; ld.shadow_soft_size = 0.22
        lo = bpy.data.objects.new(f"{name}_Light", ld)
        col_fx.objects.link(lo); lo.parent = fo

        dvec = (Vector(p_wall) - Vector(p_start)).normalized()
        fo.rotation_euler = dvec.to_track_quat("X", "Z").to_euler()
        set_vis_const(fo, 1, False, recursive=True)
        set_vis_const(fo, f_fire, True, recursive=True)
        set_vis_const(fo, f_fire + 58, False, recursive=True)
        for fr, fv in [(f_fire - 1, 0.0), (f_fire, 0.85), (f_fire + 10, 0.72), (f_fire + 16, 0.0)]:
            smix.inputs["Fac"].default_value = fv
            smix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=fr)
        for fr, pos in [(f_fire, p_start), (f_fire + 8, p_hit), (f_fire + 13, p_wall), (f_fire + 58, p_wall)]:
            fo.location = pos
            fo.keyframe_insert(data_path="location", frame=fr)

    build_flare("S04_Flare_Shot1_GhostL", 172, (0.10, -0.78, 1.48), (-2.50, -1.60, 1.55), (-3.55, -2.05, 1.60))
    build_flare("S04_Flare_Shot2_Real",   226, (0.20, -0.82, 1.44), ( 0.05, -2.75, 1.10), (-0.05, -3.55, 0.95))

    #    (b) Last Grenade #2 Vertical Drop (`f=362..394`) + Massive Non-Destructive Knockback Detonation (`f=394..422`)!
    if grenade2:
        set_vis_const(grenade2, 1, False, recursive=True)
        set_vis_const(grenade2, 362, True, recursive=True)
        set_vis_const(grenade2, 395, False, recursive=True)
        for fr in range(362, 396, 2):
            t_d = (fr - 362) / 32.0
            grenade2.location = (
                lerp(0.32, 0.00, t_d),
                lerp(-1.28, -2.30, t_d),
                lerp(1.38, -3.45, t_d ** 1.65),
            )
            grenade2.rotation_euler = (fr * 0.4, fr * 0.25, fr * 0.3)
            grenade2.keyframe_insert(data_path="location", frame=fr)
            grenade2.keyframe_insert(data_path="rotation_euler", frame=fr)

    mat_b2, val_b2, _ = make_turbulent_fire_mat("S04_Grenade2Blast_Mat", strength=6.0)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.55, location=(0.0, -2.30, -3.45))
    b2_obj = bpy.context.active_object; b2_obj.name = "S04_Grenade2_BlastFireball"
    for v in b2_obj.data.vertices:
        v.co *= 1.0 + 0.32 * math.sin(v.co.x * 10.0) * math.cos(v.co.y * 10.0) + 0.22 * math.sin(v.co.z * 13.0)
    for p in b2_obj.data.polygons:
        p.use_smooth = True
    b2_obj.data.materials.append(mat_b2)
    for c in list(b2_obj.users_collection):
        c.objects.unlink(b2_obj)
    col_fx.objects.link(b2_obj)
    if hasattr(b2_obj, "visible_shadow"):
        b2_obj.visible_shadow = False
    set_vis_const(b2_obj, 1, False)
    set_vis_const(b2_obj, 394, True)
    set_vis_const(b2_obj, 424, False)
    for fr, sc, fa in [(394, 0.6, 1.7), (398, 3.6, 1.6), (406, 5.2, 0.9), (416, 6.2, 0.25), (423, 6.8, 0.0)]:
        b2_obj.scale = (sc, sc, sc)
        b2_obj.keyframe_insert(data_path="scale", frame=fr)
        val_b2.outputs[0].default_value = fa
        val_b2.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    ld_b2 = bpy.data.lights.new("S04_Grenade2_BlastLight", type="POINT")
    ld_b2.color = (1.0, 0.52, 0.14); ld_b2.shadow_soft_size = 0.85
    lo_b2 = bpy.data.objects.new("S04_Grenade2_BlastLight", ld_b2)
    col_fx.objects.link(lo_b2); lo_b2.location = (0.0, -2.30, -3.20)
    for fr, en in [(1, 0.0), (393, 0.0), (395, 5800.0), (400, 3200.0), (412, 500.0), (424, 0.0), (645, 0.0)]:
        ld_b2.energy = en
        ld_b2.keyframe_insert(data_path="energy", frame=fr)

    # 5. Create CONTAIN-03 POV Camera Rig + Lock ALL 4 Split-Brains' Golden Heart-Eyes DEAD onto POV!
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=22.0, lamp_energy=420.0, lamp_spot_deg=68.0)
    for br in all_brains:
        pb_e = br.pose.bones.get("Heart_Eye")
        if pb_e:
            for con in pb_e.constraints:
                if con.type in {"DAMPED_TRACK", "TRACK_TO"}:
                    con.target = rig

    # 4 High-Contrast Camera Cuts (`CONSTANT` interpolation on cut boundaries f=136, 316, 481!):
    #   S04a (  1..135): 22mm Wide interior sweep showing ALL 4 Split-Brains phasing out of walls!
    #   S04b (136..315): 28mm Over-the-shoulder on Lao Chen's `异常封控` back firing double Flare Gun!
    #   S04c (316..480): 24mm Steep vertical top-down leaning over front rail watching Grenade #2 knockback!
    #   S04d (481..645): 22mm Interior wide angle catching burning Real Brain surging up + 3 Ghosts solidifying!
    for fr in range(1, 646):
        roll_deg, pitch_deg, yaw_deg = 0.0, 0.0, 0.0
        # High-speed continuous elevator steel-cable vibration
        vib_z = 0.008 * math.sin(fr * 1.9)
        roll_deg += 0.45 * math.sin(fr * 2.1)

        if fr <= 135:
            # S04a: Wide interior sweep left -> front -> right revealing all 4 phasing Brains!
            lens = 22.0
            u_a = (fr - 1) / 134.0
            px = lerp(-0.62, -0.45, u_a)
            py = lerp( 0.72,  0.65, u_a)
            pz = 1.54 + vib_z
            # Pan smoothly left -> center -> right -> center so viewer counts ALL 4 Brains!
            ax = -1.65 * math.sin(u_a * math.pi * 2.0) * smoothstep((fr - 35) / 25.0)
            ay = -2.65
            az = 1.48 + 0.45 * math.sin(u_a * math.pi * 1.5)
        elif fr <= 315:
            # S04b: Tight over-the-shoulder follow on Lao Chen's panic double Flare Gun shots!
            lens = 28.0
            u_b = (fr - 136) / 179.0
            px = lerp(-0.46, -0.52, u_b)
            py = lerp( 0.42,  0.58, u_b)
            pz = 1.58 + vib_z
            # Tracks Flare #1 LEFT (f=160..205) -> swings FRONT-DOWN onto burning Real Brain (f=215..315)!
            if fr < 208:
                u_l = smoothstep((fr - 145) / 22.0)
                ax = lerp(-0.15, -1.85, u_l)
                ay = -2.10
                az = lerp(1.35, 1.48, u_l)
            else:
                u_r = smoothstep((fr - 208) / 18.0)
                ax = lerp(-1.85, 0.05, u_r)
                ay = lerp(-2.10, -2.75, u_r)
                az = lerp(1.48, 1.15, u_r)
        elif fr <= 480:
            # S04c: Steep vertical top-down leaning RIGHT OVER front steel rail (unobstructed view of falling Grenade #2 & burning Real Brain!)
            lens = 24.0
            u_c = (fr - 316) / 164.0
            px = lerp(-0.22, -0.15, u_c)
            py = lerp(-1.28, -1.36, u_c)
            pz = 2.02 + vib_z
            # Follows falling Grenade #2 & blasted Real Brain plunging down the shaft!
            if fr < 394:
                u_d = smoothstep((fr - 360) / 34.0)
                ax = lerp(0.15, 0.00, u_d)
                ay = lerp(-1.75, -2.30, u_d)
                az = lerp(-0.55, -3.45, u_d)
            else:
                u_k = smoothstep((fr - 394) / 55.0)
                ax = 0.05
                ay = -2.45
                az = lerp(-3.45, -9.80, u_k)
            # Violent blast shockwave shake at f=394..414!
            if 394 <= fr <= 414:
                sh = math.exp(-((fr - 395.5) / 4.8) ** 2)
                roll_deg += 8.5 * sh * math.sin(fr * 19.0)
                pitch_deg += 5.2 * sh * math.cos(fr * 23.0)
                pz += 0.06 * sh * math.sin(fr * 29.0)
        else:
            # S04d: Interior wide angle: pitches up from abyss following burning Real Brain surging back up + 3 solidifying Ghosts!
            lens = 22.0
            u_d = (fr - 481) / 164.0
            px = lerp(-0.42, -0.52, u_d)
            py = lerp( 0.55,  0.78, u_d)
            pz = 1.50 + vib_z
            u_rise = smoothstep((fr - 485) / 85.0)
            ax = 0.15 * math.sin(u_d * math.pi * 2.5)
            ay = -2.20
            az = lerp(-4.50, 1.25, u_rise)
            # Rising dread camera tremor as all 4 nearly-solid Brains scrape the bars!
            if fr > 560:
                tr_w = smoothstep((fr - 560) / 60.0)
                roll_deg += 1.6 * tr_w * math.sin(fr * 1.4)

        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=fr)
        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)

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
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT04_BLEND, compress=True)
    print(f"[SAVED SHOT 04] {OUT_SHOT04_BLEND}")

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot04_gif")
        kfs = [
            (72,  "s04_kf1_f072_4brains_emerge.png"),
            (180, "s04_kf2_f180_flare1_ghost_pass.png"),
            (256, "s04_kf3_f256_flare2_real_onfire.png"),
            (378, "s04_kf4_f378_drop_last_grenade.png"),
            (402, "s04_kf5_f402_knockback_blast.png"),
            (615, "s04_kf6_f615_4brains_solidify_charge.png"),
        ]
        # step=5 gives crisp 6fps rough preview (129 frames for 21.5s — fast ~2.5 min render!)
        u.render_rough_gif(
            OUT_SHOT04_GIF,
            tmp_dir,
            keyframe_dir=extra_kf_dir or u.PREVIEWS_DIR,
            keyframes=kfs,
            step=5,
            res=(640, 360),
            samples=8,
        )


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_preview = "--preview" in argv
    kf_dir = None
    if "--kf-dir" in argv:
        kf_dir = argv[argv.index("--kf-dir") + 1]
    build_shot04(render_preview=do_preview, extra_kf_dir=kf_dir)
