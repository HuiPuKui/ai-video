#!/usr/bin/env python3
"""
Shot 02 Builder (QA V5): S02 — 挥散爆破烟尘走近紫球 + 贴近抬头微震（0:05.5–0:10.5 / 150 frames @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

QA V5 Features & Fixes:
  1. Lingering post-blast grey-ochre smoke/dust clouds + floating illuminated dust specks hanging in the tunnel
     (`f=1..120`, gradually dissipating after S01's dynamite blast).
  2. First-person gloved right hand (`FP_DustWave_Arm`, matching Lao Zhou's exact tan leather glove & dark
     coverall sleeve materials) rises into foreground and waves side-to-side TWICE (`f=12..56`) to fan away
     the blast dust right through the headlamp beam as the cameraman walks forward!
  3. Natural slow stooped mine walk (`06_S02_Mine_Walk`, scale=1.25 + `+17°` subtle waist stoop, exact 1:1
     linear stride speed `0.03776 m/frame` -> ZERO foot-sliding!) + authentic walking footstep bob on camera.
  4. NO kneeling: Lao Zhou stands right beside the breach arch (`(+0.64, 6.20)`), main camera walks right up
     beside him and pitches DOWN close onto all 3 shattered purple Shadow Orbs (`f=82..96`).
  5. Sustained subtle subterranean tremor (`f=96..144`): cameraman stays RIGHT NEXT TO Lao Zhou (`~1.2m` away,
     NO backing far away!) and lifts gaze UP toward the trembling breach ceiling — Lao Zhou appears LARGE &
     CLOSE in the right third of frame actively sweeping his head & headlamp LEFT <-> RIGHT!
"""

import math
import os
import random
import sys
import bpy
from mathutils import Vector, Euler

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su

OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot02_shadow_orb_quake.blend")

# Exact evaluated S01 f=165 camera rig transform for seamless 0.000m / 0.000° S01 -> S02 one-take continuity!
S01_END_CAM_LOC = Vector((-1.8258, -0.1800, 1.2900))
S01_END_CAM_ROT = Euler((math.radians(87.541), math.radians(1.445), math.radians(-14.874)), 'XYZ')


def blend_cam_start_to_s01_exact(rig, blend_frames=12):
    """Guarantee 0.000m / 0.000° visual continuity on S01 f=165 -> S02 f=1."""
    scene = bpy.context.scene
    sampled = {}
    for f in range(1, blend_frames + 1):
        scene.frame_set(f)
        sampled[f] = (rig.location.copy(), rig.rotation_euler.copy())
    q_s01 = S01_END_CAM_ROT.to_quaternion()
    for f in range(1, blend_frames + 1):
        u = (f - 1) / float(blend_frames)
        s = u * u * (3.0 - 2.0 * u)
        loc_t, rot_t = sampled[f]
        rig.location = S01_END_CAM_LOC.lerp(loc_t, s)
        rig.rotation_euler = q_s01.slerp(rot_t.to_quaternion(), s).to_euler('XYZ')
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)


def add_cautious_stoop_overlay(arm, frame_start=18, frame_end=180):
    """Add subtle natural forward cautious waist stoop (+17° across Spine/Spine1/Spine2, -10° Neck) via top ADD NLA track."""
    act_name = "S02_CautiousStoop_Add"
    if act_name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[act_name])
    act = bpy.data.actions.new(act_name)
    act.use_fake_user = True
    orig_use_nla = arm.animation_data.use_nla
    orig_act = arm.animation_data.action
    arm.animation_data.use_nla = False
    arm.animation_data.action = act

    bone_pitches = {
        "mixamorig:Spine":  math.radians(6.0),
        "mixamorig:Spine1": math.radians(6.0),
        "mixamorig:Spine2": math.radians(5.0),
        "mixamorig:Neck":   math.radians(-10.0),
    }
    for bname, ang in bone_pitches.items():
        pb = arm.pose.bones.get(bname)
        if not pb:
            continue
        pb.rotation_mode = 'QUATERNION'
        q = Euler((ang, 0.0, 0.0), 'XYZ').to_quaternion()
        pb.rotation_quaternion = q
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
    st.extrapolation = 'HOLD_FORWARD'
    st.use_auto_blend = False
    st.blend_in = 12.0
    st.blend_out = 0.0
    for bname in bone_pitches:
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)


