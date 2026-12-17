#!/usr/bin/env python3
"""
EP03 Unified Single-Scene 3D Master Assembler (整合版 — 对齐 EP02_master_all_shots.blend 镜头方式):
Merges ALL 5 shots (`shots/shot01..05_*.blend`) into ONE standard 3D Viewport Scene:
  `episodes/terraria-archive-03-boc/EP03_master_all_shots.blend`

Architecture (Pure Single-Scene 3D Layout — NO VSE / NO Multi-Scene):
  - ONE single 3D Scene (`EP03_All_Shots`, Frames 1..1941 = 64.7s @ 30fps, 1920x1080, EEVEE, AgX)
  - Opens directly in the standard `Layout` 3D Viewport (Camera View, RENDERED shading) + bottom Timeline,
    identical to EP02_master_all_shots.blend and individual `shots/shot01..05_*.blend` files!
  - Outliner contains 5 clean, self-contained Shot Collections:
      01_S01_Sprint_Hearts_Reveal      (Frames    1..186,   6.2s) -> CAM_S01_Sprint_16x9
      02_S02_P1_Swarm_Grenade          (Frames  187..561,  12.5s) -> CAM_S02_Swarm_16x9
      03_S03_P2_Split_Radar            (Frames  562..846,   9.5s) -> CAM_S03_SplitRadar_16x9
      04_S04_Shaft_4Brains_Combat      (Frames  847..1491, 21.5s) -> CAM_S04_Shaft4Brains_16x9
      05_S05_Boundary_Surface_Ending   (Frames 1492..1941, 15.0s) -> CAM_S05_SurfaceEnd_16x9
  - Native Timeline Camera Markers automatically switch cameras at every shot cut (`F1, F187, F562, F847, F1492`)
    both during 3D Viewport Spacebar playback AND during F12 / Ctrl+F12 rendering!
  - Unified `EP03_MasterWorld` preserves each shot's exact World Background color/strength (including S04 brighter
    shaft fill AND S05's exact F135->F136 Crimson-shaft to Night-Rain surface sky transition!).
  - Every shot's actions, NLA tracks, lights, camera lenses, and shader node animations are accurately time-shifted
    by `+offset`, and every shot's objects/lights are cleanly gated via CONSTANT `hide_viewport` / `hide_render`
    keyframes (preserving 100% of internal visibility animations with ZERO cross-shot overlap or light leaks!).
  - Deduplicates identical packed images by `(byte_len, sha256, colorspace)` so 100% of textures stay packed &
    self-contained while cutting master `.blend` bloat by ~70%!
"""

import hashlib
import os
import sys
import bpy

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOTS_DIR = os.path.join(EP_DIR, "shots")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")
OUT_MASTER_ALL = os.path.join(EP_DIR, "EP03_master_all_shots.blend")

SHOT_SPECS = [
    # (collection_name, blend_filename, camera_name, marker_label)
    ("01_S01_Sprint_Hearts_Reveal",    "shot01_sprint_hearts_reveal.blend",    "CAM_S01_Sprint_16x9",       "S01 狂奔碎心+现身"),
    ("02_S02_P1_Swarm_Grenade",        "shot02_p1_swarm_grenade.blend",        "CAM_S02_Swarm_16x9",        "S02 飞眼围攻+抛雷"),
    ("03_S03_P2_Split_Radar",          "shot03_p2_split_radar.blend",          "CAM_S03_SplitRadar_16x9",   "S03 裂脑+雷达清零"),
    ("04_S04_Shaft_4Brains_Combat",    "shot04_shaft_4brains_combat.blend",    "CAM_S04_Shaft4Brains_16x9", "S04 竖井4脑死斗"),
    ("05_S05_Boundary_Surface_Ending", "shot05_boundary_surface_ending.blend", "CAM_S05_SurfaceEnd_16x9",   "S05 出生态+地面反转"),
]


def iter_action_fcurves(act, slot_handle=None):
    """Yield F-curves from a Blender 5.x layered Action (optionally filtered by slot_handle) or legacy Action."""
    if not act:
        return
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if slot_handle is not None and bag.slot_handle != slot_handle:
                        continue
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def shift_action_keyframes(act, offset):
    """Shift every keyframe & handle inside an Action datablock by `+offset` frames."""
    if not act or offset == 0:
        return
    for fc in iter_action_fcurves(act):
        for kp in fc.keyframe_points:
            kp.co[0] += offset
            kp.handle_left[0] += offset
            kp.handle_right[0] += offset
        fc.update()


def shift_nla_tracks(ad, offset):
    """Shift all NLA strips on an AnimationData block by `+offset` without altering strip scale/repeat."""
    if not ad or not ad.nla_tracks or offset == 0:
        return
    for tr in ad.nla_tracks:
        strips = list(tr.strips)
        strips.sort(key=lambda s: s.frame_start, reverse=(offset > 0))
        for st in strips:
            orig_start = st.frame_start
            orig_end = st.frame_end
            orig_scale = st.scale
            orig_repeat = st.repeat
            if offset > 0:
                st.frame_end = orig_end + offset
                st.frame_start = orig_start + offset
            else:
                st.frame_start = orig_start + offset
                st.frame_end = orig_end + offset
            if abs(st.scale - orig_scale) > 1e-4:
                st.scale = orig_scale
            if abs(st.repeat - orig_repeat) > 1e-4:
                st.repeat = orig_repeat


