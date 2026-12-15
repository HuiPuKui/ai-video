"""
EP03 Terraria Reality Anomaly Archive #03 — Reusable Shot Production Utilities
Blender: 5.0+ (EEVEE + AgX Medium High Contrast, 30fps, Action Slots + Dual-Track NLA)

Provides shared asset loading, Mixamo NLA sequencing, BoC alpha/swarm helpers,
first-person CONTAIN-03 camera/headlamp rig, handheld motion, and fast rough GIF preview export.
"""

import math
import os
import shutil
import subprocess
import bmesh
import bpy
from mathutils import Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
MODELS_DIR = os.path.join(EP_DIR, "models")
SHOTS_DIR = os.path.join(EP_DIR, "shots")
PREVIEWS_DIR = os.path.join(EP_DIR, "previews")

os.makedirs(SHOTS_DIR, exist_ok=True)
os.makedirs(PREVIEWS_DIR, exist_ok=True)

ENV_CAVERN_BLEND = os.path.join(MODELS_DIR, "master_crimson_cavern_v1.blend")
ENV_SHAFT_BLEND = os.path.join(MODELS_DIR, "master_elevator_shaft_v1.blend")
ENV_SURFACE_BLEND = os.path.join(MODELS_DIR, "master_surface_headframe_v1.blend")
LAOCHEN_ACTIONS_BLEND = os.path.join(MODELS_DIR, "laochen_actions_showcase.blend")
BOC_SHOWCASE_BLEND = os.path.join(MODELS_DIR, "boc_showcase.blend")


def configure_scene_render(scene, frame_start=1, frame_end=150, fps=30, samples=16, res=(1920, 1080)):
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except Exception:
            pass
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = samples
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass


def load_env_base(env_blend_path, remove_preview_cams=True):
    """Open master environment .blend directly so all packed 2K PBR textures stay intact."""
    bpy.ops.wm.open_mainfile(filepath=env_blend_path)
    scene = bpy.context.scene
    if remove_preview_cams:
        for obj in list(bpy.data.objects):
            if obj.type == "CAMERA" and obj.name.startswith("Cam_"):
                bpy.data.objects.remove(obj, do_unlink=True)
    return scene


def append_laochen_with_actions(action_names=(), ichor_glow=0.0):
    """Append Lao Chen V2 containment rig collection + requested Mixamo optical mocap actions."""
    scene = bpy.context.scene
    with bpy.data.libraries.load(LAOCHEN_ACTIONS_BLEND, link=False) as (data_from, data_to):
        if "01_LaoChen_Containment_Rig" in data_from.collections:
            data_to.collections = ["01_LaoChen_Containment_Rig"]
        data_to.actions = [a for a in action_names if a in data_from.actions]

    col_lc = bpy.data.collections.get("01_LaoChen_Containment_Rig")
    if col_lc and col_lc.name not in scene.collection.children:
        scene.collection.children.link(col_lc)

    arm = bpy.data.objects.get("LaoChen_Armature")
    if arm is None:
        raise RuntimeError("Failed to append LaoChen_Armature from laochen_actions_showcase.blend")

    # Clear showcase NLA tracks & active action so shot controls Lao Chen cleanly
    if arm.animation_data:
        arm.animation_data.action = None
        for tr in list(arm.animation_data.nla_tracks):
            arm.animation_data.nla_tracks.remove(tr)
    else:
        arm.animation_data_create()

    # Clear showcase visibility keyframes on holstered/hand weapons and reset default state
    def _clear_vis_anim(root_obj, hidden):
        if root_obj is None:
            return
        for o in [root_obj] + list(root_obj.children_recursive):
            if o.animation_data:
                o.animation_data_clear()
            o.hide_viewport = hidden
            o.hide_render = hidden

    _clear_vis_anim(bpy.data.objects.get("LaoChen_Holster_FlareGun"), False)
    _clear_vis_anim(bpy.data.objects.get("LaoChen_Chest_Grenade_01"), False)
    _clear_vis_anim(bpy.data.objects.get("LaoChen_Chest_Grenade_02"), False)
    _clear_vis_anim(bpy.data.objects.get("LaoChen_Hand_FlareGun"), True)
    _clear_vis_anim(bpy.data.objects.get("LaoChen_Hand_Grenade"), True)

    # Set initial Left-Shoulder alien ichor slash glow (0.0 before S02 slash!)
    mat_ichor = bpy.data.materials.get("LaoChen_AlienIchor_Mat")
    if mat_ichor and mat_ichor.node_tree:
        val_ig = mat_ichor.node_tree.nodes.get("Ichor_Glow")
        if val_ig:
            val_ig.outputs[0].default_value = ichor_glow
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj and ichor_glow <= 0.001:
        ichor_obj.hide_viewport = True
        ichor_obj.hide_render = True

    actions = {name: bpy.data.actions.get(name) for name in action_names if bpy.data.actions.get(name)}
    return arm, col_lc, actions


