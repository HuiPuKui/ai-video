#!/usr/bin/env python3
"""
Shot 07 Builder: S07 — 摔地闪烁残镜 + 暗紫腐化吞噬蔓延至断讯（0:46.9–0:55.9 / 270 frames = 9.0s @ 30fps）
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

100% Pixel-Exact One-Take Continuation DIRECTLY from `shots/shot06_run_split_blockade.blend` (`f=600` -> `S07 f=1`):
  - Opens `shot06_run_split_blockade.blend` evaluated at `f=600`, freezes all resting props (`FX_Fallen_HardHat`,
    resting indigo `FX_ShadowScale_*`, `FX_Wall2_Smash` debris, exact fallen `MINECAM_07_Rig` tilted pose at
    `(0.30, -13.10, 0.14)`, Roll `+14°`), and strips away off-screen worms/Lao Zhou for a super-lightweight finale!
  - Three chilling atmospheric beats (`Frames 1..270 @ 30fps`):
      1) f=  1.. 90: Exact S06 `f=600` pixel match -> eerie silence after the attack; damaged camera headlamp &
                     cracked yellow hard hat flicker erratically (`有点闪`) as the dark-purple organic corruption
                     veins visibly crawl outward (`Corruption_Spread_Progress: 0.42 -> 0.78`) across the damp left
                     stone wall and down onto the wet muddy rails.
      2) f= 90..205: Unstoppable Terraria Corruption takeover (`0.78 -> 1.38`) — crooked glowing dark-purple tendrils
                     engulf the ceiling arch, swallow the mud right beneath Lao Zhou's cracked yellow hard hat &
                     glowing Shadow Scales, and creep all the way onto the opposite right tunnel wall while faint
                     violet corruption spore motes drift upward through the flickering headlamp beam!
      3) f=205..270: Distant subterranean rumble ripples the fallen lens (`f=208..232`) as corruption overtakes the
                     entire tunnel (`1.38 -> 1.65`), headlamps sputter violently, and the camera suffers one final
                     signal glitch flatline to clean pitch-black (`f=262..270`, ready for 1998 archival end-slate!).
"""

import math
import os
import sys
import random
import bpy
from mathutils import Vector, Euler

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep02_shot_utils as su

S06_BLEND = os.path.join(su.SHOTS_DIR, "shot06_run_split_blockade.blend")
OUT_BLEND = os.path.join(su.SHOTS_DIR, "shot07_corruption_spread.blend")


def freeze_s06_end_and_clean(scene):
    """
    Evaluate Shot 06 at `f=600`, bake resting world transforms for every visible aftermath prop,
    and remove off-screen characters/worms/blast smoke so S07 is 100% pixel-matched to `S06 f=600` & super fast!
    """
    scene.frame_set(600)
    deps = bpy.context.evaluated_depsgraph_get()

    rig = bpy.data.objects["MINECAM_07_Rig"]
    rig_e = rig.evaluated_get(deps)
    end_cam_loc = rig_e.matrix_world.translation.copy()
    end_cam_rot = rig_e.matrix_world.to_euler('XYZ')

    # Freeze fallen hard hat at exact S06 f=600 world pose
    hat_root = bpy.data.objects.get("FX_Fallen_HardHat")
    if hat_root:
        he = hat_root.evaluated_get(deps)
        h_loc = he.location.copy()
        h_rot = he.rotation_euler.copy()
        if hat_root.animation_data:
            hat_root.animation_data_clear()
        hat_root.location = h_loc
        hat_root.rotation_euler = h_rot
        for ch in [hat_root] + list(hat_root.children_recursive):
            if ch.animation_data:
                ch.animation_data_clear()
            ch.hide_viewport = False
            ch.hide_render = False

    # Freeze all resting Shadow Scales & Wall2 breach rocks/splinters at exact f=600 transforms
    keep_prefixes = ("FX_ShadowScale_", "FX_Wall2_Smash_")
    remove_prefixes = (
        "FP_RightHand", "FX_HandHeld_Dynamite", "FX_Flying_Dynamite",
        "FX_S06_MidBodyBlast", "FX_S06_DynBlastSmoke", "FX_BlastCeilingGrit",
        "FX_Wall1_Burrow", "Boss1_", "Boss2_", "Boss_Regen", "FX_DamagedCam_FlickerVeil",
    )
    to_delete = []
    for obj in list(bpy.data.objects):
        if obj.name.startswith(keep_prefixes):
            if "Dust" in obj.name:
                to_delete.append(obj)
                continue
            oe = obj.evaluated_get(deps)
            mw = oe.matrix_world.copy()
            h_ren = oe.hide_render
            if obj.animation_data:
                obj.animation_data_clear()
            obj.matrix_world = mw
            obj.hide_viewport = h_ren
            obj.hide_render = h_ren
        elif obj.name.startswith(remove_prefixes):
            to_delete.append(obj)

    # Remove off-screen worms & Lao Zhou (keeps S07 lean & blazing fast!)
    for cname in ("07_Boss_EaterOfWorlds", "02_Characters_LaoZhou"):
        col = bpy.data.collections.get(cname)
        if col:
            for o in list(col.objects):
                to_delete.append(o)

    for o in set(to_delete):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass

    # Clean up old animation on rig & cameras & lights
    if rig.animation_data:
        rig.animation_data_clear()
    rig.location = end_cam_loc
    rig.rotation_euler = end_cam_rot

    for lo in bpy.data.objects:
        if lo.type == 'LIGHT' and lo.data.animation_data:
            le = lo.evaluated_get(deps)
            e_cur = le.data.energy
            lo.data.animation_data_clear()
            lo.data.energy = e_cur

    return rig, end_cam_loc, end_cam_rot, hat_root