def set_linear_loc_between(obj, f_start, f_end):
    """Set LINEAR interpolation on location keyframes inside [f_start, f_end] so walk speed matches foot stride 1:1!"""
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


def spawn_post_blast_dust(col_fx, frame_start=1, frame_end=180, seed=602):
    """
    HEAVY post-detonation dynamite blast smoke & dust haze (`f=1..114`), seamlessly matching S01 f=165 (`0.20` density!),
    gradually clearing as you wave your hand and walk up to the glowing shattered Shadow Orbs (`f=114..180`),
    engineered for blazing-fast EEVEE rendering (`use_transparency_overlap=False`, `use_backface_culling=True`, `visible_shadow=False`).
    """
    rng = random.Random(seed)

    # 1. HEAVY Volumetric Blast Smoke in native `Mine_DustHaze_Mat`:
    #    Matches S01 f=165 (`0.20`) -> thick swirling blast smoke while stepping out & waving hand (`0.18 -> 0.085`)
    #    -> clears cleanly to `0.022` for the Shadow Orb close-up & `0.019` for S03 handoff!
    vol_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if vol_mat and vol_mat.node_tree:
        vs = su.find_node(vol_mat.node_tree, 'VOLUME_SCATTER')
        if vs:
            for f, dens, col_rgb in [
                (1,   0.200, (0.68, 0.63, 0.58, 1.0)),  # EXACT match to S01 f=165 thick dynamite blast smoke!
                (38,  0.175, (0.66, 0.61, 0.57, 1.0)),  # Heavy smoke shaft as left hand fans air in headlamp beam!
                (76,  0.088, (0.60, 0.57, 0.59, 1.0)),  # Thinning smoke as breached purple glow cuts through!
                (112, 0.022, (0.52, 0.50, 0.58, 1.0)),  # Crisp clear air for Shadow Orb close-up & tremor!
                (180, 0.019, (0.52, 0.50, 0.58, 1.0)),  # Exact S03 f=1 density match!
            ]:
                vs.inputs["Density"].default_value = dens
                vs.inputs["Density"].keyframe_insert(data_path="default_value", frame=f)
                vs.inputs["Color"].default_value = col_rgb
                vs.inputs["Color"].keyframe_insert(data_path="default_value", frame=f)

    # 2. Rolling Billowing Post-Blast Smoke Clouds (fast emission+transparent feathered noise, ZERO overlap bottleneck!)
    mat_wisp = bpy.data.materials.new("FX_BlastWisp_Mat")
    if hasattr(mat_wisp, "surface_render_method"):
        mat_wisp.surface_render_method = 'BLENDED'
    elif hasattr(mat_wisp, "blend_method"):
        mat_wisp.blend_method = 'BLEND'
    mat_wisp.use_backface_culling = True
    if hasattr(mat_wisp, "use_transparency_overlap"):
        mat_wisp.use_transparency_overlap = False
    nt = mat_wisp.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.34, 0.31, 0.30, 1.0)
    em.inputs["Strength"].default_value = 0.42
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 2.4
    ns.inputs["Detail"].default_value = 5.0
    ns.inputs["Distortion"].default_value = 1.2
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.48
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    inv.use_clamp = True
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 2.8
    pw.use_clamp = True
    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = 'MULTIPLY'
    fade_val = nt.nodes.new("ShaderNodeValue")
    fade_val.name = "WispFade"
    fade_val.outputs[0].default_value = 0.52
    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = 'MULTIPLY'
    mul2.use_clamp = True

    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], pw.inputs[0])
    nt.links.new(pw.outputs["Value"], mul1.inputs[0])
    nt.links.new(ns.outputs["Fac"], mul1.inputs[1])
    nt.links.new(mul1.outputs["Value"], mul2.inputs[0])
    nt.links.new(fade_val.outputs[0], mul2.inputs[1])
    nt.links.new(mul2.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    for f, val in [(1, 0.56), (44, 0.44), (82, 0.16), (112, 0.0)]:
        fade_val.outputs[0].default_value = val
        fade_val.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # 12 thick churning smoke puffs filling the tunnel right after detonation (hide cleanly at f=114!)
    wisp_specs = [
        (-0.85, 1.45, 1.40, 1.05), ( 0.35, 1.85, 1.65, 1.15),
        (-0.40, 2.55, 1.35, 1.10), ( 0.55, 2.95, 1.75, 1.20),
        (-0.65, 3.65, 1.55, 1.18), ( 0.25, 3.95, 1.25, 1.08),
        (-0.25, 4.65, 1.65, 1.22), ( 0.60, 4.95, 1.45, 1.12),
        (-0.55, 5.45, 1.35, 1.15), ( 0.15, 5.75, 1.75, 1.25),
        (-0.20, 6.35, 1.50, 1.18), ( 0.35, 6.75, 1.35, 1.10),
    ]
    for idx, (cx, cy, cz, rad) in enumerate(wisp_specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=(cx, cy, cz))
        cl = bpy.context.active_object
        cl.name = f"FX_BlastWisp_{idx:02d}"
        for p in cl.data.polygons:
            p.use_smooth = True
        cl.data.materials.append(mat_wisp)
        if hasattr(cl, "visible_shadow"):
            cl.visible_shadow = False
        su.link_exclusive(cl, col_fx)
        su.keyframe_vis(cl, 1, True, recursive=False)
        su.keyframe_vis(cl, 114, False, recursive=False)
        dx = rng.uniform(-0.45, 0.45)
        dy = rng.uniform(-0.85, -0.25)
        dz = rng.uniform(0.18, 0.42)
        for f in (1, 56, 112):
            u = (f - 1) / 111.0
            cl.location = (cx + dx * u, cy + dy * u, cz + dz * u)
            cl.scale = (1.15 + 0.42 * u, 1.05 + 0.30 * u, 0.80 + 0.25 * u)
            cl.rotation_euler = (u * 0.45, u * 0.35, idx * 0.7 + u * 0.6)
            cl.keyframe_insert(data_path="location", frame=f)
            cl.keyframe_insert(data_path="scale", frame=f)
            cl.keyframe_insert(data_path="rotation_euler", frame=f)

    # 3. 36 ultra-fine drifting dust motes catching the headlamp beam (`f=1..116`)
    mat_speck = su.make_emissive_mat(
        "FX_BlastDustSpeck_Mat",
        (0.68, 0.64, 0.58, 1.0),
        (0.55, 0.51, 0.46, 1.0),
        em_strength=0.72,
        roughness=0.9,
    )
    for i in range(36):
        sx = rng.uniform(-1.15, 1.05)
        sy = rng.uniform(1.4, 7.0)
        sz = rng.uniform(0.75, 2.35)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.0024, 0.0042), location=(sx, sy, sz))
        sp = bpy.context.active_object
        sp.name = f"FX_DustSpeck_{i:02d}"
        sp.data.materials.append(mat_speck)
        if hasattr(sp, "visible_shadow"):
            sp.visible_shadow = False
        su.link_exclusive(sp, col_fx)
        su.keyframe_vis(sp, 1, True, recursive=False)
        su.keyframe_vis(sp, 116, False, recursive=False)
        vx = rng.uniform(-0.22, 0.22)
        vy = rng.uniform(-0.30, 0.05)
        vz = rng.uniform(-0.14, 0.05)
        for f in (1, 58, 115):
            dt = (f - 1) / 30.0
            sp.location = (
                sx + vx * dt + math.sin(dt * 1.9 + i) * 0.04,
                sy + vy * dt,
                max(0.25, sz + vz * dt),
            )
            sp.keyframe_insert(data_path="location", frame=f)