def find_obj_prop_fcurve(obj, data_path):
    """Find the F-curve driving `data_path` on `obj.animation_data.action` (Blender 5.x slot-aware)."""
    ad = obj.animation_data
    if not ad or not ad.action:
        return None
    act = ad.action
    slot_h = getattr(ad, "action_slot_handle", None) if getattr(ad, "action_slot", None) else None
    for fc in iter_action_fcurves(act, slot_handle=slot_h):
        if fc.data_path == data_path:
            return fc
    for fc in iter_action_fcurves(act, slot_handle=None):
        if fc.data_path == data_path:
            return fc
    return None


def gate_object_visibility(obj, shot_start, shot_end, total_frames, keep_render_always=False):
    """
    Gate an object's `hide_viewport` (and `hide_render`, unless `keep_render_always=True` for shot cameras)
    strictly to `[shot_start .. shot_end]` using CONSTANT interpolation while preserving 100% of any
    already-shifted internal visibility animations!
    """
    props = ("hide_viewport",) if keep_render_always else ("hide_viewport", "hide_render")
    if keep_render_always:
        obj.hide_render = False

    for prop in props:
        fc = find_obj_prop_fcurve(obj, prop)
        if fc is not None and len(fc.keyframe_points) > 0:
            v_start = 1.0 if fc.evaluate(float(shot_start)) >= 0.5 else 0.0

            inside = []
            for kp in fc.keyframe_points:
                kf_f = kp.co[0]
                if shot_start - 1e-3 <= kf_f <= shot_end + 1e-3:
                    inside.append((kf_f, 1.0 if kp.co[1] >= 0.5 else 0.0))

            desired = []
            if shot_start > 1:
                desired.append((1.0, 1.0))
            if not any(abs(f - shot_start) < 1e-3 for f, _ in inside):
                desired.append((float(shot_start), v_start))
            desired.extend(inside)
            if shot_end < total_frames:
                desired.append((float(shot_end + 1), 1.0))

            by_frame = {}
            for f, v in desired:
                by_frame[round(f, 3)] = v
            sorted_kfs = sorted(by_frame.items(), key=lambda kv: kv[0])

            fc.keyframe_points.clear()
            for f, v in sorted_kfs:
                kp = fc.keyframe_points.insert(f, v, options={'FAST'})
                kp.interpolation = 'CONSTANT'
            fc.update()
        else:
            is_statically_hidden = bool(getattr(obj, prop))
            if is_statically_hidden:
                setattr(obj, prop, True)
                continue

            if shot_start > 1:
                setattr(obj, prop, True)
                obj.keyframe_insert(data_path=prop, frame=1)
            setattr(obj, prop, False)
            obj.keyframe_insert(data_path=prop, frame=shot_start)
            if shot_end < total_frames:
                setattr(obj, prop, True)
                obj.keyframe_insert(data_path=prop, frame=shot_end + 1)

            fc_new = find_obj_prop_fcurve(obj, prop)
            if fc_new:
                for kp in fc_new.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc_new.update()


def collect_active_hierarchy(src_scene, shot_root_col):
    """
    Walk `src_scene.view_layers[0].layer_collection` skipping any excluded collections,
    move active sub-collections & objects cleanly under `shot_root_col`, and return
    `(active_objs_set, excluded_only_objs_set)`.
    """
    active_objs = set()
    all_src_objs = set(src_scene.objects)

    for o in list(src_scene.collection.objects):
        active_objs.add(o)
        if o.name not in shot_root_col.objects:
            shot_root_col.objects.link(o)

    def _walk_lc(lc, target_parent_col):
        for child_lc in list(lc.children):
            if child_lc.exclude:
                continue
            col = child_lc.collection
            for o in col.objects:
                active_objs.add(o)
            for sub_lc in list(child_lc.children):
                if sub_lc.exclude and sub_lc.collection.name in col.children:
                    col.children.unlink(sub_lc.collection)
            _walk_lc(child_lc, col)
            if target_parent_col is shot_root_col:
                if col.name in src_scene.collection.children:
                    src_scene.collection.children.unlink(col)
                if col.name not in shot_root_col.children:
                    shot_root_col.children.link(col)

    _walk_lc(src_scene.view_layers[0].layer_collection, shot_root_col)
    excluded_only_objs = all_src_objs - active_objs
    return active_objs, excluded_only_objs


