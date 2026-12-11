"""
Terraria Analog Horror Archive #01 (V4.0) — Feature-Film Anatomical Eye of Cthulhu & Servants of Cthulhu Rig
Rebuilt from the ground up directly addressing 100% of independent VFX Audit P0 & P1 defects:

  1. ZERO VORONOI / ZERO BLOCKY PIXEL BUMP / DIRECTED 2K DENDRITIC VASCULAR MAPS:
       - `eoc_v4_p1_sclera_2k.png` (Phase 1 & Servants) & `eoc_v4_p2_sclera_2k.png` (Phase 2)
       - Forward-guided branching arterial trees (zero bird's-nest scribble knots, soft Gaussian antialiasing,
         subsurface bruised venous halo in G, clean vein relief in B, zero 6x6 pixel blocks!)
  2. TRUE DUAL-LAYER BIOLOGICAL EYEBALL (Phase 1 & Servants — ZERO Cataract Glare, ZERO Pole Starburst!):
       - `EyeballInner`: Concave recessed fibrous glacial-blue iris (zero-singularity Cartesian-radial stromal fibers!)
         + deeply recessed hollow light-trapping pupil cavity (pure zero-SSS zero-specular black abyss!)
       - `CorneaDome`: Separate smooth glass-refractive cornea dome (`IOR=1.376, Roughness=0.015`) with `Is Shadow Ray`
         transparent bypass so light illuminates the recessed iris while floating crisp specular highlights cleanly above!
  3. SINGLE CONTINUOUS SKINNED PHASE 2 RIPPED-JAW EYEBALL (`EoC_Phase2_V3_Body` — ZERO Scissor Overlap, ZERO Pac-Man Slits!):
       - ONE seamless watertight mesh weighted smoothly across `Root` (100% rigid rear hemisphere y >= +0.18 -> 0.000m clip!),
         cheek stretch transition (`-0.24 < y < +0.18`), and hinged `JawUpper` / `JawLower` front arches!
       - Thin curled jagged V-torn pale sclera flaps proud over recessed, tightly pleated vertical-fold alveolar gums
         (ZERO fat puffy sausage lips! ZERO open gum-pipe holes!) + sealed concave cheek wall + deep ribbed dark throat!
       - 16 asymmetric SUBSURF fluted fangs + 6 smaller inner accessory teeth: explicitly built with `is_upper` so BOTH
         upper AND lower fangs hook strongly INWARD (+Y toward throat!) even at max gape — ZERO wild-boar tusk bug!
         Expanded blood-crusted necrotic gum root staining (`UV.y 0..0.40`).
       - Fang-tip-anchored curved translucent Fresnel catenary saliva filaments + anterior fang hanging droplets!
  4. SEAMLESS HOLE-FREE REAR MUSCULAR COLLAR + SCLERA-CRAWLING FLANK ROOTS + 28 RIGGED TENDRILS:
       - Smooth grid-capped rear muscular sheath strictly proud (`r >= 1.032`) before feathered sclera rim (ZERO white holes,
         ZERO rear pole nipple!). Flared muscular root buttresses buried deeply inside collar with locked `bone_0`
         (ZERO flat tube stubs popping out when bent!).
       - Forward-crawling flank vascular roots gripping the outer sclera (`ref_03`!) before lifting into forked tendrils!
       - `Geometry -> Pointiness` crevice-blood organic muscle shader (ZERO wood grain, ZERO plastic shine!).
  5. BRAND-NEW DEDICATED V4 SERVANTS OF CTHULHU (`build_servant_of_cthulhu_v3`):
       - Dual-layer zero-cataract eyeball (scaled SSS + subtle iris variation) + streamlined conical rear optic sheath
         + 7 individually rigged 3-bone Subsurf tendrils (21 bones/servant) animated by real flight wake!
  6. CENTRIPETAL CATMULL-ROM `ForwardFlightPath` (`alpha=0.5`, ZERO 44.6° hairpin kinks, ZERO 14G spikes, ZERO reverse gear!).
"""

import math
import os
import random
import struct
import zlib
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
EOC_TEX_DIR = os.path.join(EP_DIR, "assets", "textures", "eoc_custom")
os.makedirs(EOC_TEX_DIR, exist_ok=True)


def hex_rgba(h, a=1.0):
    s = h.lstrip('#')
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def set_smooth(obj, smooth=True):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [smooth] * len(obj.data.polygons))
        obj.data.update()


# ==============================================================================
# 0. DIRECTED 2K DENDRITIC VASCULAR SCLERA MAPS (ZERO VORONOI, ZERO SCRIBBLE!)
# ==============================================================================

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


