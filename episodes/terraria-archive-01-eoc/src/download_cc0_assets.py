"""
Download CC0 photorealistic assets from Poly Haven public API for Terraria Archive #01 (Pacific Northwest Forest).
All assets are CC0 (Public Domain, free for commercial use).
"""

import json
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
ASSET_DIR = os.path.join(EP_DIR, "assets")
TEX_DIR = os.path.join(ASSET_DIR, "textures")
MOD_DIR = os.path.join(ASSET_DIR, "models")
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(MOD_DIR, exist_ok=True)

TEXTURES = [
    ("mud_forest", "2k"),
    ("brown_mud_rocks_01", "2k"),
    ("forest_ground_04", "2k"),
    ("pine_bark", "2k"),
    ("brown_planks_09", "2k"),
    ("dark_wooden_planks", "2k"),
    ("rusty_corrugated_iron", "2k"),
    ("rusty_metal_02", "2k"),
]

MODELS = [
    ("fir_tree_01", "2k"),
    ("fern_02", "1k"),
    ("rock_moss_set_01", "1k"),
    ("grass_medium_01", "1k"),
    ("dry_branches_medium_01", "1k"),
]


def fetch_json(url):
    out = subprocess.check_output(["curl", "-fsSL", "-A", "video-studio/1.0", url])
    return json.loads(out)


def download_file(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 100:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    subprocess.check_call(["curl", "-fsSL", "-A", "video-studio/1.0", "-o", dest, url])


def download_texture(asset_id, res="2k"):
    print(f"[TEX] Fetching {asset_id} ({res})...")
    files = fetch_json(f"https://api.polyhaven.com/files/{asset_id}")
    out_dir = os.path.join(TEX_DIR, asset_id)
    os.makedirs(out_dir, exist_ok=True)
    wanted = ["Diffuse", "Rough", "nor_gl", "Displacement"]
    got = []
    for map_key in wanted:
        node = files.get(map_key)
        if not node:
            continue
        rnode = node.get(res) or node.get("1k")
        if not rnode:
            continue
        # Prefer jpg for speed/compactness, fallback png
        fmt = "jpg" if "jpg" in rnode else ("png" if "png" in rnode else next(iter(rnode)))
        url = rnode[fmt]["url"]
        fname = f"{map_key}.{fmt}"
        download_file(url, os.path.join(out_dir, fname))
        got.append(fname)
    print(f"      -> {got}")


def download_model(asset_id, res="1k"):
    print(f"[MOD] Fetching {asset_id} ({res} gltf)...")
    files = fetch_json(f"https://api.polyhaven.com/files/{asset_id}")
    gltf_node = files.get("gltf", {})
    rnode = gltf_node.get(res) or gltf_node.get("1k") or gltf_node.get("2k")
    if not rnode or "gltf" not in rnode:
        print(f"  [WARN] No gltf found for {asset_id}")
        return
    entry = rnode["gltf"]
    out_dir = os.path.join(MOD_DIR, asset_id)
    os.makedirs(out_dir, exist_ok=True)
    main_url = entry["url"]
    main_name = os.path.basename(main_url)
    download_file(main_url, os.path.join(out_dir, main_name))
    # Download included .bin and texture files preserving relative paths!
    for rel_path, info in entry.get("include", {}).items():
        download_file(info["url"], os.path.join(out_dir, rel_path))
    print(f"      -> {main_name} (+ {len(entry.get('include', {}))} files)")


def main():
    for tid, res in TEXTURES:
        download_texture(tid, res)
    for mid, res in MODELS:
        download_model(mid, res)
    print("[DONE] All CC0 Poly Haven assets downloaded!")


if __name__ == "__main__":
    main()
