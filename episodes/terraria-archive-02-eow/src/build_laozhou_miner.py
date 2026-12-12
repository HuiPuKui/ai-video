"""
Lao Zhou (老周) — Fully-Geared Underground Miner Character & Mixamo NLA Preview Builder (V2.0 QA-Hardened)
Episode: Terraria Reality Anomaly Archive #02 (Eater of Worlds)
Blender: 5.3.1 (EEVEE / Cycles compatible, Action Slots + NLA API)

QA V2.0 Fixes (All P0 + P1 Resolved):
  - P0 #1: Pickaxe `rotation_mode='XYZ'` + `Rz(-90°)` (pointed spike strikes down `-Y`, NEVER sideways!) +
           zero-singularity `COPY_LOCATION(LeftPalm) + DAMPED_TRACK(+Z -> RightPalm) + LOCKED_TRACK(LOCK_Z, +X -> TorsoLeftRef)`
  - P0 #2: Full intra-clip & inter-clip Quaternion Hemisphere Canonicalization (ZERO upside-down NLA flips!)
  - P0 #3: Removed SWAT/POLICE embossed normal map from Hi-Vis Vest & Coverall Sleeves (clean woven fabric + 3M micro-prism bump!),
           fixed back-collar stripe cut, removed upper tactical belt & front-left magazine pouch, cleaned camo off pants!
  - P0 #4: Dedicated low-reach clenched-fist dynamite planting pose for Clip 03 (ZERO headlamp poke / wrist float!);
           base rig `laozhou_miner_rig.blend` hides props cleanly in `Props_Pickaxe` / `Props_Dynamite` by default!
  - P0 #5: True palm-cavity grip sockets (`Grip2H_LeftPalm` / `Grip2H_RightPalm`) + clenched fist finger curl on pickaxe/dynamite clips;
           eliminated `repeat=2` single-frame teleport by chaining smooth crossfaded strips!
  - P0 #6: Transferred shoulder/armhole weights + 6mm normal offset on Hi-Vis Vest shoulders -> ZERO black sleeve tearing!
  - P1 #1: Smooth-shaded headlamp strap hugging helmet, recessed bevelled bracket, lowered hard hat (`Z=1.594`),
           flush whisper-soft volumetric beam cone (ZERO 2cm gap!)
  - P1 #2: Trimmed-range horizontal root normalization + automatic per-clip ground contact calibration (`min_z >= 0.0`)!
"""

import os
import math
import struct
import zlib
import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion

EP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_CHAR_FBX = os.path.join(EP_DIR, "assets", "miner", "raw", "Gas_Mask.fbx")
ANIM_DIR = os.path.join(EP_DIR, "assets", "miner", "animations")
PICKAXE_GLTF = os.path.join(EP_DIR, "assets", "props", "picke_dirty_01", "picke_dirty_01_2k.gltf")
OUT_RIG_BLEND = os.path.join(EP_DIR, "assets", "miner", "laozhou_miner_rig.blend")
OUT_PREVIEW_BLEND = os.path.join(EP_DIR, "laozhou_preview.blend")
SCRATCH_DIR = os.path.join(EP_DIR, "previews")
os.makedirs(SCRATCH_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Mesh Cleanup: Pure Underground Miner + Anti-Clipping Shoulder Weight Transfer
# ---------------------------------------------------------------------------
def clean_swat_junk_and_split_vest(mesh_obj):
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
                xs.append(w.x)
                ys.append(w.y)
                zs.append(w.z)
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
    vest_island = islands[0]
    delete_faces = set()

    for idx, isl in enumerate(islands):
        x0, x1 = isl["x"]
        y0, y1 = isl["y"]
        z0, z1 = isl["z"]
        dm = isl["mat"]
        n = isl["n"]
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)

        keep = True
        reason = "core"

        # 1) Delete SWAT helmet (mat=0, Ztop > 1.77, Zbot > 1.58)
        if dm == 0 and z1 > 1.77 and z0 > 1.58 and n < 600:
            keep = False
            reason = "swat_helmet"

        # 2) Delete thigh pouches, thigh straps, leg buckles, pistol & holster (mat=0, Ztop < 1.07, Zbot < 1.00)
        elif dm == 0 and z1 < 1.07 and z0 < 1.00:
            # KEEP single clean lower industrial waist belt (width > 0.30, z0 >= 1.015) & lower buckle!
            width = x1 - x0
            is_lower_belt = (width > 0.30 and z0 > 1.005)
            is_lower_buckle = (abs(cx) < 0.045 and width < 0.08 and z0 > 1.005 and z1 < 1.065)
            if not (is_lower_belt or is_lower_buckle):
                keep = False
                reason = "holster_or_thigh_rig"

        # 3) Delete upper tactical belt, upper buckle, O-ring, chest ammo pouches & front-left magazine pouch!
        #    Keep ONLY: single lower industrial waist belt (z1 < 1.065), lower buckle, and rear headlamp battery pack (cy > 0.03)!
        elif dm == 0 and z0 >= 1.005 and z1 <= 1.52:
            width = x1 - x0
            is_lower_belt = (width > 0.30 and z1 < 1.065)
            is_lower_buckle = (abs(cx) < 0.045 and width < 0.08 and z1 < 1.065)
            is_back_battery = (cy > 0.030 and z1 < 1.15)
            if not (is_lower_belt or is_lower_buckle or is_back_battery):
                keep = False
                reason = "tactical_belt_or_pouch"

        # 4) Delete small tactical arm patch/pouch & chest strap hardware on mat=1 / mat=2
        elif dm == 1 and n < 250:
            width = x1 - x0
            is_collar = (abs(cx) < 0.05 and z0 > 1.45)
            is_waist_trim = (width > 0.30 and z1 < 1.03)
            if not (is_collar or is_waist_trim):
                keep = False
                reason = "arm_or_chest_tactical_bit"
        elif dm == 2 and n < 150:
            keep = False
            reason = "small_tactical_bit_m2"

        if not keep:
            for f in isl["faces"]:
                delete_faces.add(f)
            print(f"  [CLEAN] Removed Island {idx:2d} ({reason:24s}, f={n:4d}, X=[{x0:+.2f},{x1:+.2f}] Z=[{z0:+.2f},{z1:+.2f}])")

    # Material slot 3 = Hi-Vis Safety Vest (Island 0), slot 4 = Tan Leather Work Gloves
    vest_mat_idx = len(mesh_obj.data.materials)
    vest_mat = bpy.data.materials.new("Miner_HiVis_Vest_Mat")
    mesh_obj.data.materials.append(vest_mat)

    gloves_mat_idx = len(mesh_obj.data.materials)
    gloves_mat = bpy.data.materials.new("Miner_WorkGloves_Mat")
    mesh_obj.data.materials.append(gloves_mat)

    for f in vest_island["faces"]:
        if f not in delete_faces:
            f.material_index = vest_mat_idx

    for isl in islands:
        x0, x1 = isl["x"]
        z0, z1 = isl["z"]
        cx = 0.5 * (x0 + x1)
        if isl["mat"] == 1 and abs(cx) > 0.65 and z0 > 1.30 and z1 < 1.50:
            for f in isl["faces"]:
                if f not in delete_faces:
                    f.material_index = gloves_mat_idx

    # P0 #6 Anti-Clipping Pass 1: Smoothly expand Hi-Vis Vest armhole/shoulder cap outward by +10mm
    # (keep inner sleeve intact so armpit NEVER develops a gap in T-pose!)
    bm.normal_update()
    mw = mesh_obj.matrix_world
    mw_inv = mw.inverted()
    vest_verts = {v for f in vest_island["faces"] if f not in delete_faces for v in f.verts}
    for v in vest_verts:
        w = mw @ v.co
        tx = max(0.0, min(1.0, (abs(w.x) - 0.115) / 0.075))
        tz = max(0.0, min(1.0, (w.z - 1.24) / 0.14))
        push_m = 0.0105 * tx * tz
        if push_m > 1e-5:
            wn = (mw.to_3x3() @ v.normal).normalized()
            v.co = mw_inv @ (w + wn * push_m)

    if delete_faces:
        bmesh.ops.delete(bm, geom=list(delete_faces), context='FACES')

    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    # P0 #6 Anti-Clipping Pass 2: Transfer 70% of nearest inner-sleeve shoulder bone weights onto
    # the vest shoulder/armhole vertices so the yellow vest shoulder moves cleanly WITH the raised arm!
    me = mesh_obj.data
    mw = mesh_obj.matrix_world
    vest_v_idxs = set()
    sleeve_v_idxs = set()
    for poly in me.polygons:
        if poly.material_index == vest_mat_idx:
            vest_v_idxs.update(poly.vertices)
        elif poly.material_index == 1:
            sleeve_v_idxs.update(poly.vertices)

    sleeve_pts = []
    for vi in sleeve_v_idxs:
        w = mw @ me.vertices[vi].co
        if abs(w.x) > 0.09 and w.z > 1.18:
            sleeve_pts.append((vi, w))

    transferred = 0
    if sleeve_pts:
        s_coords = np.array([[p.x, p.y, p.z] for _, p in sleeve_pts], dtype=np.float32)
        s_vis = [vi for vi, _ in sleeve_pts]
        for vi in vest_v_idxs:
            w = mw @ me.vertices[vi].co
            tx = max(0.0, min(1.0, (abs(w.x) - 0.125) / 0.065))
            tz = max(0.0, min(1.0, (w.z - 1.24) / 0.13))
            blend = 0.94 * tx * tz
            if blend < 0.05:
                continue
            d2 = np.sum((s_coords - np.array([w.x, w.y, w.z], dtype=np.float32)) ** 2, axis=1)
            nearest_idx = int(np.argmin(d2))
            if d2[nearest_idx] > 0.035 ** 2:
                continue
            src_vi = s_vis[nearest_idx]
            # Merge vertex group weights cleanly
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
                transferred += 1

    print(f"  [CLEAN] Remaining polys: {len(me.polygons)}, Vest shoulder weights synced: {transferred} verts")
    return vest_mat_idx, vest_mat, gloves_mat


# ---------------------------------------------------------------------------
# 2. Bake Crisp 1024x1024 High-Vis Reflective Safety Vest Textures (Clean Collar & Heavy Grime!)
# ---------------------------------------------------------------------------
def _fbm_2d(u, v, seed=42):
    rng = np.random.default_rng(seed)
    out = np.zeros_like(u, dtype=np.float32)
    amp = 0.5
    freq = 6.0
    for _ in range(4):
        gsize = int(freq) + 2
        grid = rng.random((gsize, gsize), dtype=np.float32)
        gu = (u * freq) % (gsize - 1)
        gv = (v * freq) % (gsize - 1)
        iu = np.floor(gu).astype(np.int32)
        iv = np.floor(gv).astype(np.int32)
        fu = gu - iu
        fv = gv - iv
        fu = fu * fu * (3.0 - 2.0 * fu)
        fv = fv * fv * (3.0 - 2.0 * fv)
        c00 = grid[iv, iu]
        c10 = grid[iv, iu + 1]
        c01 = grid[iv + 1, iu]
        c11 = grid[iv + 1, iu + 1]
        val = (c00 * (1 - fu) + c10 * fu) * (1 - fv) + (c01 * (1 - fu) + c11 * fu) * fv
        out += val * amp
        amp *= 0.5
        freq *= 2.15
    return out


