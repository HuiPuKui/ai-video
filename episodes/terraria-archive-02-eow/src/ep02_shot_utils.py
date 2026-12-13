"""
Shared Cross-Platform Shot Assembly Toolkit for EP02
《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》
Blender 5.0+ (Chinese & English locale-safe, macOS & Windows relative paths)
"""

import math
import os
import random
import bmesh
import bpy
from mathutils import Vector, Euler, Matrix

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
MASTER_MINE_BLEND = os.path.join(EP_DIR, "master_mine_v1.blend")
LAOZHOU_RIG_BLEND = os.path.join(EP_DIR, "assets", "miner", "laozhou_miner_rig.blend")
SHOTS_DIR = os.path.join(EP_DIR, "shots")
SHOT_PREVIEWS_DIR = os.path.join(EP_DIR, "previews", "shots")
os.makedirs(SHOTS_DIR, exist_ok=True)
os.makedirs(SHOT_PREVIEWS_DIR, exist_ok=True)


def find_node(node_tree, node_type):
    """Locale-safe node lookup (works in Chinese/English/any Blender UI language)."""
    if not node_tree:
        return None
    return next((n for n in node_tree.nodes if n.type == node_type), None)


def hex_rgba(h, a=1.0):
    s = h.lstrip("#")
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def ensure_col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_exclusive(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def set_keyframe_constant(obj, data_path=None):
    if not obj.animation_data or not obj.animation_data.action:
        return
    act = obj.animation_data.action
    # Blender 5.0 layered actions + legacy fallback
    fcurves = []
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcurves.extend(bag.fcurves)
    elif hasattr(act, "fcurves"):
        fcurves = list(act.fcurves)
    for fc in fcurves:
        if data_path is None or fc.data_path == data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'


def keyframe_vis(obj_or_root, frame, visible, recursive=True):
    objs = [obj_or_root] + (list(obj_or_root.children_recursive) if recursive else [])
    for o in objs:
        o.hide_viewport = not visible
        o.hide_render = not visible
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)
        set_keyframe_constant(o, "hide_viewport")
        set_keyframe_constant(o, "hide_render")


def keyframe_collection_vis(col_name, frame, visible):
    col = bpy.data.collections.get(col_name)
    if not col:
        return
    for o in list(col.all_objects):
        o.hide_viewport = not visible
        o.hide_render = not visible
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)
        set_keyframe_constant(o, "hide_viewport")
        set_keyframe_constant(o, "hide_render")


def set_collection_exclude(scene, col_name, exclude):
    def _walk(lc):
        if lc.name == col_name:
            lc.exclude = exclude
            return True
        for ch in lc.children:
            if _walk(ch):
                return True
        return False
    _walk(scene.view_layers[0].layer_collection)


def open_master_mine(breached=False, keep_laozhou=True):
    """Open master_mine_v1.blend cleanly, configure EEVEE 30fps, and return (scene, arm, col_fx)."""
    bpy.ops.wm.open_mainfile(filepath=MASTER_MINE_BLEND)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.fps = 30
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    # Enable motion blur for realistic found-footage camera motion
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.45

    set_collection_exclude(scene, "03_S01_Ebonstone_Wall_Intact", breached)
    set_collection_exclude(scene, "04_S02_Ebonstone_Cavern_Breached", not breached)

    arm = bpy.data.objects.get("LaoZhou_Armature")
    if arm and not keep_laozhou:
        lc = bpy.data.collections.get("LaoZhou_Miner")
        if lc:
            for o in list(lc.all_objects):
                o.hide_viewport = True
                o.hide_render = True
        arm = None

    col_fx = ensure_col("06_Shot_FX_And_Props")

    # Fix Mine_MudGravel_Floor missing UV map so its Tangent-Space Normal Map (`brown_mud_rocks_01_nor_gl.jpg`)
    # renders silky smooth with ZERO per-quad tangent grid artifacts in EEVEE!
    fl = bpy.data.objects.get("Mine_MudGravel_Floor")
    if fl and fl.type == 'MESH' and not fl.data.uv_layers:
        me = fl.data
        uv_layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                uv_layer.data[li].uv = (v.x * 0.55, v.y * 0.55)

    # Tier 2 Gritty Realism Pass: weather Lao Zhou's high-vis safety vest & hard hat with coal dust/mud grime
    # so he matches ref_03 gritty 1998 underground miner instead of shiny neon game plastic!
    weather_laozhou_miner_materials()

    return scene, arm, col_fx


def weather_laozhou_miner_materials():
    """Tone down neon saturation & add procedural coal-dust/mud grime to Lao Zhou's vest and hard hat."""
    vest_mat = bpy.data.materials.get("Miner_HiVis_Vest_Mat")
    if vest_mat and vest_mat.use_nodes and vest_mat.node_tree:
        nt = vest_mat.node_tree
        if not nt.nodes.get("Grime_HueSat_T2"):
            bsdf = find_node(nt, 'BSDF_PRINCIPLED')
            if bsdf:
                bc_inp = bsdf.inputs["Base Color"]
                orig_from = bc_inp.links[0].from_socket if bc_inp.links else None
                for lk in list(bc_inp.links):
                    nt.links.remove(lk)

                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.name = "Grime_HueSat_T2"
                hsv.inputs["Hue"].default_value = 0.49
                hsv.inputs["Saturation"].default_value = 0.48
                hsv.inputs["Value"].default_value = 0.40
                if orig_from:
                    nt.links.new(orig_from, hsv.inputs["Color"])
                else:
                    hsv.inputs["Color"].default_value = tuple(bc_inp.default_value)

                tc = nt.nodes.new("ShaderNodeTexCoord")
                ns_big = nt.nodes.new("ShaderNodeTexNoise")
                ns_big.inputs["Scale"].default_value = 4.2
                ns_big.inputs["Detail"].default_value = 8.0
                ns_big.inputs["Roughness"].default_value = 0.72
                nt.links.new(tc.outputs["Object"], ns_big.inputs["Vector"])

                cr = nt.nodes.new("ShaderNodeValToRGB")
                cr.color_ramp.elements[0].position = 0.30
                cr.color_ramp.elements[0].color = (0.14, 0.12, 0.10, 1.0)  # Heavy coal/mud stains
                cr.color_ramp.elements[1].position = 0.68
                cr.color_ramp.elements[1].color = (0.86, 0.84, 0.78, 1.0)  # Dusty faded fabric
                nt.links.new(ns_big.outputs["Fac"], cr.inputs["Fac"])

                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs["Factor"].default_value = 0.92
                nt.links.new(hsv.outputs["Color"], mix.inputs["A"])
                nt.links.new(cr.outputs["Color"], mix.inputs["B"])
                nt.links.new(mix.outputs["Result"], bc_inp)

                # Matte dirty fabric — zero shiny plastic glare!
                for lk in list(bsdf.inputs["Roughness"].links):
                    nt.links.remove(lk)
                bsdf.inputs["Roughness"].default_value = 0.88
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.14
                if "Coat Weight" in bsdf.inputs:
                    bsdf.inputs["Coat Weight"].default_value = 0.0

    # Also scuff & tone down Lao Zhou's bright yellow hard hat slightly so it isn't glowing clean plastic
    for mat in bpy.data.materials:
        if any(k in mat.name.lower() for k in ("hardhat", "helmet")) and mat.use_nodes and mat.node_tree:
            nt = mat.node_tree
            if nt.nodes.get("HelmetGrime_T2"):
                continue
            bsdf = find_node(nt, 'BSDF_PRINCIPLED')
            if not bsdf:
                continue
            bc_inp = bsdf.inputs["Base Color"]
            orig_from = bc_inp.links[0].from_socket if bc_inp.links else None
            for lk in list(bc_inp.links):
                nt.links.remove(lk)
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.name = "HelmetGrime_T2"
            hsv.inputs["Saturation"].default_value = 0.72
            hsv.inputs["Value"].default_value = 0.68
            if orig_from:
                nt.links.new(orig_from, hsv.inputs["Color"])
            else:
                hsv.inputs["Color"].default_value = tuple(bc_inp.default_value)
            tc = nt.nodes.new("ShaderNodeTexCoord")
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 6.5
            ns.inputs["Detail"].default_value = 7.0
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            cr = nt.nodes.new("ShaderNodeValToRGB")
            cr.color_ramp.elements[0].position = 0.34
            cr.color_ramp.elements[0].color = (0.28, 0.24, 0.20, 1.0)
            cr.color_ramp.elements[1].position = 0.65
            cr.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
            nt.links.new(ns.outputs["Fac"], cr.inputs["Fac"])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.inputs["Factor"].default_value = 0.70
            nt.links.new(hsv.outputs["Color"], mix.inputs["A"])
            nt.links.new(cr.outputs["Color"], mix.inputs["B"])
            nt.links.new(mix.outputs["Result"], bc_inp)
            bsdf.inputs["Roughness"].default_value = max(0.48, bsdf.inputs["Roughness"].default_value)
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.26


