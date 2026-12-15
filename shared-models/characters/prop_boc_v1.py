"""
Brain of Cthulhu (克苏鲁之脑) & Creeper (飞眼怪 / 小眼睛) — Feature-Film Biological Horror Rig (V2.0)
Episode: Terraria Reality Anomaly Archive #03 (Brain of Cthulhu)
Blender: 5.0+ (EEVEE & Cycles compatible, locale-safe shader builders)

Strictly aligned to official Terraria 1.4.x sprites in `episodes/terraria-archive-03-boc/official_sprites/`:
  - `BoC_Phase1_frame0_zoom.png` (Brain of Cthulhu Phase 1)
  - `BoC_Phase2_frame0_zoom.png` (Brain of Cthulhu Phase 2)
  - `Creeper_zoom.png` (Creeper minion)
  - `Crimson_Heart_zoom.png` (Crimson Heart core)

V2.0 Major Anatomical & VFX Audit Upgrades:
  1. True Young's Turing Activator-Inhibitor Zero-Crossing Brain Morphogenesis (`40,962` verts/hemisphere):
     - Tightly packed, space-filling, plump half-cylinder meandering cerebral gyri separated by deep
       tangentially pinched branching sulci (ZERO Swiss-cheese holes, ZERO flat plateaus, ZERO seams!)
     - Wide bilateral kidney-brain silhouette (`1.48:1` W:H ratio, flush midline interhemispheric fissure)
     - Denser raw arterial-crimson lower temporal/cerebellar fold band + striated rear Cerebellum + compact Pons
  2. Exact Official Terraria Golden-Amber / Honey-Orange Fibrous Iris on BOTH Creepers & Phase 2 Heart-Eye:
     - Properly radius-normalized Object-space radial stromal fibers (zero pole starburst, zero missing iris!)
     - Brick-red inner pupil collar -> luminous honey-gold stroma -> warm burnt-amber outer ring -> dark limbal edge
     - Deep recessed pitch-black light-trapping pupil cavity + separate transparent refractive Cornea Dome
  3. Cinema Gritty Dark-Horror Biological Shaders (matching `ref_01_eow_anatomy_sheet.jpg`):
     - Damp bruised dusty-rose-flesh cortex crests & dark clotted-blood sulci (ZERO chalky white / bubblegum pink!)
     - Deep arterial-crimson wet myocardium Heart, dark crimson writhing tendrils & ragged high-res Creeper optic sheath
     - Keyframeable `BoC_Fade_Alpha` teleportation/illusion control & sinister amber `Eye_Glow` nodes!
  4. Upgraded Phase 2 Split Cavity:
     - Sculpted dark wet bloody cavernous back-wall cradle bridging behind the Heart (zero background bleed-through!)
     - 10 chunky curved fluted weathered-ivory cranial bone rib-prongs gripping inward from bloody flesh cuffs
     - Asymmetrical bulging Crimson Heart with surface-hugging coronary arteries, Aortic Arch & blue-purple Vena Cava
"""

import math
import os
import random
import struct
import sys
import zlib
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_CANDIDATE_EP = os.path.dirname(_THIS_DIR)
if os.path.basename(_CANDIDATE_EP) == "terraria-archive-03-boc":
    EP_DIR = _CANDIDATE_EP
else:
    EP_DIR = os.path.join(os.path.dirname(os.path.dirname(_THIS_DIR)), "episodes", "terraria-archive-03-boc")
    if not os.path.isdir(EP_DIR):
        EP_DIR = _THIS_DIR

BOC_TEX_DIR = os.path.join(EP_DIR, "assets", "textures", "boc_custom")
MODELS_DIR = os.path.join(EP_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)
OUT_SHOWCASE_BLEND = os.path.join(MODELS_DIR, "boc_showcase.blend")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")
os.makedirs(BOC_TEX_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)


# ==============================================================================
# 0. UTILITIES, VECTORIZED NOISE & LOCALE-SAFE BLENDER 5.0 SHADER HELPERS
# ==============================================================================

def hex_rgba(h, a=1.0):
    s = h.lstrip('#')
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    denom = e1 - e0
    if abs(denom) < 1e-6:
        denom = 1e-6
    t = max(0.0, min(1.0, (x - e0) / denom))
    return t * t * (3.0 - 2.0 * t)


def np_smoothstep(e0, e1, x):
    denom = e1 - e0
    if isinstance(denom, np.ndarray):
        denom = np.where(np.abs(denom) < 1e-6, 1e-6, denom)
    elif abs(denom) < 1e-6:
        denom = 1e-6
    t = np.clip((x - e0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash3(ix, iy, iz):
    n = ix * 374761393 + iy * 668265263 + iz * 2147483647
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return ((n & 0x7FFFFFFF) / 0x7FFFFFFF) * 2.0 - 1.0


def _vnoise3(x, y, z):
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)
    x00 = lerp(_hash3(ix, iy, iz), _hash3(ix + 1, iy, iz), ux)
    x10 = lerp(_hash3(ix, iy + 1, iz), _hash3(ix + 1, iy + 1, iz), ux)
    x01 = lerp(_hash3(ix, iy, iz + 1), _hash3(ix + 1, iy, iz + 1), ux)
    x11 = lerp(_hash3(ix, iy + 1, iz + 1), _hash3(ix + 1, iy + 1, iz + 1), ux)
    return lerp(lerp(x00, x10, uy), lerp(x01, x11, uy), uz)


def fbm3(x, y, z, octaves=3):
    v, amp, freq = 0.0, 0.55, 1.0
    for _ in range(octaves):
        v += amp * _vnoise3(x * freq, y * freq, z * freq)
        freq *= 2.07
        amp *= 0.48
    return v


def np_fbm3(pts, scale=1.0, octaves=3, seed_off=(0.0, 0.0, 0.0)):
    p = pts * scale + np.array(seed_off, dtype=np.float32)
    out = np.zeros(len(pts), dtype=np.float32)
    amp = 0.55
    freq = 1.0

    def h3(ix, iy, iz):
        n = (ix.astype(np.int64) * 374761393
             + iy.astype(np.int64) * 668265263
             + iz.astype(np.int64) * 2147483647)
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        n = (n ^ (n >> 16)) & 0x7FFFFFFF
        return (n.astype(np.float32) / 2147483647.0) * 2.0 - 1.0

    for _ in range(octaves):
        q = p * freq
        ix = np.floor(q[:, 0]).astype(np.int64)
        iy = np.floor(q[:, 1]).astype(np.int64)
        iz = np.floor(q[:, 2]).astype(np.int64)
        fx = q[:, 0] - ix
        fy = q[:, 1] - iy
        fz = q[:, 2] - iz
        ux = fx * fx * (3.0 - 2.0 * fx)
        uy = fy * fy * (3.0 - 2.0 * fy)
        uz = fz * fz * (3.0 - 2.0 * fz)
        c000 = h3(ix, iy, iz);         c100 = h3(ix + 1, iy, iz)
        c010 = h3(ix, iy + 1, iz);     c110 = h3(ix + 1, iy + 1, iz)
        c001 = h3(ix, iy, iz + 1);     c101 = h3(ix + 1, iy, iz + 1)
        c011 = h3(ix, iy + 1, iz + 1); c111 = h3(ix + 1, iy + 1, iz + 1)
        x00 = c000 + (c100 - c000) * ux
        x10 = c010 + (c110 - c010) * ux
        x01 = c001 + (c101 - c001) * ux
        x11 = c011 + (c111 - c011) * ux
        y0 = x00 + (x10 - x00) * uy
        y1 = x01 + (x11 - x01) * uy
        out += amp * (y0 + (y1 - y0) * uz)
        freq *= 2.07
        amp *= 0.48
    return out


def get_bsdf(nt):
    return next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def mix_rgba(nt, fac, a, b, blend_type='MIX'):
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    m.blend_type = blend_type
    if isinstance(fac, (int, float)):
        m.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, m.inputs[0])
    if isinstance(a, tuple):
        m.inputs[6].default_value = a
    else:
        nt.links.new(a, m.inputs[6])
    if isinstance(b, tuple):
        m.inputs[7].default_value = b
    else:
        nt.links.new(b, m.inputs[7])
    return m.outputs[2]


def mix_float(nt, fac, a, b):
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'FLOAT'
    if isinstance(fac, (int, float)):
        m.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, m.inputs[0])
    if isinstance(a, (int, float)):
        m.inputs[2].default_value = float(a)
    else:
        nt.links.new(a, m.inputs[2])
    if isinstance(b, (int, float)):
        m.inputs[3].default_value = float(b)
    else:
        nt.links.new(b, m.inputs[3])
    return m.outputs[0]


def wire_fade_alpha(nt, bsdf, node_name="BoC_Fade_Alpha", init_alpha=1.0, mat=None, use_backface_cull=False):
    """
    V3.1 Pro EEVEE-Safe Per-Object + Global Fade Alpha:
      - Keeps `surface_render_method = 'DITHERED'` so OPAQUE real bosses (alpha=1.0) have
        100% exact hardware Z-buffer depth sorting (ZERO rear-organ draw-through, ZERO sorting glitches!).
      - Computes `effective_alpha = BoC_Fade_Alpha * ObjectInfo.Alpha` and returns its socket so
        emissive shaders (Heart Eye, Heart Pulse) also attenuate cleanly on Ghosts!
    """
    if mat is not None:
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'DITHERED'
        if hasattr(mat, "use_transparent_shadow"):
            mat.use_transparent_shadow = True
        if use_backface_cull and hasattr(mat, "use_backface_culling"):
            mat.use_backface_culling = True

    val = nt.nodes.new("ShaderNodeValue")
    val.name = node_name
    val.label = node_name
    val.outputs[0].default_value = init_alpha

    oinfo = nt.nodes.new("ShaderNodeObjectInfo")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.name = f"{node_name}_Effective"
    mul.operation = 'MULTIPLY'
    mul.use_clamp = True
    nt.links.new(val.outputs[0], mul.inputs[0])
    nt.links.new(oinfo.outputs["Alpha"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Alpha"])
    return val, mul.outputs["Value"]


def set_boc_instance_alpha(root_obj, alpha, ghost_blended=False):
    """
    Set per-instance opacity on a Boss or Creeper hierarchy (1 real + 3 independent ghosts in SAME scene!).
    When `ghost_blended=True` and `alpha < 0.99`, creates lightweight Ghost material clones with
    Fresnel-softened BLENDED transparency and attenuated emission for zero-dither cinematic phantoms.
    """
    a = max(0.0, min(1.0, float(alpha)))
    mat_cache = {}
    stack = [root_obj]
    while stack:
        o = stack.pop()
        if o.type == 'MESH':
            o.color = (1.0, 1.0, 1.0, a)
            if ghost_blended and a < 0.99:
                for slot in o.material_slots:
                    m = slot.material
                    if m is None:
                        continue
                    if m not in mat_cache:
                        gm = m.copy()
                        gm.name = f"{m.name}_Ghost"
                        if hasattr(gm, "surface_render_method"):
                            gm.surface_render_method = 'BLENDED'
                        if hasattr(gm, "use_backface_culling"):
                            gm.use_backface_culling = True
                        mat_cache[m] = gm
                    slot.material = mat_cache[m]
        stack.extend(o.children)


def _write_png_rgba(path, rgba_u8):
    H, W, _ = rgba_u8.shape
    raw = b''.join(b'\x00' + rgba_u8[y].tobytes() for y in range(H))

    def chunk(ct, dat):
        return struct.pack('>I', len(dat)) + ct + dat + struct.pack('>I', zlib.crc32(ct + dat) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 6, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, level=6))
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)


# ==============================================================================
# 1. DIRECTED BRANCHING VASCULAR SCLERA MAP FOR CREEPERS & HEART-EYE
# ==============================================================================

