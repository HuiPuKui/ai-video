"""Render a crisp 6-panel 16:9 widescreen preview contact sheet straight from `EP04_FULL_MERGED_16x9.blend`
(simultaneously verifying VSE SceneA+SceneB+SceneC stitching, ALPHA_OVER 16:9 HUD/bubbles/subtitles, and audio strip!).
"""
from pathlib import Path
import bpy
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / 'frames' / 'proofs_full'
OUT_DIR.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
se = scene.sequence_editor
strips = getattr(se, 'strips', None)
if strips is None:
    strips = getattr(se, 'sequences', None)
print('MERGED MASTER VERIFY:')
print('  use_audio:', scene.use_audio, '| sync_mode:', scene.sync_mode, '| scrub:', scene.use_audio_scrub)
for st in strips:
    print(f'  ch={st.channel} name={st.name} type={st.type} start={st.frame_start} end={st.frame_final_end} mute={st.mute}')

# Render 6 hero 16:9 frames across ALL 3 merged scenes (S01, S05 crawl, S07 stadium, S08 gate, S12 terrified space, S17 ending)!
frames = [20, 554, 858, 988, 1584, 2178]
scene.render.resolution_percentage = 50  # 960x540 super-fast crisp preview!
imgs = []
for f in frames:
    scene.frame_set(f)
    p = OUT_DIR / f'merged_16x9_f{f:04d}.png'
    scene.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    imgs.append(Image.open(p).resize((640, 360), Image.Resampling.LANCZOS))

sheet = Image.new('RGB', (640 * 2, 360 * 3), (10, 14, 24))
for i, im in enumerate(imgs):
    r, c = divmod(i, 2)
    sheet.paste(im, (c * 640, r * 360))
sheet_p = ROOT / 'frames' / 'ep04_16x9_preview_sheet.jpg'
sheet.save(sheet_p, quality=92)
print(f'16:9 MERGED PREVIEW SHEET READY: {sheet_p}')