def load_laozhou_actions(action_names):
    """Load requested Lao Zhou actions cleanly from laozhou_miner_rig.blend."""
    loaded = {}
    missing = [n for n in action_names if n not in bpy.data.actions]
    if missing:
        with bpy.data.libraries.load(LAOZHOU_RIG_BLEND, link=False) as (df, dt):
            dt.actions = [a for a in df.actions if a in missing]
    for n in action_names:
        if n in bpy.data.actions:
            loaded[n] = bpy.data.actions[n]
            loaded[n].use_fake_user = True
        else:
            print(f"  [WARN] Action '{n}' not found in {LAOZHOU_RIG_BLEND}")
    return loaded


def setup_laozhou_nla(arm, strips):
    """
    Build monotonically stacked NLA tracks on LaoZhou_Armature (one ascending track per strip!).
    In Blender NLA, higher tracks override lower tracks, so giving each strip its own newer track
    guarantees every `blend_in` cleanly crossfades OVER the previous strip with ZERO priority conflicts!
    """
    needed = list({s["action"] for s in strips})
    acts = load_laozhou_actions(needed)

    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = None
    arm.animation_data.use_nla = True
    for tr in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(tr)

    pick = bpy.data.objects.get("Miner_Pickaxe_Root")
    dyn = bpy.data.objects.get("Miner_Dynamite_Root")
    beam = bpy.data.objects.get("Miner_Headlamp_Beam")
    if beam:
        beam.hide_viewport = True
        beam.hide_render = True

    for idx, spec in enumerate(strips):
        act = acts.get(spec["action"])
        if not act:
            continue
        # Dedicated ascending track per strip so strip[idx] ALWAYS overrides strip[idx-1]!
        tr = arm.animation_data.nla_tracks.new()
        tr.name = f"Shot_LaoZhou_{idx+1:02d}_{act.name[:18]}"
        st_f = int(spec["start"])
        strip = tr.strips.new(f"{idx+1:02d}_{act.name}", st_f, act)
        strip.action_frame_start = float(spec.get("act_start", act.frame_range[0]))
        strip.action_frame_end = float(spec.get("act_end", act.frame_range[1]))
        strip.repeat = float(spec.get("repeat", 1.0))
        strip.scale = float(spec.get("scale", 1.0))
        if hasattr(act, "slots") and len(act.slots) > 0:
            strip.action_slot = act.slots[0]
        strip.blend_type = 'REPLACE'
        # HOLD_FORWARD guarantees strip[idx] never drops to rest T-pose while strip[idx+1] blends in above it!
        strip.extrapolation = 'HOLD_FORWARD'
        strip.use_auto_blend = False
        strip.blend_in = float(spec.get("blend_in", 6.0 if idx > 0 else 0.0))
        strip.blend_out = float(spec.get("blend_out", 0.0))

        pmode = spec.get("prop", "none")
        if pick:
            keyframe_vis(pick, st_f, pmode == "pickaxe")
        if dyn:
            keyframe_vis(dyn, st_f, pmode == "dynamite")


def create_minecam_rig(scene, col_cam, lens_16x9=22.0, lens_9x16=18.5, headlamp_energy=520.0):
    """
    Create first-person MINECAM-07 rig with synchronized 16:9 (Bilibili) & 9:16 (Douyin) cameras
    plus the cameraman's own cool-white volumetric headlamp (`Cam_Headlamp_Spot`).
    """
    rig = bpy.data.objects.new("MINECAM_07_Rig", None)
    rig.empty_display_type = 'PLAIN_AXES'
    rig.empty_display_size = 0.25
    col_cam.objects.link(rig)

    def _mk_cam(name, lens):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_start = 0.04
        cd.clip_end = 150.0
        cd.sensor_width = 36.0
        co = bpy.data.objects.new(name, cd)
        col_cam.objects.link(co)
        co.parent = rig
        co.location = (0.0, 0.0, 0.0)
        co.rotation_euler = (0.0, 0.0, 0.0)
        return co

    cam_16 = _mk_cam("MINECAM_07_16x9", lens_16x9)
    cam_9 = _mk_cam("MINECAM_07_9x16_Douyin", lens_9x16)

    # Cameraman's own helmet headlamp (cool-white 5800K slightly offset above lens)
    ld = bpy.data.lights.new("Cam_Headlamp_Spot", type='SPOT')
    ld.energy = headlamp_energy
    ld.color = (0.86, 0.93, 1.0)
    ld.spot_size = math.radians(52.0)
    ld.spot_blend = 0.58
    ld.shadow_soft_size = 0.06
    lo = bpy.data.objects.new("Cam_Headlamp_Spot", ld)
    col_cam.objects.link(lo)
    lo.parent = rig
    # Camera local axes: +X right, +Y up, -Z forward! Place headlamp 12cm above & 8cm ahead of lens.
    lo.location = (0.04, 0.12, -0.08)
    lo.rotation_euler = (0.0, 0.0, 0.0)

    scene.camera = cam_16
    return rig, cam_16, cam_9, lo


def aim_euler(loc, target, roll_deg=0.0):
    v = Vector(target) - Vector(loc)
    q = v.to_track_quat('-Z', 'Y')
    e = q.to_euler('XYZ')
    if abs(roll_deg) > 1e-4:
        q_roll = q @ Euler((0.0, 0.0, math.radians(roll_deg)), 'XYZ').to_quaternion()
        e = q_roll.to_euler('XYZ')
    return e


