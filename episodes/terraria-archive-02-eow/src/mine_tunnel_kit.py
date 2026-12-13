"""
Modular Underground Mine Tunnel & Corruption Blockage Builder (07号深井矿道)
Episode: Terraria Reality Anomaly Archive #02 (Eater of Worlds)
Blender: 5.3.1 (EEVEE & Cycles compatible, 2K Poly Haven CC0 PBR textures & models)

Key Architectural Features (aligned to ref_02 / ref_03 / ref_05 / ref_06 & user spec):
  1. Long arched wet rock & heavy timber-framed underground mine tunnel (Y = -36m .. +6.8m)
     - Clear timber width ~3.35m, height ~3.0m, narrow-gauge rusty rails & glossy mud puddles
     - Poly Haven caged industrial wall lamps (warm 2400K) + sagging power cables
  2. Dual Recessed Blast Shelter Alcoves (两侧躲避爆炸凹槽) on BOTH Left (-X) and Right (+X)
     at Y = -1.6m .. +2.0m (5m back from the purple blast wall):
     - Deep 2.1m side rock cutouts framed by thick blast-corner timber pillars & overhead planks
     - Equipped with wooden crates, rusty barrels, timber barricades & warm recessed refuge lamps
  3. Front Purple-Black Ebonstone Blockage Wall (前面紫色黑檀石封堵) at Y = +6.3m .. +8.2m:
     - Dual-State Outliner Collections:
       * `Ebonstone_Wall_Intact` (Default ON for S01): solid jagged damp purple-black Ebonstone
         barrier completely sealing the mine face, with a glowing violet crack & dynamite crevice!
       * `Ebonstone_Cavern_Breached` (Toggle ON for S02-S04): blasted-open jagged Ebonstone ring
         leading into a deep dark purple-misted Corruption Cavern with 3 shattered Shadow Orb shells!
  4. Optional Lao Zhou (1.75m rigged miner) appended from laozhou_miner_rig.blend facing the purple wall
     so the user gets immediate human scale & can play S01 two-handed pickaxe smash inside the mine!

Outputs:
  - episodes/terraria-archive-02-eow/master_mine_v1.blend (packed, ready to open & orbit/play in Blender!)
  - Multi-angle verification renders in scratch/
"""

import os
import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix, Euler

EP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PBR_TEX_DIR = os.path.join(EP_DIR, "assets", "mine_pbr", "textures")
PBR_MOD_DIR = os.path.join(EP_DIR, "assets", "mine_pbr", "models")
LAOZHOU_RIG_BLEND = os.path.join(EP_DIR, "assets", "miner", "laozhou_miner_rig.blend")
OUT_MINE_BLEND = os.path.join(EP_DIR, "master_mine_v1.blend")
SCRATCH_DIR = os.path.join(EP_DIR, "previews")
os.makedirs(SCRATCH_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Deterministic fast 3D pseudo-fBm noise for organic cave sculpting
# ---------------------------------------------------------------------------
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

    def lerp(a, b, t):
        return a + (b - a) * t

    c000 = _hash3(ix, iy, iz)
    c100 = _hash3(ix + 1, iy, iz)
    c010 = _hash3(ix, iy + 1, iz)
    c110 = _hash3(ix + 1, iy + 1, iz)
    c001 = _hash3(ix, iy, iz + 1)
    c101 = _hash3(ix + 1, iy, iz + 1)
    c011 = _hash3(ix, iy + 1, iz + 1)
    c111 = _hash3(ix + 1, iy + 1, iz + 1)

    x00 = lerp(c000, c100, ux)
    x10 = lerp(c010, c110, ux)
    x01 = lerp(c001, c101, ux)
    x11 = lerp(c011, c111, ux)
    y0 = lerp(x00, x10, uy)
    y1 = lerp(x01, x11, uy)
    return lerp(y0, y1, uz)


def fbm3(x, y, z, octaves=3):
    val = 0.0
    amp = 0.55
    freq = 1.0
    for _ in range(octaves):
        val += amp * _vnoise3(x * freq, y * freq, z * freq)
        freq *= 2.07
        amp *= 0.48
    return val


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, (e1 - e0))))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# 1. Poly Haven 2K PBR Material Library (Box-Projected for 0 UV distortion!)
# ---------------------------------------------------------------------------
def _find_tex(folder, prefix):
    d = os.path.join(PBR_TEX_DIR, folder)
    if not os.path.isdir(d):
        return None
    for fn in os.listdir(d):
        if fn.lower().startswith(prefix.lower()):
            return os.path.join(d, fn)
    return None


