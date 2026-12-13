#!/usr/bin/env python3
"""
Cross-Platform (macOS & Windows) One-Click Asset Sync & Scene Rebuilder for EP02
Episode: 《“别往前照，那不是矿道。”【泰拉瑞亚现实异常档案 #02】》

Usage (works identically on macOS & Windows):
  python episodes/terraria-archive-02-eow/src/rebuild_ep02.py

Options:
  --download-only   Only download missing third-party assets (skip Blender builds)
  --skip-download   Skip asset downloads (assume assets/ already populated)
  --shots-only      Only rebuild shot01..shot07 .blend files (requires master_mine_v1.blend)
  --no-shots        Only rebuild base rig & master_mine_v1.blend (skip shot01..shot07)
  --shot N [N ...]  Only rebuild specific shot numbers (e.g. --shot 4 5 6 7)
  --with-previews   Also render fast draft preview JPGs while building shots (slower)
  --all             Also regenerate eow_showcase.blend (already tracked in git)
  --blender PATH    Explicit path to Blender executable
  --verify-urls     Dry-run check that all remote download URLs are reachable

Environment variables:
  BLENDER_BIN       Optional override for Blender executable path
  HF_ENDPOINT       Optional HuggingFace mirror (e.g. https://hf-mirror.com)
"""

import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
ASSETS_DIR = os.path.join(EP_DIR, "assets")

HF_REPO = "Linzhan/Mixamo-Animations-Characters"
USER_AGENT = "TerrariaArchive02-Rebuilder/1.0"

# Exact Mixamo character + 17 animation clips referenced by build_laozhou_miner.py
MIXAMO_CHAR = ("character/Gas_Mask.fbx", os.path.join("miner", "raw", "Gas_Mask.fbx"))
MIXAMO_ANIMS = [
    "Two_Hand_Club_Combo.fbx",
    "Great_Sword_Slash_2.fbx",
    "Kneeling_Inspecting.fbx",
    "Ducking_2.fbx",
    "Crouching_Idle.fbx",
    "Standard_Walk.fbx",
    "Terrified.fbx",
    "Walking_Backwards_5.fbx",
    "Fast_Run.fbx",
    "Run_To_Stop_3.fbx",
    "Dying_6.fbx",
    "Stumble_Backwards.fbx",
    "Great_Sword_Slash_5.fbx",
    "Look_Around.fbx",
    "Walking_12.fbx",
    "Standard_Run.fbx",
    "Falling_Down.fbx",
]

# Exact Poly Haven 2K CC0 PBR texture packs referenced by mine_tunnel_kit.py
POLYHAVEN_TEXTURES = [
    "rock_face_03",
    "brown_mud_rocks_01",
    "rusty_metal_02",
]
POLYHAVEN_TEX_MAPS = ["Diffuse", "nor_gl", "Rough"]

# Exact Poly Haven 2K CC0 glTF models referenced by build_laozhou_miner.py & mine_tunnel_kit.py
# (asset_id, target_subpath_under_assets)
POLYHAVEN_MODELS = [
    ("picke_dirty_01", os.path.join("props", "picke_dirty_01")),
    ("industrial_wall_lamp", os.path.join("mine_pbr", "models", "industrial_wall_lamp")),
    ("wooden_crate_01", os.path.join("mine_pbr", "models", "wooden_crate_01")),
    ("Barrel_01", os.path.join("mine_pbr", "models", "Barrel_01")),
]


def _curl_available():
    return shutil.which("curl") is not None


def fetch_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        # Fallback to OS curl (handles macOS python.org missing root certificates automatically!)
        if _curl_available():
            out = subprocess.check_output(
                ["curl", "-fsSL", "--retry", "3", "-A", USER_AGENT, url],
                timeout=timeout + 15,
            )
            return json.loads(out.decode("utf-8"))
        raise


