#!/usr/bin/env python3
"""
Shot 06 Builder (V4): S06 — 矿道狂奔 + 老周摔倒折返 + 雷管炸断身躯（上半身炸飞向前、后半身断口长头钻墙→对侧破壁）+ 双虫蓄力夹击吞镜摔地 + 闪烁蔓延
Duration: 20.0 seconds (Frames 1..600 @ 30fps)
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

Exact Beat-by-Beat Visual Storytelling:
  1) f=  1..148: Exact S05 f=42 pickup at breach mouth -> BOTH whip 180° & SPRINT down the 42m mine tunnel (`-Y`)!
                 Protagonist whips head BACK over shoulder (`f=58..105`) while running to see colossal Worm #1 chasing!
  2) f=148..224: Lao Zhou trips & falls hard onto the wet rails (`11_S06_Fall_To_Knees`, landing at `Y=-12.55m`).
                 Protagonist slams on brakes and rushes RIGHT BACK beside fallen Lao Zhou, spinning around (`+Y`)!
  3) f=224..312: Worm #1 coils visibly across the tunnel EXPOSING its thick multi-eyed mid-body (`(+0.30, -5.8, 1.50)`)
                 while its head curves left (`(-0.70, -7.8, 1.35)`). Protagonist's real gloved right hand hurls lit red
                 dynamite (`f=254..276`) DIRECTLY INTO ITS EXPOSED BODY!
                 BOOM (`f=276`): Fireball + billowing dark smoke & dust + 26 glowing indigo Shadow Scales!
                 - FRONT HALF (`Head + 7 segs`) is visibly BLASTED FORWARD tumbling limp onto the wet rails right in
                   front of you (`Y=-9.6m`)!
                 - MIDDLE (`3 segs`) vaporized in smoke & scales!
                 - REAR HALF (`32 segs`) halts stunned behind the blast smoke (`Y=-5.0m`), exposed severed stump smoking!
  4) f=312..406: Brief panting relief ("以为结束了...") -> AT `f=338..366` a BRAND-NEW FANGED HEAD (`EoW_S06_RegenHead`)
                 visibly SPROUTS out of the severed rear stump at `Y=-5.0m`!
                 THEN AT `f=368..404`: The newly regenerated rear half swerves sharply LEFT and **BURROWS STRAIGHT
                 INTO THE LEFT TUNNEL ROCK WALL (`X=-1.92m, Y=-6.0m`)** with rock dust & burrow hole until its tail
                 disappears completely inside the wall! Meanwhile the blown-forward Front Half revives on the rails!
  5) f=406..460: CRASH! Thunderous wall smash behind them (`-Y` exit at `Y=-20.5m`)! Camera whips 180° just as the
                 burrowed Worm #2 SMASHES STRAIGHT OUT OF THE OPPOSITE RIGHT ROCK WALL (`X=+1.92m`), blasting rock chunks,
                 splintered timber beams & swirling dust across the rails, sealing off the exit!
  6) f=460..561: Frantic double-take looking BOTH ways (`+Y` Front Half revived & charging <-> `-Y` Wall-Breaker Worm #2
                 charging acid-green!) -> BOTH lunge inward toward center!
                 At `f=546..561`, **Worm #2 BARRELS ALL THE WAY INTO THE CAMERA LENS (`0.36m` away at `f=559`)**,
                 massive wide-open fanged jaws & glowing green throat filling 100% of frame and SNAPPING SHUT (`f=561`)!
  7) f=561..600: Violent swallow/strike impact knocks helmetcam spinning down onto the wet mud floor (`(0.30, -13.10, 0.14)`,
                 Roll `+14°`) with damaged-contact flicker (`有点闪`), framing Lao Zhou's fallen cracked yellow hard hat
                 (`(-0.46, -15.05)`), dark-indigo Shadow Scales & organic dark-purple corruption veins visibly creeping
                 across the rock wall (`Corruption_Spread: 0 -> 0.42`, seamless 1-take handoff to S07 f=1)!
"""

import math
import os
import sys
import random
import bmesh
import bpy
from mathutils import Vector, Euler, Matrix

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su
import prop_eow_v1 as eow

OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot06_run_split_blockade.blend")

# Exact S05 f=42 (= S04 f=300) camera rig transform for seamless 1-take continuation!
S05_END_CAM_LOC = Vector((0.1225, 5.7800, 1.2877))
S05_END_CAM_ROT = Euler((math.radians(100.677), math.radians(-1.111), math.radians(0.671)), 'XYZ')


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


def keyframe_worm_timeline(seg_objs, curve_obj, seg_scale, seg_spacing, head_t_keyframes):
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
    return curve_len, dt_per_seg


def animate_mandibles(head_name, jaw_kfs):
    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        m_obj = bpy.data.objects.get(f"{head_name}_Mandible_{tag}")
        if not m_obj:
            continue
        if m_obj.animation_data:
            m_obj.animation_data.action = None
        for fr, deg in jaw_kfs:
            m_obj.rotation_euler.z = math.radians(-side * deg)
            m_obj.keyframe_insert(data_path="rotation_euler", index=2, frame=fr)


