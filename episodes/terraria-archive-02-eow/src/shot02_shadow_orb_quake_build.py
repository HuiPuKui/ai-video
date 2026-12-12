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


def add_cautious_stoop_overlay(arm, frame_start=1, frame_end=150):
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
    st.extrapolation = 'HOLD'
    st.use_auto_blend = False
    st.blend_in = 0.0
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


def spawn_post_blast_dust(col_fx, frame_start=1, frame_end=150, seed=602):
    """
    Physically accurate volumetric post-blast smoke haze using the scene's native `Mine_DustHaze_Volume`
    (ZERO white sphere blobs, ZERO alpha-blended PBR overdraw -> renders 30x faster!)
    plus ultra-fine drifting airborne dust specks catching the headlamp beams as smoke clears (`f=1..95`).
    """
    rng = random.Random(seed)

    # 1. Animate native `Mine_DustHaze_Mat` Volume Scatter density:
    #    Thick smoky post-blast haze at f=1 (0.068) -> fans clear by f=65 (0.026) -> crisp mine fog by f=95 (0.018)!
    vol_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if vol_mat and vol_mat.node_tree:
        vs = su.find_node(vol_mat.node_tree, 'VOLUME_SCATTER')
        if vs:
            for f, dens, col_rgb in [
                (1,   0.068, (0.68, 0.64, 0.60, 1.0)),  # Thick warm-grey blast smoke haze right after S01 explosion
                (28,  0.056, (0.65, 0.61, 0.58, 1.0)),  # Waving hand through smoky headlamp shaft
                (58,  0.032, (0.58, 0.56, 0.60, 1.0)),  # Clearing as you approach the glowing purple breach
                (92,  0.019, (0.52, 0.50, 0.58, 1.0)),  # Clean crisp tunnel haze for crystal close-up & tremor
                (150, 0.019, (0.52, 0.50, 0.58, 1.0)),
            ]:
                vs.inputs["Density"].default_value = dens
                vs.inputs["Density"].keyframe_insert(data_path="default_value", frame=f)
                vs.inputs["Color"].default_value = col_rgb
                vs.inputs["Color"].keyframe_insert(data_path="default_value", frame=f)

    # 2. Subtle ultra-fast EMISSIVE+TRANSPARENT smoky ribbons near the breach opening (NO Principled BSDF!)
    mat_wisp = bpy.data.materials.new("FX_BlastWisp_Mat")
    if hasattr(mat_wisp, "blend_method"):
        mat_wisp.blend_method = 'BLEND'
    nt = mat_wisp.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.42, 0.39, 0.38, 1.0)
    em.inputs["Strength"].default_value = 0.45
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 2.5
    ns.inputs["Detail"].default_value = 4.0
    ns.inputs["Distortion"].default_value = 1.0
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.50
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    inv.use_clamp = True
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 3.5
    pw.use_clamp = True
    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = 'MULTIPLY'
    fade_val = nt.nodes.new("ShaderNodeValue")
    fade_val.name = "WispFade"
    fade_val.outputs[0].default_value = 0.14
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

    for f, val in [(1, 0.16), (34, 0.12), (62, 0.05), (90, 0.0)]:
        fade_val.outputs[0].default_value = val
        fade_val.outputs[0].keyframe_insert(data_path="default_value", frame=f)

    # Just 4 wispy drifting smoke ribbons (hide cleanly after f=90 so zero overdraw in second half!)
    for idx, (cx, cy, cz, rad) in enumerate([
        (-0.35, 3.85, 1.55, 0.78),
        ( 0.25, 4.75, 1.45, 0.85),
        (-0.20, 5.55, 1.65, 0.82),
        ( 0.15, 6.35, 1.35, 0.88),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=(cx, cy, cz))
        cl = bpy.context.active_object
        cl.name = f"FX_BlastWisp_{idx:02d}"
        for p in cl.data.polygons:
            p.use_smooth = True
        cl.data.materials.append(mat_wisp)
        su.link_exclusive(cl, col_fx)
        su.keyframe_vis(cl, 1, True, recursive=False)
        su.keyframe_vis(cl, 92, False, recursive=False)
        dx = rng.uniform(-0.35, 0.35)
        dy = rng.uniform(-0.55, -0.15)
        dz = rng.uniform(0.15, 0.35)
        for f in (1, 45, 90):
            u = (f - 1) / 89.0
            cl.location = (cx + dx * u, cy + dy * u, cz + dz * u)
            cl.scale = (1.1 + 0.35 * u, 1.0 + 0.25 * u, 0.75 + 0.20 * u)
            cl.keyframe_insert(data_path="location", frame=f)
            cl.keyframe_insert(data_path="scale", frame=f)

    # 3. 28 ultra-fine drifting dust motes (tiny 2–3.5mm specks, never huge lens hexagons; fade away by f=95)
    mat_speck = su.make_emissive_mat(
        "FX_BlastDustSpeck_Mat",
        (0.68, 0.64, 0.58, 1.0),
        (0.52, 0.49, 0.44, 1.0),
        em_strength=0.65,
        roughness=0.9,
    )
    for i in range(28):
        sx = rng.uniform(-0.95, 0.95)
        sy = rng.uniform(3.2, 7.0)
        sz = rng.uniform(0.85, 2.25)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.0022, 0.0038), location=(sx, sy, sz))
        sp = bpy.context.active_object
        sp.name = f"FX_DustSpeck_{i:02d}"
        sp.data.materials.append(mat_speck)
        su.link_exclusive(sp, col_fx)
        su.keyframe_vis(sp, 1, True, recursive=False)
        su.keyframe_vis(sp, 95, False, recursive=False)
        vx = rng.uniform(-0.20, 0.20)
        vy = rng.uniform(-0.25, 0.05)
        vz = rng.uniform(-0.14, 0.05)
        for f in (1, 48, 95):
            dt = (f - 1) / 30.0
            sp.location = (
                sx + vx * dt + math.sin(dt * 1.9 + i) * 0.04,
                sy + vy * dt,
                max(0.25, sz + vz * dt),
            )
            sp.keyframe_insert(data_path="location", frame=f)