def setup_nla_sequence(arm, clips):
    """
    Build clean dual-track crossfaded NLA strips on `arm`.
    Each item in `clips` is a dict:
      {
        "action": bpy.types.Action,
        "start": int (scene frame),
        "end": int (scene frame),
        "act_start": float (optional, default action.frame_range[0]),
        "act_end": float (optional, default action.frame_range[1]),
        "repeat": float (optional, default 1.0),
        "blend_in": float (optional, default 6.0),
        "scale": float (optional, overrides auto scale),
      }
    """
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = None
    ad.use_nla = True
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)

    tr_a = ad.nla_tracks.new()
    tr_a.name = "EP03_Shot_TrackA"
    tr_b = ad.nla_tracks.new()
    tr_b.name = "EP03_Shot_TrackB"
    tracks = (tr_a, tr_b)

    for idx, spec in enumerate(clips):
        act = spec["action"]
        if act is None:
            continue
        tr = tracks[idx % 2]
        s_start = int(spec["start"])
        s_end = int(spec["end"])
        strip = tr.strips.new(name=f"{idx+1:02d}_{act.name}", start=s_start, action=act)
        if hasattr(strip, "action_slot") and len(act.slots) > 0:
            strip.action_slot = act.slots[0]
        a_start = float(spec.get("act_start", act.frame_range[0]))
        a_end = float(spec.get("act_end", act.frame_range[1]))
        strip.action_frame_start = a_start
        strip.action_frame_end = a_end
        rep = float(spec.get("repeat", 1.0))
        strip.repeat = rep
        if "scale" in spec:
            strip.scale = float(spec["scale"])
        else:
            src_len = max(1.0, (a_end - a_start) * rep)
            strip.scale = max(0.25, (s_end - s_start) / src_len)
        strip.frame_end = float(s_end)
        strip.extrapolation = "HOLD_FORWARD" if idx == len(clips) - 1 else "NOTHING"
        strip.blend_type = "REPLACE"
        strip.blend_in = float(spec.get("blend_in", 0.0 if idx == 0 else 8.0))
        strip.blend_out = 0.0
    return tr_a, tr_b


def append_boc_collection(col_name="05_Boss_Swarm_Formation", anchor_name="EP03_BoC_Anchor"):
    """Append a BoC/Swarm collection from boc_showcase.blend and wrap all roots under an Anchor Empty."""
    scene = bpy.context.scene
    with bpy.data.libraries.load(BOC_SHOWCASE_BLEND, link=False) as (data_from, data_to):
        if col_name not in data_from.collections:
            raise RuntimeError(f"Collection '{col_name}' not found in {BOC_SHOWCASE_BLEND}")
        data_to.collections = [col_name]

    col = bpy.data.collections.get(col_name)
    if col and col.name not in scene.collection.children:
        scene.collection.children.link(col)

    roots = [o for o in col.objects if o.parent is None]
    if not roots:
        raise RuntimeError(f"No root objects found in {col_name}")

    # Compute center of appended roots so anchor is cleanly at (0,0,0) relative to swarm center
    center = sum((r.location.copy() for r in roots), Vector((0, 0, 0))) / len(roots)
    anchor = bpy.data.objects.new(anchor_name, None)
    anchor.empty_display_size = 0.6
    col.objects.link(anchor)
    anchor.location = (0.0, 0.0, 0.0)
    for r in roots:
        rel = r.location - center
        r.parent = anchor
        r.location = rel
    return anchor, col, roots


