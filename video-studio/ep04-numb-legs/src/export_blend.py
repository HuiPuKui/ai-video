"""Export EP04 scenes (A/B/C) into ready-to-preview .blend files with Layout UI, Camera view, and synced audio.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
      --python ep04-numb-legs/src/export_blend.py -- --aspect 9x16 --scene all
"""
import sys
from pathlib import Path
import bpy

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
OUT_DIR = ROOT / 'blend'
AUDIO_WAV = ROOT / 'audio' / 'ep04_full_master.wav'

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def clear_scene_keep_ui():
    """Reset to default Blender UI workspaces while emptying all default scene data."""
    bpy.ops.wm.read_factory_settings(use_empty=False)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for datablock in (
        bpy.data.meshes,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.materials,
        bpy.data.actions,
        bpy.data.node_groups,
        bpy.data.images,
        bpy.data.worlds,
    ):
        for item in list(datablock):
            if item.users == 0:
                datablock.remove(item)
    scene.world = None


def configure_preview_ui(scene):
    """Set Layout viewport to Camera + lit Material Preview, fast viewport EEVEE, and synced master audio."""
    scene.frame_set(scene.frame_start)
    scene.sync_mode = 'AUDIO_SYNC'
    scene.use_audio = True
    scene.use_audio_scrub = True

    if hasattr(scene.eevee, 'taa_samples'):
        scene.eevee.taa_samples = 8

    if scene.camera and scene.camera.data:
        scene.camera.data.show_passepartout = True
        scene.camera.data.passepartout_alpha = 0.85

    # Attach synced master audio track in VSE (after fps=30 is configured!)
    if AUDIO_WAV.exists():
        se = scene.sequence_editor or scene.sequence_editor_create()
        strips = se.strips if hasattr(se, 'strips') else se.sequences
        strips.new_sound('EP04_MasterAudio', str(AUDIO_WAV), 1, 0)

    # Pack small image textures so .blend is portable without embedding the 14MB wav
    for img in bpy.data.images:
        if img.source == 'FILE' and not img.packed_file:
            try:
                img.pack()
            except Exception:
                pass

    # Configure Layout workspace 3D Viewports to Camera + Lit Material Preview
    layout_ws = bpy.data.workspaces.get('Layout')
    if layout_ws and bpy.context.window:
        bpy.context.window.workspace = layout_ws
    for ws in bpy.data.workspaces:
        for screen in ws.screens:
            for area in screen.areas:
                if area.type == 'VIEW_3D':
                    for space in area.spaces:
                        if space.type == 'VIEW_3D':
                            space.region_3d.view_perspective = 'CAMERA'
                            space.shading.type = 'MATERIAL'
                            space.shading.use_scene_lights = True
                            space.shading.use_scene_world = True


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    aspect = '9x16'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    which = 'all'
    if '--scene' in argv:
        which = argv[argv.index('--scene') + 1].upper()
    return aspect, which


def export_one(tag, module_name, builder_name, aspect):
    mod = __import__(module_name)
    mod.clear_scene = clear_scene_keep_ui
    builder = getattr(mod, builder_name)
    scene = builder(aspect=aspect, samples=16)
    configure_preview_ui(scene)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f'{module_name}_{aspect}.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path), compress=True)
    print(f'SAVED [{tag}]: {out_path} (frames {scene.frame_start}..{scene.frame_end}, objs={len(bpy.data.objects)})', flush=True)


def main():
    aspect, which = parse_args()
    targets = [
        ('A', 'scene_act1_dorm', 'build_scene_a'),
        ('B', 'scene_act2_world', 'build_scene_b'),
        ('C', 'scene_act3_space_end', 'build_scene_c'),
    ]
    for tag, mod_name, fn_name in targets:
        if which in ('ALL', tag):
            export_one(tag, mod_name, fn_name, aspect)


if __name__ == '__main__':
    main()
