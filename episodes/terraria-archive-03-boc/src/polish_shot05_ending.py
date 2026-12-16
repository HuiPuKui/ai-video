#!/usr/bin/env python3
"""
EP03 Shot 05 — Boundary Exit, Natural Exhausted Sit, Sample Roll-Out, & Vote Ending Card Polish (Idempotent!)
Target: `episodes/terraria-archive-03-boc/shots/shot05_boundary_surface_ending.blend`

Applies all 5 QA fixes:
  1) Resculpt Lao Chen's stiff doll-split sitting pose (`EP03_09b_S05_Exhausted_Breathing`) into a natural
     exhausted human pose: right knee bent UP with boot planted, left leg relaxed forward (no wide splits!),
     right forearm resting naturally across right knee, rhythmic heavy-breathing chest heave!
  2) Hide `S05_TissueSample_01..03` & `S05_IchorPool_01..03` until gate slides open (`F162`), roll samples out
     cleanly `F164..F182`, and reset `Crimson_Spread_Factor` so concrete starts clean (`0.03`) on `S05e` cut-in (`F289`)!
  3) Remove fake plastic pink boundary torus (`S05_CrimsonBoundary_MistRing`).
  4) Upgrade `LaoChen_TornSleeve_Ichor` & `S05_LeftSleeve_IchorDrop_0..6` from flat red sticker to dark-charred
     pulsing alien crimson-amber bioluminescent bio-spore (more sci-fi horror, safer for Bilibili/Douyin!).
  5) Load & pack upgraded mobile-readable `ep03_s05_dossier_ending_card.png` (with `【1】蜂王 / 【2】骷髅王` vote CTA).
"""

import math
import os
import bpy
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT05_BLEND = os.path.join(EP_DIR, "shots", "shot05_boundary_surface_ending.blend")
END_CARD_PNG = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_s05_dossier_ending_card.png")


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


def fix_laochen_natural_exhausted_sit():
    """
    Replace stiff doll-split leg/arm pose inside `EP03_09b_S05_Exhausted_Breathing` in-place
    (preserving Blender 5.0 `action_slot` and original breathing/head motion!):
      - Right leg: bent up sharply at knee (boot planted firmly on steel floor)
      - Left leg: brought inward out of doll-split into relaxed natural bend
      - Right arm: resting naturally across the bent-up right knee
      - Spine2: subtle extra heavy exhausted breathing heave
    """
    act = bpy.data.actions.get("EP03_09b_S05_Exhausted_Breathing")
    if not act:
        return

    # Target natural Euler angles (degrees) converted to quaternion for each bone we want to resculpt
    target_bones_deg = {
        "mixamorig:RightUpLeg":   (108.0,  -4.0,   4.0),  # Right thigh pulled UP toward chest (bent knee!)
        "mixamorig:RightLeg":     (-112.0, -3.0,  -4.0),  # Right shin bent down -> boot planted flat on floor!
        "mixamorig:LeftUpLeg":    ( 64.0, -14.0,   2.0),  # Left thigh relaxed forward at natural hip width (no splits!)
        "mixamorig:LeftLeg":      ( -38.0,  0.0,   4.0),  # Left shin gently bent & relaxed
        "mixamorig:RightArm":     ( 44.0,  26.0,  16.0),  # Right upper arm resting forward toward raised right knee
        "mixamorig:RightForeArm": (  0.0,   0.0, -68.0),  # Right forearm draped naturally across right knee
    }
    target_quats = {
        bn: Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_quaternion()
        for bn, (rx, ry, rz) in target_bones_deg.items()
    }

    # Group fcurves by data_path so we can rewrite all 4 quaternion components cleanly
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
                fr = kp.co[0]
                # Add tiny organic breathing micro-motion (1.5 deg) so pose feels alive, never frozen!
                breath = math.sin(fr * 0.14) * 0.022
                q = q_base.copy()
                if "RightArm" in bn or "RightUpLeg" in bn:
                    q = (q @ Quaternion((1.0, 0.0, 0.0), breath)).normalized()
                kp.co[1] = q[idx_c]
            fc.update()

    # Slightly enhance exhausted chest heave on Spine2 (heavy gasping breath after surviving!)
    sp_dp = 'pose.bones["mixamorig:Spine2"].rotation_quaternion'
    sp_comps = by_dp.get(sp_dp)
    if sp_comps and len(sp_comps) == 4 and not act.get("s05_breath_boosted"):
        n_k = len(sp_comps[0].keyframe_points)
        for i in range(n_k):
            fr = sp_comps[0].keyframe_points[i].co[0]
            q0 = Quaternion((
                sp_comps[0].keyframe_points[i].co[1],
                sp_comps[1].keyframe_points[i].co[1],
                sp_comps[2].keyframe_points[i].co[1],
                sp_comps[3].keyframe_points[i].co[1],
            ))
            heave = math.radians(3.2) * math.sin(fr * 0.14)
            q1 = (q0 @ Quaternion((1.0, 0.0, 0.0), heave)).normalized()
            for idx_c in range(4):
                sp_comps[idx_c].keyframe_points[i].co[1] = q1[idx_c]
        for idx_c in range(4):
            sp_comps[idx_c].update()
        act["s05_breath_boosted"] = True