def set_boc_object_alpha(root_obj, alpha_val, frame=None):
    """Set `obj.color[3]` (wired to `BoC_Fade_Alpha`) on root_obj and all mesh descendants."""
    for o in [root_obj] + list(root_obj.children_recursive):
        if o.type == "MESH":
            o.color = (1.0, 1.0, 1.0, float(alpha_val))
            if frame is not None:
                o.keyframe_insert(data_path="color", index=3, frame=frame)


def create_pov_camera_rig(col, lens=26.0, lamp_energy=320.0, lamp_spot_deg=62.0):
    """
    Create CONTAIN-03 first-person helmet-cam rig:
      - `CONTAIN03_POV_Rig` (Empty for world position + sprint bob)
      - `CONTAIN03_AimTarget` (Empty that camera tracks smoothly!)
      - `CONTAIN03_Cam_16x9` (Camera parented to Rig, TRACK_TO AimTarget)
      - `CONTAIN03_Headlamp_Spot` (Cool-white 6200K headlamp parented to Camera)
    """
    rig = bpy.data.objects.new("CONTAIN03_POV_Rig", None)
    rig.empty_display_size = 0.35
    col.objects.link(rig)

    aim = bpy.data.objects.new("CONTAIN03_AimTarget", None)
    aim.empty_display_type = "SPHERE"
    aim.empty_display_size = 0.25
    col.objects.link(aim)

    cam_d = bpy.data.cameras.new("CONTAIN03_Cam_16x9")
    cam_d.lens = lens
    cam_d.clip_start = 0.03
    cam_d.clip_end = 150.0
    cam_d.dof.use_dof = False  # Sharp mobile-friendly focus (zero EP02 blur!)
    cam = bpy.data.objects.new("CONTAIN03_Cam_16x9", cam_d)
    col.objects.link(cam)
    cam.parent = rig

    # TRACK_TO sits on `rig` so `cam.rotation_euler` cleanly applies local handheld running roll & heel-strike pitch jolt!
    trk = rig.constraints.new(type="TRACK_TO")
    trk.target = aim
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    # Cool-white tactical helmet headlamp mounted slightly right-top of lens
    ld = bpy.data.lights.new("CONTAIN03_Headlamp_Spot", type="SPOT")
    ld.energy = lamp_energy
    ld.color = (0.86, 0.94, 1.0)
    ld.spot_size = math.radians(lamp_spot_deg)
    ld.spot_blend = 0.58
    ld.shadow_soft_size = 0.14
    lamp = bpy.data.objects.new("CONTAIN03_Headlamp_Spot", ld)
    col.objects.link(lamp)
    lamp.parent = cam
    lamp.location = (0.06, 0.06, -0.02)

    bpy.context.scene.camera = cam
    return rig, cam, aim, lamp