def _load_img(path, colorspace='sRGB'):
    if not path or not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_box_pbr_mat(name, folder, scale=(0.45, 0.45, 0.45), tint_val=0.65, tint_sat=0.85,
                     tint_mul=None, rough_lo=0.28, rough_hi=0.88, metallic=0.0,
                     norm_strength=1.25, wet_puddles=False, purple_bleed_y=None):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    img_diff = _load_img(_find_tex(folder, f"{folder}_Diffuse"), 'sRGB')
    img_nor = _load_img(_find_tex(folder, f"{folder}_nor_gl"), 'Non-Color')
    img_rgh = _load_img(_find_tex(folder, f"{folder}_Rough"), 'Non-Color')

    col_sock = None
    if img_diff:
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = img_diff
        td.projection = 'BOX'
        td.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], td.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = tint_sat
        hsv.inputs["Value"].default_value = tint_val
        nt.links.new(td.outputs["Color"], hsv.inputs["Color"])
        col_sock = hsv.outputs["Color"]

        if tint_mul is not None:
            mix_t = nt.nodes.new("ShaderNodeMix")
            mix_t.data_type = 'RGBA'
            mix_t.blend_type = 'MULTIPLY'
            mix_t.inputs["Factor"].default_value = 0.82
            mix_t.inputs["B"].default_value = (*tint_mul, 1.0)
            nt.links.new(col_sock, mix_t.inputs["A"])
            col_sock = mix_t.outputs["Result"]

    # Optional subtle Corruption purple mineral bleed on tunnel walls approaching Y > purple_bleed_y!
    if purple_bleed_y is not None and col_sock is not None:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

        mr_y = nt.nodes.new("ShaderNodeMapRange")
        mr_y.inputs["From Min"].default_value = purple_bleed_y
        mr_y.inputs["From Max"].default_value = purple_bleed_y + 3.0
        mr_y.clamp = True
        nt.links.new(sep.outputs["Y"], mr_y.inputs["Value"])

        n_vein = nt.nodes.new("ShaderNodeTexNoise")
        n_vein.inputs["Scale"].default_value = 2.6
        n_vein.inputs["Detail"].default_value = 8.0
        nt.links.new(geom.outputs["Position"], n_vein.inputs["Vector"])

        mul_b = nt.nodes.new("ShaderNodeMath")
        mul_b.operation = 'MULTIPLY'
        nt.links.new(mr_y.outputs["Result"], mul_b.inputs[0])
        nt.links.new(n_vein.outputs["Fac"], mul_b.inputs[1])

        mix_p = nt.nodes.new("ShaderNodeMix")
        mix_p.data_type = 'RGBA'
        mix_p.inputs["B"].default_value = (0.095, 0.045, 0.165, 1.0)  # Deep damp bruised purple rock
        nt.links.new(mul_b.outputs["Value"], mix_p.inputs["Factor"])
        nt.links.new(col_sock, mix_p.inputs["A"])
        col_sock = mix_p.outputs["Result"]

    if col_sock is not None:
        nt.links.new(col_sock, bsdf.inputs["Base Color"])

    # Roughness + optional wet mine dampness patches
    if img_rgh:
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = img_rgh
        tr.projection = 'BOX'
        tr.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])

        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = 1.0
        mr.inputs["To Min"].default_value = rough_lo
        mr.inputs["To Max"].default_value = rough_hi
        mr.clamp = True
        nt.links.new(tr.outputs["Color"], mr.inputs["Value"])

        if wet_puddles:
            nw = nt.nodes.new("ShaderNodeTexNoise")
            nw.inputs["Scale"].default_value = 0.85
            nw.inputs["Detail"].default_value = 6.0
            nt.links.new(tc.outputs["Object"], nw.inputs["Vector"])
            cr_w = nt.nodes.new("ShaderNodeValToRGB")
            cr_w.color_ramp.elements[0].position = 0.36
            cr_w.color_ramp.elements[0].color = (0.62, 0.62, 0.62, 1.0)  # Subtle damp rock sheen (NOT glossy plastic!)
            cr_w.color_ramp.elements[1].position = 0.65
            cr_w.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
            nt.links.new(nw.outputs["Fac"], cr_w.inputs["Fac"])
            mul_r = nt.nodes.new("ShaderNodeMath")
            mul_r.operation = 'MULTIPLY'
            nt.links.new(mr.outputs["Result"], mul_r.inputs[0])
            nt.links.new(cr_w.outputs["Color"], mul_r.inputs[1])
            nt.links.new(mul_r.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Normal map
    if img_nor:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img_nor
        tn.projection = 'BOX'
        tn.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])

        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = norm_strength
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_mine_timber_mat():
    """
    Authentic rough-hewn dark damp underground mine timber (matching ref_02 / ref_03 / ref_05):
    Deep warm-brown weathered cedar/oak with fine fibrous grain & splits (NO brick-like plank tiles!).
    """
    mat = bpy.data.materials.new("Mine_TimberWood_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Stretched wood fiber coordinates along beam axis
    mp_grain = nt.nodes.new("ShaderNodeMapping")
    mp_grain.inputs["Scale"].default_value = (1.8, 1.8, 0.45)
    nt.links.new(tc.outputs["Object"], mp_grain.inputs["Vector"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 9.5
    n_grain.inputs["Detail"].default_value = 12.0
    n_grain.inputs["Roughness"].default_value = 0.72
    n_grain.inputs["Distortion"].default_value = 1.6
    nt.links.new(mp_grain.outputs["Vector"], n_grain.inputs["Vector"])

    n_dirt = nt.nodes.new("ShaderNodeTexNoise")
    n_dirt.inputs["Scale"].default_value = 1.6
    n_dirt.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_dirt.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.22
    cr.color_ramp.elements[0].color = (0.042, 0.025, 0.013, 1.0)  # Deep damp creosote timber brown
    e_m = cr.color_ramp.elements.new(0.55)
    e_m.color = (0.105, 0.064, 0.034, 1.0)  # Warm weathered mine oak
    cr.color_ramp.elements[2].position = 0.85
    cr.color_ramp.elements[2].color = (0.165, 0.105, 0.056, 1.0)  # Dry splintered wood ridge
    nt.links.new(n_grain.outputs["Fac"], cr.inputs["Fac"])

    mix_d = nt.nodes.new("ShaderNodeMix")
    mix_d.data_type = 'RGBA'
    mix_d.blend_type = 'MULTIPLY'
    mix_d.inputs["Factor"].default_value = 0.55
    nt.links.new(cr.outputs["Color"], mix_d.inputs["A"])
    nt.links.new(n_dirt.outputs["Color"], mix_d.inputs["B"])
    nt.links.new(mix_d.outputs["Result"], bsdf.inputs["Base Color"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.2
    mr_r.inputs["From Max"].default_value = 0.85
    mr_r.inputs["To Min"].default_value = 0.62
    mr_r.inputs["To Max"].default_value = 0.94
    mr_r.clamp = True
    nt.links.new(n_grain.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.28

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.012
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_ebonstone_mat():
    """
    Photorealistic Terraria Ebonstone (黑檀石 / 紫石头) strictly aligned to Ebonstone_Block_(placed).png,
    ref_01, ref_02, ref_06:
      - Dense damp bruised indigo-purple slate/obsidian rock (NO gamey neon Voronoi honeycomb grid!)
      - Layered 2K rock_face_03 normal + rugged angular mineral bump
      - Sparse, razor-thin organic violet mineral veins ONLY in localized hairline fissures (90% pure dark purple stone!)
    """
    mat = bpy.data.materials.new("Mine_Ebonstone_Purple_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.48, 0.48, 0.48)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    img_diff = _load_img(_find_tex("rock_face_03", "rock_face_03_Diffuse"), 'sRGB')
    img_nor = _load_img(_find_tex("rock_face_03", "rock_face_03_nor_gl"), 'Non-Color')
    img_rgh = _load_img(_find_tex("rock_face_03", "rock_face_03_Rough"), 'Non-Color')

    n_col = nt.nodes.new("ShaderNodeTexNoise")
    n_col.inputs["Scale"].default_value = 1.9
    n_col.inputs["Detail"].default_value = 10.0
    n_col.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_col.inputs["Vector"])

    # Authentic Terraria Ebonstone palette (damp grey-purple slate + deep obsidian-violet mineral faces!)
    cr_ebon = nt.nodes.new("ShaderNodeValToRGB")
    cr_ebon.color_ramp.elements[0].position = 0.22
    cr_ebon.color_ramp.elements[0].color = (0.042, 0.028, 0.068, 1.0)  # Deep wet obsidian-purple crevice
    e_mid = cr_ebon.color_ramp.elements.new(0.52)
    e_mid.color = (0.145, 0.095, 0.225, 1.0)  # Terraria Ebonstone bruised purple-slate
    cr_ebon.color_ramp.elements[2].position = 0.80
    cr_ebon.color_ramp.elements[2].color = (0.265, 0.195, 0.365, 1.0)  # Silvery-violet rock ridge highlights
    nt.links.new(n_col.outputs["Fac"], cr_ebon.inputs["Fac"])

    if img_diff:
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = img_diff
        td.projection = 'BOX'
        td.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], td.inputs["Vector"])
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.12
        hsv.inputs["Value"].default_value = 1.55
        nt.links.new(td.outputs["Color"], hsv.inputs["Color"])
        mix_d = nt.nodes.new("ShaderNodeMix")
        mix_d.data_type = 'RGBA'
        mix_d.blend_type = 'MULTIPLY'
        mix_d.inputs["Factor"].default_value = 0.72
        nt.links.new(cr_ebon.outputs["Color"], mix_d.inputs["A"])
        nt.links.new(hsv.outputs["Color"], mix_d.inputs["B"])
        nt.links.new(mix_d.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(cr_ebon.outputs["Color"], bsdf.inputs["Base Color"])

    # Dense, damp, flinty mineral rock finish (subtle specular, NOT shiny plastic)
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Specular IOR Level"].default_value = 0.52
    if img_rgh:
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = img_rgh
        tr.projection = 'BOX'
        tr.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
        mr_r = nt.nodes.new("ShaderNodeMapRange")
        mr_r.inputs["From Min"].default_value = 0.0
        mr_r.inputs["From Max"].default_value = 1.0
        mr_r.inputs["To Min"].default_value = 0.36
        mr_r.inputs["To Max"].default_value = 0.76
        mr_r.clamp = True
        nt.links.new(tr.outputs["Color"], mr_r.inputs["Value"])
        nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.54

    # Ultra-delicate, SPARSE hairline purple mineral veins (masked so ~90% of rock has ZERO glow!)
    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.inputs["Scale"].default_value = 2.8
    n_warp.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_warp.inputs["Vector"])

    mix_warp = nt.nodes.new("ShaderNodeMix")
    mix_warp.data_type = 'VECTOR'
    mix_warp.inputs["Factor"].default_value = 0.38
    nt.links.new(tc.outputs["Object"], mix_warp.inputs["A"])
    nt.links.new(n_warp.outputs["Color"], mix_warp.inputs["B"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs["Scale"].default_value = 1.15
    nt.links.new(mix_warp.outputs["Result"], vor.inputs["Vector"])

    # Razor-thin hairline crack threshold (0.0 .. 0.012 only!)
    cr_vein = nt.nodes.new("ShaderNodeValToRGB")
    cr_vein.color_ramp.elements[0].position = 0.0
    cr_vein.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    cr_vein.color_ramp.elements[1].position = 0.011
    cr_vein.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs["Distance"], cr_vein.inputs["Fac"])

    # Patch mask so veins only appear in sporadic eerie streaks (like ref_06!), never everywhere
    n_patch = nt.nodes.new("ShaderNodeTexNoise")
    n_patch.inputs["Scale"].default_value = 0.65
    n_patch.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], n_patch.inputs["Vector"])
    cr_patch = nt.nodes.new("ShaderNodeValToRGB")
    cr_patch.color_ramp.elements[0].position = 0.56
    cr_patch.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cr_patch.color_ramp.elements[1].position = 0.78
    cr_patch.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n_patch.outputs["Fac"], cr_patch.inputs["Fac"])

    mul_m = nt.nodes.new("ShaderNodeMath")
    mul_m.operation = 'MULTIPLY'
    nt.links.new(cr_vein.outputs["Color"], mul_m.inputs[0])
    nt.links.new(cr_patch.outputs["Color"], mul_m.inputs[1])

    mul_em = nt.nodes.new("ShaderNodeMath")
    mul_em.operation = 'MULTIPLY'
    mul_em.inputs[1].default_value = 0.95  # Subtle eerie dark-violet glimmer, NOT glowing neon lava!
    nt.links.new(mul_m.outputs["Value"], mul_em.inputs[0])

    bsdf.inputs["Emission Color"].default_value = (0.50, 0.16, 0.96, 1.0)
    nt.links.new(mul_em.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Strong rugged 2K rock normal + crisp angular strata micro-bump
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.035
    nt.links.new(n_col.outputs["Fac"], bump.inputs["Height"])

    if img_nor:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img_nor
        tn.projection = 'BOX'
        tn.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.65
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])

    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_water_puddle_mat():
    mat = bpy.data.materials.new("Mine_WaterPuddle_Mat")
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    bsdf.inputs["Base Color"].default_value = (0.045, 0.038, 0.030, 1.0)  # Muddy shallow water (never pitch-black void!)
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["IOR"].default_value = 1.333
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Coat Roughness"].default_value = 0.04

    tc = nt.nodes.new("ShaderNodeTexCoord")
    nw = nt.nodes.new("ShaderNodeTexNoise")
    nw.inputs["Scale"].default_value = 12.0
    nw.inputs["Detail"].default_value = 5.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(tc.outputs["Object"], nw.inputs["Vector"])
    nt.links.new(nw.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_shadow_orb_mat(glow_strength=4.2):
    mat = bpy.data.materials.new(f"ShadowOrb_Crystal_Mat_{glow_strength:.1f}")
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 6.5
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Distortion"].default_value = 1.4
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25
    cr.color_ramp.elements[0].color = (0.04, 0.01, 0.09, 1.0)
    cr.color_ramp.elements[1].position = 0.78
    cr.color_ramp.elements[1].color = (0.36, 0.12, 0.78, 1.0)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.10
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    bsdf.inputs["Emission Color"].default_value = (0.48, 0.14, 0.96, 1.0)

    # Keep dark smoky purple swirls inside the orb so it doesn't blow out to flat white!
    cr_em = nt.nodes.new("ShaderNodeValToRGB")
    cr_em.color_ramp.elements[0].position = 0.35
    cr_em.color_ramp.elements[0].color = (0.08, 0.08, 0.08, 1.0)
    cr_em.color_ramp.elements[1].position = 0.80
    cr_em.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n1.outputs["Fac"], cr_em.inputs["Fac"])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = glow_strength
    nt.links.new(cr_em.outputs["Color"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat


def make_simple_mat(name, color, roughness=0.6, metallic=0.0, emission=None, em_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


# ---------------------------------------------------------------------------
# 2. Continuous Sculpted Rock Tunnel Shell WITH Deep Left & Right Blast Alcoves
# ---------------------------------------------------------------------------
def build_rock_tunnel_with_alcoves(col, mat_rock):
    """
    Build a continuous arched wet rock tunnel from Y=-38.0m to Y=+7.6m with TWO deep carved
    blast-shelter alcoves on BOTH Left (-X) and Right (+X) sides around Y in [-1.6m, +2.0m]!

    Geometry design:
      - Standard tunnel: X half-width ~ 2.02m (outside timber posts at X=±1.66m), ceiling Z ~ 3.25m
      - Left & Right Blast Alcoves (Y in [-1.55m .. +1.95m], crisp blast-corner walls!):
        * Carves sideways an additional +2.05m into BOTH rock walls (reaching X = ±4.05m!)
        * Alcove ceiling height Z ~ 2.52m (authentic lower refuge bay cut into solid rock)
        * Sharp protective blast-corner rock buttress at Y = +2.0m .. +2.5m shielding from blast!
    """
    y_min, y_max = -38.0, 7.8
    ny = 184  # ~0.25m resolution along Y for crisp alcove corners & craggy rock!
    n_arc = 34  # Perimeter points going from bottom-right around ceiling to bottom-left

    bm = bmesh.new()
    rings = []

    for iy in range(ny + 1):
        y = y_min + (y_max - y_min) * (iy / ny)

        # Smooth-but-crisp alcove cutout factor (0 outside, 1 inside Y in [-1.45, +1.85])
        alc_in = smoothstep(-1.75, -1.35, y) * (1.0 - smoothstep(1.75, 2.15, y))

        # Slight gentle organic tunnel meander far behind (Y < -6m) while keeping S01-S04 straight & readable
        meander_x = 0.0
        if y < -6.0:
            meander_x = 0.22 * math.sin((y + 6.0) * 0.14)

        ring = []
        for ia in range(n_arc):
            # Parameter t in [0..1] around arch: 0=bottom-right (+X, Z=-0.2), 0.5=top ceiling (0, Z=3.3), 1=bottom-left (-X, Z=-0.2)
            t = ia / (n_arc - 1)
            ang = t * math.pi  # 0 (right) -> pi/2 (top) -> pi (left)

            # Base tunnel arch profile
            ca = math.cos(ang)  # +1 on right, 0 on top, -1 on left
            sa = math.sin(ang)  # 0 at bottom, +1 at top

            # Slight trapezoidal mine profile (wider at base ~2.12m, slightly narrower near crown ~1.88m)
            base_hw = 2.12 - 0.24 * (sa ** 1.1)
            base_h = 3.28

            x = ca * base_hw + meander_x
            z = -0.18 + sa * (base_h + 0.18)

            # Carve DEEP LEFT & RIGHT BLAST SHELTER ALCOVES where Z is below 2.55m (side walls)!
            if alc_in > 0.001:
                side_mask = smoothstep(0.28, 0.62, abs(ca)) * (1.0 - smoothstep(2.20, 2.68, z))
                alc_depth = 2.05 * alc_in * side_mask
                x += (1.0 if ca >= 0.0 else -1.0) * alc_depth
                # Lower/flatten alcove ceiling slightly inside the side recess so it feels like a real dugout bay
                if abs(x) > 2.35 and z > 2.15:
                    z = min(z, 2.52 + 0.12 * fbm3(x * 0.9, y * 0.9, 1.7, 2))

            # Rugged multi-scale 3D rock crag displacement (authentic excavated mine rock!)
            n_big = fbm3(x * 0.55 + 3.1, y * 0.55 - 1.7, z * 0.55 + 0.9, octaves=3)
            n_crag = fbm3(x * 1.45 - 2.3, y * 1.45 + 4.1, z * 1.45, octaves=2)
            disp = 0.22 * n_big + 0.08 * n_crag

            # Push outward/inward along radial normal (reduce near floor edge so walls seal tightly into floor)
            z_seal = smoothstep(-0.18, 0.25, z)
            nx = ca
            nz = sa
            x += nx * disp * (0.35 + 0.65 * z_seal)
            z += nz * disp * z_seal

            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Connect quad faces with normals pointing INWARD into the mine tunnel!
    for iy in range(ny):
        r0 = rings[iy]
        r1 = rings[iy + 1]
        for ia in range(n_arc - 1):
            v00 = r0[ia]
            v01 = r0[ia + 1]
            v11 = r1[ia + 1]
            v10 = r1[ia]
            bm.faces.new((v00, v10, v11, v01))

    # Cap far back escape tunnel end (Y=-38m) in pitch darkness so no world sky ever leaks in
    bm.faces.new(list(reversed(rings[0])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Check face normal at top center of tunnel -> must point DOWN (-Z) into the cave!
    mid_ring = rings[ny // 2]
    top_v = mid_ring[n_arc // 2]
    avg_n = sum((f.normal for f in top_v.link_faces), Vector((0, 0, 0)))
    if avg_n.z > 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    me = bpy.data.meshes.new("Mine_RockTunnel_Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Mine_RockTunnel_Shell", me)
    col.objects.link(obj)
    obj.data.materials.append(mat_rock)
    return obj


# ---------------------------------------------------------------------------
# 3. Wet Gravel & Mud Floor + Glossy Water Puddles + Narrow-Gauge Mine Rails
# ---------------------------------------------------------------------------
def build_mine_floor_and_rails(col, mat_floor, mat_water, mat_wood, mat_rail):
    # A. Continuous wet mud & gravel floor extending seamlessly from Y=-38m ALL THE WAY through the
    #    S02 Breached Corruption Cavern (Y=+26.0m, X in [-5.8, +5.8]) — ZERO floor slab cutoff seam!
    bm = bmesh.new()
    y_min, y_max = -38.0, 26.0
    x_min, x_max = -5.8, 5.8
    ny, nx = 185, 38

    grid = []
    for iy in range(ny + 1):
        y = y_min + (y_max - y_min) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            x = x_min + (x_max - x_min) * (ix / nx)
            n_big = fbm3(x * 0.55 + 1.2, y * 0.38 - 0.5, 0.3, octaves=3)
            n_det = fbm3(x * 2.1, y * 1.9, 1.7, octaves=2)
            # Drainage ruts inside main tunnel (fade cleanly after breach Y > 6.5m into cavern floor!)
            tun_mask = 1.0 - smoothstep(6.0, 7.6, y)
            rut = tun_mask * (-0.026 * math.exp(-((x / 0.28) ** 2)) - 0.020 * math.exp(-(((abs(x) - 1.05) / 0.35) ** 2)))
            alc_in = smoothstep(-1.75, -1.35, y) * (1.0 - smoothstep(1.75, 2.15, y))
            edge_rise = 0.0
            if alc_in < 0.2 and y < 6.4:
                edge_rise = 0.09 * smoothstep(1.45, 2.25, abs(x))
            elif y >= 6.4:
                # Uneven rocky Corruption Cavern basin floor rising naturally toward outer chasm walls
                cav_bowl = 0.22 * smoothstep(2.2, 5.2, abs(x)) + 0.12 * smoothstep(6.6, 8.2, y) * n_big
                edge_rise = cav_bowl
            z = rut + edge_rise + 0.032 * n_big + 0.010 * n_det
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))

    me_fl = bpy.data.meshes.new("Mine_Floor_Mesh")
    bm.to_mesh(me_fl)
    bm.free()
    for p in me_fl.polygons:
        p.use_smooth = True
    floor_obj = bpy.data.objects.new("Mine_MudGravel_Floor", me_fl)
    col.objects.link(floor_obj)
    floor_obj.data.materials.append(mat_floor)

    # B. Organic wet-puddle specular directly driven on floor material (NO hard-edged floating water plane!)
    # Add height-based glossy water seepage into lowest floor troughs (Z < -0.008m) for seamless photoreal puddles!
    fnt = mat_floor.node_tree
    fbsdf = next((n for n in fnt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if fbsdf:
        geom = fnt.nodes.new("ShaderNodeNewGeometry")
        sep = fnt.nodes.new("ShaderNodeSeparateXYZ")
        fnt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
        # Smooth puddle mask where Z is low (-0.032m -> glossy 0.06, -0.004m -> normal gravel)
        mr_p = fnt.nodes.new("ShaderNodeMapRange")
        mr_p.inputs["From Min"].default_value = -0.030
        mr_p.inputs["From Max"].default_value = -0.004
        mr_p.inputs["To Min"].default_value = 0.07
        mr_p.inputs["To Max"].default_value = 1.0
        mr_p.clamp = True
        fnt.links.new(sep.outputs["Z"], mr_p.inputs["Value"])
        # Multiply existing floor roughness smoothly by puddle factor
        for lk in list(fnt.links):
            if lk.to_node == fbsdf and lk.to_socket.name == "Roughness":
                src = lk.from_socket
                fnt.links.remove(lk)
                mul_p = fnt.nodes.new("ShaderNodeMath")
                mul_p.operation = 'MULTIPLY'
                fnt.links.new(src, mul_p.inputs[0])
                fnt.links.new(mr_p.outputs["Result"], mul_p.inputs[1])
                fnt.links.new(mul_p.outputs["Value"], fbsdf.inputs["Roughness"])
                break
        fbsdf.inputs["Coat Weight"].default_value = 0.22
        fbsdf.inputs["Coat Roughness"].default_value = 0.14

    # C. Narrow-Gauge Mine Railway Tracks ending cleanly at Y=+3.85m (leaving clear mining work zone
    #    at Y=3.9..5.8m so Lao Zhou's boots NEVER clip the rail bumper while swinging his pickaxe!)
    bm_sl = bmesh.new()
    rng = random.Random(202602)
    y = -37.2
    while y <= 3.85:
        jitter_x = rng.uniform(-0.025, 0.025)
        jitter_z = rng.uniform(-0.008, 0.006)
        rot_z = rng.uniform(-0.03, 0.03)
        rot_x = rng.uniform(-0.015, 0.015)
        m = (
            Matrix.Translation((jitter_x, y, 0.010 + jitter_z))
            @ Euler((rot_x, 0.0, rot_z), 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal((1.34, 0.135, 0.042, 1.0))
        )
        bmesh.ops.create_cube(bm_sl, size=1.0, matrix=m)
        y += 0.56

    me_sl = bpy.data.meshes.new("Mine_TrackSleepers_Mesh")
    bm_sl.to_mesh(me_sl)
    bm_sl.free()
    sl_obj = bpy.data.objects.new("Mine_TrackSleepers", me_sl)
    col.objects.link(sl_obj)
    sl_obj.data.materials.append(mat_wood)

    # Real I-beam profile steel rails at X = ±0.43m from Y=-37.5m to Y=+3.95m
    bm_rl = bmesh.new()
    rail_len = 41.45
    rail_yc = -37.5 + rail_len * 0.5
    for sx in (-0.43, 0.43):
        bmesh.ops.create_cube(bm_rl, size=1.0, matrix=Matrix.Translation((sx, rail_yc, 0.036)) @ Matrix.Diagonal((0.072, rail_len, 0.014, 1.0)))
        bmesh.ops.create_cube(bm_rl, size=1.0, matrix=Matrix.Translation((sx, rail_yc, 0.066)) @ Matrix.Diagonal((0.022, rail_len, 0.052, 1.0)))
        bmesh.ops.create_cube(bm_rl, size=1.0, matrix=Matrix.Translation((sx, rail_yc, 0.098)) @ Matrix.Diagonal((0.046, rail_len, 0.024, 1.0)))
    # End-of-track rusty bumper beam cleanly at Y=+3.85m behind the mining work bay!
    bmesh.ops.create_cube(bm_rl, size=1.0, matrix=Matrix.Translation((0.0, 3.85, 0.17)) @ Matrix.Diagonal((1.15, 0.12, 0.14, 1.0)))
    for sx in (-0.43, 0.43):
        bmesh.ops.create_cube(bm_rl, size=1.0, matrix=Matrix.Translation((sx, 3.72, 0.12)) @ Euler((math.radians(35), 0, 0)).to_matrix().to_4x4() @ Matrix.Diagonal((0.06, 0.28, 0.06, 1.0)))

    me_rl = bpy.data.meshes.new("Mine_SteelRails_Mesh")
    bm_rl.to_mesh(me_rl)
    bm_rl.free()
    rl_obj = bpy.data.objects.new("Mine_SteelRails", me_rl)
    col.objects.link(rl_obj)
    rl_obj.data.materials.append(mat_rail)


# ---------------------------------------------------------------------------
# 4. Heavy Timber Support Arches + Blast Shelter Framing + Power Cables + Lamps
# ---------------------------------------------------------------------------
def _add_beam(bm, p0, p1, w, d):
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-4:
        return
    mid = 0.5 * (v0 + v1)
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((w, d, length, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def build_timber_supports_and_alcoves(col_timber, col_props, mat_wood, mat_rail):
    bm_wood = bmesh.new()
    bm_iron = bmesh.new()
    rng = random.Random(202607)

    # Frame Y positions: dense authentic mine sets every 2.6m, framing BOTH sides of the blast alcoves!
    # Alcove opening spans Y in [-1.55m .. +1.95m], so frame posts sit tightly at Y=-1.65m and Y=+2.05m!
    frame_ys = [-34.6, -32.0, -29.4, -26.8, -24.2, -21.6, -19.0, -16.4, -13.8, -11.2, -8.6, -6.0, -3.8, -1.65, 2.05, 4.55, 6.25]

    for idx, fy in enumerate(frame_ys):
        # Extra stout reinforced blast-bay pillars at the front & rear corners of the blast alcoves!
        is_alcove_edge = (abs(fy - (-1.65)) < 0.1 or abs(fy - 2.05) < 0.1)
        pw = 0.30 if is_alcove_edge else 0.24
        jx = rng.uniform(-0.02, 0.02)

        # Slightly battered mine timber posts (wider at floor X=±1.72, slight inward lean to X=±1.58 at top Z=2.96)
        x_bot = 1.72 + jx
        x_top = 1.56 + jx
        z_top = 2.94 + rng.uniform(-0.04, 0.04)

        # Left & right vertical support posts
        _add_beam(bm_wood, (-x_bot, fy, -0.08), (-x_top, fy, z_top), pw, pw)
        _add_beam(bm_wood, (x_bot, fy, -0.08), (x_top, fy, z_top), pw, pw)
        # Heavy overhead horizontal cap beam (trimmed overhang 0.14m so ZERO wood corners pierce rock!)
        _add_beam(bm_wood, (-x_top - 0.14, fy, z_top), (x_top + 0.14, fy, z_top), pw, pw)
        # Diagonal 45-deg corner knee braces tucked strictly inside post inner edges!
        _add_beam(bm_wood, (-x_top + 0.04, fy, z_top - 0.68), (-x_top + 0.68, fy, z_top - 0.04), 0.16, 0.16)
        _add_beam(bm_wood, (x_top - 0.04, fy, z_top - 0.68), (x_top - 0.68, fy, z_top - 0.04), 0.16, 0.16)

        # Rusty iron bracket plates at top corners
        for sx in (-1.0, 1.0):
            m_pl = Matrix.Translation((sx * (x_top - 0.02), fy, z_top - 0.04)) @ Matrix.Diagonal((0.32, pw + 0.04, 0.22, 1.0))
            bmesh.ops.create_cube(bm_iron, size=1.0, matrix=m_pl)

        # Horizontal timber lagging planks connecting to next frame (SKIP wall lagging across alcove gap [-1.65..+2.05]!)
        if idx < len(frame_ys) - 1:
            fy_next = frame_ys[idx + 1]
            is_alcove_span = (abs(fy - (-1.65)) < 0.1 and abs(fy_next - 2.05) < 0.1)

            # Overhead ceiling timber planks (every bay including above alcove entrance!)
            for px in (-1.20, -0.72, -0.24, 0.24, 0.72, 1.20):
                if rng.random() > 0.18:
                    _add_beam(bm_wood, (px, fy, z_top + 0.14), (px, fy_next, z_top + 0.14), 0.26, 0.06)

            # Side horizontal timber rails tucked cleanly flush with posts (ZERO poking wood splinters in rock!)
            if not is_alcove_span:
                for sz in (0.95, 1.92):
                    for sx in (-1.0, 1.0):
                        px = sx * (1.66 - 0.05 * sz)
                        _add_beam(bm_wood, (px, fy, sz), (px, fy_next, sz), 0.08, 0.18)

    # --- REINFORCED INTERIOR TIMBER STRUCTURE FOR BOTH LEFT (-X) & RIGHT (+X) BLAST SHELTER ALCOVES! ---
    for side in (-1.0, 1.0):
        x_in = side * 1.78
        x_deep = side * 3.62
        z_alc = 2.38

        # Horizontal lintel beam across alcove entrance at Z=2.38m
        _add_beam(bm_wood, (x_in, -1.65, z_alc), (x_in, 2.05, z_alc), 0.22, 0.22)
        # Deep back-wall posts anchored solidly into floor (-0.18) AND right up into header (z_alc + 0.10)!
        for ay in (-1.45, 0.20, 1.85):
            _add_beam(bm_wood, (x_deep, ay, -0.18), (x_deep, ay, z_alc + 0.10), 0.22, 0.22)
            _add_beam(bm_wood, (x_in, ay, z_alc), (x_deep + side * 0.18, ay, z_alc), 0.18, 0.18)
        # Back-wall header & mid brace
        _add_beam(bm_wood, (x_deep, -1.60, z_alc), (x_deep, 2.00, z_alc), 0.22, 0.22)
        _add_beam(bm_wood, (x_deep, -1.60, 1.15), (x_deep, 2.00, 1.15), 0.12, 0.18)
        # Overhead protective blast-shelter roof planks inside the alcove!
        for ax in (2.05, 2.40, 2.75, 3.10, 3.45):
            _add_beam(bm_wood, (side * ax, -1.55, z_alc + 0.11), (side * ax, 1.95, z_alc + 0.11), 0.28, 0.06)

        # QA P1 FIX: Airtight heavy blast-deflector timber bulkhead extending ALL THE WAY from inner post (1.68)
        # deep into solid outer rock wall (4.35) & up to Z=1.72m -> ZERO shrapnel gap to blast tunnel!
        for k in range(8):
            bz = 0.08 + k * 0.21
            _add_beam(bm_wood, (side * 1.66, 1.94, bz), (side * 4.35, 1.94, bz), 0.20, 0.20)
        # Vertical outer backing post & heavy diagonal blast-corner strut on front lip
        _add_beam(bm_wood, (side * 1.72, 1.94, -0.12), (side * 1.72, 1.94, z_alc), 0.22, 0.22)
        _add_beam(bm_wood, (side * 1.74, 2.05, 0.0), (side * 2.15, 1.82, 1.55), 0.18, 0.18)

    me_wood = bpy.data.meshes.new("Mine_TimberSupports_Mesh")
    bm_wood.to_mesh(me_wood)
    bm_wood.free()
    wood_obj = bpy.data.objects.new("Mine_TimberSupports", me_wood)
    col_timber.objects.link(wood_obj)
    wood_obj.data.materials.append(mat_wood)

    me_iron = bpy.data.meshes.new("Mine_IronBrackets_Mesh")
    bm_iron.to_mesh(me_iron)
    bm_iron.free()
    iron_obj = bpy.data.objects.new("Mine_IronBrackets", me_iron)
    col_timber.objects.link(iron_obj)
    iron_obj.data.materials.append(mat_rail)

    # --- SAGGING BLACK MINE POWER CABLES ALONG BOTH SIDES ---
    mat_cable = make_simple_mat("Mine_PowerCable_Mat", (0.025, 0.025, 0.028), roughness=0.58)
    for side in (-1.0, 1.0):
        for strand in (0, 1):
            cd = bpy.data.curves.new(f"Mine_Cable_{int(side)}_{strand}", type='CURVE')
            cd.dimensions = '3D'
            cd.bevel_depth = 0.011 if strand == 0 else 0.008
            cd.bevel_resolution = 3
            spl = cd.splines.new('POLY')
            pts = []
            for i in range(len(frame_ys) - 1):
                y0, y1 = frame_ys[i], frame_ys[i + 1]
                for step in range(5):
                    t = step / 5.0
                    cy = y0 + (y1 - y0) * t
                    sag = -0.22 * math.sin(t * math.pi) * (1.0 + 0.25 * strand)
                    cx = side * (1.49 - 0.03 * strand)
                    cz = (2.52 - 0.08 * strand) + sag
                    pts.append((cx, cy, cz))
            spl.points.add(len(pts) - 1)
            for pi, pt in enumerate(pts):
                spl.points[pi].co = (*pt, 1.0)
            cobj = bpy.data.objects.new(f"Mine_Cable_{int(side)}_{strand}", cd)
            cobj.data.materials.append(mat_cable)
            col_timber.objects.link(cobj)

    # --- POLY HAVEN CAGED WALL LAMPS + BLAST ALCOVE CRATES & BARRELS ---
    lamp_gltf = os.path.join(PBR_MOD_DIR, "industrial_wall_lamp", "industrial_wall_lamp_2k.gltf")
    crate_gltf = os.path.join(PBR_MOD_DIR, "wooden_crate_01", "wooden_crate_01_2k.gltf")
    barrel_gltf = os.path.join(PBR_MOD_DIR, "Barrel_01", "Barrel_01_2k.gltf")

    def import_template(gltf_path, template_name):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=gltf_path)
        objs = list(set(bpy.data.objects) - before)
        meshes = [o for o in objs if o.type == 'MESH']
        # Unlink from default collection
        for o in objs:
            for c in list(o.users_collection):
                c.objects.unlink(o)
        return meshes

    lamp_meshes = import_template(lamp_gltf, "LampTpl")
    # Make industrial_wall_lamp_glass glow warm 2400K explosion-proof orange-amber!
    for m in lamp_meshes:
        for mat in m.data.materials:
            if mat and "glass" in mat.name.lower():
                bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                if bsdf:
                    bsdf.inputs["Base Color"].default_value = (1.0, 0.72, 0.34, 1.0)
                    bsdf.inputs["Emission Color"].default_value = (1.0, 0.56, 0.16, 1.0)
                    bsdf.inputs["Emission Strength"].default_value = 18.0
                    bsdf.inputs["Roughness"].default_value = 0.18

    def place_lamp(name, loc, rot_z_deg, light_energy=85.0, light_offset=(0.0, 0.0, 0.0)):
        for i, tpl in enumerate(lamp_meshes):
            inst = tpl.copy()
            inst.name = f"{name}_{i}"
            inst.location = loc
            inst.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
            inst.scale = (0.94, 0.94, 0.94)
            col_props.objects.link(inst)
        ld = bpy.data.lights.new(f"{name}_Pt", type='POINT')
        ld.energy = light_energy
        ld.color = (1.0, 0.60, 0.24)  # Warm 2400K explosion-proof mine lamp!
        ld.shadow_soft_size = 0.16
        lo = bpy.data.objects.new(f"{name}_Pt", ld)
        lo.location = Vector(loc) + Vector(light_offset)
        col_props.objects.link(lo)

    # Place warm caged lamps flush onto the INNER face of timber posts (clear of displaced rock walls!)
    tunnel_lamp_specs = [
        ("Lamp_L_Far3",    (-1.44, -21.6, 2.22), -90.0, 75.0, (0.20, 0.0, -0.05)),
        ("Lamp_R_Far2",    ( 1.44, -16.4, 2.22),  90.0, 75.0, (-0.20, 0.0, -0.05)),
        ("Lamp_L_Mid1",    (-1.44, -11.2, 2.22), -90.0, 80.0, (0.20, 0.0, -0.05)),
        ("Lamp_R_Mid0",    ( 1.44,  -6.0, 2.22),  90.0, 85.0, (-0.20, 0.0, -0.05)),
        ("Lamp_L_BayRear", (-1.42,  -1.65, 2.24), -90.0, 95.0, (0.22, 0.0, -0.05)),
        ("Lamp_R_BayRear", ( 1.42,  -1.65, 2.24),  90.0, 95.0, (-0.22, 0.0, -0.05)),
        ("Lamp_L_Front",   (-1.36,   4.55, 2.22), -90.0, 100.0, (0.24, 0.0, -0.05)),
        ("Lamp_R_Front",   ( 1.38,   4.55, 2.22),  90.0, 100.0, (-0.24, 0.0, -0.05)),
        ("Lamp_Alcove_L",  (-3.46,   0.20, 2.02), -90.0, 75.0, (0.24, 0.0, -0.05)),
        ("Lamp_Alcove_R",  ( 3.46,   0.20, 2.02),  90.0, 75.0, (-0.24, 0.0, -0.05)),
    ]
    for nm, loc, rz, en, off in tunnel_lamp_specs:
        place_lamp(nm, loc, rz, en, off)

    # Remove template objects that were unlinked (meshes stay referenced by instances)
    for m in lamp_meshes:
        bpy.data.objects.remove(m, do_unlink=True)

    # Place supply crates & barrels inside BOTH Left & Right Blast Shelter Alcoves for authentic cover!
    crate_meshes = import_template(crate_gltf, "CrateTpl")
    barrel_meshes = import_template(barrel_gltf, "BarrelTpl")

    def place_prop(tpl_list, name, loc, rot_z_deg, sc=1.0):
        for i, tpl in enumerate(tpl_list):
            inst = tpl.copy()
            inst.name = f"{name}_{i}"
            inst.location = loc
            inst.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
            inst.scale = (sc, sc, sc)
            col_props.objects.link(inst)

    # Left Blast Alcove (-X) props: cover crates & rusty barrel tucked against rear corner
    place_prop(crate_meshes, "AlcoveL_Crate1", (-3.10, -0.95, 0.0), 18.0, 1.15)
    place_prop(crate_meshes, "AlcoveL_Crate2", (-3.12, -0.92, 0.40), 8.0, 1.05)
    place_prop(crate_meshes, "AlcoveL_Crate3", (-2.28, 1.48, 0.0), -12.0, 1.10)
    place_prop(barrel_meshes, "AlcoveL_Barrel1", (-3.22, 1.25, 0.0), 35.0, 1.02)

    # Right Blast Alcove (+X) props: cover crates & rusty barrel
    place_prop(crate_meshes, "AlcoveR_Crate1", (3.08, 1.38, 0.0), -22.0, 1.15)
    place_prop(crate_meshes, "AlcoveR_Crate2", (3.12, 1.35, 0.40), -6.0, 1.02)
    place_prop(barrel_meshes, "AlcoveR_Barrel1", (3.20, -0.85, 0.0), -40.0, 1.02)
    place_prop(barrel_meshes, "AlcoveR_Barrel2", (2.68, -1.08, 0.0), 15.0, 0.96)

    for tpl in crate_meshes + barrel_meshes:
        bpy.data.objects.remove(tpl, do_unlink=True)

    # High-contrast industrial yellow-black Blast Shelter warning signs mounted flush on BOTH alcove front pillars!
    mat_sign = make_simple_mat("BlastSign_Yellow_Mat", (0.76, 0.50, 0.02), roughness=0.45, metallic=0.25)
    mat_sign_txt = make_simple_mat("BlastSign_Black_Mat", (0.02, 0.02, 0.02), roughness=0.6)
    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.47, 2.05, 1.72))
        pl = bpy.context.active_object
        pl.name = f"BlastShelter_Sign_{tag}"
        pl.scale = (0.02, 0.34, 0.17)
        bpy.ops.object.transform_apply(scale=True)
        pl.data.materials.append(mat_sign)
        for c in list(pl.users_collection):
            c.objects.unlink(pl)
        col_props.objects.link(pl)

        bpy.ops.object.text_add(location=(side * 1.455, 2.05, 1.72))
        tx = bpy.context.active_object
        tx.name = f"BlastShelter_Text_{tag}"
        tx.data.body = "BLAST\nSHELTER"
        tx.data.align_x = 'CENTER'
        tx.data.align_y = 'CENTER'
        tx.data.size = 0.052
        tx.rotation_euler = (math.radians(90.0), 0.0, math.radians(90.0 if side < 0 else -90.0))
        tx.data.materials.append(mat_sign_txt)
        for c in list(tx.users_collection):
            c.objects.unlink(tx)
        col_props.objects.link(tx)


# ---------------------------------------------------------------------------
# 5. Front Purple Ebonstone Blockage Wall (S01 Intact) + Breached Cavern (S02-S04)
# ---------------------------------------------------------------------------
def _make_displaced_rock_chunk(name, col, mat, center, radii, seed=1, subdiv=3, crag=0.34, sharp_strata=True):
    """Build jagged, angular fractured cliff/ebonstone blocks (NEVER round potato spheres!)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    rx, ry, rz = radii
    for v in bm.verts:
        p = v.co
        n1 = fbm3(p.x * 1.8 + seed * 3.7, p.y * 1.8 - seed * 2.1, p.z * 1.8 + seed * 1.3, octaves=3)
        n2 = fbm3(p.x * 4.2 - seed, p.y * 4.2 + seed, p.z * 4.2, octaves=2)
        if sharp_strata:
            # Ridged/stepped cliff fracture terraces -> sharp rock edges!
            ridge = 1.0 - abs(n1)
            step_z = 0.14 * math.sin(p.z * 7.5 + n1 * 2.5)
            scale_v = 0.82 + crag * ridge + 0.12 * n2 + step_z
        else:
            scale_v = 1.0 + crag * n1 + 0.09 * n2
        v.co = Vector((p.x * rx * scale_v, p.y * ry * scale_v, p.z * rz * scale_v))
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()
    # Flat-ish split normals on angular fracture faces look MUCH more like real broken obsidian/slate!
    for p in me.polygons:
        p.use_smooth = not sharp_strata
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_ebonstone_blockage_and_cavern(col_intact, col_breached, col_rubble, mat_ebon, mat_rock):
    """
    Build BOTH:
      1) `col_intact` (DEFAULT ON for S01): Solid, jagged, fractured cliff-like wet purple-black
         Ebonstone wall completely sealing the mine shaft at Y ~ +6.5m!
      2) `col_breached` (HIDDEN BY DEFAULT, 1-click toggle ON for S02-S04): Jagged blasted-open
         Ebonstone opening + pitch-dark deep Corruption Cavern + 3 glowing shattered Shadow Orbs!
    """
    rng = random.Random(202699)

    # --- A. INTACT PURPLE EBONSTONE BLOCKAGE WALL (S01) ---
    # High-density continuous fractured cliff face sealing X in [-2.65, +2.65], Z in [-0.25, +3.65]
    # Uses sharp ridged cliff strata displacement + horizontal dynamite crack — ONE cohesive rock cliff face (zero round potatoes!)
    bm = bmesh.new()
    nx, nz = 64, 48
    x_min, x_max = -2.65, 2.65
    z_min, z_max = -0.25, 3.65
    grid = []
    for iz in range(nz + 1):
        z = z_min + (z_max - z_min) * (iz / nz)
        row = []
        for ix in range(nx + 1):
            x = x_min + (x_max - x_min) * (ix / nx)
            # Organic thrusting rock face protruding forward into tunnel (Y ~ 6.15m..6.95m)
            bulge = -0.68 * math.exp(-((x / 1.75) ** 2 + ((z - 1.35) / 1.55) ** 2))
            # Sharp angular cliff strata & jagged vertical/diagonal rock ledges!
            n_big = fbm3(x * 0.85 + 1.1, z * 0.65 - 0.7, 2.4, octaves=3)
            n_ridge = 1.0 - abs(fbm3(x * 1.65 - 2.2, z * 1.45 + 1.5, 4.1, octaves=3))
            n_shelf = 0.16 * math.sin(z * 4.2 + x * 1.1 + n_big * 3.0)
            n_micro = 0.08 * fbm3(x * 4.2, z * 4.2, 7.3, octaves=2)
            # Deep sharp jagged dynamite blast crevice right at chest height Z=1.18m!
            crack = 0.52 * math.exp(-(((z - (1.18 + 0.08 * math.sin(x * 3.5))) / 0.11) ** 2)) * math.exp(-((x / 0.72) ** 2))
            y = 7.05 + bulge - 0.42 * n_ridge + 0.28 * n_big + n_shelf + n_micro + crack
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mid_f = bm.faces[len(bm.faces) // 2]
    if mid_f.normal.y > 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    me_w = bpy.data.meshes.new("Ebonstone_BlockWall_Mesh")
    bm.to_mesh(me_w)
    bm.free()
    for p in me_w.polygons:
        p.use_smooth = True
    wall_obj = bpy.data.objects.new("Ebonstone_BlockWall_Main", me_w)
    col_intact.objects.link(wall_obj)
    wall_obj.data.materials.append(mat_ebon)

    # High-density grounded purple Ebonstone corner buttresses anchored deeply into floor & wall (ZERO floating undersides!)
    buttress_specs = [
        ("Ebon_Strata_LowL",  (-1.38, 6.26, 0.16), (0.72, 0.58, 0.64), 14),
        ("Ebon_Strata_LowR",  ( 1.32, 6.22, 0.14), (0.76, 0.60, 0.62), 15),
        ("Ebon_Strata_TopL",  (-1.18, 6.42, 2.62), (0.78, 0.52, 0.65), 17),
        ("Ebon_Strata_TopR",  ( 1.20, 6.40, 2.58), (0.76, 0.52, 0.64), 18),
    ]
    for nm, ctr, rad, sd in buttress_specs:
        obj_b = _make_displaced_rock_chunk(nm, col_intact, mat_ebon, ctr, rad, seed=sd, subdiv=4, crag=0.34, sharp_strata=True)
        for p in obj_b.data.polygons:
            p.use_smooth = True

    # Moodier, controlled eerie purple illumination highlighting the dark Ebonstone blockage!
    ld_eb = bpy.data.lights.new("Ebonstone_Fissure_Glow", type='POINT')
    ld_eb.energy = 42.0
    ld_eb.color = (0.52, 0.18, 0.98)
    ld_eb.shadow_soft_size = 0.45
    lo_eb = bpy.data.objects.new("Ebonstone_Fissure_Glow", ld_eb)
    lo_eb.location = (0.0, 5.65, 1.25)
    col_intact.objects.link(lo_eb)

    ld_eb2 = bpy.data.lights.new("Ebonstone_UpperWash", type='AREA')
    ld_eb2.energy = 60.0
    ld_eb2.size = 2.4
    ld_eb2.color = (0.48, 0.16, 0.92)
    lo_eb2 = bpy.data.objects.new("Ebonstone_UpperWash", ld_eb2)
    lo_eb2.location = (0.0, 4.75, 2.38)
    lo_eb2.rotation_euler = (math.radians(-78.0), 0.0, 0.0)
    col_intact.objects.link(lo_eb2)

    # --- B. SCATTERED ANGULAR MINE RUBBLE & PURPLE SHARDS ON FLOOR ---
    for i in range(30):
        ry = rng.uniform(2.2, 6.0)
        side = -1.0 if (i % 2 == 0) else 1.0
        rx = side * rng.uniform(0.75, 1.62)
        sc = rng.uniform(0.06, 0.20)
        use_mat = mat_ebon if ry > 4.6 else mat_rock
        _make_displaced_rock_chunk(
            f"Mine_Rubble_{i:02d}", col_rubble, use_mat,
            (rx, ry, sc * 0.35), (sc * 1.25, sc * 0.95, sc * 0.62),
            seed=100 + i, subdiv=2, crag=0.38, sharp_strata=True,
        )

    # --- C. BREACHED EBONSTONE RIM + DEEP DARK CORRUPTION CAVERN + 3 SHATTERED SHADOW ORBS (S02-S04!) ---
    # 1) Continuous jagged blasted-open Ebonstone ARCH (ang -20° -> +200°, NO closed bottom sill!)
    #    so the gravel floor runs 100% smoothly & continuously into the Corruption Cavern!
    bm_br = bmesh.new()
    n_ang, n_rad = 32, 10
    b_rings = []
    for ir in range(n_rad):
        tr = ir / (n_rad - 1)
        ring = []
        for ia in range(n_ang):
            ang = math.radians(-18.0 + 216.0 * (ia / (n_ang - 1)))
            r_inner = 1.26 + 0.22 * math.sin(ang * 3.0 + 0.7) + 0.14 * math.cos(ang * 5.0)
            r_outer = 2.95
            rr = r_inner + (r_outer - r_inner) * (tr ** 1.15)
            bx = math.cos(ang) * rr * 1.12
            bz = 1.05 + math.sin(ang) * rr * 1.02
            if ia == 0 or ia == n_ang - 1:
                bz = -0.35
            lip = -0.32 * (1.0 - tr) + 0.20 * fbm3(bx * 1.2, bz * 1.2, 3.3, octaves=3)
            by = 6.72 + lip
            ring.append(bm_br.verts.new((bx, by, max(-0.35, bz))))
        b_rings.append(ring)
    for ir in range(n_rad - 1):
        for ia in range(n_ang - 1):
            bm_br.faces.new((b_rings[ir][ia], b_rings[ir][ia + 1], b_rings[ir + 1][ia + 1], b_rings[ir + 1][ia]))
    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    if bm_br.faces[0].normal.y > 0.0:
        bmesh.ops.reverse_faces(bm_br, faces=bm_br.faces)
    me_br = bpy.data.meshes.new("Ebonstone_BreachWall_Mesh")
    bm_br.to_mesh(me_br)
    bm_br.free()
    for p in me_br.polygons:
        p.use_smooth = True
    br_obj = bpy.data.objects.new("Ebonstone_BreachWall_Rim", me_br)
    col_breached.objects.link(br_obj)
    br_obj.data.materials.append(mat_ebon)
    # Thick solid blasted rock wall thickness (0.55m deep) so the breached hole rim looks heavy & rocky!
    br_sol = br_obj.modifiers.new("RockThickness", 'SOLIDIFY')
    br_sol.thickness = 0.55
    br_sol.offset = -1.0

    # Surround blasted breach edge with jagged angular Ebonstone rock teeth!
    for k in range(10):
        ang = (k / 10.0) * math.tau + 0.25
        rr = 1.42 + 0.14 * math.sin(k * 2.1)
        bx = math.cos(ang) * rr * 1.08
        bz = 1.22 + math.sin(ang) * rr * 0.90
        if bz < 0.05:
            continue
        _make_displaced_rock_chunk(
            f"Breach_Tooth_{k:02d}", col_breached, mat_ebon,
            (bx, 6.72 + rng.uniform(-0.12, 0.15), bz),
            (0.42, 0.45, 0.40), seed=240 + k, subdiv=3, crag=0.38, sharp_strata=True,
        )

    # 2) Deep pitch-dark Corruption Cavern / Chasm behind the blasted hole (NO neon grid!)
    mat_chasm = make_box_pbr_mat(
        "Corruption_ChasmRock_Mat", "rock_face_03", scale=(0.35, 0.35, 0.35),
        tint_val=0.18, tint_sat=0.45, tint_mul=(0.55, 0.35, 0.85),
        rough_lo=0.45, rough_hi=0.88, norm_strength=1.5,
    )
    bm_cav = bmesh.new()
    c_rings = []
    for iy in range(28):
        t = iy / 27.0
        y = 6.6 + 19.5 * t
        hw = 2.4 + 2.8 * math.sin(t * math.pi * 0.82)
        hh = 3.2 + 2.4 * math.sin(t * math.pi * 0.82)
        ring = []
        for ia in range(28):
            ang = (ia / 28.0) * math.tau
            x = math.cos(ang) * hw
            z = 1.4 + math.sin(ang) * hh
            z = max(-0.25, z)
            disp = 0.45 * fbm3(x * 0.35, y * 0.35, z * 0.35, octaves=3)
            x += math.cos(ang) * disp
            z += math.sin(ang) * disp * (0.2 if z < 0.1 else 1.0)
            ring.append(bm_cav.verts.new((x, y, z)))
        c_rings.append(ring)
    for iy in range(27):
        r0, r1 = c_rings[iy], c_rings[iy + 1]
        for ia in range(28):
            ia2 = (ia + 1) % 28
            bm_cav.faces.new((r0[ia], r1[ia], r1[ia2], r0[ia2]))
    bm_cav.faces.new(c_rings[-1])
    bmesh.ops.recalc_face_normals(bm_cav, faces=bm_cav.faces)
    bmesh.ops.reverse_faces(bm_cav, faces=bm_cav.faces)
    me_cav = bpy.data.meshes.new("Corruption_Cavern_Mesh")
    bm_cav.to_mesh(me_cav)
    bm_cav.free()
    for p in me_cav.polygons:
        p.use_smooth = True
    cav_obj = bpy.data.objects.new("Corruption_Cavern_Shell", me_cav)
    col_breached.objects.link(cav_obj)
    cav_obj.data.materials.append(mat_chasm)

    # 3) 3 Shattered Shadow Orb crystal shells right inside the breach (aligning to ref_02!)
    mat_orb_fresh = make_shadow_orb_mat(glow_strength=4.2)
    mat_orb_old = make_shadow_orb_mat(glow_strength=0.9)

    def make_shattered_orb(name, loc, radius, mat_orb, rot_z=0.0):
        bm_o = bmesh.new()
        bmesh.ops.create_icosphere(bm_o, subdivisions=4, radius=radius)
        # Sharp triangular crystal-shard jagged crack rim (no blocky quads!)
        to_del = []
        for v in bm_o.verts:
            ang = math.atan2(v.co.y, v.co.x)
            jagged = 0.12 + 0.26 * math.sin(ang * 3.0 + 0.5) + 0.14 * math.cos(ang * 7.0)
            if v.co.z > radius * jagged:
                to_del.append(v)
        bmesh.ops.delete(bm_o, geom=to_del, context='VERTS')
        me_o = bpy.data.meshes.new(f"{name}_Mesh")
        bm_o.to_mesh(me_o)
        bm_o.free()
        for p in me_o.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(name, me_o)
        o.location = loc
        o.rotation_euler = (math.radians(12.0), math.radians(-8.0), math.radians(rot_z))
        sol = o.modifiers.new("Thick", 'SOLIDIFY')
        sol.thickness = 0.020
        o.data.materials.append(mat_orb)
        col_breached.objects.link(o)
        return o

    # Freshly shattered centerpiece Shadow Orb (smoking purple glow!) + 2 clearly framed older shells on sides
    # Seated at center_z ~= radius so bottom shell kisses gravel Z=0 cleanly (ZERO circular mud cutout inside bowls!)
    make_shattered_orb("ShadowOrb_03_FreshShattered", (0.0, 7.25, 0.376), 0.38, mat_orb_fresh, rot_z=15.0)
    make_shattered_orb("ShadowOrb_01_OldShell_L",    (-0.88, 7.65, 0.268), 0.27, mat_orb_old, rot_z=-55.0)
    make_shattered_orb("ShadowOrb_02_OldShell_R",    ( 0.90, 7.75, 0.268), 0.27, mat_orb_old, rot_z=110.0)

    # Scattered blasted Ebonstone debris across the S02 breach floor threshold (hides transition naturally!)
    for bi in range(14):
        by = rng.uniform(6.4, 8.8)
        bx = rng.uniform(-1.65, 1.65)
        if abs(bx) < 0.48 and abs(by - 7.25) < 0.52:
            continue
        sc = rng.uniform(0.08, 0.24)
        _make_displaced_rock_chunk(
            f"Breach_FloorDebris_{bi:02d}", col_breached, mat_ebon,
            (bx, by, sc * 0.28), (sc * 1.3, sc * 1.0, sc * 0.6),
            seed=320 + bi, subdiv=2, crag=0.38, sharp_strata=True,
        )

    ld_orb = bpy.data.lights.new("ShadowOrb_PurpleGlow", type='POINT')
    ld_orb.energy = 175.0
    ld_orb.color = (0.64, 0.22, 1.0)
    ld_orb.shadow_soft_size = 0.35
    lo_orb = bpy.data.objects.new("ShadowOrb_PurpleGlow", ld_orb)
    lo_orb.location = (0.0, 7.25, 0.62)
    col_breached.objects.link(lo_orb)

    # Deep atmospheric purple bounce lights inside Corruption Cavern so rock walls have eerie depth (NOT flat black void!)
    for ci, (cy, cz, en) in enumerate([(10.8, 2.8, 420.0), (16.5, 3.2, 520.0)]):
        ld_c = bpy.data.lights.new(f"Cavern_DeepBounce_{ci}", type='POINT')
        ld_c.energy = en
        ld_c.color = (0.42, 0.14, 0.92)
        ld_c.shadow_soft_size = 1.6
        lo_c = bpy.data.objects.new(f"Cavern_DeepBounce_{ci}", ld_c)
        lo_c.location = (0.0, cy, cz)
        col_breached.objects.link(lo_c)


# ---------------------------------------------------------------------------
# 6. Append QA-Hardened Rigged Lao Zhou (1.75m Scale Reference + Full Action Library!)
# ---------------------------------------------------------------------------
def append_laozhou_in_mine(scene, col_char):
    if not os.path.exists(LAOZHOU_RIG_BLEND):
        print("  [WARN] laozhou_miner_rig.blend not found, skipping Lao Zhou append.")
        return None
    with bpy.data.libraries.load(LAOZHOU_RIG_BLEND, link=False) as (data_from, data_to):
        data_to.collections = [c for c in data_from.collections if c == "LaoZhou_Miner"]
        # Append ALL curated S01-S06 actions so any shot can be previewed right inside master_mine_v1.blend!
        data_to.actions = list(data_from.actions)

    if not data_to.collections:
        return None
    lc = data_to.collections[0]
    scene.collection.children.link(lc)

    # Search recursively through LaoZhou_Miner & its sub-collections (Props_Pickaxe / Props_Dynamite)
    all_objs = list(lc.all_objects)
    arm = next((o for o in all_objs if o.type == 'ARMATURE'), None)
    if arm:
        # Place Lao Zhou solidly on mud floor at Y=+4.32m (clear of Y=3.85m rail bumper AND
        # calibrated for Two_Hand_Club_Combo forward swing reach against the purple Ebonstone cliff face!)
        arm.location = (0.05, 4.32, -0.020)
        arm.rotation_euler.z = math.radians(180.0)

        # Explicitly SHOW two-handed pickaxe for S01 preview, keep dynamite hidden!
        pick = next((o for o in all_objs if o.name.startswith("Miner_Pickaxe_Root")), None)
        if pick:
            for o in [pick] + list(pick.children_recursive):
                o.hide_viewport = False
                o.hide_render = False

        dyn = next((o for o in all_objs if o.name.startswith("Miner_Dynamite_Root")), None)
        if dyn:
            for o in [dyn] + list(dyn.children_recursive):
                o.hide_viewport = True
                o.hide_render = True

        # QA P1 FIX: Hide fake headlamp beam mesh inside the mine because the mine already has
        # REAL volumetric dust haze (`Mine_DustHaze_Volume`) lit organically by `Miner_Headlamp_Spot`!
        beam = next((o for o in all_objs if o.name.startswith("Miner_Headlamp_Beam")), None)
        if beam:
            beam.hide_viewport = True
            beam.hide_render = True

        act = next((a for a in bpy.data.actions if "01_S01_Pickaxe_2H_Smash" in a.name), None)
        if act:
            if not arm.animation_data:
                arm.animation_data_create()
            arm.animation_data.action = act
            if len(act.slots) > 0:
                arm.animation_data.action_slot = act.slots[0]
            scene.frame_start = 1
            scene.frame_end = 94
            scene.frame_set(84)  # Hero frame: sharp iron pick spike pointing forward toward the purple wall!
    return arm


# ---------------------------------------------------------------------------
# 7. World, Volumetric Mist, Preview Cameras & Main Assembly
# ---------------------------------------------------------------------------
def build_mine_world_and_cameras(scene, col_cam):
    # Pitch-dark subterranean world with subtle atmospheric dust volume scatter!
    world = bpy.data.worlds.new("MineUndergroundWorld")
    scene.world = world
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = (0.004, 0.004, 0.007, 1.0)
        bg.inputs[1].default_value = 0.35

    # Subtle bounded atmospheric mine dust/haze box (much cleaner & faster than infinite world volume!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -5.0, 2.0))
    fog = bpy.context.active_object
    fog.name = "Mine_DustHaze_Volume"
    fog.scale = (10.5, 44.0, 5.5)
    bpy.ops.object.transform_apply(scale=True)
    fog.display_type = 'WIRE'
    mat_fog = bpy.data.materials.new("Mine_DustHaze_Mat")
    fnt = mat_fog.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    vs = fnt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = (0.68, 0.66, 0.74, 1.0)
    vs.inputs["Density"].default_value = 0.016  # Delicate atmospheric shaft dust for lamp halos!
    vs.inputs["Anisotropy"].default_value = 0.55
    fnt.links.new(vs.outputs["Volume"], fout.inputs["Volume"])
    fog.data.materials.append(mat_fog)
    for c in list(fog.users_collection):
        c.objects.unlink(fog)
    col_cam.objects.link(fog)

    def add_cam(name, loc, tgt, lens=24.0):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_start = 0.05
        cd.clip_end = 150.0
        co = bpy.data.objects.new(name, cd)
        col_cam.objects.link(co)
        co.location = loc
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        return co

    # 1. Main S01 Cameraman view (standing near blast alcove bay looking down tunnel at BOTH alcoves + Lao Zhou + purple wall!)
    cam_main = add_cam("Cam_01_Tunnel_And_Alcoves", (0.0, -3.6, 1.58), (0.0, 6.2, 1.38), lens=21.0)
    # 2. Left Blast Shelter Alcove POV (peeking around the left blast timber corner toward Lao Zhou & purple wall!)
    cam_alc_l = add_cam("Cam_02_Left_BlastAlcove_POV", (-2.65, 0.25, 1.35), (0.15, 6.2, 1.32), lens=22.0)
    # 3. Close-up of Right Blast Shelter Alcove (verifying carved depth, crates, timber barricade & lamp!)
    cam_alc_r = add_cam("Cam_03_Right_BlastAlcove_Inspect", (-1.15, -1.25, 1.45), (2.75, 0.45, 1.05), lens=22.0)
    # 4. Close-up of Purple Ebonstone Blockage + Lao Zhou smashing it!
    cam_ebon = add_cam("Cam_04_PurpleWall_CloseUp", (-0.95, 1.95, 1.52), (0.10, 6.45, 1.35), lens=26.0)
    # 5. Breached S02 Cavern + 3 Shattered Shadow Orbs view (angled cleanly past Lao Zhou!)
    cam_s02 = add_cam("Cam_05_S02_Breached_ShadowOrbs", (-0.95, 2.85, 1.32), (0.05, 7.20, 0.72), lens=24.0)

    scene.camera = cam_main
    return [cam_main, cam_alc_l, cam_alc_r, cam_ebon, cam_s02]


def configure_preview_ui(scene):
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
                if scr_name == 'Layout':
                    sp.overlay.show_bones = False
                    sp.overlay.show_extras = False


def main():
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)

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

    # Clean hierarchical Outliner Collections for easy S01 / S02-S04 toggling!
    col_env = bpy.data.collections.new("01_Mine_Tunnel_Core")
    col_props = bpy.data.collections.new("02_Mine_Lamps_And_AlcoveProps")
    col_intact = bpy.data.collections.new("03_S01_Ebonstone_Wall_Intact")
    col_breached = bpy.data.collections.new("04_S02_Ebonstone_Cavern_Breached")
    col_cam = bpy.data.collections.new("05_Cameras_And_Atmosphere")
    for c in (col_env, col_props, col_intact, col_breached, col_cam):
        scene.collection.children.link(c)

    print("[1/5] Building 2K CC0 PBR mine materials (wet rock, mud floor, rough-hewn timber, realistic purple Ebonstone)...")
    mat_rock = make_box_pbr_mat(
        "Mine_WetRock_Mat", "rock_face_03", scale=(0.42, 0.42, 0.42),
        tint_val=0.40, tint_sat=0.70, rough_lo=0.42, rough_hi=0.88,
        norm_strength=1.45, wet_puddles=True, purple_bleed_y=4.4,
    )
    mat_floor = make_box_pbr_mat(
        "Mine_MudFloor_Mat", "brown_mud_rocks_01", scale=(0.55, 0.55, 0.55),
        tint_val=0.38, tint_sat=0.76, rough_lo=0.28, rough_hi=0.88,
        norm_strength=1.35, wet_puddles=True,
    )
    mat_wood = make_mine_timber_mat()
    mat_rail = make_box_pbr_mat(
        "Mine_RustyRail_Mat", "rusty_metal_02", scale=(1.2, 1.2, 1.2),
        tint_val=0.55, tint_sat=0.85, rough_lo=0.26, rough_hi=0.68,
        metallic=0.78, norm_strength=0.95,
    )
    mat_water = make_water_puddle_mat()
    mat_ebon = make_ebonstone_mat()

    print("[2/5] Sculpting arched rock tunnel with deep Left & Right Blast Shelter Alcoves...")
    build_rock_tunnel_with_alcoves(col_env, mat_rock)
    build_mine_floor_and_rails(col_env, mat_floor, mat_water, mat_wood, mat_rail)
    build_timber_supports_and_alcoves(col_env, col_props, mat_wood, mat_rail)

    print("[3/5] Building Front Purple Ebonstone Blockage (S01) & Breached Shadow Orb Cavern (S02-S04)...")
    build_ebonstone_blockage_and_cavern(col_intact, col_breached, col_env, mat_ebon, mat_rock)

    # Default state: S01 Intact Blocked Purple Wall ON, S02 Breached Cavern OFF (1-click toggle in Outliner!)
    vl_breached = scene.view_layers[0].layer_collection.children["04_S02_Ebonstone_Cavern_Breached"]
    vl_breached.exclude = True

    print("[4/5] Appending Lao Zhou (1.75m) into mine & setting up cameras/atmosphere...")
    append_laozhou_in_mine(scene, col_env)
    cams = build_mine_world_and_cameras(scene, col_cam)
    configure_preview_ui(scene)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_MINE_BLEND)
    print(f"[SAVED MASTER MINE] {OUT_MINE_BLEND}")

    # --- Render 5 Multi-Angle Verification Shots (4 S01 Intact views + 1 S02 Breached Cavern view!) ---
    print("[5/5] Rendering 5 verification angles (Tunnel + Left/Right Alcoves + Purple Wall + Breached S02)...")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    for i in range(4):
        scene.camera = cams[i]
        out_p = os.path.join(SCRATCH_DIR, f"mine_view_{i+1:02d}_{cams[i].name}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"  Rendered: {out_p}")

    # Render View 5: Toggle S02 Breached Cavern ON & Intact Wall OFF so we verify BOTH states!
    vl_intact = scene.view_layers[0].layer_collection.children["03_S01_Ebonstone_Wall_Intact"]
    vl_intact.exclude = True
    vl_breached.exclude = False
    scene.camera = cams[4]
    out_s02 = os.path.join(SCRATCH_DIR, f"mine_view_05_{cams[4].name}.png")
    scene.render.filepath = out_s02
    bpy.ops.render.render(write_still=True)
    print(f"  Rendered: {out_s02}")

    # Restore S01 default state (Intact Purple Blockage ON, Cam_01 active, 1080p) and re-save!
    vl_intact.exclude = False
    vl_breached.exclude = True
    scene.camera = cams[0]
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    bpy.ops.wm.save_as_mainfile(filepath=OUT_MINE_BLEND)
    print("\nMINE ENVIRONMENT BUILD COMPLETE!")


if __name__ == "__main__":
    main()