def make_fp_matte_materials(body):
    """
    Create close-range headlamp-safe copies of Lao Zhou's glove & sleeve materials so first-person hands
    at 0.45m from the 245W headlamp stay authentic dark tan leather & charcoal workwear (ZERO chalk-white blowout!).
    """
    mats_out = []
    for m in body.data.materials:
        if m is None:
            mats_out.append(None)
            continue
        mc = m.copy()
        mc.name = f"FP_S02_{m.name}"
        if mc.node_tree:
            bsdf = su.find_node(mc.node_tree, 'BSDF_PRINCIPLED')
            if bsdf:
                # Attenuate close-range albedo via HSV node or direct color scaling so headlamp never clips white!
                if bsdf.inputs["Base Color"].is_linked:
                    lk = bsdf.inputs["Base Color"].links[0]
                    src_s = lk.from_socket
                    mc.node_tree.links.remove(lk)
                    hsv = mc.node_tree.nodes.new("ShaderNodeHueSaturation")
                    hsv.inputs["Value"].default_value = 0.30
                    hsv.inputs["Saturation"].default_value = 1.15
                    mc.node_tree.links.new(src_s, hsv.inputs["Color"])
                    mc.node_tree.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
                else:
                    c = bsdf.inputs["Base Color"].default_value
                    bsdf.inputs["Base Color"].default_value = (c[0] * 0.30, c[1] * 0.30, c[2] * 0.30, c[3])
                if not bsdf.inputs["Roughness"].is_linked:
                    bsdf.inputs["Roughness"].default_value = max(0.84, bsdf.inputs["Roughness"].default_value)
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.14
        mats_out.append(mc)
    return mats_out


