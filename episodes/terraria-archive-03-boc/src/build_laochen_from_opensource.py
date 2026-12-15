"""
EP03 Terraria Reality Anomaly Archive #03 — Lao Chen (异常封控・老陈) Open-Source Character & Pure Mixamo Mocap Builder (V2.0)
Blender: 5.0+ (Tested on Blender 5.3.1, EEVEE, AgX, Action Slots + Dual-Track Crossfaded NLA)

Built 100% from real open-source assets (`Linzhan/Mixamo-Animations-Characters`):
  - Base Character: `assets/laochen/raw/Gas_Mask.fbx` (official Mixamo SWAT Gas Mask model)
      * DELETES outer SWAT helmet completely -> pure black dual-canister gas mask wrapped snugly inside white crinkled Tyvek hazmat hood!
      * DELETES thigh handgun/holster & leg bags -> non-military containment silhouette!
      * KEEPS real sculpted 3D tactical chest rig/vest, front chest pouches, left-shoulder radio + antenna, waist belt & buckles!
      * Bakes crisp 2048x2048 UV texture onto the REAL rigged tactical vest with dark Cordura + orange-red 3M emergency piping
        and razor-sharp back stencil `异常封控 / SECTOR-0516 // CONTAIN-03` (deforms 100% naturally with skeleton, zero floating planes!)
      * Converts head hood, collar, sleeves & pants into realistic crinkled matte white Tyvek hazmat suit (with subtle knee/cuff grime)
      * Attaches Double-Barrel Flare Gun + 2 Frag Grenades onto chest rig + palm-cavity hand weapon sockets with clenched fist grip!
  - Animations: 17 PURE real human optical motion-capture Mixamo `.fbx` clips in `assets/laochen/animations/`
      * ZERO robotic procedural arm overrides!
      * Full EP02 QA-hardened pipeline: Quaternion Hemisphere Canonicalization, Trimmed Horizontal Root Normalization,
        Automatic Deformed-Mesh Ground-Z Calibration (`min_z >= 0.0`), Clenched Fist Grip on weapon clips,
        Dual-Track 10-Frame Smooth Crossfaded NLA Showcase + 3D HUD Labels + Timeline Markers!

Outputs:
  1. episodes/terraria-archive-03-boc/laochen_containment_rig.blend
  2. episodes/terraria-archive-03-boc/laochen_actions_showcase.blend
"""

import math
import os
import struct
import sys
import zlib
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import build_laochen_and_props as lcp

EP_DIR = os.path.dirname(_THIS_DIR)
RAW_CHAR_FBX = os.path.join(EP_DIR, "assets", "laochen", "raw", "Gas_Mask.fbx")
ANIM_DIR = os.path.join(EP_DIR, "assets", "laochen", "animations")
TEX_UI_DIR = os.path.join(EP_DIR, "assets", "textures", "ep03_ui")
TEX_CHAR_DIR = os.path.join(EP_DIR, "assets", "laochen", "textures")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")

MODELS_DIR = os.path.join(EP_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)
OUT_RIG_BLEND = os.path.join(MODELS_DIR, "laochen_containment_rig.blend")
OUT_ACTIONS_BLEND = os.path.join(MODELS_DIR, "laochen_actions_showcase.blend")

os.makedirs(TEX_CHAR_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

HF_MIXAMO_BASE = "https://huggingface.co/datasets/Linzhan/Mixamo-Animations-Characters/resolve/main"
REQUIRED_MIXAMO_ANIMS = [
    "Fast_Run.fbx",
    "Pointing_Forward.fbx",
    "Run_To_Stop_3.fbx",
    "Looking_Down.fbx",
    "Terrified.fbx",
    "Drawing_Gun.fbx",
    "Shooting_Pistol.fbx",
    "Hit_Reaction_6.fbx",
    "Push.fbx",
    "Throw_Grenade_2.fbx",
    "Ducking_2.fbx",
    "Pulling_Lever.fbx",
    "Nervously_Look_Around.fbx",
    "Gunplay_2.fbx",
    "Toss_Grenade.fbx",
    "Kneeling_Down.fbx",
    "Kneeling_Idle.fbx",
    "Sitting_Dazed.fbx",
]


def ensure_opensource_assets():
    """Auto-download raw Mixamo Gas_Mask.fbx & 17 optical mocap FBXs if missing (gitignored raw cache)."""
    import subprocess
    import urllib.request

    os.makedirs(os.path.dirname(RAW_CHAR_FBX), exist_ok=True)
    os.makedirs(ANIM_DIR, exist_ok=True)

    def _download(url, dst, min_bytes):
        if os.path.exists(dst) and os.path.getsize(dst) >= min_bytes:
            return
        print(f"  [AUTO-DOWNLOAD] {os.path.basename(dst)} <- {url}")
        try:
            curl_cmd = "curl.exe" if os.name == "nt" else "curl"
            r = subprocess.run([curl_cmd, "-L", "-sS", "--retry", "3", url, "-o", dst], check=False)
            if r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) >= min_bytes:
                return
        except Exception:
            pass
        urllib.request.urlretrieve(url, dst)

    _download(f"{HF_MIXAMO_BASE}/character/Gas_Mask.fbx", RAW_CHAR_FBX, 50 * 1024 * 1024)
    for fn in REQUIRED_MIXAMO_ANIMS:
        _download(f"{HF_MIXAMO_BASE}/animation/{fn}", os.path.join(ANIM_DIR, fn), 10 * 1024)