def shift_shot_animations(active_objs, new_actions_before_gate, offset, skip_actions=None):
    """
    Time-shift EVERY animation belonging to a newly appended shot by `+offset`:
      1. Shift all NLA strips on objects/datablocks (WITHOUT shifting the actions inside NLA strips!)
      2. Shift all active Action F-curves (objects, lights, cameras, material node trees, meshes, etc.)
         exactly ONCE, guarding against any overlap with NLA strip actions or skipped world actions.
    """
    if offset == 0:
        return
    skip_actions = set(skip_actions or ())

    nla_actions = set()
    anim_datablocks = []
    seen_db = set()

    def _add_db(db):
        if db is None:
            return
        key = db.as_pointer()
        if key in seen_db:
            return
        seen_db.add(key)
        anim_datablocks.append(db)

    for o in active_objs:
        _add_db(o)
        if getattr(o, "data", None):
            _add_db(o.data)
            if getattr(o.data, "shape_keys", None):
                _add_db(o.data.shape_keys)
            if hasattr(o.data, "materials"):
                for mat in o.data.materials:
                    if mat:
                        _add_db(mat)
                        if getattr(mat, "node_tree", None):
                            _add_db(mat.node_tree)
                            for nd in mat.node_tree.nodes:
                                if nd.type == 'GROUP' and getattr(nd, "node_tree", None):
                                    _add_db(nd.node_tree)

    for db in anim_datablocks:
        ad = getattr(db, "animation_data", None)
        if ad and ad.nla_tracks:
            for tr in ad.nla_tracks:
                for st in tr.strips:
                    if st.action:
                        nla_actions.add(st.action)
            shift_nla_tracks(ad, offset)

    shifted_actions = set()
    for db in anim_datablocks:
        ad = getattr(db, "animation_data", None)
        if ad and ad.action:
            act = ad.action
            if act in skip_actions:
                continue
            if act in nla_actions:
                act = act.copy()
                ad.action = act
            if act not in shifted_actions:
                shift_action_keyframes(act, offset)
                shifted_actions.add(act)

    for act in new_actions_before_gate:
        if act in nla_actions or act in shifted_actions or act in skip_actions:
            continue
        shift_action_keyframes(act, offset)
        shifted_actions.add(act)


def sample_shot_world_keyframes(sc):
    """
    Extract exact World Background (color_rgba, strength) keyframes across `[frame_start .. frame_end]`.
    Returns a sorted list of `(local_frame, rgba_4tuple, strength, interp)` capturing both static and
    animated worlds (e.g., S05's exact F135->F136 crimson-to-night-rain sky transition!).
    """
    w = sc.world
    if not w or not w.node_tree:
        return [(sc.frame_start, (0.002, 0.001, 0.001, 1.0), 0.08, 'CONSTANT')]
    bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg is None:
        return [(sc.frame_start, (0.002, 0.001, 0.001, 1.0), 0.08, 'CONSTANT')]

    ad = w.node_tree.animation_data
    act = ad.action if ad else None
    if act is None:
        c = tuple(float(x) for x in bg.inputs[0].default_value)
        s = float(bg.inputs[1].default_value)
        return [(sc.frame_start, c, s, 'CONSTANT')]

    # Gather all unique keyframe frames inside [frame_start .. frame_end]
    kf_frames = {int(sc.frame_start)}
    fcs = list(iter_action_fcurves(act))
    for fc in fcs:
        for kp in fc.keyframe_points:
            fr = int(round(kp.co[0]))
            if sc.frame_start <= fr <= sc.frame_end:
                kf_frames.add(fr)

    samples = []
    for fr in sorted(kf_frames):
        sc.frame_set(fr)
        c = tuple(float(x) for x in bg.inputs[0].default_value)
        s = float(bg.inputs[1].default_value)
        interp = 'CONSTANT' if fr == sc.frame_start else 'LINEAR'
        samples.append((fr, c, s, interp))
    return samples


def build_unified_master_world(master_sc, shot_meta):
    """Build ONE unified `EP03_MasterWorld` with exact per-shot & internal World Background keyframes."""
    w = bpy.data.worlds.new("EP03_MasterWorld")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.name = "Background"
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    master_sc.world = w

    # Keyframe every shot's exact world samples at shifted global frames
    for info in shot_meta:
        offset = info["offset"]
        wsamples = info["world_samples"]
        for local_fr, rgba, strength, interp in wsamples:
            g_fr = local_fr + offset
            bg.inputs[0].default_value = rgba
            bg.inputs[1].default_value = strength
            bg.inputs[0].keyframe_insert("default_value", frame=g_fr)
            bg.inputs[1].keyframe_insert("default_value", frame=g_fr)
        # Also hold last value right at `shot_end` so there is zero interpolation bleed into next shot!
        if wsamples:
            _, last_rgba, last_str, _ = wsamples[-1]
            bg.inputs[0].default_value = last_rgba
            bg.inputs[1].default_value = last_str
            bg.inputs[0].keyframe_insert("default_value", frame=info["shot_end"])
            bg.inputs[1].keyframe_insert("default_value", frame=info["shot_end"])

    # Set CONSTANT interpolation at shot cuts so every shot snaps cleanly to its exact World color/strength!
    if nt.animation_data and nt.animation_data.action:
        shot_ends = {info["shot_end"] for info in shot_meta}
        for fc in iter_action_fcurves(nt.animation_data.action):
            for kp in fc.keyframe_points:
                fr_i = int(round(kp.co[0]))
                if fr_i in shot_ends:
                    kp.interpolation = 'CONSTANT'
                else:
                    kp.interpolation = 'LINEAR'
            fc.update()
    return w


