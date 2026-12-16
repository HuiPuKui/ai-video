#!/usr/bin/env python3
"""
EP03 Shot 04 — 4-Brain Shaft Combat Polish (100% Idempotent!)
Target: `episodes/terraria-archive-03-boc/shots/shot04_shaft_4brains_combat.blend`

Fixes applied cleanly in one pass:
  1) Eliminate Lao Chen's F144 180-deg turnaround / gun-in-face by replacing `EP03_04b_S02_Shoot_FlareGun_P1`
     on Strips 03 & 04 with seamless pure-aim `EP03_04b_S02_Shoot_Continuous_Loop` (`act_f 26..52..26`)!
  2) Darken competing red shaft wall (`EP03_ShaftWall_BiomeSwitch_Mat` x0.28) and add high-contrast Fresnel Rim
     + bright golden Heart-Eye glow so all 4 Brains pop on mobile (3 translucent eerie Ghost Brains vs 1 solid
     blood-crimson Real Brain)!
  3) Upgrade Real Brain fire & Grenade #2 blast from blown-out peach/pink balls to rich AgX dark soot smoke +
     pure gold-orange fire (`B=0`)!
  4) Add protagonist's handheld Bio-Scanner + REAL sculpted Mixamo left gloved hand (zero crude cylinders!),
     switching live on-screen from **1 red dot (`F1..34`) -> 4 surrounding red dots (`F39..465`)** right as
     the 3 illusions materialize around the elevator!
  5) Tighten pacing (`sc.frame_end = 465`, `15.5s @ 30fps`) — trims 6.0s of dead trailing empty-shaft wait
     without breaking a single flare, blast, or brain animation sync!
"""

import math
import os
import bpy
import bmesh
from mathutils import Euler, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT04_BLEND = os.path.join(EP_DIR, "shots", "shot04_shaft_4brains_combat.blend")
SHOT03_BLEND = os.path.join(EP_DIR, "shots", "shot03_p2_split_radar.blend")
TEX_1DOT = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_s04_scanner_1dot.png")
TEX_4DOT = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_s04_scanner_4dots.png")
N_FRAMES = 465  # 15.5s @ 30fps (trims 6.0s of dead trailing wait after Grenade #2 kills Real Brain!)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def iter_action_fcurves(act):
    if not act:
        return
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def clear_fcurves(db, data_paths):
    ad = db.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in list(bag.fcurves):
                        if fc.data_path in data_paths:
                            bag.fcurves.remove(fc)
    elif hasattr(act, "fcurves"):
        for fc in list(act.fcurves):
            if fc.data_path in data_paths:
                act.fcurves.remove(fc)