def extract_fp_right_hand_throw(scene, arm, col_fx, cam_rig):
    body = bpy.data.objects.get("LaoZhou_Body")
    if not body:
        return None

    scene.frame_set(1)
    deps = bpy.context.evaluated_depsgraph_get()
    ae = arm.evaluated_get(deps)
    be = body.evaluated_get(deps)

    mw_a = ae.matrix_world
    p_wr = mw_a @ ae.pose.bones["mixamorig:RightHand"].head
    p_mid = mw_a @ ae.pose.bones["mixamorig:RightHandMiddle1"].head
    p_idx = mw_a @ ae.pose.bones["mixamorig:RightHandIndex1"].head
    p_pnk = mw_a @ ae.pose.bones["mixamorig:RightHandPinky1"].head

    y_ax = (p_mid - p_wr).normalized()
    x_raw = (p_pnk - p_idx).normalized()
    z_ax = x_raw.cross(y_ax).normalized()
    x_ax = y_ax.cross(z_ax).normalized()
    basis_inv = Matrix((x_ax, y_ax, z_ax))

    keep_vgs = {
        g.index for g in body.vertex_groups
        if g.name == "mixamorig:RightForeArm" or g.name.startswith("mixamorig:RightHand")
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

    hand_me = bpy.data.meshes.new("FP_RightHand_ThrowDyn_Mesh")
    bm.to_mesh(hand_me)
    bm.free()
    be.to_mesh_clear()

    for mat in body.data.materials:
        hand_me.materials.append(mat)
    for p in hand_me.polygons:
        p.use_smooth = True

    hand_obj = bpy.data.objects.new("FP_RightHand_ThrowDyn", hand_me)
    col_fx.objects.link(hand_obj)
    hand_obj.parent = cam_rig

    hand_kfs = [
        (224, (0.30, -0.42, -0.34), ( 20, -25,  30)),
        (238, (0.15, -0.11, -0.46), (-18, -18,  14)),  # Gripping lit red dynamite clearly in right foreground!
        (248, (0.19, -0.02, -0.38), (-32, -20,   8)),  # Winding back to throw!
        (256, (0.08, -0.02, -0.58), ( 32,  12, -16)),  # Explosive forward throw release at f=256!
        (264, (-0.02, -0.22, -0.46), ( 48,  20, -24)),
        (272, (0.26, -0.48, -0.30), ( 40,  10, -10)),
    ]
    for f, loc, rdeg in hand_kfs:
        hand_obj.location = loc
        hand_obj.rotation_euler = tuple(math.radians(a) for a in rdeg)
        hand_obj.keyframe_insert(data_path="location", frame=f)
        hand_obj.keyframe_insert(data_path="rotation_euler", frame=f)

    su.keyframe_vis(hand_obj, 1, False, recursive=False)
    su.keyframe_vis(hand_obj, 226, True, recursive=False)
    su.keyframe_vis(hand_obj, 273, False, recursive=False)
    return hand_obj


def build_thrown_dynamite_arc(scene, col_fx, fp_hand, release_f=256, hit_f=276, target_pos=(0.30, -5.85, 1.52)):
    dyn_hand = su.build_planted_dynamite(
        col_fx, name="FX_HandHeld_Dynamite",
        loc=(0.0, 0.0, 0.0), rot_deg=(0, 0, 0),
        show_frame=226, hide_frame=release_f,
    )
    dyn_hand.parent = fp_hand
    dyn_hand.location = (0.015, 0.095, 0.032)
    dyn_hand.rotation_euler = (math.radians(15), math.radians(72), math.radians(12))

    scene.frame_set(release_f)
    deps = bpy.context.evaluated_depsgraph_get()
    hand_mw = fp_hand.evaluated_get(deps).matrix_world
    start_pos = hand_mw @ Vector((0.015, 0.095, 0.032))
    end_pos = Vector(target_pos)

    dyn_fly = su.build_planted_dynamite(
        col_fx, name="FX_Flying_Dynamite",
        loc=tuple(start_pos), rot_deg=(15, 72, 12),
        show_frame=release_f, hide_frame=hit_f,
    )
    arc_peak = 0.78
    for f in range(release_f, hit_f + 1):
        u = (f - release_f) / max(1.0, float(hit_f - release_f))
        p = start_pos.lerp(end_pos, u)
        p.z += 4.0 * arc_peak * u * (1.0 - u)
        dyn_fly.location = p
        dyn_fly.rotation_euler = (
            math.radians(15.0 + u * 580.0),
            math.radians(72.0 + u * 310.0),
            math.radians(12.0 - u * 420.0),
        )
        dyn_fly.keyframe_insert(data_path="location", frame=f)
        dyn_fly.keyframe_insert(data_path="rotation_euler", frame=f)

    print(f"  [THROW DYN] Seamless handoff at f={release_f} {tuple(round(v,2) for v in start_pos)} -> hit f={hit_f} {target_pos}")
    return dyn_hand, dyn_fly


def spawn_explosion_smoke_clouds(
    col_fx, origin=(0.30, -5.85, 1.50), blast_frame=276, fade_end=374,
    name_prefix="FX_S06_BlastSmoke", puff_count=12,
    drift_vec=(0.0, -3.2, 0.45), warm_tint=(0.52, 0.24, 0.08), cool_tint=(0.13, 0.11, 0.15),
    max_radius=1.75, seed=620,
):
    """Photorealistic EEVEE billowing blast smoke & dust clouds (cubic-feathered noise, zero white glare blobs!)."""
    rng = random.Random(seed)
    orig = Vector(origin)
    drift = Vector(drift_vec)

    for i in range(puff_count):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=orig)
        pf = bpy.context.active_object
        pf.name = f"{name_prefix}_Puff_{i:02d}"
        for v in pf.data.vertices:
            v.co *= rng.uniform(0.78, 1.24)
        pf.data.update()
        for p in pf.data.polygons:
            p.use_smooth = True
        su.link_exclusive(pf, col_fx)
        if hasattr(pf, "visible_shadow"):
            pf.visible_shadow = False

        mat = bpy.data.materials.new(f"{name_prefix}_Mat_{i:02d}")
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 0.82

        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = rng.uniform(2.2, 3.6)
        ns.inputs["Detail"].default_value = 6.0
        ns.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.48
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(lw.outputs["Facing"], inv.inputs[1])

        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 2.6
        nt.links.new(inv.outputs["Value"], pw.inputs[0])

        mr_n = nt.nodes.new("ShaderNodeMapRange")
        mr_n.clamp = True
        mr_n.inputs["From Min"].default_value = 0.25
        mr_n.inputs["From Max"].default_value = 0.82
        nt.links.new(ns.outputs["Fac"], mr_n.inputs["Value"])

        m_cloud = nt.nodes.new("ShaderNodeMath")
        m_cloud.operation = 'MULTIPLY'
        nt.links.new(pw.outputs["Value"], m_cloud.inputs[0])
        nt.links.new(mr_n.outputs["Result"], m_cloud.inputs[1])

        opac_val = nt.nodes.new("ShaderNodeValue")
        opac_val.name = "SmokeOpacity"
        opac_val.outputs[0].default_value = 0.0

        m_fac = nt.nodes.new("ShaderNodeMath")
        m_fac.operation = 'MULTIPLY'
        m_fac.use_clamp = True
        nt.links.new(m_cloud.outputs["Value"], m_fac.inputs[0])
        nt.links.new(opac_val.outputs[0], m_fac.inputs[1])

        nt.links.new(m_fac.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        pf.data.materials.append(mat)

        delay = (i // 3) * 2
        f0 = blast_frame + delay
        f_peak = f0 + rng.randint(10, 16)
        f_linger = int(f0 + (fade_end - f0) * rng.uniform(0.52, 0.72))
        f_end = fade_end + rng.randint(-6, 6)

        su.keyframe_vis(pf, 1, False, recursive=False)
        su.keyframe_vis(pf, f0, True, recursive=False)
        su.keyframe_vis(pf, f_end + 1, False, recursive=False)

        p_start = orig + Vector((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(-0.25, 0.25)))
        p_mid = p_start + drift * rng.uniform(0.32, 0.68) + Vector((rng.uniform(-0.9, 0.9), rng.uniform(-0.5, 0.5), rng.uniform(-0.1, 0.45)))
        p_end = p_mid + drift * rng.uniform(0.28, 0.50) + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.3), rng.uniform(0.15, 0.55)))

        r_peak = max_radius * rng.uniform(0.68, 1.08)
        r_end = r_peak * rng.uniform(1.22, 1.50)
        peak_op = rng.uniform(0.56, 0.80)

        c_hot = (warm_tint[0], warm_tint[1], warm_tint[2], 1.0)
        c_cool = (cool_tint[0] * rng.uniform(0.8, 1.3), cool_tint[1] * rng.uniform(0.8, 1.3), cool_tint[2] * rng.uniform(0.8, 1.3), 1.0)

        for fr, loc, sc, op, col in [
            (f0,       p_start, 0.28,          0.0,            c_hot),
            (f0 + 4,   p_start.lerp(p_mid, 0.45), r_peak * 0.72, peak_op, c_hot),
            (f_peak,   p_mid,   r_peak,        peak_op * 0.88, c_cool),
            (f_linger, p_mid.lerp(p_end, 0.55), r_peak * 1.15, peak_op * 0.58, c_cool),
            (f_end,    p_end,   r_end,         0.0,            c_cool),
        ]:
            pf.location = loc
            pf.scale = (sc, sc * rng.uniform(0.9, 1.2), sc * rng.uniform(0.8, 1.05))
            pf.rotation_euler = (
                rng.uniform(0, 6.28) + (fr - f0) * 0.015,
                rng.uniform(0, 6.28) + (fr - f0) * 0.012,
                rng.uniform(0, 6.28),
            )
            pf.keyframe_insert(data_path="location", frame=fr)
            pf.keyframe_insert(data_path="scale", frame=fr)
            pf.keyframe_insert(data_path="rotation_euler", frame=fr)
            opac_val.outputs[0].default_value = op
            opac_val.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
            em.inputs["Color"].default_value = col
            em.inputs["Color"].keyframe_insert(data_path="default_value", frame=fr)