def spawn_drifting_corruption_spores(col_fx, frame_start=1, frame_end=270, count=26, seed=707):
    """Subtle tiny glowing violet corruption spore motes rising gently out of the spreading wall cracks."""
    rng = random.Random(seed)
    mat_sp = su.make_emissive_mat(
        "S07_CorruptionSpore_Mat",
        (0.45, 0.10, 0.92, 1.0), (0.62, 0.16, 1.0, 1.0), 4.8, roughness=0.2,
    )
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.012, location=(0, 0, -5))
    proto = bpy.context.active_object
    me = proto.data
    me.materials.append(mat_sp)
    bpy.data.objects.remove(proto, do_unlink=True)

    for i in range(count):
        sp = bpy.data.objects.new(f"FX_CorruptionSpore_{i:02d}", me)
        col_fx.objects.link(sp)
        if hasattr(sp, "visible_shadow"):
            sp.visible_shadow = False

        # Spawn mostly along the left corrupted rock wall (`X = +0.5..+1.75, Y = -14.0..-18.5`) & rising slowly!
        p0 = Vector((rng.uniform(0.35, 1.72), rng.uniform(-18.2, -13.8), rng.uniform(0.08, 1.45)))
        drift = Vector((rng.uniform(-0.35, 0.10), rng.uniform(-0.25, 0.25), rng.uniform(0.55, 1.35)))
        f_birth = rng.randint(15, 155)
        sc_peak = rng.uniform(0.65, 1.45)

        su.keyframe_vis(sp, 1, False, recursive=False)
        su.keyframe_vis(sp, f_birth, True, recursive=False)

        for f in range(f_birth, frame_end + 1, 12):
            u = (f - f_birth) / max(1.0, float(frame_end - f_birth))
            wob = Vector((math.sin(u * 8.0 + i) * 0.08, math.cos(u * 6.5 + i) * 0.08, 0.0))
            sp.location = p0 + drift * u + wob
            sc = sc_peak * math.sin(min(1.0, u * 3.0) * math.pi * 0.5)
            sp.scale = (sc, sc, sc)
            sp.keyframe_insert(data_path="location", frame=f)
            sp.keyframe_insert(data_path="scale", frame=f)