def keyframe_cam_track(rig, keyframes, frame_start, frame_end,
                       breath_amp=0.012, breath_freq=0.35,
                       shake_windows=None, walk_windows=None, seed=42):
    """
    Smoothly interpolate camera rig across `keyframes = [(frame, loc, target, roll_deg), ...]`
    and bake organic handheld breathing + realistic human walking gait + targeted shake windows.
    `shake_windows`: list of `(f0, f1, pos_amp, rot_deg_amp, freq_hz)`
    `walk_windows`:  list of `(f0, f1, step_hz, vert_amp, sway_amp, roll_deg)`
    """
    rng = random.Random(seed)
    kfs = sorted(keyframes, key=lambda k: k[0])

    def _sample_base(f):
        if f <= kfs[0][0]:
            return Vector(kfs[0][1]), Vector(kfs[0][2]), kfs[0][3]
        if f >= kfs[-1][0]:
            return Vector(kfs[-1][1]), Vector(kfs[-1][2]), kfs[-1][3]
        for i in range(len(kfs) - 1):
            f0, l0, t0, r0 = kfs[i]
            f1, l1, t1, r1 = kfs[i + 1]
            if f0 <= f <= f1:
                u = (f - f0) / max(1e-6, (f1 - f0))
                # Smoothstep ease
                s = u * u * (3.0 - 2.0 * u)
                return Vector(l0).lerp(Vector(l1), s), Vector(t0).lerp(Vector(t1), s), r0 + (r1 - r0) * s
        return Vector(kfs[-1][1]), Vector(kfs[-1][2]), kfs[-1][3]

    # Pre-generate deterministic noise phases
    px, py, pz = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    shake_windows = shake_windows or []
    walk_windows = walk_windows or []

    for f in range(frame_start, frame_end + 1):
        t = f / 30.0
        loc, tgt, roll = _sample_base(f)

        # Gentle handheld breathing sway
        loc.x += math.sin(t * 2.0 * math.pi * breath_freq + px) * breath_amp * 0.6
        loc.z += math.sin(t * 2.0 * math.pi * breath_freq * 1.3 + pz) * breath_amp
        roll += math.sin(t * 2.0 * math.pi * breath_freq * 0.8 + py) * 0.6

        pitch_j, yaw_j = 0.0, 0.0

        # Realistic rhythmic human footstep bob & left/right shoulder weight-shift
        for ww in walk_windows:
            f0, f1, step_hz, v_amp, s_amp, r_deg = ww
            if f0 <= f <= f1:
                # Smooth ramp in (6 frames) and smooth ramp out (10 frames)
                in_e = min(1.0, (f - f0) / 6.0) if f0 > frame_start else 1.0
                out_e = min(1.0, (f1 - f) / 10.0) if f1 < frame_end else 1.0
                env = in_e * in_e * (3.0 - 2.0 * in_e) * out_e * out_e * (3.0 - 2.0 * out_e)
                ph = (f - f0) / 30.0 * step_hz * math.pi  # pi per step -> 2*pi per full L+R stride
                # Sharp heel-strike dip + smooth arc lift (`abs(sin)` centered around 0)
                vert_bob = (abs(math.sin(ph)) - 0.63) * 2.0 * v_amp
                lat_sway = math.sin(ph) * s_amp
                loc.z += vert_bob * env
                loc.x += lat_sway * env
                roll += math.sin(ph) * r_deg * env
                pitch_j += (abs(math.sin(ph - 0.25)) - 0.63) * 1.5 * r_deg * env

        # Overlay impact / quake / sprint shake windows
        for sw in shake_windows:
            f0, f1, p_amp, r_amp, hz = sw
            if f0 <= f <= f1:
                # Smooth fade-in and fade-out for sustained tremors; crisp punch for short impacts
                dur = max(1.0, (f1 - f0))
                u = (f - f0) / dur
                if dur > 25.0:
                    # Sustained tremor envelope: smooth attack (10%), steady plateau, gentle tail decay
                    env = min(1.0, u * 8.0) * min(1.0, (1.0 - u) * 5.0)
                    env = max(0.0, env)
                elif hz > 8.0:
                    env = min(1.0, u * 6.0) * (1.0 - 0.55 * u)
                else:
                    env = max(0.35, min(1.0, u * 4.0) * min(1.0, (1.0 - u) * 4.0))
                loc.x += (math.sin(t * hz * 6.28 + 1.1) + 0.5 * math.cos(t * hz * 11.3)) * p_amp * env * 0.65
                loc.z += (math.cos(t * hz * 7.1 + 2.4) + 0.5 * math.sin(t * hz * 13.7)) * p_amp * env
                roll += math.sin(t * hz * 5.9 + 0.7) * r_amp * env
                pitch_j += math.cos(t * hz * 8.3 + 1.9) * r_amp * 0.6 * env
                yaw_j += math.sin(t * hz * 6.7 + 3.1) * r_amp * 0.5 * env

        e = aim_euler(loc, tgt, roll_deg=roll)
        e.x += math.radians(pitch_j)
        e.z += math.radians(yaw_j)

        rig.location = loc
        rig.rotation_euler = e
        rig.keyframe_insert(data_path="location", frame=f)
        rig.keyframe_insert(data_path="rotation_euler", frame=f)


def make_emissive_mat(name, base_rgba, em_rgba, em_strength=8.0, roughness=0.35):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    bsdf = find_node(mat.node_tree, 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Color"].default_value = em_rgba
    bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


def animate_mine_lamp_flicker(frame_start, frame_end, drop_prob=0.35, min_mult=0.08, max_mult=1.35, seed=11):
    """Flicker warm mine bulkhead point lights during blast or earthquake."""
    rng = random.Random(seed)
    lamps = [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.startswith("Lamp_")]
    for lo in lamps:
        base_e = lo.data.energy
        lo.data.keyframe_insert(data_path="energy", frame=max(1, frame_start - 1))
        for f in range(frame_start, frame_end + 1, 2):
            if rng.random() < drop_prob:
                lo.data.energy = base_e * rng.uniform(min_mult, min(0.65, min_mult + 0.35))
            else:
                lo.data.energy = base_e * rng.uniform(0.85, max_mult)
            lo.data.keyframe_insert(data_path="energy", frame=f)
        lo.data.energy = base_e
        lo.data.keyframe_insert(data_path="energy", frame=frame_end + 2)


def spawn_spark_burst(col_fx, name_prefix, origin, hit_frame, count=18,
                      dir_vec=(0.0, -1.0, 0.35), spread=0.95, speed=4.8,
                      life_frames=14, seed=101,
                      spark_color=(1.0, 0.56, 0.14), flash_color=(1.0, 0.65, 0.24),
                      flash_energy=280.0, mat_name="FX_PickSpark_Mat"):
    """Glowing sparks + brief flash light on impact (supports purple Ebonstone or orange blast sparks)."""
    rng = random.Random(seed)
    mat_sp = make_emissive_mat(
        mat_name,
        (min(1.0, spark_color[0] + 0.18), min(1.0, spark_color[1] + 0.18), min(1.0, spark_color[2] + 0.18), 1.0),
        (*spark_color, 1.0),
        em_strength=42.0,
    )
    orig = Vector(origin)
    d_base = Vector(dir_vec).normalized()

    # Brief impact flash point light
    ld = bpy.data.lights.new(f"{name_prefix}_Flash", type='POINT')
    ld.color = flash_color
    ld.shadow_soft_size = 0.14
    lo = bpy.data.objects.new(f"{name_prefix}_Flash", ld)
    col_fx.objects.link(lo)
    lo.location = orig + d_base * 0.22
    for df, en in [(-1, 0.0), (0, flash_energy), (2, flash_energy * 0.45), (5, 0.0)]:
        ld.energy = en
        ld.keyframe_insert(data_path="energy", frame=max(1, hit_frame + df))

    for i in range(count):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=orig)
        sp = bpy.context.active_object
        sp.name = f"{name_prefix}_Sp_{i:02d}"
        sp.scale = (0.008, 0.045, 0.008)
        bpy.ops.object.transform_apply(scale=True)
        sp.data.materials.append(mat_sp)
        link_exclusive(sp, col_fx)

        vel = (d_base + Vector((
            rng.uniform(-spread, spread),
            rng.uniform(-spread * 0.4, spread * 0.4),
            rng.uniform(-spread * 0.3, spread * 0.9),
        ))).normalized() * (speed * rng.uniform(0.45, 1.25))

        keyframe_vis(sp, max(1, hit_frame - 1), False, recursive=False)
        keyframe_vis(sp, hit_frame, True, recursive=False)
        end_f = hit_frame + rng.randint(max(5, life_frames - 5), life_frames)
        keyframe_vis(sp, end_f + 1, False, recursive=False)

        for df in range(0, end_f - hit_frame + 1, 2):
            dt = df / 30.0
            pos = orig + vel * dt + Vector((0.0, 0.0, -4.9 * dt * dt))
            cur_v = vel + Vector((0.0, 0.0, -9.8 * dt))
            sp.location = pos
            sp.rotation_euler = cur_v.to_track_quat('Y', 'Z').to_euler()
            sp.keyframe_insert(data_path="location", frame=hit_frame + df)
            sp.keyframe_insert(data_path="rotation_euler", frame=hit_frame + df)


