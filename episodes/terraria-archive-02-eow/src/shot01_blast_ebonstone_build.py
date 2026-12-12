#!/usr/bin/env python3
"""
Shot 01 Builder: S01 — 炸紫石（0:00.0–0:05.5 / 165 frames @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

QA V4 Fixes Applied:
  1. Single continuous 2-strike pickaxe clip (`Bonus_S01_Vertical_IK_Smash`, repeat=1.0) — ZERO loop seam/snap!
  2. Physical pickaxe drop arc (`f=55..67`): `FX_Dropped_Pickaxe` spawns at the EXACT evaluated `matrix_world`
     of `picke_dirty_01` at release (`f=55`), falls under real gravity to the left muddy floor with a gentle
     bounce & settle (ZERO sudden teleport/pop!).
  3. Pickaxe impacts on purple Ebonstone emit PURPLE mineral sparks & violet flash (NOT yellow!).
  4. Seamless hand-to-rock dynamite handoff: hand dynamite appears at belt level (`f=62`), presses straight
     into the protruding Ebonstone boulder at `best_f`, and spawns `FX_Planted_Dynamite` at the exact hand matrix.
  5. Collision-free L-shaped tunnel run: Lao Zhou pivots to face straight down `-Y`, sprints STRAIGHT down the
     open tunnel center-left (`X=-0.15..-0.55`, >1.1m clear of left wall & timber post!), then banks cleanly into
     the wide-open Left Blast Alcove doorway (`Y=+0.55..+0.85`, clear of walls, barrel & crates!), always facing
     his exact velocity tangent (`atan2(dx, -dy)`).
"""

import math
import os
import sys
import bpy
from mathutils import Vector, Euler

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su

OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot01_blast_ebonstone.blend")