def _generate_directed_vascular_map(filename, mode='p1', seed=20260601):
    """
    V6 TRUE BRANCHING ARTERIAL TREE MAP (Faithful to Terraria EoC sprites & real ocular vessels!):
      - ONLY 8 bold primary arterial trunks emerge directly from the 8 ragged rear red tissue-cap tongues
        (aligned 1:1 with `_add_hole_free_rear_muscle_collar` 8-lobe geometry!)
      - Each thick trunk splits at wide organic angles (35°–72°) into crooked secondary branches, tertiary twigs,
        and fine terminal capillaries — leaving bold, clean pale-white sclera islands between vascular trees!
      - ZERO parallel front-to-back combed noodle stripes! Every capillary visibly branches off a thick main trunk!
    """
    out_path = os.path.join(EOC_TEX_DIR, filename)
    if not os.path.exists(out_path):
        W, H = 2048, 1024
        vein = np.zeros((H, W), dtype=np.float32)
        bruise = np.zeros((H, W), dtype=np.float32)

        u_grid = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
        v_grid = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

        # Exact 1:1 mathematical match with `_add_hole_free_rear_muscle_collar`'s 8 sharp protruding meat lobes!
        # Valleys sit cleanly at `th = 0.88 rad` (`v = 0.280`), sharp pointed meat lobe tips reach `th = 1.32 rad` (`v = 0.420`)!
        N_TRUNKS = 8
        lobe_wave = np.power(0.5 + 0.5 * np.cos(2.0 * math.pi * u_grid * N_TRUNKS - math.pi), 1.7)
        v_collar_edge = (0.88 + 0.44 * lobe_wave) / math.pi  # Exact 3D collar boundary in UV v-space!
        # Seamless crimson stain strictly hugging the 3D meat edge (keeps the 8 white scalloped valleys CLEAN WHITE!)
        bruise = np.clip((v_collar_edge + 0.025 - v_grid) / 0.065, 0.0, 1.0) ** 1.15 * 0.96

        if mode == 'p2':
            # Subtle bloody tear rim strictly along the front V-torn mouth lip (`v ~ 0.62..0.72`)
            w_m = 0.042 * np.abs(np.sin(2.0 * math.pi * u_grid * 5.0 + 0.3))
            m_br = np.clip((v_grid - (0.61 - w_m)) / 0.13, 0.0, 1.0) ** 1.45 * 0.70
            bruise = np.maximum(bruise, m_br)

        rng = random.Random(seed)

        def stamp_gauss(buf, cx, cy, rad, val):
            r_int = int(math.ceil(rad * 2.1 + 1.5))
            y0 = max(0, int(cy) - r_int)
            y1 = min(H - 1, int(cy) + r_int)
            if y0 > y1:
                return
            ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
            xs_rel = np.arange(-r_int, r_int + 1, dtype=np.int32)
            xs_idx = (int(round(cx)) + xs_rel) % W
            dx = xs_rel.astype(np.float32)[None, :] - (cx - round(cx))
            dy = ys - cy
            d2 = dx * dx + dy * dy
            sig2 = max(0.55, (rad * 0.72) ** 2)  # Crisp organic vessel edge (distinct dark core, soft AA margin!)
            w = np.exp(-0.5 * d2 / sig2) * val
            buf[y0:y1 + 1, xs_idx] = np.maximum(buf[y0:y1 + 1, xs_idx], w)

        def grow_arterial_tree(u0, v0, init_ang, arc_len, width_px, intensity, depth, v_max):
            """
            True hierarchical vascular tree (Terraria EoC sprite style!):
              - Depth 0: Thick bold primary arterial trunk curving forward from rear tissue cap (`16..24px`)
              - Depth 1: Wide-angle crooked secondary branches spreading LATERALLY across white sclera (`±40°..±75°`!)
              - Depth 2: Sharp organic forks splitting sideways/diagonally into tertiary twigs
              - Depth 3: Delicate terminal capillary tips
            """
            # Convert total arc length into steps along (du, dv)
            steps = max(14, int(arc_len * H * 0.78))
            ds = arc_len / max(1, steps)
            u, v = u0, v0
            ang = init_ang  # 0 = straight +v (forward), ±pi/2 = purely lateral around eyeball!

            # Sharp jagged organic kinks (like real retinal vessels & Terraria sprite!) every ~12-20% of branch length
            kink_interval = max(4, steps // rng.randint(4, 7))
            kink_bias = rng.uniform(-0.18, 0.18)

            # Schedule distinct alternating Left/Right lateral forks along this branch!
            if depth == 0:
                n_br = rng.randint(4, 5)
                br_ts = [lerp(0.14, 0.86, (k + rng.uniform(0.15, 0.85)) / n_br) for k in range(n_br)]
            elif depth == 1:
                n_br = rng.randint(2, 3)
                br_ts = [lerp(0.22, 0.82, (k + rng.uniform(0.2, 0.8)) / n_br) for k in range(n_br)]
            elif depth == 2:
                n_br = rng.randint(1, 2)
                br_ts = [lerp(0.30, 0.78, (k + rng.uniform(0.2, 0.8)) / n_br) for k in range(n_br)]
            else:
                br_ts = []
            br_ts.sort()
            bi = 0
            last_side = 1.0 if rng.random() > 0.5 else -1.0

            for s in range(steps):
                t = s / max(1, steps - 1)
                # Periodic crooked vessel bends (NOT smooth straight parallel lines!)
                if s > 0 and (s % kink_interval == 0):
                    kink_bias = rng.uniform(-0.32, 0.32) if depth == 0 else rng.uniform(-0.48, 0.48)
                ang += kink_bias * 0.22 + rng.uniform(-0.08, 0.08)
                if depth == 0:
                    # Keep primary trunks generally advancing forward (-0.65..+0.65 rad) while zig-zagging boldly
                    ang = ang * 0.94
                    ang = max(-0.85, min(0.85, ang))
                else:
                    # Secondary/tertiary branches spread freely LATERALLY across the clean white eyeball (`±1.45 rad` = ±83°!)
                    ang = max(-1.48, min(1.48, ang))

                sin_lat = max(0.38, math.sin(max(0.08, min(0.92, v)) * math.pi))
                v_next = v + math.cos(ang) * ds
                u_next = (u + (math.sin(ang) * ds * 0.52) / sin_lat) % 1.0
                if v_next >= v_max or v_next <= 0.06:
                    break

                # Bold muscular trunk taper: thick prominent root -> clear continuous artery -> sharp tapering twig
                cw = max(1.0, width_px * ((1.0 - 0.62 * t) ** 1.05))
                ci = intensity * (1.0 - 0.28 * (t ** 1.4))
                stamp_gauss(vein, u_next * W, v_next * H, cw, ci)
                # Subtle crimson subsurface bruise right underneath thick trunks & primary branches ONLY!
                if depth <= 1 and t < 0.85:
                    stamp_gauss(bruise, u_next * W, v_next * H, cw * 2.5, 0.34 * (1.0 - 0.55 * t) * intensity)

                # Spawn wide-angle crooked child branch (alternating Left/Right so it forms a true branching tree!)
                if bi < len(br_ts) and t >= br_ts[bi] and depth < 3:
                    bi += 1
                    last_side = -last_side
                    # Wide lateral branching angle (38°..74°) so side branches fan across the white sclera!
                    fork_delta = rng.uniform(0.66, 1.22) if depth == 0 else rng.uniform(0.58, 1.08)
                    child_ang = ang + last_side * fork_delta
                    child_len = arc_len * (rng.uniform(0.32, 0.52) if depth == 0 else rng.uniform(0.42, 0.64))
                    child_w = cw * (0.64 if depth == 0 else 0.66)
                    grow_arterial_tree(
                        u_next, v_next, child_ang, child_len, child_w, ci * 0.94, depth + 1, v_max
                    )
                u, v = u_next, v_next

        # Grow ONLY 8 HERO THICK PRIMARY ARTERIAL TRUNKS starting AT THE EXACT POINTED TIP of each of the 8 3D meat lobes!
        # (`u_peak = (i+0.5)/8.0`, `v_tip = 0.420`, ZERO u_jitter so 3D flesh point fuses seamlessly straight into thick artery!)
        v_max_lim = 0.835 if mode == 'p1' else 0.725
        for i in range(N_TRUNKS):
            u_root = (i + 0.5) / float(N_TRUNKS)
            trunk_len = rng.uniform(0.42, 0.50) if mode == 'p1' else rng.uniform(0.32, 0.40)
            trunk_w = rng.uniform(17.5, 23.5)
            # Tapered crimson root funnel bridging from inside the 3D meat lobe (`v=0.36`) right out through its sharp tip (`v=0.42`)!
            for rs in range(8):
                ru = rs / 7.0
                stamp_gauss(vein, u_root * W, lerp(0.35, 0.425, ru) * H, trunk_w * lerp(1.55, 1.0, ru), 1.0)
                stamp_gauss(bruise, u_root * W, lerp(0.35, 0.425, ru) * H, trunk_w * 2.2, 0.55 * (1.0 - 0.5 * ru))
            # Launch thick main arterial trunk cleanly forward out of the lobe tip, immediately splitting wide into branches!
            grow_arterial_tree(
                u_root, 0.420, rng.uniform(-0.16, 0.16),
                trunk_len, trunk_w, 1.0, depth=0, v_max=v_max_lim
            )
            # Also sprout 1 bold crooked shoulder branch slightly behind each lobe tip (`v=0.39`) fanning laterally into the white valley!
            side_sh = 1.0 if (i % 2 == 0) else -1.0
            grow_arterial_tree(
                (u_root + side_sh * 0.012) % 1.0, 0.395, side_sh * rng.uniform(0.78, 1.12),
                trunk_len * 0.46, trunk_w * 0.56, 0.94, depth=1, v_max=v_max_lim
            )

        if mode == 'p1':
            # Keep glacial-blue iris completely clean (`v >= 0.845` zero veins!)
            iris_mask = np.clip((0.845 - v_grid) / 0.030, 0.0, 1.0)
            vein *= iris_mask
            bruise *= iris_mask

        bump = np.clip(vein * 0.94 + bruise * 0.06, 0.0, 1.0)
        rgba = np.zeros((H, W, 4), dtype=np.uint8)
        rgba[..., 0] = np.clip(vein[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 1] = np.clip(bruise[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 2] = np.clip(bump[::-1] * 255.0, 0, 255).astype(np.uint8)
        rgba[..., 3] = 255
        _write_png_rgba(out_path, rgba)
        print(f"[EOC V6 TEX] Generated 8-trunk hierarchical branching arterial map ({mode}) -> {out_path}")

    img = bpy.data.images.load(out_path, check_existing=True)
    try:
        img.colorspace_settings.name = 'Non-Color'
    except Exception:
        pass
    return img


# ==============================================================================
# 1. V4 FEATURE-FILM ANATOMICAL PBR MATERIALS (ZERO PLASTIC, ZERO VORONOI!)
# ==============================================================================

def make_eoc_v4_pupil_abyss_mat(name='EoC_V4_PupilAbyssMat'):
    """100% light-trapping pitch-black anatomical pupil cavity (ZERO SSS, ZERO Specular, ZERO Cataract!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs['Roughness'].default_value = 1.0
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.0
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.0
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.0
    return mat


def make_eoc_v4_cornea_glass_mat(name='EoC_V4_CorneaGlassMat', lunar_disguise_init=0.0):
    """
    Separate refractive outer Cornea Dome (`ref_03`!):
      - Ultra-smooth biological aqueous dome (Roughness=0.015, IOR=1.376, crisp floating specular highlight!)
      - `LightPath.Is Shadow Ray` bypasses directly to Transparent BSDF so 100% of scene light reaches the concave iris!
      - Exposes `LUNAR_DISGUISE` Value node (fades glass cornea invisible when disguised as matte moon in S02b!).
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputMaterial')
    lp = nt.nodes.new('ShaderNodeLightPath')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    transp.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)

    # Pure crisp corneal dielectric Fresnel reflection + clear transmission (zero muddy frost!)
    glossy = nt.nodes.new('ShaderNodeBsdfGlossy')
    glossy.inputs['Color'].default_value = hex_rgba('#eef8ff')
    glossy.inputs['Roughness'].default_value = 0.018

    fres = nt.nodes.new('ShaderNodeFresnel')
    fres.inputs['IOR'].default_value = 1.376

    # Boost crisp wet corneal reflection slightly at grazing/front angles (`0.06..0.75`)
    f_map = nt.nodes.new('ShaderNodeMapRange'); f_map.clamp = True
    f_map.inputs['From Min'].default_value = 0.0; f_map.inputs['From Max'].default_value = 1.0
    f_map.inputs['To Min'].default_value = 0.05; f_map.inputs['To Max'].default_value = 0.72
    nt.links.new(fres.outputs['Fac'], f_map.inputs['Value'])

    val_disg = nt.nodes.new('ShaderNodeValue')
    val_disg.name = 'LUNAR_DISGUISE'
    val_disg.outputs[0].default_value = lunar_disguise_init

    inv_disg = nt.nodes.new('ShaderNodeMath'); inv_disg.operation = 'SUBTRACT'
    inv_disg.inputs[0].default_value = 1.0
    nt.links.new(val_disg.outputs[0], inv_disg.inputs[1])

    refl_wt = nt.nodes.new('ShaderNodeMath'); refl_wt.operation = 'MULTIPLY'
    nt.links.new(f_map.outputs['Result'], refl_wt.inputs[0])
    nt.links.new(inv_disg.outputs['Value'], refl_wt.inputs[1])

    mix_c = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(refl_wt.outputs['Value'], mix_c.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix_c.inputs[1])
    nt.links.new(glossy.outputs['BSDF'], mix_c.inputs[2])

    # Shadow rays pass straight through glass dome so recessed iris stays fully lit!
    mix_sh = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mix_sh.inputs['Fac'])
    nt.links.new(mix_c.outputs['Shader'], mix_sh.inputs[1])
    nt.links.new(transp.outputs['BSDF'], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs['Shader'], out.inputs['Surface'])
    return mat


def make_eoc_v4_p1_sclera_iris_mat(name='EoC_V4_P1_ScleraIrisMat', lunar_disguise_init=0.0,
                                   sss_scale=0.14, iris_tint_shift=(1.0, 1.0, 1.0)):
    """
    V4 Zero-Voronoi, Zero-Starburst, Zero-Cataract Phase 1 & Servant Eyeball Material:
      - Directed 2K branching capillaries (`eoc_v4_p1_sclera_2k.png`) with soft Gaussian feathering + subsurface bruise!
      - Zero-singularity Cartesian-normalized fibrous glacial-blue iris (`ref_03`!): dark limbal ring -> icy stromal fibers
        -> torn olive-teal collarette -> seamless pitch-black pupil rim (NO ARCTAN2 pole starburst!).
      - Zero bump & zero SSS inside pupil/iris cavity!
      - Exposes `LUNAR_DISGUISE` (Value) & `PUPIL_POWER` (Math POWER) for 100% compatibility with Act I/S06/S07!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep_obj = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep_obj.inputs['Vector'])

    val_disg = nt.nodes.new('ShaderNodeValue')
    val_disg.name = 'LUNAR_DISGUISE'
    val_disg.outputs[0].default_value = lunar_disguise_init

    inv_disg = nt.nodes.new('ShaderNodeMath'); inv_disg.operation = 'SUBTRACT'
    inv_disg.inputs[0].default_value = 1.0
    nt.links.new(val_disg.outputs[0], inv_disg.inputs[1])

    # Radial distance `r_xz` from optical axis (-Y)
    x2 = nt.nodes.new('ShaderNodeMath'); x2.operation = 'MULTIPLY'
    z2 = nt.nodes.new('ShaderNodeMath'); z2.operation = 'MULTIPLY'
    nt.links.new(sep_obj.outputs['X'], x2.inputs[0]); nt.links.new(sep_obj.outputs['X'], x2.inputs[1])
    nt.links.new(sep_obj.outputs['Z'], z2.inputs[0]); nt.links.new(sep_obj.outputs['Z'], z2.inputs[1])
    rsq = nt.nodes.new('ShaderNodeMath'); rsq.operation = 'ADD'
    nt.links.new(x2.outputs['Value'], rsq.inputs[0]); nt.links.new(z2.outputs['Value'], rsq.inputs[1])
    rxz = nt.nodes.new('ShaderNodeMath'); rxz.operation = 'SQRT'
    nt.links.new(rsq.outputs['Value'], rxz.inputs[0])

    # Front iris mask (`y < -0.5` AND `r_xz < 0.455`)
    is_front = nt.nodes.new('ShaderNodeMapRange'); is_front.clamp = True
    is_front.inputs['From Min'].default_value = -0.35; is_front.inputs['From Max'].default_value = -0.60
    is_front.inputs['To Min'].default_value = 0.0; is_front.inputs['To Max'].default_value = 1.0
    nt.links.new(sep_obj.outputs['Y'], is_front.inputs['Value'])

    iris_disk = nt.nodes.new('ShaderNodeMapRange'); iris_disk.clamp = True
    iris_disk.inputs['From Min'].default_value = 0.465; iris_disk.inputs['From Max'].default_value = 0.430
    iris_disk.inputs['To Min'].default_value = 0.0; iris_disk.inputs['To Max'].default_value = 1.0
    nt.links.new(rxz.outputs['Value'], iris_disk.inputs['Value'])

    is_iris = nt.nodes.new('ShaderNodeMath'); is_iris.operation = 'MULTIPLY'
    nt.links.new(is_front.outputs['Result'], is_iris.inputs[0])
    nt.links.new(iris_disk.outputs['Result'], is_iris.inputs[1])

    # --- A. ZERO-SINGULARITY FIBROUS GLACIAL-BLUE IRIS (`ref_03`!) ---
    # Normalized radial radius `iris_u in [0..1]` with `PUPIL_POWER` constriction driver!
    iris_r_map = nt.nodes.new('ShaderNodeMapRange'); iris_r_map.clamp = True
    iris_r_map.inputs['From Min'].default_value = 0.14; iris_r_map.inputs['From Max'].default_value = 0.455
    iris_r_map.inputs['To Min'].default_value = 0.0; iris_r_map.inputs['To Max'].default_value = 1.0
    nt.links.new(rxz.outputs['Value'], iris_r_map.inputs['Value'])

    pow_pupil = nt.nodes.new('ShaderNodeMath')
    pow_pupil.name = 'PUPIL_POWER'
    pow_pupil.operation = 'POWER'; pow_pupil.use_clamp = True
    pow_pupil.inputs[1].default_value = 0.90
    nt.links.new(iris_r_map.outputs['Result'], pow_pupil.inputs[0])

    # Build ZERO-SINGULARITY radial fiber coordinate: `(X / (r + 0.06), Z / (r + 0.06), r * 0.4)`!
    # Adding `+0.06` prevents division-by-zero pole pinching completely!
    r_safe = nt.nodes.new('ShaderNodeMath'); r_safe.operation = 'ADD'; r_safe.inputs[1].default_value = 0.065
    nt.links.new(rxz.outputs['Value'], r_safe.inputs[0])
    nx = nt.nodes.new('ShaderNodeMath'); nx.operation = 'DIVIDE'
    nz = nt.nodes.new('ShaderNodeMath'); nz.operation = 'DIVIDE'
    nt.links.new(sep_obj.outputs['X'], nx.inputs[0]); nt.links.new(r_safe.outputs['Value'], nx.inputs[1])
    nt.links.new(sep_obj.outputs['Z'], nz.inputs[0]); nt.links.new(r_safe.outputs['Value'], nz.inputs[1])
    r_slow = nt.nodes.new('ShaderNodeMath'); r_slow.operation = 'MULTIPLY'; r_slow.inputs[1].default_value = 0.55
    nt.links.new(rxz.outputs['Value'], r_slow.inputs[0])

    comb_f = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(nx.outputs['Value'], comb_f.inputs['X'])
    nt.links.new(nz.outputs['Value'], comb_f.inputs['Y'])
    nt.links.new(r_slow.outputs['Value'], comb_f.inputs['Z'])

    n_fibers = nt.nodes.new('ShaderNodeTexNoise')
    n_fibers.inputs['Scale'].default_value = 16.0
    n_fibers.inputs['Detail'].default_value = 10.0
    n_fibers.inputs['Roughness'].default_value = 0.72
    n_fibers.inputs['Distortion'].default_value = 0.45
    nt.links.new(comb_f.outputs['Vector'], n_fibers.inputs['Vector'])

    n_crypt = nt.nodes.new('ShaderNodeTexNoise')
    n_crypt.inputs['Scale'].default_value = 7.5
    n_crypt.inputs['Detail'].default_value = 8.0
    n_crypt.inputs['Roughness'].default_value = 0.65
    nt.links.new(comb_f.outputs['Vector'], n_crypt.inputs['Vector'])

    # Perturb iris radial profile organically with fibrous crypt strands (`ref_03`!)
    fib_off = nt.nodes.new('ShaderNodeMath'); fib_off.operation = 'MULTIPLY_ADD'
    fib_off.inputs[1].default_value = 0.24; fib_off.inputs[2].default_value = -0.12
    nt.links.new(n_fibers.outputs['Fac'], fib_off.inputs[0])

    iris_fac = nt.nodes.new('ShaderNodeMath'); iris_fac.operation = 'ADD'; iris_fac.use_clamp = True
    nt.links.new(pow_pupil.outputs['Value'], iris_fac.inputs[0])
    nt.links.new(fib_off.outputs['Value'], iris_fac.inputs[1])

    # Rich ref_03 glacial-blue fibrous iris palette: deep pupil edge -> olive-teal crypts -> icy pale-blue stroma -> dark limbal ring!
    iris_ramp = nt.nodes.new('ShaderNodeValToRGB')
    e0 = iris_ramp.color_ramp.elements[0]; e0.position = 0.08; e0.color = (0.0, 0.0, 0.0, 1.0)
    e1 = iris_ramp.color_ramp.elements.new(0.24); e1.color = hex_rgba('#173b36')  # Inner dark olive-teal collarette
    e2 = iris_ramp.color_ramp.elements.new(0.48); e2.color = hex_rgba('#5bc3de')  # Piercing icy glacial-blue stroma!
    e3 = iris_ramp.color_ramp.elements.new(0.74); e3.color = hex_rgba('#1a6580')  # Deep steel-blue mid-iris
    e4 = iris_ramp.color_ramp.elements[4]; e4.position = 0.93; e4.color = hex_rgba('#041019')  # Dark limbal ring!
    nt.links.new(iris_fac.outputs['Value'], iris_ramp.inputs['Fac'])

    # Modulate bright fibrous highlights + optional subtle Servant tint shift
    fib_hi = nt.nodes.new('ShaderNodeMapRange'); fib_hi.clamp = True
    fib_hi.inputs['From Min'].default_value = 0.35; fib_hi.inputs['From Max'].default_value = 0.78
    fib_hi.inputs['To Min'].default_value = 0.62; fib_hi.inputs['To Max'].default_value = 1.25
    nt.links.new(n_crypt.outputs['Fac'], fib_hi.inputs['Value'])

    iris_col_mod = nt.nodes.new('ShaderNodeMix'); iris_col_mod.data_type = 'RGBA'
    iris_col_mod.blend_type = 'MULTIPLY'; iris_col_mod.inputs['Factor'].default_value = 1.0
    nt.links.new(iris_ramp.outputs['Color'], iris_col_mod.inputs[6])
    nt.links.new(fib_hi.outputs['Result'], iris_col_mod.inputs[7])

    if iris_tint_shift != (1.0, 1.0, 1.0):
        t_mix = nt.nodes.new('ShaderNodeMix'); t_mix.data_type = 'RGBA'
        t_mix.blend_type = 'MULTIPLY'; t_mix.inputs['Factor'].default_value = 1.0
        nt.links.new(iris_col_mod.outputs[2], t_mix.inputs[6])
        t_mix.inputs[7].default_value = (*iris_tint_shift, 1.0)
        iris_final_sock = t_mix.outputs[2]
    else:
        iris_final_sock = iris_col_mod.outputs[2]

    # --- B. ZERO-VORONOI V7 8-LOBE-ANCHORED BRANCHING ARTERIAL TREE 2K MAP ---
    t_vasc = nt.nodes.new('ShaderNodeTexImage')
    t_vasc.image = _generate_directed_vascular_map('eoc_v7_p1_sclera_2k.png', mode='p1', seed=20260701)
    nt.links.new(tc.outputs['UV'], t_vasc.inputs['Vector'])

    sep_v = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(t_vasc.outputs['Color'], sep_v.inputs['Color'])

    n_mot = nt.nodes.new('ShaderNodeTexNoise')
    n_mot.inputs['Scale'].default_value = 3.4; n_mot.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], n_mot.inputs['Vector'])

    # Crisp cold pallid white sclera (#959c97 -> #d6dcd6) so bold branching crimson trunks POP with iconic contrast!
    sc_ramp = nt.nodes.new('ShaderNodeValToRGB')
    sc_ramp.color_ramp.elements[0].position = 0.22; sc_ramp.color_ramp.elements[0].color = hex_rgba('#939b95')
    e_sm = sc_ramp.color_ramp.elements.new(0.55); e_sm.color = hex_rgba('#bdc4be')
    sc_ramp.color_ramp.elements[2].position = 0.86; sc_ramp.color_ramp.elements[2].color = hex_rgba('#d7ddd7')
    nt.links.new(n_mot.outputs['Fac'], sc_ramp.inputs['Fac'])

    # Deep subsurface arterial crimson bruising around rear cap & thick trunks
    mix_br = nt.nodes.new('ShaderNodeMix'); mix_br.data_type = 'RGBA'
    nt.links.new(sep_v.outputs['Green'], mix_br.inputs['Factor'])
    nt.links.new(sc_ramp.outputs['Color'], mix_br.inputs[6])
    mix_br.inputs[7].default_value = hex_rgba('#8f0912')

    # Crisp 2-tier arterial blood-red vessels: tight subsurface halo + razor-sharp deep crimson core (ZERO blurry airbrush!)
    vein_halo = nt.nodes.new('ShaderNodeMapRange'); vein_halo.clamp = True
    vein_halo.inputs['From Min'].default_value = 0.06; vein_halo.inputs['From Max'].default_value = 0.55
    vein_halo.inputs['To Min'].default_value = 0.0; vein_halo.inputs['To Max'].default_value = 0.58
    nt.links.new(sep_v.outputs['Red'], vein_halo.inputs['Value'])

    mix_halo = nt.nodes.new('ShaderNodeMix'); mix_halo.data_type = 'RGBA'
    nt.links.new(vein_halo.outputs['Result'], mix_halo.inputs['Factor'])
    nt.links.new(mix_br.outputs[2], mix_halo.inputs[6])
    mix_halo.inputs[7].default_value = hex_rgba('#b00c14')

    vein_core = nt.nodes.new('ShaderNodeMapRange'); vein_core.clamp = True
    vein_core.inputs['From Min'].default_value = 0.24; vein_core.inputs['From Max'].default_value = 0.62
    vein_core.inputs['To Min'].default_value = 0.0; vein_core.inputs['To Max'].default_value = 1.0
    nt.links.new(sep_v.outputs['Red'], vein_core.inputs['Value'])

    mix_vein = nt.nodes.new('ShaderNodeMix'); mix_vein.data_type = 'RGBA'
    nt.links.new(vein_core.outputs['Result'], mix_vein.inputs['Factor'])
    nt.links.new(mix_halo.outputs[2], mix_vein.inputs[6])
    mix_vein.inputs[7].default_value = hex_rgba('#850208')

    # Blend Sclera & Iris cleanly
    mix_eye = nt.nodes.new('ShaderNodeMix'); mix_eye.data_type = 'RGBA'
    nt.links.new(is_iris.outputs['Value'], mix_eye.inputs['Factor'])
    nt.links.new(mix_vein.outputs[2], mix_eye.inputs[6])
    nt.links.new(iris_final_sock, mix_eye.inputs[7])

    # Lunar Disguise blend: eerie cold-bone full moon (`#d2dce0`) preserving subtle unmistakable crimson blood-veins!
    mix_lunar = nt.nodes.new('ShaderNodeMix'); mix_lunar.data_type = 'RGBA'
    disg_col_fac = nt.nodes.new('ShaderNodeMath'); disg_col_fac.operation = 'MULTIPLY'; disg_col_fac.inputs[1].default_value = 0.56
    nt.links.new(val_disg.outputs[0], disg_col_fac.inputs[0])
    nt.links.new(disg_col_fac.outputs['Value'], mix_lunar.inputs['Factor'])
    nt.links.new(mix_eye.outputs[2], mix_lunar.inputs[6])
    mix_lunar.inputs[7].default_value = hex_rgba('#d2dce0')
    nt.links.new(mix_lunar.outputs[2], bsdf.inputs['Base Color'])

    # Restrained iris eerie glint + lunar moon-disguise emission (NEVER washes iris chalky white!)
    iris_em = nt.nodes.new('ShaderNodeMath'); iris_em.operation = 'MULTIPLY'
    nt.links.new(is_iris.outputs['Value'], iris_em.inputs[0])
    nt.links.new(inv_disg.outputs['Value'], iris_em.inputs[1])
    iris_em_sc = nt.nodes.new('ShaderNodeMath'); iris_em_sc.operation = 'MULTIPLY'; iris_em_sc.inputs[1].default_value = 0.16
    nt.links.new(iris_em.outputs['Value'], iris_em_sc.inputs[0])

    moon_em_sc = nt.nodes.new('ShaderNodeMath'); moon_em_sc.operation = 'MULTIPLY'; moon_em_sc.inputs[1].default_value = 1.45
    nt.links.new(val_disg.outputs[0], moon_em_sc.inputs[0])

    em_tot = nt.nodes.new('ShaderNodeMath'); em_tot.operation = 'ADD'
    nt.links.new(iris_em_sc.outputs['Value'], em_tot.inputs[0])
    nt.links.new(moon_em_sc.outputs['Value'], em_tot.inputs[1])
    nt.links.new(mix_lunar.outputs[2], bsdf.inputs['Emission Color'])
    nt.links.new(em_tot.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Gritty organic sclera skin-grain & patchy wet tear-film roughness breakup (ZERO smooth plastic ping-pong glare!)
    n_grain = nt.nodes.new('ShaderNodeTexNoise')
    n_grain.inputs['Scale'].default_value = 26.0; n_grain.inputs['Detail'].default_value = 10.0; n_grain.inputs['Roughness'].default_value = 0.76
    nt.links.new(tc.outputs['Object'], n_grain.inputs['Vector'])

    n_pore = nt.nodes.new('ShaderNodeTexNoise')
    n_pore.inputs['Scale'].default_value = 78.0; n_pore.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_pore.inputs['Vector'])

    r_scl = nt.nodes.new('ShaderNodeMapRange'); r_scl.clamp = True
    r_scl.inputs['From Min'].default_value = 0.28; r_scl.inputs['From Max'].default_value = 0.74
    r_scl.inputs['To Min'].default_value = 0.32; r_scl.inputs['To Max'].default_value = 0.68
    nt.links.new(n_grain.outputs['Fac'], r_scl.inputs['Value'])

    r_eye = nt.nodes.new('ShaderNodeMix'); r_eye.data_type = 'FLOAT'
    nt.links.new(is_iris.outputs['Value'], r_eye.inputs['Factor'])
    nt.links.new(r_scl.outputs['Result'], r_eye.inputs[2])
    r_eye.inputs[3].default_value = 0.48

    r_final = nt.nodes.new('ShaderNodeMix'); r_final.data_type = 'FLOAT'
    nt.links.new(val_disg.outputs[0], r_final.inputs['Factor'])
    nt.links.new(r_eye.outputs[0], r_final.inputs[2])
    r_final.inputs[3].default_value = 0.88
    nt.links.new(r_final.outputs[0], bsdf.inputs['Roughness'])

    # Patchy wet tear-film Coat & Specular ONLY on sclera (high-frequency breakup -> ZERO uniform plastic sheen!)
    not_iris = nt.nodes.new('ShaderNodeMath'); not_iris.operation = 'SUBTRACT'; not_iris.inputs[0].default_value = 1.0
    nt.links.new(is_iris.outputs['Value'], not_iris.inputs[1])
    if 'Specular IOR Level' in bsdf.inputs:
        spec_m = nt.nodes.new('ShaderNodeMix'); spec_m.data_type = 'FLOAT'
        nt.links.new(is_iris.outputs['Value'], spec_m.inputs['Factor'])
        spec_m.inputs[2].default_value = 0.34  # Restrained organic sclera specular (NOT shiny plastic!)
        spec_m.inputs[3].default_value = 0.04  # Recessed iris/pupil stays crisp & glare-free under glass CorneaDome!
        nt.links.new(spec_m.outputs[0], bsdf.inputs['Specular IOR Level'])
    if 'Coat Weight' in bsdf.inputs:
        c_patch = nt.nodes.new('ShaderNodeMapRange'); c_patch.clamp = True
        c_patch.inputs['From Min'].default_value = 0.48; c_patch.inputs['From Max'].default_value = 0.72
        c_patch.inputs['To Min'].default_value = 0.04; c_patch.inputs['To Max'].default_value = 0.36
        nt.links.new(n_grain.outputs['Fac'], c_patch.inputs['Value'])
        c_s = nt.nodes.new('ShaderNodeMath'); c_s.operation = 'MULTIPLY'
        nt.links.new(not_iris.outputs['Value'], c_s.inputs[0])
        nt.links.new(inv_disg.outputs['Value'], c_s.inputs[1])
        c_sc = nt.nodes.new('ShaderNodeMath'); c_sc.operation = 'MULTIPLY'
        nt.links.new(c_s.outputs['Value'], c_sc.inputs[0])
        nt.links.new(c_patch.outputs['Result'], c_sc.inputs[1])
        nt.links.new(c_sc.outputs['Value'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.14

    # SSS strictly masked to sclera ONLY (`0.0` inside iris/pupil — ZERO white light bleed into pupil!)
    if 'Subsurface Weight' in bsdf.inputs:
        sss_m = nt.nodes.new('ShaderNodeMath'); sss_m.operation = 'MULTIPLY'; sss_m.inputs[1].default_value = 0.22
        nt.links.new(not_iris.outputs['Value'], sss_m.inputs[0])
        nt.links.new(sss_m.outputs['Value'], bsdf.inputs['Subsurface Weight'])
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = sss_scale
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (0.85, 0.14, 0.10)

    # Multi-scale bump: bulging 3D arterial trunks + fine organic fibrous tissue pores (strictly masked OUT of iris!)
    b_str = nt.nodes.new('ShaderNodeMath'); b_str.operation = 'MULTIPLY'
    nt.links.new(not_iris.outputs['Value'], b_str.inputs[0])
    nt.links.new(inv_disg.outputs['Value'], b_str.inputs[1])
    b_sc = nt.nodes.new('ShaderNodeMath'); b_sc.operation = 'MULTIPLY'; b_sc.inputs[1].default_value = 0.46
    nt.links.new(b_str.outputs['Value'], b_sc.inputs[0])
    b_pore_sc = nt.nodes.new('ShaderNodeMath'); b_pore_sc.operation = 'MULTIPLY'; b_pore_sc.inputs[1].default_value = 0.18
    nt.links.new(b_str.outputs['Value'], b_pore_sc.inputs[0])

    bump_v = nt.nodes.new('ShaderNodeBump')
    bump_v.inputs['Distance'].default_value = 0.030
    nt.links.new(b_sc.outputs['Value'], bump_v.inputs['Strength'])
    nt.links.new(sep_v.outputs['Blue'], bump_v.inputs['Height'])

    bump_p = nt.nodes.new('ShaderNodeBump')
    bump_p.inputs['Distance'].default_value = 0.008
    nt.links.new(b_pore_sc.outputs['Value'], bump_p.inputs['Strength'])
    nt.links.new(n_pore.outputs['Fac'], bump_p.inputs['Height'])
    nt.links.new(bump_v.outputs['Normal'], bump_p.inputs['Normal'])
    nt.links.new(bump_p.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_v3_sclera_mat(name='EoC_V4_P2_ScleraMat'):
    """V8 Gritty Weathered Phase 2 Sclera (`ref_05`!): mottled organic tissue, bulging arteries & micro-pore breakup!"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    t_vasc = nt.nodes.new('ShaderNodeTexImage')
    t_vasc.image = _generate_directed_vascular_map('eoc_v7_p2_sclera_2k.png', mode='p2', seed=20260702)
    nt.links.new(tc.outputs['UV'], t_vasc.inputs['Vector'])

    sep_v = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(t_vasc.outputs['Color'], sep_v.inputs['Color'])

    n_mot = nt.nodes.new('ShaderNodeTexNoise')
    n_mot.inputs['Scale'].default_value = 4.5; n_mot.inputs['Detail'].default_value = 9.0; n_mot.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n_mot.inputs['Vector'])

    n_grain = nt.nodes.new('ShaderNodeTexNoise')
    n_grain.inputs['Scale'].default_value = 24.0; n_grain.inputs['Detail'].default_value = 12.0; n_grain.inputs['Roughness'].default_value = 0.78; n_grain.inputs['Distortion'].default_value = 0.9
    nt.links.new(tc.outputs['Object'], n_grain.inputs['Vector'])

    n_pore = nt.nodes.new('ShaderNodeTexNoise')
    n_pore.inputs['Scale'].default_value = 72.0; n_pore.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_pore.inputs['Vector'])

    # Crisp cold pale sclera (#7a827b -> #aeb6ae -> #cfd6ce) so vivid crimson veins POP without looking murky grey!
    s_ramp = nt.nodes.new('ShaderNodeValToRGB')
    s_ramp.color_ramp.elements[0].position = 0.24; s_ramp.color_ramp.elements[0].color = hex_rgba('#7c847d')
    e_m = s_ramp.color_ramp.elements.new(0.55); e_m.color = hex_rgba('#b0b8b0')
    s_ramp.color_ramp.elements[2].position = 0.86; s_ramp.color_ramp.elements[2].color = hex_rgba('#d1d7d0')
    nt.links.new(n_mot.outputs['Fac'], s_ramp.inputs['Fac'])

    # Subtle dirty mottled micro-grime darkening in fine tissue grain
    dirt_m = nt.nodes.new('ShaderNodeMapRange'); dirt_m.clamp = True
    dirt_m.inputs['From Min'].default_value = 0.25; dirt_m.inputs['From Max'].default_value = 0.75
    dirt_m.inputs['To Min'].default_value = 0.84; dirt_m.inputs['To Max'].default_value = 1.04
    nt.links.new(n_grain.outputs['Fac'], dirt_m.inputs['Value'])
    mix_dirt = nt.nodes.new('ShaderNodeMix'); mix_dirt.data_type = 'RGBA'; mix_dirt.blend_type = 'MULTIPLY'; mix_dirt.inputs['Factor'].default_value = 1.0
    nt.links.new(s_ramp.outputs['Color'], mix_dirt.inputs[6]); nt.links.new(dirt_m.outputs['Result'], mix_dirt.inputs[7])

    mix_br = nt.nodes.new('ShaderNodeMix'); mix_br.data_type = 'RGBA'
    nt.links.new(sep_v.outputs['Green'], mix_br.inputs['Factor'])
    nt.links.new(mix_dirt.outputs[2], mix_br.inputs[6])
    mix_br.inputs[7].default_value = hex_rgba('#850a11')

    # Crisp 2-tier fresh arterial blood-red vessels (tight red capillary blush + razor-sharp crimson vessel core!)
    vein_halo = nt.nodes.new('ShaderNodeMapRange'); vein_halo.clamp = True
    vein_halo.inputs['From Min'].default_value = 0.06; vein_halo.inputs['From Max'].default_value = 0.52
    vein_halo.inputs['To Min'].default_value = 0.0; vein_halo.inputs['To Max'].default_value = 0.56
    nt.links.new(sep_v.outputs['Red'], vein_halo.inputs['Value'])

    mix_halo = nt.nodes.new('ShaderNodeMix'); mix_halo.data_type = 'RGBA'
    nt.links.new(vein_halo.outputs['Result'], mix_halo.inputs['Factor'])
    nt.links.new(mix_br.outputs[2], mix_halo.inputs[6])
    mix_halo.inputs[7].default_value = hex_rgba('#b00c14')

    vein_core = nt.nodes.new('ShaderNodeMapRange'); vein_core.clamp = True
    vein_core.inputs['From Min'].default_value = 0.24; vein_core.inputs['From Max'].default_value = 0.62
    vein_core.inputs['To Min'].default_value = 0.0; vein_core.inputs['To Max'].default_value = 1.0
    nt.links.new(sep_v.outputs['Red'], vein_core.inputs['Value'])

    mix_vein = nt.nodes.new('ShaderNodeMix'); mix_vein.data_type = 'RGBA'
    nt.links.new(vein_core.outputs['Result'], mix_vein.inputs['Factor'])
    nt.links.new(mix_halo.outputs[2], mix_vein.inputs[6])
    mix_vein.inputs[7].default_value = hex_rgba('#850208')
    nt.links.new(mix_vein.outputs[2], bsdf.inputs['Base Color'])

    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.30  # Eliminates broad vinyl/plastic glare!

    # High-frequency gritty roughness breakup (`0.38..0.78`)
    r_rough = nt.nodes.new('ShaderNodeMapRange'); r_rough.clamp = True
    r_rough.inputs['From Min'].default_value = 0.28; r_rough.inputs['From Max'].default_value = 0.74
    r_rough.inputs['To Min'].default_value = 0.38; r_rough.inputs['To Max'].default_value = 0.78
    nt.links.new(n_grain.outputs['Fac'], r_rough.inputs['Value'])
    nt.links.new(r_rough.outputs['Result'], bsdf.inputs['Roughness'])

    # Patchy wet mucus specks ONLY on isolated wet pockets (ZERO broad plastic gloss coat!)
    if 'Coat Weight' in bsdf.inputs:
        c_wt = nt.nodes.new('ShaderNodeMapRange'); c_wt.clamp = True
        c_wt.inputs['From Min'].default_value = 0.54; c_wt.inputs['From Max'].default_value = 0.78
        c_wt.inputs['To Min'].default_value = 0.0; c_wt.inputs['To Max'].default_value = 0.34
        nt.links.new(n_grain.outputs['Fac'], c_wt.inputs['Value'])
        nt.links.new(c_wt.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.12

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.18
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = 0.11
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (0.85, 0.14, 0.10)

    # 3-Tier Gritty Sclera Bump: bulging arterial vessels + crinkled membrane grain + micro tissue pores!
    b_v = nt.nodes.new('ShaderNodeBump')
    b_v.inputs['Strength'].default_value = 0.54
    b_v.inputs['Distance'].default_value = 0.032
    nt.links.new(sep_v.outputs['Blue'], b_v.inputs['Height'])

    b_g = nt.nodes.new('ShaderNodeBump')
    b_g.inputs['Strength'].default_value = 0.34
    b_g.inputs['Distance'].default_value = 0.014
    nt.links.new(n_grain.outputs['Fac'], b_g.inputs['Height'])
    nt.links.new(b_v.outputs['Normal'], b_g.inputs['Normal'])

    b_p = nt.nodes.new('ShaderNodeBump')
    b_p.inputs['Strength'].default_value = 0.22
    b_p.inputs['Distance'].default_value = 0.005
    nt.links.new(n_pore.outputs['Fac'], b_p.inputs['Height'])
    nt.links.new(b_g.outputs['Normal'], b_p.inputs['Normal'])
    nt.links.new(b_p.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_v3_visceral_flesh_mat(name='EoC_V4_VisceralFleshMat', sss_scale=0.10):
    """
    V8 HYPER-GRITTY ANTI-PLASTIC HORROR FLESH (`ref_05` exact!):
      - Desaturated necrotic raw-meat & pale stretched sinew (`#070102 -> #24090c -> #431b1f -> #6e4c4e`) — ZERO ketchup/silicone red!
      - 3-Tier high-frequency crinkled tissue relief (`Scale 9` macro lumps + `Scale 28` crinkled sinew + `Scale 92` raw meat pores!)
      - High-frequency patchy roughness (`0.60..0.90` dry-matte gritty flesh + tiny pinprick `0.18` wet mucus glints!) -> ZERO plastic sheen!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    geom = nt.nodes.new('ShaderNodeNewGeometry')

    mp_str = nt.nodes.new('ShaderNodeMapping')
    mp_str.inputs['Scale'].default_value = (11.5, 2.4, 11.5)  # Object-space Y-stretched raw muscle striations across cap, gums & tendrils!
    nt.links.new(tc.outputs['Object'], mp_str.inputs['Vector'])

    n_fiber = nt.nodes.new('ShaderNodeTexNoise')
    n_fiber.inputs['Scale'].default_value = 2.6
    n_fiber.inputs['Detail'].default_value = 12.0
    n_fiber.inputs['Roughness'].default_value = 0.78
    n_fiber.inputs['Distortion'].default_value = 2.8
    nt.links.new(mp_str.outputs['Vector'], n_fiber.inputs['Vector'])

    n_clot = nt.nodes.new('ShaderNodeTexNoise')
    n_clot.inputs['Scale'].default_value = 7.5
    n_clot.inputs['Detail'].default_value = 12.0
    n_clot.inputs['Roughness'].default_value = 0.76
    n_clot.inputs['Distortion'].default_value = 2.2
    nt.links.new(tc.outputs['Object'], n_clot.inputs['Vector'])

    n_wrinkle = nt.nodes.new('ShaderNodeTexNoise')
    n_wrinkle.inputs['Scale'].default_value = 22.0
    n_wrinkle.inputs['Detail'].default_value = 12.0
    n_wrinkle.inputs['Roughness'].default_value = 0.84
    n_wrinkle.inputs['Distortion'].default_value = 2.4
    nt.links.new(tc.outputs['Object'], n_wrinkle.inputs['Vector'])

    n_micro = nt.nodes.new('ShaderNodeTexNoise')
    n_micro.inputs['Scale'].default_value = 78.0
    n_micro.inputs['Detail'].default_value = 10.0
    nt.links.new(tc.outputs['Object'], n_micro.inputs['Vector'])

    # Geometry Pointiness crevice occlusion: deep folds dark clotted blood, raised ridges raw sinew!
    pt_map = nt.nodes.new('ShaderNodeMapRange'); pt_map.clamp = True
    pt_map.inputs['From Min'].default_value = 0.460; pt_map.inputs['From Max'].default_value = 0.545
    pt_map.inputs['To Min'].default_value = 0.0; pt_map.inputs['To Max'].default_value = 1.0
    nt.links.new(geom.outputs['Pointiness'], pt_map.inputs['Value'])

    # High-contrast stretched muscle-fiber + clotted-blood bands (survives 16spp OptiX denoiser cleanly!)
    fib_c = nt.nodes.new('ShaderNodeMapRange'); fib_c.clamp = True
    fib_c.inputs['From Min'].default_value = 0.30; fib_c.inputs['From Max'].default_value = 0.72
    fib_c.inputs['To Min'].default_value = 0.0; fib_c.inputs['To Max'].default_value = 1.0
    nt.links.new(n_fiber.outputs['Fac'], fib_c.inputs['Value'])

    clot_c = nt.nodes.new('ShaderNodeMapRange'); clot_c.clamp = True
    clot_c.inputs['From Min'].default_value = 0.32; clot_c.inputs['From Max'].default_value = 0.70
    clot_c.inputs['To Min'].default_value = 0.0; clot_c.inputs['To Max'].default_value = 1.0
    nt.links.new(n_clot.outputs['Fac'], clot_c.inputs['Value'])

    m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY_ADD'; m1.inputs[1].default_value = 0.46
    nt.links.new(fib_c.outputs['Result'], m1.inputs[0])
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.28
    nt.links.new(clot_c.outputs['Result'], m2.inputs[0])
    nt.links.new(m2.outputs['Value'], m1.inputs[2])

    m3 = nt.nodes.new('ShaderNodeMath'); m3.operation = 'MULTIPLY_ADD'; m3.inputs[1].default_value = 0.36
    nt.links.new(pt_map.outputs['Result'], m3.inputs[0])
    nt.links.new(m1.outputs['Value'], m3.inputs[2])

    # Rich, unmistakable arterial blood-red raw muscle, clotted dark crevices & stretched sinew fibers!
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    e0 = ramp.color_ramp.elements[0]; e0.position = 0.22; e0.color = hex_rgba('#160002')  # Clotted deep venous blood crevice
    e1 = ramp.color_ramp.elements.new(0.46); e1.color = hex_rgba('#4e0308')              # Rich dark arterial blood-flesh
    e2 = ramp.color_ramp.elements.new(0.68); e2.color = hex_rgba('#8a0810')              # Vivid raw crimson torn muscle/gums!
    e3 = ramp.color_ramp.elements[3]; e3.position = 0.88; e3.color = hex_rgba('#b51e25')  # Raw arterial crimson-pink sinew fiber ridge!
    nt.links.new(m3.outputs['Value'], ramp.inputs['Fac'])

    # Break up color further with high-frequency wrinkled crevice darkening (keeps rich red saturation, ZERO muddy grey!)
    wr_col = nt.nodes.new('ShaderNodeMapRange'); wr_col.clamp = True
    wr_col.inputs['From Min'].default_value = 0.28; wr_col.inputs['From Max'].default_value = 0.72
    wr_col.inputs['To Min'].default_value = 0.56; wr_col.inputs['To Max'].default_value = 1.15
    nt.links.new(n_wrinkle.outputs['Fac'], wr_col.inputs['Value'])
    mix_wc = nt.nodes.new('ShaderNodeMix'); mix_wc.data_type = 'RGBA'; mix_wc.blend_type = 'MULTIPLY'; mix_wc.inputs['Factor'].default_value = 1.0
    nt.links.new(ramp.outputs['Color'], mix_wc.inputs[6]); nt.links.new(wr_col.outputs['Result'], mix_wc.inputs[7])
    nt.links.new(mix_wc.outputs[2], bsdf.inputs['Base Color'])

    bsdf.inputs['Emission Strength'].default_value = 0.0
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.20  # ZERO broad silicone/vinyl reflection!

    # High-frequency gritty matte-to-damp roughness breakup (`0.54..0.90`!)
    r_map = nt.nodes.new('ShaderNodeMapRange'); r_map.clamp = True
    r_map.inputs['From Min'].default_value = 0.28; r_map.inputs['From Max'].default_value = 0.74
    r_map.inputs['To Min'].default_value = 0.54; r_map.inputs['To Max'].default_value = 0.90
    nt.links.new(n_wrinkle.outputs['Fac'], r_map.inputs['Value'])
    nt.links.new(r_map.outputs['Result'], bsdf.inputs['Roughness'])

    # Scattered wet blood micro-glints ONLY along sharp wrinkled sinew pockets (65% dry `0.0` coat -> ZERO smooth plastic sheen!)
    if 'Coat Weight' in bsdf.inputs:
        c_wt = nt.nodes.new('ShaderNodeMapRange'); c_wt.clamp = True
        c_wt.inputs['From Min'].default_value = 0.56; c_wt.inputs['From Max'].default_value = 0.72
        c_wt.inputs['To Min'].default_value = 0.0; c_wt.inputs['To Max'].default_value = 0.58
        nt.links.new(n_wrinkle.outputs['Fac'], c_wt.inputs['Value'])
        nt.links.new(c_wt.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.09

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.14  # Lower SSS stops gummy-candy waxiness!
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = sss_scale * 0.75
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (0.80, 0.10, 0.06)

    # 3-Tier High-Frequency Torn Tissue Relief Bump (macro muscle lumps -> crinkled sinew folds -> raw flesh pores!)
    b_lo = nt.nodes.new('ShaderNodeBump')
    b_lo.inputs['Strength'].default_value = 0.92
    b_lo.inputs['Distance'].default_value = 0.044
    nt.links.new(m1.outputs['Value'], b_lo.inputs['Height'])

    b_mid = nt.nodes.new('ShaderNodeBump')
    b_mid.inputs['Strength'].default_value = 0.74
    b_mid.inputs['Distance'].default_value = 0.018
    nt.links.new(n_wrinkle.outputs['Fac'], b_mid.inputs['Height'])
    nt.links.new(b_lo.outputs['Normal'], b_mid.inputs['Normal'])

    b_hi = nt.nodes.new('ShaderNodeBump')
    b_hi.inputs['Strength'].default_value = 0.42
    b_hi.inputs['Distance'].default_value = 0.006
    nt.links.new(n_micro.outputs['Fac'], b_hi.inputs['Height'])
    nt.links.new(b_mid.outputs['Normal'], b_hi.inputs['Normal'])
    nt.links.new(b_hi.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_v3_fluted_fang_mat(name='EoC_V4_FlutedFangMat'):
    """
    V4 Weathered Fluted Bone Fangs (`ref_05`!):
      - EXPANDED blood-crusted necrotic gum-root staining across `UV.y in [0.0, 0.42]` so bloody tooth collars
        are vividly visible right where fangs emerge from the pleated gums!
      - Deep longitudinal enamel groove grime + matte-satin aged bone roughness (`0.36..0.60`), ZERO glow!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs['Vector'])

    mp_fl = nt.nodes.new('ShaderNodeMapping')
    mp_fl.inputs['Scale'].default_value = (26.0, 2.4, 1.0)
    nt.links.new(tc.outputs['UV'], mp_fl.inputs['Vector'])

    n_flute = nt.nodes.new('ShaderNodeTexNoise')
    n_flute.inputs['Scale'].default_value = 4.2
    n_flute.inputs['Detail'].default_value = 9.0
    n_flute.inputs['Roughness'].default_value = 0.72
    nt.links.new(mp_fl.outputs['Vector'], n_flute.inputs['Vector'])

    n_wear = nt.nodes.new('ShaderNodeTexNoise')
    n_wear.inputs['Scale'].default_value = 18.0; n_wear.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_wear.inputs['Vector'])

    # Perturb root-to-tip stain boundary organically with vertical streaks
    st_off = nt.nodes.new('ShaderNodeMath'); st_off.operation = 'MULTIPLY_ADD'
    st_off.inputs[1].default_value = 0.14; st_off.inputs[2].default_value = -0.07
    nt.links.new(n_flute.outputs['Fac'], st_off.inputs[0])

    v_stain = nt.nodes.new('ShaderNodeMath'); v_stain.operation = 'ADD'; v_stain.use_clamp = True
    nt.links.new(sep.outputs['Y'], v_stain.inputs[0])
    nt.links.new(st_off.outputs['Value'], v_stain.inputs[1])

    # Deep dried blood gum-collar (0..0.28) -> dark brown tartar (0.42) -> aged yellowed dentin (0.62) -> cold weathered ivory tip!
    cr = nt.nodes.new('ShaderNodeValToRGB')
    e0 = cr.color_ramp.elements[0]; e0.position = 0.16; e0.color = hex_rgba('#240507')
    e1 = cr.color_ramp.elements.new(0.34); e1.color = hex_rgba('#572d20')
    e2 = cr.color_ramp.elements.new(0.56); e2.color = hex_rgba('#8a7b5c')
    e3 = cr.color_ramp.elements[3]; e3.position = 0.88; e3.color = hex_rgba('#bfb7a1')
    nt.links.new(v_stain.outputs['Value'], cr.inputs['Fac'])

    grime_map = nt.nodes.new('ShaderNodeMapRange'); grime_map.clamp = True
    grime_map.inputs['From Min'].default_value = 0.25; grime_map.inputs['From Max'].default_value = 0.65
    grime_map.inputs['To Min'].default_value = 0.48; grime_map.inputs['To Max'].default_value = 1.0
    nt.links.new(n_flute.outputs['Fac'], grime_map.inputs['Value'])

    mix_g = nt.nodes.new('ShaderNodeMix'); mix_g.data_type = 'RGBA'
    mix_g.blend_type = 'MULTIPLY'; mix_g.inputs['Factor'].default_value = 0.88
    nt.links.new(cr.outputs['Color'], mix_g.inputs[6])
    nt.links.new(grime_map.outputs['Result'], mix_g.inputs[7])
    nt.links.new(mix_g.outputs[2], bsdf.inputs['Base Color'])

    bsdf.inputs['Emission Strength'].default_value = 0.0
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.26  # Matte weathered bone (ZERO glossy plastic cones!)
    r_m = nt.nodes.new('ShaderNodeMapRange'); r_m.clamp = True
    r_m.inputs['From Min'].default_value = 0.25; r_m.inputs['From Max'].default_value = 0.78
    r_m.inputs['To Min'].default_value = 0.48; r_m.inputs['To Max'].default_value = 0.84
    nt.links.new(n_wear.outputs['Fac'], r_m.inputs['Value'])
    nt.links.new(r_m.outputs['Result'], bsdf.inputs['Roughness'])

    # Patchy wet saliva streaks ONLY on scattered pockets (ZERO uniform plastic clearcoat!)
    if 'Coat Weight' in bsdf.inputs:
        fc_wt = nt.nodes.new('ShaderNodeMapRange'); fc_wt.clamp = True
        fc_wt.inputs['From Min'].default_value = 0.56; fc_wt.inputs['From Max'].default_value = 0.78
        fc_wt.inputs['To Min'].default_value = 0.0; fc_wt.inputs['To Max'].default_value = 0.28
        nt.links.new(n_wear.outputs['Fac'], fc_wt.inputs['Value'])
        nt.links.new(fc_wt.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.09

    # Double-tier cracked enamel bump: deep longitudinal fissures + rough pitted bone wear!
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.78
    bump.inputs['Distance'].default_value = 0.024
    nt.links.new(n_flute.outputs['Fac'], bump.inputs['Height'])
    bump_w = nt.nodes.new('ShaderNodeBump')
    bump_w.inputs['Strength'].default_value = 0.36
    bump_w.inputs['Distance'].default_value = 0.008
    nt.links.new(n_wear.outputs['Fac'], bump_w.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bump_w.inputs['Normal'])
    nt.links.new(bump_w.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_v3_inner_throat_mat(name='EoC_V4_InnerThroatMat'):
    """Deep cavernous ribbed wet pharyngeal lining fading to 100% pitch-black zero-specular abyss (`ref_05`!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    depth_fade = nt.nodes.new('ShaderNodeMapRange'); depth_fade.clamp = True
    depth_fade.inputs['From Min'].default_value = -0.52
    depth_fade.inputs['From Max'].default_value = 0.16
    depth_fade.inputs['To Min'].default_value = 1.0
    depth_fade.inputs['To Max'].default_value = 0.0
    nt.links.new(sep.outputs['Y'], depth_fade.inputs['Value'])

    n_fold = nt.nodes.new('ShaderNodeTexNoise')
    n_fold.inputs['Scale'].default_value = 7.0; n_fold.inputs['Detail'].default_value = 10.0
    n_fold.inputs['Roughness'].default_value = 0.74; n_fold.inputs['Distortion'].default_value = 2.6
    nt.links.new(tc.outputs['Object'], n_fold.inputs['Vector'])

    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.25; cr.color_ramp.elements[0].color = hex_rgba('#080102')
    cr.color_ramp.elements[1].position = 0.80; cr.color_ramp.elements[1].color = hex_rgba('#220509')
    nt.links.new(n_fold.outputs['Fac'], cr.inputs['Fac'])

    mix_d = nt.nodes.new('ShaderNodeMix'); mix_d.data_type = 'RGBA'
    nt.links.new(depth_fade.outputs['Result'], mix_d.inputs['Factor'])
    mix_d.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(cr.outputs['Color'], mix_d.inputs[7])
    nt.links.new(mix_d.outputs[2], bsdf.inputs['Base Color'])

    r_m = nt.nodes.new('ShaderNodeMapRange'); r_m.clamp = True
    r_m.inputs['From Min'].default_value = 0.0; r_m.inputs['From Max'].default_value = 1.0
    r_m.inputs['To Min'].default_value = 1.0; r_m.inputs['To Max'].default_value = 0.42
    nt.links.new(depth_fade.outputs['Result'], r_m.inputs['Value'])
    nt.links.new(r_m.outputs['Result'], bsdf.inputs['Roughness'])

    if 'Specular IOR Level' in bsdf.inputs:
        s_m = nt.nodes.new('ShaderNodeMapRange'); s_m.clamp = True
        s_m.inputs['From Min'].default_value = 0.0; s_m.inputs['From Max'].default_value = 1.0
        s_m.inputs['To Min'].default_value = 0.0; s_m.inputs['To Max'].default_value = 0.16
        nt.links.new(depth_fade.outputs['Result'], s_m.inputs['Value'])
        nt.links.new(s_m.outputs['Result'], bsdf.inputs['Specular IOR Level'])

    if 'Coat Weight' in bsdf.inputs:
        c_m = nt.nodes.new('ShaderNodeMapRange'); c_m.clamp = True
        c_m.inputs['From Min'].default_value = 0.0; c_m.inputs['From Max'].default_value = 1.0
        c_m.inputs['To Min'].default_value = 0.0; c_m.inputs['To Max'].default_value = 0.14
        nt.links.new(depth_fade.outputs['Result'], c_m.inputs['Value'])
        nt.links.new(c_m.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.22

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.72; bump.inputs['Distance'].default_value = 0.038
    nt.links.new(n_fold.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_v3_saliva_mat(name='EoC_V4_SalivaMat'):
    """Fresnel edge-glint transparent mucous strands & hanging droplets (ZERO opaque white dental floss!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    lp = nt.nodes.new('ShaderNodeLightPath')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    glossy = nt.nodes.new('ShaderNodeBsdfGlossy')
    glossy.inputs['Color'].default_value = hex_rgba('#e2f0ec')
    glossy.inputs['Roughness'].default_value = 0.035

    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.32
    f_map = nt.nodes.new('ShaderNodeMapRange'); f_map.clamp = True
    f_map.inputs['From Min'].default_value = 0.0; f_map.inputs['From Max'].default_value = 1.0
    f_map.inputs['To Min'].default_value = 0.07; f_map.inputs['To Max'].default_value = 0.42
    nt.links.new(lw.outputs['Facing'], f_map.inputs['Value'])

    mix_s = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(f_map.outputs['Result'], mix_s.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix_s.inputs[1])
    nt.links.new(glossy.outputs['BSDF'], mix_s.inputs[2])

    mix_sh = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mix_sh.inputs['Fac'])
    nt.links.new(mix_s.outputs['Shader'], mix_sh.inputs[1])
    nt.links.new(transp.outputs['BSDF'], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs['Shader'], out.inputs['Surface'])
    return mat


def refine_phase1_eyeball_mat_v3(mat_eoc):
    """Kept for backward compatibility if any legacy caller still passes `EoC_V2_Boss_Mat`."""
    pass


# ==============================================================================
# 2. DUAL-LAYER BIOLOGICAL EYEBALL BUILDER (Phase 1 & Servants!)
# ==============================================================================

def _build_dual_layer_eyeball_meshes(name_prefix, mat_inner, mat_pupil, mat_cornea, col, parent):
    """
    Build true anatomical Dual-Layer Eyeball (eliminating cataract glare & UV pole starburst 100%!):
      1. `EyeballInner`: continuous sclera + gently concave recessed iris disk (r_xz < 0.45) + deeply recessed hollow
         pitch-black light-trapping pupil cavity (r_xz < 0.165, mat 1 = zero-SSS zero-specular black!)
      2. `CorneaDome`: smooth protruding refractive corneal cap (`r_xz < 0.48`, floating specular highlights!)
    """
    # --- A. EyeballInner Mesh ---
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new('UVMap')
    u_segs, v_segs = 88, 56
    grid = []
    for iv in range(v_segs + 1):
        vf = iv / v_segs
        theta = vf * math.pi  # 0 at +Y rear -> pi at -Y front pupil center
        y_base = math.cos(theta)
        r_ring = math.sin(theta)
        row = []
        for iu in range(u_segs + 1):
            uf = iu / u_segs
            phi = uf * 2.0 * math.pi
            x = r_ring * math.cos(phi)
            z = r_ring * math.sin(phi)
            y = y_base
            if y < -0.5:
                r_xz = math.hypot(x, z)
                if r_xz < 0.45:
                    # Concave anatomical iris basin sitting BEHIND corneal dome (`y` pushes gently INWARD +Y!)
                    iris_dip = 0.085 * (1.0 - (r_xz / 0.45) ** 2)
                    y += iris_dip
                if r_xz < 0.17:
                    # Deep hollow light-trapping pupil cup!
                    pup_dip = 0.135 * (1.0 - (r_xz / 0.17) ** 2)
                    y += pup_dip
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iv in range(v_segs):
        v0, v1 = iv / v_segs, (iv + 1) / v_segs
        for iu in range(u_segs):
            u0, u1 = iu / u_segs, (iu + 1) / u_segs
            va, vb, vc, vd = grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]
            try:
                f = bm.faces.new((va, vb, vc, vd))
                for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_l].uv = uv
                # Assign pure black zero-SSS pupil abyss material strictly inside pupil cup!
                mid_c = (va.co + vb.co + vc.co + vd.co) * 0.25
                f.material_index = 1 if (mid_c.y < -0.5 and math.hypot(mid_c.x, mid_c.z) < 0.162) else 0
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    m_in = bpy.data.meshes.new(name_prefix + '_EyeballMesh')
    bm.to_mesh(m_in); bm.free()
    m_in.materials.append(mat_inner)
    m_in.materials.append(mat_pupil)
    o_in = bpy.data.objects.new(name_prefix + '_Eyeball', m_in)
    set_smooth(o_in)
    o_in.parent = parent
    col.objects.link(o_in)

    # --- B. Separate Protruding Glass CorneaDome (r_xz <= 0.475 at -Y front!) ---
    bm_c = bmesh.new()
    cu_segs, cv_segs = 56, 16
    c_grid = []
    max_th = math.asin(0.475)  # ~28.4 deg from -Y optical axis
    for iv in range(cv_segs + 1):
        vf = iv / cv_segs  # 0 = corneal pole (-Y) -> 1 = corneal limbus edge flushing cleanly onto sclera!
        ang = vf * max_th
        r_xz = math.sin(ang)
        # Smooth anatomical corneal bulge (+0.072 proud at center, meeting sclera flush at vf=1.0!)
        bulge = 0.072 * (math.cos(vf * math.pi * 0.5) ** 1.35)
        y = -math.cos(ang) - bulge
        row = []
        for iu in range(cu_segs):
            phi = (iu / cu_segs) * 2.0 * math.pi
            row.append(bm_c.verts.new((r_xz * math.cos(phi), y, r_xz * math.sin(phi))))
        c_grid.append(row)

    for iv in range(cv_segs):
        for iu in range(cu_segs):
            inext = (iu + 1) % cu_segs
            va, vb = c_grid[iv][iu], c_grid[iv][inext]
            vc, vd = c_grid[iv + 1][inext], c_grid[iv + 1][iu]
            try:
                bm_c.faces.new((va, vd, vc, vb))
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm_c, verts=bm_c.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces[:])
    m_cor = bpy.data.meshes.new(name_prefix + '_CorneaMesh')
    bm_c.to_mesh(m_cor); bm_c.free()
    m_cor.materials.append(mat_cornea)
    o_cor = bpy.data.objects.new(name_prefix + '_CorneaDome', m_cor)
    set_smooth(o_cor)
    o_cor.parent = parent
    col.objects.link(o_cor)
    return o_in, o_cor