def build_planted_dynamite(col_fx, name="FX_Planted_Dynamite", loc=(0.02, 5.62, 0.92),
                           rot_deg=(12.0, 0.0, -18.0), matrix_world=None,
                           show_frame=90, hide_frame=145):
    """Standalone red-paper mining dynamite bundle with sizzling glowing fuse spark (matches hand transform if matrix_world given)."""
    root = bpy.data.objects.new(name, None)
    if matrix_world is not None:
        root.matrix_world = matrix_world.copy()
    else:
        root.location = loc
        root.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    col_fx.objects.link(root)

    mat_red = make_emissive_mat("FX_DynRed_Mat", (0.58, 0.05, 0.03, 1.0), (0.0, 0.0, 0.0, 1.0), 0.0, roughness=0.72)
    mat_band = make_emissive_mat("FX_DynBand_Mat", (0.10, 0.10, 0.11, 1.0), (0.0, 0.0, 0.0, 1.0), 0.0, roughness=0.55)
    mat_fuse = make_emissive_mat("FX_DynFuse_Mat", (0.42, 0.36, 0.25, 1.0), (0.0, 0.0, 0.0, 1.0), 0.0, roughness=0.92)
    mat_spark = make_emissive_mat("FX_FuseSpark_Mat", (1.0, 0.85, 0.35, 1.0), (1.0, 0.55, 0.10, 1.0), 48.0, roughness=0.1)

    offsets = [(0, 0), (0.026, 0), (-0.026, 0), (0.013, 0.023), (-0.013, 0.023), (0.013, -0.023), (-0.013, -0.023)]
    for idx, (ox, oy) in enumerate(offsets):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.013, depth=0.22, location=(ox, oy, 0.0))
        st = bpy.context.active_object
        st.name = f"{name}_Stick_{idx}"
        st.data.materials.append(mat_red)
        link_exclusive(st, col_fx)
        st.parent = root

    for bz in (-0.055, 0.055):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.041, depth=0.018, location=(0.0, 0.0, bz))
        bd = bpy.context.active_object
        bd.name = f"{name}_Band_{bz:+.2f}"
        bd.data.materials.append(mat_band)
        link_exclusive(bd, col_fx)
        bd.parent = root

    # Burning fuse + sizzling spark light
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.004, depth=0.12, location=(0.0, -0.01, 0.15))
    fs = bpy.context.active_object
    fs.name = f"{name}_Fuse"
    fs.rotation_euler = (math.radians(24), math.radians(15), 0.0)
    fs.data.materials.append(mat_fuse)
    link_exclusive(fs, col_fx)
    fs.parent = root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.024, location=(0.025, -0.035, 0.205))
    sp = bpy.context.active_object
    sp.name = f"{name}_FuseSpark"
    sp.data.materials.append(mat_spark)
    link_exclusive(sp, col_fx)
    sp.parent = root

    ld = bpy.data.lights.new(f"{name}_FuseLight", type='POINT')
    ld.color = (1.0, 0.58, 0.14)
    ld.energy = 85.0
    ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new(f"{name}_FuseLight", ld)
    col_fx.objects.link(lo)
    lo.parent = root
    lo.location = (0.025, -0.05, 0.21)

    # Flicker fuse spark until detonation
    rng = random.Random(77)
    for f in range(show_frame, hide_frame, 2):
        s_val = rng.uniform(0.65, 1.45)
        sp.scale = (s_val, s_val, s_val)
        sp.keyframe_insert(data_path="scale", frame=f)
        ld.energy = rng.uniform(45.0, 140.0)
        ld.keyframe_insert(data_path="energy", frame=f)

    if show_frame > 1:
        keyframe_vis(root, 1, False)
    keyframe_vis(root, show_frame, True)
    keyframe_vis(root, hide_frame, False)
    return root


def build_blast_explosion(col_fx, name_prefix, origin, blast_frame, duration=22,
                          debris_count=26, seed=303):
    """Dramatic subterranean detonation: blinding flash light + noisy fireball + flying purple/grey rock debris + dust smoke."""
    rng = random.Random(seed)
    orig = Vector(origin)

    # 1. Intense Blast Flash Light
    ld = bpy.data.lights.new(f"{name_prefix}_BlastFlash", type='POINT')
    ld.color = (1.0, 0.62, 0.22)
    ld.shadow_soft_size = 0.45
    lo = bpy.data.objects.new(f"{name_prefix}_BlastFlash", ld)
    col_fx.objects.link(lo)
    lo.location = orig + Vector((0.0, -0.45, 0.25))
    curve_e = [
        (-1, 0.0), (0, 28000.0), (2, 16000.0), (5, 5500.0),
        (10, 1400.0), (16, 220.0), (duration, 0.0)
    ]
    for df, en in curve_e:
        ld.energy = en
        ld.keyframe_insert(data_path="energy", frame=max(1, blast_frame + df))

    # 2. Expanding Noisy Fireball Sphere (transparent/emissive volumetric-look shell)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=orig + Vector((0.0, -0.25, 0.15)))
    fb = bpy.context.active_object
    fb.name = f"{name_prefix}_Fireball"
    # Displace vertices organically
    for v in fb.data.vertices:
        v.co *= rng.uniform(0.82, 1.18)
    fb.data.update()
    for p in fb.data.polygons:
        p.use_smooth = True
    link_exclusive(fb, col_fx)

    mat_fb = bpy.data.materials.new(f"{name_prefix}_Fireball_Mat")
    mat_fb.blend_method = 'BLEND' if hasattr(mat_fb, "blend_method") else 'HASHED'
    nt = mat_fb.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 3.8
    ns.inputs["Detail"].default_value = 8.0
    ns.inputs["Distortion"].default_value = 1.4
    cr_c = nt.nodes.new("ShaderNodeValToRGB")
    cr_c.color_ramp.elements[0].position = 0.28
    cr_c.color_ramp.elements[0].color = (0.35, 0.08, 0.02, 1.0)
    e1 = cr_c.color_ramp.elements.new(0.55)
    e1.color = (1.0, 0.36, 0.04, 1.0)
    cr_c.color_ramp.elements[2].position = 0.80
    cr_c.color_ramp.elements[2].color = (1.0, 0.92, 0.65, 1.0)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    mul_a = nt.nodes.new("ShaderNodeMath")
    mul_a.operation = 'MULTIPLY'
    mul_a.use_clamp = True
    fade_val = nt.nodes.new("ShaderNodeValue")
    fade_val.name = "BlastFade"
    fade_val.outputs[0].default_value = 0.0

    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], cr_c.inputs["Fac"])
    nt.links.new(cr_c.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 26.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], mul_a.inputs[0])
    nt.links.new(fade_val.outputs[0], mul_a.inputs[1])
    nt.links.new(mul_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    fb.data.materials.append(mat_fb)

    keyframe_vis(fb, max(1, blast_frame - 1), False, recursive=False)
    keyframe_vis(fb, blast_frame, True, recursive=False)
    keyframe_vis(fb, blast_frame + duration, False, recursive=False)

    for df, sc, fd in [(0, 0.35, 0.95), (2, 1.55, 0.92), (5, 2.25, 0.65), (10, 2.85, 0.28), (duration - 1, 3.3, 0.0)]:
        fb.scale = (sc, sc * 1.15, sc * 0.92)
        fb.keyframe_insert(data_path="scale", frame=blast_frame + df)
        fade_val.outputs[0].default_value = fd
        fade_val.outputs[0].keyframe_insert(data_path="default_value", frame=blast_frame + df)

    # 3. Flying Jagged Ebonstone & Dust Debris Chunks hurtling down the tunnel (-Y)
    mat_ebon = (
        next((m for m in bpy.data.materials if "ebon" in m.name.lower()), None)
        or next((m for m in bpy.data.materials if "rock" in m.name.lower()), None)
        or make_emissive_mat("FX_DebrisPurple_Mat", (0.10, 0.07, 0.13, 1.0), (0.0, 0.0, 0.0, 1.0), 0.0, roughness=0.92)
    )
    for i in range(debris_count):
        rad = rng.uniform(0.035, 0.11)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=orig)
        ch = bpy.context.active_object
        ch.name = f"{name_prefix}_Chunk_{i:02d}"
        for v in ch.data.vertices:
            v.co.x *= rng.uniform(0.55, 1.45)
            v.co.y *= rng.uniform(0.55, 1.45)
            v.co.z *= rng.uniform(0.45, 1.35)
        ch.data.update()
        ch.data.materials.append(mat_ebon)
        link_exclusive(ch, col_fx)

        keyframe_vis(ch, max(1, blast_frame - 1), False, recursive=False)
        keyframe_vis(ch, blast_frame, True, recursive=False)

        start_p = orig + Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.2, 0.15), rng.uniform(-0.4, 0.85)))
        vel = Vector((
            rng.uniform(-2.2, 2.2),
            -rng.uniform(4.5, 13.5),  # Hurling down -Y toward camera / past alcove!
            rng.uniform(0.6, 4.8),
        ))
        rot0 = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        rot_v = Vector((rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-9, 9)))

        for df in range(0, duration + 4, 2):
            dt = df / 30.0
            pos = start_p + vel * dt + Vector((0.0, 0.0, -4.9 * dt * dt))
            if pos.z < rad:
                pos.z = rad
                vel.x *= 0.65
                vel.y *= 0.65
            ch.location = pos
            ch.rotation_euler = (rot0 + rot_v * dt)
            ch.keyframe_insert(data_path="location", frame=blast_frame + df)
            ch.keyframe_insert(data_path="rotation_euler", frame=blast_frame + df)

    # 4. Hot Flying Blast Sparks
    spawn_spark_burst(
        col_fx, f"{name_prefix}_BlastSparks", orig + Vector((0.0, -0.3, 0.2)),
        blast_frame, count=28, dir_vec=(0.0, -1.0, 0.25), spread=0.9, speed=9.5,
        life_frames=18, seed=seed + 19,
    )


