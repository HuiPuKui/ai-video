"""
EP03 Shot 05 — 《纯恐怖结局：冲过 -38m 灰岩分界四脑骤停沉没 → 夜雨黑钢井架出井 → 老陈破袖渗孢液 & 3 块组织样本染红地表蔓延 → 卷宗 #03 封存》
Timeline: 0:49.7 – 1:04.7 (Frames 1..450 @ 30fps, 15.0s)
Combines Scene B (`master_elevator_shaft_v1.blend` at origin) + Scene C (`master_surface_headframe_v1.blend` at X=+60m):
  - S05a (f=  1..135, 0.0– 4.5s): Underground `-38m` boundary crossing (`Shaft_Concrete_Blend 0.0 -> 1.0`):
                                   Burning Real Brain + 3 solidified Ghosts slam into invisible `<300` crimson threshold,
                                   freeze staring straight up for 1.0s, then eerily sink into the crimson abyss & despawn!
  - S05b (f=136..240, 4.5– 8.0s): Night-rain `0m` surface headframe (`X=+60m`): steel cage slams out into pouring rain
                                   under sweeping red warning beacon -> cut to collapsed panting Lao Chen ("安全了").
  - S05c (f=241..360, 8.0–12.0s): Ultimate horror payoff: push-in on Lao Chen's torn left sleeve oozing amber-crimson
                                   alien ichor -> tilt down to 3 twitching Tissue Samples spreading thick glowing crimson
                                   veins across clean wet concrete (`Crimson_Spread_Factor 0.02 -> 1.0`) + HUD alert
                                   `地表异常源：0 → 1（正在蔓延）`!
  - S05d (f=361..450, 12.0–15.0s): Hard cut to black dossier ending card (`3.0s` dead-steady):
                                   `【卷宗 #03 封存】封控失效・样本带出地表｜SECTOR-0516 确认双生态蔓延`.

Output:
  - episodes/terraria-archive-03-boc/shots/shot05_boundary_surface_ending.blend
  - episodes/terraria-archive-03-boc/previews/shot05_rough_preview.gif (when --preview passed)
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

OUT_SHOT05_BLEND = os.path.join(u.SHOTS_DIR, "shot05_boundary_surface_ending.blend")
OUT_SHOT05_GIF = os.path.join(u.PREVIEWS_DIR, "shot05_rough_preview.gif")
HUD_ALERT_PNG = os.path.join(u.EP_DIR, "assets", "textures", "ep03_ui", "ep03_s05_surface_alert_hud.png")
DOSSIER_CARD_PNG = os.path.join(u.EP_DIR, "assets", "textures", "ep03_ui", "ep03_s05_dossier_ending_card.png")

SURFACE_OFFSET_X = 60.0


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def get_action_fcurves(act):
    fcurves = []
    if not act:
        return fcurves
    if hasattr(act, "fcurves") and act.fcurves:
        fcurves.extend(act.fcurves)
    if hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    fcurves.extend(bag.fcurves)
    return fcurves


def set_vis_const(obj, frame, visible, recursive=False):
    targets = [obj] + (list(obj.children_recursive) if recursive else [])
    for o in targets:
        o.hide_viewport = not visible
        o.hide_render = not visible
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)
        if o.animation_data and o.animation_data.action:
            for fc in get_action_fcurves(o.animation_data.action):
                if fc.data_path in ("hide_viewport", "hide_render"):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"


def make_turbulent_fire_mat(name, strength=4.2):
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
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

    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    edge_m = nt.nodes.new("ShaderNodeMath")
    edge_m.operation = "MULTIPLY"
    nt.links.new(inv_f.outputs["Value"], edge_m.inputs[0])
    nt.links.new(n.outputs["Fac"], edge_m.inputs[1])

    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.name = "Fire_Alpha"
    val_a.outputs[0].default_value = 0.85
    a_mul = nt.nodes.new("ShaderNodeMath")
    a_mul.operation = "MULTIPLY"
    a_mul.use_clamp = True
    nt.links.new(edge_m.outputs["Value"], a_mul.inputs[0])
    nt.links.new(val_a.outputs[0], a_mul.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (0.04, 0.008, 0.004, 1.0)
    e1 = ramp.color_ramp.elements.new(0.52)
    e1.color = (0.85, 0.14, 0.01, 1.0)
    e2 = ramp.color_ramp.elements.new(0.76)
    e2.color = (1.00, 0.44, 0.04, 1.0)
    ramp.color_ramp.elements[3].position = 0.92
    ramp.color_ramp.elements[3].color = (1.00, 0.88, 0.36, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(a_mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, val_a, mp


def duplicate_p2_brain(src_rig, col, prefix):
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
        for mod in dup.modifiers:
            if mod.type == "ARMATURE" and mod.object == src_rig:
                mod.object = new_rig
    return new_rig


def lock_p2_split_open(rig, f_end=136):
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        if pb.name == "Lobe_L":
            pb.rotation_euler = (0.0, 0.0, math.radians(-30.0))
            pb.keyframe_insert(data_path="rotation_euler", frame=1)
        elif pb.name == "Lobe_R":
            pb.rotation_euler = (0.0, 0.0, math.radians(30.0))
            pb.keyframe_insert(data_path="rotation_euler", frame=1)
        elif pb.name == "Heart_Core":
            for f in range(1, f_end + 1, 8):
                beat = 1.0 + 0.08 * math.sin(f * 0.55)
                pb.scale = (beat, beat, beat)
                pb.keyframe_insert(data_path="scale", frame=f)


def make_camera_overlay_plane(name, cam, png_path, dist, lens_ref=28.0, aspect=16.0 / 9.0, transparent=True, emission_strength=1.15, col=None):
    """Create a razor-sharp 16:9 image plane parented cleanly in front of `cam`."""
    sensor_w = cam.data.sensor_width
    plane_w = dist * (sensor_w / lens_ref) * 1.006
    plane_h = plane_w / aspect

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.active_object
    pl.name = name
    pl.scale = (plane_w, plane_h, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    if col:
        for c in list(pl.users_collection):
            c.objects.unlink(pl)
        col.objects.link(pl)
    pl.parent = cam
    pl.location = (0.0, 0.0, -dist)
    pl.rotation_euler = (0.0, 0.0, 0.0)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    img = bpy.data.images.load(png_path, check_existing=True)
    try:
        img.pack()
    except Exception:
        pass

    mat = bpy.data.materials.new(f"{name}_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = emission_strength
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])

    if transparent:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    pl.data.materials.append(mat)
    return pl


def append_surface_headframe_stage(scene, offset_x=SURFACE_OFFSET_X):
    """Append Scene C (`master_surface_headframe_v1.blend`) shifted by +offset_x so it never overlaps Scene B!"""
    stage_col = bpy.data.collections.new("07_S05_Surface_Headframe")
    scene.collection.children.link(stage_col)

    root = bpy.data.objects.new("S05_SurfaceStage_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.location = (offset_x, 0.0, 0.0)
    stage_col.objects.link(root)

    with bpy.data.libraries.load(u.ENV_SURFACE_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if not n.startswith("Cam_")]

    imported = [o for o in dt.objects if o is not None]
    imported_set = set(imported)
    for o in imported:
        stage_col.objects.link(o)

    for o in imported:
        if o.parent is None or o.parent not in imported_set:
            o.parent = root

    return root, stage_col, imported


def build_shot05(render_preview=False, extra_kf_dir=None, only_kfs=False):
    # 1. Load Scene B (`master_elevator_shaft_v1.blend`) at origin for S05a (-38m boundary crossing)
    scene = u.load_env_base(u.ENV_SHAFT_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=450, fps=30, samples=20, res=(1920, 1080))

    col_shot = bpy.data.collections.new("04_Shot05_Camera_And_Blocking")
    col_brains = bpy.data.collections.new("05_Shot05_Four_SplitBrains")
    col_fx = bpy.data.collections.new("06_Shot05_VFX_And_Overlays")
    for c in (col_shot, col_brains, col_fx):
        scene.collection.children.link(c)

    # =========================================================================
    # 1. STAGE 1 — UNDERGROUND -38m BOUNDARY CROSSING (f=1..135)
    # =========================================================================
    scroll_root = bpy.data.objects.get("Shaft_LoopScroll_Root")
    if scroll_root:
        scroll_root.animation_data_clear()
        for f in range(1, 140, 2):
            z = -((f * 0.14) % 12.0)
            scroll_root.location = (0.0, 0.0, z)
            scroll_root.keyframe_insert(data_path="location", frame=f)

    # Biome Switch: 0.0 (Wet Crimson Flesh-Rock) -> 1.0 (Cold Gray Concrete) at f=26..42 (-38m cutoff!)
    mat_sw = bpy.data.materials.get("EP03_ShaftWall_BiomeSwitch_Mat")
    if mat_sw and mat_sw.node_tree:
        if mat_sw.node_tree.animation_data:
            mat_sw.node_tree.animation_data_clear()
        vb = mat_sw.node_tree.nodes.get("Shaft_Concrete_Blend")
        if vb:
            for f, v in [(1, 0.0), (26, 0.0), (42, 1.0), (140, 1.0)]:
                vb.outputs[0].default_value = v
                vb.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # Crimson boundary mist threshold ring passing cage at f=24..46
    bpy.ops.mesh.primitive_torus_add(major_radius=2.95, minor_radius=0.35, location=(0, 0, 2.0))
    b_ring = bpy.context.active_object
    b_ring.name = "S05_CrimsonBoundary_MistRing"
    for c in list(b_ring.users_collection):
        c.objects.unlink(b_ring)
    col_fx.objects.link(b_ring)
    mat_br, br_val_a, _ = make_turbulent_fire_mat("S05_BoundaryMist_Mat", strength=2.4)
    for n in mat_br.node_tree.nodes:
        if n.type == "VALTORGB":
            n.color_ramp.elements[0].color = (0.04, 0.002, 0.004, 1.0)
            n.color_ramp.elements[1].color = (0.55, 0.02, 0.03, 1.0)
            n.color_ramp.elements[2].color = (0.88, 0.08, 0.04, 1.0)
            n.color_ramp.elements[3].color = (1.00, 0.25, 0.12, 1.0)
    b_ring.data.materials.append(mat_br)
    for f, z, a in [(1, 3.0, 0.0), (24, 2.2, 0.0), (34, -0.6, 0.65), (44, -3.0, 0.78), (74, -3.6, 0.52), (125, -4.6, 0.0)]:
        b_ring.location = (0.0, 0.0, z)
        b_ring.keyframe_insert(data_path="location", frame=f)
        br_val_a.outputs[0].default_value = a
        br_val_a.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # Close shaft gate & swing cage lamp
    shaft_gate = bpy.data.objects.get("Shaft_ElevatorCage_Origin_SlidingGate")
    if shaft_gate:
        shaft_gate.location.x = 0.0
    swing_lamp = bpy.data.objects.get("Shaft_ElevatorCage_Origin_SwingingLamp")
    if swing_lamp:
        swing_lamp.animation_data_clear()
        for f in range(1, 140, 4):
            swing_lamp.rotation_euler = (math.radians(8.0 * math.sin(f * 0.20)), math.radians(5.0 * math.cos(f * 0.16)), 0.0)
            swing_lamp.keyframe_insert(data_path="rotation_euler", frame=f)

    # Top-down shaft illumination (shifts from warm-amber crimson to cold concrete blue-white at f=26..45!)
    ld_shaft = bpy.data.lights.new("S05_Shaft_TopDownLight", type="SPOT")
    ld_shaft.energy = 1400.0
    ld_shaft.spot_size = math.radians(82.0)
    ld_shaft.spot_blend = 0.55
    lo_shaft = bpy.data.objects.new("S05_Shaft_TopDownLight", ld_shaft)
    lo_shaft.location = (0.0, -1.20, 2.30)
    lo_shaft.rotation_euler = (math.radians(16.0), 0.0, 0.0)
    col_shot.objects.link(lo_shaft)
    ld_shaft.color = (1.0, 0.76, 0.58)
    ld_shaft.keyframe_insert(data_path="color", frame=26)
    ld_shaft.color = (0.76, 0.88, 1.00)
    ld_shaft.keyframe_insert(data_path="color", frame=44)

    # Abyss crimson uplight fading out as Brains sink!
    ld_abyss = bpy.data.lights.new("S05_CrimsonAbyss_Bounce", type="POINT")
    ld_abyss.color = (0.95, 0.16, 0.05)
    ld_abyss.energy = 1200.0
    ld_abyss.shadow_soft_size = 1.6
    lo_abyss = bpy.data.objects.new("S05_CrimsonAbyss_Bounce", ld_abyss)
    lo_abyss.location = (0.0, -2.0, -4.4)
    col_shot.objects.link(lo_abyss)
    for f, e in [(1, 1200.0), (42, 950.0), (74, 720.0), (115, 220.0), (135, 35.0)]:
        ld_abyss.energy = e
        ld_abyss.keyframe_insert(data_path="energy", frame=f)

    # =========================================================================
    # 2. 4 SOLIDIFIED PHASE-2 SPLIT-BRAINS HITTING -38m BOUNDARY & SINKING!
    # =========================================================================
    _, _, _ = u.append_boc_collection("02_BoC_Phase2_SplitHeart_Master", "S05_P2_TempAnchor")
    src_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    if not src_rig:
        raise RuntimeError("Failed to append BoC_Phase2_Hero_Rig")
    src_rig.parent = None
    if src_rig.animation_data:
        src_rig.animation_data_clear()
    b_real = src_rig
    b_real.name = "S05_Brain_Real_Rig"
    for o in [b_real] + list(b_real.children_recursive):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col_brains.objects.link(o)

    b_gh_l = duplicate_p2_brain(b_real, col_brains, "S05_Brain_Ghost_L")
    b_gh_r = duplicate_p2_brain(b_real, col_brains, "S05_Brain_Ghost_R")
    b_gh_b = duplicate_p2_brain(b_real, col_brains, "S05_Brain_Ghost_Back")
    all_brains = [b_real, b_gh_l, b_gh_r, b_gh_b]

    for br in all_brains:
        br.scale = (0.82, 0.82, 0.82)
        lock_p2_split_open(br, f_end=136)

    # Magnesium flames still burning on Real Brain (dying down as it sinks!)
    mat_fire, fire_val_a, fire_mp = make_turbulent_fire_mat("S05_RealBrain_Fire_Mat", strength=3.8)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.02, location=(0, 0, 0))
    fire_shell = bpy.context.active_object
    fire_shell.name = "S05_RealBrain_OnFire_Shell"
    for c in list(fire_shell.users_collection):
        c.objects.unlink(fire_shell)
    col_fx.objects.link(fire_shell)
    fire_shell.parent = b_real
    fire_shell.location = (0.0, 0.18, 0.08)
    fire_shell.scale = (1.18, 0.72, 1.32)
    fire_shell.data.materials.append(mat_fire)
    if hasattr(fire_shell, "visible_shadow"):
        fire_shell.visible_shadow = False

    ld_fire = bpy.data.lights.new("S05_RealBrain_FireLight", type="POINT")
    ld_fire.color = (1.0, 0.42, 0.06)
    ld_fire.shadow_soft_size = 0.70
    lo_fire = bpy.data.objects.new("S05_RealBrain_FireLight", ld_fire)
    lo_fire.parent = b_real
    lo_fire.location = (0.0, -0.35, 0.65)
    col_fx.objects.link(lo_fire)

    for f in range(1, 136, 3):
        fire_mp.inputs["Location"].default_value = (0.0, 0.0, -f * 0.16)
        fire_mp.inputs["Location"].keyframe_insert(data_path="default_value", frame=f)
        if f <= 42:
            fa = 0.72 + 0.10 * math.sin(f * 0.9)
            fe = 820.0
        elif f <= 76:
            t = (f - 42) / 34.0
            fa = lerp(0.72, 0.36, t)
            fe = lerp(820.0, 380.0, t)
        else:
            t = min(1.0, (f - 76) / 36.0)
            fa = lerp(0.36, 0.0, t)
            fe = lerp(380.0, 0.0, t)
        fire_val_a.outputs[0].default_value = fa
        fire_val_a.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        ld_fire.energy = fe
        ld_fire.keyframe_insert(data_path="energy", frame=f)

    # Animate 4 Brains:
    # f=1..38: Rising aggressively right below cage!
    # f=38..74: SLAM into invisible -38m crimson boundary & FREEZE, tilting FACE UP (`rx=-72 deg` with `rot_z=180` -> Heart & Eye stare straight UP at POV!)
    # f=74..135: Eerie slow sink downward into the crimson abyss + fade out (despawn!)
    brain_configs = [
        # (rig, base_xy, z_start, z_stop, z_sink, rot_z, alpha_start)
        (b_real, ( 0.00, -1.92), -1.75, -3.40, -13.2, math.radians(180.0), 1.00),
        (b_gh_l, (-1.62, -2.30), -2.35, -4.10, -14.5, math.radians(156.0), 0.90),
        (b_gh_r, ( 1.62, -2.30), -2.42, -4.18, -14.6, math.radians(-156.0), 0.90),
        (b_gh_b, ( 0.04, -3.55), -3.05, -4.90, -15.8, math.radians(180.0), 0.86),
    ]
    for br, (bx, by), z0, z_stop, z_sink, rz, a0 in brain_configs:
        for f in range(1, 136, 3):
            if f <= 38:
                t = smoothstep((f - 1) / 37.0)
                z = lerp(z0, z_stop, t)
                rx = math.radians(lerp(-38.0, -70.0, t))
                wob = 0.07 * math.sin(f * 0.45)
                a = a0
            elif f <= 74:
                # DEAD FREEZE on invisible boundary — split heart & golden Heart-Eye staring straight UP!
                z = z_stop + 0.025 * math.sin(f * 0.25)
                rx = math.radians(-74.0)
                wob = 0.01 * math.sin(f * 0.2)
                a = a0
            else:
                # Slow eerie despawn sink into abyss!
                t = smoothstep((f - 74) / 61.0)
                z = lerp(z_stop, z_sink, t * 0.65 + (t * t) * 0.35)
                rx = math.radians(-74.0)
                wob = 0.0
                a = lerp(a0, 0.0, smoothstep((f - 84) / 48.0))

            br.location = (bx + wob, by, z)
            br.rotation_euler = (rx, 0.0, rz)
            br.keyframe_insert(data_path="location", frame=f)
            br.keyframe_insert(data_path="rotation_euler", frame=f)
            u.set_boc_object_alpha(br, a, frame=f)

    # =========================================================================
    # 3. STAGE 2 — NIGHT-RAIN SURFACE HEADFRAME AT X = +60m (f=136..450)
    # =========================================================================
    surf_root, surf_col, surf_objs = append_surface_headframe_stage(scene, SURFACE_OFFSET_X)
    SX = SURFACE_OFFSET_X

    surf_cage = bpy.data.objects.get("Surface_EmergedElevatorCage")
    surf_gate = bpy.data.objects.get("Surface_EmergedElevatorCage_SlidingGate")
    beacon_pivot = bpy.data.objects.get("Headframe_WarningBeacon_Pivot")
    lit_samples = bpy.data.objects.get("Lit_Samples_CrimsonPulse")
    lit_work = bpy.data.objects.get("Lit_Headframe_WorkFlood")
    lit_moon = bpy.data.objects.get("Lit_NightRain_MoonKey")

    # Cage slams upward into surface lock at f=136..152, then settles at Z=0.0!
    if surf_cage:
        for f, z in [(135, -1.65), (144, 0.14), (149, -0.04), (154, 0.0), (450, 0.0)]:
            surf_cage.location = (0.0, 0.0, z)
            surf_cage.keyframe_insert(data_path="location", frame=f)

    # Slide cage gate wide open right after landing (`f=156..178`) so collapsed Lao Chen is visible!
    if surf_gate:
        for f, gx in [(136, 0.0), (156, 0.0), (178, -1.24), (450, -1.24)]:
            surf_gate.location.x = gx
            surf_gate.keyframe_insert(data_path="location", index=0, frame=f)

    # Continuous eerie red warning beacon rotation (`f=136..450`)
    if beacon_pivot:
        beacon_pivot.animation_data_clear()
        for f in range(136, 451, 5):
            beacon_pivot.rotation_euler = (0.0, 0.0, (f - 136) * 0.052)
            beacon_pivot.keyframe_insert(data_path="rotation_euler", frame=f)

    # Keep upper-level mine entrance lighting moody & balanced (zero blown-out rock highlights!)
    if lit_moon and lit_moon.type == "LIGHT":
        lit_moon.data.energy = min(lit_moon.data.energy, 1150.0)
    if lit_work and lit_work.type == "LIGHT":
        lit_work.data.energy = min(lit_work.data.energy, 520.0)

    # Animate pouring night rain streaks ONLY outside the arched mine entrance mouth!
    rng = random.Random(516)
    rain_objs = [o for o in surf_objs if o and o.name.startswith("RainDropStreak_")]
    for ro in rain_objs:
        x0, y0 = ro.location.x, ro.location.y
        phase = rng.uniform(0.0, 1.0)
        for f in range(136, 365, 2):
            t = ((f - 136) / 14.0 + phase) % 1.0
            ro.location = (x0 + 0.14 * t, y0 - 0.05 * t, 4.9 - 4.7 * t)
            ro.keyframe_insert(data_path="location", frame=f)

    # Animate Surface Concrete Crimson Infection Shader (`Crimson_Spread_Factor` 0.02 -> 1.00)!
    mat_inf = bpy.data.materials.get("EP03_SurfaceConcrete_Infect_Mat")
    if mat_inf and mat_inf.node_tree:
        if mat_inf.node_tree.animation_data:
            mat_inf.node_tree.animation_data_clear()
        for n in mat_inf.node_tree.nodes:
            if n.type == "VALUE" and "Crimson_Spread" in (n.name + n.label):
                for f, val in [(136, 0.02), (220, 0.04), (275, 0.25), (308, 0.62), (342, 0.96), (360, 1.00)]:
                    n.outputs[0].default_value = val
                    n.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # Animate 3 Twitching Tissue Samples + Crimson Pulse Light!
    sample_objs = [bpy.data.objects.get(f"S05_TissueSample_0{i}") for i in (1, 2, 3)]
    for idx, so in enumerate(sample_objs):
        if so:
            so.animation_data_clear()
            for f in range(136, 365, 4):
                pulse = 1.0 + 0.16 * math.sin(f * 0.45 + idx * 2.1)
                so.scale = (pulse, pulse, 1.0 + 0.22 * math.cos(f * 0.45 + idx * 1.7))
                so.keyframe_insert(data_path="scale", frame=f)

    if lit_samples and lit_samples.type == "LIGHT":
        lit_samples.data.color = (1.0, 0.12, 0.04)
        lit_samples.data.shadow_soft_size = 1.45
        for f, e in [(136, 18.0), (240, 42.0), (295, 85.0), (342, 125.0), (360, 145.0)]:
            lit_samples.data.energy = e
            lit_samples.data.keyframe_insert(data_path="energy", frame=f)

    # =========================================================================
    # 4. LAO CHEN (Shaft f=1..135 -> Upper-Level Cage Slumped Collapsed Sitting_Dazed f=136..450)
    # =========================================================================
    s05_actions = [
        "EP03_03_S01_Terrified_20Eyes",
        "EP03_09b_S05_Exhausted_Breathing",
    ]
    arm, _, acts = u.append_laochen_with_actions(s05_actions, ichor_glow=1.4)
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj:
        ichor_obj.hide_viewport = False
        ichor_obj.hide_render = False

    # Hide all spent grenades & hand flare gun (keep holstered empty flare gun!)
    for name in ("LaoChen_Chest_Grenade_01", "LaoChen_Chest_Grenade_02", "LaoChen_Hand_Grenade", "LaoChen_Hand_FlareGun"):
        obj = bpy.data.objects.get(name)
        if obj:
            set_vis_const(obj, 1, False, recursive=True)

    # Continuous uninterrupted 251-frame optical mocap (`Sitting_Dazed.fbx`) from f=136..386 (HOLD_FORWARD to 450):
    # Collapsed & slumped back against the steel rear blast-shield, head drooping heavily, panting in exhaustion!
    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],     "start": 1,   "end": 136, "act_start": 90.0, "act_end": 225.0, "blend_in": 0.0},
        {"action": acts["EP03_09b_S05_Exhausted_Breathing"], "start": 136, "end": 386, "act_start": 1.0,  "act_end": 251.0, "blend_in": 0.0},
    ])

    # Place Lao Chen in shaft (f=1..135), then CONSTANT teleport to Upper-Level cage (f=136..450)
    # Slumped with back resting cleanly against the rear steel blast-skirt (Y ~ +1.06m vs wall at +1.13m),
    # angled slightly (+18 deg) so his drooping gas mask & torn LEFT sleeve face the open doorway cleanly!
    arm.location = (0.42, -0.52, 0.0)
    arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(-12.0))
    arm.keyframe_insert(data_path="location", frame=1)
    arm.keyframe_insert(data_path="rotation_euler", frame=1)
    arm.keyframe_insert(data_path="location", frame=135)
    arm.keyframe_insert(data_path="rotation_euler", frame=135)

    arm.location = (SX - 0.14, 0.72, 0.0)
    arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(18.0))
    arm.keyframe_insert(data_path="location", frame=136)
    arm.keyframe_insert(data_path="rotation_euler", frame=136)
    arm.keyframe_insert(data_path="location", frame=450)
    arm.keyframe_insert(data_path="rotation_euler", frame=450)

    if arm.animation_data and arm.animation_data.action:
        for fc in get_action_fcurves(arm.animation_data.action):
            for kp in fc.keyframe_points:
                if int(round(kp.co[0])) == 135:
                    kp.interpolation = "CONSTANT"

    # Realistic dark glossy obsidian-crimson alien spore-ichor shader (NO flat orange egg glow!)
    ichor_mat = bpy.data.materials.new("S05_AlienSporeIchor_Mat")
    nt_ic = ichor_mat.node_tree
    nt_ic.nodes.clear()
    out_ic = nt_ic.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt_ic.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.004, 0.003, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["Specular IOR Level"].default_value = 0.78
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.03

    # Procedural fine bioluminescent crimson-amber spore veins inside dark wet ichor (NOT solid orange!)
    tc_ic = nt_ic.nodes.new("ShaderNodeTexCoord")
    nz_ic = nt_ic.nodes.new("ShaderNodeTexNoise")
    nz_ic.inputs["Scale"].default_value = 28.0
    nz_ic.inputs["Detail"].default_value = 6.0
    nz_ic.inputs["Distortion"].default_value = 1.4
    nt_ic.links.new(tc_ic.outputs["Object"], nz_ic.inputs["Vector"])
    cr_ic = nt_ic.nodes.new("ShaderNodeValToRGB")
    cr_ic.color_ramp.elements[0].position = 0.56
    cr_ic.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cr_ic.color_ramp.elements[1].position = 0.80
    cr_ic.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt_ic.links.new(nz_ic.outputs["Fac"], cr_ic.inputs["Fac"])
    em_mul = nt_ic.nodes.new("ShaderNodeMath")
    em_mul.operation = "MULTIPLY"
    em_mul.inputs[1].default_value = 1.65
    nt_ic.links.new(cr_ic.outputs["Color"], em_mul.inputs[0])
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.85, 0.07, 0.015, 1.0)
        nt_ic.links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])
    bmp_ic = nt_ic.nodes.new("ShaderNodeBump")
    bmp_ic.inputs["Strength"].default_value = 0.35
    bmp_ic.inputs["Distance"].default_value = 0.008
    nt_ic.links.new(nz_ic.outputs["Fac"], bmp_ic.inputs["Height"])
    nt_ic.links.new(bmp_ic.outputs["Normal"], bsdf.inputs["Normal"])
    nt_ic.links.new(bsdf.outputs["BSDF"], out_ic.inputs["Surface"])

    # Dark ragged torn fabric rim material around the slash on white Tyvek sleeve
    mat_tear = bpy.data.materials.new("S05_TornTyvekRim_Mat")
    bsdf_t = next(n for n in mat_tear.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_t.inputs["Base Color"].default_value = (0.04, 0.008, 0.008, 1.0)
    bsdf_t.inputs["Roughness"].default_value = 0.72

    left_arm_bone = None
    for b in arm.data.bones:
        if "LeftArm" in b.name or "UpperArm.L" in b.name:
            left_arm_bone = b.name
            break

    # Hide the old oversized box on armpit and attach a sculpted organic torn-sleeve slash + wet ichor streaks
    # cleanly hugging the outer-front surface of Lao Chen's left upper sleeve!
    if ichor_obj:
        ichor_obj.hide_viewport = True
        ichor_obj.hide_render = True

    scene.frame_set(268)
    bpy.context.view_layer.update()

    # Build a clean bone-locked organic torn-sleeve ichor cluster directly on the outer surface of LeftArm
    sleeve_ichor_anchor = bpy.data.objects.new("S05_LeftSleeve_IchorAnchor", None)
    surf_col.objects.link(sleeve_ichor_anchor)
    if left_arm_bone:
        pb_la = arm.pose.bones.get(left_arm_bone)
        pb_lf = arm.pose.bones.get("mixamorig:LeftForeArm")
        if pb_la and pb_lf:
            p_head = arm.matrix_world @ pb_la.head
            p_tail = arm.matrix_world @ pb_lf.head
            arm_dir = (p_tail - p_head).normalized()
            # Outer-front direction on left sleeve (facing +X / -Y toward camera!)
            cam_bias = Vector((0.72, -0.68, 0.14)).normalized()
            out_dir = (cam_bias - arm_dir * cam_bias.dot(arm_dir)).normalized()
            # Sit right on the outer Tyvek sleeve surface (~6.2cm from bone axis, mid-bicep)
            p_mid = p_head.lerp(p_tail, 0.44) + out_dir * 0.062

            # Orient anchor with +Z along out_dir and +Y along arm_dir
            side_dir = arm_dir.cross(out_dir).normalized()
            from mathutils import Matrix
            rot_m = Matrix((
                (side_dir.x, arm_dir.x, out_dir.x, 0.0),
                (side_dir.y, arm_dir.y, out_dir.y, 0.0),
                (side_dir.z, arm_dir.z, out_dir.z, 0.0),
                (0.0,        0.0,       0.0,       1.0),
            ))
            sleeve_ichor_anchor.matrix_world = Matrix.Translation(p_mid) @ rot_m
            con = sleeve_ichor_anchor.constraints.new(type="CHILD_OF")
            con.target = arm
            con.subtarget = left_arm_bone
            bpy.context.view_layer.update()
            bone_m = arm.matrix_world @ pb_la.matrix
            con.inverse_matrix = bone_m.inverted()

            # 1) Dark torn-fabric jagged gash recess + 2) Glistening dark-crimson alien ichor ooze & downward drip beads!
            for idx, (ox, oy, oz, sc, rz_deg, use_tear) in enumerate([
                ( 0.000,  0.000, -0.002, (0.016, 0.052, 0.005),  12.0, True),
                ( 0.002, -0.004,  0.003, (0.013, 0.044, 0.007),  12.0, False),
                (-0.008,  0.014,  0.002, (0.011, 0.024, 0.006), -18.0, False),
                ( 0.009,  0.026,  0.002, (0.008, 0.022, 0.006),   8.0, False),
                ( 0.003,  0.052,  0.002, (0.006, 0.016, 0.005),   4.0, False),
                (-0.005,  0.072,  0.001, (0.005, 0.011, 0.004),   0.0, False),
                ( 0.005,  0.094,  0.000, (0.004, 0.008, 0.004),   0.0, False),
            ]):
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, 0))
                ooze = bpy.context.active_object
                ooze.name = f"S05_LeftSleeve_IchorDrop_{idx}"
                # Subtle organic vertex displacement so drops look viscous, NEVER geometric pills!
                for vi, v in enumerate(ooze.data.vertices):
                    jitter = 1.0 + 0.18 * math.sin(vi * 2.7 + idx * 1.9)
                    v.co.x *= sc[0] * jitter
                    v.co.y *= sc[1] * (1.0 + 0.12 * math.cos(vi * 3.1 + idx))
                    v.co.z *= sc[2]
                for p in ooze.data.polygons:
                    p.use_smooth = True
                for c in list(ooze.users_collection):
                    c.objects.unlink(ooze)
                surf_col.objects.link(ooze)
                ooze.parent = sleeve_ichor_anchor
                ooze.location = (ox, oy, oz)
                ooze.rotation_euler = (0.0, 0.0, math.radians(rz_deg))
                ooze.data.materials.append(mat_tear if use_tear else ichor_mat)

    # Balanced cool fill light inside cage doorway (illuminates slumped Lao Chen cleanly without clipping Tyvek!)
    ld_cage_fill = bpy.data.lights.new("S05_SurfaceCage_Fill", type="POINT")
    ld_cage_fill.color = (0.68, 0.82, 1.00)
    ld_cage_fill.energy = 46.0
    ld_cage_fill.shadow_soft_size = 0.75
    lo_cage_fill = bpy.data.objects.new("S05_SurfaceCage_Fill", ld_cage_fill)
    lo_cage_fill.location = (SX + 0.45, -0.85, 1.35)
    surf_col.objects.link(lo_cage_fill)

    # Evaluate exact world positions of Lao Chen's head/chest (f=215) & torn left sleeve (f=268) for razor-sharp framing!
    scene.frame_set(215)
    bpy.context.view_layer.update()
    lc_chest_pos = Vector((SX - 0.14, 0.84, 0.44))
    pb_sp2 = arm.pose.bones.get("mixamorig:Spine2")
    if pb_sp2:
        lc_chest_pos = (arm.matrix_world @ pb_sp2.head).copy()

    scene.frame_set(268)
    bpy.context.view_layer.update()
    slv_pos = sleeve_ichor_anchor.matrix_world.translation.copy()
    if slv_pos.length < 1.0:
        slv_pos = Vector((SX + 0.10, 0.85, 0.42))

    # Subtle crimson-amber rim grazing the torn sleeve ichor so wet specular highlights pop!
    ld_slv = bpy.data.lights.new("S05_SleeveIchor_KeyLight", type="POINT")
    ld_slv.color = (1.0, 0.24, 0.08)
    ld_slv.energy = 14.0
    ld_slv.shadow_soft_size = 0.28
    lo_slv = bpy.data.objects.new("S05_SleeveIchor_KeyLight", ld_slv)
    lo_slv.location = (slv_pos.x + 0.28, slv_pos.y - 0.30, slv_pos.z + 0.20)
    surf_col.objects.link(lo_slv)

    # =========================================================================
    # 5. POV CAMERA RIG — 4 CINEMATIC CUTS + LOCK ALL 4 HEART-EYES TO POV
    # =========================================================================
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=24.0, lamp_energy=280.0, lamp_spot_deg=66.0)
    scene.camera = cam

    for br in all_brains:
        pb_e = br.pose.bones.get("Heart_Eye")
        if pb_e:
            for con in pb_e.constraints:
                if con.type in {"DAMPED_TRACK", "TRACK_TO"}:
                    con.target = rig

    # Camera-locked 16:9 overlays (HUD Alert in S05c at 28mm + Black Dossier Ending Card in S05d at 28mm!)
    hud_plane = make_camera_overlay_plane(
        "S05_SurfaceAlert_HUD", cam, HUD_ALERT_PNG, dist=0.45, lens_ref=28.0, transparent=True, emission_strength=1.25, col=col_fx
    )
    dossier_plane = make_camera_overlay_plane(
        "S05_DossierEnding_Card", cam, DOSSIER_CARD_PNG, dist=0.35, lens_ref=28.0, transparent=False, emission_strength=1.05, col=col_fx
    )
    set_vis_const(hud_plane, 1, False)
    set_vis_const(hud_plane, 298, True)
    set_vis_const(hud_plane, 361, False)

    set_vis_const(dossier_plane, 1, False)
    set_vis_const(dossier_plane, 361, True)

    # Dim headlamp during exterior headframe, sleeve closeup & dossier card so lights stay moody and never clip!
    if lamp and lamp.type == "LIGHT":
        for f, e in [(1, 320.0), (135, 320.0), (136, 0.0), (190, 0.0), (191, 68.0), (240, 68.0), (241, 20.0), (288, 20.0), (289, 140.0), (360, 140.0), (361, 0.0)]:
            lamp.data.energy = e
            lamp.data.keyframe_insert(data_path="energy", frame=f)

    cut_frames = {1, 136, 191, 241, 289, 361}
    for fr in range(1, 451):
        roll_deg, pitch_deg, yaw_deg = 0.0, 0.0, 0.0
        if fr <= 135:
            # S05a: Vertical top-down leaning over front steel rail watching 4 Brains freeze at -38m & sink!
            lens = 24.0
            u_a = (fr - 1) / 134.0
            px = lerp(-0.10, 0.05, u_a)
            py = -1.32
            pz = 2.02 + (0.008 * math.sin(fr * 1.8) if fr <= 42 else 0.003 * math.sin(fr * 1.1))
            ax = 0.0
            ay = -2.18
            az = lerp(-2.30, -8.40, smoothstep(max(0.0, (fr - 48) / 84.0)))
            roll_deg = 0.5 * math.sin(fr * 1.2) if fr <= 42 else 0.2 * math.sin(fr * 0.5)
        elif fr <= 190:
            # S05b-1: Upper-level mine entrance cavern ("上层矿洞入口") — cage slams up into rock shaft bay,
            # red beacon sweeping wet grey rock walls, arched rainy cave mouth visible on the left!
            lens = 24.0
            u_b = smoothstep((fr - 136) / 54.0)
            px = SX + lerp(3.45, 2.75, u_b)
            py = lerp(-6.30, -5.30, u_b)
            pz = lerp(1.76, 1.66, u_b)
            ax = SX + lerp(-1.05, -0.55, u_b)
            ay = lerp(-0.85, -0.45, u_b)
            az = lerp(1.58, 1.38, u_b)
            if fr <= 152:
                pz += 0.03 * math.sin((fr - 136) * 2.2)
                roll_deg = 1.3 * math.sin((fr - 136) * 2.1)
        elif fr <= 240:
            # S05b-2: Open cage doorway — collapsed slumped panting Lao Chen leaning against back blast-shield ("安全了")
            lens = 26.0
            u_b2 = smoothstep((fr - 191) / 49.0)
            px = SX + lerp(0.58, 0.42, u_b2)
            py = lerp(-1.12, -0.78, u_b2)
            pz = lerp(1.12, 0.94, u_b2)
            ax = lc_chest_pos.x + 0.02
            ay = lc_chest_pos.y - 0.10
            az = max(0.32, lc_chest_pos.z - 0.04)
            roll_deg = 0.35 * math.sin(fr * 0.35)
        elif fr <= 288:
            # S05c-1: Slow chilling push-in on slumped Lao Chen's torn left sleeve oozing dark glossy crimson alien ichor!
            lens = 36.0
            u_c1 = smoothstep((fr - 241) / 47.0)
            px = lerp(slv_pos.x + 0.56, slv_pos.x + 0.34, u_c1)
            py = lerp(slv_pos.y - 0.78, slv_pos.y - 0.48, u_c1)
            pz = lerp(slv_pos.z + 0.22, slv_pos.z + 0.10, u_c1)
            ax = slv_pos.x - 0.02
            ay = slv_pos.y
            az = slv_pos.z - 0.01
            roll_deg = 0.25 * math.sin(fr * 0.3)
        elif fr <= 360:
            # S05c-2: Tilt down to wet cage edge & concrete apron — 3 twitching Tissue Samples spreading crimson veins + HUD!
            lens = 28.0
            u_c2 = smoothstep((fr - 289) / 71.0)
            px = SX + lerp(0.60, 0.36, u_c2)
            py = lerp(-2.78, -3.22, u_c2)
            pz = lerp(0.82, 1.24, u_c2)
            ax = SX + 0.16
            ay = -1.56
            az = 0.02
            roll_deg = 0.2 * math.sin(fr * 0.28)
        else:
            # S05d (f=361..450): Dead-steady 3.0s Black Dossier Ending Card!
            lens = 28.0
            px, py, pz = SX + 0.36, -3.22, 1.24
            ax, ay, az = SX + 0.16, -1.56, 0.02

        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=fr)
        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Set CONSTANT interpolation right before every hard cut frame!
    for anim_owner in (rig, aim, cam, cam.data):
        if anim_owner.animation_data and anim_owner.animation_data.action:
            for fc in get_action_fcurves(anim_owner.animation_data.action):
                for kp in fc.keyframe_points:
                    if int(round(kp.co[0])) in {cf - 1 for cf in cut_frames}:
                        kp.interpolation = "CONSTANT"

    # World background switch: pitch-dark shaft (f=1..135) -> deep stormy night-blue (f=136..450)
    if scene.world and scene.world.node_tree:
        bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            bg.inputs[0].default_value = (0.012, 0.004, 0.005, 1.0)
            bg.inputs[1].default_value = 0.14
            bg.inputs[0].keyframe_insert(data_path="default_value", frame=135)
            bg.inputs[1].keyframe_insert(data_path="default_value", frame=135)
            bg.inputs[0].default_value = (0.014, 0.026, 0.048, 1.0)
            bg.inputs[1].default_value = 0.30
            bg.inputs[0].keyframe_insert(data_path="default_value", frame=136)
            bg.inputs[1].keyframe_insert(data_path="default_value", frame=136)

    scene.frame_set(1)
    bpy.context.view_layer.update()

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.region_3d.view_perspective = "CAMERA"
                    space.shading.type = "RENDERED"

    # Pack ALL textures into .blend for 100% Windows portability!
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("[WARN] pack_all:", e)

    os.makedirs(os.path.dirname(OUT_SHOT05_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT05_BLEND, compress=True)
    print(f"[SAVED SHOT 05] {OUT_SHOT05_BLEND}")

    kfs = [
        (58,  "s05_kf1_f058_boundary_4brains_freeze.png"),
        (112, "s05_kf2_f112_4brains_sink_despawn.png"),
        (168, "s05_kf3_f168_nightrain_headframe.png"),
        (268, "s05_kf4_f268_laochen_torn_sleeve_ichor.png"),
        (342, "s05_kf5_f342_samples_concrete_crimson_hud.png"),
        (405, "s05_kf6_f405_dossier_ending_card.png"),
    ]

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot05_gif")
        u.render_rough_gif(
            OUT_SHOT05_GIF,
            tmp_dir,
            keyframe_dir=extra_kf_dir or u.PREVIEWS_DIR,
            keyframes=kfs,
            step=5,
            res=(640, 360),
            samples=8,
        )
    elif only_kfs and extra_kf_dir:
        os.makedirs(extra_kf_dir, exist_ok=True)
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        scene.eevee.taa_render_samples = 12
        for f, fname in kfs:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(extra_kf_dir, fname)
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_preview = "--preview" in argv
    only_kfs = "--only-kfs" in argv
    kf_dir = None
    if "--kf-dir" in argv:
        kf_dir = argv[argv.index("--kf-dir") + 1]
    build_shot05(render_preview=do_preview, extra_kf_dir=kf_dir, only_kfs=only_kfs)
