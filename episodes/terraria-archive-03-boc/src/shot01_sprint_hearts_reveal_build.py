"""
EP03 Shot 01 — 《惨叫追声 → T字矿道冲刺 → 右转案发地 → 抬头20眼+大脑 → 防跳出戴夫警示黄卡 → 破冰扑脸》
Timeline: 0:00.0 – 0:06.2 (Frames 1..186 @ 30fps) — ZERO rewind, ZERO black card, ZERO blur!

Open-Ended Abyssal T-Shaped Crimson Cavern (master_crimson_cavern_v1.blend):
  - Bottom Stem (Y = +3.2 -> -35m): Shot 01 sprint start, extends endlessly back into pitch black
  - Left Wing   (X = 0 -> -33m): Endless dark left drift + North-wall industrial steel elevator bay ("副井马头门")
  - Right Wing  (X = 0 -> +33m): Wider/taller Boss Crime Scene Chamber (H=8.2m), then narrows back into pitch black

Blocking Beats:
  - f=1..48    (0.0–1.6s): 0.0s direct sprint UP T-stem behind Lao Chen (`异常封控`), orange-red flash from RIGHT.
  - f=48..76   (1.6–2.5s): Sharp RIGHT turn (+X) at T-junction into Crime Scene Chamber.
  - f=76..105  (2.5–3.5s): Hard brake! Unobstructed crime scene (3rd Heart, glowing yellow hard hat, hammer, Undertaker, dark abyss).
  - f=105..148 (3.5–4.9s): Full upward tilt into 8.2m vault -> 20 staring golden-amber Creepers + ghostly P1 Brain!
  - f=149..181 (4.9–6.0s): Snappy 1.07s Anti-Drop-Off Dave-the-Diver 3D Yellow Freeze Card (`克苏鲁之脑` / `阶段 1/2 · 20 只飞眼怪正在扑来 ▶`
                           + live `● REC 01:42:05 ▶ 封控交战中`), real 3D bullet-time parallax creep, AND at f=174..180
                           the 20 Creepers BREAK THE FREEZE lunging toward camera so ZERO viewers think the video ended!
  - f=182..186 (6.0–6.2s): 2-frame VHS tear shatters straight back into live crimson cavern mid-lunge -> seamless cut to S02!

Output:
  - episodes/terraria-archive-03-boc/shots/shot01_sprint_hearts_reveal.blend
  - episodes/terraria-archive-03-boc/previews/shot01_rough_preview.gif (when --preview passed)
"""

import math
import os
import sys
import bpy

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep03_shot_utils as u

OUT_SHOT01_BLEND = os.path.join(u.SHOTS_DIR, "shot01_sprint_hearts_reveal.blend")
OUT_SHOT01_GIF = os.path.join(u.PREVIEWS_DIR, "shot01_rough_preview.gif")
CARD_TEX_DIR = os.path.join(u.EP_DIR, "assets", "props", "boss_card")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def eval_catmull_path(keys, fr):
    """Smooth piecewise Catmull-Rom interpolation over (frame, (x, y, z)) keyframes."""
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


def set_vis_const(obj, frame, visible):
    """Keyframe viewport & render visibility with CONSTANT interpolation (instant 1-frame snap!)."""
    obj.hide_viewport = not visible
    obj.hide_render = not visible
    obj.keyframe_insert(data_path="hide_viewport", frame=frame)
    obj.keyframe_insert(data_path="hide_render", frame=frame)
    if obj.animation_data and obj.animation_data.action:
        act = obj.animation_data.action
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


def make_packed_emission_mat(name, img_path, strength=1.2, use_alpha=False):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(img_path, check_existing=True)
    try:
        img.pack()
    except Exception:
        pass
    tex.image = img
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    if use_alpha:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_flash_mat(name):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.92, 0.42, 1.0)
    em.inputs["Strength"].default_value = 3.5
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.name = "FlashMix"
    mix.inputs["Fac"].default_value = 0.0
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat, mix