# ==============================================================================
# 3. HOLE-FREE REAR MUSCULAR COLLAR + FLARED BUTTRESS RIGGED TENDRILS
# ==============================================================================

def _add_organic_tendril_tube(bm, uv_layer, pts, rads, n_sides=10, flatten=1.0, knottiness=0.11,
                              seed=0, v_weights_out=None, bone_chain_names=None, u_t_offset=0.0, u_t_scale=1.0,
                              lock_root_u=0.14):
    """Extrude smooth gnarled organic tendril with flared deeply-anchored root & exact multi-bone weights!"""
    n_steps = len(pts) - 1
    rings = []
    tang0 = (pts[1] - pts[0]).normalized()
    ref_up = Vector((0, 0, 1)) if abs(tang0.z) < 0.92 else Vector((1, 0, 0))
    s1 = tang0.cross(ref_up).normalized()
    s2 = tang0.cross(s1).normalized()

    for i, p in enumerate(pts):
        u_local = i / max(1, n_steps)
        u_global = min(1.0, u_t_offset + u_local * u_t_scale)
        tang = (pts[min(i + 1, n_steps)] - pts[max(i - 1, 0)]).normalized()
        s1 = (s1 - tang * s1.dot(tang))
        if s1.length < 1e-4:
            ref_up = Vector((0, 0, 1)) if abs(tang.z) < 0.92 else Vector((1, 0, 0))
            s1 = tang.cross(ref_up)
        s1.normalize()
        s2 = tang.cross(s1).normalized()

        tw = u_local * 2.0 + seed * 0.7
        ct, st = math.cos(tw), math.sin(tw)
        b1 = s1 * ct + s2 * st
        b2 = -s1 * st + s2 * ct

        knot = 1.0 + knottiness * math.sin(u_local * 13.0 + seed * 1.9) + (knottiness * 0.45) * math.cos(u_local * 21.0 - seed)
        r_base = rads[i] * knot

        ring = []
        for k in range(n_sides):
            ang = 2.0 * math.pi * k / n_sides
            ridge = 1.0 + 0.10 * math.sin(ang * 3.0 + seed) + 0.05 * math.cos(ang * 5.0 + u_local * 5.0)
            v = bm.verts.new(p + b1 * (math.cos(ang) * r_base * ridge) + b2 * (math.sin(ang) * r_base * ridge * flatten))
            ring.append(v)
            if v_weights_out is not None and bone_chain_names is not None:
                # Strict root lock (`u_global <= lock_root_u`) keeps tendril bases 100% buried in rear muscle collar!
                if u_global <= lock_root_u:
                    v_weights_out[v] = [('Root', 1.0)]
                else:
                    u_eff = (u_global - lock_root_u) / max(1e-4, 1.0 - lock_root_u)
                    n_b = len(bone_chain_names)
                    pos = u_eff * (n_b - 1)
                    i0 = min(n_b - 1, int(math.floor(pos)))
                    i1 = min(n_b - 1, i0 + 1)
                    frac = pos - i0
                    w_list = [(bone_chain_names[i0], 1.0)] if i0 == i1 else [(bone_chain_names[i0], 1.0 - frac), (bone_chain_names[i1], frac)]
                    if u_eff < 0.18:
                        rt_w = 1.0 - (u_eff / 0.18)
                        w_list = [('Root', rt_w)] + [(bn, w * (1.0 - rt_w)) for bn, w in w_list]
                    v_weights_out[v] = w_list
        rings.append(ring)

    for i in range(n_steps):
        v0, v1 = i / max(1, n_steps), (i + 1) / max(1, n_steps)
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            u0, u1 = k / n_sides, (k + 1) / n_sides
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv
    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))


