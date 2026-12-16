#!/usr/bin/env python3
"""
EP03 Shot 05 — Full 1st-Person POV Stagger-Out, Sideways Collapse w/ Bracing Hand,
Unconscious Lao Chen, Writhing Tissue Samples, & Vote Ending Card (100% Idempotent!)
Target: `episodes/terraria-archive-03-boc/shots/shot05_boundary_surface_ending.blend`
"""

import math
import os
import bpy
import bmesh
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT05_BLEND = os.path.join(EP_DIR, "shots", "shot05_boundary_surface_ending.blend")
END_CARD_PNG = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_s05_dossier_ending_card.png")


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


def set_const_keys(db, data_path, frame_vals):
    clear_fcurves(db, (data_path,))
    for fr, val in frame_vals:
        setattr(db, data_path, val)
        db.keyframe_insert(data_path=data_path, frame=fr)
    if db.animation_data and db.animation_data.action:
        for fc in iter_action_fcurves(db.animation_data.action):
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc.update()


def look_dir_to_euler(fwd, roll_rad, prev_e=None):
    q_look = fwd.normalized().to_track_quat('-Z', 'Y')
    q_final = q_look @ Quaternion((0.0, 0.0, 1.0), roll_rad)
    return q_final.to_euler('XYZ', prev_e) if prev_e is not None else q_final.to_euler('XYZ')


def fix_laochen_unconscious_slump():
    """
    Lao Chen is passed out / unconscious slumped naturally against the back cage wall:
      - Bent right knee with boot planted, relaxed left leg forward (no doll splits!)
      - Right forearm draped across knee, head slumped forward unconscious
      - Almost still (no heavy dramatic breathing — he's passed out, so no voiceover needed!)
    """
    act = bpy.data.actions.get("EP03_09b_S05_Exhausted_Breathing")
    if not act:
        return
    target_bones_deg = {
        "mixamorig:RightUpLeg":   (108.0,  -4.0,   4.0),
        "mixamorig:RightLeg":     (-112.0, -3.0,  -4.0),
        "mixamorig:LeftUpLeg":    ( 64.0, -14.0,   2.0),
        "mixamorig:LeftLeg":      ( -38.0,  0.0,   4.0),
        "mixamorig:RightArm":     ( 44.0,  26.0,  16.0),
        "mixamorig:RightForeArm": (  0.0,   0.0, -68.0),
        "mixamorig:Head":         ( 26.0,   6.0, -18.0),  # Head slumped forward-sideways unconscious!
    }
    target_quats = {
        bn: Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_quaternion()
        for bn, (rx, ry, rz) in target_bones_deg.items()
    }
    by_dp = {}
    for fc in iter_action_fcurves(act):
        by_dp.setdefault(fc.data_path, {})[fc.array_index] = fc

    for bn, q_base in target_quats.items():
        dp = f'pose.bones["{bn}"].rotation_quaternion'
        comps = by_dp.get(dp)
        if not comps or len(comps) < 4:
            continue
        for idx_c in range(4):
            fc = comps[idx_c]
            for kp in fc.keyframe_points:
                kp.co[1] = q_base[idx_c]
            fc.update()