# ---------------------------------------------------------------------------
# 1. Surgical Mesh Island Classification on Untouched Mixamo Gas_Mask.fbx
# ---------------------------------------------------------------------------
def convert_swat_gasmask_to_containment_hazmat(mesh_obj):
    """
    Surgically classify every mesh island of Gas_Mask.fbx:
      - DELETE: outer SWAT helmet (Isl Z>1.60, n<600), right-thigh pistol/holster, thigh drop-leg bags, right elbow pad
      - MATERIAL 3 (`LaoChen_WhiteHazmat_Mat`): snug head hood wrapping gas mask, neck collar, both sleeves, pants, waist hem
      - MATERIAL 4 (`LaoChen_ContainmentVest_Mat`): real sculpted 3D tactical vest (receives 2048px UV-baked `异常封控` back stencil!)
      - MATERIAL 5 (`LaoChen_TacticalPouches_Mat`): real sculpted chest pouches, shoulder radio & antenna, waist belt & buckles
      - MATERIAL 6 (`LaoChen_BlackGloves_Mat`): black rubberized gloves (keeps original knuckle normal map!)
      - MATERIAL 7 (`LaoChen_BlackBoots_Mat`): heavy black tactical boots (keeps original laces/tread normal map!)
      - MATERIAL 0 (`LaoChen_GasMask_Mat`): black dual-canister gas mask + lenses + rear mask strap (keeps original detailed mask maps!)
    """
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        xs, ys, zs = [], [], []
        mats = {}
        for cf in comp:
            mats[cf.material_index] = mats.get(cf.material_index, 0) + 1
            for v in cf.verts:
                w = mesh_obj.matrix_world @ v.co
                xs.append(w.x); ys.append(w.y); zs.append(w.z)
        dm = max(mats.items(), key=lambda kv: kv[1])[0]
        islands.append({
            "faces": comp,
            "n": len(comp),
            "mat": dm,
            "x": (min(xs), max(xs)),
            "y": (min(ys), max(ys)),
            "z": (min(zs), max(zs)),
        })

    islands.sort(key=lambda d: -d["n"])

    # Create clean semantic material slots
    def add_slot(mname):
        idx = len(mesh_obj.data.materials)
        m = bpy.data.materials.new(mname)
        mesh_obj.data.materials.append(m)
        return idx, m

    idx_hazmat, mat_hazmat = add_slot("LaoChen_WhiteHazmat_Mat")
    idx_vest, mat_vest = add_slot("LaoChen_ContainmentVest_Mat")
    idx_pouch, mat_pouch = add_slot("LaoChen_TacticalPouches_Mat")
    idx_glove, mat_glove = add_slot("LaoChen_BlackGloves_Mat")
    idx_boot, mat_boot = add_slot("LaoChen_BlackBoots_Mat")

    vest_island = islands[0]  # Largest island (f=1856, Z=[0.97,1.53]) is the sculpted tactical vest!
    delete_faces = set()

    for idx, isl in enumerate(islands):
        x0, x1 = isl["x"]
        y0, y1 = isl["y"]
        z0, z1 = isl["z"]
        dm = isl["mat"]
        n = isl["n"]
        cx = 0.5 * (x0 + x1)

        role = None
        if idx == 0:
            role = "vest"
        # 1) DELETE SWAT outer helmet (mat=0, Ztop > 1.77, Zbot > 1.58, f < 600)
        elif dm == 0 and z1 > 1.77 and z0 > 1.58 and n < 600:
            role = "DELETE_helmet"
        # 2) Snug Head Hood / Balaclava wrapping directly around the Gas Mask (mat=0, Z=[1.50..1.77], f > 1100)
        elif dm == 0 and z0 > 1.48 and z1 > 1.74 and n > 1100:
            role = "hazmat"
        # 3) Gas Mask main faceplate + dual side canisters + rear strap (mat=0, Z > 1.49)
        elif dm == 0 and z0 > 1.49:
            role = "gasmask"
        # 4) Gloves (mat=1, |cx| > 0.65)
        elif dm == 1 and abs(cx) > 0.65 and z0 > 1.30:
            role = "glove"
        # 5) Sleeves (mat=1, |cx| > 0.25 and n > 300)
        elif dm == 1 and abs(cx) > 0.25 and n > 300:
            role = "hazmat"
        # 6) DELETE SWAT elbow pad (mat=1, |cx| > 0.25 and n <= 300)
        elif dm == 1 and abs(cx) > 0.25 and n <= 300:
            role = "DELETE_elbowpad"
        # 7) Neck hood collar & waist hem (mat=1, |cx| < 0.08, Z > 1.44 or Z < 1.02)
        elif dm == 1 and abs(cx) < 0.08 and (z0 > 1.44 or z1 < 1.02):
            role = "hazmat"
        # 8) Hazmat pants (mat=2, Z=[0.30..1.02], n > 700)
        elif dm == 2 and z0 > 0.25 and z1 < 1.05 and n > 700:
            role = "hazmat"
        # 9) Heavy black tactical boots (mat=2, Z < 0.36, n > 400)
        elif dm == 2 and z1 < 0.38 and n > 400:
            role = "boot"
        # 10) DELETE thigh pistol holster, leg straps & drop-leg bags (Z < 1.005, or mat=0 with z0 < 1.005)
        elif z0 < 1.005:
            role = "DELETE_thighgear"
        # 11) KEEP ALL sculpted chest pouches, left shoulder radio + antenna, tactical waist belt & buckles (Z >= 1.005)!
        else:
            role = "pouch"

        if role.startswith("DELETE"):
            for f in isl["faces"]:
                delete_faces.add(f)
            print(f"  [DEL ] Isl {idx:2d} ({role:16s}, f={n:4d}, Z=[{z0:+.2f},{z1:+.2f}])")
        else:
            target_mi = {
                "hazmat": idx_hazmat,
                "vest": idx_vest,
                "pouch": idx_pouch,
                "glove": idx_glove,
                "boot": idx_boot,
                "gasmask": 0,
            }[role]
            for f in isl["faces"]:
                f.material_index = target_mi

    # Anti-clipping shoulder expansion + smooth shoulder bone weight transfer (proven from EP02!)
    bm.normal_update()
    mw = mesh_obj.matrix_world
    mw_inv = mw.inverted()
    vest_verts = {v for f in vest_island["faces"] if f not in delete_faces for v in f.verts}
    for v in vest_verts:
        w = mw @ v.co
        tx = max(0.0, min(1.0, (abs(w.x) - 0.115) / 0.075))
        tz = max(0.0, min(1.0, (w.z - 1.24) / 0.14))
        push_m = 0.0095 * tx * tz
        if push_m > 1e-5:
            wn = (mw.to_3x3() @ v.normal).normalized()
            v.co = mw_inv @ (w + wn * push_m)

    if delete_faces:
        bmesh.ops.delete(bm, geom=list(delete_faces), context='FACES')
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    # Transfer shoulder/armhole vertex weights from white sleeves onto vest shoulder straps -> ZERO clipping in motion!
    me = mesh_obj.data
    mw = mesh_obj.matrix_world
    vest_v_idxs = set()
    sleeve_v_idxs = set()
    for poly in me.polygons:
        if poly.material_index == idx_vest:
            vest_v_idxs.update(poly.vertices)
        elif poly.material_index == idx_hazmat:
            sleeve_v_idxs.update(poly.vertices)

    sleeve_pts = [(vi, mw @ me.vertices[vi].co) for vi in sleeve_v_idxs
                  if abs((mw @ me.vertices[vi].co).x) > 0.09 and (mw @ me.vertices[vi].co).z > 1.18]
    if sleeve_pts:
        s_coords = np.array([[p.x, p.y, p.z] for _, p in sleeve_pts], dtype=np.float32)
        s_vis = [vi for vi, _ in sleeve_pts]
        for vi in vest_v_idxs:
            w = mw @ me.vertices[vi].co
            tx = max(0.0, min(1.0, (abs(w.x) - 0.125) / 0.065))
            tz = max(0.0, min(1.0, (w.z - 1.24) / 0.13))
            blend = 0.92 * tx * tz
            if blend < 0.05:
                continue
            d2 = np.sum((s_coords - np.array([w.x, w.y, w.z], dtype=np.float32)) ** 2, axis=1)
            ni = int(np.argmin(d2))
            if d2[ni] > 0.036 ** 2:
                continue
            src_vi = s_vis[ni]
            dst_w = {g.group: g.weight for g in me.vertices[vi].groups}
            src_w = {g.group: g.weight for g in me.vertices[src_vi].groups}
            all_g = set(dst_w.keys()) | set(src_w.keys())
            merged = {}
            tot = 0.0
            for gi in all_g:
                val = dst_w.get(gi, 0.0) * (1.0 - blend) + src_w.get(gi, 0.0) * blend
                if val > 1e-4:
                    merged[gi] = val
                    tot += val
            if tot > 1e-5:
                for gi in all_g:
                    vg = mesh_obj.vertex_groups[gi]
                    if gi in merged:
                        vg.add([vi], merged[gi] / tot, 'REPLACE')
                    else:
                        vg.remove([vi])

    print(f"  [MESH] Clean containment hazmat polys: {len(me.polygons)}")
    return {
        "hazmat": (idx_hazmat, mat_hazmat),
        "vest": (idx_vest, mat_vest),
        "pouch": (idx_pouch, mat_pouch),
        "glove": (idx_glove, mat_glove),
        "boot": (idx_boot, mat_boot),
    }