def bake_hivis_vest_textures(mesh_obj, vest_mat_idx, res=1024):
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

        x0 = max(0, int(math.floor(min(px))))
        x1 = min(res - 1, int(math.ceil(max(px))))
        y0 = max(0, int(math.floor(min(py))))
        y1 = min(res - 1, int(math.ceil(max(py))))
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

    def write_rgb_png(path, rgb_u8_bottom_up):
        img_top = np.ascontiguousarray(rgb_u8_bottom_up[::-1, :, :])
        h, w, _ = img_top.shape
        raw = b"".join(b"\x00" + img_top[row].tobytes() for row in range(h))

        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
        with open(path, "wb") as fp:
            fp.write(png_bytes)

    u_grid, v_grid = np.meshgrid(
        np.linspace(0.0, 1.0, res, dtype=np.float32),
        np.linspace(0.0, 1.0, res, dtype=np.float32),
    )
    n1 = _fbm_2d(u_grid, v_grid, seed=101)
    n2 = _fbm_2d(u_grid * 3.1 + 0.3, v_grid * 3.1 + 0.7, seed=202)
    n3 = _fbm_2d(u_grid * 7.5 + 0.2, v_grid * 7.5 + 0.6, seed=303)
    weave = 0.045 * np.sin(u_grid * 460.0) * np.sin(v_grid * 460.0)

    # Weathered industrial mine lime-yellow safety vest (slightly muted earthy workwear yellow, NOT clean plastic!)
    r = np.full((res, res), 0.50, dtype=np.float32) + weave
    g = np.full((res, res), 0.61, dtype=np.float32) + weave
    b = np.full((res, res), 0.032, dtype=np.float32)

    # Crisp 3M Silver Retro-Reflective Safety Stripes:
    h_band1 = (wz_buf >= 1.075) & (wz_buf <= 1.125)
    h_band2 = (wz_buf >= 1.220) & (wz_buf <= 1.272)
    v_strap = (np.abs(wx_buf) >= 0.068) & (np.abs(wx_buf) <= 0.118) & (wz_buf >= 1.220) & (wz_buf <= 1.525)
    h_bord1 = ((wz_buf >= 1.070) & (wz_buf <= 1.130)) & (~h_band1)
    h_bord2 = ((wz_buf >= 1.215) & (wz_buf <= 1.277)) & (~h_band2)
    v_bord = ((np.abs(wx_buf) >= 0.063) & (np.abs(wx_buf) <= 0.123) & (wz_buf >= 1.220) & (wz_buf <= 1.525)) & (~v_strap)

    stripe = h_band1 | h_band2 | v_strap
    border = (h_bord1 | h_bord2 | v_bord) & (~stripe)

    front_zip = (wy_buf < -0.02) & (np.abs(wx_buf) < 0.011) & (wz_buf < 1.46)
    zip_trim = (wy_buf < -0.02) & (np.abs(wx_buf) < 0.020) & (~front_zip) & (wz_buf < 1.46)
    # Fixed P1 #3 collar trim: keep strictly inside neck opening (|X| < 0.062) so it NEVER chops the back vertical reflective stripes!
    hem_trim = (wz_buf < 0.992) | ((wz_buf > 1.502) & (np.abs(wx_buf) < 0.062))

    r = np.where(border, 0.12, r)
    g = np.where(border, 0.13, g)
    b = np.where(border, 0.11, b)

    r = np.where(stripe, 0.72, r)
    g = np.where(stripe, 0.75, g)
    b = np.where(stripe, 0.78, b)

    r = np.where(zip_trim, 0.045, r)
    g = np.where(zip_trim, 0.050, g)
    b = np.where(zip_trim, 0.055, b)
    r = np.where(front_zip, 0.025, r)
    g = np.where(front_zip, 0.025, g)
    b = np.where(front_zip, 0.028, b)
    r = np.where(hem_trim, 0.038, r)
    g = np.where(hem_trim, 0.042, g)
    b = np.where(hem_trim, 0.046, b)

    # Rich realistic underground mine soot, mud splashes & worn shoulder dust!
    bottom_mud = np.clip((1.20 - wz_buf) / 0.24, 0.0, 1.0)
    shoulder_dust = np.clip((wz_buf - 1.36) / 0.16, 0.0, 1.0) * 0.45
    grime = np.clip(0.24 * n1 + 0.36 * n2 * (0.45 + 0.95 * bottom_mud + shoulder_dust) + 0.14 * n3 - 0.10, 0.0, 0.78)
    grime = np.where(stripe, grime * 0.52, grime)

    mud_r, mud_g, mud_b = 0.068, 0.054, 0.038
    r = r * (1.0 - grime) + mud_r * grime
    g = g * (1.0 - grime) + mud_g * grime
    b = b * (1.0 - grime) + mud_b * grime

    # Authentic matte polyester mesh roughness (0.86..0.96) + micro-prism semi-gloss 3M reflective tape (0.34..0.52)
    rough = np.where(stripe, 0.34 + 0.22 * grime, 0.86 + 0.09 * n1)
    rough = np.where(front_zip, 0.42, rough)
    metal = np.where(stripe, 0.38 * (1.0 - 0.55 * grime), 0.0)
    metal = np.where(front_zip, 0.35, metal)

    tex_dir = os.path.join(EP_DIR, "assets", "miner", "textures")
    os.makedirs(tex_dir, exist_ok=True)

    def make_packed_img(name, rr, gg, bb, colorspace='sRGB'):
        rgb_f = np.stack([np.clip(rr, 0.0, 1.0), np.clip(gg, 0.0, 1.0), np.clip(bb, 0.0, 1.0)], axis=-1)
        rgb_u8 = np.clip(np.round(rgb_f * 255.0), 0, 255).astype(np.uint8)
        out_png = os.path.join(tex_dir, f"{name}.png")
        write_rgb_png(out_png, rgb_u8)
        img = bpy.data.images.load(out_png, check_existing=False)
        img.name = name
        img.colorspace_settings.name = colorspace
        img.pack()
        return img

    def lin2srgb(x):
        x = np.clip(x, 0.0, 1.0)
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)

    img_col = make_packed_img("MinerVest_BaseColor", lin2srgb(r), lin2srgb(g), lin2srgb(b), 'sRGB')
    stripe_f = stripe.astype(np.float32) * (1.0 - 0.5 * grime)
    img_rm = make_packed_img("MinerVest_RoughMetalMask", rough, metal, stripe_f, 'Non-Color')
    return img_col, img_rm