def fix_boundary_samples_writhing_and_spread():
    """
    1) Hide fake pink boundary ring & torn-sleeve wound completely.
    2) Roll `S05_TissueSample_01..03` out right after gate opens (`F162..180`), THEN animate
       creepy organic **writhing/pulsing (`蠕动`)** motion (`F182..360`) right in front of the fallen POV!
    3) Start `Crimson_Spread_Factor` clean at `0.03` on `F288` so cold concrete visibly infects outward!
    """
    for hide_name in (
        ["S05_CrimsonBoundary_MistRing", "LaoChen_TornSleeve_Ichor"]
        + [f"S05_LeftSleeve_IchorDrop_{i}" for i in range(7)]
    ):
        o = bpy.data.objects.get(hide_name)
        if o:
            set_const_keys(o, "hide_viewport", [(1, True)])
            set_const_keys(o, "hide_render",   [(1, True)])

    sample_specs = [
        ("S05_TissueSample_01", Vector((+0.16, -1.48, 0.00)), Vector((+0.10, -0.92, 0.00)), 0.0),
        ("S05_TissueSample_02", Vector((-0.16, -1.62, 0.00)), Vector((-0.12, -0.96, 0.00)), 2.1),
        ("S05_TissueSample_03", Vector((+0.45, -1.66, 0.00)), Vector((+0.32, -0.95, 0.00)), 4.2),
    ]
    for sname, end_pos, start_pos, ph in sample_specs:
        so = bpy.data.objects.get(sname)
        if not so:
            continue
        set_const_keys(so, "hide_viewport", [(1, True), (162, False)])
        set_const_keys(so, "hide_render",   [(1, True), (162, False)])
        clear_fcurves(so, ("location", "scale", "rotation_euler"))
        # Roll out F162..180
        for fr, pos in ((162, start_pos), (170, start_pos.lerp(end_pos, 0.55)), (180, end_pos)):
            so.location = pos
            so.scale = (1.0, 1.0, 1.0)
            so.rotation_euler = (0.0, 0.0, 0.0)
            so.keyframe_insert("location", frame=fr)
            so.keyframe_insert("scale", frame=fr)
            so.keyframe_insert("rotation_euler", frame=fr)
        # Creepy organic WRITHING / PULSING (`蠕动`) F184..364!
        for fr in range(184, 366, 4):
            t = (fr - 180) / 30.0
            sx = 1.0 + 0.14 * math.sin(t * 5.2 + ph) + 0.05 * math.cos(t * 9.1 + ph)
            sy = 1.0 - 0.12 * math.sin(t * 5.2 + ph + 0.5)
            sz = 1.0 + 0.18 * math.cos(t * 5.2 + ph)
            crawl_x = 0.014 * math.sin(t * 2.8 + ph)
            crawl_y = -0.022 * smoothstep(240.0, 355.0, fr) + 0.010 * math.cos(t * 3.4 + ph)
            so.location = (end_pos.x + crawl_x, end_pos.y + crawl_y, end_pos.z)
            so.scale = (sx, sy, sz)
            so.rotation_euler = (
                math.radians(5.0 * math.sin(t * 4.5 + ph)),
                math.radians(5.0 * math.cos(t * 3.9 + ph)),
                math.radians(9.0 * math.sin(t * 2.6 + ph)),
            )
            so.keyframe_insert("location", frame=fr)
            so.keyframe_insert("scale", frame=fr)
            so.keyframe_insert("rotation_euler", frame=fr)

    for pname in ("S05_IchorPool_01", "S05_IchorPool_02", "S05_IchorPool_03"):
        po = bpy.data.objects.get(pname)
        if po:
            set_const_keys(po, "hide_viewport", [(1, True), (178, False)])
            set_const_keys(po, "hide_render",   [(1, True), (178, False)])

    cm = bpy.data.materials.get("EP03_SurfaceConcrete_Infect_Mat") or next(
        (m for m in bpy.data.materials if "Concrete_Infect" in m.name), None
    )
    if cm and cm.node_tree and cm.node_tree.animation_data and cm.node_tree.animation_data.action:
        for fc in iter_action_fcurves(cm.node_tree.animation_data.action):
            if "Crimson_Spread_Factor" in fc.data_path:
                while len(fc.keyframe_points) > 0:
                    fc.keyframe_points.remove(fc.keyframe_points[-1])
                pts = [(136.0, 0.0), (288.0, 0.03), (305.0, 0.24), (332.0, 0.72), (358.0, 0.98)]
                fc.keyframe_points.add(len(pts))
                for i, (fx, vy) in enumerate(pts):
                    kp = fc.keyframe_points[i]
                    kp.co = (fx, vy)
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()