def _add_hole_free_rear_muscle_collar(bm, uv_layer, v_weights, root_bone_name,
                                      collar_reach=1.06, conical_stump=0.14, n_u=64, n_v=20):
    """
    Build seamless, star-pinch-FREE, hole-FREE rear muscular optic-nerve collar:
      - Uses 8 sharp pointed muscular lobes reaching EXACTLY `th_peak = 1.32 rad` (`v = 0.420`) with clean
        scalloped valleys at `th_valley = 0.88 rad` (`v = 0.280`), aligned 1:1 with the 8 primary arterial trunks
        in `eoc_v7_*_sclera_2k.png` so every pointed meat lobe melts seamlessly forward into a thick branching artery!
    """
    c_rings = []
    for iv in range(n_v + 1):
        vf = iv / n_v  # 0 = smooth spherical apex ring (`theta=0.024`) -> 1 = pointed 8-lobe vascular-root rim!
        pole_fade = smoothstep(0.06, 0.34, vf)
        ring = []
        for iu in range(n_u):
            phi = (iu / n_u) * 2.0 * math.pi
            # Exact 8 sharp pointed fleshy tongues matching `v_collar_edge = (0.88 + 0.44 * lobe_wave) / pi`!
            lobe_wave = (0.5 + 0.5 * math.cos(phi * 8.0 - math.pi)) ** 1.7
            th_rim = 0.88 + 0.44 * lobe_wave  # Valley 0.88 rad (v=0.280) -> Pointed tip 1.32 rad (v=0.420)!
            th = lerp(0.024, th_rim, vf ** 1.12)
            sx, sz = math.sin(th) * math.cos(phi), math.sin(th) * math.sin(phi)
            cy = math.cos(th)
            if vf < 0.80:
                # Smooth Cartesian 3D organic muscle lumps (ZERO polar radial pinching!) + strictly >= 1.036!
                lump_3d = (0.022 * math.sin(sx * 6.5 + 0.7) * math.cos(sz * 6.5 - 0.4)
                           + 0.012 * math.sin((sx - sz) * 10.0 + cy * 5.0)) * pole_fade
                thick = lerp(1.065 + conical_stump, 1.042, (vf / 0.80) ** 1.2) + lump_3d
            else:
                # Long silky feather taper across the final 20% so pointed lobe tips melt FLUSH into the thick 2K arteries!
                u_edge = (vf - 0.80) / 0.20
                thick = lerp(1.042, 0.996, smoothstep(0.0, 1.0, u_edge))
            v = bm.verts.new((sx * thick, cy * thick, sz * thick))
            v_weights[v] = [(root_bone_name, 1.0)]
            ring.append(v)
        c_rings.append(ring)

    for iv in range(n_v):
        for iu in range(n_u):
            inext = (iu + 1) % n_u
            f = bm.faces.new((c_rings[iv][iu], c_rings[iv][inext], c_rings[iv + 1][inext], c_rings[iv + 1][iu]))
            for lp, uv in zip(f.loops, [(iu / n_u, iv / n_v), ((iu + 1) / n_u, iv / n_v),
                                        ((iu + 1) / n_u, (iv + 1) / n_v), (iu / n_u, (iv + 1) / n_v)]):
                lp[uv_layer].uv = uv

    # Tiny smooth spherical center cap (`r ~ 0.026`, completely smooth C² curvature -> ZERO star pinch!)
    f_cap = bm.faces.new(list(reversed(c_rings[0])))
    for lp in f_cap.loops:
        lp[uv_layer].uv = (lp.vert.co.x * 4.0 + 0.5, lp.vert.co.z * 4.0 + 0.5)


