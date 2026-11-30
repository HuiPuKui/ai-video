"""Merge EP04 Scene A (0..631), Scene B (632..1449), and Scene C (1450..2225) into ONE All-In-One Master .blend
(`EP04_FULL_MERGED_9x16.blend` and `EP04_FULL_MERGED_16x9.blend`) with:
- Single seamless 74.2s timeline (frames 0..2225)
- Channel 1: Full synced PCM WAV master music & SFX (`EP04_MasterAudio`) with waveform visible & audible!
- Channel 2: All 3 3D Scenes stitched seamlessly in Blender Video Sequencer (`SceneA` -> `SceneB` -> `SceneC`)!
- Channel 3: Live 2D HUD + 1% Battery + Location Pill + Speech Bubbles + Comic Pops + Subtitles (ALPHA_OVER)!
- Opens directly into Blender's Sequencer + Preview + Scrub Bar layout (Spacebar = watch entire 74.2s with sound!).
"""
import sys
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parent.parent
BLEND_DIR = ROOT / 'blend'
AUDIO_WAV = ROOT / 'audio' / 'ep04_full_master.wav'


def build_merged(aspect='9x16'):
    # Use Blender's official built-in Video_Editing template (100% factory-valid PREVIEW + SEQUENCER UI, ZERO area.type crash!)
    bpy.ops.wm.read_factory_settings(app_template='Video_Editing')
    res_x, res_y = (1080, 1920) if aspect == '9x16' else (1920, 1080)

    # Append all 3 scenes from their freshly-built .blend files
    scene_specs = [
        ('EP04_SceneA_Dorm',     0,    631),
        ('EP04_SceneB_World',    632,  1449),
        ('EP04_SceneC_SpaceEnd', 1450, 2225),
    ]
    loaded_scenes = []
    for sname, f0, f1 in scene_specs:
        bp = BLEND_DIR / f'{sname}_{aspect}.blend'
        with bpy.data.libraries.load(str(bp), link=False) as (data_from, data_to):
            data_to.scenes = [sname] if sname in data_from.scenes else data_from.scenes[:1]
        sc = bpy.data.scenes.get(sname) or data_to.scenes[0]
        sc.name = sname
        # Mute individual sub-scene audio so ONLY the Master Edit audio plays cleanly without echo!
        if sc.sequence_editor:
            st_col = getattr(sc.sequence_editor, 'strips', None)
            if st_col is None:
                st_col = getattr(sc.sequence_editor, 'sequences', None)
            if st_col is not None:
                for st in list(st_col):
                    st_col.remove(st)
        # Hide camera foreground overlay in sub-scenes (Master VSE applies Channel 3 ALPHA_OVER cleanly!)
        if sc.camera and sc.camera.data:
            sc.camera.data.show_background_images = False
        loaded_scenes.append((sc, f0, f1))

    # Configure Master Edit Scene (frames 0..2225, 30fps, AUDIO_SYNC, unmuted!)
    master = bpy.context.scene
    master.name = f'EP04_Master_{aspect}'
    master.render.resolution_x = res_x
    master.render.resolution_y = res_y
    master.render.resolution_percentage = 50  # Fast buttery-smooth VSE real-time preview (full 100% used on final export!)
    master.render.fps = 30
    # Switch VSE Scene Strip preview from grey 'SOLID' to full color 'MATERIAL' preview!
    if hasattr(master.render, 'sequencer_gl_preview'):
        master.render.sequencer_gl_preview = 'MATERIAL'
    # Also copy each material's Base Color to its viewport diffuse_color so even 'SOLID' mode shows full colors!
    for mat in bpy.data.materials:
        if mat.use_nodes and mat.node_tree:
            bsdf = mat.node_tree.nodes.get('Principled BSDF')
            if bsdf and 'Base Color' in bsdf.inputs:
                c = bsdf.inputs['Base Color'].default_value
                mat.diffuse_color = (c[0], c[1], c[2], 1.0)
    master.frame_start = 0
    master.frame_end = 2225
    master.frame_set(0)
    master.use_audio = True
    master.sync_mode = 'AUDIO_SYNC'
    master.use_audio_scrub = True

    if not master.sequence_editor:
        master.sequence_editor_create()
    strips = getattr(master.sequence_editor, 'strips', None)
    if strips is None:
        strips = getattr(master.sequence_editor, 'sequences', None)
    for s in list(strips):
        strips.remove(s)

    # Channel 1: Full Master WAV Audio (0..2225) with visible waveform!
    snd = strips.new_sound('EP04_MasterAudio', str(AUDIO_WAV), channel=1, frame_start=0)
    snd.mute = False
    snd.volume = 1.0
    if hasattr(snd, 'show_waveform'):
        snd.show_waveform = True

    # Channel 2: 3 Seamless 3D Scene Strips stitched back-to-back (`0..631`, `632..1449`, `1450..2225`)!
    for sc, f0, f1 in loaded_scenes:
        sc.frame_start = f0
        sc.frame_end = f1
        st = strips.new_scene(sc.name, sc, channel=2, frame_start=f0)
        st.scene_input = 'CAMERA'
        if hasattr(st, 'use_sequencer'):
            st.use_sequencer = False

    # Channel 3: Live 2D HUD + 1% Battery + Speech Bubbles + Comic Pops + Subtitles Sequence (ALPHA_OVER)!
    ov_dir = ROOT / 'frames' / f'preview_ov_{aspect}'
    ov_files = sorted(ov_dir.glob('ov_*.png'))
    if ov_files:
        ov_st = strips.new_image('EP04_HUD_Subtitles', str(ov_files[0]), channel=3, frame_start=0)
        for p in ov_files[1:]:
            ov_st.elements.append(p.name)
        ov_st.blend_type = 'ALPHA_OVER'
        ov_st.frame_final_duration = len(ov_files)
        # Overlay PNGs are 0.5x scale (540x960 / 960x540) for buttery 30fps scrubbing -> scale 2x to fill 100%!
        if hasattr(ov_st, 'transform') and ov_st.transform:
            ov_st.transform.scale_x = 2.0
            ov_st.transform.scale_y = 2.0

    # Configure existing factory Video Editing areas cleanly (NEVER mutate area.type in --background mode!)
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'SEQUENCE_EDITOR':
                sp = area.spaces.active
                if sp.view_type == 'PREVIEW':
                    if hasattr(sp, 'scene_strip_display'):
                        sp.scene_strip_display = 'MATERIAL'
                elif sp.view_type == 'SEQUENCER':
                    if hasattr(sp, 'show_waveforms'):
                        sp.show_waveforms = True
    if hasattr(master, 'sequence_editor') and hasattr(master.sequence_editor, 'preview_shading'):
        try:
            master.sequence_editor.preview_shading = 'MATERIAL'
        except Exception:
            pass

    out_p = BLEND_DIR / f'EP04_FULL_MERGED_{aspect}.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_p), compress=True)
    print(f'SAVED MERGED MASTER: {out_p} | strips={len(strips)} | audio={master.use_audio}', flush=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    aspect = 'both'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    if aspect in ('9x16', 'both'):
        build_merged('9x16')
    if aspect in ('16x9', 'both'):
        build_merged('16x9')


if __name__ == '__main__':
    main()