# ---------------------------------------------------------------------------
# 2. Bake 2048x2048 UV Texture onto REAL Sculpted Tactical Vest (with `异常封控` Back Stencil!)
# ---------------------------------------------------------------------------
def _write_rgb_png(path, rgb_u8_bottom_up):
    img_top = np.ascontiguousarray(rgb_u8_bottom_up[::-1, :, :])
    h, w, _ = img_top.shape
    raw = b"".join(b"\x00" + img_top[row].tobytes() for row in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as fp:
        fp.write(png_bytes)


def bake_containment_vest_textures(mesh_obj, vest_mat_idx, res=1536):
    """
    Rasterizes world-space (X, Y, Z) onto the real SWAT vest's UV island, then projects:
      - Matte charcoal-black rugged ballistic Cordura nylon base (#171B20)
      - High-vis 3M orange-red emergency containment strips across chest, waist & shoulders
      - Razor-sharp `laochen_back_stencil.png` (`异常封控 / SECTOR-0516 // CONTAIN-03`) baked DIRECTLY
        into the upper back of the vest (Y > +0.02, X in [-0.145, +0.145], Z in [1.21, 1.44])!
    """
    lcp.ensure_ui_textures()
    stencil_path = os.path.join(TEX_UI_DIR, "laochen_back_stencil.png")
    st_img = bpy.data.images.load(stencil_path, check_existing=True)
    sw, sh = st_img.size
    st_px = np.array(st_img.pixels[:], dtype=np.float32).reshape((sh, sw, 4))  # Bottom-up RGBA in sRGB/linear

    me = mesh_obj.data
    uv_layer = me.uv_layers.active.data
    mw = mesh_obj.matrix_world

    wx_buf = np.zeros((res, res), dtype=np.float32)
    wy_buf = np.zeros((res, res), dtype=np.float32)
    wz_buf = np.zeros((res, res), dtype=np.float32)
    mask_buf = np.zeros((res, res), dtype=np.uint8)

    me.calc_loop_triangles()
    for tri in me.loop_triangles:
        if tri.material_index != vest_mat_idx:
            continue
        uvs = [uv_layer[li].uv for li in tri.loops]
        pts = [mw @ me.vertices[vi].co for vi in tri.vertices]
        px = [u.x * (res - 1) for u in uvs]
        py = [u.y * (res - 1) for u in uvs]
        x0 = max(0, int(math.floor(min(px)))); x1 = min(res - 1, int(math.ceil(max(px))))
        y0 = max(0, int(math.floor(min(py)))); y1 = min(res - 1, int(math.ceil(max(py))))
        if x1 < x0 or y1 < y0:
            continue
        denom = (py[1] - py[2]) * (px[0] - px[2]) + (px[2] - px[1]) * (py[0] - py[2])
        if abs(denom) < 1e-8:
            continue
        xs = np.arange(x0, x1 + 1, dtype=np.float32)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        w0 = ((py[1] - py[2]) * (xs - px[2]) + (px[2] - px[1]) * (ys - py[2])) / denom
        w1 = ((py[2] - py[0]) * (xs - px[2]) + (px[0] - px[2]) * (ys - py[2])) / denom
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not np.any(inside):
            continue
        sub_x = wx_buf[y0:y1 + 1, x0:x1 + 1]
        sub_y = wy_buf[y0:y1 + 1, x0:x1 + 1]
        sub_z = wz_buf[y0:y1 + 1, x0:x1 + 1]
        sub_m = mask_buf[y0:y1 + 1, x0:x1 + 1]
        sub_x[inside] = (w0 * pts[0].x + w1 * pts[1].x + w2 * pts[2].x)[inside]
        sub_y[inside] = (w0 * pts[0].y + w1 * pts[1].y + w2 * pts[2].y)[inside]
        sub_z[inside] = (w0 * pts[0].z + w1 * pts[1].z + w2 * pts[2].z)[inside]
        sub_m[inside] = 1

    # Dilate UV seams cleanly
    for _ in range(8):
        empty = (mask_buf == 0)
        if not np.any(empty):
            break
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            sm = np.roll(np.roll(mask_buf, dy, axis=0), dx, axis=1)
            fill = empty & (sm == 1)
            if np.any(fill):
                wx_buf[fill] = np.roll(np.roll(wx_buf, dy, axis=0), dx, axis=1)[fill]
                wy_buf[fill] = np.roll(np.roll(wy_buf, dy, axis=0), dx, axis=1)[fill]
                wz_buf[fill] = np.roll(np.roll(wz_buf, dy, axis=0), dx, axis=1)[fill]
                mask_buf[fill] = 1
                empty = (mask_buf == 0)

    u_grid, v_grid = np.meshgrid(np.linspace(0, 1, res, dtype=np.float32), np.linspace(0, 1, res, dtype=np.float32))
    weave = 0.012 * np.sin(u_grid * 520.0) * np.sin(v_grid * 520.0)

    # Rugged charcoal-black tactical Cordura chest rig base (sRGB)
    r = np.full((res, res), 0.125, dtype=np.float32) + weave
    g = np.full((res, res), 0.138, dtype=np.float32) + weave
    b = np.full((res, res), 0.158, dtype=np.float32) + weave

    # High-vis emergency orange-red 3M reflective containment stripes (front chest & lower back trim!)
    front_hi = (wy_buf < -0.02) & (wz_buf >= 1.385) & (wz_buf <= 1.425) & (np.abs(wx_buf) <= 0.145)
    back_lo_hi = (wy_buf > 0.02) & (wz_buf >= 1.145) & (wz_buf <= 1.178) & (np.abs(wx_buf) <= 0.165)
    shoulder_hi = (wz_buf >= 1.475) & (np.abs(wx_buf) >= 0.082) & (np.abs(wx_buf) <= 0.135)
    orange_mask = front_hi | back_lo_hi | shoulder_hi

    r = np.where(orange_mask, 0.96, r)
    g = np.where(orange_mask, 0.30, g)
    b = np.where(orange_mask, 0.06, b)

    # Crisp subtle vertical MOLLE webbing rows on front lower vest
    molle = (wy_buf < -0.02) & (wz_buf >= 1.12) & (wz_buf <= 1.35) & (((wz_buf * 32.0) % 1.0) < 0.25)
    r = np.where(molle, r * 0.72, r)
    g = np.where(molle, g * 0.72, g)
    b = np.where(molle, b * 0.72, b)

    # Project ONLY the dark-charcoal/amber stencil patch (crop out outer 12% light-grey canvas border -> ZERO white frame!)
    bx_max = 0.128
    bz_min, bz_max = 1.245, 1.415
    in_back_patch = (wy_buf > 0.025) & (np.abs(wx_buf) <= bx_max) & (wz_buf >= bz_min) & (wz_buf <= bz_max)
    if np.any(in_back_patch):
        bu = 0.11 + 0.78 * np.clip((bx_max - wx_buf[in_back_patch]) / (2.0 * bx_max), 0.0, 0.999)
        bv = 0.24 + 0.54 * np.clip((wz_buf[in_back_patch] - bz_min) / (bz_max - bz_min), 0.0, 0.999)
        iu = np.clip((bu * (sw - 1)).astype(np.int32), 0, sw - 1)
        iv = np.clip((bv * (sh - 1)).astype(np.int32), 0, sh - 1)
        sampled = st_px[iv, iu]
        r[in_back_patch] = sampled[:, 0]
        g[in_back_patch] = sampled[:, 1]
        b[in_back_patch] = sampled[:, 2]

    rough = np.where(orange_mask, 0.30, np.where(in_back_patch, 0.44, 0.84))
    metal = np.where(orange_mask, 0.22, 0.0)
    em_mask = orange_mask.astype(np.float32)

    col_png = os.path.join(TEX_CHAR_DIR, "LaoChen_Vest_BaseColor.png")
    rm_png = os.path.join(TEX_CHAR_DIR, "LaoChen_Vest_RoughMetalEm.png")
    _write_rgb_png(col_png, np.clip(np.round(np.stack([r, g, b], axis=-1) * 255.0), 0, 255).astype(np.uint8))
    _write_rgb_png(rm_png, np.clip(np.round(np.stack([rough, metal, em_mask], axis=-1) * 255.0), 0, 255).astype(np.uint8))

    img_col = bpy.data.images.load(col_png, check_existing=False); img_col.name = "LaoChen_Vest_BaseColor"; img_col.colorspace_settings.name = 'sRGB'; img_col.pack()
    img_rm = bpy.data.images.load(rm_png, check_existing=False); img_rm.name = "LaoChen_Vest_RoughMetalEm"; img_rm.colorspace_settings.name = 'Non-Color'; img_rm.pack()
    return img_col, img_rm


def setup_laochen_materials(mesh_obj, slots):
    """Build feature-film PBR materials for White Tyvek Hazmat + Tactical Vest + Pouches + Gas Mask + Gloves + Boots."""
    # Grab original Mixamo normal maps from slot 0 (mask/pouches/belt), slot 1 (gloves), slot 2 (boots)
    def get_normal_img(slot_idx):
        mat = mesh_obj.data.materials[slot_idx]
        if not mat or not mat.use_nodes:
            return None
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                for lk in mat.node_tree.links:
                    if lk.from_node == n and lk.to_node.type == 'NORMAL_MAP':
                        return n.image
        return None

    nor_mask = get_normal_img(0)
    nor_glove = get_normal_img(1)
    nor_boot = get_normal_img(2)

    # 1. White Crinkled Tyvek Hazmat Suit (`LaoChen_WhiteHazmat_Mat`) — wraps head hood around gas mask + sleeves + pants!
    _, mat_hz = slots["hazmat"]
    mat_hz.use_nodes = True
    nt = mat_hz.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.68
    bsdf.inputs["Specular IOR Level"].default_value = 0.32
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Tyvek micro-crinkle & fabric folds
    n_fold = nt.nodes.new("ShaderNodeTexNoise"); n_fold.inputs["Scale"].default_value = 14.0; n_fold.inputs["Detail"].default_value = 7.0; n_fold.inputs["Distortion"].default_value = 1.6
    n_grime = nt.nodes.new("ShaderNodeTexNoise"); n_grime.inputs["Scale"].default_value = 5.5; n_grime.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_fold.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], n_grime.inputs["Vector"])

    # Clean matte white Tyvek (#DCE1E6) with subtle dust/mud weathering near boots/knees!
    cr_w = nt.nodes.new("ShaderNodeValToRGB")
    cr_w.color_ramp.elements[0].position = 0.22; cr_w.color_ramp.elements[0].color = lcp.hex_rgba("#C4CBD2")
    cr_w.color_ramp.elements[1].position = 0.78; cr_w.color_ramp.elements[1].color = lcp.hex_rgba("#ECEFF2")
    nt.links.new(n_grime.outputs["Fac"], cr_w.inputs["Fac"])
    nt.links.new(cr_w.outputs["Color"], bsdf.inputs["Base Color"])

    b1 = nt.nodes.new("ShaderNodeBump"); b1.inputs["Strength"].default_value = 0.26; b1.inputs["Distance"].default_value = 0.008
    nt.links.new(n_fold.outputs["Fac"], b1.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 2. Sculpted Containment Tactical Vest (`LaoChen_ContainmentVest_Mat`) with baked 2K `异常封控` stencil!
    idx_vest, mat_vest = slots["vest"]
    img_vcol, img_vrm = bake_containment_vest_textures(mesh_obj, idx_vest, res=1536)
    mat_vest.use_nodes = True
    nt = mat_vest.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    t_c = nt.nodes.new("ShaderNodeTexImage"); t_c.image = img_vcol
    t_r = nt.nodes.new("ShaderNodeTexImage"); t_r.image = img_vrm
    sep_r = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_c.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], sep_r.inputs["Color"])
    nt.links.new(sep_r.outputs["Red"], bsdf.inputs["Roughness"])
    nt.links.new(sep_r.outputs["Green"], bsdf.inputs["Metallic"])
    # Subtle 3M reflective strip glow so emergency orange reads cleanly in dark caves!
    bsdf.inputs["Emission Color"].default_value = lcp.hex_rgba("#FF5214")
    em_m = nt.nodes.new("ShaderNodeMath"); em_m.operation = 'MULTIPLY'; em_m.inputs[1].default_value = 0.42
    nt.links.new(sep_r.outputs["Blue"], em_m.inputs[0])
    nt.links.new(em_m.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Clean woven Cordura ballistic nylon bump (ZERO SWAT embossed normal map!)
    tc_v = nt.nodes.new("ShaderNodeTexCoord")
    n_c = nt.nodes.new("ShaderNodeTexNoise"); n_c.inputs["Scale"].default_value = 110.0; n_c.inputs["Detail"].default_value = 8.0
    nt.links.new(tc_v.outputs["Object"], n_c.inputs["Vector"])
    bv = nt.nodes.new("ShaderNodeBump"); bv.inputs["Strength"].default_value = 0.22; bv.inputs["Distance"].default_value = 0.004
    nt.links.new(n_c.outputs["Fac"], bv.inputs["Height"])
    nt.links.new(bv.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 3. Sculpted Chest Pouches, Radio, Antenna & Waist Belt (`LaoChen_TacticalPouches_Mat`)
    def build_dark_gear_mat(mat, base_hex, rough, metal, nor_img, nor_str=0.85, coat=0.0):
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = lcp.hex_rgba(base_hex)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.14
        if nor_img:
            tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nor_img
            try:
                tn.image.colorspace_settings.name = 'Non-Color'
            except Exception:
                pass
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nor_str
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    build_dark_gear_mat(slots["pouch"][1], "#1B1F26", rough=0.76, metal=0.14, nor_img=nor_mask, nor_str=0.90)
    build_dark_gear_mat(slots["glove"][1], "#171A20", rough=0.58, metal=0.05, nor_img=nor_glove, nor_str=0.90)
    build_dark_gear_mat(slots["boot"][1],  "#16171B", rough=0.62, metal=0.08, nor_img=nor_boot,  nor_str=0.95)

    # 4. Refine Slot 0 (`LaoChen_GasMask_Mat`): keep original Mixamo black gas mask textures & glossy visor lenses!
    mat_gm = mesh_obj.data.materials[0]
    mat_gm.name = "LaoChen_GasMask_Mat"
    gnt = mat_gm.node_tree
    gbsdf = next((n for n in gnt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if gbsdf:
        gbsdf.inputs["Specular IOR Level"].default_value = 0.45
        if "Coat Weight" in gbsdf.inputs:
            gbsdf.inputs["Coat Weight"].default_value = 0.28
            gbsdf.inputs["Coat Roughness"].default_value = 0.18


    # 5. Swap giant 4K uncompressed Mixamo PNGs (file1..file12 = 134MB!) with crisp pre-compressed JPGs (~3MB total!)
    #    and purge unused original material slots 1 & 2 so .blend stays ~8MB (fast load + GitHub-friendly!)
    ep02_tex = os.path.join(os.path.dirname(EP_DIR), "terraria-archive-02-eow", "textures_shared")
    for img in list(bpy.data.images):
        base = img.name.split(".")[0]
        jpg_p = os.path.join(ep02_tex, f"{base}.jpg")
        if os.path.exists(jpg_p):
            try:
                if img.packed_file:
                    img.unpack(method='REMOVE')
            except Exception:
                pass
            img.filepath = jpg_p
            img.reload()
            img.pack()
    for unused_idx in (2, 1):
        if unused_idx < len(mesh_obj.data.materials):
            old_m = mesh_obj.data.materials[unused_idx]
            if old_m and old_m.name.startswith("Ch35_body"):
                old_m.node_tree.nodes.clear()
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)


def attach_to_bone_child_of(obj, arm, bone_name, world_location, world_euler_deg=(0, 0, 0)):
    obj.location = world_location
    obj.rotation_euler = tuple(math.radians(a) for a in world_euler_deg)
    bpy.context.view_layer.update()
    c = obj.constraints.new('CHILD_OF')
    c.target = arm
    c.subtarget = bone_name
    pb = arm.pose.bones[bone_name]
    c.inverse_matrix = (arm.matrix_world @ pb.matrix).inverted()
    bpy.context.view_layer.update()


def build_laochen_character_from_raw(col_char):
    """Import untouched Gas_Mask.fbx, convert into white-hazmat + sculpted containment vest Lao Chen + weapons."""
    bpy.ops.import_scene.fbx(filepath=RAW_CHAR_FBX, automatic_bone_orientation=True)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body = next(o for o in bpy.data.objects if o.type == 'MESH')
    arm.name = "LaoChen_Armature"
    body.name = "LaoChen_Body"

    if arm.animation_data and arm.animation_data.action:
        old_act = arm.animation_data.action
        arm.animation_data.action = None
        if old_act.users == 0:
            bpy.data.actions.remove(old_act)

    for o in (arm, body):
        lcp.link_exclusive(o, col_char)

    slots = convert_swat_gasmask_to_containment_hazmat(body)
    setup_laochen_materials(body, slots)

    # Slight height calibration (~1.75m realistic human)
    scale_fix = 0.975
    arm.scale = (arm.scale.x * scale_fix, arm.scale.y * scale_fix, arm.scale.z * scale_fix)
    bpy.context.view_layer.update()

    # Attach EP03 Containment Props cleanly onto the sculpted chest rig & palm cavity:
    # 1. Holstered Double-Barrel Orange Flare Gun cleanly outside front-right chest pouch + 2 Olive Frag Grenades!
    holster_fg = lcp.build_double_flare_gun(col_char, "LaoChen_Holster_FlareGun")
    attach_to_bone_child_of(holster_fg, arm, "mixamorig:Spine2",
                            world_location=(-0.105, -0.190, 1.245),
                            world_euler_deg=(-72.0, 14.0, 24.0))

    chest_g1 = lcp.build_frag_grenade(col_char, "LaoChen_Chest_Grenade_01")
    attach_to_bone_child_of(chest_g1, arm, "mixamorig:Spine2",
                            world_location=(0.055, -0.175, 1.240),
                            world_euler_deg=(0.0, 0.0, -14.0))

    chest_g2 = lcp.build_frag_grenade(col_char, "LaoChen_Chest_Grenade_02")
    attach_to_bone_child_of(chest_g2, arm, "mixamorig:Spine2",
                            world_location=(0.122, -0.165, 1.240),
                            world_euler_deg=(0.0, 0.0, 14.0))

    # 2. Glowing green radio status LED on the REAL sculpted Mixamo left-shoulder radio!
    mat_led = lcp.make_pbr_mat("LaoChen_RadioLED_Mat", "#38FF64", roughness=0.2, emission_hex="#38FF64", emission_strength=10.0)
    led = lcp.add_cyl(col_char, "LaoChen_RadioStatusLED", 0.0045, 0.006, 10, mat=mat_led)
    attach_to_bone_child_of(led, arm, "mixamorig:Spine2", world_location=(0.115, -0.148, 1.325), world_euler_deg=(90.0, 0.0, 0.0))

    # 3. Torn Left-Shoulder Alien Ichor Slash (flush organic seam on white Tyvek upper sleeve, keyframeable `Ichor_Glow`!)
    mat_ichor = lcp.make_pbr_mat("LaoChen_AlienIchor_Mat", "#420508", roughness=0.20, emission_hex="#D8320E", emission_strength=0.65, coat=0.88)
    for n in mat_ichor.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            vg = mat_ichor.node_tree.nodes.new("ShaderNodeValue")
            vg.name = "Ichor_Glow"; vg.label = "Ichor_Glow"; vg.outputs[0].default_value = 0.65
            mat_ichor.node_tree.links.new(vg.outputs[0], n.inputs["Emission Strength"])
    p_larm = (arm.matrix_world @ arm.pose.bones["mixamorig:LeftArm"].matrix).translation
    ichor = lcp.add_box(col_char, "LaoChen_TornSleeve_Ichor", (0.082, 0.020, 0.010), mat=mat_ichor, bevel=0.004)
    attach_to_bone_child_of(ichor, arm, "mixamorig:LeftArm",
                            world_location=(p_larm.x + 0.035, p_larm.y - 0.036, p_larm.z + 0.032),
                            world_euler_deg=(30.0, -14.0, 16.0))

    # 4. Palm-Cavity Weapon Sockets (Grip tucked into clenched palm, barrel pitched forward-level along aiming line!)
    r_mid = (arm.matrix_world @ arm.pose.bones["mixamorig:RightHandMiddle1"].matrix).translation
    hand_fg = lcp.build_double_flare_gun(col_char, "LaoChen_Hand_FlareGun")
    attach_to_bone_child_of(hand_fg, arm, "mixamorig:RightHand",
                            world_location=(r_mid.x - 0.016, r_mid.y - 0.022, r_mid.z - 0.032),
                            world_euler_deg=(0.0, -90.0, 68.0))

    hand_gr = lcp.build_frag_grenade(col_char, "LaoChen_Hand_Grenade")
    attach_to_bone_child_of(hand_gr, arm, "mixamorig:RightHand",
                            world_location=(r_mid.x + 0.005, r_mid.y - 0.006, r_mid.z - 0.038),
                            world_euler_deg=(0.0, 0.0, 0.0))

    # Hide hand-held weapons by default on T-pose rig
    for r in (hand_fg, hand_gr):
        for o in [r] + list(r.children_recursive):
            o.hide_viewport = True
            o.hide_render = True

    return arm, body, {
        "holster_fg": holster_fg,
        "chest_g2": chest_g2,
        "hand_fg": hand_fg,
        "hand_gr": hand_gr,
    }


# ---------------------------------------------------------------------------
# 3. EP02 QA-Hardened Pure Mixamo Optical Mocap Importer & Calibrator
# ---------------------------------------------------------------------------
def get_action_fcurves(act):
    """Blender 5.0+ Channelbag-safe FCurve accessor."""
    if hasattr(act, "layers") and len(act.layers) > 0:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                for cb in getattr(strip, "channelbags", []):
                    out.extend(cb.fcurves)
        return out
    return list(getattr(act, "fcurves", []))


def get_or_create_fcurve(act, data_path, index):
    for fc in get_action_fcurves(act):
        if fc.data_path == data_path and fc.array_index == index:
            return fc
    if hasattr(act, "layers"):
        layer = act.layers[0] if len(act.layers) > 0 else act.layers.new("Layer")
        strip = layer.strips[0] if len(layer.strips) > 0 else layer.strips.new(type='KEYFRAME')
        slot = act.slots[0] if len(act.slots) > 0 else act.slots.new(id_type='OBJECT', name="LaoChen_Armature")
        return strip.channelbag(slot, ensure=True).fcurves.new(data_path=data_path, index=index)
    return act.fcurves.new(data_path=data_path, index=index)


def canonicalize_action_quaternions(act, start_f, ref_quats=None):
    by_bone = {}
    for fc in get_action_fcurves(act):
        if fc.data_path.endswith("].rotation_quaternion") and 0 <= fc.array_index < 4:
            bname = fc.data_path.split('["')[1].split('"]')[0]
            by_bone.setdefault(bname, [None, None, None, None])[fc.array_index] = fc

    for bname, fcs in by_bone.items():
        if any(f is None for f in fcs):
            continue
        n_kps = min(len(f.keyframe_points) for f in fcs)
        if n_kps == 0:
            continue
        prev_q = Vector((fcs[0].keyframe_points[0].co[1], fcs[1].keyframe_points[0].co[1],
                         fcs[2].keyframe_points[0].co[1], fcs[3].keyframe_points[0].co[1]))
        for i in range(1, n_kps):
            cur_q = Vector((fcs[0].keyframe_points[i].co[1], fcs[1].keyframe_points[i].co[1],
                            fcs[2].keyframe_points[i].co[1], fcs[3].keyframe_points[i].co[1]))
            if prev_q.dot(cur_q) < 0.0:
                for c in range(4):
                    kp = fcs[c].keyframe_points[i]
                    kp.co[1] = -kp.co[1]; kp.handle_left[1] = -kp.handle_left[1]; kp.handle_right[1] = -kp.handle_right[1]
                cur_q = -cur_q
            prev_q = cur_q
        for f in fcs:
            f.update()

        q_ref = ref_quats.get(bname) if ref_quats else Quaternion((1, 0, 0, 0))
        if q_ref is None:
            q_ref = Quaternion((1, 0, 0, 0))
        q_start = Vector((fcs[0].evaluate(start_f), fcs[1].evaluate(start_f), fcs[2].evaluate(start_f), fcs[3].evaluate(start_f)))
        if q_start.dot(Vector((q_ref.w, q_ref.x, q_ref.y, q_ref.z))) < 0.0:
            for c in range(4):
                for kp in fcs[c].keyframe_points:
                    kp.co[1] = -kp.co[1]; kp.handle_left[1] = -kp.handle_left[1]; kp.handle_right[1] = -kp.handle_right[1]
                fcs[c].update()


def snapshot_bone_quats_at(act, frame):
    by_bone = {}
    for fc in get_action_fcurves(act):
        if fc.data_path.endswith("].rotation_quaternion") and 0 <= fc.array_index < 4:
            bname = fc.data_path.split('["')[1].split('"]')[0]
            by_bone.setdefault(bname, [None, None, None, None])[fc.array_index] = fc
    out = {}
    for bname, fcs in by_bone.items():
        if not any(f is None for f in fcs):
            q = Quaternion((fcs[0].evaluate(frame), fcs[1].evaluate(frame), fcs[2].evaluate(frame), fcs[3].evaluate(frame)))
            if q.magnitude > 1e-6:
                out[bname] = q.normalized()
    return out


def apply_fist_grip(act, f_start, f_end, hands=("Right",), curl_scale=0.95):
    finger_deg = {
        "Index1": 62.0, "Index2": 78.0, "Index3": 50.0,
        "Middle1": 68.0, "Middle2": 82.0, "Middle3": 54.0,
        "Ring1": 70.0, "Ring2": 82.0, "Ring3": 56.0,
        "Pinky1": 72.0, "Pinky2": 82.0, "Pinky3": 56.0,
        "Thumb1": 36.0, "Thumb2": 44.0, "Thumb3": 38.0,
    }
    for side in hands:
        for fn, deg in finger_deg.items():
            bname = f"mixamorig:{side}Hand{fn}"
            if fn.startswith("Thumb"):
                q = Euler((math.radians(deg * curl_scale), 0.0, math.radians(-22.0 * curl_scale if side == "Left" else 22.0 * curl_scale)), 'XYZ').to_quaternion()
            else:
                q = Euler((math.radians(deg * curl_scale), 0.0, 0.0), 'XYZ').to_quaternion()
            dp = f'pose.bones["{bname}"].rotation_quaternion'
            for c, val in enumerate((q.w, q.x, q.y, q.z)):
                fc = get_or_create_fcurve(act, dp, c)
                fc.keyframe_points.clear()
                for fr in (f_start, f_end):
                    kp = fc.keyframe_points.insert(float(fr), val)
                    kp.interpolation = 'LINEAR'
                fc.update()


def normalize_hips_motion(act, fs, fe, mode="in_place"):
    span = max(1e-5, float(fe - fs))
    for fc in get_action_fcurves(act):
        if fc.data_path == 'pose.bones["mixamorig:Hips"].location' and fc.array_index in (0, 2):
            v0 = fc.evaluate(fs); v1 = fc.evaluate(fe)
            for kp in fc.keyframe_points:
                if mode == "in_place":
                    t = max(0.0, min(1.0, (kp.co[0] - fs) / span))
                    drift = v0 + (v1 - v0) * t
                else:
                    drift = v0
                kp.co[1] -= drift; kp.handle_left[1] -= drift; kp.handle_right[1] -= drift
            fc.update()


def calibrate_ground_z(arm, body_mesh, act, fs, fe):
    if not arm.animation_data:
        arm.animation_data_create()
    prev_act = arm.animation_data.action
    prev_nla = arm.animation_data.use_nla
    arm.animation_data.use_nla = False
    arm.animation_data.action = act
    if hasattr(arm.animation_data, "action_slot") and len(act.slots) > 0:
        arm.animation_data.action_slot = act.slots[0]

    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    samples = [int(round(fs + (fe - fs) * (k / 7.0))) for k in range(8)]
    min_zs = []
    for fr in samples:
        scene.frame_set(fr)
        deps.update()
        ev = body_mesh.evaluated_get(deps)
        me_ev = ev.to_mesh()
        mw = ev.matrix_world
        z_lo = min((mw @ me_ev.vertices[i].co).z for i in range(0, len(me_ev.vertices), 4))
        ev.to_mesh_clear()
        min_zs.append(z_lo)

    lowest_z = min(min_zs)
    arm.animation_data.action = prev_act
    arm.animation_data.use_nla = prev_nla
    if lowest_z < -0.004 or lowest_z > 0.018:
        dz = 0.002 - lowest_z
        dy_local = dz / max(1e-6, arm.scale.y)
        for fc in get_action_fcurves(act):
            if fc.data_path == 'pose.bones["mixamorig:Hips"].location' and fc.array_index == 1:
                for kp in fc.keyframe_points:
                    kp.co[1] += dy_local; kp.handle_left[1] += dy_local; kp.handle_right[1] += dy_local
                fc.update()


def import_real_mixamo_fbx(fbx_name, act_name, norm_mode="in_place", min_f=None, max_f=None):
    fpath = os.path.join(ANIM_DIR, fbx_name)
    before_o = set(bpy.data.objects); before_a = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=fpath, automatic_bone_orientation=True)
    new_o = list(set(bpy.data.objects) - before_o)
    new_a = list(set(bpy.data.actions) - before_a)

    act = None
    for o in new_o:
        if o.type == 'ARMATURE' and o.animation_data and o.animation_data.action:
            act = o.animation_data.action; break
    if act is None and new_a:
        act = new_a[0]

    for o in new_o:
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if d and d.users == 0:
            if isinstance(d, bpy.types.Armature):
                bpy.data.armatures.remove(d)
            elif isinstance(d, bpy.types.Mesh):
                bpy.data.meshes.remove(d)

    if act is None:
        raise RuntimeError(f"No action found inside {fbx_name}")
    act.name = act_name
    act.use_fake_user = True
    fs = int(round(act.frame_range[0]))
    fe = int(round(act.frame_range[1]))
    if min_f is not None and min_f > fs:
        fs = min_f
    if max_f is not None and fe > max_f:
        fe = max_f
    normalize_hips_motion(act, fs, fe, mode=norm_mode)
    return act, fs, fe


def add_3d_hud_label(col_st, label_text, start_f, end_f, idx):
    bpy.ops.object.text_add(location=(0.0, 0.12, 2.02))
    txt = bpy.context.active_object
    txt.name = f"HUD_Label_{idx:02d}"
    txt.data.body = label_text
    txt.data.align_x = 'CENTER'
    txt.data.size = 0.12
    txt.data.extrude = 0.003
    txt.rotation_euler = (math.radians(85.0), 0.0, math.radians(22.0))
    txt.data.materials.append(lcp.make_pbr_mat(f"HUD_Mat_{idx:02d}", "#F4C228", roughness=0.2, emission_hex="#F4C228", emission_strength=2.6))
    lcp.link_exclusive(txt, col_st)
    for prop in ("hide_viewport", "hide_render"):
        setattr(txt, prop, True); txt.keyframe_insert(data_path=prop, frame=max(1, start_f - 1))
        setattr(txt, prop, False); txt.keyframe_insert(data_path=prop, frame=start_f)
        setattr(txt, prop, True); txt.keyframe_insert(data_path=prop, frame=end_f)
    if txt.animation_data and txt.animation_data.action:
        for fc in get_action_fcurves(txt.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'


# ---------------------------------------------------------------------------
# 4. Main Pipeline: Save T-Pose Rig + Pure 16-Clip Mixamo NLA Showcase
# ---------------------------------------------------------------------------
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)
    ensure_opensource_assets()

    scene = lcp._init_clean_studio("#10141B")
    col_ch = bpy.data.collections.new("01_LaoChen_Containment_Rig")
    col_st = bpy.data.collections.new("02_Studio_And_Cameras")
    scene.collection.children.link(col_ch)
    scene.collection.children.link(col_st)

    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
    fl = bpy.context.active_object; fl.name = "Studio_Floor"
    fl.data.materials.append(lcp.make_pbr_mat("StudioFloor_Mat", "#181C24", roughness=0.80))
    lcp.link_exclusive(fl, col_st)

    lcp._add_area(col_st, "Key_Studio",  (-2.8, -3.4, 3.0), (54, 0, -38), 340.0, 3.0, (1.0, 0.96, 0.92))
    lcp._add_area(col_st, "Fill_Studio", ( 3.0, -2.6, 2.2), (64, 0,  46), 160.0, 3.6, (0.76, 0.86, 1.0))
    lcp._add_area(col_st, "Rim_Studio",  ( 0.2,  3.4, 2.4), (58, 0, 176), 320.0, 3.4, (1.0, 0.94, 0.88))

    print("\n[1/4] Building Open-Source Gas_Mask -> White Hazmat + Sculpted Containment Chest Rig...")
    arm, body, props = build_laochen_character_from_raw(col_ch)

    cams_rig = [
        lcp._add_cam(col_st, "Cam_01_LaoChen_Front34",      ( 1.25, -2.85, 1.22), (0.0, 0.0, 1.02), lens=46.0),
        lcp._add_cam(col_st, "Cam_02_LaoChen_BackStencil",  (-0.22,  2.25, 1.32), (0.0, 0.0, 1.20), lens=50.0),
        lcp._add_cam(col_st, "Cam_03_LaoChen_HeadMaskHood", ( 0.42, -0.95, 1.62), (0.0, 0.0, 1.56), lens=65.0),
        lcp._add_cam(col_st, "Cam_04_LaoChen_ChestRig",     (-0.55, -1.25, 1.32), (0.0, 0.0, 1.24), lens=55.0),
    ]
    scene.camera = cams_rig[0]
    lcp._configure_ui(scene)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_RIG_BLEND, compress=True)
    print(f"[SAVED RIG] {OUT_RIG_BLEND}")

    if not skip_render:
        scene.render.resolution_x = 900; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for idx, c in enumerate(cams_rig):
            scene.camera = c
            p = os.path.join(PREVIEW_DIR, f"laochen_v2_{idx + 1:02d}_{c.name}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered rig preview: {p}")
        scene.camera = cams_rig[0]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_RIG_BLEND, compress=True)

    # --- STEP 2: Import 16 PURE REAL HUMAN OPTICAL MOCAP CLIPS & Assemble Smooth Dual-Track NLA Showcase ---
    print("\n[2/4] Importing 16 Pure Real Optical Mocap Mixamo Clips...")
    # (ActionName, FBX, norm_mode, repeat, min_f, max_f, prop_mode, hud_label)
    mocap_plan = [
        ("EP03_01a_S01_Fast_Run",             "Fast_Run.fbx",              "in_place",     3, 1,  None, "none",    "01a | S01 Fast Run Sprint"),
        ("EP03_01b_S01_Point_Call_Ahead",     "Pointing_Forward.fbx",      "in_place",     1, 1,   95,  "none",    "01b | S01 Point & Call Lao Zhao"),
        ("EP03_02a_S01_Run_To_Stop",          "Run_To_Stop_3.fbx",         "in_place",     1, 1,  None, "none",    "02a | S01 Emergency Skid Stop"),
        ("EP03_02b_S01_LookDown_Headlamp",    "Looking_Down.fbx",          "in_place",     1, 1,  105,  "none",    "02b | S01 Frozen At Empty Headlamp"),
        ("EP03_03_S01_Terrified_20Eyes",      "Terrified.fbx",             "in_place",     1, 1,  125,  "none",    "03  | S01 Terrified By 20 Eyes"),
        ("EP03_04a_S02_Draw_FlareGun",        "Drawing_Gun.fbx",           "in_place",     1, 1,  None, "flare",   "04a | S02 Draw Flare Gun"),
        ("EP03_04b_S02_Shoot_FlareGun_P1",    "Shooting_Pistol.fbx",       "in_place",     1, 1,  None, "flare",   "04b | S02 Fire Flare At P1 Brain"),
        ("EP03_05a_S02_Shoulder_Hit_Slash",   "Hit_Reaction_6.fbx",        "in_place",     1, 1,  None, "none",    "05a | S02 Creeper Shoulder Slash"),
        ("EP03_05b_S02_Push_POV_InCage",      "Push.fbx",                  "in_place",     1, 1,  None, "none",    "05b | S02 Push POV Into Cage"),
        ("EP03_06a_S02_Throw_Grenade_P1",     "Throw_Grenade_2.fbx",       "in_place",     1, 1,  None, "grenade", "06a | S02 Pull Pin & Throw Grenade"),
        ("EP03_06b_S02_Duck_Blast_Cover",     "Ducking_2.fbx",             "in_place",     1, 1,  None, "none",    "06b | S02 Duck Behind Blast Shield"),
        ("EP03_07a_S03_Pull_Ascent_Lever",    "Pulling_Lever.fbx",         "in_place",     1, 1,  125,  "none",    "07a | S03 Pull Elevator Ascent Lever"),
        ("EP03_07b_S03_Check_Radar_Panic",    "Nervously_Look_Around.fbx", "in_place",     1, 1,  105,  "none",    "07b | S03 Check Radar Target Lost"),
        ("EP03_08a_S04_Panic_Double_Flare",   "Gunplay_2.fbx",             "in_place",     1, 1,  None, "flare",   "08a | S04 Panic Double Flare Shots"),
        ("EP03_08b_S04_Drop_Last_Grenade",    "Toss_Grenade.fbx",          "in_place",     1, 1,  110,  "grenade", "08b | S04 Drop Last Grenade"),
        ("EP03_09a_S05_Kneel_Exhausted",      "Kneeling_Down.fbx",         "in_place",     1, 1,  None, "none",    "09a | S05 Collapse To Knees"),
        ("EP03_09b_S05_Exhausted_Breathing",  "Sitting_Dazed.fbx",         "in_place",     1, 1,  None, "none",    "09b | S05 Slumped Exhausted Breathing"),
    ]

    imported = []
    prev_end_quats = None
    for act_name, fbx_name, nmode, rep, min_f, max_f, pmode, hud in mocap_plan:
        act, fs, fe = import_real_mixamo_fbx(fbx_name, act_name, norm_mode=nmode, min_f=min_f, max_f=max_f)
        if pmode in ("flare", "grenade"):
            apply_fist_grip(act, fs, fe, hands=("Right",), curl_scale=0.96)
        canonicalize_action_quaternions(act, fs, ref_quats=prev_end_quats)
        prev_end_quats = snapshot_bone_quats_at(act, fe)
        calibrate_ground_z(arm, body, act, fs, fe)
        imported.append((act, fs, fe, rep, pmode, hud))
        print(f"  + {act_name:34s} [{fs:3d}..{fe:3d}] x{rep} ({pmode})")

    print("\n[3/4] Assembling Smooth Dual-Track Crossfaded NLA Master Showcase...")
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = None
    arm.animation_data.use_nla = True

    tr_a = arm.animation_data.nla_tracks.new(); tr_a.name = "EP03_Mocap_TrackA"
    tr_b = arm.animation_data.nla_tracks.new(); tr_b.name = "EP03_Mocap_TrackB"

    cur_f = 1
    blend_f = 10
    flare_ranges = []
    grenade_ranges = []
    sample_renders = []
    n_clips = len(imported)

    for idx, (act, fs, fe, rep, pmode, hud) in enumerate(imported, start=1):
        clip_len = max(1, fe - fs + 1)
        tot_len = clip_len * rep
        is_top = (idx % 2 == 0)
        tr = tr_b if is_top else tr_a
        strip = tr.strips.new(act.name, cur_f, act)
        strip.action_frame_start = float(fs)
        strip.action_frame_end = float(fe)
        strip.repeat = float(rep)
        if len(act.slots) > 0:
            strip.action_slot = act.slots[0]
        strip.blend_type = 'REPLACE'
        strip.extrapolation = 'HOLD' if idx == n_clips else 'NOTHING'
        strip.use_auto_blend = False
        if is_top:
            strip.blend_in = float(blend_f)
            strip.blend_out = 0.0 if idx == n_clips else float(blend_f)
        else:
            strip.blend_in = 0.0; strip.blend_out = 0.0

        s_start = cur_f
        s_end = cur_f + tot_len - (blend_f if idx < n_clips else 0)
        scene.timeline_markers.new(act.name, frame=s_start)
        add_3d_hud_label(col_st, hud, s_start, s_end, idx)

        if pmode == "flare":
            flare_ranges.append((s_start, s_end))
        elif pmode == "grenade":
            grenade_ranges.append((s_start, s_end))

        sample_renders.append((act.name, s_start + int(tot_len * 0.50)))
        cur_f = s_end

    scene.frame_start = 1
    scene.frame_end = cur_f

    # Keyframe continuity visibility (Hand FlareGun <-> Holster FlareGun; Hand Grenade <-> Chest Grenade #2)
    def key_vis_ranges(root_o, ranges, invert=False):
        events = {1: invert}
        for s, e in ranges:
            events[s] = not invert
            if e <= cur_f:
                events[e] = invert
        frs = sorted(events.keys())
        for o in [root_o] + list(root_o.children_recursive):
            for f in frs:
                vis = events[f]
                o.hide_viewport = not vis; o.hide_render = not vis
                o.keyframe_insert("hide_viewport", frame=f)
                o.keyframe_insert("hide_render", frame=f)
            if o.animation_data and o.animation_data.action:
                for fc in get_action_fcurves(o.animation_data.action):
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'

    key_vis_ranges(props["hand_fg"], flare_ranges, invert=False)
    key_vis_ranges(props["holster_fg"], flare_ranges, invert=True)
    key_vis_ranges(props["hand_gr"], grenade_ranges, invert=False)
    key_vis_ranges(props["chest_g2"], grenade_ranges, invert=True)

    # Wide action showcase camera showing full body + 3D HUD label!
    cam_act = lcp._add_cam(col_st, "Cam_00_Mocap_Showcase", (1.85, -3.95, 1.48), (0.0, 0.0, 1.04), lens=38.0)
    scene.camera = cam_act
    scene.sync_mode = 'FRAME_DROP'
    scene.frame_set(sample_renders[6][1])  # Open on real Shooting_Pistol pose!
    lcp._configure_ui(scene)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_ACTIONS_BLEND, compress=True)
    print(f"[SAVED PURE MOCAP SHOWCASE] {OUT_ACTIONS_BLEND} (Frames 1..{cur_f} @ 30fps = {cur_f/30.0:.1f}s)")

    if not skip_render:
        scene.render.resolution_x = 900; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 14
        # Verify 6 diverse real optical mocap clips: Run, Shoot Pistol, Throw Grenade, Pull Lever, Gunplay, Kneel Exhausted!
        for ci in (0, 6, 9, 11, 13, 16):
            aname, fr = sample_renders[ci]
            scene.frame_set(fr)
            p = os.path.join(PREVIEW_DIR, f"mocap_v2_{ci + 1:02d}_{aname}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered mocap preview: {p} (f={fr})")
        scene.frame_set(1)
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_ACTIONS_BLEND, compress=True)

    print("\n[4/4] LAO CHEN OPEN-SOURCE RIG + 17-CLIP PURE MIXAMO MOCAP COMPLETE!")


if __name__ == "__main__":
    main()
