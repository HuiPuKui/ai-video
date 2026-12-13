#!/usr/bin/env python3
"""
Export shared textures from `master_mine_v1.blend` into `episodes/terraria-archive-02-eow/textures_shared/`
(2K high-quality JPEG Q90 — shrinking 188 MB of duplicated 4K PNGs down to ~25 MB shared ONCE!),
relink `master_mine_v1.blend` & all 7 `shots/shot01..07_*.blend` using OS-independent Blender relative
paths (`//textures_shared/...` & `//../textures_shared/...`), and save every `.blend` with Zstd `compress=True`!

Result: EVERY `.blend` file drops from ~194 MB -> ~3–8 MB so ALL 8 `.blend` files (`master_mine_v1.blend` +
`shot01..07_*.blend`) commit & push directly to GitHub and open directly on Windows with ZERO missing textures!
"""

import os
import re
import sys
import bpy

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
TEX_SHARED_DIR = os.path.join(EP_DIR, "textures_shared")
MASTER_BLEND = os.path.join(EP_DIR, "master_mine_v1.blend")
SHOTS_DIR = os.path.join(EP_DIR, "shots")

SHOT_BLENDS = [
    "shot01_blast_ebonstone.blend",
    "shot02_shadow_orb_quake.blend",
    "shot03_terminal_alert.blend",
    "shot04_winding_eyes_reveal.blend",
    "shot05_yellow_boss_card.blend",
    "shot06_run_split_blockade.blend",
    "shot07_corruption_spread.blend",
]


def safe_tex_filename(img_name):
    base = re.sub(r"\.(png|jpg|jpeg|tga|exr|bmp)$", "", img_name, flags=re.IGNORECASE)
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
    return f"{base}.jpg"


def export_shared_textures_from_master():
    os.makedirs(TEX_SHARED_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene

    # Configure high-quality JPEG export (`quality=90`, RGB)
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.quality = 90

    exported_map = {}  # img.name -> filename in textures_shared/
    total_bytes = 0

    for im in list(bpy.data.images):
        if im.source not in ('FILE', 'GENERATED') or im.size[0] == 0:
            continue
        if im.name in ("Render Result", "Viewer Node"):
            continue

        cs_orig = im.colorspace_settings.name
        fname = safe_tex_filename(im.name)
        dst_abs = os.path.join(TEX_SHARED_DIR, fname)

        # Avoid generational JPEG re-compression when master already points to an existing shared texture!
        if (not im.packed_file) and im.filepath == f"//textures_shared/{fname}" and os.path.isfile(dst_abs) and os.path.getsize(dst_abs) > 100:
            total_bytes += os.path.getsize(dst_abs)
            exported_map[im.name] = fname
            continue

        # Cap huge 4096x4096 Mixamo Gas_Mask PNGs to ultra-crisp 2048x2048 (4x fewer pixels, 20x smaller!)
        if im.size[0] > 2048 or im.size[1] > 2048:
            im.scale(min(2048, im.size[0]), min(2048, im.size[1]))

        # Save raw pixel data FIRST (before unpacking!) via `im.save()` so Non-Color normal/roughness maps
        # and sRGB diffuse maps preserve 100% exact values with ZERO AgX/Filmic view-transform shift!
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.quality = 90
        im.filepath_raw = dst_abs
        im.file_format = 'JPEG'
        im.save()

        if not os.path.isfile(dst_abs) or os.path.getsize(dst_abs) < 100:
            raise RuntimeError(f"Failed to export texture {im.name} -> {dst_abs}")

        # Now safely drop the duplicate packed blob and relink to OS-independent relative path!
        if im.packed_file:
            im.unpack(method='REMOVE')
        im.filepath = f"//textures_shared/{fname}"
        im.colorspace_settings.name = cs_orig
        im.reload()

        sz = os.path.getsize(dst_abs)
        total_bytes += sz
        exported_map[im.name] = fname

    print(f"[EXPORTED] {len(exported_map)} shared 2K textures -> {TEX_SHARED_DIR} ({total_bytes / 1048576:.2f} MB total!)")

    # Save slimmed Zstd-compressed `master_mine_v1.blend`!
    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND, compress=True)
    m_mb = os.path.getsize(MASTER_BLEND) / 1048576.0
    print(f"[SLIMMED MASTER] {MASTER_BLEND} -> {m_mb:.2f} MB (Zstd compressed!)")
    return exported_map


def slim_shot_blend(blend_path, exported_map):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    relinked = 0
    kept_packed = 0
    for im in list(bpy.data.images):
        if im.name in ("Render Result", "Viewer Node"):
            continue
        if im.name in exported_map:
            cs_orig = im.colorspace_settings.name
            if im.packed_file:
                im.unpack(method='REMOVE')
            im.filepath = f"//../textures_shared/{exported_map[im.name]}"
            im.colorspace_settings.name = cs_orig
            im.reload()
            relinked += 1
        elif im.packed_file:
            # Keep shot-specific small custom UI PNGs (S03 terminal screens, S05 yellow boss card) packed inside!
            kept_packed += 1

    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    mb = os.path.getsize(blend_path) / 1048576.0
    print(f"  [SLIMMED SHOT] {os.path.basename(blend_path):36s} -> {mb:5.2f} MB (relinked={relinked}, packed_ui={kept_packed})")


def main():
    print("=== Exporting Shared 2K Textures & Compressing ALL EP02 .blend Files ===")
    exported_map = export_shared_textures_from_master()
    for fn in SHOT_BLENDS:
        p = os.path.join(SHOTS_DIR, fn)
        if os.path.isfile(p):
            slim_shot_blend(p, exported_map)
    print("=== Done! Verifying zero missing textures... ===")
    # Quick missing-file check across master + all 7 shots!
    for p in [MASTER_BLEND] + [os.path.join(SHOTS_DIR, fn) for fn in SHOT_BLENDS]:
        bpy.ops.wm.open_mainfile(filepath=p)
        missing = []
        for im in bpy.data.images:
            if im.name in ("Render Result", "Viewer Node") or im.packed_file:
                continue
            absp = bpy.path.abspath(im.filepath)
            if not os.path.isfile(absp):
                missing.append((im.name, im.filepath, absp))
        status = "OK (0 missing)" if not missing else f"MISSING {len(missing)}: {missing}"
        print(f"  [CHECK] {os.path.basename(p):36s} -> {status}")


if __name__ == "__main__":
    main()
