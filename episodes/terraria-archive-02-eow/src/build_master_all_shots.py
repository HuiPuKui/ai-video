#!/usr/bin/env python3
"""
EP02 Unified Single-Scene 3D Master Assembler (整合版):
Merges ALL 7 shots (`shots/shot01..07_*.blend`) into ONE standard 3D Viewport Scene
matching the exact editing & playback experience of the individual shot `.blend` files:
  `episodes/terraria-archive-02-eow/EP02_master_all_shots.blend`

Architecture (Pure Single-Scene 3D Layout — NO VSE / NO Multi-Scene):
  - ONE single 3D Scene (`EP02_All_Shots`, Frames 1..1677 = 55.9s @ 30fps, 1920x1080, EEVEE, AgX)
  - Opens directly in the standard `Layout` 3D Viewport (Camera View, RENDERED shading) + bottom Timeline,
    identical to opening any individual `shots/shot01..07_*.blend` file!
  - Outliner contains 7 clean, self-contained Shot Collections:
      01_S01_Blast_Ebonstone       (Frames    1..165,   5.5s) -> CAM_S01_Blast_16x9
      02_S02_ShadowOrb_Quake       (Frames  166..315,   5.0s) -> CAM_S02_ShadowOrb_16x9
      03_S03_Terminal_Alert        (Frames  316..465,   5.0s) -> CAM_S03_Terminal_16x9
      04_S04_WindingEyes_Reveal    (Frames  466..765,  10.0s) -> CAM_S04_WindingEyes_16x9
      05_S05_Yellow_BossCard       (Frames  766..807,   1.4s) -> CAM_S05_BossCard_16x9
      06_S06_RunSplit_Blockade     (Frames  808..1407, 20.0s) -> CAM_S06_RunSplit_16x9
      07_S07_Corruption_Spread     (Frames 1408..1677,  9.0s) -> CAM_S07_Corruption_16x9
  - Native Timeline Camera Markers automatically switch cameras at every shot cut (`F1, F166, F316, ...`)
    both during 3D Viewport Spacebar playback AND during F12 / Ctrl+F12 rendering!
  - Every shot's actions, NLA tracks, lights, camera lenses, and shader node animations are accurately
    time-shifted to its exact frame window, and each shot's objects/lights/volumes are cleanly gated via
    CONSTANT `hide_viewport` / `hide_render` keyframes (preserving 100% of every shot's internal visibility
    animations while eliminating any cross-shot overlap or stray lighting).
  - Deduplicates all shared `textures_shared/` 2K JPEGs into clean OS-independent `//textures_shared/...`
    relative paths (preserving packed S03/S05 UI PNGs), saved Zstd-compressed for macOS & Windows.
"""

import os
import bpy

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOTS_DIR = os.path.join(EP_DIR, "shots")
TEX_SHARED_DIR = os.path.join(EP_DIR, "textures_shared")
OUT_MASTER_ALL = os.path.join(EP_DIR, "EP02_master_all_shots.blend")