def spawn_rising_smoke_plume(col_fx, name_prefix, origin, frame_start=1, frame_end=150,
                             puff_count=10, color=(0.52, 0.16, 0.88), rise_height=1.55,
                             base_radius=0.18, em_strength=1.8, seed=404):
    """Silky feathered rising translucent mist wisps + luminous drifting spore motes (ZERO hard polygon edges!)."""
    rng = random.Random(seed)
    orig = Vector(origin)

    mat_name = f"{name_prefix}_SmokeMat"
    if mat_name in bpy.data.materials:
        mat = bpy.data.materials[mat_name]
    else:
        mat = bpy.data.materials.new(mat_name)
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
        mat.use_backface_culling = True
        if hasattr(mat, "use_transparency_overlap"):
            mat.use_transparency_overlap = False
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*color, 1.0)
        em.inputs["Strength"].default_value = em_strength
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 2.6
        ns.inputs["Detail"].default_value = 6.0
        ns.inputs["Roughness"].default_value = 0.65
        ns.inputs["Distortion"].default_value = 1.15
        # Soft cubic Gaussian-like radial fade: (1 - Facing)^3.4 -> 0.000 alpha at rim (ZERO hard silhouettes!)
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.50
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        inv.use_clamp = True
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 3.4
        pw.use_clamp = True
        # Noise contrast so wisps look wispy/filamentous instead of solid blobs
        ns_pw = nt.nodes.new("ShaderNodeMath")
        ns_pw.operation = 'POWER'
        ns_pw.inputs[1].default_value = 1.8
        ns_pw.use_clamp = True
        mul1 = nt.nodes.new("ShaderNodeMath")
        mul1.operation = 'MULTIPLY'
        mul2 = nt.nodes.new("ShaderNodeMath")
        mul2.operation = 'MULTIPLY'
        mul2.inputs[1].default_value = 0.24
        mul2.use_clamp = True

        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(lw.outputs["Facing"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], pw.inputs[0])
        nt.links.new(ns.outputs["Fac"], ns_pw.inputs[0])
        nt.links.new(pw.outputs["Value"], mul1.inputs[0])
        nt.links.new(ns_pw.outputs["Value"], mul1.inputs[1])
        nt.links.new(mul1.outputs["Value"], mul2.inputs[0])
        nt.links.new(mul2.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    cycle = 78
    for i in range(puff_count):
        # Smooth subdiv-2 sphere with cubic radial fade -> invisible edges & 3x faster EEVEE!
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=base_radius * 1.45, location=orig)
        pf = bpy.context.active_object
        pf.name = f"{name_prefix}_Puff_{i:02d}"
        for p in pf.data.polygons:
            p.use_smooth = True
        pf.data.materials.append(mat)
        if hasattr(pf, "visible_shadow"):
            pf.visible_shadow = False
        link_exclusive(pf, col_fx)

        phase = int((i / float(puff_count)) * cycle)
        drift_x = rng.uniform(-0.34, 0.34)
        drift_y = rng.uniform(-0.28, 0.22)
        rot_speed = rng.uniform(-0.6, 0.6)

        for f in range(frame_start, frame_end + 1, 6):
            u = ((f - frame_start + phase) % cycle) / float(cycle)
            sc = (0.45 + 1.95 * u) * math.sin(u * math.pi)
            sc = max(0.01, sc)
            pos = orig + Vector((
                drift_x * u + math.sin(u * 4.2 + i) * 0.11,
                drift_y * u,
                rise_height * u,
            ))
            pf.location = pos
            pf.scale = (sc * 1.15, sc * 1.15, sc * 1.35)
            pf.rotation_euler = (0.0, 0.0, rot_speed * (f / 30.0) + i)
            pf.keyframe_insert(data_path="location", frame=f)
            pf.keyframe_insert(data_path="scale", frame=f)
            pf.keyframe_insert(data_path="rotation_euler", frame=f)

    # Tiny glowing purple corruption spore motes rising lazily out of the cracked orb
    mat_mote = make_emissive_mat(
        f"{name_prefix}_SporeMat",
        (min(1.0, color[0] + 0.3), min(1.0, color[1] + 0.3), min(1.0, color[2] + 0.1), 1.0),
        (*color, 1.0),
        em_strength=18.0,
    )
    mote_cycle = 90
    for i in range(14):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.008, 0.016), location=orig)
        mt = bpy.context.active_object
        mt.name = f"{name_prefix}_Spore_{i:02d}"
        mt.data.materials.append(mat_mote)
        if hasattr(mt, "visible_shadow"):
            mt.visible_shadow = False
        link_exclusive(mt, col_fx)
        ph = int((i / 14.0) * mote_cycle)
        ox = rng.uniform(-0.26, 0.26)
        oy = rng.uniform(-0.22, 0.22)
        dx = rng.uniform(-0.32, 0.32)
        dy = rng.uniform(-0.25, 0.25)
        for f in range(frame_start, frame_end + 1, 6):
            u = ((f - frame_start + ph) % mote_cycle) / float(mote_cycle)
            sc = max(0.01, math.sin(u * math.pi))
            mt.location = orig + Vector((
                ox + dx * u + math.sin(u * 7.0 + i) * 0.06,
                oy + dy * u + math.cos(u * 5.5 + i) * 0.06,
                (rise_height * 1.15) * u,
            ))
            mt.scale = (sc, sc, sc)
            mt.keyframe_insert(data_path="location", frame=f)
            mt.keyframe_insert(data_path="scale", frame=f)