def build_1st_person_stagger_collapse_and_bracing_hand(sc):
    """
    Convert S05b..e (`F136..450`) into ONE continuous, deeply immersive 1st-Person POV:
      - `F136..164`: Inside cage arriving at upper mine mouth as sliding steel gate opens (`F155..175`)
      - `F164..204`: Staggering heavily OUT through the open gate onto cold concrete (`-Y`)
      - `F204..234`: Legs give out -> sideways collapse/fall to floor (`Z=1.30 -> 0.24m`, `roll -> +28°`)
                     turning back toward the open elevator doorway, WITH our real sculpted Mixamo right
                     hand (`S05_POV_RiggedRightArm_Rig`) shooting forward to brace/catch on the concrete!
      - `F234..288`: Lying sideways on concrete -> looking back into open cage at unconscious Lao Chen
                     with the 3 writhing Tissue Samples right in the foreground!
      - `F289..359`: Fallen gaze tilts slightly down onto the 3 writhing samples as crimson spreads across concrete!
      - `F360..450`: Cut cleanly to Ending Dossier & Vote Card!
    """
    cam_b = bpy.data.objects.get("CAM_S05b_Surface_Headframe")
    cam_c = bpy.data.objects.get("CAM_S05c_Cage_Exhausted")
    cam_d = bpy.data.objects.get("CAM_S05d_Sleeve_Ichor")
    cam_e = bpy.data.objects.get("CAM_S05e_Samples_And_Dossier")
    follow = bpy.data.objects.get("Active_ShotCamera_Follow")
    if not cam_b or not follow:
        return

    # Use `CAM_S05b_Surface_Headframe` as ONE unified continuous 1st-person POV camera for F136..450!
    # Keep ONLY 2 timeline markers in S05: `F114` (`S05a`) and `F136` (`S05b` continuous POV through F450)!
    for m in list(sc.timeline_markers):
        if m.frame >= 136:
            sc.timeline_markers.remove(m)
    mk_b = sc.timeline_markers.new("S05b 第一人称踉跄出笼摔倒+样本蔓延+卷宗", frame=136)
    mk_b.camera = cam_b

    # Update Active_ShotCamera_Follow constraints so HUD & Ending Card track `CAM_S05b` cleanly F136..450!
    for con in list(follow.constraints):
        dp = f'constraints["{con.name}"].influence'
        clear_fcurves(follow, (dp,))
        if con.target == bpy.data.objects.get("CAM_S05a_Shaft_BoundaryExit"):
            kvals = [(1, 1.0), (136, 0.0)]
        elif con.target == cam_b:
            kvals = [(1, 0.0), (136, 1.0)]
        else:
            kvals = [(1, 0.0)]
        for fr, val in kvals:
            con.influence = val
            follow.keyframe_insert(data_path=dp, frame=fr)
        if follow.animation_data and follow.animation_data.action:
            for fc in iter_action_fcurves(follow.animation_data.action):
                if fc.data_path == dp:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'
                    fc.update()

    # Keyframe continuous 1st-person POV on `CAM_S05b_Surface_Headframe` (`F136..450`)
    clear_fcurves(cam_b, ("location", "rotation_euler"))
    clear_fcurves(cam_b.data, ("lens",))

    def _eval_poly(keys, fr):
        if fr <= keys[0][0]: return Vector(keys[0][1])
        if fr >= keys[-1][0]: return Vector(keys[-1][1])
        for i in range(len(keys) - 1):
            f0, p0 = keys[i]; f1, p1 = keys[i + 1]
            if f0 <= fr <= f1:
                u = smoothstep(f0, f1, fr)
                return Vector(p0).lerp(Vector(p1), u)
        return Vector(keys[-1][1])

    loc_keys = [
        (136, (60.24, -0.25, 1.46)),  # Inside elevator cage halting at upper mine entrance
        (164, (60.24, -0.45, 1.44)),  # Gate sliding open -> stepping forward
        (182, (60.20, -1.20, 1.38)),  # Crossing open gate threshold
        (198, (60.36, -2.05, 1.28)),  # Staggering out onto cold concrete apron
        (210, (60.48, -2.48, 0.92)),  # Knees buckling! Pitching sideways!
        (224, (60.56, -2.68, 0.25)),  # IMPACT on concrete floor!
        (234, (60.54, -2.66, 0.24)),  # Settled lying sideways on cold concrete
        (288, (60.52, -2.64, 0.24)),  # Lying sideways looking back into cage + samples
        (359, (60.42, -2.42, 0.23)),  # Subtle dread drift closer to writhing samples
        (450, (60.42, -2.42, 0.23)),
    ]
    aim_keys = [
        (136, (60.15, -4.20, 1.32)),  # Looking out through bars into cold mine mouth
        (168, (60.15, -4.20, 1.25)),  # Gate opens -> walking out
        (196, (60.45, -4.10, 0.85)),  # Dizzy gaze dropping toward concrete
        (212, (60.75, -3.10, 0.10)),  # Whipping down/right as you fall onto right hand!
        (228, (60.05, -0.35, 0.42)),  # Impact settles -> looking back (+Y) at open doorway & unconscious Lao Chen!
        (280, (60.02, +0.10, 0.48)),  # Holding unconscious Lao Chen inside cage + 3 samples in foreground!
        (304, (60.15, -1.55, 0.08)),  # Gaze drops onto the 3 writhing crimson Tissue Samples!
        (359, (60.16, -1.58, 0.04)),  # Locked on writhing samples & rapid crimson concrete spread!
        (450, (60.16, -1.58, 0.04)),
    ]

    prev_e = None
    for fr in range(136, 451):
        t = fr / 30.0
        p = _eval_poly(loc_keys, fr)
        a = _eval_poly(aim_keys, fr)

        # Heavy staggering footstep bob during F164..206
        stag_w = smoothstep(162.0, 170.0, fr) * (1.0 - smoothstep(198.0, 208.0, fr))
        p.z += -0.055 * abs(math.sin(t * 7.2)) * stag_w
        p.x +=  0.045 * math.sin(t * 3.6) * stag_w

        # Ground impact thud shudder right at F224!
        thud = math.exp(-((fr - 224.0) / 3.2) ** 2)
        p.z += 0.045 * thud * math.sin(fr * 18.0)

        # Sideways collapse roll: 0° -> staggering tilt -> +34° impact -> settles at +22° sideways -> +12° on samples!
        roll_deg = (
            6.5 * math.sin(t * 3.6) * stag_w
            + 32.0 * smoothstep(204.0, 224.0, fr) * (1.0 - 0.32 * smoothstep(226.0, 248.0, fr))
            - 10.0 * smoothstep(285.0, 310.0, fr)
            + 5.5 * thud * math.cos(fr * 21.0)
        )
        # Subtle exhausted breath tremor while lying on floor
        lie_w = smoothstep(232.0, 245.0, fr)
        p.z += 0.005 * math.sin(t * 2.4) * lie_w

        e = look_dir_to_euler(a - p, math.radians(roll_deg), prev_e)
        prev_e = e.copy()
        lens = 24.0 + 12.0 * smoothstep(286.0, 345.0, fr)  # 24mm wide stagger/fall -> 36mm dread creep on samples!

        cam_b.location = p
        cam_b.rotation_euler = e
        cam_b.data.lens = lens
        cam_b.keyframe_insert("location", frame=fr)
        cam_b.keyframe_insert("rotation_euler", frame=fr)
        cam_b.data.keyframe_insert("lens", frame=fr)

    # Build REAL sculpted Mixamo POV right hand (`S05_POV_RiggedRightArm_Rig`) bracing on the concrete during the fall!
    for o in list(bpy.data.objects):
        if o.name.startswith("S05_POV_RiggedRightArm"):
            bpy.data.objects.remove(o, do_unlink=True)

    src_arm = bpy.data.objects.get("LaoChen_Armature")
    src_body = bpy.data.objects.get("LaoChen_Body")
    if src_arm and src_body:
        col = sc.collection
        rig_data = src_arm.data.copy()
        rig_data.name = "S05_POV_RiggedRightArm_Data"
        rig = bpy.data.objects.new("S05_POV_RiggedRightArm_Rig", rig_data)
        col.objects.link(rig)
        rig.parent = follow
        rig.location = (0.04, -1.62, 0.01)
        rig.rotation_euler = (0.0, math.pi, 0.0)
        rig.scale = (0.0098, 0.0098, 0.0098)
        bpy.context.view_layer.update()

        for pb in rig.pose.bones:
            pb.rotation_mode = 'XYZ'
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)

        mesh_data = src_body.data.copy()
        mesh_data.name = "S05_POV_RiggedRightArm_MeshData"
        arm_mesh = bpy.data.objects.new("S05_POV_RiggedRightArm_Mesh", mesh_data)
        col.objects.link(arm_mesh)
        arm_mesh.parent = rig
        if hasattr(arm_mesh, "visible_shadow"):
            arm_mesh.visible_shadow = False

        for vg in src_body.vertex_groups:
            arm_mesh.vertex_groups.new(name=vg.name)
        keep_bones = {
            b.name for b in rig_data.bones
            if "Right" in b.name and any(k in b.name for k in ("Arm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky"))
        }
        keep_vg = {vg.index for vg in src_body.vertex_groups if vg.name in keep_bones}
        keep_v = {v.index for v in src_body.data.vertices if sum(g.weight for g in v.groups if g.group in keep_vg) > 0.15}

        bm = bmesh.new()
        bm.from_mesh(mesh_data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep_v], context='VERTS')
        bm.to_mesh(mesh_data)
        bm.free()
        mesh_data.update()

        amod = arm_mesh.modifiers.new(name="Armature", type='ARMATURE')
        amod.object = rig

        # Calibrated sleeve & dark tactical glove materials
        for om_name in ("S05_FallSleeve_Mat", "S05_FallGlove_Mat"):
            om = bpy.data.materials.get(om_name)
            if om:
                bpy.data.materials.remove(om)
        for idx, m in enumerate(arm_mesh.data.materials):
            if not m: continue
            if "WhiteHazmat" in m.name or "Tyvek" in m.name:
                mc = m.copy(); mc.name = "S05_FallSleeve_Mat"
                if mc.node_tree:
                    bsdf = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf:
                        for lk in list(bsdf.inputs["Base Color"].links): mc.node_tree.links.remove(lk)
                        bsdf.inputs["Base Color"].default_value = (0.38, 0.40, 0.42, 1.0)
                        for lk in list(bsdf.inputs["Roughness"].links): mc.node_tree.links.remove(lk)
                        bsdf.inputs["Roughness"].default_value = 0.88
                arm_mesh.data.materials[idx] = mc
            elif "Glove" in m.name or "Ch35" in m.name:
                mg = m.copy(); mg.name = "S05_FallGlove_Mat"
                if mg.node_tree:
                    bsdf = next((n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf:
                        for lk in list(bsdf.inputs["Base Color"].links): mg.node_tree.links.remove(lk)
                        bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.055, 1.0)
                        for lk in list(bsdf.inputs["Roughness"].links): mg.node_tree.links.remove(lk)
                        bsdf.inputs["Roughness"].default_value = 0.65
                arm_mesh.data.materials[idx] = mg

        # Visible during stagger-fall & ground brace (`F198..286`), tucked away cleanly when gazing at samples (`F287+`)
        set_const_keys(arm_mesh, "hide_viewport", [(1, True), (198, False), (287, True)])
        set_const_keys(arm_mesh, "hide_render",   [(1, True), (198, False), (287, True)])

        pb_uarm = rig.pose.bones.get("mixamorig:RightArm")
        pb_farm = rig.pose.bones.get("mixamorig:RightForeArm")
        pb_hand = rig.pose.bones.get("mixamorig:RightHand")
        for fr in range(198, 288, 2):
            # Reach forward-downward to catch the floor (`F202..224`) -> brace & relax on floor (`F224..286`)!
            reach = smoothstep(200.0, 214.0, fr) * (1.0 - smoothstep(254.0, 286.0, fr))
            brace = smoothstep(218.0, 226.0, fr) * (1.0 - smoothstep(252.0, 284.0, fr))
            if pb_uarm:
                pb_uarm.rotation_euler = (
                    math.radians(lerp(64.0, 6.0, reach) + 12.0 * brace),
                    math.radians(lerp(8.0, -12.0, reach)),
                    math.radians(lerp(-36.0, -78.0, reach)),
                )
                pb_uarm.keyframe_insert("rotation_euler", frame=fr)
            if pb_farm:
                pb_farm.rotation_euler = (
                    math.radians(lerp(-8.0, -40.0, reach) + 10.0 * brace),
                    math.radians(lerp(18.0, -48.0, reach)),
                    math.radians(lerp(-14.0, -24.0, reach)),
                )
                pb_farm.keyframe_insert("rotation_euler", frame=fr)
            if pb_hand:
                # Wrist extends sharply back as palm catches the concrete floor!
                pb_hand.rotation_euler = (
                    math.radians(lerp(-4.0, -34.0, reach) - 18.0 * brace),
                    math.radians(-8.0 * reach),
                    math.radians(-6.0 * reach),
                )
                pb_hand.keyframe_insert("rotation_euler", frame=fr)
            for fname, sp in (("Index", 5.0), ("Middle", 1.5), ("Ring", -2.5), ("Pinky", -6.5)):
                for idx_b, c_open in enumerate((6.0, 10.0, 8.0), start=1):
                    b = rig.pose.bones.get(f"mixamorig:RightHand{fname}{idx_b}")
                    if b:
                        # Open splayed palm reaching for floor -> fingers curl slightly gripping concrete on impact!
                        curl = lerp(c_open + 16.0, c_open, reach) + 14.0 * brace
                        b.rotation_euler = (math.radians(sp if idx_b == 1 else 0.0), 0.0, math.radians(curl))
                        b.keyframe_insert("rotation_euler", frame=fr)


def upgrade_ending_card_texture():
    card = bpy.data.objects.get("S05_DossierEnding_Card")
    if not card or not os.path.exists(END_CARD_PNG):
        return
    img = bpy.data.images.load(END_CARD_PNG, check_existing=False)
    try:
        img.pack()
    except Exception:
        pass
    for m in card.data.materials:
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE":
                    n.image = img


def main():
    bpy.ops.wm.open_mainfile(filepath=SHOT05_BLEND)
    sc = bpy.context.scene
    fix_laochen_unconscious_slump()
    fix_boundary_samples_writhing_and_spread()
    build_1st_person_stagger_collapse_and_bracing_hand(sc)
    upgrade_ending_card_texture()

    # Trim S05a resurrected brains (`F1..113`) -> seamless cut from S04 F465 straight into upper mine mouth!
    sc.frame_start = 114
    sc.frame_end = 450
    for m in sc.timeline_markers:
        if m.frame < 114:
            m.frame = 114
            m.name = "S05a 冲出黑暗竖井"
    for b_prefix in ("S05_Brain_Real", "S05_Brain_Ghost_", "S05_RealBrain_"):
        for o in bpy.data.objects:
            if o.name.startswith(b_prefix):
                o.hide_viewport = True
                o.hide_render = True

    sc.frame_set(sc.frame_start)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT05_BLEND, compress=True)
    print(f"[POLISHED SHOT 05 1ST-PERSON POV ({sc.frame_start}..{sc.frame_end}, {(sc.frame_end - sc.frame_start + 1)/30.0:.2f}s)] {SHOT05_BLEND}")


if __name__ == "__main__":
    main()