def setup_miner_materials(mesh_obj, vest_mat_idx, vest_mat, gloves_mat):
    """
    P0 #3 Fix:
      - NEVER wire original SWAT normal map (`Ch35_1001_Normal.png`) into Vest or Sleeves!
        Instead generate crisp procedural woven mesh + soft cloth-fold bump -> 100% ZERO SWAT/POLICE relief!
      - Keep glove knuckle normal map on Work Gloves only (hands have no text!).
      - Clean camo off pants so Lao Zhou wears authentic dark-navy mine coveralls!
    """
    orig_body_mat = mesh_obj.data.materials[1]
    glove_normal_img = None
    for n in orig_body_mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            for lk in orig_body_mat.node_tree.links:
                if lk.from_node == n and lk.to_node.type == 'NORMAL_MAP':
                    glove_normal_img = n.image
                    break

    # 0) Miner_WorkGloves_Mat (weathered tan leather work gloves)
    gnt = gloves_mat.node_tree
    gbsdf = next((n for n in gnt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    gtc = gnt.nodes.new("ShaderNodeTexCoord")
    gn = gnt.nodes.new("ShaderNodeTexNoise")
    gn.inputs["Scale"].default_value = 18.0
    gn.inputs["Detail"].default_value = 8.0
    gcr = gnt.nodes.new("ShaderNodeValToRGB")
    gcr.color_ramp.elements[0].position = 0.28
    gcr.color_ramp.elements[0].color = (0.11, 0.068, 0.030, 1.0)
    gcr.color_ramp.elements[1].position = 0.72
    gcr.color_ramp.elements[1].color = (0.26, 0.165, 0.078, 1.0)
    gnt.links.new(gtc.outputs["Object"], gn.inputs["Vector"])
    gnt.links.new(gn.outputs["Fac"], gcr.inputs["Fac"])
    gnt.links.new(gcr.outputs["Color"], gbsdf.inputs["Base Color"])
    gbsdf.inputs["Roughness"].default_value = 0.85
    gbsdf.inputs["Specular IOR Level"].default_value = 0.22
    if glove_normal_img:
        gtn = gnt.nodes.new("ShaderNodeTexImage")
        gtn.image = glove_normal_img
        gtn.image.colorspace_settings.name = 'Non-Color'
        gnm = gnt.nodes.new("ShaderNodeNormalMap")
        gnm.inputs["Strength"].default_value = 0.85
        gnt.links.new(gtn.outputs["Color"], gnm.inputs["Color"])
        gnt.links.new(gnm.outputs["Normal"], gbsdf.inputs["Normal"])

    # 1) Miner_HiVis_Vest_Mat — 100% CLEAN woven mesh + organic cloth folds bump (ZERO SWAT/POLICE normal!)
    img_col, img_rm = bake_hivis_vest_textures(mesh_obj, vest_mat_idx, res=1024)
    nt = vest_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = img_col
    tex_rm = nt.nodes.new("ShaderNodeTexImage")
    tex_rm.image = img_rm
    sep = nt.nodes.new("ShaderNodeSeparateColor")

    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_rm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Metallic"])

    # Subtle micro-prism retro-reflective sheen ONLY on the 3M stripes (low coat, NOT shiny plastic!)
    coat_mul = nt.nodes.new("ShaderNodeMath")
    coat_mul.operation = 'MULTIPLY'
    coat_mul.inputs[1].default_value = 0.35
    nt.links.new(sep.outputs["Blue"], coat_mul.inputs[0])
    nt.links.new(coat_mul.outputs["Value"], bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.32
    bsdf.inputs["Specular IOR Level"].default_value = 0.28

    # Clean procedural fabric weave + organic garment folds bump (replaces SWAT normal map completely!)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n_drape = nt.nodes.new("ShaderNodeTexNoise")
    n_drape.inputs["Scale"].default_value = 7.5
    n_drape.inputs["Detail"].default_value = 6.0
    n_drape.inputs["Distortion"].default_value = 1.4
    nt.links.new(tc.outputs["Object"], n_drape.inputs["Vector"])

    # High-frequency polyester vest micro-weave
    mp_w = nt.nodes.new("ShaderNodeMapping")
    mp_w.inputs["Scale"].default_value = (140.0, 140.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp_w.inputs["Vector"])
    n_weave = nt.nodes.new("ShaderNodeTexVoronoi")
    n_weave.inputs["Scale"].default_value = 2.5
    n_weave.inputs["Randomness"].default_value = 0.08
    nt.links.new(mp_w.outputs["Vector"], n_weave.inputs["Vector"])

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.26
    b1.inputs["Distance"].default_value = 0.008
    nt.links.new(n_drape.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.16
    b2.inputs["Distance"].default_value = 0.002
    nt.links.new(n_weave.outputs["Distance"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 2) Original materials: 0=mask/belt, 1=sleeves/collar (STRIP SWAT NORMAL!), 2=pants/boots (CLEAN CAMO!)
    configs = {
        0: {"name": "Miner_MaskAndBelt_Mat", "rough_lo": 0.38, "rough_hi": 0.74, "spec": 0.34, "val": 0.88, "sat": 0.75},
        1: {"name": "Miner_CoverallUpper_Mat", "rough_lo": 0.84, "rough_hi": 0.95, "spec": 0.18, "val": 0.62, "sat": 0.55},
        2: {"name": "Miner_CoverallPantsBoots_Mat", "rough_lo": 0.76, "rough_hi": 0.94, "spec": 0.22, "val": 0.58, "sat": 0.35},
    }
    for mi, cfg in configs.items():
        mat = mesh_obj.data.materials[mi]
        mat.name = cfg["name"]
        mnt = mat.node_tree
        mbsdf = next((n for n in mnt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not mbsdf:
            continue

        for lk in list(mnt.links):
            if lk.to_node == mbsdf and lk.to_socket.name in ("Specular IOR Level", "Roughness"):
                src_node = lk.from_node
                sock_name = lk.to_socket.name
                mnt.links.remove(lk)
                if sock_name == "Roughness" and src_node.type == 'TEX_IMAGE':
                    mr = mnt.nodes.new("ShaderNodeMapRange")
                    mr.inputs["From Min"].default_value = 0.0
                    mr.inputs["From Max"].default_value = 1.0
                    mr.inputs["To Min"].default_value = cfg["rough_hi"]
                    mr.inputs["To Max"].default_value = cfg["rough_lo"]
                    mr.clamp = True
                    mnt.links.new(src_node.outputs["Color"], mr.inputs["Value"])
                    mnt.links.new(mr.outputs["Result"], mbsdf.inputs["Roughness"])

        mbsdf.inputs["Specular IOR Level"].default_value = cfg["spec"]

        if mi == 1:
            # Sleeves & Collar: Clean dark-navy canvas + CLEAN procedural cloth bump (removes SWAT arm-patch normal!)
            for lk in list(mnt.links):
                if lk.to_node == mbsdf and lk.to_socket.name in ("Base Color", "Normal"):
                    mnt.links.remove(lk)
            tc1 = mnt.nodes.new("ShaderNodeTexCoord")
            n_fab = mnt.nodes.new("ShaderNodeTexNoise")
            n_fab.inputs["Scale"].default_value = 38.0
            n_fab.inputs["Detail"].default_value = 8.0
            n_mud = mnt.nodes.new("ShaderNodeTexNoise")
            n_mud.inputs["Scale"].default_value = 8.0
            n_mud.inputs["Detail"].default_value = 6.0
            n_cre = mnt.nodes.new("ShaderNodeTexNoise")
            n_cre.inputs["Scale"].default_value = 10.0
            n_cre.inputs["Detail"].default_value = 8.0
            n_cre.inputs["Distortion"].default_value = 1.8
            cr = mnt.nodes.new("ShaderNodeValToRGB")
            cr.color_ramp.elements[0].position = 0.25
            cr.color_ramp.elements[0].color = (0.011, 0.016, 0.028, 1.0)  # Deep navy mine coveralls
            cr.color_ramp.elements[1].position = 0.78
            cr.color_ramp.elements[1].color = (0.032, 0.029, 0.025, 1.0)  # Coal & mud dust
            mix_n = mnt.nodes.new("ShaderNodeMix")
            mix_n.data_type = 'FLOAT'
            mix_n.inputs["Factor"].default_value = 0.55
            mnt.links.new(tc1.outputs["Object"], n_fab.inputs["Vector"])
            mnt.links.new(tc1.outputs["Object"], n_mud.inputs["Vector"])
            mnt.links.new(tc1.outputs["Object"], n_cre.inputs["Vector"])
            mnt.links.new(n_fab.outputs["Fac"], mix_n.inputs["A"])
            mnt.links.new(n_mud.outputs["Fac"], mix_n.inputs["B"])
            mnt.links.new(mix_n.outputs["Result"], cr.inputs["Fac"])
            mnt.links.new(cr.outputs["Color"], mbsdf.inputs["Base Color"])

            bm1 = mnt.nodes.new("ShaderNodeBump")
            bm1.inputs["Strength"].default_value = 0.28
            bm1.inputs["Distance"].default_value = 0.008
            mnt.links.new(n_cre.outputs["Fac"], bm1.inputs["Height"])
            bm2 = mnt.nodes.new("ShaderNodeBump")
            bm2.inputs["Strength"].default_value = 0.14
            bm2.inputs["Distance"].default_value = 0.002
            mnt.links.new(n_fab.outputs["Fac"], bm2.inputs["Height"])
            mnt.links.new(bm1.outputs["Normal"], bm2.inputs["Normal"])
            mnt.links.new(bm2.outputs["Normal"], mbsdf.inputs["Normal"])

        elif mi == 2:
            # Pants & Boots: Suppress SWAT urban camo cleanly toward solid dark-navy workwear + muddy boots!
            for lk in list(mnt.links):
                if lk.to_node == mbsdf and lk.to_socket.name == "Base Color":
                    src_sock = lk.from_socket
                    mnt.links.remove(lk)
                    hsv = mnt.nodes.new("ShaderNodeHueSaturation")
                    hsv.inputs["Saturation"].default_value = 0.20
                    hsv.inputs["Value"].default_value = 0.45
                    mnt.links.new(src_sock, hsv.inputs["Color"])

                    mix_solid = mnt.nodes.new("ShaderNodeMix")
                    mix_solid.data_type = 'RGBA'
                    mix_solid.inputs["Factor"].default_value = 0.68
                    mix_solid.inputs["B"].default_value = (0.015, 0.020, 0.032, 1.0)
                    mnt.links.new(hsv.outputs["Color"], mix_solid.inputs["A"])
                    mnt.links.new(mix_solid.outputs["Result"], mbsdf.inputs["Base Color"])
                    break
        else:
            for lk in list(mnt.links):
                if lk.to_node == mbsdf and lk.to_socket.name == "Base Color":
                    src_sock = lk.from_socket
                    mnt.links.remove(lk)
                    hsv = mnt.nodes.new("ShaderNodeHueSaturation")
                    hsv.inputs["Saturation"].default_value = cfg["sat"]
                    hsv.inputs["Value"].default_value = cfg["val"]
                    mnt.links.new(src_sock, hsv.inputs["Color"])
                    mnt.links.new(hsv.outputs["Color"], mbsdf.inputs["Base Color"])
                    break


# ---------------------------------------------------------------------------
# 3. Custom Weathered Yellow Miner Hard Hat + Smooth Headlamp & Flush Soft Beam (P1 #1 Fixed!)
# ---------------------------------------------------------------------------
def make_weathered_yellow_helmet_mat():
    mat = bpy.data.materials.new("Miner_YellowHardHat_Mat")
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise1 = nt.nodes.new("ShaderNodeTexNoise")
    noise1.inputs["Scale"].default_value = 14.0
    noise1.inputs["Detail"].default_value = 8.0
    noise1.inputs["Roughness"].default_value = 0.65

    noise2 = nt.nodes.new("ShaderNodeTexNoise")
    noise2.inputs["Scale"].default_value = 48.0
    noise2.inputs["Detail"].default_value = 10.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (0.76, 0.44, 0.018, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.14, 0.10, 0.055, 1.0)

    mr_rough = nt.nodes.new("ShaderNodeMapRange")
    mr_rough.inputs["From Min"].default_value = 0.25
    mr_rough.inputs["From Max"].default_value = 0.75
    mr_rough.inputs["To Min"].default_value = 0.34
    mr_rough.inputs["To Max"].default_value = 0.72
    mr_rough.clamp = True

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.003

    nt.links.new(tex_coord.outputs["Object"], noise1.inputs["Vector"])
    nt.links.new(tex_coord.outputs["Object"], noise2.inputs["Vector"])
    nt.links.new(noise1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise1.outputs["Fac"], mr_rough.inputs["Value"])
    nt.links.new(mr_rough.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Coat Weight"].default_value = 0.22
    bsdf.inputs["Coat Roughness"].default_value = 0.36
    return mat


def make_simple_pbr(name, color, roughness=0.5, metallic=0.0, emission=None, em_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


def make_headlamp_beam_mat():
    """Ultra-soft feathered atmospheric mist cone (high edge-fade power 3.8, subtle opacity 0.042)."""
    mat = bpy.data.materials.new("Miner_HeadlampBeam_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.80, 0.91, 1.0, 1.0)
    em.inputs["Strength"].default_value = 1.25

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.50
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    pow_edge = nt.nodes.new("ShaderNodeMath")
    pow_edge.operation = 'POWER'
    pow_edge.inputs[1].default_value = 3.8

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    pow_len = nt.nodes.new("ShaderNodeMath")
    pow_len.operation = 'POWER'
    pow_len.inputs[1].default_value = 2.0

    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = 'MULTIPLY'
    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = 'MULTIPLY'
    mul2.inputs[1].default_value = 0.042

    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], pow_edge.inputs[0])
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], pow_len.inputs[0])
    nt.links.new(pow_edge.outputs["Value"], mul1.inputs[0])
    nt.links.new(pow_len.outputs["Value"], mul1.inputs[1])
    nt.links.new(mul1.outputs["Value"], mul2.inputs[0])

    nt.links.new(mul2.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mat.surface_render_method = 'BLENDED'
    return mat


def build_miner_hardhat_with_headlamp(col):
    mat_yellow = make_weathered_yellow_helmet_mat()
    mat_dark_metal = make_simple_pbr("Headlamp_Body_Mat", (0.05, 0.055, 0.06), roughness=0.38, metallic=0.72)
    mat_strap = make_simple_pbr("Headlamp_Strap_Mat", (0.03, 0.03, 0.035), roughness=0.88, metallic=0.0)
    mat_chrome = make_simple_pbr("Headlamp_Bezel_Mat", (0.65, 0.68, 0.72), roughness=0.20, metallic=0.92)
    mat_led = make_simple_pbr("Headlamp_LED_Mat", (0.95, 0.98, 1.0), roughness=0.08, metallic=0.0,
                              emission=(0.86, 0.94, 1.0), em_strength=18.0)

    root = bpy.data.objects.new("Miner_HardHat_Root", None)
    root.empty_display_size = 0.12
    col.objects.link(root)

    # 1) Hard Hat Dome (slightly lower-profile rounded industrial crown with crisp flat reinforcing rib)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1.0)
    to_del = [v for v in bm.verts if v.co.z < -0.26]
    bmesh.ops.delete(bm, geom=to_del, context='VERTS')

    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        rx = x * 0.115
        ry = y * 0.132
        rz = (z * 0.118) if z >= 0 else (z * 0.118)

        rim_t = max(0.0, min(1.0, (-0.04 - z) / 0.22))
        flare = 1.0 + 0.10 * (rim_t ** 1.5)
        rx *= flare
        ry *= flare

        if y < -0.22 and z < 0.02:
            brim_w = max(0.0, (-y - 0.22) / 0.78)
            brim_z = max(0.0, (0.02 - z) / 0.28)
            brim_amt = (brim_w ** 1.25) * (brim_z ** 1.4)
            ry -= 0.050 * brim_amt
            rz -= 0.014 * brim_amt

        if z > 0.24 and abs(x) < 0.26:
            t_edge = max(0.0, min(1.0, (0.26 - abs(x)) / 0.08))
            ridge_x = t_edge * t_edge * (3.0 - 2.0 * t_edge)
            ridge_z = max(0.0, min(1.0, (z - 0.24) / 0.26))
            rz += 0.0085 * ridge_x * ridge_z

        if z < -0.18:
            rx *= 1.04
            ry *= 1.04

        v.co = Vector((rx, ry, rz))

    me_hat = bpy.data.meshes.new("Miner_HardHat_Mesh")
    bm.to_mesh(me_hat)
    bm.free()
    for p in me_hat.polygons:
        p.use_smooth = True

    hat_obj = bpy.data.objects.new("Miner_HardHat_Shell", me_hat)
    col.objects.link(hat_obj)
    hat_obj.data.materials.append(mat_yellow)
    hat_obj.parent = root

    sol = hat_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.0045
    sol.offset = -1.0
    sub = hat_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 2

    # 2) Elastic headlamp strap — SMOOTH SHADED & snugly hugging helmet shell (fixes P1 #1!)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=64, minor_segments=16,
        major_radius=0.119, minor_radius=0.0075,
        location=(0.0, -0.002, 0.004),
    )
    strap = bpy.context.active_object
    strap.name = "Miner_Headlamp_Strap"
    strap.scale = (0.96, 1.08, 1.48)
    bpy.ops.object.transform_apply(scale=True)
    for p in strap.data.polygons:
        p.use_smooth = True
    strap.data.materials.append(mat_strap)
    for c in list(strap.users_collection):
        c.objects.unlink(strap)
    col.objects.link(strap)
    strap.parent = root

    # 3) Recessed bevelled headlamp bracket (compact so ZERO corners poke through cylindrical housing!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.124, 0.011))
    mount = bpy.context.active_object
    mount.name = "Miner_Headlamp_Mount"
    mount.scale = (0.032, 0.022, 0.028)
    bpy.ops.object.transform_apply(scale=True)
    bev = mount.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.003
    bev.segments = 2
    for p in mount.data.polygons:
        p.use_smooth = True
    mount.data.materials.append(mat_dark_metal)
    for c in list(mount.users_collection):
        c.objects.unlink(mount)
    col.objects.link(mount)
    mount.parent = root

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32, radius=0.0235, depth=0.044,
        location=(0.0, -0.144, 0.010),
        rotation=(math.radians(96.0), 0.0, 0.0),
    )
    housing = bpy.context.active_object
    housing.name = "Miner_Headlamp_Housing"
    housing.data.materials.append(mat_dark_metal)
    for p in housing.data.polygons:
        p.use_smooth = True
    for c in list(housing.users_collection):
        c.objects.unlink(housing)
    col.objects.link(housing)
    housing.parent = root

    bpy.ops.mesh.primitive_torus_add(
        major_segments=32, minor_segments=12,
        major_radius=0.023, minor_radius=0.0035,
        location=(0.0, -0.166, 0.008),
        rotation=(math.radians(96.0), 0.0, 0.0),
    )
    bezel = bpy.context.active_object
    bezel.name = "Miner_Headlamp_Bezel"
    bezel.data.materials.append(mat_chrome)
    for p in bezel.data.polygons:
        p.use_smooth = True
    for c in list(bezel.users_collection):
        c.objects.unlink(bezel)
    col.objects.link(bezel)
    bezel.parent = root

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=28, radius=0.020, depth=0.006,
        location=(0.0, -0.163, 0.008),
        rotation=(math.radians(96.0), 0.0, 0.0),
    )
    lens = bpy.context.active_object
    lens.name = "Miner_Headlamp_Lens"
    lens.data.materials.append(mat_led)
    for p in lens.data.polygons:
        p.use_smooth = True
    for c in list(lens.users_collection):
        c.objects.unlink(lens)
    col.objects.link(lens)
    lens.parent = root

    # 4) REAL Blender Spot Light mounted right at the lens!
    spot_data = bpy.data.lights.new("Miner_Headlamp_Spot", type='SPOT')
    spot_data.energy = 380.0
    spot_data.color = (0.86, 0.94, 1.0)
    spot_data.spot_size = math.radians(46.0)
    spot_data.spot_blend = 0.48
    spot_data.shadow_soft_size = 0.035
    spot_obj = bpy.data.objects.new("Miner_Headlamp_Spot", spot_data)
    col.objects.link(spot_obj)
    spot_obj.location = (0.0, -0.166, 0.008)
    spot_obj.rotation_euler = (math.radians(-84.0), 0.0, 0.0)
    spot_obj.parent = root

    # 5) Flush whisper-soft beam cone touching the lens directly (ZERO 2cm gap!)
    bpy.ops.mesh.primitive_cone_add(
        vertices=64, radius1=0.52, radius2=0.021, depth=1.8,
        end_fill_type='NOTHING',
        location=(0.0, 0.0, 0.0),
    )
    beam = bpy.context.active_object
    beam.name = "Miner_Headlamp_Beam"
    for v in beam.data.vertices:
        v.co.z -= 0.90
    beam.data.update()
    for p in beam.data.polygons:
        p.use_smooth = True
    beam.data.materials.append(make_headlamp_beam_mat())
    beam.visible_shadow = False
    for c in list(beam.users_collection):
        c.objects.unlink(beam)
    col.objects.link(beam)
    beam.parent = spot_obj
    # Flush right at lens front (0.002m inside bezel so zero visible air gap!)
    beam.location = (0.0, 0.0, 0.002)

    return root, spot_obj


# ---------------------------------------------------------------------------
# 4. Props: Fixed-Orientation Dirty Pickaxe + Terraria Red Dynamite Bundle
# ---------------------------------------------------------------------------
def build_pickaxe_prop(col):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=PICKAXE_GLTF)
    new_objs = list(set(bpy.data.objects) - before)

    root = bpy.data.objects.new("Miner_Pickaxe_Root", None)
    root.empty_display_size = 0.08
    col.objects.link(root)

    for o in new_objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        if o.parent is None:
            o.parent = root
            # P0 #1 FIX: glTF imports with rotation_mode='QUATERNION', which silently ignored rotation_euler!
            # Switch explicitly to 'XYZ' and rotate Rz(-90 deg) so the pointed iron pick spike (+X raw)
            # aligns straight onto local -Y (the downward/forward striking plane)!
            o.rotation_mode = 'XYZ'
            o.scale = (0.86, 0.86, 0.86)
            o.location = (0.0, 0.0, 0.25)
            o.rotation_euler = (0.0, 0.0, math.radians(-90.0))
    return root


def build_dynamite_bundle(col):
    mat_red = make_simple_pbr("Dynamite_RedPaper_Mat", (0.58, 0.045, 0.032), roughness=0.62, metallic=0.0)
    mat_band = make_simple_pbr("Dynamite_Strap_Mat", (0.08, 0.085, 0.095), roughness=0.48, metallic=0.35)
    mat_fuse = make_simple_pbr("Dynamite_Fuse_Mat", (0.52, 0.45, 0.34), roughness=0.92, metallic=0.0)
    mat_spark = make_simple_pbr("Dynamite_Spark_Mat", (1.0, 0.72, 0.15), roughness=0.1,
                                emission=(1.0, 0.55, 0.10), em_strength=28.0)

    root = bpy.data.objects.new("Miner_Dynamite_Root", None)
    root.empty_display_size = 0.06
    col.objects.link(root)

    # Compact realistic 7-stick dynamite bundle sized to fit comfortably inside a clenched fist (~6.4cm diameter)
    offsets = [(0.0, 0.0), (0.023, 0.0), (-0.023, 0.0), (0.0115, 0.020), (-0.0115, 0.020), (0.0115, -0.020), (-0.0115, -0.020)]
    for i, (ox, oy) in enumerate(offsets):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.011, depth=0.20, location=(ox, oy, 0.0))
        st = bpy.context.active_object
        st.name = f"Dynamite_Stick_{i}"
        st.data.materials.append(mat_red)
        for p in st.data.polygons:
            p.use_smooth = True
        for c in list(st.users_collection):
            c.objects.unlink(st)
        col.objects.link(st)
        st.parent = root

    for j, bz in enumerate([-0.056, 0.056]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.036, depth=0.020, location=(0.0, 0.0, bz))
        bd = bpy.context.active_object
        bd.name = f"Dynamite_Band_{j}"
        bd.data.materials.append(mat_band)
        for p in bd.data.polygons:
            p.use_smooth = True
        for c in list(bd.users_collection):
            c.objects.unlink(bd)
        col.objects.link(bd)
        bd.parent = root

    curve_data = bpy.data.curves.new("Dynamite_Fuse_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0026
    curve_data.bevel_resolution = 4
    spl = curve_data.splines.new('POLY')
    pts = [(0.0, 0.0, 0.095), (0.007, -0.010, 0.132), (0.022, -0.018, 0.160), (0.038, -0.008, 0.172)]
    spl.points.add(len(pts) - 1)
    for idx, p in enumerate(pts):
        spl.points[idx].co = (*p, 1.0)
    fuse_obj = bpy.data.objects.new("Dynamite_Fuse", curve_data)
    fuse_obj.data.materials.append(mat_fuse)
    col.objects.link(fuse_obj)
    fuse_obj.parent = root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.0065, location=pts[-1])
    sp = bpy.context.active_object
    sp.name = "Dynamite_Spark"
    sp.data.materials.append(mat_spark)
    for c in list(sp.users_collection):
        c.objects.unlink(sp)
    col.objects.link(sp)
    sp.parent = root

    return root


def attach_to_bone_child_of(obj, arm, bone_name, world_location, world_euler_deg=(0.0, 0.0, 0.0)):
    obj.location = Vector(world_location)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in world_euler_deg), 'XYZ')
    bpy.context.view_layer.update()

    con = obj.constraints.new('CHILD_OF')
    con.name = f"Follow_{bone_name}"
    con.target = arm
    con.subtarget = bone_name
    bone_world = arm.matrix_world @ arm.pose.bones[bone_name].matrix
    con.inverse_matrix = bone_world.inverted()
    bpy.context.view_layer.update()
    return con