def fix_laochen_no_turnaround():
    """Replace 180-deg-turning `Shoot_FlareGun_P1` strips with seamless pure-aim `act_f 26..52..26` loop!"""
    arm = bpy.data.objects.get("LaoChen_Armature")
    if not arm or not arm.animation_data:
        return
    ad = arm.animation_data

    src_act = bpy.data.actions.get("EP03_04b_S02_Shoot_FlareGun_P1")
    loop_act = None
    if src_act:
        src_act.use_fake_user = True
        old = bpy.data.actions.get("EP03_04b_S04_Shoot_Continuous_Loop")
        if old:
            bpy.data.actions.remove(old)
        loop_act = src_act.copy()
        loop_act.name = "EP03_04b_S04_Shoot_Continuous_Loop"
        f_a, f_b = 26, 52
        span = f_b - f_a
        for fc in iter_action_fcurves(loop_act):
            samples = [fc.evaluate(f_a + i) for i in range(span + 1)]
            pingpong = samples + samples[-2:0:-1]
            while len(fc.keyframe_points) > 0:
                fc.keyframe_points.remove(fc.keyframe_points[-1])
            fc.keyframe_points.add(len(pingpong))
            for idx, val in enumerate(pingpong):
                kp = fc.keyframe_points[idx]
                kp.co = (1.0 + idx, val)
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    track_a = ad.nla_tracks.get("EP03_Shot_TrackA")
    track_b = ad.nla_tracks.get("EP03_Shot_TrackB")
    for tr in (track_a, track_b):
        if not tr:
            continue
        for st in list(tr.strips):
            if "Shoot_FlareGun_P1" in st.name or "Shoot_Continuous_Loop" in st.name or "S04_Shoot_Loop" in st.name:
                tr.strips.remove(st)
    if loop_act and track_a:
        s3 = track_a.strips.new("03_EP03_04b_S04_Shoot_Loop1", 84, loop_act)
        if hasattr(s3, "action_slot") and hasattr(loop_act, "slots") and len(loop_act.slots) > 0:
            s3.action_slot = loop_act.slots[0]
        s3.action_frame_start = 1.0
        s3.action_frame_end = 52.0
        s3.scale = 1.0
        s3.repeat = (148.0 - 84.0) / 51.0
        s3.blend_in = 3.0
        s3.blend_out = 3.0
        s3.extrapolation = 'NOTHING'
    if loop_act and track_b:
        s4 = track_b.strips.new("04_EP03_04b_S04_Shoot_Loop2", 144, loop_act)
        if hasattr(s4, "action_slot") and hasattr(loop_act, "slots") and len(loop_act.slots) > 0:
            s4.action_slot = loop_act.slots[0]
        s4.action_frame_start = 1.0
        s4.action_frame_end = 52.0
        s4.scale = 1.0
        s4.repeat = (308.0 - 144.0) / 51.0
        s4.blend_in = 3.0
        s4.blend_out = 3.0
        s4.extrapolation = 'NOTHING'


