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


def spawn_drifting_corruption_spores(col_fx, frame_start=1, frame_end=270, count=18, seed=707):
    """Delicate tiny moody deep-violet corruption spore motes rising gently out of the creeping wall cracks."""
    rng = random.Random(seed)
    mat_sp = su.make_emissive_mat(
        "S07_CorruptionSpore_Mat",
        (0.32, 0.06, 0.72, 1.0), (0.48, 0.10, 0.92, 1.0), 2.1, roughness=0.25,
    )
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.007, location=(0, 0, -5))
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


def spawn_3d_creeping_corruption_tendrils(col_fx, frame_start=1, frame_end=165, seed=712):
    """
    Tier 2 Visual Fix (aligned with ref_06_s07_corruption_spread_ending.jpg!):
    Build 16 actual 3D branching, dark-indigo bioluminescent corruption root veins visibly crawling
    across the damp rock wall, ceiling arch, and muddy ground right inside the fallen hard hat's headlamp beam!
    """
    rng = random.Random(seed)
    mat_vein = bpy.data.materials.new("S07_3D_CorruptionVein_Mat")
    nt = mat_vein.node_tree
    bsdf = su.find_node(nt, 'BSDF_PRINCIPLED')
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.09, 0.02, 0.20, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.24
        bsdf.inputs["Emission Color"].default_value = (0.58, 0.14, 1.0, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.8
        for f in range(1, frame_end + 1, 6):
            t = f / 30.0
            em_v = (2.1 + 1.5 * (f / float(frame_end))) * (0.85 + 0.15 * math.sin(t * 3.1))
            if f >= frame_end - 6:
                em_v = 0.0
            bsdf.inputs["Emission Strength"].default_value = em_v
            bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=f)

    # Epicenter on the damp left/forward rock wall directly illuminated by the fallen helmet's headlamp beam!
    # (Remember camera at (0.30, -13.10, 0.14) looks toward -Y down the tunnel; +X is LEFT rock wall, -X is RIGHT rock wall!)
    origins = [
        Vector(( 1.62, -15.6, 0.72)),
        Vector(( 1.58, -16.8, 1.05)),
        Vector(( 1.55, -14.8, 0.38)),
        Vector((-1.55, -16.2, 0.88)),
        Vector(( 0.85, -15.2, 0.06)),
    ]

    for idx in range(16):
        orig = origins[idx % len(origins)]
        is_floor = (idx % len(origins) == 4)
        is_right = (idx % len(origins) == 3)
        cd = bpy.data.curves.new(f"FX_S07_CorruptTendril_{idx:02d}_C", type='CURVE')
        cd.dimensions = '3D'
        cd.bevel_depth = rng.uniform(0.014, 0.028)
        cd.bevel_resolution = 3
        cd.resolution_u = 8

        spl = cd.splines.new('POLY')
        n_pts = 8
        spl.points.add(n_pts - 1)
        cur = orig.copy()
        ang_y = rng.uniform(-1.0, 1.0)
        ang_z = rng.uniform(-0.8, 1.1) if not is_floor else 0.0
        for pi in range(n_pts):
            spl.points[pi].co = (cur.x, cur.y, cur.z, 1.0)
            spl.points[pi].radius = max(0.18, 1.15 - (pi / float(n_pts)) * 0.92)
            step_len = rng.uniform(0.28, 0.48)
            if is_floor:
                cur = cur + Vector((rng.uniform(-0.32, 0.14), rng.uniform(-0.36, 0.18), 0.0))
                cur.z = 0.03 + rng.uniform(0.0, 0.03)
            else:
                dy = (ang_y + rng.uniform(-0.45, 0.45)) * step_len
                dz = (ang_z + rng.uniform(-0.40, 0.45)) * step_len
                cur = cur + Vector((rng.uniform(-0.08, 0.06) * (-1 if not is_right else 1), dy, dz))
                cur.z = max(0.06, min(2.45, cur.z))
                cur.x = max(-1.72, min(1.72, cur.x))

        # Animate curve bevel_factor_end growing organically across frames 1..155 so audience WATCHES corruption crawl!
        f_grow0 = rng.randint(1, 28)
        f_grow1 = rng.randint(105, frame_end - 8)
        cd.bevel_factor_end = 0.08
        cd.keyframe_insert(data_path="bevel_factor_end", frame=1)
        cd.bevel_factor_end = 0.12
        cd.keyframe_insert(data_path="bevel_factor_end", frame=f_grow0)
        cd.bevel_factor_end = 1.0
        cd.keyframe_insert(data_path="bevel_factor_end", frame=f_grow1)

        obj = bpy.data.objects.new(f"FX_S07_CorruptTendril_{idx:02d}", cd)
        obj.data.materials.append(mat_vein)
        if hasattr(obj, "visible_shadow"):
            obj.visible_shadow = False
        col_fx.objects.link(obj)