def create_pov_left_scanner(col, parent_cam):
    """
    Create grounded 1st-person left Tyvek hazmat sleeve + black tactical glove holding a rugged 1998 Handheld Bio-Scanner
    peeking into the bottom-left corner of the POV frame (instantly grounds viewer as a real human specialist!).
    Parented to `parent_cam` (camera local space: -X left, -Y down, -Z forward).
    """
    root = bpy.data.objects.new("CONTAIN03_LeftScanner_Root", None)
    col.objects.link(root)
    root.parent = parent_cam
    # Natural left-hand ergonomics: screen (+Z) faces UPWARD (-rx) & INWARD toward viewer's eyes (+ry),
    # top leaning gently inward-right (-rz) from left forearm!
    root.location = (-0.240, -0.185, -0.455)
    root.rotation_euler = (math.radians(-22.0), math.radians(24.0), math.radians(-14.0))

    def _mat(name, rgba, rough=0.55, metal=0.0, em_col=None, em_str=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if em_col is not None and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Emission Strength"].default_value = em_str
        return m

    mat_case = _mat("POV_Scanner_OliveCase_Mat", (0.14, 0.19, 0.14, 1.0), rough=0.52, metal=0.45)
    mat_rubber = _mat("POV_Scanner_DarkRubber_Mat", (0.04, 0.045, 0.05, 1.0), rough=0.78, metal=0.05)
    mat_metal = _mat("POV_Scanner_DarkSteel_Mat", (0.18, 0.20, 0.22, 1.0), rough=0.38, metal=0.85)
    mat_led = _mat("POV_Scanner_RedLED_Mat", (1.0, 0.12, 0.08, 1.0), rough=0.2,
                   em_col=(1.0, 0.14, 0.08, 1.0), em_str=16.0)
    mat_sleeve = _mat("POV_LeftArm_TyvekSleeve_Mat", (0.72, 0.74, 0.76, 1.0), rough=0.72, metal=0.0)
    mat_glove = _mat("POV_LeftHand_TacticalGlove_Mat", (0.045, 0.048, 0.055, 1.0), rough=0.68, metal=0.08)

    # CRT screen material with packed crisp 512x512 bio-scan PNG
    mat_scr = bpy.data.materials.new("POV_Scanner_Screen_Mat")
    nt = mat_scr.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 2.4
    tex = nt.nodes.new("ShaderNodeTexImage")
    scr_path = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "ep03_handheld_scanner_screen.png")
    if os.path.exists(scr_path):
        img = bpy.data.images.load(scr_path, check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex.image = img
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = (0.12, 0.85, 0.35, 1.0)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    def _add_box(name, size, loc, rot=(0, 0, 0), mat=mat_case, bevel=0.004):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = name
        o.scale = size
        bpy.ops.object.transform_apply(scale=True)
        if bevel > 0.0:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
            bm.to_mesh(o.data)
            bm.free()
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(mat)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.parent = root
        o.location = loc
        o.rotation_euler = rot
        if hasattr(o, "visible_shadow"):
            o.visible_shadow = False
        return o

    def _add_cyl(name, r, h, loc, rot=(0, 0, 0), mat=mat_rubber, segs=16):
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = name
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(mat)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.parent = root
        o.location = loc
        o.rotation_euler = rot
        if hasattr(o, "visible_shadow"):
            o.visible_shadow = False
        return o

    # 1. Rugged 1998 Handheld Bio-Scanner Housing (11.5cm wide x 17cm tall x 3.6cm thick, face on +Z toward camera!)
    _add_box("POV_Scanner_Body",      (0.115, 0.170, 0.034), (0.0, 0.0, 0.0), mat=mat_case, bevel=0.006)
    _add_box("POV_Scanner_BumperTop", (0.124, 0.022, 0.040), (0.0, 0.078, 0.0), mat=mat_rubber, bevel=0.004)
    _add_box("POV_Scanner_BumperBot", (0.124, 0.022, 0.040), (0.0,-0.078, 0.0), mat=mat_rubber, bevel=0.004)
    _add_box("POV_Scanner_Bezel",     (0.098, 0.098, 0.008), (0.0, 0.022, 0.017), mat=mat_rubber, bevel=0.002)

    # Glowing CRT Screen Plane (facing +Z cleanly toward viewer's eyes)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    scr = bpy.context.active_object
    scr.name = "POV_Scanner_CRT_Screen"
    scr.scale = (0.088, 0.088, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    scr.data.materials.append(mat_scr)
    for c in list(scr.users_collection):
        c.objects.unlink(scr)
    col.objects.link(scr)
    scr.parent = root
    scr.location = (0.0, 0.022, 0.0218)
    if hasattr(scr, "visible_shadow"):
        scr.visible_shadow = False

    # Stubby top-left outer radio antenna + top-right gain knob + blinking red alert LED
    _add_cyl("POV_Scanner_AntennaBase", 0.0085, 0.016, (-0.040, 0.094, -0.004), (math.radians(90), 0, 0), mat=mat_metal)
    _add_cyl("POV_Scanner_AntennaRod",  0.0042, 0.072, (-0.040, 0.130, -0.004), (math.radians(90), 0, 0), mat=mat_rubber)
    _add_cyl("POV_Scanner_Knob",        0.010,  0.014, ( 0.036, 0.094,  0.000), (math.radians(90), 0, 0), mat=mat_metal)
    _add_cyl("POV_Scanner_AlertLED",    0.0055, 0.006, ( 0.040,-0.044,  0.018), (0, 0, 0), mat=mat_led)
    # 3 tactile keypad buttons below screen
    for bi, bx in enumerate((-0.030, 0.0, 0.030)):
        _add_box(f"POV_Scanner_Btn_{bi}", (0.018, 0.011, 0.008), (bx, -0.044, 0.018), mat=mat_rubber, bevel=0.0015)

    # 2. Realistic Left Gloved Hand gripping from behind/left (palm on back-left, thumb on left side bezel, fingers wrapping right!)
    _add_box("POV_LeftHand_Palm",    (0.068, 0.080, 0.036), (-0.044, -0.048, -0.024), (0, math.radians(-10), math.radians(10)), mat=mat_glove, bevel=0.012)
    # Left thumb resting naturally UP along the left rubber side bezel (screen facing viewer's eyes, NOT thumb-web!)
    _add_cyl("POV_LeftHand_Thumb",   0.0115, 0.052, (-0.062, -0.006, 0.006), (math.radians(82), math.radians(-8), math.radians(-6)), mat=mat_glove)
    # Wrapped fingertips peeking slightly around right edge of housing
    for fi, fy in enumerate((-0.022, -0.044, -0.066)):
        _add_cyl(f"POV_LeftHand_FingerTip_{fi}", 0.009, 0.024, (0.060, fy, -0.004), (0, math.radians(90), 0), mat=mat_glove)
    # Elastic wrist cuff + diagonal silver-gray Tyvek forearm extending down-left out of frame
    _add_cyl("POV_LeftArm_Cuff",    0.036, 0.028, (-0.070, -0.105, -0.028), (math.radians(66), math.radians(-16), math.radians(24)), mat=mat_rubber)
    _add_cyl("POV_LeftArm_Forearm", 0.044, 0.240, (-0.128, -0.200, -0.052), (math.radians(62), math.radians(-20), math.radians(28)), mat=mat_sleeve)

    # Subtle green screen bounce light so the glove/bezel catches realistic CRT glow in the dark cave!
    ld_s = bpy.data.lights.new("POV_Scanner_ScreenGlow", type="POINT")
    ld_s.energy = 0.65
    ld_s.color = (0.28, 1.0, 0.52)
    ld_s.shadow_soft_size = 0.06
    lo_s = bpy.data.objects.new("POV_Scanner_ScreenGlow", ld_s)
    col.objects.link(lo_s)
    lo_s.parent = root
    lo_s.location = (0.0, 0.02, 0.08)

    return root, mat_led


def create_pov_right_undertaker(col, parent_cam):
    """
    Create grounded 1st-person right Tyvek hazmat sleeve + black tactical glove gripping
    the antique crimson-blued `Prop_TheUndertaker_Revolver` (appended from ep03_props_showcase.blend)
    + blazing muzzle flash mesh & point light at barrel tip!
    Parented to `parent_cam` (camera local space: +X right, -Y down, -Z forward).
    """
    props_blend = os.path.join(MODELS_DIR, "ep03_props_showcase.blend")
    root = bpy.data.objects.new("CONTAIN03_RightGun_Root", None)
    col.objects.link(root)
    root.parent = parent_cam
    root.location = (0.195, -0.145, -0.42)
    root.rotation_euler = (math.radians(2.0), math.radians(10.0), math.radians(4.0))

    # Append high-detail `Prop_TheUndertaker_Revolver` hierarchy
    with bpy.data.libraries.load(props_blend, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Prop_TheUndertaker_Revolver" or n.startswith("Prop_TheUndertaker_Revolver_")]

    gun_root = None
    for obj in dt.objects:
        if obj is None:
            continue
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        if hasattr(obj, "visible_shadow"):
            obj.visible_shadow = False
        if obj.name == "Prop_TheUndertaker_Revolver":
            gun_root = obj

    if gun_root is not None:
        gun_root.parent = root
        # Revolver local +Y (barrel) -> camera -Z (forward) & local +Z (top sight) -> camera +Y (up) via rot_x = -90 deg!
        gun_root.location = (0.0, 0.0, 0.0)
        gun_root.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
        gun_root.scale = (1.12, 1.12, 1.12)

    def _mat(name, rgba, rough=0.65, metal=0.0):
        m = bpy.data.materials.get(name)
        if m:
            return m
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        return m

    mat_glove = _mat("POV_LeftHand_TacticalGlove_Mat", (0.045, 0.048, 0.055, 1.0), rough=0.68, metal=0.08)
    mat_rubber = _mat("POV_Scanner_DarkRubber_Mat", (0.04, 0.045, 0.05, 1.0), rough=0.78, metal=0.05)
    mat_sleeve = _mat("POV_LeftArm_TyvekSleeve_Mat", (0.72, 0.74, 0.76, 1.0), rough=0.72, metal=0.0)

    def _add_part(kind, name, params, loc, rot, mat):
        if kind == "box":
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
            o = bpy.context.active_object
            o.scale = params
            bpy.ops.object.transform_apply(scale=True)
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.008, segments=2, affect="EDGES")
            bm.to_mesh(o.data); bm.free()
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=params[0], depth=params[1], location=(0, 0, 0))
            o = bpy.context.active_object
        o.name = name
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(mat)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.parent = root
        o.location = loc
        o.rotation_euler = rot
        if hasattr(o, "visible_shadow"):
            o.visible_shadow = False
        return o

    # Gloved right hand gripping antique bone pistol grip + index finger on trigger + silver-gray Tyvek forearm
    _add_part("box", "POV_RightHand_GripPalm", (0.054, 0.082, 0.064), (0.008, -0.055, 0.052), (math.radians(-18), 0, 0), mat_glove)
    _add_part("cyl", "POV_RightHand_Thumb",    (0.011, 0.050),        (-0.022, -0.018, 0.036), (math.radians(102), 0, math.radians(-14)), mat_glove)
    _add_part("cyl", "POV_RightHand_TriggerF", (0.009, 0.044),        ( 0.022, -0.024, 0.010), (math.radians(88), 0, math.radians(16)), mat_glove)
    _add_part("cyl", "POV_RightArm_Cuff",      (0.036, 0.030),        ( 0.036, -0.095, 0.115), (math.radians(52), math.radians(16), math.radians(-18)), mat_rubber)
    _add_part("cyl", "POV_RightArm_Forearm",   (0.045, 0.260),        ( 0.095, -0.175, 0.215), (math.radians(48), math.radians(22), math.radians(-22)), mat_sleeve)

    # Sleek fiery orange-amber muzzle flash + muzzle point light at revolver barrel tip (0, +0.028, -0.265)!
    mat_mf = bpy.data.materials.new("POV_Undertaker_MuzzleFlash_Mat")
    mat_mf.use_nodes = True
    if hasattr(mat_mf, "surface_render_method"):
        mat_mf.surface_render_method = "BLENDED"
    nt_m = mat_mf.node_tree
    nt_m.nodes.clear()
    out_m = nt_m.nodes.new("ShaderNodeOutputMaterial")
    lw_m = nt_m.nodes.new("ShaderNodeLayerWeight")
    lw_m.inputs["Blend"].default_value = 0.45
    inv_m = nt_m.nodes.new("ShaderNodeMath"); inv_m.operation = "SUBTRACT"; inv_m.inputs[0].default_value = 1.0
    nt_m.links.new(lw_m.outputs["Facing"], inv_m.inputs[1])
    em_m = nt_m.nodes.new("ShaderNodeEmission")
    em_m.inputs["Color"].default_value = (1.0, 0.46, 0.06, 1.0)
    em_m.inputs["Strength"].default_value = 11.0
    tr_m = nt_m.nodes.new("ShaderNodeBsdfTransparent")
    mix_m = nt_m.nodes.new("ShaderNodeMixShader")
    nt_m.links.new(inv_m.outputs["Value"], mix_m.inputs["Fac"])
    nt_m.links.new(tr_m.outputs["BSDF"], mix_m.inputs[1])
    nt_m.links.new(em_m.outputs["Emission"], mix_m.inputs[2])
    nt_m.links.new(mix_m.outputs["Shader"], out_m.inputs["Surface"])

    mf_root = bpy.data.objects.new("POV_Undertaker_MuzzleFlash", None)
    col.objects.link(mf_root)
    mf_root.parent = root
    mf_root.location = (0.0, 0.028, -0.275)
    for fi, rz in enumerate((0, 60, 120)):
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.018, depth=0.10, location=(0, 0, 0))
        sp = bpy.context.active_object
        sp.name = f"POV_MuzzleSpike_{fi}"
        sp.scale = (0.45, 0.90, 0.85)
        sp.rotation_euler = (math.radians(-90), 0.0, math.radians(rz))
        sp.data.materials.append(mat_mf)
        for c in list(sp.users_collection):
            c.objects.unlink(sp)
        col.objects.link(sp)
        sp.parent = mf_root
        if hasattr(sp, "visible_shadow"):
            sp.visible_shadow = False

    # Sleek bullet tracer streak parented right to muzzle tip along local -Z (ALWAYS perfectly aligned with barrel!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.005, depth=3.2, location=(0, 0, -1.65))
    tr_b = bpy.context.active_object
    tr_b.name = "POV_Muzzle_BulletTracer"
    tr_b.data.materials.append(mat_mf)
    for c in list(tr_b.users_collection):
        c.objects.unlink(tr_b)
    col.objects.link(tr_b)
    tr_b.parent = mf_root
    if hasattr(tr_b, "visible_shadow"):
        tr_b.visible_shadow = False

    ld_m = bpy.data.lights.new("POV_Undertaker_MuzzleLight", type="POINT")
    ld_m.color = (1.0, 0.68, 0.24)
    ld_m.energy = 0.0
    ld_m.shadow_soft_size = 0.18
    lo_m = bpy.data.objects.new("POV_Undertaker_MuzzleLight", ld_m)
    col.objects.link(lo_m)
    lo_m.parent = mf_root

    return root, mf_root, ld_m