def download_file(urls, dst_path, timeout=45):
    """Download from first working URL in `urls` to `dst_path` (atomic temp write)."""
    if os.path.isfile(dst_path) and os.path.getsize(dst_path) > 100:
        return "cached"

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    tmp_path = dst_path + ".part"
    last_err = None

    for url in urls:
        # 1) Try urllib
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp_path, "wb") as f:
                shutil.copyfileobj(resp, f)
            if os.path.getsize(tmp_path) > 100:
                os.replace(tmp_path, dst_path)
                return "downloaded"
        except Exception as e:
            last_err = e
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        # 2) Fallback to native curl (works out-of-the-box on macOS & Win10/11 with OS certs & proxy!)
        if _curl_available():
            try:
                subprocess.run(
                    ["curl", "-fsSL", "--retry", "2", "--connect-timeout", "15",
                     "-A", USER_AGENT, "-o", tmp_path, url],
                    check=True,
                )
                if os.path.isfile(tmp_path) and os.path.getsize(tmp_path) > 100:
                    os.replace(tmp_path, dst_path)
                    return "downloaded"
            except Exception as e:
                last_err = e
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

    raise RuntimeError(f"Failed to download {dst_path} from {urls}: {last_err}")


def hf_candidate_urls(rel_path):
    endpoints = []
    env_ep = os.environ.get("HF_ENDPOINT", "").strip().rstrip("/")
    if env_ep:
        endpoints.append(env_ep)
    for ep in ("https://huggingface.co", "https://hf-mirror.com"):
        if ep not in endpoints:
            endpoints.append(ep)
    return [f"{ep}/datasets/{HF_REPO}/resolve/main/{rel_path}" for ep in endpoints]


def sync_all_assets(verify_only=False):
    print("\n[Step 1/2] Syncing EP02 Third-Party CC0 & Mixamo Assets...")
    stats = {"cached": 0, "downloaded": 0}

    def _run_dl(label, urls, dst):
        if verify_only:
            exists = os.path.isfile(dst) and os.path.getsize(dst) > 100
            status = "EXISTS" if exists else "WOULD_DL"
            print(f"  [{status:8s}] {label} <- {urls[0]}")
            return
        res = download_file(urls, dst)
        stats[res] += 1
        tag = "OK (cached)" if res == "cached" else "DOWNLOADED "
        print(f"  [{tag}] {label}")

    # 1. Mixamo Character + 17 Animations
    hf_char_rel, local_char_rel = MIXAMO_CHAR
    _run_dl(local_char_rel, hf_candidate_urls(hf_char_rel), os.path.join(ASSETS_DIR, local_char_rel))

    for anim in MIXAMO_ANIMS:
        local_rel = os.path.join("miner", "animations", anim)
        _run_dl(local_rel, hf_candidate_urls(f"animation_motion/{anim}"), os.path.join(ASSETS_DIR, local_rel))

    # 2. Poly Haven 2K PBR Textures (Diffuse, nor_gl, Rough)
    for aid in POLYHAVEN_TEXTURES:
        tex_dir = os.path.join(ASSETS_DIR, "mine_pbr", "textures", aid)
        needed = []
        for mapk in POLYHAVEN_TEX_MAPS:
            # Match mine_tunnel_kit.py `_find_tex(aid, f"{aid}_{mapk}")`
            existing = None
            if os.path.isdir(tex_dir):
                for fn in os.listdir(tex_dir):
                    if fn.lower().startswith(f"{aid}_{mapk}".lower()):
                        p = os.path.join(tex_dir, fn)
                        if os.path.getsize(p) > 100:
                            existing = p
                            break
            if existing and not verify_only:
                stats["cached"] += 1
            else:
                needed.append(mapk)

        if not needed and not verify_only:
            print(f"  [OK (cached)] PolyHaven textures/{aid} (3 maps)")
            continue

        meta = fetch_json(f"https://api.polyhaven.com/files/{aid}")
        for mapk in (POLYHAVEN_TEX_MAPS if verify_only else needed):
            if mapk not in meta or "2k" not in meta[mapk]:
                raise RuntimeError(f"Poly Haven asset {aid} missing 2k/{mapk}")
            formats = meta[mapk]["2k"]
            ext = "jpg" if "jpg" in formats else ("png" if "png" in formats else next(iter(formats.keys())))
            url = formats[ext]["url"]
            dst = os.path.join(tex_dir, f"{aid}_{mapk}.{ext}")
            _run_dl(f"mine_pbr/textures/{aid}/{aid}_{mapk}.{ext}", [url], dst)

    # 3. Poly Haven 2K glTF Models (.gltf + .bin + textures/*)
    for aid, rel_dir in POLYHAVEN_MODELS:
        mod_dir = os.path.join(ASSETS_DIR, rel_dir)
        gltf_dst = os.path.join(mod_dir, f"{aid}_2k.gltf")
        # Quick skip check if gltf + bin already exist and not verify_only
        if not verify_only and os.path.isfile(gltf_dst) and os.path.getsize(gltf_dst) > 100:
            tex_sub = os.path.join(mod_dir, "textures")
            if os.path.isdir(tex_sub) and len(os.listdir(tex_sub)) >= 2:
                stats["cached"] += 1
                print(f"  [OK (cached)] PolyHaven model {aid}")
                continue

        meta = fetch_json(f"https://api.polyhaven.com/files/{aid}")
        g2k = meta["gltf"]["2k"]["gltf"]
        _run_dl(f"{rel_dir}/{aid}_2k.gltf", [g2k["url"]], gltf_dst)
        for inc_rel, inc_info in g2k.get("include", {}).items():
            inc_dst = os.path.join(mod_dir, *inc_rel.replace("\\", "/").split("/"))
            _run_dl(f"{rel_dir}/{inc_rel}", [inc_info["url"]], inc_dst)

    if not verify_only:
        print(f"  Asset sync complete: {stats['downloaded']} downloaded, {stats['cached']} already cached.")