def build_finale_signal_glitch_veil(col_fx, cam_16, frame_end=165):
    """
    Damaged-camera contact-drop flickering (`有点闪`) tightened to 5.5s (165f) with ZERO dead pitch-black tail,
    escalating into erratic sputters at `f=142..158` -> crisp black signal flatline (`f=159..165`)!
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
    pl.location = (0.0, 0.0, -0.06)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False

    dips = {
        1: 0.0,
        24: 0.65, 25: 0.18, 26: 0.0,
        62: 0.70, 63: 0.0,
        104: 0.72, 105: 0.20, 106: 0.0,
        142: 0.80, 143: 0.15, 144: 0.0,
        149: 0.88, 150: 0.35, 151: 0.0,
        154: 0.92, 155: 0.25, 156: 0.94, 157: 0.50,
    }
    for f in range(1, frame_end + 1):
        val = 1.0 if f >= 159 else dips.get(f, 0.0)
        mix.inputs["Fac"].default_value = val
        mix.inputs["Fac"].keyframe_insert(data_path="default_value", frame=f)
    return pl


def main():
    print("=== Building Shot 07 (Tier 2 Punchy 5.5s): S07 摔地闪烁残镜 + 活体暗紫腐化蔓延至断讯 (Frames 1..165 @ 30fps) ===")
    bpy.ops.wm.open_mainfile(filepath=S06_BLEND)
    scene = bpy.context.scene

    rig, end_cam_loc, end_cam_rot, hat_root = freeze_s06_end_and_clean(scene)
    cam_16 = bpy.data.objects["MINECAM_07_16x9"]
    col_fx = su.ensure_col("06_Shot_FX_Props")

    F_END = 165
    scene.frame_start = 1
    scene.frame_end = F_END

    # 1. Vivid, Unmistakable Crawling Purple Corruption Veins (`0.38` -> `1.55`) across wet rock & mud floor!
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
                (1,   0.38),
                (25,  0.58),
                (65,  0.92),
                (110, 1.28),
                (152, 1.52),
                (F_END, 1.55),
            ]:
                prog_n.outputs[0].default_value = pv
                prog_n.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        em_node = nt.nodes.get("Corruption_Vein_EmissionScale")
        if em_node is None:
            for node in nt.nodes:
                if node.type == 'MATH' and node.operation == 'MULTIPLY' and abs(node.inputs[1].default_value - 0.75) < 0.25:
                    em_node = node
                    break
        if em_node:
            for f in range(1, F_END + 1, 5):
                t = f / 30.0
                pulse = (1.35 + 1.85 * (f / float(F_END))) * (0.86 + 0.14 * math.sin(t * 2.8))
                if f >= 159:
                    pulse = 0.0
                em_node.inputs[1].default_value = pulse
                em_node.inputs[1].keyframe_insert(data_path="default_value", frame=f)

    # Clear localized violet glow near the creeping rock-wall corruption epicenter (readable on mobile like ref_06!)
    ld_amb = bpy.data.lights.new("S07_CorruptionAmbient", type='POINT')
    ld_amb.color = (0.48, 0.12, 0.96)
    ld_amb.shadow_soft_size = 1.1
    ld_amb.use_shadow = False
    lo_amb = bpy.data.objects.new("S07_CorruptionAmbient", ld_amb)
    col_fx.objects.link(lo_amb)
    lo_amb.location = (0.85, -15.6, 0.95)
    for f, en in [(1, 14.0), (45, 34.0), (110, 58.0), (154, 68.0), (159, 0.0)]:
        ld_amb.energy = en
        ld_amb.keyframe_insert(data_path="energy", frame=f)

    dust_mat = bpy.data.materials.get("Mine_DustHaze_Mat")
    if dust_mat and dust_mat.node_tree:
        if dust_mat.node_tree.animation_data:
            dust_mat.node_tree.animation_data_clear()
        vol_n = su.find_node(dust_mat.node_tree, 'VOLUME_SCATTER')
        if vol_n:
            vol_n.inputs["Density"].default_value = 0.018

    # 2. Bright, legible flickering headlamps illuminating cracked helmet + wet mud + creeping corruption wall!
    cam_lamp = bpy.data.objects.get("Cam_Headlamp_Spot")
    hat_lamp = bpy.data.objects.get("FX_Fallen_HardHat_Headlamp_Spot")
    rng_fl = random.Random(777)

    cam_dip_fs = {24, 62, 104, 142, 149, 154, 156}
    hat_dip_fs = {34, 78, 120, 146, 151, 155, 157}

    for f in range(1, F_END + 1):
        if cam_lamp and cam_lamp.type == 'LIGHT':
            if f >= 158:
                ce = 0.0
            elif f == 1:
                ce = 290.0
            elif f in cam_dip_fs:
                ce = 38.0
            elif (f - 1) in cam_dip_fs:
                ce = 390.0
            else:
                ce = rng_fl.uniform(270.0, 340.0) * (1.0 - 0.22 * max(0.0, (f - 125) / 35.0))
            cam_lamp.data.energy = ce
            cam_lamp.data.keyframe_insert(data_path="energy", frame=f)

        if hat_lamp and hat_lamp.type == 'LIGHT':
            if f >= 159:
                he = 0.0
            elif f == 1:
                he = 340.0
            elif f in hat_dip_fs:
                he = 35.0
            elif (f - 1) in hat_dip_fs:
                he = 430.0
            else:
                he = rng_fl.uniform(320.0, 400.0) * (1.0 - 0.25 * max(0.0, (f - 125) / 35.0))
            hat_lamp.data.energy = he
            hat_lamp.data.keyframe_insert(data_path="energy", frame=f)

    su.animate_mine_lamp_flicker(frame_start=1, frame_end=158, drop_prob=0.35, min_mult=0.22, max_mult=1.10, seed=709)

    # 3. Fallen Camera Rig + Subtle Distant Rumble (`f=115..140`)!
    rng_cam = random.Random(702)
    for f in range(1, F_END + 1):
        loc = end_cam_loc.copy()
        rot = end_cam_rot.copy()
        if 115 <= f <= 140:
            env = math.sin(((f - 115) / 25.0) * math.pi)
            t = f / 30.0
            loc.x += math.sin(t * 78.0) * 0.0045 * env
            loc.z += math.cos(t * 86.0) * 0.0035 * env
            rot.x += math.radians(math.sin(t * 64.0) * 0.42 * env)
            rot.y += math.radians(math.cos(t * 72.0) * 0.55 * env)
        elif f in cam_dip_fs:
            rot.y += math.radians(rng_cam.uniform(-0.35, 0.35))
        rig.location = loc
        rig.rotation_euler = rot
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)

    # 4. Drifting Spore Motes & Crisp Glitch Flatline (built-in rock shader veins render photorealistically without flat 3D tubes!)
    spawn_drifting_corruption_spores(col_fx, frame_start=1, frame_end=F_END, count=28, seed=707)
    build_finale_signal_glitch_veil(col_fx, cam_16, frame_end=F_END)

    su.configure_shot_viewport(scene)
    scene.frame_set(110)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[SAVED] {OUT_BLEND}")

    check_fs = [110, 162]
    su.render_check_frames(scene, check_fs, prefix="s07_t2")
    scene.frame_set(1)
    su.configure_shot_viewport(scene)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("=== Shot 07 (Tier 2 5.5s Vivid Corruption) Complete! ===")


if __name__ == "__main__":
    main()