def build_fp_dust_wave_hand(scene, arm, col_fx, cam_rig):
    """
    Extract Lao Zhou's REAL high-poly anatomically sculpted **LEFT** forearm sleeve + tan leather gloved hand
    directly from `LaoZhou_Body` (first-person POV on the left side of screen -> **THUMB ON THE INSIDE (+X)**,
    **PINKY ON THE OUTSIDE (-X)**, **PALM FACING FORWARD (-Z)**!), extrude a continuous 0.85m dark coverall
    sleeve seamlessly off the bottom-left frame edge (ZERO floating / ZERO 穿帮!), and animate a crisp natural
    two-pass smoke-fanning wave (`f=26..82`) through the heavy post-blast smoke!
    """
    import bmesh
    from mathutils import Matrix

    body = bpy.data.objects.get("LaoZhou_Body")
    if not body:
        return None

    # Evaluate LaoZhou_Body at f=140 (during Bonus_S02_Look_Around when his left hand is naturally open & relaxed!)
    scene.frame_set(140)
    deps = bpy.context.evaluated_depsgraph_get()
    ae = arm.evaluated_get(deps)
    be = body.evaluated_get(deps)

    # Build orthonormal wrist frame for LEFT HAND:
    #   +Y = wrist -> fingertips (UP)
    #   +X = pinky -> index/THUMB (RIGHT = INNER SIDE toward center of first-person screen!!)
    #   +Z = back of hand facing viewer (+X cross +Y = +Z for left hand!)
    #   -Z = palm facing forward into the smoke!
    mw_a = ae.matrix_world
    p_wr  = mw_a @ ae.pose.bones["mixamorig:LeftHand"].head
    p_mid = mw_a @ ae.pose.bones["mixamorig:LeftHandMiddle1"].head
    p_idx = mw_a @ ae.pose.bones["mixamorig:LeftHandIndex1"].head
    p_pnk = mw_a @ ae.pose.bones["mixamorig:LeftHandPinky1"].head
    p_thm = mw_a @ ae.pose.bones["mixamorig:LeftHandThumb3"].tail
    p_m3  = mw_a @ ae.pose.bones["mixamorig:LeftHandMiddle3"].tail

    y_ax = (p_mid - p_wr).normalized()
    x_raw = (p_idx - p_pnk).normalized()      # Pinky (-X) -> Index/Thumb (+X = INNER RIGHT!)
    z_ax = x_raw.cross(y_ax).normalized()
    # Verify palm curls toward -Z (if MiddleTip curls toward +Z, flip z_ax & x_ax? No: keep thumb at +X!)
    if (p_m3 - p_mid).dot(z_ax) > 0.0:
        z_ax = -z_ax
    x_ax = y_ax.cross(z_ax).normalized()
    # Verify ThumbTip is strictly at +X (INNER / RIGHT side of left hand!)
    if (p_thm - p_wr).dot(x_ax) < 0.0:
        x_ax = -x_ax
        z_ax = x_ax.cross(y_ax).normalized()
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

    # Trim bent forearm slightly past wrist cuff so the 90°-rotated edge-on hand has a clean straight sleeve
    trim_faces = [
        f for f in bm.faces
        if (sum(v.co.y for v in f.verts) / len(f.verts)) < -0.075
    ]
    if trim_faces:
        bmesh.ops.delete(bm, geom=trim_faces, context='FACES')
    stray2 = [v for v in bm.verts if not v.link_faces]
    if stray2:
        bmesh.ops.delete(bm, geom=stray2, context='VERTS')

    # Extrude cut sleeve cuff seamlessly 0.95m toward viewer's left shoulder.
    # Because the hand is rotated ~-88° around Y (edge-on knife-hand fanning smoke: thumb toward face, palm facing RIGHT),
    # local (+0.44, -0.82, +0.34) rotates via R_y(-88°) directly to cam-space (-0.32, -0.82, +0.45) = down-left-back offscreen!
    bm.edges.ensure_lookup_table()
    cuff_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 1 and ((e.verts[0].co.y + e.verts[1].co.y) * 0.5 < -0.04)
    ]
    sleeve_end_local = Vector((0.40, -0.90, 0.30))
    if cuff_edges:
        sleeve_dir = Vector((0.44, -0.82, 0.34)).normalized()
        cur_edges = cuff_edges
        for step_len, widen in [(0.12, 1.05), (0.20, 1.06), (0.24, 1.05), (0.26, 1.04), (0.26, 1.03)]:
            res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
            new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
            new_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
            new_edges = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge) and len(g.link_faces) == 1]
            if new_verts:
                ctr = sum((v.co for v in new_verts), Vector()) / float(len(new_verts))
                for v in new_verts:
                    v.co = ctr + (v.co - ctr) * widen + sleeve_dir * step_len
                sleeve_end_local = ctr + sleeve_dir * step_len
            for f in new_faces:
                f.material_index = 1  # Miner_CoverallUpper_Mat (dark miner sleeve)
                f.smooth = True
            cur_edges = new_edges

    bm.normal_update()
    hand_me = bpy.data.meshes.new("FP_Real_DustWave_Hand_Mesh")
    bm.to_mesh(hand_me)
    bm.free()
    be.to_mesh_clear()

    for mat in make_fp_matte_materials(body):
        if mat:
            hand_me.materials.append(mat)
    for p in hand_me.polygons:
        p.use_smooth = True

    hand_obj = bpy.data.objects.new("FP_Real_DustWave_Hand", hand_me)
    col_fx.objects.link(hand_obj)
    hand_obj.parent = cam_rig

    # Animate natural two-pass LEFT-hand smoke wave (`f=26..82`) rotated ~90° EDGE-ON (NOT flat!):
    #   - rot_y ≈ -78°..-102° turns THUMB (+X) toward camera (+Z) and PALM (-Z) facing RIGHT (+X)
    #     so the palm actually fans/scoops the blast smoke sideways across the viewer's face!
    su.keyframe_vis(hand_obj, 1, False, recursive=False)
    su.keyframe_vis(hand_obj, 26, True, recursive=False)
    su.keyframe_vis(hand_obj, 83, False, recursive=False)

    wave_kfs = [
        (26, (-0.30, -0.34, -0.46), ( 14,  -82,  14)),   # Rising edge-on from bottom-left
        (35, (-0.21, -0.13, -0.47), (  6,  -78,  16)),   # Raised edge-on (thumb facing viewer, palm facing RIGHT!)
        (45, (-0.05, -0.10, -0.46), (  8, -102, -20)),   # Wave #1 RIGHT — palm scooping thick blast smoke sideways!
        (55, (-0.23, -0.12, -0.47), (  6,  -74,  22)),   # Crisp backswing LEFT slicing edge-on through smoke!
        (65, (-0.06, -0.11, -0.46), (  8,  -98, -16)),   # Wave #2 RIGHT clearing remaining smoke!
        (74, (-0.22, -0.19, -0.46), ( 12,  -82,  12)),   # Relaxing hand down-left
        (82, (-0.32, -0.36, -0.45), ( 18,  -84,  16)),   # Smoothly dropping back off bottom-left edge
    ]
    for f, loc, rdeg in wave_kfs:
        hand_obj.location = loc
        hand_obj.rotation_euler = tuple(math.radians(a) for a in rdeg)
        hand_obj.keyframe_insert(data_path="location", frame=f)
        hand_obj.keyframe_insert(data_path="rotation_euler", frame=f)

    # Verify 90° edge-on orientation (Thumb closer to camera than Pinky!) + sleeve offscreen bottom-left!
    for cf in (35, 45, 55):
        scene.frame_set(cf)
        t_loc = hand_obj.matrix_local @ (basis_inv @ (p_thm - p_wr))
        p_loc = hand_obj.matrix_local @ (basis_inv @ (p_pnk - p_wr))
        s_loc = hand_obj.matrix_local @ sleeve_end_local
        print(f"  [FP LEFT HAND 90° CHECK f={cf}] ThumbZ={t_loc.z:+.3f} > PinkyZ={p_loc.z:+.3f} (edge_on={t_loc.z > p_loc.z}) sleeve=({s_loc.x:+.2f},{s_loc.y:+.2f},{s_loc.z:+.2f})")
    return hand_obj