def main():
    print("=== Building Shot 01 (QA V4): S01 炸紫石 (Frames 1..165 @ 30fps) ===")
    scene, arm, col_fx = su.open_master_mine(breached=False, keep_laozhou=True)
    col_cam = su.ensure_col("05_Cameras_And_Atmosphere")

    scene.frame_start = 1
    scene.frame_end = 165

    # Enable BOTH intact & breached collections in view layer and keyframe-swap at peak flash (f=148)
    su.set_collection_exclude(scene, "03_S01_Ebonstone_Wall_Intact", False)
    su.set_collection_exclude(scene, "04_S02_Ebonstone_Cavern_Breached", False)
    su.keyframe_collection_vis("03_S01_Ebonstone_Wall_Intact", 1, True)
    su.keyframe_collection_vis("03_S01_Ebonstone_Wall_Intact", 148, False)
    su.keyframe_collection_vis("04_S02_Ebonstone_Cavern_Breached", 1, False)
    su.keyframe_collection_vis("04_S02_Ebonstone_Cavern_Breached", 148, True)

    # 1. Lao Zhou NLA Action Sequence (ascending per-strip tracks + HOLD_FORWARD -> ZERO track-override or T-pose!)
    #    - f=  1.. 63: SINGLE continuous 2-strike overhead pickaxe smash (`Bonus_S01_Vertical_IK_Smash`, repeat=1.0)
    #    - f= 57.. 92: Kneel & press dynamite onto protruding purple Ebonstone boulder (`best_f ≈ 77`)
    #    - f= 92..134: Rise cleanly to feet (`f=92..99` blend_in=7) -> FULL UPRIGHT sprint straight down `-Y` -> bank into alcove!
    #    - f=131..165: Duck low behind Left Blast Alcove timber shelter (completely clear of crates & wall!)
    strips = [
        {
            "action": "Bonus_S01_Vertical_IK_Smash",
            "start": 1, "act_start": 12, "act_end": 108, "repeat": 1.0, "scale": 0.65,
            "blend_in": 0.0, "prop": "pickaxe",
        },
        {
            "action": "03_S01_Kneel_Plant_Bomb",
            "start": 57, "act_start": 12, "act_end": 88, "repeat": 1.0, "scale": 0.68,
            "blend_in": 6.0, "prop": "none",  # Hand dynamite revealed at f=63 after pickaxe drops cleanly!
        },
        {
            "action": "09_S06_Fast_Run",
            "start": 92, "act_start": 1, "act_end": 17, "repeat": 2.9, "scale": 0.96,
            "blend_in": 7.0, "prop": "none",  # Stands fully upright by f=99 BEFORE translating down the tunnel!
        },
        {
            "action": "04_S01_Duck_Blast_Cover",
            "start": 131, "act_start": 1, "act_end": 44, "repeat": 1.0,
            "blend_in": 6.0, "prop": "none",
        },
    ]
    su.setup_laozhou_nla(arm, strips)

    # Ensure Mixamo upright X=90° is preserved!
    # Forward facing vector for Mixamo Armature is: (+sin(yaw), -cos(yaw))
    # CRITICAL TIMING:
    #   - Stay planted at (0.18, 5.26) until f=93 while kneeling (ZERO kneeling slide!).
    #   - During f=93..100 (as `Fast_Run` blends from 0% -> 100% upright!), rise & pivot in place to face `-Y` (`yaw=346°`).
    #   - From f=100 onward (100% standing/running legs!), sprint straight down `-Y` -> bank cleanly into open alcove!
    base_rx = arm.rotation_euler.x
    lz_path = [
        (1,   ( 0.08, 4.74, -0.02), 180.0),   # Facing +Y purple wall — pickaxe strikes directly into Ebonstone!
        (54,  ( 0.08, 4.74, -0.02), 180.0),   # Finish 2nd overhead strike cleanly
        (68,  ( 0.18, 5.26, -0.02), 166.0),   # Kneel right next to protruding right-center Ebonstone boulder
        (93,  ( 0.18, 5.26, -0.02), 166.0),   # Hold kneeling spot while withdrawing empty hand (ZERO slide!)
        (100, ( 0.08, 5.02, -0.02), 344.0),   # Fully UPRIGHT on both feet & turned to face straight down `-Y`!
        (108, (-0.12, 3.82, -0.02), 352.0),   # Running STRAIGHT down -Y aisle (>1.40m clear of left wall!)
        (115, (-0.34, 2.50, -0.02), 350.0),   # Still straight past alcove corner timber (Y=2.0, X=-1.52 -> 1.18m clear!)
        (121, (-0.60, 1.28, -0.02), 332.0),   # Reaching open alcove doorway threshold — begin turning into alcove!
        (125, (-1.18, 0.70, -0.02), 295.0),   # Banking cleanly through wide-open doorway (Y=+0.70, ZERO wall/crate hit!)
        (131, (-2.05, 0.56, -0.02), 275.0),   # Inside open alcove center (clear of Crate3 Y>=1.25 & Crate1 Y<=-0.71!)
        (138, (-2.18, 0.62, -0.02), 232.0),   # Ducking low behind timber blast shelter wall
        (165, (-2.18, 0.62, -0.02), 232.0),
    ]
    for f, loc, yaw_deg in lz_path:
        arm.location = loc
        arm.rotation_euler = (base_rx, 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)

    # --- PHYSICAL PICKAXE DROP CONTINUITY (ZERO TELEPORT & ZERO BODY CLIP!) ---
    # Release right after Strike #2 recoil at f=54 while pickaxe is cleanly IN FRONT of Lao Zhou's waist
    # (Y≈5.25 > body Y=4.74), then drop down-and-left onto open wet mud at (-0.54, 4.98, 0.055) —
    # ALWAYS staying in front/left of his body so it NEVER crosses behind his head or back!
    release_f = 54
    orig_pick = bpy.data.objects.get("picke_dirty_01")
    pick_root = bpy.data.objects.get("Miner_Pickaxe_Root")
    if orig_pick and pick_root:
        scene.frame_set(release_f)
        deps = bpy.context.evaluated_depsgraph_get()
        p_mw = orig_pick.evaluated_get(deps).matrix_world.copy()
        p_pos0 = p_mw.translation.copy()
        p_quat0 = p_mw.to_quaternion()

        # Hide hand-held pickaxe at exact release frame
        su.keyframe_vis(pick_root, release_f, False)

        # Create independent dropped pickaxe (clear animation_data, constraints & parent!)
        dropped = orig_pick.copy()
        dropped.data = orig_pick.data.copy()
        dropped.animation_data_clear()
        dropped.constraints.clear()
        dropped.parent = None
        dropped.name = "FX_Dropped_Pickaxe"
        su.link_exclusive(dropped, col_fx)

        su.keyframe_vis(dropped, 1, False, recursive=False)
        su.keyframe_vis(dropped, release_f, True, recursive=False)

        # Open wet mud resting spot cleanly to Lao Zhou's front-left (clear of left rubble X<-0.68 & body X>0.0)
        land_f = release_f + 8       # f=62: hits mud after 0.27s natural gravity drop
        bounce_f = release_f + 10    # f=64: subtle 3cm bounce
        settle_f = release_f + 12    # f=66: settled flat on mud
        end_pos = Vector((-0.52, 4.98, 0.055))
        end_quat = Euler((math.radians(88), math.radians(-4), math.radians(-22)), 'XYZ').to_quaternion()
        # Ensure shortest-arc quaternion slerp (no wild spin through body!)
        if p_quat0.dot(end_quat) < 0.0:
            end_quat = -end_quat

        T_fall = (land_f - release_f) / 30.0
        vz0 = (end_pos.z - p_pos0.z + 4.9 * T_fall * T_fall) / T_fall

        for cf in range(release_f, settle_f + 1):
            if cf <= land_f:
                u = (cf - release_f) / float(land_f - release_f)
                dt = (cf - release_f) / 30.0
                # Toss cleanly LEFT while staying ahead in Y so it falls down his left front side!
                u_x = math.sqrt(u) * 0.94
                u_y = u * 0.94
                pos = Vector((
                    p_pos0.x + (end_pos.x - p_pos0.x) * u_x,
                    p_pos0.y + (end_pos.y - p_pos0.y) * u_y,
                    max(end_pos.z, p_pos0.z + vz0 * dt - 4.9 * dt * dt),
                ))
                q = p_quat0.slerp(end_quat, min(1.0, u * 0.92))
            elif cf <= bounce_f:
                bu = (cf - land_f) / float(bounce_f - land_f)
                pos = Vector((
                    p_pos0.x + (end_pos.x - p_pos0.x) * (0.94 + 0.04 * bu),
                    p_pos0.y + (end_pos.y - p_pos0.y) * (0.94 + 0.04 * bu),
                    end_pos.z + 0.03 * math.sin(bu * math.pi * 0.5),
                ))
                q = p_quat0.slerp(end_quat, 0.92 + 0.05 * bu)
            else:
                su_b = (cf - bounce_f) / float(settle_f - bounce_f)
                pos = Vector((
                    p_pos0.x + (end_pos.x - p_pos0.x) * (0.98 + 0.02 * su_b),
                    p_pos0.y + (end_pos.y - p_pos0.y) * (0.98 + 0.02 * su_b),
                    end_pos.z + 0.03 * (1.0 - su_b),
                ))
                q = end_quat
            dropped.location = pos
            dropped.rotation_euler = q.to_euler('XYZ')
            dropped.keyframe_insert(data_path="location", frame=cf)
            dropped.keyframe_insert(data_path="rotation_euler", frame=cf)
        print(f"  [PICKAXE DROP] Released cleanly at f={release_f} pos={tuple(round(v,2) for v in p_pos0)} -> settled f={settle_f} pos={tuple(round(v,2) for v in end_pos)}")

    # --- SEAMLESS HAND-TO-ROCK DYNAMITE HANDOFF ---
    # Reveal hand-held dynamite at f=63 (as Lao Zhou finishes kneeling down), sample exact press at f=70..86
    dyn_hand = bpy.data.objects.get("Miner_Dynamite_Root")
    best_f = 78
    best_score = -1e9
    best_mat = None
    if dyn_hand:
        su.keyframe_vis(dyn_hand, 1, False)
        su.keyframe_vis(dyn_hand, 63, True)
        for cf in range(70, 86):
            scene.frame_set(cf)
            deps = bpy.context.evaluated_depsgraph_get()
            mw = dyn_hand.evaluated_get(deps).matrix_world.copy()
            score = mw.translation.y - 0.8 * mw.translation.z
            if score > best_score:
                best_score = score
                best_f = cf
                best_mat = mw
        print(f"  [DYNAMITE HANDOFF] Exact press at f={best_f}, world_pos={tuple(round(v,3) for v in best_mat.translation)}")
        su.keyframe_vis(dyn_hand, best_f, False)

    if best_mat is not None:
        blast_origin = best_mat.translation.copy()
        su.build_planted_dynamite(
            col_fx, name="FX_Planted_Dynamite",
            matrix_world=best_mat,
            show_frame=best_f, hide_frame=145,
        )
    else:
        blast_origin = Vector((0.36, 5.72, 0.30))
        su.build_planted_dynamite(
            col_fx, name="FX_Planted_Dynamite",
            loc=blast_origin, rot_deg=(18.0, -8.0, 12.0),
            show_frame=78, hide_frame=145,
        )

    # Find exact pickaxe head world position at BOTH seamless impact frames (f=15..28 and f=44..54)!
    pick_mesh = bpy.data.objects.get("picke_dirty_01")
    hit_frames = []
    for search_start, search_end in [(15, 29), (44, 54)]:
        hf = search_start
        max_y = -1e9
        best_p = Vector((0.18, 5.78, 1.40))
        if pick_mesh:
            for cf in range(search_start, search_end + 1):
                scene.frame_set(cf)
                deps = bpy.context.evaluated_depsgraph_get()
                pe = pick_mesh.evaluated_get(deps)
                for v in pe.data.vertices:
                    w = pe.matrix_world @ v.co
                    if w.y > max_y:
                        max_y = w.y
                        hf = cf
                        best_p = w.copy()
        hit_frames.append((hf, best_p))
        print(f"  [PICKAXE IMPACT] f={hf}, tip_pos={tuple(round(v,2) for v in best_p)}")

    # 2. PURPLE Ebonstone Mineral Spark Bursts & Violet Impact Flash (NO yellow light on pickaxe strikes!)
    for idx, (hf, tip_pos) in enumerate(hit_frames, start=1):
        su.spawn_spark_burst(
            col_fx, f"FX_PurpleHit{idx}",
            origin=(tip_pos.x, min(tip_pos.y, 5.76), max(0.85, tip_pos.z)),
            hit_frame=hf, count=24,
            dir_vec=(-0.25, -1.0, 0.35), spread=1.0, speed=4.8, life_frames=14,
            seed=200 + idx,
            spark_color=(0.72, 0.24, 1.0),
            flash_color=(0.65, 0.18, 1.0),
            flash_energy=360.0,
            mat_name="FX_PurpleEbonSpark_Mat",
        )

    # 3. Detonation Fireball, Flash Light, Flying Ebonstone Chunks & Lamp Flicker at f=145!
    su.build_blast_explosion(
        col_fx, "FX_EbonBlast", origin=(blast_origin.x, blast_origin.y + 0.08, max(0.70, blast_origin.z + 0.32)),
        blast_frame=145, duration=14, debris_count=28, seed=303,
    )
    su.animate_mine_lamp_flicker(frame_start=145, frame_end=165, drop_prob=0.45, seed=17)

    # 4. First-Person MINECAM-07 Rig (Dual 16:9 + 9:16)
    #    - f=1..78: 3/4 left-rear view clearly showing continuous overhead pickaxe swings, purple sparks,
    #      physical pickaxe drop onto wet mud, and right-hand dynamite press onto rock!
    #    - f=98..134: Cameraman retreats straight down tunnel, then ducks into Left Blast Alcove behind Lao Zhou
    #      with a clean unobstructed sightline past the alcove corner straight to the sizzling dynamite & blast!
    rig, cam_16, cam_9, cam_lamp = su.create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=240.0)
    cam_kfs = [
        (1,   (-1.02,  2.38, 1.50), ( 0.18, 5.25, 1.42),  0.0),   # 0:00 3/4 left-rear view of continuous 2-strike smash
        (54,  (-1.04,  2.28, 1.48), ( 0.15, 5.15, 1.32),  0.6),   # React to 2nd purple spark clang & pickaxe release
        (78,  (-1.08,  2.05, 1.38), ( 0.24, 5.45, 0.58), -0.8),   # Watch Lao Zhou kneeling & pressing red dynamite onto rock
        (104, (-1.18,  0.70, 1.42), (-0.05, 4.40, 1.05), -1.8),   # Backing down tunnel toward alcove entrance
        (118, (-1.85, -0.18, 1.34), (-0.42, 2.35, 1.02), -2.2),   # Already inside open alcove doorway giving Lao Zhou plenty of room!
        (134, (-1.96, -0.30, 1.28), (-0.25, 4.85, 0.85), -2.0),   # Sheltered beside Lao Zhou inside Left Alcove!
        (144, (-1.94, -0.28, 1.26), (blast_origin.x, blast_origin.y, max(0.50, blast_origin.z + 0.22)), -1.8),
        (149, (-2.12, -0.42, 1.16), (-0.08, 5.45, 1.02), -6.5),   # Flinching back from blinding blast wave!
        (165, (-1.88, -0.24, 1.28), ( 0.02, 6.80, 0.98), -1.2),   # Peeking back out into newly blasted purple breach!
    ]
    h1_f = hit_frames[0][0]
    h2_f = hit_frames[1][0]
    shake_windows = [
        (h1_f, h1_f + 5,  0.015, 0.9, 14.0),   # Purple clang 1 micro-jolt
        (h2_f, h2_f + 5,  0.018, 1.1, 14.0),   # Purple clang 2 micro-jolt
        (100,  132,       0.024, 1.4,  4.8),   # Backing up fast into alcove footsteps
        (145,  165,       0.110, 5.8, 18.0),   # VIOLENT BLAST SHOCKWAVE SHAKE!
    ]
    su.keyframe_cam_track(rig, cam_kfs, 1, 165, breath_amp=0.011, breath_freq=0.38, shake_windows=shake_windows, seed=101)

    su.configure_shot_viewport(scene)
    scene.frame_set(h1_f)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Verify head height (must be STANDING upright >1.35m before translating!) & facing direction across rise->run!
    for cf in (92, 96, 100, 104, 108, 115, 123, 132):
        scene.frame_set(cf)
        deps = bpy.context.evaluated_depsgraph_get()
        ae = arm.evaluated_get(deps)
        hb = ae.pose.bones.get("mixamorig:Head")
        hm = ae.matrix_world @ hb.matrix
        fwd = (hm.to_3x3() @ Vector((0, 0, 1))).normalized()
        loc = ae.matrix_world.translation
        print(f"  [RUN CHECK] f={cf:3d} loc=({loc.x:+.2f},{loc.y:+.2f}) headZ={hm.translation.z:.2f}m head_fwd=({fwd.x:+.2f},{fwd.y:+.2f})")

    check_fs = [95, 100, 104, 108]
    su.render_check_frames(scene, check_fs, prefix="s01_v7")
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 01 (QA V7) Complete! ===")


if __name__ == "__main__":
    main()