def spawn_blast_shadow_scales(col_fx, blast_origin=(0.30, -5.85, 1.50), blast_frame=276, frame_end=600):
    me = su.build_shadow_scale_mesh()
    rng = random.Random(606)
    orig = Vector(blast_origin)

    hero_rest_spots = [
        ( 0.42, -14.20, 0.03), ( 0.88, -14.85, 0.03), ( 0.12, -15.35, 0.03), ( 1.05, -15.70, 0.03),
        (-0.18, -14.65, 0.03), ( 0.65, -16.15, 0.03), ( 1.28, -15.10, 0.03), (-0.75, -15.65, 0.03),
    ]
    total = 18 + len(hero_rest_spots)
    scales = []
    for i in range(total):
        sc_obj = bpy.data.objects.new(f"FX_ShadowScale_{i:02d}", me)
        col_fx.objects.link(sc_obj)
        s = rng.uniform(0.75, 1.30)
        sc_obj.scale = (s, s, s)

        if i < 18:
            land = Vector((rng.uniform(-1.35, 1.35), orig.y + rng.uniform(-7.0, 1.5), 0.025))
            flight_f = rng.randint(18, 34)
            peak_z = rng.uniform(0.65, 1.45)
            f_start = blast_frame
            launch = orig
        else:
            land = Vector(hero_rest_spots[i - 18])
            flight_f = rng.randint(20, 32)
            peak_z = rng.uniform(0.55, 1.15)
            f_start = 408
            launch = Vector((1.55, -19.8, 1.35))

        su.keyframe_vis(sc_obj, 1, False, recursive=False)
        su.keyframe_vis(sc_obj, f_start, True, recursive=False)

        r0 = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        r_end = Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(0, 6.28)))

        for step in range(0, flight_f + 1, 2):
            f = f_start + step
            u = min(1.0, step / float(flight_f))
            p = launch.lerp(land, u)
            p.z = launch.z * (1.0 - u) + land.z * u + 4.0 * peak_z * u * (1.0 - u)
            sc_obj.location = p
            sc_obj.rotation_euler = tuple(r0.lerp(r_end, u))
            sc_obj.keyframe_insert(data_path="location", frame=f)
            sc_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        sc_obj.location = land
        sc_obj.rotation_euler = tuple(r_end)
        sc_obj.keyframe_insert(data_path="location", frame=f_start + flight_f + 2)
        sc_obj.keyframe_insert(data_path="rotation_euler", frame=f_start + flight_f + 2)
        sc_obj.keyframe_insert(data_path="location", frame=frame_end)
        scales.append(sc_obj)
    return scales


def spawn_wall_breach_fx(col_fx, wall_x, wall_y, wall_z, inward_dir_x, smash_frame, frame_end, name_prefix, seed=609, with_splinters=True):
    """
    Reusable wall-burrow / wall-smash breach crater + jagged rim teeth + flying rocks/wood + swirling dust cloud!
      - Used BOTH when Regenerated Rear Half burrows INTO the Left rock wall (`X=-1.92, Y=-6.0`, `f=372`)
      - AND when it smashes OUT OF the OPPOSITE Right rock wall behind them (`X=+1.92, Y=-20.5`, `f=406`)!
    """
    rng = random.Random(seed)
    crater_mat = su.make_emissive_mat(f"{name_prefix}_Dark_Mat", (0.018, 0.010, 0.028, 1.0), (0.04, 0.01, 0.08, 1.0), 0.14, roughness=0.95)
    rock_mat = bpy.data.materials.get("Mine_WetRock_Mat") or crater_mat
    wood_mat = su.make_emissive_mat(f"{name_prefix}_Wood_Mat", (0.16, 0.10, 0.055, 1.0), (0, 0, 0, 1), 0.0, roughness=0.88)

    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=1.16, depth=0.35, location=(wall_x, wall_y, wall_z))
    hole = bpy.context.active_object
    hole.name = f"{name_prefix}_Hole"
    hole.rotation_euler = (0.0, math.radians(90.0), 0.0)
    hole.scale = (1.0, 1.15, 1.0)
    hole.data.materials.append(crater_mat)
    su.link_exclusive(hole, col_fx)
    su.keyframe_vis(hole, 1, False, recursive=False)
    su.keyframe_vis(hole, smash_frame, True, recursive=False)

    for k in range(10):
        ang = (k / 10.0) * 2.0 * math.pi
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.22, 0.38), location=(
            wall_x + inward_dir_x * 0.10 + rng.uniform(-0.06, 0.06),
            wall_y + math.cos(ang) * 1.14,
            wall_z + math.sin(ang) * 1.05,
        ))
        rt = bpy.context.active_object
        rt.name = f"{name_prefix}_RimRock_{k:02d}"
        rt.scale = (0.65, rng.uniform(0.8, 1.3), rng.uniform(0.8, 1.3))
        rt.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        rt.data.materials.append(rock_mat)
        su.link_exclusive(rt, col_fx)
        su.keyframe_vis(rt, 1, False, recursive=False)
        su.keyframe_vis(rt, smash_frame, True, recursive=False)

    n_chunks = 24 if with_splinters else 12
    for i in range(n_chunks):
        is_wood = with_splinters and (i >= 16)
        if is_wood:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wall_x, wall_y, wall_z))
            o = bpy.context.active_object
            o.name = f"{name_prefix}_Splinter_{i-16:02d}"
            o.scale = (rng.uniform(0.06, 0.11), rng.uniform(0.45, 0.95), rng.uniform(0.05, 0.09))
            o.data.materials.append(wood_mat)
        else:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.08, 0.22), location=(wall_x, wall_y, wall_z))
            o = bpy.context.active_object
            o.name = f"{name_prefix}_Chunk_{i:02d}"
            o.scale = (rng.uniform(0.7, 1.3), rng.uniform(0.7, 1.3), rng.uniform(0.6, 1.1))
            o.data.materials.append(rock_mat)
        su.link_exclusive(o, col_fx)
        su.keyframe_vis(o, 1, False, recursive=False)
        su.keyframe_vis(o, smash_frame, True, recursive=False)

        p0 = Vector((wall_x + inward_dir_x * 0.15, wall_y + rng.uniform(-0.7, 0.7), rng.uniform(0.7, 2.2)))
        # Keep debris near the breach crater (`+-2.4m`) so it NEVER clutters the fallen yellow hard hat at Y=-15.05m!
        p1 = Vector((wall_x + inward_dir_x * rng.uniform(0.5, 3.0), wall_y + rng.uniform(-2.0, 2.4), 0.07))
        p1.x = max(-1.55, min(1.55, p1.x))
        dur = rng.randint(15, 28)
        peak = rng.uniform(0.35, 1.25)
        r0 = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        r1 = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28)))
        for st in range(0, dur + 1, 3):
            u = min(1.0, st / float(dur))
            p = p0.lerp(p1, u)
            p.z = p0.z * (1.0 - u) + p1.z * u + 4.0 * peak * u * (1.0 - u)
            o.location = p
            o.rotation_euler = tuple(r0.lerp(r1, u))
            o.keyframe_insert(data_path="location", frame=smash_frame + st)
            o.keyframe_insert(data_path="rotation_euler", frame=smash_frame + st)
        o.location = p1
        o.rotation_euler = tuple(r1)
        o.keyframe_insert(data_path="location", frame=smash_frame + dur + 2)
        o.keyframe_insert(data_path="location", frame=frame_end)

    spawn_explosion_smoke_clouds(
        col_fx, origin=(wall_x + inward_dir_x * 0.35, wall_y, wall_z),
        blast_frame=smash_frame, fade_end=min(frame_end, smash_frame + 55),
        name_prefix=f"{name_prefix}_Dust", puff_count=7,
        drift_vec=(inward_dir_x * 1.4, 1.2 if wall_y < -15 else -1.4, 0.45),
        warm_tint=(0.45, 0.38, 0.32), cool_tint=(0.16, 0.14, 0.19),
        max_radius=1.45, seed=seed + 3,
    )