def find_blender(explicit_path=None):
    if explicit_path:
        if os.path.isfile(explicit_path):
            return explicit_path
        raise FileNotFoundError(f"Specified --blender not found: {explicit_path}")

    env_b = os.environ.get("BLENDER_BIN", "").strip()
    if env_b and os.path.isfile(env_b):
        return env_b

    which_b = shutil.which("blender") or shutil.which("Blender")
    if which_b:
        return which_b

    sys_name = platform.system()
    candidates = []
    if sys_name == "Darwin":
        candidates.extend([
            "/Applications/Blender.app/Contents/MacOS/Blender",
            os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender"),
        ])
        candidates.extend(sorted(glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender"), reverse=True))
        candidates.extend(sorted(glob.glob(os.path.expanduser("~/Applications/Blender*.app/Contents/MacOS/Blender")), reverse=True))
    elif sys_name == "Windows":
        candidates.extend(sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True))
        candidates.extend(sorted(glob.glob(r"D:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True))
    else:
        candidates.extend(["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender"])

    for c in candidates:
        if os.path.isfile(c):
            return c

    raise FileNotFoundError(
        "Could not locate Blender automatically! Install Blender 5.x (or pass --blender /path/to/blender, "
        "or set BLENDER_BIN environment variable)."
    )


# Ordered shot builder scripts (S05 depends on S04; S07 depends on S06!)
SHOT_SCRIPTS = [
    (1, "shot01_blast_ebonstone_build.py",       os.path.join("shots", "shot01_blast_ebonstone.blend")),
    (2, "shot02_shadow_orb_quake_build.py",      os.path.join("shots", "shot02_shadow_orb_quake.blend")),
    (3, "shot03_terminal_alert_build.py",        os.path.join("shots", "shot03_terminal_alert.blend")),
    (4, "shot04_winding_eyes_reveal_build.py",   os.path.join("shots", "shot04_winding_eyes_reveal.blend")),
    (5, "shot05_yellow_boss_card_build.py",      os.path.join("shots", "shot05_yellow_boss_card.blend")),
    (6, "shot06_run_split_blockade_build.py",    os.path.join("shots", "shot06_run_split_blockade.blend")),
    (7, "shot07_corruption_spread_build.py",     os.path.join("shots", "shot07_corruption_spread.blend")),
]


def run_blender_script(blender_bin, script_name, extra_env=None):
    script_path = os.path.join(SRC_DIR, script_name)
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    print(f"\n>>> Running Blender: {script_name}")
    subprocess.run([blender_bin, "--background", "--python-exit-code", "1", "--python", script_path], check=True, env=env)


def main():
    parser = argparse.ArgumentParser(description="EP02 Cross-Platform Asset Sync & Full 7-Shot Blender Rebuilder")
    parser.add_argument("--download-only", action="store_true", help="Only download missing assets")
    parser.add_argument("--skip-download", action="store_true", help="Skip asset downloads")
    parser.add_argument("--shots-only", action="store_true", help="Only rebuild shot01..shot07 (skip downloads & master mine)")
    parser.add_argument("--no-shots", action="store_true", help="Only rebuild base rig & master_mine_v1.blend")
    parser.add_argument("--shot", type=int, nargs="+", default=None, help="Only rebuild specific shot numbers (e.g. --shot 4 5)")
    parser.add_argument("--with-previews", action="store_true", help="Render draft preview JPGs during shot rebuilds")
    parser.add_argument("--all", action="store_true", help="Also regenerate eow_showcase.blend")
    parser.add_argument("--blender", type=str, default=None, help="Explicit path to Blender binary")
    parser.add_argument("--verify-urls", action="store_true", help="Verify remote URLs without writing")
    args = parser.parse_args()

    print(f"=== EP02 Cross-Platform Rebuilder ({platform.system()} / {platform.machine()}) ===")
    print(f"Episode dir: {EP_DIR}")

    if not args.skip_download and not args.shots_only:
        sync_all_assets(verify_only=args.verify_urls)

    if args.download_only or args.verify_urls:
        print("\nDone (download/verify only).")
        return

    blender_bin = find_blender(args.blender)
    print(f"  Using Blender: {blender_bin}")

    if not args.shots_only:
        print("\n[Step 2/3] Rebuilding Base Character Rig & Master Mine Scene...")
        run_blender_script(blender_bin, "build_laozhou_miner.py")
        run_blender_script(blender_bin, "mine_tunnel_kit.py")
        if args.all or not os.path.isfile(os.path.join(EP_DIR, "eow_showcase.blend")):
            run_blender_script(blender_bin, "prop_eow_v1.py")

    if not args.no_shots:
        print("\n[Step 3/3] Rebuilding EP02 Shot Files (S01..S07)...")
        shot_env = {} if args.with_previews else {"EP02_SKIP_PREVIEWS": "1"}
        selected = set(args.shot) if args.shot else None
        # Auto-include upstream dependencies if user requested S05 without S04, or S07 without S06!
        if selected:
            if 5 in selected and not os.path.isfile(os.path.join(EP_DIR, "shots", "shot04_winding_eyes_reveal.blend")):
                selected.add(4)
            if 7 in selected and not os.path.isfile(os.path.join(EP_DIR, "shots", "shot06_run_split_blockade.blend")):
                selected.add(6)
        for num, script_name, _ in SHOT_SCRIPTS:
            if selected is None or num in selected:
                run_blender_script(blender_bin, script_name, extra_env=shot_env)

    # Keep master & shot .blend files slim (~3-8MB Zstd + shared 2K textures_shared/)!
    if os.path.isfile(os.path.join(SRC_DIR, "pack_shared_textures_and_slim_blends.py")):
        run_blender_script(blender_bin, "pack_shared_textures_and_slim_blends.py")

    # Assemble unified S01..S07 multi-scene + VSE master timeline blend (`EP02_master_all_shots.blend`)!
    if not args.no_shots and os.path.isfile(os.path.join(SRC_DIR, "build_master_all_shots.py")):
        run_blender_script(blender_bin, "build_master_all_shots.py")

    print("\n=== ALL EP02 BLEND FILES READY! ===")
    check_files = [
        os.path.join("assets", "miner", "laozhou_miner_rig.blend"),
        "master_mine_v1.blend",
        "eow_showcase.blend",
        "EP02_master_all_shots.blend",
    ] + [out_rel for _, _, out_rel in SHOT_SCRIPTS]
    for fn in check_files:
        p = os.path.join(EP_DIR, fn)
        if os.path.isfile(p):
            mb = os.path.getsize(p) / (1024 * 1024)
            print(f"  [OK] {p} ({mb:.2f} MB)")
        else:
            print(f"  [MISSING!] {p}")


if __name__ == "__main__":
    main()
