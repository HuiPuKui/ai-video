"""Export self-contained real-time Blender preview .blend files for EP04 (Scene A, Scene B, Scene C)
with:
- Full standard Blender GUI preserved (Layout / Timeline)
- 3D Viewport snapped straight into Camera View + real-time Material Preview (press Spacebar for instant 30fps playback!)
- Packed textures (zero missing pink textures)
- Synced PCM WAV audio (`ep04_full_master.wav`) loaded directly in VSE at frame 0 with AUDIO_SYNC + scrubbing enabled!
- Optional `--aspect 9x16 | 16x9` (defaults to 9x16; easy 1-click toggle inside Blender Output Properties too!).
"""
import sys
from pathlib import Path
import bpy

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_WAV = ROOT / 'audio' / 'ep04_full_master.wav'

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import b_utils
import scene_act1_dorm
import scene_act2_world
import scene_act3_space_end


def clean_objects_keep_ui():
    """Reset to full Blender factory UI (keeping View3D + Timeline!), then clear default Cube/Light/Camera."""
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for lt in list(bpy.data.lights):
        bpy.data.lights.remove(lt)


def configure_interactive_preview(scene, frame_start, frame_end, aspect='9x16'):
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    scene.frame_set(frame_start)

    # Enable real-time audio playback + scrubbing! (In Blender 5.3: use_audio=True means PLAY AUDIO!)
    scene.use_audio = True
    scene.sync_mode = 'AUDIO_SYNC'
    scene.use_audio_scrub = True

    # Attach exact master WAV in Video Sequencer aligned at frame 0 WITH visible audio waveform!
    # NOTE: Do NOT use `strips or sequences` because an empty bpy_prop_collection is falsy in Python!
    if AUDIO_WAV.exists():
        if not scene.sequence_editor:
            scene.sequence_editor_create()
        strips = getattr(scene.sequence_editor, 'strips', None)
        if strips is None:
            strips = getattr(scene.sequence_editor, 'sequences', None)
        if strips is not None:
            for s in list(strips):
                strips.remove(s)
            snd = strips.new_sound('EP04_MasterAudio', str(AUDIO_WAV), channel=1, frame_start=0)
            snd.mute = False
            if hasattr(snd, 'show_waveform'):
                snd.show_waveform = True
            if hasattr(snd, 'volume'):
                snd.volume = 1.0

    # Pack single 3D prop textures (phone screens, posters, battery cards) BEFORE attaching 2226-frame overlay sequence!
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print(f'Warning pack_all: {e}')

    # Attach live 2D HUD + Speech Bubbles + Comic Pops + Subtitles PNG sequence as Camera FOREGROUND overlay!
    ov_first = ROOT / 'frames' / f'preview_ov_{aspect}' / 'ov_0000.png'
    if ov_first.exists() and scene.camera and scene.camera.data:
        cam_d = scene.camera.data
        cam_d.show_background_images = True
        for b in list(cam_d.background_images):
            cam_d.background_images.remove(b)
        img = bpy.data.images.load(str(ov_first), check_existing=True)
        img.source = 'SEQUENCE'
        bg = cam_d.background_images.new()
        bg.image = img
        bg.display_depth = 'FRONT'
        bg.frame_method = 'STRETCH'
        bg.alpha = 1.0
        iu = bg.image_user
        iu.frame_duration = 2226
        iu.frame_start = 0
        iu.frame_offset = -1
        iu.use_auto_refresh = True

    # Configure every 3D Viewport across ALL screens into Camera View + smooth Material Preview,
    # keeping the classic bottom Timeline scrub bar intact so the user can drag back and forth freely (with live audio scrubbing)!
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.region_3d.view_perspective = 'CAMERA'
                space.shading.type = 'MATERIAL'
                space.shading.use_scene_lights = True
                space.shading.use_scene_world = True
                space.overlay.show_relationship_lines = False
                space.overlay.show_extras = False
                space.overlay.show_floor = False
                space.overlay.show_axis_x = False
                space.overlay.show_axis_y = False


def main():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    aspect = '9x16'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    only_scene = 'ALL'
    if '--scene' in argv:
        only_scene = argv[argv.index('--scene') + 1].upper()

    # Monkey-patch clear_scene in all 3 modules so full Blender GUI is preserved!
    b_utils.clear_scene = clean_objects_keep_ui
    scene_act1_dorm.clear_scene = clean_objects_keep_ui
    scene_act2_world.clear_scene = clean_objects_keep_ui
    scene_act3_space_end.clear_scene = clean_objects_keep_ui

    targets = [
        ('A', 'EP04_SceneA_Dorm',     scene_act1_dorm.build_scene_a,      0,    631),
        ('B', 'EP04_SceneB_World',    scene_act2_world.build_scene_b,     632,  1449),
        ('C', 'EP04_SceneC_SpaceEnd', scene_act3_space_end.build_scene_c, 1450, 2225),
    ]

    for key, name, builder, f0, f1 in targets:
        if only_scene != 'ALL' and key != only_scene:
            continue
        scene = builder(aspect=aspect, samples=14)
        scene.name = name
        configure_interactive_preview(scene, f0, f1, aspect=aspect)
        out_p = BLEND_DIR / f'{name}_{aspect}.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(out_p), compress=True)
        print(f'SAVED BLEND: {out_p} (frames {f0}..{f1})', flush=True)


if __name__ == '__main__':
    main()