def build_rigged_tendril_system(name_prefix, arm_obj, root_bone_name, mat_flesh, col,
                                n_flank=6, n_ribbon=10, n_whip=12, rng_seed=303,
                                n_bones_per=4, collar_reach=1.12, conical_stump=0.14,
                                flank_crawl_forward=False, len_scale=1.0, rad_scale=1.0):
    """
    V5 Human Optic-Nerve & Extraocular-Muscle Backward-Streaming Tendrils (Phase 1, Phase 2 & Servants!):
      - Strictly modeled after real severed human optic nerve + 6 extraocular rectus muscles + retinal arteries,
        matching the official Terraria Eye of Cthulhu sprites:
          * Class A (`core` / optic nerve bundle): emerges from rear pole (`theta = 0.05..0.38`) streaming
            ALMOST DEAD STRAIGHT BACKWARD (`+Y`, `splay = 0.02..0.12`), slender ropy nerve stalks!
          * Class B (`ribbon` / extraocular torn muscle strips): hugs rear eyeball curve (`theta = 0.40..0.84`)
            and peels smoothly STRICTLY BACKWARD (`+Y`, `splay = -0.06..+0.14`) — ZERO 60° sea-urchin spikes!
          * Class C (`whip` / fine arterial threads & ragged rim shreds): long delicate backward-trailing blood
            vessels + short torn rim shreds right around the rear red tissue margin!
    """
    rng = random.Random(rng_seed)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    v_weights = {}

    _add_hole_free_rear_muscle_collar(
        bm, uv_layer, v_weights, root_bone_name,
        collar_reach=collar_reach, conical_stump=conical_stump
    )

    tendril_specs = []
    # Class A: Core Severed Optic-Nerve & Main Arterial Stalks (rear pole center -> straight backward `+Y`!)
    for i in range(n_flank):
        phi = (i / max(1, n_flank)) * 2.0 * math.pi + rng.uniform(-0.22, 0.22)
        is_center = (i == 0)
        tendril_specs.append({
            'tier': 'flank', 'phi': phi,
            'theta': rng.uniform(0.04, 0.14) if is_center else rng.uniform(0.16, 0.42),
            'length': rng.uniform(2.05, 2.85) * len_scale,
            'r_root': (rng.uniform(0.058, 0.072) if is_center else rng.uniform(0.038, 0.054)) * rad_scale,
            'splay': rng.uniform(0.01, 0.08) if is_center else rng.uniform(0.03, 0.14),
            'flatten': rng.uniform(0.76, 0.96),
            'knottiness': 0.12, 'has_fork': True, 'seed': rng.randint(1, 9999),
        })
    # Class B: Torn Extraocular Rectus Muscle Ribbons (hug rear sclera -> stream strictly BACKWARD `+Y`!)
    for i in range(n_ribbon):
        phi = ((i + 0.35) / max(1, n_ribbon)) * 2.0 * math.pi + rng.uniform(-0.18, 0.18)
        tendril_specs.append({
            'tier': 'ribbon', 'phi': phi, 'theta': rng.uniform(0.42, 0.86),
            'length': rng.uniform(1.65, 2.55) * len_scale,
            'r_root': rng.uniform(0.030, 0.048) * rad_scale,
            # Negative-to-slight splay makes side muscle strips curve gently INWARD behind the eye into a backward wake!
            'splay': rng.uniform(-0.12, 0.10),
            'flatten': rng.uniform(0.45, 0.68),
            'knottiness': 0.10, 'has_fork': (i % 2 == 0 and n_bones_per >= 4), 'seed': rng.randint(1, 9999),
        })
    # Class C: Fine Trailing Arterial Capillaries + Short Ragged Rear-Cap Shreds (Terraria sprite silhouette!)
    n_short = max(0, n_whip // 3)
    for i in range(n_whip):
        phi = ((i + 0.62) / max(1, n_whip)) * 2.0 * math.pi + rng.uniform(-0.24, 0.24)
        is_shred = (i >= n_whip - n_short and n_whip >= 6)
        tendril_specs.append({
            'tier': 'whip', 'phi': phi,
            'theta': rng.uniform(0.72, 1.02) if is_shred else rng.uniform(0.18, 0.90),
            'length': (rng.uniform(0.42, 0.82) if is_shred else rng.uniform(1.75, 2.95)) * len_scale,
            'r_root': (rng.uniform(0.016, 0.026) if is_shred else rng.uniform(0.013, 0.024)) * rad_scale,
            'splay': rng.uniform(0.04, 0.20) if is_shred else rng.uniform(-0.08, 0.12),
            'flatten': rng.uniform(0.72, 1.0),
            'knottiness': 0.08, 'has_fork': False, 'seed': rng.randint(1, 9999),
        })

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    ebones = arm_obj.data.edit_bones
    eb_root = ebones[root_bone_name]

    tendril_meta = []

    for idx, sp in enumerate(tendril_specs):
        phi, theta = sp['phi'], sp['theta']
        length, r_root = sp['length'], sp['r_root']
        splay, seed = sp['splay'], sp['seed']
        lrng = random.Random(seed)

        rad_dir = Vector((math.cos(phi), 0.0, math.sin(phi)))
        tan_dir = Vector((-math.sin(phi), 0.0, math.cos(phi)))

        n_steps = 16
        wf = lrng.uniform(1.4, 2.5)
        wa = lrng.uniform(0.08, 0.17)
        ph = lrng.uniform(0.0, 6.28)
        pts, rads = [], []

        if sp['tier'] == 'ribbon':
            # Real human extraocular rectus muscle geometry: anchors smoothly INSIDE rear collar -> hugs sclera
            # curve back toward +Y pole -> lifts off cleanly streaming STRAIGHT BACKWARD (`+Y`)!
            for s in range(n_steps + 1):
                u = s / n_steps
                if u <= 0.22:
                    uu = u / 0.22
                    th_c = lerp(theta, max(0.28, theta - 0.16), uu)
                    r_sph = lerp(0.84, 1.045, smoothstep(0.0, 0.85, uu))
                    p = Vector((math.sin(th_c) * math.cos(phi) * r_sph,
                                math.cos(th_c) * r_sph,
                                math.sin(th_c) * math.sin(phi) * r_sph))
                    rad = r_root * lerp(1.38, 1.02, uu)
                else:
                    uu = (u - 0.22) / 0.78
                    th_lift = max(0.28, theta - 0.16)
                    p_lift = Vector((math.sin(th_lift) * math.cos(phi) * 1.045,
                                     math.cos(th_lift) * 1.045,
                                     math.sin(th_lift) * math.sin(phi) * 1.045))
                    # Smooth tangential backward curve along `+Y` with gentle wake convergence!
                    out_r = length * splay * (uu ** 1.15)
                    back_y = length * (0.96 * uu + 0.16 * (uu ** 1.4))
                    sway_t = math.sin(uu * wf * math.pi + ph) * wa * uu
                    sway_n = math.cos(uu * wf * math.pi + ph * 0.7) * wa * 0.55 * uu
                    p = p_lift + rad_dir * (out_r + sway_n) + tan_dir * sway_t + Vector((0.0, back_y, 0.0))
                    rad = max(0.0035, r_root * 1.02 * ((1.0 - uu) ** 0.76))
                pts.append(p)
                rads.append(rad)
        else:
            # Core optic nerve stalks & fine arterial whips: buried cleanly in rear optic socket -> stream BACKWARD `+Y`!
            p_root = Vector((math.sin(theta) * math.cos(phi) * 0.82,
                             math.cos(theta) * 0.82,
                             math.sin(theta) * math.sin(phi) * 0.82))
            for s in range(n_steps + 1):
                u = s / n_steps
                out_r = length * splay * (u ** 1.15)
                back_y = length * (1.02 * u + 0.14 * (u ** 1.35))
                sway_t = math.sin(u * wf * math.pi + ph) * wa * u
                sway_n = math.cos(u * wf * math.pi + ph * 0.7) * wa * 0.55 * u
                p = p_root + rad_dir * (out_r + sway_n) + tan_dir * sway_t + Vector((0.0, back_y, 0.0))
                pts.append(p)
                # Subtle organic nerve-sheath root flare (1.32x — ZERO fat carrot cones!)
                buttress = 1.0 + 0.34 * math.exp(-((u - 0.12) / 0.14) ** 2)
                rads.append(max(0.0030, r_root * buttress * ((1.0 - u) ** 0.78)))

        # Create articulated bone chain along rest centerline (starting right at collar surface so tucked S02b leaves ZERO spikes!)
        chain_names = []
        prev_eb = eb_root
        start_step = 2 if sp['tier'] == 'ribbon' else 2
        for b_i in range(n_bones_per):
            i0 = int(round(lerp(start_step, n_steps, b_i / n_bones_per)))
            i1 = int(round(lerp(start_step, n_steps, (b_i + 1) / n_bones_per)))
            i1 = max(i0 + 1, min(n_steps, i1))
            bname = f'T_{idx:02d}_{b_i}'
            eb = ebones.new(bname)
            eb.head = pts[i0]
            eb.tail = pts[i1]
            eb.parent = prev_eb
            eb.use_connect = (b_i > 0)
            prev_eb = eb
            chain_names.append(bname)

        _add_organic_tendril_tube(
            bm, uv_layer, pts, rads, n_sides=10 if sp['tier'] != 'whip' else 8,
            flatten=sp['flatten'], knottiness=sp['knottiness'], seed=seed,
            v_weights_out=v_weights, bone_chain_names=chain_names,
            u_t_offset=0.0, u_t_scale=1.0, lock_root_u=(start_step / n_steps)
        )

        # Backward-trailing organic Y-fork nerve/vessel split (NEVER sticks sideways!)
        if sp['has_fork']:
            fork_idx = lrng.randint(7, 10)
            u_fork = fork_idx / n_steps
            p_f0 = pts[fork_idx]
            r_f0 = rads[fork_idx] * 0.78
            side_sign = 1.0 if lrng.random() > 0.5 else -1.0
            fork_len = length * lrng.uniform(0.32, 0.48)
            f_pts, f_rads = [], []
            n_f = 8
            tang_p = (pts[min(fork_idx + 1, n_steps)] - pts[max(fork_idx - 1, 0)]).normalized()
            for fs in range(n_f + 1):
                fu = fs / n_f
                p_f = (
                    p_f0
                    + tang_p * (fork_len * 0.30 * fu)
                    + rad_dir * (fork_len * 0.14 * (fu ** 1.3))
                    + tan_dir * (side_sign * fork_len * 0.24 * (fu ** 1.25))
                    + Vector((0.0, fork_len * 0.82 * fu, 0.0))
                )
                f_pts.append(p_f)
                f_rads.append(max(0.0028, r_f0 * ((1.0 - fu) ** 0.84)))
            _add_organic_tendril_tube(
                bm, uv_layer, f_pts, f_rads, n_sides=8, flatten=sp['flatten'], knottiness=0.08, seed=seed + 77,
                v_weights_out=v_weights, bone_chain_names=chain_names,
                u_t_offset=u_fork, u_t_scale=(1.0 - u_fork), lock_root_u=(start_step / n_steps)
            )

        tier_speed = 1.0 if sp['tier'] == 'flank' else (1.28 if sp['tier'] == 'ribbon' else 1.62)
        tier_amp = 1.0 if sp['tier'] == 'flank' else (1.22 if sp['tier'] == 'ribbon' else 1.48)
        tendril_meta.append({
            'bones': chain_names, 'tier': sp['tier'], 'phi': phi,
            'omega': lrng.uniform(2.0, 3.6) * tier_speed,
            'omega2': lrng.uniform(3.4, 5.8) * tier_speed,
            'phase': lrng.uniform(0.0, 2.0 * math.pi),
            'phase2': lrng.uniform(0.0, 2.0 * math.pi),
            'amp_x': math.radians(lrng.uniform(11.0, 19.0) * tier_amp),
            'amp_z': math.radians(lrng.uniform(12.0, 21.0) * tier_amp),
            'lag': lrng.uniform(0.75, 1.25),
        })

    bpy.ops.object.mode_set(mode='OBJECT')

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(f'{name_prefix}_RiggedFleshMesh')
    bm.verts.index_update()
    vert_weight_by_idx = {v.index: wl for v, wl in v_weights.items() if v.is_valid}
    bm.to_mesh(mesh)
    bm.free()

    flesh_obj = bpy.data.objects.new(f'{name_prefix}_RiggedFlesh', mesh)
    flesh_obj.data.materials.append(mat_flesh)
    set_smooth(flesh_obj)
    flesh_obj.parent = arm_obj
    col.objects.link(flesh_obj)

    vgroups = {}
    for vi, wl in vert_weight_by_idx.items():
        for bname, w in wl:
            if w <= 1e-4:
                continue
            vg = vgroups.get(bname)
            if vg is None:
                vg = flesh_obj.vertex_groups.new(name=bname)
                vgroups[bname] = vg
            vg.add([vi], w, 'REPLACE')

    mod_arm = flesh_obj.modifiers.new(name='TendrilArmature', type='ARMATURE')
    mod_arm.object = arm_obj
    mod_sub = flesh_obj.modifiers.new(name='FleshSubsurf', type='SUBSURF')
    mod_sub.levels = 1; mod_sub.render_levels = 1
    return flesh_obj, tendril_meta


def animate_rigged_tendrils(arm_obj, tendril_meta, frame_times, boss_pos_fn, boss_rot_fn,
                            energy_fn=None, unfurl_fn=None, sim_vel_fn=None):
    """Keyframe every tendril's bone chain independently with traveling root->tip waves + flight-wake drag!"""
    pbones = arm_obj.pose.bones
    for tm in tendril_meta:
        for bn in tm['bones']:
            pbones[bn].rotation_mode = 'XYZ'

    dt_eps = 1.0 / 30.0
    local_drags = []
    for t in frame_times:
        if sim_vel_fn is not None:
            vel_w = Vector(sim_vel_fn(t))
        else:
            p0 = Vector(boss_pos_fn(max(frame_times[0], t - dt_eps)))
            p1 = Vector(boss_pos_fn(min(frame_times[-1], t + dt_eps)))
            vel_w = (p1 - p0) / max(1e-4, min(frame_times[-1], t + dt_eps) - max(frame_times[0], t - dt_eps))
        rot_m = Euler(boss_rot_fn(t), 'XYZ').to_matrix().transposed()
        drag_l = -(rot_m @ vel_w)
        speed = vel_w.length
        drag_scale = min(1.0, speed / 20.0)
        local_drags.append((drag_l.normalized() * drag_scale if speed > 0.2 else Vector((0, 0, 0)), drag_scale))

    for f_idx, t in enumerate(frame_times):
        frame = f_idx + 1
        en = energy_fn(t) if energy_fn else 1.0
        unf = unfurl_fn(t) if unfurl_fn else 1.0
        drag_v, _ = local_drags[f_idx]
        tuck_rad = math.radians(42.0) * (1.0 - unf)

        for t_idx, tm in enumerate(tendril_meta):
            w1, w2 = tm['omega'], tm['omega2']
            p1, p2 = tm['phase'], tm['phase2']
            ax, az = tm['amp_x'], tm['amp_z']
            lag, phi = tm['lag'], tm['phi']
            n_b = max(1, len(tm['bones']) - 1)
            lat_drag = (-drag_v.x * math.sin(phi) + drag_v.z * math.cos(phi)) * math.radians(22.0)
            rad_drag = (drag_v.x * math.cos(phi) + drag_v.z * math.sin(phi)) * math.radians(18.0)

            # Smooth bone-chain unfurl (keeps rear muscular collar 100% locked at 1.0 scale — ZERO collar pop-out!)
            # `unf == 0.0` (S02b disguised moon): cleanly tucked inside socket (0.04 — ZERO spiky claws on moon!)
            # `unf in (0..0.35]` (S04a flashlight hit): whisper strands emerge & flinch out of cloud edge!
            # `unf -> 1.0` (S04b full reveal): all 28 long backward-streaming optic-nerve tendrils fully unfurl!
            is_whisper = (tm['tier'] == 'ribbon' and (t_idx % 2 == 0))
            if is_whisper:
                base_s = lerp(0.04, 1.0, min(1.0, unf * 1.45))
            else:
                base_s = lerp(0.04, 1.0, smoothstep(0.18, 1.0, unf))

            for s_i, bn in enumerate(tm['bones']):
                u_seg = s_i / n_b
                # Keep base bone gentle so tendril root buttresses stay seamlessly fused into muscle collar!
                root_hold = (0.18 if s_i == 0 else (0.38 + 0.62 * u_seg))
                seg_gain = root_hold * en * (0.28 + 0.72 * unf)
                wave_x = math.sin(w1 * t - lag * s_i + p1) + 0.35 * math.sin(w2 * t - lag * 1.4 * s_i + p2)
                wave_z = math.cos(w1 * 0.88 * t - lag * 1.1 * s_i + p2) + 0.30 * math.sin(w2 * 0.92 * t - lag * s_i + p1)

                rx = wave_x * ax * seg_gain + (rad_drag * root_hold if unf > 0.3 else 0.0)
                rz = wave_z * az * seg_gain + (lat_drag * root_hold if unf > 0.3 else 0.0)
                ry = math.sin(w1 * 0.6 * t - lag * 0.5 * s_i + p1) * math.radians(8.0) * seg_gain

                pb = pbones[bn]
                pb.rotation_euler = (rx, ry, rz)
                pb.keyframe_insert('rotation_euler', frame=frame)
                if unfurl_fn is not None and s_i == 0:
                    pb.scale = (base_s, base_s, base_s)
                    pb.keyframe_insert('scale', frame=frame)


# ==============================================================================
# 4. V4 SINGLE CONTINUOUS SKINNED PHASE 2 RIPPED-JAW EYEBALL (`ref_05`!)
# ==============================================================================

def _build_rim_anchored_fang_v5(name, p_root, d_axis, d_hook, length, base_r, curve_in, curve_side=0.0, seed=0):
    """
    V5 OUTER-RIM-ANCHORED FLUTED BONE FANG (Built directly in Armature local space at exact outer gum socket!):
      - `p_root` sits DEAD-CENTER inside the lit red outer gum ridge (`外廓`), so ZERO floating inside the black cave
        and ZERO forehead poke-through!
      - `d_axis` points radially inward across the mouth opening; `d_hook` hooks strictly INWARD toward `+Y` throat!
      - Returns `(mesh, tip_arm_pos)` directly in Armature space for exact `0.000m`-drift skinning & saliva anchoring!
    """
    rng = random.Random(seed)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new('UVMap')

    da = d_axis.normalized()
    # Orthogonalize throat-hook vector against da so cross-section stays crisp & undistorted
    dh = (d_hook - da * d_hook.dot(da))
    dh = dh.normalized() if dh.length > 1e-4 else Vector((0, 1, 0))
    ds = da.cross(dh).normalized()

    n_steps = 14
    n_sides = 16
    flute_n = rng.choice([5, 6, 7])
    flute_ph = rng.uniform(0.0, 6.28)
    rings = []
    tip_pos = p_root.copy()

    for i in range(n_steps + 1):
        u = i / n_steps  # 0 = embedded right inside red outer gum ridge -> 1 = razor inward-hooked fang tip!
        c = p_root + da * (length * u) + dh * (curve_in * (u ** 1.65)) + ds * (curve_side * (u ** 1.45))
        # Local tangent frame along curved fang axis
        tang = (da * length + dh * (curve_in * 1.65 * (max(1e-4, u) ** 0.65)) + ds * (curve_side * 1.45 * (max(1e-4, u) ** 0.45))).normalized()
        b1 = (ds - tang * ds.dot(tang)).normalized()
        b2 = tang.cross(b1).normalized()

        # Chunky gnarled organic weathered bone fangs (`ref_05` — NOT smooth symmetrical plastic cones!)
        root_taper = lerp(0.78, 1.04, smoothstep(0.0, 0.16, u))
        gnarl = 1.0 + 0.055 * math.sin(u * 17.0 + seed * 1.3) + 0.030 * math.cos(u * 29.0 - seed)
        r = max(0.004, base_r * 1.18 * root_taper * gnarl * ((1.0 - u) ** 0.68))
        rx, ry = r * 0.88, r * 1.16
        flute_amp = 0.125 * (1.0 - 0.50 * u)
        ring = []
        for k in range(n_sides):
            ang = 2.0 * math.pi * k / n_sides
            flute = 1.0 + flute_amp * math.cos(ang * flute_n + flute_ph) + 0.03 * math.sin(ang * 3.0 + u * 4.0)
            ring.append(bm.verts.new(c + b1 * (rx * flute * math.cos(ang)) + b2 * (ry * flute * math.sin(ang))))
        rings.append(ring)
        if i == n_steps:
            tip_pos = c.copy()

    for i in range(n_steps):
        v0, v1 = i / n_steps, (i + 1) / n_steps
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            u0, u1 = k / n_sides, (k + 1) / n_sides
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv
    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    for p in m.polygons:
        p.use_smooth = True
    return m, tip_pos


def _build_single_skinned_phase2_body(name, arm_obj, upper_fang_specs, lower_fang_specs,
                                      mat_sclera, mat_flesh, mat_throat, col):
    """
    THE CROWN JEWEL OF V5 — SINGLE CONTINUOUS WATERTIGHT SKINNED PHASE 2 EYEBALL (`ref_05` + Terraria P2!):
      - ONE unified mesh from rear pole (+Y) -> bloodshot sclera -> thin curled jagged V-torn sclera dermal flaps ->
        tightly pleated outer alveolar gum rim (`外廓`) with sculpted tooth sockets -> sealed cheek walls -> deep throat!
      - Returns `(body_obj, jaw_weights_for_point, eval_outer_gum_socket)` so EVERY fang sits DEAD-CENTER inside the
        exact outer red gum rim (`外廓`) and shares 100.000% identical Armature weights (`0.000m` animation drift!)
    """
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new('UVMap')
    v_weights = {}

    # High-density sculpted 3D torn tissue mesh (128 cols -> sharp craggy torn skin & gnarled gum folds, NOT smooth rubber!)
    u_segs = 128
    n_sclera = 26
    n_flap = 3
    n_gum = 8
    n_throat = 9

    def jaw_weights_for_point(p, phi, is_inner_throat=False, throat_u=0.0):
        """
        Exact biological skin weights:
          - Rear hemisphere (`y >= +0.24`): 100% `Root` (ZERO rear self-intersection!)
          - Toothless mouth corners (`|sin(phi)| < 0.32`): smooth buccal hinge stretch between JawUpper & JawLower!
          - ALL upper/lower outer-rim tooth arches (`|sin(phi)| >= 0.35`, `y <= -0.24`): 100% rigid `JawUpper` / `JawLower`
            so outer-rim gum sockets & fangs move in 100.000% locked unison with ZERO floating or sliding!
        """
        if is_inner_throat and throat_u > 0.55:
            w_jaw_tot = 1.0 - smoothstep(0.55, 0.90, throat_u)
        else:
            w_jaw_tot = smoothstep(0.24, -0.22, p.y)

        if w_jaw_tot <= 1e-4:
            return [('Root', 1.0)]

        u_vert = smoothstep(-0.32, 0.32, math.sin(phi))
        w_up = w_jaw_tot * u_vert
        w_lo = w_jaw_tot * (1.0 - u_vert)
        w_rt = 1.0 - w_jaw_tot
        wl = []
        if w_rt > 1e-4:
            wl.append(('Root', w_rt))
        if w_up > 1e-4:
            wl.append(('JawUpper', w_up))
        if w_lo > 1e-4:
            wl.append(('JawLower', w_lo))
        return wl

    rings = []
    ring_mats = []

    def eval_rim_theta(phi):
        s_abs = abs(math.sin(phi))
        base_rim = lerp(1.82, 2.24, s_abs ** 0.72)
        # Sharp ragged irregular dermal tear splits & jagged papery skin notches (`ref_05` — NOT smooth cupcake waves!)
        v_notch = (
            0.145 * (abs(math.sin(phi * 5.0 + 0.35)) ** 1.35)
            + 0.075 * (abs(math.cos(phi * 11.0 - 0.5)) ** 1.6)
            + 0.036 * math.sin(phi * 23.0 + 1.1)
            + 0.020 * math.cos(phi * 37.0 - 0.7)
        ) * (0.28 + 0.72 * s_abs)
        return base_rim - v_notch

    rim_thetas = [eval_rim_theta((iu / u_segs) * 2.0 * math.pi) for iu in range(u_segs)]

    # Exact phi positions around the outer mouth loop (`phi in [0, 2pi)`, pi/2=top, 3pi/2=bottom)
    fang_phis = [math.radians(spec[0]) % (2.0 * math.pi) for spec in upper_fang_specs] + \
                [math.radians(spec[0]) % (2.0 * math.pi) for spec in lower_fang_specs]

    def ang_dist(a, b):
        d = (a - b + math.pi) % (2.0 * math.pi) - math.pi
        return abs(d)

    def eval_gum_point(phi, ug):
        s_abs = abs(math.sin(phi))
        # Deep sculpted gnarly alveolar sockets + craggy multi-frequency organic flesh crinkles (ZERO smooth silicone tube!)
        sock_ridge = sum(math.exp(-((ang_dist(phi, fp) / 0.095) ** 2)) for fp in fang_phis)
        crinkle = (
            0.024 * math.sin(phi * 22.0 + ug * 7.5)
            + 0.015 * math.cos(phi * 39.0 - ug * 11.0)
            + 0.009 * math.sin(phi * 61.0 + ug * 17.0)
        )
        pleat = crinkle + 0.058 * sock_ridge
        gum_arch_th = lerp(1.88, 2.40, s_abs ** 0.65)
        th = lerp(eval_rim_theta(phi) - 0.02, gum_arch_th, math.sin(ug * math.pi * 0.65)) + 0.028 * math.sin(phi * 19.0 + ug * 6.0)
        r_gum = lerp(0.935, 0.968, math.sin(ug * math.pi)) - 0.08 * (ug ** 2.0) + pleat * math.sin(ug * math.pi)
        r_gum -= 0.10 * (1.0 - s_abs) * math.sin(ug * math.pi)
        return Vector((math.sin(th) * math.cos(phi) * r_gum, math.cos(th) * r_gum, math.sin(th) * math.sin(phi) * r_gum))

    def eval_outer_gum_socket(phi):
        """Return exact 3D socket cleanly tucked INSIDE the red outer gum ridge (`外廓`) — ZERO exposed root caps!"""
        p_outer = eval_gum_point(phi, 0.48)   # Front lit crest of red outer gum ridge (`外廓`)
        p_inner = eval_gum_point(phi, 0.80)   # Inner lip margin of red outer gum ridge
        # Tuck +0.092 BACK inside the solid red gum lip (`+Y`) so root end-cap stays 100% buried in red gum meat!
        p_sock = p_outer.lerp(p_inner, 0.44) + Vector((0.0, 0.092, 0.0))
        w_sock = jaw_weights_for_point(p_sock, phi)
        return p_sock, w_sock

    # 1. OUTER BLOODSHOT SCLERA RINGS (`iv = 0 .. n_sclera`)
    for iv in range(n_sclera + 1):
        vf = iv / n_sclera
        row = []
        for iu in range(u_segs):
            phi = (iu / u_segs) * 2.0 * math.pi
            th = lerp(0.06, rim_thetas[iu], vf)
            s_abs = abs(math.sin(phi))
            peel = 0.036 * (smoothstep(0.84, 1.0, vf) ** 1.4) * (0.30 + 0.70 * s_abs)
            r = 1.0 + peel + 0.008 * math.sin(phi * 6.0 + th * 5.0)
            p = Vector((math.sin(th) * math.cos(phi) * r, math.cos(th) * r, math.sin(th) * math.sin(phi) * r))
            v = bm.verts.new(p)
            v_weights[v] = jaw_weights_for_point(p, phi)
            row.append((v, (iu / u_segs, th / math.pi)))
        rings.append(row)
        if iv < n_sclera:
            ring_mats.append(0)

    # 2. THIN CURLED-UNDER TORN SCLERA FLAP THICKNESS (`3` rings)
    for f_i in range(1, n_flap + 1):
        uf = f_i / n_flap
        row = []
        for iu in range(u_segs):
            phi = (iu / u_segs) * 2.0 * math.pi
            th = rim_thetas[iu] + 0.04 * math.sin(uf * math.pi)
            r = lerp(1.032, 0.945, uf)
            p = Vector((math.sin(th) * math.cos(phi) * r, math.cos(th) * r, math.sin(th) * math.sin(phi) * r))
            v = bm.verts.new(p)
            v_weights[v] = jaw_weights_for_point(p, phi)
            row.append((v, (iu / u_segs, 0.92 - 0.05 * uf)))
        rings.append(row)
        ring_mats.append(0 if f_i == 1 else 1)

    # 3. OUTER PLEATED ALVEOLAR GUM RIM (`6` rings — exact shared `eval_gum_point`!)
    for g_i in range(1, n_gum + 1):
        ug = g_i / n_gum
        row = []
        for iu in range(u_segs):
            phi = (iu / u_segs) * 2.0 * math.pi
            p = eval_gum_point(phi, ug)
            v = bm.verts.new(p)
            v_weights[v] = jaw_weights_for_point(p, phi)
            row.append((v, (iu / u_segs, 0.15 + 0.70 * ug)))
        rings.append(row)
        ring_mats.append(1)

    # 4. CONTINUOUS SEALED INNER PALATE / BUCCAL CHEEK WALLS -> DEEP RIBBED PHARYNGEAL THROAT (`9` rings, ZERO holes!)
    last_gum_ring = rings[-1]
    for t_i in range(1, n_throat + 1):
        ut = t_i / n_throat  # 0 = inner gum margin -> 1.0 = closed pitch-black rear gullet at y = +0.76!
        row = []
        for iu in range(u_segs):
            phi = (iu / u_segs) * 2.0 * math.pi
            p_start = last_gum_ring[iu][0].co
            r_th = lerp(math.hypot(p_start.x, p_start.z), 0.12, ut ** 0.88)
            rib = 0.022 * math.sin(ut * 18.0 + phi * 3.0) * (1.0 - ut)
            px = math.cos(phi) * (r_th + rib)
            pz = math.sin(phi) * (r_th * 0.88 + rib)
            py = lerp(p_start.y, 0.76, ut ** 0.82)
            p = Vector((px, py, pz))
            v = bm.verts.new(p)
            v_weights[v] = jaw_weights_for_point(p, phi, is_inner_throat=True, throat_u=ut)
            row.append((v, (iu / u_segs, ut)))
        rings.append(row)
        ring_mats.append(2)  # Deep ribbed inner throat fading cleanly into pitch-black abyss!

    # Connect ALL continuous rings cleanly with exact continuous grid UVs (ZERO +X UV wrap seam!)
    for ri in range(len(rings) - 1):
        m_idx = ring_mats[ri]
        r0, r1 = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            inext = (iu + 1) % u_segs
            va, uva = r0[iu]
            vb, uvb = r0[inext]
            vc, uvc = r1[inext]
            vd, uvd = r1[iu]
            # Fix seam UV wrap ONLY on the closing column `iu == u_segs - 1` (`u = 1.0` instead of `0.0`)!
            u_next = 1.0 if inext == 0 else uvb[0]
            f = bm.faces.new((va, vb, vc, vd))
            f.material_index = m_idx
            for lp, uv in zip(f.loops, [uva, (u_next, uvb[1]), (u_next, uvc[1]), uvd]):
                lp[uv_l].uv = uv

    # Close BOTH rear pole (`rings[0]`) and deep throat bottom (`rings[-1]`) -> 100% WATERTIGHT ZERO BOUNDARY EDGES!
    f_rear = bm.faces.new(list(reversed([rv[0] for rv in rings[0]])))
    f_rear.material_index = 0
    for lp in f_rear.loops:
        lp[uv_l].uv = (0.5, 0.02)

    f_gullet = bm.faces.new([rv[0] for rv in rings[-1]])
    f_gullet.material_index = 2
    for lp in f_gullet.loops:
        lp[uv_l].uv = (0.5, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.index_update()
    vw_idx = {v.index: wl for v, wl in v_weights.items() if v.is_valid}

    m = bpy.data.meshes.new(name + '_BodyMesh')
    bm.to_mesh(m); bm.free()
    m.materials.append(mat_sclera)
    m.materials.append(mat_flesh)
    m.materials.append(mat_throat)

    obj = bpy.data.objects.new(name + '_Body', m)
    set_smooth(obj)
    obj.parent = arm_obj
    col.objects.link(obj)

    vgroups = {}
    for vi, wl in vw_idx.items():
        for bname, w in wl:
            if w <= 1e-4:
                continue
            vg = vgroups.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname)
                vgroups[bname] = vg
            vg.add([vi], w, 'REPLACE')

    mod_arm = obj.modifiers.new(name='JawBodyArmature', type='ARMATURE')
    mod_arm.object = arm_obj
    mod_sub = obj.modifiers.new(name='JawBodySubsurf', type='SUBSURF')
    mod_sub.levels = 1; mod_sub.render_levels = 1
    return obj, eval_outer_gum_socket


def _build_buccal_tendon_cords_and_saliva_v4(name, arm_obj, up_fang_tips, lo_fang_tips, mat_flesh, mat_saliva, col):
    """
    V4 Fang-Tip-Anchored Catenary Saliva & Hanging Mucus Droplets (`ref_05`!):
      - Single continuous skinned `Body` already seals both concave buccal cheek corners organically (no floating vertical sticks!).
      - 4 ultra-fine curved catenary saliva filaments anchored to EXACT paired upper/lower fang tip coordinates
        + 4 tiny hanging tear-drop mucus droplets suspended off the anterior upper fang tips!
    """
    bm_s = bmesh.new()
    s_weights = {}
    # Connect 4 paired upper/lower fangs (`indices 1, 2, 5, 6` flanking center so gullet center stays terrifyingly clear!)
    for pair_idx, bow_x in [(1, 0.045), (2, -0.035), (5, 0.038), (6, -0.042)]:
        if pair_idx >= len(up_fang_tips) or pair_idx >= len(lo_fang_tips):
            continue
        p_up = up_fang_tips[pair_idx]
        p_lo = lo_fang_tips[pair_idx]
        n_st = 14
        rings = []
        for si in range(n_st + 1):
            u = si / n_st  # 0 = lower fang tip -> 1 = upper fang tip!
            p = p_lo.lerp(p_up, u)
            # Subtle organic catenary curve + micro bead bulge halfway down
            p.x += bow_x * math.sin(u * math.pi)
            p.y += 0.032 * math.sin(u * math.pi)
            bead = 0.0018 * math.exp(-((u - 0.58) / 0.12) ** 2)
            rad = 0.00085 + 0.0052 * (abs((u - 0.5) * 2.0) ** 3.2) + bead
            ring = []
            for k in range(8):
                ka = 2.0 * math.pi * k / 8
                v = bm_s.verts.new((p.x + math.cos(ka) * rad, p.y + math.sin(ka) * rad, p.z))
                w_up = smoothstep(0.0, 1.0, u)
                s_weights[v] = [('JawUpper', w_up), ('JawLower', 1.0 - w_up)]
                ring.append(v)
            rings.append(ring)
        for si in range(n_st):
            for k in range(8):
                kn = (k + 1) % 8
                bm_s.faces.new((rings[si][k], rings[si][kn], rings[si + 1][kn], rings[si + 1][k]))

    # Add tiny elongated wet mucus tear-drops hanging directly off the 4 front upper fang tips (`ref_05`!)
    for tip_i in (2, 3, 4, 5):
        if tip_i >= len(up_fang_tips):
            continue
        pt = up_fang_tips[tip_i]
        ret = bmesh.ops.create_uvsphere(bm_s, u_segments=8, v_segments=6, radius=1.0)
        for v in ret['verts']:
            v.co = Vector((pt.x + v.co.x * 0.009, pt.y + v.co.y * 0.009, pt.z - 0.018 + v.co.z * 0.024))
            s_weights[v] = [('JawUpper', 1.0)]

    bm_s.verts.index_update()
    sw_idx = {v.index: wl for v, wl in s_weights.items() if v.is_valid}
    m_s = bpy.data.meshes.new(name + '_SalivaMesh')
    bm_s.to_mesh(m_s); bm_s.free()
    o_s = bpy.data.objects.new(name + '_Saliva', m_s)
    o_s.data.materials.append(mat_saliva)
    set_smooth(o_s)
    o_s.parent = arm_obj
    col.objects.link(o_s)

    svg_up = o_s.vertex_groups.new(name='JawUpper')
    svg_lo = o_s.vertex_groups.new(name='JawLower')
    for vi, wl in sw_idx.items():
        for bn, w in wl:
            (svg_up if bn == 'JawUpper' else svg_lo).add([vi], w, 'REPLACE')
    smod = o_s.modifiers.new(name='SalivaArmature', type='ARMATURE'); smod.object = arm_obj
    ssub = o_s.modifiers.new(name='SalivaSubsurf', type='SUBSURF'); ssub.levels = 1; ssub.render_levels = 1
    return None, o_s


# ==============================================================================
# 5. PUBLIC V4 CREATURE BUILDERS (Phase 1, Phase 2 & Servants of Cthulhu!)
# ==============================================================================

def build_eoc_phase1_v3(name, radius, mat_eye_sclera=None, col=None, lunar_disguise_init=0.0):
    """
    Build V4.0 Dual-Layer Phase 1 Eye of Cthulhu (`ref_03`!):
      - Dual-layer eyeball: recessed concave glacial-blue fibrous iris + pure pitch-black zero-SSS pupil cavity
        + separate protruding glass `CorneaDome` (ZERO cataract glare, ZERO pole starburst, ZERO Voronoi!)
      - Hole-free seamless rear muscular collar + 10 forward-crawling sclera flank roots + 18 rear tendrils (112 bones!)
      - Returns `(arm_obj, tendril_meta)`. (Also attaches `v4_eye_mat` & `v4_cornea_mat` refs on `arm_obj`!)
    """
    mat_inner = make_eoc_v4_p1_sclera_iris_mat(f'{name}_ScleraIrisMat', lunar_disguise_init=lunar_disguise_init, sss_scale=0.14)
    mat_pupil = make_eoc_v4_pupil_abyss_mat()
    mat_cornea = make_eoc_v4_cornea_glass_mat(f'{name}_CorneaGlassMat', lunar_disguise_init=lunar_disguise_init)
    mat_flesh = make_eoc_v3_visceral_flesh_mat('EoC_V4_VisceralFleshMat', sss_scale=0.10)

    arm_data = bpy.data.armatures.new(name + '_ArmatureData')
    arm_obj = bpy.data.objects.new(name, arm_data)
    arm_obj.rotation_mode = 'XYZ'
    col.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb_root = arm_data.edit_bones.new('Root')
    eb_root.head = (0.0, 0.0, 0.0)
    eb_root.tail = (0.0, 0.5, 0.0)
    bpy.ops.object.mode_set(mode='OBJECT')

    _build_dual_layer_eyeball_meshes(name, mat_inner, mat_pupil, mat_cornea, col, arm_obj)

    _, tendril_meta = build_rigged_tendril_system(
        name, arm_obj, 'Root', mat_flesh, col,
        n_flank=6, n_ribbon=10, n_whip=12, rng_seed=304,
        n_bones_per=4, collar_reach=1.12, conical_stump=0.14, flank_crawl_forward=False
    )

    arm_obj.scale = (radius, radius, radius)
    print(f"[EOC V4 P1] Built Dual-Layer Zero-Cataract Eyeball + Hole-Free Collar + 28 Rigged Tendrils -> {name}")
    return arm_obj, tendril_meta


def build_eoc_phase2_v3(name, radius, col):
    """
    Build V4.0 Single-Skinned Photorealistic Phase 2 Eye of Cthulhu (`ref_05` & `eoc_p2.png`!):
      - Single continuous watertight skinned eyeball/torn-flaps/pleated-gums/cheek-walls/throat (`0.000m` scissor overlap!)
      - 16 asymmetric SUBSURF inward-hooked fluted fangs + 6 smaller inner accessory teeth (ZERO wild-boar tusk bug!)
      - Fang-tip-anchored Fresnel catenary saliva + droplets + hole-free rear collar + 28 rigged Subsurf tendrils!
    """
    mat_sclera = make_eoc_v3_sclera_mat()
    mat_flesh = make_eoc_v3_visceral_flesh_mat('EoC_V4_VisceralFleshMat', sss_scale=0.10)
    mat_fang = make_eoc_v3_fluted_fang_mat()
    mat_throat = make_eoc_v3_inner_throat_mat()
    mat_saliva = make_eoc_v3_saliva_mat()

    arm_data = bpy.data.armatures.new(name + '_ArmatureData')
    arm_obj = bpy.data.objects.new(name, arm_data)
    arm_obj.rotation_mode = 'XYZ'
    col.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb_root = arm_data.edit_bones.new('Root')
    eb_root.head = (0.0, 0.0, 0.0); eb_root.tail = (0.0, 0.5, 0.0)

    eb_up = arm_data.edit_bones.new('JawUpper')
    eb_up.head = (0.0, 0.06, 0.0); eb_up.tail = (0.0, -0.78, 0.0); eb_up.parent = eb_root

    eb_lo = arm_data.edit_bones.new('JawLower')
    eb_lo.head = (0.0, 0.06, 0.0); eb_lo.tail = (0.0, -0.78, 0.0); eb_lo.parent = eb_root
    bpy.ops.object.mode_set(mode='OBJECT')

    arm_obj.pose.bones['JawUpper'].rotation_mode = 'XYZ'
    arm_obj.pose.bones['JawLower'].rotation_mode = 'XYZ'

    # 16 Outer-Rim-Anchored Predatory Fangs (phi_deg around mouth loop: 90°=top center, 270°=bottom center!)
    # Every fang sits directly in the clear upper (`26°..154°`) / lower (`206°..334°`) outer red gum arch (`外廓`),
    # pointing radially inward across the mouth opening & curving strongly inward (`+Y`) toward the dark throat!
    upper_fang_specs = [
        # (phi_deg, length, base_r, curve_in, curve_side, seed)
        (153.0, 0.25, 0.052, 0.13,  0.015, 101),
        (135.0, 0.35, 0.068, 0.18,  0.020, 102),
        (117.0, 0.43, 0.080, 0.22, -0.015, 103),
        ( 99.0, 0.50, 0.088, 0.25,  0.015, 104),  # Hero anterior left upper dagger!
        ( 81.0, 0.48, 0.086, 0.24, -0.020, 105),  # Hero anterior right upper dagger!
        ( 63.0, 0.42, 0.078, 0.21,  0.015, 106),
        ( 45.0, 0.34, 0.066, 0.17, -0.015, 107),
        ( 27.0, 0.24, 0.050, 0.12, -0.015, 108),
    ]
    lower_fang_specs = [
        (208.0, 0.25, 0.052, 0.13, -0.015, 201),
        (225.0, 0.35, 0.068, 0.18,  0.015, 202),
        (243.0, 0.44, 0.080, 0.23,  0.020, 203),
        (261.0, 0.48, 0.086, 0.25, -0.015, 204),
        (279.0, 0.50, 0.088, 0.26,  0.015, 205),
        (297.0, 0.42, 0.078, 0.22, -0.015, 206),
        (315.0, 0.34, 0.066, 0.17,  0.020, 207),
        (332.0, 0.24, 0.050, 0.12,  0.010, 208),
    ]

    # 1. SINGLE CONTINUOUS WATERTIGHT SKINNED BODY (Sclera + V-Torn Flaps + Outer Pleated Gum Rim + Throat!)
    _, eval_outer_gum_socket = _build_single_skinned_phase2_body(
        name, arm_obj, upper_fang_specs, lower_fang_specs, mat_sclera, mat_flesh, mat_throat, col
    )

    def _skin_fang_to_socket(obj, w_sock):
        obj.parent = arm_obj
        n_v = len(obj.data.vertices)
        all_idx = list(range(n_v))
        for bname, w in w_sock:
            if w <= 1e-4:
                continue
            vg = obj.vertex_groups.new(name=bname)
            vg.add(all_idx, w, 'REPLACE')
        mod = obj.modifiers.new('FangArmature', 'ARMATURE')
        mod.object = arm_obj
        fsub = obj.modifiers.new('FangSubsurf', 'SUBSURF')
        fsub.levels = 1; fsub.render_levels = 1

    # 2. 8 UPPER + 8 LOWER OUTER-RIM-ANCHORED FANGS (0.000m DRIFT — ROOTED DIRECTLY INTO OUTER RED GUM RIM `外廓`!)
    up_tips_rest = []
    for idx, (phi_deg, flen, brad, cin, cside, sd) in enumerate(upper_fang_specs):
        phi = math.radians(phi_deg)
        p_sock, w_sock = eval_outer_gum_socket(phi)
        d_rad = Vector((-math.cos(phi), 0.0, -math.sin(phi)))
        d_axis = (d_rad * 0.44 + Vector((0.0, 0.06, -0.89))).normalized()
        # Start root directly inside the buried red outer gum meat (`p_sock`, ZERO poke-out!)
        p_root = p_sock
        fm, tip_arm = _build_rim_anchored_fang_v5(
            f'{name}_UpFangMesh_{idx}', p_root, d_axis, Vector((0.0, 1.0, 0.0)),
            flen + 0.04, brad * 0.94, curve_in=cin, curve_side=cside, seed=sd
        )
        fo = bpy.data.objects.new(f'{name}_UpFang_{idx}', fm)
        fo.data.materials.append(mat_fang)
        col.objects.link(fo)
        _skin_fang_to_socket(fo, w_sock)
        up_tips_rest.append(tip_arm)

    lo_tips_rest = []
    for idx, (phi_deg, flen, brad, cin, cside, sd) in enumerate(lower_fang_specs):
        phi = math.radians(phi_deg)
        p_sock, w_sock = eval_outer_gum_socket(phi)
        d_rad = Vector((-math.cos(phi), 0.0, -math.sin(phi)))
        d_axis = (d_rad * 0.44 + Vector((0.0, 0.06, +0.89))).normalized()
        p_root = p_sock
        fm, tip_arm = _build_rim_anchored_fang_v5(
            f'{name}_LoFangMesh_{idx}', p_root, d_axis, Vector((0.0, 1.0, 0.0)),
            flen + 0.04, brad * 0.94, curve_in=cin, curve_side=cside, seed=sd
        )
        fo = bpy.data.objects.new(f'{name}_LoFang_{idx}', fm)
        fo.data.materials.append(mat_fang)
        col.objects.link(fo)
        _skin_fang_to_socket(fo, w_sock)
        lo_tips_rest.append(tip_arm)

    # 3. Fang-Tip-Anchored Catenary Saliva + Droplets
    _build_buccal_tendon_cords_and_saliva_v4(name, arm_obj, up_tips_rest, lo_tips_rest, mat_flesh, mat_saliva, col)

    # 4. Seamless Hole-Free Rear Muscular Collar + 28 Strictly Backward-Streaming Human Optic-Nerve Tendrils!
    _, tendril_meta = build_rigged_tendril_system(
        name, arm_obj, 'Root', mat_flesh, col,
        n_flank=6, n_ribbon=10, n_whip=12, rng_seed=507,
        n_bones_per=4, collar_reach=1.12, conical_stump=0.14, flank_crawl_forward=False
    )

    arm_obj.scale = (radius, radius, radius)
    print(f"[EOC V4 P2] Built Single-Skinned Zero-Clip Phase 2 + 22 Inward-Hooked Subsurf Fangs + 28 Rigged Tendrils -> {name}")
    return arm_obj, tendril_meta


def build_servant_of_cthulhu_v3(name, radius, rng_seed, col, iris_tint=(1.0, 1.0, 1.0)):
    """
    BRAND-NEW V4 DEDICATED SERVANT OF CTHULHU (小眼球 — ZERO legacy plastic tubes, ZERO Voronoi, ZERO cataract!):
      - Dual-layer biological eyeball (scaled SSS so 1m eye stays solid & eerie, concave glacial iris, pitch-black pupil, glass cornea!)
      - Streamlined conical dark-maroon rear optic-nerve muscular sheath seamlessly hugging the sclera (`ref_04`!)
      - 7 individually articulated 3-bone Subsurf tendrils (21 bones per Servant) with full UVs & V4 visceral flesh shader!
      - Returns `(arm_obj, tendril_meta)` so scenes animate trailing fluid tendril waves directly via `animate_rigged_tendrils`!
    """
    mat_inner = make_eoc_v4_p1_sclera_iris_mat(
        f'{name}_ScleraIrisMat', lunar_disguise_init=0.0,
        sss_scale=0.06, iris_tint_shift=iris_tint
    )
    mat_pupil = make_eoc_v4_pupil_abyss_mat()
    mat_cornea = make_eoc_v4_cornea_glass_mat(f'{name}_CorneaGlassMat', lunar_disguise_init=0.0)
    mat_flesh = make_eoc_v3_visceral_flesh_mat(f'Servant_V4_VisceralFleshMat', sss_scale=0.05)

    arm_data = bpy.data.armatures.new(name + '_ArmatureData')
    arm_obj = bpy.data.objects.new(name, arm_data)
    arm_obj.rotation_mode = 'XYZ'
    col.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb_root = arm_data.edit_bones.new('Root')
    eb_root.head = (0.0, 0.0, 0.0)
    eb_root.tail = (0.0, 0.5, 0.0)
    bpy.ops.object.mode_set(mode='OBJECT')

    _build_dual_layer_eyeball_meshes(name, mat_inner, mat_pupil, mat_cornea, col, arm_obj)

    # Streamlined severed human optic-nerve stalk + 9 backward-trailing muscle/artery tendrils (`10` rigged 3-bone strands!)
    _, tendril_meta = build_rigged_tendril_system(
        name, arm_obj, 'Root', mat_flesh, col,
        n_flank=2, n_ribbon=4, n_whip=4, rng_seed=rng_seed,
        n_bones_per=3, collar_reach=1.02, conical_stump=0.22,
        flank_crawl_forward=False, len_scale=1.15, rad_scale=1.08
    )

    arm_obj.scale = (radius, radius, radius)
    print(f"[SERVANT V4] Built Dual-Layer Small Eyeball + Conical Flesh Sheath + 7 Rigged 3-Bone Tendrils -> {name}")
    return arm_obj, tendril_meta


def set_eoc_v3_jaw_gape(arm_obj, gape_deg, frame=None):
    """
    Set heavy, weighty predatory jaw opening angle (`gape_deg` per half-jaw, recommended 8..24 deg!).
    Verified bone orientation: POSITIVE X tilts `JawUpper` UP (+Z), NEGATIVE X tilts `JawLower` DOWN (-Z)!
    """
    pb_up = arm_obj.pose.bones['JawUpper']
    pb_lo = arm_obj.pose.bones['JawLower']
    pb_up.rotation_euler = (math.radians( gape_deg), 0.0, 0.0)
    pb_lo.rotation_euler = (math.radians(-gape_deg), 0.0, 0.0)
    if frame is not None:
        pb_up.keyframe_insert('rotation_euler', frame=frame)
        pb_lo.keyframe_insert('rotation_euler', frame=frame)


# ==============================================================================
# 6. CENTRIPETAL CATMULL-ROM FORWARD-ONLY AERODYNAMIC FLIGHT SPLINE (V4)
# ==============================================================================

class ForwardFlightPath:
    """
    True Centripetal Catmull-Rom (`alpha=0.5`) C¹/C² 3D trajectory solver:
      - Eliminates cusps, sharp hairpin kinks, & 14G spikes!
      - Strictly positive forward velocity (`|V| > 0`), boss nose `-Y` always aligned smoothly forward along `V(t)`
        with damped physical aerodynamic banking roll into every turn — ZERO backing up / reverse gear!
    """
    def __init__(self, timed_waypoints, alpha=0.5, **kwargs):
        self.times = [w[0] for w in timed_waypoints]
        self.pts = [Vector(w[1]) for w in timed_waypoints]
        self.alpha = alpha
        # Compute centripetal cumulative knot parameters for cusp-free smooth turns!
        self.knots = [0.0]
        for i in range(1, len(self.pts)):
            d = max(1e-4, (self.pts[i] - self.pts[i - 1]).length)
            self.knots.append(self.knots[-1] + (d ** alpha))

        # Precompute monotone Fritsch-Carlson PCHIP slopes for C¹ continuous s(t) speed across all waypoints!
        n = len(self.times)
        sec = [(self.knots[i + 1] - self.knots[i]) / max(1e-6, self.times[i + 1] - self.times[i]) for i in range(n - 1)]
        self.s_slopes = [0.0] * n
        self.s_slopes[0] = sec[0]
        self.s_slopes[-1] = sec[-1]
        for i in range(1, n - 1):
            if sec[i - 1] * sec[i] <= 0.0:
                self.s_slopes[i] = 0.0
            else:
                dt0 = self.times[i] - self.times[i - 1]
                dt1 = self.times[i + 1] - self.times[i]
                w0 = 2.0 * dt1 + dt0
                w1 = dt1 + 2.0 * dt0
                self.s_slopes[i] = (w0 + w1) / (w0 / sec[i - 1] + w1 / sec[i])

    def _eval_centripetal(self, s):
        n = len(self.pts)
        if s <= self.knots[0]:
            return self.pts[0].copy()
        if s >= self.knots[-1]:
            return self.pts[-1].copy()

        i = 0
        for k in range(n - 1):
            if self.knots[k] <= s <= self.knots[k + 1]:
                i = k
                break

        # Phantom reflected endpoint knots for smooth C¹ entry/exit
        p1, p2 = self.pts[i], self.pts[i + 1]
        k1, k2 = self.knots[i], self.knots[i + 1]
        if i == 0:
            p0 = p1 * 2.0 - p2
            k0 = k1 - (k2 - k1)
        else:
            p0 = self.pts[i - 1]
            k0 = self.knots[i - 1]
        if i + 1 == n - 1:
            p3 = p2 * 2.0 - p1
            k3 = k2 + (k2 - k1)
        else:
            p3 = self.pts[i + 2]
            k3 = self.knots[i + 2]

        # Barry-Goldman pyramidal Centripetal Catmull-Rom evaluation (guaranteed cusp-free!)
        A1 = p0 * ((k1 - s) / (k1 - k0)) + p1 * ((s - k0) / (k1 - k0))
        A2 = p1 * ((k2 - s) / (k2 - k1)) + p2 * ((s - k1) / (k2 - k1))
        A3 = p2 * ((k3 - s) / (k3 - k2)) + p3 * ((s - k2) / (k3 - k2))

        B1 = A1 * ((k2 - s) / (k2 - k0)) + A2 * ((s - k0) / (k2 - k0))
        B2 = A2 * ((k3 - s) / (k3 - k1)) + A3 * ((s - k1) / (k3 - k1))

        return B1 * ((k2 - s) / (k2 - k1)) + B2 * ((s - k1) / (k2 - k1))

    def _time_to_knot(self, t):
        if t <= self.times[0]:
            return self.knots[0]
        if t >= self.times[-1]:
            return self.knots[-1]
        for k in range(len(self.times) - 1):
            if self.times[k] <= t <= self.times[k + 1]:
                h = max(1e-6, self.times[k + 1] - self.times[k])
                u = (t - self.times[k]) / h
                u2 = u * u
                u3 = u2 * u
                h00 = 2.0 * u3 - 3.0 * u2 + 1.0
                h10 = u3 - 2.0 * u2 + u
                h01 = -2.0 * u3 + 3.0 * u2
                h11 = u3 - u2
                return (h00 * self.knots[k] + h10 * h * self.s_slopes[k]
                        + h01 * self.knots[k + 1] + h11 * h * self.s_slopes[k + 1])
        return self.knots[-1]

    def sample_pos(self, t):
        return self._eval_centripetal(self._time_to_knot(t))

    def sample_vel_acc(self, t, eps=0.05):
        t_a = max(self.times[0], t - eps)
        t_b = min(self.times[-1], t + eps)
        p_a = self.sample_pos(t_a)
        p_c = self.sample_pos(t)
        p_b = self.sample_pos(t_b)
        vel = (p_b - p_a) / max(1e-4, t_b - t_a)
        acc = (p_b - 2.0 * p_c + p_a) / max(1e-4, ((t_b - t_a) * 0.5) ** 2)
        return vel, acc

    def sample_pose(self, t, max_bank_deg=36.0):
        pos = self.sample_pos(t)
        vel, acc = self.sample_vel_acc(t, eps=0.06)
        fwd = vel.normalized() if vel.length > 1e-4 else Vector((0, -1, 0))
        cross_z = fwd.x * acc.y - fwd.y * acc.x
        bank_rad = max(-math.radians(max_bank_deg), min(math.radians(max_bank_deg), -cross_z * 0.020))
        q = fwd.to_track_quat('-Y', 'Z')
        q_bank = q @ Euler((0.0, -bank_rad, 0.0), 'XYZ').to_quaternion()
        return pos, q_bank.to_euler('XYZ')