def spawn_falling_pebbles(col_fx, name_prefix, quake_frame=85, frame_end=150,
                          x_range=(-1.25, 1.25), y_range=(2.2, 7.6), z_ceil=2.75,
                          count=28, seed=505):
    """Ceiling rock pebbles & grit raining down during mine earthquake with realistic bounce."""
    rng = random.Random(seed)
    mat_rock = (
        next((m for m in bpy.data.materials if "rock" in m.name.lower()), None)
        or next((m for m in bpy.data.materials if "ebon" in m.name.lower()), None)
        or make_emissive_mat("FX_QuakePebble_Mat", (0.14, 0.13, 0.15, 1.0), (0.0, 0.0, 0.0, 1.0), 0.0, roughness=0.92)
    )
    for i in range(count):
        rad = rng.uniform(0.025, 0.075)
        start_f = quake_frame + rng.randint(0, max(4, (frame_end - quake_frame) - 18))
        sx = rng.uniform(x_range[0], x_range[1])
        sy = rng.uniform(y_range[0], y_range[1])
        sz = z_ceil + rng.uniform(-0.22, 0.15)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rad, location=(sx, sy, sz))
        pb = bpy.context.active_object
        pb.name = f"{name_prefix}_Peb_{i:02d}"
        for v in pb.data.vertices:
            v.co.x *= rng.uniform(0.6, 1.4)
            v.co.y *= rng.uniform(0.6, 1.4)
            v.co.z *= rng.uniform(0.5, 1.3)
        pb.data.update()
        pb.data.materials.append(mat_rock)
        link_exclusive(pb, col_fx)

        keyframe_vis(pb, 1, False, recursive=False)
        keyframe_vis(pb, start_f, True, recursive=False)

        vx = rng.uniform(-0.45, 0.45)
        vy = rng.uniform(-0.45, 0.45)
        rot0 = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        rot_v = Vector((rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(-10, 10)))

        # Compute exact ground impact time
        t_hit = math.sqrt(max(0.05, (sz - rad) / 4.9))
        for f in range(start_f, frame_end + 1, 2):
            dt = (f - start_f) / 30.0
            if dt <= t_hit:
                pos = Vector((sx + vx * dt, sy + vy * dt, sz - 4.9 * dt * dt))
                rot = rot0 + rot_v * dt
            else:
                dt2 = dt - t_hit
                t_b = 0.22
                bx = sx + vx * t_hit + vx * 0.45 * min(dt2, 0.35)
                by = sy + vy * t_hit + vy * 0.45 * min(dt2, 0.35)
                if dt2 < t_b:
                    bz = rad + 0.14 * math.sin((dt2 / t_b) * math.pi)
                    rot = rot0 + rot_v * (t_hit + dt2 * 0.5)
                else:
                    bz = rad
                    rot = rot0 + rot_v * (t_hit + t_b * 0.5)
                pos = Vector((bx, by, bz))
            pb.location = pos
            pb.rotation_euler = rot
            pb.keyframe_insert(data_path="location", frame=f)
            pb.keyframe_insert(data_path="rotation_euler", frame=f)


def configure_shot_viewport(scene):
    scene.sync_mode = 'FRAME_DROP'
    for scr_name in ("Layout", "Animation"):
        scr = bpy.data.screens.get(scr_name)
        if not scr:
            continue
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.shading.type = 'RENDERED' if scr_name == 'Layout' else 'MATERIAL'
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.shading.use_scene_lights_render = True
                sp.shading.use_scene_world_render = True
                sp.region_3d.view_perspective = 'CAMERA'
                sp.overlay.show_relationship_lines = False
                sp.overlay.show_object_origins = False
                sp.overlay.show_object_origins_all = False
                # Hide Blender's Z=0.000 world grid & axes — Mine_MudGravel_Floor puddles dip to Z=-0.06m,
                # so leaving show_floor=True pokes grey/green 1m square grid lines straight through the cavern floor!
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = False
                sp.overlay.show_axis_y = False
                sp.overlay.show_axis_z = False
                if scr_name == 'Layout':
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False
                    sp.overlay.show_cursor = False
    try:
        bpy.ops.object.select_all(action='DESELECT')
    except Exception:
        pass


def render_check_frames(scene, frames, prefix, res_x=640, res_y=360, samples=8):
    """Ultra-fast draft EEVEE preview renders (~1s/frame) for rapid shot debugging.
    Set env `EP02_SKIP_PREVIEWS=1` (default in batch rebuilds) to skip draft JPEGs and save .blend instantly.
    """
    if os.environ.get("EP02_SKIP_PREVIEWS", "").strip().lower() in ("1", "true", "yes"):
        print(f"  [FAST PREVIEW] Skipped ({prefix}, EP02_SKIP_PREVIEWS=1)")
        return []
    orig_x, orig_y = scene.render.resolution_x, scene.render.resolution_y
    orig_f = scene.frame_current
    orig_mb = scene.render.use_motion_blur
    orig_fmt = scene.render.image_settings.file_format
    orig_samples = getattr(scene.eevee, "taa_render_samples", 64)
    orig_rt = getattr(scene.eevee, "use_raytracing", False)
    orig_vol_s = getattr(scene.eevee, "volumetric_samples", 64)

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.use_motion_blur = False
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 80
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    if hasattr(scene.eevee, "volumetric_samples"):
        scene.eevee.volumetric_samples = 16

    rendered = []
    for f in frames:
        scene.frame_set(f)
        out_p = os.path.join(SHOT_PREVIEWS_DIR, f"{prefix}_f{f:03d}.jpg")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        rendered.append(out_p)
        print(f"  [FAST PREVIEW] {out_p}")

    # Restore full production settings before final save
    scene.render.resolution_x = orig_x
    scene.render.resolution_y = orig_y
    scene.render.use_motion_blur = orig_mb
    scene.render.image_settings.file_format = orig_fmt
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = orig_samples
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = orig_rt
    if hasattr(scene.eevee, "volumetric_samples"):
        scene.eevee.volumetric_samples = orig_vol_s
    scene.frame_set(orig_f)
    return rendered


# ==============================================================================
# S06 & S07 Shared Production Props: Shadow Scales, Cracked Hard Hat, Corruption Veins
# ==============================================================================

def make_shadow_scale_mat(name="ShadowScale_Indigo_Mat"):
    """Official Terraria Eater-of-Worlds drop: wet glossy dark indigo-violet chitinous armor scale with moody edge sheen."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = find_node(nt, 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = (0.06, 0.022, 0.16, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.42
    bsdf.inputs["Roughness"].default_value = 0.22
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.06, 0.015, 0.16, 1.0)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (0.34, 0.09, 0.72, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.55
    return mat


def build_shadow_scale_mesh(name="ShadowScale_Proto_Mesh"):
    """Create a curved, faceted organic diamond-shield Shadow Scale mesh (~0.18m)."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Curved ribbed armor scale diamond
    ring_specs = [
        ( 0.00,  0.11,  0.004),  # Front pointed tip
        (-0.07,  0.03,  0.018),  # Mid-left flange
        ( 0.00,  0.02,  0.036),  # Raised central dorsal ridge
        ( 0.07,  0.03,  0.018),  # Mid-right flange
        (-0.06, -0.07,  0.012),  # Rear-left
        ( 0.00, -0.09,  0.022),  # Rear ridge
        ( 0.06, -0.07,  0.012),  # Rear-right
        ( 0.00,  0.01, -0.010),  # Underside keel
    ]
    vs = [bm.verts.new(p) for p in ring_specs]
    faces = [
        (0, 1, 2), (0, 2, 3),
        (1, 4, 5, 2), (2, 5, 6, 3),
        (0, 7, 1), (0, 3, 7), (1, 7, 4), (3, 6, 7), (4, 7, 5), (5, 7, 6),
    ]
    for fidx in faces:
        try:
            bm.faces.new([vs[i] for i in fidx])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(make_shadow_scale_mat())
    return me