def build_damaged_cam_flicker_overlay(col_fx, cam_16, start_f=559, end_f=600):
    mat = bpy.data.materials.new("S06_CamDamageFlicker_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    dark = nt.nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = (0.015, 0.008, 0.025, 1.0)
    dark.inputs["Strength"].default_value = 0.05
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.0
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(dark.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'BLENDED'
    elif hasattr(mat, "blend_method"):
        mat.blend_method = 'BLEND'

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.active_object
    pl.name = "FX_DamagedCam_FlickerVeil"
    pl.scale = (0.55, 0.35, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(mat)
    su.link_exclusive(pl, col_fx)
    pl.parent = cam_16
    pl.location = (0.0, 0.0, -0.22)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    su.keyframe_vis(pl, 1, False, recursive=False)
    su.keyframe_vis(pl, start_f, True, recursive=False)

    # 2-frame crunch impact blackout right as Worm #2's jaws snap around lens (`f=560..561`),
    # followed by erratic damaged-camera contact flickering (`有点闪`) on the wet mud floor!
    dip_schedule = {
        560: 0.86, 561: 0.94, 562: 0.35, 563: 0.0,
        567: 0.72, 568: 0.25, 569: 0.0,
        576: 0.80, 577: 0.0,
        585: 0.65, 586: 0.18, 587: 0.0,
        594: 0.78, 595: 0.0,
    }
    for f in range(start_f, end_f + 1):
        val = dip_schedule.get(f, 0.0)
        mix.inputs["Fac"].default_value = val
        mix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=f)
    return pl


def blend_cam_start_to_s05_exact(rig, blend_frames=8):
    scene = bpy.context.scene
    sampled = {}
    for f in range(1, blend_frames + 1):
        scene.frame_set(f)
        sampled[f] = (rig.location.copy(), rig.rotation_euler.copy())
    q0 = S05_END_CAM_ROT.to_quaternion()
    for f in range(1, blend_frames + 1):
        u = (f - 1) / float(blend_frames)
        s = u * u * (3.0 - 2.0 * u)
        lt, rt = sampled[f]
        rig.location = S05_END_CAM_LOC.lerp(lt, s)
        rig.rotation_euler = q0.slerp(rt.to_quaternion(), s).to_euler('XYZ')
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)


def main():
    print("=== Building Shot 06 (V4): 狂奔 + 摔倒折返 + 炸断上半身向前/后半身长头钻墙→对侧破壁 + 吞镜摔地蔓延 (1..600 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=True, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")
    col_eow = su.ensure_col("07_Boss_EaterOfWorlds")

    scene.frame_start = 1
    scene.frame_end = 600

    # Keep consistent S01–S05 props
    orig_pick = bpy.data.objects.get("picke_dirty_01")
    if orig_pick:
        dropped = orig_pick.copy()
        dropped.data = orig_pick.data.copy()
        dropped.animation_data_clear()
        dropped.constraints.clear()
        dropped.parent = None
        dropped.name = "FX_Dropped_Pickaxe"
        su.link_exclusive(dropped, col_fx)
        dropped.location = (-0.52, 4.98, 0.055)
        dropped.rotation_euler = (math.radians(88), math.radians(-4), math.radians(-22))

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

    # 1. Attach Organic Domain-Warped Corruption Vein Spread Driver to `Mine_WetRock_Mat` & `Mine_MudGravel_Mat`!
    for mname in ("Mine_WetRock_Mat", "Mine_MudGravel_Mat"):
        mat_c = bpy.data.materials.get(mname)
        prog_n = su.attach_corruption_spread_driver(mat_c, origin=(1.88, -16.2, 0.72), max_radius=5.6)
        if prog_n:
            for f, pv in [(1, 0.0), (558, 0.0), (572, 0.14), (586, 0.28), (600, 0.42)]:
                prog_n.outputs[0].default_value = pv
                prog_n.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # 2. Shared Eater of Worlds Master Meshes (`eye_awake_glow = 2.45`)
    assets = eow.build_eow_master_meshes(eye_awake_glow=2.45)
    w_scale = 0.80
    w_spacing = 0.74

    # =========================================================================
    # A. WHOLE WORM #1 CHASE (`f=1..276`) — Coils diagonally at `f=250..276` EXPOSING its thick multi-eyed
    #    MID-BODY right across the center of the tunnel (`(0.30, -5.85, 1.50)`) while its head arcs LEFT
    #    (`(-0.78, -7.85, 1.35)`) so the audience CLEARLY sees the dynamite slam straight into its body!
    # =========================================================================
    w1_chase_pts = [
        (-2.6, 14.0, 5.80),   # Exact S05 f=42 overhead cavern coil!
        ( 1.8, 14.5, 6.20),
        ( 3.8, 15.2, 2.75),
        (-1.2, 14.9, 1.75),
        (-1.0, 13.4, 3.05),
        ( 0.05, 10.9, 2.20),  # Exact S05 f=42 roaring head!
        ( 0.15,  7.2, 1.70),  # Pouring through breach into main mine tunnel
        (-0.45,  3.2, 1.45),
        ( 0.55, -0.8, 1.65),
        ( 0.85, -3.8, 1.68),  # Sweeping RIGHT-HIGH exposing thick multi-eyed side!
        ( 0.30, -5.85, 1.50), # <-- EXPOSED MID-BODY TARGET FOR DYNAMITE HIT AT f=276!!
        (-0.78, -7.85, 1.35), # Head curving LEFT-FORWARD so mid-body is 100% visible beside it!
    ]
    w1_chase_tilts = [132, 135, -60, -55, -10, 0, 0, 0, 0, -55, -68, 0]
    w1_chase_curve = eow.build_coiling_3d_curve("EoW_S06_WholeChaseCurve", col_eow, w1_chase_pts, w1_chase_tilts)
    w1_chase_curve.data.twist_mode = 'Z_UP'
    w1_whole_root, w1_whole_segs = eow.spawn_eow_worm_on_curve(
        "EoW_S06_Whole", w1_chase_curve, assets, col_eow,
        n_body=40, seg_scale=w_scale, seg_spacing=w_spacing,
        start_head_t=0.51, end_head_t=0.995, frame_start=1, frame_end=276,
    )
    w1_whole_kfs = [
        (1,   0.510),
        (14,  0.515),
        (78,  0.655),
        (148, 0.785),
        (215, 0.895),
        (256, 0.965),
        (276, 0.998),   # Mid-body `segs 5..8` sit dead-center on `(0.30, -5.85, 1.50)` at dynamite impact!
    ]
    keyframe_worm_timeline(w1_whole_segs, w1_chase_curve, w_scale, w_spacing, w1_whole_kfs)
    animate_mandibles(w1_whole_segs[0].name, [
        (1, 33.0), (18, 22.0), (80, 28.0), (180, 24.0), (260, 32.0), (276, 36.0),
    ])
    # At `f=277` (exact explosion peak!), swap whole worm cleanly into SEPARATE Front Half + Rear Half!
    su.keyframe_vis(w1_whole_root, 1, True, recursive=True)
    su.keyframe_vis(w1_whole_root, 277, False, recursive=True)

    # =========================================================================
    # B. BLOWN-OFF FRONT HALF (`EoW_S06_FrontHalf`, Head + 6 body segs, `f=277..600`)
    #    - BLASTED FORWARD & LOW OFF TO LOWER-LEFT FLOOR (`X=-1.02, Y=-9.6, Z=0.36m`) so you CLEARLY SEE
    #      BOTH the blown-off front half lying limp on the left foreground AND the unobstructed Rear Half
    #      behind it sprouting a brand-new head & burrowing into the rock wall!!
    # =========================================================================
    front_pts = [
        ( 0.25, -5.9, 1.45),  # Exact severed rear cut point at f=276!
        (-0.65, -7.4, 1.18),  # Exact f=276 front arc!
        (-1.02, -8.8, 0.55),  # Knocked LOW-LEFT onto floor edge!
        (-1.05, -9.8, 0.36),  # <-- RESTING LIMP ON LOWER-LEFT FLOOR (`t=0.45`, leaves center/right 100% OPEN!!)
        (-0.85, -9.2, 0.72),  # Revives slowly after Rear Half burrows (`f=405..455`)
        ( 0.05, -7.8, 1.52),  # Rearing upright charging acid-green maw (`f=465..512`)!
        ( 0.12, -10.3, 1.42), # Pincer lunge toward center!
    ]
    front_tilts = [-45, -20, 0, 20, 0, 0, 0]
    front_curve = eow.build_coiling_3d_curve("EoW_S06_FrontBlastedCurve", col_eow, front_pts, front_tilts)
    front_curve.data.twist_mode = 'Z_UP'
    front_root, front_segs = eow.spawn_eow_worm_on_curve(
        "EoW_S06_FrontHalf", front_curve, assets, col_eow,
        n_body=5, seg_scale=0.72, seg_spacing=w_spacing,
        start_head_t=0.28, end_head_t=0.99, frame_start=276, frame_end=600,
    )
    front_kfs = [
        (276, 0.24),    # Exact match to whole worm front head at blast!
        (294, 0.44),    # THROWN FORWARD & LOW ONTO LEFT MUD/RAILS (`(-1.05, -9.8, 0.36)`, ZERO occlusion!)
        (304, 0.46),    # Skids to limp smoking halt on lower-left floor!
        (398, 0.46),    # Lies low on lower-left while Rear Half sprouts head & visibly burrows into wall!
        (430, 0.65),    # Twitches back to life & coils up!
        (472, 0.80),    # Reared upright facing camera charging acid-green (`Y=-7.8m`)!
        (510, 0.77),    # Recoil before pincer lunge!
        (556, 0.995),   # VIOLENT PINCER LUNGE from `+Y`!
        (600, 0.995),
    ]
    keyframe_worm_timeline(front_segs, front_curve, w_scale, w_spacing, front_kfs)
    animate_mandibles(front_segs[0].name, [
        (276, 28.0), (300, 5.0), (372, 5.0), (415, 22.0), (474, 35.0), (510, 12.0), (532, 36.0), (562, 34.0),
    ])
    su.keyframe_vis(front_root, 1, False, recursive=True)
    su.keyframe_vis(front_root, 277, True, recursive=True)

    # Acid-Green Charge-Up Glow on revived Front Half (`f=456..565`, shadowless!)
    ld_b1 = bpy.data.lights.new("Boss1_FrontChargeGlow", type='POINT')
    ld_b1.color = (0.48, 1.00, 0.14)
    ld_b1.shadow_soft_size = 0.45
    ld_b1.use_shadow = False
    lo_b1 = bpy.data.objects.new("Boss1_FrontChargeGlow", ld_b1)
    col_fx.objects.link(lo_b1)
    lo_b1.parent = front_segs[0]
    lo_b1.location = (0.0, 0.72, 0.0)
    for f, en in [(1, 0.0), (452, 0.0), (476, 130.0), (522, 155.0), (568, 0.0)]:
        ld_b1.energy = en
        ld_b1.keyframe_insert(data_path="energy", frame=f)

    # =========================================================================
    # C. SEVERED REAR HALF (`EoW_S06_RearBurrow`, 28 body segs + Tail + SPROUTING `EoW_S06_RegenHead`!)
    #    - `f=277..338`: Severed smoking stump halts behind the blast (`(+0.78, -4.4, 1.65)`) — clearly SEPARATED
    #                    far behind the blown-off Front Half lying on the rails at `Y=-9.8m`!!
    #    - `f=338..366`: BRAND-NEW FANGED HEAD SPROUTS RIGHT OUT OF THE SEVERED STUMP (`scale 0.06 -> 0.80`)!!
    #    - `f=368..405`: Newly regenerated Rear Half SWERVES SHARPLY LEFT AND **BURROWS STRAIGHT INTO THE LEFT
    #                    ROCK WALL (`X=-1.92m, Y=-5.8m -> X=-14.0m`)** until its spiky tail vanishes into the rock!!
    # =========================================================================
    rear_pts = [
        ( 0.15,  7.2, 1.70),  # Rear tunnel approach matching whole worm's tail!
        (-0.45,  3.2, 1.45),
        ( 0.55, -0.8, 1.65),
        ( 0.85, -3.8, 1.68),  # Severed stump rests visibly RIGHT-HIGH behind blast smoke at f=277..366!!
        ( 0.65, -4.9, 1.62),  # <-- NEW HEAD SPROUTS RIGHT HERE AT f=338..366!!
        (-0.45, -5.5, 1.55),  # Swerves sharply LEFT across tunnel toward Left Rock Wall!
        (-1.92, -6.0, 1.50),  # <-- DRILLING STRAIGHT INTO THE LEFT ROCK WALL (`FX_Wall1_Burrow`) AT f=374!!
        (-6.00, -6.8, 1.50),  # Burrowing deep behind rock wall!
        (-14.5, -8.2, 1.50),  # Full 28-seg body disappears completely inside wall!
        (-28.0, -9.8, 1.50),  # Tail clears wall hole cleanly by f=404!
    ]
    rear_tilts = [0, 0, 0, -45, 0, 0, 0, 0, 0, 0]
    rear_curve = eow.build_coiling_3d_curve("EoW_S06_RearBurrowCurve", col_eow, rear_pts, rear_tilts)
    rear_curve.data.twist_mode = 'Z_UP'
    rear_root, rear_segs = eow.spawn_eow_worm_on_curve(
        "EoW_S06_RearBurrow", rear_curve, assets, col_eow,
        n_body=26, seg_scale=w_scale, seg_spacing=w_spacing,
        start_head_t=0.34, end_head_t=0.99, frame_start=277, frame_end=410,
    )
    # `rear_segs[0]` IS the brand-new Regenerating Head (`EoW_S06_RearBurrow_00_Head`)!!
    # Keep `rear_segs[0]` HIDDEN until `f=338` so `f=277..337` clearly shows the headless severed body stump (`seg_01`),
    # then SPROUT `rear_segs[0]` out of the stump (`f=338..364`) before it dives into the left rock wall (`f=368..405`)!
    rear_kfs = [
        (277, 0.308),   # Severed rear stump sitting visibly at `(+0.65, -4.9, 1.62)` right behind blast!
        (336, 0.310),   # Motionless during '以为结束了...'
        (364, 0.338),   # Brand-new head sprouted & rearing out of severed stump (`(+0.2, -5.2)`)!
        (376, 0.405),   # Head smashing straight INTO left rock wall (`(-1.92, -6.0, 1.50)`)!
        (390, 0.600),   # Thick multi-eyed body visibly pouring INTO the left wall burrow hole!
        (406, 0.995),   # Tail disappears completely inside wall right as Worm #2 smashes OPPOSITE wall!
    ]
    keyframe_worm_timeline(rear_segs, rear_curve, w_scale, w_spacing, rear_kfs)
    animate_mandibles(rear_segs[0].name, [
        (338, 3.0), (358, 32.0), (374, 24.0), (390, 18.0),
    ])
    # Show rear body `segs 1..27` at `f=277..407`, hide after burrowing into wall at `f=408`!
    for idx, seg in enumerate(rear_segs):
        if idx == 0:
            su.keyframe_vis(seg, 1, False, recursive=True)
            su.keyframe_vis(seg, 338, True, recursive=True)
            su.keyframe_vis(seg, 408, False, recursive=True)
        else:
            su.keyframe_vis(seg, 1, False, recursive=True)
            su.keyframe_vis(seg, 277, True, recursive=True)
            su.keyframe_vis(seg, 408, False, recursive=True)
    # Visceral head-sprouting growth animation (`scale 0.06 -> 0.95 -> 0.80`) right out of severed stump (`f=338..364`)!
    for f, sc in [(338, 0.06), (348, 0.52), (358, 0.96), (366, w_scale), (408, w_scale)]:
        rear_segs[0].scale = (sc, sc, sc)
        rear_segs[0].keyframe_insert(data_path="scale", frame=f)

    # Violet bio-regeneration pulse light right on the sprouting head (`f=338..372`, shadowless!)
    ld_reg = bpy.data.lights.new("Boss_RegenBioFlash", type='POINT')
    ld_reg.color = (0.76, 0.22, 1.0)
    ld_reg.shadow_soft_size = 0.50
    ld_reg.use_shadow = False
    lo_reg = bpy.data.objects.new("Boss_RegenBioFlash", ld_reg)
    col_fx.objects.link(lo_reg)
    lo_reg.parent = rear_segs[0]
    lo_reg.location = (0.0, 0.55, 0.0)
    for f, en in [(1, 0.0), (336, 0.0), (350, 210.0), (366, 95.0), (382, 0.0)]:
        ld_reg.energy = en
        ld_reg.keyframe_insert(data_path="energy", frame=f)

    # Left-wall burrow hole + flying rock dust when Regenerated Rear Half drills into Left Wall (`f=372`)!
    spawn_wall_breach_fx(
        col_fx, wall_x=-1.92, wall_y=-6.0, wall_z=1.50, inward_dir_x=+1.0,
        smash_frame=372, frame_end=600, name_prefix="FX_Wall1_Burrow", seed=614, with_splinters=False,
    )

    # =========================================================================
    # D. WORM #2 (THE BURROWED REAR HALF EMERGING OUT OF THE *OPPOSITE* ROCK WALL BEHIND THEM AT `f=406`!)
    #    - Smashes straight out of RIGHT wall (`X=+1.92, Y=-20.5m`) sealing the `-Y` escape tunnel!
    #    - Charges acid-green maw (`f=490..516`) -> BARRELS ALL THE WAY INTO THE CAMERA LENS (`0.36m` away at f=559,
    #      full-screen swallowing jaws snapping shut at f=561!!) knocking the helmetcam spinning down onto the mud!!
    # =========================================================================
    w2_pts = [
        (12.0, -23.5, 1.75),  # Hidden behind opposite right tunnel rock wall
        ( 7.5, -22.2, 1.70),
        ( 4.0, -21.4, 1.65),
        ( 1.92, -20.5, 1.55), # SMASHING STRAIGHT OUT OF OPPOSITE ROCK WALL (`FX_Wall2_Smash`) AT f=406!
        ( 0.40, -20.0, 1.35), # Bursting across steel rails blocking exit!
        (-0.70, -19.2, 1.50),
        ( 0.15, -17.9, 1.66), # Rearing upright facing `+Y` charging acid-green maw!
        ( 0.34, -15.0, 1.44), # Accelerating straight down the rails at protagonist!
        ( 0.38, -13.78, 1.36),# FULL-SCREEN SWALLOW / STRIKE IMPACT (`0.98m` from lens — 100% frame-filling jaws, ZERO clip!)
    ]
    w2_tilts = [0] * len(w2_pts)
    w2_curve = eow.build_coiling_3d_curve("EoW_S06_Worm2_OppositeWallCurve", col_eow, w2_pts, w2_tilts)
    w2_curve.data.twist_mode = 'Z_UP'
    w2_root, w2_segs = eow.spawn_eow_worm_on_curve(
        "EoW_S06_Worm2", w2_curve, assets, col_eow,
        n_body=26, seg_scale=w_scale, seg_spacing=w_spacing,
        start_head_t=0.34, end_head_t=0.998, frame_start=1, frame_end=600,
    )
    w2_head_kfs = [
        (1,   0.34),
        (405, 0.34),    # Hidden until opposite-wall breakthrough right after Rear Half finishes burrowing!
        (420, 0.60),    # EXPLOSIVE BREAKTHROUGH across steel rails!
        (446, 0.74),    # Coiling across tunnel sealing exit!
        (496, 0.76),    # Towering charging acid-green maw!
        (516, 0.73),    # Coiled recoil right before fatal lunge!
        (542, 0.86),    # Accelerating straight down the rails (`Y=-15.5m`)!
        (553, 0.945),   # HUGE OPEN FANGS RUSHING RIGHT AT FACE (`0.9m` from lens!)
        (559, 0.998),   # FULL-SCREEN SWALLOW IMPACT (`0.36m` directly into lens!!)
        (565, 1.000),
        (600, 1.000),
    ]
    keyframe_worm_timeline(w2_segs, w2_curve, w_scale, w_spacing, w2_head_kfs)
    animate_mandibles(w2_segs[0].name, [
        (404, 8.0), (422, 32.0), (464, 18.0), (498, 35.0), (516, 12.0),
        (544, 38.0),   # MAXIMUM WIDE-OPEN SWALLOWING JAWS!
        (556, 38.0),   # Wrapping around camera edges!
        (561,  6.0),   # CRUNCH! Jaws snap shut right on impact!
    ])
    su.keyframe_vis(w2_root, 1, False, recursive=True)
    su.keyframe_vis(w2_root, 404, True, recursive=True)
    su.keyframe_vis(w2_root, 565, False, recursive=True)

    ld_b2 = bpy.data.lights.new("Boss2_ChargeGlow", type='POINT')
    ld_b2.color = (0.48, 1.00, 0.14)
    ld_b2.shadow_soft_size = 0.45
    ld_b2.use_shadow = False
    lo_b2 = bpy.data.objects.new("Boss2_ChargeGlow", ld_b2)
    col_fx.objects.link(lo_b2)
    lo_b2.parent = w2_segs[0]
    lo_b2.location = (0.0, 0.72, 0.0)
    for f, en in [(1, 0.0), (404, 0.0), (422, 55.0), (484, 70.0), (500, 130.0), (545, 165.0), (566, 0.0)]:
        ld_b2.energy = en
        ld_b2.keyframe_insert(data_path="energy", frame=f)

    # Opposite right-wall breach crater, flying rocks, splintered wood beams & rock dust at `f=406`!
    spawn_wall_breach_fx(
        col_fx, wall_x=+1.92, wall_y=-20.5, wall_z=1.55, inward_dir_x=-1.0,
        smash_frame=406, frame_end=600, name_prefix="FX_Wall2_Smash", seed=609, with_splinters=True,
    )

    # =========================================================================
    # 3. LAO ZHOU NLA & ZERO-SLIP SPRINT + HARD FALL CHOREOGRAPHY
    # =========================================================================
    strips = [
        {
            "action": "07_S04_Terrified_Eyes",
            "start": 1, "act_start": 230, "act_end": 245, "repeat": 1.0, "scale": 1.0,
            "blend_in": 0.0, "prop": "none",
        },
        {
            "action": "09_S06_Fast_Run",
            "start": 12, "act_start": 1, "act_end": 17, "repeat": 8.0, "scale": 1.23,
            "blend_in": 6.0, "prop": "none",
        },
        {
            "action": "11_S06_Fall_To_Knees",
            "start": 150, "act_start": 40, "act_end": 78, "repeat": 1.0, "scale": 1.15,
            "blend_in": 6.0, "prop": "none",
        },
        {
            "action": "11_S06_Fall_To_Knees",
            "start": 192, "act_start": 74, "act_end": 80, "repeat": 25.0, "scale": 2.8,
            "blend_in": 6.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)

    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   (-0.54,   7.02, -0.02), 170.0),
        (12,  (-0.52,   6.95, -0.02),  90.0),
        (20,  (-0.42,   6.72, -0.02),   0.6),
        (150, (-0.24, -11.40, -0.02),   0.6),  # 130f * 0.1394m/f = 18.12m EXACT ZERO-SLIDE SPRINT!
        (178, (-0.24, -12.55, -0.02),  22.0),  # Hard fall onto wet steel rails!
        (210, (-0.24, -12.55, -0.02), 145.0),  # Looking back at Worm #1
        (406, (-0.24, -12.55, -0.02), 145.0),
        (422, (-0.24, -12.55, -0.02),  15.0),  # Snaps toward opposite wall smash!
        (600, (-0.24, -12.55, -0.02),  15.0),
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
    set_linear_loc_between(arm, 20, 150)

    lz_lamp = bpy.data.objects.get("Miner_Headlamp_Spot")
    if lz_lamp and lz_lamp.type == 'LIGHT':
        lz_lamp.data.energy = 360.0

    # =========================================================================
    # 4. FIRST-PERSON MINECAM-07 RIG
    # =========================================================================
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=280.0)

    cam_lamp.data.energy = 280.0
    cam_lamp.data.keyframe_insert(data_path="energy", frame=1)
    cam_lamp.data.energy = 360.0
    cam_lamp.data.keyframe_insert(data_path="energy", frame=20)
    cam_lamp.data.energy = 360.0
    cam_lamp.data.keyframe_insert(data_path="energy", frame=558)
    rng_fl = random.Random(666)
    for f in range(560, 601):
        if f in (560, 561, 567, 576, 585, 594):
            he = 26.0
        elif f in (562, 568, 577, 586, 595):
            he = 140.0
        else:
            he = rng_fl.uniform(210.0, 310.0)
        cam_lamp.data.energy = he
        cam_lamp.data.keyframe_insert(data_path="energy", frame=f)

    cam_kfs = [
        # Beat 1: Seamless S05 f=42 pickup -> 180° whip-turn -> Sprint together + over-shoulder look-back!
        (1,   ( 0.12,   5.78, 1.29), ( 0.04,  11.15, 2.30),   1.5),
        (10,  ( 0.12,   5.65, 1.32), ( 0.10,  10.80, 2.15),   1.0),
        (22,  ( 0.36,   4.85, 1.44), (-0.20,  -4.00, 1.25),  -4.5),
        (54,  ( 0.38,   0.25, 1.44), (-0.25, -10.50, 1.20),   1.5),
        (68,  ( 0.38,  -1.75, 1.44), ( 0.05,   5.50, 1.55),  -5.5),  # Look-back while sprinting!
        (94,  ( 0.36,  -5.40, 1.44), ( 0.00,   1.80, 1.50),  -4.0),
        (108, ( 0.36,  -7.45, 1.44), (-0.24, -14.50, 1.18),   3.5),
        # Beat 2: Lao Zhou falls -> Protagonist brakes & rushes back beside him!
        (148, ( 0.40, -12.60, 1.44), (-0.24, -17.50, 1.05),   1.5),
        (170, ( 0.42, -14.15, 1.42), (-0.24, -12.55, 0.72),  -5.0),
        (196, ( 0.48, -12.75, 1.36), (-0.22, -12.40, 0.65),  -2.0),
        (214, ( 0.50, -12.52, 1.40), ( 0.10,  -5.80, 1.42),   0.8),
        # Beat 3: Aim & throw lit red dynamite into EXPOSED MID-BODY `(0.30, -5.85, 1.50)`!
        (246, ( 0.50, -12.50, 1.40), ( 0.15,  -5.85, 1.48),  -1.5),
        (258, ( 0.48, -12.42, 1.42), ( 0.20,  -5.85, 1.52),   2.8),
        (276, ( 0.50, -12.55, 1.38), ( 0.10,  -6.20, 1.35),  -2.5),  # BOOM! Direct mid-body hit!
        (304, ( 0.50, -12.58, 1.36), (-0.35,  -9.20, 0.65),   0.4),  # Looking down at blown-off Front Half slammed forward on rails!
        # Beat 4: Relief -> Pan up past blown-off Front Half to watch Rear Stump SPROUT NEW HEAD & BURROW INTO LEFT WALL!
        (334, ( 0.48, -12.60, 1.34), ( 0.35,  -5.20, 1.35),  -0.6),  # Peering through thinning smoke at severed rear stump...
        (362, ( 0.50, -12.66, 1.40), ( 0.45,  -5.00, 1.55),   1.8),  # HORROR: NEW HEAD SPROUTING OUT OF SEVERED STUMP!!
        (386, ( 0.50, -12.68, 1.40), (-1.55,  -6.00, 1.50),  -2.2),  # Tracking LEFT as regenerated Rear Half BURROWS INTO LEFT WALL!!
        (404, ( 0.50, -12.70, 1.40), (-1.65,  -6.00, 1.48),  -1.5),  # Tail vanishes into wall -> CRASH BEHIND!!
        # Beat 5: WHIP 180° to `-Y` -> BURROWED WORM SMASHES OUT OF OPPOSITE RIGHT ROCK WALL (`Y=-20.5m`)!
        (416, ( 0.46, -12.70, 1.40), ( 0.85, -20.20, 1.48),  -4.5),  # Catching opposite-wall smash & flying beams!
        (444, ( 0.44, -12.72, 1.40), (-0.05, -19.00, 1.52),   1.6),
        (458, ( 0.44, -12.72, 1.40), (-0.05, -18.80, 1.55),   1.0),
        # Beat 6: Frantic DOUBLE-TAKE BOTH WAYS (`+Y` revived Front Half <-> `-Y` Wall-Breaker Worm #2) -> SWALLOW STRIKE!!
        (474, ( 0.46, -12.72, 1.40), ( 0.05,  -7.80, 1.52),  -3.5),  # WHIP `+Y`: Revived Front Half charging acid-green!
        (486, ( 0.46, -12.72, 1.40), ( 0.05,  -7.80, 1.52),  -2.0),
        (502, ( 0.44, -12.74, 1.40), ( 0.15, -18.00, 1.60),   3.5),  # WHIP `-Y`: Worm #2 ALSO charging acid-green!
        (514, ( 0.44, -12.74, 1.40), ( 0.15, -18.00, 1.60),   2.2),
        (526, ( 0.46, -12.74, 1.38), ( 0.08,  -9.20, 1.48),  -4.0),  # PANIC GLIMPSE `+Y`: Front Half lunging in!
        (540, ( 0.44, -12.76, 1.36), ( 0.34, -15.60, 1.44),   4.5),  # WHIP `-Y`: Worm #2 BARRELING STRAIGHT AT LENS!
        (553, ( 0.42, -12.78, 1.34), ( 0.36, -14.10, 1.38),   6.5),  # HUGE FANGED JAWS `0.9m` FROM FACE!!
        (559, ( 0.42, -12.80, 1.34), ( 0.38, -13.30, 1.34),  11.0),  # FULL-SCREEN SWALLOW IMPACT — JAWS ENGULFING LENS!!
        # Beat 7: IMPACT KNOCKS HELMETCAM SPINNING ONTO WET MUD FLOOR (`Z=0.14m, Roll=+14°`) + FLICKER + CORRUPTION SPREAD!
        (563, ( 0.38, -12.88, 1.02), ( 0.65, -15.40, 0.72),  48.0),
        (568, ( 0.34, -13.00, 0.42), ( 0.35, -16.00, 0.12),  36.0),
        (573, ( 0.32, -13.08, 0.11), ( 0.25, -16.20, 0.48),  22.0),  # Mud impact bounce!
        (579, ( 0.30, -13.10, 0.16), ( 0.22, -16.25, 0.44),  11.0),
        (586, ( 0.30, -13.10, 0.14), ( 0.22, -16.25, 0.45),  14.0),
        (600, ( 0.30, -13.10, 0.14), ( 0.22, -16.25, 0.45),  14.0),  # Exact S07 f=1 handoff frame!
    ]
    walk_windows = [
        (18,  156, 2.75, 0.048, 0.036, 2.2),
        (174, 206, 2.15, 0.032, 0.024, 1.4),
    ]
    shake_windows = [
        (1,   14,  0.030, 1.80, 16.0),
        (275, 304, 0.085, 5.20, 19.0),   # Mid-body dynamite blast shockwave!
        (371, 392, 0.035, 2.10, 15.0),   # Left-wall burrow rumble!
        (405, 434, 0.075, 4.40, 17.0),   # Opposite right-wall shattering impact!
        (518, 568, 0.072, 4.40, 18.5),   # Dual pincer roar & FULL-SCREEN SWALLOW IMPACT!
        (568, 582, 0.028, 2.20, 14.0),
    ]
    su.keyframe_cam_track(
        rig, cam_kfs, 1, 600,
        breath_amp=0.008, breath_freq=0.52,
        shake_windows=shake_windows, walk_windows=walk_windows, seed=606,
    )
    blend_cam_start_to_s05_exact(rig, blend_frames=8)

    # 5. Real Gloved Right Hand Throwing Dynamite + Smooth Fiery Mid-Body Blast + Billowing Smoke & Volumetric Dust!
    fp_hand = extract_fp_right_hand_throw(scene, arm, col_fx, rig)
    build_thrown_dynamite_arc(scene, col_fx, fp_hand, release_f=256, hit_f=276, target_pos=(0.30, -5.85, 1.50))
    su.build_blast_explosion(
        col_fx, name_prefix="FX_S06_MidBodyBlast",
        origin=(0.30, -5.85, 1.50),
        blast_frame=276, duration=28, debris_count=18, seed=606,
    )
    # Keep any flying blast debris / falling grit clear of the fallen yellow hard hat (`(-0.46, -15.05)`)!
    scene.frame_set(598)
    deps_c = bpy.context.evaluated_depsgraph_get()
    for o in list(col_fx.objects):
        if o.type == 'MESH' and (o.name.startswith("FX_S06_MidBodyBlast_") or o.name.startswith("FX_BlastCeilingGrit")):
            if "Fireball" in o.name:
                continue
            pos = o.evaluated_get(deps_c).matrix_world.translation
            if pos.y < -12.2:
                su.keyframe_vis(o, 540, False, recursive=False)
    scene.frame_set(1)
    fb_obj = bpy.data.objects.get("FX_S06_MidBodyBlast_Fireball")
    if fb_obj:
        sub = fb_obj.modifiers.new("SmoothSub", 'SUBSURF')
        sub.levels = 1
        sub.render_levels = 2
        if fb_obj.data.materials:
            nt_fb = fb_obj.data.materials[0].node_tree
            em_n = su.find_node(nt_fb, 'EMISSION')
            if em_n:
                em_n.inputs["Strength"].default_value = 14.0

    # Billowing explosion smoke & dust clouds (`f=276..374`) + ceiling pebble fallout + volumetric tunnel dust surge!
    spawn_explosion_smoke_clouds(
        col_fx, origin=(0.30, -5.85, 1.45),
        blast_frame=276, fade_end=374,
        name_prefix="FX_S06_DynBlastSmoke", puff_count=12,
        drift_vec=(-0.15, -2.8, 0.48), warm_tint=(0.56, 0.24, 0.07), cool_tint=(0.14, 0.12, 0.16),
        max_radius=1.70, seed=622,
    )
    su.spawn_falling_pebbles(
        col_fx, "FX_BlastCeilingGrit", quake_frame=278, frame_end=345,
        x_range=(-1.4, 1.4), y_range=(-11.5, -5.0), z_ceil=2.75,
        count=22, seed=625,
    )
    dust_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if dust_mat and dust_mat.node_tree:
        vol_n = su.find_node(dust_mat.node_tree, 'VOLUME_SCATTER')
        if vol_n:
            orig_d = vol_n.inputs["Density"].default_value
            for f, dv in [
                (1,   orig_d),
                (275, orig_d),
                (282, 0.044),   # Atmospheric blast dust haze (silky clean in EEVEE!)
                (315, 0.036),
                (365, 0.020),
                (405, 0.020),
                (412, 0.038),   # Opposite-wall rock-smash dust cloud!
                (455, 0.016),
                (600, 0.015),
            ]:
                vol_n.inputs["Density"].default_value = dv
                vol_n.inputs["Density"].keyframe_insert(data_path="default_value", frame=f)

    spawn_blast_shadow_scales(col_fx, blast_origin=(0.30, -5.85, 1.50), blast_frame=276, frame_end=600)

    # 6. Fallen Cracked Yellow Hard Hat with Working Headlamp (`FX_Fallen_HardHat`)
    hat_root, hat_lamp = su.build_fallen_cracked_hardhat(col_fx, name="FX_Fallen_HardHat", lamp_energy=230.0)
    su.keyframe_vis(hat_root, 1, False, recursive=True)
    su.keyframe_vis(hat_root, 550, True, recursive=True)
    hat_kfs = [
        (550, (-0.28, -12.65, 0.72), (  15,  -20,  160)),
        (558, (-0.36, -13.65, 0.55), ( 110,   45,  195)),
        (564, (-0.42, -14.48, 0.08), ( 205,  -30,  220)),
        (570, (-0.45, -14.88, 0.22), ( 270,   15,  240)),
        (575, (-0.46, -15.05, 0.06), (  14,  -18, -118)),
        (600, (-0.46, -15.05, 0.06), (  14,  -18, -118)),
    ]
    for f, loc, rdeg in hat_kfs:
        hat_root.location = loc
        hat_root.rotation_euler = tuple(math.radians(a) for a in rdeg)
        hat_root.keyframe_insert(data_path="location", frame=f)
        hat_root.keyframe_insert(data_path="rotation_euler", frame=f)

    # Flicker tunnel wall lamps on blasts, wall burrow/smash, and final damaged-signal beat!
    su.animate_mine_lamp_flicker(frame_start=274, frame_end=315, drop_prob=0.45, min_mult=0.25, max_mult=1.25, seed=601)
    su.animate_mine_lamp_flicker(frame_start=404, frame_end=442, drop_prob=0.50, min_mult=0.20, max_mult=1.20, seed=602)
    su.animate_mine_lamp_flicker(frame_start=556, frame_end=600, drop_prob=0.55, min_mult=0.12, max_mult=1.15, seed=603)

    build_damaged_cam_flicker_overlay(col_fx, cam_16, start_f=559, end_f=600)

    su.configure_shot_viewport(scene)
    scene.frame_set(300)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Console sanity check of EVERY critical split / burrow / swallow beat!
    for cf in (264, 300, 358, 384, 422, 553, 559, 598):
        scene.frame_set(cf)
        deps = bpy.context.evaluated_depsgraph_get()
        cp = rig.evaluated_get(deps).matrix_world.translation
        fh = front_segs[0].evaluated_get(deps).matrix_world.translation
        rh = rear_segs[0].evaluated_get(deps).matrix_world.translation
        w2 = w2_segs[0].evaluated_get(deps).matrix_world.translation
        print(
            f"  [S06 V4 CHECK] f={cf:3d} Cam=({cp.x:+.2f},{cp.y:+.2f},{cp.z:.2f}) | "
            f"FrontH=({fh.x:+.2f},{fh.y:+.2f},{fh.z:.2f}) | RearRegen=({rh.x:+.2f},{rh.y:+.2f}) | W2=({w2.x:+.2f},{w2.y:+.2f},{w2.z:.2f})"
        )

    # Quick verification of unobstructed fallen yellow hard hat + organic corruption wall!
    check_fs = [598]
    su.render_check_frames(scene, check_fs, prefix="s06_v6")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 06 (V6) Complete! ===")


if __name__ == "__main__":
    main()