def upgrade_shaft_and_4brains_contrast():
    """
    Darken bright competing shaft rock wall so all 4 Brains pop unmistakably on mobile,
    and separate the 3 eerie translucent Ghost Brains from the 1 solid blood-crimson Real Brain!
    """
    # 1) Darken shaft wall material (`EP03_ShaftWall_BiomeSwitch_Mat`) cleanly via HSV Value=0.28!
    wall_mat = bpy.data.materials.get("EP03_ShaftWall_BiomeSwitch_Mat")
    if wall_mat and wall_mat.node_tree:
        nt = wall_mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            hsv = nt.nodes.get("S04_ShaftDarken_HSV")
            if hsv is None:
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.name = "S04_ShaftDarken_HSV"
                hsv.inputs["Saturation"].default_value = 0.72
                hsv.inputs["Value"].default_value = 0.28
                if bsdf.inputs["Base Color"].is_linked:
                    src_sock = bsdf.inputs["Base Color"].links[0].from_socket
                    for lk in list(bsdf.inputs["Base Color"].links):
                        nt.links.remove(lk)
                    nt.links.new(src_sock, hsv.inputs["Color"])
                    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
                else:
                    c = bsdf.inputs["Base Color"].default_value
                    bsdf.inputs["Base Color"].default_value = (c[0] * 0.28, c[1] * 0.28, c[2] * 0.28, 1.0)
            else:
                hsv.inputs["Saturation"].default_value = 0.72
                hsv.inputs["Value"].default_value = 0.28
            if not bsdf.inputs["Roughness"].is_linked:
                bsdf.inputs["Roughness"].default_value = 0.90

    # 2) Add crisp Fresnel Rim glow to Real Brain cortex (`BoC_BrainCortex_Mat`) + fierce bright Heart-Eye!
    cortex = bpy.data.materials.get("BoC_BrainCortex_Mat")
    if cortex and cortex.node_tree:
        nt = cortex.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and not nt.nodes.get("S04_RealBrain_RimLW"):
            lw = nt.nodes.new("ShaderNodeLayerWeight")
            lw.name = "S04_RealBrain_RimLW"
            lw.inputs["Blend"].default_value = 0.38
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.name = "S04_RealBrain_RimRamp"
            ramp.color_ramp.elements[0].position = 0.28
            ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
            ramp.color_ramp.elements[1].position = 0.85
            ramp.color_ramp.elements[1].color = (1.0, 0.14, 0.06, 1.0)
            nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 0.45
        elif bsdf:
            bsdf.inputs["Emission Strength"].default_value = 0.45

    eye_mat = bpy.data.materials.get("BoC_HeartEye_Mat")
    if eye_mat and eye_mat.node_tree:
        bsdf = next((n for n in eye_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Emission Strength"].default_value = max(3.6, bsdf.inputs["Emission Strength"].default_value)

    # 3) Create eerie cool-rimmed translucent Ghost Brain cortex material for the 3 illusion rigs!
    old_g = bpy.data.materials.get("S04_GhostBrainCortex_Mat")
    if old_g:
        bpy.data.materials.remove(old_g)
    if cortex:
        gm = cortex.copy()
        gm.name = "S04_GhostBrainCortex_Mat"
        if hasattr(gm, "surface_render_method"):
            gm.surface_render_method = "BLENDED"
        nt = gm.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Alpha"].default_value = 0.62
            # Subtle eerie cyan-blue Fresnel rim so Ghost Brains stay translucent & richly detailed (not chalky white!)
            ramp = nt.nodes.get("S04_RealBrain_RimRamp")
            if ramp:
                ramp.color_ramp.elements[0].position = 0.42
                ramp.color_ramp.elements[1].color = (0.30, 0.72, 1.0, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.55
        for gname in ("S04_Brain_GhostTL_Rig", "S04_Brain_GhostTR_Rig", "S04_Brain_GhostBL_Rig"):
            grig = bpy.data.objects.get(gname)
            if not grig:
                continue
            for ch in grig.children_recursive:
                if ch.type == "MESH" and ch.data and ch.data.materials:
                    for idx, m in enumerate(ch.data.materials):
                        if m and ("BrainCortex" in m.name or "GhostBrainCortex" in m.name):
                            ch.data.materials[idx] = gm


def upgrade_s04_fire_and_blast_mats():
    """Replace blown-out peach/pink fire & Grenade #2 blast balls with AgX dark soot smoke + pure gold-orange fire (`B=0`)."""
    def _build_fire_mat(mat, core_strength=11.0, noise_scale=5.2):
        if not mat or not mat.node_tree:
            return
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = noise_scale
        n.inputs["Detail"].default_value = 8.0
        n.inputs["Roughness"].default_value = 0.72
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = 0.25
        cr.color_ramp.elements[0].color = (0.04, 0.015, 0.008, 1.0)  # Dark charred smoke edges
        cr.color_ramp.elements[1].position = 0.76
        cr.color_ramp.elements[1].color = (1.0, 0.30, 0.0, 1.0)      # Pure AgX gold-orange (B=0 -> ZERO pink!)
        mid = cr.color_ramp.elements.new(0.50)
        mid.color = (0.72, 0.11, 0.0, 1.0)
        nt.links.new(n.outputs["Fac"], cr.inputs["Fac"])

        ar = nt.nodes.new("ShaderNodeValToRGB")
        ar.color_ramp.elements[0].position = 0.30
        ar.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ar.color_ramp.elements[1].position = 0.68
        ar.color_ramp.elements[1].color = (0.94, 0.94, 0.94, 1.0)
        nt.links.new(n.outputs["Fac"], ar.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = core_strength
        nt.links.new(cr.outputs["Color"], em.inputs["Color"])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(ar.outputs["Color"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    def _build_smoke_mat(mat, noise_scale=3.8):
        if not mat or not mat.node_tree:
            return
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = noise_scale
        n.inputs["Detail"].default_value = 7.0
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        ar = nt.nodes.new("ShaderNodeValToRGB")
        ar.color_ramp.elements[0].position = 0.34
        ar.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ar.color_ramp.elements[1].position = 0.74
        ar.color_ramp.elements[1].color = (0.75, 0.75, 0.75, 1.0)
        nt.links.new(n.outputs["Fac"], ar.inputs["Fac"])
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bs.inputs["Base Color"].default_value = (0.025, 0.022, 0.020, 1.0)
        bs.inputs["Roughness"].default_value = 0.95
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(ar.outputs["Color"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(bs.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    _build_fire_mat(bpy.data.materials.get("S04_RealBrain_LickingFire_Mat"), core_strength=9.5, noise_scale=6.0)
    _build_fire_mat(bpy.data.materials.get("S04_Grenade2_CoreBlast_Mat"),    core_strength=11.0, noise_scale=5.8)
    _build_smoke_mat(bpy.data.materials.get("S04_RealBrain_SootSmoke_Mat"),  noise_scale=4.2)
    _build_smoke_mat(bpy.data.materials.get("S04_Grenade2_BlastSmoke_Mat"),  noise_scale=3.8)

    # Smooth-shade low-poly Grenade #2 fire clusters so blast cloud has ZERO flat polygon facets!
    for ci in range(4):
        fc_obj = bpy.data.objects.get(f"S04_Grenade2_FireCluster_{ci}")
        if fc_obj and fc_obj.type == "MESH" and fc_obj.data:
            for p in fc_obj.data.polygons:
                p.use_smooth = True
            fc_obj.data.update()

    for lname, col_rgb in (
        ("S04_RealBrain_FireLight",  (1.0, 0.28, 0.01)),
        ("S04_Grenade2_BlastLight",  (1.0, 0.34, 0.02)),
    ):
        lo = bpy.data.objects.get(lname)
        if lo and lo.type == "LIGHT":
            lo.data.color = col_rgb


def add_1to4_bio_scanner_and_real_left_hand(sc):
    """
    Append protagonist's handheld Bio-Scanner cleanly from S03 (excluding all crude 32-vert cylinder hands!),
    attach a REAL sculpted Mixamo left gloved hand + forearm sliced from `LaoChen_Body`, and animate the CRT
    screen switching live from **1 red dot (`F1..34`) -> 4 surrounding red dots (`F39..465`)** right when the
    3 Ghost Brains materialize around the elevator!
    """
    # Idempotent cleanup
    for o in list(bpy.data.objects):
        if o.name.startswith("S04_POV_Scanner") or o.name.startswith("S04_POV_RiggedLeftArm"):
            bpy.data.objects.remove(o, do_unlink=True)

    follow = bpy.data.objects.get("Active_ShotCamera_Follow") or bpy.data.objects.get("CAM_S04_OneTake_16x9")
    if not follow:
        return
    col = sc.collection

    # 1) Append ONLY the clean Bio-Scanner parts from Shot 03 (skipping crude POV_LeftArm_* / POV_LeftHand_*)
    wanted = [
        "CONTAIN03_LeftScanner_Root",
        "POV_Scanner_Body", "POV_Scanner_Bezel", "POV_Scanner_CRT_Screen",
        "POV_Scanner_BumperBot", "POV_Scanner_BumperTop",
        "POV_Scanner_AntennaBase", "POV_Scanner_AntennaRod", "POV_Scanner_Knob",
        "POV_Scanner_Btn_0", "POV_Scanner_Btn_1", "POV_Scanner_Btn_2",
        "POV_Scanner_AlertLED",
    ]
    existing_before = set(bpy.data.objects.keys())
    with bpy.data.libraries.load(SHOT03_BLEND, link=False) as (data_from, data_to):
        data_to.objects = [n for n in wanted if n in data_from.objects]

    appended = [o for o in data_to.objects if o is not None]
    root = None
    scr_obj = None
    for o in appended:
        if o.name not in existing_before:
            col.objects.link(o)
        if "LeftScanner_Root" in o.name:
            o.name = "S04_POV_Scanner_Root"
            root = o
        else:
            o.name = "S04_POV_Scanner_" + o.name.replace("POV_Scanner_", "")
            if "CRT_Screen" in o.name:
                scr_obj = o

    if not root:
        print("[WARN] Could not append Bio-Scanner from Shot 03.")
        return

    # Re-parent scanner parts cleanly to root & root to camera follow
    for o in appended:
        if o is not root:
            loc_copy = o.location.copy()
            rot_copy = o.rotation_euler.copy()
            scl_copy = o.scale.copy()
            o.parent = root
            o.matrix_parent_inverse.identity()
            o.location = loc_copy
            o.rotation_euler = rot_copy
            o.scale = scl_copy
            o.hide_viewport = False
            o.hide_render = False
            if hasattr(o, "visible_shadow"):
                o.visible_shadow = False

    if root.animation_data:
        root.animation_data_clear()
    root.parent = follow
    root.matrix_parent_inverse.identity()
    root.hide_viewport = False
    root.hide_render = False

    # 2) Wire live 1-dot -> 4-dot switching shader on `S04_POV_Scanner_CRT_Screen`!
    if scr_obj and os.path.exists(TEX_1DOT) and os.path.exists(TEX_4DOT):
        im1 = bpy.data.images.load(TEX_1DOT, check_existing=True)
        im4 = bpy.data.images.load(TEX_4DOT, check_existing=True)
        for im in (im1, im4):
            try:
                im.pack()
            except Exception:
                pass
        old_sm = bpy.data.materials.get("S04_Scanner_1to4_Mat")
        if old_sm:
            bpy.data.materials.remove(old_sm)
        sm = bpy.data.materials.new("S04_Scanner_1to4_Mat")
        nt = sm.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        t1 = nt.nodes.new("ShaderNodeTexImage"); t1.image = im1
        t4 = nt.nodes.new("ShaderNodeTexImage"); t4.image = im4
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = 'RGBA'
        mix_c.name = "S04_1to4_Mix"
        nt.links.new(t1.outputs["Color"], mix_c.inputs[6])  # A
        nt.links.new(t4.outputs["Color"], mix_c.inputs[7])  # B
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 2.4
        nt.links.new(mix_c.outputs[2], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        scr_obj.data.materials.clear()
        scr_obj.data.materials.append(sm)

        # Keyframe live 1-dot -> warning blink -> 4-dot split right as the 4 Brains surround the cage (F34..40)!
        fac_keys = [
            (1, 0.0), (34, 0.0),
            (35, 1.0), (36, 0.0), (37, 1.0), (38, 0.0),
            (39, 1.0), (N_FRAMES, 1.0),
        ]
        for fr, val in fac_keys:
            mix_c.inputs[0].default_value = val
            mix_c.inputs[0].keyframe_insert("default_value", frame=fr)
        if nt.animation_data and nt.animation_data.action:
            for fc in iter_action_fcurves(nt.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc.update()

    # 3) Attach REAL sculpted Mixamo left gloved hand + forearm sliced from `LaoChen_Body`!
    src_arm = bpy.data.objects.get("LaoChen_Armature")
    src_body = bpy.data.objects.get("LaoChen_Body")
    if src_arm and src_body:
        lrig_data = src_arm.data.copy()
        lrig_data.name = "S04_POV_RiggedLeftArm_Data"
        lrig = bpy.data.objects.new("S04_POV_RiggedLeftArm_Rig", lrig_data)
        col.objects.link(lrig)
        lrig.parent = root
        lrig_rot = Euler((math.radians(-90.0), math.radians(10.0), math.radians(48.0)), 'XYZ')
        lrig_scale = 0.0094
        wrist_local = lrig_data.bones["mixamorig:LeftHand"].head_local.copy()
        target_wrist = Vector((-0.044, -0.058, -0.042))
        lrig.rotation_euler = lrig_rot
        lrig.scale = (lrig_scale, lrig_scale, lrig_scale)
        lrig.location = target_wrist - (lrig_rot.to_matrix() @ (wrist_local * lrig_scale))
        bpy.context.view_layer.update()

        for pb in lrig.pose.bones:
            pb.rotation_mode = 'XYZ'
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)

        for fname, (c1, c2, c3, splay) in (
            ("Index",  (-18.0, -34.0, -24.0, -3.0)),
            ("Middle", (-22.0, -38.0, -26.0, -1.0)),
            ("Ring",   (-26.0, -42.0, -28.0,  2.0)),
            ("Pinky",  (-30.0, -44.0, -28.0,  5.0)),
        ):
            for idx_b, ang in enumerate((c1, c2, c3), start=1):
                b = lrig.pose.bones.get(f"mixamorig:LeftHand{fname}{idx_b}")
                if b:
                    b.rotation_euler = (math.radians(splay if idx_b == 1 else 0.0), 0.0, math.radians(ang))

        lmesh_data = src_body.data.copy()
        lmesh_data.name = "S04_POV_RiggedLeftArm_MeshData"
        larm_mesh = bpy.data.objects.new("S04_POV_RiggedLeftArm_Mesh", lmesh_data)
        col.objects.link(larm_mesh)
        larm_mesh.parent = lrig
        if hasattr(larm_mesh, "visible_shadow"):
            larm_mesh.visible_shadow = False

        for vg in src_body.vertex_groups:
            larm_mesh.vertex_groups.new(name=vg.name)

        keep_lbones = {
            b.name for b in lrig_data.bones
            if "Left" in b.name and any(k in b.name for k in ("ForeArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky"))
        }
        keep_lvg = {vg.index for vg in src_body.vertex_groups if vg.name in keep_lbones}
        keep_lv = {v.index for v in src_body.data.vertices if sum(g.weight for g in v.groups if g.group in keep_lvg) > 0.15}

        bm = bmesh.new()
        bm.from_mesh(lmesh_data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep_lv], context='VERTS')
        bm.to_mesh(lmesh_data)
        bm.free()
        lmesh_data.update()

        lmod = larm_mesh.modifiers.new(name="Armature", type='ARMATURE')
        lmod.object = lrig

        # Non-clipping sleeve & dark tactical glove materials
        for om_name in ("S04_ScannerSleeve_Mat", "S04_ScannerGlove_Mat"):
            om = bpy.data.materials.get(om_name)
            if om:
                bpy.data.materials.remove(om)
        for idx, m in enumerate(larm_mesh.data.materials):
            if not m:
                continue
            if "WhiteHazmat" in m.name or "Tyvek" in m.name:
                mc = m.copy(); mc.name = "S04_ScannerSleeve_Mat"
                if mc.node_tree:
                    bsdf = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf:
                        for lk in list(bsdf.inputs["Base Color"].links): mc.node_tree.links.remove(lk)
                        bsdf.inputs["Base Color"].default_value = (0.08, 0.09, 0.10, 1.0)
                        for lk in list(bsdf.inputs["Roughness"].links): mc.node_tree.links.remove(lk)
                        bsdf.inputs["Roughness"].default_value = 0.90
                larm_mesh.data.materials[idx] = mc
            elif "Glove" in m.name or "Ch35" in m.name:
                mg = m.copy(); mg.name = "S04_ScannerGlove_Mat"
                if mg.node_tree:
                    bsdf = next((n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf:
                        for lk in list(bsdf.inputs["Base Color"].links): mg.node_tree.links.remove(lk)
                        bsdf.inputs["Base Color"].default_value = (0.015, 0.018, 0.022, 1.0)
                        for lk in list(bsdf.inputs["Roughness"].links): mg.node_tree.links.remove(lk)
                        bsdf.inputs["Roughness"].default_value = 0.72
                larm_mesh.data.materials[idx] = mg

    # 4) Animate Bio-Scanner cleanly:
    #    - F10..76: Raised clearly into lower-left foreground so viewers unmistakably see 1 dot -> 4 dots!
    #    - F80..465: Lowered subtly to bottom-left corner (unobtrusive during flare & grenade combat!)
    for fr in range(1, N_FRAMES + 1, 2):
        t = fr / 30.0
        # Hero inspection lift during F10..76 (1-dot -> 4-dot split beat!)
        hero = smoothstep(8.0, 20.0, fr) * (1.0 - smoothstep(64.0, 82.0, fr))
        # Shock flinch on 1->4 split (`F39`) and Grenade #2 blast (`F400`)
        split_jolt = math.exp(-((fr - 39.0) / 3.5) ** 2)
        blast_jolt = math.exp(-((fr - 400.0) / 5.0) ** 2)
        # Hide scanner slightly lower while peering straight down the shaft floor (`F300..465`)
        peer_down = smoothstep(295.0, 325.0, fr)

        lx = lerp(-0.265, -0.175, hero) + 0.005 * math.sin(t * 5.0)
        ly = lerp(-0.225, -0.105, hero) - 0.045 * peer_down + 0.006 * math.cos(t * 4.2) + 0.014 * split_jolt + 0.024 * blast_jolt
        lz = lerp(-0.46, -0.355, hero)

        rx = lerp(-14.0, -4.0, hero) + 4.5 * split_jolt * math.sin(fr * 1.9) + 6.0 * blast_jolt * math.sin(fr * 2.3)
        ry = lerp(22.0, 18.0, hero)
        rz = lerp(-12.0, -8.0, hero) + 3.0 * split_jolt

        root.location = (lx, ly, lz)
        root.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        root.keyframe_insert("location", frame=fr)
        root.keyframe_insert("rotation_euler", frame=fr)


def arrange_4side_brain_surround_and_lookaround(sc):
    """
    Surround the elevator cage `(0, 0, 1.5)` on ALL 4 SIDES when the 1->4 split hits (`F35..39`):
      - Front-Right (`-Y`): `S04_Brain_Real_Rig` (untouched -> Flare #2 hits dead center!)
      - Front-Left  (`-Y/+X`): `S04_Brain_GhostBL_Rig` (untouched -> Flare #1 pierces dead center!)
      - Left Side   (`+X`): `S04_Brain_GhostTL_Rig` repositioned to `(+2.72, +0.35, +1.82)` facing cage!
      - Right Side  (`-X`): `S04_Brain_GhostTR_Rig` repositioned to `(-2.72, +0.25, +1.82)` facing cage!
    All 3 Ghost Brains pop in right at `F35` (synced with the Bio-Scanner jumping `1 -> 4`), and the
    camera does a panicked left-right look-around (`F42..F78`) so the audience physically sees the
    elevator surrounded on all sides before snapping back to Lao Chen's Flare #1 (`F104`)!
    """
    def _set_const_hide(obj, keys):
        for o in [obj] + list(obj.children_recursive):
            clear_fcurves(o, ("hide_viewport", "hide_render"))
            for fr, val in keys:
                o.hide_viewport = val
                o.hide_render = val
                o.keyframe_insert("hide_viewport", frame=fr)
                o.keyframe_insert("hide_render", frame=fr)
            if o.animation_data and o.animation_data.action:
                for fc in iter_action_fcurves(o.animation_data.action):
                    if fc.data_path in ("hide_viewport", "hide_render"):
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'CONSTANT'
                        fc.update()

    # Sync all 3 Ghost Brains appearing right at F35 (exact frame Bio-Scanner jumps 1 -> 4!)
    for gname in ("S04_Brain_GhostTL_Rig", "S04_Brain_GhostTR_Rig", "S04_Brain_GhostBL_Rig"):
        grig = bpy.data.objects.get(gname)
        if grig:
            # Vanish after Real Brain is ignited (`F188`) so focus locks onto burning Real Brain!
            _set_const_hide(grig, [(1, True), (35, False), (188, True)])

    # Move GhostTL to LEFT side of cage (`+X`) and GhostTR to RIGHT side of cage (`-X`),
    # with their split Heart-Eye faces turned INWARD staring directly into the elevator cage!
    surround_specs = [
        ("S04_Brain_GhostTL_Rig", Vector((+2.72, +0.35, +1.82)), math.radians(-90.0)),  # Left bars (+X) facing -X into cage
        ("S04_Brain_GhostTR_Rig", Vector((-2.72, +0.25, +1.82)), math.radians(+90.0)),  # Right bars (-X) facing +X into cage
    ]
    for gname, base_pos, yaw_rad in surround_specs:
        grig = bpy.data.objects.get(gname)
        if not grig:
            continue
        clear_fcurves(grig, ("location", "rotation_euler"))
        grig.rotation_mode = 'XYZ'
        for fr in range(34, 192, 4):
            t = fr / 30.0
            bob_z = 0.14 * math.sin(t * 3.1 + (0.0 if base_pos.x > 0 else 1.7))
            sway_y = 0.16 * math.cos(t * 2.2)
            # Materialize slight lunge inward from 3.4m -> 2.72m during F35..48!
            in_w = smoothstep(35.0, 48.0, fr)
            sx = lerp(base_pos.x * 1.25, base_pos.x, in_w)
            grig.location = (sx, base_pos.y + sway_y, base_pos.z + bob_z)
            grig.rotation_euler = (0.0, 0.0, yaw_rad)
            grig.keyframe_insert("location", frame=fr)
            grig.keyframe_insert("rotation_euler", frame=fr)

    # Add panicked LEFT -> RIGHT head-whip look-around (`F42..F82`) onto `CAM_S04_OneTake_16x9`
    # right after Bio-Scanner jumps 1 -> 4 (`F35..39`) so viewers clearly see the cage surrounded on all sides!
    cam = bpy.data.objects.get("CAM_S04_OneTake_16x9")
    if cam and cam.animation_data and cam.animation_data.action:
        # Bake clean additive yaw offset onto existing rotation_euler.z fcurve ONLY in F40..F84 (idempotent check via marker prop)
        if not cam.get("s04_lookaround_applied"):
            for fc in iter_action_fcurves(cam.animation_data.action):
                if fc.data_path == "rotation_euler" and fc.array_index == 2:
                    # Sample existing curve at every frame 40..84, add smooth Left(+74°) -> Right(-74°) -> 0° whip!
                    orig = {fr: fc.evaluate(fr) for fr in range(40, 86)}
                    for fr in range(40, 86):
                        # F42..58: whip LEFT (+72 deg -> GhostTL outside left bars!)
                        # F60..76: whip RIGHT (-72 deg -> GhostTR outside right bars!)
                        # F76..84: snap back to 0° (Front -> GhostBL & Real Brain + Lao Chen firing Flare #1!)
                        w_left  = smoothstep(42.0, 48.0, fr) * (1.0 - smoothstep(55.0, 61.0, fr))
                        w_right = smoothstep(59.0, 65.0, fr) * (1.0 - smoothstep(73.0, 81.0, fr))
                        dyaw = math.radians(74.0) * w_left - math.radians(74.0) * w_right
                        fc.keyframe_points.insert(fr, orig[fr] + dyaw, options={'FAST'})
                    fc.update()
            cam["s04_lookaround_applied"] = True


def main():
    bpy.ops.wm.open_mainfile(filepath=SHOT04_BLEND)
    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = N_FRAMES

    fix_laochen_no_turnaround()
    upgrade_shaft_and_4brains_contrast()
    upgrade_s04_fire_and_blast_mats()
    arrange_4side_brain_surround_and_lookaround(sc)
    add_1to4_bio_scanner_and_real_left_hand(sc)

    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT04_BLEND, compress=True)
    print(f"[POLISHED SHOT 04 (1..{N_FRAMES}, 15.5s)] {SHOT04_BLEND}")


if __name__ == "__main__":
    main()