def build_fallen_cracked_hardhat(col, name="FX_Fallen_HardHat", lamp_energy=185.0):
    """
    Build an independent dirty yellow miner hard hat with front brim, dark impact crack scar,
    and working cool-white Spot headlamp (`FallenHat_Headlamp_Spot`) for S06 tumble & S07 ground shot!
    """
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)

    mat_hat = make_emissive_mat(f"{name}_Yellow_Mat", (0.76, 0.48, 0.03, 1.0), (0, 0, 0, 1), 0.0, roughness=0.42)
    mat_dark = make_emissive_mat(f"{name}_Dark_Mat", (0.04, 0.04, 0.045, 1.0), (0, 0, 0, 1), 0.0, roughness=0.65)
    mat_lens = make_emissive_mat(f"{name}_Lens_Mat", (0.95, 0.98, 1.0, 1.0), (0.88, 0.94, 1.0, 1.0), 12.0, roughness=0.12)

    # Helmet dome (squashed UV sphere cut into upper shell)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=10, radius=0.135, location=(0, 0, 0))
    dome = bpy.context.active_object
    dome.name = f"{name}_Dome"
    bm = bmesh.new()
    bm.from_mesh(dome.data)
    del_v = [v for v in bm.verts if v.co.z < -0.025]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context='VERTS')
    for v in bm.verts:
        v.co.y *= 1.14  # Elongated front-to-back oval
        v.co.z = (v.co.z + 0.025) * 0.96
    bm.to_mesh(dome.data)
    bm.free()
    for p in dome.data.polygons:
        p.use_smooth = True
    dome.data.materials.append(mat_hat)
    link_exclusive(dome, col)
    dome.parent = root

    # Top reinforcing ridge & front visor brim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ridge = bpy.context.active_object
    ridge.name = f"{name}_Ridge"
    ridge.scale = (0.042, 0.22, 0.035)
    bpy.ops.object.transform_apply(scale=True)
    ridge.data.materials.append(mat_hat)
    link_exclusive(ridge, col)
    ridge.parent = root
    ridge.location = (0.0, 0.0, 0.132)

    bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.142, depth=0.012, location=(0, 0, 0))
    brim = bpy.context.active_object
    brim.name = f"{name}_Brim"
    brim.scale = (1.02, 1.24, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    brim.data.materials.append(mat_hat)
    link_exclusive(brim, col)
    brim.parent = root
    brim.location = (0.0, 0.032, 0.008)

    # Dark jagged impact crack across crown
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    crack = bpy.context.active_object
    crack.name = f"{name}_Crack"
    crack.scale = (0.010, 0.14, 0.012)
    bpy.ops.object.transform_apply(scale=True)
    crack.data.materials.append(mat_dark)
    link_exclusive(crack, col)
    crack.parent = root
    crack.location = (0.045, 0.02, 0.118)
    crack.rotation_euler = (math.radians(-16), math.radians(24), math.radians(-18))

    # Headlamp housing (+Y front) + glowing LED lens + actual Spot light!
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.028, depth=0.038, location=(0, 0, 0))
    lamp_h = bpy.context.active_object
    lamp_h.name = f"{name}_LampHousing"
    lamp_h.rotation_euler = (math.radians(90), 0.0, 0.0)
    bpy.ops.object.transform_apply(rotation=True)
    lamp_h.data.materials.append(mat_dark)
    link_exclusive(lamp_h, col)
    lamp_h.parent = root
    lamp_h.location = (0.0, 0.152, 0.052)

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.022, depth=0.008, location=(0, 0, 0))
    lens = bpy.context.active_object
    lens.name = f"{name}_LampLens"
    lens.rotation_euler = (math.radians(90), 0.0, 0.0)
    bpy.ops.object.transform_apply(rotation=True)
    lens.data.materials.append(mat_lens)
    link_exclusive(lens, col)
    lens.parent = root
    lens.location = (0.0, 0.171, 0.052)

    ld = bpy.data.lights.new(f"{name}_Headlamp_Spot", type='SPOT')
    ld.energy = lamp_energy
    ld.color = (0.86, 0.93, 1.0)
    ld.spot_size = math.radians(56.0)
    ld.spot_blend = 0.62
    ld.shadow_soft_size = 0.04
    lo = bpy.data.objects.new(f"{name}_Headlamp_Spot", ld)
    col.objects.link(lo)
    lo.parent = root
    lo.location = (0.0, 0.195, 0.052)
    # Local Spot aims -Z; rotate +90° around X so it aims +Y (forward out of helmet brim!)
    lo.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    return root, lo