def build_fp_dust_wave_hand(scene, arm, col_fx, cam_rig):
    """
    Extract Lao Zhou's REAL high-poly anatomically sculpted right forearm sleeve + tan leather gloved hand
    directly from `LaoZhou_Body` in its relaxed open-finger pose, normalize to wrist-local space
    (+Y fingertips, +X pinky/outer right edge, +Z back of hand toward camera, -Z palm forward),
    parent to `MINECAM_07_Rig`, and animate a crisp natural two-pass dust-fanning wave (`f=12..58`)!
    """
    import bmesh
    from mathutils import Matrix

    body = bpy.data.objects.get("LaoZhou_Body")
    if not body:
        return None

    # Evaluate LaoZhou_Body at f=108 (during Bonus_S02_Look_Around when his right hand is naturally open & relaxed!)
    scene.frame_set(108)
    deps = bpy.context.evaluated_depsgraph_get()
    ae = arm.evaluated_get(deps)
    be = body.evaluated_get(deps)

    # Build orthonormal wrist frame from real right-hand bone positions
    mw_a = ae.matrix_world
    p_wr = mw_a @ ae.pose.bones["mixamorig:RightHand"].head
    p_mid = mw_a @ ae.pose.bones["mixamorig:RightHandMiddle1"].head
    p_idx = mw_a @ ae.pose.bones["mixamorig:RightHandIndex1"].head
    p_pnk = mw_a @ ae.pose.bones["mixamorig:RightHandPinky1"].head

    y_ax = (p_mid - p_wr).normalized()          # +Y = wrist -> fingertips
    x_raw = (p_pnk - p_idx).normalized()        # +X = index/thumb -> pinky (right outer edge when viewing back of right hand)
    z_ax = x_raw.cross(y_ax).normalized()       # +Z = back of hand facing viewer
    x_ax = y_ax.cross(z_ax).normalized()        # exact orthonormal right-handed frame

    basis_inv = Matrix((x_ax, y_ax, z_ax))      # rows = world axes -> maps world delta to wrist-local coords!

    # Collect vertex group indices belonging to RightForeArm + RightHand + all 5 RightHand fingers
    keep_vgs = {
        g.index for g in body.vertex_groups
        if g.name == "mixamorig:RightForeArm" or g.name.startswith("mixamorig:RightHand")
    }
    eval_mesh = be.to_mesh()
    mw_b = be.matrix_world

    # Identify vertices belonging to right forearm / gloved hand
    keep_verts = set()
    for v in eval_mesh.vertices:
        w_sum = sum(g.weight for g in v.groups if g.group in keep_vgs)
        if w_sum > 0.35:
            keep_verts.add(v.index)

    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    del_faces = [f for f in bm.faces if not all(v.index in keep_verts for v in f.verts)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    # Delete any stray isolated verts
    stray = [v for v in bm.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context='VERTS')

    # Transform all remaining vertices into normalized wrist-local space!
    for v in bm.verts:
        w_pos = mw_b @ v.co
        v.co = basis_inv @ (w_pos - p_wr)
    bm.normal_update()

    hand_me = bpy.data.meshes.new("FP_Real_DustWave_Hand_Mesh")
    bm.to_mesh(hand_me)
    bm.free()
    be.to_mesh_clear()

    # Copy exact materials from LaoZhou_Body so tan leather glove + dark miner sleeve match 100%!
    for mat in body.data.materials:
        hand_me.materials.append(mat)
    for p in hand_me.polygons:
        p.use_smooth = True

    hand_obj = bpy.data.objects.new("FP_Real_DustWave_Hand", hand_me)
    col_fx.objects.link(hand_obj)
    hand_obj.parent = cam_rig

    # Animate natural two-pass dust-fanning wave across foreground (`f=12..58`) in camera local space
    # (`+X` right, `+Y` up, `-Z` forward; placed at `z=-0.42m` so cleanly lit without headlamp blow-out!)
    su.keyframe_vis(hand_obj, 1, False, recursive=False)
    su.keyframe_vis(hand_obj, 12, True, recursive=False)
    su.keyframe_vis(hand_obj, 59, False, recursive=False)

    # Keyframes: (frame, loc, rot_deg)
    # rot_y rotates palm sideways to scoop air; rot_z swings hand cleanly left/right across the dust haze!
    wave_kfs = [
        (12, ( 0.24, -0.34, -0.42), ( 18, -42, -16)),   # Rising from bottom-right edge
        (20, ( 0.13, -0.11, -0.43), (  6, -54, -18)),   # Hand raised in front of chest/dust haze, palm angled left
        (28, (-0.11, -0.07, -0.42), ( 10, -14,  30)),   # Wave #1 LEFT scooping blast smoke away!
        (36, ( 0.14, -0.10, -0.43), (  6, -62, -22)),   # Crisp backswing RIGHT
        (44, (-0.09, -0.08, -0.42), ( 10, -18,  26)),   # Wave #2 LEFT clearing remaining haze!
        (51, ( 0.11, -0.16, -0.43), ( 14, -46, -12)),   # Relaxing hand down
        (58, ( 0.25, -0.36, -0.42), ( 22, -40, -18)),   # Smoothly dropping back out of frame
    ]
    for f, loc, rdeg in wave_kfs:
        hand_obj.location = loc
        hand_obj.rotation_euler = tuple(math.radians(a) for a in rdeg)
        hand_obj.keyframe_insert(data_path="location", frame=f)
        hand_obj.keyframe_insert(data_path="rotation_euler", frame=f)

    print(f"  [FP REAL HAND] Extracted {len(hand_me.polygons)} polys directly from LaoZhou_Body right forearm & glove!")
    return hand_obj


def main():
    print("=== Building Shot 02 (QA V5): S02 挥散烟尘走近紫球 + 贴近抬头微震 (Frames 1..150 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=True, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")

    scene.frame_start = 1
    scene.frame_end = 150

    # 1. Continuity Prop from S01: dropped pickaxe resting cleanly on wet mud at (-0.52, 4.98, 0.055)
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
        dropped.hide_viewport = False
        dropped.hide_render = False

    # 2. All 3 Shattered Shadow Orb Shells clearly visible inside breach arch (fast shadowless fill glow!)
    old_l = bpy.data.objects.get("ShadowOrb_01_OldShell_L")
    old_r = bpy.data.objects.get("ShadowOrb_02_OldShell_R")
    if old_l:
        old_l.location = (-0.64, 8.15, 0.22)
    if old_r:
        old_r.location = (0.68, 8.28, 0.22)
    for tag, pos in [("OldOrbGlow_L", (-0.64, 8.15, 0.45)), ("OldOrbGlow_R", (0.68, 8.28, 0.45))]:
        ld = bpy.data.lights.new(tag, type='POINT')
        ld.color = (0.58, 0.20, 1.0)
        ld.energy = 26.0
        ld.shadow_soft_size = 0.18
        ld.use_shadow = False
        lo = bpy.data.objects.new(tag, ld)
        col_fx.objects.link(lo)
        lo.location = pos

    # 3. Lao Zhou NLA Sequence (NO sneaking, NO kneeling, NO stumble!)
    #    - f=  1.. 72: Natural slow mine walk (`06_S02_Mine_Walk`, scale=1.25 -> 0.03776 m/f exact foot lock!)
    #    - f= 65.. 98: Calm standing beside the glowing breach (`Bonus_S02_Look_Around` calm slice 92..135)
    #    - f= 95..150: Actively looking LEFT <-> RIGHT around the trembling mine while standing RIGHT BESIDE US!
    strips = [
        {
            "action": "06_S02_Mine_Walk",
            "start": 1, "act_start": 1, "act_end": 36, "repeat": 2.2, "scale": 1.25,
            "blend_in": 0.0, "prop": "none",
        },
        {
            "action": "Bonus_S02_Look_Around",
            "start": 65, "act_start": 92, "act_end": 135, "repeat": 1.0, "scale": 1.0,
            "blend_in": 8.0, "prop": "none",
        },
        {
            "action": "Bonus_S02_Look_Around",
            "start": 95, "act_start": 1, "act_end": 100, "repeat": 1.0, "scale": 0.58,
            "blend_in": 7.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)
    add_cautious_stoop_overlay(arm, frame_start=1, frame_end=150)

    # EXACT ZERO-FOOT-SLIDE PATH:
    #   - Exact stance-foot speed = 0.03776 m/frame across f=1..64 (2.38m -> Y: 3.62 -> 6.00)
    #   - Decelerates cleanly into standing right beside the breach arch at (+0.66, 6.20) (clear of Breach_Tooth_08 Y=6.75!)
    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   (0.72, 3.62, -0.02), 180.0),   # Walking slowly & slightly stooped straight +Y along right side of rails
        (32,  (0.70, 4.79, -0.02), 180.0),   # Exact 0.03776 m/frame lock (clear of rail bumper Y=3.95, X<=0.57!)
        (64,  (0.68, 6.00, -0.02), 188.0),   # Arriving right beside the jagged purple breach arch
        (73,  (0.66, 6.20, -0.02), 204.0),   # Standing shoulder-to-shoulder beside camera looking at purple crystal!
        (150, (0.66, 6.20, -0.02), 198.0),   # Large & close in right frame sweeping head LEFT <-> RIGHT during tremor!
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
    set_linear_loc_between(arm, 1, 64)

    # 4. Lingering Post-Blast Dust Smoke + Floating Headlamp Dust Motes!
    spawn_post_blast_dust(col_fx, frame_start=1, frame_end=150, seed=602)

    # 5. Shattered Shadow Orb Silky Feathered Purple Vapor + Spore Motes + Pulsing Glow
    su.spawn_rising_smoke_plume(
        col_fx, "FX_ShadowOrbSmoke",
        origin=(0.0, 7.25, 0.40), frame_start=1, frame_end=150,
        puff_count=6, color=(0.56, 0.16, 0.96), rise_height=1.75,
        base_radius=0.22, em_strength=1.45, seed=402,
    )
    orb_light = bpy.data.objects.get("ShadowOrb_PurpleGlow")
    if orb_light and orb_light.type == 'LIGHT':
        base_e = max(65.0, orb_light.data.energy)
        for f in range(1, 151, 5):
            e_val = base_e * (0.85 + 0.25 * math.sin(f * 0.20)) if f < 96 else base_e * (1.12 + 0.35 * math.sin(f * 0.42))
            orb_light.data.energy = e_val
            orb_light.data.keyframe_insert(data_path="energy", frame=f)

    # 6. Subtle Short Sustained Tremor FX (f=96..144, ~1.6s)
    su.spawn_falling_pebbles(
        col_fx, "FX_QuakeRock", quake_frame=96, frame_end=146,
        x_range=(-1.10, 1.10), y_range=(5.4, 7.8), z_ceil=2.68,
        count=12, seed=502,
    )
    su.animate_mine_lamp_flicker(
        frame_start=96, frame_end=144, drop_prob=0.24, min_mult=0.55, max_mult=1.08, seed=29,
    )

    # 7. First-Person MINECAM-07 Rig (Dual 16:9 + 9:16) + First-Person Dust-Waving Hand!
    #    - f=  1.. 82: Walking forward with crisp rhythmic footstep bob while gloved right hand waves TWICE (`f=12..58`)
    #                  fanning away the lingering post-blast smoke/dust haze!
    #    - f= 82.. 96: Close-up pitching DOWN at all 3 glowing shattered purple Shadow Orbs (`(-0.24, 5.78, 1.38)`)
    #    - f= 96..150: Sustained subtle ground tremor -> STAY RIGHT BESIDE LAO ZHOU (`(-0.30, 5.42, 1.44)`, only ~1.2m away!)
    #                  and lift head UP & slightly right so Lao Zhou appears LARGE & CLOSE on the right third actively
    #                  looking LEFT <-> RIGHT while ceiling grit trickles down!
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=245.0)
    build_fp_dust_wave_hand(scene, arm, col_fx, rig)

    cam_kfs = [
        (1,   (-0.20, 2.20, 1.48), ( 0.20, 6.00, 1.08),  0.0),   # 0:00 Stepping forward through lingering blast dust behind Lao Zhou
        (42,  (-0.24, 4.05, 1.48), ( 0.16, 6.85, 0.78),  0.2),   # Mid-walk waving blast dust out of eyes past rail bumper & pickaxe
        (70,  (-0.22, 5.42, 1.44), ( 0.10, 7.25, 0.50), -0.3),   # Stepping right up beside Lao Zhou at breach edge
        (84,  (-0.24, 5.78, 1.38), ( 0.02, 7.30, 0.30), -0.4),   # Close-up pitching DOWN at glowing smoking purple crystal & 3 orbs!
        (96,  (-0.24, 5.78, 1.38), ( 0.02, 7.30, 0.32), -0.3),   # Holding low gaze on crystal right as tremor starts underfoot
        (110, (-0.30, 5.42, 1.44), ( 0.44, 6.85, 1.56),  0.5),   # STAY CLOSE (~1.2m)! Tilt head UP -> Lao Zhou BIG & CLOSE looking LEFT!
        (128, (-0.32, 5.38, 1.44), ( 0.46, 6.85, 1.66), -0.4),   # Scanning trembling arch ceiling as close-up Lao Zhou whips head RIGHT!
        (150, (-0.30, 5.40, 1.44), ( 0.24, 7.45, 1.24), -0.2),   # Settling back toward dark purple cavern with close Lao Zhou beside us!
    ]
    walk_windows = [
        (1, 82, 1.65, 0.036, 0.024, 1.05),  # Clear, natural human walking footsteps
    ]
    shake_windows = [
        (96, 144, 0.011, 0.65, 15.5),       # Subtle, sustained 1.6s subterranean ground rumble
    ]
    su.keyframe_cam_track(
        rig, cam_kfs, 1, 150,
        breath_amp=0.009, breath_freq=0.36,
        shake_windows=shake_windows, walk_windows=walk_windows, seed=202,
    )

    su.configure_shot_viewport(scene)
    scene.frame_set(28)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Console verification: check close camera-to-LaoZhou distance (~1.2m) during tremor look-up!
    for cf in (28, 88, 110, 128, 146):
        scene.frame_set(cf)
        deps = bpy.context.evaluated_depsgraph_get()
        ae = arm.evaluated_get(deps)
        re = rig.evaluated_get(deps)
        hb = ae.pose.bones.get("mixamorig:Head")
        hm = ae.matrix_world @ hb.matrix
        fwd = (hm.to_3x3() @ Vector((0, 0, 1))).normalized()
        dist = (hm.translation - re.matrix_world.translation).length
        print(f"  [S02 V5 CHECK] f={cf:3d} cam_to_LaoZhou_head={dist:.2f}m head_fwd=({fwd.x:+.2f},{fwd.y:+.2f})")

    check_fs = [20, 28, 36, 110, 128]
    su.render_check_frames(scene, check_fs, prefix="s02_v6")
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 02 (QA V6) Complete! ===")


if __name__ == "__main__":
    main()