def build_finale_signal_glitch_veil(col_fx, cam_16, frame_end=270):
    """
    Damaged-camera contact-drop flickering (`有点闪`) throughout the 9s finale, escalating into erratic sputters
    at `f=236..260` and culminating in a clean pitch-black signal flatline (`f=262..270`)!
    """
    mat = bpy.data.materials.new("S07_SignalGlitchVeil_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    dark = nt.nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = (0.008, 0.004, 0.014, 1.0)
    dark.inputs["Strength"].default_value = 0.02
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
    pl.name = "FX_S07_SignalGlitchVeil"
    pl.scale = (0.24, 0.16, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(mat)
    su.link_exclusive(pl, col_fx)
    pl.parent = cam_16
    # Place at `-0.06m` (right past `clip_start=0.04m`, strictly IN FRONT of nearby wooden rail sleepers!)
    pl.location = (0.0, 0.0, -0.06)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    # Deliberately sparse, punchy contact-flicker drops so the spreading corruption is crystal clear,
    # then accelerating violent sputters (`f=236..261`) -> total flatline black (`f=262..270`)!
    dips = {
        1: 0.0,
        24: 0.72, 25: 0.20, 26: 0.0,
        58: 0.65, 59: 0.0,
        96: 0.78, 97: 0.30, 98: 0.0,
        134: 0.55, 135: 0.0,
        172: 0.80, 173: 0.25, 174: 0.0,
        214: 0.74, 215: 0.15, 216: 0.0,
        # Final dying sputter before total signal loss!
        238: 0.85, 239: 0.10, 240: 0.0,
        245: 0.90, 246: 0.45, 247: 0.0,
        251: 0.92, 252: 0.82, 253: 0.18, 254: 0.0,
        257: 0.95, 258: 0.35, 259: 0.92, 260: 0.55,
    }
    for f in range(1, frame_end + 1):
        if f >= 262:
            val = 1.0
        else:
            val = dips.get(f, 0.0)
        mix.inputs["Fac"].default_value = val
        mix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=f)
    return pl


def main():
    print("=== Building Shot 07: S07 摔地闪烁残镜 + 暗紫腐化蔓延至断讯 (Frames 1..270 / 9.0s @ 30fps) ===")
    bpy.ops.wm.open_mainfile(filepath=S06_BLEND)
    scene = bpy.context.scene

    rig, end_cam_loc, end_cam_rot, hat_root = freeze_s06_end_and_clean(scene)
    cam_16 = bpy.data.objects["MINECAM_07_16x9"]
    col_fx = su.ensure_col("06_Shot_FX_Props")

    scene.frame_start = 1
    scene.frame_end = 270

    # 1. Animate Organic Dark-Purple Corruption Vein Spread SEAMLESSLY continuing from `S06 f=600` (`0.42` -> `1.65`)!
    #    - `0.42` (`f=1`): EXACT S06 f=600 starting state (left rock wall veins!)
    #    - `0.78` (`f=85`): Tendrils crawl over timber ceiling arch & down mud floor toward cracked yellow hard hat!
    #    - `1.28` (`f=175`): Devours floor under hard hat & Shadow Scales, creeping onto opposite right rock wall!
    #    - `1.68` (`f=260`): Entire mine tunnel engulfed in living dark-purple Terraria Corruption!
    for mname in ("Mine_WetRock_Mat", "Mine_MudGravel_Mat"):
        mat_c = bpy.data.materials.get(mname)
        if not mat_c or not mat_c.node_tree:
            continue
        nt = mat_c.node_tree
        if nt.animation_data:
            nt.animation_data_clear()
        prog_n = nt.nodes.get("Corruption_Spread_Progress")
        if prog_n:
            for f, pv in [
                (1,   0.42),
                (25,  0.48),
                (85,  0.76),
                (145, 1.12),
                (205, 1.44),
                (255, 1.68),
                (270, 1.72),
            ]:
                prog_n.outputs[0].default_value = pv
                prog_n.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        # Add slow organic breathing pulse on the glowing purple crack veins (`0.85 <-> 1.25`)!
        for node in nt.nodes:
            if node.type == 'MATH' and node.operation == 'MULTIPLY' and abs(node.inputs[1].default_value - 0.85) < 0.05:
                for f in range(1, 271, 6):
                    t = f / 30.0
                    pulse = 0.85 + 0.35 * (0.5 + 0.5 * math.sin(t * 2.4))
                    # Slightly fade out on final black flatline
                    if f >= 262:
                        pulse = 0.0
                    node.inputs[1].default_value = pulse
                    node.inputs[1].keyframe_insert(data_path="default_value", frame=f)
                break

    # Subtle creeping purple ambient light rising as the entire tunnel shifts into Corruption biome (0W at f=1!)
    ld_amb = bpy.data.lights.new("S07_CorruptionAmbient", type='POINT')
    ld_amb.color = (0.48, 0.12, 0.92)
    ld_amb.shadow_soft_size = 1.8
    ld_amb.use_shadow = False
    lo_amb = bpy.data.objects.new("S07_CorruptionAmbient", ld_amb)
    col_fx.objects.link(lo_amb)
    lo_amb.location = (0.2, -16.0, 1.25)
    for f, en in [(1, 0.0), (60, 18.0), (150, 52.0), (235, 78.0), (262, 0.0)]:
        ld_amb.energy = en
        ld_amb.keyframe_insert(data_path="energy", frame=f)

    # Keep `Mine_DustHaze_Mat` subtle and eerie matching S06 end (`0.015`)
    dust_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if dust_mat and dust_mat.node_tree:
        if dust_mat.node_tree.animation_data:
            dust_mat.node_tree.animation_data_clear()
        vol_n = su.find_node(dust_mat.node_tree, 'VOLUME_SCATTER')
        if vol_n:
            vol_n.inputs["Density"].default_value = 0.016

    # 2. Erratic Damaged-Headlamp Flickering on BOTH Fallen Camera Headlamp AND Cracked Hard Hat Headlamp!
    cam_lamp = bpy.data.objects.get("Cam_Headlamp_Spot")
    hat_lamp = bpy.data.objects.get("FX_Fallen_HardHat_Headlamp_Spot")
    rng_fl = random.Random(777)

    # Exact flicker frames synchronized with `FX_S07_SignalGlitchVeil` dips!
    cam_dip_fs = {24, 58, 96, 134, 172, 214, 238, 245, 251, 252, 257, 259}
    hat_dip_fs = {32, 74, 118, 162, 202, 234, 244, 248, 254, 258, 260}

    for f in range(1, 271):
        if cam_lamp and cam_lamp.type == 'LIGHT':
            if f >= 261:
                ce = 0.0
            elif f == 1:
                ce = 250.0  # Exact smooth match to S06 f=600!
            elif f in cam_dip_fs:
                ce = 22.0
            elif (f - 1) in cam_dip_fs:
                ce = 340.0  # Brief voltage recovery spike!
            else:
                ce = rng_fl.uniform(210.0, 290.0) * (1.0 - 0.30 * max(0.0, (f - 210) / 50.0))
            cam_lamp.data.energy = ce
            cam_lamp.data.keyframe_insert(data_path="energy", frame=f)

        if hat_lamp and hat_lamp.type == 'LIGHT':
            if f >= 262:
                he = 0.0
            elif f == 1:
                he = 230.0  # Exact match to S06 f=600!
            elif f in hat_dip_fs:
                he = 18.0
            elif (f - 1) in hat_dip_fs:
                he = 290.0
            else:
                he = rng_fl.uniform(195.0, 255.0) * (1.0 - 0.35 * max(0.0, (f - 215) / 48.0))
            hat_lamp.data.energy = he
            hat_lamp.data.keyframe_insert(data_path="energy", frame=f)

    # Distant tunnel cage lamps also slowly flicker & die as Corruption consumes the mine!
    su.animate_mine_lamp_flicker(frame_start=1, frame_end=260, drop_prob=0.38, min_mult=0.15, max_mult=1.05, seed=709)

    # 3. Fallen Camera Rig: Rock-Steady Tilted Mud Pose (`f=1` exact S06 `f=600`) + Subtle Distant Rumble (`f=208..234`)!
    rng_cam = random.Random(702)
    for f in range(1, 271):
        loc = end_cam_loc.copy()
        rot = end_cam_rot.copy()
        # Subtle distant deep subterranean Boss rumble (`f=208..234`) reminding audience it's STILL down there!
        if 208 <= f <= 234:
            env = math.sin(((f - 208) / 26.0) * math.pi)
            t = f / 30.0
            loc.x += math.sin(t * 78.0) * 0.0045 * env
            loc.z += math.cos(t * 86.0) * 0.0035 * env
            rot.x += math.radians(math.sin(t * 64.0) * 0.42 * env)
            rot.y += math.radians(math.cos(t * 72.0) * 0.55 * env)
        elif f in cam_dip_fs:
            # Tiny electrical glitch twitch on signal stutter
            rot.y += math.radians(rng_cam.uniform(-0.35, 0.35))
        rig.location = loc
        rig.rotation_euler = rot
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)

    # 4. Rising Drifting Corruption Spore Motes & Damaged-Camera Contact-Glitch Veil -> Final Black Flatline!
    spawn_drifting_corruption_spores(col_fx, frame_start=1, frame_end=270, count=26, seed=707)
    build_finale_signal_glitch_veil(col_fx, cam_16, frame_end=270)

    su.configure_shot_viewport(scene)
    scene.frame_set(145)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    # Quick verify clean pitch-black signal flatline at f=268!
    check_fs = [268]
    su.render_check_frames(scene, check_fs, prefix="s07_v2")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 07 (V2) Complete! ===")


if __name__ == "__main__":
    main()