def attach_corruption_spread_driver(mat, origin=(1.88, -16.2, 0.72), max_radius=4.6):
    """
    Inject a photo-realistic, damp dark obsidian-violet Terraria Corruption tendril shader (aligned to ref_06!)
    directly into `Mine_WetRock_Mat` or `Mine_MudGravel_Mat`:
      1. Keeps unaffected mine rock 100% authentic wet dark brown/grey stone (localized organic creep!).
      2. Darkens creeping infection zones into wet near-black bruised indigo rock (`roughness -> 0.18` glossy dampness!).
      3. Carves razor-thin, branching two-scale root-like black-violet fissures (primary roots + fine capillaries)
         with delicate, moody hairline deep-violet glow (`Emission Strength ~ 0.65` ONLY inside ultra-thin cracks —
         NEVER bright neon-purple camo!).
    Returns the keyframeable `Corruption_Spread_Progress` `ShaderNodeValue` (`0.0 = clean`, `1.0 = full local spread`).
    """
    if not mat or not mat.node_tree:
        return None
    nt = mat.node_tree
    bsdf = find_node(nt, 'BSDF_PRINCIPLED')
    if not bsdf:
        return None

    existing = nt.nodes.get("Corruption_Spread_Progress")
    if existing:
        return existing

    val_prog = nt.nodes.new("ShaderNodeValue")
    val_prog.name = "Corruption_Spread_Progress"
    val_prog.outputs[0].default_value = 0.0

    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # World-space radial distance from corruption epicenter on the damp rock wall
    v_dist = nt.nodes.new("ShaderNodeVectorMath")
    v_dist.operation = 'DISTANCE'
    v_dist.inputs[1].default_value = origin
    nt.links.new(geom.outputs["Position"], v_dist.inputs[0])

    # Multi-octave organic domain warp so cracks branch crookedly like living roots/lightning (aligned to ref_06!)
    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.inputs["Scale"].default_value = 2.4
    n_warp.inputs["Detail"].default_value = 9.0
    n_warp.inputs["Roughness"].default_value = 0.70
    nt.links.new(geom.outputs["Position"], n_warp.inputs["Vector"])

    vm_warp_sc = nt.nodes.new("ShaderNodeVectorMath")
    vm_warp_sc.operation = 'SCALE'
    vm_warp_sc.inputs["Scale"].default_value = 0.58
    nt.links.new(n_warp.outputs["Color"], vm_warp_sc.inputs[0])

    vm_warped_pos = nt.nodes.new("ShaderNodeVectorMath")
    vm_warped_pos.operation = 'ADD'
    nt.links.new(geom.outputs["Position"], vm_warped_pos.inputs[0])
    nt.links.new(vm_warp_sc.outputs["Vector"], vm_warped_pos.inputs[1])

    # Organic frontier noise + TWO-SCALE Voronoi edge tendrils (primary dark roots + fine creeping capillaries!)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.35
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(vm_warped_pos.outputs["Vector"], noise.inputs["Vector"])

    vor_main = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_main.feature = 'DISTANCE_TO_EDGE'
    vor_main.inputs["Scale"].default_value = 1.85
    nt.links.new(vm_warped_pos.outputs["Vector"], vor_main.inputs["Vector"])

    vor_fine = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_fine.feature = 'DISTANCE_TO_EDGE'
    vor_fine.inputs["Scale"].default_value = 4.90
    nt.links.new(vm_warped_pos.outputs["Vector"], vor_fine.inputs["Vector"])

    # Fine broken-vein modulation so glowing embers appear sporadically along deep fissures (NOT uniform grid!)
    n_cap = nt.nodes.new("ShaderNodeTexNoise")
    n_cap.inputs["Scale"].default_value = 4.2
    n_cap.inputs["Detail"].default_value = 8.0
    n_cap.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_cap.inputs["Vector"])

    # Frontier distance warp: tendrils reach farther along cracks first, trailing bruised wet rock behind!
    m_n = nt.nodes.new("ShaderNodeMath")
    m_n.operation = 'MULTIPLY'
    m_n.inputs[1].default_value = 1.25
    nt.links.new(noise.outputs["Fac"], m_n.inputs[0])

    m_sub = nt.nodes.new("ShaderNodeMath")
    m_sub.operation = 'SUBTRACT'
    nt.links.new(v_dist.outputs["Value"], m_sub.inputs[0])
    nt.links.new(m_n.outputs["Value"], m_sub.inputs[1])

    m_v = nt.nodes.new("ShaderNodeMath")
    m_v.operation = 'MULTIPLY'
    m_v.inputs[1].default_value = 1.65
    nt.links.new(vor_main.outputs["Distance"], m_v.inputs[0])

    m_eff = nt.nodes.new("ShaderNodeMath")
    m_eff.operation = 'ADD'
    nt.links.new(m_sub.outputs["Value"], m_eff.inputs[0])
    nt.links.new(m_v.outputs["Value"], m_eff.inputs[1])

    m_rad = nt.nodes.new("ShaderNodeMath")
    m_rad.operation = 'MULTIPLY'
    m_rad.inputs[1].default_value = max_radius
    nt.links.new(val_prog.outputs[0], m_rad.inputs[0])

    m_delta = nt.nodes.new("ShaderNodeMath")
    m_delta.operation = 'SUBTRACT'
    nt.links.new(m_rad.outputs["Value"], m_delta.inputs[0])
    nt.links.new(m_eff.outputs["Value"], m_delta.inputs[1])

    mr_mask = nt.nodes.new("ShaderNodeMapRange")
    mr_mask.clamp = True
    mr_mask.inputs["From Min"].default_value = -0.15
    mr_mask.inputs["From Max"].default_value = 0.75
    nt.links.new(m_delta.outputs["Value"], mr_mask.inputs["Value"])

    # Strict gate at progress=0 -> 0.000 everywhere!
    mr_gate = nt.nodes.new("ShaderNodeMapRange")
    mr_gate.clamp = True
    mr_gate.inputs["From Min"].default_value = 0.0
    mr_gate.inputs["From Max"].default_value = 0.06
    nt.links.new(val_prog.outputs[0], mr_gate.inputs["Value"])

    m_mask_gated = nt.nodes.new("ShaderNodeMath")
    m_mask_gated.operation = 'MULTIPLY'
    nt.links.new(mr_mask.outputs["Result"], m_mask_gated.inputs[0])
    nt.links.new(mr_gate.outputs["Result"], m_mask_gated.inputs[1])

    # Dark root-tendril mask (black-purple organic cracks wider than the glowing core, matching ref_06!)
    mr_dark_main = nt.nodes.new("ShaderNodeMapRange")
    mr_dark_main.clamp = True
    mr_dark_main.inputs["From Min"].default_value = 0.048
    mr_dark_main.inputs["From Max"].default_value = 0.006
    nt.links.new(vor_main.outputs["Distance"], mr_dark_main.inputs["Value"])

    mr_dark_fine = nt.nodes.new("ShaderNodeMapRange")
    mr_dark_fine.clamp = True
    mr_dark_fine.inputs["From Min"].default_value = 0.028
    mr_dark_fine.inputs["From Max"].default_value = 0.004
    nt.links.new(vor_fine.outputs["Distance"], mr_dark_fine.inputs["Value"])

    m_dark_comb = nt.nodes.new("ShaderNodeMath")
    m_dark_comb.operation = 'MAXIMUM'
    nt.links.new(mr_dark_main.outputs["Result"], m_dark_comb.inputs[0])
    nt.links.new(mr_dark_fine.outputs["Result"], m_dark_comb.inputs[1])

    # Broad damp bruised rock halo + deep black-indigo vein rot (realistic dark damp stone!)
    m_halo_wt = nt.nodes.new("ShaderNodeMath")
    m_halo_wt.operation = 'MULTIPLY'
    m_halo_wt.inputs[1].default_value = 0.42
    nt.links.new(m_mask_gated.outputs["Value"], m_halo_wt.inputs[0])

    m_dark_masked = nt.nodes.new("ShaderNodeMath")
    m_dark_masked.operation = 'MULTIPLY'
    nt.links.new(m_dark_comb.outputs["Value"], m_dark_masked.inputs[0])
    nt.links.new(m_mask_gated.outputs["Value"], m_dark_masked.inputs[1])

    m_col_fac = nt.nodes.new("ShaderNodeMath")
    m_col_fac.operation = 'MAXIMUM'
    m_col_fac.use_clamp = True
    nt.links.new(m_halo_wt.outputs["Value"], m_col_fac.inputs[0])
    nt.links.new(m_dark_masked.outputs["Value"], m_col_fac.inputs[1])

    # 1) Blend Base Color into dark damp bruised obsidian-indigo `(0.014, 0.006, 0.026)` (NOT bright purple!)
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.inputs["B"].default_value = (0.014, 0.006, 0.026, 1.0)
    nt.links.new(m_col_fac.outputs["Value"], mix_col.inputs["Factor"])
    if bsdf.inputs["Base Color"].is_linked:
        orig_c_link = bsdf.inputs["Base Color"].links[0]
        orig_c_sock = orig_c_link.from_socket
        nt.links.remove(orig_c_link)
        nt.links.new(orig_c_sock, mix_col.inputs["A"])
    else:
        mix_col.inputs["A"].default_value = tuple(bsdf.inputs["Base Color"].default_value)
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

    # 2) Damp creeping wetness: drop Roughness to glossy wet slime/moisture (`0.18`) along corrupted tendrils!
    mix_rgh = nt.nodes.new("ShaderNodeMix")
    mix_rgh.data_type = 'FLOAT'
    mix_rgh.inputs["B"].default_value = 0.18
    nt.links.new(m_col_fac.outputs["Value"], mix_rgh.inputs["Factor"])
    if bsdf.inputs["Roughness"].is_linked:
        orig_r_link = bsdf.inputs["Roughness"].links[0]
        orig_r_sock = orig_r_link.from_socket
        nt.links.remove(orig_r_link)
        nt.links.new(orig_r_sock, mix_rgh.inputs["A"])
    else:
        mix_rgh.inputs["A"].default_value = float(bsdf.inputs["Roughness"].default_value)
    nt.links.new(mix_rgh.outputs["Result"], bsdf.inputs["Roughness"])

    # 3) Razor-thin hairline deep-violet glow ONLY inside the deepest fractured vein cores (matches ref_06!)
    mr_glow_main = nt.nodes.new("ShaderNodeMapRange")
    mr_glow_main.clamp = True
    mr_glow_main.inputs["From Min"].default_value = 0.017
    mr_glow_main.inputs["From Max"].default_value = 0.001
    nt.links.new(vor_main.outputs["Distance"], mr_glow_main.inputs["Value"])

    mr_glow_fine = nt.nodes.new("ShaderNodeMapRange")
    mr_glow_fine.clamp = True
    mr_glow_fine.inputs["From Min"].default_value = 0.010
    mr_glow_fine.inputs["From Max"].default_value = 0.001
    nt.links.new(vor_fine.outputs["Distance"], mr_glow_fine.inputs["Value"])

    m_glow_f_wt = nt.nodes.new("ShaderNodeMath")
    m_glow_f_wt.operation = 'MULTIPLY'
    m_glow_f_wt.inputs[1].default_value = 0.55
    nt.links.new(mr_glow_fine.outputs["Result"], m_glow_f_wt.inputs[0])

    m_glow_comb = nt.nodes.new("ShaderNodeMath")
    m_glow_comb.operation = 'MAXIMUM'
    nt.links.new(mr_glow_main.outputs["Result"], m_glow_comb.inputs[0])
    nt.links.new(m_glow_f_wt.outputs["Value"], m_glow_comb.inputs[1])

    # Break up hairline glow organically with capillary noise + stronger intensity closer to epicenter!
    mr_cap = nt.nodes.new("ShaderNodeMapRange")
    mr_cap.clamp = True
    mr_cap.inputs["From Min"].default_value = 0.42
    mr_cap.inputs["From Max"].default_value = 0.78
    nt.links.new(n_cap.outputs["Fac"], mr_cap.inputs["Value"])

    m_vein_org = nt.nodes.new("ShaderNodeMath")
    m_vein_org.operation = 'MULTIPLY'
    nt.links.new(m_glow_comb.outputs["Value"], m_vein_org.inputs[0])
    nt.links.new(mr_cap.outputs["Result"], m_vein_org.inputs[1])

    m_vein_mask = nt.nodes.new("ShaderNodeMath")
    m_vein_mask.operation = 'MULTIPLY'
    nt.links.new(m_vein_org.outputs["Value"], m_vein_mask.inputs[0])
    nt.links.new(m_mask_gated.outputs["Value"], m_vein_mask.inputs[1])

    m_em = nt.nodes.new("ShaderNodeMath")
    m_em.name = "Corruption_Vein_EmissionScale"
    m_em.operation = 'MULTIPLY'
    m_em.inputs[1].default_value = 0.75
    nt.links.new(m_vein_mask.outputs["Value"], m_em.inputs[0])

    bsdf.inputs["Emission Color"].default_value = (0.38, 0.05, 0.82, 1.0)
    nt.links.new(m_em.outputs["Value"], bsdf.inputs["Emission Strength"])

    return val_prog