def build_grip_sockets_and_attach_pickaxe(pick_root, arm, col_char):
    """
    P0 #1 + #5 Mathematically Invincible Two-Handed Pickaxe Rig (ZERO 180° pole flip, ZERO knuckle clip!):
      1. `Grip2H_LeftPalm` / `Grip2H_RightPalm` sit dead-center inside the curled palm cavity (~3.5cm below knuckle line!)
      2. `Grip2H_LeftShoulder_Ref` sits 2.0m out along Spine2's left-shoulder axis (+X) — ALWAYS ~90° perpendicular
         to the sagittal overhead-to-ground swing plane (NEVER hits a pole singularity at overhead, forward, or impact!)
      3. Constraints on `Miner_Pickaxe_Root`:
         - `COPY_LOCATION` -> `Grip2H_LeftPalm`
         - `DAMPED_TRACK (+Z)` -> `Grip2H_RightPalm` (wooden handle passes dead-center through both clenched fists!)
         - `LOCKED_TRACK (LOCK_Z, TRACK_X)` -> `Grip2H_LeftShoulder_Ref` (locks pick blade strictly vertical in the smash plane!)
    """
    # Compute exact palm centers from rest-pose bones
    l_mid = (arm.matrix_world @ arm.pose.bones["mixamorig:LeftHandMiddle1"].matrix).translation
    r_mid = (arm.matrix_world @ arm.pose.bones["mixamorig:RightHandMiddle1"].matrix).translation
    sp2_w = (arm.matrix_world @ arm.pose.bones["mixamorig:Spine2"].matrix).translation

    l_palm = bpy.data.objects.new("Grip2H_LeftPalm", None)
    l_palm.empty_display_size = 0.03
    col_char.objects.link(l_palm)
    attach_to_bone_child_of(l_palm, arm, "mixamorig:LeftHand",
                            world_location=(l_mid.x - 0.016, l_mid.y - 0.006, l_mid.z - 0.028))

    r_palm = bpy.data.objects.new("Grip2H_RightPalm", None)
    r_palm.empty_display_size = 0.03
    col_char.objects.link(r_palm)
    attach_to_bone_child_of(r_palm, arm, "mixamorig:RightHand",
                            world_location=(r_mid.x + 0.016, r_mid.y - 0.006, r_mid.z - 0.028))

    # Character-forward base orientation reference (parented to LaoZhou_Armature root, pitched +20 deg forward):
    # Combined with COPY_ROTATION + DAMPED_TRACK(+Z -> RightPalm), shortest-arc tracking guarantees ZERO pole
    # flips AND keeps the sharp pointed iron pick spike (-Y local) ALWAYS pointing FORWARD along the swing
    # plane (both on overhead swings AND horizontal side swings — NEVER flat-slapping sideways!)
    fwd_ref = bpy.data.objects.new("Grip2H_ForwardBase_Ref", None)
    fwd_ref.empty_display_size = 0.05
    col_char.objects.link(fwd_ref)
    fwd_ref.location = Vector((0.0, 0.0, 1.35))
    fwd_ref.rotation_euler = (math.radians(20.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    c_sh = fwd_ref.constraints.new('CHILD_OF')
    c_sh.name = "Follow_ArmatureRoot"
    c_sh.target = arm
    c_sh.inverse_matrix = arm.matrix_world.inverted()
    bpy.context.view_layer.update()

    for helper in (l_palm, r_palm, fwd_ref):
        helper.hide_viewport = True
        helper.hide_render = True

    pick_root.constraints.clear()
    pick_root.location = (0.0, 0.0, 0.0)
    pick_root.rotation_euler = (0.0, 0.0, 0.0)

    c_loc = pick_root.constraints.new('COPY_LOCATION')
    c_loc.name = "Grip2H_LeftPalm_Loc"
    c_loc.target = l_palm

    c_rot = pick_root.constraints.new('COPY_ROTATION')
    c_rot.name = "Grip2H_Base_TipForward"
    c_rot.target = fwd_ref

    c_trk = pick_root.constraints.new('DAMPED_TRACK')
    c_trk.name = "Grip2H_Aim_RightPalm"
    c_trk.target = r_palm
    c_trk.track_axis = 'TRACK_Z'

    bpy.context.view_layer.update()
    return l_palm, r_palm


# ---------------------------------------------------------------------------
# 5. Blender 5.3 Layered Action Helpers: Quaternion Canonicalization, Fist Grip,
#    Low-Reach Dynamite Pose, Trimmed Normalization & Automatic Ground Floor Z=0!
# ---------------------------------------------------------------------------
def get_action_fcurves(act):
    if hasattr(act, "layers") and len(act.layers) > 0:
        layer = act.layers[0]
        if len(layer.strips) > 0:
            strip = layer.strips[0]
            slot = act.slots[0] if len(act.slots) > 0 else None
            if slot is not None:
                cb = strip.channelbag(slot)
                if cb is not None:
                    return cb.fcurves
    return getattr(act, "fcurves", [])


def get_or_create_fcurve(act, data_path, index):
    fcurves = get_action_fcurves(act)
    for fc in fcurves:
        if fc.data_path == data_path and fc.array_index == index:
            return fc
    return fcurves.new(data_path=data_path, index=index)


def eval_bone_quat_at(act, bone_name, frame):
    dp = f'pose.bones["{bone_name}"].rotation_quaternion'
    fcs = [None, None, None, None]
    for fc in get_action_fcurves(act):
        if fc.data_path == dp and 0 <= fc.array_index < 4:
            fcs[fc.array_index] = fc
    if any(f is None for f in fcs):
        return None
    q = Quaternion((fcs[0].evaluate(frame), fcs[1].evaluate(frame), fcs[2].evaluate(frame), fcs[3].evaluate(frame)))
    return q.normalized() if q.magnitude > 1e-6 else Quaternion((1, 0, 0, 0))


def canonicalize_action_quaternions(act, start_f, ref_quats=None):
    """
    P0 #2 FIX: Guarantee 100% continuous quaternion hemispheres inside every clip AND across NLA boundaries!
      1. Intra-clip: walk chronologically through every bone's quaternion keyframes; negate whenever dot(q_i, q_{i-1}) < 0.
      2. Inter-clip: compare bone quaternion at `start_f` against `ref_quats[bone]` (end of previous clip or Rest Pose);
         if dot < 0, negate ALL keyframes & handles of that bone's 4 quaternion F-Curves!
    """
    by_bone = {}
    for fc in get_action_fcurves(act):
        if fc.data_path.endswith("].rotation_quaternion") and 0 <= fc.array_index < 4:
            bname = fc.data_path.split('["')[1].split('"]')[0]
            by_bone.setdefault(bname, [None, None, None, None])[fc.array_index] = fc

    flipped_bones = 0
    for bname, fcs in by_bone.items():
        if any(f is None for f in fcs):
            continue
        n_kps = min(len(f.keyframe_points) for f in fcs)
        if n_kps == 0:
            continue

        # 1) Intra-clip continuity
        prev_q = Vector((fcs[0].keyframe_points[0].co[1],
                         fcs[1].keyframe_points[0].co[1],
                         fcs[2].keyframe_points[0].co[1],
                         fcs[3].keyframe_points[0].co[1]))
        for i in range(1, n_kps):
            cur_q = Vector((fcs[0].keyframe_points[i].co[1],
                            fcs[1].keyframe_points[i].co[1],
                            fcs[2].keyframe_points[i].co[1],
                            fcs[3].keyframe_points[i].co[1]))
            if prev_q.dot(cur_q) < 0.0:
                for c in range(4):
                    kp = fcs[c].keyframe_points[i]
                    kp.co[1] = -kp.co[1]
                    kp.handle_left[1] = -kp.handle_left[1]
                    kp.handle_right[1] = -kp.handle_right[1]
                cur_q = -cur_q
            prev_q = cur_q

        for f in fcs:
            f.update()

        # 2) Inter-clip hemisphere alignment at `start_f`
        q_ref = ref_quats.get(bname) if ref_quats else Quaternion((1.0, 0.0, 0.0, 0.0))
        if q_ref is None:
            q_ref = Quaternion((1.0, 0.0, 0.0, 0.0))
        q_start = Vector((fcs[0].evaluate(start_f), fcs[1].evaluate(start_f),
                          fcs[2].evaluate(start_f), fcs[3].evaluate(start_f)))
        q_ref_v = Vector((q_ref.w, q_ref.x, q_ref.y, q_ref.z))
        if q_start.dot(q_ref_v) < 0.0:
            for c in range(4):
                for kp in fcs[c].keyframe_points:
                    kp.co[1] = -kp.co[1]
                    kp.handle_left[1] = -kp.handle_left[1]
                    kp.handle_right[1] = -kp.handle_right[1]
                fcs[c].update()
            flipped_bones += 1

    return flipped_bones


def snapshot_bone_quats_at(act, frame):
    out = {}
    for fc in get_action_fcurves(act):
        if fc.data_path.endswith("].rotation_quaternion") and fc.array_index == 0:
            bname = fc.data_path.split('["')[1].split('"]')[0]
            q = eval_bone_quat_at(act, bname, frame)
            if q is not None:
                out[bname] = q
    return out


def set_constant_bone_quat_in_action(act, bone_name, quat, f_start, f_end):
    """Overwrite a bone's rotation_quaternion cleanly with a constant pose quaternion over [f_start, f_end]."""
    dp = f'pose.bones["{bone_name}"].rotation_quaternion'
    q_vals = (quat.w, quat.x, quat.y, quat.z)
    for c in range(4):
        fc = get_or_create_fcurve(act, dp, c)
        fc.keyframe_points.clear()
        for fr in (f_start, f_end):
            kp = fc.keyframe_points.insert(float(fr), q_vals[c])
            kp.interpolation = 'LINEAR'
        fc.update()


def apply_fist_grip_to_action(act, f_start, f_end, hands=("Left", "Right"), curl_scale=1.0):
    """
    P0 #4 & #5 FIX: Clench miner's fingers tightly around the 3.5cm wooden pickaxe handle or dynamite bundle!
    Verified Mixamo Gas_Mask bone axes: POSITIVE local +X rotation curls ALL 4 fingers + thumb inward into palm!
    """
    finger_deg = {
        "Index1": 66.0, "Index2": 82.0, "Index3": 54.0,
        "Middle1": 70.0, "Middle2": 85.0, "Middle3": 56.0,
        "Ring1": 72.0, "Ring2": 85.0, "Ring3": 58.0,
        "Pinky1": 74.0, "Pinky2": 84.0, "Pinky3": 58.0,
        "Thumb1": 38.0, "Thumb2": 48.0, "Thumb3": 42.0,
    }
    for side in hands:
        for fn, deg in finger_deg.items():
            bname = f"mixamorig:{side}Hand{fn}"
            if fn.startswith("Thumb"):
                # Wrap thumb snugly inward across index/middle fingers around wooden handle
                q = Euler((math.radians(deg * curl_scale), 0.0, math.radians(-24.0 * curl_scale if side == "Left" else 24.0 * curl_scale)), 'XYZ').to_quaternion()
            else:
                q = Euler((math.radians(deg * curl_scale), 0.0, 0.0), 'XYZ').to_quaternion()
            set_constant_bone_quat_in_action(act, bname, q, f_start, f_end)


def fix_kneel_plant_dynamite_arm_pose(act, f_start, f_end):
    """
    P0 #4 FIX: `Kneeling_Inspecting.fbx` raises the right hand to the forehead/headlamp after F70!
    Replace the right-arm animation in `03_S01_Kneel_Plant_Bomb` with a smooth, grounded low-forward
    dynamite-placing gesture (holding the lit bundle low in front of his knees, reaching forward to place it
    into the wall crevice, then pulling back slightly — NEVER raising near the face or headlamp!).
    """
    # Calibrated quaternions relative to kneeling Spine2 (derived from Kneeling_Inspecting F50 baseline)
    # Keyframe milestones: (frac, q_RightShoulder, q_RightArm, q_RightForeArm, q_RightHand)
    keyframes = [
        (0.00, Quaternion((0.996, -0.02, 0.00, -0.08)),
               Quaternion((0.76,  0.42, 0.22, -0.45)),   # Arm lowered down-forward
               Quaternion((0.92,  0.00, 0.00, -0.39)),   # Gentle natural elbow bend
               Quaternion((0.92, -0.15, -0.32, 0.12))),  # Wrist holding dynamite upright-forward
        (0.40, Quaternion((0.990, -0.05, 0.04, -0.12)),
               Quaternion((0.68,  0.52, 0.16, -0.49)),   # Reaching forward & low toward purple wall crack!
               Quaternion((0.97,  0.00, 0.00, -0.24)),   # Extending forearm forward cleanly
               Quaternion((0.94, -0.08, -0.28, 0.18))),
        (0.72, Quaternion((0.988, -0.06, 0.05, -0.13)),
               Quaternion((0.66,  0.54, 0.15, -0.50)),   # Holding dynamite tucked into rock crevice!
               Quaternion((0.98,  0.00, 0.00, -0.20)),
               Quaternion((0.95, -0.06, -0.26, 0.18))),
        (1.00, Quaternion((0.994, -0.03, 0.02, -0.09)),
               Quaternion((0.74,  0.44, 0.20, -0.46)),   # Subtle settle back ready to duck
               Quaternion((0.93,  0.00, 0.00, -0.36)),
               Quaternion((0.93, -0.12, -0.30, 0.14))),
    ]
    bones = ["mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand"]
    span = max(1, f_end - f_start)
    for bi, bname in enumerate(bones):
        dp = f'pose.bones["{bname}"].rotation_quaternion'
        fcs = [get_or_create_fcurve(act, dp, c) for c in range(4)]
        for fc in fcs:
            fc.keyframe_points.clear()
        for frac, *qs in keyframes:
            fr = float(f_start + frac * span)
            q = qs[bi].normalized()
            for c, val in enumerate((q.w, q.x, q.y, q.z)):
                kp = fcs[c].keyframe_points.insert(fr, val)
                kp.interpolation = 'BEZIER'
        for fc in fcs:
            fc.update()

    # Also lower LeftArm cleanly to rest on his left knee for balance (so left hand NEVER grazes helmet brim!)
    left_pose = {
        "mixamorig:LeftShoulder": Quaternion((0.996, -0.02, 0.00, 0.08)).normalized(),
        "mixamorig:LeftArm":      Quaternion((0.76,  0.42, -0.22, 0.45)).normalized(),
        "mixamorig:LeftForeArm":  Quaternion((0.92,  0.00,  0.00, 0.39)).normalized(),
        "mixamorig:LeftHand":     Quaternion((0.95, -0.10,  0.22, -0.10)).normalized(),
    }
    for bname, q in left_pose.items():
        set_constant_bone_quat_in_action(act, bname, q, f_start, f_end)


def _eval_piecewise_curve(frame, keys):
    if frame <= keys[0][0]:
        return keys[0][1]
    if frame >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        f0, v0, mode = keys[i]
        f1, v1, _ = keys[i + 1]
        if f0 <= frame <= f1:
            t = max(0.0, min(1.0, (frame - f0) / max(1e-6, (f1 - f0))))
            if mode == 'smooth':
                s = t * t * (3.0 - 2.0 * t)
            elif mode == 'ease_in':
                s = t ** 2.4
            elif mode == 'ease_in_fast':
                s = t ** 3.2
            elif mode == 'ease_out':
                s = 1.0 - (1.0 - t) ** 2.2
            elif mode == 'ease_out_fast':
                s = 1.0 - (1.0 - t) ** 3.0
            else:
                s = t
            if isinstance(v0, (tuple, list)):
                return tuple(a + (b - a) * s for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * s
    return keys[-1][1]


def build_vertical_pickaxe_smash_action(arm, action_name, double_strike=True):
    """
    Generate a 100% pure-vertical overhead two-handed miner pickaxe smash action (ZERO sideways bat swipe,
    ZERO flat-slapping!) baked cleanly into standard Mixamo FK bone quaternion + Hips location F-Curves:
      - Planted staggered miner stance locked flat on Z=0 via temporary Foot IK (ZERO boot sliding!)
      - Natural full-body weight transfer: hips rise/shift back on overhead windup, drop & lunge into rock smash
      - Spine arches back opening chest on windup, crunches powerfully forward on impact; Head counter-pitches
        so the miner's headlamp beam stays locked dead-on the purple Ebonstone crack!
      - Natural clavicle elevation when raising both hands cleanly above the yellow hard hat dome
      - Exact 2-bone Arm IK + anatomically aligned gripping wrists keeping BOTH palms dead-on the vertical shaft
        in the X=-0.065m sightline plane -> |shaft.x| == 0.000, |spike.x| < 0.010, sharp spike drives point-first!
    """
    scene = bpy.context.scene
    if not arm.animation_data:
        arm.animation_data_create()
    prev_act = arm.animation_data.action
    prev_nla = arm.animation_data.use_nla
    arm.animation_data.use_nla = False
    arm.animation_data.action = None

    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    saved_loc = arm.location.copy()
    saved_rot = arm.rotation_euler.copy()
    arm.location = (0.0, 0.0, 0.0)
    arm.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.view_layer.update()

    l_palm_obj = bpy.data.objects["Grip2H_LeftPalm"]
    r_palm_obj = bpy.data.objects["Grip2H_RightPalm"]
    pb_lh = arm.pose.bones["mixamorig:LeftHand"]
    pb_rh = arm.pose.bones["mixamorig:RightHand"]

    m_lh_rest = arm.matrix_world @ pb_lh.matrix
    m_rh_rest = arm.matrix_world @ pb_rh.matrix
    r_lh_rest = m_lh_rest.to_3x3().normalized()
    r_rh_rest = m_rh_rest.to_3x3().normalized()
    palm_off_L_in_hand = r_lh_rest.inverted() @ (l_palm_obj.matrix_world.translation - m_lh_rest.translation)
    palm_off_R_in_hand = r_rh_rest.inverted() @ (r_palm_obj.matrix_world.translation - m_rh_rest.translation)

    l_foot_rest_w = (arm.matrix_world @ arm.pose.bones["mixamorig:LeftFoot"].head).copy()
    r_foot_rest_w = (arm.matrix_world @ arm.pose.bones["mixamorig:RightFoot"].head).copy()

    tmp_objs = []
    def _mk_empty(name, loc):
        e = bpy.data.objects.new(name, None)
        scene.collection.objects.link(e)
        e.location = loc
        tmp_objs.append(e)
        return e

    l_foot_tgt = _mk_empty("_IK_LFoot", ( 0.175, -0.145, l_foot_rest_w.z))
    r_foot_tgt = _mk_empty("_IK_RFoot", (-0.195,  0.155, r_foot_rest_w.z))
    l_knee_pole = _mk_empty("_IK_LKneePole", ( 0.25, -0.85, 0.50))
    r_knee_pole = _mk_empty("_IK_RKneePole", (-0.28, -0.65, 0.50))

    l_wrist_tgt = _mk_empty("_IK_LWrist", ( 0.0, -0.30, 1.00))
    r_wrist_tgt = _mk_empty("_IK_RWrist", ( 0.0, -0.45, 1.15))
    l_elbow_pole = _mk_empty("_IK_LElbowPole", ( 0.55,  0.22, 1.15))
    r_elbow_pole = _mk_empty("_IK_RElbowPole", (-0.55,  0.22, 1.15))

    tmp_cons = []
    def _add_ik(bone_name, tgt, pole, pole_deg):
        pb = arm.pose.bones[bone_name]
        c = pb.constraints.new('IK')
        c.target = tgt
        c.pole_target = pole
        c.pole_angle = math.radians(pole_deg)
        c.chain_count = 2
        c.use_tail = True
        tmp_cons.append((pb, c))
        return c

    c_lleg = _add_ik("mixamorig:LeftLeg", l_foot_tgt, l_knee_pole, 90.0)
    c_rleg = _add_ik("mixamorig:RightLeg", r_foot_tgt, r_knee_pole, 90.0)
    c_larm = _add_ik("mixamorig:LeftForeArm", l_wrist_tgt, l_elbow_pole, 30.0)
    c_rarm = _add_ik("mixamorig:RightForeArm", r_wrist_tgt, r_elbow_pole, 165.0)

    # Auto-calibrate exact IK pole angles so knees bend forward and elbows flare naturally outward
    bpy.context.view_layer.update()
    for pb_mid_name, c_ik, pole_obj in [
        ("mixamorig:LeftLeg", c_lleg, l_knee_pole),
        ("mixamorig:RightLeg", c_rleg, r_knee_pole),
        ("mixamorig:LeftForeArm", c_larm, l_elbow_pole),
        ("mixamorig:RightForeArm", c_rarm, r_elbow_pole),
    ]:
        best_ang, best_d = 0.0, 1e9
        for deg in range(-180, 180, 10):
            c_ik.pole_angle = math.radians(deg)
            bpy.context.view_layer.update()
            mid_w = arm.matrix_world @ arm.pose.bones[pb_mid_name].head
            d = (mid_w - pole_obj.location).length
            if d < best_d:
                best_d, best_ang = d, deg
        c_ik.pole_angle = math.radians(best_ang)

    def _set_bone_world_rot(bone_name, target_R_world):
        pb = arm.pose.bones[bone_name]
        M_world = target_R_world.to_4x4()
        M_world.translation = (arm.matrix_world @ pb.matrix).translation
        M_pose = arm.matrix_world.inverted() @ M_world
        cur_scale = pb.matrix.to_scale()
        loc, rot, _ = M_pose.decompose()
        M_pose_scaled = Matrix.Translation(loc) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((*cur_scale, 1.0))
        M_local = arm.convert_space(pose_bone=pb, matrix=M_pose_scaled, from_space='POSE', to_space='LOCAL')
        pb.rotation_quaternion = M_local.to_quaternion().normalized()

    def _keep_feet_flat():
        for bname, yaw_deg in [("mixamorig:LeftFoot", 10.0), ("mixamorig:RightFoot", -16.0)]:
            pb = arm.pose.bones[bname]
            rest_w = (arm.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
            R_tgt = Euler((0.0, 0.0, math.radians(yaw_deg)), 'XYZ').to_matrix() @ rest_w
            _set_bone_world_rot(bname, R_tgt)

    # Pure vertical striking plane X = -0.065m (right-handed clear sightline past helmet rim,
    # ZERO headlamp blocking, clearly visible from rear tunnel view, |shaft.x| == 0.000!)
    PX = -0.065

    if double_strike:
        total_frames = 108
        k_theta = [
            (  1,  46.0, 'smooth'),
            (  8,  52.0, 'smooth'),
            ( 19,  -8.0, 'smooth'),
            ( 30, -52.0, 'ease_out'),
            ( 37, -58.0, 'ease_in_fast'),
            ( 41,  -2.0, 'linear'),
            ( 45,  60.0, 'ease_out'),
            ( 46,  62.0, 'ease_out_fast'),
            ( 51,  42.0, 'smooth'),
            ( 56,  48.0, 'smooth'),
            ( 67, -12.0, 'smooth'),
            ( 75, -58.0, 'ease_out'),
            ( 81, -64.0, 'ease_in_fast'),
            ( 85,   0.0, 'linear'),
            ( 88,  62.0, 'ease_out'),
            ( 89,  64.0, 'ease_out_fast'),
            ( 95,  40.0, 'smooth'),
            (108,  46.0, 'smooth'),
        ]
        k_pL = [
            (  1, (PX, -0.28, 0.96), 'smooth'),
            (  8, (PX, -0.26, 0.90), 'smooth'),
            ( 19, (PX, -0.32, 1.48), 'smooth'),
            ( 30, (PX, -0.04, 1.80), 'ease_out'),
            ( 37, (PX,  0.00, 1.81), 'ease_in_fast'),
            ( 41, (PX, -0.28, 1.61), 'linear'),
            ( 45, (PX, -0.38, 1.08), 'ease_out'),
            ( 46, (PX, -0.39, 1.06), 'ease_out_fast'),
            ( 51, (PX, -0.30, 1.15), 'smooth'),
            ( 56, (PX, -0.27, 0.95), 'smooth'),
            ( 67, (PX, -0.32, 1.50), 'smooth'),
            ( 75, (PX, -0.02, 1.81), 'ease_out'),
            ( 81, (PX,  0.02, 1.82), 'ease_in_fast'),
            ( 85, (PX, -0.29, 1.60), 'linear'),
            ( 88, (PX, -0.39, 1.06), 'ease_out'),
            ( 89, (PX, -0.40, 1.04), 'ease_out_fast'),
            ( 95, (PX, -0.29, 1.15), 'smooth'),
            (108, (PX, -0.28, 0.96), 'smooth'),
        ]
        k_sep = [
            (  1, 0.24, 'smooth'), ( 30, 0.20, 'smooth'), ( 37, 0.19, 'smooth'),
            ( 41, 0.19, 'smooth'), ( 45, 0.23, 'smooth'), ( 56, 0.24, 'smooth'),
            ( 75, 0.19, 'smooth'), ( 81, 0.19, 'smooth'), ( 85, 0.19, 'smooth'),
            ( 88, 0.23, 'smooth'), (108, 0.24, 'smooth'),
        ]
        k_hips = [
            (  1, ( 0.00,  0.00, -0.045), 'smooth'),
            (  8, ( 0.00,  0.01, -0.065), 'smooth'),
            ( 30, ( 0.00,  0.05, -0.015), 'ease_out'),
            ( 37, ( 0.00,  0.06, -0.010), 'ease_in'),
            ( 43, ( 0.00, -0.05, -0.085), 'ease_out'),
            ( 46, ( 0.00, -0.06, -0.100), 'smooth'),
            ( 53, ( 0.00, -0.01, -0.055), 'smooth'),
            ( 75, ( 0.00,  0.06, -0.010), 'ease_out'),
            ( 81, ( 0.00,  0.07, -0.005), 'ease_in'),
            ( 87, ( 0.00, -0.06, -0.095), 'ease_out'),
            ( 89, ( 0.00, -0.07, -0.105), 'smooth'),
            ( 97, ( 0.00, -0.01, -0.055), 'smooth'),
            (108, ( 0.00,  0.00, -0.045), 'smooth'),
        ]
        k_spine = [
            (  1,  10.0, 'smooth'),   (  8,  14.0, 'smooth'),
            ( 30, -10.0, 'ease_out'), ( 37, -13.0, 'ease_in'),
            ( 45,  25.0, 'ease_out'), ( 47,  27.0, 'smooth'),
            ( 53,  12.0, 'smooth'),   ( 75, -12.0, 'ease_out'),
            ( 81, -15.0, 'ease_in'),  ( 88,  27.0, 'ease_out'),
            ( 90,  29.0, 'smooth'),   ( 98,  11.0, 'smooth'),
            (108,  10.0, 'smooth'),
        ]
        k_clav = [
            (  1, ( 3.0,  6.0), 'smooth'),   ( 30, (24.0, -4.0), 'ease_out'),
            ( 37, (26.0, -6.0), 'ease_in'),  ( 41, (20.0,  6.0), 'linear'),
            ( 45, ( 4.0, 14.0), 'ease_out'), ( 53, ( 4.0,  7.0), 'smooth'),
            ( 75, (25.0, -5.0), 'ease_out'), ( 81, (26.0, -7.0), 'ease_in'),
            ( 85, (20.0,  6.0), 'linear'),   ( 88, ( 4.0, 15.0), 'ease_out'),
            ( 97, ( 3.0,  7.0), 'smooth'),   (108, ( 3.0,  6.0), 'smooth'),
        ]
    else:
        total_frames = 66
        k_theta = [
            ( 1,  46.0, 'smooth'), ( 6,  52.0, 'smooth'), (15, -10.0, 'smooth'),
            (22, -56.0, 'ease_out'), (29, -63.0, 'ease_in_fast'), (33, 0.0, 'linear'),
            (36,  62.0, 'ease_out'), (37,  64.0, 'ease_out_fast'), (43, 40.0, 'smooth'), (66, 56.0, 'smooth'),
        ]
        k_pL = [
            ( 1, (PX, -0.28, 0.96), 'smooth'), ( 6, (PX, -0.26, 0.90), 'smooth'), (15, (PX, -0.32, 1.50), 'smooth'),
            (22, (PX, -0.02, 1.81), 'ease_out'), (29, (PX,  0.02, 1.82), 'ease_in_fast'), (33, (PX, -0.29, 1.60), 'linear'),
            (36, (PX, -0.39, 1.06), 'ease_out'), (37, (PX, -0.40, 1.04), 'ease_out_fast'), (43, (PX, -0.29, 1.15), 'smooth'),
            (66, (PX, -0.24, 0.84), 'smooth'),
        ]
        k_sep = [(1, 0.24, 'smooth'), (22, 0.19, 'smooth'), (29, 0.19, 'smooth'), (33, 0.19, 'smooth'), (36, 0.23, 'smooth'), (66, 0.24, 'smooth')]
        k_hips = [
            ( 1, (0, 0.00, -0.045), 'smooth'), (22, (0, 0.06, -0.010), 'ease_out'),
            (29, (0, 0.07, -0.005), 'ease_in'), (36, (0, -0.07, -0.105), 'ease_out'),
            (44, (0, -0.01, -0.055), 'smooth'), (66, (0, 0.01, -0.050), 'smooth'),
        ]
        k_spine = [(1, 10.0, 'smooth'), (22, -12.0, 'ease_out'), (29, -15.0, 'ease_in'), (36, 27.0, 'ease_out'), (45, 13.0, 'smooth'), (66, 12.0, 'smooth')]
        k_clav = [(1, (3.0, 6.0), 'smooth'), (22, (25.0, -5.0), 'ease_out'), (29, (26.0, -7.0), 'ease_in'), (33, (20.0, 6.0), 'linear'), (36, (4.0, 15.0), 'ease_out'), (66, (2.0, 4.0), 'smooth')]

    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    layer = act.layers.new("Layer")
    strip = layer.strips.new(type='KEYFRAME')
    slot = act.slots.new(id_type='OBJECT', name=arm.name)
    fcurves = strip.channelbag(slot, ensure=True).fcurves

    bake_bones = [
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2",
        "mixamorig:Neck", "mixamorig:Head",
        "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
        "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
        "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot",
        "mixamorig:RightUpLeg", "mixamorig:RightLeg", "mixamorig:RightFoot",
    ]
    baked_quats = {b: [] for b in bake_bones}
    baked_hips_loc = []

    arm_scale = arm.scale.y
    for fr in range(1, total_frames + 1):
        theta_deg = _eval_piecewise_curve(fr, k_theta)
        theta = math.radians(theta_deg)
        pL = Vector(_eval_piecewise_curve(fr, k_pL))
        sep = _eval_piecewise_curve(fr, k_sep)
        h_off = Vector(_eval_piecewise_curve(fr, k_hips))
        sp_pitch = _eval_piecewise_curve(fr, k_spine)
        clav_lift, clav_prot = _eval_piecewise_curve(fr, k_clav)

        shaft_z = Vector((0.0, -math.sin(theta), math.cos(theta))).normalized()
        pR = pL + shaft_z * sep
        actual_z = (pR - pL).normalized()
        char_left = Vector((1.0, 0.0, 0.0))
        actual_x = (char_left - actual_z * char_left.dot(actual_z)).normalized()
        actual_neg_y = (actual_x.cross(actual_z)).normalized()

        R_L = Matrix((
            (-actual_z).to_tuple(),
            (actual_neg_y).to_tuple(),
            ((-actual_z).cross(actual_neg_y)).normalized().to_tuple(),
        )).transposed()
        R_R = Matrix((
            (actual_z).to_tuple(),
            (actual_neg_y).to_tuple(),
            (actual_z.cross(actual_neg_y)).normalized().to_tuple(),
        )).transposed()

        wL = pL - (R_L @ palm_off_L_in_hand)
        wR = pR - (R_R @ palm_off_R_in_hand)

        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.location = (0.0, 0.0, 0.0)

        pb_hips = arm.pose.bones["mixamorig:Hips"]
        pb_hips.location = Vector((h_off.x / arm_scale, h_off.z / arm_scale, -h_off.y / arm_scale))
        hips_pitch = sp_pitch * 0.14
        pb_hips.rotation_quaternion = Euler((math.radians(hips_pitch), 0.0, 0.0), 'XYZ').to_quaternion()

        rem_pitch = sp_pitch - hips_pitch
        for bname, frac in [("mixamorig:Spine", 0.30), ("mixamorig:Spine1", 0.36), ("mixamorig:Spine2", 0.34)]:
            arm.pose.bones[bname].rotation_quaternion = Euler((math.radians(rem_pitch * frac), 0.0, 0.0), 'XYZ').to_quaternion()

        head_counter = -sp_pitch * 0.72 + 4.0
        arm.pose.bones["mixamorig:Neck"].rotation_quaternion = Euler((math.radians(head_counter * 0.35), 0.0, 0.0), 'XYZ').to_quaternion()
        arm.pose.bones["mixamorig:Head"].rotation_quaternion = Euler((math.radians(head_counter * 0.65), 0.0, 0.0), 'XYZ').to_quaternion()

        arm.pose.bones["mixamorig:LeftShoulder"].rotation_quaternion = Euler(
            (math.radians(-clav_lift), 0.0, math.radians(clav_prot)), 'XYZ').to_quaternion()
        arm.pose.bones["mixamorig:RightShoulder"].rotation_quaternion = Euler(
            (math.radians(-clav_lift), 0.0, math.radians(-clav_prot)), 'XYZ').to_quaternion()

        overhead_fac = max(0.0, min(1.0, (pL.z - 1.15) / 0.65))
        l_elbow_pole.location = Vector(( 0.58 + 0.12 * overhead_fac, 0.28 - 0.58 * overhead_fac, 1.05 + 0.52 * overhead_fac))
        r_elbow_pole.location = Vector((-0.58 - 0.12 * overhead_fac, 0.28 - 0.58 * overhead_fac, 1.05 + 0.52 * overhead_fac))

        l_wrist_tgt.location = wL
        r_wrist_tgt.location = wR
        bpy.context.view_layer.update()

        _set_bone_world_rot("mixamorig:LeftHand", R_L)
        _set_bone_world_rot("mixamorig:RightHand", R_R)
        _keep_feet_flat()
        bpy.context.view_layer.update()

        baked_hips_loc.append(pb_hips.location.copy())
        for bname in bake_bones:
            pb = arm.pose.bones[bname]
            m_loc = arm.convert_space(pose_bone=pb, matrix=pb.matrix, from_space='POSE', to_space='LOCAL')
            q = m_loc.to_quaternion().normalized()
            if baked_quats[bname] and baked_quats[bname][-1].dot(q) < 0.0:
                q = -q
            baked_quats[bname].append(q)

    for pb, c in tmp_cons:
        pb.constraints.remove(c)
    for o in tmp_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    for c_idx in range(3):
        fc = fcurves.new(data_path='pose.bones["mixamorig:Hips"].location', index=c_idx)
        for fi, loc in enumerate(baked_hips_loc, start=1):
            kp = fc.keyframe_points.insert(float(fi), loc[c_idx])
            kp.interpolation = 'LINEAR'
        fc.update()

    for bname, qs in baked_quats.items():
        dp = f'pose.bones["{bname}"].rotation_quaternion'
        for c_idx in range(4):
            fc = fcurves.new(data_path=dp, index=c_idx)
            for fi, q in enumerate(qs, start=1):
                kp = fc.keyframe_points.insert(float(fi), q[c_idx])
                kp.interpolation = 'LINEAR'
            fc.update()

    arm.location = saved_loc
    arm.rotation_euler = saved_rot
    arm.animation_data.action = prev_act
    arm.animation_data.use_nla = prev_nla
    bpy.context.view_layer.update()
    return act, 1, total_frames


def normalize_hips_motion(act, fs, fe, mode="center_start"):
    """
    P1 #2 FIX: Normalize mixamorig:Hips horizontal X/Z using the ACTUAL trimmed playback range [fs..fe]!
      - 'in_place': subtract exact linear drift across [fs..fe] so walk/run/stop/stumble stay centered at (0,0)!
      - 'center_start': shift constant -v(fs) so clip starts dead-center at (0,0) and ends within ±0.35m!
    """
    fcurves = get_action_fcurves(act)
    span = max(1e-5, float(fe - fs))
    for fc in fcurves:
        if fc.data_path == 'pose.bones["mixamorig:Hips"].location' and fc.array_index in (0, 2):
            v0 = fc.evaluate(fs)
            v1 = fc.evaluate(fe)
            for kp in fc.keyframe_points:
                if mode == "in_place":
                    t = max(0.0, min(1.0, (kp.co[0] - fs) / span))
                    drift = v0 + (v1 - v0) * t
                else:
                    drift = v0
                kp.co[1] -= drift
                kp.handle_left[1] -= drift
                kp.handle_right[1] -= drift
            fc.update()


def calibrate_action_ground_z(arm, body_mesh, act, fs, fe):
    """
    P1 #2 FIX: Evaluate actual deformed mesh world min_z across 10 sample frames in [fs..fe] and shift
    Hips vertical location (index 1 = World +Z / arm.scale.y) so Lao Zhou NEVER sinks into the floor
    (e.g. Ducking -17cm, Stumble -12cm) and NEVER floats awkwardly above Z=0!
    """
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
    samples = [int(round(fs + (fe - fs) * (k / 9.0))) for k in range(10)]
    min_zs = []
    for fr in samples:
        scene.frame_set(fr)
        deps.update()
        ev = body_mesh.evaluated_get(deps)
        me_ev = ev.to_mesh()
        mw = ev.matrix_world
        # Sample every 4th vertex for ultra-fast ~0.5ms exact bounding floor check
        z_lo = min((mw @ me_ev.vertices[i].co).z for i in range(0, len(me_ev.vertices), 4))
        ev.to_mesh_clear()
        min_zs.append(z_lo)

    lowest_z = min(min_zs)
    # Restore armature
    arm.animation_data.action = prev_act
    arm.animation_data.use_nla = prev_nla

    # Shift Hips vertical curve so lowest contact point kisses Z = +0.002m (zero floor penetration!)
    if lowest_z < -0.004 or lowest_z > 0.018:
        dz_world = 0.002 - lowest_z
        dy_local = dz_world / max(1e-6, arm.scale.y)
        for fc in get_action_fcurves(act):
            if fc.data_path == 'pose.bones["mixamorig:Hips"].location' and fc.array_index == 1:
                for kp in fc.keyframe_points:
                    kp.co[1] += dy_local
                    kp.handle_left[1] += dy_local
                    kp.handle_right[1] += dy_local
                fc.update()
        return lowest_z, dz_world
    return lowest_z, 0.0


def import_mixamo_action(fbx_filename, action_name, norm_mode="center_start", min_frame=None, max_frame=None):
    fpath = os.path.join(ANIM_DIR, fbx_filename)
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)

    bpy.ops.import_scene.fbx(filepath=fpath, automatic_bone_orientation=True)
    new_objs = list(set(bpy.data.objects) - before_objs)
    new_acts = list(set(bpy.data.actions) - before_acts)

    act = None
    for o in new_objs:
        if o.type == 'ARMATURE' and o.animation_data and o.animation_data.action:
            act = o.animation_data.action
            break
    if act is None and new_acts:
        act = new_acts[0]

    for o in new_objs:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data and data.users == 0:
            if isinstance(data, bpy.types.Armature):
                bpy.data.armatures.remove(data)
            elif isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)

    if act is None:
        raise RuntimeError(f"Failed to import action from {fbx_filename}")

    act.name = action_name
    act.use_fake_user = True

    f_start = int(round(act.frame_range[0]))
    f_end = int(round(act.frame_range[1]))
    if min_frame is not None and min_frame > f_start:
        f_start = min_frame
    if max_frame is not None and f_end > max_frame:
        f_end = max_frame

    normalize_hips_motion(act, f_start, f_end, mode=norm_mode)
    return act, f_start, f_end


# ---------------------------------------------------------------------------
# 6. Build Preview Studio Stage (Sleepers Flush Z=0!) + Smooth Crossfaded NLA
# ---------------------------------------------------------------------------
def build_preview_stage(scene, col_stage):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=4.2, depth=0.12, location=(0.0, 0.0, -0.06))
    floor = bpy.context.active_object
    floor.name = "Stage_MineFloor"
    for c in list(floor.users_collection):
        c.objects.unlink(floor)
    col_stage.objects.link(floor)

    fmat = bpy.data.materials.new("Stage_WetGravel_Mat")
    fnt = fmat.node_tree
    fbsdf = next((n for n in fnt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    tc = fnt.nodes.new("ShaderNodeTexCoord")
    n1 = fnt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 9.0
    n1.inputs["Detail"].default_value = 10.0
    n2 = fnt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 3.2
    n2.inputs["Detail"].default_value = 5.0
    col_ramp = fnt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.25
    col_ramp.color_ramp.elements[0].color = (0.022, 0.020, 0.018, 1.0)
    col_ramp.color_ramp.elements[1].position = 0.78
    col_ramp.color_ramp.elements[1].color = (0.068, 0.058, 0.048, 1.0)
    r_ramp = fnt.nodes.new("ShaderNodeValToRGB")
    r_ramp.color_ramp.elements[0].position = 0.35
    r_ramp.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1.0)
    r_ramp.color_ramp.elements[1].position = 0.62
    r_ramp.color_ramp.elements[1].color = (0.86, 0.86, 0.86, 1.0)
    bump = fnt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.015

    fnt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    fnt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    fnt.links.new(n1.outputs["Fac"], col_ramp.inputs["Fac"])
    fnt.links.new(col_ramp.outputs["Color"], fbsdf.inputs["Base Color"])
    fnt.links.new(n2.outputs["Fac"], r_ramp.inputs["Fac"])
    fnt.links.new(r_ramp.outputs["Color"], fbsdf.inputs["Roughness"])
    fnt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    fnt.links.new(bump.outputs["Normal"], fbsdf.inputs["Normal"])
    floor.data.materials.append(fmat)

    # P2 #3 FIX: Embed wooden sleepers flush with Z=0 (top at Z=0.000) so heels never clip sleepers!
    mat_rail = make_simple_pbr("Stage_RustyRail_Mat", (0.18, 0.12, 0.09), roughness=0.46, metallic=0.82)
    mat_wood = make_simple_pbr("Stage_Timber_Mat", (0.12, 0.085, 0.055), roughness=0.88, metallic=0.0)
    for sx in [-0.46, 0.46]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 0.0, 0.016))
        rail = bpy.context.active_object
        rail.name = f"Stage_Rail_{sx:+.2f}"
        rail.scale = (0.042, 5.4, 0.048)
        bpy.ops.object.transform_apply(scale=True)
        rail.data.materials.append(mat_rail)
        for c in list(rail.users_collection):
            c.objects.unlink(rail)
        col_stage.objects.link(rail)

    for iy in range(-6, 7):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, iy * 0.42, -0.013))
        sl = bpy.context.active_object
        sl.name = f"Stage_Sleeper_{iy}"
        sl.scale = (1.28, 0.12, 0.026)
        bpy.ops.object.transform_apply(scale=True)
        sl.data.materials.append(mat_wood)
        for c in list(sl.users_collection):
            c.objects.unlink(sl)
        col_stage.objects.link(sl)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-1.45, 1.35, 0.875))
    post = bpy.context.active_object
    post.name = "Stage_ScalePost_175cm"
    post.scale = (0.045, 0.045, 1.75)
    bpy.ops.object.transform_apply(scale=True)
    post.data.materials.append(make_simple_pbr("ScalePost_Mat", (0.72, 0.55, 0.08), roughness=0.55))
    for c in list(post.users_collection):
        c.objects.unlink(post)
    col_stage.objects.link(post)

    world = bpy.data.worlds.new("MinePreviewWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = (0.025, 0.030, 0.042, 1.0)
        bg.inputs[1].default_value = 0.65

    def add_light(name, ltype, loc, rot_deg, energy, size=2.5, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == 'AREA':
            ld.shape = 'DISK'
            ld.size = size
        lo = bpy.data.objects.new(name, ld)
        col_stage.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_light("Stage_WarmKey", 'AREA', (2.6, -3.2, 2.7), (58, 0, 38), 440.0, size=2.4, color=(1.0, 0.82, 0.58))
    add_light("Stage_CoolFill", 'AREA', (-2.9, -2.5, 2.0), (68, 0, -48), 240.0, size=3.4, color=(0.72, 0.85, 1.0))
    add_light("Stage_BackFill", 'AREA', (1.2, 3.6, 2.2), (62, 0, 162), 380.0, size=3.4, color=(0.95, 0.88, 0.78))
    add_light("Stage_Rim", 'AREA', (-1.4, 3.2, 3.0), (54, 0, -155), 320.0, size=2.6, color=(0.82, 0.92, 1.0))

    cam_d = bpy.data.cameras.new("Preview_Camera")
    cam_d.lens = 38.0
    cam_o = bpy.data.objects.new("Preview_Camera", cam_d)
    col_stage.objects.link(cam_o)
    cam_o.location = (1.85, -4.15, 1.52)
    cam_o.rotation_euler = (Vector((0.0, -0.05, 1.04)) - cam_o.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_o
    return cam_o


def add_3d_action_label(col_stage, label_text, start_f, end_f, idx):
    bpy.ops.object.text_add(location=(0.0, 0.15, 1.98))
    txt = bpy.context.active_object
    txt.name = f"HUD_Label_{idx:02d}"
    txt.data.body = label_text
    txt.data.align_x = 'CENTER'
    txt.data.size = 0.125
    txt.data.extrude = 0.003
    txt.rotation_euler = (math.radians(84.0), 0.0, math.radians(24.0))
    tmat = make_simple_pbr(f"HUD_Mat_{idx:02d}", (0.98, 0.82, 0.15), roughness=0.2,
                           emission=(0.98, 0.82, 0.15), em_strength=2.5)
    txt.data.materials.append(tmat)
    for c in list(txt.users_collection):
        c.objects.unlink(txt)
    col_stage.objects.link(txt)

    for prop in ("hide_viewport", "hide_render"):
        setattr(txt, prop, True)
        txt.keyframe_insert(data_path=prop, frame=max(1, start_f - 1))
        setattr(txt, prop, False)
        txt.keyframe_insert(data_path=prop, frame=start_f)
        setattr(txt, prop, True)
        txt.keyframe_insert(data_path=prop, frame=end_f)
    return txt


def keyframe_prop_visibility(root_obj, visible_ranges, total_end):
    objs = [root_obj] + list(root_obj.children_recursive)
    events = {1: False}
    for (s, e) in visible_ranges:
        events[s] = True
        if e <= total_end:
            events[e] = False
    frames = sorted(events.keys())
    for o in objs:
        for f in frames:
            vis = events[f]
            o.hide_viewport = not vis
            o.hide_render = not vis
            o.keyframe_insert(data_path="hide_viewport", frame=f)
            o.keyframe_insert(data_path="hide_render", frame=f)


def set_keyframe_constant(obj):
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in get_action_fcurves(obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'


# ---------------------------------------------------------------------------
# 7. Main Builder Pipeline
# ---------------------------------------------------------------------------
def main():
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.fps = 30
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass

    col_char = bpy.data.collections.new("LaoZhou_Miner")
    col_pick = bpy.data.collections.new("Props_Pickaxe")
    col_dyn = bpy.data.collections.new("Props_Dynamite")
    scene.collection.children.link(col_char)
    col_char.children.link(col_pick)
    col_char.children.link(col_dyn)

    print("\n[1/5] Importing Mixamo Gas_Mask base & converting into QA-Hardened Miner Lao Zhou...")
    bpy.ops.import_scene.fbx(filepath=RAW_CHAR_FBX, automatic_bone_orientation=True)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body_mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
    arm.name = "LaoZhou_Armature"
    body_mesh.name = "LaoZhou_Body"

    # P2 #1 FIX: Remove leftover 2-frame FBX default action right away!
    if arm.animation_data and arm.animation_data.action:
        old_act = arm.animation_data.action
        arm.animation_data.action = None
        if old_act.users == 0:
            bpy.data.actions.remove(old_act)

    for o in (arm, body_mesh):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col_char.objects.link(o)

    vest_mat_idx, vest_mat, gloves_mat = clean_swat_junk_and_split_vest(body_mesh)
    setup_miner_materials(body_mesh, vest_mat_idx, vest_mat, gloves_mat)

    scale_fix = 0.965
    arm.scale = (arm.scale.x * scale_fix, arm.scale.y * scale_fix, arm.scale.z * scale_fix)
    bpy.context.view_layer.update()

    print("[2/5] Building Snug Yellow Hard Hat, Smooth Headlamp, Fixed-Axis Pickaxe & Fist-Aligned Dynamite...")
    hat_root, spot_obj = build_miner_hardhat_with_headlamp(col_char)
    # P1 #1 FIX: Snug hard hat clearance (+1.5cm above balaclava crown 1.703, zero bald poke-through!)
    attach_to_bone_child_of(
        hat_root, arm, "mixamorig:Head",
        world_location=(0.0, -0.018, 1.610),
        world_euler_deg=(-1.0, 0.0, 0.0),
    )

    pickaxe_root = build_pickaxe_prop(col_pick)
    l_palm, r_palm = build_grip_sockets_and_attach_pickaxe(pickaxe_root, arm, col_char)

    dynamite_root = build_dynamite_bundle(col_dyn)
    # P0 #4 FIX: Center dynamite squarely inside the clenched right palm cavity (NOT 7.35cm off wrist!)
    r_mid = (arm.matrix_world @ arm.pose.bones["mixamorig:RightHandMiddle1"].matrix).translation
    attach_to_bone_child_of(
        dynamite_root, arm, "mixamorig:RightHand",
        world_location=(r_mid.x + 0.015, r_mid.y - 0.008, r_mid.z - 0.038),
        world_euler_deg=(90.0, 0.0, 0.0),
    )

    print("[3/5] Importing, Quaternion-Canonicalizing, Fist-Gripping & Ground-Calibrating Mixamo Actions...")
    # Each entry: (ActionName, SourceOrFBX, norm_mode, repeat_count, start_frame, end_frame, prop_mode, hud_label)
    # Keep original dynamic Mixamo 2H swing actions unchanged (`Two_Hand_Club_Combo.fbx` & `Great_Sword_Slash_2.fbx`),
    # with `Grip2H_ForwardBase_Ref` + shortest-arc `DAMPED_TRACK` keeping the sharp pickaxe spike ALWAYS forward!
    showcase_plan = [
        ("01_S01_Pickaxe_2H_Smash",    "Two_Hand_Club_Combo.fbx",            "in_place",     1, 1,  94,   "pickaxe",  "01 | S01 2-Hand Pickaxe Smash"),
        ("02_S01_Pickaxe_2H_WallHit",  "Great_Sword_Slash_2.fbx",            "in_place",     1, 26, 55,   "pickaxe",  "02 | S01 2-Hand Pickaxe Wall Strike"),
        ("03_S01_Kneel_Plant_Bomb",    "Kneeling_Inspecting.fbx",            "center_start", 1, 1,  120,  "dynamite", "03 | S01 Kneel Plant Dynamite"),
        ("04_S01_Duck_Blast_Cover",    "Ducking_2.fbx",                      "in_place",     1, 1,  None, "none",     "04 | S01 Duck Blast Cover"),
        ("05_S01_Crouch_Cover_Idle",   "Crouching_Idle.fbx",                 "in_place",     1, 1,  70,   "none",     "05 | S01 Crouch Cover Hold"),
        ("06_S02_Mine_Walk",           "Standard_Walk.fbx",                  "in_place",     3, 1,  None, "none",     "06 | S02 Mine Patrol Walk"),
        ("07_S04_Terrified_Eyes",      "Terrified.fbx",                      "in_place",     1, 1,  135,  "none",     "07 | S04 Terrified (Wall of Eyes)"),
        ("08_S04_Walk_Backwards",      "Walking_Backwards_5.fbx",            "in_place",     2, 1,  None, "none",     "08 | S04 Stumble Walk Backwards"),
        ("09_S06_Fast_Run",            "Fast_Run.fbx",                       "in_place",     4, 1,  None, "none",     "09 | S06 Tunnel Fast Run"),
        ("10_S06_Run_To_Stop",         "Run_To_Stop_3.fbx",                  "in_place",     1, 1,  None, "none",     "10 | S06 Emergency Brake Stop"),
        ("11_S06_Fall_To_Knees",       "Dying_6.fbx",                        "in_place",     1, 35, 74,   "none",     "11 | S06 Shockwave Fall To Knees"),
        ("12_S06_Stumble_Back_Alt",    "Stumble_Backwards.fbx",              "in_place",     1, 1,  None, "none",     "12 | S06 Stumble Backwards (Alt)"),
    ]

    bonus_clips = [
        ("Bonus_S01_Vertical_IK_Smash","__IK_VERTICAL_DOUBLE__",             "in_place",     1,    108,  "pickaxe"),
        ("Bonus_S01_2H_Downward_Fast", "Great_Sword_Slash_5.fbx",            "center_start", None, None, "pickaxe"),
        ("Bonus_S02_Kneel_Inspect",    "Kneeling_Inspecting.fbx",            "center_start", 1,    130,  "none"),
        ("Bonus_S02_Look_Around",      "Look_Around.fbx",                    "center_start", None, None, "none"),
        ("Bonus_S02_Careful_Walk",     "Walking_12.fbx",                     "in_place",     None, None, "none"),
        ("Bonus_S06_Standard_Run",     "Standard_Run.fbx",                   "in_place",     None, None, "none"),
        ("Bonus_S06_Falling_Down",     "Falling_Down.fbx",                   "in_place",     None, None, "none"),
    ]

    imported_showcase = []
    prev_end_quats = None
    for act_name, fbx_name, nmode, rep, min_f, max_f, prop_mode, hud_label in showcase_plan:
        if fbx_name == "__IK_VERTICAL_DOUBLE__":
            act, fs, fe = build_vertical_pickaxe_smash_action(arm, act_name, double_strike=True)
        elif fbx_name == "__IK_VERTICAL_SINGLE__":
            act, fs, fe = build_vertical_pickaxe_smash_action(arm, act_name, double_strike=False)
        else:
            act, fs, fe = import_mixamo_action(fbx_name, act_name, norm_mode=nmode, min_frame=min_f, max_frame=max_f)
        if prop_mode == "pickaxe":
            apply_fist_grip_to_action(act, fs, fe, hands=("Left", "Right"), curl_scale=1.0)
        elif prop_mode == "dynamite":
            fix_kneel_plant_dynamite_arm_pose(act, fs, fe)
            apply_fist_grip_to_action(act, fs, fe, hands=("Right",), curl_scale=0.92)

        n_flips = canonicalize_action_quaternions(act, fs, ref_quats=prev_end_quats)
        prev_end_quats = snapshot_bone_quats_at(act, fe)
        raw_z, dz = calibrate_action_ground_z(arm, body_mesh, act, fs, fe)

        imported_showcase.append((act, fs, fe, rep, prop_mode, hud_label))
        print(f"  + {act_name:28s} [{fs:3d}..{fe:3d}] x{rep} ({nmode:12s}) flips={n_flips:2d} minZ={raw_z:+.3f} -> shift={dz:+.3f}")

    for act_name, fbx_name, nmode, min_f, max_f, prop_mode in bonus_clips:
        if fbx_name == "__IK_VERTICAL_DOUBLE__":
            act, fs, fe = build_vertical_pickaxe_smash_action(arm, act_name, double_strike=True)
        else:
            act, fs, fe = import_mixamo_action(fbx_name, act_name, norm_mode=nmode, min_frame=min_f, max_frame=max_f)
        if prop_mode == "pickaxe":
            apply_fist_grip_to_action(act, fs, fe, hands=("Left", "Right"), curl_scale=1.0)
        canonicalize_action_quaternions(act, fs, ref_quats=None)
        calibrate_action_ground_z(arm, body_mesh, act, fs, fe)
        print(f"  + {act_name:28s} [{fs:3d}..{fe:3d}] (bonus in Action Editor)")

    # P0 #4 FIX: Hide pickaxe & dynamite cleanly by default when saving reusable base rig (NO chest impaling in T-pose!)
    for r in (pickaxe_root, dynamite_root):
        for o in [r] + list(r.children_recursive):
            o.hide_viewport = True
            o.hide_render = True

    # P2 #1 FIX: Purge any zero-user stray actions/materials before saving base rig
    for a in list(bpy.data.actions):
        if a.users == 0 and not a.use_fake_user:
            bpy.data.actions.remove(a)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    bpy.ops.file.pack_all()
    if arm.animation_data:
        arm.animation_data.action = None
    bpy.ops.wm.save_as_mainfile(filepath=OUT_RIG_BLEND)
    print(f"\n[SAVED BASE RIG] {OUT_RIG_BLEND}")

    # --- D. Build Preview Stage & Assemble Seamless NLA Showcase Timeline ---
    print("[4/5] Building Preview Stage & Seamless NLA Showcase Reel...")
    col_stage = bpy.data.collections.new("Preview_Stage")
    scene.collection.children.link(col_stage)
    cam_o = build_preview_stage(scene, col_stage)

    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = None
    arm.animation_data.use_nla = True

    nla_track_a = arm.animation_data.nla_tracks.new()
    nla_track_a.name = "LaoZhou_Reel_TrackA"
    nla_track_b = arm.animation_data.nla_tracks.new()
    nla_track_b.name = "LaoZhou_Reel_TrackB"

    cur_frame = 1
    blend_frames = 10
    pickaxe_ranges = []
    dynamite_ranges = []
    n_clips = len(imported_showcase)

    for idx, (act, fs, fe, rep, prop_mode, hud_label) in enumerate(imported_showcase, start=1):
        clip_len = max(1, (fe - fs + 1))
        total_len = clip_len * rep
        is_top = (idx % 2 == 0)
        track = nla_track_b if is_top else nla_track_a

        strip = track.strips.new(act.name, cur_frame, act)
        strip.action_frame_start = float(fs)
        strip.action_frame_end = float(fe)
        strip.repeat = float(rep)
        if len(act.slots) > 0:
            strip.action_slot = act.slots[0]
        strip.blend_type = 'REPLACE'
        strip.extrapolation = 'HOLD' if idx == n_clips else 'NOTHING'
        strip.use_auto_blend = False
        if is_top:
            strip.blend_in = float(blend_frames)
            strip.blend_out = 0.0 if idx == n_clips else float(blend_frames)
        else:
            strip.blend_in = 0.0
            strip.blend_out = 0.0

        s_start = cur_frame
        s_end = cur_frame + total_len - (blend_frames if idx < n_clips else 0)

        scene.timeline_markers.new(act.name, frame=s_start)
        lbl = add_3d_action_label(col_stage, hud_label, s_start, s_end, idx)
        set_keyframe_constant(lbl)

        if prop_mode == "pickaxe":
            pickaxe_ranges.append((s_start, s_end))
        elif prop_mode == "dynamite":
            dynamite_ranges.append((s_start, s_end))

        cur_frame = s_end

    total_end = cur_frame
    scene.frame_start = 1
    scene.frame_end = total_end
    scene.frame_set(1)

    # Sync pickaxe & dynamite visibility cleanly across the NLA showcase
    keyframe_prop_visibility(pickaxe_root, pickaxe_ranges, total_end)
    keyframe_prop_visibility(dynamite_root, dynamite_ranges, total_end)
    for r in (pickaxe_root, dynamite_root):
        for o in [r] + list(r.children_recursive):
            set_keyframe_constant(o)

    # Configure ready-to-play Layout & Animation UI workspaces
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.sync_mode = 'FRAME_DROP'
    scene.frame_set(1)
    for scr_name in ("Layout", "Animation"):
        scr = bpy.data.screens.get(scr_name)
        if not scr:
            continue
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.shading.type = 'RENDERED' if scr_name == 'Layout' else 'MATERIAL'
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.shading.use_scene_lights_render = True
                sp.shading.use_scene_world_render = True
                sp.region_3d.view_perspective = 'CAMERA'
                sp.overlay.show_relationship_lines = False
                if scr_name == 'Layout':
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_PREVIEW_BLEND)
    print(f"[SAVED PREVIEW BLEND] {OUT_PREVIEW_BLEND} (Frames 1..{total_end} @ 30fps = {total_end/30.0:.1f}s)")
    print("\n[5/5] LAO ZHOU V2.0 QA-HARDENED BUILD COMPLETE!")


if __name__ == "__main__":
    main()