def fix_boundary_ring_samples_and_spread():
    """
    1) Hide fake plastic pink boundary ring (`S05_CrimsonBoundary_MistRing`).
    2) Keep `S05_TissueSample_01..03` & `S05_IchorPool_01..03` hidden until gate slides open (`F162`),
       rolling samples smoothly across the gate threshold (`F164..F182`).
    3) Start `Crimson_Spread_Factor` clean at `0.03` on `S05e` cut-in (`F289`) so viewers watch the
       cold gray concrete visibly bleed & infect outward right in front of them!
    """
    ring = bpy.data.objects.get("S05_CrimsonBoundary_MistRing")
    if ring:
        ring.hide_viewport = True
        ring.hide_render = True

    # Animate samples rolling out ONLY after gate starts opening (`F162`)!
    sample_targets = [
        ("S05_TissueSample_01", Vector((+0.16, -1.48, 0.00)), Vector((+0.10, -0.92, 0.00))),
        ("S05_TissueSample_02", Vector((-0.16, -1.62, 0.00)), Vector((-0.12, -0.96, 0.00))),
        ("S05_TissueSample_03", Vector((+0.45, -1.66, 0.00)), Vector((+0.32, -0.95, 0.00))),
    ]
    for sname, end_pos, start_pos in sample_targets:
        so = bpy.data.objects.get(sname)
        if not so:
            continue
        set_const_keys(so, "hide_viewport", [(1, True), (162, False)])
        set_const_keys(so, "hide_render",   [(1, True), (162, False)])
        clear_fcurves(so, ("location",))
        for fr, pos in ((162, start_pos), (170, start_pos.lerp(end_pos, 0.55)), (180, end_pos), (450, end_pos)):
            so.location = pos
            so.keyframe_insert("location", frame=fr)
        if so.animation_data and so.animation_data.action:
            for fc in iter_action_fcurves(so.animation_data.action):
                if fc.data_path == "location":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()

    # Keep ichor pools hidden until samples land outside gate (`F178`)!
    for pname in ("S05_IchorPool_01", "S05_IchorPool_02", "S05_IchorPool_03"):
        po = bpy.data.objects.get(pname)
        if po:
            set_const_keys(po, "hide_viewport", [(1, True), (178, False)])
            set_const_keys(po, "hide_render",   [(1, True), (178, False)])

    # Reset `Crimson_Spread_Factor` so concrete is almost spotless (`0.03`) at F289 cut-in, then rapidly spreads!
    cm = bpy.data.materials.get("EP03_SurfaceConcrete_Infect_Mat") or next(
        (m for m in bpy.data.materials if "Concrete_Infect" in m.name), None
    )
    if cm and cm.node_tree:
        val_node = cm.node_tree.nodes.get("Crimson_Spread_Factor")
        if val_node:
            if cm.node_tree.animation_data and cm.node_tree.animation_data.action:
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


def remove_torn_sleeve_wound_and_retarget_s05d(sc):
    """
    Remove torn-sleeve wound & ichor drops completely for Bilibili/Douyin compliance:
      - Hide `LaoChen_TornSleeve_Ichor` & `S05_LeftSleeve_IchorDrop_0..6` (clean hazmat sleeve!)
      - Retarget `CAM_S05d_Sleeve_Ichor` (F241..288) into a slow tense push/tilt from inside the cage
        toward the open elevator doorway & the 3 Tissue Samples lying silently outside on cold concrete,
        building seamless dread straight into `S05e` (`F289`) ground-infection close-up!
    """
    for oname in ["LaoChen_TornSleeve_Ichor"] + [f"S05_LeftSleeve_IchorDrop_{i}" for i in range(7)]:
        o = bpy.data.objects.get(oname)
        if o:
            set_const_keys(o, "hide_viewport", [(1, True)])
            set_const_keys(o, "hide_render",   [(1, True)])

    cam_d = bpy.data.objects.get("CAM_S05d_Sleeve_Ichor")
    if cam_d:
        clear_fcurves(cam_d, ("location", "rotation_euler"))
        clear_fcurves(cam_d.data, ("lens",))
        # Inside cage (`S05_SurfaceStage_Root` at X=60.0) looking out through open doorway toward Tissue Samples at (60.16, -1.55, 0.04)
        p0 = Vector((60.20, -0.35, 0.92))
        p1 = Vector((60.22, -0.78, 0.68))
        target0 = Vector((60.16, -1.52, 0.18))
        target1 = Vector((60.16, -1.56, 0.04))
        for fr, loc, tgt, lens in (
            (241, p0, target0, 30.0),
            (288, p1, target1, 36.0),
        ):
            fwd = (tgt - loc).normalized()
            e = fwd.to_track_quat('-Z', 'Y').to_euler('XYZ')
            cam_d.location = loc
            cam_d.rotation_euler = e
            cam_d.data.lens = lens
            cam_d.keyframe_insert("location", frame=fr)
            cam_d.keyframe_insert("rotation_euler", frame=fr)
            cam_d.data.keyframe_insert("lens", frame=fr)
        for m in sc.timeline_markers:
            if m.camera == cam_d:
                m.name = "S05d 笼内缓推见门外样本"


def upgrade_ending_card_texture():
    """Load & pack upgraded mobile-readable ending dossier card with `【1】蜂王 / 【2】骷髅王` vote CTA!"""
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
    fix_laochen_natural_exhausted_sit()
    fix_boundary_ring_samples_and_spread()
    remove_torn_sleeve_wound_and_retarget_s05d(sc)
    upgrade_ending_card_texture()

    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT05_BLEND, compress=True)
    print(f"[POLISHED SHOT 05 (1..{sc.frame_end})] {SHOT05_BLEND}")


if __name__ == "__main__":
    main()