def _generate_creeper_vascular_map(filename="boc_creeper_sclera_v3_2k.png", seed=20260303):
    out_path = os.path.join(BOC_TEX_DIR, filename)
    if not os.path.exists(out_path):
        W, H = 2048, 1024
        vein = np.zeros((H, W), dtype=np.float32)
        bruise = np.zeros((H, W), dtype=np.float32)

        u_grid = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
        v_grid = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

        # Match organic multi-harmonic torn rear optic sheath boundary (NO symmetric 8-lobe cookie-cutter!)
        phi_g = u_grid * math.tau
        org_edge = (0.14 * np.cos(phi_g * 3.0 + 0.4)
                    + 0.11 * np.sin(phi_g * 5.0 - 0.9)
                    + 0.08 * np.cos(phi_g * 7.0 + 1.7)
                    + 0.05 * np.sin(phi_g * 11.0 - 0.3))
        v_collar = (1.06 + org_edge) / math.pi
        bruise = np.clip((v_collar + 0.045 - v_grid) / 0.10, 0.0, 1.0) ** 1.25 * 0.92

        # Subtle bruised red lower sclera rim matching `Creeper.png`
        bot_ang = np.cos(2.0 * math.pi * (u_grid - 0.75))
        bot_mask = np.clip((bot_ang - 0.30) / 0.70, 0.0, 1.0) * np.clip((0.72 - v_grid) / 0.28, 0.0, 1.0)
        bruise = np.maximum(bruise, bot_mask * 0.48)

        rng = random.Random(seed)

        def stamp(buf, cx, cy, rad, val):
            r_int = int(math.ceil(rad * 2.1 + 1.2))
            y0 = max(0, int(cy) - r_int)
            y1 = min(H - 1, int(cy) + r_int)
            if y0 > y1:
                return
            ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
            xs_rel = np.arange(-r_int, r_int + 1, dtype=np.int32)
            xs_idx = (int(round(cx)) + xs_rel) % W
            dx = xs_rel.astype(np.float32)[None, :] - (cx - round(cx))
            dy = ys - cy
            sig2 = max(0.8, (rad * 0.70) ** 2)
            w = np.exp(-0.5 * (dx * dx + dy * dy) / sig2) * val
            buf[y0:y1 + 1, xs_idx] = np.maximum(buf[y0:y1 + 1, xs_idx], w)

        def grow_branch(u0, v0, ang0, arc_len, w_px, inten, depth, v_max):
            steps = max(18, int(arc_len * H * 0.72))
            ds = arc_len / max(1, steps)
            u, v, ang = u0, v0, ang0
            kink_iv = max(5, steps // rng.randint(4, 7))
            kink_bias = rng.uniform(-0.22, 0.22)
            n_br = 3 if depth == 0 else (2 if depth == 1 else (1 if depth == 2 else 0))
            br_ts = sorted([lerp(0.16, 0.86, (k + rng.uniform(0.18, 0.82)) / max(1, n_br)) for k in range(n_br)])
            bi = 0
            side = 1.0 if rng.random() > 0.5 else -1.0

            for s in range(steps):
                t = s / max(1, steps - 1)
                if s > 0 and s % kink_iv == 0:
                    kink_bias = rng.uniform(-0.36, 0.36)
                ang += kink_bias * 0.20 + rng.uniform(-0.08, 0.08)
                if depth == 0:
                    ang = max(-0.85, min(0.85, ang * 0.94))
                else:
                    ang = max(-1.45, min(1.45, ang))
                sin_lat = max(0.38, math.sin(max(0.08, min(0.92, v)) * math.pi))
                v_next = v + math.cos(ang) * ds
                u_next = (u + (math.sin(ang) * ds * 0.52) / sin_lat) % 1.0
                if v_next >= v_max or v_next <= 0.08:
                    break
                cw = max(1.2, w_px * ((1.0 - 0.62 * t) ** 1.08))
                ci = inten * (1.0 - 0.22 * (t ** 1.3))
                stamp(vein, u_next * W, v_next * H, cw, ci)
                if depth <= 1 and t < 0.82:
                    stamp(bruise, u_next * W, v_next * H, cw * 2.3, 0.30 * (1.0 - 0.5 * t) * inten)
                if bi < len(br_ts) and t >= br_ts[bi] and depth < 3:
                    bi += 1
                    side = -side
                    fork = rng.uniform(0.58, 1.18)
                    grow_branch(u_next, v_next, ang + side * fork,
                                arc_len * rng.uniform(0.36, 0.58), cw * 0.62, ci * 0.92, depth + 1, v_max)
                u, v = u_next, v_next

        v_max_lim = 0.785
        n_trunks = 11
        for i in range(n_trunks):
            u_root = ((i + rng.uniform(0.22, 0.78)) / float(n_trunks)) % 1.0
            tw = rng.uniform(13.0, 21.0)
            tl = rng.uniform(0.36, 0.47)
            for rs in range(6):
                ru = rs / 5.0
                stamp(vein, u_root * W, lerp(0.33, 0.405, ru) * H, tw * lerp(1.45, 1.0, ru), 1.0)
            grow_branch(u_root, 0.40, rng.uniform(-0.22, 0.22), tl, tw, 1.0, 0, v_max_lim)

        iris_keepout = np.clip((0.792 - v_grid) / 0.030, 0.0, 1.0)
        vein *= iris_keepout
        bruise *= iris_keepout
        bump = np.clip(vein * 0.92 + bruise * 0.08, 0.0, 1.0)

        rgba = np.zeros((H, W, 4), dtype=np.uint8)
        rgba[..., 0] = np.clip(vein[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 1] = np.clip(bruise[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 2] = np.clip(bump[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 3] = 255
        _write_png_rgba(out_path, rgba)
        print(f"  [BOC TEX] Generated V3 2K Creeper vascular sclera map -> {out_path}")

    img = bpy.data.images.load(out_path, check_existing=True)
    try:
        img.colorspace_settings.name = 'Non-Color'
    except Exception:
        pass
    return img


# ==============================================================================
# 2. V3.0 CINEMA DARK-HORROR ANATOMICAL PBR MATERIALS
# ==============================================================================

def make_boc_pupil_abyss_mat(name="BoC_PupilAbyss_Mat"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
    wire_fade_alpha(nt, bsdf, mat=mat, use_backface_cull=True)
    return mat


def make_boc_cornea_glass_mat(name="BoC_CorneaGlass_Mat"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'BLENDED'
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lp = nt.nodes.new("ShaderNodeLightPath")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = hex_rgba("#fff6e8")
    glossy.inputs["Roughness"].default_value = 0.026

    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.inputs["IOR"].default_value = 1.376

    # Low front-normal reflection (0.012) eliminates dead-white "cataract dot" on pupil!
    f_map = nt.nodes.new("ShaderNodeMapRange")
    f_map.clamp = True
    f_map.inputs["From Min"].default_value = 0.0
    f_map.inputs["From Max"].default_value = 1.0
    f_map.inputs["To Min"].default_value = 0.012
    f_map.inputs["To Max"].default_value = 0.48
    nt.links.new(fres.outputs["Fac"], f_map.inputs["Value"])

    # Multiply cornea reflection by BoC_Fade_Alpha * ObjectInfo.Alpha so illusion corneas fade cleanly!
    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.name = "BoC_Fade_Alpha"
    val_a.label = "BoC_Fade_Alpha"
    val_a.outputs[0].default_value = 1.0
    oinfo = nt.nodes.new("ShaderNodeObjectInfo")
    mul_a = nt.nodes.new("ShaderNodeMath"); mul_a.operation = 'MULTIPLY'; mul_a.use_clamp = True
    nt.links.new(val_a.outputs[0], mul_a.inputs[0])
    nt.links.new(oinfo.outputs["Alpha"], mul_a.inputs[1])

    mul_f = nt.nodes.new("ShaderNodeMath"); mul_f.operation = 'MULTIPLY'; mul_f.use_clamp = True
    nt.links.new(f_map.outputs["Result"], mul_f.inputs[0])
    nt.links.new(mul_a.outputs["Value"], mul_f.inputs[1])

    mix_c = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul_f.outputs["Value"], mix_c.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_c.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], mix_c.inputs[2])

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(mix_c.outputs["Shader"], mix_sh.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_boc_golden_eye_mat(name="BoC_GoldenEye_Mat", radius=0.21, iris_theta=math.radians(34.0),
                            glow_name="Creeper_Eye_Glow", glow_init=0.35, sss_scale=0.028):
    """
    V2.0 Radius-Normalized Official Terraria Creeper & Phase 2 Heart-Eye Shader!
    Normalizes Object coordinates by `radius` FIRST so it works identically at ANY eyeball radius!
      - Brick-red / dark-crimson inner pupil collar (#8F2E24)
      - Luminous honey-gold inner stroma (#FFE378)
      - Warm burnt-amber orange outer iris ring (#EF8832)
      - Deep dark-umber limbal edge (#2A0B06)
      - Damp bone-off-white bloodshot sclera (#96928A -> #CBC7BF) with crisp 1K branching crimson arteries!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Normalize Object space by `1.0 / radius` so unit sphere coordinates are ALWAYS in [-1..+1]!
    vec_norm = nt.nodes.new("ShaderNodeVectorMath")
    vec_norm.operation = 'SCALE'
    vec_norm.inputs["Scale"].default_value = 1.0 / max(1e-5, radius)
    nt.links.new(tc.outputs["Object"], vec_norm.inputs[0])

    sep_u = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vec_norm.outputs["Vector"], sep_u.inputs["Vector"])

    # Radial distance `r_xz` in normalized unit-sphere coordinates [0..1]
    x2 = nt.nodes.new("ShaderNodeMath"); x2.operation = 'MULTIPLY'
    z2 = nt.nodes.new("ShaderNodeMath"); z2.operation = 'MULTIPLY'
    nt.links.new(sep_u.outputs["X"], x2.inputs[0]); nt.links.new(sep_u.outputs["X"], x2.inputs[1])
    nt.links.new(sep_u.outputs["Z"], z2.inputs[0]); nt.links.new(sep_u.outputs["Z"], z2.inputs[1])
    rsq = nt.nodes.new("ShaderNodeMath"); rsq.operation = 'ADD'
    nt.links.new(x2.outputs["Value"], rsq.inputs[0]); nt.links.new(z2.outputs["Value"], rsq.inputs[1])
    rxz = nt.nodes.new("ShaderNodeMath"); rxz.operation = 'SQRT'
    nt.links.new(rsq.outputs["Value"], rxz.inputs[0])

    iris_r_norm = math.sin(iris_theta)
    pupil_r_norm = math.sin(iris_theta * 0.34)

    # Front hemisphere mask (unit y < -0.30) & radial iris disk mask (r_xz < iris_r_norm)
    is_front = nt.nodes.new("ShaderNodeMapRange"); is_front.clamp = True
    is_front.inputs["From Min"].default_value = -0.25; is_front.inputs["From Max"].default_value = -0.55
    nt.links.new(sep_u.outputs["Y"], is_front.inputs["Value"])

    iris_disk = nt.nodes.new("ShaderNodeMapRange"); iris_disk.clamp = True
    iris_disk.inputs["From Min"].default_value = iris_r_norm + 0.025
    iris_disk.inputs["From Max"].default_value = iris_r_norm - 0.015
    nt.links.new(rxz.outputs["Value"], iris_disk.inputs["Value"])

    is_iris = nt.nodes.new("ShaderNodeMath"); is_iris.operation = 'MULTIPLY'
    nt.links.new(is_front.outputs["Result"], is_iris.inputs[0])
    nt.links.new(iris_disk.outputs["Result"], is_iris.inputs[1])

    # Normalized radial iris coordinate [0 at pupil edge -> 1 at limbal edge]
    iris_r = nt.nodes.new("ShaderNodeMapRange"); iris_r.clamp = True
    iris_r.inputs["From Min"].default_value = pupil_r_norm * 0.92
    iris_r.inputs["From Max"].default_value = iris_r_norm
    nt.links.new(rxz.outputs["Value"], iris_r.inputs["Value"])

    # Zero-singularity Cartesian radial stromal fiber coordinate in unit-sphere space!
    r_safe = nt.nodes.new("ShaderNodeMath"); r_safe.operation = 'ADD'; r_safe.inputs[1].default_value = 0.055
    nt.links.new(rxz.outputs["Value"], r_safe.inputs[0])
    nx = nt.nodes.new("ShaderNodeMath"); nx.operation = 'DIVIDE'
    nz = nt.nodes.new("ShaderNodeMath"); nz.operation = 'DIVIDE'
    nt.links.new(sep_u.outputs["X"], nx.inputs[0]); nt.links.new(r_safe.outputs["Value"], nx.inputs[1])
    nt.links.new(sep_u.outputs["Z"], nz.inputs[0]); nt.links.new(r_safe.outputs["Value"], nz.inputs[1])
    r_slow = nt.nodes.new("ShaderNodeMath"); r_slow.operation = 'MULTIPLY'; r_slow.inputs[1].default_value = 0.55
    nt.links.new(rxz.outputs["Value"], r_slow.inputs[0])

    comb_f = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(nx.outputs["Value"], comb_f.inputs["X"])
    nt.links.new(nz.outputs["Value"], comb_f.inputs["Y"])
    nt.links.new(r_slow.outputs["Value"], comb_f.inputs["Z"])

    n_fib = nt.nodes.new("ShaderNodeTexNoise")
    n_fib.inputs["Scale"].default_value = 18.0
    n_fib.inputs["Detail"].default_value = 10.0
    n_fib.inputs["Roughness"].default_value = 0.72
    n_fib.inputs["Distortion"].default_value = 0.42
    nt.links.new(comb_f.outputs["Vector"], n_fib.inputs["Vector"])

    n_crypt = nt.nodes.new("ShaderNodeTexNoise")
    n_crypt.inputs["Scale"].default_value = 8.0
    n_crypt.inputs["Detail"].default_value = 8.0
    nt.links.new(comb_f.outputs["Vector"], n_crypt.inputs["Vector"])

    fib_jit = nt.nodes.new("ShaderNodeMath"); fib_jit.operation = 'MULTIPLY_ADD'
    fib_jit.inputs[1].default_value = 0.16; fib_jit.inputs[2].default_value = -0.08
    nt.links.new(n_fib.outputs["Fac"], fib_jit.inputs[0])

    iris_fac = nt.nodes.new("ShaderNodeMath"); iris_fac.operation = 'ADD'; iris_fac.use_clamp = True
    nt.links.new(iris_r.outputs["Result"], iris_fac.inputs[0])
    nt.links.new(fib_jit.outputs["Value"], iris_fac.inputs[1])

    # EXACT `Creeper.png` & Phase 2 Heart-Eye Golden-Amber / Brick-Red Iris Palette!
    iris_ramp = nt.nodes.new("ShaderNodeValToRGB")
    e0 = iris_ramp.color_ramp.elements[0]; e0.position = 0.03; e0.color = (0.0, 0.0, 0.0, 1.0)
    e1 = iris_ramp.color_ramp.elements.new(0.18); e1.color = hex_rgba("#8A271D")  # Brick-red inner pupil collar!
    e2 = iris_ramp.color_ramp.elements.new(0.42); e2.color = hex_rgba("#FFDF6B")  # Luminous honey-gold inner stroma!
    e3 = iris_ramp.color_ramp.elements.new(0.68); e3.color = hex_rgba("#F28E30")  # Warm burnt-amber orange outer ring!
    e4 = iris_ramp.color_ramp.elements.new(0.86); e4.color = hex_rgba("#BA4614")  # Deep amber-rust rim
    e5 = iris_ramp.color_ramp.elements[5]; e5.position = 0.96; e5.color = hex_rgba("#240905")  # Crisp dark limbal ring!
    nt.links.new(iris_fac.outputs["Value"], iris_ramp.inputs["Fac"])

    fib_hi = nt.nodes.new("ShaderNodeMapRange"); fib_hi.clamp = True
    fib_hi.inputs["From Min"].default_value = 0.28; fib_hi.inputs["From Max"].default_value = 0.78
    fib_hi.inputs["To Min"].default_value = 0.64; fib_hi.inputs["To Max"].default_value = 1.26
    nt.links.new(n_crypt.outputs["Fac"], fib_hi.inputs["Value"])
    iris_col = mix_rgba(nt, 1.0, iris_ramp.outputs["Color"], fib_hi.outputs["Result"], blend_type='MULTIPLY')

    # Sclera texture + damp organic off-white sclera tone (NOT blown-out chalk white!)
    t_vasc = nt.nodes.new("ShaderNodeTexImage")
    t_vasc.image = _generate_creeper_vascular_map()
    nt.links.new(tc.outputs["UV"], t_vasc.inputs["Vector"])
    sep_v = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_vasc.outputs["Color"], sep_v.inputs["Color"])

    n_mot = nt.nodes.new("ShaderNodeTexNoise")
    n_mot.inputs["Scale"].default_value = 3.6; n_mot.inputs["Detail"].default_value = 7.0
    nt.links.new(vec_norm.outputs["Vector"], n_mot.inputs["Vector"])

    sc_ramp = nt.nodes.new("ShaderNodeValToRGB")
    sc_ramp.color_ramp.elements[0].position = 0.20; sc_ramp.color_ramp.elements[0].color = hex_rgba("#8A867D")
    em = sc_ramp.color_ramp.elements.new(0.55); em.color = hex_rgba("#B5B1A8")
    sc_ramp.color_ramp.elements[2].position = 0.88; sc_ramp.color_ramp.elements[2].color = hex_rgba("#D2CEC5")
    nt.links.new(n_mot.outputs["Fac"], sc_ramp.inputs["Fac"])

    col_br = mix_rgba(nt, sep_v.outputs["Green"], sc_ramp.outputs["Color"], hex_rgba("#760910"))

    v_halo = nt.nodes.new("ShaderNodeMapRange"); v_halo.clamp = True
    v_halo.inputs["From Min"].default_value = 0.06; v_halo.inputs["From Max"].default_value = 0.50
    v_halo.inputs["To Min"].default_value = 0.0; v_halo.inputs["To Max"].default_value = 0.65
    nt.links.new(sep_v.outputs["Red"], v_halo.inputs["Value"])
    col_h = mix_rgba(nt, v_halo.outputs["Result"], col_br, hex_rgba("#A30D14"))

    v_core = nt.nodes.new("ShaderNodeMapRange"); v_core.clamp = True
    v_core.inputs["From Min"].default_value = 0.22; v_core.inputs["From Max"].default_value = 0.58
    nt.links.new(sep_v.outputs["Red"], v_core.inputs["Value"])
    col_scl = mix_rgba(nt, v_core.outputs["Result"], col_h, hex_rgba("#6E0308"))

    col_final = mix_rgba(nt, is_iris.outputs["Value"], col_scl, iris_col)
    nt.links.new(col_final, bsdf.inputs["Base Color"])

    # Keyframeable eerie golden-amber iris luminescence (attenuated by effective Alpha for Ghost illusions!)
    val_glow = nt.nodes.new("ShaderNodeValue")
    val_glow.name = glow_name
    val_glow.label = glow_name
    val_glow.outputs[0].default_value = glow_init

    _, eff_alpha = wire_fade_alpha(nt, bsdf, mat=mat, use_backface_cull=True)

    em_mask = nt.nodes.new("ShaderNodeMath"); em_mask.operation = 'MULTIPLY'
    nt.links.new(is_iris.outputs["Value"], em_mask.inputs[0])
    nt.links.new(val_glow.outputs[0], em_mask.inputs[1])
    em_fade = nt.nodes.new("ShaderNodeMath"); em_fade.operation = 'MULTIPLY'
    nt.links.new(em_mask.outputs["Value"], em_fade.inputs[0])
    nt.links.new(eff_alpha, em_fade.inputs[1])
    nt.links.new(iris_col, bsdf.inputs["Emission Color"])
    nt.links.new(em_fade.outputs["Value"], bsdf.inputs["Emission Strength"])

    not_iris = nt.nodes.new("ShaderNodeMath"); not_iris.operation = 'SUBTRACT'; not_iris.inputs[0].default_value = 1.0
    nt.links.new(is_iris.outputs["Value"], not_iris.inputs[1])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 26.0; n_grain.inputs["Detail"].default_value = 10.0
    nt.links.new(vec_norm.outputs["Vector"], n_grain.inputs["Vector"])

    r_scl = nt.nodes.new("ShaderNodeMapRange"); r_scl.clamp = True
    r_scl.inputs["From Min"].default_value = 0.28; r_scl.inputs["From Max"].default_value = 0.74
    r_scl.inputs["To Min"].default_value = 0.28; r_scl.inputs["To Max"].default_value = 0.56
    nt.links.new(n_grain.outputs["Fac"], r_scl.inputs["Value"])
    nt.links.new(mix_float(nt, is_iris.outputs["Value"], r_scl.outputs["Result"], 0.45), bsdf.inputs["Roughness"])

    nt.links.new(mix_float(nt, is_iris.outputs["Value"], 0.32, 0.04), bsdf.inputs["Specular IOR Level"])
    if "Coat Weight" in bsdf.inputs:
        c_wt = nt.nodes.new("ShaderNodeMath"); c_wt.operation = 'MULTIPLY'; c_wt.inputs[1].default_value = 0.30
        nt.links.new(not_iris.outputs["Value"], c_wt.inputs[0])
        nt.links.new(c_wt.outputs["Value"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.10

    if "Subsurface Weight" in bsdf.inputs:
        sss_m = nt.nodes.new("ShaderNodeMath"); sss_m.operation = 'MULTIPLY'; sss_m.inputs[1].default_value = 0.18
        nt.links.new(not_iris.outputs["Value"], sss_m.inputs[0])
        nt.links.new(sss_m.outputs["Value"], bsdf.inputs["Subsurface Weight"])
        bsdf.inputs["Subsurface Scale"].default_value = sss_scale
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.16, 0.12)

    b_str = nt.nodes.new("ShaderNodeMath"); b_str.operation = 'MULTIPLY'; b_str.inputs[1].default_value = 0.40
    nt.links.new(not_iris.outputs["Value"], b_str.inputs[0])
    bump_v = nt.nodes.new("ShaderNodeBump")
    bump_v.inputs["Distance"].default_value = 0.010
    nt.links.new(b_str.outputs["Value"], bump_v.inputs["Strength"])
    nt.links.new(sep_v.outputs["Blue"], bump_v.inputs["Height"])
    nt.links.new(bump_v.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_boc_cortex_mat(name="BoC_BrainCortex_Mat"):
    """
    V2.0 Cinema Dark-Horror Wet Cerebral Cortex Shader (ZERO chalky white, ZERO dried-mud Voronoi cracks!):
      - Driven by vertex ColorAttribute `Brain_Mask`:
          * R = plump gyrus dome height (0=deep clotted-blood sulcus groove, 1=damp dusty-rose-flesh gyrus crest!)
          * G = lower arterial-crimson temporal/cerebellar band
          * B = Phase 2 torn dark raw bloody interior cavity meat wall
      - Delicate wet arachnoid meninges micro-veins & subtle tissue pores breaking up specular highlights!
      - Exposes `BoC_Fade_Alpha` for teleport/illusion fade animation!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.30

    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Brain_Mask"
    sep_m = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(attr.outputs["Color"], sep_m.inputs["Color"])

    # 1. Organic fleshy vascular mottling
    n_mot = nt.nodes.new("ShaderNodeTexNoise")
    n_mot.inputs["Scale"].default_value = 4.6
    n_mot.inputs["Detail"].default_value = 12.0
    n_mot.inputs["Roughness"].default_value = 0.72
    n_mot.inputs["Distortion"].default_value = 2.2
    nt.links.new(tc.outputs["Object"], n_mot.inputs["Vector"])

    # 2. Subtle meandering pia-mater blood vessels (domain-warped wave ridges — NOT cracked Voronoi mud!)
    n_vw = nt.nodes.new("ShaderNodeTexNoise")
    n_vw.inputs["Scale"].default_value = 5.2; n_vw.inputs["Detail"].default_value = 8.0; n_vw.inputs["Distortion"].default_value = 3.2
    nt.links.new(tc.outputs["Object"], n_vw.inputs["Vector"])

    cap_band = nt.nodes.new("ShaderNodeMapRange"); cap_band.clamp = True
    cap_band.inputs["From Min"].default_value = 0.47; cap_band.inputs["From Max"].default_value = 0.51
    cap_band.inputs["To Min"].default_value = 0.0; cap_band.inputs["To Max"].default_value = 1.0
    nt.links.new(n_vw.outputs["Fac"], cap_band.inputs["Value"])
    # Thin wispy capillary filaments via narrow peak around 0.50!
    cap_sub = nt.nodes.new("ShaderNodeMath"); cap_sub.operation = 'SUBTRACT'; cap_sub.inputs[1].default_value = 0.50
    nt.links.new(n_vw.outputs["Fac"], cap_sub.inputs[0])
    cap_abs = nt.nodes.new("ShaderNodeMath"); cap_abs.operation = 'ABSOLUTE'
    nt.links.new(cap_sub.outputs["Value"], cap_abs.inputs[0])
    cap_thin = nt.nodes.new("ShaderNodeMapRange"); cap_thin.clamp = True
    cap_thin.inputs["From Min"].default_value = 0.000; cap_thin.inputs["From Max"].default_value = 0.018
    cap_thin.inputs["To Min"].default_value = 1.0; cap_thin.inputs["To Max"].default_value = 0.0
    nt.links.new(cap_abs.outputs["Value"], cap_thin.inputs["Value"])

    # 3. Fine organic wet tissue grain & pores
    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 28.0; n_grain.inputs["Detail"].default_value = 12.0; n_grain.inputs["Roughness"].default_value = 0.76
    nt.links.new(tc.outputs["Object"], n_grain.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 78.0; n_micro.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    ao_rng = nt.nodes.new("ShaderNodeMapRange"); ao_rng.clamp = True
    ao_rng.inputs["From Min"].default_value = 0.18; ao_rng.inputs["From Max"].default_value = 0.94
    nt.links.new(ao.outputs["AO"], ao_rng.inputs["Value"])

    gyr_ao = nt.nodes.new("ShaderNodeMath"); gyr_ao.operation = 'MULTIPLY'
    nt.links.new(sep_m.outputs["Red"], gyr_ao.inputs[0])
    nt.links.new(ao_rng.outputs["Result"], gyr_ao.inputs[1])

    mot_jit = nt.nodes.new("ShaderNodeMath"); mot_jit.operation = 'MULTIPLY_ADD'
    mot_jit.inputs[1].default_value = 0.18; mot_jit.inputs[2].default_value = -0.09
    nt.links.new(n_mot.outputs["Fac"], mot_jit.inputs[0])

    gyr_fac = nt.nodes.new("ShaderNodeMath"); gyr_fac.operation = 'ADD'; gyr_fac.use_clamp = True
    nt.links.new(gyr_ao.outputs["Value"], gyr_fac.inputs[0])
    nt.links.new(mot_jit.outputs["Value"], gyr_fac.inputs[1])

    # Palette A: V3.0 Cinema Dark-Obsidian Bruised Crimson Cortex (ZERO bright pork-pink, ZERO plastic gummy glare!)
    cr_up = nt.nodes.new("ShaderNodeValToRGB")
    e0 = cr_up.color_ramp.elements[0]; e0.position = 0.08; e0.color = hex_rgba("#0E0204")  # Deep clotted obsidian sulcus
    e1 = cr_up.color_ramp.elements.new(0.28); e1.color = hex_rgba("#3E0B12")              # Dark arterial sulcus walls
    e2 = cr_up.color_ramp.elements.new(0.56); e2.color = hex_rgba("#6E2B32")              # Damp bruised dark-rose mid-gyrus
    e3 = cr_up.color_ramp.elements.new(0.80); e3.color = hex_rgba("#925255")              # Muted fleshy ochre-rose gyrus
    e4 = cr_up.color_ramp.elements[4]; e4.position = 0.96; e4.color = hex_rgba("#AA7271") # Damp muted flesh crest
    nt.links.new(gyr_fac.outputs["Value"], cr_up.inputs["Fac"])

    # Palette B: Deep Obsidian-Crimson Lower Temporal / Cerebellar Band
    cr_lo = nt.nodes.new("ShaderNodeValToRGB")
    l0 = cr_lo.color_ramp.elements[0]; l0.position = 0.08; l0.color = hex_rgba("#0A0103")
    l1 = cr_lo.color_ramp.elements.new(0.32); l1.color = hex_rgba("#36060B")
    l2 = cr_lo.color_ramp.elements.new(0.66); l2.color = hex_rgba("#68121B")
    l3 = cr_lo.color_ramp.elements[3]; l3.position = 0.95; l3.color = hex_rgba("#8A252D")
    nt.links.new(gyr_fac.outputs["Value"], cr_lo.inputs["Fac"])

    col_cortex = mix_rgba(nt, sep_m.outputs["Green"], cr_up.outputs["Color"], cr_lo.outputs["Color"])

    # Subtle red capillary web over gyri
    cap_wt = nt.nodes.new("ShaderNodeMath"); cap_wt.operation = 'MULTIPLY'; cap_wt.inputs[1].default_value = 0.38
    nt.links.new(cap_thin.outputs["Result"], cap_wt.inputs[0])
    col_cap = mix_rgba(nt, cap_wt.outputs["Value"], col_cortex, hex_rgba("#380408"))

    # Palette C: Phase 2 Shredded Raw Dark-Bloody Interior Cavity Meat (Blue channel)
    cr_torn = nt.nodes.new("ShaderNodeValToRGB")
    cr_torn.color_ramp.elements[0].position = 0.20; cr_torn.color_ramp.elements[0].color = hex_rgba("#090102")
    t1 = cr_torn.color_ramp.elements.new(0.55); t1.color = hex_rgba("#2A0407")
    cr_torn.color_ramp.elements[2].position = 0.88; cr_torn.color_ramp.elements[2].color = hex_rgba("#520A10")
    nt.links.new(n_mot.outputs["Fac"], cr_torn.inputs["Fac"])

    col_final = mix_rgba(nt, sep_m.outputs["Blue"], col_cap, cr_torn.outputs["Color"])
    nt.links.new(col_final, bsdf.inputs["Base Color"])

    # Damp organic finish (controlled roughness & subtle wet coat -> ZERO gummy plastic glare!)
    bsdf.inputs["Specular IOR Level"].default_value = 0.34
    r_gyr = nt.nodes.new("ShaderNodeMapRange"); r_gyr.clamp = True
    r_gyr.inputs["From Min"].default_value = 0.12; r_gyr.inputs["From Max"].default_value = 0.85
    r_gyr.inputs["To Min"].default_value = 0.28; r_gyr.inputs["To Max"].default_value = 0.58
    nt.links.new(sep_m.outputs["Red"], r_gyr.inputs["Value"])

    r_mod = nt.nodes.new("ShaderNodeMapRange"); r_mod.clamp = True
    r_mod.inputs["From Min"].default_value = 0.25; r_mod.inputs["From Max"].default_value = 0.75
    r_mod.inputs["To Min"].default_value = -0.07; r_mod.inputs["To Max"].default_value = 0.12
    nt.links.new(n_grain.outputs["Fac"], r_mod.inputs["Value"])

    r_add = nt.nodes.new("ShaderNodeMath"); r_add.operation = 'ADD'; r_add.use_clamp = True
    nt.links.new(r_gyr.outputs["Result"], r_add.inputs[0])
    nt.links.new(r_mod.outputs["Result"], r_add.inputs[1])
    nt.links.new(r_add.outputs["Value"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        c_map = nt.nodes.new("ShaderNodeMapRange"); c_map.clamp = True
        c_map.inputs["From Min"].default_value = 0.36; c_map.inputs["From Max"].default_value = 0.80
        c_map.inputs["To Min"].default_value = 0.08; c_map.inputs["To Max"].default_value = 0.38
        nt.links.new(n_grain.outputs["Fac"], c_map.inputs["Value"])
        nt.links.new(c_map.outputs["Result"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.22

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.18
        bsdf.inputs["Subsurface Scale"].default_value = 0.032
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.14, 0.10)

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.24; b1.inputs["Distance"].default_value = 0.008
    nt.links.new(cap_thin.outputs["Result"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.44; b2.inputs["Distance"].default_value = 0.012
    nt.links.new(n_grain.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])

    b3 = nt.nodes.new("ShaderNodeBump")
    b3.inputs["Strength"].default_value = 0.22; b3.inputs["Distance"].default_value = 0.004
    nt.links.new(n_micro.outputs["Fac"], b3.inputs["Height"])
    nt.links.new(b2.outputs["Normal"], b3.inputs["Normal"])
    nt.links.new(b3.outputs["Normal"], bsdf.inputs["Normal"])

    wire_fade_alpha(nt, bsdf, mat=mat, use_backface_cull=True)
    return mat


def make_boc_arterial_flesh_mat(name="BoC_ArterialFlesh_Mat", base_dark="#180204", base_mid="#58080F",
                                base_hi="#8A1820", sss_wt=0.14, glow_init=0.0, rough_min=0.30, rough_max=0.58):
    """V3.0 Deep rich dark-obsidian crimson biological tissue (ZERO frosted white blobs, ZERO bright surgical red!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.26

    n_fib = nt.nodes.new("ShaderNodeTexNoise")
    n_fib.inputs["Scale"].default_value = 7.2
    n_fib.inputs["Detail"].default_value = 6.0
    n_fib.inputs["Roughness"].default_value = 0.56
    n_fib.inputs["Distortion"].default_value = 2.4
    nt.links.new(tc.outputs["Object"], n_fib.inputs["Vector"])

    n_pore = nt.nodes.new("ShaderNodeTexNoise")
    n_pore.inputs["Scale"].default_value = 18.0
    n_pore.inputs["Detail"].default_value = 5.0
    n_pore.inputs["Roughness"].default_value = 0.50
    nt.links.new(tc.outputs["Object"], n_pore.inputs["Vector"])

    ao_m = nt.nodes.new("ShaderNodeMapRange"); ao_m.clamp = True
    ao_m.inputs["From Min"].default_value = 0.22; ao_m.inputs["From Max"].default_value = 0.94
    nt.links.new(ao.outputs["AO"], ao_m.inputs["Value"])

    mix_f = nt.nodes.new("ShaderNodeMath"); mix_f.operation = 'MULTIPLY_ADD'
    mix_f.inputs[1].default_value = 0.56
    nt.links.new(ao_m.outputs["Result"], mix_f.inputs[0])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.44
    nt.links.new(n_fib.outputs["Fac"], m2.inputs[0])
    nt.links.new(m2.outputs["Value"], mix_f.inputs[2])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    e0 = cr.color_ramp.elements[0]; e0.position = 0.18; e0.color = hex_rgba(base_dark)
    e1 = cr.color_ramp.elements.new(0.56); e1.color = hex_rgba(base_mid)
    e2 = cr.color_ramp.elements[2]; e2.position = 0.90; e2.color = hex_rgba(base_hi)
    nt.links.new(mix_f.outputs["Value"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Specular IOR Level"].default_value = 0.46
    r_map = nt.nodes.new("ShaderNodeMapRange"); r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.24; r_map.inputs["From Max"].default_value = 0.78
    r_map.inputs["To Min"].default_value = max(0.14, rough_min * 0.75); r_map.inputs["To Max"].default_value = max(0.28, rough_max * 0.78)
    nt.links.new(n_fib.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        c_map = nt.nodes.new("ShaderNodeMapRange"); c_map.clamp = True
        c_map.inputs["From Min"].default_value = 0.35; c_map.inputs["From Max"].default_value = 0.80
        c_map.inputs["To Min"].default_value = 0.38; c_map.inputs["To Max"].default_value = 0.78
        nt.links.new(n_pore.outputs["Fac"], c_map.inputs["Value"])
        nt.links.new(c_map.outputs["Result"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.08

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss_wt
        bsdf.inputs["Subsurface Scale"].default_value = 0.022
        bsdf.inputs["Subsurface Radius"].default_value = (0.90, 0.12, 0.08)

    if glow_init > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_rgba("#D42C12")
        val_hg = nt.nodes.new("ShaderNodeValue")
        val_hg.name = "Heart_Pulse_Glow"
        val_hg.label = "Heart_Pulse_Glow"
        val_hg.outputs[0].default_value = glow_init
        nt.links.new(val_hg.outputs[0], bsdf.inputs["Emission Strength"])

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.42; b1.inputs["Distance"].default_value = 0.012
    nt.links.new(n_fib.outputs["Fac"], b1.inputs["Height"])
    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.14; b2.inputs["Distance"].default_value = 0.004
    nt.links.new(n_pore.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])

    wire_fade_alpha(nt, bsdf, mat=mat, use_backface_cull=True)
    return mat


def make_boc_venacava_mat(name="BoC_VenaCavaBlue_Mat"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    return make_boc_arterial_flesh_mat(
        name=name, base_dark="#140E26", base_mid="#352B62", base_hi="#5C5096", sss_wt=0.12
    )


def make_boc_bone_mat(name="BoC_BloodyBone_Mat"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    mp_fl = nt.nodes.new("ShaderNodeMapping")
    mp_fl.inputs["Scale"].default_value = (14.0, 2.2, 1.0)
    nt.links.new(tc.outputs["UV"], mp_fl.inputs["Vector"])

    n_fl = nt.nodes.new("ShaderNodeTexNoise")
    n_fl.inputs["Scale"].default_value = 5.2; n_fl.inputs["Detail"].default_value = 10.0; n_fl.inputs["Roughness"].default_value = 0.78
    nt.links.new(mp_fl.outputs["Vector"], n_fl.inputs["Vector"])

    n_pit = nt.nodes.new("ShaderNodeTexNoise")
    n_pit.inputs["Scale"].default_value = 26.0; n_pit.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_pit.inputs["Vector"])

    m_off = nt.nodes.new("ShaderNodeMath"); m_off.operation = 'MULTIPLY_ADD'
    m_off.inputs[1].default_value = 0.16; m_off.inputs[2].default_value = -0.08
    nt.links.new(n_fl.outputs["Fac"], m_off.inputs[0])

    v_t = nt.nodes.new("ShaderNodeMath"); v_t.operation = 'ADD'; v_t.use_clamp = True
    nt.links.new(sep.outputs["Y"], v_t.inputs[0])
    nt.links.new(m_off.outputs["Value"], v_t.inputs[1])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    e0 = cr.color_ramp.elements[0]; e0.position = 0.10; e0.color = hex_rgba("#2B0609")  # Deep clotted blood-stained bone root
    e1 = cr.color_ramp.elements.new(0.32); e1.color = hex_rgba("#64392F")              # Gritty stained periosteum
    e2 = cr.color_ramp.elements.new(0.64); e2.color = hex_rgba("#A68B6D")              # Weathered warm ivory bone
    e3 = cr.color_ramp.elements[3]; e3.position = 0.94; e3.color = hex_rgba("#C8B494") # Aged ivory tip
    nt.links.new(v_t.outputs["Value"], cr.inputs["Fac"])

    g_map = nt.nodes.new("ShaderNodeMapRange"); g_map.clamp = True
    g_map.inputs["From Min"].default_value = 0.25; g_map.inputs["From Max"].default_value = 0.75
    g_map.inputs["To Min"].default_value = 0.58; g_map.inputs["To Max"].default_value = 1.04
    nt.links.new(n_fl.outputs["Fac"], g_map.inputs["Value"])
    col_b = mix_rgba(nt, 0.88, cr.outputs["Color"], g_map.outputs["Result"], blend_type='MULTIPLY')
    nt.links.new(col_b, bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.48
    bsdf.inputs["Specular IOR Level"].default_value = 0.30
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14
        bsdf.inputs["Coat Roughness"].default_value = 0.28

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.72; b1.inputs["Distance"].default_value = 0.014
    nt.links.new(n_fl.outputs["Fac"], b1.inputs["Height"])
    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.34; b2.inputs["Distance"].default_value = 0.006
    nt.links.new(n_pit.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])

    wire_fade_alpha(nt, bsdf, mat=mat, use_backface_cull=True)
    return mat


# ==============================================================================
# 3. YOUNG'S TURING ACTIVATOR-INHIBITOR ZERO-CROSSING BRAIN GYRI ENGINE (V2.0)
# ==============================================================================

def _base_icosahedron():
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts = np.array([
        [-1,  t,  0], [ 1,  t,  0], [-1, -t,  0], [ 1, -t,  0],
        [ 0, -1,  t], [ 0,  1,  t], [ 0, -1, -t], [ 0,  1, -t],
        [ t,  0, -1], [ t,  0,  1], [-t,  0, -1], [-t,  0,  1],
    ], dtype=np.float32)
    verts /= np.linalg.norm(verts, axis=1, keepdims=True)
    faces = np.array([
        [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
        [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
        [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
        [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
    ], dtype=np.int32)
    return verts, faces


def _subdivide_sphere_once(verts, faces, scalars=None):
    v0 = faces[:, 0]; v1 = faces[:, 1]; v2 = faces[:, 2]
    e01 = np.sort(np.stack([v0, v1], axis=1), axis=1)
    e12 = np.sort(np.stack([v1, v2], axis=1), axis=1)
    e20 = np.sort(np.stack([v2, v0], axis=1), axis=1)
    all_edges = np.concatenate([e01, e12, e20], axis=0)
    uniq_edges, inv = np.unique(all_edges, axis=0, return_inverse=True)

    mids = 0.5 * (verts[uniq_edges[:, 0]] + verts[uniq_edges[:, 1]])
    mids /= np.linalg.norm(mids, axis=1, keepdims=True)

    n_old = len(verts)
    new_verts = np.concatenate([verts, mids], axis=0)

    n_f = len(faces)
    m01 = n_old + inv[0:n_f]
    m12 = n_old + inv[n_f:2 * n_f]
    m20 = n_old + inv[2 * n_f:3 * n_f]

    f0 = np.stack([v0, m01, m20], axis=1)
    f1 = np.stack([v1, m12, m01], axis=1)
    f2 = np.stack([v2, m20, m12], axis=1)
    f3 = np.stack([m01, m12, m20], axis=1)
    new_faces = np.concatenate([f0, f1, f2, f3], axis=0)

    new_scalars = None
    if scalars is not None:
        new_scalars = [np.concatenate([s, 0.5 * (s[uniq_edges[:, 0]] + s[uniq_edges[:, 1]])], axis=0) for s in scalars]
    return new_verts, new_faces, new_scalars


def _mesh_adjacency(n_verts, faces):
    edges = np.concatenate([
        faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]],
        faces[:, [1, 0]], faces[:, [2, 1]], faces[:, [0, 2]],
    ], axis=0)
    u_idx = edges[:, 0]
    v_idx = edges[:, 1]
    deg = np.maximum(1.0, np.bincount(u_idx, minlength=n_verts).astype(np.float32))
    return u_idx, v_idx, deg


def _diffuse_field(n_verts, u_idx, v_idx, deg, field, steps, lam=0.48):
    y = field.copy()
    for _ in range(steps):
        y = y + lam * (np.bincount(u_idx, weights=y[v_idx], minlength=n_verts) / deg - y)
    return y


def _run_turing_brain_labyrinth(n_verts, u_idx, v_idx, deg, r_act=6, r_inh=24, n_iters=55, seed=101):
    """
    Young's Activator-Inhibitor Turing Morphogenesis on 3D mesh surface!
    Produces 100% space-filling, uniform-width meandering labyrinth ribbons whose zero-crossings
    form authentic branching cerebral sulci and whose positive/negative interiors BOTH form plump gyri!
    """
    rng = np.random.default_rng(seed)
    phi = _diffuse_field(n_verts, u_idx, v_idx, deg, rng.standard_normal(n_verts).astype(np.float32), 5, 0.5)
    for _ in range(n_iters):
        act = _diffuse_field(n_verts, u_idx, v_idx, deg, phi, r_act, 0.48)
        inh = _diffuse_field(n_verts, u_idx, v_idx, deg, phi, r_inh, 0.48)
        phi = np.tanh((phi + 0.65 * (act - inh)) * 1.45)
    return phi


def _compute_vertex_normals(verts, faces):
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts)
    np.add.at(vn, faces[:, 0], fn)
    np.add.at(vn, faces[:, 1], fn)
    np.add.at(vn, faces[:, 2], fn)
    return vn / np.maximum(1e-6, np.linalg.norm(vn, axis=1, keepdims=True))


def _build_cerebral_hemisphere_mesh(name, side, phase=1, mat=None, seed=101):
    """
    V2.0 Sculpted Bilateral Cerebral Hemisphere (`40,962` verts, `81,920` tris):
      - Wide kidney-brain silhouette (`1.48:1` total W:H, flush midline fissure at `X = ±0.015m`!)
      - Space-filling plump meandering cerebral gyri via Turing zero-crossing distance domes!
      - Finer denser folds in lower crimson temporal band!
      - Deep carved bloody interior cavity + rolled torn lip for Phase 2!
    """
    # Build geodesic sphere up to Level 5 (10,242 verts)
    verts, faces = _base_icosahedron()
    for _ in range(5):
        verts, faces, _ = _subdivide_sphere_once(verts, faces)

    u5, v5, d5 = _mesh_adjacency(len(verts), faces)
    # Macro upper cerebrum folds (~6-7 plump gyri across each hemisphere -> exact sprite fold density!)
    phi_macro = _run_turing_brain_labyrinth(len(verts), u5, v5, d5, r_act=6, r_inh=24, n_iters=52, seed=seed)
    # Finer lower crimson temporal/cerebellar folds
    phi_fine = _run_turing_brain_labyrinth(len(verts), u5, v5, d5, r_act=3, r_inh=12, n_iters=45, seed=seed + 53)

    # Upsample cleanly to Level 6 (40,962 verts) for silky-smooth curved sulci & cylindrical gyri domes!
    verts, faces, [phi_macro, phi_fine] = _subdivide_sphere_once(verts, faces, [phi_macro, phi_fine])
    u6, v6, d6 = _mesh_adjacency(len(verts), faces)

    # Smooth signed ribbons so |phi_s| rises like a lush rounded arch from 0 (sulcus) to 1 (gyrus centerline)!
    pm_s = _diffuse_field(len(verts), u6, v6, d6, phi_macro, steps=26, lam=0.48)
    pf_s = _diffuse_field(len(verts), u6, v6, d6, phi_fine,  steps=14, lam=0.48)

    g_macro = np.abs(pm_s)
    g_macro = np.clip(g_macro / max(1e-4, np.percentile(g_macro, 93)), 0.0, 1.0)
    g_fine = np.abs(pf_s)
    g_fine = np.clip(g_fine / max(1e-4, np.percentile(g_fine, 93)), 0.0, 1.0)

    sx, sy, sz = verts[:, 0].copy(), verts[:, 1].copy(), verts[:, 2].copy()
    x_med = sx * side  # -1 = medial fissure wall facing X=0, +1 = outer lateral temple!

    # --- V3.0 CALIBRATED WIDE BILATERAL BRAIN SILHOUETTE (P1 real width ~2.60m, P2 ~2.92m -> fits 3.35m shaft!) ---
    # Smoothly rounded medial infold (ZERO knife-sliced flat midline!) + plump wide outer lobes
    infold = 0.042 * np.power(np.clip(1.0 - (x_med + 1.0) / 0.55, 0.0, 1.0), 1.8) * (1.0 - 0.5 * sy * sy)
    medial_wall = 0.014 + infold + 0.12 * np.power(np.clip(x_med + 1.0, 0.0, 1.0), 2.1)
    outer_bulge = 1.00 * np.power(np.clip(x_med, 0.0, 1.0), 0.72)
    width_prof = 1.0 + 0.09 * np.exp(-((sz + 0.14) / 0.58) ** 2)
    top_cleft = 0.055 * np.power(np.clip(sz, 0.0, 1.0), 3.0) * np.exp(-((np.clip(x_med + 1.0, 0.0, 2.0)) / 0.45) ** 2)
    bot_tuck  = 0.072 * np.power(np.clip(-sz, 0.0, 1.0), 2.6) * np.exp(-((np.clip(x_med + 1.0, 0.0, 2.0)) / 0.50) ** 2)
    px = side * (medial_wall + top_cleft + bot_tuck + outer_bulge * width_prof)

    # Vertical Z profile (~1.54m brain height)
    u_lat = 0.5 * (x_med + 1.0)
    crown_h = 0.80 * (1.0 + 0.10 * np.exp(-((u_lat - 0.52) / 0.40) ** 2) - 0.08 * np.exp(-((u_lat) / 0.18) ** 2))
    base_h = 0.74 * (1.0 - 0.12 * np.power(np.clip(u_lat - 0.50, 0.0, 1.0), 1.6))
    pz = np.where(sz >= 0.0, sz * crown_h, sz * base_h)
    pz += 0.036 * sy * np.clip(sz, 0.0, 1.0)

    # Front-to-back Y volume (~1.52m deep)
    y_lat_taper = np.sqrt(np.clip(1.0 - 0.40 * np.power(np.clip(x_med, 0.0, 1.0), 2.2), 0.52, 1.0))
    py = sy * 0.80 * y_lat_taper * (1.0 + 0.07 * np.clip(sy, 0.0, 1.0))

    # Subtle macro anatomical asymmetry
    macro_n = np_fbm3(verts, scale=1.8, octaves=2, seed_off=(side * 3.1, 1.7, -0.9))
    px += side * 0.022 * macro_n
    py += 0.022 * macro_n
    pz += 0.018 * macro_n

    pos = np.stack([px, py, pz], axis=1)

    # Organic undulating Lower Crimson Temporal/Cerebellar Zone Mask (ZERO horizontal dipped-in-paint line!)
    lower_wave = (0.16 * np_fbm3(verts, scale=2.6, octaves=3, seed_off=(side * 5.0, 1.2, 2.0))
                  + 0.08 * np.sin(sy * 5.5 + side * 1.4))
    lower_thresh = -0.26 + 0.22 * np.clip(x_med, 0.0, 1.0) + lower_wave
    lower_zone = np_smoothstep(lower_thresh + 0.22, lower_thresh - 0.16, sz)

    # Blend plump macro upper gyri with slightly tighter denser crimson lower folds
    g_comb = g_macro * (1.0 - 0.55 * lower_zone) + (0.45 * g_macro + 0.55 * g_fine) * (0.55 * lower_zone)

    # Phase 2 Split-Open Cavity Carving (calibrated so P2 total width ~2.92m!)
    torn_mask = np.zeros(len(verts), dtype=np.float32)
    if phase == 2:
        hinge_y = 0.66
        open_ang = math.radians(side * 10.0)
        ca, sa = math.cos(open_ang), math.sin(open_ang)
        rx = pos[:, 0]
        ry = pos[:, 1] - hinge_y
        pos[:, 0] = rx * ca - ry * sa + side * 0.10
        pos[:, 1] = rx * sa + ry * ca + hinge_y

        cav_n = np_fbm3(pos, scale=4.5, octaves=3, seed_off=(side * 2.1, -4.3, 1.5))
        ex = pos[:, 0] / 0.56
        ez = (pos[:, 2] - 0.04) / 0.64
        r_ell = np.sqrt(ex * ex + ez * ez) + 0.11 * cav_n

        front_wt = np_smoothstep(0.46, -0.10, pos[:, 1])
        inside_cav = np_smoothstep(1.14, 0.56, r_ell) * front_wt
        lip_ring = np.exp(-((r_ell - 1.00) / 0.16) ** 2) * front_wt

        pos[:, 1] += inside_cav * (0.64 + 0.07 * cav_n)
        pos[:, 0] += side * inside_cav * 0.22
        pos[:, 1] -= lip_ring * (0.045 + 0.016 * cav_n)

        torn_mask = np.clip(np_smoothstep(1.08, 0.70, r_ell) * np_smoothstep(0.42, -0.06, pos[:, 1]), 0.0, 1.0)
        shred = 0.5 + 0.5 * np_fbm3(pos, scale=5.0, octaves=2, seed_off=(9.2, 1.1, -3.4))
        g_comb = g_comb * (1.0 - 0.50 * torn_mask) + shred * (0.50 * torn_mask)

    # --- PLUMP HALF-CYLINDER GYRI DOME + TANGENT SULCUS PINCH ---
    normals = _compute_vertex_normals(pos, faces)

    # Half-cylinder rounded arch profile: sharp V-pinch at sulcus (g=0), lush swollen pillowy dome across gyrus!
    dome = np.power(np.clip(g_comb, 0.0, 1.0), 0.58)
    # Subtle micro organic dimples along wide crests
    micro_f = 0.045 * np_fbm3(pos, scale=5.5, octaves=2, seed_off=(side * 7.0, 3.0, -2.0))
    dome_disp = np.clip(dome + micro_f * dome, 0.0, 1.05)

    # Bold 3D sculpted depth: 8.8cm deep brain folds on upper cerebrum!
    amp = (0.088 * (1.0 - 0.25 * lower_zone)) * (1.0 - 0.62 * torn_mask)
    if phase == 1:
        # Keep midline interhemispheric fissure extra crisp & shadowed without pulling halves apart
        mid_tuck = np.exp(-((np.abs(pos[:, 0]) - 0.015) / 0.055) ** 2)
        amp = amp * (1.0 - 0.55 * mid_tuck)

    # Tangent pinch pulling gyrus walls slightly toward their ridge centerlines -> tight pressed-together coils!
    d_diff = (dome[v6] - dome[u6])[:, None]
    e_vec = pos[v6] - pos[u6]
    e_len2 = np.sum(e_vec * e_vec, axis=1, keepdims=True) + 1e-6
    grad = np.zeros_like(pos)
    np.add.at(grad, u6, (d_diff / e_len2) * e_vec)
    grad /= d6[:, None]
    grad -= np.sum(grad * normals, axis=1, keepdims=True) * normals
    grad_dir = grad / np.maximum(1.2, np.linalg.norm(grad, axis=1, keepdims=True))

    pos += normals * ((dome_disp - 0.40) * amp)[:, None]
    pinch_wt = (dome * (1.0 - dome) * 4.0) * (1.0 - torn_mask)
    pos += grad_dir * (pinch_wt * 0.008)[:, None]
    # 1 gentle Laplacian surface-relaxation pass -> 100% buttery-smooth sulci with ZERO triangle pinch jaggies!
    for ax in range(3):
        avg_c = np.bincount(u6, weights=pos[v6, ax], minlength=len(verts)) / d6
        pos[:, ax] = pos[:, ax] + 0.24 * (avg_c - pos[:, ax])
    # 2 extra targeted Laplacian relaxation passes along Phase 2 split rim to eliminate inner seam triangle jaggies!
    if phase == 2:
        rim_relax = np.clip(torn_mask * 0.65 + lip_ring * 0.55, 0.0, 0.65)
        for _ in range(2):
            for ax in range(3):
                avg_c = np.bincount(u6, weights=pos[v6, ax], minlength=len(verts)) / d6
                pos[:, ax] = pos[:, ax] + rim_relax * (avg_c - pos[:, ax])

    # Create Blender Mesh + Float ColorAttribute `Brain_Mask`
    me = bpy.data.meshes.new(name)
    me.from_pydata(pos.tolist(), [], faces.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

    ca = me.color_attributes.new(name="Brain_Mask", type='FLOAT_COLOR', domain='POINT')
    # Sharpen sulcus contrast in Red channel so deep crevices glow dark clotted blood while domes stay fleshy pink!
    r_col = np.clip(np.power(dome, 1.15), 0.0, 1.0)
    if phase == 1:
        # Deepen interhemispheric midline fissure shading!
        mid_dark = 1.0 - 0.68 * np.exp(-((np.abs(pos[:, 0]) - 0.015) / 0.075) ** 2)
        r_col *= mid_dark
    rgba_flat = np.empty(len(verts) * 4, dtype=np.float32)
    rgba_flat[0::4] = r_col
    rgba_flat[1::4] = lower_zone
    rgba_flat[2::4] = torn_mask
    rgba_flat[3::4] = 1.0
    ca.data.foreach_set("color", rgba_flat)

    me.update()
    if mat:
        me.materials.append(mat)
    return me


# ==============================================================================
# 4. CEREBELLUM / PONS, VERTEBRAL SPINE, TENDRILS, CAVITY BACKWALL, HEART & RIBS
# ==============================================================================

def _add_welded_uv_sphere(bm, res_u, res_v, pos_fn, mat_idx):
    """Build a watertight manifold UV-sphere with single welded North/South pole verts (ZERO open boundary edges!)."""
    v_north = bm.verts.new(pos_fn(0.0, 0.0))
    v_south = bm.verts.new(pos_fn(math.pi, 0.0))
    rings = []
    for iv in range(1, res_v):
        th = (iv / res_v) * math.pi
        ring = []
        for iu in range(res_u):
            ph = (iu / res_u) * math.tau
            ring.append(bm.verts.new(pos_fn(th, ph)))
        rings.append(ring)
    for iu in range(res_u):
        iu2 = (iu + 1) % res_u
        fn = bm.faces.new((v_north, rings[0][iu], rings[0][iu2]))
        fn.material_index = mat_idx; fn.smooth = True
        fs = bm.faces.new((v_south, rings[-1][iu2], rings[-1][iu]))
        fs.material_index = mat_idx; fs.smooth = True
    for iv in range(len(rings) - 1):
        for iu in range(res_u):
            iu2 = (iu + 1) % res_u
            f = bm.faces.new((rings[iv][iu], rings[iv + 1][iu], rings[iv + 1][iu2], rings[iv][iu2]))
            f.material_index = mat_idx; f.smooth = True


def _build_cerebellum_and_pons_mesh(name, mat_pons, mat_flesh):
    """
    V3.0 Watertight Sculpted Pons/Medulla (ZERO pole-pinch black hole!)
    + Deeply Striated Bilateral Rear Cerebellum with bold anatomical folia grooves (ZERO smooth tomato lobes!).
    """
    bm = bmesh.new()

    # A. Bilateral Deeply Striated Rear Cerebellum (res 48x48, bold horizontal parallel folia!)
    for side in (-1.0, 1.0):
        cx, cy, cz = side * 0.36, 0.40, -0.60
        rx, ry, rz = 0.38, 0.30, 0.25

        def cereb_fn(th, ph, _s=side, _cx=cx, _cy=cy, _cz=cz, _rx=rx, _ry=ry, _rz=rz):
            st, ct = math.sin(th), math.cos(th)
            cp, sp = math.cos(ph), math.sin(ph)
            # Bold carved horizontal cerebellar folia ridges (pinched sharp valleys, rounded lamellae!)
            wave = math.sin(th * 22.0 + 0.55 * math.sin(ph * 2.0 + _s * 0.7))
            folia = 0.135 * (abs(wave) ** 0.45 - 0.52) * (st ** 0.35)
            fiss = -0.06 * math.exp(-((ct - 0.05) / 0.14) ** 2)  # Primary cerebellar fissure
            n3 = 0.032 * fbm3(cp * 3.4 + _s, sp * 3.4, ct * 3.4, 2)
            rr = 1.0 + folia + fiss + n3
            return (_cx + cp * st * _rx * rr, _cy + sp * st * _ry * rr, _cz + ct * _rz * rr)

        _add_welded_uv_sphere(bm, 48, 48, cereb_fn, mat_idx=0)

    # B. Watertight Anatomically Furrowed Pons / Medulla Bulb (poles rotated cleanly along X-axis -> ZERO top pinch!)
    cx, cy, cz = 0.0, -0.09, -0.74
    rx, ry, rz = 0.22, 0.21, 0.19

    def pons_fn(th, ph):
        st, ct = math.sin(th), math.cos(th)
        cp, sp = math.cos(ph), math.sin(ph)
        # Rotate pole axis onto +/-X so top (+Z) and front (-Y) are silky smooth quad rings!
        ux, uy, uz = ct, cp * st, sp * st
        cleft = -0.10 * math.exp(-(ux / 0.22) ** 2) * max(0.0, -uy)
        transverse = 0.048 * (abs(math.sin(uz * 11.0)) ** 0.55 - 0.45)
        n3 = 0.040 * fbm3(ux * 3.5, uy * 3.5, uz * 3.5, 2)
        rr = 1.0 + cleft + transverse + n3
        return (cx + ux * rx * rr, cy + uy * ry * rr, cz + uz * rz * rr)

    _add_welded_uv_sphere(bm, 36, 28, pons_fn, mat_idx=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_flesh)
    me.materials.append(mat_pons)
    return me


def _build_vertebral_spine_mesh(name, mat_bone, mat_flesh):
    """V3.0 Grotesque 5-segment Vertebral Spine with asymmetric jagged transverse processes (ZERO stacked paper cups!)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    segs = [
        (-0.88, -1.06, 0.225, 0.175, 0.155, 0.175),
        (-1.07, -1.25, 0.190, 0.146, 0.135, 0.155),
        (-1.26, -1.44, 0.156, 0.118, 0.116, 0.136),
        (-1.45, -1.62, 0.122, 0.086, 0.094, 0.112),
        (-1.63, -1.79, 0.086, 0.024, 0.068, 0.084),
    ]

    n_sides = 28
    n_rings = 9
    for si, (zt, zb, rxt, rxb, ryf, ryb) in enumerate(segs):
        disc_rings = []
        for ir in range(4):
            t = ir / 3.0
            zz = lerp(zt + 0.042, zt - 0.015, t)
            rr_scale = 0.72 + 0.15 * math.sin(t * math.pi)
            ring = []
            for isd in range(n_sides):
                ang = (isd / n_sides) * math.tau
                ca, sa = math.cos(ang), math.sin(ang)
                rx = rxt * rr_scale
                ry = (ryf if sa < 0 else ryb) * rr_scale
                j = 1.0 + 0.05 * fbm3(ca * 3.0 + si, sa * 3.0, t * 4.0, 2)
                ring.append(bm.verts.new((ca * rx * j, -0.05 + sa * ry * j, zz)))
            disc_rings.append((t, ring))
        for ir in range(3):
            t0, r0 = disc_rings[ir]; t1, r1 = disc_rings[ir + 1]
            for isd in range(n_sides):
                is2 = (isd + 1) % n_sides
                f = bm.faces.new((r0[isd], r0[is2], r1[is2], r1[isd]))
                f.material_index = 1
                f.smooth = True

        v_rings = []
        for ir in range(n_rings + 1):
            t = ir / n_rings
            # Organic cinched vertebral body waist + flared irregular osteophyte rims
            waist = 0.86 + 0.24 * ((2.0 * t - 1.0) ** 2)
            ring = []
            for isd in range(n_sides):
                ang = (isd / n_sides) * math.tau
                ca, sa = math.cos(ang), math.sin(ang)
                rx = lerp(rxt, rxb, t) * waist
                ry = (ryf if sa < 0 else ryb) * lerp(1.0, 0.80, t) * waist
                # Asymmetric bony transverse wings jutting left/right mid-segment!
                asym = 1.0 + 0.14 * math.sin(si * 2.3 + (1.0 if ca > 0 else -1.0))
                wing = 1.0 + 0.34 * (ca ** 6) * math.sin(t * math.pi) * asym
                # Sharp dorsal spinous keel
                spine_crest = 0.105 * (max(0.0, sa) ** 5) * math.sin(t * math.pi) * (1.0 - 0.10 * si)
                v_dip = -0.036 * (max(0.0, -sa) ** 2) * (1.0 - 0.14 * si)
                knurl = 1.0 + 0.065 * fbm3(ca * 4.2 + si * 1.7, sa * 4.2, t * 5.0 + si, 3)
                ring.append(bm.verts.new((ca * rx * wing * knurl,
                                          -0.05 + (sa * ry + spine_crest) * knurl,
                                          lerp(zt, zb, t) + v_dip)))
            v_rings.append((t, ring))

        top_c = bm.verts.new((0.0, -0.05, zt + 0.01))
        bot_c = bm.verts.new((0.0, -0.05, zb - 0.015))
        for isd in range(n_sides):
            is2 = (isd + 1) % n_sides
            ft = bm.faces.new((top_c, v_rings[0][1][is2], v_rings[0][1][isd]))
            ft.material_index = 1; ft.smooth = True
            fb = bm.faces.new((bot_c, v_rings[-1][1][isd], v_rings[-1][1][is2]))
            fb.material_index = 0 if si == len(segs) - 1 else 1; fb.smooth = True

        for ir in range(n_rings):
            t0, r0 = v_rings[ir]; t1, r1 = v_rings[ir + 1]
            uv_y0 = lerp(0.92, 0.22, t0)
            uv_y1 = lerp(0.92, 0.22, t1)
            for isd in range(n_sides):
                is2 = (isd + 1) % n_sides
                f = bm.faces.new((r0[isd], r0[is2], r1[is2], r1[isd]))
                f.material_index = 0
                f.smooth = True
                u0, u1 = isd / n_sides, (isd + 1) / n_sides
                for lp, uv in zip(f.loops, [(u0, uv_y0), (u1, uv_y0), (u1, uv_y1), (u0, uv_y1)]):
                    lp[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_bone)
    me.materials.append(mat_flesh)
    return me, segs


def _build_tendril_tube_mesh(name, ctrl_pts, base_r, tip_r, mat_flesh, n_rings=24, n_sides=12, seed=1):
    pts = [Vector(p) for p in ctrl_pts]

    def eval_curve(t):
        u = 1.0 - t
        return (u ** 3) * pts[0] + 3 * (u ** 2) * t * pts[1] + 3 * u * (t ** 2) * pts[2] + (t ** 3) * pts[3]

    def eval_tan(t):
        u = 1.0 - t
        return (3 * (u ** 2) * (pts[1] - pts[0]) + 6 * u * t * (pts[2] - pts[1]) + 3 * (t ** 2) * (pts[3] - pts[2])).normalized()

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    for ir in range(n_rings + 1):
        t = ir / n_rings
        c = eval_curve(t)
        tan = eval_tan(t)
        ref = Vector((0, 1, 0)) if abs(tan.y) < 0.85 else Vector((1, 0, 0))
        n1 = (ref - tan * ref.dot(tan)).normalized()
        n2 = tan.cross(n1).normalized()

        root_flare = 1.0 + 0.44 * math.exp(-((t / 0.14) ** 2))
        nodule = 1.0 + 0.16 * math.sin(t * 20.0 + seed) * (1.0 - 0.5 * t)
        rad = lerp(base_r, tip_r, t ** 0.78) * root_flare * nodule

        ring = []
        for isd in range(n_sides):
            ang = (isd / n_sides) * math.tau
            ridge = 1.0 + 0.10 * math.cos(ang * 4.0 + t * 8.0 + seed)
            ring.append(bm.verts.new(c + (n1 * math.cos(ang) + n2 * math.sin(ang)) * (rad * ridge)))
        rings.append((t, ring))

    for ir in range(n_rings):
        t0, r0 = rings[ir]; t1, r1 = rings[ir + 1]
        for isd in range(n_sides):
            is2 = (isd + 1) % n_sides
            f = bm.faces.new((r0[isd], r0[is2], r1[is2], r1[isd]))
            f.material_index = 0; f.smooth = True
            u0, u1 = isd / n_sides, (isd + 1) / n_sides
            for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                lp[uv_layer].uv = uv

    tip_v = bm.verts.new(eval_curve(1.0) + eval_tan(1.0) * (tip_r * 1.4))
    for isd in range(n_sides):
        f = bm.faces.new((rings[-1][1][isd], rings[-1][1][(isd + 1) % n_sides], tip_v))
        f.material_index = 0; f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_flesh)
    return me, [eval_curve(k / 4.0) for k in range(5)]


def _build_phase2_split_core_meshes(prefix, mat_bone, mat_flesh, mat_cavity_dark):
    """
    V3.0 Properly Rigged Phase 2 Split Interior Core (4 clean meshes -> ZERO rib detachment when lobes open 40°!):
      1. BackWall (`Root`): watertight matte dark cavernous meat bridge (ZERO pole holes, ZERO moldy glare!)
      2. Ribs_L (`Lobe_L`): 5 chunky, organically curved gnarled bony claw-ribs (smooth 4-ring tapered tips!)
      3. Ribs_R (`Lobe_R`): 5 chunky, organically curved gnarled bony claw-ribs (follows Lobe_R rotation seamlessly!)
      4. ArterialTendons (Armature-skinned between Lobe_L/Lobe_R & Heart_Core -> stretches naturally!)
    """
    # A. Watertight Dark Cavernous Back-Wall Cradle
    bm_bw = bmesh.new()

    def bw_fn(th, ph):
        st, ct = math.sin(th), math.cos(th)
        cp, sp = math.cos(ph), math.sin(ph)
        n_cav = 0.065 * fbm3(cp * st * 4.5, sp * st * 4.5, ct * 4.5, 3)
        y_bowl = (sp * st * 0.30) + (0.24 * max(0.0, -sp) * st)
        return (cp * st * (0.68 + n_cav), 0.22 + y_bowl + n_cav, 0.04 + ct * (0.74 + n_cav))

    _add_welded_uv_sphere(bm_bw, 32, 26, bw_fn, mat_idx=0)
    bmesh.ops.recalc_face_normals(bm_bw, faces=bm_bw.faces)
    me_bw = bpy.data.meshes.new(f"{prefix}_CavityBackwall_Mesh")
    bm_bw.to_mesh(me_bw)
    bm_bw.free()
    me_bw.materials.append(mat_cavity_dark)

    def _add_curved_claw_rib(bm, uv_layer, p0, p1, p2, p3, r0, r1, mat_idx, cuff=True, seed=1):
        p0, p1, p2, p3 = map(Vector, (p0, p1, p2, p3))

        def bez(t):
            u = 1.0 - t
            return (u ** 3) * p0 + 3 * (u ** 2) * t * p1 + 3 * u * (t ** 2) * p2 + (t ** 3) * p3

        def tan(t):
            u = 1.0 - t
            return (3 * (u ** 2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t ** 2) * (p3 - p2)).normalized()

        # Higher resolution (22x18) + organic joint knuckle bulge + smooth 4-step rounded claw tip (ZERO popsicle pencil tips!)
        n_r, n_s = 22, 18
        ts = [ir / n_r for ir in range(n_r + 1)]
        rings = []
        for t in ts:
            c = bez(t)
            tg = tan(t)
            ref = Vector((0, 0, 1)) if abs(tg.z) < 0.85 else Vector((1, 0, 0))
            n1 = (ref - tg * ref.dot(tg)).normalized()
            n2 = tg.cross(n1).normalized()
            flare = (1.0 + 0.24 * math.exp(-((t / 0.16) ** 2))) if cuff else 1.0
            knuckle = 1.0 + (0.14 * math.exp(-((t - 0.42) / 0.11) ** 2) if cuff else 0.0)
            # Smooth elliptical tip taper over last 15% of length
            tip_taper = math.sqrt(max(0.06, 1.0 - ((t - 0.85) / 0.16) ** 2)) if t > 0.85 else 1.0
            rad = lerp(r0, r1, t ** 0.62) * flare * knuckle * tip_taper
            ring = []
            for isd in range(n_s):
                ang = (isd / n_s) * math.tau
                fl = 1.0 + 0.09 * math.cos(ang * 4.0 + seed) + 0.04 * math.sin(t * 11.0 + seed)
                ring.append(bm.verts.new(c + n1 * (math.cos(ang) * rad * 0.88 * fl) + n2 * (math.sin(ang) * rad * 1.16 * fl)))
            rings.append((t, ring))

        for ir in range(n_r):
            t0, rg0 = rings[ir]; t1, rg1 = rings[ir + 1]
            for isd in range(n_s):
                is2 = (isd + 1) % n_s
                f = bm.faces.new((rg0[isd], rg0[is2], rg1[is2], rg1[isd]))
                f.material_index = 1 if (cuff and ir <= 3) else mat_idx
                f.smooth = True
                u0, u1 = isd / n_s, (isd + 1) / n_s
                for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                    lp[uv_layer].uv = uv

        # Rounded dome tip cap
        tip_v = bm.verts.new(p3 + tan(1.0) * (r1 * 0.35))
        for isd in range(n_s):
            f = bm.faces.new((rings[-1][1][isd], rings[-1][1][(isd + 1) % n_s], tip_v))
            f.material_index = mat_idx; f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (isd / n_s, 1.0)

    # B. 10 Chunky Strongly-Curved Gnarled Ivory Claw-Ribs nestled cleanly INSIDE split brain rim (zero back poke-through!)
    rib_specs = [
        # (side, z_root, x_root, y_root, dx_tip, dz_tip, dy_fwd, r_base, r_tip)
        (-1.0,  0.46, -0.50, -0.26,  0.34, -0.20, -0.24, 0.068, 0.024),
        (-1.0,  0.18, -0.56, -0.34,  0.34, -0.07, -0.22, 0.066, 0.022),
        (-1.0, -0.09, -0.58, -0.36,  0.36,  0.02, -0.22, 0.072, 0.024),
        (-1.0, -0.34, -0.50, -0.32,  0.33,  0.14, -0.20, 0.068, 0.022),
        (-1.0, -0.52, -0.34, -0.26,  0.22,  0.22, -0.18, 0.062, 0.020),

        ( 1.0,  0.44,  0.50, -0.28, -0.34, -0.18, -0.24, 0.068, 0.024),
        ( 1.0,  0.15,  0.56, -0.34, -0.33, -0.06, -0.22, 0.066, 0.022),
        ( 1.0, -0.11,  0.58, -0.36, -0.35,  0.04, -0.22, 0.070, 0.024),
        ( 1.0, -0.36,  0.50, -0.32, -0.32,  0.16, -0.20, 0.068, 0.022),
        ( 1.0, -0.54,  0.33, -0.26, -0.21,  0.23, -0.18, 0.062, 0.020),
    ]

    me_ribs = {}
    for side_tag, side_val in [("L", -1.0), ("R", 1.0)]:
        bm_r = bmesh.new()
        uv_r = bm_r.loops.layers.uv.new("UVMap")
        for ri, (side, zr, xr, yr, dxt, dzt, dyf, rb, rt) in enumerate(rib_specs):
            if side != side_val:
                continue
            # Rooted cleanly inside thick split brain wall (not poking out the outer rear cortex!)
            p0 = (xr + side * 0.14, yr + 0.14, zr)
            p1 = (xr + side * 0.01, yr - 0.05, zr + dzt * 0.15)
            p2 = (xr + dxt * 0.65, yr + dyf * 1.44, zr + dzt * 0.45)
            p3 = (xr + dxt,        yr + dyf * 0.62, zr + dzt)
            _add_curved_claw_rib(bm_r, uv_r, p0, p1, p2, p3, rb, rt, mat_idx=0, cuff=True, seed=30 + ri)
        bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
        me_r = bpy.data.meshes.new(f"{prefix}_Ribs_{side_tag}_Mesh")
        bm_r.to_mesh(me_r)
        bm_r.free()
        me_r.materials.append(mat_bone)
        me_r.materials.append(mat_flesh)
        me_ribs[side_tag] = me_r

    # C. 8 Elastic Arterial Suspensory Tendon Cords (skinned between Lobe_L/Lobe_R/Root & Heart_Core!)
    bm_t = bmesh.new()
    uv_t = bm_t.loops.layers.uv.new("UVMap")
    tendon_specs = [
        ("Lobe_L", (-0.54, -0.06,  0.44), (-0.30, -0.14,  0.34), (-0.20, -0.20,  0.24)),
        ("Lobe_R", ( 0.54, -0.06,  0.42), ( 0.30, -0.14,  0.32), ( 0.20, -0.20,  0.22)),
        ("Lobe_L", (-0.58, -0.04,  0.02), (-0.34, -0.12,  0.00), (-0.23, -0.18, -0.02)),
        ("Lobe_R", ( 0.58, -0.04, -0.02), ( 0.34, -0.12, -0.04), ( 0.23, -0.18, -0.04)),
        ("Lobe_L", (-0.50, -0.06, -0.40), (-0.26, -0.14, -0.30), (-0.16, -0.20, -0.24)),
        ("Lobe_R", ( 0.50, -0.06, -0.42), ( 0.26, -0.14, -0.32), ( 0.15, -0.20, -0.26)),
        ("Root",   (-0.16,  0.02, -0.62), (-0.08, -0.10, -0.48), (-0.05, -0.18, -0.34)),
        ("Root",   ( 0.16,  0.02, -0.62), ( 0.08, -0.10, -0.48), ( 0.05, -0.18, -0.34)),
    ]
    tendon_meta = []
    for ti, (outer_bone, a, mid, b) in enumerate(tendon_specs):
        va, vm, vb = Vector(a), Vector(mid), Vector(b)
        v_start = len(bm_t.verts)
        _add_curved_claw_rib(bm_t, uv_t, va, va.lerp(vm, 0.65), vb.lerp(vm, 0.65), vb,
                             0.036, 0.024, mat_idx=0, cuff=False, seed=80 + ti)
        v_end = len(bm_t.verts)
        tendon_meta.append((outer_bone, va, vb, v_start, v_end))

    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    me_t = bpy.data.meshes.new(f"{prefix}_ArterialTendons_Mesh")
    bm_t.to_mesh(me_t)
    bm_t.free()
    me_t.materials.append(mat_flesh)
    return me_bw, me_ribs["L"], me_ribs["R"], me_t, tendon_meta


def _skin_tendons_to_armature(obj_t, arm_obj, tendon_meta):
    mod = obj_t.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj
    vgs = {bn: obj_t.vertex_groups.new(name=bn) for bn in ("Lobe_L", "Lobe_R", "Root", "Heart_Core")}
    verts = obj_t.data.vertices
    for outer_bone, va, vb, v_start, v_end in tendon_meta:
        ab = vb - va
        ab2 = max(1e-6, ab.length_squared)
        for vi in range(v_start, min(v_end, len(verts))):
            u = max(0.0, min(1.0, (verts[vi].co - va).dot(ab) / ab2))
            w_heart = smoothstep(0.15, 0.85, u)
            w_outer = 1.0 - w_heart
            if w_outer > 0.005:
                vgs[outer_bone].add([vi], w_outer, 'REPLACE')
            if w_heart > 0.005:
                vgs["Heart_Core"].add([vi], w_heart, 'REPLACE')


def _build_crimson_heart_mesh(name, mat_heart, mat_venacava, mat_eyelid):
    """
    V3.0 Watertight Sculpted Anatomical Crimson Heart:
      - Welded poles (0 open edges), high-relief branching coronary arteries & striated myocardial ridges
      - Corrugated muscular valve rings on Aortic Arch & purple-blue Superior Vena Cava (ZERO plastic straws!)
      - 64-segment smooth wrinkled almond eyelid hood (ZERO octagonal polygon faceting!)
    """
    bm = bmesh.new()
    eye_center = Vector((0.120, -0.280, 0.046))

    def heart_fn(th, ph):
        st, ct = math.sin(th), math.cos(th)
        cp, sp = math.cos(ph), math.sin(ph)
        taper_bot = 1.0 - 0.50 * (max(0.0, -ct) ** 1.45)
        left_lobe = 1.0 + 0.25 * math.exp(-((cp + 0.62) / 0.56) ** 2) * math.exp(-((ct - 0.14) / 0.62) ** 2)
        groove = -0.065 * math.exp(-((cp * st - 0.06 + ct * 0.28) / 0.14) ** 2) * max(0.0, -sp)
        # Bold sinuous raised branching coronary arteries + fine myocardial muscle fiber relief
        v_path1 = math.exp(-(((cp * st + 0.14) - 0.12 * math.sin(ct * 4.4)) / 0.038) ** 2) * max(0.0, -sp)
        v_path2 = math.exp(-(((cp * st + 0.29) + 0.10 * math.cos(ct * 5.2)) / 0.034) ** 2) * max(0.0, -sp) * smoothstep(-0.55, 0.25, ct)
        v_path3 = math.exp(-(((cp * st + 0.02) + 0.08 * math.sin(ct * 6.5)) / 0.028) ** 2) * max(0.0, -sp) * smoothstep(-0.20, 0.55, ct)
        coronary = 0.068 * max(v_path1, v_path2 * 0.85, v_path3 * 0.72)
        striation = 0.016 * math.sin((ct * 14.0 + cp * st * 6.0)) * max(0.0, -sp)
        n_m = 0.048 * fbm3(cp * st * 3.4, sp * st * 3.4, ct * 3.4, 3)

        rx = 0.355 * taper_bot * left_lobe * (1.0 + groove + coronary + striation + n_m)
        ry = 0.330 * taper_bot * (1.0 + 0.08 * left_lobe + groove + coronary + striation + n_m)
        rz = 0.435 * (1.0 + 0.04 * n_m)
        apex_x = -0.024 * (max(0.0, -ct) ** 1.6)
        p = Vector((cp * st * rx + apex_x, sp * st * ry, ct * rz))

        d_eye = math.hypot((p.x - eye_center.x) / 0.155, (p.z - eye_center.z) / 0.125)
        if p.y < -0.08 and d_eye < 1.30:
            recess = smoothstep(1.30, 0.55, d_eye) * 0.145
            p.y += recess
        return p

    _add_welded_uv_sphere(bm, 64, 52, heart_fn, mat_idx=0)

    def add_vessel(pts, r_start, r_end, mat_idx, hollow_tip=True, n_r=18, n_s=18):
        p0, p1, p2, p3 = map(Vector, pts)

        def bez(t):
            u = 1.0 - t
            return (u ** 3) * p0 + 3 * (u ** 2) * t * p1 + 3 * u * (t ** 2) * p2 + (t ** 3) * p3

        def tan(t):
            u = 1.0 - t
            return (3 * (u ** 2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t ** 2) * (p3 - p2)).normalized()

        rings = []
        for ir in range(n_r + 1):
            t = ir / n_r
            c = bez(t); tg = tan(t)
            ref = Vector((0, 1, 0)) if abs(tg.y) < 0.85 else Vector((1, 0, 0))
            n1 = (ref - tg * ref.dot(tg)).normalized()
            n2 = tg.cross(n1).normalized()
            # Organic corrugated vessel valve rings -> ZERO smooth plastic straw look!
            corrug = 1.0 + 0.065 * math.sin(t * 28.0)
            rad = lerp(r_start, r_end, t) * (1.0 + 0.20 * math.exp(-((t / 0.18) ** 2))) * corrug
            rings.append([bm.verts.new(c + (n1 * math.cos((isd / n_s) * math.tau)
                                            + n2 * math.sin((isd / n_s) * math.tau)) * rad
                                       * (1.0 + 0.06 * math.cos((isd / n_s) * math.tau * 5.0 + t * 6.0)))
                          for isd in range(n_s)])
        for ir in range(n_r):
            for isd in range(n_s):
                is2 = (isd + 1) % n_s
                f = bm.faces.new((rings[ir][isd], rings[ir][is2], rings[ir + 1][is2], rings[ir + 1][isd]))
                f.material_index = mat_idx; f.smooth = True
        if hollow_tip:
            tg = tan(1.0); c_tip = p3
            inner_r = [bm.verts.new(v.co.lerp(c_tip, 0.38) - tg * 0.025) for v in rings[-1]]
            deep_c = bm.verts.new(c_tip - tg * 0.08)
            for isd in range(n_s):
                is2 = (isd + 1) % n_s
                f1 = bm.faces.new((rings[-1][isd], rings[-1][is2], inner_r[is2], inner_r[isd]))
                f1.material_index = mat_idx; f1.smooth = True
                f2 = bm.faces.new((inner_r[isd], inner_r[is2], deep_c))
                f2.material_index = mat_idx; f2.smooth = True

    # Upper-Left Arterial Aortic Arch & Branch
    add_vessel([(-0.08, -0.02, 0.28), (-0.14, -0.06, 0.46), (-0.17, -0.02, 0.59), (-0.11, 0.08, 0.68)],
               0.092, 0.064, mat_idx=0, hollow_tip=True)
    add_vessel([(-0.13, -0.04, 0.42), (-0.23, -0.06, 0.54), (-0.27, 0.02, 0.61), (-0.23, 0.12, 0.67)],
               0.056, 0.038, mat_idx=0, hollow_tip=True)

    # Upper-Right ICONIC BLUE-PURPLE SUPERIOR VENA CAVA!
    add_vessel([(0.06, -0.04, 0.29), (0.10, -0.10, 0.44), (0.17, -0.06, 0.55), (0.21, 0.04, 0.65)],
               0.082, 0.062, mat_idx=1, hollow_tip=True)
    add_vessel([(0.12, -0.07, 0.44), (0.20, -0.05, 0.50), (0.27, 0.02, 0.54), (0.31, 0.10, 0.56)],
               0.046, 0.030, mat_idx=1, hollow_tip=True)

    # High-Res 64x8 Wrinkled Almond Eyelid Socket (silky curved rim, ZERO octagonal hard corners!)
    lid_u = 64
    eye_r = 0.130
    profile = [
        (1.72,  0.092, 0.15),
        (1.52,  0.045, 0.40),
        (1.34,  0.002, 0.72),
        (1.19, -0.044, 1.00),
        (1.08, -0.060, 0.82),
        (0.98, -0.056, 0.52),
        (0.90, -0.036, 0.22),
        (0.84,  0.038, 0.00),
    ]
    p_rings = []
    for iu in range(lid_u):
        phi = (iu / lid_u) * math.tau
        cp, sp = math.cos(phi), math.sin(phi)
        almond_x = 1.24
        almond_z = 0.88 - 0.15 * (cp * cp)
        wrink = 0.06 * math.sin(phi * 11.0) + 0.038 * math.cos(phi * 17.0)
        ring = []
        for rm, fy, ww in profile:
            px = eye_center.x + cp * eye_r * (rm + ww * wrink * 0.48) * almond_x
            pz = eye_center.z + sp * eye_r * (rm + ww * wrink * 0.48) * almond_z
            py = eye_center.y + fy - eye_r * (0.040 * ww * wrink)
            ring.append(bm.verts.new((px, py, pz)))
        p_rings.append(ring)

    for iu in range(lid_u):
        ra = p_rings[iu]
        rb = p_rings[(iu + 1) % lid_u]
        for ip in range(len(profile) - 1):
            f = bm.faces.new((ra[ip], rb[ip], rb[ip + 1], ra[ip + 1]))
            f.material_index = 0 if ip < 3 else 2
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_heart)
    me.materials.append(mat_venacava)
    me.materials.append(mat_eyelid)
    return me, eye_center


# ==============================================================================
# 5. DUAL-LAYER EYEBALL & UPGRADED HIGH-RES CREEPER OPTIC SHEATH
# ==============================================================================

def _build_dual_layer_eyeball_meshes(prefix, radius, iris_theta, mat_eye, mat_pupil, mat_cornea):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_u, n_v = 56, 38
    pupil_theta = iris_theta * 0.34

    rings = []
    for iv in range(1, n_v):
        t = iv / n_v
        th = t * math.pi
        st, ct = math.sin(th), math.cos(th)
        ang_from_front = math.pi - th

        if ang_from_front < pupil_theta:
            p_t = ang_from_front / max(1e-5, pupil_theta)
            r_xy = math.sin(ang_from_front) * radius
            y_pos = (-math.cos(iris_theta) + 0.14 - 0.04 * (p_t ** 2)) * radius
            mat_i = 1
        elif ang_from_front < iris_theta:
            i_t = (ang_from_front - pupil_theta) / max(1e-5, iris_theta - pupil_theta)
            r_xy = math.sin(ang_from_front) * radius
            y_limbus = -math.cos(iris_theta) * radius
            y_pupil = (-math.cos(iris_theta) + 0.10) * radius
            y_pos = lerp(y_pupil, y_limbus, smoothstep(0.0, 1.0, i_t))
            mat_i = 0
        else:
            r_xy = st * radius
            y_pos = ct * radius
            mat_i = 0

        ring = [bm.verts.new((math.cos((iu / n_u) * math.tau) * r_xy, y_pos,
                              math.sin((iu / n_u) * math.tau) * r_xy)) for iu in range(n_u)]
        rings.append((t, mat_i, ring))

    v_back = bm.verts.new((0.0, radius, 0.0))
    v_front = bm.verts.new((0.0, (-math.cos(iris_theta) + 0.15) * radius, 0.0))

    t0, _, r0 = rings[0]
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        f = bm.faces.new((v_back, r0[iu2], r0[iu]))
        f.material_index = 0; f.smooth = True
        for lp, uv in zip(f.loops, [((iu + 0.5) / n_u, 0.0), (iu2 / n_u, t0), (iu / n_u, t0)]):
            lp[uv_layer].uv = uv

    for ir in range(len(rings) - 1):
        t0, m0, r0 = rings[ir]; t1, m1, r1 = rings[ir + 1]
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            f = bm.faces.new((r0[iu], r0[iu2], r1[iu2], r1[iu]))
            f.material_index = 1 if (m0 == 1 and m1 == 1) else 0
            f.smooth = True
            u0, u1 = iu / n_u, (iu + 1) / n_u
            for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                lp[uv_layer].uv = uv

    tl, _, rl = rings[-1]
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        f = bm.faces.new((rl[iu], rl[iu2], v_front))
        f.material_index = 1; f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (iu / n_u, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_inner = bpy.data.meshes.new(f"{prefix}_InnerEye_Mesh")
    bm.to_mesh(me_inner)
    bm.free()
    me_inner.materials.append(mat_eye)
    me_inner.materials.append(mat_pupil)

    # Smooth Refractive Cornea Dome
    bm_c = bmesh.new()
    cn_u, cn_v = 44, 16
    max_ang = iris_theta * 1.18
    c_tip = bm_c.verts.new((0.0, -radius * 1.042, 0.0))
    c_rings = []
    for iv in range(1, cn_v + 1):
        f_t = iv / cn_v
        ang = f_t * max_ang
        bulge = 1.010 + 0.032 * (math.cos(f_t * math.pi * 0.5) ** 1.6)
        r_xy = math.sin(ang) * radius * bulge
        y_pos = -math.cos(ang) * radius * bulge
        c_rings.append([bm_c.verts.new((math.cos((iu / cn_u) * math.tau) * r_xy, y_pos,
                                        math.sin((iu / cn_u) * math.tau) * r_xy)) for iu in range(cn_u)])

    for iu in range(cn_u):
        iu2 = (iu + 1) % cn_u
        bm_c.faces.new((c_tip, c_rings[0][iu], c_rings[0][iu2])).smooth = True
    for iv in range(len(c_rings) - 1):
        for iu in range(cn_u):
            iu2 = (iu + 1) % cn_u
            bm_c.faces.new((c_rings[iv][iu], c_rings[iv + 1][iu], c_rings[iv + 1][iu2], c_rings[iv][iu2])).smooth = True

    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    me_cornea = bpy.data.meshes.new(f"{prefix}_Cornea_Mesh")
    bm_c.to_mesh(me_cornea)
    bm_c.free()
    me_cornea.materials.append(mat_cornea)
    return me_inner, me_cornea


def _build_creeper_rear_sheath_mesh(name, radius, mat_sheath):
    """
    V3.0 High-Res Organic Torn Creeper Rear Optic Tissue Sheath (`84 x 24`):
      - Multi-harmonic irregular torn flesh flaps (ZERO symmetric 8-lobe cookie-cutter starfish cap!)
      - Sculpted fleshy root collars smoothly fusing 6 high-res curled nerve tendrils with smooth rounded tips!
    """
    bm = bmesh.new()
    n_u, n_v = 84, 24

    v_pole = bm.verts.new((0.0, radius * 1.08, 0.0))
    rings = []
    for iv in range(1, n_v + 1):
        tv = iv / n_v
        ring = []
        for iu in range(n_u):
            phi = (iu / n_u) * math.tau
            cp, sp = math.cos(phi), math.sin(phi)
            # Multi-harmonic irregular torn organic tissue border matching 2K sclera bruise mask!
            org_edge = (0.14 * math.cos(phi * 3.0 + 0.4)
                        + 0.11 * math.sin(phi * 5.0 - 0.9)
                        + 0.08 * math.cos(phi * 7.0 + 1.7)
                        + 0.05 * math.sin(phi * 11.0 - 0.3))
            org_j = 0.050 * fbm3(cp * 4.0, sp * 4.0, tv * 3.0, 3)
            th_edge = 1.06 + org_edge + org_j
            th = tv * th_edge
            # Natural muscle fold thickness tapering smoothly into sclera
            fold_bump = 0.018 * math.sin(phi * 9.0 + tv * 5.0) * math.sin(tv * math.pi)
            thick = 1.072 - 0.058 * (tv ** 2.0) + fold_bump
            if iv == n_v:
                thick = 0.996  # Tuck leading millimeter cleanly inside sclera -> ZERO floating hard edge!
            r_eff = radius * thick
            ring.append(bm.verts.new((cp * math.sin(th) * r_eff, math.cos(th) * r_eff, sp * math.sin(th) * r_eff)))
        rings.append(ring)

    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        bm.faces.new((v_pole, rings[0][iu2], rings[0][iu])).smooth = True
    for iv in range(len(rings) - 1):
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            bm.faces.new((rings[iv][iu], rings[iv][iu2], rings[iv + 1][iu2], rings[iv + 1][iu])).smooth = True

    # 6 Organically Curled, High-Res Torn Optic Nerve & Capillary Tendrils with wide fused root skirts!
    nerve_specs = [
        (( 0.00, radius * 0.92,  0.00), ( 0.03, radius + 0.09, -0.02), (-0.04, radius + 0.19, -0.07), ( 0.02, radius + 0.28, -0.11), 0.042, 0.007, 1),
        ((-0.06, radius * 0.90,  0.05), (-0.11, radius + 0.07,  0.08), (-0.08, radius + 0.15,  0.03), (-0.14, radius + 0.21,  0.00), 0.024, 0.005, 2),
        (( 0.07, radius * 0.90,  0.04), ( 0.12, radius + 0.08,  0.07), ( 0.09, radius + 0.14,  0.10), ( 0.13, radius + 0.20,  0.05), 0.022, 0.005, 3),
        ((-0.05, radius * 0.90, -0.06), (-0.09, radius + 0.07, -0.09), (-0.13, radius + 0.14, -0.06), (-0.10, radius + 0.22, -0.12), 0.025, 0.005, 4),
        (( 0.06, radius * 0.90, -0.05), ( 0.10, radius + 0.06, -0.09), ( 0.07, radius + 0.13, -0.12), ( 0.12, radius + 0.19, -0.15), 0.020, 0.004, 5),
        (( 0.01, radius * 0.91,  0.08), (-0.03, radius + 0.06,  0.11), ( 0.04, radius + 0.12,  0.12), ( 0.01, radius + 0.17,  0.08), 0.018, 0.004, 6),
    ]
    for p0, p1, p2, p3, r0, r1, sd in nerve_specs:
        p0, p1, p2, p3 = map(Vector, (p0, p1, p2, p3))

        def bez(t):
            u = 1.0 - t
            return (u ** 3) * p0 + 3 * (u ** 2) * t * p1 + 3 * u * (t ** 2) * p2 + (t ** 3) * p3

        def tan(t):
            u = 1.0 - t
            return (3 * (u ** 2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t ** 2) * (p3 - p2)).normalized()

        nr, ns = 20, 14
        trings = []
        for ir in range(nr + 1):
            t = ir / nr
            c = bez(t); tg = tan(t)
            ref = Vector((0, 0, 1)) if abs(tg.z) < 0.85 else Vector((1, 0, 0))
            n1 = (ref - tg * ref.dot(tg)).normalized()
            n2 = tg.cross(n1).normalized()
            nod = 1.0 + 0.12 * math.sin(t * 16.0 + sd)
            # Smooth organic root blend fusing into rear sheath + smooth rounded tip!
            root_skirt = 1.0 + 0.42 * math.exp(-((t / 0.22) ** 2))
            tip_round = math.sqrt(max(0.08, 1.0 - ((t - 0.86) / 0.15) ** 2)) if t > 0.86 else 1.0
            rad = lerp(r0, r1, t ** 0.72) * root_skirt * nod * tip_round
            trings.append([bm.verts.new(c + (n1 * math.cos((isd / ns) * math.tau)
                                             + n2 * math.sin((isd / ns) * math.tau)) * rad) for isd in range(ns)])
        for ir in range(nr):
            for isd in range(ns):
                is2 = (isd + 1) % ns
                bm.faces.new((trings[ir][isd], trings[ir][is2], trings[ir + 1][is2], trings[ir + 1][isd])).smooth = True
        tip = bm.verts.new(p3 + tan(1.0) * (r1 * 0.40))
        for isd in range(ns):
            bm.faces.new((trings[-1][isd], trings[-1][(isd + 1) % ns], tip)).smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_sheath)
    return me


# ==============================================================================
# 6. REUSABLE ASSET FACTORIES (CREEPER, PHASE 1 BRAIN, PHASE 2 BRAIN, SWARM)
# ==============================================================================

def create_creeper_shared_assets(radius=0.21):
    iris_theta = math.radians(34.5)  # Wide glaring golden-amber iris strictly matching `Creeper.png`!
    mat_eye = make_boc_golden_eye_mat("BoC_Creeper_Eye_Mat", radius=radius, iris_theta=iris_theta,
                                      glow_name="Creeper_Eye_Glow", glow_init=0.35, sss_scale=0.028)
    mat_pupil = make_boc_pupil_abyss_mat()
    mat_cornea = make_boc_cornea_glass_mat()
    mat_sheath = make_boc_arterial_flesh_mat("BoC_Creeper_Sheath_Mat",
                                             base_dark="#1B0204", base_mid="#58080E", base_hi="#8C1820", sss_wt=0.14)

    me_inner, me_cornea = _build_dual_layer_eyeball_meshes("Creeper", radius, iris_theta, mat_eye, mat_pupil, mat_cornea)
    me_sheath = _build_creeper_rear_sheath_mesh("Creeper_OpticSheath_Mesh", radius, mat_sheath)
    return {
        "radius": radius,
        "inner_mesh": me_inner,
        "cornea_mesh": me_cornea,
        "sheath_mesh": me_sheath,
    }


def build_creeper_v1(name, col, shared_assets=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0,
                     look_target=None, animate_hover=False, phase_off=0.0):
    if shared_assets is None:
        shared_assets = create_creeper_shared_assets()

    root = bpy.data.objects.new(f"{name}_Root", None)
    root.empty_display_type = 'SPHERE'
    root.empty_display_size = shared_assets["radius"] * 0.6
    root.location = location
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)
    col.objects.link(root)

    body = bpy.data.objects.new(f"{name}_EyeRig", None)
    body.parent = root
    body.empty_display_size = 0.08
    col.objects.link(body)

    for tag, mkey in [("InnerEye", "inner_mesh"), ("Cornea", "cornea_mesh"), ("OpticSheath", "sheath_mesh")]:
        o = bpy.data.objects.new(f"{name}_{tag}", shared_assets[mkey])
        o.parent = body
        col.objects.link(o)

    if look_target is not None:
        con = body.constraints.new('TRACK_TO')
        con.target = look_target
        con.track_axis = 'TRACK_NEGATIVE_Y'
        con.up_axis = 'UP_Z'

    if animate_hover:
        for fr in list(range(1, 181, 15)) + [181]:
            t = (fr - 1) / 180.0 * math.tau + phase_off
            body.location = (0.018 * math.sin(t * 2.0), 0.015 * math.cos(t * 3.0), 0.032 * math.sin(t))
            body.keyframe_insert(data_path="location", frame=fr)
            if look_target is None:
                body.rotation_euler = (math.radians(5.0 * math.sin(t * 2.0)),
                                       math.radians(4.0 * math.cos(t)),
                                       math.radians(8.0 * math.sin(t * 1.5)))
                body.keyframe_insert(data_path="rotation_euler", frame=fr)
    return root


def _skin_tendril_to_armature(obj_t, arm_obj, bone_names, bone_pts):
    mod = obj_t.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj
    vgs = [obj_t.vertex_groups.new(name=bn) for bn in bone_names]
    for v in obj_t.data.vertices:
        best_d2 = 1e9; best_s = 0.0
        for i in range(len(bone_names)):
            a, b = bone_pts[i], bone_pts[i + 1]
            ab = b - a
            u = max(0.0, min(1.0, (v.co - a).dot(ab) / max(1e-6, ab.length_squared)))
            d2 = (v.co - (a + ab * u)).length_squared
            if d2 < best_d2:
                best_d2 = d2; best_s = i + u
        ws = [math.exp(-((best_s - (i + 0.5)) / 0.72) ** 2) for i in range(len(bone_names))]
        wsum = sum(ws) + 1e-6
        for i, w in enumerate(ws):
            if w / wsum > 0.01:
                vgs[i].add([v.index], w / wsum, 'REPLACE')


def _skin_spine_to_armature(obj_sp, arm_obj, spine_bones, segs):
    mod = obj_sp.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj
    vgs = [obj_sp.vertex_groups.new(name=bn) for bn in spine_bones]
    z_mids = [0.5 * (zt + zb) for (zt, zb, *_) in segs]
    for v in obj_sp.data.vertices:
        ws = [math.exp(-((v.co.z - zm) / 0.14) ** 2) for zm in z_mids]
        wsum = sum(ws) + 1e-6
        for i, w in enumerate(ws):
            if w / wsum > 0.01:
                vgs[i].add([v.index], w / wsum, 'REPLACE')


def _build_boc_boss_common(name, col, phase=1, location=(0, 0, 1.98), rotation=(0, 0, 0), scale=1.0,
                           eye_target=None, animate=True):
    mat_cortex = make_boc_cortex_mat()
    mat_flesh = make_boc_arterial_flesh_mat("BoC_ArterialFlesh_Mat",
                                            base_dark="#210305", base_mid="#740D14", base_hi="#AD242B", sss_wt=0.18)
    mat_pons = make_boc_arterial_flesh_mat("BoC_PonsPink_Mat",
                                           base_dark="#36080E", base_mid="#853038", base_hi="#B56A6E", sss_wt=0.22)
    mat_bone = make_boc_bone_mat()

    arm_data = bpy.data.armatures.new(f"{name}_ArmatureData")
    arm_data.display_type = 'STICK'
    arm_obj = bpy.data.objects.new(f"{name}_Rig", arm_data)
    arm_obj.location = location
    arm_obj.rotation_euler = rotation
    arm_obj.scale = (scale, scale, scale)
    col.objects.link(arm_obj)

    tendril_defs = [
        ("Tendril_FL_Inner", [(-0.28, -0.06, -0.82), (-0.42, -0.10, -1.20), (-0.32, -0.06, -1.58), (-0.48, -0.12, -1.82)], 0.082, 0.018, 11),
        ("Tendril_FL_Outer", [(-0.42, -0.02, -0.78), (-0.70, -0.06, -1.00), (-0.98, -0.08, -1.18), (-1.08, -0.14, -0.98)], 0.064, 0.015, 12),
        ("Tendril_FR_Inner", [( 0.28, -0.06, -0.82), ( 0.44, -0.10, -1.22), ( 0.36, -0.05, -1.60), ( 0.54, -0.10, -1.81)], 0.082, 0.018, 13),
        ("Tendril_FR_Outer", [( 0.42, -0.02, -0.78), ( 0.72, -0.06, -0.96), ( 0.98, -0.08, -1.12), ( 1.06, -0.12, -1.28)], 0.064, 0.015, 14),
        ("Tendril_RL_1",     [(-0.24,  0.22, -0.84), (-0.42,  0.34, -1.18), (-0.48,  0.40, -1.48), (-0.36,  0.36, -1.68)], 0.056, 0.014, 15),
        ("Tendril_RL_2",     [(-0.46,  0.26, -0.80), (-0.68,  0.38, -1.04), (-0.78,  0.46, -1.26), (-0.84,  0.42, -1.42)], 0.048, 0.012, 16),
        ("Tendril_RR_1",     [( 0.24,  0.22, -0.84), ( 0.42,  0.34, -1.18), ( 0.46,  0.40, -1.48), ( 0.34,  0.36, -1.66)], 0.056, 0.014, 17),
        ("Tendril_RR_2",     [( 0.46,  0.26, -0.80), ( 0.68,  0.38, -1.04), ( 0.78,  0.46, -1.24), ( 0.86,  0.42, -1.40)], 0.048, 0.012, 18),
    ]

    print(f"    Sculpting {name} Turing-morphogenesis cerebral hemispheres (Phase {phase}, 40,962 verts/lobe)...")
    # Unified Turing seeds (101 / 109) across P1 & P2 so P1 -> P2 split NEVER swaps brain pattern!
    me_lobe_L = _build_cerebral_hemisphere_mesh(f"{name}_Lobe_L_Mesh", side=-1.0, phase=phase, mat=mat_cortex, seed=101)
    me_lobe_R = _build_cerebral_hemisphere_mesh(f"{name}_Lobe_R_Mesh", side=+1.0, phase=phase, mat=mat_cortex, seed=109)
    me_stem = _build_cerebellum_and_pons_mesh(f"{name}_CerebellumPons_Mesh", mat_pons, mat_flesh)
    me_spine, spine_segs = _build_vertebral_spine_mesh(f"{name}_VertebralSpine_Mesh", mat_bone, mat_flesh)

    tendril_meshes = []
    for tag, cpts, r0, r1, sd in tendril_defs:
        me_t, bpts = _build_tendril_tube_mesh(f"{name}_{tag}_Mesh", cpts, r0, r1, mat_flesh, seed=sd)
        tendril_meshes.append((tag, me_t, bpts))

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    b_root = eb.new("Root"); b_root.head = (0, 0, 0); b_root.tail = (0, 0, 0.45)
    b_lobe_l = eb.new("Lobe_L"); b_lobe_l.head = (-0.18, 0.52, 0.0); b_lobe_l.tail = (-0.85, -0.10, 0.0); b_lobe_l.parent = b_root
    b_lobe_r = eb.new("Lobe_R"); b_lobe_r.head = ( 0.18, 0.52, 0.0); b_lobe_r.tail = ( 0.85, -0.10, 0.0); b_lobe_r.parent = b_root

    spine_bones = []
    prev_b = b_root
    for si, (zt, zb, *_) in enumerate(spine_segs):
        bn = f"Spine_{si + 1:02d}"
        sb = eb.new(bn); sb.head = (0.0, -0.05, zt); sb.tail = (0.0, -0.05, zb)
        sb.parent = prev_b; sb.use_connect = (si > 0)
        spine_bones.append(bn); prev_b = sb

    tendril_bone_chains = {}
    for tag, _, bpts in tendril_meshes:
        chain = []; p_b = b_root
        for bi in range(4):
            bn = f"{tag}_{bi:02d}"
            tb = eb.new(bn); tb.head = bpts[bi]; tb.tail = bpts[bi + 1]
            tb.parent = p_b; tb.use_connect = (bi > 0)
            chain.append(bn); p_b = tb
        tendril_bone_chains[tag] = chain

    if phase == 2:
        b_heart = eb.new("Heart_Core"); b_heart.head = (0.0, -0.24, 0.04); b_heart.tail = (0.0, -0.24, 0.42); b_heart.parent = b_root
        b_eye = eb.new("Heart_Eye")
        b_eye.head = Vector((0.0, -0.24, 0.04)) + Vector((0.125, -0.295, 0.048))
        b_eye.tail = b_eye.head + Vector((0.0, -0.22, 0.0))
        b_eye.parent = b_heart

    bpy.ops.object.mode_set(mode='OBJECT')

    def attach_to_bone(mesh_data, obj_name, bone_name, loc=(0, 0, 0)):
        obj = bpy.data.objects.new(obj_name, mesh_data)
        obj.parent = arm_obj; obj.parent_type = 'BONE'; obj.parent_bone = bone_name
        bone = arm_data.bones[bone_name]
        obj.matrix_parent_inverse = (Matrix.Translation(bone.tail_local) @ bone.matrix_local.to_3x3().to_4x4()).inverted()
        obj.location = loc
        col.objects.link(obj)
        return obj

    attach_to_bone(me_lobe_L, f"{name}_Hemisphere_L", "Lobe_L")
    attach_to_bone(me_lobe_R, f"{name}_Hemisphere_R", "Lobe_R")
    attach_to_bone(me_stem, f"{name}_CerebellumPons", "Root")

    obj_spine = bpy.data.objects.new(f"{name}_VertebralSpine", me_spine)
    obj_spine.parent = arm_obj; col.objects.link(obj_spine)
    _skin_spine_to_armature(obj_spine, arm_obj, spine_bones, spine_segs)

    for tag, me_t, bpts in tendril_meshes:
        obj_t = bpy.data.objects.new(f"{name}_{tag}", me_t)
        obj_t.parent = arm_obj; col.objects.link(obj_t)
        _skin_tendril_to_armature(obj_t, arm_obj, tendril_bone_chains[tag], bpts)

    if phase == 2:
        mat_heart = make_boc_arterial_flesh_mat("BoC_CrimsonHeart_Mat",
                                                base_dark="#140203", base_mid="#58080F", base_hi="#8A161E",
                                                sss_wt=0.14, glow_init=0.06, rough_min=0.32, rough_max=0.58)
        mat_cavity_dark = make_boc_arterial_flesh_mat("BoC_CavityDarkMeat_Mat",
                                                      base_dark="#070101", base_mid="#1E0305", base_hi="#3A070C",
                                                      sss_wt=0.04, rough_min=0.52, rough_max=0.78)
        mat_vena = make_boc_venacava_mat()
        mat_lid = make_boc_arterial_flesh_mat("BoC_HeartEyelid_Mat",
                                              base_dark="#160203", base_mid="#4A070D", base_hi="#74131B",
                                              sss_wt=0.12, rough_min=0.32, rough_max=0.56)

        me_bw, me_ribs_l, me_ribs_r, me_tendons, tendon_meta = _build_phase2_split_core_meshes(
            name, mat_bone, mat_flesh, mat_cavity_dark
        )
        attach_to_bone(me_bw,     f"{name}_CavityBackwall", "Root")
        attach_to_bone(me_ribs_l, f"{name}_Ribs_L",         "Lobe_L")
        attach_to_bone(me_ribs_r, f"{name}_Ribs_R",         "Lobe_R")

        obj_td = bpy.data.objects.new(f"{name}_ArterialTendons", me_tendons)
        obj_td.parent = arm_obj; col.objects.link(obj_td)
        _skin_tendons_to_armature(obj_td, arm_obj, tendon_meta)

        me_heart, heart_eye_pt = _build_crimson_heart_mesh(f"{name}_CrimsonHeart_Mesh", mat_heart, mat_vena, mat_lid)
        heart_origin = (0.0, -0.22, 0.04)
        attach_to_bone(me_heart, f"{name}_CrimsonHeart", "Heart_Core", loc=heart_origin)

        he_rad = 0.128
        he_iris_theta = math.radians(38.0)
        mat_heye = make_boc_golden_eye_mat("BoC_HeartEye_Mat", radius=he_rad, iris_theta=he_iris_theta,
                                           glow_name="Heart_Eye_Glow", glow_init=0.45, sss_scale=0.022)
        me_he_in, me_he_cor = _build_dual_layer_eyeball_meshes(
            f"{name}_HeartEye", he_rad, he_iris_theta, mat_heye, make_boc_pupil_abyss_mat(), make_boc_cornea_glass_mat()
        )
        eye_world_local = Vector(heart_origin) + heart_eye_pt + Vector((0.0, 0.018, 0.0))
        attach_to_bone(me_he_in, f"{name}_HeartEye_Inner", "Heart_Eye", loc=eye_world_local)
        attach_to_bone(me_he_cor, f"{name}_HeartEye_Cornea", "Heart_Eye", loc=eye_world_local)

        if eye_target is not None:
            pb_eye = arm_obj.pose.bones["Heart_Eye"]
            con = pb_eye.constraints.new('DAMPED_TRACK')
            con.target = eye_target
            con.track_axis = 'TRACK_Y'
            con.influence = 0.85

    if animate:
        pb = arm_obj.pose.bones
        for fr in list(range(1, 181, 6)) + [181]:
            cyc = ((fr - 1) / 180.0) * math.tau
            pb["Root"].location = (0.04 * math.sin(cyc), 0.02 * math.cos(cyc * 2.0), 0.10 * math.sin(cyc * 2.0))
            pb["Root"].rotation_mode = 'XYZ'
            pb["Root"].rotation_euler = (math.radians(2.6 * math.sin(cyc * 2.0)),
                                         math.radians(2.2 * math.sin(cyc)),
                                         math.radians(3.2 * math.cos(cyc)))
            pb["Root"].keyframe_insert(data_path="location", frame=fr)
            pb["Root"].keyframe_insert(data_path="rotation_euler", frame=fr)

            breath = 0.026 * math.sin(cyc * 3.0) if phase == 1 else 0.040 * math.sin(cyc * 4.0)
            pry_deg = 1.2 * math.sin(cyc * 3.0) if phase == 1 else 4.2 * math.sin(cyc * 4.0)
            for side, bn in [(-1.0, "Lobe_L"), (1.0, "Lobe_R")]:
                pb[bn].rotation_mode = 'XYZ'
                pb[bn].scale = (1.0 + breath, 1.0 + breath * 0.8, 1.0 + breath)
                pb[bn].rotation_euler = (0.0, 0.0, math.radians(side * pry_deg))
                pb[bn].keyframe_insert(data_path="scale", frame=fr)
                pb[bn].keyframe_insert(data_path="rotation_euler", frame=fr)

            for si, sbn in enumerate(spine_bones):
                pb[sbn].rotation_mode = 'XYZ'
                lag = si * 0.55
                pb[sbn].rotation_euler = (math.radians((3.5 + si * 1.4) * math.sin(cyc * 2.0 - lag)),
                                          math.radians((4.2 + si * 1.6) * math.cos(cyc * 2.0 - lag)), 0.0)
                pb[sbn].keyframe_insert(data_path="rotation_euler", frame=fr)

            for ti, (tag, chain) in enumerate(tendril_bone_chains.items()):
                ph0 = ti * 0.95
                amp_mult = 1.0 if phase == 1 else 1.45
                for bi, tbn in enumerate(chain):
                    pb[tbn].rotation_mode = 'XYZ'
                    pb[tbn].rotation_euler = (math.radians((6.0 + bi * 5.5) * amp_mult * math.sin(cyc * 3.0 - bi * 0.75 + ph0)),
                                              0.0,
                                              math.radians((5.0 + bi * 4.5) * amp_mult * math.cos(cyc * 2.0 - bi * 0.65 + ph0)))
                    pb[tbn].keyframe_insert(data_path="rotation_euler", frame=fr)

            if phase == 2:
                beat_ph = ((fr - 1) % 36) / 36.0
                lub = math.exp(-((beat_ph - 0.14) / 0.065) ** 2) * 0.105
                dub = math.exp(-((beat_ph - 0.30) / 0.055) ** 2) * 0.065
                hs = 1.0 + lub + dub
                pb["Heart_Core"].scale = (hs, hs * 1.02, hs)
                pb["Heart_Core"].keyframe_insert(data_path="scale", frame=fr)

    return arm_obj


def build_boc_phase1_v1(name="BoC_Phase1", col=None, location=(0, 0, 1.98), rotation=(0, 0, 0),
                        scale=1.0, animate=True):
    if col is None:
        col = bpy.context.scene.collection
    return _build_boc_boss_common(name, col, phase=1, location=location, rotation=rotation,
                                  scale=scale, eye_target=None, animate=animate)


def build_boc_phase2_v1(name="BoC_Phase2", col=None, location=(0, 0, 1.98), rotation=(0, 0, 0),
                        scale=1.0, eye_target=None, animate=True):
    if col is None:
        col = bpy.context.scene.collection
    return _build_boc_boss_common(name, col, phase=2, location=location, rotation=rotation,
                                  scale=scale, eye_target=eye_target, animate=animate)


def spawn_creeper_swarm(name, center, col, shared_assets=None, count=20, look_target=None, seed=303):
    if shared_assets is None:
        shared_assets = create_creeper_shared_assets()

    rng = random.Random(seed)
    swarm_root = bpy.data.objects.new(f"{name}_SwarmRoot", None)
    swarm_root.location = center
    col.objects.link(swarm_root)

    creepers = []
    for i in range(count):
        az0 = (i / count) * math.tau + rng.uniform(-0.18, 0.18)
        el0 = rng.uniform(-0.62, 0.72)
        rad_xy = rng.uniform(1.85, 2.85)
        rad_z = rng.uniform(1.15, 1.75)
        tilt_x = rng.uniform(-0.45, 0.45)
        dir_sign = 1.0 if (i % 2 == 0) else -1.0
        sc = rng.uniform(0.86, 1.16)

        cr = build_creeper_v1(
            f"{name}_Creeper_{i + 1:02d}", col, shared_assets=shared_assets,
            scale=sc, look_target=look_target, animate_hover=False
        )
        cr.parent = swarm_root

        for fr in list(range(1, 181, 10)) + [181]:
            t = ((fr - 1) / 180.0) * math.tau
            ang = az0 + dir_sign * t
            x = math.cos(ang) * rad_xy
            y = math.sin(ang) * rad_xy * 0.85
            z = math.sin(el0 + t * 2.0 + i * 0.4) * rad_z * 0.55 + y * tilt_x + 0.15
            z = max(-center[2] + 0.42, z)
            cr.location = (x, y, z)
            cr.keyframe_insert(data_path="location", frame=fr)
        creepers.append(cr)

    print(f"  [BOC SWARM] Spawned {count} animated orbiting Creepers around {center}")
    return swarm_root, creepers


# ==============================================================================
# 7. ISOLATED 2-BAY SHOWCASE STUDIO (`boc_showcase.blend`) + 6-VIEW VERIFICATION
# ==============================================================================

def build_showcase_studio(scene, col_stage):
    world = bpy.data.worlds.new("BoC_StudioWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = hex_rgba("#0E1117")
        bg.inputs[1].default_value = 0.35

    bpy.ops.mesh.primitive_plane_add(size=200.0, location=(14.0, 2.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_DarkSlateFloor_Mat")
    bsdf = get_bsdf(fmat.node_tree)
    bsdf.inputs["Base Color"].default_value = hex_rgba("#14171E")
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.10
    fl.data.materials.append(fmat)
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    col_stage.objects.link(fl)

    def add_light(name, ltype, loc, rot_deg, energy, size=5.0, color=(1, 1, 1)):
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

    # Bay 1 (X in [-5..+9], Y = -12m): Rich dark-horror studio lighting (dramatic crevice modeling, off-axis cavity fill -> ZERO cataract dot!)
    add_light("Bay1_Key_Left",      'AREA', (-5.8, -18.5, 5.8), (52, 0, -34), 1750.0, size=6.0, color=(1.0, 0.94, 0.90))
    add_light("Bay1_Fill_Cool",     'AREA', ( 8.8, -17.8, 3.8), (64, 0,  46),  520.0, size=7.5, color=(0.72, 0.82, 1.0))
    add_light("Bay1_Rim_Back",      'AREA', ( 1.2,  -5.2, 5.2), (56, 0, 180), 1950.0, size=9.5, color=(1.0, 0.84, 0.78))
    # Angled 36 deg off-axis from Heart Eye normal so cavity stays lit without creating a central white pupil disk!
    add_light("Bay1_P2_CavityFill", 'AREA', (-1.05, -14.8, 3.15), (62, 0, -36), 160.0, size=1.4, color=(1.0, 0.88, 0.78))

    # Bay 2 (ISOLATED at X = +32m, Y = +12m -> ZERO background bleed into Bay 1 cameras!)
    add_light("Bay2_Key_Main",  'AREA', (26.2,  5.0, 7.0), (52, 0, -38), 2800.0, size=7.5, color=(1.0, 0.93, 0.90))
    add_light("Bay2_Fill_Cool", 'AREA', (39.5,  6.2, 3.6), (66, 0,  48),  800.0, size=9.0, color=(0.68, 0.78, 1.0))
    add_light("Bay2_Rim_Blood", 'AREA', (32.0, 19.5, 6.0), (58, 0, 180), 3200.0, size=9.5, color=(1.0, 0.65, 0.60))

    # 1.75m Yellow Reference Scale Pillar (1.75m human height!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-4.75, -12.0, 0.875))
    post = bpy.context.active_object
    post.name = "ScaleRef_175cm_HumanHeight"
    post.scale = (0.08, 0.08, 1.75)
    bpy.ops.object.transform_apply(scale=True)
    pmat = bpy.data.materials.new("ScaleRef_Yellow")
    get_bsdf(pmat.node_tree).inputs["Base Color"].default_value = (0.85, 0.62, 0.04, 1.0)
    post.data.materials.append(pmat)
    for c in list(post.users_collection):
        c.objects.unlink(post)
    col_stage.objects.link(post)

    # Gaze Targets
    t_p2 = bpy.data.objects.new("BoC_P2_EyeTarget", None)
    t_p2.location = (0.85, -16.8, 2.02)
    col_stage.objects.link(t_p2)

    t_sw = bpy.data.objects.new("BoC_Swarm_EyeTarget", None)
    t_sw.location = (32.0, 2.8, 1.75)
    col_stage.objects.link(t_sw)

    def add_cam(name, loc, tgt, lens=42.0):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        co = bpy.data.objects.new(name, cd)
        col_stage.objects.link(co)
        co.location = loc
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        return co

    cams = [
        add_cam("Cam_01_AnatomySheet_Overview",    ( 1.25, -24.5, 2.45), ( 0.85, -12.0, 1.62), lens=35.0),
        add_cam("Cam_02_Phase1_Brain_CloseUp",     (-2.95, -16.2, 2.05), (-2.65, -12.0, 1.58), lens=44.0),
        add_cam("Cam_03_Phase2_SplitHeart_CloseUp",( 1.10, -15.3, 2.08), ( 0.85, -12.1, 1.88), lens=50.0),
        add_cam("Cam_04_Creeper_DualAngle_CloseUp",( 6.72, -13.65, 1.60), ( 6.65, -12.0, 1.52), lens=54.0),
        add_cam("Cam_05_Brain_Rear34_Anatomy",     (-5.15,  -8.4, 2.25), (-2.65, -12.0, 1.55), lens=42.0),
        add_cam("Cam_06_Boss_Swarm_20Creepers",    (32.35,   3.0, 1.75), (32.00,  12.0, 2.05), lens=30.0),
        add_cam("Cam_07_Phase2_Ghost_Alpha045",    ( 4.10, -15.4, 2.08), ( 4.10, -12.1, 1.88), lens=48.0),
    ]
    scene.camera = cams[0]
    return cams, t_p2, t_sw


def configure_ui(scene):
    scene.sync_mode = 'FRAME_DROP'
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


def build_standalone_creeper_showcase():
    """Save dedicated standalone `creeper_showcase.blend` for close-up Creeper (小眼睛) inspection."""
    out_creeper_blend = os.path.join(MODELS_DIR, "creeper_showcase.blend")
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 180
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass

    col_hero = bpy.data.collections.new("01_Creeper_Hero_Views")
    col_sw = bpy.data.collections.new("02_Creeper_20_Swarm")
    col_st = bpy.data.collections.new("03_Studio_Stage_And_Cameras")
    for c in (col_hero, col_sw, col_st):
        scene.collection.children.link(c)

    world = bpy.data.worlds.new("Creeper_StudioWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = hex_rgba("#0D1016")
        bg.inputs[1].default_value = 0.35

    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_DarkSlateFloor_Mat")
    get_bsdf(fmat.node_tree).inputs["Base Color"].default_value = hex_rgba("#14171E")
    get_bsdf(fmat.node_tree).inputs["Roughness"].default_value = 0.88
    fl.data.materials.append(fmat)
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    col_st.objects.link(fl)

    def add_light(name, loc, rot_deg, energy, size=3.5, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.shape = 'DISK'; ld.size = size; ld.energy = energy; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        col_st.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_light("Key_Main", (-2.6, -3.4, 2.8), (52, 0, -38), 320.0, 3.0, (1.0, 0.94, 0.90))
    add_light("Fill_Cool", ( 3.2, -2.8, 1.8), (64, 0,  48), 110.0, 4.0, (0.72, 0.84, 1.0))
    add_light("Rim_Crimson", ( 0.0, 3.2, 2.6), (55, 0, 180), 420.0, 4.5, (1.0, 0.72, 0.68))

    shared = create_creeper_shared_assets(radius=0.21)
    # 3 Hero angles: Front, 3/4 Profile, Rear Torn Optic Sheath
    build_creeper_v1("Creeper_Hero_Front", col_hero, shared_assets=shared,
                     location=(-0.62, 0.0, 0.95), rotation=(0.0, 0.0, math.radians(-10.0)), animate_hover=True)
    build_creeper_v1("Creeper_Hero_Side45", col_hero, shared_assets=shared,
                     location=( 0.00, 0.0, 0.95), rotation=(math.radians(6.0), 0.0, math.radians(62.0)), animate_hover=True, phase_off=1.2)
    build_creeper_v1("Creeper_Hero_Rear", col_hero, shared_assets=shared,
                     location=( 0.66, 0.0, 0.95), rotation=(math.radians(8.0), 0.0, math.radians(145.0)), animate_hover=True, phase_off=2.4)

    # 20-Creeper Swarm in isolated rear bay (Y = +14m)
    t_sw = bpy.data.objects.new("Creeper_Swarm_Target", None)
    t_sw.location = (0.0, 8.0, 1.65)
    col_st.objects.link(t_sw)
    spawn_creeper_swarm("Creeper_Swarm20", center=(0.0, 14.0, 1.95), col=col_sw,
                        shared_assets=shared, count=20, look_target=t_sw)

    def add_cam(name, loc, tgt, lens=50.0):
        cd = bpy.data.cameras.new(name); cd.lens = lens
        co = bpy.data.objects.new(name, cd); col_st.objects.link(co)
        co.location = loc
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        return co

    c1 = add_cam("Cam_01_Creeper_TripleView", (0.04, -2.45, 1.02), (0.02, 0.0, 0.95), lens=50.0)
    add_cam("Cam_02_Creeper_Front_Macro",    (-0.62, -0.95, 0.96), (-0.62, 0.0, 0.95), lens=65.0)
    add_cam("Cam_03_Creeper_RearSheath_Macro",(0.66, -1.02, 0.98), (0.66, 0.04, 0.95), lens=62.0)
    add_cam("Cam_04_Creeper_20Swarm",        (0.0, 6.2, 1.75), (0.0, 14.0, 1.95), lens=32.0)
    scene.camera = c1

    configure_ui(scene)
    scene.frame_set(1)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=out_creeper_blend, compress=True)
    print(f"[SAVED STANDALONE CREEPER SHOWCASE] {out_creeper_blend}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)
    render_gifs = ("--gifs" in argv)

    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 180
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass

    col_p1 = bpy.data.collections.new("01_BoC_Phase1_Master")
    col_p2 = bpy.data.collections.new("02_BoC_Phase2_SplitHeart_Master")
    col_gh = bpy.data.collections.new("03_BoC_Phase2_Ghost_Alpha045")
    col_cr = bpy.data.collections.new("04_Creepers_Minions")
    col_sw = bpy.data.collections.new("05_Boss_Swarm_Formation")
    col_st = bpy.data.collections.new("06_Studio_Stage_And_Cameras")
    for c in (col_p1, col_p2, col_gh, col_cr, col_sw, col_st):
        scene.collection.children.link(c)

    print("[1/5] Setting up isolated 2-Bay studio lights, cameras & targets...")
    cams, t_p2, t_sw = build_showcase_studio(scene, col_st)

    print("[2/5] Building V3.0 Creeper (小眼睛) 2K biological assets & Bay 1 dual-angle showcase...")
    creeper_assets = create_creeper_shared_assets(radius=0.21)
    build_creeper_v1("Demo_Creeper_Front", col_cr, shared_assets=creeper_assets,
                     location=(6.35, -12.0, 1.52), rotation=(0.0, 0.0, math.radians(-12.0)), animate_hover=True)
    build_creeper_v1("Demo_Creeper_SideRear", col_cr, shared_assets=creeper_assets,
                     location=(6.98, -11.92, 1.52), rotation=(math.radians(8.0), 0.0, math.radians(122.0)),
                     animate_hover=True, phase_off=1.8)

    print("[3/5] Sculpting V3.0 Brain of Cthulhu Phase 1, Phase 2 Real & Phase 2 Ghost (alpha=0.45)...")
    build_boc_phase1_v1("BoC_Phase1_Hero", col_p1, location=(-2.65, -12.0, 1.98),
                        rotation=(0.0, 0.0, math.radians(-8.0)), scale=1.0, animate=True)
    build_boc_phase2_v1("BoC_Phase2_Hero", col_p2, location=( 0.85, -12.0, 1.98),
                        rotation=(0.0, 0.0, math.radians( 4.0)), scale=1.0, eye_target=t_p2, animate=True)
    boss_ghost = build_boc_phase2_v1("BoC_Phase2_Ghost045", col_gh, location=(4.15, -12.0, 1.98),
                                     rotation=(0.0, 0.0, math.radians(10.0)), scale=1.0, eye_target=t_p2, animate=True)
    set_boc_instance_alpha(boss_ghost, 0.45, ghost_blended=False)

    print("[4/5] Assembling isolated Bay 2 Boss Swarm Formation (Phase 1 Brain + 20 Orbiting Creepers)...")
    build_boc_phase1_v1("BoC_SwarmBoss_P1", col_sw, location=(32.0, 12.0, 2.20),
                        rotation=(0.0, 0.0, 0.0), scale=1.0, animate=True)
    spawn_creeper_swarm("BoC_Swarm", center=(32.0, 12.0, 2.20), col=col_sw,
                        shared_assets=creeper_assets, count=20, look_target=t_sw)

    configure_ui(scene)
    scene.frame_set(1)
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print(f"  [WARN] pack_all skipped: {e}")
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND, compress=True)
    print(f"[SAVED PACKED COMPRESSED SHOWCASE BLEND] {OUT_SHOWCASE_BLEND}")

    if not skip_render:
        print("[5/5] Rendering 7 fast V3.0 verification views...")
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for i, cam in enumerate(cams, start=1):
            scene.camera = cam
            out_p = os.path.join(PREVIEW_DIR, f"boc_view_{i:02d}_{cam.name}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered: {out_p}")

        if render_gifs:
            gif_tmp = os.path.join(PREVIEW_DIR, "_gif_frames")
            os.makedirs(gif_tmp, exist_ok=True)
            scene.render.resolution_x = 640
            scene.render.resolution_y = 360
            if hasattr(scene.eevee, "taa_render_samples"):
                scene.eevee.taa_render_samples = 8

            for tag, cam_idx in [("overview", 0), ("swarm", 5)]:
                scene.camera = cams[cam_idx]
                for fi, fr in enumerate(range(1, 181, 10)):
                    scene.frame_set(fr)
                    scene.render.filepath = os.path.join(gif_tmp, f"{tag}_{fi:02d}.png")
                    bpy.ops.render.render(write_still=True)
                print(f"  Rendered 18 animation frames for GIF: {tag}")

    scene.camera = cams[0]
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 32
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND, compress=True)

    # Also build dedicated standalone Creeper showcase blend
    build_standalone_creeper_showcase()
    print("\nBRAIN OF CTHULHU & CREEPER V3.0 MODELING COMPLETE!")


if __name__ == "__main__":
    main()