def main():
    print("=== Building Shot 02 (QA V7): S02 一镜衔接S01 + 重烟挥散(左手大拇指在内) + 紫球微震 (Frames 1..180 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=True, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")

    scene.frame_start = 1
    scene.frame_end = 180

    # 1. Continuity Prop from S01: dropped pickaxe resting cleanly on wet mud at (+0.48, 4.92, 0.055)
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
        dropped.hide_viewport = False
        dropped.hide_render = False

    # 2. All 3 Shattered Shadow Orb Shells seated cleanly ABOVE Z=0 (ZERO circular mud cutout inside crystal bowls!)
    #    plus dark crystalline inner shards nestled inside the freshly shattered centerpiece orb!
    m_gl = bpy.data.materials.get("industrial_wall_lamp_glass")
    if m_gl and hasattr(m_gl, "use_raytrace_refraction"):
        m_gl.use_raytrace_refraction = False

    fresh_orb = bpy.data.objects.get("ShadowOrb_03_FreshShattered")
    old_l = bpy.data.objects.get("ShadowOrb_01_OldShell_L")
    old_r = bpy.data.objects.get("ShadowOrb_02_OldShell_R")
    if fresh_orb:
        fresh_orb.location = (0.0, 7.25, 0.376)  # r=0.38 -> bottom kisses floor Z=-0.004m (ZERO floor poke-through!)
    if old_l:
        old_l.location = (-0.64, 8.15, 0.268)    # r=0.27 -> flush on mud floor (ZERO floor poke-through!)
    if old_r:
        old_r.location = (0.68, 8.28, 0.268)

    # Refine fresh orb crystal emission slightly richer deep amethyst-violet (prevents blown-out pale center)
    m_orb = bpy.data.materials.get("ShadowOrb_Crystal_Mat_4.2")
    if m_orb and m_orb.node_tree:
        for n in m_orb.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY' and abs(n.inputs[1].default_value - 4.2) < 0.2:
                n.inputs[1].default_value = 2.65
                break

    # Sharp jagged fractured obsidian-amethyst crystal splinters resting inside the freshly shattered orb bowl!
    mat_core = su.make_emissive_mat(
        "ShadowOrb_InnerResidue_Mat",
        (0.022, 0.004, 0.062, 1.0), (0.36, 0.08, 0.88, 1.0), em_strength=0.65, roughness=0.16,
    )
    rng_sh = random.Random(2029)
    for si, (ox, oy, oz, sx, sy, sz) in enumerate([
        ( 0.00, 7.25, 0.048, 0.14, 0.11, 0.032),
        (-0.12, 7.18, 0.062, 0.095, 0.038, 0.022),
        ( 0.13, 7.21, 0.058, 0.088, 0.035, 0.020),
        ( 0.04, 7.36, 0.060, 0.040, 0.092, 0.022),
        (-0.08, 7.34, 0.054, 0.036, 0.078, 0.018),
        ( 0.02, 7.15, 0.056, 0.072, 0.032, 0.018),
    ]):
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=1.0, radius2=0.15, depth=1.6, location=(ox, oy, oz))
        sh = bpy.context.active_object
        sh.name = f"ShadowOrb_InnerShard_{si:02d}"
        sh.scale = (sx, sy, sz)
        sh.rotation_euler = (rng_sh.uniform(0.9, 1.5), rng_sh.uniform(-0.5, 0.5), rng_sh.uniform(0, 6.28))
        bpy.ops.object.transform_apply(scale=True)
        sh.data.materials.append(mat_core)
        su.link_exclusive(sh, col_fx)

    # Suppress huge fake white spherical specular ball inside the glossy crystal bowls while keeping full purple glow!
    orb_light_main = bpy.data.objects.get("ShadowOrb_PurpleGlow")
    if orb_light_main and orb_light_main.type == 'LIGHT':
        if hasattr(orb_light_main.data, "specular_factor"):
            orb_light_main.data.specular_factor = 0.06
        orb_light_main.data.shadow_soft_size = 0.12

    for tag, pos in [("OldOrbGlow_L", (-0.64, 8.15, 0.48)), ("OldOrbGlow_R", (0.68, 8.28, 0.48))]:
        ld = bpy.data.lights.new(tag, type='POINT')
        ld.color = (0.58, 0.20, 1.0)
        ld.energy = 26.0
        ld.shadow_soft_size = 0.10
        if hasattr(ld, "specular_factor"):
            ld.specular_factor = 0.05
        ld.use_shadow = False
        lo = bpy.data.objects.new(tag, ld)
        col_fx.objects.link(lo)
        lo.location = pos

    # 3. Lao Zhou NLA Sequence (EXACT S01 f=165 alcove continuation -> step out through blast smoke -> breach arch!)
    #    - f=  1.. 14: Exact S01 f=165 rising out of alcove crouch (`04_S01_Duck_Blast_Cover` tail 35..44)
    #    - f=  6..106: Brisk cautious walk stepping out of Left Alcove into tunnel & up to breach (`06_S02_Mine_Walk`)
    #    - f=100..136: Calm standing beside the glowing breach (`Bonus_S02_Look_Around` calm slice 92..135)
    #    - f=128..180: Actively looking LEFT <-> RIGHT around the trembling mine while standing RIGHT BESIDE US!
    strips = [
        {
            "action": "04_S01_Duck_Blast_Cover",
            "start": 1, "act_start": 35, "act_end": 44, "repeat": 1.0, "scale": 1.0,
            "blend_in": 0.0, "prop": "none",
        },
        {
            "action": "06_S02_Mine_Walk",
            "start": 6, "act_start": 1, "act_end": 36, "repeat": 4.2, "scale": 0.72,
            "blend_in": 10.0, "prop": "none",
        },
        {
            "action": "Bonus_S02_Look_Around",
            "start": 100, "act_start": 92, "act_end": 135, "repeat": 1.0, "scale": 1.0,
            "blend_in": 8.0, "prop": "none",
        },
        {
            "action": "Bonus_S02_Look_Around",
            "start": 128, "act_start": 1, "act_end": 100, "repeat": 1.0, "scale": 0.54,
            "blend_in": 7.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)
    add_cautious_stoop_overlay(arm, frame_start=18, frame_end=180)

    # EXACT S01 f=165 -> S03 f=1 CONTINUOUS PATH (stepping out of Left Alcove -> right aisle -> breach arch!):
    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   (-1.96, 0.66, -0.02), 220.0),   # EXACT S01 f=165 alcove doorway position & yaw!
        (14,  (-1.68, 0.80, -0.02), 135.0),   # Standing up & turning out of Left Blast Alcove into smoky tunnel
        (30,  (-0.75, 1.38, -0.02), 146.0),   # Stepping through open alcove doorway into thick blast smoke
        (48,  ( 0.20, 2.42, -0.02), 162.0),   # Crossing onto right side of minecart rails
        (66,  ( 0.70, 3.68, -0.02), 178.0),   # Walking straight +Y along right side of rails (clear of bumper!)
        (102, ( 0.68, 6.02, -0.02), 188.0),   # Arriving right beside the jagged purple breach arch
        (110, ( 0.66, 6.20, -0.02), 204.0),   # Standing shoulder-to-shoulder beside camera looking at purple crystal!
        (180, ( 0.66, 6.20, -0.02), 198.0),   # Exact S03 f=1 match! Large & close in right frame during tremor!
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
    set_linear_loc_between(arm, 14, 102)

    # 4. HEAVY Lingering Post-Blast Smoke + Floating Headlamp Dust Motes!
    spawn_post_blast_dust(col_fx, frame_start=1, frame_end=180, seed=602)

    # 5. Shattered Shadow Orb Silky Feathered Purple Vapor + Spore Motes + Pulsing Glow
    su.spawn_rising_smoke_plume(
        col_fx, "FX_ShadowOrbSmoke",
        origin=(0.0, 7.25, 0.56), frame_start=1, frame_end=180,
        puff_count=6, color=(0.48, 0.12, 0.90), rise_height=1.65,
        base_radius=0.18, em_strength=0.72, seed=402,
    )
    orb_light = bpy.data.objects.get("ShadowOrb_PurpleGlow")
    if orb_light and orb_light.type == 'LIGHT':
        base_e = max(65.0, orb_light.data.energy)
        for f in range(1, 181, 5):
            e_val = base_e * (0.85 + 0.25 * math.sin(f * 0.20)) if f < 126 else base_e * (1.12 + 0.35 * math.sin(f * 0.42))
            orb_light.data.energy = e_val
            orb_light.data.keyframe_insert(data_path="energy", frame=f)

    # 6. Subtle Short Sustained Tremor FX (f=126..174, ~1.6s)
    su.spawn_falling_pebbles(
        col_fx, "FX_QuakeRock", quake_frame=126, frame_end=176,
        x_range=(-1.10, 1.10), y_range=(5.4, 7.8), z_ceil=2.68,
        count=12, seed=502,
    )
    su.animate_mine_lamp_flicker(
        frame_start=126, frame_end=174, drop_prob=0.24, min_mult=0.55, max_mult=1.08, seed=29,
    )

    # 7. First-Person MINECAM-07 Rig (EXACT S01 f=165 handoff -> clean smoke push-in -> Shadow Orbs -> Tremor -> S03!)
    #    (Tier 2 Fix: Removed uncanny puffy close-up waving glove so S02 stays 100% immersive found footage!)
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=240.0)

    cam_kfs = [
        (1,   (-1.82, -0.18, 1.30), ( 0.02, 6.80, 0.98), -1.0),   # EXACT S01 f=165 peeking out of Left Alcove into heavy smoke!
        (24,  (-1.35,  0.42, 1.40), (-0.15, 5.20, 1.08), -0.5),   # Stepping cleanly out of Left Alcove ~1.1m behind Lao Zhou!
        (50,  (-0.52,  1.58, 1.46), ( 0.16, 5.80, 0.96),  0.2),   # Walking through thick blast smoke waving LEFT hand (thumb inside!)
        (78,  (-0.24,  3.45, 1.48), ( 0.20, 6.85, 0.78),  0.1),   # Smoke clearing as purple breach glow illuminates tunnel!
        (104, (-0.22,  5.45, 1.44), ( 0.10, 7.25, 0.50), -0.3),   # Stepping right up beside Lao Zhou at breach edge
        (114, (-0.24,  5.78, 1.38), ( 0.02, 7.30, 0.30), -0.4),   # Close-up pitching DOWN at glowing smoking purple crystal & 3 orbs!
        (126, (-0.24,  5.78, 1.38), ( 0.02, 7.30, 0.32), -0.3),   # Holding low gaze on crystal right as tremor starts underfoot
        (140, (-0.30,  5.42, 1.44), ( 0.44, 6.85, 1.56),  0.5),   # STAY CLOSE (~1.2m)! Tilt head UP -> Lao Zhou BIG & CLOSE looking LEFT!
        (158, (-0.32,  5.38, 1.44), ( 0.46, 6.85, 1.66), -0.4),   # Scanning trembling arch ceiling as close-up Lao Zhou whips head RIGHT!
        (180, (-0.30,  5.40, 1.44), ( 0.24, 7.45, 1.24), -0.2),   # Exact S03 f=1 handoff framing!
    ]
    walk_windows = [
        (10, 112, 1.65, 0.036, 0.024, 1.05), # Clear, natural human walking footsteps out of alcove & down tunnel
    ]
    shake_windows = [
        (126, 174, 0.011, 0.65, 15.5),       # Subtle, sustained 1.6s subterranean ground rumble
    ]
    su.keyframe_cam_track(
        rig, cam_kfs, 1, 180,
        breath_amp=0.009, breath_freq=0.36,
        shake_windows=shake_windows, walk_windows=walk_windows, seed=202,
    )
    blend_cam_start_to_s01_exact(rig, blend_frames=12)

    su.configure_shot_viewport(scene)
    scene.frame_set(45)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    for cf in (1, 45, 118, 140, 158, 180):
        scene.frame_set(cf)
        deps = bpy.context.evaluated_depsgraph_get()
        ae = arm.evaluated_get(deps)
        re = rig.evaluated_get(deps)
        hb = ae.pose.bones.get("mixamorig:Head")
        hm = ae.matrix_world @ hb.matrix
        fwd = (hm.to_3x3() @ Vector((0, 0, 1))).normalized()
        dist = (hm.translation - re.matrix_world.translation).length
        print(f"  [S02 V7 CHECK] f={cf:3d} cam_to_LaoZhou_head={dist:.2f}m head_fwd=({fwd.x:+.2f},{fwd.y:+.2f})")

    check_fs = [1, 45, 55, 118, 158]
    su.render_check_frames(scene, check_fs, prefix="s02_v7")
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 02 (QA V7) Complete! ===")


if __name__ == "__main__":
    main()