def add_cam_plane(name, col, parent_cam, dist, lens_mm, mat, scale_mult=1.0):
    """Create a 16:9 plane strictly filling `parent_cam`'s view frustum at local `-Z = dist`."""
    w = dist * (36.0 / lens_mm) * scale_mult
    h = w * (9.0 / 16.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    pl = bpy.context.active_object
    pl.name = name
    pl.scale = (w, h, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(mat)
    for c in list(pl.users_collection):
        c.objects.unlink(pl)
    col.objects.link(pl)
    pl.parent = parent_cam
    pl.location = (0.0, 0.0, -dist)
    pl.rotation_euler = (0.0, 0.0, 0.0)
    if hasattr(pl, "visible_shadow"):
        pl.visible_shadow = False
    return pl


def build_shot01(render_preview=False, extra_kf_dir=None):
    # 1. Load Open-Ended T-Shaped Crimson Cavern master environment (packed 2K PBR intact!)
    scene = u.load_env_base(u.ENV_CAVERN_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=186, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("05_Shot01_Camera_And_Blocking")
    col_card = bpy.data.collections.new("06_Shot01_DaveYellowCard_FX")
    scene.collection.children.link(col_shot)
    scene.collection.children.link(col_card)

    # 2. Append Lao Chen V2 + S01 Mixamo pure optical mocap actions (0 hand weapons visible, 0 ichor glow yet)
    s01_actions = [
        "EP03_01a_S01_Fast_Run",
        "EP03_01b_S01_Point_Call_Ahead",
        "EP03_02a_S01_Run_To_Stop",
        "EP03_02b_S01_LookDown_Headlamp",
        "EP03_03_S01_Terrified_20Eyes",
    ]
    arm, _, acts = u.append_laochen_with_actions(s01_actions, ichor_glow=0.0)

    # Dual-track NLA: Sprint side-by-side (1..66) -> Brake (60..82) -> Still look-down at helmet (78..106) -> Freeze/recoil up (106..186)
    # Slow strip playback on LookDown/Terrified (scale=1.6) eliminates exaggerated panting body heave (fatigue carried by audio!)
    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_01a_S01_Fast_Run"],          "start": 1,   "end": 66,  "repeat": 4.1, "blend_in": 0.0},
        {"action": acts["EP03_02a_S01_Run_To_Stop"],       "start": 60,  "end": 82,  "repeat": 1.0, "blend_in": 6.0},
        {"action": acts["EP03_02b_S01_LookDown_Headlamp"], "start": 78,  "end": 108, "act_start": 16.0, "act_end": 34.0, "blend_in": 6.0},
        {"action": acts["EP03_03_S01_Terrified_20Eyes"],   "start": 106, "end": 186, "act_start": 20.0, "act_end": 52.0, "blend_in": 5.0},
    ])

    # Staggered side-by-side sprint (~1.6m ahead & ~0.60m left of POV):
    # Lao Chen occupies the LEFT THIRD of the screen so his FULL `异常封控` back stencil is 100% readable while keeping
    # the right 65% of the corridor wide open!
    lc_keys = [
        (1,   (-0.24, -9.40, 0.0), 180.0),
        (22,  (-0.24, -4.70, 0.0), 180.0),
        (42,  (-0.18,  0.00, 0.0), 174.0),
        (52,  ( 0.62,  2.65, 0.0), 124.0),
        (64,  ( 3.15,  3.85, 0.0),  88.0),
        (76,  ( 5.05,  4.12, 0.0),  72.0),
        (82,  ( 5.38,  4.22, 0.0),  52.0),
        (106, ( 5.38,  4.22, 0.0),  52.0),
        (116, ( 5.28,  4.22, 0.0),  78.0),  # Sharp head/body turn up toward 20 eyes!
        (186, ( 5.20,  4.18, 0.0),  78.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 3. Append Phase 1 Brain of Cthulhu + 20 Animated Creepers Swarm from boc_showcase.blend
    boc_anchor, col_boc, _ = u.append_boc_collection("05_Boss_Swarm_Formation", "S01_BoC_Swarm_Anchor")
    # High in 8.2m Boss Chamber vault (Z=5.20m) -> breaks freeze at f=174..186 lunging straight down toward camera!
    boc_anchor.rotation_euler = (math.radians(16.0), 0.0, math.radians(-98.0))
    boc_anchor.scale = (0.88, 0.88, 0.88)
    for fr, loc in [
        (1,   (8.75, 3.65, 5.20)),
        (173, (8.75, 3.65, 5.20)),
        (180, (7.65, 3.35, 4.35)),  # Breaks bullet-time freeze BEFORE card exits!
        (186, (6.45, 3.00, 3.35)),  # Full live cavern lunge straight into Shot 02!
    ]:
        boc_anchor.location = loc
        boc_anchor.keyframe_insert(data_path="location", frame=fr)

    # Phase 1 Brain alpha: ghostly translucent in dark cave (0.58), pops crisp (0.94) on yellow poster, snaps back (0.56) on unfreeze!
    boss_rig = bpy.data.objects.get("BoC_SwarmBoss_P1_Rig")
    if boss_rig:
        u.set_boc_object_alpha(boss_rig, 0.08, frame=1)
        u.set_boc_object_alpha(boss_rig, 0.14, frame=105)
        u.set_boc_object_alpha(boss_rig, 0.56, frame=118)
        u.set_boc_object_alpha(boss_rig, 0.58, frame=148)
        u.set_boc_object_alpha(boss_rig, 1.00, frame=149)
        u.set_boc_object_alpha(boss_rig, 1.00, frame=181)
        u.set_boc_object_alpha(boss_rig, 0.56, frame=182)
        u.set_boc_object_alpha(boss_rig, 0.58, frame=186)

    # Eerie crimson-amber vault rim light for live dark cavern reveal & post-card lunge
    ld_v = bpy.data.lights.new("S01_Vault_BossRimLight", type="POINT")
    ld_v.color = (1.0, 0.30, 0.12)
    ld_v.shadow_soft_size = 0.85
    lv = bpy.data.objects.new("S01_Vault_BossRimLight", ld_v)
    col_shot.objects.link(lv)
    lv.location = (7.25, 3.55, 5.55)
    for fr, en in [(1, 0.0), (105, 25.0), (115, 290.0), (148, 320.0), (186, 340.0)]:
        ld_v.energy = en
        ld_v.keyframe_insert(data_path="energy", frame=fr)

    # Animate initial 0.0–0.5s orange-red blast flash spilling from RIGHT around the T-junction corner!
    tj_light = bpy.data.objects.get("Lit_TJunction_RightSpill")
    if tj_light and tj_light.type == "LIGHT":
        for fr, en in [(1, 460.0), (5, 620.0), (14, 180.0), (26, 120.0), (186, 115.0)]:
            tj_light.data.energy = en
            tj_light.data.keyframe_insert(data_path="energy", frame=fr)
    h3_light = bpy.data.objects.get("S01_Alcove03_FreshShatteredHeart_SporeLight")
    if h3_light and h3_light.type == "LIGHT":
        for fr, en in [(1, 360.0), (5, 480.0), (16, 120.0), (30, 80.0), (186, 75.0)]:
            h3_light.data.energy = en
            h3_light.data.keyframe_insert(data_path="energy", frame=fr)

    # 4. Create CONTAIN-03 POV Camera + Cool-White Headlamp + Smooth Aim Target + Left Handheld Bio-Scanner!
    lens_mm = 26.0
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=lens_mm, lamp_energy=360.0, lamp_spot_deg=64.0)
    scanner_root, scanner_led_mat = u.create_pov_left_scanner(col_shot, cam)
    scanner_root.scale = (0.84, 0.84, 0.84)
    scanner_objs = {scanner_root} | set(scanner_root.children_recursive)

    # Lock ALL 20 Creepers' golden-amber pupils directly onto CONTAIN-03 POV camera!
    retargeted = 0
    for obj in col_boc.all_objects:
        for con in list(obj.constraints):
            if con.type in {"TRACK_TO", "DAMPED_TRACK"}:
                con.target = rig
                retargeted += 1
        if obj.type == "ARMATURE" and obj.pose:
            for pb in obj.pose.bones:
                for con in list(pb.constraints):
                    if con.type in {"TRACK_TO", "DAMPED_TRACK"}:
                        con.target = rig
                        retargeted += 1
        if "Creeper_" in obj.name and obj.parent and "SwarmRoot" in obj.parent.name:
            has_track = any(c.type in {"TRACK_TO", "DAMPED_TRACK"} for c in obj.constraints)
            if not has_track:
                ct = obj.constraints.new("TRACK_TO")
                ct.target = rig
                ct.track_axis = "TRACK_NEGATIVE_Y"
                ct.up_axis = "UP_Z"
                retargeted += 1
    print(f"  [SHOT 01] Retargeted/locked {retargeted} Creeper eye-tracking constraints onto CONTAIN03_POV_Rig")

    # Smooth Catmull-Rom POV spline for side-by-side sprint (f=1..78) -> rock-solid crime scene stop (f=78..106) ->
    # SUDDEN WHIP-TILT UP (f=106..115, 0.30s!) -> steady horrified lock on 20 staring eyes & P1 Brain (f=115..148)!
    pov_path = [
        (1,   ( 0.36, -11.00, 1.54)),
        (22,  ( 0.34,  -6.30, 1.54)),
        (42,  ( 0.32,  -1.60, 1.54)),
        (52,  ( 0.45,   1.45, 1.54)),  # Rounding T-corner RIGHT (+X) with Lao Chen cleanly on left third!
        (64,  ( 2.05,   2.70, 1.53)),
        (76,  ( 3.92,   2.55, 1.50)),
        (82,  ( 4.20,   2.48, 1.48)),  # Hard stop — zero breathing sway inside chamber!
        (106, ( 4.20,   2.48, 1.48)),
        (115, ( 4.02,   2.48, 1.46)),  # Crisp recoil on sudden upward whip-tilt
        (148, ( 3.95,   2.48, 1.46)),
    ]
    aim_path_run = [
        (1,   ( 0.14,  -4.80, 1.32)),
        (22,  ( 0.14,   0.40, 1.32)),
        (42,  ( 0.42,   3.55, 1.32)),
        (54,  ( 3.45,   3.55, 1.24)),
        (66,  ( 6.95,   3.65, 1.05)),
        (80,  ( 8.20,   3.65, 0.58)),  # Directly locked onto Lao Zhao's cracked glowing yellow helmet on the ground!
        (106, ( 8.20,   3.65, 0.58)),
    ]

    for fr in range(1, 187):
        t_sec = (fr - 1) / 30.0
        if fr <= 148:
            px, py, pz = eval_catmull_path(pov_path, fr)
            if fr <= 106:
                ax, ay, az = eval_catmull_path(aim_path_run, fr)
            elif fr <= 115:
                # SNAPPY 0.30s WHIP-TILT UP ("猛然抬头") from cracked yellow helmet straight to 8.2m vault!
                u_whip = (fr - 106) / 9.0
                ease_out = 1.0 - (1.0 - u_whip) ** 3.0
                ax = lerp(8.20, 8.75, ease_out)
                ay = lerp(3.65, 3.65, ease_out)
                az = lerp(0.58, 5.20, ease_out)
            else:
                # Dead-steady horrified stare at 20 eyes + P1 Brain (ZERO breathing heave — audio carries fatigue!)
                ax, ay, az = (8.75, 3.65, 5.20)

            if fr <= 78:
                # VISCERAL FIRST-PERSON SPRINT SHAKE (real heel-strike vertical drop + Dutch roll + pitch jolt + turn bank!)
                sprint_w = 1.0 - smoothstep((fr - 62) / 16.0)
                ph = t_sec * math.pi * 2.95  # ~3 footsteps/sec full-speed sprint!
                # Asymmetric heel-strike impact drop on rig position + left-right weight shift
                bob_z = (0.105 * (abs(math.sin(ph)) ** 0.72) - 0.052) * sprint_w
                bob_lat = 0.072 * math.sin(ph * 0.5) * sprint_w
                if fr < 48:
                    px += bob_lat
                else:
                    py += bob_lat
                pz += bob_z
                glance = -0.25 * math.exp(-((fr - 13) / 6.5) ** 2) + 0.35 * math.exp(-((fr - 32) / 6.5) ** 2)
                ax += glance

                # Real handheld camera rotation shake: Dutch roll per step + crisp heel-strike pitch shock + right-turn bank!
                turn_bank = -4.6 * math.exp(-((fr - 55) / 8.5) ** 2)
                roll_deg = (4.4 * math.sin(ph * 0.5) + 1.1 * math.sin(ph * 1.5)) * sprint_w + turn_bank
                pitch_deg = (-2.3 * ((1.0 - abs(math.sin(ph))) ** 1.6) + 0.85 * math.cos(ph * 2.0)) * sprint_w
                yaw_deg = (1.15 * math.cos(ph * 0.5)) * sprint_w
                cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))

                # Springy handheld left Bio-Scanner arm-pump:
                # Screen (+Z) faces UPWARD (-rx ≈ -22°) and INWARD toward viewer's eyes (+ry ≈ +24°), NOT outward!
                ph_s = ph - 0.55
                sx = -0.238 + 0.014 * math.sin(ph_s * 0.5) * sprint_w
                sy = lerp(-0.182, -0.198, 1.0 - sprint_w) + (0.026 * abs(math.sin(ph_s)) - 0.012) * sprint_w
                sz = -0.455 + 0.014 * math.cos(ph_s) * sprint_w
                srx = -22.0 + (6.0 * math.sin(ph_s) - 2.0) * sprint_w
                sry =  24.0 + 3.0 * math.sin(ph_s * 0.5) * sprint_w
                srz = -14.0 + 5.0 * math.cos(ph_s * 0.5) * sprint_w
                scanner_root.location = (sx, sy, sz)
                scanner_root.rotation_euler = (math.radians(srx), math.radians(sry), math.radians(srz))
            else:
                # Inside Crime Scene Chamber: ZERO breathing sway (fatigue carried by audio!), crisp whip-tilt up!
                cam.rotation_euler = (0.0, 0.0, 0.0)
                # Scanner stays subtly peeking at very bottom-left edge facing viewer's eyes, drops cleanly on whip-tilt up!
                u_drop = smoothstep((fr - 106) / 8.0) if fr >= 106 else 0.0
                scanner_root.location = (-0.242, lerp(-0.198, -0.252, u_drop), -0.455)
                scanner_root.rotation_euler = (math.radians(lerp(-20.0, -10.0, u_drop)), math.radians(24.0), math.radians(-14.0))
        elif fr <= 181:
            cam.rotation_euler = (0.0, 0.0, 0.0)
            # DAVE-THE-DIVER 3D YELLOW FREEZE CARD (f=149..181, 1.07s):
            # Shift aim LEFT (+Y -> 5.55) so 3D Brain + 20 staring Creepers frame cleanly on the RIGHT-CENTER,
            # leaving the LEFT half crisp for `克苏鲁之脑 / 阶段 1/2 · 20 只飞眼怪正在扑来 ▶`!
            # Slow tense 3D bullet-time dolly-in + slight orbital arc -> NEVER looks like a dead static ending!
            u_c = (fr - 149) / 32.0
            px = lerp(3.50, 4.18, u_c)
            py = lerp(2.55, 2.38, u_c)
            pz = lerp(1.55, 1.98, u_c)
            ax = 8.75
            ay = lerp(5.75, 5.45, u_c)
            az = lerp(5.12, 4.88, u_c)
            # Subtle impact camera shake on slam-in (f=149..153) & VHS tear exit (f=180..181)
            if fr <= 153:
                sh = (154 - fr) / 5.0
                ay += 0.14 * sh * math.sin(fr * 19.0)
                az += 0.12 * sh * math.cos(fr * 23.0)
            elif fr >= 180:
                ay += 0.22 * math.sin(fr * 31.0)
        else:
            # f=182..186: UNFREEZE straight back into live dark crimson cavern mid-lunge -> seamless handoff to S02!
            u_e = (fr - 182) / 4.0
            px = lerp(3.75, 3.45, u_e)  # Recoiling backward as 20 eyes dive at face!
            py = lerp(2.45, 2.35, u_e)
            pz = lerp(1.46, 1.42, u_e)
            ax = lerp(7.40, 6.45, u_e)
            ay = lerp(3.30, 3.00, u_e)
            az = lerp(4.25, 3.35, u_e)
            cam.rotation_euler = (math.radians(-1.5 * u_e), 0.0, math.radians(-3.2 * u_e))
            scanner_root.location = (-0.242, -0.220, -0.455)
            scanner_root.rotation_euler = (math.radians(-16.0), math.radians(24.0), math.radians(-16.0))

        rig.location = (px, py, pz)
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.location = (ax, ay, az)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)
        scanner_root.keyframe_insert(data_path="location", frame=fr)
        scanner_root.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Blink red alert LED on handheld Bio-Scanner (4 Hz urgent pulse!)
    led_bsdf = next((n for n in scanner_led_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if led_bsdf:
        for fr in range(1, 187, 4):
            led_bsdf.inputs["Emission Strength"].default_value = 18.0 if ((fr // 4) % 2 == 0) else 1.5
            led_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=fr)

    # Headlamp energy (off during crisp yellow comic poster f=149..181, blasts back on at f=182!)
    for fr, en in [(1, 340.0), (54, 340.0), (80, 310.0), (106, 310.0), (115, 660.0), (148, 680.0),
                   (149, 0.0), (181, 0.0), (182, 720.0), (186, 720.0)]:
        lamp.data.energy = en
        lamp.data.keyframe_insert(data_path="energy", frame=fr)

    # 5. Build Anti-Drop-Off Dave-the-Diver 3D Yellow Freeze Card FX (f=148..182)
    boc_objs = set(col_boc.all_objects)
    keep_objs = boc_objs | {rig, cam, aim, lamp}
    cavern_toggle_objs = [
        o for o in bpy.data.objects
        if o not in keep_objs and o.type in ("MESH", "LIGHT", "CURVE") and not o.hide_render
    ]
    for obj in cavern_toggle_objs:
        set_vis_const(obj, 1, True)
        set_vis_const(obj, 149, False)  # Strip cavern away for blazing yellow poster!
        set_vis_const(obj, 182, True)   # Snap right back into live crimson cavern mid-lunge!

    mat_bg = make_packed_emission_mat(
        "S01_Card_HazardYellowBG_Mat",
        os.path.join(CARD_TEX_DIR, "ep03_hazard_yellow_bg.png"),
        strength=1.28, use_alpha=False,
    )
    mat_hud = make_packed_emission_mat(
        "S01_Card_BossTitleOverlay_Mat",
        os.path.join(CARD_TEX_DIR, "ep03_boss_title_overlay.png"),
        strength=1.18, use_alpha=True,
    )
    mat_flash, mix_flash = make_flash_mat("S01_Card_SnapFlash_Mat")

    # (a) Hazard-yellow poster backdrop at local -Z = 18.0m (safely BEHIND Boss + 20 Creepers!)
    pl_bg = add_cam_plane("S01_Card_YellowBackdrop", col_card, cam, dist=18.0, lens_mm=lens_mm, mat=mat_bg, scale_mult=1.08)
    # (b) Foreground transparent title + hazard caution stripes + LIVE REC badge at local -Z = 0.36m
    pl_hud = add_cam_plane("S01_Card_TitleOverlay", col_card, cam, dist=0.36, lens_mm=lens_mm, mat=mat_hud, scale_mult=1.0)
    # (c) Full-screen white-yellow impact snap flash at local -Z = 0.25m
    pl_flash = add_cam_plane("S01_Card_SnapFlash", col_card, cam, dist=0.25, lens_mm=lens_mm, mat=mat_flash, scale_mult=1.10)

    for pl in (pl_bg, pl_hud):
        set_vis_const(pl, 1, False)
        set_vis_const(pl, 149, True)
        set_vis_const(pl, 182, False)

    # Snap flash IN (f=148..150) & VHS glitch tear OUT (f=180..183)
    set_vis_const(pl_flash, 1, False)
    set_vis_const(pl_flash, 148, True)
    set_vis_const(pl_flash, 151, False)
    set_vis_const(pl_flash, 180, True)
    set_vis_const(pl_flash, 183, False)
    for fr, fac in [(147, 0.0), (148, 0.88), (149, 0.42), (150, 0.0),
                    (179, 0.0), (180, 0.72), (181, 0.82), (182, 0.22), (183, 0.0)]:
        mix_flash.inputs["Fac"].default_value = fac
        mix_flash.inputs["Fac"].keyframe_insert(data_path="default_value", frame=fr)

    # Dave-the-Diver SLAM-IN typography bounce (f=149..153) -> slow pressure creep -> VHS horizontal tear out (f=180..181)!
    for fr, loc, sc, rz in [
        (149, (0.0,   0.0,   -0.36), (1.28, 1.28, 1.0), -2.6),
        (151, (0.0,   0.0,   -0.36), (0.985, 0.985, 1.0), 0.4),
        (153, (0.0,   0.0,   -0.36), (1.00, 1.00, 1.0),  0.0),
        (178, (0.0,   0.0,   -0.36), (1.018, 1.018, 1.0), 0.0),
        (180, (0.032, -0.008, -0.36), (1.05, 1.05, 1.0), 1.8),
        (181, (-0.042, 0.010, -0.36), (1.08, 1.08, 1.0), -2.2),
    ]:
        pl_hud.location = loc
        pl_hud.scale = sc
        pl_hud.rotation_euler = (0.0, 0.0, math.radians(rz))
        pl_hud.keyframe_insert(data_path="location", frame=fr)
        pl_hud.keyframe_insert(data_path="scale", frame=fr)
        pl_hud.keyframe_insert(data_path="rotation_euler", frame=fr)

    # High-Contrast 3-Point Comic Poster Lights illuminating the 3D Brain + 20 staring Creepers during f=149..181 ONLY!
    for lname, loc, col_rgb, en, soft in [
        ("S01_Card_BossKey",       ( 4.8, 1.4, 6.2), (1.00, 0.96, 0.88), 1650.0, 2.2),
        ("S01_Card_BossYellowRim", (11.2, 6.5, 6.8), (1.00, 0.82, 0.22), 2400.0, 2.0),
        ("S01_Card_BossCrimsonFill",( 5.5, 6.2, 2.8), (0.95, 0.16, 0.12),  920.0, 2.0),
    ]:
        ld = bpy.data.lights.new(lname, type="POINT")
        ld.color = col_rgb
        ld.energy = en
        ld.shadow_soft_size = soft
        ld.use_shadow = False
        lo = bpy.data.objects.new(lname, ld)
        col_card.objects.link(lo)
        lo.location = loc
        set_vis_const(lo, 1, False)
        set_vis_const(lo, 149, True)
        set_vis_const(lo, 182, False)

    scene.frame_set(1)
    bpy.context.view_layer.update()

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.region_3d.view_perspective = "CAMERA"
                    space.shading.type = "RENDERED"

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT01_BLEND, compress=True)
    print(f"[SAVED SHOT 01] {OUT_SHOT01_BLEND}")

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot01_gif")
        kfs = [
            (6,   "s01_kf1_f006_stem_sprint.png"),
            (56,  "s01_kf2_f056_t_turn_right.png"),
            (92,  "s01_kf3_f092_crime_scene.png"),
            (138, "s01_kf4_f138_20eyes_p1brain.png"),
            (164, "s01_kf5_f164_yellow_boss_card.png"),
            (185, "s01_kf6_f185_unfreeze_lunge.png"),
        ]
        u.render_rough_gif(
            OUT_SHOT01_GIF,
            tmp_dir,
            keyframe_dir=extra_kf_dir or u.PREVIEWS_DIR,
            keyframes=kfs,
            step=2,
            res=(640, 360),
            samples=8,
        )


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_preview = "--preview" in argv
    kf_dir = None
    if "--kf-dir" in argv:
        kf_dir = argv[argv.index("--kf-dir") + 1]
    build_shot01(render_preview=do_preview, extra_kf_dir=kf_dir)