SHOT_SPECS = [
    # (collection_name, blend_filename, camera_name, marker_label)
    ("01_S01_Blast_Ebonstone",    "shot01_blast_ebonstone.blend",     "CAM_S01_Blast_16x9",       "S01 炸紫石"),
    ("02_S02_ShadowOrb_Quake",    "shot02_shadow_orb_quake.blend",    "CAM_S02_ShadowOrb_16x9",   "S02 碎紫球+地震"),
    ("03_S03_Terminal_Alert",     "shot03_terminal_alert.blend",      "CAM_S03_Terminal_16x9",    "S03 复古终端告警"),
    ("04_S04_WindingEyes_Reveal", "shot04_winding_eyes_reveal.blend", "CAM_S04_WindingEyes_16x9", "S04 扭曲复眼现身"),
    ("05_S05_Yellow_BossCard",    "shot05_yellow_boss_card.blend",    "CAM_S05_BossCard_16x9",    "S05 警示黄Boss卡"),
    ("06_S06_RunSplit_Blockade",  "shot06_run_split_blockade.blend",  "CAM_S06_RunSplit_16x9",    "S06 狂奔1变2封路"),
    ("07_S07_Corruption_Spread",  "shot07_corruption_spread.blend",   "CAM_S07_Corruption_16x9",  "S07 残镜腐化蔓延"),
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
        # Shift right-to-left when moving forward so strips on the same track never collide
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
            # Belt-and-suspenders guard in case Blender adjusted scale slightly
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
    # Fallback without slot filter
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
            # Evaluate the shot's own intended state right at shot_start (after +offset shift)
            v_start = 1.0 if fc.evaluate(float(shot_start)) >= 0.5 else 0.0

            # Keep only internal keyframes inside [shot_start .. shot_end]
            inside = []
            for kp in fc.keyframe_points:
                kf_f = kp.co[0]
                if shot_start - 1e-3 <= kf_f <= shot_end + 1e-3:
                    inside.append((kf_f, 1.0 if kp.co[1] >= 0.5 else 0.0))

            # Build clean gated keyframe list
            desired = []
            if shot_start > 1:
                desired.append((1.0, 1.0))  # Hidden before this shot begins
            # Ensure exact state at shot_start
            if not any(abs(f - shot_start) < 1e-3 for f, _ in inside):
                desired.append((float(shot_start), v_start))
            desired.extend(inside)
            if shot_end < total_frames:
                desired.append((float(shot_end + 1), 1.0))  # Hidden immediately after this shot ends

            # Deduplicate by frame (keep last) and sort
            by_frame = {}
            for f, v in desired:
                by_frame[round(f, 3)] = v
            sorted_kfs = sorted(by_frame.items(), key=lambda kv: kv[0])

            # Rewrite keyframe points cleanly on this F-curve
            fc.keyframe_points.clear()
            for f, v in sorted_kfs:
                kp = fc.keyframe_points.insert(f, v, options={'FAST'})
                kp.interpolation = 'CONSTANT'
            fc.update()
        else:
            # No internal visibility F-curve: check static visibility in the source shot
            is_statically_hidden = bool(getattr(obj, prop))
            if is_statically_hidden:
                # Stay hidden throughout the entire episode (e.g. Miner_Headlamp_Beam or hidden S07 actors)
                setattr(obj, prop, True)
                continue

            # Statically visible during this shot -> gate strictly to [shot_start .. shot_end]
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
    Walk `src_scene.view_layers[0].layer_collection` skipping any excluded collections
    (such as `03_S01_Ebonstone_Wall_Intact` in S02..S07!), move active sub-collections &
    objects cleanly under `shot_root_col`, and return `(active_objs_set, excluded_only_objs_set)`.
    """
    active_objs = set()
    all_src_objs = set(src_scene.objects)

    # First handle any objects linked directly to the source scene's master collection
    for o in list(src_scene.collection.objects):
        active_objs.add(o)
        if o.name not in shot_root_col.objects:
            shot_root_col.objects.link(o)

    def _walk_lc(lc, target_parent_col):
        for child_lc in list(lc.children):
            if child_lc.exclude:
                continue
            col = child_lc.collection
            # Record active objects inside this non-excluded collection subtree
            # (taking care not to include nested excluded child collections!)
            for o in col.objects:
                active_objs.add(o)
            # Detach excluded sub-collections from `col` so they don't tag along
            for sub_lc in list(child_lc.children):
                if sub_lc.exclude and sub_lc.collection.name in col.children:
                    col.children.unlink(sub_lc.collection)
            # Recurse into active sub-collections
            _walk_lc(child_lc, col)
            # Move top-level active collections under `shot_root_col`
            if target_parent_col is shot_root_col:
                if col.name in src_scene.collection.children:
                    src_scene.collection.children.unlink(col)
                if col.name not in shot_root_col.children:
                    shot_root_col.children.link(col)

    _walk_lc(src_scene.view_layers[0].layer_collection, shot_root_col)

    excluded_only_objs = all_src_objs - active_objs
    return active_objs, excluded_only_objs


def shift_shot_animations(active_objs, new_actions_before_gate, offset):
    """
    Time-shift EVERY animation belonging to a newly appended shot by `+offset`:
      1. Shift all NLA strips on objects/datablocks (WITHOUT shifting the actions inside NLA strips!)
      2. Shift all active Action F-curves (objects, lights, cameras, material node trees, curves, meshes, etc.)
         exactly ONCE, guarding against any overlap with NLA strip actions.
    """
    if offset == 0:
        return

    # Collect all datablocks belonging to this shot + all actions used by NLA strips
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

    # Step 1: Collect NLA strip actions & shift all NLA strips
    for db in anim_datablocks:
        ad = getattr(db, "animation_data", None)
        if ad and ad.nla_tracks:
            for tr in ad.nla_tracks:
                for st in tr.strips:
                    if st.action:
                        nla_actions.add(st.action)
            shift_nla_tracks(ad, offset)

    # Step 2: Shift every active Action on shot datablocks (copying if ever shared with an NLA strip)
    shifted_actions = set()
    for db in anim_datablocks:
        ad = getattr(db, "animation_data", None)
        if ad and ad.action:
            act = ad.action
            if act in nla_actions:
                act = act.copy()
                ad.action = act
            if act not in shifted_actions:
                shift_action_keyframes(act, offset)
                shifted_actions.add(act)

    # Step 3: Shift any remaining newly-appended non-NLA actions not caught above (safety net)
    for act in new_actions_before_gate:
        if act in nla_actions or act in shifted_actions:
            continue
        shift_action_keyframes(act, offset)
        shifted_actions.add(act)


def deduplicate_shared_images():
    """
    Merge all duplicate `textures_shared/<file>` image datablocks across the 7 appended shots
    into ONE canonical image per `(filename, colorspace)` with clean relative path
    `//textures_shared/<file>`, preserving packed S03/S05 UI PNGs with normalized relative paths!
    """
    canonical_by_file = {}
    remapped = 0
    removed = 0

    for im in list(bpy.data.images):
        if im.name in ("Render Result", "Viewer Node"):
            continue
        if im.packed_file:
            norm_p = (im.filepath or "").replace("\\", "/")
            if "assets/props/" in norm_p:
                im.filepath = "//" + norm_p[norm_p.index("assets/props/"):]
            continue
        if im.source != 'FILE' or not im.filepath:
            continue

        norm_p = im.filepath.replace("\\", "/")
        if "textures_shared/" not in norm_p:
            continue
        fname = norm_p.split("textures_shared/")[-1]
        dst_abs = os.path.join(TEX_SHARED_DIR, fname)
        if not os.path.isfile(dst_abs):
            continue

        rel_p = f"//textures_shared/{fname}"
        cs_name = im.colorspace_settings.name
        key = (fname, cs_name)

        if key not in canonical_by_file:
            im.filepath = rel_p
            im.colorspace_settings.name = cs_name
            canonical_by_file[key] = im
        else:
            canon = canonical_by_file[key]
            im.user_remap(canon)
            remapped += 1

    for im in list(bpy.data.images):
        if im.users == 0 and im.name not in ("Render Result", "Viewer Node"):
            bpy.data.images.remove(im)
            removed += 1

    for canon in canonical_by_file.values():
        try:
            canon.reload()
        except Exception:
            pass

    print(f"  [DEDUP] {len(canonical_by_file)} canonical shared textures, remapped={remapped}, purged={removed}")


def configure_standard_3d_viewport(scene):
    """
    Configure the standard Blender `Layout` & `Animation` 3D Viewports to match the EXACT look & feel
    of the individual `shots/shot01..07_*.blend` files (from `ep02_shot_utils.configure_shot_viewport`)!
    """
    scene.sync_mode = 'FRAME_DROP'

    # Keep standard `Layout` workspace active (matching individual shot blends!)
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
    print("=== Building EP02 Unified Single-Scene 3D Master (S01..S07 -> 1 Standard 3D Scene) ===")

    # Pre-scan exact shot frame lengths so we know `total_frames` before gating!
    shot_meta = []
    cur_f = 1
    for col_name, blend_fn, cam_name, marker_label in SHOT_SPECS:
        blend_path = os.path.join(SHOTS_DIR, blend_fn)
        if not os.path.isfile(blend_path):
            raise FileNotFoundError(f"Missing shot blend: {blend_path}")
        # Read frame range cleanly via lightweight metadata pass
        bpy.ops.wm.open_mainfile(filepath=blend_path)
        sc = bpy.context.scene
        orig_s, orig_e = int(sc.frame_start), int(sc.frame_end)
        dur = orig_e - orig_s + 1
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
        })
        cur_f += dur
    total_frames = cur_f - 1
    print(f"  [PLAN] 7 shots -> Total {total_frames} frames ({total_frames / 30.0:.1f}s @ 30fps)")

    # Start from clean factory startup (preserves classic Layout/Animation/Modeling/Shading workspaces!)
    bpy.ops.wm.read_factory_settings(use_empty=False)
    master_sc = bpy.context.scene
    master_sc.name = "EP02_All_Shots"

    # Remove default Cube, Light, Camera & empty default Collection
    for o in list(master_sc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(master_sc.collection.children):
        master_sc.collection.children.unlink(c)
        if c.users == 0:
            bpy.data.collections.remove(c)

    # Configure render/EEVEE/color settings identically to individual shot files
    master_sc.render.engine = 'BLENDER_EEVEE'
    master_sc.render.fps = 30
    master_sc.render.fps_base = 1.0
    master_sc.render.resolution_x = 1920
    master_sc.render.resolution_y = 1080
    master_sc.render.resolution_percentage = 100
    master_sc.render.image_settings.file_format = 'PNG'
    master_sc.render.use_sequencer = False
    master_sc.render.use_motion_blur = True
    master_sc.render.motion_blur_shutter = 0.45
    if hasattr(master_sc, "eevee"):
        if hasattr(master_sc.eevee, "shadow_pool_size"):
            master_sc.eevee.shadow_pool_size = '1024'
        if hasattr(master_sc.eevee, "volumetric_samples"):
            master_sc.eevee.volumetric_samples = 64
        # START shutter samples [F .. F+0.45] -> zero ghosting at exact shot cuts!
        if hasattr(master_sc.eevee, "motion_blur_position"):
            master_sc.eevee.motion_blur_position = 'START'
    master_sc.view_settings.view_transform = 'AgX'
    try:
        master_sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    master_sc.view_settings.exposure = 0.15
    master_sc.view_settings.gamma = 1.0
    master_sc.frame_start = 1
    master_sc.frame_end = total_frames

    # Append each shot, drop excluded collections, shift all animations by +offset, gate visibility, bind Camera Marker!
    first_cam = None
    canonical_world = None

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

        # Adopt the shared dark underground World from Shot 01 (all 7 shots use identical MineUndergroundWorld!)
        if canonical_world is None and src_sc.world is not None:
            canonical_world = src_sc.world
            master_sc.world = canonical_world

        # Create clean parent Collection for this shot right under Scene Collection
        shot_col = bpy.data.collections.new(info["col_name"])
        master_sc.collection.children.link(shot_col)

        active_objs, excluded_only_objs = collect_active_hierarchy(src_sc, shot_col)

        # Rename & record the shot's primary camera
        shot_cam = src_sc.camera
        if shot_cam is None or shot_cam not in active_objs:
            raise RuntimeError(f"Missing active camera in {info['blend_path']}")
        shot_cam.name = info["cam_name"]
        if first_cam is None:
            first_cam = shot_cam

        # Remove objects that lived ONLY inside excluded collections (e.g. Intact Ebonstone Wall in S02..S07)
        for ex_obj in excluded_only_objs:
            try:
                bpy.data.objects.remove(ex_obj, do_unlink=True)
            except Exception:
                pass

        # Remove temporary appended Scene (all active collections/objects are now cleanly in `master_sc`)
        src_world = src_sc.world
        bpy.data.scenes.remove(src_sc)
        if src_world and src_world is not canonical_world and src_world.users == 0:
            bpy.data.worlds.remove(src_world)

        # Shift all animations (NLA strips + object/light/camera/material-nodetree Actions) by +offset!
        shift_shot_animations(active_objs, new_actions, info["offset"])

        # Gate every active object's visibility strictly to [shot_start .. shot_end]
        for o in active_objs:
            gate_object_visibility(
                o,
                shot_start=info["shot_start"],
                shot_end=info["shot_end"],
                total_frames=total_frames,
                keep_render_always=(o == shot_cam),
            )

        # Bind native Timeline Camera Marker at `shot_start` so 3D Viewport & Render auto-cut seamlessly!
        marker = master_sc.timeline_markers.new(info["marker_label"], frame=info["shot_start"])
        marker.camera = shot_cam

        print(
            f"  + {info['col_name']:28s} F{info['shot_start']:4d}..F{info['shot_end']:4d} "
            f"(+{info['offset']:4d}f, {len(active_objs):3d} objs, -{len(excluded_only_objs):2d} excl, cam={shot_cam.name})"
        )

    master_sc.camera = first_cam

    # Deduplicate all shared 2K textures -> clean //textures_shared/... relative paths!
    deduplicate_shared_images()

    # Clean up any unreferenced collections left behind from excluded branches
    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)

    # Land on F40 (Lao Zhou mid-pickaxe swing in S01) & configure standard 3D Viewport Layout!
    master_sc.frame_set(40)
    if bpy.context.window:
        bpy.context.window.scene = master_sc
    configure_standard_3d_viewport(master_sc)

    # Save Zstd-compressed unified master!
    bpy.ops.wm.save_as_mainfile(filepath=OUT_MASTER_ALL, compress=True)
    mb = os.path.getsize(OUT_MASTER_ALL) / (1024 * 1024)
    print(f"\n[SAVED SINGLE-SCENE 3D MASTER] {OUT_MASTER_ALL} ({mb:.2f} MB, 1..{total_frames} = {total_frames/30.0:.1f}s @ 30fps)")

    # Verify zero missing textures!
    missing = []
    for im in bpy.data.images:
        if im.name in ("Render Result", "Viewer Node") or im.packed_file or im.source != 'FILE':
            continue
        absp = bpy.path.abspath(im.filepath)
        if not os.path.isfile(absp):
            missing.append((im.name, im.filepath, absp))
    print(f"[TEXTURE CHECK] missing={len(missing)}, scenes={len(bpy.data.scenes)}, markers={len(master_sc.timeline_markers)}")


if __name__ == "__main__":
    main()
