"""
EP03 Shot 02 (Option A) — 《边退边摸台拿枪 → 老陈倒退压制射击 + 主角照灯频频回头瞄电梯 → 飞眼撞镜黑暗减益 → 入笼丢手榴弹清场爆组织样本》
Timeline: 0:06.2 – 0:18.7 (Frames 1..375 @ 30fps, 12.5s) — Seamless handoff from Shot 01 f=186!

Option A Choreography (ZERO crude first-person hand/gun! Full-body Mixamo Lao Chen is the armed combat anchor):
  - Beat 1 (f=  1..125, 0.0– 4.2s): Both backpedal facing the 20 diving Creepers & Phase 1 Brain -> Lao Chen passes
                                     a rugged North-Wall Mine Supply Crate & snatches Lao Zhao's antique crimson
                                     Undertaker revolver off the illuminated crate top (`f=65`), then fires Shots #1-#3
                                     (`f=84, 102, 120`) while backpedaling, popping 3 diving Creepers into dark mist!
  - Beat 2 (f=126..245, 4.2– 8.2s): True terrifying fighting backpedal (NO turning back to sprint!):
                                     Lao Chen keeps firing Shots #4-#5 (`f=140, 178`) backing toward the elevator while
                                     POV illuminates blind spots & whips two quick damped over-the-shoulder glances
                                     back toward the elevator gate (`f=148..163` & `f=188..203`).
                                     Right on whipping back from Glance #2 (`f=210`), a stray Creeper slams POV's visor
                                     (violent recoil + 0.85s Darkness vignette!), another slashes Lao Chen's left Tyvek
                                     sleeve (`f=212`, alien ichor emerges!), and Lao Chen blows the attacker away with
                                     point-blank Shot #6 (`f=220`) as both back inside the steel cage!
  - Beat 3 (f=246..375, 8.2–12.5s): Behind the `1.0m` solid steel blast shield, Lao Chen pulls Grenade #1 (`f=248`),
                                     hurls it straight into the remaining 14 Creepers (`f=276`), both duck (`f=288`) ->
                                     BOOM (`f=303`) wipes out ALL remaining Creepers -> 3 glowing Tissue Samples tumble
                                     onto the cage grate (`f=314..346`) -> distant Brain solidifies (`alpha 0.56 -> 1.0`)
                                     for seamless handoff to Shot 03!

Output:
  - episodes/terraria-archive-03-boc/shots/shot02_p1_swarm_grenade.blend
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
        mix.inputs["Fac"].default_value = 0.85
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        return m, mix
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m, em


def make_gritty_mine_mat(name, col_a, col_b, noise_scale=12.0, stretch=(1.0, 1.0, 1.0),
                         roughness=0.86, metallic=0.0, bump_strength=0.45):
    """Procedural weathered mine timber / rusted iron / wet cavern rock shader (zero flat plastic!)."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = noise_scale
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.68
    nt.links.new(mp.outputs["Vector"], n1.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = col_a
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = col_b
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump_strength
    bmp.inputs["Distance"].default_value = 0.04
    nt.links.new(n1.outputs["Fac"], bmp.inputs["Height"])

    if bsdf:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return m


def build_laochen_waist_holster_gun(col, src_undertaker, arm_obj):
    """
    Build a dark tactical belt holster + holstered Undertaker revolver cleanly mounted on
    Lao Chen's right waist (`mixamorig:Hips`), so he draws it straight from his waist holster
    at `F56` during his Mixamo `EP03_04a_S02_Draw_FlareGun` waist-draw motion!
    """
    m_holster = make_gritty_mine_mat(
        "LaoChen_WaistHolster_Mat",
        (0.03, 0.03, 0.032, 1.0), (0.07, 0.065, 0.06, 1.0),
        noise_scale=18.0, roughness=0.78, metallic=0.1, bump_strength=0.35,
    )
    holster_root = bpy.data.objects.new("LaoChen_WaistHolster_Root", None)
    col.objects.link(holster_root)
    holster_root.parent = arm_obj
    holster_root.parent_type = 'BONE'
    holster_root.parent_bone = "mixamorig:Hips"
    # Positioned neatly on Lao Chen's right hip belt (arm scale 0.01 -> bone space in Mixamo cm!)
    holster_root.location = (-16.0, -4.0, 2.0)
    holster_root.rotation_euler = (math.radians(-78.0), math.radians(14.0), math.radians(165.0))
    holster_root.scale = (100.0, 100.0, 100.0)

    # Compact rugged canvas/leather belt holster pouch (stays on belt even after gun is drawn!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.05, 0.0))
    pouch = bpy.context.active_object
    pouch.name = "LaoChen_WaistHolster_Pouch"
    pouch.scale = (0.055, 0.16, 0.075)
    pouch.data.materials.append(m_holster)
    for c in list(pouch.users_collection):
        c.objects.unlink(pouch)
    col.objects.link(pouch)
    pouch.parent = holster_root

    # Holstered Undertaker revolver tucked inside pouch (visible F1..55, hidden at F56 on draw!)
    holster_gun = bpy.data.objects.new("LaoChen_Holster_Undertaker", None)
    col.objects.link(holster_gun)
    holster_gun.parent = holster_root
    holster_gun.location = (0.0, 0.0, 0.01)
    holster_gun.scale = (1.12, 1.12, 1.12)
    if src_undertaker is not None:
        for ch in src_undertaker.children_recursive:
            if ch.type == "MESH":
                dup = ch.copy()
                dup.animation_data_clear()
                dup.name = ch.name.replace("S01_TheUndertaker_Revolver", "LaoChen_Holster_Undertaker")
                col.objects.link(dup)
                dup.parent = holster_gun
                dup.matrix_local = ch.matrix_local.copy()

    return holster_root, holster_gun


def build_pov_gate_push_hand(col, sliding_gate, laochen_arm):
    """
    Extract the REAL sculpted anatomical open-source Mixamo Right Forearm + Black Tactical Gloved
    Right Hand (2,130 vertices, real articulated fingers & white Tyvek hazmat sleeve!) directly
    from `LaoChen_Body` + `LaoChen_Armature`, pose all 15 finger bones into a natural vertical-bar
    grip, and attach cleanly to `Cavern_SteelElevatorCage_SlidingGate` so it sits on the RIGHT side
    of the camera frame while POV's body + camera glide across to shove the iron gate shut!
    """
    import bmesh
    from mathutils import Matrix

    if sliding_gate is None or laochen_arm is None:
        return None
    src_body = bpy.data.objects.get("LaoChen_Body")
    if src_body is None:
        return None

    # 1) Create a temporary clean T-pose copy of Lao Chen's Armature + Body to pose the 15 right-hand finger bones!
    tmp_arm = laochen_arm.copy()
    tmp_arm.data = laochen_arm.data.copy()
    tmp_arm.animation_data_clear()
    tmp_arm.location = (0.0, 0.0, 0.0)
    tmp_arm.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    tmp_arm.scale = (0.01, 0.01, 0.01)
    col.objects.link(tmp_arm)

    tmp_body = src_body.copy()
    tmp_body.data = src_body.data.copy()
    tmp_body.animation_data_clear()
    tmp_body.parent = tmp_arm
    tmp_body.matrix_parent_inverse.identity()
    for mod in tmp_body.modifiers:
        if mod.type == 'ARMATURE':
            mod.object = tmp_arm
    col.objects.link(tmp_body)

    # Reset all pose bones to rest T-pose, then curl the 15 right-hand finger bones into a realistic vertical-bar grip!
    for pb in tmp_arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    # Slight natural wrist cock + curled 4 fingers + opposed thumb bracing a vertical gate handle!
    finger_curls = {
        "mixamorig:RightHand":        ( 0.0,   0.0,  -8.0),
        "mixamorig:RightHandIndex1":  (46.0,   0.0,   0.0),
        "mixamorig:RightHandIndex2":  (58.0,   0.0,   0.0),
        "mixamorig:RightHandIndex3":  (42.0,   0.0,   0.0),
        "mixamorig:RightHandMiddle1": (50.0,   0.0,   0.0),
        "mixamorig:RightHandMiddle2": (62.0,   0.0,   0.0),
        "mixamorig:RightHandMiddle3": (44.0,   0.0,   0.0),
        "mixamorig:RightHandRing1":   (52.0,   0.0,   0.0),
        "mixamorig:RightHandRing2":   (62.0,   0.0,   0.0),
        "mixamorig:RightHandRing3":   (44.0,   0.0,   0.0),
        "mixamorig:RightHandPinky1":  (54.0,   0.0,   0.0),
        "mixamorig:RightHandPinky2":  (60.0,   0.0,   0.0),
        "mixamorig:RightHandPinky3":  (42.0,   0.0,   0.0),
        "mixamorig:RightHandThumb1":  (28.0,  18.0, -34.0),
        "mixamorig:RightHandThumb2":  (32.0,   0.0, -12.0),
        "mixamorig:RightHandThumb3":  (26.0,   0.0,   0.0),
    }
    for bname, degs in finger_curls.items():
        pb = tmp_arm.pose.bones.get(bname)
        if pb:
            pb.rotation_euler = tuple(math.radians(a) for a in degs)

    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    eval_body = tmp_body.evaluated_get(deps)

    # Bake posed mesh into a fresh standalone mesh datablock preserving ALL UVs & PBR materials!
    baked_me = bpy.data.meshes.new_from_object(eval_body, preserve_all_data_layers=True, depsgraph=deps)
    hand_obj = bpy.data.objects.new("POV_RightHand_GatePush_Mesh", baked_me)
    col.objects.link(hand_obj)
    if hasattr(hand_obj, "visible_shadow"):
        hand_obj.visible_shadow = False

    # Identify right arm/forearm/hand vertices using original vertex groups (keep forearm + wrist + full gloved hand!)
    keep_names = {
        g.name for g in tmp_body.vertex_groups
        if "RightForeArm" in g.name or "RightHand" in g.name or g.name == "mixamorig:RightArm"
    }
    keep_indices = {tmp_body.vertex_groups[n].index for n in keep_names}
    keep_v_idx = set()
    for v in tmp_body.data.vertices:
        w_sum = sum(g.weight for g in v.groups if g.group in keep_indices)
        if w_sum > 0.35:
            keep_v_idx.add(v.index)

    # Compute exact palm-grip pivot in world T-pose space before deleting temp objects
    pb_mid = tmp_arm.pose.bones["mixamorig:RightHandMiddle1"]
    pb_rh = tmp_arm.pose.bones["mixamorig:RightHand"]
    palm_pivot = ((tmp_arm.matrix_world @ pb_mid.head) * 0.65 + (tmp_arm.matrix_world @ pb_rh.head) * 0.35) + Vector((0.0, 0.0, -0.025))
    world_m_body = tmp_body.matrix_world.copy()

    # Clean up temporary duplicate armature & body immediately
    tmp_arm_data = tmp_arm.data
    tmp_body_data = tmp_body.data
    bpy.data.objects.remove(tmp_body, do_unlink=True)
    bpy.data.objects.remove(tmp_arm, do_unlink=True)
    bpy.data.meshes.remove(tmp_body_data)
    bpy.data.armatures.remove(tmp_arm_data)

    # Strip all non-right-arm vertices & orient anatomically (verified det=+1, thumb strictly UP +Z!):
    #   T-pose arm forward (-1,0,0) -> fwd      (+0.28, -0.96, +0.06) (forearm from POV's bottom-right into handle)
    #   T-pose thumb edge  (0,-1,0) -> thumb_up (~0.00, +0.06, +0.998) (THUMB STRICTLY ON TOP +Z!)
    #   T-pose palm normal (0,0,-1) -> palm     (+0.96, +0.28,  0.00) (PALM FACING INWARD-LEFT +X wrapping handle!)
    fwd = Vector((0.28, -0.96, 0.06)).normalized()
    palm = Vector((0.0, 0.0, 1.0)).cross(fwd).normalized()
    thumb_up = fwd.cross(palm).normalized()  # Strictly +Z (thumb on TOP!)
    col0 = -fwd
    col1 = -thumb_up
    col2 = -palm
    R_align = Matrix((col0, col1, col2)).transposed()
    assert R_align.determinant() > 0.99, f"Hand matrix mirrored! det={R_align.determinant()}"
    assert (R_align @ Vector((0.0, -1.0, 0.0))).z > 0.90, "Thumb must point UP (+Z)!"
    assert (R_align @ Vector((0.0, 0.0, -1.0))).x > 0.85, "Palm must face INWARD-LEFT (+X)!"

    bm = bmesh.new()
    bm.from_mesh(baked_me)
    bm.verts.ensure_lookup_table()
    to_del = [v for v in bm.verts if v.index not in keep_v_idx]
    bmesh.ops.delete(bm, geom=to_del, context='VERTS')
    for v in bm.verts:
        p_w = world_m_body @ v.co
        v.co = R_align @ (p_w - palm_pivot)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(baked_me)
    bm.free()
    baked_me.update()

    hand_root = bpy.data.objects.new("POV_RightHand_GatePush", None)
    col.objects.link(hand_root)
    hand_root.parent = sliding_gate
    hand_obj.parent = hand_root
    hand_obj.location = (0.0, 0.0, 0.0)
    hand_obj.rotation_euler = (0.0, 0.0, 0.0)
    hand_obj.scale = (1.06, 1.06, 1.06)

    # Gate handle sits at local (+0.86, +0.06, +1.24) on `Cavern_SteelElevatorCage_SlidingGate`!
    # Offset palm slightly to the RIGHT (-X = -0.025) and camera-side (+Y = +0.015) of handle
    # so curled fingers wrap cleanly AROUND the yellow bar with thumb resting cleanly on TOP!
    handle_pos = (0.835, 0.075, 1.24)
    retract_pos = (0.76, 0.36, 0.94)
    set_vis_const(hand_root, 1, False, recursive=True)
    set_vis_const(hand_root, 262, True, recursive=True)
    set_vis_const(hand_root, 286, False, recursive=True)
    for fr, loc, rdeg in [
        (262, retract_pos, (-12,  8, -14)),
        (268, handle_pos,  (  0,  0,   0)),  # Real gloved fingers wrap cleanly around yellow handle on screen-RIGHT!
        (281, handle_pos,  (  2, -4,  10)),  # Slight natural wrist follow-through as POV's body shoves gate SHUT!
        (285, retract_pos, (-16, 10, -12)),  # Retracts cleanly off bottom-right right as POV crouches!
    ]:
        hand_root.location = loc
        hand_root.rotation_euler = tuple(math.radians(a) for a in rdeg)
        hand_root.keyframe_insert(data_path="location", frame=fr)
        hand_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    return hand_root


def duplicate_undertaker_for_laochen_hand(col, src_undertaker, arm_obj, aim_target):
    """
    Duplicate the 9-part antique crimson Undertaker revolver with independent animation_data,
    lock its position directly into Lao Chen's gloved right hand (`COPY_LOCATION` -> `mixamorig:RightHand`),
    and lock its barrel (`TRACK_TO` +Y, UP_Z -> `aim_target`) DEAD STRAIGHT onto the diving Creepers
    so it NEVER points at the sky or twists sideways!
    """
    hand_gun = bpy.data.objects.new("LaoChen_Hand_Undertaker", None)
    col.objects.link(hand_gun)
    hand_gun.scale = (1.18, 1.18, 1.18)

    # Lock gun root into Lao Chen's right palm
    cl = hand_gun.constraints.new("COPY_LOCATION")
    cl.target = arm_obj
    cl.subtarget = "mixamorig:RightHand"
    cl.head_tail = 0.45

    # Lock barrel (+Y) DEAD STRAIGHT at the animated target Creeper (`S02_LaoChen_GunAimTarget`)!
    ct = hand_gun.constraints.new("TRACK_TO")
    ct.target = aim_target
    ct.track_axis = "TRACK_Y"
    ct.up_axis = "UP_Z"

    if src_undertaker is not None:
        for ch in src_undertaker.children_recursive:
            if ch.type == "MESH":
                dup = ch.copy()
                dup.animation_data_clear()  # Crucial: unlink from crate gun's visibility Action!
                dup.name = ch.name.replace("S01_TheUndertaker_Revolver", "LaoChen_Hand_Undertaker")
                col.objects.link(dup)
                dup.parent = hand_gun
                dup.matrix_local = ch.matrix_local.copy()

    # Compact, punchy 2-frame golden-orange muzzle flash + point light right at barrel tip (+Y)!
    m_flash, _ = make_emissive_mat("LaoChen_GunMuzzleFlash_Mat", (1.0, 0.58, 0.14, 1.0), strength=34.0)
    flash_root = bpy.data.objects.new("LaoChen_Hand_Undertaker_MuzzleFlash", None)
    col.objects.link(flash_root)
    flash_root.parent = hand_gun
    flash_root.location = (0.0, 0.25, 0.025)

    for idx_f, (sc, rot) in enumerate([
        ((0.015, 0.085, 0.015), (0.0, 0.0, 0.0)),
        ((0.055, 0.016, 0.014), (0.0, 0.0, 0.0)),
        ((0.014, 0.016, 0.055), (0.0, 0.0, 0.0)),
        ((0.042, 0.014, 0.042), (0.0, math.radians(45.0), 0.0)),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0.0, 0.04 if idx_f == 0 else 0.008, 0.0), rotation=rot)
        fo = bpy.context.active_object
        fo.name = f"LaoChen_MuzzleSpike_{idx_f}"
        fo.scale = sc
        fo.data.materials.append(m_flash)
        for c in list(fo.users_collection):
            c.objects.unlink(fo)
        col.objects.link(fo)
        fo.parent = flash_root
        if hasattr(fo, "visible_shadow"):
            fo.visible_shadow = False

    ld_m = bpy.data.lights.new("LaoChen_MuzzleFlash_Light", type="POINT")
    ld_m.color = (1.0, 0.60, 0.18)
    ld_m.energy = 0.0
    ld_m.shadow_soft_size = 0.22
    lo_m = bpy.data.objects.new("LaoChen_MuzzleFlash_Light", ld_m)
    col.objects.link(lo_m)
    lo_m.parent = flash_root
    lo_m.location = (0.0, 0.08, 0.03)

    return hand_gun, flash_root, ld_m


def create_darkness_vignette_plane(col, cam, lens_mm=24.0):
    """Camera-parented radial Darkness debuff vignette (0.85s dark shroud when Creeper slams visor!)."""
    dist = 0.32
    sw = cam.data.sensor_width
    w = 2.0 * dist * (sw / (2.0 * lens_mm)) * 1.08
    h = w * (9.0 / 16.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -dist))
    pl = bpy.context.active_object
    pl.name = "S02_DarknessDebuff_Vignette"
    pl.scale = (w, h, 1.0)
    for c in list(pl.users_collection):
        c.objects.unlink(pl)
    col.objects.link(pl)
    pl.parent = cam
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    mat = bpy.data.materials.new("S02_DarknessVignette_Mat")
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

    vec_len = nt.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], vec_len.inputs[0])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vec_len.outputs["Value"], ramp.inputs["Fac"])

    val_int = nt.nodes.new("ShaderNodeValue")
    val_int.name = "Darkness_Intensity"
    val_int.outputs[0].default_value = 0.0
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.use_clamp = True
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    nt.links.new(val_int.outputs[0], mul.inputs[1])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    blk = nt.nodes.new("ShaderNodeEmission")
    blk.inputs["Color"].default_value = (0.008, 0.002, 0.004, 1.0)
    blk.inputs["Strength"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(blk.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    pl.data.materials.append(mat)
    return pl, val_int


def append_props_for_s02(col_fx):
    """Append 3 Tissue Samples + Grenade #1 flying prop from ep03_props_showcase.blend."""
    wanted = {
        "Prop_TissueSample_01",
        "Prop_TissueSample_02",
        "Prop_TissueSample_03",
        "Prop_FragGrenade_01",
    }
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted or n.startswith("Prop_FragGrenade_01_")]
    samples = []
    grenade_root = bpy.data.objects.get("Prop_FragGrenade_01")
    for obj in dt.objects:
        if obj is None:
            continue
        if obj.name not in col_fx.objects:
            col_fx.objects.link(obj)
        if obj.name.startswith("Prop_TissueSample_"):
            samples.append(obj)
    samples.sort(key=lambda o: o.name)
    return samples, grenade_root


def build_shot02():
    # 1. Load Open-Ended T-Shaped Crimson Cavern master environment
    scene = u.load_env_base(u.ENV_CAVERN_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=375, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("05_Shot02_Camera_And_Blocking")
    col_fx = bpy.data.collections.new("06_Shot02_Combat_VFX")
    scene.collection.children.link(col_shot)
    scene.collection.children.link(col_fx)

    # Hide the old floor Undertaker revolver (no wooden crate needed — Lao Chen draws straight from his waist holster!)
    crate_gun = bpy.data.objects.get("S01_TheUndertaker_Revolver")
    if crate_gun:
        set_vis_const(crate_gun, 1, False, recursive=True)

    # 2. Append Lao Chen V2 + UPRIGHT Non-Spinning Mixamo Actions!
    #    - `EP03_01b_S01_Point_Call_Ahead` (`head_z=1.46m`) keeps Lao Chen TALL & UPRIGHT at start
    #    - `EP03_04a_S02_Draw_FlareGun` (`F44..66`) draws the revolver cleanly straight from his waist holster at `F56`!
    #    - `EP03_04b_S02_Shoot_FlareGun_P1` sliced strictly to `act_start=28..act_end=56` (ZERO torso spinning!)
    s02_actions = [
        "EP03_01b_S01_Point_Call_Ahead",
        "EP03_04a_S02_Draw_FlareGun",
        "EP03_04b_S02_Shoot_FlareGun_P1",
        "EP03_05a_S02_Shoulder_Hit_Slash",
        "EP03_06a_S02_Throw_Grenade_P1",
        "EP03_06b_S02_Duck_Blast_Cover",
    ]
    arm, _, acts = u.append_laochen_with_actions(s02_actions, ichor_glow=0.0)

    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_01b_S01_Point_Call_Ahead"],  "start": 1,   "end": 48,  "act_start": 18.0, "act_end": 74.0, "blend_in": 0.0},
        {"action": acts["EP03_04a_S02_Draw_FlareGun"],     "start": 44,  "end": 68,  "act_start": 6.0,  "act_end": 38.0, "blend_in": 5.0},
        {"action": acts["EP03_04b_S02_Shoot_FlareGun_P1"], "start": 64,  "end": 212, "act_start": 28.0, "act_end": 56.0, "repeat": 5.2, "blend_in": 6.0},
        {"action": acts["EP03_05a_S02_Shoulder_Hit_Slash"],"start": 209, "end": 226, "act_start": 4.0,  "act_end": 28.0, "blend_in": 4.0},
        {"action": acts["EP03_06a_S02_Throw_Grenade_P1"],  "start": 224, "end": 254, "act_start": 18.0, "act_end": 78.0, "blend_in": 5.0},
        {"action": acts["EP03_06b_S02_Duck_Blast_Cover"],  "start": 252, "end": 375, "act_start": 1.0,  "act_end": 46.0, "blend_in": 6.0},
    ])

    # Lao Chen Trajectory (UPRIGHT START + WAIST HOLSTER DRAW AT F56 + ZERO SPINNING!):
    lc_keys = [
        (1,   ( 4.65, 3.68, 0.0),   95.0),  # Right Chamber: UPRIGHT alert backpedal facing +X!
        (44,  ( 2.85, 3.62, 0.0),   95.0),  # Backpedaling left (-X) down corridor!
        (54,  ( 2.25, 3.58, 0.0),  132.0),  # Reaching to right waist holster (`F56` draws Undertaker!)
        (64,  ( 1.85, 3.55, 0.0),   -5.0),  # Steadily facing +X down corridor (ZERO spinning!)
        (102, ( 0.45, 3.50, 0.0),   -5.0),  # Backpedaling firing Shots #1-#2!
        (134, (-1.65, 3.45, 0.0),   -5.0),  # Backpedaling firing Shots #3-#4!
        (168, (-3.95, 3.55, 0.0),   -6.0),  # Fighting backpedal toward elevator bay!
        (198, (-5.65, 3.75, 0.0),   -8.0),  # Still IN CORRIDOR approaching elevator entrance!
        (212, (-5.95, 3.85, 0.0),  102.0),  # Slashed on left shoulder (`F212`) + Shot #6 (`F218`) IN CORRIDOR!
        (226, (-6.20, 3.92, 0.0),  155.0),  # IN CORRIDOR right before entering elevator: pulls Grenade #1!
        (246, (-6.45, 4.00, 0.0),  155.0),  # HURLS Grenade #1 down corridor into approaching eyes BEFORE entering!
        (268, (-7.02, 6.22, 0.0),   55.0),  # Enters right side of elevator cage FIRST -> POV pushes gate shut (`F268..281`)!
        (286, (-7.02, 6.28, 0.0),   55.0),  # Safely crouched behind closed bars & 1.0m steel shield!
        (375, (-7.02, 6.28, 0.0),   55.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Create animated Gun Aim Target (`S02_LaoChen_GunAimTarget`) locked DEAD LEVEL onto each target Creeper!
    gun_aim_target = bpy.data.objects.new("S02_LaoChen_GunAimTarget", None)
    col_fx.objects.link(gun_aim_target)

    # Lao Chen's 6 Undertaker Revolver Shot Frames (`F84, 102, 120, 140, 178, 218`)
    shot_frames = [84, 102, 120, 140, 178, 218]
    kill_coords = [
        ( 5.30, 3.15, 1.92),  # Shot #1 (f=84)
        ( 4.15, 3.55, 2.02),  # Shot #2 (f=102)
        ( 2.85, 2.95, 1.88),  # Shot #3 (f=120)
        ( 1.25, 3.35, 1.95),  # Shot #4 (f=140)
        (-1.35, 3.20, 1.85),  # Shot #5 (f=178)
        (-4.85, 3.25, 1.68),  # Shot #6 point-blank in corridor outside elevator (f=218)!
    ]
    gun_aim_keys = [
        (1,   ( 6.00, 3.20, 1.95)),
        (65,  ( 5.60, 3.20, 1.92)),
        (84,  kill_coords[0]),
        (86,  (kill_coords[0][0], kill_coords[0][1], kill_coords[0][2] + 0.34)),
        (92,  kill_coords[1]),
        (102, kill_coords[1]),
        (104, (kill_coords[1][0], kill_coords[1][1], kill_coords[1][2] + 0.34)),
        (110, kill_coords[2]),
        (120, kill_coords[2]),
        (122, (kill_coords[2][0], kill_coords[2][1], kill_coords[2][2] + 0.34)),
        (128, kill_coords[3]),
        (140, kill_coords[3]),
        (142, (kill_coords[3][0], kill_coords[3][1], kill_coords[3][2] + 0.34)),
        (156, kill_coords[4]),
        (178, kill_coords[4]),
        (180, (kill_coords[4][0], kill_coords[4][1], kill_coords[4][2] + 0.34)),
        (206, kill_coords[5]),
        (218, kill_coords[5]),
        (220, (kill_coords[5][0], kill_coords[5][1], kill_coords[5][2] + 0.34)),
        (375, (-4.50, 2.95, 1.60)),
    ]
    for fr_a, pos_a in gun_aim_keys:
        gun_aim_target.location = pos_a
        gun_aim_target.keyframe_insert(data_path="location", frame=fr_a)

    # Weapon swaps on Lao Chen:
    # - Waist belt holster gun (`LaoChen_Holster_Undertaker`) visible F1..55 -> drawn straight into right hand at F56!
    hand_fg = bpy.data.objects.get("LaoChen_Hand_FlareGun")
    if hand_fg:
        for ch in hand_fg.children_recursive:
            if ch.type == "MESH":
                set_vis_const(ch, 1, False, recursive=False)
    holster_root, holster_gun = build_laochen_waist_holster_gun(col_fx, crate_gun, arm)
    set_vis_const(holster_gun, 1, True, recursive=True)
    set_vis_const(holster_gun, 56, False, recursive=True)

    hand_gun, muzzle_flash, muzzle_light = duplicate_undertaker_for_laochen_hand(col_fx, crate_gun, arm, gun_aim_target)
    set_vis_const(hand_gun, 1, False, recursive=True)
    set_vis_const(hand_gun, 56, True, recursive=True)
    set_vis_const(hand_gun, 226, False, recursive=True)

    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    hand_g = bpy.data.objects.get("LaoChen_Hand_Grenade")
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if chest_g1:
        set_vis_const(chest_g1, 1, True, recursive=True)
        set_vis_const(chest_g1, 226, False, recursive=True)
    if hand_g:
        set_vis_const(hand_g, 1, False, recursive=True)
        set_vis_const(hand_g, 226, True, recursive=True)
        set_vis_const(hand_g, 246, False, recursive=True)
    if ichor_obj:
        set_vis_const(ichor_obj, 1, False, recursive=False)
        set_vis_const(ichor_obj, 213, True, recursive=False)
    mat_ichor = bpy.data.materials.get("LaoChen_AlienIchor_Mat")
    if mat_ichor and mat_ichor.node_tree:
        val_ig = mat_ichor.node_tree.nodes.get("Ichor_Glow")
        if val_ig:
            for fr, gv in [(1, 0.0), (212, 0.0), (215, 1.9), (375, 1.4)]:
                val_ig.outputs[0].default_value = gv
                val_ig.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    # Animate `Cavern_SteelElevatorCage_SlidingGate`: stays OPEN while Lao Chen enters first (`F250..268`),
    # then POV's gloved right hand reaches out & physically SHOVES it shut left-to-right (`F268..281`)!
    sliding_gate = bpy.data.objects.get("Cavern_SteelElevatorCage_SlidingGate")
    if sliding_gate:
        gx_open = float(sliding_gate.location.x)
        gx_shut = gx_open + 1.44
        for fr_g, gx_val in [(1, gx_open), (268, gx_open), (274, gx_open + 0.82), (281, gx_shut), (375, gx_shut)]:
            sliding_gate.location.x = gx_val
            sliding_gate.keyframe_insert(data_path="location", index=0, frame=fr_g)
        build_pov_gate_push_hand(col_fx, sliding_gate, arm)

    # 3. Append Phase 1 Brain + 20 Animated Creepers Swarm (`05_Boss_Swarm_Formation`)
    boc_anchor, col_boc, _ = u.append_boc_collection("05_Boss_Swarm_Formation", "S02_BoC_Swarm_Anchor")
    boss_rig = bpy.data.objects.get("BoC_SwarmBoss_P1_Rig")
    swarm_root = bpy.data.objects.get("BoC_Swarm_SwarmRoot")
    for r in (boss_rig, swarm_root):
        if r:
            r.parent = None
            r.scale = (0.86, 0.86, 0.86)

    # (a) Phase 1 Brain: STRICT FORMATION DISCIPLINE — ALWAYS 3.0..4.0m BEHIND THE CREEPERS!
    #     NEVER rushes ahead of the eyes! Only drifts closer down the corridor AFTER Grenade #1 wipes all 14 eyes!
    if boss_rig:
        for fr, loc, rz_deg in [
            (1,   ( 8.60, 3.35, 3.85), -95.0),  # Looming high BEHIND the 20 eyes!
            (70,  ( 8.10, 3.35, 3.45), -92.0),  # Slow ominous advance (`+2.15m` behind eyes)
            (140, ( 6.50, 3.30, 3.05), -90.0),  # Strictly `+3.1m` behind eyes!
            (200, ( 3.00, 3.25, 2.75), -90.0),  # Strictly `+3.6m` behind eyes!
            (246, ( 0.90, 3.15, 2.55), -92.0),  # Still WAY BACK in corridor when Grenade #1 is thrown!
            (286, (-0.80, 3.10, 2.45), -95.0),  # Safely behind the corridor blast!
            (330, (-4.10, 2.95, 2.20), -115.0), # Drifting forward through smoke AFTER eyes are wiped!
            (375, (-6.65, 2.55, 2.05), -150.0), # Solidified & emerging outside the closed iron bars -> S03!
        ]:
            boss_rig.location = loc
            boss_rig.rotation_euler = (math.radians(8.0), 0.0, math.radians(rz_deg))
            boss_rig.keyframe_insert(data_path="location", frame=fr)
            boss_rig.keyframe_insert(data_path="rotation_euler", frame=fr)

        for fr, a in [(1, 0.56), (295, 0.56), (338, 0.92), (375, 1.00)]:
            u.set_boc_object_alpha(boss_rig, a, frame=fr)

    # (b) 20 Creepers Swarm: SLOWER, STEADIER pursuit down the corridor (`X_boss >= X_swarm + 3.0m`) ->
    #     WIPED OUT IN THE CORRIDOR at `(-4.40, 2.95, 1.85)` at `F286` BEFORE EVER REACHING THE ELEVATOR!
    if swarm_root:
        for fr, loc, sc in [
            (1,   ( 6.80, 3.15, 3.30), 0.86),
            (70,  ( 5.95, 3.25, 2.55), 0.82),
            (140, ( 3.40, 3.25, 2.25), 0.78),
            (200, (-0.60, 3.15, 2.05), 0.74),
            (246, (-2.80, 3.05, 1.95), 0.72),  # Still down the corridor when Lao Chen throws Grenade #1!
            (286, (-4.40, 2.95, 1.85), 0.72),  # BLOWN UP IN THE CORRIDOR BEFORE REACHING THE ELEVATOR!
        ]:
            swarm_root.location = loc
            swarm_root.scale = (sc, sc, sc)
            swarm_root.keyframe_insert(data_path="location", frame=fr)
            swarm_root.keyframe_insert(data_path="scale", frame=fr)

        set_vis_const(swarm_root, 1, True, recursive=True)
        set_vis_const(swarm_root, 287, False, recursive=True)

    creeper_roots = sorted(
        [o for o in col_boc.all_objects if "Creeper_" in o.name and o.parent == swarm_root],
        key=lambda o: o.name
    )
    kill_targets = creeper_roots[:6]

    # Animate Lao Chen's 2-frame muzzle flash & orange light burst on every single shot!
    if muzzle_flash and muzzle_light:
        set_vis_const(muzzle_flash, 1, False, recursive=True)
        for sfr in shot_frames:
            set_vis_const(muzzle_flash, sfr, True, recursive=True)
            set_vis_const(muzzle_flash, sfr + 2, False, recursive=True)
            for fr_m, en in [(sfr - 1, 0.0), (sfr, 620.0), (sfr + 1, 240.0), (sfr + 2, 0.0)]:
                muzzle_light.energy = en
                muzzle_light.keyframe_insert(data_path="energy", frame=fr_m)

    # Also build sleek thin amber-gold tracer streaks starting at Lao Chen's EXACT evaluated gun muzzle!
    mat_tr, _ = make_emissive_mat("S02_BulletTracer_Mat", (1.0, 0.58, 0.14, 1.0), strength=28.0)
    for ki, (sfr, kloc) in enumerate(zip(shot_frames, kill_coords)):
        if ki < len(kill_targets):
            kc = kill_targets[ki]
            kc.parent = None
            if kc.animation_data:
                kc.animation_data_clear()
            kc.scale = (0.76, 0.76, 0.76)
            set_vis_const(kc, 1, True, recursive=True)
            set_vis_const(kc, sfr + 2, False, recursive=True)
            start_pt = (kloc[0] + (2.0 if ki < 5 else 0.0), kloc[1] + (-0.3 if ki < 5 else -1.8), kloc[2] + 0.75)
            for fr_k, pos in [(1, start_pt), (max(1, sfr - 20), start_pt), (sfr, kloc), (sfr + 1, kloc)]:
                kc.location = pos
                kc.keyframe_insert(data_path="location", frame=fr_k)

        # Spawn realistic dark-crimson Fresnel blood-mist pop at Creeper impact point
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
        emp = ntp.nodes.new("ShaderNodeEmission"); emp.inputs["Color"].default_value = (0.30, 0.015, 0.012, 1.0); emp.inputs["Strength"].default_value = 1.35
        trp = ntp.nodes.new("ShaderNodeBsdfTransparent")
        mixp = ntp.nodes.new("ShaderNodeMixShader")
        ntp.links.new(m2p.outputs["Value"], mixp.inputs["Fac"])
        ntp.links.new(trp.outputs["BSDF"], mixp.inputs[1]); ntp.links.new(emp.outputs["Emission"], mixp.inputs[2])
        ntp.links.new(mixp.outputs["Shader"], outp.inputs["Surface"])

        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.20, location=kloc)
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
        for fr_p, sc_p, fa_p in [(sfr + 1, 0.65, 1.45), (sfr + 4, 2.6, 1.15), (sfr + 10, 4.1, 0.0)]:
            pop_o.scale = (sc_p, sc_p, sc_p)
            pop_o.keyframe_insert(data_path="scale", frame=fr_p)
            val_pf.outputs[0].default_value = fa_p
            val_pf.outputs[0].keyframe_insert(data_path="default_value", frame=fr_p)

        # Sleek thin bullet tracer starting from Lao Chen's EXACT evaluated muzzle world position!
        if muzzle_flash is not None:
            scene.frame_set(sfr)
            bpy.context.view_layer.update()
            start_muzzle = muzzle_flash.matrix_world.translation.copy()
        else:
            start_muzzle = Vector(eval_catmull_path([(f, p) for f, p, _ in lc_keys], sfr)) + Vector((0.35 if ki < 5 else 0.0, -0.20, 1.38))
        v_dir = Vector(kloc) - start_muzzle
        v_len = max(0.2, v_dir.length)
        mid = (start_muzzle + Vector(kloc)) * 0.5
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0045, depth=v_len, location=mid)
        tr_o = bpy.context.active_object
        tr_o.name = f"S02_Tracer_{ki:02d}"
        tr_o.rotation_euler = v_dir.normalized().to_track_quat('Z', 'Y').to_euler()
        tr_o.data.materials.append(mat_tr)
        for c in list(tr_o.users_collection):
            c.objects.unlink(tr_o)
        col_fx.objects.link(tr_o)
        if hasattr(tr_o, "visible_shadow"):
            tr_o.visible_shadow = False
        set_vis_const(tr_o, 1, False)
        set_vis_const(tr_o, sfr, True)
        set_vis_const(tr_o, sfr + 2, False)

    # (c) Two foreground swooping Creepers:
    #     - Hit-Creeper #1 slashes Lao Chen's left Tyvek sleeve at f=212!
    #     - Hit-Creeper #2 slams straight into POV's visor right after Glance #2 at f=210 (triggering Darkness debuff)!
    hit_creepers = []
    src_creeper = creeper_roots[-1] if creeper_roots else None
    if src_creeper:
        for hname in ("S02_HitCreeper_01_SlashLaoChen", "S02_HitCreeper_02_SlamPOV"):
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

    # 4. Create CONTAIN-03 POV Camera Rig (24mm) + Left Bio-Scanner + Darkness Vignette (ZERO FPS RIGHT HAND/GUN!)
    lens_mm = 24.0
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=lens_mm, lamp_energy=410.0, lamp_spot_deg=68.0)
    scanner_root, scanner_led_mat = u.create_pov_left_scanner(col_shot, cam)
    scanner_root.scale = (0.80, 0.80, 0.80)
    vignette_pl, darkness_val = create_darkness_vignette_plane(col_fx, cam, lens_mm=lens_mm)

    # Lock ALL 20 Creepers + 2 Hit-Creepers' golden-amber pupils DEAD ONTO POV!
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

    if len(hit_creepers) == 2:
        hc1, hc2 = hit_creepers
        # Hit-Creeper #1: slashes Lao Chen's left shoulder IN CORRIDOR at F212
        set_vis_const(hc1, 1, False, recursive=True)
        set_vis_const(hc1, 196, True, recursive=True)
        set_vis_const(hc1, 228, False, recursive=True)
        for fr, loc in [
            (196, (-3.10, 3.10, 2.15)),
            (206, (-4.85, 3.55, 1.75)),
            (212, (-5.80, 3.95, 1.50)),  # Slashes Lao Chen left sleeve in corridor!
            (220, (-5.15, 3.45, 1.85)),
            (228, (-4.20, 3.05, 2.15)),
        ]:
            hc1.location = loc
            hc1.keyframe_insert(data_path="location", frame=fr)

        # Hit-Creeper #2: rockets straight at POV's lens IN CORRIDOR right as you whip back from Glance #2 (`F210`)!
        set_vis_const(hc2, 1, False, recursive=True)
        set_vis_const(hc2, 198, True, recursive=True)
        set_vis_const(hc2, 219, False, recursive=True)  # Blown away by Lao Chen's point-blank Shot #6 at F218!
        for fr, loc in [
            (198, (-2.80, 2.85, 1.95)),
            (205, (-5.10, 3.25, 1.65)),
            (210, (-6.55, 3.48, 1.48)),  # SLAMS STRAIGHT INTO POV VISOR IN CORRIDOR!
            (215, (-5.35, 3.30, 1.65)),
            (218, (-4.85, 3.25, 1.68)),
        ]:
            hc2.location = loc
            hc2.keyframe_insert(data_path="location", frame=fr)

    # Darkness debuff vignette triggered by Hit-Creeper #2 visor slam at F210!
    for fr, dv in [(1, 0.0), (209, 0.0), (212, 0.86), (225, 0.70), (236, 0.0), (375, 0.0)]:
        darkness_val.outputs[0].default_value = dv
        darkness_val.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    # 5. Combat VFX: Grenade #1 Thrown IN CORRIDOR Right Before Entering Elevator (`f=246..286`)
    #    -> Lao Chen enters cage -> POV SLAMS IRON GATE SHUT (`f=268..281`)
    #    -> Detonates Down Corridor (`-4.40, 2.95, 1.55`) BEFORE Creepers Arrive (`f=286`), Viewed THROUGH Iron Bars!
    samples, grenade_root = append_props_for_s02(col_fx)
    blast_loc = (-4.40, 2.95, 1.55)
    if grenade_root:
        set_vis_const(grenade_root, 1, False, recursive=True)
        set_vis_const(grenade_root, 246, True, recursive=True)
        set_vis_const(grenade_root, 287, False, recursive=True)
        for fr in range(246, 288, 2):
            t_g = (fr - 246) / 40.0
            gx = lerp(-6.35, blast_loc[0], t_g)
            gy = lerp(3.95, blast_loc[1], t_g)
            gz = lerp(1.52, blast_loc[2] - 0.10, t_g) + 0.95 * math.sin(t_g * math.pi)
            grenade_root.location = (gx, gy, gz)
            grenade_root.rotation_euler = (fr * 0.35, fr * 0.22, fr * 0.18)
            grenade_root.keyframe_insert(data_path="location", frame=fr)
            grenade_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    mat_blast = bpy.data.materials.new("S02_BlastFireSmoke_Mat")
    if hasattr(mat_blast, "surface_render_method"):
        mat_blast.surface_render_method = "BLENDED"
    nt_b = mat_blast.node_tree; nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    tc_b = nt_b.nodes.new("ShaderNodeTexCoord")
    lw_b = nt_b.nodes.new("ShaderNodeLayerWeight"); lw_b.inputs["Blend"].default_value = 0.55
    n_b = nt_b.nodes.new("ShaderNodeTexNoise")
    n_b.inputs["Scale"].default_value = 3.8; n_b.inputs["Detail"].default_value = 8.0; n_b.inputs["Roughness"].default_value = 0.68
    nt_b.links.new(tc_b.outputs["Object"], n_b.inputs["Vector"])
    inv_f = nt_b.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
    nt_b.links.new(lw_b.outputs["Facing"], inv_f.inputs[1])
    edge_m = nt_b.nodes.new("ShaderNodeMath"); edge_m.operation = "MULTIPLY"
    nt_b.links.new(inv_f.outputs["Value"], edge_m.inputs[0]); nt_b.links.new(n_b.outputs["Fac"], edge_m.inputs[1])
    val_bfade = nt_b.nodes.new("ShaderNodeValue"); val_bfade.name = "Blast_Alpha"; val_bfade.outputs[0].default_value = 0.0
    a_mul = nt_b.nodes.new("ShaderNodeMath"); a_mul.operation = "MULTIPLY"; a_mul.use_clamp = True
    nt_b.links.new(edge_m.outputs["Value"], a_mul.inputs[0]); nt_b.links.new(val_bfade.outputs[0], a_mul.inputs[1])
    ramp_b = nt_b.nodes.new("ShaderNodeValToRGB")
    ramp_b.color_ramp.elements[0].position = 0.25; ramp_b.color_ramp.elements[0].color = (0.02, 0.008, 0.006, 1.0)
    e_m1 = ramp_b.color_ramp.elements.new(0.55); e_m1.color = (0.62, 0.08, 0.01, 1.0)
    e_m2 = ramp_b.color_ramp.elements.new(0.78); e_m2.color = (1.00, 0.36, 0.03, 1.0)
    ramp_b.color_ramp.elements[3].position = 0.93; ramp_b.color_ramp.elements[3].color = (1.00, 0.80, 0.28, 1.0)
    nt_b.links.new(n_b.outputs["Fac"], ramp_b.inputs["Fac"])
    em_b = nt_b.nodes.new("ShaderNodeEmission"); em_b.inputs["Strength"].default_value = 5.2
    nt_b.links.new(ramp_b.outputs["Color"], em_b.inputs["Color"])
    tr_b = nt_b.nodes.new("ShaderNodeBsdfTransparent")
    mix_b = nt_b.nodes.new("ShaderNodeMixShader")
    nt_b.links.new(a_mul.outputs["Value"], mix_b.inputs["Fac"])
    nt_b.links.new(tr_b.outputs["BSDF"], mix_b.inputs[1]); nt_b.links.new(em_b.outputs["Emission"], mix_b.inputs[2])
    nt_b.links.new(mix_b.outputs["Shader"], out_b.inputs["Surface"])

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.48, location=blast_loc)
    blast_obj = bpy.context.active_object
    blast_obj.name = "S02_GrenadeBlast_Fireball"
    for v in blast_obj.data.vertices:
        p = v.co
        v.co *= 1.0 + 0.32 * math.sin(p.x * 11.0) * math.cos(p.y * 10.0) + 0.22 * math.sin(p.z * 14.0 + p.x * 7.0)
    for p in blast_obj.data.polygons:
        p.use_smooth = True
    blast_obj.data.materials.append(mat_blast)
    for c in list(blast_obj.users_collection):
        c.objects.unlink(blast_obj)
    col_fx.objects.link(blast_obj)
    if hasattr(blast_obj, "visible_shadow"):
        blast_obj.visible_shadow = False
    set_vis_const(blast_obj, 1, False)
    set_vis_const(blast_obj, 286, True)
    set_vis_const(blast_obj, 314, False)
    for fr, sc, fac in [(286, 0.6, 1.75), (290, 3.2, 1.65), (296, 4.6, 1.05), (305, 5.6, 0.35), (313, 6.2, 0.0)]:
        blast_obj.scale = (sc, sc, sc)
        blast_obj.rotation_euler = (fr * 0.12, fr * 0.08, fr * 0.15)
        blast_obj.keyframe_insert(data_path="scale", frame=fr)
        blast_obj.keyframe_insert(data_path="rotation_euler", frame=fr)
        val_bfade.outputs[0].default_value = fac
        val_bfade.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    rng_sp = random.Random(202)
    mat_spark, _ = make_emissive_mat("S02_BlastSpark_Mat", (1.0, 0.65, 0.16, 1.0), strength=32.0)
    for si in range(12):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=blast_loc)
        sp = bpy.context.active_object
        sp.name = f"S02_BlastSpark_{si:02d}"
        sp.scale = (0.018, 0.24, 0.018)
        sp.data.materials.append(mat_spark)
        for c in list(sp.users_collection):
            c.objects.unlink(sp)
        col_fx.objects.link(sp)
        dx = rng_sp.uniform(-1.8, 1.8); dy = rng_sp.uniform(1.2, 4.2); dz = rng_sp.uniform(-0.8, 1.5)
        set_vis_const(sp, 1, False); set_vis_const(sp, 287, True); set_vis_const(sp, 302, False)
        sp.rotation_euler = (math.atan2(dz, dy), 0.0, math.atan2(-dx, dy))
        for fr, t_sp in [(287, 0.0), (301, 1.0)]:
            sp.location = (blast_loc[0] + dx * t_sp, blast_loc[1] + dy * t_sp, blast_loc[2] + dz * t_sp - 0.55 * t_sp * t_sp)
            sp.keyframe_insert(data_path="location", frame=fr)

    ld_b = bpy.data.lights.new("S02_GrenadeBlast_Light", type="POINT")
    ld_b.color = (1.0, 0.54, 0.16); ld_b.shadow_soft_size = 0.80
    lo_b = bpy.data.objects.new("S02_GrenadeBlast_Light", ld_b)
    col_fx.objects.link(lo_b); lo_b.location = (-4.80, 2.95, 1.70)
    for fr, en in [(1, 0.0), (285, 0.0), (287, 6800.0), (291, 3800.0), (299, 950.0), (313, 0.0), (375, 0.0)]:
        ld_b.energy = en
        ld_b.keyframe_insert(data_path="energy", frame=fr)

    # 3 Glowing Wet Tissue Samples blasted down corridor through the 28cm iron bar gaps onto cage floor grate (`f=298..332`)!
    sample_targets = [
        ((-7.65, 5.82, 0.03), (-5.20, 3.10, 1.45)),
        ((-7.38, 6.12, 0.03), (-4.95, 2.95, 1.60)),
        ((-8.02, 5.98, 0.03), (-5.45, 3.25, 1.38)),
    ]
    for idx, sobj in enumerate(samples[:3]):
        end_p, start_p = sample_targets[idx]
        f0 = 298 + idx * 4; f_land = f0 + 18; f_roll = f_land + 10
        set_vis_const(sobj, 1, False); set_vis_const(sobj, f0, True)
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

    # 6. Base Camera Trajectory (subsequently split into 3 multi-camera Timeline Markers & spring-damped!)
    pov_path = [
        (1,   ( 3.45, 2.35, 1.42)),  # Exact S01 f=186 handoff!
        (42,  ( 1.65, 2.48, 1.48)),  # Backing up facing oncoming swarm & Lao Chen!
        (65,  ( 0.45, 2.55, 1.48)),  # Watching Lao Chen grab Undertaker off North-Wall Supply Crate!
        (100, (-0.85, 2.65, 1.48)),  # Backpedaling as Lao Chen fires Shots #1-#2!
        (132, (-2.85, 2.75, 1.48)),  # Backpedaling as Lao Chen fires Shots #3-#4!
        (166, (-5.45, 2.95, 1.48)),  # Glance Back #1 -> Elevator bay coming into view behind!
        (194, (-7.40, 4.15, 1.48)),  # Glance Back #2 -> Backing right into elevator doorway!
        (212, (-7.65, 5.25, 1.46)),  # Hit-Creeper #2 slams visor (`F210`) + Darkness vignette!
        (236, (-7.88, 6.48, 1.48)),  # Backed safely inside steel cage facing SOUTH (-Y)!
        (276, (-7.90, 6.75, 1.48)),  # Watching Lao Chen hurl Grenade #1!
        (294, (-7.88, 6.70, 0.88)),  # Ducking behind 1.0m solid steel blast shield!
        (346, (-7.84, 6.62, 0.92)),  # Watching 3 glowing Tissue Samples bounce onto grate!
        (375, (-7.80, 6.55, 1.38)),  # Rising slowly onto solidifying Brain -> S03!
    ]
    aim_path = [
        (1,   ( 6.45, 3.00, 3.35)),  # Exact S01 f=186 handoff!
        (45,  ( 4.65, 3.55, 2.05)),  # Framing Lao Chen & diving swarm!
        (64,  ( 2.10, 4.10, 1.25)),  # Briefly tracking Lao Chen grabbing Undertaker off illuminated crate!
        (84,  ( 4.10, 3.35, 1.95)),  # Lao Chen Shot #1 -> Creepers!
        (120, ( 1.85, 3.25, 1.85)),  # Lao Chen Shots #2-#3!
        (140, ( 0.15, 3.35, 1.90)),  # Lao Chen Shot #4!
        (178, (-2.60, 3.25, 1.85)),  # Lao Chen Shot #5!
        (210, (-7.20, 3.60, 1.65)),  # Facing doorway as Hit-Creeper #2 slams visor!
        (274, (-7.45, 2.40, 1.65)),  # Watching Lao Chen's Grenade #1 arc into remaining swarm!
        (298, (-7.60, 2.10, 1.15)),  # Ducking behind 1.0m steel shield!
        (334, (-7.65, 5.55, 0.22)),  # Glancing down at 3 glowing Tissue Samples on steel grate!
        (356, (-7.60, 2.10, 1.95)),  # Raising gaze back out into red-hazed tunnel!
        (375, (-7.60, 2.25, 2.00)),  # Locking onto solidifying Brain -> S03!
    ]

    for fr in range(1, 376):
        px, py, pz = eval_catmull_path(pov_path, fr)
        ax, ay, az = eval_catmull_path(aim_path, fr)
        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (0.0, 0.0, 0.0)
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)

        # Left Bio-Scanner ergonomic breathing / lowering on duck
        if 286 <= fr <= 346:
            scanner_root.location = (-0.252, -0.255, -0.455)
            scanner_root.rotation_euler = (math.radians(-10.0), math.radians(24.0), math.radians(-14.0))
        else:
            scanner_root.location = (-0.242, -0.205, -0.455)
            scanner_root.rotation_euler = (math.radians(-20.0), math.radians(24.0), math.radians(-14.0))
        scanner_root.keyframe_insert(data_path="location", frame=fr)
        scanner_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    led_bsdf = next((n for n in scanner_led_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if led_bsdf:
        for fr in range(1, 376, 4):
            led_bsdf.inputs["Emission Strength"].default_value = 18.0 if ((fr // 4) % 2 == 0) else 1.5
            led_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    ld_sw = bpy.data.lights.new("S02_LeftCorridor_SwarmRim", type="POINT")
    ld_sw.color = (1.0, 0.22, 0.10); ld_sw.energy = 260.0; ld_sw.shadow_soft_size = 1.1
    lo_sw = bpy.data.objects.new("S02_LeftCorridor_SwarmRim", ld_sw)
    col_shot.objects.link(lo_sw); lo_sw.location = (-7.60, 0.40, 3.20)

    scene.frame_set(1)
    bpy.context.view_layer.update()
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT02_BLEND, compress=True)
    print(f"[SAVED SHOT 02 OPTION A BASE] {OUT_SHOT02_BLEND}")


if __name__ == "__main__":
    build_shot02()