def render_rough_gif(out_gif, temp_frames_dir, keyframe_dir=None, keyframes=(), step=2, res=(640, 360), samples=8):
    """Fast EEVEE rough preview render -> 15fps animated GIF via ffmpeg palettegen + optional 720p keyframes."""
    scene = bpy.context.scene
    os.makedirs(temp_frames_dir, exist_ok=True)
    for f in os.listdir(temp_frames_dir):
        if f.endswith(".png"):
            os.remove(os.path.join(temp_frames_dir, f))

    old_rx, old_ry = scene.render.resolution_x, scene.render.resolution_y
    old_samp = getattr(scene.eevee, "taa_render_samples", 16)

    # 1. Fast low-res sequence for GIF
    scene.render.resolution_x, scene.render.resolution_y = res
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples

    idx = 0
    for fr in range(scene.frame_start, scene.frame_end + 1, step):
        scene.frame_set(fr)
        scene.render.filepath = os.path.join(temp_frames_dir, f"frame_{idx:04d}.png")
        bpy.ops.render.render(write_still=True)
        idx += 1

    # Assemble crisp palette-optimized GIF via ffmpeg (graceful fallback if ffmpeg missing on Windows)
    ffmpeg_exe = shutil.which("ffmpeg")
    if not ffmpeg_exe and os.path.exists("/opt/homebrew/bin/ffmpeg"):
        ffmpeg_exe = "/opt/homebrew/bin/ffmpeg"
    fps_gif = max(1, round(scene.render.fps / step))
    os.makedirs(os.path.dirname(out_gif), exist_ok=True)
    if ffmpeg_exe:
        cmd = [
            ffmpeg_exe, "-y",
            "-framerate", str(fps_gif),
            "-i", os.path.join(temp_frames_dir, "frame_%04d.png"),
            "-vf", f"fps={fps_gif},scale={res[0]}:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3",
            out_gif,
        ]
        subprocess.run(cmd, check=True)
    else:
        print(f"[WARN] ffmpeg not found in PATH; PNG sequence saved at {temp_frames_dir} (skipping GIF encode).")

    # 2. Optional 1280x720 QA keyframes
    if keyframe_dir and keyframes:
        os.makedirs(keyframe_dir, exist_ok=True)
        scene.render.resolution_x, scene.render.resolution_y = 1280, 720
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for fr, fname in keyframes:
            scene.frame_set(fr)
            scene.render.filepath = os.path.join(keyframe_dir, fname)
            bpy.ops.render.render(write_still=True)

    # Restore scene render settings before saving
    scene.render.resolution_x, scene.render.resolution_y = old_rx, old_ry
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = old_samp
    print(f"[ROUGH GIF READY] {out_gif} ({idx} frames @ {fps_gif}fps)")