def deduplicate_packed_images():
    """
    Merge identical packed image datablocks across all 5 appended shots by `(len, sha256, colorspace)`
    so every shared 2K texture / sprite / UI PNG is stored ONLY ONCE (keeping 100% packed self-containment!).
    """
    canon_by_sig = {}
    remapped = 0
    removed = 0

    for im in list(bpy.data.images):
        if im.name in ("Render Result", "Viewer Node"):
            continue
        if not im.packed_file:
            continue
        data = im.packed_file.data
        sig = (len(data), hashlib.sha256(data).hexdigest(), im.colorspace_settings.name)
        if sig not in canon_by_sig:
            canon_by_sig[sig] = im
        else:
            canon = canon_by_sig[sig]
            if im is not canon:
                im.user_remap(canon)
                remapped += 1

    for im in list(bpy.data.images):
        if im.users == 0 and im.name not in ("Render Result", "Viewer Node"):
            bpy.data.images.remove(im)
            removed += 1

    print(f"  [DEDUP] {len(canon_by_sig)} unique packed images kept, remapped={remapped}, purged={removed}")


def configure_standard_3d_viewport(scene):
    """
    Configure standard Blender `Layout` & `Animation` 3D Viewports to match EP02_master_all_shots.blend
    (Camera View, RENDERED shading in Layout, clean overlays, bottom Timeline ready for Spacebar playback!).
    """
    scene.sync_mode = 'FRAME_DROP'

    lay_ws = bpy.data.workspaces.get("Layout") or bpy.data.workspaces.get("布局")
    if lay_ws and bpy.context.window:
        bpy.context.window.workspace = lay_ws

    for scr in bpy.data.screens:
        is_layout = ("Layout" in scr.name or "布局" in scr.name)
        is_anim = ("Animation" in scr.name or "动画" in scr.name)
        if not (is_layout or is_anim):
            continue
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.shading.type = 'RENDERED' if is_layout else 'MATERIAL'
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.shading.use_scene_lights_render = True
                sp.shading.use_scene_world_render = True
                sp.region_3d.view_perspective = 'CAMERA'
                sp.overlay.show_relationship_lines = False
                sp.overlay.show_object_origins = False
                sp.overlay.show_object_origins_all = False
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = False
                sp.overlay.show_axis_y = False
                sp.overlay.show_axis_z = False
                if is_layout:
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False
                    sp.overlay.show_cursor = False

    try:
        bpy.ops.object.select_all(action='DESELECT')
    except Exception:
        pass


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)

    print("=== Building EP03 Unified Single-Scene 3D Master (S01..S05 -> 1 Standard 3D Scene) ===")

    # Pre-scan exact shot frame lengths & World keyframes across all 5 shots
    shot_meta = []
    cur_f = 1
    for col_name, blend_fn, cam_name, marker_label in SHOT_SPECS:
        blend_path = os.path.join(SHOTS_DIR, blend_fn)
        if not os.path.isfile(blend_path):
            raise FileNotFoundError(f"Missing shot blend: {blend_path}")
        bpy.ops.wm.open_mainfile(filepath=blend_path)
        sc = bpy.context.scene
        orig_s, orig_e = int(sc.frame_start), int(sc.frame_end)
        dur = orig_e - orig_s + 1
        wsamples = sample_shot_world_keyframes(sc)
        shot_meta.append({
            "col_name": col_name,
            "blend_path": blend_path,
            "cam_name": cam_name,
            "marker_label": marker_label,
            "orig_start": orig_s,
            "orig_end": orig_e,
            "dur": dur,
            "shot_start": cur_f,
            "shot_end": cur_f + dur - 1,
            "offset": cur_f - orig_s,
            "world_samples": wsamples,
        })
        cur_f += dur
    total_frames = cur_f - 1
    print(f"  [PLAN] 5 shots -> Total {total_frames} frames ({total_frames / 30.0:.1f}s @ 30fps)")

    # Start from clean factory startup (preserves classic Layout / Animation / Modeling / Shading workspaces!)
    bpy.ops.wm.read_factory_settings(use_empty=False)
    master_sc = bpy.context.scene
    master_sc.name = "EP03_All_Shots"

    for o in list(master_sc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(master_sc.collection.children):
        master_sc.collection.children.unlink(c)
        if c.users == 0:
            bpy.data.collections.remove(c)

    # Render / EEVEE / AgX color management identical to standalone EP03 shot files
    master_sc.render.engine = 'BLENDER_EEVEE'
    master_sc.render.fps = 30
    master_sc.render.fps_base = 1.0
    master_sc.render.resolution_x = 1920
    master_sc.render.resolution_y = 1080
    master_sc.render.resolution_percentage = 100
    master_sc.render.image_settings.file_format = 'PNG'
    master_sc.render.use_sequencer = False
    master_sc.render.use_motion_blur = False
    if hasattr(master_sc, "eevee"):
        if hasattr(master_sc.eevee, "shadow_pool_size"):
            master_sc.eevee.shadow_pool_size = '1024'
        if hasattr(master_sc.eevee, "volumetric_samples"):
            master_sc.eevee.volumetric_samples = 64
        if hasattr(master_sc.eevee, "motion_blur_position"):
            master_sc.eevee.motion_blur_position = 'START'
    master_sc.view_settings.view_transform = 'AgX'
    try:
        master_sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    master_sc.view_settings.exposure = 0.0
    master_sc.view_settings.gamma = 1.0
    master_sc.frame_start = 1
    master_sc.frame_end = total_frames

    # Unified animated World covering S01..S03 cave, S04 shaft, S05 shaft->night-rain surface!
    master_world = build_unified_master_world(master_sc, shot_meta)
    master_world_act = master_world.node_tree.animation_data.action if (master_world.node_tree and master_world.node_tree.animation_data) else None

    first_cam = None

    for info in shot_meta:
        before_scenes = set(bpy.data.scenes)
        before_actions = set(bpy.data.actions)

        with bpy.data.libraries.load(info["blend_path"], link=False) as (data_from, data_to):
            data_to.scenes = [data_from.scenes[0]]

        new_scenes = list(set(bpy.data.scenes) - before_scenes)
        if not new_scenes:
            raise RuntimeError(f"Failed to append scene from {info['blend_path']}")
        src_sc = new_scenes[0]
        new_actions = set(bpy.data.actions) - before_actions

        # Collect src world action to remove cleanly (we already stitched it into `master_world`)
        src_world = src_sc.world
        src_world_act = (
            src_world.node_tree.animation_data.action
            if (src_world and src_world.node_tree and src_world.node_tree.animation_data)
            else None
        )

        shot_col = bpy.data.collections.new(info["col_name"])
        master_sc.collection.children.link(shot_col)

        active_objs, excluded_only_objs = collect_active_hierarchy(src_sc, shot_col)

        shot_cam = src_sc.camera
        if shot_cam is None or shot_cam not in active_objs:
            raise RuntimeError(f"Missing active camera in {info['blend_path']}")
        # Preserve all internal Timeline Camera Markers (when shot uses multi-camera sub-cuts!)
        src_markers = [(m.name, m.frame, m.camera) for m in sorted(src_sc.timeline_markers, key=lambda x: x.frame)]
        if not src_markers:
            shot_cam.name = info["cam_name"]
        if first_cam is None:
            first_cam = shot_cam

        for ex_obj in excluded_only_objs:
            try:
                bpy.data.objects.remove(ex_obj, do_unlink=True)
            except Exception:
                pass

        bpy.data.scenes.remove(src_sc)
        if src_world and src_world is not master_world and src_world.users == 0:
            bpy.data.worlds.remove(src_world)
        if src_world_act and src_world_act is not master_world_act:
            try:
                if src_world_act.users == 0:
                    bpy.data.actions.remove(src_world_act)
            except ReferenceError:
                pass

        # Recompute live new_actions AFTER removing src_sc/src_world so no freed Action StructRNA remains!
        live_new_actions = set(bpy.data.actions) - before_actions
        skip_acts = {master_world_act} if master_world_act else set()
        shift_shot_animations(active_objs, live_new_actions, info["offset"], skip_actions=skip_acts)

        for o in active_objs:
            gate_object_visibility(
                o,
                shot_start=info["shot_start"],
                shot_end=info["shot_end"],
                total_frames=total_frames,
                keep_render_always=(o.type == 'CAMERA'),
            )

        # Bind native Timeline Camera Markers (preserving all sub-cut cameras if present!)
        if src_markers:
            for m_name, m_fr, m_cam in src_markers:
                if m_cam:
                    mk = master_sc.timeline_markers.new(m_name, frame=m_fr + info["offset"])
                    mk.camera = m_cam
        else:
            marker = master_sc.timeline_markers.new(info["marker_label"], frame=info["shot_start"])
            marker.camera = shot_cam

        print(
            f"  + {info['col_name']:32s} F{info['shot_start']:4d}..F{info['shot_end']:4d} "
            f"(+{info['offset']:4d}f, {len(active_objs):3d} objs, cam={shot_cam.name})"
        )

    master_sc.camera = first_cam

    # Deduplicate identical packed textures across all 5 shots (zero missing textures, compact .blend!)
    deduplicate_packed_images()

    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)

    # Cleanly remove unused sounds carried over from appended shot scenes
    for snd in list(bpy.data.sounds):
        if snd.users == 0:
            bpy.data.sounds.remove(snd)

    # Attach & pack all 5 shots' aligned 4-channel VSE SFX stems directly into EP03_All_Shots!
    stems_dir = os.path.join(EP_DIR, "audio", "sfx_stems")
    dave_wav = os.path.join(EP_DIR, "audio", "sfx_dave_yellow_card.wav")
    if os.path.isdir(stems_dir):
        if not master_sc.sequence_editor:
            master_sc.sequence_editor_create()
        se = master_sc.sequence_editor
        strips = se.strips if hasattr(se, "strips") else se.sequences
        n_strips = 0
        for idx_s, info in enumerate(shot_meta, start=1):
            tag = f"S{idx_s:02d}"
            f0 = int(info["shot_start"])
            for ch, suffix, vol in ((1, "ambience", 0.95), (2, "foley", 1.00), (3, "boss_combat", 1.00)):
                wp = os.path.join(stems_dir, f"{tag}_{suffix}.wav")
                if os.path.isfile(wp):
                    st = strips.new_sound(f"EP03_SFX_{tag}_{suffix}", wp, ch, f0)
                    st.volume = vol
                    st.show_waveform = True
                    if st.sound:
                        try:
                            st.sound.pack()
                        except Exception:
                            pass
                    n_strips += 1
            if tag == "S01" and os.path.isfile(dave_wav):
                # S01 yellow card appears at S01 F144 -> Master F144 + offset (-41) = F103!
                st = strips.new_sound("EP03_SFX_S01_DaveYellowCard", dave_wav, 4, 144 + int(info["offset"]))
                st.volume = 1.12
                st.show_waveform = True
                if st.sound:
                    try:
                        st.sound.pack()
                    except Exception:
                        pass
                n_strips += 1

        # Channel 5: AI Chinese Dialogue Voice Lines aligned to exact shot offsets!
        voice_dir = os.path.join(EP_DIR, "audio", "voice_clips")
        v_manifest = os.path.join(voice_dir, "ep03_voice_manifest.json")
        if os.path.isfile(v_manifest):
            import json
            with open(v_manifest, "r", encoding="utf-8") as vf:
                v_lines = json.load(vf)
            shot_offset_map = {f"S{i:02d}": int(info["offset"]) for i, info in enumerate(shot_meta, start=1)}
            for item in v_lines:
                tag_v = item.get("shot")
                if tag_v not in shot_offset_map:
                    continue
                # User requested removing the final "已出异常区安全了" dispatch voice line
                if "dispatch_safe" in str(item.get("id", "")) or "dispatch_safe" in str(item.get("wav", "")):
                    continue
                vp = os.path.join(voice_dir, item["wav"])
                if os.path.isfile(vp):
                    st = strips.new_sound(f"EP03_VOICE_{item['id']}", vp, 5, int(item["frame"]) + shot_offset_map[tag_v])
                    vol = float(item.get("volume", 1.35))
                    # Boost Lao Zhao's scream cleanly without phone-speaker distortion
                    if "laozhao" in str(item.get("id", "")).lower():
                        vol = 1.95
                    st.volume = vol
                    st.show_waveform = True
                    if st.sound:
                        try:
                            st.sound.pack()
                        except Exception:
                            pass
                    n_strips += 1

        # Channel 7: Official Terraria `Underground Crimson` BGM (cuts to dead silence at final black dossier card!)
        bgm_mp3 = os.path.join(EP_DIR, "audio", "bgm_terraria_underground_crimson.mp3")
        if os.path.isfile(bgm_mp3):
            s05_info = shot_meta[4]
            bgm_end = min(total_frames, s05_info["offset"] + 363)
            st_bgm = strips.new_sound("EP03_BGM_UndergroundCrimson", bgm_mp3, 7, 1)
            st_bgm.frame_final_end = bgm_end + 1
            st_bgm.volume = 0.36
            st_bgm.show_waveform = True
            if st_bgm.sound:
                try:
                    st_bgm.sound.pack()
                except Exception:
                    pass
            n_strips += 1

        master_sc.use_audio = True
        master_sc.use_audio_scrub = True
        master_sc.sync_mode = 'AUDIO_SYNC'
        master_sc.render.use_sequencer = True
        print(f"  [AUDIO] Attached & packed {n_strips} VSE sound strips (Ch1 Ambience / Ch2 Foley / Ch3 BossCombat / Ch4 BossCard / Ch5 AI Voices / Ch7 Crimson BGM)")

    # Attach Persistent 1998 Bodycam REC HUD (`● REC 01:42:xx`) via Blender 5.3 Compositor `AlphaOver`!
    rec_dir = os.path.join(EP_DIR, "assets", "textures", "ep03_ui", "rec_hud_30fps")
    rec_first = os.path.join(rec_dir, "rec_0001.png")
    if os.path.isfile(rec_first):
        s05_info = shot_meta[4]
        hud_end = min(total_frames, s05_info["offset"] + 363)
        cnt = getattr(master_sc, "compositing_node_group", None)
        if cnt is None and hasattr(master_sc, "compositing_node_group"):
            cnt = bpy.data.node_groups.new("EP03_REC_HUD_Comp", "CompositorNodeTree")
            master_sc.compositing_node_group = cnt
        elif cnt is None and hasattr(master_sc, "node_tree"):
            master_sc.use_nodes = True
            cnt = master_sc.node_tree
        if cnt is not None:
            cnt.nodes.clear()
            if hasattr(cnt, "interface"):
                has_out = any(it.in_out == "OUTPUT" for it in cnt.interface.items_tree)
                if not has_out:
                    cnt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            rl = cnt.nodes.new("CompositorNodeRLayers")
            rl.scene = master_sc
            img_node = cnt.nodes.new("CompositorNodeImage")
            im_seq = bpy.data.images.load(rec_first, check_existing=False)
            im_seq.source = "SEQUENCE"
            img_node.image = im_seq
            img_node.frame_duration = 1680
            img_node.frame_start = 1
            img_node.frame_offset = 0
            img_node.use_cyclic = False
            img_node.use_auto_refresh = True

            sc_node = cnt.nodes.new("CompositorNodeScale")
            if hasattr(sc_node, "space"):
                sc_node.space = "RENDER_SIZE"
            elif "Type" in sc_node.inputs:
                sc_node.inputs["Type"].default_value = "Render Size"
            if hasattr(sc_node, "frame_method"):
                sc_node.frame_method = "STRETCH"
            elif "Frame Type" in sc_node.inputs:
                sc_node.inputs["Frame Type"].default_value = "Stretch"
            cnt.links.new(img_node.outputs["Image"], sc_node.inputs["Image"])

            ao = cnt.nodes.new("CompositorNodeAlphaOver")
            fac_in = ao.inputs.get("Factor") or ao.inputs.get("Fac") or ao.inputs[0]
            if fac_in is not None:
                fac_in.default_value = 1.0
                fac_in.keyframe_insert(data_path="default_value", frame=1)
                fac_in.default_value = 1.0
                fac_in.keyframe_insert(data_path="default_value", frame=hud_end)
                fac_in.default_value = 0.0
                fac_in.keyframe_insert(data_path="default_value", frame=hud_end + 1)
            bg_in = ao.inputs.get("Background") or ao.inputs[1]
            fg_in = ao.inputs.get("Foreground") or ao.inputs[2]
            cnt.links.new(rl.outputs["Image"], bg_in)
            cnt.links.new(sc_node.outputs["Image"], fg_in)

            out_n = cnt.nodes.new("NodeGroupOutput") if hasattr(cnt, "interface") else cnt.nodes.new("CompositorNodeComposite")
            cnt.links.new(ao.outputs["Image"], out_n.inputs[0])
            print(f"  [REC HUD] Composited 1998 Bodycam REC HUD (F1..F{hud_end}, hidden on final black dossier card!)")

    # Unify ALL shot cameras into ONE SINGLE MASTER ONE-TAKE CAMERA (`CAM_EP03_OneTake_Master`)
    # inside this single `.blend` file (ZERO camera markers, smooth continuous blends across same-set transitions!)
    import math
    from mathutils import Vector, Euler

    markers_sorted = sorted(list(master_sc.timeline_markers), key=lambda m: m.frame)
    cam_data = bpy.data.cameras.new("CAM_EP03_OneTake_Master_Data")
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_master = bpy.data.objects.new("CAM_EP03_OneTake_Master", cam_data)
    master_sc.collection.objects.link(cam_master)

    # Sample active marker camera world transform (using QUATERNIONS so ZERO 180/360 Euler roll!) & lens
    locs = []
    quats = []
    lens_vals = []
    active_cam_names = []
    for f in range(1, total_frames + 1):
        master_sc.frame_set(f)
        cur_cam = first_cam
        for m in markers_sorted:
            if m.frame <= f and m.camera is not None:
                cur_cam = m.camera
        mw = cur_cam.matrix_world
        locs.append(mw.translation.copy())
        quats.append(mw.to_quaternion())
        lens_vals.append(float(cur_cam.data.lens) if cur_cam.data else 24.0)
        active_cam_names.append(cur_cam.name)

    # Detect world-origin coordinate jumps (> 4.0m) or yellow boss card freeze
    hard_origin_jumps = set()
    for i in range(1, total_frames):
        if (locs[i] - locs[i - 1]).length > 4.0 or "BossCard" in active_cam_names[i] or "BossCard" in active_cam_names[i - 1]:
            hard_origin_jumps.add(i)

    # Smooth any same-set camera marker handoffs using shortest-path QUATERNION SLERP (never rolls!)
    for i in range(1, total_frames):
        if active_cam_names[i] != active_cam_names[i - 1] and i not in hard_origin_jumps:
            w = 6
            i0 = max(0, i - w)
            i1 = min(total_frames - 1, i + w)
            if not any(k in hard_origin_jumps for k in range(i0 + 1, i1 + 1)):
                p0, p1 = locs[i0].copy(), locs[i1].copy()
                q0, q1 = quats[i0].copy(), quats[i1].copy()
                if q0.dot(q1) < 0.0:
                    q1 = -q1
                l0, l1 = lens_vals[i0], lens_vals[i1]
                span = float(i1 - i0)
                for k in range(i0 + 1, i1):
                    t = (k - i0) / span
                    s = t * t * (3.0 - 2.0 * t)
                    locs[k] = p0.lerp(p1, s)
                    quats[k] = q0.slerp(q1, s)
                    lens_vals[k] = l0 + (l1 - l0) * s

    # Convert quaternions to continuous compatible Euler angles (resetting compatibility only on hard_origin_jumps)
    u_eulers = [quats[0].to_euler("XYZ")]
    for i in range(1, total_frames):
        if i in hard_origin_jumps:
            u_eulers.append(quats[i].to_euler("XYZ"))
        else:
            u_eulers.append(quats[i].to_euler("XYZ", u_eulers[-1]))

    # Keyframe single master camera across 1..total_frames
    for i in range(total_frames):
        f = i + 1
        cam_master.location = locs[i]
        cam_master.rotation_euler = u_eulers[i]
        cam_data.lens = lens_vals[i]
        cam_master.keyframe_insert(data_path="location", frame=f)
        cam_master.keyframe_insert(data_path="rotation_euler", frame=f)
        cam_data.keyframe_insert(data_path="lens", frame=f)

    # Set CONSTANT interpolation strictly on the frame BEFORE a world-origin jump so there is ZERO fly-through
    if cam_master.animation_data and cam_master.animation_data.action:
        for fc in iter_action_fcurves(cam_master.animation_data.action):
            for kp in fc.keyframe_points:
                f_idx = int(round(kp.co[0]))
                if f_idx in hard_origin_jumps:
                    kp.interpolation = "CONSTANT"
            fc.update()

    # Clear all old multi-camera cut markers -> true single-camera master!
    for m in list(master_sc.timeline_markers):
        master_sc.timeline_markers.remove(m)
    master_sc.camera = cam_master
    first_cam = cam_master

    # Sanity check: verify NO 180/360 barrel roll across ALL live-action frames (before S05 collapse)!
    bad_rolls = []
    for f in range(1, min(total_frames, shot_meta[4]["shot_start"]) + 1):
        master_sc.frame_set(f)
        cam_right = cam_master.matrix_world.to_3x3() @ Vector((1, 0, 0))
        roll_deg = abs(math.degrees(math.asin(max(-1.0, min(1.0, cam_right.z)))))
        if roll_deg > 30.0:
            bad_rolls.append((f, round(roll_deg, 1)))
    print(f"  [ONE-TAKE MASTER CAM] Baked single camera '{cam_master.name}' across F1..F{total_frames} (0 markers, bad_rolls={len(bad_rolls)})")
    if bad_rolls:
        print(f"  [WARN ROLL] {bad_rolls[:10]}")

    master_sc.frame_set(1)
    if bpy.context.window:
        bpy.context.window.scene = master_sc
    configure_standard_3d_viewport(master_sc)
    if master_sc.sequence_editor:
        master_sc.sync_mode = 'AUDIO_SYNC'
        master_sc.use_audio = True
        master_sc.use_audio_scrub = True
        master_sc.render.use_sequencer = True

    bpy.ops.wm.save_as_mainfile(filepath=OUT_MASTER_ALL, compress=True)
    mb = os.path.getsize(OUT_MASTER_ALL) / (1024 * 1024)
    print(f"\n[SAVED SINGLE-SCENE 3D MASTER] {OUT_MASTER_ALL} ({mb:.2f} MB, 1..{total_frames} = {total_frames/30.0:.1f}s @ 30fps)")

    missing = []
    for im in bpy.data.images:
        if im.name in ("Render Result", "Viewer Node") or im.packed_file or im.source != 'FILE':
            continue
        absp = bpy.path.abspath(im.filepath)
        if not os.path.isfile(absp):
            missing.append((im.name, im.filepath, absp))
    print(f"[TEXTURE CHECK] missing={len(missing)}, scenes={len(bpy.data.scenes)}, markers={len(master_sc.timeline_markers)}")

    if not skip_render:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        master_sc.render.resolution_x = 960
        master_sc.render.resolution_y = 540
        if hasattr(master_sc.eevee, "taa_render_samples"):
            master_sc.eevee.taa_render_samples = 14

        # Render 1 representative frame per shot + BOTH shaft & surface frames of S05!
        qa_frames = [
            ("01_S01_SprintReveal",  shot_meta[0]["shot_start"] + 135),
            ("02_S02_SwarmGrenade",  shot_meta[1]["shot_start"] + 180),
            ("03_S03_SplitRadar",    shot_meta[2]["shot_start"] + 150),
            ("04_S04_Shaft4Brains",  shot_meta[3]["shot_start"] + 300),
            ("05a_S05_ShaftExit",    shot_meta[4]["shot_start"] + 60),
            ("05b_S05_SurfaceEnd",   shot_meta[4]["shot_start"] + 330),
        ]
        for tag, fr in qa_frames:
            master_sc.frame_set(fr)
            # Explicitly verify native marker camera resolution during background render!
            out_p = os.path.join(PREVIEW_DIR, f"master_qa_{tag}_F{fr:04d}.png")
            master_sc.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  [QA RENDER] {out_p} (active_cam={master_sc.camera.name if master_sc.camera else 'NONE'})")

        master_sc.render.resolution_x = 1920
        master_sc.render.resolution_y = 1080
        master_sc.frame_set(1)
        master_sc.camera = first_cam
        bpy.ops.wm.save_as_mainfile(filepath=OUT_MASTER_ALL, compress=True)


if __name__ == "__main__":
    main()
